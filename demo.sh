#!/bin/sh
# `make demo` without make. No key, no model calls, nothing public (binds 127.0.0.1 only). Needs uv (checked below);
# the first run downloads Python 3.12 and the packages through uv, so it needs the network once.
#   1. runs scripts/demo.py once (dummy tool end to end, prints a summary)
#   2. builds ui/dist with node/npm if it is missing (scripts/build_ui.sh; node/npm missing or build failing = API only, with a message)
#   3. serves the app on http://127.0.0.1:${PORT:-8000}  (Studio's ui/dist too, if it has been built)
# Mock is forced: OPENROUTER_API_KEY and GW_LIVE are removed from the environment, .env is never read.
# GW_MOCK=1 / GW_MOCK_STEP_MS=0 are set for the code that reads them; today the engine stays in mock
# because GW_LIVE is unset (models/llm.py). `make run` is the live/.env path.
case "$0" in */*) cd "${0%/*}" || exit 1 ;; esac  # no dirname: it must work even with a bare PATH
# Preflight: uv is required. Say what is missing and how to get it instead of failing with "not found".
if ! command -v uv >/dev/null 2>&1; then
  {
    echo "demo.sh: 'uv' is not installed (or not on PATH), and the demo needs it."
    echo "  Install (no sudo):  curl -LsSf https://astral.sh/uv/install.sh | sh   then run:  . \"\$HOME/.local/bin/env\""
    echo "  Details: README.md, section 3 (Quick start), 'Before you start'."
  } >&2
  exit 127
fi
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
