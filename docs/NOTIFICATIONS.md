# Notifications

Messages are **queued in the same database transaction as the event** (booking, payment, cancellation, refund,
enquiry), then **delivered by the worker** (`notify.dispatch`, every minute) with retries. A slow or broken provider can
never break a booking or a payment. Every message is a row in the `notifications` table and is visible in
**Admin > Notifications** (status, attempts, error, and a preview of what was sent).

## Providers (default: dev console, no accounts needed)
| Channel | `NOTIFY_*_PROVIDER` | What it does |
|---|---|---|
| email | `console` (default) | Logs the message and keeps it in memory. Nothing leaves your machine. |
| email | `resend` | Sends through Resend. Needs `RESEND_API_KEY` and `EMAIL_FROM` (a verified sender/domain). |
| whatsapp | `console` (default) | Same dev behaviour. |
| whatsapp | `meta` | WhatsApp Cloud API. Needs `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID` and the approved templates below. |

Also set: `SITE_URL` (links in messages), `OWNER_WHATSAPP` / `OWNER_EMAIL` (or fill business details in
Admin > Site content; the env vars win). `NOTIFY_WHATSAPP_PROVIDER=meta` with a BSP such as Interakt/Gupshup needs a
small new provider class (same interface as `MetaWhatsAppProvider` in `app/services/notify/providers.py`).

## Who gets what
- Customer **WhatsApp**: only if they ticked "Send updates on WhatsApp" when booking. Otherwise the row is recorded as
  `skipped` with the reason. Customer **email**: if they gave one.
- Owner: WhatsApp and email at the contacts above. If not set, rows are `skipped` ("owner ... not set").
- Enquiry form acknowledgement goes by email only (the form has no WhatsApp consent).

## Retries
Transient failures (network, HTTP 429/5xx) retry after 1 min, 5 min, 30 min, 2 h, then the message is marked `failed`
after 5 attempts. Permanent failures (HTTP 4xx, missing credentials) fail at once. A failed message can be retried from
the admin. A worker that dies mid-send releases its claim after 10 minutes. Several workers are safe (`SKIP LOCKED`).

## Schedule (worker, IST)
- `notify.dispatch`: every minute.
- `notify.daily`: 08:00. Queues today's reminders (sent 09:00), yesterday's thank-yous (sent 10:00) and the owner's
  morning summary. Re-running is safe (each message has a dedupe key).
- Reminders: bridal services at 7, 2 and 1 days before; every other service and classes 1 day before. Only confirmed bookings.

## WhatsApp templates to submit to Meta for approval
Category **Utility** (the owner summary is internal). Language `en` (set `WHATSAPP_LANGUAGE`). Variables are positional
and must match this order exactly; the app sends exactly this many.

| Template name | Body |
|---|---|
| `booking_received` | Hi {{1}}, we received your booking for {{2}} on {{3}}. Reference {{4}}. View it here: {{5}} |
| `referral_code` | Hi {{1}}, your Divi's Glow Studio referral code is {{2}}. Friends get {{3}}% off when they use it at booking. |
| `request_approved` | Hi {{1}}, {{2}} on {{3}} is available. Please pay the advance of {{4}} to confirm: {{5}} |
| `payment_confirmed` | Hi {{1}}, your payment of {{4}} is received and {{2}} on {{3}} is confirmed. Details: {{5}} |
| `booking_reminder` | Hi {{1}}, a reminder that {{2}} is {{3}} ({{4}}). Details: {{5}} |
| `booking_cancelled` | Hi {{1}}, your booking {{3}} for {{2}} has been cancelled. If you paid, we will contact you about your refund. |
| `refund_issued` | Hi {{1}}, we have refunded {{2}} for booking {{3}}. |
| `thank_you_review` | Hi {{1}}, thank you for choosing Divi's Glow Studio for {{2}}. We would love a review: {{3}} |
| `enquiry_received` | Hi {{1}}, thank you for your enquiry to Divi's Glow Studio. We will get back to you soon. |
| `owner_new_booking` | New booking from {{1}}: {{2}} on {{3}} (ref {{4}}). Open: {{5}} |
| `owner_payment_received` | Payment received from {{1}}: {{2}} for {{3}} (ref {{4}}). Open: {{5}} |
| `owner_new_enquiry` | New enquiry from {{1}} ({{2}}) about {{3}}. Open: {{4}} |
| `owner_daily_summary` | Daily summary for {{1}}: {{2}} bookings today, {{3}} tomorrow, {{4}} need action. Open: {{5}} |

The `.ics` calendar file is attached to the **email** only (WhatsApp templates can't carry it); the WhatsApp message
links to the booking page, which has "Add to calendar".

## Going live checklist
1. Create a Resend account, verify the sending domain, set `RESEND_API_KEY`, `EMAIL_FROM`, `NOTIFY_EMAIL_PROVIDER=resend`.
2. Set up WhatsApp Cloud API (or a BSP), get the templates above approved, set the `WHATSAPP_*` vars and
   `NOTIFY_WHATSAPP_PROVIDER=meta`.
3. Send yourself a test booking and enquiry; check Admin > Notifications shows `sent`.
