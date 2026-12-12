"""The ceilings the render model is built to: for renders only.

Only the Blender builder (blender/joinery_builder.py) reads this file and specs/render_ceilings.json, as the defaults of its ceiling argument. The
drawings, specs, generator and checks never do: nothing printed may rest on a ceiling height. A test fails if anything else
names this module.

Heights are above the zone's finished floor, in metres. The kitchen and the ground floor slab read the structure's levels
recorded in sheets/levels.py (SOFFIT). The kitchen's runs declare their ceiling plan (specs/ceiling_plans): they go up to the
slab and stop under each beam, so the kitchen is a slab zone; its raft is a finish by others, not the joinery's ceiling.
"""
import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'sheets'))
from levels import SOFFIT  # noqa: E402

# Doors at their 2 800 cap with the 100 strip: the ceiling the drawings are generated for.
DEFAULT_CEILING = 2.900

# Each zone at the height the model has it today, so build() with no argument moves no ceiling. The slab zones have no
# dropped ceiling to move: their joinery stops at the strip's height over the door top, with a bulkhead by others above.
ZONE_CEILING = {
    'kitchen': SOFFIT['GF']['slab'],
    'hall': 2.700,
    'wc': 2.700,
    'office': 2.800,
    'living': 2.949,
    'en-suite': 2.783,
    'family bathroom': 2.653,
    'passage': 2.688,
    'ground floor slab': SOFFIT['GF']['slab'],
    'first floor slab': 2.988,
}

# The objects whose underside is a zone's ceiling, and the ones hanging from it that move with it (names as in the
# model, and in the ceil and lights lists of archive/_previews/rcp.json).
ZONES = {
    'kitchen': dict(storey='GF', ceiling=(), hung=()),
    'hall': dict(storey='GF', ceiling=('V4 Entrance Ceiling 2.70',), hung=()),
    'wc': dict(storey='GF', ceiling=('V4 WC Ceiling 2.70',),
               hung=('WC Ceiling Light', 'WC Ceiling Light 2', 'WC Ceiling Light Source', 'WC Ceiling Light Source 2')),
    'office': dict(storey='GF', ceiling=('V4 Office Acoustic Ceiling Border', 'V4 Office Acoustic Ceiling Field', 'V4 Office Curtain Recess'),
                   hung=('PH Office Gym Disc Light',)),
    'living': dict(storey='GF', ceiling=('V4 Living Ceiling 2.95',), hung=('PH Living Ceiling Light', 'PH Living Ceiling Light Source')),
    'en-suite': dict(storey='FF', ceiling=('ES Ceiling',),
                     hung=('ES Ceiling Light', 'ES Ceiling Light 2', 'ES Ceiling Light Source', 'ES Ceiling Light Source 2')),
    'family bathroom': dict(storey='FF', ceiling=('FB Ceiling',),
                            hung=('FB Ceiling Light', 'FB Ceiling Light 2', 'FB Ceiling Light Source', 'FB Ceiling Light Source 2')),
    'passage': dict(storey='FF', ceiling=('V4 FF Corridor Ceiling',),
                    hung=('PH FF Passage Disc 1 Light', 'PH FF Passage Disc 2 Light', 'PH FF Passage Disc 3 Light')),
    'ground floor slab': dict(storey='GF', ceiling=(), hung=()),
    'first floor slab': dict(storey='FF', ceiling=(), hung=()),
}

# The zone whose height is each storey's slab underside: where a ray through a hole in the slab is stopped.
SLAB_ZONE = {'GF': 'ground floor slab', 'FF': 'first floor slab'}

# The zone each generated run stands under.
RUN_ZONE = {
    'kitchen-west': 'kitchen', 'kitchen-north': 'kitchen', 'kitchen-east': 'kitchen', 'kitchen-island': 'kitchen',
    'hall-cupboard': 'hall', 'living-west': 'ground floor slab', 'media-wall': 'ground floor slab', 'mudroom-bench': 'ground floor slab',
    'office-cupboards': 'office', 'wc-vanity': 'wc',
    'laundry-west': 'first floor slab', 'laundry-north': 'first floor slab', 'walk-in-west': 'first floor slab',
    'walk-in-east': 'first floor slab', 'guest-wardrobe': 'first floor slab', 'kids-wardrobe': 'first floor slab',
    'en-suite-vanity': 'en-suite', 'family-bath': 'family bathroom', 'family-bath-tall': 'family bathroom',
}


RENDER_CEILINGS_FILE = 'render_ceilings.json'


def render_ceilings():
    """The render ceilings kept with the specs: {"default": height or null, "zones": {zone: height or null}}."""
    import json, os
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'specs', RENDER_CEILINGS_FILE)
    return json.load(open(path)) if os.path.exists(path) else {'default': None, 'zones': {}}


def ceilings(default=None, zones=None, saved=None):
    """{zone: (height, where it came from)}. A zone named in `zones` takes its value; every other zone takes `default`. With
    neither, a zone takes its height in `saved` (the render ceilings file), then the file's default, and stays as the model has
    it when the file gives no height (null or left out)."""
    zones, saved = zones or {}, saved or {'default': None, 'zones': {}}
    kept = {z: h for z, h in saved.get('zones', {}).items() if h is not None}
    unknown = sorted((set(zones) | set(saved.get('zones', {}))) - set(ZONES))
    if unknown: raise KeyError(f'no zone {", ".join(unknown)}: the zones are {", ".join(ZONES)}')

    def one(z):
        if z in zones: return zones[z], 'override'
        if default is not None: return default, 'default'
        if z in kept: return kept[z], RENDER_CEILINGS_FILE
        if saved.get('default') is not None: return saved['default'], RENDER_CEILINGS_FILE
        return ZONE_CEILING[z], 'as modelled'
    return {z: one(z) for z in ZONES}
