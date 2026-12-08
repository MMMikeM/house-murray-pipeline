
import bpy, math, os
D = bpy.data
def _v4_meter(camname):
    _g = {}; exec(D.texts['v4_exposure.py'].as_string(), _g); return _g['expose_for'](camname)

def _v4_hide(camname):
    """Hide the objects named in the camera's 'hide_objects' prop (comma separated, prefix match) for one shot."""
    pre = tuple(p.strip() for p in str(D.objects[camname].get("hide_objects", "")).split(",") if p.strip())
    out = {}
    if pre:
        for o in D.objects:
            if o.name.startswith(pre): out[o.name] = o.hide_render; o.hide_render = True
    return out
def _v4_unhide(saved):
    for n, h in (saved or {}).items():
        if D.objects.get(n): D.objects[n].hide_render = h

MORNING_SKY_FILL = 0.35
ELEV_SKY = dict(horizon=(0.86, 0.91, 0.97), zenith=(0.42, 0.58, 0.84), y0=0.25, level=7.0)

def _elev_backdrop(cam):
    """Camera-only gradient sky behind everything, for orthographic elevations (ELEV_SKY sets the colours)."""
    from mathutils import Matrix
    o = D.objects.get("Elev Sky Backdrop")
    if not o:
        me = D.meshes.new("Elev Sky Backdrop"); me.from_pydata([(-1,-1,0),(1,-1,0),(1,1,0),(-1,1,0)], [], [(0,1,2,3)])
        o = D.objects.new("Elev Sky Backdrop", me); bpy.context.scene.collection.objects.link(o)
    m = D.materials.get("Elev Sky Gradient") or D.materials.new("Elev Sky Gradient"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    tc = nt.nodes.new("ShaderNodeTexCoord"); sx = nt.nodes.new("ShaderNodeSeparateXYZ"); rp = nt.nodes.new("ShaderNodeValToRGB")
    em = nt.nodes.new("ShaderNodeEmission"); ou = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(tc.outputs["Window"], sx.inputs[0]); nt.links.new(sx.outputs["Y"], rp.inputs[0]); nt.links.new(rp.outputs["Color"], em.inputs["Color"]); nt.links.new(em.outputs[0], ou.inputs["Surface"])
    e = rp.color_ramp.elements; e[0].position = ELEV_SKY["y0"]; e[1].position = 1.0
    e[0].color = tuple(ELEV_SKY["horizon"]) + (1,); e[1].color = tuple(ELEV_SKY["zenith"]) + (1,); em.inputs["Strength"].default_value = ELEV_SKY.get("level", 1.0)
    o.data.materials.clear(); o.data.materials.append(m)
    o.visible_diffuse = False; o.visible_glossy = False; o.visible_shadow = False; o.visible_volume_scatter = False
    k = cam.data.ortho_scale * 2.0
    o.matrix_world = cam.matrix_world @ Matrix.Translation((0, 0, -cam.data.clip_end * 0.97)) @ Matrix.Diagonal((k, k, 1, 1))
    o.hide_render = False; o.hide_viewport = True
    return o

def porch_shot(camname, path, look="morning", pct=100, spp=256, tl=100, gain=None, rot=None, exposure=None):
    """Hero renders of the entrance porch. look = 'morning' (low sun from the ENE, cloudy sky image behind)
    or 'dusk' (sun off, dim sky, porch lights on). Everything is restored afterwards."""
    sc = bpy.context.scene; r = sc.render; cy = sc.cycles; vs = sc.view_settings; ims = r.image_settings
    w = sc.world.node_tree; sk = w.nodes["Sky Texture"]; bg = w.nodes["Background"]; mix = w.nodes["LightFix Mix"]
    sun = D.objects["Sun"]
    porch = ["Canopy Downlight 1", "Canopy Downlight 2", "V4 Porch Palm Uplight"]
    old = dict(cam=sc.camera, pct=r.resolution_percentage, spp=cy.samples, tl=cy.time_limit, fp=r.filepath, ff=ims.file_format, q=ims.quality,
               exp=vs.exposure, rx=r.resolution_x, ry=r.resolution_y, el=sk.sun_elevation, ro=sk.sun_rotation, bs=bg.inputs["Strength"].default_value,
               srot=sun.rotation_euler.copy(), sen=sun.data.energy, scol=tuple(sun.data.color), shr=sun.hide_render,
               hr={n: D.objects[n].hide_render for n in porch},
               lt={n: (D.objects[n].location.copy(), D.objects[n].data.energy, D.objects[n].data.spot_size) for n in porch[:2]})
    env = w.nodes.get("Porch Sky Image") or w.nodes.new("ShaderNodeTexEnvironment"); env.name = "Porch Sky Image"
    mp = w.nodes.get("Porch Sky Map") or w.nodes.new("ShaderNodeMapping"); mp.name = "Porch Sky Map"
    tc = w.nodes.get("Porch Sky TC") or w.nodes.new("ShaderNodeTexCoord"); tc.name = "Porch Sky TC"
    gn = w.nodes.get("Porch Sky Gain") or w.nodes.new("ShaderNodeVectorMath"); gn.name = "Porch Sky Gain"; gn.operation = "SCALE"
    w.links.new(tc.outputs["Generated"], mp.inputs["Vector"]); w.links.new(mp.outputs["Vector"], env.inputs["Vector"]); w.links.new(env.outputs["Color"], gn.inputs[0])
    d = os.path.join(os.path.dirname(D.filepath), "blenderkit_assets")
    try:
        if look == "morning":
            f = "kloofendal_48d_partly_cloudy_puresky_2k.hdr"; g_ = 9.0 if gain is None else gain; ro = 200 if rot is None else rot
            _c = D.objects[camname]; _el = float(_c.get("sun_el", 28)); _az = float(_c.get("sun_az", 75)); sun.rotation_euler = (math.radians(90 - _el), 0, math.radians(180 - _az)); sun.data.energy = 4.5; sun.data.color = (1.0, 0.84, 0.66); sun.hide_render = False
            sk.sun_elevation = math.radians(_el); sk.sun_rotation = math.radians(_az); bg.inputs["Strength"].default_value = MORNING_SKY_FILL
            ce = D.objects[camname].get("look_exposure")
            vs.exposure = (ce if ce is not None else 0.0) if exposure is None else exposure
        else:
            f = "belfast_sunset_puresky_2k.hdr"; g_ = 0.8 if gain is None else gain; ro = 0 if rot is None else rot
            sun.hide_render = True
            sk.sun_elevation = math.radians(1.0); sk.sun_rotation = -math.radians(280); bg.inputs["Strength"].default_value = 0.09
            vs.exposure = 2.2 if exposure is None else exposure
            for n in porch: D.objects[n].hide_render = False
            D.materials["Porch Downlight Lens"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 12.0
            for n in porch[:2]:
                o = D.objects[n]; o.data.energy = 70; o.data.spot_size = math.radians(75)
        img = D.images.get(f) or D.images.load(os.path.join(d, f)); env.image = img
        mp.inputs["Rotation"].default_value = (0, 0, math.radians(ro)); gn.inputs["Scale"].default_value = g_
        for l in list(mix.inputs[7].links): w.links.remove(l)
        w.links.new(gn.outputs["Vector"], mix.inputs[7])
        if D.objects[camname].data.type == 'ORTHO':
            # parallel cameras see one sky direction only, so paint the sky image across the frame instead
            fl = w.nodes.get("Porch Sky Flat") or w.nodes.new("ShaderNodeTexImage"); fl.name = "Porch Sky Flat"; fl.image = img; fl.extension = 'EXTEND'
            fm = w.nodes.get("Porch Sky Flat Map") or w.nodes.new("ShaderNodeMapping"); fm.name = "Porch Sky Flat Map"
            _c = D.objects[camname]; _su = float(_c.get("sky_u", 0.30)); _sw = float(_c.get("sky_w", 0.28))
            fm.inputs["Location"].default_value = (_su, 0.52, 0); fm.inputs["Scale"].default_value = (_sw, _sw * 1500 / 2400 * 2, 1)
            w.links.new(tc.outputs["Window"], fm.inputs["Vector"]); w.links.new(fm.outputs["Vector"], fl.inputs["Vector"]); w.links.new(fl.outputs["Color"], gn.inputs[0])
            if D.objects.get("Landscape Scatter"): D.objects["Landscape Scatter"].hide_render = True   # distant trees read at full size in an elevation
            D.objects["Terrain"].visible_camera = False      # elevations show sky down to the ground line, not the hill behind
            if not _c.get("sky_use_image"):
                _elev_backdrop(_c)          # world "Window" coordinates are constant for parallel cameras, so use a real backdrop
        _hid = _v4_hide(camname)
        sc.camera = D.objects[camname]; r.resolution_x = 2400; r.resolution_y = int(D.objects[camname].get("res_y", 1500)); r.resolution_percentage = pct
        cy.samples = spp; cy.time_limit = tl; ims.file_format = "JPEG"; ims.quality = 93; r.filepath = path
        (_v4_meter(camname) if (look == 'morning' and exposure is None) else None); bpy.ops.render.render(write_still=True)
    finally:
        _v4_unhide(locals().get("_hid"))
        if D.objects.get("Elev Sky Backdrop"): D.objects["Elev Sky Backdrop"].hide_render = True
        if D.objects.get("Landscape Scatter"): D.objects["Landscape Scatter"].hide_render = False
        D.objects["Terrain"].visible_camera = True
        D.materials["Porch Downlight Lens"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.0
        for l in list(mix.inputs[7].links): w.links.remove(l)
        w.links.new(sk.outputs["Color"], mix.inputs[7])
        sc.camera = old["cam"]; r.resolution_percentage = old["pct"]; cy.samples = old["spp"]; cy.time_limit = old["tl"]; r.filepath = old["fp"]
        ims.file_format = old["ff"]; ims.quality = old["q"]; vs.exposure = old["exp"]; r.resolution_x = old["rx"]; r.resolution_y = old["ry"]
        sk.sun_elevation = old["el"]; sk.sun_rotation = old["ro"]; bg.inputs["Strength"].default_value = old["bs"]
        sun.rotation_euler = old["srot"]; sun.data.energy = old["sen"]; sun.data.color = old["scol"]; sun.hide_render = old["shr"]
        for n, h in old["hr"].items(): D.objects[n].hide_render = h
        for n, (loc, en, ss) in old["lt"].items():
            o = D.objects[n]; o.location = loc; o.data.energy = en; o.data.spot_size = ss
    return path
