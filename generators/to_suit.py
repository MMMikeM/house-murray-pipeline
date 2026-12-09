"""Scribing the parts marked "top": "to suit" to the model's ceilings, without Blender.

The generator already brings each such part up to the ceiling the builder was given. This cuts it wherever the surface
above it steps, a downstand beam or a slab above a dropped ceiling, and takes each piece up to that surface.

The Blender builder passes `cast_up(x, y, z)`: the height of the first surface straight above (x, y, z), or None when
there is none. Everything here is plain arithmetic on rows, so it is tested outside Blender (tests/run_tests.py).
"""
import math

SAMPLE_STEP = 0.100     # closer than the narrowest beam (250), so a beam between two samples cannot be missed
INSET = 0.002           # samples stay inside a part's ends
START_BELOW = 1.000     # rays start this far under the given ceiling, so a downstand below the door line is found, not passed
SAME_HEIGHT = 0.002     # two surfaces closer than this are one
STEP_FOUND = 0.001      # how closely the edge of a step is found


def scribe(row, cast_up):
    """The pieces of one to-suit part, cut where the surface above it steps, and what went wrong as (what, a, b, z):
    'miss' where nothing is above, 'clash' where a strip's surface comes down to its bottom (the door line)."""
    b = row['b']
    ax = 0 if b[3] - b[0] >= b[4] - b[1] else 1
    across = ((b[1] + b[4]) if ax == 0 else (b[0] + b[3])) / 2
    start = b[5] - START_BELOW

    def surface(t):
        return cast_up(t, across, start) if ax == 0 else cast_up(across, t, start)

    def same(h, k):
        return (h is None) == (k is None) and (h is None or abs(h - k) <= SAME_HEIGHT)

    def steps(t0, h0, t1, h1):
        """(where, height after) for every change of surface between two samples, found by halving."""
        if same(h0, h1): return []
        if t1 - t0 <= STEP_FOUND: return [((t0 + t1) / 2, h1)]
        tm = (t0 + t1) / 2; hm = surface(tm)
        return steps(t0, h0, tm, hm) + steps(tm, hm, t1, h1)

    a0, a1 = b[ax] + INSET, b[ax + 3] - INSET
    n = max(1, math.ceil((a1 - a0) / SAMPLE_STEP))
    ts = [a0 + (a1 - a0) * i / n for i in range(n + 1)]
    hs = [surface(t) for t in ts]
    edges, levels = [b[ax]], [hs[0]]
    for t0, h0, t1, h1 in zip(ts, hs, ts[1:], hs[1:]):
        for t, h in steps(t0, h0, t1, h1):
            edges.append(t); levels.append(h)
    edges.append(b[ax + 3])

    pieces, found = [], []
    for e0, e1, h in zip(edges, edges[1:], levels):
        if h is None:
            found.append(('miss', e0, e1, None)); top = b[5]
        elif row['kind'] == 'strip' and h <= b[2] + 1e-6:
            found.append(('clash', e0, e1, h)); top = b[2]
        else:
            top = h
        if pieces and abs(pieces[-1]['b'][5] - top) < 1e-9:
            pieces[-1]['b'][ax + 3] = e1; continue
        piece = dict(row, b=list(b)); piece['b'][ax], piece['b'][ax + 3], piece['b'][5] = e0, e1, top
        pieces.append(piece)
    return pieces, found


def resolve(rows, cast_up):
    """Rows with every to-suit part scribed to the surfaces above it, and (row, what, a, b, z) for each miss or clash."""
    out, found = [], []
    for r in rows:
        if r.get('top') != 'to suit':
            out.append(r); continue
        pieces, problems = scribe(r, cast_up)
        out += pieces; found += [(r,) + p for p in problems]
    return out, found
