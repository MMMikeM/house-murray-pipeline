"""Kitchen looks: switch the kitchen fronts and stone between saved materials. A render choice only; drawings never read it.

    import kitchen_looks                     # Blender text block
    kitchen_looks.apply(fronts='navy', stone='pietra')
    kitchen_looks.apply()                    # back to white fronts and Calacatta

Every material that can fill a role carries the custom property finish_role ('kitchen fronts' or 'kitchen stone');
apply() swaps any slot in the kitchen collections holding a material of that role.
Re-run it after joinery_builder.build(), which resets generated runs to the house finishes (until the builder maps roles).
"""
import bpy

LOOKS = {'kitchen fronts': {'white': 'Finish - Kitchen fronts', 'navy': 'Look - Kitchen fronts - satin navy petrol'},
         'kitchen stone': {'calacatta': 'Finish - Kitchen stone', 'pietra': 'Look - Kitchen stone - Pietra Grigia'}}
COLLECTIONS = ('Kitchen - Joinery', 'Kitchen - Stone')


def _objects():
    for c in COLLECTIONS:
        col = bpy.data.collections.get(c)
        if col: yield from col.all_objects


def apply(fronts='white', stone='calacatta'):
    want = {'kitchen fronts': bpy.data.materials[LOOKS['kitchen fronts'][fronts]],
            'kitchen stone': bpy.data.materials[LOOKS['kitchen stone'][stone]]}
    n = 0
    for o in _objects():
        for s in o.material_slots:
            role = s.material.get('finish_role') if s.material else None
            if role in want and s.material != want[role]:
                s.material = want[role]; n += 1
    return {'fronts': fronts, 'stone': stone, 'slots changed': n}
