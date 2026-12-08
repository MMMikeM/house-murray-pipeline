"""Builds the generated joinery runs in the model, from the same rows the joinery sheets draw. Run inside Blender:

    import sys; sys.path.insert(0, r'<repo>/blender'); import joinery_builder; joinery_builder.build(r'<repo>')

A part marked "top": "to suit" (the strip above the doors, an end panel beside it) is raised to the model's own ceiling
geometry above it: a render choice, not a dimension. build() returns, and prints, every run where the model's ceiling
leaves less than the run's least clearance above the door line, finds nothing above a part, or disagrees with
generators/model_assumptions.py.

Nothing in the model is deleted or relinked: the runs go into their own collection, rebuilt on every call. Replacing
the hand-made meshes of a run stays a separate step (TASK_joinery_generator.md, plan step 5).
"""
import os, sys
import bpy, bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

COLLECTION = 'Joinery (generated)'
# The building fabric a strip closes against. Walls are left out: a ray straight up from inside a room does not need them.
CEILING_COLLECTIONS = ('Ceilings and bulkheads', 'Slab - Ground floor', 'Slab - First floor', 'Slab - Roof',
                       'Beams GF ceiling (S.S.L +2.90)', 'Beams Roof (S.S.L +6.20)')
UP = Vector((0, 0, 1))


def fabric_tree():
    """One BVH over the ceilings, slabs and beams, in world space, so each ray is a tree lookup and not a scene ray_cast."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    verts, polys = [], []
    for name in CEILING_COLLECTIONS:
        c = bpy.data.collections.get(name)
        if c is None: continue
        for o in c.all_objects:
            if o.type != 'MESH' or o.hide_render: continue
            ev = o.evaluated_get(depsgraph)
            me = ev.to_mesh()
            base = len(verts)
            verts += [ev.matrix_world @ v.co for v in me.vertices]
            polys += [[base + i for i in p.vertices] for p in me.polygons]
            ev.to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys)


def run_object(name, rows, collection):
    """One mesh per run, a box per row, a material slot per render material."""
    old = bpy.data.objects.get(name)
    if old: bpy.data.objects.remove(old, do_unlink=True)
    materials = sorted({r['m'] for r in rows})
    me, bm = bpy.data.meshes.new(name), bmesh.new()
    for r in rows:
        if r['kind'] == 'opening': continue          # an appliance opening is a void, not a box
        x0, y0, z0, x1, y1, z1 = r['b']
        if min(x1 - x0, y1 - y0, z1 - z0) < 1e-5: continue
        vs = [bm.verts.new(p) for p in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
        for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            bm.faces.new([vs[i] for i in f]).material_index = materials.index(r['m'])
    bm.to_mesh(me); bm.free()
    missing = [m for m in materials if m not in bpy.data.materials]
    for m in materials: me.materials.append(bpy.data.materials.get(m))
    o = bpy.data.objects.new(name, me); collection.objects.link(o)
    return missing


def build(repo):
    sys.path.insert(0, os.path.join(repo, 'generators'))
    import joinery_rows, to_suit, model_assumptions
    tree = fabric_tree()

    def cast_up(x, y, z):
        hit = tree.ray_cast(Vector((x, y, z)), UP)
        return None if hit[0] is None else hit[0].z

    collection = bpy.data.collections.get(COLLECTION) or bpy.data.collections.new(COLLECTION)
    if collection.name not in bpy.context.scene.collection.children: bpy.context.scene.collection.children.link(collection)
    generated, _ = joinery_rows.generate()
    assumed = {run: model_assumptions.ASSUMED_CEILING_Z[zone] for run, zone in model_assumptions.RUN_ZONE.items()}
    report = []
    for run, rows in generated.items():
        rows, notes = to_suit.resolve(rows, cast_up, assumed)
        report += notes
        report += [f'{run}: no material {m} in the file' for m in run_object(f'JG {run}', rows, collection)]
    for line in report: print(line)
    return report
