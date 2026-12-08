
"""Walk-in wardrobe, refined.  build() replaces the old 'Walk-in Joinery' (parked in 'Replaced - old walk-in').
Two full-height runs, oak carcass, drawers / shoe shelves low, hanging under a hat shelf, white closed top boxes,
white bulkhead to the ceiling, black rails, LED strip under each hat shelf.  boxes() is also the joinery-sheet source."""
import bpy, bmesh, math, random, json
from mathutils import Vector
D = bpy.data
Z0 = 3.312                      # finished floor
OAK, WHT, GAP, BLK, LED = 'Oak', 'Matt White Joinery', 'Gap Shadow', 'Black Steel', 'LED Diffuser Opal Low'
YS, YN = 4.548, 7.70            # south and north walls
# modules: 3 x 1030 each side, 30 fillers at both walls. West: open shoe shelves low + bridge over the en-suite doorway; east: drawers low
RUNS = {
    'W': dict(x=(3.35, 3.93), fr=(3.93, 3.95), gr=(3.93, 3.942), pl=(3.35, 3.89), led=(3.885, 3.897), back=(3.35, 3.36), rail=3.644, bulk=(3.35, 3.93),
              mods=[(4.578, 5.608, 'shoes'), (5.608, 6.638, None), (6.638, 7.668, 'shoes')]),
    'E': dict(x=(5.17, 5.75), fr=(5.15, 5.17), gr=(5.158, 5.17), pl=(5.21, 5.75), led=(5.203, 5.215), back=(5.74, 5.75), rail=5.461, bulk=(5.17, 5.60),
              mods=[(4.578, 5.608, 'drawers'), (5.608, 6.638, 'drawers'), (6.638, 7.668, 'drawers')]),
}
H = lambda mm: Z0 + mm / 1000
Z_TOP, Z_CEIL, Z_RAIL = 6.0, 6.30, 5.15          # top of carcass = underside of the beam = window head; everything above the hat shelf hangs from it
Z_PL, Z_SHOE, Z_LOW, Z_HAT, Z_BR = H(80), H(400), H(700), Z_TOP - 0.60, Z_TOP - 0.60
Z_DT = H(2800)                  # door-top line; above it a strip set back 20, scribed to the ceiling
G = 0.0015                      # half of the 3 mm gap between fronts


def boxes():
    B = []
    add = lambda m, x, y, z, tag='': B.append((m, (x[0], y[0], z[0], x[1], y[1], z[1]), tag))
    for side, R in RUNS.items():
        x = R['x']; mods = R['mods']
        ya, yb = mods[0][0], mods[-1][1]
        edges = [ya] + [m[1] for m in mods]
        for k, e in enumerate(edges):                         # uprights: 20 mm, shared between modules
            u = (e, e + 0.02) if k == 0 else (e - 0.02, e) if k == len(edges) - 1 else (e - 0.01, e + 0.01)
            if side == 'W' and k in (1, 2): u = (e - 0.02, e) if k == 1 else (e, e + 0.02)     # the two cheeks of the doorway
            add(OAK, x, u, (Z0, Z_TOP), 'upright')
        add(OAK, x, (ya, yb), (Z_TOP - 0.02, Z_TOP), 'top')
        for (a, b, kind) in mods:
            ym = (a + b) / 2
            inner = (a + 0.02, b - 0.02) if side == 'W' else (a + (0.02 if a == ya else 0.01), b - (0.02 if b == yb else 0.01))
            if kind is None:
                inner = (a, b)
                add(OAK, x, inner, (Z_BR, Z_BR + 0.02), 'bridge')
                add(OAK, R['back'], inner, (Z_BR + 0.02, Z_TOP - 0.02), 'back')
                for p, q in ((a + G, ym - G), (ym + G, b - G)):
                    add(WHT, R['fr'], (p, q), (Z_BR + G, Z_DT - G), 'door')
                continue
            add(GAP, R['pl'], inner, (Z0, Z_PL), 'plinth')
            add(OAK, x, inner, (Z_PL, Z_PL + 0.02), 'bottom')
            add(OAK, x, inner, (Z_LOW - 0.02, Z_LOW), 'shelf')
            add(OAK, x, inner, (Z_HAT - 0.02, Z_HAT), 'hat shelf')
            add(OAK, R['back'], inner, (Z_PL + 0.02, Z_TOP - 0.02), 'back')
            add(LED, R['led'], (inner[0] + 0.02, inner[1] - 0.02), (Z_HAT - 0.028, Z_HAT - 0.02), 'led')
            add(BLK, (R['rail'] - 0.0125, R['rail'] + 0.0125), inner, (Z_RAIL - 0.0125, Z_RAIL + 0.0125), 'rail')
            if kind == 'shoes':
                add(OAK, x, inner, (Z_SHOE - 0.02, Z_SHOE), 'shelf')
            else:
                add(OAK, x, (ym - 0.01, ym + 0.01), (Z_PL + 0.02, Z_LOW - 0.02), 'divider')
                for p, q in ((a + G, ym - G), (ym + G, b - G)):
                    for za, zb in ((Z_PL + 0.02 + G, Z_SHOE - G), (Z_SHOE + G, Z_LOW - G)):
                        add(OAK, R['fr'], (p, q), (za, zb - 0.016), 'drawer')
                        add(GAP, R['gr'], (p, q), (zb - 0.016, zb), 'pull')
            for p, q in ((a + G, ym - G), (ym + G, b - G)):
                add(WHT, R['fr'], (p, q), (Z_HAT + G, Z_DT - G), 'door')
        for p, q in ((YS, ya - G), (yb + G, YN)):               # scribe fillers to the walls, cut to suit on site
            add(OAK, R['fr'], (p, q), (Z0, Z_HAT), 'filler')
            add(WHT, R['fr'], (p, q), (Z_HAT + G, Z_DT - G), 'filler')
        add(WHT, R['bulk'], (YS, YN), (Z_TOP + 0.004, Z_CEIL), 'bulkhead')
    return B


def uprights():
    out = []
    for side, R in RUNS.items():
        mods = R['mods']
        out += [(side, e - 0.02, e + 0.02) for e in [mods[0][0]] + [m[1] for m in mods]]
    return out


def _uv(bm, faces, box, grain):
    uv = bm.loops.layers.uv.verify(); off = (random.random() * 7, random.random() * 7)
    for f in faces:
        n = max(range(3), key=lambda k: abs(f.normal[k])); ax = [k for k in range(3) if k != n]
        if grain in ax: ua, va = grain, [k for k in ax if k != grain][0]
        else: ua, va = ax
        for l in f.loops: l[uv].uv = (l.vert.co[ua] + off[0], l.vert.co[va] + off[1])


def build():
    random.seed(7)
    old = D.collections.get('Replaced - old walk-in')
    if not old:
        old = D.collections.new('Replaced - old walk-in'); bpy.context.scene.collection.children.link(old)
    old.hide_render = True; old.hide_viewport = True
    for n in ('Walk-in Joinery', 'V4 Walk-in Bay Cutter'):
        o = D.objects.get(n)
        if o and old not in o.users_collection:
            for c in list(o.users_collection): c.objects.unlink(o)
            old.objects.link(o)
    for o in [o for o in D.objects if o.name.startswith('V4 Walk-in Joinery') or o.name.startswith('V4 Walk-in LED')]:
        D.objects.remove(o, do_unlink=True)
    col = D.collections['FF Furniture']
    mats = [OAK, WHT, GAP, BLK, LED]
    bm = bmesh.new(); bm.loops.layers.uv.new('GrainUV')
    for m, b, tag in boxes():
        x0, y0, z0, x1, y1, z1 = b
        if tag == 'rail':
            r = bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=0.0125, radius2=0.0125, depth=y1 - y0)
            bmesh.ops.rotate(bm, verts=r['verts'], cent=(0, 0, 0), matrix=__import__('mathutils').Matrix.Rotation(math.pi / 2, 3, 'X'))
            bmesh.ops.translate(bm, verts=r['verts'], vec=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
            fs = {f for v in r['verts'] for f in v.link_faces}
        else:
            vs = [bm.verts.new(p) for p in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
            fs = [bm.faces.new([vs[i] for i in f]) for f in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))]
        bm.normal_update()
        ext = (x1 - x0, y1 - y0, z1 - z0)
        grain = 2 if tag in ('upright', 'back', 'divider', 'filler') else 1
        _uv(bm, fs, b, grain)
        for f in fs: f.material_index = mats.index(m)
    me = D.meshes.new('V4 Walk-in Joinery'); bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(D.materials[m])
    ob = D.objects.new('V4 Walk-in Joinery', me); col.objects.link(ob)
    bv = ob.modifiers.new('Bevel', 'BEVEL'); bv.width = 0.0015; bv.segments = 2; bv.limit_method = 'ANGLE'
    for side, R in RUNS.items():
        for i, (ya, yb, kind) in enumerate(R['mods']):
            if kind is None: continue
            ld = D.lights.new(f'V4 Walk-in LED {side}{i + 1}', 'AREA'); ld.shape = 'RECTANGLE'
            ld.size = yb - ya - 0.10; ld.size_y = 0.012; ld.energy = 2.0; ld.use_temperature = True; ld.temperature = 4000; ld.color = (1, 1, 1)
            lo = D.objects.new(ld.name, ld); col.objects.link(lo)
            lo.location = ((R['led'][0] + R['led'][1]) / 2, (ya + yb) / 2, Z_HAT - 0.031); lo.rotation_euler = (0, 0, math.pi / 2)
    return ob


def export(path):
    rows = [dict(o='V4 Walk-in Joinery', b=[round(v, 4) for v in (b[:5] + (b[5] + 0.016,) if tag == 'drawer' else b)], m=m, nf=6, hid=False, tag=tag) for m, b, tag in boxes() if tag != 'pull']
    json.dump(rows, open(path, 'w')); return len(rows)
