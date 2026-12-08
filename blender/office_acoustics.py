"""office_acoustics.py: wood wool ceiling rafts + fabric-wrapped rockwool panels behind the monitors.

    bpy.data.texts["office_acoustics.py"].as_module().build()
Replaces the thin felt squares (moved to Retired).
"""
import bpy, bmesh, math
from mathutils import Vector

COL = "GF Furniture"
RET = "Retired (hidden)"
CEIL = 3.0


def _hl():
    return bpy.app.driver_namespace["HL"]


def _kill(prefix):
    for o in [o for o in bpy.data.objects if o.name.startswith(prefix)]:
        me = o.data if o.type == "MESH" else None
        bpy.data.objects.remove(o)
        if me and me.users == 0:
            bpy.data.meshes.remove(me)


def _retire(name):
    o = bpy.data.objects.get(name)
    if not o:
        return
    for c in list(o.users_collection):
        c.objects.unlink(o)
    bpy.data.collections[RET].objects.link(o)
    o.hide_render = True


def _lin(c):
    return tuple(x ** 2.2 for x in c)


def wood_wool_mat():
    name = "Wood Wool Natural"
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links
    b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord")
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1.0, 1.0, 1.0)
    L.new(tc.outputs["Object"], mp.inputs["Vector"])
    # tangled fibres: two stretched noises at different angles, max-blended
    def fibre(rot, sx):
        m2 = N.new("ShaderNodeMapping"); m2.inputs["Rotation"].default_value = (0, 0, rot); m2.inputs["Scale"].default_value = (sx, sx * 0.1, sx)
        L.new(mp.outputs["Vector"], m2.inputs["Vector"])
        n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 9.0; n.inputs["Detail"].default_value = 6; n.inputs["Distortion"].default_value = 2.5
        L.new(m2.outputs["Vector"], n.inputs["Vector"])
        return n
    a, c = fibre(0.6, 30), fibre(-0.9, 26)
    mx = N.new("ShaderNodeMath"); mx.operation = "MAXIMUM"
    L.new(a.outputs["Fac"], mx.inputs[0]); L.new(c.outputs["Fac"], mx.inputs[1])
    ramp = N.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.42; ramp.color_ramp.elements[0].color = (*_lin((0.64, 0.58, 0.49)), 1)
    ramp.color_ramp.elements[1].position = 0.70; ramp.color_ramp.elements[1].color = (*_lin((0.90, 0.85, 0.76)), 1)
    L.new(mx.outputs["Value"], ramp.inputs["Fac"]); L.new(ramp.outputs["Color"], b.inputs["Base Color"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.9; bp.inputs["Distance"].default_value = 0.004
    L.new(mx.outputs["Value"], bp.inputs["Height"]); L.new(bp.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = 0.95
    return m


def fabric_mat(name, srgb):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*_lin(srgb), 1); b.inputs["Roughness"].default_value = 0.92
    if "Sheen Weight" in b.inputs:
        b.inputs["Sheen Weight"].default_value = 0.35
    w = nt.nodes.new("ShaderNodeTexWave"); w.inputs["Scale"].default_value = 900; w.wave_type = "BANDS"
    w2 = nt.nodes.new("ShaderNodeTexWave"); w2.inputs["Scale"].default_value = 900; w2.bands_direction = "Y"
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"
    nt.links.new(w.outputs["Fac"], mul.inputs[0]); nt.links.new(w2.outputs["Fac"], mul.inputs[1])
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.25; bp.inputs["Distance"].default_value = 0.0005
    nt.links.new(mul.outputs["Value"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def rafts():
    """Two suspended rafts of 1200 x 600 x 35 wood wool panels, 100 mm below the slab,
    either side of the ceiling light (x 1.9)."""
    _kill("OF Raft")
    HL = _hl(); wood_wool_mat()
    t, drop, gap = 0.035, 0.10, 0.003
    z1 = CEIL - drop; z0 = z1 - t
    for tag, x0 in (("Desk", 0.40), ("Training", 2.20)):
        for i in range(4):
            y0 = 0.80 + i * 0.60
            o = HL["box"](f"OF Raft {tag} Panel {i+1}", x0, x0 + 1.20, y0 + gap / 2, y0 + 0.60 - gap / 2, z0, z1, "Wood Wool Natural", COL, 0.002, 2)
            HL["uv_metres"](o)
        for hx in (x0 + 0.15, x0 + 1.05):                       # hanger wires
            for hy in (0.95, 3.05):
                _wire(f"OF Raft {tag} Hanger", hx, hy, z1, CEIL)


def _wire(name, x, y, z0, z1):
    bm = bmesh.new()
    r = bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.0015, radius2=0.0015, depth=z1 - z0)
    bmesh.ops.translate(bm, vec=(x, y, (z0 + z1) / 2), verts=r["verts"])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(bpy.data.materials["Brushed Steel"])
    o = bpy.data.objects.new(name, me); bpy.data.collections[COL].objects.link(o)


def wall_panels():
    """50 mm fabric-wrapped rockwool panels in the band between the desk and the lower shelf,
    i.e. at seated speaking height, behind the monitors."""
    _kill("OF Acoustic Panel")
    for n in ("OF Felt Panel Sage", "OF Felt Panel Mushroom", "OF Felt Panel Eucalyptus"):
        _retire(n)
    HL = _hl(); fabric_mat("Fabric Sage", (0.57, 0.61, 0.47))
    x0, x1 = 0.252, 0.302
    z0, z1 = 0.40, 1.60
    ys = (0.95, 2.85); n = 3; g = 0.05
    w = (ys[1] - ys[0] - g * (n - 1)) / n
    for i in range(n):
        a = ys[0] + i * (w + g)
        o = HL["box"](f"OF Acoustic Panel {i+1}", x0, x1, a, a + w, z0, z1, "Fabric Sage", COL, 0.008, 3)
        HL["uv_metres"](o)


def build():
    rafts(); wall_panels()
    return {"ok": True}
