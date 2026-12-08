"""stool_ochre.py: ochre chenille counter stool, four splayed tube legs (from the product photos).

48 W x 54 D x 100 H, seat 65 cm. Builds the "BK Stool Ochre" collection from scratch. Front faces -Y.
    bpy.data.texts["stool_ochre.py"].as_module().build()
"""
import bpy, math
from mathutils import Vector, Matrix

NAME = "BK Stool Ochre"
OCHRE = (0.72, 0.53, 0.09)      # sRGB, more saturated than the palette ochre: chenille reads rich
CLEAN = "Cleanroom Stool"


def _sage():
    return bpy.data.texts["stool_sage.py"].as_module()


def _col():
    c = bpy.data.collections.get(NAME)
    if not c:
        c = bpy.data.collections.new(NAME)
        bpy.data.collections["BK Assets"].children.link(c)
    for o in list(c.objects):
        bpy.data.objects.remove(o)
    sc = bpy.data.scenes.get(CLEAN)
    if sc and c.name not in sc.collection.children:
        sc.collection.children.link(c)
    return c


def material():
    """Chunky basket-weave chenille, procedural so the weave scale is exact (UVs in metres)."""
    P = bpy.data.texts["house_palette.py"].as_module()
    name = "PAL Chenille Ochre"
    m = bpy.data.materials.new(name + " (building)")
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord")
    cell = 0.008                                   # one basket cell, metres

    def wave(direction):
        w = N.new("ShaderNodeTexWave")
        w.wave_type = "BANDS"; w.bands_direction = direction; w.wave_profile = "SIN"
        w.inputs["Scale"].default_value = 0.31416 / (cell / 3)    # three yarns per cell
        w.inputs["Distortion"].default_value = 1.5
        w.inputs["Detail"].default_value = 1.0
        L.new(tc.outputs["UV"], w.inputs["Vector"])
        return w

    wx, wy = wave("X"), wave("Y")
    ck = N.new("ShaderNodeTexChecker"); ck.inputs["Scale"].default_value = 1.0 / cell
    ck.inputs["Color1"].default_value = (1, 1, 1, 1); ck.inputs["Color2"].default_value = (0, 0, 0, 1)
    L.new(tc.outputs["UV"], ck.inputs["Vector"])
    mix = N.new("ShaderNodeMix"); mix.data_type = "FLOAT"
    L.new(ck.outputs["Fac"], mix.inputs["Factor"])
    L.new(wx.outputs["Fac"], mix.inputs[2]); L.new(wy.outputs["Fac"], mix.inputs[3])
    fuzz = N.new("ShaderNodeTexNoise"); fuzz.inputs["Scale"].default_value = 900.0; fuzz.inputs["Detail"].default_value = 4.0
    L.new(tc.outputs["UV"], fuzz.inputs["Vector"])
    h = N.new("ShaderNodeMath"); h.operation = "MULTIPLY_ADD"; h.inputs[1].default_value = 0.6
    L.new(mix.outputs[0], h.inputs[0]); L.new(fuzz.outputs["Fac"], h.inputs[2])
    h.inputs[1].default_value = 0.3
    # chunky chenille nubs on top of the weave
    vo = N.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 1.0 / 0.0055
    vo.inputs["Randomness"].default_value = 0.55
    L.new(tc.outputs["UV"], vo.inputs["Vector"])
    nub = N.new("ShaderNodeMapRange"); nub.inputs["From Min"].default_value = 0.0; nub.inputs["From Max"].default_value = 0.55
    nub.inputs["To Min"].default_value = 1.0; nub.inputs["To Max"].default_value = 0.0
    nub.interpolation_type = "SMOOTHSTEP"
    L.new(vo.outputs["Distance"], nub.inputs["Value"])
    hh = N.new("ShaderNodeMath"); hh.operation = "MULTIPLY_ADD"; hh.inputs[1].default_value = 0.8
    L.new(nub.outputs["Result"], hh.inputs[0]); L.new(h.outputs[0], hh.inputs[2])
    h = hh
    # colour: palette ochre, darker in the gaps, plus a soft large-scale mottle
    lum = N.new("ShaderNodeMapRange"); lum.inputs["To Min"].default_value = 0.4; lum.inputs["To Max"].default_value = 1.05
    lum.inputs["From Max"].default_value = 1.5
    L.new(h.outputs[0], lum.inputs["Value"])
    mot = N.new("ShaderNodeTexNoise"); mot.inputs["Scale"].default_value = 18.0
    L.new(tc.outputs["UV"], mot.inputs["Vector"])
    mr = N.new("ShaderNodeMapRange"); mr.inputs["To Min"].default_value = 0.9; mr.inputs["To Max"].default_value = 1.08
    L.new(mot.outputs["Fac"], mr.inputs["Value"])
    m1 = N.new("ShaderNodeMath"); m1.operation = "MULTIPLY"
    L.new(lum.outputs["Result"], m1.inputs[0]); L.new(mr.outputs["Result"], m1.inputs[1])
    col = N.new("ShaderNodeMix"); col.data_type = "RGBA"; col.blend_type = "MULTIPLY"; col.inputs[0].default_value = 1.0
    col.inputs[6].default_value = (*P.lin(OCHRE), 1.0)
    L.new(m1.outputs[0], col.inputs[7])
    L.new(col.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.92
    b.inputs["Sheen Weight"].default_value = 0.3; b.inputs["Sheen Roughness"].default_value = 0.5
    b.inputs["Sheen Tint"].default_value = (*P.lin(OCHRE), 1.0)
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 1.0; bp.inputs["Distance"].default_value = 0.004
    L.new(h.outputs[0], bp.inputs["Height"]); L.new(bp.outputs["Normal"], b.inputs["Normal"])
    m = P._replace(name, m)
    m.use_fake_user = True
    return m


def _bake(o):
    sc = bpy.data.scenes.get(CLEAN)
    if not sc:
        return
    dg = sc.view_layers[0].depsgraph
    dg.update()
    baked = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    old = o.data; o.data = baked; bpy.data.meshes.remove(old)
    o.modifiers.clear()


def _pad(col, name, w, d, t, mat, M, face="up", corner=0.05, taper=(1.0, 1.0), full=4.0, crown=0.12,
         pipe=None, dome=0.3, pinch=0.02):
    """Upholstered pad from house_lib.cushion: rounded corners, tapered outline (taper = width factor at
    -d/2 and +d/2), full profile rolling to the seam, optional piping cord on the seam."""
    HL = bpy.app.driver_namespace["HL"]
    S = _sage()
    cw, ch = (d, w) if face == "up" else (w, d)
    o = HL["cushion"](name, cw, ch, t, mat, col.name, pinch=pinch, dome=dome)
    me = o.data
    hw, hh = cw / 2, ch / 2
    for v in me.vertices:
        x, y, z = v.co
        # local plane coords: a = along the outline's width axis, b = along its depth/height axis
        if face == "up":
            a, b, ha, hb = z, y, hh, hw
        else:
            a, b, ha, hb = y, z, hw, hh
        r = min(1.0, ((abs(a) / ha) ** 4 + (abs(b) / hb) ** 4) ** 0.25)
        hgt = (t / 2) * max(0.0, 1 - r ** full) ** (1 / 3) * ((1 - crown) + crown * (1 - r * r))
        if abs(x) > 1e-6:
            x = hgt if x > 0 else -hgt
        # round the corners: points inside a corner square are pulled onto/inside a circle
        ca, cb = ha - corner, hb - corner
        da, db = abs(a) - ca, abs(b) - cb
        if da > 0 and db > 0:
            ln = math.hypot(da, db)
            lim = corner * min(1.0, max(da, db) / corner)
            if ln > lim > 0:
                a = math.copysign(ca + da * lim / ln, a); b = math.copysign(cb + db * lim / ln, b)
        f = taper[0] + (taper[1] - taper[0]) * (b / hb + 1) / 2
        a *= f
        if face == "up":
            v.co = (x, b, a)
        else:
            v.co = (x, a, b)
    bpy.app.driver_namespace["HL"]["uv_metres"](o)
    for m in o.modifiers:
        if m.type == "SUBSURF":
            break
    else:
        s = o.modifiers.new("Soft", "SUBSURF"); s.levels = 2
    _bake(o)
    R = Matrix.Rotation(math.radians(-90), 4, "Y") if face == "up" else Matrix.Rotation(math.radians(-90), 4, "Z")
    if pipe:
        me = o.data
        seam = {v.index for v in me.vertices if abs(v.co.x) < 1e-5}
        adj = {}
        for e in me.edges:
            i, j = e.vertices
            if i in seam and j in seam:
                adj.setdefault(i, []).append(j); adj.setdefault(j, []).append(i)
        if adj:
            start = next(iter(adj)); loop = [start]; prev = None; cur = start
            while True:
                nxt = [n for n in adj[cur] if n != prev]
                if not nxt or nxt[0] == start:
                    break
                prev, cur = cur, nxt[0]; loop.append(cur)
            S._tube(col, name + " Piping", [me.vertices[i].co.copy() for i in loop], pipe, mat, closed=True, M=M @ R)
    o.matrix_basis = M @ R
    return o


def _soft(col, name, w, d, t, mat, M, corner=0.08, taper=(1.0, 1.0), **kw):
    """Box-cage cushion (stool_sage._cushion: subdivided, crowned, bulging sides, creased seam ridge),
    then the cage corners are rounded and the outline tapered (width factor at -d/2 and +d/2).
    Width X, depth Y, thickness Z, centred on the origin before M."""
    S = _sage()
    o = S._cushion(col, name, w, d, t, mat, Matrix(), **kw)
    hw, hd = w / 2, d / 2
    for v in o.data.vertices:
        x, y, z = v.co
        ca, cb = hw - corner, hd - corner
        da, db = abs(x) - ca, abs(y) - cb
        if da > 0 and db > 0:
            ln = math.hypot(da, db); lim = max(da, db)
            if ln > lim > 0:
                x = math.copysign(ca + da * lim / ln, x); y = math.copysign(cb + db * lim / ln, y)
        x *= taper[0] + (taper[1] - taper[0]) * (y / hd + 1) / 2
        v.co = (x, y, z)
    bpy.app.driver_namespace["HL"]["uv_metres"](o)
    o.matrix_basis = M
    return o


def build(seat_h=0.65, top_h=1.00):
    S = _sage()
    col = _col()
    fab = material()
    met = bpy.data.materials["Powder Coat Black"]
    rad = 0.008

    # seat: bun-shaped cushion with a flat underside, sitting on a steel seat frame
    st, tilt = 0.10, math.radians(-3)
    sy0, sy1 = -0.255, 0.185
    under = seat_h - st - abs(sy0) * math.sin(-tilt)
    Ms = Matrix.Translation((0, 0, under)) @ Matrix.Rotation(tilt, 4, "X")
    _soft(col, "Ochre Seat", 0.48, sy1 - sy0, st, fab, Ms @ Matrix.Translation((0, (sy0 + sy1) / 2, st / 2)),
          corner=0.09, taper=(1.0, 0.86), crown=0.016, under=0.0, bulge=0.008, edge=0.05, pipe_z=-0.25)
    S._box(col, "Ochre Seat Board", -0.2, 0.2, -0.22, 0.15, -0.012, 0.0, met, 0.002, Ms)
    zp = under - 0.008                                         # centre line of the seat-frame tube
    # legs
    fl_top, fl_bot = Vector((0.19, -0.18, zp)), Vector((0.232, -0.255, 0.0))
    bl_bot, bl_knee, bl_top = Vector((0.215, 0.285, 0.0)), Vector((0.163, 0.198, zp)), Vector((0.153, 0.248, top_h - 0.13))
    for s, n in ((-1, "L"), (1, "R")):
        k = Vector((s, 1, 1))
        S._tube(col, f"Front Leg {n}", [fl_top * k if False else Vector((s * fl_top.x, fl_top.y, fl_top.z)),
                                         Vector((s * fl_bot.x, fl_bot.y, fl_bot.z))], rad, met)
        S._tube(col, f"Back Leg {n}", S._fillet([Vector((s * bl_bot.x, bl_bot.y, bl_bot.z)),
                                                  Vector((s * bl_knee.x, bl_knee.y, bl_knee.z)),
                                                  Vector((s * bl_top.x, bl_top.y, bl_top.z))], 0.04), rad, met)
        for pz in (0.0,):
            for p in (Vector((s * fl_bot.x, fl_bot.y, 0.004)), Vector((s * bl_bot.x, bl_bot.y, 0.004))):
                S._tube(col, "Foot Cap", [p - Vector((0, 0, 0.004)), p + Vector((0, 0, 0.004))], rad + 0.0008, met)

    S._tube(col, "Seat Frame", [Vector((-fl_top.x, fl_top.y, zp)), Vector((fl_top.x, fl_top.y, zp)),
                                 Vector((bl_knee.x, bl_knee.y, zp)), Vector((-bl_knee.x, bl_knee.y, zp))], 0.008, met, closed=True)
    for sx_ in (-1, 1):                                        # angled brackets under the seat, as in the photos
        S._tube(col, "Seat Bracket", [Vector((sx_ * bl_knee.x, bl_knee.y, zp)), Vector((sx_ * 0.05, -0.02, zp - 0.035)),
                                      Vector((sx_ * fl_top.x, fl_top.y, zp))], 0.006, met)

    def on(a, b, z):
        t = (z - a.z) / (b.z - a.z)
        return a + (b - a) * t

    def fleg(s, z):
        return on(Vector((s * fl_bot.x, fl_bot.y, 0)), Vector((s * fl_top.x, fl_top.y, fl_top.z)), z)

    def bleg(s, z):
        return on(Vector((s * bl_bot.x, bl_bot.y, 0)), Vector((s * bl_knee.x, bl_knee.y, bl_knee.z)), z)

    zr = 0.25                                                   # U-shaped footrest
    S._tube(col, "Footrest", S._fillet([bleg(-1, zr), fleg(-1, zr), fleg(1, zr), bleg(1, zr)], 0.03), 0.0075, met)
    zu = 0.34
    for s, n in ((-1, "L"), (1, "R")):
        S._tube(col, f"Side Rail {n}", [fleg(s, zu), bleg(s, zu)], 0.0065, met)

    # back pad: tapered (wider at the top), rounded, piped, on the two back posts
    bt, btilt = 0.08, math.radians(-9)
    bh = 0.30
    Rb = Matrix.Rotation(btilt, 4, "X")
    centre = Vector((0, bl_top.y - rad - bt / 2 - 0.002, top_h - bh / 2 * math.cos(btilt)))
    _soft(col, "Ochre Back", 0.455, bh, bt, fab,
          Matrix.Translation(centre) @ Rb @ Matrix.Rotation(math.radians(90), 4, "X"),
          corner=0.085, taper=(0.9, 1.0), crown=0.012, under=0.006, bulge=0.006, edge=0.05, pipe_z=0.0)
    return {"underside": under, "objects": len(col.objects)}
