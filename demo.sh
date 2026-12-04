#!/bin/sh
# `make demo` without make. No key, no network, nothing public (binds 127.0.0.1 only).
#   1. runs scripts/demo.py once (dummy tool end to end, prints a summary)
#   2. builds ui/dist with npm if it is missing and npm is available (scripts/build_ui.sh; failure = API only)
#   3. serves the app on http://127.0.0.1:${PORT:-8000}  (Studio's ui/dist too, if it has been built)
# Mock is forced: OPENROUTER_API_KEY and GW_LIVE are removed from the environment, .env is never read.
# GW_MOCK=1 / GW_MOCK_STEP_MS=0 are set for the code that reads them; today the engine stays in mock
# because GW_LIVE is unset (models/llm.py). `make run` is the live/.env path.
cd "$(dirname "$0")" || exit 1
PORT="${PORT:-8000}"
if [ -z "${GROUNDWORK_DATA:-}" ]; then
  GROUNDWORK_DATA=$(mktemp -d "${TMPDIR:-/tmp}/gw-demo.XXXXXX")
  export GROUNDWORK_DATA
fi
echo "GROUNDWORK_DATA=$GROUNDWORK_DATA"
MOCK="env -u OPENROUTER_API_KEY -u GW_LIVE GW_MOCK=1 GW_MOCK_STEP_MS=${GW_MOCK_STEP_MS:-0}"
$MOCK uv run python scripts/demo.py || exit 1
echo
sh scripts/build_ui.sh
if [ -d ui/dist ]; then echo "UI: serving ui/dist"; else echo "UI: ui/dist not built; API only"; fi
echo "Groundwork engine demo: http://127.0.0.1:${PORT}  (API: /api/health, /api/tools)"
exec $MOCK uv run uvicorn api.app:app --host 127.0.0.1 --port "$PORT"
