"""Joinery rows from the run specs in specs/: the boxes sheets/joinery_sheets.py draws.

usage: python generators/joinery_rows.py           rewrite the rows of every run that has a spec, in sheets/joinery_patched.json
       python generators/joinery_rows.py --check   only report where the rows in that file differ from the specs
       python generators/joinery_rows.py --report  the same, with the house-rule findings, as JSON for the tests

A spec is in millimetres, heights above the finished floor of its storey. `front_line` is the face of the doors,
from the left end to the right end as you face the run; the run is `depth` deep from that line to the wall.
A spec records intended sizes. The house rules below are applied here and checked on every run; a spec breaks one
only through an entry in its `exceptions` list: {"rule": ..., "reason": ...}.
"""
import functools, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'sheets'))
from levels import FINISHED_FLOOR, SLAB_TOP  # noqa: E402

SPECS = os.path.join(ROOT, 'specs')
DRAWER_BOXES = os.path.join(SPECS, 'hardware', 'legrabox.json')
ROWS_FILE = os.path.join(ROOT, 'sheets', 'joinery_patched.json')
SHEETS_FILE = os.path.join(ROOT, 'sheets', 'joinery_sheets.json')

MM = 0.001

# House rules. A spec that needs to break one says so under "exceptions", with a reason.
GAP = 0.003                 # between fronts; each front gives up half
FILLER = 0.030              # at a wall, in the door finish; scribed on site, so it also takes what the modules leave over
MAX_FILLER = 0.050
PLINTH = 0.100
PLINTH_FINISH = 'black'
DOOR_TOP_MAX = 2.800        # door tops sit the strip below the ceiling, and never higher than this above the floor
STRIP_HEIGHT = 0.100        # the strip above the doors; a spec sets its own with `strip_height` (mm). Mike: never taller
STRIP_MAX = 0.200           # Mike: a gap this high or less over the door top is all strip; above it, a strip at its height and a bulkhead by others
STRIP_TOLERANCE = 0.005     # a strip taller than STRIP_MAX (or its own height, if more) by more than this breaks the strip rule
MIN_TOP_BOX = 0.250         # a top box lower than this is left out: the strip comes down to the row below it and breaks the strip rule
MAX_DOOR_HEIGHT = 2.700
MAX_HINGED_WIDTH = 0.600     # a side-hinged door; lift-up flaps and drawers have no limit
FULL_HEIGHT = 2.000          # a door taller than this is full height, and narrower:
MAX_FULL_HEIGHT_WIDTH = 0.500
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
SHELF_BOARD, SHELF = 0.030, 0.020   # open corner shelves: the bottom and top boards, and the shelf between
LED_STRIP = (0.015, 0.006)          # under a shelf in an open niche: depth and thickness
LED_INSET, LED_FROM_BACK = 0.040, 0.025   # from the niche's sides, and from its back to the strip's back edge
GRILLE_PROUD = 0.006                # an AC grille in the strip stands this far in front of it

# Shadow gaps: the handleless rail's channel and the gaps round a vent panel share one detail (shadow_gap).
RAIL = {'height': 30, 'depth': 25, 'finish': 'matt black', 'up_to': 'base top'}     # mm; a run with "handle": "rail" may override any of them under "rail"
SKIN = 0.002                # a shadow gap's lining or back wall, drawn as a skin inside the gap
VENT_LINING = 'matt black'
CLEAT = (0.018, 0.040)      # the battens a vent panel clips to, one each side of the housing: thickness, depth
APPLIANCES = os.path.join(SPECS, 'hardware', 'appliances.json')
CEILING_PLANS = os.path.join(SPECS, 'ceiling_plans')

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

# Coat hooks: a plate on an arm off the back panel. (width, depth, height) in metres.
HOOK_PLATE, HOOK_ARM = (0.024, 0.015, 0.045), (0.016, 0.060, 0.016)
HOOK_ARM_ABOVE = 0.007      # the arm's underside above the plate's
HOOK_PLATE_OVER_ARM = 0.005

# The walk-in type: an oak frame of uprights to the floor, modules with open hanging space under a hat shelf, and white top doors.
WALKIN_PLINTH = 0.080       # under the oak bottom board, so that the low zone starts at 100
WALKIN_BOARD, WALKIN_BACK = 0.020, 0.010
WALKIN_SHOE_SHELF, WALKIN_LOW_SHELF = 0.400, 0.700     # tops of the boards
WALKIN_RAIL, WALKIN_RAIL_DIAMETER = 1.840, 0.025       # centre above the floor; centred in the carcass's depth
WALKIN_LED = (0.012, 0.008, 0.053, 0.020)   # depth, thickness, back from the door face, in from the uprights

def sheet_of(run):
    return next(sh for sh in json.load(open(SHEETS_FILE))['sheets'] if run in sh['runs'])


def finished_floor(spec):
    """A sheet can set its own floor, where a room's finish differs from its storey's (the WC's tiles)."""
    return sheet_of(spec['run']).get('finished_floor', FINISHED_FLOOR[spec['storey']])


def strip_height(spec):
    return spec.get('strip_height', STRIP_HEIGHT * 1000) * MM


@functools.lru_cache(maxsize=None)
def ceiling_plan(name):
    """(slab, items) of a set in specs/ceiling_plans: the slab underside, and each beam (structure) and soffit (a bulkhead by others) as
    (name, plan box (x0, y0, x1, y1), underside), in metres, heights above the finished floor."""
    given = json.load(open(os.path.join(CEILING_PLANS, name + '.json')))
    items = tuple((i['name'], tuple(v * MM for v in (i['x'][0], i['y'][0], i['x'][1], i['y'][1])), i['underside'] * MM)
                  for key in ('beams', 'soffits') for i in given.get(key, []))
    return given['slab'] * MM, items


def ceiling_plan_items(spec):
    """(name, (u0, u1), (d0, d1), underside) of each item of the run's `ceiling_plan`: along the run from its left end, and back
    from its front line. Empty for a run that declares none."""
    if 'ceiling_plan' not in spec: return []
    (x0, y0), (x1, y1) = spec['front_line']['from'], spec['front_line']['to']
    length = (abs(x1 - x0) + abs(y1 - y0)) * MM
    ax, ay = (x1 - x0) * MM / length, (y1 - y0) * MM / length
    out = []
    for name, (bx0, by0, bx1, by1), under in ceiling_plan(spec['ceiling_plan'])[1]:
        corners = [(x - x0 * MM, y - y0 * MM) for x in (bx0, bx1) for y in (by0, by1)]
        us, ds = [x * ax + y * ay for x, y in corners], [y * ax - x * ay for x, y in corners]
        out.append((name, (min(us), max(us)), (min(ds), max(ds)), under))
    return out


def ceiling_over(spec, ceiling, u, d):
    """(height, names): the lowest of the ceiling and the run's beams and soffits over the stretch u and depths d of the run, and the
    items at that height."""
    over = [(h, n) for n, iu, idp, h in ceiling_plan_items(spec) if span_overlap(u, iu) > 1e-6 and span_overlap(d, idp) > 1e-6 and h < ceiling - 1e-9]
    low = min((h for h, _ in over), default=ceiling)
    return low, [n for h, n in over if abs(h - low) < 1e-9]


def span_overlap(a, b):
    return min(a[1], b[1]) - max(a[0], b[0])


def door_top_cap(spec):
    """The highest a door top may be: DOOR_TOP_MAX, or under a declared ceiling plan the slab less the strip (Mike, 12 Dec: the
    kitchen's cupboards go up to the slab)."""
    return DOOR_TOP_MAX if 'ceiling_plan' not in spec else ceiling_plan(spec['ceiling_plan'])[0] - strip_height(spec)


def door_top(spec, ceiling):
    return min(ceiling - strip_height(spec), door_top_cap(spec))


def joinery_top(spec, ceiling):
    """Where the joinery stops: at the ceiling where it is at most STRIP_MAX over the door top, so the strip takes the whole gap;
    under a higher ceiling at the strip's height over the door top, with a plasterboard bulkhead by others above it."""
    top = door_top(spec, ceiling)
    return ceiling if ceiling - top <= STRIP_MAX + 1e-9 else top + strip_height(spec)


def tallest_strip(spec):
    return max(STRIP_MAX, strip_height(spec))


def reference_ceiling(spec):
    """The ceiling the drawings are generated for. No ceiling is known: this is the one ceiling where the strip is exactly
    its height and the doors reach the cap, so every size that depends on the ceiling is drawn at its largest and printed to suit.
    Under a declared ceiling plan it is the slab: the beams and soffits under it are declared too."""
    return door_top_cap(spec) + strip_height(spec)


def lines_of(spec):
    """The heights a spec's units may name instead of giving a number: runs that have to line up read one shared set, specs/lines/<name>.json."""
    return json.load(open(os.path.join(SPECS, 'lines', spec['lines'] + '.json')))['heights'] if 'lines' in spec else {}


def level(spec):
    """A height from a spec, in mm or the name of one of its lines, in metres."""
    named = lines_of(spec)
    return lambda v: named[v] * MM if isinstance(v, str) else v * MM


def top_row(units, doors_top, at=lambda v: v * MM):
    """(unit, bottom, top) for each unit of a module. The unit whose top is "door top" is the only one the ceiling moves;
    when it would be lower than MIN_TOP_BOX it is left out and the strip comes down to the unit below."""
    out = [(u, at(u['bottom']), doors_top if u['top'] == 'door top' else at(u['top'])) for u in units]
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
    'matt black': 'Matt Black',
    'mirror': 'Mirror',
    'opal diffuser': 'LED Diffuser Opal',
    'shadow': 'Gap Shadow',
    'black steel': 'Black Steel',
    'led strip': 'LED Strip Opal',
}

# The builder makes any of these the model lacks; one already in the file keeps its own settings.
MADE_MATERIALS = {'Matt Black': {'base_color': (0.012, 0.012, 0.012), 'roughness': 0.6},
                  'Drawer Grey': {'base_color': (0.42, 0.42, 0.42), 'roughness': 0.45}}


def wardrobe_parts(spec, ceiling):
    """A straight run of single full-height doors, from the plinth to the door top: end panel at the left, filler at the right wall.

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
        m['top'] = doors_top
        part('front', names['door'].format(n=n), finish['fronts'], (m['u0'] + half, m['u1'] - half), (0, FRONT), (fronts_bottom, doors_top - half), face=m['face'], varies=True,
             hinge=m['hinge'])
    pull_z = (PULL_CENTRE - PULL_LENGTH / 2, PULL_CENTRE + PULL_LENGTH / 2)
    for n, m in enumerate(numbered, 1):
        if m['hinge'] == 'left':
            edge = m['u1'] - half - PULL_INSET; u = (edge - PULL_WIDTH, edge)
        else:
            edge = m['u0'] + half + PULL_INSET; u = (edge, edge + PULL_WIDTH)
        part('fitting', names['pull'].format(n=n), finish['pulls'], u, (-PULL_PROUD, 0), pull_z)
    part('carcass', names['carcass'], finish['carcass'], (PANEL, length), (FRONT, depth), (PLINTH, max(m['top'] for m in modules)), varies=True)
    part('panel', names['end_panel'], finish['end_panel'], (0, PANEL), (FRONT, depth), (below_finish, joinery_top(spec, ceiling)), to_suit=True)
    part('plinth', names['plinth'], PLINTH_FINISH, (PANEL, length), (PLINTH_SETBACK, PLINTH_SETBACK + PLINTH_FACE), (below_finish, PLINTH))
    part('filler', names['filler'], finish['filler'], (left + half, length), (0, FRONT), (fronts_bottom, modules[-1]['top'] - half), end='filler', width=length - left,
         varies=True)
    strip_above(part, spec, ceiling, [(0 if m is modules[0] else m['u0'], length if m is modules[-1] else m['u1'], m['top']) for m in modules])
    return parts, length


def closed_free_ends(spec):
    """The free ends whose plinth and strip turn the corner and run back to the wall, so the end does not stand on legs or
    show the space over the units: every free end unless the spec sets close_free_ends to false."""
    return [side for side in ('left', 'right') if spec['ends'][side] == 'free' and spec.get('close_free_ends', True)]


def return_span(side, length, setback, thick):
    """The u span of a plinth or strip return across an end, set back from it as the plinth or strip is from the fronts.
    The piece along the front stops at the return's inner face."""
    return (setback, setback + thick) if side == 'left' else (length - setback - thick, length - setback)


def strip_above(part, spec, ceiling, spans):
    """The strip from the top of the units to the joinery top, one piece per stretch at the same height, plane and finish: where
    a top box is left out the strip comes down to the row below. Its top is to suit; the builder scribes it under a beam.

    spans: (u0, u1, bottom), or (u0, u1, bottom, plane, own finish, turn finish) where the doors under it stand `plane` back from
    the front line (wall units shallower than a tall unit beside them). The strip is set back from those doors, in the run's strip
    finish unless the unit has a finish of its own (Mike: the oak runs to the ceiling). Where the plane steps, the piece further
    forward turns back to the other, in the turn finish of the unit under it."""
    pieces = []
    for span in spans:
        u0, u1, bottom, plane, own, turn = (*span, 0, None, None)[:6]
        if pieces and abs(pieces[-1][1] - u0) < 1e-9 and abs(pieces[-1][2] - bottom) < 1e-9 and abs(pieces[-1][3] - plane) < 1e-9 and pieces[-1][4] == own:
            pieces[-1][1] = u1
        else: pieces.append([u0, u1, bottom, plane, own, turn])
    steps = []
    for a, b in zip(pieces, pieces[1:]):
        if abs(a[1] - b[0]) > 1e-9 or abs(a[3] - b[3]) < 1e-9: continue
        ahead, behind = (a, b) if a[3] < b[3] else (b, a)
        steps.append(((a[1] - STRIP, a[1]) if ahead is a else (b[0], b[0] + STRIP), ahead, behind))
    for u, ahead, _ in steps:     # the piece along the front stops at the return's inner face
        if ahead[1] == u[1]: ahead[1] = u[0]
        else: ahead[0] = u[1]
    for u0, u1, bottom, plane, own, _ in pieces:
        strip_piece(part, spec, ceiling, (u0, u1), (plane + STRIP_SETBACK, plane + STRIP_SETBACK + STRIP), bottom, plane, own)
    for u, ahead, behind in steps:
        strip_piece(part, spec, ceiling, u, (ahead[3] + STRIP_SETBACK, behind[3] + STRIP_SETBACK), ahead[2], ahead[3], ahead[5])


def strip_piece(part, spec, ceiling, u, d, bottom, plane=0, own=None):
    """ceiling: a height, or ceiling(u, plane) where it changes along the run (under a declared ceiling plan)."""
    over = ceiling(u, plane) if callable(ceiling) else ceiling
    part('strip', spec['object_names']['strip'], own or spec['finish']['strip'], u, d, (bottom, joinery_top(spec, over)), to_suit=True,
         strip_height=strip_height(spec), plane=plane, **({'unit_finish': own} if own else {}))


def strip_return(part, spec, ceiling, u, deep, bottom, plane=0, own=None):
    strip_piece(part, spec, ceiling, u, (plane + STRIP_SETBACK, deep), bottom, plane, own)


def appliances():
    return json.load(open(APPLIANCES))['appliances']


def over_appliance(units):
    """A module's units with "appliance top" made the height of the module's appliance, from the appliance data: a unit over a
    freestanding appliance follows its model, not a line."""
    if not any('appliance top' in (u['bottom'], u['top']) for u in units): return units
    height = appliances()[next(u['appliance'] for u in units if u['face'] == 'appliance')]['height']
    return [u | {k: height for k in ('bottom', 'top') if u[k] == 'appliance top'} for u in units]


def rail_of(spec):
    """The handleless rail of a run with "handle": "rail" ({height, depth} in metres, finish, up_to: the line a door or drawer
    front must stop at or under to take it, and plane: how far behind the door face the channel's back wall stands, `depth`
    behind the back of the fronts), else None."""
    if spec.get('handle') != 'rail': return None
    given = RAIL | spec.get('rail', {})
    return {'height': given['height'] * MM, 'depth': given['depth'] * MM, 'finish': given['finish'], 'up_to': given['up_to'],
            'plane': FRONT + given['depth'] * MM}


def shadow_gap(part, name, finish, u, z, linings, **more):
    """A shadow gap from z[0] to z[1]: dark, recessed behind the fronts, lined in `finish` on the surfaces that bound it. linings
    maps 'back' (a wall closing it), 'top' (the surface over it) and 'bottom' (the surface under it) to the (from, to) each covers,
    back from the face. Each lining is a skin inside the gap, so the gap's size is to the surfaces it lines. Every piece carries the
    gap's heights, for the house rules and the sheets."""
    z0, z1 = z
    heights = {'back': z, 'top': (z1 - SKIN, z1), 'bottom': (z0, z0 + SKIN)}
    for where, d in linings.items():
        part('shadow', name, finish, u, d, heights[where], groove=True, shadow_gap=z, lining=where, **more)


FRONT_FACES = ('doors', 'drawers', 'flap', 'fixed')     # fixed: a panel set in with the fronts that does not open
FILLER_ENDS = ('filler', 'against fronts')
NOTHING_BUILT_AT = ('free', 'covered')    # covered: closed by something not ours, named in covered_by
# How far the plinth and the strip go past an end, to meet the plinth and strip of the run round the corner.
PLINTH_REACH = {'corner': PLINTH_SETBACK + PLINTH_FACE, 'against fronts': PLINTH_SETBACK}
STRIP_REACH = {'corner': STRIP_SETBACK + STRIP, 'against fronts': STRIP_SETBACK}


HOBS = ('venting', 'induction')


def with_hob_choice(spec):
    """Mike, 12 Dec: the hob module's `hob` sets what goes with the hob. An induction hob takes an extractor in the bottom of the
    cupboard over it and an inner drawer behind its upper drawer front; a venting hob takes neither. The spec gives them only
    through this switch."""
    if not any('hob' in m for m in spec.get('modules', [])): return spec
    spec = json.loads(json.dumps(spec))
    for m in spec['modules']:
        if 'hob' not in m: continue
        assert m['hob'] in HOBS and m.get('fixture') == 'hob', f"a hob module's hob is one of {HOBS}"
        cupboard = m['units'][-1]
        top_drawer = next((u for u in m['units'] if u['face'] == 'drawers' and u['top'] == 'base top'), {})
        assert 'houses' not in cupboard and 'inner_drawer' not in top_drawer, 'the hob switch sets the extractor and inner drawer'
        if m['hob'] == 'induction':
            assert cupboard['face'] == 'doors' and top_drawer, 'an induction hob takes a cupboard over it and an upper drawer under it'
            cupboard['houses'], top_drawer['inner_drawer'] = 'extractor', True
    return spec


def tiered_parts(spec, ceiling):
    """A run whose modules stack units of their own heights and depths: base and wall units, tall units, doors, drawers and
    lift-up flaps, appliance openings, open niches lined in their own finish.

    Each end is a filler at a wall, a corner strip where the run meets another run's door face, a filler against another run's
    door face where that run has the corner strip, an end panel the last door laps, free (open to the room: on a fitted run its
    plinth and strip return to the wall, unless close_free_ends is false), or covered by
    something built by others (covered_by says what), which closes it."""
    spec = with_hob_choice(spec)
    (x0, y0), (x1, y1) = spec['front_line']['from'], spec['front_line']['to']
    length = (abs(x1 - x0) + abs(y1 - y0)) * MM
    depth, doors_top, at = spec['depth'] * MM, door_top(spec, ceiling), level(spec)
    below_finish = SLAB_TOP[spec['storey']] - FINISHED_FLOOR[spec['storey']]
    names, finish = spec['object_names'], spec['finish']
    freestanding = spec.get('freestanding', False)
    half = GAP / 2
    parts = []

    def part(kind, name, finish_name, u, d, z, **more):
        parts.append(dict(kind=kind, name=name, finish=finish_name, u=u, d=d, z=z, **more))

    ends = spec['ends']
    spare = length - sum(m['width'] for m in spec['modules']) * MM - CORNER_STRIP * list(ends.values()).count('corner')
    filler_ends = [side for side in ends if ends[side] in FILLER_ENDS]
    assert filler_ends or abs(spare) < 1e-9, 'a run fixed between two surfaces needs a wall filler to take what the modules leave over'
    # A run fixed between two surfaces gives its leftover to the wall filler, never to a door. An end panel sits behind the door that laps it.
    end_width = {side: CORNER_STRIP if ends[side] == 'corner' else spare / len(filler_ends) if ends[side] in FILLER_ENDS else 0 for side in ends}
    modules, left = [], end_width['left']
    for m in spec['modules']:
        modules.append(dict(m, u0=left, u1=left + m['width'] * MM, units=over_appliance(m['units']))); left += m['width'] * MM
    blind = spec.get('blind_corner', 0) * MM
    blind_side = next((side for side in ('right', 'left') if ends[side] == 'corner'), None) if blind else None

    pull = spec.get('finger_pull', 0) * MM

    def hangs(built):
        """The lowest door of each tier over a gap, by unit: it hangs `finger_pull` below its carcass as a finger pull. A door with
        a front or an appliance under it in the same stack does not."""
        return {id(u): pull for i, (u, b, _) in enumerate(built) if pull and i and u['face'] in HINGED_FACES and b - built[i - 1][2] > 1e-9}

    base_only = lambda m: m['units'][-1]['top'] != 'door top'      # nothing above it: no strip, no bulkhead (kitchen-north, under the window)
    rail = rail_of(spec)
    assert not (rail and spec.get('back_to_back')), 'a rail on a back-to-back run is not built'
    if rail: rail['up_to'] = at(rail['up_to'])

    def rail_tier(m):
        """The units the rail runs over (Mike): every door or drawer unit whose top is at or under the rail's line, the top of the
        base units: the drawers or door under an oven take it like their neighbours. A tall unit takes none: one whose doors
        split on the rail's line, another hinged front standing on the one below."""
        if any(abs(b - rail['up_to']) < 1e-9 and u['face'] in HINGED_FACES for u, b, _ in m['built']): return []
        return [(u, b, t) for u, b, t in m['built'] if u['face'] in ('doors', 'drawers') and t <= rail['up_to'] + 1e-9]

    upper_reach = spec['uppers_to_wall']['width'] * MM if 'uppers_to_wall' in spec else 0
    upper_end = next((side for side in ('left', 'right') if ends[side] == 'corner'), None) if upper_reach else None

    def door_line_span(m):
        """The stretch a module's top unit fronts: its own, and on past the corner where its wall units run on to the wall."""
        if upper_end == 'right' and m is modules[-1]: return m['u0'], m['u1'] + upper_reach
        if upper_end == 'left' and m is modules[0]: return m['u0'] - upper_reach, m['u1']
        return m['u0'], m['u1']

    def door_plane(unit):
        back = depth - unit.get('depth', spec['depth']) * MM
        return back, back + FRONT

    def ceiling_at(u, plane):
        return ceiling_over(spec, ceiling, u, (plane, plane + FRONT))[0]

    def module_door_top(m):
        """Mike, 12 Dec: a top unit stops under the lowest beam or soffit over any of its fronts, so its doors stay one height."""
        unit = m['units'][-1]
        if unit['top'] != 'door top': return doors_top
        return door_top(spec, ceiling_over(spec, ceiling, door_line_span(m), door_plane(unit))[0])

    for m in modules:
        m['built'] = top_row(m['units'], module_door_top(m), at)
        m['top'] = m['built'][-1][2]
        m['hang'] = hangs(m['built'])
        m['channel'] = {id(u): rail['height'] for u, _, _ in rail_tier(m)} if rail else {}

    def rail_steps(m, bottom, top):
        """((z0, z1), how far back from the door face) of each piece of a module's side, from bottom to top: at the door face's
        back, but stepped back behind each channel of the rail to its back wall."""
        channels = sorted((t - m['channel'][id(u)], t) for u, _, t in m['built'] if id(u) in m['channel'])
        out, z = [], bottom
        for a, b in channels:
            if a > z + 1e-9: out.append(((z, a), FRONT))
            out.append(((a, b), rail['plane'] + SKIN)); z = b
        return out + ([((z, top), FRONT)] if top > z + 1e-9 else [])

    def front_z(m, unit, bottom, top):
        """A front's bottom and top, and the edges that give up no gap: each sits half a gap inside its line, but an edge hanging
        below the carcass as a finger pull, or along a channel of the rail, sits on its own line. A channel takes the top of
        each front under the rail, and the gap under every front but the lowest."""
        channel = m['channel'].get(id(unit))
        lowest = next((u for u, _, _ in m['built'] if id(u) in m['channel']), None)
        no_gap = []
        if id(unit) in m['hang']: z0 = bottom - m['hang'][id(unit)]; no_gap.append('bottom')
        elif channel and unit is not lowest: z0 = bottom; no_gap.append('bottom')
        else: z0 = bottom + half
        if channel: z1 = top - channel; no_gap.append('top')
        else: z1 = top - half
        return z0, z1, no_gap

    def named(key, m, unit=None):
        """An object name: a unit's own, else its module's, else the run's."""
        if unit and key == 'door' and 'name' in unit: return unit['name']
        for scope in (unit or {}, m):
            if 'object' in scope: return scope['object']
        return names.get(key) or names['carcass']

    def back_of(unit):
        return depth - unit.get('depth', spec['depth']) * MM

    def depth_pieces(u0, u1):
        """(u0, u1, depth) pieces of a span: a `back_steps` entry makes the run shallower over part of its length, around a column."""
        cuts = sorted({u0, u1} | {s[k] * MM for s in spec.get('back_steps', []) for k in ('from', 'to') if u0 < s[k] * MM < u1})
        def depth_at(u):
            return next((s['depth'] * MM for s in spec.get('back_steps', []) if s['from'] * MM <= u < s['to'] * MM), depth)
        return [(a, b, depth_at((a + b) / 2)) for a, b in zip(cuts, cuts[1:])]

    on_plinth = lambda m: abs(at(m['units'][0]['bottom']) - PLINTH) < 1e-9
    in_room = lambda m: {'room': m['room']} if 'room' in m else {}
    near_end = lambda u: abs(u - length) < 1e-9
    i_of = {id(m): i for i, m in enumerate(modules)}

    def side_panel_bottom(m, side):
        """A side panel stands on the plinth beside a unit that does, and goes to the floor beside an appliance space."""
        i = i_of[id(m)] + (-1 if side == 'left' else 1)
        beside = modules[i] if 0 <= i < len(modules) else None
        return PLINTH if beside is not None and on_plinth(beside) and on_plinth(m) else below_finish

    def inside(m, floor_only=False):
        """A module's span less the end panel and the side panels inside it; floor_only: only the panels that go down to the floor."""
        cut = {}
        for side in ('left', 'right'):
            end_panel = ends[side] == 'panel' and m is (modules[0] if side == 'left' else modules[-1])
            side_panel = side in m.get('side_panels', ()) and (not floor_only or side_panel_bottom(m, side) == below_finish)
            cut[side] = PANEL if end_panel or side_panel else 0
        return m['u0'] + cut['left'], m['u1'] - cut['right']

    def carcass_span(m, unit):
        """Behind the corner strip a full-depth unit runs on into the corner square, the blind corner; a shallower one stops at the end,
        or at its own edge where the wall units run on past the corner. The leg of an L corner cupboard round the corner runs on
        past the end, which is on the other run's door face, to the face of that run's carcass."""
        if 'corner_leg' in m and back_of(unit) == 0:
            a, b = inside(m)
            return (-FRONT, b) if m is modules[0] else (a, length + FRONT)
        if back_of(unit) and blind_side and 'uppers_to_wall' in spec: return inside(m)
        if blind_side == 'right' and m is modules[-1]:
            return m['u0'], length + (blind if back_of(unit) == 0 else 0)
        if blind_side == 'left' and m is modules[0]:
            return -(blind if back_of(unit) == 0 else 0), m['u1']
        return inside(m)

    back_to_back = spec.get('back_to_back', False)     # a second bank of the same fronts facing the other way, each on its own carcass
    carcass_back = FRONT if back_to_back else 0
    if freestanding:
        setback = spec.get('plinth_setback', PLINTH_SETBACK * 1000) * MM
        part('plinth', names['plinth'], PLINTH_FINISH, (0, length), (setback, depth - setback), (below_finish, PLINTH))
        if 'back_panel' in spec:      # the island's west side, under the overhang for the stools: from the floor to the top of the units
            part('panel', names['carcass'], spec['back_panel'], (0, length), (depth, depth + PANEL),
                 (below_finish, max(at(m['units'][-1]['top']) for m in spec['modules'])))
    else:
        plinths, returns = [], []
        for m in modules:
            if not on_plinth(m): continue
            a, b = inside(m, floor_only=True)
            if m is modules[0] and ends['left'] in PLINTH_REACH: a = -PLINTH_REACH[ends['left']]
            if m is modules[-1] and ends['right'] in PLINTH_REACH: b = length + PLINTH_REACH[ends['right']]
            for side in closed_free_ends(spec):
                if m is not (modules[0] if side == 'left' else modules[-1]): continue
                span = return_span(side, length, PLINTH_SETBACK, PLINTH_FACE)
                if side == 'left': a = span[1]
                else: b = span[0]
                returns.append(span)
            if plinths and abs(plinths[-1][1] - a) < 1e-9: plinths[-1] = (plinths[-1][0], b)
            else: plinths.append((a, b))
        for u0, u1 in plinths:
            part('plinth', names['plinth'], PLINTH_FINISH, (u0, u1), (PLINTH_SETBACK, PLINTH_SETBACK + PLINTH_FACE), (below_finish, PLINTH))
        for u in returns:
            part('plinth', names['plinth'], PLINTH_FINISH, u, (PLINTH_SETBACK, depth_pieces(*u)[0][2]), (below_finish, PLINTH))

    def under_fixture(m, unit):
        """Whether the unit is in the stack under the module's hob or sink: from the floor up to the first gap."""
        if 'fixture' not in m: return False
        for (u, _, top), (_, bottom, _) in zip(m['built'], m['built'][1:] + [(None, None, None)]):
            if u is unit: return True
            if bottom is None or abs(bottom - top) > 1e-9: return False
        return False

    rail_returns = [side for side in closed_free_ends(spec) if (modules[0] if side == 'left' else modules[-1])['channel']] if rail and not freestanding else []

    def rail_return_trim(m, a, b):
        """Behind the channel a carcass stops where the channel turns round a free end."""
        if 'left' in rail_returns and m is modules[0]: a = max(a, return_span('left', length, rail['plane'], SKIN)[1])
        if 'right' in rail_returns and m is modules[-1]: b = min(b, return_span('right', length, rail['plane'], SKIN)[0])
        return a, b

    def filler_tiers(m, built):
        """(bottom, top, back, unit) of each filler beside a module's units: units that meet at one depth and finish share one, but
        a channel of the rail runs through, so each unit under it has its own, at its fronts' heights."""
        railed = [(*front_z(m, u, b, t)[:2], back_of(u), u) for u, b, t in built if id(u) in m['channel']]
        rest = [(front_z(m, u, b, t)[0], t - half, back, u) for b, t, back, u in joined([(b, t, back_of(u), u) for u, b, t in built if id(u) not in m['channel']])]
        return sorted(railed + rest, key=lambda t: t[0])

    fixtures, boxes = appliances(), drawer_boxes()

    def fixture_body(m):
        """((u), (d), (z)) of the module's hob or sink body, from the appliance data: centred on the module, front_inset back from
        the door face, body_below_top under the top of the units it stands on."""
        f = fixtures.get(m.get('fixture'))
        if f is None: return None
        top = max(t for u, _, t in m['built'] if under_fixture(m, u))
        mid, half_width = (m['u0'] + m['u1']) / 2, f['body_width'] * MM / 2
        return ((mid - half_width, mid + half_width), (f['front_inset'] * MM, (f['front_inset'] + f['body_depth']) * MM),
                (top - f['body_below_top'] * MM, top))

    def housed(m, unit, u, d, bottom):
        """The appliance a cupboard houses in its bottom (an extractor), as the carcass's `houses` mark: body_width wide, centred on
        the module, from behind the doors to the carcass back, its underside on the carcass bottom; None outside the carcass piece u."""
        f = fixtures[unit['houses']]
        mid, half_width = (m['u0'] + m['u1']) / 2, f['body_width'] * MM / 2
        a, b = max(u[0], mid - half_width), min(u[1], mid + half_width)
        return {'houses': {'what': unit['houses'], 'body': ((a, b), d, (bottom, bottom + f['body_height'] * MM))}} if b > a else {}

    def door_line_pieces(m):
        """(u0, u1, line, filler) along a module's top unit, cut where what is over its door plane changes: the door line there,
        and whether a filler fills up to it over the unit's top, which stopped under something lower elsewhere along it. A filler
        lower than a top box may be is left out, as a top box is, and the strip comes down to the unit."""
        unit = m['built'][-1][0]
        span, plane = door_line_span(m), door_plane(unit)
        cuts = sorted({*span} | {e for _, iu, idp, _ in ceiling_plan_items(spec) if span_overlap(idp, plane) > 1e-6 for e in iu if span[0] + 1e-6 < e < span[1] - 1e-6})
        pieces = [(a, b, door_top(spec, ceiling_at((a, b), plane[0]))) for a, b in zip(cuts, cuts[1:])]
        follows = unit['top'] == 'door top'
        return [(a, b, line, follows and line - m['top'] > MIN_TOP_BOX - 1e-9) for a, b, line in pieces]

    def stopped_under(m, unit):
        """The beams and soffits a top unit stops under, below the run's door line; empty for one that reaches it."""
        if unit['top'] != 'door top' or m['top'] > doors_top - 1e-9: return []
        return ceiling_over(spec, ceiling, door_line_span(m), door_plane(unit))[1]

    def beam_fillers(m):
        """Mike, 12 Dec: beside a beam or soffit a top unit stops under, a fixed panel flush with its fronts, in their finish, fills
        from its top to the door line, with the gaps of the fronts round it."""
        unit = m['built'][-1][0]
        if unit['top'] != 'door top' or id(unit) in m.get('given_away', ()) or base_only(m): return
        for a, b, line, filler in door_line_pieces(m):
            if filler:
                part('front', named('door', m, unit), unit.get('finish', finish['fronts']), (a + half, b - half), door_plane(unit), (m['top'] + half, line - half),
                     face='fixed', varies=True, filler_beside=stopped_under(m, unit), module=i_of[id(m)], leaf=0, leaves=1, **in_room(m))

    def corner_marks(m, unit):
        """The marks on a full-depth carcass of an L corner cupboard: the cupboard both legs share, and on the leg round the corner
        the side it has no board on."""
        if back_of(unit) or not ('corner_cupboard' in m or 'corner_leg' in m): return {}
        if 'corner_leg' in m: return {'corner_cupboard': f"{m['corner_leg']} + {spec['run']}", 'open_side': 'left' if m is modules[0] else 'right'}
        return {'corner_cupboard': f"{spec['run']} + {m['corner_cupboard']['run']}"}

    def inner_drawer(z1):
        """The inner drawer behind an upper drawer front that ends at z1: the inner box size, and the height it takes at the top of
        the space behind the front, the least front height of that box."""
        size = boxes['inner_drawer_box']
        return box_mark(size, boxes) | {'z': (z1 - boxes['least_front_height'][size] * MM, z1)}

    def build_units(m):
        marks = ({'base_only': True} if base_only(m) else {}) | ({'merged': True} if m.get('beyond') else {})
        for unit, bottom, top in m['built']:
            if id(unit) in m.get('given_away', ()): continue
            back, face = back_of(unit), unit['face']
            varies = {'varies': True} if unit['top'] == 'door top' else {}
            under = {'stops_under': stops} if (stops := stopped_under(m, unit)) else {}
            if face == 'open':
                shelves_parts(part, names, unit, inside(m), depth, top); continue
            if face == 'appliance':
                part('opening', named('opening', m, unit), 'shadow', inside(m), (back + FRONT, depth), (bottom, top), appliance=unit.get('appliance', 'appliance opening'),
                     **in_room(m)); continue
            if face == 'vent panel':
                vent_panel_parts(part, spec, m, unit, (bottom, top), inside(m), named('door', m, unit), named('carcass', m, unit), i_of[id(m)]); continue
            assert face in FRONT_FACES, f'unknown face {face}'
            fronts_finish = unit.get('finish', finish['fronts'])
            count = unit.get('fronts', 1)
            width = (m['u1'] - m['u0']) / count
            fit = {'fit': unit['fit']} if 'fit' in unit else {}
            hinges = unit.get('hinge')
            for k in range(count):
                u = (m['u0'] + k * width + half, m['u0'] + (k + 1) * width - half)
                given = hinges[k] if isinstance(hinges, list) else hinges
                leaf = {'module': i_of[id(m)], 'leaf': k, 'leaves': count} | ({'hinge': given} if given else {}) | ({'hinge_angle': unit['hinge_angle']} if 'hinge_angle' in unit else {}) | (({'fixture': m['fixture']} | ({'fixture_body': fixture_body(m)} if fixture_body(m) else {})) if under_fixture(m, unit) else {})
                hang = {'finger_pull': m['hang'][id(unit)]} if id(unit) in m['hang'] else {}
                if m.get('beyond') and (u[1] <= 1e-9 or u[0] >= length - 1e-9): hang['beyond'] = True
                z0, z1, no_gap = front_z(m, unit, bottom, top)
                assert not unit.get('inner_drawer') or face == 'drawers', 'an inner drawer goes behind a drawer front'
                inner = {'inner_drawer': inner_drawer(z1)} if unit.get('inner_drawer') else {}
                part('front', named('door', m, unit), fronts_finish, u, (back, back + FRONT), (z0, z1), face=face, **leaf, **fit, **varies, **under, **inner,
                     **hang, **({'no_gap': no_gap} if no_gap else {}), **({'channel': m['channel'][id(unit)]} if id(unit) in m['channel'] else {}), **marks, **in_room(m))
                if back_to_back:
                    part('front', named('door', m, unit), fronts_finish, u, (depth - FRONT, depth), (bottom + half, top - half), face=face, side='back', **fit, **varies)
            if 'lining' in unit:
                lining_parts(lambda *a, **k: part(*a, **k, **in_room(m)), named('lining', m, unit), (*inside(m), bottom, top, unit['lining'], []), depth, back + FRONT)
            elif unit.get('carcass', True):
                # Behind a channel the carcass is its sides and back only, notched round the rail's profile: open behind it, its
                # height unchanged. A drawer unit under a channel has no top board: the profile closes it.
                channel = m['channel'].get(id(unit))
                bands = ([((bottom, top - channel), back + FRONT, {'open_top': True} if face == 'drawers' else {}),
                          ((top - channel, top), back + rail['plane'] + SKIN, {'behind_channel': True})] if channel else [((bottom, top), back + FRONT, {})])
                for (zb, zt), front_d, how in bands:
                    for a, b, deep in depth_pieces(*carcass_span(m, unit)):
                        if front_d > back + FRONT: a, b = rail_return_trim(m, a, b)
                        banks = [(front_d, (back + deep) / 2), ((back + deep) / 2, deep - carcass_back)] if back_to_back else [(front_d, deep - carcass_back)]
                        for d in banks:
                            houses = housed(m, unit, (a, b), d, zb) if 'houses' in unit else {}
                            part('carcass', named('carcass', m, unit), unit.get('finish', finish['carcass']), (a, b), d, (zb, zt), **how, **varies, **houses, **corner_marks(m, unit),
                                 **in_room(m))

    past = None
    if 'uppers_to_wall' in spec:
        # Mike: the wall units run on past the corner end to the wall behind the run round the corner, which has none, as one
        # cupboard with the end module's wall units: one carcass at their depth and finish, its doors divided evenly
        side = next(s for s in ('left', 'right') if ends[s] == 'corner')
        assert blind_side == side, 'the wall behind the next run is found from the blind corner'
        end_m = modules[-1] if side == 'right' else modules[0]
        tier = upper_tier(end_m['built'])
        given = spec['uppers_to_wall']
        width = given['width'] * MM
        units = [dict(u, fronts=given['fronts']) for u, _, _ in tier]
        past = {k: v for k, v in end_m.items() if k not in ('fixture', 'side_panels', 'corner_cupboard', 'corner_leg')} | dict(
            units=units, built=[(c, b, t) for c, (_, b, t) in zip(units, tier)], beyond=True, side=side, wall=length + blind if side == 'right' else -blind,
            u0=end_m['u0'] if side == 'right' else end_m['u0'] - width, u1=end_m['u1'] + width if side == 'right' else end_m['u1'])
        past['hang'] = {id(units[0]): pull} if pull and units[0]['face'] in HINGED_FACES else {}
        past['channel'] = {}
        end_m['given_away'] = {id(u) for u, _, _ in tier}
        i_of[id(past)] = len(modules)
    for m in modules:
        build_units(m)
        beam_fillers(m)
        for side in m.get('side_panels', ()):
            u = (m['u0'], m['u0'] + PANEL) if side == 'left' else (m['u1'] - PANEL, m['u1'])
            steps = rail_steps(m, side_panel_bottom(m, side), m['top']) if m['channel'] else [((side_panel_bottom(m, side), m['top']), FRONT)]
            for z, front_d in steps:
                for a, b, deep in depth_pieces(*u):
                    part('panel', named('side_panel', m), finish['end_panel'], (a, b), (front_d, deep), z,
                         **({'varies': True} if m['units'][-1]['top'] == 'door top' else {}), **in_room(m))
    if past is not None:
        build_units(past)
        beam_fillers(past)
        u = (past['u1'] + half, past['wall']) if side == 'right' else (past['wall'], past['u0'] - half)
        for z0, z1, back, unit in filler_tiers(past, past['built']):
            follows = past['units'][-1]['top'] == 'door top' and abs(z1 + half - past['top']) < 1e-9
            part('filler', named('filler', past, unit), unit.get('finish', finish['filler']), u, (back, back + FRONT), (z0, z1), end='filler',
                 width=u[1] - u[0] + half, beyond=True, **({'varies': True} if follows else {}), **in_room(past))
    for u0, u1, *rest in open_niches(modules):
        u0, u1 = max(u0, PANEL if ends['left'] == 'panel' else 0), min(u1, length - PANEL if ends['right'] == 'panel' else length)
        lining_parts(part, names['lining'], (u0, u1, *rest), depth)
    for side, m in (('left', modules[0]), ('right', modules[-1])):
        end = ends[side]
        if end in NOTHING_BUILT_AT: continue
        if end == 'panel':
            u = (0, PANEL) if side == 'left' else (length - PANEL, length)
            for a, b, deep in depth_pieces(*u):
                part('panel', named('end_panel', m), finish['end_panel'], (a, b), (FRONT, deep), (below_finish, joinery_top(spec, ceiling_at((a, b), 0))), to_suit=True, **in_room(m))
            continue
        u = (0, m['u0'] - half) if side == 'left' else (m['u1'] + half, length)
        line = m['u0'] if side == 'left' else length - m['u1']
        built = m['built'][:len(m['built']) - len(past['built'])] if past is not None and past['side'] == side else m['built']
        for z0, z1, back, unit in filler_tiers(m, built):
            follows = m['units'][-1]['top'] == 'door top' and abs(z1 + half - m['top']) < 1e-9
            part('filler', named('filler', m, unit), unit.get('finish', finish['filler']), u, (back, back + FRONT), (z0, z1), end=end, width=line,
                 **({'varies': True} if follows else {}), **({'base_only': True} if base_only(m) else {}), **in_room(m))
    if rail:
        rail_parts(part, rail, modules, ends, length, depth_pieces, names.get('rail', names['carcass']), rail_returns)
    for o in spec.get('openings', []):
        part('opening', names['opening'], 'shadow', (o['left'] * MM, o['right'] * MM), (FRONT, depth), (o['bottom'] * MM, o['top'] * MM), appliance=o['appliance'])
    corner_shelves(part, spec, at, length)
    if 'grille' in spec:
        grille(part, spec, ceiling, doors_top, length)
    if not freestanding:
        order = ([past] if past is not None and past['side'] == 'left' else []) + modules + ([past] if past is not None and past['side'] == 'right' else [])
        spans = []
        for m in order:
            if base_only(m) or m.get('given_away'): continue
            unit = m['built'][-1][0]
            for a, b, line, filler in door_line_pieces(m):
                spans.append((m, [a, b, line if filler else m['top'], back_of(unit), unit.get('finish'), unit.get('finish', finish['fronts'])]))
        for side, k in (('left', 0), ('right', 1)):
            if not spans: break
            m, span = spans[0] if side == 'left' else spans[-1]
            if m is past: span[k] = past['wall']; continue
            if m is not (modules[0] if side == 'left' else modules[-1]): continue
            span[k] = -STRIP_REACH.get(ends['left'], 0) if side == 'left' else length + STRIP_REACH.get(ends['right'], 0)
            if side in closed_free_ends(spec):
                u = return_span(side, length, STRIP_SETBACK, STRIP)
                span[k] = u[1] if side == 'left' else u[0]
                strip_return(part, spec, ceiling_at, u, depth_pieces(*u)[0][2], span[2], span[3], span[4])
        strip_above(part, spec, ceiling_at, [span for _, span in spans])
    hinge_fronts(parts, modules + ([past] if past is not None else []), ends, length)
    return notched_round_beams(spec, parts), length


def box_minus(box, cut):
    """The pieces of a (u, d, z) box left when cut is taken out of it: the part below the cut first, then either side along the
    run, then in front of and behind it."""
    pieces, rest = [], [list(span) for span in box]
    for axis in (2, 0, 1):
        lo, hi = rest[axis]
        c0, c1 = max(cut[axis][0], lo), min(cut[axis][1], hi)
        for a, b in ((lo, c0), (c1, hi)):
            if b - a > 1e-9: pieces.append(tuple((a, b) if k == axis else tuple(rest[k]) for k in range(3)))
        rest[axis] = [c0, c1]
    return pieces


def notched_round_beams(spec, parts):
    """Mike, 12 Dec: a carcass or panel with a beam or soffit over its back but clear of its front is notched round it at the back
    top. Each piece left carries the notch (the box cut away) and what it is cut round; only the lowest keeps an appliance it houses."""
    items = ceiling_plan_items(spec)
    out = []
    for p in parts:
        cut = next(((n, iu, idp, h) for n, iu, idp, h in items if p['kind'] in ('carcass', 'panel') and span_overlap(p['u'], iu) > 1e-6
                    and p['d'][0] + 1e-6 < idp[0] < p['d'][1] - 1e-6 and p['z'][0] + 1e-6 < h < p['z'][1] - 1e-6), None)
        if cut is None:
            out.append(p); continue
        name, iu, idp, h = cut
        notch = ((max(p['u'][0], iu[0]), min(p['u'][1], iu[1])), (idp[0], p['d'][1]), (h, p['z'][1]))
        for i, (u, d, z) in enumerate(box_minus((p['u'], p['d'], p['z']), notch)):
            piece = dict(p, u=u, d=d, z=z, notch=notch, notch_under=name)
            if i: piece.pop('houses', None)
            out.append(piece)
    return out


def beam_breaks(spec, parts):
    """Any part that reaches into a beam or soffit declared over the run."""
    out = []
    for p in parts:
        for name, iu, idp, h in ceiling_plan_items(spec):
            if span_overlap(p['u'], iu) > 1e-6 and span_overlap(p['d'], idp) > 1e-6 and p['z'][1] > h + 1e-6:
                out.append(('beam or soffit', f"{p['name']} ({p['kind']}) at {round(p['u'][0] * 1000, 1)} along the run reaches {round(p['z'][1] * 1000)}, into {name} at {round(h * 1000)}"))
    return out


def rail_parts(part, rail, modules, ends, length, depth_pieces, name, returns):
    """The rail's channels: a shadow gap per stretch of units with a channel at one height, lined in the rail's finish with a back
    wall at its depth and the carcass faces under it, and over it between two fronts or under a unit standing on it. A stretch runs on across adjoining modules
    and stops at an appliance or a tall unit. At an end of the run it meets the channel of the run round a corner, runs to the
    wall, stops at an end panel, or turns round a free end and runs back to the wall."""
    deep_at, finish = rail['plane'], rail['finish']
    stretches = []
    for i, m in enumerate(modules):
        tier = [(u, t) for u, _, t in m['built'] if id(u) in m['channel']]
        for k, (u, t) in enumerate(tier):
            band = (round(t - m['channel'][id(u)], 6), round(t, 6), k < len(tier) - 1)
            same = next((s for s in stretches if s['band'] == band and s['modules'][-1] == i - 1), None)
            if same: same['modules'].append(i)
            else: stretches.append({'band': band, 'modules': [i]})
    reach = {'corner': deep_at + SKIN, 'against fronts': deep_at, 'panel': -PANEL}     # like the strip's, at the channel's depth
    for s in stretches:
        z0, z1, between = s['band']
        first, last = modules[s['modules'][0]], modules[s['modules'][-1]]
        u0 = -reach.get(ends['left'], 0) if first is modules[0] else first['u0']
        u1 = length + reach.get(ends['right'], 0) if last is modules[-1] else last['u1']
        turns = [side for side in returns if first is modules[0] if side == 'left'] + [side for side in returns if last is modules[-1] if side == 'right']
        wall = (return_span('left', length, deep_at, SKIN)[0] if 'left' in turns else u0, return_span('right', length, deep_at, SKIN)[1] if 'right' in turns else u1)
        flanges = lambda d: {'bottom': d} | ({'top': d} if between else {})
        shadow_gap(part, name, finish, wall, (z0, z1), {'back': (deep_at, deep_at + SKIN)}, rail='back',
                   stretch=[(i, modules[i]['u0'], modules[i]['u1']) for i in s['modules']])
        shadow_gap(part, name, finish, (u0, u1), (z0, z1), flanges((FRONT, deep_at)), rail='flange')
        if not between:     # over the top channel is the top, by others, unless a unit of the module stands on it: an oven
            for i in s['modules']:
                if any(abs(b - z1) < 1e-9 for _, b, _ in modules[i]['built']):
                    shadow_gap(part, name, finish, (modules[i]['u0'], modules[i]['u1']), (z0, z1), {'top': (FRONT, deep_at)}, rail='flange')
        for side in turns:
            r = return_span(side, length, deep_at, SKIN)
            deep = depth_pieces(*r)[0][2]
            shadow_gap(part, name, finish, r, (z0, z1), {'back': (deep_at, deep)}, rail='return')
            shadow_gap(part, name, finish, (0, r[0]) if side == 'left' else (r[1], length), (z0, z1), flanges((deep_at, deep)), rail='flange')


def vent_panel_parts(part, spec, m, unit, z, inside, name, carcass_name, module):
    """A fixed panel closing the space between a freestanding appliance and the cupboard over it, with a shadow gap of `gap` under
    and over it: air comes in under the appliance, rises behind it and leaves by the upper gap, with no grille. The panel is in the
    fronts' finish, flush with them, over the housing's width as a door would be; it clips to a cleat on each side of the housing
    and lifts out. Mike: nothing pale is seen through either gap, so every surface they look onto is lined: the underside of the
    cupboard over it to full depth, the panel's edges and back, the housing's sides and the wall behind, from the appliance's top
    up, and the cleats are in the lining's finish. Nothing is built behind it: no shelf, no back panel."""
    bottom, top = z
    below, above = (unit['gap'], unit['gap']) if isinstance(unit['gap'], (int, float)) else unit['gap']
    half = GAP / 2
    u = (m['u0'] + half, m['u1'] - half)
    panel = (bottom + below * MM, top - above * MM)
    a, b = inside
    appliance = next(x['appliance'] for x in m['units'] if x['face'] == 'appliance')
    deep = spec['depth'] * MM
    space = {'u': (a + SKIN + CLEAT[0], b - SKIN - CLEAT[0]), 'd': (FRONT + SKIN, deep), 'z': (bottom, top)}
    part('front', name, unit.get('finish', spec['finish']['fronts']), u, (0, FRONT), panel, face='fixed', vent=True, no_gap=['bottom', 'top'], module=module, leaf=0,
         leaves=1, gaps={'below': (bottom, panel[0]), 'above': (panel[1], top)}, housing=b - a, appliance=appliance, space_behind=space)
    shadow_gap(part, name, VENT_LINING, u, (bottom, panel[0]), {'top': (0, FRONT)}, vent=True)
    shadow_gap(part, name, VENT_LINING, u, (panel[1], top), {'top': (0, deep), 'bottom': (0, FRONT)}, vent=True)
    part('shadow', name, VENT_LINING, u, (FRONT, FRONT + SKIN), panel, lining='panel back', vent=True)
    part('shadow', name, VENT_LINING, (a + SKIN, b - SKIN), (deep - SKIN, deep), (bottom, top - SKIN), lining='wall', vent=True)
    for side in ((a, a + SKIN), (b - SKIN, b)):
        part('shadow', name, VENT_LINING, side, (FRONT + SKIN, deep), (bottom, top - SKIN), lining='side', vent=True)
    for c in ((a + SKIN, a + SKIN + CLEAT[0]), (b - SKIN - CLEAT[0], b - SKIN)):
        part('panel', carcass_name, VENT_LINING, c, (FRONT + SKIN, FRONT + SKIN + CLEAT[1]), panel, vent=True, cleat=True)


HINGED_FACES = {'doors': None, 'flap': 'top'}      # None: left or right, by hinge_fronts' rules
BESIDE = 0.010      # a front this close to an opening, hob or sink is beside it
WALL_ENDS = FILLER_ENDS + ('corner',)


def keep_clear(parts):
    """(what, u, z) for each opening, hob and sink a door must not open across: appliance openings, and the span of the fronts
    under a module marked `fixture`."""
    zones = [(p.get('appliance', 'appliance opening'), p['u'], p['z']) for p in parts if p['kind'] == 'opening']
    for what in sorted({p['fixture'] for p in parts if 'fixture' in p}):
        under = [p for p in parts if p.get('fixture') == what]
        zones.append((what, (min(p['u'][0] for p in under), max(p['u'][1] for p in under)), (min(p['z'][0] for p in under), max(p['z'][1] for p in under))))
    return zones


def beside_hinge(front, zones):
    """The zones next to the front's hinge edge, at its heights (a zone the front is part of does not count)."""
    overlap = lambda a, b: min(a[1], b[1]) - max(a[0], b[0])
    u0, u1 = front['u']
    out = []
    for what, (a, b), z in zones:
        if overlap(z, front['z']) <= 1e-6 or (a - BESIDE <= u0 and u1 <= b + BESIDE): continue
        if front['hinge'] == 'left' and 0 <= u0 - b < BESIDE or front['hinge'] == 'right' and 0 <= a - u1 < BESIDE: out.append(what)
    return out


def hinge_fronts(parts, modules, ends, length):
    """Each door's hinge side as seen from the front, unless the spec gives it: a pair in one module opens outward from its
    centre; two single doors side by side hinge as a pair (pair_neighbours); any other single door hinges away from an opening,
    hob or sink beside it, else on the side nearer a wall, a corner or a tall unit, else on the right. A tall unit rises past the
    door, unbroken, where the door's own module has a worktop gap. Flaps hinge at the top."""
    zones = keep_clear(parts)
    pair_neighbours(parts)

    def unbroken(m):
        built = m['built']
        return all(abs(a[2] - b[1]) < 1e-9 for a, b in zip(built, built[1:]))

    def stops(front):
        """Along the run, where a wall, corner or tall unit stops the door's swing side."""
        out = [0.0] if ends['left'] in WALL_ENDS else []
        out += [length] if ends['right'] in WALL_ENDS else []
        z0, z1 = front['z']
        if unbroken(modules[front['module']]): return out
        for i, m in enumerate(modules):
            if i == front['module'] or not unbroken(m) or m.get('beyond'): continue
            bottom, top = m['built'][0][1], m['built'][-1][2]
            if bottom <= z0 and top >= z1 and (bottom < z0 - 0.1 or top > z1 + 0.1): out += [m['u0'], m['u1']]
        return out

    for f in parts:
        if f['kind'] != 'front' or f.get('face') not in HINGED_FACES or 'hinge' in f or f.get('side') == 'back': continue
        if HINGED_FACES[f['face']]:
            f['hinge'] = HINGED_FACES[f['face']]; continue
        k, n = f['leaf'], f['leaves']
        if n > 1 and k != (n - 1) / 2:
            f['hinge'] = 'left' if k < n / 2 else 'right'; continue
        crowded = {side for side in ('left', 'right') if beside_hinge(dict(f, hinge=side), zones)}
        if len(crowded) == 1:
            f['hinge'] = 'right' if crowded == {'left'} else 'left'; continue
        u0, u1 = f['u']
        left = min((u0 - s for s in stops(f) if s <= u0 + BESIDE), default=None)
        right = min((s - u1 for s in stops(f) if s >= u1 - BESIDE), default=None)
        f['hinge'] = 'left' if left is not None and (right is None or left < right) else 'right'


def pair_neighbours(parts):
    """Mike: two single doors side by side, of one width, in one tier and plane, hinge as a pair, opening from where they meet,
    unless the spec hinges either. Taken from the left; a door of a unit's own pair is not a single."""
    near = lambda a, b: abs(a - b) < 1e-6
    singles = sorted((f for f in parts if f['kind'] == 'front' and f.get('face') == 'doors' and f.get('leaves') == 1 and 'hinge' not in f
                      and f.get('side') != 'back'), key=lambda f: f['u'][0])
    paired = set()
    for a in singles:
        if id(a) in paired: continue
        b = next((g for g in singles if id(g) not in paired and g is not a and near(g['u'][0] - a['u'][1], GAP) and near(g['z'][0], a['z'][0])
                  and near(g['z'][1], a['z'][1]) and near(g['d'][0], a['d'][0]) and near(g['u'][1] - g['u'][0], a['u'][1] - a['u'][0])), None)
        if b is None: continue
        a['hinge'], b['hinge'] = 'left', 'right'
        paired |= {id(a), id(b)}


def shelves_parts(part, names, unit, span, depth, top):
    """Shelves in an open unit, `shelf_depth` deep from the wall, and an LED strip under each and under the niche's top board."""
    a, b = span
    deep = unit.get('shelf_depth', depth * 1000) * MM
    varies = {'varies': True} if unit['top'] == 'door top' else {}
    for bottom, shelf_top in unit.get('shelves', []):
        part('carcass', names['lining'], unit['lining'], (a + LINING, b - LINING), (depth - deep, depth), (bottom * MM, shelf_top * MM))
    if not unit.get('lights'): return
    width, thick = LED_STRIP
    led = lambda z, **more: part('fitting', names['lining'], 'led strip', (a + LED_INSET, b - LED_INSET),
                                 (depth - LED_FROM_BACK - width, depth - LED_FROM_BACK), (z - thick, z), **more)
    for bottom, _ in unit.get('shelves', []): led(bottom * MM)
    led(top - LINING, **varies)


def grille(part, spec, ceiling, doors_top, length):
    """An AC grille cut into the strip, centred along the run and in the strip's height."""
    g = spec['grille']
    w, h, middle = g['width'] * MM, g['height'] * MM, (doors_top + joinery_top(spec, ceiling)) / 2
    part('shadow', g['object'], 'shadow', (length / 2 - w / 2, length / 2 + w / 2), (STRIP_SETBACK - GRILLE_PROUD, STRIP_SETBACK), (middle - h / 2, middle + h / 2), varies=True)


def corner_shelves(part, spec, at, length):
    """Open shelves round an internal corner, over the blind corner of the run beside: one leg along that run's wall, `depth` deep,
    the other along this run's wall, reaching `reach` past this run's end. A board at the bottom and the top, a shelf midway, and a
    side board on this run's front line."""
    for c in spec.get('corner_shelves', []):
        side, deep, reach = c['side_depth'] * MM, c['depth'] * MM, c['reach'] * MM
        bottom, top = at(c['bottom']), at(c['top'])
        middle = (bottom + top) / 2
        span = (lambda a, b: (length - b, length - a)) if c['end'] == 'right' else (lambda a, b: (a, b))
        part('panel', c['object'], c['finish'], span(-side, -side + deep), (0, LINING), (bottom, top))
        for z in ((bottom, bottom + SHELF_BOARD), (middle - SHELF / 2, middle + SHELF / 2), (top - SHELF_BOARD, top)):
            part('panel', c['object'], c['finish'], span(-side, -side + deep), (LINING, side - deep), z)
            part('panel', c['object'], c['finish'], span(-side, reach), (side - deep, side), z)


def upper_tier(built):
    """The units of a stack over its highest gap: the wall units over a worktop."""
    k = max((i for i in range(1, len(built)) if built[i][1] - built[i - 1][2] > 1e-9), default=None)
    assert k is not None, 'only wall units over a gap run on past a corner'
    return built[k:]


def joined(tiers):
    """(bottom, top, back, unit) tiers that meet at the same depth in the same finish, as one: a filler runs past an open niche."""
    out = []
    for bottom, top, back, unit in sorted(tiers, key=lambda t: t[:3]):
        if out and abs(out[-1][1] - bottom) < 1e-9 and abs(out[-1][2] - back) < 1e-9 and out[-1][3].get('finish') == unit.get('finish'):
            out[-1] = (out[-1][0], top, back, out[-1][3])
        else: out.append((bottom, top, back, unit))
    return out


def open_niches(modules):
    """Open units in neighbouring modules at the same heights, as one niche: (u0, u1, bottom, top, lining finish, module edges inside it,
    whether its top is the door line)."""
    niches = []
    for m in modules:
        for unit, bottom, top in m['built']:
            if unit['face'] != 'open': continue
            key = (bottom, top, unit['lining'])
            last = niches[-1] if niches else None
            if last and last[2:5] == key and abs(last[1] - m['u0']) < 1e-9:
                niches[-1] = (last[0], m['u1'], *key, last[5] + [m['u0']], last[6])
            else:
                niches.append((m['u0'], m['u1'], *key, [], unit['top'] == 'door top'))
    return niches


def lining_parts(part, name, niche, depth, front=0):
    """Bottom, top, back and sides of a niche, open or behind a front that starts `front` back, and one divider on each module edge inside it.
    A niche up to the door line has its top board, back, sides and dividers follow the ceiling."""
    u0, u1, bottom, top, lining, edges, *to_door_line = niche
    varies = {'varies': True} if to_door_line and to_door_line[0] else {}
    inner = (bottom + LINING, top - LINING)
    part('panel', name, lining, (u0, u1), (front, depth), (bottom, bottom + LINING))
    part('panel', name, lining, (u0, u1), (front, depth), (top - LINING, top), **varies)
    part('panel', name, lining, (u0 + LINING, u1 - LINING), (depth - LINING, depth), inner, **varies)
    for u in (u0, u1 - LINING):
        part('panel', name, lining, (u, u + LINING), (front, depth), inner, **varies)
    for e in edges:
        part('panel', name, lining, (e - LINING / 2, e + LINING / 2), (front, depth - LINING), inner, **varies)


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
    assert doors % 2 == 0, 'only mirror cabinets with pairs of doors are built so far'
    half = GAP / 2
    for k, n in zip(range(doors), numbers):
        u = (first + k * door + half, first + (k + 1) * door - half)
        z = (door_z[0] + half, door_z[1] - half)
        part('front', named(f'Door Mirror {n}'), 'mirror', u, (front, front + MIRROR), z, face='doors', group='mirror cabinet',
             hinge='left' if k < doors / 2 else 'right')      # pairs open outward from the middle
        part('panel', named(f'Door {n}'), finish['cabinet_inside'], u, (front + MIRROR, front + MIRROR + DOOR_BOARD), z)
    width, thick = UNDER_LIGHT
    part('fitting', named(spec['object_names'].get('under_light', 'Under Light Strip')), 'opal diffuser', (first, first + doors * door), (front + width / 2, front + 1.5 * width), (bottom - thick, bottom))


def bench_parts(spec, ceiling):
    """A bench from wall to wall: open cubbies under an oak seat, a coat niche lined in oak with hooks on its back panel, an oak
    shelf over it, and over the shelf doors to the door top, or with `overhead: fascia` a fixed panel up to the joinery top. The
    doors take a filler at the wall; everything below them runs to it. `bays` sets the doors' widths and the cubby dividers."""
    (x0, y0), (x1, y1) = spec['front_line']['from'], spec['front_line']['to']
    length = (abs(x1 - x0) + abs(y1 - y0)) * MM
    depth, doors_top = spec['depth'] * MM, door_top(spec, ceiling)
    below_finish = SLAB_TOP[spec['storey']] - FINISHED_FLOOR[spec['storey']]
    names, finish, heights = spec['object_names'], spec['finish'], {k: (a * MM, b * MM) for k, (a, b) in spec['heights'].items()}
    half = GAP / 2
    parts = []

    def part(kind, name, finish_name, u, d, z, **more):
        parts.append(dict(kind=kind, name=name, finish=finish_name, u=u, d=d, z=z, **more))

    ends = spec['ends']
    assert ends == {'left': 'filler', 'right': 'free'}, 'only a filler at the left wall and nothing at the right are built so far'
    filler = length - sum(spec['bays']) * MM
    edges = [filler]
    for w in spec['bays']: edges.append(edges[-1] + w * MM)
    fascia = spec.get('overhead', 'doors') == 'fascia'
    shelf_top = spec['heights']['shelf'][1]
    built = top_row([{'bottom': 0, 'top': shelf_top}, {'bottom': shelf_top, 'top': 'door top'}], doors_top)
    closed = 'right' in closed_free_ends(spec)
    plinth_return, strip_end = return_span('right', length, PLINTH_SETBACK, PLINTH_FACE), return_span('right', length, STRIP_SETBACK, STRIP)
    part('plinth', names['bench'], PLINTH_FINISH, (0, plinth_return[0] if closed else length), (PLINTH_SETBACK, PLINTH_SETBACK + PLINTH_FACE), (below_finish, PLINTH))
    if closed: part('plinth', names['bench'], PLINTH_FINISH, plinth_return, (PLINTH_SETBACK, depth), (below_finish, PLINTH))
    c0, c1 = heights['cubbies']
    boards = finish['cubbies']
    part('panel', names['bench'], boards, (0, length), (0, depth), (c0, c0 + PANEL))
    part('panel', names['bench'], boards, (0, length), (0, depth), (c1 - PANEL, c1))
    part('panel', names['bench'], boards, (0, length), (depth - PANEL, depth), (c0 + PANEL, c1 - PANEL))
    part('panel', names['bench'], boards, (0, LINING), (0, depth - PANEL), (c0 + PANEL, c1 - PANEL))
    for e in edges[1:-1]:
        part('panel', names['bench'], boards, (e - PANEL / 2, e + PANEL / 2), (0, depth - PANEL), (c0 + PANEL, c1 - PANEL))
    for key in ('seat', 'shelf'):
        part('carcass', names['bench'], finish['bench'], (0, length), (0, depth), heights[key])
    n0, n1 = heights['coat niche']
    part('panel', names['bench'], finish['bench'], (0, length), (depth - PANEL, depth), (n0, n1))
    for u in ((0, LINING), (length - LINING, length)):
        part('panel', names['bench'], finish['bench'], u, (0, depth - PANEL), (n0, n1))
    hooks = spec['hooks']
    bay = (length - 2 * LINING) / hooks['count']
    (pw, pd, ph), (aw, ad, ah) = HOOK_PLATE, HOOK_ARM
    plate = hooks['height'] * MM - ph / 2
    arm_end = depth - PANEL - ad
    for k in range(hooks['count']):
        centre = LINING + (k + 0.5) * bay
        part('fitting', names['bench'], finish['hooks'], (centre - pw / 2, centre + pw / 2), (arm_end + HOOK_PLATE_OVER_ARM - pd, arm_end + HOOK_PLATE_OVER_ARM), (plate, plate + ph))
        part('fitting', names['bench'], finish['hooks'], (centre - aw / 2, centre + aw / 2), (depth - PANEL - ad, depth - PANEL),
             (plate + HOOK_ARM_ABOVE, plate + HOOK_ARM_ABOVE + ah))
    if fascia:
        top, bottom = joinery_top(spec, ceiling), shelf_top * MM
        part('panel', names['bench'], finish['fronts'], (0, length - PANEL if closed else length), (0, PANEL), (bottom, top), to_suit=True)
        if closed: part('panel', names['bench'], finish['fronts'], (length - PANEL, length), (0, depth), (bottom, top), to_suit=True)
        return parts, length
    if len(built) > 1:
        _, bottom, top = built[1]
        assert len(spec['bays']) == 2, 'only a pair of doors over the bench is built so far'
        for (a, b), hinge in zip(zip(edges, edges[1:]), ('left', 'right')):
            part('front', names['bench'], finish['fronts'], (a + half, b - half), (0, FRONT), (bottom + half, top - half), face='doors', varies=True, hinge=hinge)
        part('carcass', names['bench'], finish['carcass'], (0, length), (FRONT, depth), (bottom, top), varies=True)
        part('filler', names['filler'], finish['fronts'], (0, filler - half), (0, FRONT), (bottom + half, top - half), end='filler', width=filler, varies=True)
    if closed: strip_return(part, spec, ceiling, strip_end, depth, built[-1][2])
    strip_above(part, spec, ceiling, [(0, strip_end[0] if closed else length, built[-1][2])])
    return parts, length


def walkin_parts(spec, ceiling):
    """A walk-in wardrobe run: oak uprights from the floor to the door top, behind the top doors; in each module an oak
    bottom board, low shelf, back and hat shelf, with a rail and an LED strip under the hat shelf. The low zone holds shoe shelves
    or drawers; a doorway module has only a bridge at the hat shelf line. White top doors run from the hat shelf to the door top, and
    a filler at each wall goes from the floor to the hat shelf in oak and on up in white."""
    (x0, y0), (x1, y1) = spec['front_line']['from'], spec['front_line']['to']
    length = (abs(x1 - x0) + abs(y1 - y0)) * MM
    depth, doors_top = spec['depth'] * MM, door_top(spec, ceiling)
    floor = 0                   # the oak frame stands on the floor finish
    name, finish = spec['object_names']['joinery'], spec['finish']
    oak, white = finish['carcass'], finish['fronts']
    top, hat = doors_top, spec['hat_shelf'] * MM
    half, board = GAP / 2, WALKIN_BOARD
    parts = []

    def part(kind, finish_name, u, d, z, **more):
        parts.append(dict(kind=kind, name=name, finish=finish_name, u=u, d=d, z=z, **more))

    assert spec['ends'] == {'left': 'filler', 'right': 'filler'}, 'a walk-in run has a filler at each wall'
    filler = (length - sum(m['width'] for m in spec['modules']) * MM) / 2
    edges = [filler]
    for m in spec['modules']: edges.append(edges[-1] + m['width'] * MM)
    frame = (FRONT, depth)
    lows = [m['low'] for m in spec['modules']]
    for k, e in enumerate(edges):
        if k == 0: u = (e, e + board)
        elif k == len(edges) - 1: u = (e - board, e)
        elif lows[k] == 'doorway': u = (e - board, e)          # the doorway's cheeks stand in the modules beside it
        elif lows[k - 1] == 'doorway': u = (e, e + board)
        else: u = (e - board / 2, e + board / 2)
        part('panel', oak, u, frame, (floor, top), varies=True)
    part('panel', oak, (edges[0], edges[-1]), frame, (top - board, top), varies=True)
    led_depth, led_thick, led_back, led_in = WALKIN_LED
    rail = (FRONT + depth) / 2
    for k, m in enumerate(spec['modules']):
        a, b = edges[k], edges[k + 1]
        middle = (a + b) / 2
        if m['low'] == 'doorway':
            part('panel', oak, (a, b), frame, (hat, hat + board))
            part('panel', oak, (a, b), (depth - WALKIN_BACK, depth), (hat + board, top - board), varies=True)
        else:
            inner = (a + (board if k == 0 or lows[k - 1] == 'doorway' else board / 2), b - (board if k == len(lows) - 1 or lows[k + 1] == 'doorway' else board / 2))
            part('plinth', PLINTH_FINISH, inner, (PLINTH_SETBACK, PLINTH_SETBACK + PLINTH_FACE), (floor, WALKIN_PLINTH))
            part('panel', oak, inner, frame, (WALKIN_PLINTH, WALKIN_PLINTH + board))
            part('panel', oak, inner, frame, (WALKIN_LOW_SHELF - board, WALKIN_LOW_SHELF))
            part('panel', oak, inner, frame, (hat - board, hat))
            part('panel', oak, inner, (depth - WALKIN_BACK, depth), (WALKIN_PLINTH + board, top - board), varies=True)
            part('fitting', 'opal diffuser', (inner[0] + led_in, inner[1] - led_in), (led_back, led_back + led_depth), (hat - board - led_thick, hat - board))
            r = WALKIN_RAIL_DIAMETER / 2
            part('fitting', 'black steel', inner, (rail - r, rail + r), (WALKIN_RAIL - r, WALKIN_RAIL + r))
            if m['low'] == 'shoes':
                part('panel', oak, inner, frame, (WALKIN_SHOE_SHELF - board, WALKIN_SHOE_SHELF))
            else:
                assert m['low'] == 'drawers', f"unknown low zone {m['low']}"
                part('panel', oak, (middle - board / 2, middle + board / 2), frame, (WALKIN_PLINTH + board, WALKIN_LOW_SHELF - board))
                for p, q in ((a + half, middle - half), (middle + half, b - half)):
                    for z0, z1 in ((WALKIN_PLINTH + board, WALKIN_SHOE_SHELF), (WALKIN_SHOE_SHELF, WALKIN_LOW_SHELF)):
                        part('front', finish['drawers'], (p, q), (0, FRONT), (z0 + half, z1 - half), face='drawers')
        for p, q in ((a + half, middle - half), (middle + half, b - half)):
            part('front', white, (p, q), (0, FRONT), (hat + half, doors_top - half), face='doors', varies=True)
    for u in ((0, edges[0] - half), (edges[-1] + half, length)):
        part('filler', oak, u, (0, FRONT), (floor, hat - half), end='filler', width=filler)
        part('filler', white, u, (0, FRONT), (hat + half, doors_top - half), end='filler', width=filler, varies=True)
    strip_above(lambda kind, n, *a, **k: part(kind, *a, **k), spec, ceiling, [(0, length, doors_top)])
    return parts, length


def front_facts(p, along):
    """For a front: its face (doors, drawers, flap or fixed), `out`, the way it faces in plan, `hinge`, the side it hinges on as
    seen from in front of it (seen from the far side, a back-bank front's left is the run's right), and the fixture over it."""
    if p['kind'] != 'front': return {}
    ax, ay = along
    back = p.get('side') == 'back'
    out = [-ay, ax] if back else [ay, -ax]
    hinge = p.get('hinge')
    if back and hinge in ('left', 'right'): hinge = {'left': 'right', 'right': 'left'}[hinge]
    return ({'face': p['face'], 'out': [round(v, 6) + 0.0 for v in out]} | ({'hinge': hinge} if hinge else {})
            | ({'fixture': p['fixture']} if 'fixture' in p else {}))


def hinge_axis(row):
    """For a door row: (hinge point in plan, unit vector from the hinge to the free edge, width). The hinge sits at the front
    corner on the hinge side, so the open door stays within its own width."""
    (x0, y0, _, x1, y1, _), (ox, oy) = row['b'], row['out']
    right = (-oy, ox)                                   # the viewer's right, facing the front
    lead = right if row['hinge'] == 'right' else (-right[0], -right[1])
    pick = lambda lo, hi, k: hi if k > 0 else lo
    hx = pick(x0, x1, lead[0] or ox)
    hy = pick(y0, y1, lead[1] or oy)
    width = abs(x1 - x0) if abs(right[0]) > 0.5 else abs(y1 - y0)
    return (hx, hy), (-lead[0], -lead[1]), width


def in_swing(row, point):
    """Whether a plan point is in the quarter circle a door sweeps opening to 90 degrees."""
    (hx, hy), (lx, ly), w = hinge_axis(row)
    px, py = point[0] - hx, point[1] - hy
    ox, oy = row['out']
    return px * px + py * py <= w * w and px * lx + py * ly >= -1e-9 and px * ox + py * oy >= -1e-9


def swing_points(row, n=12):
    (hx, hy), (lx, ly), w = hinge_axis(row)
    ox, oy = row['out']
    return [(hx + (lx * i + ox * j) * w / n, hy + (ly * i + oy * j) * w / n) for i in range(n + 1) for j in range(n + 1) if i * i + j * j <= n * n]


def run_axes(rows):
    """{run: 0 if it runs along x, 1 along y}, from the way its fronts face."""
    return {run: 0 if abs(f['out'][1]) > 0.5 else 1 for run, rr in rows.items() for f in rr[::-1] if f['kind'] == 'front'}


def corner_cupboard_breaks(rows):
    """(run, rule, what) for each L corner cupboard whose legs do not meet: the open side of the leg round the corner must close on
    the other leg's carcass, at the same heights. Behind the rail's channel the corner square's carcass stands back for the
    channel, so only the carcass under it is checked."""
    out, axis = [], run_axes(rows)
    legs = [r for run in rows.values() for r in run if r['kind'] == 'carcass' and 'corner_cupboard' in r and not r.get('behind_channel')]
    for r in (r for r in legs if 'open_side' in r):
        k = axis[r['run']]
        face = r['b'][k] if r['open_side'] == 'min' else r['b'][k + 3]
        meets = [o for o in legs if o['corner_cupboard'] == r['corner_cupboard'] and o['run'] != r['run'] and o['b'][2] == r['b'][2] and o['b'][5] == r['b'][5]
                 and abs((o['b'][k + 3] if r['open_side'] == 'min' else o['b'][k]) - face) < 1e-4]
        if not meets:
            out.append((r['run'], 'corner cupboard', f"{r['corner_cupboard']}: the leg's open side at {face}, {round(r['b'][2], 3)} to {round(r['b'][5], 3)} high, meets no carcass of the other leg"))
    return out


def corner_cupboard_report(rows):
    """One line per L corner cupboard: its legs, each a run's carcass, and that it is one carcass with no side between them."""
    out, axis = [], run_axes(rows)
    for name in sorted({r['corner_cupboard'] for run in rows.values() for r in run if 'corner_cupboard' in r}):
        whole = [r for run in rows.values() for r in run if r.get('corner_cupboard') == name]
        legs = [r for r in whole if not r.get('behind_channel')]
        z0, z1 = min(r['b'][2] for r in whole), max(r['b'][5] for r in whole)
        spans = []
        for run in sorted({r['run'] for r in legs}, key=name.index):
            mine = [r for r in legs if r['run'] == run]
            k = axis[run]
            a, b = min(r['b'][k] for r in mine), max(r['b'][k + 3] for r in mine)
            spans.append(f"{run} {round((b - a) * 1000)} ({'xy'[k]} {round(a * 1000)} to {round(b * 1000)})")
        out.append(f"{name}: one L carcass, legs {' and '.join(spans)}, {round(z0 * 1000)} to {round(z1 * 1000)} high, no side between the legs")
    return out


def hinge_report(rows):
    """The hinge schedule: each door whose spec gives its hinge angle, with its size and side."""
    out, axis = [], run_axes(rows)
    for run, rr in rows.items():
        for r in (r for r in rr if r['kind'] == 'front' and 'hinge_angle' in r):
            k = axis[run]
            out.append(f"{run}: {r['o']} at {'xy'[k]} {round(r['b'][k] * 1000, 1)}, {round((r['b'][k + 3] - r['b'][k]) * 1000, 1)} x {round((r['b'][5] - r['b'][2]) * 1000, 1)}: "
                       f"hinged {r['hinge']}, {r['hinge_angle']}° wide-angle hinge")
    return out


def ceiling_plan_report(rows):
    """Where a declared beam or soffit shapes a run: the top units that stop under one, the fillers beside it and the carcasses and
    panels notched round it."""
    out, axis = [], run_axes(rows)
    mm = lambda v: round(v * 1000, 1)
    for run, rr in rows.items():
        if run not in axis: continue        # no fronts, so nothing stops under a beam
        k = axis[run]
        along = lambda b: f"{'xy'[k]} {mm(b[k])} to {mm(b[k + 3])}"
        line = max((r['b'][5] + GAP / 2 for r in rr if r['kind'] == 'front' and r.get('height') == 'to suit'), default=None)
        stopped = [r for r in rr if r['kind'] == 'front' and 'stops_under' in r]
        for r in stopped:
            out.append(f"{run}: {r['o']} at {along(r['b'])}: door top {mm(r['b'][5] + GAP / 2)}, under {' and '.join(r['stops_under'])}; the run's door line is {mm(line)}")
        for r in (r for r in rr if 'filler_beside' in r):
            out.append(f"{run}: filler {r['o']}, {r['m']}, at {along(r['b'])}, {mm(r['b'][k + 3] - r['b'][k])} x {mm(r['b'][5] - r['b'][2])} "
                       f"({mm(r['b'][2])} to {mm(r['b'][5])}), beside {' and '.join(r['filler_beside'])}")
        notches = {}
        for r in (r for r in rr if 'notch' in r): notches.setdefault((r['kind'], tuple(r['notch']), r['notch_under']), []).append(r)
        for (kind, n, name), pieces in notches.items():
            d = 1 - k
            whole = [min(p['b'][i] for p in pieces) for i in range(3)] + [max(p['b'][i] for p in pieces) for i in range(3, 6)]
            faces = [v for r in rr if r['kind'] == 'front' and min(r['b'][k + 3], whole[k + 3]) - max(r['b'][k], whole[k]) > 1e-6 and r['b'][5] > n[2]
                     for v in (r['b'][d], r['b'][d + 3])]
            near = min((n[d], n[d + 3]), key=lambda v: min(abs(v - f) for f in faces)) if faces else None
            above = f'; {mm(max(abs(near - f) for f in faces))} deep from the door face above it' if faces else ''
            out.append(f"{run}: {kind} at {along(whole)} notched round {name} at its back top: {mm(n[d + 3] - n[d])} deep ({'xy'[d]} {mm(n[d])} to "
                       f"{mm(n[d + 3])}) by {mm(n[5] - n[2])} high ({mm(n[2])} to {mm(n[5])}){above}")
    return out


def corner_swing_breaks(rows):
    """(run, rule, what) for each pair of doors on different runs whose swings overlap, at overlapping heights: doors that open into
    each other at an internal corner."""
    doors = [r for run in rows.values() for r in run if r['kind'] == 'front' and r.get('hinge') in ('left', 'right')]
    out = []
    for i, a in enumerate(doors):
        for b in doors[i + 1:]:
            if a['run'] == b['run'] or min(a['b'][5], b['b'][5]) - max(a['b'][2], b['b'][2]) <= 1e-6: continue
            if any(in_swing(b, p) for p in swing_points(a)) or any(in_swing(a, p) for p in swing_points(b)):
                out.append((a['run'], 'corner swing', f"the door at {[round(v, 3) for v in a['b'][:2]]} ({a['hinge']} hinge) and {b['run']}'s at {[round(v, 3) for v in b['b'][:2]]} ({b['hinge']} hinge) open into each other"))
    return out


def rows_from(spec, parts):
    (x0, y0), (x1, y1) = spec['front_line']['from'], spec['front_line']['to']
    length = (abs(x1 - x0) + abs(y1 - y0)) * MM
    ax, ay = (x1 - x0) * MM / length, (y1 - y0) * MM / length          # along the run, left to right
    dx, dy = -ay, ax                                                    # from the door face to the wall
    floor = finished_floor(spec)
    boxes = drawer_boxes()
    rows = []
    def world(u, d, z):
        xs = sorted(x0 * MM + ax * a + dx * b for a, b in zip(u, d))
        ys = sorted(y0 * MM + ay * a + dy * b for a, b in zip(u, d))
        return [xs[0], ys[0], floor + z[0], xs[1], ys[1], floor + z[1]]
    for p in parts:
        box = world(p['u'], p['d'], p['z'])
        rows.append({'run': spec['run'], 'room': p.get('room', spec['room']), 'kind': p['kind'], 'o': p['name'], 'm': RENDER_MATERIAL[p['finish']], 'b': [round(v, 4) for v in box]}
                    | ({'top': 'to suit'} if p.get('to_suit') else {}) | ({'height': 'to suit'} if p.get('varies') else {})
                    | ({'strip_height': p['strip_height']} if 'strip_height' in p else {})
                    | ({'finger_pull': round(p['finger_pull'] * 1000, 1)} if 'finger_pull' in p else {})
                    | ({'no_gap': p['no_gap']} if 'no_gap' in p else {})
                    | ({'shadow_gap': [round(floor + v, 4) for v in p['shadow_gap']]} if 'shadow_gap' in p else {})
                    | ({'fixture_body': [round(v, 4) for v in world(*p['fixture_body'])]} if 'fixture_body' in p else {})
                    | ({'houses': {'what': p['houses']['what'], 'body': [round(v, 4) for v in world(*p['houses']['body'])]}} if 'houses' in p else {})
                    | ({k: True for k in ('open_top', 'behind_channel', 'merged') if p.get(k)})
                    | ({'corner_cupboard': p['corner_cupboard']} if 'corner_cupboard' in p else {})
                    | ({'open_side': 'min' if (p['open_side'] == 'left') == (ax + ay > 0) else 'max'} if 'open_side' in p else {})
                    | ({'hinge_angle': p['hinge_angle']} if 'hinge_angle' in p else {})
                    | ({'notch': [round(v, 4) for v in world(*p['notch'])], 'notch_under': p['notch_under']} if 'notch' in p else {})
                    | ({k: p[k] for k in ('filler_beside', 'stops_under') if k in p})
                    | ({'inner_drawer': p['inner_drawer'] | {'z': [round(floor + v, 4) for v in p['inner_drawer']['z']]}} if 'inner_drawer' in p else {})
                    | ({'box': chosen_box(p, boxes)} if p['kind'] == 'front' and p.get('face') == 'drawers' and chosen_box(p, boxes) else {})
                    | front_facts(p, (ax, ay)))
    return rows


def rule_breaks(spec, parts, length, ceiling):
    """(rule, what is wrong) for every house rule the run breaks."""
    near = lambda a, b: abs(a - b) < 1e-6
    mm = lambda v: round(v * 1000, 1)
    overlap = lambda a, b: min(a[1], b[1]) - max(a[0], b[0])
    half, out = GAP / 2, []
    fronts = [p for p in parts if p['kind'] == 'front' and 'group' not in p]
    fillers = [p for p in parts if p['kind'] == 'filler']
    grooves = [p for p in parts if p.get('groove')]
    faces = fronts + [f for f in fillers if 'group' not in f]
    is_filler = lambda p: p['kind'] == 'filler'

    def right_of(a):
        """The next front or filler along the run, in a's plane and at its heights."""
        level = [b for b in faces if b is not a and near(b['d'][0], a['d'][0]) and overlap(a['z'], b['z']) > OPEN_BETWEEN_TIERS and b['u'][0] >= a['u'][1] - 1e-6]
        return min(level, key=lambda b: b['u'][0], default=None)

    def above(a):
        column = [b for b in faces if b is not a and overlap(a['u'], b['u']) > 1e-6 and b['z'][0] >= a['z'][1] - 1e-6]
        return min(column, key=lambda b: b['z'][0], default=None)

    def below(a):
        return any(b is not a and overlap(a['u'], b['u']) > 1e-6 and b['z'][1] <= a['z'][0] + 1e-6 for b in faces)

    if not faces: return out + strip_breaks(spec, parts)      # a bench whose doors were too low to build
    within = [p for p in faces if not p.get('beyond')] or faces       # wall units run on past a corner end, over the next run
    first, last = min(within, key=lambda p: p['u'][0]), max(within, key=lambda p: p['u'][1])
    if spec['ends']['left'] == 'panel' and not near(first['u'][0], half):
        out.append(('exposed end', f"the first front starts {mm(first['u'][0])} from the end, so it does not lap the end panel"))
    if spec['ends']['right'] == 'panel' and not near(last['u'][1], length - half):
        out.append(('exposed end', f"the last front stops {mm(length - last['u'][1])} from the end, so it does not lap the end panel"))
    for a in faces:
        b = right_of(a)
        if b is not None and b['u'][0] - a['u'][1] < OPEN_BETWEEN_TIERS and not near(b['u'][0] - a['u'][1], GAP): out.append(('gaps', f"{mm(b['u'][0] - a['u'][1])} between fronts at {mm(a['u'][1])} along the run"))
    covered = (first['u'][0] - (0 if is_filler(first) else half), last['u'][1] + (0 if is_filler(last) else half))
    past_side = next((s for s in ('left', 'right') if spec['ends'][s] == 'corner'), None) if 'uppers_to_wall' in spec else None
    runs_on = lambda side, v: past_side == side and (v < 0 if side == 'left' else v > length)
    if not (near(covered[0], 0) or runs_on('left', covered[0])) or not (near(covered[1], length) or runs_on('right', covered[1])): out.append(('panel edge', f'fronts cover {mm(covered[0])} to {mm(covered[1])} of {mm(length)}, leaving an edge showing'))
    with_door_line = spec['type'] in TYPES_WITH_DOOR_TOP and not spec.get('freestanding')
    for a in faces:
        b = above(a)
        if b is not None:
            gap = b['z'][0] - a['z'][1]
            # a handle groove or a shadow gap between them: the gap is its height, to within half a gap at each front
            spans = [g.get('shadow_gap', g['z']) for g in grooves if overlap(g['u'], a['u']) > 1e-6]
            handle = any(abs(z0 - a['z'][1]) <= half + 1e-6 and abs(z1 - b['z'][0]) <= half + 1e-6 for z0, z1 in spans)
            if gap < OPEN_BETWEEN_TIERS and not near(gap, GAP) and not handle: out.append(('gaps', f"{mm(gap)} between {a['name']} at {mm(a['z'][1])} and the front above"))
        elif with_door_line and not a.get('base_only'):
            top, line = a['z'][1] + half, door_top(spec, ceiling_over(spec, ceiling, a['u'], a['d'])[0])
            # a column may stop short of the door line only where its top box was too low to build, or under an open niche up to it
            open_above = any(p['kind'] == 'panel' and overlap(p['u'], a['u']) > 1e-6 and p['z'][0] >= a['z'][1] - 1e-6 and near(p['z'][1], line) for p in parts)
            if not near(top, line) and not (top < line and line - top < MIN_TOP_BOX) and not open_above:
                out.append(('door top', f"{a['name']} tops out at {mm(top)}, not {mm(line)}"))
        if not below(a) and a['z'][0] < OPEN_BETWEEN_TIERS + PLINTH and not near(a['z'][0], PLINTH + half):
            out.append(('plinth', f"{a['name']} starts {mm(a['z'][0] - half)} above the floor"))
    for p in fronts + [p for p in parts if p['kind'] == 'front' and 'group' in p]:
        w, h = p['u'][1] - p['u'][0] + GAP, nominal_height(p)
        where = f"at {mm(p['u'][0] - half)} along the run"
        if h - GAP > MAX_DOOR_HEIGHT + 1e-6: out.append(('door height', f"{p['name']} {where} is {mm(h - GAP)} tall"))
        widest = MAX_FULL_HEIGHT_WIDTH if h > FULL_HEIGHT + 1e-6 else MAX_HINGED_WIDTH
        if p['face'] == 'doors' and w > widest + 1e-6:
            out.append(('door width', f"{p['name']} {where} is a {mm(w)} hinged door" + (f", {mm(h)} high" if h > FULL_HEIGHT + 1e-6 else '')))
        if p.get('varies') and h < MIN_TOP_BOX - 1e-9: out.append(('top box', f"{p['name']} {where} is {mm(h)} high, under {mm(MIN_TOP_BOX)}"))
        for size in ((w,) if p.get('varies') or p.get('vent') else (w, h)):       # a top box's height follows the ceiling, a vent panel's the appliance
            if not near(mm(size) % NOMINAL_STEP, 0) and not near(mm(size) % NOMINAL_STEP, NOMINAL_STEP):
                out.append(('nominal size', f"{p['name']} {where} has a nominal size of {mm(size)}"))
    all_fronts = [p for p in parts if p['kind'] == 'front']

    def beside(filler):
        """The front nearest a filler at its heights."""
        level = [f for f in all_fronts if overlap(f['z'], filler['z']) > 0]
        return min(level, key=lambda f: min(abs(f['u'][0] - filler['u'][1]), abs(filler['u'][0] - f['u'][1])), default=None)

    for p in fillers:
        front = beside(p)
        # the filler rule is for doors that swing against a wall
        if p['end'] != 'corner' and (front is None or front['face'] != 'doors'): continue
        rule, want = ('corner', CORNER_STRIP) if p['end'] == 'corner' else ('filler', FILLER)
        # against another run's door face is an internal corner, where that run carries the corner strip: no wall filler width applies
        fits = near(p['width'], want) if rule == 'corner' else p['end'] == 'against fronts' or FILLER - 1e-6 <= p['width'] <= MAX_FILLER + 1e-6
        if not fits: out.append((rule, f"{p['name']} is {mm(p['width'])} wide, not {mm(want)}" + ('' if rule == 'corner' else f' to {mm(MAX_FILLER)}')))
        doors_finish = front['finish'] if front is not None and 'group' not in p else spec['finish']['fronts']
        if p['finish'] != doors_finish: out.append((rule, f"{p['name']} is {p['finish']}, the doors beside it are {doors_finish}"))
    zones = keep_clear(parts)
    for f in fronts:
        if f.get('hinge') in ('left', 'right'):
            for what in beside_hinge(f, zones):
                out.append(('door swing', f"{f['name']} at {mm(f['u'][0])} along the run hinges on its {f['hinge']}, beside the {what}: open, it stands across it"))
    for side in ('left', 'right'):
        if spec['ends'][side] == 'covered' and not spec.get('covered_by'):
            out.append(('covered end', f'the {side} end is covered, but covered_by does not say by what'))
    if spec['ends']['right'] == 'corner' and not spec.get('blind_corner'):
        out.append(('corner', 'the run ends at an internal corner without a blind corner unit'))
    return (out + strip_breaks(spec, parts) + fit_breaks(spec, parts, length) + carcass_finish_breaks(spec, parts, length)
            + drawer_breaks(parts, drawer_boxes()) + channel_breaks(parts) + vent_space_breaks(parts) + beam_breaks(spec, parts))


def nominal_height(p):
    """A front's height plus the gap it gives up: half a gap at each edge that sits inside its line."""
    return p['z'][1] - p['z'][0] + GAP / 2 * (2 - len(p.get('no_gap', ())))


def channel_bands(parts):
    """{module: (u0, u1, {(bottom, top) of each channel over its units})} for every module the rail runs over."""
    out = {}
    for p in parts:
        if p.get('rail') != 'back': continue
        for i, u0, u1 in p['stretch']:
            out.setdefault(i, (u0, u1, set()))[2].add(tuple(round(v, 6) for v in p['shadow_gap']))
    return out


def channel_breaks(parts):
    """Mike: a channel line may stop beside a unit without it, but not change height between two adjoining units under the rail.
    Modules under the rail with nothing between them adjoin: an appliance or a tall unit between ends the stretch."""
    bands, out = channel_bands(parts), []
    show = lambda bs: ', '.join(f'{round(a * 1000)} to {round(b * 1000)}' for a, b in sorted(bs))
    for i in sorted(bands):
        if i + 1 not in bands: continue
        mine, next_ = bands[i][2], bands[i + 1][2]
        if mine - next_ and next_ - mine:
            out.append(('channel line', f'the channel at {show(mine - next_)} steps to {show(next_ - mine)} at {round(bands[i][1] * 1000, 1)} along the run'))
    return out


def vent_space_breaks(parts):
    """Mike: nothing is built in the space behind a vent panel, where the air rises to the upper gap. The panel's own lining and
    cleats are its edges; a skin-thin touch does not count."""
    out = []
    for panel in (p for p in parts if 'space_behind' in p):
        space = panel['space_behind']
        for p in parts:
            if p.get('vent'): continue
            if all(min(p[k][1], space[k][1]) - max(p[k][0], space[k][0]) > SKIN + 1e-6 for k in ('u', 'd', 'z')):
                out.append(('vent space', f"a {p['kind']} ({p['name']}) is in the space behind the vent panel at {round(panel['u'][0] * 1000, 1)} along the run"))
    return out


def run_warnings(spec, parts):
    """What a run's sheet should be checked for, though no rule is broken: fronts made small by the rail's channels, a fixture whose
    body reaches into the top channel, and a vent panel's gaps."""
    out = []
    mm = lambda v: round(v * 1000, 1)
    stacks = {}
    for p in parts:
        if p['kind'] == 'front' and 'channel' in p and p.get('side') != 'back': stacks.setdefault((p['module'], p['leaf']), []).append(p)
    for (i, k), stack in sorted(stacks.items()):
        if len(stack) < 3 or k: continue        # one line per unit, not per leaf
        stack.sort(key=lambda p: p['z'][0])
        sizes = ', '.join(f'{round(nominal_height(p) * 1000)}' for p in stack)
        out.append(f"{spec['run']}: {len(stack)} fronts under the rail at {mm(stack[0]['u'][0])} along the run, each with its own channel: {sizes} high (nominal)")
    data = appliances()
    bands = channel_bands(parts)
    for i, m in enumerate(spec.get('modules', []) if bands else []):
        if m.get('fixture') not in data or i not in bands: continue
        f = data[m['fixture']]
        reach = rail_of(spec)['plane'] + SKIN       # the body hangs under the top, through the top channel's height
        if f['body_below_top'] > 0 and reach - f['front_inset'] * MM > f['channel_overlap'] * MM + 1e-9:
            out.append(f"{spec['run']}: the {m['fixture']} body ({f['model']}) reaches {mm(reach - f['front_inset'] * MM)} into the top channel at "
                       f"{mm(bands[i][0])} along the run, over the {f['channel_overlap']} allowed")
    for p in (p for p in parts if 'gaps' in p):
        (a0, a1), (b0, b1) = p['gaps']['below'], p['gaps']['above']
        if abs((a1 - a0) - (b1 - b0)) > 1e-6:
            out.append(f"{spec['run']}: the vent panel's gaps differ: {mm(a1 - a0)} under it, {mm(b1 - b0)} over it")
        need = data[p['appliance']]['vent_open_area_cm2']
        area = p['housing'] * (b1 - b0) * 1e4
        if area < need - 1e-6:
            out.append(f"{spec['run']}: the vent panel's upper gap is open {round(area)} cm2 ({mm(p['housing'])} x {mm(b1 - b0)}), under the {need} cm2 set for the {p['appliance']}")
    return out


SLOT = 0.005    # a gap this narrow between parts is not a view in


def visible_carcass_faces(spec, parts, length):
    """(carcass, face) for each carcass face seen from the room: a side, or an underside above the plinth, from which a straight line
    reaches the room past every other part: forward past the fronts, sideways out of a free end, or out of the back of a freestanding
    unit. Fronts and backs are left to the front-fit rule and the wall; tops sit under a worktop or the strip."""
    eps, inset, n = SLOT + 0.001, 0.002, 6      # points start just clear of the widened parts beside the face
    ends, free = spec['ends'], spec.get('freestanding', False)

    def through(p, u, d, z, axis):
        """Whether part p is on the line through (u, d, z) along axis. Across the line each part is taken SLOT wider, so a line
        through the gap between two fronts does not count as seeing in."""
        slot = 0 if axis is None else SLOT
        return all(p[k][0] - slot <= v <= p[k][1] + slot for k, v in (('u', u), ('d', d), ('z', z)) if k != axis)

    def seen(u, d, z, own, sideways):
        if u < 0 and ends['left'] != 'free' or u > length and ends['right'] != 'free': return False     # the wall or the next run
        others = [p for p in parts if p is not own]
        if any(through(p, u, d, z, None) for p in others): return False
        forward = not any(through(p, u, d, z, 'd') and p['d'][0] <= d for p in others)
        back = free and not any(through(p, u, d, z, 'd') and p['d'][1] >= d for p in others)
        side = sideways and ends['left' if sideways < 0 else 'right'] == 'free' and not any(
            through(p, u, d, z, 'u') and (p['u'][0] <= u if sideways < 0 else p['u'][1] >= u) for p in others)
        return forward or back or side

    def grid(a, b):
        return [a + inset + (b - a - 2 * inset) * k / (n - 1) for k in range(n)]
    out = []
    for c in (p for p in parts if p['kind'] == 'carcass'):
        (u0, u1), (d0, d1), (z0, z1) = c['u'], c['d'], c['z']
        faces = {'left': [(max(u0, 0) - eps, d, z, -1) for d in grid(d0, d1) for z in grid(z0, z1)] if u0 >= 0 else [],
                 'right': [(min(u1, length) + eps, d, z, 1) for d in grid(d0, d1) for z in grid(z0, z1)] if u1 <= length else []}
        if z0 > PLINTH + eps:      # less where a lining lies against it: a shadow gap's skin covers the face it lines
            lined = lambda u, d: any(p is not c and abs(p['z'][1] - z0) < 1e-9 and p['u'][0] <= u <= p['u'][1] and p['d'][0] <= d <= p['d'][1] for p in parts)
            faces['underside'] = [(u, d, z0 - eps, 0) for u in grid(max(u0, 0), min(u1, length)) for d in grid(d0, d1) if not lined(u, d)]
        out += [(c, face) for face, points in faces.items() if any(seen(u, d, z, c, side) for u, d, z, side in points)]
    return out


def drawer_boxes():
    return json.load(open(DRAWER_BOXES))


def box_for(height, boxes):
    """(size, front height left over) of the largest drawer box a front this high takes, or None under the smallest."""
    fits = [(size, least) for size, least in boxes['least_front_height'].items() if least <= round(height * 1000, 1) + 1e-6]
    if not fits: return None
    size, least = max(fits, key=lambda f: f[1])
    return size, round(height * 1000 - least, 1)


def box_mark(code, boxes):
    """A drawer box's code, side height and usable inside height (the side less the bottom), in mm."""
    side = boxes['side_height'][code]
    return {'box': code, 'side': side, 'inside': round(side - boxes['bottom'], 1)}


def chosen_box(p, boxes):
    """The box behind a drawer front, as box_mark gives it: the largest its height takes, less an inner drawer's behind it; None
    under the smallest."""
    inner = p.get('inner_drawer')
    fit = box_for(p['z'][1] - p['z'][0] - (boxes['least_front_height'][inner['box']] * MM if inner else 0), boxes)
    return box_mark(fit[0], boxes) if fit else None


def drawer_stacks(parts):
    """The drawer fronts of each unit stack, bottom first: the drawers of one module and leaf, in a run built of modules."""
    stacks = {}
    for p in parts:
        if p['kind'] == 'front' and p['face'] == 'drawers' and 'module' in p:
            stacks.setdefault((p['module'], p['leaf']), []).append(p)
    return [sorted(s, key=lambda p: p['z'][0]) for s in stacks.values()]


def drawer_breaks(parts, boxes):
    """Every drawer front must take the smallest box, and the lower drawers of a two- or three-drawer unit the lower drawer box."""
    least = min(boxes['least_front_height'].values())
    lower = boxes['least_front_height'][boxes['lower_drawer_box']]
    where = lambda p: f"{p['name']} at {round(p['u'][0] * 1000, 1)} along the run, {round(p['z'][0] * 1000, 1)} up"
    high = lambda p: round((p['z'][1] - p['z'][0]) * 1000, 1)
    out = [('drawer box', f"{where(p)} is {high(p)} high, under the smallest {boxes['name']} front, {least}")
           for p in parts if p['kind'] == 'front' and p['face'] == 'drawers' and high(p) < least - 1e-6]
    for p in (p for p in parts if 'inner_drawer' in p):
        inner = p['inner_drawer']
        left = high(p) - boxes['least_front_height'][inner['box']]
        if left < least - 1e-6:
            out.append(('drawer box', f"{where(p)} is {high(p)} high: an inner drawer {inner['box']} behind it leaves {round(left, 1)} for its own box, under the smallest, {least}"))
    for stack in drawer_stacks(parts):
        if len(stack) in (2, 3):
            out += [('drawer box', f"{where(p)} is a lower drawer {high(p)} high, under the {boxes['lower_drawer_box']} box's {lower}")
                    for p in stack[:-1] if high(p) < lower - 1e-6]
    return out


def drawer_report(spec, parts, boxes):
    """Per drawer front: its height, the box it takes and the front height left over; behind a front with an inner drawer, the box
    in the height the inner drawer leaves, and the inner drawer's."""
    out = []
    for p in sorted((p for p in parts if p['kind'] == 'front' and p['face'] == 'drawers'), key=lambda p: (p.get('side', ''), p['u'][0], p['z'][0])):
        h = round((p['z'][1] - p['z'][0]) * 1000, 1)
        inner = p.get('inner_drawer')
        fit = box_for(p['z'][1] - p['z'][0] - (boxes['least_front_height'][inner['box']] * MM if inner else 0), boxes)
        side = ', far side' if p.get('side') == 'back' else ''
        sized = lambda b: f"{boxes['name']} {b['box']} (side {b['side']:g}, {b['inside']:g} inside)"
        took = f"{sized(box_mark(fit[0], boxes))}, {fit[1]} left over" if fit else f"no {boxes['name']} box"
        if inner: took += f", under an inner drawer {sized(inner)}"
        out.append(f"{spec['run']}: {p['name']} at {round(p['u'][0] * 1000, 1)} along{side}, {round(p['z'][0] * 1000, 1)} up: {h} high, {took}")
    return out


def front_beside(carcass, parts, spec):
    """The finish of the fronts on a carcass, or the run's fronts where it has none."""
    on = [f for f in parts if f['kind'] == 'front' and min(f['u'][1], carcass['u'][1]) > max(f['u'][0], carcass['u'][0]) and min(f['z'][1], carcass['z'][1]) > max(f['z'][0], carcass['z'][0])]
    return on[0]['finish'] if on else spec['finish']['fronts']


def finish_visible_carcasses(spec, parts, length):
    """A carcass with a face seen from the room takes the finish of its fronts: a finished side or underside."""
    for c, _ in visible_carcass_faces(spec, parts, length):
        c['finish'] = front_beside(c, parts, spec)


def carcass_finish_breaks(spec, parts, length):
    board = 'white carcass board'
    return [('carcass finish', f"{c['name']} at {round(c['u'][0] * 1000, 1)} along the run, {round(c['z'][0] * 1000)} to {round(c['z'][1] * 1000)} high, shows its {face} in {board}")
            for c, face in visible_carcass_faces(spec, parts, length) if c['finish'] == board and front_beside(c, parts, spec) != board]


def fit_breaks(spec, parts, length):
    """Where the fronts leave a carcass edge showing: each carcass behind fronts must have its edges covered to within half a gap,
    by the fronts, the fillers beside them, or a handle groove. A run or a unit set to another `fit` (e.g. inset) is not checked."""
    if spec.get('fit', 'overlay') != 'overlay': return []
    near = lambda a, b: abs(a - b) < 1e-6
    overlap = lambda a, b: min(a[1], b[1]) - max(a[0], b[0])
    half = GAP / 2
    covers = [p for p in parts if p['kind'] in ('front', 'filler') or p.get('groove')]
    out = []
    for c in (p for p in parts if p['kind'] == 'carcass'):
        u = (max(c['u'][0], 0), min(c['u'][1], length))      # a blind corner runs on behind the next run's fronts
        facing = lambda f: f.get('groove') or near(f['d'][1], c['d'][0]) or near(f['d'][0], c['d'][1])      # a handle groove is routed into the carcass front
        on = [f for f in covers if facing(f) and overlap(f['u'], u) > half and overlap(f['z'], c['z']) > half]
        if not on or any(f.get('fit', 'overlay') != 'overlay' for f in on): continue
        shows = [edge for edge, ok in (('left', min(f['u'][0] for f in on) <= u[0] + half + 1e-6), ('right', max(f['u'][1] for f in on) >= u[1] - half - 1e-6),
                                       ('bottom', min(f['z'][0] for f in on) <= c['z'][0] + half + 1e-6), ('top', max(f['z'][1] for f in on) >= c['z'][1] - half - 1e-6)) if not ok]
        if shows: out.append(('front fit', f"{c['name']} at {round(u[0] * 1000, 1)} along the run, {round(c['z'][0] * 1000)} to {round(c['z'][1] * 1000)} high, shows its {' and '.join(shows)} edge"))
    return out


def strip_breaks(spec, parts):
    out = [('strip', f"the strip is {spec['strip_height']} high, not {round(STRIP_HEIGHT * 1000)}")] if spec.get('strip_height', STRIP_HEIGHT * 1000) != STRIP_HEIGHT * 1000 else []
    for p in parts:
        if p['kind'] == 'strip':
            setback = p['d'][0] - p.get('plane', 0)
            if abs(setback - STRIP_SETBACK) > 1e-6: out.append(('strip', f"{p['name']} is set back {round(setback * 1000, 1)} from the doors under it"))
            if p['finish'] not in (STRIP_FINISH, p.get('unit_finish')): out.append(('strip', f"{p['name']} is {p['finish']}"))
            high = p['z'][1] - p['z'][0]
            if high > tallest_strip(spec) + STRIP_TOLERANCE:
                out.append(('strip', f"{p['name']} at {round(p['u'][0] * 1000, 1)} along the run is {round(high * 1000)} high, over its {round(tallest_strip(spec) * 1000)}"))
    return out


def module_named(parts, what):
    """' (modules[i])' for a break placed 'at <mm> along the run': the spec's module whose fronts span that place, so the spec's author
    finds it; '' for a break placed nowhere, or past the run's modules."""
    at = re.search(r' at (-?[\d.]+) along the run', what)
    if at is None: return ''
    u, spans = float(at.group(1)) * MM, {}
    for p in parts:
        if p['kind'] == 'front' and 'module' in p and not p.get('beyond') and p.get('side') != 'back':
            a, b = spans.get(p['module'], (p['u'][0], p['u'][1]))
            spans[p['module']] = (min(a, p['u'][0]), max(b, p['u'][1]))
    near = [(a, i) for i, (a, b) in spans.items() if a - GAP - 1e-6 <= u < b + GAP / 2]
    return f' (modules[{max(near)[1]}])' if near else ''


def house_rules(spec, parts, length, ceiling, across=()):
    """The rule breaks the spec does not excuse, the exceptions it uses, and the exceptions it no longer needs. across: the
    (rule, what) breaks found between this run and others."""
    breaks = [(rule, what + module_named(parts, what)) for rule, what in rule_breaks(spec, parts, length, ceiling)] + list(across)
    exceptions = spec.get('exceptions', [])
    # An exception with `where` excuses only the breaks whose text contains it; without, every break of its rule.
    excuse = lambda rule, what: next((e for e in exceptions if e['rule'] == rule and e.get('where', '') in what), None)
    used = [excuse(rule, what) for rule, what in breaks]
    return ([f"{spec['run']}: {rule}: {what}" for (rule, what), e in zip(breaks, used) if e is None],
            [f"{spec['run']}: {rule}: {what}. Reason: {e['reason']}" for (rule, what), e in zip(breaks, used) if e is not None],
            [f"{spec['run']}: exception for '{e['rule']}'" + (f" at '{e['where']}'" if 'where' in e else '') + ' is not needed'
             for e in exceptions if not any(e is u for u in used)])


PARTS = {'wardrobe': wardrobe_parts, 'tiered': tiered_parts, 'vanity': vanity_parts, 'bench': bench_parts, 'walk-in': walkin_parts}
TYPES_WITH_DOOR_TOP = ('wardrobe', 'tiered', 'bench', 'walk-in')    # a vanity and its mirror cabinets stand on their own heights
RENDER_CEILINGS = 'render_ceilings.json'      # the builder's, not a run


def load_specs():
    return with_corner_cupboards([json.load(open(os.path.join(SPECS, f))) for f in sorted(os.listdir(SPECS)) if f.endswith('.json') and f != RENDER_CEILINGS])


def with_corner_cupboards(specs):
    """Mike, 12 Dec: an L-shaped corner cupboard is declared on the end module at a run's blind corner (`corner_cupboard`: the run
    and module round the corner, which must end against this run's fronts). The two make one carcass: this module's runs on into
    the corner square as before, the module round the corner runs on to meet it with no side between them. That module is told
    here, as `corner_leg`: the run it joins."""
    by_run = {s['run']: s for s in specs}
    for s in specs:
        for i, m in enumerate(s.get('modules', [])):
            if 'corner_cupboard' not in m: continue
            c = m['corner_cupboard']
            side = 'right' if i == len(s['modules']) - 1 else 'left'
            assert i in (0, len(s['modules']) - 1) and s['ends'][side] == 'corner' and s.get('blind_corner'), f"{s['run']}: a corner cupboard is the end module at the blind corner"
            other = by_run[c['run']]
            j = c['module'] % len(other['modules'])
            assert j in (0, len(other['modules']) - 1) and other['ends']['left' if j == 0 else 'right'] == 'against fronts', \
                f"{c['run']}: the corner cupboard's other leg is the end module against {s['run']}'s fronts"
            other['modules'][j]['corner_leg'] = s['run']
    return specs


def wall_shelf_rows(spec):
    """A shelf on the walls beside a run, as plan rectangles at one height: given in place, since it follows no run."""
    shelf = spec['wall_shelf']
    top = finished_floor(spec) + shelf['top'] * MM
    return [{'run': spec['run'], 'room': spec['room'], 'kind': 'panel', 'o': shelf['object'], 'm': RENDER_MATERIAL[shelf['finish']],
             'b': [round(v, 4) for v in (x0 * MM, y0 * MM, top - shelf['thickness'] * MM, x1 * MM, y1 * MM, top)]}
            for x0, y0, x1, y1 in shelf['pieces']]


def generate(ceilings=None):
    """Rows per run for every run that has a spec, and what the house rules say about them.

    ceilings: {run: ceiling above its finished floor, in metres}, for the Blender builder. A run not in it, and every run
    when it is left out, is generated at its reference ceiling: the rows the drawings are made from."""
    rows, report, built = {}, {'breaks': [], 'exceptions': [], 'unused_exceptions': [], 'pending': [], 'drawers': [], 'warnings': [], 'hinges': [], 'corner_cupboards': [], 'ceiling_plan': []}, []
    boxes = drawer_boxes()
    for spec in load_specs():
        assert 'ceiling_plan' not in spec or spec['type'] == 'tiered', f"{spec['run']}: only a tiered run is built to a ceiling plan"
        ceiling = (ceilings or {}).get(spec['run'], reference_ceiling(spec))
        parts, length = PARTS[spec['type']](spec, ceiling)
        finish_visible_carcasses(spec, parts, length)
        rows[spec['run']] = rows_from(spec, parts) + (wall_shelf_rows(spec) if 'wall_shelf' in spec else [])
        built.append((spec, parts, length, ceiling))
    across = corner_swing_breaks(rows) + corner_cupboard_breaks(rows)
    for spec, parts, length, ceiling in built:
        mine = [(rule, what) for run, rule, what in across if run == spec['run']]
        for key, found in zip(report, house_rules(spec, parts, length, ceiling, mine)): report[key] += found
        report['pending'] += [f"{spec['run']}: {p['item']}: {p['reason']}" for p in spec.get('pending', [])]
        report['drawers'] += drawer_report(spec, parts, boxes)
        report['warnings'] += run_warnings(spec, parts)
    report['hinges'], report['corner_cupboards'], report['ceiling_plan'] = hinge_report(rows), corner_cupboard_report(rows), ceiling_plan_report(rows)
    return rows, report


def differences(generated, rows, tol=0.001):
    """Where the rows on file differ from the generated ones: every row on file belongs to a run that has a spec, and every generated
    box needs its own box on file, same run, kind, name and material."""
    out = [f'{run}: rows on file, but no spec generates the run' for run in sorted({r['run'] for r in rows} - set(generated))]
    for run, made in generated.items():
        unused = [r for r in rows if r['run'] == run]
        if len(unused) != len(made):
            out.append(f'{run}: {len(made)} rows from the spec, {len(unused)} on file'); continue
        for g in made:
            key = lambda r: (r['kind'], r['o'], r['m'], r['room'], r.get('top'), r.get('height'), r.get('strip_height'), r.get('hinge'))
            same = [r for r in unused if key(r) == key(g)]
            move = lambda r: max(abs(p - q) for p, q in zip(g['b'], r['b']))
            nearest = min(same, key=move, default=None)
            if nearest is None or move(nearest) > tol + 1e-9:
                out.append(f"{run}: {g['kind']} {g['o']} {g['b']} -> " + ('nothing on file' if nearest is None else f"{nearest['b']} ({move(nearest) * 1000:.1f} mm)")); continue
            unused.remove(nearest)
    return out


def write_rows(doc, generated):
    lines = lambda items: '[\n' + ',\n'.join('  ' + json.dumps(i, ensure_ascii=False) for i in items) + '\n ]'
    order = list(dict.fromkeys([r['run'] for r in doc['rows'] if r['run'] in generated] + list(generated)))
    rows = [row for run in order for row in generated[run]]
    with open(ROWS_FILE, 'w') as f:
        f.write('{\n "rows": ' + lines(rows) + '\n}\n')


if __name__ == '__main__':
    doc = json.load(open(ROWS_FILE))
    made, report = generate()
    if '--report' in sys.argv[1:]:
        print(json.dumps(dict(report, differences=differences(made, doc['rows'])))); sys.exit(0)
    for kind, lines in report.items():
        for line in lines: print(f'{kind}: {line}')
    if '--check' in sys.argv[1:]:
        diffs = differences(made, doc['rows'])
        print('\n'.join(diffs) if diffs else f'rows on file match the specs ({", ".join(made)})')
        sys.exit(1 if diffs or report['breaks'] or report['unused_exceptions'] else 0)
    write_rows(doc, made)
    print('rewrote ' + ', '.join(made))
