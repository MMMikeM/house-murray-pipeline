import bpy, math
# True orientation of the house. The model stays axis-aligned; model +Y points to this compass bearing.
TRUE_NORTH_DEG = 17.7      # measured from the site plan (north up): "north" facade faces 17.7, east 107.7, south 197.7, west 287.7
LAT, LON = 34.75, 32.42    # Geroskipou
def solar(month, day, hour, tz=None):
    """True sun (azimuth bearing, elevation) in degrees for local clock time. tz None = Cyprus rule (EEST Apr-Oct)."""
    if tz is None: tz = 3 if 4 <= month <= 10 else 2
    n = sum([31,28,31,30,31,30,31,31,30,31,30,31][:month-1]) + day
    b = math.radians(360/365*(n-81)); eot = 9.87*math.sin(2*b) - 7.53*math.cos(b) - 1.5*math.sin(b)
    dec = math.radians(23.44*math.sin(math.radians(360/365*(284+n))))
    ts = hour + (4*(LON - 15*tz) + eot)/60; H = math.radians(15*(ts-12)); ph = math.radians(LAT)
    el = math.asin(math.sin(ph)*math.sin(dec) + math.cos(ph)*math.cos(dec)*math.cos(H))
    az = math.degrees(math.atan2(math.sin(H), math.cos(H)*math.sin(ph) - math.tan(dec)*math.cos(ph))) + 180
    return az % 360, math.degrees(el)
def model_az(true_az): return (true_az - TRUE_NORTH_DEG) % 360
def cam_sun(camname, month, day, hour):
    """Give a camera a real sun: stores model-frame sun_az / sun_el (what porch_shot reads) plus the date and time used."""
    az, el = solar(month, day, hour); c = bpy.data.objects[camname]
    c["sun_az"] = round(model_az(az), 1); c["sun_el"] = round(el, 1); c["sun_when"] = "%02d-%02d %05.2f true az %.0f" % (month, day, hour, az)
    return c["sun_az"], c["sun_el"]
def default_sun(month, day, hour):
    """Point the scene Sun lamp and the sky texture at the real sun for this date and time."""
    az, el = solar(month, day, hour); m = model_az(az); s = bpy.data.objects["Sun"]
    s.rotation_euler = (math.radians(90-el), 0, math.radians(180-m))
    sk = bpy.context.scene.world.node_tree.nodes["Sky Texture"]; sk.sun_elevation = math.radians(el); sk.sun_rotation = math.radians(m)
    s["sun_when"] = "%02d-%02d %05.2f true az %.0f el %.0f" % (month, day, hour, az, el); return m, el
