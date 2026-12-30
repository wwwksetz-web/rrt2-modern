"""Station landscapes: crop each picture to the station window's shape and store it as WebP.

Usage: python import_station_backdrops.py FOLDER   (holding 1.jpeg .. 13.jpeg, in the order of
docs/art-prompts.md 61-73)
"""

import sys
from pathlib import Path

from PIL import Image

SIZE = (2048, 1138)
OUT = Path(__file__).resolve().parents[2] / "assets" / "art" / "scenes"

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for n in range(1, 14):
        im = Image.open(Path(sys.argv[1]) / f"{n}.jpeg").convert("RGB")
        h = round(im.width * SIZE[1] / SIZE[0])
        top = (im.height - h) // 2
        im = im.crop((0, top, im.width, top + h)).resize(SIZE, Image.LANCZOS)
        im.save(OUT / f"sdmbkg{n}.webp", quality=88, method=6)
