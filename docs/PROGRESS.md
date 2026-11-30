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

## Phase 2: Marketing site (done, except items needing real content)
Done: home, bridal list + detail, services, classes list + detail, gallery, reviews, about,
contact, FAQ, policy pages, booking placeholder, JSON-LD (BeautySalon, Service, Course,
FAQPage, BreadcrumbList), per-page metadata. Content comes from `apps/web/lib/content.ts`;
sections hide when data is empty.

Not yet done in Phase 2:
- Hero video, before/after slider, masonry gallery + lightbox (need real media)
- Instagram feed, Google Map embed (need real handle/address)
- shadcn/ui, TanStack Query (add when API-driven UI arrives); ISR via API (Phase 3/4)
- Playwright/axe/Lighthouse checks (set up with Phase 6 QA)

Also done: `POST /api/v1/enquiries` (validation, honeypot, Turnstile, rate limit, tests) and the
contact form (React Hook Form + Zod).

## Known gaps and deferred items
- **Double-booking constraint (spec section 6) is NOT in place yet. It is due in Phase 3.** The schema has
  only lookup indexes. Phase 3 adds the locked-transaction capacity checks (and class seat limits)
  plus a concurrency test. Do not accept real bookings before that ships.
- Videos are stored as uploaded. ffmpeg transcode, poster frame and blurhash come later (worker job).
- Image processing runs inside the request (`asyncio.to_thread`). Move to the Celery/RQ worker in Phase 5.
- Customer reference-photo upload (public presign, `POST /uploads/presign`) lands with the booking wizard.
- Storage needs real `S3_*` env vars (Cloudflare R2). Not exercised against a live bucket yet.
- Paused Phase 3 work (pricing, availability, booking, Razorpay) is saved in `git stash` ("phase3-wip"), uncommitted.

## Next
Phase 3: availability, booking wizard, slot holds, Razorpay + webhooks.

## Open [TBD] items (block launch)
Package names/contents/prices, add-ons, advance %, class syllabus/fee/dates/venue, address, phone,
WhatsApp number (`NEXT_PUBLIC_WHATSAPP_NUMBER`, `NEXT_PUBLIC_PHONE_NUMBER`), hours, stats,
testimonials, FAQs, about story, cancellation/privacy/terms text, logo, photos/videos, domain,
WhatsApp provider, Tamil at launch or later, GST details.
