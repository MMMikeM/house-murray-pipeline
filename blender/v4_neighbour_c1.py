
"""West neighbour (C1) from the MT Group 'Geroskipou Heights' 3-bed villa sales plan, drawing turned 180 deg
(drawing bottom = north, drawing left = east, towards us).  build() regenerates the C1 House mesh.
The neighbour's carport is NOT in here: it is the separate 'Carport C1 *' objects, back to back with ours at the boundary."""
import bpy, bmesh
from mathutils import Vector
D = bpy.data
E, W = -8.8, -16.6                                   # 7.80 wide
S_V, S, N_GF, N, N_NW, N_NE = -4.39, -2.44, 7.47, 8.11, 8.75, 9.36
G, F1, F2, R1, R2, P = -0.13, 2.87, 3.17, 6.17, 6.47, 6.87
RD, FW = 0.12, 0.05                                   # window reveal depth, frame width

def build():
    o = D.objects['C1 House']; mi_w = o.matrix_world.inverted()
    def box(bm, x0, x1, y0, y1, z0, z1, mi=0):
        x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); z0, z1 = sorted((z0, z1))
        vs = [bm.verts.new(mi_w @ Vector((x, y, z))) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
        q = lambda i, j, k: vs[i*4 + j*2 + k]
        for c in ((q(0,0,0),q(0,0,1),q(0,1,1),q(0,1,0)),(q(1,0,0),q(1,1,0),q(1,1,1),q(1,0,1)),(q(0,0,0),q(1,0,0),q(1,0,1),q(0,0,1)),
                  (q(0,1,0),q(0,1,1),q(1,1,1),q(1,1,0)),(q(0,0,0),q(0,1,0),q(1,1,0),q(1,0,0)),(q(0,0,1),q(1,0,1),q(1,1,1),q(0,1,1))):
            f = bm.faces.new(c); f.material_index = mi
    mass, cut, det = bmesh.new(), bmesh.new(), bmesh.new()
    B = lambda *a: box(mass, *a)
    B(W, E, S_V, N_NE, -2.63, G)                                        # plinth
    B(W, E, S, N_GF, G, F1); B(W, -12.0, N_GF, N, G, F1)                # ground floor
    B(W, -16.35, N, N_NW, G, R1)                                        # north-west fin
    B(W, E, S_V, N, F1, F2); B(-13.7, E, N, N_NE, F1, F2); B(W, -13.7, N, N_NW, F1, F2)   # first floor slab
    B(W, E, S, N, F2, R1)                                               # first floor
    for xa, xb in ((-9.05, E), (W, -16.35)): B(xa, xb, S_V, S, F2, R1)    # south veranda fins
    for xa, xb in ((-9.05, E), (-13.7, -13.45)): B(xa, xb, N, N_NE, F2, R1)   # north-east veranda fins
    B(-9.05, -16.35, S_V, S_V + 0.2, F2, F2 + 1.0); B(-9.05, -13.45, N_NE - 0.2, N_NE, F2, F2 + 1.0)
    B(W, E, S_V, N_NW, R1, R2); B(-13.7, E, N_NW, N_NE, R1, R2)         # roof
    for b in ((W, E, S_V, S_V+0.25), (E-0.25, E, S_V, N_NE), (W, W+0.25, S_V, N_NW), (-13.7, E, N_NE-0.25, N_NE),
              (W, -13.45, N_NW-0.25, N_NW), (-13.95, -13.7, N_NW-0.25, N_NE)):
        B(*b, R2, P)                                                    # parapet
    B(W, -12.07, 1.59, 4.38, R2, 9.07); B(-13.82, -12.07, 4.38, 5.24, R2, 9.07); B(W, -12.0, 1.52, 5.31, 9.07, 9.27)   # stair housing
    for x in (-16.3, -12.45):                                            # pergola
        for y in (5.45, 8.4): box(det, x-0.05, x+0.05, y-0.05, y+0.05, R2, 9.0, 1)
    for y in (5.45, 8.4): box(det, -16.35, -12.4, y-0.06, y+0.06, 8.88, 9.0, 1)
    for x in (-16.3, -12.45): box(det, x-0.06, x+0.06, 5.4, 8.45, 8.88, 9.0, 1)
    for i in range(8): y = 5.65 + i*0.36; box(det, -16.3, -12.45, y-0.02, y+0.02, 9.0, 9.06, 1)
    def win(axis, pos, sgn, a0, a1, z0, z1):
        def bx(bm, d0, d1, u0, u1, w0, w1, mi):
            p0, p1 = pos + sgn*d0, pos + sgn*d1
            if axis == 'x': box(bm, p0, p1, u0, u1, w0, w1, mi)
            else: box(bm, u0, u1, p0, p1, w0, w1, mi)
        bx(cut, 0.05, -RD, a0, a1, z0, z1, 0)
        bx(det, -RD + 0.015, -RD + 0.005, a0, a1, z0, z1, 0)
        for u0, u1, w0, w1 in ((a0, a0+FW, z0, z1), (a1-FW, a1, z0, z1), (a0, a1, z0, z0+FW), (a0, a1, z1-FW, z1)):
            bx(det, -RD + 0.06, -RD, u0, u1, w0, w1, 1)
    east = lambda *a: win('x', E, 1, *a); west = lambda *a: win('x', W, -1, *a)
    south = lambda *a: win('y', S, -1, *a); north = lambda y, *a: win('y', y, 1, *a)
    east(-1.45, 0.12, 0.77, 2.27); east(0.65, 1.58, G, 2.07)
    for c in (-1.56, 0.46, 5.04, 7.08): east(c-0.3, c+0.3, 4.17, 5.37)
    east(2.72, 3.32, 4.77, 5.37)
    north(N_GF, -12.0, -9.6, G, 2.27); north(N, -14.05, -13.06, G, 2.27); north(N, -12.51, -9.96, F2, 5.37)
    south(-12.21, -9.8, G, 2.27); south(-12.09, -9.66, F2, 5.37); south(-15.75, -13.17, F2, 5.37)
    west(-0.69, 0.52, 0.97, 2.17); west(2.04, 2.6, 1.6, 2.2); west(5.73, 6.9, 0.97, 2.17)
    west(-1.99, -1.33, 4.17, 5.37); west(0.19, 0.75, 4.17, 5.37); west(2.31, 3.68, 3.97, 5.77); west(6.87, 7.47, 4.77, 5.37)
    win('x', -12.07, 1, 1.92, 2.88, R2, 8.6)
    def tomesh(bm, name):
        bm.normal_update(); m = D.meshes.new(name); bm.to_mesh(m); bm.free(); return m
    mm, cm, dm = tomesh(mass, '_c1_mass'), tomesh(cut, '_c1_cut'), tomesh(det, '_c1_det')
    sc = bpy.context.scene
    mo = D.objects.new('_c1_mass', mm); co = D.objects.new('_c1_cut', cm)
    sc.collection.objects.link(mo); sc.collection.objects.link(co)
    mo.matrix_world = o.matrix_world; co.matrix_world = o.matrix_world
    md = mo.modifiers.new('cut', 'BOOLEAN'); md.operation = 'DIFFERENCE'; md.solver = 'EXACT'; md.object = co; md.use_self = True; md.use_hole_tolerant = True
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    res = D.meshes.new_from_object(mo.evaluated_get(dg))
    D.objects.remove(mo, do_unlink=True); D.objects.remove(co, do_unlink=True); D.meshes.remove(mm); D.meshes.remove(cm)
    bm = bmesh.new(); bm.from_mesh(res)
    for f in bm.faces: f.material_index = 0
    bd = bmesh.new(); bd.from_mesh(dm)
    vmap = [bm.verts.new(v.co) for v in bd.verts]
    for f in bd.faces:
        nf = bm.faces.new([vmap[v.index] for v in f.verts]); nf.material_index = f.material_index + 1
    bd.free()
    final = D.meshes.new('C1 House'); bm.normal_update(); bm.to_mesh(final); bm.free()
    for n in ('Neighbour Massing', 'Neighbour Glazing', 'Anthracite Aluminium'): final.materials.append(D.materials[n])
    old = o.data; o.data = final
    for m in (old, res, dm):
        if m.users == 0: D.meshes.remove(m)
    final.name = 'C1 House'
    return len(final.polygons)
