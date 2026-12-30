"""Geometry of the bridges, viaduct bays and masts (track along +Y, centred on the origin).

Units: 1 unit = 1 native pixel (~0.1 m). Track bed z = 0, top of rail z = 1.5.
`near` is the x side (+1/-1) that faces the camera for the heading, 0 when neither does (d0).
"""
from math import ceil, floor, sin, cos, pi, sqrt
from geom import Geo, copy_layer

TILE = 90.51
GAUGE = 7.07
DOUBLE = (-16.97, 16.97)


def length_class(h):
    """Total length, bank length, sleeper pitch and phase for heading h."""
    if h % 2:
        return 3 * TILE, 45.0, TILE / 11, 0.0
    return 256.0, 30.0, 8.0, 4.0


def bay_length(h):
    return TILE if h % 2 else 128.0


# ---------------------------------------------------------------------------- track
def sleepers_rails(g, centres, y0, y1, pitch, phase, z=0.0, rails=True):
    k0 = ceil((y0 + 2.3 - phase) / pitch)
    k1 = floor((y1 - 2.3 - phase) / pitch)
    zt = z + .55
    for c in centres:
        for k in range(k0, k1 + 1):
            y = phase + k * pitch
            j = g.rng.uniform(-.5, .5)
            g.box(c + j * .5, y + j * .35, z + .275, 24.4 + g.rng.uniform(-.6, .6), 3.9, .55, 'sleeper')
            for s in (-1, 1):
                g.box(c + s * GAUGE, y + j * .35, zt + .13, 3.6, 2.4, .26, 'chair')
        if rails:
            for s in (-1, 1):
                x = c + s * GAUGE
                mid, ln = (y0 + y1) / 2, y1 - y0
                g.box(x, mid, zt + .13, 2.26, ln, .26, 'rail')
                g.box(x, mid, zt + .44, .7, ln, .4, 'rail')
                top = z + 1.5
                g.box(x, mid, (zt + .62 + top) / 2, 1.27, ln, top - zt - .62, 'rail_head')


def ragged(g, y, seed):
    r = g.rng
    if not hasattr(g, '_rag'):
        g._rag = {}
    if seed not in g._rag:
        g._rag[seed] = [(a, r.uniform(0, 2 * pi)) for a in (.95, .6, .35, .2)]
    w = sum(a * sin(y / f + p) for (a, p), f in zip(g._rag[seed], (6.1, 2.7, 1.25, .61)))
    return w + r.uniform(-.25, .25)


def bed(g, centres, y0, y1, clip=None, z=0.0, seed=0):
    """Gravel bed strip; ragged foot like the painted track unless clipped by walls."""
    rows = []
    n = max(2, int((y1 - y0) / .75))
    for i in range(n + 1):
        y = y0 + (y1 - y0) * i / n
        if clip:
            a, b = -clip, clip
        else:
            a = min(centres) - 20.8 - ragged(g, y, seed)
            b = max(centres) + 20.8 + ragged(g, y, seed + 1)
        rows.append((y, a, b))
    g.strip(rows, 'gravel', z)


def bank_track(g, centres, L, half, pitch, phase, inner=0.0):
    """Ordinary track on the banks plus rails/sleepers over the whole length."""
    for s in (-1, 1):
        a, b = sorted((s * (half - inner), s * L / 2))
        bed(g, centres, a, b, seed=10 + s)


# ---------------------------------------------------------------------------- shared masonry bits
def abutment(g, s, half, xw, seat_z, depth, base=-28.0):
    """Abutment at end s: seat block facing the gap plus a thin back wall under the track."""
    yb = s * half
    yf = s * (half - depth)
    lo, hi = sorted((yf, yb))
    g.box(0, (lo + hi) / 2, (base + seat_z) / 2, 2 * xw, hi - lo, seat_z - base, 'stone')
    lo2, hi2 = sorted((s * (half - 1.2), yb))
    g.box(0, (lo2 + hi2) / 2, seat_z / 2 - .15, 2 * xw, hi2 - lo2, -seat_z - .3, 'stone')
    # Coping over the seat, plinth at the foot, quoins at the corners.
    g.box(0, yf + s * .9, seat_z - .55, 2 * xw + 1.0, 2.6, 1.1, 'ashlar_lt')
    g.box(0, (lo + hi) / 2 - s * .6, base + 1.5, 2 * xw + 1.6, hi - lo + 1.2, 3.0, 'stone_dark')
    z = base + 3
    k = 0
    while z < seat_z - 1.2:
        hgt = min(2.8, seat_z - 1.1 - z)
        for x in (-1, 1):
            long = k % 2 == 0
            w = 5.0 if long else 2.8
            d = 2.8 if long else 5.0
            g.box(x * (xw - w / 2 + .25), yf + s * (d / 2 - .25), z + hgt / 2, w, d, hgt - .18, 'ashlar')
        z += hgt
        k += 1


def voussoirs(g, yc, a, r, zs, x0, x1, ring=3.0, count=19, key=True, mat='ashlar', proud=.0):
    """Ring of wedge blocks round a semi-elliptic arch, extruded from x0 to x1."""
    gap = .012
    for j in range(count):
        t0 = pi * j / count + gap
        t1 = pi * (j + 1) / count - gap
        big = key and j == count // 2
        rr = ring * (1.35 if big else (1.0 if j % 2 else 1.12))
        pts = []
        for t, rad in ((t0, 0), (t1, 0), (t1, rr), (t0, rr)):
            pts.append((yc + (a + rad) * cos(t), zs + (r + rad) * sin(t)))
        m = mat if g.rng.random() < .7 else (mat + '_lt' if mat == 'ashlar' else mat)
        e = .35 if big else proud
        xa, xb = (x0 - e, x1) if x0 > 0 else (x0, x1 + e)
        g.profile_x(pts, xa, xb, m)


def cutwater(g, xw, yc, half_w, tip, z0, z1, apex, side, cut=None, mat='pier'):
    """Pointed pier nose on face x = side*xw; cut='+'/'-' keeps only one half (bay ends)."""
    s = side
    a = (s * (xw - .1), yc - half_w)
    t = (s * (xw + tip), yc)
    b = (s * (xw - .1), yc + half_w)
    if cut == '-':      # keep y <= yc
        polys = [a, t, (s * (xw - .1), yc)]
    elif cut == '+':
        polys = [(s * (xw - .1), yc), t, b]
    else:
        polys = [a, t, b]
    g.prism([(x, y, z0) for x, y in polys], (0, 0, z1 - z0), mat)
    top = [(x, y, z1) for x, y in polys]
    ap = (s * (xw - .1), yc, apex)
    n = len(top)
    g.add(mat, top + [ap], [(i, (i + 1) % n, n) for i in range(n)])


# ---------------------------------------------------------------------------- wood1
def wood1(h, near):
    L, bank, pitch, phase = length_class(h)
    half = L / 2 - bank
    tl = half - 4
    g = Geo(11 + h)
    W, cw, ch = 19.0, 2.2, 3.6
    zb, zt = -7.3, 45.8
    n = 8
    ys = [-tl + 2 * tl * i / n for i in range(n + 1)]
    side_layer = lambda s: 'front' if s == near else 'back'
    for s in (-1, 1):
        g.layer = side_layer(s)
        x = s * W
        for dx in (-1.6, 1.6):
            g.box(x + dx, 0, zb, cw, 2 * tl + 3, ch, 'timber')
            g.box(x + dx, 0, zt, cw, 2 * tl + 3, ch, 'timber')
            for y in (ys[0], ys[-1]):
                g.box(x + dx, y, (zb + zt) / 2, cw, 3.0, zt - zb - ch, 'timber')
        for i in range(n):
            a, b = ys[i], ys[i + 1]
            main = (i < n / 2)
            lo, hi = zb + ch / 2 + .6, zt - ch / 2 - .6
            pairs = [((a + 1.6, lo), (b - 1.6, hi)), ((a + 1.6, hi), (b - 1.6, lo))]
            for k, ((y0, z0), (y1, z1)) in enumerate(pairs):
                brace = (k == 1) == main
                if brace:   # main brace: two timbers either side of the counter
                    for dx in (-1.05, 1.05):
                        g.beam((x + dx, y0, z0), (x + dx, y1, z1), 1.5, 'timber_dk', 2.6)
                else:
                    g.beam((x, y0, z0), (x, y1, z1), 1.6, 'timber_dk', 2.2)
            # Bolts where the braces cross, through both faces.
            g.rivets([(x + s * 2.0, (a + b) / 2 + dy, (zb + zt) / 2 + dz)
                      for dy in (-.8, .8) for dz in (-.8, .8)], (s, 0, 0), 'iron', .7)
        for i in range(n + 1):
            y = ys[i]
            for dy in ((-1.0, 1.0) if 0 < i < n else (s * 0,)):
                if 0 < i < n:
                    g.cyl((x, y + dy, zb - ch / 2 - .9), (x, y + dy, zt + ch / 2 + .9), .48, 'iron', 6)
            if 0 < i < n:
                for zz, sg in ((zt + ch / 2 + .3, 1), (zb - ch / 2 - .3, -1)):
                    g.box(x, y, zz, 5.2, 3.8, .6, 'iron')
                    for dy in (-1.0, 1.0):
                        g.box(x, y + dy, zz + sg * .55, 1.2, 1.2, .6, 'iron')
                for zz in (zt - ch / 2 - .8, zb + ch / 2 + .8):
                    g.box(x, y, zz, 3.0, 3.6, 1.6, 'iron')
            # Bolt rows at every panel point and splice.
            g.rivets([(x + s * 2.7, y + dy, zc + dz) for zc in (zb, zt)
                      for dy in (-2.2, -.8, .8, 2.2) for dz in (-.9, .9)], (s, 0, 0), 'iron', .55)
        # Diagonal knee braces stiffening the portals.
        for y in (ys[0], ys[-1]):
            g.layer = 'front'
            g.beam((x - s * .4, y, zt - 13), (s * (W - 8), y, zt + ch / 2 + .3), 1.8, 'timber_dk', 2.2)
    # Overhead bracing: struts, crossed laterals, portal ties.
    g.layer = 'front'
    zs = zt + ch / 2 + 1.3
    for i, y in enumerate(ys):
        g.beam((-W - 2.8, y, zs), (W + 2.8, y, zs), 2.4, 'timber', 2.6)
        g.rivets([(sx * (W + dx), y - 1.25, zs + dz) for sx in (-1, 1) for dx in (-1.6, 1.6)
                  for dz in (-.6, .6)], (0, -1, 0), 'iron', .5)
    for i in range(n):
        a, b = ys[i], ys[i + 1]
        g.beam((-W, a + 1.3, zs + .2), (W, b - 1.3, zs + .2), 1.7, 'timber_dk', 1.7)
        g.beam((W, a + 1.3, zs - .2), (-W, b - 1.3, zs - .2), 1.7, 'timber_dk', 1.7)
    for y in (ys[0], ys[-1]):
        g.beam((-W + 1, y, 40.5), (W - 1, y, 40.5), 2.2, 'timber', 2.6)
        for k in range(6):
            x0 = -W + 2 + k * (2 * W - 4) / 6
            x1 = x0 + (2 * W - 4) / 6
            g.beam((x0, y, 41.8), (x1, y, zs - 1.3), .9, 'timber_dk', 1.0)
            g.beam((x1, y, 41.8), (x0, y, zs - 1.3), .9, 'timber_dk', 1.0)
    # Floor: cross beams on the lower chords, stringers, sleepers, guard timbers, laterals.
    g.layer = 'back'
    for i in range(2 * n + 1):
        y = -tl + tl * i / n
        g.box(0, y, -4.25, 2 * (W + 2.7), 2.6, 2.5, 'timber_dk')
        for sx in (-1, 1):
            g.rivets([(sx * (W + 2.7), y + dy, -4.25) for dy in (-.7, .7)], (sx, 0, 0), 'iron', .5)
    for x in (-8.6, -5.6, 5.6, 8.6):
        g.box(x, 0, -1.5, 2.3, 2 * half - 2.4, 3.0, 'timber')
    for s in (-1, 1):
        g.box(s * 11.4, 0, 1.05, 1.5, 2 * half - 2.4, 1.0, 'timber_dk')
    for i in range(n):
        a, b = ys[i], ys[i + 1]
        g.beam((-W, a, zb - .5), (W, b, zb - .5), 1.5, 'timber_dk', 1.5)
        g.beam((W, a, zb + .5), (-W, b, zb + .5), 1.5, 'timber_dk', 1.5)
    seat = zb - ch / 2 - 2.2
    for s in (-1, 1):
        for sx in (-1, 1):
            g.box(sx * W, s * tl, seat + 1.1, 7.0, 7.5, 2.2, 'timber_dk')
        abutment(g, s, half, 22.0, seat, 11.0)
    sleepers_rails(g, (0,), -L / 2, L / 2, pitch, phase)
    bank_track(g, (0,), L, half, pitch, phase, inner=1.2)
    return g


# ---------------------------------------------------------------------------- steel1 / steel2
def steel(h, near, double):
    L, bank, pitch, phase = length_class(h)
    half = L / 2 - bank
    tl = half - 4.5
    g = Geo(21 + h + 10 * double)
    W = 33.5 if double else 19.5
    centres = DOUBLE if double else (0,)
    T, D = 3.2, 3.0
    zb = -3.5
    n = 8
    ys = [-tl + 2 * tl * i / n for i in range(n + 1)]
    ztop = [zb] + [44 + 13 * sin(pi * i / n) for i in range(1, n)] + [zb]
    side_layer = lambda s: 'front' if s == near else 'back'

    def member(a, b, x, w=T, d=D, mat='steel', cover=True, rivet_rows=True):
        from mathutils import Vector
        a, b = Vector((x, *a)), Vector((x, *b))
        if b.y < a.y:
            a, b = b, a
        g.beam(a, b, w, mat, d)
        ax = (b - a).normalized()
        v = Vector((0, -ax.z, ax.y))
        ln = (b - a).length
        if cover:
            g.beam(a + v * (d / 2 + .18), b + v * (d / 2 + .18), w + .9, mat, .36)
            cnt = int(ln / 1.4)
            pts = [a + ax * (ln * (k + .5) / cnt) + v * (d / 2 + .36) for k in range(cnt)]
            for dx in (-(w / 2 + .1), w / 2 + .1):
                g.rivets([p + Vector((dx, 0, 0)) for p in pts], v, 'steel', .42)
        if rivet_rows:
            cnt = int(ln / 1.6)
            for sx in (-1, 1):
                pts = [a + ax * (ln * (k + .5) / cnt) + v * dv + Vector((sx * w / 2, 0, 0))
                       for k in range(cnt) for dv in (-d / 2 + .45, d / 2 - .45)]
                g.rivets(pts, (sx, 0, 0), 'steel', .38)

    def gusset(x, y, z0, z1, wy=3.3):
        for sx in (-1, 1):
            xx = x + sx * (T / 2 + .15)
            g.box(xx, y, (z0 + z1) / 2, .3, 2 * wy, z1 - z0, 'steel')
            pts = [(xx + sx * .15, y + dy, z) for dy in (-wy + .8, -wy / 3, wy / 3, wy - .8)
                   for z in [z0 + .9 + (z1 - z0 - 1.8) * q / 3 for q in range(4)]]
            g.rivets(pts, (sx, 0, 0), 'steel', .42)

    for s in (-1, 1):
        g.layer = side_layer(s)
        x = s * W
        # Bottom chord: two channels with lacing over the top.
        for dx in (-1.15, 1.15):
            g.box(x + dx, 0, zb, .9, 2 * tl + 2, D, 'steel')
        cnt = int(2 * tl / 1.7)
        for k in range(cnt):
            y0 = -tl + 2 * tl * k / cnt
            sg = 1 if k % 2 else -1
            g.beam((x - sg * 1.15, y0, zb + D / 2 + .1), (x + sg * 1.15, y0 + 2 * tl / cnt, zb + D / 2 + .1),
                   .5, 'steel', .25)
        # Top chord and inclined end posts.
        for i in range(n):
            member((ys[i], ztop[i]), (ys[i + 1], ztop[i + 1]), x)
        # Posts: two channels with zig-zag lacing on both faces.
        for i in range(1, n):
            y, top = ys[i], ztop[i] - D / 2
            bot = zb + D / 2
            for dy in (-.95, .95):
                g.beam((x, y + dy, bot), (x, y + dy, top), T, 'steel', .7)
            m = int((top - bot) / 1.8)
            for k in range(m):
                z0 = bot + (top - bot) * k / m
                z1 = bot + (top - bot) * (k + 1) / m
                sg = 1 if k % 2 else -1
                for sx in (-1, 1):
                    g.beam((x + sx * (T / 2 - .05), y - sg * .95, z0), (x + sx * (T / 2 - .05), y + sg * .95, z1),
                           .25, 'steel', .55)
        # Diagonals (pairs of flat bars) and crossed counters in the middle panels.
        for i in range(1, n):
            if i < n // 2:
                a, b = (ys[i], ztop[i] - 1.5), (ys[i + 1] - 1.2, zb + 1.2)
            elif i > n // 2:
                a, b = (ys[i], ztop[i] - 1.5), (ys[i - 1] + 1.2, zb + 1.2)
            else:
                continue
            for dx in (-1.0, 1.0):
                member(a, b, x + dx, .7, 2.2, cover=False, rivet_rows=False)
        for i in (n // 2 - 1, n // 2 + 1):
            a, b = (ys[n // 2], ztop[n // 2] - 1.5), (ys[i], zb + 1.4)
            for dx in (-.7, .7):
                g.cyl((x + dx, a[0], a[1]), (x + dx, b[0], b[1]), .4, 'steel', 6)
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            g.box(x, mid[0], mid[1], 2.4, 1.0, 2.2, 'steel')
        # Gusset plates with rivet grids.
        for i in range(1, n):
            gusset(x, ys[i], ztop[i] - 6.8, ztop[i] + .9)
        for i in range(n + 1):
            yy = ys[i] + (2.0 if i == 0 else -2.0 if i == n else 0)
            gusset(x, yy, zb - 1.3, zb + 6.0)
        # Bearings: shoe, rollers at the +y end, bed plate.
        g.layer = 'back'
        for e in (-1, 1):
            y = e * tl
            g.box(x, y, zb - D / 2 - 1.2, 5.0, 6.0, 2.4, 'steel_dk')
            if e > 0:
                for dy in (-1.8, 0, 1.8):
                    g.cyl((x - 2.4, y + dy, zb - D / 2 - 3.2), (x + 2.4, y + dy, zb - D / 2 - 3.2), .8, 'steel_dk', 8)
            else:
                g.box(x, y, zb - D / 2 - 3.2, 4.0, 4.0, 1.6, 'steel_dk')
            g.box(x, y, zb - D / 2 - 4.6, 6.0, 7.0, 1.2, 'steel_dk')
    seat = zb - D / 2 - 5.2
    # Overhead: lattice struts, crossed laterals, sway knees and the two portals.
    g.layer = 'front'
    xi = W - T / 2
    for i in range(1, n):
        y, zt = ys[i], ztop[i]
        g.beam((-xi, y, zt + .9), (xi, y, zt + .9), 1.4, 'steel', 1.0)
        g.beam((-xi, y, zt - 2.3), (xi, y, zt - 2.3), 1.4, 'steel', 1.0)
        m = int(2 * xi / 2.6)
        for k in range(m):
            x0 = -xi + 2 * xi * k / m
            x1 = -xi + 2 * xi * (k + 1) / m
            lo, hi = (zt - 2.3, zt + .9) if k % 2 else (zt + .9, zt - 2.3)
            g.beam((x0, y, lo), (x1, y, hi), .3, 'steel', .55)
        if 1 < i < n - 1:
            for sx in (-1, 1):
                g.beam((sx * xi, y, zt - 9.5), (sx * (W - 7.5), y, zt - 2.5), 1.0, 'steel', 1.3)
    for i in range(1, n - 1):
        a, b = ys[i], ys[i + 1]
        g.beam((-xi, a, ztop[i] + 1.5), (xi, b, ztop[i + 1] + 1.5), 1.6, 'steel', .6)
        g.beam((xi, a, ztop[i] + 1.8), (-xi, b, ztop[i + 1] + 1.8), 1.6, 'steel', .6)
    for e in (-1, 1):
        y0, z0 = e * tl, zb
        y1, z1 = ys[1] if e < 0 else ys[n - 1], ztop[1]
        on = lambda z: y0 + (y1 - y0) * (z - z0) / (z1 - z0)
        zs, zc = 37.0, z1 - 3.6
        g.beam((-xi, on(z1 - 1.0), z1 - 1.0), (xi, on(z1 - 1.0), z1 - 1.0), 1.4, 'steel', 1.6)
        g.beam((-xi, on(zc + 1.0), zc + 1.0), (xi, on(zc + 1.0), zc + 1.0), 1.0, 'steel', 1.0)
        a = xi - .2
        pts = []
        for k in range(25):
            xx = -a + 2 * a * k / 24
            zz = zs + (zc - zs) * sqrt(max(0.0, 1 - (xx / a) ** 2))
            pts.append((xx, on(zz), zz))
        for p, q in zip(pts, pts[1:]):
            g.beam(p, q, 1.0, 'steel', 1.6)
        for k in range(2, 23, 2):
            xx, yy, zz = pts[k]
            g.beam((xx, yy, zz + .7), (xx, on(zc + .5), zc + .5), .6, 'steel', .8)
        g.box(0, on(zc + 1.0) + e * .6, zc + 1.0, 7.0, .4, 1.8, 'iron')
    # Deck: trough with ballast, curbs, cross girders, lateral bracing.
    g.layer = 'back'
    inner = W - 1.6
    dl = 2 * half - 2.4
    g.box(0, 0, -2.7, 2 * inner, dl, .5, 'steel_dk')
    for s in (-1, 1):
        g.box(s * (W - 3.4), 0, -1.0, 1.0, dl, 3.6, 'steel')
        g.rivets([(s * (W - 3.9), -dl / 2 + dl * (k + .5) / 60, .3) for k in range(60)], (-s, 0, 0), 'steel', .4)
    for i in range(n + 1):
        y = ys[i]
        g.box(0, y, -7.2, 2 * inner, .6, 7.6, 'steel_dk')
        for zz in (-3.6, -10.75):
            g.box(0, y, zz, 2 * inner, 2.6, .5, 'steel_dk')
        for k in range(int(2 * inner / 5)):
            xx = -inner + 2.5 + 5 * k
            for dy in (-.5, .5):
                g.box(xx, y + dy, -7.2, .5, .4, 6.6, 'steel_dk')
    for i in range(n):
        a, b = ys[i], ys[i + 1]
        g.beam((-inner, a, -5.6), (inner, b, -5.6), 1.2, 'steel_dk', .5)
        g.beam((inner, a, -5.9), (-inner, b, -5.9), 1.2, 'steel_dk', .5)
    for s in (-1, 1):
        abutment(g, s, half, W + 2.5, seat, 11.0)
    bed(g, centres, -dl / 2, dl / 2, clip=W - 3.9, seed=3)
    sleepers_rails(g, centres, -L / 2, L / 2, pitch, phase)
    bank_track(g, centres, L, half, pitch, phase, inner=1.2)
    return g


# ---------------------------------------------------------------------------- stone1 / stone2
def stone(h, near, double):
    L, bank, pitch, phase = length_class(h)
    half = L / 2 - bank
    g = Geo(31 + h + 10 * double)
    xw = 32.5 if double else 18.5
    centres = DOUBLE if double else (0,)
    ya = half - 6
    pier = 9.0
    span = (2 * ya - 2 * pier) / 3
    a = span / 2
    zs, rise, base = -25.0, 19.0, -32.0
    cs = [-ya + a, 0.0, ya - a]
    prof = [(-half, -.3), (half, -.3), (half, base), (ya, base)]
    for k, yc in enumerate(reversed(cs)):
        prof.append((yc + a, zs))
        for j in range(1, 24):
            t = pi * j / 24
            prof.append((yc + a * cos(t), zs + rise * sin(t)))
        prof.append((yc - a, zs))
        prof.append((yc - a, base))
        if k < 2:
            prof.append((yc - a - pier, base))
    prof.append((-half, base))
    # Remove the duplicate bottom points between the last arch and the abutment.
    clean = []
    for p in prof:
        if not clean or (abs(p[0] - clean[-1][0]) > 1e-6 or abs(p[1] - clean[-1][1]) > 1e-6):
            clean.append(p)
    g.layer = 'back'
    g.profile_x(clean, -xw, xw, 'stone')
    for yc in cs:
        for s in (-1, 1):
            voussoirs(g, yc, a, rise, zs, s * xw - (.05 if s > 0 else -.05) * 0 - (s < 0) * .4,
                      s * xw + (s > 0) * .4, ring=3.0, count=17)
    for yc in (cs[0] + a + pier / 2, cs[2] - a - pier / 2):
        for s in (-1, 1):
            cutwater(g, xw, yc, pier / 2, 3.4, base, -22.5, -18.0, s)
            g.box(s * (xw + .5), yc, -12.0, 1.2, pier - 2, 20.0, 'stone_dark')
    for s in (-1, 1):
        g.box(s * (xw + .2), 0, -1.2, 1.6, 2 * half, 1.2, 'ashlar')
        g.box(s * (xw + .45), 0, -2.3, .9, 2 * half, 1.0, 'stone_dark')
    # Parapets with coping stones and end piers.
    for s in (-1, 1):
        g.layer = 'front' if s == near else 'back'
        xp = s * (xw - .5)
        g.box(xp, 0, 1.9, 3.0, 2 * half - 9, 5.0, 'stone_dark')
        m = int((2 * half - 9) / 6.2)
        for k in range(m):
            y = -(half - 4.5) + (2 * half - 9) * (k + .5) / m
            g.box(xp, y, 4.95, 3.8, (2 * half - 9) / m - .12, 1.1, 'ashlar_lt')
        for e in (-1, 1):
            y = e * (half - 2.5)
            g.box(xp, y, 2.6, 4.8, 5.0, 6.4, 'stone')
            g.box(xp, y, 6.3, 5.6, 5.8, 1.0, 'ashlar_lt')
            g.box(xp, y, 7.2, 3.6, 3.8, .8, 'ashlar_lt')
        for yc in (cs[0] + a + pier / 2, cs[2] - a - pier / 2):
            g.box(xp + s * .6, yc, 2.4, 4.2, 7.0, 6.0, 'stone')
            g.box(xp + s * .6, yc, 5.85, 4.8, 7.6, .9, 'ashlar_lt')
    g.layer = 'back'
    bed(g, centres, -half, half, clip=xw - 2.05, seed=4)
    sleepers_rails(g, centres, -L / 2, L / 2, pitch, phase)
    bank_track(g, centres, L, half, pitch, phase)
    return g


# ---------------------------------------------------------------------------- viaduct
XV = 17.0       # spandrel face
PH = 8.0        # half pier
ZS_V, RISE_V = -26.0, 20.5


def deck_v(g, B, pitch, phase, ends=True):
    """Cornice, kerbs, railing, ballast and track of one viaduct bay (y from -B/2 to B/2)."""
    for s in (-1, 1):
        g.box(s * 18.4, 0, -1.5, 3.2, B, 1.8, 'ashlar')
        g.box(s * 18.0, 0, -2.8, 1.6, B, .8, 'stone_dark')
        k = round(B / 6.4)
        for j in range(k):
            y = -B / 2 + (j + .5) * B / k
            g.box(s * 18.0, y, -3.9, 2.0, 1.8, 1.6, 'ashlar_lt')
        g.box(s * 18.7, 0, .15, 2.6, B, 1.5, 'ashlar_lt')
        kr = round(B / 7.5)
        for j in range(kr):
            y = -B / 2 + (j + .5) * B / kr
            g.box(s * 18.7, y, 4.9, 1.0, 1.0, 8.0, 'iron')
            g.box(s * 18.7, y, 9.1, 1.4, 1.4, .6, 'iron')
            g.box(s * 18.7, y, 1.2, 1.6, 1.6, .6, 'iron')
            for q in (-1, 1):
                yy = y + q * B / kr / 4
                g.box(s * 18.7, yy, 5.0, .55, .55, 7.0, 'iron')
        g.box(s * 18.7, 0, 8.6, 1.1, B, .8, 'iron')
        g.box(s * 18.7, 0, 5.0, .6, B, .6, 'iron')
        g.box(s * 18.7, 0, 1.8, .6, B, .6, 'iron')
    bed(g, (0,), -B / 2, B / 2, clip=17.4, seed=5)
    sleepers_rails(g, (0,), -B / 2, B / 2, pitch, phase)


def half_pier(g, B, e):
    """Half of a pier at the bay end e (+1/-1): plinth, cutwaters and pilasters."""
    y0 = e * B / 2
    yi = e * (B / 2 - PH)
    lo, hi = sorted((y0, e * (B / 2 - PH - .9)))
    g.box(0, (lo + hi) / 2, -30.5, 2 * XV + 1.8, hi - lo, 3.0, 'pier')
    for s in (-1, 1):
        cutwater(g, XV, y0, PH, 5.0, -32.0, -22.0, -16.5, s, cut='-' if e > 0 else '+')
        lo, hi = sorted((y0, e * (B / 2 - 5)))
        g.box(s * (XV + .5), (lo + hi) / 2, -12.3, 1.2, hi - lo, 20.6, 'stone_dark')


def arch_bay(h, g=None, dy=0.0):
    B = bay_length(h)
    _, _, pitch, phase = length_class(h)
    g = g or Geo(41 + h)
    a = B / 2 - PH
    prof = [(-B / 2, -.3), (B / 2, -.3), (B / 2, -32.0), (a, -32.0), (a, ZS_V)]
    for j in range(1, 36):
        t = pi * j / 36
        prof.append((a * cos(t), ZS_V + RISE_V * sin(t)))
    prof += [(-a, ZS_V), (-a, -32.0), (-B / 2, -32.0)]
    g.profile_x(prof, -XV, XV, 'pier')
    for s in (-1, 1):
        voussoirs(g, 0, a, RISE_V, ZS_V, s * XV - (s < 0) * .45, s * XV + (s > 0) * .45,
                  ring=3.4, count=23 if B < 100 else 31)
    for e in (-1, 1):
        half_pier(g, B, e)
    deck_v(g, B, pitch, phase)
    return g


def end_bay(h):
    B = bay_length(h)
    _, _, pitch, phase = length_class(h)
    g = Geo(51 + h)
    yb = B / 2 - PH - 6           # buttress face
    slope = lambda y: -2.0 - 30.0 * (y + B / 2) / (yb - 6 + B / 2)
    prof = [(-B / 2, -.3), (B / 2, -.3), (B / 2, -32.0), (yb - 6, -32.0)]
    for k in range(1, 13):
        y = (yb - 6) - (yb - 6 + B / 2) * k / 12
        prof.append((y, slope(y)))
    g.profile_x(prof, -XV, XV, 'pier')
    half_pier(g, B, 1)
    for s in (-1, 1):
        # Buttress against the first arch, stepped plinth along the bank, blind arch.
        g.box(s * (XV + 1.0), yb + 3, -17.2, 2.2, 6.0, 29.6, 'stone_dark')
        g.box(s * (XV + 1.5), yb + 3, -30.6, 3.2, 7.0, 2.8, 'ashlar')
        k = 9
        for j in range(k):
            y0 = -B / 2 + (yb - 6 + B / 2) * j / k
            y1 = -B / 2 + (yb - 6 + B / 2) * (j + 1) / k
            zt = slope(y1) + 1.6
            g.box(s * (XV + .5), (y0 + y1) / 2, zt - 1.0 - (zt - 1 - slope(y1)) * 0, 1.4, y1 - y0 + .1, 2.0, 'ashlar')
        bc = yb - 6 - 20
        voussoirs(g, bc, 11.0, 9.0, -20.0, s * XV - (s < 0) * .45, s * XV + (s > 0) * .45,
                  ring=2.4, count=13)
        g.box(s * (XV + .15), bc, -14.0, .3, 21.0, 12.0, 'stone_dark') if False else None
        for yy in (bc - 12.5, bc + 12.5):
            g.box(s * (XV + .3), yy, -20.5, .8, 3.6, 1.2, 'ashlar_lt')
    deck_v(g, B, pitch, phase)
    # Stone newels where the railing ends at the bank.
    for s in (-1, 1):
        y = -B / 2 + 2.6
        g.box(s * 18.7, y, 5.3, 4.0, 4.0, 10.6, 'stone')
        g.box(s * 18.7, y, 11.0, 4.8, 4.8, 1.0, 'ashlar_lt')
        g.box(s * 18.7, y, 12.0, 3.2, 3.2, 1.0, 'ashlar_lt')
    return g


def viaduct(model, h):
    """Bay plus shadow-only neighbours so that shading joins seamlessly."""
    B = bay_length(h)
    g = arch_bay(h) if model == 'arch' else end_bay(h)
    nb = arch_bay(h, Geo(99))
    for k in ((1, 2) if model == 'end' else (-2, -1, 1, 2)):
        copy_layer(nb, k * B, ('back',), 'shadow') if False else None
        _merge(g, nb, k * B)
    return g


def _merge(dst, src, dy):
    for (layer, mat), (v, f, uv, sm, _) in src.parts.items():
        dv, df, duv, dsm, _ = dst._part(mat, 'shadow')
        n = len(dv)
        dv.extend((x, y + dy, z) for x, y, z in v)
        df.extend(tuple(i + n for i in poly) for poly in f)
        duv.extend(uv)
        dsm.extend(sm)


# ---------------------------------------------------------------------------- masts
def mast(h, X, reach):
    g = Geo(61 + h)
    b0, b1, top = 2.7, 1.75, 52.0
    zb = 1.6
    hw = lambda z: b0 + (b1 - b0) * (z - zb) / (top - zb)
    for sx in (-1, 1):
        for sy in (-1, 1):
            g.beam((X + sx * b0, sy * b0, zb), (X + sx * b1, sy * b1, top), 1.6, 'galv', 1.6)
    steps = 12
    for face in range(4):
        for k in range(steps):
            z0 = zb + 1 + (top - zb - 2) * k / steps
            z1 = zb + 1 + (top - zb - 2) * (k + 1) / steps
            def pt(z, t):
                w = hw(z)
                if face == 0:
                    return (X + t * w, -w, z)
                if face == 1:
                    return (X + t * w, w, z)
                if face == 2:
                    return (X - w, t * w, z)
                return (X + w, t * w, z)
            sg = 1 if k % 2 else -1
            p, q = pt(z0, -sg * .85), pt(z1, sg * .85)
            g.beam(p, q, .5 if face < 2 else 1.6, 'galv_dk', 1.6 if face < 2 else .5)
            if k % 3 == 0:
                g.beam(pt(z0, -1), pt(z0, 1), .5 if face < 2 else 1.6, 'galv_dk', 1.6 if face < 2 else .5)
    g.box(X, 0, top + .4, 2 * b1 + 2.2, 2 * b1 + 2.2, .8, 'galv')
    g.box(X, 0, top + 1.1, 1.6, 1.6, .6, 'galv')
    g.box(X, 0, -.5, 9.0, 9.0, 3.0, 'concrete')
    g.box(X, 0, 1.3, 2 * b0 + 2.4, 2 * b0 + 2.4, .6, 'galv_dk')
    for sx in (-1, 1):
        for sy in (-1, 1):
            g.box(X + sx * (b0 + .6), sy * (b0 + .6), 1.9, .9, .9, .9, 'iron')
    g.box(X - b0 - .3 if reach > X else X + b0 + .3, 0, 18.0, .3, 3.0, 4.2, 'galv')
    # Cantilever arm with stay, insulators, drop to the registration arm.
    xa = X + b1
    za = 44.0
    end = reach + 5.0
    g.cyl((xa, 0, za), (end, 0, za), 1.0, 'galv', 10)
    g.cyl((end, 0, za), (end + .2, 0, za), 1.25, 'galv', 10)
    g.cyl((xa, 0, za + 7.2), (X + .62 * (reach - X), 0, za + .8), .85, 'galv', 8)
    g.box(xa + .5, 0, za, 1.2, 3.0, 3.2, 'galv_dk')
    g.box(xa + .5, 0, za + 7.2, 1.2, 2.6, 2.6, 'galv_dk')
    for k in range(5):
        x0 = xa + 2.5 + k * .9
        g.cyl((x0, 0, za), (x0 + .45, 0, za), 1.75, 'porcelain', 12)
    for k in range(4):
        z0 = za - 1.8 - k * .9
        g.cyl((reach, 0, z0), (reach, 0, z0 - .45), 1.6, 'porcelain', 12)
    g.box(reach, 0, za - 1.1, 1.0, 1.0, 1.4, 'galv')
    g.box(reach, 0, za - 5.6, 1.0, 1.0, 1.4, 'galv')
    g.cyl((reach, 0, za - 6.2), (reach + 4.5, 0, za - 7.6), .8, 'galv', 8)
    g.box(reach + 4.5, 0, za - 7.8, 1.2, 2.2, .9, 'copper')
    return g


BUILDERS = {
    'wood1': lambda h, near: wood1(h, near),
    'steel1': lambda h, near: steel(h, near, False),
    'steel2': lambda h, near: steel(h, near, True),
    'stone1': lambda h, near: stone(h, near, False),
    'stone2': lambda h, near: stone(h, near, True),
    'arch': lambda h, near: viaduct('arch', h),
    'end': lambda h, near: viaduct('end', h),
    'mast1': lambda h, near: mast(h, -20.0, 0.0),
    'mast2': lambda h, near: mast(h, -34.0, -17.0),
}
LAYERED = ('wood1', 'stone1', 'stone2', 'steel1', 'steel2')
