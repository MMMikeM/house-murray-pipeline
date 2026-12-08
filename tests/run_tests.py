"""Regression tests for the drawing scripts in sheets/.

Rebuilds every sheet from the frozen inputs in tests/fixtures and compares the result with tests/golden:
  - joinery rows per group (the boxes the joinery sheets draw), within 1 mm
  - joinery sheet summaries (overall width, depth, height, row and front counts per sheet)
  - every sheet as an image: J-01..J-18, A-101, A-102, the ceiling plans and the elevations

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
DPI = 60                 # raster resolution for PDF pages
TOL_ROW = 0.001          # metres, per box coordinate
PIX_LEVEL = 24           # a pixel counts as changed when any channel moves more than this (0-255)
PIX_SHARE = 0.002        # an image fails when more than this share of its pixels changed

env = dict(os.environ, HOUSE_RENDERS=FIX, MPLBACKEND='Agg', PYTHONHASHSEED='0')


def run(args):
    p = subprocess.run([sys.executable, *args], cwd=SHEETS, env=env, capture_output=True, text=True)
    if p.returncode:
        raise SystemExit(f'FAILED: {" ".join(args)}\n{p.stdout[-2000:]}\n{p.stderr[-4000:]}')
    return p.stdout


def pdf_pages(pdf, prefix, dst):
    import pymupdf
    doc = pymupdf.open(pdf)
    names = []
    for i, page in enumerate(doc):
        n = f'{prefix}-p{i + 1}.png'
        page.get_pixmap(dpi=DPI).save(os.path.join(dst, n)); names.append(n)
    return names


def shrink(src, dst, width=1200):
    im = Image.open(src).convert('RGB')
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    im.save(dst)


# ---------------------------------------------------------------- builders: each returns {name: path} of images, plus data
def build_joinery(dst):
    o = os.path.join(dst, 'joinery'); os.makedirs(o, exist_ok=True)
    log = run(['joinery_sheets.py', o])
    summary = {}
    for ln in log.splitlines():
        ln = ln.strip()
        if ln.startswith('{') and "'no'" in ln:
            d = ast.literal_eval(ln); summary[d['no']] = d
    imgs = {}
    for f in sorted(os.listdir(o)):
        if f.startswith('J-') and f.endswith('.png'):
            shrink(os.path.join(o, f), os.path.join(dst, f)); imgs[f] = os.path.join(dst, f)
    rows = json.load(open(os.path.join(SHEETS, 'joinery_patched.json')))
    return imgs, {'summary': summary, 'rows': rows}


def build_plans(dst):
    o = os.path.join(dst, 'plans'); os.makedirs(o, exist_ok=True)
    run(['build_sheets2.py', o])
    imgs = {}
    for f in ('A-101 Ground floor plan.png', 'A-102 First floor plan.png'):
        n = f.split(' ')[0] + '.png'; shrink(os.path.join(o, f), os.path.join(dst, n)); imgs[n] = os.path.join(dst, n)
    return imgs, {}


def build_ceiling(dst):
    o = os.path.join(dst, 'ceiling'); os.makedirs(o, exist_ok=True)
    run(['rcp_sheets.py', o])
    pdf = [f for f in os.listdir(o) if f.endswith('.pdf')][0]
    return {n: os.path.join(dst, n) for n in pdf_pages(os.path.join(o, pdf), 'RCP', dst)}, {}


def build_elevations(dst):
    o = os.path.join(dst, 'elevations'); os.makedirs(o, exist_ok=True)
    pdf = os.path.join(o, 'Elevations.pdf')
    run(['elev_sheets.py', os.path.join(FIX, 'V4 Site', 'Contractor set'), pdf])
    return {n: os.path.join(dst, n) for n in pdf_pages(pdf, 'ELEV', dst)}, {}


PARTS = {'joinery': build_joinery, 'plans': build_plans, 'ceiling': build_ceiling, 'elevations': build_elevations}


# ---------------------------------------------------------------- comparisons
def compare_rows(golden, current):
    """Per group: same rows (matched by object name and order), every coordinate within TOL_ROW."""
    errs = []
    for g in sorted(set(golden) | set(current)):
        a, b = golden.get(g), current.get(g)
        if a is None or b is None:
            errs.append(f'group {g}: {"missing" if b is None else "new"}'); continue
        ka = sorted((r['o'], [round(x, 4) for x in r['b']], r['m']) for r in a)
        kb = sorted((r['o'], [round(x, 4) for x in r['b']], r['m']) for r in b)
        if len(ka) != len(kb):
            errs.append(f'group {g}: {len(ka)} rows expected, {len(kb)} now'); continue
        for (oa, ba, ma), (ob, bb, mb) in zip(ka, kb):
            d = max(abs(x - y) for x, y in zip(ba, bb))
            if oa != ob or ma != mb or d > TOL_ROW:
                errs.append(f'group {g}: {oa} {ba} {ma} -> {ob} {bb} {mb} (max move {d * 1000:.1f} mm)'); break
    return errs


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
    """Text rasterising differs between matplotlib/FreeType builds, so golden images only match on the same versions."""
    import matplotlib, matplotlib.ft2font as ft
    return {'matplotlib': matplotlib.__version__, 'freetype': ft.__freetype_version__}


def main():
    update = '--update' in sys.argv
    meta_path = os.path.join(GOLD, 'meta.json')
    here_env = render_env()
    gold_env = json.load(open(meta_path)) if os.path.exists(meta_path) else None
    env_note = None
    if not update and gold_env and gold_env != here_env:
        env_note = (f'Golden images were made with matplotlib {gold_env["matplotlib"]} / FreeType {gold_env["freetype"]}; '
                    f'this machine has {here_env["matplotlib"]} / {here_env["freetype"]}. Text renders differently, so image checks '
                    'will fail on lettering alone. Install the same matplotlib (pip install -r requirements.txt), or run --update once '
                    'on an unchanged checkout to make golden images for this machine. The joinery box and summary checks are unaffected.')
        print('WARNING: ' + env_note + '\n')
    parts = [a for a in sys.argv[1:] if a in PARTS] or list(PARTS)
    if os.path.exists(OUT): shutil.rmtree(OUT)
    cur_dir, diff_dir = os.path.join(OUT, 'current'), os.path.join(OUT, 'diff')
    os.makedirs(cur_dir); os.makedirs(diff_dir)
    fails = []
    for p in parts:
        imgs, data = PARTS[p](cur_dir)
        gimg = os.path.join(GOLD, 'images'); os.makedirs(gimg, exist_ok=True)
        if update:
            for n, path in imgs.items(): shutil.copy(path, os.path.join(gimg, n))
            if data.get('rows') is not None:
                gj = os.path.join(GOLD, 'joinery_rows'); os.makedirs(gj, exist_ok=True)
                for g, rows in data['rows'].items():
                    json.dump(rows, open(os.path.join(gj, g.replace(' ', '_') + '.json'), 'w'), indent=1)
                json.dump(data['summary'], open(os.path.join(GOLD, 'joinery_summary.json'), 'w'), indent=1, sort_keys=True)
            print(f'{p}: golden updated ({len(imgs)} images)'); continue
        # images
        for n, path in imgs.items():
            g = os.path.join(gimg, n)
            msg = 'no golden image' if not os.path.exists(g) else compare_image(g, path, diff_dir)
            if msg: fails.append(f'{p} {n}: {msg}')
        extra = set(os.listdir(gimg)) - set(imgs) if p != 'joinery' else {f for f in os.listdir(gimg) if f.startswith('J-')} - set(imgs)
        if p in ('ceiling', 'elevations'):
            pre = 'RCP' if p == 'ceiling' else 'ELEV'
            extra = {f for f in os.listdir(gimg) if f.startswith(pre)} - set(imgs)
        elif p == 'plans':
            extra = {f for f in os.listdir(gimg) if f.startswith('A-')} - set(imgs)
        fails += [f'{p} {n}: sheet no longer produced' for n in sorted(extra)]
        # joinery data
        if data.get('rows') is not None:
            gj = os.path.join(GOLD, 'joinery_rows')
            golden = {f[:-5].replace('_', ' '): json.load(open(os.path.join(gj, f))) for f in os.listdir(gj)}
            fails += [f'joinery rows: {e}' for e in compare_rows(golden, data['rows'])]
            gs = json.load(open(os.path.join(GOLD, 'joinery_summary.json')))
            for k in sorted(set(gs) | set(data['summary'])):
                a, b = gs.get(k), data['summary'].get(k)
                if a != b: fails.append(f'joinery summary {k}: {a} -> {b}')
        print(f'{p}: checked {len(imgs)} images')
    if update:
        json.dump(here_env, open(meta_path, 'w'), indent=1)
        return
    if fails:
        print('\nFAIL'); [print('  ' + f) for f in fails]
        print(f'\nDiff images (changed pixels in red): {diff_dir}')
        if env_note:
            print('\nNote: ' + env_note)
        sys.exit(1)
    print('\nAll tests passed.')


if __name__ == '__main__':
    main()
