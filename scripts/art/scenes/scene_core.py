"""Shared camera, coordinate system, lighting, ground dressing, and metric-UV geometry builder."""

import math
import os
import random
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector

# Scene coordinate system (1024x569 logical, rendered at 2048x1138)
SCENE_W = 1024
SCENE_H = 569
RENDER_SCALE = 2
RENDER_W = SCENE_W * RENDER_SCALE
RENDER_H = SCENE_H * RENDER_SCALE

CAM_Z = 11.0
CAM_PITCH_DEG = 8.6
CAM_FOCAL_PX = 804.0
SENSOR_WIDTH_MM = 36.0
CAM_LENS_MM = SENSOR_WIDTH_MM * (CAM_FOCAL_PX / SCENE_W)  # 28.265625 mm

# Main railway axis: 46 degrees to the right of viewing direction (+Y)
AXIS_DEG = 46.0
_ANG = math.radians(AXIS_DEG)
ES = Vector((math.sin(_ANG), math.cos(_ANG), 0.0))    # along track (bottom-left -> far-right)
EN = Vector((-math.cos(_ANG), math.sin(_ANG), 0.0))   # perpendicular toward far/left (station side)
EZ = Vector((0.0, 0.0, 1.0))                          # up

# Track centerlines in n (meters)
TRACK1_N = 22.55   # Main (far) track
TRACK2_N = 19.75   # Second (near) track
TRACK_GAUGE = 1.435

# Crisp sunny afternoon cross-light from upper-front-left:
# SUN_TO_DIR = normalize(0.68*(-EN) + 0.40*(-ES) + 0.62*EZ)
# Front track/street facades (-EN) receive ~0.68 direct sun; left ends (-ES) receive ~0.40 (~1.7:1 contrast),
# so eaves, canopies, sills, awnings, and posts cast crisp shadows down and across the sunlit fronts.
SUN_TO_DIR = ((-EN * 0.68) + (-ES * 0.40) + (EZ * 0.62)).normalized()
SUN_FROM_DIR = -SUN_TO_DIR

# Paths (set RRT2_ART_WORK_DIR to override the local generated-art workspace)
REPO_ROOT = Path(__file__).resolve().parents[3]
SCENES_DIR = Path(__file__).resolve().parent
OUT_DIR = SCENES_DIR / "out"
SCRATCH_ROOT = Path(os.environ.get("RRT2_ART_WORK_DIR", str(Path(__file__).resolve().parents[3] / ".art-work")))
SCRATCH_SCENES = SCRATCH_ROOT / "scenes"
RAW_DIR = SCRATCH_SCENES / "raw"
SIGNS_DIR = SCRATCH_SCENES / "signs"
MAIN_REF_ROOT = REPO_ROOT
BACKGROUNDS_DIR = MAIN_REF_ROOT / "assets" / "art" / "scenes"


def snz_to_world(s, n, z=0.0):
    """Convert station-aligned (s, n, z) meters to Blender world (X, Y, Z)."""
    return Vector((
        s * ES.x + n * EN.x,
        s * ES.y + n * EN.y,
        z,
    ))


def proj_world(pt):
    """Project a Blender world point (X, Y, Z) to logical scene px (sx, sy), or None if behind."""
    p = math.radians(CAM_PITCH_DEG)
    cp, sp = math.cos(p), math.sin(p)
    dx, dy, dz = pt[0], pt[1], pt[2] - CAM_Z
    xc = dx
    yc = dy * sp + dz * cp
    zc = dy * cp - dz * sp
    if zc <= 0.2:
        return None
    sx = SCENE_W * 0.5 + CAM_FOCAL_PX * (xc / zc)
    sy = SCENE_H * 0.5 - CAM_FOCAL_PX * (yc / zc)
    return (sx, sy)


def proj_snz(s, n, z=0.0):
    return proj_world(snz_to_world(s, n, z))


def reset_scene(samples=48, threads=4, res_scale=1.0):
    """Create a clean Cycles scene with exact shared camera and sunlit photographic lighting."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.render.threads_mode = 'FIXED'
    scene.render.threads = max(1, int(threads))
    scene.cycles.samples = int(samples)
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.022
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 3
    scene.cycles.transparent_max_bounces = 6
    scene.cycles.sample_clamp_direct = 10.0
    scene.cycles.sample_clamp_indirect = 4.0

    scene.render.resolution_x = max(64, int(round(RENDER_W * res_scale)))
    scene.render.resolution_y = max(64, int(round(RENDER_H * res_scale)))
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.image_settings.color_depth = '8'
    scene.render.image_settings.compression = 15

    # Photographic contrast & warm afternoon exposure matching the landscapes
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Punchy'
    except Exception:
        try:
            scene.view_settings.look = 'None'
        except Exception:
            pass
    scene.view_settings.exposure = -0.22
    scene.view_settings.gamma = 1.0

    # Camera
    cam_data = bpy.data.cameras.new('SceneCam')
    cam_data.type = 'PERSP'
    cam_data.sensor_fit = 'HORIZONTAL'
    cam_data.sensor_width = SENSOR_WIDTH_MM
    cam_data.lens = CAM_LENS_MM
    cam_data.clip_start = 0.2
    cam_data.clip_end = 600.0
    cam_obj = bpy.data.objects.new('SceneCam', cam_data)
    scene.collection.objects.link(cam_obj)
    cam_obj.location = (0.0, 0.0, CAM_Z)
    cam_obj.rotation_euler = (math.radians(90.0 - CAM_PITCH_DEG), 0.0, 0.0)
    scene.camera = cam_obj

    # World: restrained cool blue sky fill so canopy/eave undersides stay deep, cool-shadowed & readable
    world = bpy.data.worlds.new('DaylightWorld')
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    w_out = nt.nodes.new('ShaderNodeOutputWorld')
    w_bg = nt.nodes.new('ShaderNodeBackground')
    w_bg.inputs['Strength'].default_value = 0.25
    sky = nt.nodes.new('ShaderNodeTexSky')
    sky.sky_type = 'NISHITA'
    sky.sun_disc = False
    sky.sun_elevation = math.asin(SUN_TO_DIR.z)
    sky.sun_rotation = math.atan2(SUN_TO_DIR.x, SUN_TO_DIR.y)
    sky.altitude = 120.0
    sky.air_density = 1.08
    sky.dust_density = 0.65
    sky.ozone_density = 1.45

    geom = nt.nodes.new('ShaderNodeNewGeometry')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(geom.outputs['Incoming'], sep.inputs['Vector'])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = -0.05
    mr.inputs['From Max'].default_value = 0.18
    mr.inputs['To Min'].default_value = 0.0
    mr.inputs['To Max'].default_value = 1.0
    nt.links.new(sep.outputs['Z'], mr.inputs['Value'])

    mix_sky = nt.nodes.new('ShaderNodeMix')
    mix_sky.data_type = 'RGBA'
    mix_sky.inputs[7].default_value = (0.20, 0.18, 0.14, 1.0)
    nt.links.new(mr.outputs['Result'], mix_sky.inputs[0])
    nt.links.new(sky.outputs['Color'], mix_sky.inputs[6])
    nt.links.new(mix_sky.outputs[2], w_bg.inputs['Color'])
    nt.links.new(w_bg.outputs['Background'], w_out.inputs['Surface'])

    # Crisp warm afternoon sun (~0.8 deg disc) throwing distinct shadows down and across sunlit fronts
    sun_data = bpy.data.lights.new('SunKey', type='SUN')
    sun_data.energy = 7.4
    sun_data.color = (1.0, 0.94, 0.84)
    sun_data.angle = math.radians(0.8)
    sun_obj = bpy.data.objects.new('SunKey', sun_data)
    scene.collection.objects.link(sun_obj)
    sun_obj.location = (0.0, 0.0, 40.0)
    sun_obj.rotation_euler = SUN_FROM_DIR.to_track_quat('-Z', 'Y').to_euler()

    return scene


def add_fitted_shadow_catcher(scene, objs, pad_s=5.2, pad_n=5.0, ribbon_half_n=None, ribbon_n=None):
    """Feathered station-aligned shadow catcher: smoothly fades to 100% transparent well inside render border."""
    sun_rx = SUN_FROM_DIR.x / abs(SUN_FROM_DIR.z)
    sun_ry = SUN_FROM_DIR.y / abs(SUN_FROM_DIR.z)

    if ribbon_half_n is not None and ribbon_n is not None:
        s0, s1 = -6.0, 118.0
        n0, n1 = ribbon_n - (ribbon_half_n + 1.2), ribbon_n + (ribbon_half_n + 1.2)
        feather_s, feather_n = 1.0, 1.35
        nx, ny = 24, 10
    else:
        ss, ns = [], []
        for obj in objs:
            if obj.type != 'MESH' or obj.is_shadow_catcher:
                continue
            mw = obj.matrix_world
            verts = obj.data.vertices
            step = max(1, len(verts) // 1000)
            for i in range(0, len(verts), step):
                w = mw @ verts[i].co
                pts = [w]
                if w.z > 0.05:
                    pts.append(Vector((w.x + w.z * sun_rx, w.y + w.z * sun_ry, 0.0)))
                for p in pts:
                    ss.append(p.x * ES.x + p.y * ES.y)
                    ns.append(p.x * EN.x + p.y * EN.y)
        if not ss:
            s0, s1, n0, n1 = -5.0, 110.0, 0.0, 95.0
        else:
            s0, s1 = min(ss) - pad_s, max(ss) + pad_s
            n0, n1 = min(ns) - pad_n, max(ns) + pad_n
        feather_s = max(1.8, min(3.4, (s1 - s0) * 0.22))
        feather_n = max(1.8, min(3.4, (n1 - n0) * 0.22))
        nx, ny = 14, 14

    mesh = bpy.data.meshes.new('ShadowGroundMesh')
    bm = bmesh.new()
    vcol = bm.verts.layers.float_color.new("CatcherMask")
    grid = []
    for j in range(ny + 1):
        n = n0 + (n1 - n0) * (j / ny)
        dn = min(n - n0, n1 - n)
        fn = min(1.0, dn / feather_n)
        fn = fn * fn * (3.0 - 2.0 * fn)
        row = []
        for i in range(nx + 1):
            s = s0 + (s1 - s0) * (i / nx)
            ds = min(s - s0, s1 - s)
            fs = min(1.0, ds / feather_s)
            fs = fs * fs * (3.0 - 2.0 * fs)
            mask = fs * fn
            v = bm.verts.new(snz_to_world(s, n, 0.0))
            v[vcol] = (mask, mask, mask, 1.0)
            row.append(v)
        grid.append(row)
    for j in range(ny):
        for i in range(nx):
            bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new('ShadowGround', mesh)
    scene.collection.objects.link(obj)
    obj.is_shadow_catcher = True

    mat = bpy.data.materials.new('ShadowCatcherMat')
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = (0.48, 0.46, 0.40, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.95
    transp = nt.nodes.new('ShaderNodeBsdfTransparent')
    mix = nt.nodes.new('ShaderNodeMixShader')
    attr = nt.nodes.new('ShaderNodeAttribute')
    attr.attribute_name = "CatcherMask"
    nt.links.new(attr.outputs['Fac'], mix.inputs['Fac'])
    nt.links.new(transp.outputs['BSDF'], mix.inputs[1])
    nt.links.new(bsdf.outputs['BSDF'], mix.inputs[2])
    nt.links.new(mix.outputs['Shader'], out.inputs['Surface'])
    obj.data.materials.append(mat)
    return obj


def set_render_border(scene, objs, margin_px=24, include_shadows=True):
    """Compute tight screen-space render border covering objects + their cast shadows."""
    xs, ys = [], []
    sun_ratio_x = SUN_FROM_DIR.x / abs(SUN_FROM_DIR.z)
    sun_ratio_y = SUN_FROM_DIR.y / abs(SUN_FROM_DIR.z)

    for obj in objs:
        if obj.type != 'MESH' or obj.is_shadow_catcher:
            continue
        mw = obj.matrix_world
        verts = obj.data.vertices
        step = max(1, len(verts) // 1500)
        for i in range(0, len(verts), step):
            w = mw @ verts[i].co
            pts = [w]
            if include_shadows and w.z > 0.05:
                pts.append(Vector((w.x + w.z * sun_ratio_x, w.y + w.z * sun_ratio_y, 0.0)))
            for p in pts:
                q = proj_world(p)
                if q is not None:
                    xs.append(q[0])
                    ys.append(q[1])

    if not xs:
        scene.render.use_border = False
        return

    min_x = max(0.0, min(xs) - margin_px)
    max_x = min(float(SCENE_W), max(xs) + margin_px)
    min_y = max(0.0, min(ys) - margin_px)
    max_y = min(float(SCENE_H), max(ys) + margin_px)

    if min_x >= max_x or min_y >= max_y:
        scene.render.use_border = False
        return

    scene.render.use_border = True
    scene.render.use_crop_to_border = False
    scene.render.border_min_x = min_x / SCENE_W
    scene.render.border_max_x = max_x / SCENE_W
    scene.render.border_min_y = 1.0 - (max_y / SCENE_H)
    scene.render.border_max_y = 1.0 - (min_y / SCENE_H)


def add_ground_skirt(
    scene,
    s0,
    s1,
    n0,
    n1,
    mat,
    z=0.008,
    feather=1.1,
    name="GroundSkirt",
    alpha_scale=0.86,
    seed=1,
):
    """Feathered transparent ground dressing patch (gravel, earth, cobble) around a structure."""
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()

    nx = max(6, int((s1 - s0) / 1.5))
    ny = max(6, int((n1 - n0) / 1.5))
    uv_layer = bm.loops.layers.uv.new("UVMap")
    vcol = bm.verts.layers.float_color.new("EdgeMask")

    grid = []
    for j in range(ny + 1):
        row = []
        n = n0 + (n1 - n0) * (j / ny)
        for i in range(nx + 1):
            s = s0 + (s1 - s0) * (i / nx)
            ds = min(s - s0, s1 - s)
            dn = min(n - n0, n1 - n)
            fx = min(1.0, ds / max(0.25, feather))
            fy = min(1.0, dn / max(0.25, feather))
            fx = fx * fx * (3.0 - 2.0 * fx)
            fy = fy * fy * (3.0 - 2.0 * fy)
            mask = fx * fy * alpha_scale
            dz = z * (0.25 + 0.75 * mask)
            v = bm.verts.new(snz_to_world(s, n, dz))
            v[vcol] = (mask, mask, mask, 1.0)
            row.append((v, s, n))
        grid.append(row)

    for j in range(ny):
        for i in range(nx):
            v00, s00, n00 = grid[j][i]
            v10, s10, n10 = grid[j][i + 1]
            v11, s11, n11 = grid[j + 1][i + 1]
            v01, s01, n01 = grid[j + 1][i]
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


class SceneBuilder:
    """Multi-material mesh builder in station-aligned (s, n, z) space with automatic true-meter UVs.

    Every polygon automatically gets metric planar UVs:
      - U runs horizontally along the wall/eave in exact meters
      - V runs vertically up walls OR straight up roof slopes from eave to ridge in exact meters
    This guarantees zero stretched bricks or stretched hip-end roof slates on ANY orientation!
    """

    def __init__(self, name, scene):
        self.name = name
        self.scene = scene
        self._mats = []
        self._mat_idx = {}
        self.verts = []      # Blender world Vectors
        self.snz_pts = []    # Original (s, n, z) tuples for clean metric UV projection
        self.faces = []
        self.face_mats = []
        self.face_smooth = []

    def _get_mat_index(self, mat):
        key = mat.name
        if key not in self._mat_idx:
            self._mat_idx[key] = len(self._mats)
            self._mats.append(mat)
        return self._mat_idx[key]

    def add_poly(self, pts_snz, faces, mat, smooth=False):
        mi = self._get_mat_index(mat)
        base = len(self.verts)
        for p in pts_snz:
            self.snz_pts.append((float(p[0]), float(p[1]), float(p[2])))
            self.verts.append(snz_to_world(p[0], p[1], p[2]))
        for f in faces:
            self.faces.append(tuple(base + i for i in f))
            self.face_mats.append(mi)
            self.face_smooth.append(smooth)

    def add_box(self, s0, s1, n0, n1, z0, z1, mat):
        if s1 < s0:
            s0, s1 = s1, s0
        if n1 < n0:
            n0, n1 = n1, n0
        if z1 < z0:
            z0, z1 = z1, z0
        pts = [
            (s0, n0, z0), (s1, n0, z0), (s1, n1, z0), (s0, n1, z0),
            (s0, n0, z1), (s1, n0, z1), (s1, n1, z1), (s0, n1, z1),
        ]
        faces = [
            (3, 2, 1, 0),
            (4, 5, 6, 7),
            (0, 1, 5, 4),
            (1, 2, 6, 5),
            (2, 3, 7, 6),
            (3, 0, 4, 7),
        ]
        self.add_poly(pts, faces, mat, smooth=False)

    def add_box_center(self, sc, nc, zc, ws, wn, hz, mat):
        self.add_box(
            sc - ws * 0.5, sc + ws * 0.5,
            nc - wn * 0.5, nc + wn * 0.5,
            zc - hz * 0.5, zc + hz * 0.5,
            mat,
        )

    def add_beam(self, p0, p1, width, mat, depth=None):
        a = Vector(p0)
        b = Vector(p1)
        d = b - a
        if d.length < 1e-6:
            return
        axis = d.normalized()
        ref = Vector((0, 0, 1)) if abs(axis.z) < 0.98 else Vector((0, 1, 0))
        u = axis.cross(ref).normalized()
        v = axis.cross(u).normalized()
        hw = width * 0.5
        hd = (depth if depth is not None else width) * 0.5
        pts = []
        for p in (a, b):
            for iu, iv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                q = p + u * (iu * hw) + v * (iv * hd)
                pts.append((q.x, q.y, q.z))
        faces = [
            (3, 2, 1, 0), (4, 5, 6, 7),
            (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
        ]
        self.add_poly(pts, faces, mat, smooth=False)

    def add_cylinder(self, sc, nc, z0, z1, r0, r1=None, segs=20, mat=None, cap_bot=True, cap_top=True, smooth=True):
        if r1 is None:
            r1 = r0
        pts = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            pts.append((sc + r0 * math.cos(a), nc + r0 * math.sin(a), z0))
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            pts.append((sc + r1 * math.cos(a), nc + r1 * math.sin(a), z1))
        faces = [(k, (k + 1) % segs, segs + (k + 1) % segs, segs + k) for k in range(segs)]
        self.add_poly(pts, faces, mat, smooth=smooth)
        if cap_bot and r0 > 1e-5:
            self.add_poly(pts[:segs], [tuple(range(segs - 1, -1, -1))], mat, smooth=False)
        if cap_top and r1 > 1e-5:
            self.add_poly(pts[segs:], [tuple(range(segs))], mat, smooth=False)

    def add_cone(self, sc, nc, z0, z1, r0, segs=20, mat=None, cap_bot=True, smooth=True):
        pts = [(sc + r0 * math.cos(2.0 * math.pi * k / segs), nc + r0 * math.sin(2.0 * math.pi * k / segs), z0) for k in range(segs)]
        pts.append((sc, nc, z1))
        faces = [(k, (k + 1) % segs, segs) for k in range(segs)]
        self.add_poly(pts, faces, mat, smooth=smooth)
        if cap_bot:
            self.add_poly(pts[:segs], [tuple(range(segs - 1, -1, -1))], mat, smooth=False)

    def add_cyl_axis(self, p0, p1, r0, r1=None, segs=14, mat=None, caps=True, smooth=True):
        if r1 is None:
            r1 = r0
        a = Vector(p0)
        b = Vector(p1)
        d = b - a
        if d.length < 1e-6:
            return
        axis = d.normalized()
        ref = Vector((0, 0, 1)) if abs(axis.z) < 0.98 else Vector((0, 1, 0))
        u = axis.cross(ref).normalized()
        v = axis.cross(u).normalized()
        pts = []
        for k in range(segs):
            ang = 2.0 * math.pi * k / segs
            q = a + (u * math.cos(ang) + v * math.sin(ang)) * r0
            pts.append((q.x, q.y, q.z))
        for k in range(segs):
            ang = 2.0 * math.pi * k / segs
            q = b + (u * math.cos(ang) + v * math.sin(ang)) * r1
            pts.append((q.x, q.y, q.z))
        faces = [(k, (k + 1) % segs, segs + (k + 1) % segs, segs + k) for k in range(segs)]
        self.add_poly(pts, faces, mat, smooth=smooth)
        if caps:
            if r0 > 1e-5:
                self.add_poly(pts[:segs], [tuple(range(segs - 1, -1, -1))], mat, smooth=False)
            if r1 > 1e-5:
                self.add_poly(pts[segs:], [tuple(range(segs))], mat, smooth=False)

    def add_hipped_roof(self, s0, s1, n0, n1, z0, h, mat_roof, mat_ridge=None, mat_trim=None, mat_gutter=None, overhang=0.35, finials=False):
        """Hipped roof with eaves fascia, gutters, hip ridges, ridge cap, and optional finials."""
        rs0, rs1 = s0 - overhang, s1 + overhang
        rn0, rn1 = n0 - overhang, n1 + overhang
        ws = rs1 - rs0
        wn = rn1 - rn0
        nm = 0.5 * (rn0 + rn1)
        sm = 0.5 * (rs0 + rs1)

        if mat_trim is not None:
            self.add_box(rs0, rs1, rn0, rn1, z0 - 0.14, z0 + 0.04, mat_trim)
        if mat_gutter is not None:
            # Half-round eave gutters along front (-n) and left (-s) eaves
            self.add_box(rs0 - 0.06, rs1 + 0.06, rn0 - 0.11, rn0 + 0.01, z0 - 0.12, z0 - 0.01, mat_gutter)
            self.add_box(rs0 - 0.11, rs0 + 0.01, rn0 - 0.06, rn1 + 0.06, z0 - 0.12, z0 - 0.01, mat_gutter)

        if ws >= wn:
            inset = min(wn * 0.48, ws * 0.45)
            r0 = (rs0 + inset, nm, z0 + h)
            r1 = (rs1 - inset, nm, z0 + h)
        else:
            inset = min(ws * 0.48, wn * 0.45)
            r0 = (sm, rn0 + inset, z0 + h)
            r1 = (sm, rn1 - inset, z0 + h)

        c00 = (rs0, rn0, z0)
        c10 = (rs1, rn0, z0)
        c11 = (rs1, rn1, z0)
        c01 = (rs0, rn1, z0)

        if ws >= wn:
            pts = [c00, c10, c11, c01, r0, r1]
            faces = [(0, 1, 5, 4), (2, 3, 4, 5), (3, 0, 4), (1, 2, 5), (3, 2, 1, 0)]
        else:
            pts = [c00, c10, c11, c01, r0, r1]
            faces = [(0, 1, 4), (2, 3, 5), (3, 0, 4, 5), (1, 2, 5, 4), (3, 2, 1, 0)]
        self.add_poly(pts, faces, mat_roof, smooth=False)

        if mat_ridge is not None:
            self.add_beam(r0, r1, 0.20, mat_ridge, 0.18)
            pairs = ((c00, r0), (c01, r0), (c10, r1), (c11, r1)) if ws >= wn else ((c00, r0), (c10, r0), (c01, r1), (c11, r1))
            for corner, rp in pairs:
                self.add_beam(corner, rp, 0.14, mat_ridge, 0.14)
            if finials:
                for rp in (r0, r1):
                    self.add_cylinder(rp[0], rp[1], rp[2], rp[2] + 0.55, 0.055, 0.015, segs=6, mat=mat_ridge)
                    self.add_cylinder(rp[0], rp[1], rp[2] + 0.18, rp[2] + 0.30, 0.09, 0.09, segs=6, mat=mat_ridge)

    def add_gabled_roof(self, s0, s1, n0, n1, z0, h, mat_roof, mat_gable, mat_ridge=None, mat_trim=None, overhang=0.35, ridge_along='s'):
        rs0, rs1 = s0 - overhang, s1 + overhang
        rn0, rn1 = n0 - overhang, n1 + overhang
        t = 0.14
        if ridge_along == 's':
            nm = 0.5 * (n0 + n1)
            self.add_poly([(s0, n0, z0), (s0, n1, z0), (s0, nm, z0 + h)], [(0, 2, 1)], mat_gable)
            self.add_poly([(s1, n0, z0), (s1, n1, z0), (s1, nm, z0 + h)], [(0, 1, 2)], mat_gable)
            for side in (-1, 1):
                ny = rn0 if side == -1 else rn1
                pts = [
                    (rs0, ny, z0), (rs1, ny, z0), (rs1, nm, z0 + h), (rs0, nm, z0 + h),
                    (rs0, ny, z0 + t), (rs1, ny, z0 + t), (rs1, nm, z0 + h + t), (rs0, nm, z0 + h + t),
                ]
                faces = [
                    (4, 5, 6, 7) if side == -1 else (7, 6, 5, 4),
                    (3, 2, 1, 0) if side == -1 else (0, 1, 2, 3),
                    (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
                ]
                self.add_poly(pts, faces, mat_roof)
            if mat_ridge is not None:
                self.add_beam((rs0, nm, z0 + h + t), (rs1, nm, z0 + h + t), 0.20, mat_ridge, 0.18)
            if mat_trim is not None:
                for sx in (rs0 + 0.05, rs1 - 0.05):
                    self.add_beam((sx, rn0, z0 + 0.05), (sx, nm, z0 + h + 0.08), 0.13, mat_trim, 0.20)
                    self.add_beam((sx, rn1, z0 + 0.05), (sx, nm, z0 + h + 0.08), 0.13, mat_trim, 0.20)
        else:
            sm = 0.5 * (s0 + s1)
            self.add_poly([(s0, n0, z0), (s1, n0, z0), (sm, n0, z0 + h)], [(0, 1, 2)], mat_gable)
            self.add_poly([(s0, n1, z0), (s1, n1, z0), (sm, n1, z0 + h)], [(0, 2, 1)], mat_gable)
            for side in (-1, 1):
                sx = rs0 if side == -1 else rs1
                pts = [
                    (sx, rn0, z0), (sx, rn1, z0), (sm, rn1, z0 + h), (sm, rn0, z0 + h),
                    (sx, rn0, z0 + t), (sx, rn1, z0 + t), (sm, rn1, z0 + h + t), (sm, rn0, z0 + h + t),
                ]
                faces = [
                    (4, 5, 6, 7) if side == -1 else (7, 6, 5, 4),
                    (3, 2, 1, 0) if side == -1 else (0, 1, 2, 3),
                    (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
                ]
                self.add_poly(pts, faces, mat_roof)
            if mat_ridge is not None:
                self.add_beam((sm, rn0, z0 + h + t), (sm, rn1, z0 + h + t), 0.20, mat_ridge, 0.18)
            if mat_trim is not None:
                for ny in (rn0 + 0.05, rn1 - 0.05):
                    self.add_beam((rs0, ny, z0 + 0.05), (sm, ny, z0 + h + 0.08), 0.13, mat_trim, 0.20)
                    self.add_beam((rs1, ny, z0 + 0.05), (sm, ny, z0 + h + 0.08), 0.13, mat_trim, 0.20)

    def add_downpipe(self, sc, nc, z0, z1, mat_iron):
        """Vertical rainwater downpipe with hopper head and wall collars."""
        self.add_cylinder(sc, nc, z0, z1 - 0.18, 0.055, 0.055, segs=8, mat=mat_iron)
        self.add_box_center(sc, nc, z1 - 0.10, 0.22, 0.22, 0.20, mat_iron)
        zz = z0 + 1.0
        while zz < z1 - 0.4:
            self.add_cylinder(sc, nc, zz - 0.03, zz + 0.03, 0.075, 0.075, segs=8, mat=mat_iron)
            zz += 1.6

    def add_window(self, sc, nc, z_bot, w, h, face, mat_frame, mat_glass, mat_sill=None, mat_lintel=None, mat_curtain=None, arched=False, panes=(2, 2)):
        """Deeply revealed window with dark backing, curtain hint, glass reflection, mullions, sill & lintel."""
        mat_sill = mat_sill or mat_frame
        mat_lintel = mat_lintel or mat_frame
        ft = 0.10
        rec = 0.14  # deep architectural reveal casting real shadow!

        def box_face(along_off, out_off, z0, z1, width, depth, mat):
            if face == '-n':
                self.add_box(sc + along_off - width * 0.5, sc + along_off + width * 0.5,
                             nc - out_off - depth, nc - out_off, z0, z1, mat)
            elif face == '+n':
                self.add_box(sc + along_off - width * 0.5, sc + along_off + width * 0.5,
                             nc + out_off, nc + out_off + depth, z0, z1, mat)
            elif face == '-s':
                self.add_box(sc - out_off - depth, sc - out_off,
                             nc + along_off - width * 0.5, nc + along_off + width * 0.5, z0, z1, mat)
            else:
                self.add_box(sc + out_off, sc + out_off + depth,
                             nc + along_off - width * 0.5, nc + along_off + width * 0.5, z0, z1, mat)

        # Recessed reflective glass plane
        box_face(0.0, 0.01, z_bot + 0.07, z_bot + h - 0.07, w - 0.14, 0.03, mat_glass)
        # Subtle interior curtain hint behind upper-side glass corners
        if mat_curtain is not None and w >= 0.85:
            for side in (-1, 1):
                box_face(side * (w * 0.30), 0.042, z_bot + h * 0.38, z_bot + h - 0.10, w * 0.19, 0.015, mat_curtain)

        # Deep proud reveal jambs (cast crisp shadow onto glass!)
        box_face(-w * 0.5 + ft * 0.5, 0.0, z_bot, z_bot + h, ft, rec + 0.04, mat_frame)
        box_face(w * 0.5 - ft * 0.5, 0.0, z_bot, z_bot + h, ft, rec + 0.04, mat_frame)
        # Projecting sill & drip-molded lintel
        box_face(0.0, 0.0, z_bot - 0.09, z_bot + 0.08, w + 0.24, rec + 0.14, mat_sill)
        if not arched:
            box_face(0.0, 0.0, z_bot + h - 0.05, z_bot + h + 0.18, w + 0.26, rec + 0.13, mat_lintel)
        else:
            rad = w * 0.5
            segs = 10
            for k in range(segs):
                am = math.pi * (k + 0.5) / segs
                box_face(rad * math.cos(am), 0.0,
                         z_bot + h + rad * math.sin(am) - 0.08,
                         z_bot + h + rad * math.sin(am) + 0.13,
                         (math.pi * rad / segs) * 1.18, rec + 0.13, mat_lintel)
                gh = rad * math.sin(am)
                if gh > 0.05:
                    box_face((rad - 0.10) * math.cos(am), 0.01,
                             z_bot + h - 0.04, z_bot + h + gh - 0.04,
                             (math.pi * rad / segs) * 1.05, 0.03, mat_glass)

        # Crisp wooden sash muntins recessed slightly inside outer reveal
        px, py = panes
        for ix in range(1, px):
            off = -w * 0.5 + w * (ix / px)
            box_face(off, 0.04, z_bot + 0.07, z_bot + h - 0.07, 0.045, 0.06, mat_frame)
        for iy in range(1, py):
            zz = z_bot + h * (iy / py)
            box_face(0.0, 0.04, zz - 0.028, zz + 0.028, w - 0.12, 0.06, mat_frame)

    def add_door(self, sc, nc, z_bot, w, h, face, mat_frame, mat_door, mat_glass, mat_brass, double=True, transom=True):
        """Detailed 2.1m+ paneled railway door with raised panels, transom light, and brass fittings."""
        ft = 0.12
        rec = 0.14
        door_h = h - (0.46 if transom else 0.0)

        def box_face(along_off, out_off, z0, z1, width, depth, mat):
            if face == '-n':
                self.add_box(sc + along_off - width * 0.5, sc + along_off + width * 0.5,
                             nc - out_off - depth, nc - out_off, z0, z1, mat)
            elif face == '+n':
                self.add_box(sc + along_off - width * 0.5, sc + along_off + width * 0.5,
                             nc + out_off, nc + out_off + depth, z0, z1, mat)
            elif face == '-s':
                self.add_box(sc - out_off - depth, sc - out_off,
                             nc + along_off - width * 0.5, nc + along_off + width * 0.5, z0, z1, mat)
            else:
                self.add_box(sc + out_off, sc + out_off + depth,
                             nc + along_off - width * 0.5, nc + along_off + width * 0.5, z0, z1, mat)

        box_face(0.0, 0.01, z_bot, z_bot + door_h, w - 0.14, 0.045, mat_door)
        if double:
            for side in (-1, 1):
                # Lower raised wooden panel & brass kickplate
                box_face(side * w * 0.22, 0.052, z_bot + 0.16, z_bot + door_h * 0.40, w * 0.28, 0.028, mat_frame)
                box_face(side * w * 0.22, 0.055, z_bot + 0.02, z_bot + 0.13, w * 0.34, 0.018, mat_brass)
                # Upper glazed window panel
                box_face(side * w * 0.22, 0.052, z_bot + door_h * 0.48, z_bot + door_h - 0.16, w * 0.30, 0.028, mat_glass)
                box_face(side * 0.08, 0.06, z_bot + 0.92, z_bot + 1.12, 0.04, 0.06, mat_brass)
            box_face(0.0, 0.05, z_bot, z_bot + door_h, 0.06, 0.05, mat_frame)
        else:
            box_face(0.0, 0.052, z_bot + 0.18, z_bot + door_h * 0.44, w * 0.54, 0.028, mat_frame)
            box_face(0.0, 0.052, z_bot + door_h * 0.52, z_bot + door_h - 0.16, w * 0.56, 0.028, mat_glass)
            box_face(w * 0.28, 0.06, z_bot + 0.95, z_bot + 1.08, 0.05, 0.06, mat_brass)

        if transom:
            box_face(0.0, 0.02, z_bot + door_h + 0.05, z_bot + h - 0.06, w - 0.16, 0.035, mat_glass)
            box_face(0.0, 0.04, z_bot + door_h - 0.03, z_bot + door_h + 0.06, w, rec + 0.06, mat_frame)
            box_face(0.0, 0.05, z_bot + door_h + 0.05, z_bot + h - 0.06, 0.045, 0.04, mat_frame)

        box_face(-w * 0.5 + ft * 0.5, 0.0, z_bot, z_bot + h, ft, rec + 0.05, mat_frame)
        box_face(w * 0.5 - ft * 0.5, 0.0, z_bot, z_bot + h, ft, rec + 0.05, mat_frame)
        box_face(0.0, 0.0, z_bot + h - 0.05, z_bot + h + 0.18, w + 0.28, rec + 0.14, mat_frame)
        box_face(0.0, 0.0, z_bot - 0.05, z_bot + 0.06, w + 0.22, rec + 0.16, mat_frame)

    def add_chimney(self, sc, nc, z0, z1, ws, wn, mat_brick, mat_cap, mat_pot=None):
        self.add_box_center(sc, nc, 0.5 * (z0 + z1), ws, wn, z1 - z0, mat_brick)
        self.add_box_center(sc, nc, z1 - 0.14, ws + 0.18, wn + 0.18, 0.16, mat_brick)
        self.add_box_center(sc, nc, z1 + 0.06, ws + 0.26, wn + 0.26, 0.14, mat_cap)
        if mat_pot is not None:
            npots = max(1, int(ws / 0.45))
            for i in range(npots):
                ps = sc + ((i + 0.5) / npots - 0.5) * (ws * 0.7)
                self.add_cylinder(ps, nc, z1 + 0.12, z1 + 0.50, 0.11, 0.095, segs=10, mat=mat_pot)
                self.add_cylinder(ps, nc, z1 + 0.46, z1 + 0.54, 0.125, 0.125, segs=10, mat=mat_pot)

    def add_shrub(self, sc, nc, z_base, radius_xy, height, mat_leaf, mat_leaf_alt=None, flower_mats=None, seed=1, density=26):
        """Organic irregular bush made of many small angled leafy cards & irregular blossom tufts."""
        rng = random.Random(seed)
        # Woody stems hidden inside base
        for k in range(density):
            ang = rng.uniform(0.0, 2.0 * math.pi)
            rad = radius_xy * (rng.uniform(0.15, 0.95) ** 0.7)
            zh = rng.uniform(0.12, 0.95) * height
            # Taper radius slightly near very top
            taper = 1.0 - 0.35 * (zh / max(0.1, height)) ** 2
            ls = sc + math.cos(ang) * rad * taper
            ln = nc + math.sin(ang) * rad * taper
            lz = z_base + zh

            # Angled irregular diamond leaf cluster card (2 crossed quads = leafy 3D silhouette!)
            lw = rng.uniform(0.11, 0.22) * max(0.7, radius_xy * 2.0)
            lh = lw * rng.uniform(0.75, 1.35)
            yaw = rng.uniform(0.0, math.pi)
            tilt = rng.uniform(-0.65, 0.65)
            cy, sy = math.cos(yaw), math.sin(yaw)
            ct, st = math.cos(tilt), math.sin(tilt)
            lm = mat_leaf if (mat_leaf_alt is None or k % 3 != 0) else mat_leaf_alt

            # Card 1
            dx1, dy1 = cy * lw * 0.5, sy * lw * 0.5
            dz1 = lh * 0.5 * ct
            nx1, ny1 = -sy * lh * 0.5 * st, cy * lh * 0.5 * st
            pts = [
                (ls - dx1, ln - dy1, lz),
                (ls + nx1, ln + ny1, lz - dz1),
                (ls + dx1, ln + dy1, lz),
                (ls - nx1, ln - ny1, lz + dz1),
            ]
            self.add_poly(pts, [(0, 1, 2, 3), (3, 2, 1, 0)], lm, smooth=False)

            # Scattered tiny irregular blossoms near outer upper surface
            if flower_mats and zh > height * 0.42 and k % 4 == 0:
                fm = flower_mats[k % len(flower_mats)]
                fw = lw * 0.45
                fpts = [
                    (ls - fw, ln, lz + 0.03),
                    (ls, ln - fw, lz + 0.06),
                    (ls + fw, ln, lz + 0.03),
                    (ls, ln + fw, lz + 0.06),
                ]
                self.add_poly(fpts, [(0, 1, 2, 3), (3, 2, 1, 0)], fm, smooth=False)

    def add_grass_tuft(self, sc, nc, z0, mat_grass, scale=1.0, seed=1):
        """Small organic grass/weed tuft of 6-9 angled blades for ballast & building edges."""
        rng = random.Random(seed)
        blades = rng.randint(6, 9)
        for k in range(blades):
            a = 2.0 * math.pi * k / blades + rng.uniform(-0.25, 0.25)
            h = rng.uniform(0.14, 0.30) * scale
            lean = rng.uniform(0.08, 0.22) * scale
            w = rng.uniform(0.025, 0.045) * scale
            ca, sa = math.cos(a), math.sin(a)
            pts = [
                (sc - sa * w, nc + ca * w, z0),
                (sc + sa * w, nc - ca * w, z0),
                (sc + ca * lean, nc + sa * lean, z0 + h),
            ]
            self.add_poly(pts, [(0, 1, 2), (2, 1, 0)], mat_grass, smooth=False)

    def add_sign_panel(self, sc, nc, zc, width, height, face, mat_sign, mat_frame, thickness=0.06):
        """UV-mapped rectangular signboard facing '-n', '+n', '-s', or '+s' with trim frame."""
        mesh = bpy.data.meshes.new(f"{self.name}_Sign_{len(self.verts)}")
        bm = bmesh.new()
        uv_layer = bm.loops.layers.uv.new("UVMap")
        hw, hh = width * 0.5, height * 0.5
        if face == '-n':
            corners = [
                snz_to_world(sc - hw, nc - thickness, zc - hh),
                snz_to_world(sc + hw, nc - thickness, zc - hh),
                snz_to_world(sc + hw, nc - thickness, zc + hh),
                snz_to_world(sc - hw, nc - thickness, zc + hh),
            ]
        elif face == '-s':
            corners = [
                snz_to_world(sc - thickness, nc + hw, zc - hh),
                snz_to_world(sc - thickness, nc - hw, zc - hh),
                snz_to_world(sc - thickness, nc - hw, zc + hh),
                snz_to_world(sc - thickness, nc + hw, zc + hh),
            ]
        else:
            corners = [
                snz_to_world(sc + hw, nc + thickness, zc - hh),
                snz_to_world(sc - hw, nc + thickness, zc - hh),
                snz_to_world(sc - hw, nc + thickness, zc + hh),
                snz_to_world(sc + hw, nc + thickness, zc + hh),
            ]
        vs = [bm.verts.new(c) for c in corners]
        f = bm.faces.new(vs)
        for loop, uv in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
            loop[uv_layer].uv = uv
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(mesh.name, mesh)
        self.scene.collection.objects.link(obj)
        obj.data.materials.append(mat_sign)

        if face == '-n':
            self.add_box(sc - hw - 0.06, sc + hw + 0.06, nc - thickness + 0.005, nc + 0.02, zc - hh - 0.06, zc + hh + 0.06, mat_frame)
        elif face == '-s':
            self.add_box(sc - thickness + 0.005, sc + 0.02, nc - hw - 0.06, nc + hw + 0.06, zc - hh - 0.06, zc + hh + 0.06, mat_frame)
        return obj

    def add_round_clock(self, sc, nc, zc, radius, face, mat_clock, mat_ring, mat_stone, segs=24):
        """True circular clock face set in a carved sandstone surround ring (NO white square!)."""
        # Carved circular stone ring + brass bezel
        mesh = bpy.data.meshes.new(f"{self.name}_Clock_{len(self.verts)}")
        bm = bmesh.new()
        uv_layer = bm.loops.layers.uv.new("UVMap")
        ring_out = 0.065
        verts_disc = []
        uvs_disc = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ca, sa = math.cos(a), math.sin(a)
            if face == '-n':
                p = snz_to_world(sc + radius * ca, nc - ring_out, zc + radius * sa)
            elif face == '-s':
                p = snz_to_world(sc - ring_out, nc - radius * ca, zc + radius * sa)
            else:
                p = snz_to_world(sc - radius * ca, nc + ring_out, zc + radius * sa)
            verts_disc.append(bm.verts.new(p))
            uvs_disc.append((0.5 + 0.46 * ca, 0.5 + 0.46 * sa))
        f = bm.faces.new(verts_disc)
        for loop, uv in zip(f.loops, uvs_disc):
            loop[uv_layer].uv = uv
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(mesh.name, mesh)
        self.scene.collection.objects.link(obj)
        obj.data.materials.append(mat_clock)

        # Circular sandstone molding ring & inner brass bezel around the round dial
        r_stone_out = radius * 1.24
        r_brass_out = radius * 1.07
        for k in range(segs):
            a0 = 2.0 * math.pi * k / segs
            a1 = 2.0 * math.pi * (k + 1) / segs
            am = 0.5 * (a0 + a1)
            seg_len = 2.0 * math.pi * radius / segs
            for rad, thick, depth, mat in (
                (0.5 * (radius + r_brass_out), r_brass_out - radius + 0.02, 0.09, mat_ring),
                (0.5 * (r_brass_out + r_stone_out), r_stone_out - r_brass_out + 0.03, 0.12, mat_stone),
            ):
                p0_u, p0_v = rad * math.cos(a0), rad * math.sin(a0)
                p1_u, p1_v = rad * math.cos(a1), rad * math.sin(a1)
                if face == '-n':
                    self.add_beam((sc + p0_u, nc - depth * 0.5, zc + p0_v), (sc + p1_u, nc - depth * 0.5, zc + p1_v), depth, mat, thick)
                elif face == '-s':
                    self.add_beam((sc - depth * 0.5, nc - p0_u, zc + p0_v), (sc - depth * 0.5, nc - p1_u, zc + p1_v), depth, mat, thick)
        return obj

    def build(self):
        """Finalize mesh with automatic true-meter horizontal/slope UVs on every polygon."""
        mesh = bpy.data.meshes.new(self.name + "_Mesh")
        mesh.from_pydata(self.verts, [], self.faces)
        for m in self._mats:
            mesh.materials.append(m)
        if self.face_mats:
            mesh.polygons.foreach_set('material_index', self.face_mats)
        if self.face_smooth:
            mesh.polygons.foreach_set('use_smooth', self.face_smooth)

        # Compute exact metric planar UVs per face in station (s, n, z) space!
        uv_layer = mesh.uv_layers.new(name="UVMap")
        uv_data = uv_layer.data
        up_vec = Vector((0.0, 0.0, 1.0))
        snz = self.snz_pts

        for poly in mesh.polygons:
            v_ids = poly.vertices
            if len(v_ids) < 3:
                continue
            p0 = Vector(snz[v_ids[0]])
            p1 = Vector(snz[v_ids[1]])
            p2 = Vector(snz[v_ids[2]])
            nrm = (p1 - p0).cross(p2 - p0)
            if nrm.length < 1e-8:
                u_ax = Vector((1.0, 0.0, 0.0))
                v_ax = Vector((0.0, 1.0, 0.0))
            else:
                nrm.normalize()
                if abs(nrm.z) > 0.985:
                    # Horizontal surface: U along track (s), V across track (n)
                    u_ax = Vector((1.0, 0.0, 0.0))
                    v_ax = Vector((0.0, 1.0, 0.0))
                else:
                    # Vertical wall OR sloped roof (any angle, front, back, left hip, right hip, spire!):
                    # U is strictly horizontal along the face; V goes straight up the wall/roof slope!
                    u_ax = up_vec.cross(nrm).normalized()
                    v_ax = nrm.cross(u_ax).normalized()
                    if v_ax.z < 0.0:
                        v_ax = -v_ax
                        u_ax = -u_ax

            for loop_idx in poly.loop_indices:
                vi = mesh.loops[loop_idx].vertex_index
                pt = Vector(snz[vi])
                uv_data[loop_idx].uv = (pt.dot(u_ax), pt.dot(v_ax))

        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        self.scene.collection.objects.link(obj)
        return obj
