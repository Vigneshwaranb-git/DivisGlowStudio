# Progress

## Phase 0-1: Setup and foundation (done)
Note: Phase 2 was started before media upload was finished; media was completed afterwards (below).
- Monorepo, Docker Compose, CI (GitHub Actions), brand tokens and fonts
- Full PostgreSQL schema + initial Alembic migration (verified up/down/up)
- FastAPI skeleton: `/health`, `/ready`, admin auth (Argon2, JWT httpOnly cookies, rate limit)
- Next.js shell: header, footer, mobile action bar, security headers, robots, sitemap
- Media upload (admin, any logged-in user):
  - `POST /api/v1/admin/media/presign` returns a presigned S3/R2 POST. The server picks the key
    (`uploads/<uuid>.<ext>`); S3 enforces content type and size (images 10 MB, video 200 MB).
  - `POST /api/v1/admin/media/complete` downloads the upload, validates it with Pillow (not the
    client's MIME type), strips EXIF/GPS, writes WebP variants (480/960/1600, never upscaled) with an
    optional watermark, saves the `media` row, and deletes the original. Non-images are rejected and deleted.
  - `GET /api/v1/admin/media` (list) and `DELETE /api/v1/admin/media/{id}` (removes the row and all variants).
  - Tests: 43 passing, covering image processing, presign limits and upload flow with an in-memory fake storage. DB tests use a separate `*_test` database.

## Phase 2: Marketing site (code complete; sample media pending)
Done:
- Public read API (spec 7.1): `/services`, `/classes` (upcoming batches + seats left), `/gallery`
  (filter, `before_only`), `/testimonials`, `/faqs`, `/settings/public` (whitelisted keys only), `/instagram`.
- Web pages read these endpoints with ISR (tagged fetches, 5 min safety net). A runtime API failure keeps the
  last good page; `next build` without an API still succeeds (empty fallback).
- On-demand revalidation (spec 5.1): `POST /api/revalidate` (secret + tag allowlist) and the backend
  `revalidate()` notifier. Admin mutations must call it (wired for Instagram; Phase 4 wires the rest).
- Share images (`next/og`) for home, bridal and class pages; image sitemap (real gallery images only).
- Instagram: handle `divis_glow_studio` is the default (footer, contact, mobile bar, JSON-LD `sameAs`;
  override via `business.social.instagram`). Worker (Celery + beat) syncs the latest 12 posts every 6 h, copies
  media to our storage, refreshes the long-lived token daily when <20 days from expiry (stored encrypted),
  `GET /api/v1/instagram`, admin hand-pick fallback (`/api/v1/admin/instagram`). Home shows 6 posts.
- Media model: `is_placeholder` + `blur_data_url`; launch check `python -m app.db.check_launch`.
- Placeholder tooling: `apps/web/scripts/fetch-placeholders.mjs` (official Pexels/Unsplash APIs, real credits)
  and `check-placeholders.mjs` (fails production builds / `launch-check` CI job while samples are referenced).
- Sample-image badge (hidden when `NEXT_PUBLIC_APP_ENV=production`), hero video with pause control,
  before/after slider, masonry gallery + lightbox, service/package cards, all using `next/image` (AVIF/WebP + blur).
- Tests: API 84 + web 36.

Blocked on you:
- **Stock photos/video are NOT downloaded yet.** Add `PEXELS_API_KEY` (and optionally `UNSPLASH_ACCESS_KEY`)
  to `.env`, then run `npm run placeholders:search -w apps/web`, review the contact sheets, write
  `apps/web/scripts/placeholder-picks.json`, then `npm run placeholders:fetch -w apps/web`.
  Until then those slots render neutral tiles. Later you will supply the studio's own files instead.

Not done in Phase 2: Google Map embed (needs address), Playwright/axe/Lighthouse (Phase 6), shadcn/ui and
TanStack Query (added when the booking UI needs them), Instagram media proxying for video posts (thumbnail only).

## Placeholders to replace before launch
Every item below must be replaced with the studio's real media. `npm run check:placeholders` lists the exact
`lib/slots.ts` lines; delete those fallbacks once real media is configured. Production builds FAIL while any remain.

| Slot (id) | Where it shows | Replace with |
|---|---|---|
| `hero-video` (+ poster) | Home hero | Studio hero video (portrait, <=15 s, <=3 MB) via site setting `hero.video_url` / `hero.poster_url` |
| `bridal-1` | Home bridal card, bridal pages (cover), gallery | Cover image on each bridal service |
| `bridal-2`, `bridal-3`, `reception-1` | Gallery | Real gallery items (admin gallery manager) |
| `party-1` | Home party card, services | Cover on party services |
| `saree-draping-1` | Home saree card, services | Cover on saree-draping services |
| `saree-draping-2` | Gallery | Real gallery items |
| `saree-pleats-1` | Classes (card + detail), home features | Cover on each class |
| `makeup-application-1` | Home features, gallery | Studio photo |
| `makeup-application-2` | Gallery | Real gallery items |
| `bridal-hair-1` | Home features, gallery | Studio photo |
| `makeup-studio-1` | About page | Studio photo / artist portrait |
| `before-1` / `after-1` | Home before/after slider | Real gallery item with a before photo (client consent) |
Also: DB media rows flagged `is_placeholder` (from `seed_placeholders`) must be deleted; check with
`python -m app.db.check_launch`.

## Brand assets (done)
- Originals live in `brand-source/` (never edited). `npm run brand -w apps/web` (`scripts/generate-brand-assets.mjs`)
  derives the web assets: `public/brand/logo-header.png` (plum + gold, transparent), `logo-light.png` (ivory + gold,
  footer/dark sections), `app/icon.png`, `app/apple-icon.png` (180), `app/favicon.ico`, `public/icon-192/512.png`,
  `app/manifest.ts` (theme #4A1C3B) and the API watermark `apps/api/app/assets/watermark.png`.
- The supplied PNGs are opaque squares, so the background is removed with colour-to-alpha and gold is pinned to
  the brand `#C9A35B`. Default photo watermark: bottom-right, ~15% of photo width, 70% opacity.
- **Please confirm with the designer:** `logo-main.png` reads "Divis" (no apostrophe) while `watermark.png` reads
  "Divi's"; and `logo-main-dark.png` looks corrupted (ghost "Divis" plus a stray white scribble, in a white frame),
  so the footer uses a reversed (ivory) version generated from `logo-main.png`. Re-export clean transparent
  PNG/SVG logos and the script will pick them up.

## Known gaps and deferred items
- **Double-booking constraint (spec section 6) is NOT in place yet. It is due in Phase 3.** The schema has
  only lookup indexes. Phase 3 adds the locked-transaction capacity checks (and class seat limits)
  plus a concurrency test. Do not accept real bookings before that ships.
- Videos are stored as uploaded. ffmpeg transcode, poster frame and blurhash come later (worker job).
- Image processing runs inside the request (`asyncio.to_thread`). Move to the Celery/RQ worker in Phase 5.
- Customer reference-photo upload (public presign, `POST /uploads/presign`) lands with the booking wizard.
- Storage needs real `S3_*` env vars (Cloudflare R2). Not exercised against a live bucket yet.
- Paused Phase 3 work (pricing, availability, booking, Razorpay) is on the pushed branch `phase3-wip` (untested).
  Its migration `0002_booking_support` must be renumbered to `0004` when merged (main now has 0002 Instagram, 0003 media flags).

## Next
Phase 3: availability, booking wizard, slot holds, Razorpay + webhooks.

## Open [TBD] items (block launch)
Package names/contents/prices, add-ons, advance %, class syllabus/fee/dates/venue, address, phone,
WhatsApp number (`NEXT_PUBLIC_WHATSAPP_NUMBER`, `NEXT_PUBLIC_PHONE_NUMBER`), hours, stats,
testimonials, FAQs, about story, cancellation/privacy/terms text, photos/videos, domain,
WhatsApp provider, Tamil at launch or later, GST details.
