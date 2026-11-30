# Progress

## Phase 0-1: Setup and foundation (done)
- Monorepo, Docker Compose, CI (GitHub Actions), brand tokens and fonts
- Full PostgreSQL schema + initial Alembic migration (verified up/down/up)
- FastAPI skeleton: `/health`, `/ready`, admin auth (Argon2, JWT httpOnly cookies, rate limit)
- Next.js shell: header, footer, mobile action bar, security headers, robots, sitemap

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

## Next
Phase 3: availability, booking wizard, slot holds, Razorpay + webhooks.

## Open [TBD] items (block launch)
Package names/contents/prices, add-ons, advance %, class syllabus/fee/dates/venue, address, phone,
WhatsApp number (`NEXT_PUBLIC_WHATSAPP_NUMBER`, `NEXT_PUBLIC_PHONE_NUMBER`), hours, stats,
testimonials, FAQs, about story, cancellation/privacy/terms text, logo, photos/videos, domain,
WhatsApp provider, Tamil at launch or later, GST details.
