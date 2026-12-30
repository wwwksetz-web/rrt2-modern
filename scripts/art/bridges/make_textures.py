"""Tileable gravel for the track bed (one picture = one 90.51 unit tile), like the painted track.

    python make_textures.py   ->  scripts/art/bridges/textures/gravel.png
"""
from pathlib import Path
import numpy as np
from PIL import Image

N = 1024
rng = np.random.default_rng(7)
g = (np.arange(N) + 0.5) / N
X, Y = np.meshgrid(g, g)


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def noise(cells):
    v = rng.uniform(-1, 1, (cells, cells))
    a, b = X * cells, Y * cells
    i, j = a.astype(int), b.astype(int)
    f, e = a - i, b - j
    f, e = f * f * (3 - 2 * f), e * e * (3 - 2 * e)
    w = lambda p, q: v[q % cells, p % cells]
    return (w(i, j) * (1 - f) + w(i + 1, j) * f) * (1 - e) + (w(i, j + 1) * (1 - f) + w(i + 1, j + 1) * f) * e


def gravel(k=74):
    px = (np.arange(k)[None, :] + rng.uniform(0.08, 0.92, (k, k))) / k
    py = (np.arange(k)[:, None] + rng.uniform(0.08, 0.92, (k, k))) / k
    tone = rng.uniform(0.62, 1.18, (k, k))
    hue = rng.uniform(-1, 1, (k, k))
    cx, cy = (X * k).astype(int), (Y * k).astype(int)
    d1 = np.full((N, N), 9.0)
    d2 = d1.copy()
    t = np.zeros((N, N)); h = t.copy(); dx1 = t.copy(); dy1 = t.copy()
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            ix, iy = (cx + ox) % k, (cy + oy) % k
            dx = (X - px[iy, ix] + 0.5) % 1 - 0.5
            dy = (Y - py[iy, ix] + 0.5) % 1 - 0.5
            d = np.hypot(dx, dy) * k
            near = d < d1
            d2 = np.where(near, d1, np.minimum(d2, d))
            t = np.where(near, tone[iy, ix], t)
            h = np.where(near, hue[iy, ix], h)
            dx1 = np.where(near, dx * k, dx1)
            dy1 = np.where(near, dy * k, dy1)
            d1 = np.where(near, d, d1)
    gap = step(0.02, 0.28, d2 - d1)
    light = 1 + 0.30 * (dx1 * 0.35 - dy1)
    col = np.stack([0.50 + 0.035 * h, 0.462 + 0.01 * h, 0.405 - 0.03 * h], -1)
    return col * (t * light * (0.52 + 0.48 * gap))[..., None]


rgb = gravel() * (1 + 0.10 * noise(5))[..., None]
out = Path(__file__).parent / 'textures'
out.mkdir(exist_ok=True)
Image.fromarray((np.clip(rgb, 0, 1) * 255 + .5).astype(np.uint8)).save(out / 'gravel.png')
print('gravel.png', rgb.mean((0, 1)))
