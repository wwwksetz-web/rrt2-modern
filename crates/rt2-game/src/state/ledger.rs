//! The handwritten pages of the original: Overview and Finances of the company book
//! (`compndtl.win`, `0x443bc0` and `0x442e40`) and the notepad of the stock market
//! (`stockdtl.win`), in ink on white paper with underlined words as controls.

use rt2_ui::{
    Align, Anchor, Color, Face, Fill, Fit, FontStyle, Kind, Layout, NodeId, SpriteId, Ui,
};

use super::AppState;
use super::dialogs::fin::A_FINACT;
use super::info_ui::A_NEXT_CO;
use crate::info::LedgerLine;

pub(super) const INK: Color = Color::rgb(0x18, 0x14, 0x10);
pub(super) const RED: Color = Color::rgb(0x9c, 0x14, 0x10);
pub(super) const LINK: Color = Color::rgb(0x24, 0x3c, 0x86);

/// Left edge, top, width and height of the two pages (`compndtl.win` controls 1601 and 1602).
const LEFT: [f32; 4] = [216.0, 104.0, 265.0, 466.0];
const RIGHT: [f32; 4] = [539.0, 104.0, 265.0, 466.0];

pub(super) fn quill(size: f32) -> FontStyle {
    FontStyle::new(Face::Quill, size)
}

pub(super) fn at(x: f32, y: f32, w: f32, h: f32) -> Layout {
    Layout::at(Anchor::TopLeft, w, h).offset(x, y)
}

pub(super) fn write(
    ui: &mut Ui,
    root: NodeId,
    text: &str,
    size: f32,
    color: Color,
    align: Align,
    r: [f32; 4],
) {
    ui.add(
        root,
        Kind::Label {
            text: text.to_owned(),
            font: quill(size),
            color,
            align,
            wrap: false,
        },
        at(r[0], r[1], r[2], r[3]),
    );
}

/// An underlined word that acts as a button.
pub(super) fn link(
    ui: &mut Ui,
    root: NodeId,
    text: &str,
    size: f32,
    action: u32,
    align: Align,
    r: [f32; 4],
) {
    // The width of the hand is close to 0.45 em per letter; the line follows the words.
    let w = (text.chars().count() as f32 * size * 0.45).min(r[2]);
    let x = match align {
        Align::Left => r[0],
        Align::Center => r[0] + (r[2] - w) / 2.0,
        Align::Right => r[0] + r[2] - w,
    };
    write(ui, root, text, size, LINK, align, r);
    ui.add(
        root,
        Kind::Panel {
            fill: Fill::Solid(LINK),
        },
        at(
            x,
            r[1] + r[3] / 2.0 + size * 0.42,
            w,
            (size / 18.0).max(1.0),
        ),
    );
    ui.add(
        root,
        Kind::Hotspot {
            action,
            on: false,
            enabled: true,
        },
        at(x - 3.0, r[1], w + 6.0, r[3]),
    );
}

pub(super) fn picture(ui: &mut Ui, root: NodeId, sprite: Option<SpriteId>, r: [f32; 4]) {
    if let Some(sprite) = sprite {
        ui.add(
            root,
            Kind::Image {
                sprite,
                fit: Fit::Contain,
            },
            at(r[0], r[1], r[2], r[3]),
        );
    }
}

/// Label and value lines; returns the y below them. Losses are in red.
fn lines(
    ui: &mut Ui,
    root: NodeId,
    list: &[LedgerLine],
    x: f32,
    mut y: f32,
    w: f32,
    step: f32,
) -> f32 {
    let size = step * 0.8;
    for (label, value) in list {
        if label.is_empty() {
            y += step * 0.5;
            continue;
        }
        let color = if value.starts_with('-') { RED } else { INK };
        write(
            ui,
            root,
            &format!("{label}:"),
            size,
            INK,
            Align::Left,
            [x, y, w * 0.74, step],
        );
        write(
            ui,
            root,
            value,
            size,
            color,
            Align::Right,
            [x + w * 0.6, y, w * 0.4, step],
        );
        y += step;
    }
    y
}

impl AppState {
    fn company_logo_sprite(&self, company: u32) -> Option<SpriteId> {
        let k = self.with_info(|i| i.company_logo(company))?;
        self.icons.brand.logos.get(k).copied().flatten()
    }

    /// The emblem of the company at the head of both pages.
    fn draw_emblems(&self, ui: &mut Ui, root: NodeId, s: f32, company: u32) {
        let logo = self.company_logo_sprite(company);
        for p in [LEFT, RIGHT] {
            picture(
                ui,
                root,
                logo,
                [(p[0] + p[2] / 2.0 - 24.0) * s, p[1] * s, 48.0 * s, 34.0 * s],
            );
        }
    }

    /// The Finances pages; false when the save has no such figures.
    pub(super) fn draw_ledger_finances(
        &self,
        ui: &mut Ui,
        root: NodeId,
        s: f32,
        company: u32,
    ) -> bool {
        let Some((page, name)) = self
            .with_info(|i| Some((i.ledger_finances(company)?, i.company_name(company))))
            .flatten()
        else {
            return false;
        };
        self.draw_emblems(ui, root, s, company);
        let t = &self.texts;
        let [lx, ly, lw, _] = LEFT.map(|v| v * s);
        let [rx, ry, rw, rh] = RIGHT.map(|v| v * s);
        let head = [40.0 * s, 26.0 * s];
        write(
            ui,
            root,
            &name,
            20.0 * s,
            INK,
            Align::Center,
            [lx, ly + head[0], lw, head[1]],
        );
        let title = t.get(crate::text::id::FINANCES, "Finances");
        write(
            ui,
            root,
            &title,
            20.0 * s,
            INK,
            Align::Center,
            [rx, ry + head[0], rw, head[1]],
        );
        lines(ui, root, &page.lines, lx, ly + 78.0 * s, lw, 23.5 * s);

        // What the player may do here, one word under the other.
        let mut y = ry + 78.0 * s;
        let step = 25.0 * s;
        for (text, action) in self.fin_buttons(company) {
            // Manager and resignation have their place on the Overview page.
            if matches!(action - A_FINACT, 7 | 8) {
                continue;
            }
            link(
                ui,
                root,
                &text,
                19.0 * s,
                action,
                Align::Center,
                [rx, y, rw, step],
            );
            y += step;
        }
        y += 14.0 * s;
        write(
            ui,
            root,
            &t.get(57, "Bonds outstanding"),
            19.0 * s,
            INK,
            Align::Center,
            [rx, y, rw, step],
        );
        y += step + 2.0 * s;
        let cols = [
            (t.get(58, "Year Matures"), 0.0, 0.36),
            (t.get(59, "Amount"), 0.36, 0.32),
            (t.get(60, "Interest Rate"), 0.68, 0.32),
        ];
        for (text, x, w) in &cols {
            write(
                ui,
                root,
                text,
                15.0 * s,
                INK,
                Align::Center,
                [rx + rw * x, y, rw * w, 20.0 * s],
            );
        }
        ui.add(
            root,
            Kind::Panel {
                fill: Fill::Solid(INK),
            },
            at(rx, y + 21.0 * s, rw, s.max(1.0)),
        );
        y += 24.0 * s;
        let bottom = ry + rh - 28.0 * s;
        let room = ((bottom - y) / page.bonds.len().max(1) as f32).min(21.0 * s);
        for bond in &page.bonds {
            for (value, (_, x, w)) in bond.iter().zip(&cols) {
                write(
                    ui,
                    root,
                    value,
                    room * 0.82,
                    INK,
                    Align::Center,
                    [rx + rw * x, y, rw * w, room],
                );
            }
            y += room;
        }
        let reports = t.a("Reports");
        link(
            ui,
            root,
            &reports,
            17.0 * s,
            super::reports_ui::A_REP_OPEN,
            Align::Center,
            [rx, ry + rh - 26.0 * s, rw, 24.0 * s],
        );
        true
    }

    /// The Overview pages: the people on the left, the company on the right.
    pub(super) fn draw_ledger_overview(
        &self,
        ui: &mut Ui,
        root: NodeId,
        s: f32,
        company: u32,
    ) -> bool {
        let Some((page, name, portrait)) = self
            .with_info(|i| {
                Some((
                    i.ledger_overview(company)?,
                    i.company_name(company),
                    i.chairman_portrait(company),
                ))
            })
            .flatten()
        else {
            return false;
        };
        self.draw_emblems(ui, root, s, company);
        let t = &self.texts;
        let [lx, ly, lw, lh] = LEFT.map(|v| v * s);
        let [rx, ry, rw, rh] = RIGHT.map(|v| v * s);
        let (size, step) = (18.0 * s, 23.0 * s);
        let names = lw - 84.0 * s;
        let person = |ui: &mut Ui, y: f32, title: String, name: &str, pay: &str| {
            for (i, text) in [title.as_str(), name, pay].into_iter().enumerate() {
                write(
                    ui,
                    root,
                    text,
                    size,
                    INK,
                    Align::Center,
                    [lx, y + i as f32 * step, names, step],
                );
            }
        };
        let mut y = ly + 44.0 * s;
        if let Some((who, pay)) = &page.chairman {
            person(ui, y, t.get(112, "Chairman"), who, pay);
            let face = portrait.and_then(|k| self.icons.brand.portraits.get(k).copied().flatten());
            picture(
                ui,
                root,
                face,
                [lx + lw - 78.0 * s, y - 6.0 * s, 78.0 * s, 88.0 * s],
            );
            y += 86.0 * s;
        }
        ui.add(
            root,
            Kind::Label {
                text: page.mood.clone(),
                font: quill(size),
                color: INK,
                align: Align::Center,
                wrap: true,
            },
            at(lx, y, lw, 2.0 * step + 4.0 * s),
        );
        y += 2.0 * step + 18.0 * s;
        if let Some((who, pay, face)) = &page.manager {
            person(ui, y, t.get(116, "Manager"), who, pay);
            let face = self.icons.brand.managers.get(*face).copied().flatten();
            picture(
                ui,
                root,
                face,
                [lx + lw - 74.0 * s, y - 4.0 * s, 70.0 * s, 82.0 * s],
            );
            y += 86.0 * s;
        }
        if !page.bonuses.is_empty() {
            write(
                ui,
                root,
                &t.get(109, "Management Bonuses"),
                size,
                INK,
                Align::Center,
                [lx, y, lw, step],
            );
            y += step;
            let small = 20.0 * s;
            for (field, effect) in &page.bonuses {
                let text = format!("{field}: {effect}");
                write(
                    ui,
                    root,
                    &text,
                    small * 0.82,
                    INK,
                    Align::Center,
                    [lx, y, lw, small],
                );
                y += small;
            }
        }

        write(
            ui,
            root,
            &name,
            21.0 * s,
            INK,
            Align::Center,
            [rx, ry + 60.0 * s, rw, 28.0 * s],
        );
        write(
            ui,
            root,
            &page.established,
            size,
            INK,
            Align::Center,
            [rx, ry + 90.0 * s, rw, step],
        );
        lines(ui, root, &page.lines, rx, ry + 136.0 * s, rw, 25.0 * s);

        // The links at the foot of the pages; the last one turns to the next company.
        let mut foot = self.overview_buttons(company);
        let brand = foot
            .iter()
            .position(|b| b.1 == super::companybook::A_BOOK_BRAND)
            .map(|i| foot.remove(i));
        let mut by = ly + lh - foot.len() as f32 * step;
        for (text, action) in &foot {
            link(
                ui,
                root,
                text,
                size,
                *action,
                Align::Center,
                [lx, by, lw, step],
            );
            by += step;
        }
        let mut right: Vec<(String, u32)> = brand.into_iter().collect();
        right.push((t.get(301, "Next"), A_NEXT_CO));
        let mut by = ry + rh - right.len() as f32 * step;
        for (text, action) in &right {
            link(
                ui,
                root,
                text,
                size,
                *action,
                Align::Center,
                [rx, by, rw, step],
            );
            by += step;
        }
        true
    }
}
