"""Session render helpers (Claude). Run this text once after opening the file:
    exec(bpy.data.texts["claude_render_tools.py"].as_string())
It registers bath_cutaway and plan_render in bpy.app.driver_namespace."""
import bpy, bmesh
from mathutils import Vector
D = bpy.data

def bath_cutaway(cam_name, out_path, pct=50, spp=48):
    """Doorway render of a bathroom. Camera props:
    cutaway_res [w,h]; cutaway_hide 'Prefix A,Prefix B' (hidden while rendering);
    cutaway_kill [x0,x1,y0,y1,z0] (verts of 'FF Windows & Doors' in the box removed, e.g. door leaf);
    cutaway_facekill 'Obj|x0|x1|y0|y1|z0|z1;...' (faces wholly inside the box removed).
    Meshes are swapped for edited copies and restored afterwards. Uses the current view settings."""
    sc = bpy.context.scene; r = sc.render; c = D.objects[cam_name]
    saved = dict(cam=sc.camera, pct=r.resolution_percentage, fp=r.filepath, fmt=r.image_settings.file_format,
                 spp=sc.cycles.samples, rx=r.resolution_x, ry=r.resolution_y)
    pre = tuple(p for p in str(c.get("cutaway_hide", "")).split(",") if p)
    hide = [x for x in D.objects if pre and x.name.startswith(pre)]
    hs = {x.name: x.hide_render for x in hide}
    swaps = []
    def facekill(obj, box, verts=False):
        orig = obj.data; tmp = orig.copy(); bm = bmesh.new(); bm.from_mesh(tmp); mw = obj.matrix_world
        x0, x1, y0, y1, z0, z1 = box
        def inb(v):
            p = mw @ v.co
            return x0 <= p.x <= x1 and y0 <= p.y <= y1 and z0 <= p.z <= z1
        if verts:
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if inb(v)], context='VERTS')
        else:
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if all(inb(v) for v in f.verts)], context='FACES')
        bm.to_mesh(tmp); bm.free(); obj.data = tmp; swaps.append((obj, orig, tmp))
    try:
        for x in hide: x.hide_render = True
        k = list(c.get("cutaway_kill", []))
        if k: facekill(D.objects["FF Windows & Doors"], [k[0], k[1], k[2], k[3], k[4], 99], verts=True)
        for spec in [s for s in str(c.get("cutaway_facekill", "")).split(";") if s]:
            p = spec.split("|"); facekill(D.objects[p[0]], [float(v) for v in p[1:]])
        rx, ry = c["cutaway_res"]
        sc.camera = c; r.resolution_x = rx; r.resolution_y = ry; r.resolution_percentage = pct
        r.image_settings.file_format = 'JPEG'; sc.cycles.samples = spp; r.filepath = out_path
        bpy.ops.render.render(write_still=True)
    finally:
        for obj, orig, tmp in swaps:
            obj.data = orig; D.meshes.remove(tmp)
        for x in hide: x.hide_render = hs[x.name]
        sc.camera = saved["cam"]; r.resolution_percentage = saved["pct"]; r.filepath = saved["fp"]
        r.image_settings.file_format = saved["fmt"]; sc.cycles.samples = saved["spp"]
        r.resolution_x = saved["rx"]; r.resolution_y = saved["ry"]

import math

def _plan_lights(rgb, gain):
    """Plan-only look: every lamp and lit material takes the sky's colour and is scaled by `gain`.
    Returns an undo list; the model's own 4000 K values are untouched once _plan_lights_undo runs."""
    undo = []
    dg = bpy.context.evaluated_depsgraph_get()
    vis = {o.original.name for o in dg.objects}
    for o in D.objects:
        if o.type != 'LIGHT' or o.data.type == 'SUN' or o.name not in vis or o.hide_render: continue
        L = o.data
        undo.append(('light', L, (L.use_temperature, L.temperature, tuple(L.color), L.energy)))
        L.use_temperature = False; L.color = rgb; L.energy = L.energy * gain
    k = 6700  # blackbody nearest the overcast sky tint
    for m in D.materials:
        if not m.use_nodes or not m.node_tree: continue
        bbs = [n for n in m.node_tree.nodes if n.type == 'BLACKBODY']
        if not bbs: continue
        for n in bbs:
            undo.append(('bb', n, n.inputs[0].default_value)); n.inputs[0].default_value = k
        for n in m.node_tree.nodes:
            if n.type == 'VALUE' and n.name == 'STRENGTH':
                undo.append(('val', n, n.outputs[0].default_value)); n.outputs[0].default_value *= gain
            elif n.type == 'MATH' and n.name == 'CAM_STRENGTH':
                undo.append(('math', n, n.inputs[1].default_value)); n.inputs[1].default_value *= gain
    return undo

def _plan_lights_gain_only(gain):
    undo = []
    for o in D.objects:
        if o.type == 'LIGHT' and o.data.type != 'SUN' and not o.hide_render:
            L = o.data; undo.append(('light', L, (L.use_temperature, L.temperature, tuple(L.color), L.energy))); L.energy *= gain
    return undo

def _plan_lights_undo(undo):
    for kind, ob, old in reversed(undo):
        if kind == 'light':
            ob.use_temperature, ob.temperature, c, ob.energy = old; ob.color = c
        elif kind == 'bb': ob.inputs[0].default_value = old
        elif kind == 'val': ob.outputs[0].default_value = old
        elif kind == 'math': ob.inputs[1].default_value = old

PLAN_LIGHT_GAIN = 2.0  # plans: lamps take the sky colour and are boosted so rooms read at the sky exposure
PLAN_EXPOSURE = 1.4   # plan underlays: matches the P4 sheets (overcast sky, lamps x2)
PLAN_DOOR_POSES = {"V4 Office Door Leaf": (0.0, 0.0, -math.pi / 2)}  # closed in plans


def plan_render(cut, out, rx=3200, ry=2272, pct=100, spp=64, exposure=PLAN_EXPOSURE, cx=7.1, cy=3.55, scale=16.2, keep_above=True, sky="overcast", lights_match_sky=True, lights_gain=PLAN_LIGHT_GAIN):
    """Top-down section plan with 'Plan Section Cam': everything wholly above `cut` (z, m) is
    hidden for the render so daylight falls in; the camera clip slices what crosses the cut.
    GF: cut=1.3. FF: cut=3.312+1.3. Whole house: cx 7.1, cy 3.55, scale 16.2, 3200x2272."""
    sc = bpy.context.scene; r = sc.render
    cam = D.objects["Plan Section Cam"]
    saved = dict(camera=sc.camera, rx=r.resolution_x, ry=r.resolution_y, pct=r.resolution_percentage, spp=sc.cycles.samples,
                 exp=sc.view_settings.exposure, fp=r.filepath, loc=cam.location.copy(), cs=cam.data.clip_start,
                 ce=cam.data.clip_end, sc_=cam.data.ortho_scale)
    dg = bpy.context.evaluated_depsgraph_get()
    mins = {}
    for inst in dg.object_instances:
        ob = inst.object
        owner = (inst.parent if inst.is_instance else ob).original
        if ob.type == 'LIGHT':
            if ob.data.type == 'SUN': continue
            z = inst.matrix_world.translation.z
        elif ob.type in ('CAMERA', 'EMPTY'): continue
        else:
            M = inst.matrix_world
            z = min((M @ Vector(c)).z for c in ob.bound_box)
        mins[owner.name] = min(mins.get(owner.name, z), z)
    # keep_above=True: floors/ceilings above the cut stay in the scene so they still cast shadows; the camera clip alone hides them
    hidden = [] if keep_above else [n for n, z in mins.items() if z > cut and n in D.objects and not D.objects[n].hide_render]
    for n in hidden: D.objects[n].hide_render = True
    # plan-only door poses: an open leaf against a wall leaves a deep unlit slot that reads as solid in section
    _poses = {n: D.objects[n].rotation_euler.copy() for n in PLAN_DOOR_POSES if n in D.objects}
    for n in _poses: D.objects[n].rotation_euler = PLAN_DOOR_POSES[n]
    _w, _sun = sc.world, bpy.data.objects.get("Sun"); _sh = _sun.hide_render if _sun else None
    _lu = []
    if lights_match_sky or lights_gain != 1.0:
        _bgw = bpy.data.worlds.get("V4 Overcast") if sky == "overcast" else None
        _bg = _bgw.node_tree.nodes.get("Overcast BG") if _bgw else None
        _rgb = tuple(_bg.inputs[0].default_value[:3]) if (_bg and lights_match_sky) else None
        _lu = _plan_lights(_rgb, lights_gain) if _rgb else _plan_lights_gain_only(lights_gain)
    if sky == "overcast" and "V4 Overcast" in bpy.data.worlds:
        sc.world = bpy.data.worlds["V4 Overcast"]
        if _sun: _sun.hide_render = True
    try:
        sc.camera = cam
        cam.location = (cx, cy, 30.0); cam.rotation_euler = (0, 0, 0)
        cam.data.ortho_scale = scale; cam.data.clip_start = 30.0 - cut; cam.data.clip_end = 40.0
        cam.data.shift_x = 0; cam.data.shift_y = 0
        r.resolution_x = rx; r.resolution_y = ry; r.resolution_percentage = pct
        sc.cycles.samples = spp; sc.view_settings.exposure = exposure
        r.filepath = out
        bpy.ops.render.render(write_still=True)
    finally:
        for n in hidden: D.objects[n].hide_render = False
        for n, r_ in _poses.items(): D.objects[n].rotation_euler = r_
        sc.camera = saved["camera"]; r.resolution_x = saved["rx"]; r.resolution_y = saved["ry"]; r.resolution_percentage = saved["pct"]
        sc.cycles.samples = saved["spp"]; sc.view_settings.exposure = saved["exp"]; r.filepath = saved["fp"]
        cam.location = saved["loc"]; cam.data.clip_start = saved["cs"]; cam.data.clip_end = saved["ce"]; cam.data.ortho_scale = saved["sc_"]
        sc.world = _w
        if _sun: _sun.hide_render = _sh
        _plan_lights_undo(_lu)
    return len(hidden)

bpy.app.driver_namespace["bath_cutaway"] = bath_cutaway
bpy.app.driver_namespace["plan_render"] = plan_render


import bpy, json
def lights_off(state=True):
    """Switch all artificial light off for rendering (lamp objects except the sun are hidden,
    emissive shader strengths set to 0) and back on. Originals are stored on the scene, so
    lights_off(False) restores them even after a save/reload."""
    sc = bpy.context.scene
    if state:
        if sc.get("lights_off_store"): return "already off"
        store = {"L": [], "E": [], "P": []}
        for o in bpy.data.objects:
            if o.type == "LIGHT" and o.data.type != "SUN" and not o.hide_render:
                o.hide_render = True; store["L"].append(o.name)
        for m in bpy.data.materials:
            if not (m.use_nodes and m.node_tree): continue
            for n in m.node_tree.nodes:
                if n.type == "EMISSION":
                    s = n.inputs["Strength"]
                    if not s.is_linked and s.default_value > 0:
                        store["E"].append([m.name, n.name, s.default_value]); s.default_value = 0.0
                elif n.type == "BSDF_PRINCIPLED":
                    s = n.inputs["Emission Strength"]; c = n.inputs["Emission Color"]
                    lit = c.is_linked or max(c.default_value[:3]) > 0
                    if not s.is_linked and s.default_value > 0 and lit:
                        store["P"].append([m.name, n.name, s.default_value]); s.default_value = 0.0
        sc["lights_off_store"] = json.dumps(store)
        return {k: len(v) for k, v in store.items()}
    raw = sc.get("lights_off_store")
    if not raw: return "already on"
    store = json.loads(raw)
    for n in store["L"]:
        o = bpy.data.objects.get(n)
        if o: o.hide_render = False
    for mn, nn, v in store["E"]:
        m = bpy.data.materials.get(mn)
        if m and nn in m.node_tree.nodes: m.node_tree.nodes[nn].inputs["Strength"].default_value = v
    for mn, nn, v in store["P"]:
        m = bpy.data.materials.get(mn)
        if m and nn in m.node_tree.nodes: m.node_tree.nodes[nn].inputs["Emission Strength"].default_value = v
    del sc["lights_off_store"]
    return "restored"
bpy.app.driver_namespace["lights_off"] = lights_off


def _emissive(m):
    if not (m and m.use_nodes and m.node_tree): return False
    for n in m.node_tree.nodes:
        if n.type=='EMISSION':
            st=n.inputs['Strength']
            if st.is_linked or st.default_value>0: return True
        elif n.type=='BSDF_PRINCIPLED':
            st=n.inputs['Emission Strength']; c=n.inputs['Emission Color']
            if (st.is_linked or st.default_value>0) and (c.is_linked or max(c.default_value[:3])>0): return True
    return False
def emitters_hidden(state=True):
    """Daylight-only renders: hide every lamp (except the sun) and every object with a glowing material. state=False restores."""
    sc=bpy.context.scene
    if state:
        if sc.get('emit_store'): return 'already hidden'
        em={m.name for m in bpy.data.materials if _emissive(m)}
        names=[o.name for o in bpy.data.objects if not o.hide_render and ((o.type=='LIGHT' and o.data.type!='SUN') or
               (o.type in ('MESH','CURVE') and any(s_.material and s_.material.name in em for s_ in o.material_slots)))]
        for n in names: bpy.data.objects[n].hide_render=True
        sc['emit_store']=json.dumps(names); return len(names)
    names=json.loads(sc.get('emit_store','[]'))
    for n in names:
        o=bpy.data.objects.get(n)
        if o: o.hide_render=False
    if 'emit_store' in sc: del sc['emit_store']
    return len(names)
