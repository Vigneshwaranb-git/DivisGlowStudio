"""Shared builders for booking / payment tests."""

from datetime import UTC, datetime, time, timedelta

from app.db.models import AvailabilityRule, Class, ClassBatch, Service, ServiceCategory
from app.services.availability import ist_datetime, today_ist

FUTURE = today_ist() + timedelta(days=30)


def customer(i: int = 0) -> dict:
    return {"name": f"Customer {i}", "phone": f"98765432{i:02d}", "whatsapp_opt_in": True}


def service_payload(service_id, i: int = 0, **extra) -> dict:
    return {
        "booking_type": "service",
        "service_id": str(service_id),
        "event_date": FUTURE.isoformat(),
        "customer": customer(i),
        "accept_policies": True,
        **extra,
    }


def class_payload(batch_id, i: int = 0, **extra) -> dict:
    return {
        "booking_type": "class",
        "class_batch_id": str(batch_id),
        "customer": customer(i),
        "accept_policies": True,
        **extra,
    }


async def make_service(
    factory, *, max_per_day=1, mode="instant", unit="day", price=1_000_000, slug="demo-bridal"
) -> Service:
    async with factory() as s:
        cat = ServiceCategory(name="Bridal", slug=f"cat-{slug}")
        s.add(cat)
        await s.flush()
        svc = Service(
            category_id=cat.id,
            name="[DEMO] Bridal",
            slug=slug,
            base_price_paise=price,
            booking_mode=mode,
            booking_unit=unit,
            advance_percent=30,
            max_per_day=max_per_day,
            duration_minutes=60,
        )
        s.add(svc)
        await s.commit()
        return svc


async def make_batch(factory, *, capacity=2, fee=250_000) -> ClassBatch:
    async with factory() as s:
        klass = Class(name="[DEMO] Pleating", slug="demo-pleating", fee_paise=fee, is_active=True)
        s.add(klass)
        await s.flush()
        start = datetime.now(UTC) + timedelta(days=20)
        batch = ClassBatch(
            class_id=klass.id,
            starts_at=start,
            ends_at=start + timedelta(hours=6),
            capacity=capacity,
            status="scheduled",
        )
        s.add(batch)
        await s.commit()
        return batch


async def open_slots(factory, *, opens=time(10, 0), closes=time(13, 0), minutes=60):
    """Studio hours on FUTURE's weekday: returns the slot start datetimes (IST)."""
    async with factory() as s:
        s.add(
            AvailabilityRule(
                weekday=FUTURE.weekday(), open_time=opens, close_time=closes, slot_minutes=minutes
            )
        )
        await s.commit()
    first = ist_datetime(FUTURE, opens)
    return [first + timedelta(minutes=minutes * n) for n in range(3)]
