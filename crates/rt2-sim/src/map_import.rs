//! Builds a scenario map from a terrain picture and a list of towns (the extra maps of this
//! program, not part of the original). The result goes through the same steps as a map drawn by
//! hand in the editor: painted ground, coast, rivers, ground blends and places.

use rt2_formats::map::Save;
use rt2_formats::terrain::WATER_CLASS;

use crate::data::GameData;
use crate::editor::{self, PLACE_WEIGHTS, PlaceKind};
use crate::rng::GameRng;
use crate::tilemark;
use crate::world::World;

/// The terrain of a map: `width x height` tiles and one more row and column of corners.
#[derive(Clone, Debug)]
pub struct Terrain {
    pub width: usize,
    pub height: usize,
    /// Corner heights, `(width + 1) * (height + 1)`.
    pub heights: Vec<u8>,
    /// Per tile: terrain class, plus [`RIVER`].
    pub ground: Vec<u8>,
    /// Per tile: vegetation class in the high nibble, density in the low one.
    pub trees: Vec<u8>,
}

/// Bit of [`Terrain::ground`] of a river tile.
pub const RIVER: u8 = 0x80;

/// A town (`size` 0..4, Village to Megalopolis) or an industrial region (its `trend`).
#[derive(Clone, Copy, Debug)]
pub struct Site {
    pub name: &'static str,
    pub x: i32,
    pub y: i32,
    pub kind: SiteKind,
    /// Weights of the building types that differ from the default of the kind, in percent.
    pub weights: &'static [(u8, u16)],
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SiteKind {
    Town { size: u8 },
    Region { trend: i8 },
}

#[derive(Clone, Copy, Debug)]
pub struct Scenario<'a> {
    pub name: &'a str,
    pub description: &'a str,
    pub year: u16,
    pub sites: &'a [Site],
}

/// Industry types that do not exist in these lands: bauxite, coffee, cotton, nuclear, oil well,
/// rubber, uranium; the port is given to single towns, and types from 38 on belong to the
/// expansion's industry set.
const ABSENT: [usize; 8] = [4, 10, 11, 24, 26, 28, 30, 37];

/// Builds the map from `template`, a shipped scenario without companies whose option blocks and
/// players are the defaults of a new map (as in [`editor::new_map`]).
pub fn build(template: &Save, data: &GameData, t: &Terrain, sc: &Scenario, seed: u32) -> Save {
    let (w, h) = (t.width, t.height);
    assert_eq!(t.ground.len(), w * h, "ground per tile");
    assert_eq!(t.trees.len(), w * h, "trees per tile");
    assert_eq!(t.heights.len(), (w + 1) * (h + 1), "heights per corner");
    let mut s = editor::new_map(template, w, h, usize::from(WATER_CLASS), sc.name);
    let mut rng = GameRng::new(seed);
    s.map.elevation = t.heights.iter().map(|&v| i16::from(v)).collect();
    for y in 0..h {
        for x in 0..w {
            let class = usize::from(t.ground[y * w + x] & !RIVER);
            editor::paint_tile(&mut s, &mut rng, x as i32, y as i32, class);
        }
    }
    let (r, b) = (w as i32 - 1, h as i32 - 1);
    editor::coast_cleanup(&mut s, &mut rng, 0, 0, r, b);
    for y in 0..h {
        for x in 0..w {
            let i = y * w + x;
            let class = editor::class_at(&s, x as i32, y as i32);
            let tile = &mut s.map.tiles[i];
            if t.ground[i] & RIVER != 0 && class != WATER_CLASS {
                tile.var |= 1;
            }
            if t.trees[i] != 0 && class != WATER_CLASS && class != 0 {
                tile.flags2 = (tile.flags2 & 0xf0) | (t.trees[i] >> 4);
                tile.trees = (tile.trees & 0xe0) | (t.trees[i] & 0x0f).min(8);
            }
        }
    }
    orient_rivers(&mut s);
    tilemark::recompute_flags(&mut s, 0, 0, r, b);
    editor::set_map_description(&mut s, sc.description);
    editor::set_start_year(&mut s, sc.year);

    let mut world = World::from_save_seeded(&s, data, seed);
    world.editor_blend([0, 0, w as i32, h as i32]);
    for site in sc.sites {
        let kind = match site.kind {
            SiteKind::Town { .. } => PlaceKind::City,
            SiteKind::Region { .. } => PlaceKind::Region,
        };
        let Ok(id) = world.editor_place_add(site.x, site.y, kind, site.name) else {
            continue;
        };
        let Some(mut p) = world.editor_place(id) else {
            continue;
        };
        for (ty, v) in p.weights.iter_mut().enumerate().take(PLACE_WEIGHTS) {
            let own = site.weights.iter().find(|(t, _)| usize::from(*t) == ty);
            *v = match (own, site.kind) {
                (Some((_, v)), _) => *v,
                (None, SiteKind::Region { .. }) => 0,
                (None, _) if ty > 37 || ABSENT.contains(&ty) => 0,
                (None, _) => 100,
            };
        }
        match site.kind {
            SiteKind::Town { size } => p.size = size,
            SiteKind::Region { trend } => p.trend = trend,
        }
        let _ = world.editor_place_set(&p);
    }
    world.editor_recompute();
    let mut out = world.to_save();
    crate::editor_opts::refresh_player_summary(&mut out);
    editor::refresh_preview(&mut out);
    out
}

/// Turns every river tile towards a neighbour and lets the flow run through each river once.
fn orient_rivers(s: &mut Save) {
    let (w, h) = (s.map.width as i32, s.map.height as i32);
    let river = |s: &Save, x: i32, y: i32| s.map.tile(x as usize, y as usize).var & 1 != 0;
    for y in 0..h {
        for x in 0..w {
            if river(s, x, y) {
                editor::river_orient(s, x, y, false);
            }
        }
    }
    let mut seen = vec![false; (w * h) as usize];
    for y in 0..h {
        for x in 0..w {
            if seen[(y * w + x) as usize] || !river(s, x, y) {
                continue;
            }
            editor::lay_river(s, x, y, true);
            let mut todo = vec![(x, y)];
            seen[(y * w + x) as usize] = true;
            while let Some((cx, cy)) = todo.pop() {
                for (nx, ny) in [(cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)] {
                    if nx < 0 || ny < 0 || nx >= w || ny >= h || seen[(ny * w + nx) as usize] {
                        continue;
                    }
                    if river(s, nx, ny) {
                        seen[(ny * w + nx) as usize] = true;
                        todo.push((nx, ny));
                    }
                }
            }
        }
    }
}
