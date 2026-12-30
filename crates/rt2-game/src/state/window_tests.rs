//! The windows that look like the original's, driven with the mouse and the keyboard: New
//! Scenario, and the windows a train, a station, a building and a place open (needs the install
//! in `RT2_DIR`; skipped otherwise).

use std::path::PathBuf;
use std::sync::Arc;

use rt2_render::GameAssets;
use rt2_ui::{Kind, UiScale};
use winit::keyboard::KeyCode;

use super::dialogs::{A_DLG_BTN, Dialog};
use super::info_ui::InfoScreen;
use super::menus::*;
use super::*;
use crate::buildtools as bt;
use crate::setup::{Level, Model};

fn state() -> Option<AppState> {
    let install = std::env::var_os("RT2_DIR")
        .map(PathBuf::from)
        .filter(|p| p.join("RT2_PLAT.EXE").is_file())?;
    let assets = Arc::new(GameAssets::open(&install).ok()?);
    let art = crate::artwork::load(&assets);
    let mut s = AppState::new(Init {
        install,
        assets,
        backdrop: art.backdrop,
        icons: art.icons,
        dialogs: art.dialogs,
        config: Config::default(),
        scale: UiScale::default(),
        scale_pinned: true,
        viewport: (1600, 900),
    });
    s.set_saves_dir(None);
    Some(s)
}

/// The example game of the install.
fn playing() -> Option<AppState> {
    let mut s = state()?;
    let game = PathBuf::from(std::env::var_os("RT2_DIR")?).join("games/Example save game.GAM");
    s.start(&game).ok()?;
    Some(s)
}

fn click(s: &mut AppState, action: u32) {
    let k = s.scale.factor();
    let p = s.ui.draw_order().into_iter().find_map(|(_, id)| {
        let hit = match &s.ui.node(id).kind {
            Kind::Button { action: a, .. }
            | Kind::Icon { action: a, .. }
            | Kind::Hotspot { action: a, .. } => *a == action,
            _ => false,
        };
        let r = s.ui.rect(id);
        hit.then_some(((r.x + r.w / 2.0) * k, (r.y + r.h / 2.0) * k))
    });
    let p = p.unwrap_or_else(|| panic!("no control {action}"));
    click_at(s, p);
}

fn click_at(s: &mut AppState, p: (f32, f32)) {
    s.cursor_moved(p.0, p.1);
    s.mouse_button(true, true);
    s.mouse_button(true, false);
    s.update(0.0);
}

fn shown(s: &AppState, action: u32) -> bool {
    s.ui.draw_order().into_iter().any(|(_, id)| {
        matches!(&s.ui.node(id).kind,
            Kind::Button { action: a, .. } | Kind::Icon { action: a, .. } if *a == action)
    })
}

fn top(s: &AppState) -> Option<Dialog> {
    s.game().and_then(|g| g.dialogs.last().cloned())
}

fn setup(s: &AppState) -> crate::setup::Setup {
    match &s.screen {
        Screen::Menu(m) => m.data.setup,
        Screen::Game(_) => panic!("in a game"),
    }
}

#[test]
fn new_scenario_is_set_up_with_the_mouse_and_starts() {
    let Some(mut s) = state() else {
        eprintln!("RT2_DIR is missing; skipping");
        return;
    };
    assert!(s.show_menu_page("new-scenario"));
    // A horse chooses the difficulty.
    click(&mut s, A_LEVEL + 2);
    assert_eq!(setup(&s).level, Level::Hard);
    // One more opponent and back.
    let players = |s: &AppState| match &s.screen {
        Screen::Menu(m) => {
            let rules = &m.data.preview.as_ref().unwrap().info.players;
            (rules.computers, rules.computers(m.data.setup.computers, 1))
        }
        Screen::Game(_) => panic!("in a game"),
    };
    for _ in 0..40 {
        click(&mut s, A_PLAYERS_DOWN);
    }
    let ((low, high), n) = players(&s);
    assert_eq!(n, low);
    assert!(high > low);
    click(&mut s, A_PLAYERS_UP);
    assert_eq!(players(&s).1, n + 1);
    for _ in 0..40 {
        click(&mut s, A_PLAYERS_UP);
    }
    assert_eq!(players(&s).1, high);
    click(&mut s, A_PLAYERS_DOWN);
    assert_eq!(players(&s).1, high - 1);
    // Options: marks and sliders; Cancel takes everything back.
    click(&mut s, A_SETUP_OPTIONS);
    let before = setup(&s);
    click(&mut s, A_OPT_SANDBOX);
    click(&mut s, A_OPT_FIN + 2);
    click(&mut s, A_OPT_HUMAN_PLUS);
    let now = setup(&s);
    assert_ne!(now.sandbox, before.sandbox);
    assert_eq!(now.financial, Model::ALL[2]);
    assert!(now.human_revenue > before.human_revenue);
    click(&mut s, A_OPT_CANCEL);
    assert_eq!(setup(&s), before);
    // Map: the second row of the list, a later year.
    click(&mut s, A_SETUP_MAP);
    let list = s.menu_handles.list.expect("the list of maps");
    let (r, k) = (s.ui.rect(list), s.scale.factor());
    click_at(&mut s, ((r.x + r.w / 2.0) * k, (r.y + r.h * 0.3) * k));
    let Screen::Menu(m) = &s.screen else {
        panic!("menu")
    };
    assert_eq!(m.data.sel, 1);
    click(&mut s, A_YEAR_UP);
    assert!(setup(&s).years_later > 0);
    click(&mut s, A_MAP_OK);
    assert!(setup(&s).years_later > 0, "OK keeps the year");
    click(&mut s, A_SETUP_OK);
    assert!(s.game().is_some(), "the game starts");
}

#[test]
fn trains_stations_and_buildings_open_their_own_window() {
    let Some(mut s) = playing() else {
        eprintln!("RT2_DIR is missing; skipping");
        return;
    };
    let co = s.player().expect("the player has a company");
    let (mine, rival) = s
        .with_world(|g, _| {
            let mine = bt::company_trains(g, co).first().copied();
            let rival = (g.trains.ordered().map(|t| t.slot as i32))
                .find(|&t| bt::rec(&g.trains, t).is_some_and(|r| r.i32(0x41) != co));
            (mine, rival)
        })
        .unwrap();
    // A train of the player: with Retire and Replace.
    for t in [mine, rival].into_iter().flatten() {
        s.open_info(InfoScreen::Trains);
        s.open_info(InfoScreen::TrainDetail(t as u32));
        assert_eq!(s.info_screen(), None, "no page of facts");
        assert!(matches!(top(&s), Some(Dialog::TrainEdit { train, .. }) if train == t));
        assert_eq!(
            shown(&s, build_dialogs::A_TE_REPLACE),
            s.train_owner(t) == co
        );
        // The next train belongs to the same company.
        click(&mut s, build_dialogs::A_TE_NEXT);
        let Some(Dialog::TrainEdit { train: next, .. }) = top(&s) else {
            panic!("{:?}", top(&s));
        };
        assert_eq!(s.train_owner(next), s.train_owner(t));
        s.key(KeyCode::Escape, true, false, None);
        assert!(!s.has_dialog());
    }
    // Orders to a train of a rival do nothing.
    if let Some(t) = rival {
        s.open_info(InfoScreen::TrainDetail(t as u32));
        let before = s.with_world(|g, _| bt::train_stops(g, t).len());
        s.build_dialog_activated(build_dialogs::A_TE_DELETE);
        s.build_dialog_activated(build_dialogs::A_TE_SELL);
        assert_eq!(s.with_world(|g, _| bt::train_stops(g, t).len()), before);
        assert!(matches!(top(&s), Some(Dialog::TrainEdit { train, .. }) if train == t));
        s.key(KeyCode::Escape, true, false, None);
    }
    // Any station, also a rival's.
    let stations = s
        .with_world(|g, _| {
            g.stations
                .ordered()
                .map(|r| r.slot as u32)
                .collect::<Vec<_>>()
        })
        .unwrap();
    for st in stations {
        s.open_info(InfoScreen::StationDetail(st));
        assert!(matches!(top(&s), Some(Dialog::Station { station }) if station == st as i32));
        s.key(KeyCode::Escape, true, false, None);
        assert!(!s.has_dialog());
    }
    // A click on the name of an own station lets you type over it; Escape leaves it as it was.
    let own = s
        .with_world(|g, _| bt::company_stations(g, co).first().copied())
        .flatten()
        .unwrap();
    let name = |s: &AppState| s.with_info(|i| i.station_name(own as u32)).unwrap();
    let old = name(&s);
    s.open_info(InfoScreen::StationDetail(own as u32));
    for (keys, end, expected) in [
        ("Nowhere", KeyCode::Escape, old.as_str()),
        ("Utrecht CS", KeyCode::Enter, "Utrecht CS"),
    ] {
        click(&mut s, build_dialogs::A_SD_NAME);
        for _ in 0..40 {
            s.key(KeyCode::Backspace, true, false, None);
        }
        for c in keys.chars() {
            s.key(KeyCode::KeyA, true, false, Some(&c.to_string()));
        }
        s.key(end, true, false, None);
        assert_eq!(name(&s), expected);
        assert!(matches!(top(&s), Some(Dialog::Station { station }) if station == own));
    }
    // Any other button keeps what was typed.
    click(&mut s, build_dialogs::A_SD_NAME);
    s.key(KeyCode::Backspace, true, false, None);
    click(&mut s, build_dialogs::A_SD_NEXT);
    assert_eq!(name(&s), "Utrecht C");
    s.key(KeyCode::Escape, true, false, None);
    assert!(!s.has_dialog());
    // From the lists of cities and industries: the box over the map, OK closes it.
    for list in [InfoScreen::Cities, InfoScreen::Industries] {
        s.open_info(list);
        s.info_row(0);
        assert_eq!(s.info_screen(), None);
        let Some(Dialog::Building(m, b)) = top(&s) else {
            panic!("{list:?}: {:?}", top(&s));
        };
        assert!(!m.title.is_empty() && b.shape.is_some());
        assert!(!b.supply.is_empty() || !b.demand.is_empty());
        click(&mut s, A_DLG_BTN + m.buttons.len() as u32 - 1);
        assert!(!s.has_dialog());
    }
}

/// After a wreck the player is offered another train for the same route.
#[test]
fn a_wrecked_train_can_be_replaced_by_one_with_its_route() {
    let Some(mut s) = playing() else {
        eprintln!("RT2_DIR is missing; skipping");
        return;
    };
    let co = s.player().expect("the player has a company");
    let trains = |s: &AppState| s.with_world(|g, _| bt::company_trains(g, co)).unwrap();
    let stops = |s: &AppState, t: i32| -> Vec<_> {
        s.with_world(|g, _| bt::train_stops(g, t))
            .unwrap()
            .iter()
            .map(|p| format!("{p:?}"))
            .collect()
    };
    let before = trains(&s);
    let wreck = *before.last().unwrap();
    let crash = rt2_sim::message::GameMessage::TrainCrashed {
        train: wreck,
        company: co,
        train_number: 7,
    };
    let ask = s.message_dialog(&crash).unwrap();
    // No: nothing happens.
    s.push_dialog(ask.clone());
    click(&mut s, A_DLG_BTN + 1);
    assert!(!s.has_dialog());
    // Yes: Purchase Train; what is bought there drives the route of the wreck.
    s.push_dialog(ask);
    click(&mut s, A_DLG_BTN);
    assert!(matches!(top(&s), Some(Dialog::TrainBuy { copy, .. }) if copy == wreck));
    click(&mut s, build_dialogs::A_TB_OK);
    let after = trains(&s);
    assert_eq!(after.len(), before.len() + 1);
    let new = *after.iter().find(|t| !before.contains(t)).unwrap();
    assert!(stops(&s, new).len() > 1);
    assert_eq!(stops(&s, new), stops(&s, wreck));
}
