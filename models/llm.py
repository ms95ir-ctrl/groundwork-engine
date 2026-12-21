"""LiteLLM wrapper: mock mode (default, deterministic), cost log, hard TOTAL USD cap (owner brief 4 Dec: USD 10 for the whole run).

Mock mode still goes through litellm.completion(mock_response=...), so the whole call
path is exercised with no key. Live mode is opt-in: only GW_LIVE=1 turns it on, even if a key exists.
OPENROUTER_API_KEY is read from the environment at call time only and is passed straight to
LiteLLM: it is never printed, logged or written. The cap is enforced
before every live call; once reached, calls fall back to mock (demo mode) and say so.

Spend for the cap (spent_total) = the sum of usd over mode=live lines in the tracked evidence file
docs/evidence/live-runs.jsonl plus this Llm's cost log (var/cost-log.jsonl or GW_COST_LOG),
with a line present in both files counted once (key ts, tool_id, tokens, usd), so a fresh process or a fresh
clone cannot reset it.

Per-phase stop (optional, on top of the total): GW_PHASE=<name> tags every cost-log line with that
phase, and GW_PHASE_CAP_USD=<usd> refuses further live calls (mock fallback) once the live usd of
lines tagged with that phase reaches the phase cap. The phase total is re-read from the cost log
before every live call, so a script that starts one process per tool cannot reset it.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import threading
from contextvars import ContextVar
from pathlib import Path
from typing import Any, Callable

import yaml

TOTAL_CAP_USD = 10.0  # hard ceiling for the whole run (all tools, all days); config may only lower it
NIGHT_CAP_USD = TOTAL_CAP_USD  # old name, kept for importers
TRACKED_EVIDENCE = Path(__file__).resolve().parent.parent / "docs" / "evidence" / "live-runs.jsonl"
DEFAULT_COST_LOG = Path(__file__).resolve().parent.parent / "var" / "cost-log.jsonl"  # <repo>/var, gitignored
CONFIG = Path(__file__).resolve().parent.parent / "config" / "models.yaml"

SYSTEM = ("You draft wording for a person to sign off. Use ONLY the figures and dates "
          "in the data given. Never calculate, estimate or invent a number or date.")


# The run loop sets this around each model call so every cost-log line carries the tool id.
TOOLS_ROOT = Path(__file__).resolve().parent.parent / "tools"
CURRENT_TOOL: ContextVar[str] = ContextVar("gw_current_tool", default="")
# Engine.execute sets this so a live→mock fallback can emit a run event (docs/api/llm-mode.md).
ON_LIVE_FALLBACK: ContextVar[Callable[[str], None] | None] = ContextVar("gw_on_live_fallback", default=None)


class BudgetExceeded(RuntimeError):
    pass


def night_id(now: dt.datetime | None = None) -> str:
    """A 'night' runs noon to noon, so 02:00 and 23:00 belong to different dates."""
    now = now or dt.datetime.now()
    return (now - dt.timedelta(hours=12)).date().isoformat()


def mock_text(prompt_name: str, data: Any) -> str:
    """Deterministic draft that quotes only the data it was given."""
    body = json.dumps(data, sort_keys=True, default=str, ensure_ascii=False)
    return f"[mock draft: {prompt_name}] Based on the supplied data only: {body}"


class Llm:
    def __init__(self, mode: str | None = None, cost_log: str | Path | None = None,
                 cap_usd: float | None = None, completion: Callable | None = None,
                 cost_fn: Callable | None = None, config_path: Path = CONFIG,
                 now: Callable[[], dt.datetime] = dt.datetime.now,
                 prompt_loader: Callable[[str], str | None] | None = None,
                 evidence_log: str | Path | None = TRACKED_EVIDENCE):
        self.mode = mode or ("live" if os.environ.get("GW_LIVE") == "1" else "mock")
        if os.environ.get("GW_MOCK") == "1":  # forced mock: refuses live calls even if a key and GW_LIVE are set
            self.mode = "mock"
        if self.mode not in ("mock", "live"):
            raise ValueError("mode must be mock or live")
        # one place for the log (the owner's live-run approval names var/cost-log.jsonl); GW_COST_LOG overrides
        self.cost_log = Path(cost_log or os.environ.get("GW_COST_LOG") or DEFAULT_COST_LOG)
        self.evidence_log = Path(evidence_log) if evidence_log else None
        self._completion = completion
        self._cost_fn = cost_fn
        self._now = now
        self._lock = threading.Lock()
        self.prompt_loader = prompt_loader
        self.cfg = yaml.safe_load(Path(config_path).read_text()) if Path(config_path).exists() else {}
        cfg_cap = self.cfg.get("total_cap_usd")
        default_cap = min(float(cfg_cap), TOTAL_CAP_USD) if cfg_cap is not None else TOTAL_CAP_USD
        self.cap_usd = float(cap_usd) if cap_usd is not None else default_cap
        self.fell_back = False
        if self.mode == "live":
            print(f"[llm] LIVE mode; cost log: {self.cost_log}; total cap USD {self.cap_usd:.2f} "
                  f"(spent so far USD {self.spent_total():.4f})", file=sys.stderr)

    def _report(self, mode: str) -> None:
        try:  # a closed stderr (e.g. a dropped pipe) must never turn a finished, billed call into an error
            print(f"[llm] {mode} call done; running total tonight USD {self.spent_tonight():.4f}; "
                  f"total spent USD {self.spent_total():.4f} of {self.cap_usd:.2f}", file=sys.stderr)
        except (OSError, ValueError):
            pass

    def _notify_live_fallback(self, reason: str) -> None:
        """Tell the run loop that a live call fell back to mock. Reasons: cap reached, phase cap reached, no key."""
        hook = ON_LIVE_FALLBACK.get()
        if hook is not None:
            hook(reason)

    # ---- cost log -------------------------------------------------------
    def _entries(self) -> list[dict]:
        if not self.cost_log.exists():
            return []
        return [json.loads(l) for l in self.cost_log.read_text().splitlines() if l.strip()]

    def spent_tonight(self) -> float:
        n = night_id(self._now())
        return round(sum(self._usd(e) for e in self._entries()
                         if e.get("night") == n and e.get("mode") == "live"), 6)  # mock lines never count

    @staticmethod
    def _read_jsonl(path: Path | None) -> list[dict]:
        if path is None or not path.is_file():
            return []
        out = []
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if isinstance(d, dict):
                out.append(d)
        return out

    @staticmethod
    def _usd(e: dict) -> float:
        try:
            return float(e.get("usd", e.get("cost_usd", 0.0)) or 0.0)
        except (TypeError, ValueError):
            return 0.0

    def spent_total(self) -> float:
        """Live spend that counts against the cap: tracked evidence + cost log, mode=live lines only.

        The evidence file is a reduced copy of cost-log lines, so a call can appear in both. Lines are
        keyed by (ts, tool_id, tokens, usd); for each key the larger of the two files' counts is used,
        so a copied line counts once while distinct calls inside one append-only file all count.
        """
        from collections import Counter

        def counts(path):
            c = Counter()
            for e in self._read_jsonl(path):
                if e.get("mode") == "live":
                    usd = self._usd(e)
                    c[(e.get("ts"), e.get("tool_id"), e.get("tokens"), round(usd, 10))] += 1
            return c

        ev, log = counts(self.evidence_log), counts(self.cost_log)
        if self.evidence_log is not None and self.cost_log.resolve() == self.evidence_log.resolve():
            ev = Counter()
        total = sum(k[3] * max(ev.get(k, 0), log.get(k, 0)) for k in set(ev) | set(log))
        return round(total, 6)

    @staticmethod
    def phase() -> str:
        return os.environ.get("GW_PHASE", "").strip()

    @staticmethod
    def phase_cap() -> float | None:
        raw = os.environ.get("GW_PHASE_CAP_USD", "").strip()
        if not raw:
            return None
        try:
            return float(raw)
        except ValueError:
            return 0.0  # unparsable cap: refuse live rather than run uncapped

    def spent_phase(self, phase: str | None = None) -> float:
        """Live usd in the cost log for one phase (default: GW_PHASE; untagged lines are phase '')."""
        name = self.phase() if phase is None else phase
        return round(sum(self._usd(e) for e in self._read_jsonl(self.cost_log)
                         if e.get("mode") == "live" and (e.get("phase") or "") == name), 6)

    def total_cost(self) -> float:
        """Live usd in this cost log (mock lines, which are written with mode "mock", never count)."""
        return round(sum(self._usd(e) for e in self._entries() if e.get("mode") == "live"), 6)

    def _log(self, **e) -> None:
        self.cost_log.parent.mkdir(parents=True, exist_ok=True)
        e.setdefault("tool_id", CURRENT_TOOL.get())
        e["night"] = night_id(self._now())
        if self.phase():
            e.setdefault("phase", self.phase())
        e["ts"] = self._now().isoformat(timespec="seconds")
        with self.cost_log.open("a") as f:
            f.write(json.dumps(e, sort_keys=True) + "\n")

    # ---- calls ----------------------------------------------------------
    def model_for(self, department: str) -> str:
        return (self.cfg.get("departments") or {}).get(department) or self.cfg.get("default", "openrouter/openai/gpt-4o-mini")

    @staticmethod
    def _tool_prompt_loader():
        """Prompt loader of the tool being run (CURRENT_TOOL, set by the run loop): tools/<dept>/<slug>/prompts.md.
        Used when no loader was passed, so the served app (Llm() with no arguments) still sends the tool's prompt."""
        tid = CURRENT_TOOL.get()
        if "." not in tid:
            return None
        dept, slug = tid.split(".", 1)
        d = TOOLS_ROOT / dept / slug
        if not d.is_dir() or ".." in tid or "/" in tid:
            return None
        from engine.registry import prompt_loader_for  # lazy: engine imports models.llm
        return prompt_loader_for(d)

    def _messages(self, prompt_name: str, data: Any, system: str | None = None) -> list[dict]:
        loader = self.prompt_loader or self._tool_prompt_loader()
        prompt = (loader(prompt_name) if loader else None) or f"Task: {prompt_name}."
        sys_text = f"{system}\n\n{SYSTEM}" if system else SYSTEM  # a role prompt never drops the figure rule
        return [{"role": "system", "content": sys_text},
                {"role": "user", "content": f"{prompt}\n\nDATA:\n{json.dumps(data, sort_keys=True, default=str)}"}]

    def _comp(self):
        if self._completion is None:
            import litellm
            return litellm.completion
        return self._completion

    @staticmethod
    def _tokens(resp) -> dict:
        u = getattr(resp, "usage", None)
        g = lambda k: int(getattr(u, k, 0) or 0) if u is not None else 0
        return {"prompt_tokens": g("prompt_tokens"), "completion_tokens": g("completion_tokens"),
                "tokens": g("total_tokens") or g("prompt_tokens") + g("completion_tokens")}

    def _mock(self, prompt_name: str, data: Any, department: str, system: str | None = None) -> str:
        text = mock_text(prompt_name, data)
        resp = self._comp()(model="gpt-4o-mini", messages=self._messages(prompt_name, data, system), mock_response=text)
        out = resp.choices[0].message.content
        self._log(prompt=prompt_name, department=department, model="mock", mode="mock", usd=0.0, **self._tokens(resp))
        return out

    def complete(self, prompt_name: str, data: Any, department: str = "", system: str | None = None) -> str:
        """One model call. `system` (optional) is a role prompt placed before the fixed figure rule (SYSTEM)."""
        with self._lock:
            if os.environ.get("GW_MOCK") == "1":  # checked per call too, so it can't be bypassed later
                self.mode = "mock"
            if self.mode == "mock":
                out = self._mock(prompt_name, data, department, system)
                self._report("mock")
                return out
            if self.spent_total() >= self.cap_usd:  # total, re-read from disk before every live call
                self.fell_back = True
                out = self._mock(prompt_name, data, department, system)  # demo mode after the cap
                self._notify_live_fallback("cap reached")
                self._report("mock (cap reached)")
                return out
            pcap = self.phase_cap()
            if pcap is not None and self.spent_phase() >= pcap:
                self.fell_back = True
                out = self._mock(prompt_name, data, department, system)
                self._notify_live_fallback("phase cap reached")
                self._report(f"mock (phase cap reached: {self.phase() or 'untagged'} USD {pcap:.2f})")
                return out
            key = os.environ.get("OPENROUTER_API_KEY")  # read at call time; never printed or logged
            if not key and self._completion is None:
                self.fell_back = True
                out = self._mock(prompt_name, data, department, system)
                self._notify_live_fallback("no key")
                self._report("mock (no key)")
                return out
            model = self.model_for(department)
            kw = {"api_key": key} if key else {}
            try:
                resp = self._comp()(model=model, messages=self._messages(prompt_name, data, system), **kw)
            except Exception as e:  # keep propagating (a test pins it), but leave a line: usd 0, class name only
                self._log(prompt=prompt_name, department=department, model=model, mode="live", usd=0.0,
                          tokens=0, error=type(e).__name__)
                self._report("live (failed: " + type(e).__name__ + ")")
                raise
            if self._cost_fn:
                cost = float(self._cost_fn(resp))
            else:
                import litellm
                cost = float(litellm.completion_cost(completion_response=resp) or 0.0)
            self._log(prompt=prompt_name, department=department, model=model, mode="live", usd=cost, **self._tokens(resp))
            self._report("live")
            return resp.choices[0].message.content
