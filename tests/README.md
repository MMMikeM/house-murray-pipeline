# Tests

`python tests/run_tests.py` rebuilds every sheet from the frozen inputs in `fixtures/` and compares with `golden/`. About 25 seconds.

## What is checked
- **Joinery boxes** (`golden/joinery_rows/<run>.json`): every box the joinery sheets draw, per run, each matched to its own box of the same kind, every coordinate within 1 mm. This is the precise check, and the target for the JSON-spec generator: it must reproduce these rows.
- **Joinery summaries** (`golden/joinery_summary.json`): overall width, depth and height per sheet within 1 mm (a height that follows the ceiling is "to suit" and must match exactly), row count and front count exactly.
- **Door-top rule** (no golden file): every generated run at ceilings of 2 600, 2 749, 2 750, 2 900 and 3 200 keeps the house rules, its parts marked to suit meet the ceiling, and nothing below the top row moves.
- **Sheet text** (`golden/text/<part>.json`): every piece of text on every page, recorded by `hooks/with_text_dump.py`, which runs each sheet script unchanged and wraps matplotlib's save. Strings, sizes and rotations must match exactly and positions within 1 mm on the sheet. A deleted label or a dimension that changed from 1 950 to 1 590 fails here by name. This is the check for plans, ceiling plans and elevations, which have no row data.
- **Sheet images** (`golden/images/`): the joinery sheets (`J-<sheet id>.png`), A-101, A-102, the two ceiling plan sheets and the four elevation sheets. An image fails when more than 0.2% of its pixels change; diffs are written to `tests/_out/diff/` with changed pixels in red. These catch layout, label and linework changes; moves of a few millimetres are below a pixel at sheet scale, which is why the box check exists.

## Inputs (`fixtures/renders/`, a frozen copy of the renders folder as of 8 Dec 2026)
- `archive/_previews/cut2_gf.json`, `cut2_ff.json` - plan section cuts from Blender
- `archive/_previews/extras.json`, `laundry_low.json` - joinery and fittings outlines for the plans
- `archive/_previews/rcp.json` - beams, ceilings and lights for the ceiling plans
- `V4 Site/Ground floor - plan.jpg`, `First floor - plan.jpg` - plan underlay renders
- `V4 Site/Contractor set/e_n.jpg` .. `e_w.jpg` - elevation renders
**A golden of a frozen run is a "nothing changed by accident" check, not a statement that the run is correct.** A frozen run is one that no spec in `specs/` generates yet. Its house-rule breaks are listed in `specs/known_defects.json` (run, rule, reason); the test prints that list on every run, fails on a break or an unassigned row that is not on it, and fails on an entry nothing needs any more. `--update` refuses to accept a changed frozen row and prints the rows; `--update --accept-frozen` accepts them.

The joinery input is `sheets/joinery_patched.json` itself. For runs that have a spec in `specs/`, the test also checks that those rows are what `generators/joinery_rows.py` makes from the spec.

## Updating
When a change is intended, run `python tests/run_tests.py --update` and commit the new golden files with the change, so the diff shows what moved. `python tests/run_tests.py joinery` (or `plans`, `ceiling`, `elevations`) runs one part; a name that is not a part stops the run. `--update` also deletes golden files the updated parts no longer produce.

Golden images were made with matplotlib 3.11.2 (FreeType 2.14.3); `golden/meta.json` records, per part, the matplotlib, FreeType, pymupdf and Pillow versions and the hinting setting, so updating one part does not relabel the others. The font is pinned to Inter (bundled in `sheets/fonts/`), but text still rasterises slightly differently on other matplotlib builds (3.10 shifts the lettering by a pixel or so and fails most sheets by 1 to 3%, with identical linework), so `requirements.txt` pins 3.11.2, which needs Python 3.11 or later. If the runner warns about a version mismatch, either install the pinned version or run `--update` once on an unchanged checkout to make golden images for that machine. The joinery box and summary checks do not depend on any of this.
