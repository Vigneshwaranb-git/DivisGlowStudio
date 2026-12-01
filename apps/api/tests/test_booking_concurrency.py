"""Spec 6/17: two customers booking the last slot or seat at the same moment -> exactly one wins.

These run against real PostgreSQL (the `db` fixture), with each racer in its own session, because
the guarantee comes from row locks inside the transaction, not from Python.
"""

import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select

from app.db.models import Booking, Coupon
from app.schemas.booking import BookingIn
from app.services.booking import BookingError, create_booking
from tests.booking_helpers import (
    class_payload,
    make_batch,
    make_service,
    open_slots,
    service_payload,
)


async def attempt(factory, payload: dict):
    """One independent customer, one independent DB session."""
    async with factory() as s:
        try:
            b = await create_booking(s, BookingIn.model_validate(payload))
            await s.commit()
            return b
        except BookingError as e:
            await s.rollback()
            return e


def split(results):
    wins = [r for r in results if isinstance(r, Booking)]
    losses = [r for r in results if isinstance(r, BookingError)]
    return wins, losses


async def count_active(factory, **where) -> int:
    async with factory() as s:
        q = select(func.count()).select_from(Booking).where(Booking.status.in_(("held", "confirmed")))
        for k, v in where.items():
            q = q.where(getattr(Booking, k) == v)
        return int(await s.scalar(q))


# --- the headline guarantee ---------------------------------------------------------------------


async def test_two_customers_race_for_the_last_day_exactly_one_wins(db):
    svc = await make_service(db, max_per_day=1)
    results = await asyncio.gather(
        attempt(db, service_payload(svc.id, 1)), attempt(db, service_payload(svc.id, 2))
    )
    wins, losses = split(results)
    assert len(wins) == 1 and len(losses) == 1
    assert losses[0].code == "slot_taken" and losses[0].http_status == 409
    assert await count_active(db, service_id=svc.id) == 1


async def test_two_customers_race_for_the_last_class_seat_exactly_one_wins(db):
    batch = await make_batch(db, capacity=1)
    results = await asyncio.gather(
        attempt(db, class_payload(batch.id, 1)), attempt(db, class_payload(batch.id, 2))
    )
    wins, losses = split(results)
    assert len(wins) == 1 and len(losses) == 1
    assert losses[0].code == "batch_full"
    assert await count_active(db, class_batch_id=batch.id) == 1


async def test_two_customers_race_for_the_same_time_slot_exactly_one_wins(db):
    svc = await make_service(db, unit="slot", max_per_day=1, slug="party")
    slots = await open_slots(db)
    payload = lambda i, at: service_payload(svc.id, i, start_at=at.isoformat())  # noqa: E731
    wins, losses = split(
        await asyncio.gather(attempt(db, payload(1, slots[0])), attempt(db, payload(2, slots[0])))
    )
    assert (len(wins), len(losses)) == (1, 1) and losses[0].code == "slot_taken"
    # a different slot the same day is unaffected
    other = await attempt(db, payload(3, slots[1]))
    assert isinstance(other, Booking)


# --- more pressure ------------------------------------------------------------------------------


async def test_many_racers_never_oversell_a_day(db):
    svc = await make_service(db, max_per_day=1)
    wins, losses = split(
        await asyncio.gather(*(attempt(db, service_payload(svc.id, i)) for i in range(10)))
    )
    assert len(wins) == 1 and len(losses) == 9
    assert {e.code for e in losses} == {"slot_taken"}


async def test_day_with_capacity_two_accepts_exactly_two_of_six(db):
    svc = await make_service(db, max_per_day=2)
    wins, _ = split(await asyncio.gather(*(attempt(db, service_payload(svc.id, i)) for i in range(6))))
    assert len(wins) == 2


async def test_class_with_capacity_two_accepts_exactly_two_of_eight(db):
    batch = await make_batch(db, capacity=2)
    wins, losses = split(
        await asyncio.gather(*(attempt(db, class_payload(batch.id, i)) for i in range(8)))
    )
    assert len(wins) == 2
    assert {e.code for e in losses} == {"batch_full"}


async def test_same_customer_double_click_is_still_one_booking_per_free_slot(db):
    svc = await make_service(db, max_per_day=1)
    same = service_payload(svc.id, 5)
    wins, losses = split(await asyncio.gather(attempt(db, same), attempt(db, same)))
    assert (len(wins), len(losses)) == (1, 1)


# --- over HTTP, through the whole stack ---------------------------------------------------------


async def test_http_race_returns_one_201_and_one_409(db, client):
    svc = await make_service(db, max_per_day=1)
    r1, r2 = await asyncio.gather(
        client.post("/api/v1/bookings", json=service_payload(svc.id, 1)),
        client.post("/api/v1/bookings", json=service_payload(svc.id, 2)),
    )
    assert sorted([r1.status_code, r2.status_code]) == [201, 409]
    loser = r1 if r1.status_code == 409 else r2
    assert loser.json()["detail"]["code"] == "slot_taken"


async def test_http_class_race_returns_one_201_and_one_409(db, client):
    batch = await make_batch(db, capacity=1)
    r1, r2 = await asyncio.gather(
        client.post("/api/v1/bookings", json=class_payload(batch.id, 1)),
        client.post("/api/v1/bookings", json=class_payload(batch.id, 2)),
    )
    assert sorted([r1.status_code, r2.status_code]) == [201, 409]


# --- holds, modes, coupons ----------------------------------------------------------------------


async def test_expired_hold_frees_the_slot_for_the_next_customer(db):
    svc = await make_service(db)
    first = await attempt(db, service_payload(svc.id, 1))
    assert isinstance(first, Booking) and first.status == "held"
    assert isinstance(await attempt(db, service_payload(svc.id, 2)), BookingError)

    async with db() as s:
        b = await s.get(Booking, first.id)
        b.hold_expires_at = datetime.now(UTC) - timedelta(minutes=1)
        await s.commit()
    assert isinstance(await attempt(db, service_payload(svc.id, 2)), Booking)


async def test_cancelled_booking_frees_the_slot(db):
    svc = await make_service(db)
    first = await attempt(db, service_payload(svc.id, 1))
    async with db() as s:
        (await s.get(Booking, first.id)).status = "cancelled"
        await s.commit()
    assert isinstance(await attempt(db, service_payload(svc.id, 2)), Booking)


async def test_request_mode_blocks_the_date_but_needs_no_hold(db):
    svc = await make_service(db, mode="request")
    b = await attempt(db, service_payload(svc.id, 1))
    assert b.status == "pending_approval" and b.hold_expires_at is None
    assert b.advance_paise == 300_000  # 30% of Rs 10,000.00
    assert isinstance(await attempt(db, service_payload(svc.id, 2)), BookingError)


async def test_blocked_date_and_past_date_are_refused(db):
    from app.db.models import BlockedDate
    from tests.booking_helpers import FUTURE

    svc = await make_service(db)
    async with db() as s:
        s.add(BlockedDate(date=FUTURE, reason="holiday"))
        await s.commit()
    blocked = await attempt(db, service_payload(svc.id, 1))
    assert isinstance(blocked, BookingError) and blocked.code == "date_blocked"
    past = await attempt(db, service_payload(svc.id, 1, event_date="2020-01-01"))
    assert isinstance(past, BookingError) and past.code == "past_date"


async def test_coupon_last_use_goes_to_exactly_one_racer(db):
    svc = await make_service(db, max_per_day=5)
    async with db() as s:
        s.add(Coupon(code="ONCE", kind="percent", value=10, max_uses=1, is_active=True))
        await s.commit()
    wins, losses = split(
        await asyncio.gather(
            *(attempt(db, service_payload(svc.id, i, coupon_code="once")) for i in range(4))
        )
    )
    assert len(wins) == 1
    assert {e.code for e in losses} == {"invalid_coupon"}
    async with db() as s:
        assert await s.scalar(select(Coupon.used_count).where(Coupon.code == "ONCE")) == 1


async def test_price_on_enquiry_service_cannot_be_booked_online(db):
    svc = await make_service(db, price=None)
    r = await attempt(db, service_payload(svc.id, 1))
    assert isinstance(r, BookingError) and r.code == "price_on_enquiry"
