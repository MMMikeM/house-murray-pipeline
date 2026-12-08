"""Joinery design-intent sheets from mesh-island boxes (joinery.json exported from Blender).
usage: python3 joinery_sheets.py outdir
"""
import json, sys, os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import house_font  # noqa: F401  pins Inter
from matplotlib.patches import Rectangle
from matplotlib.backends.backend_pdf import PdfPages

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'joinery_patched.json')
DATE = '07.12.2026'
FFL = {0: 0.0, 1: 3.312}

COL = {
    'Matt White Joinery': '#ffffff', 'White Matt Carcass': '#f3f3f1', 'Render White': '#ececec',
    'Oak': '#dcbd8f', 'Oak Furniture HQ': '#dcbd8f',
    'Calacatta Marble': '#dfe3e6', 'Gap Shadow': '#8c8c8c', 'Black Glass': '#2b2b2b',
    'Appliance Steel': '#a9adb1', 'Brushed Steel': '#a9adb1', 'Black Steel': '#2b2b2b',
    'Sink Composite Black': '#2b2b2b', 'Mirror': '#cfe4ee', 'Glass': '#e4f0f4',
    'LED Diffuser Opal': '#ffe9a6', 'LED Diffuser Opal Low': '#ffe9a6', 'LED Strip Opal': '#ffe9a6', 'KL Ceiling Matte': '#ececec',
}
LEGEND = [('#ffffff', 'Matt white fronts / panels'), ('#dcbd8f', 'Oak'), ('#dfe3e6', 'Stone worktop / upstand'),
          ('#8c8c8c', 'Recess, shadow gap or open niche'), ('#2b2b2b', 'Recessed plinth, black appliance or sink'),
          ('#a9adb1', 'Steel'), ('#cfe4ee', 'Mirror'), ('#ffe9a6', 'LED strip')]

# view dir = the way you face. h = horizontal on the sheet, d = depth (larger = further away)
PROJ = {
    'N': (lambda b: (b[0], b[3]), lambda b: (b[1], b[4])),
    'S': (lambda b: (-b[3], -b[0]), lambda b: (-b[4], -b[1])),
    'W': (lambda b: (b[1], b[4]), lambda b: (-b[3], -b[0])),
    'E': (lambda b: (-b[4], -b[1]), lambda b: (b[0], b[3])),
}
FREESTANDING = {'J-04'}
NOCHAIN = {'J-10', 'J-15', 'J-16'}
CUTS = {}
SKIP = {'J-10': ('V4 WC Shelf',), 'J-01': ('KL Ceiling',), 'J-02': ('KL Ceiling',), 'J-03': ('KL Ceiling',), 'J-04': ('KL Ceiling',)}
FACING = {'N': 'north', 'S': 'south', 'W': 'west', 'E': 'east'}


def box(xmin=-99, xmax=99, ymin=-99, ymax=99, zmin=-99, zmax=99):
    lo, hi = (xmin, ymin, zmin), (xmax, ymax, zmax)

    def clip(b):
        c = [max(b[i], lo[i]) for i in range(3)] + [min(b[i + 3], hi[i]) for i in range(3)]
        return c if all(c[i + 3] - c[i] > 2e-3 or (b[i + 3] - b[i] <= 2e-3 and lo[i] <= b[i] <= hi[i]) for i in range(3)) else None
    return clip


# (sheet no, title, groups, view, filter, storey, notes)
VIEWS = [
    ('J-01', 'Kitchen: west run with oven tower and pantry tall', ['Kitchen', 'Mudroom'], 'W', box(xmin=1.2, xmax=1.83, ymin=3.85, ymax=7.094), 0,
     ['Black panel in the tall unit = built-in oven position.', 'Steel strip under the oak wall units = integrated extractor, 900 wide, over the hob.'], [(0.92, 1.36, 'OVEN'), (0.3, 1.36, 'microwave\nbehind door'), (2.29, 1.0, 'HOB below, extractor above')], [(2.29, 0.3, 'hob cut-out 830 x 510')]),
    ('J-02', 'Kitchen: north run under the window', ['Kitchen'], 'N', box(ymin=7.075, xmin=1.2, xmax=5.72), 0,
     ['Window sits between the upstand and the wall units.', 'Sink cut-out 760 x 450 in the worktop, centred on the two 450 doors.'], [(0.29, 0.48, 'west run\nsee J-01'), (4.23, 0.48, 'east run\nsee J-03'), (0.29, 2.34, 'west run\nsee J-01'), (4.23, 2.34, 'east run\nsee J-03'), (2.26, 1.52, 'WINDOW')], [(2.26, 0.27, 'sink 760 x 450')]),
    ('J-03', 'Kitchen: east run with fridge housing', ['Kitchen'], 'E', box(xmin=5.09, xmax=5.73, ymin=4.45, ymax=7.094), 0,
     ['Open void between the two full-height panels = fridge-freezer space, 900 clear.'], [(1.585, 1.3, 'FRIDGE-FREEZER\nspace, 900 clear')], [(1.585, 0.3, 'fridge-freezer')]),
    ('J-04', 'Kitchen island', ['Kitchen'], 'W', box(xmin=2.9, xmax=4.01, ymin=4.44, ymax=5.98, zmax=1.0), 0,
     ['Drawer fronts both long sides (same on the far side).', 'Kickplate runs tight between the two stone ends, set back 100 from the drawer fronts on the long sides.', 'Stone waterfall ends and top.']),
    ('J-05', 'Mudroom bench and coat niche', ['Mudroom'], 'N', box(xmax=1.2), 0, ['Coat hooks on the oak back panel.', '30 filler at the west wall beside the overhead doors.']),
    ('J-06', 'Entrance hall tall cupboard', ['Hall'], 'W', box(), 0, ['Bulkhead above closes to the ceiling.', '30 filler at the north (WC) wall.', 'Back is stepped around the column: 290 deep for the first 575 at the left (south) end, 440 deep for the rest.']),
    ('J-07', 'Living room: west cabinet wall', ['Living west wall'], 'W', box(), 0, ['Oak-lined open niche between the lower and upper doors.', '30 filler at the south wall; the north door laps the end panel.', 'Door tops at 2 800. Above them a strip set back 20, wall colour, about 100 at a 2 900 ceiling: scribe it to the ceiling on site. No door taller than 2 700.']),
    ('J-08', 'Living room: media wall', ['Media wall'], 'E', box(), 0, ['Central recess for the TV. Open shelves both ends with LED strips under.', 'Top band: cut-out for the AC linear supply grille, 2 040 long x 140 high, centred on the unit, 2 755 to 2 895 above the floor. The supply duct runs inside the top of the unit: keep the void clear.']),
    ('J-09', 'Office cupboards', ['Office'], 'N', box(xmin=11.4, ymin=3.7, ymax=4.5), 0, ['Five 480 modules. Oak pulls: doors 1+2 and 3+4 as pairs, door 5 single.', 'West end exposed: door laps the end panel. East end: 30 filler to the wall.', 'Door tops at 2 800. Above them a strip set back 20, wall colour, about 100 at a 2 900 ceiling: scribe it to the ceiling on site. No door taller than 2 700.']),
    ('J-10', 'Downstairs WC: vanity and mirror cabinet', ['WC'], 'W', box(xmin=8.3, xmax=9.0, ymin=5.7, ymax=7.0), 0, ['Wall-hung vanity, LED strip under.', 'Vanity underside 200 above the finished floor.', 'Mirror cabinet from 1 200 to 2 000 above the finished floor.', 'Basin and tap are not part of the joinery.']),
    ('J-11', 'Laundry: west run', ['Laundry'], 'W', box(xmax=9.06), 1, [], [(1.88, 1.3, 'blind corner behind\nthe north run\n(see J-12)')], [(0.53, 0.42, 'prep bowl')]),
    ('J-12', 'Laundry: north run and machine stack', ['Laundry'], 'N', box(ymin=6.09), 1, ['Washer and dryer stacked, cupboard over.'], [(0.3, 1.3, 'west run\ntall unit\n(see J-11)'), (1.56, 1.02, 'washer below, dryer above')], ()),
    ('J-13', 'Walk-in wardrobe: west run', ['Walk-in'], 'W', box(xmax=4.0), 1,
     ['Three 1030 modules, 600 deep, with a 30 filler at each wall.',
      'Oak carcass and back. Black rail 25 dia, centre 1840 above the floor. LED strip 4000 K under each hat shelf.',
      'Low zone: open shoe shelves in both side bays.',
      'Top boxes: matt white push-to-open doors up to the 2 800 line. Their underside is the en-suite door head.',
      'Middle bay is the en-suite doorway (800, centred in the bay): only the top box bridges it. Door opens into the en-suite.'],
     [(1.575, 1.05, 'DOORWAY\nto en-suite\n(800 opening\nin the wall)')], [(1.575, 0.29, 'doorway')]),
    ('J-14', 'Walk-in wardrobe: east run', ['Walk-in'], 'E', box(xmin=5.1), 1,
     ['Three 1030 modules, 600 deep, with a 30 filler at each wall.',
      'Oak carcass and back. Black rail 25 dia, centre 1840 above the floor. LED strip 4000 K under each hat shelf.',
      'Low zone: twelve oak drawers with routed finger pulls, four per bay.',
      'Top boxes: matt white push-to-open doors up to the 2 800 line, same as the west run.']),
    ('J-15', 'En-suite: double vanity and mirror cabinets', ['En-suite'], 'W', box(xmin=1.1, xmax=1.7, ymin=5.8, ymax=7.8), 1, ['Wall-hung vanity, LED strip under.', 'Two mirror cabinets with side light bars, from 1 200 to 2 000 above the finished floor.', 'Vanity underside 200 above the finished floor.', 'Basins and taps are not part of the joinery.']),
    ('J-16', 'Family bathroom: vanity, mirror cabinet, tall unit', ['Family bath'], 'W', box(xmin=8.2, xmax=8.8, ymin=1.1, ymax=3.3), 1, ['Wall-hung vanity.', 'Mirror cabinet from 1 200 to 2 000 above the finished floor.', 'Tall unit on a plinth.', 'Vanity underside 200 above the finished floor.', 'Basin and tap are not part of the joinery.']),
    ('J-17', 'Guest room wardrobe', ['Guest wardrobe'], 'N', box(), 1, ['Four 480 doors with top boxes over. West end exposed: door laps the end panel. East end: 30 filler to the wall.', 'Door tops at 2 800. Above them a strip set back 20, wall colour, about 100 at a 2 900 ceiling: scribe it to the ceiling on site. No door taller than 2 700.']),
    ('J-18', "Kids' room wardrobe", ['Kids wardrobe'], 'E', box(), 1, ['Four 480 doors with top boxes over. North end exposed: door laps the end panel. South end: 30 filler to the wall.', 'Door tops at 2 800. Above them a strip set back 20, wall colour, about 100 at a 2 900 ceiling: scribe it to the ceiling on site. No door taller than 2 700.']),
]


def merge(vals, tol=0.012):
    vals = sorted(vals)
    out = []
    for v in vals:
        if out and v - out[-1][-1] <= tol:
            out[-1].append(v)
        else:
            out.append([v])
    return [sum(g) / len(g) for g in out]


def nom(v_mm):
    """Nominal module size of a front: the front plus its 3 mm gap, to the nearest 5 mm (fronts already on a 5 mm step are kept)."""
    v = round(v_mm)
    return v if v % 5 == 0 else int(round((v + 3) / 5.0) * 5)


GROUPS = [('Kitchen and mudroom', ['J-01', 'J-02', 'J-03', 'J-04', 'J-05']),
          ('Living room and hall', ['J-07', 'J-08', 'J-06']),
          ('Cupboards and wardrobes', ['J-09', 'J-17', 'J-18', 'J-13', 'J-14']),
          ('Bathrooms', ['J-10', 'J-15', 'J-16']),
          ('Laundry', ['J-11', 'J-12'])]
# sheets keep their internal id (used by the special cases below); NEW is the number printed on the sheet
NEW = {old: 'J-%02d' % (i + 1) for i, old in enumerate([o for _, g_ in GROUPS for o in g_])}
GROUP_OF = {old: name for name, g_ in GROUPS for old in g_}
import re as _re
renum = lambda t: _re.sub(r'J-\d\d', lambda m: NEW.get(m.group(0), m.group(0)), t)


def chain_nom(v):
    return int(round(v / 5.0 + 1e-6) * 5)


def r10(v):
    return f'{int(round(v * 100) * 10):,}'.replace(',', ' ')


def mm(v):
    return f'{round(v * 1000):,}'.replace(',', ' ') if abs(v) >= 10 else f'{round(v * 1000)}'


def dim_h(ax, a, b, y, txt=None, fs=7.5, tick=0.02):
    ax.plot([a, b], [y, y], color='k', lw=0.6)
    for x in (a, b):
        ax.plot([x - tick, x + tick], [y - tick, y + tick], color='k', lw=0.9)
    ax.text((a + b) / 2, y + 0.015, txt or mm(b - a), ha='center', va='bottom', fontsize=fs)


def dim_v(ax, a, b, x, txt=None, fs=7.5, tick=0.02, side='left'):
    ax.plot([x, x], [a, b], color='k', lw=0.6)
    for y in (a, b):
        ax.plot([x - tick, x + tick], [y - tick, y + tick], color='k', lw=0.9)
    ax.text(x - 0.015 if side == 'left' else x + 0.015, (a + b) / 2, txt or mm(b - a), ha='right' if side == 'left' else 'left',
            va='center', fontsize=fs, rotation=90)


def sheet(pdf, outdir, no, title, groups, view, flt, storey, notes, data, ann_e=(), ann_p=()):
    ph, pd_ = PROJ[view]
    R = []
    extra = []
    for x in (x for g in groups for x in data[g]):
        b = flt(x['b'])
        if b is None or x['o'] in SKIP.get(no, ()):
            continue
        if no in ('J-01', 'J-02', 'J-03') and b[2] >= 2.69:   # above the suspended ceiling: not joinery
            continue
        if no in ('J-01', 'J-02', 'J-03') and b[5] > 2.7:
            b = list(b); b[5] = 2.7
        if no in CUTS:                       # an open bay: split anything that runs across it
            lo, hi = CUTS[no]
            if b[1] >= lo - 1e-3 and b[4] <= hi + 1e-3:
                continue
            if b[1] < lo - 1e-3 and b[4] > hi + 1e-3:
                extra.append((b[:4] + [lo] + b[5:], x)); b = b[:1] + [hi] + b[2:]
        h0, h1 = ph(b)
        d0, d1 = pd_(b)
        R.append(dict(h0=h0, h1=h1, v0=b[2], v1=b[5], d0=d0, d1=d1, m=x['m'], o=x['o'], nolabel=x.get('tag') in ('back', 'bulkhead', 'filler')))
    for b, x in extra:
        h0, h1 = ph(b)
        d0, d1 = pd_(b)
        R.append(dict(h0=h0, h1=h1, v0=b[2], v1=b[5], d0=d0, d1=d1, m=x['m'], o=x['o']))
    zmin = min(r['v0'] for r in R)
    z0 = FFL[storey] if storey == 1 else (zmin if abs(zmin - FFL[storey]) < 0.02 else FFL[storey])
    if any(r['o'].startswith('WC Vanity') for r in R): z0 = 0.012   # WC floor tile top in the model
    for r in R:
        r['v0'] -= z0
        r['v1'] -= z0
    R = [r for r in R if r['v0'] < 2.9 - 1e-6]          # ceiling is about 2 900: nothing is drawn above it
    for r in R:
        r['v1'] = min(r['v1'], 2.9)
    H0, H1 = min(r['h0'] for r in R), max(r['h1'] for r in R)
    V1 = max(r['v1'] for r in R)
    D0, D1 = min(r['d0'] for r in R), max(r['d1'] for r in R)
    for r in R:
        r['h0'] -= H0; r['h1'] -= H0; r['d0'] -= D0; r['d1'] -= D0
    W, DP = H1 - H0, D1 - D0
    _unit = [r for r in R if not any(k in r['o'] for k in ('Pull', 'Worktop', 'Granite', 'Handle', 'Towel')) and r['m'] != 'Calacatta Marble']
    _doors = [r for r in _unit if r['d1'] - r['d0'] <= 0.03 and r['h1'] - r['h0'] >= 0.2 and r['v1'] - r['v0'] >= 0.2 and r['m'] not in ('Gap Shadow', 'Mirror', 'Glass')]
    DJ = DP - min(r['d0'] for r in (_doors or _unit or R))   # unit depth: wall to the face of the doors (no pulls, no worktop overhang)
    if no in ('J-01', 'J-02', 'J-03'):
        notes = list(notes) + ['Units finish under the suspended ceiling at 2 700. Nothing above it is joinery.', 'Depth shown = wall to door face. Worktop oversails the doors by 20.']

    def visible(r):
        cx, cy = (r['h0'] + r['h1']) / 2, (r['v0'] + r['v1']) / 2
        return not any(g is not r and g['d0'] < r['d0'] - 1e-3 and g['h0'] < cx < g['h1'] and g['v0'] < cy < g['v1'] for g in R)

    fronts = [r for r in R if r['d1'] - r['d0'] <= 0.03 and r['h1'] - r['h0'] >= 0.15 and r['v1'] - r['v0'] >= 0.15
              and r['m'] != 'Gap Shadow' and not r.get('nolabel') and visible(r)]

    fig = plt.figure(figsize=(16.54, 11.69))
    fig.patch.set_facecolor('white')
    pad = 0.55
    tot_w = W + 2 * pad
    tot_h = (V1 + pad + 0.45) + (DP + 0.75)
    # axes area: x 0.04..0.80 of figure, y 0.08..0.90
    aw, ah = 0.76 * 16.54, 0.80 * 11.69
    s = min(aw / tot_w, ah / tot_h)
    eh = (V1 + pad + 0.45) * s / 11.69
    pw = tot_w * s / 16.54
    ph_ = (DP + 0.75) * s / 11.69
    x_left = 0.04 + (0.76 - pw) / 2
    ax = fig.add_axes([x_left, 0.90 - eh, pw, eh])
    ax.set_xlim(-pad, W + pad); ax.set_ylim(-pad, V1 + 0.45); ax.set_aspect('equal'); ax.axis('off')
    ax.plot([-pad * 0.8, W + pad * 0.8], [0, 0], color='k', lw=1.6)
    ax.text(-pad * 0.8, 0.02, 'finished floor', fontsize=6.5, va='bottom')
    for r in sorted(R, key=lambda r: -r['d0']):
        if r['v1'] <= 0:
            continue
        ax.add_patch(Rectangle((r['h0'], r['v0']), r['h1'] - r['h0'], r['v1'] - r['v0'], fc=COL.get(r['m'], '#dddddd'), ec='k', lw=0.55))
    done = []
    for r in sorted(fronts, key=lambda r: (r['d0'], -(r['h1'] - r['h0']) * (r['v1'] - r['v0']))):
        w_, h_ = r['h1'] - r['h0'], r['v1'] - r['v0']
        if any(min(r['h1'], g['h1']) - max(r['h0'], g['h0']) > 0.5 * min(w_, g['h1'] - g['h0']) and
               min(r['v1'], g['v1']) - max(r['v0'], g['v0']) > 0.5 * min(h_, g['v1'] - g['v0']) for g in done):
            continue
        done.append(r)
        fs = 7 if min(w_, h_) > 0.25 else 5.8
        dark = COL.get(r['m'], '#fff') == '#2b2b2b'
        rot = 90 if (w_ < 0.33 and h_ > w_) else 0
        ax.text((r['h0'] + r['h1']) / 2, (r['v0'] + r['v1']) / 2, f"{nom(w_ * 1000)} x {nom(h_ * 1000)}", ha='center', va='center',
                fontsize=fs, color='white' if dark else '#333', rotation=rot)
    for (hh, vv, tx) in ann_e:
        ax.text(hh, vv, renum(tx), fontsize=6.8, ha='center', va='center', color='#1b4f9c', weight='bold',
                bbox=dict(boxstyle='round,pad=0.25', fc='white', ec='#1b4f9c', lw=0.6))
    # horizontal chain
    cf = [r for r in fronts if r['v0'] < 2.65 and COL.get(r['m']) in ('#ffffff', '#dcbd8f', '#f3f3f1', '#cfe4ee') and r['h1'] - r['h0'] >= 0.1 and r['v1'] - r['v0'] >= 0.3]
    if cf:
        br = merge([v for r in cf for v in (r['h0'] - 0.0015, r['h1'] + 0.0015)] + [0, W], 0.012)   # module edges = middle of the 3 mm gaps
    else:
        br = sorted(set([0, W] + [round(v, 4) for r in R if r['h1'] - r['h0'] <= 0.03 and r['v1'] - r['v0'] >= 0.5 for v in (r['h0'], r['h1'])]))
    segs = [(a, b) for a, b in zip(br, br[1:]) if b - a >= 0.015]
    if len(segs) > 1 and no not in NOCHAIN:
        for a, b in segs:
            dim_h(ax, a, b, -0.17, txt=str(chain_nom((b - a) * 1000)), fs=6.8 if b - a > 0.2 else 5.5)
    dim_h(ax, 0, W, -0.36, txt=r10(W), fs=8.5)
    # heights ladder (above floor)
    prio = merge([r['v1'] for r in R if 0.015 <= r['v1'] - r['v0'] <= 0.065 and r['h1'] - r['h0'] >= 0.3 and r['m'] not in ('Gap Shadow', 'Black Steel')] + [V1])
    norm = merge([v for r in fronts for v in (r['v0'], r['v1'])])
    _cab = [r for r in R if 'Cabinet' in r['o'] and 'Mirror' not in r['o'].replace('Mirror Cabinet', '')]
    if _cab:
        prio = merge(prio + [min(r['v0'] for r in _cab), max(r['v1'] for r in _cab)])   # mirror cabinet: always show its bottom and top
    lv = sorted(prio + [n for n in norm if all(abs(n - p) >= 0.045 for p in prio)])
    lv = [v for v in lv if v > 0.02]
    xl = W + 0.2
    last = -1
    for v in lv:
        if v - last < 0.045:
            continue
        ax.plot([W + 0.03, xl], [v, v], color='k', lw=0.5)
        to_ceiling = V1 >= 2.9 - 1e-6 and v >= V1 - 1e-6
        tight = to_ceiling and last > 0 and v - last < 0.2
        ax.text(xl + 0.02, v + (0.035 if tight else 0), 'ceiling' if to_ceiling else r10(v), fontsize=6.8, va='center', ha='left')
        if to_ceiling and last > 0:
            ax.annotate('', xy=(xl + 0.09, v - 0.012), xytext=(xl + 0.09, last + 0.012), arrowprops=dict(arrowstyle='<->', lw=0.5, color='#b3261e'))
            ax.text(xl + (0.3 if tight else 0.12), (v + last) / 2, 'strip to suit' if tight else 'to suit', fontsize=6, va='center', ha='left', color='#b3261e')
        last = v
    ax.text(xl + 0.02, V1 + 0.07, 'height above\nfinished floor', fontsize=6, ha='left', va='bottom')
    dim_v(ax, 0, V1, -0.25, txt='floor to ceiling, about 2 900' if V1 >= 2.9 - 1e-6 else r10(V1), fs=8.5)
    ax.text(-0.25, V1 + 0.3, f'ELEVATION  (you are facing {FACING[view]})', fontsize=9, weight='bold', va='bottom')

    # plan
    ax2 = fig.add_axes([x_left, 0.90 - eh - ph_ - 0.005, pw, ph_])
    ax2.set_xlim(-pad, W + pad); ax2.set_ylim(DP + 0.3, -0.45); ax2.set_aspect('equal'); ax2.axis('off')
    for r in sorted(R, key=lambda r: r['v1']):
        if r['v0'] >= 0.95 or r['v1'] <= 0:
            continue
        ax2.add_patch(Rectangle((r['h0'], DP - r['d1']), r['h1'] - r['h0'], r['d1'] - r['d0'], fc='#f7f7f5' if r['m'] == 'Gap Shadow' else COL.get(r['m'], '#dddddd'), ec='k', lw=0.5))
    hi = [r for r in R if r['v0'] >= 0.95 and r['m'] != 'Gap Shadow' and r['d1'] - r['d0'] >= 0.1 and r['h1'] - r['h0'] >= 0.1]
    for r in hi:
        ax2.add_patch(Rectangle((r['h0'], DP - r['d1']), r['h1'] - r['h0'], r['d1'] - r['d0'], fc='none', ec='#c0392b', lw=0.6, ls=(0, (4, 3))))
    if hi:
        ax2.text(W, DP + 0.08, 'red dashed = units above worktop height', fontsize=6.5, color='#c0392b', ha='right', va='top')
    for (hh, dd, tx) in ann_p:
        ax2.text(hh, DP - dd, renum(tx), fontsize=6.8, ha='center', va='center', color='#1b4f9c', weight='bold',
                 bbox=dict(boxstyle='round,pad=0.2', fc='white', ec='#1b4f9c', lw=0.6))
    if no not in FREESTANDING:
        ax2.plot([-0.1, W + 0.1], [0, 0], color='k', lw=1.6)
        ax2.text(-0.12, 0, 'wall', fontsize=6.5, ha='right', va='center')
    dim_v(ax2, 0, DJ, -0.25, fs=8)
    ax2.text(0, -0.2, 'PLAN  (front of the unit at the bottom)', fontsize=9, weight='bold', va='bottom')

    # title block
    tb = fig.add_axes([0.815, 0.06, 0.165, 0.86]); tb.axis('off'); tb.set_xlim(0, 1); tb.set_ylim(0, 1)
    tb.add_patch(Rectangle((0, 0), 1, 1, fc='none', ec='k', lw=1, clip_on=False))
    tb.text(0.06, 0.96, NEW.get(no, no), fontsize=22, weight='bold', va='top')
    tb.text(0.06, 0.895, title, fontsize=11, weight='bold', va='top', wrap=True)
    tb.text(0.06, 0.80, f'Overall  {r10(W)} long x {r10(DJ)} deep x ' + ('floor to ceiling' if V1 >= 2.9 - 1e-6 else f'{r10(V1)} high'), fontsize=8, va='top')
    import textwrap
    tb.texts[1].set_text(textwrap.fill(title, 30))
    tb.text(0.06, 0.985, GROUP_OF.get(no, '').upper(), fontsize=7, va='top', color='#555')
    y = 0.75
    for n in notes:
        t = textwrap.fill('- ' + renum(n), 44, subsequent_indent='  ')
        tb.text(0.06, y, t, fontsize=7.0, va='top')
        y -= 0.0195 * (t.count('\n') + 1) + 0.010
    y = min(y, 0.52)
    tb.text(0.06, y, 'KEY', fontsize=8, weight='bold', va='top'); y -= 0.035
    used = {COL.get(r['m']) for r in R}
    for c, lab in LEGEND:
        if c in used:
            tb.add_patch(Rectangle((0.06, y - 0.018), 0.09, 0.018, fc=c, ec='k', lw=0.5))
            tb.text(0.19, y - 0.009, lab, fontsize=7, va='center')
            y -= 0.03
    tb.text(0.06, 0.2, 'Numbers on each front: nominal\nmodule, width x height (the front\nis 3 mm smaller for the gap).\nBottom row: module widths.\nRight side: heights above the\nfinished floor of this room.', fontsize=7.2, va='top')
    tb.text(0.06, 0.085, 'Design intent for pricing and shop\ndrawings. Sizes come from the 3D\nmodel; site measurements take\npriority.', fontsize=6.8, va='top', style='italic')
    tb.text(0.06, 0.018, f'House Murray, Geroskipou   |   {DATE}', fontsize=7, va='bottom')
    pdf.savefig(fig)
    fig.savefig(os.path.join(outdir, f'{NEW.get(no, no)}.png'), dpi=70)
    plt.close(fig)
    return dict(no=no, W=round(W, 3), D=round(DP, 3), H=round(V1, 3), n=len(R), fronts=len(fronts))


if __name__ == '__main__':
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    data = json.load(open(SRC))
    only = sys.argv[2:] or None
    with PdfPages(os.path.join(out, 'Joinery drawings.pdf')) as pdf:
        if not only:
            fig = plt.figure(figsize=(16.54, 11.69))
            fig.text(0.06, 0.9, 'Joinery drawings', fontsize=30, weight='bold')
            fig.text(0.06, 0.865, f'House Murray, Geroskipou   |   {DATE}   |   design intent, not for manufacture', fontsize=11)
            y = 0.80
            fig.text(0.06, y, 'SHEETS', fontsize=11, weight='bold'); y -= 0.03
            _bv = {v[0]: v for v in VIEWS}
            for gname, olds in GROUPS:
                fig.text(0.06, y, gname.upper(), fontsize=8.5, color='#555'); y -= 0.024
                for o_ in olds:
                    fig.text(0.06, y, NEW[o_], fontsize=10, weight='bold'); fig.text(0.115, y, _bv[o_][1], fontsize=10); y -= 0.024
                y -= 0.012
            x = 0.56; y = 0.80
            fig.text(x, y, 'NOTES', fontsize=11, weight='bold'); y -= 0.03
            for t in ['Each sheet covers one run: an elevation facing the run, with its plan below.',
                      'Numbers on a front give its nominal module, width x height. Fronts are drawn with a 3 mm gap.',
                      'The row under the elevation gives module widths; the long line gives the overall length.',
                      'Red dashed outlines on a plan are units above worktop height.',
                      '',
                      'Heights are measured from the finished floor of each room.',
                      'Where a run meets the ceiling, the top strip is marked "to suit" and is cut to the ceiling as built.',
                      'Ceiling heights shown are approximate.',
                      'Wall-to-wall sizes will move a little once the rooms are plastered and tiled. Our intent is to keep',
                      'the module sizes and take up the difference in the end fillers. Happy to discuss alternatives.',
                      '',
                      'Plinths are recessed, 100 high; black in the kitchen.',
                      'Appliances, basins, taps and worktop stone are shown for position only.',
                      'Handles, hinges, drawer runners and internal fittings are open for your recommendation.']:
                fig.text(x, y, t, fontsize=9.5); y -= 0.026
            pdf.savefig(fig); plt.close(fig)
        for v in sorted(VIEWS, key=lambda v: NEW.get(v[0], v[0])):
            if only and v[0] not in only:
                continue
            print(sheet(pdf, out, *v[:7], data, *v[7:]))
