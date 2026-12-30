"""Paint the high-resolution track: 50 shapes, single and double, in one sheet of 10 columns.

The centre lines are those of the game's track shapes, so trains run on the rails: straight pieces
through the middle of the tile, curves as quadratic Bezier curves bent at the middle.

    python paint_track.py <ground_map.rs> <timber.png> <out.png> [side]
"""
import re
import sys

import numpy as np
from PIL import Image

src, timber_path, out = sys.argv[1:4]
SIDE = int(sys.argv[4]) if len(sys.argv) > 4 else 320
SS = 2
N = SIDE * SS
GAUGE = 5 / 64  # half the distance between the rails
APART = 12 / 64  # from the middle to each of two tracks
PITCH = 11  # sleepers along one tile

text = open(src, encoding="utf8").read()
text = text[text.index("pub const TRACK_RECORDS") :]
MASKS = [int(a) for a, _ in re.findall(r"\((\d+), (\d+)\)", text[: text.index("];")])]
assert len(MASKS) == 50

DIRS = np.array([(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)]) / 2.0
C = np.array([0.5, 0.5])
g = (np.arange(N) + 0.5) / N
X, Y = np.meshgrid(g, g)
timber = np.asarray(Image.open(timber_path).convert("RGB").resize((1024, 1024)), np.float32) / 255
rng = np.random.default_rng(7)


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def gravel():
    """Seamless stones: colour, light and gaps from the nearest of scattered points."""
    k = 74
    px = (np.arange(k)[None, :] + rng.uniform(0.08, 0.92, (k, k))) / k
    py = (np.arange(k)[:, None] + rng.uniform(0.08, 0.92, (k, k))) / k
    tone = rng.uniform(0.62, 1.18, (k, k))
    hue = rng.uniform(-1, 1, (k, k))
    cx, cy = (X * k).astype(int), (Y * k).astype(int)
    d1 = np.full((N, N), 9.0)
    d2 = d1.copy()
    t = np.zeros((N, N))
    h = t.copy()
    dx1 = t.copy()
    dy1 = t.copy()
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


def noise(cells):
    v = rng.uniform(-1, 1, (cells, cells))
    a = X * cells
    b = Y * cells
    i, j = a.astype(int), b.astype(int)
    f, e = a - i, b - j
    f, e = f * f * (3 - 2 * f), e * e * (3 - 2 * e)
    w = lambda p, q: v[q % cells, p % cells]
    return (w(i, j) * (1 - f) + w(i + 1, j) * f) * (1 - e) + (w(i, j + 1) * (1 - f) + w(i + 1, j + 1) * f) * e


GRAVEL = gravel()
ROUGH = 0.5 * noise(9) + 0.3 * noise(23) + 0.35 * noise(61)
MOTTLE = noise(5)


def track_path(a, b, stop=0.02):
    """Distance along and sideways from the line between edges `a` and `b` (`b` None: a stub that
    ends `stop` before the middle)."""
    p0 = C + DIRS[a]
    p2 = C + (DIRS[b] if b is not None else DIRS[a] / np.hypot(*DIRS[a]) * stop)
    t = np.linspace(0, 1, 161)[:, None]
    p1 = C if b is not None else (p0 + p2) / 2
    pts = (1 - t) ** 2 * p0 + 2 * t * (1 - t) * p1 + t**2 * p2
    unit = lambda v: v / np.hypot(*v)
    pre = p0 - unit(p1 - p0) * np.linspace(0.55, 0.01, 24)[:, None]
    pts = np.vstack([pre, pts])
    start = len(pre)
    if b is not None:
        pts = np.vstack([pts, p2 + unit(p2 - p1) * np.linspace(0.01, 0.55, 24)[:, None]])
    seg = np.diff(pts, axis=0)
    length = np.hypot(seg[:, 0], seg[:, 1])
    at = np.concatenate([[0], np.cumsum(length)])
    total = at[start + 160] - at[start]
    unit_seg = seg / length[:, None]
    if b is None or (a - b) % 8 == 4:
        # One straight line.
        ux, uy = unit_seg[start]
        raw = (X - p0[0]) * ux + (Y - p0[1]) * uy
        side = (X - p0[0]) * -uy + (Y - p0[1]) * ux
        beyond = np.maximum(raw - total, 0)
        along = np.minimum(raw, total) if b is None else raw
    else:
        # Nearest piece on a coarse grid, then the best of its neighbours for every pixel.
        q = 8
        gx, gy = X[q // 2 :: q, q // 2 :: q], Y[q // 2 :: q, q // 2 :: q]
        mid = (pts[:-1] + pts[1:]) / 2
        coarse = np.argmin((gx[..., None] - mid[:, 0]) ** 2 + (gy[..., None] - mid[:, 1]) ** 2, -1)
        coarse = np.repeat(np.repeat(coarse, q, 0), q, 1)
        best = np.full((N, N), 9.0)
        along = np.zeros((N, N))
        side = np.zeros((N, N))
        for shift in range(-5, 6):
            i = np.clip(coarse + shift, 0, len(seg) - 1)
            ux, uy = unit_seg[i, 0], unit_seg[i, 1]
            rx, ry = X - pts[i, 0], Y - pts[i, 1]
            along_piece = np.clip(rx * ux + ry * uy, 0, length[i])
            d = np.hypot(rx - ux * along_piece, ry - uy * along_piece)
            m = d < best
            best = np.where(m, d, best)
            along = np.where(m, at[i] + along_piece - at[start], along)
            side = np.where(m, np.sign(ry * ux - rx * uy) * d, side)
    over = beyond if b is None else np.zeros((N, N))
    return along, side, total, over


def shape(mask):
    on = [i for i in range(8) if mask >> i & 1]
    gap = lambda a, b: min((a - b) % 8, (b - a) % 8)
    straight = [(a, b) for a in on for b in on if a < b and gap(a, b) == 4]
    bent = [(a, b) for a in on for b in on if a < b and gap(a, b) == 3]
    if len(on) == 4:
        bent = []
    used = {d for p in straight + bent for d in p}
    return bent, straight, [(a, None) for a in on if a not in used]


def over(rgb, alpha, colour, cover):
    cover = cover[..., None]
    return colour * cover + rgb * (1 - cover), alpha + (1 - alpha) * cover[..., 0]


def paint(mask, double):
    bent, straight, stubs = shape(mask)
    aa = 1.0 / N
    lines = []
    for a, b in bent + stubs + straight:
        # At a T the side line stops short of the sleepers of the other one.
        stop = 0.01 if not straight else 0.42 if double else 0.225
        along, side, total, beyond = track_path(a, b, stop)
        for off in (-APART, APART) if double else (0.0,):
            lines.append((along, side - off, total, beyond, (a, b)))
    # Gravel bed with a ragged foot.
    bed = np.zeros((N, N))
    near = np.full((N, N), 9.0)
    for along, d, _, beyond, _ in lines:
        far = np.hypot(np.abs(d), beyond)
        near = np.minimum(near, far)
    bed = 1 - step(0.205, 0.255, near + ROUGH * 0.035)
    oil = 0.80 + 0.20 * step(0.02, 0.13, near)
    foot = 1 - 0.28 * step(0.17, 0.25, near)
    rgb = GRAVEL * (oil * foot * (1 + 0.10 * MOTTLE))[..., None]
    alpha = bed.copy()
    # Sleepers, straight lines last so that they lie on top in switches.
    for n, (along, d, total, beyond, key) in enumerate(lines):
        count = max(1, round(total * PITCH))
        if key[1] is None:
            pitch = 1 / PITCH if key[0] % 2 == 0 else np.sqrt(2) / round(np.sqrt(2) * PITCH)
        else:
            pitch = total / count
        cell = np.floor(along / pitch)
        local = (along / pitch - cell - 0.5) * pitch
        salt = (cell.astype(int) * 37 + n * 101) % 1024
        jitter = ((salt * 13) % 17) / 17 - 0.5
        half = 0.137 + 0.008 * jitter
        inside = np.minimum(half - np.abs(d), 0.0215 - np.abs(local + jitter * 0.004))
        inside = np.where(beyond > 0, -1, inside)
        shade = step(-0.014, 0.004, inside)
        rgb = rgb * (1 - 0.62 * shade)[..., None]
        u = ((d + 0.14) * 1500 + salt * 7).astype(int) % 1024
        v = ((local + 0.03) * 1500 + salt * 61).astype(int) % 1024
        wood = timber[v, u]
        grey = wood.mean(-1, keepdims=True)
        wood = (0.55 * wood + 0.45 * grey) / timber.mean()
        tone = 0.27 + 0.07 * (((salt * 29) % 23) / 23 - 0.5)
        bevel = 0.72 + 0.28 * step(0, 0.006, inside)
        wood = np.clip(wood, 0.45, 1.6) * np.array([1.08, 0.96, 0.82]) * (tone * bevel)[..., None]
        rgb, alpha = over(rgb, alpha, wood, step(-aa, aa, inside))
        # Iron chairs under the rails.
        r = np.abs(np.abs(d) - GAUGE)
        chair = np.minimum(0.022 - r, 0.0135 - np.abs(local + jitter * 0.004))
        chair = np.where(beyond > 0, -1, chair)
        rgb, alpha = over(rgb, alpha, np.array([0.21, 0.165, 0.135]), step(-aa, aa, chair) * 0.95)
    for along, d, total, beyond, key in lines:
        r = np.abs(np.abs(d) - GAUGE)
        live = beyond <= 0.0
        shade = (1 - step(0.010, 0.026, r)) * live
        rgb = rgb * (1 - 0.55 * shade * alpha)[..., None]
        foot = (1 - step(0.0125, 0.0125 + 2 * aa, r)) * live
        rgb, alpha = over(rgb, alpha, np.array([0.27, 0.19, 0.145]), foot)
        head = (1 - step(0.0070, 0.0070 + 2 * aa, r)) * live
        shine = 1 - step(0.0, 0.0062, r)
        steel = np.array([0.50, 0.505, 0.52]) + shine[..., None] * np.array([0.33, 0.33, 0.32])
        rgb, alpha = over(rgb, alpha, steel, head)
    rgba = np.dstack([np.clip(rgb, 0, 1) * alpha[..., None], alpha])
    rgba = rgba.reshape(SIDE, SS, SIDE, SS, 4).mean((1, 3))
    rgba[..., :3] /= np.maximum(rgba[..., 3:], 1e-4)
    return (np.clip(rgba, 0, 1) * 255 + 0.5).astype(np.uint8)


if __name__ == "__main__":
    pick = [int(m) for m in sys.argv[5].split(",")] if len(sys.argv) > 5 else MASKS
    jobs = [(m, d) for d in (False, True) for m in pick]
    cols = 10 if len(sys.argv) <= 5 else len(pick)
    sheet = Image.new("RGBA", (cols * SIDE, (len(jobs) + cols - 1) // cols * SIDE))
    for i, (m, d) in enumerate(jobs):
        sheet.paste(Image.fromarray(paint(m, d)), (i % cols * SIDE, i // cols * SIDE))
    sheet.save(out)
