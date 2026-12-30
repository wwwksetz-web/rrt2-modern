"""Pack rendered station scene PNGs into trimmed transparent WebPs + txt offsets, verify, and composite test sheets.

Usage:
  python scripts/art/scenes/pack.py
  python scripts/art/scenes/pack.py --only stage1
"""

import argparse
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SCENE_W = 1024
SCENE_H = 569
RENDER_W = SCENE_W * 2
RENDER_H = SCENE_H * 2

SCENES_DIR = Path(__file__).resolve().parent
OUT_DIR = SCENES_DIR / "out"
SCRATCH_ROOT = Path(os.environ.get("RRT2_ART_WORK_DIR", str(Path(__file__).resolve().parents[3] / ".art-work")))
SCRATCH_SCENES = SCRATCH_ROOT / "scenes"
RAW_DIR = SCRATCH_SCENES / "raw"
BACKGROUNDS_DIR = Path(__file__).resolve().parents[3] / "assets" / "art" / "scenes"

# Expected bounding boxes [x, y, w, h] in scene px (1024x569) from scene-brief.md
TARGET_BOXES = {
    "sdvroad_": [638, 370, 386, 199],
    "sdvroadb": [0, 294, 266, 127],
    "sdvengin": [0, 120, 330, 180],
    "sdvround": [0, 161, 376, 126],
    "sdvwareh": [548, 192, 228, 76],
    "sdvgrain": [800, 155, 192, 119],
    "sdvrefrg": [693, 217, 181, 71],
    "sdvliqid": [648, 219, 134, 83],
    "sdvhotls": [0, 197, 181, 178],
    "sdvhotlb": [0, 0, 181, 382],
    "sdvturnt": [358, 228, 569, 121],
    "sdvstat1": [166, 303, 372, 157],
    "sdcstat1": [166, 303, 372, 157],
    "sdmstat1": [166, 303, 372, 157],
    "sdtstat1": [166, 303, 372, 157],
    "sdkstat1": [166, 303, 372, 157],
    "sdvstat2": [64, 266, 565, 216],
    "sdcstat2": [64, 266, 565, 216],
    "sdmstat2": [64, 266, 565, 216],
    "sdtstat2": [64, 266, 565, 216],
    "sdkstat2": [64, 266, 565, 216],
    "sdvstat3": [0, 46, 755, 523],
    "sdcstat3": [0, 165, 753, 404],
    "sdmstat3": [0, 125, 744, 438],
    "sdtstat3": [0, 210, 721, 344],
    "sdkstat3": [0, 180, 747, 389],
    "sdvtrees": [0, 388, 187, 109],
    "sdvwater": [872, 186, 103, 116],
    "sdvtrak1": [41, 275, 983, 294],
    "sdvtrak2": [174, 288, 850, 281],
    "sdvsandt": [911, 149, 113, 185],
    "sdvcustm": [902, 267, 122, 121],
    "sdvposto": [778, 269, 185, 160],
    "sdvsaloo": [652, 350, 227, 161],
    "sdvrests": [469, 385, 265, 184],
    "sdvrestb": [356, 345, 408, 224],
    "sdvgraph": [643, 371, 381, 198],
    "sdvphone": [654, 371, 370, 198],
}

NEW_LAYERS = ["sdvcanop", "sdvnews", "sdvcrane", "sdvpens", "sdvgardn"]

# Back-to-front draw order for full town composite (with chosen station style/size)
def draw_order(style="v", stat_size=3, include_new=True):
    order = [
        "sdvroad_", "sdvroadb",
        "sdvengin", "sdvround",
        "sdvwareh", "sdvgrain", "sdvrefrg", "sdvliqid",
        "sdvhotls", "sdvhotlb",
        "sdvturnt",
    ]
    if include_new:
        order.append("sdvpens")
    order.append(f"sd{style}stat{stat_size}")
    if include_new:
        order.extend(["sdvcanop", "sdvcrane", "sdvnews"])
    order.extend([
        "sdvtrees",
        "sdvwater",
        "sdvtrak1",
        "sdvtrak2",
        "sdvsandt",
    ])
    order.extend([
        "sdvcustm", "sdvposto", "sdvsaloo", "sdvrests", "sdvrestb",
    ])
    if include_new:
        order.append("sdvgardn")
    order.extend([
        "sdvgraph", "sdvphone",
    ])
    return order


def _blur_f(a: np.ndarray, r: float) -> np.ndarray:
    return np.asarray(
        Image.fromarray(np.uint8(np.clip(a, 0.0, 1.0) * 255.0)).filter(ImageFilter.GaussianBlur(r)),
        dtype=np.float32,
    ) / 255.0


def apply_shared_grade(arr_rgba: np.ndarray, strength: float = 0.70) -> np.ndarray:
    """Shared photographic final grade (adapted from filt.py at ~70% strength).

    Uses alpha-weighted local contrast + sharpen strictly on un-premultiplied RGB,
    preserving soft real shadows while dropping faint shadow-catcher rectangle haze.
    """
    a = arr_rgba.astype(np.float32) / 255.0
    c = a[..., :3]
    al = a[..., 3]

    # Alpha-weighted local mean inside object (zero halo bleed from transparent exterior)
    # Radius scaled to 2x render resolution (~24px broad local contrast, ~2.4px fine sharpen)
    w = _blur_f(al, 24.0) + 1e-3
    L = c @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    lb = _blur_f(L * al, 24.0) / w
    fine = _blur_f(L * al, 2.4) / (_blur_f(al, 2.4) + 1e-3)

    # Local contrast + sharpen + S-curve + warm highlights / cool shadows (at 70% strength)
    N = L + (0.55 * strength) * (L - lb) + (0.65 * strength) * (L - fine)
    N = np.clip(N, 0.0, 1.0)
    s = N * N * (3.0 - 2.0 * N)
    s_mix = 0.55 * strength
    N = (1.0 - s_mix) * N + s_mix * s
    N = np.clip(N * (1.0 + 0.05 * strength), 0.0, 1.0)

    k = (N / (L + 1e-3))[..., None]
    o = c * np.clip(k, 0.0, 2.1)
    g = o @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    o = g[..., None] + (o - g[..., None]) * (1.0 + 0.18 * strength)
    t = np.clip(g, 0.0, 1.0)[..., None]
    cool = np.array([1.0 - 0.10 * strength, 1.0 - 0.03 * strength, 1.0 + 0.10 * strength], dtype=np.float32)
    warm = np.array([1.0 + 0.08 * strength, 1.0 + 0.01 * strength, 1.0 - 0.10 * strength], dtype=np.float32)
    o = o * (cool * (1.0 - t) + warm * t)

    # Lift the shaded parts so they stay readable next to the bright landscapes
    o = np.clip(o, 0.0, 1.0) ** 0.80

    # Leave alpha strictly untouched here (shadow haze cleanup already handled cleanly before grade)
    out = np.empty_like(arr_rgba)
    out[..., :3] = np.uint8(np.clip(o, 0.0, 1.0) * 255.0 + 0.5)
    out[..., 3] = arr_rgba[..., 3]
    return out


def trim_and_pack(raw_png: Path, alpha_thresh=10, quality=88):
    """Clean faint shadow-catcher haze (keeping soft real shadows), apply shared grade, trim & save WebP+txt."""
    name = raw_png.stem
    im = Image.open(raw_png).convert("RGBA")
    assert im.size == (RENDER_W, RENDER_H), f"{name}: unexpected size {im.size}"
    arr = np.asarray(im).copy()
    alpha = arr[:, :, 3].astype(np.float32) / 255.0
    rgb_max = arr[:, :, :3].max(axis=2)

    # Drop only faint dark shadow-catcher sky-haze (< 0.10) with smooth ramp up to 0.24 so soft real shadows stay natural!
    is_dark_shadow = rgb_max < 46
    sh_al = np.where(alpha < 0.09, 0.0, np.where(alpha > 0.35, alpha, np.clip((alpha - 0.09) / 0.26 * 0.35, 0.0, 0.35)))
    surf_al = np.where(alpha < (alpha_thresh / 255.0), 0.0, alpha)
    new_al = np.where(is_dark_shadow, sh_al, surf_al)
    arr[:, :, 3] = np.uint8(np.clip(new_al * 255.0, 0.0, 255.0) + 0.5)
    arr[arr[:, :, 3] == 0] = 0

    mask = arr[:, :, 3] > 0
    if not mask.any():
        raise ValueError(f"{name}: image is completely transparent!")

    ys, xs = np.where(mask)
    x0 = (int(xs.min()) // 2) * 2
    y0 = (int(ys.min()) // 2) * 2
    x1 = min(RENDER_W, ((int(xs.max()) + 2) // 2) * 2)
    y1 = min(RENDER_H, ((int(ys.max()) + 2) // 2) * 2)

    cropped_arr = arr[y0:y1, x0:x1]
    graded_arr = apply_shared_grade(cropped_arr, strength=0.70)
    graded_arr[graded_arr[:, :, 3] == 0] = 0
    crop = Image.fromarray(graded_arr, mode="RGBA")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    webp_path = OUT_DIR / f"{name}.webp"
    txt_path = OUT_DIR / f"{name}.txt"

    crop.save(webp_path, format="WEBP", quality=quality, method=6)

    # Scene px coordinates: x = x0/2, y = y0/2, h = (y1 - y0)/2
    # Format: <-2*x> <-2*y> <h>  (since -2*x = -x0, -2*y = -y0)
    ox = -x0
    oy = -y0
    h_scene = (y1 - y0) // 2
    txt_path.write_text(f"{ox} {oy} {h_scene}\n", encoding="utf-8")

    return {
        "name": name,
        "box": [x0 // 2, y0 // 2, (x1 - x0) // 2, h_scene],
        "ox": ox,
        "oy": oy,
        "h": h_scene,
        "webp_bytes": webp_path.stat().st_size,
        "render_bounds": (x0, y0, x1, y1),
    }


def verify_layer(info):
    """Verify round-trip placement (<=1 px), target box fit, and interior cut-off edges."""
    name = info["name"]
    webp_path = OUT_DIR / f"{name}.webp"
    txt_path = OUT_DIR / f"{name}.txt"
    parts = txt_path.read_text(encoding="utf-8").strip().split()
    ox, oy, h_scene = int(parts[0]), int(parts[1]), int(parts[2])
    im = Image.open(webp_path).convert("RGBA")
    w_px, h_px = im.size

    # Round-trip check
    rt_x0 = -ox
    rt_y0 = -oy
    rt_h_px = int(round(h_scene * 2))
    rt_w_px = int(round(rt_h_px * (w_px / h_px)))
    x0, y0, x1, y1 = info["render_bounds"]
    err = max(abs(rt_x0 - x0), abs(rt_y0 - y0), abs(rt_w_px - (x1 - x0)), abs(rt_h_px - (y1 - y0)))
    assert err <= 1, f"{name}: round-trip error {err} px"

    # Check hard opaque cut-off edges away from view borders
    arr = np.asarray(im)
    a = arr[:, :, 3]
    cutoffs = []
    if x0 > 4 and int((a[:, 0] > 180).sum()) > 12:
        cutoffs.append("left")
    if x1 < RENDER_W - 4 and int((a[:, -1] > 180).sum()) > 12:
        cutoffs.append("right")
    if y0 > 4 and int((a[0, :] > 180).sum()) > 12:
        cutoffs.append("top")
    if y1 < RENDER_H - 4 and int((a[-1, :] > 180).sum()) > 12:
        cutoffs.append("bottom")

    # Compare against target box if specified
    got = info["box"]
    tgt = TARGET_BOXES.get(name)
    note = ""
    ok = (len(cutoffs) == 0)
    if tgt is not None:
        dx = got[0] - tgt[0]
        dy = got[1] - tgt[1]
        dw = got[2] - tgt[2]
        dh = got[3] - tgt[3]
        note = f"tgt={tgt} d=[{dx:+d},{dy:+d},{dw:+d},{dh:+d}]"
    else:
        note = "NEW (inside view)"

    return ok, err, cutoffs, note


def load_layer_at_canvas(name):
    webp_path = OUT_DIR / f"{name}.webp"
    txt_path = OUT_DIR / f"{name}.txt"
    if not webp_path.exists() or not txt_path.exists():
        return None
    ox, oy, h_scene = [int(v) for v in txt_path.read_text(encoding="utf-8").strip().split()]
    im = Image.open(webp_path).convert("RGBA")
    return im, (-ox, -oy)


def composite_on_bg(bg_num, layers, out_path: Path, draw_boxes=False):
    bg_path = BACKGROUNDS_DIR / f"sdmbkg{bg_num}.webp"
    if bg_path.exists():
        canvas = Image.open(bg_path).convert("RGBA")
        if canvas.size != (RENDER_W, RENDER_H):
            canvas = canvas.resize((RENDER_W, RENDER_H), Image.Resampling.LANCZOS)
    else:
        canvas = Image.new("RGBA", (RENDER_W, RENDER_H), (160, 190, 215, 255))

    for name in layers:
        loaded = load_layer_at_canvas(name)
        if loaded is None:
            continue
        im, pos = loaded
        canvas.alpha_composite(im, dest=pos)

    if draw_boxes:
        d = ImageDraw.Draw(canvas)
        for name in layers:
            tgt = TARGET_BOXES.get(name)
            if tgt:
                x, y, w, h = [v * 2 for v in tgt]
                d.rectangle([x, y, x + w, y + h], outline=(255, 60, 40, 220), width=2)
                d.text((x + 4, y + 4), name, fill=(255, 255, 100, 255))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out_path, quality=92)
    return out_path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--quality", type=int, default=88)
    parser.add_argument("--boxes", action="store_true", help="Also emit debug box overlay sheet")
    args = parser.parse_args()

    raw_files = sorted(RAW_DIR.glob("*.png"))
    if not raw_files:
        print(f"No raw PNGs found in {RAW_DIR}")
        return

    print(f"Packing {len(raw_files)} layers from {RAW_DIR} -> {OUT_DIR}")
    total_bytes = 0
    packed = []
    for rp in raw_files:
        info = trim_and_pack(rp, quality=args.quality)
        ok, err, cutoffs, note = verify_layer(info)
        total_bytes += info["webp_bytes"]
        packed.append(info["name"])
        kb = info["webp_bytes"] / 1024.0
        cut_str = f" CUTOFF={cutoffs}" if cutoffs else ""
        print(f"  {info['name']:10s} box={str(info['box']):20s} {kb:6.1f}KB rt={err}px {note}{cut_str}")

    total_mb = total_bytes / (1024 * 1024)
    print(f"\nTotal WebP size ({len(packed)} layers): {total_mb:.2f} MB (limit 12.00 MB)")

    # Generate test composites in SCRATCH_SCENES
    SCRATCH_SCENES.mkdir(parents=True, exist_ok=True)
    full_v = draw_order(style="v", stat_size=3, include_new=True)
    for bg_num in (5, 10, 12, 1):
        p = composite_on_bg(bg_num, full_v, SCRATCH_SCENES / f"comp_bg{bg_num}.png")
        print(f"  Sheet: {p}")

    if args.boxes:
        p = composite_on_bg(5, full_v, SCRATCH_SCENES / "comp_bg5_boxes.png", draw_boxes=True)
        print(f"  Debug boxes: {p}")

    # One composite per station style (on landscape 5, showing stat3 if present else highest available)
    for style in "vcmtk":
        for sz in (3, 2, 1):
            if (OUT_DIR / f"sd{style}stat{sz}.webp").exists():
                layers = draw_order(style=style, stat_size=sz, include_new=True)
                p = composite_on_bg(5, layers, SCRATCH_SCENES / f"style_{style}.png")
                print(f"  Style sheet ({style}, size {sz}): {p}")
                break


if __name__ == "__main__":
    main()
