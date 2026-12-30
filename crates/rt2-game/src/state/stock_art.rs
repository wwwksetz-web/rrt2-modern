//! Stock Market (`InfoScreen::Stock`) rendered over the original `stockdtl.win` artwork
//! (`stockdtl.imb` + `odbottom.imb`). Falls back to the flat info-panel layout when install art
//! is absent.

use rt2_ui::{Align, Anchor, Color, Fill, Fit, Kind, Layout, NodeId, Ui, game_font};

use super::info_ui::{A_CLOSE, A_STOCK_BUY, A_STOCK_SELL, Content, InfoScreen, font};
use super::ledger::{INK, RED, link, picture, write};
use super::{AppState, Screen};
use crate::info::{ListPage, TOTAL, int, money};

pub(super) const A_STOCK_TAB_PERSONAL: u32 = 6320;
pub(super) const A_STOCK_TAB_CORPORATE: u32 = 6321;
pub(super) const A_STOCK_VIEW: u32 = 6330;

const TEXT: Color = Color::rgb(0xee, 0xe4, 0xc8);
const DIM: Color = Color(0, 0, 0, 180);

fn at(x: f32, y: f32, w: f32, h: f32) -> Layout {
    Layout::at(Anchor::TopLeft, w, h).offset(x, y)
}

impl AppState {
    /// Renders `InfoScreen::Stock` over the `stockdtl.win` 1024x768 artwork.
    pub(super) fn build_stock_art(
        &mut self,
        ui: &mut Ui,
        content: Option<Content>,
        first_scroll: usize,
    ) {
        let Some(frame) = self.dialog_art.stock.frame else {
            return;
        };
        let art = self.dialog_art.stock.clone();
        let (cw, ch) = ui.logical_size();
        let s = (cw / 1024.0).min(ch / 768.0);
        let (w, h) = (1024.0 * s, 768.0 * s);

        ui.add_root(
            Kind::Panel {
                fill: Fill::Solid(DIM),
            },
            Layout::fill(),
        );
        let root = ui.add_root(
            Kind::Panel {
                fill: Fill::Solid(Color::rgb(0x10, 0x10, 0x10)),
            },
            Layout::at(Anchor::Center, w, h),
        );
        ui.add(
            root,
            Kind::Image {
                sprite: frame,
                fit: Fit::Stretch,
            },
            at(0.0, 0.0, w, h),
        );

        // Glass ticker dome readout on the left desk area (C8).
        self.draw_ticker_sized(
            ui,
            root,
            16.0 * s,
            274.0 * s,
            360.0 * s,
            28.0 * s,
            (15.0 * s).max(10.0),
        );

        let list = match content {
            Some(Content::List(l)) => Some(l),
            _ => None,
        };
        if let Some(list) = list {
            self.draw_notepad(ui, root, s, art.r_pad, &list, first_scroll);
        } else {
            let [x, y, w, _] = art.r_pad.map(|v| v * s);
            write(
                ui,
                root,
                &self.texts.a("No game state to show."),
                18.0 * s,
                INK,
                Align::Left,
                [x + 16.0 * s, y + 24.0 * s, w, 24.0 * s],
            );
        }

        // Personal / Corporate tab buttons below the notepad (`Bar 1904` & `Bar 1905`).
        let tab_font = font((11.5 * s).max(9.0));
        for (rect, label_t, action, enabled) in [
            (
                art.r_tab_personal,
                self.texts.a("Personal"),
                A_STOCK_TAB_PERSONAL,
                self.stock_tab != 0,
            ),
            (
                art.r_tab_corporate,
                self.texts.a("Corporate"),
                A_STOCK_TAB_CORPORATE,
                self.stock_tab != 1,
            ),
        ] {
            ui.add(
                root,
                Kind::Button {
                    text: label_t,
                    font: tab_font,
                    action,
                    enabled,
                    hotkey: None,
                },
                at(rect[0] * s, rect[1] * s, rect[2] * s, rect[3] * s),
            );
        }

        // Bottom `odbottom.imb` bar.
        if let Some(p) = self.dialog_art.detail.odbottom_bg {
            ui.add(
                root,
                Kind::Image {
                    sprite: p.sprite,
                    fit: Fit::Stretch,
                },
                at(p.x as f32 * s, p.y as f32 * s, p.w * s, p.h * s),
            );
        }
        let [sx, sy, sw, sh] = art.r_status;
        ui.add(
            root,
            Kind::Label {
                text: self
                    .texts
                    .a("* = human chairman   Click a row for the company report   Esc: close"),
                font: font((12.0 * s).max(9.0)),
                color: TEXT,
                align: Align::Left,
                wrap: false,
            },
            at(sx * s, sy * s, sw * s, sh * s),
        );

        let [ox, oy, ow, oh] = art.r_ok;
        let ok_rect = at(ox * s, oy * s, ow * s, oh * s);
        let ok_str = self.texts.get(1927, "Exit");
        if let Some((up, down)) = self.dialog_art.detail.odbottom_ok {
            ui.add(
                root,
                Kind::Icon {
                    up: Some(up),
                    down: Some(down),
                    fallback: ok_str.clone(),
                    font: font((12.0 * s).max(9.0)),
                    action: A_CLOSE,
                    on: false,
                },
                ok_rect,
            );
            ui.add(
                root,
                Kind::Label {
                    text: ok_str,
                    font: game_font(1).with_size((13.0 * s).max(9.0)),
                    color: Color::rgb(0x1e, 0x16, 0x0a),
                    align: Align::Center,
                    wrap: false,
                },
                ok_rect,
            );
        } else {
            ui.add(
                root,
                Kind::Button {
                    text: ok_str,
                    font: font((12.0 * s).max(9.0)),
                    action: A_CLOSE,
                    enabled: true,
                    hotkey: None,
                },
                ok_rect,
            );
        }
    }
    /// The notepad: the player's account and every company with the shares the player holds
    /// (Personal), or the figures of the companies (Corporate).
    fn draw_notepad(
        &mut self,
        ui: &mut Ui,
        root: NodeId,
        s: f32,
        pad: [f32; 4],
        list: &ListPage,
        first_scroll: usize,
    ) {
        let [px, py, pw, ph] = pad.map(|v| v * s);
        let (x, w) = (px + 14.0 * s, pw - 30.0 * s);
        let bottom = py + ph - 10.0 * s;
        let personal = self.stock_tab == 0;
        let person = self.human_person();
        let t = &self.texts;
        let size = 18.0 * s;
        let mut y = py + 18.0 * s;

        let quotes: Vec<Option<rt2_sim::fincmd::TradeQuote>> = list
            .table
            .ids
            .iter()
            .map(|&id| match (&self.screen, person) {
                (Screen::Game(g), Some(p)) if id != TOTAL && id != 0 => {
                    g.world.fin_trade_quote(p, id as i32)
                }
                _ => None,
            })
            .collect();
        if personal && let Some(p) = person {
            let (name, face) = self
                .with_info(|i| (i.person_name(p as u32), i.player_portrait(p as u32)))
                .unwrap_or_default();
            let face = face.and_then(|k| self.icons.brand.portraits.get(k).copied().flatten());
            picture(ui, root, face, [x, y, 84.0 * s, 96.0 * s]);
            let cash = quotes.iter().flatten().next().map_or(0.0, |q| q.cash);
            let power = quotes.iter().flatten().next().map_or(0.0, |q| q.power);
            let stock: f64 = quotes
                .iter()
                .flatten()
                .map(|q| f64::from(q.held) * f64::from(q.price))
                .sum();
            let (ax, aw, step) = (x + 98.0 * s, 210.0 * s, 23.0 * s);
            write(
                ui,
                root,
                &name,
                20.0 * s,
                INK,
                Align::Center,
                [ax, y, aw, step],
            );
            let rows = [
                (t.get(31, "Cash"), cash),
                (t.get(42, "Stocks"), stock),
                (t.get(181, "Net Worth"), cash + stock),
                (t.get(2261, "Purchasing Power"), power),
            ];
            for (i, (label, v)) in rows.iter().enumerate() {
                let ry = y + step * (i as f32 + 1.0) + if i == 3 { 6.0 * s } else { 0.0 };
                write(
                    ui,
                    root,
                    &format!("{label}:"),
                    size,
                    INK,
                    Align::Left,
                    [ax, ry, aw * 0.6, step],
                );
                let color = if *v < 0.0 { RED } else { INK };
                write(
                    ui,
                    root,
                    &money(*v),
                    size,
                    color,
                    Align::Right,
                    [ax + aw * 0.5, ry, aw * 0.5, step],
                );
            }
            y += 134.0 * s;
        } else {
            write(
                ui,
                root,
                &list.title,
                21.0 * s,
                INK,
                Align::Center,
                [x, y, w, 26.0 * s],
            );
            y += 36.0 * s;
        }

        // Column heads, underlined like the rest of the notepad.
        let logo_w = 30.0 * s;
        let words = [
            (t.get(305, "Buy").replace('&', ""), A_STOCK_BUY),
            (t.get(307, "Sell").replace('&', ""), A_STOCK_SELL),
            (t.get(309, "View").replace('&', ""), A_STOCK_VIEW),
        ];
        // Room for each link by the length of its word; the columns get the rest.
        let link_w = |word: &str| (word.chars().count() as f32 * 8.4 + 14.0).max(46.0) * s;
        let shown = if personal { 0.. } else { 2.. };
        let links_w = words[shown]
            .iter()
            .map(|(word, _)| link_w(word))
            .sum::<f32>()
            + 4.0 * s;
        let cols: Vec<(String, f32, Align)> = if personal {
            vec![
                (t.get(41, "Stock"), 0.40, Align::Left),
                (t.get(43, "Price"), 0.12, Align::Right),
                (t.get(44, "Shares Owned"), 0.25, Align::Right),
                (t.get(45, "Share Value"), 0.23, Align::Right),
            ]
        } else {
            let widths = [0.28, 0.10, 0.12, 0.18, 0.11, 0.12, 0.09];
            list.table
                .cols
                .iter()
                .zip(widths)
                .enumerate()
                .map(|(i, (c, w))| {
                    let a = if i == 0 { Align::Left } else { Align::Right };
                    (c.head.clone(), w, a)
                })
                .collect()
        };
        let tx = x + logo_w;
        let tw = w - logo_w - links_w;
        let gap = 6.0 * s;
        let head_h = 22.0 * s;
        let mut cx = tx;
        for (head, cw, align) in &cols {
            let r = [cx + gap / 2.0, y, tw * cw - gap, head_h];
            write(ui, root, head, 15.5 * s, INK, *align, r);
            cx += tw * cw;
        }
        ui.add(
            root,
            Kind::Panel {
                fill: Fill::Solid(INK),
            },
            at(tx, y + head_h, w - logo_w, s.max(1.0)),
        );
        y += head_h + 5.0 * s;

        let rowh = 26.0 * s;
        let n = list.table.rows.len();
        let visible = (((bottom - y) / rowh).floor() as usize).max(3);
        let first = first_scroll.min(n.saturating_sub(visible));
        let shown = visible.min(n - first);
        if n == 0 {
            write(
                ui,
                root,
                &t.a("Nothing to show."),
                size,
                INK,
                Align::Left,
                [tx, y, tw, rowh],
            );
        } else {
            // A click on a row opens the report of the company.
            for r in 0..shown {
                ui.add(
                    root,
                    Kind::Hotspot {
                        action: A_STOCK_VIEW + r as u32,
                        on: false,
                        enabled: true,
                    },
                    at(x, y + rowh * r as f32, logo_w + tw, rowh),
                );
            }
        }
        // All names in one size, small enough for the longest.
        let longest = (list.table.rows.iter())
            .filter_map(|r| r.first())
            .map(|n| n.chars().count())
            .max()
            .unwrap_or(1) as f32;
        let name_size = size
            .min((tw * cols[0].1 - gap) / (longest * 0.47))
            .max(size * 0.5);
        for r in 0..shown {
            let k = first + r;
            let id = list.table.ids[k];
            let ry = y + r as f32 * rowh;
            let logo = self
                .with_info(|i| i.company_logo(id))
                .and_then(|k| self.icons.brand.logos.get(k).copied().flatten());
            picture(
                ui,
                root,
                logo,
                [x, ry + 3.0 * s, logo_w - 5.0 * s, rowh - 6.0 * s],
            );
            let row = &list.table.rows[k];
            let cells: Vec<String> = match &quotes[k] {
                Some(q) if personal => vec![
                    row[0].clone(),
                    row[1].clone(),
                    int(i64::from(q.held)),
                    money(f64::from(q.held) * f64::from(q.price)),
                ],
                _ if personal => vec![row[0].clone(), row[1].clone(), "-".into(), "-".into()],
                _ => row.clone(),
            };
            let mut cx = tx;
            for (c, (cell, (_, cw, align))) in cells.iter().zip(&cols).enumerate() {
                let cell_r = [cx + gap / 2.0, ry, tw * cw - gap, rowh];
                let color = if cell.starts_with('-') && cell.len() > 1 {
                    RED
                } else {
                    INK
                };
                let size = if c == 0 { name_size } else { size };
                write(ui, root, cell, size, color, *align, cell_r);
                cx += tw * cw;
            }
            let can = |i: usize| match (&quotes[k], i) {
                (Some(q), 0) => q.can_buy || q.can_buy_margin,
                (Some(q), 1) => q.can_sell || q.can_short,
                _ => i == 2,
            };
            let mut lx = tx + tw + 4.0 * s;
            for (i, (word, action)) in words.iter().enumerate() {
                if !personal && i != 2 {
                    continue;
                }
                let lw = link_w(word);
                let link_r = [lx + 4.0 * s, ry, lw - 8.0 * s, rowh];
                lx += lw;
                if !can(i) {
                    continue;
                }
                link(
                    ui,
                    root,
                    word,
                    size,
                    action + r as u32,
                    Align::Center,
                    link_r,
                );
            }
        }
        if let Screen::Game(g) = &mut self.screen
            && let Some(i) = &mut g.info
            && i.screen == InfoScreen::Stock
        {
            i.scroll = first;
        }
    }
}
