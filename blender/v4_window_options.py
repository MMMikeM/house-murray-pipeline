
import bpy
from mathutils import Vector
D = bpy.data
def _show(names, on):
    for n in names:
        o = D.objects.get(n)
        if o: o.hide_render = not on; o.hide_viewport = not on
def es_window(side):
    """En-suite window option: 'west' (0.6 x 1.2 in the shower) or 'north' (1.15 x 0.9 high-level over the WC)."""
    w = side == 'west'
    _show(['V4 ES West Wall Windowed', 'ES West Window', 'ES West Window Glass', 'V4 ES North Wall Solid'], w)
    _show(['V4 ES West Wall Solid', 'V4 ES North Wall Windowed', 'V4 ES North Window Frame', 'V4 ES North Window Glass'], not w)
def fb_window(sill=4.5, head=5.7, x0=8.95, x1=9.75):
    """Family bath south window: move the sill (world z; floor is 3.312). Head stays on the 5.7 line."""
    fw = D.objects['FF Walls']; M = fw.matrix_world; inv = M.inverted(); cur = None
    for v in fw.data.vertices:
        p = M @ v.co
        if x0 - 0.01 < p.x < x1 + 0.01 and -0.01 < p.y < 0.26 and 4.2 < p.z < head - 0.3: cur = p.z; break
    if cur is None: return None
    dz = sill - cur
    for v in fw.data.vertices:
        p = M @ v.co
        if x0 - 0.01 < p.x < x1 + 0.01 and -0.01 < p.y < 0.26 and abs(p.z - cur) < 0.005: p.z = sill; v.co = inv @ p
    fw.data.update(); mid = (cur + head) / 2
    for o in D.objects:
        if not o.name.startswith('FB Window') or '(old' in o.name: continue
        if 'Handle' in o.name:
            mw = o.matrix_world.copy(); mw.translation.z += dz / 2; o.matrix_world = mw; continue
        Mo = o.matrix_world; io = Mo.inverted()
        for v in o.data.vertices:
            p = Mo @ v.co
            if p.z < mid: p.z += dz; v.co = io @ p
        o.data.update()
    return dz
