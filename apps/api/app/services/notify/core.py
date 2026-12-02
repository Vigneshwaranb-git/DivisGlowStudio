"""Outbox: queue notifications in the same transaction as the event, then deliver with retries.

notify(...)        queue rows (one per channel), idempotent via `dedupe_key`
dispatch_due(...)  claim due rows (safe with several workers), send, record the outcome, back off
schedule_daily(..) reminders, thank-yous and the owner's morning summary (idempotent)
"""

import logging
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.models import (
    Booking,
    Class,
    ClassBatch,
    Customer,
    Enquiry,
    Notification,
    Service,
    ServiceCategory,
    SiteSetting,
)
from app.services.availability import IST, today_ist
from app.services.notify.providers import (
    Outbound,
    PermanentSendError,
    SendError,
    get_provider,
)
from app.services.notify.templates import TEMPLATES

log = logging.getLogger("notify")

# attempt n failed -> wait BACKOFF[n-1] before the next try (then give up at notify_max_attempts)
BACKOFF = [
    timedelta(minutes=1),
    timedelta(minutes=5),
    timedelta(minutes=30),
    timedelta(hours=2),
    timedelta(hours=12),
]
CLAIM_TIMEOUT = timedelta(minutes=10)  # a worker that dies mid-send releases the row after this


def money(paise: int) -> str:
    return f"Rs {paise / 100:,.2f}".replace(".00", "")


def _wa_number(phone: str) -> str:
    digits = "".join(ch for ch in phone if ch.isdigit())
    return digits if len(digits) > 10 else f"91{digits}"


def _at_ist(day: date, hour: int) -> datetime:
    return datetime(day.year, day.month, day.day, hour, 0, tzinfo=IST).astimezone(UTC)


# ------------------------------------------------------------------------------------- queueing


async def _owner_contacts(session: AsyncSession) -> tuple[str | None, str | None]:
    s = get_settings()
    row = await session.get(SiteSetting, "business")
    biz = row.value if row and isinstance(row.value, dict) else {}
    email = s.owner_email or biz.get("email") or None
    wa = s.owner_whatsapp or biz.get("whatsapp") or None
    return email, wa


async def _queue(
    session: AsyncSession,
    *,
    template: str,
    channel: str,
    to: str | None,
    ctx: dict,
    dedupe: str,
    booking_id=None,
    when: datetime | None = None,
    skip_reason: str | None = None,
) -> bool:
    """Insert one row unless the dedupe key already exists. Returns True if newly queued."""
    now = datetime.now(UTC)
    status = "queued" if (to and not skip_reason) else "skipped"
    values = {
        "booking_id": booking_id,
        "channel": channel,
        "template": template,
        "to_address": to or "-",
        "status": status,
        "attempts": 0,
        "next_attempt_at": when or now,
        "payload": {"ctx": ctx},
        "dedupe_key": dedupe,
        "error": None if status == "queued" else (skip_reason or "no address for this channel"),
    }
    stmt = (
        pg_insert(Notification)
        .values(**values)
        .on_conflict_do_nothing(index_elements=["dedupe_key"])
    )
    res = await session.execute(stmt)
    return bool(res.rowcount)  # type: ignore[attr-defined]


async def notify(
    session: AsyncSession,
    template: str,
    ctx: dict,
    *,
    customer: Customer | None = None,
    booking_id=None,
    suffix: str = "",
    when: datetime | None = None,
) -> int:
    """Queue `template` on every applicable channel. Customer messages go to WhatsApp (only if the
    customer opted in) and email (if they gave one); owner messages go to the owner's contacts."""
    if template not in TEMPLATES:
        raise KeyError(f"Unknown notification template: {template}")
    audience = TEMPLATES[template].audience
    key = f"{template}:{booking_id or ctx.get('ref') or ''}:{suffix}"
    queued = 0
    targets: list[tuple[str, str | None, str | None]]
    if audience == "owner":
        email, wa = await _owner_contacts(session)
        targets = [
            ("whatsapp", _wa_number(wa) if wa else None, "owner WhatsApp number not set"),
            ("email", email, "owner email not set"),
        ]
    else:
        assert customer is not None, "customer messages need a customer"
        targets = [
            ("whatsapp", _wa_number(customer.phone) if customer.phone else None, None),
            ("email", customer.email, None),
        ]
    for channel, to, why in targets:
        skip = why if not to else None
        if audience == "customer" and channel == "whatsapp" and not customer.whatsapp_opt_in:  # type: ignore[union-attr]
            skip = "customer did not opt in to WhatsApp"
        if audience == "customer" and channel == "email" and not to:
            skip = "customer has no email"
        queued += await _queue(
            session,
            template=template,
            channel=channel,
            to=to,
            ctx=ctx,
            dedupe=f"{key}:{channel}",
            booking_id=booking_id,
            when=when,
            skip_reason=skip,
        )
    return queued


# ------------------------------------------------------------------------------------- delivery


@dataclass
class DispatchStats:
    sent: int = 0
    retried: int = 0
    failed: int = 0


def render(row: Notification) -> Outbound:
    tdef = TEMPLATES[row.template]
    ctx = (row.payload or {}).get("ctx", {})
    r = tdef.render(ctx)
    return Outbound(
        channel=row.channel,
        to=row.to_address,
        template=row.template,
        subject=r.subject,
        text=r.text,
        html=r.html,
        wa_template=tdef.wa_name,
        wa_params=r.wa_params,
        attachments=r.attachments if row.channel == "email" else [],
    )


async def _claim(session: AsyncSession, now: datetime, limit: int) -> list[Notification]:
    """Take due rows. SKIP LOCKED lets several workers run side by side without double-sending; the
    claim is committed immediately, so a row is never held in a long transaction while sending."""
    rows = list(
        await session.scalars(
            select(Notification)
            .where(
                Notification.status.in_(("queued", "retry", "sending")),
                Notification.next_attempt_at <= now,
            )
            .order_by(Notification.next_attempt_at)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
    )
    for row in rows:
        row.status = "sending"
        row.next_attempt_at = now + CLAIM_TIMEOUT
    await session.commit()
    return rows


async def dispatch_due(
    session: AsyncSession, *, now: datetime | None = None, limit: int = 50
) -> DispatchStats:
    now = now or datetime.now(UTC)
    max_attempts = get_settings().notify_max_attempts
    stats = DispatchStats()
    for row in await _claim(session, now, limit):
        row.attempts += 1
        try:
            outbound = render(row)
            provider = get_provider(row.channel)
            row.provider = provider.name
            msg_id = await provider.send(outbound)
        except PermanentSendError as e:
            row.status, row.error = "failed", str(e)[:500]
            stats.failed += 1
        except SendError as e:
            row.error = str(e)[:500]
            if row.attempts >= max_attempts:
                row.status = "failed"
                stats.failed += 1
            else:
                row.status = "retry"
                row.next_attempt_at = now + BACKOFF[min(row.attempts, len(BACKOFF)) - 1]
                stats.retried += 1
        except Exception as e:  # noqa: BLE001 - a bad template must not stop the whole batch
            log.exception("notification %s crashed while sending", row.id)
            row.status, row.error = "failed", f"{e.__class__.__name__}: {e}"[:500]
            stats.failed += 1
        else:
            row.status, row.error, row.provider_msg_id, row.sent_at = "sent", None, msg_id, now
            row.payload = {**(row.payload or {}), "rendered": outbound.text[:2000]}
            stats.sent += 1
        await session.commit()
    return stats


async def retry_failed(session: AsyncSession, notification_id) -> bool:
    res = await session.execute(
        update(Notification)
        .where(Notification.id == notification_id, Notification.status == "failed")
        .values(status="queued", attempts=0, error=None, next_attempt_at=datetime.now(UTC))
    )
    await session.commit()
    return bool(res.rowcount)  # type: ignore[attr-defined]


# ------------------------------------------------------------------------------------- scheduled


async def schedule_daily(session: AsyncSession, *, now: datetime | None = None) -> dict[str, int]:
    """Queue today's reminders (09:00 IST), yesterday's thank-yous (10:00 IST), the owner summary.
    Safe to run more than once a day: every row has a dedupe key."""
    now = now or datetime.now(UTC)
    today = now.astimezone(IST).date()
    s = get_settings()
    site = s.site_url.rstrip("/")
    counts = {"reminders": 0, "thank_yous": 0, "summary": 0}

    async def ctx_for(b: Booking, cust: Customer, title: str) -> dict:
        return {
            "name": cust.name,
            "title": title,
            "ref": b.ref_code,
            "date_text": b.event_date.strftime("%a %d %b %Y") if b.event_date else "",
            "link": f"{site}/booking/{b.ref_code}",
        }

    base = (
        select(
            Booking,
            Customer,
            func.coalesce(Service.name, Class.name, "Booking"),
            ServiceCategory.slug,
        )
        .join(Customer, Customer.id == Booking.customer_id)
        .outerjoin(Service, Service.id == Booking.service_id)
        .outerjoin(ServiceCategory, ServiceCategory.id == Service.category_id)
        .outerjoin(ClassBatch, ClassBatch.id == Booking.class_batch_id)
        .outerjoin(Class, Class.id == ClassBatch.class_id)
    )

    # reminders: bridal 7/2/1 days, every other service and classes 1 day
    for b, cust, title, cat in await session.execute(
        base.where(
            Booking.status == "confirmed",
            Booking.event_date.in_([today + timedelta(days=d) for d in (1, 2, 7)]),
        )
    ):
        if b.event_date is None:
            continue
        days = (b.event_date - today).days
        if days != 1 and not (cat == "bridal" and b.booking_type == "service"):
            continue
        ctx = {**await ctx_for(b, cust, title), "days": days}
        counts["reminders"] += await notify(
            session,
            "booking_reminder",
            ctx,
            customer=cust,
            booking_id=b.id,
            suffix=f"d{days}",
            when=max(now, _at_ist(today, 9)),
        )
    # thank-you + review link the day after
    review_row = await session.get(SiteSetting, "business")
    social = (
        ((review_row.value or {}).get("social") or {})
        if review_row and isinstance(review_row.value, dict)
        else {}
    )
    review_url = social.get("google_reviews") or f"{site}/reviews"
    for b, cust, title, _cat in await session.execute(
        base.where(
            Booking.status.in_(("confirmed", "completed")),
            Booking.event_date == today - timedelta(days=1),
        )
    ):
        ctx = {**await ctx_for(b, cust, title), "review_url": review_url}
        counts["thank_yous"] += await notify(
            session,
            "thank_you_review",
            ctx,
            customer=cust,
            booking_id=b.id,
            when=max(now, _at_ist(today, 10)),
        )

    # owner's morning summary
    todays = [
        f"{t} for {c.name}"
        for _b, c, t, _cat in await session.execute(
            base.where(Booking.status == "confirmed", Booking.event_date == today).order_by(
                Booking.start_at
            )
        )
    ]

    async def count(*where) -> int:
        return int(
            await session.scalar(select(func.count()).select_from(Booking).where(*where)) or 0
        )

    ctx = {
        "date_text": today.strftime("%A %d %B %Y"),
        "today_lines": todays,
        "tomorrow_count": await count(
            Booking.status == "confirmed", Booking.event_date == today + timedelta(days=1)
        ),
        "pending_approvals": await count(Booking.status == "pending_approval"),
        "awaiting_payment": await count(Booking.status == "awaiting_payment"),
        "new_enquiries": int(
            await session.scalar(
                select(func.count()).select_from(Enquiry).where(Enquiry.status == "new")
            )
            or 0
        ),
        "admin_url": f"{site}/admin",
    }
    counts["summary"] = await notify(
        session, "owner_daily_summary", ctx, suffix=today.isoformat(), when=now
    )
    await session.commit()
    return counts


__all__ = ["notify", "dispatch_due", "schedule_daily", "retry_failed", "money", "today_ist"]
