Section F rule fixtures for programme-quality-check. Fictional workshop programme (Cedar Plot). Each pair is a CSV and an equivalent XER. Neutral made-up names only.

- `merge-hotspot-fire.csv/.xer`: qc.merge_hotspot FIRE: A004 has 3 distinct predecessors (default thr_merge_preds 3). Also the threshold boundary: fails at 3, passes at 4.
- `merge-hotspot-pass.csv/.xer`: qc.merge_hotspot PASS: A004 has 2 distinct predecessors, below default 3.
- `sf-links-fire.csv/.xer`: qc.sf_links FIRE: one start-to-finish link A001 SF A002 (default thr_sf 0). Boundary: fails at 0, passes at 1.
- `sf-links-pass.csv/.xer`: qc.sf_links PASS: finish-to-start links only, zero SF links.
- `redundant-links-fire.csv/.xer`: qc.redundant_links FIRE: A001 FS A003 is implied by A001 FS A002 FS A003 (default thr_redundant 0). Boundary: fails at 0, passes at 1.
- `redundant-links-pass.csv/.xer`: qc.redundant_links PASS: a single finish-to-start chain, no implied link.
