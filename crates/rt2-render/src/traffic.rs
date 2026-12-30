//! Carts and cars on the streets and lanes, ships on open water, windmills and the smoke of
//! chimneys on the enhanced map.
//!
//! Scenery only, like `life.rs`: everything follows from the map and the time that has gone by.

use std::collections::BTreeMap;
use std::f32::consts::FRAC_PI_4;

use glam::Vec2;
use rt2_formats::map::Map;

use crate::ground_map::tile_hash;
use crate::land::{FIELD, LANE, TOWN, side};
use crate::life::{Figure, LifeClock, Look, heading, unit};

/// Size of the sheet (`scripts/art/life/make_traffic.py`).
pub(crate) const SHEET: (f32, f32) = (2816.0, 3744.0);
/// First rows of the vehicles; the wagons with horses have four steps each.
const CART: u32 = 0;
const COACH: u32 = 4;
const HAY: u32 = 8;
const CAR20: u32 = 12;
const TRUCK30: u32 = 13;
const CAR50: u32 = 14;
const TRUCK60: u32 = 16;
const BUS: u32 = 17;
/// Rows of the ships.
const SMACK: u32 = 0;
const TALL: u32 = 1;
const STEAMER: u32 = 2;
const FREIGHTER: u32 = 3;
const BARGE: u32 = 4;
/// Never more vehicles on the screen than this.
const MOST: usize = 120;
/// Side of the squares of water that have a ship of their own, in tiles.
const SEA: i32 = 13;
/// Seconds a driver waits at the end of the way, and turns round in.
const REST: f32 = 7.0;
const TURN: f32 = 1.6;

/// A way over the map in tiles, driven to and fro or (closed) round and round.
#[derive(Debug, Clone, PartialEq)]
struct Way {
    points: Vec<Vec2>,
    /// Distance from the start to each point.
    along: Vec<f32>,
    closed: bool,
}

impl Way {
    fn new(points: Vec<Vec2>, closed: bool) -> Way {
        let mut along = vec![0.0];
        for w in points.windows(2) {
            along.push(along[along.len() - 1] + w[0].distance(w[1]));
        }
        Way {
            points,
            along,
            closed,
        }
    }

    fn length(&self) -> f32 {
        self.along[self.along.len() - 1]
    }

    fn at(&self, s: f32) -> Vec2 {
        let s = if self.closed {
            s.rem_euclid(self.length())
        } else {
            s.clamp(0.0, self.length())
        };
        let k = self.along.partition_point(|&a| a <= s);
        let k = k.clamp(1, self.points.len() - 1);
        let part = (s - self.along[k - 1]) / (self.along[k] - self.along[k - 1]).max(1e-6);
        self.points[k - 1].lerp(self.points[k], part)
    }

    /// Place and direction at `s`; corners are rounded over `round` tiles.
    fn round(&self, s: f32, round: f32) -> (Vec2, Vec2) {
        let (a, b) = (self.at(s - round), self.at(s + round));
        let at = self.at(s);
        ((a + b) * 0.25 + at * 0.5, (b - a).normalize_or_zero())
    }
}

#[derive(Debug, Clone, PartialEq)]
struct Vehicle {
    way: Way,
    /// Out in the fields instead of in a town.
    lane: bool,
    seed: u32,
}

#[derive(Debug, Clone, PartialEq)]
struct Ship {
    way: Way,
    /// Room for a big one.
    big: bool,
    seed: u32,
}

#[derive(Debug, Clone, Copy, PartialEq)]
struct Mill {
    at: Vec2,
    dutch: bool,
    seed: u32,
}

/// Everything that drives, sails and turns on a map.
#[derive(Debug, Clone, Default, PartialEq)]
pub(crate) struct Traffic {
    vehicles: Vec<Vehicle>,
    ships: Vec<Ship>,
    mills: Vec<Mill>,
}

fn cell(x: f32, y: f32, size: f32, native: f32, foot: f32) -> Look {
    let (w, h) = SHEET;
    Look {
        sheet: 3,
        rect: [-native / 2.0, -foot, native, native],
        uv: [x / w, y / h, (x + size) / w, (y + size) / h],
        shade: 1.5,
        shadow: None,
    }
}

/// Lands with windmills of the Dutch and northern kind, by the title of the map.
fn windmill_land(map: &Map) -> bool {
    let title = format!("{} {}", map.title, map.name).to_lowercase();
    [
        "benelux",
        "nederland",
        "netherland",
        "holland",
        "belgi",
        "german",
        "deutsch",
        "denmark",
    ]
    .iter()
    .any(|n| title.contains(n))
}

/// A walk over a net of roads that goes straight on where it can.
fn walk(
    net: &BTreeMap<(i32, i32), u8>,
    start: (i32, i32),
    most: u32,
    seed: u32,
) -> Vec<(i32, i32)> {
    const STEP: [(i32, i32); 4] = [(0, -1), (1, 0), (0, 1), (-1, 0)];
    let mut out = vec![start];
    let mut from: Option<usize> = None;
    for n in 0..most {
        let here = out[out.len() - 1];
        let arms = net.get(&here).copied().unwrap_or(0);
        let r = tile_hash(seed as usize, n as usize, 0xCA27);
        let turn = if r % 5 == 0 { 1 } else { 0 };
        let first = from.map_or(r as usize >> 8 & 3, |f| f);
        let side = if r & 0x1000 == 0 { 1 } else { 3 };
        let order = if turn == 1 {
            [side, 0, 4 - side]
        } else {
            [0, side, 4 - side]
        };
        let next = order
            .iter()
            .map(|k| (first + k) & 3)
            .chain(from.is_none().then_some((first + 2) & 3))
            .find(|&k| {
                let to = (here.0 + STEP[k].0, here.1 + STEP[k].1);
                arms & (1 << k) != 0 && !out.contains(&to)
            });
        let Some(k) = next else {
            break;
        };
        out.push((here.0 + STEP[k].0, here.1 + STEP[k].1));
        from = Some(k);
    }
    out
}

/// Only the corners of a walk.
fn corners(walk: &[(i32, i32)], shift: f32) -> Vec<Vec2> {
    let at = |p: (i32, i32)| Vec2::new(p.0 as f32 + shift, p.1 as f32 + shift);
    let mut out = vec![at(walk[0])];
    for w in walk.windows(3) {
        if (w[1].0 - w[0].0, w[1].1 - w[0].1) != (w[2].0 - w[1].0, w[2].1 - w[1].1) {
            out.push(at(w[1]));
        }
    }
    out.push(at(walk[walk.len() - 1]));
    out
}

impl Traffic {
    pub(crate) fn new(map: &Map, water: &[bool], land: &[u32]) -> Traffic {
        let mut out = Traffic::default();
        let (w, h) = (map.width as i32, map.height as i32);
        // Streets join the middles of town tiles; lanes run along the sides of fields.
        let mut streets: BTreeMap<(i32, i32), u8> = BTreeMap::new();
        let mut lanes: BTreeMap<(i32, i32), u8> = BTreeMap::new();
        let dutch = windmill_land(map);
        for y in 0..h {
            for x in 0..w {
                let code = land[(y * w + x) as usize];
                if code & 3 == TOWN {
                    streets.insert((x, y), (code >> 2 & 15) as u8);
                } else if code & 3 == FIELD {
                    for k in [0, 3] {
                        if side(code, k) != LANE {
                            continue;
                        }
                        let (to, bit) = if k == 0 {
                            ((x + 1, y), 1)
                        } else {
                            ((x, y + 1), 2)
                        };
                        *lanes.entry((x, y)).or_default() |= 1 << bit;
                        *lanes.entry(to).or_default() |= 1 << ((bit + 2) & 3);
                    }
                    let seed = tile_hash(x as usize, y as usize, 0x3111);
                    let crop = code >> 2 & 15;
                    let wanted = if dutch { 170 } else { 420 };
                    if crop < 7 && seed % wanted == 0 {
                        let level = crate::settlement::flat(map, x as usize, y as usize);
                        if level && !crate::settlement::beside_track(map, x as usize, y as usize) {
                            out.mills.push(Mill {
                                at: Vec2::new(x as f32 + 0.5, y as f32 + 0.5),
                                dutch,
                                seed,
                            });
                        }
                    }
                }
            }
        }
        for (net, lane, every, most) in [(&streets, false, 6, 14), (&lanes, true, 11, 30)] {
            for &(x, y) in net.keys() {
                let seed = tile_hash(x as usize, y as usize, 0xCA26 + u32::from(lane));
                if seed % every != 0 {
                    continue;
                }
                let steps = walk(net, (x, y), most, seed);
                if steps.len() >= 4 {
                    out.vehicles.push(Vehicle {
                        way: Way::new(corners(&steps, if lane { 0.0 } else { 0.5 }), false),
                        lane,
                        seed,
                    });
                }
            }
        }
        // Ships go round on open water, clear of every shore.
        let open = |p: Vec2| {
            let (x, y) = (p.x.floor() as i32, p.y.floor() as i32);
            (-1..=1).all(|dy| {
                (-1..=1).all(|dx| {
                    let (x, y) = (x + dx, y + dy);
                    x >= 0 && y >= 0 && x < w && y < h && water[(y * w + x) as usize]
                })
            })
        };
        for cy in 0..=(h - 1) / SEA {
            for cx in 0..=(w - 1) / SEA {
                let seed = tile_hash(cx as usize, cy as usize, 0x5EA5);
                if seed % 100 >= 80 {
                    continue;
                }
                let r = |n| unit(seed, n, 0x5EA6);
                let tries = (0..12u32).find_map(|n| {
                    let size = 7.5 - 0.5 * n as f32;
                    let a = size * (0.75 + 0.25 * r(n * 4));
                    let b = size * (0.55 + 0.45 * r(n * 4 + 1));
                    let c = a.min(b) * 0.55;
                    let middle = Vec2::new(
                        (cx as f32 + 0.2 + 0.6 * r(n * 4 + 2)) * SEA as f32,
                        (cy as f32 + 0.2 + 0.6 * r(n * 4 + 3)) * SEA as f32,
                    );
                    // Eight straight courses, so that the ship lies the way it sails.
                    let mut points: Vec<Vec2> = [
                        (a, b - c),
                        (a - c, b),
                        (c - a, b),
                        (-a, b - c),
                        (-a, c - b),
                        (c - a, -b),
                        (a - c, -b),
                        (a, c - b),
                    ]
                    .iter()
                    .map(|&(x, y)| middle + Vec2::new(x, y))
                    .collect();
                    if seed & 0x100 != 0 {
                        points.reverse();
                    }
                    points.push(points[0]);
                    let way = Way::new(points, true);
                    let steps = (way.length() * 2.0) as u32;
                    (0..steps)
                        .all(|k| open(way.at(k as f32 * 0.5)))
                        .then_some((way, size > 4.0))
                });
                if let Some((way, big)) = tries {
                    out.ships.push(Ship { way, big, seed });
                }
            }
        }
        out
    }

    pub(crate) fn figures(
        &self,
        clock: LifeClock,
        ground: bool,
        (right, forward): (Vec2, Vec2),
        inside: &impl Fn(f32, f32, f32) -> bool,
        out: &mut Vec<Figure>,
    ) {
        for m in &self.mills {
            if inside(m.at.x, m.at.y, 1.5) {
                m.figures(clock, right, forward, out);
            }
        }
        for s in &self.ships {
            if inside(s.way.points[0].x, s.way.points[0].y, 17.0) {
                out.extend(
                    s.figure(clock, right, forward)
                        .filter(|f| inside(f.x, f.y, 1.0)),
                );
            }
        }
        if ground {
            let mut left = MOST;
            for v in &self.vehicles {
                let reach = v.way.length();
                if left > 0 && inside(v.way.points[0].x, v.way.points[0].y, reach) {
                    let f = v.figure(clock, right, forward);
                    if inside(f.x, f.y, 0.5) {
                        out.push(f);
                        left -= 1;
                    }
                }
            }
        }
    }

    #[cfg(test)]
    pub(crate) fn count(&self) -> [usize; 5] {
        let lanes = self.vehicles.iter().filter(|v| v.lane).count();
        let dutch = self.mills.iter().filter(|m| m.dutch).count();
        [
            self.vehicles.len() - lanes,
            lanes,
            self.ships.len(),
            dutch,
            self.mills.len() - dutch,
        ]
    }
}

impl Vehicle {
    /// What drives here in this year: first row and speed in tiles a second.
    fn kind(&self, year: u16) -> (u32, f32) {
        let r = unit(self.seed, 1, 0xCA28);
        // Each driver changes over in a year of his own.
        let year = i32::from(year) - (unit(self.seed, 2, 0xCA28) * 24.0) as i32;
        let (row, speed) = match (self.lane, year) {
            (false, ..1900) => (if r < 0.6 { CART } else { COACH }, 0.13),
            (true, ..1915) => (if r < 0.5 { HAY } else { CART }, 0.11),
            (_, ..1935) => (if r < 0.6 { CAR20 } else { TRUCK30 }, 0.24),
            (false, _) if r < 0.2 => (BUS, 0.28),
            (_, _) if r < 0.45 => (TRUCK60, 0.28),
            _ => (CAR50 + u32::from(r < 0.72), 0.36),
        };
        (row, speed * (0.85 + 0.3 * unit(self.seed, 3, 0xCA28)))
    }

    fn figure(&self, clock: LifeClock, right: Vec2, forward: Vec2) -> Figure {
        let (row, speed) = self.kind(clock.year);
        let drive = self.way.length() / speed;
        let round = 2.0 * (drive + REST);
        let t = (clock.seconds + unit(self.seed, 4, 0xCA28) * round) % round;
        let (t, back) = if t < drive + REST {
            (t, false)
        } else {
            (t - drive - REST, true)
        };
        let gone = t.min(drive) * speed;
        let s = if back { self.way.length() - gone } else { gone };
        let (at, mut way) = self.way.round(s, 0.07);
        if back {
            way = -way;
        }
        // At the end it turns round on the spot, just before it sets off again.
        let turned = ((t - drive - REST + TURN) / TURN).clamp(0.0, 1.0);
        let way = Vec2::from_angle(turned * std::f32::consts::PI).rotate(way);
        let aside = Vec2::new(-way.y, way.x) * if self.lane { 0.016 } else { 0.036 };
        let at = at + aside;
        let step = if row < CAR20 && t < drive {
            (gone * 18.0) as u32 & 3
        } else {
            0
        };
        let row = row + step;
        let dir = u32::from(heading(way, right, forward));
        let mut look = cell(
            ((row % 2 * 8 + dir) * 176) as f32,
            (row / 2 * 176) as f32,
            176.0,
            44.0,
            28.0,
        );
        look.shadow = Some(0.72);
        Figure::new(at, look)
    }
}

impl Ship {
    fn figure(&self, clock: LifeClock, right: Vec2, forward: Vec2) -> Option<Figure> {
        let r = unit(self.seed, 1, 0x5EA7);
        let year = clock.year;
        let row = if self.big && r < 0.62 {
            match year {
                ..1850 => TALL,
                1850..1900 if r < 0.31 => TALL,
                ..1938 => STEAMER,
                _ => FREIGHTER,
            }
        } else if r < 0.8 {
            SMACK
        } else {
            BARGE
        };
        let speed = 0.09 + 0.05 * unit(self.seed, 2, 0x5EA7);
        let s = clock.seconds * speed + unit(self.seed, 3, 0x5EA7) * self.way.length();
        let (at, way) = self.way.round(s, 0.3);
        let dir = u32::from(heading(way, right, forward));
        let look = cell(
            (dir * 240) as f32,
            (1584 + row * 240) as f32,
            240.0,
            96.0,
            66.0,
        );
        Some(Figure::new(at, look))
    }
}

impl Mill {
    fn figures(&self, clock: LifeClock, right: Vec2, forward: Vec2, out: &mut Vec<Figure>) {
        // Wind pumps came to the farms in the seventies.
        if !self.dutch && clock.year < 1870 {
            return;
        }
        // All of a land stand in the same wind.
        let dir = heading(Vec2::NEG_X, right, forward) | 1;
        let k = u32::from(dir / 2);
        let turn = unit(self.seed, 1, 0x3112);
        let ((mut body, wheel), hub) = if self.dutch {
            let frame = (clock.seconds * (6.0 + 2.5 * turn) + turn * 64.0) as u32 % 16;
            let i = k * 16 + frame;
            (
                (
                    cell(
                        (1920 + k % 2 * 288) as f32,
                        (1584 + k / 2 * 288) as f32,
                        288.0,
                        96.0,
                        80.0,
                    ),
                    cell(
                        (i % 14 * 192) as f32,
                        (2784 + i / 14 * 192) as f32,
                        192.0,
                        64.0,
                        32.0,
                    ),
                ),
                [3.45 * 4.0, 11.2 * 4.0],
            )
        } else {
            let frame = (clock.seconds * (9.0 + 4.0 * turn)) as u32 % 6;
            let i = k * 6 + frame;
            (
                (
                    cell(
                        (2496 + k % 2 * 160) as f32,
                        (1584 + k / 2 * 160) as f32,
                        160.0,
                        40.0,
                        34.0,
                    ),
                    cell(
                        (1920 + i % 9 * 96) as f32,
                        (2160 + i / 9 * 96) as f32,
                        96.0,
                        24.0,
                        12.0,
                    ),
                ),
                [0.65 * 3.0, 9.1 * 3.0],
            )
        };
        let angle = f32::from(dir) * FRAC_PI_4;
        body.shadow = Some(if self.dutch { 0.95 } else { 0.98 });
        out.push(Figure::new(self.at, body));
        let mut sails = Figure::new(self.at, wheel);
        sails.look.rect[0] += hub[0] * angle.sin();
        sails.look.rect[1] -= hub[0] * angle.cos() * 0.5 + hub[1] * 0.866;
        sails.nudge = if angle.cos() > 0.0 { 0.01 } else { -0.01 };
        out.push(sails);
    }
}

/// Top of the chimney in the pictures of a building, as fractions of their size, by view.
/// The last value: black smoke of a works (0), pale smoke or steam (1), a kitchen fire (2).
type Chimney = (&'static str, [(f32, f32); 4], u8);
#[rustfmt::skip]
const CHIMNEYS: [Chimney; 19] = [
    ("steel", [(0.955, 0.19), (0.627, 0.01), (0.385, 0.33), (0.935, 0.17)], 0),
    ("chem_", [(0.565, 0.01), (0.13, 0.05), (0.375, 0.42), (0.873, 0.14)], 1),
    ("paper", [(0.082, 0.01), (0.47, 0.20), (0.935, 0.01), (0.53, 0.01)], 1),
    ("baker", [(0.68, 0.01), (0.295, 0.01), (0.345, 0.07), (0.70, 0.03)], 1),
    ("distl", [(0.215, 0.01), (0.25, 0.01), (0.775, 0.01), (0.79, 0.01)], 1),
    ("alum_", [(0.27, 0.01), (0.135, 0.25), (0.895, 0.245), (0.72, 0.01)], 1),
    ("tiref", [(0.51, 0.02), (0.13, 0.29), (0.56, 0.50), (0.845, 0.22)], 0),
    ("toold", [(0.44, 0.01), (0.128, 0.20), (0.875, 0.20), (0.86, 0.12)], 0),
    ("sugar", [(0.855, 0.225), (0.80, 0.01), (0.135, 0.01), (0.22, 0.24)], 1),
    ("meatp", [(0.87, 0.12), (0.64, 0.01), (0.15, 0.01), (0.375, 0.27)], 0),
    ("dproc", [(0.905, 0.01), (0.10, 0.01), (0.125, 0.27), (0.88, 0.27)], 1),
    ("housa", [(0.27, 0.10), (0.74, 0.10), (0.735, 0.01), (0.277, 0.01)], 2),
    ("housb", [(0.54, 0.035), (0.47, 0.035), (0.555, 0.035), (0.535, 0.04)], 2),
    ("housc", [(0.50, 0.01), (0.505, 0.01), (0.50, 0.01), (0.505, 0.01)], 2),
    ("housd", [(0.40, 0.015), (0.55, 0.015), (0.34, 0.015), (0.66, 0.015)], 2),
    ("housg", [(0.225, 0.01), (0.76, 0.01), (0.23, 0.01), (0.76, 0.01)], 2),
    ("th1ab", [(0.66, 0.02), (0.31, 0.03), (0.70, 0.02), (0.305, 0.02)], 2),
    ("th3ab", [(0.48, 0.12), (0.50, 0.14), (0.50, 0.12), (0.51, 0.12)], 2),
    ("ret1b", [(0.47, 0.05), (0.54, 0.05), (0.53, 0.40), (0.47, 0.40)], 2),
];

/// A chimney that smokes.
#[derive(Debug, Clone, Copy, PartialEq)]
pub(crate) struct Vent {
    /// Where its building is anchored, and the mouth from there in native pixels, y down.
    pub pos: [f32; 3],
    pub mouth: Vec2,
    pub tone: u8,
    pub seed: u32,
    pub key: f32,
}

/// The chimney of the picture `name` (`housa.r2`) drawn at `rect`, if it is in use.
pub(crate) fn vent(name: &str, pos: [f32; 3], rect: [f32; 4], key: f32) -> Option<Vent> {
    let (stem, view) = name.split_once(".r")?;
    let view: usize = view.parse().ok()?;
    let (_, tops, tone) = CHIMNEYS.iter().find(|c| c.0 == stem)?;
    let (u, v) = *tops.get(view)?;
    let seed = tile_hash((pos[0] * 16.0) as usize, (pos[2] * 16.0) as usize, 0xF1BE);
    // Not every kitchen has the fire on.
    if *tone == 2 && seed % 7 > 1 {
        return None;
    }
    Some(Vent {
        pos,
        mouth: Vec2::new(rect[0] + u * rect[2], rect[1] + v * rect[3]),
        tone: *tone,
        seed,
        key,
    })
}

impl Vent {
    /// The puffs over the chimney: place and size from the anchor, and part of the sheet.
    pub(crate) fn puffs(
        &self,
        seconds: f32,
        swell: f32,
    ) -> impl Iterator<Item = ([f32; 4], [f32; 4])> + '_ {
        let house = self.tone == 2;
        let (n, life, rise, from, to) = if house {
            (7, 6.5, 19.0, 1.4, 7.0)
        } else {
            (9, 8.5, 46.0, 3.6, 19.0)
        };
        let life = life * (0.9 + 0.2 * unit(self.seed, 0, 0xF1C0));
        (0..n).map(move |k| {
            let t = seconds / life + (k as f32 + unit(self.seed, 1, 0xF1C0)) / n as f32;
            let (turn, age) = (t as u32, t.fract());
            let r = |i| unit(self.seed.wrapping_add(k * 31), turn * 4 + i, 0xF1C1);
            let size = (from + (to - from) * age.powf(0.8)) * swell;
            // Up at first, then along with the wind.
            let up = rise * (1.0 - (1.0 - age).powf(1.7));
            let x = self.mouth.x + rise * 0.75 * age * age + (r(0) - 0.5) * size * 0.5;
            let y = self.mouth.y - up * (0.92 + 0.16 * r(1));
            let step = ((age * 6.0) as u32).min(5);
            let column = if self.tone == 0 { step } else { 6 + step };
            let look = cell((1920 + column * 64) as f32, 2448.0, 64.0, 1.0, 0.0);
            ([x - size / 2.0, y - size / 2.0, size, size], look.uv)
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn clock(seconds: f32, year: u16) -> LifeClock {
        LifeClock { seconds, year }
    }

    fn street() -> Vehicle {
        let arms = |x| {
            if x == 0 {
                2
            } else if x == 11 {
                8
            } else {
                10
            }
        };
        let net = (0..12).map(|x| ((x, 3), arms(x))).collect();
        let steps = walk(&net, (0, 3), 14, 5);
        assert_eq!(steps.len(), 12);
        Vehicle {
            way: Way::new(corners(&steps, 0.5), false),
            lane: false,
            seed: 77,
        }
    }

    #[test]
    fn vehicles_keep_to_the_road_and_never_jump() {
        let v = street();
        for year in [1850, 1925, 1990] {
            let mut before: Option<Figure> = None;
            for k in 0..20_000 {
                let f = v.figure(clock(k as f32 * 0.016, year), Vec2::X, Vec2::NEG_Y);
                assert!((f.y - 3.5).abs() < 0.05 && (0.4..11.6).contains(&f.x));
                if let Some(b) = before {
                    assert!(Vec2::new(f.x - b.x, f.y - b.y).length() < 0.02, "{k}");
                }
                before = Some(f);
            }
        }
    }

    #[test]
    fn horses_make_way_for_motors() {
        let v = street();
        assert!(v.kind(1850).0 < CAR20);
        assert!((CAR20..CAR50).contains(&v.kind(1928).0));
        assert!(v.kind(1990).0 >= CAR50);
    }

    #[test]
    fn every_chimney_lies_in_its_picture_and_smokes_upwards() {
        for (stem, tops, _) in CHIMNEYS {
            for (view, (u, v)) in tops.into_iter().enumerate() {
                assert!((0.0..1.0).contains(&u) && (0.0..=0.5).contains(&v));
                let name = format!("{stem}.r{view}");
                assert!(crate::replacements::exact(&name).is_some(), "{name}");
            }
        }
        let vent = Vent {
            pos: [4.0, 0.0, 4.0],
            mouth: Vec2::new(5.0, -40.0),
            tone: 0,
            seed: 3,
            key: 0.0,
        };
        for (r, uv) in vent.puffs(12.3, 1.0) {
            assert!(r[1] + r[3] / 2.0 <= -39.9 && r[1] > -110.0);
            assert!(uv.iter().all(|v| (0.0..=1.0).contains(v)));
        }
    }

    #[test]
    fn a_ship_stays_on_open_water() {
        let mut water = vec![true; 60 * 60];
        for y in 0..60 {
            for x in 0..60 {
                if x < 25 || (x / 7 + y / 7) % 5 == 0 {
                    water[y * 60 + x] = false;
                }
            }
        }
        let map = Map {
            version: 0x233C,
            name: String::new(),
            title: String::new(),
            width: 60,
            height: 60,
            tiles: Vec::new(),
            elevation: vec![0; 61 * 61],
        };
        let t = Traffic::new(&map, &water, &vec![0; 60 * 60]);
        assert!(!t.ships.is_empty());
        for s in &t.ships {
            for k in 0..500 {
                let f = s
                    .figure(clock(k as f32, 1900), Vec2::X, Vec2::NEG_Y)
                    .unwrap();
                assert!(water[f.y as usize * 60 + f.x as usize]);
            }
        }
    }
}
