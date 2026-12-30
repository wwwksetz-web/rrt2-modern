@group(0) @binding(0) var scene: texture_2d<f32>;
@group(0) @binding(1) var linear_sampler: sampler;
@group(0) @binding(2) var glow: texture_2d<f32>;

struct Screen {
    @builtin(position) clip: vec4<f32>,
    @location(0) uv: vec2<f32>,
}

@vertex fn screen(@builtin(vertex_index) i: u32) -> Screen {
    let uv = vec2<f32>(f32((i << 1u) & 2u), f32(i & 2u));
    return Screen(vec4<f32>(uv * vec2<f32>(2,-2) + vec2<f32>(-1,1), 0, 1), uv);
}

fn tap(uv: vec2<f32>) -> vec3<f32> {
    return textureSampleLevel(scene, linear_sampler, uv, 0).rgb;
}

@fragment fn extract(v: Screen) -> @location(0) vec4<f32> {
    let d = 1.0 / vec2<f32>(textureDimensions(scene));
    let c = 0.25 * (tap(v.uv+d) + tap(v.uv-d) + tap(v.uv+vec2<f32>(d.x,-d.y)) + tap(v.uv+vec2<f32>(-d.x,d.y)));
    return vec4<f32>(max(c-vec3<f32>(0.72),vec3<f32>(0)),1);
}

@fragment fn resolve(v: Screen) -> @location(0) vec4<f32> {
    let uv = v.uv;
    let d = 1.0 / vec2<f32>(textureDimensions(scene));
    let h = vec2<f32>(d.x,0);
    let w = vec2<f32>(0,d.y);
    let c = tap(uv);
    let low = 0.25 * (tap(uv+h)+tap(uv-h)+tap(uv+w)+tap(uv-w));
    let sharp = c + clamp((c-low)*0.32,vec3<f32>(-0.026),vec3<f32>(0.045));
    var bloom = vec3<f32>(0);
    for (var i = 0u; i < 4u; i++) {
        let o = vec2<f32>(f32(i & 1u),f32(i >> 1u))*2.0-1.0;
        bloom += textureSampleLevel(glow,linear_sampler,uv + o*d*3.4,0).rgb;
    }
    let x = max(sharp + bloom * 0.095, vec3<f32>(0));
    // Shoulder for glints, open blue shadows and warm paper whites.
    let film = x * (1.91*x + vec3<f32>(0.23)) / (x*(1.70*x + vec3<f32>(0.80)) + vec3<f32>(0.36));
    let grade = mix(vec3<f32>(0.97,0.99,1.05),vec3<f32>(1.055,1.012,0.958),smoothstep(0.02,0.58,film.g));
    let r = uv - vec2<f32>(0.5);
    let graded = film * grade;
    // Rich, not garish: strong colours gain less than muted ones.
    let luma = dot(graded,vec3<f32>(0.2126,0.7152,0.0722));
    let vivid = max(mix(vec3<f32>(luma),graded,1.08),vec3<f32>(0.0));
    return vec4<f32>(vivid * (1.0-0.26*dot(r,r)),1);
}
