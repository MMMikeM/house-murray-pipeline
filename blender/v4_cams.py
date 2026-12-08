
import bpy, os
V4_CAMS = {
 'Cam V4 Kitchen Front':      dict(loc=(3.46,2.15,1.36), tgt=(3.46,7.6,1.36), lens=21, file='V4 01 Kitchen - Front.jpg'),
 'Cam V4 Kitchen from Stair': dict(loc=(5.25,3.55,1.50), tgt=(2.0,7.1,1.30),  lens=20, file='V4 02 Kitchen - From Stair.jpg'),
 'Cam V4 Kitchen from Door':  dict(loc=(1.90,3.10,1.50), tgt=(5.0,6.9,1.30),  lens=20, file='V4 03 Kitchen - From Side Door.jpg'),
 'Cam V4 Dining':             dict(loc=(3.60,3.55,1.45), tgt=(0.6,0.9,1.00),  lens=20, file='V4 04 Dining.jpg'),
 'Cam V4 Living from Dining': dict(loc=(2.00,3.45,1.45), tgt=(8.4,0.9,1.10),  lens=20, file='V4 05 Living - From Dining.jpg'),
 'Cam V4 Living to Kitchen':  dict(loc=(8.05,0.65,1.45), tgt=(2.6,6.2,1.20),  lens=18, file='V4 06 Living - To Kitchen.jpg'),
 'Cam V4 Mudroom Nook':       dict(loc=(2.75,2.50,1.42), tgt=(0.95,4.2,1.20), lens=22, file='V4 07 Side Door - Bench Nook.jpg'),
 'Cam V4 From Sink':          dict(loc=(3.15,6.85,1.55), tgt=(2.4,0.5,1.40),  lens=20, file='V4 08 Kitchen - From Sink.jpg'),
 'Cam V4 From Hob':           dict(loc=(2.25,6.45,1.55), tgt=(7.6,1.4,1.10),  lens=20, file='V4 09 Kitchen - From Hob.jpg'),
 'Cam V4 West Wall':         dict(loc=(4.70,1.00,1.45), tgt=(0.5,3.0,1.15),  lens=20, file='V4 12 Dining - West Wall.jpg'),
 'Cam V4 Island Seated':      dict(loc=(3.78,3.95,1.20), tgt=(3.25,6.6,1.25),  lens=24, file='V4 13 Kitchen - Island Seated.jpg'),
 'Cam V4 Hob Backsplash':     dict(loc=(2.75,6.15,1.60), tgt=(1.20,6.05,1.30), lens=24, file='V4 14 Kitchen - Hob Backsplash.jpg'),
 'Cam V4 Window Night':       dict(loc=(2.95,4.15,1.55), tgt=(3.46,7.8,1.45),  lens=24, file='V4 15 Kitchen - Window Night.jpg'),
 'Cam V4 Dining Gap':         dict(loc=(4.50,4.25,1.50), tgt=(4.20,0.20,1.05), lens=22, file='V4 16 Dining - Gap to Living.jpg'),
 'Cam V4 From Fridge':        dict(loc=(4.70,6.55,1.55), tgt=(0.8,1.6,1.05),  lens=20, file='V4 10 Kitchen - From Fridge.jpg'),
}
def v4_setup(hs):
    coll = bpy.data.collections['Interior Cameras']
    for n, d in V4_CAMS.items():
        c = bpy.data.objects.get(n)
        if c is None:
            c = bpy.data.objects.new(n, bpy.data.cameras.new(n)); coll.objects.link(c)
        c.data.sensor_width = 36; c.data.sensor_fit = 'HORIZONTAL'; c.data.clip_start = 0.1
        hs['level_cam'](n, d['loc'], d['tgt'], d['lens'])
        c['render_file'] = d['file']; c['light'] = 'v4_day'
def v4_shot(camname, path, pct=100, spp=256, tl=110, exposure=None):
    """exposure=None meters the shot first (v4_exposure.expose_for); pass a number to force it."""
    sc = bpy.context.scene; r = sc.render; cy = sc.cycles; ims = r.image_settings; vs = sc.view_settings
    old = (sc.camera, r.resolution_percentage, cy.samples, cy.time_limit, r.filepath, ims.file_format, ims.quality, vs.exposure)
    try:
        sc.camera = bpy.data.objects[camname]; r.resolution_percentage = pct; cy.samples = spp; cy.time_limit = tl
        ims.file_format = 'JPEG'; ims.quality = 92; r.filepath = path
        if exposure is None:
            _g = {}; exec(bpy.data.texts['v4_exposure.py'].as_string(), _g); _g['expose_for'](camname)
        else: vs.exposure = exposure
        bpy.ops.render.render(write_still=True)
    finally:
        sc.camera, r.resolution_percentage, cy.samples, cy.time_limit, r.filepath, ims.file_format, ims.quality, vs.exposure = old
    return path
