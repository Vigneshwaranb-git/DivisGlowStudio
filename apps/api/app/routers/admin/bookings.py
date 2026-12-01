import csv
import io
import uuid
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Booking, Class, ClassBatch, Customer, Payment, Service, User
from app.db.session import get_session
from app.routers.deps import current_user
from app.services import booking_admin as svc
from app.services.revalidate import revalidate

router = APIRouter(prefix="/admin/bookings", tags=["admin-bookings"])

STATUSES = (
    "held",
    "pending_approval",
    "awaiting_payment",
    "confirmed",
    "completed",
    "cancelled",
    "no_show",
)
CSV_MAX_ROWS = 5000


class BookingRow(BaseModel):
    id: uuid.UUID
    ref_code: str
    status: str
    booking_type: str
    title: str
    customer_name: str
    customer_phone: str
    event_date: date | None
    start_at: datetime | None
    total_paise: int
    advance_paise: int
    paid_paise: int
    hold_expires_at: datetime | None
    source: str | None
    created_at: datetime


class PaymentRow(BaseModel):
    id: uuid.UUID
    provider: str
    status: str
    method: str | None
    amount_paise: int
    paid_at: datetime | None


class BookingDetail(BookingRow):
    customer_email: str | None
    event_type: str | None
    venue_address: str | None
    people_count: int
    notes: str | None
    subtotal_paise: int
    discount_paise: int
    travel_fee_paise: int
    payments: list[PaymentRow]


class BookingPage(BaseModel):
    items: list[BookingRow]
    total: int
    page: int
    page_size: int


class ReasonIn(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class OfflinePaymentIn(BaseModel):
    amount_paise: int = Field(gt=0, le=100_000_000)
    method: str = Field(max_length=10)
    note: str | None = Field(default=None, max_length=300)


def _base_query():
    title = func.coalesce(Service.name, Class.name, "Booking").label("title")
    return (
        select(Booking, Customer, title)
        .join(Customer, Customer.id == Booking.customer_id)
        .outerjoin(Service, Service.id == Booking.service_id)
        .outerjoin(ClassBatch, ClassBatch.id == Booking.class_batch_id)
        .outerjoin(Class, Class.id == ClassBatch.class_id)
    )


def _apply_filters(q, status, booking_type, search, date_from, date_to):
    if status:
        if status not in STATUSES:
            raise HTTPException(422, "Unknown status")
        q = q.where(Booking.status == status)
    if booking_type:
        q = q.where(Booking.booking_type == booking_type)
    if date_from:
        q = q.where(Booking.event_date >= date_from)
    if date_to:
        q = q.where(Booking.event_date <= date_to)
    if search:
        like = f"%{search.strip()}%"
        q = q.where(
            or_(Booking.ref_code.ilike(like), Customer.name.ilike(like), Customer.phone.ilike(like))
        )
    return q


def _row(b: Booking, c: Customer, title: str) -> BookingRow:
    return BookingRow(
        id=b.id,
        ref_code=b.ref_code,
        status=b.status,
        booking_type=b.booking_type,
        title=title,
        customer_name=c.name,
        customer_phone=c.phone,
        event_date=b.event_date,
        start_at=b.start_at,
        total_paise=b.total_paise,
        advance_paise=b.advance_paise,
        paid_paise=b.paid_paise,
        hold_expires_at=b.hold_expires_at,
        source=b.source,
        created_at=b.created_at,
    )


@router.get("", response_model=BookingPage)
async def list_bookings(
    status: str | None = None,
    booking_type: str | None = Query(default=None, pattern="^(service|class)$"),
    q: str | None = Query(default=None, max_length=80),
    date_from: date | None = None,
    date_to: date | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    _: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> BookingPage:
    query = _apply_filters(_base_query(), status, booking_type, q, date_from, date_to)
    total = int(await session.scalar(select(func.count()).select_from(query.subquery())) or 0)
    rows = (
        await session.execute(
            query.order_by(Booking.created_at.desc())
            .limit(page_size)
            .offset((page - 1) * page_size)
        )
    ).all()
    return BookingPage(
        items=[_row(b, c, t) for b, c, t in rows], total=total, page=page, page_size=page_size
    )


def _csv_cell(v: object) -> str:
    """Neutralise spreadsheet formula injection (a name can be typed as '=HYPERLINK(...)')."""
    s = "" if v is None else str(v)
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s


@router.get("/export.csv")
async def export_csv(
    status: str | None = None,
    booking_type: str | None = Query(default=None, pattern="^(service|class)$"),
    q: str | None = Query(default=None, max_length=80),
    date_from: date | None = None,
    date_to: date | None = None,
    _: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    query = _apply_filters(_base_query(), status, booking_type, q, date_from, date_to)
    rows = (
        await session.execute(query.order_by(Booking.created_at.desc()).limit(CSV_MAX_ROWS))
    ).all()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(
        [
            "ref",
            "status",
            "type",
            "service_or_class",
            "customer",
            "phone",
            "event_date",
            "total_inr",
            "advance_inr",
            "paid_inr",
            "source",
            "created_at",
        ]
    )
    for b, c, t in rows:
        w.writerow(
            [
                _csv_cell(x)
                for x in (
                    b.ref_code,
                    b.status,
                    b.booking_type,
                    t,
                    c.name,
                    c.phone,
                    b.event_date,
                    f"{b.total_paise / 100:.2f}",
                    f"{b.advance_paise / 100:.2f}",
                    f"{b.paid_paise / 100:.2f}",
                    b.source,
                    b.created_at.isoformat(),
                )
            ]
        )
    return Response(
        buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="bookings.csv"'},
    )


async def _detail(session: AsyncSession, booking_id: uuid.UUID) -> BookingDetail:
    row = (await session.execute(_base_query().where(Booking.id == booking_id))).first()
    if row is None:
        raise HTTPException(404, "Booking not found")
    b, c, title = row
    pays = list(
        await session.scalars(
            select(Payment).where(Payment.booking_id == b.id).order_by(Payment.created_at)
        )
    )
    base = _row(b, c, title).model_dump()
    return BookingDetail(
        **base,
        customer_email=c.email,
        event_type=b.event_type,
        venue_address=b.venue_address,
        people_count=b.people_count,
        notes=b.notes,
        subtotal_paise=b.subtotal_paise,
        discount_paise=b.discount_paise,
        travel_fee_paise=b.travel_fee_paise,
        payments=[
            PaymentRow(
                id=p.id,
                provider=p.provider,
                status=p.status,
                method=p.method,
                amount_paise=p.amount_paise,
                paid_at=p.paid_at,
            )
            for p in pays
        ],
    )


@router.get("/{booking_id}", response_model=BookingDetail)
async def get_booking(
    booking_id: uuid.UUID,
    _: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> BookingDetail:
    return await _detail(session, booking_id)


async def _act(
    session: AsyncSession, booking_id: uuid.UUID, user: User, action: str, reason: str | None
):
    try:
        booking = await svc.lock_booking(session, booking_id)
        await svc.transition(session, booking, action, user, reason)
        await session.commit()
    except svc.AdminActionError as e:
        await session.rollback()
        raise HTTPException(e.http_status, {"code": e.code, "message": e.message}) from e
    if booking.booking_type == "class":
        await revalidate("classes")
    return await _detail(session, booking_id)


@router.post("/{booking_id}/approve", response_model=BookingDetail)
async def approve(
    booking_id: uuid.UUID,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    """Request-mode bookings: accept the date and open a time-limited payment window."""
    return await _act(session, booking_id, user, "approve", None)


@router.post("/{booking_id}/reject", response_model=BookingDetail)
async def reject(
    booking_id: uuid.UUID,
    body: ReasonIn,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    return await _act(session, booking_id, user, "reject", body.reason)


@router.post("/{booking_id}/cancel", response_model=BookingDetail)
async def cancel(
    booking_id: uuid.UUID,
    body: ReasonIn,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    return await _act(session, booking_id, user, "cancel", body.reason)


@router.post("/{booking_id}/complete", response_model=BookingDetail)
async def complete(
    booking_id: uuid.UUID,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    return await _act(session, booking_id, user, "complete", None)


@router.post("/{booking_id}/no-show", response_model=BookingDetail)
async def no_show(
    booking_id: uuid.UUID,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    return await _act(session, booking_id, user, "no_show", None)


@router.post("/{booking_id}/payments", response_model=BookingDetail, status_code=201)
async def record_payment(
    booking_id: uuid.UUID,
    body: OfflinePaymentIn,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    """Record cash / UPI / bank / card taken in person (balance or advance)."""
    try:
        booking = await svc.lock_booking(session, booking_id)
        await svc.record_offline_payment(
            session,
            booking,
            user,
            amount_paise=body.amount_paise,
            method=body.method,
            note=body.note,
        )
        await session.commit()
    except svc.AdminActionError as e:
        await session.rollback()
        raise HTTPException(e.http_status, {"code": e.code, "message": e.message}) from e
    if booking.booking_type == "class":
        await revalidate("classes")
    return await _detail(session, booking_id)
