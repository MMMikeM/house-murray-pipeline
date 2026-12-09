"""What the hand-made meshes the specs replace hold besides joinery, and what becomes of it before they are hidden: kept as
joinery, split into its own object for the renders, or deleted. Read by the Blender builder; tested without Blender."""

JOINERY_FITTINGS = ('LED Diffuser', 'LED Strip', 'Black Steel')     # the closed list of fittings, by material name prefix

# A material that is joinery in one mesh and an appliance in another, or a part that goes rather than being kept.
OVERRIDES = {
    ('V4 Kitchen Fronts', 'Black Glass'): ('split', 'the oven door'),
    ('V4 Mudroom Bench Unit', 'Appliance Steel'): ('delete', 'the steel bar under the microwave flap, dropped'),
}


def action(mesh, material, joinery_materials):
    """('keep' | 'split' | 'delete', why) for the faces of one material in one replaced mesh."""
    if (mesh, material) in OVERRIDES: return OVERRIDES[(mesh, material)]
    if material in joinery_materials or material.startswith(JOINERY_FITTINGS): return 'keep', 'joinery'
    return 'split', 'not joinery'
