"""Regression tests for the drawing scripts in sheets/.

Rebuilds every sheet from the frozen inputs in tests/fixtures and compares the result with tests/golden:
  - joinery rows per run (the boxes the joinery sheets draw): matched on kind, every coordinate within 1 mm
  - every joinery row belongs to a run that a joinery sheet draws
  - the rows on file for every run that has a spec in specs/ are the ones the generator makes from it
  - every generated run keeps the house rules, or names its exception with a reason (each exception is printed)
  - every joinery row comes from a spec
  - joinery sheet summaries (overall width, depth and height within 1 mm, or "to suit" exactly; row and front counts exactly)
  - every piece of text on every page: the string, size and rotation exactly, the position within 1 mm on the sheet
  - every sheet as an image, as a loose layout check: the joinery sheets, A-101, A-102, the ceiling plans and the elevations
  - only the Blender builder reads generators/model_assumptions.py, and nothing under sheets/ reads specs/render_ceilings.json:
    nothing a drawing comes from may rest on an assumed ceiling
  - the door-top rule on every generated run at several ceilings: the house rules hold, parts marked to suit meet the ceiling,
    nothing below the top row moves, and the fronts marked to suit are the ones on the door line
  - the builder's scribing (generators/to_suit.py) against made-up ceilings: a beam, a slab above, a downstand below the door
    line, nothing above; its ceiling argument; and its zone objects and defaults against the model export in the fixtures

Usage:
  python tests/run_tests.py            run and compare; writes diff images to tests/_out/diff/
  python tests/run_tests.py --update   regenerate the golden files from the current scripts (do this only on purpose)
  python tests/run_tests.py joinery    run one part only: joinery | plans | ceiling | elevations

Needs: matplotlib, shapely, ezdxf, Pillow, numpy, pymupdf (to rasterise PDFs).
"""
import ast, json, os, shutil, subprocess, sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SHEETS = os.path.join(ROOT, 'sheets')
FIX = os.path.join(HERE, 'fixtures', 'renders')
GOLD = os.path.join(HERE, 'golden')
OUT = os.path.join(HERE, '_out')
TEXT_HOOK = os.path.join(HERE, 'hooks', 'with_text_dump.py')
DPI = 60                 # raster resolution for PDF pages
TOL_ROW = 0.001          # metres, per box coordinate
FLOAT_NOISE = 1e-9
PIX_LEVEL = 24           # a pixel counts as changed when any channel moves more than this (0-255)
PIX_SHARE = 0.002        # an image fails when more than this share of its pixels changed
TOL_TEXT = 1.0           # mm on the sheet, per text position
MAX_TEXT_ERRORS = 8      # per page

env = dict(os.environ, HOUSE_RENDERS=FIX, MPLBACKEND='Agg', PYTHONHASHSEED='0')


def run(args):
    p = subprocess.run([sys.executable, *args], cwd=SHEETS, env=env, capture_output=True, text=True)
    if p.returncode:
        raise SystemExit(f'FAILED: {" ".join(args)}\n{p.stdout[-2000:]}\n{p.stderr[-4000:]}')
    return p.stdout


def run_sheets(part, args, dst):
    """Runs a sheet script through the text hook; returns its stdout and the text of every page it saved."""
    dump = os.path.join(dst, f'{part}.text.json')
    return run([TEXT_HOOK, dump, *args]), json.load(open(dump))


# A part owns the golden images that start with its prefix.
IMAGE_PREFIX = {'joinery': 'J-', 'plans': 'A-', 'ceiling': 'RCP-', 'elevations': 'ELEV-'}


def pdf_pages(pdf, prefix, dst):
    import pymupdf
    doc = pymupdf.open(pdf)
    names = []
    for i, page in enumerate(doc):
        n = f'{prefix}p{i + 1}.png'
        page.get_pixmap(dpi=DPI).save(os.path.join(dst, n)); names.append(n)
    return names


def shrink(src, dst, width=1200):
    im = Image.open(src).convert('RGB')
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    im.save(dst)


def build_joinery(dst):
    o = os.path.join(dst, 'joinery'); os.makedirs(o, exist_ok=True)
    log, text = run_sheets('joinery', ['joinery_sheets.py', o], dst)
    summary = {}
    for ln in log.splitlines():
        ln = ln.strip()
        if ln.startswith('{') and "'id'" in ln:
            d = ast.literal_eval(ln); summary[d['id']] = d
    imgs = {}
    for f in sorted(os.listdir(o)):
        if f.endswith('.png'):
            n = IMAGE_PREFIX['joinery'] + f
            shrink(os.path.join(o, f), os.path.join(dst, n)); imgs[n] = os.path.join(dst, n)
    joinery = json.load(open(os.path.join(SHEETS, 'joinery_patched.json')))
    rows = {}
    for r in joinery['rows']: rows.setdefault(r['run'], []).append(r)
    generator = json.loads(run([os.path.join(ROOT, 'generators', 'joinery_rows.py'), '--report']))
    for e in generator['exceptions']: print(f'joinery house-rule exception: {e}')
    for e in generator['pending']: print(f'joinery pending: {e}')
    for e in generator['warnings']: print(f'joinery warning: {e}')
    return imgs, {'summary': summary, 'rows': rows, 'text': text, 'undrawn': undrawn_runs(joinery['rows']), 'generator': generator}


MODEL_ASSUMPTIONS = 'model_assumptions'
RENDER_CEILINGS = 'render_ceilings'
MODEL_ASSUMPTION_READERS = {os.path.join('blender', 'joinery_builder.py'), os.path.join('generators', 'model_assumptions.py'),
                            os.path.join('tests', 'run_tests.py')}


SOFFIT = 'SOFFIT'
SOFFIT_READERS = {os.path.join('sheets', 'levels.py'), os.path.join('generators', 'model_assumptions.py'),
                  os.path.join('blender', 'joinery_builder.py'), os.path.join('tests', 'run_tests.py')}


def soffit_readers():
    """Files other than the builder's that name the recorded soffits: Mike, never printed on the builder's drawings."""
    found = []
    for folder, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in ('.git', '_out', 'golden', 'fixtures', '__pycache__')]
        for f in files:
            path = os.path.relpath(os.path.join(folder, f), ROOT)
            if f.endswith('.py') and path not in SOFFIT_READERS and SOFFIT in open(os.path.join(ROOT, path), errors='replace').read(): found.append(path)
    return found


def model_assumption_readers():
    """Files other than the builder that name the model assumptions module, and files under sheets/ that name the render ceilings."""
    found = []
    for folder, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in ('.git', '_out', 'golden', 'fixtures', '__pycache__')]
        for f in files:
            path = os.path.relpath(os.path.join(folder, f), ROOT)
            if not f.endswith(('.py', '.json')): continue
            text = open(os.path.join(ROOT, path), errors='replace').read()
            if path not in MODEL_ASSUMPTION_READERS and MODEL_ASSUMPTIONS in text or path.startswith('sheets' + os.sep) and RENDER_CEILINGS in text:
                found.append(path)
    return found


def to_suit_failures():
    """The builder's scribing against made-up ceilings, and its ceiling argument; Blender is not needed for these parts."""
    sys.path.insert(0, os.path.join(ROOT, 'generators'))
    import to_suit, model_assumptions as M, joinery_rows as G
    strip = {'run': 'r', 'o': 'strip', 'kind': 'strip', 'top': 'to suit', 'b': [0.0, 0.0, 2.8, 1.0, 0.002, 2.9]}
    beam = lambda x, y, z: 2.85 if 0.15 <= x <= 0.40 else 2.9        # a 250 beam hanging 50 below the ceiling
    cases = [
        ('flat ceiling', lambda x, y, z: 2.9, [(0.0, 1.0, 2.9)], []),
        ('beam', beam, [(0.0, 0.15, 2.9), (0.15, 0.40, 2.85), (0.40, 1.0, 2.9)], []),
        ('slab above the joinery top', lambda x, y, z: 3.0, [(0.0, 1.0, 2.9)], ['by others']),
        ('downstand below the door line', lambda x, y, z: (2.75 if z < 2.75 else None) if 0.5 <= x <= 0.7 else 2.9,
         [(0.0, 0.5, 2.9), (0.5, 0.7, 2.8), (0.7, 1.0, 2.9)], ['clash']),
        ('nothing above', lambda x, y, z: None, [(0.0, 1.0, 2.9)], ['miss']),
    ]
    fails = []
    for name, cast_up, want, want_found in cases:
        pieces, found = to_suit.resolve([strip], cast_up)
        got = [(p['b'][0], p['b'][3], p['b'][5]) for p in pieces]
        if len(got) != len(want) or any(abs(g - w) > 0.001 + 1e-9 for gp, wp in zip(got, want) for g, w in zip(gp, wp)):
            fails.append(f'{name}: pieces {[tuple(round(v, 4) for v in g) for g in got]}, expected {want}')
        if [f[1] for f in found] != want_found: fails.append(f'{name}: found {[f[1] for f in found]}, expected {want_found}')
    if any(h != M.ZONE_CEILING[z] for z, (h, _) in M.ceilings().items()): fails.append('ceilings() with no argument is not the model as it is')
    given = M.ceilings(3.0, {'kitchen': 2.7})
    if given['kitchen'] != (2.7, 'override') or any(h != 3.0 for z, (h, _) in given.items() if z != 'kitchen'):
        fails.append(f'ceilings(3.0, kitchen 2.7) gave {given}')
    given = M.ceilings(zones={'hall': 2.8})
    if given['hall'] != (2.8, 'override') or any(h != M.ZONE_CEILING[z] for z, (h, _) in given.items() if z != 'hall'):
        fails.append(f'ceilings(hall 2.8) moved other zones: {given}')
    saved = {'default': None, 'zones': {'kitchen': 2.7, 'hall': None}}
    given = M.ceilings(saved=saved)
    if given['kitchen'] != (2.7, M.RENDER_CEILINGS_FILE) or any(h != M.ZONE_CEILING[z] for z, (h, _) in given.items() if z != 'kitchen'):
        fails.append(f'ceilings() with kitchen 2.7 saved gave {given}')
    given = M.ceilings(zones={'hall': 2.8}, saved={'default': 3.0, 'zones': {'kitchen': 2.7}})
    if given['hall'] != (2.8, 'override') or given['kitchen'][0] != 2.7 or given['office'] != (3.0, M.RENDER_CEILINGS_FILE):
        fails.append(f'ceilings(hall 2.8) over a saved default 3.0 and kitchen 2.7 gave {given}')
    if M.ceilings(2.9, saved=saved)['kitchen'] != (2.9, 'default'): fails.append('a default argument did not override the saved kitchen ceiling')
    for bad in ({'zones': {'kitchn': 2.7}}, {'saved': {'default': None, 'zones': {'kitchn': 2.7}}}):
        try:
            M.ceilings(**bad); fails.append(f'ceilings() took an unknown zone: {bad}')
        except KeyError:
            pass
    run_box = [0.0, 0.0, 0, 3.0, 0.6, 0]
    beam_south = lambda x, y, z: 2.688 if x <= 0.152 else 2.9
    edge = lambda x, y, z: 2.6 if x >= 2.99 else 2.9                  # a beam edge over the last 10 of the run
    back_beam = lambda x, y, z: 2.7 if y >= 0.5 else 2.9              # a beam over the back of the run only
    for name, cast_up, want in (('beam over the south end', beam_south, 2.688), ('edge under 20 at the end', edge, 2.9),
                                ('beam over the back only', back_beam, 2.7), ('nothing above', lambda x, y, z: None, None)):
        got = to_suit.lowest_over(run_box, cast_up, 1.5)
        if (got is None) != (want is None) or got is not None and abs(got - want) > 1e-9: fails.append(f'lowest over the run, {name}: {got}, expected {want}')
    pieces, found = to_suit.resolve([strip], lambda x, y, z: 2.6 if x >= 0.99 else 2.9)
    if [(round(p['b'][0], 4), round(p['b'][3], 4), p['b'][5]) for p in pieces] != [(0.0, 1.0, 2.9)] or found:
        fails.append(f'a 10 edge at the end of a strip was not ignored: {pieces}, {found}')
    hole = lambda x, y, z: 3.3 if 0.2 <= x <= 0.6 else 3.0              # a hole in the slab: the ray finds the floor above
    pieces, found = to_suit.resolve([strip], hole, cap=3.0)
    if max(p['b'][5] for p in pieces) > 2.9 + 1e-9 or 'capped' not in [f[1] for f in found] or max(b[5] for b in to_suit.bulkheads(found)) > 3.0 + 1e-9:
        fails.append(f'a strip under a hole in the slab was not stopped at the slab underside: {[p["b"] for p in pieces]}, {found}')
    walls = to_suit.bulkheads(to_suit.resolve([strip], lambda x, y, z: 3.0 if x >= 0.4 else 2.9)[1])
    if [[round(v, 4) for v in b] for b in walls] != [[0.4, 0.0, 2.9, 1.0, 0.002, 3.0]]:
        fails.append(f'the bulkhead by others over a strip half under the slab: {walls}')
    levels = {'beam': 2.7, 'slab': 3.0}
    under = lambda x, y, z: (2.7, 'beam', 'b') if x < 1.0 else (3.0, 'slab', 's') if x < 2.0 else (2.95, None, 'c')     # beam, slab, a dropped ceiling
    if to_suit.level_breaks(to_suit.structure_over(run_box, under, 1.5), levels, 0.0):
        fails.append(f'structure at the recorded levels was found to disagree: {to_suit.structure_over(run_box, under, 1.5)}')
    low_beam = lambda x, y, z: (2.66, 'beam', 'Beam 4') if x < 1.0 else (3.0, 'slab', 'Slab')
    if len(to_suit.level_breaks(to_suit.structure_over(run_box, low_beam, 1.5), levels, 0.0)) != 1:
        fails.append('a beam 40 under its recorded level was not found')
    flush = lambda x, y, z: (2.6, 'beam', 'Beam 5') if x >= 2.99 else (2.7, 'beam', 'Beam 4')       # a low beam's edge over the last 10
    hole = lambda x, y, z: (3.3, 'slab', 'Slab FF') if 1.0 <= x <= 1.5 else (3.0, 'slab', 'Slab')
    for name, cast in (('a beam edge flush with the end', flush), ('a hole in the slab', hole)):
        if to_suit.level_breaks(to_suit.structure_over(run_box, cast, 1.5), levels, 0.0): fails.append(f'{name} was found to disagree')
    for name, reach, slab, want_top, want_walls in (
            ('gap of 200 over the door line: the strip takes it', (3.0, 2.9), 3.0, 3.0, []),
            ('kitchen under the beams, slab 400 over the door line', (2.8, 2.7), 3.0, 2.7, [[0.0, 0.0, 2.7, 1.0, 0.002, 3.0]])):
        low = dict(strip, b=[0.0, 0.0, reach[0] - 0.2, 1.0, 0.002, reach[1]])
        pieces, found = to_suit.resolve([low], lambda x, y, z: slab, reach=reach)
        walls = [[round(v, 4) for v in b] for b in to_suit.bulkheads(found)]
        if [p['b'][5] for p in pieces] != [want_top] or walls != want_walls: fails.append(f'{name}: tops {[p["b"][5] for p in pieces]}, by others {walls}')
    pieces, found = to_suit.resolve([strip], lambda x, y, z: 2.903)
    if [p['b'][5] for p in pieces] != [2.903] or found: fails.append(f'a surface 3 above the strip was not scribed to: {pieces}, {found}')
    import replaced_meshes as RM
    joinery = set(G.RENDER_MATERIAL.values())
    for mesh, material, want in (('V4 Walk-in Joinery', 'LED Diffuser Opal', 'keep'), ('V4 Walk-in Joinery', 'LED Strip Warm', 'keep'),
                                 ('V4 Walk-in Joinery', 'Black Steel', 'keep'), ('V4 Kitchen Carcass', 'Black Glass', 'keep'),
                                 ('V4 Kitchen Fronts', 'Black Glass', 'split'), ('V4 Island', 'Calacatta Marble', 'split'),
                                 ('ES L Cabinet Bottom', 'Glass', 'split'), ('V4 Mudroom Bench Unit', 'Appliance Steel', 'delete'),
                                 ('V4 Kitchen Wall Units', 'Appliance Steel', 'split')):
        if RM.action(mesh, material, joinery)[0] != want: fails.append(f'{mesh}, {material}: {RM.action(mesh, material, joinery)}, expected {want}')
    replaced = {n for s in G.load_specs() for n in s.get('replaces', [])}
    fails += [f'replaced_meshes names {mesh}, which no spec replaces' for mesh, _ in RM.OVERRIDES if mesh not in replaced]
    saved = M.render_ceilings()
    if saved.get('default') is not None or any(M.ZONES[z]['ceiling'] or abs(h - M.ZONE_CEILING[z]) > 1e-9 for z, h in saved['zones'].items() if h is not None):
        fails.append(f'{M.RENDER_CEILINGS_FILE} moves a ceiling: {saved}')
    if saved['zones'].get('kitchen') != G.ceiling_plan('kitchen')[0]: fails.append(f"{M.RENDER_CEILINGS_FILE}: the kitchen is not at its slab, {G.ceiling_plan('kitchen')[0]}")
    plan = [('beam', (1.0, 0.0, 2.0, 0.6), 2.7)]
    found = {('beam', 2.7, 'Beam 4'): (1.5, 0.3), ('beam', 2.7, 'Beam 9'): (2.5, 0.3), ('slab', 3.0, 'Slab'): (0.5, 0.3), ('beam', 2.66, 'Beam 4 low'): (1.2, 0.3)}
    got = to_suit.undeclared(found, plan, 0.0)
    if len(got) != 2 or not any('Beam 9' in g for g in got) or not any('Beam 4 low' in g for g in got):
        fails.append(f'beams outside the ceiling plan, or off its level, not all found: {got}')
    plan = [('a', (1.0, 0.0, 2.0, 0.6), 2.7), ('b', (2.2, 0.0, 2.6, 0.6), 2.7), ('c', (5.0, 0.0, 6.0, 0.6), 2.7)]
    if to_suit.unfound({('beam', 2.7, 'A'): (1.5, 0.3), ('slab', 3.0, 'S'): (2.4, 0.3)}, plan, run_box, 0.0) != ['b']:
        fails.append(f"an item of the ceiling plan the model lacks was not found: {to_suit.unfound({('beam', 2.7, 'A'): (1.5, 0.3)}, plan, run_box, 0.0)}")
    if to_suit.unfound({('beam', 2.5, 'A'): (1.5, 0.3)}, plan, run_box, 0.0) != ['a', 'b']:
        fails.append('an item of the ceiling plan modelled at another level was not found')
    banded = lambda x, y, z: (2.7, 'beam', 'Bulkhead over the wall units') if 0.36 <= y <= 0.44 and x < 1.0 else (3.0, 'slab', 'Slab')
    if not any(n == 'Bulkhead over the wall units' for _, _, n in to_suit.structure_over(run_box, banded, 1.5, [0.37, 0.43])):
        fails.append('a bulkhead over the wall units\' door plane only, between the back, middle and front of the run, was not found')
    if to_suit.front_planes([{'kind': 'front', 'b': [0.0, 0.33, 0.0, 1.0, 0.35, 1.0]}, {'kind': 'carcass', 'b': [0.0, 0.0, 0.0, 3.0, 0.6, 1.0]}]) != [0.33, 0.35]:
        fails.append(f"a run's front planes: {to_suit.front_planes([{'kind': 'front', 'b': [0.0, 0.33, 0.0, 1.0, 0.35, 1.0]}])}")
    planned = to_suit.with_plan(lambda x, y, z: 3.0, plan, 0.0)
    if (planned(1.5, 0.3, 1.5), planned(2.1, 0.3, 1.5), to_suit.with_plan(lambda x, y, z: None, plan, 0.0)(2.4, 0.3, 1.5)) != (2.7, 3.0, 2.7):
        fails.append('a part under an item of its ceiling plan is not stopped under it')
    fails += [f'run {run} has no zone in model_assumptions.RUN_ZONE' for run in sorted({s['run'] for s in G.load_specs()} - set(M.RUN_ZONE))]
    rcp = json.load(open(os.path.join(FIX, 'archive', '_previews', 'rcp.json')))
    known = {c['n'] for c in rcp['ceil']} | {l['n'] for l in rcp['lights']}
    fails += [f'zone {z}: no object {n} in the model' for z, zone in M.ZONES.items() for n in zone['ceiling'] + zone['hung'] if n not in known]
    # with no argument the builder must find every dropped ceiling where it already is, or it would move them all
    underside = {c['n']: c['b'][2] for c in rcp['ceil']}
    for z, zone in M.ZONES.items():
        lows = [underside[n] for n in zone['ceiling'] if n in underside]
        if lows and abs(min(lows) - G.FINISHED_FLOOR[zone['storey']] - M.ZONE_CEILING[z]) > 0.0005:
            fails.append(f"zone {z}: modelled at {round(min(lows) - G.FINISHED_FLOOR[zone['storey']], 4)}, ZONE_CEILING says {M.ZONE_CEILING[z]}")
    return fails


CEILINGS_TRIED = (2.600, 2.749, 2.750, 2.900, 3.200)     # either side of the 250 least top box, the reference, and a high one


def ceiling_over_row(G, spec, ceiling, row):
    """The ceiling over a row: the lowest of the ceiling and the items of the run's ceiling plan over its plan box."""
    if 'ceiling_plan' not in spec: return ceiling
    b = row['b']
    over = [h for _, (x0, y0, x1, y1), h in G.ceiling_plan(spec['ceiling_plan'])[1]
            if min(b[3], x1) - max(b[0], x0) > 1e-6 and min(b[4], y1) - max(b[1], y0) > 1e-6 and h < ceiling]
    return min([ceiling] + over)


def ceiling_rule_failures():
    """Every generated run at several ceilings: the house rules hold, every part marked to suit meets the joinery top (the
    ceiling, or the strip's height over the capped door top under a higher one), and nothing below the top row moves. A strip
    over its height where a top box is left out is a finding at a real ceiling, so the sweep leaves it to the build. At the reference ceiling, the fronts the generator marks as following the door line are the
    ones whose tops are on it: the rule the sheets use."""
    sys.path.insert(0, os.path.join(ROOT, 'generators'))
    import joinery_rows as G
    specs = {s['run']: s for s in G.load_specs()}
    fixed = lambda rows: sorted((r['kind'], r['o'], tuple(round(v, 6) for v in r['b'])) for r in rows if 'height' not in r and 'top' not in r)
    reference, _ = G.generate()
    fails = []
    for c in CEILINGS_TRIED:
        rows, report = G.generate({run: c for run in specs})
        fails += [f'ceiling {round(c * 1000)}: {b}' for b in report['breaks'] if ': strip: ' not in b or ' high, over its ' not in b]
        for run, rr in rows.items():
            top = lambda r: G.finished_floor(specs[run]) + G.joinery_top(specs[run], ceiling_over_row(G, specs[run], c, r))
            if fixed(rr) != fixed(reference[run]): fails.append(f'ceiling {round(c * 1000)}: {run}: a part below the top row moved')
            fails += [f"ceiling {round(c * 1000)}: {run}: {r['o']} stops at {r['b'][5]}, not at the joinery top" for r in rr
                      if r.get('top') == 'to suit' and abs(r['b'][5] - top(r)) > 1e-6]
    low = G.generate({'kitchen-west': 2.32})[1]['breaks']      # the fridge's top box is left out: the strip comes down to the west top line
    if not any(b.startswith('kitchen-west: strip:') and ' high, over its ' in b for b in low): fails.append('a strip over a left-out top box broke no rule')
    for run, rr in reference.items():
        if specs[run]['type'] not in G.TYPES_WITH_DOOR_TOP or specs[run].get('freestanding'): continue
        fronts = [r for r in rr if r['kind'] == 'front']
        if not fronts: continue      # the mudroom bench: a fixed fascia over the shelf, no doors
        line = G.finished_floor(specs[run]) + G.door_top(specs[run], G.reference_ceiling(specs[run])) - G.GAP / 2
        on_line = {r['o'] + str(r['b']) for r in fronts if r['b'][5] > line - 0.003 or 'stops_under' in r}
        if on_line != {r['o'] + str(r['b']) for r in fronts if r.get('height') == 'to suit'}:
            fails.append(f'{run}: the fronts marked to suit are not the ones on the door line')
    return fails


def carcass_finish_failures():
    """The carcass-finish rule finds the white board the generator would otherwise leave showing: the side at a free end (the
    east run's, and the media wall's, opened), and the underside of the west's full-depth cupboard over the counter. Without the
    generator's fix, each must break the rule."""
    sys.path.insert(0, os.path.join(ROOT, 'generators'))
    import joinery_rows as G
    fails = []

    def opened(spec):
        spec['ends']['right'] = 'free'
    for run, change, face in (('kitchen-east', None, 'right'), ('media-wall', opened, 'right'), ('kitchen-west', None, 'underside')):
        spec = json.loads(json.dumps(next(s for s in G.load_specs() if s['run'] == run)))
        if change: change(spec)
        parts, length = G.PARTS[spec['type']](spec, G.reference_ceiling(spec))
        if not any(f'shows its {face}' in what for _, what in G.carcass_finish_breaks(spec, parts, length)):
            fails.append(f'{run}: no white carcass {face} found showing before the fix')
        G.finish_visible_carcasses(spec, parts, length)
        fails += [f'{run}: {what}' for _, what in G.carcass_finish_breaks(spec, parts, length)]
    return fails


def covered_end_failures():
    """An end covered by others' work (the island's stone waterfall ends) closes the carcass side: it stays carcass board. Open the
    same ends and the carcass shows; leave out what covers them and the rule breaks."""
    sys.path.insert(0, os.path.join(ROOT, 'generators'))
    import joinery_rows as G
    spec = next(s for s in G.load_specs() if s['run'] == 'kitchen-island')
    fails = []

    def carcasses(spec):
        parts, length = G.PARTS[spec['type']](spec, G.reference_ceiling(spec))
        G.finish_visible_carcasses(spec, parts, length)
        return [p for p in parts if p['kind'] == 'carcass'], parts, length
    shut, _, _ = carcasses(spec)
    fails += [f"{c['name']} is {c['finish']} with both ends covered" for c in shut if c['finish'] != spec['finish']['carcass']]
    opened = dict(spec, ends={'left': 'free', 'right': 'free'})
    if all(c['finish'] == spec['finish']['carcass'] for c in carcasses(opened)[0]): fails.append('free ends: no carcass took the front finish')
    unnamed = {k: v for k, v in spec.items() if k != 'covered_by'}
    _, parts, length = carcasses(unnamed)
    if not any(rule == 'covered end' for rule, _ in G.rule_breaks(unnamed, parts, length, G.reference_ceiling(unnamed))):
        fails.append('covered ends without covered_by broke no rule')
    return fails


def free_end_failures():
    """A free end of a fitted run (kitchen-east's south end, the bench's open end) has its plinth and strip turn the corner and run
    back to the wall; with close_free_ends false nothing crosses the end."""
    sys.path.insert(0, os.path.join(ROOT, 'generators'))
    import joinery_rows as G
    fails = []

    def across_end(spec):
        parts, length = G.PARTS[spec['type']](spec, G.reference_ceiling(spec))
        return {p['kind'] for p in parts if p['kind'] in ('plinth', 'strip', 'panel') and p['u'][1] > length - 0.1 and p['d'][1] - p['d'][0] > 0.1
                and (p['kind'] != 'panel' or p.get('to_suit'))}
    for run, want in (('kitchen-east', {'plinth', 'strip'}), ('mudroom-bench', {'plinth', 'panel'})):     # the bench's fascia returns as a panel
        spec = next(s for s in G.load_specs() if s['run'] == run)
        if across_end(spec) != want: fails.append(f'{run}: the free end has {sorted(across_end(spec))} across it, not {sorted(want)}')
        if across_end(dict(spec, close_free_ends=False)): fails.append(f'{run}: close_free_ends false still closes the end')
    return fails


NOT_ON_JOINERY_SHEETS = ('stone', 'marble', 'granite', 'quartz', 'worktop')    # Mike: stone is by others, never on these sheets


def words_not_on_joinery_sheets(text):
    return [f"{sheet['sheet']}: '{t['s']}'" for sheet in text for t in sheet['texts']
            if any(w in t['s'].lower() for w in NOT_ON_JOINERY_SHEETS)]


def hinge_failures():
    """Hinge sides as Mike set them for the kitchen: the 600 door east of the sink hinges east, away from it; the sink pair opens
    outward; a flap hinges at the top; drawers have none. Hinging that door on the sink side breaks the door-swing
    rule, and doors at an internal corner (the laundry's) are found sweeping into each other."""
    sys.path.insert(0, os.path.join(ROOT, 'generators'))
    import joinery_rows as G
    rows, _ = G.generate()
    fails = []
    north = [r for r in rows['kitchen-north'] if r['kind'] == 'front' and r['b'][2] < 0.2]
    at = lambda x: next(r for r in north if abs(r['b'][0] - x) < 0.002)
    for x, want in ((3.9115, 'right'), (3.0115, 'left'), (3.4615, 'right')):
        if at(x).get('hinge') != want: fails.append(f"kitchen-north base front at x {x}: hinge {at(x).get('hinge')}, not {want}")
    if any('hinge' in r for r in rows['kitchen-east'] if r['kind'] == 'front' and r['b'][5] - r['b'][2] < 0.5): fails.append('a drawer has a hinge')
    # Mike, 12 Dec: each corner cupboard door hinges away from the corner
    corner_doors = {('kitchen-west', 1, 6.7515): 'left', ('kitchen-north', 0, 1.8115): 'right', ('kitchen-north', 0, 4.5115): 'left', ('kitchen-east', 1, 6.5315): 'right'}
    for (run, k, at_), want in corner_doors.items():
        door = [r for r in rows[run] if r['kind'] == 'front' and r['b'][2] < 0.2 and abs(r['b'][k] - at_) < 0.002]
        if [r.get('hinge') for r in door] != [want]: fails.append(f"{run}: the corner door at {at_} hinges {[r.get('hinge') for r in door]}, not {want}")
    west = json.loads(json.dumps(next(s for s in G.load_specs() if s['run'] == 'kitchen-west')))
    west['modules'][2]['units'][-1]['face'] = 'flap'
    flaps = [p for p in G.PARTS['tiered'](west, G.reference_ceiling(west))[0] if p['kind'] == 'front' and p.get('hinge') == 'top']
    if len(flaps) != 1: fails.append(f'kitchen-west: {len(flaps)} fronts hinged at the top, not the one flap')
    spec = next(s for s in G.load_specs() if s['run'] == 'kitchen-north')
    wrong = json.loads(json.dumps(spec))
    wrong['modules'][3]['units'][0]['hinge'] = 'left'
    parts, length = G.PARTS[wrong['type']](wrong, G.reference_ceiling(wrong))
    breaks, _, _ = G.house_rules(wrong, parts, length, G.reference_ceiling(wrong))
    if not any('door swing' in b and 'sink' in b for b in breaks): fails.append("the door east of the sink hinged on the sink side broke no rule the spec does not excuse")
    corners = {(run, what.split(' and ')[1].split("'s")[0]) for run, rule, what in G.corner_swing_breaks(rows)}
    if ('laundry-north', 'laundry-west') not in corners: fails.append('no door swing found at the laundry corner')
    return fails


def render_front_failures():
    """The builder's render pieces, without Blender: a door opened 90 degrees swings its free edge out into the room, a flap
    lifts above its hinge, a drawer slides straight out; carcasses come hollow, the sink unit with no back or shelf; and splitting
    a run changes none of its rows."""
    sys.path.insert(0, os.path.join(ROOT, 'generators'))
    import copy, joinery_rows as G, render_fronts as F
    rows, _ = G.generate()
    fails = []
    for run in ('kitchen-west', 'kitchen-north', 'kitchen-east', 'kitchen-island'):
        before = copy.deepcopy(rows[run])
        pieces = F.split(run, rows[run])
        if rows[run] != before: fails.append(f'{run}: splitting changed the rows')
        names = [f['name'] for f in pieces['fronts']]
        if len(set(names)) != len(names): fails.append(f'{run}: two fronts share a name')
        for f in pieces['fronts']:
            row, at, move = f['row'], f['pivot'], F.motion(f['row'])
            (x0, y0, z0, x1, y1, z1), (ox, oy) = row['b'], row['out']
            if row.get('hinge') in ('left', 'right'):
                (hx, hy), (lx, ly), w = G.hinge_axis(row)
                free = F.turned((hx + lx * w, hy + ly * w, z0), at, move[1], move[2])
                want = (hx + ox * w, hy + oy * w)
                if max(abs(free[0] - want[0]), abs(free[1] - want[1])) > 1e-6: fails.append(f"{f['name']}: open, its free edge is at {free[:2]}, not {want}")
            elif row.get('hinge') == 'top':
                low = F.turned(((x0 + x1) / 2 if abs(oy) > 0.5 else at[0], (y0 + y1) / 2 if abs(ox) > 0.5 else at[1], z0), at, move[1], move[2])
                if low[2] <= at[2] or (low[0] - at[0]) * ox + (low[1] - at[1]) * oy <= 0: fails.append(f"{f['name']}: open, the flap's lower edge is at {low}")
            elif row.get('face') == 'drawers':
                if move[0] != 'slide' or abs(move[1][0] - ox * 0.4) > 1e-9 or abs(move[1][1] - oy * 0.4) > 1e-9: fails.append(f"{f['name']}: slides {move}")
                if not f['drawer']: fails.append(f"{f['name']}: no drawer box")
        solid = sum((b[3] - b[0]) * (b[4] - b[1]) * (b[5] - b[2]) for b in (c['b'] for c in pieces['section']))
        hollow = sum((b[3] - b[0]) * (b[4] - b[1]) * (b[5] - b[2]) for b, _ in pieces['panels'])
        if pieces['section'] and hollow > 0.5 * solid: fails.append(f'{run}: the panels fill {hollow / solid:.0%} of the carcasses')
    sink = [r for r in rows['kitchen-north'] if r['kind'] == 'front' and r.get('fixture') == 'sink']
    under = [c for c in rows['kitchen-north'] if c['kind'] == 'carcass' and any(F.behind(f, c) for f in sink)]
    if len(under) != 1 or len(F.carcass_panels(under[0], sink[0]['out'], back=False)) != 4: fails.append('the sink carcass is not four panels with no back')
    sink_panels = [b for b, _ in F.split('kitchen-north', rows['kitchen-north'])['panels'] if under and all(under[0]['b'][i] - 1e-9 <= b[i] and b[i + 3] <= under[0]['b'][i + 3] + 1e-9 for i in range(3))]
    if len(sink_panels) != 3: fails.append(f'the sink carcass has {len(sink_panels)} render pieces, not its sides and bottom: no back, shelf or top under the sink')
    return fails


def kitchen_upper_failures():
    """Mike's kitchen, 10 Dec: the strip over each unit sits at that unit's own door plane, set back 20, in its own finish, with a
    return where the plane steps, and the bulkhead by others follows it; a run of base units only has nothing above the worktop;
    the west and east wall units run on past the corner to the north wall; and on the east the lowest door of each wall-unit tier hangs 25
    below its carcass as a finger pull. Checked at the reference ceiling and under the kitchen beams."""
    sys.path.insert(0, os.path.join(ROOT, 'generators'))
    import joinery_rows as G, to_suit
    specs = {s['run']: s for s in G.load_specs()}
    fails = []
    near = lambda a, b, tol=1e-4: abs(a - b) < tol

    def axes(front):
        ox, oy = front['out']
        k = 0 if abs(ox) > 0.5 else 1
        return k, (ox if k == 0 else oy)

    def forward(r, k, sign):
        return r['b'][k + 3] * sign if sign > 0 else -r['b'][k]

    def along(r, k):
        return r['b'][1 - k], r['b'][1 - k + 3]

    def tops(fronts, k):
        """The highest front of each column."""
        return [f for f in fronts if not any(g is not f and g['b'][2] >= f['b'][5] - 1e-6 and min(along(g, k)[1], along(f, k)[1]) - max(along(g, k)[0], along(f, k)[0]) > 0.01
                                             for g in fronts)]

    for ceiling in (None, 2.7):
        at = {} if ceiling is None else {run: ceiling for run in ('kitchen-west', 'kitchen-east', 'kitchen-north')}
        rows = G.generate(at)[0]
        label = 'at the reference ceiling' if ceiling is None else f'under a {ceiling} ceiling'
        for run in ('kitchen-west', 'kitchen-east'):
            spec, rr = specs[run], rows[run]
            fronts = [r for r in rr if r['kind'] == 'front']
            k, sign = axes(fronts[0])
            strips = [r for r in rr if r['kind'] == 'strip']
            runs_along = [s for s in strips if along(s, k)[1] - along(s, k)[0] > 0.1]
            top = sorted((f for f in tops(fronts, k) if f['b'][5] > 2.0), key=lambda f: along(f, k)[0])
            for f in top:
                mid = sum(along(f, k)) / 2
                over = [s for s in runs_along if along(s, k)[0] <= mid <= along(s, k)[1]]
                want = f['m'] if f['m'] == 'Oak' else 'Render White'
                if len(over) != 1 or not near(forward(f, k, sign) - forward(over[0], k, sign), G.STRIP_SETBACK) or over[0]['m'] != want:
                    fails.append(f"{run} {label}: the strip over the {f['m']} door at {mid:.3f} is " + ('missing' if not over else
                                 f"{forward(f, k, sign) - forward(over[0], k, sign):.3f} behind its face in {over[0]['m']}, not {G.STRIP_SETBACK} in {want}"))
            for a, b in zip(top, top[1:]):
                if near(forward(a, k, sign), forward(b, k, sign), 0.01): continue
                deep, shallow = (a, b) if forward(a, k, sign) > forward(b, k, sign) else (b, a)
                edge = along(a, k)[1]
                back = lambda s: s['b'][k] if sign > 0 else -s['b'][k + 3]
                closes = [s for s in strips if along(s, k)[1] - along(s, k)[0] < 0.05 and abs(sum(along(s, k)) / 2 - edge) < 0.05
                          and forward(s, k, sign) >= forward(deep, k, sign) - G.STRIP_SETBACK - 1e-4 and back(s) <= forward(shallow, k, sign) - G.STRIP_SETBACK + 1e-4]
                if not closes or closes[0]['m'] != deep['m']:
                    fails.append(f"{run} {label}: no return in {deep['m']} closing the strip's step at {edge:.3f}" + (f", found {closes[0]['m']}" if closes else ''))
            floor = G.finished_floor(spec)
            line = floor + G.door_top(spec, ceiling or G.reference_ceiling(spec))
            _, found = to_suit.resolve(rr, lambda x, y, z: floor + 3.0, reach=(line + G.STRIP_MAX, line + G.strip_height(spec)))
            for box in to_suit.bulkheads(found):
                mid = (box[1 - k] + box[1 - k + 3]) / 2
                under = [f for f in top if along(f, k)[0] - 0.002 <= mid <= along(f, k)[1] + 0.002]
                face = box[k + 3] * sign if sign > 0 else -box[k]
                if under and not all(face <= forward(f, k, sign) + 1e-4 for f in under):
                    fails.append(f"{run} {label}: the bulkhead by others at {mid:.3f} stands {face - forward(under[0], k, sign):.3f} proud of the door under it")
            uppers = [r for r in rr if r['kind'] in ('front', 'filler') and r['b'][2] > floor + 1.3]
            north = max((r['b'][4] for r in uppers), default=0)
            if not near(north, 7.695): fails.append(f"{run} {label}: the wall units stop at y {north:.3f}, not at the north wall, 7.695")
            for z in (1.7, 2.3):
                tier = [r for r in uppers if r['b'][2] < floor + z < r['b'][5]]
                if not near(max((r['b'][4] for r in tier), default=0), 7.695): fails.append(f"{run} {label}: the tier at {z} stops short of the north wall")
            if not any(r['kind'] == 'carcass' and r['b'][4] > 7.6 and r['b'][2] > floor + 1.3 for r in rr): fails.append(f"{run} {label}: no wall-unit carcass past the corner")
            boxes = [r['b'] for r in rr if r['kind'] == 'carcass']
            clash = [(a, b) for i, a in enumerate(boxes) for b in boxes[i + 1:] if all(min(a[j + 3], b[j + 3]) - max(a[j], b[j]) > 1e-4 for j in range(3))]
            if clash: fails.append(f"{run} {label}: carcasses overlap, e.g. {clash[0][0]} and {clash[0][1]}")
            if not near(max(s['b'][4] for s in strips), 7.695): fails.append(f"{run} {label}: the strip stops at y {max(s['b'][4] for s in strips):.3f}, not at the north wall")
            # Mike, 12 Dec: every wall unit starts on the tower joint, 1 500; the east's doors hang the finger pull below it, the west's have none
            carcass_at = 1.5
            door_at = carcass_at - spec['finger_pull'] / 1000 if 'finger_pull' in spec else carcass_at + G.GAP / 2
            dropped = [f for f in fronts if floor + 1.0 < f['b'][2] < floor + 1.51 and f['b'][5] > floor + 1.9]
            if not dropped or any(not near(f['b'][2], floor + door_at) for f in dropped):
                fails.append(f"{run} {label}: the lowest wall-unit doors start at {sorted({round(f['b'][2], 4) for f in dropped})}, not {door_at}")
            carcasses = [c for c in rr if c['kind'] == 'carcass' and floor + 1.0 < c['b'][2] < floor + 1.51]
            if not carcasses or any(not near(c['b'][2], floor + carcass_at) for c in carcasses): fails.append(f"{run} {label}: the wall-unit carcasses start at {sorted({round(c['b'][2], 4) for c in carcasses})}, not {carcass_at}")
            flush = [f for f in fronts if floor + 1.43 < f['b'][2] < floor + 1.7 and 'finger_pull' not in f]
            if any(not any(near(f['b'][2], floor + v + G.GAP / 2) for v in (1.5, 1.56)) for f in flush):
                fails.append(f"{run} {label}: a door with a front or appliance under it hangs below its joint: {sorted({round(f['b'][2], 4) for f in flush})}")
        rr = rows['kitchen-north']
        floor = G.finished_floor(specs['kitchen-north'])
        high = [r for r in rr if r['b'][5] > floor + 0.9 + 1e-6]
        if high: fails.append(f"kitchen-north {label}: {len(high)} parts above the worktop, the highest a {high[0]['kind']} to {max(r['b'][5] for r in high):.3f}")
        _, found = to_suit.resolve(rr, lambda x, y, z: floor + 3.0, reach=(floor + 2.8, floor + 2.7))
        if to_suit.bulkheads(found): fails.append(f'kitchen-north {label}: a bulkhead by others over base units only')
    return fails


def handle_rail_failures():
    """Mike's handleless rail, 11 Dec: a 30 channel, 25 deep, at the top of every base unit and over every lower front, the fronts
    shrinking and the carcasses not; channels run on across adjoining units and round the corners, and stop at the dishwasher and
    at tall units; none on tall units, wall units or the island's back. A channel line that steps between adjoining units breaks
    a rule, a free end turns the channel back to the wall, and a fixture body in the channel is reported.
    11 Dec: every door or drawer front topping at or under the base top takes it, the drawers under the oven too; the carcass
    behind the top channel is cut round a hob or sink body."""
    sys.path.insert(0, os.path.join(ROOT, 'generators'))
    import joinery_rows as G
    rows, report = G.generate()
    fails = []
    near = lambda a, b, tol=1e-4: abs(a - b) < tol
    walls = lambda run: [r for r in rows[run] if r['kind'] == 'shadow' and r.get('shadow_gap') and r['b'][5] - r['b'][2] > 0.02]
    for run, k in (('kitchen-west', 1), ('kitchen-east', 1), ('kitchen-north', 0), ('kitchen-island', 1)):
        floor = min(r['b'][2] for r in rows[run] if r['kind'] == 'plinth')
        rr = rows[run]
        fronts = [f for f in rr if f['kind'] == 'front']
        tall = lambda f: any(abs(g['b'][2] - f['b'][5] - 0.003) < 1e-4 and min(g['b'][k + 3], f['b'][k + 3]) - max(g['b'][k], f['b'][k]) > 0.01 for g in fronts)
        base = [f for f in fronts if f['b'][5] <= floor + 0.9 + 1e-6 and not tall(f)]
        if not base: fails.append(f'{run}: no base front under the rail'); continue
        # At a free end the channel's back wall stops where its return turns back to the wall, behind the last front's edge.
        free = {'kitchen-east': min(f['b'][k] for f in fronts)}.get(run)
        slack = lambda f: 0.05 if free is not None and near(f['b'][k], free, 0.01) else 1e-6
        for f in base:
            top = f['b'][5]
            over = [w for w in walls(run) if near(w['shadow_gap'][0], top) and near(w['shadow_gap'][1], top + 0.03) and w['b'][k] <= f['b'][k] + slack(f) and w['b'][k + 3] >= f['b'][k + 3] - 1e-6]
            if not over: fails.append(f"{run}: no 30 channel over the front at {f['b'][:3]}")
            a, sign = 1 - k, f['out'][1 - k]
            back = [round(f['b'][a] - w['b'][a + 3] if sign > 0 else w['b'][a] - f['b'][a + 3], 4) for w in over]
            if over and 0.025 not in back: fails.append(f"{run}: the channel over the front at {f['b'][:3]} is {back} behind the back of the front, not 25")
        top_channel = [w for w in walls(run) if near(w['shadow_gap'][1], floor + 0.9)]
        span = lambda ws: (min(w['b'][k] for w in ws), max(w['b'][k + 3] for w in ws))
        for f in base:
            if not any(w['b'][k] <= f['b'][k] + slack(f) and w['b'][k + 3] >= f['b'][k + 3] - 1e-6 for w in top_channel): fails.append(f"{run}: the top channel misses the front at {f['b'][:3]}")
        if any(r['b'][2] > floor + 0.9 + 1e-6 for r in walls(run)): fails.append(f'{run}: a channel above the top of the base units')
        carcass = [c for c in rr if c['kind'] == 'carcass' and c['b'][5] <= floor + 0.9 + 1e-6]
        for f in (f for f in base if f['b'][2] < floor + 0.11):
            mid = (f['b'][k] + f['b'][k + 3]) / 2
            zs = sorted({(round(c['b'][2] - floor, 4), round(c['b'][5] - floor, 4)) for c in carcass if c['b'][k] <= mid <= c['b'][k + 3]})
            if not zs or zs[0][0] != 0.1 or zs[-1][1] != 0.9 or any(p[1] < q[0] for p, q in zip(zs, zs[1:])):
                fails.append(f'{run}: the carcass behind the front at {f["b"][:3]} is {zs}, not unbroken from 100 to 900')
    want = {('kitchen-west', 6.7515): [(0.1015, 0.87, 770)], ('kitchen-east', 6.5315): [(0.1015, 0.87, 770)],
            ('kitchen-north', 1.8115): [(0.1015, 0.87, 770)], ('kitchen-east', 5.4915): [(0.1015, 0.47, 370), (0.5, 0.87, 370)],
            ('kitchen-west', 6.1515): [(0.1015, 0.87, 770)], ('kitchen-west', 4.9515): [(0.1015, 0.8985, 800)]}
    for (run, at), sizes in want.items():
        k = 0 if run == 'kitchen-north' else 1
        stack = sorted((f for f in rows[run] if f['kind'] == 'front' and near(f['b'][k], at) and f['b'][5] < 0.95), key=lambda f: f['b'][2])
        got = [(round(f['b'][2], 4), round(f['b'][5], 4), round((f['b'][5] - f['b'][2]) * 1000 + 1.5 * (2 - len(f.get('no_gap', ()))))) for f in stack]
        if got != sizes: fails.append(f'{run} fronts at {at}: {got}, not {sizes}')
    oven = next(r for r in rows['kitchen-west'] if r['kind'] == 'opening' and near(r['b'][1], 6.15))
    lid = [w for w in rows['kitchen-west'] if w['kind'] == 'shadow' and w.get('shadow_gap') and near(w['b'][5], oven['b'][2]) and near(w['b'][5] - w['b'][2], 0.002) and w['b'][1] <= oven['b'][1] + 1e-6 and w['b'][4] >= oven['b'][4] - 1e-6]
    if not lid: fails.append('kitchen-west: the top channel under the oven is open to the oven, not lined over')
    side = [p for p in rows['kitchen-west'] if p['kind'] == 'panel' and near(p['b'][4], 6.75)]
    for a, b in ((0.87, 0.9),):
        if any(p['b'][2] < b - 1e-6 and p['b'][5] > a + 1e-6 and p['b'][3] > 1.8 - 0.046 + 1e-6 for p in side): fails.append(f'kitchen-west: the oven tower\'s side panel crosses the channel at {a} to {b}')
    if any('no_gap' in f and f['b'][5] > 0.95 and 'finger_pull' not in f for run in rows if run.startswith('kitchen') for f in rows[run] if f['kind'] == 'front' and f.get('face') != 'fixed'):
        fails.append('a front above the base units stops on a channel')
    north = [w for w in walls('kitchen-north') if near(w['shadow_gap'][1], 0.9)]
    dishwasher = next(r for r in rows['kitchen-north'] if r['kind'] == 'opening')
    if any(w['b'][0] < dishwasher['b'][3] - 1e-6 and w['b'][3] > dishwasher['b'][0] + 1e-6 for w in north): fails.append('kitchen-north: the top channel runs across the dishwasher')
    top_wall = {run: [w for w in walls(run) if near(w['shadow_gap'][1], 0.9)] for run in ('kitchen-north', 'kitchen-west', 'kitchen-east')}
    if all(top_wall.values()):
        n, w_, e = (top_wall[r] for r in ('kitchen-north', 'kitchen-west', 'kitchen-east'))
        meets = {'west corner, along the north wall': (min(x['b'][0] for x in n), max(x['b'][3] for x in w_)), 'east corner, along the north wall': (max(x['b'][3] for x in n), min(x['b'][0] for x in e)),
                 'west corner, along the west wall': (max(x['b'][4] for x in w_), max(x['b'][4] for x in n)), 'east corner, along the east wall': (max(x['b'][4] for x in e), max(x['b'][4] for x in n))}
        for where, (a, b) in meets.items():
            if not near(a, b): fails.append(f'the top channels do not meet at the {where}: {a} and {b}')
    else: fails.append(f'no top channel on {[r for r, v in top_wall.items() if not v]}')
    west = [w for w in walls('kitchen-west') if near(w['shadow_gap'][1], 0.9)]
    if not west or not near(min(w['b'][1] for w in west), 6.15): fails.append(f"kitchen-west: the top channel starts at {min((w['b'][1] for w in west), default=None)}, not at the oven tower beside the tall cupboard, 6.15")
    east = [w for w in walls('kitchen-east') if near(w['shadow_gap'][1], 0.9)]
    if min(w['b'][1] for w in east) > 4.45 + 0.05: fails.append('kitchen-east: the top channel stops short of the free end')
    for run in ('kitchen-north',):
        band = [(0.87, 0.9)]
        fillers = [f for f in rows[run] if f['kind'] == 'filler']
        if any(f['b'][2] < b - 1e-6 and f['b'][5] > a + 1e-6 for f in fillers for a, b in band): fails.append(f'{run}: an end filler crosses a channel, so the line stops short of the corner')
    island = rows['kitchen-island']
    face = max(f['b'][0] for f in island if f['kind'] == 'front')
    if any(w['b'][0] < face - 0.019 - 0.025 - 0.002 - 1e-6 for w in walls('kitchen-island')): fails.append('kitchen-island: a channel away from the drawer face')
    if any(w['b'][1] < 4.02 - 1e-6 or w['b'][4] > 5.98 + 1e-6 for w in walls('kitchen-island')): fails.append('kitchen-island: a channel past the stone ends')
    specs = {s['run']: s for s in G.load_specs()}

    def breaks(spec):
        parts, length = G.PARTS[spec['type']](spec, G.reference_ceiling(spec))
        return G.rule_breaks(spec, parts, length, G.reference_ceiling(spec)), parts, length
    if G.channel_breaks(breaks(specs['kitchen-east'])[1]): fails.append(f"kitchen-east: {G.channel_breaks(breaks(specs['kitchen-east'])[1])}")
    east = json.loads(json.dumps(specs['kitchen-east']))
    three = [{'face': 'drawers', 'bottom': 'plinth', 'top': 410}, {'face': 'drawers', 'bottom': 410, 'top': 720}, {'face': 'drawers', 'bottom': 720, 'top': 'base top'}]
    east['modules'][2]['units'][:2] = three
    if not any(rule == 'channel line' for rule, _ in breaks(east)[0]): fails.append('kitchen-east: the channel stepping between the hob drawers and three drawers beside them broke no rule')
    if not any('3 fronts under the rail' in w and '280, 280, 150' in w for w in G.run_warnings(east, breaks(east)[1])): fails.append('three drawers under the rail were not reported')
    east['modules'][1]['units'][:2] = [{'face': 'doors', 'bottom': 'plinth', 'top': 'base top'}]
    if any(rule == 'channel line' for rule, _ in breaks(east)[0]): fails.append('kitchen-east: a channel ending beside a door unit broke the channel line rule')
    free = json.loads(json.dumps(specs['kitchen-east']))
    free['modules'] = free['modules'][:3]
    free['ends']['right'] = 'free'
    free['front_line']['to'] = [5120, 7095 - 45 - sum(m['width'] for m in free['modules'])]
    _, parts, length = breaks(free)
    turns = [p for p in parts if p.get('rail') == 'return' and p['u'][1] > length - 0.05]
    notch = [c for c in parts if c['kind'] == 'carcass' and near(c['z'][1], 0.9) and near(c['z'][0], 0.87)]
    if not turns or not any(t['d'][1] > 0.4 for t in turns): fails.append('a free end under the rail: the channel does not turn and run back to the wall')
    if any(c['u'][1] > length - 0.044 + 1e-6 for c in notch): fails.append('a free end under the rail: the carcass behind the channel runs into the return')
    taller = json.loads(json.dumps(specs['kitchen-north']))
    taller['rail'] = {'height': 40}
    parts, _ = G.PARTS['tiered'](taller, G.reference_ceiling(taller))
    tops = {round(p['z'][1], 4) for p in parts if p['kind'] == 'front'}
    bands = {tuple(round(v, 4) for v in p['shadow_gap']) for p in parts if p.get('rail') == 'back'}
    if (0.86, 0.9) not in bands or 0.86 not in tops: fails.append(f'a 40 rail on kitchen-north: channels {sorted(bands)}, front tops {sorted(tops)}')
    real = G.appliances

    def appliances_with(**change):
        data = json.loads(json.dumps(real()))
        for k, v in change.items(): data[k].update(v)
        return lambda: data
    try:
        G.appliances = appliances_with(hob={'front_inset': 10})
        if not any('hob body' in w for w in G.run_warnings(specs['kitchen-east'], G.PARTS['tiered'](specs['kitchen-east'], G.reference_ceiling(specs['kitchen-east']))[0])):
            fails.append('a hob body 10 back from the face, in the top channel, was not reported')
    finally:
        G.appliances = real
    if any('hob body' in w or 'sink body' in w for w in report['warnings']): fails.append('the placeholder hob or sink was reported in the channel')
    if report['warnings']: fails.append(f"warnings on the kitchen as drawn: {report['warnings']}")
    for run in ('kitchen-west', 'kitchen-east', 'kitchen-north', 'kitchen-island'):     # Mike, 11 Dec: one plinth setback for the kitchen
        parts, _ = G.PARTS['tiered'](specs[run], G.reference_ceiling(specs[run]))
        setbacks = {round(p['d'][0], 4) for p in parts if p['kind'] == 'plinth'}
        if setbacks != {0.05}: fails.append(f'{run}: plinth set back {setbacks} from the fronts, not 50')
        if run == 'kitchen-island' and {round(specs[run]['depth'] / 1000 - p['d'][1], 4) for p in parts if p['kind'] == 'plinth'} != {0.05}:
            fails.append('kitchen-island: the plinth is not set back 50 from the island\'s back face too')
    import render_fronts as RF
    for run, what in (('kitchen-east', 'hob'), ('kitchen-north', 'sink')):
        spec = specs[run]
        parts, _ = G.PARTS['tiered'](spec, G.reference_ceiling(spec))
        f = G.appliances()[what]
        under = [p for p in parts if p['kind'] == 'front' and p.get('fixture') == what]
        mid = (min(p['u'][0] for p in under) + max(p['u'][1] for p in under)) / 2
        body = {'u': (mid - f['body_width'] / 2000, mid + f['body_width'] / 2000), 'd': (f['front_inset'] / 1000, (f['front_inset'] + f['body_depth']) / 1000),
                'z': (0.9 - f['body_below_top'] / 1000, 0.9)}
        world = G.rows_from(spec, [dict(kind='body', name='body', finish='shadow', **body)])[0]['b']
        pieces = RF.split(run, G.rows_from(spec, parts))
        boxes = [b for b, _ in pieces['panels']] + [b for f_ in pieces['fronts'] for b, _ in f_['drawer']]
        hit = [b for b in boxes if all(min(b[i + 3], world[i + 3]) - max(b[i], world[i]) > 1e-6 for i in range(3))]
        if hit: fails.append(f'{run}: {len(hit)} rendered boxes in the {what} body, e.g. {[round(v, 3) for v in hit[0]]}')
        marked = {tuple(f['fixture_body']) for f in G.rows_from(spec, parts) if f.get('fixture') == what}
        if marked != {tuple(round(v, 4) for v in world)}: fails.append(f'{run}: the {what} fronts mark its body as {marked}, not {world}')
    for run in ('kitchen-west', 'kitchen-east', 'kitchen-north', 'kitchen-island'):
        pieces = RF.split(run, rows[run])
        behind = [c['b'] for c in rows[run] if c.get('behind_channel')]
        if not behind: fails.append(f'{run}: no carcass marked behind a channel')
        within = lambda b, c: all(c[i] - 1e-6 <= b[i] and b[i + 3] <= c[i + 3] + 1e-6 for i in range(3))
        block = [b for b, _ in pieces['panels'] if any(within(b, c) for c in behind) and min(b[3] - b[0], b[4] - b[1]) > RF.BOARD + 1e-6]
        if block: fails.append(f'{run}: {len(block)} solid carcass blocks behind a channel, e.g. {[round(v, 3) for v in block[0]]}')
    return fails


def tall_unit_rail_failures():
    """Mike, 12 Dec: the rail is a base unit's handle: a tall unit whose doors split on the base top takes none, but the door
    under an oven, with the oven standing on it, takes it like its neighbours."""
    sys.path.insert(0, os.path.join(ROOT, 'generators'))
    import joinery_rows as G
    spec = json.loads(json.dumps(next(s for s in G.load_specs() if s['run'] == 'kitchen-west')))
    spec['modules'][1]['units'] = [{'face': 'doors', 'bottom': 'plinth', 'top': 'base top', 'fronts': 2}, {'face': 'doors', 'bottom': 'base top', 'top': 'door top', 'fronts': 2}]
    spec['modules'][2]['units'][:2] = [{'face': 'doors', 'bottom': 'plinth', 'top': 'base top'}]
    parts, _ = G.PARTS['tiered'](spec, G.reference_ceiling(spec))
    fronts = lambda i: [p for p in parts if p['kind'] == 'front' and p.get('module') == i]
    fails = []
    if any('channel' in p for p in fronts(1)): fails.append('kitchen-west: the tall pair split on the base top takes the rail')
    if not any('channel' in p for p in fronts(2)): fails.append('kitchen-west: the door under the oven takes no rail')
    return fails


def hob_choice_failures():
    """Mike, 12 Dec: the hob module's switch. Venting: no extractor, a plain cupboard over the hob, no inner drawer under it, the
    south 1 040's kept. Induction: an extractor in the bottom of the cupboard over the hob, 900 wide and centred on it, its
    underside on the carcass bottom, from behind the doors to the carcass back; the bottom board cut round it and no shelf
    through it; an inner drawer under the hob too; and no door found opening across the extractor. The sheet's hob note says which."""
    sys.path.insert(0, os.path.join(ROOT, 'generators')); sys.path.insert(0, os.path.join(ROOT, 'sheets'))
    import joinery_rows as G, render_fronts as RF, joinery_sheets as JS
    east = next(s for s in G.load_specs() if s['run'] == 'kitchen-east')
    i = next(i for i, m in enumerate(east['modules']) if 'hob' in m)
    if east['modules'][i]['hob'] != 'venting': return [f"kitchen-east: the hob is {east['modules'][i]['hob']}, not venting as Mike chose"]
    fails, breaks = [], {}
    if not any('{hob}' in n for sh in JS.SHEETS.values() if 'kitchen-east' in sh['runs'] for n in sh['notes']):
        fails.append("the kitchen-east sheet's notes do not say which hob: no {hob} note")
    notes = {'venting': 'Venting hob, no extractor', 'induction': 'Induction hob, extractor in the base of the cupboard over the hob'}
    near = lambda a, b: abs(a - b) < 1e-4
    for kind in ('venting', 'induction'):
        spec = json.loads(json.dumps(east))
        spec['modules'][i]['hob'] = kind
        parts, length = G.PARTS['tiered'](spec, G.reference_ceiling(spec))
        breaks[kind] = set(G.rule_breaks(spec, parts, length, G.reference_ceiling(spec)))
        rows = G.rows_from(spec, parts)
        if JS.with_hob('{hob}', [spec]) != notes[kind]: fails.append(f"{kind}: the hob note reads {JS.with_hob('{hob}', [spec])!r}, not {notes[kind]!r}")
        hob = [r for r in rows if r['kind'] == 'front' and r.get('fixture') == 'hob']
        y0, y1 = min(r['b'][1] for r in hob), max(r['b'][4] for r in hob)
        inner = sorted(round(r['b'][1], 4) for r in rows if 'inner_drawer' in r)
        want = [4.4515] + ([round(y0, 4)] if kind == 'induction' else [])
        if inner != want: fails.append(f'{kind}: inner drawers behind the fronts at y {inner}, not {want}')
        housed = [r for r in rows if 'houses' in r]
        panels = RF.split('kitchen-east', rows)['panels']
        steel = [b for b, m in panels if m == RF.APPLIANCE_MATERIAL]
        if kind == 'venting':
            if housed or steel: fails.append(f'venting: an extractor in {len(housed)} carcasses, {len(steel)} appliance boxes rendered')
            continue
        if len(housed) != 1 or housed[0]['houses']['what'] != 'extractor': fails.append(f"induction: the extractor in {[r['houses'] for r in housed]}, not one cupboard"); continue
        c, body = housed[0]['b'], housed[0]['houses']['body']
        if not (c[1] >= y0 - 0.01 and c[4] <= y1 + 0.01 and c[2] > 1.0): fails.append(f'induction: the extractor is in the carcass at {c}, not the cupboard over the hob')
        if not near(body[4] - body[1], 0.9) or not near(body[1] + body[4], y0 + y1): fails.append(f'induction: the extractor spans y {body[1]} to {body[4]}, not 900 centred on the hob at {(y0 + y1) / 2:.4f}')
        if not near(body[2], c[2]) or not near(body[0], c[0]) or not near(body[3], c[3]): fails.append(f'induction: the extractor {body} does not sit on the bottom of its carcass {c}, door to back')
        if len(steel) != 1: fails.append(f'induction: {len(steel)} appliance boxes rendered, not 1'); continue
        inside = lambda b, o: all(min(b[j + 3], o[j + 3]) - max(b[j], o[j]) > 1e-4 for j in range(3))
        through = [b for b, m in panels if m != RF.APPLIANCE_MATERIAL and inside(b, steel[0])]
        if through: fails.append(f'induction: carcass boards through the extractor: {through}')
        if not near(steel[0][2], c[2]): fails.append(f'induction: the extractor rendered from {steel[0][2]}, not the carcass bottom {c[2]}')
    if breaks['induction'] - breaks['venting']: fails.append(f"induction breaks what venting does not: {sorted(breaks['induction'] - breaks['venting'])}")
    real = G.appliances
    try:
        data = json.loads(json.dumps(real()))
        data['extractor']['body_height'] = 450        # the shelves share out the space over a taller one
        G.appliances = lambda: data
        spec = json.loads(json.dumps(east))
        spec['modules'][i]['hob'] = 'induction'
        panels = RF.split('kitchen-east', G.rows_from(spec, G.PARTS['tiered'](spec, G.reference_ceiling(spec))[0]))['panels']
    finally:
        G.appliances = real
    steel = [b for b, m in panels if m == RF.APPLIANCE_MATERIAL]
    overlaps = lambda b, o: all(min(b[j + 3], o[j + 3]) - max(b[j], o[j]) > 1e-4 for j in range(3))
    if not steel or any(overlaps(b, steel[0]) for b, m in panels if m != RF.APPLIANCE_MATERIAL): fails.append('a 450 high extractor: a shelf or board through it')
    return fails


def east_depth_failures():
    """Mike, 12 Dec: the east run ends at 4 450, flush with K6. Its base units are 600 deep, the south 1 040 470 over its full
    width with its back on K6's face; its wall units 330, the pair in front of K6 200 (the back step carried up), and 210 over the
    notch round beam Δ14."""
    sys.path.insert(0, os.path.join(ROOT, 'generators'))
    import joinery_rows as G
    rows = G.generate()[0]['kitchen-east']
    fails = []
    if abs(min(r['b'][1] for r in rows if r['kind'] in ('carcass', 'front')) - 4.45) > 1e-4: fails.append('kitchen-east: the run does not end at y 4 450, flush with K6')
    for c in (r for r in rows if r['kind'] == 'carcass'):
        base = c['b'][5] <= 0.9 + 1e-6
        face = 5.12 if base else 5.39
        want = (470 if base else 200) if c['b'][4] <= 5.49 + 1e-4 else (600 if base else 330)
        if 'notch' in c and c['b'][2] >= c['notch'][2] - 1e-6: want = 210        # over the notch round beam Δ14: Mike, the top 300 is 210 deep
        if round((c['b'][3] - face) * 1000) != want: fails.append(f"kitchen-east: the carcass at y {c['b'][1]} to {c['b'][4]}, z {c['b'][2]} is {round((c['b'][3] - face) * 1000)} deep, not {want}")
    return fails


def ceiling_plan_failures():
    """Mike, 12 Dec: the kitchen's cupboards follow its ceiling plan, at the levels sheets/levels.py records. Doors go up to the slab
    less the strip, 2 997; a unit with a beam or bulkhead over any of its fronts stops 3 under it, 2 697, and a fixed filler flush
    with its fronts, in their finish, fills the rest of its width up to the door line (west: the fridge pair, under beam Δ4 and the
    B-line bulkhead, filled north of the beam; east: the south pair, filled north of Δ4). A beam over a carcass's back only notches
    it at the back top: 120 deep by 297 high round Δ14, rendered as one cupboard closed round the notch only, and a part reaching
    into one breaks a rule that names its module. The plan's beams are the model export's. Nothing is by others over either run:
    scribed to the structure, no part moves."""
    sys.path.insert(0, os.path.join(ROOT, 'generators')); sys.path.insert(0, os.path.join(ROOT, 'sheets'))
    import joinery_rows as G, render_fronts as RF, to_suit
    from levels import SOFFIT
    rows, report = G.generate()
    specs = {s['run']: s for s in G.load_specs()}
    fails = []
    slab, items = G.ceiling_plan('kitchen')
    if abs(slab - SOFFIT['GF']['slab']) > 1e-9: fails.append(f"the kitchen's slab is {slab}, recorded at {SOFFIT['GF']['slab']}")
    fails += [f"{n}: underside {h}, recorded at {SOFFIT['GF']['beam']}" for n, _, h in items if abs(h - SOFFIT['GF']['beam']) > 1e-9]
    near = lambda a, b: all(abs(p - q) < 1e-4 for p, q in zip(a, b))
    want = {'kitchen-west': ({4.0515: 2.697, 4.5015: 2.697}, [[1.781, 4.7015, 2.6985, 1.8, 4.9485, 2.9955]], []),
            'kitchen-east': ({4.4515: 2.697, 4.9715: 2.697}, [[5.39, 4.7015, 2.6985, 5.409, 5.4885, 2.9955]],
                             [[5.6, 5.49, 2.7, 5.72, 6.53, 2.997], [5.6, 6.53, 2.7, 5.72, 7.65, 2.997]])}
    for run, (low, fillers, notches) in want.items():
        rr = rows[run]
        if abs(G.reference_ceiling(specs[run]) - slab) > 1e-9: fails.append(f'{run}: generated for a ceiling of {G.reference_ceiling(specs[run])}, not the slab')
        for r in (r for r in rr if r['kind'] == 'front' and r.get('face') == 'doors' and r.get('height') == 'to suit'):
            top, expected = round(r['b'][5] + G.GAP / 2, 4), low.get(round(r['b'][1], 4), 2.997)
            if abs(top - expected) > 1e-6: fails.append(f"{run}: the door at y {r['b'][1]} has its top at {top}, not {expected}")
        got = [r for r in rr if 'filler_beside' in r]
        if len(got) != len(fillers) or not all(near(r['b'], f) for r, f in zip(got, fillers)) or any(r['face'] != 'fixed' or r['m'] != 'Oak' for r in got):
            fails.append(f"{run}: fillers {[(r['b'], r['m'], r.get('face')) for r in got]}, not oak fixed panels at {fillers}")
        got = sorted({tuple(r['notch']) for r in rr if 'notch' in r})
        if len(got) != len(notches) or not all(near(g, n) for g, n in zip(got, notches)): fails.append(f'{run}: notches {got}, not {notches}')
        beams = [(b, h) for _, b, h in items]
        boards = [b for b, _ in RF.split(run, rr)['panels'] + [(r['b'], r['m']) for r in rr]]
        into = [b for b in boards for (x0, y0, x1, y1), h in beams if min(b[3], x1) - max(b[0], x0) > 1e-4 and min(b[4], y1) - max(b[1], y0) > 1e-4 and b[5] > G.finished_floor(specs[run]) + h + 1e-4]
        if into: fails.append(f'{run}: rendered or drawn into a beam or bulkhead: {into[:3]}')
        for c in (r for r in rr if r['kind'] == 'carcass' and 'notch' in r):
            n, k = c['notch'], 0 if abs(c['b'][3] - c['b'][0]) < abs(c['b'][4] - c['b'][1]) else 1
            front = (c['b'][k], n[k]) if abs(n[k + 3] - c['b'][k + 3]) < 1e-6 else (n[k + 3], c['b'][k + 3])
            shut = [b for b, _ in RF.split(run, rr)['panels'] if b[2] < n[2] + 0.02 and b[5] > n[2] - 0.02 and b[5] - b[2] < 0.05
                    and min(b[k + 3], front[1]) - max(b[k], front[0]) > 0.01 and min(b[4 - k], c['b'][4 - k]) - max(b[1 - k], c['b'][1 - k]) > 0.05]
            if shut: fails.append(f"{run}: a board across the cupboard at the notch line, in front of the notch: {shut[:2]}")
        def structure(x, y, z):
            return min([slab] + [h for (x0, y0, x1, y1), h in beams if x0 <= x <= x1 and y0 <= y <= y1])
        scribed, found = to_suit.resolve(rr, structure, cap=slab)
        if found or sorted(map(str, (r['b'] for r in scribed))) != sorted(map(str, (r['b'] for r in rr))):
            fails.append(f'{run}: scribed to the structure, it changed or found {[f[1:] for f in found][:3]}')
    live = [('Δ4 25/50 GF', 'beam', (1.2, 4.45, 5.6, 4.7)), ('V4 Bulkhead B-line 1', 'beam', (0.25, 4.15, 3.86, 4.45)),
            ('V4 Bulkhead B-line 1 west ext', 'beam', (0.25, 4.0, 3.7, 4.15)), ('Δ14 25/50 GF', 'beam', (5.6, 5.05, 5.85, 7.705))]
    def live_model(x, y, z):        # Mike's model, 13 Dec: beam Δ4 and the two B-line bulkheads adjoin at 2 700
        return next(((2.7, what, n) for n, what, (x0, y0, x1, y1) in live if x0 <= x <= x1 and y0 <= y <= y1), (3.0, 'slab', 'Slab - Ground floor'))
    for run in ('kitchen-west', 'kitchen-east'):
        rr, floor = rows[run], G.finished_floor(specs[run])
        box = [min(r['b'][0] for r in rr), min(r['b'][1] for r in rr), 0, max(r['b'][3] for r in rr), max(r['b'][4] for r in rr), 0]
        found = to_suit.structure_over(box, live_model, floor + 1.5, to_suit.front_planes(rr))
        missed, extra = to_suit.unfound(found, items, box, floor), to_suit.undeclared(found, items, floor)
        if missed or extra: fails.append(f'{run}: against the model of 13 Dec, the plan check finds {missed} missing and {extra} undeclared')
    if any(b for b in report['breaks'] if ': beam or soffit: ' in b): fails.append(f"parts into a beam or soffit: {[b for b in report['breaks'] if ': beam or soffit: ' in b]}")
    west = specs['kitchen-west']
    parts, length = G.PARTS['tiered'](west, G.reference_ceiling(west))
    raised = [dict(p, z=(p['z'][0], 2.997)) if p['kind'] == 'carcass' and abs(p['z'][1] - 2.697) < 1e-6 else p for p in parts]      # the fridge cupboard up to the door line
    broken = G.house_rules(west, raised, length, G.reference_ceiling(west))[0]
    if not any(': beam or soffit: ' in b and b.endswith('(modules[0])') for b in broken): fails.append(f'a carcass up into beam Δ4 broke no rule naming its module: {broken}')
    given = json.load(open(os.path.join(ROOT, 'specs', 'ceiling_plans', 'kitchen.json')))['beams']
    modelled = json.load(open(os.path.join(FIX, 'archive', '_previews', 'rcp.json')))['beams']
    for beam in given:
        box = [v * 1e-3 for v in (beam['x'][0], beam['y'][0], beam['x'][1], beam['y'][1])]
        if not any(all(abs(m['b'][i] - v) < 1e-3 for i, v in zip((0, 1, 3, 4), box)) and abs(m['b'][2] - G.FINISHED_FLOOR['GF'] - beam['underside'] * 1e-3) < to_suit.LEVEL_TOLERANCE
                   for m in modelled):
            fails.append(f"{beam['name']} in the ceiling plan is not a beam in the model export at {beam['x']}, {beam['y']}, {beam['underside']}")
    lines = report['ceiling_plan']
    if not any('kitchen-east: carcass' in l and '120.0 deep' in l and '297.0 high' in l for l in lines): fails.append(f'the notch is not in the report: {lines}')
    return fails


def corner_cupboard_failures():
    """Mike, 12 Dec: the L-shaped corner cupboards. West: the west run's 300, the corner square and the north run's first 600;
    east: the east run's 520, the corner square and the north run's last 600. Each is one carcass, its legs meeting with no side
    between them, rendered with no board there; legs that do not meet break a rule; each corner door hinges away from the corner
    on a 165 degree hinge, in the hinge schedule."""
    sys.path.insert(0, os.path.join(ROOT, 'generators'))
    import copy, joinery_rows as G, render_fronts as RF
    rows, report = G.generate()
    fails = []
    want = {'kitchen-west + kitchen-north': 1.781, 'kitchen-east + kitchen-north': 5.139}
    named = {line.split(':')[0]: line for line in report['corner_cupboards']}
    if set(named) != set(want) or any('no side between the legs' not in v or '100 to 900 high' not in v for v in named.values()):
        fails.append(f"corner cupboards reported {report['corner_cupboards']}")
    for name, join in want.items():
        legs = [r for run in rows.values() for r in run if r.get('corner_cupboard') == name]
        if {r['run'] for r in legs} != set(name.split(' + ')): fails.append(f"{name}: legs on {sorted({r['run'] for r in legs})}"); continue
        for r in legs:
            out = next(f['out'] for f in rows[r['run']] if f['kind'] == 'front')
            boards = RF.carcass_panels(r, out)
            between = [b for b in boards if b[3] - b[0] < 0.02 + 1e-6 and min(abs(b[0] - join), abs(b[3] - join)) < 0.03 and b[4] - b[1] > 0.1]
            if between: fails.append(f"{name}: {r['run']}'s carcass at z {r['b'][2]} to {r['b'][5]} has a board between the legs: {between}")
    if G.corner_cupboard_breaks(rows): fails.append(f'corner cupboards break: {G.corner_cupboard_breaks(rows)}')
    apart = copy.deepcopy(rows)
    for r in apart['kitchen-north']:
        if 'open_side' in r: r['b'][0] += 0.01; r['b'][3] += 0.01
    if len(G.corner_cupboard_breaks(apart)) != 2: fails.append('legs 10 apart broke no rule at each corner')
    angles = sorted((line.split(':')[0], 'hinged ' + line.split('hinged ')[1]) for line in report['hinges'])
    sides = sorted([('kitchen-west', 'hinged left, 165° wide-angle hinge'), ('kitchen-north', 'hinged right, 165° wide-angle hinge'),
                    ('kitchen-north', 'hinged left, 165° wide-angle hinge'), ('kitchen-east', 'hinged right, 165° wide-angle hinge')])
    if angles != sides: fails.append(f"hinge schedule {report['hinges']}")
    specs = G.load_specs()
    west = next(s for s in specs if s['run'] == 'kitchen-west')
    west['modules'][3]['corner_cupboard']['module'] = 2
    try:
        G.with_corner_cupboards(specs)
        fails.append('a corner cupboard joined to a module in the middle of the north run was taken')
    except AssertionError:
        pass
    return fails


def merged_cupboard_failures():
    """Mike, 11 Dec: the wall units that run on past a corner end are one cupboard with the end module's, one carcass per tier
    reaching the 45 filler at the wall behind the next run, its doors divided evenly; two single doors side by side of one width
    hinge as a pair unless the spec hinges them."""
    sys.path.insert(0, os.path.join(ROOT, 'generators'))
    import joinery_rows as G
    rows = G.generate()[0]
    specs = {s['run']: s for s in G.load_specs()}
    fails = []
    north_wall = 7.695
    for run, spec in specs.items():
        if 'uppers_to_wall' not in spec: continue
        given = spec['uppers_to_wall']
        end_m = spec['modules'][-1 if spec['ends']['right'] == 'corner' else 0]
        width = (end_m['width'] + given['width']) / 1000
        rr = rows[run]
        merged = [c for c in rr if c['kind'] == 'carcass' and c['b'][2] > 1.3 and c['b'][4] > north_wall - 0.1]
        if not merged: fails.append(f'{run}: no cupboard runs on to the wall'); continue
        for c in merged:
            y0, y1, z0, z1 = c['b'][1], c['b'][4], c['b'][2], c['b'][5]
            if abs(y1 - (north_wall - 0.045)) > 1e-4 or abs(y1 - y0 - width) > 1e-4:
                fails.append(f'{run}: the cupboard at {z0:.3f} spans y {y0:.3f} to {y1:.3f}, not {width * 1000:g} to the filler at the wall')
            doors = [f for f in rr if f['kind'] == 'front' and f['b'][1] > y0 - 0.01 and f['b'][4] < y1 + 0.01 and f['b'][2] < z1 and f['b'][5] > z0]
            widths = {round(f['b'][4] - f['b'][1], 4) for f in doors}
            if len(doors) != given['fronts'] or len(widths) != 1: fails.append(f"{run}: the cupboard at {z0:.3f} has doors {sorted(round(f['b'][4] - f['b'][1], 4) for f in doors)}, not {given['fronts']} equal")
            if not any(f['kind'] == 'filler' and abs(f['b'][4] - north_wall) < 1e-4 and f['b'][2] <= z0 + 0.03 and f['b'][5] >= z1 - 0.01 for f in rr):
                fails.append(f'{run}: no filler closes the cupboard at {z0:.3f} to the wall')
    hall = sorted((f for f in rows['hall-cupboard'] if f['kind'] == 'front'), key=lambda f: f['b'][1])
    if [f['hinge'] for f in hall[:2]] != ['left', 'right']: fails.append(f"hall-cupboard: the first two 400 doors hinge {[f['hinge'] for f in hall[:2]]}, not as a pair")
    return fails


def drawer_box_failures():
    """Mike, 11 Dec: each drawer box is built from the Legrabox data, metal sides of the chosen box's side height, a 16 bottom,
    set in from the carcass sides by the runner clearance; under the rail its top stays below the channel, so it clears the
    profile when pulled out. Every drawer's box code and usable inside height are reported."""
    sys.path.insert(0, os.path.join(ROOT, 'generators'))
    import joinery_rows as G, render_fronts as RF
    rows, report = G.generate()
    data = G.drawer_boxes()
    railed = {s['run'] for s in G.load_specs() if s.get('handle') == 'rail'}
    fails, loose = [], set()
    overlap = lambda a, b: all(min(a[i + 3], b[i + 3]) - max(a[i], b[i]) > 1e-6 for i in range(3))
    for run, rr in rows.items():
        pieces = RF.split(run, rr)
        carcasses = [c for c in rr if c['kind'] == 'carcass']
        boards = [b for b, m in pieces['panels'] if m != RF.DRAWER_MATERIAL]
        for made in pieces['fronts']:
            f = made['row']
            if f.get('face') != 'drawers': continue
            if not any(RF.behind(f, c) for c in carcasses): loose.add(run); continue
            if 'box' not in f or not made['drawer']: fails.append(f"{run}: no drawer box behind the front at {f['b'][:3]}"); continue
            zs = [b for b, _ in made['drawer']]
            tall = round((max(b[5] for b in zs) - min(b[2] for b in zs)) * 1000, 1)
            if tall != data['side_height'][f['box']['box']]: fails.append(f"{run}: the {f['box']['box']} box behind the front at {f['b'][:3]} is {tall} high, not its side height")
            if run in railed and max(b[5] for b in zs) > f['b'][5] + 1e-6: fails.append(f"{run}: the box behind the front at {f['b'][:3]} reaches the channel over it")
            hit = [b for b in zs for c in boards if overlap(b, c)]
            if hit: fails.append(f"{run}: the box behind the front at {f['b'][:3]} runs into a carcass board")
    # The walk-in's drawers hang between oak uprights, with no carcass for the render to set a box in.
    if loose != {'walk-in-east'}: fails.append(f'drawers with no carcass behind them: {sorted(loose)}')
    missing = [d for d in report['drawers'] if ' inside)' not in d and 'no Blum' not in d]
    if missing: fails.append(f'drawers reported without their box and inside height: {missing[:2]}')
    return fails


def inner_drawer_failures():
    """Mike, 11 Dec: the three-drawer units are two equal drawers on the two-drawer line with an inner drawer behind the upper
    front. The inner drawer stays in the carcass when the front opens, the front's own box goes under it, and a front too low to
    take a box under its inner drawer breaks the drawer box rule."""
    sys.path.insert(0, os.path.join(ROOT, 'generators'))
    import joinery_rows as G, render_fronts as RF
    rows, report = G.generate()
    fails = []
    inner = {run: [r for r in rows[run] if 'inner_drawer' in r] for run in rows}
    count = {run: len(v) for run, v in inner.items() if v}
    if count != {'kitchen-east': 1, 'kitchen-island': 3}: fails.append(f'inner drawers {count}, not 1 east (the south 1 040) and 3 on the island')
    for run, fronts in inner.items():
        for f in fronts:
            z0, z1 = f['inner_drawer']['z']
            if abs(z1 - f['b'][5]) > 1e-4 or abs(z1 - z0 - 0.132) > 1e-4 or abs(f['b'][2] - 0.5) > 1e-4: fails.append(f"{run}: the inner drawer behind the front at {f['b'][:3]} is {[z0, z1]}")
    pieces = RF.split('kitchen-island', rows['kitchen-island'])
    for made in pieces['fronts']:
        f = made['row']
        if 'inner_drawer' not in f: continue
        z0 = f['inner_drawer']['z'][0]
        if not made['drawer'] or max(b[5] for b, _ in made['drawer']) > z0 + 1e-6: fails.append(f"kitchen-island: the drawer box behind the front at {f['b'][:3]} runs up into its inner drawer")
        fixed = [b for b, _ in pieces['panels'] if abs(b[2] - z0 - 0.03) < 1e-6 and abs(b[5] - b[2] - 0.016) < 1e-6 and b[1] >= f['b'][1] - 1e-6 and b[4] <= f['b'][4] + 1e-6]
        if not fixed: fails.append(f"kitchen-island: no inner drawer box in the carcass behind the front at {f['b'][:3]}")
    if not any('under an inner drawer Blum Legrabox M' in d for d in report['drawers']): fails.append('the drawer report does not list the inner drawers')
    real = G.drawer_boxes
    try:
        big = json.loads(json.dumps(real())); big['inner_drawer_box'] = 'F'
        G.drawer_boxes = lambda: big
        spec = next(s for s in G.load_specs() if s['run'] == 'kitchen-island')
        parts, length = G.PARTS['tiered'](spec, G.reference_ceiling(spec))
        if not any(rule == 'drawer box' and 'inner drawer F' in what for rule, what in G.rule_breaks(spec, parts, length, G.reference_ceiling(spec))):
            fails.append('a 370 front with an F inner drawer behind it, 85 left for its own box, broke no rule')
    finally:
        G.drawer_boxes = real
    if G.RENDER_MATERIAL['matt black'] != 'Matt Black' or G.MADE_MATERIALS.get('Matt Black', {}).get('roughness') != 0.6:
        fails.append('the rail and vent linings are not a matt black of roughness 0.6 the builder makes')
    return fails


def vent_panel_failures():
    """Mike's vent panel over the fridge, 11 Dec: a fixed panel in the finish of the doors over it (oak, 12 Dec), flush with them, over the housing's
    width, with an equal gap under it (25, Mike 11 Dec) (from the fridge's top in the appliance data) and over it (to the cupboard at the west
    top line); nothing behind it, no plinth across the housing. A taller fridge moves the panel, not the gaps; anything built
    behind it breaks a rule; unequal gaps and too little open area are reported."""
    sys.path.insert(0, os.path.join(ROOT, 'generators'))
    import joinery_rows as G
    specs = {s['run']: s for s in G.load_specs()}
    spec = specs['kitchen-west']
    fails = []
    near = lambda a, b: abs(a - b) < 1e-4

    def built(spec):
        parts, length = G.PARTS[spec['type']](spec, G.reference_ceiling(spec))
        return G.rows_from(spec, parts), parts, length

    spec_of, p_part = {}, {}

    def check(rows, fridge_top, label):
        housing = next(r for r in rows if r['kind'] == 'opening' and r['b'][1] < 4.1)
        panel = [r for r in rows if r['kind'] == 'front' and r.get('face') == 'fixed' and r['b'][1] < 4.1]
        if len(panel) != 1: return [f'{label}: {len(panel)} vent panels over the fridge']
        p = panel[0]
        doors = [r for r in rows if r['kind'] == 'front' and r['b'][1] < 4.9 and r['b'][2] > p['b'][5]]
        above = min(c['b'][2] for c in rows if c['kind'] == 'carcass' and c['b'][1] < 4.9 and c['b'][2] >= p['b'][5])
        out = []
        if not near(housing['b'][5], fridge_top): out.append(f"{label}: the housing stops at {housing['b'][5]}, not the fridge top {fridge_top}")
        if not near(p['b'][2] - housing['b'][5], 0.025) or not near(above - p['b'][5], 0.025):
            out.append(f"{label}: gaps {round((p['b'][2] - housing['b'][5]) * 1000, 1)} under and {round((above - p['b'][5]) * 1000, 1)} over the panel, not 25 and 25")
        lower = [r for r in rows if r.get('shadow_gap') and near(r['shadow_gap'][1], p['b'][2])]
        if any(r['m'] != 'Matt Black' for r in lower) or not any(near(r['b'][5], p['b'][2]) and near(r['b'][5] - r['b'][2], 0.002) for r in lower):
            out.append(f"{label}: the lower gap is {[(r['b'], r['m']) for r in lower]}, not open and lined black on the panel's bottom edge")
        if not near(above, 2.1): out.append(f'{label}: the cupboard over the panel starts at {above}, not the west top line, 2.1')
        if not doors or not near(p['b'][3], max(d['b'][3] for d in doors)) or not near(p['b'][0], min(d['b'][0] for d in doors)): out.append(f'{label}: the panel is not flush with the doors over it')
        if not doors or not near(p['b'][1], min(d['b'][1] for d in doors)) or not near(p['b'][4], max(d['b'][4] for d in doors)): out.append(f"{label}: the panel spans {p['b'][1]} to {p['b'][4]}, not the housing's width, as the doors over it")
        if not doors or {d['m'] for d in doors} != {p['m']}: out.append(f"{label}: the panel is {p['m']}, not in the finish of the doors over it")
        skin = lambda r: r['m'] == 'Matt Black' and min(r['b'][i + 3] - r['b'][i] for i in range(3)) < 0.0021
        space = G.rows_from(spec_of[label], [dict(kind='space', name='space', finish='shadow', **p_part[label]['space_behind'])])[0]['b']
        behind = [r for r in rows if not skin(r) and all(min(r['b'][i + 3], space[i + 3]) - max(r['b'][i], space[i]) > 0.0021 for i in range(3))]
        if behind: out.append(f"{label}: {len(behind)} parts in the space behind the panel, e.g. {behind[0]['kind']} {behind[0]['b']}")
        if any(r['kind'] == 'plinth' and r['b'][1] < 4.9 - 1e-6 for r in rows): out.append(f'{label}: a plinth across the fridge housing')
        return out
    rows, parts, _ = built(spec)
    spec_of['kitchen-west'], p_part['kitchen-west'] = spec, next(p for p in parts if 'space_behind' in p)
    fails += check(rows, 1.898, 'kitchen-west')
    housing = next(r for r in rows if r['kind'] == 'opening' and r['b'][1] < 4.1)
    x0, y0, y1, top = housing['b'][0], housing['b'][1], housing['b'][4], 2.1
    lined = [r for r in rows if r['m'] == 'Matt Black' and r['b'][1] < y1 + 0.01]
    faces = {'the cupboard\'s underside to full depth': lambda r: abs(r['b'][5] - top) < 1e-4 and r['b'][0] <= x0 + 1e-4 and r['b'][3] >= 1.8 - 1e-4,
             'the wall behind, from the fridge top up': lambda r: abs(r['b'][0] - x0) < 1e-4 and r['b'][3] - r['b'][0] < 0.003 and r['b'][2] <= 1.898 + 1e-4 and r['b'][5] >= top - 0.0021,
             'the housing\'s south side': lambda r: abs(r['b'][1] - y0) < 1e-4 and r['b'][4] - r['b'][1] < 0.003 and r['b'][2] <= 1.898 + 1e-4 and r['b'][0] <= x0 + 1e-4,
             'the housing\'s north side': lambda r: abs(r['b'][4] - y1) < 1e-4 and r['b'][4] - r['b'][1] < 0.003 and r['b'][2] <= 1.898 + 1e-4 and r['b'][0] <= x0 + 1e-4}
    for what, test in faces.items():
        if not any(test(r) for r in lined): fails.append(f'kitchen-west: {what} is not lined black: the gaps look onto it')
    cleats = [p for p in parts if p.get('cleat')]
    if len(cleats) != 2 or any(G.RENDER_MATERIAL[p['finish']] != 'Matt Black' for p in cleats): fails.append(f"kitchen-west: the cleats are {[p['finish'] for p in cleats]}, not matt black: the gaps look onto them")
    if G.vent_space_breaks(parts): fails.append(f'kitchen-west: {G.vent_space_breaks(parts)}')
    real = G.appliances
    try:
        taller = json.loads(json.dumps(real()))
        taller['fridge-freezer']['height'] = 1950
        G.appliances = lambda: taller
        rows_t, parts_t, _ = built(spec)
        spec_of['a 1 950 fridge'], p_part['a 1 950 fridge'] = spec, next(p for p in parts_t if 'space_behind' in p)
        fails += check(rows_t, 1.95, 'a 1 950 fridge')
    finally:
        G.appliances = real
    shelf = dict(kind='carcass', name='shelf', finish='white carcass board', u=(0.1, 0.8), d=(0.1, 0.6), z=(2.0, 2.018))
    if not any(rule == 'vent space' for rule, _ in G.vent_space_breaks(parts + [shelf])): fails.append('a shelf behind the vent panel broke no rule')
    uneven = json.loads(json.dumps(spec))
    uneven['modules'][0]['units'][1]['gap'] = [20, 25]
    if not any('gaps differ' in w for w in G.run_warnings(uneven, built(uneven)[1])): fails.append('unequal vent gaps were not reported')
    if G.run_warnings(spec, parts): fails.append(f'kitchen-west: {G.run_warnings(spec, parts)}')
    tight = json.loads(json.dumps(spec))
    tight['modules'][0]['units'][1]['gap'] = 20
    warned = G.run_warnings(tight, built(tight)[1])
    if not any('176 cm2' in w for w in warned): fails.append(f'an 880 x 20 upper gap, 176 cm2, was not reported under 200: {warned}')
    return fails


def kitchen_lines_failures():
    """Every kitchen run takes its heights from named lines, so that the runs line up: no unit, shelf or opening gives a height
    of its own. The fitted runs share the kitchen lines; the island may take lines of its own (Mike: three equal drawers is
    being considered there), without touching the runs."""
    sys.path.insert(0, os.path.join(ROOT, 'generators'))
    import joinery_rows as G
    fails = []
    for spec in G.load_specs():
        if spec['room'] != 'Kitchen': continue
        if 'lines' not in spec or spec['lines'] != 'kitchen' and not spec.get('freestanding'):
            fails.append(f"{spec['run']} does not read the kitchen lines"); continue
        heights = set(G.lines_of(spec)) | {'door top', 'appliance top'}     # a vent panel starts on its appliance's top, from the appliance data
        given = [u[k] for m in spec['modules'] for u in m['units'] for k in ('bottom', 'top')]
        given += [c[k] for c in spec.get('corner_shelves', []) for k in ('bottom', 'top')]
        fails += [f"{spec['run']} gives a height of {v!r}, not one of the kitchen lines" for v in given if v not in heights]
        if spec.get('openings'): fails.append(f"{spec['run']} places openings by number: give them as appliance units")
    return fails


def undrawn_runs(rows):
    """Runs that have rows but that no joinery sheet lists as its own."""
    sheets = json.load(open(os.path.join(SHEETS, 'joinery_sheets.json')))['sheets']
    drawn = {run for sh in sheets for run in sh['runs']}
    return sorted({r['run'] for r in rows} - drawn)


def build_plans(dst):
    o = os.path.join(dst, 'plans'); os.makedirs(o, exist_ok=True)
    _, text = run_sheets('plans', ['build_sheets2.py', o], dst)
    imgs = {}
    for f in ('A-101 Ground floor plan.png', 'A-102 First floor plan.png'):
        n = f.split(' ')[0] + '.png'; shrink(os.path.join(o, f), os.path.join(dst, n)); imgs[n] = os.path.join(dst, n)
    return imgs, {'text': text}


def build_ceiling(dst):
    o = os.path.join(dst, 'ceiling'); os.makedirs(o, exist_ok=True)
    _, text = run_sheets('ceiling', ['rcp_sheets.py', o], dst)
    pdf = [f for f in os.listdir(o) if f.endswith('.pdf')][0]
    return {n: os.path.join(dst, n) for n in pdf_pages(os.path.join(o, pdf), IMAGE_PREFIX['ceiling'], dst)}, {'text': text}


def build_elevations(dst):
    o = os.path.join(dst, 'elevations'); os.makedirs(o, exist_ok=True)
    pdf = os.path.join(o, 'Elevations.pdf')
    _, text = run_sheets('elevations', ['elev_sheets.py', os.path.join(FIX, 'V4 Site', 'Contractor set'), pdf], dst)
    return {n: os.path.join(dst, n) for n in pdf_pages(pdf, IMAGE_PREFIX['elevations'], dst)}, {'text': text}


PARTS = {'joinery': build_joinery, 'plans': build_plans, 'ceiling': build_ceiling, 'elevations': build_elevations}


def max_move(row, other):
    return max(abs(x - y) for x, y in zip(row['b'], other['b']))


def compare_rows(golden, current):
    """Per run: every golden box has its own current box of the same kind, every coordinate within TOL_ROW."""
    errs = []
    for g in sorted(set(golden) | set(current)):
        a, b = golden.get(g), current.get(g)
        if a is None or b is None:
            errs.append(f'run {g}: {"missing" if b is None else "new"}'); continue
        if len(a) != len(b):
            errs.append(f'run {g}: {len(a)} rows expected, {len(b)} now'); continue
        unused = list(b)
        for r in a:
            box = f'run {g}: {r.get("kind")} {r["b"]} ({r["o"]})'
            nearest = min((c for c in unused if c.get('kind') == r.get('kind')), key=lambda c: max_move(r, c), default=None)
            if nearest is None:
                errs.append(f'{box} has no box of that kind left'); break
            moved = max_move(r, nearest)
            if moved > TOL_ROW + FLOAT_NOISE:
                errs.append(f'{box} -> nearest {nearest["b"]} (max move {moved * 1000:.1f} mm)'); break
            unused.remove(nearest)
    return errs


def compare_summaries(golden, current):
    errs = []
    for k in sorted(set(golden) | set(current)):
        a, b = golden.get(k), current.get(k)
        if a is None or b is None or set(a) != set(b):
            errs.append(f'{k}: {a} -> {b}'); continue
        moved = [f for f in a if (abs(a[f] - b[f]) > TOL_ROW + FLOAT_NOISE if isinstance(a[f], float) and isinstance(b[f], float) else a[f] != b[f])]
        if moved: errs.append(f'{k}: ' + ', '.join(f'{f} {a[f]} -> {b[f]}' for f in moved))
    return errs


def compare_text(golden, current):
    """Per page: the same strings at the same size and rotation, each within TOL_TEXT of where it was."""
    if not current: return ['the text hook recorded no pages']
    if len(golden) != len(current): return [f'{len(golden)} pages expected, {len(current)} now']
    errs = []
    for i, (a, b) in enumerate(zip(golden, current)):
        page = a['sheet'] or f'page {i + 1}'
        if a['sheet'] != b['sheet']: errs.append(f'{page}: sheet is now {b["sheet"]}')
        unused = list(b['texts'])
        page_errs = []
        for t in a['texts']:
            same = [c for c in unused if (c['s'], c['size'], c['rot']) == (t['s'], t['size'], t['rot'])]
            nearest = min(same, key=lambda c: text_move(t, c), default=None)
            if nearest is None:
                page_errs.append(f'{page}: missing {t["s"]!r}'); continue
            unused.remove(nearest)
            if text_move(t, nearest) > TOL_TEXT:
                page_errs.append(f'{page}: {t["s"]!r} moved {text_move(t, nearest):.1f} mm')
        page_errs += [f'{page}: new {c["s"]!r}' for c in unused]
        errs += page_errs[:MAX_TEXT_ERRORS]
        if len(page_errs) > MAX_TEXT_ERRORS: errs.append(f'{page}: and {len(page_errs) - MAX_TEXT_ERRORS} more')
    return errs


def text_move(text, other):
    return max(abs(text['x'] - other['x']), abs(text['y'] - other['y']))


def compare_image(gold, cur, diff_dir):
    a = np.asarray(Image.open(gold).convert('RGB')).astype(int)
    b = np.asarray(Image.open(cur).convert('RGB')).astype(int)
    if a.shape != b.shape:
        return f'size {a.shape[1]}x{a.shape[0]} -> {b.shape[1]}x{b.shape[0]}'
    changed = (np.abs(a - b).max(axis=2) > PIX_LEVEL)
    share = changed.mean()
    if share > PIX_SHARE:
        vis = (b * 0.35 + 165).astype(np.uint8); vis[changed] = (230, 0, 0)
        Image.fromarray(vis).save(os.path.join(diff_dir, os.path.basename(cur)))
        return f'{share * 100:.2f}% of pixels changed'
    return None


def render_env():
    """What turns a sheet into pixels: matplotlib and FreeType draw the text, pymupdf rasterises the PDFs, Pillow resizes the PNGs."""
    import matplotlib, matplotlib.ft2font as ft
    from importlib.metadata import version
    # Hinting is set by sheets/house_font.py, which only the sheet scripts import.
    hinting = run(['-c', "import house_font, matplotlib; print(matplotlib.rcParams['text.hinting'])"]).strip()
    return {'matplotlib': matplotlib.__version__, 'freetype': ft.__freetype_version__, 'hinting': hinting,
            'pymupdf': version('pymupdf'), 'pillow': version('pillow')}


def env_warning(gold_env, here_env, parts):
    """Golden images only match on the versions and settings that made them."""
    differs = {}
    for p in parts:
        for lib, here in here_env.items():
            made_with = gold_env.get(p, {}).get(lib)
            if here != made_with:
                differs.setdefault(f'{lib} {made_with} (here {here})', []).append(p)
    if not differs: return None
    return ('Golden images were made with other versions: ' + '; '.join(f'{d} for {", ".join(ps)}' for d, ps in differs.items()) +
            '. Text renders differently, so image checks will fail on lettering alone. Install the pinned versions '
            '(pip install -r requirements.txt), or run --update once on an unchanged checkout to make golden images for this machine. '
            'The joinery row, summary and text checks are unaffected.')


def stale(folder, produced, prefix=''):
    """Golden files with this prefix that the run no longer produces."""
    return sorted(f for f in os.listdir(folder) if f.startswith(prefix) and f not in produced)


def remove_stale(folder, produced, prefix=''):
    for f in stale(folder, produced, prefix): os.remove(os.path.join(folder, f))


def text_file(part):
    return os.path.join(GOLD, 'text', f'{part}.json')


def golden_rows():
    gj = os.path.join(GOLD, 'joinery_rows')
    return {f[:-5]: json.load(open(os.path.join(gj, f))) for f in os.listdir(gj) if f.endswith('.json')}


def update_golden(part, imgs, data):
    gimg = os.path.join(GOLD, 'images'); os.makedirs(gimg, exist_ok=True)
    for n, path in imgs.items(): shutil.copy(path, os.path.join(gimg, n))
    remove_stale(gimg, set(imgs), IMAGE_PREFIX[part])
    os.makedirs(os.path.join(GOLD, 'text'), exist_ok=True)
    json.dump(data['text'], open(text_file(part), 'w'), indent=1, ensure_ascii=False)
    if data.get('rows') is not None:
        gj = os.path.join(GOLD, 'joinery_rows'); os.makedirs(gj, exist_ok=True)
        files = {run + '.json': rows for run, rows in data['rows'].items()}
        for f, rows in files.items(): json.dump(rows, open(os.path.join(gj, f), 'w'), indent=1)
        remove_stale(gj, set(files))
        json.dump(data['summary'], open(os.path.join(GOLD, 'joinery_summary.json'), 'w'), indent=1, sort_keys=True)


def check(part, imgs, data, diff_dir):
    fails = []
    gimg = os.path.join(GOLD, 'images')
    for n, path in imgs.items():
        g = os.path.join(gimg, n)
        msg = 'no golden image' if not os.path.exists(g) else compare_image(g, path, diff_dir)
        if msg: fails.append(f'{part} {n}: {msg}')
    fails += [f'{part} {n}: sheet no longer produced' for n in stale(gimg, imgs, IMAGE_PREFIX[part])]
    golden_text = json.load(open(text_file(part))) if os.path.exists(text_file(part)) else []
    fails += [f'{part} text: {e}' for e in (compare_text(golden_text, data['text']) if golden_text else ['no golden text'])]
    if data.get('rows') is not None:
        fails += [f'joinery rows: {e}' for e in compare_rows(golden_rows(), data['rows'])]
        gs = json.load(open(os.path.join(GOLD, 'joinery_summary.json')))
        fails += [f'joinery summary {e}' for e in compare_summaries(gs, data['summary'])]
        fails += [f'joinery run {run}: has rows but no sheet draws it' for run in data['undrawn']]
        fails += [f'{path} names {MODEL_ASSUMPTIONS} or {RENDER_CEILINGS}: only the Blender builder may read them' for path in model_assumption_readers()]
        fails += [f'{path} names {SOFFIT}: only the Blender builder may read the recorded soffits' for path in soffit_readers()]
        fails += [f'to-suit logic, {e}' for e in to_suit_failures()]
        fails += [f'door-top rule, {e}' for e in ceiling_rule_failures()]
        fails += [f'kitchen lines: {e}' for e in kitchen_lines_failures()]
        fails += [f'kitchen wall units: {e}' for e in kitchen_upper_failures()]
        fails += [f'handle rail: {e}' for e in handle_rail_failures()]
        fails += [f'tall unit rail: {e}' for e in tall_unit_rail_failures()]
        fails += [f'hob choice: {e}' for e in hob_choice_failures()]
        fails += [f'east depths: {e}' for e in east_depth_failures()]
        fails += [f'ceiling plan: {e}' for e in ceiling_plan_failures()]
        fails += [f'corner cupboard: {e}' for e in corner_cupboard_failures()]
        fails += [f'vent panel: {e}' for e in vent_panel_failures()]
        fails += [f'inner drawers: {e}' for e in inner_drawer_failures()]
        fails += [f'drawer boxes: {e}' for e in drawer_box_failures()]
        fails += [f'merged cupboards: {e}' for e in merged_cupboard_failures()]
        fails += [f'carcass finish: {e}' for e in carcass_finish_failures()]
        fails += [f'covered end: {e}' for e in covered_end_failures()]
        fails += [f'free end: {e}' for e in free_end_failures()]
        fails += [f'hinges: {e}' for e in hinge_failures()]
        fails += [f'render fronts: {e}' for e in render_front_failures()]
        fails += [f'stone printed on a joinery sheet, {e}' for e in words_not_on_joinery_sheets(data['text'])]
        fails += [f'joinery spec {e} (run generators/joinery_rows.py to rewrite the rows)' for e in data['generator']['differences']]
        fails += [f'joinery house rule broken: {e}' for e in data['generator']['breaks']]
        fails += [f'joinery {e}' for e in data['generator']['unused_exceptions']]
    return fails


def main():
    args = sys.argv[1:]
    unknown = [a for a in args if a != '--update' and a not in PARTS]
    if unknown:
        sys.exit(f'Unknown argument: {" ".join(unknown)}. Parts are {", ".join(PARTS)}; the option is --update. Nothing was run.')
    update = '--update' in args
    parts = [a for a in args if a in PARTS] or list(PARTS)
    meta_path = os.path.join(GOLD, 'meta.json')
    here_env = render_env()
    gold_env = json.load(open(meta_path)) if os.path.exists(meta_path) else {}
    env_note = None if update else env_warning(gold_env, here_env, parts)
    if env_note: print('WARNING: ' + env_note + '\n')
    if os.path.exists(OUT): shutil.rmtree(OUT)
    cur_dir, diff_dir = os.path.join(OUT, 'current'), os.path.join(OUT, 'diff')
    os.makedirs(cur_dir); os.makedirs(diff_dir)
    fails = []
    for p in parts:
        imgs, data = PARTS[p](cur_dir)
        if update:
            update_golden(p, imgs, data)
            gold_env[p] = here_env
            json.dump(gold_env, open(meta_path, 'w'), indent=1)
            print(f'{p}: golden updated ({len(imgs)} images)'); continue
        fails += check(p, imgs, data, diff_dir)
        print(f'{p}: checked {len(imgs)} images')
    if update: return
    if fails:
        print('\nFAIL'); [print('  ' + f) for f in fails]
        print(f'\nDiff images (changed pixels in red): {diff_dir}')
        if env_note:
            print('\nNote: ' + env_note)
        sys.exit(1)
    print('\nAll tests passed.')


if __name__ == '__main__':
    main()
