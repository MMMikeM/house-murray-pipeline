"""Reflected ceiling plans A-301 (ground floor) / A-302 (first floor): beams, dropped ceilings, bulkheads, lights.
usage: python3 rcp_sheets.py outdir"""
import sys, json, os
sys.argv = [sys.argv[0], sys.argv[1] if len(sys.argv) > 1 else 'outR']
import build_sheets2 as B
import matplotlib.pyplot as plt
import house_font  # noqa: F401  pins Inter
from levels import FINISHED_FLOOR, CEILING
from joinery_sheets import PRINTED as JOINERY_SHEET
from matplotlib.patches import Rectangle, Circle
from matplotlib.backends.backend_pdf import PdfPages
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
D = json.load(open(f'{B.PREV}/rcp.json'))
LABEL_ROT = {'HALL and ENTRANCE dropped ceiling': (8.80, 5.19)}
MM = 1 / 25.4; W, H = 420, 297
BEAM = '#b3261e'; LIGHT = '#e08a00'
r10 = lambda v: f'{int(round(v * 100) * 10):,}'.replace(',', ' ')
# (label, box x0 y0 x1 y1, level above that storey's floor, hatch colour, note)
GF = dict(no='A-301', title='Ground floor: ceilings, beams and lights', ffl=FINISHED_FLOOR['GF'], soffit=2.70, slab=CEILING['ground floor slab'], tag='GF',
  zones=[('KITCHEN dropped ceiling', (1.2, 4.45, 5.6, 7.08), CEILING['kitchen'], '#cfe0f5', 'flush with beam soffit; LED slot set in'),
         ('BULKHEAD around beam', (3.7, 0.25, 4.7, 4.45), 2.70, '#cfe0f5', 'flush with beam soffit'),
         ('LIVING ceiling', (4.7, 0.25, 8.35, 4.45), CEILING['living'], '#e6f2d9', '250 above beam soffit'),
         ('MEDIA WALL', (8.35, 0.25, 8.8, 3.35), CEILING['ground floor slab'], '#e8e8e8', 'joinery closes to the slab; AC supply duct runs inside its top'),
         ('HALL and ENTRANCE dropped ceiling', [(8.6, 4.7, 10.35, 5.675), (8.35, 3.35, 10.35, 4.25), (8.6, 4.25, 10.35, 4.45)], CEILING['hall'], '#cfe0f5', 'flush with beam soffit'),
         ('WC ceiling', (8.6, 5.8, 10.35, 6.8), CEILING['wc'], '#cfe0f5', 'flush with beam soffit'),
         ('PORCH canopy (outside)', [(10.6, 4.7, 11.8, 7.055), (8.6, 7.055, 11.8, 7.655)], 2.99, '#dcdcdc', 'dark soffit'),
         ('OFFICE lowered ceiling, plain painted', [(10.6, 0.55, 13.95, 4.45), (9.05, 0.55, 10.6, 3.25)], CEILING['office'], '#f5e6cf', '100 above beam soffit; curtain tracks recessed, divider slot runs wall to wall')],
  slots=[(2.065, 4.725, 4.855, 6.83, 'LED slot'), (3.44, 4.713, 3.48, 5.713, 'island linear pendant 1000')],
  ac=dict(unit=(8.9, 3.45, 9.6, 4.2), ret=(8.95, 4.02, 9.55, 4.38), duct=[(8.42, 0.8, 8.76, 3.48), (8.76, 3.36, 8.9, 3.48)], sup=(8.35, 0.78, 8.35, 2.82)),
  lines=[(10.47, 0.55, 10.47, 3.25), (13.84, 2.08, 13.84, 3.82)],
  lights=[(9.45, 5.15, 0.15, 'globe pendant 300'), (2.47, 1.83, 0.20, 'pendant'), (3.37, 1.83, 0.20, 'pendant'), (10.80, 5.25, 0.07, 'downlight'), (10.80, 6.62, 0.07, 'downlight'), (7.04, 2.16, 0.30, 'disc 600'), (9.91, 1.73, 0.24, 'disc 480'), (12.12, 1.3, 0.28, 'pendant'), (9.95, 3.90, 0.15, 'disc 300'), (9.4, 6.3, 0.15, 'disc 300')],
  missing='Entrance: opal globe pendant 300, underside about 2 150, kept clear of the front door swing. Hall: ceiling disc, clear of the AC unit above. Back door wall lights are on the west elevation. Carport (off the sheet): two recessed LED lines in the soffit, full length, about 550 in from each side.',
  plain=[(2.0, 2.2, 'DINING: underside of slab,\nno false ceiling'), (6.9, 6.3, 'STAIR VOID')])
FF = dict(no='A-302', title='First floor: ceilings, beams and lights', ffl=FINISHED_FLOOR['FF'], soffit=2.69, slab=CEILING['first floor slab'], tag='Roof',
  zones=[('EN-SUITE ceiling', (1.2, 4.7, 3.25, 7.7), CEILING['en-suite'], '#e6f2d9', '90 above beam soffit'),
         ('FAMILY BATHROOM ceiling', (8.25, 0.25, 10.85, 3.25), CEILING['family bathroom'], '#f5e6cf', '40 below beam soffit'),
         ('PASSAGE ceiling', (4.1, 3.35, 10.35, 4.45), CEILING['passage'], '#cfe0f5', 'flush with beam soffit'),
         ('BULKHEAD over wardrobe', (3.35, 4.55, 3.95, 7.70), 2.69, '#cfe0f5', 'to suit, down to top of joinery'),
         ('BULKHEAD over wardrobe', (5.15, 4.55, 5.60, 7.70), 2.69, '#cfe0f5', 'to suit, down to top of joinery')],
  slots=[(0.30, -0.06, 13.90, 0.0, 'balcony uplight: LED strip in a pelmet on the wall, 300 below the soffit')], lines=[],
  lights=[(2.22, 5.57, 0.15, 'disc 300'), (2.22, 7.15, 0.15, 'disc 300'), (9.55, 2.24, 0.15, 'disc 300'), (9.55, 0.75, 0.15, 'disc 300'), (12.45, 2.09, 0.24, 'disc 480'),
          (9.4, 5.72, 0.19, 'disc 380'), (4.9, 3.9, 0.165, 'disc 330'), (7.35, 3.9, 0.165, 'disc 330'), (9.8, 3.9, 0.165, 'disc 330'), (4.55, 6.17, 0.19, 'disc 380'),
          (6.05, 1.7, 0.28, 'pendant'), (1.55, 2.68, 0.28, 'pendant'), (0.4, 2.68, 0.08, 'picture light'), (7.10, 6.60, 0.20, 'disc 400, stair head (roof)')],
  missing=('Balcony uplight: 24 V outdoor LED strip (sealed, about 4.8 W/m, 4000 K, dimmable) in a white aluminium pelmet about 60 deep with a drip edge, 300 below the soffit.',
           'Strip in a 60 deg lensed channel (e.g. ACA-P2LAU) tilted about 55 deg off vertical towards the balustrade, so it lights the soffit and not the wall.',
           'Pelmet fixings and cable conduit go in before the insulation and render; drivers indoors, fed from the middle or both ends. Walk-in LED strips are on the joinery drawings (%s, %s).' % (JOINERY_SHEET['walk-in-west'], JOINERY_SHEET['walk-in-east'])),
  plain=[(1.9, 1.2, 'BEDROOMS, WALK-IN, LAUNDRY:\nunderside of slab, no false ceiling'), (6.9, 5.3, 'STAIR VOID')])


def sheet(pdf, S, bs):
    g = B.prepare(bs)
    fig = plt.figure(figsize=(W * MM, H * MM)); TB = 32
    dw, dh = (B.X1 - B.X0) * 1000 / 50, (B.Y1 - B.Y0) * 1000 / 50
    left = (W - dw) / 2; bottom = 8 + TB + ((H - 16 - TB) - dh) / 2
    ax = fig.add_axes([left / W, bottom / H, dw / W, dh / H]); ax.set_xlim(B.X0, B.X1); ax.set_ylim(B.Y0, B.Y1); ax.axis('off')
    from shapely.geometry import box as _box
    from shapely.ops import unary_union as _uu
    for name, bxs, lv, fc, note in S['zones']:
        bxs = [bxs] if isinstance(bxs[0], (int, float)) else bxs          # one box, or several boxes drawn as one zone (label on the first)
        for p in B.P.polys_of(_uu([_box(*b) for b in bxs])):
            ax.add_patch(B.poly_patch(p, fc=fc, ec='#3b6ea5', lw=0.6, zorder=1))
        x0, y0, x1, y1 = bxs[0]
        small = (x1 - x0) <= 1.2 + 1e-6
        if name in LABEL_ROT:                      # placed by hand, rotated, where it covers no fitting
            lx, ly = LABEL_ROT[name]
            ax.text(lx, ly, f'{name}\n{r10(lv)} above floor\n{note}', ha='center', va='center', fontsize=4.6, rotation=90, zorder=9, linespacing=1.25,
                    bbox=dict(boxstyle='round,pad=0.12', fc='white', ec='none', alpha=0.8))
        elif small:
            ax.text((x0 + x1) / 2, (y0 + y1) / 2, f'{name}\n{r10(lv)} above floor\n{note}', ha='center', va='center', fontsize=4.6, rotation=90, zorder=9, linespacing=1.25)
        else:
            ax.text(x0 + 0.08, y0 + 0.08, f'{name}\n{r10(lv)} above floor\n{note}', ha='left', va='bottom', fontsize=5.4, zorder=9, linespacing=1.25,
                    bbox=dict(boxstyle='round,pad=0.15', fc='white', ec='none', alpha=0.8))
    for x, y, t in S['plain']:
        ax.text(x, y, t, ha='center', va='center', fontsize=5.6, color='#555', zorder=6)
    for p in B.P.polys_of(g['walls']):
        ax.add_patch(B.poly_patch(p, fc='#bdbdbd', ec='#444', lw=0.5, zorder=3))
    for p in B.P.polys_of(g['cols']):
        ax.add_patch(B.poly_patch(p, fc='#111', ec='#111', lw=0.5, zorder=4))
    for b in D['beams']:
        if not b['n'].endswith(S['tag']): continue
        x0, y0, z0, x1, y1, z1 = b['b']
        if (x1 - x0) < 0.02: x0 -= 0.125; x1 += 0.125
        if (y1 - y0) < 0.02: y0 -= 0.125; y1 += 0.125
        sof = z0 - S['ffl']; down = sof < S['slab'] - 0.1
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc='none', ec=BEAM, lw=0.9 if down else 0.5, ls=(0, (4, 2)) if down else (0, (1, 2)), zorder=5))
        lab = b['n'].split(' ')[0] + ('' if down else ' (in slab)')
        vert = (y1 - y0) > (x1 - x0)
        ax.text((x0 + x1) / 2, (y0 + y1) / 2, lab, ha='center', va='center', fontsize=4.4, color=BEAM, rotation=90 if vert else 0, zorder=7,
                bbox=dict(boxstyle='round,pad=0.1', fc='white', ec='none', alpha=0.85))
    for x0, y0, x1, y1, t in S['slots']:
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc='none', ec=LIGHT, lw=1.4, zorder=6))
        if (x1 - x0) < 0.2:
            ax.text(x1 + 0.08, (y0 + y1) / 2, t, fontsize=4.6, color=LIGHT, va='center', ha='left', rotation=90, zorder=7)
        else:
            ax.text(x0 + 0.08, y1 - 0.12, t, fontsize=4.6, color=LIGHT, va='top', zorder=7)
    for xa, ya, xb, yb in S['lines']:
        ax.plot([xa, xb], [ya, yb], color='#3b6ea5', lw=1.0, ls=(0, (5, 2)), zorder=6)
    AC = '#00838f'
    if S.get('ac'):
        a = S['ac']
        x0, y0, x1, y1 = a['unit']; ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc='none', ec=AC, lw=0.9, ls=(0, (3, 1.5)), zorder=8))
        ax.text((x0 + x1) / 2, y0 + 0.04, 'AC unit above', ha='center', va='bottom', fontsize=4.2, color=AC, zorder=9)
        x0, y0, x1, y1 = a['ret']; ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc='#d7f0f2', ec=AC, lw=0.8, hatch='////', zorder=8))
        ax.text(x1 + 0.05, (y0 + y1) / 2, 'return grille', ha='left', va='center', fontsize=4.2, color=AC, zorder=9)
        for x0, y0, x1, y1 in a['duct']:
            ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc='none', ec=AC, lw=0.6, ls=(0, (1.5, 1.5)), zorder=8))
        xa, ya, xb, yb = a['sup']; ax.plot([xa, xb], [ya, yb], color=AC, lw=2.2, zorder=9, solid_capstyle='butt')
        ax.text(xa - 0.06, (ya + yb) / 2, 'AC linear supply grille', ha='right', va='center', rotation=90, fontsize=4.2, color=AC, zorder=9)
    for x, y, r, t in S['lights']:
        ax.add_patch(Circle((x, y), r, fc='#fff3d6', ec=LIGHT, lw=0.9, zorder=7))
        ax.plot([x - r, x + r], [y, y], color=LIGHT, lw=0.4, zorder=8); ax.plot([x, x], [y - r, y + r], color=LIGHT, lw=0.4, zorder=8)
        ax.text(x, y - r - 0.07, t, ha='center', va='top', fontsize=4.2, color='#8a5200', zorder=8)
    for name, x, y in bs['labels']:
        pass
    fig.add_artist(Rectangle((8 / W, 8 / H), (W - 16) / W, (H - 16) / H, fill=False, lw=1.2, transform=fig.transFigure))
    fig.add_artist(Rectangle((8 / W, 8 / H), (W - 16) / W, TB / H, fill=False, lw=0.9, transform=fig.transFigure))
    T = lambda x, y, s, size, w='normal', **k: fig.text(x / W, y / H, s, fontsize=size, weight=w, va='top', **k)
    T(12, 8 + TB - 4, 'House Murray', 11, 'bold'); T(12, 8 + TB - 10, 'Geroskipou, Paphos', 7.5)
    T(12, 8 + TB - 17, S['title'], 11, 'bold'); T(12, 8 + TB - 24, f"Sheet {S['no']}   First issue   Scale 1:50 at A3   {B.DATE}", 7)
    notes = ['Reflected ceiling plan: the ceiling drawn as if seen in a mirror on the floor. North is up, same as the floor plans.',
             f"Red dashed = cast beam hanging below the slab. Beam soffit is about {r10(S['soffit'])} above the finished floor and is the datum for this sheet.",
             'Dropped ceilings and bulkheads are set out from the beam soffit as built rather than the floor, so heights above floor are approximate.',
             'Red dotted = beam within the slab depth (nothing shows below). Blue dashed line = recessed curtain track.',
             'Orange = light fitting, indicative position. All lamps 4000 K.', *([S['missing']] if isinstance(S['missing'], str) else S['missing']),
             'Bulkheads over tall joinery are on the joinery drawings.'] + (['Teal = air conditioning: ducted indoor unit above the hall ceiling, return grille in the hall ceiling, supply duct inside the media wall, linear supply grille on its living-room face. Positions indicative.'] if S.get('ac') else [])
    for i, n in enumerate(notes):
        T(150, 8 + TB - 2.6 - i * 3.15, n, 5.4)
    pdf.savefig(fig); fig.savefig(f"{OUT}/{S['no']}.png", dpi=110); plt.close(fig)


with PdfPages(f'{OUT}/Ceiling plans (draft).pdf') as pdf:
    sheet(pdf, GF, B.SHEETS[0]); sheet(pdf, FF, B.SHEETS[1])
print('ok')
