//! The New Scenario options (manual chapter 3, "New Scenario"; `setup.win` of the original):
//! difficulty level presets, the financial and industrial models, sandbox mode, the two revenue
//! modifiers and the number of computer players, and how they reach `World::new_game`
//! ([`Setup::new_game_options`]).
//!
//! Applied to the world: the financial and industrial models (option byte `+0x32` of the
//! `0x574840` block, `docs/spec/finance.md` 13.9 and `world-tick.md` 10: bits 3..5 financial,
//! 0 / 8 / 0x10, bits 0..2 industrial, 0 / 1 / 2; bit 6 sandbox `0x40`), the revenue modifiers
//! (`0x574874` / `0x574875` at `+0x34` human and `+0x35` computer, 0..=10, 5 = neutral) and
//! the game seed (`+0x2e`); a campaign start sets the campaign block (`+0x16` index, `+0x1a` running,
//! `+0x2a` bonus choice, `+0x3d` set) and the fixed option bits `(opt & 0xd2) | 0x12` of `0x410de0`.
//!
//! Difficulty rating formula is decoded from `0x4b4de0` of `RT2_PLAT.EXE`.

use rt2_formats::map::Save;
use rt2_sim::NewGameOptions;

/// The skill level horses of the Game Setup box (LNG 1737..1745).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Level {
    Easy,
    Medium,
    Hard,
    Expert,
    Custom,
}

impl Level {
    pub const ALL: [Level; 5] = [
        Level::Easy,
        Level::Medium,
        Level::Hard,
        Level::Expert,
        Level::Custom,
    ];
}

/// Financial / industrial model (manual: Basic, Advanced, Expert).
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub enum Model {
    Basic,
    Advanced,
    Expert,
}

impl Model {
    pub const ALL: [Model; 3] = [Model::Basic, Model::Advanced, Model::Expert];

    pub fn index(self) -> i32 {
        self as i32
    }
}

/// Range of the revenue sliders in percent: the eleven positions the game keeps (`+0x34`, `+0x35`).
pub const REVENUE_RANGE: (i32, i32) = (-25, 25);
pub const REVENUE_STEP: i32 = 5;

/// The start year moves in these steps, and not beyond the last one.
pub const YEAR_STEP: u16 = 5;
pub const LAST_START_YEAR: u16 = 2000;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Setup {
    pub level: Level,
    pub sandbox: bool,
    pub financial: Model,
    pub industrial: Model,
    /// Revenue modifier of the human player and of the computer players, in percent.
    pub human_revenue: i32,
    pub computer_revenue: i32,
    /// Computer players the player asks for; the scenario's limits decide how many take part
    /// ([`PlayerRules::computers`]).
    pub computers: usize,
    /// Human players. Seats a network player leaves empty go to the computer.
    pub humans: usize,
    /// Years after the scenario's own start year at which the game begins.
    pub years_later: u16,
}

/// Opponents a new scenario starts with, where it allows them.
pub const DEFAULT_COMPUTERS: usize = 3;

/// Players the option block has room for.
const SEATS: usize = 32;

/// Characters a player can be (`0x551e89`, 0x23 bytes each); 0 has no name and stands for "to be
/// drawn at the start".
const PERSONAS: usize = 41;

/// Who may play a scenario: limits, seats and characters of the map file's header.
#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct PlayerRules {
    /// Lowest and highest number of players together, of humans and of computers (`+0x150`).
    pub total: (usize, usize),
    pub humans: (usize, usize),
    pub computers: (usize, usize),
    seats: Vec<SeatRule>,
    /// Characters that suit the scenario (`+0x208`).
    suits: Vec<bool>,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
struct SeatRule {
    computer: bool,
    human: bool,
    persona: u8,
}

/// A player who takes part: the person record it takes, in the order of the file's list.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Seat {
    pub slot: usize,
    pub human: bool,
    /// Which human or which computer, from 0.
    pub index: usize,
    pub persona: u8,
}

impl PlayerRules {
    pub fn from_save(save: &Save) -> PlayerRules {
        let h = &save.header;
        let n = |k: usize| {
            h.get(0x150 + 4 * k..0x154 + 4 * k)
                .map_or(0, |b| i32::from_le_bytes([b[0], b[1], b[2], b[3]]))
                .clamp(0, SEATS as i32) as usize
        };
        let people = save.persons.ordered().count();
        PlayerRules {
            total: (n(0), n(1)),
            humans: (n(2), n(3)),
            computers: (n(4), n(5)),
            seats: h
                .get(0x168..0x168 + 5 * SEATS)
                .unwrap_or_default()
                .chunks_exact(5)
                .take(people)
                .map(|b| SeatRule {
                    computer: b[2] != 0,
                    human: b[3] != 0,
                    persona: b[0],
                })
                .collect(),
            suits: h
                .get(0x208..0x208 + PERSONAS)
                .unwrap_or_default()
                .iter()
                .map(|&b| b != 0)
                .collect(),
        }
    }

    /// The computer players that take part when `wanted` are asked for (`0x4b46d4`).
    pub fn computers(&self, wanted: usize, humans: usize) -> usize {
        let low = self.computers.0.max(self.total.0.saturating_sub(humans));
        let high = self.computers.1.min(self.total.1.saturating_sub(humans));
        let seats = self.seats.iter().filter(|s| s.computer).count();
        wanted.max(low).min(high).min(seats)
    }

    /// Everybody who takes part, in seat order (`0x4b45b0`), each with a character of their own
    /// (`0x4b4360`). The same seed gives the same characters.
    pub fn seat(&self, wanted: usize, humans: usize, seed: u32) -> Vec<Seat> {
        let humans = humans.clamp(self.humans.0, self.humans.1.max(1)).max(1);
        let computers = self.computers(wanted, humans);
        let mut taken: Vec<Option<Seat>> = vec![None; self.seats.len()];
        for (human, count) in [(true, humans), (false, computers)] {
            for index in 0..count {
                // First a seat only this kind can have, then any it may have.
                let free = |own: bool| {
                    self.seats.iter().zip(&taken).position(|(s, t)| {
                        let (may, other) = if human {
                            (s.human, s.computer)
                        } else {
                            (s.computer, s.human)
                        };
                        t.is_none() && may && !(own && other)
                    })
                };
                if let Some(slot) = free(true).or_else(|| free(false)) {
                    taken[slot] = Some(Seat {
                        slot,
                        human,
                        index,
                        persona: self.seats[slot].persona,
                    });
                }
            }
        }
        // Characters the scenario names stay reserved, also when that seat is empty.
        let mut used = [false; PERSONAS];
        used[0] = true;
        for s in &self.seats {
            if let Some(u) = used.get_mut(s.persona as usize) {
                *u = true;
            }
        }
        for seat in taken.iter_mut().flatten().filter(|s| s.persona == 0) {
            let free = |suits: bool| -> Vec<usize> {
                (0..PERSONAS)
                    .filter(|&p| !used[p] && (!suits || self.suits.get(p) == Some(&true)))
                    .collect()
            };
            let mut choice = free(true);
            if choice.is_empty() {
                choice = free(false);
            }
            let k = rt2_sim::rng::hash_range(seed, 0, choice.len() as i32 - 1);
            let p = choice.get(k as usize).copied().unwrap_or(1);
            used[p] = true;
            seat.persona = p as u8;
        }
        taken.into_iter().flatten().collect()
    }
}

impl Setup {
    /// The preset of a level (manual, "Skill Levels"). `Custom` starts from the Expert models
    /// with neutral modifiers, like the manual's screenshot.
    pub fn preset(level: Level) -> Setup {
        let (fin, ind, human, computer) = match level {
            Level::Easy => (Model::Basic, Model::Basic, 20, -10),
            Level::Medium => (Model::Advanced, Model::Advanced, 0, 0),
            Level::Hard => (Model::Expert, Model::Expert, -10, 10),
            Level::Expert => (Model::Expert, Model::Expert, -20, 20),
            Level::Custom => (Model::Expert, Model::Expert, 0, 0),
        };
        Setup {
            level,
            sandbox: false,
            financial: fin,
            industrial: ind,
            human_revenue: human,
            computer_revenue: computer,
            computers: DEFAULT_COMPUTERS,
            humans: 1,
            years_later: 0,
        }
    }

    /// Chooses a level: a preset replaces the models and modifiers (not the computer players
    /// or sandbox mode); `Custom` only changes the label.
    pub fn set_level(&mut self, level: Level) {
        if level == Level::Custom {
            self.level = level;
            return;
        }
        let p = Setup::preset(level);
        self.level = level;
        self.financial = p.financial;
        self.industrial = p.industrial;
        self.human_revenue = p.human_revenue;
        self.computer_revenue = p.computer_revenue;
    }

    /// After any option change the level label follows the settings: a preset when they equal
    /// one, else `Custom` (manual: "Changes you make outside these skill settings fall under the
    /// Custom skill level").
    pub fn relabel(&mut self) {
        self.level = Level::ALL[..4]
            .iter()
            .copied()
            .find(|&l| {
                let p = Setup::preset(l);
                p.financial == self.financial
                    && p.industrial == self.industrial
                    && p.human_revenue == self.human_revenue
                    && p.computer_revenue == self.computer_revenue
            })
            .unwrap_or(Level::Custom);
    }

    pub fn set_financial(&mut self, m: Model) {
        self.financial = m;
        self.relabel();
    }

    pub fn set_industrial(&mut self, m: Model) {
        self.industrial = m;
        self.relabel();
    }

    pub fn step_human(&mut self, dir: i32) {
        self.human_revenue =
            (self.human_revenue + dir * REVENUE_STEP).clamp(REVENUE_RANGE.0, REVENUE_RANGE.1);
        self.relabel();
    }

    pub fn step_computer(&mut self, dir: i32) {
        self.computer_revenue =
            (self.computer_revenue + dir * REVENUE_STEP).clamp(REVENUE_RANGE.0, REVENUE_RANGE.1);
        self.relabel();
    }

    /// Moves the start year of a scenario that begins in `first`. Choices are whole multiples of
    /// [`YEAR_STEP`] after the first one, up to [`LAST_START_YEAR`].
    pub fn step_year(&mut self, first: u16, dir: i32) {
        let now = first + self.years_later;
        let step = YEAR_STEP;
        let next = if dir > 0 {
            (now / step + 1) * step
        } else {
            now.saturating_sub(1) / step * step
        };
        self.years_later = next.clamp(first, first.max(LAST_START_YEAR)) - first;
    }

    pub fn set_sandbox(&mut self, on: bool) {
        self.sandbox = on;
    }

    /// The "Difficulty Rating: N %" (LNG 186). Decoded from `0x4b4de0` of `RT2_PLAT.EXE`:
    /// financial base (Basic 10, Advanced 40, Expert 50), industrial model multiplier
    /// (Basic x1, Advanced x1.7, Expert x2), computer player contribution scaled by computer
    /// revenue modifier, and final factor from human revenue modifier (`(15 - human_mod) * 0.1`).
    /// In sandbox mode "money and competition are non-factors": 0 %.
    pub fn rating(&self, computers: usize) -> u32 {
        if self.sandbox {
            return 0;
        }
        let fin: f64 = match self.financial {
            Model::Basic => 10.0,
            Model::Advanced => 40.0,
            Model::Expert => 50.0,
        };
        let base: f64 = match self.industrial {
            Model::Basic => fin,
            Model::Advanced => (fin * 1.7).floor(),
            Model::Expert => fin * 2.0,
        };
        let comp_revenue = (((self.computer_revenue / 5) + 5).clamp(0, 10)) as f64;
        let comp_scaled = (computers * 10) as f64;
        let t = (comp_revenue * 0.1 * comp_scaled + base).floor();
        let human_mod = ((self.human_revenue / 5) + 5).clamp(0, 10);
        let human_factor = (15 - human_mod) as f64;
        let r = (t * human_factor * 0.1).floor();
        r.max(0.0) as u32
    }
}

/// Which scenario of which campaign a campaign start plays (`scenarios.md` 5).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct CampaignStart {
    /// 0 the classic campaign, 1 "The Second Century".
    pub set: usize,
    /// Scenario index 0..18 within the set.
    pub index: usize,
    /// Difficulty 0..=2 (`CampaignDifficulty1To3 = difficulty + 1`).
    pub difficulty: usize,
    /// Bonus choice 0..=2 (`CampaignChoice1To3 = choice + 1`).
    pub bonus: usize,
}

fn put_u32(b: &mut [u8], off: usize, v: u32) {
    if let Some(d) = b.get_mut(off..off + 4) {
        d.copy_from_slice(&v.to_le_bytes());
    }
}

impl Setup {
    /// The options `World::new_game` takes (`0x574840` block, campaign block `0x566d00`): the
    /// map's own blocks with the setup screen's choices written over them. `seed` becomes the
    /// game seed and the CRT state of the start (the original uses the clock, `world-tick.md`
    /// 10), so the caller picks it: fixed for tests and screenshots, the wall clock when playing.
    pub fn new_game_options(
        &self,
        map: &Save,
        name: &str,
        campaign: Option<&CampaignStart>,
        seed: u32,
    ) -> NewGameOptions {
        let mut o = NewGameOptions::from_save(map, name, campaign.is_some(), seed);
        if o.trailer.len() >= 0x36 {
            o.trailer[0x2e..0x32].copy_from_slice(&seed.to_le_bytes());
            // `+0x22`: the start year. The map file's own block holds a stale value (B&O: 1880);
            // the setup (`0x4b3ac0`, `world-tick.md` 10) fills in the scenario's start year, the
            // `Date` of its preview.
            let later = if campaign.is_some() {
                0
            } else {
                self.years_later
            };
            o.trailer[0x22..0x24].copy_from_slice(&(map.date.year + later).to_le_bytes());
            let opt = o.trailer[0x32];
            let sandbox_bit = if self.sandbox { 0x40 } else { 0 };
            o.trailer[0x32] = if campaign.is_some() {
                // `0x410de0`: `options & 0xd2 | 0x12` whatever the difficulty.
                (opt & 0xd2) | 0x12
            } else {
                (opt & 0x80)
                    | sandbox_bit
                    | ((self.financial.index() as u8) << 3)
                    | (self.industrial.index() as u8)
            };
            // `+0x34` and `+0x35`: human and computer revenue modifiers (0..=10, 5 neutral).
            o.trailer[0x34] = ((self.human_revenue / 5) + 5).clamp(0, 10) as u8;
            o.trailer[0x35] = ((self.computer_revenue / 5) + 5).clamp(0, 10) as u8;
            // Who plays (`+0`: the number of computer players; `+0x36`: 4 bytes per person of the
            // map). A campaign scenario has every opponent it allows (`0x410f1c`).
            let rules = PlayerRules::from_save(map);
            let wanted = if campaign.is_some() {
                SEATS
            } else {
                self.computers
            };
            let seats = rules.seat(wanted, self.humans, seed);
            if !seats.is_empty() {
                for e in o.trailer[0x36..].chunks_exact_mut(4).take(SEATS) {
                    e[1] = 0xff;
                    e[2] = 0xff;
                    e[3] &= !1;
                }
                for s in &seats {
                    let Some(e) = o.trailer.get_mut(0x36 + 4 * s.slot..0x3a + 4 * s.slot) else {
                        continue;
                    };
                    e[0] = s.persona;
                    e[if s.human { 1 } else { 2 }] = s.index as u8;
                    e[3] |= 1;
                }
                o.trailer[0] = seats.iter().filter(|s| !s.human).count() as u8;
            }
        }
        if let Some(c) = campaign {
            // `world-tick.md` 10: `0x566d00 + 0` difficulty, `+0x16` index, `+0x1a` running,
            // `+0x2a` choice, `+0x3d` set. The widths are inferred from the spacing of the
            // addresses.
            put_u32(&mut o.block86, 0, c.difficulty as u32);
            put_u32(&mut o.block86, 0x16, c.index as u32);
            put_u32(&mut o.block86, 0x1a, 1);
            put_u32(&mut o.block86, 0x2a, c.bonus as u32);
            if let Some(b) = o.block86.get_mut(0x3d) {
                *b = c.set as u8;
            }
        }
        o
    }
}

impl Default for Setup {
    fn default() -> Self {
        Setup::preset(Level::Easy)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn rules(total: (usize, usize), computers: (usize, usize), seats: &str) -> PlayerRules {
        PlayerRules {
            total,
            humans: (1, 4),
            computers,
            seats: seats
                .chars()
                .map(|c| SeatRule {
                    computer: c != 'H',
                    human: c != 'C',
                    persona: 0,
                })
                .collect(),
            suits: (0..PERSONAS).map(|p| p % 5 == 1).collect(),
        }
    }

    #[test]
    fn the_scenario_limits_its_computer_players() {
        let r = rules((2, 5), (0, 4), "HBBBB");
        assert_eq!(r.computers(0, 1), 1, "two players at least");
        assert_eq!(r.computers(9, 1), 4);
        assert_eq!(r.computers(9, 3), 2, "five players at most");
        assert_eq!(rules((4, 4), (3, 3), "HCCC").computers(0, 1), 3);
        assert_eq!(rules((1, 1), (0, 0), "H").computers(3, 1), 0);
    }

    #[test]
    fn players_take_seats_of_their_own_kind_and_different_characters() {
        // The human skips the computer's seat and leaves the shared one free.
        let s = rules((1, 3), (0, 2), "CBH").seat(2, 1, 9);
        let who: Vec<_> = s.iter().map(|s| (s.slot, s.human, s.index)).collect();
        assert_eq!(who, [(0, false, 0), (1, false, 1), (2, true, 0)]);
        let r = rules((1, 5), (0, 4), "HBBBB");
        for seed in 1..40 {
            let s = r.seat(4, 1, seed);
            assert_eq!(s, r.seat(4, 1, seed));
            let mut p: Vec<u8> = s.iter().map(|s| s.persona).collect();
            assert!(p.iter().all(|p| p % 5 == 1), "{p:?}");
            p.sort_unstable();
            p.dedup();
            assert_eq!(p.len(), 5);
        }
    }

    #[test]
    fn the_start_year_moves_in_round_steps_from_the_scenarios_own() {
        let mut s = Setup::default();
        s.step_year(1862, -1);
        assert_eq!(s.years_later, 0);
        s.step_year(1862, 1);
        assert_eq!(1862 + s.years_later, 1865);
        s.step_year(1862, 1);
        assert_eq!(1862 + s.years_later, 1870);
        s.step_year(1862, -1);
        s.step_year(1862, -1);
        assert_eq!(s.years_later, 0);
        for _ in 0..100 {
            s.step_year(1862, 1);
        }
        assert_eq!(1862 + s.years_later, LAST_START_YEAR);
        s.years_later = 0;
        s.step_year(2042, 1);
        assert_eq!(s.years_later, 0);
    }

    #[test]
    fn presets_follow_the_manual() {
        let e = Setup::preset(Level::Easy);
        assert_eq!(
            (
                e.financial,
                e.industrial,
                e.human_revenue,
                e.computer_revenue
            ),
            (Model::Basic, Model::Basic, 20, -10)
        );
        let m = Setup::preset(Level::Medium);
        assert_eq!(
            (m.financial, m.human_revenue, m.computer_revenue),
            (Model::Advanced, 0, 0)
        );
        let h = Setup::preset(Level::Hard);
        assert_eq!(
            (h.financial, h.human_revenue, h.computer_revenue),
            (Model::Expert, -10, 10)
        );
        let x = Setup::preset(Level::Expert);
        assert_eq!((x.human_revenue, x.computer_revenue), (-20, 20));
    }

    #[test]
    fn changing_an_option_falls_back_to_custom_and_back() {
        let mut s = Setup::default();
        assert_eq!(s.level, Level::Easy);
        s.set_financial(Model::Expert);
        assert_eq!(s.level, Level::Custom);
        s.set_financial(Model::Basic);
        assert_eq!(s.level, Level::Easy);
        s.step_human(1);
        assert_eq!(s.level, Level::Custom);
        s.set_level(Level::Hard);
        assert_eq!(s.level, Level::Hard);
        assert_eq!((s.financial, s.human_revenue), (Model::Expert, -10));
    }

    #[test]
    fn revenue_modifiers_are_clamped() {
        let mut s = Setup::default();
        for _ in 0..40 {
            s.step_human(1);
            s.step_computer(-1);
        }
        assert_eq!(s.human_revenue, REVENUE_RANGE.1);
        assert_eq!(s.computer_revenue, REVENUE_RANGE.0);
    }

    #[test]
    fn rating_matches_the_manual_screenshots_and_grows_with_difficulty() {
        // C303: Easy, one player: 6 %. C305: Custom with the Expert models: 100 %.
        assert_eq!(Setup::preset(Level::Easy).rating(0), 6);
        assert_eq!(Setup::preset(Level::Custom).rating(0), 100);
        let mut last = 0;
        for l in [Level::Easy, Level::Medium, Level::Hard] {
            let r = Setup::preset(l).rating(0);
            assert!(r >= last);
            last = r;
        }
        let mut s = Setup::preset(Level::Medium);
        let base = s.rating(1);
        assert!(s.rating(3) > base, "more computer players: harder");
        s.sandbox = true;
        assert_eq!(s.rating(1), 0);
    }

    #[test]
    fn new_game_options_sets_sandbox_and_revenue_modifiers() {
        let Some(d) = std::env::var_os("RT2_ASSETS")
            .map(std::path::PathBuf::from)
            .or_else(|| std::env::var_os("RRT2_ASSETS").map(std::path::PathBuf::from))
            .or_else(|| dirs::data_dir().map(|d| d.join("railroad-tycoon-2")))
        else {
            return;
        };
        let maps = d.join("maps");
        let Ok(mut r) = std::fs::read_dir(maps) else {
            return;
        };
        let Some(p) = r
            .find_map(|e| e.ok().map(|e| e.path()))
            .filter(|p| p.extension().is_some_and(|e| e.eq_ignore_ascii_case("mp2")))
        else {
            return;
        };
        let Ok(bytes) = std::fs::read(p) else {
            return;
        };
        let Ok(save) = Save::parse(&bytes) else {
            return;
        };
        let mut s = Setup::preset(Level::Easy);
        s.sandbox = true;
        let opt = s.new_game_options(&save, "Test", None, 42);
        assert_eq!(opt.trailer[0x32] & 0x40, 0x40);
        // Easy preset: human +20 % => index 9, computer -10 % => index 3.
        assert_eq!(opt.trailer[0x34], 9);
        assert_eq!(opt.trailer[0x35], 3);
    }
}
