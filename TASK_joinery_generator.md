# Task: joinery from JSON specs

## Correction: no ceiling height is known
No ceiling height is known, including the dropped ceilings: earlier values were a developer error. So no ceiling height appears as a number in a spec, a rule, a check, `sheets/levels.py`, or on any sheet.
- Door tops follow the ceiling: door top = ceiling - 100 (the strip), never higher than 2 800 above the finished floor. Under a ceiling above 2 900 the strip grows, not the doors.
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
Joinery is defined by specs, not filtered from the model. The J sheets are meant to draw only rows generated from `specs/`. Until a run is ported its rows are frozen: no new hand rows and no hand edits.

## Scope
The joinery data and the J sheets hold only what the joiner supplies. Stone, sinks, taps, basins, tiles, ceiling lights, appliances, towel bars and bought furniture stay in the Blender model for renders and are left out of the rows. An appliance opening is joinery: it is a row of kind `opening`, generated from the spec, with its label on the sheet. The strip above the doors keeps its design intent on the sheets and is by the joiner or the builder.

Fittings are a closed list: pulls, hanging rails, LED profiles built into the joinery, coat hooks on joinery panels. Nothing else is kind `fitting`.

## Spec (per run, `specs/<run>.json`)
Millimetres; heights above the finished floor of the storey (`sheets/levels.py`). A spec records intended values, never a copy of a model inconsistency.
`type` (`wardrobe`, `tiered` or `vanity`: which builder in `generators/joinery_rows.py` reads it), `front_line` (the face of the doors, left to right as you face the run), `depth` to the wall, `back_steps` where the run is shallower over part of its length (`from`, `to`, `depth`, `reason`), `ends` (panel / filler / corner), `blind_corner`, `modules` (width, then either hinge side and top door height, or `units`: face `doors` or `open`, hinge, bottom, top, an optional shallower depth, and a `lining` finish for an open niche), `openings` for appliances, `finish` (including `plinth` for a solid plinth; without it the plinth is a shadow recess), `exceptions`, and `object_names`, which keeps the model's object names until they are renamed once after the port.

A `vanity` spec has no heights at all: `drawer_columns` (widths), `ends` (`free`, `panel` or `filler`) and `mirror_cabinets` (spans along the run, with a door count). The vanity type holds the design every bathroom shares: underside 200, two 270 drawers each with a 30 handle groove above, a 150 deep oak mirror cabinet from 1 200 to 2 000 with 755 mirror doors and an LED bar of at least 45 each side.

No spec holds a door top or a ceiling. A wardrobe module gives `main_top`, the fixed top of its main doors; in a tiered module the top unit's `top` is `"door top"`, and only that unit follows the ceiling. `strip_height` (mm) overrides the 100 strip.

## House rules (in `generators/joinery_rows.py`, checked by the tests on every generated run)
- full overlay, 3 mm gaps
- 30 filler wherever a hinged door meets a wall, in the door finish. A mirror cabinet's doors are hinged, so the cabinet nearest a wall gets one; vanity drawers may sit tight to the wall
- exposed end: the last door laps the end panel
- internal corner: blind corner unit and a 45 strip on each run
- hinged doors no wider than 500
- door top = ceiling - 100, at most 2 800 above the finished floor; no door taller than 2 700. Checked on every column of a wardrobe or tiered run; a column may stop below the door line only where its top box was left out. A vanity and its mirror cabinets are exempt by type
- only the top row follows the ceiling; a top box lower than 250 is left out (`MIN_TOP_BOX`). A top box's height keeps no 5 mm step
- strip above set back 20, wall colour, 100 high unless the ceiling is above 2 900
- plinth 100
- nominal sizes on a 5 mm step
- no panel edge showing between fronts

A run breaks a rule only through `exceptions` in its spec: `{"rule": "door top", "reason": "..."}`. The tests print every exception, fail on a break with no exception, and fail on an exception that is no longer needed. Rule names: `gaps`, `filler`, `corner`, `exposed end`, `door width`, `door top`, `door height`, `strip`, `plinth`, `nominal size`, `panel edge`.

Also fixed in the generator, as intended values: fronts 19 thick, end panels 20, pulls 17 from the door edge with their centre 1 050 above the finished floor.

## Feature inventory: what the frozen runs need
Read from the frozen rows and the sheet notes. Ported runs are struck from the list; a feature is done once no frozen run is left in its row.

| Feature | Runs |
|---|---|
| Black recessed plinth (`finish.plinth: black`; built) | kitchen west, north, east, island; mudroom bench; media wall |
| Top row that follows the ceiling: wall units and tall-unit tops (built) | kitchen west, north, east; mudroom bench |
| Filler at one wall, end panel lapped by the last door at the other (built) | kitchen runs |
| Drawer stacks (2 and 3 high) | kitchen west, north, east, island; walk-in east |
| Appliance opening: oven niche, fridge space between full-height panels, washer and dryer niche, extractor housing | kitchen west, kitchen east, laundry north |
| Wall units in two tiers (oak below, white top boxes), shallower than the base units | kitchen west, north, east; laundry west |
| Internal corner: blind corner unit and 45 strip | kitchen west/north, north/east; laundry west/north |
| Freestanding unit, fronts on both long sides | kitchen island |
| Bench, coat niche with an oak back panel and hooks, overhead doors | mudroom bench |
| Recess (TV), open shelves with LED strips, top band with a grille cut-out | media wall |
| Open oak modules: hat shelf, hanging rail, shoe shelves, LED profile | walk-in west and east |
| Top box bridging a doorway | walk-in west |
| A sheet that shows a neighbouring run as context | kitchen north, kitchen west, laundry west and north |

## Found by eye on the sheets

From the visual review of all 18 sheets at `2cfe8d2`. No check finds these; each is on `specs/known_defects.json` with `"source": "review"` and is fixed when its run is ported.

- **mudroom-bench**, panel labelled as a front: the oak back panel prints 950 x 1940 like a front: it is a panel and gets no size label.
- **kitchen-west**, appliance opening: the oven niche carries no size: the data only held the oven itself.
- **kitchen-west**, steel bar: the steel bar on the microwave door is kept as a pull until Mike says whether kitchen fronts have handles.
- **open decision**, plinth finish: black in some runs, a grey shadow recess in others: waiting on Mike.
- **walk-in-west, walk-in-east**, door width: top doors are 515 wide, over the 500 limit (12 doors). Ask Mike before choosing a new arrangement or an exception.

## Waiting on Mike

- **laundry-north**, 575 tall door: keep the exception, narrow it to 500 and widen the corner strip, or split it into two doors.
- **Plinth finish**: black in some runs, a grey shadow recess in others.
- **kitchen-west**, steel bar on the microwave door: a pull, or do kitchen fronts have no handles?
- **wc-vanity**, oak shelf: does the joiner supply it? Its rows stay unassigned until then.
- **Door width rule**: doors over 900 high no wider than 500, doors up to 900 high up to 600. Not applied until confirmed.

## Frozen runs against the house rules

From `python generators/frozen_rules.py`. The rows carry no modules or face types, so they are read as best they can be: a front is a row of kind `front` in its own sheet view, a door is a front taller than it is wide, and a size within 1 mm of a rule keeps it. Kinds on frozen rows were assigned by rule, so some "fronts" here are backs or mirror parts. The exposed-end, panel-edge and internal-corner rules cannot be read from rows and are not checked. Door tops are checked against the 2 800 cap: the door line at the reference ceiling the drawings are made for. No run breaks the door-height rule.

Every break below is on the known-defects list (`specs/known_defects.json`).

### Counts by run and rule

- **decision**: a real break that needs a choice when the run is ported.
- **resolves on port**: within 3 mm of the rule (`RESOLVES_ON_PORT` in `generators/frozen_rules.py`). Not fixed in the frozen rows; it resolves when the run is generated. A filler is measured against both the 30 wall filler and the 45 corner strip, since a frozen row does not say which it is.
- **class.**: exists only because a row's kind was guessed when the rows were migrated.

| Run | gaps | filler | door width | door top | strip | plinth | nominal size | Total |
|---|---|---|---|---|---|---|---|---|
| kitchen-west | 5 resolves on port | 3 resolves on port | 3 decision | 1 decision | 1 decision | - | 4 resolves on port | 17 |
| kitchen-north | 2 resolves on port | 2 decision | 6 decision | 1 decision | 1 decision | - | 6 resolves on port | 18 |
| kitchen-east | 1 resolves on port | 3 resolves on port | 2 decision | 1 decision | 1 decision | - | 2 resolves on port | 10 |
| kitchen-island | 2 resolves on port | - | - | - | - | - | 6 resolves on port | 8 |
| mudroom-bench | - | - | 1 class. | 1 decision | 2 decision | 1 class. | 2 class. | 7 |
| media-wall | 8 resolves on port | - | 2 decision | 1 decision | 1 decision | 1 resolves on port | 2 resolves on port | 15 |
| walk-in-west | - | 2 resolves on port | 6 decision | - | 1 decision | 1 class. | 6 resolves on port | 16 |
| walk-in-east | - | 2 resolves on port | 6 decision | - | 1 decision | - | 6 resolves on port | 15 |
| **All** | 18 | 12 | 26 | 5 | 8 | 3 | 34 | 40 decision, 61 resolves on port, 5 class. |

Classification breaks:
- mudroom-bench, door width: the oak back panel read as a front.
- mudroom-bench, nominal size: the oak back panel read as a front.
- mudroom-bench, plinth: the oak back panel read as a front.
- walk-in-west, plinth: the open modules have no low fronts, so a top door was read as the lowest front.

Read these with care: a "door" is any front taller than it is wide, so the 551 wide media wall fronts and the 600 wide kitchen fronts may be flaps or appliance doors.

### Every break, with its rows

**kitchen-west**: 17 breaks

- gaps (resolves on port): 4.0 between two fronts: `V4 Kitchen Fronts` [1.78, 4.4515, 0.101, 1.8, 5.0485, 0.478]; `V4 Kitchen Fronts` [1.78, 4.4515, 0.482, 1.8, 5.0485, 0.859]
- gaps (resolves on port): 4.0 between two fronts: `V4 Kitchen Fronts` [1.78, 5.0515, 0.101, 1.8, 5.6485, 0.478]; `V4 Kitchen Fronts` [1.78, 5.0515, 0.482, 1.8, 5.6485, 0.859]
- gaps (resolves on port): 4.0 between two fronts: `V4 Kitchen Fronts` [1.78, 5.6515, 0.101, 1.8, 6.5485, 0.478]; `V4 Kitchen Fronts` [1.78, 5.6515, 0.482, 1.8, 6.5485, 0.859]
- gaps (resolves on port): 4.0 between two fronts: `V4 Mudroom Bench Unit` [1.78, 3.8515, 0.101, 1.8, 4.4485, 0.478]; `V4 Mudroom Bench Unit` [1.78, 3.8515, 0.482, 1.8, 4.4485, 0.859]
- gaps (resolves on port): 4.0 between two fronts: `V4 Mudroom Bench Unit` [1.78, 3.8515, 1.461, 1.8, 4.4485, 2.699]; `V4 Mudroom Bench Unit` [1.78, 3.8515, 0.861, 1.8, 4.4485, 1.457]
- door width (decision): a door 600.0 wide: `V4 Kitchen Fronts` [1.78, 4.4515, 1.461, 1.8, 5.0485, 2.699]
- door width (decision): a door 600.0 wide: `V4 Kitchen Wall Units` [1.78, 5.0515, 1.984, 1.8, 5.6485, 2.699]
- nominal size (resolves on port): a front with a nominal size of 718.0: `V4 Kitchen Wall Units` [1.78, 5.0515, 1.984, 1.8, 5.6485, 2.699]
- nominal size (resolves on port): a front with a nominal size of 718.0: `V4 Kitchen Wall Units` [1.78, 5.6515, 1.984, 1.8, 6.0985, 2.699]
- nominal size (resolves on port): a front with a nominal size of 718.0: `V4 Kitchen Wall Units` [1.78, 6.1015, 1.984, 1.8, 6.5485, 2.699]
- nominal size (resolves on port): a front with a nominal size of 718.0: `V4 Kitchen Wall Units` [1.78, 6.5515, 1.984, 1.8, 7.0485, 2.699]
- door width (decision): a door 600.0 wide: `V4 Mudroom Bench Unit` [1.78, 3.8515, 1.461, 1.8, 4.4485, 2.699]
- door top (decision): the highest front tops out at 2700.5, not 2800.0: `V4 Kitchen Fronts` [1.78, 4.4515, 1.461, 1.8, 5.0485, 2.699]
- strip (decision): no strip above the door tops: 
- filler (resolves on port): a filler 42.0 wide: `V4 Kitchen Fronts` [1.78, 7.0515, 0.101, 1.8, 7.0935, 0.859]
- filler (resolves on port): a filler 42.0 wide: `V4 Kitchen Wall Units` [1.51, 7.0515, 1.43, 1.53, 7.0935, 1.981]
- filler (resolves on port): a filler 42.0 wide: `V4 Kitchen Wall Units` [1.78, 7.0515, 1.984, 1.8, 7.0935, 2.699]

**kitchen-north**: 18 breaks

- gaps (resolves on port): 4.0 between two fronts: `V4 Kitchen Fronts` [1.8115, 7.095, 0.401, 2.4085, 7.115, 0.618]; `V4 Kitchen Fronts` [1.8115, 7.095, 0.622, 2.4085, 7.115, 0.859]
- gaps (resolves on port): 4.0 between two fronts: `V4 Kitchen Fronts` [4.5115, 7.095, 0.401, 5.1085, 7.115, 0.618]; `V4 Kitchen Fronts` [4.5115, 7.095, 0.622, 5.1085, 7.115, 0.859]
- door width (decision): a door 600.0 wide: `V4 Kitchen Fronts` [2.4115, 7.095, 0.101, 3.0085, 7.115, 0.859]
- door width (decision): a door 600.0 wide: `V4 Kitchen Fronts` [3.9115, 7.095, 0.101, 4.5085, 7.115, 0.859]
- door width (decision): a door 600.0 wide: `V4 Kitchen Wall Units` [1.8115, 7.095, 1.984, 2.4085, 7.115, 2.699]
- nominal size (resolves on port): a front with a nominal size of 718.0: `V4 Kitchen Wall Units` [1.8115, 7.095, 1.984, 2.4085, 7.115, 2.699]
- door width (decision): a door 600.0 wide: `V4 Kitchen Wall Units` [2.4115, 7.095, 1.984, 3.0085, 7.115, 2.699]
- nominal size (resolves on port): a front with a nominal size of 718.0: `V4 Kitchen Wall Units` [2.4115, 7.095, 1.984, 3.0085, 7.115, 2.699]
- nominal size (resolves on port): a front with a nominal size of 718.0: `V4 Kitchen Wall Units` [3.0115, 7.095, 1.984, 3.4585, 7.115, 2.699]
- nominal size (resolves on port): a front with a nominal size of 718.0: `V4 Kitchen Wall Units` [3.4615, 7.095, 1.984, 3.9085, 7.115, 2.699]
- door width (decision): a door 600.0 wide: `V4 Kitchen Wall Units` [3.9115, 7.095, 1.984, 4.5085, 7.115, 2.699]
- nominal size (resolves on port): a front with a nominal size of 718.0: `V4 Kitchen Wall Units` [3.9115, 7.095, 1.984, 4.5085, 7.115, 2.699]
- door width (decision): a door 600.0 wide: `V4 Kitchen Wall Units` [4.5115, 7.095, 1.984, 5.1085, 7.115, 2.699]
- nominal size (resolves on port): a front with a nominal size of 718.0: `V4 Kitchen Wall Units` [4.5115, 7.095, 1.984, 5.1085, 7.115, 2.699]
- door top (decision): the highest front tops out at 2700.5, not 2800.0: `V4 Kitchen Wall Units` [1.8115, 7.095, 1.984, 2.4085, 7.115, 2.699]
- strip (decision): no strip above the door tops: 
- filler (decision): a filler 8.5 wide: `V4 Kitchen Fronts` [1.8, 7.095, 0.101, 1.8085, 7.115, 0.859]
- filler (decision): a filler 8.5 wide: `V4 Kitchen Fronts` [5.1115, 7.095, 0.101, 5.12, 7.115, 0.859]

**kitchen-east**: 10 breaks

- gaps (resolves on port): 4.0 between two fronts: `V4 Kitchen Fronts` [5.12, 5.9515, 0.401, 5.14, 6.5485, 0.618]; `V4 Kitchen Fronts` [5.12, 5.9515, 0.622, 5.14, 6.5485, 0.859]
- door width (decision): a door 600.0 wide: `V4 Kitchen Fronts` [5.12, 4.4515, 0.101, 5.14, 5.0485, 2.699]
- door width (decision): a door 600.0 wide: `V4 Kitchen Wall Units` [5.12, 5.9515, 1.984, 5.14, 6.5485, 2.699]
- nominal size (resolves on port): a front with a nominal size of 718.0: `V4 Kitchen Wall Units` [5.12, 5.9515, 1.984, 5.14, 6.5485, 2.699]
- nominal size (resolves on port): a front with a nominal size of 718.0: `V4 Kitchen Wall Units` [5.12, 6.5515, 1.984, 5.14, 7.0485, 2.699]
- door top (decision): the highest front tops out at 2700.5, not 2800.0: `V4 Kitchen Fronts` [5.12, 4.4515, 0.101, 5.14, 5.0485, 2.699]
- strip (decision): no strip above the door tops: 
- filler (resolves on port): a filler 42.0 wide: `V4 Kitchen Fronts` [5.12, 7.0515, 0.101, 5.14, 7.0935, 0.859]
- filler (resolves on port): a filler 42.0 wide: `V4 Kitchen Wall Units` [5.39, 7.0515, 1.43, 5.41, 7.0935, 1.981]
- filler (resolves on port): a filler 42.0 wide: `V4 Kitchen Wall Units` [5.12, 7.0515, 1.984, 5.14, 7.0935, 2.699]

**kitchen-island**: 8 breaks

- gaps (resolves on port): 4.0 between two fronts: `V4 Island` [3.98, 4.4715, 0.401, 4.0, 5.211, 0.618]; `V4 Island` [3.98, 4.4715, 0.622, 4.0, 5.211, 0.859]
- gaps (resolves on port): 4.0 between two fronts: `V4 Island` [3.98, 5.214, 0.401, 4.0, 5.9535, 0.618]; `V4 Island` [3.98, 5.214, 0.622, 4.0, 5.9535, 0.859]
- nominal size (resolves on port): a front with a nominal size of 742.5: `V4 Island` [3.98, 4.4715, 0.101, 4.0, 5.211, 0.398]
- nominal size (resolves on port): a front with a nominal size of 742.5: `V4 Island` [3.98, 4.4715, 0.401, 4.0, 5.211, 0.618]
- nominal size (resolves on port): a front with a nominal size of 742.5: `V4 Island` [3.98, 4.4715, 0.622, 4.0, 5.211, 0.859]
- nominal size (resolves on port): a front with a nominal size of 742.5: `V4 Island` [3.98, 5.214, 0.101, 4.0, 5.9535, 0.398]
- nominal size (resolves on port): a front with a nominal size of 742.5: `V4 Island` [3.98, 5.214, 0.401, 4.0, 5.9535, 0.618]
- nominal size (resolves on port): a front with a nominal size of 742.5: `V4 Island` [3.98, 5.214, 0.622, 4.0, 5.9535, 0.859]

**mudroom-bench**: 7 breaks

- door width (class.): a door 953.0 wide: `V4 Mudroom Bench Unit` [0.25, 4.43, 0.46, 1.2, 4.45, 2.4]
- nominal size (class.): a front with a nominal size of 953.0: `V4 Mudroom Bench Unit` [0.25, 4.43, 0.46, 1.2, 4.45, 2.4]
- nominal size (class.): a front with a nominal size of 1943.0: `V4 Mudroom Bench Unit` [0.25, 4.43, 0.46, 1.2, 4.45, 2.4]
- plinth (class.): the lowest front starts 458.5 above the floor: `V4 Mudroom Bench Unit` [0.25, 4.43, 0.46, 1.2, 4.45, 2.4]
- door top (decision): the highest front tops out at 2700.0, not 2800.0: `V4 Mudroom Bench Unit` [0.2815, 3.85, 2.4415, 0.7385, 3.87, 2.6985]
- strip (decision): the strip above is set back 0.0: `V4 Mudroom Bench Unit` [0.25, 3.85, 2.7, 1.2, 3.87, 3.0]
- strip (decision): the strip above is Matt White Joinery: `V4 Mudroom Bench Unit` [0.25, 3.85, 2.7, 1.2, 3.87, 3.0]

**media-wall**: 15 breaks

- gaps (resolves on port): 4.0 between two fronts: `Alt Media Wall` [8.35, 0.25, 0.1, 8.37, 0.798, 0.72]; `Alt Media Wall` [8.35, 0.802, 0.1, 8.37, 1.798, 0.718]
- gaps (resolves on port): 4.0 between two fronts: `Alt Media Wall` [8.35, 2.802, 0.1, 8.37, 3.35, 0.72]; `Alt Media Wall` [8.35, 1.802, 0.1, 8.37, 2.798, 0.718]
- gaps (resolves on port): 4.0 between two fronts: `Alt Media Wall` [8.35, 0.802, 0.1, 8.37, 1.798, 0.718]; `Alt Media Wall` [8.35, 1.802, 0.1, 8.37, 2.798, 0.718]
- gaps (resolves on port): 4.0 between two fronts: `Alt Media Wall` [8.35, 0.802, 0.1, 8.37, 1.798, 0.718]; `Alt Media Wall` [8.35, 0.802, 0.722, 8.37, 2.798, 1.898]
- gaps (resolves on port): 4.0 between two fronts: `Alt Media Wall` [8.35, 0.802, 1.902, 8.37, 1.798, 2.698]; `Alt Media Wall` [8.35, 1.802, 1.902, 8.37, 2.798, 2.698]
- gaps (resolves on port): 4.0 between two fronts: `Alt Media Wall` [8.35, 0.802, 1.902, 8.37, 1.798, 2.698]; `Alt Media Wall` [8.35, 0.802, 0.722, 8.37, 2.798, 1.898]
- gaps (resolves on port): 4.0 between two fronts: `Alt Media Wall` [8.35, 1.802, 0.1, 8.37, 2.798, 0.718]; `Alt Media Wall` [8.35, 0.802, 0.722, 8.37, 2.798, 1.898]
- gaps (resolves on port): 4.0 between two fronts: `Alt Media Wall` [8.35, 1.802, 1.902, 8.37, 2.798, 2.698]; `Alt Media Wall` [8.35, 0.802, 0.722, 8.37, 2.798, 1.898]
- door width (decision): a door 551.0 wide: `Alt Media Wall` [8.35, 0.25, 0.1, 8.37, 0.798, 0.72]
- nominal size (resolves on port): a front with a nominal size of 623.0: `Alt Media Wall` [8.35, 0.25, 0.1, 8.37, 0.798, 0.72]
- door width (decision): a door 551.0 wide: `Alt Media Wall` [8.35, 2.802, 0.1, 8.37, 3.35, 0.72]
- nominal size (resolves on port): a front with a nominal size of 623.0: `Alt Media Wall` [8.35, 2.802, 0.1, 8.37, 3.35, 0.72]
- plinth (resolves on port): the lowest front starts 98.5 above the floor: `Alt Media Wall` [8.35, 0.25, 0.1, 8.37, 0.798, 0.72]
- door top (decision): the highest front tops out at 2699.5, not 2800.0: `Alt Media Wall` [8.35, 0.802, 1.902, 8.37, 1.798, 2.698]
- strip (decision): no strip above the door tops: 

**walk-in-west**: 16 breaks

- door width (decision): a door 515.0 wide: `V4 Walk-in Joinery` [3.93, 4.5795, 5.4015, 3.95, 5.0915, 6.1105]
- nominal size (resolves on port): a front with a nominal size of 712.0: `V4 Walk-in Joinery` [3.93, 4.5795, 5.4015, 3.95, 5.0915, 6.1105]
- door width (decision): a door 515.0 wide: `V4 Walk-in Joinery` [3.93, 5.0945, 5.4015, 3.95, 5.6065, 6.1105]
- nominal size (resolves on port): a front with a nominal size of 712.0: `V4 Walk-in Joinery` [3.93, 5.0945, 5.4015, 3.95, 5.6065, 6.1105]
- door width (decision): a door 515.0 wide: `V4 Walk-in Joinery` [3.93, 5.6095, 5.4015, 3.95, 6.1215, 6.1105]
- nominal size (resolves on port): a front with a nominal size of 712.0: `V4 Walk-in Joinery` [3.93, 5.6095, 5.4015, 3.95, 6.1215, 6.1105]
- door width (decision): a door 515.0 wide: `V4 Walk-in Joinery` [3.93, 6.1245, 5.4015, 3.95, 6.6365, 6.1105]
- nominal size (resolves on port): a front with a nominal size of 712.0: `V4 Walk-in Joinery` [3.93, 6.1245, 5.4015, 3.95, 6.6365, 6.1105]
- door width (decision): a door 515.0 wide: `V4 Walk-in Joinery` [3.93, 6.6395, 5.4015, 3.95, 7.1515, 6.1105]
- nominal size (resolves on port): a front with a nominal size of 712.0: `V4 Walk-in Joinery` [3.93, 6.6395, 5.4015, 3.95, 7.1515, 6.1105]
- door width (decision): a door 515.0 wide: `V4 Walk-in Joinery` [3.93, 7.1545, 5.4015, 3.95, 7.6665, 6.1105]
- nominal size (resolves on port): a front with a nominal size of 712.0: `V4 Walk-in Joinery` [3.93, 7.1545, 5.4015, 3.95, 7.6665, 6.1105]
- plinth (class.): the lowest front starts 2088.0 above the floor: `V4 Walk-in Joinery` [3.93, 4.5795, 5.4015, 3.95, 5.0915, 6.1105]
- filler (resolves on port): a filler 30.5 wide: `V4 Walk-in Joinery` [3.93, 7.6695, 3.312, 3.95, 7.7, 5.4]
- filler (resolves on port): a filler 30.5 wide: `V4 Walk-in Joinery` [3.93, 7.6695, 5.4015, 3.95, 7.7, 6.1105]
- strip (decision): the strip above is Matt White Joinery: `V4 Walk-in Joinery` [3.35, 4.548, 6.004, 3.93, 7.7, 6.3]

**walk-in-east**: 15 breaks

- door width (decision): a door 515.0 wide: `V4 Walk-in Joinery` [5.15, 4.5795, 5.4015, 5.17, 5.0915, 6.1105]
- nominal size (resolves on port): a front with a nominal size of 712.0: `V4 Walk-in Joinery` [5.15, 4.5795, 5.4015, 5.17, 5.0915, 6.1105]
- door width (decision): a door 515.0 wide: `V4 Walk-in Joinery` [5.15, 5.0945, 5.4015, 5.17, 5.6065, 6.1105]
- nominal size (resolves on port): a front with a nominal size of 712.0: `V4 Walk-in Joinery` [5.15, 5.0945, 5.4015, 5.17, 5.6065, 6.1105]
- door width (decision): a door 515.0 wide: `V4 Walk-in Joinery` [5.15, 5.6095, 5.4015, 5.17, 6.1215, 6.1105]
- nominal size (resolves on port): a front with a nominal size of 712.0: `V4 Walk-in Joinery` [5.15, 5.6095, 5.4015, 5.17, 6.1215, 6.1105]
- door width (decision): a door 515.0 wide: `V4 Walk-in Joinery` [5.15, 6.1245, 5.4015, 5.17, 6.6365, 6.1105]
- nominal size (resolves on port): a front with a nominal size of 712.0: `V4 Walk-in Joinery` [5.15, 6.1245, 5.4015, 5.17, 6.6365, 6.1105]
- door width (decision): a door 515.0 wide: `V4 Walk-in Joinery` [5.15, 6.6395, 5.4015, 5.17, 7.1515, 6.1105]
- nominal size (resolves on port): a front with a nominal size of 712.0: `V4 Walk-in Joinery` [5.15, 6.6395, 5.4015, 5.17, 7.1515, 6.1105]
- door width (decision): a door 515.0 wide: `V4 Walk-in Joinery` [5.15, 7.1545, 5.4015, 5.17, 7.6665, 6.1105]
- nominal size (resolves on port): a front with a nominal size of 712.0: `V4 Walk-in Joinery` [5.15, 7.1545, 5.4015, 5.17, 7.6665, 6.1105]
- filler (resolves on port): a filler 30.5 wide: `V4 Walk-in Joinery` [5.15, 7.6695, 3.312, 5.17, 7.7, 5.4]
- filler (resolves on port): a filler 30.5 wide: `V4 Walk-in Joinery` [5.15, 7.6695, 5.4015, 5.17, 7.7, 6.1105]
- strip (decision): the strip above is Matt White Joinery: `V4 Walk-in Joinery` [5.17, 4.548, 6.004, 5.6, 7.7, 6.3]

## Output
- Rows in `sheets/joinery_patched.json`: `run`, `room`, `kind`, `o` (object name), `m` (render material), `b` = [xmin, ymin, zmin, xmax, ymax, zmax] in model metres. `python generators/joinery_rows.py` rewrites the rows of every run that has a spec.
- Blender objects per run (carcass, fronts, plinth, fillers, strips, handles), oak fronts keeping their grain direction / world UVs (see `blender/dv2_helpers.py` boxes_obj, worlduv). Not written yet.
- The model-side scripts are unchanged: `export()` in `blender/v4_walkin.py` and `generators/v4_walkin_new.py` still writes rows in the old shape (`nf`, `hid`, `tag`), and `generators/v5_kitchen_runs_new.py` still builds the stone, oven face and steel. No script in this repo writes the whole of `joinery_patched.json`; a fresh export from the model would bring back the rows the scope rule removed.
- Sheet metadata (title, notes, labels, crop) is in `sheets/joinery_sheets.json`, still by hand.

## Pass mark
`python tests/run_tests.py`: the rows on file are the ones the specs make, every generated run keeps the house rules, and every row belongs to a drawn run. Porting a run changes its golden rows and sheet to the intended values; that change is committed with the port.

## Plan
1. Done: guest wardrobe, kids' wardrobe, office cupboards (full-height doors with top boxes, end panel one side, filler at the wall); laundry west and north (tiers of base, wall and tall units, corner strips, a blind corner, an appliance opening).
2. Done: living west wall (open oak-lined niche across three modules, end panel at the right, black plinth). Hall cupboard (top boxes on the door line with the strip above to suit, back stepped around the column with `back_steps`).
3. Done: the three vanities as one `vanity` type (heights, drawers, handle grooves and mirror cabinets are the type's; a spec gives widths, ends and cabinet spans), and the family bath tall unit as its own run, `family-bath-tall`, on the same sheet. The mirror cabinets' glass shelves are not generated: internal fittings are open for the joiner's recommendation.
4. Next: the mudroom; then the complex runs: kitchen west, north, east and island (start from `generators/v5_kitchen_runs_new.py`), walk-in west and east (`generators/v4_walkin_new.py`), the three vanities, the media wall, the mudroom bench.
5. Blender builder: `blender/joinery_builder.py` takes the render ceiling as an argument, a default plus optional per-zone overrides (`build(repo, 2.9, {'kitchen': 2.7})`; with no argument every zone stays as modelled). It sets each zone's dropped ceiling to it, underside only, with what hangs from it, following the restore and clean protocol of `blender/v4_clean_faces.py`; the slab zones cannot move. It then generates the joinery from the same ceilings with the door-top rule, so the two meet, and scribes each to-suit part to what is really above it: cut where a downstand beam steps it down or a slab steps it up (one BVH over the ceilings, slabs and beams; the scribing is `generators/to_suit.py`, tested without Blender). It reports, per run, the ceiling, door top and strip that result, and every clash with a downstand below the door line. `generators/model_assumptions.py` holds the defaults, the zones' objects and the run-to-zone table; only the builder reads it. Not yet run in Blender. Only replace a hand-made mesh once its run is ported; re-render the views that show it (shot ids in `blender/v4_contractor_set.py`).
6. Rename the model's object names once, in one commit that also updates the goldens.
