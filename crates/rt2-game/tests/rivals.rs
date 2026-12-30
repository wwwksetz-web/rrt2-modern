//! Computer players on the shipped scenarios: they start companies of their own, name them and
//! run trains. Needs the original game (`RT2_DIR`); skipped without it.

#![allow(dead_code)]

#[path = "../src/setup.rs"]
mod setup;

use std::path::PathBuf;

use rt2_formats::map::Save;
use setup::Setup;

/// A new game on `path` as the New Scenario screen starts it, `years` later.
fn play(path: &std::path::Path, setup: &Setup, years: i32) -> Option<rt2_sim::World> {
    let dir = PathBuf::from(std::env::var_os("RT2_DIR")?);
    let raw = std::fs::read(path).ok()?;
    let save = Save::parse(&raw).ok()?;
    let exe = rt2_sim::exe::Exe::from_bytes(std::fs::read(dir.join("RT2_PLAT.EXE")).ok()?).ok()?;
    let mut data = rt2_sim::data::GameData::load(&exe).ok()?;
    data.load_sprites(&dir).ok()?;
    let mut o = setup.new_game_options(&save, "test", None, 7);
    let lng = std::fs::read(dir.join("default2.lng")).ok()?;
    o.lng = Some(std::sync::Arc::new(
        rt2_formats::lng::Lng::parse(&lng).ok()?,
    ));
    let mut w = rt2_sim::World::new_game(&save, &o, &data, 7);
    for _ in 0..years * 365 * 4 {
        w.advance(360);
    }
    Some(w)
}

/// Name, stations and trains of every working company.
fn companies(w: &rt2_sim::World) -> Vec<(String, i32, i32)> {
    let i32_at = |d: &[u8], o: usize| i32::from_le_bytes(d[o..o + 4].try_into().unwrap());
    w.save_ref()
        .unwrap()
        .companies
        .records
        .iter()
        .filter(|r| i32_at(&r.data, 0x16e) != 0)
        .map(|r| {
            let name: String = r.data[4..0x23]
                .iter()
                .take_while(|&&c| c != 0)
                .map(|&c| char::from(c))
                .collect();
            (name, i32_at(&r.data, 0x172), i32_at(&r.data, 0x27))
        })
        .collect()
}

#[test]
fn computer_players_start_named_companies_that_run_trains() {
    let Some(dir) = std::env::var_os("RT2_DIR").map(PathBuf::from) else {
        return;
    };
    let setup = Setup {
        computers: 3,
        ..Setup::default()
    };
    let w = play(&dir.join("maps").join("Britain.MAP"), &setup, 4).unwrap();
    assert_eq!(w.save_ref().unwrap().persons.ordered().count(), 4);
    let all = companies(&w);
    let busy = all.iter().filter(|c| c.1 >= 2 && c.2 >= 1).count();
    assert!(busy >= 1, "{all:?}");
    assert!(all.iter().all(|c| c.1 == 0 || c.0.len() > 1), "{all:?}");
}

/// The players that the New Scenario screen lists are the ones in the game.
#[test]
fn every_map_starts_with_the_players_it_promises() {
    let Some(dir) = std::env::var_os("RT2_DIR").map(PathBuf::from) else {
        return;
    };
    let exe = rt2_sim::exe::Exe::from_bytes(std::fs::read(dir.join("RT2_PLAT.EXE")).unwrap());
    let data = rt2_sim::data::GameData::load(&exe.unwrap()).unwrap();
    let mut rivals = 0;
    for f in std::fs::read_dir(dir.join("maps")).unwrap().flatten() {
        let Ok(save) = Save::parse(&std::fs::read(f.path()).unwrap()) else {
            continue;
        };
        let rules = setup::PlayerRules::from_save(&save);
        for computers in [0, 3, 99] {
            let setup = Setup {
                computers,
                ..Setup::default()
            };
            let seats = rules.seat(computers, 1, 7);
            let n = rules.computers(computers, 1);
            assert_eq!(seats.len(), n + 1, "{:?} {rules:?}", f.path());
            let o = setup.new_game_options(&save, "test", None, 7);
            let w = rt2_sim::World::new_game(&save, &o, &data, 7);
            // Those who do not take part stay in the list of the map, but off the list of the game.
            let s = w.save_ref().unwrap();
            let n_in = usize::from(s.state[0x28d]);
            let persons: Vec<_> = (0..n_in)
                .map(|k| s.persons.get(usize::from(s.state[0x291 + 2 * k])).unwrap())
                .collect();
            assert_eq!(persons.len(), n + 1, "{:?} {computers}", f.path());
            let people = persons.iter().filter(|r| r.data[0x122] != 0).count();
            assert_eq!(people, 1, "{:?}", f.path());
            rivals += n;
        }
    }
    assert!(rivals > 200, "{rivals}");
}

/// June brings the engines of the year, September the station buildings, once each.
#[test]
fn new_engines_and_station_buildings_are_announced() {
    use rt2_sim::message::GameMessage;
    let Some(dir) = std::env::var_os("RT2_DIR").map(PathBuf::from) else {
        return;
    };
    let exe = rt2_sim::exe::Exe::from_bytes(std::fs::read(dir.join("RT2_PLAT.EXE")).unwrap());
    let mut data = rt2_sim::data::GameData::load(&exe.unwrap()).unwrap();
    data.load_sprites(&dir).unwrap();
    let raw = std::fs::read(dir.join("maps").join("Britain.MAP")).unwrap();
    let save = Save::parse(&raw).unwrap();
    let setup = Setup {
        computers: 0,
        ..Setup::default()
    };
    let o = setup.new_game_options(&save, "test", None, 7);
    let mut w = rt2_sim::World::new_game(&save, &o, &data, 7);
    w.take_messages();
    let (mut engines, mut buildings, mut bridges) = (Vec::new(), 0, 0);
    let first = w.date().year;
    while w.date().year < first + 25 {
        w.advance(1440);
        for m in w.take_messages() {
            match m {
                GameMessage::NewEngine { engine } => {
                    assert_eq!(w.date().month, 6, "{engine}");
                    engines.push(engine);
                }
                GameMessage::NewImprovement { .. } => {
                    assert_eq!(w.date().month, 9);
                    buildings += 1;
                }
                GameMessage::Headline { .. } => bridges += 1,
                _ => {}
            }
        }
    }
    println!("from {first}: engines {engines:?}, buildings {buildings}, headlines {bridges}");
    let n = engines.len();
    engines.sort_unstable();
    engines.dedup();
    assert!(n >= 4 && engines.len() == n, "{engines:?}");
    assert!(buildings > 0);
}

/// Every shipped map: what the computer players do and which steps are not ported.
#[test]
#[ignore = "slow survey; needs RT2_DIR"]
fn survey() {
    let dir = PathBuf::from(std::env::var_os("RT2_DIR").unwrap());
    let only = std::env::var("RRT2_SURVEY").unwrap_or_default();
    let years = std::env::var("RRT2_YEARS").map_or(5, |y| y.parse().unwrap());
    let extra = std::env::var("RRT2_EXTRA").map_or(3, |y| y.parse().unwrap());
    let mut files: Vec<PathBuf> =
        std::fs::read_dir(std::env::var_os("RRT2_MAPS").map_or(dir.join("maps"), PathBuf::from))
            .unwrap()
            .flatten()
            .map(|e| e.path())
            .filter(|p| p.to_string_lossy().contains(&only))
            .collect();
    files.sort();
    let part = |k: &str, d: usize| std::env::var(k).map_or(d, |y| y.parse().unwrap());
    let (at, of) = (part("RRT2_PART", 0), part("RRT2_PARTS", 1));
    for f in files.iter().skip(at).step_by(of) {
        let setup = Setup {
            computers: extra,
            ..Setup::default()
        };
        let raw = std::fs::read(f).unwrap();
        let Ok(save) = Save::parse(&raw) else {
            continue;
        };
        let slots: Vec<u8> = (0..8)
            .filter_map(|i| save.trailer.get(0x36 + 4 * i + 3))
            .map(|b| b & 1)
            .collect();
        let t = std::time::Instant::now();
        let Some(w) = play(f, &setup, years) else {
            continue;
        };
        println!(
            "{} | file persons {} slots {slots:?} | after: persons {} {:?} | {:.1?}",
            f.file_name().unwrap().to_string_lossy(),
            save.persons.ordered().count(),
            w.save_ref().unwrap().persons.ordered().count(),
            companies(&w),
            t.elapsed()
        );
        if let Some(log) = w.hook_log() {
            for (k, s) in log.skipped_steps() {
                println!("    SKIP {k} x{} {}", s.hits, s.what);
            }
        }
    }
}
