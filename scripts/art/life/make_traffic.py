"""Draws what drives, sails, turns and smokes on the enhanced map: `assets/art/traffic.webp`.

Needs numpy, numba and Pillow.  python make_traffic.py OUT.png [part parts]
Directions as in make_life.py. The places on the sheet are in `traffic.rs`.
"""

import math
import sys

import numpy as np
from numba import njit
from PIL import Image

from make_life import SS, SUN, UP, VIEW, Figure, horse, rgb

W, H = 2816, 3744


class Model(Figure):
    """Figure with boxes, discs, cones and hulls, sharp edged."""

    def box(self, c, half, col, r=0.03, pitch=0.0):
        self.parts.append(("b", np.array(c, float), np.array(half, float) - r, rgb(col), (r, pitch)))

    def disc(self, c, radius, half, col, axis=0):
        self.parts.append(("d", np.array(c, float), np.array([radius, half]), rgb(col), axis))

    def cone(self, z0, z1, r0, r1, col, y=0.0, sides=0):
        self.parts.append(("k", np.array([0, y, 0.0]), np.array([z0, z1, r0, r1]), rgb(col), sides))

    def hull(self, half_l, half_w, top, col, bow=0.35):
        self.parts.append(("h", np.array([half_l, half_w, top]), np.array([bow, 0, 0]), rgb(col), 0))

    def table(self):
        """One row of numbers for every part: kind, centre, measures, extras, colour, sphere."""
        rows = []
        for kind, a, b, col, e in self.parts:
            r = np.zeros(18)
            r[1:4], r[11:14], r[14:17] = a, col, a
            if kind == "e":
                r[0], r[4:7], r[7], r[17] = 0, b, e, b.max()
            elif kind == "c":
                r[0], r[4:7], r[7], r[8] = 1, b, e[0], e[1]
                r[14:17], r[17] = (a + b) / 2, np.linalg.norm(b - a) / 2 + max(e)
            elif kind == "b":
                r[0], r[4:7], r[7], r[8], r[17] = 2, b, e[0], e[1], np.linalg.norm(b) + e[0]
            elif kind == "d":
                r[0], r[4:6], r[7], r[17] = 3, b, e, np.hypot(*b)
            elif kind == "k":
                r[0], r[4:8], r[8] = 4, b, e
                z = (b[1] - b[0]) / 2
                r[14:17], r[17] = a + [0, 0, b[0] + z], math.hypot(max(b[2], b[3]) * 1.1, z)
            else:  # hull
                r[0], r[4], r[1:4] = 5, b[0], a
                r[14:17], r[17] = [0, 0, 0], math.sqrt(a[0] ** 2 + a[1] ** 2 + (1.4 * a[2]) ** 2)
            rows.append(r)
        return np.array(rows)

    def render(self, direction, cell, ppm, foot, far, floor=-1e9, angle=0.0):
        """`foot`: height of the model's origin in the cell; nothing below `floor` shows."""
        yaw = -direction * math.pi / 4
        c, s = math.cos(yaw), math.sin(yaw)

        def to_model(v):
            v = np.stack([v[..., 0] * c + v[..., 1] * s, v[..., 1] * c - v[..., 0] * s, v[..., 2]], -1)
            u, w = math.cos(angle), math.sin(angle)
            return np.stack([v[..., 0] * u + v[..., 2] * w, v[..., 1], v[..., 2] * u - v[..., 0] * w], -1)

        n = cell * SS
        px = (np.arange(n) + 0.5) / SS
        gx, gy = np.meshgrid((px - cell / 2) / ppm, (foot - px) / ppm)
        o = to_model((gx[..., None] * np.array([1.0, 0, 0]) + gy[..., None] * UP - VIEW * far).reshape(-1, 3))
        axes = to_model(np.stack([VIEW, SUN, np.array([0.0, 0, 1])]))
        out = shoot(self.table(), o, axes[0], axes[1], axes[2], 2.0 * far, floor, 1 / ppm)
        out = out.reshape(cell, SS, cell, SS, 4).mean((1, 3))
        a = out[..., 3:]
        lin = np.where(a > 0, out[..., :3] / np.maximum(a, 1e-6), 0)
        srgb = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.maximum(lin, 1e-9) ** (1 / 2.4) - 0.055)
        return np.clip(np.concatenate([srgb, a], -1) * 255 + 0.5, 0, 255).astype(np.uint8)


@njit(fastmath=True, cache=True)
def part_dist(r, x, y, z):
    k = r[0]
    px, py, pz = x - r[1], y - r[2], z - r[3]
    if k == 0:
        if r[7] != 0:
            c, s = math.cos(r[7]), math.sin(r[7])
            py, pz = py * c + pz * s, pz * c - py * s
        a = math.sqrt((px / r[4]) ** 2 + (py / r[5]) ** 2 + (pz / r[6]) ** 2)
        if a < 1e-4:
            return -min(r[4], r[5], r[6])
        b = math.sqrt((px / r[4] ** 2) ** 2 + (py / r[5] ** 2) ** 2 + (pz / r[6] ** 2) ** 2)
        return a * (a - 1) / b
    if k == 1:
        ax, ay, az = r[4] - r[1], r[5] - r[2], r[6] - r[3]
        t = (px * ax + py * ay + pz * az) / max(ax * ax + ay * ay + az * az, 1e-9)
        t = min(max(t, 0.0), 1.0)
        return math.sqrt((px - t * ax) ** 2 + (py - t * ay) ** 2 + (pz - t * az) ** 2) - r[7] - (r[8] - r[7]) * t
    if k == 2:
        if r[8] != 0:
            c, s = math.cos(r[8]), math.sin(r[8])
            py, pz = py * c + pz * s, pz * c - py * s
        a, b, c = abs(px) - r[4], abs(py) - r[5], abs(pz) - r[6]
        return math.sqrt(max(a, 0) ** 2 + max(b, 0) ** 2 + max(c, 0) ** 2) + min(max(a, b, c), 0) - r[7]
    if k == 3:
        if r[7] == 0:
            q, w = px, math.hypot(py, pz)
        else:
            q, w = pz, math.hypot(px, py)
        a, b = w - r[4], abs(q) - r[5]
        return min(max(a, b), 0) + math.hypot(max(a, 0), max(b, 0))
    if k == 4:
        z0, z1, r0, r1 = r[4], r[5], r[6], r[7]
        t = min(max((pz - z0) / (z1 - z0), 0.0), 1.0)
        w = math.hypot(px, py)
        if r[8] != 0:
            q = 2 * math.pi / r[8]
            w *= math.cos((math.atan2(py, px) + q / 2) % q - q / 2)
        side = (w - r0 - (r1 - r0) * t) * (z1 - z0) / math.hypot(z1 - z0, r1 - r0)
        return max(side, abs(pz - (z0 + z1) / 2) - (z1 - z0) / 2)
    # A ship: pointed at the bow, rounded at the stern, narrower below, with sheer.
    l, w, top = r[1], r[2], r[3]
    t = y / l
    fore = min(max((t - 1 + 2 * r[4]) / (2 * r[4]), 0.0), 1.0)
    aft = min(max((-t - 0.72) / 0.28, 0.0), 1.0)
    h = min(max(z / top, 0.0), 1.0)
    wide = w * (1 - fore**1.7) * math.sqrt(1 - 0.55 * aft * aft) * (0.82 + 0.18 * h)
    deck = top * (1 + 0.32 * min(max(t, 0.0), 1.0) ** 2 + 0.12 * min(max(-t, 0.0), 1.0) ** 2)
    return max(max(abs(x) - wide, abs(y) - l) * 0.8, abs(z) - deck)


@njit(fastmath=True, cache=True)
def nearest(parts, near, count, x, y, z):
    d, i = 1e9, -1
    for j in range(count):
        v = part_dist(parts[near[j]], x, y, z)
        if v < d:
            d, i = v, near[j]
    return d, i


@njit(fastmath=True, cache=True)
def along_ray(parts, near, ox, oy, oz, d, reach):
    """The parts whose sphere the ray comes close to."""
    n = 0
    for j in range(len(parts)):
        x, y, z = parts[j, 14] - ox, parts[j, 15] - oy, parts[j, 16] - oz
        t = x * d[0] + y * d[1] + z * d[2]
        if x * x + y * y + z * z - t * t < (parts[j, 17] + reach) ** 2:
            near[n] = j
            n += 1
    return n


@njit(fastmath=True, cache=True)
def shoot(parts, o, ray, sun, up, end, floor, px):
    out = np.zeros((len(o), 4))
    near = np.zeros(len(parts), np.int64)
    for k in range(len(o)):
        ox, oy, oz = o[k]
        n = along_ray(parts, near, ox, oy, oz, ray, 0.05)
        if n == 0:
            continue
        t, d, i = 0.0, 0.0, -1
        for _ in range(160):
            d, i = nearest(parts, near, n, ox + t * ray[0], oy + t * ray[1], oz + t * ray[2])
            if d < 0.15 * px or t > end:
                break
            t += max(d * 0.85, 0.1 * px)
        if d >= 0.15 * px or t > end:
            continue
        x, y, z = ox + t * ray[0], oy + t * ray[1], oz + t * ray[2]
        if x * up[0] + y * up[1] + z * up[2] < floor:
            continue
        e = 0.3 * px
        nx = nearest(parts, near, n, x + e, y, z)[0] - nearest(parts, near, n, x - e, y, z)[0]
        ny = nearest(parts, near, n, x, y + e, z)[0] - nearest(parts, near, n, x, y - e, z)[0]
        nz = nearest(parts, near, n, x, y, z + e)[0] - nearest(parts, near, n, x, y, z - e)[0]
        q = max(math.sqrt(nx * nx + ny * ny + nz * nz), 1e-9)
        nx, ny, nz = nx / q, ny / q, nz / q
        lit = 1.0
        a, b, c = x + nx * px, y + ny * px, z + nz * px
        n = along_ray(parts, near, a, b, c, sun, 12 * px)
        s = 1.5 * px
        for _ in range(40):
            v = nearest(parts, near, n, a + s * sun[0], b + s * sun[1], c + s * sun[2])[0]
            lit = min(lit, max(0.5 + v * 7 / (s + 4 * px), 0.0))
            s += max(v, 0.8 * px)
            if lit <= 0 or v > end:
                break
        sunlit = max(nx * sun[0] + ny * sun[1] + nz * sun[2], 0.0) * lit
        sky = 0.5 + 0.5 * (nx * up[0] + ny * up[1] + nz * up[2])
        rim = max(1 + nx * ray[0] + ny * ray[1] + nz * ray[2], 0.0) ** 2
        for j, (w, h) in enumerate(((2.05, 0.42), (1.88, 0.5), (1.6, 0.62))):
            out[k, j] = min(parts[i, 11 + j] * 0.7 * (sunlit * w + sky * h + 0.1 * rim + 0.08), 1.0)
        out[k, 3] = 1.0
    return out


def wheel(m, x, y, r, col="5b3a22", spokes=True):
    m.disc((x, y, r), r, 0.05, "2a2320")
    if spokes:
        m.disc((x + math.copysign(0.03, x), y, r), r * 0.84, 0.04, col)
    m.disc((x + math.copysign(0.05, x), y, r), r * 0.2, 0.06, "a58a5a" if spokes else "b9b6ae")


def team(m, step, y, n):
    """Horses in front of a wagon, the parts of the animal of make_life.py made smaller."""
    for x in [0.0] if n == 1 else [-0.55, 0.55]:
        h = horse(f"walk{(step + (x > 0)) % 4}")
        for kind, a, b, col, e in h.parts:
            s = 0.92
            a = a * s + [x, y, 0]
            if kind == "e":
                m.parts.append((kind, a, b * s, col, e))
            else:
                m.parts.append((kind, a, b * s + [x, y, 0], col, (e[0] * s, e[1] * s)))
        for side in (-1, 1) if n == 1 else (0,):
            m.limb((x + side * 0.4, y - 2.4, 0.85), (x + side * 0.36, y + 0.6, 1.0), 0.045, 0.04, "6b4a2c")


def driver(m, y, z, coat="34363d", hat="1f1d20"):
    m.ball((0, y, z + 0.35), (0.25, 0.18, 0.36), coat)
    m.limb((-0.13, y + 0.1, z + 0.08), (-0.13, y + 0.5, z - 0.02), 0.09, 0.08, "4a443e")
    m.limb((0.13, y + 0.1, z + 0.08), (0.13, y + 0.5, z - 0.02), 0.09, 0.08, "4a443e")
    m.limb((-0.24, y, z + 0.5), (-0.1, y + 0.42, z + 0.3), 0.07, 0.05, coat)
    m.limb((0.24, y, z + 0.5), (0.1, y + 0.42, z + 0.3), 0.07, 0.05, coat)
    m.ball((0, y + 0.02, z + 0.84), (0.12, 0.13, 0.15), "d9a582")
    m.disc((0, y, z + 0.93), 0.21, 0.02, hat, 2)
    m.disc((0, y, z + 1.0), 0.13, 0.08, hat, 2)


def cart(step):
    m = Model(0.03)
    team(m, step, 1.7, 1)
    m.box((0, -1.3, 0.95), (0.72, 1.15, 0.06), "8a6238")
    for x in (-0.72, 0.72):
        m.box((x, -1.3, 1.2), (0.04, 1.15, 0.24), "9a7044")
        wheel(m, x * 1.18, -1.5, 0.66)
    m.box((0, -2.42, 1.2), (0.72, 0.04, 0.24), "9a7044")
    m.box((0, -0.15, 1.2), (0.72, 0.04, 0.24), "8a6238")
    for x, y, r in ((-0.33, -1.9, 0.33), (0.33, -1.75, 0.36), (0.0, -1.2, 0.36), (-0.35, -0.9, 0.3)):
        m.ball((x, y, 1.27), (r, r, 0.34), "c0a678")
    driver(m, -0.45, 1.35, "6a5238", "b89a5c")
    return m


def coach(step):
    m = Model(0.03)
    team(m, step, 2.0, 2)
    m.box((0, -1.5, 1.35), (0.72, 0.95, 0.55), "6d2129", 0.12)
    m.box((0, -1.5, 1.93), (0.78, 1.05, 0.07), "221c1c", 0.06)
    m.box((0, -1.5, 0.82), (0.5, 1.5, 0.06), "2a2320")
    for x in (-0.73, 0.73):
        m.box((x, -1.5, 1.58), (0.02, 0.3, 0.2), "24313a", 0.01)
        m.box((x, -2.12, 1.58), (0.02, 0.18, 0.18), "24313a", 0.01)
        m.box((x, -0.88, 1.58), (0.02, 0.18, 0.18), "24313a", 0.01)
        m.box((x, -1.5, 1.28), (0.02, 0.9, 0.025), "c9a54c", 0.01)
        wheel(m, x * 1.12, -2.35, 0.6, "a8842e")
        wheel(m, x * 1.12, -0.35, 0.46, "a8842e")
    m.box((0, -0.3, 1.3), (0.6, 0.3, 0.08), "2a2320")
    driver(m, -0.35, 1.5)
    return m


def hay(step):
    m = Model(0.03)
    team(m, step, 2.2, 2)
    m.box((0, -1.6, 0.98), (0.8, 1.75, 0.07), "8a6238")
    rng = np.random.default_rng(5)
    m.box((0, -1.7, 1.55), (0.95, 1.55, 0.55), "a88444", 0.3)
    m.box((0, -1.7, 2.0), (0.7, 1.3, 0.4), "b08d4c", 0.3)
    for _ in range(26):
        x, y = rng.uniform(-0.85, 0.85), rng.uniform(-3.1, -0.3)
        m.ball((x, y, 2.3 - 0.45 * abs(x) + rng.uniform(-0.2, 0.05)), (0.3, 0.34, 0.16), rng.choice(["b39252", "a07f3e", "bb9c5e"]))
    for x in (-0.95, 0.95):
        wheel(m, x, -2.75, 0.62)
        wheel(m, x, -0.55, 0.5)
    driver(m, -0.12, 1.3, "7a3a2a", "b89a5c")
    return m


def tyres(m, x, ys, r):
    for y in ys:
        for s in (-1, 1):
            m.disc((s * x, y, r), r, 0.1, "1f1f21")
            m.disc((s * (x + 0.06), y, r), r * 0.55, 0.06, "b9b6ae")


def car20(col):
    m = Model(0.03)
    m.box((0, 1.0, 0.82), (0.42, 0.75, 0.3), col, 0.08)
    m.box((0, 1.77, 0.82), (0.36, 0.04, 0.28), "b8b4a6", 0.03)
    m.box((0, -0.55, 0.85), (0.74, 1.0, 0.34), col, 0.08)
    m.box((0, -0.55, 1.42), (0.7, 0.92, 0.3), "26343c", 0.06)
    m.box((0, -0.55, 1.75), (0.76, 1.02, 0.07), "24211f", 0.06)
    for y in (-1.5, -0.55, 0.4):
        for s in (-1, 1):
            m.box((s * 0.71, y, 1.42), (0.03, 0.06, 0.32), col)
    m.box((0, 0.0, 0.42), (0.78, 1.6, 0.06), "26221f")
    for s in (-1, 1):
        m.ball((s * 0.5, 1.78, 1.02), (0.13, 0.1, 0.13), "efe6c0")
        m.ball((s * 0.74, 1.35, 0.72), (0.17, 0.52, 0.1), "26221f")
        m.ball((s * 0.74, -1.3, 0.72), (0.17, 0.52, 0.1), "26221f")
    tyres(m, 0.72, (1.32, -1.3), 0.38)
    return m


def truck30():
    m = Model(0.03)
    m.box((0, 1.95, 0.95), (0.45, 0.65, 0.33), "3d5a45", 0.08)
    m.box((0, 0.95, 1.25), (0.78, 0.5, 0.65), "3d5a45", 0.08)
    m.box((0, 1.0, 1.6), (0.8, 0.42, 0.2), "26343c", 0.03)
    m.box((0, -1.25, 0.85), (0.92, 1.7, 0.1), "7a5632")
    for x in (-0.9, 0.9):
        m.box((x, -1.25, 1.2), (0.04, 1.7, 0.28), "94693c")
    m.box((0, -2.93, 1.2), (0.92, 0.04, 0.28), "94693c")
    for i in range(6):
        m.box((-0.42 + 0.84 * (i % 2), -2.4 + 1.05 * (i // 2), 1.32), (0.36, 0.42, 0.36), ["b08a55", "9c7646", "bd9862"][i % 3])
    for s in (-1, 1):
        m.ball((s * 0.55, 2.55, 1.1), (0.13, 0.1, 0.13), "efe6c0")
        m.ball((s * 0.78, 1.95, 0.8), (0.18, 0.5, 0.12), "26221f")
    tyres(m, 0.8, (1.95, -2.0), 0.45)
    return m


def car50(col, roof):
    m = Model(0.03)
    m.box((0, 0, 0.62), (0.86, 2.2, 0.27), col, 0.2)
    m.box((0, -1.55, 0.82), (0.8, 0.6, 0.14), col, 0.12)
    m.box((0, 1.4, 0.82), (0.76, 0.75, 0.13), col, 0.12)
    m.box((0, -0.25, 1.12), (0.7, 0.98, 0.24), "25343d", 0.14)
    m.box((0, -0.3, 1.36), (0.66, 0.78, 0.07), roof, 0.06)
    for s in (-1, 1):
        m.box((s * 0.68, -0.25, 1.12), (0.04, 0.05, 0.25), roof)
        m.box((s * 0.86, 0, 0.62), (0.015, 1.9, 0.03), "d8d8d4", 0.01)
        m.ball((s * 0.62, 2.14, 0.72), (0.14, 0.09, 0.13), "f2ecd2")
        m.ball((s * 0.66, -2.14, 0.76), (0.1, 0.08, 0.13), "b3251f")
    for y in (2.2, -2.2):
        m.box((0, y, 0.45), (0.85, 0.07, 0.08), "cfcfca")
    tyres(m, 0.78, (1.4, -1.35), 0.35)
    return m


def truck60():
    m = Model(0.03)
    m.box((0, 2.6, 1.25), (0.98, 0.7, 0.85), "b7422e", 0.14)
    m.box((0, 2.75, 1.68), (0.93, 0.6, 0.3), "26343c", 0.06)
    m.box((0, 2.55, 2.1), (0.95, 0.65, 0.08), "ded8c8", 0.06)
    m.box((0, -0.95, 1.75), (1.05, 2.75, 1.15), "d9d5c8", 0.06)
    m.box((0, -0.95, 1.45), (1.07, 2.77, 0.14), "b7422e", 0.02)
    m.box((0, 0, 0.6), (0.7, 3.2, 0.1), "26221f")
    for s in (-1, 1):
        m.ball((s * 0.7, 3.28, 0.85), (0.14, 0.08, 0.14), "f2ecd2")
    tyres(m, 0.9, (2.55, -1.6, -2.6), 0.48)
    return m


def bus():
    m = Model(0.03)
    m.box((0, 0, 1.2), (1.05, 3.6, 0.8), "2f6b86", 0.22)
    m.box((0, 0, 1.68), (1.07, 3.4, 0.27), "23323b", 0.1)
    m.box((0, 0, 2.05), (1.0, 3.5, 0.16), "e6dfca", 0.14)
    for s in (-1, 1):
        for y in np.arange(-2.7, 3.0, 0.9):
            m.box((s * 1.06, y, 1.68), (0.03, 0.06, 0.28), "e6dfca", 0.02)
        m.box((s * 1.06, 0, 1.3), (0.02, 3.4, 0.04), "e6dfca", 0.01)
        m.ball((s * 0.75, 3.58, 0.85), (0.14, 0.08, 0.14), "f2ecd2")
    tyres(m, 0.95, (2.35, -2.2), 0.48)
    return m


def sail(m, y0, y1, z0, z1, col, side=0.0, rake=0.0):
    """A sail as a thin bent plate along the ship, sheeted out to one side."""
    n = 7
    for i in range(n):
        f = (i + 0.5) / n
        y = y0 + (y1 - y0) * f
        out = side * math.sin(f * math.pi * 0.8)
        top = z0 + (z1 - z0) * (1 - rake * f)
        m.box((out, y, (z0 + top) / 2), (0.07, abs(y1 - y0) / n / 2 + 0.05, (top - z0) / 2), col, 0.04)


def smack():
    m = Model(0.05)
    m.hull(5.0, 1.55, 0.95, "3f3024", 0.4)
    m.box((0, -0.5, 1.0), (1.05, 3.3, 0.07), "a98455")
    m.box((0, -2.4, 1.3), (0.7, 0.8, 0.35), "e0d4b4", 0.08)
    m.limb((0, 1.1, 0.9), (0, 1.0, 10.0), 0.13, 0.07, "7a5632")
    m.limb((0, 0.9, 2.0), (1.1, -4.6, 2.2), 0.08, 0.06, "7a5632")
    sail(m, 0.8, -4.3, 2.2, 9.2, "a2482c", 0.8, 0.42)
    m.limb((0, 4.8, 1.3), (0, 6.6, 1.7), 0.09, 0.05, "7a5632")
    sail(m, 1.4, 6.0, 1.9, 8.3, "b0573a", 0.35, 0.93)
    m.ball((0.4, -3.8, 1.5), (0.25, 0.25, 0.5), "2f4a68")
    return m


def tall():
    m = Model(0.1)
    m.hull(20.0, 4.3, 3.2, "2b2623", 0.3)
    m.box((0, -1, 3.1), (3.6, 15.5, 0.15), "b08c5c")
    for s in (-1, 1):
        m.box((s * 4.0, -2, 2.7), (0.35, 13, 0.32), "d8c89c", 0.1)
    m.box((0, -14, 4.0), (2.4, 3.0, 1.0), "8a6238", 0.2)
    m.limb((0, 18, 4.2), (0, 27, 7.2), 0.45, 0.2, "7a5632")
    for y, top in ((11.5, 28), (0.5, 31), (-10.5, 26)):
        m.limb((0, y, 3), (0, y, top), 0.42, 0.2, "7a5632")
        z = 6.5
        for k, (w, h) in enumerate(((6.6, 6.4), (5.6, 5.6), (4.3, 4.6), (3.0, 3.6))):
            h *= top / 31
            for i in range(-3, 4):
                bulge = 1.3 * (1 - (i / 3.5) ** 2)
                m.box((i * w / 3.5, y + 0.5 + bulge, z + h / 2), (w / 7 + 0.12, 0.16, h / 2 - 0.2), "e6dcc0", 0.12)
            m.limb((-w, y + 0.4, z + h), (w, y + 0.4, z + h), 0.16, 0.16, "6b4a2c")
            z += h
    for k in range(3):
        a = np.array([0, 13 + 4.2 * k, 5 + 0.8 * k])
        m.limb(a, a + [0, -3.4, 13 - 2.5 * k], 0.9, 0.12, "e0d5b8")
    return m


def steamer():
    m = Model(0.1)
    m.hull(24.0, 4.2, 3.4, "25282c", 0.3)
    m.box((0, 0, 0.35), (4.4, 22, 0.35), "7c2a22", 0.05)
    m.parts[-1] = ("h", np.array([23.8, 4.16, 0.9]), np.array([0.3, 0, 0]), rgb("7c2a22"), 0)
    m.box((0, -1, 3.5), (3.7, 18.5, 0.15), "b7946a")
    m.box((0, -1.5, 4.8), (3.1, 9.0, 1.3), "e9e4d6", 0.15)
    m.box((0, -1.5, 6.3), (2.7, 7.5, 0.25), "c9b48c", 0.1)
    m.box((0, 5.0, 7.2), (2.5, 1.5, 1.1), "a4713c", 0.12)
    for s in (-1, 1):
        for y in np.arange(-9, 6.5, 1.7):
            m.box((s * 3.1, y, 4.9), (0.05, 0.42, 0.42), "26343c", 0.02)
    for y in (1.0, -5.0):
        m.limb((0, y, 6), (0, y - 0.9, 13.0), 1.15, 1.05, "b5482e")
        m.limb((0, y - 0.8, 12.2), (0, y - 0.95, 13.6), 1.17, 1.08, "1f1d1c")
    for y in (15, -15):
        m.limb((0, y, 3), (0, y - 1, 17), 0.3, 0.14, "8a6238")
    m.box((0, 16, 4.0), (1.7, 2.2, 0.45), "8a6238", 0.1)
    m.box((0, -16.5, 4.0), (1.7, 2.0, 0.45), "8a6238", 0.1)
    return m


def freighter():
    m = Model(0.1)
    m.hull(28.0, 5.0, 4.0, "35505e", 0.24)
    m.parts.append(("h", np.array([27.8, 4.96, 1.1]), np.array([0.24, 0, 0]), rgb("8c3026"), 0))
    m.box((0, 3, 4.1), (4.3, 19, 0.15), "8d5a44")
    m.box((0, -17, 6.8), (4.3, 5.0, 2.8), "ece8dc", 0.25)
    m.box((0, -14.5, 10.6), (4.6, 2.3, 1.2), "ece8dc", 0.2)
    m.box((0, -13.6, 10.9), (4.2, 1.6, 0.5), "26343c", 0.05)
    m.limb((0, -19.5, 9), (0, -20, 14.5), 1.5, 1.35, "c9772e")
    m.limb((0, -19.9, 13.6), (0, -20, 15), 1.52, 1.4, "22201f")
    for y in (-5, 4.5, 14):
        m.box((0, y, 4.8), (3.0, 3.3, 0.65), "b9a27a", 0.15)
    for y in (-0.3, 9.3):
        m.limb((0, y, 4), (0, y, 14), 0.4, 0.3, "d9b24a")
        for a in (-1, 1):
            m.limb((0, y, 6), (a * 1.8, y + a * 4.5, 12), 0.22, 0.16, "d9b24a")
    m.limb((0, 23, 5), (0, 23, 10), 0.25, 0.15, "ece8dc")
    return m


def barge():
    m = Model(0.06)
    m.hull(9.5, 2.3, 1.35, "4a3524", 0.22)
    m.box((0, 0.3, 1.5), (1.8, 5.6, 0.3), "3f5a48", 0.12)
    m.box((0, -6.6, 1.75), (1.6, 1.4, 0.55), "e0d4b4", 0.1)
    m.limb((0, 3.2, 1.2), (0, 3.0, 15.0), 0.2, 0.1, "7a5632")
    m.limb((0, 3.0, 2.6), (1.5, -6.4, 2.9), 0.12, 0.09, "7a5632")
    sail(m, 2.8, -6.0, 2.9, 13.8, "c8b48a", 1.2, 0.34)
    sail(m, 3.5, 9.0, 2.2, 12.2, "d2c09a", 0.4, 0.93)
    for s in (-1, 1):
        m.ball((s * 2.35, 0.6, 1.0), (0.14, 0.9, 1.1), "6b4a2c")
    return m


def mill():
    m = Model(0.05)
    m.cone(0, 2.6, 3.9, 3.7, "8a4a34", sides=8)
    m.cone(2.6, 10.2, 3.5, 2.05, "8d7348", sides=8)
    m.disc((0, 0, 2.75), 4.9, 0.12, "cbbfa2", 2)
    for i in range(16):
        a = i * math.pi / 8
        c, s = math.cos(a) * 4.8, math.sin(a) * 4.8
        m.limb((c, s, 2.8), (c, s, 3.6), 0.07, 0.07, "e4dcc6")
        b = a + math.pi / 8
        m.limb((c, s, 3.6), (math.cos(b) * 4.8, math.sin(b) * 4.8, 3.6), 0.06, 0.06, "e4dcc6")
        if i % 2:
            m.limb((c * 0.95, s * 0.95, 2.7), (c * 0.76, s * 0.76, 1.3), 0.08, 0.08, "4e3a26")
    m.disc((0, 0, 10.35), 2.35, 0.16, "e4dcc6", 2)
    m.ball((0, -0.2, 10.6), (2.15, 2.7, 1.9), "4f4636")
    m.box((0, 2.25, 11.2), (1.05, 0.25, 0.75), "3d6148", 0.05)
    m.limb((0, 1.8, 11.2), (0, 3.3, 11.2), 0.28, 0.25, "2a2320")
    for s in (-1, 1):
        m.limb((s * 1.5, -1.6, 10.6), (s * 0.3, -5.6, 4.4), 0.12, 0.12, "e4dcc6")
    for a in (0, 90, 180, 270):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        m.box((c * 3.62, s * 3.62, 1.1), (0.16 + 0.4 * abs(s), 0.16 + 0.4 * abs(c), 0.9), "2f5a44", 0.05)
        m.box((c * 2.95, s * 2.95, 5.6), (0.12 + 0.28 * abs(s), 0.12 + 0.28 * abs(c), 0.42), "ece6d4", 0.04)
    return m




def sails():
    m = Model(0.02)
    for k in range(4):
        dx, dz = [(0, 1), (1, 0), (0, -1), (-1, 0)][k]
        at = lambda r, o: (dx * r + dz * o, 0, dz * r - dx * o)
        half = lambda r, o: (abs(dx) * r + abs(dz) * o, 0.05, abs(dz) * r + abs(dx) * o)
        m.box(at(3.7, 0), tuple(np.array(half(3.7, 0.13)) + [0, 0.08, 0]), "5a3f28")
        for o in (0.62, 1.22):
            m.box(at(4.6, o), half(2.7, 0.05), "ded6c0", 0.02)
        for r in np.arange(1.95, 7.4, 0.6):
            m.box(at(r, 0.6), half(0.05, 0.66), "ded6c0", 0.02)
        m.box(at(4.6, 0.36), half(2.68, 0.27), "b9553a", 0.02)
        m.box(at(4.6, -0.24), half(2.7, 0.15), "e8e0ca", 0.02)
    m.ball((0, 0.1, 0), (0.4, 0.35, 0.4), "c9a54c")
    return m


def pump():
    m = Model(0.02)
    feet = [(x, y) for x in (-1, 1) for y in (-1, 1)]
    for i, (x, y) in enumerate(feet):
        m.limb((x * 1.3, y * 1.3, 0), (x * 0.18, y * 0.18, 9), 0.1, 0.07, "9aa0a0")
        for j in (1, 2):
            if abs(x - feet[i ^ j][0]) + abs(y - feet[i ^ j][1]) == 2 and i < i ^ j:
                u, v = feet[i ^ j]
                for z in (2.0, 4.2, 6.2):
                    k = 1.3 - 1.12 * z / 9
                    m.limb((x * k, y * k, z), (u * k, v * k, z), 0.05, 0.05, "8a9090")
                    l = 1.3 - 1.12 * (z + 2) / 9
                    m.limb((x * k, y * k, z), (u * l, v * l, z + 2), 0.035, 0.035, "8a9090")
    m.limb((0, 0.5, 9.1), (0, -2.0, 9.1), 0.12, 0.07, "6e7474")
    m.box((0, -2.7, 9.15), (0.03, 0.75, 0.55), "b7422e", 0.02)
    m.disc((2.6, 0.4, 0.45), 1.2, 0.45, "8c9494", 2)
    m.disc((2.6, 0.4, 0.9), 1.05, 0.03, "3f6a80", 2)
    return m


def rotor():
    m = Model(0.02)
    n = 12
    for i in range(n):
        a = i * 2 * math.pi / n
        c, s = math.cos(a), math.sin(a)
        m.limb((c * 0.55, 0, s * 0.55), (c * 1.7, 0.08, s * 1.7), 0.09, 0.2, "c4cac8" if i % 2 else "aab2b0")
    m.ball((0, 0, 0), (0.2, 0.2, 0.2), "6e7474")
    return m


def puff(tone, k):
    """Round and soft; every step is thinner."""
    v = (np.arange(64) + 0.5) / 32 - 1
    x, y = np.meshgrid(v, v)
    rng = np.random.default_rng(k + 9)
    d = np.zeros((64, 64))
    for _ in range(9):
        a, r = rng.uniform(0, 2 * math.pi), rng.uniform(0, 0.36)
        q = np.hypot(x - r * math.cos(a), y - r * math.sin(a)) / rng.uniform(0.4, 0.6)
        d = 1 - (1 - d) * (1 - 0.5 * np.clip(1 - q * q, 0, 1) ** 1.5)
    out = np.zeros((64, 64, 4), np.uint8)
    out[..., :3] = [(96, 90, 86), (205, 205, 204)][tone]
    out[..., 3] = 255 * d * [1.0, 0.86, 0.68, 0.48, 0.29, 0.13][k]
    return out


def jobs():
    """(maker, direction, x, y, cell, options), one for each picture."""
    out = []
    rows = [lambda s=s, w=w: w(s) for w in (cart, coach, hay) for s in range(4)]
    rows += [lambda: car20("7c2f2a"), truck30, lambda: car50("2f6f73", "e8e2d0"), lambda: car50("a33428", "a33428"), truck60, bus]
    for r, make in enumerate(rows):
        for d in range(8):
            out.append((make, d, (8 * (r % 2) + d) * 176, r // 2 * 176, 176, dict(ppm=20, foot=112, far=9)))
    for r, (make, scale) in enumerate(((smack, 3.1), (tall, 1.75), (steamer, 1.7), (freighter, 1.55), (barge, 2.4))):
        for d in range(8):
            out.append((make, d, d * 240, 1584 + r * 240, 240, dict(ppm=scale * 2.5, foot=165, far=40, floor=0.0)))
    for k in range(4):
        d = 2 * k + 1
        out.append((mill, d, 1920 + k % 2 * 288, 1584 + k // 2 * 288, 288, dict(ppm=12, foot=240, far=20)))
        out.append((pump, d, 2496 + k % 2 * 160, 1584 + k // 2 * 160, 160, dict(ppm=12, foot=136, far=14)))
        for f in range(6):
            i = k * 6 + f
            out.append((rotor, d, 1920 + i % 9 * 96, 2160 + i // 9 * 96, 96, dict(ppm=12, foot=48, far=4, angle=f * math.pi / 36)))
        for f in range(16):
            i = k * 16 + f
            out.append((sails, d, i % 14 * 192, 2784 + i // 14 * 192, 192, dict(ppm=12, foot=96, far=10, angle=f * math.pi / 32)))
    return out


def main():
    part, parts = (int(v) for v in sys.argv[2:4]) if len(sys.argv) > 3 else (0, 1)
    sheet = np.zeros((H, W, 4), np.uint8)
    for i, (make, d, x, y, cell, opt) in enumerate(jobs()):
        if i % parts != part:
            continue
        pic = make().render(d, cell, **opt)
        a = pic[..., 3]
        edge = max(a[0].max(), a[-1].max(), a[:, 0].max(), a[:, -1].max())
        if edge or not a.any():
            print("picture", i, "touches the edge" if edge else "is empty", flush=True)
        sheet[y : y + cell, x : x + cell] = pic
    if part == 0:
        for tone in range(2):
            for k in range(6):
                sheet[2448:2512, 1920 + (tone * 6 + k) * 64 :][:, :64] = puff(tone, k)
    Image.fromarray(sheet).save(sys.argv[1])


if __name__ == "__main__":
    main()
