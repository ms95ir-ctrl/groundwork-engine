"""Shared helpers for the contracts and planner tools (change-claims seat); lives in lib/ since 3 Dec.

No model calls here. Pure helpers: money format, date format, figure check,
module loader (tool directories have hyphens, so they are loaded by path),
and a tiny demo runner used only until the engine run loop is wired.
"""
from __future__ import annotations

import importlib.util
import json
import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parents[1] / "tools" / "contracts"  # contracts tool dirs (hyphenated, loaded by path)
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]

AID_NOT_LEGAL = ("This is an aid for a person to decide. It is not a legal determination, "
                 "not a finding of entitlement and not a finding that anything is time-barred.")
EXAMPLE_DATES = ("Example dates: every date in this output is a synthetic example date from the "
                 "fictional demo project (March 2026 demo), not a real event.")
LEGAL_SOURCES = ("Contract and method content is a researched summary of public sources, not law. "
                 "The paid NEC4, FIDIC, JCT and VOB/B (Beuth/DIN) texts and AACE 29R-03 were not bought.")


def load(tool_dir: str, module: str):
    """Load tools/contracts/<tool_dir>/<module>.py by path."""
    p = HERE / tool_dir / f"{module}.py"
    spec = importlib.util.spec_from_file_location(f"contracts_{tool_dir.replace('-', '_')}_{module}", p)
    m = importlib.util.module_from_spec(spec)
    import sys
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


def q2(d: Decimal) -> Decimal:
    return d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def money(d: Decimal) -> str:
    return f"{q2(d):,.2f}"


def long_date(d: date) -> str:
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def parse_iso(s) -> date | None:
    try:
        return date.fromisoformat(str(s).strip())
    except (ValueError, TypeError):
        return None


# ISO date, optional time and zone. The time must be consumed: event ts values are
# '2026-12-05T06:21:04.489Z', and a leftover ':04' was read as NUMBER 4, which then
# supported 'EUR 4' whenever a timestamp's minute or second was 04.
_ISO = re.compile(
    r"\b(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})?)?\b",
    re.I)
# Long English month names, optional dot after the day (as _SHORT already allows):
# '31 October 2026', '1. October 2026' -> 2026-10-31. Must run before list-marker strip.
_LONG = re.compile(r"\b(\d{1,2})\.?\s+(%s)\s+(\d{4})\b" % "|".join(MONTHS))
_DE_DATE = re.compile(r"(?<![\w.\-/])(\d{1,2})\.(\d{1,2})\.(\d{4})(?![\w\-]|\.\d)")
# Short month names (EN Jan..Dec incl. Sept; DE Jan, Feb, Mär/Mrz, Apr, Mai, Jun, Jul, Aug, Sep, Okt, Nov, Dez),
# optional dot after the day and after the month: '31 Oct 2026', '31. Okt. 2026' -> 2026-10-31. Longer first (Sept).
_SHORT_MONTH = {"jan": 1, "feb": 2, "mar": 3, "mär": 3, "mrz": 3, "apr": 4, "may": 5, "mai": 5, "jun": 6, "jul": 7,
                "aug": 8, "sep": 9, "sept": 9, "oct": 10, "okt": 10, "nov": 11, "dec": 12, "dez": 12}
_SHORT = re.compile(r"(?<![\w.\-/])(\d{1,2})\.?\s+(" + "|".join(sorted(_SHORT_MONTH, key=len, reverse=True))
                    + r")\.?\s+(\d{4})(?![\w\-]|[.,]\d)", re.I)
_CUR_WORD = r"(?:EUR|USD|GBP|euros?|€|\$|£)"
# Space thousands: regular / NBSP / figure / thin / narrow-NBSP + exactly 3 digits ('12 000', '12 000 000').
_SPACE = "[ \u00A0\u2007\u2009\u202F]"
_SPACE_THOUSANDS = re.compile(r"(?<![\w.\-/])(-?)(\d{1,3}(?:" + _SPACE + r"\d{3})+)(?![\w\-]|[.,]\d)")
# Scaled money (k=1e3, m/Mio=1e6, Mrd=1e9) next to a currency. '2.5m' = 2,500,000; a bare 2.5 is not supported (strict).
# Joined (no space): 'EUR 2.5m', '€1.2k', '2.5m EUR'. Spaced k/Mio/Mrd: 'EUR 2.5 Mio', '1.2 k EUR'.
# Spaced 'm' scales only when the currency FOLLOWS ('2.5 m EUR'); 'EUR 12 m' (currency before, space, m) stays 12:
# money, not metres, not millions (earlier unit rule). 'EUR 2.5 M' (currency before, space, capital M) stays 2.5,
# same rule. bn and billion are not multipliers: 'EUR 2.5 bn' and 'EUR 2.5 billion' stay 2.5.
# m3/mm/kg do not match (word boundary after m/k).
_SCALE_JOINED = re.compile(
    r"(?:(" + _CUR_WORD + r")\s*)?(?<![\w.\-/])(-?)(\d+(?:[.,]\d+)*)(Mio|Mrd|[mMkK])\b(?:\s*(" + _CUR_WORD + r"))?",
    re.I)
_SCALE_SPACED = re.compile(
    r"(?:(" + _CUR_WORD + r")\s*)?(?<![\w.\-/])(-?)(\d+(?:[.,]\d+)*)\s+(Mio|Mrd|[kK])\b(?:\s*(" + _CUR_WORD + r"))?",
    re.I)
_SCALE_M_AFTER = re.compile(
    r"(?<![\w.\-/])(-?)(\d+(?:[.,]\d+)*)\s+[mM]\b\s*(" + _CUR_WORD + r")", re.I)
_SCALE_MUL = {"k": Decimal(1000), "m": Decimal(1_000_000), "mio": Decimal(1_000_000), "mrd": Decimal(1_000_000_000)}
_NUMTOK = re.compile(r"(?<![\w.\-/])(-?)(\d+(?:[.,]\d+)*)(?![\w\-])")
_PCT_AFTER = re.compile(r"\s?(?:%|percent\b|per cent\b|Prozent\b)", re.I)
_CENTS_AFTER = re.compile(r"\s?(?:cents?\b|ct\b)", re.I)
_CUR_AFTER = re.compile(r"\s?(?:EUR\b|€|euros?\b|USD\b|GBP\b|£)", re.I)
_CUR_BEFORE = re.compile(r"(?:EUR|€|USD|\$|GBP|£)\s?$", re.I)
# A counter or unit word sitting next to a space-grouped number makes it a COUNT, never money.
_COUNT_NEAR_AFTER = re.compile(
    r"^\s*(?:pcs|items?|Stk|count|nos|days?|weeks?|months?|years?|hours?|hrs?|minutes?|mins?|"
    r"m2|m²|m3|m³|km|mm|cm|m|tonnes?|tons?|t|kg|litres?|liters?|l|application|step|page|line|row|clause|section|figure|table|appendix|sheet|drawing|revision|rev|version|issue|phase|stage|no|nr|number)\b", re.I)
_COUNT_NEAR_BEFORE = re.compile(
    r"(?:pcs|items?|Stk|count|nos|application|step|page|item|line|row|clause|section|figure|table|"
    r"appendix|sheet|drawing|revision|rev|version|issue|phase|stage|no|nr|number)\.?\s*$", re.I)

_LIST_MARKER = re.compile(r"(?m)^([ \t]*)\(?\d+[.)](?=\s)")

# Figure kinds. A draft figure is supported only by a source figure of a compatible kind (FIGURE RULES below).
PERCENT, MONEY, DATE, NUMBER = "percent", "money", "date", "number"
COUNT = "count"   # a source number from a count/identifier field: supports a plain number only, never money


def _iso(y: int, m: int, d: int) -> str | None:
    try:
        return date(y, m, d).isoformat()
    except ValueError:
        return None


def _plain_value(raw: str) -> list[str]:
    """Separator rules for one numeric token (no sign). Returns one canonical value, or several for a comma list.

    - '.' and ',' both present: the LAST one is the decimal separator, the other groups thousands
      (1,234.56 and 1.234,56 both give 1234.56; 59.892,75 gives 59892.75).
    - only ',': groups of exactly three digits after each comma = English thousands (1,234 -> 1234;
      1,234,567 -> 1234567); one comma followed by 1, 2 or 4+ digits = German decimal (12,4 -> 12.4);
      several commas not in groups of three = a list (1,2,3 -> 1, 2, 3).
    - only '.': one dot = decimal (1.234 -> 1.234; English, as the engine's own data is written);
      several dots in groups of three = German thousands (1.234.567 -> 1234567); several dots otherwise = a
      version or item number, kept whole as written (1.1.10).
    Trailing zeros are kept as written (55,265.30 -> 55265.30, which is not 55265.3).
    """
    has_dot, has_comma = "." in raw, "," in raw
    if has_dot and has_comma:
        dec = "." if raw.rfind(".") > raw.rfind(",") else ","
        grp = "," if dec == "." else "."
        return [raw.replace(grp, "").replace(dec, ".")]
    if has_comma:
        parts = raw.split(",")
        if all(len(x) == 3 for x in parts[1:]):
            return ["".join(parts)]
        if len(parts) == 2:
            return [parts[0] + "." + parts[1]]
        return parts
    if raw.count(".") > 1:
        parts = raw.split(".")
        if len(parts[0]) <= 3 and all(len(x) == 3 for x in parts[1:]):
            return ["".join(parts)]
        return [raw]
    return [raw]


def _pct_value(v: str) -> str:
    d = Decimal(v).normalize()
    return format(d, "f") if d != d.to_integral() else str(int(d))


def _cents_to_money(v: str) -> str | None:
    if not re.fullmatch(r"-?\d+", v):
        return None
    return f"{Decimal(v) / 100:.2f}"


def _canon_num(v: str) -> str:
    d = Decimal(v)
    return format(d.normalize(), "f") if d != d.to_integral() else str(int(d))


def _scale_money(v: str, suffix: str) -> str | None:
    mul = _SCALE_MUL.get(suffix.lower())
    if mul is None:
        return None
    try:
        return _canon_num(str(Decimal(v) * mul))
    except Exception:  # noqa: BLE001
        return None


def _dot_thousands(raw: str) -> str | None:
    """'12.000' next to a currency is 12000 (German thousands). One dot + exactly 3 digits, no comma.
    Unchanged: 1.234 without currency stays decimal; 59.892,75 uses both separators; dates are already consumed."""
    if raw.count(".") != 1 or "," in raw:
        return None
    a, b = raw.split(".")
    if a.lstrip("-").isdigit() and b.isdigit() and len(b) == 3:
        return a + b
    return None


def typed_figures(text: str, skip_list_markers: bool = False) -> list[tuple[str, str]]:
    """(kind, value) for every date and number in a text, in order.

    Dates: ISO 2026-10-31 (optional time and zone, e.g. 2026-10-31T06:21:04.489Z or 2026-10-31 06:21:04+01:00,
    stored as the date only so clock minutes/seconds are not numbers), long English 31 October 2026,
    short EN/DE 31 Oct 2026 / 31. Okt. 2026, German 31.10.2026 (day.month.4-digit year, a real date), all as ISO. A number is a PERCENT when followed by %, 'percent',
    'per cent' or 'Prozent'; MONEY when preceded by EUR/€/USD/$/GBP/£ or followed by EUR/€/euro(s)/USD/GBP/£, or when
    an integer is followed by 'cent(s)'/'ct' (then converted to euros: 5,989,275 cents -> 59892.75), or when joined
    to k/m/Mio/Mrd next to a currency (2.5m = 2,500,000; k=1e3, m/Mio=1e6, Mrd=1e9; a bare 2.5 is not that amount);
    otherwise a NUMBER. 'EUR 12 m' (currency before, space, m) stays 12 (not metres, not millions); 'EUR 2.5 M'
    stays 2.5. bn and billion are not multipliers. 340 m3 is a quantity, not money. Separators: see _plain_value;
    '12 000' (space/thin/NBSP + 3 digits) next to a currency is money 12000; without a currency, or with a
    counter or unit word next to the group (pcs, items, Stk, count, nos, and the usual unit/counter words),
    it is a COUNT or quantity (12000) that never supports money. '12.000 EUR' (dot + 3 digits next to a
    currency) is money 12000.
    """
    out: list[tuple[int, str, str]] = []

    def blank(m):
        return " " * (m.end() - m.start())

    def iso(m):
        v = _iso(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if v is None:
            return m.group(0)
        out.append((m.start(), DATE, v))  # date only; do not keep the clock as the value
        return blank(m)

    def lng(m):
        out.append((m.start(), DATE, f"{int(m.group(3)):04d}-{MONTHS.index(m.group(2)) + 1:02d}-{int(m.group(1)):02d}"))
        return blank(m)

    def de(m):
        v = _iso(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        if v is None:
            return m.group(0)
        out.append((m.start(), DATE, v))
        return blank(m)

    def short(m):
        mon = _SHORT_MONTH[m.group(2).lower()]
        v = _iso(int(m.group(3)), mon, int(m.group(1)))
        if v is None:
            return m.group(0)
        out.append((m.start(), DATE, v))
        return blank(m)

    def take_scale(m, sign, raw, suffix, cur_before, cur_after):
        if not (cur_before or cur_after):
            return m.group(0)
        vals = _plain_value(raw)
        if len(vals) != 1:
            return m.group(0)
        v = _scale_money(("" if not sign else sign) + vals[0], suffix)
        if v is None:
            return m.group(0)
        out.append((m.start(), MONEY, v))
        return blank(m)

    def scale_joined(m):
        return take_scale(m, m.group(2), m.group(3), m.group(4), m.group(1), m.group(5))

    def scale_spaced(m):
        return take_scale(m, m.group(2), m.group(3), m.group(4), m.group(1), m.group(5))

    def scale_m_after(m):
        return take_scale(m, m.group(1), m.group(2), "m", None, m.group(3))

    def space_thousands(m):
        raw = re.sub(_SPACE, "", m.group(2))
        v = (m.group(1) or "") + raw
        after, before = t[m.end():m.end() + 12], t[max(0, m.start() - 6):m.start()]
        moneyish = bool(_CUR_BEFORE.search(before) or _CUR_AFTER.match(after))
        qtyish = bool(_COUNT_NEAR_AFTER.match(after) or _COUNT_NEAR_BEFORE.search(before))
        kind = MONEY if moneyish and not qtyish else COUNT
        out.append((m.start(), kind, v))
        return blank(m)

    t = _ISO.sub(iso, text)
    t = _LONG.sub(lng, t)
    t = _SHORT.sub(short, t)
    t = _DE_DATE.sub(de, t)
    if skip_list_markers:          # after dates, so '31. Okt. 2026' is not mistaken for a list marker
        t = _LIST_MARKER.sub(r"\1", t)
    t = _SCALE_JOINED.sub(scale_joined, t)
    t = _SCALE_SPACED.sub(scale_spaced, t)
    t = _SCALE_M_AFTER.sub(scale_m_after, t)
    t = _SPACE_THOUSANDS.sub(space_thousands, t)
    for m in _NUMTOK.finditer(t):
        sign, raw = m.group(1), m.group(2)
        after, before = t[m.end():m.end() + 12], t[max(0, m.start() - 6):m.start()]
        moneyish = bool(_CUR_BEFORE.search(before) or _CUR_AFTER.match(after))
        if moneyish and (th := _dot_thousands(raw)):
            out.append((m.start(), MONEY, sign + th))
            continue
        vals = _plain_value(raw)
        if len(vals) > 1:
            out += [(m.start(), NUMBER, v) for v in vals]
            continue
        v = sign + vals[0]
        if _PCT_AFTER.match(after):
            try:
                out.append((m.start(), PERCENT, _pct_value(v)))
            except Exception:  # noqa: BLE001  e.g. a version number before a % sign
                out.append((m.start(), NUMBER, v))
        elif _CENTS_AFTER.match(after) and _cents_to_money(v) is not None:
            out.append((m.start(), MONEY, _cents_to_money(v)))
        elif moneyish:
            out.append((m.start(), MONEY, v))
        else:
            out.append((m.start(), NUMBER, v))
    return [(k, v) for _, k, v in sorted(out, key=lambda x: x[0])]


def figures_in(text: str, skip_list_markers: bool = False) -> set[str]:
    """All dates (as ISO) and numbers in a text, as plain strings (the kind is dropped; see typed_figures).

    skip_list_markers: ignore a numbered-list marker, i.e. a number at the start of a line (optionally indented),
    written `1.`, `2)` or `(3)` and followed by whitespace. Decimals (`1.5`) and numbers inside a sentence still count.
    """
    return {v for _, v in typed_figures(text, skip_list_markers)}


# ---- source kinds from field names (small, fixed, documented; no NLP) ---------------------------------------
# A numeric value (JSON number, or a string that is one number) under a key whose lower-cased name:
#   ends with "_cents"                       -> MONEY in euros (value / 100, two decimals), plus the raw number
#   ends with "_eur" or "amount"             -> MONEY as written
#   ends with "_pct", "pct", "percent" or "_percentage" -> PERCENT as written
#   ends with "_rate", does not start with "unit", and 0 < value < 1 -> PERCENT (value x 100: 0.05 -> 5)
#   ends with "date", "_at" or "_on" (string value that is an ISO or German date) -> DATE
# Every source value also stays a NUMBER, and strings are read with typed_figures (so '5%' or 'EUR 4' in a
# source text is typed by its own marker). Keys are read as text too.
_NUM_STR = re.compile(r"-?\d+(?:[.,]\d+)*")


# Field-name rules (lower-cased key split into word parts on _ - . space):
#   a part pct / percent / percentage            -> PERCENT  (percent_complete, pct_complete, progress_percent)
#   ends with _cents                             -> MONEY value/100
#   ends with _eur or amount                     -> MONEY
#   ends with _rate (not unit_*), 0 < v < 1      -> PERCENT v*100   (retention_rate 0.05 -> 5%)
#   a part in _COUNT_PARTS (no, nr, num, number, id, count, index, idx, seq, page, line, rank, version, and the
#   plural nouns rows, lines, items, pages, steps, findings, events, runs, files)
#                                                -> COUNT: a counter or identifier is never a money source
#                                                   (application_no 4, works_rows 4 must not support "EUR 4")
#   the children of a grouping dict whose key has the part "by" (findings_by_severity: {medium: 4}) -> COUNT
#   '"key": number' pairs written inside source TEXT (a draft quoting JSON) are read with these same rules
#   a quantity or time field: a part in _QTY_PARTS (qty, quantity, days, hours, weeks, year(s), month(s), minutes,
#   activities, relationships), first part n (n_*), or last part m / m2 / m3 / t / kg (*_m, *_m2, *_m3, *_t, *_kg)
#                                                -> COUNT: measured or counted, never a money source (qty 340, delay_days 12,
#                                                   year 2026 must not support "EUR 340/12/2026")
#   a percent or rate field also gives COUNT, not NUMBER: threshold_pct 100 supports 100% and a plain 100, never EUR 100
#   free TEXT: a number right after a counter word (_COUNTER_WORDS: application, step, page, item, line, row, clause,
#   section, figure, table, appendix, sheet, drawing, revision, rev, version, issue, phase, stage, no, nr, number, #)
#                                                -> COUNT ('application 4' must not support "EUR 4")
#   anything else                                -> NUMBER (supports a plain number and, by equal value, money)
# COUNT = supports a plain number only; never money, percent or date.
_COUNT_PARTS = {"no", "nr", "num", "number", "id", "count", "index", "idx", "seq", "page", "line", "rank", "version",
                "rows", "lines", "items", "pages", "steps", "findings", "events", "runs", "files"}
_QTY_PARTS = {"qty", "quantity", "days", "hours", "weeks", "year", "years", "month", "months", "minutes",
              "activities", "relationships", "duration", "float", "lag"}   # float/lag: programme float (total_float, free_float)
# Text quantities: a number directly followed by a unit word is a COUNT (a quantity, never money), unless a currency
# sign or code stands right before it ("EUR 12 m" stays money). Unit words (whole words, case-insensitive):
#   time:  day(s), working/calendar day(s), week(s), month(s), year(s), hour(s), hr(s), minute(s), min(s)
#   size:  m, m2, m², m3, m³, km, mm, cm, t, tonne(s), ton(s), kg, l, litre(s), liter(s)
# Not units on purpose: 'h' and 'mo' (too short and ambiguous); month NAMES are dates ('31 October 2026'), not units.
_UNIT_TEXT = re.compile(
    r"(?<![\w.\-/])(\d{1,3}(?:" + "[ \u00A0\u2007\u2009\u202F]" + r"\d{3})+|\d+(?:[.,]\d+)*)\s*"
    r"(?:(?:working|calendar)\s+days?|days?|weeks?|months?|years?|hours?|hrs?|"
    r"minutes?|mins?|m2|m²|m3|m³|km|mm|cm|m|tonnes?|tons?|t|kg|litres?|liters?|l)(?![\w²³])", re.I)
_UNIT_LAST = {"m", "m2", "m3", "t", "kg"}
_COUNTER_WORDS = ("application", "step", "page", "item", "line", "row", "clause", "section", "figure", "table",
                  "appendix", "sheet", "drawing", "revision", "rev", "version", "issue", "phase", "stage", "no", "nr",
                  "number")
_COUNTER_TEXT = re.compile(r"(?:\b(?:" + "|".join(_COUNTER_WORDS) + r")\.?|#)\s*(\d+(?:[.,]\d+)*)(?![\w\-]|[.,]\d)", re.I)
_JSON_PAIR = re.compile(r'"([A-Za-z_][\w\-]{0,60})"\s*:\s*"?(-?\d+(?:\.\d+)?)"?(?![\w.\-]|,\d)')
_PCT_PARTS = {"pct", "percent", "percentage"}


def _key_parts(k: str) -> set[str]:
    return {x for x in re.split(r"[_\-.\s]+", k) if x}


def _key_kinds(key: str, value) -> list[tuple[str, str]]:
    k = (key or "").lower()
    s = str(value).strip()
    if isinstance(value, bool) or not _NUM_STR.fullmatch(s):
        return []
    vals = _plain_value(s.lstrip("-"))
    if len(vals) != 1:
        return []
    v = ("-" if s.startswith("-") else "") + vals[0]
    parts = _key_parts(k)
    plist = [x for x in re.split(r"[_\-.\s]+", k) if x]
    countish = bool(parts & _COUNT_PARTS or parts & _QTY_PARTS
                    or (len(plist) > 1 and (plist[0] == "n" or plist[-1] in _UNIT_LAST)))
    out = [(COUNT if countish else NUMBER, v)]
    try:
        dv = Decimal(v)
    except Exception:  # noqa: BLE001  a version-like value
        return out
    if k.endswith("_cents"):
        m = _cents_to_money(v)
        if m is not None:
            out.append((MONEY, m))
    elif k.endswith("_eur") or k.endswith("amount"):
        out.append((MONEY, v))
    elif parts & _PCT_PARTS or k.endswith("pct"):
        out = [(COUNT, v), (PERCENT, _pct_value(v))]                    # a percent is never money
    elif k.endswith("_rate") and not k.startswith("unit") and 0 < dv < 1:
        out = [(COUNT, v), (PERCENT, _pct_value(str(dv * 100)))]
    return out


def _text_figures(text: str) -> set[tuple[str, str]]:
    """Source text: '"key": number' pairs by field-name rules, the rest by typed_figures."""
    out: set[tuple[str, str]] = set()
    spans = []
    for m in _JSON_PAIR.finditer(text):
        out.update(_key_kinds(m.group(1), m.group(2)))
        spans.append((m.start(2), m.end(2)))
    for m in _COUNTER_TEXT.finditer(text):                           # 'application 4', 'page 12', '#3'
        if not any(a <= m.start(1) < b for a, b in spans):
            out.update(_key_kinds("counter_no", m.group(1)))
            spans.append((m.start(1), m.end(1)))
    for m in _UNIT_TEXT.finditer(text):                              # '12 days', '340 m3'
        if (any(a <= m.start(1) < b for a, b in spans)
                or _CUR_BEFORE.search(text[max(0, m.start(1) - 5):m.start(1)])
                or _CUR_AFTER.match(text[m.end():m.end() + 12])):
            continue
        out.update(_key_kinds("text_qty", re.sub("[ \u00A0\u2007\u2009\u202F]", "", m.group(1))))
        spans.append((m.start(1), m.end(1)))
    rest = text
    for a, b in sorted(spans, reverse=True):
        rest = rest[:a] + " " * (b - a) + rest[b:]
    out.update(typed_figures(rest))
    return out


def source_figures(src) -> set[tuple[str, str]]:
    """Typed figures a source supports: text via typed_figures, structured data via keys and values."""
    found: set[tuple[str, str]] = set()

    def walk(x, key=""):
        if isinstance(x, dict):
            grouping = "by" in _key_parts(key.lower())
            for k, v in x.items():
                found.update(typed_figures(str(k)))
                walk(v, f"{k}_count" if grouping else str(k))
        elif isinstance(x, (list, tuple, set)):
            for v in x:
                walk(v, key)
        elif isinstance(x, str):
            kinds = _key_kinds(key, x)          # field-name kinds for numeric strings
            found.update(kinds)
            text_kinds = _text_figures(x)       # plus the text reading (dates such as 31.10.2026, "5%")
            found.update({f for f in text_kinds if f[0] == DATE} if kinds else text_kinds)
        elif isinstance(x, (int, float, Decimal)) and not isinstance(x, bool):
            found.update(_key_kinds(key, x) or typed_figures(json.dumps(x, default=str)))
        elif x is not None:
            found.update(typed_figures(json.dumps(x, default=str, ensure_ascii=False)))
    if isinstance(src, str):
        found.update(_text_figures(src))
    else:
        walk(json.loads(json.dumps(src, default=str, ensure_ascii=False)))
    return found


def _num(value: str):
    """Numeric value for comparison (12,500.00 == 12500 == 12500.0); None for dates and version-like tokens."""
    try:
        return Decimal(value).normalize()
    except Exception:  # noqa: BLE001
        return None


def _index(allowed: set[tuple[str, str]]) -> dict[str, set]:
    """kind -> set of comparable keys (numeric value where there is one, else the string)."""
    idx: dict[str, set] = {}
    for k, v in allowed:
        n = _num(v) if k != DATE else None
        idx.setdefault(k, set()).add(n if n is not None else v)
    return idx


def _supported(kind: str, value: str, idx: dict[str, set]) -> bool:
    """FIGURE RULES (compared by numeric value, not by the written string):
    a DATE needs a source DATE; a PERCENT needs a source PERCENT (a bare 4 is not 4%);
    MONEY is supported by source MONEY or a source NUMBER of equal value, never by a COUNT (application_no);
    a plain NUMBER is supported by a source NUMBER, COUNT or MONEY of equal value, never by a PERCENT alone
    (retention_rate 0.05 supports 5% but not a bare 5; percent fields also give COUNT, so pct 50 supports 50)."""
    if kind == DATE:
        return value in idx.get(DATE, ())
    n = _num(value)
    key = n if n is not None else value
    if kind == PERCENT:
        return key in idx.get(PERCENT, ())
    if kind == MONEY:
        return key in idx.get(MONEY, ()) or key in idx.get(NUMBER, ())
    return any(key in idx.get(k, ()) for k in (NUMBER, COUNT, MONEY))   # strict: a percent supports only a percent


def unsupported_figures(draft: str, *sources) -> set[str]:
    """Figures in the draft that the sources do not support, as plain strings (dates ISO, percents without %).
    List markers in the DRAFT are not figures; sources stay lenient."""
    allowed: set[tuple[str, str]] = set()
    for s in sources:
        allowed |= source_figures(s)
    idx = _index(allowed)
    return {v for k, v in typed_figures(draft, skip_list_markers=True) if not _supported(k, v, idx)}


def canned_llm(tool_dir: str):
    """Demo/replay 'model': canned answers from fixtures/canned/<prompt_name>.(json|txt). No model call."""
    base = HERE / tool_dir / "fixtures" / "canned"

    def _llm(prompt_name: str, data):
        for ext in ("json", "txt"):
            p = base / f"{prompt_name}.{ext}"
            if p.exists():
                return p.read_text()
        raise KeyError(f"no canned answer for prompt {prompt_name!r}")
    return _llm


def run_steps(tool, ctx, answers: dict | None = None, log=print):
    """Minimal sequential runner (stand-in until the engine run loop lands).

    Runs steps in order. A human step that returns SignOff and has no answer stops the run (WAITING).
    Returns (status, ctx). `answers` maps step id -> option, and is the only way a gate passes.
    """
    from engine.contract import SignOff
    ctx.answers.update(answers or {})
    for st in tool.steps():
        if st.when is not None and not st.when(ctx):
            ctx.results[st.id] = None
            log(f"[{st.kind:5}] {st.id}: {st.title}  (skipped)")
            continue
        log(f"[{st.kind:5}] {st.id}: {st.title}")
        out = st.run(ctx)
        if isinstance(out, SignOff):
            ctx.results[st.id] = {"waiting": True, "question": out.question, "shows": out.shows, "options": out.options}
            log(f"        -> WAITING for sign-off: {out.question} options={out.options}")
            return "waiting", ctx, st.id
        ctx.results[st.id] = out
    return "done", ctx, None


def _first_balanced_json(text: str) -> str | None:
    """Slice of the first balanced top-level JSON object or array, or None.

    Brace matching is string-aware (quotes and backslash escapes). The first `{` or
    `[` starts the scan; a mismatched closer or an unclosed value yields None.
    """
    start = next((i for i, ch in enumerate(text) if ch in "{["), None)
    if start is None:
        return None
    opener, closer = ("{", "}") if text[start] == "{" else ("[", "]")
    depth, in_str, esc = 0, False, False
    for i, ch in enumerate(text[start:], start):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch in "{[":
            depth += 1
        elif ch in "}]":
            depth -= 1
            if depth == 0:
                return text[start:i + 1] if ch == closer else None
            if depth < 0:
                return None
    return None


def json_from(text: str):
    """Parse a model answer that must be JSON.

    Kept from the original contract: a bare JSON value, and a ``` or ```json fence that
    starts on the first line, still parse as before. In addition (5 Dec, Claude point 3:
    the fallback model often wraps JSON in a short prose lead-in), a fenced JSON block
    anywhere in the text is accepted, and otherwise the first balanced top-level object
    or array (string-aware brace matching) is parsed. Invalid JSON is never accepted.
    If several top-level objects or arrays appear outside a single valid fence, the first
    complete value is used (documented; a bare concatenation used to raise JSONDecodeError
    via json.loads). No JSON at all still raises json.JSONDecodeError, as json.loads does.
    """
    t = text.strip()
    # 1. the original contract: whole text, or a fence that starts the text
    try:
        if t.startswith("```"):
            return json.loads(t.split("\n", 1)[1].rsplit("```", 1)[0])
        return json.loads(t)
    except json.JSONDecodeError:
        pass
    # 2. the first fenced block anywhere whose body is valid JSON
    for m in re.finditer(r"```(?:json)?[ \t]*\n(.*?)```", t, flags=re.S | re.I):
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            continue
    # 3. the first balanced object or array (may follow or precede prose)
    chunk = _first_balanced_json(t)
    if chunk is not None:
        try:
            return json.loads(chunk)
        except json.JSONDecodeError:
            pass
    # same error as json.loads on the stripped text (no JSON / invalid JSON)
    return json.loads(t)


def demo_input(tool_dir: str) -> dict:
    """Synthetic demo inputs for a tool (fictional project, example dates)."""
    f = HERE / tool_dir / "fixtures"
    rd = lambda n: (f / n).read_text()
    if tool_dir == "change-register":
        c = json.loads(rd("candidates.json"))
        return {"rates_csv": rd("rates.csv"), "productivity_csv": rd("productivity.csv"),
                "source_texts": {n[:-4]: rd(n) for n in ("ENG-012.txt", "MOM-014.txt", "C-044.txt")},
                "desk_date": c["desk_date"], "timezone": c["timezone"], "example_dates": True}
    if tool_dir == "notice-deadline-tracking":
        return {"events_csv": rd("events.csv"), "rule_packs": json.loads(rd("rule-packs.json")),
                "source_texts": {"C-061": rd("C-061.txt")}, "desk_date": "2026-03-20",
                "timezone": "Europe/Berlin", "example_dates": True}
    if tool_dir == "delay-claim-build-up":
        ci = json.loads(rd("case-input.json"))
        return {"programme_csv": rd("programme.csv"), "event": json.loads(rd("event.json")),
                "cost_rates_csv": rd("cost-rates.csv"), "site_records_csv": rd("SITE-044.csv"),
                "case_input": ci, "desk_date": ci["desk_date"], "timezone": ci["timezone"], "example_dates": True}
    raise KeyError(tool_dir)


def with_demo_defaults(ctx, tool_dir: str):
    for k, v in demo_input(tool_dir).items():
        ctx.input.setdefault(k, v)
    return ctx.input


def answered(ctx, step_id: str):
    """Resume convention: a human step re-run with ctx.answers[step_id] set returns the answer instead of SignOff."""
    return ctx.answers.get(step_id)


MOCK_PREFIX = "[mock draft:"


def ask(ctx, tool_dir: str, prompt_name: str, data):
    """ctx.llm with replay fallback. In the engine's mock mode the model layer returns a generic
    '[mock draft: ...]' echo, not an answer. In that case the canned replay answer for this prompt is
    used (demo mode, no model). A live answer is returned as is. Either way code re-checks every figure."""
    out = ctx.llm(prompt_name, data)
    if isinstance(out, str) and out.lstrip().startswith(MOCK_PREFIX):
        # a project run may carry its own replay answers (built by code from that project's facts), so demo mode
        # never shows the demo project's letters on another project; otherwise the demo's canned answer
        replay = (getattr(ctx, "input", None) or {}).get("replay") or {}
        if prompt_name in replay:
            r = replay[prompt_name]
            return r if isinstance(r, str) else json.dumps(r)
        if replay:  # a project run with no replay for this (text) prompt: a plain note, never the demo's letter
            return "Demo mode: no model draft for this project. The coded result is the content; a person decides."
        return canned_llm(tool_dir)(prompt_name, data)
    return out
