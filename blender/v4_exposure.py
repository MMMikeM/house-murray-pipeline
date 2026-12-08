
import bpy, os, tempfile, math
import numpy as np
D = bpy.data
def meter(width=220, spp=16):
    """Low-res probe render of the CURRENT scene state/camera. Returns scene-linear luminance percentiles."""
    sc = bpy.context.scene; r = sc.render; cy = sc.cycles; ims = r.image_settings
    old = (r.resolution_percentage, cy.samples, r.filepath, ims.file_format, ims.color_depth, cy.time_limit, ims.color_mode)
    p = os.path.join(tempfile.gettempdir(), "v4_meter_probe.exr")
    try:
        r.resolution_percentage = max(4, int(round(100.0 * width / r.resolution_x)))
        cy.samples = spp; cy.time_limit = 20; ims.file_format = 'OPEN_EXR'; ims.color_depth = '16'; ims.color_mode = 'RGB'; r.filepath = p
        bpy.ops.render.render(write_still=True)
    finally:
        r.resolution_percentage, cy.samples, r.filepath, ims.file_format = old[0], old[1], old[2], old[3]
        try: ims.color_depth = old[4]
        except Exception: pass
        cy.time_limit = old[5]
        try: ims.color_mode = old[6]
        except Exception: pass
    im = D.images.load(p); a = np.array(im.pixels[:], dtype=np.float32).reshape(-1, im.channels); D.images.remove(im)
    Y = 0.2126 * a[:, 0] + 0.7152 * a[:, 1] + 0.0722 * a[:, 2]; Y = Y[np.isfinite(Y)]; Y = np.maximum(Y, 1e-5)
    q = lambda f: float(np.percentile(Y, f))
    return dict(p10=q(10), p50=q(50), p80=q(80), p92=q(92), p99=q(99))
def auto_exposure(bias=0.0, white=0.80, mid=0.18, stats=None):
    """Stops of view exposure so that bright surfaces (92nd percentile) land just under white, without
    letting the median drift more than ~1.3 stops above or 1 stop below mid grey. AgX then rolls off the rest."""
    s = stats or meter()
    e_hi = math.log2(white / s["p92"]); e_mid = math.log2(mid / s["p50"])
    e = min(e_hi, e_mid + 1.3); e = max(e, e_mid - 1.0)
    return round(e + bias, 2)
def expose_for(camname, bias=0.0):
    """Meter the current scene through `camname` and set the view exposure. Per-camera prop exposure_bias adds stops."""
    sc = bpy.context.scene; old = sc.camera; sc.camera = D.objects[camname]
    try: e = auto_exposure(bias + float(D.objects[camname].get("exposure_bias", 0.0)))
    finally: sc.camera = old
    sc.view_settings.exposure = e; return e
