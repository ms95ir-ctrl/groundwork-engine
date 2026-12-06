"""Mainfeld Data Centre FRA-M1 (high-tech). Fictional project, figures per projects/SOURCES.md.

10 MW IT load, air-cooled, one building. Cost from the sourced Frankfurt cost per watt, split by the sourced
ranges (electrical 40-50 %, mechanical 15-25 %, shell and core 15-20 %).
Story: the client's pre-ordered transformers arrive 9 months late (the supplier moved the date in November), which
moves energisation and completion; the generators are not ordered yet (procurement warning); frame on time.
"""
import datetime as dt

from common import Act, Spec, tie_ends, write

A = Act
acts = [
    A("M001", "Mobilisation and site setup", "Prelims", 15, [], 1, "ls", 950000, "Site management"),
    A("M002", "Site overheads, time-related", "Prelims", 480, ["M001"], 24, "month", 310000, "Site management"),
    A("M003", "Site clearance and earthworks", "Shell and core", 25, ["M001"], 38000, "m3", 14, "Earthworks"),
    A("M004", "Bored piles", "Shell and core", 40, ["M003"], 420, "nr", 6800, "Piling"),
    A("M005", "Ground beams and ground slab", "Shell and core", 40, ["M004"], 4200, "m3", 410, "Concrete gang"),
    A("M006", "Precast frame erection", "Shell and core", 60, ["M005"], 1, "ls", 5900000, "Precast erection"),
    A("M007", "Reinforcement to in-situ works", "Shell and core", 120, ["M005"], 1300, "t", 1450, "Steel fixers"),
    A("M008", "Roof and cladding", "Shell and core", 50, ["M006"], 9600, "m2", 260, "Envelope", overrun=4),
    A("M009", "Internal walls and fire compartments", "Shell and core", 45, ["M008"], 11000, "m2", 95, "Drywall"),
    A("M010", "Data hall floors and finishes", "Shell and core", 30, ["M009"], 5600, "m2", 180, "Flooring"),
    A("M011", "Office and ancillary block", "Shell and core", 90, ["M006"], 1, "ls", 1750000, "Fit-out"),
    A("M012", "Loading bay, goods lift and stores", "Shell and core", 30, ["M008"], 1, "ls", 680000, "Fit-out"),
    A("M028", "Cable containment and trays", "Electrical", 50, ["M009"], 6200, "m", 95, "Electrical"),
    A("M029", "Generator fuel tanks and fuel pipework", "Electrical", 25, ["M005"], 1, "ls", 940000, "Mechanical"),
    # client pre-order (free issue): planned on site end of March 2027; in November 2026 the supplier moved delivery to December 2027
    A("M019", "Transformers 110/20 kV, manufacture and delivery (client pre-order)", "Electrical", 261, [], 2, "nr", 0, "-",
      overrun=190, valuation_line=False, overrun_known_from="2026-11-09"),
    A("M020", "HV substation 110/20 kV with 2 transformers, install", "Electrical", 20, ["M005", "M019"], 2, "nr", 3600000, "HV"),
    A("M021", "MV switchgear 20 kV", "Electrical", 25, ["M009"], 1, "ls", 4200000, "Electrical"),
    A("M022", "LV switchboards", "Electrical", 30, ["M021"], 1, "ls", 5600000, "Electrical"),
    A("M023", "UPS systems, 10 MW", "Electrical", 40, ["M010"], 1, "ls", 9500000, "Electrical"),
    A("M024", "Standby generators 2.5 MVA", "Electrical", 30, ["M005"], 6, "nr", 1150000, "Electrical"),
    A("M025", "Busbars and power cabling", "Electrical", 80, ["M022"], 1, "ls", 8400000, "Electrical"),
    A("M026", "Earthing, lightning protection, small power and lighting", "Electrical", 60, ["M009"], 1, "ls", 2600000, "Electrical"),
    A("M027", "Energisation", "Milestones", 0, ["M020", "M021", "M022"], 0, "nr", 0, "-", valuation_line=False, milestone=True),
    A("M030", "Chillers", "Mechanical", 30, ["M008"], 4, "nr", 1250000, "Mechanical"),
    A("M031", "Computer-room air handlers", "Mechanical", 30, ["M010"], 48, "nr", 62000, "Mechanical"),
    A("M032", "Chilled-water pipework", "Mechanical", 90, ["M008"], 1, "ls", 6200000, "Mechanical"),
    A("M033", "Dry coolers", "Mechanical", 25, ["M008"], 8, "nr", 420000, "Mechanical"),
    A("M034", "Ventilation and smoke extract", "Mechanical", 40, ["M009"], 1, "ls", 1900000, "Mechanical"),
    A("M035", "Water treatment and make-up water", "Mechanical", 20, ["M032"], 1, "ls", 520000, "Mechanical"),
    A("M036", "Hot-aisle containment", "Mechanical", 25, ["M031"], 96, "nr", 9500, "Mechanical"),
    A("M044", "Roads, parking and drainage", "External", 35, ["M043"], 5200, "m2", 120, "Civils"),
    A("M040", "Fire detection and gas suppression", "Systems", 40, ["M010"], 1, "ls", 3100000, "Fire"),
    A("M041", "Building and power management controls", "Systems", 40, ["M025", "M032"], 1, "ls", 2700000, "Controls"),
    A("M042", "Security and access control", "Systems", 30, ["M009"], 1, "ls", 1400000, "Security"),
    A("M043", "External works and fencing", "External", 40, ["M008"], 1, "ls", 1800000, "Landscaping"),
    A("M050", "Integrated systems test (commissioning levels 1-5)", "Commissioning", 50,
      ["M027", "M023", "M024", "M029", "M036", "M041", "M040"], 1, "ls", 2300000, "Commissioning"),
    A("M051", "Handover and documentation", "Commissioning", 15, ["M050"], 1, "ls", 450000, "Site management"),
    A("M052", "Ready for service", "Milestones", 0, ["M051"], 0, "nr", 0, "-", valuation_line=False, milestone=True),
]

tie_ends(acts, {"M051": ["M002", "M011", "M044"], "M043": ["M007"], "M025": ["M028"], "M050": ["M012", "M026", "M030", "M033", "M034", "M035", "M042"]})

SPEC = Spec(
    id="mainfeld-datacentre",
    name="Mainfeld Data Centre FRA-M1",
    sector="high-tech",
    description="Air-cooled data centre with 10 MW IT load in one building: data halls, HV substation, UPS, "
                "standby generators, chilled-water cooling, office block.",
    location="Mainfeld business park, Frankfurt region (fictional site)",
    parties={"client": "Mainfeld Digital Infrastructure GmbH", "contractor": "Kessler Rao Bau GmbH",
             "engineer": "Thalberg Engineering Partners"},
    people=[
        {"id": "P1", "name": "Priya Rao", "role": "Project manager", "organisation": "Kessler Rao Bau GmbH"},
        {"id": "P2", "name": "Stefan Kessler", "role": "Site manager", "organisation": "Kessler Rao Bau GmbH"},
        {"id": "P3", "name": "Nadine Oswald", "role": "Quantity surveyor", "organisation": "Kessler Rao Bau GmbH"},
        {"id": "P4", "name": "Emre Yilmaz", "role": "Planner", "organisation": "Kessler Rao Bau GmbH"},
        {"id": "P5", "name": "Frauke Thalberg", "role": "Commissioning manager", "organisation": "Thalberg Engineering Partners"},
        {"id": "P6", "name": "Bastian Ruhland", "role": "Client delivery director", "organisation": "Mainfeld Digital Infrastructure GmbH"},
    ],
    contract={"form": "VOB/B construction contract, unit prices and lump sums", "retention_percent": 5,
              "interim_payment_days": 21, "final_payment_days": 30, "notice_rule_pack": "VOB-B-2016-para6-lab-v1",
              "notice_note": "VOB/B 6(1): notice of hindrance without undue delay, in writing; the demo uses a lab day count",
              "cost_basis": "10 MW x 11.6 m USD per MW x 0.92 EUR/USD = about 106.7 m EUR (SOURCES.md); line items below"},
    start=dt.date(2026, 4, 1),
    data_date=dt.date(2026, 11, 30),
    maturity_word="Shell and core",
    objectives=[
        {"id": "O1", "text": "Ready for service on the date promised to the tenant", "measure": "forecast ready-for-service vs baseline", "activity": "M052", "tool": "planner.monthly-update-review"},
        {"id": "O2", "text": "Energise the building in time for commissioning", "measure": "forecast energisation vs integrated test start", "activity": "M027"},
        {"id": "O3", "text": "Every long-lead item ordered in time", "measure": "packages whose order date + lead time is after the need date", "tool": "buyer.procurement-schedule"},
        {"id": "O4", "text": "Stay within budget", "measure": "forecast final account vs contract sum", "tool": "qs-office.budget-against-forecast"},
    ],
    acts=acts,
    extra={
        "changes": [
            {"id": "V01", "title": "Temporary power generation while the grid connection is late", "activity": "M020", "unit": "wk", "qty": 16, "rate_eur": 14500, "instructed": "2026-10-12", "status": "pending"},
            {"id": "V02", "title": "Extra piles in unsuitable ground", "activity": "M004", "unit": "nr", "qty": 18, "rate_eur": 6800, "instructed": "2026-06-08", "status": "agreed"},
            {"id": "V03", "title": "Client change to the UPS topology (distributed redundant)", "activity": "M023", "unit": "ls", "qty": 1, "rate_eur": 420000, "instructed": "2026-09-21", "status": "disputed"},
            {"id": "V04", "title": "Additional cable trays for the client's fibre", "activity": "M028", "unit": "m", "qty": 900, "rate_eur": 95, "instructed": "2026-10-26", "status": "agreed"},
            {"id": "V05", "title": "Larger chillers for liquid-cooling readiness", "activity": "M030", "unit": "nr", "qty": 1, "rate_eur": 1380000, "instructed": "2026-11-09", "status": "pending"},
            {"id": "V06", "title": "Storage of client-supplied switchgear", "activity": "M021", "unit": "wk", "qty": 10, "rate_eur": 3200, "instructed": "2026-08-24", "status": "agreed"},
        ],
        "materials_on_site": [
            {"id": "MOS-1", "description": "LV switchboard sections delivered", "unit": "nr", "qty": 6, "rate_eur": 180000},
            {"id": "MOS-2", "description": "Computer-room air handlers delivered", "unit": "nr", "qty": 12, "rate_eur": 52000},
        ],
    },
)

if __name__ == "__main__":
    print(write(SPEC))
