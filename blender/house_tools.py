"""House tools: render, camera and asset helpers for this model.

Runs automatically when the file opens (if Python auto-run is allowed) and puts its
helpers into bpy.app.driver_namespace so they can be used from the Python console:

    T = bpy.app.driver_namespace["house"]
    T.rend("Camera Pool")                 # render one view to its numbered file
    T.render_all(pct=100, spp=128)        # every view that has a render_file
    T.level_cam("Camera Pool", (6.1, -3.55, 1.55), (16.5, -3.55, 0.2), 22)
    T.bk_search("olive tree")             # BlendKit search (free models)
    T.bk_import(asset, "BK Olive Tree")   # download + append into Helpers > BK Assets

The Views sidebar tab also gets a "Render all views" button (see house_cameras.py for the
rest of that tab).
"""
from bpy.app.handlers import persistent
from mathutils import Vector, Matrix, Euler
import bpy, math, os, json, uuid, types, threading, urllib.request, urllib.parse
from mathutils import Vector

RENDER_DIR = r"C:\Users\Mike\Documents\renders"
FF = "First Floor (ΚΑΤΟΨΗ ΟΡΟΦΟΥ)"
RF = "Roof (ΚΑΤΟΨΗ ΟΡΟΦΗΣ)"
ASSET_COLL = "BK Assets"
METER_KEY = 0.17   # scene-linear value the metering ball should land on (calibrated on the office)

# ---------------------------------------------------------------- house_lib (geometry builders)
def load_lib():
    """Execute the 'house_lib.py' text block into a dict (box, cyl, vanity, ...)."""
    ns = {"__name__": "house_lib"}
    exec(compile(bpy.data.texts["house_lib.py"].as_string(), "house_lib.py", "exec"), ns)
    return ns

# ---------------------------------------------------------------- cameras
def _layer(name):
    def find(lc):
        if lc.collection.name == name: return lc
        for ch in lc.children:
            r = find(ch)
            if r: return r
    return find(bpy.context.view_layer.layer_collection)

DAY_LOOK, LAMP_LOOK = "AgX - Medium High Contrast", "AgX - Base Contrast"

DAY_LAMPS = 0.12   # lamp brightness in daylight views, as a fraction of their evening power

def light_mode(mode):
    """'day' dims every lamp to DAY_LAMPS (sun and sky do the lighting, lamps are warm accents);
    'lamps' restores full power."""
    sc = bpy.context.scene
    if sc.get("light_mode", "lamps") == mode: return
    for o in bpy.data.objects:
        if o.type != "LIGHT" or o.data.type == "SUN": continue
        if mode == "day":
            o.data["lamps_energy"] = o.data.energy; o.data.energy *= DAY_LAMPS
        elif "lamps_energy" in o.data:
            o.data.energy = o.data["lamps_energy"]
    sc["light_mode"] = mode

def apply_camera(cam):
    """Make cam active and apply its props: 'cutaway' ('', 'FF' or 'GF'), and lighting.
    'light' = 'day'   -> lamps off, DAY_LOOK, 'exposure_day' and 'whitepoint' (set by meter()).
    'light' = 'mixed' -> same but lamps stay on (rooms too dark for daylight alone).
    Otherwise ('lamps') lamps on, LAMP_LOOK and 'exposure' (the old behaviour)."""
    sc = bpy.context.scene
    sc.camera = cam
    hide = {"GF": (FF, RF), "FF": (RF,)}.get(cam.get("cutaway", ""), ())
    for n in (FF, RF):
        lc = _layer(n)
        if lc: lc.exclude = n in hide
    vs = sc.view_settings
    mode = cam.get("light", "lamps")
    light_mode("day" if mode == "day" else "lamps")
    if mode in ("day", "mixed"):
        vs.look = DAY_LOOK
        vs.exposure = float(cam.get("exposure_day", 1.9))
        wp = cam.get("whitepoint")
        vs.use_white_balance = wp is not None
        if wp is not None: vs.white_balance_whitepoint = list(wp)
    else:
        vs.look = LAMP_LOOK; vs.use_white_balance = False
        vs.exposure = float(cam.get("exposure", -0.5))

def meter(camname, wb_strength=0.7, key=None, mode=None, dark=2.9, floor=1.4):
    """Daylight metering for a camera, like a photographer's grey card: drops a white ball
    in front of the camera, renders a tiny lamps-off probe, and stores 'exposure_day' and
    'whitepoint' on the camera, with 'light' = 'day' (or 'mixed', lamps on, if the room is
    too dark for daylight alone). Returns (exposure, whitepoint)."""
    import numpy as np
    from bpy_extras.object_utils import world_to_camera_view
    sc = bpy.context.scene; cam = bpy.data.objects[camname]
    apply_camera(cam); light_mode("lamps" if mode == "mixed" else "day")
    dg = bpy.context.evaluated_depsgraph_get()
    fwd = cam.matrix_world.to_quaternion() @ Vector((0, 0, -1))
    hit, loc, *_ = sc.ray_cast(dg, cam.location + fwd * 0.3, fwd)
    dist = max(0.9, min(2.2, 0.45 * ((loc - cam.location).length if hit else 4.0)))
    me = bpy.data.meshes.new("_MeterBall"); ball = bpy.data.objects.new("_MeterBall", me)
    import bmesh
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=0.09); bm.to_mesh(me); bm.free()
    mat = bpy.data.materials.get("_MeterWhite") or bpy.data.materials.new("_MeterWhite")
    mat.use_nodes = True
    p = mat.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (0.8, 0.8, 0.8, 1); p.inputs["Roughness"].default_value = 1.0
    me.materials.append(mat)
    ball.location = cam.location + fwd * dist
    sc.collection.objects.link(ball)
    r = sc.render; c = sc.cycles; ims = r.image_settings
    old = (r.resolution_percentage, c.samples, c.time_limit, r.filepath, ims.file_format, ims.color_depth)
    path = os.path.join(PREVIEW_DIR, "_meter.exr")
    try:
        r.resolution_percentage = 20; c.samples = 96; c.time_limit = 20
        ims.file_format = "OPEN_EXR"; ims.color_depth = "32"; r.filepath = path
        bpy.context.view_layer.update()
        uv = world_to_camera_view(sc, cam, ball.location)
        edge = world_to_camera_view(sc, cam, ball.location + cam.matrix_world.to_quaternion() @ Vector((0.09, 0, 0)))
        bpy.ops.render.render(write_still=True)
    finally:
        r.resolution_percentage, c.samples, c.time_limit, r.filepath, ims.file_format, ims.color_depth = old
        bpy.data.objects.remove(ball, do_unlink=True); bpy.data.meshes.remove(me)
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[:, :, :3]
    bpy.data.images.remove(img)
    cx, cy = uv.x * w, uv.y * h; rad = max(2.0, abs(edge.x - uv.x) * w * 0.6)
    yy, xx = np.mgrid[0:h, 0:w]
    m = (xx - cx) ** 2 + (yy - cy) ** 2 <= rad ** 2
    rgb = px[m].mean(axis=0)
    Y = px @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    ball_lum = float(rgb @ np.array([0.2126, 0.7152, 0.0722]))
    frame = Y[~m]; frame = frame[frame <= np.percentile(frame, 85)]      # ignore windows
    frame_lum = float(np.exp(np.log(np.maximum(frame, 1e-4)).mean()))
    cam["meter_ball"] = ball_lum; cam["meter_frame"] = frame_lum
    lum = math.sqrt(ball_lum * frame_lum)       # half incident (ball), half reflected (frame)
    key = key if key is not None else METER_KEY
    exp = max(-1.0, min(3.6, math.log2(key / max(lum, 1e-5))))
    wp = rgb / rgb.max(); wp = np.maximum((1 - wb_strength) + wb_strength * wp, 0.8)   # never correct by more than this
    if mode is None and exp > dark:          # too dark for daylight alone: meter again with lamps on
        return meter(camname, wb_strength, key, "mixed", dark, floor)
    if mode != "mixed" and 0.6 <= exp < floor: exp = floor      # interior daylight is never this bright; the ball was fooled
    cam["light"] = mode or "day"; cam["exposure_day"] = round(exp, 2); cam["whitepoint"] = [round(float(x), 4) for x in wp]
    cam["meter_lum"] = lum
    return cam["exposure_day"], cam["whitepoint"]

def level_cam(name, loc, target, lens):
    """Level (two-point) camera at loc looking at target; vertical framing via shift_y."""
    c = bpy.data.objects[name]
    loc, target = Vector(loc), Vector(target)
    d = target - loc
    c.location = loc
    c.rotation_mode = "XYZ"
    c.rotation_euler = (math.pi / 2, 0, math.atan2(d.y, d.x) - math.pi / 2)
    c.data.lens = lens
    c.data.shift_x = 0
    c.data.shift_y = round(max(-0.25, min(0.25, d.z / math.hypot(d.x, d.y) * lens / 36)), 3)
    return c

# ---------------------------------------------------------------- rendering
def rend(camname, fn=None, pct=100, spp=None, tl=None):
    """Render a camera to RENDER_DIR. fn defaults to the camera's 'render_file' prop.
    Daylight cameras default to 384 samples / 90 s, lamp-lit ones to 128 / 40 s."""
    sc = bpy.context.scene
    cam = bpy.data.objects[camname]
    fn = fn or cam.get("render_file") or (camname + ".png")
    apply_camera(cam)
    day = cam.get("light", "lamps") in ("day", "mixed")
    spp = spp or (384 if day else 128); tl = tl or (90 if day else 40)
    sc.render.resolution_percentage = pct
    sc.cycles.samples = spp
    sc.cycles.time_limit = tl
    sc.render.filepath = os.path.join(RENDER_DIR, fn)
    bpy.ops.render.render(write_still=True)
    return sc.render.filepath

def views():
    """Cameras with a render_file, excluding Archived Views, in file order."""
    cams = [o for o in bpy.data.objects if o.type == "CAMERA" and o.get("render_file")
            and not any(c.name == "Archived Views" for c in o.users_collection)]
    return sorted(cams, key=lambda o: o["render_file"])

def render_all(pct=100, spp=None, tl=None):
    out = []
    for c in views():
        out.append(rend(c.name, None, pct, spp, tl))
    return out

class HOUSE_OT_render_all(bpy.types.Operator):
    bl_idname = "house.render_all"
    bl_label = "Render all views"
    bl_description = "Render every view with a render_file to the renders folder (blocks Blender for a while)"
    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)
    def execute(self, context):
        n = len(render_all())
        self.report({"INFO"}, f"Rendered {n} views to {RENDER_DIR}")
        return {"FINISHED"}

class HOUSE_PT_tools(bpy.types.Panel):
    bl_space_type = "VIEW_3D"; bl_region_type = "UI"; bl_category = "Views"; bl_label = "Renders"
    bl_options = {"DEFAULT_CLOSED"}
    def draw(self, context):
        col = self.layout.column()
        col.label(text=f"{len(views())} views → renders folder")
        col.operator("house.render_all", icon="RENDER_STILL")

# ---------------------------------------------------------------- BlendKit
def _bk_api():
    from bl_ext.user_default.blenderkit import global_vars
    return f"{global_vars.SERVER}/api/v1"

def _bk_key():
    return bpy.context.preferences.addons["bl_ext.user_default.blenderkit"].preferences.api_key

def bk_get(url):
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + _bk_key(), "User-Agent": "blender"})
    return json.load(urllib.request.urlopen(req, timeout=30))

def bk_search(q, n=20, extra="asset_type:model is_free:true"):
    """Return (results, total). Each result is the raw BlendKit asset dict."""
    d = bk_get(f"{_bk_api()}/search/?query={urllib.parse.quote(q + ' ' + extra)}&page_size={n}")
    return d.get("results", []), d.get("count")

def bk_download(asset, ftype="resolution_1K"):
    """Download one file of an asset (blocking). Returns the local .blend path."""
    f = next(f for f in asset["files"] if f["fileType"] == ftype)
    url = bk_get(f["downloadUrl"] + "?scene_uuid=" + str(uuid.uuid4()))["filePath"]
    folder = os.path.join(os.path.expanduser("~"), "blenderkit_data", "models",
                          asset["name"].replace("/", "_").strip() + "_" + asset["id"][:8])
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, os.path.basename(url.split("?")[0]))
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "blender"}), timeout=600) as r, open(path, "wb") as o:
        o.write(r.read())
    return path

def bk_import(path, new_name):
    """Append the first collection of a downloaded .blend into Helpers > BK Assets as new_name.
    Place it with collection-instance empties named 'BK ...' (see existing olives/hedges)."""
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.collections = src.collections[:1]
    c = dst.collections[0]
    c.name = new_name
    bpy.data.collections[ASSET_COLL].children.link(c)
    return c

def place(name, coll, loc, rot_z_deg=0, scale=1.0, into="Planting"):
    e = bpy.data.objects.new(name, None)
    e.instance_type = "COLLECTION"; e.instance_collection = bpy.data.collections[coll]
    e.location = loc; e.rotation_euler = (0, 0, math.radians(rot_z_deg))
    e.scale = scale if isinstance(scale, tuple) else (scale,) * 3
    bpy.data.collections[into].objects.link(e)
    return e

# ---------------------------------------------------------------- quick previews
PREVIEW_DIR = os.path.join(RENDER_DIR, "archive", "_previews")

def preview(fn, eye=None, tgt=None, lens=None, spp=24, pct=50):
    """Low-sample still to renders/archive/_previews/<fn> (JPEG). With no eye/tgt it
    copies the current 3D viewport; otherwise it aims from eye to tgt. Uses a
    temporary '_PreviewCam' that only sits in the scene while rendering."""
    from mathutils import Vector
    sc = bpy.context.scene
    cam = bpy.data.objects.get("_PreviewCam")
    if not cam:
        cam = bpy.data.objects.new("_PreviewCam", bpy.data.cameras.new("_PreviewCam"))
    for c in list(cam.users_collection): c.objects.unlink(cam)
    sc.collection.objects.link(cam)
    cam.data.sensor_width = 36
    if eye is None:
        for a in bpy.context.screen.areas:
            if a.type == 'VIEW_3D':
                s = a.spaces.active
                cam.matrix_world = s.region_3d.view_matrix.inverted(); cam.data.lens = s.lens; cam.data.shift_x = cam.data.shift_y = 0; break
    else:
        # level (two-point) camera: verticals stay vertical, framing via lens shift (as level_cam)
        e, t = Vector(eye), Vector(tgt)
        d = t - e
        cam.location = e
        cam.rotation_mode = "XYZ"
        cam.rotation_euler = (math.pi / 2, 0, math.atan2(d.y, d.x) - math.pi / 2)
        cam.data.lens = lens or 22
        cam.data.shift_x = 0
        cam.data.shift_y = max(-0.5, min(0.5, d.z / math.hypot(d.x, d.y) * cam.data.lens / 36))
    r = sc.render; fmt = r.image_settings.file_format
    old = (sc.camera, r.resolution_percentage, sc.cycles.samples, r.filepath)
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    try:
        sc.camera = cam; r.resolution_percentage = pct; sc.cycles.samples = spp
        r.image_settings.file_format = 'JPEG'; r.filepath = os.path.join(PREVIEW_DIR, fn)
        bpy.ops.render.render(write_still=True)
    finally:
        sc.camera, r.resolution_percentage, sc.cycles.samples, r.filepath = old
        r.image_settings.file_format = fmt
        sc.collection.objects.unlink(cam)
    return os.path.join(PREVIEW_DIR, fn)


# ---------------------------------------------------------------- level cameras (tilt-shift)
# Every perspective render should be two-point: camera level, verticals vertical, framing
# done with lens shift (what a tilt-shift lens does). ensure_level() converts any pitched
# camera in place, keeping the point it was aimed at; a render_pre handler (registered
# below) runs it on the scene camera before *every* render, F12 included.
# Opt out per camera with cam["free_tilt"] = True (e.g. a deliberate worm's-eye shot).
LEVEL_MAX_PITCH = 35.0      # steeper than this is an aerial / top-down view: left alone
LEVEL_MAX_SHIFT = 0.6

def ensure_level(cam, max_pitch_deg=LEVEL_MAX_PITCH):
    """Make a pitched perspective camera level, re-framing with shift_y. Returns True if changed.
    Skips non-perspective (ortho / panorama) cameras, steep aerial views and free_tilt cameras."""
    if cam is None or cam.type != "CAMERA" or cam.data.type != "PERSP" or cam.get("free_tilt"):
        return False
    M = cam.matrix_world
    f = (M.to_3x3() @ Vector((0, 0, -1))).normalized()       # where the lens points
    up = (M.to_3x3() @ Vector((0, 1, 0))).normalized()
    horiz = math.hypot(f.x, f.y)
    pitch = math.degrees(math.atan2(f.z, horiz))
    if abs(pitch) > max_pitch_deg or horiz < 1e-6:
        return False
    if abs(pitch) < 0.05 and abs(up.z - 1.0) < 1e-4:            # already level, no roll
        return False
    loc = M.to_translation()
    yaw = math.atan2(f.y, f.x) - math.pi / 2
    cam.rotation_mode = "XYZ"
    cam.matrix_world = Matrix.Translation(loc) @ Euler((math.pi / 2, 0, yaw)).to_matrix().to_4x4()
    d = cam.data
    sh = math.tan(math.radians(pitch)) * d.lens / d.sensor_width
    d.shift_y = round(max(-LEVEL_MAX_SHIFT, min(LEVEL_MAX_SHIFT, d.shift_y + sh)), 4)
    return True

def level_all_cameras():
    """Run ensure_level over every camera in the file; returns the names it changed."""
    return [o.name for o in bpy.data.objects if o.type == "CAMERA" and ensure_level(o)]

@persistent
def _level_before_render(scene, *args):
    try:
        if ensure_level(scene.camera):
            print("house_tools: levelled", scene.camera.name, "before render")
    except Exception as e:
        print("house_tools: ensure_level failed:", e)

def pano(fn, eye, heading_deg, left_deg=100, right_deg=60, down=0.8, up=0.95, spp=64, pct=60, px_per_rad=800):
    """Wide room shot with straight verticals: a central-cylindrical panorama from eye,
    facing heading_deg (0 = +Y/north, 90 = +X/east), sweeping left_deg / right_deg either side.
    down / up are the vertical extents as tan(angle) (0.8 ~ 39 degrees). JPEG to the previews folder."""
    sc = bpy.context.scene
    cd = bpy.data.cameras.get("_PanoCam") or bpy.data.cameras.new("_PanoCam")
    cam = bpy.data.objects.get("_PanoCam") or bpy.data.objects.new("_PanoCam", cd)
    for c in list(cam.users_collection): c.objects.unlink(cam)
    sc.collection.objects.link(cam)
    cd.type = "PANO"; cd.panorama_type = "CENTRAL_CYLINDRICAL"; cd.clip_start = 0.05
    cd.central_cylindrical_range_u_min = -math.radians(left_deg)
    cd.central_cylindrical_range_u_max = math.radians(right_deg)
    cd.central_cylindrical_range_v_min = -down; cd.central_cylindrical_range_v_max = up
    cam.location = Vector(eye); cam.rotation_mode = "XYZ"
    cam.rotation_euler = (math.pi / 2, 0, -math.radians(heading_deg))
    r = sc.render; fmt = r.image_settings.file_format
    old = (sc.camera, r.resolution_x, r.resolution_y, r.resolution_percentage, sc.cycles.samples, r.filepath)
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    try:
        sc.camera = cam
        r.resolution_x = int(px_per_rad * math.radians(left_deg + right_deg))
        r.resolution_y = int(px_per_rad * (down + up))
        r.resolution_percentage = pct; sc.cycles.samples = spp
        r.image_settings.file_format = "JPEG"; r.filepath = os.path.join(PREVIEW_DIR, fn)
        bpy.ops.render.render(write_still=True)
    finally:
        sc.camera, r.resolution_x, r.resolution_y, r.resolution_percentage, sc.cycles.samples, r.filepath = old
        r.image_settings.file_format = fmt
        sc.collection.objects.unlink(cam)
    return os.path.join(PREVIEW_DIR, fn)

# ---------------------------------------------------------------- register
_classes = (HOUSE_OT_render_all, HOUSE_PT_tools)

def register():
    for c in _classes:
        try: bpy.utils.unregister_class(c)
        except Exception: pass
        bpy.utils.register_class(c)
    mod = types.SimpleNamespace(**{k: v for k, v in globals().items()
                                   if callable(v) and not k.startswith("_") and not isinstance(v, type)})
    mod.RENDER_DIR = RENDER_DIR
    hs = bpy.app.handlers.render_pre
    for h in list(hs):
        if getattr(h, "__name__", "") == "_level_before_render": hs.remove(h)
    hs.append(_level_before_render)
    ns = bpy.app.driver_namespace
    ns["house"] = mod
    try: ns["HL"] = load_lib()
    except Exception as e: print("house_tools: could not load house_lib.py:", e)

register()