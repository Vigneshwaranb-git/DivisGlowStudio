# Visual QA (Playwright)

Smoke tests load the public pages (home, bridal, classes, gallery, contact, booking) and the admin pages (login,
bookings, calendar, gallery) at **390px (mobile)** and **1280px (desktop)**. They check: no 4xx/5xx, no JS errors, no
horizontal scrolling, no broken images. Screenshots are saved to `docs/screenshots/` (overwritten on every run).

## Run it

1. Start the database, Redis and the API with **demo data** (fake `[DEMO]` content, never for production):
   ```bash
   docker compose -f infra/docker-compose.yml up -d
   npm run seed:demo            # or: make seed-demo   (safe to repeat; it never duplicates rows)
   ```
   The admin login the tests use needs an owner account. Create it once (dev only):
   ```bash
   SEED_OWNER_EMAIL=owner@example.com SEED_OWNER_PASSWORD=dev-owner-password-123 \
     docker compose -f infra/docker-compose.yml run --rm api python -m app.db.seed
   ```
   Override with `E2E_ADMIN_EMAIL` / `E2E_ADMIN_PASSWORD`. If the API runs elsewhere, set `E2E_API_URL`
   (default `http://localhost:8000/api/v1`) and make sure it allows CORS from `http://localhost:3200`.
2. **Build after seeding.** Marketing pages are prerendered (ISR), so a build made against an empty database bakes in
   an empty home page (no packages, classes, reviews or Instagram):
   ```bash
   NEXT_PUBLIC_GA_MEASUREMENT_ID=G-E2ETEST01 NEXT_PUBLIC_META_PIXEL_ID=1234567890 NEXT_DIST_DIR=.next-e2e npm run build -w apps/web
   ```
3. Run the tests:
   ```bash
   npm run e2e -w apps/web
   ```
   They use their own port (3200) and build folder (`.next-e2e`), so a running dev server on 3000 is not touched.

## API-down check

`npm run e2e:api-down -w apps/web` starts a dev server pointed at an unreachable API and checks that every public page
still renders (no 500) and the home page keeps its hero and calls to action.

## Notes
- The two ids above are fake and test-only: they switch the cookie banner and analytics loader on so `e2e/consent.spec.ts` can
  test them. Vendor scripts are stubbed in the test, so nothing leaves the machine. Public-page tests run as a visitor who already
  declined cookies (`e2e/.auth/consent-declined.json`, created by global-setup), so the banner never covers buttons.

- Do not run `alembic downgrade` against the dev database: it deletes the demo data. Re-run `npm run seed:demo`
  (and the owner command above) if that happens.
- The screenshots scroll the page first and force lazy images to load, so reveal-on-scroll sections and the
  before/after slider are visible in the full-page capture.
- Failures leave traces in `apps/web/test-results/` (git-ignored).
