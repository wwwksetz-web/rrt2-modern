//! Animals, birds and people on the enhanced map: herds in the meadows, deer beside the woods,
//! flocks overhead and passengers on the platforms.
//!
//! Scenery only, not part of the original: everything follows from the map and the time that has
//! gone by, so nothing here is stored, and no rule reads it.

use std::collections::BTreeMap;
use std::f32::consts::{FRAC_PI_4, TAU};

use glam::Vec2;
use rt2_formats::map::Map;

use crate::camera::Camera;
use crate::ground_map::tile_hash;
use crate::land::{FIELD, parcel};
use crate::mesh::NATIVE_ZOOM;
use crate::settlement::flat;
use crate::traffic::Traffic;

/// Rows of the sheet (`scripts/art/life/make_life.py`), eight directions each.
const PEOPLE: [[u8; 2]; 2] = [[24, 29], [34, 39]];
const GULL: u8 = 44;
const ROOK: u8 = 50;
/// The walking frames come first, then standing and grazing.
const STAND: u8 = 4;
const GRAZE: u8 = 5;
/// Smallest scale (screen pixels per native pixel) at which the two kinds are drawn.
const GROUND_FROM: f32 = 0.5;
const BIRDS_FROM: f32 = 0.28;
/// Never more on the screen than this; the nearest to the middle win.
const MOST: usize = 260;
/// Side of the squares that have a flock of their own, in tiles.
const SKY: i32 = 18;

/// How far time has gone, and in which era.
#[derive(Debug, Clone, Copy, PartialEq, Default)]
pub struct LifeClock {
    /// Seconds of play; stands still when the game is paused.
    pub seconds: f32,
    /// The year of the game: how people dress and what they drive.
    pub year: u16,
}

#[derive(Debug, Clone, Copy, PartialEq)]
struct Animal {
    /// North-west corner of the tile it stays on.
    tile: (u16, u16),
    /// First row of its kind.
    kind: u8,
    seed: u32,
}

#[derive(Debug, Clone, Copy, PartialEq)]
struct Platform {
    /// Middle of the station (x, elevation, z): the track.
    at: [f32; 3],
    /// Direction the station faces at view rotation 0, in eighths of a turn.
    facing: u8,
    /// Half its length in native pixels.
    half: f32,
    people: u8,
    seed: u32,
}

#[derive(Debug, Clone, Copy, PartialEq)]
struct Flock {
    middle: (f32, f32),
    height: f32,
    gulls: bool,
    seed: u32,
}

/// Everything that lives on a map.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct Life {
    animals: Vec<Animal>,
    platforms: Vec<Platform>,
    flocks: Vec<Flock>,
    pub(crate) traffic: Traffic,
}

/// The picture of a figure.
#[derive(Debug, Clone, Copy, PartialEq)]
pub(crate) struct Look {
    /// Atlas of the live layer (2 = this file's, 3 = `traffic.rs`).
    pub sheet: u8,
    /// Place around the anchor in native pixels, y down, and in the sheet.
    pub rect: [f32; 4],
    pub uv: [f32; 4],
    pub shade: f32,
    /// Part of the picture, from the top, that throws a shadow.
    pub shadow: Option<f32>,
}

/// One figure to draw.
#[derive(Debug, Clone, Copy, PartialEq)]
pub(crate) struct Figure {
    pub x: f32,
    pub y: f32,
    /// Elevation under it when it does not stand on the ground of its tile (platforms, birds).
    pub floor: Option<f32>,
    /// World height above that.
    pub up: f32,
    pub look: Look,
    /// Moves it back (or, below zero, forward) in the order of drawing, in tiles.
    pub nudge: f32,
    /// Another point it must be drawn in front of (the station behind a passenger).
    pub before: Option<Vec2>,
    pub bird: bool,
}

impl Figure {
    /// Something that stands on the ground.
    pub(crate) fn new(at: Vec2, look: Look) -> Figure {
        Figure {
            x: at.x,
            y: at.y,
            floor: None,
            up: 0.0,
            look,
            nudge: 0.0,
            before: None,
            bird: false,
        }
    }
}

/// The picture in `row` of the sheet, facing `dir` on the screen (clockwise from "up"). The cells
/// are 24 native pixels square: 16 across the sheet, 28 down.
fn look(row: u8, dir: u8, bird: bool) -> Look {
    let (u, v) = (
        f32::from(row % 2 * 8 + dir) / 16.0,
        f32::from(row / 2) / 28.0,
    );
    Look {
        sheet: 2,
        rect: [-12.0, if bird { -12.0 } else { -18.0 }, 24.0, 24.0],
        uv: [u, v, u + 1.0 / 16.0, v + 1.0 / 28.0],
        shade: 1.5,
        shadow: Some(if bird { 1.0 } else { 0.8 }),
    }
}

/// A number from `0..1` that depends on all of its arguments.
pub(crate) fn unit(seed: u32, n: u32, salt: u32) -> f32 {
    (tile_hash(seed as usize, n as usize, salt) & 0xffff) as f32 / 65535.0
}

/// Someone who walks a bit and then stands about: position along a list of random points, whether
/// it is walking, and where it came from.
fn stroll(
    seed: u32,
    seconds: f32,
    speed: f32,
    at: impl Fn(u32) -> Vec2,
) -> (Vec2, Option<f32>, Vec2) {
    let turn = 16.0 + 14.0 * unit(seed, 0, 0x11FE);
    let t = seconds / turn + unit(seed, 1, 0x11FE);
    let (k, t) = (t as u32, t.fract() * turn);
    let (from, to) = (at(k), at(k + 1));
    let way = to - from;
    let walked = t * speed;
    if walked < way.length() {
        (from + way.normalize_or_zero() * walked, Some(walked), way)
    } else {
        (to, None, way)
    }
}

/// Direction on the screen of a movement over the ground.
pub(crate) fn heading(v: Vec2, right: Vec2, forward: Vec2) -> u8 {
    if v == Vec2::ZERO {
        return 2;
    }
    (v.dot(right).atan2(v.dot(forward)) / FRAC_PI_4).round() as i32 as u8 & 7
}

impl Life {
    /// `ground` and `water`: terrain class and water of every tile; `land`: the fields.
    pub(crate) fn new(map: &Map, ground: &[u8], water: &[bool], land: &[u32]) -> Life {
        let mut life = Life::default();
        let (w, h) = (map.width, map.height);
        if land.len() != w * h {
            return life; // No game on this map.
        }
        life.traffic = Traffic::new(map, water, land);
        // Herds: the pastures and meadows, field by field.
        let mut fields: BTreeMap<(i32, i32), Vec<(u16, u16)>> = BTreeMap::new();
        for y in 0..h {
            for x in 0..w {
                let code = land[y * w + x];
                if code & 3 == FIELD && matches!((code >> 2) & 15, 0 | 6) {
                    let (_, field) = parcel(x as i32, y as i32);
                    let tiles = fields.entry(field).or_default();
                    tiles.push((x as u16, y as u16));
                } else if code == 0
                    && matches!(ground[y * w + x], 3..=6)
                    && map.tile(x, y).track() == 0
                    && map.tile(x, y).trees == 0
                    && flat(map, x, y)
                    && tile_hash(x, y, 0xDEE5) % 23 == 0
                    && [(1, 0), (0, 1), (-1i32, 0), (0, -1i32)]
                        .iter()
                        .any(|&(dx, dy)| {
                            let (x, y) = (x as i32 + dx, y as i32 + dy);
                            x >= 0
                                && y >= 0
                                && x < w as i32
                                && y < h as i32
                                && map.tile(x as usize, y as usize).trees != 0
                        })
                {
                    let seed = tile_hash(x, y, 0xDEE6);
                    for k in 0..1 + seed % 3 {
                        life.animals.push(Animal {
                            tile: (x as u16, y as u16),
                            kind: 18,
                            seed: seed.wrapping_add(k * 977),
                        });
                    }
                }
            }
        }
        for ((fx, fy), tiles) in fields {
            let seed = tile_hash((fx + 64) as usize, (fy + 64) as usize, 0xC0FF);
            let kind = match seed % 100 {
                0..30 => 0,
                30..50 => 12,
                50..62 => 6,
                _ => continue,
            };
            let most = if kind == 6 { 3 } else { 7 };
            let count = (2 + (seed >> 8) as usize % most).min(tiles.len() * 2);
            for k in 0..count as u32 {
                let s = seed.wrapping_add(k * 7919);
                life.animals.push(Animal {
                    tile: tiles[(unit(s, 2, 0xC0FE) * (tiles.len() - 1) as f32).round() as usize],
                    kind,
                    seed: s,
                });
            }
        }
        // Birds: gulls where there is a shore, rooks over the land.
        for cy in 0..=(h as i32 - 1) / SKY {
            for cx in 0..=(w as i32 - 1) / SKY {
                let seed = tile_hash(cx as usize, cy as usize, 0xB12D);
                let (x, y) = (cx * SKY + SKY / 2, cy * SKY + SKY / 2);
                let (mut wet, mut all, mut top) = (0, 0, 0i16);
                for dy in (-SKY / 2..SKY / 2).step_by(3) {
                    for dx in (-SKY / 2..SKY / 2).step_by(3) {
                        let (x, y) = (x + dx, y + dy);
                        if x < w as i32 && y < h as i32 && x >= 0 && y >= 0 {
                            all += 1;
                            wet += usize::from(water[y as usize * w + x as usize]);
                            top = top.max(map.elevation[y as usize * (w + 1) + x as usize]);
                        }
                    }
                }
                let gulls = wet * 8 > all;
                let odds = if gulls && wet == all { 38 } else { 65 };
                if all > 0 && (seed >> 4) % 100 < odds {
                    life.flocks.push(Flock {
                        middle: (x as f32, y as f32),
                        height: f32::from(top),
                        gulls,
                        seed,
                    });
                }
            }
        }
        life
    }

    /// The people of a station of `size` (0..3) that faces `orient` (0..8).
    pub(crate) fn add_platform(&mut self, at: [f32; 3], size: usize, orient: usize) {
        self.platforms.push(Platform {
            at,
            facing: orient as u8 & 7,
            half: [48.0, 100.0, 158.0][size.min(2)],
            people: [5, 11, 19][size.min(2)],
            seed: tile_hash(at[0] as usize, at[2] as usize, 0x9A55),
        });
    }

    /// Whether the moving layer has anything to draw at this scale.
    pub(crate) fn visible(&self, scale: f32) -> bool {
        scale >= BIRDS_FROM && *self != Life::default()
    }

    /// The figures inside the view.
    pub(crate) fn figures(
        &self,
        clock: LifeClock,
        camera: &Camera,
        viewport: (u32, u32),
        out: &mut Vec<Figure>,
    ) {
        out.clear();
        let scale = camera.zoom / NATIVE_ZOOM;
        let (right, forward) = (camera.right(), camera.forward());
        // Half the view in tiles, along the screen and into it.
        let half = Vec2::new(
            viewport.0 as f32 / 2.0 / camera.zoom,
            viewport.1 as f32 / camera.zoom,
        );
        let inside = |x: f32, y: f32, margin: f32| {
            let d = Vec2::new(x, y) - camera.target;
            // Hills lift what lies in front of the view into it.
            d.dot(right).abs() < half.x + margin
                && d.dot(forward) < half.y + margin
                && d.dot(forward) > -half.y - margin - 2.5
        };
        if scale >= GROUND_FROM {
            for a in &self.animals {
                let corner = Vec2::new(f32::from(a.tile.0), f32::from(a.tile.1));
                if inside(corner.x, corner.y, 1.0) {
                    out.push(a.figure(corner, clock.seconds, right, forward));
                }
            }
            for p in &self.platforms {
                if inside(p.at[0], p.at[2], 2.5) {
                    p.people(clock, right, forward, out);
                }
            }
            if out.len() > MOST {
                let far = |f: &Figure| Vec2::new(f.x, f.y).distance_squared(camera.target);
                out.sort_by(|a, b| far(a).total_cmp(&far(b)));
                out.truncate(MOST);
            }
        }
        self.traffic
            .figures(clock, scale >= GROUND_FROM, (right, forward), &inside, out);
        for f in &self.flocks {
            if inside(f.middle.0, f.middle.1, SKY as f32) {
                f.birds(clock.seconds, right, forward, out, &inside);
            }
        }
    }
}

impl Animal {
    fn figure(&self, corner: Vec2, seconds: f32, right: Vec2, forward: Vec2) -> Figure {
        let spot = |k: u32| {
            // Every other time it stays where it is.
            let k = if unit(self.seed, k, 0xA1) < 0.4 {
                k & !1
            } else {
                k
            };
            corner
                + Vec2::new(unit(self.seed, k, 0xA2), unit(self.seed, k, 0xA3)) * 0.66
                + Vec2::splat(0.17)
        };
        let (at, walking, way) = stroll(self.seed, seconds, 0.045, spot);
        let pose = match walking {
            Some(d) => (d * 32.0) as u32 as u8 & 3,
            None => {
                // Grazing, with a look around now and then.
                let look = (seconds / 5.0 + unit(self.seed, 5, 0xA4) * 9.0) as u32;
                if unit(self.seed, look, 0xA5) < 0.68 {
                    GRAZE
                } else {
                    STAND
                }
            }
        };
        let way = if way.length() > 0.02 {
            way
        } else {
            Vec2::from_angle(unit(self.seed, 6, 0xA6) * TAU)
        };
        let dir = heading(way, right, forward);
        Figure::new(at, look(self.kind + pose, dir, false))
    }
}

impl Platform {
    /// A point of the station picture (`scripts/art/stations/depot.py`) on the map, in tiles.
    fn point(&self, along: f32, across: f32) -> Vec2 {
        // The picture stands on the middle of the track, 30 px beside the building's own middle.
        let turn = Vec2::from_angle(-f32::from(self.facing + 1) * FRAC_PI_4);
        let p = turn.rotate(Vec2::new(along, across - 30.0)) / NATIVE_ZOOM;
        let forward = Camera::ground_forward(0);
        let right = Vec2::new(-forward.y, forward.x);
        Vec2::new(self.at[0], self.at[2]) + right * p.x + forward * p.y
    }

    fn people(&self, clock: LifeClock, right: Vec2, forward: Vec2, out: &mut Vec<Figure>) {
        let hall = self.point(0.0, 4.0);
        let track = self.point(0.0, 30.0);
        // Sides that face away are hidden behind the building.
        let faces = |along: f32, across: f32| {
            let v = self.point(along, across) - self.point(0.0, 0.0);
            v.normalize_or_zero().dot(forward) < 0.3
        };
        for k in 0..u32::from(self.people) {
            let seed = self.seed.wrapping_add(k * 6311);
            // In front of the canopy, on the side of the track, or at the open ends.
            let place = unit(seed, 0, 0xB0);
            let end = if place < 0.81 { 1.0 } else { -1.0 };
            if !(if place < 0.62 {
                faces(0.0, -1.0)
            } else {
                faces(end, 0.0)
            }) {
                continue;
            }
            let spot = |n: u32| {
                let n = if unit(seed, n, 0xB1) < 0.5 { n & !1 } else { n };
                let (u, v) = (unit(seed, n, 0xB2), unit(seed, n, 0xB3));
                if place < 0.62 {
                    Vec2::new((u * 2.0 - 1.0) * (self.half - 5.0), -18.6 + v * 1.2)
                } else {
                    Vec2::new(end * (self.half - 2.0 - u * 5.0), -14.0 + v * 28.0)
                }
            };
            let (at, walking, way) = stroll(seed, clock.seconds, 7.0, spot);
            let here = self.point(at.x, at.y);
            let way = match walking {
                Some(_) => self.point(at.x + way.x, at.y + way.y) - here,
                // They look out over the platform edge, or at one another.
                None => {
                    let turn = Vec2::from_angle((unit(seed, 7, 0xB4) - 0.5) * 2.6);
                    turn.rotate(self.point(at.x, at.y - 1.0) - here)
                }
            };
            let pose = walking.map_or(STAND, |d| (d * 0.45) as u32 as u8 & 3);
            let row =
                PEOPLE[usize::from(clock.year >= 1930)][usize::from(unit(seed, 8, 0xB5) > 0.58)];
            out.push(Figure {
                x: here.x,
                y: here.y,
                floor: Some(self.at[1]),
                up: 2.6 / (NATIVE_ZOOM * 0.866),
                look: look(row + pose, heading(way, right, forward), false),
                nudge: 0.0,
                before: Some(if (hall - track).dot(forward) < 0.0 {
                    hall
                } else {
                    track
                }),
                bird: false,
            });
        }
    }
}

impl Flock {
    /// Where the middle of the flock is: a slow, wide loop that never quite repeats.
    fn at(&self, seconds: f32) -> Vec2 {
        let s = |n| unit(self.seed, n, 0xF1);
        let speed = if self.gulls { 1.0 } else { 0.8 } * (0.85 + 0.3 * s(0));
        let a = seconds * speed / 9.0 + s(1) * TAU;
        let side = if s(2) < 0.5 { 1.0 } else { -1.0 };
        let wide = Vec2::new(a.cos(), a.sin() * side) * (6.0 + 3.0 * s(3));
        let drift = Vec2::new((a * 0.37 + s(4) * TAU).cos(), (a * 0.29 + s(5) * TAU).sin()) * 5.0;
        Vec2::new(self.middle.0, self.middle.1) + wide + drift
    }

    fn birds(
        &self,
        seconds: f32,
        right: Vec2,
        forward: Vec2,
        out: &mut Vec<Figure>,
        inside: &impl Fn(f32, f32, f32) -> bool,
    ) {
        let n = if self.gulls {
            3 + self.seed % 4
        } else {
            4 + self.seed % 6
        };
        for k in 0..n {
            let r = |i| unit(self.seed, k * 8 + i, 0xF2);
            // Each follows the same loop a little earlier or later, to one side of it.
            let t = seconds - r(0) * 2.6;
            let here = self.at(t);
            let way = self.at(t + 0.2) - here;
            let aside = Vec2::new(-way.y, way.x).normalize_or_zero();
            let sway = (seconds * (0.3 + 0.3 * r(1)) + r(2) * TAU).sin();
            let at = here + aside * ((r(3) - 0.5) * 2.4 + 0.25 * sway);
            if !inside(at.x, at.y, 1.5) {
                continue;
            }
            // A few beats, then a glide.
            let beat = seconds * if self.gulls { 1.15 } else { 1.7 } + r(4) * 7.0;
            let glide = beat % 5.0 > if self.gulls { 2.6 } else { 3.9 };
            let frame = if glide {
                2
            } else {
                (beat.fract() * 6.0) as u8 % 6
            };
            out.push(Figure {
                x: at.x,
                y: at.y,
                floor: Some(self.height),
                up: 0.75 + 0.35 * r(5) + 0.06 * sway,
                look: look(
                    if self.gulls { GULL } else { ROOK } + frame,
                    heading(way, right, forward),
                    true,
                ),
                nudge: 0.0,
                before: None,
                bird: true,
            });
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn herd() -> Life {
        let animals = (0..40)
            .map(|k| Animal {
                tile: (20 + k % 8, 20 + k / 8),
                kind: 0,
                seed: u32::from(k) * 7919,
            })
            .collect();
        let mut life = Life {
            animals,
            ..Life::default()
        };
        life.add_platform([24.5, 3.0, 24.5], 1, 0);
        life.flocks.push(Flock {
            middle: (24.0, 24.0),
            height: 3.0,
            gulls: true,
            seed: 99,
        });
        life
    }

    fn camera(scale: f32) -> Camera {
        Camera {
            target: Vec2::new(24.0, 24.0),
            zoom: NATIVE_ZOOM * scale,
            rotation: 0,
        }
    }

    #[test]
    fn animals_stay_on_their_tile_and_nothing_jumps() {
        let life = herd();
        let (cam, view) = (camera(1.0), (1600, 900));
        let (mut a, mut b) = (Vec::new(), Vec::new());
        for step in 0..600 {
            let at = |s: f32| LifeClock {
                seconds: s,
                year: 1880,
            };
            let t = step as f32 * 0.37;
            life.figures(at(t), &cam, view, &mut a);
            life.figures(at(t + 0.016), &cam, view, &mut b);
            assert!(a.len() > 40);
            for (k, (p, q)) in a.iter().zip(&b).take(40).enumerate() {
                let (x, y) = (20 + k % 8, 20 + k / 8);
                assert_eq!((p.x as usize, p.y as usize), (x, y));
                let d = Vec2::new(p.x - q.x, p.y - q.y).length();
                assert!(d < 0.01, "{d} at {t}");
            }
        }
    }

    #[test]
    fn far_away_only_birds_remain_and_farther_out_nothing() {
        let life = herd();
        let mut out = Vec::new();
        let clock = LifeClock::default();
        life.figures(clock, &camera(0.4), (1600, 900), &mut out);
        assert!(!out.is_empty() && out.iter().all(|f| f.bird));
        assert!(!life.visible(0.2));
        assert!(!Life::default().visible(1.0));
    }

    #[test]
    fn people_stand_on_the_platform_from_every_side() {
        let mut life = Life::default();
        for orient in 0..8 {
            life.platforms.clear();
            life.add_platform([24.5, 3.0, 24.5], 1, orient);
            let mut seen = 0;
            for rotation in 0..4 {
                let cam = Camera {
                    rotation,
                    ..camera(1.0)
                };
                let mut out = Vec::new();
                life.figures(LifeClock::default(), &cam, (1600, 900), &mut out);
                seen += out.len();
                for f in &out {
                    let d = Vec2::new(f.x - 24.5, f.y - 24.5).length() * NATIVE_ZOOM;
                    assert!(d < 115.0, "{d}");
                }
            }
            assert!(seen > 11, "{orient}: {seen}");
        }
    }

    /// Needs the install in `RT2_DIR`; skipped otherwise.
    #[test]
    fn the_example_game_is_full_of_life() {
        let Some(dir) = std::env::var_os("RT2_DIR").map(std::path::PathBuf::from) else {
            return;
        };
        let raw = std::fs::read(dir.join("games/Example save game.GAM")).unwrap();
        let save = rt2_formats::map::Save::parse(&raw).unwrap();
        let map = Map::parse(&raw).unwrap();
        let assets = std::sync::Arc::new(crate::GameAssets::open(&dir).unwrap());
        let scene = crate::Scene::build(assets, &map, Some(&save), Default::default());
        let life = &scene.plan.life;
        let kinds = |k: u8| life.animals.iter().filter(|a| a.kind == k).count();
        let gulls = life.flocks.iter().filter(|f| f.gulls).count();
        let count = [
            kinds(0),
            kinds(6),
            kinds(12),
            kinds(18),
            gulls,
            life.flocks.len() - gulls,
            life.platforms.len(),
        ];
        println!("{:?}", life.traffic.count());
        assert!(life.traffic.count()[..3].iter().all(|&n| n > 5));
        println!("{count:?}");
        assert!(count.iter().all(|&n| n > 5), "{count:?}");
    }

    #[test]
    fn headings_turn_clockwise_from_up() {
        let (right, up) = (Vec2::X, Vec2::Y);
        for (v, d) in [
            ((0, 1), 0),
            ((1, 1), 1),
            ((1, 0), 2),
            ((0, -1), 4),
            ((-1, 0), 6),
        ] {
            assert_eq!(heading(Vec2::new(v.0 as f32, v.1 as f32), right, up), d);
        }
    }
}
