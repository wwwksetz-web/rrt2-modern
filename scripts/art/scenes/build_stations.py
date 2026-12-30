"""Build all 15 richly detailed station buildings (styles V, C, M, T, K x sizes 1, 2, 3)."""

import math
import random

from scene_core import SceneBuilder, add_ground_skirt
from scene_mats import sign_mat


def _style_materials(style, pal):
    if style == 'V':
        return dict(
            wall=pal["brick_red"],
            wall_alt=pal["brick_dark"],
            trim=pal["stone_cream"],
            plinth=pal["stone_grey"],
            roof=pal["roof_slate"],
            ridge=pal["ridge_grey"],
            door=pal["iron_green"],
            accent=pal["iron_green"],
            canopy_post=pal["iron_green"],
            platform=pal["wood_plank"],
            coping=pal["stone_coping"],
            sign_bg=(28, 52, 42),
            sign_fg=(236, 220, 176),
        )
    if style == 'C':
        return dict(
            wall=pal["wood_clap_cream"],
            wall_alt=pal["plaster_cream"],
            trim=pal["iron_blue"],
            plinth=pal["stone_grey"],
            roof=pal["roof_teal"],
            ridge=pal["ridge_grey"],
            door=pal["iron_blue"],
            accent=pal["stone_cream"],
            canopy_post=pal["iron_blue"],
            platform=pal["wood_plank"],
            coping=pal["stone_coping"],
            sign_bg=(32, 56, 78),
            sign_fg=(240, 232, 208),
        )
    if style == 'M':
        return dict(
            wall=pal["plaster_ochre"],
            wall_alt=pal["plaster_cream"],
            trim=pal["plaster_cream"],
            plinth=pal["stone_coping"],
            roof=pal["roof_terra"],
            ridge=pal["roof_terra"],
            door=pal["wood_dark"],
            accent=pal["wood_oak"],
            canopy_post=pal["plaster_ochre"],
            platform=pal["stone_coping"],
            coping=pal["stone_cream"],
            sign_bg=(68, 40, 24),
            sign_fg=(242, 220, 178),
        )
    if style == 'T':
        return dict(
            wall=pal["plaster_tudor"],
            wall_alt=pal["brick_warm"],
            trim=pal["wood_dark"],
            plinth=pal["stone_grey"],
            roof=pal["roof_shingle"],
            ridge=pal["wood_dark"],
            door=pal["wood_dark"],
            accent=pal["stone_cream"],
            canopy_post=pal["wood_dark"],
            platform=pal["wood_plank"],
            coping=pal["stone_coping"],
            sign_bg=(48, 32, 22),
            sign_fg=(238, 220, 182),
        )
    return dict(
        wall=pal["plaster_jp"],
        wall_alt=pal["wood_dark"],
        trim=pal["wood_dark"],
        plinth=pal["stone_grey"],
        roof=pal["roof_kawara"],
        ridge=pal["ridge_white"],
        door=pal["wood_dark"],
        accent=pal["wood_oak"],
        canopy_post=pal["wood_dark"],
        platform=pal["wood_weathered"],
        coping=pal["stone_grey"],
        sign_bg=(34, 26, 22),
        sign_fg=(234, 224, 196),
    )


def _add_luggage_trolley(b, pal, sc, nc, plat_z):
    """4-wheel wooden railway porter's luggage trolley loaded with strapped trunks."""
    # Deck & wheels
    b.add_box(sc - 0.85, sc + 0.85, nc - 0.42, nc + 0.42, plat_z + 0.24, plat_z + 0.32, pal["wood_oak"])
    for wx in (-0.58, 0.58):
        for wy in (-0.36, 0.36):
            b.add_cyl_axis((sc + wx, nc + wy - 0.04, plat_z + 0.16), (sc + wx, nc + wy + 0.04, plat_z + 0.16), 0.16, 0.16, segs=10, mat=pal["iron_dark"])
    # End push-bar railing & pull handle
    for wy in (-0.36, 0.36):
        b.add_cylinder(sc - 0.80, nc + wy, plat_z + 0.32, plat_z + 1.02, 0.025, 0.025, segs=6, mat=pal["iron_dark"])
    b.add_cyl_axis((sc - 0.80, nc - 0.38, plat_z + 0.98), (sc - 0.80, nc + 0.38, plat_z + 0.98), 0.028, 0.028, segs=6, mat=pal["wood_dark"])
    b.add_beam((sc + 0.85, nc, plat_z + 0.26), (sc + 1.45, nc - 0.15, plat_z + 0.62), 0.032, pal["iron_dark"])
    # Stacked leather trunks & timber freight box on trolley
    b.add_box(sc - 0.68, sc + 0.12, nc - 0.34, nc + 0.34, plat_z + 0.32, plat_z + 0.78, pal["wood_dark"])
    b.add_box(sc - 0.70, sc + 0.14, nc - 0.35, nc + 0.35, plat_z + 0.53, plat_z + 0.57, pal["brass"])
    b.add_box(sc + 0.18, sc + 0.76, nc - 0.30, nc + 0.30, plat_z + 0.32, plat_z + 0.68, pal["wood_clap_tan"])
    b.add_box(sc - 0.45, sc + 0.18, nc - 0.24, nc + 0.24, plat_z + 0.78, plat_z + 1.08, pal["brick_warm"])


def _add_milk_churns(b, pal, sc, nc, plat_z):
    """Cluster of 4 classic galvanized metal railway milk churns."""
    offsets = [(0.0, 0.0), (0.34, 0.08), (0.16, -0.32), (0.50, -0.24)]
    for ds, dn in offsets:
        cs, cn = sc + ds, nc + dn
        b.add_cylinder(cs, cn, plat_z, plat_z + 0.44, 0.15, 0.145, segs=10, mat=pal["galv_zinc"])
        b.add_cylinder(cs, cn, plat_z + 0.44, plat_z + 0.56, 0.145, 0.085, segs=10, mat=pal["galv_zinc"])
        b.add_cylinder(cs, cn, plat_z + 0.56, plat_z + 0.66, 0.09, 0.10, segs=10, mat=pal["galv_zinc"])
        b.add_cylinder(cs, cn, plat_z + 0.64, plat_z + 0.70, 0.105, 0.095, segs=10, mat=pal["iron_dark"])


def _add_platform_props(b, pal, smat, s0, s1, n_front, n_back, plat_z, rng):
    """Platform coping with varied stone tones, lamps, benches, luggage trolley, milk churns."""
    coping_mats = [pal["stone_coping"], pal["stone_coping_b"], pal["stone_coping_c"]]
    n_coping = max(5, int((s1 - s0) / 1.85))
    for i in range(n_coping):
        cs0 = s0 + (s1 - s0) * (i / n_coping) + 0.015
        cs1 = s0 + (s1 - s0) * ((i + 1) / n_coping) - 0.015
        cm = coping_mats[(i * 7 + rng.randrange(3)) % 3]
        b.add_box(cs0, cs1, n_front, n_front + 0.54, 0.0, plat_z + 0.035, cm)

    b.add_box(s0 + 0.05, s1 - 0.05, n_front + 0.48, n_back, 0.0, plat_z - 0.06, smat["plinth"])
    b.add_box(s0 + 0.05, s1 - 0.05, n_front + 0.48, n_back, plat_z - 0.06, plat_z, smat["platform"])

    # Sloped ramp at right (+s) end
    ramp_len = 1.4
    b.add_poly(
        [(s1, n_front, 0.0), (s1 + ramp_len, n_front, 0.0), (s1 + ramp_len, n_back, 0.0), (s1, n_back, 0.0),
         (s1, n_front, plat_z), (s1, n_back, plat_z)],
        [(0, 1, 2, 3), (4, 1, 2, 5), (0, 1, 4), (3, 5, 2), (0, 4, 5, 3)],
        smat["coping"],
    )

    # Ornate cast-iron gas lamps along platform edge
    lamp_n = n_front + 0.82
    lamp_positions = [s0 + 2.4, s1 - 2.2]
    if s1 - s0 > 24.0:
        lamp_positions.extend([s0 + 13.5, s1 - 13.5])
    for ls in lamp_positions:
        if ls < 3.5:
            continue
        b.add_cylinder(ls, lamp_n, plat_z, plat_z + 0.65, 0.14, 0.085, segs=8, mat=pal["iron_dark"])
        b.add_cylinder(ls, lamp_n, plat_z + 0.65, plat_z + 2.85, 0.055, 0.04, segs=8, mat=pal["iron_dark"])
        b.add_box_center(ls, lamp_n, plat_z + 2.75, 0.36, 0.08, 0.05, pal["iron_dark"])
        b.add_box_center(ls, lamp_n, plat_z + 2.88, 0.34, 0.34, 0.06, pal["iron_dark"])
        b.add_box_center(ls, lamp_n, plat_z + 3.12, 0.26, 0.26, 0.40, pal["canopy_glass"])
        b.add_cone(ls, lamp_n, plat_z + 3.32, plat_z + 3.58, 0.22, segs=4, mat=pal["iron_dark"])
        b.add_cylinder(ls, lamp_n, plat_z + 3.58, plat_z + 3.72, 0.025, 0.01, segs=6, mat=pal["brass"])

    # Slatted waiting benches
    bench_n = n_back - 0.75
    bench_spots = [s0 + 4.2, s1 - 4.4]
    if s1 - s0 > 28.0:
        bench_spots.extend([s0 + 11.5, s1 - 11.5])
    for bs in bench_spots:
        if bs < 4.5 or bs > s1 - 2.0:
            continue
        for dx in (-0.65, 0.65):
            b.add_box_center(bs + dx, bench_n, plat_z + 0.26, 0.08, 0.50, 0.52, pal["iron_dark"])
        b.add_box_center(bs, bench_n, plat_z + 0.46, 1.75, 0.46, 0.06, pal["wood_oak"])
        b.add_box_center(bs, bench_n + 0.20, plat_z + 0.78, 1.75, 0.06, 0.38, pal["wood_oak"])

    # Porter's luggage trolley & galvanized milk churns!
    if s1 - s0 > 18.0:
        _add_luggage_trolley(b, pal, s1 - 3.6, n_front + 1.45, plat_z)
        _add_milk_churns(b, pal, s0 + 7.2 if s0 + 7.2 > 6.5 else s1 - 8.2, n_back - 0.85, plat_z)
    else:
        _add_milk_churns(b, pal, s1 - 2.0, n_front + 1.30, plat_z)


def _add_hall_block(
    b, pal, smat, style,
    s0, s1, n0, n1, z0, wall_h, roof_h,
    bays, storeys=1, has_door=True,
    chimneys=True, pediment=False, posters_out=None,
):
    ws = s1 - s0
    wn = n1 - n0
    sm = 0.5 * (s0 + s1)
    nm = 0.5 * (n0 + n1)
    z_top = z0 + wall_h

    b.add_box(s0 - 0.08, s1 + 0.08, n0 - 0.08, n1 + 0.08, z0, z0 + 0.55, smat["plinth"])
    b.add_box(s0, s1, n0, n1, z0 + 0.55, z_top, smat["wall"])

    b.add_box(s0 - 0.10, s1 + 0.10, n0 - 0.10, n1 + 0.10, z0 + 0.52, z0 + 0.66, smat["trim"])
    if storeys >= 2:
        z_mid = z0 + 3.40
        b.add_box(s0 - 0.12, s1 + 0.12, n0 - 0.12, n1 + 0.12, z_mid - 0.10, z_mid + 0.12, smat["trim"])
    b.add_box(s0 - 0.15, s1 + 0.15, n0 - 0.15, n1 + 0.15, z_top - 0.24, z_top + 0.04, smat["trim"])

    for sx in (s0, s1):
        for ny in (n0, n1):
            b.add_box_center(sx, ny, z0 + wall_h * 0.5, 0.28, 0.28, wall_h, smat["trim"])

    # Rainwater downpipes at front visible corners
    b.add_downpipe(s0 + 0.14, n0 - 0.10, z0, z_top, pal["iron_dark"])
    b.add_downpipe(s1 - 0.14, n0 - 0.10, z0, z_top, pal["iron_dark"])

    if style in ('T', 'K'):
        for i in range(bays + 1):
            bs = s0 + ws * (i / bays)
            for ny in (n0 - 0.04, n1 + 0.04):
                b.add_box_center(bs, ny, z0 + wall_h * 0.5, 0.18, 0.14, wall_h, smat["trim"])
            if style == 'T' and i < bays:
                bs_next = s0 + ws * ((i + 1) / bays)
                for ny in (n0 - 0.05, n1 + 0.05):
                    b.add_beam((bs, ny, z_top - 1.35), (0.5 * (bs + bs_next), ny, z_top - 0.18), 0.13, smat["trim"])
                    b.add_beam((bs_next, ny, z_top - 1.35), (0.5 * (bs + bs_next), ny, z_top - 0.18), 0.13, smat["trim"])
        for ny in (n0 - 0.05, n1 + 0.05):
            b.add_box(s0, s1, ny - 0.07, ny + 0.07, z_top - 1.42, z_top - 1.24, smat["trim"])
            if storeys >= 2:
                b.add_box(s0, s1, ny - 0.07, ny + 0.07, z0 + 3.30, z0 + 3.48, smat["trim"])

    arched = (style == 'M')
    panes = (3, 3) if style == 'T' else ((2, 3) if style == 'K' else (2, 2))
    for face, ny in (('-n', n0), ('+n', n1)):
        for i in range(bays):
            sc = s0 + ws * ((i + 0.5) / bays)
            is_door = has_door and (i == bays // 2)
            if is_door:
                b.add_door(
                    sc, ny, z0 + 0.02, 1.65, 2.35, face,
                    smat["trim"], smat["door"], pal["glass"], pal["brass"],
                    double=True, transom=True,
                )
            else:
                g_mat = pal["glass_warm"] if (i + (1 if face == '-n' else 2)) % 5 == 0 else pal["glass"]
                c_mat = pal["curtain"] if (i % 2 == 0) else None
                b.add_window(
                    sc, ny, z0 + 0.92, 1.15, 1.65, face,
                    smat["trim"], g_mat, smat["coping"], smat["trim"],
                    mat_curtain=c_mat, arched=arched, panes=panes,
                )
            if storeys >= 2 and wall_h >= 5.4:
                g_mat2 = pal["glass_warm"] if (i % 4 == 1) else pal["glass"]
                c_mat2 = pal["curtain"] if (i % 3 != 1) else None
                b.add_window(
                    sc, ny, z0 + 3.85, 1.05, 1.55, face,
                    smat["trim"], g_mat2, smat["coping"], smat["trim"],
                    mat_curtain=c_mat2, arched=arched, panes=panes,
                )

    # Framed vintage railway travel posters on the track-facing wall between bays
    if posters_out is not None and bays >= 3:
        for idx, pi in enumerate((0, bays - 1)):
            ps = s0 + ws * ((pi + 0.92) / bays)
            if abs(ps - s1) < 0.7:
                ps = s0 + ws * ((pi + 0.12) / bays)
            pmat = pal["poster_a"] if idx % 2 == 0 else pal["poster_b"]
            posters_out.append(b.add_sign_panel(ps, n0 - 0.03, z0 + 1.55, 0.72, 0.96, '-n', pmat, pal["wood_dark"], thickness=0.04))

    end_bays = max(1, min(3, int(round(wn / 2.6))))
    for face, sx in (('-s', s0), ('+s', s1)):
        for j in range(end_bays):
            nc = n0 + wn * ((j + 0.5) / end_bays)
            b.add_window(
                sx, nc, z0 + 0.92, 1.10, 1.60, face,
                smat["trim"], pal["glass"], smat["coping"], smat["trim"],
                mat_curtain=pal["curtain"], arched=arched, panes=panes,
            )
            if storeys >= 2 and wall_h >= 5.4:
                b.add_window(
                    sx, nc, z0 + 3.85, 1.00, 1.50, face,
                    smat["trim"], pal["glass"], smat["coping"], smat["trim"],
                    mat_curtain=pal["curtain"], arched=arched, panes=panes,
                )

    overhang = 0.85 if style == 'K' else (0.55 if style == 'T' else 0.42)
    if style == 'T':
        b.add_gabled_roof(s0, s1, n0, n1, z_top, roof_h, smat["roof"], smat["wall"], smat["ridge"], smat["trim"], overhang=overhang, ridge_along='s')
        cw = min(4.8, ws * 0.42)
        b.add_gabled_roof(sm - cw * 0.5, sm + cw * 0.5, n0 - 0.35, nm, z_top, roof_h * 0.92, smat["roof"], smat["wall"], smat["ridge"], smat["trim"], overhang=0.35, ridge_along='n')
    else:
        b.add_hipped_roof(
            s0, s1, n0, n1, z_top, roof_h, smat["roof"], smat["ridge"], smat["trim"],
            mat_gutter=pal["iron_dark"], overhang=overhang, finials=(style in ('V', 'C')),
        )
        if style == 'K':
            b.add_box(s0 - overhang - 0.15, s1 + overhang + 0.15, n0 - overhang - 0.15, n1 + overhang + 0.15, z_top + 0.02, z_top + 0.16, smat["roof"])
            inset = min((wn + 2 * overhang) * 0.48, (ws + 2 * overhang) * 0.45)
            for rx in (s0 - overhang + inset, s1 + overhang - inset):
                b.add_box_center(rx, nm, z_top + roof_h + 0.24, 0.32, 0.36, 0.42, smat["ridge"])

    if pediment and style == 'C':
        pw = min(5.4, ws * 0.45)
        ph = min(2.2, roof_h * 0.85)
        ny = n0 - 0.18
        b.add_poly([(sm - pw * 0.5, ny, z_top), (sm + pw * 0.5, ny, z_top), (sm, ny, z_top + ph)], [(0, 1, 2)], smat["wall"])
        b.add_beam((sm - pw * 0.5 - 0.2, ny - 0.06, z_top), (sm, ny - 0.06, z_top + ph + 0.08), 0.20, smat["trim"], 0.24)
        b.add_beam((sm + pw * 0.5 + 0.2, ny - 0.06, z_top), (sm, ny - 0.06, z_top + ph + 0.08), 0.20, smat["trim"], 0.24)
        b.add_beam((sm - pw * 0.5 - 0.2, ny - 0.06, z_top), (sm + pw * 0.5 + 0.2, ny - 0.06, z_top), 0.20, smat["trim"], 0.24)
        b.add_box_center(sm, ny - 0.05, z_top + ph * 0.42, 0.72, 0.12, 0.72, smat["trim"])
        b.add_box_center(sm, ny - 0.08, z_top + ph * 0.42, 0.54, 0.08, 0.54, pal["glass"])

    if chimneys and style in ('V', 'C', 'T'):
        ch_mat = pal["brick_red"] if style != 'T' else pal["brick_warm"]
        for cs in (s0 + ws * 0.22, s1 - ws * 0.22):
            if ws < 10.0 and cs > sm:
                continue
            b.add_chimney(cs, nm + wn * 0.18, z_top + roof_h * 0.3, z_top + roof_h + 1.05, 0.82, 0.62, ch_mat, pal["stone_coping"], pal["roof_terra"])


def _add_canopy(b, pal, smat, style, s0, s1, n_front, n_wall, plat_z, z_eave=3.25):
    ws = s1 - s0
    bays = max(2, int(round(ws / 3.8)))
    col_n = n_front + 0.45

    for i in range(bays + 1):
        cs = s0 + ws * (i / bays)
        if style in ('V', 'C'):
            b.add_cylinder(cs, col_n, plat_z, plat_z + 0.45, 0.14, 0.11, segs=8, mat=smat["canopy_post"])
            b.add_cylinder(cs, col_n, plat_z + 0.45, z_eave, 0.085, 0.075, segs=8, mat=smat["canopy_post"])
            b.add_box_center(cs, col_n, z_eave - 0.08, 0.24, 0.24, 0.16, smat["trim"])
        elif style == 'M':
            b.add_box_center(cs, col_n, 0.5 * (plat_z + z_eave), 0.44, 0.44, z_eave - plat_z, smat["wall"])
            b.add_box_center(cs, col_n, plat_z + 0.18, 0.54, 0.54, 0.36, smat["plinth"])
        else:
            b.add_box_center(cs, col_n, 0.5 * (plat_z + z_eave), 0.20, 0.20, z_eave - plat_z, smat["canopy_post"])

        if style != 'M':
            for side in (-1, 1):
                if (i == 0 and side == -1) or (i == bays and side == 1):
                    continue
                b.add_beam((cs, col_n, z_eave - 0.72), (cs + side * 0.65, col_n, z_eave - 0.06), 0.075, smat["canopy_post"])
            b.add_beam((cs, col_n, z_eave - 0.62), (cs, col_n + 0.62, z_eave + 0.05), 0.075, smat["canopy_post"])

    b.add_box(s0 - 0.25, s1 + 0.25, col_n - 0.10, col_n + 0.10, z_eave - 0.14, z_eave + 0.06, smat["canopy_post"])

    z_back = z_eave + 0.75
    n_ov = col_n - 0.45
    t = 0.10
    pts = [
        (s0 - 0.35, n_ov, z_eave), (s1 + 0.35, n_ov, z_eave),
        (s1 + 0.35, n_wall + 0.15, z_back), (s0 - 0.35, n_wall + 0.15, z_back),
        (s0 - 0.35, n_ov, z_eave + t), (s1 + 0.35, n_ov, z_eave + t),
        (s1 + 0.35, n_wall + 0.15, z_back + t), (s0 - 0.35, n_wall + 0.15, z_back + t),
    ]
    faces = [(4, 5, 6, 7), (3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    b.add_poly(pts, faces, smat["roof"])
    b.add_box(s0 - 0.35, s1 + 0.35, n_ov - 0.05, n_ov + 0.05, z_eave - 0.14, z_eave + 0.10, smat["trim"])
    # Eave gutter along canopy edge
    b.add_box(s0 - 0.38, s1 + 0.38, n_ov - 0.11, n_ov - 0.02, z_eave - 0.12, z_eave - 0.02, pal["iron_dark"])


def _add_clock_tower(b, pal, smat, style, sc, nc, z_base, shaft_top, spire_top, width=2.75, clock_faces=True, objs_out=None):
    """Slender architectural clock & open arched belfry tower with true round clock faces & steep spire."""
    hw = width * 0.5
    if style == 'M':
        rad = hw * 0.96
        b.add_cylinder(sc, nc, z_base, shaft_top, rad, rad * 0.95, segs=12, mat=smat["wall"], smooth=False)
        b.add_cylinder(sc, nc, shaft_top - 0.25, shaft_top + 0.12, rad * 1.10, rad * 1.10, segs=12, mat=smat["trim"], smooth=False)
        for ang_deg in (0, 60, 120, 180, 240, 300):
            a = math.radians(ang_deg)
            ox, oy = sc + (rad - 0.02) * math.cos(a), nc + (rad - 0.02) * math.sin(a)
            b.add_box_center(ox, oy, shaft_top - 1.25, 0.52, 0.52, 1.35, pal["glass"])
        b.add_cone(sc, nc, shaft_top + 0.05, spire_top - 0.45, rad * 1.24, segs=12, mat=smat["roof"], smooth=False)
        b.add_cylinder(sc, nc, spire_top - 0.50, spire_top, 0.055, 0.035, segs=8, mat=pal["iron_dark"])
        b.add_box_center(sc, nc, spire_top - 0.20, 0.55, 0.07, 0.07, pal["iron_dark"])
        return

    # Slender brick & stone lower clock stage (up to belfry_bot)
    belfry_h = 1.95 if (shaft_top - z_base) > 4.2 else 0.0
    belfry_bot = shaft_top - belfry_h

    # Solid lower brick shaft + carved sandstone corner quoins
    b.add_box(sc - hw, sc + hw, nc - hw, nc + hw, z_base, belfry_bot, smat["wall"])
    for sx in (sc - hw, sc + hw):
        for ny in (nc - hw, nc + hw):
            b.add_box_center(sx, ny, 0.5 * (z_base + belfry_bot), 0.28, 0.28, belfry_bot - z_base, smat["trim"])

    # Stone stringcourse separating clock stage and belfry
    b.add_box(sc - hw - 0.16, sc + hw + 0.16, nc - hw - 0.16, nc + hw + 0.16, belfry_bot - 0.16, belfry_bot + 0.08, smat["trim"])

    # Open arched belfry stage with corner stone piers, arches & hanging bronze bell!
    if belfry_h > 0.5:
        pier_w = 0.46
        for sx in (sc - hw + pier_w * 0.5, sc + hw - pier_w * 0.5):
            for ny in (nc - hw + pier_w * 0.5, nc + hw - pier_w * 0.5):
                b.add_box_center(sx, ny, belfry_bot + belfry_h * 0.5, pier_w, pier_w, belfry_h, smat["wall"])
                b.add_box_center(sx, ny, belfry_bot + belfry_h * 0.5, pier_w + 0.06, pier_w + 0.06, 0.18, smat["trim"])
        # Stone arch lintel & spandrels at top of belfry openings
        b.add_box(sc - hw, sc + hw, nc - hw, nc + hw, shaft_top - 0.55, shaft_top, smat["wall"])
        # Dark recessed arched openings on visible faces + hanging bronze bell inside!
        b.add_box(sc - hw + pier_w, sc + hw - pier_w, nc - hw + pier_w, nc + hw - pier_w, belfry_bot + 0.05, belfry_bot + 0.25, smat["trim"])
        # Hanging bronze bell suspended inside the open belfry
        b.add_cylinder(sc, nc, belfry_bot + 0.55, belfry_bot + 1.25, 0.42, 0.22, segs=12, mat=pal["brass"])
        b.add_cylinder(sc, nc, belfry_bot + 1.25, shaft_top - 0.45, 0.06, 0.06, segs=8, mat=pal["iron_dark"])
        # Stone arched hood moldings on front (-n) and left (-s)
        for face in ('-n', '-s'):
            ar = (width - 2 * pier_w) * 0.48
            for k in range(8):
                a = math.pi * (k + 0.5) / 8
                if face == '-n':
                    b.add_box_center(sc + ar * math.cos(a), nc - hw - 0.04, shaft_top - 0.58 + ar * 0.55 * math.sin(a), 0.22, 0.14, 0.16, smat["trim"])
                else:
                    b.add_box_center(sc - hw - 0.04, nc + ar * math.cos(a), shaft_top - 0.58 + ar * 0.55 * math.sin(a), 0.14, 0.22, 0.16, smat["trim"])

    # Projecting corbeled stone cornice + corner stone pinnacles at top of shaft
    b.add_box(sc - hw - 0.22, sc + hw + 0.22, nc - hw - 0.22, nc + hw + 0.22, shaft_top - 0.22, shaft_top + 0.10, smat["trim"])
    for sx in (sc - hw - 0.08, sc + hw + 0.08):
        for ny in (nc - hw - 0.08, nc + hw + 0.08):
            b.add_box_center(sx, ny, shaft_top + 0.32, 0.24, 0.24, 0.44, smat["trim"])
            b.add_cone(sx, ny, shaft_top + 0.54, shaft_top + 0.92, 0.13, segs=4, mat=smat["trim"])

    # TRUE ROUND circular clock faces set in carved sandstone rings!
    if clock_faces:
        clk_z = belfry_bot - 1.12 if belfry_h > 0.5 else shaft_top - 1.10
        clk_r = min(0.76, width * 0.28)
        o1 = b.add_round_clock(sc, nc - hw - 0.02, clk_z, clk_r, '-n', pal["clock"], pal["brass"], smat["trim"])
        o2 = b.add_round_clock(sc - hw - 0.02, nc, clk_z, clk_r, '-s', pal["clock"], pal["brass"], smat["trim"])
        if objs_out is not None:
            objs_out.extend([o1, o2])

    # Steep slender pyramidal slate spire + ornate brass weathervane finial
    spire_h = spire_top - shaft_top - 0.95
    b.add_hipped_roof(sc - hw, sc + hw, nc - hw, nc + hw, shaft_top + 0.10, spire_h, smat["roof"], smat["ridge"], smat["trim"], overhang=0.22)
    b.add_cylinder(sc, nc, shaft_top + spire_h, spire_top, 0.055, 0.018, segs=8, mat=pal["brass"])
    b.add_cylinder(sc, nc, spire_top - 0.65, spire_top - 0.42, 0.13, 0.13, segs=8, mat=pal["brass"])
    b.add_box_center(sc, nc, spire_top - 0.28, 0.62, 0.04, 0.06, pal["brass"])


def build_station(scene, pal, style, size):
    """Build any of the 15 stations: style in V,C,M,T,K; size in 1,2,3."""
    name = f"sd{style.lower()}stat{size}"
    smat = _style_materials(style, pal)
    rng = random.Random(name)
    objs = []
    b = SceneBuilder(name, scene)

    plat_z = 0.62

    if size == 1:
        ps0, ps1 = 14.4, 23.4
        pn0 = 26.6
        hs0, hs1 = 14.8, 22.8
        hn0, hn1 = 28.4, 33.8
        wall_h = 2.95
        roof_h = 1.40 if style != 'K' else 1.25

        _add_platform_props(b, pal, smat, ps0, ps1, pn0, hn0 + 0.1, plat_z, rng)
        _add_hall_block(b, pal, smat, style, hs0, hs1, hn0, hn1, plat_z - 0.05, wall_h, roof_h, bays=4, storeys=1, has_door=True, chimneys=True, pediment=(style == 'C'), posters_out=objs)
        _add_canopy(b, pal, smat, style, hs0 + 0.3, hs1 - 0.3, pn0 + 0.15, hn0, plat_z, z_eave=2.85)
        sg = sign_mat(f"sign_{name}", "DEPOT", bg=smat["sign_bg"], fg=smat["sign_fg"])
        objs.append(b.add_sign_panel(0.5 * (hs0 + hs1), pn0 + 0.15, 2.86, 2.1, 0.42, '-n', sg, smat["trim"], thickness=0.05))
        objs.append(add_ground_skirt(scene, ps0 - 0.9, ps1 + 1.8, pn0 - 0.8, hn1 + 1.0, pal["gravel"], z=0.012, feather=0.9, name=name + "_Skirt"))

    elif size == 2:
        ps0, ps1 = 11.4, 31.4
        pn0 = 26.0
        hn0, hn1 = 28.2, 34.0
        _add_platform_props(b, pal, smat, ps0, ps1, pn0, hn0 + 0.1, plat_z, rng)
        _add_hall_block(b, pal, smat, style, 11.8, 22.6, hn0, hn1, plat_z - 0.05, 3.45, 1.85, bays=5, storeys=1, has_door=True, chimneys=True, pediment=(style == 'C'), posters_out=objs)
        _add_hall_block(b, pal, smat, style, 22.6, 30.6, hn0 + 0.3, hn1 - 0.4, plat_z - 0.05, 3.00, 1.45, bays=3, storeys=1, has_door=True, chimneys=False, pediment=False)
        _add_canopy(b, pal, smat, style, 12.2, 30.2, pn0 + 0.15, hn0, plat_z, z_eave=3.05)

        if style == 'K':
            b.add_box(14.4, 20.0, 29.4, 32.8, plat_z + 4.2, plat_z + 5.0, smat["wall"])
            b.add_hipped_roof(14.2, 20.2, 29.2, 33.0, plat_z + 5.0, 1.10, smat["roof"], smat["ridge"], smat["trim"], overhang=0.60)
        elif style in ('V', 'C', 'M'):
            _add_clock_tower(b, pal, smat, style, 17.2, 31.2, plat_z + 3.2, plat_z + 5.3, plat_z + 6.9, width=2.05, clock_faces=(style != 'M'), objs_out=objs)
        else:
            b.add_box(16.0, 18.4, 30.0, 32.2, plat_z + 4.1, plat_z + 5.5, smat["wall"])
            b.add_hipped_roof(15.9, 18.5, 29.9, 32.3, plat_z + 5.5, 1.00, smat["roof"], smat["ridge"], smat["trim"], overhang=0.32)

        sg = sign_mat(f"sign_{name}", "STATION", bg=smat["sign_bg"], fg=smat["sign_fg"])
        objs.append(b.add_sign_panel(17.2, pn0 + 0.15, 3.08, 2.7, 0.48, '-n', sg, smat["trim"], thickness=0.05))
        objs.append(add_ground_skirt(scene, ps0 - 1.0, ps1 + 1.8, pn0 - 0.8, hn1 + 1.2, pal["gravel"], z=0.012, feather=1.0, name=name + "_Skirt"))

    else:
        if style == 'T':
            ps0, ps1 = 1.0, 39.2
            pn0 = 24.5
            w_left, w_mid, w_right = (1.5, 13.5), (13.5, 25.5), (25.5, 37.8)
            mid_h, mid_rh = 5.4, 2.5
            wing_h, wing_rh = 4.2, 2.0
        else:
            ps0, ps1 = -2.5, 42.2 if style != 'M' else 41.2
            pn0 = 24.2
            w_left = (-2.0, 13.5)
            w_mid = (13.5, 26.0)
            w_right = (26.0, 40.4 if style != 'M' else 39.6)
            mid_h = 6.2 if style != 'K' else 5.8
            mid_rh = 2.6 if style != 'K' else 2.0
            wing_h = 4.6 if style != 'K' else 4.3
            wing_rh = 2.1 if style != 'K' else 1.7

        hn0, hn1 = 27.6, 35.6
        _add_platform_props(b, pal, smat, ps0, ps1, pn0, hn0 + 0.1, plat_z, rng)

        _add_hall_block(b, pal, smat, style, w_left[0], w_left[1], hn0 + 0.35, hn1 - 0.35, plat_z - 0.05, wing_h, wing_rh, bays=5, storeys=1, has_door=True, chimneys=True, pediment=False, posters_out=objs)
        _add_hall_block(b, pal, smat, style, w_mid[0], w_mid[1], hn0, hn1, plat_z - 0.05, mid_h, mid_rh, bays=5, storeys=2, has_door=True, chimneys=True, pediment=(style == 'C'), posters_out=objs)
        _add_hall_block(b, pal, smat, style, w_right[0], w_right[1], hn0 + 0.35, hn1 - 0.35, plat_z - 0.05, wing_h, wing_rh, bays=5, storeys=1, has_door=True, chimneys=True, pediment=False, posters_out=objs)

        _add_canopy(b, pal, smat, style, max(-1.5, ps0 + 1.0), ps1 - 1.2, pn0 + 0.25, hn0, plat_z, z_eave=3.35)

        sc_mid = 0.5 * (w_mid[0] + w_mid[1])
        nc_mid = 0.5 * (hn0 + hn1) + 0.4
        if style == 'V':
            # Slender Victorian brick & stone belfry + round clocks + steep slate spire fitting y_top ~ 46
            _add_clock_tower(b, pal, smat, 'V', sc_mid, nc_mid, plat_z + mid_h - 0.4, 12.1, 16.0, width=2.70, clock_faces=True, objs_out=objs)
        elif style == 'C':
            _add_clock_tower(b, pal, smat, 'C', sc_mid, nc_mid, plat_z + mid_h - 0.2, 9.2, 11.4, width=2.50, clock_faces=True, objs_out=objs)
        elif style == 'M':
            _add_clock_tower(b, pal, smat, 'M', sc_mid, nc_mid, plat_z + mid_h - 0.4, 10.7, 12.9, width=2.95, clock_faces=False, objs_out=objs)
        elif style == 'K':
            b.add_box(sc_mid - 4.0, sc_mid + 4.0, nc_mid - 2.6, nc_mid + 2.6, plat_z + mid_h + 0.6, plat_z + mid_h + 2.2, smat["wall"])
            for i in range(5):
                xs = sc_mid - 3.2 + i * 1.6
                b.add_window(xs, nc_mid - 2.6, plat_z + mid_h + 0.9, 0.95, 1.0, '-n', smat["trim"], pal["glass"], mat_curtain=pal["curtain"], panes=(2, 2))
            b.add_hipped_roof(sc_mid - 4.2, sc_mid + 4.2, nc_mid - 2.8, nc_mid + 2.8, plat_z + mid_h + 2.2, 1.75, smat["roof"], smat["ridge"], smat["trim"], overhang=0.95)
            for rx in (sc_mid - 2.0, sc_mid + 2.0):
                b.add_box_center(rx, nc_mid, plat_z + mid_h + 4.15, 0.42, 0.42, 0.48, smat["ridge"])
        else:
            b.add_box(sc_mid - 1.1, sc_mid + 1.1, nc_mid - 1.1, nc_mid + 1.1, plat_z + mid_h + 1.2, plat_z + mid_h + 2.1, smat["wall"])
            b.add_hipped_roof(sc_mid - 1.2, sc_mid + 1.2, nc_mid - 1.2, nc_mid + 1.2, plat_z + mid_h + 2.1, 0.9, smat["roof"], smat["ridge"], smat["trim"], overhang=0.3)

        sg = sign_mat(f"sign_{name}", "CENTRAL STATION", bg=smat["sign_bg"], fg=smat["sign_fg"], size=(640, 128))
        objs.append(b.add_sign_panel(sc_mid, pn0 + 0.25, 3.42, 3.8, 0.56, '-n', sg, smat["trim"], thickness=0.05))
        objs.append(add_ground_skirt(scene, ps0 - 1.0, ps1 + 2.6, pn0 - 0.8, hn1 + 1.8, pal["gravel"], z=0.012, feather=1.2, name=name + "_Skirt"))

    objs.append(b.build())
    return objs
