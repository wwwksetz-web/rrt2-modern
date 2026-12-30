struct Uniforms {
    view_proj: mat4x4<f32>,
    light: vec4<f32>,
    viewport: vec2<f32>,
    // Screen pixels per native sprite pixel.
    sprite_scale: f32,
    water_frame: u32,
    anim: u32,
    enhanced: u32,
};

@group(0) @binding(0) var<uniform> u: Uniforms;
@group(1) @binding(0) var atlas: texture_2d<f32>;
@group(1) @binding(1) var samp: sampler;

// Pull sprites this far towards the camera (world units along the view ray) so a building does not
// sink into the ground in front of its anchor.
const DEPTH_BIAS: f32 = 1.5;
const DEPTH_RANGE: f32 = 5999.0;

struct Inst {
    @location(0) pos: vec3<f32>,
    @location(1) shade: f32,
    // x, y, w, h at native scale relative to the anchor, y down
    @location(2) rect: vec4<f32>,
    @location(3) uv: vec4<f32>,
};

struct VsOut {
    @builtin(position) clip: vec4<f32>,
    @location(0) uv: vec2<f32>,
    @location(1) @interpolate(flat) shade: f32,
    @location(2) local: vec2<f32>,
    // Offsets the billows, so that no two puffs look the same.
    @location(3) @interpolate(flat) drift: vec2<f32>,
    @location(4) @interpolate(flat) middle: vec2<f32>,
    @location(5) @interpolate(flat) reach: vec2<f32>,
};

@vertex
fn vs_main(@builtin(vertex_index) vi: u32, inst: Inst) -> VsOut {
    // Triangle strip: (0,0) (1,0) (0,1) (1,1)
    let corner = vec2<f32>(f32(vi & 1u), f32((vi >> 1u) & 1u));
    let c = u.view_proj * vec4<f32>(inst.pos, 1.0);
    // Snap the anchor to the pixel grid so sprites do not shimmer or blur when panning.
    let ndc = c.xy / c.w;
    let anchor_px = round((ndc * 0.5 + vec2<f32>(0.5)) * u.viewport);
    var out: VsOut;
    out.local = corner;
    var offset = inst.rect.xy + corner * inst.rect.zw;
    // Close up the puffs swell into one another.
    if u.enhanced != 0u && inst.shade < -1.0 {
        let swell = 0.45*smoothstep(1.1,1.9,u.sprite_scale);
        offset += (corner-vec2<f32>(0.5))*inst.rect.zw*swell;
    }
    // Trees and their shadows sway together. The roots remain fixed, and low
    // stumps and logs hardly move.
    if inst.shade == 2.0 || inst.shade == 3.0 {
        let phase = dot(inst.pos.xz,vec2<f32>(0.81,0.43))+f32(u.anim)*0.145;
        offset.x += (1.0-corner.y)*clamp((inst.rect.w-14.0)*0.022,0.0,1.35)*sin(phase);
    }
    if inst.shade >= 3.0 {
        let rise = (1.0-corner.y)*inst.rect.w;
        let base = inst.rect.y+inst.rect.w;
        let tree = inst.shade == 3.0;
        offset.x -= rise * select(0.75,0.96,tree);
        offset.y = base - select(0.16,0.04,tree)*inst.rect.z + rise*0.39;
    }
    let sx_px = anchor_px.x + offset.x * u.sprite_scale;
    // Sprite y grows downwards, the clip space y upwards.
    let sy_px = anchor_px.y - offset.y * u.sprite_scale;
    out.clip = vec4<f32>(
        sx_px / u.viewport.x * 2.0 - 1.0,
        sy_px / u.viewport.y * 2.0 - 1.0,
        c.z / c.w - DEPTH_BIAS / DEPTH_RANGE,
        1.0,
    );
    out.uv = mix(inst.uv.xy, inst.uv.zw, corner);
    out.shade = inst.shade;
    out.middle = (inst.uv.xy+inst.uv.zw)*0.5;
    out.reach = (inst.uv.zw-inst.uv.xy)*0.25;
    out.drift = vec2<f32>(inst.pos.x*0.7 + inst.pos.z*1.9, inst.rect.y*0.045);
    return out;
}

fn hash(p: vec2<f32>) -> f32 {
    var h = bitcast<u32>(i32(p.x))*0x9E3779B1u ^ bitcast<u32>(i32(p.y))*0x85EBCA77u;
    h = (h ^ (h >> 15u))*0xC2B2AE3Du;
    return f32((h ^ (h >> 13u)) & 0xffffu)/65535.0;
}

fn noise(p: vec2<f32>) -> f32 {
    let i = floor(p);
    let f = p-i;
    let w = f*f*(3.0-2.0*f);
    return mix(mix(hash(i),hash(i+vec2<f32>(1.0,0.0)),w.x),
               mix(hash(i+vec2<f32>(0.0,1.0)),hash(i+vec2<f32>(1.0,1.0)),w.x),w.y);
}

// Rounded billows inside a puff: the small picture only supplies its outline.
fn billow(p: vec2<f32>) -> f32 {
    return noise(p)*0.64 + noise(p*2.1+vec2<f32>(4.7,1.3))*0.27 + noise(p*4.3+vec2<f32>(1.9,8.1))*0.09;
}

fn srgb_to_linear(c: vec3<f32>) -> vec3<f32> {
    let lo = c / 12.92;
    let hi = pow((c + vec3<f32>(0.055)) / 1.055, vec3<f32>(2.4));
    return select(hi, lo, c <= vec3<f32>(0.04045));
}

@fragment
fn fs_main(in: VsOut) -> @location(0) vec4<f32> {
    let size = vec2<f32>(textureDimensions(atlas, 0));
    let texel = in.uv * size;
    // Mip level from the screen-space footprint (uniform control flow).
    let footprint = max(length(dpdx(texel)), length(dpdy(texel)));
    let lod = max(log2(max(footprint, 1e-4)), 0.0);
    // Screen pixels per texel; artwork and original sprites have different sizes in the atlas.
    let s = 1.0 / max(footprint, 1e-4);

    // Sharp bilinear: keep pixel-art texels crisp at high zoom, while letting high-resolution 3D
    // vehicle replacements (`shade == 1.5`) use smooth trilinear filtering up to 4.4x zoom.
    let vehicle_art = u.enhanced != 0u && in.shade > 1.25 && in.shade < 1.75;
    var coord = in.uv;
    if s > 1.0 && !vehicle_art {
        let t = texel - vec2<f32>(0.5);
        let i = floor(t);
        let f = clamp((t - i - vec2<f32>(0.5)) * s + vec2<f32>(0.5), vec2<f32>(0.0), vec2<f32>(1.0));
        coord = (i + f + vec2<f32>(0.5)) / size;
    }
    if in.shade >= 3.0 {
        // Increasing penumbra towards the tip, with darker contact near the base.
        let blur = clamp(lod + 0.55 + (1.0-in.local.y)*1.8,1.0,3.0);
        let mask = textureSampleLevel(atlas,samp,in.uv,blur).a;
        let density = mask * (0.25 + 0.38*in.local.y);
        return vec4<f32>(vec3<f32>(0.018,0.035,0.057)*density,density);
    }
    let smoke = u.enhanced != 0u && in.shade < -1.0;
    let c = textureSampleLevel(atlas, samp, coord, select(lod, min(lod + 0.65, 3.0), smoke));
    if c.a < 0.004 && !smoke {
        discard;
    }
    // Premultiplied, gamma encoded -> premultiplied linear.
    // A negative shade marks a translucent sprite (smoke): |shade| tints, the alpha is scaled.
    // Chimney smoke (below -2.5) is denser and keeps its own colour.
    let chimney = smoke && in.shade < -2.5;
    let k = select(select(select(1.0, 0.7, in.shade < 0.0), 0.49, smoke), 0.92, chimney);
    let a = c.a * k;
    let straight = c.rgb / max(c.a, 0.004);
    if u.enhanced != 0u {
        let sun = clamp(0.58*in.local.x+0.58*(1.0-in.local.y),0.0,1.0);
        let side = mix(vec3<f32>(0.62,0.66,0.76),vec3<f32>(1.58,1.33,1.00),smoothstep(0.16,0.94,sun));
        let base = srgb_to_linear(straight);
        if smoke {
            // Up close the puff is built from billows; from afar the picture itself suffices.
            let near = smoothstep(1.1,1.9,u.sprite_scale);
            if near > 0.0 {
                let p = in.local*3.4+in.drift*2.3;
                let b = billow(p);
                // Height difference towards the sun gives every billow a lit and a shaded side.
                let relief = b-billow(p+vec2<f32>(0.42,-0.42));
                let away = length((in.local-vec2<f32>(0.5))*2.0);
                let body = smoothstep(0.02,0.34,1.0-away+(b-0.5)*0.95)*(1.0-smoothstep(0.82,1.0,away));
                let tone = mix(vec3<f32>(0.42,0.46,0.54),vec3<f32>(1.75,1.58,1.32),
                               clamp(0.62+relief*1.2+(sun-0.5)*0.7,0.0,1.0));
                let old = (base*side+mix(vec3<f32>(0.08,0.12,0.18),vec3<f32>(1.15,0.94,0.64),sun*sun))*a;
                // White steam or dark smoke, taken from the picture as a whole.
                var whole = vec4<f32>(0.0);
                for (var i = 0u; i < 9u; i = i + 1u) {
                    let q = vec2<f32>(f32(i%3u),f32(i/3u))-vec2<f32>(1.0);
                    whole += textureSampleLevel(atlas,samp,in.middle+q*in.reach,1.0);
                }
                let grey = clamp(dot(srgb_to_linear(whole.rgb/max(whole.a,0.05)),vec3<f32>(0.33))*1.9,0.10,1.0);
                let density = body*0.74*clamp(0.35+whole.a*0.14,0.0,1.0);
                return mix(vec4<f32>(old,a),vec4<f32>(tone*grey*density,density),near);
            }
            let glow = select(1.0,clamp(base.g*0.8,0.0,0.5),chimney);
            let backlight = mix(vec3<f32>(0.08,0.12,0.18),vec3<f32>(1.15,0.94,0.64),sun*sun)*glow;
            return vec4<f32>((base*side+backlight)*a,a);
        }
        if in.shade < 0.0 {
            return vec4<f32>(base*abs(in.shade)*a,a);
        }
        // Pre-lit 3D vehicle replacement art: keep its own directional shading and specular
        // highlights intact while matching the HDR exposure of the enhanced terrain.
        if in.shade > 1.25 && in.shade < 1.75 {
            let lit = base * vec3<f32>(1.16, 1.13, 1.08) + vec3<f32>(0.002, 0.004, 0.008);
            return vec4<f32>(lit * a, a);
        }
        let edge_uv = coord + vec2<f32>(1.7,-1.7) * exp2(min(lod,2.0)) / size;
        let edge = max(c.a-textureSampleLevel(atlas,samp,edge_uv,lod).a,0.0);
        let rim = vec3<f32>(0.53,0.33,0.11) * edge * sun;
        let lit = base*side + rim + vec3<f32>(0.003,0.006,0.012);
        return vec4<f32>(lit*a,a);
    }
    let lin = srgb_to_linear(clamp(straight * abs(in.shade), vec3<f32>(0.0), vec3<f32>(1.0)));
    return vec4<f32>(lin * a, a);
}
