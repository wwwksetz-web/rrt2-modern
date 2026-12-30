//! The information box of a building as the original draws it (manual chapter 4, "Viewing
//! Buildings and Terrain"): in the eagle frame the picture of the building, its name and owner,
//! profitability and price with the Buy button beside them, and the cars it takes and fills.

use rt2_ui::{Align, Color, Fill, Fit, Kind, NodeId, Ui, game_font};

use super::AppState;
use super::dialogs::{A_DLG_BTN, Act, CREAM, Message, at, label};

/// What the box shows besides the name and the buttons of its [`Message`].
#[derive(Clone, Debug, PartialEq)]
pub(super) struct BuildingBox {
    /// Shape of the building (byte 6 of its record), for the picture.
    pub shape: Option<u8>,
    /// The line under the name.
    pub owner: String,
    pub facts: Vec<(String, String)>,
    /// Cargo it takes and cargo it makes.
    pub demand: Vec<u8>,
    pub supply: Vec<u8>,
}

/// Pixels of the picture; the frame around it (`eagled.imb` 15) is 176x104.
pub const PICTURE: (u32, u32) = (320, 176);
const STRIPS: u32 = 6;

impl AppState {
    pub(super) fn build_building(&self, ui: &mut Ui, m: &Message, b: &BuildingBox) {
        let fr = self.eagle(ui, STRIPS);
        let s = fr.sx;
        let put = |ui: &mut Ui, kind: Kind, r: [f32; 4]| -> NodeId {
            ui.add(fr.root, kind, at(r[0] * s, r[1] * s, r[2] * s, r[3] * s))
        };
        let text = |ui: &mut Ui, t: &str, n: u8, px: f32, a: Align, r: [f32; 4]| {
            // Long words shrink to their room (small text grows when it is drawn).
            let size = px * s;
            let size = size * ui.text_growth(size);
            let need = 0.6 * size * t.chars().count() as f32;
            let f = game_font(n).with_size((size * (r[2] * s / need).min(1.0)).max(8.0));
            put(ui, label(t, f, CREAM, a), r);
        };
        // ---- the picture ----------------------------------------------------------------------
        if let (Some(shape), Some(sprite)) = (b.shape, self.dialog_art.building_view) {
            let enhanced = self.config.display.graphics == crate::config::Graphics::Enhanced;
            let key = (shape, enhanced);
            if *self.building_view_key.borrow() != Some(key)
                && let Some(rgba) = rt2_render::portrait::building(
                    &self.assets,
                    usize::from(shape),
                    enhanced,
                    PICTURE.0 as usize,
                    PICTURE.1 as usize,
                )
            {
                self.sprite_uploads.borrow_mut().push((sprite, rgba));
                *self.building_view_key.borrow_mut() = Some(key);
            }
            if *self.building_view_key.borrow() == Some(key) {
                let img = |sprite| Kind::Image {
                    sprite,
                    fit: Fit::Stretch,
                };
                if let Some(frame) = self.dialog_art.eagle_picture {
                    put(ui, img(frame), [168.5, 122.0, 176.0, 104.0]);
                }
                put(ui, img(sprite), [176.5, 130.0, 160.0, 88.0]);
            }
        }
        // ---- the words ------------------------------------------------------------------------
        let trade = matches!(m.buttons.first(), Some((_, Act::Trade { .. })));
        text(
            ui,
            &m.title,
            3,
            17.0,
            Align::Center,
            [70.0, 228.0, 373.0, 24.0],
        );
        let (x, w) = if trade { (72.0, 258.0) } else { (92.0, 329.0) };
        text(ui, &b.owner, 1, 13.0, Align::Center, [x, 253.0, w, 18.0]);
        // Without an owner the facts move up to its line.
        let top = if b.owner.is_empty() { 260.0 } else { 274.0 };
        for (i, (k, v)) in b.facts.iter().enumerate() {
            let y = top + 18.0 * i as f32;
            text(ui, k, 1, 13.0, Align::Left, [x, y, w * 0.56, 18.0]);
            text(
                ui,
                v,
                1,
                13.0,
                Align::Right,
                [x + w * 0.57, y, w * 0.43, 18.0],
            );
        }
        // ---- what comes in and what goes out --------------------------------------------------
        let y = top + 18.0 * b.facts.len().max(2) as f32 + 12.0;
        if !b.demand.is_empty() || !b.supply.is_empty() {
            let head = format!("{}:", self.texts.a("Production"));
            text(ui, &head, 1, 14.0, Align::Center, [72.0, y, 369.0, 20.0]);
            let arrow = if b.demand.is_empty() { 0.0 } else { 34.0 };
            let n = (b.demand.len() + b.supply.len()) as f32;
            let cell = ((373.0 - arrow) / n).min(82.0);
            let mut x = 256.5 - (cell * n + arrow) / 2.0;
            let car = |ui: &mut Ui, c: u8, x: f32| {
                if let Some(p) = self.car_picture(c) {
                    let z = ((cell - 6.0) / p.w).min(1.1);
                    put(
                        ui,
                        Kind::Image {
                            sprite: p.sprite,
                            fit: Fit::Stretch,
                        },
                        [
                            x + (cell - p.w * z) / 2.0,
                            y + 52.0 - p.h * z,
                            p.w * z,
                            p.h * z,
                        ],
                    );
                }
                let name = self.with_info(|i| i.cargo_label(c)).unwrap_or_default();
                text(ui, &name, 1, 11.5, Align::Center, [x, y + 54.0, cell, 17.0]);
            };
            for &c in &b.demand {
                car(ui, c, x);
                x += cell;
            }
            if arrow > 0.0 {
                match self.dialog_art.eagle_arrow {
                    Some(sprite) => put(
                        ui,
                        Kind::Image {
                            sprite,
                            fit: Fit::Stretch,
                        },
                        [x + 8.0, y + 36.0, 18.0, 14.4],
                    ),
                    None => put(
                        ui,
                        Kind::Panel {
                            fill: Fill::Solid(Color::rgb(0xf4, 0xea, 0xc8)),
                        },
                        [x + 8.0, y + 42.0, 18.0, 3.0],
                    ),
                };
                x += arrow;
            }
            for &c in &b.supply {
                car(ui, c, x);
                x += cell;
            }
        }
        // ---- the buttons: Buy or Sell beside the price, OK below --------------------------------
        let id = |i: usize| A_DLG_BTN + i as u32;
        let ok = usize::from(trade);
        if trade {
            self.eagle_button(ui, &fr, (338.0, 250.0), &m.buttons[0].0, id(0));
        }
        let below: Vec<(String, u32)> = m
            .buttons
            .iter()
            .enumerate()
            .skip(ok)
            .map(|(i, b)| (b.0.clone(), id(i)))
            .collect();
        self.eagle_buttons(ui, &fr, &below);
    }
}
