import bpy, bmesh, math
from mathutils import Vector, Matrix, noise

def M(m):
    return bpy.data.materials[m] if isinstance(m, str) else m

def grain_uv(o, axis=None, seed=0):
    """Write a 'GrainUV' layer with the wood grain along U, in metres (object space).
    Each loose part of the mesh gets its own grain direction: along its longest side when
    it is a board, rail or leg, otherwise along its longer horizontal side. Faces across
    the grain (end grain) take the longer of their two sides. axis ('x'/'y'/'z') forces
    one direction for every part (e.g. a door with horizontal boards). Touches nothing
    but the UV layer (custom normals etc. are left alone)."""
    import random
    rnd = random.Random(sum(map(ord, o.data.name)) + seed)
    me = o.data
    uvl = me.uv_layers.get("GrainUV") or me.uv_layers.new(name="GrainUV")
    sc = [abs(x) for x in o.scale]           # real metres, so scaled objects get the same grain size
    V = [v.co * 1 for v in me.vertices]
    V = [type(v)((v[0] * sc[0], v[1] * sc[1], v[2] * sc[2])) for v in V]
    par = list(range(len(V)))
    def find(i):
        while par[i] != i:
            par[i] = par[par[i]]; i = par[i]
        return i
    for p in me.polygons:
        vs = p.vertices; r0 = find(vs[0])
        for vi in vs[1:]:
            r = find(vi)
            if r != r0: par[r] = r0
    groups = {}
    for p in me.polygons: groups.setdefault(find(p.vertices[0]), []).append(p)
    for isl in groups.values():
        vid = {vi for p in isl for vi in p.vertices}
        dims = [max(V[i][k] for i in vid) - min(V[i][k] for i in vid) for k in range(3)]
        if axis:
            gi = "xyz".index(axis)
        else:
            order = sorted(range(3), key=lambda i: -dims[i])
            if dims[order[0]] >= 1.3 * dims[order[1]]: gi = order[0]
            else: gi = 0 if dims[0] >= dims[1] else 1
        off = (rnd.uniform(0, 7), rnd.uniform(0, 7))
        for p in isl:
            n = p.normal
            k = max(range(3), key=lambda i: abs(n[i]))
            g = gi
            if k == g or abs(n[g]) > 0.7:          # end grain: run along the face's longer side
                rest = [i for i in range(3) if i != k]
                g = max(rest, key=lambda i: max(V[v][i] for v in p.vertices) - min(V[v][i] for v in p.vertices))
            w = [i for i in range(3) if i not in (k, g)][0]
            for li in p.loop_indices:
                c = V[me.loops[li].vertex_index]
                uvl.data[li].uv = (c[g] + off[0], c[w] + off[1])
    return uvl

def finish(o, mat, col, bev=0, seg=3, grain=None, smooth=True, parent=None):
    mat = M(mat) if mat else None
    if mat:
        o.data.materials.clear(); o.data.materials.append(mat)
    bpy.data.collections[col].objects.link(o)
    if parent: o.parent = parent
    if bev > 0:
        m = o.modifiers.new("Bevel", "BEVEL"); m.width = bev; m.segments = seg
        m.limit_method = 'ANGLE'; m.harden_normals = True
    if smooth:
        for p in o.data.polygons: p.use_smooth = True
    if mat and mat.node_tree and any(n.type == 'UVMAP' and n.uv_map == "GrainUV" for n in mat.node_tree.nodes):
        grain_uv(o, grain)
    return o

def from_bm(name, bm, mat, col, loc=(0, 0, 0), bev=0, seg=3, grain=None, smooth=True, parent=None):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = loc
    return finish(o, mat, col, bev, seg, grain, smooth, parent)

def box(name, x0, x1, y0, y1, z0, z1, mat, col, bev=0, seg=3, grain=None, parent=None):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co = Vector((v.co.x * (x1 - x0), v.co.y * (y1 - y0), v.co.z * (z1 - z0)))
    return from_bm(name, bm, mat, col, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), bev, seg, grain, smooth=bev > 0, parent=parent)

def cyl(name, c, r, z0, z1, mat, col, n=32, bev=0, r2=None, axis='z', parent=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=r, radius2=r if r2 is None else r2, depth=z1 - z0)
    if axis == 'y': bmesh.ops.rotate(bm, verts=bm.verts, matrix=Matrix.Rotation(-math.pi / 2, 3, 'X'))
    if axis == 'x': bmesh.ops.rotate(bm, verts=bm.verts, matrix=Matrix.Rotation(math.pi / 2, 3, 'Y'))
    mid = (z0 + z1) / 2
    loc = (c[0], c[1], mid) if axis == 'z' else ((c[0], mid, c[1]) if axis == 'y' else (mid, c[0], c[1]))
    return from_bm(name, bm, mat, col, loc, bev, parent=parent)

def rod(name, p0, p1, r, mat, col, n=16, parent=None):
    p0 = Vector(p0); p1 = Vector(p1); d = p1 - p0
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=r, radius2=r, depth=d.length)
    o = from_bm(name, bm, mat, col, (p0 + p1) / 2, parent=parent)
    o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
    return o

def sphere(name, c, r, mat, col, scale=(1, 1, 1), parent=None, seg=32):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=r)
    o = from_bm(name, bm, mat, col, c, parent=parent); o.scale = scale; return o

def torus(name, c, R, r, mat, col, rot=(0, 0, 0), parent=None, arc=None):
    bm = bmesh.new(); seg = 48; mseg = 12; rings = []
    a0, a1 = (0, 2 * math.pi) if arc is None else arc
    closed = arc is None
    N = seg if closed else seg + 1
    for i in range(N):
        t = a0 + (a1 - a0) * i / seg
        ring = []
        for j in range(mseg):
            p = 2 * math.pi * j / mseg
            rr = R + r * math.cos(p)
            ring.append(bm.verts.new((rr * math.cos(t), rr * math.sin(t), r * math.sin(p))))
        rings.append(ring)
    for i in range(seg):
        A = rings[i]; B = rings[(i + 1) % N] if closed else rings[i + 1]
        for j in range(mseg):
            bm.faces.new((A[j], A[(j + 1) % mseg], B[(j + 1) % mseg], B[j]))
    o = from_bm(name, bm, mat, col, c, parent=parent); o.rotation_euler = rot; return o

def se_ring(bm, cx, cy, a, b, n, z, seg):
    out = []
    for i in range(seg):
        t = 2 * math.pi * i / seg
        c = math.cos(t); s = math.sin(t)
        x = a * math.copysign(abs(c) ** (2 / n), c); y = b * math.copysign(abs(s) ** (2 / n), s)
        out.append(bm.verts.new((cx + x, cy + y, z)))
    return out

def loft(name, sections, mat, col, seg=64, parent=None, cap_top=True, cap_bot=True, sub=2):
    bm = bmesh.new()
    rings = [se_ring(bm, *s, seg) for s in sections]
    for A, B in zip(rings, rings[1:]):
        for j in range(seg):
            bm.faces.new((A[j], A[(j + 1) % seg], B[(j + 1) % seg], B[j]))
    if cap_bot: bm.faces.new(list(reversed(rings[0])))
    if cap_top: bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = from_bm(name, bm, mat, col, parent=parent)
    if sub: o.modifiers.new("Subsurf", "SUBSURF").levels = sub
    return o

def revolve(name, prof, mat, col, c=(0, 0, 0), seg=64, parent=None, sub=1):
    bm = bmesh.new(); rings = []
    for r, z in prof:
        if r < 1e-6:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z)) for i in range(seg)])
    for A, B in zip(rings, rings[1:]):
        if len(A) == 1 and len(B) == 1: continue
        if len(A) == 1:
            for j in range(seg): bm.faces.new((A[0], B[j], B[(j + 1) % seg]))
        elif len(B) == 1:
            for j in range(seg): bm.faces.new((A[j], A[(j + 1) % seg], B[0]))
        else:
            for j in range(seg): bm.faces.new((A[j], A[(j + 1) % seg], B[(j + 1) % seg], B[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = from_bm(name, bm, mat, col, c, parent=parent)
    if sub: o.modifiers.new("Subsurf", "SUBSURF").levels = sub
    return o

def set_uv(o, fu, fv, name="UVMap"):
    me = o.data
    uvl = me.uv_layers.get(name) or me.uv_layers.new(name=name)
    Mw = o.matrix_world
    for p in me.polygons:
        for li in p.loop_indices:
            w = Mw @ me.vertices[me.loops[li].vertex_index].co
            uvl.data[li].uv = (fu(w), fv(w))

def box_uv(o, name="UVMap"):
    bpy.context.view_layer.update()
    me = o.data; uvl = me.uv_layers.get(name) or me.uv_layers.new(name=name)
    Mw = o.matrix_world; R = Mw.to_3x3()
    for p in me.polygons:
        n = (R @ p.normal).normalized()
        for li in p.loop_indices:
            w = Mw @ me.vertices[me.loops[li].vertex_index].co
            if abs(n.z) > 0.7: uv = (w.x, w.y)
            elif abs(n.x) > abs(n.y): uv = (w.y, w.z)
            else: uv = (w.x, w.z)
            uvl.data[li].uv = uv

def tile_wall(name, axis, c, sign, a0, a1, z0, z1, mat, col, th=0.008):
    if axis == 'x':
        x0, x1 = sorted((c, c + sign * th)); o = box(name, x0, x1, a0, a1, z0, z1, mat, col)
    else:
        y0, y1 = sorted((c, c + sign * th)); o = box(name, a0, a1, y0, y1, z0, z1, mat, col)
    box_uv(o); return o

def tile_floor(name, x0, x1, y0, y1, z, mat, col, th=0.012):
    o = box(name, x0, x1, y0, y1, z, z + th, mat, col); box_uv(o); return o

def tile_mat(name, w, h, c1, c2, grout=(0.75, 0.73, 0.69), offset=0.0, rough=0.14, mortar=0.0018, wobble=0.35, stone=False):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); N = nt.nodes.new; L = nt.links.new
    out = N("ShaderNodeOutputMaterial"); bs = N("ShaderNodeBsdfPrincipled"); L(bs.outputs[0], out.inputs[0])
    uv = N("ShaderNodeUVMap"); uv.uv_map = "UVMap"
    br = N("ShaderNodeTexBrick"); br.offset = offset; br.offset_frequency = 2; br.squash = 1.0; br.squash_frequency = 1
    br.inputs["Scale"].default_value = 1.0; br.inputs["Mortar Size"].default_value = mortar
    br.inputs["Mortar Smooth"].default_value = 0.15; br.inputs["Bias"].default_value = 0.0
    br.inputs["Brick Width"].default_value = w; br.inputs["Row Height"].default_value = h
    br.inputs["Color1"].default_value = (*c1, 1); br.inputs["Color2"].default_value = (*c2, 1)
    br.inputs["Mortar"].default_value = (*grout, 1)
    L(uv.outputs[0], br.inputs["Vector"])
    nz = N("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3.0 / max(w, h); nz.inputs["Detail"].default_value = 6
    L(uv.outputs[0], nz.inputs["Vector"])
    col_mix = N("ShaderNodeMix"); col_mix.data_type = 'RGBA'; col_mix.blend_type = 'OVERLAY'
    col_mix.inputs[0].default_value = 0.35 if not stone else 0.5
    L(br.outputs["Color"], col_mix.inputs[6]); L(nz.outputs["Fac"], col_mix.inputs[7])
    if stone:
        wv = N("ShaderNodeTexWave"); wv.wave_type = 'BANDS'; wv.inputs["Scale"].default_value = 6
        wv.inputs["Distortion"].default_value = 9; wv.inputs["Detail"].default_value = 4
        L(uv.outputs[0], wv.inputs["Vector"])
        sm = N("ShaderNodeMix"); sm.data_type = 'RGBA'; sm.blend_type = 'MULTIPLY'; sm.inputs[0].default_value = 0.12
        L(col_mix.outputs[2], sm.inputs[6]); L(wv.outputs["Color"], sm.inputs[7])
        final = sm.outputs[2]
    else:
        final = col_mix.outputs[2]
    gm = N("ShaderNodeMix"); gm.data_type = 'RGBA'
    L(br.outputs["Fac"], gm.inputs[0]); L(final, gm.inputs[6]); gm.inputs[7].default_value = (*grout, 1)
    L(gm.outputs[2], bs.inputs["Base Color"])
    rm = N("ShaderNodeMapRange"); rm.inputs[3].default_value = rough; rm.inputs[4].default_value = 0.85
    L(br.outputs["Fac"], rm.inputs[0]); L(rm.outputs[0], bs.inputs["Roughness"])
    inv = N("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0; L(br.outputs["Fac"], inv.inputs[1])
    nz2 = N("ShaderNodeTexNoise"); nz2.inputs["Scale"].default_value = 1.6 / max(w, h); L(uv.outputs[0], nz2.inputs["Vector"])
    mul = N("ShaderNodeMath"); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = wobble
    L(nz2.outputs["Fac"], mul.inputs[0])
    add = N("ShaderNodeMath"); add.operation = 'ADD'; L(inv.outputs[0], add.inputs[0]); L(mul.outputs[0], add.inputs[1])
    bump = N("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.5; bump.inputs["Distance"].default_value = 0.0015
    L(add.outputs[0], bump.inputs["Height"]); L(bump.outputs[0], bs.inputs["Normal"])
    try:
        bs.inputs["Coat Weight"].default_value = 0.0 if stone else 0.25
        bs.inputs["Coat Roughness"].default_value = 0.05
    except Exception:
        pass
    return m

def basic_mat(name, color, rough=0.5, metal=0.0, transmission=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True; b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    try: b.inputs["Transmission Weight"].default_value = transmission
    except Exception: pass
    return m

def group(name, col, loc, rot_z_deg):
    e = bpy.data.objects.new(name, None); bpy.data.collections[col].objects.link(e)
    e.location = loc; e.rotation_euler = (0, 0, math.radians(rot_z_deg)); e.empty_display_size = 0.2
    return e

def wc_wallhung(pre, col, P, seat_z=0.42):
    k = seat_z - 0.40
    secs = [(0, 0.16, 0.10, 0.16, 2.4, 0.12 + k), (0, 0.22, 0.15, 0.22, 2.4, 0.20 + k), (0, 0.262, 0.175, 0.262, 2.5, 0.32 + k),
            (0, 0.265, 0.18, 0.265, 2.6, 0.395 + k), (0, 0.262, 0.177, 0.262, 2.6, 0.40 + k)]
    loft(f"{pre} WC Pan", secs, "Ceramic White", col, parent=P)
    seat = [(0, 0.270, 0.180, 0.255, 2.6, 0.401 + k), (0, 0.270, 0.180, 0.255, 2.6, 0.418 + k)]
    loft(f"{pre} WC Lid", seat, "Ceramic White", col, parent=P, sub=1).modifiers.new("Bevel", "BEVEL").width = 0.006
    box(f"{pre} WC Hinge", -0.06, 0.06, 0.02, 0.045, 0.40 + k, 0.425 + k, "Ceramic White", col, 0.006, 3, parent=P)

def boxing(pre, col, P, w, depth, h, tile, ledge="Travertine"):
    bx = box(f"{pre} Cistern Boxing", -w / 2, w / 2, 0, depth, 0, h, tile, col, parent=P); box_uv(bx)
    box(f"{pre} Boxing Ledge", -w / 2, w / 2, 0, depth + 0.012, h, h + 0.025, ledge, col, 0.003, 2, parent=P)
    box(f"{pre} Flush Plate", -0.12, 0.12, depth, depth + 0.008, h - 0.31, h - 0.15, "Brushed Brass", col, 0.003, 2, parent=P)
    box(f"{pre} Flush Button L", -0.10, -0.005, depth + 0.008, depth + 0.011, h - 0.30, h - 0.16, "Brushed Brass", col, 0.002, 2, parent=P)
    box(f"{pre} Flush Button R", 0.005, 0.10, depth + 0.008, depth + 0.011, h - 0.30, h - 0.16, "Brushed Brass", col, 0.002, 2, parent=P)

def vanity(pre, col, P, w, d=0.47, h=0.42, top_z=0.86, body="Oak Furniture HQ", top="Travertine", drawers=2):
    zt = top_z - 0.03; zb = zt - h
    box(f"{pre} Vanity Carcass", -w / 2, w / 2, 0, d - 0.02, zb, zt, body, col, 0.004, 2, grain='x', parent=P)
    g = 0.003; fw = (w - g * (drawers + 1)) / drawers
    for i in range(drawers):
        x0 = -w / 2 + g + i * (fw + g)
        box(f"{pre} Vanity Front {i+1}", x0, x0 + fw, d - 0.02, d, zb + 0.004, zt - 0.035, body, col, 0.006, 3, grain='x', parent=P)
    box(f"{pre} Vanity Pull Shadow", -w / 2 + 0.01, w / 2 - 0.01, d - 0.05, d - 0.02, zt - 0.033, zt - 0.003, "Gap Shadow", col, parent=P)
    box(f"{pre} Vanity Top", -w / 2 - 0.005, w / 2 + 0.005, 0, d + 0.01, zt, top_z, top, col, 0.004, 3, parent=P)

def vessel(pre, col, P, x, y, z, r=0.20, h=0.13):
    s = r / 0.20
    prof = [(0, 0.004), (0.07 * s, 0.0), (0.15 * s, 0.025), (0.19 * s, 0.075), (0.203 * s, 0.12 * h / 0.13), (0.205 * s, h),
            (0.196 * s, h), (0.192 * s, 0.118 * h / 0.13), (0.178 * s, 0.07), (0.13 * s, 0.03), (0.05 * s, 0.017), (0, 0.016)]
    revolve(f"{pre} Basin", prof, "Ceramic White", col, (x, y, z), parent=P)
    cyl(f"{pre} Basin Waste", (x, y), 0.022, z + 0.016, z + 0.019, "Brushed Brass", col, 24, parent=P)

def wall_tap(pre, col, P, x, z, reach=0.17, drop=0.03):
    cyl(f"{pre} Tap Rosette", (x, z), 0.028, 0.0, 0.012, "Brushed Brass", col, 32, 0.002, axis='y', parent=P)
    rod(f"{pre} Tap Spout", (x, 0.005, z), (x, reach, z), 0.011, "Brushed Brass", col, parent=P)
    rod(f"{pre} Tap Tip", (x, reach - 0.006, z + 0.006), (x, reach - 0.006, z - drop), 0.010, "Brushed Brass", col, parent=P)
    cyl(f"{pre} Tap Handle Rose", (x + 0.11, z + 0.04), 0.024, 0.0, 0.012, "Brushed Brass", col, 32, 0.002, axis='y', parent=P)
    rod(f"{pre} Tap Lever", (x + 0.11, 0.008, z + 0.04), (x + 0.11, 0.075, z + 0.04), 0.008, "Brushed Brass", col, parent=P)
    rod(f"{pre} Tap Lever Arm", (x + 0.11, 0.07, z + 0.04), (x + 0.11, 0.07, z + 0.085), 0.006, "Brushed Brass", col, parent=P)

def round_mirror(pre, col, P, x, z, r=0.35, off=0.02):
    cyl(f"{pre} Mirror", (x, z), r, off, off + 0.006, "Mirror", col, 96, axis='y', parent=P)
    torus(f"{pre} Mirror Rim", (x, off + 0.004, z), r + 0.004, 0.007, "Brushed Brass", col, rot=(math.pi / 2, 0, 0), parent=P)
    box(f"{pre} Mirror Backer", x - 0.08, x + 0.08, 0, off, z - 0.08, z + 0.08, "Gap Shadow", col, parent=P)

def sconce(pre, col, P, x, z, light_col="FF Lights", watts=12, glass="Opal Glass"):
    if glass not in bpy.data.materials:
        m = basic_mat(glass, (0.95, 0.93, 0.88), 0.35, 0, 0.0)
        b = m.node_tree.nodes["Principled BSDF"]
        try:
            b.inputs["Transmission Weight"].default_value = 0.6
            b.inputs["Emission Color"].default_value = (1, 0.82, 0.6, 1)
            b.inputs["Emission Strength"].default_value = 2.0
        except Exception:
            pass
    cyl(f"{pre} Sconce Plate", (x, z), 0.035, 0.0, 0.01, "Brushed Brass", col, 32, 0.002, axis='y', parent=P)
    rod(f"{pre} Sconce Arm", (x, 0.008, z), (x, 0.09, z), 0.007, "Brushed Brass", col, parent=P)
    cyl(f"{pre} Sconce Cup", (x, 0.09), 0.022, z - 0.005, z + 0.02, "Brushed Brass", col, 24, parent=P)
    sphere(f"{pre} Sconce Globe", (x, 0.09, z + 0.075), 0.065, glass, col, parent=P)
    ld = bpy.data.lights.new(f"{pre} Sconce Light", 'POINT'); ld.energy = watts; ld.color = (1, 0.8, 0.6); ld.shadow_soft_size = 0.05
    lo = bpy.data.objects.new(f"{pre} Sconce Light", ld); bpy.data.collections[light_col].objects.link(lo)
    lo.parent = P; lo.location = (x, 0.09, z + 0.075)

def towel_ladder(pre, col, P, x, z0=0.25, h=1.0, w=0.50, bars=5, off=0.07):
    for s in (-1, 1):
        rod(f"{pre} Rail Upright {'L' if s < 0 else 'R'}", (x + s * w / 2, off, z0), (x + s * w / 2, off, z0 + h), 0.011, "Brushed Brass", col, parent=P)
        for zz in (z0 + 0.08, z0 + h - 0.08):
            rod(f"{pre} Rail Bracket", (x + s * w / 2, 0, zz), (x + s * w / 2, off, zz), 0.009, "Brushed Brass", col, parent=P)
    zs = [z0 + 0.12 + (h - 0.2) * i / (bars - 1) for i in range(bars)]
    for i, zz in enumerate(zs):
        rod(f"{pre} Rail Bar {i+1}", (x - w / 2, off, zz), (x + w / 2, off, zz), 0.009, "Brushed Brass", col, parent=P)
    return zs

def towel_over_bar(name, col, P, x, yb, zb, width, front, back, mat, th=0.012, seed=0.0):
    r = 0.016; pts = []
    nf = 14; na = 10; nb = 12
    for i in range(nf):
        t = i / (nf - 1); pts.append((yb + r, zb - front * (1 - t)))
    for i in range(1, na):
        a = math.pi * i / na; pts.append((yb + r * math.cos(a), zb + r * math.sin(a)))
    for i in range(nb):
        t = i / (nb - 1); pts.append((yb - r, zb - back * t))
    bm = bmesh.new(); nu = 16; grid = []
    for (py, pz) in pts:
        row = []
        for j in range(nu + 1):
            u = j / nu; xx = x - width / 2 + width * u
            hang = max(0, zb - pz)
            wav = 0.010 * hang * math.sin(u * math.pi * 3 + seed) + 0.006 * noise.noise(Vector((xx * 9, pz * 9, seed)))
            flare = 0.012 * (hang ** 1.5) * (2 * u - 1) ** 2
            yy = py + (wav + flare) * (1 if py > yb else -1) * (1 if hang > 0.02 else 0.3)
            row.append(bm.verts.new((xx, yy, pz)))
        grid.append(row)
    for a, b in zip(grid, grid[1:]):
        for j in range(nu): bm.faces.new((a[j], a[j + 1], b[j + 1], b[j]))
    o = from_bm(name, bm, mat, col, parent=P)
    s = o.modifiers.new("Solidify", "SOLIDIFY"); s.thickness = th
    o.modifiers.new("Subsurf", "SUBSURF").levels = 1
    return o

def paper_holder(pre, col, P, x, z):
    cyl(f"{pre} Roll Rosette", (x, z), 0.025, 0, 0.01, "Brushed Brass", col, 24, axis='y', parent=P)
    rod(f"{pre} Roll Arm", (x, 0.005, z), (x, 0.07, z), 0.006, "Brushed Brass", col, parent=P)
    rod(f"{pre} Roll Bar", (x - 0.005, 0.07, z), (x + 0.12, 0.07, z), 0.005, "Brushed Brass", col, parent=P)
    cyl(f"{pre} Paper Roll", (0.07, z), 0.055, x + 0.005, x + 0.105, "Cotton Poplin White", col, 32, 0.004, axis='x', parent=P)

def shower_kit(pre, col, P, x, valve_z=1.05, head_z=2.15, arm=0.38, rail=True):
    cyl(f"{pre} Shower Valve Plate", (x, valve_z), 0.075, 0, 0.012, "Brushed Brass", col, 48, 0.002, axis='y', parent=P)
    cyl(f"{pre} Shower Valve Knob", (x, valve_z), 0.028, 0.012, 0.055, "Brushed Brass", col, 32, 0.003, axis='y', parent=P)
    rod(f"{pre} Shower Riser", (x, 0.03, valve_z + 0.08), (x, 0.03, head_z), 0.011, "Brushed Brass", col, parent=P)
    rod(f"{pre} Shower Arm", (x, 0.03, head_z), (x, arm, head_z), 0.011, "Brushed Brass", col, parent=P)
    cyl(f"{pre} Rain Head", (x, arm), 0.13, head_z - 0.025, head_z - 0.01, "Brushed Brass", col, 64, 0.003, parent=P)
    cyl(f"{pre} Rain Head Face", (x, arm), 0.12, head_z - 0.0265, head_z - 0.025, "Black Steel", col, 64, parent=P)
    rod(f"{pre} Head Neck", (x, arm, head_z), (x, arm, head_z - 0.012), 0.012, "Brushed Brass", col, parent=P)
    if rail:
        rod(f"{pre} Hand Shower Holder", (x + 0.12, 0, 1.35), (x + 0.12, 0.05, 1.35), 0.010, "Brushed Brass", col, parent=P)
        rod(f"{pre} Hand Shower", (x + 0.12, 0.05, 1.23), (x + 0.12, 0.06, 1.45), 0.013, "Brushed Brass", col, parent=P)
        cyl(f"{pre} Hand Shower Head", (x + 0.12, 1.47), 0.035, 0.045, 0.075, "Brushed Brass", col, 32, 0.004, axis='y', parent=P)

def screen(pre, col, a, b, z0, z1, axis, c, frame="Black Steel", f=0.022, t=0.02):
    def B(n, a0, a1, zz0, zz1, thick, mat):
        if axis == 'x': return box(f"{pre} {n}", a0, a1, c - thick / 2, c + thick / 2, zz0, zz1, mat, col)
        return box(f"{pre} {n}", c - thick / 2, c + thick / 2, a0, a1, zz0, zz1, mat, col)
    B("Screen Glass", a + f / 2, b - f / 2, z0 + f / 2, z1 - f / 2, 0.008, "Glass")
    B("Screen Frame Top", a, b, z1 - f, z1, t, frame)
    B("Screen Frame Bottom", a, b, z0, z0 + f, t, frame)
    B("Screen Frame A", a, a + f, z0, z1, t, frame)
    B("Screen Frame B", b - f, b, z0, z1, t, frame)

def rect_basin(pre, col, P, x, y, z, a=0.25, b=0.18, h=0.12, wall=0.012, n=8):
    bm = bmesh.new(); seg = 96
    ob = se_ring(bm, x, y, a - 0.008, b - 0.008, n, z, seg)
    ot1 = se_ring(bm, x, y, a, b, n, z + h - 0.004, seg)
    ot = se_ring(bm, x, y, a - 0.001, b - 0.001, n, z + h, seg)
    it = se_ring(bm, x, y, a - wall, b - wall, n, z + h, seg)
    it1 = se_ring(bm, x, y, a - wall - 0.001, b - wall - 0.001, n, z + h - 0.004, seg)
    ib = se_ring(bm, x, y, a - wall - 0.012, b - wall - 0.012, n, z + 0.018, seg)
    rings = [ob, ot1, ot, it, it1, ib]
    for A, B in zip(rings, rings[1:]):
        for j in range(seg): bm.faces.new((A[j], A[(j + 1) % seg], B[(j + 1) % seg], B[j]))
    bm.faces.new(list(reversed(ob))); bm.faces.new(ib)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = from_bm(f"{pre} Basin", bm, "Ceramic White", col, parent=P)
    cyl(f"{pre} Basin Waste", (x + a * 0.55, y), 0.02, z + 0.018, z + 0.021, "Brushed Brass", col, 24, parent=P)
    return o

def med_cabinet(pre, col, P, x, W=0.90, D=0.15, ZB=1.24, ZT=1.96, LB=0.045, light_col="FF Lights", body="Oak Furniture HQ"):
    m = bpy.data.materials.get("LED Diffuser Opal")
    t = 0.018
    box(f"{pre} Top", x - W / 2, x + W / 2, 0, D, ZT - t, ZT, body, col, 0.003, 2, 'x', parent=P)
    box(f"{pre} Bottom", x - W / 2, x + W / 2, 0, D, ZB, ZB + t, body, col, 0.003, 2, 'x', parent=P)
    for s in (-1, 1):
        k = 'L' if s < 0 else 'R'
        box(f"{pre} Side {k}", x + s * W / 2 - (t if s > 0 else 0), x + s * W / 2 + (t if s < 0 else 0), 0, D, ZB, ZT, body, col, 0.003, 2, 'z', parent=P)
        x0 = x + s * (W / 2 - t) - (LB if s > 0 else 0); x1 = x0 + LB
        box(f"{pre} Light Bar {k}", x0, x1, D - 0.012, D, ZB + t, ZT - t, m, col, 0.002, 2, parent=P)
        box(f"{pre} Light Bar Back {k}", x0, x1, 0.005, D - 0.012, ZB + t, ZT - t, "White Matt Carcass", col, parent=P)
    box(f"{pre} Back", x - W / 2 + t, x + W / 2 - t, 0, 0.008, ZB + t, ZT - t, "White Matt Carcass", col, parent=P)
    i0 = x - W / 2 + t + LB; i1 = x + W / 2 - t - LB; g = 0.003; dw = (i1 - i0 - g) / 2
    for i in range(2):
        a0 = i0 + i * (dw + g)
        box(f"{pre} Door {i+1}", a0, a0 + dw, D - 0.020, D - 0.002, ZB + t + 0.002, ZT - t - 0.002, "White Matt Carcass", col, 0.001, 2, parent=P)
        box(f"{pre} Door Mirror {i+1}", a0 + 0.001, a0 + dw - 0.001, D - 0.002, D, ZB + t + 0.003, ZT - t - 0.003, "Mirror", col, parent=P)
    for zz in (ZB + 0.24, ZB + 0.48):
        box(f"{pre} Shelf", i0, i1, 0.01, D - 0.025, zz, zz + 0.006, "Glass", col, parent=P)
    box(f"{pre} Under Light Strip", x - W / 2 + 0.06, x + W / 2 - 0.06, D - 0.05, D - 0.02, ZB - 0.001, ZB + 0.002, m, col, parent=P)
    ld = bpy.data.lights.new(f"{pre} Under Light", 'AREA'); ld.shape = 'RECTANGLE'; ld.size = W - 0.12; ld.size_y = 0.03; ld.energy = 6; ld.color = (1, 0.84, 0.66)
    lo = bpy.data.objects.new(f"{pre} Under Light", ld); bpy.data.collections[light_col].objects.link(lo)
    lo.parent = P; lo.location = (x, D - 0.035, ZB - 0.003)

def slat_screen(name, col, axis, a0, a1, c, z0, z1, mat, w=0.04, d=0.06, gap=0.035, vertical=True, parent=None):
    # axis 'x': screen runs along x at y=c ; axis 'y': along y at x=c. vertical slats unless vertical=False
    bm = bmesh.new()
    def cube(x0, x1, y0, y1, zz0, zz1):
        r = bmesh.ops.create_cube(bm, size=1.0)
        for v in r['verts']:
            v.co = Vector(((x0+x1)/2 + v.co.x*(x1-x0), (y0+y1)/2 + v.co.y*(y1-y0), (zz0+zz1)/2 + v.co.z*(zz1-zz0)))
    if vertical:
        n = max(1, int((a1 - a0 + gap) // (w + gap)))
        sp = (a1 - a0 - n*w) / max(1, n - 1) if n > 1 else 0
        for i in range(n):
            s0 = a0 + i*(w + sp)
            if axis == 'x': cube(s0, s0+w, c-d/2, c+d/2, z0, z1)
            else: cube(c-d/2, c+d/2, s0, s0+w, z0, z1)
    else:
        n = max(1, int((z1 - z0 + gap) // (w + gap)))
        sp = (z1 - z0 - n*w) / max(1, n - 1) if n > 1 else 0
        for i in range(n):
            s0 = z0 + i*(w + sp)
            if axis == 'x': cube(a0, a1, c-d/2, c+d/2, s0, s0+w)
            else: cube(c-d/2, c+d/2, a0, a1, s0, s0+w)
    o = from_bm(name, bm, mat, col, bev=0.004, seg=2, grain='z' if vertical else ('x' if axis=='x' else 'y'), parent=parent)
    return o

def chain_uv(o, face_filter, layer="BaseUV"):
    me = o.data
    uvl = me.uv_layers.get(layer) or me.uv_layers.new(name=layer)
    M = o.matrix_world
    key = lambda v: (round(v.x, 3), round(v.y, 3))
    faces = [p for p in me.polygons if face_filter(p)]
    adj = {}
    for p in faces:
        ks = list(dict.fromkeys(key(M @ me.vertices[i].co) for i in p.vertices))
        for a in ks:
            for b in ks:
                if a != b: adj.setdefault(a, set()).add(b)
    U = {}
    for start in adj:
        if start in U: continue
        comp = []; st = [start]; seen = {start}
        while st:
            a = st.pop(); comp.append(a)
            for b in adj[a]:
                if b not in seen: seen.add(b); st.append(b)
        ends = [k for k in comp if len(adj[k]) == 1] or [comp[0]]
        cur = ends[0]; U[cur] = 0.0; prev = None; vis = {cur}
        while True:
            nx = [b for b in adj[cur] if b not in vis]
            if not nx: break
            b = min(nx, key=lambda q: (q[0]-cur[0])**2 + (q[1]-cur[1])**2)
            U[b] = U[cur] + math.hypot(b[0]-cur[0], b[1]-cur[1]); vis.add(b); cur = b
        for k in comp:
            if k not in U: U[k] = 0.0
    for p in faces:
        for li in p.loop_indices:
            w = M @ me.vertices[me.loops[li].vertex_index].co
            uvl.data[li].uv = (U.get(key(w), 0.0), w.z)
    return len(faces)


# ---------------------------------------------------------------- soft furnishings
def uv_metres(o, name="UVMap"):
    """Box-project a 'UVMap' layer in metres (object space), so palette textures
    (house_palette.py) tile at real-world size."""
    me = o.data
    uvl = me.uv_layers.get(name) or me.uv_layers.new(name=name)
    me.uv_layers.active = uvl
    for p in me.polygons:
        n = p.normal; ax = max(range(3), key=lambda i: abs(n[i]))
        a, b = [(1, 2), (0, 2), (0, 1)][ax]
        for li in p.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uvl.data[li].uv = (co[a], co[b])
    return uvl


def cushion(name, w, h, t, mat, col, pinch=0.07, n=24, dome=0.42, loc=(0, 0, 0), rot=(0, 0, 0)):
    """Stuffed scatter cushion with a seam round the edge. Local axes: width along Y,
    height along Z, thickness along X (front face +X). pinch pulls the edge
    midpoints in, the way a filled cover does."""
    bm = bmesh.new(); vid = {}
    us = [-1 + 2 * i / n for i in range(n + 1)]
    def vert(i, j, s):
        u, v = us[i], us[j]
        rim = i in (0, n) or j in (0, n)
        k = (i, j, 0 if rim else s)
        if k not in vid:
            y = u * w / 2 * (1 - pinch * (1 - v * v))
            z = v * h / 2 * (1 - pinch * (1 - u * u))
            x = 0.0 if rim else s * t / 2 * ((1 - u * u) * (1 - v * v)) ** dome
            vid[k] = bm.verts.new((x, y, z))
        return vid[k]
    for s in (1, -1):
        for i in range(n):
            for j in range(n):
                q = [vert(i, j, s), vert(i + 1, j, s), vert(i + 1, j + 1, s), vert(i, j + 1, s)]
                bm.faces.new(q if s < 0 else q[::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = from_bm(name, bm, mat, col, loc)
    o.rotation_euler = rot
    uv_metres(o)
    m = o.modifiers.new("Subdivision", "SUBSURF"); m.levels = 1; m.render_levels = 2
    return o


# ---------------------------------------------------------------- framed art
FACING = {"N": 0.0, "E": -math.pi / 2, "S": math.pi, "W": math.pi / 2}   # wall the picture hangs on

def art_material(name, path):
    """Image material for a print. The image is packed so the .blend stays portable."""
    m = bpy.data.materials.get(name)
    if m: return m
    img = bpy.data.images.load(path, check_existing=True); img.pack()
    m = bpy.data.materials.new(name); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]
    t = N.new("ShaderNodeTexImage"); t.image = img
    L.new(t.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.75
    return m


def art_frame(name, col, centre, w, h, image_mat, wall="N", frame_w=0.025, mat_w=0.08,
              depth=0.03, frame_mat="Walnut Veneer MCM", mount_mat="Art Mat Cream",
              img_aspect=None, lean=0.0):
    """Framed print. centre = (x, y, z) of the frame's back face (on the wall), w x h the
    outer size. The image keeps its aspect (img_aspect = width / height) inside the mat.
    lean (degrees) tips the top back towards the wall for prints standing on furniture.
    Returns the parent empty; move or rotate that."""
    if not bpy.data.materials.get(mount_mat):
        mm = bpy.data.materials.new(mount_mat); mm.use_nodes = True
        bb = mm.node_tree.nodes["Principled BSDF"]
        bb.inputs["Base Color"].default_value = (0.86, 0.82, 0.74, 1); bb.inputs["Roughness"].default_value = 0.85
    e = bpy.data.objects.new(name, None); e.empty_display_size = 0.2
    bpy.data.collections[col].objects.link(e)
    e.location = centre; e.rotation_euler = (-math.radians(lean), 0, FACING[wall])
    hw, hh = w / 2, h / 2
    box(name + " Frame Top", -hw, hw, -depth, 0, hh - frame_w, hh, frame_mat, col, bev=0.002, parent=e)
    box(name + " Frame Bottom", -hw, hw, -depth, 0, -hh, -hh + frame_w, frame_mat, col, bev=0.002, parent=e)
    box(name + " Frame Left", -hw, -hw + frame_w, -depth, 0, -hh + frame_w, hh - frame_w, frame_mat, col, bev=0.002, parent=e)
    box(name + " Frame Right", hw - frame_w, hw, -depth, 0, -hh + frame_w, hh - frame_w, frame_mat, col, bev=0.002, parent=e)
    iw, ih = w - 2 * frame_w, h - 2 * frame_w
    box(name + " Mount", -iw / 2, iw / 2, -0.012, -0.004, -ih / 2, ih / 2, mount_mat, col, parent=e)
    aw, ah = iw - 2 * mat_w, ih - 2 * mat_w
    if img_aspect:
        if aw / ah > img_aspect: aw = ah * img_aspect
        else: ah = aw / img_aspect
    bm = bmesh.new(); uv = bm.loops.layers.uv.new("UVMap")
    vs = [bm.verts.new(p) for p in [(-aw/2, -0.013, -ah/2), (aw/2, -0.013, -ah/2), (aw/2, -0.013, ah/2), (-aw/2, -0.013, ah/2)]]
    f = bm.faces.new(vs)
    for l, c in zip(f.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]): l[uv].uv = c
    me = bpy.data.meshes.new(name + " Print"); bm.to_mesh(me); bm.free()
    p = bpy.data.objects.new(name + " Print", me); bpy.data.collections[col].objects.link(p)
    p.parent = e; me.materials.append(image_mat)
    return e
