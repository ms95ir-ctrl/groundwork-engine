#!/bin/sh
# Build Studio's UI into ui/dist for the demo if it is missing. Never fails the caller: on any problem
# prints one line and returns 0, and the demo serves the API only. Does not edit anything under ui/ except
# what npm itself writes (node_modules, dist). Usage: build_ui.sh [repo-root]
root="${1:-$(cd "$(dirname "$0")/.." && pwd)}"
[ -d "$root/ui/dist" ] && exit 0
[ -f "$root/ui/package.json" ] || { echo "UI: ui/package.json not found; API only"; exit 0; }
command -v npm >/dev/null 2>&1 || { echo "UI: npm not found; API only"; exit 0; }
mkdir -p "$root/var"
log="$root/var/ui-build.log"
echo "UI: building ui/dist (npm ci && npm run build); log: var/ui-build.log"
if (cd "$root/ui" && npm ci && npm run build) >"$log" 2>&1 && [ -d "$root/ui/dist" ]; then
  echo "UI: built ui/dist"
else
  echo "UI: build failed (see var/ui-build.log); API only"
fi
exit 0
