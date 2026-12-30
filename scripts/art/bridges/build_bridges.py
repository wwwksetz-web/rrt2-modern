"""blender -b -t 4 -P build_bridges.py -- OUTPUT SAMPLES [model.dN ...]"""
import sys
from pathlib import Path
from math import pi, sin, cos, ceil
import bpy
import bmesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mats
import models
from models import BUILDERS, LAYERED, bay_length

def geometry(model, h):
    # Leave a deeper spandrel above the crown, especially on the long bays.
    models.RISE_V = 18.5
    geo = BUILDERS[model](h, 1)
    # Keep the exposed cut lit on bays viewed from the open end.
    if model == 'arch' and h != 2 or model == 'end' and h in (4, 5, 7):
        geo.parts = {k: v for k, v in geo.parts.items() if k[0] != 'shadow'}
    for (layer, name), (verts, *_) in geo.parts.items():
        for i, (x, y, z) in enumerate(verts):
            if model in LAYERED:
                # Trim only the outer shoulders, preserving the gauge and portals.
                limit = 36 if model.endswith('2') else 22
                if model.startswith(('wood', 'steel')) and name in ('stone', 'stone_dark', 'ashlar', 'ashlar_lt'):
                    # Scale the abutment and quoins together to retain their relief.
                    x *= limit / (limit + .8)
                    # Recess the plinth from the bank-side wall on end views.
                    if h == 0 and name == 'stone_dark':
                        y -= .25 if y > 0 else -.25
                else:
                    x = max(-limit, min(limit, x))
                if h % 2:
                    y *= 271 / (3 * models.TILE)
            elif model == 'end':
                half = bay_length(h)/2
                y = max(-half, min(half, y))
                z = max(-32, z)
            elif model.startswith('mast'):
                z *= 52/53.4
            if model.startswith('stone') and h and layer == 'back' and name == 'stone' and z > -1:
                # The inside faces of the parapet posts must clear the wall.
                inner = 30.5 if model.endswith('2') else 16.5
                if abs(abs(x)-inner) < .001:
                    x -= .16 if x > 0 else -.16
            verts[i] = x, y, z
    return geo


def render(model, h, only=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    r = scene.render
    r.engine = 'CYCLES'
    r.threads_mode = 'FIXED'
    r.threads = 4
    r.film_transparent = True
    r.resolution_percentage = 100
    r.image_settings.color_mode = 'RGBA'
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_min_samples = min(4, int(samples))
    scene.cycles.adaptive_threshold = .08
    scene.cycles.samples = int(samples)
    scene.cycles.max_bounces = 3
    scene.cycles.use_denoising = True
    scene.world = bpy.data.worlds.new('Sky')
    scene.world.color = (.52, .56, .63)
    scene.view_settings.view_transform = 'Standard'
    bpy.ops.object.light_add(type='SUN', location=(300, -200, 400))
    sun = bpy.context.object
    sun.rotation_euler = (-sun.location).to_track_quat('-Z', 'Y').to_euler()
    sun.data.energy = 3.2
    sun.data.angle = .12
    angle = h*pi/4
    period = bay_length(h) if model in ('arch', 'end') else None
    lib = mats.library(period/2 if period else 55, model.endswith('2'), period)
    geo = geometry(model, h)
    objects = []
    px, py = [0], [0]
    for (layer, name), (verts, faces, uv, smooth, _) in geo.parts.items():
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(verts, [], faces)
        mesh.materials.append(lib[name])
        mesh.polygons.foreach_set('use_smooth', smooth)
        tex = mesh.uv_layers.new()
        tex.data.foreach_set('uv', [t for face in uv for pair in face for t in pair])
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(obj)
        obj.rotation_euler.z = -angle
        objects.append((obj, layer))
        if layer != 'shadow':
            for x, y, z in verts:
                px.append(3.5*(x*cos(angle)+y*sin(angle)))
                py.append(3.5*((x*sin(angle)-y*cos(angle))*.5-z*3**.5/2))
    ox, oy = 10+ceil(-min(px)), 10+ceil(-min(py))
    r.resolution_x = ox+ceil(max(px))+10
    r.resolution_y = oy+ceil(max(py))+10
    dx, dy = (r.resolution_x/2-ox)/3.5, (oy-r.resolution_y/2)/3.5
    bpy.ops.object.camera_add(location=(dx, -433.01270189+dy/2, 250+dy*3**.5/2))
    scene.camera = cam = bpy.context.object
    cam.rotation_euler = (pi/3, 0, 0)
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = max(r.resolution_x, r.resolution_y)/3.5
    for part in (['back', 'front'] if model in LAYERED else ['']):
        if only and part != only:
            continue
        stem = f'{model}.d{h}' + ('.'+part if part else '')
        for obj, layer in objects:
            obj.visible_camera = layer != 'shadow' and (not part or layer == part)
        r.filepath = str(out/(stem+'.png'))
        bpy.ops.render.render(write_still=True)
        (out/(stem+'.origin')).write_text(f'{ox} {oy}\n')


if __name__ == '__main__':
    folder, samples, *jobs = sys.argv[sys.argv.index('--') + 1:]
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    for job in jobs or [f'{m}.d{i}' for m in BUILDERS for i in range(4 if m in LAYERED or m == 'arch' else 8)]:
        model, h = job.split('.d')
        heading, _, only = h.partition('.')
        render(model, int(heading), only)
