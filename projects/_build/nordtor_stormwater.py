"""Nordtor Stormwater Upgrade (infrastructure). Fictional project, figures per projects/SOURCES.md.

Rates: concrete and reinforcement from the sourced material prices plus labour; pipe lines from the
sourced DN 600 / DN 1000 pipe prices plus trench, shoring and reinstatement (assumption, see SOURCES.md).
Story: groundwater in the tank excavation (overrun), utility diversions late, sewer crew ahead.
"""
import datetime as dt

from common import Act, Spec, tie_ends, write

A = Act
acts = [
    A("N001", "Mobilisation and site compound", "Prelims", 10, [], 1, "ls", 180000, "Site management"),
    A("N002", "Site overheads, time-related", "Prelims", 290, ["N001"], 15, "month", 34000, "Site management"),
    A("N003", "Traffic management and fencing", "Prelims", 5, ["N001"], 1, "ls", 95000, "Traffic management"),
    A("N004", "Topographic and utility survey", "Enabling", 8, ["N001"], 1, "ls", 28000, "Survey"),
    A("N005", "Topsoil strip and stockpile", "Enabling", 6, ["N003"], 7200, "m2", 4.2, "Earthworks"),
    A("N006", "Utility diversions (water, telecom)", "Enabling", 25, ["N004"], 1, "ls", 120000, "Utilities", overrun=5),
    A("N010", "Sheet piling to tank excavation", "Tank", 30, ["N005"], 2400, "m2", 165, "Piling"),
    A("N011", "Dewatering wells, install and run", "Tank", 10, ["N010"], 1, "ls", 185000, "Earthworks"),
    A("N012", "Bulk excavation, tank", "Tank", 35, ["N011"], 11500, "m3", 22, "Earthworks", overrun=18),
    A("N013", "Blinding concrete", "Tank", 5, ["N012"], 1250, "m2", 18, "Concrete gang 1"),
    A("N014", "Reinforcement to tank, supply and fix", "Tank", 110, ["N013"], 380, "t", 1450, "Steel fixers"),
    A("N015", "Base slab concrete incl. formwork", "Tank", 30, ["N013"], 1150, "m3", 330, "Concrete gang 1"),
    A("N016", "Tank walls concrete incl. formwork", "Tank", 60, ["N015"], 1050, "m3", 640, "Concrete gang 1", overrun=6),
    A("N017", "Roof slab concrete incl. formwork", "Tank", 40, ["N016"], 620, "m3", 560, "Concrete gang 1"),
    A("N018", "Waterproofing and protection board", "Tank", 20, ["N017"], 3100, "m2", 48, "Waterproofing"),
    A("N019", "Penstocks, screens and MEICA install", "Tank", 25, ["N017"], 1, "ls", 410000, "MEICA"),
    A("N020", "Vents and access covers", "Tank", 10, ["N019"], 1, "ls", 95000, "MEICA"),
    A("N021", "Watertightness test", "Tank", 15, ["N018", "N020"], 1, "ls", 38000, "Testing"),
    A("N022", "Backfill around tank", "Tank", 20, ["N021"], 6800, "m3", 19, "Earthworks"),
    A("N023", "Tank benching concrete", "Tank", 15, ["N017"], 140, "m3", 520, "Concrete gang 2"),
    A("N024", "Tank inlet and outlet pipework", "Tank", 15, ["N019"], 1, "ls", 68000, "MEICA"),
    A("N030", "Route B DN 600, ch 0-550, trench and pipe", "Sewer B", 55, ["N006"], 550, "m", 695, "Pipe gang B"),
    A("N031", "Route B DN 600, ch 550-1100, trench and pipe", "Sewer B", 55, ["N030"], 550, "m", 695, "Pipe gang B", overrun=-8),
    A("N032", "Route B manholes DN 1000", "Sewer B", 30, ["N030"], 26, "nr", 4200, "Pipe gang B"),
    A("N033", "Route B road reinstatement", "Sewer B", 35, ["N031", "N032"], 1100, "m", 210, "Surfacing"),
    A("N034", "Route B CCTV survey", "Sewer B", 5, ["N033"], 1100, "m", 6, "Testing"),
    A("N035", "Route B house connections", "Sewer B", 20, ["N032"], 18, "nr", 1900, "Pipe gang B"),
    A("N040", "Route A DN 1000, ch 0-650, trench and pipe", "Sewer A", 75, ["N031"], 650, "m", 1130, "Pipe gang B"),
    A("N041", "Route A manholes DN 1500", "Sewer A", 25, ["N040"], 12, "nr", 6800, "Pipe gang B"),
    A("N042", "Route A road reinstatement", "Sewer A", 30, ["N041"], 650, "m", 260, "Surfacing"),
    A("N043", "Route A CCTV survey", "Sewer A", 5, ["N042"], 650, "m", 6, "Testing"),
    A("N044", "Route A over-pumping during tie-in", "Sewer A", 10, ["N040"], 1, "ls", 22000, "Pipe gang B"),
    A("N050", "Flow-control chamber (vortex valve)", "Chambers", 35, ["N015"], 1, "ls", 285000, "Concrete gang 2"),
    A("N051", "Outfall headwall concrete", "Outfall", 20, ["N006"], 85, "m3", 900, "Concrete gang 2"),
    A("N052", "Outfall erosion protection", "Outfall", 10, ["N051"], 220, "m2", 95, "Earthworks"),
    A("N053", "Connect route A to tank and outfall", "Chambers", 10, ["N043", "N050", "N022"], 1, "ls", 64000, "Pipe gang B"),
    A("N060", "Landscaping and seeding", "Finishing", 20, ["N022"], 5800, "m2", 14, "Landscaping"),
    A("N061", "Commissioning and flow test", "Finishing", 10, ["N053", "N034"], 1, "ls", 42000, "Testing"),
    A("N062", "Handover and demobilisation", "Finishing", 10, ["N060", "N061"], 1, "ls", 30000, "Site management"),
    A("N063", "Completion", "Milestones", 0, ["N062"], 0, "nr", 0, "-", valuation_line=False, milestone=True),
]

tie_ends(acts, {"N062": ["N002"], "N021": ["N014", "N023", "N024"], "N033": ["N035"], "N041": ["N044"], "N053": ["N052"]})

SPEC = Spec(
    id="nordtor-stormwater",
    name="Nordtor Stormwater Upgrade",
    sector="infrastructure",
    description="Closed reinforced-concrete retention tank of 4,800 m3, 1,100 m of DN 600 and 650 m of DN 1000 storm sewer "
                "in open cut, a flow-control chamber and an outfall headwall.",
    location="Nordtor district, Eschenau, Hesse (fictional)",
    parties={"client": "Abwasserverband Eschenau", "contractor": "Brenner und Vogt Tiefbau GmbH",
             "engineer": "Ingenieurbüro Hallstein"},
    people=[
        {"id": "P1", "name": "Katrin Wendel", "role": "Project manager", "organisation": "Brenner und Vogt Tiefbau GmbH"},
        {"id": "P2", "name": "Jonas Reiter", "role": "Site manager", "organisation": "Brenner und Vogt Tiefbau GmbH"},
        {"id": "P3", "name": "Aylin Demir", "role": "Quantity surveyor", "organisation": "Brenner und Vogt Tiefbau GmbH"},
        {"id": "P4", "name": "Holger Brandt", "role": "Planner", "organisation": "Brenner und Vogt Tiefbau GmbH"},
        {"id": "P5", "name": "Dr. Sabine Kroll", "role": "Engineer's site representative", "organisation": "Ingenieurbüro Hallstein"},
        {"id": "P6", "name": "Matthias Lenz", "role": "Client project lead", "organisation": "Abwasserverband Eschenau"},
    ],
    contract={"form": "VOB/B unit-price contract (Einheitspreisvertrag)", "retention_percent": 5,
              "interim_payment_days": 21, "final_payment_days": 30, "notice_rule_pack": "VOB-B-2016-para6-lab-v1",
              "notice_note": "VOB/B 6(1): notice of hindrance without undue delay, in writing; the demo uses a lab day count"},
    start=dt.date(2026, 3, 2),
    data_date=dt.date(2026, 11, 30),
    maturity_word="Construction",
    objectives=[
        {"id": "O1", "text": "Complete by the contract completion date", "measure": "forecast completion vs baseline completion", "activity": "N063", "tool": "planner.monthly-update-review"},
        {"id": "O2", "text": "Stay within the contract sum plus 5 % contingency", "measure": "forecast final account vs contract sum", "tool": "qs-office.budget-against-forecast"},
        {"id": "O3", "text": "No notice or payment deadline missed", "measure": "open notices past their deadline", "tool": "contracts.notice-deadline-tracking"},
        {"id": "O4", "text": "Tank watertight at the first test", "measure": "watertightness test result", "activity": "N021", "result_only": True},
    ],
    acts=acts,
    extra={
        "changes": [
            {"id": "V01", "title": "Additional dewatering for high groundwater in the tank excavation", "activity": "N012", "unit": "wk", "qty": 9, "rate_eur": 6800, "instructed": "2026-06-22", "status": "agreed"},
            {"id": "V02", "title": "Extra excavation of soft spots under the tank base", "activity": "N012", "unit": "m3", "qty": 420, "rate_eur": 31, "instructed": "2026-07-06", "status": "agreed"},
            {"id": "V03", "title": "Relocate telecom duct not shown on the drawings", "activity": "N006", "unit": "ls", "qty": 1, "rate_eur": 18500, "instructed": "2026-04-20", "status": "pending"},
            {"id": "V04", "title": "Additional manhole MH-B27 on route B", "activity": "N032", "unit": "nr", "qty": 1, "rate_eur": 5600, "instructed": "2026-09-14", "status": "agreed"},
            {"id": "V05", "title": "Client-requested widening of the access road", "activity": "N005", "unit": "m2", "qty": 380, "rate_eur": 46, "instructed": "2026-08-03", "status": "disputed"},
            {"id": "V06", "title": "Disposal of contaminated soil (class Z2)", "activity": "N012", "unit": "t", "qty": 260, "rate_eur": 58, "instructed": "2026-07-20", "status": "pending"},
        ],
        "materials_on_site": [
            {"id": "MOS-1", "description": "DN 1000 concrete pipes delivered for route A", "unit": "m", "qty": 120, "rate_eur": 310},
            {"id": "MOS-2", "description": "Penstocks delivered, stored in the compound", "unit": "nr", "qty": 3, "rate_eur": 24000},
        ],
    },
)

if __name__ == "__main__":
    print(write(SPEC))
