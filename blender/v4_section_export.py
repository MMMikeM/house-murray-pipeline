
"""Plan section export for the contractor drawings: slice building objects at a height and write 2D segments per mesh island.
section_export(z, path) -> {'z': z, 'objs': [{'name','col','bb','isl': [[[x1,y1,x2,y2], ...] per island]}]}
Cleaned fabric is sliced from its '[source]' mesh so every box closes. Door leaves, curtains and plants are left out."""
import bpy, json, os
D = bpy.data
SECTION_COLS = {'GF Furniture', 'Structural Columns (locked)', 'GF Windows & Doors', 'DV2 Windows & Doors', 'DV2 Kitchen', 'Stairs',
                'Walls - Ground floor', 'V4 WC Refit', 'GF Bathrooms', 'FF Bathrooms', 'FF Furniture', 'FF Windows & Doors',
                'Walls - First floor', 'Walls - Roof and stair tower', 'Balcony',
                'Kitchen - Joinery', 'Kitchen - Stone', 'Kitchen - Appliances', 'Kitchen - Sink and tap'}
SECTION_SKIP = ('Curtain', 'Sheer', 'Plant', 'Olive', 'Leaf', 'Monstera', 'Strelitzia', 'Succulent', 'Tree', 'Handle', 'Vase', 'Book', 'Print', 'Tech', 'Styling', 'Towel', 'Bottle', 'Art ', 'Clothes')

def _islands(me):
    par = list(range(len(me.vertices)))
    def f(i):
        while par[i] != i:
            par[i] = par[par[i]]; i = par[i]
        return i
    for e in me.edges:
        a, b = f(e.vertices[0]), f(e.vertices[1])
        if a != b: par[a] = b
    return [f(i) for i in range(len(me.vertices))]

def _slice(o, me, z):
    M = o.matrix_world
    W = [M @ v.co for v in me.vertices]
    root = _islands(me)
    zc = z + 1e-6
    out = {}
    for p in me.polygons:
        vs = list(p.vertices)
        pts = []
        for i in range(len(vs)):
            a, b = W[vs[i]], W[vs[(i + 1) % len(vs)]]
            da, db = a.z - zc, b.z - zc
            if (da < 0) != (db < 0):
                t = da / (da - db)
                pts.append((a.x + t * (b.x - a.x), a.y + t * (b.y - a.y)))
        if len(pts) < 2: continue
        if len(pts) > 2:
            dx = max(q[0] for q in pts) - min(q[0] for q in pts); dy = max(q[1] for q in pts) - min(q[1] for q in pts)
            pts.sort(key=(lambda q: q[0]) if dx >= dy else (lambda q: q[1]))
        segs = out.setdefault(root[vs[0]], [])
        for i in range(0, len(pts) - 1, 2):
            (x1, y1), (x2, y2) = pts[i], pts[i + 1]
            if abs(x1 - x2) + abs(y1 - y2) > 1e-7:
                segs.append([round(x1, 4), round(y1, 4), round(x2, 4), round(y2, 4)])
    return [s for s in out.values() if s]

def section_export(z, path):
    dg = bpy.context.evaluated_depsgraph_get()
    objs = []
    for o in D.objects:
        if o.type != 'MESH': continue
        listed = [c.name for c in o.users_collection if c.name in SECTION_COLS]      # an object may sit in several collections
        if not listed: continue
        col = listed[0]
        if any(w in o.name for w in SECTION_SKIP): continue
        if o.get('render_only'): continue          # the builder's hollow carcasses and drawer boxes: the plan cuts its solid ones
        if o.hide_render and not col.startswith('Structural Columns') and not o.get('section_keep'): continue
        bb = [o.matrix_world @ __import__('mathutils').Vector(c) for c in o.bound_box]
        z0, z1 = min(v.z for v in bb), max(v.z for v in bb)
        if not (z0 < z < z1): continue
        src = o.get('clean_src')
        if src and src in D.meshes:
            me = D.meshes[src]; isl = _slice(o, me, z)
        else:
            oe = o.evaluated_get(dg); me = oe.to_mesh(); isl = _slice(o, me, z); oe.to_mesh_clear()
        if not isl: continue
        objs.append(dict(name=o.name, col=col, bb=[round(min(v.x for v in bb), 3), round(min(v.y for v in bb), 3), round(z0, 3),
                                                   round(max(v.x for v in bb), 3), round(max(v.y for v in bb), 3), round(z1, 3)], isl=isl))
    objs.sort(key=lambda d: d['name'])
    json.dump({'z': z, 'objs': objs}, open(path, 'w'))
    return len(objs)
