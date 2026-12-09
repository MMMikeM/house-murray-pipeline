# RETIRED: do not run. The kitchen is built by blender/joinery_builder.py from specs/; it rebuilds the hand-made kitchen wall units, now retired.
# See docs/model_restructure.md.

import bpy
def build_wall_units(ns, mode='open'):
    """Kitchen C stepped uppers, rev 3: oak tier meets the white tier (no shadow gap), oak doors drop 20 mm
    below the carcass to hide the LED line, open corner shelves have no mid shelf and no end panel on the
    window side, north white run in six 56 cm doors."""
    W, G, OAK, ST = 0, 1, 3, 5; g = 0.002; B = []
    bx = lambda *a: B.append(a)
    def doors_y(xf0, xf1, ys, z0, z1, mi):
        for a, b in zip(ys, ys[1:]): bx(xf0, xf1, a + g, b - g, z0, z1, mi)
    def doors_x(yf0, yf1, xs, z0, z1, mi):
        for a, b in zip(xs, xs[1:]): bx(a + g, b - g, yf0, yf1, z0, z1, mi)
    WZ0, WZ1 = 1.984, 2.699
    OT = 1.984                  # oak tier top = white tier underside
    OZ0, OZ1 = 1.43, OT - 0.003  # oak fronts: 20 mm below the carcass, up to the white tier
    def oak_box(x0, x1, y0, y1):
        bx(x0, x1, y0, y1, 1.45, 1.458, OAK); bx(x0, x1, y0, y1, 1.458, OT - 0.008, G); bx(x0, x1, y0, y1, OT - 0.008, OT, OAK)
    # white tier: west, north (six equal doors, joint on the sink centre), east
    bx(1.20, 1.78, 5.09, 7.695, 1.984, 1.992, W); bx(1.20, 1.78, 5.09, 7.695, 1.992, 2.70, G)
    doors_y(1.78, 1.80, [5.09, 5.69, 6.09, 6.49, 6.795, 7.095], WZ0, WZ1, W); bx(1.78, 1.80, 5.09, 7.095, 2.70, 3.0, W)
    bx(1.78, 5.14, 7.115, 7.695, 1.984, 1.992, W); bx(1.78, 5.14, 7.115, 7.695, 1.992, 2.70, G)
    doors_x(7.095, 7.115, [1.78, 2.34, 2.90, 3.46, 4.02, 4.58, 5.14], WZ0, WZ1, W); bx(1.78, 5.14, 7.095, 7.115, 2.70, 3.0, W)
    bx(5.14, 5.72, 5.96, 7.695, 1.984, 1.992, W); bx(5.14, 5.72, 5.96, 7.695, 1.992, 2.70, G)
    doors_y(5.12, 5.14, [5.96, 6.3775, 6.795, 7.095], WZ0, WZ1, W); bx(5.12, 5.14, 5.96, 7.095, 2.70, 3.0, W)
    # oak tier, west: closed + hood, divider
    for y0, y1 in [(5.09, 5.69), (6.49, 6.995)]: bx(1.20, 1.51, y0, y1, 1.45, 1.458, OAK)
    bx(1.20, 1.51, 5.69, 6.49, 1.45, 1.458, ST); bx(1.20, 1.51, 5.09, 6.995, 1.458, OT - 0.008, G); bx(1.20, 1.51, 5.09, 6.995, OT - 0.008, OT, OAK)
    bx(1.51, 1.53, 5.09 + g, 5.69 - g, OZ0, OZ1, OAK)
    bx(1.51, 1.53, 5.69 + g, 6.49 - g, 1.45, 1.60, ST); bx(1.51, 1.53, 5.69 + g, 6.09 - g, 1.604, OZ1, OAK); bx(1.51, 1.53, 6.09 + g, 6.49 - g, 1.604, OZ1, OAK)
    bx(1.51, 1.53, 6.49 + g, 6.995 - g, OZ0, OZ1, OAK)
    bx(1.20, 1.53, 6.995, 7.013, 1.45, OT, OAK); bx(1.51, 1.53, 6.995, 7.013, OZ0, 1.45, OAK)
    # oak tier, east: closed, divider
    oak_box(5.41, 5.72, 5.96, 6.995); doors_y(5.39, 5.41, [5.96, 6.4775, 6.995], OZ0, OZ1, OAK)
    bx(5.39, 5.72, 6.995, 7.013, 1.45, OT, OAK); bx(5.39, 5.41, 6.995, 7.013, OZ0, 1.45, OAK)
    # open corner shelves: bottom shelf (with 20 mm front downstand over the LED) and top board only, open to the window
    for z0, z1 in [(1.45, 1.48), (OT - 0.03, OT)]:
        bx(1.20, 1.53, 7.013, 7.365, z0, z1, OAK); bx(1.20, 1.872, 7.365, 7.695, z0, z1, OAK)
        bx(5.39, 5.72, 7.013, 7.365, z0, z1, OAK); bx(5.048, 5.72, 7.365, 7.695, z0, z1, OAK)
    bx(1.51, 1.53, 7.013, 7.365, OZ0, 1.45, OAK); bx(1.51, 1.872, 7.365, 7.385, OZ0, 1.45, OAK)
    bx(5.39, 5.41, 7.013, 7.365, OZ0, 1.45, OAK); bx(5.048, 5.41, 7.365, 7.385, OZ0, 1.45, OAK)
    o = ns['boxes_obj']('V4 Kitchen Wall Units', B, 'DV2 Kitchen', ['Matt White Joinery', 'Gap Shadow', 'Black Glass', 'Oak', 'Calacatta Marble', 'Appliance Steel'])
    ns['worlduv'](o); me = o.data
    gl = me.uv_layers.get('GrainUV') or me.uv_layers.new(name='GrainUV')
    srcuv = me.uv_layers['UVMap'].data
    for i, l in enumerate(gl.data): l.uv = srcuv[i].uv
    me.uv_layers.active = me.uv_layers['UVMap']
    return o
