"""Build track (oil-stained ballast, rusty webs, edge grass tufts), road, telegraph, and telephone layers."""

import math
import random
import bpy
import bmesh

from scene_core import (
    TRACK1_N, TRACK2_N, TRACK_GAUGE,
    SceneBuilder, add_ground_skirt, snz_to_world,
)


def _add_ballast_bed(scene, name, s0, s1, n_center, half_w, crown_h, mat):
    """3D trapezoidal crushed-gravel ballast bed with smoothly feathered alpha edges."""
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    vcol = bm.verts.layers.float_color.new("EdgeMask")
    uv_layer = bm.loops.layers.uv.new("UVMap")

    profile = [
        (-1.00, 0.002, 0.00),
        (-0.82, 0.032, 0.52),
        (-0.62, crown_h, 0.96),
        ( 0.00, crown_h + 0.01, 1.00),
        ( 0.62, crown_h, 0.96),
        ( 0.82, 0.032, 0.52),
        ( 1.00, 0.002, 0.00),
    ]
    n_steps = max(44, int((s1 - s0) / 1.5))
    rng = random.Random(name)

    rows = []
    for i in range(n_steps + 1):
        s = s0 + (s1 - s0) * (i / n_steps)
        row = []
        for frac, zh, mask in profile:
            jitter = rng.uniform(-0.05, 0.05) if 0 < abs(frac) < 1.0 else 0.0
            n = n_center + (frac * half_w) + jitter
            v = bm.verts.new(snz_to_world(s, n, zh))
            v[vcol] = (mask, mask, mask, 1.0)
            row.append((v, s, n))
        rows.append(row)

    for i in range(n_steps):
        for j in range(len(profile) - 1):
            v00, s00, n00 = rows[i][j]
            v10, s10, n10 = rows[i + 1][j]
            v11, s11, n11 = rows[i + 1][j + 1]
            v01, s01, n01 = rows[i][j + 1]
            f = bm.faces.new((v00, v10, v11, v01))
            f.smooth = True
            for loop, (ss, nn) in zip(f.loops, ((s00, n00), (s10, n10), (s11, n11), (s01, n01))):
                loop[uv_layer].uv = (ss, nn)

    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    obj.data.materials.append(mat)
    obj.visible_shadow = False
    return obj


def _build_single_track(scene, pal, name, n_center, ballast_key, s0=-4.0, s1=115.0, seed=10):
    objs = []
    objs.append(_add_ballast_bed(scene, name + "_Ballast", s0, s1, n_center, half_w=1.46, crown_h=0.09, mat=pal[ballast_key]))

    b = SceneBuilder(name + "_Rails", scene)
    rng = random.Random(seed)
    half_g = TRACK_GAUGE * 0.5

    # Weathered timber sleepers + cast-iron chairs & spikes every 0.62 m
    pitch = 0.62
    s = s0
    tuft_idx = 0
    while s <= s1:
        sl_len = 2.42 + rng.uniform(-0.04, 0.04)
        sl_w = 0.21 + rng.uniform(-0.01, 0.01)
        sl_z = 0.06
        sl_h = 0.115
        off_n = rng.uniform(-0.025, 0.025)
        b.add_box(
            s - sl_w * 0.5, s + sl_w * 0.5,
            n_center + off_n - sl_len * 0.5, n_center + off_n + sl_len * 0.5,
            sl_z, sl_z + sl_h,
            pal["wood_sleeper"],
        )
        for side in (-1.0, 1.0):
            rn = n_center + side * half_g
            b.add_box(s - 0.11, s + 0.11, rn - 0.125, rn + 0.125, sl_z + sl_h, sl_z + sl_h + 0.024, pal["iron_rust"])

        # Sparse organic grass/weed tufts blending along the outer ballast toes
        if s > 2.0 and s < 75.0 and rng.random() < 0.30:
            side = rng.choice((-1.0, 1.0))
            tn = n_center + side * rng.uniform(1.18, 1.48)
            b.add_grass_tuft(s + rng.uniform(-0.2, 0.2), tn, 0.015, pal["grass_tuft"], scale=rng.uniform(0.75, 1.25), seed=seed * 100 + tuft_idx)
            tuft_idx += 1
        s += pitch

    # Continuous Vignoles steel rails: heavily rusted foot & web, gleaming steel top head
    rail_base_z = 0.195
    for side in (-1.0, 1.0):
        rn = n_center + side * half_g
        b.add_box(s0, s1, rn - 0.060, rn + 0.060, rail_base_z, rail_base_z + 0.024, pal["iron_rust"])
        b.add_box(s0, s1, rn - 0.018, rn + 0.018, rail_base_z + 0.024, rail_base_z + 0.095, pal["iron_rust"])
        # Side rusty shoulder of railhead + gleaming bright steel running surface
        b.add_box(s0, s1, rn - 0.038, rn + 0.038, rail_base_z + 0.095, rail_base_z + 0.118, pal["iron_rust"])
        b.add_box(s0, s1, rn - 0.035, rn + 0.035, rail_base_z + 0.118, rail_base_z + 0.140, pal["rail_steel"])
        js = s0 + 4.0
        while js < s1 - 2.0:
            b.add_box(js - 0.28, js + 0.28, rn - 0.036, rn + 0.036, rail_base_z + 0.028, rail_base_z + 0.092, pal["iron_rust"])
            js += 12.0

    objs.append(b.build())
    return objs


def build_sdvtrak1(scene, pal):
    return _build_single_track(scene, pal, "sdvtrak1", TRACK1_N, "ballast1", s0=-4.0, s1=115.0, seed=101)


def build_sdvtrak2(scene, pal):
    return _build_single_track(scene, pal, "sdvtrak2", TRACK2_N, "ballast2", s0=-4.0, s1=115.0, seed=202)


def _add_rutted_road(scene, pal, name, s0, s1, n0, n1, mat_road, mat_verge, seed=1):
    """Unpaved dusty country road with wagon ruts, feathered shoulders, and edge weed tufts."""
    objs = []
    objs.append(add_ground_skirt(scene, s0, s1, n0 - 0.65, n1 + 0.65, mat_verge, z=0.010, feather=1.1, name=name + "_Verge", alpha_scale=0.62))

    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    vcol = bm.verts.layers.float_color.new("EdgeMask")
    uv_layer = bm.loops.layers.uv.new("UVMap")

    ns = max(24, int((s1 - s0) / 1.8))
    nn = 14
    rng = random.Random(name)
    grid = []
    for j in range(nn + 1):
        ty = j / nn
        n = n0 + (n1 - n0) * ty
        rut = -0.028 * (math.exp(-((ty - 0.30) / 0.08) ** 2) + math.exp(-((ty - 0.70) / 0.08) ** 2))
        crown = 0.032 * math.sin(ty * math.pi)
        edge_y = min(1.0, min(ty, 1.0 - ty) * 4.5)
        edge_y = edge_y * edge_y * (3.0 - 2.0 * edge_y)
        row = []
        for i in range(ns + 1):
            tx = i / ns
            s = s0 + (s1 - s0) * tx
            edge_x = min(1.0, min(tx, 1.0 - tx) * 8.0)
            edge_x = edge_x * edge_x * (3.0 - 2.0 * edge_x)
            mask = edge_x * edge_y * 0.92
            z = max(0.004, 0.028 + crown + rut + rng.uniform(-0.004, 0.004)) * (0.2 + 0.8 * mask)
            v = bm.verts.new(snz_to_world(s, n, z))
            v[vcol] = (mask, mask, mask, 1.0)
            row.append((v, s, n))
        grid.append(row)

    for j in range(nn):
        for i in range(ns):
            v00, s00, n00 = grid[j][i]
            v10, s10, n10 = grid[j][i + 1]
            v11, s11, n11 = grid[j + 1][i + 1]
            v01, s01, n01 = grid[j + 1][i]
            f = bm.faces.new((v00, v10, v11, v01))
            f.smooth = True
            for loop, (ss, nn_) in zip(f.loops, ((s00, n00), (s10, n10), (s11, n11), (s01, n01))):
                loop[uv_layer].uv = (ss, nn_)

    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    obj.data.materials.append(mat_road)
    obj.visible_shadow = False
    objs.append(obj)

    # Subtle verge weed tufts along road shoulders
    b = SceneBuilder(name + "_Tufts", scene)
    for k in range(18):
        ts = rng.uniform(max(0.0, s0 + 2.0), s1 - 2.0)
        tn = n0 + rng.uniform(-0.35, 0.35) if k % 2 == 0 else n1 + rng.uniform(-0.35, 0.35)
        b.add_grass_tuft(ts, tn, 0.01, pal["grass_tuft"], scale=rng.uniform(0.7, 1.15), seed=seed * 50 + k)
    objs.append(b.build())
    return objs


def build_sdvroad_(scene, pal):
    # Foreground unpaved road [638,370,386,199]
    return _add_rutted_road(scene, pal, "sdvroad_", s0=14.0, s1=56.0, n0=6.6, n1=10.5, mat_road=pal["road_dirt"], mat_verge=pal["earth"], seed=11)


def build_sdvroadb(scene, pal):
    # Left-side unpaved road in front of the hotels [0,294,266,127]
    return _add_rutted_road(scene, pal, "sdvroadb", s0=-6.0, s1=16.5, n0=40.0, n1=48.2, mat_road=pal["road_dirt"], mat_verge=pal["earth"], seed=22)


def _build_pole_line(scene, pal, name, n_line, crossarms=1, s_positions=None, pole_h=4.10):
    objs = []
    b = SceneBuilder(name, scene)
    if s_positions is None:
        s_positions = [11.0, 19.5, 28.0, 36.5]

    arm_z_list = [pole_h - 0.28 - i * 0.36 for i in range(crossarms)]
    arm_w = 1.05 if crossarms == 1 else 1.25
    ins_offs = [-0.42, 0.42] if crossarms == 1 else [-0.52, -0.20, 0.20, 0.52]

    for sp in s_positions:
        b.add_cylinder(sp, n_line, 0.0, pole_h, 0.135, 0.085, segs=10, mat=pal["wood_sleeper"])
        b.add_cone(sp, n_line, pole_h, pole_h + 0.10, 0.09, segs=10, mat=pal["iron_dark"])
        b.add_cylinder(sp, n_line, 0.0, 0.26, 0.16, 0.14, segs=10, mat=pal["iron_rust"])
        for az in arm_z_list:
            b.add_box(sp - 0.055, sp + 0.055, n_line - arm_w * 0.5, n_line + arm_w * 0.5, az - 0.055, az + 0.055, pal["wood_oak"])
            for side in (-1, 1):
                b.add_beam((sp, n_line, az - 0.34), (sp, n_line + side * arm_w * 0.34, az - 0.04), 0.025, pal["iron_dark"])
            for ioff in ins_offs:
                b.add_cylinder(sp, n_line + ioff, az + 0.05, az + 0.14, 0.022, 0.022, segs=6, mat=pal["wood_oak"])
                b.add_cylinder(sp, n_line + ioff, az + 0.11, az + 0.20, 0.042, 0.032, segs=8, mat=pal["stone_cream"])
        b.add_grass_tuft(sp - 0.18, n_line - 0.15, 0.01, pal["grass_tuft"], scale=0.85, seed=int(sp * 10))

    wire_s = [s_positions[0] - 4.0] + list(s_positions) + [s_positions[-1] + 8.0]
    for az in arm_z_list:
        for ioff in ins_offs:
            wn = n_line + ioff
            wz = az + 0.16
            for idx in range(len(wire_s) - 1):
                sa, sb = wire_s[idx], wire_s[idx + 1]
                segs = 8
                sag = 0.18
                for k in range(segs):
                    t0, t1 = k / segs, (k + 1) / segs
                    p0 = (sa + (sb - sa) * t0, wn, wz - sag * 4.0 * t0 * (1.0 - t0))
                    p1 = (sa + (sb - sa) * t1, wn, wz - sag * 4.0 * t1 * (1.0 - t1))
                    b.add_cyl_axis(p0, p1, 0.013, 0.013, segs=5, mat=pal["iron_dark"], caps=False)

    objs.append(b.build())
    for sp in s_positions[1:]:
        objs.append(add_ground_skirt(scene, sp - 0.65, sp + 0.65, n_line - 0.65, n_line + 0.65, pal["earth"], z=0.008, feather=0.5, name=f"{name}_Base_{int(sp)}", alpha_scale=0.62))
    return objs


def build_sdvgraph(scene, pal):
    return _build_pole_line(scene, pal, "sdvgraph", n_line=7.2, crossarms=1, s_positions=[10.8, 19.2, 27.6, 36.0], pole_h=3.95)


def build_sdvphone(scene, pal):
    return _build_pole_line(scene, pal, "sdvphone", n_line=7.0, crossarms=3, s_positions=[11.2, 19.6, 28.0, 36.4], pole_h=3.95)
