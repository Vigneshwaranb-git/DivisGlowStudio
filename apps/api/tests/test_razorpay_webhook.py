"""Razorpay (TEST MODE ONLY): the webhook is the source of truth for payment status.

No test here talks to Razorpay: order creation is faked and webhooks are signed locally with the
test webhook secret from the `razorpay_env` fixture (rzp_test_* keys).
"""

import asyncio
import hashlib
import hmac
import json
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import func, select

from app.db.models import Booking, Payment
from app.services import payments
from tests.booking_helpers import customer, make_batch, make_service, service_payload

WEBHOOK_SECRET = b"whsec_test_secret"


def sign(body: bytes, secret: bytes = WEBHOOK_SECRET) -> str:
    return hmac.new(secret, body, hashlib.sha256).hexdigest()


def event(kind: str, order_id: str, amount: int, payment_id: str = "pay_TEST1") -> bytes:
    entity = {"id": payment_id, "order_id": order_id, "amount": amount, "method": "upi"}
    return json.dumps({"event": kind, "payload": {"payment": {"entity": entity}}}).encode()


async def deliver(client, body: bytes, signature: str | None = None):
    headers = {"X-Razorpay-Signature": signature if signature is not None else sign(body)}
    return await client.post("/api/v1/webhooks/razorpay", content=body, headers=headers)


@pytest.fixture
def fake_order(monkeypatch):
    counter = iter(range(1, 100))

    async def create(amount_paise, receipt, **kw):
        return {"id": f"order_TEST{next(counter)}", "amount": amount_paise, "receipt": receipt}

    monkeypatch.setattr(payments, "create_razorpay_order", create)


async def start_payment(db, client, fake_order, i=1, **service_kw):
    """Create a held booking and its Razorpay order. Returns (booking_json, order_json)."""
    svc = service_kw.pop("svc", None) or await make_service(db, **service_kw)
    r = await client.post("/api/v1/bookings", json=service_payload(svc.id, i))
    assert r.status_code == 201, r.text
    booking = r.json()
    r = await client.post(
        f"/api/v1/bookings/{booking['ref_code']}/payment-order", params={"phone": customer(i)["phone"]}
    )
    assert r.status_code == 200, r.text
    return booking, r.json(), svc


async def get_booking(db, ref):
    async with db() as s:
        return await s.scalar(select(Booking).where(Booking.ref_code == ref))


# --- signature verification ---------------------------------------------------------------------


async def test_valid_signature_confirms_the_booking(db, client, fake_order):
    booking, order, _ = await start_payment(db, client, fake_order)
    body = event("payment.captured", order["order_id"], order["amount_paise"])

    r = await deliver(client, body)
    assert r.status_code == 200 and r.json() == {"status": "confirmed"}

    b = await get_booking(db, booking["ref_code"])
    assert b.status == "confirmed"
    assert b.paid_paise == booking["advance_paise"]
    assert b.hold_expires_at is None  # no longer expiring
    async with db() as s:
        p = await s.scalar(select(Payment).where(Payment.provider_order_id == order["order_id"]))
    assert p.status == "paid" and p.provider_payment_id == "pay_TEST1" and p.method == "upi"
    assert p.paid_at is not None


@pytest.mark.parametrize(
    "signature",
    ["", "deadbeef", "0" * 64, sign(b"some other payload")],
    ids=["empty", "garbage", "wrong-hmac", "signature-for-another-body"],
)
async def test_bad_signature_is_rejected_and_changes_nothing(db, client, fake_order, signature):
    booking, order, _ = await start_payment(db, client, fake_order)
    body = event("payment.captured", order["order_id"], order["amount_paise"])

    r = await client.post(
        "/api/v1/webhooks/razorpay", content=body, headers={"X-Razorpay-Signature": signature}
    )
    assert r.status_code == 400

    b = await get_booking(db, booking["ref_code"])
    assert b.status == "held" and b.paid_paise == 0
    async with db() as s:
        assert (await s.scalar(select(Payment.status))) == "created"


async def test_missing_signature_header_is_rejected(db, client, fake_order):
    _, order, _ = await start_payment(db, client, fake_order)
    body = event("payment.captured", order["order_id"], order["amount_paise"])
    assert (await client.post("/api/v1/webhooks/razorpay", content=body)).status_code == 400


async def test_signature_signed_with_the_wrong_secret_is_rejected(db, client, fake_order):
    _, order, _ = await start_payment(db, client, fake_order)
    body = event("payment.captured", order["order_id"], order["amount_paise"])
    r = await deliver(client, body, sign(body, secret=b"attacker-guess"))
    assert r.status_code == 400


async def test_tampered_body_fails_even_with_a_once_valid_signature(db, client, fake_order):
    booking, order, _ = await start_payment(db, client, fake_order)
    real = event("payment.captured", order["order_id"], order["amount_paise"])
    forged = event("payment.captured", order["order_id"], 1)  # attacker edits the amount
    assert (await deliver(client, forged, sign(real))).status_code == 400
    assert (await get_booking(db, booking["ref_code"])).status == "held"


async def test_webhooks_are_refused_when_no_secret_is_configured(db, client, fake_order, monkeypatch):
    _, order, _ = await start_payment(db, client, fake_order)
    monkeypatch.setenv("RAZORPAY_WEBHOOK_SECRET", "")
    from app.core.config import get_settings

    get_settings.cache_clear()
    body = event("payment.captured", order["order_id"], order["amount_paise"])
    assert (await deliver(client, body, sign(body, b""))).status_code == 400


# --- idempotency --------------------------------------------------------------------------------


async def test_duplicate_event_is_a_no_op(db, client, fake_order):
    booking, order, _ = await start_payment(db, client, fake_order)
    body = event("payment.captured", order["order_id"], order["amount_paise"])

    first = await deliver(client, body)
    again = await deliver(client, body)
    third = await deliver(client, body)
    assert first.json() == {"status": "confirmed"}
    assert again.status_code == third.status_code == 200  # 200 so Razorpay stops retrying
    assert again.json() == third.json() == {"status": "duplicate"}

    b = await get_booking(db, booking["ref_code"])
    assert b.paid_paise == booking["advance_paise"]  # counted once, not three times
    async with db() as s:
        assert await s.scalar(select(func.count()).select_from(Payment)) == 1


async def test_simultaneous_duplicate_deliveries_still_count_once(db, client, fake_order):
    booking, order, _ = await start_payment(db, client, fake_order)
    body = event("payment.captured", order["order_id"], order["amount_paise"])
    responses = await asyncio.gather(*(deliver(client, body) for _ in range(6)))
    outcomes = sorted(r.json()["status"] for r in responses)
    assert outcomes == ["confirmed"] + ["duplicate"] * 5
    assert (await get_booking(db, booking["ref_code"])).paid_paise == booking["advance_paise"]


async def test_amount_mismatch_never_confirms(db, client, fake_order):
    booking, order, _ = await start_payment(db, client, fake_order)
    body = event("payment.captured", order["order_id"], order["amount_paise"] - 1)
    assert (await deliver(client, body)).json() == {"status": "amount_mismatch"}
    b = await get_booking(db, booking["ref_code"])
    assert b.status == "held" and b.paid_paise == 0


async def test_unknown_order_and_unrelated_events_are_acknowledged_and_ignored(db, client):
    r = await deliver(client, event("payment.captured", "order_DOES_NOT_EXIST", 100))
    assert r.status_code == 200 and r.json() == {"status": "unknown_order"}
    other = json.dumps({"event": "settlement.processed", "payload": {}}).encode()
    assert (await deliver(client, other)).json() == {"status": "ignored"}


# --- payment failure releases the hold -----------------------------------------------------------


async def test_payment_failure_releases_the_hold_so_the_slot_reopens(db, client, fake_order):
    booking, order, svc = await start_payment(db, client, fake_order, i=1)
    # customer 2 cannot take the date while the hold is live
    blocked = await client.post("/api/v1/bookings", json=service_payload(svc.id, 2))
    assert blocked.status_code == 409

    body = event("payment.failed", order["order_id"], order["amount_paise"], "pay_FAIL1")
    r = await deliver(client, body)
    assert r.status_code == 200 and r.json() == {"status": "failed"}

    b = await get_booking(db, booking["ref_code"])
    assert b.paid_paise == 0 and b.status != "confirmed"
    assert b.hold_expires_at is not None and b.hold_expires_at <= datetime.now(UTC)
    async with db() as s:
        assert (await s.scalar(select(Payment.status))) == "failed"

    # the slot is free again
    taken = await client.post("/api/v1/bookings", json=service_payload(svc.id, 2))
    assert taken.status_code == 201


async def test_failed_payment_cannot_be_retried_on_the_released_hold(db, client, fake_order):
    booking, order, _ = await start_payment(db, client, fake_order)
    await deliver(client, event("payment.failed", order["order_id"], order["amount_paise"]))
    r = await client.post(
        f"/api/v1/bookings/{booking['ref_code']}/payment-order",
        params={"phone": customer(1)["phone"]},
    )
    assert r.status_code == 409 and r.json()["detail"]["code"] == "hold_expired"


async def test_failure_after_success_never_undoes_a_paid_booking(db, client, fake_order):
    booking, order, _ = await start_payment(db, client, fake_order)
    await deliver(client, event("payment.captured", order["order_id"], order["amount_paise"]))
    late_fail = event("payment.failed", order["order_id"], order["amount_paise"], "pay_OTHER")
    assert (await deliver(client, late_fail)).json() == {"status": "duplicate"}
    b = await get_booking(db, booking["ref_code"])
    assert b.status == "confirmed" and b.paid_paise == booking["advance_paise"]


async def test_late_success_after_release_reconfirms_if_the_slot_is_still_free(db, client, fake_order):
    booking, order, _ = await start_payment(db, client, fake_order)
    await deliver(client, event("payment.failed", order["order_id"], order["amount_paise"]))
    # customer retried inside Razorpay's checkout and it went through
    r = await deliver(client, event("payment.captured", order["order_id"], order["amount_paise"]))
    assert r.status_code == 200
    b = await get_booking(db, booking["ref_code"])
    assert b.status == "confirmed"


async def test_late_success_after_slot_was_taken_cancels_and_flags_a_refund(db, client, fake_order):
    booking, order, svc = await start_payment(db, client, fake_order, i=1)
    await deliver(client, event("payment.failed", order["order_id"], order["amount_paise"]))
    assert (await client.post("/api/v1/bookings", json=service_payload(svc.id, 2))).status_code == 201

    r = await deliver(client, event("payment.captured", order["order_id"], order["amount_paise"]))
    assert r.json() == {"status": "paid_slot_lost"}
    b = await get_booking(db, booking["ref_code"])
    assert b.status == "cancelled" and "refund required" in (b.notes or "").lower()


async def test_hold_that_times_out_without_any_webhook_also_frees_the_slot(db, client, fake_order):
    booking, _, svc = await start_payment(db, client, fake_order, i=1)
    async with db() as s:
        b = await s.scalar(select(Booking).where(Booking.ref_code == booking["ref_code"]))
        b.hold_expires_at = datetime.now(UTC) - timedelta(seconds=1)
        await s.commit()
    assert (await client.post("/api/v1/bookings", json=service_payload(svc.id, 2))).status_code == 201


# --- class enrolment, full payment --------------------------------------------------------------


async def test_class_enrolment_is_confirmed_by_full_payment_webhook(db, client, fake_order):
    batch = await make_batch(db, capacity=3, fee=250_000)
    r = await client.post(
        "/api/v1/bookings",
        json={"booking_type": "class", "class_batch_id": str(batch.id),
              "customer": customer(4), "accept_policies": True},
    )
    booking = r.json()
    assert booking["total_paise"] == booking["advance_paise"] == 250_000  # classes: full fee
    order = (
        await client.post(
            f"/api/v1/bookings/{booking['ref_code']}/payment-order",
            params={"phone": customer(4)["phone"]},
        )
    ).json()
    assert order["amount_paise"] == 250_000
    await deliver(client, event("payment.captured", order["order_id"], 250_000))
    assert (await get_booking(db, booking["ref_code"])).status == "confirmed"


# --- checkout callback (never the source of truth) ----------------------------------------------


def checkout_sig(order_id: str, payment_id: str) -> str:
    return hmac.new(b"test_key_secret", f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()


async def test_checkout_verify_checks_the_signature_but_does_not_confirm(db, client, fake_order):
    booking, order, _ = await start_payment(db, client, fake_order)
    ok = await client.post(
        "/api/v1/payments/razorpay/verify",
        json={
            "razorpay_order_id": order["order_id"],
            "razorpay_payment_id": "pay_CLIENT",
            "razorpay_signature": checkout_sig(order["order_id"], "pay_CLIENT"),
        },
    )
    assert ok.status_code == 200 and ok.json()["status"] == "processing"
    assert (await get_booking(db, booking["ref_code"])).status == "held"  # webhook not yet received

    bad = await client.post(
        "/api/v1/payments/razorpay/verify",
        json={"razorpay_order_id": order["order_id"], "razorpay_payment_id": "pay_CLIENT",
              "razorpay_signature": "forged"},
    )
    assert bad.status_code == 400


# --- test mode only -----------------------------------------------------------------------------


async def test_live_keys_are_refused_outside_production(monkeypatch):
    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_live_ABCDEF")
    monkeypatch.setenv("ENVIRONMENT", "local")
    from app.core.config import get_settings

    get_settings.cache_clear()
    try:
        with pytest.raises(payments.PaymentConfigError, match="test"):
            await payments.create_razorpay_order(1000, "DGS-TEST")
    finally:
        get_settings.cache_clear()


async def test_order_creation_calls_razorpay_with_basic_auth_and_integer_paise(razorpay_env):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["authorization"]
        seen["body"] = json.loads(request.read())
        return httpx.Response(200, json={"id": "order_X", "amount": 300000})

    order = await payments.create_razorpay_order(
        300_000, "DGS-26-00001", transport=httpx.MockTransport(handler)
    )
    assert order["id"] == "order_X"
    assert seen["url"] == "https://api.razorpay.com/v1/orders"
    assert seen["auth"].startswith("Basic ")
    assert seen["body"] == {"amount": 300000, "currency": "INR", "receipt": "DGS-26-00001"}
    assert isinstance(seen["body"]["amount"], int)  # paise, never a float
