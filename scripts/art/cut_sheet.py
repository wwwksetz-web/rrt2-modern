"""Cut a transparent picture sheet into map artwork for assets/art.

trees:    cut_sheet.py trees SHEET COLSxROWS HEIGHT STEM [first variant]
building: cut_sheet.py building SHEET WIDTH STEM[.vN]   (2x2 sheet: the four camera views)
each:     cut_sheet.py each SHEET COLSxROWS STEM FIRST HEIGHT[:FOOT] ...   (a height per picture;
          FOOT is where it touches the ground, as a part of its height, 0.85 by default)

fit:      cut_sheet.py fit SHEET STEM [VIEWS]             (same, but takes the place of the
          regular picture; VIEWS, e.g. 0132, names the view of each cell)

HEIGHT and WIDTH are native pixels (one tile is 128 wide).
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

# Pixels per native pixel; the closest zoom shows 4.4.
DETAIL = 3.5
OUT = Path(__file__).resolve().parents[2] / "assets" / "art"


def cells(sheet, cols, rows):
    w, h = sheet.width // cols, sheet.height // rows
    for r in range(rows):
        for c in range(cols):
            yield sheet.crop((c * w, r * h, (c + 1) * w, (r + 1) * h))


def trim(img):
    alpha = np.asarray(img)[..., 3] > 24
    ys, xs = np.where(alpha.sum(1) > 2)[0], np.where(alpha.sum(0) > 2)[0]
    return img.crop((xs[0], ys[0], xs[-1] + 1, ys[-1] + 1))


def shrink(img, k):
    """Resize with premultiplied alpha, so no halo appears at the edges."""
    size = (max(1, round(img.width * k)), max(1, round(img.height * k)))
    a = np.asarray(img).astype(np.float32) / 255
    a[..., :3] *= a[..., 3:]
    ch = [np.asarray(Image.fromarray(a[..., i]).resize(size, Image.LANCZOS)) for i in range(4)]
    a = np.clip(np.stack(ch, -1), 0, 1)
    a[..., :3] /= np.maximum(a[..., 3:], 1e-3)
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")


def save(img, name, ax, ay, height):
    OUT.mkdir(parents=True, exist_ok=True)
    img.save(OUT / f"{name}.webp", quality=90, method=5)
    (OUT / f"{name}.txt").write_text(f"{ax:.1f} {ay:.1f} {height:.2f}\n", newline="\n")
    print(name, img.size, f"{ax:.1f} {ay:.1f} {height:.2f}")


def trees(path, grid, height, stem, first=1):
    cols, rows = map(int, grid.split("x"))
    cut = [trim(c) for c in cells(Image.open(path).convert("RGBA"), cols, rows)]
    k = DETAIL * float(height) / max(c.height for c in cut)
    for i, img in enumerate(cut):
        img = shrink(img, k)
        a = np.asarray(img)[..., 3]
        foot = np.where(a[-max(3, img.height // 40):].sum(0) > 200)[0]
        save(img, f"{stem}.v{int(first) + i}", foot.mean(), img.height - 2, img.height / DETAIL)


def each(path, grid, stem, first, *sizes):
    cols, rows = map(int, grid.split("x"))
    cut = [trim(c) for c in cells(Image.open(path).convert("RGBA"), cols, rows)]
    for i, (img, size) in enumerate(zip(cut, sizes, strict=True)):
        height, _, foot = size.partition(":")
        img = shrink(img, DETAIL * float(height) / img.height)
        foot = float(foot or 0.85) * img.height
        save(img, f"{stem}.v{int(first) + i}", img.width / 2, foot, float(height))


def building(path, width, stem):
    cut = [trim(c) for c in cells(Image.open(path).convert("RGBA"), 2, 2)]
    widest = max(c.width for c in cut)
    for r, img in enumerate(cut):
        img = shrink(img, min(1.0, DETAIL * float(width) / widest))
        k = float(width) / (widest * min(1.0, DETAIL * float(width) / widest))
        # The base is a rectangle seen at 2:1, so its middle lies a quarter width above the front.
        save(img, f"{stem}.r{r}", img.width / 2, img.height - img.width / 4, img.height * k)


def fit(path, stem, views="0123"):
    boxes = {}
    for line in Path(__file__).with_name("boxes.tsv").read_text().splitlines():
        if line.startswith(stem.split(".")[0] + "\t"):
            _, r, *box = line.split("\t")
            boxes[int(r)] = list(map(int, box))
    cut = [trim(c) for c in cells(Image.open(path).convert("RGBA"), 2, 2)]
    # One scale for all views, so the building keeps its size when the map turns.
    native = sum(b[2] for b in boxes.values()) / sum(c.width for c in cut)
    k = min(1.0, native * DETAIL, 800 * native / max(max(c.size) * native for c in cut))
    for r, img in zip(map(int, views), cut):
        x, y, w, h = boxes[r]
        img = shrink(img, k)
        n = native / k
        save(img, f"{stem}.r{r}", img.width / 2 - (x + w / 2) / n, img.height - (y + h) / n, img.height * n)


{"trees": trees, "each": each, "building": building, "fit": fit}[sys.argv[1]](*sys.argv[2:])
