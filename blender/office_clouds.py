"""office_clouds.py: 8 DIY acoustic cloud boxes replacing the wood wool rafts.

Box (1200 x 600 x 100): 25 mm wood wool base with chamfered lower edges, 25 mm wood wool
sides mitred at the corners sitting on the base, 32 x 32 timber battens inside the base/side
joint (screwed up through the base and in through the sides), 75 mm rockwool fill, black
acoustic fleece over the top. Hung on 4 wires from eye screws in the long battens.

    M = bpy.data.texts["office_clouds.py"].as_module()
    M.build()   # retires the rafts, builds the clouds
    M.undo()    # deletes the clouds, puts the rafts back
"""
import bpy, bmesh
from mathutils import Vector

PARENT = "GF Furniture"
COL = "OF Acoustic Clouds"
RET = "Retired (hidden)"
CEIL = 3.0
GAP = 0.20                     # top of box to slab
L, D, H = 1.20, 0.60, 0.10     # box outer size
T = 0.025                      # wood wool thickness (base and sides)
B = 0.032                      # batten section
CH = 0.005                     # chamfer on base lower edges
XS = (0.45, 2.15)              # column starts (gap centred on the ceiling light at x 1.9)
Y0, RG = 0.40, 0.08            # first row start, row gap (north row must clear the top cupboard doors' swing, y ~3.08)
MATS = ["Wood Wool Natural", "Timber Batten", "Rockwool", "Acoustic Fleece Black", "Brushed Steel"]
WW, BAT, RW, FL, ST = range(5)


def _lin(c):
    return tuple(x ** 2.2 for x in c)


def _mats():
    for name, srgb, rough in (("Timber Batten", (0.78, 0.66, 0.48), 0.7),
                              ("Rockwool", (0.72, 0.68, 0.45), 0.95),
                              ("Acoustic Fleece Black", (0.04, 0.04, 0.04), 0.9)):
        if name not in bpy.data.materials:
            m = bpy.data.materials.new(name); m.use_nodes = True
            b = m.node_tree.nodes["Principled BSDF"]
            b.inputs["Base Color"].default_value = (*_lin(srgb), 1); b.inputs["Roughness"].default_value = rough
    if "Wood Wool Natural" not in bpy.data.materials:
        bpy.data.texts["office_acoustics.py"].as_module().wood_wool_mat()


def _box(bm, x0, x1, y0, y1, z0, z1, mi):
    r = bmesh.ops.create_cube(bm, size=1.0)
    vs = r["verts"]
    bmesh.ops.scale(bm, vec=(x1 - x0, y1 - y0, z1 - z0), verts=vs)
    bmesh.ops.translate(bm, vec=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), verts=vs)
    for f in {f for v in vs for f in v.link_faces}:
        f.material_index = mi
    return vs


def _prism(bm, outer, inner, z0, z1, mi):
    """Mitred side: quad in plan (outer edge a->b, inner edge c->d), extruded z0..z1."""
    pts = [outer[0], outer[1], inner[1], inner[0]]
    lo = [bm.verts.new((x, y, z0)) for x, y in pts]
    hi = [bm.verts.new((x, y, z1)) for x, y in pts]
    fs = [bm.faces.new(lo[::-1]), bm.faces.new(hi)]
    for i in range(4):
        j = (i + 1) % 4
        fs.append(bm.faces.new((lo[i], lo[j], hi[j], hi[i])))
    for f in fs:
        f.material_index = mi
    bmesh.ops.recalc_face_normals(bm, faces=fs)


def _cyl(bm, x, y, z0, z1, r, mi, seg=8):
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=z1 - z0)
    bmesh.ops.translate(bm, vec=(x, y, (z0 + z1) / 2), verts=res["verts"])
    for f in {f for v in res["verts"] for f in v.link_faces}:
        f.material_index = mi


def _cloud(name, x0, y0, coll, lx=L, ly=D):
    z0 = CEIL - GAP - H
    x1, y1, zt = x0 + lx, y0 + ly, z0 + H
    bm = bmesh.new()
    # base with chamfered lower edges
    vs = _box(bm, x0, x1, y0, y1, z0, z0 + T, WW)
    low = [e for e in bm.edges if all(v in vs and abs(v.co.z - z0) < 1e-6 for v in e.verts)]
    bmesh.ops.bevel(bm, geom=low, offset=CH, segments=1, affect="EDGES", profile=0.5)
    # mitred sides on top of the base
    zs0, zs1 = z0 + T, zt
    _prism(bm, ((x0, y0), (x1, y0)), ((x0 + T, y0 + T), (x1 - T, y0 + T)), zs0, zs1, WW)   # south
    _prism(bm, ((x1, y1), (x0, y1)), ((x1 - T, y1 - T), (x0 + T, y1 - T)), zs0, zs1, WW)   # north
    _prism(bm, ((x0, y1), (x0, y0)), ((x0 + T, y1 - T), (x0 + T, y0 + T)), zs0, zs1, WW)   # west
    _prism(bm, ((x1, y0), (x1, y1)), ((x1 - T, y0 + T), (x1 - T, y1 - T)), zs0, zs1, WW)   # east
    # battens in the base/side joint
    ix0, ix1, iy0, iy1 = x0 + T, x1 - T, y0 + T, y1 - T
    zb1 = zs0 + B
    _box(bm, ix0, ix1, iy0, iy0 + B, zs0, zb1, BAT)
    _box(bm, ix0, ix1, iy1 - B, iy1, zs0, zb1, BAT)
    _box(bm, ix0, ix0 + B, iy0 + B, iy1 - B, zs0, zb1, BAT)
    _box(bm, ix1 - B, ix1, iy0 + B, iy1 - B, zs0, zb1, BAT)
    # rockwool: core inside the battens, layer over the battens
    _box(bm, ix0 + B, ix1 - B, iy0 + B, iy1 - B, zs0, zb1, RW)
    _box(bm, ix0, ix1, iy0, iy1, zb1, zt - 0.0005, RW)
    # fleece over the top, lapped over the side tops
    _box(bm, x0, x1, y0, y1, zt - 0.0005, zt + 0.0005, FL)
    # eye screws into the long battens and hanger wires up to slab anchors
    if lx >= ly:
        pts = [(hx, hy) for hx in (x0 + 0.15, x1 - 0.15) for hy in (iy0 + B / 2, iy1 - B / 2)]
    else:
        pts = [(hx, hy) for hy in (y0 + 0.15, y1 - 0.15) for hx in (ix0 + B / 2, ix1 - B / 2)]
    for hx, hy in pts:
        if True:
            _cyl(bm, hx, hy, zb1, zb1 + 0.012, 0.006, ST)
            _cyl(bm, hx, hy, zb1 + 0.012, CEIL, 0.0015, ST)
            _cyl(bm, hx, hy, CEIL - 0.008, CEIL, 0.018, ST, 16)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in MATS:
        me.materials.append(bpy.data.materials[m])
    o = bpy.data.objects.new(name, me); coll.objects.link(o)
    o["cloud"] = True
    return o


SOLO_T, SOLO_ODS = 0.040, 0.200   # Ecophon Solo: 40 mm, 200 mm overall depth (slab to underside)


def _solo_mat():
    name = "Ecophon White Frost"
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*_lin((0.93, 0.93, 0.91)), 1); b.inputs["Roughness"].default_value = 0.95
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 600; n.inputs["Detail"].default_value = 4
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.08; bp.inputs["Distance"].default_value = 0.0005
    nt.links.new(n.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def _solo(name, x0, y0, coll, lx, ly):
    z0 = CEIL - SOLO_ODS
    zt = z0 + SOLO_T
    x1, y1 = x0 + lx, y0 + ly
    bm = bmesh.new()
    _box(bm, x0, x1, y0, y1, z0, zt, 0)
    ix, iy = min(0.30, lx / 4), min(0.30, ly / 4)
    for hx in (x0 + ix, x1 - ix):
        for hy in (y0 + iy, y1 - iy):
            _cyl(bm, hx, hy, zt, zt + 0.008, 0.010, 1, 12)
            _cyl(bm, hx, hy, zt, CEIL, 0.0012, 1)
            _cyl(bm, hx, hy, CEIL - 0.008, CEIL, 0.018, 1, 16)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(_solo_mat()); me.materials.append(bpy.data.materials["Brushed Steel"])
    o = bpy.data.objects.new(name, me); coll.objects.link(o)
    bv = o.modifiers.new("Bevel", "BEVEL"); bv.width = 0.0015; bv.segments = 2; bv.limit_method = "ANGLE"
    return o


def _clear(coll):
    for o in list(coll.objects):
        d, is_light = o.data, o.type == "LIGHT"
        bpy.data.objects.remove(o)
        if d and d.users == 0:
            (bpy.data.lights if is_light else bpy.data.meshes).remove(d)


def _ceiling_light(on):
    """The original single ceiling light sits above the clouds; hidden while a lighting scheme is in."""
    o = bpy.data.objects.get("Ceiling Office")
    if o:
        o.hide_render = not on; o.hide_viewport = not on


# ---- lighting: linear pendants in the gaps, uplight on the panel tops, shelf wall-washer
K3000 = (1.0, 0.84, 0.68)
K2700 = (1.0, 0.78, 0.58)


def _emit_mat(name, col, strength):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Emission Color"].default_value = (*col, 1); b.inputs["Emission Strength"].default_value = strength
    return m


def _area(name, coll, loc, size, power, col, rot=(0.0, 0.0, 0.0), spread=None):
    ld = bpy.data.lights.new(name, "AREA"); ld.shape = "RECTANGLE"
    ld.size, ld.size_y = size; ld.energy = power; ld.color = col
    if spread is not None:
        ld.spread = spread
    o = bpy.data.objects.new(name, ld); coll.objects.link(o)
    o.location = loc; o.rotation_euler = rot
    return o


def _profile(name, coll, x, y0, y1, z_under, w=0.035, h=0.05, hang=True):
    """Slim black aluminium linear profile with an opal diffuser on its underside."""
    bm = bmesh.new()
    _box(bm, x - w / 2, x + w / 2, y0, y1, z_under, z_under + h, 0)
    _box(bm, x - w / 2 + 0.003, x + w / 2 - 0.003, y0 + 0.003, y1 - 0.003, z_under - 0.0008, z_under, 1)
    if hang:
        for hy in (y0 + 0.25, y1 - 0.25):
            _cyl(bm, x, hy, z_under + h, CEIL, 0.0012, 2)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in (bpy.data.materials["Powder Coat Black"], _emit_mat("LED Diffuser 3000K", K3000, 6.0), bpy.data.materials["Brushed Steel"]):
        me.materials.append(m)
    o = bpy.data.objects.new(name, me); coll.objects.link(o)
    return o


def lights(layout, halo=False):
    coll = _coll()
    for o in [o for o in coll.objects if o.name.startswith("OF Cloud Light")]:
        d = o.data; bpy.data.objects.remove(o)
        if d.users == 0: (bpy.data.lights if isinstance(d, bpy.types.Light) else bpy.data.meshes).remove(d)
    items = LAYOUTS[layout]
    solo = all(i[4:] == ("solo",) for i in items)
    zu = CEIL - (SOLO_ODS if solo else GAP + H)           # panel underside
    zt = zu + (SOLO_T if solo else H)                      # panel top
    rects = [(i[0], i[0] + i[2], i[1], i[1] + i[3]) for i in items]
    # 1. linear pendants, underside flush with the panels, in every north-south gap between columns
    cols = sorted({(r[0], r[1]) for r in rects})
    n = 0
    for (a0, a1), (b0, b1) in ([] if halo else zip(cols, cols[1:])):
        if b0 - a1 < 0.06:
            continue
        x = (a1 + b0) / 2
        ys = [r for r in rects if r[0] == b0] + [r for r in rects if r[1] == a1]
        y0, y1 = min(r[2] for r in ys) + 0.05, max(r[3] for r in ys) - 0.05
        n += 1
        _profile(f"OF Cloud Light Linear {n}", coll, x, y0, y1, zu)
        _area(f"OF Cloud Light Linear {n} Emitter", coll, (x, (y0 + y1) / 2, zu - 0.002), (0.03, y1 - y0), 22 * (y1 - y0), K3000)
    # 2. uplight: LED tape round the top of each panel washing the slab
    PI, al, ins, wpm = 3.14159265, 0.61, 0.04, 8.0      # halo: tape set 40 mm in, aimed 35 deg up-and-out, ~8 W/m
    for k, (x0, x1, y0, y1) in enumerate(rects, 1):
        if not halo:
            _area(f"OF Cloud Light Uplight {k}", coll, ((x0 + x1) / 2, (y0 + y1) / 2, zt + 0.01),
                  (x1 - x0 - 0.06, y1 - y0 - 0.06), 9 * (x1 - x0) * (y1 - y0) ** 0.5, K2700, rot=(PI, 0, 0))
            continue
        cx, cy, lx, ly, z = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0 - 2 * ins, y1 - y0 - 2 * ins, zt + 0.006
        for tag, loc, size, rot, ln in (("N", (cx, y1 - ins, z), (lx, 0.02), (PI - al, 0, 0), lx),
                                        ("S", (cx, y0 + ins, z), (lx, 0.02), (PI + al, 0, 0), lx),
                                        ("E", (x1 - ins, cy, z), (0.02, ly), (0, PI + al, 0), ly),
                                        ("W", (x0 + ins, cy, z), (0.02, ly), (0, PI - al, 0), ly)):
            _area(f"OF Cloud Light Halo {k}{tag}", coll, loc, size, wpm * ln, K2700, rot=rot)
    # 3. wall-washer on the slab along the shelf wall (west), tilted towards the wall
    if not halo:
        _wallwash(coll, rects)
    _ceiling_light(False)
    return {"linears": n}


def _wallwash(coll, rects):
    wx = 0.25 + min(0.12, max(0.06, (min(r[0] for r in rects) - 0.25) / 2))
    _profile("OF Cloud Light Wallwash", coll, wx, 0.90, 2.90, CEIL - 0.045, w=0.05, h=0.045, hang=False)
    _area("OF Cloud Light Wallwash Emitter", coll, (wx, 1.90, CEIL - 0.047), (0.04, 1.96), 30, K3000, rot=(0, 0.45, 0), spread=1.2)


def dusk(on):
    """Evening look for lighting previews: sun off, sky dimmed. dusk(False) restores."""
    sc = bpy.context.scene; sun = bpy.data.objects.get("Sun")
    bg = sc.world.node_tree.nodes.get("Background")
    if on:
        sc["dusk_restore"] = [sun.data.energy if sun else 0, bg.inputs["Strength"].default_value]
        if sun: sun.data.energy = 0.0
        bg.inputs["Strength"].default_value = 0.025
    elif "dusk_restore" in sc:
        e, st = sc["dusk_restore"]
        if sun: sun.data.energy = e
        bg.inputs["Strength"].default_value = st
        del sc["dusk_restore"]


def _coll():
    c = bpy.data.collections.get(COL)
    if not c:
        c = bpy.data.collections.new(COL)
        bpy.data.collections[PARENT].children.link(c)
    return c


def _rafts():
    return [o for o in bpy.data.objects if o.name.startswith("OF Raft")]


J = 0.01                       # shadow joint where boxes butt together
LAYOUTS = {
    # 2 x 4 grid, 1200 east-west, 8 cm gaps, 50 cm gap over the light
    "grid":   [(x, Y0 + r * (D + RG), L, D) for r in range(4) for x in XS],
    # 4 strips running towards the glass, each 2 boxes end to end, 20 cm gaps, centred on the room
    "strips": [(0.55 + i * 0.80, y, D, L) for i in range(4) for y in (0.60, 0.60 + L + J)],
    # one 2.43 x 2.41 field of 8 boxes with shadow joints, centred east-west
    "field":  [(0.835 + i * (D + J), y, D, L) for i in range(4) for y in (0.60, 0.60 + L + J)],
    # Ecophon Solo options (5th item = builder)
    "solo_squares": [(x, y, 1.2, 1.2, "solo") for y in (0.50, 1.80) for x in (0.80, 2.10)],
    "solo_strips3": [(x, 0.60, 0.6, 2.4, "solo") for x in (0.80, 1.75, 2.70)],
    # 2400x600 / 2400x1200 / 2400x600, 30 cm gaps, centred on the room
    "solo_thin_fat_thin": [(0.55, 0.60, 0.6, 2.4, "solo"), (1.45, 0.60, 1.2, 2.4, "solo"), (2.95, 0.60, 0.6, 2.4, "solo")],
    # 2400x1200 / 2400x600 / 2400x1200, 15 cm gaps (only 15 cm left to the side walls)
    "solo_fat_thin_fat": [(0.40, 0.60, 1.2, 2.4, "solo"), (1.75, 0.60, 0.6, 2.4, "solo"), (2.50, 0.60, 1.2, 2.4, "solo")],
    # thin-fat-thin turned east-west, centred on the ceiling, 15 cm gaps (north panel clashes with the top cupboard doors)
    "solo_tft_ew": [(0.852, y, 2.4, w, "solo") for y, w in ((0.702, 0.6), (1.452, 1.2), (2.802, 0.6))],  # centred between glass wall (0.25) and cupboard fronts (3.854)
}
HALO = {"solo_tft_ew"}


def build(layout="grid", with_lights=True):
    _mats()
    for o in _rafts():                      # retire, remembering where they came from
        if RET not in [c.name for c in o.users_collection]:
            o["orig_cols"] = ",".join(c.name for c in o.users_collection)
            for c in list(o.users_collection):
                c.objects.unlink(o)
            bpy.data.collections[RET].objects.link(o)
        o.hide_render = True; o.hide_viewport = True
    coll = _coll()
    _clear(coll)
    for n, item in enumerate(LAYOUTS[layout], 1):
        x0, y0, lx, ly = item[:4]
        (_solo if item[4:] == ("solo",) else _cloud)(f"OF Cloud {n}", x0, y0, coll, lx, ly)
    coll["layout"] = layout
    if with_lights:
        lights(layout, halo=layout in HALO)
    return {"layout": layout, "clouds": n, "underside_z": CEIL - GAP - H}


def undo():
    coll = bpy.data.collections.get(COL)
    if coll:
        _clear(coll)
        bpy.data.collections.remove(coll)
    _ceiling_light(True)
    for o in _rafts():
        cols = o.get("orig_cols", PARENT).split(",")
        for c in list(o.users_collection):
            c.objects.unlink(o)
        for c in cols:
            bpy.data.collections[c].objects.link(o)
        o.hide_render = False; o.hide_viewport = False
    return {"restored_rafts": len(_rafts())}
