# Divi's Glow Studio — Production Website Specification

**Version:** 1.0 · **Date:** 30 Nov 2026 · **Owner:** Vignesh (developer) for Divi's Glow Studio, Salem
**Stack:** Next.js (App Router) + Tailwind CSS · Python (FastAPI) backend · PostgreSQL

> Items marked `[TBD]` are business details to confirm with the studio owner before launch (prices, address, phone, policies). Do not ship placeholder values.

---

## 1. Product Overview

### 1.1 Business
Divi's Glow Studio is a makeup artistry studio in **Salem, Tamil Nadu** offering:
- **Bridal makeup packages** (bride, engagement, reception, haldi/mehendi, pre-wedding shoots)
- **Party / occasion makeup** (bridesmaids, family of bride, functions)
- **Saree draping & pleating services** (on-site, for events)
- **Classes** — one-day saree pleating / draping classes, and (later) makeup & hairstyling courses

### 1.2 Goals
1. Turn Instagram/WhatsApp visitors into **confirmed, paid bookings** without back-and-forth.
2. Look **world-class and premium** — better than typical local studio sites.
3. Let the owner **manage packages, class dates, gallery and bookings herself** (no developer needed).
4. Rank on Google for local searches: *"bridal makeup artist in Salem"*, *"saree draping class Salem"*, *"makeup artist near me"*.
5. Provide clean APIs so a **voice agent** and **video-ad agent** can plug in later.

### 1.3 What we do better than the reference site (rekhamakeupartistry.com)
| Reference site gap | Our solution |
|---|---|
| No booking form or "Book Now" | Online booking + slot availability + advance payment |
| No prices | Transparent "starting from" pricing per package |
| No testimonials | Reviews section + Google reviews link + video testimonials |
| Thin course details | Full class pages: date, duration, syllabus, seats left, fee |
| Broken links, typos, empty sections | CI link checks, content review checklist, CMS-driven sections that hide when empty |
| Unsupported claims | Only verifiable stats; real portfolio with captions |
| Uncaptioned portfolio | Filterable gallery with captions and categories |

### 1.4 Target users
- **Brides & families** (primary) — mostly on mobile, coming from Instagram/WhatsApp, Tamil + English speakers.
- **Students** — women wanting to learn saree pleating/makeup for personal use or to start a business.
- **Admin** — the studio owner (non-technical), using a phone most of the time.

---

## 2. Brand Identity

Logo is not yet created. The brand below should guide the logo designer too.

### 2.1 Brand personality
Elegant · Warm · Confident · Modern Indian luxury. Think high-end bridal magazine, not a generic salon.

### 2.2 Colour palette
| Role | Name | Hex | Use |
|---|---|---|---|
| Primary | Deep Plum | `#4A1C3B` | Headers, primary buttons, footer background |
| Primary dark | Aubergine | `#2E1126` | Hover states, dark sections |
| Accent | Champagne Gold | `#C9A35B` | Highlights, icons, dividers, logo accent |
| Accent light | Soft Gold | `#E6CF9F` | Badges, subtle borders |
| Blush | Rose Blush | `#F3D9D6` | Section backgrounds, cards |
| Base | Ivory | `#FBF7F2` | Page background |
| Text | Charcoal | `#2B2326` | Body text |
| Muted text | Mauve Grey | `#7A6A70` | Secondary text |
| Success | Emerald | `#2F7D5B` | Booking confirmed, seats available |
| Error | Garnet | `#B3261E` | Errors, sold out |

**Rules:** Ivory backgrounds dominate (about 70%), plum for structure (about 20%), gold used sparingly (about 10%) so it feels premium. Every text and background pair must pass WCAG AA contrast. Check gold-on-ivory before using it for text; use gold for decoration, not body copy.

### 2.3 Typography
- **Headings:** *Cormorant Garamond* (600/700), an elegant editorial serif
- **Body & UI:** *Manrope* (400/500/600), a clean, readable sans
- **Tamil text:** *Noto Sans Tamil* / *Noto Serif Tamil* (matching weights)
- Load via `next/font` (self-hosted, no layout shift).
- Scale: `h1` 48–64px desktop / 36px mobile; body 16–18px; line-height 1.6.

### 2.4 Visual style
- Large, full-bleed photography of her real work; warm colour grading.
- Thin gold line dividers, generous white space, rounded-2xl cards with soft shadows.
- Subtle motion: fade/slide-in on scroll (Framer Motion), and respect `prefers-reduced-motion`.
- Icons: Lucide (thin stroke) in gold.

### 2.5 Logo brief (for designer)
- Wordmark "Divi's Glow Studio" in a serif, with a monogram **"DG"** for avatars/favicons.
- Optional motif: a subtle saree-pleat fold or glow/sparkle line in champagne gold.
- Deliverables: SVG (full colour, plum-on-ivory, ivory-on-plum, single colour), favicon set, Instagram avatar, watermark version for photos.

### 2.6 Tone of voice
Warm, reassuring, aspirational. Short sentences. Example: *"Your day. Your glow. We'll take care of the rest."*

---

## 3. Sitemap & Pages

```
/                         Home
/bridal                   Bridal packages (list)
/bridal/[slug]            Package detail + book
/services                 Party, bridesmaid, saree draping services
/classes                  All classes & upcoming batches
/classes/[slug]           Class detail + enrol
/gallery                  Portfolio (filterable)
/reviews                  Testimonials
/about                    About the artist & studio
/contact                  Contact, map, enquiry form
/book                     Booking wizard (service → date → details → pay)
/booking/[ref]            Booking status / confirmation
/faq                      FAQs
/policies/cancellation    Cancellation & refund policy
/policies/privacy         Privacy policy
/policies/terms           Terms of service
/admin/*                  Admin dashboard (protected)
```

Optional language toggle: **English / தமிழ்** (Phase 2, using `next-intl`).

---

## 4. Page Specifications

### 4.1 Home `/`
1. **Hero:** full-screen muted autoplay video (≤ 15s, portrait on mobile) of her bridal work, with a poster image fallback.
   - Headline: *"Bridal makeup & saree artistry in Salem"*
   - CTAs: **Book Bridal Trial** (primary), **Join a Class** (secondary)
2. **Trust bar:** verifiable stats only, e.g. brides served, students trained, years of experience `[TBD]`, Google rating.
3. **Signature services:** 4 cards (Bridal, Party, Saree Draping, Classes), each with image, one line and a "From ₹X" price `[TBD]`.
4. **Featured bridal packages:** 3 tiers side by side.
5. **Before / After slider:** interactive comparison of 2–3 looks.
6. **Upcoming classes:** next 3 batches with date, seats left and an **Enrol** button.
7. **Reviews carousel:** 5–8 testimonials plus a "See all reviews" link.
8. **Instagram feed:** latest 6 posts (via Instagram Graph API or a static admin-curated grid).
9. **How it works:** Choose → Book trial → Pay advance → Glow on your day.
10. **FAQ preview:** 4 questions.
11. **Final CTA band:** "Dates fill fast this wedding season" plus Book and WhatsApp buttons.
12. **Footer:** address, map link, phone, WhatsApp, Instagram/YouTube/Facebook, hours, policies.

**Global:** sticky header with Book button; floating WhatsApp button (pre-filled message per page); mobile bottom bar with Call · WhatsApp · Book.

### 4.2 Bridal packages `/bridal` and `/bridal/[slug]`
Each package has:
- Name (e.g. *Classic Bride*, *Signature Bride*, *Luxury / Destination Bride*) `[TBD names & contents]`
- Starting price, what's included (makeup type such as HD/airbrush, hairstyling, saree draping, jewellery setting, touch-up artist, trial session), duration, number of looks
- Add-ons with prices (extra family member, pre-wedding shoot look, travel outside Salem)
- Gallery of looks for that package
- Product brands used `[TBD]`
- FAQs specific to bridal
- **CTA:** Book trial / Check date availability

### 4.3 Classes `/classes` and `/classes/[slug]`
- Class types: **One-Day Saree Pleating Class** (launch), and later Self-Makeup, Hairstyling and Professional Makeup Course.
- Detail page: overview, who it's for, syllabus (timeline), duration, venue, batch size, fee, what to bring, certificate (yes/no), upcoming batches with **seats left** and **Enrol & Pay**.
- Waitlist when a batch is full.
- Online class option (Phase 2): video lessons behind login.

### 4.4 Gallery `/gallery`
- Filters: Bridal · Reception · Engagement · Party · Saree Draping · Students' work · Behind the scenes
- Masonry grid, lightbox, captions (look name, occasion, products), lazy loaded.
- Video support (MP4/HLS) for reels.
- Watermark applied on upload.
- Before/after pairs.

### 4.5 Booking wizard `/book`
Steps:
1. **Choose service** — bridal package / party / saree draping / class batch
2. **Pick date & time** — calendar shows available, limited and booked dates; bridal is by day, party and services by time slot
3. **Your details** — name, phone (with WhatsApp checkbox), email, event type, event date, venue/location, number of people, notes, reference photo upload (optional)
4. **Review & pay** — summary, advance amount (e.g. 25–30% `[TBD]`) or full class fee, coupon code, accept policies
5. **Confirmation** — booking reference, add-to-calendar (.ics), WhatsApp + email confirmation

Rules:
- Slots are held for **10 minutes** during payment; released on failure or timeout.
- Bridal bookings can be set to "request" mode (admin approves before payment) or "instant" mode, configurable per service.
- Travel outside Salem adds a travel fee by distance or zone `[TBD]`.

### 4.6 Other pages
- **About:** artist story, training/certifications (real only), studio photos, hygiene and product standards.
- **Reviews:** all testimonials, star ratings, filter by service, video testimonials, link to the Google review page.
- **Contact:** enquiry form (name, phone, service, date, message), embedded Google Map, hours, WhatsApp/call buttons.
- **FAQ:** grouped (Bridal, Classes, Payments, Travel). Uses `FAQPage` schema.
- **Policies:** cancellation/refund, privacy (DPDP Act 2023 compliant), terms.

### 4.7 Admin dashboard `/admin` (mobile-first)
- **Dashboard:** today's and upcoming bookings, revenue this month, new enquiries, seats filled per batch.
- **Bookings:** list, filters, status changes (pending → confirmed → completed / cancelled), record balance payments, notes, export CSV.
- **Calendar:** month view; block dates (holidays, personal); manage slots.
- **Services & packages:** CRUD, prices, add-ons, images, active toggle, display order.
- **Classes & batches:** CRUD classes; create batches with date, time, capacity and fee; view enrolled students; mark attendance; issue certificates (PDF).
- **Gallery:** upload images/videos (bulk), categorise, caption, reorder, feature on home.
- **Reviews:** add/approve/hide testimonials.
- **Enquiries:** inbox for contact form + convert to booking.
- **Coupons:** code, % or flat discount, validity, usage limit.
- **Site content:** hero text, stats, FAQ, announcement banner.
- **Settings:** business info, hours, advance %, travel fees, notification templates.
- **Users:** owner (admin) and staff (limited) roles.

---

## 5. Technical Architecture

```
            ┌───────────────────────────┐
 Browser ──▶│ Next.js (Vercel)          │  SSR/ISR pages, Tailwind UI
            │  - public site            │
            │  - admin dashboard        │
            └────────────┬──────────────┘
                         │ HTTPS (REST/JSON, JWT)
            ┌────────────▼──────────────┐
            │ FastAPI (Python 3.12)     │  business logic, auth, payments
            │  - Uvicorn/Gunicorn       │
            │  - Celery/RQ workers ─────┼──▶ Redis (queue, cache, slot holds)
            └───┬─────────┬─────────┬───┘
                │         │         │
        PostgreSQL 16   Object     External: Razorpay, WhatsApp Cloud API,
        (managed)       storage    email (Resend/SES), Google Maps,
                        (S3/R2)    Instagram Graph API
                        + CDN
```

### 5.1 Frontend — Next.js
- Next.js 15+ (App Router), TypeScript, Tailwind CSS v4, `shadcn/ui` (restyled to brand), Framer Motion, React Hook Form + Zod, TanStack Query for client data, `next/image` for optimisation.
- Rendering: marketing pages via **ISR** (revalidate on admin changes through an on-demand revalidation webhook from the backend); booking and admin pages are client-side and dynamic.
- Auth for admin: JWT from FastAPI stored in an **httpOnly secure cookie**; Next.js middleware protects `/admin/*`.

### 5.2 Backend — Python / FastAPI
- Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0 (async) + asyncpg, Alembic migrations.
- Auth: email + password (Argon2 hashing) with optional phone OTP for admin; JWT access (15 min) + refresh (7 days) tokens; role-based access (`owner`, `staff`).
- Background jobs: Celery or RQ with Redis — notifications, reminders, image processing, certificate PDFs.
- Image processing: Pillow (resize, WebP/AVIF, watermark). Video: ffmpeg (transcode, poster frame).
- PDF certificates: WeasyPrint.
- Rate limiting: `slowapi`. CORS restricted to the site domain.
- Observability: structured logging (structlog), Sentry, `/health` and `/ready` endpoints.

### 5.3 Database — PostgreSQL 16
Managed (e.g. Neon, Supabase Postgres, AWS RDS or Railway). Daily automated backups, point-in-time recovery, 7–30 day retention.

---

## 6. Database Schema (PostgreSQL)

All tables: `id UUID PK DEFAULT gen_random_uuid()`, `created_at timestamptz DEFAULT now()`, `updated_at timestamptz`. Money is stored in **paise as integer**. Times are stored as `timestamptz` and displayed in `Asia/Kolkata`.

```sql
-- Users (admin/staff)
users(id, name, email UNIQUE, phone, password_hash, role TEXT CHECK (role IN ('owner','staff')),
      is_active BOOL DEFAULT true, last_login_at)

-- Service catalogue
service_categories(id, name, slug UNIQUE, sort_order)
services(id, category_id FK, name, slug UNIQUE, short_desc, description_md,
         base_price_paise INT, price_label TEXT,            -- e.g. 'Starting from'
         duration_minutes INT, booking_mode TEXT CHECK (booking_mode IN ('instant','request')),
         booking_unit TEXT CHECK (booking_unit IN ('day','slot')),
         advance_percent INT, max_per_day INT DEFAULT 1,
         inclusions JSONB, is_featured BOOL, is_active BOOL, sort_order INT,
         seo_title, seo_description, cover_media_id FK)
service_addons(id, service_id FK, name, price_paise INT, is_active BOOL)

-- Classes
classes(id, name, slug UNIQUE, summary, description_md, syllabus JSONB,
        duration_text, what_to_bring JSONB, gives_certificate BOOL,
        fee_paise INT, is_active BOOL, cover_media_id FK, seo_title, seo_description)
class_batches(id, class_id FK, starts_at timestamptz, ends_at timestamptz,
              venue TEXT, capacity INT, fee_paise_override INT NULL,
              status TEXT CHECK (status IN ('scheduled','full','completed','cancelled')))

-- Customers
customers(id, name, phone UNIQUE, email, whatsapp_opt_in BOOL, city, notes)

-- Bookings (services and class enrolments)
bookings(id, ref_code TEXT UNIQUE,                -- e.g. DGS-24-00123
         customer_id FK, booking_type TEXT CHECK (booking_type IN ('service','class')),
         service_id FK NULL, class_batch_id FK NULL,
         event_date DATE, start_at timestamptz NULL, end_at timestamptz NULL,
         event_type TEXT, venue_address TEXT, people_count INT,
         notes TEXT, status TEXT CHECK (status IN
           ('held','pending_approval','awaiting_payment','confirmed','completed','cancelled','no_show')),
         subtotal_paise INT, discount_paise INT, travel_fee_paise INT,
         total_paise INT, advance_paise INT, paid_paise INT DEFAULT 0,
         coupon_id FK NULL, hold_expires_at timestamptz NULL, source TEXT)  -- web/whatsapp/voice/admin
booking_addons(booking_id FK, addon_id FK, price_paise INT, PRIMARY KEY(booking_id, addon_id))
booking_attachments(id, booking_id FK, media_id FK)

-- Availability
blocked_dates(id, date DATE, reason TEXT)
availability_rules(id, weekday SMALLINT, open_time TIME, close_time TIME, slot_minutes INT)

-- Payments
payments(id, booking_id FK, provider TEXT DEFAULT 'razorpay',
         provider_order_id TEXT UNIQUE, provider_payment_id TEXT UNIQUE NULL,
         amount_paise INT, status TEXT CHECK (status IN ('created','paid','failed','refunded','partial_refund')),
         method TEXT, raw JSONB, paid_at timestamptz)
refunds(id, payment_id FK, amount_paise INT, reason TEXT, provider_refund_id TEXT, status TEXT)

-- Coupons
coupons(id, code TEXT UNIQUE, kind TEXT CHECK (kind IN ('percent','flat')), value INT,
        valid_from timestamptz, valid_to timestamptz, max_uses INT, used_count INT DEFAULT 0,
        applies_to JSONB, is_active BOOL)

-- Media & gallery
media(id, kind TEXT CHECK (kind IN ('image','video')), storage_key TEXT, url TEXT,
      width INT, height INT, duration_s INT, alt_text TEXT, blurhash TEXT, variants JSONB)
gallery_items(id, media_id FK, category TEXT, caption TEXT, look_name TEXT,
              before_media_id FK NULL, is_featured BOOL, sort_order INT, is_published BOOL)

-- Social proof & content
testimonials(id, customer_name, service_id FK NULL, rating SMALLINT, body TEXT,
             media_id FK NULL, source TEXT, is_published BOOL, sort_order INT)
faqs(id, group_name, question, answer_md, sort_order, is_published BOOL)
site_settings(key TEXT PK, value JSONB)            -- business info, hours, stats, hero text
enquiries(id, name, phone, email, service_interest, event_date, message,
          status TEXT CHECK (status IN ('new','contacted','converted','closed')), booking_id FK NULL)

-- Ops
notifications(id, booking_id FK NULL, channel TEXT, template TEXT, to_address TEXT,
              status TEXT, provider_msg_id TEXT, error TEXT, sent_at timestamptz)
audit_log(id, user_id FK NULL, action TEXT, entity TEXT, entity_id UUID, diff JSONB)
certificates(id, booking_id FK, cert_no TEXT UNIQUE, pdf_media_id FK, issued_at)
```

**Key indexes and constraints**
- `bookings(event_date)`, `bookings(status)`, `bookings(customer_id)`, `class_batches(starts_at)`.
- Prevent double booking: a partial unique index or exclusion constraint on `(service_id, event_date)` for day-unit services where status is in `held`, `awaiting_payment` or `confirmed`, combined with `max_per_day` checks inside a `SERIALIZABLE` transaction or `SELECT … FOR UPDATE`.
- Class capacity: count active bookings per batch in a locked transaction before insert.

---

## 7. API Specification (FastAPI, `/api/v1`)

### 7.1 Public
| Method | Path | Purpose |
|---|---|---|
| GET | `/services` / `/services/{slug}` | Catalogue + add-ons |
| GET | `/classes` / `/classes/{slug}` | Classes + upcoming batches with seats left |
| GET | `/availability?service_id=&month=YYYY-MM` | Day/slot availability |
| POST | `/bookings` | Create booking → status `held` (10 min) and returns `ref_code` |
| POST | `/bookings/{ref}/payment-order` | Create Razorpay order for advance/full amount |
| POST | `/payments/razorpay/verify` | Verify checkout signature (client callback) |
| POST | `/webhooks/razorpay` | Source of truth for payment status (signature-verified, idempotent) |
| GET | `/bookings/{ref}?phone=` | Booking status (phone verification) |
| POST | `/coupons/validate` | Validate coupon for a cart |
| GET | `/gallery?category=&page=` | Gallery items |
| GET | `/testimonials`, `/faqs`, `/settings/public` | Content |
| POST | `/enquiries` | Contact form (captcha protected) |
| POST | `/uploads/presign` | Presigned URL for customer reference photos (size/type limited) |

### 7.2 Admin (JWT, role-checked)
`/admin/auth/login`, `/admin/auth/refresh`, `/admin/auth/logout` · CRUD for `/admin/services`, `/admin/addons`, `/admin/classes`, `/admin/batches`, `/admin/gallery`, `/admin/media`, `/admin/testimonials`, `/admin/faqs`, `/admin/coupons`, `/admin/blocked-dates`, `/admin/settings` · `/admin/bookings` (list/filter/update status/record offline payment/refund) · `/admin/enquiries` · `/admin/reports/summary?from=&to=` · `/admin/batches/{id}/attendance` · `/admin/bookings/{id}/certificate`.

### 7.3 Agent-ready endpoints (for the future voice and video agents)
Use service-to-service API keys with scoped permissions:
- `GET /agent/v1/catalogue` — compact JSON of services, prices and classes (for the agent knowledge base)
- `GET /agent/v1/availability` — same as public
- `POST /agent/v1/bookings` — create booking with `source='voice'`; sends a payment link via WhatsApp/SMS
- `GET /agent/v1/promotions` — current offers and upcoming batches (input for the video ad agent)
- `POST /agent/v1/media` — upload generated ad videos/images to the media library (status `draft` until the owner approves)

Auto-generate the OpenAPI docs (`/docs`) and generate a typed TS client for Next.js using `openapi-typescript`.

---

## 8. Payments (Razorpay)
- Flow: backend creates an Order → frontend opens Razorpay Checkout (UPI, cards, netbanking, wallets) → client posts signature to `/verify` → **webhook** `payment.captured` confirms and sets the booking to `confirmed`.
- Webhooks are idempotent (dedupe on `provider_payment_id`) and verified with the webhook secret.
- Advance payment for bridal (configurable %), full payment for classes.
- Balance payment: admin can send a **Razorpay Payment Link** for the balance or record cash/UPI paid in person.
- Refunds via the Razorpay Refund API following the cancellation policy `[TBD: e.g. advance non-refundable within X days]`.
- GST invoice PDF if the business is GST-registered `[TBD]`.

---

## 9. Notifications
| Event | Customer | Owner |
|---|---|---|
| Booking held / request received | WhatsApp + email | WhatsApp |
| Payment confirmed | WhatsApp + email (receipt, .ics) | WhatsApp |
| Reminder | 7 days, 2 days and 1 day before (bridal); 1 day before (class) | Daily summary at 8 AM |
| Cancelled / refunded | WhatsApp + email | — |
| Post-event | Thank-you + Google review link (1 day after) | — |
| New enquiry | Auto-acknowledgement | WhatsApp |

- **WhatsApp:** Meta WhatsApp Cloud API with pre-approved templates (or a BSP such as Interakt/Gupshup/AiSensy). Fallback: SMS via MSG91 (DLT-registered templates required in India).
- **Email:** Resend or Amazon SES, with branded HTML templates (MJML).
- All sends are logged in the `notifications` table, retried with backoff.

---

## 10. SEO & Local Discovery
- Per-page `metadata` (title ≤ 60 chars, description ≤ 155), canonical URLs, Open Graph + Twitter images (brand-templated, auto-generated with `next/og`).
- **Structured data (JSON-LD):** `BeautySalon` / `LocalBusiness` (name, address, geo, hours, phone, priceRange, sameAs social links), `Service`, `Course` + `CourseInstance` for classes, `Event` for batches, `FAQPage`, `Review`/`AggregateRating` (only real reviews), `BreadcrumbList`.
- `sitemap.xml` and `robots.txt` generated dynamically; image sitemap for the gallery.
- Target keywords: *bridal makeup artist Salem, best makeup artist in Salem, HD/airbrush bridal makeup Salem, saree draping Salem, saree pleating class Salem, makeup classes Salem*, plus nearby towns (Attur, Omalur, Mettur, Namakkal, Rasipuram, Erode) `[confirm service areas]`.
- Location landing pages (Phase 2): `/bridal-makeup-salem`, `/bridal-makeup-namakkal`, … with unique content (not duplicates).
- **Google Business Profile:** claim/verify, matching NAP (Name, Address, Phone) everywhere, link the booking URL, post weekly, ask every client for a review.
- Image alt text describing the look; descriptive file names.
- Blog/tips (Phase 2): "How to choose your bridal makeup", "Saree draping styles for Tamil weddings".

---

## 11. Performance, Accessibility & Quality Targets
- **Core Web Vitals (mobile, 4G):** LCP < 2.5s, INP < 200ms, CLS < 0.1. Lighthouse ≥ 90 on Performance, Accessibility, Best Practices and SEO.
- Images: AVIF/WebP, responsive `sizes`, blur placeholders, lazy loading below the fold. Hero video ≤ 2–3 MB, H.264 MP4 + poster, `preload="metadata"`.
- Fonts self-hosted via `next/font`, with `display: swap`.
- **Accessibility:** WCAG 2.2 AA, semantic HTML, keyboard navigation, focus rings, labelled form fields, captions on testimonial videos, reduced-motion support, minimum 44px touch targets.
- Browser support: last 2 versions of Chrome, Safari (iOS 15+), Edge, Firefox, Samsung Internet.

---

## 12. Security & Compliance
- HTTPS everywhere, HSTS, secure headers (CSP, X-Frame-Options, Referrer-Policy) via Next.js middleware and FastAPI.
- Argon2 password hashing, login rate limiting, account lockout, optional 2FA (TOTP) for the owner.
- Input validation (Pydantic/Zod) on both ends; parameterised queries only (SQLAlchemy).
- Upload safety: presigned uploads, MIME/size checks (images ≤ 10 MB, videos ≤ 200 MB for admin), strip EXIF GPS data from customer photos.
- Captcha (Cloudflare Turnstile) on enquiry and booking forms.
- Secrets live in the platform secret manager, never in the repo.
- **Privacy (India DPDP Act 2023):** collect only needed data, consent checkbox for WhatsApp marketing, privacy policy, data deletion on request, and do not store card data (Razorpay handles it, PCI-DSS).
- Audit log for all admin changes.
- Backups: daily DB backups plus weekly restore test; object storage versioning.

---

## 13. Hosting & DevOps
| Component | Recommended | Alternatives |
|---|---|---|
| Frontend | Vercel | Netlify, Cloudflare Pages |
| Backend API + workers | Railway / Render / Fly.io (Docker) | AWS ECS/Lightsail, DigitalOcean App Platform |
| PostgreSQL | Neon or Railway Postgres | Supabase, AWS RDS |
| Redis | Upstash | Railway Redis |
| Media storage + CDN | Cloudflare R2 + CDN | AWS S3 + CloudFront, Cloudinary |
| Email | Resend | Amazon SES |
| Errors / uptime | Sentry + Better Stack/UptimeRobot | — |
| DNS / domain | Cloudflare | — |

Choose regions close to India (e.g. Mumbai/Singapore) for low latency.

**Domain:** e.g. `divisglowstudio.com` / `.in` `[check availability]`. Business email: `hello@…`.

**Environments:** `local` (Docker Compose: Postgres, Redis, API, worker) → `staging` (Razorpay test mode) → `production`.

**CI/CD (GitHub Actions):**
- Frontend: lint (ESLint), type-check, unit tests (Vitest), Playwright E2E, Lighthouse CI budget, broken-link check → Vercel deploy.
- Backend: ruff + mypy, pytest (with a Postgres service container), Alembic migration check, Docker build → deploy; migrations run as a release step.

---

## 14. Repository Structure (monorepo)

```
divis-glow-studio/
├── apps/
│   ├── web/                     # Next.js + Tailwind
│   │   ├── app/
│   │   │   ├── (site)/          # public pages
│   │   │   ├── book/            # booking wizard
│   │   │   ├── admin/           # dashboard
│   │   │   └── api/revalidate/  # ISR webhook
│   │   ├── components/ (ui/, sections/, booking/, admin/)
│   │   ├── lib/ (api-client.ts, seo.ts, analytics.ts)
│   │   ├── styles/ tailwind config (brand tokens)
│   │   └── tests/ (unit, e2e)
│   └── api/                     # FastAPI
│       ├── app/
│       │   ├── main.py
│       │   ├── core/ (config.py, security.py, logging.py)
│       │   ├── db/ (session.py, models/, migrations/)
│       │   ├── schemas/         # Pydantic
│       │   ├── routers/ (public/, admin/, agent/, webhooks/)
│       │   ├── services/ (booking.py, availability.py, payments.py, notify.py, media.py)
│       │   └── workers/ (tasks.py)
│       ├── tests/
│       ├── Dockerfile
│       └── pyproject.toml
├── packages/api-types/          # generated TS types from OpenAPI
├── infra/ (docker-compose.yml, github workflows)
└── docs/ (this spec, runbooks)
```

### 14.1 Tailwind brand tokens
```js
// tailwind theme extension (v3 style; in v4 put these in @theme in CSS)
colors: {
  plum:   { DEFAULT: '#4A1C3B', dark: '#2E1126' },
  gold:   { DEFAULT: '#C9A35B', light: '#E6CF9F' },
  blush:  '#F3D9D6',
  ivory:  '#FBF7F2',
  ink:    { DEFAULT: '#2B2326', muted: '#7A6A70' },
  success:'#2F7D5B',
  danger: '#B3261E',
},
fontFamily: {
  serif: ['var(--font-cormorant)', 'serif'],
  sans:  ['var(--font-manrope)', 'sans-serif'],
  tamil: ['var(--font-noto-tamil)', 'sans-serif'],
},
borderRadius: { '2xl': '1rem', '3xl': '1.5rem' },
```

### 14.2 Environment variables
```
# web
NEXT_PUBLIC_API_URL=
NEXT_PUBLIC_SITE_URL=
NEXT_PUBLIC_RAZORPAY_KEY_ID=
NEXT_PUBLIC_GA_MEASUREMENT_ID=
NEXT_PUBLIC_TURNSTILE_SITE_KEY=
REVALIDATE_SECRET=

# api
DATABASE_URL=postgresql+asyncpg://...
REDIS_URL=
JWT_SECRET=
RAZORPAY_KEY_ID=
RAZORPAY_KEY_SECRET=
RAZORPAY_WEBHOOK_SECRET=
WHATSAPP_TOKEN=
WHATSAPP_PHONE_NUMBER_ID=
RESEND_API_KEY=
S3_ENDPOINT= / S3_BUCKET= / S3_ACCESS_KEY= / S3_SECRET_KEY=
MEDIA_CDN_URL=
TURNSTILE_SECRET=
SENTRY_DSN=
FRONTEND_REVALIDATE_URL= / REVALIDATE_SECRET=
AGENT_API_KEYS=
TZ=Asia/Kolkata
```

---

## 15. Analytics & Marketing
- **GA4** + **Meta Pixel** with Conversions API (server-side via FastAPI) for Instagram/Facebook ad tracking. Load only after cookie consent.
- Key events: `view_package`, `click_whatsapp`, `click_call`, `begin_booking`, `select_date`, `add_payment_info`, `booking_confirmed` (with value), `class_enrol`, `enquiry_submitted`.
- **UTM tracking** stored on the booking (`source`) to see which Instagram post or ad brought the client.
- Microsoft Clarity (heatmaps) optional.
- Admin report: bookings and revenue by source, conversion funnel.

---

## 16. Content Checklist (collect from the owner)
- [x] Logo (received; see docs/PROGRESS.md for follow-ups)
- [ ] 30–60 best photos (high-res, originals) + 5–10 short videos; with clients' consent to publish
- [ ] Before/after pairs (3+)
- [ ] Package names, inclusions, prices, add-ons, advance %
- [ ] Class details: syllabus, duration, fee, batch size, venue, upcoming dates
- [ ] About-the-artist story, photo, training/certifications
- [ ] Real testimonials (text/video) with permission
- [ ] Studio address, Google Maps link, phone, WhatsApp number, hours, email
- [ ] Service area & travel fees
- [ ] Cancellation/refund policy; GST details (if any)
- [ ] Instagram/YouTube/Facebook handles
- [ ] Verifiable stats (brides served, students trained, years)
- [ ] FAQs (10–15)

---

## 17. Testing & Acceptance Criteria
- **Unit:** pricing (add-ons, coupons, travel fee, advance), availability calculation, capacity limits.
- **Concurrency test:** two customers booking the last slot or seat at the same time → exactly one succeeds.
- **Payments:** test mode success, failure, timeout (hold released), duplicate webhook (idempotent), refund.
- **E2E (Playwright):** book bridal trial end-to-end on mobile viewport; enrol in a class; admin creates a batch, and it shows on the site within 60s (ISR revalidate).
- **Accessibility:** axe checks in CI; manual screen-reader pass on booking.
- **Cross-device:** iPhone Safari, mid-range Android Chrome, desktop.
- **Launch acceptance:** Lighthouse ≥ 90 (mobile), zero broken links, all `[TBD]` resolved, policies published, backups verified, Razorpay live keys + webhook verified, WhatsApp templates approved, Google Business Profile linked, Search Console + sitemap submitted.

---

## 18. Delivery Plan
| Phase | Scope | Est. |
|---|---|---|
| 0. Setup | Repo, Docker Compose, CI, brand tokens, logo brief | 3–4 days |
| 1. Foundation | DB schema + migrations, FastAPI skeleton, auth, media upload, Next.js layout/header/footer | 1 week |
| 2. Marketing site | Home, Bridal, Services, Classes, Gallery, Reviews, About, Contact, FAQ, SEO + JSON-LD | 1.5 weeks |
| 3. Booking & payments | Availability, booking wizard, slot holds, Razorpay, webhooks, confirmations | 1.5 weeks |
| 4. Admin dashboard | Bookings, calendar, CRUD for content, gallery manager, reports | 1.5 weeks |
| 5. Notifications | WhatsApp/email templates, reminders, review requests | 4–5 days |
| 6. QA & launch | Testing, performance tuning, content load, go-live, Google Business Profile | 1 week |
| **MVP total** | | **~7–8 weeks (one developer)** |

**Phase 2 (post-launch):** Tamil language, online class videos + student login, location landing pages, blog, Instagram feed automation, **voice agent** (booking via `/agent/v1`), **video-ad agent** (auto-generate reels from `/agent/v1/promotions`), loyalty/referral codes, gift vouchers.

---

## 19. Open Decisions
1. Bridal booking: instant pay vs. request-and-approve (recommend **request** for bridal, **instant** for classes).
2. Advance % and refund rules.
3. Domain name.
4. WhatsApp provider: direct Meta Cloud API vs. a BSP (BSP is easier for template approval).
5. Whether to launch with Tamil, or add it in Phase 2.
