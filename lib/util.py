"""Shared helpers for the ported schedule-engine modules (lib/update.py, lib/checks.py).

Ported from util.js in the earlier JS tools (blob 9a33155e20792c6c3caf9b8198130d5382a90c7d,
read-only). Models and results are plain dicts/lists that keep the JS key names (dataDate, byCode, defCal ...),
so JSON exported from the JS engine can be fed straight in.

JavaScript semantics that matter for identical figures are reproduced here, not left to Python defaults:
  - Math.round rounds halves toward +infinity (js_round); Python round() is banker's rounding.
  - Number -> string has no ".0" (js_str): JS prints 5 where Python prints 5.0.
  - Math.max / Math.min return NaN if any argument is NaN (js_max / js_min); Python returns an operand.
  - null coerces to 0 in relational comparisons (n), undefined/NaN compare false.
  - String.prototype.trim also strips U+FEFF, and not U+0085 or U+001C-001F (js_trim).
  - parseFloat takes the longest numeric prefix and gives NaN, never an error (parse_float).
  - Dates are day numbers since 1970-01-01 UTC; to_iso follows Date.toISOString for any year.

lib/xer.py and lib/cpm.py are Programme's. to_iso and pd prefer those ports; fallbacks here match the JS if they are absent.
"""
from __future__ import annotations

import math
import re
from functools import cmp_to_key
from typing import Any

INF = float("inf")
NAN = float("nan")

_JS_WS = "\t\n\u000b\u000c\r \u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"


def js_trim(s: str) -> str:
    return s.strip(_JS_WS)


def n(x):
    """JS numeric coercion for comparisons: null -> 0, bool -> int; everything else unchanged."""
    if x is None:
        return 0
    return int(x) if isinstance(x, bool) else x


def lt(a, b): return n(a) < n(b)
def le(a, b): return n(a) <= n(b)
def gt(a, b): return n(a) > n(b)
def ge(a, b): return n(a) >= n(b)


def is_finite(x) -> bool:
    """JS isFinite(x) for numbers and null (isFinite(null) is true)."""
    x = n(x)
    return isinstance(x, (int, float)) and math.isfinite(x)


def truthy(x) -> bool:
    """JS truthiness for the value kinds the engine uses."""
    if x is None or x == "" or x is False:
        return False
    if isinstance(x, float) and math.isnan(x):
        return False
    if isinstance(x, (int, float)) and x == 0:
        return False
    return True


def js_or(a, b):
    return a if truthy(a) else b


def js_round(x):
    """Math.round: halves round toward +infinity. NaN and infinities pass through."""
    if isinstance(x, float) and not math.isfinite(x):
        return x
    return math.floor(x + 0.5)


def js_max(*xs):
    xs = [n(x) for x in xs]
    if any(isinstance(x, float) and math.isnan(x) for x in xs):
        return NAN
    return max(xs)


def js_min(*xs):
    xs = [n(x) for x in xs]
    if any(isinstance(x, float) and math.isnan(x) for x in xs):
        return NAN
    return min(xs)


def js_str(x) -> str:
    """String(x) / template literal for numbers, null, booleans and strings."""
    if x is None:
        return "null"
    if x is True:
        return "true"
    if x is False:
        return "false"
    if isinstance(x, int):
        return str(x)
    if isinstance(x, float):
        if math.isnan(x):
            return "NaN"
        if math.isinf(x):
            return "Infinity" if x > 0 else "-Infinity"
        if x == int(x) and abs(x) < 1e21:
            return str(int(x))
        r = repr(x)
        a = abs(x)
        if 1e-6 <= a < 1e21 and "e" in r:
            from decimal import Decimal
            return format(Decimal(r), "f")
        if "e" in r:
            m, e = r.split("e")
            return f"{m}e{'-' if e[0] == '-' else '+'}{int(e[1:])}"
        return r
    return str(x)


def parse_float(s):
    """JS parseFloat: leading whitespace, longest numeric prefix, else NaN."""
    s = ("undefined" if s is None else str(s)).lstrip(_JS_WS)
    m = re.match(r"[+-]?(?:Infinity|(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)", s)
    if not m:
        return NAN
    t = m.group(0)
    return float(t.replace("Infinity", "inf"))


def to_number(x):
    """JS unary plus on the value kinds the parameters use."""
    if x is None:
        return 0
    if isinstance(x, bool):
        return int(x)
    if isinstance(x, (int, float)):
        return x
    s = js_trim(str(x))
    if s == "":
        return 0
    try:
        return float(s) if re.fullmatch(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?|[+-]?Infinity", s) else NAN
    except ValueError:
        return NAN


def js_cmp_str(a: str, b: str) -> int:
    """a < b as JS compares strings: by UTF-16 code unit."""
    x, y = a.encode("utf-16-be"), b.encode("utf-16-be")
    return -1 if x < y else (1 if x > y else 0)


def sort_cmp(items, cmp):
    """Array.prototype.sort with a numeric comparator (stable; NaN counts as equal)."""
    def wrapped(a, b):
        v = cmp(a, b)
        return 0 if (isinstance(v, float) and math.isnan(v)) else v
    return sorted(items, key=cmp_to_key(wrapped))


def at(seq, i):
    """seq[i] with JS out-of-range semantics (undefined -> None)."""
    try:
        return seq[i] if i >= 0 else None
    except (IndexError, TypeError):
        return None


# ---- dates ---------------------------------------------------------------------------------------------
def _civil_from_days(z: int):
    z += 719468
    era = z // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    y = yoe + era * 400
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    d = doy - (153 * mp + 2) // 5 + 1
    m = mp + 3 if mp < 10 else mp - 9
    return (y + 1 if m <= 2 else y), m, d


def _days_from_civil(y: int, m: int, d: int) -> int:
    y -= m <= 2
    era = y // 400
    yoe = y - era * 400
    doy = (153 * (m + (-3 if m > 2 else 9)) + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


def _to_iso_fallback(d) -> str:
    """new Date(d * 86400000).toISOString().slice(0, 10), incl. expanded years (+275760-09-13)."""
    ms = math.trunc(d * 86400000)
    if abs(ms) > 8.64e15:
        raise ValueError("Invalid time value")  # JS: RangeError
    y, m, dd = _civil_from_days(ms // 86400000)
    ys = f"{y:04d}" if 0 <= y <= 9999 else f"{'+' if y > 0 else '-'}{abs(y):06d}"
    return f"{ys}-{m:02d}-{dd:02d}"


_MON = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12}


def _pd_fallback(s):
    """xer.js pd: 'YYYY-MM-DD...', 'D-Mon-YY[YY]' or 'D.M.YYYY...' to a day number, else None."""
    if s is None:
        return None
    s = js_trim(str(s))
    m = re.match(r"(\d{4})-(\d\d)-(\d\d)", s, re.A)
    if m:
        return _days_from_civil(int(m[1]), int(m[2]), int(m[3]))
    m = re.match(r"(\d{1,2})-([A-Za-z]{3})-(\d{2,4})", s, re.A)
    if m and m[2].lower() in _MON:
        y = int(m[3])
        if y < 100:
            y += 2000
        return _days_from_civil(y, _MON[m[2].lower()], int(m[1]))
    m = re.match(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", s, re.A)
    if m:
        return _days_from_civil(int(m[3]), int(m[2]), int(m[1]))
    return None


try:  # Platform's port, when it lands
    from lib.xer import pd, to_iso  # type: ignore
except ImportError:
    pd, to_iso = _pd_fallback, _to_iso_fallback


def iso(d):
    return None if d is None or not is_finite(d) else to_iso(d)


# ---- util.js -------------------------------------------------------------------------------------------
def pct(a, b):
    return js_round(a / b * 1000) / 10 if truthy(b) else 0


def r1(x):
    return js_round(x * 10) / 10


def finding(code, params, text):
    return {"code": code, "params": params or {}, "text": text}


def param(key, type_, value, label_code, text, why_code, why_params, why_text, source=None, options=None):
    p = {"key": key, "type": type_, "value": value, "labelCode": label_code, "text": text,
         "why": {"code": why_code, "params": why_params or {}, "text": why_text}, "source": source or "default"}
    if options is not None:  # JS: an empty array is truthy, so options: [] is kept
        p["options"] = options
    return p


def col(key, label, type_=None):
    return {"key": key, "labelCode": "col." + key, "label": label, "type": type_ or "text"}


def kpi(id_, label, value, unit=None, status=None):
    k = {"id": id_, "labelCode": "kpi." + id_, "label": label, "value": value, "unit": unit or ""}
    if status:
        k["status"] = status
    return k


def lim(a, n_):
    return a[:n_] if len(a) > n_ else a


def act_row(m, res, i, extra=None):
    a = m["acts"][i]
    r = {"id": a["code"], "_id": a["code"], "name": a["name"], "wbs": a.get("wbs") or "",
         "start": iso(at(res["es"], i)), "finish": iso(at(res["ef"], i))}
    tf = res.get("tf")
    if tf and is_finite(at(tf, i)) and at(tf, i) is not None:
        r["float"] = tf[i]
    r.update(extra or {})
    return r


ACT_COLS = [col("id", "Activity", "id"), col("name", "Name"), col("wbs", "WBS"), col("start", "Start", "date"),
            col("finish", "Finish", "date"), col("float", "Total float (wd)", "num")]
DISCLAIMER_P6 = {"code": "disc.p6", "text": "Dates are recalculated by the engine and can differ from P6 in edge cases."}


def cpm_fn(*names):
    """Platform's lib.cpm function by name; accepts the JS camelCase or snake_case spelling."""
    import importlib
    mod = importlib.import_module("lib.cpm")
    for nm in names:
        if hasattr(mod, nm):
            return getattr(mod, nm)
    raise AttributeError(f"lib.cpm has none of {names}")
