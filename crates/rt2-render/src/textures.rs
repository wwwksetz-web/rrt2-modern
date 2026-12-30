//! CPU-side texture stacks for the ground, ocean and track overlays: 64x64 layers with a full mip
//! chain, premultiplied alpha, gamma-encoded RGBA8 (the original blends in its encoded colour
//! space, so mips and blends are done in it as well and converted to linear only at the output).
//!
//! `docs/formats/sprite-catalog.md` section 2.2: `ground`, `tracks`, `trackd` and `groceana` are
//! atlases of 64x64 textures with their own mips; we regenerate the chain with a box filter so the
//! GPU can use ordinary mip sampling at every zoom.

use crate::assets::{GameAssets, LoadedBank, NATURAL_SHADE};

pub const TEXTURE_SIZE: u32 = 64;
pub const MIP_LEVELS: u32 = 7; // 64, 32, 16, 8, 4, 2, 1

/// Many equally sized layers, each with all its mip levels.
#[derive(Debug, Clone, Default)]
pub struct LayerStack {
    pub layers: Vec<[Vec<u8>; MIP_LEVELS as usize]>,
}

impl LayerStack {
    pub fn len(&self) -> usize {
        self.layers.len()
    }

    pub fn is_empty(&self) -> bool {
        self.layers.is_empty()
    }
}

/// Straight-alpha RGBA -> premultiplied.
pub fn premultiply(rgba: &mut [u8]) {
    for p in rgba.as_chunks_mut::<4>().0 {
        let a = p[3] as u32;
        for c in &mut p[..3] {
            *c = ((*c as u32 * a + 127) / 255) as u8;
        }
    }
}

/// 2x2 box filter of a premultiplied RGBA image (odd sizes clamp at the edge).
pub fn downsample(src: &[u8], w: usize, h: usize) -> (Vec<u8>, usize, usize) {
    let (nw, nh) = ((w / 2).max(1), (h / 2).max(1));
    let mut out = vec![0u8; nw * nh * 4];
    for y in 0..nh {
        for x in 0..nw {
            for c in 0..4 {
                let at =
                    |xx: usize, yy: usize| src[(yy.min(h - 1) * w + xx.min(w - 1)) * 4 + c] as u32;
                let sum = at(2 * x, 2 * y)
                    + at(2 * x + 1, 2 * y)
                    + at(2 * x, 2 * y + 1)
                    + at(2 * x + 1, 2 * y + 1);
                out[(y * nw + x) * 4 + c] = ((sum + 2) / 4) as u8;
            }
        }
    }
    (out, nw, nh)
}

/// Build the mip chain of a square premultiplied RGBA image of side [`TEXTURE_SIZE`].
pub fn mip_chain(base: Vec<u8>) -> [Vec<u8>; MIP_LEVELS as usize] {
    let mut levels: Vec<Vec<u8>> = vec![base];
    let mut side = TEXTURE_SIZE as usize;
    while levels.len() < MIP_LEVELS as usize {
        let (next, nw, _) = downsample(levels.last().unwrap(), side, side);
        side = nw;
        levels.push(next);
    }
    levels.try_into().expect("MIP_LEVELS levels")
}

/// Fills the few transparent pixels of a picture that is meant to be solid with the colour beside
/// them. Some pieces of `ground.imb` miss a pixel here and there, and record 106 a whole edge
/// column: a dark line on the map. Pictures with real openings stay as they are.
fn fill_holes(rgba: &mut [u8], side: usize) {
    let holes = |px: &[u8]| px.chunks_exact(4).filter(|p| p[3] == 0).count();
    while (1..=side * side / 50).contains(&holes(rgba)) {
        let from = rgba.to_vec();
        for y in 0..side {
            for x in 0..side {
                let i = (y * side + x) * 4;
                if from[i + 3] != 0 {
                    continue;
                }
                let beside = [
                    (x + 1 < side).then_some(i + 4),
                    (x > 0).then(|| i - 4),
                    (y + 1 < side).then_some(i + side * 4),
                    (y > 0).then(|| i - side * 4),
                ];
                if let Some(j) = beside.into_iter().flatten().find(|j| from[j + 3] != 0) {
                    rgba[i..i + 4].copy_from_slice(&from[j..j + 4]);
                }
            }
        }
    }
}

/// Load every record of a 64x64 texture bank as one layer (first group = full-size image). Records
/// that are missing or not 64x64 become fully transparent.
pub fn load_stack(assets: &GameAssets, bank: &str) -> LayerStack {
    let Some(b) = LoadedBank::open(assets, bank) else {
        return LayerStack::default();
    };
    let side = TEXTURE_SIZE as usize;
    let layers = (0..b.record_count())
        .map(|r| {
            let mut rgba = match b.image(r, 0, 0, NATURAL_SHADE) {
                Some(img) if img.width == side && img.height == side => img.rgba,
                _ => vec![0; side * side * 4],
            };
            if bank == "ground.imb" {
                fill_holes(&mut rgba, side);
            }
            premultiply(&mut rgba);
            mip_chain(rgba)
        })
        .collect();
    LayerStack { layers }
}

/// The texture stacks the terrain pass samples.
#[derive(Debug, Clone, Default)]
pub struct TerrainTextures {
    /// `ground.imb`, 221 records.
    pub ground: LayerStack,
    /// `groceana.imb` (animated ocean, 16 frames x 4 turns = 64 records).
    pub ocean: LayerStack,
    /// `tracks.imb` (65 records) followed by `trackd.imb` (69 records).
    pub track: LayerStack,
    /// `riveran.imb` (90 records = 5 animation frames x 18 pieces) followed by `road.imb` (15).
    pub extra: LayerStack,
    /// `grbeacha.imb` (256 records = 32 animation frames x 8 shore pieces).
    pub beach: LayerStack,
}

/// Layer of `trackd` record 0 inside [`TerrainTextures::track`]: the stack is single then double.
pub const TRACK_DOUBLE_BASE: usize = 65;
/// Records of `riveran.imb`; `road.imb` follows them in [`TerrainTextures::extra`].
pub const RIVER_RECORDS: usize = 90;
pub const ROAD_RECORDS: usize = 15;
pub const BEACH_RECORDS: usize = 256;

/// Pad a stack to `n` layers so the layers of the bank that follows keep a fixed base.
fn pad_stack(stack: &mut LayerStack, n: usize) {
    let empty = [(); MIP_LEVELS as usize].map(|_| vec![0u8; 4]);
    while stack.layers.len() < n {
        stack.layers.push(empty.clone());
    }
}

impl TerrainTextures {
    pub fn load(assets: &GameAssets) -> TerrainTextures {
        let mut track = load_stack(assets, "tracks.imb");
        // Keep the single/double split stable even if a bank is short.
        pad_stack(&mut track, TRACK_DOUBLE_BASE);
        track.layers.extend(load_stack(assets, "trackd.imb").layers);
        let mut extra = load_stack(assets, "riveran.imb");
        pad_stack(&mut extra, RIVER_RECORDS);
        extra.layers.extend(load_stack(assets, "road.imb").layers);
        TerrainTextures {
            ground: load_stack(assets, "ground.imb"),
            ocean: load_stack(assets, "groceana.imb"),
            track,
            extra,
            beach: load_stack(assets, "grbeacha.imb"),
        }
    }
}

/// Decode embedded art into straight RGBA. Keyed and greyscale PNGs are also valid.
pub(crate) fn decode_png(bytes: &[u8]) -> Option<crate::assets::RgbaImage> {
    let mut decoder = png::Decoder::new(std::io::Cursor::new(bytes));
    decoder.set_transformations(png::Transformations::EXPAND | png::Transformations::STRIP_16);
    let mut reader = decoder.read_info().ok()?;
    if reader.info().width > 4096 || reader.info().height > 4096 {
        return None;
    }
    let mut buf = vec![0; reader.output_buffer_size()];
    let info = reader.next_frame(&mut buf).ok()?;
    let mut rgba = Vec::with_capacity(info.width as usize * info.height as usize * 4);
    for px in buf[..info.buffer_size()].chunks_exact(info.color_type.samples()) {
        rgba.extend_from_slice(&match px {
            [l] => [*l, *l, *l, 255],
            [l, a] => [*l, *l, *l, *a],
            [r, g, b] => [*r, *g, *b, 255],
            [r, g, b, a] => [*r, *g, *b, *a],
            _ => return None,
        });
    }
    Some(crate::assets::RgbaImage {
        width: info.width as usize,
        height: info.height as usize,
        rgba,
        x: 0,
        y: 0,
    })
}

pub(crate) fn decode_webp(bytes: &[u8]) -> Option<crate::assets::RgbaImage> {
    let mut decoder = image_webp::WebPDecoder::new(std::io::Cursor::new(bytes)).ok()?;
    let (width, height) = decoder.dimensions();
    if width > 4096 || height > 4096 {
        return None;
    }
    let mut buf = vec![0; decoder.output_buffer_size()?];
    decoder.read_image(&mut buf).ok()?;
    let rgba = if decoder.has_alpha() {
        buf
    } else {
        buf.chunks_exact(3)
            .flat_map(|p| [p[0], p[1], p[2], 255])
            .collect()
    };
    Some(crate::assets::RgbaImage {
        width: width as usize,
        height: height as usize,
        rgba,
        x: 0,
        y: 0,
    })
}

/// Side of one picture in the sheet of painted track, and its columns and rows: the 50 shapes in the
/// order of [`crate::ground_map::TRACK_RECORDS`], single track first (`scripts/art/track`).
const RAIL_SIDE: usize = 320;
const RAIL_SHEET: (usize, usize) = (10, 10);

/// The painted track of enhanced graphics.
pub(crate) fn rails(device: &wgpu::Device, queue: &wgpu::Queue) -> wgpu::TextureView {
    use wgpu::util::DeviceExt;
    let mut sheet = decode_webp(include_bytes!("../../../assets/ground/track.webp"))
        .expect("the packaged track is valid");
    let (cols, rows) = RAIL_SHEET;
    assert_eq!(
        (sheet.width, sheet.height),
        (cols * RAIL_SIDE, rows * RAIL_SIDE)
    );
    premultiply(&mut sheet.rgba);
    // Down to 5 texels: the smallest size that halves evenly.
    let levels = 7;
    let mut pixels = Vec::with_capacity(cols * rows * RAIL_SIDE * RAIL_SIDE * 16 / 3);
    for n in 0..cols * rows {
        let (left, top) = (n % cols * RAIL_SIDE, n / cols * RAIL_SIDE);
        let mut mip = Vec::with_capacity(RAIL_SIDE * RAIL_SIDE * 4);
        for y in top..top + RAIL_SIDE {
            let at = (y * sheet.width + left) * 4;
            mip.extend_from_slice(&sheet.rgba[at..at + RAIL_SIDE * 4]);
        }
        let mut side = RAIL_SIDE;
        for level in 0..levels {
            pixels.extend_from_slice(&mip);
            if level + 1 < levels {
                (mip, side, _) = downsample(&mip, side, side);
            }
        }
    }
    device
        .create_texture_with_data(
            queue,
            &wgpu::TextureDescriptor {
                label: Some("painted track"),
                size: wgpu::Extent3d {
                    width: RAIL_SIDE as u32,
                    height: RAIL_SIDE as u32,
                    depth_or_array_layers: (cols * rows) as u32,
                },
                mip_level_count: levels,
                sample_count: 1,
                dimension: wgpu::TextureDimension::D2,
                format: wgpu::TextureFormat::Rgba8Unorm,
                usage: wgpu::TextureUsages::TEXTURE_BINDING,
                view_formats: &[],
            },
            wgpu::util::TextureDataOrder::LayerMajor,
            &pixels,
        )
        .create_view(&wgpu::TextureViewDescriptor {
            dimension: Some(wgpu::TextureViewDimension::D2Array),
            ..Default::default()
        })
}

/// Four seamless photographic materials, downsampled once per device.
pub(crate) fn photos(device: &wgpu::Device, queue: &wgpu::Queue) -> wgpu::TextureView {
    use wgpu::util::DeviceExt;
    let data = [
        &include_bytes!("../../../assets/ground/grass-a.png")[..],
        &include_bytes!("../../../assets/ground/grass-b.png")[..],
        &include_bytes!("../../../assets/ground/rock.png")[..],
        &include_bytes!("../../../assets/ground/sand.png")[..],
    ];
    let mut pixels = Vec::with_capacity(5600000);
    for bytes in data {
        let photo = decode_png(bytes).expect("embedded ground PNG");
        assert_eq!((photo.width, photo.height), (512, 512));
        let mut mip = photo.rgba;
        let mut side = 512;
        loop {
            pixels.extend_from_slice(&mip);
            if side == 1 {
                break;
            }
            (mip, side, _) = downsample(&mip, side, side);
        }
    }
    device
        .create_texture_with_data(
            queue,
            &wgpu::TextureDescriptor {
                label: Some("ground photography"),
                size: wgpu::Extent3d {
                    width: 512,
                    height: 512,
                    depth_or_array_layers: 4,
                },
                mip_level_count: 10,
                sample_count: 1,
                dimension: wgpu::TextureDimension::D2,
                format: wgpu::TextureFormat::Rgba8Unorm,
                usage: wgpu::TextureUsages::TEXTURE_BINDING,
                view_formats: &[],
            },
            wgpu::util::TextureDataOrder::LayerMajor,
            &pixels,
        )
        .create_view(&Default::default())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_missing_edge_is_filled_but_an_opening_stays() {
        let side = 64;
        let mut edge = [10, 20, 30, 255].repeat(side * side);
        for y in 0..side {
            edge[y * side * 4..][..4].fill(0);
        }
        fill_holes(&mut edge, side);
        assert!(edge.chunks_exact(4).all(|p| p == [10, 20, 30, 255]));

        let mut open = [10, 20, 30, 255].repeat(side * side);
        open[..side * 4 * 10].fill(0);
        let before = open.clone();
        fill_holes(&mut open, side);
        assert_eq!(open, before);
    }

    /// The table in `terrain.wgsl` finds the painted picture of every track record.
    #[test]
    fn shader_knows_every_track_shape() {
        let source = include_str!("terrain.wgsl");
        let table = source.split("const RAILS = array<u32,65>(").nth(1).unwrap();
        let table: Vec<usize> = table
            .split(");")
            .next()
            .unwrap()
            .split(',')
            .filter_map(|n| n.trim().trim_end_matches('u').parse().ok())
            .collect();
        assert_eq!(table.len(), 65);
        for (picture, &(mask, record)) in crate::ground_map::TRACK_RECORDS.iter().enumerate() {
            assert_eq!(table[record as usize], picture, "mask {mask}");
        }
        assert_eq!(table.iter().filter(|&&n| n != 99).count(), 50);
    }

    #[test]
    fn premultiply_scales_colour_by_alpha() {
        let mut px = [200, 100, 50, 128, 10, 20, 30, 0];
        premultiply(&mut px);
        assert_eq!(px, [100, 50, 25, 128, 0, 0, 0, 0]);
    }

    #[test]
    fn downsample_averages_blocks() {
        let src: Vec<u8> = [
            0u8, 0, 0, 0, 100, 100, 100, 100, 0, 0, 0, 0, 100, 100, 100, 100,
        ]
        .to_vec();
        let (out, w, h) = downsample(&src, 2, 2);
        assert_eq!((w, h), (1, 1));
        assert_eq!(out, vec![50, 50, 50, 50]);
    }

    #[test]
    fn mip_chain_ends_at_one_texel() {
        let base = vec![255u8; (TEXTURE_SIZE * TEXTURE_SIZE * 4) as usize];
        let chain = mip_chain(base);
        assert_eq!(chain[0].len(), 64 * 64 * 4);
        assert_eq!(chain[6].len(), 4);
        assert_eq!(chain[6], vec![255; 4]);
    }
}
