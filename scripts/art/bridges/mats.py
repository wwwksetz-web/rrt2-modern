"""Cycles materials for the bridges, sized in world units (1 unit = 1 native pixel, ~0.1 m)."""
import os
from math import pi
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
TRAIN_TEX = os.path.join(HERE, '..', 'trains', 'textures')
OWN_TEX = os.path.join(HERE, 'textures')
# Flat ground under the key sun renders about this much brighter than its albedo; the track
# pieces are divided by it so they come out like the painted track picture.
GROUND_GAIN = 1.0
PERIOD = None  # y period (bay length) for the viaduct: noise then repeats seamlessly


def srgb(c):
    return tuple(((v / 255) if v > 1 else v) ** 2.2 for v in c)


def img(name):
    for d in (OWN_TEX, TRAIN_TEX):
        p = os.path.join(d, name)
        if os.path.isfile(p):
            return bpy.data.images.load(p, check_existing=True)
    raise FileNotFoundError(name)


class NT:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.nt = self.mat.node_tree
        self.nt.nodes.clear()
        self.out = self.n('ShaderNodeOutputMaterial')
        self.bsdf = self.n('ShaderNodeBsdfPrincipled')
        self.link(self.bsdf.outputs[0], self.out.inputs['Surface'])
        self.tc = self.n('ShaderNodeTexCoord')

    def n(self, kind, **kw):
        node = self.nt.nodes.new(kind)
        for k, v in kw.items():
            setattr(node, k, v)
        return node

    def link(self, a, b):
        self.nt.links.new(a, b)

    def put(self, sock, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.link(value, sock)
        else:
            sock.default_value = value

    def math(self, op, a, b=0.0, clamp=False):
        m = self.n('ShaderNodeMath', operation=op, use_clamp=clamp)
        self.put(m.inputs[0], a)
        self.put(m.inputs[1], b)
        return m.outputs[0]

    def mix(self, fac, a, b, blend='MIX'):
        m = self.n('ShaderNodeMix', data_type='RGBA', blend_type=blend, clamp_result=True)
        self.put(m.inputs[0], fac)
        self.put(m.inputs[6], a if isinstance(a, bpy.types.NodeSocket) else (*a[:3], 1))
        self.put(m.inputs[7], b if isinstance(b, bpy.types.NodeSocket) else (*b[:3], 1))
        return m.outputs[2]

    def coords(self):
        return self.tc.outputs['Object']

    def noise(self, scale, detail=4.0, rough=.55, stretch=(1, 1, 1)):
        """Noise in object space; repeats along y with PERIOD when that is set."""
        tex = self.n('ShaderNodeTexNoise')
        tex.inputs['Detail'].default_value = detail
        tex.inputs['Roughness'].default_value = rough
        co = self.coords()
        sep = self.n('ShaderNodeSeparateXYZ')
        self.link(co, sep.inputs[0])
        if PERIOD:
            tex.noise_dimensions = '4D'
            r = PERIOD / (2 * pi)
            ang = self.math('MULTIPLY', sep.outputs[1], 2 * pi / PERIOD)
            cy = self.math('MULTIPLY', self.math('COSINE', ang), r)
            sy = self.math('MULTIPLY', self.math('SINE', ang), r)
            comb = self.n('ShaderNodeCombineXYZ')
            self.link(self.math('MULTIPLY', sep.outputs[0], stretch[0]), comb.inputs[0])
            self.link(self.math('MULTIPLY', cy, stretch[1]), comb.inputs[1])
            self.link(self.math('MULTIPLY', sep.outputs[2], stretch[2]), comb.inputs[2])
            self.link(comb.outputs[0], tex.inputs['Vector'])
            self.put(tex.inputs['W'], self.math('MULTIPLY', sy, stretch[1]))
        else:
            vm = self.n('ShaderNodeVectorMath', operation='MULTIPLY')
            vm.inputs[1].default_value = stretch
            self.link(co, vm.inputs[0])
            self.link(vm.outputs[0], tex.inputs['Vector'])
        tex.inputs['Scale'].default_value = scale
        return tex.outputs['Fac']

    def ramp(self, fac, a, b, pa=0.0, pb=1.0):
        r = self.n('ShaderNodeMapRange', clamp=True)
        self.put(r.inputs['Value'], fac)
        r.inputs['From Min'].default_value = pa
        r.inputs['From Max'].default_value = pb
        return r.outputs[0] if (a, b) == (0, 1) else self.math(
            'ADD', a, self.math('MULTIPLY', r.outputs[0], b - a))

    def ao(self, dist):
        node = self.n('ShaderNodeAmbientOcclusion', samples=6)
        node.inputs['Distance'].default_value = dist
        return node.outputs['AO']

    def boximage(self, name, size, blend=.2, uv=False):
        tex = self.n('ShaderNodeTexImage')
        tex.image = img(name)
        tex.extension = 'REPEAT'
        mp = self.n('ShaderNodeMapping')
        if uv:
            self.link(self.tc.outputs['UV'], mp.inputs[0])
        else:
            tex.projection = 'BOX'
            tex.projection_blend = blend
            self.link(self.coords(), mp.inputs[0])
            mp.inputs['Scale'].default_value = (1 / size,) * 3
        self.link(mp.outputs[0], tex.inputs[0])
        return tex.outputs['Color']

    def bump(self, height, strength, dist):
        b = self.n('ShaderNodeBump')
        b.inputs['Strength'].default_value = strength
        b.inputs['Distance'].default_value = dist
        self.put(b.inputs['Height'], height)
        self.link(b.outputs[0], self.bsdf.inputs['Normal'])

    def finish(self, color, rough, metal=0.0, spec=.4):
        self.put(self.bsdf.inputs['Base Color'], color)
        self.put(self.bsdf.inputs['Roughness'], rough)
        self.bsdf.inputs['Metallic'].default_value = metal
        self.bsdf.inputs['Specular IOR Level'].default_value = spec
        return self.mat


def bw(m, color):
    node = m.n('ShaderNodeRGBToBW')
    m.link(color, node.inputs[0])
    return node.outputs[0]


def masonry(name, tint=(1, 1, 1), size=55.0, gain=1.0, stains=.35, moss=0.0, dark_bottom=-26.0):
    m = NT(name)
    tex = m.boximage('masonry.png', size)
    col = m.mix(1.0, (gain * tint[0], gain * tint[1], gain * tint[2]), tex, 'MULTIPLY')
    var = m.noise(1 / 38, 3)
    col = m.mix(m.ramp(var, 0, 1, .3, .7), m.mix(1, col, (.86, .84, .82), 'MULTIPLY'),
                m.mix(1, col, (1.1, 1.08, 1.02), 'MULTIPLY'))
    # Rain streaks run down the walls, heavier towards the foot.
    streak = m.noise(1 / 9, 5, .6, stretch=(1, 1, .12))
    sep = m.n('ShaderNodeSeparateXYZ')
    m.link(m.coords(), sep.inputs[0])
    low = m.ramp(sep.outputs[2], 1, 0, dark_bottom, 2)
    st = m.math('MULTIPLY', m.ramp(streak, 0, 1, .45, .75), m.math('ADD', .35, low), clamp=True)
    col = m.mix(m.math('MULTIPLY', st, stains), col, (.05, .045, .04))
    if moss:
        wet = m.ramp(sep.outputs[2], 1, 0, -31, -24)
        mossn = m.ramp(m.noise(1 / 4, 6), 0, 1, .4, .7)
        col = m.mix(m.math('MULTIPLY', m.math('MULTIPLY', wet, mossn), moss), col, (.05, .07, .03))
        col = m.mix(m.math('MULTIPLY', wet, .45), col, (.04, .04, .035))
    col = m.mix(m.math('MULTIPLY', m.math('SUBTRACT', 1, m.ao(2.5)), .55), col, (.02, .018, .016))
    m.bump(bw(m, tex), .55, .5)
    return m.finish(col, .9, 0, .3)


def ashlar(name, tint, size=30.0):
    """Dressed lighter stone for copings, voussoirs and quoins."""
    m = NT(name)
    tex = m.boximage('masonry.png', size)
    grey = bw(m, tex)
    col = m.mix(1, (tint[0] * 2.4, tint[1] * 2.4, tint[2] * 2.4), tex, 'MULTIPLY')
    col = m.mix(m.ramp(m.noise(1 / 6, 4), 0, 1, .3, .8), m.mix(1, col, (.82, .8, .78), 'MULTIPLY'), col)
    col = m.mix(m.math('MULTIPLY', m.math('SUBTRACT', 1, m.ao(1.5)), .6), col, (.02, .018, .016))
    m.bump(grey, .3, .3)
    return m.finish(col, .85, 0, .3)


def steel_paint(name, color=(.052, .044, .038), rust=.55):
    m = NT(name)
    soot = m.boximage('soot.png', 26)
    base = m.mix(.5, color, m.mix(1, soot, (4.0, 4.0, 4.0), 'MULTIPLY'), 'MULTIPLY')
    patch = m.ramp(m.noise(1 / 5, 7, .62), 0, 1, .56, .70)
    ao = m.ao(1.8)
    crev = m.math('SUBTRACT', 1, ao)
    rmask = m.math('MULTIPLY', m.math('ADD', patch, m.math('MULTIPLY', crev, .9)), rust, clamp=True)
    rustc = m.mix(m.ramp(m.noise(1.3, 4), 0, 1, .3, .7), (.11, .042, .016), (.20, .085, .03))
    col = m.mix(rmask, base, rustc)
    # Dust settles on top faces.
    geo = m.n('ShaderNodeNewGeometry')
    sep = m.n('ShaderNodeSeparateXYZ')
    m.link(geo.outputs['Normal'], sep.inputs[0])
    col = m.mix(m.math('MULTIPLY', m.ramp(sep.outputs[2], 0, 1, .5, 1), .25), col, (.12, .10, .08))
    col = m.mix(m.math('MULTIPLY', crev, .6), col, (.012, .01, .009))
    m.bump(m.noise(2.2, 6), .12, .2)
    rough = m.ramp(rmask, .5, .85)
    return m.finish(col, rough, .35, .45)


def timber(name, tint=(.30, .19, .11), gain=1.0, ao=.55):
    m = NT(name)
    tex = m.boximage('timber.png', 1, uv=True)
    k = gain * 2.2
    col = m.mix(1, (tint[0] * k, tint[1] * k, tint[2] * k), tex, 'MULTIPLY')
    col = m.mix(m.ramp(m.noise(1 / 14, 3), 0, 1, .3, .7), m.mix(1, col, (.7, .68, .66), 'MULTIPLY'), col)
    col = m.mix(m.math('MULTIPLY', m.math('SUBTRACT', 1, m.ao(1.6)), ao), col, (.012, .009, .007))
    m.bump(bw(m, tex), .35, .25)
    return m.finish(col, .82, 0, .25)


def sleeper(name):
    # Painted track sleepers: timber, partly greyed, about rgb(.29,.26,.22) in sRGB.
    m = NT(name)
    tex = m.boximage('timber.png', 1, uv=True)
    grey = bw(m, tex)
    gr = m.n('ShaderNodeCombineColor')
    m.link(grey, gr.inputs[0]); m.link(grey, gr.inputs[1]); m.link(grey, gr.inputs[2])
    t = m.mix(.45, tex, gr.outputs[0])
    tone = tuple(v ** 2.2 / GROUND_GAIN / .30 for v in (.29, .26, .22))
    col = m.mix(1, tone, t, 'MULTIPLY')
    col = m.mix(m.math('MULTIPLY', m.math('SUBTRACT', 1, m.ao(1.2)), .5), col, (.01, .008, .006))
    m.bump(grey, .3, .2)
    return m.finish(col, .85, 0, .2)


def gravel(name, double):
    m = NT(name)
    tex = m.n('ShaderNodeTexImage')
    tex.image = img('gravel.png')
    mp = m.n('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (1 / 90.51, 1 / 90.51, 1)
    m.link(m.coords(), mp.inputs[0])
    m.link(mp.outputs[0], tex.inputs[0])
    sep = m.n('ShaderNodeSeparateXYZ')
    m.link(m.coords(), sep.inputs[0])
    d = m.math('ABSOLUTE', sep.outputs[0])
    if double:
        d = m.math('ABSOLUTE', m.math('SUBTRACT', d, 16.97))
    oil = m.ramp(d, .80, 1.0, 1.8, 11.8)
    foot = m.ramp(d, 1.0, .72, 15.4, 22.6)
    shade = m.math('MULTIPLY', m.math('MULTIPLY', oil, foot), 1 / GROUND_GAIN)
    gain = m.n('ShaderNodeCombineColor')
    for i in range(3):
        m.link(shade, gain.inputs[i])
    col = m.mix(1, tex.outputs[0], gain.outputs[0], 'MULTIPLY')
    col = m.mix(m.math('MULTIPLY', m.math('SUBTRACT', 1, m.ao(1.5)), .5), col, (.01, .01, .01))
    m.bump(bw(m, tex.outputs[0]), .4, .3)
    return m.finish(col, .95, 0, .2)


def plain(name, color, rough=.6, metal=0.0, noise=.15, ao=.5, coat=0.0):
    m = NT(name)
    col = m.mix(m.ramp(m.noise(1 / 3, 5), 0, 1, .3, .7),
                tuple(c * (1 - noise) for c in color), tuple(c * (1 + noise * .6) for c in color))
    if ao:
        col = m.mix(m.math('MULTIPLY', m.math('SUBTRACT', 1, m.ao(1.2)), ao), col, (.01, .009, .008))
    if coat:
        m.bsdf.inputs['Coat Weight'].default_value = coat
        m.bsdf.inputs['Coat Roughness'].default_value = .1
    return m.finish(col, rough, metal)


def rail_head(name):
    m = NT(name)
    geo = m.n('ShaderNodeNewGeometry')
    sep = m.n('ShaderNodeSeparateXYZ')
    m.link(geo.outputs['Normal'], sep.inputs[0])
    top = m.ramp(sep.outputs[2], 0, 1, .6, .9)
    bright = tuple(v / GROUND_GAIN for v in srgb((.70, .70, .72)))
    side = srgb((.36, .30, .26))
    col = m.mix(top, side, bright)
    return m.finish(col, m.ramp(top, .6, .3), .5, .5)


def library(stone_size=55.0, double=False, period=None):
    global PERIOD
    PERIOD = period
    lib = {
        'stone': masonry('stone', (1, .98, .94), stone_size),
        'stone_dark': masonry('stone_dark', (.86, .84, .8), stone_size, stains=.45),
        'pier': masonry('pier', (.95, .93, .9), stone_size, stains=.5, moss=.8),
        'ashlar': ashlar('ashlar', (.40, .36, .31)),
        'ashlar_lt': ashlar('ashlar_lt', (.46, .42, .36)),
        'steel': steel_paint('steel'),
        'steel_dk': steel_paint('steel_dk', (.036, .031, .028), .45),
        'timber': timber('timber'),
        'timber_dk': timber('timber_dk', (.20, .13, .08)),
        'sleeper': sleeper('sleeper'),
        'gravel': gravel('gravel', double),
        'rail': plain('rail', srgb((.30, .21, .16)), .7, .2, .2),
        'rail_head': rail_head('rail_head'),
        'chair': plain('chair', srgb((.21, .165, .135)), .7, .3, .15),
        'iron': plain('iron', (.028, .027, .027), .5, .55, .25),
        'rivet': plain('rivet', (.045, .038, .032), .55, .4, .3, ao=0),
        'galv': plain('galv', (.33, .34, .34), .42, .75, .22),
        'galv_dk': plain('galv_dk', (.17, .175, .175), .5, .7, .22),
        'porcelain': plain('porcelain', (.20, .055, .022), .15, 0, .1, coat=.6),
        'concrete': plain('concrete', (.30, .29, .27), .9, 0, .25),
        'copper': plain('copper', (.30, .17, .08), .4, .8, .2),
    }
    return lib
