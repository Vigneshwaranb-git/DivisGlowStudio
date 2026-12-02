# Divi's Glow Studio

Bridal makeup, saree draping and classes website for Divi's Glow Studio, Salem.
Full spec: [docs/divis-glow-studio-website-spec.md](docs/divis-glow-studio-website-spec.md).

## Layout
- `apps/web` — Next.js 15 + Tailwind v4 (brand tokens in `app/globals.css`)
- `apps/api` — FastAPI + SQLAlchemy 2 (async) + Alembic + PostgreSQL
- `infra` — Docker Compose (Postgres, Redis, API)

## Local development
```bash
cp .env.example .env
docker compose -f infra/docker-compose.yml up -d db redis

# API (Python 3.12) — run inside Docker if your machine blocks compiled wheels
cd apps/api && pip install -e ".[dev]"
alembic upgrade head
SEED_OWNER_EMAIL=you@example.com SEED_OWNER_PASSWORD='at-least-12-chars' python -m app.db.seed
uvicorn app.main:app --reload        # http://localhost:8000/docs

# Web
npm install && npm run dev:web       # http://localhost:3000
```

## Quality gates
API: `ruff check . && mypy app && pytest`  ·  Web: `npm run lint:web && npm run typecheck:web && npm run build:web`

## Status
Phase 0–1 done: monorepo, CI, brand tokens, full DB schema + initial migration, API skeleton
(health, admin auth), web shell (header, footer, mobile action bar, SEO files).
Next: Phase 2 marketing pages. Business details marked `[TBD]` in the spec must be confirmed before launch.

## Run the whole site locally in Docker

```bash
docker compose -f infra/docker-compose.yml up -d --build   # db, redis, api, worker and web
npm run seed:demo                                          # fake [DEMO] content (safe to repeat)
```

Site: http://localhost:3000 · API docs: http://localhost:8000/docs · Admin: http://localhost:3000/admin
(create the owner once with `python -m app.db.seed`, see below; `.env` is optional for local use).
After changing web code, rebuild with `docker compose -f infra/docker-compose.yml up -d --build web`.
Stop with `docker compose -f infra/docker-compose.yml down` (add `-v` to also delete the database).
