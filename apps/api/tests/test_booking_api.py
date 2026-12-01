import hashlib
import hmac
import json
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from app.db.models import Booking, Coupon, Payment, Service, ServiceAddon
from app.services import payments
from app.services.ics import booking_ics
from tests.booking_helpers import (
    FUTURE,
    customer,
    make_batch,
    make_service,
    open_slots,
    service_payload,
)


@pytest.fixture
def fake_order(monkeypatch):
    calls = []

    async def create(amount_paise, receipt, **kw):
        calls.append((amount_paise, receipt))
        return {"id": f"order_API{len(calls)}", "amount": amount_paise}

    monkeypatch.setattr(payments, "create_razorpay_order", create)
    return calls


def webhook_body(order_id, amount, kind="payment.captured"):
    entity = {"id": "pay_API1", "order_id": order_id, "amount": amount, "method": "card"}
    return json.dumps({"event": kind, "payload": {"payment": {"entity": entity}}}).encode()


async def confirm(client, order):
    body = webhook_body(order["order_id"], order["amount_paise"])
    sig = hmac.new(b"whsec_test_secret", body, hashlib.sha256).hexdigest()
    r = await client.post("/api/v1/webhooks/razorpay", content=body, headers={"X-Razorpay-Signature": sig})
    assert r.json() == {"status": "confirmed"}


# --- iCalendar ----------------------------------------------------------------------------------


def test_ics_timed_event_is_valid_and_escaped():
    start = datetime(2026, 12, 20, 4, 30, tzinfo=UTC)
    out = booking_ics(ref="DGS-26-00001", title="Bridal, trial; \"A\"", start=start,
                      end=start + timedelta(hours=2), event_date=None, location="Salem\nTN",
                      now=datetime(2026, 12, 1, tzinfo=UTC))
    assert out.startswith("BEGIN:VCALENDAR\r\n") and out.endswith("END:VCALENDAR\r\n")
    assert "UID:DGS-26-00001@divisglowstudio" in out
    assert "DTSTART:20261220T043000Z" in out and "DTEND:20261220T063000Z" in out
    assert "SUMMARY:Bridal\\, trial\\; \"A\"" in out
    assert "LOCATION:Salem\\nTN" in out
    assert "\n" not in out.replace("\r\n", "")  # CRLF only


def test_ics_all_day_event_and_long_line_folding():
    out = booking_ics(ref="R", title="x" * 200, start=None, end=None, event_date=FUTURE)
    assert f"DTSTART;VALUE=DATE:{FUTURE:%Y%m%d}" in out
    assert f"DTEND;VALUE=DATE:{FUTURE + timedelta(days=1):%Y%m%d}" in out
    assert all(len(line.encode()) <= 75 for line in out.split("\r\n"))
    with pytest.raises(ValueError):
        booking_ics(ref="R", title="t", start=None, end=None, event_date=None)


async def test_calendar_download_only_after_confirmation(db, client, fake_order):
    svc = await make_service(db)
    ref = (await client.post("/api/v1/bookings", json=service_payload(svc.id, 1))).json()["ref_code"]
    phone = customer(1)["phone"]
    url = f"/api/v1/bookings/{ref}/calendar.ics"

    assert (await client.get(url, params={"phone": phone})).status_code == 409  # still held
    order = (await client.post(f"/api/v1/bookings/{ref}/payment-order", params={"phone": phone})).json()
    await confirm(client, order)

    r = await client.get(url, params={"phone": phone})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/calendar")
    assert f'filename="{ref}.ics"' in r.headers["content-disposition"]
    assert f"DTSTART;VALUE=DATE:{FUTURE:%Y%m%d}" in r.text
    assert (await client.get(url, params={"phone": "9000000000"})).status_code == 404


# --- booking lookup is private ------------------------------------------------------------------


async def test_status_lookup_needs_the_right_phone_and_never_leaks_which_part_was_wrong(db, client):
    svc = await make_service(db)
    ref = (await client.post("/api/v1/bookings", json=service_payload(svc.id, 1))).json()["ref_code"]
    ok = await client.get(f"/api/v1/bookings/{ref}", params={"phone": "+91 98765 43201"})
    assert ok.status_code == 200 and ok.json()["customer_name"] == "Customer 1"
    wrong_phone = await client.get(f"/api/v1/bookings/{ref}", params={"phone": "9000000000"})
    wrong_ref = await client.get("/api/v1/bookings/DGS-26-99999", params={"phone": "9876543201"})
    junk_phone = await client.get(f"/api/v1/bookings/{ref}", params={"phone": "abc"})
    assert wrong_phone.status_code == wrong_ref.status_code == junk_phone.status_code == 404
    assert wrong_phone.json() == wrong_ref.json()


async def test_ref_codes_are_sequential_and_well_formed(db, client):
    svc = await make_service(db, max_per_day=3)
    refs = [
        (await client.post("/api/v1/bookings", json=service_payload(svc.id, i))).json()["ref_code"]
        for i in range(3)
    ]
    assert all(r.startswith(f"DGS-{datetime.now().year % 100:02d}-") for r in refs)
    assert [int(r.split("-")[-1]) for r in refs] == sorted(int(r.split("-")[-1]) for r in refs)
    assert len(set(refs)) == 3


# --- payment orders -----------------------------------------------------------------------------


async def test_payment_order_is_reused_not_duplicated(db, client, fake_order):
    svc = await make_service(db)
    b = (await client.post("/api/v1/bookings", json=service_payload(svc.id, 1))).json()
    url = f"/api/v1/bookings/{b['ref_code']}/payment-order"
    first = (await client.post(url, params={"phone": customer(1)["phone"]})).json()
    second = (await client.post(url, params={"phone": customer(1)["phone"]})).json()
    assert first["order_id"] == second["order_id"]
    assert len(fake_order) == 1  # Razorpay was asked once
    assert first["amount_paise"] == b["advance_paise"] == 300_000
    assert first["key_id"] == "rzp_test_key" and first["currency"] == "INR"
    async with db() as s:
        assert await s.scalar(select(func.count()).select_from(Payment)) == 1


async def test_request_mode_booking_cannot_be_paid_until_approved(db, client, fake_order):
    svc = await make_service(db, mode="request")
    b = (await client.post("/api/v1/bookings", json=service_payload(svc.id, 1))).json()
    assert b["status"] == "pending_approval"
    r = await client.post(
        f"/api/v1/bookings/{b['ref_code']}/payment-order", params={"phone": customer(1)["phone"]}
    )
    assert r.status_code == 409 and r.json()["detail"]["code"] == "not_payable"
    assert fake_order == []


async def test_payments_unavailable_is_a_clean_503(db, client, monkeypatch):
    monkeypatch.setenv("RAZORPAY_KEY_ID", "")
    from app.core.config import get_settings

    get_settings.cache_clear()
    svc = await make_service(db)
    b = (await client.post("/api/v1/bookings", json=service_payload(svc.id, 1))).json()
    r = await client.post(
        f"/api/v1/bookings/{b['ref_code']}/payment-order", params={"phone": customer(1)["phone"]}
    )
    assert r.status_code == 503


# --- pricing end to end -------------------------------------------------------------------------


async def test_totals_include_addons_and_coupon_with_integer_paise(db, client):
    svc = await make_service(db, price=1_000_000)
    async with db() as s:
        addon = ServiceAddon(service_id=svc.id, name="Extra person", price_paise=250_000)
        s.add_all([addon, Coupon(code="GLOW10", kind="percent", value=10, is_active=True)])
        await s.commit()
        addon_id = str(addon.id)
    r = await client.post(
        "/api/v1/bookings",
        json=service_payload(svc.id, 1, addon_ids=[addon_id], coupon_code="glow10"),
    )
    b = r.json()
    assert (b["subtotal_paise"], b["discount_paise"], b["total_paise"]) == (1_250_000, 125_000, 1_125_000)
    assert b["advance_paise"] == 337_500  # 30%
    assert all(isinstance(b[k], int) for k in ("subtotal_paise", "total_paise", "advance_paise"))


async def test_addon_from_another_service_is_rejected(db, client):
    a = await make_service(db, slug="a")
    other = await make_service(db, slug="b")
    async with db() as s:
        addon = ServiceAddon(service_id=other.id, name="Other", price_paise=1000)
        s.add(addon)
        await s.commit()
        foreign = str(addon.id)
    r = await client.post("/api/v1/bookings", json=service_payload(a.id, 1, addon_ids=[foreign]))
    assert r.status_code == 422 and r.json()["detail"]["code"] == "invalid_addon"


async def test_coupon_validation_endpoint(db, client):
    svc = await make_service(db, price=1_000_000)
    async with db() as s:
        s.add_all([
            Coupon(code="OK", kind="flat", value=50_000, is_active=True),
            Coupon(code="OLD", kind="percent", value=10, is_active=True,
                   valid_to=datetime.now(UTC) - timedelta(days=1)),
        ])
        await s.commit()
    good = (await client.post("/api/v1/coupons/validate", json={"code": "ok", "service_id": str(svc.id)})).json()
    assert good == {"valid": True, "discount_paise": 50_000, "message": "Coupon applied"}
    for code in ("OLD", "NOPE"):
        bad = (await client.post("/api/v1/coupons/validate", json={"code": code, "service_id": str(svc.id)})).json()
        assert bad["valid"] is False and bad["discount_paise"] == 0


# --- availability -------------------------------------------------------------------------------


async def test_availability_calendar_reflects_bookings_and_blocks(db, client):
    from app.db.models import BlockedDate

    svc = await make_service(db, max_per_day=1)
    month = FUTURE.strftime("%Y-%m")
    before = (await client.get("/api/v1/availability", params={"service_id": str(svc.id), "month": month})).json()
    assert before["days"][FUTURE.isoformat()] == "available"

    await client.post("/api/v1/bookings", json=service_payload(svc.id, 1))
    async with db() as s:
        s.add(BlockedDate(date=FUTURE + timedelta(days=1), reason="holiday"))
        await s.commit()
    after = (await client.get("/api/v1/availability", params={"service_id": str(svc.id), "month": month})).json()
    assert after["days"][FUTURE.isoformat()] == "booked"
    if (FUTURE + timedelta(days=1)).strftime("%Y-%m") == month:
        assert after["days"][(FUTURE + timedelta(days=1)).isoformat()] == "blocked"
    assert (await client.get("/api/v1/availability", params={"service_id": str(svc.id)})).status_code == 422
    assert (await client.get("/api/v1/availability", params={"service_id": str(svc.id), "month": "2026-13"})).status_code == 422


async def test_slot_availability_marks_taken_slots(db, client):
    svc = await make_service(db, unit="slot", slug="party")
    slots = await open_slots(db)
    await client.post("/api/v1/bookings", json=service_payload(svc.id, 1, start_at=slots[0].isoformat()))
    day = (await client.get("/api/v1/availability", params={"service_id": str(svc.id), "day": FUTURE.isoformat()})).json()
    assert [s["available"] for s in day["slots"]] == [False, True, True]


# --- input validation ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "mutate",
    [
        lambda p: p.update(accept_policies=False),
        lambda p: p["customer"].update(phone="12345"),
        lambda p: p["customer"].update(name="A"),
        lambda p: p.update(people_count=0),
        lambda p: p.update(start_at="2026-12-20T10:00:00"),  # naive datetime
        lambda p: p.update(class_batch_id="3f2b1c9e-0000-4000-8000-000000000000"),
        lambda p: p.pop("event_date"),
        lambda p: p.update(booking_type="other"),
    ],
    ids=["policies", "phone", "name", "people", "naive-time", "mixed-targets", "no-date", "bad-type"],
)
async def test_booking_input_is_validated(db, client, mutate):
    svc = await make_service(db)
    payload = service_payload(svc.id, 1)
    mutate(payload)
    assert (await client.post("/api/v1/bookings", json=payload)).status_code == 422


async def test_unknown_service_is_404_and_inactive_service_is_hidden(db, client):
    svc = await make_service(db)
    async with db() as s:
        (await s.get(Service, svc.id)).is_active = False
        await s.commit()
    assert (await client.post("/api/v1/bookings", json=service_payload(svc.id, 1))).status_code == 404


async def test_class_booking_is_full_price_and_customer_is_reused_by_phone(db, client):
    batch = await make_batch(db, capacity=5, fee=250_000)
    payload = {"booking_type": "class", "class_batch_id": str(batch.id),
               "customer": customer(7), "accept_policies": True}
    a = (await client.post("/api/v1/bookings", json=payload)).json()
    assert a["total_paise"] == a["advance_paise"] == 250_000
    # the same person cannot take two seats in one batch (double click / resubmit)
    again = await client.post("/api/v1/bookings", json=payload)
    assert again.status_code == 409 and again.json()["detail"]["code"] == "already_booked"
    other = await client.post("/api/v1/bookings", json={**payload, "customer": customer(8)})
    assert other.status_code == 201
    async with db() as s:
        from app.db.models import Customer
        assert await s.scalar(select(func.count()).select_from(Customer)) == 2
        assert await s.scalar(select(func.count()).select_from(Booking)) == 2


async def test_same_customer_cannot_book_the_same_service_date_twice(db, client):
    svc = await make_service(db, max_per_day=3)
    assert (await client.post("/api/v1/bookings", json=service_payload(svc.id, 1))).status_code == 201
    dup = await client.post("/api/v1/bookings", json=service_payload(svc.id, 1))
    assert dup.status_code == 409 and dup.json()["detail"]["code"] == "already_booked"
    assert (await client.post("/api/v1/bookings", json=service_payload(svc.id, 2))).status_code == 201
