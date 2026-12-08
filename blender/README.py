HOUSE MODEL: READ ME
====================
Plot 666, C2. Built from the architect's floor plans (C2 FLOOR PLANS 3) and the site plan.
Last tidy-up: 13 Oct 2026.

UNITS AND DATUMS
- Metres. Ground-floor finished floor = 0.00, first floor = 3.30, roof = 6.60.
- House footprint x 0 to 14.2, y 0 to 8.2. The south facade sits on y = 0 and faces the pool.
- True north in model space is (-0.296, 0.955): the south facade faces about 17 degrees west of south.
- Paving and terraces at -0.15; lawn top at -0.13; pool coping at -0.13, water at -0.27.

OPENING THE FILE
- The Views tab (N panel in the 3D view) is built by the text blocks house_cameras.py and
  house_tools.py. Blender only runs them if Python auto-run is allowed: either click
  "Allow Execution" on the warning bar when the file opens, or tick
  Preferences > Save & Load > Auto Run Python Scripts.

VIEWS TAB (N panel > Views)
- House Cameras: one click per view. Each camera remembers its own exposure and whether the
  upper floors are cut away (custom props "exposure" and "cutaway": "", "FF" or "GF").
  Old/redundant views live in the collapsed "Archived views" list.
- Sun: month, day and time; drives the Sun lamp from the real sun path for this site.
- Colour scheme: interior wall/floor schemes; ground-floor base (white render, limestone,
  sand graffiato); Pool cover open/closed.
- Renders: "Render all views" writes every view to Documents\renders using each camera's
  "render_file" prop (e.g. "37 Pool.png"). This blocks Blender for a long time (46 views).
  New camera? Add a custom prop render_file = "NN Name.png" and it joins the list.

COLLECTIONS
- Ground Floor / First Floor / Roof: structure, windows & doors, furniture, lights, bathrooms,
  mudroom. Cutaway views switch First Floor and Roof off.
- Site & Environment
    Context: terrain, sea, roads, pavements, Neighbours (plots C1, C3, C4 and villas).
    Boundary & Hardscape: paving, boundary/frontage/street walls, gate steps, Carports & Screens.
    Pool: shell, water, steps, cover pit (lid, roller, partition), Pool Cover, pool lights,
          and East Planter & Plant Room (raised hedge planter, pump enclosure).
    Planting: lawns (artificial-grass look, geometry nodes "Lawn Grass"), bougainvillea,
          and the BK olive and hedge instances.
    Sun.
- Interior Cameras, Exterior Cameras (FF cameras sit inside First Floor).
- Archived Views: retired cameras, kept for reference.
- Helpers (hidden): excluded from the view layer, nothing here renders directly.
    Boolean cutters: Site Pool Cutter and Site Lawn Cutter (cut Site Paving), C1/C3/C4 Pool
    Cutter (cut neighbour plots), Kitchen Sink Cutter (cuts the sink hole in Kitchen Worktop). Edit a cutter to change where paving stops.
    Site Grass Blade (the blade the lawns scatter), BV Instances (bougainvillea leaf/bract).
    BK Assets: source collections for downloaded models (BK Olive Tree, BK Olive Potted,
    BK Ficus Hedge). Objects named "BK ..." in the scene are collection instances of these;
    move/rotate/scale the instance, never the source.

NAMING
- Prefixes: GF/FF = floor, FB = family bathroom, ES = en-suite, WC = ground-floor W.C.,
  BR/BD = bedroom furniture and bedding, TR = toddler room, DN = dining, LV = living, BK = BlendKit asset,
  PAL = palette material.
- Repeated parts are numbered "Name 1", "Name 2" rather than Blender's ".001".

DOWNLOADED ASSETS (BlendKit, free licence)
- Add-on: BlendKit (formerly BlenderKit), logged in to Mike's account.
- Files: C:\Users\Mike\blenderkit_data\models. The olive leaf material was retinted
  (silvery grey-green, matte) and the lowest leaves removed to lift the crown.
- From the Python console: T = bpy.app.driver_namespace["house"];
  res, n = T.bk_search("lemon tree"); path = T.bk_download(res[0]);
  T.bk_import(path, "BK Lemon"); T.place("BK Lemon 1", "BK Lemon", (x, y, -0.15), 0, 1.0)

SCRIPTS (Text editor)
- house_cameras.py: Views tab, cameras, sun, colour schemes, pool cover toggle, render handlers
  (final renders use unclamped indirect light; the viewport keeps a clamp for a clean preview).
- house_tools.py: rend(), render_all(), level_cam() (two-point "architectural" cameras),
  BlendKit helpers, and loads house_lib.py.
- house_lib.py: geometry builders used to make furniture, bathrooms and fittings
  (box, cyl, vanity, wc_wallhung, shower_kit, med_cabinet, slat_screen, cushion, uv_metres ...).
- house_palette.py: the living-space palette. Every "PAL ..." material (linens, stripe, boucle,
  knit, travertine, terracotta, stoneware glazes, tan leather, paper shade) is built from the
  PALETTE colours plus four BlendKit source materials ("BK src ..."). Edit a colour and run
  bpy.data.texts["house_palette.py"].as_module().build(); assignments are kept.
- Quick previews: T.preview("name.jpg") renders the current viewport at low samples to
  Documents\renders\archive\_previews (or pass eye=(x,y,z), tgt=(x,y,z), lens=mm).

RENDER SETTINGS
- Cycles GPU, AgX Base Contrast, exposure -0.5 (per camera). Final: 1920x1080, 128 samples,
  OIDN denoise, full global illumination.
- Viewport preview keeps full resolution (pixel size 1x) but cheapens the light transport:
  Fast GI on for the viewport only (2 real bounces, then ambient occlusion), 128 adaptive
  samples, OIDN with albedo+normal, texture limit 2K. Final renders ignore all of this
  (Fast GI render bounces = 0 means off; verified identical).
  Lawn North grass is render-only to keep the viewport quick.

BACKUPS (Documents)
- backup_before_toddler_room.blend, GH4_before_facade.blend, GH4_before_garden.blend,
  GH4_before_cleanup.blend. Render archive: renders\archive\2026-10-13.

KITCHEN
- Kitchen Worktop (marble top and splashback) is its own object, split out of Kitchen Run so the
  sink hole can be a live boolean. Move the sink by moving Kitchen Sink, Kitchen Sink Drain,
  BK Kitchen Tap 1 and the cutter together.
- Worktop styling lives in Ground Floor > GF Kitchen Styling (all BlendKit instances).
- Two extractors on purpose: venting hob plus the box hood.

KNOWN LOOSE ENDS
- Bougainvillea is still procedural (no free BlendKit model).
- Plant room front panels must slide or lift off (hinged doors would swing over the pool).


LEVEL CAMERAS (tilt-shift) - always on
- Every perspective render is two-point: camera level, verticals vertical, framing by lens shift.
- house_tools registers a render_pre handler that runs T.ensure_level(scene.camera) before every
  render (F12, T.rend, T.preview, render_all). It keeps the point the camera was aimed at.
- Left alone: ortho and panorama cameras, views steeper than 35 deg (aerials / top-down), and any
  camera with the custom property free_tilt = True (set it for a deliberate tilted shot).
- T.level_all_cameras() levels every camera in the file at once.
- T.preview(fn, eye, tgt, lens) is level too.
- T.pano(fn, eye, heading_deg, left_deg, right_deg) renders a cylindrical panorama with straight
  verticals for small rooms (heading 0 = north/+Y, 90 = east/+X).


STRUCTURE (LOCKED)
- Columns K1-K13 are objects in "Structural Columns (locked)", GF and FF, taken from the
  Domostatica drawings Σ03 (foundations), Σ04 (GF formwork) and Σ06 (roof formwork), Jul 2026.
  They are unselectable, transform-locked and hidden in renders (they sit inside DV2 Walls).
- Beams in "Structural Beams (locked)" are also fixed. Walls, joinery and openings must work around both.
