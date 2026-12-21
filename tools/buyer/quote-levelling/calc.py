"""Quote levelling: every number comes from here (Decimal money, to the cent).

Gap-fill rule (spec 01, researched practice summary, not a standard):
1. An included line uses the quoted amount.
2. Quoted quantity short of scope quantity, with a usable rate: shortfall plugged at the quoter's own rate.
3. Excluded or silent: plug at the lowest included amount for that item from the other quotes;
   if none, the buyer allowance; if none, the gap stays unresolved and the quote is not ranked.
4. Alternatives and provisional sums stay out of the adjusted total.
5. The original quoted total is never overwritten.
6. Lump sums: a row is a lump when its own `unit` field is LS, lump, lump sum or pauschal (case-insensitive, trimmed), or when it
   quotes qty 1 against a measured scope quantity above 1. A lump is levelled at its quoted amount (as given, else qty x rate) for
   the whole item; it is never a quantity shortfall and never plugged at a per-unit rate. The buyer must confirm the lump covers
   the full scope quantity (a finding says so). A scope item measured in LS with scope qty 1 is not a lump unless the row says so.
7. Revised rows: several included/excluded/silent rows for one quoter and item are all kept visible; one is used. If any row has
   `revision`, the highest revision is used, in this order from low to high: no revision, letter revisions (A < B < ... < Z < AA,
   by the last word of the text, so 'Rev B' = B), numeric revisions (a number or a trailing integer: 'Rev 10' = 10 beats 'Rev 9').
   Numbers outrank letters because a lettered revision is normally a draft issue before the first numbered one. Else if any row has
   `date`, the latest date (ISO YYYY-MM-DD or D.M.YYYY); if a date cannot be read the whole group falls back to the last row in file
   order. Else the last row in file order. Ties fall to the later date, then the later row. Alternatives and provisional sums are not
   rows in this sense.
   Plugs read the other quotes' amounts through quoted_amount(), so a rate-only lump counts at qty x rate there too.

ASSUMPTION: amounts are EUR net of VAT; VAT, retention, bonds and discounts are not folded in.
"""
from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")
GAP_STATUSES = ("excluded", "silent")


def D(v) -> Decimal | None:
    if v is None or v == "":
        return None
    return Decimal(str(v).replace(",", ""))


def money(v: Decimal) -> str:
    return f"{v.quantize(CENT, ROUND_HALF_UP):,.2f}"


def qty_str(v: Decimal) -> str:
    s = format(v.normalize(), "f")
    return s


LUMP_UNITS = ("ls", "lump", "lump sum", "lumpsum", "pauschal", "pauschale", "psch")


def _unit_key(unit) -> str:
    """Trim, casefold, drop '.' and '/', turn '-' and '_' into spaces: 'L.S.', 'l/s', 'Lump-Sum', 'Psch.' all normalise."""
    u = str(unit or "").casefold().replace(".", "").replace("/", "").replace("-", " ").replace("_", " ")
    return " ".join(u.split())


def is_lump(row: dict, scope_row: dict) -> bool:
    """Rule 6: the row's own unit says lump, or qty 1 against a measured scope quantity above 1."""
    if _unit_key(row.get("unit")) in LUMP_UNITS:
        return True
    q, sq = D(row.get("qty")), D(scope_row["qty"])
    return q is not None and sq is not None and q == 1 and sq > 1


def quoted_amount(r: dict, scope_row: dict) -> Decimal:
    """The amount a row stands for: as given; a lump with no amount uses qty x rate; otherwise 0.00."""
    amt = D(r.get("amount"))
    if amt is None and r["status"] == "included" and is_lump(r, scope_row):
        q, rate = D(r.get("qty")), D(r.get("rate"))
        if q is not None and rate is not None:
            return (q * rate).quantize(CENT, ROUND_HALF_UP)
    return amt or Decimal("0")


_ISO = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")
_DMY = re.compile(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})$")


def parse_date(v) -> date | None:
    """ISO YYYY-MM-DD or German D.M.YYYY / DD.MM.YYYY; anything else (or an impossible date) is None, never an error."""
    t = str(v or "").strip()
    try:
        if m := _ISO.match(t):
            return date(int(m[1]), int(m[2]), int(m[3]))
        if m := _DMY.match(t):
            return date(int(m[3]), int(m[2]), int(m[1]))
    except ValueError:
        pass
    return None


def revision_key(rev) -> tuple:
    """Revision order, lowest to highest: no revision < letter revisions (A < B < ... < Z < AA) < numeric revisions.
    A number, or a trailing integer in the text ('Rev 10', 'R9', '10'), is numeric; text with no trailing integer
    ('Rev B', 'B') ranks by its last word, shorter before longer, then alphabetically. Numbers outrank letters
    because a lettered revision is normally a draft issue before the first numbered one."""
    if rev in (None, ""):
        return (0, 0, "")
    t = str(rev).strip()
    try:
        return (2, Decimal(t.replace(",", ".")), "")
    except Exception:
        pass
    if m := re.search(r"(\d+)\s*$", t):
        return (2, Decimal(m[1]), "")
    word = re.split(r"[\s._-]+", t)[-1].casefold() or t.casefold()
    return (1, len(word), word)


def _row_key(idx: int, r: dict, use_dates: bool = True):
    d = parse_date(r.get("date")) if use_dates else None
    return (revision_key(r.get("revision")), d.toordinal() if d else 0, idx)


def _row_desc(idx: int, r: dict, scope_row: dict) -> dict:
    return {"position": idx + 1, "status": r["status"], "revision": r.get("revision"), "date": r.get("date"),
            "amount": quoted_amount(r, scope_row)}


def select_rows(data: dict) -> tuple[dict, list[dict]]:
    """Rule 7. Returns ({(quoter, item): used row}, revisions) with every competing row kept in `revisions`."""
    groups: dict[tuple[str, str], list[tuple[int, dict]]] = {}
    for idx, r in enumerate(data["quotes"]):
        if r["status"] in ("alternative", "provisional"):
            continue
        groups.setdefault((r["quoter"], r["item"]), []).append((idx, r))
    scope = {s["item"]: s for s in data["scope"]}
    lines, revised = {}, []
    for key, rows in groups.items():
        rs = [t[1] for t in rows]
        # a date that cannot be read switches dates off for this group: file order decides, no crash
        dated = [x for x in rs if x.get("date") not in (None, "")]
        use_dates = all(parse_date(x["date"]) for x in dated)
        best = max(rows, key=lambda t: _row_key(t[0], t[1], use_dates))
        lines[key] = best[1]
        if len(rows) > 1:
            if any(x.get("revision") not in (None, "") for x in rs):
                rule = "highest revision"
            elif dated and use_dates:
                rule = "latest date"
            elif dated:
                rule = "last row in file order (a date could not be read)"
            else:
                rule = "last row in file order"
            sc = scope.get(key[1], {"qty": "0", "unit": ""})
            revised.append({"quoter": key[0], "item": key[1], "rule": rule, "used": _row_desc(best[0], best[1], sc),
                            "superseded": [_row_desc(i, r, sc) for i, r in rows if i != best[0]]})
    return lines, revised


def level(data: dict) -> dict:
    """Return the levelling result as plain Decimal/str data. `data` = the fixture shape."""
    scope = {s["item"]: s for s in data["scope"]}
    allowances = {k: D(v) for k, v in data.get("allowances", {}).items()}
    quoters: list[str] = []
    lines, revisions = select_rows(data)
    alternatives: list[dict] = []
    for r in data["quotes"]:
        if r["quoter"] not in quoters:
            quoters.append(r["quoter"])
        if r["status"] in ("alternative", "provisional"):
            alternatives.append({"quoter": r["quoter"], "item": r["item"], "status": r["status"],
                                 "amount": D(r.get("amount")) or Decimal("0")})
            continue

    issues: list[str] = []
    originals: dict[str, Decimal] = {}
    for qr in quoters:
        total = Decimal("0")
        for item in scope:
            r = lines.get((qr, item))
            if r is None:
                continue
            amt = quoted_amount(r, scope[item])
            if r["status"] == "included":
                q, rate = D(r.get("qty")), D(r.get("rate"))
                if q is not None and rate is not None and (q * rate).quantize(CENT) != amt:
                    issues.append(f"{qr} {item}: quoted amount {money(amt)} does not foot to qty x rate {money(q * rate)}")
            total += amt
        originals[qr] = total

    plugs: list[dict] = []
    unresolved: list[dict] = []
    lumps: list[dict] = []
    for qr in quoters:
        for item, s in scope.items():
            r = lines.get((qr, item))
            status = r["status"] if r else "silent"  # a missing row is a silence
            if status == "included":
                q, rate, sq = D(r.get("qty")), D(r.get("rate")), D(s["qty"])
                if is_lump(r, s):   # rule 6: levelled at the quoted amount, never a shortfall
                    amt = quoted_amount(r, s)
                    lumps.append({"quoter": qr, "item": item, "amount": amt, "scope_qty": sq, "unit": s["unit"]})
                    continue
                if q is not None and rate is not None and q < sq:
                    gap = sq - q
                    plugs.append({"quoter": qr, "item": item, "kind": "shortfall",
                                  "amount": (gap * rate).quantize(CENT, ROUND_HALF_UP),
                                  "qty_gap": gap, "rate": rate, "unit": s["unit"], "source": qr,
                                  "rule": "rule 2: shortfall at the quoter's own rate",
                                  "reason": f"quantity shortfall {qty_str(gap)} {s['unit']} x quoted rate {money(rate)} = {money(gap * rate)}"})
                continue
            others = [(quoted_amount(lines[(o, item)], s), o) for o in quoters
                      if o != qr and (o, item) in lines and lines[(o, item)]["status"] == "included"]
            if others:
                amt, src = min(others, key=lambda t: t[0])  # first-listed quoter wins a tie
                plugs.append({"quoter": qr, "item": item, "kind": status, "amount": amt, "source": src,
                              "rule": "rule 3: lowest included amount from the other quotes",
                              "reason": f"{status}; lowest included = {src} {money(amt)}"})
            elif allowances.get(item) is not None:
                amt = allowances[item]
                plugs.append({"quoter": qr, "item": item, "kind": status, "amount": amt, "source": "buyer allowance",
                              "rule": "rule 3: buyer allowance, nobody included the item",
                              "reason": f"{status}; no other quote included it, buyer allowance {money(amt)}"})
            else:
                unresolved.append({"quoter": qr, "item": item, "status": status})

    rows = []
    for qr in quoters:
        mine = [p for p in plugs if p["quoter"] == qr]
        unres = [u for u in unresolved if u["quoter"] == qr]
        adjusted = originals[qr] + sum((p["amount"] for p in mine), Decimal("0"))
        rows.append({"quoter": qr, "original": originals[qr], "plugs": mine,
                     "adjusted": None if unres else adjusted, "unresolved": unres})

    ranked = sorted([r for r in rows if r["adjusted"] is not None],
                    key=lambda r: (r["adjusted"], r["original"], r["quoter"]))
    for i, r in enumerate(ranked, 1):
        r["rank"] = i
    cover = sorted(rows, key=lambda r: (r["original"], r["quoter"]))
    return {"package": data.get("package", "package"), "scope": scope, "items": list(scope),
            "quoters": quoters, "rows": rows, "ranking": ranked, "cover_ranking": cover,
            "alternatives": alternatives, "unresolved": unresolved, "issues": issues,
            "lumps": lumps, "revisions": revisions, "used_rows": list(lines.values())}


def summary_lines(res: dict) -> tuple[str, str]:
    """Cover-price versus levelled comparison line, and the recommendation (not an award)."""
    rk, cv = res["ranking"], res["cover_ranking"]
    if not rk:
        return ("No quote can be ranked: every quote still has an unpriced gap.", "")
    lead = rk[0]
    lines = []
    if cv[0]["quoter"] != lead["quoter"]:
        a, b = cv[0], lead
        lines.append(f"On the cover prices, {a['quoter']} is {money(b['original'] - a['original'])} below {b['quoter']}. "
                     f"After levelling, {b['quoter']} is {money(a['adjusted'] - b['adjusted'])} below {a['quoter']}."
                     if a["adjusted"] is not None else "")
    else:
        lines.append(f"{lead['quoter']} is lowest on the cover prices and after levelling.")
    cond = [f"{res['scope'][p['item']].get('short') or res['scope'][p['item']]['description'].lower()} ({p['kind']})"
            for p in lead["plugs"] if p["kind"] in GAP_STATUSES]
    rec = f"Recommendation (not an award): take {lead['quoter']} forward, subject to "
    if cond:
        rec += f"a written confirmation of {', '.join(cond)} and to "
    rec += "the buyer's usual checks on programme, qualifications and capacity."
    return lines[0], rec


def ties(res: dict) -> list[dict]:
    """Groups of two or more ranked quoters with the same adjusted total, in ranking order."""
    groups: dict[Decimal, list[str]] = {}
    for r in res["ranking"]:
        groups.setdefault(r["adjusted"], []).append(r["quoter"])
    return [{"adjusted": a, "quoters": q} for a, q in groups.items() if len(q) > 1]


RULE_LINE = ("Gap-fill rule: shortfall at the quoter's own rate; excluded/silent at the lowest included amount "
             "from the other quotes; buyer allowance only if nobody included the item.")


def render_sheet(res: dict) -> str:
    plug_items = [i for i in res["items"] if any(p["item"] == i for r in res["rows"] for p in r["plugs"])]
    alt = "none in this pack" if not res["alternatives"] else "; ".join(
        f"{a['quoter']} {a['item']} {money(a['amount'])} ({a['status']})" for a in res["alternatives"])
    out = [f"Levelling sheet — {res['package']} (synthetic)",
           f"{RULE_LINE} Alternatives: {alt}.", ""]
    nw = max(14, max((len(r["quoter"]) for r in res["rows"]), default=0) + 1)  # name column sized from the data
    hdr = "Quoter".ljust(nw) + "Original".rjust(8)
    ends = nw + 8
    for n, i in enumerate(plug_items):
        ends += 14 if n == 0 else 13
        hdr += f"{i} plug".rjust(ends - len(hdr))
    width = nw + 9 + (12 + 13 * (len(plug_items) - 1) if plug_items else 0) + 12
    hdr += "Adjusted".rjust(width - len(hdr))
    out.append(hdr)
    for r in res["rows"]:
        row = r["quoter"].ljust(nw) + money(r["original"]).rjust(9)
        for n, i in enumerate(plug_items):
            v = sum((p["amount"] for p in r["plugs"] if p["item"] == i), Decimal("0"))
            row += money(v).rjust(12 if n == 0 else 13)
        row += (money(r["adjusted"]) if r["adjusted"] is not None else "not ranked").rjust(12)
        out.append(row)
    out += ["", "Plug reasons"]
    for r in res["rows"]:
        for p in r["plugs"]:
            out.append(f"- {r['quoter']} {p['item']}: {p['reason']}")
        for u in r["unresolved"]:
            out.append(f"- {r['quoter']} {u['item']}: {u['status']}; no other quote and no allowance: UNPRICED GAP, not ranked")
    if res["lumps"]:
        out += ["", "Lump sums (levelled as quoted; the buyer must confirm each covers the full scope quantity)"]
        for l in res["lumps"]:
            out.append(f"- {l['quoter']} {l['item']}: lump sum {money(l['amount'])} for the whole item "
                       f"(scope {qty_str(l['scope_qty'])} {l['unit']}); not treated as a quantity shortfall")
    if res["revisions"]:
        out += ["", "Revised quote rows (every row is kept; one is used)"]
        for v in res["revisions"]:
            def d(x):
                bits = [f"row {x['position']}", x["status"]] + ([f"revision {x['revision']}"] if x["revision"] not in (None, "") else []) \
                       + ([str(x["date"])] if x["date"] else []) + [money(x["amount"])]
                return " ".join(str(b) for b in bits)
            out.append(f"- {v['quoter']} {v['item']}: used {d(v['used'])} ({v['rule']}); superseded "
                       + "; ".join(d(x) for x in v["superseded"]))
    out.append("")
    if not res["ranking"]:
        out.append("Ranking by adjusted total: none (every quote has an unpriced gap, so none is ranked).")
        return "\n".join(out) + "\n"
    out.append("Ranking by adjusted total: " + "; ".join(
        f"{r['rank']} {r['quoter']} {money(r['adjusted'])}" for r in res["ranking"]))
    for t in ties(res):
        out.append(f"Tie on adjusted total {money(t['adjusted'])}: {', '.join(t['quoters'])}. "
                   "Equal totals are listed by original total, then by name; the buyer decides between them.")
    cmp_line, rec = summary_lines(res)
    out.append(cmp_line)
    out.append(rec)
    return "\n".join(out) + "\n"


_NUM = re.compile(r"\d[\d,]*\.\d{2}")


def figures_in(text: str) -> set[str]:
    """Money-shaped figures (with cents) in a text, normalised to plain digits (commas removed)."""
    return {x.replace(",", "") for x in _NUM.findall(text)}


def allowed_figures(res: dict) -> set[str]:
    f = set()
    for r in res["rows"]:
        f.add(money(r["original"]).replace(",", ""))
        if r["adjusted"] is not None:
            f.add(money(r["adjusted"]).replace(",", ""))
        for p in r["plugs"]:
            f.add(money(p["amount"]).replace(",", ""))
    for a in res["alternatives"]:
        f.add(money(a["amount"]).replace(",", ""))
    f |= figures_in(render_sheet(res))
    return f


def unknown_figures(text: str, res: dict, extra_sources: tuple[str, ...] = ()) -> list[str]:
    """Figures in an agent draft that code did not produce (definition of done, brief section 5).

    `extra_sources` are texts built from the input pack (for example rates and quoted amounts)
    that the draft may legitimately repeat.
    """
    ok = allowed_figures(res)
    for t in extra_sources:
        ok |= figures_in(t)
    return sorted(x for x in figures_in(text) if x not in ok)


def check_levelling(res: dict, data: dict) -> dict:
    """Code checks behind the spec's Check step (no figure changes).
    plugs_without_rule: a plug that names no gap-fill rule; alternatives_inside: a quoter whose adjusted total differs
    from its included lines plus its plugs (an alternative or provisional sum leaked in;
    excluded and silent amounts, even if stated, are not treated as included); alternatives: the lines
    kept outside; provisional: quoters with an open clarification (input key `clarifications`, status open)."""
    no_rule = [{"quoter": r["quoter"], "item": p["item"]} for r in res["rows"] for p in r["plugs"] if not p.get("rule")]
    inside = []
    scope = set(res["items"])
    for r in res["rows"]:
        if r["adjusted"] is None:
            continue
        # Only included lines count as inside the comparison. Excluded or silent lines
        # are plugged, not counted as included, even when they carry a stated amount
        # (spec: status included / excluded / silent; rule 3 plugs excluded/silent;
        # rule 4 keeps alternatives and provisionals out of the adjusted total).
        used = res.get("used_rows") or [x for x in data["quotes"] if x["status"] not in ("alternative", "provisional")]
        incl = sum((quoted_amount(x, res["scope"][x["item"]]) for x in used
                    if x["quoter"] == r["quoter"] and x["item"] in scope and x["status"] == "included"), Decimal("0"))
        if incl + sum((p["amount"] for p in r["plugs"]), Decimal("0")) != r["adjusted"]:
            inside.append(r["quoter"])
    prov = {}
    for c in data.get("clarifications", []):
        if str(c.get("status", "open")).lower() == "open":
            prov.setdefault(c["quoter"], []).append({"item": c.get("item", ""), "text": c.get("text", "")})
    provisional = [{"quoter": k, "open": v} for k, v in prov.items()]
    return {"plugs_without_rule": no_rule, "alternatives_inside": inside, "alternatives": res["alternatives"],
            "provisional": provisional, "ok": not (no_rule or inside)}


def gaps(data: dict) -> list[dict]:
    """Gaps visible in the pack before any calculation: excluded, silent or short-quantity lines."""
    scope = {s["item"]: s for s in data["scope"]}
    quoters = list(dict.fromkeys(r["quoter"] for r in data["quotes"]))
    have, _ = select_rows(data)
    out = []
    for qr in quoters:
        for item, s in scope.items():
            r = have.get((qr, item))
            st = r["status"] if r else "silent"
            if st in GAP_STATUSES:
                out.append({"quoter": qr, "item": item, "gap": st})
            elif r.get("qty") not in (None, "") and D(r["qty"]) < D(s["qty"]) and not is_lump(r, s):
                quoted, scope_q = D(r["qty"]), D(s["qty"])
                # qty_gap is computed here so a study draft never has to subtract (fallback1 invented "100 = 1200-1100")
                out.append({"quoter": qr, "item": item, "gap": "short quantity",
                            "quoted_qty": qty_str(quoted), "scope_qty": qty_str(scope_q),
                            "qty_gap": qty_str(scope_q - quoted), "unit": s["unit"]})
    return out
