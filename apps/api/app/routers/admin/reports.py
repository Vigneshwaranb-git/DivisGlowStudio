"""Marketing reports (spec section 15): bookings and revenue by source, and a simple conversion funnel.

Source = the UTM source / referrer captured with the booking or enquiry ("direct" when there was none). Money is
integer paise. The funnel is built from our own database, so it is exact and independent of ad blockers.
"""

from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Booking, Enquiry, Payment, User
from app.db.session import get_session
from app.routers.deps import current_user
from app.services.availability import today_ist

router = APIRouter(prefix="/admin/reports", tags=["admin-reports"])

CONFIRMED = ("confirmed", "completed")
DIRECT = "direct"


class SourceRow(BaseModel):
    source: str
    enquiries: int
    bookings: int
    confirmed: int
    revenue_paise: int


class SourcesOut(BaseModel):
    date_from: date
    date_to: date
    rows: list[SourceRow]


class FunnelOut(BaseModel):
    date_from: date
    date_to: date
    enquiries: int
    bookings_started: int
    confirmed: int
    completed: int
    cancelled: int
    by_status: dict[str, int]


def _range(from_date: date | None, to_date: date | None) -> tuple[date, date, datetime, datetime]:
    today = today_ist()
    start = from_date or today - timedelta(days=89)
    end = to_date or today
    if end < start:
        raise HTTPException(422, "'to' must not be before 'from'")
    lo = datetime.combine(start, datetime.min.time(), tzinfo=UTC)
    hi = datetime.combine(end + timedelta(days=1), datetime.min.time(), tzinfo=UTC)
    return start, end, lo, hi


@router.get("/sources", response_model=SourcesOut)
async def by_source(
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    _: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> SourcesOut:
    start, end, lo, hi = _range(from_date, to_date)
    src = func.coalesce(Booking.source, DIRECT)
    rows: dict[str, dict[str, int]] = {}

    def row(name: str) -> dict[str, int]:
        return rows.setdefault(
            name, {"enquiries": 0, "bookings": 0, "confirmed": 0, "revenue_paise": 0}
        )

    for name, n, ok in await session.execute(
        select(src, func.count(), func.sum(case((Booking.status.in_(CONFIRMED), 1), else_=0)))
        .where(Booking.created_at >= lo, Booking.created_at < hi)
        .group_by(src)
    ):
        row(name).update(bookings=int(n), confirmed=int(ok or 0))
    for name, total in await session.execute(
        select(src, func.coalesce(func.sum(Payment.amount_paise), 0))
        .join(Booking, Booking.id == Payment.booking_id)
        .where(Payment.status == "paid", Payment.paid_at >= lo, Payment.paid_at < hi)
        .group_by(src)
    ):
        row(name)["revenue_paise"] = int(total)
    esrc = func.coalesce(Enquiry.tracking["source"].as_string(), DIRECT)
    for name, n in await session.execute(
        select(esrc, func.count())
        .where(Enquiry.created_at >= lo, Enquiry.created_at < hi)
        .group_by(esrc)
    ):
        row(name)["enquiries"] = int(n)

    ordered = sorted(
        rows.items(), key=lambda kv: (-kv[1]["revenue_paise"], -kv[1]["bookings"], kv[0])
    )
    return SourcesOut(
        date_from=start, date_to=end, rows=[SourceRow(source=k, **v) for k, v in ordered]
    )


@router.get("/funnel", response_model=FunnelOut)
async def funnel(
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    _: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> FunnelOut:
    start, end, lo, hi = _range(from_date, to_date)
    by_status = {
        s: int(n)
        for s, n in await session.execute(
            select(Booking.status, func.count())
            .where(Booking.created_at >= lo, Booking.created_at < hi)
            .group_by(Booking.status)
        )
    }
    enquiries = await session.scalar(
        select(func.count())
        .select_from(Enquiry)
        .where(Enquiry.created_at >= lo, Enquiry.created_at < hi)
    )
    return FunnelOut(
        date_from=start,
        date_to=end,
        enquiries=int(enquiries or 0),
        bookings_started=sum(by_status.values()),
        confirmed=sum(by_status.get(s, 0) for s in CONFIRMED),
        completed=by_status.get("completed", 0),
        cancelled=by_status.get("cancelled", 0),
        by_status=by_status,
    )
