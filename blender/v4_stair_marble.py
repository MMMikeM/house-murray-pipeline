
"""Stair marble options: set_marble('white'|'cream'|'grey') rebuilds the 'Stair Marble' material in place."""
import bpy
D = bpy.data
OPTIONS = {
    'white': dict(a=(0.80, 0.80, 0.79), b=(0.87, 0.87, 0.86), vein=(0.70, 0.70, 0.70), vein_amt=0.15, rough=0.30),   # Thassos-type, near plain
    'cream': dict(a=(0.78, 0.72, 0.61), b=(0.85, 0.80, 0.70), vein=(0.70, 0.63, 0.52), vein_amt=0.20, rough=0.32),   # Crema Marfil-type
    'grey':  dict(a=(0.55, 0.55, 0.54), b=(0.64, 0.64, 0.63), vein=(0.47, 0.47, 0.47), vein_amt=0.25, rough=0.35),   # light grey honed
}
def set_marble(kind):
    o = OPTIONS[kind]; m = D.materials['Stair Marble']; nt = m.node_tree; nt.nodes.clear(); N = nt.nodes.new; L = nt.links.new
    out = N('ShaderNodeOutputMaterial'); b = N('ShaderNodeBsdfPrincipled'); L(b.outputs[0], out.inputs[0])
    tc = N('ShaderNodeTexCoord'); mp = N('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1.0, 3.0, 1.0); L(tc.outputs['Object'], mp.inputs['Vector'])
    cl = N('ShaderNodeTexNoise'); cl.inputs['Scale'].default_value = 3.0; cl.inputs['Detail'].default_value = 6.0; L(mp.outputs[0], cl.inputs['Vector'])
    rp = N('ShaderNodeValToRGB'); L(cl.outputs['Fac'] if 'Fac' in cl.outputs else cl.outputs[0], rp.inputs[0])
    e = rp.color_ramp.elements; e[0].position = 0.3; e[1].position = 0.7; e[0].color = (*o['a'], 1); e[1].color = (*o['b'], 1)
    vn = N('ShaderNodeTexNoise'); vn.inputs['Scale'].default_value = 2.0; vn.inputs['Detail'].default_value = 10.0; vn.inputs['Distortion'].default_value = 1.2; L(mp.outputs[0], vn.inputs['Vector'])
    vr = N('ShaderNodeValToRGB'); L(vn.outputs[0], vr.inputs[0]); f = vr.color_ramp.elements
    f[0].position = 0.48; f[0].color = (0, 0, 0, 1); f[1].position = 0.5; f[1].color = (1, 1, 1, 1)
    vr.color_ramp.elements.new(0.52).color = (0, 0, 0, 1)
    k = N('ShaderNodeMath'); k.operation = 'MULTIPLY'; k.inputs[1].default_value = o['vein_amt']; L(vr.outputs['Color'], k.inputs[0])
    mx = N('ShaderNodeMix'); mx.data_type = 'RGBA'; L(k.outputs[0], mx.inputs[0]); L(rp.outputs['Color'], mx.inputs[6]); mx.inputs[7].default_value = (*o['vein'], 1)
    L(mx.outputs[2], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = o['rough']
    return kind
