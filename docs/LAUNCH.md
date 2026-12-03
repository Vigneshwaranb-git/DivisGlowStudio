# Launch runbook (Phase 6)

Spec sections 11-13, 17. Work top to bottom; do not take real bookings until every box in **A** and **B** is ticked.
Items marked (studio) need the studio owner; the rest are engineering.

## A. Content and accounts (studio) — blockers
- [ ] Real photos and videos uploaded in the admin (30-60 photos, 5-10 videos, 3+ before/after pairs), clients' consent
  on file; then delete every sample image (`python -m app.db.check_launch` must pass, and so must
  `npm run check:placeholders` with `NEXT_PUBLIC_APP_ENV=production`).
- [ ] Packages, add-ons, prices, advance %, class details and batches entered (all `[TBD]` gone).
- [ ] Business details in Settings: address, Google Maps link, phone, WhatsApp number, hours, email, service areas.
- [ ] Policies: every `[TBD: ...]` in `lib/policies.ts` filled (production build fails until then) and the text reviewed by a lawyer; GST details if applicable.
- [ ] Area pages for the towns you serve, with unique copy (`docs/LOCATIONS.md`); demo pages removed.
- [ ] Real testimonials (with permission), FAQs (10-15), About story, verifiable stats only.
- [ ] Domain bought; DNS on Cloudflare.
- [ ] Razorpay: KYC done, live keys issued. Test-mode smoke test passed first (`docs/RAZORPAY_TESTING.md`).
- [ ] GA4 property, Meta Pixel + Conversions API token set (`docs/ANALYTICS.md`); privacy policy names the analytics tools.
- [ ] WhatsApp provider + Resend account + the 12 templates approved (`docs/NOTIFICATIONS.md`).

## B. Production setup (engineering)
Recommended hosts (spec 13): Vercel (web), Railway/Render/Fly (API + worker + beat), Neon (Postgres), Upstash (Redis),
Cloudflare R2 (media), Resend (email), Sentry + uptime monitor. Use Mumbai/Singapore regions.

- [ ] **Secrets in the host's secret manager, never in git.** Set from `.env.example`: `ENVIRONMENT=production`,
  `JWT_SECRET` (long random), `DATABASE_URL`, `REDIS_URL`, `CORS_ORIGINS=https://<domain>`, `SITE_URL`,
  `RAZORPAY_KEY_ID/SECRET/WEBHOOK_SECRET` (live), `S3_*` (R2), `RESEND_API_KEY`, `WHATSAPP_*`,
  `NOTIFY_EMAIL_PROVIDER=resend`, `NOTIFY_WHATSAPP_PROVIDER=meta`, `OWNER_EMAIL`, `OWNER_WHATSAPP`,
  `FRONTEND_REVALIDATE_URL=https://<domain>/api/revalidate`, `REVALIDATE_SECRET`, Turnstile keys,
  `INSTAGRAM_*`. The API refuses to start in production with the default JWT secret or with test Razorpay keys.
- [ ] Web build env: `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_SITE_URL`, `NEXT_PUBLIC_APP_ENV=production`,
  `NEXT_PUBLIC_RAZORPAY_KEY_ID`, `NEXT_PUBLIC_TURNSTILE_SITE_KEY`, `MEDIA_CDN_URL`, `API_INTERNAL_URL`.
  The production build fails while any sample media remains (this is intended).
- [ ] Run migrations as a release step: `alembic upgrade head`. Create the owner: `python -m app.db.seed`
  (set `SEED_OWNER_EMAIL` / `SEED_OWNER_PASSWORD`, then rotate the password in the admin).
  **Never run `seed_demo` / `seed_placeholders` in production** (they refuse to, but check the release logs).
- [ ] Run the worker AND beat as separate processes in production (`celery -A app.workers.celery_app worker` and
  `... beat`); the dev compose file embeds beat with `-B`. Beat drives notification dispatch (every minute), the daily
  reminders (08:00), Instagram sync and token refresh.
- [ ] Register the Razorpay webhook `https://<api>/api/v1/webhooks/razorpay`
  (events `payment.captured`, `payment.failed`, `refund.processed`, `refund.failed`) with the live secret.
- [ ] **Owner two-step sign-in turned on** (Admin > Security) and the recovery codes stored safely (not on the same phone). Staff too, ideally.
- [ ] HTTPS + HSTS everywhere. Security headers and a CSP are set by Next.js (`next.config.ts`) and FastAPI; if you add
  analytics or another third-party script, add its origin to the CSP first.
- [ ] Backups: daily Postgres backups, **a restore test before launch and weekly after**, R2 object versioning on.
- [ ] Sentry (web + API) and an uptime monitor on `https://<domain>/` and the API (`/health` is liveness, `/ready` also checks the database).

## C. Acceptance checks (spec 17)
Run these against **staging** (Razorpay test mode), then repeat the money ones on production with a small real payment.
- [ ] `npm run e2e -w apps/web` green (smoke, reveal, axe accessibility, booking flow) on mobile and desktop.
- [ ] `npm run e2e:api-down -w apps/web` green (site renders if the API is down).
- [ ] Lighthouse mobile >= 90 on Performance, Accessibility, Best Practices, SEO (`npm run lighthouse -w apps/web`).
- [ ] Zero broken links (`npm run check:links -w apps/web` against the live URL).
- [ ] Payments: success, failure, timeout (hold released after 10 minutes), duplicate webhook, refund.
- [ ] Admin creates a class batch and it shows on the site within 60 s (revalidate webhook).
- [ ] Manual: screen-reader pass on the booking flow; iPhone Safari, mid-range Android Chrome, desktop.
- [ ] A test booking produces the right messages (booking received, payment confirmed with .ics, owner alerts) via the
  real providers, and the daily owner summary arrives.
- [ ] `docs/PROGRESS.md` LAUNCH BLOCKERS is empty.

## D. Go-live (studio + engineering)
- [ ] **Google Business Profile**: claim and verify; Name/Address/Phone identical to the site footer and JSON-LD;
  add the booking URL; post weekly; ask every client for a review (the thank-you message links to the review page).
- [ ] **Search Console**: verify the domain, submit `https://<domain>/sitemap.xml`.
- [ ] Check JSON-LD in the Rich Results Test (LocalBusiness, FAQPage, Course/Event, Breadcrumb); reviews only if real.
- [ ] Share the live link on Instagram; set the bio link to `/book`.
- [ ] After 24 h: check Sentry, failed notifications in Admin > Notifications, and the first real bookings end to end.

## Known gaps (decide before or after launch)
- Analytics is built (Phase 7) but needs your GA4 / Meta ids and the privacy-policy wording: see `docs/ANALYTICS.md`.
- Tamil language, location landing pages, blog (spec "Phase 2 post-launch").
- Optional 2FA (TOTP) for the owner login; Turnstile is wired but needs real keys.
