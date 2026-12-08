
"""Window system: every hinged/fixed window in the house is generated from WINDOWS using PROFILE.
Change a number in PROFILE (or a window spec) and run rebuild_all().  Sliding doors are generated from SLIDERS using SLIDE_PROFILE (MU114).
The front door and the stair glazing are NOT part of this system.
Cells: 'F' fixed, 'FS' fixed in a dummy sash (same sightline as an opening pane), 'TT' tilt-and-turn (also used for hinged doors).  rows are bottom-to-top, columns run along +x (N/S walls) or +y (E/W walls).
Sizes are overall, measured to mullion/transom centrelines; None = share what is left equally."""
import bpy, bmesh
from mathutils import Vector
D = bpy.data

PROFILE = dict(
    frame_face=0.056, frame_depth=0.076,   # outer frame: visible face / depth through the wall
    sash_face=0.049,  sash_depth=0.074,    # opening sash
    tee_face=0.056,                        # mullion / transom (T-profile) visible face
    overlap=0.012,                         # ASSUMED: how far the sash laps over the frame (not on the data sheet)
    sash_proud=0.010,                      # ASSUMED: sash stands this far inside of the frame's inner face
    glass_t=0.024, glass_at=0.026,         # double glazed unit thickness / distance behind the outer face
)
FRAME_MAT = 'Anthracite Aluminium'
RETIRED = 'Replaced - old window profiles'

TT = lambda w=None, side='L', hz=None: (w, 'TT', side, hz)
FX = lambda w=None: (w, 'F', None, None)
FS = lambda w=None: (w, 'FS', None, None)   # fixed glass in a dummy sash, so it matches an opening pane
WINDOWS = {
 'Kitchen N':   dict(wall='N', ext=7.89,  a=(1.872, 5.048), z=(1.07, 1.98), glass='Glass',                col='DV2 Windows & Doors', rows=[(None, [FS(), FS(), TT(side='L')])]),
 'WC N':        dict(wall='N', ext=7.0,   a=(8.60, 10.35), z=(1.2, 2.4),  glass='Frosted Reeded Glass', col='DV2 Windows & Doors', rows=[(None, [TT(0.6, 'R'), FX()])]),
 'Office E':    dict(wall='E', ext=14.14, a=(2.23, 3.63),   z=(0.90, 2.40), glass='Glass Reflective Film', col='GF Windows & Doors', rows=[(None, [TT(side='R'), TT(side='L')])]),
 'Guest E':     dict(wall='E', ext=14.14, a=(2.93, 3.63),   z=(4.20, 5.70), glass='Glass Reflective Film', col='FF Windows & Doors', rows=[(None, [TT(side='L')])]),
 'Laundry E':   dict(wall='E', ext=10.51, a=(4.70, 6.10),   z=(4.20, 5.70), glass='Frosted Reeded Glass', col='FF Windows & Doors', rows=[(None, [TT(side='R'), TT(side='L')])]),
 'Walk-in N':   dict(wall='N', ext=7.861, a=(4.052, 5.048), z=(3.40, 6.00), glass='Frosted Reeded Glass', col='FF Windows & Doors', rows=[(1.30, [FX()]), (None, [TT(side='L', hz=4.95)])]),
 'En-suite N':  dict(wall='N', ext=7.86,  a=(1.872, 2.94),  z=(4.675, 6.00), glass='Frosted Reeded Glass', col='FF Windows & Doors', rows=[(None, [TT(side='R', hz=4.95), FS()])]),
 'En-suite W':  dict(wall='W', ext=1.03,  a=(4.70, 5.30),   z=(4.50, 5.70), glass='Frosted Reeded Glass', col='FF Windows & Doors', rows=[(None, [FX()])]),
 'Office garden S': dict(wall='S', ext=0.0, a=(9.05, 10.35), z=(0.0, 2.40), glass='Glass', col='DV2 Windows & Doors', rows=[(None, [TT(0.9, 'R', hz=1.05), FX()])]),
 'Family bath S': dict(wall='S', ext=0.091, a=(8.95, 9.75), z=(3.40, 5.70), glass='Frosted Reeded Glass', col='FF Windows & Doors', rows=[(1.30, [FX()]), (None, [TT(side='L', hz=4.95)])]),
}
# geometry these replace (name prefixes)
OLD = ['V4 Gym Garden Doors', 'DV2 Windows', 'V4 Kitchen Window', 'V4 WC Window', 'V4 East Opt Frame', 'V4 East Opt Glass', 'OF East Window Sash', 'FF East Window Sash',
       'V4 Laundry E Window', 'ES Window Frame', 'ES Window Glass', 'ES Window Handle', 'ES Window Sash', 'V4 Walk-in Window Transom',
       'V4 ES Slot Frame', 'V4 ES Slot Glass', 'V4 ES Slot Sash', 'V4 ES Slot Handle', 'ES West Window',
       'FB Window Frame', 'FB Window Glass', 'FB Window Handle', 'FB Window Sash', 'FB Window Transom']

def _mapper(wall, ext):
    # u along the wall, w = depth from the outside face towards the room, v up
    return {'N': lambda u, w, v: (u, ext - w, v), 'S': lambda u, w, v: (u, ext + w, v),
            'E': lambda u, w, v: (ext - w, u, v), 'W': lambda u, w, v: (ext + w, u, v)}[wall]

def _box(bm, f, u0, u1, w0, w1, v0, v1):
    vs = [bm.verts.new(f(u, w, v)) for u in (u0, u1) for w in (w0, w1) for v in (v0, v1)]
    q = lambda i, j, k: vs[i * 4 + j * 2 + k]
    for c in ((q(0,0,0),q(0,1,0),q(0,1,1),q(0,0,1)),(q(1,0,0),q(1,0,1),q(1,1,1),q(1,1,0)),(q(0,0,0),q(0,0,1),q(1,0,1),q(1,0,0)),
              (q(0,1,0),q(1,1,0),q(1,1,1),q(0,1,1)),(q(0,0,0),q(1,0,0),q(1,1,0),q(0,1,0)),(q(0,0,1),q(0,1,1),q(1,1,1),q(1,0,1))):
        bm.faces.new(c)

def _split(lo, hi, sizes, edge=0.0, tee=0.0):
    """Boundaries for cells; cells with no size share the space so their CLEAR openings come out equal."""
    n = len(sizes); allow = [(edge if i == 0 else tee/2) + (edge if i == n-1 else tee/2) for i in range(n)]
    free = [i for i in range(n) if not sizes[i]]
    clear = (hi - lo - sum(s for s in sizes if s) - sum(allow[i] for i in free)) / len(free) if free else 0
    b = [lo]
    for i in range(n): b.append(b[-1] + (sizes[i] or clear + allow[i]))
    b[-1] = hi
    return b

def _obj(name, bm, mat, col):
    o = D.objects.get(name)
    if o: D.objects.remove(o, do_unlink=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = D.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(D.materials[mat])
    o = D.objects.new(name, me); D.collections[col].objects.link(o); return o

def build(wid):
    s = WINDOWS[wid]; P = PROFILE; f = _mapper(s['wall'], s['ext'])
    a0, a1 = s['a']; z0, z1 = s['z']; ff, fd, tf = P['frame_face'], P['frame_depth'], P['tee_face']
    sf, ov = P['sash_face'], P['overlap']; sw1 = fd + P['sash_proud']; sw0 = sw1 - P['sash_depth']
    g0 = P['glass_at']; g1 = g0 + P['glass_t']
    fr = bmesh.new(); gl = bmesh.new(); info = []
    for b in ((a0, a0+ff, z0, z1), (a1-ff, a1, z0, z1), (a0+ff, a1-ff, z0, z0+ff), (a0+ff, a1-ff, z1-ff, z1)):
        _box(fr, f, b[0], b[1], 0, fd, b[2], b[3])
    rows = s['rows']; zb = _split(z0, z1, [r[0] for r in rows], ff, tf)
    for i, (_, cols) in enumerate(rows):
        vlo = z0 + ff if i == 0 else zb[i] + tf/2
        vhi = z1 - ff if i == len(rows)-1 else zb[i+1] - tf/2
        if i < len(rows)-1: _box(fr, f, a0+ff, a1-ff, 0, fd, zb[i+1]-tf/2, zb[i+1]+tf/2)       # transom
        ub = _split(a0, a1, [c[0] for c in cols], ff, tf)
        for j, (_, kind, side, hz) in enumerate(cols):
            ulo = a0 + ff if j == 0 else ub[j] + tf/2
            uhi = a1 - ff if j == len(cols)-1 else ub[j+1] - tf/2
            if j < len(cols)-1: _box(fr, f, ub[j+1]-tf/2, ub[j+1]+tf/2, 0, fd, vlo, vhi)       # mullion
            if kind == 'F':
                _box(gl, f, ulo, uhi, g0, g1, vlo, vhi); gw, gh = uhi-ulo, vhi-vlo
            else:
                so0, so1, sv0, sv1 = ulo-ov, uhi+ov, vlo-ov, vhi+ov
                for b in ((so0, so0+sf, sv0, sv1), (so1-sf, so1, sv0, sv1), (so0+sf, so1-sf, sv0, sv0+sf), (so0+sf, so1-sf, sv1-sf, sv1)):
                    _box(fr, f, b[0], b[1], sw0, sw1, b[2], b[3])
                _box(gl, f, so0+sf, so1-sf, g0+0.01, g1+0.01, sv0+sf, sv1-sf); gw, gh = so1-so0-2*sf, sv1-sv0-2*sf
                if kind == 'FS':
                    info.append((kind, round(gw*1000), round(gh*1000))); continue
                uc = so0 + sf/2 if side == 'L' else so1 - sf/2
                vc = hz if hz else (sv0+sv1)/2
                _box(fr, f, uc-0.0125, uc+0.0125, sw1, sw1+0.010, vc-0.04, vc+0.04)             # handle rose
                _box(fr, f, uc-0.008, uc+0.008, sw1+0.010, sw1+0.045, vc-0.008, vc+0.008)       # neck
                _box(fr, f, uc-0.009, uc+0.009, sw1+0.030, sw1+0.045, vc-0.125, vc+0.008)       # lever
            info.append((kind, round(gw*1000), round(gh*1000)))
    _obj('WIN ' + wid + ' Frame', fr, FRAME_MAT, s['col']); _obj('WIN ' + wid + ' Glass', gl, s['glass'], s['col'])
    return info

def retire_old():
    rc = D.collections.get(RETIRED) or D.collections.new(RETIRED)
    if rc.name not in [c.name for c in bpy.context.scene.collection.children]: bpy.context.scene.collection.children.link(rc)
    rc.hide_render = True; rc.hide_viewport = True; n = []
    for o in list(D.objects):
        if o.name.startswith('WIN ') or rc in o.users_collection: continue
        if any(o.name.startswith(p) for p in OLD):
            for c in list(o.users_collection): c.objects.unlink(o)
            rc.objects.link(o); o.hide_render = True; n.append(o.name)
    return n

SLIDE_PROFILE = dict(
    rail_face=0.0505, rail_depth=0.112,    # outer frame / track: visible face, depth through the wall
    sash_face=0.078,  sash_depth=0.046,    # panel stiles and rails (lift & slide)
    interlock=0.0446,                      # ASSUMED: meeting stile, the data sheet offers 33 / 44.6 / 92.7
    glass_t=0.024,
)
# two-panel sliders; mover = which panel runs on the inside track and carries the handle ('lo' or 'hi' end of the wall axis)
SLIDERS = {
 'Dining slider S':  dict(wall='S', ext=0.07,  a=(0.95, 3.70),   z=(0.0, 2.4), col='DV2 Windows & Doors', mover='hi'),
 'Living slider S':  dict(wall='S', ext=-0.13, a=(4.70, 8.80),   z=(0.0, 2.4), col='DV2 Windows & Doors', mover='hi'),
 'Office slider S':  dict(wall='S', ext=0.08,  a=(11.10, 13.60), z=(0.0, 2.4), col='DV2 Windows & Doors', mover='lo'),
 'Master slider S':  dict(wall='S', ext=0.785, a=(0.952, 3.702), z=(3.3, 5.7), col='FF Windows & Doors', mover='hi'),
 'Bed 2 slider S':   dict(wall='S', ext=0.09,  a=(4.70, 6.90),  z=(3.3, 5.7), col='FF Windows & Doors', mover='hi'),
 'Guest slider S':   dict(wall='S', ext=0.09,  a=(11.10, 13.60), z=(3.3, 5.7), col='FF Windows & Doors', mover='lo'),
}

def build_slider(sid):
    s = SLIDERS[sid]; P = SLIDE_PROFILE; f = _mapper(s['wall'], s['ext'])
    a0, a1 = s['a']; z0, z1 = s['z']; rf, rd, sf, sd, il = P['rail_face'], P['rail_depth'], P['sash_face'], P['sash_depth'], P['interlock']
    fr = bmesh.new(); gl = bmesh.new()
    for b in ((a0, a0+rf, z0, z1), (a1-rf, a1, z0, z1), (a0+rf, a1-rf, z0, z0+rf), (a0+rf, a1-rf, z1-rf, z1)):
        _box(fr, f, b[0], b[1], 0, rd, b[2], b[3])
    c0, c1 = a0+rf, a1-rf; pw = (c1 - c0 + il) / 2; v0, v1 = z0+rf, z1-rf
    gap = (rd - 2*sd) / 3; tracks = {'out': (gap, gap+sd), 'in': (2*gap+sd, 2*gap+2*sd)}
    panels = {'lo': (c0, c0+pw), 'hi': (c1-pw, c1)}; info = []
    for end, (p0, p1) in panels.items():
        w0, w1 = tracks['in' if end == s['mover'] else 'out']
        meet_lo = (end == 'hi')                      # which stile is the slim interlock
        sl = il if meet_lo else sf; sr = sf if meet_lo else il
        _box(fr, f, p0, p0+sl, w0, w1, v0, v1); _box(fr, f, p1-sr, p1, w0, w1, v0, v1)
        _box(fr, f, p0+sl, p1-sr, w0, w1, v0, v0+sf); _box(fr, f, p0+sl, p1-sr, w0, w1, v1-sf, v1)
        gm = (w0+w1)/2; _box(gl, f, p0+sl, p1-sr, gm-P['glass_t']/2, gm+P['glass_t']/2, v0+sf, v1-sf)
        info.append((end, round((p1-sr-p0-sl)*1000), round((v1-v0-2*sf)*1000)))
        if end == s['mover']:
            uc = p1 - sf/2 if end == 'hi' else p0 + sf/2; vc = z0 + 1.05
            _box(fr, f, uc-0.012, uc+0.012, w1, w1+0.012, vc-0.20, vc+0.20)        # pull handle
    _obj('WIN ' + sid + ' Frame', fr, FRAME_MAT, s['col']); _obj('WIN ' + sid + ' Glass', gl, 'Glass', s['col'])
    return info

def rebuild_all():
    """Regenerate every window; returns visible glass size (mm) per cell."""
    out = {wid: build(wid) for wid in WINDOWS}
    out.update({sid: build_slider(sid) for sid in SLIDERS})
    return out
