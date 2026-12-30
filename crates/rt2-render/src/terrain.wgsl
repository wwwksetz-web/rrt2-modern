struct Uniforms {
    view_proj: mat4x4<f32>,
    // Direction towards the light (xyz, normalised).
    light: vec4<f32>,
    viewport: vec2<f32>,
    // Screen pixels per native sprite pixel.
    sprite_scale: f32,
    // Ocean animation frame, 0..16.
    water_frame: u32,
    // Free-running animation counter.
    anim: u32,
    enhanced: u32,
    map_size: vec2<f32>,
};

@group(0) @binding(0) var<uniform> u: Uniforms;
@group(1) @binding(0) var ground_tex: texture_2d_array<f32>;
@group(1) @binding(1) var ocean_tex: texture_2d_array<f32>;
@group(1) @binding(2) var track_tex: texture_2d_array<f32>;
@group(1) @binding(3) var samp: sampler;
// river.imb (90 layers) followed by road.imb
@group(1) @binding(4) var extra_tex: texture_2d_array<f32>;
@group(1) @binding(5) var beach_tex: texture_2d_array<f32>;

@group(1) @binding(6) var photos: texture_2d_array<f32>;
@group(1) @binding(7) var photo_samp: sampler;
@group(1) @binding(8) var rails_tex: texture_2d_array<f32>;

const NO_LAYER: u32 = 0xffffffffu;

struct VsIn {
    @location(0) position: vec3<f32>,
    @location(1) normal: vec3<f32>,
    @location(2) uv: vec2<f32>,
    // [ground, ocean, track, quarter turns]
    @location(3) layers: vec4<u32>,
    // overlay codes: layer | turns << 12 | stack << 14, first = on top
    @location(4) overlays: vec4<u32>,
    @location(5) material: vec4<f32>,
    @location(6) land: u32,
};

struct VsOut {
    @builtin(position) clip: vec4<f32>,
    @location(0) normal: vec3<f32>,
    @location(1) uv: vec2<f32>,
    @location(2) @interpolate(flat) layers: vec4<u32>,
    @location(3) @interpolate(flat) overlays: vec4<u32>,
    @location(4) world: vec2<f32>,
    @location(5) material: vec4<f32>,
    @location(6) @interpolate(flat) land: u32,
};

@vertex
fn vs_main(in: VsIn) -> VsOut {
    var out: VsOut;
    out.clip = u.view_proj * vec4<f32>(in.position, 1.0);
    out.world = in.position.xz;
    out.material = in.material;
    out.normal = in.normal;
    out.uv = in.uv;
    out.layers = in.layers;
    out.overlays = in.overlays;
    out.land = in.land;
    return out;
}

fn srgb_to_linear(c: vec3<f32>) -> vec3<f32> {
    let lo = c / 12.92;
    let hi = pow((c + vec3<f32>(0.055)) / 1.055, vec3<f32>(2.4));
    return select(hi, lo, c <= vec3<f32>(0.04045));
}

// Rotate texture coordinates by `turns` quarter turns about the tile centre.
fn rotate_uv(uv: vec2<f32>, turns: u32) -> vec2<f32> {
    switch turns & 3u {
        case 1u: { return vec2<f32>(1.0 - uv.y, uv.x); }
        case 2u: { return vec2<f32>(1.0 - uv.x, 1.0 - uv.y); }
        case 3u: { return vec2<f32>(uv.y, 1.0 - uv.x); }
        default: { return uv; }
    }
}

fn clamp_layer(layer: u32, count: u32) -> i32 {
    return i32(min(layer, count - 1u));
}

// Rotate a texture-space derivative by `turns` quarter turns (the linear part of rotate_uv).
fn rotate_vec(d: vec2<f32>, turns: u32) -> vec2<f32> {
    switch turns & 3u {
        case 1u: { return vec2<f32>(-d.y, d.x); }
        case 2u: { return vec2<f32>(-d.x, -d.y); }
        case 3u: { return vec2<f32>(d.y, -d.x); }
        default: { return d; }
    }
}

// Premultiplied colour of one overlay code (transparent black when the slot is unused). Uses
// explicit gradients so it can sit behind a branch.
fn overlay_sample(code: u32, uv: vec2<f32>, ddx: vec2<f32>, ddy: vec2<f32>) -> vec4<f32> {
    if code == 0xffffffffu {
        return vec4<f32>(0.0);
    }
    let layer = code & 0xfffu;
    let turns = (code >> 12u) & 3u;
    let stack = code >> 14u;
    let ruv = rotate_uv(uv, turns);
    let rx = rotate_vec(ddx, turns);
    let ry = rotate_vec(ddy, turns);
    if stack == 0u {
        return textureSampleGrad(ground_tex, samp, ruv, clamp_layer(layer, textureNumLayers(ground_tex)), rx, ry);
    }
    if stack == 1u {
        // River: 5 frames of 18 pieces.
        return textureSampleGrad(extra_tex, samp, ruv, clamp_layer(layer + (u.anim % 5u) * 18u, textureNumLayers(extra_tex)), rx, ry);
    }
    if stack == 2u {
        return textureSampleGrad(extra_tex, samp, ruv, clamp_layer(90u + layer, textureNumLayers(extra_tex)), rx, ry);
    }
    // Shore: 32 frames of 8 pieces.
    return textureSampleGrad(beach_tex, samp, ruv, clamp_layer(layer + (u.anim & 31u) * 8u, textureNumLayers(beach_tex)), rx, ry);
}

// Picture in `rails_tex` of every record of the single track; double track follows 50 later.
const RAILS = array<u32,65>(
    0u,6u,4u,12u,10u,18u,30u,20u,43u,1u,13u,14u,16u,
    46u,99u,99u,99u,99u,99u,24u,45u,21u,23u,22u,26u,25u,
    27u,49u,33u,34u,36u,48u,37u,99u,99u,99u,99u,28u,17u,
    5u,40u,7u,41u,8u,11u,19u,31u,99u,99u,99u,29u,38u,
    2u,15u,35u,32u,47u,3u,39u,42u,99u,99u,99u,9u,44u,
);

fn track_sample(layer: u32, uv: vec2<f32>, dx: vec2<f32>, dy: vec2<f32>) -> vec4<f32> {
    let double = layer >= 65u;
    var rails = RAILS;
    let picture = rails[min(select(layer,layer-65u,double),64u)];
    if picture == 99u {
        return textureSampleGrad(track_tex,samp,uv,clamp_layer(layer,textureNumLayers(track_tex)),dx,dy);
    }
    // The pictures end at the tile: stay clear of the opposite side.
    let inner = clamp(uv,vec2<f32>(0.002),vec2<f32>(0.998));
    return textureSampleGrad(rails_tex,samp,inner,picture+select(0u,50u,double),dx,dy);
}

// Keep implicit derivatives and the original compositing order in classic mode.
@fragment
fn classic(in: VsOut) -> @location(0) vec4<f32> {
    // Sampling must happen in uniform control flow, so everything is sampled and then selected.
    let g_layers = textureNumLayers(ground_tex);
    let o_layers = textureNumLayers(ocean_tex);
    let t_layers = textureNumLayers(track_tex);
    let ground = textureSample(ground_tex, samp, rotate_uv(in.uv, in.layers.w), clamp_layer(in.layers.x, g_layers));
    let ocean = textureSample(ocean_tex, samp, in.uv, clamp_layer(in.layers.y + u.water_frame * 4u, o_layers));
    let track = textureSample(track_tex, samp, in.uv, clamp_layer(in.layers.z, t_layers));

    // Premultiplied, gamma-encoded colours composited like the original: water, ground, track.
    var rgb = vec3<f32>(0.05, 0.1, 0.2);
    if in.layers.y != NO_LAYER {
        rgb = ocean.rgb;
    }
    if in.layers.x != NO_LAYER {
        rgb = ground.rgb + (1.0 - ground.a) * rgb;
    }
    // Overlays go under each other in list order: the first one is on top.
    let ddx = dpdx(in.uv);
    let ddy = dpdy(in.uv);
    for (var k = 3; k >= 0; k = k - 1) {
        let o = overlay_sample(in.overlays[k], in.uv, ddx, ddy);
        rgb = o.rgb + (1.0 - o.a) * rgb;
    }
    if in.layers.z != NO_LAYER {
        rgb = track.rgb + (1.0 - track.a) * rgb;
    }

    // Soft relief shading: flat ground is unchanged, slopes facing the light get brighter.
    let d = dot(normalize(in.normal), u.light.xyz) - u.light.y;
    let shade = clamp(1.0 + 0.9 * d, 0.55, 1.35);
    return vec4<f32>(srgb_to_linear(clamp(rgb * shade, vec3<f32>(0.0), vec3<f32>(1.0))), 1.0);
}

// Two travelling wave trains break up the reflected sky. The foam band
// follows the interpolated distance to land, never the individual tile UV.
fn lake(p: vec2<f32>, depth: f32, ripple: f32, river: bool) -> vec3<f32> {
    let time = f32(u.anim) * 0.125;
    let near = smoothstep(0.06,0.42,u.sprite_scale);
    // Advect two unrelated height fields along the wind. Preserve broad
    // reflections when the individual ripples fall below pixel size.
    let lod = clamp(0.65-log2(max(u.sprite_scale,0.015)),0.0,5.0);
    let drift = vec2<f32>(0.012,0.006)*time;
    let noise = textureSampleLevel(photos,photo_samp,p*0.117+drift,2,lod).g-0.39;
    let swell = textureSampleLevel(photos,photo_samp,p.yx*0.039-drift*0.33,0,lod+0.5).g-0.49;
    let wave = sin(dot(p,vec2<f32>(1.31,1.77))+time*0.71+swell*9.0);
    let cross_wave = cos(dot(p,vec2<f32>(-2.37,1.68))-time*0.51+wave*1.12+noise*5.0);
    let chop = sin(dot(p,vec2<f32>(17.6,20.3))+time*1.41+cross_wave*2.7+noise*11.0)*near;
    let n = normalize(vec3<f32>(0.089*wave+noise*0.82+swell*0.69,1,
                      0.083*cross_wave+0.082*chop+0.11*ripple+noise*0.65));
    let eye = vec3<f32>(0.0,0.5,0.8660254);
    let sky_ray = reflect(-eye,n);
    let fresnel = 0.038+0.49*pow(1.0-clamp(dot(eye,n),0.0,1.0),4.0);
    let sky = mix(vec3<f32>(1.32,1.04,0.68),vec3<f32>(0.20,0.55,0.94),clamp(sky_ray.y*1.45,0.0,1.0));
    let sun = normalize(vec3<f32>(0.34,0.59,-0.74));
    let glint = pow(max(dot(sky_ray,sun),0.0),173.0) * (0.12+near*0.88);
    let shallow = vec3<f32>(0.018,0.32,0.29);
    let deep = vec3<f32>(0.003,0.061,0.14);
    let base = mix(shallow,deep,smoothstep(0.32,0.97,depth));
    let foam = (1.0-smoothstep(0.04,0.18,abs(depth-0.46+wave*0.036+chop*0.025))) * (0.55+cross_wave*0.29);
    let water = mix(base,sky,fresnel) * (0.91 + 0.17*ripple + 0.07*wave);
    return water + vec3<f32>(1.0,0.88,0.62)*glint*select(4.0,0.62,river)
                 + vec3<f32>(0.78,0.91,0.94)*select(foam,0.0,river);
}

fn crop_colour(crop: u32) -> vec3<f32> {
    switch crop {
        case 0u: { return vec3<f32>(0.42,0.49,0.27); }   // pasture
        case 1u: { return vec3<f32>(0.71,0.60,0.36); }   // ripe wheat
        case 2u: { return vec3<f32>(0.45,0.36,0.27); }   // ploughed
        case 3u: { return vec3<f32>(0.39,0.50,0.25); }   // young grain
        case 4u: { return vec3<f32>(0.59,0.58,0.36); }   // mown hay
        case 7u: { return vec3<f32>(0.43,0.49,0.27); }   // orchard floor
        case 8u: { return vec3<f32>(0.45,0.40,0.28); }   // cotton
        case 9u: { return vec3<f32>(0.44,0.53,0.25); }   // sugar cane
        case 5u: { return vec3<f32>(0.32,0.42,0.23); }   // beet
        default: { return vec3<f32>(0.48,0.53,0.29); }   // meadow
    }
}

// Fields with rows, hedges and lanes, streets and worn yards (`land.rs`). Everything is
// measured in tiles; `wear` is mottled noise around zero.
fn land_use(land: u32, uv: vec2<f32>, world: vec2<f32>, base: vec3<f32>, photo: vec3<f32>) -> vec3<f32> {
    let kind = land & 3u;
    let lod = clamp(1.6-log2(max(u.sprite_scale,0.015)),0.0,6.0);
    let n1 = textureSampleLevel(photos,photo_samp,world*0.61,2,lod).g-0.394;
    let n2 = textureSampleLevel(photos,photo_samp,world.yx*0.173,0,lod).g-0.50;
    let wear = n1*0.8+n2*0.6;
    let close = smoothstep(0.22,0.62,u.sprite_scale);
    let aa = 0.011/max(u.sprite_scale,0.08);
    let tone = f32((land >> 16u) & 255u)/255.0;
    let border = vec4<f32>(uv.y,1.0-uv.x,1.0-uv.y,uv.x);
    if kind == 1u {
        let crop = (land >> 2u) & 15u;
        let across = select(world.x,world.y,((land >> 14u) & 1u) == 1u)+wear*0.02;
        // Rows of plants or furrows; wide mowing stripes on hay and meadow.
        let wide = crop == 0u || crop == 4u || crop == 6u;
        let row = sin(across*select(75.4,25.1,wide));
        let depth = select(vec3<f32>(0.17),vec3<f32>(0.055),wide)*close;
        var rgb = crop_colour(crop)*(0.90+0.19*tone)*(vec3<f32>(1.0)+row*depth);
        rgb *= mix(vec3<f32>(1.0),photo,0.55)*(1.0+wear*0.45);
        if crop == 8u {
            // Bushes in rows with their shade to the lower left and white bolls between the leaves.
            let size = 11.0;
            let cell = world*size;
            let r = fract(cell)-vec2<f32>(0.5);
            let soft = 0.06+aa*size;
            let bush = 1.0-smoothstep(0.31-soft,0.31+soft,length(r)+n1*0.22);
            let shade = 1.0-smoothstep(0.30,0.46,length(r-vec2<f32>(-0.05,0.17)));
            let leaf = vec3<f32>(0.27,0.37,0.16)*(1.05-0.9*r.y+n1*1.2);
            rgb = mix(rgb*(1.0-0.34*shade),leaf,bush);
            {
                let boll = fract(cell*2.7+vec2<f32>(n1,n2)*3.0)-vec2<f32>(0.5);
                rgb = mix(rgb,vec3<f32>(0.90,0.88,0.81),bush*(1.0-smoothstep(0.16,0.30,length(boll))));
            }
        }
        for (var k = 0u; k < 4u; k++) {
            let what = (land >> (6u+2u*k)) & 3u;
            if what == 0u { continue; }
            let along = select(world.x,world.y,(k & 1u) == 1u);
            let d = border[k]+wear*0.035;
            // Grass margin, then either a leafy hedge or a sandy lane.
            rgb = mix(base*0.92,rgb,smoothstep(0.055,0.10,d));
            if what == 1u {
                // A row of rounded bushes of uneven size; the neighbouring tile draws the other half.
                let place = along*8.0+0.35*sin(along*5.0+2.0);
                let bump = abs(fract(place)-0.5)*2.0;
                let size = 0.040+0.010*sin(floor(place)*2.4);
                let reach = size*sqrt(max(1.0-0.55*bump*bump,0.0))+n1*0.014;
                let sunny = k == 0u || k == 1u;
                // Soft shade on the ground at the side away from the sun.
                let shade = select(0.36,0.12,sunny)*(1.0-smoothstep(reach,reach+0.045,d));
                rgb *= 1.0-shade;
                let slope = clamp(d/max(reach,0.01),0.0,1.0)*select(-1.0,1.0,sunny);
                let leaf = mix(vec3<f32>(0.21,0.30,0.13),vec3<f32>(0.39,0.49,0.21),0.5+0.5*slope);
                let green = leaf*(1.0-0.22*bump*bump*close)*(1.0+n1*1.3);
                let soft = 0.006+aa;
                rgb = mix(green,rgb,smoothstep(reach-soft,reach+soft,d));
            } else {
                let ruts = 1.0-0.16*close*(1.0-smoothstep(0.0,0.010,abs(d-0.026)));
                rgb = mix(vec3<f32>(0.62,0.53,0.38)*ruts*(1.0+wear*0.5),rgb,smoothstep(0.044-aa,0.050+aa,d));
            }
        }
        return rgb;
    }
    // Ground of towns and works thins out to grass at the outside.
    var inside = 1.0;
    for (var k = 0u; k < 4u; k++) {
        if ((land >> (6u+2u*k)) & 1u) == 1u {
            inside = min(inside,smoothstep(0.02,0.30,border[k]+wear*0.5));
        }
    }
    if kind == 3u {
        let earth = vec3<f32>(0.53,0.45,0.34)*(1.0+wear*0.7)*mix(vec3<f32>(1.0),photo,0.5);
        return mix(base,earth,inside*clamp(0.74+wear*1.5,0.0,0.92));
    }
    let trodden = vec3<f32>(0.47,0.44,0.29)*(1.0+wear*0.6)*mix(vec3<f32>(1.0),photo,0.6);
    var rgb = mix(base,trodden,inside*clamp(0.50+wear*2.4,0.05,0.9));
    // Street arms from the middle of the tile to every neighbouring town tile.
    let c = uv-vec2<f32>(0.5);
    var d = length(c);
    if (land & 4u) != 0u  { d = min(d,length(vec2<f32>(c.x,max(c.y,0.0)))); }
    if (land & 8u) != 0u  { d = min(d,length(vec2<f32>(min(c.x,0.0),c.y))); }
    if (land & 16u) != 0u { d = min(d,length(vec2<f32>(c.x,min(c.y,0.0)))); }
    if (land & 32u) != 0u { d = min(d,length(vec2<f32>(max(c.x,0.0),c.y))); }
    let s = world*22.0;
    let stone = fract(s+vec2<f32>(0.5*floor(fract(s.y*0.5)*2.0),0.0))-vec2<f32>(0.5);
    let cobble = 1.0-0.30*close*smoothstep(0.30,0.50,max(abs(stone.x),abs(stone.y)));
    let paving = vec3<f32>(0.50,0.46,0.41)*cobble*(1.0+n1*0.9);
    let kerb = vec3<f32>(0.66,0.62,0.55);
    rgb = mix(kerb,rgb,smoothstep(0.094-aa,0.094+aa,d));
    return mix(paving,rgb,smoothstep(0.078-aa,0.078+aa,d));
}

@fragment
fn fs_main(in: VsOut) -> @location(0) vec4<f32> {
    // Explicit gradients let most tiles skip two unused anisotropic samples.
    let dx = dpdx(in.uv);
    let dy = dpdy(in.uv);
    let world = in.world;
    let footprint = max(fwidth(world), vec2<f32>(0.00001));
    let edge = min(world, u.map_size - world) / footprint;
    let footprint_scale = 1.22;
    // Incommensurate rotated scales, with a much larger mottled mixing field.
    let p = world * 0.214;
    let q = vec2<f32>(dot(world, vec2<f32>(0.081,0.062)),dot(world,vec2<f32>(-0.062,0.081))) + vec2<f32>(0.31,0.72);
    let a = textureSample(photos, photo_samp, p, 0).rgb;
    let b = textureSample(photos, photo_samp, q, 1).rgb;
    let stone = textureSample(photos, photo_samp, p, 2).rgb;
    let sand = textureSample(photos, photo_samp, q, 3).rgb;
    let fleck = (a.g+b.g-1.0)*0.43;
    // Blades and grains for the closest zoom, where the photographs run out of detail.
    let fine = textureSample(photos, photo_samp, world.yx*1.37+vec2<f32>(0.37,0.11), 0).g-0.50;
    let closeup = 1.0+fine*0.75*smoothstep(1.1,2.6,u.sprite_scale);
    let weight = smoothstep(vec3<f32>(0.04),vec3<f32>(0.96),in.material.xyz+vec3<f32>(fleck));
    let weave = 0.5+0.29*sin(world.x*0.49+world.y*0.17)+0.17*cos(world.y*0.74);
    let grass_photo = mix(a,b,weave) / vec3<f32>(0.46,0.50,0.26);
    let dry = mix(sand / vec3<f32>(0.79,0.66,0.51), grass_photo,0.17);
    let rock = stone / vec3<f32>(0.42,0.394,0.34);
    let detail = mix(mix(grass_photo,dry,weight.x),rock,max(weight.y,weight.z*0.72));
    let altitude = dot(detail,vec3<f32>(0.24,0.64,0.12));
    let relief = clamp((dpdy(altitude)-dpdx(altitude)) * (0.62+0.60*weight.y),-0.42,0.42);
    let photo = clamp(mix(vec3<f32>(altitude),detail,0.36),vec3<f32>(0.45),vec3<f32>(1.65));
    var rgb = vec3<f32>(0.05, 0.1, 0.2);
    var surface = vec3<f32>(0);
    var wet = 0.0;
    if in.layers.y != NO_LAYER {
        let layer = clamp_layer(in.layers.y + u.water_frame * 4u, textureNumLayers(ocean_tex));
        let ocean = textureSampleGrad(ocean_tex, samp, in.uv, layer, dx, dy).rgb;
        surface = lake(world,in.material.w,(ocean.g-0.40)*5.0,false);
        wet = 1.0;
    }
    if in.layers.x != NO_LAYER {
        let turns = in.layers.w;
        let ground = textureSampleGrad(ground_tex, samp, rotate_uv(in.uv, turns),
            clamp_layer(in.layers.x, textureNumLayers(ground_tex)),
            rotate_vec(dx, turns), rotate_vec(dy, turns));
        // Up close the original picture only gives the colour of the land; its enlarged pixels
        // would show as speckles, so the photographs supply the grain.
        let calm = textureSampleLevel(ground_tex, samp, rotate_uv(in.uv, turns),
            clamp_layer(in.layers.x, textureNumLayers(ground_tex)), 4.0);
        let plain = mix(ground.rgb,calm.rgb,0.82*smoothstep(0.35,1.0,u.sprite_scale)*step(0.99,ground.a)*step(0.99,calm.a));
        let photographic = mix(plain,plain*photo,0.72);
        rgb = photographic * (1.0+relief*0.38) + (1.0 - ground.a) * rgb;
        if (in.land & 3u) != 0u {
            rgb = land_use(in.land,in.uv,world,rgb,photo) * (1.0+relief*0.22);
        }
        rgb *= closeup;
    }
    for (var k = 3; k >= 0; k = k - 1) {
        let code = in.overlays[k];
        if code == 0xffffffffu { continue; }
        // Stay just inside the picture: its faded rim would draw a seam between tiles.
        let inner = vec2<f32>(0.5)+(in.uv-vec2<f32>(0.5))*0.98;
        var o = overlay_sample(code, inner, dx * footprint_scale, dy * footprint_scale);
        if (code >> 14u) == 0u {
            let calm = textureSampleLevel(ground_tex, samp, rotate_uv(inner, (code >> 12u) & 3u),
                clamp_layer(code & 0xfffu, textureNumLayers(ground_tex)), 4.0);
            let even = calm.rgb/max(calm.a,0.02)*o.a;
            let plain = mix(o.rgb,even,0.82*smoothstep(0.35,1.0,u.sprite_scale)*smoothstep(0.05,0.25,calm.a));
            o = vec4<f32>(mix(plain,plain*photo,0.72)*closeup,o.a);
        }
        wet *= 1.0-o.a;
        if (code >> 14u) == 1u {
            // Preserve the brown river banks and use the same material for the blue channel.
            let channel = smoothstep(-0.02,0.075,o.b-o.r) * o.a;
            surface = lake(world,0.70,(o.b-0.35)*3.0,true);
            wet += channel;
        }
        if (code >> 14u) == 3u {
            // The shallows are the same water as the sea, only lighter.
            let shallow = smoothstep(0.02,0.16,o.b-o.r) * o.a;
            let shoal = mix(surface,lake(world,0.55,(o.b-0.60)*0.9,false),select(1.0,0.72,wet > 0.05));
            surface = mix(surface,shoal,shallow/max(wet+shallow,0.001));
            wet += shallow;
        }
        rgb = o.rgb + (1.0 - o.a) * rgb;
    }
    if in.layers.w > 3u {
        // The middle of a straight piece covers the missing wedges on either
        // side of a diagonal. Keep its axis and rail spacing in tile space.
        let corner = vec2<u32>(step(vec2<f32>(0.5), in.uv));
        let shift = 2u + 7u * (corner.x + corner.y * 2u);
        let join_layer = (in.layers.w >> shift) & 127u;
        if join_layer != 0u {
            let uv = in.uv - vec2<f32>(corner) + vec2<f32>(0.5);
            let rail = track_sample(join_layer, uv, dx, dy);
            wet *= 1.0-rail.a;
            rgb = rail.rgb + (1.0 - rail.a) * rgb;
        }
    }
    if in.layers.z != NO_LAYER {
        let track = track_sample(in.layers.z, in.uv, dx, dy);
        wet *= 1.0-track.a;
        rgb = track.rgb + (1.0 - track.a) * rgb;
    }

    // The light comes from screen upper right in every view. Project the
    // horizontal normal through the camera basis without its vertical component.
    let normal = normalize(in.normal);
    let horiz = vec4<f32>(normal.x,0.0,normal.z,0.0);
    let view_n = (u.view_proj*horiz).xy * u.viewport / (181.0193*u.sprite_scale);
    let incidence = dot(view_n,vec2<f32>(0.84,1.02)) + (normal.y-1.0)*0.62;
    let t = f32(u.anim) * 0.0016;
    let cloud = sin(dot(world,vec2<f32>(0.23,0.094))+t) + 0.62*cos(dot(world,vec2<f32>(-0.16,0.31))+t*1.6)
              + 0.27*sin(dot(world,vec2<f32>(0.51,0.37))-t*0.7);
    let sun = smoothstep(-1.22,0.38,cloud) * 0.61 + 0.39;
    let direct = clamp(0.96+1.65*incidence,0.03,1.62)*sun;
    let light = vec3<f32>(0.17,0.255,0.38) + vec3<f32>(1.14,0.95,0.67)*direct;
    // Dry grass is straw and heath, not lemon.
    let lemon = smoothstep(0.16,0.42,min(rgb.r,rgb.g)-rgb.b)*smoothstep(-0.10,0.02,rgb.r-rgb.g)
                *select(1.0,0.0,(in.land & 3u) == 1u)*(1.0-wet);
    rgb = mix(rgb,vec3<f32>(dot(rgb,vec3<f32>(0.3,0.6,0.1)))*vec3<f32>(0.90,0.84,0.50),lemon*0.72);
    let grass = smoothstep(0.08,0.32,rgb.g-rgb.b)*smoothstep(-0.04,0.06,rgb.g-rgb.r);
    let pigment = mix(rgb,vec3<f32>(dot(rgb,vec3<f32>(0.21,0.72,0.07))),0.095*grass)
                 * mix(vec3<f32>(1),vec3<f32>(0.60,0.72,0.82),grass*select(1.0,0.25,(in.land & 3u) == 1u));
    let lit = mix(srgb_to_linear(pigment)*light,surface*(0.66+0.42*sun),wet);
    let haze = (1.0-smoothstep(0.12,1.0,u.sprite_scale))*0.071*pow(max(1.0-in.clip.y/u.viewport.y,0.0),2.0);
    let color = mix(lit,vec3<f32>(0.78,0.72,0.59),haze);
    return vec4<f32>(mix(vec3<f32>(0.02,0.03,0.05),color,smoothstep(0.0,1.05,min(edge.x,edge.y))),1.0);
}
