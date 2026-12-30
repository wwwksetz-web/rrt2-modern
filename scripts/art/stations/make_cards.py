"""Pictures of the stations for the three cards of the Add Station panel: every architecture in
three sizes, beside its track, from the pictures the map uses.

Needs Pillow.  python scripts/art/stations/make_cards.py
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[3] / "assets/art"
# The photo on a card is 85x72; four times that.
W, H = 340, 288
# Picture pixels per map pixel, by size, and where the station's tile comes in the picture.
VIEWS = {1: (2.45, (122, 158)), 2: (1.68, (142, 158)), 3: (1.16, (152, 152))}


def track():
    """The straightened track (two pixels per map pixel) with only its ballast showing."""
    img = Image.open(Path(__file__).parent / "ground/track.png").convert("RGBA")
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rectangle([0, 17, img.width, 70], fill=255)
    img.putalpha(mask.filter(ImageFilter.GaussianBlur(1.2)))
    long = Image.new("RGBA", (img.width * 3, img.height))
    for i in range(3):
        long.paste(img, (i * img.width, 0))
    return long


def main():
    land = Image.open(ROOT / "scenes/sdmbkg12.webp").convert("RGB")
    rail = track()
    for size, (scale, (cx, cy)) in VIEWS.items():
        wide = min(round(1080 / scale), 660)
        ground = land.crop((200, 560, 200 + wide, 560 + wide * H // W)).resize((W, H))
        # The track passes the tile beside the station's own, 64 right and 32 down, and climbs
        # one down for every two to the right.
        k = 2 / scale
        x0, y0 = cx + 64 * scale, cy + 32 * scale
        move = (k, 0, 600 - x0 * k, k / 2, k, 43.5 - (y0 + x0 / 2) * k)
        lane = rail.transform((W, H), Image.Transform.AFFINE, move, Image.Resampling.BICUBIC)
        for style in "VCMTK":
            card = ground.convert("RGBA")
            card.alpha_composite(lane)
            name = ROOT / f"stations/{style}{size}.f6"
            img = Image.open(name.with_name(name.name + ".webp")).convert("RGBA")
            ox, oy, high = map(float, name.with_name(name.name + ".txt").read_text().split())
            z = scale * high / img.height
            img = img.resize((round(img.width * z), round(img.height * z)), Image.Resampling.LANCZOS)
            at = (round(cx - ox * z), round(cy - oy * z))
            full = Image.new("RGBA", card.size)
            full.paste(img, at)
            shade = Image.new("RGBA", card.size)
            shade.paste((10, 20, 0, 90), (-8, 6), full.getchannel("A").point(lambda a: a * 2 // 5))
            card.alpha_composite(shade.filter(ImageFilter.GaussianBlur(4)))
            card.alpha_composite(full)
            out = ROOT / f"scenes/sdadd_{style.lower()}{size}.webp"
            card.convert("RGB").save(out, quality=92, method=6)


if __name__ == "__main__":
    main()
