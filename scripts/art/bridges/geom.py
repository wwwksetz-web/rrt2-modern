"""Small mesh builder: boxes, beams, cylinders and prisms collected per (layer, material).

Layers: 'back' and 'front' are rendered, 'shadow' only casts shadows (neighbouring bays).
Beams carry UVs that run along their length (used by the timber materials).
"""
import random
from math import cos, sin, pi
from mathutils import Vector

Z = Vector((0, 0, 1))


class Geo:
    def __init__(self, seed=1):
        self.parts = {}
        self.layer = 'back'
        self.rng = random.Random(seed)

    def _part(self, mat, layer=None):
        return self.parts.setdefault((layer or self.layer, mat), ([], [], [], [], []))

    def add(self, mat, pts, polys, uvs=None, smooth=False, layer=None):
        v, f, uv, sm, _ = self._part(mat, layer)
        n = len(v)
        v.extend(tuple(p) for p in pts)
        for k, poly in enumerate(polys):
            f.append(tuple(n + i for i in poly))
            uv.append(uvs[k] if uvs else [(0.0, 0.0)] * len(poly))
            sm.append(smooth)

    # ---- primitives -------------------------------------------------------------------------
    def beam(self, a, b, w, mat, h=None, up=None, layer=None):
        """Rectangular member from a to b; w across (horizontal side), h in the 'up' direction."""
        a, b = Vector(a), Vector(b)
        h = h if h is not None else w
        axis = b - a
        length = axis.length
        if length < 1e-6:
            return
        axis /= length
        ref = Vector(up) if up is not None else (Z if abs(axis.z) < .99 else Vector((0, 1, 0)))
        u = axis.cross(ref)
        if u.length < 1e-6:
            u = axis.cross(Vector((1, 0, 0)))
        u.normalize()
        v = u.cross(axis).normalized()
        c = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        pts = [p + u * (i * w / 2) + v * (j * h / 2) for p in (a, b) for i, j in c]
        faces = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        rng = self.rng
        uvs = []
        for k, fc in enumerate(faces):
            plank = rng.randrange(12)
            off = rng.uniform(0, 3)
            if k < 2:
                uvs.append([((plank + .1 + .8 * (i + 1) / 2) / 12, off + (j + 1) * .02)
                            for i, j in (c[q % 4] for q in fc)])
            else:
                row = []
                for q in fc:
                    i, j = c[q % 4]
                    across = (i + 1) / 2 if k in (2, 4) else (j + 1) / 2
                    row.append(((plank + .1 + .8 * across) / 12, off + (length if q >= 4 else 0) / 36))
                uvs.append(row)
        self.add(mat, pts, faces, uvs, layer=layer)

    def box(self, x, y, z, w, d, h, mat, layer=None):
        """Axis-aligned box centred on (x, y, z) with sizes w (x), d (y), h (z)."""
        if d >= w:
            self.beam((x, y - d / 2, z), (x, y + d / 2, z), w, mat, h, layer=layer)
        else:
            self.beam((x - w / 2, y, z), (x + w / 2, y, z), d, mat, h, layer=layer)

    def cyl(self, a, b, r, mat, n=10, caps=True, smooth=True, layer=None):
        a, b = Vector(a), Vector(b)
        axis = (b - a).normalized()
        u = axis.cross(Z if abs(axis.z) < .99 else Vector((1, 0, 0))).normalized()
        v = axis.cross(u)
        ring = [u * cos(2 * pi * i / n) + v * sin(2 * pi * i / n) for i in range(n)]
        pts = [a + q * r for q in ring] + [b + q * r for q in ring]
        faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        self.add(mat, pts, faces, smooth=smooth, layer=layer)
        if caps:
            self.add(mat, pts, [tuple(range(n))[::-1], tuple(range(n, 2 * n))], layer=layer)

    def prism(self, pts, offset, mat, layer=None):
        """Planar polygon `pts` (any winding, may be concave) extruded by `offset`."""
        pts = [Vector(p) for p in pts]
        off = Vector(offset)
        n = len(pts)
        allp = pts + [p + off for p in pts]
        faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
        faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        self.add(mat, allp, faces, layer=layer)

    def profile_x(self, yz, x0, x1, mat, layer=None):
        """Polygon in the (y, z) plane extruded along x from x0 to x1."""
        self.prism([(x0, y, z) for y, z in yz], (x1 - x0, 0, 0), mat, layer=layer)

    def profile_y(self, xz, y0, y1, mat, layer=None):
        self.prism([(x, y0, z) for x, z in xz], (0, y1 - y0, 0), mat, layer=layer)

    def strip(self, rows, mat, z=0.0, layer=None):
        """Flat ribbon: rows of (y, x_left, x_right)."""
        pts, faces = [], []
        for k, (y, a, b) in enumerate(rows):
            pts += [(a, y, z), (b, y, z)]
            if k:
                faces.append((2 * k - 2, 2 * k - 1, 2 * k + 1, 2 * k))
        self.add(mat, pts, faces, layer=layer)

    def rivets(self, points, normal, mat, size=.5, layer=None):
        """Small square rivet heads standing on a face with the given outward normal."""
        nrm = Vector(normal).normalized()
        for p in points:
            p = Vector(p)
            self.beam(p, p + nrm * size * .55, size, mat, size, layer=layer)



def copy_layer(geo, dy, src_layers=('back', 'front'), dst='shadow'):
    """Add a copy of the given layers moved by dy along y as shadow-only geometry."""
    for (layer, mat), (v, f, uv, sm, _) in list(geo.parts.items()):
        if layer not in src_layers:
            continue
        dv, df, duv, dsm, _ = geo._part(mat, dst)
        n = len(dv)
        dv.extend((x, y + dy, z) for x, y, z in v)
        df.extend(tuple(i + n for i in poly) for poly in f)
        duv.extend(uv)
        dsm.extend(sm)
