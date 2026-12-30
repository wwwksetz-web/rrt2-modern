"""Generate vintage painted railway signboard, clock face, and abstract poster PNGs via Pillow."""

import math
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SCRATCH_ROOT = Path(os.environ.get("RRT2_ART_WORK_DIR", str(Path(__file__).resolve().parents[3] / ".art-work")))
SIGNS_DIR = SCRATCH_ROOT / "scenes" / "signs"


def make_sign(name, text, bg=(38, 46, 38), fg=(236, 220, 178), border=(190, 165, 110), size=(512, 128)):
    SIGNS_DIR.mkdir(parents=True, exist_ok=True)
    png_path = SIGNS_DIR / f"{name}.png"
    img = Image.new("RGB", size, bg)
    draw = ImageDraw.Draw(img)
    bw = max(4, size[1] // 18)
    draw.rectangle([bw, bw, size[0] - bw - 1, size[1] - bw - 1], outline=border, width=bw)

    font = None
    for fpath in (
        "C:/Windows/Fonts/georgiab.ttf",
        "C:/Windows/Fonts/timesbd.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
    ):
        if os.path.isfile(fpath):
            fsize = int(size[1] * 0.56)
            while fsize > 14:
                f = ImageFont.truetype(fpath, fsize)
                bbox = draw.textbbox((0, 0), text, font=f)
                tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
                if tw <= size[0] - 4 * bw and th <= size[1] - 3 * bw:
                    font = f
                    break
                fsize -= 4
            if font is not None:
                break
    if font is None:
        font = ImageFont.load_default()
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = (size[0] - tw) // 2 - bbox[0]
    ty = (size[1] - th) // 2 - bbox[1]
    draw.text((tx, ty), text, fill=fg, font=font)
    img.save(png_path)
    return png_path


def make_clock(name="clock_face", size=256):
    SIGNS_DIR.mkdir(parents=True, exist_ok=True)
    png_path = SIGNS_DIR / f"{name}.png"
    img = Image.new("RGB", (size, size), (234, 222, 192))
    d = ImageDraw.Draw(img)
    c = size // 2
    r = int(size * 0.47)
    d.ellipse([c - r, c - r, c + r, c + r], fill=(242, 232, 206), outline=(36, 30, 22), width=max(5, size // 28))
    r2 = int(r * 0.86)
    d.ellipse([c - r2, c - r2, c + r2, c + r2], outline=(68, 56, 40), width=3)
    for h in range(12):
        a = h * math.pi / 6.0 - math.pi / 2.0
        inner = 0.64 if h % 3 == 0 else 0.72
        w = max(6, size // 32) if h % 3 == 0 else max(3, size // 56)
        x0, y0 = c + int(r * inner * math.cos(a)), c + int(r * inner * math.sin(a))
        x1, y1 = c + int(r * 0.85 * math.cos(a)), c + int(r * 0.85 * math.sin(a))
        d.line([x0, y0, x1, y1], fill=(24, 20, 18), width=w)
    for ang_deg, length, w in ((-150, 0.50, 9), (-30, 0.72, 6)):
        a = math.radians(ang_deg)
        d.line([c, c, c + int(r * length * math.cos(a)), c + int(r * length * math.sin(a))], fill=(22, 20, 18), width=w)
    d.ellipse([c - 10, c - 10, c + 10, c + 10], fill=(154, 114, 38))
    img.save(png_path)
    return png_path


def make_posters():
    """Create 2 vintage colorful railway travel posters with geometric art and no readable brands."""
    SIGNS_DIR.mkdir(parents=True, exist_ok=True)
    # Poster A: vintage seaside/mountain sunset landscape poster
    im = Image.new("RGB", (192, 256), (228, 214, 182))
    d = ImageDraw.Draw(im)
    d.rectangle([10, 10, 181, 245], outline=(38, 46, 58), width=4)
    d.rectangle([16, 16, 175, 168], fill=(82, 128, 168))  # sky
    d.ellipse([68, 42, 124, 98], fill=(238, 192, 92))  # sun
    d.polygon([(16, 168), (72, 94), (132, 168)], fill=(58, 84, 72))
    d.polygon([(86, 168), (144, 104), (175, 168)], fill=(44, 68, 62))
    d.rectangle([16, 168, 175, 198], fill=(172, 62, 42))
    # Abstract decorative horizontal bars (simulate timetable/poster text without brands)
    for yy in (208, 220, 232):
        d.rectangle([34, yy, 158, yy + 5], fill=(42, 40, 36))
    im.save(SIGNS_DIR / "poster_a.png")

    # Poster B: vintage steam timetable notice poster
    im2 = Image.new("RGB", (192, 256), (232, 222, 194))
    d2 = ImageDraw.Draw(im2)
    d2.rectangle([10, 10, 181, 245], outline=(112, 42, 32), width=5)
    d2.rectangle([18, 18, 173, 56], fill=(128, 46, 34))
    for yy in range(72, 230, 16):
        d2.rectangle([28, yy, 164, yy + 6], fill=(54, 48, 42) if (yy // 16) % 2 == 0 else (96, 86, 72))
    im2.save(SIGNS_DIR / "poster_b.png")


def generate_all():
    make_clock()
    make_posters()
    style_colors = {
        "v": ((28, 52, 42), (236, 220, 176)),
        "c": ((32, 56, 78), (240, 232, 208)),
        "m": ((68, 40, 24), (242, 220, 178)),
        "t": ((48, 32, 22), (238, 220, 182)),
        "k": ((34, 26, 22), (234, 224, 196)),
    }
    for st, (bg, fg) in style_colors.items():
        make_sign(f"sign_sd{st}stat1", "DEPOT", bg=bg, fg=fg)
        make_sign(f"sign_sd{st}stat2", "STATION", bg=bg, fg=fg)
        make_sign(f"sign_sd{st}stat3", "CENTRAL STATION", bg=bg, fg=fg, size=(640, 128))

    make_sign("sign_restb", "RESTAURANT", bg=(48, 22, 18), fg=(244, 224, 176), border=(196, 156, 86))
    make_sign("sign_rests", "DINER", bg=(30, 48, 40), fg=(242, 230, 194), border=(192, 160, 96))
    make_sign("sign_saloo", "SALOON", bg=(52, 30, 18), fg=(244, 210, 128), border=(186, 142, 68))
    make_sign("sign_posto", "POST OFFICE", bg=(28, 44, 66), fg=(242, 232, 198), border=(194, 168, 108))
    make_sign("sign_custm", "CUSTOMS", bg=(44, 26, 22), fg=(238, 220, 178), border=(182, 152, 98))
    make_sign("sign_hotls", "HOTEL", bg=(34, 42, 50), fg=(238, 222, 176), border=(190, 162, 98))
    make_sign("sign_hotlb", "GRAND HOTEL", bg=(42, 24, 20), fg=(244, 224, 166), border=(204, 166, 92), size=(640, 128))
    make_sign("sign_news", "NEWS & PAPERS", bg=(28, 52, 40), fg=(242, 232, 194), border=(192, 166, 100))
    make_sign("sign_wareh", "FREIGHT", bg=(44, 38, 32), fg=(228, 216, 190), border=(162, 148, 120))
    make_sign("sign_refrg", "COLD STORE", bg=(32, 48, 62), fg=(232, 234, 236), border=(160, 176, 190))
    print(f"Generated signs, clock, and posters in {SIGNS_DIR}")


if __name__ == "__main__":
    generate_all()
