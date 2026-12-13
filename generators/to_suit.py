"""Scribing the parts marked "top": "to suit" to the model's ceilings, without Blender.

The builder first finds the lowest surface over each run, ceiling or beam (`lowest_over`): the run's door top is 100 below
it, at most 2 800, one level line along the run. Where the surface above a part is at most 200 over the door top the part
is scribed to it, up or down; where it is higher (the slab over a kitchen run whose ceiling is the beams), the part stops
at the strip's height over the door top and the rest is a plasterboard bulkhead by others.

A run that declares its ceiling plan (specs/ceiling_plans) is generated to it, door tops and fillers included, so the builder
only checks the model against the plan (`undeclared`) and scribes its parts to the structure, never lowering the run.

The Blender builder passes `cast_up(x, y, z)`: the height of the first surface straight above (x, y, z), or None when
there is none. Everything here is plain arithmetic on rows, so it is tested outside Blender (tests/run_tests.py).
"""
import math

SAMPLE_STEP = 0.100     # closer than the narrowest beam (250), so a beam between two samples cannot be missed
INSET = 0.002           # samples stay inside a part's ends
START_BELOW = 1.000     # rays start this far under the given ceiling, so a downstand below the door line is found, not passed
SAME_HEIGHT = 0.002     # two surfaces closer than this are one
STEP_FOUND = 0.001      # how closely the edge of a step is found
LEAST_OVERLAP = 0.020   # a surface over less of a run than this is an edge flush with its end, not over it
SCRIBE_UP = 0.005       # a surface this little above a part's top is scribed to, not closed with a bulkhead by others


def same(h, k):
    return (h is None) == (k is None) and (h is None or abs(h - k) <= SAME_HEIGHT)


def surfaces_along(a, b, surface, alike=same):
    """(start, end, height) for each stretch of one surface over a to b: sampled, each step found by halving. A stretch under
    LEAST_OVERLAP long takes its neighbour's height: a beam or ceiling edge flush with the end of a run is not over it.
    alike(h, k): whether two samples are the same surface; surface's values are then whatever alike compares."""
    def steps(t0, h0, t1, h1):
        if alike(h0, h1): return []
        if t1 - t0 <= STEP_FOUND: return [((t0 + t1) / 2, h1)]
        tm = (t0 + t1) / 2; hm = surface(tm)
        return steps(t0, h0, tm, hm) + steps(tm, hm, t1, h1)

    a0, a1 = a + INSET, b - INSET
    n = max(1, math.ceil((a1 - a0) / SAMPLE_STEP))
    ts = [a0 + (a1 - a0) * i / n for i in range(n + 1)]
    hs = [surface(t) for t in ts]
    edges, levels = [a], [hs[0]]
    for t0, h0, t1, h1 in zip(ts, hs, ts[1:], hs[1:]):
        for t, h in steps(t0, h0, t1, h1):
            edges.append(t); levels.append(h)
    edges.append(b)
    segments = [[e0, e1, h] for e0, e1, h in zip(edges, edges[1:], levels)]
    while len(segments) > 1:
        short = min(range(len(segments)), key=lambda k: segments[k][1] - segments[k][0])
        if segments[short][1] - segments[short][0] >= LEAST_OVERLAP: break
        k = short - 1 if short > 0 else 1
        if k < short: segments[k][1] = segments[short][1]
        else: segments[k][0] = segments[short][0]
        del segments[short]
        merged = [segments[0]]
        for seg in segments[1:]:
            if alike(merged[-1][2], seg[2]): merged[-1][1] = seg[1]
            else: merged.append(seg)
        segments = merged
    return [tuple(seg) for seg in segments]


def lowest_over(box, cast_up, start):
    """The lowest surface over a run's plan box (ceiling, beam or slab), sampled along its length on lines at its front, middle
    and back, rays starting at height `start`. None when nothing is above it anywhere."""
    x0, y0, _, x1, y1, _ = box
    ax = 0 if x1 - x0 >= y1 - y0 else 1
    lo, hi = (y0, y1) if ax == 0 else (x0, x1)
    found = []
    for across in (lo + INSET, (lo + hi) / 2, hi - INSET):
        surface = (lambda t: cast_up(t, across, start)) if ax == 0 else (lambda t: cast_up(across, t, start))
        found += [h for _, _, h in surfaces_along(*((x0, x1) if ax == 0 else (y0, y1)), surface) if h is not None]
    return min(found, default=None)


def scribe(row, cast_up, cap=None, reach=None):
    """The pieces of one to-suit part, cut where the surface above it comes lower than its top, and what was found as
    (what, a, b, z): 'miss' where nothing is above, 'clash' where a strip's surface comes down to its bottom (the door line),
    'by others' where the surface is higher than the part's top: a bulkhead by others from the top up to z, and 'capped' where
    the surface found is above `cap` (the slab underside), so the ray went through a hole in the slab: the bulkhead stops at cap.
    reach: (highest, top) for a run with a door line: a surface up to `highest` is scribed to; above it the part stops at `top`.
    Without it, a part is scribed to a surface up to SCRIBE_UP over its own top."""
    b = row['b']
    ax = 0 if b[3] - b[0] >= b[4] - b[1] else 1
    across = ((b[1] + b[4]) if ax == 0 else (b[0] + b[3])) / 2
    start = b[5] - START_BELOW

    def surface(t):
        return cast_up(t, across, start) if ax == 0 else cast_up(across, t, start)

    pieces, found = [], []
    for e0, e1, h in surfaces_along(b[ax], b[ax + 3], surface):
        if h is None:
            found.append(('miss', e0, e1, None)); top = b[5]
        elif row['kind'] == 'strip' and h <= b[2] + 1e-6:
            found.append(('clash', e0, e1, h)); top = b[2]
        elif h > (b[5] if reach is None else reach[0]) + SCRIBE_UP:
            top = b[5] if reach is None else reach[1]
            found.append(('by others', e0, e1, h if cap is None else min(h, cap)))
            if cap is not None and h > cap + SAME_HEIGHT: found.append(('capped', e0, e1, h))
        else:
            top = h
        if pieces and abs(pieces[-1]['b'][5] - top) < 1e-9:
            pieces[-1]['b'][ax + 3] = e1; continue
        piece = dict(row, b=list(b)); piece['b'][ax], piece['b'][ax + 3], piece['b'][5] = e0, e1, top
        pieces.append(piece)
    return pieces, found


def resolve(rows, cast_up, cap=None, reach=None):
    """Rows with every to-suit part scribed to the surfaces above it, and (piece, what, a, b, z) for each miss, clash or
    stretch by others, the piece being the scribed part under it."""
    out, found = [], []
    for r in rows:
        if r.get('top') != 'to suit':
            out.append(r); continue
        pieces, problems = scribe(r, cast_up, cap, reach)
        out += pieces
        for p in problems:
            under = next((q for q in pieces if overlaps(q, p[1], p[2])), r)
            found.append((under,) + p)
    return out, found


def overlaps(row, a, b):
    box = row['b']
    ax = 0 if box[3] - box[0] >= box[4] - box[1] else 1
    return min(box[ax + 3], b) - max(box[ax], a) > 1e-9



def bulkheads(found):
    """A box per stretch found 'by others': in the plan of the part under it, from the part's top up to the surface."""
    out = []
    for row, what, a, b, z in found:
        if what != 'by others': continue
        box = list(row['b'])
        ax = 0 if box[3] - box[0] >= box[4] - box[1] else 1
        box[ax], box[ax + 3], box[2], box[5] = a, b, box[5], z
        out.append(box)
    return out


LEVEL_TOLERANCE = 0.010     # the recorded levels are "about": a surface this close to one agrees with it


def structure_over(box, cast, start, planes=()):
    """{(what, height, object): (x, y)} for each surface of the structure over a run's plan box, sampled as lowest_over samples
    it, so a surface over less than LEAST_OVERLAP of the run (an edge flush with its end) does not count. cast(x, y, z) gives
    (height, what, object) for the first surface straight above, what being 'beam' (a beam or bulkhead), 'slab', or None for
    anything else (a dropped ceiling), or None when nothing is above. Each object is a surface of its own, so beams and
    bulkheads that adjoin at one level are each found. planes: the run's front planes across it, sampled besides its back,
    middle and front."""
    x0, y0, _, x1, y1, _ = box
    ax = 0 if x1 - x0 >= y1 - y0 else 1
    lo, hi = (y0, y1) if ax == 0 else (x0, x1)
    one = lambda h, k: (h is None) == (k is None) and (h is None or (same(h[0], k[0]) and h[1:] == k[1:]))
    found = {}
    for across in sorted({lo + INSET, (lo + hi) / 2, hi - INSET} | {min(max(p, lo + INSET), hi - INSET) for p in planes}):
        at = (lambda t: (t, across)) if ax == 0 else (lambda t: (across, t))
        for e0, e1, hit in surfaces_along(*((x0, x1) if ax == 0 else (y0, y1)), lambda t: cast(*at(t), start), one):
            if hit is not None and hit[1] is not None: found.setdefault((hit[1], round(hit[0], 4), hit[2]), at((e0 + e1) / 2))
    return found


def front_planes(rows):
    """The planes of a run's fronts across it, in world space: x for a run along y, y for one along x."""
    boxes = [r['b'] for r in rows]
    k = 0 if max(b[4] for b in boxes) - min(b[1] for b in boxes) > max(b[3] for b in boxes) - min(b[0] for b in boxes) else 1
    return sorted({round(r['b'][k + 3 * side], 4) for r in rows if r['kind'] == 'front' for side in (0, 1)})


def undeclared(found, items, floor):
    """The beams and bulkheads of `found` (structure_over's) that no item of a run's ceiling plan accounts for, as text: each must lie
    in an item's plan box (x0, y0, x1, y1), its underside within LEVEL_TOLERANCE of the item's. items: (name, box, underside) as
    joinery_rows.ceiling_plan gives them, heights above the finished floor `floor`."""
    def declared(x, y, z):
        return any(b[0] - INSET <= x <= b[2] + INSET and b[1] - INSET <= y <= b[3] + INSET and abs(z - floor - h) <= LEVEL_TOLERANCE for _, b, h in items)
    return [f'{name} ({what}) at {round((z - floor) * 1000)} over the run at {x:.3f}, {y:.3f} is not in its ceiling plan'
            for (what, z, name), (x, y) in sorted(found.items()) if what == 'beam' and not declared(x, y, z)]


def unfound(found, items, box, floor):
    """The names of the items of a run's ceiling plan over its plan box that `found` (structure_over's) has no beam or bulkhead
    for, at their level: the model lacks them, or names them as something else."""
    over = [(n, b, h) for n, b, h in items if min(box[3], b[2]) - max(box[0], b[0]) > LEAST_OVERLAP and min(box[4], b[3]) - max(box[1], b[1]) > LEAST_OVERLAP]
    return [n for n, b, h in over if not any(what == 'beam' and b[0] - INSET <= x <= b[2] + INSET and b[1] - INSET <= y <= b[3] + INSET
                                              and abs(z - floor - h) <= LEVEL_TOLERANCE for (what, z, _), (x, y) in found.items())]


def with_plan(cast_up, items, floor):
    """cast_up, but no higher than an item of the run's ceiling plan over (x, y): the run is generated to its plan, so a part under a
    declared bulkhead the model lacks, or names otherwise, still stops under it and is not closed by others."""
    def cast(x, y, z):
        heights = [h for h in [cast_up(x, y, z)] + [floor + u for _, b, u in items if b[0] <= x <= b[2] and b[1] <= y <= b[3] and floor + u > z] if h is not None]
        return min(heights, default=None)
    return cast


def level_breaks(found, recorded, floor):
    """The surfaces of `found` (structure_over's) not within LEVEL_TOLERANCE of the level recorded for what they are, as text.
    recorded: {'beam': height, 'slab': height} above the finished floor `floor`. A surface above the recorded slab is the floor
    above, seen through a hole in the slab: scribe() reports it as capped."""
    return [f'{name} ({what}) at {round((z - floor) * 1000)} over the run at {x:.3f}, {y:.3f}, recorded at about {round(recorded[what] * 1000)}'
            for (what, z, name), (x, y) in sorted(found.items())
            if abs(z - floor - recorded[what]) > LEVEL_TOLERANCE and z - floor <= recorded['slab'] + LEVEL_TOLERANCE]
