//! CPU-side terrain mesh built from the corner elevation grid.
//!
//! World space: `x` east (tile columns), `z` south (tile rows), `y` up. One tile is one world unit
//! wide. Every tile gets its own four vertices so it can carry its own texture layers, while the
//! lighting normals are smooth (central differences of the corner grid).

use rt2_formats::map::Map;

use crate::ground_map::{TRACK_RECORDS, track_record};
use crate::textures::TRACK_DOUBLE_BASE;

/// Screen pixels per world unit along the screen x axis at the original's maximum zoom: a tile is
/// a 128x64 diamond, so one tile edge spans `64 * sqrt(2)` px horizontally
/// (`docs/formats/sprite-catalog.md` section 2.1).
pub const NATIVE_ZOOM: f32 = 64.0 * std::f32::consts::SQRT_2;

/// World units of height per elevation unit: the original draws 2 px per elevation unit at native
/// zoom (`tela_y = 32 (X + Y) - 2 elevation`, section 2.1). In the 30 degree camera a world unit
/// of height covers `cos(30 deg) * NATIVE_ZOOM` px, hence the division.
pub fn height_scale() -> f32 {
    2.0 / (NATIVE_ZOOM * (30.0f32).to_radians().cos())
}

/// Marks "no layer" in the per-vertex layer fields.
pub const NO_LAYER: u32 = u32::MAX;

#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, bytemuck::Pod, bytemuck::Zeroable)]
pub struct Vertex {
    pub position: [f32; 3],
    pub normal: [f32; 3],
    /// Texture coordinate over the tile, `(0, 0)` at the tile's north corner `(x, y)`, `u` along
    /// `+x` and `v` along `+y` (the 64x64 texture is mapped onto the diamond as-is).
    pub uv: [f32; 2],
    /// `[ground layer, ocean layer, track layer, quarter turns]`; a layer is [`NO_LAYER`] when the
    /// tile has none of that kind. Above the two turn bits are four 7-bit track
    /// layers for the adjoining diagonal corners (NW, NE, SW, SE; zero = none).
    pub layers: [u32; 4],
    /// Up to four overlay codes (`ground_map::overlay_code`), first = on top; [`NO_LAYER`] = none.
    pub overlays: [u32; 4],
    pub material: [u8; 4],
    /// Fields, streets and yards (`land.rs`), the same on all four corners.
    pub land: u32,
}

/// What a tile is drawn with (decided by the scene builder, the mesh only carries it).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct TileLook {
    pub class: u8,
    /// Layer in the ground stack, `None` for open water.
    pub ground: Option<u16>,
    /// Layer in the ocean stack (variant 0..4); the shader adds the animation frame.
    pub water: Option<u16>,
    /// Layer in the track stack.
    pub track: Option<u16>,
    /// Quarter turns applied to the ground texture.
    pub turns: u8,
    /// Overlay codes drawn over the ground (`ground_map::overlay_code`), first = on top.
    pub overlays: [u32; 4],
}

#[derive(Debug, Clone)]
pub struct TerrainMesh {
    pub vertices: Vec<Vertex>,
    pub indices: Vec<u32>,
    /// Map size in tiles.
    pub width: usize,
    pub height: usize,
    /// Absolute height bound, including underwater vertices.
    height_bound: f32,
    /// Highest vertex, in world units (for camera framing).
    pub max_y: f32,
}

/// Sea level of the map: the median elevation of the corners of water tiles (`water`: one flag per
/// tile, row-major) (the original has no
/// single known field for it; it varies per map, e.g. 0 for Britain and ~41 for the B&O).
pub fn sea_level(map: &Map, water: &[bool]) -> f32 {
    let mut levels: Vec<i16> = Vec::new();
    for y in 0..map.height {
        for x in 0..map.width {
            if water[y * map.width + x] {
                levels.push(map.corner(x, y));
            }
        }
    }
    if levels.is_empty() {
        return map.elevation.iter().copied().min().unwrap_or(0) as f32;
    }
    levels.sort_unstable();
    levels[levels.len() / 2] as f32
}

/// Elevation of the surface at tile-local coordinates `(fx, fy)` in `0..=1` (bilinear over the four
/// corners; the mesh splits tiles in triangles, this is the close planar approximation).
pub fn surface_elevation(map: &Map, tx: usize, ty: usize, fx: f32, fy: f32) -> f32 {
    let c = |dx: usize, dy: usize| map.corner(tx + dx, ty + dy) as f32;
    let top = c(0, 0) * (1.0 - fx) + c(1, 0) * fx;
    let bottom = c(0, 1) * (1.0 - fx) + c(1, 1) * fx;
    top * (1.0 - fy) + bottom * fy
}

impl TerrainMesh {
    /// Keep a single contiguous draw, skipping rows wholly outside the orthographic
    /// frustum. Ground Y is foreshortened by 1/2, and height moves the projection
    /// by at most sqrt(3) ground units per unit. Add one row for roundoff.
    pub(crate) fn visible_indices(
        &self,
        camera: &crate::Camera,
        size: (u32, u32),
    ) -> std::ops::Range<u32> {
        let half_width = 0.5 * size.0 as f32 / camera.zoom;
        let half_depth = size.1 as f32 / camera.zoom + 3.0_f32.sqrt() * self.height_bound;
        let span =
            half_width * camera.right().y.abs() + half_depth * camera.forward().y.abs() + 1.0;
        let index = |z: f32| ((z as usize).min(self.height) * self.width * 6) as u32;
        index((camera.target.y - span).floor())..index((camera.target.y + span).ceil())
    }

    /// `looks` has one entry per tile, row-major. `scale` is the world height per elevation unit
    /// (normally [`height_scale`]).
    pub fn build(map: &Map, scale: f32, looks: &[TileLook]) -> TerrainMesh {
        let (w, h) = (map.width, map.height);
        assert_eq!(looks.len(), w * h, "one look per tile");
        let world_y = |x: usize, y: usize| map.corner(x, y) as f32 * scale;

        // Smooth normal at corner (x, y) from central differences.
        let normal = |x: usize, y: usize| -> [f32; 3] {
            let (x0, x1) = (x.saturating_sub(1), (x + 1).min(w));
            let (y0, y1) = (y.saturating_sub(1), (y + 1).min(h));
            let dx = (world_y(x1, y) - world_y(x0, y)) / (x1 - x0) as f32;
            let dz = (world_y(x, y1) - world_y(x, y0)) / (y1 - y0) as f32;
            let len = (dx * dx + 1.0 + dz * dz).sqrt();
            [-dx / len, 1.0 / len, -dz / len]
        };

        // Shared corner weights blend across tile boundaries. The last component
        // is the water fraction, used for shallow coastal colour.
        let mut materials = Vec::with_capacity((w + 1) * (h + 1));
        for y in 0..=h {
            for x in 0..=w {
                let mut weights = [0u16; 4];
                for ty in [y.saturating_sub(1), y.min(h.saturating_sub(1))] {
                    for tx in [x.saturating_sub(1), x.min(w.saturating_sub(1))] {
                        if let Some(tile) = looks.get(ty * w + tx) {
                            let channel = match tile.class {
                                0..=3 => 0,
                                12..=17 => 1,
                                8 => 2,
                                18 => 3,
                                _ => continue,
                            };
                            weights[channel] += 255;
                        }
                    }
                }
                materials.push(weights.map(|a| (a / 4) as u8));
            }
        }
        let layer = |l: Option<u16>| l.map_or(NO_LAYER, u32::from);
        let mut vertices = Vec::with_capacity(w * h * 4);
        let mut indices = Vec::with_capacity(w * h * 6);
        let mut max_y = 0.0f32;
        let mut height_bound = 0.0f32;
        for ty in 0..h {
            for tx in 0..w {
                let look = looks[ty * w + tx];
                let layers = [
                    layer(look.ground),
                    layer(look.water),
                    layer(look.track),
                    look.turns as u32 & 3,
                ];
                let corners = [(tx, ty), (tx + 1, ty), (tx, ty + 1), (tx + 1, ty + 1)];
                let uvs = [[0.0, 0.0], [1.0, 0.0], [0.0, 1.0], [1.0, 1.0]];
                let base = vertices.len() as u32;
                for (&(x, y), uv) in corners.iter().zip(uvs) {
                    let py = world_y(x, y);
                    max_y = max_y.max(py);
                    height_bound = height_bound.max(py.abs());
                    vertices.push(Vertex {
                        material: materials[y * (w + 1) + x],
                        position: [x as f32, py, y as f32],
                        normal: normal(x, y),
                        uv,
                        layers,
                        overlays: look.overlays,
                        land: 0,
                    });
                }
                indices.extend_from_slice(&[
                    base,
                    base + 2,
                    base + 1,
                    base + 1,
                    base + 2,
                    base + 3,
                ]);
            }
        }
        join_diagonals(w, h, looks, &mut vertices);
        TerrainMesh {
            vertices,
            indices,
            width: w,
            height: h,
            max_y,
            height_bound,
        }
    }
}

/// A diagonal joins its neighbour at a single point. The two sides of the
/// ballast actually lie on the two other tiles sharing that corner. Mark
/// those quadrants only for connected track, leaving the simulation untouched.
fn join_diagonals(width: usize, height: usize, looks: &[TileLook], vertices: &mut [Vertex]) {
    let mut masks = [0u8; TRACK_DOUBLE_BASE];
    for (mask, record) in TRACK_RECORDS {
        masks[record as usize] = mask;
    }
    let mask = |layer: u16| masks[layer as usize % TRACK_DOUBLE_BASE];
    let mut patch = |tile: usize, corner: u32, layer: u32| {
        for v in &mut vertices[tile * 4..tile * 4 + 4] {
            v.layers[3] |= layer << (2 + 7 * corner);
        }
    };
    for y in 0..height.saturating_sub(1) {
        for x in 0..width {
            let from = y * width + x;
            let Some(a) = looks[from].track else { continue };
            for (east, dir) in [(true, 3u8), (false, 5u8)] {
                if mask(a) & (1 << dir) == 0 || (east && x + 1 == width) || (!east && x == 0) {
                    continue;
                }
                let side = if east { from + 1 } else { from - 1 };
                let Some(b) = looks[side + width].track else {
                    continue;
                };
                let back = (dir + 4) & 7;
                if mask(b) & (1 << back) == 0 {
                    continue;
                }
                let Some(straight) = track_record((1 << dir) | (1 << back)) else {
                    continue;
                };
                let double = usize::from(a.min(b)) >= TRACK_DOUBLE_BASE;
                let layer = u32::from(straight) + if double { TRACK_DOUBLE_BASE as u32 } else { 0 };
                patch(side, if east { 2 } else { 3 }, layer);
                patch(from + width, if east { 1 } else { 0 }, layer);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use rt2_formats::map::Tile;

    fn flat_map(w: usize, h: usize, elev: i16) -> Map {
        let tile = Tile {
            var: 0,
            ground: 0x2d,
            flags2: 0,
            trees: 0,
            struct_id: 0,
            reserved5: 0,
            flags6: 0,
            track_id: 0,
            reserved8: 0,
            region: 1,
        };
        Map {
            version: rt2_formats::map::MAGIC,
            name: String::new(),
            title: String::new(),
            width: w,
            height: h,
            tiles: vec![tile; w * h],
            elevation: vec![elev; (w + 1) * (h + 1)],
        }
    }

    fn looks(n: usize) -> Vec<TileLook> {
        vec![
            TileLook {
                class: 5,
                ground: Some(5),
                water: None,
                track: None,
                turns: 1,
                overlays: [NO_LAYER; 4],
            };
            n
        ]
    }

    #[test]
    fn neighbouring_materials_agree_on_both_sides_of_a_seam() {
        let mut tiles = looks(2);
        tiles[0].class = 12;
        tiles[1].class = 18;
        let mesh = TerrainMesh::build(&flat_map(2, 1, 0), 1.0, &tiles);
        assert_eq!(mesh.vertices[1].material, [0, 127, 0, 127]);
        assert_eq!(mesh.vertices[1].material, mesh.vertices[4].material);
    }

    #[test]
    fn diagonal_rail_sides_only_cover_the_two_touching_corners() {
        let map = flat_map(2, 2, 0);
        let mut tiles = looks(4);
        tiles[0].track = track_record(8).map(u16::from);
        let open = TerrainMesh::build(&map, 1.0, &tiles);
        assert!(open.vertices.iter().all(|v| v.layers[3] == 1));
        tiles[3].track = track_record(128).map(u16::from);
        let joined = TerrainMesh::build(&map, 1.0, &tiles);
        assert_eq!(joined.vertices[4].layers[3], 1 | (30 << 16));
        assert_eq!(joined.vertices[8].layers[3], 1 | (30 << 9));
        let mut other = looks(4);
        other[1].track = Some(65 + 44);
        other[2].track = Some(65 + 9);
        let joined = TerrainMesh::build(&map, 1.0, &other);
        assert_eq!(joined.vertices[0].layers[3], 1 | (75 << 23));
        assert_eq!(joined.vertices[12].layers[3], 1 | (75 << 2));
    }

    #[test]
    fn visible_rows_include_high_and_low_ground_in_all_rotations() {
        for elevation in [-10, 10] {
            let mesh = TerrainMesh::build(&flat_map(64, 100, elevation), 0.5, &looks(6400));
            for rotation in 0..4 {
                let mut camera = crate::Camera::fit(64, 100, (800, 600));
                camera.zoom = 100.0;
                camera.rotation = rotation;
                let range = mesh.visible_indices(&camera, (800, 600));
                assert!(range.len() < mesh.indices.len() / 2);
                let projection = camera.view_proj((800, 600));
                for (tile, corners) in mesh.vertices.chunks_exact(4).enumerate() {
                    for v in corners {
                        let p = projection * glam::Vec3::from(v.position).extend(1.0);
                        if p.x.abs() <= 1.0 && p.y.abs() <= 1.0 {
                            assert!(range.contains(&(tile as u32 * 6)));
                        }
                    }
                }
            }
        }
    }

    #[test]
    fn two_pixels_per_elevation_unit_at_native_zoom() {
        // A world unit of height is cos(30 deg) * NATIVE_ZOOM px on screen.
        let px = height_scale() * (30.0f32).to_radians().cos() * NATIVE_ZOOM;
        assert!((px - 2.0).abs() < 1e-4);
        // The tile diamond is 128 px wide at native zoom: east and south edges each cover
        // cos(45 deg) * NATIVE_ZOOM = 64 px horizontally.
        let half = (45.0f32).to_radians().cos() * NATIVE_ZOOM;
        assert!((half - 64.0).abs() < 1e-3);
    }

    #[test]
    fn mesh_has_four_vertices_and_two_triangles_per_tile() {
        let mesh = TerrainMesh::build(&flat_map(4, 3, 10), 0.5, &looks(12));
        assert_eq!(mesh.vertices.len(), 48);
        assert_eq!(mesh.indices.len(), 72);
        assert!(
            mesh.indices
                .iter()
                .all(|&i| (i as usize) < mesh.vertices.len())
        );
        assert_eq!(mesh.max_y, 5.0);
        assert_eq!(mesh.vertices[0].layers, [5, NO_LAYER, NO_LAYER, 1]);
    }

    #[test]
    fn flat_terrain_has_up_normals() {
        let mesh = TerrainMesh::build(&flat_map(2, 2, 7), 1.0, &looks(4));
        for v in &mesh.vertices {
            assert_eq!(v.normal, [0.0, 1.0, 0.0]);
        }
    }

    #[test]
    fn slope_tilts_normals_away_from_the_rise() {
        let mut map = flat_map(2, 2, 0);
        for y in 0..3 {
            for x in 0..3 {
                map.elevation[y * 3 + x] = (x * 4) as i16; // rises towards +x
            }
        }
        let mesh = TerrainMesh::build(&map, 1.0, &looks(4));
        assert!(mesh.vertices.iter().all(|v| v.normal[0] < 0.0));
    }

    #[test]
    fn sea_level_is_median_of_water_corners() {
        let mut map = flat_map(2, 1, 5);
        map.elevation[0] = -1;
        assert_eq!(sea_level(&map, &[true, false]), -1.0);
    }

    #[test]
    fn surface_elevation_interpolates_the_corners() {
        let mut map = flat_map(1, 1, 0);
        map.elevation = vec![0, 10, 20, 30];
        assert_eq!(surface_elevation(&map, 0, 0, 0.0, 0.0), 0.0);
        assert_eq!(surface_elevation(&map, 0, 0, 1.0, 1.0), 30.0);
        assert_eq!(surface_elevation(&map, 0, 0, 0.5, 0.5), 15.0);
    }
}
