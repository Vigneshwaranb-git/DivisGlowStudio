import calendar
import uuid
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.db.models import AvailabilityRule, BlockedDate, Booking, Service

IST = ZoneInfo("Asia/Kolkata")
# Statuses that occupy a date/slot/seat. 'held' counts only while its hold has not expired.
OCCUPYING = ("pending_approval", "awaiting_payment", "confirmed")


def occupying() -> ColumnElement[bool]:
    return or_(
        Booking.status.in_(OCCUPYING),
        and_(Booking.status == "held", Booking.hold_expires_at > func.now()),
    )


def today_ist() -> date:
    return datetime.now(IST).date()


def ist_datetime(day: date, hour_minute) -> datetime:
    return datetime.combine(day, hour_minute, tzinfo=IST)


async def rules_for_weekday(session: AsyncSession, weekday: int) -> list[AvailabilityRule]:
    res = await session.scalars(
        select(AvailabilityRule).where(AvailabilityRule.weekday == weekday)
    )
    return list(res)


def slots_from_rules(day: date, rules: list[AvailabilityRule]) -> list[datetime]:
    """Slot start times (tz-aware IST) for a day, from the weekday's rules."""
    out: list[datetime] = []
    for r in rules:
        cur = ist_datetime(day, r.open_time)
        end = ist_datetime(day, r.close_time)
        step = timedelta(minutes=max(r.slot_minutes, 5))
        while cur + step <= end:
            out.append(cur)
            cur += step
    return sorted(set(out))


async def count_service_bookings(
    session: AsyncSession,
    service_id: uuid.UUID,
    event_date: date,
    start_at: datetime | None = None,
) -> int:
    q = select(func.count()).select_from(Booking).where(
        Booking.service_id == service_id, Booking.event_date == event_date, occupying()
    )
    if start_at is not None:
        q = q.where(Booking.start_at == start_at)
    return int(await session.scalar(q) or 0)


async def count_batch_seats(session: AsyncSession, batch_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    if not batch_ids:
        return {}
    rows = await session.execute(
        select(Booking.class_batch_id, func.count())
        .where(Booking.class_batch_id.in_(batch_ids), occupying())
        .group_by(Booking.class_batch_id)
    )
    return {bid: int(n) for bid, n in rows if bid is not None}


async def month_availability(
    session: AsyncSession, service: Service, year: int, month: int
) -> dict[str, str]:
    """Map ISO date -> 'available' | 'limited' | 'booked' | 'blocked' | 'past'."""
    first = date(year, month, 1)
    last = date(year, month, calendar.monthrange(year, month)[1])
    today = today_ist()

    blocked = set(
        await session.scalars(
            select(BlockedDate.date).where(BlockedDate.date.between(first, last))
        )
    )
    rows = await session.execute(
        select(Booking.event_date, func.count())
        .where(
            Booking.service_id == service.id,
            Booking.event_date.between(first, last),
            occupying(),
        )
        .group_by(Booking.event_date)
    )
    booked = {d: int(n) for d, n in rows}

    rules_by_wd: dict[int, list[AvailabilityRule]] = {}
    if service.booking_unit == "slot":
        for r in await session.scalars(select(AvailabilityRule)):
            rules_by_wd.setdefault(r.weekday, []).append(r)

    out: dict[str, str] = {}
    for n in range(1, last.day + 1):
        d = date(year, month, n)
        if d < today:
            status = "past"
        elif d in blocked:
            status = "blocked"
        else:
            if service.booking_unit == "slot":
                slots = slots_from_rules(d, rules_by_wd.get(d.weekday(), []))
                capacity = len(slots) * service.max_per_day
            else:
                capacity = service.max_per_day
            if capacity == 0:
                status = "blocked"  # studio closed
            else:
                remaining = capacity - booked.get(d, 0)
                if remaining <= 0:
                    status = "booked"
                elif capacity > 1 and remaining <= max(1, capacity // 3):
                    status = "limited"
                else:
                    status = "available"
        out[d.isoformat()] = status
    return out


async def day_slots(session: AsyncSession, service: Service, day: date) -> list[dict]:
    if service.booking_unit != "slot":
        return []
    if await session.scalar(select(BlockedDate.id).where(BlockedDate.date == day)):
        return []
    slots = slots_from_rules(day, await rules_for_weekday(session, day.weekday()))
    now = datetime.now(UTC)
    rows = await session.execute(
        select(Booking.start_at, func.count())
        .where(Booking.service_id == service.id, Booking.event_date == day, occupying())
        .group_by(Booking.start_at)
    )
    taken = {s: int(n) for s, n in rows}
    return [
        {
            "start_at": s.isoformat(),
            "available": s > now and taken.get(s, 0) < service.max_per_day,
        }
        for s in slots
    ]
