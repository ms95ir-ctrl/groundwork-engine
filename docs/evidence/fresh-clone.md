# Fresh-clone evidence (D1), 4 Dec 2026

Goal: a user with an empty home and no uv, node or npm clones the repo, follows the README, and gets the demo and the UI running.
Raw output below was captured as that user and passed through a scrubber (the token, its base64 form and any user:secret@ URL credential are replaced by `***`). Nothing here is edited except the scrubbing and the headings.

## Setup (what "fresh" means here)

- New Linux user `gwfresh` (`sudo useradd -m -s /bin/bash gwfresh`), home holds only the default skeleton dotfiles (`.bash_logout .bashrc .profile`). No sudo for that user. Recreated (`userdel -r`, `useradd`) before the final runs.
- `/usr/local/bin` (where `uv`, `node`, `npm` live on this box) is hidden from that user: each command runs in a private mount namespace (`unshare -m`) with an empty tmpfs mounted over `/usr/local/bin`, then drops to `gwfresh` and starts `env -i HOME=/home/gwfresh PATH=/usr/bin:/bin ...`. `/usr/bin/node` is a symlink into `/usr/local/bin`, so it dangles there. Check as that user: `command -v uv node npm` prints nothing for all three (see below). No docker or podman on the box, so this was the chosen way.
- GitHub clone: `git clone -b engine https://github.com/<owner>/groundwork-engine.git`, authenticated with an `http.extraHeader` taken from the environment (the token never appears in a command line, the URL or `.git/config`). Right after cloning: `git remote set-url origin https://github.com/<owner>/groundwork-engine.git`; `git remote -v` shows the plain URL and a grep of `.git/config` for the token or an Authorization header finds 0 matches.
- Cloned GitHub SHA: `e38be73f179b802a3fe466b6050221c6e6052e5b` ("Sync engine 4546383: owner brief 4 Dec"); local `refs/heads/engine` is `454638379bd6e575649ef8e102ebc745e4588e9d`.
- Repeat runs after fixes use a `file://` clone of my seat branch `seat/info-search/engine` (`git clone -b seat/info-search/engine file:///tmp/gwf/seat`), because the fixes are not on GitHub.

Hiding check as the fresh user (GitHub clone step):

```
$ id -un; echo "HOME=$HOME PATH=$PATH"; ls -A $HOME; for c in uv node npm; do command -v $c || echo "$c: not found"; done
gwfresh
HOME=/home/gwfresh PATH=/usr/bin:/bin
.bash_logout  .bashrc  .profile
uv: not found
node: not found
npm: not found
```

## Attempt 1: GitHub clone e38be73, README Quick start as written: `sh demo.sh`

README (then) said: "Needs `uv` ... No API key, no network" and gave no install instructions. Result:

```
$ sh demo.sh   (PATH=/usr/bin:/bin, uv/node/npm not found; clone = GitHub engine e38be73)
GROUNDWORK_DATA=/tmp/gw-demo.oXZSUY
env: ‘uv’: No such file or directory
exit=1
```

Failure: raw `env: 'uv': No such file or directory`, exit 1. Cause: nothing checks for uv and the README does not say how to get it.

## Attempt 2: install uv the official way (as a laptop user would, no sudo)

```
$ curl -LsSf https://astral.sh/uv/install.sh | sh
downloading uv 0.13.13 x86_64-unknown-linux-gnu
installing to /home/gwfresh/.local/bin
  uv
  uvx
everything's installed!

To add $HOME/.local/bin to your PATH, either restart your shell or run:

    source $HOME/.local/bin/env (sh, bash, zsh)
    source $HOME/.local/bin/env.fish (fish)
exit=0
env
env.fish
uv
uvx
fi

. "$HOME/.local/bin/env"
```

## Attempt 3: install node and npm from the official tarball, no sudo

First try used the `.tar.xz`; second try the `.tar.gz`.

```
# node via official tarball, no sudo
tarball: node-v22.23.5-linux-x64.tar.xz
tar (child): xz: Cannot exec: No such file or directory
tar (child): Error is not recoverable: exiting now
tar: Child returned status 2
tar: Error is not recoverable: exiting now
# attempt 3b: same, with the .tar.gz tarball (xz is not installed on this machine)
tarball: node-v22.23.5-linux-x64.tar.gz
v22.23.5
10.9.9
exit=0
```

Failure and fix: `tar: xz: Cannot exec` - this machine has no `xz`. The README now uses the `.tar.gz` tarball.

## Attempt 4: GitHub clone e38be73 again, now with uv and node on PATH

```
$ . $HOME/.local/bin/env; sh demo.sh   (GitHub clone e38be73; uv, node, npm now in ~/.local/bin)
/home/gwfresh/.local/bin/uv
GROUNDWORK_DATA=/tmp/gw-demo.uxbrrY
Downloading cpython-3.12.16-linux-x86_64-gnu (download) (33.2MiB)
 Downloaded cpython-3.12.16-linux-x86_64-gnu (download)
Using CPython 3.12.16
Creating virtual environment at: .venv
Downloading hf-xet (4.1MiB)
Downloading litellm (52.1MiB)
Downloading botocore (16.7MiB)
Downloading tokenizers (3.2MiB)
Downloading pydantic-core (2.2MiB)
Downloading tiktoken (1.1MiB)
Downloading playwright (51.9MiB)
Downloading aiohttp (1.8MiB)
Downloading pygments (1.2MiB)
Downloading openai (2.4MiB)
 Downloaded tiktoken
 Downloaded pygments
 Downloaded aiohttp
 Downloaded pydantic-core
 Downloaded tokenizers
 Downloaded hf-xet
 Downloaded openai
 Downloaded botocore
 Downloaded playwright
 Downloaded litellm
Installed 71 packages in 114ms
[llm] mock call done; running total tonight USD 0.0000 of 5.00
Groundwork engine demo (mode=mock, no key needed)
tools: buyer.po-invoice-matching, buyer.procurement-schedule, buyer.quote-levelling, contracts.change-register, contracts.delay-claim-build-up, contracts.notice-deadline-tracking, demo.totals, meeting-room.decision-trail
run d90dad94a0e9: waiting (paused for sign-off)
  sign-off asked: Is this summary right? shows sum=100 options=['Sign off', 'Send back', 'Annotate']
  person answered 'Sign off' -> run done
  step calc     [code ] done
  step draft    [agent] done
  step signoff  [human] done
  step publish  [code ] done
  finding [info] Counted: 3 numbers
  events: run.started > node.status > agent.message > node.status > node.status > step.started > node.status > finding.created > code.result > step.finished > node.status > step.started > node.status > agent.message > st
cost log: /tmp/gw-demo-twz5ddsg/cost-log.jsonl
cost log total: USD 0.00 (cap USD 5.00/night)
DEMO OK

UI: building ui/dist (npm ci && npm run build); log: var/ui-build.log
UI: built ui/dist
UI: serving ui/dist
Groundwork engine demo: http://127.0.0.1:8000  (API: /api/health, /api/tools)
INFO:     Started server process [1183269]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
{"tools":[{"id":"buyer.po-invoice-matching","name":"Po invoice matching","department":"buyer","department_name":"Buyer","signoff_by":"Accounts payable","starred":false,"status":"engine","steps":[{"id":"get-data","title":"Get data (agent)","kind":"agent"},{"id":"normalise","title":"Normalise (agent)"
<!doctype html>
<html lang="en" class="dark">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<link rel="icon" href="data:," />
<title>Groundwork
```

Works: demo runs, UI is built (`npm ci && npm run build`), `/api/tools` answers, `/` serves HTML. (The pgid listed at the end belongs to another agent's pytest on the box, not this user.) The failure of attempt 1 remains: no preflight, no README instructions. The "no network" claim in the README was also wrong (uv downloads Python 3.12 and packages on first run).

## Fixes on seat branch (6864e99)

- `demo.sh`: preflight for uv (clear message with install command and README pointer, exit 127, works even with a bare PATH: no `dirname`).
- `scripts/build_ui.sh`: clear message when node/npm are missing (serves API only), and when the build fails (shows the node version, the needed range).
- README section 3: "Before you start" with the uv and node install commands and what you see if either is missing; `uv run pytest -q` instead of `.venv/bin/pytest -o addopts=""` (no `.venv` exists before the first `uv run`).
- `pyproject.toml`: `addopts = "-q"` removed; with the command-line `-q` it became `-qq` and the "N passed" line disappeared.
- `tests/test_demo_preflight.py`: 3 tests (no uv -> message and exit 127; no npm and no ui/dist -> API-only message and exit 0; prebuilt ui/dist -> no npm noise).

## Attempt 5 (final successful run): fresh user recreated, file:// clone of seat branch 6864e99, README steps verbatim

The "Before you start" block was copied from README.md into a script and compared byte for byte with the README block before running.

```
# attempt 5: fresh user (home recreated), file:// clone of seat branch, README steps verbatim
Cloning into 'groundwork-engine'...
6864e99 info-search: demo.sh preflight (uv, node/npm), README prerequisites, preflight tests
origin	file:///tmp/gwf/seat (fetch)

# attempt 5 (cont.): README "Before you start" block, verbatim, as the fresh user
downloading uv 0.13.13 x86_64-unknown-linux-gnu
installing to /home/gwfresh/.local/bin
  uv
  uvx
everything's installed!

To add $HOME/.local/bin to your PATH, either restart your shell or run:

    source $HOME/.local/bin/env (sh, bash, zsh)
    source $HOME/.local/bin/env.fish (fish)
/home/gwfresh/.local/bin/uv
v22.23.5
10.9.9

# attempt 5 (cont.): sh demo.sh in the fresh clone (seat branch 6864e99); PATH set by ". $HOME/.local/bin/env"
tools: buyer.po-invoice-matching, buyer.procurement-schedule, buyer.quote-levelling, contracts.change-register, contracts.delay-claim-build-up, contracts.notice-deadline-tracking, demo.totals, meeting
run f91799d2d570: waiting (paused for sign-off)
  sign-off asked: Is this summary right? shows sum=100 options=['Sign off', 'Send back', 'Annotate']
  person answered 'Sign off' -> run done
  step calc     [code ] done
  step draft    [agent] done
  step signoff  [human] done
  step publish  [code ] done
  finding [info] Counted: 3 numbers
  events: run.started > node.status > agent.message > node.status > node.status > step.started > node.status > finding.created > code.result > step.finished > node.status > step.started > node.status 
cost log: /tmp/gw-demo-k73hij0m/cost-log.jsonl
cost log total: USD 0.00 (cap USD 5.00/night)
DEMO OK

UI: building ui/dist (npm ci && npm run build); log: var/ui-build.log
UI: built ui/dist
UI: serving ui/dist
Groundwork engine demo: http://127.0.0.1:8000  (API: /api/health, /api/tools)
INFO:     Started server process [1207561]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
--- curl
{"ok":true,"llm_mode":"mock","tools":19}
18 tools
GET / -> HTTP 200, 462 bytes, content-type text/html; charset=utf-8
<!doctype html>
<html lang="en" class="dark">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<link rel="
ui/dist:
assets
index.html

ui/dist/assets:
ibm-plex-mono-cyrillic-400-normal-BSMlKf0J.woff2
ibm-plex-mono-cyrillic-400-normal-CEL4l2ZJ.woff
ibm-plex-mono-cyrillic-600-normal-CTOM6hUh.woff2
ibm-plex-mono-cyrillic-600-normal-fLZuRloM.woff
ibm-plex-mono-cyrillic-ext-400-normal-DMdlQ8Kv.woff
pkill: killing pid 1207004 failed: Operation not permitted
pkill: killing pid 1207005 failed: Operation not permitted
Terminated
```

`demo.sh` serves on `127.0.0.1:8000`, `/api/tools` returns 18 tools (`/api/health` says 19: it also counts the hidden `demo.totals`), and `/` returns HTTP 200 with the built `ui/dist/index.html`.

Brief section 4 commands in the same clone:

```
# attempt 5 (cont.): brief section 4 commands in the fresh clone
$ uv run pytest -q 2>&1 | tail -5
  /home/gwfresh/groundwork-engine/tests/test_catalog_schema.py:62: UserWarning: qs-office.quantity-reconciliation: `summary` used as purpose (deprecated alias)
    warnings.warn(f"{_tid(f)}: `{a}` used as purpose (deprecated alias)")

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
911 passed, 55 warnings in 55.04s
$ sh scripts/demo_smoke.sh 2>&1 | tail -8
GET /api/health -> {"ok":true,"llm_mode":"mock","tools":19}
GET /api/tools -> 18 tools
POST /api/runs -> {"run_id":"f0ec893256ea"}
SSE first human gate: event=signoff.requested
data: {"signoff_id": "so-chair_12_1", "step_id": "chair_12_1", "by": "Chair", "question": "Action 12.1: does the later document complete the action? Confirm closure, or reject the match (stays open)."
port 60203 free: yes
orphan processes: 0
SMOKE OK
```

## Attempt 6: what a user sees when something is missing (seat clone)

```
# attempt 6: what the fresh user sees when tools are missing (seat clone 6864e99)
## no uv on PATH
(uv not found)
demo.sh: 'uv' is not installed (or not on PATH), and the demo needs it.
  Install (no sudo):  curl -LsSf https://astral.sh/uv/install.sh | sh   then run:  . "$HOME/.local/bin/env"
  Details: README.md, section 3 (Quick start), 'Before you start'.
exit=127
## uv present, no node/npm, no ui/dist
(node/npm not found)
DEMO OK

UI: node/npm not found, so ui/dist cannot be built; serving the API only (no web page at /).
    Install Node 22 LTS, e.g. from https://nodejs.org/dist/latest-v22.x/ (the linux-x64 .tar.gz, unpacked in ~/.local), then rerun sh demo.sh. See README.md section 3, 'Before you start'.
UI: ui/dist not built; API only
Groundwork engine demo: http://127.0.0.1:8011  (API: /api/health, /api/tools)
INFO:     Started server process [1213130]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8011 (Press CTRL+C to quit)
{"ok":true,"llm_mode":"mock","tools":19}
GET / -> HTTP 404
pkill: killing pid 1212892 failed: Operation not permitted
pkill: killing pid 1212903 failed: Operation not permitted
Terminated
```

## Attempt 7: GitHub clone edeb2e2, 5 Dec 2026, README Before you start + demo steps verbatim

Rerun of D1 from GitHub now that `engine` is `edeb2e216befb68ec718f7dba5f1622e886e417c` ("Sync engine 642c68b"; matches local `642c68b`). Same setup as the heading above: new Linux user `gwfresh`, `/usr/local/bin` hidden in an `unshare -m` mount namespace, `PATH=/usr/bin:/bin`, no uv/node/npm. Clone: `git clone -b engine https://github.com/<owner>/groundwork-engine.git`, authenticated with an `http.extraHeader` taken from the environment (the token never appears in a command line, the URL or `.git/config`). Right after cloning: `git remote set-url origin https://github.com/<owner>/groundwork-engine.git`. The "Before you start" block was extracted from this clone's README.md and compared byte for byte (677 bytes) before it was run. The user was deleted afterwards.

Hiding check as the fresh user (GitHub clone step):

```
$ id -un; echo "HOME=$HOME PATH=$PATH"; ls -A $HOME; for c in uv node npm; do command -v $c || echo "$c: not found"; done
gwfresh
HOME=/home/gwfresh PATH=/usr/bin:/bin
.bash_logout  .bashrc  .profile
uv: not found
node: not found
npm: not found
```

Raw output below was captured as that user and passed through a scrubber (the token, its base64 form and any user:secret@ URL credential are replaced by `***`). Nothing here is edited except the scrubbing and the headings.

```
===== hide check =====
gwfresh
HOME=/home/gwfresh PATH=/usr/bin:/bin
.bash_logout
.bashrc
.profile
uv: not found
node: not found
npm: not found
===== clone =====
Cloning into 'groundwork-engine'...
===== HEAD and remotes =====
edeb2e216befb68ec718f7dba5f1622e886e417c edeb2e2 Sync engine 642c68b
HEAD=edeb2e216befb68ec718f7dba5f1622e886e417c
origin	https://github.com/<owner>/groundwork-engine.git (fetch)
origin	https://github.com/<owner>/groundwork-engine.git (push)
===== remotes in git config (keys only if secret-free; values printed) =====
remote.origin.url https://github.com/<owner>/groundwork-engine.git
remote.origin.fetch +refs/heads/*:refs/remotes/origin/*
===== extract Before you start from this clone's README =====
----- extracted Before you start commands (byte-for-byte from README) -----
curl -LsSf https://astral.sh/uv/install.sh | sh     # installs uv to ~/.local/bin, no sudo
. "$HOME/.local/bin/env"                             # puts ~/.local/bin on PATH (or open a new shell)
# Node + npm, Linux x86-64, no sudo (elsewhere: your distro's nodejs and npm, nvm, or the installer from nodejs.org):
f=$(curl -fsSL https://nodejs.org/dist/latest-v22.x/SHASUMS256.txt | grep linux-x64.tar.gz | sed 's/.*  //')
mkdir -p ~/.local/bin && curl -fsSL -o /tmp/node.tar.gz "https://nodejs.org/dist/latest-v22.x/$f"
tar -xzf /tmp/node.tar.gz -C ~/.local && ln -sf ~/.local/"${f%.tar.gz}"/bin/node ~/.local/bin/node && ln -sf ~/.local/"${f%.tar.gz}"/bin/npm ~/.local/bin/npm
----- end extracted block, bytes=677 -----
===== run Before you start verbatim =====
downloading uv 0.13.13 x86_64-unknown-linux-gnu
installing to /home/gwfresh/.local/bin
  uv
  uvx
everything's installed!

To add $HOME/.local/bin to your PATH, either restart your shell or run:

    source $HOME/.local/bin/env (sh, bash, zsh)
    source $HOME/.local/bin/env.fish (fish)
Before you start exit=0
PATH after Before you start: /home/gwfresh/.local/bin:/usr/bin:/bin
uv: /home/gwfresh/.local/bin/uv  node: /home/gwfresh/.local/bin/node  npm: /home/gwfresh/.local/bin/npm
v22.23.5
10.9.9
===== sh demo.sh (README demo step) =====
----- demo.sh output so far -----
GROUNDWORK_DATA=/tmp/gw-demo.bLLZiV
Downloading cpython-3.12.16-linux-x86_64-gnu (download) (33.2MiB)
 Downloaded cpython-3.12.16-linux-x86_64-gnu (download)
Using CPython 3.12.16
Creating virtual environment at: .venv
Downloading playwright (51.9MiB)
Downloading botocore (16.7MiB)
Downloading tiktoken (1.1MiB)
Downloading tokenizers (3.2MiB)
Downloading openai (2.4MiB)
Downloading aiohttp (1.8MiB)
Downloading hf-xet (4.1MiB)
Downloading pydantic-core (2.2MiB)
Downloading pygments (1.2MiB)
Downloading litellm (52.1MiB)
 Downloaded tiktoken
 Downloaded pygments
 Downloaded aiohttp
 Downloaded pydantic-core
 Downloaded tokenizers
 Downloaded hf-xet
 Downloaded openai
 Downloaded botocore
 Downloaded playwright
 Downloaded litellm
Installed 71 packages in 207ms
[llm] mock call done; running total tonight USD 0.0000; total spent USD 0.0424 of 10.00
Groundwork engine demo (mode=mock, no key needed)
tools: buyer.po-invoice-matching, buyer.procurement-schedule, buyer.quote-levelling, contracts.change-register, contracts.delay-claim-build-up, contracts.notice-deadline-tracking, demo.totals, meeting-room.decision-trail, meeting-room.handover-pack, meeting-room.minutes-action-tracker, planner.monthly-update-review, planner.programme-quality-check, planner.three-week-look-ahead, qs-office.budget-against-forecast, qs-office.monthly-valuation-check, qs-office.quantity-reconciliation, site-gate.daily-site-report, site-gate.labour-and-plant-records, site-gate.weekly-progress-report
run 01bc88215700: waiting (paused for sign-off)
  sign-off asked: Is this summary right? shows sum=100 options=['Sign off', 'Send back', 'Annotate']
  person answered 'Sign off' -> run done
  step calc     [code ] done
  step draft    [agent] done
  step signoff  [human] done
  step publish  [code ] done
  finding [info] Counted: 3 numbers
  events: run.started > node.status > agent.handover > node.status > agent.handover > node.status > step.started > node.status > finding.created > code.result > step.finished > node.status > step.started > node.status > agent.message > step.finished > node.status > step.started > node.status > node.status > signoff.requested > run.waiting > signoff.resolved > step.finished > node.status > node.status > step.started > node.status > code.result > step.finished > node.status > node.status > run.finished
cost log: /tmp/gw-demo-8lv6mpqe/cost-log.jsonl
cost log total: USD 0.00 (cap USD 10.00 total)
DEMO OK

UI: building ui/dist (npm ci && npm run build); log: var/ui-build.log
UI: built ui/dist
UI: serving ui/dist
Groundwork engine demo: http://127.0.0.1:8000  (API: /api/health, /api/tools)
INFO:     Started server process [218398]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
----- end demo.sh output so far, server_up=1 -----
----- curl -----
GET /api/health -> {"ok":true,"llm_mode":"mock","tools":19}
18 tools
GET / -> HTTP 200, 462 bytes, content-type text/html;
<!doctype html>
<html lang="en" class="dark">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<link rel="icon" href="data:," />
<title>Groundwork engine: war room</title>
  <script type="module" crossorigin src="/assets/index-CpbXbBb6.js"></script>
  <link rel="stylesheet" crossorigin href="/assets/index-Rzxh-tRJ.css">
</head>
<body class="bg-
ui/dist:
assets
index.html
ui/dist/assets (first 8):
ibm-plex-mono-cyrillic-400-normal-BSMlKf0J.woff2
ibm-plex-mono-cyrillic-400-normal-CEL4l2ZJ.woff
ibm-plex-mono-cyrillic-600-normal-CTOM6hUh.woff2
ibm-plex-mono-cyrillic-600-normal-fLZuRloM.woff
ibm-plex-mono-cyrillic-ext-400-normal-DMdlQ8Kv.woff
ibm-plex-mono-cyrillic-ext-400-normal-xuaO2J-f.woff2
ibm-plex-mono-cyrillic-ext-600-normal-9HEixskS.woff
ibm-plex-mono-cyrillic-ext-600-normal-V-xxqcpd.woff2
demo.sh stopped
===== uv run pytest -q  (README: Tests and smoke test) =====
tests/test_catalog_schema.py::test_every_input_has_desc[qs-office.quantity-reconciliation]
tests/test_catalog_schema.py::test_every_step_has_a_title[qs-office.quantity-reconciliation]
tests/test_catalog_schema.py::test_every_human_step_has_signoff_by_and_options[qs-office.quantity-reconciliation]
  /home/gwfresh/groundwork-engine/tests/test_catalog_schema.py:62: UserWarning: qs-office.quantity-reconciliation: `summary` used as purpose (deprecated alias)
    warnings.warn(f"{_tid(f)}: `{a}` used as purpose (deprecated alias)")

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
1268 passed, 55 warnings in 77.61s (0:01:17)
pytest exit=0
===== sh scripts/demo_smoke.sh  (README: Tests and smoke test) =====
started demo.sh (pgid 225909) on http://127.0.0.1:57965
GET /api/health -> {"ok":true,"llm_mode":"mock","tools":19}
GET /api/tools -> 18 tools
POST /api/runs -> {"run_id":"055fd037d990"}
SSE first human gate: event=signoff.requested
data: {"signoff_id": "so-chair_12_1", "step_id": "chair_12_1", "by": "Chair", "question": "Action 12.1: does the later document complete the action? Confirm closure, or reject the match (stays open).", "shows": {"action": "12.1", "minutes_id": "RCB-MOM-0012", "minutes_quote": "Contractor to issue th
port 57965 free: yes
orphan processes: 0
SMOKE OK
demo_smoke exit=0
===== done (pytest=0 smoke=0 demo_server=1 bys=0) =====
```

Result: pass. Clone HEAD is `edeb2e216befb68ec718f7dba5f1622e886e417c`. `git remote -v` and `git config` remotes show only the plain `https://github.com/<owner>/groundwork-engine.git` URL. Before you start exit 0 (uv 0.13.13, Node v22.23.5, npm 10.9.9). `sh demo.sh`: DEMO OK, `ui/dist` built, server on `http://127.0.0.1:8000`, `GET /api/health` `{"ok":true,"llm_mode":"mock","tools":19}`, `/api/tools` 18 tools, `GET /` HTTP 200 with the built `ui/dist/index.html`. `uv run pytest -q`: 1268 passed, 55 warnings in 77.61s, exit 0. `sh scripts/demo_smoke.sh`: SMOKE OK, exit 0. No gaps on the README path.

## Attempt 8: GitHub clone 59093a5, 5 Dec 2026, no uv / node / Python 3.12

T2 rerun from GitHub, branch `engine`, commit `59093a5369304d3cc5783ec49109500f557c25e6` ("Engine 90b8697: 5 Dec brief + assignments"; newer than `21fe7ce`). New Linux user `gwfresh`. `/usr/local/bin` hidden in an `unshare -m` mount namespace; `python3 --version` and `ls /usr/bin/python3*` checked inside (system Python 3.13.5; no Python 3.12 present, nothing to bind-mount). `PATH=/usr/bin:/bin`. Clone authenticated with an `http.extraHeader` taken from the environment (the token never appears in a command line, the URL or `.git/config`). Right after cloning: `git remote set-url origin` was reset to the plain `https://github.com/<owner>/groundwork-engine.git`. The "Before you start" block was extracted from this clone's README.md and run verbatim (677 bytes). After the run, the clone tree was grepped as root for the token (0 hits), then the user was deleted.

Raw output below was captured as that user and passed through a scrubber (the token, its base64 form, any user:secret@ URL credential, and the repository owner are replaced by `***` or `<owner>`). Nothing here is edited except the scrubbing and the headings.

```
hidden python3.12 paths: (none)
===== hide check =====
gwfresh
HOME=/home/gwfresh PATH=/usr/bin:/bin
.bash_logout
.bashrc
.profile
uv: not found
node: not found
npm: not found
python3.12: not found
Python 3.13.5
ls /usr/bin/python3*:
lrwxrwxrwx. 1 root root      10 Jun 30  2025 /usr/bin/python3 -> python3.13
-rwxr-xr-x. 1 root root 6832784 Aug 10 14:06 /usr/bin/python3.13
===== clone =====
Cloning into 'groundwork-engine'...
===== HEAD and remotes =====
59093a5369304d3cc5783ec49109500f557c25e6 59093a5 Engine 90b8697: 5 Dec brief + assignments
HEAD=59093a5369304d3cc5783ec49109500f557c25e6
origin	https://github.com/<owner>/groundwork-engine.git (fetch)
origin	https://github.com/<owner>/groundwork-engine.git (push)
remote.origin.url https://github.com/<owner>/groundwork-engine.git
remote.origin.fetch +refs/heads/*:refs/remotes/origin/*
===== extract Before you start from this clone's README =====
----- extracted Before you start commands (byte-for-byte from README) -----
curl -LsSf https://astral.sh/uv/install.sh | sh     # installs uv to ~/.local/bin, no sudo
. "$HOME/.local/bin/env"                             # puts ~/.local/bin on PATH (or open a new shell)
# Node + npm, Linux x86-64, no sudo (elsewhere: your distro's nodejs and npm, nvm, or the installer from nodejs.org):
f=$(curl -fsSL https://nodejs.org/dist/latest-v22.x/SHASUMS256.txt | grep linux-x64.tar.gz | sed 's/.*  //')
mkdir -p ~/.local/bin && curl -fsSL -o /tmp/node.tar.gz "https://nodejs.org/dist/latest-v22.x/$f"
tar -xzf /tmp/node.tar.gz -C ~/.local && ln -sf ~/.local/"${f%.tar.gz}"/bin/node ~/.local/bin/node && ln -sf ~/.local/"${f%.tar.gz}"/bin/npm ~/.local/bin/npm
----- end extracted block, bytes=677 -----
===== run Before you start verbatim =====
downloading uv 0.13.13 x86_64-unknown-linux-gnu
installing to /home/gwfresh/.local/bin
  uv
  uvx
everything's installed!

To add $HOME/.local/bin to your PATH, either restart your shell or run:

    source $HOME/.local/bin/env (sh, bash, zsh)
    source $HOME/.local/bin/env.fish (fish)
Before you start exit=0
PATH after Before you start: /home/gwfresh/.local/bin:/usr/bin:/bin
uv: /home/gwfresh/.local/bin/uv  node: /home/gwfresh/.local/bin/node  npm: /home/gwfresh/.local/bin/npm
v22.23.5
10.9.9
uv python pin / available:
cpython-3.16.0a2-linux-x86_64-gnu                 <download available>
cpython-3.16.0a2+freethreaded-linux-x86_64-gnu    <download available>
cpython-3.15.2-linux-x86_64-gnu                   <download available>
cpython-3.15.2+freethreaded-linux-x86_64-gnu      <download available>
cpython-3.14.10-linux-x86_64-gnu                  <download available>
cpython-3.14.10+freethreaded-linux-x86_64-gnu     <download available>
cpython-3.13.18-linux-x86_64-gnu                  <download available>
cpython-3.13.18+freethreaded-linux-x86_64-gnu     <download available>
system python3 still: /usr/bin/python3 Python 3.13.5
===== sh demo.sh (README demo step) =====
demo.sh exited before the server was up
----- demo.sh output so far -----
GROUNDWORK_DATA=/tmp/gw-demo.HvWL1K
Downloading cpython-3.12.16-linux-x86_64-gnu (download) (33.2MiB)
 Downloaded cpython-3.12.16-linux-x86_64-gnu (download)
Using CPython 3.12.16
Creating virtual environment at: .venv
Downloading pydantic-core (2.2MiB)
Downloading tokenizers (3.2MiB)
Downloading pygments (1.2MiB)
Downloading playwright (51.9MiB)
Downloading botocore (16.7MiB)
Downloading hf-xet (4.1MiB)
Downloading aiohttp (1.8MiB)
Downloading tiktoken (1.1MiB)
Downloading openai (2.4MiB)
Downloading litellm (52.1MiB)
 Downloaded tiktoken
 Downloaded pydantic-core
 Downloaded pygments
 Downloaded aiohttp
 Downloaded tokenizers
 Downloaded hf-xet
 Downloaded openai
 Downloaded botocore
 Downloaded playwright
 Downloaded litellm
Installed 71 packages in 165ms
[llm] mock call done; running total tonight USD 0.0000; total spent USD 0.0747 of 10.00
Groundwork engine demo (mode=mock, no key needed)
tools: buyer.po-invoice-matching, buyer.procurement-schedule, buyer.quote-levelling, contracts.change-register, contracts.delay-claim-build-up, contracts.notice-deadline-tracking, demo.totals, meeting-room.decision-trail, meeting-room.handover-pack, meeting-room.minutes-action-tracker, planner.monthly-update-review, planner.programme-quality-check, planner.three-week-look-ahead, qs-office.budget-against-forecast, qs-office.monthly-valuation-check, qs-office.quantity-reconciliation, site-gate.daily-site-report, site-gate.labour-and-plant-records, site-gate.weekly-progress-report
run cc7223cdcec9: waiting (paused for sign-off)
  sign-off asked: Is this summary right? shows sum=100 options=['Sign off', 'Send back', 'Annotate']
  person answered 'Sign off' -> run done
  step calc     [code ] done
  step draft    [agent] done
  step signoff  [human] done
  step publish  [code ] done
  finding [info] Counted: 3 numbers
  events: run.started > node.status > agent.handover > node.status > agent.handover > node.status > step.started > node.status > finding.created > code.result > step.finished > node.status > step.started > node.status > agent.message > step.finished > node.status > step.started > node.status > node.status > signoff.requested > run.waiting > signoff.resolved > step.finished > node.status > node.status > step.started > node.status > code.result > step.finished > node.status > node.status > run.finished
cost log: /tmp/gw-demo-k6v1vj9h/cost-log.jsonl
cost log total: USD 0.00 (cap USD 10.00 total)
DEMO OK

UI: building ui/dist (npm ci && npm run build); log: var/ui-build.log
UI: built ui/dist
UI: serving ui/dist
Groundwork engine demo: http://127.0.0.1:8000  (API: /api/health, /api/tools)
INFO:     Started server process [440806]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
ERROR:    [Errno 98] error while attempting to bind on address ('127.0.0.1', 8000): [errno 98] address already in use
INFO:     Waiting for application shutdown.
INFO:     Application shutdown complete.
----- end demo.sh output so far, server_up=0 -----
===== uv run pytest -q  (README: Tests and smoke test) =====
tests/test_catalog_schema.py::test_every_input_has_desc[qs-office.quantity-reconciliation]
tests/test_catalog_schema.py::test_every_step_has_a_title[qs-office.quantity-reconciliation]
tests/test_catalog_schema.py::test_every_human_step_has_signoff_by_and_options[qs-office.quantity-reconciliation]
  /home/gwfresh/groundwork-engine/tests/test_catalog_schema.py:62: UserWarning: qs-office.quantity-reconciliation: `summary` used as purpose (deprecated alias)
    warnings.warn(f"{_tid(f)}: `{a}` used as purpose (deprecated alias)")

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
1584 passed, 55 warnings in 89.27s (0:01:29)
pytest exit=0
1584 passed, 55 warnings in 89.27s (0:01:29)
===== sh scripts/demo_smoke.sh  (README: Tests and smoke test) =====
started demo.sh (pgid 448149) on http://127.0.0.1:37655
GET /api/health -> {"ok":true,"llm_mode":"mock","tools":19}
GET /api/tools -> 18 tools
POST /api/runs -> {"run_id":"61ff12217ef4"}
SSE first human gate: event=signoff.requested
data: {"signoff_id": "so-chair_12_1", "step_id": "chair_12_1", "by": "Chair", "question": "Action 12.1: does the later document complete the action? Confirm closure, or reject the match (stays open).", "shows": {"action": "12.1", "minutes_id": "RCB-MOM-0012", "minutes_quote": "Contractor to issue th
port 37655 free: yes
orphan processes: 0
SMOKE OK
demo_smoke exit=0
===== done (pytest=0 smoke=0 demo_server=0 bys=0) =====
```

Result: mixed. Clone HEAD is `59093a5369304d3cc5783ec49109500f557c25e6`. Hide check: no uv, node, npm or python3.12; system `python3` is 3.13.5. Before you start exit 0 (uv 0.13.13, Node v22.23.5, npm 10.9.9). `uv` then installed CPython 3.12.16 for the project. `sh demo.sh`: DEMO OK and `ui/dist` built, but uvicorn failed to bind `127.0.0.1:8000` (`address already in use`), so this attempt has no `GET /api/health` from the demo server. `uv run pytest -q`: 1584 passed, 55 warnings in 89.27s, exit 0. `sh scripts/demo_smoke.sh` (free port): SMOKE OK, including `GET /api/health` `{"ok":true,"llm_mode":"mock","tools":19}`.

README gaps found: no clone command; Python 3.12 via uv was described but not stated as "no system 3.12 required"; `PORT=` for a busy 8000 was only in the prose, not in the command block. Those are fixed in this change. The rerun below used the corrected README (file:// of the seat tree, because the fix is not on GitHub).

## Attempt 8 rerun: corrected README, file:// of the seat tree, new user, no uv / node / Python 3.12

Same hide (`unshare -m`, no uv/node/python3.12, system Python 3.13.5). New `gwfresh` account. Clone was `file://` of a throwaway copy of `seat/info-search/engine` plus the README fixes (`d8e88e8` in that copy only). The corrected "Before you start" block was extracted from that README and run verbatim. Root token grep of the clone tree before deleting the user: 0 hits.

```
hidden python3.12 paths: (none)
===== hide check =====
gwfresh
HOME=/home/gwfresh PATH=/usr/bin:/bin
.bash_logout
.bashrc
.profile
uv: not found
node: not found
npm: not found
python3.12: not found
Python 3.13.5
ls /usr/bin/python3*:
lrwxrwxrwx. 1 root root      10 Jun 30  2025 /usr/bin/python3 -> python3.13
-rwxr-xr-x. 1 root root 6832784 Aug 10 14:06 /usr/bin/python3.13
===== clone =====
Cloning into 'groundwork-engine'...
----- corrected README clone block -----
git clone -b engine https://github.com/<owner>/groundwork-engine.git
cd groundwork-engine
----- end clone block -----
===== HEAD and remotes =====
d8e88e813c6b43e2ff49b8eef482dcbbad60d2a8 d8e88e8 tmp: README clone step, Python via uv, PORT note
HEAD=d8e88e813c6b43e2ff49b8eef482dcbbad60d2a8
origin	file:///tmp/gwf-seat/src (fetch)
origin	file:///tmp/gwf-seat/src (push)
remote.origin.url file:///tmp/gwf-seat/src
remote.origin.fetch +refs/heads/*:refs/remotes/origin/*
===== extract Before you start from this clone's README =====
----- extracted Before you start commands (byte-for-byte from README) -----
curl -LsSf https://astral.sh/uv/install.sh | sh     # installs uv to ~/.local/bin, no sudo
. "$HOME/.local/bin/env"                             # puts ~/.local/bin on PATH (or open a new shell)
# Node + npm, Linux x86-64, no sudo (elsewhere: your distro's nodejs and npm, nvm, or the installer from nodejs.org):
f=$(curl -fsSL https://nodejs.org/dist/latest-v22.x/SHASUMS256.txt | grep linux-x64.tar.gz | sed 's/.*  //')
mkdir -p ~/.local/bin && curl -fsSL -o /tmp/node.tar.gz "https://nodejs.org/dist/latest-v22.x/$f"
tar -xzf /tmp/node.tar.gz -C ~/.local && ln -sf ~/.local/"${f%.tar.gz}"/bin/node ~/.local/bin/node && ln -sf ~/.local/"${f%.tar.gz}"/bin/npm ~/.local/bin/npm
----- end extracted block, bytes=677 -----
===== run Before you start verbatim =====
downloading uv 0.13.13 x86_64-unknown-linux-gnu
installing to /home/gwfresh/.local/bin
  uv
  uvx
everything's installed!

To add $HOME/.local/bin to your PATH, either restart your shell or run:

    source $HOME/.local/bin/env (sh, bash, zsh)
    source $HOME/.local/bin/env.fish (fish)
Before you start exit=0
PATH after Before you start: /home/gwfresh/.local/bin:/usr/bin:/bin
uv: /home/gwfresh/.local/bin/uv  node: /home/gwfresh/.local/bin/node  npm: /home/gwfresh/.local/bin/npm
v22.23.5
10.9.9
uv python pin / available:
cpython-3.16.0a2-linux-x86_64-gnu                 <download available>
cpython-3.16.0a2+freethreaded-linux-x86_64-gnu    <download available>
cpython-3.15.2-linux-x86_64-gnu                   <download available>
cpython-3.15.2+freethreaded-linux-x86_64-gnu      <download available>
cpython-3.14.10-linux-x86_64-gnu                  <download available>
cpython-3.14.10+freethreaded-linux-x86_64-gnu     <download available>
cpython-3.13.18-linux-x86_64-gnu                  <download available>
cpython-3.13.18+freethreaded-linux-x86_64-gnu     <download available>
system python3 still: /usr/bin/python3 Python 3.13.5
===== sh demo.sh (README demo step) =====
----- demo.sh output so far -----
GROUNDWORK_DATA=/tmp/gw-demo.RveZR4
Downloading cpython-3.12.16-linux-x86_64-gnu (download) (33.2MiB)
 Downloaded cpython-3.12.16-linux-x86_64-gnu (download)
Using CPython 3.12.16
Creating virtual environment at: .venv
Downloading tiktoken (1.1MiB)
Downloading playwright (51.9MiB)
Downloading pydantic-core (2.2MiB)
Downloading aiohttp (1.8MiB)
Downloading tokenizers (3.2MiB)
Downloading hf-xet (4.1MiB)
Downloading openai (2.4MiB)
Downloading litellm (52.1MiB)
Downloading pygments (1.2MiB)
Downloading botocore (16.7MiB)
 Downloaded tiktoken
 Downloaded aiohttp
 Downloaded pygments
 Downloaded pydantic-core
 Downloaded tokenizers
 Downloaded hf-xet
 Downloaded openai
 Downloaded botocore
 Downloaded playwright
 Downloaded litellm
Installed 71 packages in 160ms
[llm] mock call done; running total tonight USD 0.0000; total spent USD 0.0747 of 10.00
Groundwork engine demo (mode=mock, no key needed)
tools: buyer.po-invoice-matching, buyer.procurement-schedule, buyer.quote-levelling, contracts.change-register, contracts.delay-claim-build-up, contracts.notice-deadline-tracking, demo.totals, meeting-room.decision-trail, meeting-room.handover-pack, meeting-room.minutes-action-tracker, planner.monthly-update-review, planner.programme-quality-check, planner.three-week-look-ahead, qs-office.budget-against-forecast, qs-office.monthly-valuation-check, qs-office.quantity-reconciliation, site-gate.daily-site-report, site-gate.labour-and-plant-records, site-gate.weekly-progress-report
run a65fd405dfe4: waiting (paused for sign-off)
  sign-off asked: Is this summary right? shows sum=100 options=['Sign off', 'Send back', 'Annotate']
  person answered 'Sign off' -> run done
  step calc     [code ] done
  step draft    [agent] done
  step signoff  [human] done
  step publish  [code ] done
  finding [info] Counted: 3 numbers
  events: run.started > node.status > agent.handover > node.status > agent.handover > node.status > step.started > node.status > finding.created > code.result > step.finished > node.status > step.started > node.status > agent.message > step.finished > node.status > step.started > node.status > node.status > signoff.requested > run.waiting > signoff.resolved > step.finished > node.status > node.status > step.started > node.status > code.result > step.finished > node.status > node.status > run.finished
cost log: /tmp/gw-demo-zha4sbkm/cost-log.jsonl
cost log total: USD 0.00 (cap USD 10.00 total)
DEMO OK

UI: building ui/dist (npm ci && npm run build); log: var/ui-build.log
UI: built ui/dist
UI: serving ui/dist
Groundwork engine demo: http://127.0.0.1:8000  (API: /api/health, /api/tools)
INFO:     Started server process [458693]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
----- end demo.sh output so far, server_up=1 -----
----- curl -----
GET /api/health -> {"ok":true,"llm_mode":"mock","tools":19}
18 tools
GET / -> HTTP 200, 462 bytes, content-type text/html;
<!doctype html>
<html lang="en" class="dark">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<link rel="icon" href="data:," />
<title>Groundwork engine: war room</title>
  <script type="module" crossorigin src="/assets/index-D8I9dcqw.js"></script>
  <link rel="stylesheet" crossorigin href="/assets/index-DeGPkLPO.css">
</head>
<body class="bg-
ui/dist:
assets
index.html
demo.sh stopped
===== uv run pytest -q  (README: Tests and smoke test) =====
tests/test_catalog_schema.py::test_every_input_has_desc[qs-office.quantity-reconciliation]
tests/test_catalog_schema.py::test_every_step_has_a_title[qs-office.quantity-reconciliation]
tests/test_catalog_schema.py::test_every_human_step_has_signoff_by_and_options[qs-office.quantity-reconciliation]
  /home/gwfresh/groundwork-engine/tests/test_catalog_schema.py:62: UserWarning: qs-office.quantity-reconciliation: `summary` used as purpose (deprecated alias)
    warnings.warn(f"{_tid(f)}: `{a}` used as purpose (deprecated alias)")

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
1584 passed, 55 warnings in 84.45s (0:01:24)
pytest exit=0
1584 passed, 55 warnings in 84.45s (0:01:24)
===== sh scripts/demo_smoke.sh  (README: Tests and smoke test) =====
started demo.sh (pgid 465535) on http://127.0.0.1:42209
GET /api/health -> {"ok":true,"llm_mode":"mock","tools":19}
GET /api/tools -> 18 tools
POST /api/runs -> {"run_id":"ab6fe977ff52"}
SSE first human gate: event=signoff.requested
data: {"signoff_id": "so-chair_12_1", "step_id": "chair_12_1", "by": "Chair", "question": "Action 12.1: does the later document complete the action? Confirm closure, or reject the match (stays open).", "shows": {"action": "12.1", "minutes_id": "RCB-MOM-0012", "minutes_quote": "Contractor to issue th
port 42209 free: yes
orphan processes: 0
SMOKE OK
demo_smoke exit=0
===== done (pytest=0 smoke=0 demo_server=1 bys=0) =====
```

Result: pass. Before you start exit 0; `uv` installed CPython 3.12.16. `sh demo.sh`: DEMO OK, `ui/dist` built, server on `http://127.0.0.1:8000`, `GET /api/health` `{"ok":true,"llm_mode":"mock","tools":19}`, `/api/tools` 18 tools, `GET /` HTTP 200 with the built `ui/dist/index.html`. `uv run pytest -q`: 1584 passed, 55 warnings in 84.45s, exit 0. `sh scripts/demo_smoke.sh`: SMOKE OK, exit 0.
