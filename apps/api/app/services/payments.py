"""Razorpay integration. The webhook is the source of truth for payment status."""

import hashlib
import hmac
import logging
from datetime import UTC, datetime

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.models import Booking, Payment
from app.services.booking import has_capacity

log = logging.getLogger(__name__)
ORDERS_URL = "https://api.razorpay.com/v1/orders"


class PaymentConfigError(Exception):
    pass


def _hmac_hex(secret: str, message: bytes) -> str:
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def verify_checkout_signature(order_id: str, payment_id: str, signature: str) -> bool:
    secret = get_settings().razorpay_key_secret
    if not secret:
        return False
    expected = _hmac_hex(secret, f"{order_id}|{payment_id}".encode())
    return hmac.compare_digest(expected, signature)


def verify_webhook_signature(body: bytes, signature: str | None) -> bool:
    secret = get_settings().razorpay_webhook_secret
    if not secret or not signature:
        return False
    return hmac.compare_digest(_hmac_hex(secret, body), signature)


async def create_razorpay_order(
    amount_paise: int, receipt: str, transport: httpx.AsyncBaseTransport | None = None
) -> dict:
    s = get_settings()
    if not (s.razorpay_key_id and s.razorpay_key_secret):
        raise PaymentConfigError("Razorpay is not configured")
    if not s.is_production and not s.razorpay_key_id.startswith("rzp_test_"):
        # Safety net: a dev/staging machine must never be able to charge real money.
        raise PaymentConfigError(
            "Only Razorpay test keys (rzp_test_*) are allowed outside production"
        )
    async with httpx.AsyncClient(timeout=10, transport=transport) as client:
        r = await client.post(
            ORDERS_URL,
            auth=(s.razorpay_key_id, s.razorpay_key_secret),
            json={"amount": amount_paise, "currency": "INR", "receipt": receipt},
        )
    r.raise_for_status()
    return r.json()


async def handle_webhook_event(session: AsyncSession, event: dict) -> str:
    """Apply a verified Razorpay event. Idempotent: replays are no-ops. Returns a short outcome."""
    etype = event.get("event", "")
    entity = (event.get("payload", {}).get("payment", {}) or {}).get("entity", {})
    order_id = entity.get("order_id")
    payment_id = entity.get("id")
    if etype not in ("payment.captured", "payment.failed") or not order_id:
        return "ignored"

    payment = await session.scalar(
        select(Payment).where(Payment.provider_order_id == order_id).with_for_update()
    )
    if payment is None:
        return "unknown_order"
    if payment.status == "paid":
        return "duplicate"

    if etype == "payment.failed":
        payment.status = "failed"
        payment.raw = event
        # Release the hold now (don't make the next customer wait out the 10 minutes). If the
        # customer retries inside Razorpay Checkout and succeeds, the captured event re-confirms
        # when the slot is still free (see below).
        booking = await session.scalar(
            select(Booking).where(Booking.id == payment.booking_id).with_for_update()
        )
        if booking is not None and booking.status == "held":
            booking.hold_expires_at = datetime.now(UTC)
        return "failed"

    if int(entity.get("amount", -1)) != payment.amount_paise:
        log.error("razorpay amount mismatch for order %s", order_id)
        payment.raw = event
        return "amount_mismatch"

    payment.status = "paid"
    payment.provider_payment_id = payment_id
    payment.method = entity.get("method")
    payment.raw = event
    payment.paid_at = datetime.now(UTC)

    booking = await session.scalar(
        select(Booking).where(Booking.id == payment.booking_id).with_for_update()
    )
    if booking is None:
        return "paid_no_booking"
    booking.paid_paise += payment.amount_paise

    if booking.status in ("held", "awaiting_payment"):
        expired = (
            booking.status == "held"
            and booking.hold_expires_at is not None
            and booking.hold_expires_at <= datetime.now(UTC)
        )
        if expired and not await has_capacity(session, booking):
            # Paid after the hold lapsed and the slot is gone: needs a manual refund.
            booking.status = "cancelled"
            note = "PAID AFTER HOLD EXPIRED: refund required"
            booking.notes = f"{booking.notes or ''}\n{note}".strip()
            return "paid_slot_lost"
        booking.status = "confirmed"
        booking.hold_expires_at = None
        return "confirmed"
    if booking.status == "cancelled":
        note = "PAID WHILE CANCELLED: refund required"
        booking.notes = f"{booking.notes or ''}\n{note}".strip()
        return "paid_cancelled"
    return "recorded"
