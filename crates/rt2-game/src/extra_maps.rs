//! Scenarios that come with this program. A map file needs option blocks and players, which are
//! the original's, so only our own terrain and towns are packaged: the map is put together on
//! the player's computer from a scenario of their own copy, once, and kept beside the saves.

use std::path::{Path, PathBuf};

use rt2_formats::map::Save;
use rt2_sim::data::GameData;
use rt2_sim::editor_opts as opts;
use rt2_sim::map_import::{self, Scenario, Site, Terrain};

use crate::extra_maps_sites as sites;

/// Raise it when the maps change: older files are built again.
const VERSION: u32 = 4;

/// Personal money of every player: enough to choose how much to put into the first company.
const STARTING_CASH: f64 = 250_000.0;

/// Pool of railway builders the opponents are drawn from.
const EUROPE: u8 = 1;

/// Locomotives the scenario the maps are built from allows: the first railways and little else.
/// Versions 1 to 3 of the maps kept that list.
const FIRST_ENGINES: [usize; 12] = [0, 1, 4, 7, 14, 29, 56, 57, 62, 63, 64, 65];

struct Extra {
    file: &'static str,
    name: &'static str,
    description: &'static str,
    terrain: &'static [u8],
    sites: &'static [Site],
}

const EXTRAS: [Extra; 2] = [
    Extra {
        file: "Benelux",
        name: "Benelux",
        description: "The Low Countries in 1840: busy ports, broad rivers and flat green polders \
                      in the north, coal, iron and the steep Ardennes in the south. The first \
                      railways are only just running. Tie the Netherlands, Belgium and Luxembourg \
                      together. There is no goal to reach and no time limit.",
        terrain: include_bytes!("../../../assets/maps/benelux.png"),
        sites: sites::BENELUX,
    },
    Extra {
        file: "Nederland",
        name: "The Netherlands",
        description: "The Netherlands in 1840, on a very large map: from the ports of Holland to \
                      the heaths of the Veluwe and the mines of Limburg. The Zuiderzee is still \
                      open water and the great rivers have hardly a bridge. There is no goal to \
                      reach and no time limit.",
        terrain: include_bytes!("../../../assets/maps/nederland.png"),
        sites: sites::NEDERLAND,
    },
];

/// The terrain picture: red = corner height, green = ground, blue = trees; one more row and
/// column than there are tiles, for the corners.
fn terrain(png: &[u8]) -> Option<Terrain> {
    let mut reader = png::Decoder::new(png).read_info().ok()?;
    let mut buf = vec![0; reader.output_buffer_size()];
    let info = reader.next_frame(&mut buf).ok()?;
    if info.color_type != png::ColorType::Rgb || info.bit_depth != png::BitDepth::Eight {
        return None;
    }
    let (cw, ch) = (info.width as usize, info.height as usize);
    let (width, height) = (cw.checked_sub(1)?, ch.checked_sub(1)?);
    let tiles = |c: usize| -> Vec<u8> {
        (0..height)
            .flat_map(|y| (0..width).map(move |x| (y * cw + x) * 3 + c))
            .map(|i| buf[i])
            .collect()
    };
    Some(Terrain {
        width,
        height,
        heights: buf.iter().step_by(3).take(cw * ch).copied().collect(),
        ground: tiles(1),
        trees: tiles(2),
    })
}

fn folder(saves: &Path) -> PathBuf {
    saves.join("scenarios")
}

fn path_of(e: &Extra, saves: &Path) -> PathBuf {
    folder(saves).join(format!("{} {VERSION}.MP2", e.file))
}

/// The extra scenarios that exist in the saves folder.
pub fn ready(saves: &Path) -> Vec<PathBuf> {
    EXTRAS
        .iter()
        .map(|e| path_of(e, saves))
        .filter(|p| p.is_file())
        .collect()
}

pub fn missing(saves: &Path) -> bool {
    ready(saves).len() < EXTRAS.len()
}

/// Builds the scenarios that are not there yet.
pub fn create(template: &Save, data: &GameData, saves: &Path) -> std::io::Result<()> {
    std::fs::create_dir_all(folder(saves))?;
    let one = |i: usize, e: &Extra| -> std::io::Result<()> {
        let path = path_of(e, saves);
        if path.is_file() {
            return Ok(());
        }
        let save = make(e, template, data, i as u32 + 1);
        let tmp = path.with_extension("tmp");
        std::fs::write(&tmp, save.to_bytes())?;
        std::fs::rename(&tmp, &path)
    };
    // One thread per map; a map that fails does not stop the others.
    std::thread::scope(|scope| {
        let one = &one;
        let work: Vec<_> = EXTRAS
            .iter()
            .enumerate()
            .map(|(i, e)| scope.spawn(move || one(i, e)))
            .collect();
        work.into_iter()
            .map(|w| {
                w.join()
                    .unwrap_or_else(|_| Err(std::io::Error::other("a map failed")))
            })
            .fold(Ok(()), Result::and)
    })
}

fn make(e: &Extra, template: &Save, data: &GameData, seed: u32) -> Save {
    let t = terrain(e.terrain).expect("the packaged terrain is valid");
    let sc = Scenario {
        name: e.name,
        description: e.description,
        year: 1840,
        sites: e.sites,
    };
    let mut save = map_import::build(template, data, &t, &sc, seed);
    rt2_sim::editor::set_player_cash(&mut save, STARTING_CASH);
    set_players(&mut save, data);
    open_rules(&mut save, data);
    save
}

/// These maps have no goal and no end, so nothing is forbidden: every European locomotive in its
/// own time, every manager and every action.
fn open_rules(save: &mut Save, data: &GameData) {
    opts::engine_preset(save, &data.image, usize::from(EUROPE));
    for m in 0..opts::MANAGER_COUNT {
        opts::set_manager_allowed(save, m, true);
    }
    for i in 0..rt2_sim::editor::PERMISSION_COUNT {
        rt2_sim::editor::set_permission(save, i, true);
    }
}

/// Lifts the restrictions from a game saved on an earlier version of these maps.
pub fn repair(save: &mut Save, data: &GameData) {
    let name = rt2_sim::editor::map_name(save);
    let ours = EXTRAS.iter().any(|e| e.name == name);
    let allowed = (0..opts::ENGINE_COUNT).filter(|&e| opts::engine_allowed(save, e));
    if ours && allowed.eq(FIRST_ENGINES) {
        open_rules(save, data);
    }
}

/// A scenario made for one period may allow no locomotive at all in the year the player chose to
/// begin: then those of the whole world are for sale, each in its own time.
pub fn allow_engines_from(save: &mut Save, data: &GameData, year: u16) {
    const WORLD: usize = 2;
    let year = i32::from(year);
    let sold = |s: &Save, y: i32| {
        (0..opts::ENGINE_COUNT as i32).any(|e| {
            // Electric ones need wires over the track first.
            let steam_or_diesel = data.engines.get(e as usize).is_some_and(|en| en.kind != 2);
            steam_or_diesel && crate::buildtools::engine_available(data, s, e, 0, y, 1)
        })
    };
    if !(year..year + 10).all(|y| sold(save, y)) {
        let before: Vec<bool> = (0..opts::ENGINE_COUNT)
            .map(|e| opts::engine_allowed(save, e))
            .collect();
        opts::engine_preset(save, &data.image, WORLD);
        for (e, on) in before.into_iter().enumerate() {
            if on {
                opts::set_engine_allowed(save, e, true);
            }
        }
    }
}

/// Who may play: the template is made for one opponent only.
fn set_players(save: &mut Save, data: &GameData) {
    for (k, slot) in opts::player_slots(save).into_iter().enumerate() {
        let who = if k == 0 {
            opts::Controller::Human
        } else {
            opts::Controller::Either
        };
        // Both only refuse a slot that is not there.
        let _ = opts::set_controller(save, slot, who);
        let _ = opts::set_mandatory(save, slot, k == 0);
        let _ = opts::set_persona(save, slot, 0);
    }
    opts::pool_preset(save, &data.image, EUROPE);
    opts::refresh_player_summary(save);
}

#[cfg(test)]
mod tests {
    use super::*;
    use rt2_formats::terrain::WATER_CLASS;
    use rt2_sim::map_import::{RIVER, SiteKind};

    #[test]
    fn every_town_stands_on_dry_land_of_its_own() {
        for e in &EXTRAS {
            let t = terrain(e.terrain).unwrap();
            assert!(t.width <= 500 && t.height <= 500, "{}", e.name);
            let mut seen = std::collections::HashSet::new();
            for s in e.sites {
                let (x, y) = (s.x as usize, s.y as usize);
                assert!(x < t.width && y < t.height, "{} {}", e.name, s.name);
                let ground = t.ground[y * t.width + x] & !RIVER;
                assert_ne!(ground, WATER_CLASS, "{} {}", e.name, s.name);
                assert!(seen.insert((x, y)), "{} {}", e.name, s.name);
                // The place record keeps 22 bytes, the end marker included.
                assert!(s.name.len() < 22 && s.name.is_ascii());
            }
            let towns = |min: u8| {
                e.sites
                    .iter()
                    .filter(|s| matches!(s.kind, SiteKind::Town { size } if size >= min))
                    .count()
            };
            assert!(towns(0) > 35 && towns(3) >= 3, "{}", e.name);
        }
    }

    /// Needs the original game (`RT2_DIR`).
    #[test]
    fn the_maps_build_and_start_as_a_new_game() {
        let Some(dir) = std::env::var_os("RT2_DIR").map(PathBuf::from) else {
            return;
        };
        let raw = std::fs::read(dir.join("maps").join("Local Industry.MP2")).unwrap();
        let template = Save::parse(&raw).unwrap();
        let exe = rt2_sim::exe::Exe::from_bytes(std::fs::read(dir.join("RT2_PLAT.EXE")).unwrap())
            .unwrap();
        let data = GameData::load(&exe).unwrap();
        for (i, e) in EXTRAS.iter().enumerate() {
            let save = make(e, &template, &data, i as u32 + 1);
            let again = Save::parse(&save.to_bytes()).unwrap();
            assert_eq!(again.map.tiles, save.map.tiles);
            assert_eq!(again.places.count as usize, e.sites.len(), "{}", e.name);
            let rules = crate::setup::PlayerRules::from_save(&again);
            assert_eq!(rules.computers(9, 1), 4, "{}", e.name);
            assert!(again.map.tiles.iter().any(|t| t.var & 1 != 0));
            // A choice of locomotives in every year the game can begin or reach.
            let for_sale = |s: &Save, y: i32| {
                crate::buildtools::engine_rows(&data, s, 0, y, 1)
                    .iter()
                    .filter(|r| r.kind != 2)
                    .count()
            };
            for y in (1840..=2050).step_by(5) {
                assert!(for_sale(&again, y) >= 2, "{} {y}", e.name);
            }
            assert!((0..22).all(|i| rt2_sim::editor::permission(&again, i)));

            // A game saved on an older version of the map gets the same.
            let mut old = again.clone();
            for k in 0..opts::ENGINE_COUNT {
                opts::set_engine_allowed(&mut old, k, FIRST_ENGINES.contains(&k));
            }
            rt2_sim::editor::set_permission(&mut old, 6, false);
            assert_eq!(for_sale(&old, 1950), 0);
            let mut late = old.clone();
            repair(&mut old, &data);
            assert_eq!(for_sale(&old, 1950), for_sale(&again, 1950));
            assert!(rt2_sim::editor::permission(&old, 6));

            // Any scenario that is begun later than it was made for has locomotives.
            allow_engines_from(&mut late, &data, 1950);
            assert!(for_sale(&late, 1950) >= 2);
        }
    }
}
