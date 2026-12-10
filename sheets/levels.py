"""Floor, slab and soffit levels, in metres."""

# Top of the floor finish. FF is the model's slab plus a 12 mm finish until the contractor gives the real build-up.
FINISHED_FLOOR = {'GF': 0.0, 'FF': 3.312}

# Top of the structure. Openings are set out from it; end panels and plinths stand on it, below the finish.
SLAB_TOP = {'GF': 0.0, 'FF': 3.3}

# The undersides of the structure over a storey, above its finished floor. Both are "about". Only the Blender builder reads
# them, to check the model against: they are never printed on the builder's drawings, which stay "to suit".
SOFFIT = {
    'GF': {
        # Site measurement, 10 Dec 2026: 2.74 from the unfinished stair foot to the beam soffit, less about 40 of floor finish.
        'beam': 2.700,      # beams and bulkheads
        # Not measured: rests on a 500 beam depth, which the stair count supports (19 rises of about 170).
        'slab': 3.000,
    },
}
