//! Everything the renderer needs from a map: the textured terrain mesh, the texture stacks and the
//! list of sprites to place (trees, houses, industries, stations). The scene is pure data; the
//! GPU upload lives in `renderer.rs`.

use std::sync::Arc;

use glam::Vec2;
use rt2_formats::map::{Map, Save};
use rt2_formats::terrain::{GameRng, TerrainGrid, TileBytes, WATER_CLASS, tables};

use crate::assets::{GameAssets, LoadedBank, NATURAL_SHADE, RgbaImage};
use crate::atlas::{Atlas, bake_with_art};
use crate::bridges::{self, Structure};
use crate::camera::Camera;
use crate::ground_map::{cell_look, tile_hash, track_record};
use crate::mesh::{TerrainMesh, TileLook, height_scale, surface_elevation};
use crate::textures::{TRACK_DOUBLE_BASE, TerrainTextures};

/// Resolves the `BankKind::Station` stem for a station of `size` (0..3), `orient` (0..8) and
/// `style` (0..6).
pub fn station_bank_stem(size: usize, orient: usize, style: usize) -> Option<String> {
    let idx = size.checked_mul(8)?.checked_add(orient)?;
    if idx >= 24 {
        return None;
    }
    let name = BUILDING_NAMES.get(idx)?;
    let mut s: Vec<char> = name.chars().collect();
    let ch = STATION_STYLES.get(style).copied().unwrap_or('V');
    s[2] = if ch == 'B' { 'V' } else { ch };
    Some(s.into_iter().collect())
}

/// The bank name of building shape `idx`; none for stations and unknown shapes.
pub(crate) fn building_stem(idx: usize) -> Option<&'static str> {
    BUILDING_NAMES.get(idx).copied().filter(|_| idx >= 24)
}

/// Building names by `building_type_table` index (`0x5457e8`, `sprite-catalog.md` section 7). The
/// first 24 entries are the station designs `sta10..sta37`.
const BUILDING_NAMES: [&str; 122] = [
    "sta10", "sta11", "sta12", "sta13", "sta14", "sta15", "sta16", "sta17", "sta20", "sta21",
    "sta22", "sta23", "sta24", "sta25", "sta26", "sta27", "sta30", "sta31", "sta32", "sta33",
    "sta34", "sta35", "sta36", "sta37", "lumbr", "housa", "housb", "housc", "housd", "house",
    "housf", "housg", "housh", "grain", "grain", "grain", "grain", "auto_", "textl", "sheep",
    "paper", "oilrf", "nuker", "fertl", "dproc", "dfarm", "meatp", "gravl", "cottn", "cottn",
    "cottn", "cottn", "cmine", "chem_", "cemnt", "caner", "baker", "steel", "tiref", "toold",
    "alum_", "cattl", "coffe", "coffe", "coffe", "coffe", "elect", "landf", "loggi", "oilwl",
    "prodc", "prodc", "prodc", "prodc", "rubbr", "rubbr", "rubbr", "rubbr", "uran_", "sugar",
    "sugar", "sugar", "sugar", "baux_", "port_", "port_", "port_", "port_", "imine", "geoc_",
    "th1ab", "th1ac", "th2ca", "th2cb", "th3ab", "th3ac", "th4ba", "th4bc", "com1a", "com1b",
    "com2b", "com2c", "com3a", "com3b", "com4a", "com4c", "ret1a", "ret1b", "ret2b", "ret2c",
    "ret3a", "ret3b", "ret4a", "ret4c", "distl", "barrk", "depot", "munit", "weapf", "airpt",
    "airpn", "airps",
];

/// Tree banks by vegetation class slot, in `0x536450` order (`sprite-catalog.md` section 1).
const TREE_BANKS: [&str; 12] = [
    "treoak_", "trepine", "scrub__", "trepalm", "trecact", "trebrus", "tremesq", "trerfor",
    "treswam", "treprod", "trerubb", "trecoff",
];

/// Station art style letters, indexed by byte `+0x52` of the object record (`0x4093e0`:
/// `"VCMTBK"[record[0x52]]` replaces the third character of the `staNN` name). `B` has no art in
/// the game; the viewer falls back to `V` for it.
const STATION_STYLES: [char; 6] = ['V', 'C', 'M', 'T', 'B', 'K'];

/// Tree species for a tile's vegetation class (`tile.flags2 & 0xf`).
///
/// PROVISIONAL: the species -> vegetation class association was not read from the executable
/// (`sprite-catalog.md` section 5, open); this follows density and climate seen in the maps.
// TODO(sprite-catalog.md section 5): replace once the class -> species table is decoded.
fn tree_bank_for(class: u8, hash: u32) -> Option<&'static str> {
    Some(match class {
        1 => TREE_BANKS[0],
        2 => TREE_BANKS[1],
        3 => {
            if hash & 4 == 0 {
                TREE_BANKS[0]
            } else {
                TREE_BANKS[1]
            }
        }
        4 => TREE_BANKS[3],
        5 => TREE_BANKS[4],
        6 => TREE_BANKS[2],
        7 => TREE_BANKS[6],
        8 => TREE_BANKS[5],
        9 => TREE_BANKS[7],
        _ => return None,
    })
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum BankKind {
    /// `bn{rot}{name}.imb`, falling back to the animated `bl{rot}{name}.imb`.
    Building,
    /// `bl{rot}st{style}{NN}.imb`.
    Station,
    /// `{name}{rot}.imb`.
    Tree,
    /// `bridge0{rot+1}.imb`: river bridges.
    Bridge,
    /// `arch{rot+1}.imb` and `ends{rot+1}.imb`: stone bridges over open water.
    Span,
    /// `electtw{rot+1}.imb`: masts of electrified track.
    Mast,
    /// `cr{rot+1}{name}.imb` (`sprite-catalog.md` section 8): engines, tenders and wagons.
    Vehicle,
    /// `SMOKE.imb` (no rotation digit; `sprite-catalog.md` section 3, `trains.md` 10.6).
    Smoke,
}

/// Frame stride of the flattened smoke bank (`record * SMOKE_GROUPS + frame`; the records of
/// `SMOKE.imb` hold 12 images in group 0).
pub const SMOKE_GROUPS: usize = 16;

/// One sprite bank family; the file depends on the view rotation (`rot + 1` digit, section 2.3).
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct BankSpec {
    pub kind: BankKind,
    pub stem: String,
    /// Palette (shade level) of the bank used to colour the sprite.
    pub shade: usize,
}

impl BankSpec {
    /// Candidate file names for a view rotation, best first.
    pub fn file_names(&self, rotation: u8) -> Vec<String> {
        let d = rotation % 4 + 1;
        match self.kind {
            BankKind::Building => vec![
                format!("bn{d}{}.imb", self.stem),
                format!("bl{d}{}.imb", self.stem),
            ],
            BankKind::Station => vec![format!("bl{d}{}.imb", self.stem)],
            BankKind::Tree | BankKind::Bridge | BankKind::Span | BankKind::Mast => {
                vec![format!("{}{d}.imb", self.stem)]
            }
            BankKind::Vehicle => vec![format!("cr{d}{}.imb", self.stem)],
            BankKind::Smoke => vec![format!("{}.imb", self.stem)],
        }
    }
}

/// Which graphics setting draws a placement.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum Shown {
    #[default]
    Always,
    /// Scenery added by the enhanced graphics.
    Enhanced,
    /// What that scenery replaces (trees where houses stand).
    Classic,
}

/// Where a building stands that covers several tiles.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Spot {
    /// The front tile of each view rotation, on which the original sprites are anchored
    /// (`+0x0a` and `+0x12` of the object record, world-growth.md 4.5).
    pub fronts: [[f32; 3]; 4],
    /// Our own station pictures are anchored on the middle of the platform instead.
    pub middle: Option<[f32; 3]>,
}

/// Front tile of a station for each view rotation, relative to its own tile.
pub(crate) fn station_front(size: usize, orient: usize, rotation: usize) -> (i32, i32) {
    const FRONTS: [[[(i32, i32); 4]; 4]; 2] = [
        [
            [(1, 0), (0, 0), (0, 0), (1, 0)],
            [(1, 1), (0, 1), (-1, 0), (0, 0)],
            [(0, 1), (0, 1), (0, 0), (0, 0)],
            [(1, 0), (0, 1), (0, 0), (1, -1)],
        ],
        [
            [(2, 0), (-1, 0), (-1, 0), (2, 0)],
            [(1, 1), (0, 1), (-1, -1), (0, -1)],
            [(0, 2), (0, 2), (0, -1), (0, -1)],
            [(1, 0), (-1, 1), (-1, 0), (1, -1)],
        ],
    ];
    match size {
        1 | 2 => FRONTS[size - 1][orient % 4][rotation % 4],
        _ => (0, 0),
    }
}

/// Middle of a station along its track, relative to the middle of its own tile.
pub(crate) fn station_middle(size: usize, orient: usize) -> (f32, f32) {
    match (size, orient % 4) {
        (1 | 2, 0) => (0.5, 0.0),
        (1 | 2, 2) => (0.0, 0.5),
        (1, 1) => (0.25, 0.25),
        (1, 3) => (0.25, -0.25),
        _ => (0.0, 0.0),
    }
}

/// A sprite anchored on the ground.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Placement {
    pub bank: u32,
    /// Variant selector: the record used is `variant % record_count` for a tree, `variant` itself
    /// for bridges, spans and masts.
    pub variant: u32,
    /// World position of the anchor: x east, height (world units), z south.
    pub pos: [f32; 3],
    /// Draw size relative to the original sprite.
    pub scale: f32,
    pub shown: Shown,
    /// Index in [`SpritePlan::spots`] of a building that covers several tiles.
    pub spot: Option<u32>,
}

#[derive(Debug, Clone, Default, PartialEq)]
pub struct SpritePlan {
    pub banks: Vec<BankSpec>,
    pub placements: Vec<Placement>,
    pub spots: Vec<Spot>,
    /// Bank of each vehicle type (`vehicle_type_table` index), for the live layer.
    pub vehicle_banks: Vec<Option<u32>>,
    /// Bank of the smoke puffs.
    pub smoke_bank: Option<u32>,
    /// Height of the track on each tile of a bridge over open water, by view rotation.
    pub decks: std::collections::HashMap<(usize, usize), [f32; 4]>,
    /// Fields, streets and yards of every tile (`land.rs`); empty without a save.
    pub land: Vec<u32>,
    /// Animals, birds and people of the enhanced graphics.
    pub(crate) life: crate::life::Life,
}

/// One sprite instance as the GPU reads it.
#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, bytemuck::Pod, bytemuck::Zeroable)]
pub struct Instance {
    pub pos: [f32; 3],
    pub shade: f32,
    /// `[x, y, w, h]` at native scale relative to the anchor (y down).
    pub rect: [f32; 4],
    /// `[u0, v0, u1, v1]` in the atlas.
    pub uv: [f32; 4],
}

type ArtVariant = (usize, Option<[f32; 4]>);
type StructureArt = std::collections::HashMap<(u32, u32), Option<(usize, [f32; 4])>>;

/// Small placement metadata retained with the GPU atlas. No decoded pixels survive upload.
pub(crate) struct SpriteLayout {
    lookup: Vec<Vec<Option<usize>>>,
    shadow_index: usize,
    replacements: Vec<Vec<ArtVariant>>,
    /// File name of every picture in use, by atlas entry.
    names: std::collections::HashMap<usize, &'static str>,
    own: StructureArt,
    visible: std::collections::HashMap<usize, [f32; 3]>,
    entries: Vec<Option<crate::atlas::AtlasEntry>>,
}

pub(crate) struct PlacedSprites {
    pub instances: Vec<Instance>,
    pub behind: Vec<f32>,
    pub shadows: Vec<Instance>,
    pub bank_records: Vec<Vec<Option<crate::atlas::AtlasEntry>>>,
    pub vents: Vec<crate::traffic::Vent>,
}

/// Sprites of one view rotation: baked atlas plus instances (unsorted).
pub struct RotationSprites {
    pub atlas: Atlas,
    pub instances: Vec<Instance>,
    /// How far behind its anchor each instance stands, in tiles away from the viewer. The anchor of
    /// a large building lies near its front corner; the order of drawing needs its middle.
    pub behind: Vec<f32>,
    /// Ground shadows of trees, drawn before every sprite.
    pub shadows: Vec<Instance>,
    /// Atlas entry of every record of every bank (`[bank][record]`); the live layer (vehicles,
    /// smoke) picks its sprites here. Smoke records are flattened `record * SMOKE_GROUPS + frame`.
    pub bank_records: Vec<Vec<Option<crate::atlas::AtlasEntry>>>,
}

/// A soft elliptical shadow, premultiplied black. The original darkens the ground beside each
/// tree towards the lower left (seen in the game itself; the shadow is not part of the sprite
/// banks: group 1 of a tree record is a sparse rim layer, not a shadow).
fn shadow_image() -> RgbaImage {
    const W: usize = 72;
    const H: usize = 26;
    let mut rgba = vec![0u8; W * H * 4];
    for y in 0..H {
        for x in 0..W {
            let dx = (x as f32 + 0.5 - W as f32 / 2.0) / (W as f32 / 2.0);
            let dy = (y as f32 + 0.5 - H as f32 / 2.0) / (H as f32 / 2.0);
            let d = (dx * dx + dy * dy).sqrt();
            let a = ((1.0 - d) * 1.6).clamp(0.0, 1.0) * 0.6;
            rgba[(y * W + x) * 4 + 3] = (a * 255.0) as u8;
        }
    }
    RgbaImage {
        width: W,
        height: H,
        // Centre of the ellipse sits a little to the lower left of the trunk.
        x: -(W as i32) / 2 - 18,
        y: -(H as i32) / 2 + 5,
        rgba,
    }
}

/// Pixels of one tile diagonal at native scale: across the screen, and up it.
const DIAGONAL_PX: Vec2 = Vec2::new(90.51, 45.25);

/// The ground a building covers: a diamond, in native pixels from the anchor (y down).
#[derive(Debug, Clone, Copy, PartialEq)]
struct Footprint {
    centre: Vec2,
    half_width: f32,
}

impl Footprint {
    /// From the visible part of a sprite (`[left, right, bottom]` as fractions of the image).
    fn new(rect: [f32; 4], visible: [f32; 3]) -> Footprint {
        let [left, right, bottom] = visible;
        let half_width = (right - left) * rect[2] / 2.0;
        Footprint {
            centre: Vec2::new(
                rect[0] + (left + right) / 2.0 * rect[2],
                rect[1] + bottom * rect[3] - half_width / 2.0,
            ),
            half_width,
        }
    }

    /// Whether a point (native pixels from the anchor) lies within `margin` times the diamond.
    fn contains(&self, p: Vec2, margin: f32) -> bool {
        let d = (p - self.centre).abs();
        d.x + 2.0 * d.y < self.half_width * margin
    }
}

/// Visible part of a picture: `[left, right, bottom]` as fractions of its size.
fn visible_part(img: &RgbaImage) -> [f32; 3] {
    let (mut left, mut right, mut bottom) = (img.width, 0, 0);
    for (i, px) in img.rgba.chunks_exact(4).enumerate() {
        if px[3] > 60 {
            let (x, y) = (i % img.width, i / img.width);
            left = left.min(x);
            right = right.max(x + 1);
            bottom = bottom.max(y + 1);
        }
    }
    if right == 0 {
        return [0.0, 1.0, 1.0];
    }
    [
        left as f32 / img.width as f32,
        right as f32 / img.width as f32,
        bottom as f32 / img.height as f32,
    ]
}

/// Trees right beside the line are drawn this small in the enhanced graphics, so that they do not
/// hide the trains and platforms.
const LINESIDE_SCALE: f32 = 0.55;

/// The new houses are drawn taller than the originals; this keeps them within the same height, so
/// that they do not cover the line behind them.
const HOUSE_ART_SCALE: f32 = 0.84;

impl SpritePlan {
    /// River bridges, stone bridges over open water and the masts of electrified track.
    fn track_structures(&mut self, map: &Map, save: &Save) {
        for y in 0..map.height {
            for x in 0..map.width {
                if map.tile(x, y).track() == 0 {
                    continue;
                }
                let middle = |height: f32| [x as f32 + 0.5, height, y as f32 + 0.5];
                match bridges::structure(map, save, x, y) {
                    Some(Structure::Bridge { record, height }) => {
                        let at = [middle(height); 4];
                        self.structure(BankKind::Bridge, "bridge0", record, at);
                        self.structure(BankKind::Bridge, "bridge0", record + 1, at);
                    }
                    Some(Structure::Span { end, record, decks }) => {
                        self.decks.insert((x, y), decks);
                        let stem = if end { "ends" } else { "arch" };
                        self.structure(BankKind::Span, stem, record, decks.map(middle));
                    }
                    Some(Structure::Approach) => {}
                    None => {
                        let Some((axis, double)) = bridges::mast(map, save, x, y) else {
                            continue;
                        };
                        let at = [middle(surface_elevation(map, x, y, 0.5, 0.5)); 4];
                        if double {
                            self.structure(BankKind::Mast, "electtw", 5 + 2 * axis, at);
                            self.structure(BankKind::Mast, "electtw", 4 + 2 * axis, at);
                        } else {
                            self.structure(BankKind::Mast, "electtw", axis, at);
                        }
                    }
                }
            }
        }
    }

    fn structure(&mut self, kind: BankKind, stem: &str, record: u32, fronts: [[f32; 3]; 4]) {
        let bank = self.bank(BankSpec {
            kind,
            stem: stem.to_string(),
            shade: 0,
        });
        let spot = Some(self.spots.len() as u32);
        self.spots.push(Spot {
            fronts,
            middle: None,
        });
        self.placements.push(Placement {
            bank,
            variant: record,
            pos: fronts[0],
            scale: 1.0,
            shown: Shown::Always,
            spot,
        });
    }

    fn bank(&mut self, spec: BankSpec) -> u32 {
        if let Some(i) = self.banks.iter().position(|b| *b == spec) {
            return i as u32;
        }
        self.banks.push(spec);
        self.banks.len() as u32 - 1
    }

    /// Small trees in the orchards, and now and then one in the hedges between the fields.
    fn hedgerow_trees(&mut self, map: &Map) {
        for y in 0..map.height {
            for x in 0..map.width {
                let land = self.land[y * map.width + x];
                let h = tile_hash(x, y, 0x7EE4);
                if crate::land::orchard(land) {
                    for i in 0..4 {
                        let (fx, fy) = (0.25 + 0.5 * (i & 1) as f32, 0.25 + 0.5 * (i >> 1) as f32);
                        self.small_tree(map, (x, y), (fx, fy), h >> (3 * i), 0.36);
                    }
                    continue;
                }
                // North and west only: the other two sides belong to the neighbours.
                let k = if h & 1 == 0 { 0 } else { 3 };
                if land & 3 != crate::land::FIELD
                    || crate::land::side(land, k) != crate::land::HEDGE
                    || (h >> 1) % 5 > 1
                {
                    continue;
                }
                let along = 0.15 + 0.7 * ((h >> 8) & 0xff) as f32 / 255.0;
                let (fx, fy) = if k == 0 { (along, 0.02) } else { (0.02, along) };
                let scale = 0.45 + 0.35 * ((h >> 20) & 0xff) as f32 / 255.0;
                self.small_tree(map, (x, y), (fx, fy), h >> 16, scale);
            }
        }
    }

    fn small_tree(
        &mut self,
        map: &Map,
        (x, y): (usize, usize),
        (fx, fy): (f32, f32),
        variant: u32,
        scale: f32,
    ) {
        let bank = self.bank(BankSpec {
            kind: BankKind::Tree,
            stem: TREE_BANKS[0].to_string(),
            shade: NATURAL_SHADE,
        });
        self.placements.push(Placement {
            bank,
            variant,
            pos: [
                x as f32 + fx,
                surface_elevation(map, x, y, fx, fy),
                y as f32 + fy,
            ],
            scale,
            shown: Shown::Enhanced,
            spot: None,
        });
    }

    /// Plan trees and, with a save, the buildings of the object pool.
    pub fn build(
        map: &Map,
        save: Option<&Save>,
        water: &[bool],
        ground: &[u8],
        vehicle_names: &[String],
    ) -> SpritePlan {
        let mut plan = SpritePlan::default();
        if save.is_some() {
            for name in vehicle_names {
                let b = (name.len() == 5).then(|| {
                    plan.bank(BankSpec {
                        kind: BankKind::Vehicle,
                        stem: name.clone(),
                        shade: 0,
                    })
                });
                plan.vehicle_banks.push(b);
            }
            plan.smoke_bank = Some(plan.bank(BankSpec {
                kind: BankKind::Smoke,
                stem: "SMOKE".into(),
                shade: NATURAL_SHADE,
            }));
        }
        let scenery = save.map_or_else(Default::default, |s| {
            crate::settlement::plan(map, s, water, ground)
        });
        if save.is_some() {
            plan.land = crate::land::plan(map, &scenery, ground);
            plan.hedgerow_trees(map);
            plan.life = crate::life::Life::new(map, ground, water, &plan.land);
        }
        // Trees: one to eight sprites per tile by the density byte (`tile[3]`), scattered with a
        // position hash (the original's own scatter uses `rng_hash_range`, not decoded).
        for ty in 0..map.height {
            for tx in 0..map.width {
                let t = map.tile(tx, ty);
                if water[ty * map.width + tx] || t.trees == 0 {
                    continue;
                }
                let h0 = tile_hash(tx, ty, 0x7EE5);
                let Some(stem) = tree_bank_for(t.flags2 & 0xf, h0) else {
                    continue;
                };
                let bank = plan.bank(BankSpec {
                    kind: BankKind::Tree,
                    stem: stem.to_string(),
                    shade: NATURAL_SHADE,
                });
                let cleared = scenery.cleared.get(ty * map.width + tx).is_some_and(|c| *c);
                // Nothing grows between the rails or in a river.
                let cleared = cleared || t.track() != 0 || t.var & 1 != 0;
                let lineside = save.is_some() && crate::settlement::beside_track(map, tx, ty);
                let n = (t.trees as u32 & 0x1f).div_ceil(3).clamp(1, 8);
                for i in 0..n {
                    let h = tile_hash(tx, ty, 0x7EE5 + 1 + i);
                    let fx = 0.12 + 0.76 * ((h & 0xffff) as f32 / 65535.0);
                    let fy = 0.12 + 0.76 * ((h >> 16) as f32 / 65535.0);
                    let elev = surface_elevation(map, tx, ty, fx, fy);
                    let full = Placement {
                        bank,
                        variant: h0.wrapping_add(i * 7),
                        pos: [tx as f32 + fx, elev, ty as f32 + fy],
                        scale: 1.0,
                        shown: if cleared || lineside {
                            Shown::Classic
                        } else {
                            Shown::Always
                        },
                        spot: None,
                    };
                    plan.placements.push(full);
                    if lineside && !cleared {
                        plan.placements.push(Placement {
                            scale: LINESIDE_SCALE,
                            shown: Shown::Enhanced,
                            ..full
                        });
                    }
                }
            }
        }
        if let Some(save) = save {
            plan.track_structures(map, save);
            // Map objects (`0x574c74`): byte 6 = building type, i16 x/y at +0x22/+0x24
            // (`map-gam.md` 5.3, decoded by comparing the pool with the stations and houses).
            for r in &save.objects.records {
                let d = &r.data;
                if d.len() < 0x26 {
                    continue;
                }
                let kind_idx = d[6] as usize;
                let x = i16::from_le_bytes([d[0x22], d[0x23]]);
                let y = i16::from_le_bytes([d[0x24], d[0x25]]);
                if x < 0 || y < 0 || x as usize >= map.width || y as usize >= map.height {
                    continue;
                }
                let Some(name) = BUILDING_NAMES.get(kind_idx) else {
                    continue;
                };
                let (kind, stem) = if kind_idx < 24 {
                    let mut s: Vec<char> = name.chars().collect();
                    let style = STATION_STYLES
                        .get(d.get(0x52).copied().unwrap_or(0) as usize)
                        .copied()
                        .unwrap_or('V');
                    s[2] = if style == 'B' { 'V' } else { style };
                    (BankKind::Station, s.into_iter().collect::<String>())
                } else {
                    (BankKind::Building, name.to_string())
                };
                let bank = plan.bank(BankSpec {
                    kind,
                    stem,
                    shade: 0,
                });
                let (tx, ty) = (x as usize, y as usize);
                let ground = surface_elevation(map, tx, ty, 0.5, 0.5);
                let i16_at = |o: usize| i16::from_le_bytes([d[o], d[o + 1]]);
                let fronts = std::array::from_fn(|k| {
                    let (cx, cy) = (i16_at(0x0a + 2 * k), i16_at(0x12 + 2 * k));
                    let near = (i32::from(cx) - i32::from(x)).abs() <= 10
                        && (i32::from(cy) - i32::from(y)).abs() <= 10;
                    // An unset corner leaves the building on its own tile.
                    if near
                        && (0..map.width as i32).contains(&i32::from(cx))
                        && (0..map.height as i32).contains(&i32::from(cy))
                    {
                        [
                            f32::from(cx) + 0.5,
                            surface_elevation(map, cx as usize, cy as usize, 0.5, 0.5),
                            f32::from(cy) + 0.5,
                        ]
                    } else {
                        [tx as f32 + 0.5, ground, ty as f32 + 0.5]
                    }
                });
                let middle = (kind == BankKind::Station).then(|| {
                    let (mx, my) = station_middle(kind_idx / 8, kind_idx % 8);
                    [tx as f32 + 0.5 + mx, ground, ty as f32 + 0.5 + my]
                });
                if let Some(at) = middle {
                    plan.life.add_platform(at, kind_idx / 8, kind_idx % 8);
                }
                let spot = Some(plan.spots.len() as u32);
                plan.spots.push(Spot { fronts, middle });
                plan.placements.push(Placement {
                    bank,
                    variant: 0,
                    pos: [
                        tx as f32 + 0.5,
                        surface_elevation(map, tx, ty, 0.5, 0.5),
                        ty as f32 + 0.5,
                    ],
                    scale: 1.0,
                    shown: Shown::Always,
                    spot,
                });
            }
        }
        for b in &scenery.buildings {
            // River tiles have a land class with an overlay. Suppress only
            // decorative lots here so existing streets and real objects stay put.
            if map.tile(b.x as usize, b.y as usize).var & 1 != 0 {
                continue;
            }
            let bank = plan.bank(BankSpec {
                kind: BankKind::Building,
                stem: b.stem.to_string(),
                shade: 0,
            });
            let (tx, ty) = (b.x as usize, b.y as usize);
            plan.placements.push(Placement {
                bank,
                variant: 0,
                pos: [
                    b.x,
                    surface_elevation(map, tx, ty, b.x.fract(), b.y.fract()),
                    b.y,
                ],
                scale: b.scale,
                shown: Shown::Enhanced,
                spot: None,
            });
        }
        plan
    }

    /// Decode, bake and pack the sprites for a view rotation. Banks that do not exist for this
    /// rotation are skipped silently.
    pub fn build_rotation(
        &self,
        assets: &GameAssets,
        rotation: u8,
        height_scale: f32,
    ) -> RotationSprites {
        let (atlas, layout) = self.bake_rotation(assets, rotation, true);
        let placed = self.place_rotation(&layout, rotation, height_scale, true);
        RotationSprites {
            atlas,
            instances: placed.instances,
            behind: placed.behind,
            shadows: placed.shadows,
            bank_records: placed.bank_records,
        }
    }

    /// The atlas stores entire banks, except for individual bridge, span and mast pictures.
    /// Their first-use order also determines packing and therefore the exact texture coordinates.
    pub(crate) fn same_art(&self, next: &Self, enhanced: bool) -> bool {
        fn structures(plan: &SpritePlan) -> Vec<(u32, u32)> {
            let mut seen = std::collections::HashSet::new();
            plan.placements
                .iter()
                .filter(|p| {
                    matches!(
                        plan.banks[p.bank as usize].kind,
                        BankKind::Bridge | BankKind::Span | BankKind::Mast
                    )
                })
                .map(|p| (p.bank, p.variant))
                .filter(|key| seen.insert(*key))
                .collect()
        }
        self.banks == next.banks && (!enhanced || structures(self) == structures(next))
    }

    pub(crate) fn bake_rotation(
        &self,
        assets: &GameAssets,
        rotation: u8,
        enhanced: bool,
    ) -> (Atlas, SpriteLayout) {
        // (bank, record) -> image index.
        let mut images: Vec<RgbaImage> = Vec::new();
        let mut lookup: Vec<Vec<Option<usize>>> = Vec::with_capacity(self.banks.len());
        for spec in &self.banks {
            let loaded = spec
                .file_names(rotation)
                .iter()
                .find_map(|n| LoadedBank::open(assets, n));
            let mut per_record = Vec::new();
            if let Some(b) = &loaded {
                for r in 0..b.record_count() {
                    let groups = if spec.kind == BankKind::Smoke {
                        SMOKE_GROUPS
                    } else {
                        1
                    };
                    for g in 0..groups {
                        // frames for smoke
                        per_record.push(b.image(r, 0, g, spec.shade).map(|img| {
                            images.push(img);
                            images.len() - 1
                        }));
                    }
                }
            }
            lookup.push(per_record);
        }
        let shadow_index = images.len();
        images.push(shadow_image());
        let mut art = Vec::new();
        let mut shared = std::collections::HashMap::new();
        let mut replacements = vec![Vec::new(); self.banks.len()];
        if enhanced {
            for (bank, spec) in self.banks.iter().enumerate() {
                if !matches!(
                    spec.kind,
                    BankKind::Tree | BankKind::Building | BankKind::Station
                ) {
                    continue;
                }
                for picture in crate::replacements::load(&spec.stem, rotation) {
                    let index = *shared.entry(picture.name).or_insert_with(|| {
                        art.push(picture.image);
                        images.len() + art.len() - 1
                    });
                    replacements[bank].push((index, picture.rect));
                }
            }
        }
        // Our own bridges and masts, by bank and record.
        let mut own = std::collections::HashMap::new();
        if enhanced {
            for p in &self.placements {
                let spec = &self.banks[p.bank as usize];
                let (name, shift) = match spec.kind {
                    BankKind::Bridge => bridges::bridge_picture(rotation, p.variant),
                    BankKind::Span => (
                        bridges::span_picture(rotation, spec.stem == "ends", p.variant),
                        [0.0; 2],
                    ),
                    BankKind::Mast => (bridges::mast_picture(rotation, p.variant), [0.0; 2]),
                    _ => continue,
                };
                own.entry((p.bank, p.variant)).or_insert_with(|| {
                    let picture = crate::replacements::exact(&name)?;
                    let [x, y, w, h] = picture.rect?;
                    art.push(picture.image);
                    let rect = [x + shift[0], y + shift[1], w, h];
                    Some((images.len() + art.len() - 1, rect))
                });
            }
        }
        // A later placement can pick any variant, even one unused in this frame.
        let mut visible = std::collections::HashMap::new();
        if enhanced {
            for (bank, spec) in self.banks.iter().enumerate() {
                if spec.kind != BankKind::Building {
                    continue;
                }
                let original = lookup[bank].first().copied().flatten();
                for i in replacements[bank].iter().map(|v| v.0).chain(original) {
                    visible.entry(i).or_insert_with(|| {
                        visible_part(images.get(i).unwrap_or_else(|| &art[i - images.len()]))
                    });
                }
            }
        }
        let atlas = bake_with_art(&images, enhanced, art);
        let layout = SpriteLayout {
            names: shared.into_iter().map(|(name, i)| (i, name)).collect(),
            lookup,
            shadow_index,
            replacements,
            own,
            visible,
            entries: atlas.entries.clone(),
        };
        (atlas, layout)
    }

    pub(crate) fn place_rotation(
        &self,
        layout: &SpriteLayout,
        rotation: u8,
        height_scale: f32,
        enhanced: bool,
    ) -> PlacedSprites {
        let SpriteLayout {
            lookup,
            shadow_index,
            replacements,
            names,
            own,
            visible,
            entries,
        } = layout;
        let building = |p: &Placement| self.banks[p.bank as usize].kind == BankKind::Building;
        let art_variant = |p: &Placement| {
            let variants = &replacements[p.bank as usize];
            (!variants.is_empty()).then(|| {
                let id = tile_hash(p.pos[0] as usize, p.pos[2] as usize, p.variant) as usize;
                variants[id % variants.len()]
            })
        };
        // The atlas entry a placement is drawn with, and the ground it covers.
        let resolve = |p: &Placement| {
            let records = &lookup[p.bank as usize];
            if records.is_empty() {
                return None;
            }
            let record = match self.banks[p.bank as usize].kind {
                BankKind::Tree => p.variant as usize % records.len(),
                BankKind::Bridge | BankKind::Span | BankKind::Mast => p.variant as usize,
                _ => 0,
            };
            let mut image = (*records.get(record)?)?;
            let mut entry = entries[image]?;
            let spot = p.spot.map(|i| self.spots[i as usize]);
            let mut at = spot.map_or(p.pos, |s| s.fronts[usize::from(rotation % 4)]);
            let own = own.get(&(p.bank, p.variant)).copied().flatten();
            if let Some((index, rect)) = own
                && let Some(picture) = entries[index]
            {
                entry.uv = picture.uv;
                entry.rect = rect;
            }
            if let Some((index, rect)) = art_variant(p)
                && let Some(replacement) = entries[index]
            {
                image = index;
                at = spot.and_then(|s| s.middle).unwrap_or(at);
                entry.uv = replacement.uv;
                entry.rect = rect.unwrap_or(entry.rect);
                if self.banks[p.bank as usize].stem.starts_with("hous") {
                    entry.rect = entry.rect.map(|v| v * HOUSE_ART_SCALE);
                }
            }
            entry.rect = entry.rect.map(|v| v * p.scale);
            let ground = (enhanced && building(p))
                .then(|| visible.get(&image))
                .flatten()
                .map(|v| Footprint::new(entry.rect, *v));
            Some((entry, ground, at, names.get(&image).copied()))
        };
        // Pictures of large buildings reach over the tiles around them. Scenery that would stand
        // inside one is left out.
        let forward = Camera::ground_forward(rotation);
        let across = Vec2::new(-forward.y, forward.x);
        let mut covered: std::collections::HashMap<(i32, i32), Vec<(Vec2, Footprint)>> =
            std::collections::HashMap::new();
        for p in &self.placements {
            if p.shown != Shown::Always || !building(p) {
                continue;
            }
            if let Some((_, Some(ground), at, _)) = resolve(p) {
                let at = Vec2::new(at[0], at[2]);
                let middle = at + across * (ground.centre.x / DIAGONAL_PX.x)
                    - forward * (ground.centre.y / DIAGONAL_PX.y);
                let reach = ground.half_width * 1.2 / DIAGONAL_PX.x;
                let (lo, hi) = (middle - reach, middle + reach);
                for y in lo.y.floor() as i32..=hi.y.floor() as i32 {
                    for x in lo.x.floor() as i32..=hi.x.floor() as i32 {
                        covered.entry((x, y)).or_default().push((at, ground));
                    }
                }
            }
        }
        let inside_building = |p: &Placement| {
            let margin = match self.banks[p.bank as usize].kind {
                BankKind::Tree => 0.9,
                _ if p.shown == Shown::Enhanced => 1.15,
                _ => return false,
            };
            let at = Vec2::new(p.pos[0], p.pos[2]);
            covered
                .get(&(at.x.floor() as i32, at.y.floor() as i32))
                .is_some_and(|list| {
                    list.iter().any(|(from, ground)| {
                        let d = at - *from;
                        let px = Vec2::new(across.dot(d), -forward.dot(d)) * DIAGONAL_PX;
                        ground.contains(px, margin)
                    })
                })
        };
        let mut instances = Vec::with_capacity(self.placements.len());
        let mut behind = Vec::with_capacity(self.placements.len());
        let mut shadows = Vec::new();
        let mut vents = Vec::new();
        for p in &self.placements {
            let hidden = if enhanced {
                Shown::Classic
            } else {
                Shown::Enhanced
            };
            if p.shown == hidden || inside_building(p) {
                continue;
            }
            let Some((entry, ground, at, name)) = resolve(p) else {
                continue;
            };
            let pos = [at[0], at[1] * height_scale, at[2]];
            let kind = self.banks[p.bank as usize].kind;
            let tree = kind == BankKind::Tree;
            if enhanced && !matches!(kind, BankKind::Bridge | BankKind::Span) {
                // A second instance uses the actual silhouette. The vertex shader
                // projects it down and left around the foot of the sprite.
                shadows.push(Instance {
                    pos,
                    shade: if tree { 3.0 } else { 4.0 },
                    rect: entry.rect,
                    uv: entry.uv,
                });
            } else if tree && let Some(sh) = entries[*shadow_index] {
                shadows.push(Instance {
                    pos,
                    shade: 1.0,
                    rect: sh.rect.map(|v| v * p.scale),
                    uv: sh.uv,
                });
            }
            behind.push(match kind {
                BankKind::Bridge => bridges::bridge_layer(rotation, p.variant),
                BankKind::Span => bridges::span_layer(rotation, p.variant),
                BankKind::Mast => bridges::mast_layer(rotation, p.variant),
                _ => ground.map_or(0.0, |g| -g.centre.y / DIAGONAL_PX.y),
            });
            if let Some(name) = name.filter(|_| kind == BankKind::Building) {
                let key = forward.dot(Vec2::new(pos[0], pos[2])) + behind[behind.len() - 1];
                vents.extend(crate::traffic::vent(name, pos, entry.rect, key));
            }
            instances.push(Instance {
                pos,
                shade: if tree && enhanced {
                    2.0
                } else if own.get(&(p.bank, p.variant)).is_some_and(Option::is_some) {
                    // Rendered with its own light, like the trains.
                    1.5
                } else {
                    1.0
                },
                rect: entry.rect,
                uv: entry.uv,
            });
        }
        let bank_records = lookup
            .iter()
            .map(|recs| recs.iter().map(|i| i.and_then(|i| entries[i])).collect())
            .collect();
        PlacedSprites {
            instances,
            behind,
            shadows,
            bank_records,
            vents,
        }
    }
}

/// Everything needed to draw one map.
pub struct Scene {
    pub assets: Arc<GameAssets>,
    pub mesh: TerrainMesh,
    pub textures: Arc<TerrainTextures>,
    pub plan: SpritePlan,
    /// The terrain the scene was built from (the live layer reads elevations from it).
    pub map: Map,
    /// Short names of the vehicle types (`vehicle_type_table`, `+0`), by type index.
    pub vehicle_names: Arc<Vec<String>>,
    /// Map size in tiles.
    pub size: (usize, usize),
    /// World height per elevation unit.
    pub height_scale: f32,
}

#[derive(Debug, Clone, Copy)]
pub struct SceneOptions {
    pub sprites: bool,
}

impl Default for SceneOptions {
    fn default() -> Self {
        SceneOptions { sprites: true }
    }
}

impl Scene {
    pub fn build(
        assets: Arc<GameAssets>,
        map: &Map,
        save: Option<&Save>,
        options: SceneOptions,
    ) -> Scene {
        Scene::build_with(assets, map, save, options, Arc::default())
    }

    /// Like [`Scene::build`], with the vehicle names the live layer needs.
    pub fn build_with(
        assets: Arc<GameAssets>,
        map: &Map,
        save: Option<&Save>,
        options: SceneOptions,
        vehicle_names: Arc<Vec<String>>,
    ) -> Scene {
        let textures = Arc::new(TerrainTextures::load(&assets));
        Scene::assemble(assets, textures, map, save, options, vehicle_names)
    }

    /// Rebuilds the static layers (terrain mesh with track, buildings, trees) for a changed map
    /// or save, reusing the decoded terrain textures.
    pub fn rebuild(&self, map: &Map, save: Option<&Save>) -> Scene {
        Scene::assemble(
            self.assets.clone(),
            self.textures.clone(),
            map,
            save,
            SceneOptions { sprites: true },
            self.vehicle_names.clone(),
        )
    }

    fn assemble(
        assets: Arc<GameAssets>,
        textures: Arc<TerrainTextures>,
        map: &Map,
        save: Option<&Save>,
        options: SceneOptions,
        vehicle_names: Arc<Vec<String>>,
    ) -> Scene {
        let scale = height_scale();
        let ground_layers = textures.ground.len() as u16;
        let grid = build_grid(map);
        let water: Vec<bool> = grid
            .cells
            .iter()
            .map(|c| tables().class_of_id(c.id()) == WATER_CLASS)
            .collect();
        let mut looks = Vec::with_capacity(map.tiles.len());
        for y in 0..map.height {
            for x in 0..map.width {
                let t = map.tile(x, y);
                let track = save
                    .filter(|s| bridges::structure(map, s, x, y).is_none())
                    .and_then(|s| track_layer(s, t.track()));
                let l = cell_look(grid.cell(x, y));
                looks.push(TileLook {
                    class: tables().class_of_id(grid.cell(x, y).id()),
                    ground: l.ground.map(|g| g.min(ground_layers.saturating_sub(1))),
                    water: l.water,
                    track,
                    turns: l.turns,
                    overlays: l.overlays,
                });
            }
        }
        let mut mesh = TerrainMesh::build(map, scale, &looks);
        let plan = if options.sprites {
            let ground: Vec<u8> = grid
                .cells
                .iter()
                .map(|c| tables().class_of_id(c.id()))
                .collect();
            SpritePlan::build(map, save, &water, &ground, &vehicle_names)
        } else {
            SpritePlan::default()
        };
        for (corners, land) in mesh.vertices.chunks_exact_mut(4).zip(&plan.land) {
            for v in corners {
                v.land = *land;
            }
        }
        Scene {
            assets,
            mesh,
            textures,
            plan,
            map: map.clone(),
            vehicle_names,
            size: (map.width, map.height),
            height_scale: scale,
        }
    }
}

/// Seed of the generator that picks the random ground variants, so a map always looks the same.
const GRID_SEED: u32 = 0x5254_3200;

/// The terrain of a map as the original's loader leaves it: terrain ids (old files converted to
/// the current id scheme with random variants), then rivers, roads and ground blends and shores.
pub fn build_grid(map: &Map) -> TerrainGrid {
    let tile = |x: usize, y: usize| {
        let t = map.tile(x, y);
        TileBytes {
            b0: t.var,
            b1: t.ground,
            b2: t.flags2,
            b3: t.trees,
            b6: t.flags6,
        }
    };
    let mut rng = GameRng(GRID_SEED);
    let mut grid = if map.version < 0x233d {
        TerrainGrid::from_old_ids(map.width, map.height, tile, &mut rng)
    } else {
        TerrainGrid::from_new_ids(map.width, map.height, tile)
    };
    grid.build_overlays(&mut rng);
    grid
}

/// Track-stack layer for a tile's `track_id`: the piece's edge mask (`+0`) picks the record, bit 0
/// of `+0x23` selects double track (`terrain-track.md` 1.3, `sprite-catalog.md` 4.2).
fn track_layer(save: &Save, track_id: usize) -> Option<u16> {
    if track_id == 0 {
        return None;
    }
    let piece = save.track_pieces.get(track_id)?;
    let mask = *piece.data.first()?;
    let record = track_record(mask)? as usize;
    let double = piece.data.get(0x23).is_some_and(|b| b & 1 != 0);
    Some((record + if double { TRACK_DOUBLE_BASE } else { 0 }) as u16)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn atlas_depends_on_art_not_placement() {
        let mut plan = SpritePlan::default();
        plan.structure(BankKind::Building, "housa", 0, [[0.0; 3]; 4]);
        let mut next = plan.clone();
        next.structure(BankKind::Building, "housa", 0, [[1.0; 3]; 4]);
        next.land.push(1);
        assert!(plan.same_art(&next, true));
        next.structure(BankKind::Station, "sta20", 0, [[2.0; 3]; 4]);
        assert!(!plan.same_art(&next, true));
        plan.structure(BankKind::Bridge, "bridge0", 1, [[1.0; 3]; 4]);
        next = plan.clone();
        next.structure(BankKind::Bridge, "bridge0", 1, [[2.0; 3]; 4]);
        assert!(plan.same_art(&next, true));
        next.structure(BankKind::Bridge, "bridge0", 2, [[3.0; 3]; 4]);
        assert!(!plan.same_art(&next, true));
        assert!(plan.same_art(&next, false));
        plan.structure(BankKind::Bridge, "bridge0", 2, [[3.0; 3]; 4]);
        next.placements.swap(1, 3);
        assert!(!plan.same_art(&next, true));
    }

    #[test]
    fn station_fronts_are_the_nearest_tiles() {
        // A long platform along x runs from -1 to 2: its front end changes with the view.
        assert_eq!(station_front(2, 0, 0), (2, 0));
        assert_eq!(station_front(2, 4, 1), (-1, 0));
        assert_eq!(station_middle(2, 0), (0.5, 0.0));
        assert_eq!(station_front(0, 3, 2), (0, 0));
        assert_eq!(station_middle(0, 3), (0.0, 0.0));
    }

    #[test]
    fn a_large_building_stands_behind_its_anchor() {
        // 256 px wide with the front corner at the anchor: the middle is 64 px up the screen.
        let g = Footprint::new([-128.0, -200.0, 256.0, 200.0], [0.0, 1.0, 1.0]);
        assert_eq!(g.centre, Vec2::new(0.0, -64.0));
        // A house next to the front corner is in front of it, not in it.
        assert!(!g.contains(Vec2::new(100.0, -10.0), 1.15));
        assert!(g.contains(Vec2::new(40.0, -60.0), 1.0));
    }

    #[test]
    fn building_table_matches_the_catalog() {
        assert_eq!(BUILDING_NAMES.len(), 122);
        assert_eq!(BUILDING_NAMES[8], "sta20");
        assert_eq!(BUILDING_NAMES[20], "sta34");
        assert_eq!(BUILDING_NAMES[25], "housa");
        assert_eq!(BUILDING_NAMES[38], "textl");
        assert_eq!(BUILDING_NAMES[57], "steel");
        assert_eq!(BUILDING_NAMES[84], "port_");
        assert_eq!(BUILDING_NAMES[121], "airps");
    }

    #[test]
    fn bank_names_follow_the_rotation_digit() {
        let b = BankSpec {
            kind: BankKind::Building,
            stem: "steel".into(),
            shade: 0,
        };
        assert_eq!(b.file_names(0), ["bn1steel.imb", "bl1steel.imb"]);
        assert_eq!(b.file_names(3)[0], "bn4steel.imb");
        let s = BankSpec {
            kind: BankKind::Station,
            stem: "stV20".into(),
            shade: 0,
        };
        assert_eq!(s.file_names(1), ["bl2stV20.imb"]);
        let t = BankSpec {
            kind: BankKind::Tree,
            stem: "treoak_".into(),
            shade: 22,
        };
        assert_eq!(t.file_names(0), ["treoak_1.imb"]);
    }
}
