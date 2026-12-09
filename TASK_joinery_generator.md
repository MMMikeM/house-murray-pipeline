# Task: joinery from JSON specs

## Correction: no ceiling height is known
No ceiling height is known, including the dropped ceilings: earlier values were a developer error. So no ceiling height appears as a number in a spec, a rule, a check, `sheets/levels.py`, or on any sheet.
- Door tops follow the ceiling: door top = 100 (the strip) below the lowest of the zone's ceiling and anything directly over the run (a beam, or the slab where the dropped ceiling is cut away over the units), never higher than 2 800 above the finished floor; one level line per run. A surface over less than 20 of a run's length is an edge flush with its end and does not count. Under a ceiling above 2 900 the strip grows, not the doors.
- Only the top row follows the ceiling: lower doors keep fixed sizes, and the top boxes take the difference. A top box that would be lower than 250 is left out, and the strip comes down to the row below.
- The sheets print the rule and mark every size that depends on the ceiling "to suit"; fixed parts keep their numbers. No ceiling height is printed.
- The drawings are generated at the reference ceiling, 2 800 + 100, where both rule values hold. It sets where the line above the strip is drawn and is never printed.
- The ceiling plan shows zones and lights, with no heights.
- The render model's ceilings are an argument of the Blender builder (`generators/model_assumptions.py` holds its defaults). Nothing a drawing comes from reads them.

Goal: one JSON spec per joinery run feeds one generator that (a) builds the run in Blender and (b) writes the rows that `sheets/joinery_sheets.py` draws from, so the model and the joinery drawings cannot drift.

## Words
- **Run**: one piece of joinery along one wall (or the island), named by a slug such as `guest-wardrobe`. Every row belongs to exactly one run; the room is a second key.
- **Sheet**: one drawing. It lists the runs it draws and, separately, the runs it shows only for context. Sheet ids are slugs; the printed J number is the sheet's place in `sections` in `sheets/joinery_sheets.json`.
- **Module**: one column of a run. Its face type is `doors`, `drawers`, `open` or `appliance opening`.
- **Front**: one panel (a door or a drawer front). The size printed on it is its **nominal size**: the front plus its 3 mm gap.
- **Kind** of a row: `carcass`, `front`, `filler`, `panel`, `plinth`, `strip`, `shadow`, `opening`, plus `fitting` for the closed list under Scope. `shadow` is anything drawn as a dark void: a shadow gap, a recessed plinth space, or the inside of a carcass where no front covers it. `opening` is a void left for an appliance. For rows that no spec generates yet, the kind was assigned by rule from the old material and tag, so `panel` and `carcass` are approximate there.
- **Finish**: what a spec names (`matt white lacquer`, `solid oak`). `RENDER_MATERIAL` in `generators/joinery_rows.py` maps a finish to the Blender material.

## Approach
Joinery is defined by specs, not filtered from the model. The J sheets draw only rows generated from `specs/`: no hand rows and no hand edits. Every row has a run.

## Scope
The joinery data and the J sheets hold only what the joiner supplies. Stone, sinks, taps, basins, tiles, ceiling lights, appliances, towel bars and bought furniture stay in the Blender model for renders and are left out of the rows. An appliance opening is joinery: it is a row of kind `opening`, generated from the spec, with its label on the sheet. The strip above the doors keeps its design intent on the sheets and is by the joiner or the builder.

Fittings are a closed list: pulls, hanging rails, LED profiles built into the joinery, coat hooks on joinery panels. Nothing else is kind `fitting`.

## Spec (per run, `specs/<run>.json`)
Millimetres; heights above the finished floor of the storey (`sheets/levels.py`). A spec records intended values, never a copy of a model inconsistency.
`type` (`wardrobe`, `tiered`, `vanity`, `bench` or `walk-in`: which builder in `generators/joinery_rows.py` reads it), `front_line` (the face of the doors, left to right as you face the run), `depth` to the wall, `back_steps` where the run is shallower over part of its length (`from`, `to`, `depth`, `reason`), `ends` (panel / filler / corner / `against fronts`, a filler against another run's door face where that run has the corner strip / `free` / `covered`, closed by work by others that `covered_by` names, such as the island's stone waterfall ends: nothing is built there and the carcass side stays carcass board), `blind_corner` (behind the corner end), `modules` (width, then either hinge side and top door height, or `units`: face `doors`, `drawers`, `flap` (lift-up), `fixed` (a panel set in with the fronts), `open` (with `shelves`, `shelf_depth` and `lights`) or `appliance`, hinge, bottom, top, an optional shallower depth, `fronts` (a count, splitting the module's width), a `lining` finish for an open niche or a niche behind a front, its own `finish`, `object` and `carcass: false` for an appliance that carries its front; a module can also give `side_panels`, its own `object` and `room`), `openings` for appliances placed by number, `back_panels`, `corner_shelves` (open shelves round an internal corner, over the blind corner of the run beside), `freestanding` with `plinth_setback` and `back_to_back` (the island: a second bank of the same fronts on the far side, each bank on its own carcass), `grille` (an AC grille centred in the strip), `finish` (including `plinth` for a solid plinth; without it the plinth is a shadow recess), `exceptions`, `pending` (a choice made as modelled that Mike has still to confirm, printed by the tests), and `object_names`, which keeps the model's object names until they are renamed once after the port.

A `bench` spec (the mudroom) gives the door widths over the bench, the `heights` of its cubbies, seat, coat niche and shelf, and its `hooks` (count and height); the doors run from the shelf to the door top, with the filler at the wall beside them only.

A `walk-in` spec gives its modules' low zone (`shoes`, `drawers` or `doorway`), and `hat_shelf`, the top of the hat shelf and the line of the top doors' underside and the en-suite door head; the type holds the rest: oak uprights from the floor to the door top, behind the top doors and scribed to the beam by the builder, an 80 plinth under the oak bottom board, the low shelf at 700, the rail at 1 840, the LED strip, and white top doors to the door top.

A run may carry a `wall_shelf`, a shelf on the walls beside it given in place: plan rectangles (`pieces`, in model mm), its `top` above the finished floor, `thickness`, `finish` and `object` (the WC's oak shelf).

Every spec lists in `replaces` the hand-made model objects its rows stand for. The builder ignores them when it casts for ceilings and clashes, and `replaced_faces()` lists what else lives in them before any is hidden.

A `vanity` spec has no heights at all: `drawer_columns` (widths), `ends` (`free`, `panel` or `filler`) and `mirror_cabinets` (spans along the run, with a door count). The vanity type holds the design every bathroom shares: underside 200, two 270 drawers each with a 30 handle groove above, a 150 deep oak mirror cabinet from 1 200 to 2 000 with 755 mirror doors and an LED bar of at least 45 each side.

`lines` names a shared set of heights, `specs/lines/<name>.json`: a unit's bottom and top may name one of them instead of giving a number. The kitchen runs give every height that way (a test checks it), so the four runs share one set of lines: plinth 100, drawers split at 480 (two) or 400 and 620 (three), top of base units 860, underside of wall units 1 460, extractor 1 460 to 1 600, top of the wall units 1 980. The set also says which lines the sheet labels and which it draws across the elevation.

No spec holds a door top or a ceiling. A wardrobe module is one single door from the plinth to the door top; in a tiered module the top unit's `top` is `"door top"`, and only that unit follows the ceiling. `strip_height` (mm) overrides the 100 strip.

## House rules (in `generators/joinery_rows.py`, checked by the tests on every generated run)
- fronts cover all carcass edges, 3 mm gaps between fronts (the `front fit` rule: every carcass behind fronts has its edges covered to within half a gap by fronts, fillers or a handle groove). This is appearance, not hinge type; a run or a unit may set `fit` (e.g. `inset`) and is then not checked
- 30 filler wherever a hinged door meets a wall, in the door finish. Not at an internal corner (`against fronts`): the side run carries the 45 corner strip there. A mirror cabinet's doors are hinged, so the cabinet nearest a wall gets one; vanity drawers may sit tight to the wall
- exposed end: the last door laps the end panel
- internal corner: blind corner unit and a 45 strip on each run
- side-hinged doors no wider than 600; a full-height door (over 2 000 high) no wider than 500. Lift-up flaps and drawers have no limit
- door top = 100 below the lowest ceiling or beam over the run, at most 2 800 above the finished floor; no door taller than 2 700. Checked on every column of a wardrobe or tiered run; a column may stop below the door line only where its top box was left out. A vanity and its mirror cabinets are exempt by type
- only the top row follows the ceiling; a top box lower than 250 is left out (`MIN_TOP_BOX`). A top box's height keeps no 5 mm step
- strip above set back 20, wall colour, 100 high unless the ceiling is above 2 900 (`strip_height` other than 100 is the `strip` rule's to excuse)
- plinth 100, black (`PLINTH_FINISH`)
- a carcass face seen from the room (a side at a free end, an underside above the plinth, with a line of sight past every other part; gaps under 5 between parts do not count) takes the finish of its fronts: the generator sets it, and the `carcass finish` rule fails on any white carcass board left showing beside fronts of another finish
- nominal sizes on a 5 mm step
- no panel edge showing between fronts

A run breaks a rule only through `exceptions` in its spec: `{"rule": "door top", "reason": "..."}`. The tests print every exception, fail on a break with no exception, and fail on an exception that is no longer needed. Rule names: `carcass finish`, `covered end`, `front fit`, `gaps`, `filler`, `corner`, `exposed end`, `door width`, `door top`, `door height`, `strip`, `plinth`, `nominal size`, `panel edge`.

Also fixed in the generator, as intended values: fronts 19 thick, end panels 20, pulls 17 from the door edge with their centre 1 050 above the finished floor.

## Waiting on Mike


## Output
- Rows in `sheets/joinery_patched.json`: `run`, `room`, `kind`, `o` (object name), `m` (render material), `b` = [xmin, ymin, zmin, xmax, ymax, zmax] in model metres. `python generators/joinery_rows.py` rewrites the rows of every run that has a spec.
- Blender objects per run (carcass, fronts, plinth, fillers, strips, handles), oak fronts keeping their grain direction / world UVs (see `blender/dv2_helpers.py` boxes_obj, worlduv). Not written yet.
- The model-side scripts are unchanged: `export()` in `blender/v4_walkin.py` and `generators/v4_walkin_new.py` still writes rows in the old shape (`nf`, `hid`, `tag`), and `generators/v5_kitchen_runs_new.py` still builds the stone, oven face and steel. No script in this repo writes the whole of `joinery_patched.json`; a fresh export from the model would bring back the rows the scope rule removed.
- Sheet metadata (title, notes, labels, crop) is in `sheets/joinery_sheets.json`, still by hand.

## Pass mark
`python tests/run_tests.py`: the rows on file are the ones the specs make, every generated run keeps the house rules, and every row belongs to a drawn run. Porting a run changes its golden rows and sheet to the intended values; that change is committed with the port.

## Plan
1. Done: guest wardrobe, kids' wardrobe, office cupboards (single full-height doors, end panel one side, filler at the wall); laundry west and north (tiers of base, wall and tall units, corner strips, a blind corner, an appliance opening).
2. Done: living west wall (open oak-lined niche across three modules, end panel at the right, black plinth). Hall cupboard (single full-height doors with the strip above to suit, back stepped around the column with `back_steps`).
3. Done: the three vanities as one `vanity` type (heights, drawers, handle grooves and mirror cabinets are the type's; a spec gives widths, ends and cabinet spans), and the family bath tall unit as its own run, `family-bath-tall`, on the same sheet. The mirror cabinets' glass shelves are not generated: internal fittings are open for the joiner's recommendation.
4. Unfreeze everything, in this order, one commit and push per run: (a) done: kitchen west, north, east and island as one system on the shared kitchen lines; (b) done: mudroom bench, as a `bench` type; (c) done: media wall (shelves and LED strips in open units, a `fixed` TV panel, the AC `grille` centred in a 200 strip, pending Mike); (d) done: walk-in west and east, as a `walk-in` type (`blender/v4_walkin.py` RUNS for the vocabulary, 30 fillers, the bridge over the en-suite doorway, the carcass top under the beam at 2 688, the hat shelf at 2 090); (e) done: regenerate the ported runs for Mike's later decisions: single full-height doors (no top boxes over them: wardrobes, office, hall), the laundry 575 door split on the top of the machine stack, black plinths everywhere. Done: the frozen machinery is deleted: no hand rows, `frozen_rules.py` and the frozen known defects gone, no `--accept-frozen`, rounding gone from the sheets, and every row comes from a spec.
5. Blender builder: `blender/joinery_builder.py` takes the render ceiling as an argument, a default plus optional per-zone overrides (`build(repo, 2.9, {'kitchen': 2.7})`); with no argument it reads `specs/render_ceilings.json` (`{"default": null, "zones": {}}`, heights in metres above each zone's finished floor, null or left out = as modelled), and arguments override the file for that call. Ceilings are per zone, so runs in one room cannot disagree. Nothing under `sheets/` may read the file. It sets each zone's dropped ceiling to it, underside only, with what hangs from it, following the restore and clean protocol of `blender/v4_clean_faces.py`; the slab zones cannot move. It then generates the joinery from the same ceilings with the door-top rule, so the two meet, and scribes each to-suit part to what is really above it: cut where a downstand beam steps it down or a slab steps it up (one BVH over the ceilings, slabs and beams; the scribing is `generators/to_suit.py`, tested without Blender). It reports, per run, the ceiling, door top and strip that result, and every clash with a downstand below the door line; the meshes the specs `replace` are left out of those rays, a mesh cleaned by `v4_clean_faces` is read from its source, and no strip goes past the slab underside (reported as `capped`: a hole in the slab). The model restructure (room collections, finish roles, retired meshes) is in `docs/model_restructure.md`. `generators/model_assumptions.py` holds the defaults, the zones' objects and the run-to-zone table; only the builder reads it. Each run is one object, 'JG <run>': a rebuild replaces only its mesh, so it keeps the collections it was put in; a new one goes into '<Room> - Joinery' (under '<Room>'), and into 'Joinery (generated)' as an index. The view layer's exclude flags are never touched. A material tagged `finish_role` in the run's collections stands in for the render material in `ROLE_STANDS_FOR` (kitchen fronts for Matt White Joinery, kitchen stone for Calacatta Marble), so a rebuild keeps the room's look. Run in Blender at `be16cf2`: 19 runs built, within 2 to 3 mm of the old units. Before any hand-made mesh is hidden, split every non-joinery part out of it (stone, appliances, sinks, taps, the mirror cabinets' glass shelves) with `split_non_joinery(repo, dry_run=True)`, then for real on Mike's OK: each becomes '<mesh> - <material>' in the 'Not joinery (split)' collection. LED profiles and black steel are joinery; `generators/replaced_meshes.py` holds the exceptions (the oven door's Black Glass is split, the dropped microwave bar deleted); re-render the views that show it (shot ids in `blender/v4_contractor_set.py`).
6. Rename the model's object names once, in one commit that also updates the goldens.
