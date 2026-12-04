"""Booking creation with concurrency-safe capacity checks.

Capacity is enforced by locking the parent row (`services` or `class_batches`) with
SELECT ... FOR UPDATE inside the transaction, counting occupying bookings, and inserting only if
there is room. Concurrent requests for the same service/batch serialise on that lock, so exactly
one wins the last slot or seat.
"""

import uuid
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.models import (
    BlockedDate,
    Booking,
    BookingAddon,
    Class,
    ClassBatch,
    Coupon,
    Customer,
    Service,
    ServiceAddon,
)
from app.schemas.booking import BookingIn
from app.services.availability import (
    IST,
    count_service_bookings,
    rules_for_weekday,
    slots_from_rules,
    today_ist,
)
from app.services.occupancy import occupying
from app.services.pricing import (
    CouponError,
    CouponRule,
    check_coupon,
    compute_totals,
    discount_for,
)


class BookingError(Exception):
    def __init__(self, code: str, message: str, http_status: int = 409):
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


def coupon_rule(c: Coupon) -> CouponRule:
    ids = (c.applies_to or {}).get("service_ids")
    return CouponRule(
        kind=c.kind,
        value=c.value,
        valid_from=c.valid_from,
        valid_to=c.valid_to,
        max_uses=c.max_uses,
        used_count=c.used_count,
        is_active=c.is_active,
        service_ids=frozenset(map(str, ids)) if ids else None,
    )


async def next_ref_code(session: AsyncSession) -> str:
    n = await session.scalar(text("SELECT nextval('booking_ref_seq')"))
    return f"DGS-{datetime.now(IST):%y}-{int(n):05d}"


async def upsert_customer(session: AsyncSession, data) -> Customer:
    """Find-or-create by phone. Atomic (ON CONFLICT), so a double-click from the same customer
    (two simultaneous requests) cannot hit the unique constraint."""
    insert = pg_insert(Customer).values(
        name=data.name, phone=data.phone, email=data.email, whatsapp_opt_in=data.whatsapp_opt_in
    )
    stmt = insert.on_conflict_do_update(
        index_elements=[Customer.phone],
        set_={
            "name": insert.excluded.name,
            "email": func.coalesce(insert.excluded.email, Customer.email),
            "whatsapp_opt_in": Customer.whatsapp_opt_in | insert.excluded.whatsapp_opt_in,
        },
    ).returning(Customer.id)
    customer_id = await session.scalar(stmt)
    cust = await session.get(Customer, customer_id, populate_existing=True)
    assert cust is not None
    return cust


async def load_addons(
    session: AsyncSession, service_id: uuid.UUID, addon_ids: list[uuid.UUID]
) -> list[ServiceAddon]:
    ids = list(dict.fromkeys(addon_ids))
    if not ids:
        return []
    addons = list(
        await session.scalars(
            select(ServiceAddon).where(
                ServiceAddon.id.in_(ids),
                ServiceAddon.service_id == service_id,
                ServiceAddon.is_active.is_(True),
            )
        )
    )
    if len(addons) != len(ids):
        raise BookingError("invalid_addon", "One or more add-ons are not available", 422)
    return addons


async def apply_coupon(
    session: AsyncSession, code: str | None, subtotal: int, service_id: str | None
) -> tuple[Coupon | None, int]:
    if not code:
        return None, 0
    coupon = await session.scalar(select(Coupon).where(Coupon.code == code.strip().upper()))
    if coupon is None:
        raise BookingError("invalid_coupon", "Coupon not found", 422)
    rule = coupon_rule(coupon)
    try:
        check_coupon(rule, datetime.now(UTC), service_id)
    except CouponError as e:
        raise BookingError("invalid_coupon", str(e), 422) from e
    return coupon, discount_for(rule, subtotal)


def check_not_own_referral(coupon: Coupon | None, customer: Customer) -> None:
    if coupon and coupon.category == "referral" and coupon.referrer_customer_id == customer.id:
        raise BookingError("invalid_coupon", "You can't use your own referral code", 422)


async def _redeem_coupon(session: AsyncSession, coupon: Coupon) -> None:
    """Atomically take one use; fails if another request used the last one."""
    res = await session.execute(
        update(Coupon)
        .where(
            Coupon.id == coupon.id,
            (Coupon.max_uses.is_(None)) | (Coupon.used_count < Coupon.max_uses),
        )
        .values(used_count=Coupon.used_count + 1)
    )
    if res.rowcount != 1:  # type: ignore[attr-defined]
        raise BookingError("invalid_coupon", "This coupon has been fully used", 422)


async def create_booking(session: AsyncSession, data: BookingIn) -> Booking:
    settings = get_settings()
    now = datetime.now(UTC)
    customer = await upsert_customer(session, data.customer)
    coupon: Coupon | None = None

    if data.booking_type == "service":
        assert data.service_id is not None and data.event_date is not None
        svc = await session.scalar(
            select(Service)
            .where(Service.id == data.service_id, Service.is_active.is_(True))
            .with_for_update()
        )
        if svc is None:
            raise BookingError("not_found", "Service not found", 404)
        if svc.base_price_paise is None:
            raise BookingError(
                "price_on_enquiry", "This service is booked by enquiry. Please contact us.", 409
            )
        # Inside the row lock, so two simultaneous double-clicks cannot both pass this check.
        already = await session.scalar(
            select(Booking.id).where(
                Booking.customer_id == customer.id,
                Booking.service_id == svc.id,
                Booking.event_date == data.event_date,
                occupying(),
            )
        )
        if already:
            raise BookingError(
                "already_booked", "You already have a booking for this service on that date"
            )
        await _check_service_date(session, svc, data.event_date, data.start_at, now)

        addons = await load_addons(session, svc.id, data.addon_ids)
        subtotal = svc.base_price_paise + sum(a.price_paise for a in addons)
        coupon, discount = await apply_coupon(session, data.coupon_code, subtotal, str(svc.id))
        totals = compute_totals(
            svc.base_price_paise,
            [a.price_paise for a in addons],
            svc.advance_percent,
            discount_paise=discount,
        )
        request_mode = svc.booking_mode == "request"
        booking = Booking(
            booking_type="service",
            service_id=svc.id,
            event_date=data.event_date,
            start_at=data.start_at if svc.booking_unit == "slot" else None,
            end_at=(
                data.start_at + timedelta(minutes=svc.duration_minutes or 60)
                if svc.booking_unit == "slot" and data.start_at
                else None
            ),
            status="pending_approval" if request_mode else "held",
            hold_expires_at=None
            if request_mode
            else now + timedelta(minutes=settings.booking_hold_minutes),
            people_count=data.people_count,
        )
    else:
        assert data.class_batch_id is not None
        batch = await session.scalar(
            select(ClassBatch).where(ClassBatch.id == data.class_batch_id).with_for_update()
        )
        if batch is None:
            raise BookingError("not_found", "Batch not found", 404)
        klass = await session.get(Class, batch.class_id)
        if klass is None or not klass.is_active:
            raise BookingError("not_found", "Class not found", 404)
        if batch.status != "scheduled" or batch.starts_at <= now:
            raise BookingError("batch_closed", "This batch is not open for enrolment")
        already = await session.scalar(
            select(Booking.id).where(
                Booking.customer_id == customer.id,
                Booking.class_batch_id == batch.id,
                occupying(),
            )
        )
        if already:
            raise BookingError("already_booked", "You are already enrolled in this batch")
        taken = int(
            await session.scalar(
                select(func.count())
                .select_from(Booking)
                .where(Booking.class_batch_id == batch.id, occupying())
            )
            or 0
        )
        if taken >= batch.capacity:
            raise BookingError("batch_full", "This batch is full")
        fee = batch.fee_paise_override if batch.fee_paise_override is not None else klass.fee_paise
        coupon, discount = await apply_coupon(session, data.coupon_code, fee, None)
        totals = compute_totals(fee, [], 100, discount_paise=discount, full_payment=True)
        addons = []
        booking = Booking(
            booking_type="class",
            class_batch_id=batch.id,
            event_date=batch.starts_at.astimezone(IST).date(),
            start_at=batch.starts_at,
            end_at=batch.ends_at,
            status="held",
            hold_expires_at=now + timedelta(minutes=settings.booking_hold_minutes),
            people_count=1,
        )

    check_not_own_referral(coupon, customer)
    if coupon is not None:
        await _redeem_coupon(session, coupon)

    booking.ref_code = await next_ref_code(session)
    booking.customer_id = customer.id
    booking.event_type = data.event_type
    booking.venue_address = data.venue_address
    booking.notes = data.notes
    booking.source = data.source or (data.tracking.source_label() if data.tracking else None)
    booking.tracking = data.tracking.for_storage() if data.tracking else None
    booking.coupon_id = coupon.id if coupon else None
    booking.subtotal_paise = totals.subtotal_paise
    booking.discount_paise = totals.discount_paise
    booking.travel_fee_paise = totals.travel_fee_paise
    booking.total_paise = totals.total_paise
    booking.advance_paise = totals.advance_paise
    session.add(booking)
    await session.flush()
    for a in addons:
        session.add(BookingAddon(booking_id=booking.id, addon_id=a.id, price_paise=a.price_paise))
    await session.flush()
    return booking


async def _check_service_date(
    session: AsyncSession,
    svc: Service,
    day: date,
    start_at: datetime | None,
    now: datetime,
) -> None:
    if day < today_ist():
        raise BookingError("past_date", "That date has passed", 422)
    if await session.scalar(select(BlockedDate.id).where(BlockedDate.date == day)):
        raise BookingError("date_blocked", "The studio is unavailable on that date")
    if svc.booking_unit == "slot":
        if start_at is None:
            raise BookingError("slot_required", "Please choose a time slot", 422)
        slots = slots_from_rules(day, await rules_for_weekday(session, day.weekday()))
        if start_at not in slots or start_at <= now:
            raise BookingError("invalid_slot", "That time slot is not available", 422)
        taken = await count_service_bookings(session, svc.id, day, start_at)
    else:
        taken = await count_service_bookings(session, svc.id, day)
    if taken >= svc.max_per_day:
        raise BookingError("slot_taken", "That date/time was just taken. Please pick another.")


async def has_capacity(session: AsyncSession, booking: Booking) -> bool:
    """Is there room for this booking, ignoring the booking itself? Locks the parent row."""
    if booking.booking_type == "class":
        batch = await session.scalar(
            select(ClassBatch).where(ClassBatch.id == booking.class_batch_id).with_for_update()
        )
        if batch is None:
            return False
        taken = await session.scalar(
            select(func.count())
            .select_from(Booking)
            .where(Booking.class_batch_id == batch.id, occupying(), Booking.id != booking.id)
        )
        return int(taken or 0) < batch.capacity
    svc = await session.scalar(
        select(Service).where(Service.id == booking.service_id).with_for_update()
    )
    if svc is None or booking.event_date is None:
        return False
    q = (
        select(func.count())
        .select_from(Booking)
        .where(
            Booking.service_id == svc.id,
            Booking.event_date == booking.event_date,
            occupying(),
            Booking.id != booking.id,
        )
    )
    if svc.booking_unit == "slot":
        q = q.where(Booking.start_at == booking.start_at)
    return int(await session.scalar(q) or 0) < svc.max_per_day
