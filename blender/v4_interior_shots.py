
import bpy
from mathutils import Vector
D=bpy.data
V4_INT_LIGHTS={'ES Ceiling Light Source':45,'ES Ceiling Light Source 2':45,'FB Ceiling Light Source':45,'FB Ceiling Light Source 2':45,'FF Walk-in':70,'FF Corridor':60,'FF Laundry':60}
def int_shot(camname, path, pct=100, spp=128, tl=60, exposure=None, res=(1600,1200)):
    """Interior view with the room ceiling lights temporarily on (see V4_INT_LIGHTS)."""
    exec(D.texts['v4_cams.py'].as_string(), globals())
    r=bpy.context.scene.render; old=(r.resolution_x,r.resolution_y); st={}
    for n,e in V4_INT_LIGHTS.items():
        o=D.objects.get(n)
        if o: st[n]=(o.hide_render,o.data.energy); o.hide_render=False; o.data.energy=e; o.data.color=V4_LAMP_COLOR
    _lens=_lens_on(True)
    try:
        r.resolution_x,r.resolution_y=res
        v4_shot(camname,path,pct=pct,spp=spp,tl=tl,exposure=exposure)
    finally:
        r.resolution_x,r.resolution_y=old
        for n,(h,e) in st.items(): D.objects[n].hide_render=h; D.objects[n].data.energy=e
        _lens_on(False,_lens)
    return path

V4_LAMP_COLOR=(1.0,0.94,0.88)   # ~5500 K: lamps follow daylight (Home Assistant adaptive lighting)
def _lens_on(on, saved=None, strength=9.0):
    """Make the opal diffusers of the ceiling fittings glow while an interior shot renders."""
    m=D.materials.get('LED Diffuser Opal')
    if not m or not m.node_tree: return None
    b=next((n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
    if not b: return None
    es=b.inputs['Emission Strength']; ec=b.inputs['Emission Color']
    if on:
        old=(es.default_value,tuple(ec.default_value)); es.default_value=strength; ec.default_value=(*V4_LAMP_COLOR,1); return old
    if saved: es.default_value=saved[0]; ec.default_value=saved[1]
