"""Joinery design-intent sheets: the rows in joinery_patched.json, drawn as the sheets listed in joinery_sheets.json.
usage: python3 joinery_sheets.py outdir [sheet id ...]
"""
import json, sys, os, re, textwrap
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import house_font  # noqa: F401  pins Inter
from levels import FINISHED_FLOOR
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'generators'))
from joinery_rows import DOOR_TOP_MAX, STRIP_HEIGHT, SPECS, door_top_cap, load_specs, reference_ceiling  # noqa: E402

ON_DOOR_LINE = 0.003
from matplotlib.patches import Rectangle
from matplotlib.backends.backend_pdf import PdfPages

HERE = os.path.dirname(os.path.abspath(__file__))
ROWS_FILE = os.path.join(HERE, 'joinery_patched.json')
SHEETS_FILE = os.path.join(HERE, 'joinery_sheets.json')
from issue import DATE
NOT_SOLID = ('shadow', 'opening')
GAP_MM = 3

COL = {
    'Matt White Joinery': '#ffffff', 'White Matt Carcass': '#f3f3f1', 'Render White': '#ececec',
    'Oak': '#dcbd8f', 'Oak Furniture HQ': '#dcbd8f',
    'Gap Shadow': '#8c8c8c', 'Black Glass': '#2b2b2b', 'Matt Black': '#2b2b2b',
    'Appliance Steel': '#a9adb1', 'Brushed Steel': '#a9adb1', 'Black Steel': '#2b2b2b',
    'Mirror': '#cfe4ee', 'Glass': '#e4f0f4',
    'LED Diffuser Opal': '#ffe9a6', 'LED Diffuser Opal Low': '#ffe9a6', 'LED Strip Opal': '#ffe9a6', 'KL Ceiling Matte': '#ececec',
}
LEGEND = [('#ffffff', 'Matt white fronts / panels'), ('#dcbd8f', 'Oak'),
          ('#8c8c8c', 'Recess, shadow gap or open niche'), ('#2b2b2b', 'Recessed plinth, black steel rail or hooks'),
          ('#a9adb1', 'Steel'), ('#cfe4ee', 'Mirror'), ('#ffe9a6', 'LED strip')]

# view dir = the way you face. h = horizontal on the sheet, d = depth (larger = further away)
PROJ = {
    'N': (lambda b: (b[0], b[3]), lambda b: (b[1], b[4])),
    'S': (lambda b: (-b[3], -b[0]), lambda b: (-b[4], -b[1])),
    'W': (lambda b: (b[1], b[4]), lambda b: (-b[3], -b[0])),
    'E': (lambda b: (-b[4], -b[1]), lambda b: (b[0], b[3])),
}
FACING = {'N': 'north', 'S': 'south', 'W': 'west', 'E': 'east'}
LOOKING = {'N': (0, 1), 'S': (0, -1), 'W': (-1, 0), 'E': (1, 0)}
SHADOW_LINING = '#2b2b2b'
HINGE_MARK = dict(color='#666', lw=0.5, ls=(0, (3, 2)))
HINGE_KEY = 'Hinge side: the dashed lines meet\non the hinge side'
FIXTURE_LABEL = {'hob': 'hob body', 'sink': 'sink bowl'}
INNER_DRAWER = dict(fc='none', ec='#1b4f9c', lw=0.7, ls=(0, (5, 2)))
INNER_INSET = 0.03       # the inner drawer drawn inside its front's outline, clear of the edges


def clip_to(xmin=-99, xmax=99, ymin=-99, ymax=99, zmin=-99, zmax=99):
    lo, hi = (xmin, ymin, zmin), (xmax, ymax, zmax)

    def clip(b):
        c = [max(b[i], lo[i]) for i in range(3)] + [min(b[i + 3], hi[i]) for i in range(3)]
        return c if all(c[i + 3] - c[i] > 2e-3 or (b[i + 3] - b[i] <= 2e-3 and lo[i] <= b[i] <= hi[i]) for i in range(3)) else None
    return clip


def merge(vals, tol=0.012):
    vals = sorted(vals)
    out = []
    for v in vals:
        if out and v - out[-1][-1] <= tol:
            out[-1].append(v)
        else:
            out.append([v])
    return [sum(g) / len(g) for g in out]


def boxed(box):
    """A drawer box as the sheets name it: its code and the usable height inside it."""
    return f"box {box['box']}, {box['inside']:g} inside"


def nom(v_mm):
    """Nominal size of a front: the front plus its 3 mm gap."""
    return round(v_mm + GAP_MM)


def load_sheets():
    """The sheets by id, the printed J number of each (its place in the sections), and the section each is listed under."""
    spec = json.load(open(SHEETS_FILE))
    ordered = [(section['name'], sheet_id) for section in spec['sections'] for sheet_id in section['sheets']]
    printed = {sheet_id: 'J-%02d' % (i + 1) for i, (_, sheet_id) in enumerate(ordered)}
    return {sh['id']: sh for sh in spec['sheets']}, printed, dict((sheet_id, name) for name, sheet_id in ordered), spec['sections']


SHEETS, PRINTED, SECTION_OF, SECTIONS = load_sheets()


def with_sheet_numbers(text):
    """'see {kitchen-west}' -> 'see J-01'."""
    return re.sub(r'\{([a-z-]+)\}', lambda m: PRINTED[m.group(1)], text)


def mm(v):
    return f'{round(v * 1000):,}'.replace(',', ' ')


SPECS_BY_RUN = {spec['run']: spec for spec in load_specs()}
LINE_SET = {run: spec['lines'] for run, spec in SPECS_BY_RUN.items() if 'lines' in spec}
HOB_NOTES = {'venting': 'Venting hob, no extractor', 'induction': 'Induction hob, extractor in the base of the cupboard over the hob'}


def with_hob(text, specs):
    """'{hob}' -> what the hob switch in `specs` builds (joinery_rows.with_hob_choice), so the note cannot disagree with it."""
    if '{hob}' not in text: return text
    hob = next(m['hob'] for s in specs for m in s.get('modules', []) if 'hob' in m)
    return text.replace('{hob}', HOB_NOTES[hob])


def named_lines(runs):
    """(height in metres, label, drawn across the elevation) for each labelled line of the set the sheet's runs share."""
    sets = {LINE_SET[run] for run in runs if run in LINE_SET}
    out = []
    for name in sets:
        doc = json.load(open(os.path.join(SPECS, 'lines', name + '.json')))
        out += [(doc['heights'][k] / 1000, label, k in doc.get('alignment', ())) for k, label in doc.get('labels', {}).items()]
    return out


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


def hinge_seen(row, sh):
    """The hinge side of a front of one of the sheet's own runs that faces the viewer: as seen from in front of it, which on an
    elevation looking at its face is the side it is drawn on."""
    if 'hinge' not in row or row['run'] not in sh['runs']: return None
    (lx, ly), (ox, oy) = LOOKING[sh['facing']], row['out']
    return row['hinge'] if lx * ox + ly * oy < -0.5 else None


def hinge_mark(ax, r):
    """Dashed lines from the corners of the opening edge to the middle of the hinge edge."""
    h0, h1, v0, v1 = r['h0'], r['h1'], r['v0'], r['v1']
    hm, vm = (h0 + h1) / 2, (v0 + v1) / 2
    corners, apex = {'left': ([(h1, v0), (h1, v1)], (h0, vm)), 'right': ([(h0, v0), (h0, v1)], (h1, vm)),
                     'top': ([(h0, v0), (h1, v0)], (hm, v1))}[r['hinge']]
    for c in corners:
        ax.plot([c[0], apex[0]], [c[1], apex[1]], **HINGE_MARK)


def section_details(fig, column, details, rows):
    """Sections across a run, wall to room, stacked down the column (left and right edges in figure width), at one scale: each
    cuts the run's rows at a plan coordinate and draws what it meets, with the heights at the face chained on the room side and
    work by others outlined dashed."""
    x0, x1 = column
    spans = [(det, [r for r in rows if r['run'] == det['run'] and r['b'][AXIS[det['axis']]] < det['at'] < r['b'][AXIS[det['axis']] + 3]]) for det in details]
    widths = [max(d1 for r in cut for d1 in [depth_of(r, cut)[1]]) for _, cut in spans]
    scale = min((x1 - x0) * 16.54 / (w + 0.3) for w in widths)         # inches per metre
    scale = min(scale, 0.62 * 11.69 / sum(det['z'][1] - det['z'][0] + 0.15 for det in details))
    top = 0.90
    for (det, cut), w in zip(spans, widths):
        z0, z1 = det['z']
        fw, fh = (w + 0.3) * scale / 16.54, (z1 - z0 + 0.15) * scale / 11.69
        ax = fig.add_axes([x0, top - fh, fw, fh])
        ax.set_xlim(-w - 0.1, 0.2); ax.set_ylim(z0 - 0.05, z1 + 0.1); ax.set_aspect('equal'); ax.axis('off')
        floor = min(r['b'][2] for r in rows if r['run'] == det['run'])
        floor = FINISHED_FLOOR[det.get('storey', 'GF')] if abs(floor - FINISHED_FLOOR[det.get('storey', 'GF')]) > 0.02 else floor
        face_level = []
        for r in sorted(cut, key=lambda r: -depth_of(r, cut)[0]):
            d0, d1 = depth_of(r, cut)
            v0, v1 = max(r['b'][2] - floor, z0), min(r['b'][5] - floor, z1)
            if v1 <= v0: continue
            empty = r['kind'] == 'opening'
            ax.add_patch(Rectangle((-d1, v0), d1 - d0, v1 - v0, fc='#f7f7f5' if empty else COL.get(r['m'], '#dddddd'), ec='#888' if empty else 'k',
                                   lw=0.4, ls=(0, (3, 2)) if empty else '-'))
            if d0 < 0.001 and r['kind'] != 'shadow':      # a front's edge is half a gap inside its line, unless it is on it
                no_gap = r.get('no_gap', ()) if r['kind'] == 'front' else ('bottom', 'top')
                face_level += [v for v, edge, clipped in ((v0 - (0 if 'bottom' in no_gap else GAP_MM / 2000), 'bottom', v0 == z0),
                                                          (v1 + (0 if 'top' in no_gap else GAP_MM / 2000), 'top', v1 == z1)) if not clipped]
        for o in det.get('by_others', ()):
            (a, b), (c, d) = o['d'], o['z']
            ax.add_patch(Rectangle((-b, c), b - a, d - c, fc='none', ec='k', lw=0.6, ls=(0, (4, 2))))
            if o.get('dimension', True): face_level += [c, d]
        for r in cut:
            if r.get('shadow_gap'): face_level += [v - floor for v in r['shadow_gap']]
        levels = [v for v in merge([v for v in face_level if z0 - 1e-6 <= v <= z1 + 1e-6], 0.0015)]
        for a, b in zip(levels, levels[1:]):
            if b - a > 0.004: dim_v(ax, a, b, 0.05, txt=mm(b - a), fs=5.2, tick=0.006, side='right')
        ax.plot([-w, -w], [z0 - 0.03, z1 + 0.03], color='k', lw=1.4)
        ax.text(-w - 0.02, z0, 'wall', fontsize=5.5, rotation=90, ha='right', va='bottom')
        ax.text(0.16, z0, 'room', fontsize=5.5, rotation=90, ha='right', va='bottom')
        for d, z, text in det.get('labels', ()):
            ax.text(-d, z, text, fontsize=5.5, ha='center', va='center', bbox=dict(boxstyle='square,pad=0.1', fc='white', ec='none', alpha=0.85))
        ax.text(-w - 0.08, z1 + 0.06, det['title'], fontsize=7.5, weight='bold', va='bottom')
        lines = textwrap.fill(det.get('note', ''), 62)
        if lines: fig.text(x0, top - fh - 0.005, lines, fontsize=6.5, va='top')
        top -= fh + 0.035 + 0.016 * (lines.count('\n') + 1 if lines else 0)


AXIS = {'x': 0, 'y': 1}


def depth_of(r, cut):
    """(from, to) behind the face of the run's fronts, for a row of a section: the fronts' way out sets the depth axis."""
    out = next(f['out'] for f in cut if f['kind'] == 'front')
    k = 0 if abs(out[0]) > 0.5 else 1
    sign = out[k]
    face = max(f['b'][k + 3] * sign if sign > 0 else -f['b'][k] for f in cut if f['kind'] == 'front')
    near, far = (r['b'][k + 3], r['b'][k]) if sign > 0 else (-r['b'][k], -r['b'][k + 3])
    return face - near, face - far


def sheet(pdf, outdir, sh, rows):
    title, view = sh['title'], sh['facing']
    notes = [with_hob(n, [SPECS_BY_RUN[run] for run in sh['runs']]) for n in sh['notes']]
    clip = clip_to(**sh['clip'])
    shown = sh['runs'] + sh.get('context', [])
    ph, pd_ = PROJ[view]
    R = []
    for x in rows:
        b = clip(x['b']) if x['run'] in shown else None
        if b is None:
            continue
        h0, h1 = ph(b)
        d0, d1 = pd_(b)
        R.append(dict(h0=h0, h1=h1, v0=b[2], v1=b[5], d0=d0, d1=d1, m=x['m'], o=x['o'], kind=x['kind'], to_suit=x.get('top') == 'to suit', varies=x.get('height') == 'to suit', beam_filler='filler_beside' in x, own=x['run'] in sh['runs'],
                      strip_height=x.get('strip_height'), hinge=hinge_seen(x, sh), hinge_angle=x.get('hinge_angle'), no_gap=x.get('no_gap', ()), shadow_gap=x.get('shadow_gap'),
                      inner=list(x['inner_drawer']['z']) if 'inner_drawer' in x else None, inner_box=x.get('inner_drawer'), box=x.get('box'), merged=x.get('merged', False),
                      body=(x['fixture'], ph(x['fixture_body']), pd_(x['fixture_body'])) if 'fixture_body' in x and x['run'] in sh['runs'] else None,
                      houses=(x['houses']['what'], ph(x['houses']['body']), [x['houses']['body'][2], x['houses']['body'][5]]) if 'houses' in x and x['run'] in sh['runs'] else None))
    floor = FINISHED_FLOOR[sh['storey']]
    zmin = min(r['v0'] for r in R)
    z0 = sh.get('finished_floor', zmin if sh['storey'] == 'GF' and abs(zmin - floor) < 0.02 else floor)
    for r in R:
        r['v0'] -= z0
        r['v1'] -= z0
        if r['shadow_gap']: r['shadow_gap'] = [v - z0 for v in r['shadow_gap']]
        if r['inner']: r['inner'] = [v - z0 for v in r['inner']]
        if r['houses']: r['houses'] = (r['houses'][0], r['houses'][1], [v - z0 for v in r['houses'][2]])
    strip = min((r['strip_height'] for r in R if r['own'] and r['strip_height'] is not None), default=STRIP_HEIGHT)
    top_line = min(reference_ceiling(SPECS_BY_RUN[run]) for run in sh['runs'])
    R = [r for r in R if r['v0'] < top_line - 1e-6]
    # Overall height: the top of what is designed. A part marked to suit, or a row that reaches the line, goes on up to the line.
    up_to_line = [r for r in R if r['to_suit'] or r['v1'] >= top_line - 1e-6]
    HT = max(r['v1'] for r in R if r['own'] and r not in up_to_line and r['kind'] not in NOT_SOLID)
    closure = any(r['own'] for r in up_to_line) or sh.get('closure_above', False)      # the runs shown beside it do not set it
    for r in up_to_line:
        if not (r['own'] and r['to_suit'] and r['v1'] < top_line): r['v1'] = top_line      # one of ours under a beam stops under it
    body = [r for r in R if r['kind'] != 'fitting']     # a towel bar or pull is not part of the overall length
    H0, H1 = min(r['h0'] for r in body), max(r['h1'] for r in body)
    V1 = top_line if closure else HT
    door_line = any(r['own'] and r['kind'] == 'front' and abs(r['v1'] - HT) < 0.01 for r in R)      # the mudroom bench has a fascia, no doors
    if closure and door_line:
        cap = mm(max(door_top_cap(SPECS_BY_RUN[run]) for run in sh['runs'])).replace(' ', '\u00a0')       # textwrap must not split the number
        rule = sh.get('door_top_rule', f'Door tops {mm(strip)} below the ceiling or any beam over the unit, at most {cap} above the floor. Measure on site.')
        notes.append(f'{rule} Sizes marked to suit follow the ceiling; the others are fixed.')

    def on_door_line(r):
        """A front of the top row, which follows the ceiling, so its height is to suit: on the door line, or stopped under a beam."""
        return closure and (r['v1'] > HT - ON_DOOR_LINE or r['varies'])
    D0, D1 = min(r['d0'] for r in R), max(r['d1'] for r in R)
    for r in R:
        r['h0'] -= H0; r['h1'] -= H0; r['d0'] -= D0; r['d1'] -= D0
    bodies = {(what, h0 - H0, h1 - H0, d0 - D0, d1 - D0) for what, (h0, h1), (d0, d1) in (r['body'] for r in R if r['body'])}
    W, DP = H1 - H0, D1 - D0
    _unit = [r for r in R if not any(k in r['o'] for k in ('Pull', 'Handle', 'Towel'))]
    _doors = [r for r in _unit if r['d1'] - r['d0'] <= 0.03 and r['h1'] - r['h0'] >= 0.2 and r['v1'] - r['v0'] >= 0.2 and r['kind'] not in NOT_SOLID + ('carcass',) and r['m'] not in ('Mirror', 'Glass')]
    DJ = DP - min(r['d0'] for r in (_doors or _unit or R))   # unit depth: wall to the face of the doors (no pulls)

    def visible(r):
        cx, cy = (r['h0'] + r['h1']) / 2, (r['v0'] + r['v1']) / 2
        return not any(g is not r and g['d0'] < r['d0'] - 1e-3 and g['h0'] < cx < g['h1'] and g['v0'] < cy < g['v1'] for g in R)

    fronts = [r for r in R if r['d1'] - r['d0'] <= 0.03 and r['h1'] - r['h0'] >= 0.15 and r['v1'] - r['v0'] >= 0.15 - 1e-6
              and r['kind'] == 'front' and visible(r)]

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
    details = sh.get('details', [])
    x_left = 0.04 if details else 0.04 + (0.76 - pw) / 2      # details go in the room the elevation leaves at its right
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
        high = round(h_ * 1000 + GAP_MM / 2 * (2 - len(r['no_gap'])))     # an edge on its line (a finger pull, a channel) gives up no gap
        label = f"{nom(w_ * 1000)} x {'to suit' if on_door_line(r) else high}"
        if r['box']: label += f"\n{boxed(r['box'])}"
        ax.text((r['h0'] + r['h1']) / 2, (r['v0'] + (r['inner'][0] if r['inner'] else r['v1'])) / 2, label, ha='center', va='center',
                fontsize=fs, color='white' if dark else '#333', rotation=rot, **({'linespacing': 1.3} if r['box'] else {}))
    hinged = [r for r in fronts if r['hinge']]
    for r in hinged:
        hinge_mark(ax, r)
        if r['hinge_angle'] and r['hinge'] in ('left', 'right'):
            left = r['hinge'] == 'left'
            ax.text(r['h0'] + 0.012 if left else r['h1'] - 0.012, (r['v0'] + r['v1']) / 2 - 0.06, f"{r['hinge_angle']}°", ha='left' if left else 'right', va='center',
                    fontsize=5.5, color='#333')
    inner = [r for r in fronts if r['inner']]
    for r in inner:
        a, b = r['inner']
        ax.add_patch(Rectangle((r['h0'] + INNER_INSET, a), r['h1'] - r['h0'] - 2 * INNER_INSET, b - a - INNER_INSET / 2, **INNER_DRAWER))
        ax.text((r['h0'] + r['h1']) / 2, (a + b - INNER_INSET / 2) / 2, f"inner drawer {r['inner_box']['box']}\n{r['inner_box']['inside']:g} inside", ha='center', va='center', fontsize=5, color=INNER_DRAWER['ec'])
    for what, (h0, h1), (v0, v1) in sorted({(r['houses'][0], tuple(r['houses'][1]), tuple(r['houses'][2])) for r in R if r['houses']}):
        ax.add_patch(Rectangle((h0 - H0, v0), h1 - h0, v1 - v0, **INNER_DRAWER))
        ax.text((h0 + h1) / 2 - H0, (v0 + v1) / 2, f'{what} behind the doors', ha='center', va='center', fontsize=5.5, color=INNER_DRAWER['ec'])
    gap_heights = {}        # each shadow gap height, dimensioned once, at the left end of the first gap of that height
    for r in R:
        if r['own'] and r['shadow_gap'] and r['v1'] > 0:
            key = tuple(round(v, 4) for v in r['shadow_gap'])
            gap_heights[key] = min(gap_heights.get(key, r['h0']), r['h0'])
    for (a, b), h in sorted(gap_heights.items()):
        dim_v(ax, a, b, max(h, 0) + 0.035, fs=5.5, tick=0.008)
    for (hh, vv, tx) in sh.get('elevation_labels', ()):
        ax.text(hh, vv, with_sheet_numbers(tx), fontsize=6.8, ha='center', va='center', color='#1b4f9c', weight='bold',
                bbox=dict(boxstyle='round,pad=0.25', fc='white', ec='#1b4f9c', lw=0.6))
    # horizontal chain
    cf = [r for r in fronts if r['v0'] < 2.65 and COL.get(r['m']) in ('#ffffff', '#dcbd8f', '#f3f3f1', '#cfe4ee') and r['h1'] - r['h0'] >= 0.1 and r['v1'] - r['v0'] >= 0.3]
    if cf:
        # A cupboard merged past a corner divides its doors evenly, off the modules below, so only its outer edges are marked.
        merged = [r for r in cf if r['merged']]
        outer = [min(r['h0'] for r in merged), max(r['h1'] for r in merged)] if merged else []
        br = merge([v for r in cf if not r['merged'] for v in (r['h0'] - 0.0015, r['h1'] + 0.0015)] + [v + 0.0015 * (1 if i else -1) for i, v in enumerate(outer)] + [0, W], 0.012)   # module edges = middle of the 3 mm gaps
    else:
        br = sorted(set([0, W] + [round(v, 4) for r in R if r['h1'] - r['h0'] <= 0.03 and r['v1'] - r['v0'] >= 0.5 for v in (r['h0'], r['h1'])]))
    segs = [(a, b) for a, b in zip(br, br[1:]) if b - a >= 0.015]
    if len(segs) > 1 and sh.get('module_chain', True):
        for a, b in segs:
            dim_h(ax, a, b, -0.17, txt=str(round((b - a) * 1000)), fs=6.8 if b - a > 0.2 else 5.5)
    dim_h(ax, 0, W, -0.36, txt=mm(W), fs=8.5)
    # heights ladder (above floor)
    labelled = [(v, label, across) for v, label, across in named_lines(sh['runs']) if v <= V1 + 1e-6 and any(abs(e - v) < ON_DOOR_LINE for r in R for e in (r['v0'], r['v1']))]
    # The floor of an open niche's lining rests on the unit below; its top is not a design line, the unit's top is.
    lining_floor = lambda r: any(c['kind'] == 'carcass' and abs(c['v1'] - r['v0']) < 0.001 and c['h0'] < r['h1'] and r['h0'] < c['h1'] for c in R)
    lines = [v for v, _, _ in labelled]
    prio = merge([r['v1'] for r in R if 0.015 <= r['v1'] - r['v0'] <= 0.065 and r['h1'] - r['h0'] >= 0.3 and r['kind'] not in NOT_SOLID and r['m'] != 'Black Steel'
                  and visible(r) and not lining_floor(r) and all(abs(r['v1'] - v) >= 0.045 or abs(r['v1'] - v) < 1e-6 for v in lines)] + [V1] + lines)
    # a front's edge sits half a gap inside its design line: the levels are the lines, the middle of each gap
    # the top of a front stopped under a beam, and the filler over it, follow the beam: to suit, so no level is given for them
    under_beam = lambda r: r['varies'] and r['v1'] < HT - ON_DOOR_LINE
    norm = merge([v for r in fronts for v, follows in ((r['v0'] - (0 if 'bottom' in r['no_gap'] else GAP_MM / 2000), r['beam_filler']),
                                                      (r['v1'] + (0 if 'top' in r['no_gap'] else GAP_MM / 2000), under_beam(r))) if not follows])
    _cab = [r for r in R if 'Cabinet' in r['o'] and 'Mirror' not in r['o'].replace('Mirror Cabinet', '') and r['kind'] != 'fitting']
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
        to_ceiling = closure and v >= V1 - 1e-6
        tight = to_ceiling and last > 0 and v - last < 0.2
        level = 'ceiling' if to_ceiling else 'door top' if closure and door_line and abs(v - HT) < ON_DOOR_LINE else mm(v)
        for line, label, across in labelled:
            if abs(v - line) < ON_DOOR_LINE:
                level += '  ' + label
                if across: ax.plot([-0.1, W + 0.03], [v, v], color='#1b4f9c', lw=0.6, ls=(0, (6, 3)))
        ax.text(xl + 0.02, v + (0.035 if tight else 0), level, fontsize=6.8, va='center', ha='left')
        if to_ceiling and last > 0:
            ax.annotate('', xy=(xl + 0.09, v - 0.012), xytext=(xl + 0.09, last + 0.012), arrowprops=dict(arrowstyle='<->', lw=0.5, color='#b3261e'))
            ax.text(xl + (0.3 if tight else 0.12), (v + last) / 2, 'strip to suit,\nmeasure on site' if tight else 'to suit,\nmeasure on site', fontsize=6, va='center', ha='left', color='#b3261e')
        last = v
    ax.text(xl + 0.02, V1 + 0.07, 'height above\nfinished floor', fontsize=6, ha='left', va='bottom')
    if not closure:      # an overall height to suit would only repeat the heights column
        dim_v(ax, 0, HT, -0.25, txt=mm(HT), fs=8.5)
    ax.text(-0.25, V1 + 0.3, f'ELEVATION, looking {FACING[view]}', fontsize=9, weight='bold', va='bottom')

    # plan
    ax2 = fig.add_axes([x_left, 0.90 - eh - ph_ - 0.005, pw, ph_])
    ax2.set_xlim(-pad, W + pad); ax2.set_ylim(DP + 0.3, -0.45); ax2.set_aspect('equal'); ax2.axis('off')
    for r in sorted(R, key=lambda r: r['v1']):
        if r['v0'] >= 0.95 or r['v1'] <= 0:
            continue
        ax2.add_patch(Rectangle((r['h0'], DP - r['d1']), r['h1'] - r['h0'], r['d1'] - r['d0'], fc='#f7f7f5' if r['kind'] in NOT_SOLID else COL.get(r['m'], '#dddddd'), ec='k', lw=0.5))
    hi = [r for r in R if r['v0'] >= 0.95 and r['kind'] not in NOT_SOLID and r['d1'] - r['d0'] >= 0.1 and r['h1'] - r['h0'] >= 0.1]
    for r in hi:
        ax2.add_patch(Rectangle((r['h0'], DP - r['d1']), r['h1'] - r['h0'], r['d1'] - r['d0'], fc='none', ec='#c0392b', lw=0.6, ls=(0, (4, 3))))
    if hi:
        ax2.text(W, DP + 0.08, 'red dashed = units above 950', fontsize=6.5, color='#c0392b', ha='right', va='top')
    for (hh, dd, tx) in sh.get('plan_labels', ()):
        ax2.text(hh, DP - dd, with_sheet_numbers(tx), fontsize=6.8, ha='center', va='center', color='#1b4f9c', weight='bold',
                 bbox=dict(boxstyle='round,pad=0.2', fc='white', ec='#1b4f9c', lw=0.6))
    for what, h0, h1, d0, d1 in sorted(bodies):
        ax2.add_patch(Rectangle((h0, DP - d1), h1 - h0, d1 - d0, fc='none', ec='k', lw=0.6, ls=(0, (4, 3))))
        ax2.text((h0 + h1) / 2, DP - (d0 + 0.25 * (d1 - d0)), FIXTURE_LABEL.get(what, what), fontsize=6.5, ha='center', va='center')
    if sh.get('freestanding'):      # its kickplate is set back on every side: show where, under the carcass
        for r in R:
            if r['kind'] == 'plinth':
                ax2.add_patch(Rectangle((r['h0'], DP - r['d1']), r['h1'] - r['h0'], r['d1'] - r['d0'], fc='none', ec='k', lw=0.6, ls=(0, (4, 3))))
    else:
        ax2.plot([-0.1, W + 0.1], [0, 0], color='k', lw=1.6)
        ax2.text(-0.12, 0, 'wall', fontsize=6.5, ha='right', va='center')
    dim_v(ax2, 0, DJ, -0.25, fs=8)
    ax2.text(0, -0.2, sh.get('plan_heading', 'PLAN, fronts at the bottom'), fontsize=9, weight='bold', va='bottom')

    # title block
    tb = fig.add_axes([0.815, 0.06, 0.165, 0.86]); tb.axis('off'); tb.set_xlim(0, 1); tb.set_ylim(0, 1)
    tb.add_patch(Rectangle((0, 0), 1, 1, fc='none', ec='k', lw=1, clip_on=False))
    tb.text(0.06, 0.96, PRINTED[sh['id']], fontsize=22, weight='bold', va='top')
    tb.text(0.06, 0.895, title, fontsize=11, weight='bold', va='top', wrap=True)
    tb.text(0.06, 0.80, f'Overall  {mm(W)} long x {mm(DJ)} deep' + (',\nheight to suit' if closure else f' x {mm(HT)} high'), fontsize=8, va='top')
    tb.texts[1].set_text(textwrap.fill(title, 30))
    tb.text(0.06, 0.985, SECTION_OF[sh['id']].upper(), fontsize=7, va='top', color='#555')
    wrapped = [textwrap.fill('- ' + with_sheet_numbers(n), 44, subsequent_indent='  ') for n in notes]
    used = {COL.get(r['m']) for r in R}
    lined = any(r['shadow_gap'] and COL.get(r['m']) == SHADOW_LINING for r in R)
    keys = sum(c in used for c, _ in LEGEND) + bool(hinged) + lined + bool(inner)
    notes_height = lambda line, gap: sum(line * (t.count('\n') + 1) + gap for t in wrapped)
    # Long notes would push the key into the fixed text below it (top at 0.2); only then are the notes set closer.
    fits = lambda line, gap: 0.75 - notes_height(line, gap) - 0.035 - 0.03 * keys >= 0.215
    # Only notes too long even when set closer are set smaller, wrapped wider to match.
    size = 7.0 if fits(0.015, 0.006) else 6.3
    if size < 7: wrapped = [textwrap.fill('- ' + with_sheet_numbers(n), 49, subsequent_indent='  ') for n in notes]
    line, gap = (0.0195, 0.010) if fits(0.0195, 0.010) else (0.015, 0.006) if size == 7 else (0.0135, 0.005)
    y = 0.75
    for t in wrapped:
        tb.text(0.06, y, t, fontsize=size, va='top')
        y -= line * (t.count('\n') + 1) + gap
    y = min(y, 0.52)
    tb.text(0.06, y, 'KEY', fontsize=8, weight='bold', va='top'); y -= 0.035
    for c, lab in LEGEND:
        if c in used:
            tb.add_patch(Rectangle((0.06, y - 0.018), 0.09, 0.018, fc=c, ec='k', lw=0.5))
            tb.text(0.19, y - 0.009, lab, fontsize=7, va='center')
            y -= 0.03
    if lined:
        tb.add_patch(Rectangle((0.06, y - 0.018), 0.09, 0.018, fc=SHADOW_LINING, ec='k', lw=0.5))
        tb.text(0.19, y - 0.009, 'Channel or gap lining, matt black', fontsize=7, va='center')
        y -= 0.03
    if hinged:
        tb.add_patch(Rectangle((0.06, y - 0.018), 0.09, 0.018, fc='white', ec='k', lw=0.5))
        for c in ((0.06, y - 0.018), (0.06, y)):
            tb.plot([c[0], 0.15], [c[1], y - 0.009], **HINGE_MARK)
        tb.text(0.19, y - 0.009, HINGE_KEY + ('; a flap opens up' if any(r['hinge'] == 'top' for r in hinged) else ''), fontsize=7, va='center')
        y -= 0.03
    if inner:
        tb.add_patch(Rectangle((0.06, y - 0.018), 0.09, 0.018, **INNER_DRAWER))
        tb.text(0.19, y - 0.009, 'Inner drawer behind the front', fontsize=7, va='center')
        y -= 0.03
    tb.text(0.06, 0.2, 'Numbers on each front: nominal\nsize, width x height (the front\nis 3 mm smaller for the gap).\nBottom row: module widths.\nRight side: heights above the\nfinished floor of this room.', fontsize=7.2, va='top')
    tb.text(0.06, 0.085, 'Design intent for pricing and shop\ndrawings. Sizes come from the 3D\nmodel; site measurements take\npriority.', fontsize=6.8, va='top', style='italic')
    tb.text(0.06, 0.018, f'House Murray, Geroskipou   |   {DATE}', fontsize=7, va='bottom')
    if details:
        section_details(fig, (x_left + pw + 0.06, 0.80), details, rows)      # clear of the heights column's labels
    pdf.savefig(fig)
    fig.savefig(os.path.join(outdir, f"{sh['id']}.png"), dpi=70)
    plt.close(fig)
    return dict(id=sh['id'], W=round(W, 3), D=round(DJ, 3), H='to suit' if closure else round(HT, 3), n=len(R), fronts=len(fronts))


if __name__ == '__main__':
    from joinery_rows import generate
    breaks = generate()[1]['breaks']
    if breaks:      # Mike: a sheet must not be issued with an ERROR on it
        sys.exit('not drawn: the specs break house rules\n' + '\n'.join(breaks))
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    rows = json.load(open(ROWS_FILE))['rows']
    only = sys.argv[2:] or None
    with PdfPages(os.path.join(out, 'Joinery drawings.pdf')) as pdf:
        if not only:
            fig = plt.figure(figsize=(16.54, 11.69))
            fig.text(0.06, 0.9, 'Joinery drawings', fontsize=30, weight='bold')
            fig.text(0.06, 0.865, f'House Murray, Geroskipou   |   {DATE}   |   design intent, not for manufacture', fontsize=11)
            y = 0.80
            fig.text(0.06, y, 'SHEETS', fontsize=11, weight='bold'); y -= 0.03
            for section in SECTIONS:
                fig.text(0.06, y, section['name'].upper(), fontsize=8.5, color='#555'); y -= 0.024
                for sheet_id in section['sheets']:
                    fig.text(0.06, y, PRINTED[sheet_id], fontsize=10, weight='bold'); fig.text(0.115, y, SHEETS[sheet_id]['title'], fontsize=10); y -= 0.024
                y -= 0.012
            x = 0.56; y = 0.80
            fig.text(x, y, 'NOTES', fontsize=11, weight='bold'); y -= 0.03
            for t in ['Each sheet covers one run: an elevation facing the run, with its plan below.',
                      'Numbers on a front give its nominal size, width x height. Fronts are drawn with a 3 mm gap.',
                      'The row under the elevation gives module widths; the long line gives the overall length.',
                      'Red dashed outlines on a plan are units above 950.',
                      '',
                      'Heights are measured from the finished floor of each room.',
                      'Above every door top there is a strip or closure, to suit, measure on site: by the joiner or the builder, to your detail.',
                      f'Door tops sit {mm(STRIP_HEIGHT)} below the ceiling or any beam over the unit, at most {mm(DOOR_TOP_MAX)} above the floor unless the sheet',
                      'says otherwise. Only the top row of doors follows the ceiling, and its sizes are marked to suit. Measure on site.',
                      'No ceiling heights are given. The line at the top of an elevation only marks where the strip ends.',
                      'Wall-to-wall sizes will move a little once the rooms are plastered and tiled. Our intent is to keep',
                      'the module sizes and take up the difference in the end fillers. Happy to discuss alternatives.',
                      '',
                      'Plinths are recessed, 100 high; black throughout.',
                      'Doors and drawers cover the carcass edges, with 3 mm gaps between fronts. Push-to-open unless noted.',
                      'Carcass construction (separate boxes or shared dividers) and hinge type are open for your recommendation.',
                      'Openings for appliances are shown as voids.',
                      'Handles, drawer runners and internal fittings are open for your recommendation.']:
                fig.text(x, y, t, fontsize=9.5); y -= 0.026
            pdf.savefig(fig); plt.close(fig)
        for sheet_id in sorted(SHEETS, key=PRINTED.get):
            if only and sheet_id not in only:
                continue
            print(sheet(pdf, out, SHEETS[sheet_id], rows))
