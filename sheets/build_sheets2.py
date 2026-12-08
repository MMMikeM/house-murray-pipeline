"""A3 plan sheets (PDF) + DXFs: render underlay, cut walls/columns/joinery, low joinery, stairs, pocket door,
high-level windows and dimensions. Geometry comes from Blender section slices (cut2_*.json, extras.json)."""
import math, os, sys, shutil, json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import house_font  # noqa: F401  pins Inter
from levels import FINISHED_FLOOR
import matplotlib.patheffects as pe
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import FancyArrowPatch, Rectangle, PathPatch, Arc
from matplotlib.path import Path
from PIL import Image, ImageEnhance
from shapely.geometry import Polygon, LineString, box
from shapely.ops import unary_union
import ezdxf
from ezdxf.enums import TextEntityAlignment
import plangeo as P

SRC = os.environ.get('HOUSE_RENDERS', '/mnt/user-data/uploads/Documents/renders')   # the renders folder (set HOUSE_RENDERS on the host)
PREV = f'{SRC}/archive/_previews'
OUT = sys.argv[1] if len(sys.argv) > 1 else 'out'
os.makedirs(OUT, exist_ok=True)

MM = 1 / 25.4
PT = 72 / 25.4
SCALE = 50
X0, X1, Y0, Y1 = -1.45, 15.95, -2.95, 9.35
TRUE_NORTH = 17.7
DATE = '07.12.2026'
REV = 'issue 1'          # first issue: no revision history to carry
INK = '#161616'
ALIGN_C = '#1d6fd6'
WALL_FC, COL_FC = '#8f8f8f', '#111111'
lw = lambda mm: mm * PT
HALO = [pe.withStroke(linewidth=2.2, foreground='white')]

EX = json.load(open(f'{PREV}/extras.json'))
# P12: laundry refitted after extras.json was exported - swap in its current low joinery (fresh export)
EX['ff']['low'] = [o for o in EX['ff']['low'] if not o['name'].startswith('V4 Laundry Fit')] + json.load(open(f'{PREV}/laundry_low.json'))
# P13: office cupboards (full height, so they come from the cut) and shelves changed after export - drop their stale outlines
EX['gf']['low'] = [o for o in EX['gf']['low'] if not o['name'].startswith(('OF Cupboard', 'OF Shelf', 'DV2 Hall Tall Unit'))]
# P12: half-landing edges pulled back 100 mm from the stair glazing (gap for the new balustrade)
for t in EX['treads']:
    if t['name'] == 'Alt Tread Landing':
        t['bb'][4] = min(t['bb'][4], 8.09)
for f in EX['stairs']['FF Stairs']:
    f['xy'] = [[x, min(y, 8.09) if y > 8.15 else y] for x, y in f['xy']]
# issue 1b: treads are drawn riser to riser (the 20-25 mm nosing overlaps gave double lines and put the bottom step 20 mm proud of the stub wall)
for t in EX['treads']:
    n = t['name']
    if 'Tread A' in n or n == 'Alt Tread Landing':
        t['bb'][1] += 0.02
    elif 'Tread B' in n:
        t['bb'][4] -= 0.02
for f in EX['stairs']['FF Stairs']:
    ys = [p[1] for p in f['xy']]; xs = [p[0] for p in f['xy']]
    if max(ys) - min(ys) < 0.4:                       # a tread, not a landing
        lo, hi = min(ys), max(ys)
        if min(xs) > 7.3:
            f['xy'] = [[x, lo + 0.025 if abs(y - lo) < 1e-6 else y] for x, y in f['xy']]
        else:
            f['xy'] = [[x, hi - 0.025 if abs(y - hi) < 1e-6 else y] for x, y in f['xy']]
HIGH_Z = {'V4 ES Slot Frame': 4.675}         # model changed after extras.json was exported (sill aligned with stair transom)
snap = lambda v: round(v * 100) / 100     # all dimensions to the nearest 10 mm

LOW_SKIP = ('Pull', 'Light Strip', 'Under Light', 'Book', 'Shower Shelf', 'Machine Doors', 'Machine Panels', 'Plinth', 'Walk-in')

SHEETS = [
    dict(tag='gf', cut=1.30, no='A-101', title='Ground floor plan', render='V4 Site/Ground floor - plan.jpg',
         sockets=[(12.12, 1.30, 'Recessed floor socket\nunder the desks'), (5.85, 1.80, 'Recessed floor socket\nunder the couch')],
         labels=[('KITCHEN', 4.55, 6.55), ('DINING', 2.92, 3.20), ('LIVING', 6.95, 4.02), ('OFFICE', 11.55, 3.20),
                 ('ENTRANCE', 9.65, 4.90), ('WC', 9.42, 6.55)],
         arrows=[('UP', 7.87, 4.78, 7.87, 6.25)],
         over=[([(10.6, 4.7), (11.8, 4.7), (11.8, 7.655), (8.6, 7.655), (8.6, 7.055)], 'Canopy over', 11.2, 6.6)],
         spot=[('v', [4.7, 5.6], 11.3), ('v', [4.7, 7.055, 7.655], 12.05), ('h', [8.6, 10.6, 11.8], 7.85), ('h', [7.39, 8.35, 8.6], 3.93), ('v', [4.25, 4.45], 8.74), ('v', [5.8, 6.8], 9.72)],
         aligns=[(7.2, 4.25, 8.95, 4.25, 'ALIGN: end of stub wall in line with the face of the bottom riser', 7.99, 3.72, 0),
                 (8.35, 0.12, 8.35, 5.2, 'ALIGN: front of media wall in line with the column faces', 8.27, 2.0, 90)],
         # facade chains: (axis, samples[(fixed, from, to)], dim line position, extension origin)
         chains=[('h', [(0.125, 0.0, 14.2)], -0.75),
                 ('v', [(0.125, 0.0, 4.7), (1.075, 4.7, 7.95)], -0.75),
                 ('h', [(7.825, 0.95, 5.6), (8.25, 5.6, 8.6), (7.0, 8.6, 10.6)], 8.9),
                 ('h', [(4.575, 10.6, 14.2)], 5.3),
                 ('v', [(14.075, 0.0, 4.7)], 14.95)],
         overall=[('h', 0.0, 14.2, -1.35), ('v', 0.0, 8.3, 15.55)],
         rooms=[('h', 2.0, 11.6), ('v', 13.75, 2.6), ('h', 6.05, 9.4), ('v', 8.64, 6.2), ('h', 6.05, 3.0),
                ('h', 2.2, 4.4), ('v', 0.6, 2.0), ('h', 4.62, 9.6)],
         # hinged doors: hinge, closed tip, open tip (90 deg). Hinge sides from the model's leaves/handles.
         doors=[((10.60, 4.305), (10.60, 3.505), (11.40, 4.305)),      # office, opens fully: cupboards start at 11.51
                ((0.15, 2.797), (0.15, 3.733), (1.086, 2.797)),        # back door, in
                ((10.45, 5.568), (10.45, 4.732), (9.614, 5.568)),      # front door, in (900 opening)
                ((9.10, 0.086), (9.93, 0.086), (9.10, 0.916))],        # office garden door, 900 leaf + 400 fixed, in
         drop=[(9.04, -0.01, 9.99, 0.11)],                             # closed door sash (merges with jamb + mullion in the slice)
         add=[(9.05, 0.0, 9.106, 0.076), (9.922, 0.0, 9.978, 0.076)],  # ... so put the jamb and mullion back
         dashes=[(10.47, 0.55, 10.47, 3.25, 'Curtain, recessed ceiling track', 'v'), (13.84, 2.08, 13.84, 3.82, 'Curtain', 'v')],
         door_labels=[0],
         cabinets=[(8.45, 5.92, 8.6, 6.71)],
         # the underlay render shows these doors closed: white out the opening so only the drawn swing reads
         mask=[(10.35, 3.475, 10.6, 4.325), (0.0, 2.812, 0.25, 3.748), (10.35, 4.732, 10.6, 5.638), (9.10, 0.0, 9.93, 0.25)]),
    dict(tag='ff', cut=4.612, no='A-102', title='First floor plan', render='V4 Site/First floor - plan.jpg',
         labels=[('MASTER BEDROOM', 2.05, 1.30), ('EN-SUITE', 2.60, 6.95), ('WALK-IN', 4.55, 5.60),
                 ('LANDING', 7.10, 3.95), ('LAUNDRY', 9.45, 5.20), ("KIDS' ROOM", 6.30, 2.55),
                 ('BATHROOM', 9.30, 2.75), ('GUEST ROOM', 11.75, 3.10)],
         arrows=[('UP', 7.87, 4.95, 7.87, 6.55), ('DN', 6.35, 4.95, 6.35, 6.55)],
         chains=[('h', [(0.125, 0.0, 14.2)], -2.0),
                 ('v', [(0.125, -1.455, 4.7), (1.075, 4.7, 7.95)], -0.75),
                 ('h', [(7.82, 0.95, 5.6), (8.25, 5.6, 8.6), (6.93, 8.6, 10.6)], 8.9),
                 ('h', [(4.575, 10.6, 14.2)], 5.3),
                 ('v', [(14.075, -1.455, 4.7)], 14.95),
                 ('v', [(10.475, 4.45, 7.055)], 11.3),
                 ('h', [(0.82, 0.0, 3.952)], 0.42)],
         overall=[('h', 0.0, 14.2, -2.6), ('v', 0.0, 8.3, 15.55)],
         rooms=[('h', 1.75, 2.0), ('v', 0.6, 1.5), ('h', 5.45, 2.2), ('v', 2.95, 5.4), ('h', 6.65, 4.55),
                ('v', 3.97, 6.4), ('h', 1.95, 5.2), ('v', 4.2, 1.0), ('h', 1.25, 9.4), ('v', 10.0, 2.0),
                ('h', 2.05, 12.4), ('v', 11.05, 1.6), ('h', 5.95, 9.4), ('v', 8.95, 5.7), ('v', 10.3, 3.9)],
         future=[(0.25, 0.0, 3.7, 0.25, 'Provision to move sliding door here in the future')],
         doors=[((5.75, 3.47), (5.75, 4.36), (4.86, 3.47)),            # master suite lobby
                ((8.012, 3.248), (7.134, 3.248), (8.012, 2.37)),       # kids' room
                ((3.25, 6.523), (3.25, 5.723), (2.45, 6.523)),         # en-suite: hinged north, opens into the en-suite
                ((10.33, 4.55), (9.45, 4.55), (10.33, 5.43)),          # laundry, hinged on the east jamb, opening 9.45-10.35
                ((10.95, 4.36), (10.95, 3.47), (11.84, 4.36)),         # guest room: hinged on the north jamb, leaf parks against the lobby wall
                ((8.743, 3.248), (9.621, 3.248), (8.743, 2.37))],      # family bathroom (leaf is hidden in the model)
         door_labels=[0, 1, 2, 3, 4, 5],
         cabinets=[(1.2, 5.943, 1.35, 6.783), (1.2, 6.843, 1.35, 7.683), (8.26, 1.21, 8.41, 2.11)],   # mirror cabinets: the cut render shows their insides black
         drop=[(10.30, 4.55, 10.36, 5.43), (4.86, 3.45, 5.75, 3.49), (4.954, 4.55, 4.994, 5.43),
               (7.992, 2.37, 8.032, 3.248), (10.95, 3.45, 11.84, 3.49)],
         add=[]),
]


# ------------------------------------------------------------------ geometry
def footprint(faces):
    ps = []
    for f in faces:
        if len(f) < 3:
            continue
        p = Polygon(f)
        if not p.is_valid:
            p = p.buffer(0)
        if p.area > 1e-7:
            ps.append(p.buffer(0.003))
    if not ps:
        return None
    return unary_union(ps).buffer(-0.003)


def joinery_units(geoms):
    u = unary_union([g.buffer(0.004) for g in geoms]).buffer(-0.004)
    return [Polygon(p.exterior) for p in P.polys_of(u) if p.area >= 2e-4]


def _rect_cross(b):
    x0, y0, x1, y1 = b
    if min(x1 - x0, y1 - y0) < 0.25:
        return []
    return [((x0, y0), (x1, y1)), ((x0, y1), (x1, y0))]


def cross_of(p):
    """Diagonals for a full-height unit. An L or stepped run (units meeting in a corner) gets one cross per box."""
    r = p.minimum_rotated_rectangle
    if p.area >= 0.92 * r.area:
        c = list(r.exterior.coords)[:4]
        if min(math.dist(c[0], c[1]), math.dist(c[1], c[2])) < 0.25:
            return None
        return [(c[0], c[2]), (c[1], c[3])]
    bx0, by0, bx1, by1 = p.bounds
    if p.area >= 0.85 * (bx1 - bx0) * (by1 - by0) and min(bx1 - bx0, by1 - by0) >= 0.25:
        return [((bx0, by0), (bx1, by1)), ((bx0, by1), (bx1, by0))]      # near enough a rectangle: one cross
    q = p.simplify(0.03)
    xs = sorted({round(x / 0.02) * 0.02 for x, y in q.exterior.coords})
    strips = []
    for xa, xb in zip(xs[:-1], xs[1:]):
        if xb - xa < 0.05:
            continue
        s_ = q.intersection(box(xa + 0.03, q.bounds[1] - 1, xb - 0.03, q.bounds[3] + 1))   # sample inside the strip, clear of sloped corners
        if s_.is_empty:
            continue
        b = (xa, s_.bounds[1], xb, s_.bounds[3])
        if strips and abs(strips[-1][1] - b[1]) < 0.04 and abs(strips[-1][3] - b[3]) < 0.04 and abs(strips[-1][2] - b[0]) < 0.05:
            strips[-1] = (strips[-1][0], strips[-1][1], b[2], strips[-1][3])
        else:
            strips.append(b)
    out = [l for b in strips for l in _rect_cross(b)]
    return out or None


def stair_treads(sheet):
    """(polygon, z) for every tread/landing top on this floor's stairs."""
    out = []
    if sheet['tag'] == 'gf':
        for t in EX['treads']:
            b = t['bb']
            out.append((box(b[0], b[1], b[3], b[4]), b[5]))
    else:
        for f in EX['stairs']['FF Stairs']:
            p = Polygon(f['xy'])
            if p.area > 0.02:
                out.append((p, f['z']))
        for t in EX['treads']:                     # GF flight B, seen down the stairwell
            b = t['bb']
            if 'Tread B' in t['name']:
                out.append((box(b[0], b[1], b[3], b[4]), b[5]))
    return out


def prepare(sheet):
    tag, cut = sheet['tag'], sheet['cut']
    d, G, N, L = P.load(f'{PREV}/cut2_{tag}.json')
    cols = unary_union(G['COLUMN'])
    walls = unary_union([w_.buffer(0.003) for w_ in G['WALL']]).buffer(-0.003).difference(cols)   # 1-3 mm gaps between wall objects are not joints
    if tag == 'ff':
        walls = walls.difference(box(3.24, 5.723, 3.36, 6.523))   # en-suite doorway (800): cut by a modifier in the model, so the slice misses it
    units = joinery_units(G['JOINERY'])
    jl = L['JOINERY'] + L['OTHER']
    fp = os.path.join(os.path.dirname(os.path.abspath(__file__)), f'footprints_{tag}.json')
    if os.path.exists(fp):
        extra = [Polygon(c) for c in json.load(open(fp))]
        extra = [e for e in extra if not any(e.intersection(u).area > 0.5 * e.area for u in units)]   # the cut already draws these: no second cross
        units += extra
        units = [box(*u_.bounds) if (u_.area < 0.5 * box(*u_.bounds).area and box(*u_.bounds).area > 0.2) else u_ for u_ in units]   # open-fronted run cut as a thin comb: use its outline
        _k = []
        for u_ in sorted(units, key=lambda q: -box(*q.bounds).area):
            if not any(box(*u_.bounds).intersection(box(*k_.bounds)).area > 0.5 * box(*u_.bounds).area for k_ in _k):
                _k.append(u_)
        units = _k
        zone = unary_union(extra).buffer(0.02) if extra else Polygon()
        jl = [l for l in jl if not zone.contains(l)]
    # low joinery (vanities, base runs, island ...) as outlines
    low = []
    for o in EX[tag]['low']:
        if any(w in o['name'] for w in LOW_SKIP):
            continue
        g = footprint(o['faces'])
        if g is not None:
            low += [Polygon(p.exterior) for p in P.polys_of(g) if p.area > 2e-4]
    low_u = unary_union([p.buffer(0.002) for p in low]).buffer(-0.002)
    low = [Polygon(p.exterior) for p in P.polys_of(low_u)]
    other = [Polygon(p.exterior) for g in G['OTHER'] for p in P.polys_of(g)]
    stair_cut = [Polygon(p.exterior) for n, g in zip(N['STAIR'], G['STAIR']) if n in ('Stairs', 'FF Stairs') for p in P.polys_of(g)]
    stair_bal = [p for n, g in zip(N['STAIR'], G['STAIR']) if n not in ('Stairs', 'FF Stairs') for p in P.polys_of(g)]
    drops = [box(*b).buffer(0.01) for b in sheet.get('drop', [])]
    openings = [p for n, g in zip(N['OPENING'], G['OPENING']) if 'Pocket Door Leaf' not in n for p in P.polys_of(g)
                if not any(db.contains(p) for db in drops)] + [box(*b) for b in sheet.get('add', [])]
    high = []
    if tag == 'ff':
        # en-suite north window (WINDOWS 'En-suite N' in the model): 1.872-2.94, sill 4.675; sill is printed above the finished floor
        high.append((box(1.872, 7.70, 2.94, 7.95), 4.675 - FINISHED_FLOOR['FF']))
    pocket = None
    if tag == 'gf':
        fr, lf = EX['pocket']['V4 WC Pocket Door'], EX['pocket']['V4 WC Pocket Door Leaf']
        pocket = dict(cavity=box(lf[0] - 0.01, lf[1] - 0.012, fr[0], lf[4] + 0.012),
                      leaf_closed=box(fr[0], lf[1], fr[3], lf[4]), opening=(fr[0], fr[3]))
    solids = unary_union([walls, cols])
    return dict(walls=walls, cols=cols, units=units, low=low, other=other, stair_cut=stair_cut, stair_bal=stair_bal,
                openings=openings, jlines=jl, high=high, pocket=pocket, treads=stair_treads(sheet), solids=solids)


# ------------------------------------------------------------------ dimensions
def breakpoints(solids, axis, samples):
    pts = []
    for fixed, a, b in samples:
        line = LineString([(a, fixed), (b, fixed)]) if axis == 'h' else LineString([(fixed, a), (fixed, b)])
        inter = line.intersection(solids)
        segs = getattr(inter, 'geoms', [inter])
        pts += [snap(a), snap(b)]
        for s in segs:
            if s.is_empty or s.geom_type != 'LineString':
                continue
            for x, y in s.coords:
                v = x if axis == 'h' else y
                if a - 1e-6 <= v <= b + 1e-6:
                    pts.append(snap(v))
    pts = sorted(pts)
    clean = []
    for v in pts:
        if not clean or v - clean[-1] > 0.012:
            clean.append(v)
    return clean


def clear_span(solids, axis, at, through, raw=False):
    """Wall-to-wall clear distance along a line through `through` (rays stop at walls/columns)."""
    big = 25
    line = LineString([(through - big, at), (through + big, at)]) if axis == 'h' else LineString([(at, through - big), (at, through + big)])
    inter = line.intersection(solids)
    lo, hi = -1e9, 1e9
    for s in getattr(inter, 'geoms', [inter]):
        if s.is_empty:
            continue
        vals = [(x if axis == 'h' else y) for x, y in s.coords]
        smin, smax = min(vals), max(vals)
        if smax <= through:
            lo = max(lo, smax)
        elif smin >= through:
            hi = min(hi, smin)
    if lo < -1e8 or hi > 1e8 or hi - lo > 12:
        return None
    return (lo, hi) if raw else (snap(lo), snap(hi))


# stair flights are labelled at the intended 1 000 width (model flights are 960 / 987; plan only)
STAIR_SPANS = [(7.39, 8.35), (5.853, 6.84)]
is_stair = lambda u, v: any(abs(u - a) < 0.01 and abs(v - b) < 0.01 for a, b in STAIR_SPANS)
dim_txt = lambda u, v, n: '1000' if is_stair(u, v) else str(n)


def mpl_dim(ax, axis, pts, pos, origin=None, size=5.4, ext=True, origins=None):
    """Chain dimension: ticks, extension lines (from `origin` side), mm text above the line."""
    t = 0.07
    a0, a1 = pts[0], pts[-1]
    if axis == 'h':
        ax.plot([a0, a1], [pos, pos], color=INK, lw=lw(0.18), zorder=7)
    else:
        ax.plot([pos, pos], [a0, a1], color=INK, lw=lw(0.18), zorder=7)
    for i, v in enumerate(pts):
        o = origins[i] if origins else origin
        if axis == 'h':
            ax.plot([v - t, v + t], [pos - t, pos + t], color=INK, lw=lw(0.35), zorder=7)
            if ext and o is not None:
                s = 1 if pos > o else -1
                ax.plot([v, v], [o + s * 0.15, pos + s * 0.12], color=INK, lw=lw(0.13), zorder=7)
        else:
            ax.plot([pos - t, pos + t], [v - t, v + t], color=INK, lw=lw(0.35), zorder=7)
            if ext and o is not None:
                s = 1 if pos > o else -1
                ax.plot([o + s * 0.15, pos + s * 0.12], [v, v], color=INK, lw=lw(0.13), zorder=7)
    for i, (u, v) in enumerate(zip(pts[:-1], pts[1:])):
        n = round((v - u) * 1000)
        if n < 15:
            continue
        mid = (u + v) / 2
        short = (v - u) < 0.42
        off = 0.09 + (0.17 if short and i % 2 else 0)
        if axis == 'h':
            ax.text(mid, pos + off, dim_txt(u, v, n), ha='center', va='bottom', fontsize=size, color=INK, zorder=8, path_effects=HALO)
        else:
            ax.text(pos - off, mid, dim_txt(u, v, n), ha='right' if False else 'center', va='center', rotation=90, fontsize=size,
                    color=INK, zorder=8, path_effects=HALO, transform=ax.transData)


def chain_origins(samples, pts, pos):
    out = []
    for v in pts:
        cand = [f for f, a, b in samples if a - 1e-6 <= v <= b + 1e-6] or [s[0] for s in samples]
        out.append(min(cand, key=lambda f: abs(f - pos)))
    return out


def door_opening(solids, h, c, o):
    """Structural opening width (mm) for a hinged door: clear gap in the wall along the closed-leaf line."""
    r = math.dist(h, o)
    nx, ny = (o[0] - h[0]) / r, (o[1] - h[1]) / r
    axis = 'v' if abs(c[1] - h[1]) > abs(c[0] - h[0]) else 'h'
    mid = ((h[0] + c[0]) / 2, (h[1] + c[1]) / 2)
    best = None
    for k in (-0.2, -0.15, -0.1, -0.05, 0.0, 0.05, 0.1):
        px_, py_ = mid[0] + nx * k, mid[1] + ny * k
        sp = clear_span(solids, axis, px_ if axis == 'v' else py_, py_ if axis == 'v' else px_, raw=True)
        if sp and 0.6 <= sp[1] - sp[0] <= 1.6 and (best is None or sp[1] - sp[0] < best):
            best = sp[1] - sp[0]
    return round(best * 100) * 10 if best else None


# ------------------------------------------------------------------ drawing
def door_arc(h, c, o):
    """Start/end angles (deg, anticlockwise) of the swing arc between the closed and open leaf tips."""
    ac = math.degrees(math.atan2(c[1] - h[1], c[0] - h[0]))
    ao = math.degrees(math.atan2(o[1] - h[1], o[0] - h[0]))
    d = (ao - ac + 180) % 360 - 180
    return (ac, ac + d) if d > 0 else (ao, ao - d)


def poly_patch(p, **kw):
    verts, codes = [], []
    for ring in [p.exterior] + list(p.interiors):
        cs = list(ring.coords)
        verts += cs
        codes += [Path.MOVETO] + [Path.LINETO] * (len(cs) - 2) + [Path.CLOSEPOLY]
    return PathPatch(Path(verts, codes), **kw)


def draw_stairs(ax, sheet, g):
    cut = sheet['cut']
    for p in g['stair_cut']:
        ax.add_patch(poly_patch(p, fc=WALL_FC, ec=INK, lw=lw(0.25), zorder=2.9))     # concrete flight where the plan plane cuts it
    for p, z in g['treads']:
        below = z < cut
        ax.add_patch(poly_patch(p, fc='none', ec=INK, lw=lw(0.18 if below else 0.13), ls='-' if below else (0, (3, 2)), zorder=2.7))
    for p in g['stair_bal']:
        ax.add_patch(poly_patch(p, fc='none', ec=INK, lw=lw(0.13), zorder=2.7))
    # break line where the flight passes through the section plane
    flights = {'gf': (7.39, 8.35), 'ff': (7.39, 8.35)}
    xa, xb = flights[sheet['tag']]
    zs = sorted([(z, p) for p, z in g['treads'] if p.bounds[0] > 7.3 and p.bounds[2] < 8.45], key=lambda t: t[0])
    yb = None
    for (z0, p0), (z1, p1) in zip(zs, zs[1:]):
        if z0 < cut <= z1:
            yb = (p0.bounds[3] + p1.bounds[1]) / 2
    if yb is not None:
        ax.plot([xa, xa + 0.38, xa + 0.48, xa + 0.58, xb], [yb - 0.12, yb - 0.12, yb + 0.1, yb - 0.3, yb + 0.12],
                color=INK, lw=lw(0.25), zorder=2.8)


def draw_sheet(pdf, sheet, g):
    W, H = 420, 297
    fig = plt.figure(figsize=(W * MM, H * MM))
    TB = 32                                     # title strip height
    dw, dh = (X1 - X0) * 1000 / SCALE, (Y1 - Y0) * 1000 / SCALE
    left = (W - dw) / 2
    bottom = 8 + TB + ((H - 16 - TB) - dh) / 2
    ax = fig.add_axes([left / W, bottom / H, dw / W, dh / H])
    ax.set_xlim(X0, X1); ax.set_ylim(Y0, Y1); ax.set_aspect('equal'); ax.axis('off')
    im = ImageEnhance.Brightness(Image.open(f"{SRC}/{sheet['render']}")).enhance(1.04)
    ax.imshow(im, extent=P.EXTENT, interpolation='none', zorder=0, alpha=0.7)   # render faded 30% so the linework reads first
    for b in sheet.get('mask', []):
        ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], fc='white', ec='none', zorder=1.5))
    # low joinery outlines, then cut solids on top
    for p in g['low']:
        ax.add_patch(poly_patch(p, fc='none', ec=INK, lw=lw(0.18), zorder=1.8))
    for p in g['other']:
        ax.add_patch(poly_patch(p, fc='white', ec=INK, lw=lw(0.18), zorder=2))
    for p in g['units']:
        ax.add_patch(poly_patch(p, fc='white', ec=INK, lw=lw(0.25), zorder=2))
        cr = cross_of(p)
        if cr:
            for a, b in cr:
                ax.plot([a[0], b[0]], [a[1], b[1]], color='#555', lw=lw(0.13), zorder=2.1)
    for l in g['jlines']:
        xs, ys = l.xy
        ax.plot(xs, ys, color=INK, lw=lw(0.18), zorder=2.2)
    for b in sheet.get('cabinets', []):
        ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], fc='white', ec=INK, lw=lw(0.18), zorder=2.3))
    for p in g['openings']:
        ax.add_patch(poly_patch(p, fc='white', ec=INK, lw=lw(0.13), zorder=2.5))
    draw_stairs(ax, sheet, g)
    for p in P.polys_of(g['walls']):
        ax.add_patch(poly_patch(p, fc=WALL_FC, ec=INK, lw=lw(0.35), zorder=3))
    for p in P.polys_of(g['cols']):
        ax.add_patch(poly_patch(p, fc=COL_FC, ec=INK, lw=lw(0.35), zorder=4))
    # high-level windows (above the cut): dashed
    for p, sill in g['high']:
        ax.add_patch(poly_patch(p, fc='white', ec=INK, lw=lw(0.18), ls=(0, (3, 2)), zorder=4.5))
        x, y = p.centroid.x, p.bounds[1] - 0.12
        ax.text(x, y, f'High-level window\nsill +{round(sill * 100) * 10} above floor', ha='center', va='top',
                fontsize=4.8, color=INK, zorder=8, path_effects=HALO)
    # pocket door: pocket dashed inside the wall, leaf drawn closed across the opening
    pk = g['pocket']
    if pk:
        ax.add_patch(poly_patch(pk['cavity'], fc='white', ec=INK, lw=lw(0.18), ls=(0, (3, 2)), zorder=4.5))
        ax.add_patch(poly_patch(pk['leaf_closed'], fc='white', ec=INK, lw=lw(0.25), zorder=4.5))
        a, b = pk['opening']
        y = pk['leaf_closed'].bounds[1] - 0.05
        ax.annotate('', xy=(pk['cavity'].bounds[0] + 0.15, y), xytext=(b - 0.1, y), zorder=6,
                    arrowprops=dict(arrowstyle='-|>', lw=lw(0.18), color=INK, mutation_scale=5, ls=(0, (3, 2))))
        ax.text((a + b) / 2, y - 0.1, f'Pocket door {round((b - a) * 100) * 10}', ha='center', va='top', fontsize=4.8, color=INK, zorder=8, path_effects=HALO)
    # hinged door swings: leaf drawn open at 90 deg, thin arc back to the closed position
    for h, c, o in sheet.get('doors', []):
        r = math.dist(h, o)
        ux, uy = (o[0] - h[0]) / r, (o[1] - h[1]) / r
        t = 0.02
        leaf = Polygon([(h[0] - uy * t, h[1] + ux * t), (o[0] - uy * t, o[1] + ux * t), (o[0] + uy * t, o[1] - ux * t), (h[0] + uy * t, h[1] - ux * t)])
        ax.add_patch(poly_patch(leaf, fc='white', ec=INK, lw=lw(0.25), zorder=5))
        t1, t2 = door_arc(h, c, o)
        ax.add_patch(Arc(h, 2 * r, 2 * r, theta1=t1, theta2=t2, color=INK, lw=lw(0.13), zorder=5))
    for i in sheet.get('door_labels', []):
        h, c, o = sheet['doors'][i]
        w = door_opening(g['solids'], h, c, o)
        if w:
            r = math.dist(h, o)
            ux, uy = (o[0] - h[0]) / r, (o[1] - h[1]) / r
            cx, cy = (c[0] - h[0]) / math.dist(h, c), (c[1] - h[1]) / math.dist(h, c)
            px_, py_ = h[0] + ux * r * 0.5 - cx * 0.11, h[1] + uy * r * 0.5 - cy * 0.11
            ax.text(px_, py_, f'door {w}', ha='center', va='center', rotation=90 if abs(uy) > abs(ux) else 0, fontsize=4.6,
                    color=INK, zorder=8, path_effects=HALO)
    for xa, ya, xb, yb, lab, o in sheet.get('dashes', []):
        ax.plot([xa, xb], [ya, yb], color=INK, lw=lw(0.25), ls=(0, (4, 2)), zorder=5)
        ax.text(xa - 0.08, (ya + yb) / 2, lab, ha='right', va='center', rotation=90, fontsize=4.8, color=INK, zorder=8, path_effects=HALO)
    for pts, lab, tx, ty in sheet.get('over', []):
        ax.plot([p[0] for p in pts], [p[1] for p in pts], color=INK, lw=lw(0.25), ls=(0, (5, 2)), zorder=7.4)
        ax.text(tx, ty, lab, ha='center', va='center', fontsize=4.8, color=INK, zorder=9, path_effects=HALO)
    for x0, y0, x1, y1, lab in sheet.get('future', []):
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc='none', ec='#1d6fd6', lw=lw(0.35), ls=(0, (2, 2)), zorder=7.5))
        ax.text((x0 + x1) / 2, y0 - 0.1, lab, ha='center', va='top', fontsize=4.8, color='#1d6fd6', weight='bold', zorder=9, linespacing=1.3,
                bbox=dict(boxstyle='round,pad=0.2', fc='white', ec='#1d6fd6', lw=lw(0.18), alpha=0.95))
    # recessed floor sockets under furniture
    from matplotlib.patches import Circle
    for sx, sy, lab in sheet.get('sockets', []):
        ax.add_patch(Circle((sx, sy), 0.07, fc='white', ec='#1d6fd6', lw=lw(0.35), zorder=8))
        ax.plot([sx - 0.05, sx + 0.05], [sy - 0.05, sy + 0.05], color='#1d6fd6', lw=lw(0.3), zorder=8.1)
        ax.plot([sx - 0.05, sx + 0.05], [sy + 0.05, sy - 0.05], color='#1d6fd6', lw=lw(0.3), zorder=8.1)
        ax.text(sx, sy - 0.13, lab, ha='center', va='top', fontsize=4.8, color='#1d6fd6', weight='bold', zorder=9, linespacing=1.3,
                bbox=dict(boxstyle='round,pad=0.2', fc='white', ec='#1d6fd6', lw=lw(0.18), alpha=0.95))
    # alignments: two faces that must finish in one line
    for xa, ya, xb, yb, lab, tx, ty, rot in sheet.get('aligns', []):
        ax.plot([xa, xb], [ya, yb], color=ALIGN_C, lw=lw(0.3), ls=(0, (8, 2, 1.5, 2)), zorder=7.5)
        ax.text(tx, ty, lab, ha='center', va='center', rotation=rot, fontsize=4.8, color=ALIGN_C, weight='bold', zorder=9,
                bbox=dict(boxstyle='round,pad=0.2', fc='white', ec=ALIGN_C, lw=lw(0.18), alpha=0.95))
    # labels and stair arrows
    for name, x, y in sheet['labels']:
        ax.text(x, y, name, ha='center', va='center', fontsize=6.5, weight='bold', zorder=9,
                bbox=dict(boxstyle='round,pad=0.25', fc='white', ec='none', alpha=0.9))
    for t, xa, ya, xb, yb in sheet['arrows']:
        ax.annotate('', xy=(xb, yb), xytext=(xa, ya), zorder=6,
                    arrowprops=dict(arrowstyle='-|>', lw=lw(0.25), color=INK, mutation_scale=7))
        ax.text(xa, ya - 0.18, t, ha='center', va='top', fontsize=6, weight='bold', zorder=9,
                bbox=dict(boxstyle='round,pad=0.2', fc='white', ec='none', alpha=0.9))
    # dimensions
    dims = []
    for axis, samples, pos in sheet['chains']:
        pts = breakpoints(g['solids'], axis, samples)
        mpl_dim(ax, axis, pts, pos, origins=chain_origins(samples, pts, pos))
        dims.append((axis, pts, pos))
    for axis, a, b, pos in sheet['overall']:
        mpl_dim(ax, axis, [a, b], pos, origin=None, size=6.2)
        dims.append((axis, [a, b], pos))
    rdims = []
    for axis, at, through in sheet['rooms']:
        sp = clear_span(g['solids'], axis, at, through)
        if sp:
            mpl_dim(ax, axis, list(sp), at, ext=False, size=5.0)
            rdims.append((axis, list(sp), at))
    for axis, pts, pos in sheet.get('spot', []):
        mpl_dim(ax, axis, pts, pos, ext=False, size=4.8)
        dims.append((axis, pts, pos))
    g['dims'], g['rdims'] = dims, rdims
    # frame + title strip
    fig.add_artist(Rectangle((8 / W, 8 / H), (W - 16) / W, (H - 16) / H, fill=False, lw=lw(0.5), transform=fig.transFigure))
    fig.add_artist(Rectangle((8 / W, 8 / H), (W - 16) / W, TB / H, fill=False, lw=lw(0.35), transform=fig.transFigure))
    for xm in (120, 205, 330):
        fig.add_artist(plt.Line2D([xm / W, xm / W], [8 / H, (8 + TB) / H], lw=lw(0.25), color='black', transform=fig.transFigure))
    T = lambda x, y, s, size, w='normal', **k: fig.text(x / W, y / H, s, fontsize=size, weight=w, va='top', **k)
    T(12, 8 + TB - 4, 'House Murray', 11, 'bold')
    T(12, 8 + TB - 10, 'Geroskipou, Paphos', 7.5)
    T(12, 8 + TB - 17, sheet['title'], 12, 'bold')
    T(12, 8 + TB - 24, f"Sheet {sheet['no']}   First issue   Scale 1:{SCALE} at A3   {DATE}", 7)
    # legend
    lx, ly = 124, 8 + TB - 4
    leg = [('solid', WALL_FC, 'Wall, stair flight (cut)'), ('solid', COL_FC, 'RC column (structural)'),
           ('cross', 'white', 'Built-in joinery, full height (cut)'), ('outline', 'none', 'Joinery below the cut (vanities, base units)'),
           ('dash', 'none', 'Above the cut / hidden')]
    for i, (kind, fc, lab) in enumerate(leg):
        y = ly - 3.4 - i * 5.2
        r = Rectangle((lx / W, y / H), 8 / W, 3.2 / H, fc=fc if fc != 'none' else 'none', ec='black', lw=lw(0.25),
                      ls=(0, (3, 2)) if kind == 'dash' else '-', transform=fig.transFigure)
        fig.add_artist(r)
        if kind == 'cross':
            for (xa, ya, xb, yb) in ((lx, y, lx + 8, y + 3.2), (lx, y + 3.2, lx + 8, y)):
                fig.add_artist(plt.Line2D([xa / W, xb / W], [ya / H, yb / H], lw=lw(0.13), color='#555', transform=fig.transFigure))
        fig.text((lx + 10) / W, (y + 1.6) / H, lab, fontsize=6, va='center')
    notes = ['Plan cut 1.30 m above finished floor.',
             'Door labels give the structural opening width.',
             'Room dimensions are design intent. Columns and beams are as built and govern where the two differ.',
             'Blue dash-dot line marked ALIGN: the two faces finish in one line, set out from the cast element.',
             'Blue crossed circle: recessed floor socket (plug point) under furniture. We will confirm the exact position with you before the screed.',
             'Background is a rendered view of the model, for intent only.']
    for i, n in enumerate(notes):
        T(209, 8 + TB - 3.0 - i * 3.95, n, 5.6)
    # north arrow + scale bar
    nx, ny = 350, 8 + TB / 2
    a = math.radians(TRUE_NORTH); dx, dy = -math.sin(a), math.cos(a); Ln = 16
    fig.add_artist(FancyArrowPatch(((nx - dx * Ln / 2) / W, (ny - dy * Ln / 2) / H), ((nx + dx * Ln / 2) / W, (ny + dy * Ln / 2) / H),
                                   transform=fig.transFigure, arrowstyle='-|>', mutation_scale=12, lw=lw(0.5), color='black'))
    fig.text((nx + dx * (Ln / 2 + 3.5)) / W, (ny + dy * (Ln / 2 + 3.5)) / H, 'N', ha='center', va='center', fontsize=9, weight='bold')
    sx, sy = 365, 8 + TB / 2 - 1
    seg = 500 / SCALE
    for i in range(4):
        fig.add_artist(Rectangle(((sx + i * seg) / W, sy / H), seg / W, 2 / H, fc='black' if i % 2 == 0 else 'white',
                                 ec='black', lw=lw(0.2), transform=fig.transFigure))
    for i in (0, 1, 2):
        fig.text((sx + i * 1000 / SCALE) / W, (sy - 1.5) / H, f'{i}', ha='center', va='top', fontsize=6)
    fig.text((sx + 2 * 1000 / SCALE + 2.5) / W, (sy + 1) / H, 'm', va='center', fontsize=6)
    pdf.savefig(fig)
    fig.savefig(f"{OUT}/{sheet['no']} {sheet['title']}.png", dpi=110)
    plt.close(fig)


# ------------------------------------------------------------------ DXF
def dxf_sheet(sheet, g):
    doc = ezdxf.new('R2018', setup=True)
    doc.units = ezdxf.units.MM
    doc.header['$INSUNITS'] = 4
    doc.header['$MEASUREMENT'] = 1
    layers = (('A-WALL', 7), ('A-WALL-PATT', 8), ('S-COLS', 7), ('S-COLS-PATT', 250), ('A-JOIN', 4), ('A-JOIN-LOW', 4),
              ('A-OPEN', 5), ('A-OPEN-HIGH', 5), ('A-DOOR', 5), ('A-STAIR', 3), ('A-STAIR-ABOVE', 3), ('A-EQPT', 6),
              ('A-ANNO', 2), ('A-ANNO-ALIGN', 1), ('A-DIMS', 1), ('X-UNDERLAY', 9))
    for name, col in layers:
        doc.layers.add(name, color=col, linetype='DASHED' if name in ('A-OPEN-HIGH', 'A-STAIR-ABOVE') else 'Continuous')
    ds = doc.dimstyles.new('PLAN50')
    for k_, v in dict(dimtxt=100, dimasz=0, dimtsz=60, dimexo=60, dimexe=60, dimgap=30, dimdec=0, dimtad=1,
                      dimclrd=1, dimclre=1, dimclrt=7, dimlfac=1.0, dimtih=0, dimtoh=0).items():
        ds.dxf.set(k_, v)
    msp = doc.modelspace()
    k = 1000.0
    img_name = f"{sheet['no']} {sheet['title']} - underlay.jpg"
    shutil.copy(f"{SRC}/{sheet['render']}", f"{OUT}/{img_name}")
    w_px, h_px = Image.open(f"{OUT}/{img_name}").size
    idef = doc.add_image_def(filename=img_name, size_in_pixel=(w_px, h_px))
    ex = P.EXTENT
    msp.add_image(idef, insert=(ex[0] * k, ex[2] * k), size_in_units=((ex[1] - ex[0]) * k, (ex[3] - ex[2]) * k),
                  dxfattribs={'layer': 'X-UNDERLAY'})
    pts = lambda ring: [(x * k, y * k) for x, y in ring.coords]

    def outline(p, layer):
        msp.add_lwpolyline(pts(p.exterior), close=True, dxfattribs={'layer': layer})
        for h in p.interiors:
            msp.add_lwpolyline(pts(h), close=True, dxfattribs={'layer': layer})

    def hatch(p, layer, color):
        h = msp.add_hatch(color=color, dxfattribs={'layer': layer})
        h.paths.add_polyline_path(pts(p.exterior)[:-1], is_closed=True, flags=1)
        for r in p.interiors:
            h.paths.add_polyline_path(pts(r)[:-1], is_closed=True, flags=16)

    line = lambda a, b, layer: msp.add_line((a[0] * k, a[1] * k), (b[0] * k, b[1] * k), dxfattribs={'layer': layer})
    for p in P.polys_of(g['walls']):
        hatch(p, 'A-WALL-PATT', 8); outline(p, 'A-WALL')
    for p in P.polys_of(g['cols']):
        hatch(p, 'S-COLS-PATT', 250); outline(p, 'S-COLS')
    for p in g['units']:
        outline(p, 'A-JOIN')
        cr = cross_of(p)
        if cr:
            for a, b in cr:
                line(a, b, 'A-JOIN')
    for l in g['jlines']:
        c = list(l.coords); line(c[0], c[1], 'A-JOIN')
    for p in g['low']:
        outline(p, 'A-JOIN-LOW')
    for p in g['other']:
        outline(p, 'A-EQPT')
    for p in g['openings']:
        outline(p, 'A-OPEN')
    for p, sill in g['high']:
        outline(p, 'A-OPEN-HIGH')
        t = msp.add_text(f'HIGH-LEVEL WINDOW, SILL +{round(sill * 1000)}', height=70, dxfattribs={'layer': 'A-ANNO'})
        t.set_placement((p.centroid.x * k, (p.bounds[1] - 0.15) * k), align=TextEntityAlignment.TOP_CENTER)
    if g['pocket']:
        outline(g['pocket']['cavity'], 'A-STAIR-ABOVE' if False else 'A-OPEN-HIGH')
        outline(g['pocket']['leaf_closed'], 'A-DOOR')
        t = msp.add_text('POCKET DOOR', height=70, dxfattribs={'layer': 'A-ANNO'})
        a, b = g['pocket']['opening']
        t.set_placement(((a + b) / 2 * k, (g['pocket']['leaf_closed'].bounds[1] - 0.15) * k), align=TextEntityAlignment.TOP_CENTER)
    for h, c, o in sheet.get('doors', []):
        r = math.dist(h, o)
        ux, uy = (o[0] - h[0]) / r, (o[1] - h[1]) / r
        t = 0.02
        leaf = Polygon([(h[0] - uy * t, h[1] + ux * t), (o[0] - uy * t, o[1] + ux * t), (o[0] + uy * t, o[1] - ux * t), (h[0] + uy * t, h[1] - ux * t)])
        outline(leaf, 'A-DOOR')
        t1, t2 = door_arc(h, c, o)
        msp.add_arc((h[0] * k, h[1] * k), r * k, t1, t2, dxfattribs={'layer': 'A-DOOR'})
    for xa, ya, xb, yb, lab, o in sheet.get('dashes', []):
        msp.add_line((xa * k, ya * k), (xb * k, yb * k), dxfattribs={'layer': 'A-OPEN-HIGH'})
        tt = msp.add_text(lab.upper(), height=70, rotation=90, dxfattribs={'layer': 'A-ANNO'})
        tt.set_placement(((xa - 0.1) * k, (ya + yb) / 2 * k), align=TextEntityAlignment.MIDDLE_CENTER)
    for p in g['stair_cut']:
        hatch(p, 'A-WALL-PATT', 8); outline(p, 'A-STAIR')
    for p in g['stair_bal']:
        outline(p, 'A-STAIR')
    for p, z in g['treads']:
        outline(p, 'A-STAIR' if z < sheet['cut'] else 'A-STAIR-ABOVE')
    for name, x, y in sheet['labels']:
        t = msp.add_text(name, height=120, dxfattribs={'layer': 'A-ANNO'})
        t.set_placement((x * k, y * k), align=TextEntityAlignment.MIDDLE_CENTER)
    for t_, xa, ya, xb, yb in sheet['arrows']:
        line((xa, ya), (xb, yb), 'A-ANNO')
        ang = math.atan2(yb - ya, xb - xa)
        for s in (+1, -1):
            msp.add_line((xb * k, yb * k), (xb * k - 150 * math.cos(ang + s * 0.4), yb * k - 150 * math.sin(ang + s * 0.4)),
                         dxfattribs={'layer': 'A-ANNO'})
        tt = msp.add_text(t_, height=100, dxfattribs={'layer': 'A-ANNO'})
        tt.set_placement((xa * k, ya * k - 200), align=TextEntityAlignment.TOP_CENTER)
    for xa, ya, xb, yb, lab, tx, ty, rot in sheet.get('aligns', []):
        line((xa, ya), (xb, yb), 'A-ANNO-ALIGN')
        tt = msp.add_text(lab.upper(), height=70, rotation=rot, dxfattribs={'layer': 'A-ANNO-ALIGN'})
        tt.set_placement((tx * k, ty * k), align=TextEntityAlignment.MIDDLE_CENTER)
    # real dimension entities
    for axis, ptsl, pos in g['dims'] + g['rdims']:
        for u, v in zip(ptsl[:-1], ptsl[1:]):
            if v - u < 0.015:
                continue
            if axis == 'h':
                dim = msp.add_linear_dim(base=(u * k, pos * k), p1=(u * k, pos * k), p2=(v * k, pos * k), angle=0, text='1000' if is_stair(u, v) else '<>',
                                         dimstyle='PLAN50', dxfattribs={'layer': 'A-DIMS'})
            else:
                dim = msp.add_linear_dim(base=(pos * k, u * k), p1=(pos * k, u * k), p2=(pos * k, v * k), angle=90,
                                         dimstyle='PLAN50', dxfattribs={'layer': 'A-DIMS'})
            dim.render()
    doc.saveas(f"{OUT}/{sheet['no']} {sheet['title']}.dxf")


SHEETS[1].setdefault('spot', []).extend([('h', [5.853, 6.84], 4.3), ('h', [7.385, 8.345], 4.3)])

if __name__ == '__main__':
    with PdfPages(f'{OUT}/Floor plans.pdf') as pdf:
        for s in SHEETS:
            g = prepare(s)
            draw_sheet(pdf, s, g)
            dxf_sheet(s, g)
            print(s['no'], 'walls', len(P.polys_of(g['walls'])), 'units', len(g['units']), 'low', len(g['low']),
                  'treads', len(g['treads']), 'dims', sum(len(p) - 1 for _, p, _ in g['dims']), 'rooms', len(g['rdims']))
