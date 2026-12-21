#!/bin/sh
# Name scan: git grep -I -i -f <patterns file> over the git tree you run it in.
#   sh scripts/name_scan.sh /path/to/patterns.txt     (or GW_NAME_PATTERNS=/path/to/patterns.txt)
# Exit 0 clean (or skipped), 1 on hits (printed as file:line:text), 2 on a usage error.
# The patterns file lives outside the repo; never commit it or any pattern.
f="${1:-${GW_NAME_PATTERNS:-}}"
if [ -z "$f" ]; then
  echo 'no pattern file given, skipped'
  exit 0
fi
if [ ! -r "$f" ]; then
  echo "pattern file not readable: $f" >&2
  exit 2
fi
case "$f" in /*) ;; *) f="$(pwd)/$f" ;; esac
top=$(git rev-parse --show-toplevel 2>/dev/null) || { echo "not inside a git repository" >&2; exit 2; }
cd "$top" || exit 2
git grep -I -i -n -f "$f"
rc=$?
if [ $rc -eq 0 ]; then
  echo "name scan: hits found" >&2
  exit 1
elif [ $rc -eq 1 ]; then
  echo "name scan: clean"
  exit 0
fi
exit 2
