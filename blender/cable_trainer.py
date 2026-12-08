"""cable_trainer.py: wall-mounted dual-pulley cable trainer (AMILA TUG-style), 107 W x 221 H x 28 D.

One mesh object with material slots. Local frame: x across the width (centred), y out from the
wall (0 = back face, front towards +y... flipped at the end so the front faces -Y), z up from the floor.
    bpy.data.texts["cable_trainer.py"].as_module().build(loc=(3.842, 2.45, 0), rot_z_deg=-90)
"""
import bpy, bmesh, math
from mathutils import Matrix, Vector

NAME = "OF Cable Trainer"
MATS = ["Powder Coat Black", "Anodised Aluminium", "Chrome", "Black_Rubber", "Black Steel"]
BLACK, ALU, CHROME, RUBBER, PLATE = range(5)


def _box(bm, x0, x1, y0, y1, z0, z1, mi):
    r = bmesh.ops.create_cube(bm, size=1.0)
    vs = r["verts"]
    bmesh.ops.scale(bm, vec=(x1 - x0, y1 - y0, z1 - z0), verts=vs)
    bmesh.ops.translate(bm, vec=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), verts=vs)
    for f in {f for v in vs for f in v.link_faces}:
        f.material_index = mi


def _cyl(bm, p, axis, r, length, mi, seg=24):
    """Cylinder centred on p, axis 'x' | 'y' | 'z'."""
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=length)
    vs = res["verts"]
    rot = {"z": Matrix(), "x": Matrix.Rotation(math.pi / 2, 4, "Y"), "y": Matrix.Rotation(math.pi / 2, 4, "X")}[axis]
    bmesh.ops.transform(bm, matrix=Matrix.Translation(p) @ rot, verts=vs)
    for f in {f for v in vs for f in v.link_faces}:
        f.material_index = mi
        f.smooth = True


def _geometry(bm):
    W2 = 0.535
    # frame: base, top cap, side columns, back panel
    _box(bm, -W2, W2, 0.0, 0.14, 0.0, 0.06, BLACK)
    for sx in (-1, 1):                                   # little levelling feet
        for fx in (0.15, 0.42):
            _box(bm, sx * fx - 0.03, sx * fx + 0.03, 0.03, 0.11, -0.0, 0.008, RUBBER)
    _box(bm, -W2, W2, 0.0, 0.12, 2.17, 2.21, BLACK)
    for sx in (-1, 1):
        _box(bm, min(sx * 0.375, sx * W2), max(sx * 0.375, sx * W2), 0.0, 0.08, 0.06, 2.17, BLACK)
    _box(bm, -0.375, 0.375, 0.0, 0.025, 0.06, 2.17, BLACK)
    # silver height rails and their top/bottom pulley housings
    for sx in (-1, 1):
        x = sx * 0.455
        _box(bm, x - 0.022, x + 0.022, 0.08, 0.115, 0.08, 2.14, ALU)
        _cyl(bm, Vector((x, 0.06, 2.12)), "x", 0.035, 0.03, BLACK)
        _cyl(bm, Vector((x, 0.06, 0.12)), "x", 0.035, 0.03, BLACK)
        # sliding carriage with its locking knob
        _box(bm, x - 0.045, x + 0.045, 0.07, 0.17, 1.42, 1.62, BLACK)
        _cyl(bm, Vector((x + sx * 0.06, 0.15, 1.45)), "x", 0.014, 0.05, CHROME)
        # swivel pulley outboard, facing the room
        px = sx * 0.60
        _box(bm, min(x + sx * 0.045, px), max(x + sx * 0.045, px), 0.11, 0.14, 1.53, 1.57, BLACK)
        _cyl(bm, Vector((px, 0.155, 1.55)), "y", 0.072, 0.035, BLACK)
        _cyl(bm, Vector((px, 0.155, 1.55)), "y", 0.022, 0.045, ALU)
        # carabiner and D-handle hanging from the pulley
        _cyl(bm, Vector((px + sx * 0.05, 0.155, 1.46)), "z", 0.006, 0.07, CHROME, 12)
        for dz in (0,):
            pass
        hx = px + sx * 0.05
        _cyl(bm, Vector((hx - 0.03, 0.155, 1.35)), "z", 0.006, 0.13, BLACK, 10)   # strap sides
        _cyl(bm, Vector((hx + 0.03, 0.155, 1.35)), "z", 0.006, 0.13, BLACK, 10)
        _cyl(bm, Vector((hx, 0.155, 1.28)), "x", 0.017, 0.11, RUBBER)            # grip
        # cable down the rail (thin line)
        _cyl(bm, Vector((x, 0.125, 0.86)), "z", 0.0025, 1.54, BLACK, 8)
    # accessory shelf, hooks and the chrome bar
    _box(bm, -0.26, 0.26, 0.025, 0.13, 1.57, 1.585, BLACK)
    _box(bm, -0.26, 0.26, 0.115, 0.13, 1.585, 1.605, BLACK)
    for hx, hz in ((-0.05, 1.47), (0.05, 1.47), (-0.24, 1.33), (-0.15, 1.33), (0.15, 1.33), (0.24, 1.33)):
        _box(bm, hx - 0.012, hx + 0.012, 0.025, 0.095, hz, hz + 0.02, BLACK)
        _box(bm, hx - 0.012, hx + 0.012, 0.075, 0.095, hz + 0.02, hz + 0.05, BLACK)
    _cyl(bm, Vector((0.0, 0.085, 1.065)), "x", 0.015, 0.62, CHROME)
    for sx in (-1, 1):
        _box(bm, sx * 0.31 - 0.015, sx * 0.31 + 0.015, 0.025, 0.09, 1.045, 1.085, BLACK)
    # two selectorised weight stacks
    for cx in (-0.15, 0.15):
        z = 0.08
        for i in range(18):
            _box(bm, cx - 0.05, cx + 0.05, 0.035, 0.11, z, z + 0.027, PLATE)
            z += 0.030
        _box(bm, cx - 0.05, cx + 0.05, 0.035, 0.11, z, z + 0.06, BLACK)              # top plate
        _box(bm, cx - 0.008, cx + 0.008, 0.035, 0.11, z + 0.06, z + 0.09, CHROME)    # selector head
        _cyl(bm, Vector((cx, 0.115, 0.40)), "y", 0.008, 0.02, CHROME, 12)         # pin knob
        for gx in (-0.065, 0.065):                                                 # guide rods
            _cyl(bm, Vector((cx + gx, 0.07, 0.42)), "z", 0.007, 0.70, CHROME, 12)


def build(loc=(3.842, 2.45, 0.0), rot_z_deg=-90.0, col_name="GF Furniture"):
    old = bpy.data.objects.get(NAME)
    if old:
        me_old = old.data
        bpy.data.objects.remove(old)
        if me_old.users == 0:
            bpy.data.meshes.remove(me_old)
    bm = bmesh.new()
    _geometry(bm)
    # flip so the front faces local -Y (wall at y = 0, unit in front of it)
    bmesh.ops.scale(bm, vec=(1, -1, 1), verts=bm.verts)
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    me = bpy.data.meshes.new(NAME)
    bm.to_mesh(me)
    bm.free()
    for m in MATS:
        me.materials.append(bpy.data.materials[m])
    o = bpy.data.objects.new(NAME, me)
    bpy.data.collections[col_name].objects.link(o)
    o.location = loc
    o.rotation_euler = (0, 0, math.radians(rot_z_deg))
    bev = o.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.002
    bev.segments = 2
    bev.limit_method = "ANGLE"
    bev.harden_normals = False
    return {"object": o.name, "verts": len(me.vertices)}
