"""Build the 5 new station scene layers: sdvcanop, sdvnews, sdvcrane, sdvpens, sdvgardn."""

import math
import random

from scene_core import SceneBuilder, add_ground_skirt
from scene_mats import plaster_mat, sign_mat, wood_mat


def build_sdvcanop(scene, pal):
    """Platform roof of iron and glass along the track (east platform extension)."""
    objs = []
    b = SceneBuilder("sdvcanop", scene)

    s0, s1 = 41.2, 53.6
    n0, n1 = 24.3, 28.6
    plat_z = 0.62
    col_top = 3.55
    ridge_z = 4.65
    nm = 0.5 * (n0 + n1)

    coping_mats = [pal["stone_coping"], pal["stone_coping_b"], pal["stone_coping_c"]]
    n_cop = 7
    for i in range(n_cop):
        cs0 = s0 + (s1 - s0) * (i / n_cop) + 0.02
        cs1 = s0 + (s1 - s0) * ((i + 1) / n_cop) - 0.02
        b.add_box(cs0, cs1, n0, n0 + 0.50, 0.0, plat_z + 0.03, coping_mats[i % 3])
    b.add_box(s0, s1, n0 + 0.45, n1, 0.0, plat_z - 0.06, pal["stone_grey"])
    b.add_box(s0, s1, n0 + 0.45, n1, plat_z - 0.06, plat_z, pal["wood_plank"])

    bays = 4
    col_ns = (n0 + 0.72, n1 - 0.72)
    for i in range(bays + 1):
        cs = s0 + 0.6 + (s1 - s0 - 1.2) * (i / bays)
        for cn in col_ns:
            b.add_cylinder(cs, cn, plat_z, plat_z + 0.48, 0.14, 0.11, segs=8, mat=pal["iron_green"])
            b.add_cylinder(cs, cn, plat_z + 0.48, col_top, 0.085, 0.075, segs=8, mat=pal["iron_green"])
            b.add_box_center(cs, cn, col_top - 0.06, 0.24, 0.24, 0.14, pal["stone_cream"])
            for side in (-1, 1):
                if (i == 0 and side == -1) or (i == bays and side == 1):
                    continue
                b.add_beam((cs, cn, col_top - 0.68), (cs + side * 0.68, cn, col_top - 0.04), 0.065, pal["iron_green"])
        b.add_beam((cs, n0 - 0.1, col_top), (cs, nm, ridge_z), 0.08, pal["iron_dark"], 0.11)
        b.add_beam((cs, n1 + 0.1, col_top), (cs, nm, ridge_z), 0.08, pal["iron_dark"], 0.11)
        b.add_beam((cs, col_ns[0], col_top + 0.05), (cs, col_ns[1], col_top + 0.05), 0.05, pal["iron_dark"])
        b.add_beam((cs, nm, col_top + 0.05), (cs, nm, ridge_z), 0.055, pal["iron_dark"])
        for cn in col_ns:
            b.add_beam((cs, cn, col_top - 0.55), (cs, cn + (0.65 if cn < nm else -0.65), col_top + 0.05), 0.06, pal["iron_green"])

    for cn in col_ns:
        b.add_box(s0 - 0.2, s1 + 0.2, cn - 0.07, cn + 0.07, col_top - 0.12, col_top + 0.08, pal["iron_green"])
    for en_edge in (n0 - 0.12, n1 + 0.12):
        b.add_box(s0 - 0.25, s1 + 0.25, en_edge - 0.04, en_edge + 0.04, col_top - 0.24, col_top + 0.06, pal["iron_green"])
        b.add_box(s0 - 0.25, s1 + 0.25, en_edge - 0.05, en_edge + 0.05, col_top - 0.28, col_top - 0.20, pal["stone_cream"])

    t = 0.035
    for side in (-1, 1):
        ny = (n0 - 0.14) if side == -1 else (n1 + 0.14)
        ny_mid = ny + (nm - ny) * 0.22
        z_mid = col_top + (ridge_z - col_top) * 0.22
        pts_gl = [
            (s0 - 0.15, ny_mid, z_mid), (s1 + 0.15, ny_mid, z_mid),
            (s1 + 0.15, nm, ridge_z), (s0 - 0.15, nm, ridge_z),
            (s0 - 0.15, ny_mid, z_mid + t), (s1 + 0.15, ny_mid, z_mid + t),
            (s1 + 0.15, nm, ridge_z + t), (s0 - 0.15, nm, ridge_z + t),
        ]
        faces = [(4, 5, 6, 7), (3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        b.add_poly(pts_gl, faces, pal["canopy_glass"])
        pts_sl = [
            (s0 - 0.22, ny, col_top), (s1 + 0.22, ny, col_top),
            (s1 + 0.22, ny_mid, z_mid), (s0 - 0.22, ny_mid, z_mid),
            (s0 - 0.22, ny, col_top + 0.06), (s1 + 0.22, ny, col_top + 0.06),
            (s1 + 0.22, ny_mid, z_mid + 0.06), (s0 - 0.22, ny_mid, z_mid + 0.06),
        ]
        b.add_poly(pts_sl, faces, pal["roof_slate"])
        for k in range(13):
            bs = s0 - 0.1 + (s1 - s0 + 0.2) * (k / 12)
            b.add_beam((bs, ny_mid, z_mid + 0.03), (bs, nm, ridge_z + 0.03), 0.04, pal["iron_dark"], 0.05)

    b.add_beam((s0 - 0.2, nm, ridge_z + 0.05), (s1 + 0.2, nm, ridge_z + 0.05), 0.14, pal["iron_dark"], 0.12)
    b.add_box(s0 + 0.4, s1 - 0.4, nm - 0.36, nm + 0.36, ridge_z + 0.06, ridge_z + 0.32, pal["iron_green"])
    b.add_hipped_roof(s0 + 0.3, s1 - 0.3, nm - 0.42, nm + 0.42, ridge_z + 0.32, 0.28, pal["iron_dark"], pal["ridge_grey"], overhang=0.14)

    for ls in (s0 + 3.6, s1 - 3.6):
        b.add_cylinder(ls, nm, col_top + 0.05, col_top - 0.52, 0.025, 0.025, segs=6, mat=pal["iron_dark"])
        b.add_box_center(ls, nm, col_top - 0.68, 0.26, 0.26, 0.34, pal["canopy_glass"])
        b.add_cone(ls, nm, col_top - 0.52, col_top - 0.38, 0.20, segs=6, mat=pal["iron_dark"])

    objs.append(add_ground_skirt(scene, s0 - 1.0, s1 + 1.2, n0 - 0.8, n1 + 1.2, pal["gravel"], z=0.010, feather=1.0, name="sdvcanop_Skirt"))
    objs.append(b.build())
    return objs


def build_sdvnews(scene, pal):
    """Newsstand kiosk with papers, racks, clear NEWS & PAPERS sign & awning on the platform."""
    objs = []
    b = SceneBuilder("sdvnews", scene)

    s0, s1 = 12.6, 15.6
    n0, n1 = 24.9, 26.7
    base_z = 0.62
    wall_h = 2.45
    sm = 0.5 * (s0 + s1)

    b.add_box(s0 - 0.18, s1 + 0.18, n0 - 0.18, n1 + 0.18, 0.0, base_z, pal["stone_coping"])
    b.add_box(s0, s1, n0, n1, base_z, base_z + 0.96, pal["iron_green"])
    b.add_box(s0 + 0.03, s1 - 0.03, n0 + 0.03, n1 - 0.03, base_z + 0.96, base_z + wall_h, pal["wood_clap_cream"])
    for sx in (s0, s1):
        for ny in (n0, n1):
            b.add_box_center(sx, ny, base_z + wall_h * 0.5, 0.14, 0.14, wall_h, pal["wood_dark"])
    b.add_box(s0 - 0.06, s1 + 0.06, n0 - 0.06, n1 + 0.06, base_z + 0.92, base_z + 1.02, pal["wood_oak"])
    b.add_box(s0 - 0.08, s1 + 0.08, n0 - 0.08, n1 + 0.08, base_z + wall_h - 0.10, base_z + wall_h + 0.04, pal["wood_dark"])

    b.add_box(s0 + 0.15, s1 - 0.15, n0 - 0.34, n0 + 0.06, base_z + 0.90, base_z + 1.00, pal["wood_oak"])
    b.add_window(sm, n0, base_z + 1.02, 2.25, 0.90, '-n', pal["wood_dark"], pal["glass"], panes=(3, 1))
    b.add_window(s0, 0.5 * (n0 + n1), base_z + 1.02, 1.15, 0.90, '-s', pal["wood_dark"], pal["glass"], panes=(2, 1))

    paper_white = plaster_mat("newsprint", (0.82, 0.78, 0.68), roughness=0.88, grime=0.2)
    paper_mag = plaster_mat("magazine_red", (0.56, 0.12, 0.09), roughness=0.72, grime=0.2)
    paper_blue = plaster_mat("magazine_blue", (0.12, 0.22, 0.46), roughness=0.72, grime=0.2)
    for idx, ps in enumerate((s0 + 0.55, s0 + 1.05, s0 + 1.55, s0 + 2.05, s0 + 2.50)):
        h_stk = 0.09 + (idx % 3) * 0.04
        b.add_box(ps - 0.16, ps + 0.16, n0 - 0.30, n0 - 0.04, base_z + 1.00, base_z + 1.00 + h_stk, paper_white)
        if idx % 2 == 1:
            b.add_box(ps - 0.13, ps + 0.13, n0 - 0.27, n0 - 0.07, base_z + 1.00 + h_stk, base_z + 1.03 + h_stk, paper_mag if idx == 1 else paper_blue)

    b.add_box(s0 + 0.35, s1 - 0.35, n0 - 0.42, n0 - 0.02, base_z + 0.12, base_z + 0.72, pal["wood_oak"])
    for k in range(5):
        ps = s0 + 0.58 + k * 0.46
        mat_p = (paper_white, paper_mag, paper_white, paper_blue, paper_white)[k]
        b.add_box(ps - 0.15, ps + 0.15, n0 - 0.46, n0 - 0.38, base_z + 0.22, base_z + 0.62, mat_p)

    # Awning cleanly below the NEWS & PAPERS fascia signboard!
    n_out = n0 - 0.82
    z_top = base_z + 1.98
    z_low = base_z + 1.62
    pts = [
        (s0 - 0.05, n_out, z_low), (s1 + 0.05, n_out, z_low),
        (s1 + 0.05, n0, z_top), (s0 - 0.05, n0, z_top),
        (s0 - 0.05, n_out, z_low - 0.16), (s1 + 0.05, n_out, z_low - 0.16),
    ]
    b.add_poly(pts, [(0, 1, 2, 3), (4, 5, 1, 0), (0, 3, 4), (1, 5, 2)], pal["awning_green"])
    for sx in (s0, s1):
        b.add_beam((sx, n0, z_low - 0.22), (sx, n_out + 0.04, z_low), 0.028, pal["iron_dark"])

    sg = sign_mat("sign_news", "NEWS & PAPERS")
    objs.append(b.add_sign_panel(sm, n0 - 0.05, base_z + 2.22, 2.45, 0.36, '-n', sg, pal["wood_dark"], thickness=0.05))

    b.add_hipped_roof(s0, s1, n0, n1, base_z + wall_h, 0.72, pal["roof_slate"], pal["ridge_grey"], pal["wood_dark"], overhang=0.26, finials=True)
    objs.append(add_ground_skirt(scene, s0 - 0.7, s1 + 0.7, n0 - 0.8, n1 + 0.7, pal["gravel"], z=0.010, feather=0.65, name="sdvnews_Skirt", alpha_scale=0.55))
    objs.append(b.build())
    return objs


def build_sdvcrane(scene, pal):
    """Cast-iron slewing goods crane with stone/timber loading platform and freight crates."""
    objs = []
    b = SceneBuilder("sdvcrane", scene)

    s0, s1 = 54.0, 62.2
    n0, n1 = 24.8, 29.8
    deck_z = 1.05

    b.add_box(s0, s1, n0, n1, 0.0, deck_z - 0.12, pal["stone_grey"])
    b.add_box(s0 - 0.05, s1 + 0.05, n0 - 0.05, n1 + 0.05, deck_z - 0.12, deck_z, pal["wood_weathered"])
    b.add_box(s0, s1, n0 - 0.16, n0, deck_z - 0.30, deck_z - 0.05, pal["wood_dark"])
    b.add_poly(
        [(s1, n0 + 0.5, 0.0), (s1 + 2.4, n0 + 0.5, 0.0), (s1 + 2.4, n1 - 0.5, 0.0), (s1, n1 - 0.5, 0.0),
         (s1, n0 + 0.5, deck_z), (s1, n1 - 0.5, deck_z)],
        [(0, 1, 2, 3), (4, 1, 2, 5), (0, 1, 4), (3, 5, 2), (0, 4, 5, 3)],
        pal["stone_coping"],
    )

    sc, nc = 57.6, 26.8
    b.add_cylinder(sc, nc, deck_z, deck_z + 0.45, 0.92, 0.72, segs=8, mat=pal["iron_dark"], smooth=False)
    b.add_cylinder(sc, nc, deck_z + 0.45, deck_z + 1.55, 0.42, 0.30, segs=10, mat=pal["iron_green"])
    b.add_cylinder(sc, nc, deck_z + 1.55, deck_z + 2.95, 0.24, 0.18, segs=10, mat=pal["iron_dark"])
    b.add_box(sc + 0.25, sc + 1.45, nc + 0.15, nc + 1.25, deck_z + 0.75, deck_z + 1.75, pal["iron_dark"])
    b.add_cyl_axis((sc - 0.45, nc + 0.25, deck_z + 1.45), (sc + 0.45, nc + 0.25, deck_z + 1.45), 0.18, 0.18, segs=12, mat=pal["iron_rust"])
    b.add_cyl_axis((sc - 0.52, nc + 0.25, deck_z + 1.45), (sc - 0.44, nc + 0.25, deck_z + 1.45), 0.52, 0.52, segs=14, mat=pal["iron_dark"])

    jib_base = (sc - 0.15, nc - 0.15, deck_z + 1.15)
    jib_tip = (sc - 2.35, nc - 1.95, deck_z + 4.95)
    mast_top = (sc, nc, deck_z + 2.90)
    b.add_beam(jib_base, jib_tip, 0.24, pal["iron_green"], 0.28)
    for off in (-0.12, 0.12):
        b.add_cyl_axis((mast_top[0] + off, mast_top[1], mast_top[2]), (jib_tip[0] + off, jib_tip[1], jib_tip[2]), 0.032, 0.032, segs=6, mat=pal["iron_dark"])
    b.add_cylinder(jib_tip[0], jib_tip[1], jib_tip[2] - 0.18, jib_tip[2] + 0.18, 0.22, 0.22, segs=10, mat=pal["iron_rust"])

    hook_z = deck_z + 2.35
    b.add_cyl_axis((jib_tip[0], jib_tip[1], jib_tip[2] - 0.1), (jib_tip[0], jib_tip[1], hook_z), 0.025, 0.025, segs=6, mat=pal["iron_dark"])
    b.add_box_center(jib_tip[0], jib_tip[1], hook_z - 0.12, 0.22, 0.22, 0.24, pal["iron_rust"])
    crate_mat = wood_mat("crate_light", (0.48, 0.32, 0.15), tex_name="boards", meters=1.4)
    b.add_box_center(jib_tip[0], jib_tip[1], hook_z - 0.72, 1.05, 0.85, 0.82, crate_mat)
    b.add_beam((jib_tip[0], jib_tip[1], hook_z - 0.15), (jib_tip[0] - 0.50, jib_tip[1], hook_z - 0.35), 0.025, pal["iron_dark"])
    b.add_beam((jib_tip[0], jib_tip[1], hook_z - 0.15), (jib_tip[0] + 0.50, jib_tip[1], hook_z - 0.35), 0.025, pal["iron_dark"])

    crates = [
        (59.8, 26.2, 1.25, 1.05, 0.95, 0.0),
        (61.1, 26.4, 1.00, 0.95, 0.85, 0.0),
        (60.2, 26.3, 0.90, 0.82, 0.78, 0.95),
        (55.4, 28.4, 1.35, 1.10, 0.92, 0.0),
        (56.9, 28.6, 1.10, 0.95, 0.88, 0.0),
        (55.8, 28.5, 0.95, 0.85, 0.75, 0.92),
    ]
    for cs, cn, ws, wn, hz, zoff in crates:
        b.add_box_center(cs, cn, deck_z + zoff + hz * 0.5, ws, wn, hz, crate_mat)
        b.add_box_center(cs, cn, deck_z + zoff + hz * 0.5, ws + 0.05, wn + 0.05, 0.10, pal["wood_oak"])
    for bs, bn in ((59.6, 28.2), (60.4, 28.4), (61.2, 28.1)):
        b.add_cylinder(bs, bn, deck_z, deck_z + 0.92, 0.32, 0.30, segs=10, mat=pal["wood_oak"])
        b.add_cylinder(bs, bn, deck_z + 0.22, deck_z + 0.27, 0.34, 0.34, segs=10, mat=pal["iron_dark"])
        b.add_cylinder(bs, bn, deck_z + 0.68, deck_z + 0.73, 0.33, 0.33, segs=10, mat=pal["iron_dark"])

    objs.append(add_ground_skirt(scene, s0 - 1.5, s1 + 3.4, n0 - 1.0, n1 + 1.6, pal["gravel"], z=0.012, feather=1.3, name="sdvcrane_Skirt"))
    objs.append(b.build())
    return objs


def _add_cow(b, sc, nc, z0, yaw_deg, mat_body, mat_spot, mat_dark, scale=1.0):
    cy = math.cos(math.radians(yaw_deg))
    sy = math.sin(math.radians(yaw_deg))

    def pt(lx, ly, lz):
        return (sc + (lx * cy - ly * sy) * scale, nc + (lx * sy + ly * cy) * scale, z0 + lz * scale)

    b.add_cyl_axis(pt(-0.68, 0.0, 0.92), pt(0.62, 0.0, 0.95), 0.34 * scale, 0.36 * scale, segs=10, mat=mat_body)
    b.add_cyl_axis(pt(-0.18, 0.0, 0.93), pt(0.24, 0.0, 0.94), 0.355 * scale, 0.365 * scale, segs=10, mat=mat_spot)
    b.add_cyl_axis(pt(0.55, 0.0, 0.98), pt(0.92, 0.0, 1.18), 0.21 * scale, 0.16 * scale, segs=8, mat=mat_body)
    b.add_cyl_axis(pt(0.86, 0.0, 1.18), pt(1.18, 0.0, 1.04), 0.17 * scale, 0.12 * scale, segs=8, mat=mat_body)
    for side in (-1, 1):
        b.add_cyl_axis(pt(0.88, side * 0.12, 1.28), pt(0.92, side * 0.28, 1.38), 0.03 * scale, 0.012 * scale, segs=6, mat=mat_dark)
    for lx in (-0.52, 0.45):
        for ly in (-0.18, 0.18):
            b.add_cyl_axis(pt(lx, ly, 0.72), pt(lx, ly, 0.0), 0.075 * scale, 0.055 * scale, segs=6, mat=mat_body)
    b.add_cyl_axis(pt(-0.68, 0.0, 1.02), pt(-0.84, 0.0, 0.42), 0.025 * scale, 0.02 * scale, segs=5, mat=mat_dark)


def build_sdvpens(scene, pal):
    """Timber cattle pens with slatted loading ramp, water trough, grass tufts, and cattle."""
    objs = []
    b = SceneBuilder("sdvpens", scene)

    s0, s1 = 46.0, 56.5
    n0, n1 = 43.5, 51.8
    fence_h = 1.48
    rail_zs = (0.34, 0.68, 1.02, 1.36)

    def add_fence_line(p0, p1, posts=5):
        for k in range(posts + 1):
            t = k / posts
            ps = p0[0] + (p1[0] - p0[0]) * t
            pn = p0[1] + (p1[1] - p0[1]) * t
            b.add_box_center(ps, pn, fence_h * 0.5, 0.15, 0.15, fence_h + 0.12, pal["wood_sleeper"])
        for rz in rail_zs:
            b.add_beam((p0[0], p0[1], rz), (p1[0], p1[1], rz), 0.06, pal["wood_weathered"], 0.13)

    add_fence_line((s0, n0), (s1, n0), posts=6)
    add_fence_line((s0, n1), (s1, n1), posts=6)
    add_fence_line((s0, n0), (s0, n1), posts=5)
    add_fence_line((s1, n0), (s1, n1), posts=5)
    sm = 0.5 * (s0 + s1)
    add_fence_line((sm, n0), (sm, n1 - 1.6), posts=4)

    rs0, rs1 = s1 - 4.2, s1 - 1.2
    rn_top = n0 - 2.6
    ramp_h = 1.15
    b.add_poly(
        [(rs0, n0, 0.04), (rs1, n0, 0.04), (rs1, rn_top, ramp_h), (rs0, rn_top, ramp_h),
         (rs0, n0, 0.14), (rs1, n0, 0.14), (rs1, rn_top, ramp_h + 0.10), (rs0, rn_top, ramp_h + 0.10)],
        [(4, 5, 6, 7), (3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)],
        pal["wood_plank"],
    )
    for sx in (rs0 + 0.12, rs1 - 0.12):
        b.add_box_center(sx, rn_top + 0.1, (ramp_h + 1.35) * 0.5, 0.16, 0.16, ramp_h + 1.35, pal["wood_sleeper"])
        b.add_box_center(sx, 0.5 * (n0 + rn_top), (ramp_h * 0.5 + 1.35) * 0.5, 0.14, 0.14, ramp_h * 0.5 + 1.35, pal["wood_sleeper"])
        for rz in (0.35, 0.72, 1.10, 1.45):
            b.add_beam((sx, n0, rz), (sx, rn_top, ramp_h + rz), 0.07, pal["wood_weathered"], 0.15)

    b.add_box(s0 + 0.8, s0 + 2.8, n0 + 0.6, n0 + 1.35, 0.0, 0.58, pal["wood_oak"])
    b.add_box(s0 + 0.9, s0 + 2.7, n0 + 0.7, n0 + 1.25, 0.45, 0.54, pal["glass"])
    hay_mat = plaster_mat("hay", (0.58, 0.44, 0.16), roughness=0.92)
    b.add_box(s0 + 0.6, s0 + 2.2, n1 - 1.9, n1 - 0.6, 0.0, 0.82, hay_mat)
    b.add_box(s0 + 0.9, s0 + 1.9, n1 - 1.7, n1 - 0.8, 0.82, 1.35, hay_mat)

    # Scattered grass & weed tufts along outside of corral fence
    rng = random.Random("sdvpens_grass")
    for k in range(16):
        gs = rng.uniform(s0 - 0.6, s1 + 0.6)
        gn = n0 - rng.uniform(0.1, 0.6) if k % 2 == 0 else n1 + rng.uniform(0.1, 0.6)
        b.add_grass_tuft(gs, gn, 0.01, pal["grass_tuft"], scale=rng.uniform(0.8, 1.4), seed=500 + k)

    cow_brown = plaster_mat("cow_brown", (0.28, 0.13, 0.055), roughness=0.82)
    cow_cream = plaster_mat("cow_cream", (0.76, 0.71, 0.61), roughness=0.84)
    cow_black = plaster_mat("cow_black", (0.045, 0.042, 0.040), roughness=0.82)
    cows = [
        (48.2, 46.8, 0.0,  22.0, cow_brown, cow_cream, pal["wood_dark"], 1.08),
        (50.0, 49.2, 0.0, -35.0, cow_black, cow_cream, pal["iron_dark"], 1.05),
        (48.6, 49.8, 0.0, 145.0, cow_brown, cow_brown, pal["wood_dark"], 1.00),
        (52.6, 46.2, 0.0,  65.0, cow_cream, cow_black, pal["iron_dark"], 1.06),
        (54.8, 48.4, 0.0, -70.0, cow_brown, cow_cream, pal["wood_dark"], 1.02),
        (53.4, 49.8, 0.0,  10.0, cow_black, cow_cream, pal["iron_dark"], 1.00),
    ]
    for args in cows:
        _add_cow(b, *args)

    objs.append(add_ground_skirt(scene, s0 - 1.6, s1 + 1.8, rn_top - 1.2, n1 + 1.6, pal["earth"], z=0.012, feather=1.4, name="sdvpens_Skirt", alpha_scale=0.88))
    objs.append(b.build())
    return objs


def build_sdvgardn(scene, pal):
    """Station garden with irregular leafy hedge, real floral beds, park bench, and Victorian gas lamp."""
    objs = []
    b = SceneBuilder("sdvgardn", scene)

    # Charming station-town pocket garden in the open plot between Restaurant (s<=23.8), Saloon (s>=27.4), and Road (n<=10.5)
    s0, s1 = 23.9, 27.3
    n0, n1 = 11.1, 15.0
    sm = 0.5 * (s0 + s1)
    nm = 0.5 * (n0 + n1)
    hh = 0.56

    # Perimeter boxwood hedge core + ruffled irregular leafy surface so it never looks like plastic blocks!
    hedge_runs = [
        (s0, s1, n1 - 0.42, n1),
        (s0, s0 + 0.42, n0, n1),
        (s0, sm - 0.78, n0, n0 + 0.42),
        (sm + 0.78, s1, n0, n0 + 0.42),
        (s1 - 0.42, s1, n0, nm - 0.65),
        (s1 - 0.42, s1, nm + 0.65, n1),
    ]
    h_seed = 900
    for hs0, hs1, hn0, hn1 in hedge_runs:
        b.add_box(hs0 + 0.05, hs1 - 0.05, hn0 + 0.05, hn1 - 0.05, 0.0, hh * 0.85, pal["hedge"])
        # Populate top and sides of hedge with dense irregular leaf cards
        steps_s = max(1, int(round((hs1 - hs0) / 0.42)))
        steps_n = max(1, int(round((hn1 - hn0) / 0.42)))
        for i in range(steps_s):
            for j in range(steps_n):
                cs = hs0 + (hs1 - hs0) * ((i + 0.5) / steps_s)
                cn = hn0 + (hn1 - hn0) * ((j + 0.5) / steps_n)
                b.add_shrub(cs, cn, 0.08, 0.28, hh * 0.98, pal["hedge"], pal["foliage_dark"], seed=h_seed, density=12)
                h_seed += 1

    # Stone entrance piers
    for sx in (sm - 0.82, sm + 0.82):
        b.add_box_center(sx, n0 + 0.22, 0.36, 0.34, 0.34, 0.72, pal["stone_coping"])
        b.add_box_center(sx, n0 + 0.22, 0.76, 0.40, 0.40, 0.08, pal["stone_cream"])

    # Stone-edged flower beds bursting with irregular leafy shrubs & colorful flower clusters!
    fl_mats = [pal["flower_red"], pal["flower_gold"], pal["flower_blue"], pal["flower_white"]]
    beds = [
        (s0 + 0.72, sm - 0.62, n0 + 0.68, n1 - 0.72),
        (sm + 0.62, s1 - 0.72, n0 + 0.68, nm + 0.28),
    ]
    f_seed = 1200
    for bs0, bs1, bn0, bn1 in beds:
        b.add_box(bs0, bs1, bn0, bn1, 0.0, 0.20, pal["stone_coping"])
        b.add_box(bs0 + 0.08, bs1 - 0.08, bn0 + 0.08, bn1 - 0.08, 0.16, 0.24, pal["earth"])
        nx = max(2, int(round((bs1 - bs0) / 0.55)))
        ny = max(2, int(round((bn1 - bn0) / 0.55)))
        for i in range(nx):
            for j in range(ny):
                fs = bs0 + 0.28 + (bs1 - bs0 - 0.56) * (i / max(1, nx - 1))
                fn = bn0 + 0.28 + (bn1 - bn0 - 0.56) * (j / max(1, ny - 1))
                b.add_shrub(fs, fn, 0.22, 0.34, 0.56, pal["foliage"], pal["foliage_dark"], fl_mats, seed=f_seed, density=20)
                f_seed += 1

    # Ornate slatted oak & cast-iron park bench
    bs, bn = sm + 1.05, n1 - 1.05
    for dx in (-0.72, 0.72):
        b.add_box_center(bs + dx, bn, 0.28, 0.08, 0.52, 0.56, pal["iron_dark"])
    b.add_box_center(bs, bn, 0.46, 1.85, 0.46, 0.06, pal["wood_oak"])
    b.add_box_center(bs, bn + 0.22, 0.80, 1.85, 0.06, 0.42, pal["wood_oak"])

    # Ornate Victorian cast-iron gas street lamp
    ls, ln = sm - 0.10, n1 - 1.05
    b.add_cylinder(ls, ln, 0.0, 0.65, 0.16, 0.10, segs=8, mat=pal["iron_green"])
    b.add_cylinder(ls, ln, 0.65, 2.75, 0.065, 0.045, segs=8, mat=pal["iron_green"])
    b.add_box_center(ls, ln, 2.76, 0.42, 0.10, 0.06, pal["iron_green"])
    b.add_box_center(ls, ln, 2.86, 0.34, 0.34, 0.06, pal["iron_dark"])
    b.add_box_center(ls, ln, 3.12, 0.28, 0.28, 0.44, pal["canopy_glass"])
    b.add_cone(ls, ln, 3.34, 3.60, 0.24, segs=4, mat=pal["iron_dark"])
    b.add_cylinder(ls, ln, 3.60, 3.74, 0.025, 0.01, segs=6, mat=pal["brass"])

    objs.append(add_ground_skirt(scene, s0 - 0.9, s1 + 0.9, n0 - 0.9, n1 + 0.9, pal["gravel"], z=0.010, feather=0.9, name="sdvgardn_Skirt", alpha_scale=0.82))
    objs.append(b.build())
    return objs
