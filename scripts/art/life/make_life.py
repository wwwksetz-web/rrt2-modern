"""Draws the animals and people of the enhanced map: one sprite sheet, `assets/art/life.png`.

Every figure is a set of soft-blended ellipsoids and capsules, seen from 30 degrees above, in eight
directions. Needs numpy and Pillow.  python make_life.py OUT.png [first_row last_row]

Sheet: 16 columns of 96 px cells; list row r (see ROWS) is at sheet row r // 2, columns
8 * (r % 2) + direction. Direction 0 looks away from the viewer, then clockwise. The feet stand on
(48, 72) of the cell, a bird's body is at (48, 48). 24.136 px per metre.
"""

import math
import sys

import numpy as np
from PIL import Image

CELL, PPM, SS = 96, 24.136, 2
C30, S30 = math.cos(math.radians(30)), 0.5
VIEW = np.array([0.0, C30, -S30])  # into the screen
UP = np.array([0.0, S30, C30])
SUN = np.array([0.62, -0.38, 0.69])
SUN /= np.linalg.norm(SUN)


def rgb(h):
    v = np.array([int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)])
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


class Figure:
    """Parts in metres: x to the right of the figure, y forward, z up."""

    def __init__(self, blend=0.05):
        self.parts, self.blend, self.paint = [], blend, None

    def ball(self, c, r, col, pitch=0.0):
        self.parts.append(("e", np.array(c, float), np.array(r, float), rgb(col), pitch))

    def limb(self, a, b, ra, rb, col):
        self.parts.append(("c", np.array(a, float), np.array(b, float), rgb(col), (ra, rb)))

    def dist(self, p):
        """Blended distance and the colour of the nearest part."""
        d = np.full(len(p), 9.0)
        near = np.full(len(p), 9.0)
        idx = np.zeros(len(p), int)
        k = self.blend
        for i, (kind, a, b, _, e) in enumerate(self.parts):
            if kind == "e":
                q = p - a
                if e:
                    c, s = math.cos(e), math.sin(e)
                    q = np.stack([q[:, 0], q[:, 1] * c + q[:, 2] * s, q[:, 2] * c - q[:, 1] * s], 1)
                k0 = np.linalg.norm(q / b, axis=1)
                k1 = np.linalg.norm(q / (b * b), axis=1)
                v = np.where(k0 < 1e-4, -b.min(), k0 * (k0 - 1) / np.maximum(k1, 1e-6))
            else:
                ab = b - a
                t = np.clip((p - a) @ ab / max(ab @ ab, 1e-9), 0, 1)
                v = np.linalg.norm(p - a - t[:, None] * ab, axis=1) - (e[0] + (e[1] - e[0]) * t)
            idx = np.where(v < near, i, idx)
            near = np.minimum(near, v)
            h = np.maximum(k - np.abs(d - v), 0) / k
            d = np.minimum(d, v) - h * h * k / 4
        return d, idx

    def render(self, direction, bird):
        n = CELL * SS
        yaw = -direction * math.pi / 4
        c, s = math.cos(yaw), math.sin(yaw)

        def to_model(v):
            return np.stack([v[..., 0] * c + v[..., 1] * s, v[..., 1] * c - v[..., 0] * s, v[..., 2]], -1)

        px = (np.arange(n) + 0.5) / SS
        gx, gy = np.meshgrid((px - 48) / PPM, ((48 if bird else 72) - px) / PPM)
        o = gx[..., None] * np.array([1.0, 0, 0]) + gy[..., None] * UP - VIEW * 5
        o = to_model(o.reshape(-1, 3))
        ray, sun, eye = (to_model(v[None])[0] for v in (VIEW, SUN, UP))
        t = np.zeros(len(o))
        hit = np.zeros(len(o), bool)
        live = np.arange(len(o))
        for _ in range(48):
            d, _i = self.dist(o[live] + t[live, None] * ray)
            done = d < 0.004
            hit[live[done]] = True
            t[live] += np.maximum(d, 0.002) * 0.85
            live = live[~done & (t[live] < 10)]
            if not len(live):
                break
        out = np.zeros((n * n, 4))
        ix = np.nonzero(hit)[0]
        if len(ix):
            p = o[ix] + t[ix, None] * ray
            e = 0.012
            grad = [self.dist(p + e * a)[0] - self.dist(p - e * a)[0] for a in np.eye(3)]
            nrm = np.stack(grad, 1)
            nrm /= np.maximum(np.linalg.norm(nrm, axis=1), 1e-9)[:, None]
            col = np.array([q[3] for q in self.parts])[self.dist(p)[1]]
            if self.paint:
                col = self.paint(p, col, self.dist(p)[1])
            shade = np.zeros(len(ix))
            step = np.full(len(ix), 0.06)
            lit = np.ones(len(ix))
            for _ in range(14):  # its own shadow
                d = self.dist(p + nrm * 0.02 + step[:, None] * sun)[0]
                lit = np.minimum(lit, np.clip(0.5 + d * 14 / (0.3 + step), 0, 1))
                step += np.clip(d, 0.04, 0.3)
            sunlit = np.maximum(nrm @ sun, 0) * lit
            sky = 0.5 + 0.5 * nrm[:, 2]
            rim = np.maximum(1 + nrm @ ray, 0) ** 2
            shade = (
                sunlit[:, None] * np.array([2.05, 1.88, 1.6])
                + sky[:, None] * np.array([0.42, 0.5, 0.62])
                + 0.1 * rim[:, None]
                + 0.08
            )
            out[ix, :3] = np.clip(col * shade * 0.7, 0, 1)
            out[ix, 3] = 1
        out = out.reshape(CELL, SS, CELL, SS, 4).mean((1, 3))
        a = out[..., 3:]
        lin = np.where(a > 0, out[..., :3] / np.maximum(a, 1e-6), 0)
        srgb = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.maximum(lin, 1e-9) ** (1 / 2.4) - 0.055)
        return np.clip(np.concatenate([srgb, a], -1) * 255 + 0.5, 0, 255).astype(np.uint8)


def beast(pose, sc, h, ln, w, leg, coat, legs, hoof, head, extra=None, paint=None, neck=0.45, blend=0.06):
    """A four-legged animal: h back height, ln half length, w half width, leg thickness."""
    f = Figure(blend * sc)
    belly = h * 0.5
    f.ball((0, 0, h * 0.74), (w, ln, h * 0.25), coat)
    f.ball((0, ln * 0.62, h * 0.76), (w * 0.95, ln * 0.42, h * 0.28), coat)
    f.ball((0, -ln * 0.62, h * 0.78), (w, ln * 0.42, h * 0.26), coat)
    phase = {"walk0": 0, "walk1": 1, "walk2": 2, "walk3": 3}.get(pose)
    for side in (-1, 1):
        for hind in (0, 1):
            y = (-0.74 if hind else 0.7) * ln
            x = side * w * 0.62
            sw = lift = 0.0
            if phase is not None:
                a = (phase + (0 if (side > 0) == bool(hind) else 2)) * math.pi / 2
                sw, lift = math.sin(a) * h * 0.2, max(math.cos(a), 0) * h * 0.09
            hoofp = (x, y + sw, 0.03 + lift)
            knee = (x, y + sw * 0.45 + (-0.02 if hind else 0.03) * h, belly * 0.5 + lift * 0.6)
            f.limb((x, y, h * 0.66), knee, leg * 1.9, leg * 1.05, coat)
            f.limb(knee, hoofp, leg, leg * 0.8, legs)
            f.limb(hoofp, (x, hoofp[1] + 0.03, hoofp[2]), leg, leg, hoof)
    chest = np.array([0, ln * 0.85, h * 0.86])
    graze = pose == "graze"
    if graze:
        top = np.array([0, ln * 0.85 + h * neck * 0.75, h * 0.32])
        tilt = -1.15
    else:
        bob = 0.015 * h * (phase or 0) % 2
        top = np.array([0, ln * 0.85 + h * neck * 0.62, h * 0.86 + h * neck * 0.8 + bob])
        tilt = -0.55
    f.limb(chest, top, w * 0.62, w * 0.4, coat)
    head(f, top, tilt)
    if extra:
        extra(f, top, tilt, graze)
    f.paint = paint
    return f


def along(top, tilt, d, x=0.0, u=0.0):
    """A point d in front of the head's centre, u above its axis."""
    c, s = math.cos(tilt), math.sin(tilt)
    return (x, top[1] + d * c - u * s, top[2] + d * s + u * c)


def cow(pose):
    white, black = "cbc4b6", "2b2724"

    def head(f, top, tilt):
        f.ball(along(top, tilt, 0.1), (0.15, 0.3, 0.17), black, tilt)
        f.ball(along(top, tilt, 0.36), (0.11, 0.12, 0.11), "d9a99a", tilt)
        for s in (-1, 1):
            f.ball(along(top, tilt, -0.08, s * 0.24, 0.05), (0.14, 0.05, 0.07), black)
            f.limb(along(top, tilt, -0.1, s * 0.1, 0.14), along(top, tilt, -0.06, s * 0.2, 0.3), 0.03, 0.015, "d8cba8")

    def extra(f, top, tilt, graze):
        f.ball((0, -0.5, 0.68), (0.17, 0.2, 0.13), "e0b0a2")
        f.limb((0, -1.0, 1.35), (0, -1.12, 0.62), 0.03, 0.05, black)

    def paint(p, col, i):
        body = i < 3
        v = np.sin(p[:, 1] * 4.1 + 1.0 + 1.2 * np.sin(p[:, 0] * 3.0)) + np.sin(p[:, 2] * 4.0 + p[:, 0] * 2.2 + p[:, 1] * 1.7)
        patch = (v > 0.1) & body
        return np.where(patch[:, None], rgb(black), col)

    return beast(pose, 1.25, 1.62, 1.02, 0.38, 0.075, white, white, "3a332c", head, extra, paint, 0.32)


def horse(pose):
    bay, dark = "7d4526", "2a1d16"

    def head(f, top, tilt):
        f.ball(along(top, tilt - 0.25, 0.14), (0.12, 0.34, 0.14), bay, tilt - 0.25)
        f.ball(along(top, tilt - 0.25, 0.4), (0.09, 0.1, 0.09), "4a2c1c")
        for s in (-1, 1):
            f.limb(along(top, tilt, -0.06, s * 0.07, 0.12), along(top, tilt, -0.08, s * 0.08, 0.27), 0.04, 0.015, bay)

    def extra(f, top, tilt, graze):
        a = np.array([0, 0.62, 1.68])
        for k in range(5):
            q = a + (np.array([0, top[1] - 0.12, top[2] + 0.1]) - a) * k / 4
            f.ball(q, (0.05, 0.13, 0.13), dark)
        f.limb((0, -1.05, 1.5), (0, -1.28, 1.15), 0.06, 0.1, dark)
        f.limb((0, -1.28, 1.15), (0, -1.3, 0.65), 0.1, 0.03, dark)

    return beast(pose, 1.25, 1.82, 0.98, 0.32, 0.07, bay, dark, "1d1713", head, extra, None, 0.46)


def sheep(pose):
    wool, face = "c6bda9", "3c3530"

    def head(f, top, tilt):
        f.ball(along(top, tilt, 0.06), (0.1, 0.2, 0.12), face, tilt)
        for s in (-1, 1):
            f.ball(along(top, tilt, -0.04, s * 0.15, 0.03), (0.09, 0.035, 0.05), face)

    def extra(f, top, tilt, graze):
        rng = np.random.default_rng(3)
        for _ in range(26):
            a, y = rng.uniform(-0.4, math.pi + 0.4), rng.uniform(-0.62, 0.55)
            f.ball((0.28 * math.cos(a), y, 0.68 + 0.24 * math.sin(a)), (0.13, 0.13, 0.12), wool)
        f.ball((0, -0.7, 0.72), (0.07, 0.1, 0.12), wool)

    return beast(pose, 1.0, 0.98, 0.6, 0.31, 0.045, wool, face, "221d1a", head, extra, None, 0.34, 0.05)


def deer(pose):
    red = "9a5a30"

    def head(f, top, tilt):
        f.ball(along(top, tilt, 0.08), (0.085, 0.23, 0.1), red, tilt)
        f.ball(along(top, tilt, 0.27), (0.055, 0.07, 0.055), "33241b")
        for s in (-1, 1):
            f.ball(along(top, tilt, -0.1, s * 0.16, 0.06), (0.1, 0.035, 0.05), red)

    def extra(f, top, tilt, graze):
        f.ball((0, -0.84, 1.18), (0.12, 0.09, 0.15), "e6dcc4")
        for s in (-1, 1):
            q = [along(top, tilt, d, s * x, u) for d, x, u in ((-0.06, 0.06, 0.1), (-0.24, 0.24, 0.36), (-0.12, 0.34, 0.66))]
            f.limb(q[0], q[1], 0.032, 0.028, "b79f74")
            f.limb(q[1], q[2], 0.028, 0.016, "b79f74")
            f.limb(along(top, tilt, -0.12, s * 0.13, 0.2), along(top, tilt, 0.12, s * 0.18, 0.36), 0.024, 0.014, "b79f74")
            f.limb(q[1], along(top, tilt, 0.04, s * 0.27, 0.52), 0.024, 0.014, "b79f74")

    return beast(pose, 1.0, 1.42, 0.78, 0.23, 0.045, red, "7a4626", "221a15", head, extra, None, 0.5, 0.05)


def person(pose, look):
    """Someone 1.25 times life size."""
    k = 1.25
    f = Figure(0.03)
    phase = {"walk0": 0, "walk1": 1, "walk2": 2, "walk3": 3}.get(pose)
    a = None if phase is None else phase * math.pi / 2
    sw = 0.0 if a is None else math.sin(a)
    lift = 0.0 if a is None else math.cos(a)
    old, woman = look.startswith("1880"), look.endswith("w")
    skin = "d9a582"
    coat = {"1880m": "34363d", "1880w": "7b3a4c", "1960m": "8fb0cc", "1960w": "b3322e"}[look]
    legs = {"1880m": "4a443e", "1880w": "7b3a4c", "1960m": "4c4a45", "1960w": skin}[look]
    shoe = "2a211c"

    def L(p, q, ra, rb, c):
        f.limb([v * k for v in p], [v * k for v in q], ra * k, rb * k, c)

    def B(c0, r, c):
        f.ball([v * k for v in c0], [v * k for v in r], c)

    for s in (-1, 1):
        y, up = s * sw * 0.26, max(s * lift, 0) * 0.08
        if look == "1880w":
            L((s * 0.07, y * 0.6, 0.05 + up), (s * 0.07, y * 0.6 + 0.09, 0.04 + up), 0.045, 0.04, shoe)
            continue
        thick = 0.055 if look == "1960w" else 0.075
        knee = (s * 0.09, y * 0.45 + 0.03 + up * 0.5, 0.48 + up * 0.4)
        L((s * 0.09, 0, 0.9), knee, thick * 1.15, thick, legs)
        L(knee, (s * 0.09, y, 0.08 + up), thick * 0.95, thick * 0.75, legs)
        L((s * 0.09, y, 0.05 + up), (s * 0.09, y + 0.12, 0.04 + up), 0.05, 0.045, shoe)
    if look == "1880w":
        for i in range(11):
            z = 0.13 + i * 0.08
            r = 0.34 - i * 0.02
            B((0, sw * 0.02, z), (r, r * 1.05, 0.17), coat)
    if look == "1960w":
        for i in range(7):
            B((0, 0, 0.62 + i * 0.05), (0.23 - i * 0.009, 0.2 - i * 0.009, 0.12), coat)
    if look == "1880m":  # the skirts of his coat
        B((0, -0.02, 0.86), (0.2, 0.15, 0.22), coat)
    B((0, 0, 1.2), (0.19, 0.125, 0.29), coat)
    B((0, 0, 1.38), (0.23, 0.12, 0.12), coat)
    if look == "1880w":  # shawl
        B((0, -0.02, 1.33), (0.26, 0.17, 0.16), "c9b48c")
    for s in (-1, 1):
        y = -s * sw * 0.2
        elbow = (s * 0.27, y * 0.4 - 0.02, 1.13)
        hand = (s * 0.26, y + 0.05, 0.88)
        short = look.startswith("1960")
        L((s * 0.22, 0, 1.4), elbow, 0.065, 0.055, "c9b48c" if look == "1880w" else coat)
        L(elbow, hand, 0.05, 0.042, skin if short else coat)
        B(hand, (0.05, 0.05, 0.06), skin)
    L((0, 0, 1.48), (0, 0.01, 1.58), 0.055, 0.055, skin)
    B((0, 0.02, 1.68), (0.1, 0.115, 0.135), skin)
    hair = {"1880m": "3a2a1e", "1880w": "5a3a22", "1960m": "4a3322", "1960w": "6a4326"}[look]
    B((0, -0.025, 1.72), (0.11, 0.115, 0.12), hair)
    if look == "1880m":
        B((0, 0, 1.77), (0.17, 0.19, 0.022), "1f1d20")
        B((0, 0, 1.84), (0.115, 0.125, 0.11), "1f1d20")
    if look == "1880w":
        B((0, -0.02, 1.76), (0.15, 0.15, 0.12), "e0d6be")
        B((0, 0.07, 1.8), (0.15, 0.06, 0.09), "e0d6be")
    if look == "1960w":
        B((0, -0.06, 1.64), (0.12, 0.09, 0.14), hair)
    return f


def bird(frame, gull):
    k = 1.9 if gull else 2.0
    half = (0.65 if gull else 0.47) * k
    white, back, tip = ("d6d3cc", "979fa5", "2c2d30") if gull else ("201f22", "26252a", "1b1a1d")
    f = Figure(0.03)
    f.ball((0, 0, 0), (0.085 * k, 0.24 * k, 0.08 * k), white)
    f.ball((0, 0.22 * k, 0.03 * k), (0.06 * k, 0.08 * k, 0.06 * k), white)
    f.limb((0, 0.28 * k, 0.025 * k), (0, 0.36 * k, 0.01 * k), 0.022 * k, 0.01 * k, "d9a33a" if gull else "6d6964")
    f.ball((0, -0.29 * k, 0.01 * k), (0.075 * k, 0.13 * k, 0.018 * k), white)
    a = [0.75, 0.42, 0.05, -0.42, -0.2, 0.35][frame]
    b = [0.45, 0.05, -0.1, -0.65, 0.25, 0.85][frame]
    for s in (-1, 1):
        r, out = np.array([s * 0.05 * k, 0.05 * k, 0.03 * k]), half * 0.48
        mid = r + np.array([s * out * math.cos(a), 0.05 * k, out * math.sin(a)])
        end = mid + np.array([s * out * math.cos(b), -0.1 * k, out * math.sin(b)])
        # A wing is a flat fan: rows of thin limbs from front to back.
        for j in range(5):
            v = -0.035 * k * j
            f.limb(r + [0, v, 0], mid + [0, v * 0.95, 0], 0.024 * k, 0.02 * k, back)
            q = mid + (end - mid) * (1 - 0.1 * j)
            m = mid + (q - mid) * 0.62
            f.limb(mid + [0, v * 0.95, 0], m + [0, v * 0.8, 0], 0.02 * k, 0.017 * k, back)
            f.limb(m + [0, v * 0.8, 0], q + [0, v * 0.45, 0], 0.017 * k, 0.012 * k, tip)
    return f


POSES = ["walk0", "walk1", "walk2", "walk3", "stand", "graze"]
ROWS = [(lambda m=m, p=p: m(p), False) for m in (cow, horse, sheep, deer) for p in POSES]
ROWS += [(lambda w=w, p=p: person(p, w), False) for w in ("1880m", "1880w", "1960m", "1960w") for p in POSES[:5]]
ROWS += [(lambda g=g, i=i: bird(i, g), True) for g in (True, False) for i in range(6)]


def main():
    lo, hi = (int(v) for v in sys.argv[2:4]) if len(sys.argv) > 3 else (0, len(ROWS))
    sheet = np.zeros((CELL * 28, CELL * 16, 4), np.uint8)
    for r in range(lo, hi):
        make, is_bird = ROWS[r]
        fig = make()
        for d in range(8):
            cell = fig.render(d, is_bird)
            a = cell[..., 3]
            edge = max(a[0].max(), a[-1].max(), a[:, 0].max(), a[:, -1].max())
            if edge or not a.any():
                print("row", r, "direction", d, "touches the edge" if edge else "is empty")
            y, x = r // 2 * CELL, (8 * (r % 2) + d) * CELL
            sheet[y : y + CELL, x : x + CELL] = cell
    Image.fromarray(sheet).save(sys.argv[1], optimize=True)


if __name__ == "__main__":
    main()
