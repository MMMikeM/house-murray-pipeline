"""office_personal.py: personal shelf + desk dressing for the office.

- brick-mosaic wave picture (framed) and a brick orchid, both modelled here
- BlendKit items placed as collection instances (see PLACE)
- generic shelf books thinned out (moved to a retired copy) and the old keyboards / one mouse removed
    bpy.data.texts["office_personal.py"].as_module().build()
"""
import bpy, bmesh, math
import numpy as np
from mathutils import Matrix, Vector, Euler

COL = "GF Furniture"
RET = "Retired (hidden)"
UP, LOW, DESK = 2.135, 1.685, 0.75          # shelf tops and desk top
SHELF_X = (0.25, 0.51)


def _hl():
    return bpy.app.driver_namespace["HL"]


def _lin(c):
    return tuple(x ** 2.2 for x in c)


def _mat(name, srgb, rough=0.5, metal=0.0, coat=0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*_lin(srgb), 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if coat and "Coat Weight" in b.inputs:
        b.inputs["Coat Weight"].default_value = coat
    return m


def _kill(prefix):
    for o in [o for o in bpy.data.objects if o.name.startswith(prefix)]:
        me = o.data if o.type in ("MESH", "CURVE") else None
        bpy.data.objects.remove(o)
        if me is not None and me.users == 0:
            (bpy.data.meshes if isinstance(me, bpy.types.Mesh) else bpy.data.curves).remove(me)


def _link(o):
    bpy.data.collections[COL].objects.link(o)
    return o


# ------------------------------------------------------------------ brick mosaic wave
PAL = {
    "sky": (0.93, 0.71, 0.60), "cloud": (0.97, 0.88, 0.82), "grey": (0.62, 0.62, 0.64),
    "navy": (0.10, 0.16, 0.33), "blue": (0.55, 0.72, 0.88), "white": (0.96, 0.96, 0.94),
    "tan": (0.83, 0.71, 0.50), "dgrey": (0.40, 0.41, 0.44),
}


def cell(u, v, i, j):
    c = "sky"
    if ((u-0.80)/0.17)**2 + ((v-0.80)/0.11)**2 < 1: c = "cloud"
    if 0.30 < v < 0.36: c = "grey" if (i + j) % 2 else "dgrey"
    if v <= 0.30:
        c = "navy"
        if math.sin(u*26 - v*14) > 0.6: c = "blue"
    # big wave body: rises from the left, crest peaking ~0.86 at u 0.42
    crest = 0.30 + 0.56*math.sin(math.pi/2 * min(u/0.42, 1.0)) if u < 0.42 else None
    if crest is not None and v < crest:
        c = "navy"
        d = crest - v
        if d < 0.05: c = "white"
        elif math.sin((crest - v)*55 + u*6) > 0.7: c = "blue"
    # curling hook: annulus around (0.50, 0.70)
    dx, dy = (u-0.50)/1.15, v-0.70
    r = math.hypot(dx, dy); a = math.degrees(math.atan2(dy, dx))
    if 0.10 < r < 0.17 and -75 < a < 100:
        c = "white" if r > 0.14 else ("navy" if r > 0.12 else "blue")
    # foam claws beyond the hook rim
    if 0.17 < r < 0.21 and -60 < a < 60 and (i*5 + j*3) % 4 == 0: c = "white"
    # wall of water under the hook joining the sea
    if 0.30 <= v < 0.56 and 0.40 < u < 0.56 and v < 0.56 - (u-0.40)*0.9: c = "navy" if (i+j) % 4 else "blue"
    # Fuji in the trough
    if 0.30 <= v < 0.43 and abs(u-0.67) < (0.43-v)*0.85:
        c = "white" if v > 0.365 else "dgrey"
    # small wave on the right
    if 0.78 < u and v < 0.30 + 0.20*math.sin(math.pi*min((u-0.78)/0.22, 1.0)):
        c = "navy"; 
        if v > 0.30 + 0.20*math.sin(math.pi*min((u-0.78)/0.22, 1.0)) - 0.04: c = "white"
    # boats
    for bu, bv in ((0.22, 0.17), (0.68, 0.14)):
        if abs((v-bv) - (u-bu)*0.22) < 0.022 and abs(u-bu) < 0.13: c = "tan"
    return c
def _wave_grid(W=48, H=32):
    g = np.empty((H, W), dtype=object)
    for j in range(H):
        for i in range(W):
            g[j, i] = cell((i+0.5)/W, (j+0.5)/H, i, j)
    return g


def _wave_images(W=48, H=32, px=24):
    g = _wave_grid(W, H)
    col = np.zeros((H * px, W * px, 4), np.float32); hgt = np.zeros((H * px, W * px, 4), np.float32)
    yy, xx = np.mgrid[0:px, 0:px] + 0.5
    d = np.hypot(xx - px / 2, yy - px / 2) / (px / 2)
    stud = d < 0.72
    rim = np.clip(1 - np.abs(d - 0.72) * 9, 0, 1)
    light = np.clip(((px / 2 - xx) + (yy - px / 2)) / px, -0.5, 0.5)       # top-left highlight (image y is up)
    for j in range(H):
        for i in range(W):
            base = np.array(PAL[g[j, i]])   # image is sRGB, so no linearising
            cell = np.tile(base * 0.86, (px, px, 1))
            cell[stud] = base
            cell += (rim * light * 0.25)[..., None]
            col[j * px:(j + 1) * px, i * px:(i + 1) * px, :3] = np.clip(cell, 0, 1)
            h = np.where(stud, 1.0, 0.0) - rim * 0.15
            hgt[j * px:(j + 1) * px, i * px:(i + 1) * px, :3] = h[..., None]
    col[..., 3] = 1; hgt[..., 3] = 1
    out = []
    for name, arr in (("OF Wave Mosaic Colour", col), ("OF Wave Mosaic Height", hgt)):
        im = bpy.data.images.get(name)
        if im:
            bpy.data.images.remove(im)
        im = bpy.data.images.new(name, W * px, H * px, alpha=False, float_buffer=False)
        im.pixels.foreach_set(arr.ravel())
        im.pack()
        if name.endswith("Height"):
            im.colorspace_settings.name = "Non-Color"
        out.append(im)
    return out


def _mosaic_mat():
    name = "OF Wave Mosaic"
    m = bpy.data.materials.get(name)
    if m:
        bpy.data.materials.remove(m)
    ci, hi = _wave_images()
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    t1 = nt.nodes.new("ShaderNodeTexImage"); t1.image = ci; t1.interpolation = "Linear"
    t2 = nt.nodes.new("ShaderNodeTexImage"); t2.image = hi
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.6; bp.inputs["Distance"].default_value = 0.0015
    nt.links.new(t1.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(t2.outputs["Color"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = 0.32
    return m


def build_wave(M):
    """Framed brick mosaic, 51 x 38 cm, built facing local -Y with its base at z = 0, then placed by M."""
    _kill("OF Wave")
    W, H, D = 0.51, 0.38, 0.03
    tan = _mat("Brick Tan", (0.84, 0.74, 0.54), rough=0.35)
    white = _mat("Brick White", (0.95, 0.95, 0.93), rough=0.35)
    bm = bmesh.new()

    def box(x0, x1, y0, y1, z0, z1, mi):
        r = bmesh.ops.create_cube(bm, size=1.0); vs = r["verts"]
        bmesh.ops.scale(bm, vec=(x1 - x0, y1 - y0, z1 - z0), verts=vs)
        bmesh.ops.translate(bm, vec=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), verts=vs)
        for f in {f for v in vs for f in v.link_faces}:
            f.material_index = mi
    fw = 0.022
    box(-W / 2, W / 2, -0.004, D - 0.004, 0, fw, 0)
    box(-W / 2, W / 2, -0.004, D - 0.004, H - fw, H, 0)
    box(-W / 2, -W / 2 + fw, -0.004, D - 0.004, fw, H - fw, 0)
    box(W / 2 - fw, W / 2, -0.004, D - 0.004, fw, H - fw, 0)
    box(-W / 2 + fw, W / 2 - fw, 0.004, D - 0.004, fw, H - fw, 1)            # white tile border / backing
    me = bpy.data.meshes.new("OF Wave Frame"); bm.to_mesh(me); bm.free()
    me.materials.append(tan); me.materials.append(white)
    fr = _link(bpy.data.objects.new("OF Wave Frame", me)); fr.matrix_world = M
    # mosaic panel (40 x 26.7 cm) just proud of the white border
    mw, mh = 0.40, 0.40 * 32 / 48
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    sgn = lambda a: 1.0 if a > 0 else -1.0
    uvs = {}
    for v in bm.verts:
        su, sv = sgn(v.co.x), sgn(v.co.y)
        uvs[v.index] = ((su + 1) / 2, (sv + 1) / 2)
        v.co = Vector((su * mw / 2, 0.0, sv * mh / 2 + H / 2 + 0.006))
    uv = bm.loops.layers.uv.new()
    for f in bm.faces:
        for l in f.loops:
            l[uv].uv = uvs[l.vert.index]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        if f.normal.y > 0:
            f.normal_flip()
    me = bpy.data.meshes.new("OF Wave Mosaic"); bm.to_mesh(me); bm.free()
    me.materials.append(_mosaic_mat())
    mo = _link(bpy.data.objects.new("OF Wave Mosaic", me)); mo.matrix_world = M @ Matrix.Translation((0, 0.0025, 0))
    return fr, mo


# ------------------------------------------------------------------ brick orchid
def build_orchid(M):
    """About 38 cm tall: stand, rounded pot, three leaves, an arching stem with seven blooms.
    Built facing local -Y (blooms open towards -Y), base at z = 0, then placed by M."""
    _kill("OF Orchid")
    gold = _mat("Orchid Pot Gold", (0.82, 0.62, 0.34), rough=0.3, coat=0.4)
    band = _mat("Orchid Pot Band", (0.45, 0.30, 0.16), rough=0.4)
    stand = _mat("Orchid Stand Wood", (0.34, 0.18, 0.11), rough=0.45)
    leaf = _mat("Orchid Leaf", (0.13, 0.29, 0.16), rough=0.4)
    petal = _mat("Orchid Petal", (0.96, 0.89, 0.78), rough=0.4)
    lip = _mat("Orchid Lip", (0.86, 0.46, 0.56), rough=0.4)
    eye = _mat("Orchid Centre", (0.93, 0.70, 0.25), rough=0.4)
    stem_m = _mat("Orchid Stem", (0.16, 0.30, 0.17), rough=0.5)
    bm = bmesh.new()
    mats = [gold, band, stand, leaf, petal, lip, eye, stem_m]

    def tag(vs, mi):
        for f in {f for v in vs for f in v.link_faces}:
            f.material_index = mi
            f.smooth = True

    def sphere(c, s, mi, rot=Matrix(), seg=16):
        r = bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=1.0)
        bmesh.ops.transform(bm, matrix=Matrix.Translation(c) @ rot @ Matrix.Diagonal((*s, 1)), verts=r["verts"])
        tag(r["verts"], mi)

    def cyl(c, rad, h, mi, seg=24):
        r = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=rad, radius2=rad, depth=h)
        bmesh.ops.translate(bm, vec=(c[0], c[1], c[2] + h / 2), verts=r["verts"])
        tag(r["verts"], mi)

    cyl((0, 0, 0), 0.068, 0.012, 2); cyl((0, 0, 0.012), 0.058, 0.010, 2)          # stepped stand
    sphere(Vector((0, 0, 0.068)), (0.072, 0.072, 0.050), 0)                        # pot
    for z in (0.060, 0.074):
        r = bmesh.ops.create_cone(bm, cap_ends=False, segments=32, radius1=0.0735, radius2=0.0735, depth=0.004)
        bmesh.ops.translate(bm, vec=(0, 0, z), verts=r["verts"]); tag(r["verts"], 1)
    for a in (-55, 70, 190):                                                      # leaves
        R = Matrix.Rotation(math.radians(a), 4, "Z") @ Matrix.Rotation(math.radians(-62), 4, "Y")
        sphere(Vector((0, 0, 0.11)) + (R @ Vector((0, 0, 0.085))), (0.032, 0.008, 0.088), 3, R)
    # stem: arc up and over towards +X
    pts = [Vector((0.0, 0.0, 0.10)), Vector((0.005, 0.0, 0.22)), Vector((0.03, 0.0, 0.31)), Vector((0.08, 0.0, 0.36)),
           Vector((0.14, 0.0, 0.37)), Vector((0.19, 0.0, 0.345)), Vector((0.22, 0.0, 0.32))]
    for a, b in zip(pts, pts[1:]):
        d = b - a; L = d.length
        r = bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.0035, radius2=0.0035, depth=L)
        q = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
        bmesh.ops.transform(bm, matrix=Matrix.Translation((a + b) / 2) @ q, verts=r["verts"]); tag(r["verts"], 7)
    sphere(pts[-1] + Vector((0.008, 0, -0.004)), (0.008, 0.006, 0.006), 7)          # bud
    # blooms along the upper stem, opening towards -Y
    face = Matrix.Rotation(math.radians(90), 4, "X")                               # petal plane XZ, normal -Y
    for t, (p, s) in enumerate(((pts[2], 0.9), (pts[3] + Vector((0, 0, 0.012)), 1.0), ((pts[3] + pts[4]) / 2 + Vector((0, 0, 0.02)), 1.0),
                                (pts[4] + Vector((0, 0, 0.012)), 1.0), ((pts[4] + pts[5]) / 2 + Vector((0, 0, 0.004)), 0.95),
                                (pts[5] + Vector((0, 0, -0.012)), 0.85), (pts[1] + Vector((0.012, 0, 0.03)), 0.8))):
        c = p + Vector((0, -0.014, -0.02))
        for k in range(5):
            ang = math.radians(90 + k * 72 + t * 9)
            R = face @ Matrix.Rotation(ang, 4, "Z")
            off = R @ Vector((0.021 * s, 0, 0))
            sphere(c + off, (0.022 * s, 0.012 * s, 0.003), 4, R)
        sphere(c + Vector((0, -0.006, -0.008 * s)), (0.010 * s, 0.006, 0.009 * s), 5)
        sphere(c + Vector((0, -0.008, 0.002)), (0.004, 0.004, 0.004), 6)
    me = bpy.data.meshes.new("OF Orchid"); bm.to_mesh(me); bm.free()
    for m in mats:
        me.materials.append(m)
    o = _link(bpy.data.objects.new("OF Orchid", me)); o.matrix_world = M
    return o


# ------------------------------------------------------------------ placing instances
def _local_bbox(coll):
    c = bpy.data.collections[coll]; off = c.instance_offset; pts = []
    for o in c.all_objects:
        if o.type == "MESH":
            pts += [o.matrix_world @ Vector(v) - off for v in o.bound_box]
    return [Vector((x, y, z)) for x in (min(p.x for p in pts), max(p.x for p in pts))
            for y in (min(p.y for p in pts), max(p.y for p in pts))
            for z in (min(p.z for p in pts), max(p.z for p in pts))]


def _fit(corners, R, cx=None, cy=None, base=0.0, x_min=None):
    """Translation so that R @ corners has its xy centre at (cx, cy) (or min x at x_min) and min z at base."""
    q = [R @ p for p in corners]
    xs, ys, zs = [p.x for p in q], [p.y for p in q], [p.z for p in q]
    tx = (x_min - min(xs)) if x_min is not None else (cx - (min(xs) + max(xs)) / 2)
    return Vector((tx, cy - (min(ys) + max(ys)) / 2, base - min(zs)))


def place(name, coll, cy, base, scale=1.0, cx=None, x_min=None, stand_up=False, lean=0.0, spin=90.0):
    old = bpy.data.objects.get(name)
    if old:
        bpy.data.objects.remove(old)
    R = Matrix.Rotation(math.radians(lean), 4, "Y") @ Matrix.Rotation(math.radians(spin), 4, "Z")
    if stand_up:
        R = R @ Matrix.Rotation(math.radians(90), 4, "X")
    R = R @ Matrix.Diagonal((scale, scale, scale, 1))
    t = _fit(_local_bbox(coll), R, cx, cy, base, x_min)
    o = bpy.data.objects.new(name, None)
    o.instance_type = "COLLECTION"; o.instance_collection = bpy.data.collections[coll]
    _link(o)
    o.matrix_world = Matrix.Translation(t) @ R
    return o


# ------------------------------------------------------------------ clearing the generic stuff
def _strip(obj_name, keep_test, retired_name):
    """Move the loose parts of obj_name that fail keep_test(world bbox) into a retired copy."""
    o = bpy.data.objects[obj_name]
    if bpy.data.objects.get(retired_name):
        return
    ret = o.copy(); ret.data = o.data.copy(); ret.name = retired_name
    bpy.data.collections[RET].objects.link(ret); ret.hide_render = True
    M = o.matrix_world
    bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
    seen, kill = set(), []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack, isl = [v], []
        while stack:
            u = stack.pop()
            if u.index in seen:
                continue
            seen.add(u.index); isl.append(u)
            stack += [e.other_vert(u) for e in u.link_edges if e.other_vert(u).index not in seen]
        ps = [M @ u.co for u in isl]
        bb = (min(p.x for p in ps), max(p.x for p in ps), min(p.y for p in ps), max(p.y for p in ps), min(p.z for p in ps), max(p.z for p in ps))
        if not keep_test(bb):
            kill += isl
    bmesh.ops.delete(bm, geom=kill, context="VERTS")
    bm.to_mesh(o.data); bm.free(); o.data.update()


def clear_generic():
    def keep_books(bb):
        y = (bb[2] + bb[3]) / 2; upper = bb[4] > 1.7
        if upper:
            return 2.35 < y < 2.70            # keep one group of books on the top shelf
        return 2.85 < y < 3.10 or 1.6 < y < 1.8   # keep the north book group and the small vase below
    _strip("OF Shelf Styling", keep_books, "OF Shelf Styling (generic)")

    def keep_tech(bb):
        y = (bb[2] + bb[3]) / 2
        is_kb_or_mouse = bb[0] > 0.55 and bb[5] < 0.78
        return not is_kb_or_mouse or y > 3.3   # keep only the north seat's mouse for now
    _strip("OF Tech", keep_tech, "OF Tech (old peripherals)")


# ------------------------------------------------------------------ layout
def build():
    clear_generic()
    xm = SHELF_X[0] + 0.012
    # top shelf, south to north
    lean = Matrix.Rotation(math.radians(-8), 4, "Y")
    M = Matrix.Translation((0.35, 1.30, UP)) @ lean @ Matrix.Rotation(math.radians(90), 4, "Z")
    build_wave(M)
    build_orchid(Matrix.Translation((0.38, 1.98, UP)) @ Matrix.Rotation(math.radians(90), 4, "Z"))
    place("OF Painting De Stijl", "BK Painting De Stijl", 2.98, UP, scale=0.34, x_min=xm, stand_up=True, lean=-7)
    place("OF Monstera Shelf", "BK Monstera Green Pot", 3.30, UP, scale=0.42, cx=0.43, spin=60)
    # lower shelf
    place("OF Books HP", "BK Books HP", 1.20, LOW, scale=1.0, cx=0.37)
    place("OF Snorlax", "BK Snorlax Holder", 1.47, LOW, scale=1.0, cx=0.40, spin=90)
    place("OF Picture Anime", "BK Picture Anime", 2.10, LOW, scale=0.66, x_min=xm, stand_up=True, lean=-7)
    place("OF Bulbasaur", "BK Bulbasaur Pot", 2.45, LOW, scale=0.42, cx=0.39, spin=110)
    # desks: south seat gets the Keychron, desk mat and MX Master; north seat the mechanical keyboard
    place("OF Desk Mat S", "BK Mousepad", 1.45, DESK, scale=1.0, cx=0.72, spin=0)
    place("OF Keyboard Keychron", "BK Keyboard Keychron", 1.34, DESK + 0.003, cx=0.71)
    place("OF Mouse MX Master", "BK Mouse MX Master", 1.66, DESK + 0.003, cx=0.72)
    place("OF Keyboard Mechanical", "BK Keyboard Mechanical", 3.06, DESK, cx=0.71)
    return {"ok": True}


def layout2():
    """Second pass: no generic books, Snorlax out, lamps copied from the lounge, layered prints, Charmander."""
    for n in ("OF Snorlax",):
        o = bpy.data.objects.get(n)
        if o:
            bpy.data.objects.remove(o)
    st = bpy.data.objects.get("OF Shelf Styling")
    if st:
        for c in list(st.users_collection):
            c.objects.unlink(st)
        bpy.data.collections[RET].objects.link(st); st.hide_render = True
    xm = SHELF_X[0] + 0.012
    # top shelf: wave (unchanged), orchid, layered prints, monstera
    o = bpy.data.objects["OF Orchid"]
    o.matrix_world = Matrix.Translation((0.38, 1.93, UP)) @ Matrix.Rotation(math.radians(90), 4, "Z")
    place("OF Painting De Stijl", "BK Painting De Stijl", 2.60, UP, scale=0.36, x_min=xm, stand_up=True, lean=-7)
    place("OF Picture Anime", "BK Picture Anime", 2.37, UP, scale=0.66, x_min=xm + 0.055, stand_up=True, lean=-5)
    # lower shelf: books, Charmander, mushroom lamp over the south desk, Bulbasaur, Fado globe over the north desk
    place("OF Books HP", "BK Books HP", 1.20, LOW, scale=1.0, cx=0.37)
    place("OF Charmander", "BK Charmander", 1.53, LOW, scale=0.25, cx=0.40, spin=110)
    place("OF Lamp Mushroom", "BK Mushroom Lamp Orange", 1.90, LOW, scale=1.1, cx=0.39)
    place("OF Bulbasaur", "BK Bulbasaur Pot", 2.40, LOW, scale=0.42, cx=0.39, spin=110)
    place("OF Lamp Globe", "BK Globe Lamp", 3.08, LOW, scale=1.0, cx=0.40)
    return {"ok": True}


def layout3():
    """Grouping pass: monstera tucked in front of the wave, Fado top right, mushroom lamp by the books,
    Charmander over the De Stijl corner, white mouse with the white keyboard, black MX4 with the Keychron."""
    place("OF Monstera Shelf", "BK Monstera Green Pot", 1.60, UP, scale=0.42, cx=0.45, spin=60)
    place("OF Lamp Globe", "BK Globe Lamp", 3.30, UP, scale=1.0, cx=0.40)
    place("OF Lamp Mushroom", "BK Mushroom Lamp Orange", 1.56, LOW, scale=1.1, cx=0.39)
    place("OF Charmander", "BK Charmander", 2.79, UP, scale=0.25, cx=0.44, spin=105)
    place("OF Mouse MX Master", "BK Mouse MX Master", 3.37, DESK, cx=0.72)
    place("OF Mouse MX Black", "BK Mouse Black", 1.66, DESK + 0.003, cx=0.72)
    # drop the last placeholder mouse from the old tech mesh
    o = bpy.data.objects["OF Tech"]; M = o.matrix_world
    bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
    seen, kill = set(), []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack, isl = [v], []
        while stack:
            u = stack.pop()
            if u.index in seen:
                continue
            seen.add(u.index); isl.append(u)
            stack += [e.other_vert(u) for e in u.link_edges if e.other_vert(u).index not in seen]
        ps = [M @ u.co for u in isl]
        if min(p.x for p in ps) > 0.55 and max(p.z for p in ps) < 0.78:
            kill += isl
    if kill:
        bmesh.ops.delete(bm, geom=kill, context="VERTS"); bm.to_mesh(o.data); o.data.update()
    bm.free()
    return {"removed_verts": len(kill)}


def _book_cover_mat(name, path):
    m = bpy.data.materials.get(name)
    if m:
        bpy.data.materials.remove(m)
    img = bpy.data.images.load(path, check_existing=True); img.pack()
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    tx = nt.nodes.new("ShaderNodeTexImage"); tx.image = img
    nt.links.new(tx.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.45
    return m


def build_book(name, cover_path, W, H, T, M):
    """Hardback lying flat, cover up. Local x = cover width, y = cover height (top at +y), z up from 0."""
    old = bpy.data.objects.get(name)
    if old:
        bpy.data.objects.remove(old)
    cover = _book_cover_mat(name + " Cover", cover_path)
    pages = _mat("Book Pages", (0.93, 0.90, 0.82), rough=0.8)
    board = _mat("Book Board White", (0.93, 0.93, 0.91), rough=0.5)
    bm = bmesh.new()
    def box(x0, x1, y0, y1, z0, z1, mi):
        r = bmesh.ops.create_cube(bm, size=1.0); vs = r["verts"]
        bmesh.ops.scale(bm, vec=(x1 - x0, y1 - y0, z1 - z0), verts=vs)
        bmesh.ops.translate(bm, vec=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), verts=vs)
        for f in {f for v in vs for f in v.link_faces}:
            f.material_index = mi
        return vs
    bt = 0.003
    box(-W / 2, W / 2, -H / 2, H / 2, 0, bt, 1)                                   # back board
    box(-W / 2 + 0.002, W / 2 - 0.004, -H / 2 + 0.003, H / 2 - 0.003, bt, T - bt, 2)   # page block
    box(-W / 2, -W / 2 + 0.006, -H / 2, H / 2, bt, T - bt, 1)                     # spine (left edge)
    top = box(-W / 2, W / 2, -H / 2, H / 2, T - bt, T, 1)                         # front board
    uv = bm.loops.layers.uv.new()
    for f in {f for v in top for f in v.link_faces}:
        if f.normal.z > 0.9:
            f.material_index = 0
            for l in f.loops:
                l[uv].uv = ((l.vert.co.x + W / 2) / W, (l.vert.co.y + H / 2) / H)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in (cover, board, pages):
        me.materials.append(m)
    o = _link(bpy.data.objects.new(name, me)); o.matrix_world = M
    bv = o.modifiers.new("Bevel", "BEVEL"); bv.width = 0.0012; bv.segments = 2
    return o


def layout4():
    """Tokyo and Bauhaus books stacked, offset and turned, under the Fado lamp (top shelf, right)."""
    d = "C:/Users/Mike/Documents/renders/archive/_previews/"
    tk_T, bh_T = 0.024, 0.028
    build_book("OF Book Tokyo", d + "book_cover_tokyo_v1.jpg", 0.245, 0.320, tk_T,
               Matrix.Translation((0.383, 3.31, UP)) @ Matrix.Rotation(math.radians(3), 4, "Z"))
    build_book("OF Book Bauhaus", d + "book_cover_bauhaus_v1.jpg", 0.235, 0.305, bh_T,
               Matrix.Translation((0.392, 3.205, UP + tk_T)) @ Matrix.Rotation(math.radians(-6), 4, "Z"))
    place("OF Lamp Globe", "BK Globe Lamp", 3.27, UP + tk_T + bh_T, scale=1.0, cx=0.40)
    return {"ok": True}


def layout5():
    """Books stood up like prints, covers to the room, leaning on the wall: lower shelf under the Fado lamp."""
    d = "C:/Users/Mike/Documents/renders/archive/_previews/"
    stand = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))   # width->+Y, height->+Z, cover->+X
    lean = Matrix.Rotation(math.radians(-7), 4, "Y")
    def M(x0, yc, H):
        return Matrix.Translation((x0, yc, LOW)) @ lean @ stand @ Matrix.Translation((0, H / 2, 0))
    build_book("OF Book Tokyo", d + "book_cover_tokyo_v1.jpg", 0.245, 0.320, 0.024, M(0.297, 3.12, 0.320))
    build_book("OF Book Bauhaus", d + "book_cover_bauhaus_v1.jpg", 0.235, 0.305, 0.028, M(0.327, 3.30, 0.305))
    place("OF Lamp Globe", "BK Globe Lamp", 3.30, UP, scale=1.0, cx=0.40)
    return {"ok": True}


def build_print(name, img_path, W, H, M, fw=0.018, D=0.022, frame_mat="Oak"):
    """Oak-framed print. Local x = width, y = height (0 at the bottom), z out of the wall (back at 0)."""
    old = bpy.data.objects.get(name)
    if old:
        bpy.data.objects.remove(old)
    art = _book_cover_mat(name + " Art", img_path)
    oak = bpy.data.materials[frame_mat]
    back = _mat("Print Backing", (0.9, 0.9, 0.88), rough=0.6)
    bm = bmesh.new()
    def box(x0, x1, y0, y1, z0, z1, mi):
        r = bmesh.ops.create_cube(bm, size=1.0); vs = r["verts"]
        bmesh.ops.scale(bm, vec=(x1 - x0, y1 - y0, z1 - z0), verts=vs)
        bmesh.ops.translate(bm, vec=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), verts=vs)
        for f in {f for v in vs for f in v.link_faces}:
            f.material_index = mi
        return vs
    box(-W / 2, W / 2, 0, fw, 0, D, 1); box(-W / 2, W / 2, H - fw, H, 0, D, 1)
    box(-W / 2, -W / 2 + fw, fw, H - fw, 0, D, 1); box(W / 2 - fw, W / 2, fw, H - fw, 0, D, 1)
    pv = box(-W / 2 + fw, W / 2 - fw, fw, H - fw, 0.002, 0.012, 2)
    uv = bm.loops.layers.uv.new()
    iw, ih = W - 2 * fw, H - 2 * fw
    for f in {f for v in pv for f in v.link_faces}:
        if f.normal.z > 0.9:
            f.material_index = 0
            for l in f.loops:
                l[uv].uv = ((l.vert.co.x + iw / 2) / iw, (l.vert.co.y - fw) / ih)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in (art, oak, back):
        me.materials.append(m)
    o = _link(bpy.data.objects.new(name, me)); o.matrix_world = M
    bv = o.modifiers.new("Bevel", "BEVEL"); bv.width = 0.0015; bv.segments = 2
    return o


def layout6():
    d = "C:/Users/Mike/Documents/renders/archive/_previews/"
    for n in ("OF Painting De Stijl", "OF Picture Anime"):
        o = bpy.data.objects.get(n)
        if o:
            bpy.data.objects.remove(o)
    stand = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))   # width->+Y, height->+Z, face->+X
    lean = Matrix.Rotation(math.radians(-7), 4, "Y")
    def standing(x0, yc, z0, centre_y=None):
        return Matrix.Translation((x0, yc, z0)) @ lean @ stand
    # top shelf: Bauhaus print behind, ramen print in front-left, Charmander on the Bauhaus corner
    build_print("OF Print Bauhaus", d + "print_bauhaus_v2.jpg", 0.33, 0.46, standing(0.31, 2.60, UP))
    build_print("OF Print Ramen", d + "print_ramen_v2.jpg", 0.25, 0.345, standing(0.337, 2.40, UP))
    place("OF Charmander", "BK Charmander", 2.74, UP, scale=0.25, cx=0.44, spin=105)
    place("OF Lamp Globe", "BK Globe Lamp", 1.71, UP, scale=1.0, cx=0.42)
    place("OF Monstera Shelf", "BK Monstera Green Pot", 3.30, UP, scale=0.42, cx=0.43, spin=60)
    # lower shelf: Bauhaus book behind, smaller Tokyo in front, mushroom lamp and Bulbasaur alongside
    sb = stand @ Matrix.Translation((0, 0, 0))
    def M(x0, yc, H):
        return Matrix.Translation((x0, yc, LOW)) @ lean @ stand @ Matrix.Translation((0, H / 2, 0))
    build_book("OF Book Bauhaus", d + "book_cover_bauhaus_v1.jpg", 0.235, 0.305, 0.028, M(0.297, 3.28, 0.305))
    k = 0.21 / 0.32
    build_book("OF Book Tokyo", d + "book_cover_tokyo_v1.jpg", 0.245 * k, 0.320 * k, 0.020, M(0.330, 3.16, 0.320 * k))
    place("OF Lamp Mushroom", "BK Mushroom Lamp Orange", 2.91, LOW, scale=1.1, cx=0.39)
    place("OF Bulbasaur", "BK Bulbasaur Pot", 2.60, LOW, scale=0.42, cx=0.39, spin=110)
    return {"ok": True}


def layout7():
    """Matisse print replaces the HP books; orchid and monstera swap; Bulbasaur in front of print + monstera."""
    d = "C:/Users/Mike/Documents/renders/archive/_previews/"
    o = bpy.data.objects.get("OF Books HP")
    if o:
        bpy.data.objects.remove(o)
    stand = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    lean = Matrix.Rotation(math.radians(-7), 4, "Y")
    build_print("OF Print Matisse", d + "print_matisse_v1.jpg", 0.22, 0.295,
                Matrix.Translation((0.30, 1.16, LOW)) @ lean @ stand, fw=0.012, D=0.02, frame_mat="Black Paint")
    place("OF Monstera Shelf", "BK Monstera Green Pot", 1.50, LOW, scale=0.42, cx=0.37, spin=60)
    place("OF Bulbasaur", "BK Bulbasaur Pot", 1.31, LOW, scale=0.36, cx=0.44, spin=110)
    bpy.data.objects["OF Orchid"].matrix_world = Matrix.Translation((0.38, 3.22, UP)) @ Matrix.Rotation(math.radians(90), 4, "Z")
    return {"ok": True}


def layout8():
    """Matisse group to the middle of the lower shelf; books and mushroom lamp swap ends."""
    d = "C:/Users/Mike/Documents/renders/archive/_previews/"
    stand = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    lean = Matrix.Rotation(math.radians(-7), 4, "Y")
    build_print("OF Print Matisse", d + "print_matisse_v1.jpg", 0.22, 0.295,
                Matrix.Translation((0.30, 1.96, LOW)) @ lean @ stand, fw=0.012, D=0.02, frame_mat="Black Paint")
    place("OF Monstera Shelf", "BK Monstera Green Pot", 2.30, LOW, scale=0.42, cx=0.37, spin=60)
    place("OF Bulbasaur", "BK Bulbasaur Pot", 2.11, LOW, scale=0.36, cx=0.44, spin=110)
    def M(x0, yc, H):
        return Matrix.Translation((x0, yc, LOW)) @ lean @ stand @ Matrix.Translation((0, H / 2, 0))
    build_book("OF Book Bauhaus", d + "book_cover_bauhaus_v1.jpg", 0.235, 0.305, 0.028, M(0.297, 3.02, 0.305))
    k = 0.21 / 0.32
    build_book("OF Book Tokyo", d + "book_cover_tokyo_v1.jpg", 0.245 * k, 0.320 * k, 0.020, M(0.330, 2.90, 0.320 * k))
    place("OF Lamp Mushroom", "BK Mushroom Lamp Orange", 3.32, LOW, scale=1.1, cx=0.39)
    return {"ok": True}


# layout9 (applied by hand): monstera to the far left under the wave, 12% larger
#   place("OF Monstera Shelf", "BK Monstera Green Pot", 1.24, LOW, scale=0.47, cx=0.41, spin=60)
