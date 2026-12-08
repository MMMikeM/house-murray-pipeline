
"""Contractor render set.  SHOTS = (id, camera, kind, title).  run(ids, out_dir, pct, spp, tl) renders them with the
house recipes: 'int' interior (spring equinox noon), 'int_am' interior 09:30, 'ext' exterior morning look,
'south' / 'west' elevation special cases.  Used for previews in the open file and for finals in a background Blender."""
import bpy, os, time, traceback
D = bpy.data
SHOTS = [
 ('e_n','Cam V4 Elev North','ext','Elevation - north'), ('e_e','Cam V4 Elev East','ext','Elevation - east'),
 ('e_s','Cam V4 Elev South','south','Elevation - south'), ('e_w','Cam V4 Elev West','west','Elevation - west'),
 ('x_ne','Cam V4 NE Three Quarter','ext','Exterior - from the north-east'), ('x_porch','Cam V4 Porch Hero','ext','Exterior - front door and porch'),
 ('x_porch_ne','Cam V4 Porch Hero NE','ext','Exterior - porch from the north-east'), ('x_front','Cam V4 Front Door Wide','ext','Exterior - front door, wide'),
 ('x_gate', 'Cam V4 Gate Street', 'ext', 'Exterior - car and pedestrian gates from the north street'), ('x_gate_in','Cam V4 Gate Inside','ext','Exterior - east gate seen from the front door'),
 ('x_south','Camera Exterior South','ext','Exterior - south side'), ('x_pool','Camera Pool','ext','Exterior - pool'),
 ('x_carport','Camera Carport','ext','Exterior - carport'), ('x_aerial','Camera Site Aerial','ext','Exterior - site from above'),
 ('x_kitwin','Cam V4 Kitchen Window Outside','ext','Exterior - kitchen window from the north garden'),
 ('x_balc_e','Cam V4 Balcony East','ext','Balcony - east slats'), 
 ('x_study','Cam V4 Study Doors Outside','ext','Exterior - office garden door'), ('x_court','Camera Courtyard','ext','Exterior - courtyard'),
 ('k1','Cam V4 Kitchen Front','int','Kitchen - front'), ('k2','Cam V4 Kitchen from Door','int','Kitchen - from the back door'),
 ('k_isl','Cam V4 Island Base','int','Kitchen island - where it meets the floor'),
 ('k3','Cam V4 Kitchen to Dining','int','Kitchen - looking back towards the dining'),
 ('k5','Cam V4 Kitchen from Stair','int','Kitchen - from the stair'), ('k6','Cam V4 Mudroom Nook','int','Mudroom nook'),
 ('l1','Cam V4 Living from Dining','int','Living - from dining'), ('l2','Cam V4 Living to Kitchen','int','Living - towards the kitchen'),
 ('l3','Cam V4 Living Bulkhead','int','Living - bulkhead and media wall'), ('l4','Cam V4 Behind Couch','int','Living - from behind the couch'),
 ('d1','Cam V4 Dining Room','int','Dining'),
 ('h1','Cam V4 Hall from Front Door','int','Hall - from the front door'), ('h2','Cam V4 Hall from Living','int','Hall - from living'), ('h4','Cam V4 Hall from Office','int','Hall - from the office door'), ('h3','Cam V4 Hall Doors','int','Hall - doors'),
 ('s1','Cam V4 Stair Ground','int','Stairs - from the ground floor'), ('s2','Cam V4 Stair Landing','int','Stairs - half landing'),
 ('s3','Cam V4 Stair FF','int','Stairs - first floor'), ('s4','Cam V4 Stair Landing North','int','Stairs - landing balustrade and glazing'),
 ('w1','Cam V4 WC from Hall','int','WC - from the hall'), ('w2','Cam WC Cutaway','int','WC - from the door, vanity side'),
 ('o1','Cam V4 Office NE','int_am','Office - from the north-east'), ('o2','Cam V4 Office NW','int_am','Office - from the north-west'),
 ('o3','Cam V4 Office SE','int_am','Office - from the south-east'), ('o4','Cam V4 Office SW','int_am','Office - from the south-west'),
 ('o5','Cam V4 Office Curtain Ceiling','int_am','Office - curtain recess in the ceiling'), ('o6','Cam V4 Office East Wall','int_am','Office - east wall'),
 ('o7','Cam V4 Office Gym Mirror','int_am','Office - gym mirror'),
 ('u1','Cam V4 Laundry Door','int','Laundry - from the door'), ('u2','Cam V4 Laundry West','int','Laundry - sink side'), 
 ('m1','Cam FF Master Bedroom','int','Master bedroom'), ('m2','Cam V4 Walk-in Entry','int','Walk-in - west run and en-suite doorway'), ('m3','Cam V4 Walk-in Window','int','Walk-in - east run'), ('m8','Cam V4 Walk-in South','int','Walk-in - from the window'),
 ('m4','Cam V4 En-suite Door','int','En-suite - from the door'), ('m5','Cam V4 ES Vanity Close','int','En-suite - vanity'),
 ('m6','Cam V4 ES Shower','int','En-suite - shower'), ('m7','Cam V4 ES North Wall','int','En-suite - north wall'),
 ('f1','Cam V4 Family Bath Door','int','Family bathroom - from the door'), ('f2','Cam V4 FB Bath','int','Family bathroom - bath'), ('f3','Cam V4 FB Shower','int','Family bathroom - shower'),
 ('b1','Cam FF Bedroom 1','int','Guest room'), ('b2','Cam V4 Guest Wardrobe','int','Guest room - wardrobe and door'), ('b3','Cam FF Bedroom 2','int',"Kids' room"), ('b5','Cam V4 Kids East','int',"Kids' room - wardrobe and door"), ('b4','Cam FF Landing','int','Landing'),
]
def _one(sid, cam, kind, path, pct, spp, tl):
    pl = D.texts['v4_porch_looks.py'].as_module(); st = D.texts['v4_stair_shots.py'].as_module(); sun = D.texts['v4_sun.py'].as_module()
    c = D.objects[cam]
    if kind in ('int', 'int_am'):
        sun.default_sun(3, 21, 9.5 if kind == 'int_am' else 12.0)
        ex = None
        if c.get('exp_bias'):
            # the meter protects the window; rooms that are mostly window-lit come out dark, so lift them by a set amount
            sc = bpy.context.scene; e0 = sc.view_settings.exposure; cam0 = sc.camera; sc.camera = c
            _g = {}; exec(D.texts['v4_exposure.py'].as_string(), _g); _g['expose_for'](cam)
            ex = sc.view_settings.exposure + float(c['exp_bias']); sc.view_settings.exposure = e0; sc.camera = cam0
        st.stair_shot(cam, 'default', path, pct=pct, spp=spp, tl=tl, exposure=ex)
        return
    keep = (c.data.clip_start, c.location.z, c.get('sun_el'), c.get('sun_az'))
    c1 = []
    st._skins_real(True)
    hid = []
    hr = []   # objects taken out of the render entirely (no camera, shadow or bounce)
    try:
        if c.data.type == 'ORTHO':
            # elevation drawings: our house only, no neighbours behind or beside it
            nb = [o for cn in ('Neighbours', 'V4 Neighbour Boxes') if cn in D.collections for o in D.collections[cn].all_objects]
            nb += [o for o in D.objects if o.name.startswith('Carport C1') or (o.name.startswith('V4 Carport') and o.name.endswith('C1'))]
            hid = [o for o in nb if o.visible_camera]
            for o in hid: o.visible_camera = False
        if kind == 'south': c.data.clip_start = 5.5; c.location.z = 5.85
        if kind == 'west':
            # cut just outside the west boundary wall (x = -4.55; cutting through the wall shows its black inside): the camera sits inside the neighbour's carport. Neighbour casts no shadow for the drawing.
            c['sun_el'] = 29.8; c['sun_az'] = 229.5   # 21 March 15:30, true az 247: raking light from the south-west, same kind of light as the other elevations   # (clip_start left at the camera default, as before)
            # the carports and the boundary wall are left off this drawing so the house wall and back door read
            cp = list(D.collections['Carports & Screens'].all_objects)
            for o in cp + [D.objects['Site Boundary Walls']]:
                if o.visible_camera: o.visible_camera = False; hid.append(o)
            # hidden from the camera is not enough: the carport slab still blocks sky light and bounces warm light onto the GF wall
            # (the ground floor came out a different tone from the first floor). Take them out of the render altogether.
            for o in cp + [D.objects['Site Boundary Walls']]:
                if not o.hide_render: o.hide_render = True; hr.append(o)
            c1 = [o for o in D.objects if ('C1' in o.name or o in cp or 'Carport' in o.name or 'Boundary' in o.name or 'Neighbour' in o.name or any('Neighbour' in k.name for k in o.users_collection)) and o.visible_shadow]
            for o in c1: o.visible_shadow = False
        pl.porch_shot(cam, path, look='morning', pct=pct, spp=spp, tl=tl)
    finally:
        st._skins_real(False); c.data.clip_start, c.location.z = keep[0], keep[1]
        for o in c1: o.visible_shadow = True
        for o in hid: o.visible_camera = True
        for o in hr: o.hide_render = False
        for k, v in (('sun_el', keep[2]), ('sun_az', keep[3])):
            if v is None:
                if k in c: del c[k]
            else: c[k] = v
def run(ids, out_dir, pct=35, spp=40, tl=15, log=None):
    os.makedirs(out_dir, exist_ok=True); res = {}
    for sid, cam, kind, title in SHOTS:
        if ids is not None and sid not in ids: continue
        t0 = time.time()
        try:
            if cam not in D.objects: raise KeyError('no camera ' + cam)
            _one(sid, cam, kind, os.path.join(out_dir, sid + '.jpg'), pct, spp, tl); res[sid] = round(time.time() - t0, 1)
        except Exception as e:
            res[sid] = 'ERR ' + repr(e)[:160]
            if log: log.write(traceback.format_exc())
        if log: log.write('%s %s\n' % (sid, res[sid])); log.flush()
    return res
