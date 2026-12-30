"""Parametric high-detail 3D railway parts built with Blender bmesh (4.0x close-up fidelity).

Coordinate convention:
- +Y = forward (front of locomotive/wagon)
- +X = right side
- +Z = up, Z = 0.0 is rail head height
- Track gauge = 1.44 m (wheels sit at X = +/- 0.72 m)
- Vehicle is centered around X = 0, Y = 0
"""

import math
import random
import bpy
import bmesh
from mathutils import Matrix, Euler, Vector

GAUGE_HALF = 0.72


def _new_obj(name, bm, mat, parent, smooth=True):
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for p in mesh.polygons:
            p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
    return obj


def _bm_box(bm, size, loc, rot=(0, 0, 0)):
    ret = bmesh.ops.create_cube(bm, size=1.0)
    verts = ret["verts"]
    bmesh.ops.scale(bm, vec=size, verts=verts)
    xform = Matrix.Translation(loc) @ Euler(rot, "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=xform, verts=verts)


def add_box(parent, name, size, loc, mat, bevel=0.025, rot=(0, 0, 0)):
    """Beveled box centered at `loc` with dimensions `size = (sx, sy, sz)`."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel > 0.0:
        b = min(bevel, min(size) * 0.35)
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=b,
            segments=2,
            affect="EDGES",
            clamp_overlap=True,
        )
    xform = Matrix.Translation(loc) @ Euler(rot, "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=xform, verts=bm.verts)
    return _new_obj(name, bm, mat, parent, smooth=False)


def add_cylinder(parent, name, r1, r2, length, loc, mat, axis="Z", segs=24, bevel=0.015):
    """Cylinder/cone centered at `loc` along axis 'X', 'Y', or 'Z'."""
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segs,
        radius1=r1,
        radius2=r2,
        depth=length,
    )
    if bevel > 0.0:
        cap_edges = [
            e
            for e in bm.edges
            if len(e.link_faces) == 2 and abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4
        ]
        if cap_edges:
            bmesh.ops.bevel(
                bm,
                geom=cap_edges,
                offset=min(bevel, min(r1, r2) * 0.4, length * 0.25),
                segments=2,
                affect="EDGES",
                clamp_overlap=True,
            )
    rot = Matrix.Identity(4)
    if axis == "Y":
        rot = Matrix.Rotation(math.pi / 2.0, 4, "X")
    elif axis == "X":
        rot = Matrix.Rotation(math.pi / 2.0, 4, "Y")
    bmesh.ops.transform(bm, matrix=Matrix.Translation(loc) @ rot, verts=bm.verts)
    return _new_obj(name, bm, mat, parent, smooth=True)


def add_ring(parent, name, r_outer, r_inner, width, loc, mat, axis="X", segs=24):
    """Hollow cylindrical ring (annulus) — true see-through spoked wheel rims & tires."""
    bm = bmesh.new()
    hw = width * 0.5
    vo_l, vo_r, vi_l, vi_r = [], [], [], []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        vo_l.append(bm.verts.new((r_outer * ca, r_outer * sa, -hw)))
        vo_r.append(bm.verts.new((r_outer * ca, r_outer * sa, hw)))
        vi_l.append(bm.verts.new((r_inner * ca, r_inner * sa, -hw)))
        vi_r.append(bm.verts.new((r_inner * ca, r_inner * sa, hw)))
    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new((vo_l[i], vo_l[j], vo_r[j], vo_r[i]))
        bm.faces.new((vi_r[i], vi_r[j], vi_l[j], vi_l[i]))
        bm.faces.new((vi_r[i], vo_r[i], vo_r[j], vi_r[j]))
        bm.faces.new((vo_l[i], vi_l[i], vi_l[j], vo_l[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    rot = Matrix.Identity(4)
    if axis == "Y":
        rot = Matrix.Rotation(math.pi / 2.0, 4, "X")
    elif axis == "X":
        rot = Matrix.Rotation(math.pi / 2.0, 4, "Y")
    bmesh.ops.transform(bm, matrix=Matrix.Translation(loc) @ rot, verts=bm.verts)
    return _new_obj(name, bm, mat, parent, smooth=True)


def add_lathe(parent, name, profile, loc, mat, axis="Z", segs=24):
    """Revolve a 2D profile [(radius, height), ...] around the given axis."""
    bm = bmesh.new()
    rings = []
    for r, h in profile:
        if r <= 1e-4:
            v = bm.verts.new((0.0, 0.0, h))
            rings.append([v])
        else:
            ring = []
            for i in range(segs):
                a = 2.0 * math.pi * i / segs
                ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a), h)))
            rings.append(ring)
    for k in range(len(rings) - 1):
        r0, r1 = rings[k], rings[k + 1]
        if len(r0) == 1 and len(r1) > 1:
            for i in range(segs):
                bm.faces.new((r0[0], r1[(i + 1) % segs], r1[i]))
        elif len(r0) > 1 and len(r1) == 1:
            for i in range(segs):
                bm.faces.new((r0[i], r0[(i + 1) % segs], r1[0]))
        elif len(r0) > 1 and len(r1) > 1:
            for i in range(segs):
                j = (i + 1) % segs
                bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
    if len(rings[0]) > 1:
        bm.faces.new(list(reversed(rings[0])))
    if len(rings[-1]) > 1:
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    rot = Matrix.Identity(4)
    if axis == "Y":
        rot = Matrix.Rotation(-math.pi / 2.0, 4, "X")
    elif axis == "X":
        rot = Matrix.Rotation(math.pi / 2.0, 4, "Y")
    bmesh.ops.transform(bm, matrix=Matrix.Translation(loc) @ rot, verts=bm.verts)
    return _new_obj(name, bm, mat, parent, smooth=True)


def add_extruded_profile_y(parent, name, profile_xz, y0, y1, mat, bevel=0.02):
    """Extrude a closed 2D cross-section [(x, z), ...] along Y from y0 to y1."""
    bm = bmesh.new()
    v_back = [bm.verts.new((x, y0, z)) for x, z in profile_xz]
    v_front = [bm.verts.new((x, y1, z)) for x, z in profile_xz]
    n = len(profile_xz)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v_back[i], v_back[j], v_front[j], v_front[i]))
    bm.faces.new(list(reversed(v_back)))
    bm.faces.new(v_front)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0.0:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=bevel,
            segments=2,
            affect="EDGES",
            clamp_overlap=True,
        )
    return _new_obj(name, bm, mat, parent, smooth=True)


def add_rivet_ring(parent, name, y_pos, z_center, radius, mat, count=20, r_rivet=0.024):
    """Batched circumferential ring of 3D protruding rivet studs around a boiler/smokebox barrel."""
    bm = bmesh.new()
    for i in range(count):
        a = 2.0 * math.pi * i / count
        rx = math.cos(a) * radius
        rz = z_center + math.sin(a) * radius
        ret = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r_rivet)
        bmesh.ops.transform(bm, matrix=Matrix.Translation((rx, y_pos, rz)), verts=ret["verts"])
    return _new_obj(name, bm, mat, parent, smooth=True)


def add_leaf_spring(parent, name, x, y, z, length, mat_iron):
    """Stacked semi-elliptical railway leaf spring with central buckle and end hangers."""
    bm = bmesh.new()
    # 4 progressively shorter spring leaves forming a curved arch
    for i in range(4):
        l_i = length * (1.0 - i * 0.16)
        dz = i * 0.032
        _bm_box(bm, (0.095, l_i, 0.028), (x, y, z + dz))
    # Central iron spring buckle
    _bm_box(bm, (0.125, 0.11, 0.16), (x, y, z + 0.055))
    # End hanger shackles
    for end in (-1, 1):
        _bm_box(bm, (0.08, 0.06, 0.14), (x, y + end * (length * 0.48), z - 0.04))
    return _new_obj(name, bm, mat_iron, parent, smooth=False)


def add_truss_rods(parent, name, y_span, z_sill, width, mat_iron):
    """Classic 19th-century wooden car underframe queen-post truss rods."""
    bm = bmesh.new()
    y_q = y_span * 0.28
    y_e = y_span * 0.48
    z_bot = z_sill - 0.36
    for side in (-1, 1):
        rx = side * (width * 0.38)
        # Queen posts
        for end in (-1, 1):
            _bm_box(bm, (0.06, 0.06, 0.36), (rx, end * y_q, z_sill - 0.18))
            # Diagonal outer tension rod from bolster to queen post bottom
            dy = y_e - y_q
            dz = 0.34
            dlen = math.hypot(dy, dz)
            ang = math.atan2(dz, dy)
            _bm_box(bm, (0.038, dlen, 0.038), (rx, end * (y_q + y_e) * 0.5, z_sill - 0.18), rot=(end * ang, 0, 0))
        # Horizontal lower tension rod + center turnbuckle
        _bm_box(bm, (0.038, y_q * 2.02, 0.038), (rx, 0, z_bot))
        _bm_box(bm, (0.07, 0.24, 0.07), (rx, 0, z_bot))
    return _new_obj(name, bm, mat_iron, parent, smooth=False)


def add_brake_wheel(parent, name, x, y, z_deck, mat_iron):
    """Vertical hand-brake mast, ratchet housing, and spoked cast-iron brake wheel."""
    add_cylinder(parent, f"{name}_mast", 0.025, 0.025, 1.05, (x, y, z_deck + 0.52), mat_iron, axis="Z", segs=8, bevel=0.0)
    add_ring(parent, f"{name}_rim", 0.22, 0.17, 0.035, (x, y, z_deck + 1.04), mat_iron, axis="Z", segs=16)
    bm = bmesh.new()
    for k in range(4):
        ang = k * math.pi * 0.25
        _bm_box(bm, (0.36, 0.03, 0.025), (x, y, z_deck + 1.04), rot=(0, 0, ang))
    _new_obj(f"{name}_sp", bm, mat_iron, parent, smooth=False)


def add_spoked_wheel_pair(
    parent,
    name,
    y_pos,
    radius,
    mat_center,
    mat_tire,
    mat_steel,
    spokes=14,
    counterweight=True,
    width=0.17,
    gauge_half=GAUGE_HALF,
):
    """True see-through spoked railway wheels with steel tire, flange, hub nut, brake shoes & crankpin."""
    z = radius
    add_cylinder(
        parent,
        f"{name}_axle",
        0.09,
        0.09,
        gauge_half * 2.02,
        (0, y_pos, z),
        mat_steel,
        axis="X",
        segs=12,
        bevel=0.0,
    )

    r_tire_in = radius * 0.86
    r_rim_in = radius * 0.77
    r_hub = max(0.14, radius * 0.27)

    for side in (-1, 1):
        x = side * gauge_half
        add_ring(parent, f"{name}_tire_{side}", radius, r_tire_in, width, (x, y_pos, z), mat_tire, axis="X", segs=28)
        add_ring(
            parent,
            f"{name}_flange_{side}",
            radius + 0.055,
            r_tire_in,
            0.036,
            (x - side * (width * 0.44), y_pos, z),
            mat_tire,
            axis="X",
            segs=28,
        )
        add_ring(parent, f"{name}_rim_{side}", r_tire_in + 0.005, r_rim_in, width * 0.84, (x, y_pos, z), mat_center, axis="X", segs=28)

        bm = bmesh.new()

        def _add_local_box(cx, cy, cz, sx, sy, sz, rot_x=0.0):
            ret = bmesh.ops.create_cube(bm, size=1.0)
            verts = ret["verts"]
            bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=verts)
            m = Matrix.Translation((cx, cy, cz)) @ Matrix.Rotation(rot_x, 4, "X")
            bmesh.ops.transform(bm, matrix=m, verts=verts)

        ret = bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=18,
            radius1=r_hub,
            radius2=r_hub,
            depth=width * 1.18,
        )
        bmesh.ops.transform(bm, matrix=Matrix.Rotation(math.pi / 2.0, 4, "Y"), verts=ret["verts"])

        spoke_len = (r_rim_in + 0.03) - r_hub * 0.72
        spoke_r = (r_rim_in + 0.03 + r_hub * 0.72) * 0.5
        spoke_thick = max(0.034, radius * 0.062)
        for k in range(spokes):
            ang = 2.0 * math.pi * k / spokes
            _add_local_box(0.0, spoke_r * math.cos(ang), spoke_r * math.sin(ang), width * 0.54, spoke_len, spoke_thick, rot_x=ang)

        if counterweight and radius >= 0.45:
            for k in range(7):
                ang = math.pi * 0.28 + (math.pi * 0.44) * k / 6.0
                _add_local_box(
                    side * 0.012,
                    (r_rim_in * 0.78) * math.cos(ang),
                    (r_rim_in * 0.78) * math.sin(ang),
                    width * 0.78,
                    r_rim_in * 0.36,
                    r_rim_in * 0.25,
                    rot_x=ang,
                )

        bmesh.ops.transform(bm, matrix=Matrix.Translation((x, y_pos, z)), verts=bm.verts)
        _new_obj(f"{name}_spokes_{side}", bm, mat_center, parent, smooth=False)

        # Machined steel axle end cap
        add_cylinder(parent, f"{name}_hubcap_{side}", r_hub * 0.44, r_hub * 0.40, 0.08, (x + side * (width * 0.60), y_pos, z), mat_steel, axis="X", segs=12, bevel=0.01)

        if counterweight and radius >= 0.45:
            pin_z = z - radius * 0.44
            add_cylinder(
                parent,
                f"{name}_pin_{side}",
                0.072,
                0.072,
                0.20,
                (x + side * (width * 0.58), y_pos, pin_z),
                mat_steel,
                axis="X",
                segs=12,
                bevel=0.012,
            )


def add_solid_wheel_pair(parent, name, y_pos, radius, mat_center, mat_tire, width=0.14, gauge_half=GAUGE_HALF):
    """Cast-steel solid wheel pair with tire rim, inner dish, and hub boss."""
    z = radius
    add_cylinder(parent, f"{name}_axle", 0.075, 0.075, gauge_half * 2.0, (0, y_pos, z), mat_center, axis="X", segs=10, bevel=0.0)
    for side in (-1, 1):
        x = side * gauge_half
        add_cylinder(parent, f"{name}_t_{side}", radius, radius, width, (x, y_pos, z), mat_tire, axis="X", segs=22, bevel=0.012)
        add_cylinder(parent, f"{name}_w_{side}", radius * 0.78, radius * 0.78, width * 1.05, (x, y_pos, z), mat_center, axis="X", segs=18, bevel=0.01)
        add_cylinder(parent, f"{name}_h_{side}", radius * 0.28, radius * 0.25, width * 1.20, (x, y_pos, z), mat_tire, axis="X", segs=12, bevel=0.008)


def add_bogie(parent, name, y_center, mat_frame, mat_tire, wheelbase=1.55, wheel_r=0.40, axles=2):
    """Detailed archbar railway bogie with sideframes, journal box lids, elliptical leaf + coil springs & brake beams."""
    if axles == 2:
        ys = [y_center - wheelbase * 0.5, y_center + wheelbase * 0.5]
    elif axles == 3:
        ys = [y_center - wheelbase * 0.5, y_center, y_center + wheelbase * 0.5]
    else:
        ys = [y_center]
    for i, yy in enumerate(ys):
        add_solid_wheel_pair(parent, f"{name}_w{i}", yy, wheel_r, mat_frame, mat_tire)

    frame_len = wheelbase + wheel_r * 1.48
    frame_z = wheel_r * 1.02
    bm = bmesh.new()
    for side in (-1, 1):
        sx = side * (GAUGE_HALF + 0.15)
        # Upper archbar compression member + lower tie bar
        _bm_box(bm, (0.12, frame_len, 0.11), (sx, y_center, frame_z + 0.15))
        _bm_box(bm, (0.11, frame_len * 0.88, 0.08), (sx, y_center, frame_z - 0.13))
        # Vertical bolster columns flanking spring cluster
        for end in (-1, 1):
            _bm_box(bm, (0.14, 0.09, 0.34), (sx, y_center + end * 0.30, frame_z + 0.01))
        # Cast journal boxes with angled hinged oil lids
        for yy in ys:
            _bm_box(bm, (0.20, 0.26, 0.28), (sx + side * 0.02, yy, frame_z))
            _bm_box(bm, (0.06, 0.20, 0.20), (sx + side * 0.13, yy, frame_z - 0.02), rot=(0, side * 0.18, 0))
            # Brake shoe hugging inner side of wheel
            _bm_box(bm, (0.12, 0.10, 0.24), (side * GAUGE_HALF, yy + (-0.32 if yy > y_center else 0.32), wheel_r))
        # Stacked elliptical leaf spring pack in bolster window
        for k in range(3):
            _bm_box(bm, (0.14, 0.46 - k * 0.08, 0.035), (sx + side * 0.02, y_center, frame_z - 0.06 + k * 0.045))
        # Pair of coil springs flanking bolster
        for dy in (-0.12, 0.12):
            ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=10, radius1=0.075, radius2=0.075, depth=0.22)
            bmesh.ops.transform(bm, matrix=Matrix.Translation((sx + side * 0.01, y_center + dy, frame_z + 0.02)), verts=ret["verts"])
    # Cross bolster & brake beams
    _bm_box(bm, (GAUGE_HALF * 2.18, 0.36, 0.20), (0, y_center, frame_z + 0.13))
    _bm_box(bm, (GAUGE_HALF * 2.0, 0.10, 0.10), (0, y_center, wheel_r * 0.85))
    _new_obj(f"{name}_frame", bm, mat_frame, parent, smooth=False)


def add_coupler(parent, name, y_pos, mat_iron, facing=1, european=False):
    """Detailed Janney knuckle coupler + cut lever + air hose, OR twin European spring buffers + screw hook."""
    bm = bmesh.new()
    if european:
        for side in (-1, 1):
            bx = side * 0.82
            # Buffer housing baseplate + flange
            _bm_box(bm, (0.24, 0.06, 0.24), (bx, y_pos + facing * 0.04, 0.92))
            ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=12, radius1=0.11, radius2=0.085, depth=0.30)
            bmesh.ops.transform(bm, matrix=Matrix.Translation((bx, y_pos + facing * 0.18, 0.92)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"), verts=ret["verts"])
            ret2 = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=16, radius1=0.18, radius2=0.18, depth=0.05)
            bmesh.ops.transform(bm, matrix=Matrix.Translation((bx, y_pos + facing * 0.35, 0.92)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"), verts=ret2["verts"])
        # Center drawbar hook & dangling coupling link
        _bm_box(bm, (0.12, 0.22, 0.14), (0, y_pos + facing * 0.12, 0.90))
        _bm_box(bm, (0.06, 0.08, 0.22), (0, y_pos + facing * 0.22, 0.78))
    else:
        # Draft gear pocket + shank + sculpted knuckle jaw
        _bm_box(bm, (0.34, 0.18, 0.28), (0, y_pos + facing * 0.04, 0.82))
        _bm_box(bm, (0.18, 0.34, 0.16), (0, y_pos + facing * 0.20, 0.82))
        _bm_box(bm, (0.30, 0.18, 0.24), (0.04, y_pos + facing * 0.37, 0.82))
        _bm_box(bm, (0.12, 0.14, 0.24), (-0.11, y_pos + facing * 0.42, 0.82))
        # Uncoupling cut-lever rod + dangling air-brake hose
        _bm_box(bm, (1.45, 0.032, 0.032), (0, y_pos + facing * 0.12, 0.96))
        _bm_box(bm, (0.06, 0.06, 0.34), (-0.34, y_pos + facing * 0.24, 0.64), rot=(facing * 0.25, 0, 0))
    _new_obj(name, bm, mat_iron, parent, smooth=False)


def add_cowcatcher(parent, name, y_front, mat_pilot, style="american_slatted", mat_trim=None):
    """Slatted V-shaped cowcatcher / pilot, European buffer beam, or John Bull wooden guide pilot."""
    if style == "european":
        add_box(parent, f"{name}_beam", (2.64, 0.24, 0.38), (0, y_front, 0.90), mat_pilot, bevel=0.02)
        add_coupler(parent, f"{name}_buf", y_front + 0.09, mat_trim if mat_trim else mat_pilot, facing=1, european=True)
        return

    add_box(parent, f"{name}_beam", (2.68, 0.28, 0.34), (0, y_front - 0.12, 0.90), mat_pilot, bevel=0.03)
    if mat_trim is not None:
        add_box(parent, f"{name}_btrim", (2.72, 0.06, 0.08), (0, y_front + 0.02, 0.90), mat_trim, bevel=0.01)
    # Front coupler pocket mounted on pilot beam
    add_box(parent, f"{name}_cpk", (0.28, 0.26, 0.22), (0, y_front + 0.08, 0.86), mat_pilot, bevel=0.02)

    tip_y = y_front + 0.88
    base_y = y_front - 0.02
    bm = bmesh.new()
    v_tl = bm.verts.new((-1.15, base_y, 0.78))
    v_tr = bm.verts.new((1.15, base_y, 0.78))
    v_tc = bm.verts.new((0.0, tip_y * 0.88 + base_y * 0.12, 0.72))
    v_bl = bm.verts.new((-1.18, base_y + 0.12, 0.16))
    v_br = bm.verts.new((1.18, base_y + 0.12, 0.16))
    v_bc = bm.verts.new((0.0, tip_y + 0.14, 0.16))
    bm.faces.new((v_tl, v_tc, v_tr))
    bm.faces.new((v_bl, v_br, v_bc))
    bm.faces.new((v_tl, v_bl, v_bc, v_tc))
    bm.faces.new((v_tr, v_tc, v_bc, v_br))
    bm.faces.new((v_tl, v_tr, v_br, v_bl))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _new_obj(f"{name}_wedge", bm, mat_pilot, parent, smooth=False)

    bm_s = bmesh.new()
    for k in range(-6, 7):
        t = abs(k) / 6.4
        sx = k * 0.175
        sy_top = base_y + (1.0 - t) * 0.50
        sy_bot = base_y + 0.15 + (1.0 - t) * 0.78
        _bm_box(bm_s, (0.055, 0.068, 0.72), (sx, (sy_top + sy_bot) * 0.5, 0.48), rot=(-0.48, 0, 0))
    # Horizontal bottom V-bars
    _bm_box(bm_s, (0.08, 1.38, 0.10), (-0.58, base_y + 0.56, 0.19), rot=(0, 0, -0.78))
    _bm_box(bm_s, (0.08, 1.38, 0.10), (0.58, base_y + 0.56, 0.19), rot=(0, 0, 0.78))
    _new_obj(f"{name}_slats", bm_s, mat_pilot, parent, smooth=False)


def add_chimney(parent, name, y_pos, z_base, mat_iron, mat_trim, style="diamond", height=1.35, x_pos=0.0):
    """Steam locomotive smokestack library with riveted flange base & crown ring."""
    if style == "diamond":
        prof = [
            (0.34, 0.0),
            (0.25, 0.12),
            (0.22, height * 0.40),
            (0.58, height * 0.74),
            (0.60, height * 0.78),
            (0.38, height * 0.96),
            (0.40, height),
            (0.25, height),
            (0.20, height * 0.78),
            (0.0, height * 0.75),
        ]
        add_lathe(parent, name, prof, (x_pos, y_pos, z_base), mat_iron, axis="Z", segs=24)
        add_cylinder(parent, f"{name}_ring", 0.61, 0.61, 0.075, (x_pos, y_pos, z_base + height * 0.76), mat_trim, axis="Z", segs=24, bevel=0.01)
        add_cylinder(parent, f"{name}_collar", 0.25, 0.25, 0.06, (x_pos, y_pos, z_base + height * 0.36), mat_trim, axis="Z", segs=20, bevel=0.008)
    elif style == "balloon":
        prof = [
            (0.30, 0.0),
            (0.20, 0.14),
            (0.22, height * 0.35),
            (0.58, height * 0.80),
            (0.52, height * 0.95),
            (0.42, height),
            (0.28, height),
            (0.22, height * 0.75),
            (0.0, height * 0.70),
        ]
        add_lathe(parent, name, prof, (x_pos, y_pos, z_base), mat_iron, axis="Z", segs=22)
        add_cylinder(parent, f"{name}_ring", 0.565, 0.565, 0.065, (x_pos, y_pos, z_base + height * 0.88), mat_trim, axis="Z", segs=22, bevel=0.01)
    elif style == "tall_early":
        prof = [
            (0.28, 0.0),
            (0.20, 0.12),
            (0.18, height * 0.85),
            (0.31, height * 0.96),
            (0.31, height),
            (0.16, height),
            (0.14, height * 0.80),
            (0.0, height * 0.76),
        ]
        add_lathe(parent, name, prof, (x_pos, y_pos, z_base), mat_iron, axis="Z", segs=20)
        add_cylinder(parent, f"{name}_crown", 0.32, 0.32, 0.08, (x_pos, y_pos, z_base + height * 0.96), mat_trim, axis="Z", segs=20, bevel=0.01)
    elif style == "short_modern":
        prof = [
            (0.34, 0.0),
            (0.28, 0.10),
            (0.26, height * 0.86),
            (0.32, height),
            (0.20, height),
            (0.18, height * 0.70),
            (0.0, height * 0.65),
        ]
        add_lathe(parent, name, prof, (x_pos, y_pos, z_base), mat_iron, axis="Z", segs=22)
    else:
        prof = [
            (0.32, 0.0),
            (0.22, 0.12),
            (0.21, height * 0.85),
            (0.30, height * 0.96),
            (0.30, height),
            (0.18, height),
            (0.16, height * 0.80),
            (0.0, height * 0.75),
        ]
        add_lathe(parent, name, prof, (x_pos, y_pos, z_base), mat_iron, axis="Z", segs=22)
        add_cylinder(parent, f"{name}_cap", 0.308, 0.308, 0.065, (x_pos, y_pos, z_base + height * 0.95), mat_trim, axis="Z", segs=22, bevel=0.01)


def add_dome(parent, name, y_pos, z_base, mat_body, mat_trim, radius=0.40, height=0.68, style="fluted", x_pos=0.0):
    """Turned steam dome or sandbox with flanged base, brass molding ring, and rounded cap."""
    if style == "modern":
        prof = [
            (radius * 1.15, 0.0),
            (radius * 1.00, 0.10),
            (radius * 0.96, height * 0.68),
            (radius * 0.78, height * 0.90),
            (radius * 0.42, height * 0.98),
            (0.0, height),
        ]
    else:
        prof = [
            (radius * 1.22, 0.0),
            (radius * 0.92, 0.12),
            (radius * 0.88, height * 0.60),
            (radius * 1.02, height * 0.74),
            (radius * 0.84, height * 0.88),
            (radius * 0.44, height * 0.97),
            (0.0, height),
        ]
    add_lathe(parent, name, prof, (x_pos, y_pos, z_base), mat_body, axis="Z", segs=22)
    if mat_trim is not None and mat_trim != mat_body:
        add_cylinder(parent, f"{name}_band", radius * 1.02, radius * 1.02, 0.065, (x_pos, y_pos, z_base + height * 0.72), mat_trim, axis="Z", segs=22, bevel=0.01)


def add_bell(parent, name, y_pos, z_base, mat_brass, mat_frame):
    """Brass locomotive bell in a cast yoke with clapper & pull arm."""
    prof = [(0.19, 0.0), (0.14, 0.12), (0.11, 0.24), (0.04, 0.30), (0.0, 0.31)]
    add_lathe(parent, f"{name}_bell", prof, (0, y_pos, z_base + 0.06), mat_brass, axis="Z", segs=16)
    bm = bmesh.new()
    for side in (-1, 1):
        _bm_box(bm, (0.04, 0.06, 0.34), (side * 0.19, y_pos, z_base + 0.16))
    _bm_box(bm, (0.42, 0.06, 0.05), (0, y_pos, z_base + 0.34))
    _new_obj(f"{name}_yoke", bm, mat_frame, parent, smooth=False)


def add_headlamp(parent, name, y_pos, z_pos, mat_brass, mat_lens, mat_iron, size=0.46, x_pos=0.0):
    """Detailed oil/electric headlamp with smokebox-attached bracket, brass bezel & glowing lens."""
    add_box(parent, f"{name}_shelf", (size * 1.18, size * 1.35, 0.07), (x_pos, y_pos - size * 0.14, z_pos - size * 0.52), mat_iron, bevel=0.01)
    # Curved iron support brackets anchored straight back into the smokebox front
    for side in (-1, 1):
        add_box(parent, f"{name}_brk_{side}", (0.055, size * 1.15, 0.16), (x_pos + side * size * 0.42, y_pos - size * 0.28, z_pos - size * 0.62), mat_iron, bevel=0.01, rot=(0.45, 0, 0))
    add_box(parent, f"{name}_case", (size * 0.94, size * 0.86, size * 0.96), (x_pos, y_pos, z_pos), mat_brass, bevel=0.03)
    add_cylinder(parent, f"{name}_bezel", size * 0.40, size * 0.38, 0.14, (x_pos, y_pos + size * 0.43, z_pos), mat_brass, axis="Y", segs=18, bevel=0.015)
    add_cylinder(parent, f"{name}_lens", size * 0.31, size * 0.31, 0.05, (x_pos, y_pos + size * 0.50, z_pos), mat_lens, axis="Y", segs=18, bevel=0.0)
    add_cylinder(parent, f"{name}_cap", size * 0.22, size * 0.14, 0.18, (x_pos, y_pos, z_pos + size * 0.57), mat_brass, axis="Z", segs=14, bevel=0.01)


def add_steam_cylinders_and_rods(parent, name, y_cyl, drive_ys, drive_r, mat_cyl, mat_brass, mat_steel, mat_iron=None):
    """Twin cylinders with lagging bands, twin guidebars, crosshead, fluted rods, valve gear & leaf springs."""
    cyl_z = drive_r * 0.88
    cyl_r = min(0.36, drive_r * 0.48)
    cyl_len = max(0.88, drive_r * 1.35)
    mat_spr = mat_iron if mat_iron is not None else mat_cyl
    for side in (-1, 1):
        cx = side * (GAUGE_HALF + 0.34)
        add_cylinder(parent, f"{name}_cyl_{side}", cyl_r, cyl_r, cyl_len, (cx, y_cyl, cyl_z), mat_cyl, axis="Y", segs=20, bevel=0.02)
        for end in (-1, 1):
            add_cylinder(
                parent,
                f"{name}_cap_{side}_{end}",
                cyl_r * 0.94,
                cyl_r * 0.94,
                0.08,
                (cx, y_cyl + end * (cyl_len * 0.50), cyl_z),
                mat_brass,
                axis="Y",
                segs=18,
                bevel=0.015,
            )
        # Cylinder jacket brass bands & top steam chest with valve stem gland
        for by in (-cyl_len * 0.28, cyl_len * 0.28):
            add_cylinder(parent, f"{name}_cband_{side}_{by:.2f}", cyl_r + 0.018, cyl_r + 0.018, 0.045, (cx, y_cyl + by, cyl_z), mat_brass, axis="Y", segs=18, bevel=0.008)
        add_box(parent, f"{name}_vc_{side}", (cyl_r * 1.15, cyl_len * 0.80, cyl_r * 0.72), (cx - side * 0.04, y_cyl, cyl_z + cyl_r * 1.08), mat_cyl, bevel=0.02)
        add_cylinder(parent, f"{name}_vcap_{side}", cyl_r * 0.34, cyl_r * 0.34, cyl_len * 0.94, (cx - side * 0.04, y_cyl, cyl_z + cyl_r * 1.08), mat_brass, axis="Y", segs=12, bevel=0.01)

        if not drive_ys:
            continue
        rod_x = side * (GAUGE_HALF + 0.16)
        pin_z = drive_r * 0.56
        # Coupling rod + raised brass bearing bosses at each driving crankpin
        if len(drive_ys) >= 2:
            y_min, y_max = min(drive_ys), max(drive_ys)
            add_box(parent, f"{name}_crod_{side}", (0.065, (y_max - y_min) + 0.24, 0.125), (rod_x, (y_min + y_max) * 0.5, pin_z), mat_steel, bevel=0.014)
        for i, yy in enumerate(drive_ys):
            add_cylinder(parent, f"{name}_boss_{side}_{i}", 0.095, 0.095, 0.09, (rod_x + side * 0.02, yy, pin_z), mat_brass, axis="X", segs=12, bevel=0.01)
            # Overhung semi-elliptical leaf spring above driving axlebox!
            add_leaf_spring(parent, f"{name}_spr_{side}_{i}", side * (GAUGE_HALF + 0.04), yy, drive_r * 1.48, min(1.05, drive_r * 1.32), mat_spr)

        # Twin steel slidebars + sliding crosshead block + piston rod
        sb_y = y_cyl - cyl_len * 0.5 - 0.54
        bm_vg = bmesh.new()
        _bm_box(bm_vg, (0.065, 1.12, 0.055), (cx - side * 0.11, sb_y, cyl_z + 0.11))
        _bm_box(bm_vg, (0.065, 1.12, 0.055), (cx - side * 0.11, sb_y, cyl_z - 0.11))
        _bm_box(bm_vg, (0.14, 0.26, 0.26), (cx - side * 0.11, sb_y - 0.12, cyl_z))  # crosshead
        _bm_box(bm_vg, (0.055, 0.65, 0.055), (cx - side * 0.11, y_cyl - cyl_len * 0.5 - 0.26, cyl_z))  # piston rod
        # Valve gear eccentric return rod + expansion link
        target_y = drive_ys[min(1, len(drive_ys) - 1)]
        _bm_box(bm_vg, (0.045, 0.10, 0.42), (rod_x + side * 0.09, sb_y - 0.35, cyl_z + 0.16))  # expansion link
        _bm_box(bm_vg, (0.045, abs(sb_y - target_y) + 0.15, 0.055), (rod_x + side * 0.09, (sb_y + target_y) * 0.5, pin_z + 0.24))  # eccentric rod
        _new_obj(f"{name}_vg_{side}", bm_vg, mat_steel, parent, smooth=False)

        # Main connecting rod from crosshead to main driving crankpin
        ch_y = sb_y - 0.12
        dy = ch_y - target_y
        dz = cyl_z - pin_z
        rod_len = math.hypot(dy, dz)
        pitch = math.atan2(dz, dy)
        add_box(
            parent,
            f"{name}_mrod_{side}",
            (0.072, rod_len, 0.13),
            (rod_x + side * 0.065, (ch_y + target_y) * 0.5, (cyl_z + pin_z) * 0.5),
            mat_steel,
            bevel=0.014,
            rot=(pitch, 0, 0),
        )


def add_steam_cab(
    parent,
    name,
    y_back,
    y_front,
    z_floor,
    width,
    height,
    mat_body,
    mat_roof,
    mat_glass,
    mat_trim,
    mat_interior=None,
    overhang_back=0.48,
    overhang_front=0.20,
):
    """High-detail cab with dark recessed interior, raised window frames & sashes, brass trim, grabs & roof hatch."""
    cab_len = y_front - y_back
    yc = (y_back + y_front) * 0.5
    waist_h = height * 0.45
    win_h = height * 0.43
    hdr_h = height * 0.12
    win_z = z_floor + waist_h + win_h * 0.5

    # Deep dark recessed interior cavity + boiler backhead inside cab
    if mat_interior is not None:
        add_box(parent, f"{name}_int", (width - 0.26, cab_len - 0.22, height - 0.14), (0, yc, z_floor + height * 0.5), mat_interior, bevel=0.01)

    # Lower waist panels (side & front walls leaving rear open for footplate depth!)
    add_box(parent, f"{name}_floor", (width - 0.04, cab_len + 0.10, 0.12), (0, yc, z_floor + 0.04), mat_interior if mat_interior else mat_body, bevel=0.01)
    add_box(parent, f"{name}_front_lo", (width, 0.22, waist_h), (0, y_front - 0.11, z_floor + waist_h * 0.5), mat_body, bevel=0.025)
    for side in (-1, 1):
        sx = side * (width * 0.5 - 0.09)
        add_box(parent, f"{name}_wside_{side}", (0.18, cab_len, waist_h), (sx, yc, z_floor + waist_h * 0.5), mat_body, bevel=0.025)
        # Raised recessed side molding panel on waist
        add_box(parent, f"{name}_wpan_{side}", (0.04, cab_len * 0.78, waist_h * 0.62), (side * (width * 0.5 + 0.01), yc, z_floor + waist_h * 0.50), mat_body, bevel=0.01)
        # Rear partial bulkhead pillar leaving authentic open cab gangway
        add_box(parent, f"{name}_rpost_{side}", (0.46, 0.16, height), (side * (width * 0.5 - 0.23), y_back + 0.08, z_floor + height * 0.5), mat_body, bevel=0.018)
        # Cab rear brass grab irons & boarding stirrup steps
        add_cylinder(parent, f"{name}_grab_{side}", 0.022, 0.022, height * 0.55, (side * (width * 0.5 + 0.05), y_back + 0.04, z_floor + height * 0.46), mat_trim if mat_trim else mat_body, axis="Z", segs=8, bevel=0.0)
        add_box(parent, f"{name}_step_{side}", (0.20, 0.36, 0.06), (side * (width * 0.5 - 0.08), y_back + 0.18, z_floor - 0.26), mat_roof, bevel=0.008)

    if mat_trim is not None:
        # Split waist belt into left, right, and front strips so the open rear cab gangway stays unobstructed.
        for side in (-1, 1):
            add_box(parent, f"{name}_belt_{side}", (0.06, cab_len + 0.05, 0.085), (side * (width * 0.5 + 0.015), yc, z_floor + waist_h), mat_trim, bevel=0.01)
        add_box(parent, f"{name}_belt_f", (width + 0.06, 0.06, 0.085), (0, y_front + 0.01, z_floor + waist_h), mat_trim, bevel=0.01)

    # Recessed glass panes + protruding framed window sashes, sills & mullions
    add_box(parent, f"{name}_glass", (width - 0.16, cab_len - 0.24, win_h - 0.04), (0, yc, win_z), mat_glass, bevel=0.008)
    add_box(parent, f"{name}_front_hi", (width, 0.24, win_h + hdr_h), (0, y_front - 0.12, win_z + hdr_h * 0.5), mat_body, bevel=0.02)

    bm_fr = bmesh.new()
    for side in (-1, 1):
        px = side * (width * 0.5 - 0.08)
        fx = side * (width * 0.5 + 0.012)
        # Main corner & center window piers
        _bm_box(bm_fr, (0.17, 0.22, win_h), (px, y_back + 0.11, win_z))
        _bm_box(bm_fr, (0.17, 0.16, win_h), (px, yc, win_z))
        _bm_box(bm_fr, (0.18, cab_len, hdr_h), (px, yc, z_floor + height - hdr_h * 0.5))
        # Protruding window sill, top casing & sash muntin bars for both side windows!
        _bm_box(bm_fr, (0.07, cab_len - 0.10, 0.065), (fx, yc, z_floor + waist_h + 0.03))
        _bm_box(bm_fr, (0.06, cab_len - 0.10, 0.065), (fx, yc, z_floor + waist_h + win_h - 0.02))
        for wy in (y_back + cab_len * 0.27, y_back + cab_len * 0.73):
            _bm_box(bm_fr, (0.045, cab_len * 0.34, 0.04), (fx - side * 0.03, wy, win_z + 0.02))
        # Front brass spectacle window frames overlooking boiler
        _bm_box(bm_fr, (0.42, 0.06, 0.52), (side * (width * 0.34), y_front + 0.02, win_z + 0.04))
    _new_obj(f"{name}_frames", bm_fr, mat_body, parent, smooth=False)

    # Front spectacle glass panes
    for side in (-1, 1):
        add_box(parent, f"{name}_fwin_{side}", (0.32, 0.08, 0.42), (side * (width * 0.34), y_front + 0.03, win_z + 0.04), mat_glass, bevel=0.008)

    # Arched overhanging cab roof + raised ventilator hatch
    hw = width * 0.5 + 0.22
    z_eave = z_floor + height - 0.02
    z_crown = z_eave + 0.30
    roof_prof = [
        (-hw, z_eave - 0.05),
        (-hw, z_eave + 0.05),
        (-hw * 0.55, z_crown - 0.06),
        (0.0, z_crown),
        (hw * 0.55, z_crown - 0.06),
        (hw, z_eave + 0.05),
        (hw, z_eave - 0.05),
        (hw * 0.55, z_crown - 0.14),
        (0.0, z_crown - 0.08),
        (-hw * 0.55, z_crown - 0.14),
    ]
    add_extruded_profile_y(
        parent,
        f"{name}_roof",
        roof_prof,
        y_back - overhang_back,
        y_front + overhang_front,
        mat_roof,
        bevel=0.02,
    )
    add_box(parent, f"{name}_hatch", (0.78, 0.62, 0.12), (0, yc, z_crown + 0.04), mat_roof, bevel=0.02)


def add_weatherboard(parent, name, y_back, y_front, z_floor, width, height, mat_body, mat_trim, mat_glass, mat_iron):
    """Authentic early Victorian open footplate with curved front weatherboard & brass spectacle rings (no box cab!)."""
    yc = (y_back + y_front) * 0.5
    foot_len = y_front - y_back
    # Planked/iron footplate floor + side brass/iron railings
    add_box(parent, f"{name}_floor", (width, foot_len, 0.14), (0, yc, z_floor), mat_iron, bevel=0.015)
    for side in (-1, 1):
        sx = side * (width * 0.5 - 0.06)
        add_box(parent, f"{name}_sheet_{side}", (0.10, foot_len * 0.72, height * 0.42), (sx, yc + 0.12, z_floor + height * 0.22), mat_body, bevel=0.015)
        add_cylinder(parent, f"{name}_hrail_{side}", 0.026, 0.026, foot_len * 0.85, (sx, yc, z_floor + height * 0.52), mat_trim, axis="Y", segs=8, bevel=0.0)
        add_cylinder(parent, f"{name}_post_{side}", 0.026, 0.026, height * 0.54, (sx, y_back + 0.14, z_floor + height * 0.27), mat_trim, axis="Z", segs=8, bevel=0.0)

    # Tall curved front weatherboard bulkhead with brass top rim & twin circular brass spectacles
    wb_h = height * 0.86
    wb_prof = [
        (-width * 0.48, z_floor + 0.05),
        (-width * 0.48, z_floor + wb_h * 0.76),
        (-width * 0.28, z_floor + wb_h * 0.96),
        (0.0, z_floor + wb_h),
        (width * 0.28, z_floor + wb_h * 0.96),
        (width * 0.48, z_floor + wb_h * 0.76),
        (width * 0.48, z_floor + 0.05),
    ]
    add_extruded_profile_y(parent, f"{name}_wb", wb_prof, y_front - 0.12, y_front + 0.04, mat_body, bevel=0.018)
    for side in (-1, 1):
        add_ring(parent, f"{name}_spec_{side}", 0.22, 0.16, 0.20, (side * width * 0.28, y_front - 0.04, z_floor + wb_h * 0.72), mat_trim, axis="Y", segs=18)
        add_cylinder(parent, f"{name}_sgl_{side}", 0.16, 0.16, 0.18, (side * width * 0.28, y_front - 0.04, z_floor + wb_h * 0.72), mat_glass, axis="Y", segs=16, bevel=0.0)
    # Visible dark iron boiler backhead & brass regulator lever on the open footplate
    add_box(parent, f"{name}_backhead", (1.05, 0.35, height * 0.56), (0, y_front - 0.28, z_floor + height * 0.32), mat_iron, bevel=0.04)
    add_cylinder(parent, f"{name}_reg", 0.032, 0.032, 0.52, (0.18, y_front - 0.48, z_floor + height * 0.48), mat_trim, axis="Z", segs=8, bevel=0.0)


def add_heaped_load(parent, name, y0, y1, width, z_base, mound_h, mat, seed=1, lumps=True):
    """Organic 3D heaped bulk cargo mound PLUS faceted 3D rock/coal chunks across the surface."""
    bm = bmesh.new()
    nx, ny = 8, 16
    verts = []

    def surface_z(u, v):
        ex = math.sin(u * math.pi)
        ey = math.sin(v * math.pi)
        env = (ex ** 0.68) * (ey ** 0.52)
        h_var = (
            0.55 * math.sin(u * 18.0 + v * 25.0 + seed * 3.1)
            + 0.30 * math.cos(u * 29.0 - v * 37.0 + seed * 1.7)
        )
        return z_base + max(0.0, env * mound_h * (1.0 + 0.18 * h_var))

    for iy in range(ny + 1):
        v = iy / ny
        yy = y0 + (y1 - y0) * v
        row = []
        for ix in range(nx + 1):
            u = ix / nx
            xx = (u - 0.5) * width
            row.append(bm.verts.new((xx, yy, surface_z(u, v))))
        verts.append(row)
    for iy in range(ny):
        for ix in range(nx):
            bm.faces.new((verts[iy][ix], verts[iy][ix + 1], verts[iy + 1][ix + 1], verts[iy + 1][ix]))

    if lumps:
        rng = random.Random(seed * 997 + 13)
        n_lumps = max(54, int((y1 - y0) * width * 3.8))
        for _ in range(n_lumps):
            u = rng.uniform(0.07, 0.93)
            v = rng.uniform(0.05, 0.95)
            xx = (u - 0.5) * width
            yy = y0 + (y1 - y0) * v
            zz = surface_z(u, v)
            r = rng.uniform(0.10, 0.24)
            ret = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r)
            lverts = ret["verts"]
            sx = rng.uniform(0.75, 1.35)
            sy = rng.uniform(0.75, 1.35)
            sz = rng.uniform(0.55, 1.05)
            rot = Euler((rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28)), "XYZ").to_matrix().to_4x4()
            for lv in lverts:
                lv.co.x *= sx * rng.uniform(0.82, 1.18)
                lv.co.y *= sy * rng.uniform(0.82, 1.18)
                lv.co.z *= sz * rng.uniform(0.82, 1.18)
            bmesh.ops.transform(bm, matrix=Matrix.Translation((xx, yy, zz + r * 0.20)) @ rot, verts=lverts)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _new_obj(name, bm, mat, parent, smooth=False)


def build_steam_locomotive(parent, spec, pal):
    """Build a historically accurate, high-detail 4.0x steam locomotive from a spec dict."""
    L = spec["length"]
    half_L = L * 0.5
    mat_boiler = spec.get("mat_boiler", pal["iron"])
    mat_smokebox = spec.get("mat_smokebox", pal["smokebox"])
    mat_cab = spec.get("mat_cab", pal["red_cab_wood"])
    mat_roof = spec.get("mat_roof", pal["roof_dark"])
    mat_trim = spec.get("mat_trim", pal["brass"])
    mat_wheel = spec.get("mat_wheel", pal["red_american"])
    mat_pilot = spec.get("mat_pilot", mat_cab)
    mat_chassis = pal["chassis"]
    mat_steel = pal["steel"]
    mat_frame_outside = spec.get("mat_frame_outside", None)

    pilot_style = spec.get("pilot", "american_slatted")
    pilot_len = 0.85 if pilot_style != "european" else 0.35
    y_frame_front = half_L - pilot_len
    y_frame_back = -half_L + 0.20
    frame_len = y_frame_front - y_frame_back

    add_box(parent, "chassis_main", (1.65, frame_len, 0.38), (0, (y_frame_front + y_frame_back) * 0.5, 0.92), mat_chassis, bevel=0.03)
    # Optional Victorian outside sandwich frames (e.g. GWR Iron Duke gold-rimmed frames!)
    if mat_frame_outside is not None:
        for side in (-1, 1):
            add_box(parent, f"outframe_{side}", (0.14, frame_len * 0.98, 0.44), (side * 1.12, (y_frame_front + y_frame_back) * 0.5, 1.06), mat_frame_outside, bevel=0.02)

    rb_z = spec.get("rb_z", 1.58)
    cab_style = spec.get("cab_style", "enclosed")  # enclosed | weatherboard | open
    cab_len = spec.get("cab_len", min(2.35, L * 0.25))
    if cab_style != "enclosed":
        cab_len = min(cab_len, 1.65)
    y_cab_back = y_frame_back + 0.15
    y_cab_front = y_cab_back + cab_len
    rb_y0 = y_cab_front - 0.1
    rb_y1 = y_frame_front + 0.05
    for side in (-1, 1):
        add_box(parent, f"rboard_{side}", (0.34, rb_y1 - rb_y0, 0.08), (side * 1.18, (rb_y0 + rb_y1) * 0.5, rb_z), mat_chassis, bevel=0.01)
        add_box(parent, f"rtrim_{side}", (0.048, rb_y1 - rb_y0, 0.095), (side * 1.35, (rb_y0 + rb_y1) * 0.5, rb_z), mat_trim, bevel=0.005)

    # Under-running-board air brake reservoir tank & Westinghouse pump (mounted flush to chassis/boiler)
    if cab_style == "enclosed" and (rb_y1 - rb_y0) > 3.2:
        add_cylinder(parent, "air_tank", 0.21, 0.21, 1.45, (1.02, (rb_y0 + rb_y1) * 0.46, rb_z - 0.22), mat_chassis, axis="Y", segs=14, bevel=0.02)
        add_cylinder(parent, "air_pump", 0.16, 0.16, 0.68, (-0.98, y_cab_front + 0.85, rb_z + 0.34), mat_chassis, axis="Z", segs=12, bevel=0.015)

    add_cowcatcher(parent, "pilot", y_frame_front, mat_pilot, style=pilot_style, mat_trim=mat_chassis if pilot_style == "european" else mat_trim)
    add_coupler(parent, "rear_coupler", y_frame_back - 0.05, mat_chassis, facing=-1, european=(pilot_style == "european"))

    wheels = spec.get("wheels", (4, 4, 0))
    drive_r = spec.get("drive_r", 0.78)
    lead_r = spec.get("lead_r", 0.42)
    trail_r = spec.get("trail_r", 0.48)

    lead_axles = wheels[0] // 2
    trail_axles = wheels[-1] // 2
    drive_groups = [w // 2 for w in wheels[1:-1]]
    total_drive_axles = sum(drive_groups)

    y_w_front = y_frame_front - 0.42
    y_w_back = y_frame_back + 0.55

    lead_span = 0.0
    if lead_axles > 0:
        lead_step = lead_r * 2.25
        lead_span = lead_step * max(1, lead_axles)
        y_lead_start = y_w_front - lead_r * 0.85
        for i in range(lead_axles):
            yy = y_lead_start - i * lead_step
            add_spoked_wheel_pair(parent, f"lead_{i}", yy, lead_r, mat_wheel, mat_steel, mat_steel, spokes=10, counterweight=False, width=0.14)
        if lead_axles >= 2:
            yc_lead = y_lead_start - 0.5 * (lead_axles - 1) * lead_step
            for side in (-1, 1):
                add_box(parent, f"lead_sf_{side}", (0.11, lead_step + 0.52, 0.16), (side * (GAUGE_HALF + 0.14), yc_lead, lead_r), mat_chassis, bevel=0.015)

    trail_span = 0.0
    if trail_axles > 0:
        trail_step = trail_r * 2.25
        trail_span = trail_step * max(1, trail_axles)
        y_trail_end = y_w_back + trail_r * 0.85
        for i in range(trail_axles):
            yy = y_trail_end + i * trail_step
            add_spoked_wheel_pair(parent, f"trail_{i}", yy, trail_r, mat_wheel, mat_steel, mat_steel, spokes=10, counterweight=False, width=0.14)

    y_drv_front = y_w_front - lead_span - 0.25
    y_drv_back = y_w_back + trail_span + (0.25 if trail_axles > 0 else 0.15)
    if y_drv_front <= y_drv_back + 0.3:
        y_drv_front = y_w_front - 0.4
        y_drv_back = y_w_back + 0.4

    drv_avail = max(0.8, y_drv_front - y_drv_back)
    if total_drive_axles > 1:
        max_r = (drv_avail / (total_drive_axles - 0.5)) * 0.46
        drive_r = min(drive_r, max(0.45, max_r))

    all_drive_ys = []
    if len(drive_groups) == 1:
        n = drive_groups[0]
        if n == 1:
            ys = [(y_drv_front + y_drv_back) * 0.5]
        else:
            step = min(drive_r * 2.22, drv_avail / max(1, n - 1))
            span = step * (n - 1)
            yc = (y_drv_front + y_drv_back) * 0.5
            ys = [yc + span * 0.5 - i * step for i in range(n)]
        n_sp = 20 if drive_r >= 0.95 else 14
        for i, yy in enumerate(ys):
            add_spoked_wheel_pair(parent, f"drv_{i}", yy, drive_r, mat_wheel, mat_steel, mat_steel, spokes=n_sp, counterweight=True)
        all_drive_ys.append(ys)
    else:
        mid = (y_drv_front + y_drv_back) * 0.5
        gap = 0.55
        halves = [(y_drv_front, mid + gap * 0.5), (mid - gap * 0.5, y_drv_back)]
        for gi, (n, (yf, yb)) in enumerate(zip(drive_groups, halves)):
            step = min(drive_r * 2.15, (yf - yb) / max(1, n - 1))
            span = step * (n - 1)
            yc = (yf + yb) * 0.5
            ys = [yc + span * 0.5 - i * step for i in range(n)]
            for i, yy in enumerate(ys):
                add_spoked_wheel_pair(parent, f"drv_{gi}_{i}", yy, drive_r, mat_wheel, mat_steel, mat_steel, spokes=14, counterweight=True)
            all_drive_ys.append(ys)

    # Large curved upper wheel splasher arches for Iron Duke single-driver (above running board only!)
    if spec.get("splashers", False) and all_drive_ys:
        for yy in all_drive_ys[0]:
            sr = drive_r + 0.14
            for side in (-1, 1):
                sx = side * (GAUGE_HALF + 0.10)
                for is_trim, r_out, r_in, w_sp, mat_sp in (
                    (False, sr, sr - 0.18, 0.34, mat_boiler),
                    (True, sr + 0.028, sr - 0.03, 0.37, mat_trim),
                ):
                    bm_sp = bmesh.new()
                    n_seg = 16
                    hw = w_sp * 0.5
                    vo_l, vo_r, vi_l, vi_r = [], [], [], []
                    for k in range(n_seg + 1):
                        a = math.pi * k / n_seg  # 0..pi = upper semicircle only!
                        ca, sa = math.cos(a), math.sin(a)
                        vo_l.append(bm_sp.verts.new((sx - hw, yy + r_out * ca, drive_r + r_out * sa)))
                        vo_r.append(bm_sp.verts.new((sx + hw, yy + r_out * ca, drive_r + r_out * sa)))
                        vi_l.append(bm_sp.verts.new((sx - hw, yy + r_in * ca, drive_r + r_in * sa)))
                        vi_r.append(bm_sp.verts.new((sx + hw, yy + r_in * ca, drive_r + r_in * sa)))
                    for k in range(n_seg):
                        bm_sp.faces.new((vo_l[k], vo_l[k + 1], vo_r[k + 1], vo_r[k]))
                        bm_sp.faces.new((vi_r[k], vi_r[k + 1], vi_l[k + 1], vi_l[k]))
                        bm_sp.faces.new((vi_r[k], vo_r[k], vo_r[k + 1], vi_r[k + 1]))
                        bm_sp.faces.new((vo_l[k], vi_l[k], vi_l[k + 1], vo_l[k + 1]))
                    bmesh.ops.recalc_face_normals(bm_sp, faces=bm_sp.faces)
                    _new_obj(f"splash_{'t' if is_trim else 'b'}_{side}_{yy:.1f}", bm_sp, mat_sp, parent, smooth=True)

    if not spec.get("inside_cylinders", False):
        for gi, ys in enumerate(all_drive_ys):
            if gi == 0:
                y_cyl = min(y_frame_front - 0.55, max(ys) + drive_r + 0.85)
            else:
                y_cyl = max(ys) + drive_r + 0.55
            add_steam_cylinders_and_rods(parent, f"eng_{gi}", y_cyl, ys, drive_r, mat_smokebox, mat_trim, mat_steel, mat_chassis)

    # Boiler & Smokebox
    camelback = spec.get("camelback", False)
    boiler_r = spec.get("boiler_r", 0.78)
    boiler_z = spec.get("boiler_z", max(1.66, drive_r + boiler_r * 0.88 + 0.24))
    y_smoke_front = y_frame_front - 0.20
    smoke_len = min(1.85, (y_smoke_front - y_cab_front) * 0.28)
    y_smoke_back = y_smoke_front - smoke_len
    y_boiler_back = (y_frame_back + 0.35) if camelback else (y_cab_front + 0.05)
    boiler_len = max(1.2, y_smoke_back - y_boiler_back)

    add_cylinder(
        parent,
        "boiler",
        boiler_r,
        boiler_r * 0.96,
        boiler_len,
        (0, (y_boiler_back + y_smoke_back) * 0.5, boiler_z),
        mat_boiler,
        axis="Y",
        segs=36,
        bevel=0.02,
    )
    n_bands = max(4, int(boiler_len / 0.95))
    for i in range(n_bands):
        by = y_boiler_back + (i + 0.5) * (boiler_len / n_bands)
        add_cylinder(parent, f"bband_{i}", boiler_r + 0.032, boiler_r + 0.032, 0.085, (0, by, boiler_z), mat_trim, axis="Y", segs=36, bevel=0.012)
        if i % 2 == 0:
            add_rivet_ring(parent, f"briv_{i}", by + 0.055, boiler_z, boiler_r + 0.012, mat_boiler, count=22, r_rivet=0.020)

    # Firebox (square/belpaire or tall Gothic/haystack brass dome on early 1830s-1850s engines!)
    fb_style = spec.get("firebox_style", "standard")
    if fb_style == "haystack":
        add_box(parent, "firebox", (boiler_r * 2.02, 1.25, boiler_r * 1.55), (0, y_boiler_back + 0.58, boiler_z - 0.20), mat_boiler, bevel=0.08)
        add_dome(parent, "fb_haystack", y_boiler_back + 0.58, boiler_z + boiler_r * 0.52, spec.get("mat_dome", mat_trim), mat_trim, radius=boiler_r * 0.86, height=1.18, style="fluted")
    else:
        add_box(parent, "firebox", (boiler_r * 1.85, min(1.6, boiler_len * 0.42), boiler_r * 1.45), (0, y_boiler_back + 0.65, boiler_z - 0.35), mat_boiler, bevel=0.06)

    # Optional riveted side water tanks for tank engines (e.g. Vulcan)
    if spec.get("side_tanks", False):
        tank_len = boiler_len * 0.72
        for side in (-1, 1):
            add_box(parent, f"stank_{side}", (0.56, tank_len, 1.15), (side * (boiler_r + 0.24), y_boiler_back + tank_len * 0.52, boiler_z - 0.14), mat_cab, bevel=0.035)
            add_cylinder(parent, f"stcap_{side}", 0.14, 0.14, 0.12, (side * (boiler_r + 0.24), y_boiler_back + tank_len * 0.80, boiler_z + 0.48), mat_trim, axis="Z", segs=12, bevel=0.01)

    # Smokebox with protruding 3D rivet rings, door hinges & locking dart handles
    add_cylinder(
        parent,
        "smokebox",
        boiler_r * 0.99,
        boiler_r * 0.99,
        smoke_len,
        (0, (y_smoke_back + y_smoke_front) * 0.5, boiler_z),
        mat_smokebox,
        axis="Y",
        segs=36,
        bevel=0.025,
    )
    add_rivet_ring(parent, "sriv_f", y_smoke_front - 0.08, boiler_z, boiler_r + 0.006, mat_smokebox, count=24, r_rivet=0.024)
    add_rivet_ring(parent, "sriv_b", y_smoke_back + 0.08, boiler_z, boiler_r + 0.006, mat_smokebox, count=24, r_rivet=0.024)
    add_cylinder(parent, "smoke_door", boiler_r * 0.74, boiler_r * 0.64, 0.18, (0, y_smoke_front + 0.06, boiler_z), mat_smokebox, axis="Y", segs=26, bevel=0.02)
    add_cylinder(parent, "smoke_plate", 0.19, 0.19, 0.08, (0, y_smoke_front + 0.16, boiler_z), mat_trim, axis="Y", segs=16, bevel=0.01)
    # Smokebox door hinge straps & locking dart handles
    bm_sd = bmesh.new()
    for dz in (-0.22, 0.22):
        _bm_box(bm_sd, (boiler_r * 0.72, 0.05, 0.055), (-boiler_r * 0.22, y_smoke_front + 0.14, boiler_z + dz))
    _bm_box(bm_sd, (0.04, 0.07, 0.28), (0, y_smoke_front + 0.21, boiler_z + 0.08))
    _bm_box(bm_sd, (0.24, 0.07, 0.04), (0.08, y_smoke_front + 0.21, boiler_z))
    _new_obj("smoke_hinges", bm_sd, mat_trim, parent, smooth=False)
    add_box(parent, "smoke_saddle", (1.60, smoke_len * 0.80, boiler_z - 0.85), (0, (y_smoke_back + y_smoke_front) * 0.5, 0.85 + (boiler_z - 0.85) * 0.5), mat_chassis, bevel=0.03)

    # Full-length handrails mounted on individual turned stanchion posts!
    hr_len = (y_smoke_front - y_boiler_back) * 0.96
    hr_yc = (y_boiler_back + y_smoke_front) * 0.5
    hr_z = boiler_z + boiler_r * 0.30
    n_stan = max(4, int(hr_len / 1.35))
    for side in (-1, 1):
        hx = side * (boiler_r + 0.14)
        add_cylinder(parent, f"handrail_{side}", 0.030, 0.030, hr_len, (hx, hr_yc, hr_z), mat_trim, axis="Y", segs=8, bevel=0.0)
        bm_st = bmesh.new()
        for k in range(n_stan + 1):
            sy = (y_boiler_back + 0.20) + k * ((hr_len - 0.30) / n_stan)
            _bm_box(bm_st, (0.16, 0.042, 0.042), (side * (boiler_r + 0.06), sy, hr_z))
        _new_obj(f"stanchions_{side}", bm_st, mat_trim, parent, smooth=False)

    stack_style = spec.get("stack", "diamond")
    stack_h = spec.get("stack_h", 1.38)
    add_chimney(parent, "chimney", y_smoke_back + smoke_len * 0.52, boiler_z + boiler_r * 0.88, mat_smokebox, mat_trim, style=stack_style, height=stack_h)

    dome_mat = spec.get("mat_dome", mat_trim)
    dome_style = spec.get("dome_style", "fluted")
    if fb_style != "haystack":
        sd_y = y_boiler_back + boiler_len * 0.28
        add_dome(parent, "steam_dome", sd_y, boiler_z + boiler_r * 0.86, dome_mat, mat_trim, radius=boiler_r * 0.50, height=0.76, style=dome_style)
        # Brass safety valves & steam whistle behind steam dome
        for sx in (-0.14, 0.14):
            add_cylinder(parent, f"svalve_{sx:.2f}", 0.055, 0.045, 0.34, (sx, sd_y - 0.52, boiler_z + boiler_r + 0.14), pal["brass"], axis="Z", segs=10, bevel=0.01)
        add_cylinder(parent, "whistle", 0.065, 0.065, 0.42, (0.28, sd_y - 0.42, boiler_z + boiler_r + 0.22), pal["brass"], axis="Z", segs=12, bevel=0.01)
    if boiler_len > 2.2 and spec.get("sand_dome", True):
        sand_y = y_boiler_back + boiler_len * 0.70
        add_dome(parent, "sand_dome", sand_y, boiler_z + boiler_r * 0.86, dome_mat, mat_trim, radius=boiler_r * 0.45, height=0.66, style=dome_style)
    if spec.get("bell", True):
        add_bell(parent, "bell", y_smoke_back - 0.35, boiler_z + boiler_r * 0.95, pal["brass"], mat_chassis)

    if spec.get("headlamp", True):
        hl_z = boiler_z + boiler_r * 0.62 if spec.get("high_headlamp", True) else boiler_z
        add_headlamp(parent, "headlamp", y_smoke_front + 0.16, hl_z, pal["brass"], pal["headlamp"], mat_chassis, size=spec.get("hl_size", 0.48))

    cab_w = spec.get("cab_w", 2.75)
    cab_h = spec.get("cab_h", 2.15)
    if camelback:
        cb_mid = (y_boiler_back + y_smoke_back) * 0.50
        add_steam_cab(parent, "cab", cb_mid - cab_len * 0.5, cb_mid + cab_len * 0.5, spec.get("cab_z", 1.56), cab_w, cab_h * 0.92, mat_cab, mat_roof, pal["cab_glass"], mat_trim, mat_interior=pal["interior"], overhang_back=0.18, overhang_front=0.18)
        add_box(parent, "wootten", (2.35, 1.65, 1.35), (0, y_frame_back + 1.05, 1.85), mat_boiler, bevel=0.06)
    elif cab_style == "weatherboard":
        add_weatherboard(parent, "wboard", y_cab_back, y_cab_front, spec.get("cab_z", 1.32), cab_w * 0.88, cab_h, mat_cab, mat_trim, pal["cab_glass"], mat_chassis)
    elif cab_style == "open":
        add_box(parent, "open_deck", (cab_w * 0.82, cab_len, 0.14), (0, (y_cab_back + y_cab_front) * 0.5, 1.24), pal["wood_dark"], bevel=0.015)
        for side in (-1, 1):
            add_cylinder(parent, f"or_{side}", 0.028, 0.028, cab_len, (side * cab_w * 0.38, (y_cab_back + y_cab_front) * 0.5, 2.05), mat_chassis, axis="Y", segs=8, bevel=0.0)
            add_cylinder(parent, f"op_{side}", 0.028, 0.028, 0.82, (side * cab_w * 0.38, y_cab_back + 0.08, 1.64), mat_chassis, axis="Z", segs=8, bevel=0.0)
    else:
        add_steam_cab(parent, "cab", y_cab_back, y_cab_front, spec.get("cab_z", 1.38), cab_w, cab_h, mat_cab, mat_roof, pal["cab_glass"], mat_trim, mat_interior=pal["interior"])


def build_tender(parent, spec, pal):
    """Build a detailed steam locomotive tender with riveted tank plates, coal bunker & lumpy coal/wood."""
    L = spec["length"]
    half_L = L * 0.5
    mat_body = spec.get("mat_body", pal["red_american"])
    mat_trim = spec.get("mat_trim", pal["brass"])
    mat_frame = pal["chassis"]
    mat_steel = pal["steel"]
    mat_load = pal["wood_bark"] if spec.get("fuel") == "wood" else pal["coal"]
    euro = spec.get("european", False)

    body_len = L * spec.get("body_ratio", 0.84)
    body_w = spec.get("width", 2.60)
    body_h = spec.get("height", 1.75)
    z_deck = 0.96

    frame_len = max(body_len + 0.24, L - 0.68)
    add_box(parent, "frame", (body_w + 0.14, frame_len, 0.28), (0, 0, z_deck), mat_frame, bevel=0.025)
    add_coupler(parent, "c_front", frame_len * 0.5, mat_frame, facing=1, european=euro)
    add_coupler(parent, "c_back", -frame_len * 0.5, mat_frame, facing=-1, european=euro)

    if body_len < 4.5:
        for i, yy in enumerate((-body_len * 0.30, body_len * 0.30)):
            add_spoked_wheel_pair(parent, f"w_{i}", yy, 0.46, mat_body, mat_steel, mat_steel, spokes=10, counterweight=False)
            for side in (-1, 1):
                add_leaf_spring(parent, f"tspr_{i}_{side}", side * (GAUGE_HALF + 0.14), yy, 0.76, 0.85, mat_frame)
    else:
        bogie_off = body_len * 0.28
        axles = 3 if body_len > 9.5 else 2
        add_bogie(parent, "bogie_f", bogie_off, mat_frame, mat_steel, wheelbase=min(1.55, body_len * 0.26), wheel_r=0.40, axles=axles)
        add_bogie(parent, "bogie_r", -bogie_off, mat_frame, mat_steel, wheelbase=min(1.55, body_len * 0.26), wheel_r=0.40, axles=axles)

    tank_z = z_deck + 0.14
    add_box(parent, "tank_base", (body_w, body_len, body_h * 0.65), (0, 0, tank_z + body_h * 0.325), mat_body, bevel=0.04)
    # Recessed side panel molding & vertical corner rivet strips
    bm_m = bmesh.new()
    for side in (-1, 1):
        sx = side * (body_w * 0.5 + 0.015)
        for vy in (-body_len * 0.44, 0.0, body_len * 0.44):
            _bm_box(bm_m, (0.04, 0.08, body_h * 0.90), (sx, vy, tank_z + body_h * 0.48))
    _new_obj("tank_ribs", bm_m, mat_body, parent, smooth=False)

    collar_z = tank_z + body_h * 0.65
    collar_h = body_h * 0.35
    wall_t = 0.20
    for side in (-1, 1):
        add_box(parent, f"side_{side}", (wall_t, body_len, collar_h), (side * (body_w * 0.5 - wall_t * 0.5), 0, collar_z + collar_h * 0.5), mat_body, bevel=0.025)
    add_box(parent, "back_wall", (body_w, wall_t * 1.4, collar_h), (0, -body_len * 0.5 + wall_t * 0.7, collar_z + collar_h * 0.5), mat_body, bevel=0.025)
    add_box(parent, "coping_l", (0.14, body_len + 0.10, 0.10), (-body_w * 0.5 - 0.04, 0, tank_z + body_h), mat_frame, bevel=0.015)
    add_box(parent, "coping_r", (0.14, body_len + 0.10, 0.10), (body_w * 0.5 + 0.04, 0, tank_z + body_h), mat_frame, bevel=0.015)
    add_box(parent, "coping_b", (body_w + 0.20, 0.16, 0.10), (0, -body_len * 0.5 - 0.02, tank_z + body_h), mat_frame, bevel=0.015)

    add_box(parent, "trim_stripe", (body_w + 0.05, body_len * 0.92, 0.13), (0, 0, tank_z + body_h * 0.52), mat_trim, bevel=0.01)
    if spec.get("streamlined", False):
        # Matching Art Deco streamlined tender upper cowling, chrome speed band & rear fairing!
        add_box(parent, "str_chrome", (body_w + 0.07, body_len * 0.96, 0.075), (0, 0, tank_z + body_h * 0.66), pal["chrome"], bevel=0.01)
        for side in (-1, 1):
            add_box(parent, f"str_cowl_{side}", (0.28, body_len * 0.96, 0.46), (side * (body_w * 0.5 - 0.12), 0, tank_z + body_h + 0.20), mat_body, bevel=0.05)
        add_box(parent, "str_rear", (body_w * 0.96, 0.24, 0.46), (0, -body_len * 0.5 + 0.12, tank_z + body_h + 0.20), mat_body, bevel=0.04)
        add_box(parent, "str_vest", (1.28, 0.22, body_h * 0.85), (0, -body_len * 0.5 - 0.06, tank_z + body_h * 0.52), mat_frame, bevel=0.02)

    add_cylinder(parent, "water_hatch", 0.34, 0.34, 0.14, (0, -body_len * 0.34, tank_z + body_h * 0.72), mat_frame, axis="Z", segs=16, bevel=0.02)
    add_cylinder(parent, "rear_lamp", 0.13, 0.13, 0.16, (0, -body_len * 0.52, tank_z + body_h * 0.78), pal["brass"], axis="Y", segs=14, bevel=0.01)
    # Rear ladder rungs & grab irons
    for side in (-1, 1):
        add_cylinder(parent, f"tgrab_{side}", 0.022, 0.022, body_h * 0.85, (side * (body_w * 0.44), -body_len * 0.54, tank_z + body_h * 0.48), mat_frame, axis="Z", segs=8, bevel=0.0)

    if spec.get("fuel") == "wood":
        for row in range(3):
            for k in range(4):
                yy = -body_len * 0.12 + k * (body_len * 0.18)
                add_cylinder(parent, f"log_{row}_{k}", 0.15, 0.14, body_w - 0.55, (0, yy, collar_z + 0.15 + row * 0.22), mat_load, axis="X", segs=10, bevel=0.01)
    else:
        add_heaped_load(parent, "coal_heap", -body_len * 0.30, body_len * 0.44, body_w - 0.36, tank_z + body_h * 0.86, 0.72, mat_load, seed=7, lumps=True)


def build_coach(parent, spec, pal):
    """High-detail 4.0x passenger coach: board seams, framed window sashes, doors, brake wheel, truss rods, clerestory."""
    L = spec["length"]
    half_L = L * 0.5
    mat_body = spec.get("mat_body", pal["blue_coach"])
    mat_roof = spec.get("mat_roof", pal["roof_dark"])
    mat_trim = spec.get("mat_trim", pal["gold_trim"])
    mat_frame = pal["chassis"]
    mat_steel = pal["steel"]
    mat_glass = pal["glass"]
    mat_int = pal["interior"]
    era = spec.get("era", 1)

    w = spec.get("width", 2.86)
    z_floor = 0.98
    platform_len = 0.84 if era <= 1 else 0.32
    body_len = L - 0.65 - 2.0 * platform_len
    body_h = spec.get("height", 2.05 if era >= 2 else 1.92)

    add_box(parent, "sill", (w - 0.12, L - 0.65, 0.26), (0, 0, z_floor), mat_frame, bevel=0.025)
    add_box(parent, "underbox", (1.60, body_len * 0.28, 0.42), (0, 0, z_floor - 0.26), mat_frame, bevel=0.02)
    add_cylinder(parent, "air_cyl", 0.20, 0.20, 1.35, (0.65, body_len * 0.16, z_floor - 0.24), mat_frame, axis="Y", segs=12, bevel=0.015)
    if era <= 2:
        add_truss_rods(parent, "truss", body_len * 0.86, z_floor - 0.10, w, mat_frame)

    add_coupler(parent, "c_f", half_L - 0.30, mat_frame, facing=1)
    add_coupler(parent, "c_b", -half_L + 0.30, mat_frame, facing=-1)

    bogie_off = (L - 0.65) * 0.31
    axles = 3 if L > 18.0 else 2
    add_bogie(parent, "bogie_f", bogie_off, mat_frame, mat_steel, wheelbase=1.65, wheel_r=0.40, axles=axles)
    add_bogie(parent, "bogie_b", -bogie_off, mat_frame, mat_steel, wheelbase=1.65, wheel_r=0.40, axles=axles)

    z_base = z_floor + 0.13
    waist_h = body_h * 0.42
    win_h = body_h * 0.38
    hdr_h = body_h * 0.20
    win_z = z_base + waist_h + win_h * 0.5

    # Core structural waist, recessed dark interior + reflective window glazing, and header
    add_box(parent, "waist", (w, body_len, waist_h), (0, 0, z_base + waist_h * 0.5), mat_body, bevel=0.03)
    add_box(parent, "interior", (w - 0.28, body_len - 0.30, win_h - 0.04), (0, 0, win_z), mat_int, bevel=0.01)
    add_box(parent, "win_core", (w - 0.16, body_len - 0.18, win_h), (0, 0, win_z), mat_glass, bevel=0.01)
    add_box(parent, "header", (w, body_len, hdr_h), (0, 0, z_base + waist_h + win_h + hdr_h * 0.5), mat_body, bevel=0.03)

    # Vertical tongue-and-groove board/batten seams along wooden Era 1-2 coaches!
    if era <= 2:
        bm_b = bmesh.new()
        n_boards = max(18, int(body_len / 0.24))
        bstep = (body_len - 0.24) / n_boards
        for i in range(n_boards + 1):
            by = -(body_len - 0.24) * 0.5 + i * bstep
            for side in (-1, 1):
                _bm_box(bm_b, (0.022, 0.035, waist_h * 0.90), (side * (w * 0.5 + 0.008), by, z_base + waist_h * 0.5))
        _new_obj("board_seams", bm_b, mat_body, parent, smooth=False)

    # End bulkheads + framed passenger doors with brass doorknobs!
    for end in (-1, 1):
        ey = end * (body_len * 0.5 - 0.10)
        add_box(parent, f"end_{end}", (w, 0.20, body_h), (0, ey, z_base + body_h * 0.5), mat_body, bevel=0.025)
        add_box(parent, f"door_fr_{end}", (0.86, 0.24, body_h * 0.88), (0, ey + end * 0.02, z_base + body_h * 0.45), mat_body, bevel=0.015)
        add_box(parent, f"door_gl_{end}", (0.58, 0.25, body_h * 0.36), (0, ey + end * 0.03, z_base + body_h * 0.64), mat_glass, bevel=0.01)
        add_cylinder(parent, f"knob_{end}", 0.045, 0.045, 0.07, (0.28, ey + end * 0.16, z_base + body_h * 0.42), pal["brass"], axis="Y", segs=10, bevel=0.01)

    # Individually framed window mullions, projecting sills, top lintels & horizontal sash bars!
    n_win = max(5, int(body_len / 1.15))
    step = (body_len - 0.36) / n_win
    bm_m = bmesh.new()
    for side in (-1, 1):
        px = side * (w * 0.5 - 0.06)
        fx = side * (w * 0.5 + 0.015)
        # Continuous window sill ledge & top cornice bar
        _bm_box(bm_m, (0.07, body_len - 0.08, 0.065), (fx, 0, z_base + waist_h + 0.025))
        _bm_box(bm_m, (0.06, body_len - 0.08, 0.06), (fx, 0, z_base + waist_h + win_h - 0.02))
        for i in range(n_win + 1):
            wy = -(body_len - 0.36) * 0.5 + i * step
            _bm_box(bm_m, (0.16, 0.20, win_h + 0.04), (px, wy, win_z))
            if i < n_win:
                wc = wy + step * 0.5
                # Horizontal sliding window sash bar + thin recessed wooden inner frame
                _bm_box(bm_m, (0.04, step - 0.20, 0.042), (fx - side * 0.04, wc, win_z + 0.04))
                _bm_box(bm_m, (0.045, 0.055, win_h), (fx - side * 0.025, wy + 0.11, win_z))
                _bm_box(bm_m, (0.045, 0.055, win_h), (fx - side * 0.025, wy + step - 0.11, win_z))
    _new_obj("window_frames", bm_m, mat_body, parent, smooth=False)

    if mat_trim is not None:
        add_box(parent, "stripe_lo", (w + 0.05, body_len + 0.02, 0.095), (0, 0, z_base + waist_h - 0.05), mat_trim, bevel=0.01)
        add_box(parent, "stripe_hi", (w + 0.05, body_len + 0.02, 0.075), (0, 0, z_base + waist_h + win_h + 0.06), mat_trim, bevel=0.008)

    if platform_len > 0.45:
        for end in (-1, 1):
            py_outer = end * (body_len * 0.5 + platform_len - 0.08)
            bm_r = bmesh.new()
            _bm_box(bm_r, (w - 0.18, 0.07, 0.07), (0, py_outer, z_base + 0.94))
            _bm_box(bm_r, (w - 0.18, 0.05, 0.05), (0, py_outer, z_base + 0.48))
            for rx in (-w * 0.45, -w * 0.28, -w * 0.14, w * 0.14, w * 0.28, w * 0.45):
                _bm_box(bm_r, (0.048, 0.048, 0.95), (rx, py_outer, z_base + 0.48))
            # 3-tread wooden entrance stair stringers on both sides
            for side in (-1, 1):
                for st in range(3):
                    _bm_box(bm_r, (0.30, 0.54, 0.055), (side * (w * 0.43 + st * 0.03), end * (body_len * 0.5 + platform_len * 0.48), z_floor - 0.10 - st * 0.16))
            _new_obj(f"plat_rail_{end}", bm_r, mat_frame, parent, smooth=False)
            # Hand-brake wheel on front end platform!
            if end == 1:
                add_brake_wheel(parent, "brake_wheel", 0.56, py_outer - 0.06, z_base, mat_frame)
    else:
        # Enclosed vestibule rubber diaphragms at both ends for Era 2-4 coaches
        for end in (-1, 1):
            add_box(parent, f"diaph_{end}", (1.35, 0.24, body_h * 0.86), (0, end * (body_len * 0.5 + 0.10), z_base + body_h * 0.44), mat_frame, bevel=0.03)

    # Soot-darkened arched roof + clerestory with individual framed transom windows & globe vents
    z_roof = z_base + body_h
    roof_len = L - 0.58
    hw = w * 0.5 + 0.12
    main_roof = [
        (-hw, z_roof - 0.04),
        (-hw, z_roof + 0.06),
        (-hw * 0.62, z_roof + 0.24),
        (0.0, z_roof + 0.32),
        (hw * 0.62, z_roof + 0.24),
        (hw, z_roof + 0.06),
        (hw, z_roof - 0.04),
    ]
    add_extruded_profile_y(parent, "roof_main", main_roof, -roof_len * 0.5, roof_len * 0.5, mat_roof, bevel=0.025)

    if era in (1, 2):
        cw = w * 0.28
        cl_len = body_len * 0.96
        add_box(parent, "clere_win", (cw * 1.92, cl_len - 0.12, 0.28), (0, 0, z_roof + 0.36), mat_glass, bevel=0.01)
        # Framed clerestory transom mullions!
        bm_cm = bmesh.new()
        n_cm = max(8, int(cl_len / 0.85))
        for i in range(n_cm + 1):
            cy = -(cl_len - 0.12) * 0.5 + i * ((cl_len - 0.12) / n_cm)
            _bm_box(bm_cm, (cw * 1.98, 0.08, 0.29), (0, cy, z_roof + 0.36))
        _new_obj("clere_mullions", bm_cm, mat_body, parent, smooth=False)

        cl_roof = [
            (-cw - 0.09, z_roof + 0.46),
            (-cw - 0.09, z_roof + 0.53),
            (0.0, z_roof + 0.64),
            (cw + 0.09, z_roof + 0.53),
            (cw + 0.09, z_roof + 0.46),
        ]
        add_extruded_profile_y(parent, "clere_roof", cl_roof, -cl_len * 0.52, cl_len * 0.52, mat_roof, bevel=0.02)
        for k in (-0.34, -0.11, 0.11, 0.34):
            add_cylinder(parent, f"vent_{k:.2f}", 0.10, 0.14, 0.20, (0, k * cl_len, z_roof + 0.70), mat_frame, axis="Z", segs=12, bevel=0.015)
    elif era == 4:
        # Iconic modern Vista-Dome panoramic glass observation penthouse + streamlined tail fairing!
        dw = w * 0.42
        dlen = body_len * 0.42
        dy = body_len * 0.08
        add_box(parent, "vdome_glass", (dw * 1.92, dlen, 0.62), (0, dy, z_roof + 0.44), mat_glass, bevel=0.08)
        bm_vd = bmesh.new()
        for k in range(-3, 4):
            _bm_box(bm_vd, (dw * 1.98, 0.065, 0.64), (0, dy + k * (dlen * 0.155), z_roof + 0.44))
        _bm_box(bm_vd, (dw * 1.65, dlen + 0.06, 0.09), (0, dy, z_roof + 0.76))
        _new_obj("vdome_ribs", bm_vd, pal["chrome"], parent, smooth=False)
        # Rear bullet observation tail cone
        add_cylinder(parent, "obs_tail", w * 0.46, w * 0.38, 0.95, (0, -body_len * 0.5 - 0.30, z_base + body_h * 0.52), mat_body, axis="Y", segs=20, bevel=0.06)


def build_hopper(parent, spec, pal):
    """High-detail open-top coal / ore / gravel / grain hopper with external ribs, chutes, brake wheel & lumpy cargo."""
    L = spec["length"]
    half_L = L * 0.5
    mat_body = spec.get("mat_body", pal["grey_hopper"])
    mat_frame = pal["chassis"]
    mat_steel = pal["steel"]
    mat_load = spec.get("mat_load", pal["coal"])

    w = spec.get("width", 2.84)
    body_len = L - 0.72
    z_sill = 1.02
    wall_h = spec.get("wall_h", 1.75)

    add_box(parent, "sill", (w - 0.16, body_len + 0.16, 0.22), (0, 0, z_sill), mat_frame, bevel=0.02)
    add_coupler(parent, "c_f", half_L - 0.30, mat_frame, facing=1)
    add_coupler(parent, "c_b", -half_L + 0.30, mat_frame, facing=-1)
    add_brake_wheel(parent, "brake_w", 0.58, body_len * 0.5 + 0.06, z_sill + 0.10, mat_frame)

    for cy in (-body_len * 0.17, body_len * 0.17):
        add_box(parent, f"chute_{cy:.1f}", (w * 0.68, body_len * 0.24, 0.48), (0, cy, z_sill - 0.24), mat_body, bevel=0.03)

    bogie_off = body_len * 0.34
    add_bogie(parent, "bogie_f", bogie_off, mat_frame, mat_steel, wheelbase=1.50, wheel_r=0.39)
    add_bogie(parent, "bogie_b", -bogie_off, mat_frame, mat_steel, wheelbase=1.50, wheel_r=0.39)

    z_wall = z_sill + 0.11 + wall_h * 0.5
    wall_t = 0.14
    for side in (-1, 1):
        sx = side * (w * 0.5 - wall_t * 0.5)
        add_box(parent, f"wall_{side}", (wall_t, body_len, wall_h), (sx, 0, z_wall), mat_body, bevel=0.02)
        add_box(parent, f"rim_{side}", (0.20, body_len + 0.06, 0.12), (sx, 0, z_sill + 0.11 + wall_h), mat_body, bevel=0.02)
        bm_r = bmesh.new()
        n_ribs = max(6, int(body_len / 1.02))
        for i in range(n_ribs + 1):
            ry = -body_len * 0.48 + i * (body_len * 0.96 / n_ribs)
            _bm_box(bm_r, (0.11, 0.11, wall_h), (sx + side * 0.08, ry, z_wall))
        _new_obj(f"ribs_{side}", bm_r, mat_body, parent, smooth=False)

    for end in (-1, 1):
        add_box(parent, f"end_{end}", (w, 0.18, wall_h), (0, end * (body_len * 0.5 - 0.09), z_wall), mat_body, bevel=0.02)
        add_box(parent, f"erim_{end}", (w + 0.08, 0.22, 0.12), (0, end * (body_len * 0.5 - 0.07), z_sill + 0.11 + wall_h), mat_body, bevel=0.02)

    add_box(parent, "floor", (w - 0.24, body_len - 0.24, 0.20), (0, 0, z_sill + 0.35), mat_frame, bevel=0.01)
    add_heaped_load(
        parent,
        "load_mound",
        -body_len * 0.46,
        body_len * 0.46,
        w - 0.26,
        z_sill + wall_h * 0.94,
        spec.get("mound_h", 0.82),
        mat_load,
        seed=spec.get("seed", 3),
        lumps=spec.get("lumps", True),
    )


def build_goods_crate_car(parent, spec, pal):
    """High-detail 4.0x RT2 goods wagon: planked deck, truss rods, stake pockets, braced crates w/ iron brackets & barrels."""
    L = spec["length"]
    half_L = L * 0.5
    mat_deck = spec.get("mat_deck", pal["orange_flat"])
    mat_crate = spec.get("mat_crate", pal["wood_crate"])
    mat_brace = spec.get("mat_brace", pal["wood_dark"])
    mat_frame = pal["chassis"]
    mat_steel = pal["steel"]

    w = spec.get("width", 2.82)
    deck_len = L - 0.70
    z_deck = 1.05

    # Underframe sill, queen-post truss rods, brake cylinder, couplers, end brake wheel & archbar bogies
    add_box(parent, "sill", (w - 0.14, deck_len, 0.24), (0, 0, z_deck - 0.06), mat_frame, bevel=0.02)
    add_truss_rods(parent, "truss", deck_len * 0.82, z_deck - 0.14, w, mat_frame)
    add_cylinder(parent, "air_cyl", 0.18, 0.18, 1.15, (0.55, 0.2, z_deck - 0.26), mat_frame, axis="Y", segs=12, bevel=0.01)
    add_coupler(parent, "c_f", half_L - 0.30, mat_frame, facing=1)
    add_coupler(parent, "c_b", -half_L + 0.30, mat_frame, facing=-1)
    add_brake_wheel(parent, "brake_w", 0.86, deck_len * 0.5 + 0.04, z_deck + 0.12, mat_frame)

    bogie_off = deck_len * 0.33
    add_bogie(parent, "bogie_f", bogie_off, mat_frame, mat_steel, wheelbase=1.50, wheel_r=0.39)
    add_bogie(parent, "bogie_b", -bogie_off, mat_frame, mat_steel, wheelbase=1.50, wheel_r=0.39)

    # Heavy painted side/end sills + individually separated transverse wooden deck planks!
    add_box(parent, "side_rim_l", (0.14, deck_len + 0.08, 0.24), (-w * 0.5 + 0.05, 0, z_deck + 0.10), mat_deck, bevel=0.02)
    add_box(parent, "side_rim_r", (0.14, deck_len + 0.08, 0.24), (w * 0.5 - 0.05, 0, z_deck + 0.10), mat_deck, bevel=0.02)
    add_box(parent, "end_rim_f", (w, 0.14, 0.24), (0, deck_len * 0.5, z_deck + 0.10), mat_deck, bevel=0.02)
    add_box(parent, "end_rim_b", (w, 0.14, 0.24), (0, -deck_len * 0.5, z_deck + 0.10), mat_deck, bevel=0.02)

    bm_pl = bmesh.new()
    n_planks = max(24, int(deck_len / 0.28))
    pstep = (deck_len - 0.16) / n_planks
    for i in range(n_planks):
        py = -(deck_len - 0.16) * 0.5 + (i + 0.5) * pstep
        _bm_box(bm_pl, (w - 0.18, pstep * 0.86, 0.08), (0, py, z_deck + 0.19))
    _new_obj("deck_planks", bm_pl, pal["wood_dark"], parent, smooth=False)

    z_top = z_deck + 0.23
    # Cast-iron side stake pockets & short stakes along both sides
    bm_sp = bmesh.new()
    for side in (-1, 1):
        for k in range(-4, 5):
            sy = k * (deck_len * 0.108)
            _bm_box(bm_sp, (0.10, 0.13, 0.20), (side * (w * 0.5 + 0.04), sy, z_deck + 0.10))
            if k % 2 == 0:
                _bm_box(bm_sp, (0.08, 0.09, 0.36), (side * (w * 0.5 + 0.02), sy, z_top + 0.12))
    _new_obj("stake_pockets", bm_sp, mat_frame, parent, smooth=False)

    # Center Hero Planked Freight Crate with recessed plank seams, perimeter framing, X-bracing & iron corner brackets!
    c_main_len = deck_len * 0.44
    c_main_w = w * 0.80
    c_main_h = 1.62
    add_box(parent, "crate_main", (c_main_w, c_main_len, c_main_h), (0, 0, z_top + c_main_h * 0.5), mat_crate, bevel=0.025)

    # Individual horizontal crate plank grooves + timber frame cleats & diagonal X-braces
    bm_br = bmesh.new()
    for side in (-1, 1):
        sx = side * (c_main_w * 0.5 + 0.032)
        for hz in (z_top + 0.11, z_top + c_main_h - 0.11):
            _bm_box(bm_br, (0.075, c_main_len + 0.04, 0.14), (sx, 0, hz))
        for vy in (-c_main_len * 0.46, 0.0, c_main_len * 0.46):
            _bm_box(bm_br, (0.075, 0.14, c_main_h), (sx, vy, z_top + c_main_h * 0.5))
        diag_len = math.hypot(c_main_len * 0.43, c_main_h * 0.82)
        ang = math.atan2(c_main_h * 0.82, c_main_len * 0.43)
        for half_s in (-1, 1):
            _bm_box(bm_br, (0.065, diag_len, 0.11), (sx, half_s * c_main_len * 0.23, z_top + c_main_h * 0.5), rot=(ang, 0, 0))
            _bm_box(bm_br, (0.065, diag_len, 0.11), (sx, half_s * c_main_len * 0.23, z_top + c_main_h * 0.5), rot=(-ang, 0, 0))
    # Top crate lid planks & end cleats
    for end in (-1, 1):
        ey = end * (c_main_len * 0.5 + 0.032)
        _bm_box(bm_br, (c_main_w + 0.04, 0.075, 0.14), (0, ey, z_top + 0.11))
        _bm_box(bm_br, (c_main_w + 0.04, 0.075, 0.14), (0, ey, z_top + c_main_h - 0.11))
        for vx in (-c_main_w * 0.44, c_main_w * 0.44):
            _bm_box(bm_br, (0.14, 0.075, c_main_h), (vx, ey, z_top + c_main_h * 0.5))
    for k in range(-3, 4):
        _bm_box(bm_br, (c_main_w + 0.02, 0.04, 0.03), (0, k * (c_main_len * 0.13), z_top + c_main_h + 0.01))
    _new_obj("crate_bracing", bm_br, mat_brace, parent, smooth=False)

    # Black iron corner L-brackets & steel tension straps wrapping the main crate!
    bm_ir = bmesh.new()
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (z_top + 0.11, z_top + c_main_h - 0.11):
                _bm_box(bm_ir, (0.24, 0.24, 0.17), (sx * (c_main_w * 0.5 - 0.02), sy * (c_main_len * 0.5 - 0.02), sz))
    for sy in (-c_main_len * 0.26, c_main_len * 0.26):
        _bm_box(bm_ir, (c_main_w + 0.11, 0.06, c_main_h + 0.06), (0, sy, z_top + c_main_h * 0.5))
    _new_obj("crate_iron", bm_ir, mat_frame, parent, smooth=False)

    # Front end: stacked strapped wooden freight crates
    end_len = deck_len * 0.22
    ey_f = c_main_len * 0.5 + end_len * 0.52 + 0.14
    add_box(parent, "crate_f1", (w * 0.78, end_len, 1.06), (0, ey_f, z_top + 0.53), mat_crate, bevel=0.025)
    add_box(parent, "crate_f2", (w * 0.56, end_len * 0.74, 0.64), (0.12, ey_f, z_top + 1.06 + 0.32), mat_brace, bevel=0.02)
    add_box(parent, "strap_f", (w * 0.84, 0.075, 1.12), (0, ey_f, z_top + 0.56), mat_frame, bevel=0.008)

    # Rear end: crate + pair of iron-hooped oak shipping barrels for unmistakable cargo richness!
    ey_b = -(c_main_len * 0.5 + end_len * 0.52 + 0.14)
    add_box(parent, "crate_b1", (w * 0.76, end_len * 0.55, 0.94), (0, ey_b + 0.36, z_top + 0.47), mat_crate, bevel=0.025)
    add_box(parent, "strap_b", (w * 0.82, 0.07, 0.98), (0, ey_b + 0.36, z_top + 0.49), mat_frame, bevel=0.008)
    for bx in (-0.52, 0.52):
        by = ey_b - 0.48
        b_prof = [(0.30, 0.0), (0.37, 0.24), (0.39, 0.52), (0.37, 0.80), (0.30, 1.02), (0.0, 1.02)]
        add_lathe(parent, f"barrel_{bx:.1f}", b_prof, (bx, by, z_top), mat_brace, axis="Z", segs=16)
        for hz in (0.18, 0.52, 0.84):
            add_cylinder(parent, f"bhoop_{bx:.1f}_{hz:.2f}", 0.395 if hz == 0.52 else 0.365, 0.395 if hz == 0.52 else 0.365, 0.045, (bx, by, z_top + hz), mat_frame, axis="Z", segs=16, bevel=0.005)
