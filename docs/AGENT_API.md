# Agent API (`/agent/v1`)

For a voice booking agent and a video-ad agent (spec 7.3). Docs also live at `/docs` on the API under "agent".

## Keys
Admin > Agents > **Add agent key** (owner only). The key is shown **once**; only a SHA-256 hash is stored. Revoke a key to stop it immediately.
Send it as `Authorization: Bearer dgs_agent_...` (or `X-API-Key`). Each key has scopes:

| Scope | Allows |
|---|---|
| `catalogue:read` | `GET /agent/v1/catalogue` services, prices (paise), add-ons, classes + batches |
| `availability:read` | `GET /agent/v1/availability?service_id=&month=YYYY-MM` or `&day=YYYY-MM-DD` |
| `bookings:create` | `POST /agent/v1/bookings` (same body as the website booking, without captcha) |
| `promotions:read` | `GET /agent/v1/promotions` current offers, featured services, upcoming batches |
| `media:write` | `POST /agent/v1/media/presign` then upload, then `POST /agent/v1/media/complete` |

## Rules
- Bookings use the website's rules (no double booking, class seats, holds). `source` is set to `voice`.
- `accept_policies` must be `true`: **the agent must tell the caller the cancellation policy first.**
- The customer receives the normal "booking received" WhatsApp/email, and the response includes `payment_url`.
- Uploaded media is a **draft** (watermarked, metadata stripped) until the owner approves it in Admin > Agents.
- Prices are always integer paise.

## Open items
- The voice/video agents themselves are not built here: this is the API they plug into.
- A phone/SMS payment-link message is limited to the channels already configured (WhatsApp, email).
