"""House-rule check for the frozen runs: the hand-made rows that no spec generates yet.

The rows carry no modules or face types, so this reads them as best it can: a front is a row of kind `front` in the
run's own sheet view, a door is a front taller than it is wide, and sizes within 1 mm of a rule count as keeping it.
The exposed-end, panel-edge and internal-corner rules cannot be read from rows and are not checked here.
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'sheets'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from levels import FINISHED_FLOOR  # noqa: E402
import joinery_rows as G  # noqa: E402

TOL = 0.001
# A break this close to its rule is left alone in the frozen rows: it resolves when the run is generated.
RESOLVES_ON_PORT = 0.003
SAME_PLANE = 0.003
# The runs not yet ported that have a door line with a strip above it. The island and the vanities have none.
WITH_DOOR_LINE = ('mudroom-bench', 'media-wall', 'walk-in-west', 'walk-in-east')
# as joinery_sheets.PROJ: the horizontal and the depth of a box for each facing
ACROSS = {'N': lambda b: (b[0], b[3]), 'S': lambda b: (-b[3], -b[0]), 'W': lambda b: (b[1], b[4]), 'E': lambda b: (-b[4], -b[1])}
AWAY = {'N': lambda b: (b[1], b[4]), 'S': lambda b: (-b[4], -b[1]), 'W': lambda b: (-b[3], -b[0]), 'E': lambda b: (b[0], b[3])}


def mm(v):
    return round(v * 1000, 1)


def box_text(r):
    return f"{r['o']} {r['b']}"


def frozen_breaks(run, rows, sheet):
    """(rule, what is wrong, the rows involved, how far off the rule in metres) for one frozen run, read in its own sheet's view."""
    floor = sheet.get('finished_floor', FINISHED_FLOOR[sheet['storey']])
    view = [dict(r=r, u=ACROSS[sheet['facing']](r['b']), d=AWAY[sheet['facing']](r['b']), z=(r['b'][2] - floor, r['b'][5] - floor)) for r in rows]
    fronts = [p for p in view if p['r']['kind'] == 'front' and p['d'][1] - p['d'][0] <= 0.03]
    out = []
    overlap = lambda a, b: min(a[1], b[1]) - max(a[0], b[0])
    for i, a in enumerate(fronts):
        for b in fronts[i + 1:]:
            if abs(a['d'][0] - b['d'][0]) > SAME_PLANE: continue
            for along, across in (('u', 'z'), ('z', 'u')):
                gap = max(a[along][0], b[along][0]) - min(a[along][1], b[along][1])
                if overlap(a[across], b[across]) > 0.05 and -TOL < gap < 0.02 and abs(gap - G.GAP) > TOL:
                    out.append(('gaps', f'{mm(gap)} between two fronts', [a['r'], b['r']], abs(gap - G.GAP)))
    for p in fronts:
        w, h = p['u'][1] - p['u'][0], p['z'][1] - p['z'][0]
        if h > G.MAX_DOOR_HEIGHT + TOL: out.append(('door height', f'a front {mm(h)} tall', [p['r']], h - G.MAX_DOOR_HEIGHT))
        widest = G.MAX_FULL_HEIGHT_WIDTH if h + G.GAP > G.FULL_HEIGHT + TOL else G.MAX_HINGED_WIDTH
        if h > w and w + G.GAP > widest + TOL and p['r']['m'] not in ('Mirror', 'Glass'):
            out.append(('door width', f'a door {mm(w + G.GAP)} wide', [p['r']], w + G.GAP - widest))
        for size in (w + G.GAP, h + G.GAP):
            off = mm(size) % G.NOMINAL_STEP
            if min(off, G.NOMINAL_STEP - off) > mm(TOL) and p['r']['m'] not in ('Mirror', 'Glass'):
                out.append(('nominal size', f'a front with a nominal size of {mm(size)}', [p['r']], min(off, G.NOMINAL_STEP - off) / 1000))
    on_floor = min(p['z'][0] for p in view) < 0.02
    if fronts and on_floor:
        low = min(fronts, key=lambda p: p['z'][0])
        if abs(low['z'][0] - G.GAP / 2 - G.PLINTH) > TOL:
            out.append(('plinth', f"the lowest front starts {mm(low['z'][0] - G.GAP / 2)} above the floor", [low['r']], abs(low['z'][0] - G.GAP / 2 - G.PLINTH)))
    if fronts and run in WITH_DOOR_LINE:
        door_top = G.DOOR_TOP_MAX          # the rule at the reference ceiling the drawings are made for
        high = max(fronts, key=lambda p: p['z'][1])
        if abs(high['z'][1] + G.GAP / 2 - door_top) > TOL:
            out.append(('door top', f"the highest front tops out at {mm(high['z'][1] + G.GAP / 2)}, not {mm(door_top)}", [high['r']], abs(high['z'][1] + G.GAP / 2 - door_top)))
    if fronts and run in WITH_DOOR_LINE and not any(p['r']['kind'] == 'strip' for p in view):
        out.append(('strip', 'no strip above the door tops', [], None))
    face = min((p['d'][0] for p in fronts), default=None)
    for p in view:
        if p['r']['kind'] == 'filler':
            width = min(p['u'][1] - p['u'][0], p['d'][1] - p['d'][0]) if p['d'][1] - p['d'][0] > 0.03 else p['u'][1] - p['u'][0]
            # A frozen row does not say whether it is a wall filler or a corner strip: it is measured against both.
            off = min(abs(width + G.GAP / 2 - G.FILLER), abs(width + G.GAP / 2 - G.CORNER_STRIP))
            if abs(width + G.GAP / 2 - G.FILLER) > TOL: out.append(('filler', f'a filler {mm(width)} wide', [p['r']], off))
        if p['r']['kind'] == 'strip':
            if face is not None and abs(p['d'][0] - face - G.STRIP_SETBACK) > TOL:
                out.append(('strip', f"the strip above is set back {mm(p['d'][0] - face)}", [p['r']], abs(p['d'][0] - face - G.STRIP_SETBACK)))
            if p['r']['m'] != G.RENDER_MATERIAL[G.STRIP_FINISH]:
                out.append(('strip', f"the strip above is {p['r']['m']}", [p['r']], None))
    return out


def resolves_on_port(off):
    return off is not None and off <= RESOLVES_ON_PORT + 1e-6


def all_frozen_breaks():
    """{run: [(rule, what, rows, off)]} for every run that has rows but no spec."""
    rows = json.load(open(G.ROWS_FILE))['rows']
    sheets = {run: sh for sh in json.load(open(os.path.join(ROOT, 'sheets', 'joinery_sheets.json')))['sheets'] for run in sh['runs']}
    ported = {spec['run'] for spec in G.load_specs()}
    by_run = {}
    for r in rows: by_run.setdefault(r['run'], []).append(r)
    return {run: frozen_breaks(run, rs, sheets[run]) for run, rs in by_run.items() if run not in ported}


def against_known_defects():
    """The known-defects list as lines to print, the breaks and unassigned rows that are not on it, and the entries nothing needs any more."""
    defects = G.known_defects()
    ported = {spec['run'] for spec in G.load_specs()}
    # A defect a person found ("source": "review") has no check behind it: it stays until its run is ported, then has to be cleared by hand.
    listed = {(d['run'], d['rule'], d.get('row')) for d in defects if 'source' not in d}
    ported_reviews = [f"{d['run']}: {d['rule']} (the run is ported: confirm it is fixed)" for d in defects if 'source' in d and d['run'] in ported]
    found = {(run, rule, None) for run, breaks in all_frozen_breaks().items() for rule, *_ in breaks}
    found |= {('unassigned', 'no run', r['o']) for r in json.load(open(G.ROWS_FILE))['unassigned']}
    name = lambda key: f'{key[0]}: {key[1]}' + (f' ({key[2]})' if key[2] else '')
    return {'known_defects': [name((d['run'], d['rule'], d.get('row'))) + f": {d['reason']}" for d in defects],
            'unlisted_defects': sorted(name(k) for k in found - listed),
            'stale_defects': sorted(name(k) for k in listed - found) + ported_reviews}


if __name__ == '__main__':
    for run, breaks in all_frozen_breaks().items():
        print(f'\n{run}: {len(breaks)} breaks' if breaks else f'\n{run}: none found')
        for rule, what, rows, off in breaks:
            print(f'  {rule}' + (' (resolves on port)' if resolves_on_port(off) else '') + f': {what}: ' + '; '.join(box_text(r) for r in rows))
