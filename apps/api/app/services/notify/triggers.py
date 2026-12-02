"""Event hooks. Each one only QUEUES messages (same transaction as the event), so a slow or failing
provider can never break a booking or payment. Delivery is done by the worker (dispatch_due)."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.models import Booking, Class, ClassBatch, Customer, Enquiry, Service
from app.services import analytics
from app.services.availability import IST
from app.services.notify.core import money, notify


async def _title_and_location(session: AsyncSession, b: Booking) -> tuple[str, str | None]:
    if b.booking_type == "service":
        svc = await session.get(Service, b.service_id)
        return (svc.name if svc else "Appointment"), b.venue_address
    batch = await session.get(ClassBatch, b.class_batch_id)
    klass = await session.get(Class, batch.class_id) if batch else None
    return (klass.name if klass else "Class"), (batch.venue if batch else None)


def _date_text(b: Booking) -> str:
    if b.start_at:
        return b.start_at.astimezone(IST).strftime("%a %d %b %Y, %I:%M %p")
    return b.event_date.strftime("%a %d %b %Y") if b.event_date else ""


async def booking_ctx(session: AsyncSession, b: Booking) -> tuple[Customer, dict]:
    cust = await session.get(Customer, b.customer_id)
    assert cust is not None
    title, location = await _title_and_location(session, b)
    site = get_settings().site_url.rstrip("/")
    balance = b.total_paise - b.paid_paise
    ctx = {
        "name": cust.name,
        "customer": cust.name,
        "phone": cust.phone,
        "title": title,
        "ref": b.ref_code,
        "date_text": _date_text(b),
        "link": f"{site}/booking/{b.ref_code}",
        "admin_url": f"{site}/admin",
        "paid_text": money(b.paid_paise),
        "advance_text": money(b.advance_paise - b.paid_paise),
        "balance_text": money(balance) if balance > 0 else "",
        "ics": {
            "title": title,
            "location": location,
            "start_at": b.start_at.isoformat() if b.start_at else None,
            "end_at": b.end_at.isoformat() if b.end_at else None,
            "event_date": b.event_date.isoformat() if b.event_date else None,
        },
    }
    return cust, ctx


async def on_booking_created(session: AsyncSession, b: Booking) -> None:
    cust, ctx = await booking_ctx(session, b)
    kind = (
        "class"
        if b.booking_type == "class"
        else ("request" if b.status == "pending_approval" else "instant")
    )
    ctx["kind"] = kind
    await notify(session, "booking_received", ctx, customer=cust, booking_id=b.id)
    await notify(session, "owner_new_booking", ctx, booking_id=b.id)


async def on_request_approved(session: AsyncSession, b: Booking) -> None:
    cust, ctx = await booking_ctx(session, b)
    ctx["hold_hours"] = get_settings().approval_hold_hours
    # suffix by hold expiry so a re-approval (new window) is announced again
    await notify(
        session,
        "request_approved",
        ctx,
        customer=cust,
        booking_id=b.id,
        suffix=str(b.hold_expires_at.timestamp()) if b.hold_expires_at else "",
    )


async def on_payment_confirmed(session: AsyncSession, b: Booking) -> None:
    cust, ctx = await booking_ctx(session, b)
    await notify(session, "payment_confirmed", ctx, customer=cust, booking_id=b.id)
    await notify(session, "owner_payment_received", ctx, booking_id=b.id)
    analytics.queue_purchase(session, b, cust)


async def on_booking_cancelled(session: AsyncSession, b: Booking, reason: str | None) -> None:
    cust, ctx = await booking_ctx(session, b)
    ctx.update(reason=reason, paid=b.paid_paise > 0)
    await notify(session, "booking_cancelled", ctx, customer=cust, booking_id=b.id)


async def on_refund_issued(
    session: AsyncSession, b: Booking, amount_paise: int, online: bool, key: str = ""
) -> None:
    cust, ctx = await booking_ctx(session, b)
    ctx.update(amount_text=money(amount_paise), online=online)
    await notify(
        session,
        "refund_issued",
        ctx,
        customer=cust,
        booking_id=b.id,
        suffix=key or f"{amount_paise}:{b.paid_paise}",
    )


async def on_enquiry_created(session: AsyncSession, e: Enquiry) -> None:
    site = get_settings().site_url.rstrip("/")
    ctx = {
        "name": e.name,
        "phone": e.phone,
        "interest": e.service_interest,
        "message": (e.message or "")[:300],
        "date_text": e.event_date.strftime("%d %b %Y") if e.event_date else "",
        "ref": str(e.id),
        "admin_url": f"{site}/admin/enquiries",
    }
    await notify(session, "owner_new_enquiry", ctx, suffix=str(e.id))
    analytics.queue_lead(session, e)
    if (
        e.email
    ):  # the enquiry form has no WhatsApp consent, so the acknowledgement goes by email only
        ack = Customer(name=e.name, phone=e.phone, email=e.email, whatsapp_opt_in=False)
        await notify(session, "enquiry_received", ctx, customer=ack, suffix=str(e.id))
