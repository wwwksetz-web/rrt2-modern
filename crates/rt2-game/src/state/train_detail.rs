//! The train window laid out as the original's `traindtl.win`: the dashboard of the engine with
//! its oil, sand, water and throttle, the list of stops with the cars of each, and on the right
//! either the route map or the car list (the lever at the top switches between them). Every
//! position is a coordinate of the 1024x768 window.

use rt2_ui::{Align, Anchor, Color, Fill, Fit, FontStyle, Kind, Layout, NodeId, Ui, game_font};

use super::build_dialogs::{
    A_CLOSE, A_TE_FLEET, A_TE_LIST, A_TE_MAP, A_TE_NEXT, A_TE_PREV, A_TE_REPLACE, A_TE_SELL,
    A_TE_TAB,
};
use super::dialogs::Dialog;
use super::train_panel::{
    A_CL_ADD, A_CL_CANCEL, A_CL_CLEAR, A_CL_OK, A_CL_REMOVE, A_CL_SUGGEST, A_TP_CARS, A_TP_CLASS,
    A_TP_GOTO, A_TP_SELL, A_TP_SUGGEST, A_TP_THROTTLE_DEC, A_TP_THROTTLE_INC, A_TP_WAIT,
};
use super::{AppState, Screen};
use crate::artwork::buywin::Placed;
use crate::artwork::detailwin::{ROUTE_MAP, TrainDtlArt};
use crate::buildtools as bt;
use crate::info::money;

/// Per stop of the train: select its row, make it the next stop, change its stoplight, delete it.
pub(super) const A_TD_ROW: u32 = 11300;
pub(super) const A_TD_GOTO: u32 = 11400;
pub(super) const A_TD_WAIT: u32 = 11500;
pub(super) const A_TD_DEL: u32 = 11600;
pub(super) const A_TD_UP: u32 = 11700;
pub(super) const A_TD_DOWN: u32 = 11701;
/// The two radio buttons of the car list: all stations, this station.
pub(super) const A_TD_ALL: u32 = 11702;
pub(super) const A_TD_ONE: u32 = 11703;
const A_TD_LAST: u32 = 11710;

/// `Dialog::CarList::stop` for the cars of every stop (command value `0xff`).
pub(super) const ALL_STOPS: usize = 0xff;

const LIST: (f32, f32) = (27.0, 301.0);
const ROW_H: f32 = 67.0;
const ROWS: usize = 4;
const RIGHT: [f32; 4] = [490.0, 64.0, 509.0, 499.0];
const INFO: (f32, f32) = (26.0, 586.0);

const TEXT: Color = Color::rgb(0xff, 0xf8, 0xe4);
const HEAD: Color = Color::rgb(0xff, 0xdc, 0x8a);
const INK: Color = Color::rgb(0x1e, 0x16, 0x0a);
const DIM: Color = Color::rgb(0x7a, 0x6a, 0x4a);

pub(super) fn owns(a: u32) -> bool {
    (A_TD_ROW..=A_TD_LAST).contains(&a)
}

/// What the right side of the window shows.
pub(super) enum Pane<'a> {
    Map { sel: usize, confirm: bool },
    Cars { stop: usize, cargo: &'a [u8] },
}

/// The window's scale and root.
struct F {
    root: NodeId,
    s: f32,
}

impl F {
    fn at(&self, x: f32, y: f32, w: f32, h: f32) -> Layout {
        Layout::at(Anchor::TopLeft, w * self.s, h * self.s).offset(x * self.s, y * self.s)
    }

    fn font(&self, px: f32) -> FontStyle {
        game_font(1).with_size((px * self.s).round().max(8.0))
    }

    #[allow(clippy::too_many_arguments)]
    fn text(&self, ui: &mut Ui, t: &str, px: f32, c: Color, a: Align, r: [f32; 4]) {
        // Long names shrink to the room they have.
        let need = 0.62 * px * t.chars().count() as f32;
        let px = if need > r[2] {
            (px * r[2] / need).max(px * 0.6)
        } else {
            px
        };
        ui.add(
            self.root,
            Kind::Label {
                text: t.to_owned(),
                font: self.font(px),
                color: c,
                align: a,
                wrap: false,
            },
            self.at(r[0], r[1], r[2], r[3]),
        );
    }

    fn image(&self, ui: &mut Ui, p: &Placed, x: f32, y: f32) {
        ui.add(
            self.root,
            Kind::Image {
                sprite: p.sprite,
                fit: Fit::Stretch,
            },
            self.at(x + p.x as f32, y + p.y as f32, p.w, p.h),
        );
    }

    fn hot(&self, ui: &mut Ui, action: u32, enabled: bool, r: [f32; 4]) {
        ui.add(
            self.root,
            Kind::Hotspot {
                action,
                on: false,
                enabled,
            },
            self.at(r[0], r[1], r[2], r[3]),
        );
    }

    /// A button of the original's metal with its caption.
    #[allow(clippy::too_many_arguments)]
    fn metal(
        &self,
        ui: &mut Ui,
        art: Option<(rt2_ui::SpriteId, rt2_ui::SpriteId)>,
        text: &str,
        px: f32,
        action: u32,
        enabled: bool,
        r: [f32; 4],
    ) {
        let l = self.at(r[0], r[1], r[2], r[3]);
        match art {
            Some((up, down)) if enabled => ui.add(
                self.root,
                Kind::Icon {
                    up: Some(up),
                    down: Some(down),
                    fallback: String::new(),
                    font: self.font(px),
                    action,
                    on: false,
                },
                l,
            ),
            Some((up, _)) => ui.add(
                self.root,
                Kind::Image {
                    sprite: up,
                    fit: Fit::Stretch,
                },
                l,
            ),
            None => ui.add(
                self.root,
                Kind::Button {
                    text: String::new(),
                    font: self.font(px),
                    action,
                    enabled,
                    hotkey: None,
                },
                l,
            ),
        };
        let ink = if enabled { INK } else { DIM };
        let pad = r[2] * 0.08;
        self.text(
            ui,
            text,
            px,
            ink,
            Align::Center,
            [r[0] + pad, r[1], r[2] - 2.0 * pad, r[3]],
        );
    }
}

/// The picture of an instrument for a reading of `v` percent.
fn reading(set: &[Placed], v: f32) -> Option<&Placed> {
    let last = set.len().checked_sub(1)?;
    set.get(((v / 100.0).clamp(0.0, 1.0) * last as f32).round() as usize)
}

/// Side view record of vehicle type `v` (`vehicle_table +0x27`).
fn side_record(data: &rt2_sim::data::GameData, v: usize) -> usize {
    usize::from(
        data.image
            .u16(rt2_sim::data::ADDR_VEHICLE_TABLE + v as u32 * 0x39 + 0x27),
    )
}

/// The car that carries `cargo` in `year`: `vehicle_table +0x1c`, `+0x1e` are its first and last
/// year. Without one for the year, any car for the cargo.
fn car_type(data: &rt2_sim::data::GameData, cargo: u8, year: i32) -> Option<(usize, bool)> {
    let of = |v: usize| {
        let a = rt2_sim::data::ADDR_VEHICLE_TABLE + v as u32 * 0x39;
        (
            i32::from(data.image.u16(a + 0x1c)),
            i32::from(data.image.u16(a + 0x1e)),
        )
    };
    let mut any = None;
    for (v, t) in data.vehicles.iter().enumerate() {
        if t.species == 2 && t.cargo == cargo {
            let (from, to) = of(v);
            if (from..=to).contains(&year) {
                return Some((v, true));
            }
            any = any.or(Some((v, false)));
        }
    }
    any
}

impl AppState {
    pub(super) fn car_picture(&self, cargo: u8) -> Option<Placed> {
        let (year, _) = self.date_ym();
        let data = self.data.as_ref()?;
        let (v, _) = car_type(data, cargo, year)?;
        *self.dialog_art.buy.side.get(side_record(data, v))?
    }

    /// Draws cars side by side from `x`, their wheels at `bottom`, `k` times their size but never
    /// wider than `room`; returns the place of each.
    #[allow(clippy::too_many_arguments)]
    fn draw_cars(
        &self,
        ui: &mut Ui,
        f: &F,
        cars: &[u8],
        x: f32,
        bottom: f32,
        k: f32,
        room: f32,
    ) -> Vec<[f32; 4]> {
        let pics: Vec<Option<Placed>> = cars.iter().map(|&c| self.car_picture(c)).collect();
        let w = |p: &Option<Placed>| p.map_or(40.0, |p| p.w);
        let total: f32 = pics.iter().map(|p| w(p) + 2.0).sum();
        let k = k.min(room / total.max(1.0));
        let mut x = x;
        let mut out = Vec::new();
        for (p, &c) in pics.iter().zip(cars) {
            let cw = w(p) * k;
            let h = p.map_or(18.0, |p| p.h) * k;
            match p {
                Some(p) => {
                    ui.add(
                        f.root,
                        Kind::Image {
                            sprite: p.sprite,
                            fit: Fit::Stretch,
                        },
                        f.at(x, bottom - h, cw, h),
                    );
                }
                None => {
                    let n = self.with_info(|i| i.cargo_label(c)).unwrap_or_default();
                    f.text(ui, &n, 9.0, TEXT, Align::Left, [x, bottom - h, cw, h]);
                }
            }
            out.push([x, bottom - h, cw, h]);
            x += cw + 2.0 * k;
        }
        out
    }

    /// First visible row of the stop list: the chosen offset, else the row that shows `sel`.
    fn first_stop(&self, n: usize) -> usize {
        self.stop_scroll.min(n.saturating_sub(ROWS))
    }

    pub(super) fn build_train_window(&self, ui: &mut Ui, train: i32, pane: Pane) {
        let Some(td) = &self.dialog_art.detail.traindtl else {
            return;
        };
        let (cw, ch) = ui.logical_size();
        let s = (cw / 1024.0).min(ch / 768.0);
        let root = ui.add_root(
            Kind::Panel {
                fill: Fill::Solid(Color::rgb(0x10, 0x10, 0x10)),
            },
            Layout::at(Anchor::Center, 1024.0 * s, 768.0 * s),
        );
        let f = F { root, s };
        let panel = self.with_info(|i| i.train_panel(train as u32)).flatten();
        let kind = usize::from(panel.and_then(|p| p.kind).unwrap_or(0)).min(2);
        if let Some(frame) = td.frames[kind].or(td.frames[0]) {
            ui.add(
                root,
                Kind::Image {
                    sprite: frame,
                    fit: Fit::Stretch,
                },
                f.at(0.0, 0.0, 1024.0, 768.0),
            );
        }
        // ---- the instruments ----------------------------------------------------------------
        if let Some(p) = panel {
            let mut put = |set: &[Placed], v: f32| {
                if let Some(i) = reading(set, v) {
                    f.image(ui, i, 0.0, 0.0);
                }
            };
            put(&td.oil[kind], p.oil);
            put(&td.sand[kind], p.sand);
            if kind == 0 {
                put(&td.water, p.water);
            }
            put(&td.throttle[kind], p.throttle);
            // Above the middle of the lever is faster, below it slower (right and left for the
            // lever of a diesel or an electric engine). The number is easier to read than it.
            let r = if kind == 0 {
                [445.0, 7.0, 45.0, 158.0]
            } else {
                [84.0, 205.0, 200.0, 75.0]
            };
            let (slow, fast) = if kind == 0 {
                (
                    [r[0], r[1] + r[3] / 2.0, r[2], r[3] / 2.0],
                    [r[0], r[1], r[2], r[3] / 2.0],
                )
            } else {
                (
                    [r[0], r[1], r[2] / 2.0, r[3]],
                    [r[0] + r[2] / 2.0, r[1], r[2] / 2.0, r[3]],
                )
            };
            f.hot(ui, A_TP_THROTTLE_DEC, true, slow);
            f.hot(ui, A_TP_THROTTLE_INC, true, fast);
            let at = if kind == 0 {
                [430.0, 166.0, 58.0, 18.0]
            } else {
                [150.0, 270.0, 70.0, 18.0]
            };
            f.text(
                ui,
                &format!("{:.0}%", p.throttle),
                13.0,
                TEXT,
                Align::Center,
                at,
            );
        }
        let cars_mode = matches!(pane, Pane::Cars { .. });
        if let Some(l) = &td.lever[usize::from(cars_mode)] {
            f.image(ui, l, 0.0, 0.0);
        }
        let stops = self
            .with_world(|s, _| bt::train_stops(s, train))
            .unwrap_or_default();
        let sel = match pane {
            Pane::Map { sel, .. } => sel.min(stops.len().saturating_sub(1)),
            Pane::Cars { stop, .. } => stop,
        };
        // The lever: map on the left, cars on the right.
        f.hot(
            ui,
            if cars_mode { A_CL_CANCEL } else { A_TD_LAST },
            cars_mode,
            [587.0, 12.0, 93.0, 45.0],
        );
        f.hot(
            ui,
            A_TP_CARS,
            !cars_mode && !stops.is_empty() && self.commands_train(train),
            [807.0, 12.0, 93.0, 45.0],
        );
        self.train_stop_rows(ui, &f, td, train, &stops, sel, cars_mode);
        match pane {
            Pane::Map { confirm, .. } => {
                self.train_route_map(ui, &f, td, train, &stops);
                self.train_facts(ui, &f, td, train, confirm);
            }
            Pane::Cars { stop, cargo } => {
                self.train_car_pane(ui, &f, td, train, &stops, stop, cargo);
                self.train_station_facts(ui, &f, &stops, stop);
            }
        }
        self.train_bottom_bar(ui, &f, train, sel, cars_mode, stops.len());
    }

    fn stop_name(&self, st: &bt::Stop) -> String {
        if st.waypoint {
            self.texts.a("waypoint")
        } else {
            self.with_info(|i| i.station_name(st.station as u32))
                .unwrap_or_default()
        }
    }

    #[allow(clippy::too_many_arguments)]
    fn train_stop_rows(
        &self,
        ui: &mut Ui,
        f: &F,
        td: &TrainDtlArt,
        train: i32,
        stops: &[bt::Stop],
        sel: usize,
        cars_mode: bool,
    ) {
        let t = &self.texts;
        let next = self
            .with_world(|s, _| {
                bt::rec(&s.trains, train).map_or(-1, |r| i32::from(r.u8(0x3c) as i8))
            })
            .unwrap_or(-1);
        let started = self
            .with_world(|s, _| bt::rec(&s.trains, train).is_some_and(|r| r.u8(0x99) == 0))
            .unwrap_or(true);
        let orders = self.commands_train(train);
        let first = self.first_stop(stops.len());
        for (i, st) in stops.iter().enumerate().skip(first).take(ROWS) {
            let y = LIST.1 + (i - first) as f32 * ROW_H;
            // The selected row lies in shadow.
            if i == sel || sel == ALL_STOPS {
                ui.add(
                    f.root,
                    Kind::Panel {
                        fill: Fill::Solid(Color(0, 0, 0, 0x78)),
                    },
                    f.at(LIST.0, y, 402.0, ROW_H - 1.0),
                );
            }
            f.hot(
                ui,
                A_TD_ROW + i as u32,
                true,
                [LIST.0, y, 402.0, ROW_H - 1.0],
            );
            self.draw_cars(ui, f, &st.cargo, LIST.0 + 6.0, y + 33.0, 0.85, 372.0);
            if let Some(l) = &td.lights[usize::from(st.wait.min(2))] {
                f.image(ui, l, LIST.0 + 381.0, y + 3.0);
            }
            if let Some(l) = &td.row_line {
                f.image(ui, l, LIST.0, y + ROW_H - 37.0);
            }
            let here = i as i32 == next;
            if let Some(a) = &td.arrows[usize::from(!here)] {
                ui.add(
                    f.root,
                    Kind::Image {
                        sprite: a.sprite,
                        fit: Fit::Stretch,
                    },
                    f.at(LIST.0 + 2.0, y + 41.0, 118.0, 21.0),
                );
            }
            if here {
                let caption = if started {
                    t.get(201, "Next Station")
                } else {
                    t.get(2313, "Start Station")
                };
                f.text(
                    ui,
                    &caption,
                    11.5,
                    INK,
                    Align::Center,
                    [LIST.0 + 4.0, y + 41.0, 100.0, 21.0],
                );
            }
            f.text(
                ui,
                &self.stop_name(st),
                16.0,
                TEXT,
                Align::Center,
                [LIST.0 + 124.0, y + 39.0, 206.0, 25.0],
            );
            if !cars_mode && orders {
                f.metal(
                    ui,
                    td.plate,
                    &t.a("Delete"),
                    12.0,
                    A_TD_DEL + i as u32,
                    stops.len() > 1,
                    [LIST.0 + 337.0, y + 37.0, 60.0, 25.0],
                );
                let mine = i == sel;
                f.hot(
                    ui,
                    if mine {
                        A_TP_GOTO
                    } else {
                        A_TD_GOTO + i as u32
                    },
                    true,
                    [LIST.0, y + 39.0, 122.0, 25.0],
                );
                f.hot(
                    ui,
                    if mine {
                        A_TP_WAIT
                    } else {
                        A_TD_WAIT + i as u32
                    },
                    !st.waypoint,
                    [LIST.0 + 374.0, y + 1.0, 28.0, 34.0],
                );
            }
        }
        // The scroll bar beside it.
        if let Some([up, _, down, _, track, thumb]) = &td.scroll {
            let x = LIST.0 + 407.0;
            f.image(ui, up, x, LIST.1);
            f.image(ui, track, x, LIST.1 + 28.0);
            f.image(ui, down, x, LIST.1 + 238.0);
            let max = stops.len().saturating_sub(ROWS);
            let k = if max == 0 {
                0.0
            } else {
                first as f32 / max as f32
            };
            f.image(ui, thumb, x + 6.0, LIST.1 + 32.0 + (201.0 - thumb.h) * k);
            f.hot(ui, A_TD_UP, first > 0, [x, LIST.1, 27.0, 27.0]);
            f.hot(ui, A_TD_DOWN, first < max, [x, LIST.1 + 238.0, 27.0, 28.0]);
        }
    }

    // ---- the route map ----------------------------------------------------------------------

    fn train_route_map(
        &self,
        ui: &mut Ui,
        f: &F,
        td: &TrainDtlArt,
        train: i32,
        stops: &[bt::Stop],
    ) {
        let co = self.train_owner(train);
        let Screen::Game(g) = &self.screen else {
            return;
        };
        let Some(save) = g.world.save_ref() else {
            return;
        };
        let m = routemap::Fitted::new(&save.map);
        let key = routemap::key(save, stops, co);
        if *self.route_map_key.borrow() != Some(key) {
            self.sprite_uploads
                .borrow_mut()
                .push((td.map, routemap::paint(save, stops, co)));
            *self.route_map_key.borrow_mut() = Some(key);
        }
        ui.add(
            f.root,
            Kind::Image {
                sprite: td.map,
                fit: Fit::Stretch,
            },
            f.at(RIGHT[0], RIGHT[1], RIGHT[2], RIGHT[3]),
        );
        let k = RIGHT[2] / ROUTE_MAP.0 as f32;
        ui.add(
            f.root,
            Kind::Cells {
                cols: 1,
                rows: 1,
                colors: std::sync::Arc::new(vec![Color(0, 0, 0, 0)]),
                action: A_TE_MAP,
            },
            f.at(
                RIGHT[0] + m.x as f32 * k,
                RIGHT[1] + m.y as f32 * k,
                m.w as f32 * k,
                m.h as f32 * k,
            ),
        );
    }

    // ---- the information under it -----------------------------------------------------------

    fn train_facts(&self, ui: &mut Ui, f: &F, td: &TrainDtlArt, train: i32, confirm: bool) {
        let t = &self.texts;
        let (year, _) = self.date_ym();
        let Some(page) = self.with_info(|i| i.train_page(train as u32)) else {
            return;
        };
        let panel = self.with_info(|i| i.train_panel(train as u32)).flatten();
        let Some((ledger, heading, speed, halted, consist)) = self.with_world(|s, data| {
            let r = bt::rec(&s.trains, train);
            let r = r.as_ref();
            // Trains of old files start counting from the filler of a fresh record.
            const FILLER: i32 = 0xf00d_baad_u32 as i32;
            let cat = |base: usize| {
                [0, 1, 2, 3].map(|c| {
                    let v = r.map_or(0, |r| r.i32(base + 4 * c));
                    let v = if (i64::from(v) - i64::from(FILLER)).abs() < 100_000_000 {
                        v - FILLER
                    } else {
                        v
                    };
                    // No train earns or costs this much: what an old file never filled in.
                    if v.unsigned_abs() < 20_000_000 { v } else { 0 }
                })
            };
            let mut ids = Vec::new();
            let mut id = r.map_or(0, |r| r.i32(0));
            while id > 0 && ids.len() < 12 {
                let Some(c) = bt::rec(&s.pool_70, id) else {
                    break;
                };
                ids.push(side_record(data, usize::from(c.u8(8))));
                let next = i32::from(c.i16(2));
                if next == id {
                    break;
                }
                id = next;
            }
            (
                [cat(0x13d), cat(0xfd)],
                r.map_or(-1, |r| i32::from(r.u8(0x3c) as i8)),
                r.map_or(0, |r| r.i32(0x69) >> 16),
                r.is_some_and(|r| r.u8(0x99) != 0),
                ids,
            )
        }) else {
            return;
        };
        // The train itself.
        let mut x = INFO.0 + 14.0;
        for rec in consist {
            if let Some(Some(p)) = self.dialog_art.buy.side.get(rec) {
                if p.w < 4.0 {
                    continue;
                }
                if x + p.w > 985.0 {
                    break;
                }
                ui.add(
                    f.root,
                    Kind::Image {
                        sprite: p.sprite,
                        fit: Fit::Stretch,
                    },
                    f.at(x, INFO.1 + 32.0 - p.h, p.w, p.h),
                );
                x += p.w + 2.0;
            }
        }
        let status = match panel {
            Some(p) if p.broken => t.a("broken down"),
            _ if halted => t.a("stopped"),
            _ => t.a("running"),
        };
        let stops = self
            .with_world(|s, _| bt::train_stops(s, train))
            .unwrap_or_default();
        let mph = t.get(203, "%1 mph").replace("%1", &speed.to_string());
        let mut lines = vec![format!("{} ({status})", page.title)];
        lines.push(match stops.get(heading.max(0) as usize) {
            Some(s) => t
                .get(235, "Heading for %1 at %2")
                .replace("%1", &self.stop_name(s))
                .replace("%2", &mph),
            None => t.get(236, "Currently has no station to go to."),
        });
        if let Some(p) = panel {
            lines.push(
                t.get(207, "Train weight %1 tons")
                    .replace("%1", &p.tons.to_string()),
            );
            lines.push(if p.age == 0 {
                t.get(237, "Engine is brand new")
            } else {
                t.get(238, "Engine age %1 year(s)")
                    .replace("%1", &p.age.to_string())
            });
        }
        if let Some(c) = self.with_world(|s, data| {
            rt2_sim::trainstep::motion::train_breakdown_chance_from_save(
                s,
                data,
                train,
                year as u16,
            )
        }) {
            lines.push(
                t.get(2702, "Breakdown chance per year:  %1")
                    .replace("%1", &format!("{:.1}%", c * 100.0)),
            );
        }
        let top = INFO.1 + 36.0;
        for (i, l) in lines.iter().enumerate() {
            f.text(
                ui,
                l,
                if i == 0 { 14.5 } else { 13.5 },
                if i == 0 { HEAD } else { TEXT },
                Align::Left,
                [INFO.0 + 14.0, top + i as f32 * 16.5, 380.0, 16.5],
            );
        }
        // Money: the whole life of the train and this year.
        let heads = [t.get(54, "Lifetime"), year.to_string()];
        for (c, h) in heads.iter().enumerate() {
            f.text(
                ui,
                h,
                13.5,
                HEAD,
                Align::Right,
                [560.0 + c as f32 * 120.0, INFO.1 + 34.0, 115.0, 15.0],
            );
        }
        let names = [
            t.get(984, "Revenue"),
            t.get(985, "Engine Maint."),
            t.get(986, "Car Maint."),
            t.get(987, "Fuel"),
            t.get(139, "Total"),
        ];
        for (r, name) in names.iter().enumerate() {
            let y = INFO.1 + 49.0 + r as f32 * 14.3;
            let color = if r == 4 { HEAD } else { TEXT };
            f.text(ui, name, 13.5, color, Align::Right, [410.0, y, 145.0, 14.3]);
            for (c, col) in ledger.iter().enumerate() {
                let v = if r == 4 { col.iter().sum() } else { col[r] };
                f.text(
                    ui,
                    &money(f64::from(v)),
                    13.5,
                    color,
                    Align::Right,
                    [560.0 + c as f32 * 120.0, y, 115.0, 14.3],
                );
            }
        }
        // The train of another company: whose it is, in place of the buttons.
        if !self.commands_train(train) {
            let owner = self.train_owner(train) as u32;
            let name = self
                .with_info(|i| i.company_name(owner))
                .unwrap_or_default();
            return f.text(
                ui,
                &name,
                15.0,
                HEAD,
                Align::Center,
                [806.0, INFO.1 + 54.0, 186.0, 24.0],
            );
        }
        let allowed = self
            .with_world(|s, _| bt::permitted(s, bt::PERM_RETIRE_TRAIN))
            .unwrap_or(false);
        f.metal(
            ui,
            td.plate,
            &t.get(427, "Retire"),
            13.0,
            A_TE_SELL,
            allowed,
            [886.0, INFO.1 + 42.0, 96.0, 30.0],
        );
        f.metal(
            ui,
            td.plate,
            &t.get(429, "Replace"),
            13.0,
            A_TE_REPLACE,
            true,
            [886.0, INFO.1 + 82.0, 96.0, 30.0],
        );
        if confirm {
            f.text(
                ui,
                &t.a("Click again to sell"),
                12.0,
                HEAD,
                Align::Right,
                [760.0, INFO.1 + 24.0, 222.0, 16.0],
            );
        }
    }

    // ---- the car list -----------------------------------------------------------------------

    #[allow(clippy::too_many_arguments)]
    fn train_car_pane(
        &self,
        ui: &mut Ui,
        f: &F,
        td: &TrainDtlArt,
        train: i32,
        stops: &[bt::Stop],
        stop: usize,
        cargo: &[u8],
    ) {
        let t = &self.texts;
        if let Some(b) = &td.brackets {
            f.image(ui, b, 0.0, 0.0);
        }
        // Which stops the list is for.
        f.text(
            ui,
            &t.get(140, "Car list at:"),
            14.0,
            HEAD,
            Align::Right,
            [500.0, 76.0, 120.0, 22.0],
        );
        let all = stop == ALL_STOPS;
        let here = if all { self.stop_sel } else { stop };
        let name = stops
            .get(here)
            .map_or_else(String::new, |s| self.stop_name(s));
        for (x, w, on, action, label) in [
            (632.0, 150.0, all, A_TD_ALL, t.get(141, "All Stations")),
            (806.0, 182.0, !all, A_TD_ONE, name),
        ] {
            if let Some((off, lit)) = td.radio {
                ui.add(
                    f.root,
                    Kind::Image {
                        sprite: if on { lit } else { off },
                        fit: Fit::Stretch,
                    },
                    f.at(x, 80.0, 15.0, 15.0),
                );
            }
            f.text(
                ui,
                &label,
                14.0,
                TEXT,
                Align::Left,
                [x + 21.0, 76.0, w - 21.0, 22.0],
            );
            f.hot(ui, action, true, [x - 4.0, 70.0, w + 4.0, 34.0]);
        }
        // The cars on the train: a click takes one off.
        let places = self.draw_cars(ui, f, cargo, 500.0, 134.0, 1.0, 488.0);
        for (i, r) in places.iter().enumerate() {
            f.hot(ui, A_CL_REMOVE + i as u32, true, [r[0], 106.0, r[2], 30.0]);
        }
        // The cars of this station's cargo first, then every other one.
        let (year, _) = self.date_ym();
        let supplied: Vec<u8> = stops
            .get(here)
            .filter(|s| !all && !s.waypoint)
            .and_then(|st| {
                self.with_world(|s, _| {
                    bt::rec(&s.stations, st.station).map(|r| {
                        (0..0x2cu8)
                            .filter(|&c| r.u8(0x169 + usize::from(c)) != 0)
                            .collect()
                    })
                })
            })
            .flatten()
            .unwrap_or_default();
        let choices: Vec<(u8, String)> = self
            .with_info(|i| i.car_choices(year))
            .unwrap_or_default()
            .into_iter()
            .filter(|(c, _)| {
                self.data
                    .as_ref()
                    .and_then(|d| car_type(d, *c, year))
                    .is_some_and(|(_, now)| now || supplied.contains(c))
            })
            .collect();
        let (mine, other): (Vec<_>, Vec<_>) =
            choices.into_iter().partition(|(c, _)| supplied.contains(c));
        let per_row = |n: usize| match n {
            0..=20 => 5,
            21..=30 => 6,
            _ => 7,
        };
        let cols = per_row(other.len());
        let rows = |n: usize| n.div_ceil(cols);
        let lines = (rows(mine.len()).max(1) + rows(other.len())) as f32;
        let row_h = ((505.0 - 140.0 - 2.0 * 24.0) / lines).min(48.0);
        let mut y = 140.0;
        for (head, set) in [
            (t.get(142, "Cars Supplied By This Station"), &mine),
            (t.get(143, "Other Cars Available"), &other),
        ] {
            if set.is_empty() && all {
                continue;
            }
            f.text(
                ui,
                &head,
                15.0,
                HEAD,
                Align::Center,
                [500.0, y, 488.0, 24.0],
            );
            y += 24.0;
            let cell = 488.0 / cols as f32;
            for (k, (c, name)) in set.iter().enumerate() {
                let x = 500.0 + (k % cols) as f32 * cell;
                let cy = y + (k / cols) as f32 * row_h;
                let foot = cy + row_h - 15.0;
                if let Some(p) = self.car_picture(*c) {
                    let z = ((cell - 8.0) / p.w).min((row_h - 17.0) / p.h).min(1.0);
                    ui.add(
                        f.root,
                        Kind::Image {
                            sprite: p.sprite,
                            fit: Fit::Stretch,
                        },
                        f.at(x + (cell - p.w * z) / 2.0, foot - p.h * z, p.w * z, p.h * z),
                    );
                }
                f.text(
                    ui,
                    name,
                    12.0,
                    TEXT,
                    Align::Center,
                    [x + 2.0, foot, cell - 4.0, 14.0],
                );
                f.hot(
                    ui,
                    A_CL_ADD + u32::from(*c),
                    cargo.len() < 6,
                    [x + 1.0, cy + 1.0, cell - 2.0, row_h - 2.0],
                );
            }
            y += rows(set.len()).max(1) as f32 * row_h;
        }
        for (art, (x, text, action)) in td.ovals.iter().zip([
            (502.0, t.a("Clear"), A_CL_CLEAR),
            (807.0, t.get(crate::text::id::OK, "OK"), A_CL_OK),
            (907.0, t.get(crate::text::id::CANCEL, "Cancel"), A_CL_CANCEL),
        ]) {
            f.metal(ui, *art, &text, 14.0, action, true, [x, 509.0, 82.0, 46.0]);
        }
        let suggest = !all
            && self
                .with_info(|i| !i.auto_consist_for_stop(train, stop).is_empty())
                .unwrap_or(false);
        f.metal(
            ui,
            td.plate,
            &t.a("Suggest"),
            13.0,
            A_CL_SUGGEST,
            suggest,
            [640.0, 519.0, 110.0, 28.0],
        );
    }

    /// Under the car list: what the station supplies and what it wants, with the price it pays.
    fn train_station_facts(&self, ui: &mut Ui, f: &F, stops: &[bt::Stop], stop: usize) {
        let here = if stop == ALL_STOPS {
            self.stop_sel
        } else {
            stop
        };
        let Some(st) = stops.get(here).filter(|s| !s.waypoint) else {
            return;
        };
        f.text(
            ui,
            &self.stop_name(st),
            15.0,
            HEAD,
            Align::Center,
            [INFO.0, INFO.1 + 3.0, 973.0, 18.0],
        );
        self.draw_station_goods(ui, f.root, f.s, st.station);
    }

    /// Supply and demand of a station in the box at the foot of its window and of the car list:
    /// a car for each cargo, the loads that wait and the price. `s` scales the 1024x768 window.
    pub(super) fn draw_station_goods(&self, ui: &mut Ui, root: NodeId, s: f32, station: i32) {
        let t = &self.texts;
        let f = &F { root, s };
        let rows = self
            .with_info(|i| i.station_trade(station as u32))
            .unwrap_or_default();
        let supply: Vec<_> = rows
            .iter()
            .filter(|r| r.supplied || r.waiting > 0)
            .collect();
        let mut demand: Vec<_> = rows.iter().filter(|r| r.price > 0).collect();
        demand.sort_by_key(|r| std::cmp::Reverse(r.price));
        // Both sides share the width by the number of their cars.
        let (ns, nd) = (supply.len().clamp(4, 9), demand.len().clamp(4, 14));
        let cell = (953.0 / (ns + nd) as f32).min(78.0);
        let half = 486.0f32.clamp(ns as f32 * cell + 5.0, 968.0 - nd as f32 * cell);
        let (wide_s, wide_d) = (half - 5.0, 968.0 - half);
        for (x, w, head) in [
            (INFO.0 + 5.0, wide_s, t.get(191, "Supply")),
            (INFO.0 + half, wide_d, t.get(192, "Demand")),
        ] {
            f.text(
                ui,
                &head,
                14.0,
                HEAD,
                Align::Center,
                [x, INFO.1 + 16.0, w, 18.0],
            );
        }
        for (x0, w, n, set, wants) in [
            (INFO.0 + 5.0, wide_s, ns, supply, false),
            (INFO.0 + half, wide_d, nd, demand, true),
        ] {
            let x0 = x0 + (w - cell * set.len().min(n) as f32) / 2.0;
            for (k, r) in set.iter().take(n).enumerate() {
                let x = x0 + k as f32 * cell;
                let foot = INFO.1 + 104.0;
                if let Some(p) = self.car_picture(r.cargo) {
                    let z = ((cell - 8.0) / p.w).min(1.0);
                    ui.add(
                        f.root,
                        Kind::Image {
                            sprite: p.sprite,
                            fit: Fit::Stretch,
                        },
                        f.at(x + (cell - p.w * z) / 2.0, foot - p.h * z, p.w * z, p.h * z),
                    );
                }
                f.text(
                    ui,
                    &r.name,
                    11.5,
                    TEXT,
                    Align::Center,
                    [x + 1.0, foot, cell - 2.0, 16.0],
                );
                if wants {
                    // One plate per step of the price, stacked in threes.
                    for i in 0..u32::from(r.price.min(9)) {
                        ui.add(
                            f.root,
                            Kind::Panel {
                                fill: Fill::Solid(HEAD),
                            },
                            f.at(
                                x + cell / 2.0 - 20.0 + (i % 3) as f32 * 14.0,
                                foot - 32.0 - (i / 3) as f32 * 9.0,
                                12.0,
                                6.0,
                            ),
                        );
                    }
                } else {
                    f.text(
                        ui,
                        &r.waiting.to_string(),
                        17.0,
                        TEXT,
                        Align::Center,
                        [x, foot - 58.0, cell, 22.0],
                    );
                }
            }
        }
    }

    // ---- the bar at the bottom ----------------------------------------------------------------

    fn train_bottom_bar(
        &self,
        ui: &mut Ui,
        f: &F,
        train: i32,
        sel: usize,
        cars_mode: bool,
        n_stops: usize,
    ) {
        let t = &self.texts;
        let det = &self.dialog_art.detail;
        for p in [det.odbottom_bg, det.odbottom_tabs_trains]
            .into_iter()
            .flatten()
        {
            f.image(ui, &p, 0.0, 0.0);
        }
        for i in 0..4u32 {
            f.hot(
                ui,
                A_TE_TAB + i,
                !cars_mode,
                [2.0 + 45.0 * i as f32, 730.0, 45.0, 35.0],
            );
        }
        if !cars_mode && self.commands_train(train) {
            let class = self
                .with_info(|i| i.train_panel(train as u32))
                .flatten()
                .map_or(2, |p| p.class.min(3));
            let sell = self
                .with_info(|i| i.stop_sell_mode(train as u32, sel))
                .unwrap_or(0);
            let has = n_stops > 0;
            let suggest = has
                && self
                    .with_info(|i| !i.auto_consist_for_stop(train, sel).is_empty())
                    .unwrap_or(false);
            let sell_names = [
                t.a("Sell demanded"),
                t.a("Store the rest"),
                t.a("Sell all"),
                t.a("Keep the rest"),
            ];
            let items = [
                (
                    format!("{}: {}", t.a("Class"), self.train_class_name(class)),
                    A_TP_CLASS,
                    true,
                ),
                (sell_names[usize::from(sell & 3)].clone(), A_TP_SELL, has),
                (t.a("Suggest"), A_TP_SUGGEST, suggest),
                (t.a("Fleet Manager..."), A_TE_FLEET, true),
            ];
            for (i, (text, action, enabled)) in items.into_iter().enumerate() {
                let w = 156.0;
                let need = 0.62 * 13.0 * text.chars().count() as f32;
                let px = 13.0 * (w * 0.9 / need).clamp(0.6, 1.0);
                ui.add(
                    f.root,
                    Kind::Button {
                        text,
                        font: f.font(px),
                        action,
                        enabled,
                        hotkey: None,
                    },
                    f.at(194.0 + i as f32 * (w + 6.0), 737.0, w, 27.0),
                );
            }
        }
        for (art, action, r) in [
            (det.odbottom_prev, A_TE_PREV, [845.0, 735.0, 32.0, 29.0]),
            (det.odbottom_next, A_TE_NEXT, [880.0, 735.0, 32.0, 29.0]),
            (det.odbottom_list, A_TE_LIST, [916.0, 735.0, 40.0, 31.0]),
        ] {
            f.metal(ui, art, "", 14.0, action, !cars_mode, r);
        }
        f.metal(
            ui,
            det.odbottom_ok,
            &t.get(1825, "Exit"),
            15.0,
            if cars_mode { A_CL_CANCEL } else { A_CLOSE },
            true,
            [962.0, 734.0, 60.0, 32.0],
        );
    }

    // ---- actions ------------------------------------------------------------------------------

    pub(super) fn train_detail_activated(&mut self, a: u32) -> bool {
        let Some(d) = self.top_build_dialog() else {
            return false;
        };
        if self.refuses_order(a) {
            return true;
        }
        let n = |s: &AppState, train| {
            s.with_world(|g, _| bt::train_stops(g, train).len())
                .unwrap_or(0)
        };
        match (a, d) {
            (A_TD_UP, _) => self.stop_scroll = self.stop_scroll.saturating_sub(1),
            (A_TD_DOWN, Dialog::TrainEdit { train, .. } | Dialog::CarList { train, .. }) => {
                self.stop_scroll = self.first_stop(n(self, train)) + 1;
            }
            (a, Dialog::TrainEdit { train, .. }) if (A_TD_ROW..A_TD_ROW + 100).contains(&a) => {
                let row = (a - A_TD_ROW) as usize;
                let twice = self
                    .stop_click
                    .is_some_and(|(at, r)| r == row && self.clock_ms - at <= 450);
                self.stop_click = Some((self.clock_ms, row));
                self.select_stop(train, row);
                if twice {
                    self.stop_click = None;
                    self.train_panel_activated(A_TP_CARS);
                }
                return true;
            }
            (a, Dialog::CarList { train, .. }) if (A_TD_ROW..A_TD_ROW + 100).contains(&a) => {
                self.show_cars_of(train, (a - A_TD_ROW) as usize);
                return true;
            }
            (A_TD_ALL, Dialog::CarList { train, stop, cargo }) => {
                if stop != ALL_STOPS {
                    self.stop_sel = stop;
                }
                self.set_top(Dialog::CarList {
                    train,
                    stop: ALL_STOPS,
                    cargo,
                });
                return true;
            }
            (A_TD_ONE, Dialog::CarList { train, stop, cargo }) => {
                let stop = if stop == ALL_STOPS {
                    self.stop_sel
                } else {
                    stop
                };
                self.set_top(Dialog::CarList { train, stop, cargo });
                return true;
            }
            (a, Dialog::TrainEdit { train, .. }) if (A_TD_GOTO..A_TD_UP).contains(&a) => {
                let row = ((a - A_TD_GOTO) % 100) as usize;
                self.select_stop(train, row);
                match a {
                    A_TD_GOTO..A_TD_WAIT => {
                        self.train_panel_activated(A_TP_GOTO);
                    }
                    A_TD_WAIT..A_TD_DEL => {
                        self.train_panel_activated(A_TP_WAIT);
                    }
                    _ => {
                        self.build_dialog_activated(super::build_dialogs::A_TE_DELETE);
                    }
                }
                return true;
            }
            _ => return false,
        }
        self.rebuild_ui();
        true
    }

    fn select_stop(&mut self, train: i32, sel: usize) {
        self.set_top(Dialog::TrainEdit {
            train,
            sel,
            pick: 0,
            confirm: false,
        });
    }

    /// The car list turns to another stop of the train.
    fn show_cars_of(&mut self, train: i32, stop: usize) {
        let cargo = self
            .with_game(|s, _, _| bt::train_stops(s, train).get(stop).map(|s| s.cargo.clone()))
            .flatten()
            .unwrap_or_default();
        self.stop_sel = stop;
        self.set_top(Dialog::CarList { train, stop, cargo });
    }

    pub(super) fn train_stops_wheel(&mut self, notches: f32) -> bool {
        if !matches!(
            self.top_build_dialog(),
            Some(Dialog::TrainEdit { .. } | Dialog::CarList { .. })
        ) {
            return false;
        }
        self.train_detail_activated(if notches > 0.0 { A_TD_UP } else { A_TD_DOWN })
    }
}

/// The picture of the route map: the land with light and shadow on its hills and a bright
/// coastline, the railways, the train's route and a star for each station.
pub(super) mod routemap {
    use std::hash::{DefaultHasher, Hash, Hasher};

    use rt2_formats::map::{Map, Save};
    use rt2_formats::terrain::{WATER_CLASS, tables};

    use super::{ROUTE_MAP, bt};

    /// Where the map lies in the picture, its proportions kept.
    pub struct Fitted {
        pub x: usize,
        pub y: usize,
        pub w: usize,
        pub h: usize,
    }

    impl Fitted {
        pub fn new(map: &Map) -> Fitted {
            let (pw, ph) = (ROUTE_MAP.0 as usize, ROUTE_MAP.1 as usize);
            let k = (pw as f32 / map.width.max(1) as f32).min(ph as f32 / map.height.max(1) as f32);
            let w = ((map.width as f32 * k) as usize).clamp(1, pw);
            let h = ((map.height as f32 * k) as usize).clamp(1, ph);
            Fitted {
                x: (pw - w) / 2,
                y: (ph - h) / 2,
                w,
                h,
            }
        }
    }

    pub fn key(save: &Save, stops: &[bt::Stop], company: i32) -> u64 {
        let mut h = DefaultHasher::new();
        (save.map.width, save.map.height, &save.map.name, company).hash(&mut h);
        for s in stops {
            (s.station, s.x, s.y, s.waypoint).hash(&mut h);
        }
        for s in save.stations.ordered() {
            let r = bt::Rec(&s.data);
            (s.slot, r.i32(0x39), r.i32(0xa), r.i32(0xe)).hash(&mut h);
        }
        save.track_pieces.ordered().count().hash(&mut h);
        h.finish()
    }

    struct Canvas {
        rgba: Vec<u8>,
        w: i32,
        h: i32,
    }

    impl Canvas {
        fn mix(&mut self, x: i32, y: i32, c: [u8; 3], a: f32) {
            if x < 0 || y < 0 || x >= self.w || y >= self.h {
                return;
            }
            let o = ((y * self.w + x) * 4) as usize;
            for (p, c) in self.rgba[o..o + 3].iter_mut().zip(c) {
                *p = (f32::from(*p) * (1.0 - a) + f32::from(c) * a).round() as u8;
            }
        }

        /// A line `r` pixels to each side of its middle.
        fn line(&mut self, a: (f32, f32), b: (f32, f32), r: f32, c: [u8; 3]) {
            let (dx, dy) = (b.0 - a.0, b.1 - a.1);
            let len2 = (dx * dx + dy * dy).max(1e-6);
            let (x0, x1) = (a.0.min(b.0) - r - 1.0, a.0.max(b.0) + r + 1.0);
            let (y0, y1) = (a.1.min(b.1) - r - 1.0, a.1.max(b.1) + r + 1.0);
            for y in y0.floor() as i32..=y1.ceil() as i32 {
                for x in x0.floor() as i32..=x1.ceil() as i32 {
                    let (px, py) = (x as f32 - a.0, y as f32 - a.1);
                    let t = ((px * dx + py * dy) / len2).clamp(0.0, 1.0);
                    let d = (px - t * dx).hypot(py - t * dy);
                    let cover = (r + 0.5 - d).clamp(0.0, 1.0);
                    if cover > 0.0 {
                        self.mix(x, y, c, cover);
                    }
                }
            }
        }

        fn star(&mut self, at: (f32, f32), r: f32, c: [u8; 3]) {
            for (r, c) in [(r + 3.0, [0x10, 0x10, 0x08]), (r, c)] {
                let q = r.ceil() as i32 + 1;
                for y in -q..=q {
                    for x in -q..=q {
                        // The edge of a five-pointed star at this angle.
                        let (fx, fy) = (x as f32, y as f32);
                        let part = std::f32::consts::TAU / 5.0;
                        let ang = fx.atan2(-fy).rem_euclid(part);
                        let k = (ang - part / 2.0).abs() / (part / 2.0);
                        let edge = r * 0.45 / (1.0 - 0.55 * k.powf(0.9));
                        let cover = (edge + 0.5 - fx.hypot(fy)).clamp(0.0, 1.0);
                        if cover > 0.0 {
                            self.mix(at.0 as i32 + x, at.1 as i32 + y, c, cover);
                        }
                    }
                }
            }
        }
    }

    pub fn paint(save: &Save, stops: &[bt::Stop], company: i32) -> Vec<u8> {
        let map = &save.map;
        let (pw, ph) = (ROUTE_MAP.0 as usize, ROUTE_MAP.1 as usize);
        let mut rgba = [0x14u8, 0x20, 0x2c, 0xff].repeat(pw * ph);
        let f = Fitted::new(map);
        let grid = rt2_render::build_grid(map);
        // Water per tile, and a smooth height at any point.
        let water: Vec<f32> = (0..map.height)
            .flat_map(|y| (0..map.width).map(move |x| (x, y)))
            .map(|(x, y)| {
                f32::from(u8::from(
                    tables().class_of_id(grid.cell(x, y).id()) == WATER_CLASS,
                ))
            })
            .collect();
        let radar = crate::radar::Radar::with_cells(map, map.width.max(map.height));
        let (rc, rr) = (radar.cols, radar.rows);
        let smooth = |get: &dyn Fn(usize, usize) -> f32, w: usize, h: usize, x: f32, y: f32| {
            let (x, y) = (x.clamp(0.0, w as f32 - 1.0), y.clamp(0.0, h as f32 - 1.0));
            let (i, j) = (x as usize, y as usize);
            let (i1, j1) = ((i + 1).min(w - 1), (j + 1).min(h - 1));
            let (u, v) = (x - i as f32, y - j as f32);
            (get(i, j) * (1.0 - u) + get(i1, j) * u) * (1.0 - v)
                + (get(i, j1) * (1.0 - u) + get(i1, j1) * u) * v
        };
        let (mw, mh) = (map.width, map.height);
        let height = |x: usize, y: usize| f32::from(map.corner(x, y));
        let wet = |x: usize, y: usize| water[y * mw + x];
        for y in 0..f.h {
            let ty = (y as f32 + 0.5) / f.h as f32 * mh as f32;
            for x in 0..f.w {
                let tx = (x as f32 + 0.5) / f.w as f32 * mw as f32;
                let sea = smooth(&wet, mw, mh, tx - 0.5, ty - 0.5);
                let col = [0usize, 1, 2].map(|k| {
                    let get = |i: usize, j: usize| {
                        let c = radar.colors()[j * rc + i];
                        f32::from([c.0, c.1, c.2][k])
                    };
                    smooth(
                        &get,
                        rc,
                        rr,
                        tx / mw as f32 * rc as f32 - 0.5,
                        ty / mh as f32 * rr as f32 - 0.5,
                    )
                });
                let out = if sea > 0.5 {
                    [col[0] * 0.75, col[1] * 0.8, col[2] * 0.95]
                } else {
                    // Light from the upper left.
                    let e = 0.6;
                    let hx = smooth(&height, mw + 1, mh + 1, tx + e, ty)
                        - smooth(&height, mw + 1, mh + 1, tx - e, ty);
                    let hy = smooth(&height, mw + 1, mh + 1, tx, ty + e)
                        - smooth(&height, mw + 1, mh + 1, tx, ty - e);
                    let l = (1.0 + (hx + hy) * 0.018).clamp(0.45, 1.6);
                    col.map(|c| c * l)
                };
                // The coast.
                let shore = (1.0 - (sea - 0.5).abs() * 5.0).clamp(0.0, 1.0) * 0.8;
                let o = ((f.y + y) * pw + f.x + x) * 4;
                for (k, c) in out.into_iter().enumerate() {
                    rgba[o + k] = (c + (235.0 - c) * shore).clamp(0.0, 255.0) as u8;
                }
            }
        }
        let mut cv = Canvas {
            rgba,
            w: pw as i32,
            h: ph as i32,
        };
        let to = |x: f32, y: f32| {
            (
                f.x as f32 + (x + 0.5) / mw as f32 * f.w as f32,
                f.y as f32 + (y + 0.5) / mh as f32 * f.h as f32,
            )
        };
        // Railways.
        let has = |x: i32, y: i32| {
            x >= 0
                && y >= 0
                && x < mw as i32
                && y < mh as i32
                && map.tile(x as usize, y as usize).track() != 0
        };
        for y in 0..mh as i32 {
            for x in 0..mw as i32 {
                if !has(x, y) {
                    continue;
                }
                for (dx, dy) in [(1, 0), (0, 1), (1, 1), (-1, 1)] {
                    // A diagonal only where no straight step makes the same connection.
                    let corner = dx != 0 && dy != 0 && (has(x + dx, y) || has(x, y + dy));
                    if has(x + dx, y + dy) && !corner {
                        cv.line(
                            to(x as f32, y as f32),
                            to((x + dx) as f32, (y + dy) as f32),
                            1.2,
                            [0x20, 0x14, 0x0c],
                        );
                    }
                }
            }
        }
        // The route.
        let pts: Vec<(f32, f32)> = stops
            .iter()
            .filter_map(|s| {
                if s.waypoint {
                    Some((s.x, s.y))
                } else {
                    bt::station_tile(save, s.station)
                }
            })
            .map(|(x, y)| to(x as f32, y as f32))
            .collect();
        for (r, c) in [(4.0, [0x10, 0x10, 0x10]), (2.2, [0xff, 0xff, 0xff])] {
            for k in 0..pts.len() {
                cv.line(pts[k], pts[(k + 1) % pts.len()], r, c);
            }
        }
        for own in [false, true] {
            for s in save.stations.ordered() {
                let r = bt::Rec(&s.data);
                if (r.i32(0x39) == company) == own {
                    let at = to(r.i32(0xa) as f32, r.i32(0xe) as f32);
                    let c = if own {
                        [0x50, 0xf0, 0x50]
                    } else {
                        [0xf8, 0xdc, 0x40]
                    };
                    cv.star(at, if own { 11.0 } else { 8.0 }, c);
                }
            }
        }
        cv.rgba
    }
}
