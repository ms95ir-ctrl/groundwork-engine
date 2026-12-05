# Planted problems: planner.programme-quality-check (Northgate Stormwater Upgrade)

Fictional project. The programme in `evals/northgate/planner.programme-quality-check/programme.csv` is built from `evals/northgate/project/facts.yaml`, with the three plants below. Run sidecar: `evals/northgate/planner.programme-quality-check/input.json` (`key_date` 2026-07-06). After this file is published, the official mock run still belongs in a later commit, at `evals/northgate/planner.programme-quality-check.md`.

Tool output (`calc.run_input`) was seen before this rewrite; the expectations below now come only from the plants.

## P1. Open end — N031

Landscaping N031 is a predecessor of the completion milestone N035 in facts.yaml. That link was removed, so N031 has no successor. N035 still has N034 and N032.

The quality check should flag N031 as an open end: an activity with no successor that is not the project finish.

## P2. Missing logic link — N025

Outfall headwall piling N025 is preceded by topsoil strip N004 in facts.yaml. That predecessor was removed, so N025 has no predecessor.

The quality check should flag N025 for missing logic: an activity that is not the project start and has no predecessor.

## P3. Odd hard constraints — N010, N017

Two finish-no-later-than constraints, dated 2026-07-31, were added on ordinary construction activities, not on a completion milestone:

- N010 Tank wall and roof concrete
- N017 Trench backfill and reinstatement, route A

The quality check should flag N010 and N017 as odd hard constraints.

N035 also carries a finish-no-later-than constraint on 2026-07-06, the contractual completion date from facts.yaml. That is key-date logic, not a plant.
