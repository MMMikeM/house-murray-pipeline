"""Floor levels of each storey, in model metres."""

# Top of the floor finish. FF is the model's slab plus a 12 mm finish until the contractor gives the real build-up.
FINISHED_FLOOR = {'GF': 0.0, 'FF': 3.312}

# Top of the structure. Openings are set out from it; end panels and plinths stand on it, below the finish.
SLAB_TOP = {'GF': 0.0, 'FF': 3.3}

# Underside of the slab, as the sheets print it ("about 2 900"). The model has no ground-floor screed, so its ceilings
# read about 100 high: its slab soffit is 3 000 above the ground floor and 2 988 above the first floor's finished floor.
SLAB_CEILING = 2.90

# Ceiling above the finished floor, by ceiling-plan zone, as the sheets print it. Door tops stop at 2 800, or at the
# ceiling where it is lower.
CEILING = {
    'kitchen': 2.70, 'hall': 2.70, 'wc': 2.70, 'office': 2.80, 'living': 2.95, 'ground floor slab': SLAB_CEILING,
    'en-suite': 2.78, 'family bathroom': 2.65, 'passage': 2.69, 'first floor slab': SLAB_CEILING,
}
