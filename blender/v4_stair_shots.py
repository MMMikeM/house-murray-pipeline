import bpy, os
D = bpy.data

def _skins_real(on):
    """Render skins carry an object-linked red marker; on=True shows their real (mesh) material for presentation shots."""
    for o in D.collections["Render skins"].all_objects:
        for s in o.material_slots:
            if s.material and (s.link == "OBJECT") and s.material.name == "Skin Marker Red" and on:
                s.link = "DATA"; o["_skin_red_slot"] = 1
            elif (not on) and o.get("_skin_red_slot") and s.link == "DATA":
                s.link = "OBJECT"
        if not on and "_skin_red_slot" in o: del o["_skin_red_slot"]

def stair_shot(camname, look, path, pct=100, spp=256, tl=110, exposure=None, real_skins=True):
    """look: 'overcast' (V4 Overcast world, sun off) or 'summer' (21 June 12:00 EEST physical sky). Restores everything."""
    sc = bpy.context.scene; sun = D.objects.get("Sun"); w0 = sc.world; sh0 = sun.hide_render if sun else None
    vs = D.texts["v4_sun.py"].as_module(); cams = D.texts["v4_cams.py"].as_module()
    when0 = (3, 21, 12.0)  # house default: equinox noon
    cam0 = sc.camera
    try:
        if real_skins: _skins_real(True)
        if look == "overcast":
            sc.world = D.worlds["V4 Overcast"]
            if sun: sun.hide_render = True
        elif look == "summer":
            vs.default_sun(6, 21, 12.0)
        if exposure is None:
            e0 = sc.view_settings.exposure; sc.camera = D.objects[camname]
            _g = {}; exec(D.texts["v4_exposure.py"].as_string(), _g); _g["expose_for"](camname)
            exposure = sc.view_settings.exposure; sc.view_settings.exposure = e0
        cams.v4_shot(camname, path, pct=pct, spp=spp, tl=tl, exposure=exposure)
        return round(exposure, 2)
    finally:
        sc.world = w0; sc.camera = cam0
        if sun: sun.hide_render = sh0
        vs.default_sun(*when0)
        if real_skins: _skins_real(False)
