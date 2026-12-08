"""Joinery rows from the run specs in specs/: the boxes sheets/joinery_sheets.py draws.

usage: python generators/joinery_rows.py           rewrite the rows of every run that has a spec, in sheets/joinery_patched.json
       python generators/joinery_rows.py --check   only report where the rows in that file differ from the specs
       python generators/joinery_rows.py --differences   the same report as a JSON list, for the tests

A spec is in millimetres, heights above the finished floor of its storey. `front_line` is the face of the doors,
from the left end to the right end as you face the run; the run is `depth` deep from that line to the wall.
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'sheets'))
from levels import FINISHED_FLOOR, SLAB_TOP  # noqa: E402

SPECS = os.path.join(ROOT, 'specs')
ROWS_FILE = os.path.join(ROOT, 'sheets', 'joinery_patched.json')

GAP = 0.003                 # between fronts; each front gives up half
PLINTH = 0.100
DOOR_TOP = 2.800
FRONT = 0.019               # front, filler and strip thickness line
STRIP = 0.002               # the strip above the doors is drawn as a skin
PLINTH_SETBACK, PLINTH_FACE = 0.050, 0.020
PANEL_BELOW_CEILING = 0.003
PULL_WIDTH, PULL_PROUD, PULL_LENGTH = 0.025, 0.028, 0.320

RENDER_MATERIAL = {
    'matt white lacquer': 'Matt White Joinery',
    'white carcass board': 'White Matt Carcass',
    'wall colour': 'Render White',
    'solid oak': 'Oak Furniture HQ',
    'shadow': 'Gap Shadow',
}


def wardrobe_rows(spec):
    """A straight run of full-height doors with top boxes: end panel at the left, filler at the right wall."""
    assert spec['ends'] == {'left': 'panel', 'right': 'filler'}, 'only a panel at the left and a filler at the right are built so far'
    mm = 0.001
    (x0, y0), (x1, y1) = spec['front_line']['from'], spec['front_line']['to']
    length = (abs(x1 - x0) + abs(y1 - y0)) * mm
    ax, ay = (x1 - x0) * mm / length, (y1 - y0) * mm / length          # along the run, left to right
    dx, dy = -ay, ax                                                    # from the door face to the wall
    floor, slab = FINISHED_FLOOR[spec['storey']], SLAB_TOP[spec['storey']]
    depth, ceiling, panel = spec['depth'] * mm, floor + spec['ceiling'] * mm, spec['end_panel'] * mm
    names, finish = spec['object_names'], spec['finish']
    half = GAP / 2

    def row(kind, name, finish_name, u, d, z):
        xs = sorted((x0 * mm + ax * u[0] + dx * d[0], x0 * mm + ax * u[1] + dx * d[1]))
        ys = sorted((y0 * mm + ay * u[0] + dy * d[0], y0 * mm + ay * u[1] + dy * d[1]))
        box = [xs[0], ys[0], z[0], xs[1], ys[1], z[1]]
        return {'run': spec['run'], 'room': spec['room'], 'kind': kind, 'o': name, 'm': RENDER_MATERIAL[finish_name], 'b': [round(v, 4) for v in box]}

    modules, left = [], 0.0
    for m in spec['modules']:
        assert m['face'] == 'doors', 'only door modules are built so far'
        modules.append(dict(m, u0=left, u1=left + m['width'] * mm)); left += m['width'] * mm
    numbered = modules if names['number_from'] == 'left' else modules[::-1]
    fronts_bottom, fronts_top = floor + PLINTH + half, floor + DOOR_TOP - half
    rows = []
    for n, m in enumerate(numbered, 1):
        u = (m['u0'] + half, m['u1'] - half)
        split = floor + DOOR_TOP - m['top_door'] * mm
        rows.append(row('front', names['door'].format(n=n), finish['fronts'], u, (0, FRONT), (fronts_bottom, split - half)))
        rows.append(row('front', names['top_door'].format(n=n), finish['fronts'], u, (0, FRONT), (split + half, fronts_top)))
    pull = spec['pulls']
    pull_z = (floor + pull['centre'] * mm - PULL_LENGTH / 2, floor + pull['centre'] * mm + PULL_LENGTH / 2)
    for n, m in enumerate(numbered, 1):
        if m['hinge'] == 'left':
            edge = m['u1'] - half - pull['inset'] * mm; u = (edge - PULL_WIDTH, edge)
        else:
            edge = m['u0'] + half + pull['inset'] * mm; u = (edge, edge + PULL_WIDTH)
        rows.append(row('fitting', names['pull'].format(n=n), finish['pulls'], u, (-PULL_PROUD, 0), pull_z))
    rows.append(row('carcass', names['carcass'], finish['carcass'], (panel, length), (FRONT, depth), (floor + PLINTH, ceiling)))
    rows.append(row('panel', names['end_panel'], finish['end_panel'], (0, panel), (FRONT, depth), (slab, ceiling - PANEL_BELOW_CEILING)))
    rows.append(row('shadow', names['plinth'], 'shadow', (panel, length), (PLINTH_SETBACK, PLINTH_SETBACK + PLINTH_FACE), (slab, floor + PLINTH)))
    rows.append(row('filler', names['filler'], finish['filler'], (left + half, length), (0, FRONT), (fronts_bottom, fronts_top)))
    setback = spec['strip_setback'] * mm
    rows.append(row('strip', names['strip'], finish['strip'], (0, length), (setback, setback + STRIP), (floor + DOOR_TOP, ceiling)))
    return rows


def load_specs():
    return [json.load(open(os.path.join(SPECS, f))) for f in sorted(os.listdir(SPECS)) if f.endswith('.json')]


def generated_rows():
    """Rows per run, for every run that has a spec."""
    return {spec['run']: wardrobe_rows(spec) for spec in load_specs()}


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
    made = generated_rows()
    if '--differences' in sys.argv[1:]:
        print(json.dumps(differences(made, doc['rows']))); sys.exit(0)
    if '--check' in sys.argv[1:]:
        diffs = differences(made, doc['rows'])
        print('\n'.join(diffs) if diffs else f'rows on file match the specs ({", ".join(made)})')
        sys.exit(1 if diffs else 0)
    write_rows(doc, made)
    print('rewrote ' + ', '.join(made))
