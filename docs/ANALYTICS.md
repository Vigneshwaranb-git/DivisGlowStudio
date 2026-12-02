# Analytics and marketing (Phase 7, spec section 15)

Everything is **inert until you configure it**, and nothing in the browser loads or sends before the visitor accepts cookies.

## What is built
| Piece | Where | Notes |
|---|---|---|
| Cookie consent banner | `components/consent-banner.tsx`, `lib/consent.ts` | Accept and Reject are equally prominent. Choice stored in a first-party cookie (`dgs_consent`, 180 days). Footer "Cookie settings" re-opens it. Shown only when a GA4 or Pixel id is configured. |
| GA4 + Meta Pixel loader | `lib/analytics.ts`, `components/analytics.tsx` | Scripts are added only after consent. Withdrawing consent disables GA, revokes the Pixel and deletes `_ga*`, `_fbp`, `_fbc` cookies. |
| The 9 events | `lib/analytics.ts` | `view_package`, `click_whatsapp`, `click_call`, `begin_booking`, `select_date`, `add_payment_info`, `booking_confirmed` (with value), `class_enrol`, `enquiry_submitted`. Call/WhatsApp clicks are caught by one delegated listener, so every button counts. GA4 also gets its standard `purchase` event for revenue reports. |
| UTM / referrer capture | `lib/attribution.ts` | First touch per browser session, in `sessionStorage` (no cookie). Sent with every booking and enquiry as `tracking`, stored in `bookings.tracking` / `enquiries.tracking`, and the `source` label (UTM source or referrer host) is stored on the booking. |
| Meta Conversions API | `app/services/analytics.py` | Server-side `Purchase` (payment confirmed) and `Lead` (enquiry), sent by the worker after the database commit. Same `event_id` as the browser Pixel, so Meta counts each conversion once. Email and phone are SHA-256 hashed. Default provider is `console` (logs only). |
| Admin reports | Admin > Reports (`/admin/reports`) | Enquiries, bookings, confirmed bookings and revenue by source, plus a funnel (enquiries, started, confirmed, completed, cancelled). Built from our own database, so ad blockers do not affect it. |

## Privacy decisions (DPDP Act 2023)
- Browser analytics and marketing cookies: **opt-in only**.
- Cross-site identifiers (Meta `_fbp`/`_fbc`, click ids `fbclid`/`gclid`, the shared event id) are sent to our API and stored **only if the visitor accepted**. The API enforces this too (`Tracking.for_storage`), not just the browser.
- The server sends **no** conversion event for a visitor who declined, or when no tracking was captured (for example bookings made by the owner in the admin).
- UTM source, medium and campaign are stored with the booking even without cookie consent: they describe the link the visitor clicked, not the person, and the studio needs them to know which post worked. If you prefer, add "marketing attribution" to the privacy policy text.
- Add the analytics tools (Google Analytics, Meta) and the retention period to the **privacy policy** before launch (`/policies/privacy` is still a placeholder).

## What you (the studio) need to provide
1. **GA4**: create a GA4 property, copy the Measurement ID (`G-XXXXXXXXXX`) -> `NEXT_PUBLIC_GA_MEASUREMENT_ID`. In GA4 mark `booking_confirmed`, `enquiry_submitted`, `click_whatsapp` and `click_call` as key events (conversions).
2. **Meta Pixel**: in Meta Events Manager create a Pixel, copy the Pixel ID -> `NEXT_PUBLIC_META_PIXEL_ID` and `META_PIXEL_ID`.
3. **Conversions API**: Events Manager > Settings > Conversions API > generate an access token -> `META_CAPI_TOKEN`; set `ANALYTICS_CAPI_PROVIDER=meta`.
4. Verify with **Events Manager > Test events**: set `META_CAPI_TEST_EVENT_CODE` temporarily, make a test booking, and check that the browser and server events appear as one deduplicated event. Then clear the test code.
5. `NEXT_PUBLIC_*` ids are baked in at build time: rebuild the web app after setting them. The Content-Security-Policy adds the Google and Meta origins automatically when an id is set.

## How to test locally
```bash
# web build with fake, test-only ids (the e2e stubs the vendor scripts, nothing leaves the machine)
NEXT_PUBLIC_GA_MEASUREMENT_ID=G-E2ETEST01 NEXT_PUBLIC_META_PIXEL_ID=1234567890 NEXT_DIST_DIR=.next-e2e npm run build -w apps/web
npm run e2e -w apps/web          # includes e2e/consent.spec.ts
docker compose -f infra/docker-compose.yml exec api alembic upgrade head   # migration 0006 (tracking column)
```
With `ANALYTICS_CAPI_PROVIDER=console` the worker logs each would-be event as `[capi:console] Purchase id=booking_confirmed:DGS-... value=...`.

## Events at a glance
| Event | Fired when | Meta event |
|---|---|---|
| `view_package` | a package or class page opens | ViewContent |
| `click_call`, `click_whatsapp` | any `tel:` / `wa.me` link is clicked | Contact |
| `begin_booking` | a service or class is chosen in the booking wizard | InitiateCheckout |
| `select_date` | a date is picked | SelectDate (custom) |
| `add_payment_info` | the payment window is about to open | AddPaymentInfo |
| `booking_confirmed` | the booking page shows "confirmed" (once per booking) | Purchase (+ server `Purchase`, same id) |
| `class_enrol` | as above, for a class | ClassEnrol (custom) |
| `enquiry_submitted` | the enquiry form is sent | Lead (+ server `Lead`, same id) |
