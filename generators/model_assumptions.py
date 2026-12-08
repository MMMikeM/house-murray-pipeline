"""What the render model assumes where the drawings say nothing: for renders only.

Only the Blender builder (blender/joinery_builder.py) reads this file. The drawings, specs, generator and checks never
do: no ceiling height is known, and nothing printed may rest on one. A test fails if anything else names this module.

Heights are model world z, in metres (ground-floor finished floor 0.00, first-floor slab top 3.30, as blender/README.py).
"""

# The underside of each ceiling zone as the model builds it, read from its ceiling objects (the ceil list in
# archive/_previews/rcp.json). The builder measures the real geometry above each part marked to suit, and reports where
# that disagrees with this table: either the model or this table is out of date.
ASSUMED_CEILING_Z = {
    'kitchen': 2.700,             # KL Ceiling
    'hall': 2.700,                # V4 Entrance Ceiling 2.70
    'wc': 2.700,                  # V4 WC Ceiling 2.70
    'office': 2.800,              # V4 Office Acoustic Ceiling Border
    'living': 2.949,              # V4 Living Ceiling 2.95
    'en-suite': 6.095,            # ES Ceiling
    'family bathroom': 5.965,     # FB Ceiling
    'passage': 6.000,             # V4 FF Corridor Ceiling
    # The slabs are not in the rcp.json export: an earlier reading of the model, 3 000 above the ground floor and
    # 2 988 above the first floor's finished floor.
    'ground floor slab': 3.000,
    'first floor slab': 6.300,
}

# The zone each run stands under in the model. The mudroom has no ceiling object in the export, so it has no entry.
RUN_ZONE = {
    'kitchen-west': 'kitchen', 'kitchen-north': 'kitchen', 'kitchen-east': 'kitchen', 'kitchen-island': 'kitchen',
    'hall-cupboard': 'hall', 'living-west': 'ground floor slab', 'media-wall': 'ground floor slab',
    'office-cupboards': 'ground floor slab', 'wc-vanity': 'wc',
    'laundry-west': 'first floor slab', 'laundry-north': 'first floor slab', 'walk-in-west': 'first floor slab',
    'walk-in-east': 'first floor slab', 'guest-wardrobe': 'first floor slab', 'kids-wardrobe': 'first floor slab',
    'en-suite-vanity': 'en-suite', 'family-bath': 'family bathroom', 'family-bath-tall': 'family bathroom',
}
