"""Turn Blender section slices into classified 2D polygons."""
import json, math
from shapely.geometry import LineString, Point, MultiPolygon, Polygon
from shapely.ops import polygonize, unary_union

WALL_COLS = {'Walls - Ground floor', 'Walls - First floor', 'Walls - Roof and stair tower'}
JOIN_WORDS = ('Carcass', 'Cupboard', 'Cabinet', 'Joinery', 'Tall Unit', 'Media Wall', 'Mudroom',
              'Kitchen Fronts', 'Hall Tall', 'West Cabinet', 'End Panel', 'Laundry Fit', 'WR Bedroom',
              'Mirror Door', 'Shelf', 'Fridge')
OPEN_WORDS = ('Window', 'Door', 'Slider', 'CW ', 'Sash', 'Frame', 'Grooves', 'Pane')
SKIP_WORDS = ('Paint Band', 'Tiles', 'Art ', 'Mirror', 'Hand Shower', 'Riser', 'Rail', 'Lamp', 'TV ',
              'Feature Wall', 'Light Bar', 'Reveal', 'Balcony')

# render camera footprint used by plan_render (cx, cy, ortho width, 3200 x 2272)
EXTENT = (7.1 - 8.1, 7.1 + 8.1, 3.55 - 16.2 * 2272 / 3200 / 2, 3.55 + 16.2 * 2272 / 3200 / 2)


def classify(o):
    n, c = o['name'], o['col']
    if n.startswith('V4 East Opt') and ('Frame' in n or 'Glass' in n):   # window parts filed in a wall collection
        return 'OPENING'
    if c.startswith('Structural Columns'):
        return 'COLUMN'
    if c in WALL_COLS:
        return 'WALL'
    if c == 'Stairs':
        return 'STAIR'
    if 'Mirror' in n:          # mirror panels are a finish on the door, not the cupboard outline
        return None
    if any(w in n for w in JOIN_WORDS) and 'Light Bar' not in n:
        return 'JOINERY'
    if any(w in n for w in SKIP_WORDS):
        return None
    if 'Windows & Doors' in c or any(w in n for w in OPEN_WORDS):
        return 'OPENING'
    return 'OTHER'


def _parity(pt, segs):
    x, y = pt
    n = 0
    for x1, y1, x2, y2 in segs:
        if (y1 > y) != (y2 > y):
            xi = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if xi > x:
                n += 1
    return n % 2 == 1


def _close_open_chains(segs, max_gap=0.6):
    """A mesh island with a missing face slices into an open chain; join its loose ends so it still encloses."""
    key = lambda x, y: (round(x, 3), round(y, 3))
    deg = {}
    for a, b, c, d in segs:
        for k in (key(a, b), key(c, d)):
            deg[k] = deg.get(k, 0) + 1
    ends = [k for k, n in deg.items() if n == 1]
    extra, used = [], set()
    for i, p in enumerate(ends):
        if i in used:
            continue
        best, bd = None, max_gap
        for j, q in enumerate(ends):
            if j == i or j in used:
                continue
            dd = math.dist(p, q)
            if dd < bd:
                best, bd = j, dd
        if best is not None:
            used |= {i, best}
            extra.append([p[0], p[1], ends[best][0], ends[best][1]])
    return segs + extra


def _caps_only(segs):
    """Island sliced to end caps only (long faces missing): parallel caps of equal span pair up into boxes."""
    hz = all(abs(b - d) < 1e-4 for a, b, c, d in segs)
    vt = all(abs(a - c) < 1e-4 for a, b, c, d in segs)
    if not (hz or vt) or len(segs) % 2:
        return None
    if hz:
        caps = sorted((b, min(a, c), max(a, c)) for a, b, c, d in segs)
        if len({(round(s0, 3), round(s1, 3)) for _, s0, s1 in caps}) != 1:
            return None
        boxes = [Polygon([(caps[i][1], caps[i][0]), (caps[i][2], caps[i][0]), (caps[i][2], caps[i + 1][0]), (caps[i][1], caps[i + 1][0])])
                 for i in range(0, len(caps), 2)]
    else:
        caps = sorted((a, min(b, d), max(b, d)) for a, b, c, d in segs)
        if len({(round(s0, 3), round(s1, 3)) for _, s0, s1 in caps}) != 1:
            return None
        boxes = [Polygon([(caps[i][0], caps[i][1]), (caps[i + 1][0], caps[i][1]), (caps[i + 1][0], caps[i][2]), (caps[i][0], caps[i][2])])
                 for i in range(0, len(caps), 2)]
    return unary_union(boxes)


def island_geom(segs):
    cap = _caps_only(segs) if len(segs) <= 12 else None
    if cap is not None and not cap.is_empty:
        return cap, []
    for attempt in (segs, None):
        s = segs if attempt is not None else _close_open_chains(segs)
        lines = [LineString([(a, b), (c, d)]) for a, b, c, d in s]
        faces = [f for f in polygonize(unary_union(lines)) if f.area > 1e-6]
        keep = [f for f in faces if _parity(f.representative_point().coords[0], s)]
        if keep:
            return unary_union(keep), lines
    return None, [LineString([(a, b), (c, d)]) for a, b, c, d in segs]


def load(path):
    d = json.load(open(path))
    out = {'WALL': [], 'COLUMN': [], 'JOINERY': [], 'OPENING': [], 'STAIR': [], 'OTHER': []}
    names = {k: [] for k in out}
    lines = {k: [] for k in out}
    for o in d['objs']:
        k = classify(o)
        if not k:
            continue
        polys = []
        for s in o['isl']:
            g, ls = island_geom(s)
            if g is not None and not g.is_empty:
                polys.append(g)
            else:
                lines[k] += ls
        if polys:
            g = unary_union(polys)
            out[k].append(g)
            names[k].append(o['name'])
    return d, out, names, lines


def polys_of(g):
    if g is None or g.is_empty:
        return []
    if isinstance(g, Polygon):
        return [g]
    if isinstance(g, MultiPolygon):
        return list(g.geoms)
    return [p for p in getattr(g, 'geoms', []) if isinstance(p, Polygon)]
