"""Blender 4.2 --background -t 2 -P depot.py -- OUTPUT_DIRECTORY V2 [C1 ...]"""
import bpy
import sys
import random
from math import sin, cos, pi
from pathlib import Path
from mathutils import Vector

args = sys.argv[sys.argv.index('--')+1:]
out = Path(args[0])
out.mkdir(parents=True, exist_ok=True)
def build(model):
    style, size = model[0], int(model[1])
    rng = random.Random(model)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    verts, faces, colors = [], [], []
    palette = dict(brick="973f31", cherry="732e24", ivory="edd4a1", oak="935b37",
                   glass="21404a", brass="c58a40", iron="243436", coping="b5a68e",
                   light="ffe4a0", green="316256", dark="492f25", ridge="718087")
    length = (96,200,316)[size-1]
    half = length/2
    wall,trim,roof_color = {
        'V': ((142,56,39),'e7cca0',(79,79,77)),
        'C': ((224,218,196),'315670',(44,100,103)),
        'T': ((202,152,79),'e7ceb0',(78,57,44)),
        'K': ((222,211,183),'463025',(47,51,55)),
        'M': ((188,145,98),'f1d2a5',(169,66,34)),
    }[style]
    palette.update(ivory=trim, ridge='b8b6a8' if style=='K' else '837967',
                   green={'C':'254966','K':'41291e','M':'5d4231'}.get(style,'244d45'),
                   cherry=bytes(wall).hex())
    for key, base in [('tile', roof_color), ('wood', (155,116,82)), ('red', wall)]:
        for j in range(6):
            palette[key+str(j)] = bytes(v+j*5-12 for v in base).hex()


    def solid(points, polygons, color):
        n = len(verts)
        verts.extend(points)
        for poly in polygons:
            faces.append(tuple(n+i for i in poly))
            colors.append(color)


    def beam(a, b, w, color, depth=None):
        a, b = Vector(a), Vector(b)
        axis = (b-a).normalized()
        u = axis.cross(Vector((0,0,1)) if abs(axis.z)<.99 else Vector((0,1,0))).normalized()
        v = axis.cross(u)
        solid([p+u*(i*w/2)+v*(j*(depth or w)/2) for p in (a,b)
               for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]],
              [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],color)


    def box(x,y,z,w,d,h,c):
        beam((x-w/2,y,z),(x+w/2,y,z),d,c,h)


    def disc(x,y,z,r,c):
        solid([(x+r*cos(i*pi/16),y,z+r*sin(i*pi/16)) for i in range(32)],
              [range(32)],c)


    def roof(x,y,z,w,d,h):
        # Sloping planes clipped to the hips, with staggered slate joints.
        box(x,y,z,w,d,.65,'ivory')
        box(x,y,z+.45,w+.4,d+.4,.45,'iron')
        for s in (-1,1):
            for end in (False,True):
                rows = max(3,round(d/2.5))
                for j in range(rows):
                    def edge(k):
                        t = k/rows
                        return ((d if end else w)-d*t)/2
                    def point(k,a):
                        t = k/rows
                        b = s*((w if end else d)-d*t)/2
                        return (x+b,y+a,z+.65+t*h) if end else (x+a,y+b,z+.65+t*h)
                    a = -edge(j)
                    while a < edge(j):
                        b = min(edge(j), a+(rng.uniform(1,1.6) if style in 'MK' else rng.uniform(2,3.8)))
                        clamp = lambda q: max(-edge(j+1),min(edge(j+1),q))
                        solid([point(j,a),point(j,b),point(j+1,clamp(b)),point(j+1,clamp(a))],
                              [(0,1,2,3)],'tile'+str(rng.randrange(6)))
                        a = b
                    if edge(j):
                        beam(point(j,-edge(j)),point(j,edge(j)),.16,'iron')
                beam((x+s*w/2,y-d/2,z+.65),(x+s*(w-d)/2,y,z+h+.65),.55,'ridge')
                beam((x+s*w/2,y+d/2,z+.65),(x+s*(w-d)/2,y,z+h+.65),.55,'ridge')
        if w>d:
            beam((x-(w-d)/2,y,z+h+.65),(x+(w-d)/2,y,z+h+.65),.85,'ridge')


    # Continuous bedding beneath flush coping. Deck tops stop short of the stone.
    box(0,-2,1.12,length-.3,43.4,2.20,'coping')
    for i in range(length//2):
        x = -half+2*i+1
        box(x,-2,2.25,1.97,40,.35,'wood'+str(rng.randrange(6)))
        box(x,-15,2.43,1.96,4,.02,'wood'+str(rng.randrange(2,6)))
    count = round(length/6)
    for side in (-1,1):
        for i in range(count):
            box((i-(count-1)/2)*length/count,-2+side*21,1.32,
                length/count-.08,2,2.64,'coping')

    def hall(x,w,d,h,n):
        y = 4
        box(x,y,h/2+1,w,d,h-2,'cherry')
        for j in range(3,h):
            tone = rng.randrange(3) if j<5 or j>h-4 else rng.randrange(6)
            if style in 'MT':
                for i in range(-1,int(w/6)+1):
                    a = max(-w/2,-w/2+i*6+(j%2)*3)
                    b = min(w/2,-w/2+(i+1)*6+(j%2)*3)
                    if b>a:
                        box(x+(a+b)/2,y,j,b-a-.12,d+.3,.92,'red'+str(rng.randrange(6)))
            else:
                box(x,y,j,w+.2,d+.2,.93,'red'+str(tone))
        if style in 'TK':
            for side in (-1,1):
                for i in range(n+1):
                    a = x+w*(i/n-.5)
                    box(a,y+side*d/2,h/2+1,1,1,h-2,'dark')
                    if style=='T' and i<n:
                        beam((a,y+side*(d/2+.5),h-6),(a+w/n,y+side*(d/2+.5),h-1),.7,'dark')
                box(x,y+side*d/2,h-6,w,1,.7,'dark')
        for z in [4,h-2,h-.6]:
            box(x,y,z,w+.7,d+.7,.65,'ivory')
        for s in (-1,1):
            for side in (-1,1):
                box(x+side*(w/2-.4),y+s*d/2,h/2+1,1.1,1,h-2,'ivory')
            for end in (False,True):
                count = 3 if end else n
                for i in range(count):
                    pos = ((i+.5)/count-.5)*(d if end else w)
                    def panel(a,b,z,l,t,height,c):
                        if end:
                            box(x+s*(w/2+b),y+pos+a,z,t,l,height,c)
                        else:
                            box(x+pos+a,y+s*(d/2+b),z,l,t,height,c)
                    door = i==count//2 and not end
                    top = min(16,h-3)
                    bottom = 2 if door else 6
                    mid = (top+bottom)/2
                    panel(0,.35,mid,5.5,.65,top-bottom,'ivory')
                    panel(0,.75,mid,4.35,.35,top-bottom-1,'green' if door else 'glass')
                    panel(0,1,top-3,3.9,.2,4.4,'glass')
                    panel(0,1.2,top-5,4.6,.24,.42,'ivory')
                    panel(0,1.2,top-2.7,.3,.22,4.5,'ivory')
                    panel(0,.8,top,6.6,1.3,.7,'ivory')
                    panel(0,.8,bottom,6,1.4,.65,'coping')
                    if style=='M':
                        for j in range(13):
                            a = j*pi/12
                            panel(2.6*cos(a),1,top+2.6*sin(a),.8,1,.85,'ivory')
                            panel(2*cos(a),.65,top+sin(a),.55,.4,2*sin(a)+.1,'glass')
                    if door:
                        panel(1.4,1.25,6,.45,.5,.75,'brass')
        eave = 9 if style=='K' else 5
        roof(x,y,h,w+eave,d+eave,6 if style=='K' else 9)
        if size==3 and h>25:
            for side in (-1,1):
                for i in range(-4,5):
                    a = x+i*10
                    box(a,y+side*(d/2+.5),22,5,1,6,'ivory')
                    box(a,y+side*(d/2+1),22,4,.5,5,'glass')
                    box(a,y+side*(d/2+1.4),22,.4,.4,5,'ivory')
        if style=='C':
            for side in (-1,1):
                edge = y+side*(d/2+1)
                solid([(x-11,edge,h),(x+11,edge,h),(x,edge,h+10)],[(0,1,2)],'red4')
                for t in (-1,1):
                    solid([(x+t*12,edge,h),(x,edge,h+11),(x,y,h+11),(x+t*12,y,h)],
                          [(0,1,2,3)],'tile3')
                    beam((x+t*12,edge,h),(x,edge,h+11),1.3,'ivory')
                box(x,edge+side*.4,h+3,4,1,4,'glass')


    if size==1:
        hall(0,74,24,20,7)
    elif size==2:
        hall(-31,92,26,23,9)
        hall(46,62,22,19,5)
    else:
        for side in (-1,1):
            hall(side*86,74,23,23,7)
        hall(0,98,28,32,9)
    if style not in 'KM':
        for x in ([-24] if size==1 else [-half*.56,half*.57]):
            box(x,7,27,3,4,15,'brick')
            for z in [33,35]:
                box(x,7,z,4,5,.9,'coping')
            box(x,7,35.6,2.5,3,.4,'iron')

    if size>1 and style!='K':
        x = -26 if size==2 else 0
        z = 34 if size==2 else 46
        if style=='M':
            for i in range(24):
                a,b = i*pi/12,(i+1)*pi/12
                def ring(t,h,r):
                    return (x+r*cos(t),8+r*sin(t),h)
                solid([ring(a,z-15,9),ring(b,z-15,9),ring(b,z+5,9),ring(a,z+5,9)],
                      [(0,1,2,3)],'red'+str(rng.randrange(6)))
                solid([ring(a,z+5,11),ring(b,z+5,11),(x,8,z+15)],[(0,1,2)],'tile'+str(i%6))
        else:
            box(x,8,z-5,15,15,20,'cherry')
            for level in [z-4,z+4]:
                box(x,8,level,16,16,1,'ivory')
            for side in (-1,1):
                for t in (-1,1):
                    box(x+side*7.4,8+t*7.4,z,1,1,9,'ivory')
            roof(x,8,z+5,19,19,10)
        box(x,8,z+17,.7,.7,5,'brass')
        for side in (-1,1):
            for end in (True,False):
                start = len(verts)
                radius = 9 if style=='M' else 7.5
                disc(0,radius+.1,0,3.5,'brass')
                disc(0,radius+.2,0,3,'light')
                for a in (rng.uniform(0,pi),rng.uniform(pi,2*pi)):
                    beam((0,radius+.4,0),(2.3*cos(a),radius+.4,2.3*sin(a)),.42,'iron')
                for i in range(start,len(verts)):
                    a,b,c = verts[i]
                    verts[i] = (x+side*b,8+a,z+c) if end else (x+a,8+side*b,z+c)
    elif style=='K' and size>1:
        roof(-30 if size==2 else 0,4,30 if size==2 else 39,48,20,6)

    bays = round((length-24)/18)
    for i in range(bays+1):
        x = (length-24)*(i/bays-.5)
        box(x,-19,9,.95,1,14,'green')
        for z in [3.5,14.4]:
            box(x,-19,z,1.6,1.6,2,'ivory')
        for s in (-1,1):
            beam((x,-19,11),(x+s*4,-19,15.7),.68,'green')
    box(0,-19,15.7,length-16,1,1,'green')
    roof(0,-14,16,length-12,16,2.7)
    for x in [-half+4,half-4]:
        for y in [-12,rng.uniform(11,16)]:
            box(x,y,9,.58,.58,14,'iron')
            box(x,y,3.7,1.4,1.4,3,'iron')
            box(x,y,16,2,2,2.7,'light')
            for z in [14.5,17.5]:
                box(x,y,z,2.6,2.6,.65,'iron')
            box(x,y,18.3,.7,.7,1,'brass')
    for x in [-half+7,half-7]:
        for y in [rng.uniform(1,5),-13]:
            for dx in [-3,3]:
                box(x+dx,y,3.6,.7,3,2.5,'iron')
            for j in range(3):
                box(x,y+j-1,5,9,.88,.5,'oak')
                box(x,y+1.4,5.6+j,9,.5,.8,'oak')
    for x,y in [(-half+5,9),(half-9,-5)]:
        for j in range(rng.randint(2,4)):
            a = x+4*(j%2)
            z = 3.8+2.7*(j//2)
            box(a,y,z,3.8,3,2.6,['dark','green','oak','cherry'][j])
            for dx in [-1,1]:
                box(a+dx,y,z,.32,3.15,2.75,'brass')

    mesh = bpy.data.meshes.new('Depot')
    mesh.from_pydata(verts,[],faces)
    obj = bpy.data.objects.new('Depot',mesh)
    scene.collection.objects.link(obj)
    for name,value in palette.items():
        mat = bpy.data.materials.new(name)
        mat.diffuse_color = [*(pow(v/255,2.2) for v in bytes.fromhex(value)),1]
        if name.startswith(('red','wood','tile')) or name in ('coping','cherry'):
            mat.use_nodes = True
            tree = mat.node_tree
            noise = tree.nodes.new('ShaderNodeTexNoise')
            noise.inputs['Scale'].default_value = .85
            noise.inputs['Detail'].default_value = 4
            coords = tree.nodes.new('ShaderNodeTexCoord')
            tree.links.new(coords.outputs['Object'],noise.inputs['Vector'])
            ramp = tree.nodes.new('ShaderNodeValToRGB')
            for el,factor,pos in zip(ramp.color_ramp.elements,(.6,1.3),(.28,.72)):
                el.position = pos
                el.color = [*(v*factor for v in mat.diffuse_color[:3]),1]
            tree.links.new(noise.outputs['Fac'],ramp.inputs['Fac'])
            tree.links.new(ramp.outputs['Color'],tree.nodes.get('Principled BSDF').inputs['Base Color'])
        mesh.materials.append(mat)
    indices = {name:i for i,name in enumerate(palette)}
    mesh.polygons.foreach_set('material_index',[indices[c] for c in colors])
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 5
    scene.cycles.max_bounces = 3
    scene.cycles.use_denoising = True
    scene.world = bpy.data.worlds.new('Sky')
    scene.world.color = (.52,.56,.63)
    scene.view_settings.view_transform = 'Standard'
    scene.render.film_transparent = True
    bpy.ops.object.light_add(type='SUN',location=(300,-200,400))
    sun = bpy.context.object
    sun.rotation_euler = (-sun.location).to_track_quat('-Z','Y').to_euler()
    sun.data.energy = 3.2
    sun.data.angle = .12
    bpy.ops.object.camera_add(location=(0,-866.0254,520))
    scene.camera = cam = bpy.context.object
    cam.rotation_euler = (pi/3,0,0)
    cam.data.type = 'ORTHO'
    cam.data.clip_end = 2000
    for f in range(8):
        obj.rotation_euler.z = -(f+1)*pi/4
        # Even dimensions and a common 3.5 pixels per world unit.
        width = [int((length+48)*.71)+8,64,length+12][(0,1,0,2)[f%4]]
        height = [length*.36+94,length*.5+94,120][(0,1,0,2)[f%4]]
        width,height = (int(v/4+1)*4 for v in (width,height))
        cam.data.ortho_scale = max(width,height)
        scene.render.resolution_x = round(width*3.5)
        scene.render.resolution_y = round(height*3.5)
        scene.render.filepath = str(out/f'{model}.f{f}.png')
        bpy.context.view_layer.update()
        from bpy_extras.object_utils import world_to_camera_view
        # The map anchor is on the town side, 30 units behind the depot centre.
        origin = world_to_camera_view(scene,cam,obj.matrix_world @ Vector((0,30,0)))
        (out/f'{model}.f{f}.origin').write_text(
            f'{origin.x*width*3.5} {(1-origin.y)*height*3.5}')
        bpy.ops.render.render(write_still=True)


for model in args[1:]:
    build(model)
