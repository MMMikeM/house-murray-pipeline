"""Floor and slab levels, in metres. No ceiling height is known, so none is held here."""

# Top of the floor finish. FF is the model's slab plus a 12 mm finish until the contractor gives the real build-up.
FINISHED_FLOOR = {'GF': 0.0, 'FF': 3.312}

# Top of the structure. Openings are set out from it; end panels and plinths stand on it, below the finish.
SLAB_TOP = {'GF': 0.0, 'FF': 3.3}
