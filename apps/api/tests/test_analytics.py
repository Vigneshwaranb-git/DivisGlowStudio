"""Marketing attribution, Meta Conversions API events and the admin reports (spec section 15)."""

import hashlib
import json

import httpx
import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.db.models import Booking, Enquiry
from app.schemas.tracking import Tracking
from app.services import analytics, payments
from tests.booking_helpers import customer, make_service, service_payload
from tests.test_booking_api import confirm


def sha(v: str) -> str:
    return hashlib.sha256(v.encode()).hexdigest()


@pytest.fixture
def fake_order(monkeypatch):
    async def create(amount_paise, receipt, **kw):
        return {"id": f"order_{receipt}", "amount": amount_paise}

    monkeypatch.setattr(payments, "create_razorpay_order", create)


@pytest.fixture
def queued(monkeypatch):
    """Capture what would be handed to the worker after a commit."""
    batches: list[list[dict]] = []
    monkeypatch.setattr(analytics, "_enqueue", lambda events: batches.append(events))
    return batches


CONSENTED = {
    "utm_source": "Instagram",
    "utm_medium": "social",
    "utm_campaign": "bridal-season",
    "referrer": "https://l.instagram.com/x",
    "landing_path": "/bridal",
    "fbp": "fb.1.111.222",
    "fbclid": "ABC123",
    "captured_at": 1_700_000_000_000,
    "event_id": "evt-lead-1",
    "consent": True,
}


# --- hashing and tracking model -----------------------------------------------------------------


def test_hashing_follows_meta_normalisation():
    assert analytics.hash_email("  Hello@Example.COM ") == sha("hello@example.com")
    assert analytics.hash_phone("98765 43210") == sha("919876543210")  # bare Indian mobile gets 91
    assert analytics.hash_phone("+91 98765-43210") == sha("919876543210")
    assert analytics.hash_email("") is None and analytics.hash_phone(None) is None


def test_tracking_is_lenient_with_bad_input():
    t = Tracking.lenient(
        {"utm_source": "x" * 500, "utm_medium": "a\x00b\nc", "junk": 1, "captured_at": -5}
    )
    assert (
        t is None
    )  # a negative timestamp is invalid; the whole record is dropped rather than failing the request
    t = Tracking.lenient({"utm_source": "x" * 500, "utm_medium": "a\x00b\nc", "junk": 1})
    assert t is not None and len(t.utm_source or "") == 100 and t.utm_medium == "abc"
    assert Tracking.lenient("nope") is None and Tracking.lenient({}) is None  # type: ignore[arg-type]


def test_identifiers_are_stored_only_with_consent():
    no = Tracking.lenient({**CONSENTED, "consent": False})
    assert no is not None
    stored = no.for_storage()
    assert stored["utm_source"] == "Instagram" and stored["source"] == "instagram"
    assert not {"fbp", "fbclid", "gclid", "fbc", "event_id", "captured_at"} & set(stored)
    yes = Tracking.lenient(CONSENTED)
    assert yes is not None and yes.for_storage()["fbp"] == "fb.1.111.222"


def test_source_label_falls_back_to_referrer_host():
    assert (
        Tracking.lenient({"referrer": "https://www.google.com/search?q=x"}).source_label()
        == "google.com"
    )  # type: ignore[union-attr]
    assert Tracking.lenient({"landing_path": "/"}).source_label() is None  # type: ignore[union-attr]


def test_event_has_hashed_identity_value_in_rupees_and_no_raw_pii():
    ev = analytics.build_event(
        "Purchase",
        "booking_confirmed:DGS-1",
        Tracking.lenient(CONSENTED).for_storage(),  # type: ignore[union-attr]
        email="Bride@Example.com",
        phone="9876543210",
        source_url="https://x/booking/DGS-1",
        value_paise=300_050,
    )
    assert ev["event_id"] == "booking_confirmed:DGS-1" and ev["action_source"] == "website"
    assert ev["custom_data"] == {"value": 3000.5, "currency": "INR"}
    assert ev["user_data"]["em"] == [sha("bride@example.com")] and ev["user_data"]["ph"] == [
        sha("919876543210")
    ]
    assert ev["user_data"]["fbp"] == "fb.1.111.222"
    assert (
        ev["user_data"]["fbc"] == "fb.1.1700000000000.ABC123"
    )  # built from the click id + landing time
    blob = json.dumps(ev)
    assert "9876543210" not in blob and "bride@example.com" not in blob.lower()


# --- attribution on bookings and enquiries --------------------------------------------------------


async def test_booking_stores_attribution_and_source(db, client):
    svc = await make_service(db, mode="request")
    r = await client.post("/api/v1/bookings", json=service_payload(svc.id, 1, tracking=CONSENTED))
    assert r.status_code == 201
    async with db() as s:
        b = (await s.execute(select(Booking))).scalar_one()
    assert (
        b.source == "instagram"
        and b.tracking["utm_campaign"] == "bridal-season"
        and b.tracking["consent"] is True
    )


async def test_booking_without_consent_keeps_utm_but_no_identifiers(db, client):
    svc = await make_service(db, mode="request")
    await client.post(
        "/api/v1/bookings",
        json=service_payload(svc.id, 1, tracking={**CONSENTED, "consent": False}),
    )
    async with db() as s:
        b = (await s.execute(select(Booking))).scalar_one()
    assert (
        b.tracking["source"] == "instagram"
        and "fbp" not in b.tracking
        and "fbclid" not in b.tracking
    )


@pytest.mark.parametrize(
    "bad", ["a string", 5, ["x"], {"utm_source": {"nested": 1}}, {"captured_at": "soon"}]
)
async def test_bad_tracking_never_blocks_a_booking(db, client, bad):
    svc = await make_service(db, mode="request", slug=f"s-{abs(hash(str(bad)))}")
    r = await client.post("/api/v1/bookings", json=service_payload(svc.id, 1, tracking=bad))
    assert r.status_code == 201


async def test_enquiry_stores_attribution(db, client):
    body = {"name": "Priya", "phone": "9876543210", "tracking": CONSENTED}
    assert (await client.post("/api/v1/enquiries", json=body)).status_code in (200, 201)
    async with db() as s:
        e = (await s.execute(select(Enquiry))).scalar_one()
    assert e.tracking["source"] == "instagram"


# --- server-side conversion events ------------------------------------------------------------------


async def test_purchase_event_is_queued_once_after_confirmation_with_the_pixel_event_id(
    db, client, fake_order, queued
):
    svc = await make_service(db)  # instant mode
    b = (
        await client.post("/api/v1/bookings", json=service_payload(svc.id, 1, tracking=CONSENTED))
    ).json()
    assert queued == []  # nothing is sent just for creating a booking
    order = (
        await client.post(
            f"/api/v1/bookings/{b['ref_code']}/payment-order",
            params={"phone": customer(1)["phone"]},
        )
    ).json()
    await confirm(client, order)
    purchases = [e for batch in queued for e in batch if e["event_name"] == "Purchase"]
    assert len(purchases) == 1
    ev = purchases[0]
    assert ev["event_id"] == f"booking_confirmed:{b['ref_code']}"
    assert ev["custom_data"] == {
        "order_id": b["ref_code"],
        "value": order["amount_paise"] / 100,
        "currency": "INR",
    }
    assert ev["user_data"]["ph"] == [sha("919876543201")]


async def pay(client, ref: str, i: int, pay_id: str) -> None:
    """Pay a booking through the signed webhook, with a distinct payment id per call."""
    import hashlib as h
    import hmac

    order = (
        await client.post(
            f"/api/v1/bookings/{ref}/payment-order", params={"phone": customer(i)["phone"]}
        )
    ).json()
    entity = {
        "id": pay_id,
        "order_id": order["order_id"],
        "amount": order["amount_paise"],
        "method": "card",
    }
    body = json.dumps(
        {"event": "payment.captured", "payload": {"payment": {"entity": entity}}}
    ).encode()
    sig = hmac.new(b"whsec_test_secret", body, h.sha256).hexdigest()
    r = await client.post(
        "/api/v1/webhooks/razorpay", content=body, headers={"X-Razorpay-Signature": sig}
    )
    assert r.json() == {"status": "confirmed"}


async def test_no_event_without_consent_or_tracking(db, client, fake_order, queued):
    svc = await make_service(db)
    for i, tr in enumerate([None, {**CONSENTED, "consent": False}], start=1):
        extra = {} if tr is None else {"tracking": tr}
        day = f"2031-04-{10 + i}"
        b = (
            await client.post(
                "/api/v1/bookings", json=service_payload(svc.id, i, **extra) | {"event_date": day}
            )
        ).json()
        await pay(client, b["ref_code"], i, f"pay_NC{i}")
    assert queued == []


async def test_lead_event_uses_the_browser_event_id(db, client, queued):
    await client.post(
        "/api/v1/enquiries", json={"name": "Priya", "phone": "9876543210", "tracking": CONSENTED}
    )
    leads = [e for batch in queued for e in batch if e["event_name"] == "Lead"]
    assert len(leads) == 1 and leads[0]["event_id"] == "evt-lead-1"
    await client.post(
        "/api/v1/enquiries", json={"name": "Anu", "phone": "9876543211"}
    )  # no tracking
    assert len([e for batch in queued for e in batch]) == 1


async def test_events_are_dropped_when_the_transaction_rolls_back(db, queued):
    async with db() as s:
        await s.execute(select(1))  # begin a real transaction

        class Sess:  # minimal stand-in exposing sync_session like AsyncSession does
            sync_session = s.sync_session

        analytics.queue(Sess, {"event_name": "Purchase"})
        await s.rollback()
        await s.commit()
    assert queued == []
    async with db() as s:
        await s.execute(select(1))

        class Sess2:
            sync_session = s.sync_session

        analytics.queue(Sess2, {"event_name": "Lead"})
        await s.commit()
    assert queued == [[{"event_name": "Lead"}]]


# --- providers ----------------------------------------------------------------------------------------


async def test_meta_request_shape_keeps_the_token_out_of_the_url():
    seen: dict = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["url"], seen["body"] = str(req.url), json.loads(req.content)
        return httpx.Response(200, json={"events_received": 1})

    class Patched(analytics.MetaCapi):
        async def send(self, events):
            real = httpx.AsyncClient
            try:
                httpx.AsyncClient = lambda **kw: real(transport=httpx.MockTransport(handler), **kw)  # type: ignore[assignment]
                await super().send(events)
            finally:
                httpx.AsyncClient = real  # type: ignore[assignment]

    await Patched("12345", "SECRET-TOKEN", "v21.0", "TEST1").send([{"event_name": "Lead"}])
    assert seen["url"] == "https://graph.facebook.com/v21.0/12345/events"
    assert "SECRET-TOKEN" not in seen["url"]
    assert seen["body"] == {
        "data": [{"event_name": "Lead"}],
        "access_token": "SECRET-TOKEN",
        "test_event_code": "TEST1",
    }


async def test_meta_errors_raise_without_leaking_the_token(monkeypatch):
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(400, text="bad token")

    real = httpx.AsyncClient
    monkeypatch.setattr(
        httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw)
    )
    with pytest.raises(RuntimeError) as err:
        await analytics.MetaCapi("1", "SECRET-TOKEN", "v21.0").send([{}])
    assert "400" in str(err.value) and "SECRET-TOKEN" not in str(err.value)


def test_provider_defaults_to_console_and_never_calls_meta_without_credentials(monkeypatch):
    assert isinstance(analytics.get_provider(), analytics.ConsoleCapi)
    monkeypatch.setenv("ANALYTICS_CAPI_PROVIDER", "meta")
    get_settings.cache_clear()
    assert isinstance(
        analytics.get_provider(), analytics.ConsoleCapi
    )  # meta requested but no id/token
    monkeypatch.setenv("META_PIXEL_ID", "1")
    monkeypatch.setenv("META_CAPI_TOKEN", "t")
    get_settings.cache_clear()
    assert isinstance(analytics.get_provider(), analytics.MetaCapi)


async def test_deliver_logs_through_the_console_provider():
    analytics._console.sent.clear()
    n = await analytics.deliver([{"event_name": "Lead", "event_id": "e1", "custom_data": {}}])
    assert n == 1 and analytics._console.sent[0]["event_id"] == "e1"


# --- admin reports -----------------------------------------------------------------------------------------


async def test_reports_group_bookings_revenue_and_enquiries_by_source(
    db, client, as_user, fake_order
):
    as_user("staff")
    svc = await make_service(db)
    dates = ["2031-03-11", "2031-03-12", "2031-03-13"]
    sources = [{"utm_source": "instagram", "consent": False}, {"utm_source": "instagram"}, None]
    refs = []
    for i, (d, tr) in enumerate(zip(dates, sources, strict=True), start=1):
        extra = {} if tr is None else {"tracking": tr}
        b = (
            await client.post(
                "/api/v1/bookings", json=service_payload(svc.id, i, **extra) | {"event_date": d}
            )
        ).json()
        refs.append((b["ref_code"], i))
    # pay only the first Instagram booking
    ref, i = refs[0]
    order = (
        await client.post(
            f"/api/v1/bookings/{ref}/payment-order", params={"phone": customer(i)["phone"]}
        )
    ).json()
    await confirm(client, order)
    await client.post(
        "/api/v1/enquiries",
        json={"name": "Priya", "phone": "9876543210", "tracking": {"utm_source": "google"}},
    )
    await client.post("/api/v1/enquiries", json={"name": "Anu", "phone": "9876543211"})

    rows = {
        r["source"]: r for r in (await client.get("/api/v1/admin/reports/sources")).json()["rows"]
    }
    assert rows["instagram"]["bookings"] == 2 and rows["instagram"]["confirmed"] == 1
    assert rows["instagram"]["revenue_paise"] == order["amount_paise"]
    assert rows["direct"]["bookings"] == 1 and rows["direct"]["enquiries"] == 1
    assert rows["google"]["enquiries"] == 1 and rows["google"]["revenue_paise"] == 0
    first = (await client.get("/api/v1/admin/reports/sources")).json()["rows"][0]["source"]
    assert first == "instagram"  # sorted by revenue

    f = (await client.get("/api/v1/admin/reports/funnel")).json()
    assert (
        f["enquiries"] == 2
        and f["bookings_started"] == 3
        and f["confirmed"] == 1
        and f["completed"] == 0
    )


async def test_reports_need_a_logged_in_user_and_a_sane_range(db, client, as_user):
    assert (await client.get("/api/v1/admin/reports/sources")).status_code in (401, 403)
    as_user("staff")
    r = await client.get(
        "/api/v1/admin/reports/funnel", params={"from": "2031-02-01", "to": "2031-01-01"}
    )
    assert r.status_code == 422
