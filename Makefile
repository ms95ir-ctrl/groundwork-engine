.PHONY: demo run test live-demo
demo:
	@sh ./demo.sh
run:
	@set -a; [ -f .env ] && . ./.env; set +a; uv run uvicorn api.app:app --port 8000
test:
	uv run pytest -q
# NOT approved to run yet. Needs OPENROUTER_API_KEY in the environment; spends real money (cap USD 5/night).
live-demo:
	@set -a; [ -f .env ] && . ./.env; set +a; GW_LIVE=1 uv run python scripts/demo.py
