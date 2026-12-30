//! New Scenario over the original plates (`setup.win`): Game Setup on the right, the Map or the
//! Options plate on its left. Every rectangle is the one of the window, in 1024x768 pixels.

use super::menus::*;
use super::*;
use crate::artwork::setupwin::{PLATE, SetupArt};
use crate::catalog::Entry;
use crate::scenario_info::wrap_text;
use crate::setup::{Level, Model, REVENUE_RANGE, REVENUE_STEP, Setup};
use crate::text::id as lng;
use rt2_ui::{Align, Anchor, Color, Fit, Kind, Layout, NodeId, SpriteId, Ui, game_font};

const CREAM: Color = Color::rgb(0xf2, 0xe9, 0xd0);
const MUTED: Color = Color::rgb(0xb4, 0xaa, 0x8e);
const INK: Color = Color::rgb(0x14, 0x12, 0x0e);
/// Corner of the Game Setup plate, and of the one on its left.
const RIGHT: (f32, f32) = (499.0, 297.0);
const LEFT: (f32, f32) = (-12.0, 297.0);

/// A plate on the screen: `k` logical units per original pixel.
struct Plate<'a> {
    ui: &'a mut Ui,
    node: NodeId,
    k: f32,
    /// Corner of the plate in the coordinates of its rectangles.
    from: (f32, f32),
}

impl Plate<'_> {
    fn at(&self, [x, y, w, h]: [f32; 4]) -> Layout {
        let k = self.k;
        Layout::at(Anchor::TopLeft, w * k, h * k)
            .offset((x - self.from.0) * k, (y - self.from.1) * k)
    }

    fn picture(&mut self, sprite: SpriteId, r: [f32; 4]) {
        let l = self.at(r);
        let fit = Fit::Stretch;
        self.ui.add(self.node, Kind::Image { sprite, fit }, l);
    }

    fn text(&mut self, text: &str, size: f32, color: Color, align: Align, r: [f32; 4]) {
        let kind = Kind::Label {
            text: text.to_owned(),
            font: game_font(2).with_size(size * self.k),
            color,
            align,
            wrap: false,
        };
        let l = self.at(r);
        self.ui.add(self.node, kind, l);
    }

    fn press(&mut self, art: (SpriteId, SpriteId), action: u32, on: bool, r: [f32; 4]) -> NodeId {
        let kind = Kind::Icon {
            up: Some(art.0),
            down: Some(art.1),
            fallback: String::new(),
            font: game_font(2),
            action,
            on,
        };
        let l = self.at(r);
        self.ui.add(self.node, kind, l)
    }

    /// A button with its caption.
    fn button(
        &mut self,
        art: (SpriteId, SpriteId),
        text: &str,
        action: u32,
        r: [f32; 4],
    ) -> NodeId {
        let n = self.press(art, action, false, r);
        self.text(text, 12.0, INK, Align::Center, r);
        n
    }

    /// A round or square mark with its words; both take the click.
    fn mark(
        &mut self,
        art: (SpriteId, SpriteId),
        size: f32,
        text: &str,
        action: u32,
        on: bool,
        r: [f32; 4],
    ) {
        let [x, y, w, h] = r;
        let sprite = if on { art.1 } else { art.0 };
        self.picture(sprite, [x, y + (h - size) / 2.0, size, size]);
        self.text(
            text,
            12.0,
            CREAM,
            Align::Left,
            [x + size + 6.0, y, w - size - 6.0, h],
        );
        let l = self.at(r);
        let spot = Kind::Hotspot {
            action,
            on: false,
            enabled: true,
        };
        self.ui.add(self.node, spot, l);
    }
}

impl AppState {
    /// Draws the page and returns whether the art is there; without it the plain page is used.
    #[allow(clippy::too_many_arguments)]
    pub(super) fn build_new_scenario_art(
        &mut self,
        ui: &mut Ui,
        layer: NodeId,
        cw: f32,
        ch: f32,
        logo_bottom: f32,
        tips: &mut Vec<(NodeId, String)>,
    ) -> bool {
        let Some(art) = self.dialog_art.setup.clone() else {
            return false;
        };
        let (setup, side, sel, preview, entries) = match &self.screen {
            Screen::Menu(m) => (
                m.data.setup,
                m.data.side,
                m.data.sel,
                m.data.preview.clone(),
                m.entries.clone(),
            ),
            Screen::Game(_) => return true,
        };
        // As large as the space under the name of the game and the width of the two plates allow;
        // the empty strip under the logo may be covered.
        let k = ((ch - logo_bottom * 0.91 - 6.0) / (PLATE.1 + 4.0)).min(cw / 1024.0);
        let k = k.max(ch / 768.0 * 0.8);
        let y = ch - (PLATE.1 + 4.0) * k;
        let x = cw - (PLATE.0 + 10.0) * k - ((cw - 1024.0 * k) * 0.5).max(0.0);
        let plate = |ui: &mut Ui, x: f32, sprite: SpriteId| {
            let l = Layout::at(Anchor::TopLeft, PLATE.0 * k, PLATE.1 * k).offset(x, y);
            let fit = Fit::Stretch;
            ui.add(layer, Kind::Image { sprite, fit }, l)
        };
        let node = plate(ui, x, art.setup);
        let from = RIGHT;
        let p = Plate { ui, node, k, from };
        self.setup_plate(p, &art, &setup, sel, &entries, preview.as_ref(), tips);
        let left = x - 511.0 * k;
        match side {
            Side::None => {}
            Side::Map => {
                let node = plate(ui, left, art.map);
                let p = Plate { ui, node, k, from };
                self.map_plate(p, &art, &setup, sel, &entries, preview.as_ref());
            }
            Side::Options => {
                let node = plate(ui, left, art.options);
                let from = LEFT;
                self.options_plate(Plate { ui, node, k, from }, &art, &setup);
            }
        }
        true
    }

    #[allow(clippy::too_many_arguments)]
    fn setup_plate(
        &self,
        mut p: Plate,
        art: &SetupArt,
        setup: &Setup,
        sel: usize,
        entries: &[Entry],
        preview: Option<&Preview>,
        tips: &mut Vec<(NodeId, String)>,
    ) {
        let t = &self.texts;
        let map = p.button(
            art.small,
            &t.get(1733, "Map"),
            A_SETUP_MAP,
            [561.0, 330.0, 80.0, 38.0],
        );
        tips.push((map, t.get(1734, "Select the map to play.")));
        let name = entries
            .get(sel)
            .map_or_else(String::new, |e| t.scenario(&e.title));
        p.text(
            &name,
            13.0,
            CREAM,
            Align::Center,
            [664.0, 337.0, 305.0, 25.0],
        );
        let options = p.button(
            art.small,
            &t.get(1735, "Options"),
            A_SETUP_OPTIONS,
            [561.0, 391.0, 80.0, 38.0],
        );
        tips.push((options, t.get(1736, "Customize the options for this game.")));
        let levels = [
            (1737, "Easy"),
            (1739, "Medium"),
            (1741, "Hard"),
            (1743, "Expert"),
            (1745, "Custom"),
        ];
        for (i, (id, en)) in levels.iter().enumerate() {
            let x = 653.0 + 67.0 * i as f32;
            p.picture(art.horses[i], [x + 2.0, 392.0, 55.0, 36.0]);
            if setup.level == Level::ALL[i] {
                p.picture(art.horse_frame, [x, 390.0, 59.0, 40.0]);
            }
            p.text(
                &t.get(*id, en),
                11.0,
                CREAM,
                Align::Center,
                [x - 2.0, 432.0, 63.0, 18.0],
            );
            let l = p.at([x, 390.0, 59.0, 62.0]);
            let spot = Kind::Hotspot {
                action: A_LEVEL + i as u32,
                on: false,
                enabled: true,
            };
            let n = p.ui.add(p.node, spot, l);
            tips.push((n, t.get(*id + 1, "Select a difficulty.")));
        }

        // The players: a face for you, a machine for the others.
        let players = self.players_listed(setup, preview);
        let computers = players.iter().filter(|p| !p.0).count();
        let limits = preview.map(|pv| &pv.info.players);
        let at = |n: usize| limits.is_none_or(|r| r.computers(n, 1) == computers);
        let (lx, ly, lw, lh) = (660.0, 464.0, 316.0, 128.0);
        let row = (lh / players.len() as f32).min(21.0);
        for (i, (human, name)) in players.iter().enumerate() {
            let y = ly + 1.0 + row * i as f32;
            let sign = if *human { art.human } else { art.computer };
            p.picture(sign, [lx + 9.0, y + (row - 12.0) / 2.0, 11.0, 12.0]);
            p.text(
                name,
                12.0f32.min(row * 0.8),
                CREAM,
                Align::Center,
                [lx + 26.0, y, lw - 52.0, row],
            );
        }
        p.text(
            &computers.to_string(),
            14.0,
            CREAM,
            Align::Center,
            [566.0, 513.0, 33.0, 31.0],
        );
        p.picture(art.setup_top, [RIGHT.0, RIGHT.1, PLATE.0, PLATE.1]);
        let more = p.press(
            art.arrow_up,
            A_PLAYERS_UP,
            false,
            [607.0, 506.0, 34.0, 20.0],
        );
        tips.push((
            more,
            if at(usize::MAX) {
                t.get(
                    379,
                    "You cannot add any more computer players for this scenario.",
                )
            } else {
                t.get(1747, "Computer Players")
            },
        ));
        let fewer = p.press(
            art.arrow_down,
            A_PLAYERS_DOWN,
            false,
            [607.0, 529.0, 34.0, 20.0],
        );
        tips.push((
            fewer,
            if at(0) {
                t.get(
                    380,
                    "You must have at least your current number of computer players for this \
                     scenario.",
                )
            } else {
                t.get(1747, "Computer Players")
            },
        ));
        let caption = t.get(1747, "Computer Players");
        let two_lines = caption.contains(' ');
        let words = Kind::Label {
            text: caption,
            font: game_font(2).with_size(11.0 * p.k),
            color: CREAM,
            align: Align::Center,
            wrap: two_lines,
        };
        let l = p.at([557.0, 556.0, 92.0, 48.0]);
        p.ui.add(p.node, words, l);
        let rating = format!("{}%", setup.rating(computers));
        p.text(
            &crate::text::subst(&t.get(186, "Difficulty Rating: %1"), &[rating]),
            12.0,
            CREAM,
            Align::Center,
            [563.0, 611.0, 410.0, 20.0],
        );
        let ok = p.button(
            art.button,
            &t.get(lng::OK, "OK"),
            A_SETUP_OK,
            [613.0, 639.0, 106.0, 43.0],
        );
        tips.push((ok, t.get(1749, "Launch the game as currently set up.")));
        let cancel = p.button(
            art.button,
            &t.get(lng::CANCEL, "Cancel"),
            super::A_BACK,
            [810.0, 639.0, 106.0, 43.0],
        );
        tips.push((cancel, t.get(1751, "Cancel back to the last menu.")));
    }

    fn map_plate(
        &mut self,
        mut p: Plate,
        art: &SetupArt,
        setup: &Setup,
        sel: usize,
        entries: &[Entry],
        preview: Option<&Preview>,
    ) {
        let k = p.k;
        let items = entries
            .iter()
            .map(|e| self.texts.scenario(&e.title))
            .collect();
        let l = p.at([564.0, 327.0, 413.0, 114.0]);
        let list = p.ui.add(
            p.node,
            Kind::List {
                items,
                selected: Some(sel).filter(|&s| s < entries.len()),
                scroll: 0,
                row_h: 22.0 * k,
                font: game_font(2).with_size(12.5 * k),
                action: A_MAP_LIST,
            },
            l,
        );
        self.menu_handles.list = Some(list);
        self.menu_scroll_to(p.ui, list, sel);
        p.ui.set_focus(Some(list));
        let t = &self.texts;
        if let Some(pv) = preview {
            let size = self.text_px(11.5 * k);
            let chars = (246.0 * k / (size * 0.54)).floor() as usize;
            let lines = wrap_text(&t.scenario(&pv.info.description), chars);
            let l = p.at([571.0, 469.0, 252.0, 143.0]);
            p.ui.add(
                p.node,
                Kind::Text {
                    lines,
                    scroll: 0,
                    row_h: (size * 1.28).round(),
                    font: game_font(8).with_size(size.round()),
                    color: CREAM,
                },
                l,
            );
            let (cols, rows) = (pv.radar.cols as f32, pv.radar.rows as f32);
            let fit = 117.0 / cols.max(rows);
            let (w, h) = (cols * fit, rows * fit);
            let l = p.at([853.0 + (117.0 - w) / 2.0, 463.0 + (117.0 - h) / 2.0, w, h]);
            p.ui.add(
                p.node,
                Kind::Cells {
                    cols: pv.radar.cols,
                    rows: pv.radar.rows,
                    colors: Arc::new(pv.radar.colors().to_vec()),
                    action: 0,
                },
                l,
            );
            let year = pv.info.year + setup.years_later;
            p.text(
                &t.get(1753, "Date"),
                11.0,
                CREAM,
                Align::Right,
                [832.0, 594.0, 55.0, 25.0],
            );
            p.text(
                &year.to_string(),
                12.0,
                CREAM,
                Align::Center,
                [891.0, 593.0, 47.0, 25.0],
            );
        }
        // Only the pieces of the frame: it is see-through over the list.
        p.picture(art.map_top, [RIGHT.0, RIGHT.1, PLATE.0, PLATE.1]);
        // The year can only move where the goals are not tied to the calendar.
        if let Some(info) = preview.map(|pv| &pv.info).filter(|i| i.free_start_year()) {
            let year = info.year + setup.years_later;
            if year < info.year.max(crate::setup::LAST_START_YEAR) {
                p.press(art.arrow_up, A_YEAR_UP, false, [950.0, 585.0, 34.0, 20.0]);
            }
            if setup.years_later > 0 {
                p.press(
                    art.arrow_down,
                    A_YEAR_DOWN,
                    false,
                    [950.0, 608.0, 34.0, 20.0],
                );
            }
        }
        p.button(
            art.button,
            &t.get(lng::OK, "OK"),
            A_MAP_OK,
            [597.0, 639.0, 106.0, 43.0],
        );
        p.button(
            art.button,
            &t.get(lng::CANCEL, "Cancel"),
            A_MAP_CANCEL,
            [794.0, 639.0, 106.0, 43.0],
        );
    }

    fn options_plate(&self, mut p: Plate, art: &SetupArt, s: &Setup) {
        let t = &self.texts;
        p.mark(
            art.check,
            28.0,
            &t.get(2595, "Sandbox mode"),
            A_OPT_SANDBOX,
            s.sandbox,
            [180.0, 325.0, 265.0, 30.0],
        );
        for (x, title, base, now) in [
            (
                105.0,
                t.get(1754, "Financial Model"),
                A_OPT_FIN,
                s.financial,
            ),
            (
                298.0,
                t.get(1758, "Industrial Model"),
                A_OPT_IND,
                s.industrial,
            ),
        ] {
            p.text(&title, 12.0, CREAM, Align::Left, [x, 364.0, 170.0, 30.0]);
            for (i, (id, en)) in [(1757, "Basic"), (1756, "Advanced"), (1755, "Expert")]
                .iter()
                .enumerate()
            {
                p.mark(
                    art.radio,
                    23.0,
                    &t.get(*id, en),
                    base + i as u32,
                    Model::ALL[i] == now,
                    [x, 398.0 + 33.0 * i as f32, 175.0, 30.0],
                );
            }
        }
        p.text(
            &t.get(1761, "Revenue Modifier"),
            12.0,
            CREAM,
            Align::Center,
            [39.0, 497.0, 437.0, 26.0],
        );
        for (y, name, value, minus, plus) in [
            (
                531.0,
                t.get(1762, "Human"),
                s.human_revenue,
                A_OPT_HUMAN_MINUS,
                A_OPT_HUMAN_PLUS,
            ),
            (
                568.0,
                t.get(1763, "Computer"),
                s.computer_revenue,
                A_OPT_COMP_MINUS,
                A_OPT_COMP_PLUS,
            ),
        ] {
            p.text(&name, 12.0, CREAM, Align::Right, [47.0, y, 100.0, 27.0]);
            let [lu, ld, ru, rd, bar, thumb] = art.slider;
            p.picture(bar, [185.0, y, 169.0, 27.0]);
            let steps = ((REVENUE_RANGE.1 - REVENUE_RANGE.0) / REVENUE_STEP) as f32;
            let at = ((value - REVENUE_RANGE.0) / REVENUE_STEP) as f32 / steps;
            p.picture(thumb, [189.0 + at * 133.0, y + 6.0, 28.0, 15.0]);
            p.press((lu, ld), minus, false, [157.0, y, 28.0, 27.0]);
            p.press((ru, rd), plus, false, [354.0, y, 28.0, 27.0]);
            // A click beside the thumb moves it one step, like the arrows.
            let thumb_x = 189.0 + at * 133.0;
            for (action, x, w) in [
                (minus, 185.0, thumb_x - 185.0),
                (plus, thumb_x + 28.0, 354.0 - thumb_x - 28.0),
            ] {
                if w > 4.0 {
                    let l = p.at([x, y + 4.0, w, 19.0]);
                    let spot = Kind::Hotspot {
                        action,
                        on: false,
                        enabled: true,
                    };
                    p.ui.add(p.node, spot, l);
                }
            }
            let words = if value == 0 {
                "0%".to_owned()
            } else {
                format!("{value:+}%")
            };
            let color = if value == 0 { MUTED } else { CREAM };
            p.text(&words, 12.0, color, Align::Left, [389.0, y, 90.0, 27.0]);
        }
        p.button(
            art.button,
            &t.get(lng::OK, "OK"),
            A_OPT_OK,
            [102.0, 639.0, 106.0, 43.0],
        );
        p.button(
            art.button,
            &t.get(lng::CANCEL, "Cancel"),
            A_OPT_CANCEL,
            [299.0, 639.0, 106.0, 43.0],
        );
    }
}
