//! Bridges over rivers, stone arches over open water and the masts of electrified track, placed as
//! the original draws them (`0x41e210` and `0x41ee60`).
//!
//! All three come from the track piece of a tile: `+0`/`+1` edge masks, `+5` direction and kind of
//! a span, `+0x10` record of the bridge sprite, `+0x11` bridge type, `+0x23` flags.

use glam::Vec2;
use rt2_formats::map::{Map, Save};

use crate::camera::Camera;

/// Tile step of each track direction, clockwise from north.
const STEP: [(i32, i32); 8] = [
    (0, -1),
    (1, -1),
    (1, 0),
    (1, 1),
    (0, 1),
    (-1, 1),
    (-1, 0),
    (-1, -1),
];

/// Records of one bridge type: eight directions, two layers, single and double track.
const RECORDS_PER_TYPE: u32 = 32;
const RECORDS: u32 = 96;

/// Where a river bridge begins and ends, in steps of `STEP[axis]` from the river tile. A straight
/// one covers the bank on either side; a diagonal one the river and one tile beside it.
fn bridge_ends(record: u32) -> (usize, f32, f32) {
    let v = record as usize / 2 % 8;
    let axis = [4, 1, 2, 7, 4, 5, 6, 3][v];
    if v % 2 == 0 {
        (axis, -1.5, 1.5)
    } else {
        (axis, -0.5, 1.5)
    }
}

/// The masts of single track that stand in front of the train (`0x535290`), by rotation and axis.
const SINGLE_MAST_IN_FRONT: [[bool; 4]; 4] = [
    [false, false, false, true],
    [true, true, false, false],
    [true, true, true, true],
    [true, true, false, true],
];

/// What stands on a tile with track.
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Structure {
    /// A bridge over a river, drawn once from the river tile. `record` is the layer behind the
    /// train, `record + 1` the one in front of it.
    Bridge { record: u32, height: f32 },
    /// A bank beside a river: the bridge picture shows its track too.
    Approach,
    /// One arch, or the end, of a stone bridge over open water. The deck keeps the height of the
    /// bank at the viewer's end, for each view rotation.
    Span {
        end: bool,
        record: u32,
        decks: [f32; 4],
    },
}

fn piece<'a>(map: &Map, save: &'a Save, x: i32, y: i32) -> Option<&'a [u8]> {
    if x < 0 || y < 0 || x as usize >= map.width || y as usize >= map.height {
        return None;
    }
    let id = map.tile(x as usize, y as usize).track();
    (id != 0)
        .then(|| save.track_pieces.get(id))
        .flatten()
        .map(|p| p.data.as_slice())
        .filter(|d| d.len() >= 0x24)
}

fn is_span(map: &Map, x: i32, y: i32) -> bool {
    x >= 0
        && y >= 0
        && (x as usize) < map.width
        && (y as usize) < map.height
        && map.tile(x as usize, y as usize).trees & 0x40 != 0
}

/// Whether a direction leads towards the viewer (`0x539e54`).
fn nearer(rotation: usize, dir: usize) -> bool {
    // Rotation 0 looks from the south-east; each turn of the view moves two directions on.
    (dir + 14 - 2 * rotation) % 8 < 4
}

/// Height of the tile corner at the bottom of the screen.
fn near_corner(map: &Map, x: i32, y: i32, rotation: usize) -> f32 {
    let (dx, dy) = [(1, 1), (0, 1), (0, 0), (1, 0)][rotation % 4];
    f32::from(map.corner((x + dx) as usize, (y + dy) as usize))
}

/// Height of a span's deck: the bank at the viewer's end (`0x425af0`).
fn deck(map: &Map, save: &Save, x: i32, y: i32, rotation: usize) -> f32 {
    let (mut x, mut y) = (x, y);
    for _ in 0..map.width + map.height {
        let Some(d) = piece(map, save, x, y) else {
            break;
        };
        let mask = d[0] | d[1];
        let next = (0..8).find(|&k| {
            mask & (1 << k) != 0
                && nearer(rotation, k)
                && is_span(map, x + STEP[k].0, y + STEP[k].1)
                && piece(map, save, x + STEP[k].0, y + STEP[k].1).is_some()
        });
        let Some(k) = next else {
            break;
        };
        x += STEP[k].0;
        y += STEP[k].1;
    }
    near_corner(map, x, y, rotation)
}

/// The bridge or span on a tile.
pub fn structure(map: &Map, save: &Save, x: usize, y: usize) -> Option<Structure> {
    let (x, y) = (x as i32, y as i32);
    let d = piece(map, save, x, y)?;
    if is_span(map, x, y) {
        return Some(Structure::Span {
            end: d[5] & 0x10 != 0,
            record: u32::from(d[5] >> 5),
            decks: std::array::from_fn(|r| deck(map, save, x, y, r)),
        });
    }
    if d[0x11] == 0 || map.tile(x as usize, y as usize).flags2 & 0x80 == 0 {
        return None;
    }
    if d[0x23] & 0x40 == 0 {
        return Some(Structure::Approach);
    }
    let mut record = u32::from(d[0x10] & !1);
    if record >= RECORDS {
        // A fourth type exists in the rules but has no pictures of its own.
        record = record % RECORDS_PER_TYPE + (RECORDS - RECORDS_PER_TYPE);
    }
    // The deck ends where the track meets the bank.
    let (axis, from, to) = bridge_ends(record);
    let (dx, dy) = STEP[axis];
    let corner = |along: f32| {
        let (cx, cy) = (
            x as f32 + 0.5 + along * dx as f32,
            y as f32 + 0.5 + along * dy as f32,
        );
        let tx = (cx as usize).min(map.width - 1);
        let ty = (cy as usize).min(map.height - 1);
        crate::mesh::surface_elevation(
            map,
            tx,
            ty,
            (cx - tx as f32).clamp(0.0, 1.0),
            (cy - ty as f32).clamp(0.0, 1.0),
        )
    };
    Some(Structure::Bridge {
        record,
        height: (corner(from) + corner(to)) / 2.0,
    })
}

/// Axis of a straight electrified track, 0 to 3, on which a mast stands, and whether the track is
/// double (`0x4cb870`).
pub fn mast(map: &Map, save: &Save, x: usize, y: usize) -> Option<(u32, bool)> {
    let d = piece(map, save, x as i32, y as i32)?;
    if d[0x23] & 0x10 == 0 || structure(map, save, x, y).is_some() {
        return None;
    }
    let mask = u32::from(d[0] | d[1]);
    let has = |k: i32| mask & (1 << (k & 7)) != 0;
    let last = (0..8).rev().find(|&k| has(k))?;
    let straight = (0..8)
        .rev()
        .find(|&k| has(k) && has(k + 4) && !has(k + 2) && !has(k + 6));
    let axis = straight.or((!has(last + 2) && !has(last - 2)).then_some(last))?;
    Some((axis as u32 & 3, d[0x23] & 1 != 0))
}

/// How far behind the middle of its tile a layer is drawn: behind or in front of any train on it.
fn layer(rotation: u8, axis: usize, (from, to): (f32, f32), front: bool) -> f32 {
    let (dx, dy) = STEP[axis % 8];
    let step = Camera::ground_forward(rotation).dot(Vec2::new(dx as f32, dy as f32));
    let (a, b) = (step * from, step * to);
    if front {
        a.min(b) - 0.1
    } else {
        a.max(b) + 0.1
    }
}

pub fn bridge_layer(rotation: u8, record: u32) -> f32 {
    let (axis, from, to) = bridge_ends(record);
    layer(rotation, axis, (from, to), record & 1 != 0)
}

pub fn span_layer(rotation: u8, record: u32) -> f32 {
    layer(rotation, record as usize % 4, (-0.5, 0.5), false)
}

pub fn mast_layer(rotation: u8, record: u32) -> f32 {
    let front = match record {
        0..=3 => SINGLE_MAST_IN_FRONT[usize::from(rotation % 4)][record as usize],
        r => r % 2 == 0,
    };
    // Just before or after the train on the same spot.
    if front { -0.75 } else { 0.75 }
}

/// Heading on the screen, clockwise from straight up, of a track direction.
fn heading(rotation: u8, dir: usize) -> usize {
    (dir + 1 + 8 - 2 * usize::from(rotation % 4)) % 8
}

/// Our own picture of a river bridge, and how far (native pixels) its middle lies from the middle
/// of the river tile.
pub fn bridge_picture(rotation: u8, record: u32) -> (String, [f32; 2]) {
    let model =
        ["wood1", "wood1", "stone1", "stone2", "steel1", "steel2"][(record / 16) as usize % 6];
    let (axis, from, to) = bridge_ends(record);
    let d = heading(rotation, axis);
    let middle = (from + to) / 2.0;
    let step = [(0.0, -64.0), (128.0, 0.0), (0.0, 64.0), (-128.0, 0.0)][d / 2];
    let side = if record & 1 == 0 { "back" } else { "front" };
    (
        format!("{model}.d{}.{side}", d % 4),
        [step.0 * middle, step.1 * middle],
    )
}

pub fn span_picture(rotation: u8, end: bool, record: u32) -> String {
    if end {
        // The record counts from the bank, the picture looks towards the water.
        format!("end.d{}", heading(rotation, record as usize + 4))
    } else {
        format!("arch.d{}", heading(rotation, record as usize) % 4)
    }
}

/// Masts stand to the left of their heading. On double track there is one on either side.
pub fn mast_picture(rotation: u8, record: u32) -> String {
    if record < 4 {
        // On the far side of the track, or to the right of it.
        let d = match heading(rotation, record as usize) % 4 {
            0 => 4,
            d => d,
        };
        return format!("mast1.d{d}");
    }
    let d = heading(rotation, (record as usize - 4) / 2) % 4;
    // Heading 0 to 3 has its left side on the far or left side of the screen.
    let d = if record % 2 == 1 { d } else { d + 4 };
    format!("mast2.d{d}")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn pictures_follow_the_view() {
        // North-south track runs from lower left to upper right in the first view.
        assert_eq!(bridge_picture(0, 0), ("wood1.d1.back".into(), [0.0, 0.0]));
        assert_eq!(bridge_picture(1, 49).0, "stone2.d3.front");
        // North-east is right on the screen, and the bridge covers the tile there.
        assert_eq!(
            bridge_picture(0, 64 + 2),
            ("steel1.d2.back".into(), [64.0, 0.0])
        );
        assert_eq!(bridge_picture(0, 64 + 10).1, [-64.0, 0.0]);
        assert_eq!(bridge_picture(0, 64 + 6).1, [0.0, -32.0]);
        assert_eq!(span_picture(0, false, 0), "arch.d1");
        assert_eq!(span_picture(0, true, 0), "end.d5");
        assert_eq!(mast_picture(0, 0), "mast1.d1");
        assert_eq!(mast_picture(1, 0), "mast1.d3");
        assert_eq!(mast_picture(1, 1), "mast1.d4");
        assert_eq!(mast_picture(0, 5), "mast2.d1");
        assert_eq!(mast_picture(0, 4), "mast2.d5");
    }

    #[test]
    fn directions_towards_the_viewer_match_the_original() {
        // `0x539e54`, read from the program.
        let table = [
            [0, 0, 1, 1, 1, 1, 0, 0],
            [0, 0, 0, 0, 1, 1, 1, 1],
            [1, 1, 0, 0, 0, 0, 1, 1],
            [1, 1, 1, 1, 0, 0, 0, 0],
        ];
        for (r, row) in table.iter().enumerate() {
            for (k, v) in row.iter().enumerate() {
                assert_eq!(nearer(r, k), *v == 1, "rotation {r}, direction {k}");
            }
        }
    }

    #[test]
    fn bridge_layers_enclose_the_train() {
        for r in 0..4 {
            for record in (0..96).step_by(2) {
                let (axis, from, to) = bridge_ends(record);
                let (dx, dy) = STEP[axis];
                for along in [from, 0.0, to] {
                    let train =
                        Camera::ground_forward(r).dot(Vec2::new(dx as f32, dy as f32) * along);
                    assert!(bridge_layer(r, record) > train);
                    assert!(bridge_layer(r, record + 1) < train);
                }
            }
        }
    }
}
