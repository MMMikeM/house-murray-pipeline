
import bpy, bmesh, math
from mathutils import Vector, Matrix
DINING = ['DN Table','DN Vase','Dining Ring Light'] + ['BK Dining Chair %d' % i for i in range(1, 7)]
STYLE = ['V4 Console Lamp Base','V4 Console Lamp Shade','LV Vase Glass Green','V4 Console Books']
def _uv2(ns, o):
    ns['worlduv'](o); me = o.data
    g = me.uv_layers.get('GrainUV') or me.uv_layers.new(name='GrainUV')
    src = me.uv_layers['UVMap'].data
    for i, l in enumerate(g.data): l.uv = src[i].uv
    me.uv_layers.active = me.uv_layers['UVMap']
def _ribs(B, xf0, xf1, y0, y1, z0, z1, breaks, mi, w=0.022, gap=0.006):
    """vertical flutes on a front plane facing +x, with wider gaps at door breaks"""
    edges = [y0] + list(breaks) + [y1]
    for a, b in zip(edges, edges[1:]):
        a2, b2 = a + 0.003, b - 0.003; n = max(1, int(round((b2 - a2 + gap) / (w + gap))))
        ww = (b2 - a2 - gap * (n - 1)) / n
        for i in range(n):
            s = a2 + i * (ww + gap); B.append((xf0, xf1, s, s + ww, z0, z1, mi))
def set_table_x0(ns, x0):
    tb = ns['wbb'](bpy.data.objects['DN Table']); d = x0 - tb[0]
    ns['rigid'](DINING, 0, (0, 0), (d, 0, 0)); return round(d, 3)
def place(name, loc):
    o = bpy.data.objects[name]; bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    cx = (min(p.x for p in bb) + max(p.x for p in bb)) / 2; cy = (min(p.y for p in bb) + max(p.y for p in bb)) / 2; z0 = min(p.z for p in bb)
    o.matrix_world = Matrix.Translation((loc[0] - cx, loc[1] - cy, loc[2] - z0)) @ o.matrix_world
def show(names, on):
    for n in names:
        o = bpy.data.objects.get(n)
        if o: o.hide_render = not on; o.hide_viewport = not on
MATS = ['Oak Furniture HQ', 'Gap Shadow', 'Black Steel', 'Mirror']
def build_sideboard(ns):
    """A: low oak sideboard 220 x 50 x 81 on black legs, fluted doors, round mirror above"""
    B = []; x0, x1, y0, y1 = 0.25, 0.75, 0.45, 2.65
    B.append((x0 + 0.005, x1 - 0.02, y0, y1, 0.16, 0.78, 0))           # body
    B.append((x1 - 0.02, x1 - 0.015, y0 + 0.02, y1 - 0.02, 0.165, 0.775, 1))  # shadow behind flutes
    _ribs(B, x1 - 0.015, x1, y0 + 0.02, y1 - 0.02, 0.165, 0.775, [1.0, 1.55, 2.10], 0)
    B.append((x0, x1 + 0.01, y0 - 0.01, y1 + 0.01, 0.78, 0.81, 0))     # top
    for yy in (y0 + 0.05, y1 - 0.08):
        for xx in (x0 + 0.04, x1 - 0.07): B.append((xx, xx + 0.03, yy, yy + 0.03, 0.0, 0.16, 2))
    o = ns['boxes_obj']('V4 West Sideboard', B, 'GF Furniture', MATS); _uv2(ns, o)
    # round mirror, 95 dia, black rim
    old = bpy.data.objects.get('V4 West Mirror')
    if old: bpy.data.objects.remove(old, do_unlink=True)
    me = bpy.data.meshes.new('V4 West Mirror'); bm = bmesh.new()
    for r, xa, xb, mi in [(0.475, 0.25, 0.275, 2), (0.455, 0.275, 0.28, 3)]:
        res = bmesh.ops.create_circle(bm, cap_ends=True, segments=96, radius=r)
        vs = res['verts']; bmesh.ops.rotate(bm, verts=vs, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, 'Y'))
        ext = bmesh.ops.extrude_face_region(bm, geom=[f for f in bm.faces if f.verts[0] in vs])
        ev = [e for e in ext['geom'] if isinstance(e, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, verts=ev, vec=(xb - xa, 0, 0)); bmesh.ops.translate(bm, verts=vs + ev, vec=(xa, 0, 0))
        for f in bm.faces:
            if all(v in vs or v in ev for v in f.verts): f.material_index = mi
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    for m in MATS: me.materials.append(bpy.data.materials[m])
    mo = bpy.data.objects.new('V4 West Mirror', me); bpy.data.collections['GF Furniture'].objects.link(mo); mo.location = (0, 1.55, 1.62)
    return o
def build_tallunit(ns, depth=0.90):
    """B: 60-deep oak wall unit to 2.40, fluted doors, open shelves in the centre bay"""
    B = []; x0 = 0.25; x1 = x0 + depth; ya, yb, yc, yd = 0.25, 0.85, 2.08, 2.68; top = 2.40
    B.append((x0, x1 - 0.07, ya, yd, 0.0, 0.08, 1))                      # set-back plinth
    for a, b in [(ya, yb), (yc, yd)]:
        B.append((x0, x1 - 0.02, a, b, 0.08, top, 0))
        B.append((x1 - 0.02, x1 - 0.015, a + 0.01, b - 0.01, 0.085, top - 0.005, 1))
        _ribs(B, x1 - 0.015, x1, a + 0.01, b - 0.01, 0.085, top - 0.005, [], 0)
    B.append((x0, x1 - 0.02, yb, yc, 0.08, 0.85, 0))                     # centre lower body
    B.append((x1 - 0.02, x1 - 0.015, yb + 0.005, yc - 0.005, 0.085, 0.845, 1))
    _ribs(B, x1 - 0.015, x1, yb + 0.005, yc - 0.005, 0.085, 0.845, [(yb + yc) / 2], 0)
    B.append((x0, x1, yb, yc, 0.85, 0.88, 0))                             # counter
    B.append((x0, x0 + 0.02, yb, yc, 0.88, top, 0))                       # niche back
    for z in (1.37, 1.88): B.append((x0 + 0.02, x1 - 0.02, yb, yc, z, z + 0.03, 0))
    B.append((x0, x1, yb, yc, top - 0.03, top, 0))                        # niche top
    o = ns['boxes_obj']('V4 West Wall Unit', B, 'GF Furniture', MATS); _uv2(ns, o)
    return o

def build_cabinet_wall(ns, top='bulkhead'):
    """West wall run after the reference: white doors, oak-lined niche band, recessed plinth, 60 deep,
    corner (y 0.25) to the bench nook (y 3.85), bridging over the side door (2.78-3.78) above 2.40.
    top='full': doors run to the 3.00 ceiling. top='bulkhead': doors stop at 2.70, plastered bulkhead above,
    flush with the door faces, hairline joint."""
    W, G, OAK, RW = 0, 1, 2, 3; g = 0.0015; B = []; b = lambda *a: B.append(a)
    x0, xf, x1 = 0.25, 0.83, 0.85; y0, yd0, yd1, y1 = 0.25, 2.78, 3.78, 3.85; ye = yd0 - 0.02
    T = 3.0 if top == 'full' else 2.70
    cols = [y0 + i * (ye - y0) / 4 for i in range(5)]
    PL, LO1, NB0, NB1 = 0.10, 0.90, 0.92, 1.45
    # carcass + recessed white plinth
    b(x0, xf, y0, ye, PL, NB0, G); b(x0, xf, y0, ye, NB1, T, G); b(x0, x1 - 0.03, y0, ye, 0.0, PL, W)
    # lower doors, upper doors
    for a2, c2 in zip(cols, cols[1:]):
        b(xf, x1, a2 + g, c2 - g, PL + g, LO1, W)
        b(xf, x1, a2 + g, c2 - g, NB1 + 0.02 + g, T - g, W)
    # niche band: white frame flush with the doors, oak-lined boxes inset 15 mm
    b(xf, x1, y0, ye, LO1, NB0, W); b(xf, x1, y0, ye, NB1, NB1 + 0.02, W)
    niches = [(0.27, 1.00), (1.02, 1.485), (1.525, 2.43), (2.45, ye)]
    edges = [y0] + [v for n in niches for v in n] + [ye]
    for a2, c2 in zip(edges[0::2], edges[1::2]):
        if c2 - a2 > 1e-4: b(xf - 0.015, x1, a2, c2, NB0, NB1, W)      # frame posts
    for (a2, c2) in niches:
        b(x0, x0 + 0.015, a2, c2, NB0, NB1, OAK)                                              # back
        b(x0, x1 - 0.015, a2, c2, NB0, NB0 + 0.015, OAK); b(x0, x1 - 0.015, a2, c2, NB1 - 0.015, NB1, OAK)
        b(x0, x1 - 0.015, a2, a2 + 0.012, NB0, NB1, OAK); b(x0, x1 - 0.015, c2 - 0.012, c2, NB0, NB1, OAK)
    # end panel at the door reveal, bridge over the door
    b(x0, x1, ye, yd0, 0.0, T, W)                                                         # end panel at the door reveal, full height
    b(x0, xf, yd0, y1, 2.40, 2.42, W); b(x0, xf, yd0, y1, 2.42, T, G)
    mid = (yd0 + y1) / 2
    for a2, c2 in [(yd0, mid), (mid, y1)]: b(xf, x1, a2 + g, c2 - g, 2.40 + g, T - g, W)
    if top == 'bulkhead':
        b(x0, x1, y0, y1, 2.70, 3.0, RW)                                                      # plastered bulkhead, flush with the doors, hairline joint
    o = ns['boxes_obj']('V4 West Cabinet Wall', B, 'GF Furniture', ['Matt White Joinery', 'Gap Shadow', 'Oak', 'Render White'])
    ns['worlduv'](o); me = o.data
    gl = me.uv_layers.get('GrainUV') or me.uv_layers.new(name='GrainUV')
    srcuv = me.uv_layers['UVMap'].data
    for i, l in enumerate(gl.data): l.uv = srcuv[i].uv
    me.uv_layers.active = me.uv_layers['UVMap']
    return o


def build_slit_wall(ns, top='full', nbays=5, nslit=3, sb=1.15, sh=0.30, sd=None, bridge=True):
    """Reference-style run: equal door bays, a 30 cm oak open slot across the first nslit bays (window end),
    tall full-height doors on the remaining bays (side door end). Slot uprights centred on the door joints.
    sd = slot depth from the door face (None = full depth to the wall); top 'full' to 3.00 or 'bulkhead' at 2.70."""
    W, G, OAK, RW, BK = 0, 1, 2, 3, 4; g = 0.0015; t = 0.018; B = []; b = lambda *a: B.append(a)
    x0, xf, x1 = 0.25, 0.83, 0.85; y0, yd0, y1 = 0.25, 2.78, 3.85; ye = yd0 - 0.02
    T = 3.0 if top == 'full' else 2.70; PL = 0.10; st = sb + sh
    cols = [y0 + i * (ye - y0) / nbays for i in range(nbays + 1)]; ys = cols[nslit]
    xb = x0 if sd is None else x1 - sd
    b(x0, x1 - 0.06, y0, yd0 - 0.06, 0.0, PL, BK)                                   # recessed plinth
    b(x0, xf, y0, ys, PL, sb, G); b(x0, xf, y0, ys, st, T, G)              # carcass below / above the slot
    if xb > x0: b(x0, xb, y0, ys, sb, st, G)                              # cupboard space behind a shallow slot
    b(x0, xf, ys, ye, PL, T, G)                                            # tall bays
    for i in range(nbays):
        a2, c2 = cols[i] + g, cols[i + 1] - g
        if i < nslit: b(xf, x1, a2, c2, PL + g, sb - g, W); b(xf, x1, a2, c2, st + g, T - g, W)
        else: b(xf, x1, a2, c2, PL + g, T - g, W)
    # oak slot: bottom, top, ends, back, uprights on the joints (all flush with the door faces)
    b(xb, x1, y0, ys, sb, sb + t, OAK); b(xb, x1, y0, ys, st - t, st, OAK)
    b(xb, x1, y0, y0 + t, sb + t, st - t, OAK); b(xb, x1, ys - t, ys, sb + t, st - t, OAK)
    b(xb, xb + t, y0 + t, ys - t, sb + t, st - t, OAK)
    for c in cols[1:nslit]: b(xb + t, x1, c - t / 2, c + t / 2, sb + t, st - t, OAK)
    # end panel at the side door, bridge over the door
    b(x0, x1, ye, yd0, PL, T, W)
    if bridge:
        b(x0, xf, yd0, y1, 2.40, 2.42, W); b(x0, xf, yd0, y1, 2.42, T, G)
        mid = (yd0 + y1) / 2
        for a2, c2 in [(yd0, mid), (mid, y1)]: b(xf, x1, a2 + g, c2 - g, 2.40 + g, T - g, W)
    if top == 'bulkhead': b(x0, x1, y0, y1 if bridge else yd0, 2.70, 3.0, RW)
    o = ns['boxes_obj']('V4 West Cabinet Wall', B, 'GF Furniture', ['Matt White Joinery', 'Gap Shadow', 'Oak', 'Render White', 'Black Glass'])
    ns['worlduv'](o); me = o.data
    gl = me.uv_layers.get('GrainUV') or me.uv_layers.new(name='GrainUV')
    srcuv = me.uv_layers['UVMap'].data
    for i, l in enumerate(gl.data): l.uv = srcuv[i].uv
    me.uv_layers.active = me.uv_layers['UVMap']
    o['slit'] = dict(cols=cols, ys=ys, sb=sb, st=st, T=T, xb=xb)
    return o


def build_bench_unit(ns, shelves=3, sd=0.15, hooks=5):
    """Bench unit (x 0.25-1.80, y 3.85-4.45) without the coat cupboard: oak nook runs into the corner,
    kitchen-facing end closed by an oak wall stepped back sd from the oven line (x 1.80) for shallow oak shelves."""
    W, G, OAK, ST = 0, 1, 2, 3; g = 0.0015; t = 0.018; B = []; b = lambda *a: B.append(a)
    x0, xe, xo, yf, yb = 0.25, 1.78, 1.80, 3.85, 4.45
    b(x0, xe, 3.90, yb, 0.0, 0.10, G)                                                     # recessed plinth
    b(x0, xe, yf, yb, 0.10, 0.12, W); b(x0, xe, yb - 0.02, yb, 0.12, 0.40, W); b(x0, xe, yf, yb, 0.40, 0.42, W)
    b(x0, x0 + t, yf, yb - 0.02, 0.12, 0.40, W)
    op = (xe - (x0 + t) - 0.04) / 3                                                       # three equal cubbies
    for k in (1, 2):
        a = x0 + t + k * op + (k - 1) * 0.02; b(a, a + 0.02, yf, yb - 0.02, 0.12, 0.40, W)
    b(xe, xo, yf, yb, 0.0, 0.42, W); b(xe, xo, yf, yb, 1.97, 2.70, W); b(xe, xo, yf + 0.02, yb, 2.70, 3.0, W)
    xw = xo - sd                                                                          # shelf back face
    b(x0, xo, yf, yb, 0.42, 0.46, OAK); b(x0, xo, yb - 0.02, yb, 0.46, 1.93, OAK); b(x0, xo, yf, yb, 1.93, 1.97, OAK)
    b(x0, x0 + t, yf, yb - 0.02, 0.46, 1.93, OAK)                                         # oak lining at the west wall
    b(xw - t, xw, yf, yb - 0.02, 0.46, 1.93, OAK)                                         # closing wall, stepped back
    b(xw, xo, yf, yf + t, 0.46, 1.93, OAK)                                                # shelf cheek (dining side)
    gap = (1.93 - 0.46 - shelves * t) / (shelves + 1)
    for k in range(shelves):
        z = 0.46 + (k + 1) * gap + k * t; b(xw, xo, yf + t, yb - 0.02, z, z + t, OAK)
    a0, a1 = x0 + t, xw - t
    for k in range(hooks):
        c = a0 + (a1 - a0) * (k + 0.5) / hooks
        b(c - 0.008, c + 0.008, 4.37, 4.43, 1.672, 1.688, ST); b(c - 0.012, c + 0.012, 4.36, 4.375, 1.665, 1.71, ST)
    b(x0, xe, yf + 0.02, yb, 1.97, 2.70, G)                                               # upper carcass
    xc = 0.85                                                                             # face of the cupboard over the side door
    b(x0 + g, xc - g, yf, yf + 0.02, 1.972, 2.698, W)                                     # fixed corner panel
    m = (xc + xe) / 2
    for a, c in [(xc, m), (m, xe)]: b(a + g, c - g, yf, yf + 0.02, 1.972, 2.698, W)
    b(x0, xo, yf, yf + 0.02, 2.70, 3.0, W)                                                # front scribe
    o = ns['boxes_obj']('V4 Mudroom Bench Unit', B, 'DV2 Kitchen', ['Matt White Joinery', 'Gap Shadow', 'Oak', 'Black Steel'])
    ns['worlduv'](o); me = o.data
    gl = me.uv_layers.get('GrainUV') or me.uv_layers.new(name='GrainUV')
    srcuv = me.uv_layers['UVMap'].data
    for i, l in enumerate(gl.data): l.uv = srcuv[i].uv
    me.uv_layers.active = me.uv_layers['UVMap']
    return o


def build_bench_tower(ns, hooks=4, zc=2.40):
    """Bench nook x 0.25-1.20 (oak box, ceiling underside at zc = side door head) + kitchen tower x 1.20-1.80
    facing the kitchen, carcass 60 wide hard against the oven tower, fronts matching it, compact microwave
    with its top and handle aligned to the oven."""
    W, G, OAK, ST, BG, AS = 0, 1, 2, 3, 4, 5; g = 0.0015; t = 0.018; B = []; b = lambda *a: B.append(a)
    x0, xt, xf, xo, yf, yb, yt = 0.25, 1.20, 1.78, 1.80, 3.85, 4.45, 4.47
    # bench base: recessed plinth, two cubbies
    b(x0, xt, 3.90, yb, 0.0, 0.10, G)
    b(x0, xt, yf, yb, 0.10, 0.12, W); b(x0, xt, yb - 0.02, yb, 0.12, 0.40, W); b(x0, xt, yf, yb, 0.40, 0.42, W)
    b(x0, x0 + t, yf, yb - 0.02, 0.12, 0.40, W); m = (x0 + t + xt) / 2; b(m - 0.01, m + 0.01, yf, yb - 0.02, 0.12, 0.40, W)
    # oak nook: seat, back, ceiling at the door head, linings at both ends
    b(x0, xt, yf, yb, 0.42, 0.46, OAK); b(x0, xt, yb - 0.02, yb, 0.46, zc, OAK); b(x0, xt, yf, yb, zc, zc + 0.04, OAK)
    b(x0, x0 + t, yf, yb - 0.02, 0.46, zc, OAK); b(xt - t, xt, yf, yb - 0.02, 0.46, zc, OAK)
    a0, a1 = x0 + t, xt - t
    for k in range(hooks):
        c = a0 + (a1 - a0) * (k + 0.5) / hooks
        b(c - 0.008, c + 0.008, 4.37, 4.43, 1.672, 1.688, ST); b(c - 0.012, c + 0.012, 4.36, 4.375, 1.665, 1.71, ST)
    # above the nook: carcass, fixed panel behind the over-door cupboard, small flap, scribe
    zu = zc + 0.04
    b(x0, xt, yf + 0.02, yb, zu, 2.70, G)
    b(x0 + g, 0.85 - g, yf, yf + 0.02, zu + g, 2.70 - g, W); b(0.85 + g, xt - g, yf, yf + 0.02, zu + g, 2.70 - g, W)
    b(x0, xt, yf, yf + 0.02, 2.70, 3.0, W)
    # kitchen tower
    b(xt, xo, yf, yf + 0.02, 0.0, 3.0, W)                                   # end panel, dining side, to the ceiling
    b(xt, 1.74, yf + 0.04, yt + 0.02, 0.0, 0.10, BG)                        # recessed plinth (as oven tower)
    b(xt, xf, yf + 0.02, yt, 0.10, 2.70, G)
    fa, fb = yf + 0.02 + g, yt - g
    for z0, z1 in [(0.101, 0.398), (0.401, 0.618), (0.622, 0.917), (0.921, 1.063), (1.521, 1.98), (1.984, 2.699)]:
        b(xf, xo, fa, fb, z0, z1, W)
    b(xf, xo, fa, fb, 1.067, 1.517, BG)                                     # compact microwave, top at the oven top
    b(xo, xo + 0.015, fa + 0.06, fb - 0.06, 1.44, 1.46, AS)                 # handle in line with the oven's
    c = (fa + fb) / 2; b(xo, xo + 0.015, c - 0.0985, c + 0.0985, 1.535, 1.545, AS)
    b(xf, xo, yf + 0.02, yt, 2.70, 3.0, W)                                  # scribe to the ceiling
    o = ns['boxes_obj']('V4 Mudroom Bench Unit', B, 'DV2 Kitchen', ['Matt White Joinery', 'Gap Shadow', 'Oak', 'Black Steel', 'Black Glass', 'Appliance Steel'])
    ns['worlduv'](o); me = o.data
    gl = me.uv_layers.get('GrainUV') or me.uv_layers.new(name='GrainUV')
    srcuv = me.uv_layers['UVMap'].data
    for i, l in enumerate(gl.data): l.uv = srcuv[i].uv
    me.uv_layers.active = me.uv_layers['UVMap']
    return o


def build_bench_tower2(ns, hooks=4, zc=2.40, flap=True):
    """Bench nook x 0.25-1.20 (oak, ceiling underside at the side door head) + kitchen tower x 1.20-1.80 with an
    oak-lined open microwave nook in line with the oven (0.92-1.52). One black plinth set back 6 cm; end panels stop on it."""
    W, G, OAK, ST, BK, AS = 0, 1, 2, 3, 4, 5; g = 0.0015; t = 0.018; B = []; b = lambda *a: B.append(a)
    x0, xt, xf, xo, yf, yb, yt, R = 0.25, 1.20, 1.78, 1.80, 3.85, 4.45, 4.47, 0.06
    b(x0, xo - R, yf + R, yb, 0.0, 0.10, BK); b(xt, xo - R, yb, yt + 0.02, 0.0, 0.10, BK)
    b(x0, xt, yf, yb, 0.10, 0.12, W); b(x0, xt, yb - 0.02, yb, 0.12, 0.40, W); b(x0, xt, yf, yb, 0.40, 0.42, W)
    b(x0, x0 + t, yf, yb - 0.02, 0.12, 0.40, W); m = (x0 + t + xt) / 2; b(m - 0.01, m + 0.01, yf, yb - 0.02, 0.12, 0.40, W)
    b(x0, xt, yf, yb, 0.42, 0.46, OAK); b(x0, xt, yb - 0.02, yb, 0.46, zc, OAK); b(x0, xt, yf, yb, zc, zc + 0.04, OAK)
    b(x0, x0 + t, yf, yb - 0.02, 0.46, zc, OAK); b(xt - t, xt, yf, yb - 0.02, 0.46, zc, OAK)
    a0, a1 = x0 + t, xt - t
    for k in range(hooks):
        c = a0 + (a1 - a0) * (k + 0.5) / hooks
        b(c - 0.008, c + 0.008, 4.37, 4.43, 1.672, 1.688, ST); b(c - 0.012, c + 0.012, 4.36, 4.375, 1.665, 1.71, ST)
    zu = zc + 0.04; m2 = (x0 + xt) / 2
    b(x0, xt, yf + 0.02, yb, zu, 2.70, G)
    for a, c in [(x0, m2), (m2, xt)]: b(a + g, c - g, yf, yf + 0.02, zu + g, 2.70 - g, W)       # two flaps over the nook
    b(x0, xt, yf, yf + 0.02, 2.70, 3.0, W)
    # kitchen tower
    b(xt, xo, yf, yf + 0.02, 0.10, 3.0, W)                                                     # end panel, stops on the plinth
    zn0, zn1 = 0.919, 1.519
    b(xt, xf, yf + 0.02, yt, 0.10, zn0, G); b(xt, xf, yf + 0.02, yt, zn1, 2.70, G)
    fa, fb = yf + 0.02 + g, yt - g
    for z0, z1 in [(0.101, 0.478), (0.482, 0.917), (1.521, 2.699)]: b(xf, xo, fa, fb, z0, z1, W)
    if flap: b(xf, xo, fa, fb, 0.921, 1.517, W); cm = (fa + fb) / 2; b(xo, xo + 0.015, cm - 0.0985, cm + 0.0985, 0.935, 0.945, AS)   # lift-up flap over the microwave
    y0n, y1n = yf + 0.02, yt                                                                   # oak-lined microwave nook
    xl = xf - 0.02 if flap else xo                                                             # lining sits back behind a closed flap
    b(xt, xl, y0n, y1n, zn0, zn0 + t, OAK); b(xt, xl, y0n, y1n, zn1 - t, zn1, OAK)
    b(xt, xl, y0n, y0n + t, zn0 + t, zn1 - t, OAK); b(xt, xl, y1n - t, y1n, zn0 + t, zn1 - t, OAK)
    if flap:                                                                                   # carcass edge round the opening, as on every other door
        b(xl, xf, y0n, y1n, zn0, zn0 + t, G); b(xl, xf, y0n, y1n, zn1 - t, zn1, G)
        b(xl, xf, y0n, y0n + t, zn0 + t, zn1 - t, G); b(xl, xf, y1n - t, y1n, zn0 + t, zn1 - t, G)
    b(xt, xt + t, y0n + t, y1n - t, zn0 + t, zn1 - t, OAK)
    b(xf, xo, yf + 0.02, yt, 2.70, 3.0, W)
    o = ns['boxes_obj']('V4 Mudroom Bench Unit', B, 'DV2 Kitchen', ['Matt White Joinery', 'Gap Shadow', 'Oak', 'Black Steel', 'Black Glass', 'Appliance Steel'])
    ns['worlduv'](o); me = o.data
    gl = me.uv_layers.get('GrainUV') or me.uv_layers.new(name='GrainUV')
    srcuv = me.uv_layers['UVMap'].data
    for i, l in enumerate(gl.data): l.uv = srcuv[i].uv
    me.uv_layers.active = me.uv_layers['UVMap']
    return o

def build_microwave(ns, cy=4.17, z0=0.937):
    """Freestanding microwave (48.5 x 29 x 39) sitting in the tower nook."""
    BS, BG, AS = 0, 1, 2; w, h, d, xf = 0.485, 0.29, 0.39, 1.745; B = []; b = lambda *a: B.append(a)
    y0, y1 = cy - w / 2, cy + w / 2
    b(xf - d, xf, y0, y1, z0, z0 + h, BS)
    b(xf, xf + 0.005, y0 + 0.006, y1 - 0.115, z0 + 0.012, z0 + h - 0.012, BG)
    b(xf, xf + 0.003, y1 - 0.11, y1 - 0.006, z0 + 0.012, z0 + h - 0.012, BG)
    b(xf + 0.003, xf + 0.013, y1 - 0.073, y1 - 0.043, z0 + 0.10, z0 + 0.13, AS)
    return ns['boxes_obj']('V4 Microwave', B, 'DV2 Kitchen', ['Black Steel', 'Black Glass', 'Appliance Steel'])
