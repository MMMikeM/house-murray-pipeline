# RETIRED: do not run. The kitchen is built by blender/joinery_builder.py from specs/; it drives v4_kitchen_lighting for the old kitchen; its lights now live in 'Kitchen - Lighting'.
# See docs/model_restructure.md.

import os, bpy
EXP = {'working': 0.3, 'evening': 1.0, 'day': 0.8}
WB = {'night': 3500, 'day': 5000}
PRE = {'A': 'A', 'Ba': 'B-a pendant on island', 'Bb': 'B-b pendant in coffer'}
def run(ns, cs, hs, jobs):
    D = os.path.join(hs['RENDER_DIR'], 'V4 Kitchen Lighting rev2'); os.makedirs(D, exist_ok=True); done = []
    for scheme, cam, st in jobs:
        if bpy.context.scene.get('kl_scheme') != scheme: ns['set_scheme'](ns, scheme)
        day = st == 'day'; state = 'working' if day else st
        label = {'working': 'Working night', 'evening': 'Evening', 'day': 'Working day'}[st]
        f = '%s - %s - %s' % (PRE[scheme], label, cs['V4_CAMS'][cam]['file'])
        ns['kl_shot'](cs, cam, os.path.join(D, f), state, not day, EXP[st], WB['day' if day else 'night'])
        done.append(f)
    return done
