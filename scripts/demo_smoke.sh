#!/bin/sh
# Smoke test of the demo: start demo.sh on a free port with no keys, hit the API, read SSE to the first
# human gate, stop the server, verify nothing is left. Exit non-zero on any failure. 127.0.0.1 only.
cd "$(dirname "$0")/.." || exit 1
unset OPENROUTER_API_KEY GW_LIVE
mkdir -p var
OUT=var/demo-full.txt
PORT=$(python3 -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1]);s.close()') || exit 1
BASE="http://127.0.0.1:$PORT"
PGID=
fail() { echo "SMOKE FAIL: $*"; exit 1; }
cleanup() {
  rc=$?
  if [ -n "$PGID" ]; then
    # Platform 283060e: SSE ends on client disconnect, so TERM is enough. No KILL.
    pkill -TERM -g "$PGID" 2>/dev/null
    i=0; while pgrep -g "$PGID" >/dev/null 2>&1 && [ $i -lt 100 ]; do sleep 0.1; i=$((i+1)); done
  fi
  head -20 "$OUT" > var/demo-head.txt 2>/dev/null
  if python3 -c "import socket,sys;s=socket.socket();sys.exit(0 if s.connect_ex(('127.0.0.1',$PORT))!=0 else 1)"; then
    echo "port $PORT free: yes"
  else
    echo "SMOKE FAIL: port $PORT still in use"; rc=1
  fi
  left=$(pgrep -f "uvicorn api.app:app --host 127.0.0.1 --port $PORT" | wc -l)
  echo "orphan processes: $left"
  [ "$left" -eq 0 ] || rc=1
  [ $rc -eq 0 ] && echo "SMOKE OK" || echo "SMOKE FAILED (exit $rc)"
  exit $rc
}
trap cleanup EXIT INT TERM

PORT=$PORT setsid sh ./demo.sh > "$OUT" 2>&1 &
PGID=$!
echo "started demo.sh (pgid $PGID) on $BASE"

i=0
until curl -fsS "$BASE/api/health" >/dev/null 2>&1; do
  i=$((i+1)); [ $i -gt 150 ] && fail "no health after 30 s; see $OUT"
  kill -0 "$PGID" 2>/dev/null || fail "demo.sh exited early; see $OUT"
  sleep 0.2
done
H=$(curl -fsS "$BASE/api/health") || fail "health"
echo "GET /api/health -> $H"
echo "$H" | grep -q '"llm_mode":"mock"' || fail "not in mock mode"
T=$(curl -fsS "$BASE/api/tools") || fail "tools"
echo "GET /api/tools -> $(echo "$T" | python3 -c 'import sys,json;print(len(json.load(sys.stdin)["tools"]),"tools")')"
echo "$T" | grep -q 'meeting-room.minutes-action-tracker' || fail "tracker missing from /api/tools"
R=$(curl -fsS -X POST "$BASE/api/runs" -H 'content-type: application/json' \
    -d '{"tool_id":"meeting-room.minutes-action-tracker","input":{}}') || fail "start run"
RID=$(echo "$R" | python3 -c 'import sys,json;print(json.load(sys.stdin)["run_id"])') || fail "run_id"
echo "POST /api/runs -> $R"
GATE=$(python3 - "$BASE/api/runs/$RID/events" <<'PY'
import sys, urllib.request
r = urllib.request.urlopen(sys.argv[1], timeout=30)
ev = None
for raw in r:
    line = raw.decode().rstrip("\n")
    if line.startswith("event: "):
        ev = line[7:]
    elif line.startswith("data: ") and ev == "signoff.requested":
        print(line)
        break
r.close()
PY
)
[ -n "$GATE" ] || fail "no signoff.requested event within 30 s"
echo "SSE first human gate: event=signoff.requested"
echo "$GATE" | cut -c1-300
echo "$GATE" | grep -q '"step_id": "chair_12_1"' || fail "unexpected first gate"
