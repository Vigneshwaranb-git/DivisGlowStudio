import hashlib
import hmac
import json
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import select

from app.db.models import AuditLog, BlockedDate, Booking, Payment, Refund
from app.services import payments
from tests.booking_helpers import FUTURE, customer, make_service, service_payload

A = "/api/v1/admin"


# --- users and roles -----------------------------------------------------------------------------


def new_user(**over):
    return {"name": "Meena", "email": "Meena@Example.com", "role": "staff", "password": "a-long-enough-pass", **over}


async def test_only_owners_manage_users_and_hashes_never_leak(db, client, login_as):
    assert (await client.get(f"{A}/users")).status_code == 401
    await login_as("staff")
    assert (await client.get(f"{A}/users")).status_code == 403
    assert (await client.post(f"{A}/users", json=new_user())).status_code == 403
    await login_as("owner")
    made = await client.post(f"{A}/users", json=new_user())
    assert made.status_code == 201 and made.json()["email"] == "meena@example.com" and made.json()["role"] == "staff"
    listing = await client.get(f"{A}/users")
    assert "password" not in listing.text and "argon2" not in listing.text
    assert (await client.post(f"{A}/users", json=new_user(email="meena@example.com"))).status_code == 409


@pytest.mark.parametrize("bad", [{"password": "short"}, {"email": "nope"}, {"role": "admin"}, {"name": "x"}])
async def test_user_creation_validation(db, client, login_as, bad):
    await login_as("owner")
    assert (await client.post(f"{A}/users", json=new_user(**bad))).status_code == 422


async def test_there_must_always_be_one_active_owner_and_you_cannot_lock_yourself_out(db, client, login_as):
    me = await login_as("owner")
    assert (await client.patch(f"{A}/users/{me.id}", json={"role": "staff"})).status_code == 409
    assert (await client.patch(f"{A}/users/{me.id}", json={"is_active": False})).status_code == 409
    second = (await client.post(f"{A}/users", json=new_user(email="o2@example.com", role="owner"))).json()
    assert (await client.patch(f"{A}/users/{second['id']}", json={"role": "staff"})).status_code == 200  # another owner exists
    assert (await client.patch(f"{A}/users/{me.id}", json={"is_active": False})).status_code == 409  # self


async def test_password_reset_and_deactivation_take_effect_at_login(db, client, login_as):
    from app.main import app
    from app.routers.deps import current_user

    owner = await login_as("owner")
    created = (await client.post(f"{A}/users", json=new_user(email="staff1@example.com"))).json()

    def as_owner():
        app.dependency_overrides[current_user] = lambda: owner

    def real_auth():
        app.dependency_overrides.pop(current_user, None)

    def creds(pw):
        return {"email": "staff1@example.com", "password": pw}

    real_auth()
    ok = await client.post(f"{A}/auth/login", json=creds("a-long-enough-pass"))
    assert ok.status_code == 200 and "dgs_access" in ok.headers.get("set-cookie", "")

    as_owner()
    assert (await client.patch(f"{A}/users/{created['id']}", json={"password": "short"})).status_code == 422
    assert (await client.patch(f"{A}/users/{created['id']}", json={"password": "brand-new-long-pass"})).status_code == 200
    real_auth()
    assert (await client.post(f"{A}/auth/login", json=creds("a-long-enough-pass"))).status_code == 401  # old one dead
    assert (await client.post(f"{A}/auth/login", json=creds("brand-new-long-pass"))).status_code == 200

    as_owner()
    assert (await client.patch(f"{A}/users/{created['id']}", json={"is_active": False})).status_code == 200
    real_auth()
    assert (await client.post(f"{A}/auth/login", json=creds("brand-new-long-pass"))).status_code == 401
    async with db() as s:
        diffs = [str(d) for d in await s.scalars(select(AuditLog.diff).where(AuditLog.action == "user.update"))]
    assert diffs and not any("brand-new-long-pass" in d for d in diffs)  # passwords never reach the audit log


# --- calendar view -------------------------------------------------------------------------------


async def test_calendar_month_view_shows_bookings_and_blocks_but_not_cancelled(db, client, login_as):
    await login_as("staff")
    svc = await make_service(db, max_per_day=3)
    kept = (await client.post("/api/v1/bookings", json=service_payload(svc.id, 1))).json()
    gone = (await client.post("/api/v1/bookings", json=service_payload(svc.id, 2))).json()
    async with db() as s:
        b = await s.scalar(select(Booking).where(Booking.ref_code == gone["ref_code"]))
        b.status = "cancelled"
        other = FUTURE + timedelta(days=1)
        if other.month == FUTURE.month:
            s.add(BlockedDate(date=other, reason="Festival"))
        await s.commit()
    month = (await client.get(f"{A}/calendar", params={"month": FUTURE.strftime("%Y-%m")})).json()
    day = month["days"][FUTURE.isoformat()]
    assert [b["ref_code"] for b in day["bookings"]] == [kept["ref_code"]]
    assert day["bookings"][0]["customer_name"] == "Customer 1" and day["blocked"] is False
    nxt = FUTURE + timedelta(days=1)
    if nxt.month == FUTURE.month:
        assert month["days"][nxt.isoformat()]["blocked"] is True
    assert (await client.get(f"{A}/calendar", params={"month": "2026-13"})).status_code == 422
    assert (await client.get(f"{A}/calendar")).status_code == 422


# --- refunds -------------------------------------------------------------------------------------


@pytest.fixture
def fakes(monkeypatch):
    """Razorpay test-mode fakes: nothing here talks to Razorpay."""
    log = {"orders": 0, "refunds": []}

    async def order(amount_paise, receipt, **kw):
        log["orders"] += 1
        return {"id": f"order_R{log['orders']}"}

    async def refund(payment_id, amount_paise, receipt, **kw):
        if log.get("fail"):
            raise httpx.ConnectError("down")
        log["refunds"].append((payment_id, amount_paise, receipt))
        return {"id": f"rfnd_{len(log['refunds'])}", "status": log.get("status", "processed")}

    monkeypatch.setattr(payments, "create_razorpay_order", order)
    monkeypatch.setattr(payments, "create_razorpay_refund", refund)
    return log


def hook(client, body: dict):
    raw = json.dumps(body).encode()
    sig = hmac.new(b"whsec_test_secret", raw, hashlib.sha256).hexdigest()
    return client.post("/api/v1/webhooks/razorpay", content=raw, headers={"X-Razorpay-Signature": sig})


async def paid_booking(db, client, i=1):
    """A confirmed booking paid through (fake) Razorpay. Returns (booking_id, payment_id, advance)."""
    svc = await make_service(db, slug=f"s{i}", max_per_day=5)
    b = (await client.post("/api/v1/bookings", json=service_payload(svc.id, i))).json()
    order = (await client.post(f"/api/v1/bookings/{b['ref_code']}/payment-order", params={"phone": customer(i)["phone"]})).json()
    await hook(client, {"event": "payment.captured", "payload": {"payment": {"entity": {
        "id": f"pay_R{i}", "order_id": order["order_id"], "amount": order["amount_paise"], "method": "upi"}}}})
    async with db() as s:
        booking = await s.scalar(select(Booking).where(Booking.ref_code == b["ref_code"]))
        pay = await s.scalar(select(Payment).where(Payment.booking_id == booking.id))
    return str(booking.id), str(pay.id), b["advance_paise"]


async def test_refunds_are_owner_only(db, client, fakes, login_as):
    bid, pid, adv = await paid_booking(db, client)
    await login_as("staff")
    r = await client.post(f"{A}/bookings/{bid}/refunds", json={"payment_id": pid, "amount_paise": 100})
    assert r.status_code == 403 and fakes["refunds"] == []


async def test_partial_then_full_razorpay_refund(db, client, fakes, login_as):
    bid, pid, adv = await paid_booking(db, client)
    owner = await login_as("owner")
    part = await client.post(f"{A}/bookings/{bid}/refunds", json={"payment_id": pid, "amount_paise": 100_000, "reason": "Date changed"})
    assert part.status_code == 201
    assert part.json()["paid_paise"] == adv - 100_000 and "REFUND" in part.json()["notes"]
    assert part.json()["payments"][0]["status"] == "partial_refund"
    assert fakes["refunds"][0][:2] == ("pay_R1", 100_000) and isinstance(fakes["refunds"][0][1], int)

    over = await client.post(f"{A}/bookings/{bid}/refunds", json={"payment_id": pid, "amount_paise": adv})
    assert over.status_code == 422 and over.json()["detail"]["code"] == "over_refund"
    full = await client.post(f"{A}/bookings/{bid}/refunds", json={"payment_id": pid, "amount_paise": adv - 100_000})
    assert full.json()["paid_paise"] == 0 and full.json()["payments"][0]["status"] == "refunded"
    again = await client.post(f"{A}/bookings/{bid}/refunds", json={"payment_id": pid, "amount_paise": 1})
    assert again.status_code == 409 and again.json()["detail"]["code"] == "not_refundable"
    async with db() as s:
        assert (await s.scalar(select(AuditLog.user_id).where(AuditLog.action == "booking.refund"))) == owner.id
        assert [r.status for r in await s.scalars(select(Refund).order_by(Refund.created_at))] == ["processed", "processed"]


async def test_offline_payments_are_refunded_by_hand_without_calling_razorpay(db, client, fakes, login_as):
    await login_as("owner")
    svc = await make_service(db)
    b = (await client.post("/api/v1/bookings", json=service_payload(svc.id, 1))).json()
    async with db() as s:
        bid = str((await s.scalar(select(Booking).where(Booking.ref_code == b["ref_code"]))).id)
    paid = await client.post(f"{A}/bookings/{bid}/payments", json={"amount_paise": b["advance_paise"], "method": "cash"})
    pid = paid.json()["payments"][0]["id"]
    r = await client.post(f"{A}/bookings/{bid}/refunds", json={"payment_id": pid, "amount_paise": 50_000})
    assert r.status_code == 201 and r.json()["paid_paise"] == b["advance_paise"] - 50_000
    assert fakes["refunds"] == []  # nothing sent to Razorpay


@pytest.mark.parametrize("amount", [0, -1, 100_000_001])
async def test_refund_amount_validation(db, client, fakes, login_as, amount):
    bid, pid, _ = await paid_booking(db, client)
    await login_as("owner")
    assert (await client.post(f"{A}/bookings/{bid}/refunds", json={"payment_id": pid, "amount_paise": amount})).status_code == 422


async def test_razorpay_failure_changes_nothing(db, client, fakes, login_as):
    bid, pid, adv = await paid_booking(db, client)
    await login_as("owner")
    fakes["fail"] = True
    r = await client.post(f"{A}/bookings/{bid}/refunds", json={"payment_id": pid, "amount_paise": 100_000})
    assert r.status_code == 502
    async with db() as s:
        assert (await s.get(Booking, bid)).paid_paise == adv
        assert await s.scalar(select(Refund.id)) is None
        assert (await s.get(Payment, pid)).status == "paid"


async def test_live_keys_cannot_refund_outside_production(db, client, fakes, login_as, monkeypatch):
    bid, pid, _ = await paid_booking(db, client)
    await login_as("owner")
    monkeypatch.undo()  # drop the fakes so the real guard runs
    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_live_ABC")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "x")
    from app.core.config import get_settings

    get_settings.cache_clear()
    with pytest.raises(payments.PaymentConfigError, match="test"):
        await payments.create_razorpay_refund("pay_X", 100, "r1")


async def test_refund_api_call_shape():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"], seen["body"], seen["auth"] = str(request.url), json.loads(request.read()), request.headers["authorization"]
        return httpx.Response(200, json={"id": "rfnd_1", "status": "processed"})

    out = await payments.create_razorpay_refund("pay_ABC", 12_345, "refund-row-id", transport=httpx.MockTransport(handler))
    assert out["id"] == "rfnd_1"
    assert seen["url"] == "https://api.razorpay.com/v1/payments/pay_ABC/refund"
    assert seen["body"] == {"amount": 12345, "receipt": "refund-row-id"} and seen["auth"].startswith("Basic ")


async def test_refund_webhooks_are_idempotent_and_failure_restores_the_money(db, client, fakes, login_as):
    bid, pid, adv = await paid_booking(db, client)
    await login_as("owner")
    fakes["status"] = "pending"
    await client.post(f"{A}/bookings/{bid}/refunds", json={"payment_id": pid, "amount_paise": 100_000})
    async with db() as s:
        assert (await s.scalar(select(Refund.status))) == "pending"

    ev = lambda kind: {"event": kind, "payload": {"refund": {"entity": {"id": "rfnd_1", "payment_id": "pay_R1", "amount": 100_000}}}}  # noqa: E731
    assert (await hook(client, ev("refund.processed"))).json() == {"status": "refund_processed"}
    assert (await hook(client, ev("refund.processed"))).json() == {"status": "duplicate"}
    async with db() as s:
        assert (await s.scalar(select(Refund.status))) == "processed"

    fakes["status"] = "processed"
    await client.post(f"{A}/bookings/{bid}/refunds", json={"payment_id": pid, "amount_paise": 50_000})
    failed = {"event": "refund.failed", "payload": {"refund": {"entity": {"id": "rfnd_2", "payment_id": "pay_R1", "amount": 50_000}}}}
    assert (await hook(client, failed)).json() == {"status": "refund_failed"}
    assert (await hook(client, failed)).json() == {"status": "duplicate"}
    async with db() as s:
        assert (await s.get(Booking, bid)).paid_paise == adv - 100_000  # the failed 50,000 came back
        assert (await s.get(Payment, pid)).status == "partial_refund"
    assert (await hook(client, {"event": "refund.processed", "payload": {"refund": {"entity": {"id": "rfnd_nope"}}}})).json() == {"status": "unknown_refund"}
