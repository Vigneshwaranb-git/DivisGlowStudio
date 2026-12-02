import hmac
from datetime import UTC, datetime

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.ratelimit import limiter
from app.db.models import (
    Booking,
    Class,
    ClassBatch,
    Coupon,
    Customer,
    Payment,
    Service,
    ServiceAddon,
)
from app.db.session import get_session
from app.schemas.booking import (
    BookingIn,
    BookingOut,
    BookingStatusOut,
    CouponCheckIn,
    CouponCheckOut,
    PaymentOrderOut,
    VerifyIn,
)
from app.schemas.enquiry import normalize_phone
from app.services import payments
from app.services.booking import BookingError, apply_coupon, create_booking
from app.services.captcha import verify_turnstile
from app.services.ics import booking_ics
from app.services.notify import triggers
from app.services.revalidate import revalidate

router = APIRouter(tags=["public"])


def _out(b: Booking) -> BookingOut:
    return BookingOut(
        ref_code=b.ref_code,
        status=b.status,
        subtotal_paise=b.subtotal_paise,
        discount_paise=b.discount_paise,
        travel_fee_paise=b.travel_fee_paise,
        total_paise=b.total_paise,
        advance_paise=b.advance_paise,
        paid_paise=b.paid_paise,
        hold_expires_at=b.hold_expires_at,
    )


@router.post("/bookings", response_model=BookingOut, status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
async def post_booking(
    request: Request, body: BookingIn, session: AsyncSession = Depends(get_session)
) -> BookingOut:
    ip = request.client.host if request.client else None
    if not await verify_turnstile(body.turnstile_token, ip):
        raise HTTPException(400, "Captcha verification failed")
    try:
        booking = await create_booking(session, body)
        # messages are queued in the same transaction as the booking
        await triggers.on_booking_created(session, booking)
        await session.commit()
    except BookingError as e:
        await session.rollback()
        raise HTTPException(e.http_status, {"code": e.code, "message": e.message}) from e
    if booking.booking_type == "class":
        await revalidate("classes")  # seats left changed
    return _out(booking)


async def _get_by_ref_and_phone(session: AsyncSession, ref: str, phone: str) -> Booking:
    try:
        norm = normalize_phone(phone)
    except ValueError:
        raise HTTPException(404, "Booking not found") from None
    row = (
        await session.execute(
            select(Booking, Customer.phone)
            .join(Customer, Customer.id == Booking.customer_id)
            .where(Booking.ref_code == ref)
        )
    ).first()
    # Same response whether the ref or the phone is wrong, so refs can't be probed.
    if row is None or not hmac.compare_digest(row[1], norm):
        raise HTTPException(404, "Booking not found")
    return row[0]


@router.get("/bookings/{ref}", response_model=BookingStatusOut)
@limiter.limit("20/minute")
async def booking_status(
    request: Request,
    ref: str,
    phone: str = Query(max_length=20),
    session: AsyncSession = Depends(get_session),
) -> BookingStatusOut:
    b = await _get_by_ref_and_phone(session, ref, phone)
    cust = await session.get(Customer, b.customer_id)
    if b.booking_type == "service":
        svc = await session.get(Service, b.service_id)
        title = svc.name if svc else "Booking"
    else:
        batch = await session.get(ClassBatch, b.class_batch_id)
        klass = await session.get(Class, batch.class_id) if batch else None
        title = klass.name if klass else "Class"
    return BookingStatusOut(
        **_out(b).model_dump(),
        booking_type=b.booking_type,
        title=title,
        customer_name=cust.name if cust else "",
        event_date=b.event_date,
        start_at=b.start_at,
    )


@router.post("/bookings/{ref}/payment-order", response_model=PaymentOrderOut)
@limiter.limit("10/minute")
async def payment_order(
    request: Request,
    ref: str,
    phone: str = Query(max_length=20),
    session: AsyncSession = Depends(get_session),
) -> PaymentOrderOut:
    found = await _get_by_ref_and_phone(session, ref, phone)
    # Lock the row so two payment-order calls (double click) cannot create two orders.
    b = await session.scalar(select(Booking).where(Booking.id == found.id).with_for_update())
    assert b is not None
    now = datetime.now(UTC)
    if b.status in ("held", "awaiting_payment"):
        live = b.hold_expires_at is None and b.status == "awaiting_payment"
        if not live and (b.hold_expires_at is None or b.hold_expires_at <= now):
            raise HTTPException(409, {"code": "hold_expired", "message": "Your hold expired"})
    else:
        raise HTTPException(
            409, {"code": "not_payable", "message": "Booking is not awaiting payment"}
        )
    amount = b.advance_paise - b.paid_paise
    if amount <= 0:
        raise HTTPException(409, {"code": "already_paid", "message": "Nothing left to pay"})

    # Reuse an unpaid order for the same amount so refreshes don't create duplicates.
    existing = await session.scalar(
        select(Payment).where(
            Payment.booking_id == b.id,
            Payment.status == "created",
            Payment.amount_paise == amount,
        )
    )
    key_id = get_settings().razorpay_key_id
    if existing:
        return PaymentOrderOut(
            order_id=existing.provider_order_id,
            amount_paise=amount,
            key_id=key_id,
            ref_code=b.ref_code,
        )
    try:
        order = await payments.create_razorpay_order(amount, b.ref_code)
    except payments.PaymentConfigError as e:
        raise HTTPException(503, "Payments are not available right now") from e
    except httpx.HTTPError as e:
        raise HTTPException(502, "Payment provider error. Please try again.") from e
    session.add(
        Payment(
            booking_id=b.id, provider_order_id=order["id"], amount_paise=amount, status="created"
        )
    )
    await session.commit()
    return PaymentOrderOut(
        order_id=order["id"], amount_paise=amount, key_id=key_id, ref_code=b.ref_code
    )


@router.post("/payments/razorpay/verify")
@limiter.limit("20/minute")
async def verify_payment(
    request: Request, body: VerifyIn, session: AsyncSession = Depends(get_session)
) -> dict:
    """Checks the checkout signature only. It does NOT confirm the booking: the webhook does."""
    if not payments.verify_checkout_signature(
        body.razorpay_order_id, body.razorpay_payment_id, body.razorpay_signature
    ):
        raise HTTPException(400, "Invalid payment signature")
    p = await session.scalar(
        select(Payment).where(Payment.provider_order_id == body.razorpay_order_id)
    )
    if p is None:
        raise HTTPException(404, "Order not found")
    b = await session.get(Booking, p.booking_id)
    return {
        "status": "paid" if p.status == "paid" else "processing",
        "ref_code": b.ref_code if b else None,
    }


@router.post("/coupons/validate", response_model=CouponCheckOut)
@limiter.limit("20/minute")
async def validate_coupon(
    request: Request, body: CouponCheckIn, session: AsyncSession = Depends(get_session)
) -> CouponCheckOut:
    subtotal = 0
    service_id: str | None = None
    if body.service_id:
        svc = await session.get(Service, body.service_id)
        if svc is None or svc.base_price_paise is None:
            return CouponCheckOut(valid=False, message="Service not found")
        addons = list(
            await session.scalars(
                select(ServiceAddon).where(
                    ServiceAddon.id.in_(body.addon_ids), ServiceAddon.service_id == svc.id
                )
            )
        )
        subtotal = svc.base_price_paise + sum(a.price_paise for a in addons)
        service_id = str(svc.id)
    elif body.class_batch_id:
        batch = await session.get(ClassBatch, body.class_batch_id)
        klass = await session.get(Class, batch.class_id) if batch else None
        if batch is None or klass is None:
            return CouponCheckOut(valid=False, message="Batch not found")
        override = batch.fee_paise_override
        subtotal = override if override is not None else klass.fee_paise
    else:
        return CouponCheckOut(valid=False, message="Select a service or class first")
    try:
        coupon, discount = await apply_coupon(session, body.code, subtotal, service_id)
    except BookingError as e:
        return CouponCheckOut(valid=False, message=e.message)
    assert isinstance(coupon, Coupon)
    return CouponCheckOut(valid=True, discount_paise=discount, message="Coupon applied")


@router.get("/bookings/{ref}/calendar.ics")
@limiter.limit("20/minute")
async def booking_calendar(
    request: Request,
    ref: str,
    phone: str = Query(max_length=20),
    session: AsyncSession = Depends(get_session),
) -> Response:
    """Add-to-calendar file. Only confirmed bookings have one."""
    b = await _get_by_ref_and_phone(session, ref, phone)
    if b.status != "confirmed":
        raise HTTPException(
            409, {"code": "not_confirmed", "message": "Booking is not confirmed yet"}
        )
    if b.booking_type == "service":
        svc = await session.get(Service, b.service_id)
        title = svc.name if svc else "Appointment"
        location = b.venue_address
    else:
        batch = await session.get(ClassBatch, b.class_batch_id)
        klass = await session.get(Class, batch.class_id) if batch else None
        title = klass.name if klass else "Class"
        location = batch.venue if batch else None
    ics = booking_ics(
        ref=b.ref_code,
        title=f"{title} (Divi's Glow Studio)",
        start=b.start_at,
        end=b.end_at,
        event_date=b.event_date,
        location=location,
        description=f"Booking reference {b.ref_code}",
    )
    return Response(
        ics,
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{b.ref_code}.ics"'},
    )
