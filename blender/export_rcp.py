"""Refreshes the model export the tests and the RCP sheets read, tests/fixtures/renders/archive/_previews/rcp.json, from the open
model. Run inside Blender:

    import sys; sys.path.insert(0, r'<repo>/blender'); import export_rcp
    export_rcp.export(r'<repo>')

It rewrites the beams (every mesh in a 'Beams ...' collection) and ceil (every mesh in 'Ceilings and bulkheads': ceilings,
bulkheads, soffits, lights' diffusers) lists, each as a world-space box (x0, y0, z0, x1, y1, z1) in metres. The lights list
is kept as it is: which lamps it holds was chosen by hand."""
import json, os
import bpy

PATH = os.path.join('tests', 'fixtures', 'renders', 'archive', '_previews', 'rcp.json')
CEILINGS = 'Ceilings and bulkheads'


def world_box(o, depsgraph):
    ev = o.evaluated_get(depsgraph)
    me = ev.to_mesh()
    points = [o.matrix_world @ v.co for v in me.vertices]
    ev.to_mesh_clear()
    if not points: return None
    return [round(min(p[i] for p in points), 3) for i in range(3)] + [round(max(p[i] for p in points), 3) for i in range(3)]


def export(repo):
    path = os.path.join(repo, PATH)
    data = json.load(open(path, encoding='utf-8'))
    depsgraph = bpy.context.evaluated_depsgraph_get()
    beams, ceil = [], []
    for c in bpy.data.collections:
        if not c.name.startswith('Beams'): continue
        for o in c.all_objects:
            box = world_box(o, depsgraph) if o.type == 'MESH' else None
            if box: beams.append({'n': o.name, 'b': box, 'c': c.name[:8]})
    c = bpy.data.collections.get(CEILINGS)
    for o in (c.all_objects if c else []):
        box = world_box(o, depsgraph) if o.type == 'MESH' else None
        if box: ceil.append({'n': o.name, 'b': box, 'm': [s.material.name for s in o.material_slots if s.material]})
    data['beams'], data['ceil'] = beams, sorted(ceil, key=lambda e: e['n'])
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=True, separators=(', ', ': '))
    print(f'{path}: {len(beams)} beams, {len(ceil)} ceilings and bulkheads; {len(data["lights"])} lights kept')
    return path
