//! The small picture of a building in its information box: the building on a patch of grass.

use crate::assets::{GameAssets, LoadedBank, RgbaImage};
use crate::scene::{BankKind, BankSpec, building_stem};

const GRASS: &[u8] = include_bytes!("../../../assets/ground/grass-a.png");

/// `src` in `w` x `h` pixels, every new pixel the average of the ones it covers.
fn shrink(src: &RgbaImage, w: usize, h: usize) -> RgbaImage {
    let mut rgba = Vec::with_capacity(w * h * 4);
    let span = |i: usize, n: usize, of: usize| {
        let a = i * of / n;
        a..((i + 1) * of / n).clamp(a + 1, of.max(a + 1))
    };
    for y in 0..h {
        for x in 0..w {
            let (mut c, mut a, mut n) = ([0u32; 3], 0u32, 0u32);
            for sy in span(y, h, src.height) {
                for sx in span(x, w, src.width) {
                    let i = (sy * src.width + sx) * 4;
                    let pa = u32::from(src.rgba[i + 3]);
                    for (k, c) in c.iter_mut().enumerate() {
                        *c += u32::from(src.rgba[i + k]) * pa;
                    }
                    a += pa;
                    n += 1;
                }
            }
            for c in c {
                rgba.push((c / a.max(1)) as u8);
            }
            rgba.push((a / n) as u8);
        }
    }
    RgbaImage {
        width: w,
        height: h,
        x: 0,
        y: 0,
        rgba,
    }
}

/// The smallest rectangle `(x, y, w, h)` that holds everything visible.
fn bounds(img: &RgbaImage) -> Option<(usize, usize, usize, usize)> {
    let (mut x0, mut y0, mut x1, mut y1) = (img.width, img.height, 0, 0);
    for (i, p) in img.rgba.as_chunks::<4>().0.iter().enumerate() {
        if p[3] > 40 {
            let (x, y) = (i % img.width, i / img.width);
            x0 = x0.min(x);
            y0 = y0.min(y);
            x1 = x1.max(x + 1);
            y1 = y1.max(y + 1);
        }
    }
    (x1 > x0).then(|| (x0, y0, x1 - x0, y1 - y0))
}

fn cut(img: &RgbaImage, (x, y, w, h): (usize, usize, usize, usize)) -> RgbaImage {
    let mut rgba = Vec::with_capacity(w * h * 4);
    for row in y..y + h {
        let at = (row * img.width + x) * 4;
        rgba.extend_from_slice(&img.rgba[at..at + w * 4]);
    }
    RgbaImage {
        width: w,
        height: h,
        x: 0,
        y: 0,
        rgba,
    }
}

/// The picture of building shape `shape` (byte 6 of its record), `w` x `h` opaque RGBA pixels.
/// With `enhanced` off the original's sprite is used. `None` for stations and unknown shapes.
pub fn building(
    assets: &GameAssets,
    shape: usize,
    enhanced: bool,
    w: usize,
    h: usize,
) -> Option<Vec<u8>> {
    let stem = building_stem(shape)?;
    let own = enhanced
        .then(|| crate::replacements::load(stem, 0).next())
        .flatten()
        .map(|r| r.image);
    let house = own.or_else(|| {
        let spec = BankSpec {
            kind: BankKind::Building,
            stem: stem.to_string(),
            shade: 0,
        };
        spec.file_names(0)
            .iter()
            .find_map(|n| LoadedBank::open(assets, n)?.image(0, 0, 0, 0))
    })?;
    let house = cut(&house, bounds(&house)?);
    let k = (w as f32 * 0.86 / house.width as f32).min(h as f32 * 0.9 / house.height as f32);
    let (hw, hh) = (
        ((house.width as f32 * k) as usize).max(1),
        ((house.height as f32 * k) as usize).max(1),
    );
    let house = shrink(&house, hw, hh);
    let grass = crate::textures::decode_png(GRASS)?;
    let grass = shrink(&grass, grass.width / 2, grass.height / 2);
    let mut out = Vec::with_capacity(w * h * 4);
    let (ox, oy) = ((w - hw) / 2, (h - hh) / 2);
    for y in 0..h {
        for x in 0..w {
            let g = (y % grass.height * grass.width + x % grass.width) * 4;
            let mut p = [grass.rgba[g], grass.rgba[g + 1], grass.rgba[g + 2]];
            if (ox..ox + hw).contains(&x) && (oy..oy + hh).contains(&y) {
                let i = ((y - oy) * hw + x - ox) * 4;
                let a = u32::from(house.rgba[i + 3]);
                for (k, p) in p.iter_mut().enumerate() {
                    *p = ((u32::from(house.rgba[i + k]) * a + u32::from(*p) * (255 - a)) / 255)
                        as u8;
                }
            }
            out.extend_from_slice(&p);
            out.push(255);
        }
    }
    Some(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_picture_shrinks_to_its_average_and_is_cut_to_what_shows() {
        let mut img = RgbaImage {
            width: 4,
            height: 4,
            x: 0,
            y: 0,
            rgba: vec![0; 64],
        };
        for (x, y) in [(1, 2), (2, 2)] {
            let i = (y * 4 + x) * 4;
            img.rgba[i..i + 4].copy_from_slice(&[200, 100, 50, 255]);
        }
        assert_eq!(bounds(&img), Some((1, 2, 2, 1)));
        let small = shrink(&cut(&img, (1, 2, 2, 1)), 1, 1);
        assert_eq!(small.rgba, [200, 100, 50, 255]);
        // Transparent pixels thin the result without darkening it.
        assert_eq!(shrink(&img, 1, 1).rgba, [200, 100, 50, 31]);
    }
}
