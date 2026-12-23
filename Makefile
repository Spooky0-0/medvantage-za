.PHONY: api-dev web-dev test seed

api-dev:
	cd apps/api && uv run uvicorn app.main:app --reload --port 8000

web-dev:
	cd apps/web && pnpm dev

test:
	cd apps/api && uv run pytest -v
