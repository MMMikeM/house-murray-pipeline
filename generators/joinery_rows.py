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
from levels import FINISHED_FLOOR, SLAB_TOP, CEILING  # noqa: E402

SPECS = os.path.join(ROOT, 'specs')
ROWS_FILE = os.path.join(ROOT, 'sheets', 'joinery_patched.json')
SHEETS_FILE = os.path.join(ROOT, 'sheets', 'joinery_sheets.json')

MM = 0.001

# House rules. A spec that needs to break one says so under "exceptions", with a reason.
GAP = 0.003                 # between fronts; each front gives up half
FILLER = 0.030              # at a wall, in the door finish; scribed on site, so it also takes what the modules leave over
MAX_FILLER = 0.050
PLINTH = 0.100
DOOR_TOP = 2.800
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
PANEL_BELOW_CEILING = 0.003
PULL_WIDTH, PULL_PROUD, PULL_LENGTH = 0.025, 0.028, 0.320
PULL_INSET, PULL_CENTRE = 0.017, 1.050
OPEN_BETWEEN_TIERS = 0.050  # a taller space between two fronts is an open zone, not a gap

def ceiling(run):
    """The ceiling a run stands under, from its sheet: the joinery runs up to it."""
    sheet = next(sh for sh in json.load(open(SHEETS_FILE))['sheets'] if run in sh['runs'])
    return CEILING[sheet['ceiling']]


def door_top(run):
    return min(DOOR_TOP, ceiling(run))


RENDER_MATERIAL = {
    'matt white lacquer': 'Matt White Joinery',
    'white carcass board': 'White Matt Carcass',
    'wall colour': 'Render White',
    'solid oak': 'Oak Furniture HQ',
    'oak veneer': 'Oak',
    'black': 'Black Glass',
    'shadow': 'Gap Shadow',
}


def wardrobe_parts(spec):
    """A straight run of full-height doors with top boxes: end panel at the left, filler at the right wall.

    Parts are in the run's own frame, metres: u along the front line from the left end, d from the door face to the wall, z above the finished floor."""
    assert spec['ends'] == {'left': 'panel', 'right': 'filler'}, 'only a panel at the left and a filler at the right are built so far'
    (x0, y0), (x1, y1) = spec['front_line']['from'], spec['front_line']['to']
    length = (abs(x1 - x0) + abs(y1 - y0)) * MM
    depth, joinery_top, doors_top = spec['depth'] * MM, ceiling(spec['run']), door_top(spec['run'])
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
    fronts_bottom, fronts_top = PLINTH + half, doors_top - half
    for n, m in enumerate(numbered, 1):
        u = (m['u0'] + half, m['u1'] - half)
        split = doors_top - m['top_door'] * MM
        part('front', names['door'].format(n=n), finish['fronts'], u, (0, FRONT), (fronts_bottom, split - half), face=m['face'])
        part('front', names['top_door'].format(n=n), finish['fronts'], u, (0, FRONT), (split + half, fronts_top), face=m['face'])
    pull_z = (PULL_CENTRE - PULL_LENGTH / 2, PULL_CENTRE + PULL_LENGTH / 2)
    for n, m in enumerate(numbered, 1):
        if m['hinge'] == 'left':
            edge = m['u1'] - half - PULL_INSET; u = (edge - PULL_WIDTH, edge)
        else:
            edge = m['u0'] + half + PULL_INSET; u = (edge, edge + PULL_WIDTH)
        part('fitting', names['pull'].format(n=n), finish['pulls'], u, (-PULL_PROUD, 0), pull_z)
    part('carcass', names['carcass'], finish['carcass'], (PANEL, length), (FRONT, depth), (PLINTH, joinery_top))
    part('panel', names['end_panel'], finish['end_panel'], (0, PANEL), (FRONT, depth), (below_finish, joinery_top - PANEL_BELOW_CEILING))
    part('shadow', names['plinth'], 'shadow', (PANEL, length), (PLINTH_SETBACK, PLINTH_SETBACK + PLINTH_FACE), (below_finish, PLINTH))
    part('filler', names['filler'], finish['filler'], (left + half, length), (0, FRONT), (fronts_bottom, fronts_top), end='filler', width=length - left)
    strip_above(part, spec, length, doors_top, joinery_top)
    return parts, length


def strip_above(part, spec, length, doors_top, joinery_top):
    if joinery_top > doors_top + 1e-6:
        part('strip', spec['object_names']['strip'], spec['finish']['strip'], (0, length), (STRIP_SETBACK, STRIP_SETBACK + STRIP), (doors_top, joinery_top))


def tiered_parts(spec):
    """A run whose modules stack units of their own heights and depths: base and wall units, tall units, doors over an appliance opening,
    open niches lined in their own finish.

    Each end is a filler at a wall, a corner strip where the run meets another run's door face, or an end panel the last door laps."""
    (x0, y0), (x1, y1) = spec['front_line']['from'], spec['front_line']['to']
    length = (abs(x1 - x0) + abs(y1 - y0)) * MM
    depth, joinery_top, doors_top = spec['depth'] * MM, ceiling(spec['run']), door_top(spec['run'])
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

    def tiers(m):
        """(bottom, top, how far the door face sits behind the run's front line) for each unit of a module."""
        return [(unit['bottom'] * MM, unit['top'] * MM, depth - unit.get('depth', spec['depth']) * MM) for unit in m['units']]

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
        for unit, (bottom, top, back) in zip(m['units'], tiers(m)):
            if unit['face'] == 'open': continue
            assert unit['face'] == 'doors', 'only door units and open niches are built so far'
            part('front', names['door'], finish['fronts'], (m['u0'] + half, m['u1'] - half), (back, back + FRONT), (bottom + half, top - half), face='doors')
            behind_other_run = m is modules[-1] and spec['ends']['right'] == 'corner'
            for a, b, deep in depth_pieces(*((m['u0'], length + blind) if behind_other_run else inside_panels(m['u0'], m['u1']))):
                part('carcass', names['carcass'], finish['carcass'], (a, b), (back + FRONT, deep), (bottom, top))
    for niche in open_niches(modules):
        lining_parts(part, names['lining'], niche, depth)
    for side, m in (('left', modules[0]), ('right', modules[-1])):
        end = spec['ends'][side]
        if end == 'panel':
            u = (0, PANEL) if side == 'left' else (length - PANEL, length)
            for a, b, deep in depth_pieces(*u):
                part('panel', names['end_panel'], finish['end_panel'], (a, b), (FRONT, deep), (below_finish, joinery_top - PANEL_BELOW_CEILING))
            continue
        u = (0, m['u0'] - half) if side == 'left' else (m['u1'] + half, length)
        line = m['u0'] if side == 'left' else length - m['u1']
        for bottom, top, back in joined(tiers(m)):
            part('filler', names['filler'], finish['filler'], u, (back, back + FRONT), (bottom + half, top - half), end=end, width=line)
    for o in spec.get('openings', []):
        part('opening', names['opening'], 'shadow', (o['left'] * MM, o['right'] * MM), (FRONT, depth), (o['bottom'] * MM, o['top'] * MM))
    strip_above(part, spec, length, doors_top, joinery_top)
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
            key = (unit['bottom'] * MM, unit['top'] * MM, unit['lining'])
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


def rows_from(spec, parts):
    (x0, y0), (x1, y1) = spec['front_line']['from'], spec['front_line']['to']
    length = (abs(x1 - x0) + abs(y1 - y0)) * MM
    ax, ay = (x1 - x0) * MM / length, (y1 - y0) * MM / length          # along the run, left to right
    dx, dy = -ay, ax                                                    # from the door face to the wall
    floor = FINISHED_FLOOR[spec['storey']]
    rows = []
    for p in parts:
        xs = sorted(x0 * MM + ax * u + dx * d for u, d in zip(p['u'], p['d']))
        ys = sorted(y0 * MM + ay * u + dy * d for u, d in zip(p['u'], p['d']))
        box = [xs[0], ys[0], floor + p['z'][0], xs[1], ys[1], floor + p['z'][1]]
        rows.append({'run': spec['run'], 'room': spec['room'], 'kind': p['kind'], 'o': p['name'], 'm': RENDER_MATERIAL[p['finish']], 'b': [round(v, 4) for v in box]})
    return rows


def rule_breaks(spec, parts, length):
    """(rule, what is wrong) for every house rule the run breaks."""
    near = lambda a, b: abs(a - b) < 1e-6
    mm = lambda v: round(v * 1000, 1)
    half, out = GAP / 2, []
    fronts = [p for p in parts if p['kind'] == 'front']
    fillers = [p for p in parts if p['kind'] == 'filler']
    columns = {}
    for p in fronts + fillers: columns.setdefault(p['u'], []).append(p)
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
            if gap < OPEN_BETWEEN_TIERS and not near(gap, GAP): out.append(('gaps', f"{mm(gap)} between {a['name']} at {mm(a['z'][1])} and the front above"))
        if stack[0]['z'][0] < OPEN_BETWEEN_TIERS + PLINTH and not near(stack[0]['z'][0], PLINTH + half):
            out.append(('plinth', f"{stack[0]['name']} starts {mm(stack[0]['z'][0] - half)} above the floor"))
        if not near(stack[-1]['z'][1], door_top(spec['run']) - half): out.append(('door top', f"{stack[-1]['name']} tops out at {mm(stack[-1]['z'][1] + half)}, not {mm(door_top(spec['run']))}"))
    for p in fronts:
        w, h = p['u'][1] - p['u'][0] + GAP, p['z'][1] - p['z'][0] + GAP
        where = f"at {mm(p['u'][0] - half)} along the run"
        if h - GAP > MAX_DOOR_HEIGHT + 1e-6: out.append(('door height', f"{p['name']} {where} is {mm(h - GAP)} tall"))
        if p['face'] == 'doors' and w > MAX_HINGED_WIDTH + 1e-6: out.append(('door width', f"{p['name']} {where} is a {mm(w)} hinged door"))
        for size in (w, h):
            if not near(mm(size) % NOMINAL_STEP, 0) and not near(mm(size) % NOMINAL_STEP, NOMINAL_STEP):
                out.append(('nominal size', f"{p['name']} {where} has a nominal size of {mm(size)}"))
    for p in fillers:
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


def house_rules(spec, parts, length):
    """The rule breaks the spec does not excuse, the exceptions it uses, and the exceptions it no longer needs."""
    breaks = rule_breaks(spec, parts, length)
    excused = {e['rule']: e['reason'] for e in spec.get('exceptions', [])}
    broken = {rule for rule, _ in breaks}
    return ([f"{spec['run']}: {rule}: {what}" for rule, what in breaks if rule not in excused],
            [f"{spec['run']}: {rule}: {what}. Reason: {excused[rule]}" for rule, what in breaks if rule in excused],
            [f"{spec['run']}: exception for '{rule}' is not needed" for rule in excused if rule not in broken])


KNOWN_DEFECTS = 'known_defects.json'


def load_specs():
    return [json.load(open(os.path.join(SPECS, f))) for f in sorted(os.listdir(SPECS)) if f.endswith('.json') and f != KNOWN_DEFECTS]


def known_defects():
    return json.load(open(os.path.join(SPECS, KNOWN_DEFECTS)))


def generate():
    """Rows per run for every run that has a spec, and what the house rules say about them."""
    rows, report = {}, {'breaks': [], 'exceptions': [], 'unused_exceptions': []}
    for spec in load_specs():
        parts, length = tiered_parts(spec) if 'units' in spec['modules'][0] else wardrobe_parts(spec)
        rows[spec['run']] = rows_from(spec, parts)
        for key, found in zip(report, house_rules(spec, parts, length)): report[key] += found
    return rows, report


def differences(generated, rows, tol=0.001):
    """Where the rows on file differ from the generated ones: every generated box needs its own box on file, same run, kind, name and material."""
    out = []
    for run, made in generated.items():
        unused = [r for r in rows if r['run'] == run]
        if len(unused) != len(made):
            out.append(f'{run}: {len(made)} rows from the spec, {len(unused)} on file'); continue
        for g in made:
            same = [r for r in unused if (r['kind'], r['o'], r['m'], r['room']) == (g['kind'], g['o'], g['m'], g['room'])]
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
