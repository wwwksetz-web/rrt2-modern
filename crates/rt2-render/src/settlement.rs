//! Decorative buildings that make places look as big as they are: streets of small houses around
//! every town, taller blocks in the middle of the large ones, and lone farms in the country.
//!
//! Pure scenery of the enhanced graphics, not part of the original. Nothing here is a map object:
//! it carries no cargo, blocks nothing and disappears where track or a real building is placed.

use rt2_formats::map::{Map, Save};

use crate::ground_map::tile_hash;

/// Decorative houses of a normal town by size class (Village to Megalopolis).
const HOMES: [usize; 5] = [14, 38, 90, 190, 360];
/// Real houses the original aims for in each size class (`0x53a464`, pass 0).
const NORMAL_HOUSES: [f32; 5] = [4.0, 7.0, 12.0, 17.0, 28.0];
/// How far the houses may reach from the centre, in tiles.
const REACH: [i32; 5] = [4, 6, 9, 13, 18];
/// Largest corner height difference of a tile that still gets houses.
const MAX_SLOPE: i32 = 8;
/// Draw size of the scenery next to the original sprites.
pub(crate) const HOME_SCALE: f32 = 0.5;
pub(crate) const BLOCK_SCALE: f32 = 0.6;

const HOUSES: [&str; 8] = [
    "housa", "housb", "housc", "housd", "house", "housf", "housg", "housh",
];

/// Town blocks for the middle of the larger places.
const BLOCKS: [&str; 6] = ["th1ab", "th2ca", "th3ab", "th4ba", "ret1b", "ret3a"];

/// One decorative building.
#[derive(Debug, Clone, Copy, PartialEq)]
pub(crate) struct Decor {
    pub stem: &'static str,
    /// Map position in tiles.
    pub x: f32,
    pub y: f32,
    pub scale: f32,
}

#[derive(Debug, Default)]
pub(crate) struct Scenery {
    pub buildings: Vec<Decor>,
    /// Tiles whose trees make room for houses, row-major.
    pub cleared: Vec<bool>,
    /// Tiles with town houses, and ground of real buildings; both row-major.
    pub streets: Vec<bool>,
    pub yards: Vec<bool>,
    /// Crop number plus one on the land of farm industries, else 0; row-major.
    pub crops: Vec<u8>,
    /// Centre and reach of every town.
    pub towns: Vec<(i32, i32, i32)>,
}

fn i16_at(d: &[u8], o: usize) -> i32 {
    d.get(o..o + 2)
        .map_or(0, |b| i32::from(i16::from_le_bytes([b[0], b[1]])))
}

/// What grows around a building type (`scene.rs` `BUILDING_NAMES`), as a crop of `land.rs`.
fn farm_crop(kind: u8) -> Option<u8> {
    Some(match kind {
        33..=36 => 1,           // grain
        48..=51 => 8,           // cotton
        62..=65 | 70..=77 => 7, // coffee, fruit, rubber
        79..=82 => 9,           // sugar
        _ => return None,
    })
}

/// Tiles that must stay as they are: water, track and the ground of real buildings.
/// Also marks the land of farm industries in `crops`.
fn blocked_tiles(map: &Map, save: &Save, water: &[bool], crops: &mut [u8]) -> Vec<bool> {
    let mut out = water.to_vec();
    for (i, t) in map.tiles.iter().enumerate() {
        out[i] |= t.track() != 0;
    }
    let mut block = |x: i32, y: i32, crop: Option<u8>| {
        if x >= 0 && y >= 0 && (x as usize) < map.width && (y as usize) < map.height {
            let i = y as usize * map.width + x as usize;
            out[i] = true;
            crops[i] = crop.map_or(0, |c| c + 1);
        }
    };
    for r in &save.objects.records {
        let d = &r.data;
        let (x, y) = (i16_at(d, 0x22), i16_at(d, 0x24));
        let crop = d.get(6).and_then(|k| farm_crop(*k));
        block(x, y, crop);
        // Footprint box (`map-gam.md` 5.3); an unset or odd one counts as the centre only.
        let (x0, y0, x1, y1) = (
            i16_at(d, 0x26),
            i16_at(d, 0x28),
            i16_at(d, 0x2a),
            i16_at(d, 0x2c),
        );
        if x1 - x0 <= 10 && y1 - y0 <= 10 && (x0..=x1).contains(&x) && (y0..=y1).contains(&y) {
            for by in y0..=y1 {
                for bx in x0..=x1 {
                    block(bx, by, crop);
                }
            }
        }
    }
    out
}

pub(crate) fn flat(map: &Map, x: usize, y: usize) -> bool {
    let c = [
        map.corner(x, y),
        map.corner(x + 1, y),
        map.corner(x, y + 1),
        map.corner(x + 1, y + 1),
    ]
    .map(|v| v as i32);
    c.iter().max().unwrap_or(&0) - c.iter().min().unwrap_or(&0) <= MAX_SLOPE
}

/// Whether track lies on this tile or one of the eight around it.
pub(crate) fn beside_track(map: &Map, x: usize, y: usize) -> bool {
    (y.saturating_sub(1)..=(y + 1).min(map.height - 1)).any(|ny| {
        (x.saturating_sub(1)..=(x + 1).min(map.width - 1)).any(|nx| map.tile(nx, ny).track() != 0)
    })
}

/// Plans the scenery of a map. `ground` is the terrain class of every tile (`terrain.rs`).
pub(crate) fn plan(map: &Map, save: &Save, water: &[bool], ground: &[u8]) -> Scenery {
    let mut crops = vec![0; map.tiles.len()];
    let blocked = blocked_tiles(map, save, water, &mut crops);
    let yards = blocked.iter().zip(water).map(|(b, w)| *b && !w).collect();
    let mut free: Vec<bool> = blocked.iter().map(|b| !b).collect();
    for y in 0..map.height {
        for x in 0..map.width {
            let i = y * map.width + x;
            // Beach, crop fields, mountain and water carry no houses.
            free[i] &=
                matches!(ground[i], 1..=8 | 13..=16) && flat(map, x, y) && !beside_track(map, x, y);
        }
    }
    let mut out = Scenery {
        buildings: Vec::new(),
        cleared: vec![false; map.tiles.len()],
        streets: vec![false; map.tiles.len()],
        yards,
        crops,
        towns: Vec::new(),
    };
    for r in save
        .places
        .ordered()
        .filter(|r| r.data.get(0x10) == Some(&0))
    {
        let d = &r.data;
        let class = usize::from(d.get(0x2c).copied().unwrap_or(0)).min(4);
        let houses = f32::from(d.get(0x48).copied().unwrap_or(0));
        town(
            (map.width, map.height),
            &mut free,
            &mut out,
            (i16_at(d, 4), i16_at(d, 6)),
            class,
            // Grows with the town; a place without a count yet looks normal for its class.
            if houses > 0.0 {
                (houses / NORMAL_HOUSES[class]).clamp(0.5, 2.0)
            } else {
                1.0
            },
        );
    }
    farms(map, &free, ground, &mut out);
    out
}

fn town(
    (width, height): (usize, usize),
    free: &mut [bool],
    out: &mut Scenery,
    (cx, cy): (i32, i32),
    class: usize,
    growth: f32,
) {
    let reach = (REACH[class] as f32 * growth.sqrt()).ceil() as i32;
    out.towns.push((cx, cy, reach));
    let mut tiles: Vec<(u32, usize, usize)> = Vec::new();
    for y in (cy - reach).max(0)..=(cy + reach).min(height as i32 - 1) {
        for x in (cx - reach).max(0)..=(cx + reach).min(width as i32 - 1) {
            let (ux, uy) = (x as usize, y as usize);
            let d2 = ((x - cx).pow(2) + (y - cy).pow(2)) as f32;
            if d2 > (reach * reach) as f32 || !free[uy * width + ux] {
                continue;
            }
            // Distance with a ragged edge, so that towns do not end in a circle.
            let ragged = 0.7 + 0.6 * (tile_hash(ux, uy, 0x70A1) & 0xff) as f32 / 255.0;
            tiles.push(((d2.sqrt() * ragged * 256.0) as u32, ux, uy));
        }
    }
    tiles.sort_unstable();
    let homes = (HOMES[class] as f32 * growth) as usize;
    let mut left = homes;
    for (_, x, y) in tiles {
        if left == 0 {
            break;
        }
        let i = y * width + x;
        free[i] = false;
        out.cleared[i] = true;
        out.streets[i] = true;
        let built = 1.0 - left as f32 / homes as f32;
        let h = tile_hash(x, y, 0x57EE);
        // Large towns have a dense middle of bigger houses; the edge has gardens.
        if class >= 2 && built < 0.12 * class as f32 {
            // One to a tile: two would stand in front of each other.
            let stem = BLOCKS[(h >> 8) as usize % BLOCKS.len()];
            out.buildings.push(Decor {
                stem,
                x: x as f32 + 0.5,
                y: y as f32 + 0.5,
                // The shops are broader than the terraces.
                scale: BLOCK_SCALE * if stem.starts_with("ret") { 0.8 } else { 1.0 },
            });
            left = left.saturating_sub(3);
            continue;
        }
        let gap = if built < 0.6 { 0 } else { 1 + (h & 1) };
        for slot in 0..4u32 {
            if left == 0 || (gap > 0 && (slot + (h >> 4)) % 4 < gap) {
                continue;
            }
            let s = tile_hash(x, y, 0x57EF + slot);
            // Two rows a side, a little irregular; the open middle reads as a street.
            let jitter = |v: u32| (v & 0xff) as f32 / 255.0 * 0.08 - 0.04;
            out.buildings.push(Decor {
                stem: HOUSES[(s >> 16) as usize % HOUSES.len()],
                x: x as f32 + if slot & 1 == 0 { 0.24 } else { 0.76 } + jitter(s),
                y: y as f32 + if slot & 2 == 0 { 0.24 } else { 0.76 } + jitter(s >> 8),
                scale: HOME_SCALE,
            });
            left -= 1;
        }
    }
}

/// Lone farms, now and then a hamlet, on open soil and grass.
fn farms(map: &Map, free: &[bool], ground: &[u8], out: &mut Scenery) {
    for y in 0..map.height {
        for x in 0..map.width {
            let i = y * map.width + x;
            let h = tile_hash(x, y, 0xFA23);
            if !free[i] || !matches!(ground[i], 3..=6) || h % 90 != 0 {
                continue;
            }
            out.cleared[i] = true;
            let n = if (h >> 12) % 5 == 0 { 3 } else { 1 };
            for k in 0..n {
                let s = tile_hash(x, y, 0xFA24 + k);
                out.buildings.push(Decor {
                    stem: HOUSES[(s >> 8) as usize % HOUSES.len()],
                    x: x as f32 + [0.3, 0.75, 0.35][k as usize],
                    y: y as f32 + [0.35, 0.45, 0.8][k as usize],
                    scale: HOME_SCALE,
                });
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const SIZE: usize = 60;

    fn grow(class: usize, growth: f32, free: &mut [bool]) -> Scenery {
        let mut out = Scenery {
            cleared: vec![false; SIZE * SIZE],
            streets: vec![false; SIZE * SIZE],
            ..Default::default()
        };
        town((SIZE, SIZE), free, &mut out, (30, 30), class, growth);
        out
    }

    #[test]
    fn bigger_classes_look_bigger() {
        let n: Vec<usize> = (0..5)
            .map(|c| grow(c, 1.0, &mut vec![true; SIZE * SIZE]).buildings.len())
            .collect();
        assert!(n.windows(2).all(|w| w[0] < w[1]), "{n:?}");
        assert!(n[4] > 200, "{n:?}");
    }

    #[test]
    fn a_growing_town_keeps_its_streets() {
        let small = grow(1, 1.0, &mut vec![true; SIZE * SIZE]);
        let large = grow(1, 1.5, &mut vec![true; SIZE * SIZE]);
        let kept = small.cleared.iter().zip(&large.cleared);
        assert!(kept.clone().all(|(a, b)| !a || *b));
        assert!(large.buildings.len() > small.buildings.len());
    }

    #[test]
    fn track_and_real_buildings_stay_clear() {
        let mut free = vec![true; SIZE * SIZE];
        for x in 0..SIZE {
            free[30 * SIZE + x] = false;
        }
        let out = grow(4, 2.0, &mut free);
        assert!(!out.buildings.is_empty());
        assert!(out.buildings.iter().all(|b| b.y as usize != 30));
        assert!(out.cleared[30 * SIZE..31 * SIZE].iter().all(|c| !c));
    }

    #[test]
    fn a_town_at_the_map_edge_is_cut_off() {
        let mut out = Scenery {
            cleared: vec![false; SIZE * SIZE],
            streets: vec![false; SIZE * SIZE],
            ..Default::default()
        };
        town(
            (SIZE, SIZE),
            &mut vec![true; SIZE * SIZE],
            &mut out,
            (0, 59),
            4,
            2.0,
        );
        assert!(
            out.buildings
                .iter()
                .all(|b| (0.0..60.0).contains(&b.x) && (0.0..60.0).contains(&b.y))
        );
    }
}
