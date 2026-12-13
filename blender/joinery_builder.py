"""Builds the generated joinery runs in the model, to the ceiling the render assumes. Run inside Blender:

    import sys; sys.path.insert(0, r'<repo>/blender'); import joinery_builder
    joinery_builder.build(r'<repo>')                          # every zone as modelled: no ceiling moves
    joinery_builder.build(r'<repo>', 2.9, {'kitchen': 2.7})   # every zone at 2.9 above its floor, the kitchen at 2.7
    joinery_builder.build(r'<repo>', zones={'hall': 2.8})     # the hall at 2.8, the rest as modelled
    joinery_builder.build(r'<repo>', open={'kitchen-north': True, 'kitchen-west front 3': 60})   # fronts open for a render
    joinery_builder.replaced_faces(r'<repo>')                 # what else lives in the hand-made meshes the runs replace
    joinery_builder.split_non_joinery(r'<repo>')              # what the split would do; dry_run=False to do it

With no argument, build() takes the ceilings in specs/render_ceilings.json, and a zone the file gives no height stays as
modelled; arguments override the file for that call.

The ceiling is an argument, a default plus optional per-zone overrides, in metres above the zone's finished floor
(generators/model_assumptions.py holds the defaults). build() sets each zone's dropped ceiling to it, then generates the
joinery with the door-top rule: the door top is 100 below the lowest thing over the run, ceiling or beam, at most 2 800,
one level line per run. A run that declares its ceiling plan (specs/ceiling_plans: the slab, beams and bulkheads over it) is
built as generated from it instead, its doors up to the slab and stopped under each beam with a filler beside it: build()
checks the plan against the model's structure and stops where they disagree, and scribes the run to the structure alone. A strip, or an end panel beside it, is then scribed to what is really above it where that is at
most 200 over the door top (Mike: the strip takes the whole gap); where it is higher (the slab over a kitchen run under the
beams) it stops 100 over the door top, and the rest is a plasterboard bulkhead by others: listed in the report and built,
for the render, as 'JG <run> by others'.
None of this is a dimension; the drawings never see these ceilings.

Before it builds anything, build() reads the structure over each run (beams, bulkheads and slab, not dropped ceilings) and
stops with an error where it disagrees with the levels recorded in sheets/levels.py (SOFFIT). A strip that still comes out
taller than 200 (a top box left out under a low ceiling) is reported as an ERROR line; the model build carries on.

build() returns, and prints, per run the ceiling, door top and strip that result, and every clash or miss.

Each run is an object, 'JG <run>', with children: its solid carcasses ('JG <run> carcass', hidden from renders, kept for the
plan cut), the same carcasses as 18 mm panels with shelves ('JG <run> panels', render only), and each front on its own
('<run> front <n>', numbered as generators/render_fronts.py says), its origin on its hinge axis, with a drawer box behind a
drawer front. build(..., open={...}) opens fronts for a render: doors 90 degrees, flaps 100, drawers 400 out by default;
every other front is closed. A rebuild replaces only meshes, so every object keeps the collections it was put in; a
new one goes into '<Room> - Joinery' (made under '<Room>' if missing) and into 'Joinery (generated)', an index. The view
layer's exclude flags are never touched. A material tagged with a finish role (finish_role) in the run's collections takes
the place of the render material it stands for, so a rebuild keeps the room's look. A material the joinery needs that the file
lacks (joinery_rows.MADE_MATERIALS: the matt black) is made. Ceilings are set to absolute heights,
so a second call with the same argument changes nothing. Replacing the hand-made meshes of a run stays a separate step
(TASK_joinery_generator.md, plan step 5).
"""
import os, sys
import bpy, bmesh
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

INDEX = 'Joinery (generated)'      # every run's object, as an index; the view layer may exclude it
# The render material each finish role stands in for: a material tagged finish_role takes its place in a run in that room.
ROLE_STANDS_FOR = {'kitchen fronts': 'Matt White Joinery', 'kitchen stone': 'Calacatta Marble'}
# The building fabric a strip closes against. Walls are left out: a ray straight up from inside a room does not need them.
CEILING_COLLECTIONS = ('Ceilings and bulkheads', 'Slab - Ground floor', 'Slab - First floor', 'Slab - Roof',
                       'Beams GF ceiling (S.S.L +2.90)', 'Beams Roof (S.S.L +6.20)')
UP = Vector((0, 0, 1))
UNDERSIDE = 0.001       # vertices this close to an object's lowest point are its underside
IN_PLACE = 0.001        # a ceiling this close to its height is not moved: the defaults were read to the millimetre
RAY_START = 1.500       # above the finished floor: under every ceiling and beam, over the joinery's lower parts
SPLIT_COLLECTION = 'Not joinery (split)'


def mm(v):
    return f'{round(v * 1000)}'


def world_z(o):
    return [(o.matrix_world @ v.co).z for v in o.data.vertices]


def set_underside(o, z):
    """Moves the underside of a ceiling object to world z and leaves its top where it is. Returns how far it moved,
    or a reason it was not moved."""
    if o.data.users - o.data.use_fake_user > 1: return f'{o.name} shares its mesh with another object: not moved'
    zs = world_z(o); low, high = min(zs), max(zs)
    if abs(low - z) < IN_PLACE: return 0.0
    if high - low > UNDERSIDE and z >= high - UNDERSIDE: return f'{o.name} is {mm(high - low)} deep: its underside cannot go up to its top'
    inv = o.matrix_world.inverted()
    for v, vz in zip(o.data.vertices, zs):
        if vz < low + UNDERSIDE:
            p = o.matrix_world @ v.co; v.co = inv @ Vector((p.x, p.y, z))
    o.data.update()
    landed = min(world_z(o))
    if abs(landed - z) > 1e-6: return f'{o.name} was set to {mm(z)} but its underside is at {mm(landed)}'
    return z - low


def set_ceilings(zone_ceilings, zones, floor):
    """Each zone's dropped ceiling to its height, with what hangs from it. Follows the protocol in v4_clean_faces: the
    cleaned meshes go back to their sources before the edit and are cleaned again after it."""
    import v4_clean_faces as clean
    lines, plan = [], []
    for zone, (height, source) in zone_ceilings.items():
        z = floor[zones[zone]['storey']] + height
        objects = [bpy.data.objects.get(n) for n in zones[zone]['ceiling']]
        lines += [f'{zone}: no object {n} in the file' for n, o in zip(zones[zone]['ceiling'], objects) if o is None]
        objects = [o for o in objects if o is not None]
        if not zones[zone]['ceiling']:
            lines.append(f'{zone}: ceiling {mm(height)} ({source}); it is the slab and cannot move: strips are scribed to it')
            continue
        if any(abs(min(world_z(o)) - z) >= IN_PLACE for o in objects): plan.append((zone, z, objects, height, source))
    if not plan: return lines
    restored = any('clean_src' in o for _, _, objects, _, _ in plan for o in objects)
    if restored: clean.restore_sources()
    for zone, z, objects, height, source in plan:
        moved = [set_underside(o, z) for o in objects]
        lines += [f'{zone}: {m}' for m in moved if isinstance(m, str)]
        delta = next((m for m in moved if not isinstance(m, str) and m), 0.0)
        hung = [bpy.data.objects.get(n) for n in zones[zone]['hung']]
        lines += [f'{zone}: no object {n} in the file' for n, o in zip(zones[zone]['hung'], hung) if o is None]
        hung = [o for o in hung if o is not None]
        for o in hung:
            if o.parent in hung: continue         # moves with its parent
            o.matrix_world = Matrix.Translation((0, 0, delta)) @ o.matrix_world
        lines.append(f'{zone}: ceiling set to {mm(height)} ({source}), {mm(delta)} from where it was')
    if restored: clean.clean_all()
    bpy.context.view_layer.update()
    return lines


def structure(collection, name, dropped):
    """What a surface is, for the check against the recorded levels: 'slab', 'beam' (a beam, or an object named as a bulkhead),
    or None for a dropped ceiling, what hangs from it, and any other finish in 'Ceilings and bulkheads' (soffits, coves)."""
    if name in dropped: return None
    if collection.startswith('Slab'): return 'slab'
    return 'beam' if collection.startswith('Beams') or 'Bulkhead' in name else None


def fabric_tree(ignore=(), dropped=(), structure_only=False):
    """One BVH over the ceilings, slabs and beams, in world space, so each ray is a tree lookup and not a scene ray_cast, and
    per polygon what it is (structure()). ignore: the hand-made meshes the runs replace, which a strip must not close against.
    structure_only: only the slabs, beams and bulkheads, which a run with a ceiling plan is scribed to: a raft or other finish by
    others under the slab is not what its joinery meets.
    A mesh cleaned by v4_clean_faces is read from its untouched source: cleaning removes a slab's underside wherever something
    is pressed against it."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    verts, polys, kinds = [], [], []
    for name in CEILING_COLLECTIONS:
        c = bpy.data.collections.get(name)
        if c is None: continue
        for o in c.all_objects:
            if o.type != 'MESH' or o.hide_render or o.name in ignore: continue
            if structure_only and structure(name, o.name, dropped) is None: continue
            source = bpy.data.meshes.get(o.get('clean_src') or '')
            ev = None if source else o.evaluated_get(depsgraph)
            me = source or ev.to_mesh()
            base = len(verts)
            verts += [o.matrix_world @ v.co for v in me.vertices]
            polys += [[base + i for i in p.vertices] for p in me.polygons]
            kinds += [(structure(name, o.name, dropped), o.name)] * len(me.polygons)
            if ev: ev.to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys), kinds


def room_collection(room):
    """'<room> - Joinery', made under '<room>' when the file has neither."""
    name = f'{room} - Joinery'
    c = bpy.data.collections.get(name)
    if c: return c
    parent = bpy.data.collections.get(room)
    if parent is None:
        parent = bpy.data.collections.new(room); bpy.context.scene.collection.children.link(parent)
    c = bpy.data.collections.new(name); parent.children.link(c)
    return c


def role_materials(collections):
    """{render material: the material standing in for it} from the materials tagged with a finish role (finish_role) on the
    objects in these collections: the look the room has now, which a rebuild keeps."""
    found = {}
    for c in collections:
        if c.name == INDEX: continue
        for o in c.all_objects:
            for slot in o.material_slots:
                role = slot.material.get('finish_role') if slot.material else None
                if role in ROLE_STANDS_FOR: found.setdefault(ROLE_STANDS_FOR[role], slot.material)
    return found


def mesh_object(name, boxes, collections, roles, origin=(0.0, 0.0, 0.0)):
    """An object of boxes ((x0, y0, z0, x1, y1, z1), render material), its mesh relative to origin, a material slot per material.
    One already in the file keeps its place and collections: only its mesh is replaced. A new one is linked into collections
    and the index. Returns the object and the materials missing from the file."""
    o = bpy.data.objects.get(name)
    materials = sorted({m for _, m in boxes})
    me, bm = bpy.data.meshes.new(name), bmesh.new()
    ox, oy, oz = origin
    for (x0, y0, z0, x1, y1, z1), m in boxes:
        if min(x1 - x0, y1 - y0, z1 - z0) < 1e-5: continue
        x0, x1, y0, y1, z0, z1 = x0 - ox, x1 - ox, y0 - oy, y1 - oy, z0 - oz, z1 - oz
        vs = [bm.verts.new(p) for p in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
        for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            bm.faces.new([vs[i] for i in f]).material_index = materials.index(m)
    bm.to_mesh(me); bm.free()
    chosen = [roles.get(m) or bpy.data.materials.get(m) for m in materials]
    for m in chosen: me.materials.append(m)
    if o:
        old, o.data = o.data, me
        if old.users == 0: bpy.data.meshes.remove(old)
        me.name = name
        for slot, m in zip(o.material_slots, chosen):
            if slot.link == 'OBJECT': slot.material = m
    else:
        o = bpy.data.objects.new(name, me)
        for c in collections: c.objects.link(o)
        index = bpy.data.collections.get(INDEX)
        if index and index not in collections: index.objects.link(o)
    return o, [m for m, c in zip(materials, chosen) if c is None]


def child_of(o, parent):
    o.parent = parent
    o.matrix_parent_inverse = Matrix.Identity(4)


def set_open(o, at, move):
    """Places a front object: its origin at its pivot, turned or slid by move (closed when move is None)."""
    o.rotation_mode = 'AXIS_ANGLE'
    o.rotation_axis_angle = (0.0, 0.0, 0.0, 1.0)
    o.location = at
    if move is None: return
    if move[0] == 'turn':
        o.rotation_axis_angle = (move[2], *move[1])
    else:
        o.location = tuple(a + d for a, d in zip(at, move[1]))


def build_run(run, rows, room, open_fronts, by_others=()):
    """A run's objects: 'JG <run>' (everything drawn but the fronts and carcasses), 'JG <run> carcass' (the solid carcasses,
    for the plan cut only: not rendered), 'JG <run> panels' (the carcasses as 18 mm panels with shelves: render only), and a
    child object per front, '<run> front <n>', on its pivot, opened as open_fronts says, with its drawer box (render only)
    as its child, and 'JG <run> by others' for the bulkhead boxes over the strip, which are not joinery. Returns (report lines,
    missing materials)."""
    import render_fronts as F
    o = bpy.data.objects.get(f'JG {run}')
    collections = list(o.users_collection) if o else [room_collection(room)]
    roles = role_materials(collections)
    pieces = F.split(run, rows)
    as_boxes = lambda rs: [(r['b'], r['m']) for r in rs if r['kind'] != 'opening']     # an appliance opening is a void
    body, missing = mesh_object(f'JG {run}', as_boxes(pieces['body']), collections, roles)
    collections = list(body.users_collection)
    section, more = mesh_object(f'JG {run} carcass', as_boxes(pieces['section']), collections, roles)
    section.hide_render, section.hide_viewport, section['section_keep'] = True, True, True
    panels, extra = mesh_object(f'JG {run} panels', pieces['panels'], collections, roles)
    panels['render_only'] = True
    missing += more + extra
    for piece in (section, panels): child_of(piece, body)
    walls = bpy.data.objects.get(f'JG {run} by others')
    if by_others:
        walls, extra = mesh_object(f'JG {run} by others', [(b, 'Render White') for b in by_others], collections, roles)
        walls['by_others'], missing = True, missing + extra
        child_of(walls, body)
    elif walls:
        bpy.data.objects.remove(walls, do_unlink=True)
    names, lines = set(), []
    for f in pieces['fronts']:
        row, at = f['row'], f['pivot']
        front, extra = mesh_object(f['name'], [(row['b'], row['m'])], collections, roles, origin=at)
        missing += extra
        child_of(front, body)
        amount = open_fronts.get(f['name'], open_fronts.get(run))
        move = None if amount in (None, False) else F.motion(row, None if amount is True else amount / 1000 if row.get('face') == 'drawers' else amount)
        set_open(front, at, move)
        names.add(f['name'])
        if f['drawer']:
            box, extra = mesh_object(f"{f['name']} box", f['drawer'], collections, roles, origin=at)
            box['render_only'] = True
            child_of(box, front)
            box.location, missing = (0.0, 0.0, 0.0), missing + extra
            names.add(f"{f['name']} box")
        how = {'left': 'door, hinge left', 'right': 'door, hinge right', 'top': 'flap'}.get(row.get('hinge'), row.get('face'))
        lines.append(f"{f['name']}: {how}, {mm(row['b'][5] - row['b'][2])} high at {', '.join(mm(v) for v in row['b'][:3])}"
                     + ('' if move is None else ', open'))
    for stale in [x for x in bpy.data.objects if x.name.startswith(f'{run} front ') and x.name not in names]:
        bpy.data.objects.remove(stale, do_unlink=True)
    return lines, missing


def run_report(run, zone, height, source, door_top, floor, rows, found, tolerance, tallest):
    """What the ceiling gives one run: its door top (None for a run with no door line) and strip, then every clash or miss,
    each bulkhead by others, and each strip taller than its height."""
    strips = sorted((r for r in rows if r['kind'] == 'strip'), key=lambda r: (r['b'][0], r['b'][1]))
    pieces = '; '.join(f"{mm(r['b'][2] - floor)} to {mm(r['b'][5] - floor)} along {mm(max(r['b'][3] - r['b'][0], r['b'][4] - r['b'][1]))}"
                       for r in strips)
    lines = [f'{run}: zone {zone}, ceiling {mm(height)} ({source})' + (f'; door top {mm(door_top)}' if door_top is not None else '')
             + (f'; strip {pieces}' if strips else '')]
    for r, what, a, b, z in found:
        where = f'{a:.3f} to {b:.3f} along {r["o"]}'
        lines.append(f'{run}: nothing above {where}; left at the given ceiling' if what == 'miss' else
                     f'{run}: plasterboard bulkhead by others over {where}, {mm(r["b"][5] - floor)} to {mm(z - floor)}' if what == 'by others' else
                     f'{run}: the first surface over {where} is at {mm(z - floor)}, above the slab underside: stopped there; the slab has a hole' if what == 'capped' else
                     f'{run}: something at {mm(z - floor)} comes down to the door line over {where}: the doors clash with it')
    for r in strips:
        high = r['b'][5] - r['b'][2]
        if r.get('strip_height') and high > max(r['strip_height'], tallest) + tolerance:
            lines.append(f"ERROR {run}: a strip {mm(high)} high over {r['b'][0]:.3f}, {r['b'][1]:.3f}, over {mm(max(r['strip_height'], tallest))}: Mike, never taller")
    return lines


def make_missing_materials(made):
    """Makes each material of made ({name: {base_color, roughness}}) the file lacks. One already there is left as it is: it may
    have been tuned for the room's look."""
    for name, s in made.items():
        if bpy.data.materials.get(name): continue
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes.get('Principled BSDF')
        b.inputs['Base Color'].default_value = (*s['base_color'], 1)
        b.inputs['Roughness'].default_value = s['roughness']


def use_repo(repo):
    """Put the repo's sheets, generators and blender folders first on the path, and forget any module of theirs that Blender
    still holds from another checkout: a levels.py without SOFFIT, imported from an older checkout, broke the first build."""
    folders = [os.path.abspath(os.path.join(repo, d)) for d in ('sheets', 'generators', 'blender')]
    for d in reversed(folders):
        while d in sys.path: sys.path.remove(d)
        sys.path.insert(0, d)
    ours = {f[:-3] for d in folders for f in os.listdir(d) if f.endswith('.py')}
    for name in ours & set(sys.modules):
        where = os.path.abspath(getattr(sys.modules[name], '__file__', None) or '')
        if os.path.dirname(where) not in folders: del sys.modules[name]


def build(repo, default=None, zones=None, open=None):
    """default: the ceiling of every zone, metres above its finished floor; zones: {zone: ceiling} where it differs.
    A zone given neither stays as modelled. open: {run or front name: True for the default opening, or degrees for a door or
    flap, or millimetres for a drawer}; a front's own entry wins over its run's. Every front not named is closed."""
    use_repo(repo)
    import joinery_rows, to_suit, model_assumptions as M
    make_missing_materials(joinery_rows.MADE_MATERIALS)
    from levels import SOFFIT
    zone_ceilings = M.ceilings(default, zones, M.render_ceilings())
    report = set_ceilings(zone_ceilings, M.ZONES, joinery_rows.FINISHED_FLOOR)
    dropped = {n for z in M.ZONES.values() for n in z['ceiling'] + z['hung']}
    replaced = {n for s in joinery_rows.load_specs() for n in s.get('replaces', [])}
    tree, kinds = fabric_tree(replaced, dropped)
    structure_tree, structure_kinds = fabric_tree(replaced, dropped, structure_only=True)

    def cast_up(x, y, z):
        hit = tree.ray_cast(Vector((x, y, z)), UP)
        return None if hit[0] is None else hit[0].z

    def structure_cast_up(x, y, z):
        hit = structure_tree.ray_cast(Vector((x, y, z)), UP)
        return None if hit[0] is None else hit[0].z

    def structure_up(x, y, z):
        hit = tree.ray_cast(Vector((x, y, z)), UP)
        return None if hit[0] is None else (hit[0].z, *kinds[hit[2]])

    def structure_only_up(x, y, z):
        hit = structure_tree.ray_cast(Vector((x, y, z)), UP)
        return None if hit[0] is None else (hit[0].z, *structure_kinds[hit[2]])

    specs = {s['run']: s for s in joinery_rows.load_specs()}
    missing_zone = sorted(set(specs) - set(M.RUN_ZONE))
    if missing_zone: raise KeyError(f'no zone in model_assumptions.RUN_ZONE for {", ".join(missing_zone)}')
    run_ceiling = {run: zone_ceilings[M.RUN_ZONE[run]] for run in specs}
    planned = {run for run, s in specs.items() if 'ceiling_plan' in s}
    for run in planned:
        run_ceiling[run] = (joinery_rows.reference_ceiling(specs[run]), f"specs/ceiling_plans/{specs[run]['ceiling_plan']}.json")
    reference, _ = joinery_rows.generate()
    disagree = []
    for run, rows in reference.items():
        spec = specs[run]
        if spec['type'] not in joinery_rows.TYPES_WITH_DOOR_TOP or spec.get('freestanding'): continue
        boxes = [r['b'] for r in rows]
        plan = [min(b[0] for b in boxes), min(b[1] for b in boxes), 0, max(b[3] for b in boxes), max(b[4] for b in boxes), 0]
        floor = joinery_rows.finished_floor(spec)
        if spec['storey'] in SOFFIT:
            if run in planned:      # what it is scribed to: the structure, seen through any finish under it, at each of its front planes
                found = to_suit.structure_over(plan, structure_only_up, floor + RAY_START, to_suit.front_planes(rows))
            else:
                found = to_suit.structure_over(plan, structure_up, floor + RAY_START)
            disagree += [f'{run}: {b}' for b in to_suit.level_breaks(found, SOFFIT[spec['storey']], floor)]
            if run in planned:
                items = joinery_rows.ceiling_plan(spec['ceiling_plan'])[1]
                disagree += [f'{run}: {b}' for b in to_suit.undeclared(found, items, floor)]
                report += [f'{run}: {n}, in its ceiling plan, is not a beam or bulkhead over it in the model: built to the plan' for n in to_suit.unfound(found, items, plan, floor)]
        if run in planned: continue        # generated to its ceiling plan, never lowered to what the model has over it
        lowest = to_suit.lowest_over(plan, cast_up, floor + RAY_START)
        if lowest is None: report.append(f'{run}: nothing over the run; the door top follows the zone ceiling')
        elif lowest - floor < run_ceiling[run][0]: run_ceiling[run] = (lowest - floor, 'the lowest thing over the run')
    if disagree:
        for line in report + disagree: print(line)
        raise RuntimeError('the structure in the model disagrees with the levels recorded in sheets/levels.py, so nothing was built:\n'
                           + '\n'.join(disagree))
    generated, _ = joinery_rows.generate({run: h for run, (h, _) in run_ceiling.items() if run not in planned})
    for run, rows in generated.items():
        spec, zone = specs[run], M.RUN_ZONE[run]
        slab = M.SLAB_ZONE[spec['storey']]
        height, source = run_ceiling[run]
        door_top = joinery_rows.door_top(spec, height) if spec['type'] in joinery_rows.TYPES_WITH_DOOR_TOP else None
        floor = joinery_rows.finished_floor(spec)
        cap = joinery_rows.FINISHED_FLOOR[spec['storey']] + M.ZONE_CEILING[slab]
        if run in planned:      # each part already meets its beam, soffit or the slab: scribed to the structure for what the model adds
            rows, found = to_suit.resolve(rows, to_suit.with_plan(structure_cast_up, joinery_rows.ceiling_plan(spec['ceiling_plan'])[1], floor), cap=cap)
        else:
            reach = None if door_top is None else (floor + door_top + joinery_rows.STRIP_MAX, floor + door_top + joinery_rows.strip_height(spec))
            rows, found = to_suit.resolve(rows, cast_up, cap=cap, reach=reach)
        report += run_report(run, zone, height, source, door_top, floor, rows, found, joinery_rows.STRIP_TOLERANCE, joinery_rows.STRIP_MAX)
        fronts, missing = build_run(run, rows, spec['room'], open or {}, to_suit.bulkheads(found))
        report += [f'{run}: no material {m} in the file' for m in sorted(set(missing))] + fronts
        report.append(f"{run}: JG {run} is in {', '.join(c.name for c in bpy.data.objects[f'JG {run}'].users_collection)}")
    named = {line.split(':')[0] for line in report} | set(specs)
    report += [f'open: nothing is called {key}' for key in sorted(open or {}) if key not in named]
    bpy.context.view_layer.update()       # the fronts' world matrices, for a plan cut in the same script
    for line in report: print(line)
    return report


def replaced_faces(repo):
    """Per hand-made mesh a spec replaces, its faces by material, marking each material that is not a joinery finish: the stone,
    appliances, sinks and taps that must be split into their own objects before the mesh is hidden. Changes nothing.
    'Black Glass' is the plinth's finish and also an oven's door: check those faces by eye."""
    lines = []
    for name, o, faces, action in replaced_meshes(repo, lines):
        for m, ps in sorted(faces.items()):
            what, why = action(m)
            mark = '' if what == 'keep' else f'  {what.upper()}: {why}'
            lines.append(f'{name}: {m}: {len(ps)} faces, {z_range(o, ps)} high{mark}')
    for line in lines: print(line)
    return lines


def replaced_meshes(repo, lines):
    """(name, object, {material: [faces]}, action(material)) for each mesh the specs replace, once each."""
    use_repo(repo)
    import joinery_rows, replaced_meshes as R
    joinery = set(joinery_rows.RENDER_MATERIAL.values())
    for name in sorted({n for s in joinery_rows.load_specs() for n in s.get('replaces', [])}):
        o = bpy.data.objects.get(name)
        if o is None or o.type != 'MESH':
            lines.append(f'{name}: no mesh of that name in the file'); continue
        faces = {}
        for p in o.data.polygons:
            m = o.material_slots[p.material_index].material if p.material_index < len(o.material_slots) else None
            faces.setdefault(m.name if m else '(no material)', []).append(p)
        yield name, o, faces, lambda m, name=name: R.action(name, m, joinery)


def z_range(o, faces):
    zs = [(o.matrix_world @ o.data.vertices[i].co).z for p in faces for i in p.vertices]
    return f'{mm(min(zs))} to {mm(max(zs))}'


def drop_faces(me, drop):
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if drop(f)], context='FACES')
    bm.to_mesh(me); bm.free(); me.update()


def split_non_joinery(repo, dry_run=True):
    """Takes what is not joinery out of each mesh the specs replace, before any is hidden: each material to keep for the renders
    becomes its own object, '<mesh> - <material>', in the 'Not joinery (split)' collection; a part to delete goes. A copy keeps
    the mesh's UVs, modifiers and parent. With dry_run (the default) it only reports what it would do."""
    import replaced_meshes as R
    lines, collection = [], None
    for name, o, faces, action in list(replaced_meshes(repo, lines)):
        todo = [(m, ps) + action(m) for m, ps in sorted(faces.items()) if action(m)[0] != 'keep']
        done = sorted(ob.name for ob in bpy.data.objects if ob.name.startswith(f'{name} - '))
        gone = [m for (mesh, m), (what, _) in R.OVERRIDES.items() if mesh == name and what == 'delete' and m not in faces]
        if done or gone:
            lines.append(f'{name}: already split' + (f": {', '.join(done)}" if done else '') + (f"; already deleted: {', '.join(gone)}" if gone else ''))
        if not todo: continue
        if 'clean_src' in o: lines.append(f'{name}: a cleaned mesh (v4_clean_faces): split its source instead; left as it is'); continue
        if o.data.users - o.data.use_fake_user > 1: lines.append(f'{name}: shares its mesh with another object; left as it is'); continue
        slots = {m: {i for i, s in enumerate(o.material_slots) if (s.material.name if s.material else '(no material)') == m} for m, *_ in todo}
        for m, ps, what, why in todo:
            target = f'{name} - {m}'
            if what == 'split' and bpy.data.objects.get(target):
                lines.append(f'{target}: already split; left as it is'); slots.pop(m); continue
            verb = ('would ' if dry_run else '') + ('split out' if what == 'split' else 'delete')
            lines.append(f'{name}: {m} ({why}): {verb} {len(ps)} faces, {z_range(o, ps)} high' + (f' as {target}' if what == 'split' else ''))
            if dry_run or what != 'split': continue
            if collection is None:
                collection = bpy.data.collections.get(SPLIT_COLLECTION) or bpy.data.collections.new(SPLIT_COLLECTION)
                if collection.name not in bpy.context.scene.collection.children: bpy.context.scene.collection.children.link(collection)
            part = o.copy(); part.data = o.data.copy(); part.name = part.data.name = target
            collection.objects.link(part)
            drop_faces(part.data, lambda f, keep=slots[m]: f.material_index not in keep)
        if not dry_run:
            gone = set().union(*slots.values()) if slots else set()
            drop_faces(o.data, lambda f: f.material_index in gone)
    for line in lines: print(line)
    return lines
