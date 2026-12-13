# House Murray: drawing and render pipeline

Copied from the cloud working session on 8 Dec 2026 so it also lives on this machine.
The Blender file (C:\Users\Mike\Downloads\GH7_designer_v4_nw_kitchen.blend) also holds every script below as a text block; `blender/` is a plain-file export of those blocks.

## Folders
- `sheets/` - builds the PDFs in Contractor pack (Python 3, needs matplotlib, shapely, ezdxf, Pillow).
  - `build_sheets2.py <outdir>` -> Floor plans.pdf + A-101/A-102 (png, dxf, underlay). Reads `archive/_previews/cut2_gf.json`, `cut2_ff.json`, `extras.json`, `laundry_low.json` and the plan underlays in `V4 Site/`. Imports `plangeo.py`. Uses `footprints_ff.json` next to it.
  - `rcp_sheets.py <outdir>` -> Ceiling plans (draft).pdf. Reads `archive/_previews/rcp.json`; imports build_sheets2.
  - `joinery_sheets.py <outdir>` -> Joinery drawings.pdf + one PNG per sheet, named by sheet id. Reads two files next to it: `joinery_patched.json` (the rows: one box each, with its run, room and kind; exported from the model, hand-patched since) and `joinery_sheets.json` (the sheets: which runs each draws, which it shows for context, notes and labels; the order of `sections` gives the printed J numbers).
  - `levels.py`: the finished floor and slab level of each storey, used by the joinery, elevation and plan sheets and by the generator. It also records the ground floor's soffits (`SOFFIT`), which only the Blender builder reads, to check the model; they are never printed.
  - `elev_sheets.py <imgdir> <out.pdf>` -> Elevations.pdf from the four elevation renders (e_n, e_e, e_s, e_w) in `V4 Site/Contractor set/`.
  - Font: every sheet uses Inter, bundled in `sheets/fonts/` (SIL Open Font Licence) and pinned by `house_font.py`, so output does not depend on which fonts the machine has installed. It also turns text hinting off, which otherwise spaces the lettering differently from one machine to the next.
  - Set `HOUSE_RENDERS` to the renders folder (e.g. `C:\Users\Mike\Documents\renders`); default is the cloud path.
- `generators/` - the old kitchen (`v5_kitchen_runs_new`, retired) and walk-in (`v4_walkin_new`) generators; `joinery_rows.py` (rows from `specs/`), `to_suit.py` and `model_assumptions.py` (assumed ceilings for renders, read only by `blender/joinery_builder.py`).
- `device_tools/` - `booklet_pil.py <imgdir> <out.pdf>` (render booklet), `contact.py <dir> <out.jpg> ids...` (contact sheets).
- `blender/` - every text block from the .blend, plus `joinery_builder.py` (builds every run from `specs/` into its room's '<Room> - Joinery' collection), which is not in the .blend yet. Retired, never to be run again: `v5_kitchen_runs.py`, `v4_wall_units.py` and `v4_west_wall.py` rebuild the old hand-made kitchen meshes; `v4_kitchen_lighting.py` and `v4_kl_batch.py` were written for the old kitchen (its lights are now in 'Kitchen - Lighting'). `export_rcp.py` refreshes the beams and ceilings of the model export in `tests/fixtures`. Key ones: `v4_contractor_set.py` (SHOTS list, `run(ids, out_dir, pct, spp, tl)`), `v4_section_export.py` (plan cuts), `v4_window_system.py` (all windows from the WINDOWS spec), `v4_clean_faces.py` (restore_sources / clean_all for wall edits), `v4_porch_looks.py` (exterior and dusk looks), `kitchen_looks.py` (kitchen fronts and stone looks, by finish role), `house_tools.py`, `house_cameras.py`.
- `tests/` - regression tests: frozen inputs, golden outputs and `run_tests.py`. See below and `tests/README.md`.
- `NOTES.md` - running log of every decision and model change, with object names and numbers.

## Tests
`pip install -r requirements.txt`, then `python tests/run_tests.py` from this folder (about 25 s). It rebuilds every sheet from `tests/fixtures/` (a frozen copy of the inputs) and compares with `tests/golden/`:
- joinery boxes per run, matched on kind, every coordinate within 1 mm (the precise check; the generator must reproduce these)
- every joinery row belongs to a run that a sheet draws
- the rows on file for each run with a spec are the ones `generators/joinery_rows.py` makes from it, and they keep the house rules
- every row comes from a spec
- joinery sheet summaries (overall sizes within 1 mm, row and front counts exactly)
- every piece of text on every page: string, size and rotation exactly, position within 1 mm
- every sheet as an image, as a loose layout check (joinery sheets, A-101, A-102, ceiling plans, elevations); diffs go to `tests/_out/diff/` with changed pixels in red

`python tests/run_tests.py joinery` (or `plans`, `ceiling`, `elevations`) runs one part. After an intended change, `--update` rewrites the golden files; commit them with the change. An unknown part name stops the run. Golden images need matplotlib 3.11.2 (pinned in `requirements.txt` with Pillow and pymupdf, Python 3.11+): other versions draw lettering slightly differently and fail every sheet. The runner warns when versions differ; installing the pin or running `--update` once on an unchanged checkout fixes it. The joinery box checks do not depend on it.

## Known rough edges
- Joinery is mostly hand-edited meshes. `generators/joinery_rows.py` writes the rows of the runs that have a spec in `specs/` (three so far); the rest of `joinery_patched.json` is an export, hand-patched. The Blender builder from the same specs is not written. See `TASK_joinery_generator.md`.
- West elevation gets a white-balance correction in post after rendering (see NOTES, search "WB").
- Final renders use `pct 100, spp 400, tl 180`; previews `pct 35, spp 40, tl 15`.
