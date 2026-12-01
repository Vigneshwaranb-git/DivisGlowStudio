"""Calendar blocks (holidays, personal days) and the dashboard summary."""

import uuid
from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AuditLog, BlockedDate, Booking, Enquiry, Payment, Service, User
from app.db.session import get_session
from app.routers.deps import current_user
from app.services.availability import today_ist
from app.services.occupancy import occupying

router = APIRouter(prefix="/admin", tags=["admin-calendar"])


class BlockIn(BaseModel):
    date: date
    reason: str | None = Field(default=None, max_length=200)


class BlockOut(BaseModel):
    id: uuid.UUID
    date: date
    reason: str | None
    existing_bookings: int  # bookings already on that day: blocking does not cancel them


@router.get("/blocked-dates", response_model=list[BlockOut])
async def list_blocks(
    from_date: date | None = Query(default=None, alias="from"),
    _: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> list[BlockOut]:
    q = (
        select(BlockedDate)
        .where(BlockedDate.date >= (from_date or today_ist()))
        .order_by(BlockedDate.date)
    )
    out = []
    for b in await session.scalars(q):
        n = await session.scalar(
            select(func.count())
            .select_from(Booking)
            .where(Booking.event_date == b.date, occupying())
        )
        out.append(BlockOut(id=b.id, date=b.date, reason=b.reason, existing_bookings=int(n or 0)))
    return out


@router.post("/blocked-dates", response_model=BlockOut, status_code=201)
async def add_block(
    body: BlockIn, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)
) -> BlockOut:
    if body.date < today_ist():
        raise HTTPException(422, "Can't block a date in the past")
    if await session.scalar(select(BlockedDate.id).where(BlockedDate.date == body.date)):
        raise HTTPException(409, "That date is already blocked")
    block = BlockedDate(date=body.date, reason=body.reason)
    session.add(block)
    await session.flush()
    session.add(
        AuditLog(
            user_id=user.id,
            action="blocked_date.add",
            entity="blocked_date",
            entity_id=block.id,
            diff={"date": str(body.date), "reason": body.reason},
        )
    )
    await session.commit()
    n = await session.scalar(
        select(func.count())
        .select_from(Booking)
        .where(Booking.event_date == body.date, occupying())
    )
    return BlockOut(
        id=block.id, date=block.date, reason=block.reason, existing_bookings=int(n or 0)
    )


@router.delete("/blocked-dates/{block_id}", status_code=204)
async def remove_block(
    block_id: uuid.UUID,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    block = await session.get(BlockedDate, block_id)
    if block is None:
        raise HTTPException(404, "Block not found")
    session.add(
        AuditLog(
            user_id=user.id,
            action="blocked_date.remove",
            entity="blocked_date",
            entity_id=block.id,
            diff={"date": str(block.date)},
        )
    )
    await session.delete(block)
    await session.commit()


class Summary(BaseModel):
    date_from: date
    date_to: date
    bookings_by_status: dict[str, int]
    revenue_paise: int  # money received (Razorpay + offline) in the range
    pending_approvals: int
    new_enquiries: int
    upcoming_confirmed_7d: int


@router.get("/reports/summary", response_model=Summary)
async def summary(
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    _: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> Summary:
    today = today_ist()
    start = from_date or today.replace(day=1)
    end = to_date or today
    if end < start:
        raise HTTPException(422, "'to' must not be before 'from'")
    lo = datetime.combine(start, datetime.min.time(), tzinfo=UTC)
    hi = datetime.combine(end + timedelta(days=1), datetime.min.time(), tzinfo=UTC)

    by_status = {
        s: int(n)
        for s, n in await session.execute(
            select(Booking.status, func.count())
            .where(Booking.created_at >= lo, Booking.created_at < hi)
            .group_by(Booking.status)
        )
    }
    revenue = await session.scalar(
        select(func.coalesce(func.sum(Payment.amount_paise), 0)).where(
            Payment.status == "paid", Payment.paid_at >= lo, Payment.paid_at < hi
        )
    )
    return Summary(
        date_from=start,
        date_to=end,
        bookings_by_status=by_status,
        revenue_paise=int(revenue or 0),
        pending_approvals=int(
            await session.scalar(
                select(func.count())
                .select_from(Booking)
                .where(Booking.status == "pending_approval")
            )
            or 0
        ),
        new_enquiries=int(
            await session.scalar(
                select(func.count()).select_from(Enquiry).where(Enquiry.status == "new")
            )
            or 0
        ),
        upcoming_confirmed_7d=int(
            await session.scalar(
                select(func.count())
                .select_from(Booking)
                .where(
                    Booking.status == "confirmed",
                    Booking.event_date >= today,
                    Booking.event_date <= today + timedelta(days=7),
                )
            )
            or 0
        ),
    )


class CalendarBooking(BaseModel):
    id: uuid.UUID
    ref_code: str
    status: str
    title: str
    customer_name: str
    start_at: datetime | None


class CalendarDay(BaseModel):
    blocked: bool
    reason: str | None
    bookings: list[CalendarBooking]


@router.get("/calendar")
async def month_view(
    month: str = Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
    _: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Everything on the calendar for a month: blocked days and active bookings per day."""
    import calendar as cal

    from app.db.models import Class, ClassBatch, Customer

    y, m = int(month[:4]), int(month[5:])
    first, last = date(y, m, 1), date(y, m, cal.monthrange(y, m)[1])
    days: dict[str, CalendarDay] = {
        date(y, m, d).isoformat(): CalendarDay(blocked=False, reason=None, bookings=[])
        for d in range(1, last.day + 1)
    }
    for b in await session.scalars(
        select(BlockedDate).where(BlockedDate.date.between(first, last))
    ):
        days[b.date.isoformat()].blocked, days[b.date.isoformat()].reason = True, b.reason
    title = func.coalesce(Service.name, Class.name, "Booking")
    rows = await session.execute(
        select(Booking, Customer.name, title)
        .join(Customer, Customer.id == Booking.customer_id)
        .outerjoin(Service, Service.id == Booking.service_id)
        .outerjoin(ClassBatch, ClassBatch.id == Booking.class_batch_id)
        .outerjoin(Class, Class.id == ClassBatch.class_id)
        .where(
            Booking.event_date.between(first, last),
            Booking.status.in_(
                ("held", "pending_approval", "awaiting_payment", "confirmed", "completed")
            ),
        )
        .order_by(Booking.start_at.asc().nulls_first(), Booking.created_at)
    )
    for bk, cname, t in rows:
        if bk.event_date is None:  # filtered by the query; keeps the type checker honest
            continue
        days[bk.event_date.isoformat()].bookings.append(
            CalendarBooking(
                id=bk.id,
                ref_code=bk.ref_code,
                status=bk.status,
                title=t,
                customer_name=cname,
                start_at=bk.start_at,
            )
        )
    return {"month": month, "days": days}
