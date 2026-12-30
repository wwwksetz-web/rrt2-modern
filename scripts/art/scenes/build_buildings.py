"""Build all commercial, hotel, industrial, freight, turntable, tower, and street-tree layers."""

import math
import random

from scene_core import TRACK1_N, TRACK2_N, TRACK_GAUGE, SceneBuilder, add_ground_skirt
from scene_mats import plaster_mat, sign_mat, wood_mat


def _add_awning(b, s0, s1, n_wall, z_top, proj_n, drop_z, mat_canvas, mat_iron, face='-n'):
    """Single fitted striped canvas awning over one window (non-overlapping, crisp shadows)."""
    if face == '-n':
        n_out = n_wall - proj_n
        pts = [
            (s0, n_out, z_top - drop_z), (s1, n_out, z_top - drop_z),
            (s1, n_wall, z_top), (s0, n_wall, z_top),
            (s0, n_out, z_top - drop_z - 0.22), (s1, n_out, z_top - drop_z - 0.22),
        ]
        faces = [(0, 1, 2, 3), (4, 5, 1, 0), (0, 3, 4), (1, 5, 2)]
        b.add_poly(pts, faces, mat_canvas)
        for sx in (s0 + 0.05, s1 - 0.05):
            b.add_beam((sx, n_wall, z_top - drop_z - 0.32), (sx, n_out + 0.04, z_top - drop_z), 0.032, mat_iron)
    elif face == '-s':
        # s0 = n_start, s1 = n_end, n_wall = s_wall_coord
        s_out = n_wall - proj_n
        pts = [
            (s_out, s0, z_top - drop_z), (s_out, s1, z_top - drop_z),
            (n_wall, s1, z_top), (n_wall, s0, z_top),
            (s_out, s0, z_top - drop_z - 0.22), (s_out, s1, z_top - drop_z - 0.22),
        ]
        faces = [(0, 1, 2, 3), (4, 5, 1, 0), (0, 3, 4), (1, 5, 2)]
        b.add_poly(pts, faces, mat_canvas)
        for ny in (s0 + 0.05, s1 - 0.05):
            b.add_beam((n_wall, ny, z_top - drop_z - 0.32), (s_out + 0.04, ny, z_top - drop_z), 0.032, mat_iron)


def _add_planter(b, pal, sc, nc, z0, ws=1.35, wn=0.52, seed=1):
    """Wooden sidewalk planter box filled with irregular leafy shrubs and blossoms (NO cones)."""
    b.add_box_center(sc, nc, z0 + 0.26, ws, wn, 0.52, pal["wood_oak"])
    b.add_box_center(sc, nc, z0 + 0.50, ws + 0.07, wn + 0.07, 0.07, pal["wood_dark"])
    b.add_box_center(sc, nc, z0 + 0.49, ws - 0.08, wn - 0.08, 0.04, pal["earth"])
    fls = [pal["flower_red"], pal["flower_gold"], pal["flower_white"]]
    if ws >= wn:
        for i, off in enumerate((-ws * 0.26, 0.0, ws * 0.26)):
            b.add_shrub(sc + off, nc, z0 + 0.48, 0.26, 0.48, pal["foliage"], pal["foliage_dark"], fls, seed=seed * 17 + i, density=18)
    else:
        for i, off in enumerate((-wn * 0.26, 0.0, wn * 0.26)):
            b.add_shrub(sc, nc + off, z0 + 0.48, 0.26, 0.48, pal["foliage"], pal["foliage_dark"], fls, seed=seed * 17 + i, density=18)


def build_sdvrestb(scene, pal):
    """Big restaurant with clear RESTAURANT sign above non-overlapping window awnings, real planters & chimney [356,345,408,224]."""
    objs = []
    b = SceneBuilder("sdvrestb", scene)

    s0, s1 = 13.4, 23.8
    n0, n1 = 13.8, 17.7
    z0 = 0.16
    wall_h = 3.40
    roof_h = 1.05
    sm = 0.5 * (s0 + s1)

    # Stone veranda terrace
    b.add_box(s0 - 0.75, s1 + 0.35, n0 - 0.90, n1 + 0.25, 0.0, z0, pal["stone_coping"])
    # Brick lower wainscot + warm cream upper woodwork
    b.add_box(s0, s1, n0, n1, z0, z0 + 1.08, pal["brick_warm"])
    b.add_box(s0, s1, n0, n1, z0 + 1.08, z0 + wall_h, pal["wood_clap_cream"])
    # Wainscot sill band, corner pilasters, signboard entablature band, & cornice
    b.add_box(s0 - 0.07, s1 + 0.07, n0 - 0.07, n1 + 0.07, z0 + 1.04, z0 + 1.15, pal["stone_cream"])
    b.add_box(s0 - 0.08, s1 + 0.08, n0 - 0.08, n1 + 0.08, z0 + 2.66, z0 + 2.76, pal["wood_dark"])
    b.add_box(s0 - 0.12, s1 + 0.12, n0 - 0.12, n1 + 0.12, z0 + wall_h - 0.16, z0 + wall_h + 0.04, pal["wood_dark"])
    for sx in (s0, s1):
        for ny in (n0, n1):
            b.add_box_center(sx, ny, z0 + wall_h * 0.5, 0.22, 0.22, wall_h, pal["wood_dark"])
    b.add_downpipe(s0 + 0.12, n0 - 0.08, z0, z0 + wall_h, pal["iron_dark"])
    b.add_downpipe(s1 - 0.12, n0 - 0.08, z0, z0 + wall_h, pal["iron_dark"])

    # Central double door + 4 individual front windows (spaced cleanly so awnings NEVER overlap!)
    b.add_door(sm, n0, z0, 1.65, 2.25, '-n', pal["wood_dark"], pal["iron_green"], pal["glass"], pal["brass"], double=True, transom=True)
    front_win_xs = (s0 + 1.25, s0 + 3.25, s1 - 3.25, s1 - 1.25)
    for idx, ws_c in enumerate(front_win_xs):
        g_m = pal["glass_warm"] if idx in (1, 2) else pal["glass"]
        c_m = pal["curtain"] if idx in (0, 3) else None
        b.add_window(ws_c, n0, z0 + 0.82, 1.32, 1.48, '-n', pal["wood_dark"], g_m, pal["stone_cream"], pal["wood_dark"], mat_curtain=c_m, panes=(2, 2))
        # ONE fitted awning per window (width 1.48m, clear 0.52m gap between adjacent awnings!)
        _add_awning(b, ws_c - 0.74, ws_c + 0.74, n0, z0 + 2.46, 0.88, 0.46, pal["awning_red"], pal["iron_dark"], face='-n')

    # Left end facade (-s): 2 individual windows with 2 separate non-overlapping awnings
    for wn_c in (n0 + 1.08, n1 - 1.08):
        b.add_window(s0, wn_c, z0 + 0.82, 1.28, 1.48, '-s', pal["wood_dark"], pal["glass"], pal["stone_cream"], pal["wood_dark"], mat_curtain=pal["curtain"], panes=(2, 2))
        _add_awning(b, wn_c - 0.68, wn_c + 0.68, s0, z0 + 2.46, 0.78, 0.42, pal["awning_red"], pal["iron_dark"], face='-s')

    for ws_c in (s0 + 2.2, sm, s1 - 2.2):
        b.add_window(ws_c, n1, z0 + 0.92, 1.25, 1.42, '+n', pal["wood_dark"], pal["glass"], pal["stone_cream"], pal["wood_dark"], panes=(2, 2))

    # Crisp RESTAURANT signboard clearly visible ABOVE the awnings & BELOW the roof eave!
    sg = sign_mat("sign_restb", "RESTAURANT")
    objs.append(b.add_sign_panel(sm, n0 - 0.05, z0 + 3.06, 3.8, 0.54, '-n', sg, pal["wood_dark"], thickness=0.06))

    # Leafy irregular planters along front and left terrace
    for idx, ps in enumerate((s0 + 1.35, sm - 1.55, sm + 1.55, s1 - 1.35)):
        _add_planter(b, pal, ps, n0 - 0.52, z0, ws=1.25, wn=0.48, seed=10 + idx)
    _add_planter(b, pal, s0 - 0.42, 0.5 * (n0 + n1), z0, ws=0.46, wn=1.45, seed=25)

    # Hipped dark slate roof + modest dormer + kitchen chimney
    b.add_hipped_roof(s0, s1, n0, n1, z0 + wall_h, roof_h, pal["roof_slate"], pal["ridge_grey"], pal["wood_dark"], mat_gutter=pal["iron_dark"], overhang=0.32, finials=True)
    b.add_chimney(s1 - 2.2, n1 - 1.1, z0 + wall_h + 0.1, z0 + wall_h + roof_h + 0.45, 0.78, 0.62, pal["brick_red"], pal["stone_coping"], pal["roof_terra"])

    objs.append(add_ground_skirt(scene, s0 - 1.0, s1 + 1.0, n0 - 1.2, n1 + 0.8, pal["gravel"], z=0.010, feather=0.9, name="sdvrestb_Skirt"))
    objs.append(b.build())
    return objs


def build_sdvrests(scene, pal):
    """Small railway diner [469,385,265,184]."""
    objs = []
    b = SceneBuilder("sdvrests", scene)

    s0, s1 = 18.2, 24.2
    n0, n1 = 14.0, 17.5
    z0 = 0.14
    wall_h = 2.75
    roof_h = 0.92
    sm = 0.5 * (s0 + s1)

    b.add_box(s0 - 0.5, s1 + 0.3, n0 - 0.85, n1 + 0.25, 0.0, z0, pal["wood_weathered"])
    b.add_box(s0, s1, n0, n1, z0, z0 + 0.72, pal["brick_dark"])
    b.add_box(s0, s1, n0, n1, z0 + 0.72, z0 + wall_h, pal["wood_clap_sage"])
    for sx in (s0, s1):
        for ny in (n0, n1):
            b.add_box_center(sx, ny, z0 + wall_h * 0.5, 0.18, 0.18, wall_h, pal["stone_cream"])
    b.add_downpipe(s0 + 0.10, n0 - 0.08, z0, z0 + wall_h, pal["iron_dark"])

    b.add_door(sm, n0, z0, 1.15, 2.12, '-n', pal["stone_cream"], pal["wood_dark"], pal["glass"], pal["brass"], double=False, transom=True)
    for ws_c in (s0 + 1.35, s1 - 1.35):
        b.add_window(ws_c, n0, z0 + 0.82, 1.25, 1.30, '-n', pal["stone_cream"], pal["glass"], pal["stone_coping"], pal["stone_cream"], mat_curtain=pal["curtain"], panes=(2, 2))
        _add_awning(b, ws_c - 0.68, ws_c + 0.68, n0, z0 + 2.25, 0.78, 0.40, pal["awning_green"], pal["iron_dark"], face='-n')
    b.add_window(s0, 0.5 * (n0 + n1), z0 + 0.82, 1.25, 1.30, '-s', pal["stone_cream"], pal["glass"], mat_curtain=pal["curtain"], panes=(2, 2))

    sg = sign_mat("sign_rests", "DINER")
    objs.append(b.add_sign_panel(sm, n0 - 0.05, z0 + 2.66, 2.35, 0.44, '-n', sg, pal["wood_dark"], thickness=0.05))

    _add_planter(b, pal, s0 + 1.0, n0 - 0.48, z0, ws=1.05, wn=0.44, seed=31)
    _add_planter(b, pal, s1 - 1.0, n0 - 0.48, z0, ws=1.05, wn=0.44, seed=32)

    b.add_hipped_roof(s0, s1, n0, n1, z0 + wall_h, roof_h, pal["roof_shingle"], pal["ridge_grey"], pal["stone_cream"], mat_gutter=pal["iron_dark"], overhang=0.30)
    b.add_chimney(s1 - 1.4, n1 - 0.9, z0 + wall_h, z0 + wall_h + roof_h + 0.55, 0.65, 0.55, pal["brick_red"], pal["stone_coping"], pal["roof_terra"])

    objs.append(add_ground_skirt(scene, s0 - 1.1, s1 + 1.0, n0 - 1.4, n1 + 0.9, pal["gravel"], z=0.010, feather=0.95, name="sdvrests_Skirt"))
    objs.append(b.build())
    return objs


def build_sdvsaloo(scene, pal):
    """Saloon with timber false front, boardwalk porch, swinging doors & hitching rail [652,350,227,161]."""
    objs = []
    b = SceneBuilder("sdvsaloo", scene)

    s0, s1 = 27.4, 34.2
    n0, n1 = 13.8, 17.5
    z0 = 0.22
    wall_h = 3.00
    false_h = 4.10
    sm = 0.5 * (s0 + s1)

    # Raised wooden boardwalk porch
    b.add_box(s0 - 0.25, s1 + 0.25, n0 - 1.35, n1 + 0.2, 0.0, z0, pal["wood_weathered"])
    # Main timber clapboard saloon body
    b.add_box(s0, s1, n0, n1, z0, z0 + wall_h, pal["wood_clap_tan"])
    # Iconic stepped frontier timber false front parapet on street side (-n)
    b.add_box(s0 - 0.06, s1 + 0.06, n0 - 0.14, n0 + 0.18, z0 + wall_h, z0 + false_h - 0.45, pal["wood_clap_tan"])
    b.add_box(sm - 2.4, sm + 2.4, n0 - 0.14, n0 + 0.18, z0 + false_h - 0.45, z0 + false_h, pal["wood_clap_tan"])
    # Decorative corbeled wooden cornice cap along top of false front
    b.add_box(s0 - 0.16, s1 + 0.16, n0 - 0.28, n0 + 0.22, z0 + false_h - 0.52, z0 + false_h - 0.36, pal["wood_dark"])
    b.add_box(sm - 2.55, sm + 2.55, n0 - 0.30, n0 + 0.24, z0 + false_h - 0.08, z0 + false_h + 0.10, pal["wood_dark"])
    for sx in (s0, s1):
        for ny in (n0, n1):
            b.add_box_center(sx, ny, z0 + wall_h * 0.5, 0.18, 0.18, wall_h, pal["wood_dark"])

    # Covered timber veranda roof supported on 4 square wood porch posts
    porch_n = n0 - 1.15
    for px in (s0 + 0.25, sm - 1.2, sm + 1.2, s1 - 0.25):
        b.add_box_center(px, porch_n, z0 + 1.25, 0.15, 0.15, 2.50, pal["wood_oak"])
        b.add_beam((px, porch_n, z0 + 2.05), (px, porch_n + 0.48, z0 + 2.48), 0.07, pal["wood_oak"])
    b.add_box(s0 - 0.15, s1 + 0.15, porch_n - 0.10, porch_n + 0.10, z0 + 2.44, z0 + 2.58, pal["wood_dark"])
    # Sloped porch roof
    pts = [
        (s0 - 0.2, porch_n - 0.25, z0 + 2.50), (s1 + 0.2, porch_n - 0.25, z0 + 2.50),
        (s1 + 0.2, n0, z0 + 2.95), (s0 - 0.2, n0, z0 + 2.95),
        (s0 - 0.2, porch_n - 0.25, z0 + 2.58), (s1 + 0.2, porch_n - 0.25, z0 + 2.58),
        (s1 + 0.2, n0, z0 + 3.03), (s0 - 0.2, n0, z0 + 3.03),
    ]
    b.add_poly(pts, [(4, 5, 6, 7), (3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], pal["roof_shingle"])

    # Batwing swinging saloon door & side bar windows
    b.add_door(sm, n0, z0, 1.55, 2.15, '-n', pal["wood_dark"], pal["wood_oak"], pal["glass"], pal["brass"], double=True, transom=True)
    for ws_c in (s0 + 1.5, s1 - 1.5):
        b.add_window(ws_c, n0, z0 + 0.85, 1.25, 1.35, '-n', pal["wood_dark"], pal["glass"], mat_curtain=pal["curtain"], panes=(2, 2))
    b.add_window(s0, 0.5 * (n0 + n1), z0 + 0.88, 1.20, 1.35, '-s', pal["wood_dark"], pal["glass"], panes=(2, 2))

    # Prominent SALOON signboard mounted cleanly on upper false front!
    sg = sign_mat("sign_saloo", "SALOON")
    objs.append(b.add_sign_panel(sm, n0 - 0.16, z0 + 3.68, 3.8, 0.62, '-n', sg, pal["wood_dark"], thickness=0.06))

    # Gabled roof tucked behind false front
    b.add_gabled_roof(s0 + 0.1, s1 - 0.1, n0 + 0.15, n1, z0 + wall_h, 0.95, pal["roof_shingle"], pal["wood_clap_tan"], pal["wood_dark"], overhang=0.20, ridge_along='n')

    # Hitching rail & oak whiskey barrels by boardwalk
    hr_n = n0 - 1.65
    for hs in (s0 + 0.8, s0 + 2.8):
        b.add_cylinder(hs, hr_n, 0.0, 0.95, 0.07, 0.065, segs=8, mat=pal["wood_weathered"])
    b.add_cyl_axis((s0 + 0.65, hr_n, 0.88), (s0 + 2.95, hr_n, 0.88), 0.055, 0.055, segs=8, mat=pal["wood_weathered"])
    for bs, bn in ((s1 - 0.9, n0 - 0.85), (s1 - 1.55, n0 - 0.72)):
        b.add_cylinder(bs, bn, z0, z0 + 0.84, 0.28, 0.26, segs=10, mat=pal["wood_oak"])
        b.add_cylinder(bs, bn, z0 + 0.22, z0 + 0.27, 0.295, 0.295, segs=10, mat=pal["iron_dark"])
        b.add_cylinder(bs, bn, z0 + 0.60, z0 + 0.65, 0.29, 0.29, segs=10, mat=pal["iron_dark"])

    objs.append(add_ground_skirt(scene, s0 - 1.2, s1 + 1.2, hr_n - 0.8, n1 + 1.0, pal["earth"], z=0.010, feather=1.0, name="sdvsaloo_Skirt"))
    objs.append(b.build())
    return objs


def build_sdvposto(scene, pal):
    """Small timber post office with porch, gable roof & pillar postbox [778,269,185,160]."""
    objs = []
    b = SceneBuilder("sdvposto", scene)

    s0, s1 = 37.2, 44.4
    n0, n1 = 13.8, 17.8
    z0 = 0.22
    wall_h = 3.45
    roof_h = 1.85
    sm = 0.5 * (s0 + s1)

    # Stone foundation & timber front porch deck
    b.add_box(s0 - 0.15, s1 + 0.15, n0 - 1.30, n1 + 0.15, 0.0, z0, pal["stone_grey"])
    b.add_box(s0 - 0.15, s1 + 0.15, n0 - 1.30, n0 + 0.05, z0 - 0.04, z0 + 0.03, pal["wood_plank"])
    # Cream clapboard body
    b.add_box(s0, s1, n0, n1, z0, z0 + wall_h, pal["wood_clap_cream"])
    for sx in (s0, s1):
        for ny in (n0, n1):
            b.add_box_center(sx, ny, z0 + wall_h * 0.5, 0.20, 0.20, wall_h, pal["iron_blue"])
    b.add_box(s0 - 0.10, s1 + 0.10, n0 - 0.10, n1 + 0.10, z0 + wall_h - 0.16, z0 + wall_h + 0.04, pal["iron_blue"])
    b.add_downpipe(s0 + 0.12, n0 - 0.08, z0, z0 + wall_h, pal["iron_dark"])

    # Front porch columns, balustrade railing & hipped porch roof
    pn = n0 - 1.12
    for px in (s0 + 0.25, sm - 1.0, sm + 1.0, s1 - 0.25):
        b.add_box_center(px, pn, z0 + 1.35, 0.16, 0.16, 2.70, pal["stone_cream"])
    # Balustrade rails on left and right of porch steps
    for a, c in ((s0 + 0.25, sm - 1.0), (sm + 1.0, s1 - 0.25)):
        b.add_box(a, c, pn - 0.05, pn + 0.05, z0 + 0.78, z0 + 0.86, pal["stone_cream"])
        b.add_box(a, c, pn - 0.04, pn + 0.04, z0 + 0.12, z0 + 0.18, pal["stone_cream"])
        for k in range(5):
            bx = a + (c - a) * ((k + 0.5) / 5)
            b.add_box_center(bx, pn, z0 + 0.48, 0.05, 0.05, 0.64, pal["stone_cream"])
    pts = [
        (s0 - 0.25, pn - 0.25, z0 + 2.65), (s1 + 0.25, pn - 0.25, z0 + 2.65),
        (s1 + 0.25, n0, z0 + 3.15), (s0 - 0.25, n0, z0 + 3.15),
        (s0 - 0.25, pn - 0.25, z0 + 2.73), (s1 + 0.25, pn - 0.25, z0 + 2.73),
        (s1 + 0.25, n0, z0 + 3.23), (s0 - 0.25, n0, z0 + 3.23),
    ]
    b.add_poly(pts, [(4, 5, 6, 7), (3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], pal["roof_shingle"])

    b.add_door(sm, n0, z0, 1.35, 2.20, '-n', pal["iron_blue"], pal["iron_blue"], pal["glass"], pal["brass"], double=False, transom=True)
    for ws_c in (s0 + 1.4, s1 - 1.4):
        b.add_window(ws_c, n0, z0 + 0.88, 1.15, 1.45, '-n', pal["iron_blue"], pal["glass"], mat_curtain=pal["curtain"], panes=(2, 2))
    b.add_window(s0, 0.5 * (n0 + n1), z0 + 0.90, 1.15, 1.45, '-s', pal["iron_blue"], pal["glass"], mat_curtain=pal["curtain"], panes=(2, 2))

    # Crisp POST OFFICE signboard above porch roof
    sg = sign_mat("sign_posto", "POST OFFICE")
    objs.append(b.add_sign_panel(sm, n0 - 0.06, z0 + 3.50, 3.6, 0.52, '-n', sg, pal["iron_blue"], thickness=0.06))

    # Steep shingled gabled roof + brick chimney + red cast-iron pillar postbox out front
    b.add_gabled_roof(s0, s1, n0, n1, z0 + wall_h, roof_h, pal["roof_shingle"], pal["wood_clap_cream"], pal["ridge_grey"], pal["iron_blue"], overhang=0.35, ridge_along='s')
    b.add_chimney(s1 - 1.8, n1 - 1.1, z0 + wall_h + 0.2, z0 + wall_h + roof_h + 0.65, 0.72, 0.62, pal["brick_red"], pal["stone_coping"], pal["roof_terra"])

    # Classic red cast-iron pillar postbox beside porch steps
    pb_mat = plaster_mat("postbox_red", (0.48, 0.045, 0.035), roughness=0.40, grime=0.25)
    b.add_cylinder(sm - 1.35, pn - 0.55, 0.0, 1.18, 0.20, 0.19, segs=12, mat=pb_mat)
    b.add_cone(sm - 1.35, pn - 0.55, 1.18, 1.38, 0.23, segs=12, mat=pb_mat)
    b.add_box_center(sm - 1.35, pn - 0.74, 0.98, 0.16, 0.04, 0.05, pal["iron_dark"])

    objs.append(add_ground_skirt(scene, s0 - 1.2, s1 + 1.2, pn - 1.2, n1 + 1.0, pal["gravel"], z=0.010, feather=1.0, name="sdvposto_Skirt"))
    objs.append(b.build())
    return objs


def build_sdvcustm(scene, pal):
    """Red brick 2-storey customs house, cut off by the right edge [902,267,122,121]."""
    objs = []
    b = SceneBuilder("sdvcustm", scene)

    s0, s1 = 52.8, 64.5
    n0, n1 = 14.2, 18.2
    z0 = 0.20
    wall_h = 4.20
    roof_h = 1.25

    b.add_box(s0 - 0.10, s1 + 0.10, n0 - 0.10, n1 + 0.10, 0.0, z0 + 0.45, pal["stone_grey"])
    b.add_box(s0, s1, n0, n1, z0 + 0.45, z0 + wall_h, pal["brick_red"])
    b.add_box(s0 - 0.10, s1 + 0.10, n0 - 0.10, n1 + 0.10, z0 + 2.55, z0 + 2.70, pal["stone_cream"])
    b.add_box(s0 - 0.14, s1 + 0.14, n0 - 0.14, n1 + 0.14, z0 + wall_h - 0.20, z0 + wall_h + 0.04, pal["stone_cream"])
    for sx in (s0, s1):
        for ny in (n0, n1):
            b.add_box_center(sx, ny, z0 + wall_h * 0.5, 0.28, 0.28, wall_h, pal["stone_cream"])
    b.add_downpipe(s0 + 0.14, n0 - 0.08, z0, z0 + wall_h, pal["iron_dark"])

    # Arched customs doorway + regular 2-storey sash windows
    b.add_door(s0 + 2.4, n0, z0, 1.55, 2.25, '-n', pal["stone_cream"], pal["wood_dark"], pal["glass"], pal["brass"], double=True, transom=True)
    for ws_c in (s0 + 4.8, s0 + 7.2, s0 + 9.6):
        b.add_window(ws_c, n0, z0 + 0.85, 1.10, 1.45, '-n', pal["stone_cream"], pal["glass"], mat_curtain=pal["curtain"], panes=(2, 2))
    for ws_c in (s0 + 2.4, s0 + 4.8, s0 + 7.2, s0 + 9.6):
        b.add_window(ws_c, n0, z0 + 2.95, 1.05, 1.35, '-n', pal["stone_cream"], pal["glass"], mat_curtain=pal["curtain"], panes=(2, 2))
    for wn_c in (n0 + 1.25, n1 - 1.25):
        b.add_window(s0, wn_c, z0 + 0.85, 1.05, 1.45, '-s', pal["stone_cream"], pal["glass"], mat_curtain=pal["curtain"], panes=(2, 2))
        b.add_window(s0, wn_c, z0 + 2.95, 1.00, 1.35, '-s', pal["stone_cream"], pal["glass"], mat_curtain=pal["curtain"], panes=(2, 2))

    sg = sign_mat("sign_custm", "CUSTOMS")
    objs.append(b.add_sign_panel(s0 + 3.2, n0 - 0.06, z0 + 2.62, 2.8, 0.46, '-n', sg, pal["stone_cream"], thickness=0.05))

    b.add_hipped_roof(s0, s1, n0, n1, z0 + wall_h, roof_h, pal["roof_slate"], pal["ridge_grey"], pal["stone_cream"], mat_gutter=pal["iron_dark"], overhang=0.32)
    b.add_chimney(s0 + 3.4, n1 - 1.2, z0 + wall_h, z0 + wall_h + roof_h + 0.65, 0.82, 0.64, pal["brick_red"], pal["stone_coping"], pal["roof_terra"])

    objs.append(add_ground_skirt(scene, s0 - 1.2, s1 + 1.0, n0 - 1.4, n1 + 1.0, pal["gravel"], z=0.010, feather=1.0, name="sdvcustm_Skirt"))
    objs.append(b.build())
    return objs


def build_sdvhotls(scene, pal):
    """Three-storey station hotel [0,197,181,178]."""
    objs = []
    b = SceneBuilder("sdvhotls", scene)

    s0, s1 = -4.5, 11.4
    n0, n1 = 46.8, 56.4
    z0 = 0.15
    storey_h = 2.85
    wall_h = storey_h * 3  # 8.55m = authentic 3-storey Victorian hotel fitting [0,197,181,178]
    roof_h = 1.25
    sm = 0.5 * (s0 + s1)

    b.add_box(s0 - 0.12, s1 + 0.12, n0 - 0.12, n1 + 0.12, 0.0, z0 + 0.65, pal["stone_grey"])
    b.add_box(s0, s1, n0, n1, z0 + 0.65, z0 + storey_h, pal["stone_cream"])
    b.add_box(s0, s1, n0, n1, z0 + storey_h, z0 + wall_h, pal["brick_warm"])

    # Stone belt courses & projecting dentil cornice
    for k in (1, 2):
        b.add_box(s0 - 0.14, s1 + 0.14, n0 - 0.14, n1 + 0.14, z0 + k * storey_h - 0.10, z0 + k * storey_h + 0.12, pal["stone_cream"])
    b.add_box(s0 - 0.22, s1 + 0.22, n0 - 0.22, n1 + 0.22, z0 + wall_h - 0.26, z0 + wall_h + 0.08, pal["stone_cream"])
    for sx in (s0, s1):
        for ny in (n0, n1):
            b.add_box_center(sx, ny, z0 + wall_h * 0.5, 0.34, 0.34, wall_h, pal["stone_cream"])
    b.add_downpipe(s1 - 0.15, n0 - 0.10, z0, z0 + wall_h, pal["iron_dark"])

    # Front (-n) facade: 6 bays x 3 storeys + central entrance canopy
    bays = 6
    for i in range(bays):
        sc = s0 + (s1 - s0) * ((i + 0.5) / bays)
        if i == 3:
            b.add_door(sc, n0, z0, 1.70, 2.40, '-n', pal["stone_cream"], pal["wood_dark"], pal["glass"], pal["brass"], double=True, transom=True)
            # Iron-and-glass hotel entry canopy
            b.add_box(sc - 1.35, sc + 1.35, n0 - 1.45, n0, z0 + 2.55, z0 + 2.74, pal["iron_dark"])
            for dx in (-1.2, 1.2):
                b.add_cylinder(sc + dx, n0 - 1.32, z0, z0 + 2.60, 0.075, 0.065, segs=8, mat=pal["iron_dark"])
        else:
            b.add_window(sc, n0, z0 + 0.90, 1.15, 1.65, '-n', pal["stone_cream"], pal["glass"], mat_curtain=pal["curtain"], panes=(2, 2))
        b.add_window(sc, n0, z0 + storey_h + 0.85, 1.10, 1.60, '-n', pal["stone_cream"], pal["glass"], mat_curtain=pal["curtain"], panes=(2, 2))
        b.add_window(sc, n0, z0 + 2 * storey_h + 0.80, 1.05, 1.50, '-n', pal["stone_cream"], pal["glass"], mat_curtain=pal["curtain"], panes=(2, 2))

    # Right end (+s) visible windows
    for j in range(3):
        nc = n0 + (n1 - n0) * ((j + 0.5) / 3)
        for st in range(3):
            b.add_window(s1, nc, z0 + st * storey_h + 0.85, 1.10, 1.55, '+s', pal["stone_cream"], pal["glass"], mat_curtain=pal["curtain"], panes=(2, 2))

    sg = sign_mat("sign_hotls", "HOTEL")
    objs.append(b.add_sign_panel(s1 - 4.8, n0 - 0.06, z0 + storey_h + 0.24, 3.4, 0.56, '-n', sg, pal["stone_cream"], thickness=0.06))

    b.add_hipped_roof(s0, s1, n0, n1, z0 + wall_h, roof_h, pal["roof_slate"], pal["ridge_grey"], pal["stone_cream"], mat_gutter=pal["iron_dark"], overhang=0.38, finials=True)
    for cs in (s0 + 4.5, s1 - 3.5):
        b.add_chimney(cs, n1 - 2.0, z0 + wall_h + 0.2, z0 + wall_h + roof_h + 0.9, 0.95, 0.72, pal["brick_red"], pal["stone_coping"], pal["roof_terra"])

    objs.append(add_ground_skirt(scene, s0 - 1.0, s1 + 1.8, n0 - 2.2, n1 + 1.4, pal["gravel"], z=0.012, feather=1.3, name="sdvhotls_Skirt"))
    objs.append(b.build())
    return objs


def build_sdvhotlb(scene, pal):
    """Grand luxury hotel, 5+ storeys tall, cut off by top & left edges [0,0,181,382]."""
    objs = []
    b = SceneBuilder("sdvhotlb", scene)

    s0, s1 = -6.5, 11.4
    n0, n1 = 46.0, 58.0
    z0 = 0.15
    storey_h = 3.40
    wall_h = storey_h * 5  # 17.0m (5 grand storeys) + mansard roof -> cut off at top & left!

    b.add_box(s0 - 0.15, s1 + 0.15, n0 - 0.15, n1 + 0.15, 0.0, z0 + 0.75, pal["stone_grey"])
    b.add_box(s0, s1, n0, n1, z0 + 0.75, z0 + storey_h, pal["stone_cream"])
    b.add_box(s0, s1, n0, n1, z0 + storey_h, z0 + wall_h, pal["brick_red"])

    # Heavy classical belt courses, grand cornice & pilasters
    for k in range(1, 5):
        b.add_box(s0 - 0.16, s1 + 0.16, n0 - 0.16, n1 + 0.16, z0 + k * storey_h - 0.12, z0 + k * storey_h + 0.14, pal["stone_cream"])
    b.add_box(s0 - 0.30, s1 + 0.30, n0 - 0.30, n1 + 0.30, z0 + wall_h - 0.34, z0 + wall_h + 0.14, pal["stone_cream"])
    for sx in (s0, s0 + 6.4, s0 + 12.8, s1):
        b.add_box_center(sx, n0 - 0.06, z0 + wall_h * 0.5, 0.42, 0.24, wall_h, pal["stone_cream"])
    for ny in (n0, n1):
        b.add_box_center(s1, ny, z0 + wall_h * 0.5, 0.40, 0.40, wall_h, pal["stone_cream"])

    # Grand facade bays x 5 storeys with wrought-iron balconies on 2nd & 4th floors
    bays = 7
    for i in range(bays):
        sc = s0 + (s1 - s0) * ((i + 0.5) / bays)
        if i == 4:
            b.add_door(sc, n0, z0, 1.95, 2.75, '-n', pal["stone_cream"], pal["wood_dark"], pal["glass"], pal["brass"], double=True, transom=True)
            b.add_box(sc - 1.8, sc + 1.8, n0 - 1.9, n0, z0 + 2.90, z0 + 3.16, pal["iron_dark"])
            for dx in (-1.6, 1.6):
                b.add_cylinder(sc + dx, n0 - 1.75, z0, z0 + 2.95, 0.09, 0.08, segs=8, mat=pal["iron_dark"])
        else:
            b.add_window(sc, n0, z0 + 0.90, 1.25, 1.95, '-n', pal["stone_cream"], pal["glass"], mat_curtain=pal["curtain"], arched=True, panes=(2, 2))
        for st in range(1, 5):
            wz = z0 + st * storey_h + 0.85
            b.add_window(sc, n0, wz, 1.18, 1.85, '-n', pal["stone_cream"], pal["glass"], mat_curtain=pal["curtain"], arched=(st == 4), panes=(2, 2))
            if st in (1, 3):
                # Wrought-iron Juliette balcony railing
                b.add_box(sc - 0.85, sc + 0.85, n0 - 0.48, n0, wz - 0.14, wz - 0.04, pal["stone_coping"])
                b.add_box(sc - 0.85, sc + 0.85, n0 - 0.46, n0 - 0.40, wz + 0.62, wz + 0.68, pal["iron_dark"])
                for bx in (-0.80, -0.40, 0.0, 0.40, 0.80):
                    b.add_box_center(sc + bx, n0 - 0.43, wz + 0.28, 0.04, 0.04, 0.72, pal["iron_dark"])

    for j in range(3):
        nc = n0 + (n1 - n0) * ((j + 0.5) / 3)
        for st in range(5):
            b.add_window(s1, nc, z0 + st * storey_h + 0.85, 1.18, 1.80, '+s', pal["stone_cream"], pal["glass"], mat_curtain=pal["curtain"], panes=(2, 2))

    sg = sign_mat("sign_hotlb", "GRAND HOTEL")
    objs.append(b.add_sign_panel(s1 - 4.4, n0 - 0.10, z0 + storey_h + 0.25, 4.4, 0.68, '-n', sg, pal["stone_cream"], thickness=0.08))

    # Steep French-Second-Empire mansard slate roof rising past top of frame
    b.add_hipped_roof(s0, s1, n0, n1, z0 + wall_h, 3.2, pal["roof_slate"], pal["ridge_grey"], pal["stone_cream"], overhang=0.35)

    objs.append(add_ground_skirt(scene, s0 - 1.0, s1 + 1.8, n0 - 2.4, n1 + 1.4, pal["gravel"], z=0.012, feather=1.3, name="sdvhotlb_Skirt"))
    objs.append(b.build())
    return objs


def build_sdvengin(scene, pal):
    """Big brick locomotive works with iconic glazed saw-tooth roof & tall brick smokestack [0,120,330,180]."""
    objs = []
    b = SceneBuilder("sdvengin", scene)

    s0, s1 = -2.0, 39.5
    n0, n1 = 68.5, 85.0
    wall_h = 7.40

    # Stone foundation & heavy industrial red-brick hall
    b.add_box(s0 - 0.15, s1 + 0.15, n0 - 0.15, n1 + 0.15, 0.0, 0.70, pal["stone_grey"])
    b.add_box(s0, s1, n0, n1, 0.70, wall_h, pal["brick_red"])
    b.add_box(s0 - 0.16, s1 + 0.16, n0 - 0.16, n1 + 0.16, wall_h - 0.24, wall_h + 0.10, pal["stone_coping"])

    # Brick structural pilasters & tall arched industrial multi-pane factory windows + loco doors
    bays = 7
    for i in range(bays + 1):
        ps = s0 + (s1 - s0) * (i / bays)
        b.add_box_center(ps, n0 - 0.08, wall_h * 0.5, 0.55, 0.24, wall_h, pal["brick_dark"])
    for i in range(bays):
        sc = s0 + (s1 - s0) * ((i + 0.5) / bays)
        if i in (2, 5):
            # Huge arched double locomotive workshop doors (4.6m tall!)
            b.add_door(sc, n0, 0.05, 3.6, 4.75, '-n', pal["stone_coping"], pal["wood_dark"], pal["glass"], pal["iron_dark"], double=True, transom=True)
        else:
            b.add_window(sc, n0, 1.45, 2.8, 4.2, '-n', pal["iron_dark"], pal["glass"], pal["stone_coping"], pal["stone_coping"], arched=True, panes=(4, 4))

    for j in range(3):
        nc = n0 + (n1 - n0) * ((j + 0.5) / 3)
        b.add_window(s1, nc, 1.45, 2.6, 4.2, '+s', pal["iron_dark"], pal["glass"], pal["stone_coping"], pal["stone_coping"], arched=True, panes=(4, 4))

    # Iconic 5-bay SAW-TOOTH industrial factory roof (steep glazed north-light bays + slate back slopes!)
    n_teeth = 5
    tooth_w = (s1 - s0) / n_teeth
    tooth_h = 2.85
    for i in range(n_teeth):
        ts0 = s0 + i * tooth_w
        ts1 = ts0 + tooth_w
        t_peak = ts0 + tooth_w * 0.22
        # Steep glazed skylight face (facing left/north-light)
        pts_gl = [
            (ts0, n0, wall_h), (ts0, n1, wall_h), (t_peak, n1, wall_h + tooth_h), (t_peak, n0, wall_h + tooth_h),
        ]
        b.add_poly(pts_gl, [(0, 1, 2, 3), (3, 2, 1, 0)], pal["glass"])
        # Mullion bars along saw-tooth skylight
        for m in range(5):
            mn = n0 + (n1 - n0) * (m / 4)
            b.add_beam((ts0, mn, wall_h), (t_peak, mn, wall_h + tooth_h), 0.14, pal["iron_dark"])
        # Sloped dark slate back roof face
        pts_rf = [
            (t_peak, n0 - 0.15, wall_h + tooth_h), (t_peak, n1 + 0.15, wall_h + tooth_h),
            (ts1, n1 + 0.15, wall_h), (ts1, n0 - 0.15, wall_h),
            (t_peak, n0 - 0.15, wall_h + tooth_h + 0.16), (t_peak, n1 + 0.15, wall_h + tooth_h + 0.16),
            (ts1, n1 + 0.15, wall_h + 0.16), (ts1, n0 - 0.15, wall_h + 0.16),
        ]
        b.add_poly(pts_rf, [(4, 5, 6, 7), (3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], pal["roof_slate"])
        b.add_beam((t_peak, n0 - 0.15, wall_h + tooth_h + 0.16), (t_peak, n1 + 0.15, wall_h + tooth_h + 0.16), 0.22, pal["ridge_grey"])
        # Brick saw-tooth gable end triangles on front (-n) and back (+n)
        b.add_poly([(ts0, n0, wall_h), (ts1, n0, wall_h), (t_peak, n0, wall_h + tooth_h)], [(0, 1, 2)], pal["brick_red"])
        b.add_poly([(ts0, n1, wall_h), (ts1, n1, wall_h), (t_peak, n1, wall_h + tooth_h)], [(0, 2, 1)], pal["brick_red"])

    # Tall tapering octagonal brick factory smokestack rising at right-rear corner!
    cs, cn = s1 - 5.2, n1 - 2.5
    b.add_box_center(cs, cn, 1.8, 3.1, 3.1, 3.6, pal["brick_dark"])
    b.add_cylinder(cs, cn, 3.6, 14.5, 1.35, 0.85, segs=8, mat=pal["brick_red"], smooth=False)
    b.add_cylinder(cs, cn, 13.7, 14.1, 1.05, 1.05, segs=8, mat=pal["stone_coping"], smooth=False)
    b.add_cylinder(cs, cn, 14.2, 14.7, 1.12, 1.02, segs=8, mat=pal["brick_dark"], smooth=False)

    objs.append(add_ground_skirt(scene, s0 - 1.0, s1 + 2.5, n0 - 2.8, n1 + 2.0, pal["earth"], z=0.014, feather=1.8, name="sdvengin_Skirt"))
    objs.append(b.build())
    return objs


def build_sdvround(scene, pal):
    """Curved brick railway roundhouse with tall arched locomotive doors & smoke vents [0,161,376,126]."""
    objs = []
    b = SceneBuilder("sdvround", scene)

    # Center of curvature sits toward the turntable side (s=38, n=52)
    sc_c, nc_c = 38.0, 50.0
    r_in = 22.5
    r_out = 35.5
    n_stalls = 8
    ang_start = math.radians(100.0)
    ang_end = math.radians(168.0)
    wall_in_h = 6.2
    wall_out_h = 5.4
    peak_h = 8.4

    for i in range(n_stalls):
        a0 = ang_start + (ang_end - ang_start) * (i / n_stalls)
        a1 = ang_start + (ang_end - ang_start) * ((i + 1) / n_stalls)
        am = 0.5 * (a0 + a1)
        r_mid = r_in + (r_out - r_in) * 0.42

        def pt(r, a, z):
            return (sc_c + r * math.cos(a), nc_c + r * math.sin(a), z)

        # Solid radial wedge brick hall segment
        p_i0, p_i1 = pt(r_in, a0, 0.0), pt(r_in, a1, 0.0)
        p_o0, p_o1 = pt(r_out, a0, 0.0), pt(r_out, a1, 0.0)
        p_i0t, p_i1t = pt(r_in, a0, wall_in_h), pt(r_in, a1, wall_in_h)
        p_o0t, p_o1t = pt(r_out, a0, wall_out_h), pt(r_out, a1, wall_out_h)
        p_m0t, p_m1t = pt(r_mid, a0, peak_h), pt(r_mid, a1, peak_h)

        # Walls (outer curve, radial end walls, inner front brick surround)
        b.add_poly([p_o0, p_o1, p_o1t, p_o0t], [(0, 1, 2, 3)], pal["brick_red"])
        b.add_poly([p_i0, p_i1, p_i1t, p_i0t], [(3, 2, 1, 0)], pal["brick_red"])
        if i == 0:
            b.add_poly([p_i0, p_o0, p_o0t, p_m0t, p_i0t], [(0, 1, 2, 3, 4)], pal["brick_red"])
        if i == n_stalls - 1:
            b.add_poly([p_i1, p_o1, p_o1t, p_m1t, p_i1t], [(4, 3, 2, 1, 0)], pal["brick_red"])

        # Brick pier between stalls on inner face
        b.add_cylinder(p_i0[0], p_i0[1], 0.0, wall_in_h + 0.15, 0.36, 0.36, segs=6, mat=pal["brick_dark"], smooth=False)

        # Tall arched dark timber locomotive stall door on inner curve facing turntable!
        da = (a1 - a0) * 0.34
        d_l = pt(r_in - 0.08, am - da, 0.05)
        d_r = pt(r_in - 0.08, am + da, 0.05)
        d_lt = pt(r_in - 0.08, am - da, 4.75)
        d_rt = pt(r_in - 0.08, am + da, 4.75)
        b.add_poly([d_l, d_r, d_rt, d_lt], [(3, 2, 1, 0), (0, 1, 2, 3)], pal["wood_dark"])
        # Glazed transom band above each loco door
        g_lb, g_rb = pt(r_in - 0.10, am - da * 0.9, 4.95), pt(r_in - 0.10, am + da * 0.9, 4.95)
        g_lt, g_rt = pt(r_in - 0.10, am - da * 0.9, 5.75), pt(r_in - 0.10, am + da * 0.9, 5.75)
        b.add_poly([g_lb, g_rb, g_rt, g_lt], [(3, 2, 1, 0), (0, 1, 2, 3)], pal["glass"])

        # Sloped roof planes (front slope + raised clerestory monitor + back slope)
        b.add_poly([pt(r_in - 0.35, a0, wall_in_h), pt(r_in - 0.35, a1, wall_in_h), p_m1t, p_m0t], [(0, 1, 2, 3), (3, 2, 1, 0)], pal["roof_slate"])
        b.add_poly([p_m0t, p_m1t, pt(r_out + 0.35, a1, wall_out_h), pt(r_out + 0.35, a0, wall_out_h)], [(0, 1, 2, 3), (3, 2, 1, 0)], pal["roof_slate"])

        # Raised glazed monitor clerestory strip
        c_i0, c_i1 = pt(r_mid - 1.2, a0, peak_h - 0.3), pt(r_mid - 1.2, a1, peak_h - 0.3)
        c_t0, c_t1 = pt(r_mid - 1.2, a0, peak_h + 0.85), pt(r_mid - 1.2, a1, peak_h + 0.85)
        c_b0, c_b1 = pt(r_mid + 1.8, a0, peak_h + 0.55), pt(r_mid + 1.8, a1, peak_h + 0.55)
        b.add_poly([c_i0, c_i1, c_t1, c_t0], [(3, 2, 1, 0), (0, 1, 2, 3)], pal["glass"])
        b.add_poly([c_t0, c_t1, c_b1, c_b0], [(0, 1, 2, 3), (3, 2, 1, 0)], pal["roof_slate"])

        # Tall cast-iron locomotive smoke vent / jack rising from each stall!
        vs, vn, _ = pt(r_mid + 2.4, am, 0.0)
        b.add_cylinder(vs, vn, peak_h - 0.5, peak_h + 2.05, 0.42, 0.32, segs=10, mat=pal["iron_dark"])
        b.add_cone(vs, vn, peak_h + 2.05, peak_h + 2.55, 0.58, segs=10, mat=pal["iron_rust"])

    objs.append(add_ground_skirt(scene, 0.0, 36.0, 70.0, 88.0, pal["earth"], z=0.014, feather=2.0, name="sdvround_Skirt", alpha_scale=0.62))
    objs.append(b.build())
    return objs


def build_sdvwareh(scene, pal):
    """Long brick freight warehouse with loading dock, sliding doors & canopy [548,192,228,76]."""
    objs = []
    b = SceneBuilder("sdvwareh", scene)

    s0, s1 = 63.0, 86.0
    n0, n1 = 48.0, 56.0
    deck_z = 1.00
    wall_h = 4.10
    roof_h = 1.65
    sm = 0.5 * (s0 + s1)

    # Raised stone-and-timber loading dock along track-facing front (-n)
    b.add_box(s0 - 0.6, s1 + 0.6, n0 - 2.0, n0 + 0.1, 0.0, deck_z - 0.12, pal["stone_grey"])
    b.add_box(s0 - 0.6, s1 + 0.6, n0 - 2.05, n0 + 0.1, deck_z - 0.12, deck_z, pal["wood_weathered"])
    # Main brick warehouse hall
    b.add_box(s0, s1, n0, n1, 0.0, deck_z, pal["stone_grey"])
    b.add_box(s0, s1, n0, n1, deck_z, deck_z + wall_h, pal["brick_red"])
    b.add_box(s0 - 0.14, s1 + 0.14, n0 - 0.14, n1 + 0.14, deck_z + wall_h - 0.22, deck_z + wall_h + 0.06, pal["stone_coping"])

    # Brick pilasters & 4 large sliding timber freight doors + upper clerestory windows
    for i in range(5):
        ps = s0 + (s1 - s0) * (i / 4)
        b.add_box_center(ps, n0 - 0.08, deck_z + wall_h * 0.5, 0.45, 0.20, wall_h, pal["brick_dark"])
    for i in range(4):
        sc = s0 + (s1 - s0) * ((i + 0.5) / 4)
        b.add_box(sc - 1.55, sc + 1.55, n0 - 0.12, n0 + 0.02, deck_z, deck_z + 2.85, pal["wood_oak"])
        b.add_box(sc - 1.65, sc + 1.65, n0 - 0.16, n0, deck_z + 2.85, deck_z + 3.00, pal["iron_dark"])  # sliding track rail
        b.add_window(sc, n0, deck_z + 3.35, 1.85, 0.85, '-n', pal["stone_coping"], pal["glass"], panes=(4, 1))

    # Overhanging iron-bracket loading canopy along entire dock
    z_cn = deck_z + 3.15
    pts = [
        (s0 - 0.5, n0 - 2.25, z_cn), (s1 + 0.5, n0 - 2.25, z_cn),
        (s1 + 0.5, n0, z_cn + 0.65), (s0 - 0.5, n0, z_cn + 0.65),
        (s0 - 0.5, n0 - 2.25, z_cn + 0.08), (s1 + 0.5, n0 - 2.25, z_cn + 0.08),
        (s1 + 0.5, n0, z_cn + 0.73), (s0 - 0.5, n0, z_cn + 0.73),
    ]
    b.add_poly(pts, [(4, 5, 6, 7), (3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], pal["roof_slate"])
    for i in range(6):
        bs = s0 + (s1 - s0) * (i / 5)
        b.add_beam((bs, n0, z_cn - 0.85), (bs, n0 - 2.0, z_cn), 0.10, pal["iron_dark"])

    # Freight crates & barrels on dock
    crate_m = wood_mat("wh_crate", (0.48, 0.33, 0.16), tex_name="boards", meters=1.5)
    for cs, cn, w, h in ((s0 + 2.0, n0 - 1.0, 1.1, 0.9), (s0 + 3.3, n0 - 1.1, 0.9, 0.8), (s1 - 2.6, n0 - 1.0, 1.2, 0.95)):
        b.add_box_center(cs, cn, deck_z + h * 0.5, w, w * 0.85, h, crate_m)

    sg = sign_mat("sign_wareh", "FREIGHT")
    objs.append(b.add_sign_panel(sm, n0 - 0.06, deck_z + wall_h - 0.55, 5.2, 0.78, '-n', sg, pal["stone_coping"], thickness=0.06))

    b.add_gabled_roof(s0, s1, n0, n1, deck_z + wall_h, roof_h, pal["roof_slate"], pal["brick_red"], pal["ridge_grey"], pal["stone_coping"], overhang=0.38, ridge_along='s')
    objs.append(add_ground_skirt(scene, s0 - 2.0, s1 + 2.0, n0 - 3.6, n1 + 1.8, pal["gravel"], z=0.012, feather=1.6, name="sdvwareh_Skirt"))
    objs.append(b.build())
    return objs


def build_sdvgrain(scene, pal):
    """Two corrugated grain silos with tall elevator headhouse leg & conveyor bridge [800,155,192,119]."""
    objs = []
    b = SceneBuilder("sdvgrain", scene)

    # Tall grain elevator leg/headhouse tower on left + two corrugated cylindrical silos on right
    hs0, hs1 = 81.5, 85.5
    hn0, hn1 = 30.8, 35.0
    b.add_box(hs0 - 0.2, hs1 + 0.2, hn0 - 0.2, hn1 + 0.2, 0.0, 0.80, pal["stone_grey"])
    b.add_box(hs0, hs1, hn0, hn1, 0.80, 9.8, pal["galv_corrug"])
    b.add_box(hs0 + 0.35, hs1 - 0.35, hn0 + 0.35, hn1 - 0.35, 9.8, 11.2, pal["wood_clap_tan"])
    b.add_gabled_roof(hs0 + 0.25, hs1 - 0.25, hn0 + 0.25, hn1 - 0.25, 11.2, 0.95, pal["galv_corrug"], pal["wood_clap_tan"], pal["iron_dark"], overhang=0.22, ridge_along='s')
    b.add_window(0.5 * (hs0 + hs1), hn0 + 0.35, 10.1, 1.3, 0.80, '-n', pal["iron_dark"], pal["glass"], panes=(3, 1))
    b.add_cyl_axis((0.5 * (hs0 + hs1), hn0, 7.2), (0.5 * (hs0 + hs1), hn0 - 2.8, 4.0), 0.22, 0.18, segs=8, mat=pal["iron_rust"])

    silo_r = 2.70
    silo_h = 8.8
    silo_centers = [(88.4, 32.8), (94.0, 32.8)]
    for sc, nc in silo_centers:
        b.add_cylinder(sc, nc, 0.0, 0.75, silo_r + 0.22, silo_r + 0.18, segs=22, mat=pal["stone_grey"], smooth=False)
        b.add_cylinder(sc, nc, 0.75, silo_h, silo_r, silo_r, segs=24, mat=pal["galv_corrug"], smooth=True)
        # Horizontal steel stiffening rings
        for rz in (2.2, 4.4, 6.6, 8.6):
            b.add_cylinder(sc, nc, rz - 0.08, rz + 0.08, silo_r + 0.06, silo_r + 0.06, segs=24, mat=pal["iron_dark"], smooth=False)
        b.add_cone(sc, nc, silo_h, silo_h + 1.65, silo_r + 0.18, segs=24, mat=pal["galv_corrug"], smooth=True)
        b.add_cylinder(sc, nc, silo_h + 1.55, silo_h + 1.95, 0.36, 0.36, segs=10, mat=pal["iron_dark"])

    # Overhead steel auger conveyor gallery connecting elevator headhouse to both silo peaks
    b.add_box(hs1 - 0.2, 94.2, 32.1, 33.5, 9.9, 10.9, pal["galv_corrug"])
    b.add_beam((hs1, 32.8, 9.8), (94.0, 32.8, 9.8), 0.22, pal["iron_dark"])

    objs.append(add_ground_skirt(scene, hs0 - 1.8, 97.5, hn0 - 3.2, hn1 + 3.0, pal["gravel"], z=0.012, feather=1.6, name="sdvgrain_Skirt"))
    objs.append(b.build())
    return objs


def build_sdvrefrg(scene, pal):
    """Brick cold store with heavy insulated doors & elevated timber ice dock [693,217,181,71]."""
    objs = []
    b = SceneBuilder("sdvrefrg", scene)

    s0, s1 = 66.2, 79.2
    n0, n1 = 33.2, 39.8
    deck_z = 0.95
    wall_h = 3.40
    roof_h = 1.15
    sm = 0.5 * (s0 + s1)

    b.add_box(s0 - 0.1, s1 + 0.1, n0 - 0.1, n1 + 0.1, 0.0, deck_z, pal["stone_grey"])
    b.add_box(s0, s1, n0, n1, deck_z, deck_z + wall_h, pal["brick_dark"])
    b.add_box(s0 - 0.12, s1 + 0.12, n0 - 0.12, n1 + 0.12, deck_z + wall_h - 0.18, deck_z + wall_h + 0.04, pal["stone_coping"])

    # Thick insulated cold-store timber doors & high louvered cooling vents
    for ds in (s0 + 3.6, s1 - 3.6):
        b.add_box(ds - 1.05, ds + 1.05, n0 - 0.18, n0 + 0.02, deck_z, deck_z + 2.45, pal["wood_oak"])
        b.add_box(ds - 1.15, ds + 1.15, n0 - 0.22, n0, deck_z + 0.65, deck_z + 0.78, pal["iron_dark"])
        b.add_box(ds - 1.15, ds + 1.15, n0 - 0.22, n0, deck_z + 1.85, deck_z + 1.98, pal["iron_dark"])
    for vs in (s0 + 2.2, sm, s1 - 2.2):
        b.add_box(vs - 0.75, vs + 0.75, n0 - 0.10, n0 + 0.02, deck_z + 3.05, deck_z + 3.55, pal["wood_weathered"])

    # Elevated timber ICE DOCK & overhead icing walkway along track-facing front (-n)
    b.add_box(s0 - 0.4, s1 + 0.4, n0 - 1.85, n0, 0.0, deck_z - 0.10, pal["stone_grey"])
    b.add_box(s0 - 0.4, s1 + 0.4, n0 - 1.90, n0, deck_z - 0.10, deck_z, pal["wood_plank"])
    # High icing trestle platform (for top-icing refrigerator railcars!)
    ice_z = 3.55
    for i in range(5):
        ps = s0 + (s1 - s0) * (i / 4)
        b.add_box_center(ps, n0 - 1.65, 0.5 * (deck_z + ice_z), 0.18, 0.18, ice_z - deck_z, pal["wood_weathered"])
        b.add_beam((ps, n0, ice_z - 0.65), (ps, n0 - 1.65, ice_z), 0.12, pal["wood_weathered"])
    b.add_box(s0 - 0.3, s1 + 0.3, n0 - 1.85, n0, ice_z, ice_z + 0.14, pal["wood_plank"])
    # Translucent bluish ice blocks stacked on dock
    ice_mat = pal["canopy_glass"]
    for ix in (s0 + 1.4, s0 + 2.1, s1 - 1.6):
        b.add_box_center(ix, n0 - 1.05, deck_z + 0.32, 0.58, 0.52, 0.62, ice_mat)

    sg = sign_mat("sign_refrg", "COLD STORE")
    objs.append(b.add_sign_panel(sm, n0 - 0.06, deck_z + 2.75, 4.2, 0.62, '-n', sg, pal["stone_coping"], thickness=0.06))

    b.add_gabled_roof(s0, s1, n0, n1, deck_z + wall_h, roof_h, pal["roof_slate"], pal["brick_dark"], pal["ridge_grey"], pal["stone_coping"], overhang=0.35, ridge_along='s')
    objs.append(add_ground_skirt(scene, s0 - 1.6, s1 + 1.6, n0 - 3.0, n1 + 1.5, pal["gravel"], z=0.012, feather=1.4, name="sdvrefrg_Skirt"))
    objs.append(b.build())
    return objs


def build_sdvliqid(scene, pal):
    """Tank farm: three riveted steel storage tanks, containment bund, ladders & pipe manifold [648,219,134,83]."""
    objs = []
    b = SceneBuilder("sdvliqid", scene)

    s0, s1 = 58.2, 66.8
    n0, n1 = 33.2, 39.8

    # Low concrete/stone containment bund wall around tank yard
    bund_h = 0.55
    b.add_box(s0, s1, n0, n0 + 0.30, 0.0, bund_h, pal["stone_grey"])
    b.add_box(s0, s1, n1 - 0.30, n1, 0.0, bund_h, pal["stone_grey"])
    b.add_box(s0, s0 + 0.30, n0, n1, 0.0, bund_h, pal["stone_grey"])
    b.add_box(s1 - 0.30, s1, n0, n1, 0.0, bund_h, pal["stone_grey"])
    b.add_box(s0 + 0.28, s1 - 0.28, n0 + 0.28, n1 - 0.28, 0.0, 0.14, pal["stone_coping_b"])

    # Three riveted vertical cylindrical steel storage tanks with seam bands, dome roofs & vent pipes
    tanks = [
        (60.4, 35.4, 1.65, 5.1),
        (64.4, 35.2, 1.60, 4.8),
        (62.4, 37.9, 1.75, 5.6),
    ]
    for sc, nc, rad, th in tanks:
        b.add_cylinder(sc, nc, 0.14, 0.55, rad + 0.16, rad + 0.12, segs=20, mat=pal["stone_grey"], smooth=False)
        b.add_cylinder(sc, nc, 0.55, th, rad, rad, segs=22, mat=pal["tank_steel"], smooth=True)
        for rz in (1.7, 3.0, 4.3, th - 0.1):
            if rz < th:
                b.add_cylinder(sc, nc, rz - 0.06, rz + 0.06, rad + 0.05, rad + 0.05, segs=22, mat=pal["iron_dark"], smooth=False)
        b.add_cone(sc, nc, th, th + 0.58, rad + 0.08, segs=22, mat=pal["tank_steel"], smooth=True)
        b.add_cylinder(sc, nc, th + 0.50, th + 1.05, 0.12, 0.10, segs=8, mat=pal["iron_rust"])
        # Vertical iron access ladder on front of each tank
        for dx in (-0.20, 0.20):
            b.add_cylinder(sc + dx, nc - rad - 0.10, 0.15, th + 0.4, 0.025, 0.025, segs=6, mat=pal["iron_dark"])
        zz = 0.5
        while zz < th:
            b.add_cyl_axis((sc - 0.20, nc - rad - 0.10, zz), (sc + 0.20, nc - rad - 0.10, zz), 0.018, 0.018, segs=5, mat=pal["iron_dark"])
            zz += 0.38

    # Interconnecting steel pipe manifold & pump header leading toward siding
    b.add_cyl_axis((59.4, 33.7, 0.95), (65.4, 33.7, 0.95), 0.13, 0.13, segs=10, mat=pal["iron_rust"])
    for sc, nc, rad, _ in tanks:
        b.add_cyl_axis((sc, nc - rad, 0.95), (sc, 33.7, 0.95), 0.10, 0.10, segs=8, mat=pal["iron_dark"])
        b.add_cylinder(sc, 33.7, 0.95, 1.38, 0.04, 0.04, segs=6, mat=pal["iron_dark"])
        b.add_cylinder(sc, 33.7, 1.34, 1.40, 0.16, 0.16, segs=10, mat=pal["brick_red"])

    objs.append(add_ground_skirt(scene, s0 - 1.1, s1 + 1.1, n0 - 1.1, n1 + 1.1, pal["earth"], z=0.012, feather=1.0, name="sdvliqid_Skirt"))
    objs.append(b.build())
    return objs


def build_sdvturnt(scene, pal):
    """Turntable in brick pit with plate-girder bridge, operator cabin & curved lead track [358,228,569,121]."""
    objs = []
    b = SceneBuilder("sdvturnt", scene)

    sc, nc = 40.5, 38.2
    pit_r = 6.2
    pit_rim_z = 0.26

    # Brick & stone circular turntable pit rim + dark recessed pit floor + circular ring rail
    segs = 36
    b.add_cylinder(sc, nc, 0.0, 0.08, pit_r - 0.35, pit_r - 0.35, segs=segs, mat=pal["stone_grey"], smooth=False)
    # Thick outer stone coping ring around pit circumference
    for k in range(segs):
        a0 = 2.0 * math.pi * k / segs
        a1 = 2.0 * math.pi * (k + 1) / segs
        p_in0 = (sc + (pit_r - 0.45) * math.cos(a0), nc + (pit_r - 0.45) * math.sin(a0))
        p_in1 = (sc + (pit_r - 0.45) * math.cos(a1), nc + (pit_r - 0.45) * math.sin(a1))
        p_out0 = (sc + (pit_r + 0.55) * math.cos(a0), nc + (pit_r + 0.55) * math.sin(a0))
        p_out1 = (sc + (pit_r + 0.55) * math.cos(a1), nc + (pit_r + 0.55) * math.sin(a1))
        pts = [
            (*p_in0, 0.0), (*p_in1, 0.0), (*p_out1, 0.0), (*p_out0, 0.0),
            (*p_in0, pit_rim_z), (*p_in1, pit_rim_z), (*p_out1, pit_rim_z), (*p_out0, pit_rim_z),
        ]
        b.add_poly(pts, [(4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6)], pal["stone_coping"] if k % 2 == 0 else pal["stone_coping_b"])
        # Inner circular steel ring rail on pit floor
        rr = pit_r - 0.95
        b.add_beam((sc + rr * math.cos(a0), nc + rr * math.sin(a0), 0.14), (sc + rr * math.cos(a1), nc + rr * math.sin(a1), 0.14), 0.08, pal["iron_rust"])

    # Central cast-iron pivot drum
    b.add_cylinder(sc, nc, 0.08, 0.55, 1.05, 0.85, segs=16, mat=pal["iron_dark"])

    # Plate-girder turntable bridge rotated to align with the lead track (angle -28 deg in (s,n))
    br_ang = math.radians(-26.0)
    ux, uy = math.cos(br_ang), math.sin(br_ang)
    vx, vy = -uy, ux

    def bpt(along, across, z):
        return (sc + along * ux + across * vx, nc + along * uy + across * vy, z)

    half_l = pit_r - 0.15
    half_g = TRACK_GAUGE * 0.5
    # Two riveted steel plate girders + timber plank walkways + handrails
    for side in (-1.0, 1.0):
        # Main deck girder
        b.add_beam(bpt(-half_l, side * 1.15, 0.58), bpt(half_l, side * 1.15, 0.58), 0.16, pal["iron_dark"], 0.65)
        # Plank walkway beside girder
        b.add_beam(bpt(-half_l, side * 1.55, 0.30), bpt(half_l, side * 1.55, 0.30), 0.62, pal["wood_plank"], 0.08)
        # Iron safety handrail along outer edge
        b.add_beam(bpt(-half_l, side * 1.82, 1.25), bpt(half_l, side * 1.82, 1.25), 0.045, pal["iron_dark"])
        for al in (-5.8, -3.0, 0.0, 3.0, 5.8):
            b.add_cylinder(*bpt(al, side * 1.82, 0.32)[:2], 0.32, 1.28, 0.03, 0.03, segs=6, mat=pal["iron_dark"])
        # Rails on bridge
        b.add_beam(bpt(-half_l, side * half_g, 0.34), bpt(half_l, side * half_g, 0.34), 0.06, pal["rail_steel"], 0.12)
    # Cross timber ties across bridge deck
    for al in [a * 0.62 for a in range(-10, 11)]:
        b.add_beam(bpt(al, -1.05, 0.24), bpt(al, 1.05, 0.24), 0.20, pal["wood_sleeper"], 0.10)

    # Small timber operator's control cabin perched on side of bridge
    cx, cy, _ = bpt(1.5, 2.35, 0.0)
    b.add_box_center(cx, cy, 1.35, 1.55, 1.35, 2.15, pal["wood_clap_tan"])
    b.add_hipped_roof(cx - 0.85, cx + 0.85, cy - 0.75, cy + 0.75, 2.42, 0.55, pal["roof_slate"], pal["ridge_grey"], overhang=0.18)

    # Curved lead track sweeping smoothly from turntable pit edge (s=50.1, n=32.8) down to Track 1 (s=70.5, n=22.7)
    p0 = (sc + pit_r * ux, nc + pit_r * uy)
    p1 = (60.0, 27.2)
    p2 = (71.0, TRACK1_N + 0.15)
    n_seg = 28
    prev_pts = None
    for k in range(n_seg + 1):
        t = k / n_seg
        mt = 1.0 - t
        ps = mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0]
        pn = mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1]
        ds = 2 * mt * (p1[0] - p0[0]) + 2 * t * (p2[0] - p1[0])
        dn = 2 * mt * (p1[1] - p0[1]) + 2 * t * (p2[1] - p1[1])
        L = math.hypot(ds, dn)
        tx, ty = ds / L, dn / L
        nx, ny = -ty, tx
        # Wooden sleeper
        b.add_beam((ps - nx * 1.18, pn - ny * 1.18, 0.11), (ps + nx * 1.18, pn + ny * 1.18, 0.11), 0.20, pal["wood_sleeper"], 0.10)
        cur_pts = ((ps - nx * half_g, pn - ny * half_g, 0.25), (ps + nx * half_g, pn + ny * half_g, 0.25))
        if prev_pts is not None:
            b.add_beam(prev_pts[0], cur_pts[0], 0.065, pal["rail_steel"], 0.11)
            b.add_beam(prev_pts[1], cur_pts[1], 0.065, pal["rail_steel"], 0.11)
        prev_pts = cur_pts

    objs.append(add_ground_skirt(scene, sc - pit_r - 1.4, sc + pit_r + 1.4, nc - pit_r - 1.4, nc + pit_r + 1.4, pal["gravel"], z=0.010, feather=1.5, name="sdvturnt_PitSkirt", alpha_scale=0.68))
    objs.append(b.build())
    return objs


def build_sdvwater(scene, pal):
    """Wooden stave water tower on braced timber trestle with counterweighted spout [872,186,103,116]."""
    objs = []
    b = SceneBuilder("sdvwater", scene)

    sc, nc = 79.5, 26.8
    trestle_h = 4.15
    tank_r = 1.95
    tank_h = 3.35

    # Stone footings & 9-post X-braced heavy timber trestle
    for dx in (-1.55, 0.0, 1.55):
        for dy in (-1.55, 0.0, 1.55):
            b.add_box_center(sc + dx, nc + dy, 0.24, 0.42, 0.42, 0.48, pal["stone_grey"])
            b.add_box_center(sc + dx, nc + dy, 0.48 + (trestle_h - 0.48) * 0.5, 0.24, 0.24, trestle_h - 0.48, pal["wood_weathered"])
    # Central insulated frost-box riser column
    b.add_box_center(sc, nc, trestle_h * 0.5, 0.95, 0.95, trestle_h, pal["wood_clap_tan"])
    # Cross timber X-bracing on outer trestle bays
    for z0, z1 in ((0.6, 2.4), (2.4, trestle_h - 0.2)):
        for side in (-1.55, 1.55):
            b.add_beam((sc - 1.55, nc + side, z0), (sc + 1.55, nc + side, z1), 0.12, pal["wood_oak"])
            b.add_beam((sc + 1.55, nc + side, z0), (sc - 1.55, nc + side, z1), 0.12, pal["wood_oak"])
            b.add_beam((sc + side, nc - 1.55, z0), (sc + side, nc + 1.55, z1), 0.12, pal["wood_oak"])
            b.add_beam((sc + side, nc + 1.55, z0), (sc + side, nc - 1.55, z1), 0.12, pal["wood_oak"])
    # Heavy timber floor joists & tank deck
    b.add_box_center(sc, nc, trestle_h + 0.12, 4.4, 4.4, 0.26, pal["wood_dark"])

    # Cylindrical wooden cedar-stave water tank bound with iron tension hoops
    b.add_cylinder(sc, nc, trestle_h + 0.24, trestle_h + 0.24 + tank_h, tank_r, tank_r * 0.96, segs=24, mat=pal["wood_oak"], smooth=True)
    for k in range(7):
        hz = trestle_h + 0.50 + k * (tank_h - 0.55) / 6.0
        r_at = tank_r * (1.0 - 0.04 * (k / 6.0)) + 0.04
        b.add_cylinder(sc, nc, hz - 0.04, hz + 0.04, r_at, r_at, segs=24, mat=pal["iron_dark"], smooth=False)

    # Conical shingled roof with overhanging eaves & brass finial
    roof_z = trestle_h + 0.24 + tank_h
    b.add_cone(sc, nc, roof_z - 0.08, roof_z + 1.95, tank_r + 0.52, segs=24, mat=pal["roof_shingle"], smooth=False)
    b.add_cylinder(sc, nc, roof_z + 1.85, roof_z + 2.38, 0.05, 0.015, segs=6, mat=pal["brass"])

    # Hinged tapered galvanized iron water spout reaching toward Track 1 (-n) + pulley chains & weights
    sp_base = (sc, nc - tank_r + 0.1, trestle_h + 1.05)
    sp_tip = (sc, nc - tank_r - 2.35, trestle_h + 2.35)
    b.add_cyl_axis(sp_base, sp_tip, 0.28, 0.18, segs=10, mat=pal["iron_rust"])
    b.add_cyl_axis(sp_tip, (sc, nc - tank_r - 2.45, trestle_h + 1.75), 0.18, 0.15, segs=10, mat=pal["iron_dark"])
    # Counterweight chains & iron weight cylinders
    for dx in (-0.38, 0.38):
        b.add_cyl_axis((sc + dx, nc - tank_r - 1.5, trestle_h + 1.9), (sc + dx, nc - tank_r - 0.1, roof_z - 0.2), 0.02, 0.02, segs=5, mat=pal["iron_dark"])
        b.add_cylinder(sc + dx, nc - tank_r - 0.15, trestle_h + 1.4, trestle_h + 2.3, 0.12, 0.12, segs=8, mat=pal["iron_dark"])

    # Timber ladder up side
    for dx in (-0.22, 0.22):
        b.add_cylinder(sc - tank_r - 0.12, nc + dx, 0.0, roof_z, 0.035, 0.035, segs=6, mat=pal["wood_dark"])
    zz = 0.4
    while zz < roof_z:
        b.add_cyl_axis((sc - tank_r - 0.12, nc - 0.22, zz), (sc - tank_r - 0.12, nc + 0.22, zz), 0.02, 0.02, segs=5, mat=pal["wood_oak"])
        zz += 0.36

    objs.append(add_ground_skirt(scene, sc - 3.2, sc + 3.2, nc - 3.4, nc + 3.2, pal["gravel"], z=0.012, feather=1.3, name="sdvwater_Skirt"))
    objs.append(b.build())
    return objs


def build_sdvsandt(scene, pal):
    """Tall railway sanding tower beside Track 2 with sand bin, stove house & delivery spouts [911,149,113,185]."""
    objs = []
    b = SceneBuilder("sdvsandt", scene)

    sc, nc = 58.6, 16.8
    trestle_h = 6.10

    # Small brick sand-drying stove house at base + tall iron flue pipe
    b.add_box(sc - 2.8, sc - 0.6, nc - 1.3, nc + 1.3, 0.0, 2.55, pal["brick_red"])
    b.add_gabled_roof(sc - 2.8, sc - 0.6, nc - 1.3, nc + 1.3, 2.55, 0.85, pal["roof_slate"], pal["brick_red"], pal["ridge_grey"], overhang=0.22, ridge_along='s')
    b.add_door(sc - 1.7, nc - 1.3, 0.05, 0.95, 2.05, '-n', pal["wood_dark"], pal["wood_oak"], pal["glass"], pal["brass"], double=False, transom=False)
    b.add_cylinder(sc - 2.1, nc + 0.5, 2.8, 7.6, 0.14, 0.12, segs=8, mat=pal["iron_dark"])

    # Heavy X-braced timber tower trestle carrying tall dry-sand hopper bin
    w = 1.65
    for dx in (-w, w):
        for dy in (-w, w):
            b.add_box_center(sc + dx, nc + dy, 0.25, 0.44, 0.44, 0.50, pal["stone_grey"])
            b.add_box_center(sc + dx, nc + dy, 0.50 + (trestle_h - 0.50) * 0.5, 0.24, 0.24, trestle_h - 0.50, pal["wood_sleeper"])
    for z0, z1 in ((0.6, 3.2), (3.2, trestle_h - 0.2)):
        for side in (-w, w):
            b.add_beam((sc - w, nc + side, z0), (sc + w, nc + side, z1), 0.12, pal["wood_oak"])
            b.add_beam((sc + w, nc + side, z0), (sc - w, nc + side, z1), 0.12, pal["wood_oak"])
            b.add_beam((sc + side, nc - w, z0), (sc + side, nc + w, z1), 0.12, pal["wood_oak"])
            b.add_beam((sc + side, nc + w, z0), (sc + side, nc - w, z1), 0.12, pal["wood_oak"])

    # Elevated sand hopper bin (tapered iron bottom + timber/corrugated bin + pitched cap roof)
    b.add_cylinder(sc, nc, trestle_h - 1.15, trestle_h + 0.15, 0.55, 1.85, segs=4, mat=pal["iron_rust"], smooth=False)
    b.add_box_center(sc, nc, trestle_h + 2.05, 3.45, 3.45, 3.80, pal["wood_clap_tan"])
    b.add_box_center(sc, nc, trestle_h + 2.05, 3.55, 3.55, 0.18, pal["iron_dark"])
    b.add_box_center(sc, nc, trestle_h + 3.45, 3.55, 3.55, 0.18, pal["iron_dark"])
    b.add_hipped_roof(sc - 1.75, sc + 1.75, nc - 1.75, nc + 1.75, trestle_h + 3.95, 1.55, pal["roof_slate"], pal["ridge_grey"], pal["wood_dark"], overhang=0.35)

    # Vertical dry-sand hoist pipe & overhanging sand delivery spouts toward Track 2 (+n)
    b.add_cylinder(sc - 0.8, nc, 1.5, trestle_h + 3.6, 0.14, 0.14, segs=8, mat=pal["iron_dark"])
    for dx in (-0.6, 0.6):
        b.add_cyl_axis((sc + dx, nc + 1.4, trestle_h + 0.2), (sc + dx, nc + 2.95, trestle_h - 1.45), 0.12, 0.10, segs=8, mat=pal["iron_rust"])
        b.add_cyl_axis((sc + dx, nc + 2.95, trestle_h - 1.45), (sc + dx, nc + 2.95, trestle_h - 2.35), 0.10, 0.10, segs=8, mat=pal["iron_dark"])

    objs.append(add_ground_skirt(scene, sc - 3.6, sc + 2.8, nc - 2.6, nc + 2.6, pal["earth"], z=0.012, feather=1.3, name="sdvsandt_Skirt"))
    objs.append(b.build())
    return objs


def build_sdvtrees(scene, pal):
    """Young street trees with cast-iron circular tree guards along the foreground platform [0,388,187,109]."""
    objs = []
    b = SceneBuilder("sdvtrees", scene)

    plat_z = 0.62
    tree_specs = [
        (1.8, 26.8, 2.95, 1.02, 701),
        (4.3, 26.8, 3.15, 1.08, 702),
        (6.8, 26.8, 2.85, 0.98, 703),
    ]
    bark_mat = pal["wood_dark"]

    for ts, tn, th, crown_r, seed in tree_specs:
        rng = random.Random(seed)
        # Soil pit grate & decorative cast-iron circular tree guard (radius 0.42m, height 1.55m)
        b.add_cylinder(ts, tn, plat_z - 0.04, plat_z + 0.04, 0.56, 0.56, segs=12, mat=pal["iron_dark"])
        b.add_cylinder(ts, tn, plat_z + 0.02, plat_z + 0.06, 0.44, 0.44, segs=12, mat=pal["earth"])
        guard_r = 0.40
        guard_h = 1.48
        # Horizontal iron rings
        for gz in (plat_z + 0.12, plat_z + 0.78, plat_z + guard_h - 0.12):
            for k in range(12):
                a0, a1 = 2.0 * math.pi * k / 12, 2.0 * math.pi * (k + 1) / 12
                b.add_beam((ts + guard_r * math.cos(a0), tn + guard_r * math.sin(a0), gz),
                           (ts + guard_r * math.cos(a1), tn + guard_r * math.sin(a1), gz), 0.032, pal["iron_dark"])
        # Vertical wrought-iron guard bars flaring slightly at top
        for k in range(8):
            a = 2.0 * math.pi * k / 8
            ca, sa = math.cos(a), math.sin(a)
            b.add_cyl_axis((ts + guard_r * ca, tn + guard_r * sa, plat_z + 0.04),
                           (ts + (guard_r + 0.06) * ca, tn + (guard_r + 0.06) * sa, plat_z + guard_h), 0.022, 0.018, segs=6, mat=pal["iron_dark"])

        # Slender branching dark-bark trunk & limbs
        trunk_top = plat_z + th * 0.58
        b.add_cylinder(ts, tn, plat_z + 0.02, trunk_top, 0.11, 0.065, segs=8, mat=bark_mat)
        for br in range(6):
            ba = 2.0 * math.pi * br / 6.0 + rng.uniform(-0.3, 0.3)
            bz0 = plat_z + th * rng.uniform(0.42, 0.58)
            blen = crown_r * rng.uniform(0.65, 0.95)
            bz1 = bz0 + rng.uniform(0.55, 1.05)
            bx1 = ts + math.cos(ba) * blen * 0.72
            by1 = tn + math.sin(ba) * blen * 0.72
            b.add_cyl_axis((ts, tn, bz0), (bx1, by1, bz1), 0.045, 0.020, segs=6, mat=bark_mat)
            # Organic leafy foliage clusters around each branch tip (NO cones/blobs!)
            b.add_shrub(bx1, by1, bz1 - 0.32, crown_r * 0.52, crown_r * 0.78, pal["foliage"], pal["foliage_dark"], seed=seed * 13 + br, density=16)
        # Upper central leafy crown
        b.add_shrub(ts, tn, trunk_top + 0.10, crown_r * 0.72, crown_r * 1.10, pal["foliage"], pal["foliage_dark"], seed=seed * 19, density=26)

    objs.append(b.build())
    return objs
