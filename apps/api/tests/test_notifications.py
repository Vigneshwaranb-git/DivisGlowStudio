import asyncio
import base64
import hashlib
import hmac
import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select

from app.db.models import Booking, Customer, Notification, ServiceCategory, SiteSetting
from app.services import payments
from app.services.availability import IST
from app.services.notify import core, providers
from app.services.notify.providers import (
    ConsoleProvider,
    MetaWhatsAppProvider,
    PermanentSendError,
    ResendEmailProvider,
    SendError,
)
from app.services.notify.templates import TEMPLATES
from tests.booking_helpers import customer, make_batch, make_service, service_payload

NOW = datetime(2026, 12, 5, 3, 0, tzinfo=UTC)  # 08:30 IST on 5 Dec 2026


@pytest.fixture(autouse=True)
def clean_outbox():
    ConsoleProvider.outbox.clear()
    providers.OVERRIDES.clear()
    yield
    providers.OVERRIDES.clear()


async def set_owner(db):
    async with db() as s:
        s.add(SiteSetting(key="business", value={"whatsapp": "+91 99999 00000", "email": "owner@example.com",
                                                  "social": {"google_reviews": "https://g.page/r/abc"}}))
        await s.commit()


async def rows(db, **where) -> list[Notification]:
    async with db() as s:
        q = select(Notification).order_by(Notification.created_at, Notification.channel)
        for k, v in where.items():
            q = q.where(getattr(Notification, k) == v)
        return list(await s.scalars(q))


def sample_ctx() -> dict:
    return {
        "name": "Asha", "customer": "Asha", "phone": "9876543210", "title": "Classic Bride", "ref": "DGS-26-00001",
        "date_text": "Sat 20 Dec 2026", "link": "https://site.test/booking/DGS-26-00001", "admin_url": "https://site.test/admin",
        "paid_text": "Rs 3,000", "advance_text": "Rs 3,000", "balance_text": "Rs 7,000", "kind": "instant", "days": 2,
        "reason": "Studio closed", "paid": True, "amount_text": "Rs 500", "online": True, "review_url": "https://g.page/r/abc",
        "interest": "Bridal makeup", "message": "Hello", "today_lines": ["Classic Bride for Asha"], "tomorrow_count": 2,
        "code": "REF-ABC123", "percent": 10, "pending_approvals": 1, "awaiting_payment": 0, "new_enquiries": 3, "hold_hours": 24,
        "ics": {"title": "Classic Bride", "location": "Salem", "start_at": None, "end_at": None, "event_date": "2026-12-20"},
    }


# --- templates -----------------------------------------------------------------------------------


@pytest.mark.parametrize("name", sorted(TEMPLATES))
def test_every_template_renders_cleanly(name):
    t = TEMPLATES[name]
    r = t.render(sample_ctx())
    assert r.subject and r.text and r.html
    for part in (r.subject, r.text, r.html):
        assert "{" not in part and "None" not in part, f"{name}: unrendered placeholder in {part[:80]!r}"
    # WhatsApp: the number of variables sent must equal the number the approved template expects
    expected = max(int(n) for n in re.findall(r"\{\{(\d+)\}\}", t.wa_body))
    assert len(r.wa_params) == expected, f"{name}: sends {len(r.wa_params)} params but body has {expected}"
    assert re.fullmatch(r"[a-z0-9_]+", t.wa_name)  # Meta template names


def test_dynamic_values_are_escaped_in_email_html():
    ctx = {**sample_ctx(), "name": "<script>alert(1)</script>", "title": "A&B <b>x</b>"}
    for name in ("booking_received", "payment_confirmed", "booking_reminder", "thank_you_review"):
        html = TEMPLATES[name].render(ctx).html
        assert "<script>" not in html and "<b>x</b>" not in html and "&lt;script&gt;" in html, name


def test_payment_confirmed_attaches_a_valid_calendar_file():
    r = TEMPLATES["payment_confirmed"].render(sample_ctx())
    [ics] = r.attachments
    body = ics.content.decode()
    assert ics.filename == "DGS-26-00001.ics" and ics.mime == "text/calendar"
    assert body.startswith("BEGIN:VCALENDAR") and "DTSTART;VALUE=DATE:20261220" in body and "UID:DGS-26-00001@" in body
    assert TEMPLATES["booking_received"].render(sample_ctx()).attachments == []


def test_reminder_wording_for_tomorrow_vs_days():
    one = TEMPLATES["booking_reminder"].render({**sample_ctx(), "days": 1})
    seven = TEMPLATES["booking_reminder"].render({**sample_ctx(), "days": 7})
    assert "tomorrow" in one.text and "in 7 days" in seven.text


def test_docs_list_every_whatsapp_template_for_approval():
    doc = (Path(__file__).resolve().parents[3] / "docs" / "NOTIFICATIONS.md").read_text(encoding="utf-8")
    for t in TEMPLATES.values():
        assert t.wa_name in doc, f"docs/NOTIFICATIONS.md is missing {t.wa_name}"


# --- queueing, consent, dedupe -------------------------------------------------------------------


async def make_cust(db, *, wa=True, email="asha@example.com", phone="9876543210") -> Customer:
    async with db() as s:
        c = Customer(name="Asha", phone=phone, email=email, whatsapp_opt_in=wa)
        s.add(c)
        await s.commit()
        return c


async def test_customer_messages_respect_whatsapp_consent_and_missing_email(db):
    both = await make_cust(db)
    async with db() as s:
        await core.notify(s, "booking_received", sample_ctx(), customer=both, suffix="a")
        await s.commit()
    got = {n.channel: n for n in await rows(db)}
    assert got["whatsapp"].status == "queued" and got["whatsapp"].to_address == "919876543210"
    assert got["email"].status == "queued" and got["email"].to_address == "asha@example.com"

    no_consent = await make_cust(db, wa=False, email=None, phone="9876543299")
    async with db() as s:
        await core.notify(s, "booking_received", sample_ctx(), customer=no_consent, suffix="b")
        await s.commit()
    skipped = {n.channel: n for n in (await rows(db)) if n.dedupe_key.endswith(("b:whatsapp", "b:email"))}
    assert skipped["whatsapp"].status == "skipped" and "opt in" in skipped["whatsapp"].error
    assert skipped["email"].status == "skipped" and "no email" in skipped["email"].error


async def test_owner_messages_use_site_settings_and_skip_when_unset(db):
    async with db() as s:
        await core.notify(s, "owner_new_enquiry", sample_ctx(), suffix="x")
        await s.commit()
    assert {n.status for n in await rows(db)} == {"skipped"}  # owner contacts not set yet
    await set_owner(db)
    async with db() as s:
        await core.notify(s, "owner_new_enquiry", sample_ctx(), suffix="y")
        await s.commit()
    fresh = [n for n in await rows(db) if n.dedupe_key.endswith(("y:whatsapp", "y:email"))]
    assert {(n.channel, n.to_address, n.status) for n in fresh} == {
        ("whatsapp", "919999900000", "queued"), ("email", "owner@example.com", "queued")}


async def test_queueing_is_idempotent_even_when_racing(db):
    await set_owner(db)
    cust = await make_cust(db)

    async def once():
        async with db() as s:
            n = await core.notify(s, "booking_received", sample_ctx(), customer=cust, booking_id=None, suffix="same")
            await s.commit()
            return n

    results = await asyncio.gather(*(once() for _ in range(5)))
    assert sum(results) == 2  # one WhatsApp + one email, no matter how many callers
    assert len(await rows(db)) == 2


async def test_unknown_template_is_rejected(db):
    async with db() as s:
        with pytest.raises(KeyError):
            await core.notify(s, "nope", {}, customer=await make_cust(db))


# --- delivery, retries, concurrency --------------------------------------------------------------


class FlakyProvider:
    name = "flaky"

    def __init__(self, *errors):
        self.errors = list(errors)
        self.sent = 0

    async def send(self, msg):
        if self.errors:
            raise self.errors.pop(0)
        self.sent += 1
        return "flaky-1"


async def queue_one(db, template="booking_received") -> Notification:
    cust = await make_cust(db, wa=False)
    async with db() as s:
        await core.notify(s, template, sample_ctx(), customer=cust, suffix=template)
        await s.commit()
    return next(n for n in await rows(db) if n.channel == "email")


async def test_console_provider_sends_logs_and_keeps_a_preview(db):
    n = await queue_one(db)
    async with db() as s:
        stats = await core.dispatch_due(s, now=NOW)
    assert (stats.sent, stats.retried, stats.failed) == (1, 0, 0)
    [sent] = await rows(db, status="sent")
    assert sent.id == n.id and sent.provider == "console" and sent.provider_msg_id.startswith("console-")
    assert sent.attempts == 1 and sent.error is None and sent.sent_at == NOW
    assert "Classic Bride" in sent.payload["rendered"]
    [msg] = ConsoleProvider.outbox
    assert msg.to == "asha@example.com" and msg.subject.startswith("We received your booking")


async def test_transient_failures_back_off_then_give_up(db):
    n = await queue_one(db)
    flaky = FlakyProvider(*[SendError("HTTP 503")] * 5)
    providers.OVERRIDES["email"] = flaky
    now, waits = NOW, []
    for attempt in range(1, 6):
        async with db() as s:
            stats = await core.dispatch_due(s, now=now)
        [row] = await rows(db, channel="email")
        if attempt < 5:
            assert row.status == "retry" and row.attempts == attempt and stats.retried == 1
            waits.append(row.next_attempt_at - now)
            async with db() as s:  # not due yet: nothing happens
                assert (await core.dispatch_due(s, now=now)).retried == 0
            now = row.next_attempt_at
        else:
            assert row.status == "failed" and stats.failed == 1 and row.error == "HTTP 503"
    assert waits == [timedelta(minutes=1), timedelta(minutes=5), timedelta(minutes=30), timedelta(hours=2)]
    assert flaky.sent == 0 and row.id == n.id


async def test_a_later_success_after_retries_is_recorded(db):
    await queue_one(db)
    providers.OVERRIDES["email"] = FlakyProvider(SendError("timeout"), SendError("timeout"))
    now = NOW
    for _ in range(3):
        async with db() as s:
            await core.dispatch_due(s, now=now)
        [row] = await rows(db, channel="email")
        now = row.next_attempt_at if row.status == "retry" else now
    assert row.status == "sent" and row.attempts == 3 and row.provider == "flaky" and row.error is None


async def test_permanent_errors_fail_immediately_and_can_be_retried_by_hand(db):
    await queue_one(db)
    providers.OVERRIDES["email"] = FlakyProvider(PermanentSendError("HTTP 400: invalid address"))
    async with db() as s:
        stats = await core.dispatch_due(s, now=NOW)
    [row] = await rows(db, channel="email")
    assert (stats.failed, row.status, row.attempts) == (1, "failed", 1) and "invalid address" in row.error
    async with db() as s:
        assert await core.retry_failed(s, row.id) is True
        assert await core.retry_failed(s, row.id) is False  # already queued again
    async with db() as s:
        assert (await core.dispatch_due(s, now=NOW + timedelta(seconds=1))).sent == 1  # flaky now succeeds


async def test_a_broken_template_fails_that_row_without_stopping_the_batch(db):
    cust = await make_cust(db, wa=False)
    async with db() as s:
        await core.notify(s, "booking_received", {"name": "X"}, customer=cust, suffix="bad")  # missing keys
        await core.notify(s, "booking_received", sample_ctx(), customer=cust, suffix="good")
        await s.commit()
    async with db() as s:
        stats = await core.dispatch_due(s, now=NOW)
    assert (stats.sent, stats.failed) == (1, 1)
    by_channel = {(n.channel, n.status) for n in await rows(db)}
    assert by_channel == {("email", "sent"), ("email", "failed"), ("whatsapp", "skipped")}


async def test_two_dispatchers_never_send_the_same_message_twice(db):
    cust = await make_cust(db, wa=False)
    async with db() as s:
        for i in range(8):
            await core.notify(s, "booking_received", sample_ctx(), customer=cust, suffix=f"n{i}")
        await s.commit()

    class Slow:
        name = "slow"

        def __init__(self):
            self.to = []

        async def send(self, msg):
            await asyncio.sleep(0.05)
            self.to.append(msg.subject + msg.to)
            return "ok"

    slow = Slow()
    providers.OVERRIDES["email"] = slow

    async def worker():
        async with db() as s:
            return await core.dispatch_due(s, now=NOW, limit=4)

    a, b, c = await asyncio.gather(worker(), worker(), worker())
    async with db() as s:
        await core.dispatch_due(s, now=NOW)  # sweep anything the three left behind
    assert len(slow.to) == 8 and a.sent + b.sent + c.sent <= 8
    emails = await rows(db, channel="email")
    assert {n.status for n in emails} == {"sent"} and all(n.attempts == 1 for n in emails)
    assert {n.status for n in await rows(db, channel="whatsapp")} == {"skipped"}  # never opted in


async def test_a_row_claimed_by_a_crashed_worker_is_picked_up_again(db):
    n = await queue_one(db)
    async with db() as s:
        row = await s.get(Notification, n.id)
        row.status, row.next_attempt_at = "sending", NOW - timedelta(minutes=1)  # claim expired
        await s.commit()
    async with db() as s:
        assert (await core.dispatch_due(s, now=NOW)).sent == 1


# --- events trigger notifications ----------------------------------------------------------------


async def deliver_all(db, now=None):
    async with db() as s:
        return await core.dispatch_due(s, now=now or datetime.now(UTC) + timedelta(minutes=1), limit=200)


async def test_booking_payment_and_cancellation_flow_queue_the_right_messages(db, client, login_as, monkeypatch):
    await set_owner(db)
    await login_as("owner")

    async def fake_order(amount_paise, receipt, **kw):
        return {"id": "order_N1"}

    monkeypatch.setattr(payments, "create_razorpay_order", fake_order)
    svc = await make_service(db, max_per_day=3)
    payload = service_payload(svc.id, 1)
    payload["customer"] = {**payload["customer"], "email": "asha@example.com"}
    ref = (await client.post("/api/v1/bookings", json=payload)).json()["ref_code"]
    got = {(n.template, n.channel) for n in await rows(db)}
    assert got == {("booking_received", "whatsapp"), ("booking_received", "email"),
                   ("owner_new_booking", "whatsapp"), ("owner_new_booking", "email")}

    order = (await client.post(f"/api/v1/bookings/{ref}/payment-order", params={"phone": customer(1)["phone"]})).json()
    body = json.dumps({"event": "payment.captured", "payload": {"payment": {"entity": {
        "id": "pay_N1", "order_id": order["order_id"], "amount": order["amount_paise"], "method": "upi"}}}}).encode()
    sig = hmac.new(b"whsec_test_secret", body, hashlib.sha256).hexdigest()
    for _ in range(3):  # duplicate deliveries must not duplicate messages
        await client.post("/api/v1/webhooks/razorpay", content=body, headers={"X-Razorpay-Signature": sig})
    confirmed = [n for n in await rows(db) if n.template in ("payment_confirmed", "owner_payment_received")]
    assert len(confirmed) == 4

    stats = await deliver_all(db)
    assert stats.failed == 0 and stats.sent == 8
    email = next(m for m in ConsoleProvider.outbox if m.template == "payment_confirmed" and m.channel == "email")
    assert [a.filename for a in email.attachments] == [f"{ref}.ics"]  # calendar file travels with the email
    wa = next(m for m in ConsoleProvider.outbox if m.template == "payment_confirmed" and m.channel == "whatsapp")
    assert wa.to == "919876543201" and wa.wa_template == "payment_confirmed" and wa.attachments == []

    async with db() as s:
        bid = str((await s.scalar(select(Booking).where(Booking.ref_code == ref))).id)
    await client.post(f"/api/v1/admin/bookings/{bid}/cancel", json={"reason": "Studio closed"})
    cancelled = [n for n in await rows(db) if n.template == "booking_cancelled"]
    assert len(cancelled) == 2 and "Studio closed" in json.dumps(cancelled[0].payload)
    pay_id = (await client.get(f"/api/v1/admin/bookings/{bid}")).json()["payments"][0]["id"]

    async def fake_refund(payment_id, amount_paise, receipt, **kw):
        return {"id": "rfnd_N1", "status": "processed"}

    monkeypatch.setattr(payments, "create_razorpay_refund", fake_refund)
    r = await client.post(f"/api/v1/admin/bookings/{bid}/refunds", json={"payment_id": pay_id, "amount_paise": 100_000})
    assert r.status_code == 201
    assert len([n for n in await rows(db) if n.template == "refund_issued"]) == 2


async def test_request_approval_notifies_the_customer(db, client, login_as):
    await login_as("owner")
    svc = await make_service(db, mode="request")
    ref = (await client.post("/api/v1/bookings", json=service_payload(svc.id, 1))).json()["ref_code"]
    assert any(n.template == "booking_received" for n in await rows(db))
    async with db() as s:
        bid = str((await s.scalar(select(Booking).where(Booking.ref_code == ref))).id)
    await client.post(f"/api/v1/admin/bookings/{bid}/approve")
    approved = [n for n in await rows(db) if n.template == "request_approved"]
    assert approved and "advance" in json.dumps(approved[0].payload).lower()


async def test_enquiries_notify_the_owner_and_acknowledge_by_email_only(db, client):
    await set_owner(db)
    r = await client.post("/api/v1/enquiries", json={"name": "Meena", "phone": "9876543210", "email": "meena@example.com", "message": "Hi"})
    assert r.status_code == 201
    got = {(n.template, n.channel, n.status) for n in await rows(db)}
    assert got == {("owner_new_enquiry", "whatsapp", "queued"), ("owner_new_enquiry", "email", "queued"),
                   ("enquiry_received", "email", "queued"), ("enquiry_received", "whatsapp", "skipped")}
    await client.post("/api/v1/enquiries", json={"name": "Nila", "phone": "9876543211"})
    assert len([n for n in await rows(db) if n.template == "enquiry_received" and n.channel == "email" and n.status == "queued"]) == 1


async def test_a_failing_provider_never_breaks_the_booking(db, client):
    providers.OVERRIDES["email"] = FlakyProvider(*[SendError("down")] * 10)
    providers.OVERRIDES["whatsapp"] = FlakyProvider(*[SendError("down")] * 10)
    svc = await make_service(db)
    r = await client.post("/api/v1/bookings", json=service_payload(svc.id, 1))
    assert r.status_code == 201  # messages are only queued during the request
    assert all(n.status in ("queued", "skipped") for n in await rows(db))


# --- scheduled messages --------------------------------------------------------------------------


async def add_booking(db, svc_id=None, *, batch_id=None, days=0, status="confirmed", idx=1, event=None) -> Booking:
    today = NOW.astimezone(IST).date()
    async with db() as s:
        c = Customer(name=f"Cust {idx}", phone=f"98765432{idx:02d}", email=f"c{idx}@example.com", whatsapp_opt_in=True)
        s.add(c)
        await s.flush()
        b = Booking(ref_code=f"DGS-T-{idx:05d}", customer_id=c.id, booking_type="class" if batch_id else "service",
                    service_id=svc_id, class_batch_id=batch_id, event_date=event or today + timedelta(days=days),
                    status=status, total_paise=100, advance_paise=30, paid_paise=30)
        s.add(b)
        await s.commit()
        return b


async def test_daily_schedule_creates_the_right_reminders_once(db):
    await set_owner(db)
    bridal = await make_service(db, slug="bridal-pkg", max_per_day=20)  # make_service names its category cat-<slug>
    async with db() as s:
        cat = await s.scalar(select(ServiceCategory).where(ServiceCategory.slug == "cat-bridal-pkg"))
        cat.slug = "bridal"
        await s.commit()
    party = await make_service(db, slug="party-pkg", max_per_day=20)
    batch = await make_batch(db)
    for i, d in enumerate((7, 2, 1), start=1):
        await add_booking(db, bridal.id, days=d, idx=i)
    await add_booking(db, party.id, days=7, idx=4)  # non-bridal: only the 1-day reminder
    await add_booking(db, party.id, days=1, idx=5)
    await add_booking(db, batch_id=batch.id, days=1, idx=6)  # class: 1 day
    await add_booking(db, bridal.id, days=2, idx=7, status="held")  # not confirmed: no reminder
    await add_booking(db, bridal.id, days=1, idx=8, status="cancelled")

    async with db() as s:
        counts = await core.schedule_daily(s, now=NOW)
    reminders = [n for n in await rows(db) if n.template == "booking_reminder" and n.status == "queued"]
    by_ref = {}
    for n in reminders:
        by_ref.setdefault(n.payload["ctx"]["ref"], set()).add(n.payload["ctx"]["days"])
    assert by_ref == {"DGS-T-00001": {7}, "DGS-T-00002": {2}, "DGS-T-00003": {1}, "DGS-T-00005": {1}, "DGS-T-00006": {1}}
    assert counts["reminders"] == 10 and all(n.next_attempt_at == datetime(2026, 12, 5, 3, 30, tzinfo=UTC) for n in reminders)  # 09:00 IST

    async with db() as s:
        again = await core.schedule_daily(s, now=NOW)
    assert again == {"reminders": 0, "thank_yous": 0, "summary": 0}  # idempotent


async def test_thank_you_goes_out_the_day_after_with_the_review_link(db):
    await set_owner(db)
    svc = await make_service(db, max_per_day=20)
    await add_booking(db, svc.id, days=-1, idx=1)
    await add_booking(db, svc.id, days=-1, idx=2, status="completed")
    await add_booking(db, svc.id, days=-1, idx=3, status="cancelled")
    await add_booking(db, svc.id, days=-2, idx=4)
    async with db() as s:
        assert (await core.schedule_daily(s, now=NOW))["thank_yous"] == 4  # 2 bookings x (whatsapp + email)
    ty = [n for n in await rows(db) if n.template == "thank_you_review"]
    assert {n.payload["ctx"]["ref"] for n in ty} == {"DGS-T-00001", "DGS-T-00002"}
    assert all(n.payload["ctx"]["review_url"] == "https://g.page/r/abc" for n in ty)  # from site settings
    assert all(n.next_attempt_at == datetime(2026, 12, 5, 4, 30, tzinfo=UTC) for n in ty)  # 10:00 IST


async def test_owner_daily_summary_counts(db):
    await set_owner(db)
    svc = await make_service(db, max_per_day=20)
    await add_booking(db, svc.id, days=0, idx=1)
    await add_booking(db, svc.id, days=1, idx=2)
    await add_booking(db, svc.id, days=3, idx=3, status="pending_approval")
    async with db() as s:
        await core.schedule_daily(s, now=NOW)
    [wa] = [n for n in await rows(db) if n.template == "owner_daily_summary" and n.channel == "email"]
    ctx = wa.payload["ctx"]
    assert ctx["today_lines"] == ["[DEMO] Bridal for Cust 1"] and ctx["tomorrow_count"] == 1 and ctx["pending_approvals"] == 1
    assert ctx["date_text"] == "Saturday 05 December 2026"
    assert (await deliver_all(db, now=NOW + timedelta(minutes=1))).sent >= 1
    assert any("Daily summary" in m.subject for m in ConsoleProvider.outbox)


# --- real providers (HTTP shapes, error classification) ------------------------------------------


@pytest.fixture
def real_env(monkeypatch):
    from app.core.config import get_settings

    for k, v in {"RESEND_API_KEY": "re_test_123", "WHATSAPP_TOKEN": "wa_test_tok", "WHATSAPP_PHONE_NUMBER_ID": "555000",
                 "EMAIL_FROM": "Studio <hello@studio.test>"}.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def outbound(**over):
    r = TEMPLATES["payment_confirmed"].render(sample_ctx())
    base = dict(channel="email", to="asha@example.com", template="payment_confirmed", subject=r.subject, text=r.text,
                html=r.html, wa_template="payment_confirmed", wa_params=r.wa_params, attachments=r.attachments)
    return providers.Outbound(**{**base, **over})


async def test_resend_request_shape_with_attachment(real_env):
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen.update(url=str(req.url), auth=req.headers["authorization"], body=json.loads(req.read()))
        return httpx.Response(200, json={"id": "re_msg_1"})

    mid = await ResendEmailProvider(httpx.MockTransport(handler)).send(outbound())
    assert mid == "re_msg_1" and seen["url"] == "https://api.resend.com/emails" and seen["auth"] == "Bearer re_test_123"
    assert seen["body"]["from"] == "Studio <hello@studio.test>" and seen["body"]["to"] == ["asha@example.com"]
    att = seen["body"]["attachments"][0]
    assert att["filename"].endswith(".ics") and base64.b64decode(att["content"]).startswith(b"BEGIN:VCALENDAR")


async def test_meta_whatsapp_sends_the_template_with_ordered_variables(real_env):
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen.update(url=str(req.url), auth=req.headers["authorization"], body=json.loads(req.read()))
        return httpx.Response(200, json={"messages": [{"id": "wamid.1"}]})

    msg = outbound(channel="whatsapp", to="919876543210")
    assert await MetaWhatsAppProvider(httpx.MockTransport(handler)).send(msg) == "wamid.1"
    assert seen["url"] == "https://graph.facebook.com/v21.0/555000/messages" and seen["auth"] == "Bearer wa_test_tok"
    b = seen["body"]
    assert b["messaging_product"] == "whatsapp" and b["to"] == "919876543210" and b["type"] == "template"
    assert b["template"]["name"] == "payment_confirmed" and b["template"]["language"] == {"code": "en"}
    assert [p["text"] for p in b["template"]["components"][0]["parameters"]] == msg.wa_params


@pytest.mark.parametrize(("status", "kind"), [(400, PermanentSendError), (401, PermanentSendError), (422, PermanentSendError),
                                              (429, SendError), (500, SendError), (503, SendError)])
async def test_http_errors_are_classified_transient_or_permanent(real_env, status, kind):
    transport = httpx.MockTransport(lambda r: httpx.Response(status, json={"error": "x"}))
    with pytest.raises(kind) as exc:
        await ResendEmailProvider(transport).send(outbound())
    assert (type(exc.value) is PermanentSendError) == (kind is PermanentSendError)


async def test_network_errors_are_transient_and_missing_keys_permanent(real_env, monkeypatch):
    def boom(req):
        raise httpx.ConnectError("down")

    with pytest.raises(SendError) as e1:
        await MetaWhatsAppProvider(httpx.MockTransport(boom)).send(outbound(channel="whatsapp"))
    assert type(e1.value) is SendError
    monkeypatch.setenv("RESEND_API_KEY", "")
    from app.core.config import get_settings

    get_settings.cache_clear()
    with pytest.raises(PermanentSendError):
        await ResendEmailProvider().send(outbound())


def test_provider_selection_defaults_to_the_dev_console(monkeypatch):
    from app.core.config import get_settings

    assert providers.get_provider("email").name == "console" and providers.get_provider("whatsapp").name == "console"
    monkeypatch.setenv("NOTIFY_EMAIL_PROVIDER", "resend")
    monkeypatch.setenv("NOTIFY_WHATSAPP_PROVIDER", "meta")
    get_settings.cache_clear()
    assert providers.get_provider("email").name == "resend" and providers.get_provider("whatsapp").name == "meta"
    monkeypatch.setenv("NOTIFY_EMAIL_PROVIDER", "carrier-pigeon")
    get_settings.cache_clear()
    with pytest.raises(PermanentSendError):
        providers.get_provider("email")
    get_settings.cache_clear()


# --- admin API and worker ------------------------------------------------------------------------


async def test_admin_notification_log_retry_and_dispatch(db, client, login_as):
    assert (await client.get("/api/v1/admin/notifications")).status_code == 401
    await login_as("staff")
    await queue_one(db)
    assert (await client.get("/api/v1/admin/notifications", params={"status": "queued"})).json()[0]["template"] == "booking_received"
    assert (await client.get("/api/v1/admin/notifications/summary")).json() == {"queued": 1, "skipped": 1}
    assert (await client.post("/api/v1/admin/notifications/dispatch")).json() == {"sent": 1, "retried": 0, "failed": 0}
    sent = (await client.get("/api/v1/admin/notifications", params={"status": "sent"})).json()[0]
    assert sent["provider"] == "console" and "Classic Bride" in sent["preview"]
    assert (await client.post(f"/api/v1/admin/notifications/{sent['id']}/retry")).status_code == 409  # only failed ones
    assert (await client.get("/api/v1/admin/notifications", params={"status": "bogus"})).status_code == 422


def test_beat_dispatches_every_minute_and_plans_the_day_at_8am():
    from app.workers.celery_app import celery_app

    sched = celery_app.conf.beat_schedule
    assert sched["notify-dispatch"]["task"] == "notify.dispatch" and len(sched["notify-dispatch"]["schedule"].minute) == 60
    daily = sched["notify-daily"]["schedule"]
    assert daily.hour == {8} and daily.minute == {0}
