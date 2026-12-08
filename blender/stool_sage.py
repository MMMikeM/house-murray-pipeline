"""stool_sage.py: the sage suede sled-base counter stool (built from the product photos).

Builds every object in the "BK Stool Sage Sled" collection from scratch. Front faces -Y.
    bpy.data.texts["stool_sage.py"].as_module().build()          # listed size, 75 cm seat
    bpy.data.texts["stool_sage.py"].as_module().build(seat_h=0.65)  # counter height
"""
import bpy, math
from mathutils import Vector, Matrix

NAME = "BK Stool Sage Sled"


def _col():
    c = bpy.data.collections.get(NAME)
    if not c:
        c = bpy.data.collections.new(NAME)
        bpy.data.collections["BK Assets"].children.link(c)
    for o in list(c.objects):
        bpy.data.objects.remove(o)
    return c


def _fillet(pts, r, seg=6):
    pts = [Vector(p) for p in pts]
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, p, c = pts[i - 1], pts[i], pts[i + 1]
        d1, d2 = (a - p).normalized(), (c - p).normalized()
        t = min(r / math.tan(d1.angle(d2) / 2), (a - p).length * 0.45, (c - p).length * 0.45)
        p1, p2 = p + d1 * t, p + d2 * t
        for k in range(seg + 1):
            u = k / seg
            out.append((1 - u) ** 2 * p1 + 2 * (1 - u) * u * p + u * u * p2)
    out.append(pts[-1])
    return out


def _tube(col, name, pts, rad, mat, closed=False, M=None):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"; cu.bevel_depth = rad; cu.bevel_resolution = 3; cu.use_fill_caps = True
    sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
    for i, q in enumerate(pts):
        sp.points[i].co = (*q, 1)
    sp.use_cyclic_u = closed
    o = bpy.data.objects.new(name, cu); col.objects.link(o); cu.materials.append(mat)
    if M is not None:
        o.matrix_basis = M
    return o


def _rounded_rect(x0, x1, y0, y1, r, z=0.0, plane="XY", n=6):
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for k in range(n + 1):
            t = math.radians(a0 + k * 90 / n)
            u, v = cx + r * math.cos(t), cy + r * math.sin(t)
            pts.append(Vector((u, v, z)) if plane == "XY" else Vector((u, z, v)))
    return pts


def _box(col, name, x0, x1, y0, y1, z0, z1, mat, bev, M):
    HL = bpy.app.driver_namespace["HL"]
    o = HL["box"](name, x0, x1, y0, y1, z0, z1, mat, col.name, bev, 5)
    o.matrix_basis = M @ Matrix.Translation(o.location.copy())
    return o


def _cushion(col, name, w, d, t, mat, M, crown=0.012, under=0.003, bulge=0.006, edge=0.05,
             pipe_z=0.0, seam=None, seam_depth=0.004):
    """Upholstered cushion: a coarse box cage, smoothed by subdivision. Width along X, depth
    along Y, thickness along Z, centred on the origin. The loop at pipe_z (fraction of t from
    the centre) is pushed out and creased into a piping ridge; seam (fraction of d from -Y)
    pulls a stitched dip across the top face."""
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(w, d, t), verts=bm.verts)
    cuts = [((1, 0, 0), x) for x in (-w / 2 + edge, -w / 4, 0.0, w / 4, w / 2 - edge)]
    cuts += [((0, 1, 0), y) for y in (-d / 2 + edge, -d / 4, 0.0, d / 4, d / 2 - edge)]
    zp = pipe_z * t
    cuts += [((0, 0, 1), zp)]
    if seam is not None:
        ys = -d / 2 + seam * d
        cuts += [((0, 1, 0), ys - 0.006), ((0, 1, 0), ys), ((0, 1, 0), ys + 0.006)]
    for no, c in cuts:
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector(no) * c, plane_no=no)
    for v in bm.verts:
        x, y, z = v.co
        u, s = min(1, abs(2 * x / w)), min(1, abs(2 * y / d))
        fall = (1 - u ** 2) * (1 - s ** 2)
        if z > t / 2 - 1e-4:
            v.co.z += crown * fall
        elif z < -t / 2 + 1e-4:
            v.co.z -= under * fall
        side = max(u, s)
        if side > 0.999:
            k = 1 - min(1, abs(z - zp) / (t / 2))
            n = Vector((x if u >= s else 0, y if s > u else 0, 0)).normalized()
            v.co += n * (bulge * k + (0.006 if abs(z - zp) < 1e-4 else 0))
        if seam is not None and abs(y - ys) < 1e-4 and z > t / 2 - 1e-4 and u < 0.92:
            v.co.z -= seam_depth * (1 - u ** 4)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    cr = me.attributes.get("crease_edge") or me.attributes.new("crease_edge", "FLOAT", "EDGE")
    for e in me.edges:
        a, b = me.vertices[e.vertices[0]].co, me.vertices[e.vertices[1]].co
        if abs(a.z - zp) < 1e-4 and abs(b.z - zp) < 1e-4:
            cr.data[e.index].value = 1.0
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me); col.objects.link(o)
    bpy.app.driver_namespace["HL"]["uv_metres"](o)
    sub = o.modifiers.new("Soft", "SUBSURF"); sub.levels = 2; sub.render_levels = 3
    o.matrix_basis = M
    return o


def _pillow(col, name, w, d, t, mat, M, dome=0.3, pinch=0.03, face="up", full=6.0, crown=0.1, pipe=0.0045):
    """Upholstered pillow: house_lib.cushion's outline and seam, re-profiled so it stays full almost
    to the edge and then rolls into a piped seam. face="up": lies flat, w along X, d along Y.
    face="front": stands up, w along X, d (height) along Z, front face towards -Y."""
    HL = bpy.app.driver_namespace["HL"]
    cw, ch = (d, w) if face == "up" else (w, d)
    o = HL["cushion"](name, cw, ch, t, mat, col.name, pinch=pinch, dome=dome)
    me = o.data
    hw, hh = cw / 2, ch / 2
    for v in me.vertices:
        x, y, z = v.co
        r = min(1.0, max(abs(y) / hw, abs(z) / hh)) if True else 0
        r = min(1.0, ((abs(y) / hw) ** 4 + (abs(z) / hh) ** 4) ** 0.25)
        h = (t / 2) * max(0.0, 1 - r ** full) ** (1 / 3) * ((1 - crown) + crown * (1 - r * r))
        if abs(x) > 1e-6:
            v.co.x = h if x > 0 else -h
    # bake the subdivision so the piping can follow the real (smoothed) seam
    sc = bpy.data.scenes.get("Cleanroom Stool")
    if sc:
        dg = sc.view_layers[0].depsgraph
        dg.update()
        baked = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        old = o.data; o.data = baked; bpy.data.meshes.remove(old)
        o.modifiers.clear()
        me = o.data
    seam = {v.index for v in me.vertices if abs(v.co.x) < 1e-5}
    adj = {}
    for e in me.edges:
        a, b = e.vertices
        if a in seam and b in seam:
            adj.setdefault(a, []).append(b); adj.setdefault(b, []).append(a)
    if adj:
        start = next(iter(adj)); loop = [start]; prev = None; cur = start
        while True:
            nxt = [n for n in adj[cur] if n != prev]
            if not nxt or nxt[0] == start:
                break
            prev, cur = cur, nxt[0]; loop.append(cur)
        pts = [me.vertices[i].co.copy() for i in loop]
        R = Matrix.Rotation(math.radians(-90), 4, "Y") if face == "up" else Matrix.Rotation(math.radians(-90), 4, "Z")
        _tube(col, name + " Piping", pts, pipe, mat, closed=True, M=M @ R)
    R = Matrix.Rotation(math.radians(-90), 4, "Y") if face == "up" else Matrix.Rotation(math.radians(-90), 4, "Z")
    o.matrix_basis = M @ R
    return o

def build(seat_h=0.75, top_h=1.07, fab="PAL Suede Eucalyptus", met="Powder Coat Black",
          seat_t=0.10, bt=0.08, seat_dome=0.3, back_dome=0.35):
    col = _col()
    fab, met = bpy.data.materials[fab], bpy.data.materials[met]
    seat_tilt = math.radians(-5)
    sx, sy0, sy1 = 0.258, -0.238, 0.20
    FT = seat_h - seat_t - abs(sy0) * math.sin(-seat_tilt)      # frame top so the seat front lands on seat_h
    X, z0 = 0.205, 0.009
    yF, yB, yFt, yBt = -0.305, 0.320, -0.195, 0.170
    legy = lambda yb, yt, z: yb + (z - z0) / (FT - z0) * (yt - yb)

    # sled frame
    for s, n in ((-1, "L"), (1, "R")):
        x = s * X
        _tube(col, f"Sled {n}", _fillet([(x, yFt, FT), (x, yF, z0), (x, yB, z0), (x, yBt, FT)], 0.05), 0.007, met)
        zs = 0.26 * FT / 0.695
        a, b = Vector((x, legy(yF, yFt, zs), zs)), Vector((x, legy(yB, yBt, zs), zs))
        _tube(col, f"Side Rail {n}", [a, b], 0.0065, met)
        for p, d in ((a, Vector((0, yFt - yF, FT - z0))), (b, Vector((0, yBt - yB, FT - z0)))):
            d.normalize()
            _tube(col, f"Collar {n}", [p - d * 0.008, p + d * 0.008], 0.0085, met)
        for yy in (yF + 0.03, yB - 0.03):
            _box(col, "Glide", x - 0.009, x + 0.009, yy - 0.0175, yy + 0.0175, 0, 0.009, met, 0.002, Matrix())
    _tube(col, "Seat Frame", _rounded_rect(-X, X, yFt, yBt, 0.03, FT), 0.007, met, closed=True)

    # seat
    Ms = Matrix.Translation((0, 0, FT)) @ Matrix.Rotation(seat_tilt, 4, "X")
    _pillow(col, "Stool Seat", 2 * sx, sy1 - sy0, seat_t, fab, Ms @ Matrix.Translation((0, (sy0 + sy1) / 2, seat_t / 2)),
            dome=seat_dome, pinch=0.03, face="up")

    # back: one slab, reclined, piped edge and a subtle stitched seam
    tilt = math.radians(-14)
    base = Vector((0, sy1 - 0.012, FT - 0.005))
    H = (top_h - base.z) / math.cos(tilt)
    Mb = Matrix.Translation(base) @ Matrix.Rotation(tilt, 4, "X")
    bw = 0.255
    _pillow(col, "Stool Back", 2 * bw, H, bt, fab, Mb @ Matrix.Translation((0, bt / 2, H / 2)),
            dome=back_dome, pinch=0.025, face="front")
    return {"frame_top": FT, "back_len": H, "objects": len(col.objects)}
