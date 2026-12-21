#!/bin/bash
# usage: merge_seat.sh <seat-dir> <branch> <expected-head-prefix>   (run from anywhere; merges into engine)
set -u
SEAT=$1; BR=$2; EXP=$3
E=/workspace/groundwork-engine; PY=/workspace/engine-wt/platform
head=$(git -C $E rev-parse --short $BR)
echo "branch $BR head=$head expected=$EXP"
git -C $E merge-base --is-ancestor $EXP $BR || { echo "REJECT: expected head not in branch"; exit 3; }
echo "--- seat pytest"
(cd /workspace/engine-wt/$SEAT && env -u OPENROUTER_API_KEY uv run pytest -o addopts="" -q 2>&1 | tail -3) 
git -C $E merge --no-ff --no-commit $BR 2>&1 | tail -3
if git -C $E diff --name-only --diff-filter=U | grep -qv '^docs/changelog/2026-12-03.md$'; then echo "REJECT: real conflicts"; git -C $E diff --name-only --diff-filter=U; git -C $E merge --abort; exit 4; fi
if git -C $E diff --name-only --diff-filter=U | grep -q changelog; then
  sed -i '/^<<<<<<< /d;/^=======$/d;/^>>>>>>> /d' $E/docs/changelog/2026-12-03.md; git -C $E add docs/changelog/2026-12-03.md; echo "(changelog conflict resolved by keeping both sides)"; fi
echo "--- full suite on merged tree"
(cd $E && env -u OPENROUTER_API_KEY uv run --project $PY pytest -o addopts="" -q 2>&1 | tail -4) | tee /tmp/merge_full.txt
echo "--- resume rule"
python3 $PY/scripts/check_resume_rule.py $E
