# Convenience targets (run from the repo root)
COMPOSE = docker compose -f infra/docker-compose.yml

.PHONY: seed-demo
# Idempotent: safe to run any number of times. Fake [DEMO] data only; refuses to run in production.
seed-demo:
	$(COMPOSE) run --rm api sh -c "python -m app.db.seed_placeholders && python -m app.db.seed_demo"
