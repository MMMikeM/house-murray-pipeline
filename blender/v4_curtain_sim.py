
"""Cloth-simulated curtains.  simulate('Object name') replaces that curtain's mesh with a draped one that
hangs in the same place.  The cloth is made `fullness` times wider than the opening, pinned along the top,
then gathered to the final width while gravity and self-collision form the folds."""
import bpy, bmesh, math
from mathutils import Vector, Matrix
D = bpy.data

def simulate(name, fullness=1.2, fold=0.2, res=0.03, frames=50, half=None, material=None):
    tgt = D.objects[name]; sc = bpy.context.scene
    ps = [tgt.matrix_world @ v.co for v in tgt.data.vertices]
    lo = Vector((min(p.x for p in ps), min(p.y for p in ps), min(p.z for p in ps)))
    hi = Vector((max(p.x for p in ps), max(p.y for p in ps), max(p.z for p in ps)))
    L = 0 if (hi.x - lo.x) >= (hi.y - lo.y) else 1; T = 1 - L            # long / thin axis
    WF = hi[L] - lo[L]; W0 = WF * fullness; H = hi.z - lo.z
    half = half or max((hi[T] - lo[T]) / 2, 0.02); amp = min(half * 0.8, 0.03)
    cL, cT = (hi[L] + lo[L]) / 2, (hi[T] + lo[T]) / 2
    nx = max(8, round(W0 / res)); nz = max(8, round(H / (res * 1.5))); nf = max(2, round(WF / fold))
    me = D.meshes.new('_curtain_sim'); bm = bmesh.new(); uv = bm.loops.layers.uv.new('UVMap'); grid = []
    for j in range(nz + 1):
        row = []
        for i in range(nx + 1):
            u = -W0/2 + W0 * i / nx; t = amp * math.sin(2 * math.pi * nf * i / nx)
            co = [0, 0, hi.z - lo.z - H * j / nz - H]; co[L] = u; co[T] = t; co[2] = -H * j / nz
            row.append(bm.verts.new(co))
        grid.append(row)
    for j in range(nz):
        for i in range(nx):
            f = bm.faces.new((grid[j][i], grid[j+1][i], grid[j+1][i+1], grid[j][i+1])); f.smooth = True
            for lp, (a, b) in zip(f.loops, ((i, j), (i, j+1), (i+1, j+1), (i+1, j))): lp[uv].uv = (a / nx * WF, 1 - b / nz)
    bm.to_mesh(me); bm.free()
    ob = D.objects.new('_curtain_sim', me); sc.collection.objects.link(ob)
    loc = [0, 0, hi.z]; loc[L] = cL; loc[T] = cT; ob.location = loc
    vg = ob.vertex_groups.new(name='pin'); vg.add([v.index for r in grid[:2] for v in r] if False else list(range(2 * (nx + 1))), 1.0, 'REPLACE')
    md = ob.modifiers.new('Cloth', 'CLOTH'); cs = md.settings; cs.quality = 6; cs.mass = 0.15; cs.vertex_group_mass = 'pin'
    cs.tension_stiffness = 8; cs.compression_stiffness = 8; cs.shear_stiffness = 3; cs.bending_stiffness = 0.08
    cs.air_damping = 2.0; cs.tension_damping = 5; cs.compression_damping = 5; cs.bending_damping = 0.5
    cc = md.collision_settings; cc.use_collision = False; cc.use_self_collision = True; cc.self_distance_min = 0.004; cc.collision_quality = 2
    md.point_cache.frame_start = 1; md.point_cache.frame_end = frames
    f0 = sc.frame_current
    s1 = [1, 1, 1]; s2 = [1, 1, 1]; s2[L] = WF / W0
    ob.scale = s1; ob.keyframe_insert('scale', frame=1); ob.scale = s2; ob.keyframe_insert('scale', frame=30)
    for f in range(1, frames + 1): sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg); em = ev.to_mesh()
    tgt.matrix_world = Matrix.Identity(4)      # bake to world so the fabric texture is never stretched by object scale
    mi = Matrix.Identity(4); mw = ev.matrix_world.copy(); out = []
    for v in em.vertices:
        w = mw @ v.co; w[T] = min(cT + half, max(cT - half, w[T])); w[L] = min(hi[L], max(lo[L], w[L])); w.z = max(lo.z, w.z)
        out.append(mi @ w)
    ev.to_mesh_clear()
    mats = [m for m in tgt.data.materials]
    new = me.copy(); new.name = tgt.data.name
    for v, co in zip(new.vertices, out): v.co = co
    new.materials.clear()
    for m in ([D.materials[material]] if material else mats): new.materials.append(m)
    old = tgt.data; tgt.data = new
    if old.users == 0: D.meshes.remove(old)
    act = ob.animation_data.action if ob.animation_data else None
    D.objects.remove(ob, do_unlink=True); D.meshes.remove(me)
    if act: D.actions.remove(act)
    sc.frame_set(f0)
    return dict(width=round(WF, 2), folds=nf, verts=len(out))
