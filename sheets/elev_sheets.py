"""Dimensioned elevations: rendered ortho view + opening tags (size, sill and head above that storey's slab).
usage: python3 elev_sheets.py <image dir> <out pdf>
"""
import sys, os
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt, matplotlib.patheffects as pe
import house_font  # noqa: F401  pins Inter
from levels import SLAB_TOP
from matplotlib.patches import Rectangle
from matplotlib.backends.backend_pdf import PdfPages
from PIL import Image
from issue import DATE
ASPECT = 1500 / 2400
# camera: centre (x, y, z), ortho scale, u = horizontal world coordinate mapped left->right
CAMS = {
    'N': dict(img='e_n', c=(4.9, 20.0, 4.938), s=20.5, u=lambda x, y: -(x - 4.9), title='North elevation', no='A-201'),
    'E': dict(img='e_e', c=(25.0, 3.4, 4.925), s=18.0, u=lambda x, y: (y - 3.4), title='East elevation (street side, front door)', no='A-202'),
    'S': dict(img='e_s', c=(7.1, -8.0, 5.85), s=19.5, u=lambda x, y: (x - 7.1), title='South elevation (garden side)', no='A-203'),
    'W': dict(img='e_w', c=(-8.0, 3.4, 4.925), s=18.0, u=lambda x, y: -(y - 3.4), title='West elevation (carports and boundary wall not shown)', no='A-204'),
}
GF, FF = SLAB_TOP['GF'], SLAB_TOP['FF']
ROOF_SLAB_TOP = 6.6
# (name, facade, a0, a1, z0, z1, storey datum, kind)
OPEN = [
    ('Kitchen window', 'N', 1.872, 5.048, 1.07, 1.98, GF, 'w'),
    ('WC window', 'N', 8.60, 10.35, 1.2, 2.4, GF, 'w'),
    ('Stair glazing', 'N', 5.853, 8.35, 0.1, 2.7, GF, 'w'),
    ('Stair glazing', 'N', 5.853, 8.35, 3.4, 6.0, FF, 'w'),
    ('Stair head glazing', 'N', 5.853, 8.35, 6.65, 8.85, ROOF_SLAB_TOP, 'w'),
    ('Walk-in window', 'N', 4.052, 5.048, 3.4, 6.0, FF, 'w'),
    ('En-suite window', 'N', 1.872, 2.94, 4.675, 6.0, FF, 'w'),
    ('Office window', 'E', 2.23, 3.63, 0.9, 2.4, GF, 'w'),
    ('Front door', 'E', 4.70, 5.60, 0.0, 2.4, GF, 'd'),
    ('Guest room window', 'E', 2.93, 3.63, 4.2, 5.7, FF, 'w'),
    ('Laundry window', 'E', 4.70, 6.10, 4.2, 5.7, FF, 'w'),
    ('Dining slider', 'S', 0.95, 3.70, 0.0, 2.4, GF, 'd'),
    ('Living slider', 'S', 4.70, 8.80, 0.0, 2.4, GF, 'd'),
    ('Office garden door', 'S', 9.05, 10.35, 0.0, 2.4, GF, 'd'),
    ('Office slider', 'S', 11.10, 13.60, 0.0, 2.4, GF, 'd'),
    ('Master slider', 'S', 0.952, 3.702, 3.3, 5.7, FF, 'd'),
    ('Kids\' room slider', 'S', 4.70, 6.90, 3.3, 5.7, FF, 'd'),
    ('Bathroom window', 'S', 8.95, 9.75, 3.4, 5.7, FF, 'w'),
    ('Guest room slider', 'S', 11.10, 13.60, 3.3, 5.7, FF, 'd'),
    ('Back door', 'W', 2.765, 3.765, 0.0, 2.4, GF, 'd'),
    ('En-suite window', 'W', 4.70, 5.30, 4.5, 5.7, FF, 'w'),
]
ALIGN_C = '#1f6fd1'
# frame dividers per opening (mullion positions along the wall, transom heights), from the model's window system
DIV = {('Kitchen window', 'N'): ((2.94, 3.98), ()), ('WC window', 'N'): ((9.20,), ()), ('Walk-in window', 'N'): ((), (4.70,)),
       ('En-suite window', 'N'): ((2.406,), ()), ('Stair glazing', 'N'): ((6.694, 7.509), ()), ('Stair head glazing', 'N'): ((6.694, 7.509), ()),
       ('Office window', 'E'): ((2.93,), ()), ('Laundry window', 'E'): ((5.40,), ()),
       ('Office garden door', 'S'): ((9.95,), ()), ('Bathroom window', 'S'): ((), (4.70,))}
HALO = [pe.withStroke(linewidth=2.4, foreground='white')]
r10 = lambda v: int(round(v * 100)) * 10


def sheet(pdf, f, imgdir):
    cam = CAMS[f]
    fig = plt.figure(figsize=(16.54, 11.69))
    im = Image.open(os.path.join(imgdir, cam['img'] + '.jpg'))
    asp = im.height / im.width
    W = cam['s']; H = W * asp
    hh = 0.94 * 16.54 * asp / 11.69
    ax = fig.add_axes([0.03, 0.16 + (0.83 - hh) / 2 if hh < 0.83 else 0.16, 0.94, hh])
    ax.imshow(im, extent=(-W / 2, W / 2, cam['c'][2] - H / 2, cam['c'][2] + H / 2), interpolation='lanczos')
    ax.set_xlim(-W / 2, W / 2); ax.set_ylim(cam['c'][2] - H / 2, cam['c'][2] + H / 2); ax.axis('off')
    ax.add_patch(Rectangle((-W / 2, cam['c'][2] - H / 2), W, -0.3 - (cam['c'][2] - H / 2), fc='white', ec='none', zorder=3))   # below ground: nothing to show
    ax.plot([-W / 2, W / 2], [-0.3, -0.3], color='#555', lw=0.8, zorder=4)
    # alignments: opening edges and frame dividers (mullions, transoms) that line up, on stacked or side-by-side openings
    ops = []
    for o in OPEN:
        if o[1] != f:
            continue
        m, t = DIV.get((o[0], o[1]), ((), ()))
        ua, ub = sorted((cam['u'](o[2], o[2]), cam['u'](o[3], o[3])))
        ops.append(dict(n=o[0], u=(ua, ub), z=(o[4], o[5]), d=o[6], mu=[cam['u'](x, x) for x in m], tz=list(t)))
    tol, tol_div, ext = 0.006, 0.03, 0.25
    def hits(edges_a, divs_a, edges_b, divs_b):
        out = set()
        for x in edges_a:
            if any(abs(x - y) < tol for y in edges_b) or any(abs(x - y) < tol_div for y in divs_b): out.add(round(x, 3))
        for x in divs_a:
            for y in edges_b:
                if abs(x - y) < tol_div: out.add(round(y, 3))          # draw on the opening edge, not the divider centreline
            if any(abs(x - y) < tol for y in divs_b): out.add(round(x, 3))
        return out
    for i, A in enumerate(ops):
        for B in ops[i + 1:]:
            (ua, ub), (z0, z1) = A['u'], A['z']; (va, vb), (w0, w1) = B['u'], B['z']
            stair = A['n'].startswith('Stair') and B['n'].startswith('Stair')   # stacked stair glazing: obvious, not marked
            if (w0 >= z1 - 1e-6 or z0 >= w1 - 1e-6) and not stair:          # stacked: vertical lines
                lo, hi = (z1, w0) if w0 >= z1 - 1e-6 else (w1, z0)
                for u in hits((ua, ub), A['mu'], (va, vb), B['mu']):
                    ax.plot([u, u], [lo - ext, hi + ext], color=ALIGN_C, lw=1.6, ls=(0, (2.0, 1.8)), zorder=4.5)
            if f != 'S' and (vb <= ua + 1e-6 or ub <= va + 1e-6):         # side by side: horizontal lines (none on the south: all heads are the standard 2 400)
                l, r_ = (vb, ua) if vb <= ua + 1e-6 else (ub, va)
                ea = [z for z in (z0, z1) if abs(z - A['d']) > 0.01]; eb = [z for z in (w0, w1) if abs(z - B['d']) > 0.01]
                for z in hits(ea, A['tz'], eb, B['tz']):
                    ax.plot([l - ext, r_ + ext], [z, z], color=ALIGN_C, lw=1.6, ls=(0, (2.0, 1.8)), zorder=4.5)
    for name, fac, a0, a1, z0, z1, dat, kind in OPEN:
        if fac != f:
            continue
        ua, ub = sorted((cam['u'](a0, a0), cam['u'](a1, a1)))
        ax.add_patch(Rectangle((ua, z0), ub - ua, z1 - z0, fc='none', ec='#d0021b', lw=0.9))
        w, h = r10(a1 - a0), r10(z1 - z0)
        sill, head = r10(z0 - dat), r10(z1 - dat)
        l2 = f'floor to {head}' if sill == 0 else f'sill {sill}  head {head}'
        ax.text((ua + ub) / 2, z0 - 0.08, f'{name}\n{w} x {h}\n{l2}', ha='center', va='top', fontsize=7.4, color='#111', linespacing=1.25,
                bbox=dict(boxstyle='round,pad=0.25', fc='white', ec='#d0021b', lw=0.6, alpha=0.93), zorder=5)
    fig.text(0.03, 0.115, cam['title'], fontsize=17, weight='bold')
    fig.text(0.03, 0.09, f"Sheet {cam['no']}   First issue   {DATE}   House Murray, Geroskipou, Paphos", fontsize=8.5)
    notes = ['Red boxes are structural openings. Each tag gives width x height, then sill and head.',
             'Sill and head are above slab: measured from the top of that storey\'s slab.',
             'Finished floor = slab + floor build-up, to the contractor\'s detail.',
             'Stair head glazing on the roof is measured from the top of the roof slab.',
             'Blue dotted lines: opening edges, sills and heads that line up with each other.',
             'Rendered view is for intent only.']
    for i, n in enumerate(notes):
        fig.text(0.64, 0.092 - i * 0.016, n, fontsize=7.4)
    p = sys.argv[2].replace('.pdf', f'_{f}.png')
    fig.savefig(p, dpi=200)
    plt.close(fig)
    return p


if __name__ == '__main__':
    pages = [Image.open(sheet(None, f, sys.argv[1])).convert('RGB') for f in 'NESW']
    pages[0].save(sys.argv[2], save_all=True, append_images=pages[1:], resolution=200.0, quality=90)   # JPEG pages keep the PDF small
