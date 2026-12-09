# RETIRED: do not run. The kitchen is built by blender/joinery_builder.py from specs/; its lights now live in 'Kitchen - Lighting' (COLL points there); it was written for the old units.
# See docs/model_restructure.md.

import bpy, bmesh, math
from mathutils import Vector, Matrix
COLL = 'Kitchen - Lighting'; LMW = 683.0; CEIL = 2.70; BOARD = 0.0125
VIS_K = 0.10          # camera rays see the diffusers at this fraction; the light they cast is unchanged
GAP = 0.018; H = 0.01
SX0, SY, SX1 = 1.80 + 0.275, 7.095 - 0.275, 5.12 - 0.275
SS = 4.725            # slot legs stop 25 mm short of beam D4's north face (4.70): end caps stay in the void
CX0, CX1, CY0, CY1 = 2.91 - 0.225, 4.01 + 0.225, 4.70, 5.975 + 0.225   # coffer opening
LIP, LEDGE, CZ = 0.015, 0.135, CEIL + 0.15
ISL_TOP = 0.92
def coll():
    c = bpy.data.collections.get(COLL)
    if not c: c = bpy.data.collections.new(COLL); bpy.context.scene.collection.children.link(c)
    return c
def principled(name, base, rough, metallic=0.0, spec=None):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); b = nt.nodes.new('ShaderNodeBsdfPrincipled')
    b.inputs['Base Color'].default_value = (*base, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metallic
    if spec is not None and 'Specular IOR Level' in b.inputs: b.inputs['Specular IOR Level'].default_value = spec
    nt.links.new(b.outputs[0], out.inputs['Surface']); return m
def emitter(name, lm_per_m2, one_sided=False):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); N = nt.nodes; L = nt.links.new
    out = N.new('ShaderNodeOutputMaterial'); b = N.new('ShaderNodeBsdfPrincipled'); b.name = 'EMIT'
    b.inputs['Base Color'].default_value = (0.82, 0.82, 0.80, 1); b.inputs['Roughness'].default_value = 0.45
    bb = N.new('ShaderNodeBlackbody'); bb.inputs['Temperature'].default_value = 3000; L(bb.outputs[0], b.inputs['Emission Color'])
    s = N.new('ShaderNodeValue'); s.name = 'STRENGTH'; base = lm_per_m2 / LMW; s.outputs[0].default_value = base
    lp = N.new('ShaderNodeLightPath'); k = N.new('ShaderNodeMath'); k.operation = 'MULTIPLY_ADD'; k.name = 'VISK'
    k.inputs[1].default_value = VIS_K - 1.0; k.inputs[2].default_value = 1.0; L(lp.outputs['Is Camera Ray'], k.inputs[0])
    mul = N.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; L(s.outputs[0], mul.inputs[0]); L(k.outputs[0], mul.inputs[1])
    L(mul.outputs[0], b.inputs['Emission Strength'])
    if one_sided:
        geo = N.new('ShaderNodeNewGeometry'); mix = N.new('ShaderNodeMixShader'); blk = N.new('ShaderNodeBsdfDiffuse')
        blk.inputs['Color'].default_value = (0.03, 0.03, 0.03, 1)
        L(geo.outputs['Backfacing'], mix.inputs['Fac']); L(b.outputs[0], mix.inputs[1]); L(blk.outputs[0], mix.inputs[2]); L(mix.outputs[0], out.inputs['Surface'])
    else:
        L(b.outputs[0], out.inputs['Surface'])
    m['base_strength'] = base; return m
def set_visk(k):
    for m in bpy.data.materials:
        if m.name.startswith('KL ') and m.node_tree and 'VISK' in m.node_tree.nodes: m.node_tree.nodes['VISK'].inputs[1].default_value = k - 1.0
def rects_minus(f, holes):
    x0, x1, y0, y1 = f
    xs = sorted({x0, x1, *[h[0] for h in holes], *[h[1] for h in holes]}); xs = [x for x in xs if x0 <= x <= x1]
    ys = sorted({y0, y1, *[h[2] for h in holes], *[h[3] for h in holes]}); ys = [y for y in ys if y0 <= y <= y1]
    out = []
    for j in range(len(ys) - 1):
        row = []; cy = (ys[j] + ys[j + 1]) / 2
        for i in range(len(xs) - 1):
            cx = (xs[i] + xs[i + 1]) / 2
            if any(h[0] < cx < h[1] and h[2] < cy < h[3] for h in holes): continue
            if row and abs(row[-1][1] - xs[i]) < 1e-9: row[-1][1] = xs[i + 1]
            else: row.append([xs[i], xs[i + 1]])
        out += [(a, b, ys[j], ys[j + 1]) for a, b in row]
    return out
def remove(name):
    o = bpy.data.objects.get(name)
    if o: bpy.data.objects.remove(o, do_unlink=True)
def strips(name, specs, matn, c):
    """specs: (p0, p1, centre_offset_vec, normal) -> 15 mm wide planes along p0->p1, tilted to 'normal'"""
    remove(name); me = bpy.data.meshes.new(name); bm = bmesh.new()
    for (p0, p1, n) in specs:
        p0, p1, n = Vector(p0), Vector(p1), Vector(n).normalized(); t = (p1 - p0).normalized(); w = n.cross(t).normalized() * 0.0075
        vs = [bm.verts.new(p) for p in (p0 - w, p1 - w, p1 + w, p0 + w)]
        f = bm.faces.new(vs)
        f.normal_update()
        if f.normal.dot(n) < 0: f.normal_flip()
    bm.to_mesh(me); bm.free(); me.materials.append(bpy.data.materials[matn])
    o = bpy.data.objects.new(name, me); c.objects.link(o); return o
def disc(name, r, z0, z1, centres, matn, c):
    remove(name); me = bpy.data.meshes.new(name); bm = bmesh.new()
    for (x, y) in centres:
        res = bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=r, radius2=r, depth=z1 - z0)
        bmesh.ops.translate(bm, verts=res['verts'], vec=(x, y, (z0 + z1) / 2))
    bm.to_mesh(me); bm.free(); me.materials.append(bpy.data.materials[matn])
    o = bpy.data.objects.new(name, me); c.objects.link(o); return o
def materials():
    principled('KL Ceiling Matte', (0.86, 0.86, 0.85), 1.0, spec=0.0)
    if 'KL Pendant Black' not in bpy.data.materials: principled('KL Pendant Black', (0.015, 0.015, 0.015), 0.55)
    if 'KL Pendant Satin Brass' not in bpy.data.materials: principled('KL Pendant Satin Brass', (0.80, 0.61, 0.36), 0.32, metallic=1.0)
    emitter('KL Slot', 1000 / 0.020); emitter('KL Undercab', 1000 / 0.012); emitter('KL Undercab Window', 2000 / 0.012)
    emitter('KL Nook', 500 / 0.012); emitter('KL Plinth', 250 / 0.012)
    emitter('KL Pendant Down', 3400 / (0.996 * 0.039)); emitter('KL Pendant Up', 1400 / (0.996 * 0.039))
    emitter('KL Coffer', 400 / 0.015, one_sided=True)
def build_ceiling(ns, coffer):
    c = coll(); z0, z1 = CEIL, CEIL + BOARD
    field = (1.80 + GAP, 5.12 - GAP, 4.47, 7.095 - GAP)
    slot = [(SX0 - H, SX0 + H, SS, SY - H), (SX0 - H, SX1 + H, SY - H, SY + H), (SX1 - H, SX1 + H, SS, SY - H)]
    holes = list(slot) + ([(CX0 - LIP, CX1 + LIP, CY0, CY1 + LIP)] if coffer else [])
    B = [(a, b, cc, d, z0, z1, 0) for (a, b, cc, d) in rects_minus(field, holes)]
    B += [(1.20, 1.80, 4.47, 4.70, z0, z1, 0), (5.12, 5.60, 4.47, 4.70, z0, z1, 0), (1.20, 5.60, 4.45, 4.47, CEIL, 3.0, 0)]
    if coffer:
        lt = CEIL + 0.06; W0, W1, N1 = CX0 - LIP - LEDGE, CX1 + LIP + LEDGE, CY1 + LIP + LEDGE
        B += [(CX0 - LIP, CX0, CY0, CY1 + LIP, CEIL, lt, 0), (CX1, CX1 + LIP, CY0, CY1 + LIP, CEIL, lt, 0), (CX0, CX1, CY1, CY1 + LIP, CEIL, lt, 0)]
        B += [(W0 - 0.01, W0, CY0, N1, z1, CZ, 0), (W1, W1 + 0.01, CY0, N1, z1, CZ, 0), (W0 - 0.01, W1 + 0.01, N1, N1 + 0.01, z1, CZ, 0)]
        B += [(W0 - 0.01, W1 + 0.01, CY0 - 0.01, CY0, z1, CZ, 0)]                      # beam face = fourth wall
        B += [(W0 - 0.01, W1 + 0.01, CY0 - 0.01, N1 + 0.01, CZ, CZ + 0.01, 0)]         # coffer ceiling
    ns['boxes_obj']('KL Ceiling', B, COLL, ['KL Ceiling Matte'])
    G = [(1.80, 1.80 + GAP, 4.47, 7.095, z1, CEIL + 0.02, 0), (5.12 - GAP, 5.12, 4.47, 7.095, z1, CEIL + 0.02, 0), (1.80 + GAP, 5.12 - GAP, 7.095 - GAP, 7.095, z1, CEIL + 0.02, 0)]
    G += [(a, b, cc, d, z1, z1 + 0.005, 0) for (a, b, cc, d) in slot]
    ns['boxes_obj']('KL Ceiling Gaps', G, COLL, ['Gap Shadow'])
    ns['boxes_obj']('KL Slot', [(a, b, cc, d, CEIL, CEIL + 0.0005, 0) for (a, b, cc, d) in slot], COLL, ['KL Slot'])
    if coffer:
        zc = CEIL + 0.06 - 0.0053 - 0.004       # top edge of the 45-degree strip just under the lip top
        s2 = 1 / math.sqrt(2); off = 0.035
        strips('KL Coffer Strips', [((CX0 - LIP - off, CY0 + 0.02, zc), (CX0 - LIP - off, CY1 + LIP + off, zc), (s2, 0, s2)),
                                    ((CX1 + LIP + off, CY0 + 0.02, zc), (CX1 + LIP + off, CY1 + LIP + off, zc), (-s2, 0, s2)),
                                    ((CX0 - LIP - off, CY1 + LIP + off, zc), (CX1 + LIP + off, CY1 + LIP + off, zc), (0, -s2, s2))], 'KL Coffer', c)
    else:
        remove('KL Coffer Strips')
def build_pendant(ns, cy, ceil_z):
    c = coll(); cx = 3.46; pz0 = ISL_TOP + 0.78; pz1 = pz0 + 0.023; pl, pw = 0.996, 0.039
    fin = bpy.data.objects['KL Pendant Bar'].material_slots[0].material.name if 'KL Pendant Bar' in bpy.data.objects else 'KL Pendant Black'
    ns['boxes_obj']('KL Pendant Bar', [(cx - 0.0215, cx + 0.0215, cy - 0.5, cy + 0.5, pz0, pz1, 0)], COLL, [fin])
    ns['boxes_obj']('KL Pendant Down', [(cx - pw / 2, cx + pw / 2, cy - pl / 2, cy + pl / 2, pz0 - 0.0005, pz0, 0)], COLL, ['KL Pendant Down'])
    ns['boxes_obj']('KL Pendant Up', [(cx - pw / 2, cx + pw / 2, cy - pl / 2, cy + pl / 2, pz1, pz1 + 0.0005, 0)], COLL, ['KL Pendant Up'])
    ys = [cy - 0.5 + 0.12, cy + 0.5 - 0.12]
    ns['boxes_obj']('KL Pendant Cables', [(cx - 0.00075, cx + 0.00075, y - 0.00075, y + 0.00075, pz1 + 0.0005, ceil_z - 0.008, 0) for y in ys], COLL, ['KL Pendant Black'])
    disc('KL Pendant Canopies', 0.025, ceil_z - 0.008, ceil_z, [(cx, y) for y in ys], 'KL Pendant Black', c)
def build_lines(ns):
    u = 0.006; zo = 1.45; zw = 1.984
    U = [(1.44 - u, 1.44 + u, 5.09, 5.69, zo - 0.0005, zo, 0), (1.44 - u, 1.44 + u, 6.59, 7.455 - u, zo - 0.0005, zo, 0),
         (1.44 - u, 1.95, 7.455 - u, 7.455 + u, zo - 0.0005, zo, 0),
         (5.48 - u, 5.48 + u, 5.99, 7.455 - u, zo - 0.0005, zo, 0), (4.97, 5.48 + u, 7.455 - u, 7.455 + u, zo - 0.0005, zo, 0)]
    ns['boxes_obj']('KL Undercab Lines', U, COLL, ['KL Undercab'])
    ns['boxes_obj']('KL Undercab Window', [(1.95, 4.97, 7.185 - u, 7.185 + u, zw - 0.0005, zw, 0)], COLL, ['KL Undercab Window'])
SCHEMES = {'A': dict(coffer=False, cy=5.19, ceil=CEIL), 'Ba': dict(coffer=True, cy=5.19, ceil=CZ), 'Bb': dict(coffer=True, cy=(CY0 + CY1) / 2, ceil=CZ)}
def set_scheme(ns, s):
    d = SCHEMES[s]; build_ceiling(ns, d['coffer']); build_pendant(ns, d['cy'], d['ceil']); bpy.context.scene['kl_scheme'] = s
def table(scheme):
    up = 1 if scheme == 'A' else 0
    return {'working': {'KL Slot': 1, 'KL Undercab': 1, 'KL Undercab Window': 1, 'KL Pendant Down': 1, 'KL Pendant Up': up, 'KL Nook': 1, 'KL Plinth': 0, 'KL Coffer': 0.6},
            'evening': {'KL Slot': 0, 'KL Undercab': 0.3, 'KL Undercab Window': 0.3, 'KL Pendant Down': 0.2, 'KL Pendant Up': up, 'KL Nook': 0.5, 'KL Plinth': 1, 'KL Coffer': 1.0}}
def set_state(state):
    for mn, f in table(bpy.context.scene.get('kl_scheme', 'A'))[state].items():
        m = bpy.data.materials.get(mn)
        if m: m.node_tree.nodes['STRENGTH'].outputs[0].default_value = m['base_strength'] * f
def night(on):
    sc = bpy.context.scene; bg = sc.world.node_tree.nodes['Background']; sun = bpy.data.objects['Sun']
    if on:
        if 'kl_bg' not in sc: sc['kl_bg'] = bg.inputs['Strength'].default_value
        bg.inputs['Strength'].default_value = 0.0; sun.hide_render = True
    else:
        bg.inputs['Strength'].default_value = sc.get('kl_bg', 0.35); sun.hide_render = False
        if 'kl_bg' in sc: del sc['kl_bg']
def pendant_finish(brass):
    bpy.data.objects['KL Pendant Bar'].material_slots[0].material = bpy.data.materials['KL Pendant Satin Brass' if brass else 'KL Pendant Black']
LOOK = 'AgX - Base Contrast'
def kl_shot(cs, cam, path, state, is_night, exposure, wb, spp=192, tl=60, pct=100):
    sc = bpy.context.scene; vs = sc.view_settings
    old = (vs.white_balance_temperature, vs.look)
    set_state(state); night(is_night)
    try:
        vs.white_balance_temperature = wb; vs.look = LOOK
        cs['v4_shot'](cam, path, pct=pct, spp=spp, tl=tl, exposure=exposure)
    finally:
        vs.white_balance_temperature, vs.look = old; night(False); set_state('working')
    return path
