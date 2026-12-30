"""Additional parametric 3D vehicle builders: special/streamlined steam, diesels, electrics, and all wagons."""

import math
import random
import bmesh
from mathutils import Matrix, Euler

from parts import (
    GAUGE_HALF,
    _new_obj,
    _bm_box,
    add_box,
    add_cylinder,
    add_ring,
    add_lathe,
    add_extruded_profile_y,
    add_rivet_ring,
    add_leaf_spring,
    add_truss_rods,
    add_brake_wheel,
    add_spoked_wheel_pair,
    add_solid_wheel_pair,
    add_bogie,
    add_coupler,
    add_cowcatcher,
    add_chimney,
    add_dome,
    add_bell,
    add_headlamp,
    add_steam_cylinders_and_rods,
    add_steam_cab,
    add_heaped_load,
)


def add_pantograph(parent, name, y_pos, z_base, mat_metal, mat_insul, height=1.25, style="diamond"):
    """Detailed 3D roof pantograph on ceramic insulators with upper contact shoe."""
    # Insulator base frame
    for ix in (-0.52, 0.52):
        for iy in (-0.38, 0.38):
            add_cylinder(parent, f"{name}_ins_{ix:.1f}_{iy:.1f}", 0.08, 0.10, 0.14, (ix, y_pos + iy, z_base + 0.07), mat_insul, axis="Z", segs=10, bevel=0.01)
    add_box(parent, f"{name}_base", (1.10, 0.82, 0.06), (0, y_pos, z_base + 0.16), mat_metal, bevel=0.01)

    z0 = z_base + 0.18
    z_mid = z0 + height * 0.48
    z_top = z0 + height
    if style == "single":
        # Modern Z-shaped single-arm pantograph
        arm_l = math.hypot(0.65, height * 0.50)
        ang = math.atan2(0.65, height * 0.50)
        add_box(parent, f"{name}_arm1", (0.09, 0.07, arm_l), (0, y_pos - 0.15, (z0 + z_mid) * 0.5), mat_metal, bevel=0.01, rot=(ang, 0, 0))
        add_box(parent, f"{name}_arm2", (0.07, 0.06, arm_l), (0, y_pos - 0.15, (z_mid + z_top) * 0.5), mat_metal, bevel=0.01, rot=(-ang, 0, 0))
    else:
        # Classic diamond pantograph (4 lower arms + 4 upper arms)
        span = 0.68
        arm_l = math.hypot(span, height * 0.50)
        ang = math.atan2(span, height * 0.50)
        for side in (-1, 1):
            sx = side * 0.46
            for end in (-1, 1):
                add_box(parent, f"{name}_lo_{side}_{end}", (0.045, 0.045, arm_l), (sx, y_pos + end * span * 0.5, (z0 + z_mid) * 0.5), mat_metal, bevel=0.005, rot=(-end * ang, 0, 0))
                add_box(parent, f"{name}_hi_{side}_{end}", (0.04, 0.04, arm_l), (sx * 0.85, y_pos + end * span * 0.5, (z_mid + z_top) * 0.5), mat_metal, bevel=0.005, rot=(end * ang, 0, 0))
        add_cylinder(parent, f"{name}_midbar", 0.03, 0.03, 0.96, (0, y_pos, z_mid), mat_metal, axis="X", segs=8, bevel=0.0)
    # Top contact pan / double collector strips
    add_box(parent, f"{name}_shoe1", (1.35, 0.09, 0.045), (0, y_pos - 0.10, z_top), mat_metal, bevel=0.008)
    add_box(parent, f"{name}_shoe2", (1.35, 0.09, 0.045), (0, y_pos + 0.10, z_top), mat_metal, bevel=0.008)


# ---------------------------------------------------------------------------
# Special Early & Streamlined Steam Locomotives
# ---------------------------------------------------------------------------

def build_rocket(parent, spec, pal):
    """High-detail 4.0x Stephenson Rocket (1829): riveted yellow boiler, brass bands, chimney stay-rods, slanted cylinders, leaf springs & spoked wooden-felloe wheels."""
    L = spec["length"]
    mat_y = spec["mat_boiler"]
    mat_iron = pal["smokebox"]
    mat_brass = pal["brass"]
    mat_copper = pal["copper"]
    mat_steel = pal["steel"]
    mat_ch = pal["chassis"]
    mat_wood = pal["wood_dark"]

    # Riveted wrought-iron bar frame + wooden planked footplate + rear coupling hook
    for side in (-1, 1):
        add_box(parent, f"sbar_{side}", (0.12, L * 0.92, 0.22), (side * 0.84, 0, 0.84), mat_ch, bevel=0.015)
    add_box(parent, "cross_f", (1.80, 0.18, 0.24), (0, L * 0.44, 0.84), mat_ch, bevel=0.02)
    add_box(parent, "cross_b", (1.80, 0.18, 0.24), (0, -L * 0.44, 0.84), mat_ch, bevel=0.02)
    add_box(parent, "footplate", (1.64, L * 0.34, 0.10), (0, -L * 0.34, 0.94), mat_wood, bevel=0.01)
    add_coupler(parent, "rear_c", -L * 0.44, mat_ch, facing=-1, european=True)

    # Large 14-spoke yellow front driving wheels + smaller 10-spoke rear wheels + leaf springs
    y_drv = L * 0.20
    y_rear = -L * 0.28
    add_spoked_wheel_pair(parent, "drv", y_drv, 0.80, mat_y, mat_steel, mat_steel, spokes=14, counterweight=False)
    add_spoked_wheel_pair(parent, "rear", y_rear, 0.45, mat_y, mat_steel, mat_steel, spokes=10, counterweight=False)
    for side in (-1, 1):
        add_leaf_spring(parent, f"spr_f_{side}", side * (GAUGE_HALF + 0.14), y_drv, 1.06, 0.82, mat_ch)
        add_leaf_spring(parent, f"spr_r_{side}", side * (GAUGE_HALF + 0.14), y_rear, 0.78, 0.64, mat_ch)

    # Yellow horizontal riveted boiler + brass barrel bands + 3D rivet rings + dome/safety valve
    b_y = L * 0.05
    b_len = L * 0.50
    b_z = 1.58
    add_cylinder(parent, "boiler", 0.56, 0.56, b_len, (0, b_y, b_z), mat_y, axis="Y", segs=28, bevel=0.02)
    for by in (b_y - b_len * 0.36, b_y, b_y + b_len * 0.36):
        add_cylinder(parent, f"band_{by:.2f}", 0.585, 0.585, 0.065, (0, by, b_z), mat_brass, axis="Y", segs=28, bevel=0.01)
    add_rivet_ring(parent, "briv_f", b_y + b_len * 0.46, b_z, 0.57, mat_y, count=18, r_rivet=0.020)
    add_rivet_ring(parent, "briv_b", b_y - b_len * 0.46, b_z, 0.57, mat_y, count=18, r_rivet=0.020)
    # Front circular smokebox baseplate
    add_cylinder(parent, "sb_end", 0.54, 0.54, 0.10, (0, b_y + b_len * 0.52, b_z), mat_iron, axis="Y", segs=24, bevel=0.015)

    # Rear upright riveted copper-and-iron firebox + brass safety valve pillar + water gauge + open firehole
    fb_y = -L * 0.29
    add_box(parent, "firebox", (1.16, 0.94, 1.44), (0, fb_y, 1.56), mat_iron, bevel=0.04)
    add_box(parent, "fb_top", (1.22, 1.00, 0.12), (0, fb_y, 2.28), mat_brass, bevel=0.02)
    add_box(parent, "fb_door", (0.46, 0.08, 0.38), (0, fb_y - 0.48, 1.38), mat_ch, bevel=0.015)
    add_cylinder(parent, "svalve_col", 0.11, 0.09, 0.72, (0, fb_y + 0.12, 2.66), mat_brass, axis="Z", segs=14, bevel=0.015)
    # Copper feedwater pipes connecting firebox sides to boiler
    for side in (-1, 1):
        add_cylinder(parent, f"fpipe_{side}", 0.048, 0.048, 0.85, (side * 0.62, fb_y + 0.42, 1.88), mat_copper, axis="Y", segs=10, bevel=0.0)

    # Tall black chimney with flared brass crown + exact point-to-point twin diagonal iron stay-rods!
    ch_y = b_y + b_len * 0.46
    add_chimney(parent, "chimney", ch_y, 2.02, mat_iron, mat_brass, style="tall_early", height=2.25)

    def _add_strut(name, p0, p1, radius, mat):
        from mathutils import Vector
        v0, v1 = Vector(p0), Vector(p1)
        diff = v1 - v0
        length = diff.length
        if length < 1e-4:
            return
        mid = (v0 + v1) * 0.5
        bm_st = bmesh.new()
        ret = bmesh.ops.create_cone(bm_st, cap_ends=True, cap_tris=False, segments=10, radius1=radius, radius2=radius, depth=length)
        rot_q = Vector((0, 0, 1)).rotation_difference(diff.normalized())
        bmesh.ops.transform(bm_st, matrix=Matrix.Translation(mid) @ rot_q.to_matrix().to_4x4(), verts=ret["verts"])
        _new_obj(name, bm_st, mat, parent, smooth=True)

    for side in (-1, 1):
        # Diagonal stay-rod from chimney upper collar straight down onto boiler flank
        _add_strut(f"cbrace_{side}", (side * 0.17, ch_y, 3.65), (side * 0.48, b_y + 0.08, b_z + 0.44), 0.024, mat_ch)

    # Iconic slanted external brass steam cylinders + slidebars + connecting rods aligned point-to-point to front crankpins!
    for side in (-1, 1):
        cx = side * 0.88
        rod_x = side * (GAUGE_HALF + 0.17)
        p_cyl_top = (cx, fb_y + 0.02, 2.05)
        p_cyl_bot = (cx, fb_y + 0.62, 1.50)
        p_pin = (rod_x, y_drv, 0.56)
        # Slanted brass cylinder barrel & caps pointing straight toward front driving wheel crankpin
        _add_strut(f"cyl_{side}", p_cyl_top, p_cyl_bot, 0.175, mat_brass)
        _add_strut(f"cylcap_{side}", p_cyl_top, (cx, fb_y + 0.08, 2.00), 0.195, mat_copper)
        # Piston rod + slidebar + steel connecting rod from cylinder lower end straight to front wheel crankpin!
        _add_strut(f"rod_{side}", p_cyl_bot, p_pin, 0.045, mat_steel)
        add_cylinder(parent, f"cpin_{side}", 0.068, 0.068, 0.16, (rod_x, y_drv, 0.56), mat_brass, axis="X", segs=12, bevel=0.01)


def build_john_bull(parent, spec, pal):
    """John Bull (1831, `sbul_`): open rear footplate (NO cab!), dark green riveted boiler, tall domed firebox, tall chimney, famous 2-wheel wooden cowcatcher pilot frame!"""
    L = spec["length"]
    half_L = L * 0.5
    mat_b = spec["mat_boiler"]
    mat_iron = pal["smokebox"]
    mat_brass = pal["brass"]
    mat_steel = pal["steel"]
    mat_ch = pal["chassis"]
    mat_wood = pal["wood_dark"]

    # Main iron frame + famous forward-projecting wooden cowcatcher guide frame!
    y_back = -half_L + 0.25
    y_front = half_L - 1.55
    add_box(parent, "frame", (1.76, y_front - y_back, 0.28), (0, (y_front + y_back) * 0.5, 0.88), mat_ch, bevel=0.02)
    add_box(parent, "footplate", (1.72, 1.35, 0.12), (0, y_back + 0.65, 0.98), mat_wood, bevel=0.015)
    add_coupler(parent, "c_back", y_back - 0.02, mat_ch, facing=-1, european=False)

    # Open footplate iron handrails (NO enclosed American cab!)
    for side in (-1, 1):
        add_cylinder(parent, f"frail_{side}", 0.025, 0.025, 1.25, (side * 0.84, y_back + 0.65, 1.82), mat_ch, axis="Y", segs=8, bevel=0.0)
        add_cylinder(parent, f"fpost_{side}", 0.025, 0.025, 0.86, (side * 0.84, y_back + 0.08, 1.40), mat_ch, axis="Z", segs=8, bevel=0.0)

    # Famous John Bull extended wooden pilot truck with 2 small front spoked guide wheels & angled wooden slats!
    y_pilot_tip = half_L - 0.12
    for side in (-1, 1):
        add_box(parent, f"pbeam_{side}", (0.14, y_pilot_tip - y_front + 0.3, 0.18), (side * 0.78, (y_front + y_pilot_tip) * 0.5, 0.58), mat_wood, bevel=0.015)
    add_spoked_wheel_pair(parent, "pguide", y_front + 0.72, 0.36, mat_b, mat_steel, mat_steel, spokes=8, counterweight=False, width=0.12)
    bm_p = bmesh.new()
    for k in range(-4, 5):
        _bm_box(bm_p, (0.055, 0.55, 0.07), (k * 0.19, y_pilot_tip - 0.25, 0.34), rot=(-0.42, 0, 0))
    _bm_box(bm_p, (1.76, 0.12, 0.14), (0, y_pilot_tip - 0.06, 0.22))
    _new_obj("pilot_slats", bm_p, mat_wood, parent, smooth=False)

    # Four coupled spoked green driving wheels + outside rods + leaf springs
    y_d1 = y_front - 0.72
    y_d2 = y_back + 1.55
    for i, yy in enumerate((y_d1, y_d2)):
        add_spoked_wheel_pair(parent, f"drv_{i}", yy, 0.66, mat_b, mat_steel, mat_steel, spokes=12, counterweight=True)
        for side in (-1, 1):
            add_leaf_spring(parent, f"spr_{i}_{side}", side * (GAUGE_HALF + 0.12), yy, 1.02, 0.78, mat_ch)
    for side in (-1, 1):
        add_box(parent, f"crod_{side}", (0.06, abs(y_d1 - y_d2) + 0.22, 0.11), (side * (GAUGE_HALF + 0.16), (y_d1 + y_d2) * 0.5, 0.42), mat_steel, bevel=0.01)

    # Dark green riveted boiler + tall conical brass-topped haystack firebox dome at rear!
    y_fb = y_back + 1.50
    y_sb = y_front - 0.45
    b_len = max(1.6, y_sb - y_fb - 0.3)
    b_z = 1.62
    add_cylinder(parent, "boiler", 0.58, 0.58, b_len, (0, (y_fb + y_sb) * 0.5, b_z), mat_b, axis="Y", segs=28, bevel=0.02)
    for k in (0.25, 0.50, 0.75):
        by = y_fb + k * b_len
        add_cylinder(parent, f"bb_{k:.2f}", 0.605, 0.605, 0.065, (0, by, b_z), mat_brass, axis="Y", segs=28, bevel=0.01)
    add_cylinder(parent, "smokebox", 0.60, 0.60, 0.92, (0, y_sb, b_z), mat_iron, axis="Y", segs=28, bevel=0.02)
    add_rivet_ring(parent, "sriv", y_sb + 0.40, b_z, 0.61, mat_iron, count=20, r_rivet=0.022)
    add_chimney(parent, "chimney", y_sb + 0.06, b_z + 0.52, mat_iron, mat_brass, style="tall_early", height=1.85)
    # Tall iconic haystack firebox dome + brass safety column!
    add_box(parent, "firebox", (1.28, 1.15, 1.32), (0, y_fb - 0.25, 1.48), mat_b, bevel=0.06)
    add_dome(parent, "haystack_dome", y_fb - 0.25, 2.08, mat_brass, mat_brass, radius=0.58, height=1.12, style="fluted")
    add_bell(parent, "bell", (y_fb + y_sb) * 0.5 + 0.3, b_z + 0.58, mat_brass, mat_ch)


def build_trevithick(parent, spec, pal):
    """Trevithick-1 (1804): red wooden frame, iron boiler, huge spoked flywheel, tall stack."""
    L = spec["length"]
    mat_red = spec["mat_cab"]
    mat_iron = pal["smokebox"]
    mat_brass = pal["brass"]
    mat_steel = pal["steel"]

    add_box(parent, "frame", (1.85, L * 0.92, 0.24), (0, 0, 0.78), mat_red, bevel=0.02)
    for i, yy in enumerate((-L * 0.28, L * 0.28)):
        add_spoked_wheel_pair(parent, f"w{i}", yy, 0.62, mat_red, mat_steel, mat_steel, spokes=10, counterweight=False)
    add_cylinder(parent, "boiler", 0.58, 0.58, L * 0.72, (0, 0, 1.48), mat_iron, axis="Y", segs=24, bevel=0.02)
    for by in (-L * 0.22, 0.0, L * 0.22):
        add_cylinder(parent, f"band_{by:.2f}", 0.605, 0.605, 0.06, (0, by, 1.48), mat_brass, axis="Y", segs=24, bevel=0.01)
    # Huge iconic spoked side flywheel on right side
    add_ring(parent, "flywheel_rim", 1.18, 1.04, 0.14, (0.98, 0.0, 1.52), mat_iron, axis="X", segs=28)
    for k in range(6):
        ang = k * math.pi / 3.0
        add_box(parent, f"fw_sp_{k}", (0.09, 2.08, 0.08), (0.98, 0.0, 1.52), mat_iron, bevel=0.01, rot=(ang, 0, 0))
    add_chimney(parent, "chimney", L * 0.30, 1.95, mat_iron, mat_brass, style="tall_early", height=2.15)


def build_dewitt(parent, spec, pal):
    """Dewitt Clinton (1831): yellow/black boiler with tall rear dome, tall chimney, open footplate."""
    L = spec["length"]
    mat_y = spec["mat_boiler"]
    mat_iron = pal["smokebox"]
    mat_brass = pal["brass"]
    mat_steel = pal["steel"]
    mat_ch = pal["chassis"]

    add_box(parent, "frame", (1.76, L * 0.90, 0.24), (0, 0, 0.80), mat_ch, bevel=0.02)
    for i, yy in enumerate((-L * 0.25, L * 0.26)):
        add_spoked_wheel_pair(parent, f"w{i}", yy, 0.66, mat_y, mat_steel, mat_steel, spokes=12, counterweight=False)
    add_cylinder(parent, "boiler", 0.52, 0.52, L * 0.56, (0, L * 0.08, 1.52), mat_iron, axis="Y", segs=24, bevel=0.02)
    add_dome(parent, "upright_dome", -L * 0.24, 1.05, mat_y, mat_brass, radius=0.62, height=1.55, style="fluted")
    add_chimney(parent, "chimney", L * 0.30, 1.95, mat_iron, mat_brass, style="tall_early", height=2.05)
    for side in (-1, 1):
        add_box(parent, f"rod_{side}", (0.05, L * 0.56, 0.09), (side * 0.86, 0, 0.62), mat_steel, bevel=0.01)


def build_barrel_tender(parent, spec, pal):
    """Tiny early flatbed tender carrying a water barrel + firewood/coal (Rocket, Dewitt, Trevithick)."""
    L = spec["length"]
    mat_body = spec["mat_body"]
    mat_wood = pal["wood_crate"]
    mat_ch = pal["chassis"]
    mat_steel = pal["steel"]
    add_box(parent, "deck", (1.85, L * 0.88, 0.22), (0, 0, 0.86), mat_body, bevel=0.02)
    for i, yy in enumerate((-L * 0.26, L * 0.26)):
        add_spoked_wheel_pair(parent, f"w{i}", yy, 0.44, mat_body, mat_steel, mat_steel, spokes=8, counterweight=False)
    # Upright water cask/barrel + iron hoops
    add_cylinder(parent, "barrel", 0.58, 0.54, 1.15, (0, -L * 0.10, 1.54), mat_body, axis="Z", segs=18, bevel=0.03)
    for hz in (1.22, 1.54, 1.86):
        add_cylinder(parent, f"hoop_{hz:.2f}", 0.59, 0.59, 0.05, (0, -L * 0.10, hz), mat_ch, axis="Z", segs=18, bevel=0.005)
    add_heaped_load(parent, "fuel", L * 0.12, L * 0.38, 1.35, 0.98, 0.42, pal["coal"], seed=3, lumps=True)


def build_shay(parent, spec, pal):
    """3-Truck Shay geared logging locomotive: offset boiler, vertical side cylinders, 3 powered bogies."""
    L = spec["length"]
    half_L = L * 0.5
    mat_b = spec["mat_boiler"]
    mat_c = spec["mat_cab"]
    mat_trim = pal["brass"]
    mat_ch = pal["chassis"]
    mat_steel = pal["steel"]

    add_box(parent, "frame", (2.55, L - 0.65, 0.34), (0, 0, 0.96), mat_ch, bevel=0.025)
    add_coupler(parent, "cf", half_L - 0.30, mat_ch, facing=1)
    add_coupler(parent, "cb", -half_L + 0.30, mat_ch, facing=-1)
    # 3 geared trucks!
    for i, yy in enumerate((L * 0.33, 0.0, -L * 0.33)):
        add_bogie(parent, f"trk_{i}", yy, mat_ch, mat_steel, wheelbase=1.45, wheel_r=0.44, axles=2)
    # Drive shaft along right side (+X)
    add_cylinder(parent, "driveshaft", 0.09, 0.09, L * 0.78, (1.02, 0, 0.62), mat_steel, axis="Y", segs=10, bevel=0.0)
    # 3 iconic vertical steam cylinders on right side (+X)
    for k in (-0.52, 0.0, 0.52):
        add_cylinder(parent, f"vcyl_{k:.2f}", 0.22, 0.22, 1.15, (1.05, k + 0.25, 1.55), mat_b, axis="Z", segs=14, bevel=0.015)
        add_cylinder(parent, f"vcap_{k:.2f}", 0.23, 0.23, 0.07, (1.05, k + 0.25, 2.14), mat_trim, axis="Z", segs=14, bevel=0.01)

    # Offset boiler (shifted slightly to -X) with brass bands, dome, diamond stack & smokebox-mounted headlamp!
    bx = -0.22
    y_sb = L * 0.39
    sb_len = 1.35
    add_cylinder(parent, "boiler", 0.78, 0.76, L * 0.44, (bx, L * 0.14, 2.15), mat_b, axis="Y", segs=26, bevel=0.02)
    for by in (L * 0.02, L * 0.14, L * 0.26):
        add_cylinder(parent, f"bb_{by:.2f}", 0.79, 0.79, 0.06, (bx, by, 2.15), mat_trim, axis="Y", segs=26, bevel=0.01)
    add_cylinder(parent, "smokebox", 0.79, 0.79, sb_len, (bx, y_sb, 2.15), pal["smokebox"], axis="Y", segs=26, bevel=0.02)
    add_box(parent, "sb_saddle", (1.35, sb_len * 0.75, 1.05), (bx, y_sb, 1.48), mat_ch, bevel=0.02)
    add_chimney(parent, "chimney", y_sb + 0.08, 2.86, pal["smokebox"], mat_trim, style="diamond", height=1.30, x_pos=bx)
    add_dome(parent, "dome1", L * 0.18, 2.84, mat_b, mat_trim, radius=0.38, height=0.65, x_pos=bx)
    add_headlamp(parent, "hl", y_sb + sb_len * 0.5 + 0.16, 2.52, pal["brass"], pal["headlamp"], mat_ch, size=0.40, x_pos=bx)
    # Center-rear cab + integrated water tank behind it
    add_steam_cab(parent, "cab", -L * 0.22, -L * 0.04, 1.15, 2.65, 2.35, mat_c, pal["roof_dark"], pal["cab_glass"], mat_trim)
    add_box(parent, "water_tank", (2.48, L * 0.22, 1.55), (0, -L * 0.35, 1.90), mat_b, bevel=0.04)
    add_heaped_load(parent, "coal", -L * 0.42, -L * 0.26, 2.10, 2.65, 0.45, pal["coal"], seed=5, lumps=True)


def build_streamlined_steam(parent, spec, pal):
    """High-detail 4.0x Art Deco streamlined steam (Mallard A4, J3A Dreyfuss, GS-4 Daylight, PRR T-1, DR 18 201).

    Features:
    - Sculpted boiler shroud with raised skirt opening revealing full spoked drivers, rods & valve gear
    - Separate detailed rear cab with framed windows, dark recessed interior, front spectacles & boarding steps
    - Nose-specific Art Deco front grille, chrome speed bands, dorsal crest/skyline casing & recessed headlamp
    - Panel seam ribs, boiler handrails on stanchions, sunken chimney shroud, safety valves & pilot
    """
    L = spec["length"]
    half_L = L * 0.5
    mat_body = spec["mat_boiler"]
    mat_stripe = spec.get("mat_stripe", pal["gold_trim"])
    mat_stripe2 = spec.get("mat_stripe2", None)
    mat_skirt = spec.get("mat_skirt", mat_body)
    mat_wheel = spec.get("mat_wheel", pal["chassis"])
    mat_chrome = pal["chrome"]
    mat_steel = pal["steel"]
    mat_ch = pal["chassis"]
    mat_glass = pal["cab_glass"]
    mat_int = pal["interior"]
    nose_style = spec.get("nose_style", "wedge")  # wedge (Mallard), bullet (J3A/T1), daylight (GS4), semi (DB 18 201)
    is_euro = nose_style in ("wedge", "semi")

    # Heavy chassis frame + couplers
    add_box(parent, "frame", (1.76, L - 0.72, 0.40), (0, 0, 0.94), mat_ch, bevel=0.03)
    add_coupler(parent, "cb", -half_L + 0.25, mat_ch, facing=-1, european=is_euro)

    wheels = spec.get("wheels", (4, 6, 2))
    lead_n = wheels[0] // 2
    trail_n = wheels[-1] // 2
    drive_groups = [w // 2 for w in wheels[1:-1]]
    drive_r = spec.get("drive_r", 0.88)
    y_front = half_L - 1.18
    y_back = -half_L + 0.78

    if lead_n:
        for i in range(lead_n):
            add_spoked_wheel_pair(parent, f"lead_{i}", y_front - i * 1.04, 0.44, mat_wheel, mat_steel, mat_steel, spokes=10, counterweight=False)
    if trail_n:
        for i in range(trail_n):
            add_spoked_wheel_pair(parent, f"trail_{i}", y_back + i * 1.04, 0.48, mat_wheel, mat_steel, mat_steel, spokes=10, counterweight=False)

    yf = y_front - lead_n * 1.12 - 0.28
    yb = y_back + trail_n * 1.12 + 0.28
    total_d = sum(drive_groups)
    drive_r = min(drive_r, max(0.58, ((yf - yb) / max(1, total_d - 0.4)) * 0.45))
    ys_all = []
    if len(drive_groups) == 1:
        n = drive_groups[0]
        step = min(drive_r * 2.18, (yf - yb) / max(1, n - 1))
        yc = (yf + yb) * 0.5
        ys = [yc + step * (n - 1) * 0.5 - i * step for i in range(n)]
        for i, yy in enumerate(ys):
            add_spoked_wheel_pair(parent, f"drv_{i}", yy, drive_r, mat_wheel, mat_steel, mat_steel, spokes=16, counterweight=True)
        ys_all.append(ys)
    else:
        mid = (yf + yb) * 0.5
        for gi, (n, (a, b)) in enumerate(zip(drive_groups, [(yf, mid + 0.35), (mid - 0.35, yb)])):
            step = min(drive_r * 2.15, (a - b) / max(1, n - 1))
            yc = (a + b) * 0.5
            ys = [yc + step * (n - 1) * 0.5 - i * step for i in range(n)]
            for i, yy in enumerate(ys):
                add_spoked_wheel_pair(parent, f"drv_{gi}_{i}", yy, drive_r, mat_wheel, mat_steel, mat_steel, spokes=14, counterweight=True)
            ys_all.append(ys)

    for gi, ys in enumerate(ys_all):
        y_cyl = min(half_L - 1.40, max(ys) + drive_r + 0.78)
        add_steam_cylinders_and_rods(parent, f"rod_{gi}", y_cyl, ys, drive_r, mat_ch, mat_chrome, mat_steel, mat_ch)

    # Dimensions & key Y stations
    w_boiler = 2.62 if nose_style in ("daylight", "semi") else 2.80
    w_cab = 2.96
    cab_len = 2.55
    y_cab_b = -half_L + 0.32
    y_cab_f = y_cab_b + cab_len
    y_nose_base = half_L - (2.15 if nose_style != "semi" else 1.55)
    nose_tip = half_L - 0.16
    z_top = 3.92
    # High cutaway bottom over the driving wheels so spoked wheels, rods & valve gear are clearly visible!
    z_cut = max(1.62, drive_r * 1.92)
    z_low = 1.24

    # 1. Sculpted Streamlined Boiler Shroud (upper barrel from cab front to nose base)
    hw = w_boiler * 0.5
    shroud_prof = [
        (-hw * 0.96, z_cut),
        (-hw, z_cut + 0.65),
        (-hw * 0.92, z_top - 0.58),
        (-hw * 0.52, z_top - 0.14),
        (0.0, z_top),
        (hw * 0.52, z_top - 0.14),
        (hw * 0.92, z_top - 0.58),
        (hw, z_cut + 0.65),
        (hw * 0.96, z_cut),
    ]
    add_extruded_profile_y(parent, "shroud", shroud_prof, y_cab_f - 0.15, y_nose_base, mat_body, bevel=0.04)

    # 2. Front & Rear Streamlined Side Skirts (leaving a wide sculpted wheel-arch opening over the drivers!)
    y_open_f = max(ys_all[0]) + drive_r * 0.95
    y_open_b = min(ys_all[-1]) - drive_r * 0.95
    for side in (-1, 1):
        sx = side * (hw - 0.06)
        # Running board ledge + chrome lower valance lip along the wheel cutout
        add_box(parent, f"rledge_{side}", (0.24, (y_nose_base - y_cab_f) + 0.3, 0.10), (sx, (y_cab_f + y_nose_base) * 0.5, z_cut), mat_skirt, bevel=0.015)
        add_box(parent, f"rval_{side}", (0.06, (y_nose_base - y_cab_f) + 0.4, 0.08), (side * (hw + 0.05), (y_cab_f + y_nose_base) * 0.5, z_cut + 0.02), mat_chrome, bevel=0.01)
        # Front skirt fairing ahead of driving wheels
        if y_nose_base > y_open_f + 0.35:
            flen = y_nose_base - y_open_f
            add_box(parent, f"fskirt_{side}", (0.14, flen, z_cut - z_low), (sx, (y_open_f + y_nose_base) * 0.5, (z_cut + z_low) * 0.5), mat_skirt, bevel=0.025)
        # Rear skirt fairing under cab / trailing truck
        if y_open_b > y_cab_b + 0.35:
            rlen = y_open_b - y_cab_b
            add_box(parent, f"rskirt_{side}", (0.14, rlen, z_cut - z_low), (sx, (y_cab_b + y_open_b) * 0.5, (z_cut + z_low) * 0.5), mat_skirt, bevel=0.025)

    # 3. Panel Seam Ribs along the streamlined boiler shroud
    bm_seam = bmesh.new()
    b_span = y_nose_base - y_cab_f
    n_seams = max(5, int(b_span / 1.55))
    for i in range(1, n_seams):
        sy = y_cab_f + i * (b_span / n_seams)
        for side in (-1, 1):
            _bm_box(bm_seam, (0.035, 0.045, (z_top - z_cut) * 0.72), (side * (hw + 0.008), sy, z_cut + (z_top - z_cut) * 0.42))
    _new_obj("panel_seams", bm_seam, mat_ch, parent, smooth=False)

    # 4. Boiler Chrome Handrails on Turned Stanchions along both flanks!
    hr_z = z_cut + (z_top - z_cut) * 0.52
    for side in (-1, 1):
        hx = side * (hw + 0.10)
        add_cylinder(parent, f"hrail_{side}", 0.028, 0.028, b_span + 0.35, (hx, (y_cab_f + y_nose_base) * 0.5, hr_z), mat_chrome, axis="Y", segs=8, bevel=0.0)
        bm_st = bmesh.new()
        for i in range(n_seams + 1):
            sy = y_cab_f + i * (b_span / n_seams)
            _bm_box(bm_st, (0.12, 0.038, 0.038), (side * (hw + 0.04), sy, hr_z))
        _new_obj(f"hst_{side}", bm_st, mat_chrome, parent, smooth=False)

    # 5. Sculpted Art Deco Nose Cone + Front Grille / Louvers + Recessed Chrome Headlamp!
    bm = bmesh.new()
    if nose_style == "wedge":
        # Iconic LNER A4 Mallard sloped wedge nose
        b_ring = [bm.verts.new((x, y_nose_base, z)) for x, z in shroud_prof]
        f_ring = [bm.verts.new((x * 0.80, nose_tip - (z - z_cut) * 0.62, z_low + 0.15 + (z - z_cut) * 0.52)) for x, z in shroud_prof]
        n = len(shroud_prof)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((b_ring[i], b_ring[j], f_ring[j], f_ring[i]))
        bm.faces.new(f_ring)
        bm.faces.new(list(reversed(b_ring)))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        _new_obj("nose_shroud", bm, mat_body, parent, smooth=True)
        add_box(parent, "nose_grille", (1.35, 0.14, 0.42), (0, nose_tip - 0.16, z_low + 0.38), mat_ch, bevel=0.02, rot=(-0.48, 0, 0))
        add_cylinder(parent, "hl_bez", 0.25, 0.25, 0.46, (0, nose_tip - 0.72, z_cut + 0.78), mat_chrome, axis="Y", segs=16, bevel=0.02)
        add_cylinder(parent, "hl_lens", 0.19, 0.19, 0.10, (0, nose_tip - 0.48, z_cut + 0.78), pal["headlamp"], axis="Y", segs=16, bevel=0.01)
    elif nose_style == "semi":
        # DR 18 201 semi-streamlined conical smokebox + Witte smoke deflectors!
        b_ring = [bm.verts.new((x, y_nose_base, z)) for x, z in shroud_prof]
        t_ring = [bm.verts.new((x * 0.62, nose_tip - 0.22, z_cut + (z - z_cut) * 0.80)) for x, z in shroud_prof]
        n = len(shroud_prof)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((b_ring[i], b_ring[j], t_ring[j], t_ring[i]))
        bm.faces.new(t_ring)
        bm.faces.new(list(reversed(b_ring)))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        _new_obj("nose_shroud", bm, mat_body, parent, smooth=True)
        for side in (-1, 1):
            add_box(parent, f"witte_{side}", (0.08, 2.20, 1.15), (side * (hw + 0.12), y_nose_base + 0.10, z_cut + 1.05), mat_body, bevel=0.02)
            add_box(parent, f"witte_st_{side}", (0.10, 2.22, 0.16), (side * (hw + 0.12), y_nose_base + 0.10, z_cut + 0.92), mat_stripe, bevel=0.01)
            for wy in (y_nose_base - 0.55, y_nose_base + 0.55):
                add_box(parent, f"witte_br_{side}_{wy:.1f}", (0.28, 0.12, 0.10), (side * (hw - 0.02), wy, z_cut + 0.95), mat_ch, bevel=0.01)
        add_cylinder(parent, "hl_bez", 0.26, 0.26, 0.45, (0, nose_tip - 0.34, z_cut + 0.92), mat_chrome, axis="Y", segs=16, bevel=0.02)
        add_cylinder(parent, "hl_lens", 0.20, 0.20, 0.10, (0, nose_tip - 0.12, z_cut + 0.92), pal["headlamp"], axis="Y", segs=16, bevel=0.01)
    else:
        # Bullet / Sharknose (J3A Dreyfuss, PRR T-1, GS-4 Daylight)
        b_ring = [bm.verts.new((x, y_nose_base, z)) for x, z in shroud_prof]
        m_ring = [bm.verts.new((x * 0.88, y_nose_base + (nose_tip - y_nose_base) * 0.56, z_cut + (z - z_cut) * 0.88)) for x, z in shroud_prof]
        t_ring = [bm.verts.new((x * 0.54, nose_tip - 0.14, z_cut + (z - z_cut) * 0.64)) for x, z in shroud_prof]
        n = len(shroud_prof)
        for r0, r1 in ((b_ring, m_ring), (m_ring, t_ring)):
            for i in range(n):
                j = (i + 1) % n
                bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
        bm.faces.new(t_ring)
        bm.faces.new(list(reversed(b_ring)))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        _new_obj("nose_shroud", bm, pal["smokebox"] if nose_style == "daylight" else mat_body, parent, smooth=True)

        bm_gr = bmesh.new()
        for kz in range(4):
            gz = z_cut + 0.28 + kz * 0.17
            _bm_box(bm_gr, (1.28 - kz * 0.12, 0.28, 0.06), (0, nose_tip - 0.28, gz))
        _new_obj("nose_grille", bm_gr, mat_chrome, parent, smooth=False)
        if nose_style == "bullet":
            add_box(parent, "nose_fin", (0.14, 1.85, 0.52), (0, y_nose_base + 0.62, z_top - 0.08), mat_chrome, bevel=0.03, rot=(-0.22, 0, 0))
        add_cylinder(parent, "hl_bez", 0.27, 0.27, 0.56, (0, nose_tip - 0.34, z_cut + 1.04), mat_chrome, axis="Y", segs=18, bevel=0.02)
        add_cylinder(parent, "hl_lens", 0.21, 0.21, 0.12, (0, nose_tip - 0.06, z_cut + 1.04), pal["headlamp"], axis="Y", segs=18, bevel=0.01)
        if nose_style == "daylight":
            add_cylinder(parent, "mars_bez", 0.22, 0.22, 0.52, (0, nose_tip - 0.42, z_cut + 1.54), mat_chrome, axis="Y", segs=16, bevel=0.02)
            add_cylinder(parent, "mars_lens", 0.17, 0.17, 0.10, (0, nose_tip - 0.16, z_cut + 1.54), pal["headlamp"], axis="Y", segs=16, bevel=0.01)

    # Front pilot cowcatcher or European red buffer beam + bracketed front boarding steps
    add_cowcatcher(parent, "pilot", half_L - 0.90, pal["red_american"] if is_euro else mat_skirt, style="european" if is_euro else "american_slatted", mat_trim=mat_ch if is_euro else mat_chrome)
    for side in (-1, 1):
        add_box(parent, f"fstep_{side}", (0.22, 0.34, 0.06), (side * (hw - 0.02), y_nose_base - 0.12, z_low - 0.10), mat_ch, bevel=0.01)
        add_box(parent, f"fstep_h_{side}", (0.06, 0.34, 0.26), (side * (hw - 0.06), y_nose_base - 0.12, z_low + 0.02), mat_ch, bevel=0.01)

    # 6. Sweeping Livery Speed Bands & Chrome Accent Molding (flush along boiler shroud & cab, zero nose overhang!)
    stripe_len = (y_nose_base - y_cab_f) + 0.04
    stripe_yc = (y_cab_f + y_nose_base) * 0.5
    add_box(parent, "stripe1", (w_boiler + 0.09, stripe_len, 0.32), (0, stripe_yc, z_cut + 0.24), mat_stripe, bevel=0.02)
    add_box(parent, "chrome_band", (w_boiler + 0.11, stripe_len, 0.08), (0, stripe_yc, z_cut + 0.44), mat_chrome, bevel=0.01)
    if mat_stripe2 is not None:
        add_box(parent, "stripe2", (w_boiler + 0.10, stripe_len, 0.26), (0, stripe_yc, z_cut + 0.64), mat_stripe2, bevel=0.02)
    # Matching stripe continuation flush along cab sides
    add_box(parent, "cab_stripe1", (w_cab + 0.06, cab_len - 0.06, 0.32), (0, (y_cab_b + y_cab_f) * 0.5, z_cut + 0.24), mat_stripe, bevel=0.015)
    add_box(parent, "cab_chrome", (w_cab + 0.08, cab_len - 0.06, 0.08), (0, (y_cab_b + y_cab_f) * 0.5, z_cut + 0.44), mat_chrome, bevel=0.01)
    if mat_stripe2 is not None:
        add_box(parent, "cab_stripe2", (w_cab + 0.07, cab_len - 0.06, 0.26), (0, (y_cab_b + y_cab_f) * 0.5, z_cut + 0.64), mat_stripe2, bevel=0.015)

    # 7. Dorsal Skyline Casing with Sunken Double Chimney & Brass Whistle!
    add_box(parent, "skyline", (0.76, b_span * 0.86, 0.34), (0, (y_cab_f + y_nose_base) * 0.5 + 0.15, z_top + 0.06), mat_skirt, bevel=0.06)
    add_box(parent, "sky_trim", (0.80, b_span * 0.84, 0.06), (0, (y_cab_f + y_nose_base) * 0.5 + 0.15, z_top + 0.18), mat_chrome, bevel=0.01)
    add_cylinder(parent, "sunk_stack", 0.26, 0.24, 0.32, (0, y_nose_base - 0.85, z_top + 0.16), mat_ch, axis="Z", segs=16, bevel=0.02)
    add_cylinder(parent, "whistle", 0.06, 0.06, 0.34, (0.28, y_cab_f + 1.25, z_top + 0.18), pal["brass"], axis="Z", segs=10, bevel=0.01)

    # 8. Separate Detailed Streamlined Rear Cab with Framed Side Windows, Dark Interior, Front Spectacles & Steps!
    cab_yc = (y_cab_b + y_cab_f) * 0.5
    cab_z0 = z_low + 0.08
    cab_h = (z_top + 0.10) - cab_z0
    waist_h = cab_h * 0.50
    win_h = cab_h * 0.34
    win_z = cab_z0 + waist_h + win_h * 0.5

    add_box(parent, "cab_int", (w_cab - 0.28, cab_len - 0.22, cab_h - 0.16), (0, cab_yc, cab_z0 + cab_h * 0.5), mat_int, bevel=0.01)
    add_box(parent, "cab_front", (w_cab, 0.26, cab_h), (0, y_cab_f - 0.13, cab_z0 + cab_h * 0.5), mat_body, bevel=0.03)
    for side in (-1, 1):
        sx = side * (w_cab * 0.5 - 0.10)
        add_box(parent, f"cab_w_{side}", (0.20, cab_len, waist_h), (sx, cab_yc, cab_z0 + waist_h * 0.5), mat_body, bevel=0.025)
        add_box(parent, f"cab_rp_{side}", (0.48, 0.18, cab_h), (side * (w_cab * 0.5 - 0.24), y_cab_b + 0.09, cab_z0 + cab_h * 0.5), mat_body, bevel=0.02)
        add_box(parent, f"cab_st1_{side}", (0.22, 0.42, 0.06), (side * (w_cab * 0.46), y_cab_b + 0.22, cab_z0 - 0.22), mat_ch, bevel=0.01)
        add_box(parent, f"cab_sth_{side}", (0.06, 0.42, 0.26), (side * (w_cab * 0.44), y_cab_b + 0.22, cab_z0 - 0.08), mat_ch, bevel=0.01)
        add_cylinder(parent, f"cab_gr_{side}", 0.025, 0.025, cab_h * 0.55, (side * (w_cab * 0.5 + 0.05), y_cab_b + 0.06, cab_z0 + cab_h * 0.45), mat_chrome, axis="Z", segs=8, bevel=0.0)

    add_box(parent, "cab_glass", (w_cab - 0.16, cab_len - 0.28, win_h - 0.04), (0, cab_yc, win_z), mat_glass, bevel=0.01)
    bm_cf = bmesh.new()
    for side in (-1, 1):
        px = side * (w_cab * 0.5 - 0.08)
        fx = side * (w_cab * 0.5 + 0.018)
        _bm_box(bm_cf, (0.18, 0.22, win_h), (px, y_cab_b + 0.11, win_z))
        _bm_box(bm_cf, (0.18, 0.16, win_h), (px, cab_yc, win_z))
        _bm_box(bm_cf, (0.18, cab_len, cab_h * 0.16), (px, cab_yc, cab_z0 + cab_h - cab_h * 0.08))
        _bm_box(bm_cf, (0.07, cab_len - 0.12, 0.065), (fx, cab_yc, cab_z0 + waist_h + 0.03))
        _bm_box(bm_cf, (0.06, cab_len - 0.12, 0.06), (fx, cab_yc, cab_z0 + waist_h + win_h - 0.02))
    _new_obj("cab_frames", bm_cf, mat_chrome, parent, smooth=False)
    for side in (-1, 1):
        add_box(parent, f"cab_fspec_{side}", (0.36, 0.08, 0.46), (side * (w_cab * 0.38), y_cab_f + 0.02, win_z + 0.04), mat_glass, bevel=0.01)

    chw = w_cab * 0.5 + 0.08
    z_ce = cab_z0 + cab_h - 0.04
    cab_rprof = [
        (-chw, z_ce - 0.04), (-chw, z_ce + 0.04), (-chw * 0.55, z_top + 0.12),
        (0.0, z_top + 0.18), (chw * 0.55, z_top + 0.12), (chw, z_ce + 0.04), (chw, z_ce - 0.04),
    ]
    add_extruded_profile_y(parent, "cab_roof", cab_rprof, y_cab_b - 0.28, y_cab_f + 0.12, pal["roof_dark"], bevel=0.02)
    add_box(parent, "cab_hatch", (0.82, 0.65, 0.12), (0, cab_yc, z_top + 0.20), pal["roof_dark"], bevel=0.02)


# ---------------------------------------------------------------------------
# Diesel Locomotives (Cab Unit, B-Unit, Hood Switcher)
# ---------------------------------------------------------------------------

def build_diesel_cab(parent, spec, pal):
    """Streamlined cab diesel (F3A, F9, Alco PA-1, FP45, V200, AMD-103, Class 232, Deltic)."""
    L = spec["length"]
    half_L = L * 0.5
    mat_body = spec["mat_body"]
    mat_roof = spec.get("mat_roof", pal["roof_dark"])
    mat_stripe = spec.get("mat_stripe", pal["red_american"])
    mat_nose = spec.get("mat_nose", mat_stripe)
    mat_ch = pal["chassis"]
    mat_steel = pal["steel"]
    mat_glass = pal["cab_glass"]
    double_end = spec.get("double_end", False)
    w = spec.get("width", 2.96)
    z_floor = 1.15
    body_h = spec.get("height", 2.75)

    # Underframe + slung fuel tank + twin bogies
    add_box(parent, "frame", (w - 0.08, L - 0.70, 0.32), (0, 0, z_floor), mat_ch, bevel=0.03)
    add_box(parent, "fuel_tank", (w * 0.72, L * 0.34, 0.68), (0, 0, z_floor - 0.40), mat_ch, bevel=0.05)
    add_coupler(parent, "cf", half_L - 0.30, mat_ch, facing=1, european=double_end)
    add_coupler(parent, "cb", -half_L + 0.30, mat_ch, facing=-1, european=double_end)

    axles = spec.get("bogie_axles", 2 if L < 17.5 else 3)
    bogie_off = (L - 0.70) * 0.32
    add_bogie(parent, "bogie_f", bogie_off, mat_ch, mat_steel, wheelbase=2.40 if axles == 3 else 1.85, wheel_r=0.45, axles=axles)
    add_bogie(parent, "bogie_b", -bogie_off, mat_ch, mat_steel, wheelbase=2.40 if axles == 3 else 1.85, wheel_r=0.45, axles=axles)

    # Main carbody with gently arched roof
    z_b = z_floor + 0.14
    nose_len = spec.get("nose_len", 1.85)
    y_body_f = half_L - 0.35 - nose_len
    y_body_b = -half_L + 0.35 + (nose_len if double_end else 0.0)
    hw = w * 0.5
    body_prof = [
        (-hw, z_b),
        (-hw, z_b + body_h - 0.38),
        (-hw * 0.84, z_b + body_h - 0.08),
        (0.0, z_b + body_h),
        (hw * 0.84, z_b + body_h - 0.08),
        (hw, z_b + body_h - 0.38),
        (hw, z_b),
    ]
    add_extruded_profile_y(parent, "carbody", body_prof, y_body_b, y_body_f, mat_body, bevel=0.04)

    # Sculpted bulldog nose(s)
    ends = (1, -1) if double_end else (1,)
    for end in ends:
        yb0 = y_body_f if end == 1 else y_body_b
        ytip = end * (half_L - 0.32)
        ymid = yb0 + end * (nose_len * 0.58)
        bm = bmesh.new()
        r0 = [bm.verts.new((x, yb0, z)) for x, z in body_prof]
        r1 = [bm.verts.new((x * 0.90, ymid, z_b + (z - z_b) * 0.82)) for x, z in body_prof]
        r2 = [bm.verts.new((x * 0.68, ytip, z_b + (z - z_b) * 0.52)) for x, z in body_prof]
        n = len(body_prof)
        for a, b in ((r0, r1), (r1, r2)):
            for i in range(n):
                j = (i + 1) % n
                bm.faces.new((a[i], a[j], b[j], b[i]))
        bm.faces.new(r2)
        bm.faces.new(list(reversed(r0)))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        _new_obj(f"nose_{end}", bm, mat_nose, parent, smooth=True)

        # Angled twin wrap-around windshields sitting cleanly on the sloped bulldog nose + center chrome divider
        ws_y = yb0 + end * (nose_len * 0.36)
        ws_z = z_b + body_h - 0.46
        add_box(parent, f"ws_frame_{end}", (w * 0.82, 0.48, 0.56), (0, ws_y - end * 0.04, ws_z), mat_ch, bevel=0.02, rot=(-end * 0.42, 0, 0))
        add_box(parent, f"windshield_{end}", (w * 0.76, 0.48, 0.48), (0, ws_y + end * 0.02, ws_z), mat_glass, bevel=0.015, rot=(-end * 0.42, 0, 0))
        add_box(parent, f"ws_post_{end}", (0.10, 0.54, 0.56), (0, ws_y + end * 0.03, ws_z), pal["chrome"], bevel=0.01, rot=(-end * 0.42, 0, 0))
        add_box(parent, f"cabwin_{end}", (w + 0.04, 1.35, 0.60), (0, yb0 - end * 0.75, z_b + body_h - 0.72), mat_glass, bevel=0.015)
        add_cylinder(parent, f"hl_b_{end}", 0.24, 0.24, 0.48, (0, ytip - end * 0.28, z_b + 0.85), mat_nose, axis="Y", segs=14, bevel=0.015)
        add_cylinder(parent, f"hl_{end}", 0.19, 0.19, 0.12, (0, ytip - end * 0.06, z_b + 0.85), pal["headlamp"], axis="Y", segs=14, bevel=0.015)
        # Pilot skirt
        add_box(parent, f"pilot_{end}", (w * 0.88, 0.45, 0.62), (0, ytip - end * 0.18, z_floor - 0.25), mat_ch, bevel=0.04)

    # Signature horizontal livery stripe + side radiator grilles, chrome portholes & roof exhaust/horns!
    body_span = y_body_f - y_body_b
    body_yc = (y_body_f + y_body_b) * 0.5
    add_box(parent, "stripe", (w + 0.05, body_span - 0.02, 0.42), (0, body_yc, z_b + body_h * 0.44), mat_stripe, bevel=0.015)
    add_box(parent, "grille", (w + 0.04, body_span * 0.62, 0.62), (0, body_yc, z_b + body_h - 0.65), pal["dark_steel"], bevel=0.015)
    # Iconic chrome-ringed side portholes along the engine room!
    n_ph = max(2, min(4, int(body_span / 3.4)))
    for i in range(n_ph):
        py = y_body_b + (i + 0.5) * (body_span / n_ph)
        for side in (-1, 1):
            add_ring(parent, f"ph_r_{i}_{side}", 0.28, 0.21, 0.06, (side * (w * 0.5 + 0.02), py, z_b + body_h * 0.52), pal["chrome"], axis="X", segs=16)
            add_cylinder(parent, f"ph_g_{i}_{side}", 0.21, 0.21, 0.05, (side * (w * 0.5 + 0.01), py, z_b + body_h * 0.52), mat_glass, axis="X", segs=14, bevel=0.0)
    # Roof cooling fans (3-4 raised circular shrouds), exhaust stacks & twin air horn
    n_fans = max(2, int(body_span / 3.2))
    for i in range(n_fans):
        fy = y_body_b + (i + 0.5) * (body_span / n_fans)
        add_cylinder(parent, f"fan_{i}", 0.58, 0.56, 0.20, (0, fy, z_b + body_h + 0.06), mat_roof, axis="Z", segs=18, bevel=0.02)
        add_cylinder(parent, f"fan_in_{i}", 0.44, 0.44, 0.22, (0, fy, z_b + body_h + 0.07), mat_ch, axis="Z", segs=16, bevel=0.01)
    add_box(parent, "exhaust", (0.32, 0.68, 0.24), (0, body_yc + 0.4, z_b + body_h + 0.10), mat_ch, bevel=0.02)
    add_cylinder(parent, "air_horn", 0.06, 0.11, 0.44, (0, y_body_f - 0.55, z_b + body_h + 0.14), pal["brass"], axis="Y", segs=10, bevel=0.01)


def build_diesel_b(parent, spec, pal):
    """Cabless streamlined B-unit diesel booster (F3B)."""
    L = spec["length"]
    half_L = L * 0.5
    mat_body = spec["mat_body"]
    mat_stripe = spec.get("mat_stripe", pal["red_american"])
    mat_roof = spec.get("mat_roof", pal["roof_dark"])
    mat_ch = pal["chassis"]
    mat_steel = pal["steel"]
    w = spec.get("width", 2.96)
    z_floor = 1.15
    body_h = 2.75

    add_box(parent, "frame", (w - 0.08, L - 0.65, 0.32), (0, 0, z_floor), mat_ch, bevel=0.03)
    add_box(parent, "fuel_tank", (w * 0.72, L * 0.36, 0.66), (0, 0, z_floor - 0.38), mat_ch, bevel=0.05)
    add_coupler(parent, "cf", half_L - 0.30, mat_ch, facing=1)
    add_coupler(parent, "cb", -half_L + 0.30, mat_ch, facing=-1)
    bogie_off = (L - 0.65) * 0.32
    add_bogie(parent, "bogie_f", bogie_off, mat_ch, mat_steel, wheelbase=1.85, wheel_r=0.45, axles=2)
    add_bogie(parent, "bogie_b", -bogie_off, mat_ch, mat_steel, wheelbase=1.85, wheel_r=0.45, axles=2)

    z_b = z_floor + 0.14
    hw = w * 0.5
    prof = [
        (-hw, z_b), (-hw, z_b + body_h - 0.38), (-hw * 0.84, z_b + body_h - 0.08),
        (0.0, z_b + body_h), (hw * 0.84, z_b + body_h - 0.08), (hw, z_b + body_h - 0.38), (hw, z_b),
    ]
    add_extruded_profile_y(parent, "carbody", prof, -half_L + 0.38, half_L - 0.38, mat_body, bevel=0.04)
    add_box(parent, "stripe", (w + 0.05, L - 0.80, 0.42), (0, 0, z_b + body_h * 0.44), mat_stripe, bevel=0.015)
    add_box(parent, "grille", (w + 0.04, L * 0.68, 0.62), (0, 0, z_b + body_h - 0.65), pal["dark_steel"], bevel=0.015)
    for fy in (-L * 0.25, 0.0, L * 0.25):
        add_cylinder(parent, f"fan_{fy:.1f}", 0.56, 0.54, 0.20, (0, fy, z_b + body_h + 0.06), mat_roof, axis="Z", segs=18, bevel=0.02)


def build_diesel_hood(parent, spec, pal):
    """American road-switcher hood unit (GP9, GP18, SDP40, SD45, Dash-9)."""
    L = spec["length"]
    half_L = L * 0.5
    mat_body = spec["mat_body"]
    mat_stripe = spec.get("mat_stripe", pal["gold_trim"])
    mat_cab = spec.get("mat_cab", mat_body)
    mat_ch = pal["chassis"]
    mat_steel = pal["steel"]
    mat_glass = pal["cab_glass"]
    w = spec.get("width", 2.98)
    z_deck = 1.24

    # Full-length steel walkway deck + end steps + fuel tank + heavy 2- or 3-axle bogies
    add_box(parent, "deck", (w, L - 0.72, 0.28), (0, 0, z_deck), mat_ch, bevel=0.025)
    add_box(parent, "deck_trim", (w + 0.04, L - 0.76, 0.12), (0, 0, z_deck + 0.02), mat_stripe, bevel=0.01)
    add_box(parent, "fuel_tank", (w * 0.74, L * 0.36, 0.72), (0, 0, z_deck - 0.48), mat_ch, bevel=0.05)
    add_coupler(parent, "cf", half_L - 0.30, mat_ch, facing=1)
    add_coupler(parent, "cb", -half_L + 0.30, mat_ch, facing=-1)

    axles = spec.get("bogie_axles", 3 if L > 19.0 else 2)
    bogie_off = (L - 0.72) * 0.33
    add_bogie(parent, "bogie_f", bogie_off, mat_ch, mat_steel, wheelbase=2.55 if axles == 3 else 1.85, wheel_r=0.46, axles=axles)
    add_bogie(parent, "bogie_b", -bogie_off, mat_ch, mat_steel, wheelbase=2.55 if axles == 3 else 1.85, wheel_r=0.46, axles=axles)

    # Short front nose + wide cab + narrow long engine hood with radiator wings!
    z_b = z_deck + 0.14
    hood_h = 2.48
    cab_h = 2.68
    nose_len = 2.05
    cab_len = 2.35
    y_nose_f = half_L - 0.95
    y_cab_f = y_nose_f - nose_len
    y_cab_b = y_cab_f - cab_len
    y_hood_b = -half_L + 0.85

    # Low/high short nose
    nose_h = hood_h * (0.76 if spec.get("low_nose", True) else 0.96)
    nose_w = w * (0.94 if spec.get("wide_cab", False) else 0.66)
    add_box(parent, "short_nose", (nose_w, nose_len, nose_h), (0, y_cab_f + nose_len * 0.5, z_b + nose_h * 0.5), mat_cab, bevel=0.05)
    add_cylinder(parent, "hl", 0.18, 0.18, 0.12, (0, y_nose_f + 0.04, z_b + nose_h * 0.72), pal["headlamp"], axis="Y", segs=12, bevel=0.01)

    # Full-width cab with recessed windshields and side windows
    add_box(parent, "cab", (w * 0.96, cab_len, cab_h), (0, (y_cab_f + y_cab_b) * 0.5, z_b + cab_h * 0.5), mat_cab, bevel=0.06)
    add_box(parent, "cab_ws", (w * 0.84, 0.18, 0.66), (0, y_cab_f + 0.02, z_b + cab_h - 0.56), mat_glass, bevel=0.015)
    add_box(parent, "cab_sw", (w * 0.98, cab_len * 0.68, 0.60), (0, (y_cab_f + y_cab_b) * 0.5, z_b + cab_h - 0.56), mat_glass, bevel=0.015)

    # Narrow long engine hood
    hood_w = w * 0.64
    hood_len = y_cab_b - y_hood_b
    hood_yc = (y_cab_b + y_hood_b) * 0.5
    add_box(parent, "long_hood", (hood_w, hood_len, hood_h), (0, hood_yc, z_b + hood_h * 0.5), mat_body, bevel=0.05)
    add_box(parent, "hood_stripe", (hood_w + 0.05, hood_len * 0.98, 0.36), (0, hood_yc, z_b + hood_h * 0.45), mat_stripe, bevel=0.01)
    # Flared radiator wings at rear of long hood (classic SD45 / Dash-9 look!)
    if spec.get("flared_rad", False):
        rad_len = hood_len * 0.36
        add_box(parent, "rad_flare", (w * 0.92, rad_len, 0.92), (0, y_hood_b + rad_len * 0.55, z_b + hood_h - 0.48), mat_body, bevel=0.05)
        add_box(parent, "rad_grille", (w * 0.94, rad_len * 0.85, 0.62), (0, y_hood_b + rad_len * 0.55, z_b + hood_h - 0.48), pal["dark_steel"], bevel=0.015)
    else:
        add_box(parent, "hood_grille", (hood_w + 0.04, hood_len * 0.45, 0.58), (0, y_hood_b + hood_len * 0.30, z_b + hood_h - 0.48), pal["dark_steel"], bevel=0.015)

    # Roof radiator fans, exhaust stack & cab roof air horns
    for k in (0.20, 0.48, 0.76):
        add_cylinder(parent, f"fan_{k:.2f}", 0.50, 0.48, 0.18, (0, y_hood_b + hood_len * k, z_b + hood_h + 0.08), pal["roof_dark"], axis="Z", segs=16, bevel=0.015)
        add_cylinder(parent, f"fan_in_{k:.2f}", 0.36, 0.36, 0.20, (0, y_hood_b + hood_len * k, z_b + hood_h + 0.09), mat_ch, axis="Z", segs=14, bevel=0.01)
    add_box(parent, "exhaust", (0.28, 0.72, 0.26), (0, y_cab_b - 1.45, z_b + hood_h + 0.12), mat_ch, bevel=0.02)
    add_cylinder(parent, "horn", 0.055, 0.10, 0.42, (0, (y_cab_f + y_cab_b) * 0.5, z_b + cab_h + 0.12), pal["brass"], axis="Y", segs=10, bevel=0.01)

    # Exterior walkway handrails along both sides!
    for side in (-1, 1):
        hx = side * (w * 0.48)
        add_cylinder(parent, f"rail_{side}", 0.028, 0.028, L - 0.95, (hx, 0, z_b + 0.98), mat_stripe, axis="Y", segs=6, bevel=0.0)
        for i in range(9):
            py = -half_L + 0.55 + i * ((L - 1.10) / 8.0)
            add_cylinder(parent, f"post_{side}_{i}", 0.025, 0.025, 0.98, (hx, py, z_b + 0.49), mat_ch, axis="Z", segs=6, bevel=0.0)


# ---------------------------------------------------------------------------
# Electric Locomotives (GG1, Crocodile, Boxcab/Modern, High-Speed Bullet/TGV/Maglev)
# ---------------------------------------------------------------------------

def build_electric_gg1(parent, spec, pal):
    """Iconic Pennsylvania GG1: symmetrical tapered streamlined noses, Brunswick green + 5 gold pinstripes, twin pantographs."""
    L = spec["length"]
    half_L = L * 0.5
    mat_body = spec["mat_body"]
    mat_gold = pal["gold_trim"]
    mat_ch = pal["chassis"]
    mat_steel = pal["steel"]
    mat_glass = pal["cab_glass"]
    w = 3.02
    z_b = 1.24
    body_h = 2.75

    add_box(parent, "frame", (w - 0.14, L - 0.8, 0.34), (0, 0, z_b - 0.12), mat_ch, bevel=0.03)
    add_coupler(parent, "cf", half_L - 0.30, mat_ch, facing=1)
    add_coupler(parent, "cb", -half_L + 0.30, mat_ch, facing=-1)
    # 4-6-6-4 wheelset layout (two 2-axle guides + two 3-axle driving sets)
    for yy in (L * 0.39, L * 0.32, -L * 0.32, -L * 0.39):
        add_solid_wheel_pair(parent, f"gw_{yy:.1f}", yy, 0.44, mat_ch, mat_steel)
    for yy in (L * 0.19, L * 0.11, L * 0.03, -L * 0.03, -L * 0.11, -L * 0.19):
        add_spoked_wheel_pair(parent, f"dw_{yy:.1f}", yy, 0.66, mat_ch, mat_steel, mat_steel, spokes=12, counterweight=False)

    # Center cab body + symmetrical sloped noses
    y_mid = L * 0.24
    hw = w * 0.5
    prof = [
        (-hw, z_b), (-hw, z_b + body_h - 0.45), (-hw * 0.80, z_b + body_h - 0.10),
        (0.0, z_b + body_h), (hw * 0.80, z_b + body_h - 0.10), (hw, z_b + body_h - 0.45), (hw, z_b),
    ]
    add_extruded_profile_y(parent, "center_body", prof, -y_mid, y_mid, mat_body, bevel=0.05)

    for end in (-1, 1):
        yb0 = end * y_mid
        ytip = end * (half_L - 0.35)
        ym = yb0 + end * ((half_L - 0.35 - y_mid) * 0.72)
        bm = bmesh.new()
        r0 = [bm.verts.new((x * 0.88, yb0, z_b + (z - z_b) * 0.78)) for x, z in prof]
        r1 = [bm.verts.new((x * 0.80, ym, z_b + (z - z_b) * 0.74)) for x, z in prof]
        r2 = [bm.verts.new((x * 0.52, ytip, z_b + (z - z_b) * 0.44)) for x, z in prof]
        n = len(prof)
        for a, b in ((r0, r1), (r1, r2)):
            for i in range(n):
                j = (i + 1) % n
                bm.faces.new((a[i], a[j], b[j], b[i]))
        bm.faces.new(r2)
        bm.faces.new(list(reversed(r0)))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        _new_obj(f"nose_{end}", bm, mat_body, parent, smooth=True)
        # Prominent headlight housing protruding cleanly on the nose front + twin cab windshields
        add_box(parent, f"ws_fr_{end}", (w * 0.80, 0.22, 0.60), (0, yb0 + end * 0.02, z_b + body_h - 0.54), mat_ch, bevel=0.015)
        add_box(parent, f"ws_{end}", (w * 0.72, 0.25, 0.50), (0, yb0 + end * 0.04, z_b + body_h - 0.54), mat_glass, bevel=0.015)
        add_box(parent, f"ws_mid_{end}", (0.12, 0.28, 0.58), (0, yb0 + end * 0.05, z_b + body_h - 0.54), mat_body, bevel=0.01)
        add_cylinder(parent, f"hl_b_{end}", 0.20, 0.19, 0.36, (0, ytip - end * 0.04, z_b + 0.82), mat_body, axis="Y", segs=14, bevel=0.015)
        add_cylinder(parent, f"hl_{end}", 0.15, 0.15, 0.08, (0, ytip + end * 0.14, z_b + 0.82), pal["headlamp"], axis="Y", segs=14, bevel=0.01)

    # Signature PRR gold pinstripes flush along the center body and tapered along each nose!
    for dz in (0.42, 0.62):
        add_box(parent, f"gold_c_{dz:.2f}", (w + 0.04, y_mid * 2.0 + 0.04, 0.085), (0, 0, z_b + dz), mat_gold, bevel=0.01)
        for end in (-1, 1):
            yb0 = end * y_mid
            ym = yb0 + end * ((half_L - 0.35 - y_mid) * 0.72)
            bm_g = bmesh.new()
            z0 = z_b + dz * 0.82
            z1 = z0 + 0.085
            x0 = hw * 0.88 + 0.025
            x1 = hw * 0.80 + 0.025
            for side in (-1, 1):
                sx0, sx1 = side * x0, side * x1
                xi0, xi1 = side * (hw * 0.88 - 0.04), side * (hw * 0.80 - 0.04)
                v = [
                    bm_g.verts.new((sx0, yb0, z0)), bm_g.verts.new((sx0, yb0, z1)),
                    bm_g.verts.new((sx1, ym, z1)), bm_g.verts.new((sx1, ym, z0)),
                    bm_g.verts.new((xi0, yb0, z0)), bm_g.verts.new((xi0, yb0, z1)),
                    bm_g.verts.new((xi1, ym, z1)), bm_g.verts.new((xi1, ym, z0)),
                ]
                bm_g.faces.new((v[0], v[1], v[2], v[3]))
                bm_g.faces.new((v[1], v[5], v[6], v[2]))
                bm_g.faces.new((v[4], v[0], v[3], v[7]))
                bm_g.faces.new((v[3], v[2], v[6], v[7]))
            bmesh.ops.recalc_face_normals(bm_g, faces=bm_g.faces)
            _new_obj(f"gold_n_{end}_{dz:.2f}", bm_g, mat_gold, parent, smooth=False)
    # Framed cab side windows along the center cab body
    for wy in (-y_mid * 0.65, 0.0, y_mid * 0.65):
        add_box(parent, f"cab_sfr_{wy:.1f}", (w + 0.04, 1.38, 0.62), (0, wy, z_b + body_h - 0.64), mat_ch, bevel=0.012)
        add_box(parent, f"cab_sw_{wy:.1f}", (w + 0.06, 1.24, 0.50), (0, wy, z_b + body_h - 0.64), mat_glass, bevel=0.01)

    # Twin diamond pantographs
    for py in (-L * 0.15, L * 0.15):
        add_pantograph(parent, f"panto_{py:.1f}", py, z_b + body_h - 0.04, pal["steel"], pal["red_american"], height=1.35, style="diamond")


def build_electric_crocodile(parent, spec, pal):
    """Articulated European Crocodile electric (Class 1020, Be 4/6 II): low sloped end hoods, tall center cab, pantographs."""
    L = spec["length"]
    half_L = L * 0.5
    mat_body = spec["mat_body"]
    mat_roof = spec.get("mat_roof", pal["grey_light"])
    mat_ch = pal["chassis"]
    mat_steel = pal["steel"]
    mat_glass = pal["cab_glass"]
    w = 2.90
    z_f = 1.12

    add_box(parent, "frame", (w - 0.16, L - 0.70, 0.28), (0, 0, z_f), mat_ch, bevel=0.025)
    add_coupler(parent, "cf", half_L - 0.30, mat_ch, facing=1, european=True)
    add_coupler(parent, "cb", -half_L + 0.30, mat_ch, facing=-1, european=True)

    # Spoked coupled driving wheels + connecting rods on front & rear bogies
    for end in (-1, 1):
        yc = end * (L * 0.26)
        ys = [yc + end * 1.25, yc, yc - end * 1.25]
        for i, yy in enumerate(ys):
            add_spoked_wheel_pair(parent, f"dw_{end}_{i}", yy, 0.62, spec.get("mat_wheel", mat_ch), mat_steel, mat_steel, spokes=12, counterweight=False)
        for side in (-1, 1):
            add_box(parent, f"rod_{end}_{side}", (0.06, 2.70, 0.11), (side * (GAUGE_HALF + 0.14), yc, 0.46), mat_steel, bevel=0.01)

    # Tall central cab house + two long lower sloped end motor hoods
    cab_len = L * 0.36
    z_b = z_f + 0.14
    cab_h = 2.62
    add_box(parent, "center_cab", (w, cab_len, cab_h), (0, 0, z_b + cab_h * 0.5), mat_body, bevel=0.04)
    add_box(parent, "center_roof", (w + 0.14, cab_len + 0.20, 0.24), (0, 0, z_b + cab_h + 0.08), mat_roof, bevel=0.05)
    add_box(parent, "cab_win", (w + 0.04, cab_len * 0.72, 0.64), (0, 0, z_b + cab_h - 0.58), mat_glass, bevel=0.015)

    hood_len = (L - 0.90 - cab_len) * 0.5
    for end in (-1, 1):
        hy = end * (cab_len * 0.5 + hood_len * 0.5)
        add_box(parent, f"hood_{end}", (w * 0.78, hood_len, 1.62), (0, hy, z_b + 0.81), mat_body, bevel=0.06)
        add_box(parent, f"hood_g_{end}", (w * 0.80, hood_len * 0.68, 0.62), (0, hy, z_b + 0.95), pal["dark_steel"], bevel=0.015)
        add_box(parent, f"ws_{end}", (w * 0.82, 0.16, 0.60), (0, end * (cab_len * 0.5 + 0.02), z_b + cab_h - 0.55), mat_glass, bevel=0.01)

    for py in (-cab_len * 0.28, cab_len * 0.28):
        add_pantograph(parent, f"panto_{py:.1f}", py, z_b + cab_h + 0.20, pal["steel"], pal["red_american"], height=1.25, style="diamond")


def build_electric_box(parent, spec, pal):
    """Boxcab, steeplecab, and modern European/US electric locomotives (E111, E18, E44, E60CP, E69, Ee 3/3, E656, Ae 8/14, Brenner, 1-3 BoBo)."""
    L = spec["length"]
    half_L = L * 0.5
    mat_body = spec["mat_body"]
    mat_roof = spec.get("mat_roof", pal["grey_light"])
    mat_stripe = spec.get("mat_stripe", pal["gold_trim"])
    mat_ch = pal["chassis"]
    mat_steel = pal["steel"]
    mat_glass = pal["cab_glass"]
    steeple = spec.get("steeple", False)
    w = spec.get("width", 2.94)
    z_f = 1.12
    body_h = spec.get("height", 2.65)

    add_box(parent, "frame", (w - 0.08, L - 0.68, 0.30), (0, 0, z_f), mat_ch, bevel=0.025)
    add_coupler(parent, "cf", half_L - 0.30, mat_ch, facing=1, european=spec.get("european", True))
    add_coupler(parent, "cb", -half_L + 0.30, mat_ch, facing=-1, european=spec.get("european", True))

    if L < 9.5:
        for i, yy in enumerate((-L * 0.24, L * 0.24)):
            add_spoked_wheel_pair(parent, f"w{i}", yy, 0.56, mat_ch, mat_steel, mat_steel, spokes=10, counterweight=False)
    else:
        axles = 3 if L > 17.5 else 2
        bogie_off = (L - 0.68) * 0.31
        add_bogie(parent, "bf", bogie_off, mat_ch, mat_steel, wheelbase=2.30 if axles == 3 else 1.80, wheel_r=0.45, axles=axles)
        add_bogie(parent, "bb", -bogie_off, mat_ch, mat_steel, wheelbase=2.30 if axles == 3 else 1.80, wheel_r=0.45, axles=axles)

    z_b = z_f + 0.15
    if steeple:
        # Center cab + short sloped low hoods (E69, Ee 3/3, 1-3 BoBo)
        cab_len = L * 0.44
        add_box(parent, "cab", (w, cab_len, body_h), (0, 0, z_b + body_h * 0.5), mat_body, bevel=0.04)
        add_box(parent, "roof", (w + 0.16, cab_len + 0.22, 0.22), (0, 0, z_b + body_h + 0.08), mat_roof, bevel=0.04)
        add_box(parent, "win", (w + 0.04, cab_len * 0.68, 0.68), (0, 0, z_b + body_h - 0.58), mat_glass, bevel=0.015)
        add_box(parent, "ws", (w * 0.78, cab_len + 0.06, 0.62), (0, 0, z_b + body_h - 0.58), mat_glass, bevel=0.015)
        hlen = (L - 0.85 - cab_len) * 0.5
        for end in (-1, 1):
            add_box(parent, f"hood_{end}", (w * 0.74, hlen, body_h * 0.56), (0, end * (cab_len * 0.5 + hlen * 0.5), z_b + body_h * 0.28), mat_body, bevel=0.05)
        add_pantograph(parent, "panto", 0.0, z_b + body_h + 0.18, pal["steel"], pal["red_american"], height=1.35, style="diamond")
    else:
        body_len = L - 0.78
        hw = w * 0.5
        prof = [
            (-hw, z_b), (-hw, z_b + body_h - 0.34), (-hw * 0.86, z_b + body_h - 0.06),
            (0.0, z_b + body_h), (hw * 0.86, z_b + body_h - 0.06), (hw, z_b + body_h - 0.34), (hw, z_b),
        ]
        add_extruded_profile_y(parent, "body", prof, -body_len * 0.5, body_len * 0.5, mat_body, bevel=0.04)
        add_box(parent, "roof_eq", (w * 0.66, body_len * 0.76, 0.24), (0, 0, z_b + body_h + 0.08), mat_roof, bevel=0.03)
        add_box(parent, "stripe", (w + 0.05, body_len + 0.03, 0.38), (0, 0, z_b + body_h * 0.42), mat_stripe, bevel=0.015)
        add_box(parent, "louvers", (w + 0.04, body_len * 0.56, 0.74), (0, 0, z_b + body_h - 0.78), pal["dark_steel"], bevel=0.015)
        for end in (-1, 1):
            ey = end * (body_len * 0.5)
            add_box(parent, f"ws_{end}", (w * 0.78, 0.16, 0.64), (0, ey, z_b + body_h - 0.62), mat_glass, bevel=0.015)
            add_box(parent, f"sw_{end}", (w + 0.04, 1.15, 0.58), (0, ey - end * 1.05, z_b + body_h - 0.62), mat_glass, bevel=0.015)
            add_cylinder(parent, f"hl_{end}", 0.14, 0.14, 0.10, (0, ey + end * 0.03, z_b + 0.68), pal["headlamp"], axis="Y", segs=12, bevel=0.01)
        n_panto = spec.get("pantos", 2 if L > 12.0 else 1)
        pstyle = spec.get("panto_style", "single" if spec.get("modern", False) else "diamond")
        pys = [-body_len * 0.28, body_len * 0.28] if n_panto == 2 else [0.0]
        for i, py in enumerate(pys):
            add_pantograph(parent, f"panto_{i}", py, z_b + body_h + 0.18, pal["steel"], pal["red_american"], height=1.22, style=pstyle)
        # High-voltage roof busbar wire & red ceramic stand-off insulators connecting pantographs
        if n_panto == 2:
            add_cylinder(parent, "hv_bus", 0.028, 0.028, body_len * 0.56, (0.32, 0, z_b + body_h + 0.34), pal["copper"], axis="Y", segs=8, bevel=0.0)
            for iy in (-body_len * 0.14, 0.0, body_len * 0.14):
                add_cylinder(parent, f"hv_ins_{iy:.1f}", 0.06, 0.07, 0.18, (0.32, iy, z_b + body_h + 0.24), pal["red_american"], axis="Z", segs=10, bevel=0.01)


def build_high_speed(parent, spec, pal):
    """High-speed streamlined bullet / TGV / Thalys / Eurostar / Shinkansen / Mag-Lev."""
    L = spec["length"]
    half_L = L * 0.5
    mat_body = spec["mat_body"]
    mat_stripe = spec["mat_stripe"]
    mat_nose = spec.get("mat_nose", mat_body)
    mat_roof = spec.get("mat_roof", pal["grey_light"])
    mat_ch = pal["chassis"]
    mat_steel = pal["steel"]
    mat_glass = pal["cab_glass"]
    maglev = spec.get("maglev", False)
    w = 2.98
    z_b = 0.85 if maglev else 1.02
    body_h = 2.75

    if not maglev:
        add_box(parent, "under", (w - 0.12, L - 0.8, 0.30), (0, 0, z_b), mat_ch, bevel=0.02)
        bogie_off = (L - 1.2) * 0.34
        add_bogie(parent, "bf", bogie_off, mat_ch, mat_steel, wheelbase=2.10, wheel_r=0.42, axles=2)
        add_bogie(parent, "bb", -bogie_off, mat_ch, mat_steel, wheelbase=2.10, wheel_r=0.42, axles=2)
        add_coupler(parent, "cb", -half_L + 0.28, mat_ch, facing=-1)
    else:
        # Futuristic maglev guideway wraparound skirts
        add_box(parent, "mag_skirt", (w + 0.10, L - 1.2, 0.65), (0, 0, 0.42), mat_ch, bevel=0.08)

    nose_len = spec.get("nose_len", 4.6)
    y_body_f = half_L - nose_len
    y_body_b = -half_L + 0.30
    hw = w * 0.5
    prof = [
        (-hw * 0.94, z_b), (-hw, z_b + 0.65), (-hw, z_b + body_h - 0.68),
        (-hw * 0.72, z_b + body_h - 0.12), (0.0, z_b + body_h),
        (hw * 0.72, z_b + body_h - 0.12), (hw, z_b + body_h - 0.68),
        (hw, z_b + 0.65), (hw * 0.94, z_b),
    ]
    add_extruded_profile_y(parent, "carbody", prof, y_body_b, y_body_f, mat_body, bevel=0.04)

    # Aerodynamic chisel/bullet nose (4 smooth rings tapering to tip)
    bm = bmesh.new()
    rings = []
    steps = [
        (0.00, 1.00, 1.00),
        (0.32, 0.94, 0.84),
        (0.66, 0.80, 0.54),
        (0.92, 0.56, 0.28),
        (1.00, 0.26, 0.14),
    ]
    for t, sx, sz in steps:
        yy = y_body_f + t * (nose_len - 0.15)
        ring = [bm.verts.new((x * sx, yy, z_b + 0.12 + (z - z_b) * sz)) for x, z in prof]
        rings.append(ring)
    n = len(prof)
    for k in range(len(rings) - 1):
        r0, r1 = rings[k], rings[k + 1]
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
    bm.faces.new(rings[-1])
    bm.faces.new(list(reversed(rings[0])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _new_obj("aero_nose", bm, mat_nose, parent, smooth=True)

    # Wrap-around tinted cockpit windshield sitting cleanly ON TOP of the aerodynamic nose slope + twin headlights!
    # At t=0.36 along nose_len, roof surface is at z_b+0.12+0.805*body_h sloping down toward +Y.
    vis_y = y_body_f + nose_len * 0.36
    vis_z = z_b + 0.12 + body_h * 0.78
    add_box(parent, "cockpit_fr", (w * 0.74, 1.50, 0.44), (0, vis_y, vis_z - 0.02), mat_ch, bevel=0.04, rot=(-0.44, 0, 0))
    add_box(parent, "cockpit_visor", (w * 0.69, 1.38, 0.44), (0, vis_y + 0.04, vis_z + 0.03), mat_glass, bevel=0.04, rot=(-0.44, 0, 0))
    add_box(parent, "cockpit_post", (0.08, 1.44, 0.46), (0, vis_y + 0.05, vis_z + 0.04), mat_ch, bevel=0.01, rot=(-0.44, 0, 0))
    # Twin aerodynamic front headlights on nose cheeks
    for side in (-1, 1):
        add_cylinder(parent, f"hl_{side}", 0.14, 0.14, 0.24, (side * 0.56, y_body_f + nose_len * 0.78, z_b + 0.12 + body_h * 0.36), pal["headlamp"], axis="Y", segs=12, bevel=0.015)

    # Flush side livery stripe (stops cleanly at y_body_f so it never pokes out of the tapered nose!) + framed passenger windows
    body_span = y_body_f - y_body_b
    body_yc = (y_body_b + y_body_f) * 0.5
    add_box(parent, "stripe", (w + 0.05, body_span - 0.04, 0.44), (0, body_yc, z_b + body_h * 0.42), mat_stripe, bevel=0.02)
    add_box(parent, "win_strip", (w + 0.04, body_span * 0.80, 0.58), (0, body_yc - 0.15, z_b + body_h * 0.68), mat_glass, bevel=0.015)
    # Flush window divider pillars & passenger door seams along the high-speed body
    bm_wp = bmesh.new()
    n_wp = max(6, int((body_span * 0.80) / 1.45))
    w_start = body_yc - 0.15 - body_span * 0.40
    for i in range(n_wp + 1):
        py = w_start + i * ((body_span * 0.80) / n_wp)
        _bm_box(bm_wp, (w + 0.06, 0.16, 0.62), (0, py, z_b + body_h * 0.68))
    _new_obj("win_pillars", bm_wp, mat_body, parent, smooth=False)
    # Recessed dark rear vestibule gasket
    add_box(parent, "rear_vest", (w * 0.68, 0.18, body_h * 0.84), (0, y_body_b - 0.06, z_b + body_h * 0.46), mat_ch, bevel=0.02)

    # Single-arm high-speed pantograph near rear (not on maglev!)
    if not maglev and spec.get("panto", True):
        add_pantograph(parent, "panto", y_body_b + 2.4, z_b + body_h - 0.04, pal["steel"], pal["red_american"], height=1.08, style="single")


# ---------------------------------------------------------------------------
# Wagon Builders (Boxcar, Tank, Flat/Logs/Lumber/Steel/Auto/Weap/Uran, Cattle, Cement, Caboose, Stagecoach)
# ---------------------------------------------------------------------------

def build_boxcar(parent, spec, pal):
    """Planked wood or corrugated steel boxcar / reefer with sliding door, tracks, roofwalk, ladders."""
    L = spec["length"]
    half_L = L * 0.5
    mat_body = spec["mat_body"]
    mat_roof = spec.get("mat_roof", pal["roof_dark"])
    mat_door = spec.get("mat_door", mat_body)
    mat_stripe = spec.get("mat_stripe", None)
    mat_ch = pal["chassis"]
    mat_steel = pal["steel"]

    w = spec.get("width", 2.88)
    body_len = L - 0.70
    z_sill = 1.05
    body_h = spec.get("height", 2.52)

    add_box(parent, "sill", (w - 0.14, body_len + 0.10, 0.24), (0, 0, z_sill), mat_ch, bevel=0.02)
    add_coupler(parent, "cf", half_L - 0.30, mat_ch, facing=1)
    add_coupler(parent, "cb", -half_L + 0.30, mat_ch, facing=-1)
    bogie_off = body_len * 0.33
    add_bogie(parent, "bf", bogie_off, mat_ch, mat_steel, wheelbase=1.52, wheel_r=0.39)
    add_bogie(parent, "bb", -bogie_off, mat_ch, mat_steel, wheelbase=1.52, wheel_r=0.39)

    z_b = z_sill + 0.12
    add_box(parent, "body", (w, body_len, body_h), (0, 0, z_b + body_h * 0.5), mat_body, bevel=0.03)
    if mat_stripe is not None:
        add_box(parent, "stripe", (w + 0.04, body_len + 0.02, 0.34), (0, 0, z_b + body_h * 0.50), mat_stripe, bevel=0.01)

    # Vertical framing ribs or corrugations
    n_ribs = max(6, int(body_len / 1.25))
    for i in range(n_ribs + 1):
        ry = -body_len * 0.46 + i * (body_len * 0.92 / n_ribs)
        if abs(ry) < 1.15:
            continue
        add_box(parent, f"rib_{i}", (w + 0.05, 0.08, body_h * 0.94), (0, ry, z_b + body_h * 0.5), mat_body, bevel=0.01)

    # Sliding side doors + iron door tracks + latch bar, rollers & end ladders/brake wheel!
    door_w = min(2.15, body_len * 0.22)
    add_box(parent, "door", (w + 0.11, door_w, body_h * 0.88), (0, 0, z_b + body_h * 0.48), mat_door, bevel=0.02)
    add_box(parent, "track_hi", (w + 0.14, door_w * 1.9, 0.09), (0, 0, z_b + body_h * 0.94), mat_ch, bevel=0.01)
    add_box(parent, "track_lo", (w + 0.14, door_w * 1.9, 0.09), (0, 0, z_b + 0.08), mat_ch, bevel=0.01)
    bm_hw = bmesh.new()
    for side in (-1, 1):
        sx = side * (w * 0.5 + 0.075)
        # Door latch handle & roller hangers
        _bm_box(bm_hw, (0.05, 0.06, 0.42), (sx, door_w * 0.42, z_b + body_h * 0.38))
        for ry in (-door_w * 0.36, door_w * 0.36):
            _bm_box(bm_hw, (0.05, 0.12, 0.14), (sx, ry, z_b + body_h * 0.92))
        # Side corner steel grab-iron ladder rungs near front end
        for rung in range(5):
            _bm_box(bm_hw, (0.045, 0.38, 0.038), (side * (w * 0.5 + 0.045), body_len * 0.42, z_b + 0.28 + rung * 0.46))
    _new_obj("door_hardware", bm_hw, mat_ch, parent, smooth=False)
    # Full-height end brake mast anchored solidly to underframe sill + spoked brake wheel above roof!
    add_cylinder(parent, "bw_mast", 0.026, 0.026, body_h + 0.50, (0.55, body_len * 0.5 + 0.05, z_sill + (body_h + 0.50) * 0.5), mat_ch, axis="Z", segs=8, bevel=0.0)
    add_ring(parent, "bw_rim", 0.22, 0.17, 0.035, (0.55, body_len * 0.5 + 0.05, z_sill + body_h + 0.50), mat_ch, axis="Z", segs=16)

    # Gently pitched roof + timber roofwalk planks + optional reefer ice hatches
    z_r = z_b + body_h
    hw = w * 0.5 + 0.08
    rprof = [(-hw, z_r - 0.03), (-hw, z_r + 0.05), (0.0, z_r + 0.24), (hw, z_r + 0.05), (hw, z_r - 0.03)]
    add_extruded_profile_y(parent, "roof", rprof, -body_len * 0.52, body_len * 0.52, mat_roof, bevel=0.02)
    add_box(parent, "roofwalk", (0.58, body_len + 0.16, 0.08), (0, 0, z_r + 0.26), pal["wood_dark"], bevel=0.01)
    if spec.get("reefer", False):
        for end in (-1, 1):
            for side in (-1, 1):
                add_box(parent, f"hatch_{end}_{side}", (0.62, 0.62, 0.16), (side * 0.72, end * (body_len * 0.36), z_r + 0.18), mat_ch, bevel=0.015)


def build_tank_car(parent, spec, pal):
    """Cylindrical riveted tank car with expansion dome, walkway, steel cradle straps, and railings."""
    L = spec["length"]
    half_L = L * 0.5
    mat_tank = spec["mat_tank"]
    mat_stripe = spec.get("mat_stripe", None)
    mat_ch = pal["chassis"]
    mat_steel = pal["steel"]
    w = 2.75
    deck_len = L - 0.70
    z_deck = 1.04

    add_box(parent, "deck", (w, deck_len, 0.22), (0, 0, z_deck), mat_ch, bevel=0.02)
    add_coupler(parent, "cf", half_L - 0.30, mat_ch, facing=1)
    add_coupler(parent, "cb", -half_L + 0.30, mat_ch, facing=-1)
    bogie_off = deck_len * 0.33
    add_bogie(parent, "bf", bogie_off, mat_ch, mat_steel, wheelbase=1.48, wheel_r=0.39)
    add_bogie(parent, "bb", -bogie_off, mat_ch, mat_steel, wheelbase=1.48, wheel_r=0.39)

    if spec.get("milk_vats", False):
        # Early RT2 fmlk1: twin upright banded wooden milk vats on flatcar!
        for end in (-1, 1):
            vy = end * (deck_len * 0.25)
            add_cylinder(parent, f"vat_{end}", 1.02, 0.96, 1.85, (0, vy, z_deck + 1.04), mat_tank, axis="Z", segs=22, bevel=0.04)
            for hz in (1.42, 1.92, 2.42):
                add_cylinder(parent, f"hoop_{end}_{hz:.1f}", 1.03, 1.03, 0.06, (0, vy, hz), mat_ch, axis="Z", segs=22, bevel=0.01)
            add_cylinder(parent, f"lid_{end}", 0.42, 0.36, 0.22, (0, vy, z_deck + 2.02), pal["brass"], axis="Z", segs=16, bevel=0.02)
        return

    tank_r = spec.get("tank_r", 1.12)
    tank_len = deck_len - 1.15
    tank_z = z_deck + tank_r + 0.12
    # Main cylindrical barrel + domed hemispherical end caps
    add_cylinder(parent, "tank", tank_r, tank_r, tank_len, (0, 0, tank_z), mat_tank, axis="Y", segs=28, bevel=0.02)
    for end in (-1, 1):
        cap_prof = [(tank_r, 0.0), (tank_r * 0.88, end * 0.22), (tank_r * 0.56, end * 0.40), (0.0, end * 0.48)]
        add_lathe(parent, f"cap_{end}", cap_prof, (0, end * (tank_len * 0.5), tank_z), mat_tank, axis="Y", segs=24)
        # Cradle saddle
        add_box(parent, f"saddle_{end}", (tank_r * 1.85, 0.52, 0.65), (0, end * (tank_len * 0.34), z_deck + 0.36), mat_ch, bevel=0.02)
    # Steel tie-down bands + 3D rivet seam rings + side dome ladder + brake wheel!
    for by in (-tank_len * 0.34, 0.0, tank_len * 0.34):
        add_cylinder(parent, f"band_{by:.1f}", tank_r + 0.03, tank_r + 0.03, 0.09, (0, by, tank_z), mat_ch, axis="Y", segs=28, bevel=0.01)
        add_rivet_ring(parent, f"triv_{by:.1f}", by + 0.06, tank_z, tank_r + 0.012, mat_tank, count=22, r_rivet=0.022)
    if mat_stripe is not None:
        add_cylinder(parent, "stripe", tank_r + 0.02, tank_r + 0.02, tank_len * 0.35, (0, 0, tank_z), mat_stripe, axis="Y", segs=28, bevel=0.01)
    # Top expansion dome, safety valve & side dome access ladder
    add_cylinder(parent, "dome", 0.52, 0.50, 0.58, (0, 0, tank_z + tank_r + 0.16), mat_tank, axis="Z", segs=20, bevel=0.03)
    add_cylinder(parent, "dome_cap", 0.55, 0.45, 0.12, (0, 0, tank_z + tank_r + 0.46), mat_ch, axis="Z", segs=20, bevel=0.02)
    add_cylinder(parent, "outlet", 0.16, 0.14, 0.38, (0, 0, z_deck - 0.18), mat_ch, axis="Z", segs=12, bevel=0.01)
    add_brake_wheel(parent, "brake_w", 0.72, deck_len * 0.48, z_deck + 0.10, mat_ch)
    # Side walkway handrails + vertical ladder stanchions up to dome
    bm_tl = bmesh.new()
    for side in (-1, 1):
        hx = side * (w * 0.48)
        _bm_box(bm_tl, (0.045, deck_len * 0.92, 0.045), (hx, 0, z_deck + 0.92))
        for k in range(-3, 4):
            _bm_box(bm_tl, (0.04, 0.04, 0.92), (hx, k * deck_len * 0.145, z_deck + 0.46))
        # Center access ladder climbing from deck up over tank flank to dome
        lad_h = tank_r * 2.05 + 0.12
        for dy in (-0.22, 0.22):
            _bm_box(bm_tl, (0.04, 0.04, lad_h), (side * (tank_r + 0.08), dy, z_deck + lad_h * 0.5))
        for rz in range(6):
            _bm_box(bm_tl, (0.04, 0.46, 0.035), (side * (tank_r + 0.09), 0, z_deck + 0.35 + rz * 0.36))
    _new_obj("tank_railings", bm_tl, mat_ch, parent, smooth=False)


def build_flat_cargo(parent, spec, pal):
    """Flatcar with visible 3D cargo: logs, lumber, pulpwood, steel beams/coils, auto rack, tank/weapons, uranium, cement."""
    L = spec["length"]
    half_L = L * 0.5
    mat_deck = spec.get("mat_deck", pal["wood_dark"])
    mat_ch = pal["chassis"]
    mat_steel = pal["steel"]
    cargo = spec["cargo_type"]
    w = spec.get("width", 2.84)
    deck_len = L - 0.70
    z_deck = 1.04

    add_box(parent, "sill", (w - 0.14, deck_len, 0.24), (0, 0, z_deck - 0.05), mat_ch, bevel=0.02)
    add_truss_rods(parent, "truss", deck_len * 0.80, z_deck - 0.14, w, mat_ch)
    add_box(parent, "deck_rim_l", (0.14, deck_len + 0.06, 0.20), (-w * 0.5 + 0.05, 0, z_deck + 0.10), mat_deck, bevel=0.02)
    add_box(parent, "deck_rim_r", (0.14, deck_len + 0.06, 0.20), (w * 0.5 - 0.05, 0, z_deck + 0.10), mat_deck, bevel=0.02)
    bm_pl = bmesh.new()
    n_planks = max(20, int(deck_len / 0.30))
    pstep = (deck_len - 0.12) / n_planks
    for i in range(n_planks):
        py = -(deck_len - 0.12) * 0.5 + (i + 0.5) * pstep
        _bm_box(bm_pl, (w - 0.18, pstep * 0.86, 0.09), (0, py, z_deck + 0.16))
    _new_obj("deck_planks", bm_pl, mat_deck, parent, smooth=False)
    add_coupler(parent, "cf", half_L - 0.30, mat_ch, facing=1)
    add_coupler(parent, "cb", -half_L + 0.30, mat_ch, facing=-1)
    add_brake_wheel(parent, "brake_w", 0.84, deck_len * 0.5 + 0.03, z_deck + 0.12, mat_ch)
    bogie_off = deck_len * 0.33
    add_bogie(parent, "bf", bogie_off, mat_ch, mat_steel, wheelbase=1.48, wheel_r=0.39)
    add_bogie(parent, "bb", -bogie_off, mat_ch, mat_steel, wheelbase=1.48, wheel_r=0.39)
    z_top = z_deck + 0.21

    if cargo == "logs":
        # Stacked timber logs with side stakes and chains
        rng = random.Random(spec.get("seed", 42))
        for side in (-1, 1):
            for k in (-0.36, -0.12, 0.12, 0.36):
                add_box(parent, f"stk_{side}_{k:.2f}", (0.09, 0.10, 1.55), (side * (w * 0.46), k * deck_len, z_top + 0.78), mat_ch, bevel=0.01)
        layers = [(5, 0.24, 0.24), (4, 0.23, 0.66), (3, 0.22, 1.06), (2, 0.21, 1.42)]
        for li, (cnt, rad, dz) in enumerate(layers):
            span = (cnt - 1) * (rad * 2.02)
            for i in range(cnt):
                lx = -span * 0.5 + i * (rad * 2.02) + rng.uniform(-0.02, 0.02)
                llen = deck_len * rng.uniform(0.86, 0.95)
                add_cylinder(parent, f"log_{li}_{i}", rad, rad * 0.94, llen, (lx, rng.uniform(-0.15, 0.15), z_top + dz), pal["wood_bark"], axis="Y", segs=12, bevel=0.02)

    elif cargo == "pulpwood":
        # Bulkhead flatcar with stacked short transverse pulpwood logs!
        for end in (-1, 1):
            add_box(parent, f"bh_{end}", (w, 0.20, 2.15), (0, end * (deck_len * 0.48), z_top + 1.08), spec.get("mat_bh", pal["caboose_red"]), bevel=0.02)
        n_cols = max(8, int((deck_len - 0.8) / 0.44))
        step = (deck_len - 0.8) / n_cols
        for row in range(4):
            for i in range(n_cols):
                yy = -(deck_len - 0.8) * 0.5 + (i + 0.5) * step
                add_cylinder(parent, f"pl_{row}_{i}", 0.19, 0.18, w - 0.24, (0, yy, z_top + 0.20 + row * 0.38), pal["wood_pulp"], axis="X", segs=10, bevel=0.015)

    elif cargo == "lumber":
        # Neatly stacked golden sawn lumber bundles with steel strapping
        for side in (-1, 1):
            for k in (-0.34, 0.0, 0.34):
                add_box(parent, f"stk_{side}_{k:.2f}", (0.09, 0.10, 1.45), (side * (w * 0.47), k * deck_len, z_top + 0.72), mat_ch, bevel=0.01)
        b_len = deck_len * 0.44
        for end in (-1, 1):
            by = end * (b_len * 0.53)
            for row in range(4):
                add_box(parent, f"lumb_{end}_{row}", (w * 0.82, b_len, 0.32), (0, by, z_top + 0.17 + row * 0.35), pal["wood_lumber"], bevel=0.015)
            add_box(parent, f"strap_{end}", (w * 0.86, 0.10, 1.44), (0, by, z_top + 0.72), mat_ch, bevel=0.008)

    elif cargo == "steel":
        # Low gondola sides + stacked gleaming metallic steel I-beams & rolled steel coils
        for side in (-1, 1):
            add_box(parent, f"side_{side}", (0.12, deck_len, 0.58), (side * (w * 0.48), 0, z_top + 0.29), pal["dark_steel"], bevel=0.015)
        for end in (-1, 1):
            add_box(parent, f"end_{end}", (w, 0.14, 0.58), (0, end * (deck_len * 0.49), z_top + 0.29), pal["dark_steel"], bevel=0.015)
        # Stacked gleaming rolled steel I-beams running lengthwise + heavy steel coils on top
        bm_ib = bmesh.new()
        for layer in range(3):
            for col in (-0.82, -0.41, 0.0, 0.41, 0.82):
                _bm_box(bm_ib, (0.28, deck_len * 0.88, 0.22), (col, 0, z_top + 0.14 + layer * 0.26))
        _new_obj("steel_beams", bm_ib, pal["steel"], parent, smooth=False)
        for cy in (-deck_len * 0.24, deck_len * 0.24):
            add_ring(parent, f"coil_{cy:.1f}", 0.58, 0.26, 1.35, (0, cy, z_top + 1.32), pal["chrome"], axis="X", segs=20)

    elif cargo == "cement":
        # Twin/triple bulbous pressurized cement hopper silos (iconic RT2 fcemt!)
        mat_silo = spec.get("mat_silo", pal["grey_light"])
        n_silo = 2 if deck_len < 10.5 else 3
        for i in range(n_silo):
            sy = -deck_len * 0.25 + i * (deck_len * 0.50 / max(1, n_silo - 1))
            prof = [(0.50, 0.0), (1.16, 0.55), (1.18, 1.45), (0.85, 1.95), (0.38, 2.15), (0.0, 2.20)]
            add_lathe(parent, f"silo_{i}", prof, (0, sy, z_top), mat_silo, axis="Z", segs=20)
        add_box(parent, "catwalk", (0.52, deck_len * 0.78, 0.08), (0, 0, z_top + 2.24), mat_ch, bevel=0.01)

    elif cargo == "auto":
        # Yellow open bi-level auto rack loaded with colorful miniature 3D cars!
        mat_rack = spec.get("mat_rack", pal["gold_trim"])
        # Upper deck + side frame posts
        add_box(parent, "upper_deck", (w, deck_len * 0.96, 0.12), (0, 0, z_top + 1.32), mat_rack, bevel=0.015)
        for side in (-1, 1):
            for k in (-0.42, -0.14, 0.14, 0.42):
                add_box(parent, f"rp_{side}_{k:.2f}", (0.10, 0.12, 2.45), (side * (w * 0.47), k * deck_len, z_top + 1.22), mat_rack, bevel=0.01)
            add_box(parent, f"rtop_{side}", (0.12, deck_len * 0.96, 0.12), (side * (w * 0.47), 0, z_top + 2.42), mat_rack, bevel=0.01)
        car_mats = [pal["red_american"], pal["blue_coach"], pal["grey_light"]]
        for lvl, dz in ((0, z_top), (1, z_top + 1.38)):
            for ci, cy in enumerate((-deck_len * 0.30, 0.0, deck_len * 0.30)):
                cm = car_mats[(ci + lvl) % len(car_mats)]
                add_box(parent, f"car_b_{lvl}_{ci}", (1.72, 3.30, 0.52), (0, cy, dz + 0.36), cm, bevel=0.08)
                add_box(parent, f"car_w_{lvl}_{ci}", (1.66, 2.55, 0.24), (0, cy, dz + 0.12), mat_ch, bevel=0.03)
                add_box(parent, f"car_c_{lvl}_{ci}", (1.46, 1.75, 0.46), (0, cy - 0.12, dz + 0.80), pal["glass"], bevel=0.06)
                add_box(parent, f"car_r_{lvl}_{ci}", (1.42, 1.55, 0.08), (0, cy - 0.12, dz + 1.04), cm, bevel=0.02)

    elif cargo == "weapons":
        # Military flatcar carrying an olive-drab armored tank with roadwheels, tracks, hatch, turret & muzzle-braked cannon!
        mat_ol = spec["mat_olive"]
        for side in (-1, 1):
            add_box(parent, f"trk_{side}", (0.58, 5.4, 0.85), (side * 1.15, 0, z_top + 0.45), mat_ch, bevel=0.14)
            for rw in range(-2, 3):
                add_cylinder(parent, f"rw_{side}_{rw}", 0.32, 0.32, 0.62, (side * 1.15, rw * 1.05, z_top + 0.36), mat_ol, axis="X", segs=12, bevel=0.01)
        add_box(parent, "hull", (2.35, 5.2, 0.78), (0, 0, z_top + 0.92), mat_ol, bevel=0.08)
        add_box(parent, "engine_deck", (1.95, 1.45, 0.14), (0, -1.75, z_top + 1.34), mat_ch, bevel=0.02)
        add_cylinder(parent, "turret", 0.92, 0.78, 0.68, (0, -0.25, z_top + 1.62), mat_ol, axis="Z", segs=14, bevel=0.04)
        add_cylinder(parent, "cupola", 0.28, 0.26, 0.18, (0.32, -0.45, z_top + 2.02), mat_ol, axis="Z", segs=12, bevel=0.015)
        add_cylinder(parent, "barrel", 0.11, 0.085, 3.65, (0, 2.05, z_top + 1.68), mat_ol, axis="Y", segs=14, bevel=0.01)
        add_cylinder(parent, "muzzle", 0.15, 0.15, 0.28, (0, 3.88, z_top + 1.68), mat_ch, axis="Y", segs=12, bevel=0.015)

    elif cargo == "uranium":
        # Shielded white/silver nuclear casks with cooling fins & hazard markings
        mat_cask = spec.get("mat_cask", pal["grey_light"])
        mat_warn = pal["gold_trim"]
        for cy in (-deck_len * 0.26, 0.0, deck_len * 0.26):
            add_box(parent, f"cask_base_{cy:.1f}", (1.65, 1.65, 0.14), (0, cy, z_top + 0.07), mat_ch, bevel=0.02)
            add_lathe(parent, f"cask_{cy:.1f}", [(0.55, 0.0), (0.98, 0.48), (1.02, 0.95), (0.98, 1.42), (0.55, 1.90), (0.0, 1.96)], (0, cy, z_top + 0.06), mat_cask, axis="Z", segs=18)
            add_cylinder(parent, f"fin_{cy:.1f}", 1.06, 1.06, 0.12, (0, cy, z_top + 1.00), mat_warn, axis="Z", segs=18, bevel=0.01)

    elif cargo == "fert":
        # Fertilizer flat/hopper with twin white/yellow covered bins + discharge chute
        mat_bin = spec.get("mat_bin", pal["grey_light"])
        for cy in (-deck_len * 0.22, deck_len * 0.22):
            add_box(parent, f"bin_{cy:.1f}", (w * 0.88, deck_len * 0.40, 1.55), (0, cy, z_top + 0.78), mat_bin, bevel=0.06)
            add_cylinder(parent, f"cap_{cy:.1f}", 0.55, 0.48, 0.28, (0, cy, z_top + 1.66), pal["gold_trim"], axis="Z", segs=14, bevel=0.02)

    elif cargo == "tires":
        # Bright orange open gondola car packed with stacks of black rubber tires (iconic RT2 ftire!)
        mat_wall = spec.get("mat_wall", pal["orange_flat"])
        wh = 1.25
        for side in (-1, 1):
            add_box(parent, f"tw_{side}", (0.14, deck_len, wh), (side * (w * 0.5 - 0.07), 0, z_top + wh * 0.5), mat_wall, bevel=0.02)
        for end in (-1, 1):
            add_box(parent, f"te_{end}", (w, 0.16, wh), (0, end * (deck_len * 0.5 - 0.08), z_top + wh * 0.5), mat_wall, bevel=0.02)
        n_rows = max(8, int((deck_len - 0.6) / 0.92))
        for i in range(n_rows):
            ty = -(deck_len - 0.8) * 0.5 + (i + 0.5) * ((deck_len - 0.8) / n_rows)
            for sx in (-0.58, 0.58):
                add_ring(parent, f"tire_{i}_{sx:.1f}", 0.46, 0.22, 0.32, (sx, ty, z_top + 1.08), pal["tire_rubber"], axis="Y", segs=16)

    elif cargo == "rubber_vats":
        # Red flatcar carrying 3 big white cylindrical latex/rubber vats (iconic RT2 frubb!)
        mat_vat = spec.get("mat_vat", pal["grey_light"])
        for i, vy in enumerate((-deck_len * 0.30, 0.0, deck_len * 0.30)):
            add_cylinder(parent, f"rvat_{i}", 0.96, 0.96, 1.65, (0, vy, z_top + 0.84), mat_vat, axis="Z", segs=22, bevel=0.04)
            for hz in (0.42, 1.24):
                add_cylinder(parent, f"rhoop_{i}_{hz:.1f}", 0.98, 0.98, 0.06, (0, vy, z_top + hz), mat_ch, axis="Z", segs=22, bevel=0.01)


def build_cattle_car(parent, spec, pal):
    """Iconic bright yellow slatted wooden livestock car."""
    L = spec["length"]
    half_L = L * 0.5
    mat_body = spec["mat_body"]
    mat_roof = pal["roof_dark"]
    mat_ch = pal["chassis"]
    mat_steel = pal["steel"]
    w = 2.84
    body_len = L - 0.70
    z_sill = 1.04
    body_h = 2.40

    add_box(parent, "sill", (w - 0.14, body_len + 0.10, 0.24), (0, 0, z_sill), mat_ch, bevel=0.02)
    add_coupler(parent, "cf", half_L - 0.30, mat_ch, facing=1)
    add_coupler(parent, "cb", -half_L + 0.30, mat_ch, facing=-1)
    bogie_off = body_len * 0.33
    add_bogie(parent, "bf", bogie_off, mat_ch, mat_steel, wheelbase=1.48, wheel_r=0.39)
    add_bogie(parent, "bb", -bogie_off, mat_ch, mat_steel, wheelbase=1.48, wheel_r=0.39)

    z_b = z_sill + 0.12
    # Dark interior core + horizontal slats + vertical posts + diagonal bracing + sliding door hardware + roofwalk & brake wheel!
    add_truss_rods(parent, "truss", body_len * 0.80, z_sill - 0.10, w, mat_ch)
    add_box(parent, "inner", (w - 0.26, body_len - 0.26, body_h - 0.16), (0, 0, z_b + body_h * 0.5), pal["interior"], bevel=0.01)
    for row in range(7):
        sz = z_b + 0.16 + row * (body_h - 0.24) / 6.5
        add_box(parent, f"slat_{row}", (w, body_len, 0.18), (0, 0, sz), mat_body, bevel=0.012)
    for i in range(7):
        py = -body_len * 0.48 + i * (body_len * 0.96 / 6.0)
        add_box(parent, f"post_{i}", (w + 0.06, 0.14, body_h), (0, py, z_b + body_h * 0.5), mat_body, bevel=0.01)
    add_box(parent, "door", (w + 0.10, 1.85, body_h * 0.90), (0, 0, z_b + body_h * 0.48), mat_body, bevel=0.015)
    add_box(parent, "dtrack_hi", (w + 0.13, 3.4, 0.08), (0, 0, z_b + body_h * 0.94), mat_ch, bevel=0.01)
    add_box(parent, "dtrack_lo", (w + 0.13, 3.4, 0.08), (0, 0, z_b + 0.08), mat_ch, bevel=0.01)
    add_cylinder(parent, "bw_mast", 0.025, 0.025, body_h + 0.46, (0.55, body_len * 0.5 + 0.05, z_sill + (body_h + 0.46) * 0.5), mat_ch, axis="Z", segs=8, bevel=0.0)
    add_ring(parent, "bw_rim", 0.21, 0.16, 0.035, (0.55, body_len * 0.5 + 0.05, z_sill + body_h + 0.46), mat_ch, axis="Z", segs=16)
    # Pitched roof + timber roofwalk
    z_r = z_b + body_h
    hw = w * 0.5 + 0.08
    add_extruded_profile_y(parent, "roof", [(-hw, z_r - 0.03), (-hw, z_r + 0.05), (0, z_r + 0.22), (hw, z_r + 0.05), (hw, z_r - 0.03)], -body_len * 0.52, body_len * 0.52, mat_roof, bevel=0.02)
    add_box(parent, "roofwalk", (0.54, body_len + 0.12, 0.07), (0, 0, z_r + 0.24), pal["wood_dark"], bevel=0.01)


def build_caboose(parent, spec, pal):
    """Classic reddish-brown wooden caboose with end platforms, railings, raised cupola, and stovepipe."""
    L = spec["length"]
    half_L = L * 0.5
    mat_body = spec["mat_body"]
    mat_roof = pal["roof_dark"]
    mat_trim = pal["gold_trim"]
    mat_ch = pal["chassis"]
    mat_steel = pal["steel"]
    mat_glass = pal["cab_glass"]
    w = 2.84
    z_floor = 1.06
    plat = 1.15
    body_len = L - 0.65 - 2.0 * plat
    body_h = 2.22

    add_box(parent, "sill", (w - 0.10, L - 0.65, 0.26), (0, 0, z_floor), mat_ch, bevel=0.02)
    add_coupler(parent, "cf", half_L - 0.30, mat_ch, facing=1)
    add_coupler(parent, "cb", -half_L + 0.30, mat_ch, facing=-1)
    bogie_off = (L - 0.65) * 0.30
    add_bogie(parent, "bf", bogie_off, mat_ch, mat_steel, wheelbase=1.50, wheel_r=0.39)
    add_bogie(parent, "bb", -bogie_off, mat_ch, mat_steel, wheelbase=1.50, wheel_r=0.39)

    z_b = z_floor + 0.13
    add_box(parent, "body", (w, body_len, body_h), (0, 0, z_b + body_h * 0.5), mat_body, bevel=0.03)
    # Side windows with trim frames
    for wy in (-body_len * 0.28, body_len * 0.28):
        add_box(parent, f"win_{wy:.1f}", (w + 0.04, 1.05, 0.72), (0, wy, z_b + body_h * 0.58), mat_glass, bevel=0.015)
    # End platform railings & vertical ladders
    for end in (-1, 1):
        py = end * (body_len * 0.5 + plat - 0.10)
        add_box(parent, f"rail_{end}", (w - 0.16, 0.07, 0.07), (0, py, z_b + 0.96), mat_ch, bevel=0.01)
        for rx in (-w * 0.44, -w * 0.18, w * 0.18, w * 0.44):
            add_cylinder(parent, f"rp_{end}_{rx:.1f}", 0.032, 0.032, 0.96, (rx, py, z_b + 0.48), mat_ch, axis="Z", segs=8, bevel=0.0)

    # Arched main roof overhanging end platforms
    z_r = z_b + body_h
    hw = w * 0.5 + 0.14
    rprof = [(-hw, z_r - 0.04), (-hw, z_r + 0.05), (0, z_r + 0.28), (hw, z_r + 0.05), (hw, z_r - 0.04)]
    add_extruded_profile_y(parent, "roof", rprof, -(body_len * 0.5 + plat), (body_len * 0.5 + plat), mat_roof, bevel=0.02)

    # Iconic raised observation cupola (offset slightly forward to match 8-dir RT2 fcab1!)
    cup_y = body_len * 0.08
    cup_len = body_len * 0.36
    cup_h = 1.05
    add_box(parent, "cupola", (w * 0.88, cup_len, cup_h), (0, cup_y, z_r + 0.18 + cup_h * 0.5), mat_body, bevel=0.03)
    add_box(parent, "cup_win_s", (w * 0.91, cup_len * 0.65, 0.48), (0, cup_y, z_r + 0.18 + cup_h * 0.56), mat_glass, bevel=0.01)
    add_box(parent, "cup_win_f", (w * 0.68, cup_len + 0.04, 0.48), (0, cup_y, z_r + 0.18 + cup_h * 0.56), mat_glass, bevel=0.01)
    chw = w * 0.48 + 0.08
    c_z = z_r + 0.18 + cup_h
    add_extruded_profile_y(parent, "cup_roof", [(-chw, c_z - 0.03), (-chw, c_z + 0.04), (0, c_z + 0.20), (chw, c_z + 0.04), (chw, c_z - 0.03)], cup_y - cup_len * 0.58, cup_y + cup_len * 0.58, mat_roof, bevel=0.02)
    # Stovepipe chimney, timber roofwalk, end brake wheel & brass rear marker lanterns!
    add_cylinder(parent, "stovepipe", 0.09, 0.09, 0.95, (0.55, -body_len * 0.28, z_r + 0.58), mat_ch, axis="Z", segs=10, bevel=0.01)
    add_box(parent, "roofwalk", (0.52, body_len + plat * 1.6, 0.07), (0, 0, z_r + 0.30), pal["wood_dark"], bevel=0.01)
    add_brake_wheel(parent, "brake_w", 0.54, body_len * 0.5 + plat - 0.16, z_b, mat_ch)
    for side in (-1, 1):
        add_cylinder(parent, f"marker_{side}", 0.09, 0.08, 0.24, (side * (w * 0.44), -(body_len * 0.5 + plat - 0.10), z_b + 1.07), pal["brass"], axis="Z", segs=10, bevel=0.01)


def build_stagecoach(parent, spec, pal):
    """Early 1830s 3-compartment stagecoach passenger carriage (fpas0)."""
    L = spec["length"]
    half_L = L * 0.5
    mat_body = spec["mat_body"]
    mat_roof = spec.get("mat_roof", pal["grey_light"])
    mat_trim = pal["gold_trim"]
    mat_ch = pal["chassis"]
    mat_steel = pal["steel"]
    mat_glass = pal["glass"]
    w = 2.48
    z_f = 0.92

    add_box(parent, "frame", (w - 0.10, L - 0.65, 0.22), (0, 0, z_f), mat_ch, bevel=0.02)
    add_coupler(parent, "cf", half_L - 0.28, mat_ch, facing=1, european=True)
    add_coupler(parent, "cb", -half_L + 0.28, mat_ch, facing=-1, european=True)
    for i, yy in enumerate((-L * 0.30, 0.0, L * 0.30)):
        add_spoked_wheel_pair(parent, f"w{i}", yy, 0.46, mat_body, mat_steel, mat_steel, spokes=10, counterweight=False)

    # Three sculpted coach compartments with framed doors, brass handles, footboards, leaf springs & roof luggage trunks!
    for side in (-1, 1):
        add_box(parent, f"fboard_{side}", (0.28, L - 0.85, 0.06), (side * (w * 0.5 + 0.08), 0, z_f - 0.18), pal["wood_dark"], bevel=0.01)
        for yy in (-L * 0.30, 0.0, L * 0.30):
            add_leaf_spring(parent, f"sspr_{side}_{yy:.1f}", side * (GAUGE_HALF + 0.14), yy, 0.72, 0.78, mat_ch)
    comp_len = (L - 1.10) / 3.0
    z_b = z_f + 0.12
    for i in range(3):
        cy = -(L - 1.10) * 0.5 + (i + 0.5) * comp_len
        add_box(parent, f"c_{i}", (w, comp_len - 0.10, 1.72), (0, cy, z_b + 0.86), mat_body, bevel=0.06)
        add_box(parent, f"cw_{i}", (w + 0.04, comp_len * 0.62, 0.62), (0, cy, z_b + 1.20), mat_glass, bevel=0.015)
        add_box(parent, f"csill_{i}", (w + 0.08, comp_len * 0.68, 0.06), (0, cy, z_b + 0.88), mat_trim, bevel=0.01)
        add_box(parent, f"ct_{i}", (w + 0.05, comp_len - 0.08, 0.09), (0, cy, z_b + 0.74), mat_trim, bevel=0.01)
        for side in (-1, 1):
            add_cylinder(parent, f"chnd_{i}_{side}", 0.035, 0.035, 0.08, (side * (w * 0.5 + 0.04), cy + comp_len * 0.18, z_b + 0.78), pal["brass"], axis="X", segs=8, bevel=0.008)
    # Continuous cream roof + wrought-iron luggage railing + strapped wooden luggage trunks on roof!
    z_r = z_b + 1.72
    hw = w * 0.5 + 0.10
    add_extruded_profile_y(parent, "roof", [(-hw, z_r - 0.03), (-hw, z_r + 0.04), (0, z_r + 0.22), (hw, z_r + 0.04), (hw, z_r - 0.03)], -L * 0.46, L * 0.46, mat_roof, bevel=0.02)
    for side in (-1, 1):
        add_box(parent, f"lug_{side}", (0.05, L * 0.78, 0.22), (side * (w * 0.40), 0, z_r + 0.24), mat_ch, bevel=0.01)
    for ty, tw, tl, th in ((-L * 0.22, 1.15, 0.85, 0.44), (0.12, 1.25, 0.96, 0.50), (L * 0.24, 1.05, 0.76, 0.40)):
        add_box(parent, f"trunk_{ty:.1f}", (tw, tl, th), (0, ty, z_r + 0.20 + th * 0.5), pal["wood_dark"], bevel=0.03)
        add_box(parent, f"tstrap_{ty:.1f}", (tw + 0.04, 0.07, th + 0.04), (0, ty, z_r + 0.20 + th * 0.5), pal["brass"], bevel=0.01)
