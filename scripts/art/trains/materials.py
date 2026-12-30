"""Photorealistic weathered PBR materials for RT2 3D train renders (Blender 4.2 Cycles).

Supports optional 2048x2048 tileable neutral material textures placed in `<scratch>/textures/`:
  - boards.png : painted timber boards (coaches, wooden boxcars, cabs, cattle, caboose)
  - plate.png  : riveted painted steel plate (boilers, tenders, hoppers, diesels, electrics)
  - soot.png   : sooty weathered metal/canvas (roofs, smokeboxes, frames, running gear)
  - timber.png : raw weathered timber (flatcar decks, crates, lumber, logs, pulpwood)
  - coal.png   : fractured coal lumps (coal hoppers, tender bunkers)

When present, each texture is applied with BOX projection at true real-world meter scale,
neutrally multiplied/tinted by the vehicle's livery colour, and drives bump + micro-roughness
from its luminance alongside AO crevice grime and subtle edge wear.
When absent, every material falls back cleanly to a pure procedural Blender shader network.
"""

import os
import bpy

_CACHE = {}
_IMG_CACHE = {}

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_LOCAL_TEX_DIR = os.path.join(_SCRIPT_DIR, "textures")
_SCRATCH_TEX_DIR = os.path.abspath(os.path.join(_SCRIPT_DIR, "..", "..", "..", "..", "textures"))
_TEXTURES_DIR = _LOCAL_TEX_DIR if os.path.isdir(_LOCAL_TEX_DIR) else _SCRATCH_TEX_DIR

# Real-world tile repeat size (meters) and linear normalization gain per texture key.
# boards: 16 vertical boards across (~1.8 m); plate: 4x4 riveted sheets (~0.9 m each -> 3.6 m);
# timber: 12 planks across (~2.0 m); soot & coal: ~2.0 m.
_TEX_SETTINGS = {
    "boards": {"meters": 1.8, "gain": 2.25, "mix": 0.92, "direct": False},
    "plate": {"meters": 3.6, "gain": 2.15, "mix": 0.92, "direct": False},
    "soot": {"meters": 2.0, "gain": 22.0, "mix": 0.88, "direct": False},
    "timber": {"meters": 2.0, "gain": 2.40, "mix": 0.85, "direct": False},
    "coal": {"meters": 2.0, "gain": 1.20, "mix": 1.00, "direct": True},
}


def set_textures_dir(path):
    global _TEXTURES_DIR
    _TEXTURES_DIR = os.path.abspath(path)


def get_textures_dir():
    return _TEXTURES_DIR


def available_textures():
    """Return dict of {key: filepath} for any of the 5 tileable textures present on disk."""
    found = {}
    if not _TEXTURES_DIR or not os.path.isdir(_TEXTURES_DIR):
        return found
    for key in _TEX_SETTINGS:
        p = os.path.join(_TEXTURES_DIR, f"{key}.png")
        if os.path.isfile(p) and os.path.getsize(p) > 0:
            found[key] = p
    return found


def clear_cache():
    _CACHE.clear()
    _IMG_CACHE.clear()


def _load_tex_image(tex_key):
    if not tex_key or tex_key not in _TEX_SETTINGS:
        return None
    if tex_key in _IMG_CACHE:
        img = _IMG_CACHE[tex_key]
        if img is None:
            return None
        try:
            _ = img.name
            return img
        except ReferenceError:
            pass
    path = os.path.join(_TEXTURES_DIR, f"{tex_key}.png")
    if not os.path.isfile(path) or os.path.getsize(path) == 0:
        _IMG_CACHE[tex_key] = None
        return None
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = "sRGB"
    _IMG_CACHE[tex_key] = img
    return img


def _new_mat(name):
    if name in _CACHE:
        mat = _CACHE[name]
        try:
            _ = mat.name
            return mat
        except ReferenceError:
            pass
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (960, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (620, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    _CACHE[name] = mat
    return mat


def _set_input(node, name, value):
    if name in node.inputs:
        node.inputs[name].default_value = value


def _mix_rgba(nt, loc, fac_socket, col_a, col_b, blend_type="MIX"):
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type = "RGBA"
    m.blend_type = blend_type
    m.clamp_factor = True
    m.clamp_result = True
    m.location = loc
    if isinstance(col_a, tuple):
        m.inputs[6].default_value = (*col_a[:3], 1.0)
    else:
        nt.links.new(col_a, m.inputs[6])
    if isinstance(col_b, tuple):
        m.inputs[7].default_value = (*col_b[:3], 1.0)
    else:
        nt.links.new(col_b, m.inputs[7])
    if isinstance(fac_socket, (int, float)):
        m.inputs[0].default_value = fac_socket
    else:
        nt.links.new(fac_socket, m.inputs[0])
    return m.outputs[2]


def _math(nt, loc, op, a, b, clamp=True):
    node = nt.nodes.new("ShaderNodeMath")
    node.operation = op
    node.use_clamp = clamp
    node.location = loc
    if isinstance(a, (int, float)):
        node.inputs[0].default_value = a
    else:
        nt.links.new(a, node.inputs[0])
    if isinstance(b, (int, float)):
        node.inputs[1].default_value = b
    else:
        nt.links.new(b, node.inputs[1])
    return node.outputs[0]


def _add_box_texture(nt, tc_out, tex_key, loc=(-680, -140)):
    """Sample a tileable image texture in real-world meters using BOX projection.

    Returns (lifted_color_socket, bw_luminance_socket, mix_fac) or None if texture is absent.
    """
    img = _load_tex_image(tex_key)
    if img is None:
        return None
    cfg = _TEX_SETTINGS[tex_key]
    inv_scale = 1.0 / cfg["meters"]

    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.location = (loc[0] - 200, loc[1])
    mapping.inputs["Scale"].default_value = (inv_scale, inv_scale, inv_scale)
    nt.links.new(tc_out, mapping.inputs["Vector"])

    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = loc
    tex.image = img
    tex.projection = "BOX"
    tex.projection_blend = 0.22
    tex.extension = "REPEAT"
    nt.links.new(mapping.outputs["Vector"], tex.inputs["Vector"])

    bw = nt.nodes.new("ShaderNodeRGBToBW")
    bw.location = (loc[0] + 280, loc[1] - 120)
    nt.links.new(tex.outputs["Color"], bw.inputs["Color"])

    # Normalize texture luminance so MULTIPLY preserves true livery brightness while seams/rivets pop.
    vscale = nt.nodes.new("ShaderNodeVectorMath")
    vscale.operation = "SCALE"
    vscale.location = (loc[0] + 280, loc[1] + 40)
    vscale.inputs["Scale"].default_value = cfg["gain"]
    nt.links.new(tex.outputs["Color"], vscale.inputs[0])

    # Softly clamp normalized multiplier to [0, 1.35] to prevent highlight blowouts.
    vmin = nt.nodes.new("ShaderNodeVectorMath")
    vmin.operation = "MINIMUM"
    vmin.location = (loc[0] + 440, loc[1] + 40)
    vmin.inputs[1].default_value = (1.35, 1.35, 1.35)
    nt.links.new(vscale.outputs["Vector"], vmin.inputs[0])

    return vmin.outputs["Vector"], bw.outputs["Val"], cfg["mix"]


def painted_metal(
    name,
    color,
    roughness=0.56,
    metallic=0.14,
    coat=0.02,
    bump_scale=42.0,
    bump_strength=0.085,
    var_amount=0.14,
    grime=0.40,
    edge_wear=0.22,
    soot_top=0.18,
    tex_kind="plate",
):
    """Weathered painted railway steel/boards with optional tileable texture, AO grime & edge wear."""
    key = f"pm_{name}"
    if key in _CACHE:
        try:
            _ = _CACHE[key].name
            return _CACHE[key]
        except ReferenceError:
            pass
    mat = _new_mat(key)
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-1080, 0)

    noise_broad = nt.nodes.new("ShaderNodeTexNoise")
    noise_broad.location = (-680, 260)
    noise_broad.inputs["Scale"].default_value = 4.2
    noise_broad.inputs["Detail"].default_value = 6.0
    noise_broad.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], noise_broad.inputs["Vector"])

    col_dark = tuple(max(0.0, c * (1.0 - var_amount)) for c in color)
    col_light = tuple(min(1.0, c * (1.0 + var_amount * 0.55)) for c in color)
    col_var = _mix_rgba(nt, (-360, 260), noise_broad.outputs["Fac"], col_dark, col_light)

    tex_info = _add_box_texture(nt, tc.outputs["Object"], tex_kind, loc=(-680, -140))
    if tex_info is not None:
        tex_col, tex_bw, tex_mix = tex_info
        cur_col = _mix_rgba(nt, (-160, 240), tex_mix, col_var, tex_col, blend_type="MULTIPLY")
        bump_height = tex_bw
        rough_driver = _math(nt, (40, -40), "SUBTRACT", 1.0, tex_bw)
        eff_bump = max(bump_strength, 0.16)
    else:
        noise_fine = nt.nodes.new("ShaderNodeTexNoise")
        noise_fine.location = (-680, -40)
        noise_fine.inputs["Scale"].default_value = bump_scale
        noise_fine.inputs["Detail"].default_value = 8.0
        noise_fine.inputs["Roughness"].default_value = 0.68
        nt.links.new(tc.outputs["Object"], noise_fine.inputs["Vector"])

        brick = nt.nodes.new("ShaderNodeTexBrick")
        brick.location = (-680, -300)
        if tex_kind == "boards":
            brick.offset = 0.0
            brick.inputs["Scale"].default_value = 5.5
            brick.inputs["Mortar Size"].default_value = 0.018
            brick.inputs["Mortar Smooth"].default_value = 0.25
            brick.inputs["Brick Width"].default_value = 0.18
            brick.inputs["Row Height"].default_value = 2.5
        else:
            brick.offset = 0.5
            brick.inputs["Scale"].default_value = 2.6
            brick.inputs["Mortar Size"].default_value = 0.012
            brick.inputs["Mortar Smooth"].default_value = 0.35
            brick.inputs["Brick Width"].default_value = 0.72
            brick.inputs["Row Height"].default_value = 0.44
        brick.inputs["Color1"].default_value = (0.93, 0.93, 0.93, 1.0)
        brick.inputs["Color2"].default_value = (1.0, 1.0, 1.0, 1.0)
        brick.inputs["Mortar"].default_value = (0.68, 0.68, 0.68, 1.0)
        nt.links.new(tc.outputs["Object"], brick.inputs["Vector"])

        cur_col = _mix_rgba(nt, (-160, 240), 0.30, col_var, brick.outputs["Color"], blend_type="MULTIPLY")
        bump_height = _math(
            nt,
            (80, -220),
            "ADD",
            _math(nt, (-80, -180), "MULTIPLY", noise_fine.outputs["Fac"], 0.60),
            _math(nt, (-80, -290), "MULTIPLY", brick.outputs["Fac"], 0.40),
        )
        rough_driver = noise_broad.outputs["Fac"]
        eff_bump = bump_strength

    # Subtle edge wear via Geometry Pointiness
    if edge_wear > 0.0:
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        geom.location = (-650, 460)
        mr_edge = nt.nodes.new("ShaderNodeMapRange")
        mr_edge.location = (-420, 460)
        mr_edge.inputs["From Min"].default_value = 0.515
        mr_edge.inputs["From Max"].default_value = 0.575
        mr_edge.inputs["To Min"].default_value = 0.0
        mr_edge.inputs["To Max"].default_value = edge_wear
        nt.links.new(geom.outputs["Pointiness"], mr_edge.inputs["Value"])
        wear_fac = _math(nt, (-220, 460), "MULTIPLY", mr_edge.outputs["Result"], noise_broad.outputs["Fac"])
        wear_col = tuple(min(1.0, c * 0.55 + 0.22) for c in color)
        cur_col = _mix_rgba(nt, (0, 260), wear_fac, cur_col, wear_col)

    # Upward-facing soot/dust settling on horizontal tops & ledges
    if soot_top > 0.0:
        geom2 = nt.nodes.new("ShaderNodeNewGeometry")
        geom2.location = (-420, 600)
        sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
        sep_n.location = (-240, 600)
        nt.links.new(geom2.outputs["Normal"], sep_n.inputs["Vector"])
        up_mask = _math(nt, (-60, 600), "MULTIPLY", sep_n.outputs["Z"], noise_broad.outputs["Fac"])
        up_fac = _math(nt, (100, 600), "MULTIPLY", up_mask, soot_top)
        cur_col = _mix_rgba(nt, (200, 260), up_fac, cur_col, (0.042, 0.039, 0.037))

    # Ambient Occlusion crevice grime (soot & oil in corners, rivets, wheel rims)
    if grime > 0.0:
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.samples = 4
        ao.location = (0, 420)
        ao.inputs["Distance"].default_value = 0.42
        inv_ao = _math(nt, (180, 420), "SUBTRACT", 1.0, ao.outputs["AO"])
        grime_fac = _math(nt, (330, 420), "MULTIPLY", inv_ao, grime)
        cur_col = _mix_rgba(nt, (400, 240), grime_fac, cur_col, (0.025, 0.022, 0.020))

    nt.links.new(cur_col, bsdf.inputs["Base Color"])

    # Patchy matte-satin roughness driven by texture luminance or broad noise
    mr_r = nt.nodes.new("ShaderNodeMapRange")
    mr_r.location = (260, -20)
    mr_r.inputs["From Min"].default_value = 0.20
    mr_r.inputs["From Max"].default_value = 0.82
    mr_r.inputs["To Min"].default_value = max(0.24, roughness - 0.14)
    mr_r.inputs["To Max"].default_value = min(0.95, roughness + 0.18)
    nt.links.new(rough_driver, mr_r.inputs["Value"])
    nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])

    _set_input(bsdf, "Metallic", metallic)
    _set_input(bsdf, "Coat Weight", coat)
    _set_input(bsdf, "Coat Roughness", 0.36)
    _set_input(bsdf, "Specular IOR Level", 0.38)

    if eff_bump > 0.0:
        bump = nt.nodes.new("ShaderNodeBump")
        bump.location = (340, -200)
        bump.inputs["Strength"].default_value = eff_bump
        bump.inputs["Distance"].default_value = 0.020
        nt.links.new(bump_height, bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def painted_boards(name, color, roughness=0.64, bump_strength=0.11, grime=0.42, soot_top=0.22):
    """Painted tongue-and-groove wooden coach/cab/boxcar siding (uses boards.png when present)."""
    return painted_metal(
        name,
        color,
        roughness=roughness,
        metallic=0.04,
        coat=0.02,
        bump_scale=48.0,
        bump_strength=bump_strength,
        var_amount=0.16,
        grime=grime,
        edge_wear=0.18,
        soot_top=soot_top,
        tex_kind="boards",
    )


def boiler_iron(name="boiler_iron", base=(0.032, 0.034, 0.038), roughness=0.38, tex_kind="plate"):
    """Oiled and soot-weathered iron boiler jacket (plate.png or soot.png when present)."""
    return painted_metal(
        name,
        base,
        roughness=roughness,
        metallic=0.64,
        coat=0.04,
        bump_scale=54.0,
        bump_strength=0.085,
        var_amount=0.22,
        grime=0.45,
        edge_wear=0.30,
        soot_top=0.28,
        tex_kind=tex_kind,
    )


def bare_metal(name, color, roughness=0.30, metallic=0.92, bump_strength=0.05, grime=0.35, tex_kind="plate"):
    """Lightly tarnished railway brass, copper, or oiled machined steel."""
    return painted_metal(
        name,
        color,
        roughness=roughness,
        metallic=metallic,
        coat=0.0,
        bump_scale=64.0,
        bump_strength=bump_strength,
        var_amount=0.14,
        grime=grime,
        edge_wear=0.10,
        soot_top=0.12,
        tex_kind=tex_kind,
    )


def wood(name, color_a=(0.34, 0.18, 0.07), color_b=(0.18, 0.09, 0.032), roughness=0.74, scale=18.0):
    """Weathered raw timber planks (uses timber.png when present, procedural grain fallback)."""
    key = f"wd_{name}"
    if key in _CACHE:
        try:
            _ = _CACHE[key].name
            return _CACHE[key]
        except ReferenceError:
            pass
    mat = _new_mat(key)
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-960, 0)

    tex_info = _add_box_texture(nt, tc.outputs["Object"], "timber", loc=(-640, -100))
    if tex_info is not None:
        tex_col, tex_bw, tex_mix = tex_info
        mid_tint = tuple((a + b) * 0.55 for a, b in zip(color_a, color_b))
        col_w = _mix_rgba(nt, (-140, 140), tex_mix, mid_tint, tex_col, blend_type="MULTIPLY")
        bump_src = tex_bw
        bump_str = 0.22
    else:
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.location = (-680, 120)
        mapping.inputs["Scale"].default_value = (scale * 0.25, scale * 1.5, scale * 0.65)
        nt.links.new(tc.outputs["Object"], mapping.inputs["Vector"])

        wave = nt.nodes.new("ShaderNodeTexWave")
        wave.location = (-440, 140)
        wave.wave_type = "BANDS"
        wave.bands_direction = "X"
        wave.inputs["Scale"].default_value = 3.6
        wave.inputs["Distortion"].default_value = 5.2
        wave.inputs["Detail"].default_value = 6.0
        nt.links.new(mapping.outputs["Vector"], wave.inputs["Vector"])

        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.location = (-440, -100)
        noise.inputs["Scale"].default_value = 6.5
        noise.inputs["Detail"].default_value = 6.0
        nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])

        col_w = _mix_rgba(nt, (-160, 140), wave.outputs["Fac"], color_a, color_b)
        col_w = _mix_rgba(
            nt,
            (40, 140),
            _math(nt, (-60, -20), "MULTIPLY", noise.outputs["Fac"], 0.28),
            col_w,
            (0.14, 0.11, 0.08),
        )
        bump_src = wave.outputs["Fac"]
        bump_str = 0.16

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 4
    ao.location = (80, 320)
    ao.inputs["Distance"].default_value = 0.38
    inv_ao = _math(nt, (240, 320), "SUBTRACT", 1.0, ao.outputs["AO"])
    col_w = _mix_rgba(nt, (360, 140), _math(nt, (360, 320), "MULTIPLY", inv_ao, 0.48), col_w, (0.025, 0.018, 0.012))
    nt.links.new(col_w, bsdf.inputs["Base Color"])

    _set_input(bsdf, "Roughness", roughness)
    _set_input(bsdf, "Metallic", 0.0)
    _set_input(bsdf, "Coat Weight", 0.0)
    _set_input(bsdf, "Specular IOR Level", 0.28)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (340, -160)
    bump.inputs["Strength"].default_value = bump_str
    bump.inputs["Distance"].default_value = 0.025
    nt.links.new(bump_src, bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def glass(name="coach_glass", tint=(0.025, 0.045, 0.075), warm_glow=(0.76, 0.54, 0.22), emission=0.055):
    """Reflective dark coach/cab window glass with subtle warm interior hint."""
    key = f"gl_{name}"
    if key in _CACHE:
        try:
            _ = _CACHE[key].name
            return _CACHE[key]
        except ReferenceError:
            pass
    mat = _new_mat(key)
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    _set_input(bsdf, "Base Color", (*tint, 1.0))
    _set_input(bsdf, "Roughness", 0.09)
    _set_input(bsdf, "Metallic", 0.14)
    _set_input(bsdf, "Specular IOR Level", 0.88)
    _set_input(bsdf, "Coat Weight", 0.60)
    _set_input(bsdf, "Coat Roughness", 0.05)
    _set_input(bsdf, "Emission Color", (*warm_glow, 1.0))
    _set_input(bsdf, "Emission Strength", emission)
    return mat


def dark_interior(name="cab_interior"):
    """Deep matte shadow interior for open cabs, recessed window alcoves, and firebox shadow."""
    key = f"int_{name}"
    if key in _CACHE:
        try:
            _ = _CACHE[key].name
            return _CACHE[key]
        except ReferenceError:
            pass
    mat = _new_mat(key)
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    _set_input(bsdf, "Base Color", (0.014, 0.012, 0.011, 1.0))
    _set_input(bsdf, "Roughness", 0.96)
    _set_input(bsdf, "Metallic", 0.0)
    _set_input(bsdf, "Specular IOR Level", 0.05)
    return mat


def headlamp_glass(name="headlamp_glass"):
    """Warm glowing brass headlamp lens."""
    key = f"hl_{name}"
    if key in _CACHE:
        try:
            _ = _CACHE[key].name
            return _CACHE[key]
        except ReferenceError:
            pass
    mat = _new_mat(key)
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    _set_input(bsdf, "Base Color", (1.0, 0.90, 0.68, 1.0))
    _set_input(bsdf, "Roughness", 0.10)
    _set_input(bsdf, "Emission Color", (1.0, 0.82, 0.46, 1.0))
    _set_input(bsdf, "Emission Strength", 2.2)
    return mat


def bulk_cargo(name, color_a, color_b, roughness=0.58, metallic=0.05, scale=18.0, bump_strength=0.55, tex_kind=None):
    """Chunky granular/fractured bulk cargo (coal uses coal.png when present) with AO depth."""
    key = f"bk_{name}"
    if key in _CACHE:
        try:
            _ = _CACHE[key].name
            return _CACHE[key]
        except ReferenceError:
            pass
    mat = _new_mat(key)
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-860, 0)

    tex_info = _add_box_texture(nt, tc.outputs["Object"], tex_kind, loc=(-560, -100)) if tex_kind else None
    if tex_info is not None:
        tex_col, tex_bw, tex_mix = tex_info
        if _TEX_SETTINGS.get(tex_kind, {}).get("direct", False):
            col = tex_col
        else:
            mid = tuple((a + b) * 0.55 for a, b in zip(color_a, color_b))
            col = _mix_rgba(nt, (-100, 160), tex_mix, mid, tex_col, blend_type="MULTIPLY")
        bump_src = tex_bw
        eff_bump = max(bump_strength, 0.72)
    else:
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.location = (-440, 140)
        vor.feature = "F1"
        vor.inputs["Scale"].default_value = scale
        nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])

        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.location = (-440, -80)
        noise.inputs["Scale"].default_value = scale * 2.2
        noise.inputs["Detail"].default_value = 8.0
        nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])

        col = _mix_rgba(nt, (-120, 160), noise.outputs["Fac"], color_a, color_b)
        bump_src = vor.outputs["Distance"]
        eff_bump = bump_strength

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 4
    ao.location = (-60, 340)
    ao.inputs["Distance"].default_value = 0.35
    inv_ao = _math(nt, (120, 340), "SUBTRACT", 1.0, ao.outputs["AO"])
    col = _mix_rgba(nt, (260, 160), _math(nt, (240, 340), "MULTIPLY", inv_ao, 0.55), col, (0.008, 0.008, 0.009))
    nt.links.new(col, bsdf.inputs["Base Color"])

    _set_input(bsdf, "Roughness", roughness)
    _set_input(bsdf, "Metallic", metallic)
    _set_input(bsdf, "Specular IOR Level", 0.35)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (260, -140)
    bump.inputs["Strength"].default_value = eff_bump
    bump.inputs["Distance"].default_value = 0.09
    nt.links.new(bump_src, bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def standard_palette():
    """Common photoreal weathered railway materials shared across locomotives and wagons."""
    return {
        "iron": boiler_iron("iron", (0.032, 0.034, 0.038), roughness=0.38, tex_kind="plate"),
        "smokebox": boiler_iron("smokebox", (0.068, 0.070, 0.074), roughness=0.48, tex_kind="soot"),
        "silver_boiler": boiler_iron("silver_boiler", (0.42, 0.44, 0.47), roughness=0.36, tex_kind="plate"),
        "chassis": painted_metal("chassis", (0.044, 0.039, 0.035), roughness=0.76, metallic=0.38, coat=0.0, bump_strength=0.10, var_amount=0.22, grime=0.55, edge_wear=0.25, soot_top=0.22, tex_kind="soot"),
        "interior": dark_interior("cab_interior"),
        "brass": bare_metal("brass", (0.82, 0.57, 0.16), roughness=0.26, metallic=0.92, grime=0.40, tex_kind="plate"),
        "copper": bare_metal("copper", (0.76, 0.35, 0.15), roughness=0.30, metallic=0.90, grime=0.40, tex_kind="plate"),
        "steel": bare_metal("steel", (0.66, 0.68, 0.71), roughness=0.30, metallic=0.90, grime=0.36, tex_kind="plate"),
        "dark_steel": bare_metal("dark_steel", (0.16, 0.17, 0.19), roughness=0.48, metallic=0.82, grime=0.48, tex_kind="soot"),
        "chrome": bare_metal("chrome", (0.82, 0.84, 0.86), roughness=0.20, metallic=0.94, grime=0.25, tex_kind="plate"),
        "gold_trim": bare_metal("gold_trim", (0.84, 0.64, 0.18), roughness=0.30, metallic=0.84, grime=0.30, tex_kind="plate"),
        "glass": glass("coach_glass"),
        "cab_glass": glass("cab_glass", tint=(0.022, 0.036, 0.058), warm_glow=(0.86, 0.52, 0.16), emission=0.065),
        "headlamp": headlamp_glass(),
        "coal": bulk_cargo("coal", (0.012, 0.013, 0.016), (0.052, 0.056, 0.064), roughness=0.34, metallic=0.18, scale=14.0, bump_strength=0.78, tex_kind="coal"),
        "iron_ore": bulk_cargo("iron_ore", (0.20, 0.055, 0.025), (0.38, 0.12, 0.045), roughness=0.78, metallic=0.12, scale=16.0, bump_strength=0.68),
        "bauxite": bulk_cargo("bauxite", (0.52, 0.38, 0.18), (0.68, 0.52, 0.28), roughness=0.84, metallic=0.04, scale=16.0, bump_strength=0.62),
        "gravel": bulk_cargo("gravel", (0.34, 0.32, 0.28), (0.54, 0.51, 0.45), roughness=0.88, metallic=0.0, scale=22.0, bump_strength=0.65),
        "grain": bulk_cargo("grain", (0.62, 0.44, 0.12), (0.80, 0.62, 0.22), roughness=0.82, metallic=0.0, scale=28.0, bump_strength=0.40),
        "wood_dark": wood("wood_dark", (0.20, 0.095, 0.036), (0.10, 0.045, 0.018), roughness=0.76, scale=16.0),
        "wood_crate": wood("wood_crate", (0.60, 0.39, 0.16), (0.38, 0.22, 0.08), roughness=0.74, scale=20.0),
        "wood_lumber": wood("wood_lumber", (0.68, 0.46, 0.20), (0.48, 0.30, 0.12), roughness=0.72, scale=22.0),
        "wood_bark": wood("wood_bark", (0.16, 0.095, 0.048), (0.075, 0.044, 0.022), roughness=0.90, scale=24.0),
        "wood_pulp": wood("wood_pulp", (0.44, 0.31, 0.16), (0.26, 0.18, 0.09), roughness=0.84, scale=22.0),
        # Soot-darkened weathered roofs (matte, dusty/sooty charcoal canvas & iron!)
        "roof_dark": painted_metal("roof_dark", (0.055, 0.056, 0.058), roughness=0.86, metallic=0.06, coat=0.0, bump_strength=0.12, var_amount=0.24, grime=0.45, edge_wear=0.16, soot_top=0.38, tex_kind="soot"),
        "roof_canvas": painted_metal("roof_canvas", (0.13, 0.132, 0.128), roughness=0.88, metallic=0.02, coat=0.0, bump_strength=0.12, var_amount=0.24, grime=0.45, edge_wear=0.14, soot_top=0.35, tex_kind="soot"),
        "roof_blue": painted_metal("roof_blue", (0.052, 0.060, 0.072), roughness=0.85, metallic=0.06, coat=0.0, bump_strength=0.12, var_amount=0.24, grime=0.48, edge_wear=0.16, soot_top=0.38, tex_kind="soot"),
        "red_american": painted_metal("red_american", (0.46, 0.042, 0.030), roughness=0.52, metallic=0.12, coat=0.04, var_amount=0.15, grime=0.40, edge_wear=0.22, soot_top=0.20, tex_kind="plate"),
        "red_cab_wood": painted_boards("red_cab_wood", (0.46, 0.042, 0.030), roughness=0.58, grime=0.40, soot_top=0.20),
        "blue_coach": painted_boards("blue_coach", (0.048, 0.15, 0.36), roughness=0.58, grime=0.42, soot_top=0.22),
        "blue_dark": painted_boards("blue_dark", (0.035, 0.085, 0.22), roughness=0.56, grime=0.42, soot_top=0.22),
        "grey_hopper": painted_metal("grey_hopper", (0.24, 0.23, 0.205), roughness=0.72, metallic=0.24, coat=0.0, bump_strength=0.12, var_amount=0.20, grime=0.52, edge_wear=0.28, soot_top=0.32, tex_kind="plate"),
        "grey_light": painted_metal("grey_light", (0.38, 0.385, 0.365), roughness=0.66, metallic=0.22, coat=0.0, bump_strength=0.10, var_amount=0.18, grime=0.46, edge_wear=0.24, soot_top=0.28, tex_kind="plate"),
        "orange_flat": painted_boards("orange_flat", (0.50, 0.14, 0.038), roughness=0.66, grime=0.46, soot_top=0.24),
        "caboose_red": painted_boards("caboose_red", (0.35, 0.082, 0.048), roughness=0.66, grime=0.44, soot_top=0.26),
        "tire_rubber": painted_metal("tire_rubber", (0.022, 0.022, 0.024), roughness=0.88, metallic=0.0, coat=0.0, bump_strength=0.14, grime=0.50, edge_wear=0.10, soot_top=0.20, tex_kind="soot"),
    }
