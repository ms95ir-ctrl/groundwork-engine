"""Helpers shared by the three site-gate tools (JSON-safe results, the draft-figures guard)."""
from __future__ import annotations

import json
import re
from collections import OrderedDict
from decimal import Decimal

from _load import load  # noqa: F401  (re-exported)


def jsonable(x):
    if isinstance(x, Decimal):
        return int(x) if x == x.to_integral() else str(x)
    if isinstance(x, (dict, OrderedDict)):
        return {str(k): jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jsonable(v) for v in x]
    if isinstance(x, set):
        return sorted(jsonable(v) for v in x)
    return x


_NUM = re.compile(r"\d[\d,]*\.?\d*")


def numbers_in(text: str) -> set[str]:
    out = set()
    for m in _NUM.findall(text):
        m = m.rstrip(".,")
        out.add(m)
        out.add(m.replace(",", ""))
    return out


def figures_not_in_data(draft: str, data) -> list[str]:
    """Numbers that appear in the agent's draft but not in the code result it was given."""
    allowed = numbers_in(json.dumps(data, ensure_ascii=False, default=str))
    # decimals written as 12.40 vs 12.4: also allow normalised forms
    norm = set()
    for a in allowed:
        try:
            d = Decimal(a)
            norm.add(str(d.normalize()))
            norm.add(format(d.normalize(), "f"))
        except Exception:
            pass
    allowed |= norm
    bad = []
    for n in numbers_in(draft):
        if n in allowed:
            continue
        try:
            if format(Decimal(n).normalize(), "f") in allowed:
                continue
        except Exception:
            pass
        bad.append(n)
    return sorted(set(bad))


def guarded_draft(ctx, prompt_name: str, data):
    """Agent step body: the model may only quote data it is given; extra figures raise a high finding."""
    from engine.contract import Finding
    text = ctx.llm(prompt_name, data)
    bad = figures_not_in_data(text, data)
    if bad:
        ctx.finding(Finding("high", "Draft contains figures not in the code result", ", ".join(bad)))
    return text
