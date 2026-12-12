"""Render-only geometry for a run's rows: each front on its own, with its pivot and how it opens, carcasses as 18 mm panels
with shelves behind doors, and drawer boxes behind drawer fronts; an inner drawer behind a drawer front stays in the carcass when
the front opens. The drawings never read this; the Blender builder does.

Fronts are numbered in the run's row order, from 1: module by module from the left as you face the run, each module from the
bottom up, the leaves of a unit from the left, and a back-bank front straight after its partner on the front."""
import math

from joinery_rows import hinge_axis, drawer_boxes

BOARD = 0.018
SHELF_EVERY = 0.350       # about one shelf per this much inside height
SHELF_SETBACK = 0.020     # from the carcass's open face
DRAWER_GAP = 0.030        # behind the drawer box, to the carcass back
DRAWER_MATERIAL = 'Drawer Grey'
APPLIANCE_MATERIAL = 'Appliance Steel'
MM = 0.001
DOOR_ANGLE, FLAP_ANGLE, DRAWER_TRAVEL = 90, 100, 0.400
TOUCH = 0.003


def axis_of(out):
    """(index of the depth axis in a box, +1 or -1: which way the front faces along it)."""
    k = 0 if abs(out[0]) > 0.5 else 1
    return k, 1 if out[k] > 0 else -1


def face_at(box, k, sign):
    return box[k + 3] if sign > 0 else box[k]


def overlap(a0, a1, b0, b1):
    return min(a1, b1) - max(a0, b0)


def behind(front, carcass):
    """Whether the carcass sits behind the front, sharing its face, with the front over most of it."""
    k, sign = axis_of(front['out'])
    al = 1 - k
    f, c = front['b'], carcass['b']
    shared = abs(face_at(c, k, sign) - (f[k] if sign > 0 else f[k + 3])) < TOUCH
    return shared and overlap(f[al], f[al + 3], c[al], c[al + 3]) > 0.5 * (f[al + 3] - f[al]) and overlap(f[2], f[5], c[2], c[5]) > 0.5 * (f[5] - f[2])


def boxed(box, **span):
    """A copy of box with some of its six bounds replaced: span maps an index 0..5 (as 'i0'..'i5') to a value."""
    b = list(box)
    for key, v in span.items(): b[int(key[1])] = v
    return b


def carcass_panels(carcass, out, back=True, top=True, bottom=True):
    """Sides, bottom (unless bottom is False), top (unless top is False) and back (unless back is False) of a carcass box, each BOARD thick, open on the
    face toward out. A box too small to hollow stays solid, but a carcass behind a channel of the rail is its sides and back
    only, however low: the rail's profile is in front of it and the space behind the profile is open. A carcass that houses an
    appliance in its bottom has its bottom board cut round the appliance. A leg of an L corner cupboard has no side on its
    open side: its boards run on there into the other leg."""
    b = carcass['b']
    k, sign = axis_of(out)
    al = 1 - k
    rear = {f'i{k}': b[k + 3] - BOARD} if sign < 0 else {f'i{k + 3}': b[k] + BOARD}
    open_side = carcass.get('open_side')
    a0, a1 = b[al] + (0 if open_side == 'min' else BOARD), b[al + 3] - (0 if open_side == 'max' else BOARD)
    sides = ([] if open_side == 'min' else [boxed(b, **{f'i{al + 3}': b[al] + BOARD})]) + ([] if open_side == 'max' else [boxed(b, **{f'i{al}': b[al + 3] - BOARD})])
    if carcass.get('behind_channel'):
        return sides + ([boxed(b, **{f'i{al}': a0, f'i{al + 3}': a1}, **rear)] if back else [])
    if min(b[3] - b[0], b[4] - b[1], b[5] - b[2]) < 3 * BOARD: return [b]
    z0, z1 = b[2] + BOARD, b[5] - BOARD
    body = carcass.get('houses', {}).get('body')
    floor = [] if not bottom else [(a0, a1)] if body is None else [(s, e) for s, e in ((a0, body[al]), (body[al + 3], a1)) if e - s > 1e-6]
    out_boxes = sides + \
        [boxed(b, **{f'i{al}': s, f'i{al + 3}': e, 'i5': z0}) for s, e in floor] + ([boxed(b, **{f'i{al}': a0, f'i{al + 3}': a1, 'i2': z1})] if top else [])
    if back:
        out_boxes.append(boxed(b, **{f'i{al}': a0, f'i{al + 3}': a1, 'i2': z0 if bottom else b[2], 'i5': z1}, **rear))
    return out_boxes


def notch_sides(carcass):
    """(under, over): whether a notched carcass's piece is the one under its notch or one over the notch's underside. The pieces are
    one cupboard: open to each other, closed round the notch only."""
    n = carcass.get('notch')
    if n is None: return False, False
    b = carcass['b']
    return abs(b[5] - n[2]) < 1e-6, abs(b[2] - n[2]) < 1e-6


def notch_board(carcass, out):
    """The board under a carcass's notch, inside its sides, from the notch's face to the back."""
    b, n = carcass['b'], carcass['notch']
    k, _ = axis_of(out)
    al = 1 - k
    return boxed(b, **{f'i{al}': max(b[al], n[al]) + BOARD, f'i{al + 3}': min(b[al + 3], n[al + 3]) - BOARD, f'i{k}': max(b[k], n[k]), f'i{k + 3}': min(b[k + 3], n[k + 3]),
                       'i2': n[2] - BOARD, 'i5': n[2]})


def housed_appliance(carcass, out):
    """The box of the appliance the carcass houses in its bottom, inside its sides and back board; None if it houses none."""
    if 'houses' not in carcass: return None
    b, body = carcass['b'], carcass['houses']['body']
    k, sign = axis_of(out)
    al = 1 - k
    inner = boxed(b, **{f'i{al}': b[al] + BOARD, f'i{al + 3}': b[al + 3] - BOARD}, **({f'i{k}': b[k] + BOARD} if sign > 0 else {f'i{k + 3}': b[k + 3] - BOARD}))
    return [max(body[i], inner[i]) for i in range(3)] + [min(body[i], inner[i]) for i in range(3, 6)]


def shelves(carcass, out):
    """Shelves in a door carcass, evenly spaced, about one per SHELF_EVERY of inside height, set back from the open face."""
    b = carcass['b']
    k, sign = axis_of(out)
    al = 1 - k
    inside = b[5] - b[2] - 2 * BOARD
    n = max(0, round(inside / SHELF_EVERY) - 1)
    depth = {f'i{k}': b[k] + BOARD, f'i{k + 3}': b[k + 3] - SHELF_SETBACK} if sign > 0 else {f'i{k}': b[k] + SHELF_SETBACK, f'i{k + 3}': b[k + 3] - BOARD}
    out_boxes = []
    for i in range(1, n + 1):
        z = b[2] + BOARD + inside * i / (n + 1)
        out_boxes.append(boxed(b, **{f'i{al}': b[al] + BOARD, f'i{al + 3}': b[al + 3] - BOARD, 'i2': z - BOARD / 2, 'i5': z + BOARD / 2}, **depth))
    return out_boxes


def drawer_box(front, carcass, box, z0, own_front=False):
    """The drawer box `box` (a row's box mark) behind a front, from the box data: a bottom, two sides and a back `side` high,
    and its own front where nothing else closes it (an inner drawer). Inside the carcass less the runner clearance each side,
    from its open face to DRAWER_GAP short of its back board, its bottom at z0."""
    data = drawer_boxes()
    t, runner, bottom = data['side_thickness'] * MM, data['runner_clearance'] * MM, data['bottom'] * MM
    k, sign = axis_of(front['out'])
    al = 1 - k
    c = carcass['b']
    a0, a1 = c[al] + BOARD + runner, c[al + 3] - BOARD - runner
    z1 = z0 + box['side'] * MM
    near = face_at(c, k, sign)
    far = (c[k] + BOARD + DRAWER_GAP) if sign > 0 else (c[k + 3] - BOARD - DRAWER_GAP)
    d0, d1 = min(near, far), max(near, far)
    whole = boxed(c, **{f'i{al}': a0, f'i{al + 3}': a1, 'i2': z0, 'i5': z1, f'i{k}': d0, f'i{k + 3}': d1})
    front_at, back_at = (d1, d0) if sign > 0 else (d0, d1)
    rear = {f'i{k + 3}': back_at + t} if back_at == d0 else {f'i{k}': back_at - t}
    pieces = [boxed(whole, i5=z0 + bottom), boxed(whole, **{f'i{al + 3}': a0 + t}), boxed(whole, **{f'i{al}': a1 - t}), boxed(whole, **rear)]
    if own_front:
        pieces.append(boxed(whole, **({f'i{k}': front_at - t} if front_at == d1 else {f'i{k + 3}': front_at + t})))
    return pieces


def pivot(front):
    """Where the front's object has its origin: a door's hinge axis at its foot, a flap's top front edge at its middle, a
    drawer's front face at its centre."""
    b, (ox, oy) = front['b'], front['out']
    k, sign = axis_of(front['out'])
    al = 1 - k
    face = face_at(b, k, sign)
    if front.get('hinge') in ('left', 'right'):
        (hx, hy), _, _ = hinge_axis(front)
        return (hx, hy, b[2])
    mid = (b[al] + b[al + 3]) / 2
    p = [0.0, 0.0, b[5] if front.get('hinge') == 'top' else (b[2] + b[5]) / 2]
    p[k], p[al] = face, mid
    return tuple(p)


def motion(front, amount=None):
    """How the front opens: ('turn', axis, radians) about its pivot, ('slide', vector), or None for a front that does not open.
    amount: degrees for a door or flap, metres for a drawer; None takes the default."""
    ox, oy = front['out']
    if front.get('hinge') in ('left', 'right'):
        _, (lx, ly), _ = hinge_axis(front)
        turn = 1 if lx * oy - ly * ox > 0 else -1          # the free edge swings out into the room
        return ('turn', (0.0, 0.0, float(turn)), math.radians(DOOR_ANGLE if amount is None else amount))
    if front.get('hinge') == 'top':
        return ('turn', (oy, -ox, 0.0), math.radians(FLAP_ANGLE if amount is None else amount))
    if front.get('face') == 'drawers':
        d = DRAWER_TRAVEL if amount is None else amount
        return ('slide', (ox * d, oy * d, 0.0))
    return None


def turned(point, centre, axis, angle):
    """point turned about the axis through centre (Rodrigues)."""
    v = [p - c for p, c in zip(point, centre)]
    kx, ky, kz = axis
    c, s = math.cos(angle), math.sin(angle)
    dot = kx * v[0] + ky * v[1] + kz * v[2]
    cross = (ky * v[2] - kz * v[1], kz * v[0] - kx * v[2], kx * v[1] - ky * v[0])
    return tuple(cc + vv * c + cr * s + k * dot * (1 - c) for cc, vv, cr, k in zip(centre, v, cross, axis))


def split(run, rows):
    """The run's render pieces: body (rows drawn as before), section (solid carcasses, kept for the plan cut, not rendered),
    panels ((box, material) for the hollow carcasses and shelves) and fronts (name, row, pivot, drawer box (box, material)s)."""
    fronts = [r for r in rows if r['kind'] == 'front']
    carcasses = [r for r in rows if r['kind'] == 'carcass']
    body = [r for r in rows if r['kind'] not in ('front', 'carcass')]
    panels, made = [], []
    for c in carcasses:
        mine = [f for f in fronts if behind(f, c)]
        out = mine[0]['out'] if mine else (fronts[0]['out'] if fronts else (0.0, -1.0))
        sink = any(f.get('fixture') == 'sink' for f in mine)
        under_fixture = any(f.get('fixture') for f in mine)       # its hob or sink body comes down through the top
        under_notch, over_notch = notch_sides(c)
        panels += [(b, c['m']) for b in carcass_panels(c, out, back=not sink, top=not (under_fixture or c.get('open_top') or under_notch), bottom=not over_notch)]
        if under_notch: panels.append((notch_board(c, out), c['m']))
        appliance = housed_appliance(c, out)
        if appliance: panels.append((appliance, APPLIANCE_MATERIAL))
        if not sink and any(f.get('hinge') in ('left', 'right') for f in mine):
            above = boxed(c['b'], i2=appliance[5] - BOARD) if appliance else c['b']        # the shelves share out the space over it
            panels += [(b, c['m']) for b in shelves(dict(c, b=above), out)]
    for n, f in enumerate(fronts, 1):
        under = next((c for c in carcasses if behind(f, c)), None)
        lift = drawer_boxes()['box_above_front_bottom'] * MM
        inner = f.get('inner_drawer') if under else None
        if inner:
            panels += [(b, DRAWER_MATERIAL) for b in drawer_box(f, under, inner, inner['z'][0] + lift, own_front=True)]
        box = [(b, DRAWER_MATERIAL) for b in drawer_box(f, under, f['box'], f['b'][2] + lift)] if f.get('face') == 'drawers' and under and 'box' in f else []
        made.append({'name': f'{run} front {n}', 'row': f, 'pivot': pivot(f), 'drawer': box})
    return {'body': body, 'section': carcasses, 'panels': panels, 'fronts': made}
