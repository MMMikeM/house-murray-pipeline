"""dog_bed.py: rectangular bolster dog bed (Cazo-style), 100 W x 85 D, lower front bolster.

The bolster is one rounded profile swept round a rounded rectangle (with a piping cord in the same
profile); the front of the sweep is scaled down so the front bolster is lower. A loose cushion fills
the middle and a thin base sits under it all. Front (the low, step-in side) faces -Y.
    bpy.data.texts["dog_bed.py"].as_module().build()
"""
import bpy, math
from mathutils import Vector, Matrix

NAME = "DG Dog Bed"
CLEAN = "Cleanroom Stool"


def _col():
    c = bpy.data.collections.get(NAME)
    if not c:
        c = bpy.data.collections.new(NAME)
        bpy.data.collections["BK Assets"].children.link(c)
    for o in list(c.objects):
        bpy.data.objects.remove(o)
    for cu in [cu for cu in bpy.data.curves if cu.name.startswith("Dog Bed") and cu.users == 0]:
        bpy.data.curves.remove(cu)
    return c


def _profile(w, h, flip, pipe_r):
    """Bolster cross-section (X across the bolster, Y up), plus the piping cord as a second loop."""
    s = -1 if flip else 1
    cu = bpy.data.curves.new("Dog Bed Profile", "CURVE")
    cu.dimensions = "2D"
    half = w / 2
    pts = [(half, 0.0, "VECTOR"), (half + 0.009, h * 0.48, "AUTO"), (half - 0.002, h * 0.82, "AUTO"),
           (half * 0.6, h * 0.97, "AUTO"), (0.0, h, "AUTO"), (-half * 0.6, h * 0.95, "AUTO"),
           (-half + 0.002, h * 0.72, "AUTO"), (-half - 0.008, h * 0.35, "AUTO"), (-half, 0.0, "VECTOR")]
    sp = cu.splines.new("BEZIER"); sp.bezier_points.add(len(pts) - 1); sp.use_cyclic_u = True
    for bp, (x, y, t) in zip(sp.bezier_points, pts):
        bp.co = (s * x, y, 0); bp.handle_left_type = bp.handle_right_type = t
    if pipe_r:                                  # piping cord on the outer top shoulder
        px, py = s * (half - 0.002), h * 0.82
        c = cu.splines.new("BEZIER"); c.bezier_points.add(3); c.use_cyclic_u = True
        for bp, a in zip(c.bezier_points, (0, 90, 180, 270)):
            bp.co = (px + pipe_r * math.cos(math.radians(a)), py + pipe_r * math.sin(math.radians(a)), 0)
            bp.handle_left_type = bp.handle_right_type = "AUTO"
    o = bpy.data.objects.new("Dog Bed Profile", cu)
    return o


def _bake(o, col):
    win = bpy.context.window
    prev = win.scene
    win.scene = bpy.data.scenes.get(CLEAN) or prev       # the asset is only evaluated in the clean room
    try:
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    finally:
        win.scene = prev
    m = bpy.data.objects.new(o.name, me)
    col.objects.link(m)
    return m


def build(W=1.00, D=0.85, w=0.165, h=0.27, front=0.72, corner=0.035, fab="PAL Boucle Mushroom", flip=False):
    HL = bpy.app.driver_namespace["HL"]
    S = bpy.data.texts["stool_sage.py"].as_module()
    c = _col()
    mat = bpy.data.materials[fab]

    prof = _profile(w, h, flip, 0.0045)
    c.objects.link(prof)

    # path: bolster centre line, a rounded rectangle; radius scales the profile (front lower)
    hx, hy = W / 2 - w / 2, D / 2 - w / 2
    corners = [(hx, -hy), (hx, hy), (-hx, hy), (-hx, -hy)]
    pts = []
    for (cx, cy), a0 in zip(corners, (-90, 0, 90, 180)):
        ox, oy = cx - math.copysign(corner, cx), cy - math.copysign(corner, cy)
        for k in range(9):
            t = math.radians(a0 + k * 90 / 8)
            pts.append((ox + corner * math.cos(t), oy + corner * math.sin(t)))
    dense = []
    for i, p in enumerate(pts):
        q = pts[(i + 1) % len(pts)]
        n = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1]) / 0.04))
        dense += [(p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n) for k in range(n)]
    pts = dense
    cu = bpy.data.curves.new("Dog Bed Bolster Path", "CURVE")
    cu.dimensions = "3D"; cu.bevel_mode = "OBJECT"; cu.bevel_object = prof; cu.use_fill_caps = False
    cu.resolution_u = 6; prof.data.resolution_u = 8
    sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1); sp.use_cyclic_u = True
    for p, (x, y) in zip(sp.points, pts):
        p.co = (x, y, 0, 1)
        p.radius = 1.0
    path = bpy.data.objects.new("Dog Bed Bolster Path", cu)
    c.objects.link(path)
    bol = _bake(path, c); bol.name = "Dog Bed Bolster"
    bpy.data.objects.remove(path); bpy.data.objects.remove(prof)
    for v in bol.data.vertices:
        f = min(1.0, max(0.0, (v.co.y + hy - w / 2) / (corner * 2.2)))   # 0 along the front, 1 from the sides on
        f = f * f * (3 - 2 * f)
        v.co.z *= front + (1 - front) * f
        # the bolster ends meet in little raised peaks at the corners
        dc = min(math.hypot(abs(v.co.x) - hx, abs(v.co.y) - hy) for _ in (0,))
        if v.co.z > h * 0.4 and dc < 0.13:
            v.co.z *= 1 + 0.07 * (1 - dc / 0.13)
    import bmesh
    bm = bmesh.new(); bm.from_mesh(bol.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(bol.data); bm.free()
    for p in bol.data.polygons:
        p.use_smooth = True
    bol.data.materials.clear(); bol.data.materials.append(mat)
    HL["uv_metres"](bol)

    # base under everything and the loose middle cushion
    S._cushion(c, "Dog Bed Base", W - 0.05, D - 0.05, 0.035, mat, Matrix.Translation((0, 0, 0.0175)),
               crown=0.0, under=0.0, bulge=0.003, edge=0.05, pipe_z=0.0)
    S._cushion(c, "Dog Bed Cushion", W - 2 * w + 0.04, D - 2 * w + 0.04, 0.085, mat,
               Matrix.Translation((0, 0, 0.03 + 0.0425)), crown=0.015, under=0.0, bulge=0.008, edge=0.06, pipe_z=0.0)
    return {"objects": [o.name for o in c.objects]}
