"""office_desks.py: two electric sit/stand desks (oak top 1100 x 700 x 25, white T-leg frame)."""
import bpy, bmesh, math
from mathutils import Matrix, Vector

COL = "GF Furniture"

def _lin(c):
    return tuple(x ** 2.2 for x in c)

def _mat(name, srgb, rough=0.5, metal=0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*_lin(srgb), 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m

def desk(name, y0, y1, x0=0.31, depth=0.70, top=0.75, t=0.025):
    """Desk occupying y0..y1 (width) and x0..x0+depth, worktop surface at height top."""
    old = bpy.data.objects.get(name)
    if old:
        me = old.data; bpy.data.objects.remove(old)
        if me.users == 0: bpy.data.meshes.remove(me)
    mats = [bpy.data.materials["Oak"], _mat("Powder Coat White", (0.93, 0.93, 0.92), 0.45),
            _mat("Desk Rubber Black", (0.05, 0.05, 0.05), 0.7), _mat("Desk Panel Black", (0.03, 0.03, 0.03), 0.35)]
    OAK, WHITE, RUB, PANEL = range(4)
    bm = bmesh.new()
    def box(a0, a1, b0, b1, c0, c1, mi):
        r = bmesh.ops.create_cube(bm, size=1.0); vs = r["verts"]
        bmesh.ops.scale(bm, vec=(a1 - a0, b1 - b0, c1 - c0), verts=vs)
        bmesh.ops.translate(bm, vec=((a0 + a1) / 2, (b0 + b1) / 2, (c0 + c1) / 2), verts=vs)
        for f in {f for v in vs for f in v.link_faces}: f.material_index = mi
    def cyl(cx, cy, z0, h, r_, mi):
        res = bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=r_, radius2=r_, depth=h)
        bmesh.ops.translate(bm, vec=(cx, cy, z0 + h / 2), verts=res["verts"])
        for f in {f for v in res["verts"] for f in v.link_faces}: f.material_index = mi
    x1 = x0 + depth; xc = (x0 + x1) / 2
    box(x0, x1, y0, y1, top - t, top, OAK)                                   # worktop
    zb = top - t                                                             # underside
    cols = (y0 + 0.11, y1 - 0.11)
    for yc in cols:
        box(xc - 0.31, xc + 0.31, yc - 0.035, yc + 0.035, 0.012, 0.047, WHITE)    # foot
        for s in (-1, 1):
            box(xc + s * 0.31 - (0.015 if s > 0 else 0), xc + s * 0.31 + (0 if s > 0 else 0.015), yc - 0.036, yc + 0.036, 0.012, 0.048, RUB)
            cyl(xc + s * 0.26, yc, 0.0, 0.012, 0.016, RUB)                  # levellers
        box(xc - 0.035, xc + 0.035, yc - 0.042, yc + 0.042, 0.047, 0.42, WHITE)    # lower stage
        box(xc - 0.029, xc + 0.029, yc - 0.035, yc + 0.035, 0.42, zb - 0.03, WHITE)  # upper stage
        box(xc - 0.28, xc + 0.28, yc - 0.03, yc + 0.03, zb - 0.03, zb, WHITE)  # top bracket
    box(xc - 0.025, xc + 0.025, cols[0], cols[1], zb - 0.035, zb, WHITE)       # crossbar
    box(x1 - 0.055, x1 - 0.005, y1 - 0.34, y1 - 0.14, zb - 0.025, zb, PANEL)   # handset under the front edge
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(m)
    o = bpy.data.objects.new(name, me); bpy.data.collections[COL].objects.link(o)
    bv = o.modifiers.new("Bevel", "BEVEL"); bv.width = 0.002; bv.segments = 2; bv.limit_method = "ANGLE"
    bpy.app.driver_namespace["HL"]["uv_metres"](o)
    return o

def build():
    desk("OF Standing Desk South", 0.75, 1.85)
    desk("OF Standing Desk North", 1.95, 3.05)
    return {"ok": True}
