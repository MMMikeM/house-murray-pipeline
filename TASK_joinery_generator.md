# Task: joinery from JSON specs

Goal: one JSON spec per joinery run feeds one generator that (a) builds the run in Blender and (b) writes the rows that `sheets/joinery_sheets.py` draws from, so the model and the joinery drawings cannot drift.

## Words
- **Run**: one piece of joinery along one wall (or the island), named by a slug such as `guest-wardrobe`. Every row belongs to exactly one run; the room is a second key.
- **Sheet**: one drawing. It lists the runs it draws and, separately, the runs it shows only for context. Sheet ids are slugs; the printed J number is the sheet's place in `sections` in `sheets/joinery_sheets.json`.
- **Module**: one column of a run. Its face type is `doors`, `drawers`, `open` or `appliance opening`.
- **Front**: one panel (a door or a drawer front). The size printed on it is its **nominal size**: the front plus its 3 mm gap.
- **Kind** of a row: `carcass`, `front`, `filler`, `panel`, `plinth`, `strip`, `shadow`, `opening`, plus `fitting` for pulls, rails, hooks, towel bars and LED strips. `shadow` is anything drawn as a dark void: a shadow gap, a recessed plinth space, or the inside of a carcass where no front covers it. `opening` is a void left for an appliance. For rows that no spec generates yet, the kind was assigned by rule from the old material and tag, so `panel` and `carcass` are approximate there.
- **Finish**: what a spec names (`matt white lacquer`, `solid oak`). `RENDER_MATERIAL` in `generators/joinery_rows.py` maps a finish to the Blender material.

## Scope
The joinery data and the J sheets hold only what the joiner supplies. Stone, sinks, taps, basins, tiles, ceiling lights, appliances and bought furniture stay in the Blender model for renders and are left out of the rows. An appliance opening is joinery: it is a row of kind `opening`, with its label on the sheet. The strip above the doors keeps its design intent on the sheets and is by the joiner or the builder.

## Spec (per run, `specs/<run>.json`)
Millimetres; heights above the finished floor of the storey (`sheets/levels.py`).
`front_line` (the face of the doors, left to right as you face the run), `depth` to the wall, `ceiling`, `ends` (panel / filler), `end_panel` thickness, `strip_setback`, `modules` (width, face, hinge side, top door height), `pulls`, `finish`, and `object_names`, which keeps the model's object names until they are renamed once after the port.
Still to add as runs need them: drawer splits, open modules, appliance openings, blind corners, steps (the hall cupboard's back at the column), internals (shelves, rails, drawer boxes).

## House rules (in the generator, not repeated in specs)
3 mm gaps between fronts; door tops at 2 800 with a strip above; no door over 2 700; plinth 100 recessed; 30 fillers at walls; at exposed ends the last door laps the end panel; no visible panel edge between fronts; corner strips 45. Depths on the drawings are wall to door face. Heights are from each room's finished floor.

## Output
- Rows in `sheets/joinery_patched.json`: `run`, `room`, `kind`, `o` (object name), `m` (render material), `b` = [xmin, ymin, zmin, xmax, ymax, zmax] in model metres. `python generators/joinery_rows.py` rewrites the rows of every run that has a spec.
- Blender objects per run (carcass, fronts, plinth, fillers, strips, handles), oak fronts keeping their grain direction / world UVs (see `blender/dv2_helpers.py` boxes_obj, worlduv). Not written yet.
- The model-side scripts are unchanged: `export()` in `blender/v4_walkin.py` and `generators/v4_walkin_new.py` still writes rows in the old shape (`nf`, `hid`, `tag`), and `generators/v5_kitchen_runs_new.py` still builds the stone, oven face and steel. No script in this repo writes the whole of `joinery_patched.json`; a fresh export from the model would bring back the rows the scope rule removed.
- Sheet metadata (title, notes, labels, crop) is in `sheets/joinery_sheets.json`, still by hand.

## Pass mark
`python tests/run_tests.py`: the generated rows match the golden rows per run, on kind, within 1 mm; the rows on file are the ones the specs make; the sheets are unchanged.

## Plan
1. Done: pilot on the guest wardrobe, then the kids' wardrobe and the office cupboards (one run type: full-height doors with top boxes, end panel one side, filler at the wall).
2. Port the other straight runs: living west wall, hall cupboard (stepped back), laundry west and north.
3. Port the complex runs: kitchen west, north, east and island (start from `generators/v5_kitchen_runs_new.py`), walk-in west and east (`generators/v4_walkin_new.py`), the three vanities, the media wall (TV recess, AC grille), the mudroom bench.
4. Write the Blender builder from the same specs. Only replace a hand-made mesh once its row diff is clean; re-render the views that show it (shot ids in `blender/v4_contractor_set.py`).
5. Rename the model's object names once, in one commit that also updates the goldens.
