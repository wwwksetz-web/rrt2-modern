"""Photorealistic weathered Cycles PBR materials using metric UVs, moss/grime, and oil-stained ballast."""

import os

import bpy

from scene_core import REPO_ROOT, SIGNS_DIR, TRACK1_N, TRACK2_N, EN

TEX_DIR = REPO_ROOT / "scripts" / "art" / "trains" / "textures"

_MAT_CACHE = {}
_IMG_CACHE = {}


def clear_cache():
    _MAT_CACHE.clear()
    _IMG_CACHE.clear()


def _load_img(path, colorspace="sRGB"):
    key = (str(path), colorspace)
    if key in _IMG_CACHE:
        img = _IMG_CACHE[key]
        try:
            _ = img.name
            return img
        except ReferenceError:
            pass
    if not os.path.isfile(path):
        return None
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = colorspace
    _IMG_CACHE[key] = img
    return img


def _new_mat(name):
    if name in _MAT_CACHE:
        try:
            _ = _MAT_CACHE[name].name
            return _MAT_CACHE[name]
        except ReferenceError:
            pass
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (900, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (560, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    _MAT_CACHE[name] = mat
    return mat


def _mix_rgba(nt, fac, col_a, col_b, blend="MIX"):
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type = "RGBA"
    m.blend_type = blend
    m.clamp_factor = True
    m.clamp_result = True
    if isinstance(fac, (int, float)):
        m.inputs[0].default_value = fac
    else:
        nt.links.new(fac, m.inputs[0])
    if isinstance(col_a, tuple):
        m.inputs[6].default_value = (*col_a[:3], 1.0)
    else:
        nt.links.new(col_a, m.inputs[6])
    if isinstance(col_b, tuple):
        m.inputs[7].default_value = (*col_b[:3], 1.0)
    else:
        nt.links.new(col_b, m.inputs[7])
    return m.outputs[2]


def _math(nt, op, a, b, clamp=True):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    n.use_clamp = clamp
    if isinstance(a, (int, float)):
        n.inputs[0].default_value = a
    else:
        nt.links.new(a, n.inputs[0])
    if isinstance(b, (int, float)):
        n.inputs[1].default_value = b
    else:
        nt.links.new(b, n.inputs[1])
    return n.outputs[0]


def _add_ao_grime(nt, col_socket, strength=0.45, dist=0.75, dirt_col=(0.025, 0.022, 0.018)):
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 1
    ao.inputs["Distance"].default_value = dist
    inv = _math(nt, "SUBTRACT", 1.0, ao.outputs["AO"])
    fac = _math(nt, "MULTIPLY", inv, strength)
    return _mix_rgba(nt, fac, col_socket, dirt_col)


def _add_base_and_eave_weathering(nt, col_socket, geom_pos, base_strength=0.36):
    """Dark ground splash/damp near Z < 0.9m + subtle streaky soot weathering."""
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom_pos, sep.inputs["Vector"])

    # Vertical drip noise (stretched along Z for rainwater stains!)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.6, 1.6, 0.35)
    nt.links.new(geom_pos, mp.inputs["Vector"])
    drip = nt.nodes.new("ShaderNodeTexNoise")
    drip.inputs["Scale"].default_value = 1.4
    drip.inputs["Detail"].default_value = 6.0
    nt.links.new(mp.outputs["Vector"], drip.inputs["Vector"])

    mr_z = nt.nodes.new("ShaderNodeMapRange")
    mr_z.inputs["From Min"].default_value = 0.0
    mr_z.inputs["From Max"].default_value = 1.05
    mr_z.inputs["To Min"].default_value = base_strength
    mr_z.inputs["To Max"].default_value = 0.0
    nt.links.new(sep.outputs["Z"], mr_z.inputs["Value"])

    base_fac = _math(nt, "MULTIPLY", mr_z.outputs["Result"], _math(nt, "ADD", 0.55, _math(nt, "MULTIPLY", drip.outputs["Fac"], 0.65)))
    col = _mix_rgba(nt, base_fac, col_socket, (0.045, 0.038, 0.028))

    # Subtle vertical water/soot streaks across upper walls
    mr_s = nt.nodes.new("ShaderNodeMapRange")
    mr_s.inputs["From Min"].default_value = 0.56
    mr_s.inputs["From Max"].default_value = 0.86
    mr_s.inputs["To Min"].default_value = 0.0
    mr_s.inputs["To Max"].default_value = 0.24
    nt.links.new(drip.outputs["Fac"], mr_s.inputs["Value"])
    return _mix_rgba(nt, mr_s.outputs["Result"], col, (0.04, 0.038, 0.034))


def _box_tex(nt, tc_out, tex_name, meters=2.4, gain=1.8):
    path = TEX_DIR / f"{tex_name}.png"
    img = _load_img(path)
    if img is None:
        return None
    mp = nt.nodes.new("ShaderNodeMapping")
    inv = 1.0 / meters
    mp.inputs["Scale"].default_value = (inv, inv, inv)
    nt.links.new(tc_out, mp.inputs["Vector"])

    ti = nt.nodes.new("ShaderNodeTexImage")
    ti.image = img
    ti.projection = "BOX"
    ti.projection_blend = 0.25
    ti.extension = "REPEAT"
    nt.links.new(mp.outputs["Vector"], ti.inputs["Vector"])

    bw = nt.nodes.new("ShaderNodeRGBToBW")
    nt.links.new(ti.outputs["Color"], bw.inputs["Color"])

    vs = nt.nodes.new("ShaderNodeVectorMath")
    vs.operation = "SCALE"
    vs.inputs["Scale"].default_value = gain
    nt.links.new(ti.outputs["Color"], vs.inputs[0])

    vm = nt.nodes.new("ShaderNodeVectorMath")
    vm.operation = "MINIMUM"
    vm.inputs[1].default_value = (1.35, 1.35, 1.35)
    nt.links.new(vs.outputs["Vector"], vm.inputs[0])
    return vm.outputs["Vector"], bw.outputs["Val"]


def srgb_to_lin(r, g, b):
    return tuple(pow(c / 255.0, 2.2) for c in (r, g, b))


def brick_mat(
    name,
    col1=(0.28, 0.068, 0.036),
    col2=(0.15, 0.040, 0.025),
    mortar=(0.38, 0.34, 0.27),
    scale=1.0,
    roughness=0.84,
    bump_strength=0.34,
    grime=0.48,
):
    """True-meter UV running-bond brick: identical brick size on every wall face, rich firing variation, grime."""
    key = f"brk_{name}"
    if key in _MAT_CACHE:
        try:
            _ = _MAT_CACHE[key].name
            return _MAT_CACHE[key]
        except ReferenceError:
            pass
    mat = _new_mat(key)
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]

    tc = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    # Metric UV: 1 UV unit = 1 meter! Standard English brick = 0.24m wide x 0.078m course height!
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.5
    brick.offset_frequency = 2
    brick.inputs["Scale"].default_value = scale
    brick.inputs["Mortar Size"].default_value = 0.011
    brick.inputs["Mortar Smooth"].default_value = 0.22
    brick.inputs["Bias"].default_value = -0.10
    brick.inputs["Brick Width"].default_value = 0.24
    brick.inputs["Row Height"].default_value = 0.078
    brick.inputs["Color1"].default_value = (*col1, 1.0)
    brick.inputs["Color2"].default_value = (*col2, 1.0)
    brick.inputs["Mortar"].default_value = (*mortar, 1.0)
    nt.links.new(tc.outputs["UV"], brick.inputs["Vector"])

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.55
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.68
    nt.links.new(geom.outputs["Position"], noise.inputs["Vector"])

    fine = nt.nodes.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 22.0
    fine.inputs["Detail"].default_value = 7.0
    nt.links.new(geom.outputs["Position"], fine.inputs["Vector"])

    col = _mix_rgba(nt, _math(nt, "MULTIPLY", noise.outputs["Fac"], 0.34), brick.outputs["Color"], (0.055, 0.044, 0.034))
    col = _add_base_and_eave_weathering(nt, col, geom.outputs["Position"], base_strength=0.46)
    col = _add_ao_grime(nt, col, strength=grime, dist=0.85)
    nt.links.new(col, bsdf.inputs["Base Color"])

    # Patchy matte/kiln-glazed roughness across bricks
    mr_r = nt.nodes.new("ShaderNodeMapRange")
    mr_r.inputs["From Min"].default_value = 0.20
    mr_r.inputs["From Max"].default_value = 0.85
    mr_r.inputs["To Min"].default_value = max(0.62, roughness - 0.14)
    mr_r.inputs["To Max"].default_value = min(0.96, roughness + 0.12)
    nt.links.new(noise.outputs["Fac"], mr_r.inputs["Value"])
    nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.30

    bh = _math(nt, "SUBTRACT", 1.0, brick.outputs["Fac"])
    bh = _math(nt, "ADD", _math(nt, "MULTIPLY", bh, 0.72), _math(nt, "MULTIPLY", fine.outputs["Fac"], 0.28))
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = max(bump_strength, 0.58)
    bump.inputs["Distance"].default_value = 0.036
    nt.links.new(bh, bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def stone_mat(
    name,
    tint=(0.56, 0.48, 0.36),
    roughness=0.82,
    bump_strength=0.26,
    meters=3.0,
    grime=0.42,
):
    """Weathered sandstone/limestone masonry with rich tone variation and AO crevice grime."""
    key = f"st_{name}"
    if key in _MAT_CACHE:
        try:
            _ = _MAT_CACHE[key].name
            return _MAT_CACHE[key]
        except ReferenceError:
            pass
    mat = _new_mat(key)
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.65
    noise.inputs["Detail"].default_value = 6.0
    nt.links.new(geom.outputs["Position"], noise.inputs["Vector"])

    dark = tuple(c * 0.72 for c in tint)
    light = tuple(min(1.0, c * 1.15) for c in tint)
    col = _mix_rgba(nt, noise.outputs["Fac"], dark, light)

    tex = _box_tex(nt, geom.outputs["Position"], "masonry", meters=meters, gain=1.65)
    if tex is not None:
        tcol, tbw = tex
        col = _mix_rgba(nt, 0.72, col, tcol, blend="MULTIPLY")
        bh = tbw
    else:
        bh = noise.outputs["Fac"]

    col = _add_base_and_eave_weathering(nt, col, geom.outputs["Position"], base_strength=0.38)
    col = _add_ao_grime(nt, col, strength=grime, dist=0.75)
    nt.links.new(col, bsdf.inputs["Base Color"])
    mr_r = nt.nodes.new("ShaderNodeMapRange")
    mr_r.inputs["From Min"].default_value = 0.20
    mr_r.inputs["From Max"].default_value = 0.85
    mr_r.inputs["To Min"].default_value = max(0.62, roughness - 0.14)
    mr_r.inputs["To Max"].default_value = min(0.95, roughness + 0.12)
    nt.links.new(noise.outputs["Fac"], mr_r.inputs["Value"])
    nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.30

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = max(bump_strength, 0.46)
    bump.inputs["Distance"].default_value = 0.032
    nt.links.new(bh, bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def plaster_mat(name, tint=(0.64, 0.54, 0.38), roughness=0.88, bump_strength=0.16, grime=0.40):
    """Weathered stucco / lime plaster with rain streaks and base grime."""
    key = f"pl_{name}"
    if key in _MAT_CACHE:
        try:
            _ = _MAT_CACHE[key].name
            return _MAT_CACHE[key]
        except ReferenceError:
            pass
    mat = _new_mat(key)
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 0.55
    n1.inputs["Detail"].default_value = 6.0
    n1.inputs["Roughness"].default_value = 0.68
    nt.links.new(geom.outputs["Position"], n1.inputs["Vector"])

    n2 = nt.nodes.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = 16.0
    n2.inputs["Detail"].default_value = 8.0
    nt.links.new(geom.outputs["Position"], n2.inputs["Vector"])

    col = _mix_rgba(nt, n1.outputs["Fac"], tuple(c * 0.76 for c in tint), tuple(min(1.0, c * 1.12) for c in tint))
    col = _add_base_and_eave_weathering(nt, col, geom.outputs["Position"], base_strength=0.32)
    col = _add_ao_grime(nt, col, strength=grime, dist=0.70)
    nt.links.new(col, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = 0.22

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = 0.018
    nt.links.new(n2.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def wood_mat(name, tint=(0.24, 0.14, 0.068), roughness=0.78, tex_name="timber", meters=2.2, bump_strength=0.25, grime=0.44):
    """Weathered structural timber, siding boards, sleepers, and decking."""
    key = f"wd_{name}"
    if key in _MAT_CACHE:
        try:
            _ = _MAT_CACHE[key].name
            return _MAT_CACHE[key]
        except ReferenceError:
            pass
    mat = _new_mat(key)
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 0.7
    n1.inputs["Detail"].default_value = 5.0
    nt.links.new(geom.outputs["Position"], n1.inputs["Vector"])

    col = _mix_rgba(nt, n1.outputs["Fac"], tuple(c * 0.74 for c in tint), tuple(min(1.0, c * 1.14) for c in tint))
    tex = _box_tex(nt, geom.outputs["Position"], tex_name, meters=meters, gain=2.2)
    if tex is not None:
        tcol, tbw = tex
        col = _mix_rgba(nt, 0.80, col, tcol, blend="MULTIPLY")
        bh = tbw
    else:
        bh = n1.outputs["Fac"]

    col = _add_ao_grime(nt, col, strength=grime, dist=0.68)
    nt.links.new(col, bsdf.inputs["Base Color"])
    mr_r = nt.nodes.new("ShaderNodeMapRange")
    mr_r.inputs["From Min"].default_value = 0.20
    mr_r.inputs["From Max"].default_value = 0.82
    mr_r.inputs["To Min"].default_value = max(0.58, roughness - 0.14)
    mr_r.inputs["To Max"].default_value = min(0.94, roughness + 0.14)
    nt.links.new(n1.outputs["Fac"], mr_r.inputs["Value"])
    nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.28

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = max(bump_strength, 0.42)
    bump.inputs["Distance"].default_value = 0.028
    nt.links.new(bh, bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def roof_tile_mat(
    name,
    col1=(0.042, 0.048, 0.056),
    col2=(0.095, 0.100, 0.108),
    tile_w=0.28,
    row_h=0.20,
    roughness=0.76,
    bump_strength=0.44,
    moss=(0.075, 0.115, 0.042),
    moss_amt=0.34,
):
    """True-meter UV roof tiles/slates: identical scale on main slopes & hip ends, with moss & staining."""
    key = f"rf_{name}"
    if key in _MAT_CACHE:
        try:
            _ = _MAT_CACHE[key].name
            return _MAT_CACHE[key]
        except ReferenceError:
            pass
    mat = _new_mat(key)
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]

    tc = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    # Metric UV: U runs along eave in meters, V runs up slope in meters!
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.5
    brick.offset_frequency = 2
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Mortar Size"].default_value = 0.012
    brick.inputs["Mortar Smooth"].default_value = 0.20
    brick.inputs["Bias"].default_value = 0.0
    brick.inputs["Brick Width"].default_value = tile_w
    brick.inputs["Row Height"].default_value = row_h
    brick.inputs["Color1"].default_value = (*col1, 1.0)
    brick.inputs["Color2"].default_value = (*col2, 1.0)
    brick.inputs["Mortar"].default_value = (*(c * 0.35 for c in col1), 1.0)
    nt.links.new(tc.outputs["UV"], brick.inputs["Vector"])

    # Broad patch stains & lichen/moss weathering
    n_stain = nt.nodes.new("ShaderNodeTexNoise")
    n_stain.inputs["Scale"].default_value = 0.42
    n_stain.inputs["Detail"].default_value = 7.0
    n_stain.inputs["Roughness"].default_value = 0.70
    nt.links.new(geom.outputs["Position"], n_stain.inputs["Vector"])

    n_moss = nt.nodes.new("ShaderNodeTexNoise")
    n_moss.inputs["Scale"].default_value = 1.25
    n_moss.inputs["Detail"].default_value = 8.0
    n_moss.inputs["Roughness"].default_value = 0.72
    nt.links.new(geom.outputs["Position"], n_moss.inputs["Vector"])

    # Dark soot/rain stain patches
    col = _mix_rgba(nt, _math(nt, "MULTIPLY", n_stain.outputs["Fac"], 0.38), brick.outputs["Color"], (0.025, 0.024, 0.022))

    # Subtle weathered moss/lichen patches
    mr_m = nt.nodes.new("ShaderNodeMapRange")
    mr_m.inputs["From Min"].default_value = 0.58
    mr_m.inputs["From Max"].default_value = 0.80
    mr_m.inputs["To Min"].default_value = 0.0
    mr_m.inputs["To Max"].default_value = moss_amt
    nt.links.new(n_moss.outputs["Fac"], mr_m.inputs["Value"])
    col = _mix_rgba(nt, mr_m.outputs["Result"], col, moss)

    col = _add_ao_grime(nt, col, strength=0.38, dist=0.75)
    nt.links.new(col, bsdf.inputs["Base Color"])

    # Patchy sunlit sheen vs weathered matte roughness across slates
    mr_r = nt.nodes.new("ShaderNodeMapRange")
    mr_r.inputs["From Min"].default_value = 0.22
    mr_r.inputs["From Max"].default_value = 0.80
    mr_r.inputs["To Min"].default_value = max(0.38, roughness - 0.24)
    mr_r.inputs["To Max"].default_value = min(0.95, roughness + 0.16)
    nt.links.new(n_stain.outputs["Fac"], mr_r.inputs["Value"])
    nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.44

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = max(bump_strength, 0.66)
    bump.inputs["Distance"].default_value = 0.042
    nt.links.new(_math(nt, "SUBTRACT", 1.0, brick.outputs["Fac"]), bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def metal_mat(name, tint=(0.10, 0.11, 0.12), roughness=0.44, metallic=0.80, tex_name="plate", bump_strength=0.14, grime=0.42):
    """Painted ironwork, galvanized steel, tarnished brass, rust, or gleaming rail steel."""
    key = f"mt_{name}"
    if key in _MAT_CACHE:
        try:
            _ = _MAT_CACHE[key].name
            return _MAT_CACHE[key]
        except ReferenceError:
            pass
    mat = _new_mat(key)
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 1.4
    noise.inputs["Detail"].default_value = 5.0
    nt.links.new(geom.outputs["Position"], noise.inputs["Vector"])

    col = _mix_rgba(nt, noise.outputs["Fac"], tuple(c * 0.78 for c in tint), tuple(min(1.0, c * 1.15) for c in tint))
    tex = _box_tex(nt, geom.outputs["Position"], tex_name, meters=2.8, gain=2.1) if tex_name else None
    if tex is not None:
        tcol, tbw = tex
        col = _mix_rgba(nt, 0.58, col, tcol, blend="MULTIPLY")
        bh = tbw
    else:
        bh = noise.outputs["Fac"]

    col = _add_ao_grime(nt, col, strength=grime, dist=0.6)
    nt.links.new(col, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Specular IOR Level"].default_value = 0.48

    if bump_strength > 0.0:
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = bump_strength
        bump.inputs["Distance"].default_value = 0.015
        nt.links.new(bh, bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def corrugated_metal_mat(name, tint=(0.34, 0.35, 0.36), roughness=0.50, metallic=0.70, wave_scale=10.0):
    """Corrugated galvanized iron siding & grain silos using metric UV vertical ribs."""
    key = f"cm_{name}"
    if key in _MAT_CACHE:
        try:
            _ = _MAT_CACHE[key].name
            return _MAT_CACHE[key]
        except ReferenceError:
            pass
    mat = _new_mat(key)
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.inputs["Scale"].default_value = wave_scale
    nt.links.new(tc.outputs["UV"], wave.inputs["Vector"])

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.7
    noise.inputs["Detail"].default_value = 6.0
    nt.links.new(geom.outputs["Position"], noise.inputs["Vector"])

    col = _mix_rgba(nt, noise.outputs["Fac"], tuple(c * 0.70 for c in tint), tuple(min(1.0, c * 1.15) for c in tint))
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.56
    mr.inputs["From Max"].default_value = 0.80
    mr.inputs["To Min"].default_value = 0.0
    mr.inputs["To Max"].default_value = 0.42
    nt.links.new(noise.outputs["Fac"], mr.inputs["Value"])
    col = _mix_rgba(nt, mr.outputs["Result"], col, (0.24, 0.085, 0.032))
    col = _add_ao_grime(nt, col, strength=0.40, dist=0.75)
    nt.links.new(col, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.50
    bump.inputs["Distance"].default_value = 0.03
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def glass_mat(name="arch_glass", tint=(0.008, 0.013, 0.020), rough=0.035, canopy=False, warm_emit=0.0):
    """Dark interior reflective window glass with subtle vintage glass ripple & optional warm room lamp."""
    key = f"gl_{name}"
    if key in _MAT_CACHE:
        try:
            _ = _MAT_CACHE[key].name
            return _MAT_CACHE[key]
        except ReferenceError:
            pass
    mat = _new_mat(key)
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    if canopy:
        bsdf.inputs["Base Color"].default_value = (0.64, 0.74, 0.76, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.14
        bsdf.inputs["Alpha"].default_value = 0.44
        bsdf.inputs["Specular IOR Level"].default_value = 0.90
        bsdf.inputs["Coat Weight"].default_value = 0.8
    else:
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 2.4
        n.inputs["Detail"].default_value = 3.0
        nt.links.new(geom.outputs["Position"], n.inputs["Vector"])

        bsdf.inputs["Base Color"].default_value = (*tint, 1.0)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = 0.12
        bsdf.inputs["Specular IOR Level"].default_value = 1.0
        bsdf.inputs["Coat Weight"].default_value = 1.0
        bsdf.inputs["Coat Roughness"].default_value = 0.025
        if warm_emit > 0.0:
            bsdf.inputs["Emission Color"].default_value = (0.95, 0.62, 0.24, 1.0)
            bsdf.inputs["Emission Strength"].default_value = warm_emit

        # Subtle vintage 1890s cylinder-glass wave so sky reflections break up organically
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.024
        bump.inputs["Distance"].default_value = 0.015
        nt.links.new(n.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def ground_dress_mat(
    name="gravel_skirt",
    col_a=(0.28, 0.24, 0.19),
    col_b=(0.15, 0.13, 0.095),
    scale=14.0,
    noise_edge=0.26,
    oil_center_n=None,
):
    """Feathered transparent ground dressing (gravel, oil-stained ballast, dusty earth)."""
    key = f"gd_{name}"
    if key in _MAT_CACHE:
        try:
            _ = _MAT_CACHE[key].name
            return _MAT_CACHE[key]
        except ReferenceError:
            pass
    mat = _new_mat(key)
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = scale
    nt.links.new(geom.outputs["Position"], vor.inputs["Vector"])

    n_med = nt.nodes.new("ShaderNodeTexNoise")
    n_med.inputs["Scale"].default_value = 1.5
    n_med.inputs["Detail"].default_value = 7.0
    n_med.inputs["Roughness"].default_value = 0.72
    nt.links.new(geom.outputs["Position"], n_med.inputs["Vector"])

    n_edge = nt.nodes.new("ShaderNodeTexNoise")
    n_edge.inputs["Scale"].default_value = 0.9
    n_edge.inputs["Detail"].default_value = 5.0
    nt.links.new(geom.outputs["Position"], n_edge.inputs["Vector"])

    col = _mix_rgba(nt, n_med.outputs["Fac"], col_b, col_a)
    col = _mix_rgba(nt, _math(nt, "MULTIPLY", vor.outputs["Distance"], 0.45), col, tuple(c * 0.58 for c in col_b))

    # Optional locomotive oil/grease centerline stain between the rails
    if oil_center_n is not None:
        dot_n = nt.nodes.new("ShaderNodeVectorMath")
        dot_n.operation = "DOT_PRODUCT"
        dot_n.inputs[1].default_value = (EN.x, EN.y, 0.0)
        nt.links.new(geom.outputs["Position"], dot_n.inputs[0])
        diff = _math(nt, "SUBTRACT", dot_n.outputs["Value"], oil_center_n, clamp=False)
        abs_d = nt.nodes.new("ShaderNodeMath")
        abs_d.operation = "ABSOLUTE"
        nt.links.new(diff, abs_d.inputs[0])
        mr_oil = nt.nodes.new("ShaderNodeMapRange")
        mr_oil.inputs["From Min"].default_value = 0.15
        mr_oil.inputs["From Max"].default_value = 0.68
        mr_oil.inputs["To Min"].default_value = 0.62
        mr_oil.inputs["To Max"].default_value = 0.0
        nt.links.new(abs_d.outputs[0], mr_oil.inputs["Value"])
        oil_fac = _math(nt, "MULTIPLY", mr_oil.outputs["Result"], _math(nt, "ADD", 0.55, _math(nt, "MULTIPLY", n_med.outputs["Fac"], 0.55)))
        col = _mix_rgba(nt, oil_fac, col, (0.032, 0.026, 0.020))

    nt.links.new(col, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.93
    bsdf.inputs["Specular IOR Level"].default_value = 0.18

    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "EdgeMask"
    edge_jitter = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", n_edge.outputs["Fac"], 0.45, clamp=False), noise_edge, clamp=False)
    alpha = _math(nt, "ADD", attr.outputs["Fac"], edge_jitter, clamp=True)
    mr0 = nt.nodes.new("ShaderNodeMapRange")
    mr0.inputs["From Min"].default_value = 0.01
    mr0.inputs["From Max"].default_value = 0.22
    nt.links.new(attr.outputs["Fac"], mr0.inputs["Value"])
    alpha_clean = _math(nt, "MULTIPLY", alpha, mr0.outputs["Result"], clamp=True)
    nt.links.new(alpha_clean, bsdf.inputs["Alpha"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.50
    bump.inputs["Distance"].default_value = 0.04
    nt.links.new(vor.outputs["Distance"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def foliage_mat(name, col1=(0.065, 0.15, 0.032), col2=(0.15, 0.26, 0.055)):
    """Rich natural sunlit foliage with subsurface scattering & irregular micro-variation."""
    key = f"fl_{name}"
    if key in _MAT_CACHE:
        try:
            _ = _MAT_CACHE[key].name
            return _MAT_CACHE[key]
        except ReferenceError:
            pass
    mat = _new_mat(key)
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 5.5
    n.inputs["Detail"].default_value = 6.0
    nt.links.new(geom.outputs["Position"], n.inputs["Vector"])
    col = _mix_rgba(nt, n.outputs["Fac"], col1, col2)
    col = _add_ao_grime(nt, col, strength=0.42, dist=0.55, dirt_col=(0.02, 0.035, 0.012))
    nt.links.new(col, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.62
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.18
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.28
    bump.inputs["Distance"].default_value = 0.02
    nt.links.new(n.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def awning_stripe_mat(name, col_a=(0.42, 0.055, 0.042), col_b=(0.76, 0.70, 0.56), scale=2.2):
    """Crisp UV-aligned striped canvas awning material (stripes always run straight down awning slope!)."""
    key = f"aw_{name}"
    if key in _MAT_CACHE:
        try:
            _ = _MAT_CACHE[key].name
            return _MAT_CACHE[key]
        except ReferenceError:
            pass
    mat = _new_mat(key)
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.inputs["Scale"].default_value = scale
    nt.links.new(tc.outputs["UV"], wave.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.45
    mr.inputs["From Max"].default_value = 0.55
    nt.links.new(wave.outputs["Fac"], mr.inputs["Value"])
    col = _mix_rgba(nt, mr.outputs["Result"], col_a, col_b)
    col = _add_ao_grime(nt, col, strength=0.30, dist=0.45)
    nt.links.new(col, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.88
    bsdf.inputs["Specular IOR Level"].default_value = 0.14
    return mat


def sign_mat(name, text="", bg=(38, 46, 38), fg=(236, 220, 178), border=(190, 165, 110), size=(512, 128)):
    """Load pre-generated painted vintage signboard PNG into a Cycles material."""
    key = f"sg_{name}"
    if key in _MAT_CACHE:
        try:
            _ = _MAT_CACHE[key].name
            return _MAT_CACHE[key]
        except ReferenceError:
            pass
    png_path = SIGNS_DIR / f"{name}.png"
    mat = _new_mat(key)
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    img = _load_img(png_path)
    if img is not None:
        ti = nt.nodes.new("ShaderNodeTexImage")
        ti.image = img
        nt.links.new(ti.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (*srgb_to_lin(*bg), 1.0)
    bsdf.inputs["Roughness"].default_value = 0.65
    return mat


def clock_face_mat(name="clock_face"):
    """Load pre-generated round Victorian clock face PNG."""
    key = f"clk_{name}"
    if key in _MAT_CACHE:
        try:
            _ = _MAT_CACHE[key].name
            return _MAT_CACHE[key]
        except ReferenceError:
            pass
    png_path = SIGNS_DIR / f"{name}.png"
    mat = _new_mat(key)
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    img = _load_img(png_path)
    if img is not None:
        ti = nt.nodes.new("ShaderNodeTexImage")
        ti.image = img
        nt.links.new(ti.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (0.82, 0.76, 0.60, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.30
    return mat


def common_palette():
    """Richer, deeper, non-pastel photographic architectural materials."""
    return {
        "brick_red": brick_mat("red", (0.31, 0.072, 0.036), (0.13, 0.034, 0.020), (0.36, 0.32, 0.26)),
        "brick_dark": brick_mat("dark", (0.21, 0.054, 0.030), (0.095, 0.028, 0.018), (0.30, 0.27, 0.22)),
        "brick_warm": brick_mat("warm", (0.38, 0.120, 0.052), (0.18, 0.056, 0.028), (0.42, 0.37, 0.29)),
        "stone_cream": stone_mat("cream", (0.50, 0.43, 0.32), roughness=0.82),
        "stone_grey": stone_mat("grey", (0.32, 0.31, 0.28), roughness=0.86),
        "stone_coping": stone_mat("coping", (0.44, 0.40, 0.33), roughness=0.82),
        "stone_coping_b": stone_mat("coping_b", (0.34, 0.32, 0.28), roughness=0.86),
        "stone_coping_c": stone_mat("coping_c", (0.50, 0.44, 0.35), roughness=0.80),
        "plaster_cream": plaster_mat("cream", (0.58, 0.53, 0.42)),
        "plaster_ochre": plaster_mat("ochre", (0.56, 0.36, 0.17)),
        "plaster_tudor": plaster_mat("tudor", (0.62, 0.50, 0.33)),
        "plaster_jp": plaster_mat("jp", (0.66, 0.61, 0.49)),
        "curtain": plaster_mat("curtain", (0.65, 0.58, 0.45), roughness=0.92, bump_strength=0.04, grime=0.2),
        "wood_oak": wood_mat("oak", (0.22, 0.125, 0.055), tex_name="timber"),
        "wood_dark": wood_mat("dark", (0.075, 0.045, 0.026), tex_name="timber"),
        "wood_plank": wood_mat("plank", (0.30, 0.21, 0.125), tex_name="boards"),
        "wood_weathered": wood_mat("weathered", (0.23, 0.18, 0.125), tex_name="timber"),
        "wood_sleeper": wood_mat("sleeper", (0.085, 0.062, 0.042), roughness=0.88, tex_name="timber", meters=1.4),
        "wood_clap_cream": wood_mat("clap_cream", (0.54, 0.49, 0.39), roughness=0.76, tex_name="boards", meters=2.0),
        "wood_clap_sage": wood_mat("clap_sage", (0.23, 0.30, 0.22), roughness=0.76, tex_name="boards", meters=2.0),
        "wood_clap_tan": wood_mat("clap_tan", (0.40, 0.27, 0.14), roughness=0.78, tex_name="boards", meters=2.0),
        "roof_slate": roof_tile_mat("slate", (0.036, 0.042, 0.052), (0.105, 0.104, 0.112), tile_w=0.28, row_h=0.21, roughness=0.72, bump_strength=0.68, moss_amt=0.38),
        "roof_teal": roof_tile_mat("teal", (0.055, 0.165, 0.165), (0.095, 0.225, 0.215), tile_w=0.32, row_h=0.24, roughness=0.68, moss_amt=0.24),
        "roof_terra": roof_tile_mat("terra", (0.36, 0.10, 0.038), (0.24, 0.065, 0.026), tile_w=0.18, row_h=0.22, roughness=0.76, bump_strength=0.52, moss_amt=0.26),
        "roof_shingle": roof_tile_mat("shingle", (0.085, 0.052, 0.032), (0.14, 0.085, 0.048), tile_w=0.22, row_h=0.18, roughness=0.82, moss_amt=0.38),
        "roof_kawara": roof_tile_mat("kawara", (0.045, 0.049, 0.056), (0.082, 0.088, 0.096), tile_w=0.20, row_h=0.20, roughness=0.70, bump_strength=0.48, moss_amt=0.22),
        "ridge_grey": metal_mat("ridge_grey", (0.20, 0.21, 0.22), roughness=0.62, metallic=0.28, tex_name="soot"),
        "ridge_white": plaster_mat("ridge_white", (0.68, 0.66, 0.60), roughness=0.80),
        "iron_dark": metal_mat("iron_dark", (0.042, 0.048, 0.052), roughness=0.48, metallic=0.78, tex_name="plate"),
        "iron_green": metal_mat("iron_green", (0.048, 0.125, 0.095), roughness=0.56, metallic=0.30, tex_name="plate"),
        "iron_blue": metal_mat("iron_blue", (0.068, 0.135, 0.205), roughness=0.58, metallic=0.22, tex_name="plate"),
        "iron_rust": metal_mat("iron_rust", (0.18, 0.072, 0.032), roughness=0.80, metallic=0.48, tex_name="soot"),
        "rail_steel": metal_mat("rail_steel", (0.56, 0.58, 0.62), roughness=0.22, metallic=0.95, tex_name="plate", bump_strength=0.04, grime=0.16),
        "galv_zinc": metal_mat("galv_zinc", (0.48, 0.50, 0.52), roughness=0.38, metallic=0.82, tex_name="plate", bump_strength=0.08),
        "brass": metal_mat("brass", (0.72, 0.49, 0.14), roughness=0.28, metallic=0.90, tex_name="plate", bump_strength=0.05),
        "galv_corrug": corrugated_metal_mat("galv", (0.36, 0.37, 0.38)),
        "tank_steel": metal_mat("tank_steel", (0.28, 0.30, 0.31), roughness=0.54, metallic=0.68, tex_name="plate", bump_strength=0.18),
        "glass": glass_mat("window"),
        "glass_warm": glass_mat("window_warm", tint=(0.014, 0.011, 0.008), rough=0.035, warm_emit=0.10),
        "canopy_glass": glass_mat("canopy", canopy=True),
        "clock": clock_face_mat(),
        "gravel": ground_dress_mat("gravel", (0.30, 0.26, 0.21), (0.17, 0.15, 0.115), scale=16.0),
        "ballast1": ground_dress_mat("ballast1", (0.28, 0.25, 0.20), (0.15, 0.135, 0.105), scale=22.0, noise_edge=0.30, oil_center_n=TRACK1_N),
        "ballast2": ground_dress_mat("ballast2", (0.28, 0.25, 0.20), (0.15, 0.135, 0.105), scale=22.0, noise_edge=0.30, oil_center_n=TRACK2_N),
        "earth": ground_dress_mat("earth", (0.26, 0.20, 0.125), (0.14, 0.105, 0.068), scale=10.0, noise_edge=0.32),
        "road_dirt": ground_dress_mat("road_dirt", (0.36, 0.28, 0.185), (0.20, 0.15, 0.095), scale=9.0, noise_edge=0.34),
        "foliage": foliage_mat("foliage", (0.065, 0.145, 0.032), (0.145, 0.255, 0.055)),
        "foliage_dark": foliage_mat("foliage_dark", (0.038, 0.095, 0.022), (0.095, 0.175, 0.038)),
        "grass_tuft": foliage_mat("grass_tuft", (0.12, 0.17, 0.048), (0.24, 0.25, 0.085)),
        "hedge": foliage_mat("hedge", (0.055, 0.135, 0.032), (0.11, 0.21, 0.052)),
        "flower_red": plaster_mat("flower_red", (0.58, 0.075, 0.060), roughness=0.72, grime=0.15),
        "flower_gold": plaster_mat("flower_gold", (0.76, 0.52, 0.055), roughness=0.72, grime=0.15),
        "flower_blue": plaster_mat("flower_blue", (0.12, 0.22, 0.62), roughness=0.72, grime=0.15),
        "flower_white": plaster_mat("flower_white", (0.82, 0.80, 0.72), roughness=0.75, grime=0.15),
        "awning_red": awning_stripe_mat("red", (0.44, 0.055, 0.042), (0.82, 0.76, 0.62), scale=0.75),
        "awning_green": awning_stripe_mat("green", (0.065, 0.22, 0.125), (0.82, 0.78, 0.65), scale=0.75),
        "poster_a": sign_mat("poster_a"),
        "poster_b": sign_mat("poster_b"),
    }
