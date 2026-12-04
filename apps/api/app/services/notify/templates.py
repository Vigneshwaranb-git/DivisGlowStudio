"""Message templates. Each renders from a plain JSON context (stored on the outbox row), so a message
can be rendered, retried or previewed later without touching the database again.

Every dynamic value is HTML-escaped in the email body: a customer can type anything as their name.
WhatsApp sends the template NAME plus ordered variables, so `wa_params` must match the body variables of
the approved template (docs/NOTIFICATIONS.md).
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from html import escape

from app.services.ics import booking_ics
from app.services.notify.providers import Attachment

STUDIO = "Divi's Glow Studio"


@dataclass(frozen=True)
class Rendered:
    subject: str
    text: str
    html: str
    wa_params: list[str]
    attachments: list[Attachment]


@dataclass(frozen=True)
class TemplateDef:
    audience: str  # "customer" | "owner"
    wa_name: str  # WhatsApp template name to register with Meta
    render: Callable[[dict], Rendered]
    wa_body: str  # the exact body to submit for approval ({{1}}.. match wa_params order)


def _e(v: object) -> str:
    return escape(str(v if v is not None else ""), quote=True)


def _html(title: str, lines: list[str], cta: tuple[str, str] | None = None) -> str:
    body = "".join(f'<p style="margin:0 0 12px">{_e(line)}</p>' for line in lines)
    button = (
        f'<p style="margin:20px 0"><a href="{_e(cta[1])}" style="background:#4A1C3B;color:#FBF7F2;'
        f'padding:12px 24px;border-radius:999px;text-decoration:none;font-weight:600">{_e(cta[0])}</a></p>'
        if cta
        else ""
    )
    return (
        '<div style="font-family:Arial,sans-serif;background:#FBF7F2;padding:24px;color:#2B2326">'
        '<div style="max-width:520px;margin:auto;background:#fff;border-radius:16px;padding:24px">'
        f'<h2 style="font-family:Georgia,serif;color:#4A1C3B;margin:0 0 16px">{_e(title)}</h2>{body}{button}'
        f'<p style="color:#7A6A70;font-size:12px;margin-top:24px">{_e(STUDIO)}, Salem</p></div></div>'
    )


def _make(
    subject: str,
    lines: list[str],
    params: list[str],
    cta: tuple[str, str] | None = None,
    attachments: list[Attachment] | None = None,
) -> Rendered:
    text = "\n\n".join(lines + ([f"{cta[0]}: {cta[1]}"] if cta else []))
    return Rendered(
        subject, text, _html(subject, lines, cta), [str(p) for p in params], attachments or []
    )


def _when(ctx: dict) -> str:
    return ctx.get("date_text") or "your date"


# ------------------------------------------------------------------ customer messages


def booking_received(c: dict) -> Rendered:
    kind = c.get("kind")
    if kind == "request":
        status = "We have received your request and will check availability, then send you a payment link."
    elif kind == "class":
        status = "Your seat is held for 10 minutes while you complete the payment."
    else:
        status = "Your date is held for 10 minutes while you complete the payment."
    lines = [
        f"Hi {c['name']},",
        f"Thank you for booking {c['title']} for {_when(c)}.",
        status,
        f"Your reference is {c['ref']}.",
    ]
    return _make(
        f"We received your booking {c['ref']}",
        lines,
        [c["name"], c["title"], _when(c), c["ref"], c["link"]],
        ("View your booking", c["link"]),
    )


def request_approved(c: dict) -> Rendered:
    lines = [
        f"Hi {c['name']},",
        f"Good news: {c['title']} on {_when(c)} is available.",
        f"Please pay the advance of {c['advance_text']} within {c.get('hold_hours', 24)} hours to confirm it.",
        f"Reference {c['ref']}.",
    ]
    return _make(
        f"Your date is available: pay to confirm ({c['ref']})",
        lines,
        [c["name"], c["title"], _when(c), c["advance_text"], c["link"]],
        ("Pay now", c["link"]),
    )


def payment_confirmed(c: dict) -> Rendered:
    lines = [
        f"Hi {c['name']},",
        f"Your payment of {c['paid_text']} is received and your booking is confirmed.",
        f"{c['title']}: {_when(c)}. Reference {c['ref']}.",
    ]
    if c.get("balance_text"):
        lines.append(f"Balance of {c['balance_text']} is payable at the studio.")
    attachments: list[Attachment] = []
    if c.get("ics"):
        i = c["ics"]
        ics = booking_ics(
            ref=c["ref"],
            title=f"{i['title']} ({STUDIO})",
            start=datetime.fromisoformat(i["start_at"]) if i.get("start_at") else None,
            end=datetime.fromisoformat(i["end_at"]) if i.get("end_at") else None,
            event_date=datetime.fromisoformat(i["event_date"]).date()
            if i.get("event_date")
            else None,
            location=i.get("location"),
            description=f"Booking reference {c['ref']}",
        )
        attachments.append(Attachment(f"{c['ref']}.ics", "text/calendar", ics.encode()))
    return _make(
        f"Booking confirmed: {c['title']} ({c['ref']})",
        lines,
        [c["name"], c["title"], _when(c), c["paid_text"], c["link"]],
        ("View your booking", c["link"]),
        attachments,
    )


def booking_reminder(c: dict) -> Rendered:
    days = int(c["days"])
    when = "tomorrow" if days == 1 else f"in {days} days"
    lines = [
        f"Hi {c['name']},",
        f"A reminder that {c['title']} is {when} ({_when(c)}).",
        f"Reference {c['ref']}. If anything changes, please let us know.",
    ]
    return _make(
        f"Reminder: {c['title']} {when}",
        lines,
        [c["name"], c["title"], when, _when(c), c["link"]],
        ("View your booking", c["link"]),
    )


def booking_cancelled(c: dict) -> Rendered:
    lines = [
        f"Hi {c['name']},",
        f"Your booking {c['ref']} for {c['title']} ({_when(c)}) has been cancelled.",
    ]
    if c.get("reason"):
        lines.append(f"Reason: {c['reason']}")
    lines.append(
        "If you paid, we will contact you about your refund."
        if c.get("paid")
        else "No payment was taken."
    )
    return _make(f"Booking cancelled ({c['ref']})", lines, [c["name"], c["title"], c["ref"]])


def refund_issued(c: dict) -> Rendered:
    lines = [
        f"Hi {c['name']},",
        f"We have refunded {c['amount_text']} for booking {c['ref']} ({c['title']}).",
        "Online refunds usually reach your account in 5 to 7 working days."
        if c.get("online")
        else "The amount was returned to you at the studio.",
    ]
    return _make(f"Refund issued ({c['ref']})", lines, [c["name"], c["amount_text"], c["ref"]])


def thank_you_review(c: dict) -> Rendered:
    lines = [
        f"Hi {c['name']},",
        f"Thank you for choosing {STUDIO} for {c['title']}. We loved having you.",
        "If you have a minute, we would be grateful for a review.",
    ]
    return _make(
        "Thank you! Would you leave us a review?",
        lines,
        [c["name"], c["title"], c["review_url"]],
        ("Leave a review", c["review_url"]),
    )


def referral_code(c: dict) -> Rendered:
    lines = [
        f"Hi {c['name']},",
        f"Your {STUDIO} referral code is {c['code']}.",
        f"Friends who enter it when they book get {c['percent']}% off, and we thank you once their booking is confirmed.",
    ]
    return _make(
        "Your referral code",
        lines,
        [c["name"], c["code"], str(c["percent"])],
    )


def enquiry_received(c: dict) -> Rendered:
    lines = [
        f"Hi {c['name']},",
        "Thank you for your enquiry. We have received it and will get back to you soon.",
    ]
    return _make(f"We received your enquiry: {STUDIO}", lines, [c["name"]])


# ------------------------------------------------------------------ owner messages


def owner_new_booking(c: dict) -> Rendered:
    what = {"request": "REQUEST (needs your approval)", "class": "class enrolment"}.get(
        str(c.get("kind")), "booking (awaiting payment)"
    )
    lines = [
        f"New {what}: {c['title']} on {_when(c)}.",
        f"{c['customer']} · {c['phone']} · ref {c['ref']}",
    ]
    return _make(
        f"New {what}: {c['title']}",
        lines,
        [c["customer"], c["title"], _when(c), c["ref"], c["admin_url"]],
        ("Open admin", c["admin_url"]),
    )


def owner_payment_received(c: dict) -> Rendered:
    lines = [
        f"Payment received: {c['paid_text']} from {c['customer']} for {c['title']} ({_when(c)}).",
        f"Ref {c['ref']}. The booking is confirmed.",
    ]
    return _make(
        f"Payment received: {c['title']}",
        lines,
        [c["customer"], c["paid_text"], c["title"], c["ref"], c["admin_url"]],
        ("Open admin", c["admin_url"]),
    )


def owner_new_enquiry(c: dict) -> Rendered:
    lines = [
        f"New enquiry from {c['name']} ({c['phone']}).",
        f"Interested in: {c.get('interest') or 'not specified'}"
        + (f", event {c['date_text']}" if c.get("date_text") else ""),
        f"Message: {c.get('message') or '(none)'}",
    ]
    return _make(
        f"New enquiry from {c['name']}",
        lines,
        [c["name"], c["phone"], c.get("interest") or "-", c["admin_url"]],
        ("Open admin", c["admin_url"]),
    )


def owner_daily_summary(c: dict) -> Rendered:
    today = c.get("today_lines") or []
    lines = [
        f"Good morning! Here is {c['date_text']}.",
        "Today: " + ("; ".join(today) if today else "no bookings"),
        f"Tomorrow: {c['tomorrow_count']} booking(s).",
        f"Needs your action: {c['pending_approvals']} request(s) to approve, "
        f"{c['awaiting_payment']} awaiting payment, {c['new_enquiries']} new enquiries.",
    ]
    return _make(
        f"Daily summary: {c['date_text']}",
        lines,
        [
            c["date_text"],
            str(len(today)),
            str(c["tomorrow_count"]),
            str(c["pending_approvals"] + c["new_enquiries"]),
            c["admin_url"],
        ],
        ("Open admin", c["admin_url"]),
    )


TEMPLATES: dict[str, TemplateDef] = {
    "booking_received": TemplateDef(
        "customer",
        "booking_received",
        booking_received,
        "Hi {{1}}, we received your booking for {{2}} on {{3}}. Reference {{4}}. View it here: {{5}}",
    ),
    "referral_code": TemplateDef(
        "customer",
        "referral_code",
        referral_code,
        "Hi {{1}}, your Divi's Glow Studio referral code is {{2}}. Friends get {{3}}% off when they use it at booking.",
    ),
    "request_approved": TemplateDef(
        "customer",
        "request_approved",
        request_approved,
        "Hi {{1}}, {{2}} on {{3}} is available. Please pay the advance of {{4}} to confirm: {{5}}",
    ),
    "payment_confirmed": TemplateDef(
        "customer",
        "payment_confirmed",
        payment_confirmed,
        "Hi {{1}}, your payment of {{4}} is received and {{2}} on {{3}} is confirmed. Details: {{5}}",
    ),
    "booking_reminder": TemplateDef(
        "customer",
        "booking_reminder",
        booking_reminder,
        "Hi {{1}}, a reminder that {{2}} is {{3}} ({{4}}). Details: {{5}}",
    ),
    "booking_cancelled": TemplateDef(
        "customer",
        "booking_cancelled",
        booking_cancelled,
        "Hi {{1}}, your booking {{3}} for {{2}} has been cancelled. If you paid, we will contact you about your refund.",
    ),
    "refund_issued": TemplateDef(
        "customer",
        "refund_issued",
        refund_issued,
        "Hi {{1}}, we have refunded {{2}} for booking {{3}}.",
    ),
    "thank_you_review": TemplateDef(
        "customer",
        "thank_you_review",
        thank_you_review,
        "Hi {{1}}, thank you for choosing Divi's Glow Studio for {{2}}. We would love a review: {{3}}",
    ),
    "enquiry_received": TemplateDef(
        "customer",
        "enquiry_received",
        enquiry_received,
        "Hi {{1}}, thank you for your enquiry to Divi's Glow Studio. We will get back to you soon.",
    ),
    "owner_new_booking": TemplateDef(
        "owner",
        "owner_new_booking",
        owner_new_booking,
        "New booking from {{1}}: {{2}} on {{3}} (ref {{4}}). Open: {{5}}",
    ),
    "owner_payment_received": TemplateDef(
        "owner",
        "owner_payment_received",
        owner_payment_received,
        "Payment received from {{1}}: {{2}} for {{3}} (ref {{4}}). Open: {{5}}",
    ),
    "owner_new_enquiry": TemplateDef(
        "owner",
        "owner_new_enquiry",
        owner_new_enquiry,
        "New enquiry from {{1}} ({{2}}) about {{3}}. Open: {{4}}",
    ),
    "owner_daily_summary": TemplateDef(
        "owner",
        "owner_daily_summary",
        owner_daily_summary,
        "Daily summary for {{1}}: {{2}} bookings today, {{3}} tomorrow, {{4}} need action. Open: {{5}}",
    ),
}
