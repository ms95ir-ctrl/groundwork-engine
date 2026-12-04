"""LiteLLM wrapper: mock mode (default, deterministic), cost log, hard per-night USD cap.

Mock mode still goes through litellm.completion(mock_response=...), so the whole call
path is exercised with no key. Live mode is opt-in: only GW_LIVE=1 turns it on, even if a key exists.
OPENROUTER_API_KEY is read from the environment at call time only and is passed straight to
LiteLLM: it is never printed, logged or written. The cap is enforced
before every live call; once reached, calls fall back to mock (demo mode) and say so.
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

NIGHT_CAP_USD = 5.0
DEFAULT_COST_LOG = Path(__file__).resolve().parent.parent / "var" / "cost-log.jsonl"  # <repo>/var, gitignored
CONFIG = Path(__file__).resolve().parent.parent / "config" / "models.yaml"

SYSTEM = ("You draft wording for a person to sign off. Use ONLY the figures and dates "
          "in the data given. Never calculate, estimate or invent a number or date.")


# The run loop sets this around each model call so every cost-log line carries the tool id.
CURRENT_TOOL: ContextVar[str] = ContextVar("gw_current_tool", default="")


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
                 cap_usd: float = NIGHT_CAP_USD, completion: Callable | None = None,
                 cost_fn: Callable | None = None, config_path: Path = CONFIG,
                 now: Callable[[], dt.datetime] = dt.datetime.now,
                 prompt_loader: Callable[[str], str | None] | None = None):
        self.mode = mode or ("live" if os.environ.get("GW_LIVE") == "1" else "mock")
        if os.environ.get("GW_MOCK") == "1":  # forced mock: refuses live calls even if a key and GW_LIVE are set
            self.mode = "mock"
        if self.mode not in ("mock", "live"):
            raise ValueError("mode must be mock or live")
        # one place for the log (the owner's live-run approval names var/cost-log.jsonl); GW_COST_LOG overrides
        self.cost_log = Path(cost_log or os.environ.get("GW_COST_LOG") or DEFAULT_COST_LOG)
        self.cap_usd = cap_usd
        self._completion = completion
        self._cost_fn = cost_fn
        self._now = now
        self._lock = threading.Lock()
        self.prompt_loader = prompt_loader
        self.cfg = yaml.safe_load(Path(config_path).read_text()) if Path(config_path).exists() else {}
        self.fell_back = False
        if self.mode == "live":
            print(f"[llm] LIVE mode; cost log: {self.cost_log}; night cap USD {self.cap_usd:.2f}", file=sys.stderr)

    def _report(self, mode: str) -> None:
        print(f"[llm] {mode} call done; running total tonight USD {self.spent_tonight():.4f} "
              f"of {self.cap_usd:.2f}", file=sys.stderr)

    # ---- cost log -------------------------------------------------------
    def _entries(self) -> list[dict]:
        if not self.cost_log.exists():
            return []
        return [json.loads(l) for l in self.cost_log.read_text().splitlines() if l.strip()]

    def spent_tonight(self) -> float:
        n = night_id(self._now())
        return round(sum(e.get("usd", e.get("cost_usd", 0.0)) for e in self._entries() if e["night"] == n), 6)

    def total_cost(self) -> float:
        return round(sum(e.get("usd", e.get("cost_usd", 0.0)) for e in self._entries()), 6)

    def _log(self, **e) -> None:
        self.cost_log.parent.mkdir(parents=True, exist_ok=True)
        e.setdefault("tool_id", CURRENT_TOOL.get())
        e["night"] = night_id(self._now())
        e["ts"] = self._now().isoformat(timespec="seconds")
        with self.cost_log.open("a") as f:
            f.write(json.dumps(e, sort_keys=True) + "\n")

    # ---- calls ----------------------------------------------------------
    def model_for(self, department: str) -> str:
        return (self.cfg.get("departments") or {}).get(department) or self.cfg.get("default", "openrouter/openai/gpt-4o-mini")

    def _messages(self, prompt_name: str, data: Any) -> list[dict]:
        prompt = (self.prompt_loader(prompt_name) if self.prompt_loader else None) or f"Task: {prompt_name}."
        return [{"role": "system", "content": SYSTEM},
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

    def _mock(self, prompt_name: str, data: Any, department: str) -> str:
        text = mock_text(prompt_name, data)
        resp = self._comp()(model="gpt-4o-mini", messages=self._messages(prompt_name, data), mock_response=text)
        out = resp.choices[0].message.content
        self._log(prompt=prompt_name, department=department, model="mock", mode="mock", usd=0.0, **self._tokens(resp))
        return out

    def complete(self, prompt_name: str, data: Any, department: str = "") -> str:
        with self._lock:
            if os.environ.get("GW_MOCK") == "1":  # checked per call too, so it can't be bypassed later
                self.mode = "mock"
            if self.mode == "mock":
                out = self._mock(prompt_name, data, department)
                self._report("mock")
                return out
            if self.spent_tonight() >= self.cap_usd:
                self.fell_back = True
                out = self._mock(prompt_name, data, department)  # demo mode after the cap
                self._report("mock (cap reached)")
                return out
            key = os.environ.get("OPENROUTER_API_KEY")  # read at call time; never printed or logged
            if not key and self._completion is None:
                self.fell_back = True
                out = self._mock(prompt_name, data, department)
                self._report("mock (no key)")
                return out
            model = self.model_for(department)
            kw = {"api_key": key} if key else {}
            try:
                resp = self._comp()(model=model, messages=self._messages(prompt_name, data), **kw)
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
