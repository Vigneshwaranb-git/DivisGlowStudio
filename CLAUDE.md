# CLAUDE.md — Divi's Glow Studio website

The full product spec is in `docs/divis-glow-studio-website-spec.md`. Read the relevant section before starting any task, and follow it. If the spec and a request conflict, ask before deviating.

## Project
Production website for **Divi's Glow Studio**, a bridal makeup and saree pleating studio in Salem, Tamil Nadu. Customers book bridal packages, services and one-day classes online and pay an advance via Razorpay. The owner manages everything from an admin dashboard.

## Stack (do not change without asking)
- **Frontend:** `apps/web` — Next.js (App Router), TypeScript, Tailwind CSS, shadcn/ui, Framer Motion, React Hook Form + Zod, TanStack Query
- **Backend:** `apps/api` — Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0 async + asyncpg, Alembic
- **Database:** PostgreSQL 16
- **Queue/cache:** Redis (Celery or RQ workers)
- **Payments:** Razorpay · **Media:** S3-compatible storage (Cloudflare R2) · **Email:** Resend · **WhatsApp:** Meta Cloud API
- **Local dev:** Docker Compose (`infra/docker-compose.yml`) runs Postgres, Redis, API and worker

## Commands
```bash
# everything
docker compose -f infra/docker-compose.yml up -d

# frontend (npm workspaces, run from repo root)
npm run dev:web | npm run lint:web | npm run typecheck:web | npm run build:web

# backend (apps/api, pip + venv; also works inside the python:3.12 Docker image)
pip install -e ".[dev]"
uvicorn app.main:app --reload
pytest
ruff check . && mypy app
alembic revision --autogenerate -m "msg" && alembic upgrade head

# TODO (not set up yet): web tests (Vitest/Playwright), generated TS API types (packages/api-types)
```

## Brand (spec §2)
- Colours: plum `#4A1C3B` / `#2E1126`, gold `#C9A35B` / `#E6CF9F`, blush `#F3D9D6`, ivory `#FBF7F2`, ink `#2B2326` / `#7A6A70`. **The site now uses a dark theme (owner decision): use the semantic tokens `page`/`surface`/`section`/`heading`/`body`/`body-muted`/`line` in `app/globals.css`, not raw brand colours, for backgrounds and text.**
- Fonts: Cormorant Garamond (headings), Manrope (body), Noto Sans Tamil, via `next/font`
- Use only Tailwind theme tokens, never raw hex values in components. Gold is for decoration, not body text.

## Rules
- **Money** is stored as integer **paise**. Never use floats for money.
- **Time** is stored as `timestamptz` (UTC) and displayed in `Asia/Kolkata`.
- **Bookings:** prevent double booking and overselling class seats with row locks or constraints inside a transaction (spec §6). Slot holds expire after 10 minutes.
- **Payments:** the Razorpay webhook is the source of truth. Verify signatures, and make webhook handling idempotent. Never trust client-side payment success alone.
- **Never invent business content** (prices, address, phone, stats, testimonials). Use `[TBD]` placeholders or seed data clearly marked as fake.
- **Secrets** come only from env vars. Never commit `.env` files. Keep `.env.example` updated.
- **Validation** on both ends: Zod on the frontend, Pydantic on the backend.
- **Accessibility:** WCAG 2.2 AA, semantic HTML, labelled inputs, keyboard navigable, respects `prefers-reduced-motion`.
- **Performance:** use `next/image` and ISR for marketing pages, and lazy-load below the fold. The mobile Lighthouse target is ≥ 90.
- **SEO:** every page has metadata plus JSON-LD where the spec lists it (§10).
- **API:** prefix with `/api/v1`. Admin routes require JWT and a role check. Agent routes use scoped API keys (`/agent/v1`).
- **DB changes** always go through an Alembic migration. Never edit applied migrations.

## Workflow
1. Work in the phase order from spec §18. Finish one phase before starting the next.
2. For each task: plan briefly → implement → add or update tests → run lint, typecheck and tests → fix failures.
3. Keep changes small and focused, with one feature per commit and conventional commit messages (`feat:`, `fix:`, `chore:`).
4. After each phase, update `docs/PROGRESS.md` with what's done, what's next and any open `[TBD]` items.
5. If something is ambiguous or a business detail is missing, ask. Don't guess.
