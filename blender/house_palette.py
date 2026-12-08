"""house_palette.py: the living-space palette (tracker task P2).

Builds every "PAL ..." material from a handful of downloaded BlendKit source
materials ("BK src ...", fake-user, never assigned directly) plus procedural ones.
Safe to re-run: each PAL material is rebuilt and its users are remapped to the
new copy, so assignments survive.

    import bpy; bpy.data.texts["house_palette.py"].as_module().build()

Change a colour in PALETTE (sRGB 0-1) and re-run build() to recolour everything.
UVs are in metres (house_lib.uv_metres), so SCALE is repeats per metre.
"""
import bpy
import numpy as np

PALETTE = {
    "Oatmeal":        (0.84, 0.78, 0.68),
    "Flax":           (0.80, 0.71, 0.55),
    "Ochre":          (0.78, 0.55, 0.20),
    "Terracotta":     (0.71, 0.38, 0.25),
    "Mushroom":       (0.57, 0.52, 0.46),
    "Luna Red":       (0.42, 0.17, 0.20),
    "Oxblood":        (0.40, 0.09, 0.09),
    "Cream":          (0.93, 0.89, 0.80),
    "Olive":          (0.40, 0.41, 0.24),
    "Eucalyptus":     (0.325, 0.34, 0.265),
    "Sage Olive":     (0.57, 0.61, 0.47),
    "Tan Leather":    (0.62, 0.38, 0.20),
    "Glaze Green":    (0.27, 0.40, 0.29),
    "Glaze Celadon":  (0.62, 0.70, 0.58),
    "Speckled Beige": (0.85, 0.79, 0.68),
    "Speck":          (0.30, 0.22, 0.16),
    "Terracotta Pot": (0.66, 0.36, 0.24),
    "Paper":          (0.95, 0.91, 0.83),
}

# source material, albedo node, repeats per metre
SRC = {
    "linen":      ("BK src Linen",      "Image Texture.001", 6.0),
    "knit":       ("BK src Knit",       "Image Texture",     3.0),
    "boucle":     ("BK src Boucle",     "Image Texture.001", 5.0),
    "travertine": ("BK src Travertine", "Image Texture",     1.0),
    "sisal":      ("BK src Sisal",      "Image Texture.001", 2.5),
    "corduroy":   ("BK src Corduroy",   "Image Texture.001", 2.2),
}

# name: (source, palette colour or None, stripe colours or None)
TEXTILES = {
    "PAL Linen Oatmeal":        ("linen", "Oatmeal", None),
    "PAL Linen Flax":           ("linen", "Flax", None),
    "PAL Linen Ochre":          ("linen", "Ochre", None),
    "PAL Linen Terracotta":     ("linen", "Terracotta", None),
    "PAL Linen Olive":          ("linen", "Olive", None),
    "PAL Linen Stripe Oxblood": ("linen", None, ("Oxblood", "Cream")),
    "PAL Boucle Oatmeal":       ("boucle", "Oatmeal", None),
    "PAL Knit Cream":           ("knit", "Cream", None),
    "PAL Suede Eucalyptus":     ("linen", "Eucalyptus", None),
    "PAL Travertine Honed":     ("travertine", None, None),
    "PAL Sisal Natural":        ("sisal", None, None),
    "PAL Corduroy Flax":        ("corduroy", "Flax", None),
}


def lin(c):
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def rgba(name):
    return (*lin(PALETTE[name]), 1.0)


def _mean_lum(img):
    a = np.empty(len(img.pixels), dtype=np.float32)
    img.pixels.foreach_get(a)
    a = a.reshape(-1, 4)[:, :3]
    if img.colorspace_settings.name == "sRGB":
        a = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    return float((a * [0.2126, 0.7152, 0.0722]).sum(1).mean())


def _replace(name, new):
    """Swap `new` in for any existing material called `name`, keeping assignments."""
    old = bpy.data.materials.get(name)
    if old and old != new:
        old.user_remap(new)
        bpy.data.materials.remove(old)
    new.name = name
    return new


def _stripes(nt, a, b, period=0.036, ratio=0.5):
    N, L = nt.nodes, nt.links
    tc = N.new("ShaderNodeTexCoord")
    wv = N.new("ShaderNodeTexWave")
    wv.wave_type = "BANDS"; wv.bands_direction = "X"; wv.wave_profile = "SIN"
    wv.inputs["Scale"].default_value = 0.31416 / period
    wv.inputs["Distortion"].default_value = 0.0
    wv.inputs["Detail"].default_value = 0.0
    L.new(tc.outputs["UV"], wv.inputs["Vector"])
    rp = N.new("ShaderNodeValToRGB")
    rp.color_ramp.interpolation = "CONSTANT"
    rp.color_ramp.elements[0].color = rgba(a)
    rp.color_ramp.elements[1].position = ratio
    rp.color_ramp.elements[1].color = rgba(b)
    L.new(wv.outputs["Fac"], rp.inputs["Fac"])
    return rp.outputs["Color"]


def textile(name, src, colour=None, stripes=None):
    sname, albedo, scale = SRC[src]
    m = bpy.data.materials[sname].copy()
    nt = m.node_tree; N, L = nt.nodes, nt.links
    mp = N.get("Mapping")
    if mp:
        mp.inputs["Scale"].default_value = (scale, scale, scale)
    if colour or stripes:
        tex, bsdf = N[albedo], N["Principled BSDF"]
        bw = N.new("ShaderNodeRGBToBW"); L.new(tex.outputs["Color"], bw.inputs[0])
        dv = N.new("ShaderNodeMath"); dv.operation = "DIVIDE"
        dv.inputs[1].default_value = max(_mean_lum(tex.image), 1e-3)
        L.new(bw.outputs[0], dv.inputs[0])
        mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"
        mx.inputs[0].default_value = 1.0
        if stripes:
            L.new(_stripes(nt, *stripes), mx.inputs[6])
        else:
            mx.inputs[6].default_value = rgba(colour)
        L.new(dv.outputs[0], mx.inputs[7])
        L.new(mx.outputs[2], bsdf.inputs["Base Color"])
    m.use_fake_user = False
    return _replace(name, m)


def _new(name):
    m = bpy.data.materials.new(name + " (building)")
    m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]


def _noise_mix(N, L, c1, c2, scale, lo=0.35, hi=0.65, detail=4.0):
    nz = N.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale; nz.inputs["Detail"].default_value = detail
    rp = N.new("ShaderNodeValToRGB")
    rp.color_ramp.elements[0].position = lo; rp.color_ramp.elements[0].color = rgba(c1)
    rp.color_ramp.elements[1].position = hi; rp.color_ramp.elements[1].color = rgba(c2)
    L.new(nz.outputs["Fac"], rp.inputs["Fac"])
    return nz, rp


def _bump(N, L, bsdf, scale, strength):
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = strength
    L.new(nz.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs["Normal"], bsdf.inputs["Normal"])


def terracotta():
    m, N, L, b = _new("PAL Terracotta Matte")
    _, rp = _noise_mix(N, L, "Terracotta Pot", "Terracotta", 8.0)
    L.new(rp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.88
    _bump(N, L, b, 180.0, 0.08)
    return _replace("PAL Terracotta Matte", m)


def glaze_green():
    m, N, L, b = _new("PAL Stoneware Reactive Green")
    nz, rp = _noise_mix(N, L, "Glaze Green", "Glaze Celadon", 3.0, 0.45, 0.62, 8.0)
    nz.inputs["Distortion"].default_value = 1.5
    L.new(rp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.12
    _bump(N, L, b, 25.0, 0.05)
    return _replace("PAL Stoneware Reactive Green", m)


def speckled_beige():
    m, N, L, b = _new("PAL Stoneware Speckled Beige")
    vo = N.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 140.0
    rp = N.new("ShaderNodeValToRGB")
    rp.color_ramp.interpolation = "CONSTANT"
    rp.color_ramp.elements[0].color = rgba("Speck")
    rp.color_ramp.elements[1].position = 0.06; rp.color_ramp.elements[1].color = rgba("Speckled Beige")
    L.new(vo.outputs["Distance"], rp.inputs["Fac"])
    L.new(rp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.35
    return _replace("PAL Stoneware Speckled Beige", m)


def leather_tan():
    m, N, L, b = _new("PAL Leather Tan")
    _, rp = _noise_mix(N, L, "Tan Leather", "Terracotta", 6.0, 0.3, 0.9)
    L.new(rp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.45
    _bump(N, L, b, 400.0, 0.06)
    return _replace("PAL Leather Tan", m)


def paper_shade():
    """Lamp shades: lit from inside, so mostly translucent."""
    m, N, L, b = _new("PAL Paper Shade")
    out = N["Material Output"]
    tr = N.new("ShaderNodeBsdfTranslucent"); tr.inputs["Color"].default_value = rgba("Paper")
    mx = N.new("ShaderNodeMixShader"); mx.inputs[0].default_value = 0.55
    b.inputs["Base Color"].default_value = rgba("Paper"); b.inputs["Roughness"].default_value = 0.9
    L.new(b.outputs[0], mx.inputs[1]); L.new(tr.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], out.inputs["Surface"])
    return _replace("PAL Paper Shade", m)


def build():
    made = [textile(n, *spec) for n, spec in TEXTILES.items()]
    made += [terracotta(), glaze_green(), speckled_beige(), leather_tan(), paper_shade()]
    for m in made:
        m.use_fake_user = True   # keep unassigned palette materials in the file
    return [m.name for m in made]
