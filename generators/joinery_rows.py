"""Joinery rows from the run specs in specs/: the boxes sheets/joinery_sheets.py draws.

usage: python generators/joinery_rows.py           rewrite the rows of every run that has a spec, in sheets/joinery_patched.json
       python generators/joinery_rows.py --check   only report where the rows in that file differ from the specs
       python generators/joinery_rows.py --report  the same, with the house-rule findings, as JSON for the tests

A spec is in millimetres, heights above the finished floor of its storey. `front_line` is the face of the doors,
from the left end to the right end as you face the run; the run is `depth` deep from that line to the wall.
A spec records intended sizes. The house rules below are applied here and checked on every run; a spec breaks one
only through an entry in its `exceptions` list: {"rule": ..., "reason": ...}.
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'sheets'))
from levels import FINISHED_FLOOR, SLAB_TOP  # noqa: E402

SPECS = os.path.join(ROOT, 'specs')
ROWS_FILE = os.path.join(ROOT, 'sheets', 'joinery_patched.json')
SHEETS_FILE = os.path.join(ROOT, 'sheets', 'joinery_sheets.json')

MM = 0.001

# House rules. A spec that needs to break one says so under "exceptions", with a reason.
GAP = 0.003                 # between fronts; each front gives up half
FILLER = 0.030              # at a wall, in the door finish; scribed on site, so it also takes what the modules leave over
MAX_FILLER = 0.050
PLINTH = 0.100
DOOR_TOP_MAX = 2.800        # door tops sit the strip below the ceiling, and never higher than this above the floor
STRIP_HEIGHT = 0.100        # the strip above the doors; a spec sets its own with `strip_height` (mm). Under a high ceiling it grows
MIN_TOP_BOX = 0.250         # a top box lower than this is left out, and the strip grows down to the row below it
MAX_DOOR_HEIGHT = 2.700
MAX_HINGED_WIDTH = 0.500
STRIP_SETBACK = 0.020       # the strip above the doors, behind the door face
STRIP_FINISH = 'wall colour'
NOMINAL_STEP = 5            # mm; a nominal size is the front plus its gap
CORNER_STRIP = 0.045        # at an internal corner, beside the blind corner unit

FRONT = 0.019               # front and filler thickness
PANEL = 0.020               # end panel thickness
LINING = 0.018              # boards lining an open niche
STRIP = 0.002               # the strip is drawn as a skin
PLINTH_SETBACK, PLINTH_FACE = 0.050, 0.020
PULL_WIDTH, PULL_PROUD, PULL_LENGTH = 0.025, 0.028, 0.320
PULL_INSET, PULL_CENTRE = 0.017, 1.050
OPEN_BETWEEN_TIERS = 0.050  # a taller space between two fronts is an open zone, not a gap

# The vanity type: one design for every bathroom, so only position, widths and cabinets change between rooms.
VANITY_DEPTH = 0.445        # wall to drawer face
VANITY_UNDERSIDE = 0.200
VANITY_DRAWERS = (0.270, 0.270)   # nominal heights, bottom first
HANDLE_GROOVE = 0.030       # recessed handle above each drawer
MIRROR_CABINET = (1.200, 2.000)
MIRROR_CABINET_DEPTH = 0.150
CABINET_SIDE, CABINET_TOP = 0.018, 0.020
CABINET_BACK = 0.008
MIRROR_DOOR_HEIGHT = 0.755  # nominal
MIRROR, DOOR_BOARD = 0.002, 0.018
LIGHT_BAR = 0.045           # least width of the LED bar each side of the doors; it takes what the doors leave
LIGHT_BAR_DIFFUSER = 0.012
UNDER_LIGHT = (0.030, 0.0035)

def sheet_of(run):
    return next(sh for sh in json.load(open(SHEETS_FILE))['sheets'] if run in sh['runs'])


def finished_floor(spec):
    """A sheet can set its own floor, where a room's finish differs from its storey's (the WC's tiles)."""
    return sheet_of(spec['run']).get('finished_floor', FINISHED_FLOOR[spec['storey']])


def strip_height(spec):
    return spec.get('strip_height', STRIP_HEIGHT * 1000) * MM


def door_top(spec, ceiling):
    return min(ceiling - strip_height(spec), DOOR_TOP_MAX)


def reference_ceiling(spec):
    """The ceiling the drawings are generated for. No ceiling is known: this is the one ceiling where the strip is exactly
    its height and the doors reach the cap, so every size that depends on the ceiling is drawn at its largest and printed to suit."""
    return DOOR_TOP_MAX + strip_height(spec)


def top_row(units, doors_top):
    """(unit, bottom, top) for each unit of a module. The unit whose top is "door top" is the only one the ceiling moves;
    when it would be lower than MIN_TOP_BOX it is left out and the strip comes down to the unit below."""
    out = [(u, u['bottom'] * MM, doors_top if u['top'] == 'door top' else u['top'] * MM) for u in units]
    if len(out) > 1 and out[-1][0]['top'] == 'door top' and out[-1][2] - out[-1][1] < MIN_TOP_BOX - 1e-9:
        out = out[:-1]
    return out


RENDER_MATERIAL = {
    'matt white lacquer': 'Matt White Joinery',
    'white carcass board': 'White Matt Carcass',
    'wall colour': 'Render White',
    'solid oak': 'Oak Furniture HQ',
    'oak veneer': 'Oak',
    'black': 'Black Glass',
    'mirror': 'Mirror',
    'opal diffuser': 'LED Diffuser Opal',
    'shadow': 'Gap Shadow',
}


def wardrobe_parts(spec, ceiling):
    """A straight run of main doors with top boxes over them: end panel at the left, filler at the right wall.
    The main doors are fixed (`main_top`); the top boxes take what the ceiling leaves.

    Parts are in the run's own frame, metres: u along the front line from the left end, d from the door face to the wall, z above the finished floor."""
    assert spec['ends'] == {'left': 'panel', 'right': 'filler'}, 'only a panel at the left and a filler at the right are built so far'
    (x0, y0), (x1, y1) = spec['front_line']['from'], spec['front_line']['to']
    length = (abs(x1 - x0) + abs(y1 - y0)) * MM
    depth, doors_top = spec['depth'] * MM, door_top(spec, ceiling)
    below_finish = SLAB_TOP[spec['storey']] - FINISHED_FLOOR[spec['storey']]
    names, finish = spec['object_names'], spec['finish']
    half = GAP / 2
    parts = []

    def part(kind, name, finish_name, u, d, z, **more):
        parts.append(dict(kind=kind, name=name, finish=finish_name, u=u, d=d, z=z, **more))

    modules, left = [], 0.0
    for m in spec['modules']:
        assert m['face'] == 'doors', 'only door modules are built so far'
        modules.append(dict(m, u0=left, u1=left + m['width'] * MM)); left += m['width'] * MM
    numbered = modules if names['number_from'] == 'left' else modules[::-1]
    fronts_bottom = PLINTH + half
    for n, m in enumerate(numbered, 1):
        u = (m['u0'] + half, m['u1'] - half)
        units = top_row([{'bottom': PLINTH * 1000, 'top': m['main_top']}, {'bottom': m['main_top'], 'top': 'door top'}], doors_top)
        m['top'] = units[-1][2]
        part('front', names['door'].format(n=n), finish['fronts'], u, (0, FRONT), (fronts_bottom, units[0][2] - half), face=m['face'])
        if len(units) > 1:
            part('front', names['top_door'].format(n=n), finish['fronts'], u, (0, FRONT), (units[1][1] + half, units[1][2] - half), face=m['face'], varies=True)
    pull_z = (PULL_CENTRE - PULL_LENGTH / 2, PULL_CENTRE + PULL_LENGTH / 2)
    for n, m in enumerate(numbered, 1):
        if m['hinge'] == 'left':
            edge = m['u1'] - half - PULL_INSET; u = (edge - PULL_WIDTH, edge)
        else:
            edge = m['u0'] + half + PULL_INSET; u = (edge, edge + PULL_WIDTH)
        part('fitting', names['pull'].format(n=n), finish['pulls'], u, (-PULL_PROUD, 0), pull_z)
    part('carcass', names['carcass'], finish['carcass'], (PANEL, length), (FRONT, depth), (PLINTH, max(m['top'] for m in modules)), varies=True)
    part('panel', names['end_panel'], finish['end_panel'], (0, PANEL), (FRONT, depth), (below_finish, ceiling), to_suit=True)
    part('shadow', names['plinth'], 'shadow', (PANEL, length), (PLINTH_SETBACK, PLINTH_SETBACK + PLINTH_FACE), (below_finish, PLINTH))
    part('filler', names['filler'], finish['filler'], (left + half, length), (0, FRONT), (fronts_bottom, modules[-1]['top'] - half), end='filler', width=length - left,
         varies=True)
    strip_above(part, spec, ceiling, [(0 if m is modules[0] else m['u0'], length if m is modules[-1] else m['u1'], m['top']) for m in modules])
    return parts, length


def strip_above(part, spec, ceiling, spans):
    """The strip from the top of the joinery to the ceiling, one piece per stretch at the same height: where a top box is
    left out the strip comes down to the row below. Its top is to suit; the builder scribes it to the model's ceiling."""
    pieces = []
    for u0, u1, bottom in spans:
        if pieces and abs(pieces[-1][2] - bottom) < 1e-9 and abs(pieces[-1][1] - u0) < 1e-9: pieces[-1] = (pieces[-1][0], u1, bottom)
        else: pieces.append((u0, u1, bottom))
    for u0, u1, bottom in pieces:
        part('strip', spec['object_names']['strip'], spec['finish']['strip'], (u0, u1), (STRIP_SETBACK, STRIP_SETBACK + STRIP), (bottom, ceiling),
             to_suit=True, strip_height=strip_height(spec))


def tiered_parts(spec, ceiling):
    """A run whose modules stack units of their own heights and depths: base and wall units, tall units, doors over an appliance opening,
    open niches lined in their own finish.

    Each end is a filler at a wall, a corner strip where the run meets another run's door face, or an end panel the last door laps."""
    (x0, y0), (x1, y1) = spec['front_line']['from'], spec['front_line']['to']
    length = (abs(x1 - x0) + abs(y1 - y0)) * MM
    depth, doors_top = spec['depth'] * MM, door_top(spec, ceiling)
    below_finish = SLAB_TOP[spec['storey']] - FINISHED_FLOOR[spec['storey']]
    names, finish = spec['object_names'], spec['finish']
    half = GAP / 2
    parts = []

    def part(kind, name, finish_name, u, d, z, **more):
        parts.append(dict(kind=kind, name=name, finish=finish_name, u=u, d=d, z=z, **more))

    ends = spec['ends']
    spare = length - sum(m['width'] for m in spec['modules']) * MM - CORNER_STRIP * list(ends.values()).count('corner')
    filler_ends = [side for side in ends if ends[side] == 'filler']
    assert filler_ends or abs(spare) < 1e-9, 'a run fixed between two surfaces needs a wall filler to take what the modules leave over'
    # A run fixed between two surfaces gives its leftover to the wall filler, never to a door. An end panel sits behind the door that laps it.
    end_width = {side: {'corner': CORNER_STRIP, 'panel': 0}.get(ends[side], spare / max(len(filler_ends), 1)) for side in ends}
    modules, left = [], end_width['left']
    for m in spec['modules']:
        modules.append(dict(m, u0=left, u1=left + m['width'] * MM)); left += m['width'] * MM
    blind = spec.get('blind_corner', 0) * MM

    for m in modules:
        m['built'] = top_row(m['units'], doors_top)
        m['top'] = m['built'][-1][2]

    def tiers(m):
        """(bottom, top, how far the door face sits behind the run's front line) for each unit of a module that is built."""
        return [(bottom, top, depth - unit.get('depth', spec['depth']) * MM) for unit, bottom, top in m['built']]

    def depth_pieces(u0, u1):
        """(u0, u1, depth) pieces of a span: a `back_steps` entry makes the run shallower over part of its length, around a column."""
        cuts = sorted({u0, u1} | {s[k] * MM for s in spec.get('back_steps', []) for k in ('from', 'to') if u0 < s[k] * MM < u1})
        def depth_at(u):
            return next((s['depth'] * MM for s in spec.get('back_steps', []) if s['from'] * MM <= u < s['to'] * MM), depth)
        return [(a, b, depth_at((a + b) / 2)) for a, b in zip(cuts, cuts[1:])]

    def inside_panels(u0, u1):
        return (u0 + (PANEL if u0 == 0 and ends['left'] == 'panel' else 0), u1 - (PANEL if near_end(u1) and ends['right'] == 'panel' else 0))

    near_end = lambda u: abs(u - length) < 1e-9
    plinth_kind, plinth_finish = ('plinth', finish['plinth']) if 'plinth' in finish else ('shadow', 'shadow')
    plinths = []
    for m in modules:
        if m['units'][0]['bottom'] * MM == PLINTH:
            if plinths and abs(plinths[-1][1] - m['u0']) < 1e-9: plinths[-1] = (plinths[-1][0], m['u1'])
            else: plinths.append((m['u0'], m['u1']))
    for u0, u1 in plinths:
        part(plinth_kind, names['plinth'], plinth_finish, inside_panels(u0, u1), (PLINTH_SETBACK, PLINTH_SETBACK + PLINTH_FACE), (below_finish, PLINTH))
    for m in modules:
        for (unit, _, _), (bottom, top, back) in zip(m['built'], tiers(m)):
            if unit['face'] == 'open': continue
            assert unit['face'] == 'doors', 'only door units and open niches are built so far'
            part('front', unit.get('name', names['door']), finish['fronts'], (m['u0'] + half, m['u1'] - half), (back, back + FRONT), (bottom + half, top - half), face='doors',
                 **({'varies': True} if unit['top'] == 'door top' else {}))
            behind_other_run = m is modules[-1] and spec['ends']['right'] == 'corner'
            for a, b, deep in depth_pieces(*((m['u0'], length + blind) if behind_other_run else inside_panels(m['u0'], m['u1']))):
                part('carcass', names['carcass'], finish['carcass'], (a, b), (back + FRONT, deep), (bottom, top), **({'varies': True} if unit['top'] == 'door top' else {}))
    for niche in open_niches(modules):
        lining_parts(part, names['lining'], niche, depth)
    for side, m in (('left', modules[0]), ('right', modules[-1])):
        end = spec['ends'][side]
        if end == 'panel':
            u = (0, PANEL) if side == 'left' else (length - PANEL, length)
            for a, b, deep in depth_pieces(*u):
                part('panel', names['end_panel'], finish['end_panel'], (a, b), (FRONT, deep), (below_finish, ceiling), to_suit=True)
            continue
        u = (0, m['u0'] - half) if side == 'left' else (m['u1'] + half, length)
        line = m['u0'] if side == 'left' else length - m['u1']
        for bottom, top, back in joined(tiers(m)):
            follows = m['units'][-1]['top'] == 'door top' and abs(top - m['top']) < 1e-9
            part('filler', names['filler'], finish['filler'], u, (back, back + FRONT), (bottom + half, top - half), end=end, width=line,
                 **({'varies': True} if follows else {}))
    for o in spec.get('openings', []):
        part('opening', names['opening'], 'shadow', (o['left'] * MM, o['right'] * MM), (FRONT, depth), (o['bottom'] * MM, o['top'] * MM))
    strip_above(part, spec, ceiling, [(0 if m is modules[0] else m['u0'], length if m is modules[-1] else m['u1'], m['top']) for m in modules])
    return parts, length


def joined(tiers):
    """Tiers that meet at the same depth, as one: a filler runs past an open niche."""
    out = []
    for bottom, top, back in sorted(tiers):
        if out and abs(out[-1][1] - bottom) < 1e-9 and abs(out[-1][2] - back) < 1e-9: out[-1] = (out[-1][0], top, back)
        else: out.append((bottom, top, back))
    return out


def open_niches(modules):
    """Open units in neighbouring modules at the same heights, as one niche: (u0, u1, bottom, top, lining finish, module edges inside it)."""
    niches = []
    for m in modules:
        for unit in m['units']:
            if unit['face'] != 'open': continue
            key = (unit['bottom'] * MM, unit['top'] * MM, unit['lining'])          # an open niche is never the top row
            last = niches[-1] if niches else None
            if last and last[2:5] == key and abs(last[1] - m['u0']) < 1e-9:
                niches[-1] = (last[0], m['u1'], *key, last[5] + [m['u0']])
            else:
                niches.append((m['u0'], m['u1'], *key, []))
    return niches


def lining_parts(part, name, niche, depth):
    """Bottom, top, back and sides of an open niche, and one divider on each module edge inside it."""
    u0, u1, bottom, top, lining, edges = niche
    inner = (bottom + LINING, top - LINING)
    part('panel', name, lining, (u0, u1), (0, depth), (bottom, bottom + LINING))
    part('panel', name, lining, (u0, u1), (0, depth), (top - LINING, top))
    part('panel', name, lining, (u0 + LINING, u1 - LINING), (depth - LINING, depth), inner)
    for u in (u0, u1 - LINING):
        part('panel', name, lining, (u, u + LINING), (0, depth), inner)
    for e in edges:
        part('panel', name, lining, (e - LINING / 2, e + LINING / 2), (0, depth - LINING), inner)


def vanity_parts(spec, ceiling=None):
    """A wall-hung vanity of drawer columns and the mirror cabinets above it.

    The heights, depths and board sizes are the type's (the VANITY_ and MIRROR_ constants), so every bathroom gets the same
    design; a spec gives the drawer column widths, its ends (free, an end panel the drawers lap, or a filler at a wall) and the
    mirror cabinets as spans along the run."""
    (x0, y0), (x1, y1) = spec['front_line']['from'], spec['front_line']['to']
    length = (abs(x1 - x0) + abs(y1 - y0)) * MM
    names, finish = spec['object_names'], spec['finish']
    half, depth = GAP / 2, VANITY_DEPTH
    parts = []

    def part(kind, name, finish_name, u, d, z, **more):
        parts.append(dict(kind=kind, name=name, finish=finish_name, u=u, d=d, z=z, **more))

    ends = spec['ends']
    spare = length - sum(spec['drawer_columns']) * MM
    filler_ends = [side for side in ends if ends[side] == 'filler']
    assert filler_ends or abs(spare) < 1e-9, 'a vanity without a wall filler has to be exactly its drawer columns long'
    left = spare / len(filler_ends) if ends['left'] == 'filler' else 0
    columns = []
    for w in spec['drawer_columns']:
        columns.append((left, left + w * MM)); left += w * MM
    body = (PANEL if ends['left'] == 'panel' else 0, length - (PANEL if ends['right'] == 'panel' else 0))
    top = VANITY_UNDERSIDE + sum(VANITY_DRAWERS) + HANDLE_GROOVE * len(VANITY_DRAWERS)
    part('carcass', names['carcass'], finish['carcass'], body, (FRONT, depth), (VANITY_UNDERSIDE, top))
    for side in ('left', 'right'):
        u = (0, PANEL) if side == 'left' else (length - PANEL, length)
        if ends[side] == 'panel':
            part('panel', names['end_panel'], finish['carcass'], u, (FRONT, depth), (VANITY_UNDERSIDE, top))
        if ends[side] == 'filler':
            u = (0, columns[0][0] - half) if side == 'left' else (columns[-1][1] + half, length)
            part('filler', names['filler'], finish['fronts'], u, (0, FRONT), (VANITY_UNDERSIDE + half, top - HANDLE_GROOVE - half), end='filler', width=spare / len(filler_ends))
    order = range(len(VANITY_DRAWERS)) if names.get('number_drawers_from', 'bottom') == 'bottom' else range(len(VANITY_DRAWERS))[::-1]
    for c, (u0, u1) in enumerate(columns, 1):
        bottom = VANITY_UNDERSIDE
        for i, height in enumerate(VANITY_DRAWERS):
            n = list(order).index(i) + 1
            part('front', names['drawer'].format(column=c, n=n), finish['fronts'], (u0 + half, u1 - half), (0, FRONT), (bottom + half, bottom + height - half), face='drawers')
            groove = (bottom + height, bottom + height + HANDLE_GROOVE)
            part('shadow', names['groove'].format(column=c, n=n), 'shadow', (u0 + half, u1 - half), (FRONT, 2 * FRONT), groove, groove=True)
            bottom = groove[1]
    cabinets = spec['mirror_cabinets']
    for i, cabinet in enumerate(cabinets):
        c0, c1 = cabinet['from'] * MM, cabinet['to'] * MM
        named = lambda piece: names['cabinet'].format(cabinet=names.get('cabinets', [''])[i], part=piece)
        mirror_cabinet_parts(part, spec, named, c0, c1, cabinet['doors'])
        # Its mirror doors are hinged, so the cabinet nearest a wall gets the wall filler, however tight the drawers below sit.
        bottom, top = MIRROR_CABINET
        front = VANITY_DEPTH - MIRROR_CABINET_DEPTH
        if ends['left'] == 'filler' and i == 0:
            part('filler', named('Filler'), finish['cabinet'], (0, c0), (front, front + FRONT), (bottom, top), end='filler', width=c0, group='mirror cabinet')
        if ends['right'] == 'filler' and i == len(cabinets) - 1:
            part('filler', named('Filler'), finish['cabinet'], (c1, length), (front, front + FRONT), (bottom, top), end='filler', width=length - c1, group='mirror cabinet')
    return parts, length


def mirror_cabinet_parts(part, spec, named, c0, c1, doors):
    """An oak box on the wall with mirror doors, an LED bar down each side of them and a light under it."""
    finish, back_of = spec['finish'], VANITY_DEPTH
    front = back_of - MIRROR_CABINET_DEPTH
    bottom, top = MIRROR_CABINET
    inner_z = (bottom + CABINET_TOP, top - CABINET_TOP)
    inside = c1 - c0 - 2 * CABINET_SIDE
    door = int((inside - 2 * LIGHT_BAR) / doors * 1000 / NOMINAL_STEP) * NOMINAL_STEP / 1000
    bar = (inside - doors * door) / 2
    # Side names and door numbers can run from either end: some of the model's cabinets were named from the other side.
    sides = ('L', 'R') if spec['object_names'].get('sides_named_from', 'left') == 'left' else ('R', 'L')
    boards = spec['finish']['cabinet']
    part('panel', named('Bottom'), boards, (c0, c1), (front, back_of), (bottom, bottom + CABINET_TOP))
    part('panel', named('Top'), boards, (c0, c1), (front, back_of), (top - CABINET_TOP, top))
    part('panel', named(f'Side {sides[0]}'), boards, (c0, c0 + CABINET_SIDE), (front, back_of), inner_z)
    part('panel', named(f'Side {sides[1]}'), boards, (c1 - CABINET_SIDE, c1), (front, back_of), inner_z)
    part('carcass', named('Back'), finish['cabinet_inside'], (c0 + CABINET_SIDE, c1 - CABINET_SIDE), (back_of - CABINET_BACK, back_of), inner_z)
    for side, (u0, u1) in zip(sides, ((c0 + CABINET_SIDE, c0 + CABINET_SIDE + bar), (c1 - CABINET_SIDE - bar, c1 - CABINET_SIDE))):
        part('fitting', named(f'Light Bar {side}'), 'opal diffuser', (u0, u1), (front, front + LIGHT_BAR_DIFFUSER), inner_z)
        part('carcass', named(f'Light Bar Back {side}'), finish['cabinet_inside'], (u0, u1), (front + LIGHT_BAR_DIFFUSER, back_of - CABINET_BACK), inner_z)
    door_z = ((bottom + top - MIRROR_DOOR_HEIGHT) / 2, (bottom + top + MIRROR_DOOR_HEIGHT) / 2)
    first = c0 + CABINET_SIDE + bar
    numbers = range(1, doors + 1) if sides[0] == 'L' else range(doors, 0, -1)
    half = GAP / 2
    for k, n in zip(range(doors), numbers):
        u = (first + k * door + half, first + (k + 1) * door - half)
        z = (door_z[0] + half, door_z[1] - half)
        part('front', named(f'Door Mirror {n}'), 'mirror', u, (front, front + MIRROR), z, face='doors', group='mirror cabinet')
        part('panel', named(f'Door {n}'), finish['cabinet_inside'], u, (front + MIRROR, front + MIRROR + DOOR_BOARD), z)
    width, thick = UNDER_LIGHT
    part('fitting', named(spec['object_names'].get('under_light', 'Under Light Strip')), 'opal diffuser', (first, first + doors * door), (front + width / 2, front + 1.5 * width), (bottom - thick, bottom))


def rows_from(spec, parts):
    (x0, y0), (x1, y1) = spec['front_line']['from'], spec['front_line']['to']
    length = (abs(x1 - x0) + abs(y1 - y0)) * MM
    ax, ay = (x1 - x0) * MM / length, (y1 - y0) * MM / length          # along the run, left to right
    dx, dy = -ay, ax                                                    # from the door face to the wall
    floor = finished_floor(spec)
    rows = []
    for p in parts:
        xs = sorted(x0 * MM + ax * u + dx * d for u, d in zip(p['u'], p['d']))
        ys = sorted(y0 * MM + ay * u + dy * d for u, d in zip(p['u'], p['d']))
        box = [xs[0], ys[0], floor + p['z'][0], xs[1], ys[1], floor + p['z'][1]]
        rows.append({'run': spec['run'], 'room': spec['room'], 'kind': p['kind'], 'o': p['name'], 'm': RENDER_MATERIAL[p['finish']], 'b': [round(v, 4) for v in box]}
                    | ({'top': 'to suit'} if p.get('to_suit') else {}) | ({'height': 'to suit'} if p.get('varies') else {})
                    | ({'strip_height': p['strip_height']} if 'strip_height' in p else {}))
    return rows


def rule_breaks(spec, parts, length, ceiling):
    """(rule, what is wrong) for every house rule the run breaks."""
    near = lambda a, b: abs(a - b) < 1e-6
    mm = lambda v: round(v * 1000, 1)
    half, out = GAP / 2, []
    fronts = [p for p in parts if p['kind'] == 'front' and 'group' not in p]
    fillers = [p for p in parts if p['kind'] == 'filler']
    grooves = [p for p in parts if p.get('groove')]
    columns = {}
    for p in fronts + [f for f in fillers if 'group' not in f]: columns.setdefault(p['u'], []).append(p)
    edges = sorted(columns)
    is_filler = lambda u: columns[u][0]['kind'] == 'filler'
    if spec['ends']['left'] == 'panel' and not near(edges[0][0], half):
        out.append(('exposed end', f'the first front starts {mm(edges[0][0])} from the end, so it does not lap the end panel'))
    if spec['ends']['right'] == 'panel' and not near(edges[-1][1], length - half):
        out.append(('exposed end', f'the last front stops {mm(length - edges[-1][1])} from the end, so it does not lap the end panel'))
    for (a0, a1), (b0, b1) in zip(edges, edges[1:]):
        if not near(b0 - a1, GAP): out.append(('gaps', f'{mm(b0 - a1)} between fronts at {mm(a1)} along the run'))
    first = edges[0][0] - (0 if is_filler(edges[0]) else half)
    last = edges[-1][1] + (0 if is_filler(edges[-1]) else half)
    if not near(first, 0) or not near(last, length): out.append(('panel edge', f'fronts cover {mm(first)} to {mm(last)} of {mm(length)}, leaving an edge showing'))
    for u, stack in columns.items():
        stack.sort(key=lambda p: p['z'])
        for a, b in zip(stack, stack[1:]):
            gap = b['z'][0] - a['z'][1]
            handle = any(g['u'] == u and near(g['z'][0], a['z'][1] + half) and near(g['z'][1], b['z'][0] - half) for g in grooves)
            if gap < OPEN_BETWEEN_TIERS and not near(gap, GAP) and not handle: out.append(('gaps', f"{mm(gap)} between {a['name']} at {mm(a['z'][1])} and the front above"))
        if stack[0]['z'][0] < OPEN_BETWEEN_TIERS + PLINTH and not near(stack[0]['z'][0], PLINTH + half):
            out.append(('plinth', f"{stack[0]['name']} starts {mm(stack[0]['z'][0] - half)} above the floor"))
        if spec['type'] in TYPES_WITH_DOOR_TOP:
            top, line = stack[-1]['z'][1] + half, door_top(spec, ceiling)
            # a column may stop short of the door line only where its top box was too low to build
            if not near(top, line) and not (top < line and line - top < MIN_TOP_BOX):
                out.append(('door top', f"{stack[-1]['name']} tops out at {mm(top)}, not {mm(line)}"))
    for p in fronts + [p for p in parts if p['kind'] == 'front' and 'group' in p]:
        w, h = p['u'][1] - p['u'][0] + GAP, p['z'][1] - p['z'][0] + GAP
        where = f"at {mm(p['u'][0] - half)} along the run"
        if h - GAP > MAX_DOOR_HEIGHT + 1e-6: out.append(('door height', f"{p['name']} {where} is {mm(h - GAP)} tall"))
        if p['face'] == 'doors' and w > MAX_HINGED_WIDTH + 1e-6: out.append(('door width', f"{p['name']} {where} is a {mm(w)} hinged door"))
        if p.get('varies') and h < MIN_TOP_BOX - 1e-9: out.append(('top box', f"{p['name']} {where} is {mm(h)} high, under {mm(MIN_TOP_BOX)}"))
        for size in ((w,) if p.get('varies') else (w, h)):       # a top box's height follows the ceiling, so it keeps no step
            if not near(mm(size) % NOMINAL_STEP, 0) and not near(mm(size) % NOMINAL_STEP, NOMINAL_STEP):
                out.append(('nominal size', f"{p['name']} {where} has a nominal size of {mm(size)}"))
    hinged_level = [p for p in parts if p['kind'] == 'front']

    def meets_hinged_door(filler):
        """Whether the front nearest a wall filler, at its heights, is a hinged door: the rule is for doors that swing against a wall."""
        level = [f for f in hinged_level if min(f['z'][1], filler['z'][1]) > max(f['z'][0], filler['z'][0])]
        reach = lambda f: min(abs(f['u'][0] - filler['u'][1]), abs(filler['u'][0] - f['u'][1]))
        nearest = min(level, key=reach, default=None)
        return nearest is not None and nearest['face'] == 'doors'

    for p in fillers:
        if p['end'] != 'corner' and not meets_hinged_door(p): continue
        rule, want = ('corner', CORNER_STRIP) if p['end'] == 'corner' else ('filler', FILLER)
        fits = near(p['width'], want) if rule == 'corner' else FILLER - 1e-6 <= p['width'] <= MAX_FILLER + 1e-6
        if not fits: out.append((rule, f"{p['name']} is {mm(p['width'])} wide, not {mm(want)}" + ('' if rule == 'corner' else f' to {mm(MAX_FILLER)}')))
        if p['finish'] != spec['finish']['fronts']: out.append((rule, f"{p['name']} is {p['finish']}, the doors are {spec['finish']['fronts']}"))
    if spec['ends']['right'] == 'corner' and not spec.get('blind_corner'):
        out.append(('corner', 'the run ends at an internal corner without a blind corner unit'))
    for p in parts:
        if p['kind'] == 'strip':
            if not near(p['d'][0], STRIP_SETBACK): out.append(('strip', f"{p['name']} is set back {mm(p['d'][0])}"))
            if p['finish'] != STRIP_FINISH: out.append(('strip', f"{p['name']} is {p['finish']}"))
    return out


def house_rules(spec, parts, length, ceiling):
    """The rule breaks the spec does not excuse, the exceptions it uses, and the exceptions it no longer needs."""
    breaks = rule_breaks(spec, parts, length, ceiling)
    excused = {e['rule']: e['reason'] for e in spec.get('exceptions', [])}
    broken = {rule for rule, _ in breaks}
    return ([f"{spec['run']}: {rule}: {what}" for rule, what in breaks if rule not in excused],
            [f"{spec['run']}: {rule}: {what}. Reason: {excused[rule]}" for rule, what in breaks if rule in excused],
            [f"{spec['run']}: exception for '{rule}' is not needed" for rule in excused if rule not in broken])


PARTS = {'wardrobe': wardrobe_parts, 'tiered': tiered_parts, 'vanity': vanity_parts}
TYPES_WITH_DOOR_TOP = ('wardrobe', 'tiered')    # a vanity and its mirror cabinets stand on their own heights
KNOWN_DEFECTS = 'known_defects.json'


def load_specs():
    return [json.load(open(os.path.join(SPECS, f))) for f in sorted(os.listdir(SPECS)) if f.endswith('.json') and f != KNOWN_DEFECTS]


def known_defects():
    return json.load(open(os.path.join(SPECS, KNOWN_DEFECTS)))


def generate(ceilings=None):
    """Rows per run for every run that has a spec, and what the house rules say about them.

    ceilings: {run: ceiling above its finished floor, in metres}, for the Blender builder. A run not in it, and every run
    when it is left out, is generated at its reference ceiling: the rows the drawings are made from."""
    rows, report = {}, {'breaks': [], 'exceptions': [], 'unused_exceptions': []}
    for spec in load_specs():
        ceiling = (ceilings or {}).get(spec['run'], reference_ceiling(spec))
        parts, length = PARTS[spec['type']](spec, ceiling)
        rows[spec['run']] = rows_from(spec, parts)
        for key, found in zip(report, house_rules(spec, parts, length, ceiling)): report[key] += found
    return rows, report


def differences(generated, rows, tol=0.001):
    """Where the rows on file differ from the generated ones: every generated box needs its own box on file, same run, kind, name and material."""
    out = []
    for run, made in generated.items():
        unused = [r for r in rows if r['run'] == run]
        if len(unused) != len(made):
            out.append(f'{run}: {len(made)} rows from the spec, {len(unused)} on file'); continue
        for g in made:
            key = lambda r: (r['kind'], r['o'], r['m'], r['room'], r.get('top'), r.get('height'), r.get('strip_height'))
            same = [r for r in unused if key(r) == key(g)]
            move = lambda r: max(abs(p - q) for p, q in zip(g['b'], r['b']))
            nearest = min(same, key=move, default=None)
            if nearest is None or move(nearest) > tol + 1e-9:
                out.append(f"{run}: {g['kind']} {g['o']} {g['b']} -> " + ('nothing on file' if nearest is None else f"{nearest['b']} ({move(nearest) * 1000:.1f} mm)")); continue
            unused.remove(nearest)
    return out


def write_rows(doc, generated):
    lines = lambda items: '[\n' + ',\n'.join('  ' + json.dumps(i, ensure_ascii=False) for i in items) + '\n ]'
    rows, written = [], set()
    for r in doc['rows']:
        if r['run'] not in generated:
            rows.append(r)
        elif r['run'] not in written:
            rows += generated[r['run']]; written.add(r['run'])
    for run in generated:
        if run not in written: rows += generated[run]
    with open(ROWS_FILE, 'w') as f:
        f.write('{\n "rows": ' + lines(rows) + ',\n "unassigned": ' + lines(doc['unassigned']) + '\n}\n')


if __name__ == '__main__':
    doc = json.load(open(ROWS_FILE))
    made, report = generate()
    if '--report' in sys.argv[1:]:
        import frozen_rules
        print(json.dumps(dict(report, differences=differences(made, doc['rows']), generated=sorted(made), **frozen_rules.against_known_defects()))); sys.exit(0)
    for kind, lines in report.items():
        for line in lines: print(f'{kind}: {line}')
    if '--check' in sys.argv[1:]:
        diffs = differences(made, doc['rows'])
        print('\n'.join(diffs) if diffs else f'rows on file match the specs ({", ".join(made)})')
        sys.exit(1 if diffs or report['breaks'] or report['unused_exceptions'] else 0)
    write_rows(doc, made)
    print('rewrote ' + ', '.join(made))
