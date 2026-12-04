#!/bin/sh
# Build Studio's UI into ui/dist for the demo if it is missing. Never fails the caller: on any problem
# prints one line and returns 0, and the demo serves the API only. Does not edit anything under ui/ except
# what npm itself writes (node_modules, dist). Usage: build_ui.sh [repo-root]
root="${1:-$(cd "$(dirname "$0")/.." && pwd)}"
[ -d "$root/ui/dist" ] && exit 0
[ -f "$root/ui/package.json" ] || { echo "UI: ui/package.json not found; API only"; exit 0; }
if ! command -v npm >/dev/null 2>&1 || ! command -v node >/dev/null 2>&1; then
  echo "UI: node/npm not found, so ui/dist cannot be built; serving the API only (no web page at /)."
  echo "    Install Node 22 LTS, e.g. from https://nodejs.org/dist/latest-v22.x/ (the linux-x64 .tar.gz, unpacked in ~/.local), then rerun sh demo.sh. See README.md section 3, 'Before you start'."
  exit 0
fi
mkdir -p "$root/var"
log="$root/var/ui-build.log"
echo "UI: building ui/dist (npm ci && npm run build); log: var/ui-build.log"
if (cd "$root/ui" && npm ci && npm run build) >"$log" 2>&1 && [ -d "$root/ui/dist" ]; then
  echo "UI: built ui/dist"
else
  echo "UI: build failed with node $(node --version 2>/dev/null) (the UI needs node 20.19+ or 22.12+); see var/ui-build.log. Serving the API only."
fi
exit 0
