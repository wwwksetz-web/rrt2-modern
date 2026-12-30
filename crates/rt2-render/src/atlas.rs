//! Sprite atlas with a one-off upscaling bake.
//!
//! The original sprites are 8-bit palette images drawn at a single scale (`sprite-catalog.md`
//! section 2.3). To look good at 2-4x on high-DPI screens every sprite is baked once, at load:
//!
//! 1. recoloured to RGBA with a binary alpha (palette index 0 is the key),
//! 2. enlarged 2x with a coverage-aware edge filter (classic uses Scale2x/EPX), rounding edges
//!    of flat colour areas without touching dithered shading,
//! 3. packed into one atlas with a transparent gutter, premultiplied, with a few mip levels.
//!
//! The GPU then samples it with a "sharp bilinear" filter (see `sprite.wgsl`): texels stay crisp
//! but transitions between them are exactly one screen pixel wide at any scale.

use crate::assets::RgbaImage;
use crate::textures::{downsample, premultiply};

/// Upscale factor of the bake.
pub const BAKE_SCALE: usize = 2;
/// Transparent border around each baked sprite, in baked texels (covers 2 mip levels).
pub const GUTTER: usize = 4;
pub const ATLAS_WIDTH: usize = 4096;
/// Used instead when the pictures do not fit in the normal width. Every GPU we support takes it.
pub const WIDE_ATLAS_WIDTH: usize = 8192;
pub const MAX_ATLAS_HEIGHT: usize = 8192;
pub const ATLAS_MIPS: usize = 4;

/// Scale2x (AdvMAME2x / EPX) on an RGBA image. All fully transparent pixels count as equal.
pub fn scale2x(src: &RgbaImage) -> RgbaImage {
    upscale(src, false)
}

// Decide each quadrant from the two neighbours meeting at that corner. Both
// must continue across the corner, but neither may continue across the pixel.
// This rejects checkerboards, isolated dots and thin orthogonal strokes.
fn corner(p: [u8; 4], a: [u8; 4], b: [u8; 4], opposite_a: [u8; 4], opposite_b: [u8; 4]) -> [u8; 4] {
    if a[3] != b[3] {
        return p;
    }
    if a[3] != p[3] {
        // Only reconstruct binary cutouts. Keep smoke and hand-painted translucency.
        if a[3].abs_diff(p[3]) != 255 || opposite_a[3] != p[3] || opposite_b[3] != p[3] {
            return p;
        }
        if p[3] == 255 {
            return [p[0], p[1], p[2], 128];
        }
        let avg = |i: usize| u8::midpoint(a[i], b[i]);
        return [avg(0), avg(1), avg(2), 128];
    }
    if p[3] != 255 || a == p || b == p {
        return p;
    }
    let distance =
        |x: [u8; 4], y: [u8; 4]| (0..3).map(|i| u16::from(x[i].abs_diff(y[i]))).sum::<u16>();
    let edge = distance(a, p).min(distance(b, p));
    if edge < 90
        || distance(a, b) > 30
        || distance(a, opposite_a) < edge / 2
        || distance(b, opposite_b) < edge / 2
    {
        return p;
    }
    let blend = |i: usize| u8::midpoint(p[i], u8::midpoint(a[i], b[i]));
    [blend(0), blend(1), blend(2), 255]
}

fn upscale(src: &RgbaImage, enhanced: bool) -> RgbaImage {
    let (w, h) = (src.width, src.height);
    let px = |x: isize, y: isize| -> [u8; 4] {
        if x < 0 || y < 0 || x >= w as isize || y >= h as isize {
            return [0; 4];
        }
        let i = (y as usize * w + x as usize) * 4;
        let p = [
            src.rgba[i],
            src.rgba[i + 1],
            src.rgba[i + 2],
            src.rgba[i + 3],
        ];
        if p[3] == 0 { [0; 4] } else { p }
    };
    let mut out = vec![0u8; w * h * 4 * 4];
    for y in 0..h as isize {
        for x in 0..w as isize {
            let p = px(x, y);
            let (a, b, c, d) = (px(x, y - 1), px(x + 1, y), px(x - 1, y), px(x, y + 1));
            let [e0, e1, e2, e3] = if enhanced {
                [
                    corner(p, c, a, b, d),
                    corner(p, a, b, d, c),
                    corner(p, d, c, a, b),
                    corner(p, b, d, c, a),
                ]
            } else {
                let e0 = if c == a && c != d && a != b { a } else { p };
                let e1 = if a == b && a != c && b != d { b } else { p };
                let e2 = if d == c && d != b && c != a { c } else { p };
                let e3 = if b == d && b != a && d != c { d } else { p };
                [e0, e1, e2, e3]
            };
            let ow = w * 2;
            let (ox, oy) = (x as usize * 2, y as usize * 2);
            for (dx, dy, e) in [(0, 0, e0), (1, 0, e1), (0, 1, e2), (1, 1, e3)] {
                let o = ((oy + dy) * ow + ox + dx) * 4;
                out[o..o + 4].copy_from_slice(&e);
            }
        }
    }
    RgbaImage {
        width: w * 2,
        height: h * 2,
        x: src.x,
        y: src.y,
        rgba: out,
    }
}

/// Where a sprite sits in the atlas and how it is placed relative to its anchor.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct AtlasEntry {
    /// `[u0, v0, u1, v1]` of the baked image (gutter excluded).
    pub uv: [f32; 4],
    /// Box relative to the anchor at native scale: `[x, y, w, h]` (y down, negative = above).
    pub rect: [f32; 4],
}

/// The packed atlas: premultiplied RGBA8, level 0 first.
pub struct Atlas {
    pub width: usize,
    pub height: usize,
    pub mips: Vec<Vec<u8>>,
    pub entries: Vec<Option<AtlasEntry>>,
}

impl Atlas {
    /// A picture that is a sheet of its own.
    pub(crate) fn whole(mut image: RgbaImage) -> Atlas {
        crate::textures::premultiply(&mut image.rgba);
        let (width, height) = (image.width, image.height);
        let mut mips = vec![image.rgba];
        let (mut w, mut h) = (width, height);
        while mips.len() < ATLAS_MIPS {
            let (next, nw, nh) = downsample(&mips[mips.len() - 1], w, h);
            mips.push(next);
            (w, h) = (nw, nh);
        }
        Atlas {
            width,
            height,
            mips,
            entries: Vec::new(),
        }
    }
}

/// Bake and pack `images` (index-stable: `entries[i]` is for `images[i]`; images that do not fit
/// or are empty get `None`).
pub fn bake_atlas(images: &[RgbaImage]) -> Atlas {
    bake_with_mode(images, true)
}

pub(crate) fn bake_with_mode(images: &[RgbaImage], enhanced: bool) -> Atlas {
    bake_with_art(images, enhanced, Vec::new())
}

/// Shelf packing in the given order: the place of each image (`None` when there is no room left)
/// and the height in use.
fn pack(
    images: &[RgbaImage],
    order: &[usize],
    width: usize,
) -> (Vec<Option<(usize, usize)>>, usize) {
    let mut placed = vec![None; images.len()];
    let (mut cx, mut cy, mut shelf_h) = (0usize, 0usize, 0usize);
    for &i in order {
        let (w, h) = (images[i].width + 2 * GUTTER, images[i].height + 2 * GUTTER);
        if w > width {
            continue;
        }
        if cx + w > width {
            cx = 0;
            cy += shelf_h;
            shelf_h = 0;
        }
        if cy + h > MAX_ATLAS_HEIGHT {
            continue;
        }
        placed[i] = Some((cx + GUTTER, cy + GUTTER));
        cx += w;
        shelf_h = shelf_h.max(h);
    }
    (placed, cy + shelf_h)
}

pub(crate) fn bake_with_art(images: &[RgbaImage], enhanced: bool, art: Vec<RgbaImage>) -> Atlas {
    // Keep the 2x footprint and deterministic packing, sharing the bake between
    // the caller and one worker. Tiny previews do not warrant a worker.
    let bake = |batch: &[RgbaImage]| {
        batch
            .iter()
            .map(|img| upscale(img, enhanced))
            .collect::<Vec<_>>()
    };
    let mut baked = if images.len() < 32 {
        bake(images)
    } else {
        std::thread::scope(|scope| {
            let (left, right) = images.split_at(images.len() / 2);
            let worker = scope.spawn(|| bake(left));
            let tail = bake(right);
            let mut result = worker.join().expect("sprite bake");
            result.extend(tail);
            result
        })
    };

    // Already high resolution. Pack these last so optional art can never
    // displace any of the original images.
    baked.extend(art);
    // Shelf packing, tallest first.
    let mut order: Vec<usize> = (0..baked.len()).collect();
    order.sort_by_key(|&i| (i >= images.len(), std::cmp::Reverse(baked[i].height), i));
    let mut width = ATLAS_WIDTH;
    let (mut placed, mut used_h) = pack(&baked, &order, width);
    if placed.contains(&None) {
        width = WIDE_ATLAS_WIDTH;
        (placed, used_h) = pack(&baked, &order, width);
    }
    let height = used_h
        .next_multiple_of(1 << ATLAS_MIPS)
        .max(1 << ATLAS_MIPS);

    let mut base = vec![0u8; width * height * 4];
    let mut entries = vec![None; baked.len()];
    for (i, img) in baked.into_iter().enumerate() {
        let Some((px, py)) = placed[i] else { continue };
        if img.width == 0 {
            continue;
        }
        let mut rgba = img.rgba;
        premultiply(&mut rgba);
        for row in 0..img.height {
            let dst = ((py + row) * width + px) * 4;
            base[dst..dst + img.width * 4]
                .copy_from_slice(&rgba[row * img.width * 4..(row + 1) * img.width * 4]);
        }
        let (fw, fh) = (width as f32, height as f32);
        entries[i] = Some(AtlasEntry {
            uv: [
                px as f32 / fw,
                py as f32 / fh,
                (px + img.width) as f32 / fw,
                (py + img.height) as f32 / fh,
            ],
            rect: images.get(i).map_or([0.0; 4], |src| {
                [
                    src.x as f32,
                    src.y as f32,
                    src.width as f32,
                    src.height as f32,
                ]
            }),
        });
    }

    let mut mips = vec![base];
    let (mut mw, mut mh) = (width, height);
    for _ in 1..ATLAS_MIPS {
        let (next, nw, nh) = downsample(mips.last().unwrap(), mw, mh);
        mips.push(next);
        (mw, mh) = (nw, nh);
    }
    Atlas {
        width,
        height,
        mips,
        entries,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn img(w: usize, h: usize, f: impl Fn(usize, usize) -> [u8; 4]) -> RgbaImage {
        let mut rgba = Vec::new();
        for y in 0..h {
            for x in 0..w {
                rgba.extend(f(x, y));
            }
        }
        RgbaImage {
            width: w,
            height: h,
            x: -1,
            y: -2,
            rgba,
        }
    }

    const R: [u8; 4] = [255, 0, 0, 255];
    const N: [u8; 4] = [0; 4];

    #[test]
    fn more_art_than_the_normal_width_holds_gets_a_wider_atlas() {
        let art = |n| {
            (0..n)
                .map(|_| img(1000, 1000, |_, _| [9, 9, 9, 255]))
                .collect()
        };
        let small = bake_with_art(&[], true, art(4));
        assert_eq!(small.width, ATLAS_WIDTH);
        let large = bake_with_art(&[], true, art(40));
        assert_eq!(large.width, WIDE_ATLAS_WIDTH);
        assert!(large.entries.iter().all(Option::is_some));
    }

    #[test]
    fn coverage_preserves_colour_and_dither() {
        let blue = [0, 0, 255, 255];
        assert_eq!(corner(R, N, N, R, R), [255, 0, 0, 128]);
        assert_eq!(corner(N, R, R, N, N), [255, 0, 0, 128]);
        assert_eq!(corner(R, blue, blue, blue, blue), R);
        assert_eq!(corner(R, N, N, N, N), R);
        assert_eq!(corner(R, blue, blue, R, R), [127, 0, 127, 255]);
    }

    #[test]
    fn scale2x_doubles_size_and_keeps_flat_areas() {
        let flat = img(3, 3, |_, _| R);
        let big = scale2x(&flat);
        assert_eq!((big.width, big.height), (6, 6));
        // The interior stays solid, only the outer transparent neighbours could round corners.
        let at = |x: usize, y: usize| &big.rgba[(y * 6 + x) * 4..][..4];
        assert_eq!(at(2, 2), R);
        assert_eq!(at(3, 3), R);
        assert_eq!((big.x, big.y), (-1, -2));
    }

    #[test]
    fn scale2x_rounds_a_diagonal_staircase() {
        // A solid lower-left triangle: the diagonal staircase gets half-steps.
        let tri = img(8, 4, |x, y| if x <= 2 * y + 1 { R } else { N });
        let big = scale2x(&tri);
        let solid = big
            .rgba
            .as_chunks::<4>()
            .0
            .iter()
            .filter(|p| p[3] == 255)
            .count();
        let nearest: usize = tri
            .rgba
            .as_chunks::<4>()
            .0
            .iter()
            .filter(|p| p[3] == 255)
            .count()
            * 4;
        assert!(solid != nearest, "solid = {solid}");
    }

    #[test]
    fn scale2x_leaves_isolated_pixels_alone() {
        // Checkerboard: the centre pixel's four neighbours are all equal, so nothing changes.
        let dots = img(3, 3, |x, y| {
            if (x + y) % 2 == 0 {
                R
            } else {
                [0, 255, 0, 255]
            }
        });
        let big = scale2x(&dots);
        for (x, y) in [(2, 2), (3, 2), (2, 3), (3, 3)] {
            assert_eq!(&big.rgba[(y * 6 + x) * 4..][..4], R);
        }
    }

    #[test]
    fn atlas_packs_without_overlap_and_maps_uvs_inside() {
        let imgs: Vec<RgbaImage> = (0..40)
            .map(|i| img(20 + i % 7, 30 + i % 5, |_, _| R))
            .collect();
        let atlas = bake_atlas(&imgs);
        assert_eq!(atlas.mips.len(), ATLAS_MIPS);
        assert_eq!(atlas.mips[0].len(), atlas.width * atlas.height * 4);
        let mut rects = Vec::new();
        for e in &atlas.entries {
            let e = e.expect("everything fits");
            assert!(e.uv[0] >= 0.0 && e.uv[2] <= 1.0 && e.uv[1] >= 0.0 && e.uv[3] <= 1.0);
            let (w, h) = (atlas.width as f32, atlas.height as f32);
            rects.push((e.uv[0] * w, e.uv[1] * h, e.uv[2] * w, e.uv[3] * h));
        }
        for (i, a) in rects.iter().enumerate() {
            for b in &rects[i + 1..] {
                let apart = a.2 + GUTTER as f32 <= b.0
                    || b.2 + GUTTER as f32 <= a.0
                    || a.3 + GUTTER as f32 <= b.1
                    || b.3 + GUTTER as f32 <= a.1;
                assert!(apart, "{a:?} overlaps {b:?}");
            }
        }
    }

    #[test]
    fn oversized_sprites_are_dropped_not_fatal() {
        let huge = img(ATLAS_WIDTH, 2, |_, _| R); // baked width 2 * 4096 > atlas
        let atlas = bake_atlas(&[huge]);
        assert!(atlas.entries[0].is_none());
    }
}
