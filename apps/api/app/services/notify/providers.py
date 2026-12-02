"""Delivery providers. One small interface; the default is a console "dev" provider so the whole
notification pipeline works (and is testable) with no WhatsApp or email account.

Real providers are selected per channel with NOTIFY_EMAIL_PROVIDER / NOTIFY_WHATSAPP_PROVIDER:
    console (default)  logs the message and keeps it in memory; nothing leaves the machine
    resend             Resend (https://resend.com) for email
    meta               Meta WhatsApp Cloud API (approved templates only)
"""

import base64
import logging
import uuid
from dataclasses import dataclass, field
from typing import Protocol

import httpx

from app.core.config import get_settings

log = logging.getLogger("notify")


class SendError(Exception):
    """Transient failure: try again later (network, 429, 5xx)."""


class PermanentSendError(SendError):
    """Will never succeed (bad number, rejected template, 4xx): don't retry."""


@dataclass(frozen=True)
class Attachment:
    filename: str
    mime: str
    content: bytes


@dataclass
class Outbound:
    channel: str  # "email" | "whatsapp"
    to: str  # email address, or digits with country code for WhatsApp
    template: str
    subject: str
    text: str
    html: str
    wa_template: str
    wa_params: list[str]
    attachments: list[Attachment] = field(default_factory=list)


class Provider(Protocol):
    name: str

    async def send(self, msg: Outbound) -> str:
        """Send and return the provider's message id. Raise SendError / PermanentSendError."""


class ConsoleProvider:
    """Dev provider: logs the message and records it in `outbox`. Never contacts anyone."""

    name = "console"
    outbox: list[Outbound] = []  # inspectable in dev and tests

    async def send(self, msg: Outbound) -> str:
        ConsoleProvider.outbox.append(msg)
        att = f" +{len(msg.attachments)} attachment(s)" if msg.attachments else ""
        log.info(
            "[dev %s] to=%s template=%s%s\n%s", msg.channel, msg.to, msg.template, att, msg.text
        )
        return f"console-{uuid.uuid4().hex[:12]}"


def _classify(resp: httpx.Response) -> None:
    if resp.status_code < 400:
        return
    # 429 and 5xx are worth retrying; other 4xx will not get better
    if resp.status_code == 429 or resp.status_code >= 500:
        raise SendError(f"HTTP {resp.status_code}")
    raise PermanentSendError(f"HTTP {resp.status_code}: {resp.text[:200]}")


class ResendEmailProvider:
    name = "resend"

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None):
        self.transport = transport

    async def send(self, msg: Outbound) -> str:
        s = get_settings()
        if not s.resend_api_key:
            raise PermanentSendError("RESEND_API_KEY is not set")
        body: dict[str, object] = {
            "from": s.email_from,
            "to": [msg.to],
            "subject": msg.subject,
            "html": msg.html,
            "text": msg.text,
        }
        if msg.attachments:
            body["attachments"] = [
                {"filename": a.filename, "content": base64.b64encode(a.content).decode()}
                for a in msg.attachments
            ]
        try:
            async with httpx.AsyncClient(timeout=15, transport=self.transport) as c:
                r = await c.post(
                    "https://api.resend.com/emails",
                    headers={"Authorization": f"Bearer {s.resend_api_key}"},
                    json=body,
                )
        except httpx.HTTPError as e:
            raise SendError(f"network: {e.__class__.__name__}") from e
        _classify(r)
        return str(r.json().get("id", ""))


class MetaWhatsAppProvider:
    """WhatsApp Cloud API. Business-initiated messages need pre-approved templates, so we send the
    template name plus ordered body variables (see docs/NOTIFICATIONS.md for the template list)."""

    name = "meta"

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None):
        self.transport = transport

    async def send(self, msg: Outbound) -> str:
        s = get_settings()
        if not (s.whatsapp_token and s.whatsapp_phone_number_id):
            raise PermanentSendError("WHATSAPP_TOKEN / WHATSAPP_PHONE_NUMBER_ID are not set")
        body = {
            "messaging_product": "whatsapp",
            "to": msg.to,
            "type": "template",
            "template": {
                "name": msg.wa_template,
                "language": {"code": s.whatsapp_language},
                "components": [
                    {
                        "type": "body",
                        "parameters": [{"type": "text", "text": p} for p in msg.wa_params],
                    }
                ],
            },
        }
        url = f"https://graph.facebook.com/{s.whatsapp_api_version}/{s.whatsapp_phone_number_id}/messages"
        try:
            async with httpx.AsyncClient(timeout=15, transport=self.transport) as c:
                r = await c.post(
                    url, headers={"Authorization": f"Bearer {s.whatsapp_token}"}, json=body
                )
        except httpx.HTTPError as e:
            raise SendError(f"network: {e.__class__.__name__}") from e
        _classify(r)
        msgs = r.json().get("messages") or [{}]
        return str(msgs[0].get("id", ""))


# Tests (or a future admin switch) can replace a channel's provider here.
OVERRIDES: dict[str, Provider] = {}


def get_provider(channel: str) -> Provider:
    if channel in OVERRIDES:
        return OVERRIDES[channel]
    s = get_settings()
    name = s.notify_email_provider if channel == "email" else s.notify_whatsapp_provider
    if name == "console":
        return ConsoleProvider()
    if channel == "email" and name == "resend":
        return ResendEmailProvider()
    if channel == "whatsapp" and name == "meta":
        return MetaWhatsAppProvider()
    raise PermanentSendError(f"Unknown {channel} provider: {name}")
