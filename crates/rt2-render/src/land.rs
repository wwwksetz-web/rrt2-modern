//! What the enhanced graphics draw on open ground: fields with hedges and lanes around the
//! farmland, streets and yards under the towns and worn earth around industries.
//!
//! Scenery only, not part of the original: nothing here is stored or read by the rules.

use rt2_formats::map::Map;

use crate::ground_map::tile_hash;
use crate::settlement::{Scenery, flat};

pub(crate) const FIELD: u32 = 1;
pub(crate) const TOWN: u32 = 2;
pub(crate) const YARD: u32 = 3;
pub(crate) const HEDGE: u32 = 1;
pub(crate) const LANE: u32 = 2;
/// Crops of ordinary fields. The shader also knows 7 orchard, 8 cotton and 9 sugar cane.
const CROPS: u32 = 7;
/// Neighbours in edge order north, east, south, west.
const SIDES: [(i32, i32); 4] = [(0, -1), (1, 0), (0, 1), (-1, 0)];
/// Side of the blocks that are cut into fields. Lanes run between them.
const BLOCK: i32 = 8;

/// A field tile planted with fruit trees or bushes.
pub(crate) fn orchard(land: u32) -> bool {
    land & 63 == FIELD | 7 << 2
}

/// What lies on side `k` of a field tile.
pub(crate) fn side(land: u32, k: usize) -> u32 {
    (land >> (6 + 2 * k)) & 3
}

/// The block and the field (north-west corner tile) that a tile belongs to.
pub(crate) fn parcel(x: i32, y: i32) -> ((i32, i32), (i32, i32)) {
    // Rows of blocks are shifted against each other, so that lanes do not form a grid.
    let by = y.div_euclid(BLOCK);
    let shift = (tile_hash(by as usize, 0, 0xF1E1) % BLOCK as u32) as i32;
    let bx = (x + shift).div_euclid(BLOCK);
    let (mut x0, mut y0, mut w, mut h) = (bx * BLOCK - shift, by * BLOCK, BLOCK, BLOCK);
    let mut salt = 0xF1E2;
    loop {
        let r = tile_hash((x0 + BLOCK) as usize, y0 as usize, salt);
        if w.max(h) < 4 || (w.max(h) == 4 && r % 3 == 0) {
            return ((bx, by), (x0, y0));
        }
        let long = w.max(h);
        let cut = 2 + ((r >> 8) % (long - 3) as u32) as i32;
        if w >= h {
            if x < x0 + cut {
                w = cut;
            } else {
                x0 += cut;
                w -= cut;
            }
        } else if y < y0 + cut {
            h = cut;
        } else {
            y0 += cut;
            h -= cut;
        }
        salt += 1;
    }
}

/// Smooth noise in `0..1` over `cell` tiles.
fn noise(x: i32, y: i32, cell: i32) -> f32 {
    let at =
        |cx: i32, cy: i32| (tile_hash(cx as usize, cy as usize, 0xF1F0) & 0xffff) as f32 / 65535.0;
    let (cx, cy) = (x.div_euclid(cell), y.div_euclid(cell));
    let ease = |v: i32| {
        let t = v.rem_euclid(cell) as f32 / cell as f32;
        t * t * (3.0 - 2.0 * t)
    };
    let (tx, ty) = (ease(x), ease(y));
    let top = at(cx, cy) * (1.0 - tx) + at(cx + 1, cy) * tx;
    let bottom = at(cx, cy + 1) * (1.0 - tx) + at(cx + 1, cy + 1) * tx;
    top * (1.0 - ty) + bottom * ty
}

/// One code per tile, row-major: bits 0-1 kind, 2-5 crop or street arms, 6-13 the four sides,
/// 14 row direction, 16-23 tone.
pub(crate) fn plan(map: &Map, scenery: &Scenery, ground: &[u8]) -> Vec<u32> {
    let (w, h) = (map.width as i32, map.height as i32);
    let index = |x: i32, y: i32| (x >= 0 && y >= 0 && x < w && y < h).then(|| (y * w + x) as usize);
    // Farmland thickens around the towns.
    let mut near = vec![0f32; map.tiles.len()];
    for &(cx, cy, reach) in &scenery.towns {
        let r = reach * 2 + 14;
        for y in cy - r..=cy + r {
            for x in cx - r..=cx + r {
                let Some(i) = index(x, y) else { continue };
                let d = (((x - cx).pow(2) + (y - cy).pow(2)) as f32).sqrt() / r as f32;
                near[i] = near[i].max(1.0 - d);
            }
        }
    }
    let mut kind = vec![0u32; map.tiles.len()];
    for y in 0..h {
        for x in 0..w {
            let i = (y * w + x) as usize;
            let t = map.tile(x as usize, y as usize);
            if t.track() != 0 || t.var & 1 != 0 || ground[i] == 18 {
                continue;
            }
            kind[i] = if scenery.streets[i] {
                TOWN
            } else if scenery.crops[i] != 0 {
                FIELD
            } else if scenery.yards[i] || scenery.cleared[i] {
                YARD
            } else if matches!(ground[i], 3..=6)
                && t.trees == 0
                && flat(map, x as usize, y as usize)
            {
                let (_, (px, py)) = parcel(x, y);
                let Some(p) = index(px.clamp(0, w - 1), py.clamp(0, h - 1)) else {
                    continue;
                };
                if noise(px, py, 23) + 0.75 * near[p] > 0.5 {
                    FIELD
                } else {
                    0
                }
            } else {
                0
            };
        }
    }
    let mut out = vec![0u32; map.tiles.len()];
    for y in 0..h {
        for x in 0..w {
            let i = (y * w + x) as usize;
            let mut code = kind[i];
            let next = |k: usize| index(x + SIDES[k].0, y + SIDES[k].1);
            if code == FIELD {
                let own = scenery.crops[i];
                let (block, field) = parcel(x, y);
                let r = tile_hash((field.0 + BLOCK) as usize, field.1 as usize, 0xF1E9);
                let crop = if own == 0 {
                    r % CROPS
                } else {
                    u32::from(own) - 1
                };
                code |= crop << 2 | ((r >> 9) & 1) << 14 | ((r >> 16) & 0xff) << 16;
                for (k, (dx, dy)) in SIDES.iter().enumerate() {
                    let other = parcel(x + dx, y + dy);
                    let open = next(k).is_some_and(|n| kind[n] == FIELD);
                    let same = scenery.crops.get(next(k).unwrap_or(usize::MAX)) == Some(&own);
                    let what = if open && same && (own != 0 || other.1 == field) {
                        0
                    } else if open && same && other.0 != block {
                        LANE
                    } else {
                        HEDGE
                    };
                    code |= what << (6 + 2 * k);
                }
            } else if code != 0 {
                // Streets run on into the neighbouring town tiles; ground fades at the outside.
                for k in 0..4 {
                    let other = next(k).map_or(0, |n| kind[n]);
                    if code & 3 == TOWN && other == TOWN {
                        code |= 1 << (2 + k);
                    }
                    if other != TOWN && other != YARD {
                        code |= 1 << (6 + 2 * k);
                    }
                }
                code |= (tile_hash(x as usize, y as usize, 0xF1EA) & 0xff) << 16;
            }
            out[i] = code;
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn fields_are_small_whole_rectangles() {
        let mut size = std::collections::HashMap::new();
        for y in 0..64 {
            for x in 0..64 {
                let (_, f) = parcel(x, y);
                assert!(f.0 <= x && f.1 <= y);
                let e = size.entry(f).or_insert((0, 0, 0));
                *e = (e.0.max(x - f.0 + 1), e.1.max(y - f.1 + 1), e.2 + 1);
            }
        }
        // Fields cut off by the edges of the sampled square may be incomplete.
        for (f, (w, h, n)) in size {
            assert!(w <= 5 && h <= 5, "{f:?} {w}x{h}");
            if f.0 >= 0 {
                assert_eq!(w * h, n, "{f:?}");
            }
        }
    }
}
