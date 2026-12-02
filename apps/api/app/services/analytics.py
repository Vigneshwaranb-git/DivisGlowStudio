"""Server-side marketing events: Meta Conversions API (spec section 15).

The browser Pixel and this server call send the SAME `event_id`, so Meta counts each conversion once while still
getting the events that ad blockers hide from the browser. Rules:

- Only events from visitors who accepted analytics cookies (`tracking.consent`) are ever sent.
- Email and phone are SHA-256 hashed (Meta's normalisation) before they leave; nothing else personal is sent.
- Events are queued AFTER the database commit, to the worker, so a slow or failing Meta call can never break a
  booking or a payment. The default provider is `console` (logs only); `meta` needs META_PIXEL_ID + META_CAPI_TOKEN.
"""

import hashlib
import logging
import re
import time
from typing import Protocol

import httpx
from sqlalchemy import event
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import Booking, Customer, Enquiry

log = logging.getLogger(__name__)

_PENDING = "capi_pending"


# --- hashing (Meta normalisation) ------------------------------------------------------------------


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def hash_email(email: str | None) -> str | None:
    e = (email or "").strip().lower()
    return _sha256(e) if e else None


def hash_phone(phone: str | None) -> str | None:
    """Digits only, with the country code (a bare 10-digit Indian number gets 91)."""
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) == 10:
        digits = "91" + digits
    return _sha256(digits) if digits else None


# --- event building --------------------------------------------------------------------------------


def _fbc(tracking: dict) -> str | None:
    if tracking.get("fbc"):
        return tracking["fbc"]
    if tracking.get("fbclid"):  # Meta format: fb.<subdomain index>.<click time in ms>.<fbclid>
        return f"fb.1.{tracking.get('captured_at') or int(time.time() * 1000)}.{tracking['fbclid']}"
    return None


def build_event(
    name: str,
    event_id: str,
    tracking: dict,
    *,
    email: str | None,
    phone: str | None,
    source_url: str,
    value_paise: int | None = None,
    extra: dict | None = None,
) -> dict:
    user: dict = {}
    if em := hash_email(email):
        user["em"] = [em]
    if ph := hash_phone(phone):
        user["ph"] = [ph]
    if tracking.get("fbp"):
        user["fbp"] = tracking["fbp"]
    if fbc := _fbc(tracking):
        user["fbc"] = fbc
    custom: dict = dict(extra or {})
    if value_paise is not None:
        custom["value"] = round(
            value_paise / 100, 2
        )  # integer paise in the database; rupees only in this payload
        custom["currency"] = "INR"
    return {
        "event_name": name,
        "event_time": int(time.time()),
        "event_id": event_id,
        "action_source": "website",
        "event_source_url": source_url,
        "user_data": user,
        "custom_data": custom,
    }


def _site() -> str:
    return get_settings().site_url.rstrip("/")


def queue(session, ev: dict | None) -> None:
    """Hold an event until the surrounding transaction commits (dropped on rollback)."""
    if ev is not None:
        session.sync_session.info.setdefault(_PENDING, []).append(ev)


def queue_purchase(session, booking: Booking, customer: Customer) -> None:
    tracking = booking.tracking or {}
    if not tracking.get("consent"):
        return
    queue(
        session,
        build_event(
            "Purchase",
            f"booking_confirmed:{booking.ref_code}",  # the browser Pixel uses the same id on the booking page
            tracking,
            email=customer.email,
            phone=customer.phone,
            source_url=f"{_site()}/booking/{booking.ref_code}",
            value_paise=booking.paid_paise,
            extra={"order_id": booking.ref_code},
        ),
    )


def queue_lead(session, enquiry: Enquiry) -> None:
    tracking = enquiry.tracking or {}
    if not tracking.get("consent"):
        return
    queue(
        session,
        build_event(
            "Lead",
            tracking.get("event_id") or f"enquiry:{enquiry.id}",
            tracking,
            email=enquiry.email,
            phone=enquiry.phone,
            source_url=f"{_site()}{tracking.get('landing_path') or '/contact'}",
            extra={"content_name": enquiry.service_interest or "enquiry"},
        ),
    )


# --- sending ---------------------------------------------------------------------------------------


class CapiProvider(Protocol):
    async def send(self, events: list[dict]) -> None: ...


class ConsoleCapi:
    """Default: logs what WOULD be sent (hashed), sends nothing. `sent` is for tests."""

    sent: list[dict] = []

    async def send(self, events: list[dict]) -> None:
        for e in events:
            self.sent.append(e)
            log.info(
                "[capi:console] %s id=%s value=%s",
                e["event_name"],
                e["event_id"],
                e["custom_data"].get("value"),
            )


class MetaCapi:
    def __init__(self, pixel_id: str, token: str, version: str, test_code: str = "") -> None:
        self.pixel_id, self.token, self.version, self.test_code = (
            pixel_id,
            token,
            version,
            test_code,
        )

    async def send(self, events: list[dict]) -> None:
        # The token goes in the body, not the URL, so it can never show up in an error message or access log.
        body: dict = {"data": events, "access_token": self.token}
        if self.test_code:
            body["test_event_code"] = self.test_code
        async with httpx.AsyncClient(timeout=10) as client:
            res = await client.post(
                f"https://graph.facebook.com/{self.version}/{self.pixel_id}/events", json=body
            )
        if res.status_code >= 400:
            raise RuntimeError(
                f"Meta Conversions API returned HTTP {res.status_code}: {res.text[:200]}"
            )


_console = ConsoleCapi()


def get_provider() -> CapiProvider:
    s = get_settings()
    if s.analytics_capi_provider == "meta":
        if s.meta_pixel_id and s.meta_capi_token:
            return MetaCapi(
                s.meta_pixel_id, s.meta_capi_token, s.meta_api_version, s.meta_capi_test_event_code
            )
        log.warning(
            "ANALYTICS_CAPI_PROVIDER=meta but META_PIXEL_ID / META_CAPI_TOKEN are not set: using console"
        )
    return _console


async def deliver(events: list[dict]) -> int:
    """Called by the worker task. Raises on failure so Celery retries."""
    await get_provider().send(events)
    return len(events)


def _enqueue(events: list[dict]) -> None:
    try:
        from app.workers.tasks import capi_send

        capi_send.apply_async(args=[events], retry=False, connection_timeout=2)
    except Exception as exc:  # noqa: BLE001 - tracking must never break a booking
        log.warning("could not queue %d conversion event(s): %s", len(events), exc)


@event.listens_for(Session, "after_commit")
def _flush_after_commit(session: Session) -> None:
    events = session.info.pop(_PENDING, None)
    if events:
        _enqueue(events)


@event.listens_for(Session, "after_soft_rollback")
def _drop_after_rollback(session: Session, previous_transaction) -> None:  # noqa: ANN001
    if previous_transaction.parent is None:  # the outermost transaction: everything queued in it is void
        session.info.pop(_PENDING, None)
