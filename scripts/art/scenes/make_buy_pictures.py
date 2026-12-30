"""Pictures of the station improvements for the Buy window, cut out of the station scenes.

Needs Pillow.  python scripts/art/scenes/make_buy_pictures.py
"""

from pathlib import Path

from PIL import Image

ART = Path(__file__).resolve().parents[3] / "assets/art/scenes"
W, H = 436, 268
# name: landscape, what stands behind it, the improvement, what stands before it, margin
PICTURES = {
    "statna": (12, [], "stat1", ["trak1"], 1.12),
    "statnb": (12, [], "stat2", ["trak1"], 1.06),
    "statnc": (12, [], "stat3", ["trak1"], 1.02),
    "telep": (12, ["road_"], "phone", [], 1.04),
    "telegr": (12, ["road_"], "graph", [], 1.1),
    "rests": (12, ["road_"], "rests", [], 1.12),
    "restl": (12, ["road_"], "restb", [], 1.08),
    "saloo": (12, ["road_"], "saloo", [], 1.12),
    "post": (12, ["road_"], "posto", [], 1.12),
    "custom": (12, [], "custm", [], 1.25),
    "sand": (12, [], "sandt", [], 1.2),
    "water": (12, ["trak1"], "water", [], 1.3),
    "hotell": (12, [], "hotlb", [], 1.04),
    "hotels": (12, [], "hotls", [], 1.06),
    "liquid": (12, [], "liqid", ["trak1"], 1.3),
    "refrig": (12, [], "refrg", ["trak1"], 1.25),
    "grain": (12, [], "grain", ["trak1"], 1.2),
    "wareh": (12, [], "wareh", ["trak1"], 1.15),
    "round": (12, [], "round", ["turnt", "trak1"], 1.1),
    "engin": (12, [], "engin", ["trak1"], 1.08),
}

# These reach past the edge of their scene, so they are rendered apart (render_scenes.py --wide).
# name: size against the scene, where the ground is, how far it leans at that edge
WHOLE = {"hotlb": (1.7, 1000, -0.15), "hotls": (2.0, 960, -0.14), "custm": (1.0, 760, -0.04)}
# Stands at the edge of its scene: moved to the middle.
MOVED = {"sandt": -760}
# The part of the scene to show, when the outline of the improvement says too little.
PARTS = {"phone": (1495, 768, 2048, 1108), "graph": (1495, 768, 2048, 1108)}


def whole(canvas, name):
    scale, ground, lean = WHOLE[name]
    img = Image.open(Path(__file__).parent / "whole" / f"{name}.webp").convert("RGBA")
    # Stand it upright: the walls lean only because it is far from the middle of the view.
    room = round(abs(lean) * img.height)
    start = -room if lean > 0 else 0
    shape = (img.width + room, img.height)
    move = (1, -lean, start + max(lean, 0) * img.height, 0, 1, 0)
    img = img.transform(shape, Image.Transform.AFFINE, move, Image.Resampling.BICUBIC)
    size = round(img.width * scale), round(img.height * scale)
    img = img.resize(size, Image.Resampling.LANCZOS)
    left, top = (canvas.width - size[0]) // 2, ground - size[1]
    canvas.alpha_composite(img, (left, top))
    return left, top, left + size[0], ground


def layer(canvas, name):
    x, y, _ = (float(v) for v in (ART / f"sdv{name}.txt").read_text().split())
    x -= MOVED.get(name, 0)
    img = Image.open(ART / f"sdv{name}.webp").convert("RGBA")
    full = Image.new("RGBA", canvas.size)
    full.paste(img, (round(-x), round(-y)))
    canvas.alpha_composite(full)
    left, top, right, bottom = img.getbbox()
    return left - x, top - y, right - x, bottom - y


def main():
    for name, (land, behind, own, front, margin) in PICTURES.items():
        canvas = Image.open(ART / f"sdmbkg{land}.webp").convert("RGBA")
        for n in behind:
            layer(canvas, n)
        l, t, r, b = (whole if own in WHOLE else layer)(canvas, own)
        for n in front:
            layer(canvas, n)
        w = min(max((r - l) * margin, (b - t) * margin * W / H, W * 0.75), canvas.width)
        h = w * H / W
        x = min(max((l + r - w) / 2, 0), canvas.width - w)
        y = min(max((t + b - h) / 2, 0), canvas.height - h)
        box = PARTS.get(own, (x, y, x + w, y + h))
        cut = canvas.crop([round(v) for v in box])
        cut = cut.convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
        cut.save(ART / f"sdbuy_{name}.webp", quality=92, method=6)


if __name__ == "__main__":
    main()
