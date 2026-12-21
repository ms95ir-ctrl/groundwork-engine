"""Lindenhof Office Building (superstructure). Fictional project, figures per projects/SOURCES.md.

About 12,000 m2 BGF, 6 storeys and a basement, reinforced-concrete frame, unitised facade, medium standard.
Building cost per m2 is the marked assumption in SOURCES.md (BKI value not public).
Story: facade supplier late (late start), drywall slowed by a client layout change (overrun).
"""
import datetime as dt

from common import Act, Spec, tie_ends, write

A = Act
acts = [
    A("L001", "Mobilisation, site setup and tower crane", "Prelims", 15, [], 1, "ls", 420000, "Site management"),
    A("L002", "Site overheads, time-related", "Prelims", 450, ["L001"], 21, "month", 95000, "Site management"),
    A("L003", "Hoarding and site logistics", "Prelims", 5, ["L001"], 1, "ls", 85000, "Logistics"),
    A("L005", "Bored pile retaining wall", "Substructure", 30, ["L001"], 1900, "m2", 310, "Piling"),
    A("L004", "Basement excavation", "Substructure", 25, ["L005", "L003"], 14500, "m3", 24, "Earthworks"),
    A("L006", "Raft foundation incl. formwork", "Substructure", 30, ["L004"], 1650, "m3", 360, "Concrete gang"),
    A("L007", "Basement walls incl. formwork", "Substructure", 30, ["L006"], 620, "m3", 690, "Concrete gang"),
    A("L008", "Basement joint sealing (white tank)", "Substructure", 15, ["L007"], 1, "ls", 145000, "Waterproofing"),
    A("L009", "Reinforcement, supply and fix", "Frame", 220, ["L006"], 1420, "t", 1450, "Steel fixers"),
    A("L010", "Ground floor slab and columns", "Frame", 25, ["L006"], 540, "m3", 520, "Concrete gang"),
    A("L011", "Frame levels 1-2", "Frame", 40, ["L010"], 1050, "m3", 560, "Concrete gang"),
    A("L012", "Frame levels 3-4", "Frame", 40, ["L011"], 1050, "m3", 560, "Concrete gang"),
    A("L013", "Frame levels 5-6", "Frame", 40, ["L012"], 1050, "m3", 560, "Concrete gang"),
    A("L014", "Roof slab and plant deck", "Frame", 20, ["L013"], 380, "m3", 560, "Concrete gang"),
    A("L015", "Cores and stairs", "Frame", 120, ["L010"], 1, "ls", 465000, "Concrete gang"),
    A("L016", "Topping out", "Milestones", 0, ["L014", "L015"], 0, "nr", 0, "-", valuation_line=False, milestone=True),
    A("L020", "Unitised facade north and east, supply and install", "Envelope", 45, ["L012"], 3300, "m2", 900, "Facade", late_start=20),
    A("L021", "Unitised facade south and west, supply and install", "Envelope", 45, ["L020"], 3300, "m2", 900, "Facade"),
    A("L022", "Roofing and green roof", "Envelope", 25, ["L014"], 2100, "m2", 165, "Roofing"),
    A("L030", "HVAC first fix", "Services", 80, ["L012"], 12000, "m2", 210, "HVAC"),
    A("L031", "Electrical first fix", "Services", 80, ["L012"], 12000, "m2", 145, "Electrical"),
    A("L032", "Plumbing and sprinklers", "Services", 70, ["L012"], 12000, "m2", 85, "Plumbing"),
    A("L033", "Lifts, supply and install", "Services", 40, ["L014", "L015"], 4, "nr", 165000, "Lifts"),
    A("L035", "HVAC second fix and plant", "Services", 35, ["L043"], 12000, "m2", 60, "HVAC"),
    A("L036", "Electrical second fix and lighting", "Services", 35, ["L043"], 12000, "m2", 70, "Electrical"),
    A("L034", "Building management system and controls", "Services", 25, ["L035", "L036"], 1, "ls", 520000, "Controls"),
    A("L041", "Screed", "Fit-out", 40, ["L030", "L031", "L032"], 10400, "m2", 32, "Screed"),
    A("L040", "Drywall partitions", "Fit-out", 45, ["L021", "L041"], 9800, "m2", 68, "Drywall", overrun=12),
    A("L042", "Raised access floor", "Fit-out", 40, ["L041"], 7800, "m2", 75, "Flooring"),
    A("L043", "Suspended ceilings", "Fit-out", 35, ["L040"], 8900, "m2", 62, "Ceilings"),
    A("L044", "Doors and joinery", "Fit-out", 30, ["L040"], 1, "ls", 610000, "Joinery"),
    A("L045", "Floor finishes", "Fit-out", 35, ["L042"], 10400, "m2", 48, "Flooring"),
    A("L046", "Painting", "Fit-out", 35, ["L043"], 21000, "m2", 9.5, "Painting"),
    A("L047", "Sanitary fit-out", "Fit-out", 25, ["L040"], 1, "ls", 285000, "Plumbing"),
    A("L050", "External works and landscaping", "External", 40, ["L021"], 2600, "m2", 115, "Landscaping"),
    A("L060", "Testing and commissioning", "Completion", 20, ["L034", "L033", "L044", "L045", "L046", "L047"], 1, "ls", 240000, "Commissioning"),
    A("L061", "Snagging and handover", "Completion", 15, ["L060", "L050"], 1, "ls", 120000, "Site management"),
    A("L062", "Practical completion", "Milestones", 0, ["L061"], 0, "nr", 0, "-", valuation_line=False, milestone=True),
]

tie_ends(acts, {"L061": ["L002"], "L060": ["L008", "L022"], "L016": ["L009"], "L022": ["L016"]})

SPEC = Spec(
    id="lindenhof-office",
    name="Lindenhof Office Building",
    sector="superstructure",
    description="Six-storey office building with a basement, about 12,000 m2 gross floor area, reinforced-concrete frame, "
                "unitised facade, medium standard.",
    location="Lindenhof quarter, Leipzig (fictional site)",
    parties={"client": "Lindenhof Projektgesellschaft mbH", "contractor": "Asmus Hochbau GmbH",
             "engineer": "Pfeiffer Lorenz Architekten und Ingenieure"},
    people=[
        {"id": "P1", "name": "Henrik Asmus", "role": "Project manager", "organisation": "Asmus Hochbau GmbH"},
        {"id": "P2", "name": "Lea Brückner", "role": "Site manager", "organisation": "Asmus Hochbau GmbH"},
        {"id": "P3", "name": "Tobias Fenske", "role": "Quantity surveyor", "organisation": "Asmus Hochbau GmbH"},
        {"id": "P4", "name": "Mira Okafor", "role": "Planner", "organisation": "Asmus Hochbau GmbH"},
        {"id": "P5", "name": "Clemens Pfeiffer", "role": "Architect, site supervision", "organisation": "Pfeiffer Lorenz Architekten und Ingenieure"},
        {"id": "P6", "name": "Dana Vossberg", "role": "Client representative", "organisation": "Lindenhof Projektgesellschaft mbH"},
    ],
    contract={"form": "VOB/B general contractor contract, unit prices", "retention_percent": 5,
              "interim_payment_days": 21, "final_payment_days": 30, "notice_rule_pack": "VOB-B-2016-para6-lab-v1",
              "notice_note": "VOB/B 6(1): notice of hindrance without undue delay, in writing; the demo uses a lab day count"},
    start=dt.date(2025, 9, 1),
    data_date=dt.date(2026, 11, 30),
    maturity_word="Fit-out",
    objectives=[
        {"id": "O1", "text": "Practical completion before the tenant's move-in date", "measure": "forecast completion vs baseline completion", "activity": "L062", "tool": "planner.monthly-update-review"},
        {"id": "O2", "text": "Building cost within budget", "measure": "forecast final account vs contract sum", "tool": "qs-office.budget-against-forecast"},
        {"id": "O3", "text": "Client changes priced and agreed before they are built", "measure": "changes built without an agreed price", "tool": "contracts.change-register"},
        {"id": "O4", "text": "Facade watertight before winter fit-out", "measure": "facade finish date vs 2026-11-30", "activity": "L021", "target": "2026-11-30"},
    ],
    acts=acts,
    extra={
        "changes": [
            {"id": "V01", "title": "Client layout change on floors 3 and 4 (partitions moved)", "activity": "L040", "unit": "m2", "qty": 1150, "rate_eur": 74, "instructed": "2026-09-28", "status": "disputed"},
            {"id": "V02", "title": "Additional floor boxes for the tenant's IT", "activity": "L042", "unit": "nr", "qty": 240, "rate_eur": 145, "instructed": "2026-08-17", "status": "agreed"},
            {"id": "V03", "title": "Facade panel colour change after sample approval", "activity": "L020", "unit": "ls", "qty": 1, "rate_eur": 28000, "instructed": "2026-05-11", "status": "agreed"},
            {"id": "V04", "title": "Lobby flooring upgraded to natural stone", "activity": "L045", "unit": "m2", "qty": 320, "rate_eur": 165, "instructed": "2026-10-19", "status": "pending"},
            {"id": "V05", "title": "Extra sprinkler heads for the changed layout", "activity": "L032", "unit": "nr", "qty": 85, "rate_eur": 210, "instructed": "2026-10-05", "status": "pending"},
            {"id": "V06", "title": "Acoustic upgrade to meeting rooms", "activity": "L040", "unit": "m2", "qty": 420, "rate_eur": 38, "instructed": "2026-07-13", "status": "agreed"},
        ],
        "materials_on_site": [
            {"id": "MOS-1", "description": "Unitised facade units stored on site", "unit": "nr", "qty": 24, "rate_eur": 9500},
            {"id": "MOS-2", "description": "Raised floor panels delivered", "unit": "m2", "qty": 1800, "rate_eur": 42},
        ],
    },
)

if __name__ == "__main__":
    print(write(SPEC))
