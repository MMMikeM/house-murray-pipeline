import os
import bpy

FF = "First Floor (ΚΑΤΟΨΗ ΟΡΟΦΟΥ)"
RF = "Roof (ΚΑΤΟΨΗ ΟΡΟΦΗΣ)"

def _lc(name):
    def find(lc):
        if lc.collection.name == name: return lc
        for ch in lc.children:
            r = find(ch)
            if r: return r
    return find(bpy.context.view_layer.layer_collection)

def _apply_cutaway(mode):
    hide = {"GF": (FF, RF), "FF": (RF,)}.get(mode, ())
    for name in (FF, RF):
        lc = _lc(name)
        if lc: lc.exclude = name in hide

class HOUSE_OT_set_camera(bpy.types.Operator):
    bl_idname = "house.set_camera"
    bl_label = "Look through camera"
    bl_description = "Make this the active camera and look through it"
    cam: bpy.props.StringProperty()
    def execute(self, context):
        ob = context.scene.objects.get(self.cam)
        if not ob: return {"CANCELLED"}
        context.scene.camera = ob
        _apply_cutaway(ob.get("cutaway", ""))
        context.scene.view_settings.exposure = float(ob.get("exposure", -0.5))
        for area in context.screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.region_3d.view_perspective = "CAMERA"
                region = [r for r in area.regions if r.type == "WINDOW"][0]
                with context.temp_override(area=area, region=region):
                    bpy.ops.view3d.view_center_camera()
        return {"FINISHED"}

class HOUSE_PT_cameras(bpy.types.Panel):
    bl_space_type = "VIEW_3D"; bl_region_type = "UI"; bl_category = "Views"; bl_label = "House Cameras"
    def draw(self, context):
        arch = [o for o in context.scene.objects if o.type == "CAMERA" and any(c.name == "Archived Views" for c in o.users_collection)]
        cams = [o for o in context.scene.objects if o.type == "CAMERA" and o not in arch]
        def rf(o): return os.path.splitext(o.get("render_file", ""))[0]
        def grp(lo, hi): return [o for o in cams if rf(o)[:2].isdigit() and lo <= int(rf(o)[:2]) < hi]
        groups = (("Site & exterior", grp(0, 20)), ("Ground floor", grp(20, 40)), ("First floor", grp(40, 100)),
                  ("Other (no render file)", [o for o in cams if not rf(o)[:2].isdigit()]))
        for title, items in groups:
            if not items: continue
            box = self.layout.box(); box.label(text=title)
            col = box.column(align=True)
            for o in sorted(items, key=lambda o: (rf(o), o.name)):
                label = rf(o) or o.name.replace("Cam FF ", "").replace("Cam ", "").replace("Camera ", "")
                for p in ("GF ", "FF ", "Site - ", "Exterior - "):
                    if label[3:].startswith(p): label = label[:3] + label[3 + len(p):]
                op = col.operator("house.set_camera", text=label,
                                  depress=(context.scene.camera == o), icon="CAMERA_DATA")
                op.cam = o.name
        if arch:
            box = self.layout.box(); box.prop(context.scene, "house_show_archived", text=f"Archived views ({len(arch)})", icon="TRIA_DOWN" if context.scene.house_show_archived else "TRIA_RIGHT", emboss=False)
            if context.scene.house_show_archived:
                col = box.column(align=True)
                for o in sorted(arch, key=lambda o: o.name):
                    op = col.operator("house.set_camera", text=o.name.replace("Cam FF ", "").replace("Cam ", "").replace("Camera ", ""), depress=(context.scene.camera == o), icon="CAMERA_DATA"); op.cam = o.name
        box = self.layout.box(); box.label(text="Show")
        for name, label in ((FF, "First floor"), (RF, "Roof")):
            lc = _lc(name)
            if lc: box.prop(lc, "exclude", text=label, invert_checkbox=True)
        self.layout.operator("render.render", text="Render this view", icon="RENDER_STILL")


import math, datetime
from mathutils import Vector
_LAT, _LON = 34.80, 32.45
_N = Vector((-0.29571, 0.95528, 0.0)); _E = Vector((0.95528, 0.29571, 0.0))
def _sun_dir(local_dt):
    def lastsun(y, m):
        x = datetime.date(y, m, 31)
        while x.weekday() != 6: x -= datetime.timedelta(days=1)
        return x
    d = local_dt.date(); off = 3 if lastsun(d.year, 3) <= d < lastsun(d.year, 10) else 2
    t = local_dt - datetime.timedelta(hours=off)
    n = t.timetuple().tm_yday; h = t.hour + t.minute / 60
    g = 2 * math.pi / 365 * (n - 1 + (h - 12) / 24)
    eot = 229.18 * (0.000075 + 0.001868*math.cos(g) - 0.032077*math.sin(g) - 0.014615*math.cos(2*g) - 0.040849*math.sin(2*g))
    dec = 0.006918 - 0.399912*math.cos(g) + 0.070257*math.sin(g) - 0.006758*math.cos(2*g) + 0.000907*math.sin(2*g) - 0.002697*math.cos(3*g) + 0.00148*math.sin(3*g)
    ha = math.radians((h*60 + eot + 4*_LON) / 4 - 180); la = math.radians(_LAT)
    cz = math.sin(la)*math.sin(dec) + math.cos(la)*math.cos(dec)*math.cos(ha); z = math.acos(max(-1, min(1, cz)))
    az = math.atan2(math.sin(ha), math.cos(ha)*math.sin(la) - math.tan(dec)*math.cos(la)) + math.pi
    el = math.pi / 2 - z
    v = (_N * math.cos(az) + _E * math.sin(az)) * math.cos(el); v.z = math.sin(el)
    return v, math.degrees(el), math.degrees(az) % 360

def _apply_sun(self, context):
    s = context.scene
    try: dt = datetime.datetime(2026, s.house_sun_month, s.house_sun_day, int(s.house_sun_hour), int(round((s.house_sun_hour % 1) * 60)) % 60)
    except ValueError: return
    v, el, az = _sun_dir(dt)
    s["house_sun_info"] = f"{dt:%d %b %H:%M}  elevation {el:.1f}°  azimuth {az:.0f}°"
    sun = bpy.data.objects.get("Sun")
    if sun:
        sun.rotation_euler = (-v).to_track_quat('-Z', 'Y').to_euler()
        sun.data.energy = 4.0 if el > 0 else 0.0
    w = s.world
    if w and w.use_nodes:
        for n in w.node_tree.nodes:
            if n.type == 'TEX_SKY':
                n.sun_elevation = math.radians(max(el, -5)); n.sun_rotation = math.atan2(v.y, v.x) - math.radians(90)

bpy.types.Scene.house_sun_month = bpy.props.IntProperty(name="Month", min=1, max=12, default=11, update=_apply_sun)
bpy.types.Scene.house_sun_day = bpy.props.IntProperty(name="Day", min=1, max=31, default=21, update=_apply_sun)
bpy.types.Scene.house_sun_hour = bpy.props.FloatProperty(name="Time", min=5.0, max=21.0, default=14.0, step=25, precision=2,
                                                         subtype='TIME_ABSOLUTE' if False else 'NONE', update=_apply_sun)

class HOUSE_PT_sun(bpy.types.Panel):
    bl_space_type = "VIEW_3D"; bl_region_type = "UI"; bl_category = "Views"; bl_label = "Sun (date & time)"
    def draw(self, context):
        s = context.scene; c = self.layout.column(align=True)
        r = c.row(align=True); r.prop(s, "house_sun_day"); r.prop(s, "house_sun_month")
        c.prop(s, "house_sun_hour", text="Hour (e.g. 14.5 = 14:30)", slider=True)
        c.label(text=s.get("house_sun_info", ""))


_SCHEMES = {
    "CURRENT": dict(wall_v=0.86, wall_s=0.60, floor=((0.56,0.54,0.50),(0.64,0.62,0.58)), grout=(0.80,0.79,0.76), skirt=(0.58,0.56,0.52), ceil=(0.70,0.69,0.67)),
    "LIGHT_WALLS": dict(wall_v=1.02, wall_s=0.42, floor=((0.56,0.54,0.50),(0.64,0.62,0.58)), grout=(0.80,0.79,0.76), skirt=(0.58,0.56,0.52), ceil=(0.80,0.79,0.77)),
    "DEEP_FLOOR": dict(wall_v=0.98, wall_s=0.42, floor=((0.17,0.15,0.125),(0.22,0.195,0.165)), grout=(0.27,0.25,0.22), skirt=(0.19,0.17,0.145), ceil=(0.78,0.77,0.75)),
}
def _apply_scheme(self, context):
    s = _SCHEMES[context.scene.house_scheme]; M = bpy.data.materials
    w = M.get("Render White")
    if w:
        for n in w.node_tree.nodes:
            if n.type == 'HUE_SAT': n.inputs["Value"].default_value = s["wall_v"]; n.inputs["Saturation"].default_value = s["wall_s"]
    f = M.get("Porcelain Floor 120x60")
    if f:
        for n in f.node_tree.nodes:
            if n.type == 'VALTORGB' and len(n.color_ramp.elements) == 2 and n.color_ramp.elements[0].position > 0.2:
                n.color_ramp.elements[0].color = (*s["floor"][0], 1); n.color_ramp.elements[1].color = (*s["floor"][1], 1)
            if n.type == 'MIX' and n.data_type == 'RGBA' and n.blend_type == 'MIX' and not n.inputs[7].is_linked:
                n.inputs[7].default_value = (*s["grout"], 1)
        f.diffuse_color = (*s["floor"][1], 1)
    k = M.get("Tile Skirting")
    if k: k.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*s["skirt"], 1)
    c = M.get("Ceiling Paint")
    if c: c.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*s["ceil"], 1)
bpy.types.Scene.house_scheme = bpy.props.EnumProperty(name="Colour scheme", items=[
    ("CURRENT", "As before", "Walls and floor the same lightness"),
    ("LIGHT_WALLS", "A: lighter walls", "Warm off-white walls a step lighter than the tile"),
    ("DEEP_FLOOR", "B: deeper floor", "Warm greige floor tile, off-white walls")], default="CURRENT", update=_apply_scheme)

def _apply_base(self, context):
    m = bpy.data.materials.get("Facade Base")
    if not m: return
    v = context.scene.house_facade_base
    m.node_tree.nodes["ModeStone"].outputs[0].default_value = 1.0 if v == "STONE" else 0.0
    m.node_tree.nodes["ModeGraffiato"].outputs[0].default_value = 1.0 if v == "GRAFFIATO" else 0.0
bpy.types.Scene.house_facade_base = bpy.props.EnumProperty(name="Ground-floor base", items=[
    ("WHITE", "White render", "Same as upper floor"),
    ("STONE", "Limestone", "Thin sawn limestone veneer, running bond"),
    ("GRAFFIATO", "Sand graffiato", "Warm sand-tone scratched render")], default="STONE", update=_apply_base)

class HOUSE_PT_scheme(bpy.types.Panel):
    bl_space_type = "VIEW_3D"; bl_region_type = "UI"; bl_category = "Views"; bl_label = "Colour scheme"
    def draw(self, context):
        self.layout.prop(context.scene, "house_scheme", expand=True)
        self.layout.label(text="Ground-floor base")
        self.layout.prop(context.scene, "house_facade_base", expand=True)
        self.layout.label(text="Pool")
        self.layout.prop(context.scene, "house_pool_cover", toggle=True, icon="MOD_LATTICE")

def _apply_cover(self, context):
    on = context.scene.house_pool_cover
    for n in ("Pool Cover",):
        o = bpy.data.objects.get(n)
        if o: o.hide_render = not on; o.hide_viewport = not on
bpy.types.Scene.house_pool_cover = bpy.props.BoolProperty(name="Pool cover closed", default=False, update=_apply_cover)

bpy.types.Scene.house_show_archived = bpy.props.BoolProperty(default=False)
classes = (HOUSE_OT_set_camera, HOUSE_PT_cameras, HOUSE_PT_sun, HOUSE_PT_scheme)
def register():
    for c in classes:
        try: bpy.utils.unregister_class(c)
        except Exception: pass
        bpy.utils.register_class(c)
register()

# Final renders use unclamped bounce light (accurate); the live preview keeps a clamp so it stays clean.
from bpy.app.handlers import persistent
@persistent
def _house_render_pre(scene, *a):
    if "_vp_clamp" not in scene:
        scene["_vp_clamp"] = scene.cycles.sample_clamp_indirect
        scene.cycles.sample_clamp_indirect = 0.0
@persistent
def _house_render_post(scene, *a):
    if "_vp_clamp" in scene:
        scene.cycles.sample_clamp_indirect = scene["_vp_clamp"]
        del scene["_vp_clamp"]
for _h, _f in ((bpy.app.handlers.render_init, _house_render_pre), (bpy.app.handlers.render_complete, _house_render_post), (bpy.app.handlers.render_cancel, _house_render_post)):
    for _x in [x for x in _h if getattr(x, "__name__", "") == _f.__name__]: _h.remove(_x)
    _h.append(_f)
