# Model restructure plan (House Murray .blend)

Written 9 Dec 2026. Kitchen done; other rooms to follow the same pattern.

## Why
Lessons from the joinery work:
1. Objects mixed categories (island + its stone, kitchen fronts + oven, wall units + extractor, mudroom unit + microwave tower), so every change dragged the others with it.
2. Finishes were shared house-wide ("Matt White Joinery" on every white door), so a colour trial in one room meant swapping materials object by object.
3. Retired geometry sat beside live geometry (hidden "Walls", "(old)" pieces), causing wrong measurements and a Blender hang.
4. v4_clean_faces removes slab faces where something presses against them, leaving holes that rays fall through. Anything that measures the model must read the source meshes.
5. Names carry numbers we no longer trust ("Beams GF ceiling (S.S.L +2.90)") and prefixes are mixed (V4, DV2, Alt, WR, OF, KL).
6. About 50 scripts live both as text blocks in the .blend and in the repo, and drift.
7. Colour and stone variants were hand swaps, undone afterwards.

## Target structure, per room
`<Room>` collection with children:
- `<Room> - Joinery`: only generated runs (joinery_builder), one object per run
- `<Room> - Stone`
- `<Room> - Appliances`
- `<Room> - Sink and tap` / sanitaryware
- `<Room> - Lighting`: fittings with their lights
- `<Room> - Styling`: props (kettles, plants, books)
- `<Room> - Retired`: old hand-made meshes, excluded from the view layer (or moved to an archive file later)

House-wide: Structure (source meshes, never cleaned in place), Openings, Ceilings and bulkheads, Loose furniture, Site and landscape.

Finishes: one material per finish role (e.g. `Finish - Kitchen fronts`), tagged with custom property `finish_role`. Variants are saved materials with the same tag, switched by a looks script, not by hand.

## Kitchen and mudroom: done (9 Dec, saved; backup `GH7_designer_v4_nw_kitchen_SAVEPOINT_5_before_kitchen_restructure.blend`)
- Collection `Kitchen and mudroom` with Joinery, Stone, Appliances, Sink and tap, Lighting, Styling, Retired.
- Joinery: JG kitchen-west/north/east/island and JG mudroom-bench, built from repo 6db0ca7, linked into `Kitchen - Joinery` (they also stay in `Joinery (generated)`, which is excluded from the view layer so other rooms keep their old units until ported).
- Retired (excluded): V4 Kitchen Carcass, V4 Kitchen Fronts, V4 Kitchen Wall Units, V4 Island, V4 Mudroom Bench Unit, V4 Mudroom Filler.
- Split out first: island stone, oven door and trim, extractor (into Stone / Appliances); microwave bar deleted; WC mirror glass split (stays in `Not joinery (split)`).
- Role materials `Finish - Kitchen fronts` (white) and `Finish - Kitchen stone` (Calacatta); looks `Look - Kitchen fronts - satin navy petrol`, `Look - Kitchen stone - Pietra Grigia` (BlenderKit, 2K, packed). Text block `kitchen_looks.py`: `apply(fronts='white'|'navy', stone='calacatta'|'pietra')`.
- `v4_section_export.py` (text block): SECTION_COLS now include the kitchen sub-collections, and an object counts if any of its collections is listed. Plan cut checked: the generated runs replace the old units.
- Empty collections left: `V4 Kitchen Lighting`, `GF Kitchen Styling` (scripts v4_kitchen_lighting / v4_kl_batch still name the first).

## Status 9 Dec, after repo c48b616 (run in Blender, saved)
- build() keeps existing JG objects' collections and reuses finish-role materials: kitchen runs stay in `Kitchen - Joinery` and keep `Finish - Kitchen fronts`. The mudroom bench also takes the kitchen fronts role, since it sits in the same collection.
- split_non_joinery() dry run reports "already split" for all five meshes and changes nothing.
- Visible carcass faces take the front finish. The remaining white band under the 450 oak units is the extractor object (`V4 Kitchen Wall Units - Appliance Steel`), not joinery.

## Next
1. Island ends are closed by the stone (by others): mark them covered so the island carcass stays white board, not oak.
2. Extractor: render look only (darker brushed steel or a front panel).
3. Repeat the kitchen pattern room by room: hall, living, office, bedrooms, walk-in, bathrooms, laundry. Swap old units for generated, split non-joinery first, retire old meshes, render the room's views before and after.
4. Scripts: the .blend loads scripts from the repo path instead of embedded copies.
5. Rename by `<Room> <Category> <Part>` once each room is done; drop numbers from collection names.
