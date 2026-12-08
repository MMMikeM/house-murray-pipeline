# House Murray: drawing and render pipeline

Copied from the cloud working session on 8 Dec 2026 so it also lives on this machine.
The Blender file (C:\Users\Mike\Downloads\GH7_designer_v4_nw_kitchen.blend) also holds every script below as a text block; `blender/` is a plain-file export of those blocks.

## Folders
- `sheets/` - builds the PDFs in Contractor pack (Python 3, needs matplotlib, shapely, ezdxf, Pillow).
  - `build_sheets2.py <outdir>` -> Floor plans.pdf + A-101/A-102 (png, dxf, underlay). Reads `archive/_previews/cut2_gf.json`, `cut2_ff.json`, `extras.json`, `laundry_low.json` and the plan underlays in `V4 Site/`. Imports `plangeo.py`. Uses `footprints_ff.json` next to it.
  - `rcp_sheets.py <outdir>` -> Ceiling plans (draft).pdf. Reads `archive/_previews/rcp.json`; imports build_sheets2.
  - `joinery_sheets.py <outdir>` -> Joinery drawings.pdf + J-xx.png. Reads `joinery_patched.json` next to it (box rows exported from the model, hand-patched since).
  - `elev_sheets.py <imgdir> <out.pdf>` -> Elevations.pdf from the four elevation renders (e_n, e_e, e_s, e_w) in `V4 Site/Contractor set/`.
  - Set `HOUSE_RENDERS` to the renders folder (e.g. `C:\Users\Mike\Documents\renders`); default is the cloud path.
- `generators/` - kitchen (`v5_kitchen_runs`) and walk-in (`v4_walkin`) generators, same as the text blocks in the .blend.
- `device_tools/` - `booklet_pil.py <imgdir> <out.pdf>` (render booklet), `contact.py <dir> <out.jpg> ids...` (contact sheets).
- `blender/` - every text block from the .blend. Key ones: `v4_contractor_set.py` (SHOTS list, `run(ids, out_dir, pct, spp, tl)`), `v4_section_export.py` (plan cuts), `v4_window_system.py` (all windows from the WINDOWS spec), `v4_clean_faces.py` (restore_sources / clean_all for wall edits), `v4_porch_looks.py` (exterior and dusk looks), `house_tools.py`, `house_cameras.py`.
- `NOTES.md` - running log of every decision and model change, with object names and numbers.

## Known rough edges
- Joinery is mostly hand-edited meshes; `joinery_patched.json` is an export, not a spec. Plan: one JSON spec per run feeding one generator that builds the Blender geometry and writes the drawing rows.
- West elevation gets a white-balance correction in post after rendering (see NOTES, search "WB").
- Final renders use `pct 100, spp 400, tl 180`; previews `pct 35, spp 40, tl 15`.
