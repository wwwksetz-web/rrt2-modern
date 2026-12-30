"""python pack.py RAW_DIRECTORY [model ...] — pack and verify, then draw proofs."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw

raw = Path(sys.argv[1])
dest = Path(__file__).resolve().parents[3] / 'assets/art/bridges'
dest.mkdir(exist_ok=True, parents=True)
layered = ['wood1', 'steel1', 'steel2', 'stone1', 'stone2']
models = layered + ['arch', 'end', 'mast1', 'mast2']
sprites = {}


def pack(stem):
    image = Image.open(raw/(stem+'.png')).convert('RGBA')
    ox, oy = map(float, (raw/(stem+'.origin')).read_text().split())
    # Side-on bays meet at an integer pixel boundary. Remove the filter fringe
    # at internal cuts so alpha compositing cannot expose water through the pier.
    for side in {'arch.d2': (-1, 1), 'end.d2': (1,), 'end.d6': (-1,)}.get(stem, ()):
        cut = round(ox + side*224)
        edge = cut - int(side > 0)
        inner = edge-side
        image.paste(image.crop((inner, 0, inner+1, image.height)), (edge, 0))
        left, right = (0, cut) if side < 0 else (cut, image.width)
        image.paste((0, 0, 0, 0), (left, 0, right, image.height))
    l, t, r, b = image.getchannel('A').getbbox()
    assert min(l, t, image.width-r, image.height-b) >= 3, stem
    l, t = l-3, t-3
    sprite = image.crop((l, t, r+3, b+3))
    assert max(sprite.size) <= 1000, stem
    path = dest/(stem+'.webp')
    sprite.save(path, quality=90, method=5)
    meta = path.with_suffix('.txt')
    meta.write_text(f'{ox-l:.7f} {oy-t:.7f} {sprite.height/3.5:.7f}\n')
    x, y, height = map(float, meta.read_text().split())
    check = Image.open(path)
    density = check.height/height
    assert abs(density-3.5) < 1e-6
    assert abs(x/density*3.5+l-ox) < 1e-5 and abs(y/density*3.5+t-oy) < 1e-5
    alpha = check.getchannel('A')
    assert alpha.tobytes() == sprite.getchannel('A').tobytes()
    a, b, c, d = alpha.getbbox()
    assert min(a, b, check.width-c, check.height-d) > 0
    sprites[stem] = check, x, y


def place(canvas, stem, x, y):
    im, ax, ay = sprites[stem]
    canvas.alpha_composite(im, (round(x-ax), round(y-ay)))


def parts(m, h):
    return [f'{m}.d{h}'+p for p in (['.back', '.front'] if m in layered else [''])]


def proofs():
    sheet = Image.new('RGBA', (1480, 1740), '#61794c')
    pen = ImageDraw.Draw(sheet)
    for i, m in enumerate(models):
        for h in range(4 if i < 6 else 8):
            x = h*(370 if i < 6 else 185)
            y = i*245 if i < 5 else 1225+(i-5)*128
            w, height = (370, 245) if i < 5 else (370 if i == 5 else 185, 128)
            tile = Image.new('RGBA', (1040, 850))
            for stem in parts(m, h):
                place(tile, stem, 520, 425)
            tile = tile.crop(tile.getbbox())
            tile.thumbnail((w-10, height-21), Image.Resampling.LANCZOS)
            sheet.alpha_composite(tile, (x+(w-tile.width)//2, y+15+(height-15-tile.height)//2))
            pen.text((x+7, y+3), f'{m}  d{h}', fill='#f1edcf')
    sheet.convert('RGB').save(raw/'sheet.png')
    joined = Image.new('RGBA', (2320, 1930), '#467582')
    for h, cy, dx, dy in [(1, 415, 224, -112), (2, 935, 448, 0), (3, 1440, 224, 112)]:
        for j in sorted(range(-2, 3), key=lambda k: k*dy):
            stem = f'arch.d{h}' if abs(j) < 2 else f'end.d{h if j < 0 else h+4}'
            place(joined, stem, 1160+j*dx, cy+j*dy)
    joined.convert('RGB').save(raw/'joined.png')


for m in sys.argv[2:] or models:
    for h in range(4 if m in layered or m == 'arch' else 8):
        for stem in parts(m, h):
            pack(stem)
    print(m, 'verified')
if not sys.argv[2:]:
    assert len(sprites) == 68
    proofs()
    print('68 checked, total bytes', sum(p.stat().st_size for p in dest.glob('*')))
