
import bpy
D = bpy.data
def slider(name, axis, c, fixed, door, out, back, z0=3.312, h=1.9, coll='FF Furniture', metal='Chrome', total=1.40):
    """SD-001 style walk-in screen. Frameless 8 mm glass: fixed panel on a slim wall profile, sliding door on the room
    side running on two bottom rollers along a slim floor track. No top rail: only a thin support bar from a clamp on the
    fixed panel's free top corner back to the rear wall. Vertical bar handle near the door's leading edge.
    axis: run direction; c: glass line; fixed/door: (start,end) along run; out: +1/-1 = room side; back: rear wall coordinate."""
    g = {}; exec(D.texts['dv2_helpers.py'].as_string(), g)
    for n in (name + ' Glass', name + ' Metal', name + ' Bar'):
        if D.objects.get(n): D.objects.remove(D.objects[n])
    t = 0.004; dc = c + out * 0.018
    def bx(u0, u1, v0, v1, za, zb):
        u0, u1 = min(u0, u1), max(u0, u1); v0, v1 = min(v0, v1), max(v0, v1)
        return (u0, u1, v0, v1, za, zb, 0) if axis == 'x' else (v0, v1, u0, u1, za, zb, 0)
    wall_at_start = abs(fixed[0] - min(fixed[0], door[0])) < 1e-6 and fixed[0] < door[0] or fixed[0] < door[0]
    wall = fixed[0] if wall_at_start else fixed[1]; free = fixed[1] if wall_at_start else fixed[0]
    s = 1 if wall_at_start else -1                      # direction away from the wall along the run
    far = wall + s * total                              # end of floor track (door fully extended)
    lead = door[1] if wall_at_start else door[0]        # door leading (free) edge
    ztop = z0 + h
    gl = [bx(fixed[0], fixed[1], c - t, c + t, z0 + 0.012, ztop), bx(door[0], door[1], dc - t, dc + t, z0 + 0.016, ztop)]
    me = [bx(wall, far, c - 0.006, dc + out * 0.012, z0, z0 + 0.008),                 # slim floor track, full travel
          bx(wall, free, c - 0.008, c + 0.008, z0, z0 + 0.014),                       # channel under fixed panel
          bx(wall, wall + s * 0.018, c - 0.013, c + 0.013, z0, ztop),                 # wall profile
          bx(free - s * 0.012, free, c - 0.007, c + 0.007, z0 + 0.014, ztop),         # edge strip on fixed panel
          bx(free - s * 0.035, free + s * 0.004, c - 0.016, c + 0.016, ztop - 0.045, ztop + 0.006)]  # clamp
    me.append(bx(free - s * 0.022, free - s * 0.008, back, c, ztop - 0.03, ztop - 0.016))            # support bar to rear wall
    for u in (door[0] + 0.07, door[1] - 0.07):                                        # bottom rollers
        me.append(bx(u - 0.024, u + 0.024, dc - 0.016, dc + 0.016, z0 + 0.006, z0 + 0.058))
    hu = lead - s * 0.07                                                              # handle
    hv0 = dc + out * 0.030; hv1 = dc + out * 0.044
    me.append(bx(hu - 0.007, hu + 0.007, hv0, hv1, z0 + 0.90, z0 + 1.20))
    for zz in (z0 + 0.93, z0 + 1.17):
        me.append(bx(hu - 0.005, hu + 0.005, dc, hv0, zz - 0.005, zz + 0.005))
    g['boxes_obj'](name + ' Glass', gl, coll, ['Shower Glass']); g['boxes_obj'](name + ' Metal', me, coll, [metal])
