//! "A new engine is available!" (LNG 409, `0x4e5810`): the engine's picture and name in the
//! eagle frame. The original shows it in June for every engine of the year.

use rt2_ui::{Align, Fit, Kind, Ui, game_font};

use super::super::AppState;
use super::{A_DLG_CLOSE, CREAM, GOLD, at, label};
use crate::buildtools as bt;
use crate::text::id;

/// The picture in the frame's units (the shape of the Buy window's).
const PICTURE: [f32; 4] = [131.0, 146.0, 250.0, 130.5];
/// The dark edge around it.
const EDGE: f32 = 2.0;

impl AppState {
    pub(super) fn build_new_engine(&self, ui: &mut Ui, engine: i32) {
        let t = &self.texts;
        let fr = self.eagle(ui, 3);
        let s = fr.sx;
        let text = |ui: &mut Ui, text: &str, color, y: f32, px: f32| {
            let size = px * s;
            let size = size * ui.text_growth(size);
            let need = 0.6 * size * text.chars().count() as f32;
            let f = game_font(3).with_size((size * (379.0 * s / need).min(1.0)).max(8.0));
            ui.add(
                fr.root,
                label(text, f, color, Align::Center),
                at(79.0 * s, y * s, 379.0 * s, 24.0 * s),
            );
        };
        text(
            ui,
            &t.get(409, "A new engine is available!"),
            GOLD,
            118.0,
            16.0,
        );
        let detail = self
            .with_game(|save, data, co| bt::engine_detail(data, save, co, engine, 0))
            .flatten();
        if let Some(sprite) = detail.and_then(|d| self.train_picture(&d, engine)) {
            let [x, y, w, h] = PICTURE;
            ui.add(
                fr.root,
                Kind::Panel {
                    fill: rt2_ui::Fill::Solid(super::INK),
                },
                at(
                    (x - EDGE) * s,
                    (y - EDGE) * s,
                    (w + 2.0 * EDGE) * s,
                    (h + 2.0 * EDGE) * s,
                ),
            );
            let picture = Kind::Image {
                sprite,
                fit: Fit::Stretch,
            };
            ui.add(fr.root, picture, at(x * s, y * s, w * s, h * s));
        }
        let name = self
            .with_game(|_, data, _| self.engine_name(data, engine))
            .unwrap_or_default();
        text(ui, &name, CREAM, 282.0, 18.0);
        self.eagle_buttons(ui, &fr, &[(t.get(id::OK, "OK"), A_DLG_CLOSE)]);
    }
}
