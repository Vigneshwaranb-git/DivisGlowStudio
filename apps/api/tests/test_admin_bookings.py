import asyncio
import csv
import hashlib
import hmac
import io
import json
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.db.models import AuditLog, Booking, Enquiry, Payment, User
from app.main import app
from app.routers.deps import current_user
from app.services import payments
from tests.booking_helpers import FUTURE, customer, make_batch, make_service, service_payload

A = "/api/v1/admin"


@pytest.fixture
async def admin(db):
    async with db() as s:
        user = User(name="Owner", email="owner@example.com", password_hash="x", role="owner")
        s.add(user)
        await s.commit()
    app.dependency_overrides[current_user] = lambda: user
    yield user
    app.dependency_overrides.pop(current_user, None)


@pytest.fixture
def fake_order(monkeypatch):
    async def create(amount_paise, receipt, **kw):
        return {"id": f"order_ADM_{receipt}", "amount": amount_paise}

    monkeypatch.setattr(payments, "create_razorpay_order", create)


async def book(client, svc, i=1, **extra):
    r = await client.post("/api/v1/bookings", json=service_payload(svc.id, i, **extra))
    assert r.status_code == 201, r.text
    return r.json()


async def find(db, ref) -> Booking:
    async with db() as s:
        return await s.scalar(select(Booking).where(Booking.ref_code == ref))


async def booking_id(db, ref):
    return str((await find(db, ref)).id)


# --- access control -----------------------------------------------------------------------------


async def test_every_admin_endpoint_requires_login(client, db):
    fake = "00000000-0000-0000-0000-000000000000"
    for method, path in [
        ("get", "/bookings"), ("get", "/bookings/export.csv"), ("get", f"/bookings/{fake}"),
        ("post", f"/bookings/{fake}/approve"), ("post", f"/bookings/{fake}/cancel"),
        ("post", f"/bookings/{fake}/payments"), ("get", "/blocked-dates"), ("post", "/blocked-dates"),
        ("get", "/reports/summary"),
    ]:
        kwargs = {"json": {}} if method == "post" else {}
        assert (await getattr(client, method)(f"{A}{path}", **kwargs)).status_code == 401, path


# --- listing, search, export --------------------------------------------------------------------


async def test_list_filters_search_and_paginates(db, client, admin):
    svc = await make_service(db, max_per_day=5, mode="request")
    for i in range(1, 4):
        await book(client, svc, i)
    page = (await client.get(f"{A}/bookings", params={"page_size": 2})).json()
    assert page["total"] == 3 and len(page["items"]) == 2
    only = (await client.get(f"{A}/bookings", params={"status": "pending_approval", "q": "Customer 2"})).json()
    assert [r["customer_name"] for r in only["items"]] == ["Customer 2"]
    assert only["items"][0]["title"] == "[DEMO] Bridal"
    by_phone = (await client.get(f"{A}/bookings", params={"q": "9876543203"})).json()
    assert by_phone["total"] == 1
    assert (await client.get(f"{A}/bookings", params={"status": "bogus"})).status_code == 422
    none = (await client.get(f"{A}/bookings", params={"date_from": (FUTURE + timedelta(days=1)).isoformat()})).json()
    assert none["total"] == 0


async def test_csv_export_neutralises_formula_injection(db, client, admin):
    svc = await make_service(db, max_per_day=5)
    evil = {"name": "=HYPERLINK(\"http://evil\",\"x\")", "phone": "9876543299", "whatsapp_opt_in": False}
    r = await client.post("/api/v1/bookings", json={**service_payload(svc.id, 1), "customer": evil})
    assert r.status_code == 201
    out = await client.get(f"{A}/bookings/export.csv")
    assert out.status_code == 200 and out.headers["content-type"].startswith("text/csv")
    rows = list(csv.reader(io.StringIO(out.text)))
    assert rows[0][0] == "ref" and rows[1][4].startswith("'=")  # prefixed, so Excel shows text
    assert rows[1][7] == "10000.00"  # 1,000,000 paise rendered as rupees, never a float


# --- request-mode approval ----------------------------------------------------------------------


async def test_approve_opens_a_time_limited_payment_window_and_audits(db, client, admin, fake_order):
    svc = await make_service(db, mode="request")
    b = await book(client, svc)
    bid = await booking_id(db, b["ref_code"])
    pay_url = f"/api/v1/bookings/{b['ref_code']}/payment-order"
    assert (await client.post(pay_url, params={"phone": customer(1)["phone"]})).status_code == 409  # not yet

    r = await client.post(f"{A}/bookings/{bid}/approve")
    assert r.status_code == 200 and r.json()["status"] == "awaiting_payment"
    hold = datetime.fromisoformat(r.json()["hold_expires_at"])
    assert timedelta(hours=23) < hold - datetime.now(UTC) <= timedelta(hours=24, minutes=1)

    paid = await client.post(pay_url, params={"phone": customer(1)["phone"]})
    assert paid.status_code == 200 and paid.json()["amount_paise"] == b["advance_paise"]

    async with db() as s:
        log = await s.scalar(select(AuditLog).where(AuditLog.action == "booking.approve"))
    assert log.user_id == admin.id and log.diff["from"] == "pending_approval"


async def test_approved_booking_confirms_when_the_webhook_arrives(db, client, admin, fake_order):
    svc = await make_service(db, mode="request")
    b = await book(client, svc)
    await client.post(f"{A}/bookings/{await booking_id(db, b['ref_code'])}/approve")
    order = (await client.post(f"/api/v1/bookings/{b['ref_code']}/payment-order", params={"phone": customer(1)["phone"]})).json()
    body = json.dumps({"event": "payment.captured", "payload": {"payment": {"entity": {
        "id": "pay_ADM1", "order_id": order["order_id"], "amount": order["amount_paise"], "method": "upi"}}}}).encode()
    sig = hmac.new(b"whsec_test_secret", body, hashlib.sha256).hexdigest()
    r = await client.post("/api/v1/webhooks/razorpay", content=body, headers={"X-Razorpay-Signature": sig})
    assert r.json() == {"status": "confirmed"}
    assert (await find(db, b["ref_code"])).status == "confirmed"


async def test_expired_approval_frees_the_date_and_cannot_be_reapproved_if_taken(db, client, admin):
    svc = await make_service(db, mode="request", max_per_day=1)
    first = await book(client, svc, 1)
    bid = await booking_id(db, first["ref_code"])
    await client.post(f"{A}/bookings/{bid}/approve")
    assert (await client.post("/api/v1/bookings", json=service_payload(svc.id, 2))).status_code == 409  # held by approval

    async with db() as s:  # the customer never paid: hold lapses
        b = await s.get(Booking, bid)
        b.hold_expires_at = datetime.now(UTC) - timedelta(minutes=1)
        await s.commit()
    assert (await client.post("/api/v1/bookings", json=service_payload(svc.id, 2))).status_code == 201  # date reopened

    r = await client.post(f"{A}/bookings/{bid}/approve")  # try to approve the first one again
    assert r.status_code == 409 and r.json()["detail"]["code"] == "slot_taken"


async def test_reject_and_cancel_free_the_slot_and_record_the_reason(db, client, admin):
    svc = await make_service(db, mode="request")
    b = await book(client, svc)
    bid = await booking_id(db, b["ref_code"])
    r = await client.post(f"{A}/bookings/{bid}/reject", json={"reason": "Studio closed that day"})
    assert r.status_code == 200 and r.json()["status"] == "cancelled"
    assert "Studio closed that day" in r.json()["notes"]
    assert (await client.post("/api/v1/bookings", json=service_payload(svc.id, 2))).status_code == 201


async def test_invalid_transitions_are_refused(db, client, admin):
    svc = await make_service(db, max_per_day=5)  # instant mode -> held
    b = await book(client, svc)
    bid = await booking_id(db, b["ref_code"])
    for action in ("approve", "reject", "complete", "no-show"):
        r = await client.post(f"{A}/bookings/{bid}/{action}", json={})
        assert r.status_code == 409 and r.json()["detail"]["code"] == "invalid_transition", action
    assert (await client.post(f"{A}/bookings/00000000-0000-0000-0000-000000000000/approve")).status_code == 404


# --- offline payments ---------------------------------------------------------------------------


async def test_recording_the_advance_in_person_confirms_the_booking(db, client, admin):
    svc = await make_service(db, price=1_000_000, mode="request")
    b = await book(client, svc)
    bid = await booking_id(db, b["ref_code"])
    early = await client.post(f"{A}/bookings/{bid}/payments", json={"amount_paise": 300_000, "method": "cash"})
    assert early.status_code == 409 and "approve" in early.json()["detail"]["message"]
    await client.post(f"{A}/bookings/{bid}/approve")

    part = await client.post(f"{A}/bookings/{bid}/payments", json={"amount_paise": 100_000, "method": "upi"})
    assert part.status_code == 201 and part.json()["status"] == "awaiting_payment"
    rest = await client.post(f"{A}/bookings/{bid}/payments", json={"amount_paise": 200_000, "method": "cash", "note": "advance"})
    assert rest.json()["status"] == "confirmed" and rest.json()["paid_paise"] == 300_000
    assert rest.json()["hold_expires_at"] is None
    assert sorted(p["provider"] for p in rest.json()["payments"]) == ["offline", "offline"]

    balance = await client.post(f"{A}/bookings/{bid}/payments", json={"amount_paise": 700_000, "method": "cash"})
    assert balance.json()["paid_paise"] == 1_000_000 == balance.json()["total_paise"]


@pytest.mark.parametrize(
    ("payload", "code"),
    [({"amount_paise": 0, "method": "cash"}, 422), ({"amount_paise": -5, "method": "cash"}, 422),
     ({"amount_paise": 100, "method": "bitcoin"}, 422), ({"amount_paise": 10_000_000, "method": "cash"}, 422)],
)
async def test_offline_payment_validation_and_overpayment(db, client, admin, payload, code):
    svc = await make_service(db, price=1_000_000)
    b = await book(client, svc)
    r = await client.post(f"{A}/bookings/{await booking_id(db, b['ref_code'])}/payments", json=payload)
    assert r.status_code == code


async def test_cancelling_a_paid_booking_flags_a_refund(db, client, admin):
    svc = await make_service(db)
    b = await book(client, svc)
    bid = await booking_id(db, b["ref_code"])
    await client.post(f"{A}/bookings/{bid}/payments", json={"amount_paise": b["advance_paise"], "method": "cash"})
    r = await client.post(f"{A}/bookings/{bid}/cancel", json={"reason": "Customer asked"})
    assert r.json()["status"] == "cancelled" and "REFUND DUE" in r.json()["notes"]
    done = await client.post(f"{A}/bookings/{bid}/complete")
    assert done.status_code == 409


async def test_complete_and_no_show_only_from_confirmed(db, client, admin):
    svc = await make_service(db, max_per_day=5)
    ids = []
    for i in (1, 2):
        b = await book(client, svc, i)
        bid = await booking_id(db, b["ref_code"])
        await client.post(f"{A}/bookings/{bid}/payments", json={"amount_paise": b["advance_paise"], "method": "cash"})
        ids.append(bid)
    assert (await client.post(f"{A}/bookings/{ids[0]}/complete")).json()["status"] == "completed"
    assert (await client.post(f"{A}/bookings/{ids[1]}/no-show")).json()["status"] == "no_show"


async def test_admin_actions_on_the_same_booking_are_serialised(db, client, admin):
    svc = await make_service(db, mode="request")
    b = await book(client, svc)
    bid = await booking_id(db, b["ref_code"])
    results = await asyncio.gather(
        client.post(f"{A}/bookings/{bid}/approve"), client.post(f"{A}/bookings/{bid}/reject", json={})
    )
    final = (await find(db, b["ref_code"])).status
    assert final in ("awaiting_payment", "cancelled")  # one consistent outcome, no half-state
    assert sorted(r.status_code for r in results) in ([200, 200], [200, 409])


# --- blocked dates and summary ------------------------------------------------------------------


async def test_blocked_dates_crud_and_effect_on_booking(db, client, admin):
    svc = await make_service(db)
    day = (FUTURE).isoformat()
    created = await client.post(f"{A}/blocked-dates", json={"date": day, "reason": "Festival"})
    assert created.status_code == 201 and created.json()["existing_bookings"] == 0
    assert (await client.post(f"{A}/blocked-dates", json={"date": day})).status_code == 409
    assert (await client.post(f"{A}/blocked-dates", json={"date": "2020-01-01"})).status_code == 422
    assert [b["date"] for b in (await client.get(f"{A}/blocked-dates")).json()] == [day]

    blocked = await client.post("/api/v1/bookings", json=service_payload(svc.id, 1))
    assert blocked.status_code == 409 and blocked.json()["detail"]["code"] == "date_blocked"

    assert (await client.delete(f"{A}/blocked-dates/{created.json()['id']}")).status_code == 204
    assert (await client.post("/api/v1/bookings", json=service_payload(svc.id, 1))).status_code == 201
    async with db() as s:
        actions = set(await s.scalars(select(AuditLog.action)))
    assert {"blocked_date.add", "blocked_date.remove"} <= actions


async def test_blocking_a_date_reports_existing_bookings_without_cancelling_them(db, client, admin):
    svc = await make_service(db)
    await book(client, svc)
    r = await client.post(f"{A}/blocked-dates", json={"date": FUTURE.isoformat()})
    assert r.json()["existing_bookings"] == 1
    assert (await find(db, (await client.get(f"{A}/bookings")).json()["items"][0]["ref_code"])).status == "held"


async def test_summary_counts_and_revenue(db, client, admin):
    svc = await make_service(db, max_per_day=5, mode="request")
    b1 = await book(client, svc, 1)
    b2 = await book(client, svc, 2)
    bid = await booking_id(db, b2["ref_code"])
    await client.post(f"{A}/bookings/{bid}/approve")
    await client.post(f"{A}/bookings/{bid}/payments", json={"amount_paise": b2["advance_paise"], "method": "cash"})
    async with db() as s:
        s.add(Enquiry(name="X", phone="9876543210", status="new"))
        await s.commit()
    r = (await client.get(f"{A}/reports/summary")).json()
    assert r["bookings_by_status"] == {"pending_approval": 1, "confirmed": 1}
    assert r["pending_approvals"] == 1 and r["new_enquiries"] == 1
    assert r["revenue_paise"] == b2["advance_paise"]
    assert (await client.get(f"{A}/reports/summary", params={"from": "2026-12-31", "to": "2026-01-01"})).status_code == 422
    assert b1["status"] == "pending_approval"
    async with db() as s:
        assert (await s.scalar(select(Payment.provider))) == "offline"


async def test_class_booking_can_be_cancelled_and_frees_its_seat(db, client, admin):
    batch = await make_batch(db, capacity=1)
    payload = {"booking_type": "class", "class_batch_id": str(batch.id), "customer": customer(1), "accept_policies": True}
    ref = (await client.post("/api/v1/bookings", json=payload)).json()["ref_code"]
    full = await client.post("/api/v1/bookings", json={**payload, "customer": customer(2)})
    assert full.status_code == 409
    await client.post(f"{A}/bookings/{await booking_id(db, ref)}/cancel", json={})
    assert (await client.post("/api/v1/bookings", json={**payload, "customer": customer(2)})).status_code == 201
