
"""Frameless stair balustrade: laminated glass face-fixed to the side of the flights, landings and slab edges with
pairs of black stand-off pins, and a slim black handrail carried on the glass. No posts, no cap rail.
build() replaces everything; the old post-and-rail balustrade objects are parked in 'Replaced - old balustrade'.
All numbers are metres in the model frame. Flights: 1 = ground to half landing (east half), 2 = half landing to first
floor (west half), 3 = first floor to upper half landing (east), 4 = upper half landing to roof (west)."""
import bpy, bmesh, math
from mathutils import Vector
D = bpy.data
T = 0.0215            # glass thickness (2 x 10 + interlayer)
OFF = 0.030           # gap between the concrete face and the glass (stand-off body)
PIN_R = 0.0225; CAP = 0.012
TOP = 1.00            # glass top above the nosing line on flights
GUARD = 1.05          # glass top above the floor on level edges
RAIL_H = 0.90; RAIL_R = 0.018; RAIL_OFF = 0.060   # handrail above nosing line / radius / off the glass face
XE, XW = 7.39, 6.84   # stair side faces: east flights (1, 3) and west flights (2, 4)
GE = (XE - OFF - T, XE - OFF)      # east glass plane (x0, x1)
GW = (XW + OFF, XW + OFF + T)      # west glass plane
OLD = ['Stair Balustrade', 'FF Stair Balustrade', 'FF Stair Guards', 'V4 Stair Landing Balustrade',
       'Stair Handrails', 'FF Stair Handrails', 'Landing Rail GF', 'Landing Rail FF']
# nosing lines z(y) = z0 + s * (y - y0); soffit = that many metres below the nosing line (measured from the model)
FLIGHTS = {
    1: dict(plane=GE, y0=4.235, z0=0.174, s=0.5790, ya=4.25,  yb=6.99,  soff=0.366, side=XE, first_pin=4.75),
    2: dict(plane=GW, y0=5.245, z0=2.953, s=-0.5790, ya=4.852, yb=6.99, soff=0.353, side=XW, kink=(5.245, 4.852, 3.30 + GUARD)),
    3: dict(plane=GE, y0=4.795, z0=3.483, s=0.6110, ya=4.852, yb=7.192, soff=0.382, side=XE),
    4: dict(plane=GW, y0=7.245, z0=5.133, s=-0.6110, ya=4.852, yb=7.192, soff=0.379, side=XW),
}
RAILS = {1: (4.235, 7.005), 2: (4.90, 7.045), 3: (4.795, 7.195), 4: (4.90, 7.245)}
# level edges: (axis the glass runs along, fixed coord of the concrete edge, which side the glass sits (+1/-1), run from, run to, floor z, glass bottom z, pin rows below floor, panels)
LEVEL = [
    ('x', 7.020, -1, 6.9015, 7.3285, 1.737, 1.567, (0.055, 0.125), 1),   # half landing, edge to the well
    ('x', 7.222, -1, 6.9015, 7.3285, 4.950, 4.750, (0.060, 0.140), 1),   # upper half landing, edge to the well
    ('x', 4.822, +1, 6.9015, 7.3285, 3.300, 3.040, (0.090, 0.190), 1),   # first floor slab edge, end of the well
    ('x', 4.822, +1, 6.9015, 8.3340, 6.600, 6.340, (0.090, 0.190), 2),   # roof slab edge
    ('x', 8.090, +1, 5.8700, 8.3300, 1.737, 1.567, (0.055, 0.125), 2),   # half landing, edge to the glazing
    ('x', 8.090, +1, 5.8700, 8.3300, 4.950, 4.750, (0.060, 0.140), 2),   # upper half landing, edge to the glazing
]

def _box(bm, x0, x1, y0, y1, z0, z1):
    """Glass pane standing in the x-z plane: the two big faces are glass (slot 0), the four thin edges are polished edge (slot 1)."""
    v = [bm.verts.new(p) for p in ((x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1))]
    for n, f in enumerate(((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7))):
        bm.faces.new([v[i] for i in f]).material_index = 0 if n in (2, 4) else 1

def _prism_x(bm, x0, x1, poly):
    """poly = (y, z) points, counter-clockwise seen from +x."""
    a = [bm.verts.new((x1, y, z)) for y, z in poly]; b = [bm.verts.new((x0, y, z)) for y, z in poly]; n = len(poly)
    bm.faces.new(a); bm.faces.new(list(reversed(b)))
    for i in range(n): bm.faces.new((a[i], b[i], b[(i+1) % n], a[(i+1) % n])).material_index = 1     # polished edge

def _cyl(bm, p0, p1, r, seg=20):
    p0, p1 = Vector(p0), Vector(p1); d = (p1 - p0).normalized()
    u = d.orthogonal().normalized(); w = d.cross(u)
    ra = [bm.verts.new(p0 + r * (math.cos(2*math.pi*i/seg) * u + math.sin(2*math.pi*i/seg) * w)) for i in range(seg)]
    rb = [bm.verts.new(p1 + r * (math.cos(2*math.pi*i/seg) * u + math.sin(2*math.pi*i/seg) * w)) for i in range(seg)]
    bm.faces.new(list(reversed(ra))); bm.faces.new(rb)
    for i in range(seg): bm.faces.new((ra[i], ra[(i+1) % seg], rb[(i+1) % seg], rb[i]))

def _obj(name, bm, mat):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = D.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = False
    o = D.objects.get(name)
    if o: old = o.data; o.data = me; D.meshes.remove(old)
    else:
        o = D.objects.new(name, me); D.collections['Stairs'].objects.link(o)
    me.materials.append(D.materials[mat])
    if mat.startswith('Laminated Glass'):
        e = D.materials.get('Glass Polished Edge')
        if not e:
            # exposed edges of the panes: pale green-white, as polished low-iron glass reads; a refractive edge renders black
            e = D.materials.new('Glass Polished Edge'); e.use_nodes = True; b = e.node_tree.nodes['Principled BSDF']
            b.inputs['Base Color'].default_value = (0.80, 0.92, 0.87, 1.0); b.inputs['Roughness'].default_value = 0.25
        me.materials.append(e)
    return o

def build():
    gl, fx, hr = bmesh.new(), bmesh.new(), bmesh.new()   # glass is low-iron so the exposed edges read light, not black
    for k, f in FLIGHTS.items():
        zn = lambda y, f=f: f['z0'] + f['s'] * (y - f['y0'])
        x0, x1 = f['plane']; ya, yb = f['ya'], f['yb']; mid = (ya + yb) / 2
        def top(y, f=f, zn=zn):
            if 'kink' in f and y < f['kink'][0]:
                yk, ye, ze = f['kink']; zk = zn(yk) + TOP
                return zk + (ze - zk) * (yk - y) / (yk - ye)
            return zn(y) + TOP
        bot = lambda y, f=f, zn=zn: max(zn(y) - f['soff'], 0.02)
        for a, b in ((ya, mid - 0.005), (mid + 0.005, yb)):
            ys = sorted({a, b} | ({f['kink'][0]} if 'kink' in f and a < f['kink'][0] < b else set())
                        | ({y for y in (f['y0'] + (0.02 + f['soff'] - f['z0']) / f['s'],) if a < y < b} if k == 1 else set()))
            poly = [(y, bot(y)) for y in ys] + [(y, top(y)) for y in reversed(ys)]
            _prism_x(gl, x0, x1, poly)
            # stand-off pins: a pair near each end of the panel, in the waist of the flight
            for y in (max(a + 0.22, f.get('first_pin', a)), b - 0.22):
                for dz in (0.225, 0.315):
                    z = zn(y) - dz
                    if f['side'] > x1: _cyl(fx, (x0 - CAP, y, z), (f['side'], y, z), PIN_R)
                    else: _cyl(fx, (f['side'], y, z), (x1 + CAP, y, z), PIN_R)
        # handrail on the stair side of the glass, with brackets through the glass
        ra, rb = RAILS[k]; xr = (x1 + RAIL_OFF) if f['side'] > x1 else (x0 - RAIL_OFF)
        _cyl(hr, (xr, ra, zn(ra) + RAIL_H), (xr, rb, zn(rb) + RAIL_H), RAIL_R, 16)
        n = 4
        for i in range(n):
            y = ra + (rb - ra) * (0.12 + 0.76 * i / (n - 1)); z = zn(y) + RAIL_H
            xg = (x0 - 0.006) if f['side'] > x1 else (x1 + 0.006)
            _cyl(hr, (xg, y, z - 0.045), (xr, y, z - 0.045), 0.008, 10); _cyl(hr, (xr, y, z - 0.045), (xr, y, z), 0.008, 10)
            _cyl(hr, (xg, y, z - 0.045), (xg + (0.006 if f['side'] > x1 else -0.006), y, z - 0.045), 0.018, 14)
    for axis, edge, sgn, a, b, floor, zb, rows, npan in LEVEL:
        y0, y1 = (edge + OFF, edge + OFF + T) if sgn > 0 else (edge - OFF - T, edge - OFF)
        w = (b - a - 0.01 * (npan - 1)) / npan
        for i in range(npan):
            p0 = a + i * (w + 0.01); p1 = p0 + w
            _box(gl, p0, p1, y0, y1, zb, floor + GUARD)
            for x in (p0 + min(0.18, w / 4), p1 - min(0.18, w / 4)):
                for dz in rows:
                    if sgn > 0: _cyl(fx, (x, edge, floor - dz), (x, y1 + CAP, floor - dz), PIN_R * 0.9)
                    else: _cyl(fx, (x, y0 - CAP, floor - dz), (x, edge, floor - dz), PIN_R * 0.9)
    g = _obj('V4 Stair Balustrade Glass', gl, 'Laminated Glass Low Iron'); p = _obj('V4 Stair Balustrade Fixings', fx, 'Black Steel'); h = _obj('V4 Stair Handrail', hr, 'Black Steel')
    for me in (p.data, h.data):
        for q in me.polygons: q.use_smooth = len(q.vertices) == 4
    col = D.collections.get('Replaced - old balustrade')
    if not col:
        col = D.collections.new('Replaced - old balustrade'); bpy.context.scene.collection.children.link(col)
    col.hide_render = True; col.hide_viewport = True
    for n in OLD:
        o = D.objects.get(n)
        if o:
            for c in list(o.users_collection): c.objects.unlink(o)
            col.objects.link(o); o.hide_render = True
    return dict(glass=len(g.data.polygons), fixings=len(p.data.polygons), rail=len(h.data.polygons))
