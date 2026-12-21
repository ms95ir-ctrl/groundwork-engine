#!/usr/bin/env python3
"""Run every catalog tool once through sign-off with a real model (brief B1/B2), or offline with --mock.

    python scripts/live_all.py --dry-run                 # what would run, current spend; no model, no key read
    python scripts/live_all.py --mock --out /tmp/live    # whole flow offline (mock model), writes ONLY under --out
    GW_LIVE=1 python scripts/live_all.py                 # LIVE: needs GW_LIVE=1 and OPENROUTER_API_KEY in the environment
    GW_LIVE=1 python scripts/live_all.py --only buyer.quote-levelling --rerun-tag run2   # B2 re-run, keeps both runs

Sign-off answers come from tests.demo_run.choose (catalog demo_answers, else default-approve).
Each tool runs in its own Engine with its own prompts.md loaded (engine.registry.prompt_loader_for), because the
shared served app builds Llm() without a prompt loader (live calls would only say "Task: <name>.").

Evidence written (live mode):
  docs/evidence/live-runs.jsonl   one line per successful model call, ONLY the 6 tracked fields
                                  {"tool_id","mode","model","tokens","usd","ts"} (platform's tests pin them).
                                  item (B1 first run, B2 re-run), run_id and any failed-call error class go in the
                                  draft file's meta comment, not in the ledger.
  docs/evidence/live/<tool-id>.md           the agent draft(s) of the first run (header carries a JSON meta comment)
  docs/evidence/live/<tool-id>.<tag>.md     a re-run (--rerun-tag), the first run is kept
  docs/evidence/live/README.md              18-row table regenerated from those files
The key is never read for display, printed, logged or written; only its presence is tested, and only on a live run.
Figures: each draft is checked with lib.common.unsupported_figures against the data the model was given.

Budget guard, before EVERY run: stop if the B subtotal (item B* in the draft files' meta comments) + the per-run estimate would pass
--b-cap (default 2.0), or the whole file + estimate would pass --total-cap (default 10.0), or the engine night cap
(config/models.yaml night_cap_usd, counted from var/cost-log.jsonl) has too little left. Run it under the engine's own caps too
(GW_PHASE=B1 GW_PHASE_CAP_USD=2: models.llm re-reads the USD 10 total and the phase total from disk before every call);
the guard here is an extra. The same remaining amount is also the Llm cap for that run, so a run cannot overshoot; if the model wrapper falls back to mock mid-run the
run is marked not live.
Exit codes: 0 ok, 1 a run failed or was not live, 2 live refused (preconditions), 3 stopped by a cap.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

EVIDENCE = ROOT / "docs" / "evidence"
LEDGER = EVIDENCE / "live-runs.jsonl"
LIVE_DIR = EVIDENCE / "live"
VAR_LOG = ROOT / "var" / "cost-log.jsonl"
CONFIG = ROOT / "config" / "models.yaml"

B_CAP = 2.0
TOTAL_CAP = 10.0
EST_RUN_USD = 0.05  # conservative: the one recorded live run (3 calls) cost 0.0005; ~300k input tokens at gpt-4o-mini rates
LEDGER_KEYS = ("tool_id", "mode", "model", "tokens", "usd", "ts")  # the existing format, in order
META_RE = re.compile(r"<!--\s*live-run:\s*(\{.*\})\s*-->")
EXIT_OK, EXIT_FAILED, EXIT_REFUSED, EXIT_CAP = 0, 1, 2, 3


# ---------------------------------------------------------------- ledger / budget
def read_ledger(path: Path) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    out = []
    for n, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError as e:
            raise SystemExit(f"{path}: line {n} is not JSON ({e.msg}); fix it before spending anything")
    return out


def _usd(e: dict) -> float:
    return float(e.get("usd", e.get("cost_usd", 0.0)) or 0.0)


def spend(entries: list[dict]) -> tuple[float, float]:
    """(whole-file total, B-only subtotal). B lines carry item B1, B2, ..."""
    total = sum(_usd(e) for e in entries)
    b = sum(_usd(e) for e in entries if str(e.get("item", "")).upper().startswith("B"))
    return round(total, 6), round(b, 6)


def b_spent(entries: list[dict], live_dir: Path) -> tuple[float, float]:
    """(total, B subtotal). The tracked ledger has only 6 fields (no item), so B is read from the draft files'
    meta comments (item B*, cost_usd); lines that still carry an item tag count too. The larger value wins."""
    total, b = spend(entries)
    drafts = 0.0
    for p in Path(live_dir).glob("*.md"):
        m = read_meta(p)
        if m and str(m.get("item", "")).upper().startswith("B") and m.get("mode") == "live":
            drafts += float(m.get("cost_usd") or 0)
    return total, round(max(b, drafts), 6)


def check_caps(total: float, b: float, est: float, b_cap: float, total_cap: float,
               engine_left: float | None = None) -> str | None:
    """None if one more run (estimated at `est`) fits; otherwise a clear stop message."""
    if b + est > b_cap + 1e-9:
        return (f"STOP: B subtotal USD {b:.4f} + estimate USD {est:.4f} for the next run would pass the B cap "
                f"USD {b_cap:.2f} (--b-cap).")
    if total + est > total_cap + 1e-9:
        return (f"STOP: total USD {total:.4f} + estimate USD {est:.4f} for the next run would pass the total cap "
                f"USD {total_cap:.2f} (--total-cap; brief hard rule 7).")
    if engine_left is not None and engine_left < est - 1e-9:
        return (f"STOP: the engine night cap has only USD {max(engine_left, 0):.4f} left, below the estimate "
                f"USD {est:.4f} (config/models.yaml night_cap_usd, var/cost-log.jsonl).")
    return None


def engine_night_left(cfg: dict, log: Path) -> float:
    from models.llm import NIGHT_CAP_USD, Llm
    cap = float(cfg.get("night_cap_usd", NIGHT_CAP_USD))
    return cap - Llm(mode="mock", cost_log=log, cap_usd=cap).spent_tonight()


# ---------------------------------------------------------------- model choice
def choose_model(cfg: dict, price_of=None) -> tuple[str, str]:
    """Cheapest configured model by price data, else the config `default` (and say so)."""
    default = cfg.get("default", "openrouter/openai/gpt-4o-mini")
    cands = {default, cfg.get("fallback") or default, *((cfg.get("departments") or {}).values())}
    prices = {}
    for m in cands:
        p = (cfg.get("prices") or {}).get(m)
        if p:
            prices[m] = float(p["input"]) + float(p["output"])
        elif price_of:
            q = price_of(m)
            if q:
                prices[m] = q
    if cands and len(prices) == len(cands):
        best = min(prices, key=prices.get)
        return best, f"cheapest of {len(cands)} configured models by input+output price per token"
    missing = sorted(cands - set(prices))
    return default, ("no price data in the repo for " + ", ".join(missing) +
                     " (config/models.yaml has no prices; litellm's local price map has no OpenRouter entry), "
                     "so the config default is used")


def _litellm_price(model: str):
    import litellm
    d = litellm.model_cost.get(model)
    if d and d.get("input_cost_per_token") is not None and d.get("output_cost_per_token") is not None:
        return float(d["input_cost_per_token"]) + float(d["output_cost_per_token"])
    return None


# ---------------------------------------------------------------- one run
class Capture:
    """Wraps llm.complete to keep (prompt, data, text) for the draft file and the figure check."""

    def __init__(self, llm):
        self.drafts: list[dict] = []
        orig = llm.complete

        def complete(prompt_name, data, department=""):
            text = orig(prompt_name, data, department)
            self.drafts.append({"prompt": prompt_name, "data": data, "text": text})
            return text
        llm.complete = complete  # instance attribute: Engine calls self.llm.complete


def ledger_line(e: dict, item: str, run_id: str) -> dict:
    """Exactly the 6 tracked fields (platform's tests pin them). item and run_id go to the draft file's meta comment."""
    return {k: e.get(k, "" if k in ("tool_id", "mode", "model", "ts") else 0) for k in LEDGER_KEYS}


def run_one(tool_id: str, *, mode: str, model: str, cost_log: Path, allow_usd: float, item: str,
            completion=None, cost_fn=None, discovered=None) -> dict:
    """Run one tool through sign-off. Returns a result dict; never raises for a failed run."""
    from engine.registry import discover
    from engine.runner import Engine
    from engine.store import Store
    from lib.common import unsupported_figures
    from models.llm import Llm
    from tests.demo_run import MAX_GATES, choose

    dept, slug = tool_id.split(".", 1)
    discovered = discovered or discover()
    cost_log = Path(cost_log)
    before = len(read_ledger(cost_log))
    with tempfile.TemporaryDirectory(prefix="gw-live-") as tmp:
        # no prompt_loader: the engine resolves the running tool's prompts.md itself (models.llm, CURRENT_TOOL)
        llm = Llm(mode=mode, cost_log=cost_log, completion=completion, cost_fn=cost_fn)
        llm.cfg = {"default": model, "departments": {}}  # every department uses the chosen model
        llm.cap_usd = llm.spent_total() + max(allow_usd, 0.0)  # this run cannot spend more than allowed
        cap = Capture(llm)
        eng = Engine(Store(Path(tmp) / "engine.db"), llm, {tool_id: discovered[tool_id]})
        started = dt.datetime.now().isoformat(timespec="seconds")
        rid = eng.start(tool_id, {})
        choices: list[list[str]] = []
        used: dict[str, int] = {}
        error = ""
        status = "failed"
        try:
            run = eng.execute(rid)
            while run["status"] == "waiting":
                if len(choices) >= MAX_GATES:
                    raise RuntimeError(f"more than {MAX_GATES} sign-offs")
                so = next(s for s in eng.detail(rid)["signoffs"] if s["answer"] is None)
                choice = choose(so["options"], so["step_id"], tool_id, used)
                choices.append([so["step_id"], choice])
                run = eng.resume(rid, choice)
            status = run["status"]
        except Exception as e:  # class name only: a provider message could carry request details
            error = type(e).__name__
        d = eng.detail(rid)
    checks = [{"step": st["step_id"], "verified": st["verified"], "unsupported_figures": st["unsupported_figures"],
               "retried": st["retried"]} for st in d["steps"] if "verified" in st]  # engine/figure_guard verdicts
    new = read_ledger(cost_log)[before:]
    # the cost log can be shared with other processes writing at the same time (other seats' live calls): keep only
    # this run's own lines, i.e. this tool and this phase (GW_PHASE; untagged lines are phase "")
    new = [e for e in new if e.get("tool_id") == tool_id and (e.get("phase") or "") == Llm.phase()]
    if mode == "live":
        new = [e for e in new if e.get("mode") == "live"]  # a mid-run mock fallback is not spend
    lines = [ledger_line(e, item, rid) for e in new if not e.get("error")]  # failed calls (usd 0) stay out of the tracked file
    draft_rows = []
    for dr in cap.drafts:
        bad = sorted(unsupported_figures(dr["text"], dr["data"]))
        draft_rows.append({**dr, "unsupported": bad})
    unsupported = sorted({f for r in draft_rows for f in r["unsupported"]})
    cost = round(sum(_usd(e) for e in new), 6)
    live_ok = (mode == "live" and not llm.fell_back and not error and status in ("done", "ended")
               and bool(new) and not any(e.get("error") for e in new))
    return {"tool_id": tool_id, "run_id": rid, "mode": mode, "model": model if mode == "live" else "mock",
            "status": status, "error": error, "cost_usd": cost, "date": started, "choices": choices,
            "drafts": draft_rows, "unsupported": unsupported, "ledger_lines": lines, "live_ok": live_ok,
            "checks": checks, "fell_back": bool(llm.fell_back), "findings": len(d["findings"]), "item": item}


# ---------------------------------------------------------------- evidence files
def fence(text: str) -> str:
    ticks = "`" * max(3, max((len(m) for m in re.findall(r"`+", text)), default=0) + 1)
    return f"{ticks}text\n{text}\n{ticks}"


def figure_check_lines(checks) -> list[str]:
    """The engine's figure-check verdict of the run's agent steps (engine/figure_guard.py), in the lines
    scripts/status_report.py reads: `Figure check: clean|unverified`, `unsupported_figures: [..]|none`, plus a detail
    line in the figure_guard shape per agent step. No verdict recorded (older engine) -> says so, never 'clean'."""
    if not checks:
        # the checker (check_live_evidence.py check 4) requires the unsupported_figures marker on every draft,
        # including a run that failed before any agent-step verdict was recorded
        return ["- Figure check: not recorded (no agent-step verdict in the run)",
                "- unsupported_figures: none"]
    bad = sorted({f for c in checks for f in c["unsupported_figures"]})
    ok = all(c["verified"] for c in checks)
    out = [f"- Figure check: {'clean' if ok else 'unverified'}",
           f"- unsupported_figures: {'[' + ', '.join(bad) + ']' if bad else 'none'}"]
    for c in checks:
        out.append(f"- figure_check_detail ({c['step']}): verified={str(c['verified']).lower()} "
                   f"unsupported_figures={json.dumps(c['unsupported_figures'])} retried={str(c['retried']).lower()}")
    return out


def draft_md(r: dict, tag: str = "") -> str:
    meta = {k: r[k] for k in ("tool_id", "run_id", "mode", "model", "status", "error", "cost_usd", "date",
                              "unsupported", "live_ok", "item")}
    meta["tag"] = tag
    meta["calls"] = len(r["drafts"])
    out = [f"<!-- live-run: {json.dumps(meta, sort_keys=True)} -->",
           f"# {r['tool_id']}{' (' + tag + ')' if tag else ''}: agent draft(s)",
           "",
           f"- model: `{r['model']}` ({r['mode']}), run `{r['run_id']}`, started {r['date']} (Europe/Berlin box time)",
           f"- cost: USD {r['cost_usd']:.6f} over {len(r['drafts'])} model call(s); item {r['item']}",
           f"- run status: {r['status']}" + (f" (error class: {r['error']})" if r["error"] else ""),
           "- sign-off answers given: " + (", ".join(f"{s}={c}" for s, c in r["choices"]) or "none"),
           "- unsupported figures (lib.common.unsupported_figures, draft vs the data the model was given): "
           + (", ".join(r["unsupported"]) if r["unsupported"] else "none"),
           *figure_check_lines(r.get("checks")),
           "",
           "Synthetic data only. A model drafted this wording; every figure and date comes from code. "
           "Not a legal or contractual statement.",
           ""]
    for i, dr in enumerate(r["drafts"], 1):
        out += [f"## {i}. prompt `{dr['prompt']}`", "",
                "draft-level figure check (not the engine verdict): " + (", ".join(dr["unsupported"]) if dr["unsupported"] else "none"), "",
                fence(dr["text"]), ""]
    return "\n".join(out)


def read_meta(path: Path) -> dict | None:
    if not path.exists():
        return None
    m = META_RE.search(path.read_text().split("\n", 1)[0])
    return json.loads(m.group(1)) if m else None


def _fmt_unsupported(m: dict) -> str:
    u = m.get("unsupported") or []
    return "none" if not u else ", ".join(u[:12]) + (f" (+{len(u) - 12} more)" if len(u) > 12 else "")


def readme_text(live_dir: Path, tool_ids: list[str]) -> str:
    rows = []
    for tid in tool_ids:
        m = read_meta(live_dir / f"{tid}.md")
        reruns = []
        for p in sorted(live_dir.glob(f"{tid}.*.md")):
            rm = read_meta(p)
            if rm:
                reruns.append(f"{rm.get('tag') or p.stem.rsplit('.', 1)[-1]}: ${rm['cost_usd']:.4f}, "
                              f"unsupported {_fmt_unsupported(rm)}")
        if m:
            run = f"`{m['run_id']}` {m['date']}"
            rows.append(f"| `{tid}` | `{m['model']}` | {m['cost_usd']:.6f} | {_fmt_unsupported(m)} | {run} | "
                        f"{'; '.join(reruns) or '-'} |")
        else:
            rows.append(f"| `{tid}` | - | - | not run | - | {'; '.join(reruns) or '-'} |")
    head = ["# Live runs (brief B1, B2)", "",
            "One run per catalog tool through sign-off, drafts in `<tool-id>.md`, cost lines in "
            "`../live-runs.jsonl` (6 fields; `item` and `run_id` are in each draft's meta comment). Generated by "
            "`scripts/live_all.py`; do not edit by hand. Synthetic data only. "
            "`unsupported figures` = figures in a draft that are not in the data the model was given "
            "(`lib/common.py unsupported_figures`; a numbered-list marker such as `1.` is skipped). The first-run "
            "real-hit / list-marker split and the per-draft verdicts are in `figure-verdicts.md`, appended below.", "",
            "| Tool | Model | Cost USD | Unsupported figures | Run id / date | Re-runs |",
            "| --- | --- | ---: | --- | --- | --- |"]
    text = "\n".join(head + rows) + "\n"
    extra = live_dir / "figure-verdicts.md"  # hand-kept B2 verdict table; survives regeneration
    return text + ("\n" + extra.read_text() if extra.is_file() else "")


# ---------------------------------------------------------------- orchestration
def plan(tool_ids, live_dir: Path, force: bool, tag: str) -> list[tuple[str, str, str]]:
    out = []
    for tid in tool_ids:
        name = f"{tid}.{tag}.md" if tag else f"{tid}.md"
        have = read_meta(live_dir / name)
        if have and have.get("live_ok") and have.get("mode") == "live" and not force:
            out.append((tid, "SKIP", f"live draft exists ({name}); --force to redo"))
        else:
            out.append((tid, "RUN", name))
    return out


def preconditions(env=os.environ) -> str | None:
    """Why a live run is refused, or None. Tests presence only; the key value is never read or shown."""
    if env.get("GW_LIVE") != "1":
        return "live refused: GW_LIVE=1 is not set (live calls wait for the owner's confirmation)."
    if env.get("GW_MOCK") == "1":
        return "live refused: GW_MOCK=1 forces mock; unset it."
    if "OPENROUTER_API_KEY" not in env:
        return "live refused: OPENROUTER_API_KEY is not set in the environment."
    return None


def main(argv=None, *, completion=None, cost_fn=None) -> int:
    """CLI entry. Restores os.environ afterwards (mock mode sets GW_MOCK and a price-map flag)."""
    snap = dict(os.environ)
    try:
        return _main(argv, completion=completion, cost_fn=cost_fn)
    finally:
        os.environ.clear()
        os.environ.update(snap)


def _main(argv=None, *, completion=None, cost_fn=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mock", action="store_true", help="offline mock model; writes only under --out (or a temp dir)")
    ap.add_argument("--out", help="with --mock: evidence root (default: a new temp dir)")
    ap.add_argument("--only", help="run one tool id")
    ap.add_argument("--rerun-tag", dest="tag", default="", help="B2 re-run: keep the first run, write <tool-id>.<tag>.md, item B2")
    ap.add_argument("--item", help="tag for the ledger (default B1, or B2 with --rerun-tag)")
    ap.add_argument("--dry-run", action="store_true", help="list what would run and the current spend; no model, no key read")
    ap.add_argument("--force", action="store_true", help="redo a tool that already has a live draft")
    ap.add_argument("--b-cap", type=float, default=B_CAP)
    ap.add_argument("--total-cap", type=float, default=TOTAL_CAP)
    ap.add_argument("--est-run-usd", type=float, default=EST_RUN_USD, help="per-run cost estimate used by the guard")
    ap.add_argument("--ledger", help="jsonl to read spend from (default: the evidence file; with --mock: <out>/live-runs.jsonl)")
    ap.add_argument("--model", help="override the model (default: cheapest configured, else the config default)")
    a = ap.parse_args(argv)

    import yaml
    from tests.demo_run import catalog_ids
    mode = "mock" if a.mock else "live"
    item = a.item or ("B2" if a.tag else "B1")
    ids = catalog_ids()
    if a.only:
        if a.only not in ids:
            print(f"unknown tool id {a.only!r}; catalog has {len(ids)} tools", file=sys.stderr)
            return EXIT_FAILED
        ids_run = [a.only]
    else:
        ids_run = ids
    cfg = yaml.safe_load(CONFIG.read_text()) or {}

    if mode == "mock":
        os.environ["GW_MOCK"] = "1"
        os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
        root = Path(a.out) if a.out else Path(tempfile.mkdtemp(prefix="gw-live-mock-"))
        live_dir, ledger, cost_log = root / "live", root / "live-runs.jsonl", root / "cost-log.jsonl"
        if a.ledger:
            ledger = Path(a.ledger)
        engine_log = cost_log
    else:
        if a.dry_run:
            os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")  # dry run: no network either
        root = EVIDENCE
        live_dir, ledger, cost_log = LIVE_DIR, Path(a.ledger or LEDGER), VAR_LOG
        engine_log = VAR_LOG
    model, why = (a.model, "--model override") if a.model else choose_model(cfg, _litellm_price)
    entries = read_ledger(ledger)
    total, b = b_spent(entries, live_dir)
    left = engine_night_left(cfg, engine_log)
    todo = plan(ids_run, live_dir, a.force, a.tag)

    print(f"mode: {mode}{' (dry run)' if a.dry_run else ''}   item: {item}   rerun tag: {a.tag or '-'}")
    print(f"model: {model}\n  why: {why}")
    print(f"ledger: {ledger} ({len(entries)} lines)")
    print(f"spend: total USD {total:.6f} of cap {a.total_cap:.2f}; B subtotal USD {b:.6f} of cap {a.b_cap:.2f}; "
          f"per-run estimate USD {a.est_run_usd:.2f}; engine night cap left USD {left:.4f}")
    print(f"evidence dir: {live_dir}")
    for tid, what, note in todo:
        print(f"  {what:4} {tid}  {note}")
    if mode == "live":
        print("live preconditions (GW_LIVE=1, key present) are checked only when a live run starts; "
              "the key is never read or printed here.")
    if a.dry_run:
        return EXIT_OK
    if mode == "live":
        refuse = preconditions()
        if refuse:
            print(refuse, file=sys.stderr)
            return EXIT_REFUSED

    from engine.registry import discover
    discovered = discover()
    live_dir.mkdir(parents=True, exist_ok=True)
    rc = EXIT_OK
    for tid, what, note in todo:
        if what == "SKIP":
            continue
        entries = read_ledger(ledger)
        total, b = b_spent(entries, live_dir)
        left = engine_night_left(cfg, engine_log)
        stop = check_caps(total, b, a.est_run_usd, a.b_cap, a.total_cap, left)
        if stop:
            print(stop, file=sys.stderr)
            print("Nothing further was run. Re-run later; tools with a live draft are skipped.", file=sys.stderr)
            rc = EXIT_CAP
            break
        allow = min(a.b_cap - b, a.total_cap - total, left)
        r = run_one(tid, mode=mode, model=model, cost_log=cost_log, allow_usd=allow, item=item,
                    completion=completion, cost_fn=cost_fn, discovered=discovered)
        with ledger.open("a") as f:
            for ln in r["ledger_lines"]:
                f.write(json.dumps(ln) + "\n")
        (live_dir / f"{tid}.{a.tag}.md" if a.tag else live_dir / f"{tid}.md").write_text(draft_md(r, a.tag))
        flag = "ok" if (r["live_ok"] or mode == "mock") and not r["error"] and r["status"] in ("done", "ended") else "NOT OK"
        print(f"{flag:6} {tid}  status={r['status']}  cost=USD {r['cost_usd']:.6f}  calls={len(r['drafts'])}  "
              f"unsupported={r['unsupported'] or 'none'}" + (f"  error={r['error']}" if r["error"] else ""))
        if flag != "ok":
            rc = rc or EXIT_FAILED
    (live_dir / "README.md").write_text(readme_text(live_dir, ids))
    total, b = b_spent(read_ledger(ledger), live_dir)
    print(f"done. ledger total USD {total:.6f}, B subtotal USD {b:.6f}. README: {live_dir / 'README.md'}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
