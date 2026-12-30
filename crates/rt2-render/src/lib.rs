//! Rendering for the Railroad Tycoon II clone, on wgpu: textured terrain from the original's own
//! ground/track/ocean textures, sprites (trees, buildings, stations) with a baked upscale, and a
//! headless screenshot path. Pure presentation: there is no game logic in here.

pub mod assets;
pub mod atlas;
mod bridges;
pub mod camera;
pub mod ground_map;
mod land;
mod life;
pub use life::LifeClock;
pub mod live;
pub mod mesh;
pub mod portrait;
mod post;
pub mod renderer;
mod replacements;
pub use replacements::scene as station_scene;
pub mod scene;
mod settlement;
pub mod textures;
mod traffic;
mod vehicles;

pub use assets::{AssetError, GameAssets};
pub use camera::Camera;
pub use mesh::{NATIVE_ZOOM, TerrainMesh, Vertex, height_scale};
pub use renderer::{
    DEPTH_FORMAT, GhostStation, RenderError, Renderer, render_offscreen, write_png,
};
pub use scene::{Scene, SceneOptions, build_grid};

#[cfg(test)]
mod tests {
    /// Machines without a graphics card never compile the shaders otherwise.
    #[test]
    fn shaders_are_valid() {
        for (name, source) in [
            ("terrain", include_str!("terrain.wgsl")),
            ("sprite", include_str!("sprite.wgsl")),
            ("post", include_str!("post.wgsl")),
        ] {
            let module = naga::front::wgsl::parse_str(source)
                .unwrap_or_else(|e| panic!("{name}: {}", e.emit_to_string(source)));
            naga::valid::Validator::new(
                naga::valid::ValidationFlags::all(),
                naga::valid::Capabilities::all(),
            )
            .validate(&module)
            .unwrap_or_else(|e| panic!("{name}: {e:?}"));
        }
    }
}
