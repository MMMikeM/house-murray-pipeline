"""office_refresh.py: office dressing (curtains, training/play mat, mirror door, kit basket, plant, felt panels).

Every part is rebuilt from scratch on each run (objects prefixed "OF " listed in PARTS are replaced).
    bpy.data.texts["office_refresh.py"].as_module().build()
"""
import bpy, bmesh, math
from mathutils import Matrix, Vector

COL = "GF Furniture"
RET = "Retired (hidden)"


def _hl():
    return bpy.app.driver_namespace["HL"]


def _kill(prefix):
    for o in [o for o in bpy.data.objects if o.name.startswith(prefix)]:
        me = o.data if o.type == "MESH" else None
        bpy.data.objects.remove(o)
        if me and me.users == 0:
            bpy.data.meshes.remove(me)


def _lin(c):
    return tuple(x ** 2.2 for x in c)


def _mat(name, srgb, rough=0.8, sheen=0.0, bump=0.0, scale=60.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*_lin(srgb), 1)
    b.inputs["Roughness"].default_value = rough
    if sheen and "Sheen Weight" in b.inputs:
        b.inputs["Sheen Weight"].default_value = sheen
    if bump:
        n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = 8
        bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump; bp.inputs["Distance"].default_value = 0.002
        nt.links.new(n.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def _retire(name):
    o = bpy.data.objects.get(name)
    if not o:
        return
    for c in list(o.users_collection):
        c.objects.unlink(o)
    bpy.data.collections[RET].objects.link(o)
    o.hide_render = True


# ---- 1. curtains: copy the living-room set and fit it to the office glazing
def curtains():
    _kill("OF Curtain")
    a0, a1 = 10.85, 13.95          # living track inner span
    b0, b1 = 0.30, 3.80            # office span (wall faces 0.25 / 3.854)
    for src, dst in (("LV Curtain Linen Living", "OF Curtain Linen"),
                     ("LV Curtain Sheer Living", "OF Curtain Sheer"),
                     ("LV Curtain Track Living", "OF Curtain Track")):
        s = bpy.data.objects[src]
        o = s.copy(); o.data = s.data.copy(); o.name = dst; o.data.name = dst
        bpy.data.collections[COL].objects.link(o)
        M = o.matrix_world.copy(); Mi = M.inverted()
        for v in o.data.vertices:
            p = M @ v.co
            t = (p.x - a0) / (a1 - a0)
            p.x = b0 + t * (b1 - b0)
            v.co = Mi @ p
        o.data.update()


# ---- 2. foam tile training / play mat in front of the cable trainer (replaces the rug)
def mat():
    _kill("OF Play Mat")
    _retire("OF Rug")
    m = _mat("Foam Mat Cork", (0.66, 0.50, 0.35), rough=0.8, bump=0.6, scale=420)
    x0, x1, y0, y1, t, gap = 1.68, 3.68, 0.825, 3.025, 0.02, 0.003
    nx, ny = 4, 4
    tw, td = (x1 - x0) / nx, (y1 - y0) / ny
    bm = bmesh.new()
    for i in range(nx):
        for j in range(ny):
            r = bmesh.ops.create_cube(bm, size=1.0)
            vs = r["verts"]
            bmesh.ops.scale(bm, vec=(tw - gap, td - gap, t), verts=vs)
            bmesh.ops.translate(bm, vec=(x0 + (i + 0.5) * tw, y0 + (j + 0.5) * td, t / 2), verts=vs)
    me = bpy.data.meshes.new("OF Play Mat"); bm.to_mesh(me); bm.free()
    me.materials.append(m)
    o = bpy.data.objects.new("OF Play Mat", me); bpy.data.collections[COL].objects.link(o)
    bv = o.modifiers.new("Bevel", "BEVEL"); bv.width = 0.004; bv.segments = 3
    _hl()["uv_metres"](o)


# ---- 3. mirror on the cupboard door nearest the training floor
def mirror():
    _kill("OF Mirror")
    _hl()["box"]("OF Mirror Door 4", 2.225, 2.745, 3.704, 3.71, 0.20, 2.28, "Mirror", COL, 0.001, 1)


# ---- 4. kit basket (yoga mat + foam roller) in the south-east corner
def kit():
    _kill("OF Kit")
    HL = _hl()
    cx, cy = 3.64, 0.72
    jute = "Jute Rug" if "Jute Rug" in bpy.data.materials else "Oak"
    _cyl("OF Kit Basket", (cx, cy, 0.0), 0.17, 0.46, jute, open_top=True)
    _mat("Foam Roller Charcoal", (0.16, 0.16, 0.17), rough=0.85, bump=0.3, scale=90)
    _mat("Yoga Mat Sage", (0.57, 0.61, 0.47), rough=0.7)
    _cyl("OF Kit Yoga Mat", (cx - 0.05, cy + 0.05, 0.03), 0.065, 0.62, "Yoga Mat Sage", tilt=(6, -5))
    _cyl("OF Kit Foam Roller", (cx + 0.06, cy - 0.04, 0.03), 0.075, 0.45, "Foam Roller Charcoal", tilt=(-5, 4))


def _cyl(name, base, r, h, mat, open_top=False, tilt=(0, 0)):
    bm = bmesh.new()
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=r, radius2=r * (1.06 if open_top else 1.0), depth=h)
    bmesh.ops.translate(bm, vec=(0, 0, h / 2), verts=res["verts"])
    if open_top:
        top = [f for f in bm.faces if f.calc_center_median().z > h - 1e-4 and len(f.verts) > 4]
        bmesh.ops.delete(bm, geom=top, context="FACES")
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(bpy.data.materials[mat])
    o = bpy.data.objects.new(name, me); bpy.data.collections[COL].objects.link(o)
    o.location = base
    o.rotation_euler = (math.radians(tilt[0]), math.radians(tilt[1]), 0)
    if open_top:
        s = o.modifiers.new("Solidify", "SOLIDIFY"); s.thickness = 0.008
    _hl()["uv_metres"](o)
    return o


# ---- 5. potted olive in the south-west corner (instance of the BK asset)
def plant():
    _kill("OF Plant")
    T = bpy.app.driver_namespace["house"]
    T.place("OF Plant Olive", "BK Olive Potted", (0.92, 0.56, 0.0), 35, 0.75, COL)


# ---- 6. acoustic felt panels above the desk shelves
def felt():
    _kill("OF Felt Panel")
    HL = _hl()
    cols = [("Felt Sage", (0.57, 0.61, 0.47)), ("Felt Mushroom", (0.57, 0.52, 0.46)), ("Felt Eucalyptus", (0.325, 0.34, 0.265))]
    for (n, c), yc in zip(cols, (1.47, 2.15, 2.83)):
        _mat(n, c, rough=0.95, sheen=0.4, bump=0.25, scale=400)
        o = HL["box"](f"OF Felt Panel {n.split()[1]}", 0.251, 0.276, yc - 0.29, yc + 0.29, 2.22, 2.74, n, COL, 0.008, 3)
        HL["uv_metres"](o)


def build():
    curtains(); mat(); mirror(); kit(); plant(); felt()
    return {"ok": True}
