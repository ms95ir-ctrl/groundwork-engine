"""Meeting-minutes action tracker (spec PR #55 + v2). Star tool of the meeting-room department.

Code calculates (calc.py), the agent drafts, the chair signs off.
"""
import importlib.util
import json
import pathlib
import re

from engine.contract import Finding, RunContext, SignOff, Step, Tool

HERE = pathlib.Path(__file__).parent
_s = importlib.util.spec_from_file_location("mr_tracker_calc_tool", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s)
_s.loader.exec_module(calc)

DEMO = json.loads((HERE / "fixtures" / "demo.json").read_text())
CANNED = json.loads((HERE / "fixtures" / "demo_proposals.json").read_text())

CONFIRM = "Confirm closure"
REJECT = "Reject match (stays open)"
ACK = "Acknowledge: nothing to confirm, stays open"
AGENDA_OK, AGENDA_LATER = "Confirm agenda", "Edit later"


def _proposal(ctx: RunContext, name: str, data) -> dict:
    """Agent proposal: JSON from the model if it gave JSON, else the canned demo answer.

    Demo (mock) mode returns prose, so the canned proposal for the spec's synthetic minutes is used;
    code checks it exactly as it would check a live answer.
    """
    text = ctx.llm(name, data)
    key = {"read_minutes": "actions", "match_replies": "matches"}[name]
    out = None
    m = re.search(r"\{.*\}", text, re.S)
    if m and not text.startswith("[mock draft"):
        try:
            out = json.loads(m.group(0))
        except ValueError:
            out = None
    if isinstance(out, dict) and isinstance(out.get(key), list):
        return {"source": "model", "draft": text, **out}
    rp = ((ctx.input or {}).get("replay") or {}).get(name)
    if rp is not None:  # a project run carries its own code-built proposal; the demo's answer is never used on it
        ctx.finding(Finding("info", f"Demo mode: project replay proposal for {name}",
                            "No model JSON was returned; the project's code-built proposal was used. Code checks it the same way."))
        return {"source": "replay", "draft": text, **rp}
    ctx.finding(Finding("info", f"Demo mode: canned proposal for {name}",
                        "No model JSON was returned; the canned answer for the synthetic minutes was used. Code checks it the same way."))
    return {"source": "canned", "draft": text, **CANNED[name]}


class MinutesActionTracker(Tool):
    id = "meeting-room.minutes-action-tracker"
    department = "meeting-room"
    signoff_by = "Chair"

    MAX_CHAIR = 4  # chair steps chair_1..chair_4: one per action with candidate evidence, in minutes order

    @staticmethod
    def candidates(ctx) -> list[str]:
        """Action ids the chair decides: those with a later document as candidate evidence, in the minutes' order."""
        rows = {r["id"]: r for r in ctx.results["count_overdue"]["rows"]}
        order = [a["id"] for a in ctx.results["check_cited_text"]["actions"]]
        return [aid for aid in order if aid in rows and rows[aid]["evidence_doc"] is not None
                and rows[aid]["days_vs_due"] is not None]

    # ---- inputs -------------------------------------------------------------
    @staticmethod
    def _inp(ctx):
        i = ctx.input or {}
        return (i.get("minutes") or DEMO["minutes"], i.get("documents") or DEMO["documents"],
                i.get("as_of") or DEMO["as_of"])

    # ---- steps --------------------------------------------------------------
    def steps(self):
        def read_minutes(ctx):
            minutes, _docs, as_of = self._inp(ctx)
            return _proposal(ctx, "read_minutes", {"minutes": minutes, "as_of": as_of})

        def match_replies(ctx):
            minutes, docs, as_of = self._inp(ctx)
            later = [d for d in docs if d["date"] > minutes["date"]]
            return _proposal(ctx, "match_replies", {"actions": ctx.results["read_minutes"]["actions"],
                                                    "documents": later, "as_of": as_of})

        def check_cited_text(ctx):
            minutes, docs, _ = self._inp(ctx)
            res = calc.check_cited_text(ctx.results["read_minutes"]["actions"],
                                        ctx.results["match_replies"]["matches"], minutes, docs)
            for d in res["dropped"]:
                ctx.finding(Finding("medium", f"Cited text dropped ({d['kind']} {d['id']})", d["reason"]))
            return {"actions": res["actions"], "matches": res["matches"], "dropped": res["dropped"],
                    "verified_actions": len(res["actions"]), "verified_matches": len(res["matches"])}

        def count_overdue(ctx):
            minutes, _docs, as_of = self._inp(ctx)
            chk = ctx.results["check_cited_text"]
            rows = calc.compute_rows(chk["actions"], chk["matches"], as_of)
            for r in rows:
                if r["due"] is None:
                    ctx.finding(Finding("low", f"Action {r['id']}: due date not found",
                                        "No overdue figure is computed."))
            c = calc.counts(rows)
            return {"rows": rows, "counts": c,
                    "count_line": calc.count_line(c, minutes["id"], minutes["date"], as_of)}

        def chair_step(k):
            def run(ctx):
                minutes, _d, as_of = self._inp(ctx)
                aid = self.candidates(ctx)[k - 1]
                row = next((r for r in ctx.results["count_overdue"]["rows"] if r["id"] == aid), None)
                if row is None or row["evidence_doc"] is None or row["days_vs_due"] is None:
                    return SignOff(f"Action {aid}: no candidate evidence to confirm.",
                                   shows={"action": aid, "row": row}, options=[ACK])
                return SignOff(
                    f"Action {aid}: does the later document complete the action? Confirm closure, or reject the match (stays open).",
                    shows={"action": aid, "minutes_id": minutes["id"], "minutes_quote": row["quote"],
                           "owner": row["owner"], "due": row["due"],
                           "evidence": {"doc_id": row["evidence_doc"], "date": row["evidence_date"],
                                        "cited_text": row["evidence_quote"]},
                           "days_vs_due": row["days_vs_due_text"], "as_of": as_of,
                           "if_rejected_overdue_days": calc.compute_rows(
                               [a for a in ctx.results["check_cited_text"]["actions"] if a["id"] == aid],
                               ctx.results["check_cited_text"]["matches"], as_of, {aid: "reject"})[0]["overdue_days"]},
                    options=[CONFIRM, REJECT])
            return run

        def recalc_after_chair(ctx):
            minutes, _d, as_of = self._inp(ctx)
            chk = ctx.results["check_cited_text"]
            dec = {}
            for k, aid in enumerate(self.candidates(ctx)[:self.MAX_CHAIR], 1):
                a = ctx.answers.get(f"chair_{k}")
                if a == CONFIRM:
                    dec[aid] = "confirm"
                elif a == REJECT:
                    dec[aid] = "reject"
            rows = calc.compute_rows(chk["actions"], chk["matches"], as_of, dec)
            c = calc.counts(rows)
            for r in rows:
                if r["status"].startswith("Open") and r["overdue_days"]:
                    sev = "high" if r["overdue_days"] >= 28 else "medium"
                    ctx.finding(Finding(sev, f"Action {r['id']} open and overdue {r['overdue_days']} days",
                                        f"{r['owner']}, due {r['due']}, as of {as_of}."))
                elif r["status"] == "Open \u2014 evidence not found":
                    ctx.finding(Finding("info", f"Action {r['id']}: evidence not found", r["quote"]))
            return {"decisions": dec, "rows": rows, "counts": c, "agenda_rows": calc.agenda_rows(rows),
                    "count_line": calc.count_line(c, minutes["id"], minutes["date"], as_of)}

        def draft_agenda(ctx):
            r = ctx.results["recalc_after_chair"]
            data = {"agenda_rows": r["agenda_rows"], "count_line": r["count_line"]}
            text = ctx.llm("draft_agenda", data)
            bad = calc.foreign_numbers(text, data)
            if bad:
                ctx.finding(Finding("high", "Agenda draft contains figures not in the code result", ", ".join(bad)))
            return text

        def chair_agenda(ctx):
            r = ctx.results["recalc_after_chair"]
            return SignOff("Confirm the open-actions agenda section? Either choice ends the run.",
                           shows={"draft": ctx.results["draft_agenda"], "agenda_rows": r["agenda_rows"],
                                  "count_line": r["count_line"]},
                           options=[AGENDA_OK, AGENDA_LATER])

        steps = [
            Step("read_minutes", "Read minutes, list actions (ai)", "agent", read_minutes),
            Step("match_replies", "Match replies to actions (ai)", "agent", match_replies),
            Step("check_cited_text", "Check cited text (calculated by code)", "code", check_cited_text),
            Step("count_overdue", "Count overdue days (calculated by code)", "code", count_overdue),
        ]
        for k in range(1, self.MAX_CHAIR + 1):
            steps.append(Step(f"chair_{k}", f"Chair decides matched action {k}", "human", chair_step(k),
                              when=lambda ctx, k=k: len(self.candidates(ctx)) >= k))
        steps += [
            Step("recalc_after_chair", "Recount after chair decisions (calculated by code)", "code", recalc_after_chair),
            Step("draft_agenda", "Draft next agenda (ai)", "agent", draft_agenda),
            Step("chair_agenda", "Chair confirms agenda", "human", chair_agenda),
        ]
        return steps
