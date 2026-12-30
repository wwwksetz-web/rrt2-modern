//! Renaming a station: a click on the name in the station window lets the player type over it
//! (LNG 1840; command `0x28` `cmd_rename_station`, commands.md 2.1). Enter or any other button
//! keeps the new name, Escape the old one.

use rt2_sim::build::cmd::BuildCmd;
use rt2_ui::{Kind, Layout, NodeId, Ui};
use winit::keyboard::KeyCode;

use super::super::build_dialogs::A_SD_NAME;
use super::super::{AppState, Screen};
use super::Dialog;

/// Characters the station record has room for.
const NAME_LEN: usize = 30;

impl AppState {
    /// Makes the name in the player's own station window a control.
    pub(in crate::state) fn station_name_spot(
        &self,
        ui: &mut Ui,
        root: NodeId,
        station: i32,
        rect: Layout,
    ) {
        if self.player_station(station) {
            let spot = Kind::Hotspot {
                action: A_SD_NAME,
                on: matches!(self.top_dialog(), Some(Dialog::RenameStation { .. })),
                enabled: true,
            };
            ui.add(root, spot, rect);
        }
    }

    pub(in crate::state) fn rename_station(&mut self, station: i32) {
        let name = self
            .with_info(|i| i.station_name(station as u32))
            .unwrap_or_default();
        self.push_dialog(Dialog::RenameStation { station, name });
    }

    /// Ends the typing, if any: `keep` gives the station the new name (an empty one is ignored).
    pub(in crate::state) fn rename_station_end(&mut self, keep: bool) {
        let Some(Dialog::RenameStation { station, name }) = self.top_dialog().cloned() else {
            return;
        };
        if let Screen::Game(g) = &mut self.screen {
            g.dialogs.pop();
        }
        let name = name.trim();
        if keep && !name.is_empty() {
            let mut bytes = [0u8; NAME_LEN + 1];
            // The records keep one byte per character (Latin-1).
            let latin = name.chars().filter_map(|c| u8::try_from(c).ok());
            for (b, c) in bytes.iter_mut().zip(latin.take(NAME_LEN)) {
                *b = c;
            }
            let cmd = BuildCmd::RenameStation {
                station,
                name: bytes,
            };
            if let Err(e) = self.issue(cmd) {
                let m = self.cmd_error_text(e, 394);
                self.toast_text(m);
            }
        }
        self.rebuild_ui();
    }

    /// Typing over the name; true when the key was consumed.
    pub(in crate::state) fn rename_station_key(
        &mut self,
        code: KeyCode,
        text: Option<&str>,
    ) -> bool {
        let Screen::Game(g) = &mut self.screen else {
            return false;
        };
        let Some(Dialog::RenameStation { name, .. }) = g.dialogs.last_mut() else {
            return false;
        };
        match code {
            KeyCode::Enter | KeyCode::NumpadEnter => self.rename_station_end(true),
            KeyCode::Escape => self.rename_station_end(false),
            KeyCode::Backspace => {
                name.pop();
                self.rebuild_ui();
            }
            _ => {
                let typed = text
                    .and_then(|t| t.chars().next())
                    .filter(|&c| u8::try_from(c).is_ok() && !c.is_control());
                if let Some(c) = typed
                    && name.chars().count() < NAME_LEN
                {
                    name.push(c);
                }
                self.rebuild_ui();
            }
        }
        true
    }
}
