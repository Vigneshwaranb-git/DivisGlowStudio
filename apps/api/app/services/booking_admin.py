"""Admin actions on bookings. Every transition is validated against ALLOWED, audited, and keeps the
capacity rules intact (approving re-checks the slot under the row lock new bookings use)."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.models import AuditLog, Booking, Payment, User
from app.services import referrals
from app.services.booking import has_capacity
from app.services.notify import triggers

# action -> {from_status: to_status}
ALLOWED: dict[str, dict[str, str]] = {
    "approve": {"pending_approval": "awaiting_payment", "awaiting_payment": "awaiting_payment"},
    "reject": {"pending_approval": "cancelled", "awaiting_payment": "cancelled"},
    "cancel": {
        "held": "cancelled",
        "pending_approval": "cancelled",
        "awaiting_payment": "cancelled",
        "confirmed": "cancelled",
    },
    "complete": {"confirmed": "completed"},
    "no_show": {"confirmed": "no_show"},
}
OFFLINE_METHODS = ("cash", "upi", "bank", "card")


class AdminActionError(Exception):
    def __init__(self, code: str, message: str, http_status: int = 409):
        super().__init__(message)
        self.code, self.message, self.http_status = code, message, http_status


def _append_note(booking: Booking, note: str) -> None:
    stamp = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    booking.notes = f"{booking.notes or ''}\n[{stamp}] {note}".strip()


def audit(session: AsyncSession, user: User, action: str, booking: Booking, diff: dict) -> None:
    session.add(
        AuditLog(user_id=user.id, action=action, entity="booking", entity_id=booking.id, diff=diff)
    )


async def lock_booking(session: AsyncSession, booking_id: uuid.UUID) -> Booking:
    booking = await session.scalar(
        select(Booking).where(Booking.id == booking_id).with_for_update()
    )
    if booking is None:
        raise AdminActionError("not_found", "Booking not found", 404)
    return booking


async def transition(
    session: AsyncSession, booking: Booking, action: str, user: User, reason: str | None = None
) -> Booking:
    target = ALLOWED[action].get(booking.status)
    if target is None:
        raise AdminActionError(
            "invalid_transition",
            f"Can't {action.replace('_', ' ')} a booking that is {booking.status}",
        )
    before = booking.status
    now = datetime.now(UTC)

    if action == "approve":
        # The booking occupies its own slot while pending; for a re-approval (hold expired) the slot
        # may have been taken, so re-check capacity under the parent row lock.
        if not await has_capacity(session, booking):
            raise AdminActionError("slot_taken", "That date/slot has been taken by another booking")
        hours = get_settings().approval_hold_hours
        booking.hold_expires_at = now + timedelta(hours=hours)
    else:
        booking.hold_expires_at = None
        if action in ("reject", "cancel") and reason:
            _append_note(booking, f"{action}: {reason}")
        if action == "cancel" and booking.paid_paise > 0:
            _append_note(booking, f"REFUND DUE: customer paid {booking.paid_paise / 100:.2f} INR")
    booking.status = target
    audit(
        session,
        user,
        f"booking.{action}",
        booking,
        {
            "from": before,
            "to": target,
            "reason": reason,
            "hold_until": str(booking.hold_expires_at),
        },
    )
    if action == "approve":
        await triggers.on_request_approved(session, booking)
    elif action in ("reject", "cancel"):
        await triggers.on_booking_cancelled(session, booking, reason)
    return booking


async def record_offline_payment(
    session: AsyncSession,
    booking: Booking,
    user: User,
    *,
    amount_paise: int,
    method: str,
    note: str | None,
) -> Payment:
    if method not in OFFLINE_METHODS:
        raise AdminActionError(
            "invalid_method", f"Method must be one of {', '.join(OFFLINE_METHODS)}", 422
        )
    if booking.status not in ("held", "awaiting_payment", "confirmed"):
        raise AdminActionError(
            "invalid_transition",
            f"Can't record a payment on a booking that is {booking.status}"
            + (" (approve it first)" if booking.status == "pending_approval" else ""),
        )
    if amount_paise <= 0:
        raise AdminActionError("invalid_amount", "Amount must be positive", 422)
    if booking.paid_paise + amount_paise > booking.total_paise:
        raise AdminActionError(
            "overpayment", f"That would exceed the total ({booking.total_paise / 100:.2f} INR)", 422
        )

    payment = Payment(
        booking_id=booking.id,
        provider="offline",
        provider_order_id=f"offline-{uuid.uuid4()}",
        amount_paise=amount_paise,
        status="paid",
        method=method,
        raw={"recorded_by": str(user.id), "note": note},
        paid_at=datetime.now(UTC),
    )
    session.add(payment)
    before = booking.status
    booking.paid_paise += amount_paise

    if (
        booking.status in ("held", "awaiting_payment")
        and booking.paid_paise >= booking.advance_paise
    ):
        expired = booking.hold_expires_at is not None and booking.hold_expires_at <= datetime.now(
            UTC
        )
        if expired and not await has_capacity(session, booking):
            raise AdminActionError("slot_taken", "The hold expired and the slot was taken")
        booking.status = "confirmed"
        booking.hold_expires_at = None
        await referrals.grant_reward(session, booking)
        await triggers.on_payment_confirmed(session, booking)
    audit(
        session,
        user,
        "booking.record_payment",
        booking,
        {"amount_paise": amount_paise, "method": method, "from": before, "to": booking.status},
    )
    return payment
