# Task: joinery from JSON specs

Goal: one JSON spec per joinery run feeds one generator that (a) builds the run in Blender and (b) writes the rows that `sheets/joinery_sheets.py` draws from, so the model and the joinery drawings cannot drift.

## Words
- **Run**: one piece of joinery along one wall (or the island), named by a slug such as `guest-wardrobe`. Every row belongs to exactly one run; the room is a second key.
- **Sheet**: one drawing. It lists the runs it draws and, separately, the runs it shows only for context. Sheet ids are slugs; the printed J number is the sheet's place in `sections` in `sheets/joinery_sheets.json`.
- **Module**: one column of a run. Its face type is `doors`, `drawers`, `open` or `appliance opening`.
- **Front**: one panel (a door or a drawer front). The size printed on it is its **nominal size**: the front plus its 3 mm gap.
- **Kind** of a row: `carcass`, `front`, `filler`, `panel`, `plinth`, `strip`, `shadow`, `opening`, plus `fitting` for pulls, rails, hooks, towel bars and LED strips. `shadow` is anything drawn as a dark void: a shadow gap, a recessed plinth space, or the inside of a carcass where no front covers it. `opening` is a void left for an appliance. For rows that no spec generates yet, the kind was assigned by rule from the old material and tag, so `panel` and `carcass` are approximate there.
- **Finish**: what a spec names (`matt white lacquer`, `solid oak`). `RENDER_MATERIAL` in `generators/joinery_rows.py` maps a finish to the Blender material.

## Approach
Joinery is defined by specs, not filtered from the model. The J sheets are meant to draw only rows generated from `specs/`. Until a run is ported its rows are frozen: no new hand rows and no hand edits.

## Scope
The joinery data and the J sheets hold only what the joiner supplies. Stone, sinks, taps, basins, tiles, ceiling lights, appliances, towel bars and bought furniture stay in the Blender model for renders and are left out of the rows. An appliance opening is joinery: it is a row of kind `opening`, generated from the spec, with its label on the sheet. The strip above the doors keeps its design intent on the sheets and is by the joiner or the builder.

Fittings are a closed list: pulls, hanging rails, LED profiles built into the joinery, coat hooks on joinery panels. Nothing else is kind `fitting`.

## Spec (per run, `specs/<run>.json`)
Millimetres; heights above the finished floor of the storey (`sheets/levels.py`). A spec records intended values, never a copy of a model inconsistency.
`front_line` (the face of the doors, left to right as you face the run), `depth` to the wall, `ceiling`, `ends` (panel / filler), `modules` (width, face, hinge side, top door height), `finish`, `exceptions`, and `object_names`, which keeps the model's object names until they are renamed once after the port.

## House rules (in `generators/joinery_rows.py`, checked by the tests on every generated run)
- full overlay, 3 mm gaps
- 30 filler at walls, in the door finish
- exposed end: the last door laps the end panel
- internal corner: blind corner unit and a 45 strip (not checked yet: no generated run has a corner)
- hinged doors no wider than 500
- door tops at 2 800, no door taller than 2 700
- strip above set back 20, wall colour
- plinth 100
- nominal sizes on a 5 mm step
- no panel edge showing between fronts

A run breaks a rule only through `exceptions` in its spec: `{"rule": "door top", "reason": "..."}`. The tests print every exception, fail on a break with no exception, and fail on an exception that is no longer needed. Rule names: `gaps`, `filler`, `exposed end`, `door width`, `door top`, `door height`, `strip`, `plinth`, `nominal size`, `panel edge`.

Also fixed in the generator, as intended values: fronts 19 thick, end panels 20, pulls 17 from the door edge with their centre 1 050 above the finished floor.

## Feature inventory: what the 15 frozen runs need
Read from the frozen rows and the sheet notes; each line is spec vocabulary or generator work that does not exist yet.

| Feature | Runs |
|---|---|
| Black recessed plinth (instead of a shadow recess) | kitchen west, north, east, island; mudroom bench; hall cupboard; living west; media wall |
| Strip above the doors as a box to the ceiling (not a skin) | hall cupboard, living west, laundry west and north |
| Door top below 2 800 (exception) | hall cupboard (2 700), kitchen west, north, east (suspended ceiling at 2 700) |
| Two door tiers with an open oak-lined niche between | living west |
| Back stepped around a column | hall cupboard |
| Filler at the left wall; panel or lap at the right | living west, kids' and kitchen runs |
| Drawer stacks (2 and 3 high) | kitchen west, north, east, island; walk-in east; all three vanities |
| Appliance opening: oven niche, fridge space between full-height panels, washer and dryer niche, extractor housing | kitchen west, kitchen east, laundry north |
| Wall units in two tiers (oak below, white top boxes), shallower than the base units | kitchen west, north, east; laundry west |
| Internal corner: blind corner unit and 45 strip | kitchen west/north, north/east; laundry west/north |
| Freestanding unit, fronts on both long sides | kitchen island |
| Bench, coat niche with an oak back panel and hooks, overhead doors | mudroom bench |
| Recess (TV), open shelves with LED strips, top band with a grille cut-out | media wall |
| Open oak modules: hat shelf, hanging rail, shoe shelves, LED profile | walk-in west and east |
| Top box bridging a doorway | walk-in west |
| Wall-hung unit (no plinth), underside 200 above the floor | all three vanities |
| Mirror cabinet with side light bars and an under light | all three vanities |
| Tall unit on a plinth beside a vanity | family bath |
| A sheet that shows a neighbouring run as context | kitchen north, kitchen west, laundry west and north |

## Output
- Rows in `sheets/joinery_patched.json`: `run`, `room`, `kind`, `o` (object name), `m` (render material), `b` = [xmin, ymin, zmin, xmax, ymax, zmax] in model metres. `python generators/joinery_rows.py` rewrites the rows of every run that has a spec.
- Blender objects per run (carcass, fronts, plinth, fillers, strips, handles), oak fronts keeping their grain direction / world UVs (see `blender/dv2_helpers.py` boxes_obj, worlduv). Not written yet.
- The model-side scripts are unchanged: `export()` in `blender/v4_walkin.py` and `generators/v4_walkin_new.py` still writes rows in the old shape (`nf`, `hid`, `tag`), and `generators/v5_kitchen_runs_new.py` still builds the stone, oven face and steel. No script in this repo writes the whole of `joinery_patched.json`; a fresh export from the model would bring back the rows the scope rule removed.
- Sheet metadata (title, notes, labels, crop) is in `sheets/joinery_sheets.json`, still by hand.

## Pass mark
`python tests/run_tests.py`: the rows on file are the ones the specs make, every generated run keeps the house rules, and every row belongs to a drawn run. Porting a run changes its golden rows and sheet to the intended values; that change is committed with the port.

## Plan
1. Done: guest wardrobe, kids' wardrobe, office cupboards (one run type: full-height doors with top boxes, end panel one side, filler at the wall).
2. Port the other straight runs: living west wall, hall cupboard, laundry west and north.
3. Port the complex runs: kitchen west, north, east and island (start from `generators/v5_kitchen_runs_new.py`), walk-in west and east (`generators/v4_walkin_new.py`), the three vanities, the media wall, the mudroom bench.
4. Write the Blender builder from the same specs. Only replace a hand-made mesh once its run is ported; re-render the views that show it (shot ids in `blender/v4_contractor_set.py`).
5. Rename the model's object names once, in one commit that also updates the goldens.
