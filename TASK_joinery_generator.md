# Task: joinery from JSON specs

Goal: one JSON spec per joinery run feeds one generator that (a) builds the run in Blender and (b) writes the rows that `sheets/joinery_sheets.py` draws from, so the model and the joinery drawings cannot drift.

## Spec (per run, e.g. `specs/J-10.json`)
Wall line (from/to, face side), depth, plinth (100), door top line (2 800), ceiling condition (scribed strip, about 2 900 ceiling), end conditions (panel / filler 30 / lap), modules (width, front type: door / drawers / open / appliance / blind corner, hinge side, drawer split, top door height), optional steps (e.g. hall cupboard back stepped at the column), optional internals (shelves, rails, drawer boxes).

## House rules (in the generator, not repeated in specs)
3 mm gaps between fronts; door tops at 2 800 with a strip above set back 20; no door over 2 700; plinth 100 recessed; 30 fillers at walls; at exposed ends the last door laps the end panel; no visible panel edge between fronts; corner strips 45. Depths on the drawings are wall to door face. Heights are from each room's finished floor.

## Output
- Blender objects per run (carcass, fronts, plinth, fillers, strips, handles), oak fronts keeping their grain direction / world UVs (see `blender/dv2_helpers.py` boxes_obj, worlduv).
- Rows in the same shape as `sheets/joinery_patched.json` (`o`, `b` = [xmin, ymin, zmin, xmax, ymax, zmax], `m` = material), plus per-sheet metadata now hand-coded in joinery_sheets.py (sheet number, title, notes, "to suit" labels, crop).

## Plan
1. Pilot on J-10 guest wardrobe (4 x 480 from x 12.001, 30 filler east, plinth 100, top doors 400). Pass = generated rows match the current `joinery_patched.json` rows for that run (diff within 1 mm) and the J-10 sheet is unchanged.
2. Port the straight runs: J-06 living west wall, J-08 hall cupboard (stepped back), J-09 office, J-11 kids wardrobe, J-17/J-18 laundry.
3. Port the complex runs: kitchen J-01..J-05 (start from `generators/v5_kitchen_runs_new.py`), walk-in J-12/J-13 (`generators/v4_walkin_new.py`), vanities J-14..J-16, media wall J-07 (TV recess, AC grille).
4. Only replace a hand-made mesh once its diff is clean; re-render the views that show it (shot ids in `blender/v4_contractor_set.py`).
