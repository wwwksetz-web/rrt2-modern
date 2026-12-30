"""Headless Blender 4.2 Cycles batch builder and 2-row strip packer for RT2 enhanced train sprites.

Run via:
  blender --background -t 4 --python build_trains.py -- --out <dir> [--stems s440_,t440_] [--samples 16]
"""

import argparse
import math
import os
import struct
import sys
import tempfile
import time
import zlib

import bpy
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import materials
import parts
import parts_more
import specs_full as specs

NATIVE_ZOOM = 64.0 * math.sqrt(2.0)  # 90.509668 native px per tile
TILE_METERS = 15.0
PX_PER_METER = NATIVE_ZOOM / TILE_METERS  # 6.033978 native px per meter
DEFAULT_RENDER_SCALE = 4.0
MAX_SPRITE_SIDE = 720.0  # full 4.0x native even for longest engines (Big Boy ~665 px)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    materials.clear_cache()


def setup_render(scene, samples=16, threads=4):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.03
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    scene.cycles.use_light_tree = False
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 2
    scene.cycles.transparent_max_bounces = 4
    scene.cycles.sample_clamp_indirect = 4.0

    scene.render.use_persistent_data = True
    scene.render.threads_mode = "FIXED"
    scene.render.threads = threads
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 15

    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.08
    scene.view_settings.gamma = 1.0


def setup_lighting(scene):
    world = bpy.data.worlds.new("TrainWorld")
    scene.world = world
    if hasattr(world, "cycles") and hasattr(world.cycles, "sampling_method"):
        world.cycles.sampling_method = "NONE"
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.62
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.24, 0.22, 0.19, 1.0)
    e_mid = ramp.color_ramp.elements.new(0.45)
    e_mid.color = (0.42, 0.50, 0.62, 1.0)
    ramp.color_ramp.elements[2].position = 0.85
    ramp.color_ramp.elements[2].color = (0.32, 0.50, 0.82, 1.0)
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Primary key sun from upper-right of screen (+X right, slightly -Y front, high +Z)
    sun_data = bpy.data.lights.new("KeySun", type="SUN")
    sun_data.energy = 4.6
    sun_data.color = (1.0, 0.93, 0.81)
    sun_data.angle = math.radians(3.5)
    sun_obj = bpy.data.objects.new("KeySun", sun_data)
    scene.collection.objects.link(sun_obj)
    sun_dir = Vector((-0.65, 0.40, -0.82)).normalized()
    sun_obj.rotation_euler = sun_dir.to_track_quat("-Z", "Y").to_euler()

    # Soft cool fill from lower-left so shadowed spokes/rods stay crisp and readable
    fill_data = bpy.data.lights.new("CoolFill", type="AREA")
    fill_data.energy = 520.0
    fill_data.color = (0.64, 0.78, 1.0)
    fill_data.size = 18.0
    fill_obj = bpy.data.objects.new("CoolFill", fill_data)
    scene.collection.objects.link(fill_obj)
    fill_obj.location = (-16.0, -14.0, 8.0)
    fill_dir = (Vector((0, 0, 1.4)) - fill_obj.location).normalized()
    fill_obj.rotation_euler = fill_dir.to_track_quat("-Z", "Y").to_euler()

    # Subtle warm back-right rim to catch boiler barrels, rivets & metal trim
    rim_data = bpy.data.lights.new("WarmRim", type="AREA")
    rim_data.energy = 300.0
    rim_data.color = (1.0, 0.88, 0.72)
    rim_data.size = 14.0
    rim_obj = bpy.data.objects.new("WarmRim", rim_data)
    scene.collection.objects.link(rim_obj)
    rim_obj.location = (14.0, 14.0, 11.0)
    rim_dir = (Vector((0, 0, 1.5)) - rim_obj.location).normalized()
    rim_obj.rotation_euler = rim_dir.to_track_quat("-Z", "Y").to_euler()


def setup_camera(scene, ortho_scale):
    cam_data = bpy.data.cameras.new("IsoCam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = ortho_scale
    cam_data.clip_start = 0.5
    cam_data.clip_end = 200.0
    cam_obj = bpy.data.objects.new("IsoCam", cam_data)
    scene.collection.objects.link(cam_obj)
    dist = 45.0
    pitch = math.radians(30.0)
    cam_obj.location = (0.0, -dist * math.cos(pitch), dist * math.sin(pitch))
    cam_obj.rotation_euler = (math.radians(60.0), 0.0, 0.0)
    scene.camera = cam_obj
    return cam_obj


def build_vehicle(root, spec, pal):
    kind = spec["kind"]
    dispatch = {
        "steam": parts.build_steam_locomotive,
        "tender": parts.build_tender,
        "coach": parts.build_coach,
        "hopper": parts.build_hopper,
        "goods_crate": parts.build_goods_crate_car,
        "rocket": parts_more.build_rocket,
        "trevithick": parts_more.build_trevithick,
        "dewitt": parts_more.build_dewitt,
        "john_bull": parts_more.build_john_bull,
        "barrel_tender": parts_more.build_barrel_tender,
        "shay": parts_more.build_shay,
        "streamlined_steam": parts_more.build_streamlined_steam,
        "diesel_cab": parts_more.build_diesel_cab,
        "diesel_b": parts_more.build_diesel_b,
        "diesel_hood": parts_more.build_diesel_hood,
        "electric_gg1": parts_more.build_electric_gg1,
        "electric_crocodile": parts_more.build_electric_crocodile,
        "electric_box": parts_more.build_electric_box,
        "high_speed": parts_more.build_high_speed,
        "boxcar": parts_more.build_boxcar,
        "tank": parts_more.build_tank_car,
        "flat_cargo": parts_more.build_flat_cargo,
        "cattle": parts_more.build_cattle_car,
        "caboose": parts_more.build_caboose,
        "stagecoach": parts_more.build_stagecoach,
    }
    if kind not in dispatch:
        raise ValueError(f"Unknown vehicle kind: {kind}")
    dispatch[kind](root, spec, pal)


def compute_scale_and_canvas(spec):
    est_native_w = spec["length"] * PX_PER_METER * 1.06 + 8.0
    render_scale = min(DEFAULT_RENDER_SCALE, MAX_SPRITE_SIDE / max(1.0, est_native_w))
    needed = int(math.ceil(max(est_native_w, 72.0) * render_scale)) + 64
    canvas = max(320, ((needed + 15) // 16) * 16)
    ortho_scale = canvas / (PX_PER_METER * render_scale)
    return render_scale, canvas, ortho_scale


def read_rgba_pixels(png_path):
    img = bpy.data.images.load(png_path, check_existing=False)
    w, h = img.size[0], img.size[1]
    px = list(img.pixels)
    bpy.data.images.remove(img)
    return w, h, px


def tight_crop_and_pack(frames_info, out_png, out_txt, render_scale):
    """Tightly crop each direction frame and pack into a 1-row (4-dir) or 2-row (8-dir) strip PNG."""
    cropped = {}
    for d, (png_path, _canvas) in frames_info.items():
        w, h, px = read_rgba_pixels(png_path)
        min_x, min_y = w, h
        max_x, max_y = -1, -1
        for row_b in range(h):
            y_top = h - 1 - row_b
            base = row_b * w * 4
            for x in range(w):
                if px[base + x * 4 + 3] > 0.015:
                    if x < min_x:
                        min_x = x
                    if x > max_x:
                        max_x = x
                    if y_top < min_y:
                        min_y = y_top
                    if y_top > max_y:
                        max_y = y_top
        if max_x < min_x:
            min_x, min_y, max_x, max_y = w // 2 - 2, h // 2 - 2, w // 2 + 2, h // 2 + 2
        pad = 2
        x0 = max(0, min_x - pad)
        y0 = max(0, min_y - pad)
        x1 = min(w, max_x + 1 + pad)
        y1 = min(h, max_y + 1 + pad)
        cw, ch = x1 - x0, y1 - y0
        buf = bytearray(cw * ch * 4)
        for dy in range(ch):
            y_top = y0 + dy
            row_b = h - 1 - y_top
            src_row = row_b * w * 4
            dst_row = dy * cw * 4
            for dx in range(cw):
                si = src_row + (x0 + dx) * 4
                di = dst_row + dx * 4
                buf[di] = min(255, max(0, int(px[si] * 255.0 + 0.5)))
                buf[di + 1] = min(255, max(0, int(px[si + 1] * 255.0 + 0.5)))
                buf[di + 2] = min(255, max(0, int(px[si + 2] * 255.0 + 0.5)))
                buf[di + 3] = min(255, max(0, int(px[si + 3] * 255.0 + 0.5)))
        ax = (w * 0.5) - x0
        ay = (h * 0.5) - y0
        native_h = ch / render_scale
        cropped[d] = (cw, ch, ax, ay, native_h, bytes(buf))

    unique_dirs = sorted(cropped.keys())
    # Pack 8-dir vehicles in 2 rows of 4 so 4.0x strip width stays well under 4096 px.
    if len(unique_dirs) > 4:
        rows = [unique_dirs[:4], unique_dirs[4:]]
    else:
        rows = [unique_dirs]

    row_widths = [sum(cropped[d][0] for d in r) for r in rows]
    row_heights = [max(cropped[d][1] for d in r) for r in rows]
    strip_w = max(row_widths)
    strip_h = sum(row_heights)
    strip_buf = bytearray(strip_w * strip_h * 4)

    offsets = {}
    cur_y = 0
    for r, rh in zip(rows, row_heights):
        cur_x = 0
        for d in r:
            cw, ch, ax, ay, native_h, buf = cropped[d]
            offsets[d] = (cur_x, cur_y, cw, ch, ax, ay, native_h)
            for row in range(ch):
                dst = ((cur_y + row) * strip_w + cur_x) * 4
                src = row * cw * 4
                strip_buf[dst : dst + cw * 4] = buf[src : src + cw * 4]
            cur_x += cw
        cur_y += rh

    def _png_chunk(tag, data):
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    raw_rows = bytearray()
    stride = strip_w * 4
    for y in range(strip_h):
        row = bytes(strip_buf[y * stride : (y + 1) * stride])
        filt = bytearray(stride + 1)
        filt[0] = 1  # Sub filter
        for i in range(stride):
            left = row[i - 4] if i >= 4 else 0
            filt[i + 1] = (row[i] - left) & 0xFF
        raw_rows.extend(filt)

    ihdr = struct.pack(">IIBBBBB", strip_w, strip_h, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw_rows), level=9)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    with open(out_png, "wb") as f:
        f.write(png_bytes)

    lines = []
    for d in range(8):
        src_d = d if d in offsets else (d & 3)
        if src_d not in offsets:
            continue
        x, y, cw, ch, ax, ay, nh = offsets[src_d]
        lines.append(f"d{d} {x} {y} {cw} {ch} {ax:.2f} {ay:.2f} {nh:.2f}")
    with open(out_txt, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    return strip_w, strip_h, len(png_bytes), offsets


def render_vehicle(stem, out_dir, samples=16, threads=4):
    t0 = time.time()
    reset_scene()
    scene = bpy.context.scene
    pal = materials.standard_palette()
    spec = specs.get_all_specs(pal)[stem]
    render_scale, canvas, ortho_scale = compute_scale_and_canvas(spec)
    setup_render(scene, samples=samples, threads=threads)
    setup_lighting(scene)
    setup_camera(scene, ortho_scale)
    scene.render.resolution_x = canvas
    scene.render.resolution_y = canvas
    scene.render.resolution_percentage = 100

    root = bpy.data.objects.new(f"root_{stem}", None)
    scene.collection.objects.link(root)
    build_vehicle(root, spec, pal)

    n_dirs = spec.get("dirs", 8)
    frames_info = {}
    with tempfile.TemporaryDirectory(prefix=f"rt2_{stem}_") as tmp:
        for d in range(n_dirs):
            root.rotation_euler = (0.0, 0.0, -math.radians(d * 45.0))
            out_f = os.path.join(tmp, f"d{d}.png")
            scene.render.filepath = out_f
            bpy.ops.render.render(write_still=True)
            frames_info[d] = (out_f, canvas)

        out_png = os.path.join(out_dir, f"{stem}.strip.png")
        out_txt = os.path.join(out_dir, f"{stem}.strip.txt")
        sw, sh, nbytes, _ = tight_crop_and_pack(frames_info, out_png, out_txt, render_scale)

    dt = time.time() - t0
    print(
        f"[OK] {stem:6s} dirs={n_dirs} scale={render_scale:.2f}x strip={sw}x{sh} "
        f"size={nbytes/1024:.1f}KB time={dt:.1f}s",
        flush=True,
    )


def main():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="Output directory for .strip.png/.txt files")
    ap.add_argument("--stems", default="all", help="Comma-separated stems or 'all'")
    ap.add_argument("--samples", type=int, default=16)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--textures-dir", default=None, help="Optional directory containing tileable material PNGs")
    ap.add_argument("--skip-existing", action="store_true")
    args = ap.parse_args(argv)

    if args.textures_dir:
        materials.set_textures_dir(args.textures_dir)
    found_tex = materials.available_textures()
    print(
        f"Material textures dir: {materials.get_textures_dir()} | "
        f"found: {sorted(found_tex.keys()) if found_tex else 'none (procedural fallback)'}",
        flush=True,
    )

    reset_scene()
    pal = materials.standard_palette()
    known = sorted(specs.get_all_specs(pal).keys())
    if args.stems == "all":
        todo = known
    else:
        todo = [s.strip().lower() for s in args.stems.split(",") if s.strip()]

    t_all = time.time()
    done = 0
    for stem in todo:
        if stem not in known:
            print(f"[SKIP] unknown stem: {stem}", flush=True)
            continue
        if args.skip_existing and os.path.exists(os.path.join(args.out, f"{stem}.strip.png")):
            continue
        render_vehicle(stem, args.out, samples=args.samples, threads=args.threads)
        done += 1
    print(f"Done {done}/{len(todo)} vehicles in {time.time() - t_all:.1f}s", flush=True)


if __name__ == "__main__":
    main()
