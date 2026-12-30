//! Company book pages added for the remaining original screens (docs/reference/screens.md G2,
//! G5, G13): the Overview tab of `compndtl.win`, the Territories tab data and the full-screen
//! company list `compnlst.win`. Read-only over the save, like the rest of `info`.
//!
//! Offsets: finance.md 1 (company record), 13.1..13.4 (chairman performance, salary, bonus,
//! standing in the territories), 14.2 (manager table), scenarios.md (track and speed counters).

use super::*;

/// Company record offsets used here (finance.md 1, scenarios.md "empresa").
const CO_SALARY: usize = 0x134;
const CO_MANAGER: usize = 0x13c;
const CO_CHAIR_SINCE: usize = 0x470;
const CO_BONUS: usize = 0x474;
const CO_BONUS_YEAR: usize = 0x46e;
const CO_PERF: usize = 0x46a;
const CO_TRAINS: usize = 0x27;
const CO_STATIONS: usize = 0x172;
const CO_TRACK_ALL: usize = 0x182;
const CO_TRACK_SINGLE: usize = 0x186;
const CO_TRACK_DOUBLE: usize = 0x18a;
const CO_LOADS_YEAR: usize = 0x192;
const CO_SPEED_N: usize = 0x196;
const CO_SPEED_SUM: usize = 0x19a;
const CO_LOADS_LIFE: usize = 0x19e;
const CO_GOODWILL: usize = 0x4229;
const CO_LOGO: usize = 0x2b;
/// Territory blocks of the company record: rights byte at `+0x479 + t * 0x1ed`, standing
/// (i16) one byte later (finance.md 13.4).
const CO_TERR: usize = 0x479;
const CO_TERR_STRIDE: usize = 0x1ed;
/// `manager_table` of the executable image (finance.md 14.2): salary i32 at `+0x11 * i`.
const MANAGER_TABLE: u32 = 0x0054_fdad;

/// One territory as the company book's Territories tab lists it.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct TerritoryRow {
    pub slot: u32,
    pub region: u8,
    pub name: String,
    /// Rights bits of the company: 0 trains, 1 track, 2 buildings, 3 stations.
    pub rights: u8,
    /// Standing of the company in the territory, -10000..10000 (finance.md 13.4).
    pub goodwill: i32,
}

impl Info<'_> {
    /// The logo / colour index of a company (`+0x2b`, 0..40).
    pub fn company_logo(&self, slot: u32) -> usize {
        rec(&self.save.companies, slot).map_or(0, |r| usize::from(r.u8(CO_LOGO)).min(40))
    }

    /// The territories with the company's rights and goodwill (empty for a map without any).
    pub fn territory_rows(&self, company: u32) -> Vec<TerritoryRow> {
        let co = rec(&self.save.companies, company);
        self.save
            .territories
            .ordered()
            .map(|r| {
                let t = Rec(&r.data);
                let base = CO_TERR + r.slot * CO_TERR_STRIDE;
                TerritoryRow {
                    slot: r.slot as u32,
                    region: t.u8(0x2a),
                    name: {
                        let n = t.text(4, 0x24);
                        if n.is_empty() { DASH.to_owned() } else { n }
                    },
                    rights: co.as_ref().map_or(0, |c| c.u8(base)),
                    goodwill: co.as_ref().map_or(0, |c| i32::from(c.i16(base + 1))),
                }
            })
            .collect()
    }

    /// Active companies in the game's company set (`0x570729`, `0x57072d`), matching the
    /// indices of each person's `PE_HOLDINGS` table.
    pub(crate) fn company_set(&self) -> Vec<usize> {
        let n = self
            .save
            .state
            .get(0x241..0x245)
            .map_or(0, |b| {
                i32::from_le_bytes(b.try_into().unwrap()).max(0) as usize
            })
            .min(36);
        (0..n)
            .map(|i| {
                let off = 0x245 + 2 * i;
                self.save
                    .state
                    .get(off..off + 2)
                    .map_or(0, |b| u16::from_le_bytes(b.try_into().unwrap()) as usize)
            })
            .collect()
    }

    /// Portrait index (`bigp00..40`, `brplyr00..40`) of person `slot` (`playrdtl.win`): byte `+1` of
    /// the persona's table record (finance.md 14.4), the persona being the person's `+0x52f`.
    pub fn player_portrait(&self, slot: u32) -> Option<usize> {
        let p = rec(&self.save.persons, slot)?;
        let img_idx = p.u8(0x132);
        if img_idx > 0 && usize::from(img_idx) <= 40 {
            return Some(usize::from(img_idx));
        }
        let persona = u32::from(p.u8(0x52f)).min(40);
        Some(usize::from(self.data.image.u8(0x0055_1e88 + persona * 0x23 + 1)).min(40))
    }

    /// Portrait index (`bigp00..40`, `brplyr00..40`) of the chairman of `company`.
    pub fn chairman_portrait(&self, company: u32) -> Option<usize> {
        let chair = rec(&self.save.companies, company)?.i32(CO_CHAIRMAN);
        let slot = u32::try_from(chair).ok().filter(|&c| c > 0)?;
        self.player_portrait(slot)
    }

    /// Player detail page (`playrdtl.win`, screens.md H1): tycoon's portrait, bio, position,
    /// play style, wealth (cash, stock, net worth, purchasing power) and stock portfolio.
    pub fn player_page(&self, slot: u32) -> Page {
        let Some(p) = rec(&self.save.persons, slot) else {
            return Page {
                title: self.t(1726, "Players"),
                left: vec![Block::Note(self.a("No such player."))],
                ..Page::default()
            };
        };
        let is_human = p.u8(PE_HUMAN) != 0;
        let name = self.person_name(slot);
        let title = if is_human && self.detailed() {
            format!("{name} *")
        } else {
            name
        };
        let chair = p.i32(PE_CHAIR_OF);
        let subtitle = if chair > 0 {
            format!(
                "{}: {}",
                self.t(112, "Chairman"),
                self.company_name(chair as u32)
            )
        } else {
            self.a("Independent Tycoon")
        };

        let bio = {
            let b = p.text(0x27, 250);
            if !b.is_empty() {
                b
            } else {
                let persona = u32::from(p.u8(0x52f)).min(40);
                let bio_id = u32::from(self.data.image.u16(0x0055_1ea9 + 0x23 * persona));
                let s = if bio_id > 0 {
                    self.t(bio_id, "")
                } else {
                    String::new()
                };
                if !s.is_empty() {
                    s
                } else {
                    self.t(1540 + 2 * persona, "")
                }
            }
        };

        let mut left = Vec::new();
        if !bio.is_empty() {
            left.push(Block::Note(bio));
        }

        let facts = vec![
            (
                self.a("Type"),
                if is_human {
                    self.a("Human Player")
                } else {
                    self.a("Computer Tycoon")
                },
            ),
            (
                self.t(112, "Chairman"),
                if chair > 0 {
                    self.company_name(chair as u32)
                } else {
                    DASH.to_owned()
                },
            ),
            (self.a("Reputation"), p.i32(PE_REPUTATION).to_string()),
        ];
        left.push(Block::Facts(facts));

        let persona = u32::from(p.u8(0x52f)).min(40);
        let base = 0x0055_1e88 + 0x23 * persona;
        let trait_val = |off: u32| self.data.image.i32(base + off);
        let trait_desc = |v: i32| {
            if v >= 60 {
                self.a("High")
            } else if v <= 20 {
                self.a("Low")
            } else {
                self.a("Moderate")
            }
        };
        let traits = vec![
            (self.a("Aggressiveness"), trait_desc(trait_val(0x03))),
            (self.a("Margin trading"), trait_desc(trait_val(0x07))),
            (self.a("Short selling"), trait_desc(trait_val(0x0b))),
            (self.a("External investments"), trait_desc(trait_val(0x0f))),
            (self.a("Bond issuance"), trait_desc(trait_val(0x13))),
            (self.a("Rail expansion"), trait_desc(trait_val(0x17))),
            (self.a("Industry investment"), trait_desc(trait_val(0x1b))),
        ];
        left.push(Block::Facts(traits));

        let cash = p.f64(PE_CASH);
        let set = self.company_set();
        let mut stock_total = 0.0f64;
        let mut weighted_stock = 0.0f64;
        let mut holdings_rows = Vec::new();

        for (idx, &c) in set.iter().enumerate() {
            let h = p.i32(PE_HOLDINGS + 4 * idx);
            if h == 0 {
                continue;
            }
            let standing = rec(&self.save.companies, c as u32).map(|r| self.standing(&r, c as u32));
            let price = standing.as_ref().and_then(|s| s.price).unwrap_or(0);
            // The buying power counts with the price of the last trade, like the trades do.
            let last = standing.map_or(0.0, |s| f64::from(s.co.last_price));
            let val = f64::from(h) * f64::from(price);
            stock_total += val;
            if h > 0 {
                weighted_stock += f64::from(h) * last * 0.5;
            } else {
                weighted_stock += f64::from(h) * last * 1.5;
            }
            holdings_rows.push((
                c as u32,
                vec![
                    self.company_name(c as u32),
                    int(i64::from(h)),
                    money(f64::from(price)),
                    money(val),
                ],
            ));
        }

        let net_worth = cash + stock_total;
        let power = cash + weighted_stock;

        let wealth_facts = vec![
            (self.t(31, "Cash"), money(cash)),
            (self.t(41, "Stock"), money(stock_total)),
            (self.t(181, "Net Worth"), money(net_worth)),
            (self.t(2261, "Purchasing Power"), money(power)),
        ];

        let mut right = vec![Block::Facts(wealth_facts)];

        let mut table = Table::new(&[
            (&self.t(178, "Company"), 3.0, false),
            (&self.a("Shares"), 1.8, true),
            (&self.t(1005, "Price"), 1.6, true),
            (&self.a("Value"), 2.0, true),
        ]);
        for (id, row) in holdings_rows {
            table.push(id, row);
        }
        if table.rows.is_empty() {
            right.push(Block::Note(self.a("No stock holdings.")));
        } else {
            right.push(Block::Table {
                title: self.t(40, "Stock Holdings"),
                table,
            });
        }

        Page {
            title,
            subtitle,
            left,
            right,
        }
    }

    /// Salary of manager `i` from the executable's table (finance.md 14.2).
    fn manager_salary(&self, i: i32) -> i32 {
        self.data.image.i32(MANAGER_TABLE + 0x11 * i as u32)
    }

    /// Company book, Overview tab (`compndtl.win`, manual chapter 7): the chairman and the
    /// manager with their pay, the bonus, and a quick look at the operation.
    pub fn overview_page(&self, slot: u32) -> Page {
        let Some(r) = rec(&self.save.companies, slot) else {
            return Page {
                title: self.t(111, "Finances"),
                left: self.with_banner(vec![Block::Note(self.a("No such company."))]),
                ..Page::default()
            };
        };
        let d = self.detailed();
        let s = self.standing(&r, slot);
        let co = &s.co;
        let cell = |v: String| if d { v } else { DASH.to_owned() };
        let chair = r.i32(CO_CHAIRMAN);
        let mgr = r.i32(CO_MANAGER);
        let chairman = vec![
            (
                self.t(112, "Chairman"),
                if chair > 0 && d {
                    self.person_name(chair as u32)
                } else {
                    DASH.to_owned()
                },
            ),
            (
                self.t(113, "Salary %1/year")
                    .replace("%1", &money(f64::from(r.i32(CO_SALARY)))),
                String::new(),
            ),
            (self.a("Performance"), cell(r.i32(CO_PERF).to_string())),
            (
                self.a("Last bonus"),
                cell(if r.i32(CO_BONUS) > 0 {
                    format!(
                        "{} ({})",
                        money(f64::from(r.i32(CO_BONUS))),
                        r.i16(CO_BONUS_YEAR)
                    )
                } else {
                    DASH.to_owned()
                }),
            ),
            (
                self.a("Chairman since"),
                cell(r.i16(CO_CHAIR_SINCE).to_string()),
            ),
        ];
        let mut manager = Vec::new();
        if d && (0..40).contains(&mgr) {
            manager.push((self.t(116, "Manager"), self.t(1456 + 2 * mgr as u32, "")));
            manager.push((
                self.t(113, "Salary %1/year")
                    .replace("%1", &money(f64::from(self.manager_salary(mgr)))),
                String::new(),
            ));
        } else {
            manager.push((self.t(116, "Manager"), DASH.to_owned()));
        }
        let mut left = vec![Block::Facts(chairman), Block::Facts(manager)];
        if d && (0..40).contains(&mgr) {
            left.push(Block::Note(self.t(1457 + 2 * mgr as u32, "")));
        }
        let year = |i: usize| co.cats[..i].iter().sum::<f64>();
        let revenue = year(5);
        let profit = co.cats.iter().sum::<f64>();
        let speed = r.i32(CO_SPEED_SUM) / r.i32(CO_SPEED_N).max(1);
        let ops = vec![
            (self.t(984, "Revenue"), cell(money(revenue))),
            (self.t(36, "Profit"), cell(money(profit))),
            (self.t(31, "Cash"), cell(money(co.acct[0]))),
            (
                self.t(979, "Debt"),
                cell(money(-co.acct[finance::ACCT_DEBT])),
            ),
            (
                self.t(1011, "Credit Rating"),
                s.price.map_or(DASH.into(), |_| self.grade(s.rating)),
            ),
            (
                self.t(1009, "Dividend Per Share"),
                cell(format!("${:.2}", co.dividend)),
            ),
            (
                self.t(1005, "Share Price"),
                s.price.map_or(DASH.into(), |p| money(f64::from(p))),
            ),
            (self.a("Founded"), cell(co.founded.to_string())),
        ];
        let network = vec![
            (self.t(978, "Trains"), cell(r.i32(CO_TRAINS).to_string())),
            (self.a("Stations"), cell(r.i32(CO_STATIONS).to_string())),
            (
                self.a("Track (single / double cells)"),
                cell(format!(
                    "{} / {}",
                    int(i64::from(r.i32(CO_TRACK_SINGLE))),
                    int(i64::from(r.i32(CO_TRACK_DOUBLE)))
                )),
            ),
            (
                self.a("Track cells laid"),
                cell(int(i64::from(r.i32(CO_TRACK_ALL)))),
            ),
            (
                self.a("Average speed"),
                cell(self.af("%1 mph", &[speed.to_string()])),
            ),
            (
                self.a("Loads hauled (year / lifetime)"),
                cell(format!(
                    "{} / {}",
                    int(i64::from(r.i32(CO_LOADS_YEAR))),
                    int(i64::from(r.i32(CO_LOADS_LIFE)))
                )),
            ),
            (self.a("Goodwill"), cell(format!("{}", r.i32(CO_GOODWILL)))),
        ];
        Page {
            title: self.company_name(slot),
            subtitle: format!(
                "{}: {}",
                self.t(112, "Chairman"),
                if chair > 0 && d {
                    self.person_name(chair as u32)
                } else {
                    DASH.to_owned()
                }
            ),
            left: self.with_banner(left),
            right: vec![Block::Facts(ops), Block::Facts(network)],
        }
    }

    /// Territories tab, the table beside the map views (`compndtl.win`).
    pub fn territories_page(&self, company: u32) -> Page {
        let rows = self.territory_rows(company);
        let mut t = Table::new(&[
            (&self.a("Territory"), 3.0, false),
            (&self.a("Run trains"), 1.2, true),
            (&self.a("Lay track"), 1.2, true),
            (&self.a("Buildings"), 1.2, true),
            (&self.a("Stations"), 1.2, true),
            (&self.a("Goodwill"), 1.2, true),
        ]);
        let yn = |on: bool| if on { self.a("yes") } else { self.a("no") };
        for r in &rows {
            t.push(
                r.slot,
                vec![
                    r.name.clone(),
                    yn(r.rights & 1 != 0),
                    yn(r.rights & 2 != 0),
                    yn(r.rights & 4 != 0),
                    yn(r.rights & 8 != 0),
                    format!("{}", r.goodwill / 100),
                ],
            );
        }
        Page {
            title: self.company_name(company),
            subtitle: self.t(2369, "Territories"),
            left: vec![],
            right: vec![if rows.is_empty() {
                Block::Note(self.a("This map has no political divisions."))
            } else {
                Block::Table {
                    title: self.t(2369, "Territories"),
                    table: t,
                }
            }],
        }
    }

    /// The full-screen company list (`compnlst.win`): one row per active company; the row id
    /// is the pool slot.
    pub fn companies_list(&self) -> ListPage {
        let mut t = Table::new(&[
            (&self.t(178, "Company"), 3.0, false),
            (&self.t(112, "Chairman"), 2.6, false),
            (&self.t(31, "Cash"), 1.6, true),
            (&self.t(984, "Revenue"), 1.6, true),
            (&self.t(36, "Profit"), 1.6, true),
            (&self.t(43, "Price"), 1.0, true),
            (&self.a("Rating"), 0.9, true),
            (&self.a("Founded"), 0.9, true),
        ]);
        let d = self.detailed();
        if d && crate::buildtools::human_company(self.save).is_none() {
            t.push(
                0,
                vec![
                    self.t(519, "<<<Start a new company>>>"),
                    DASH.into(),
                    DASH.into(),
                    DASH.into(),
                    DASH.into(),
                    DASH.into(),
                    DASH.into(),
                    DASH.into(),
                ],
            );
        }
        for r in self.save.companies.ordered() {
            let rr = Rec(&r.data);
            if d && rr.i32(CO_ACTIVE) == 0 {
                continue;
            }
            let s = self.standing(&rr, r.slot as u32);
            let mark = if self.is_human_company(&rr) { " *" } else { "" };
            let slot = r.slot as u32;
            let cell = |v: String| if d { v } else { DASH.to_owned() };
            t.push(
                slot,
                vec![
                    format!("{}{mark}", self.company_name(slot)),
                    self.chairman_name(slot),
                    cell(money(s.co.acct[0])),
                    cell(money(s.co.cats[..5].iter().sum::<f64>())),
                    cell(money(s.co.cats.iter().sum::<f64>())),
                    s.price.map_or(DASH.into(), |p| money(f64::from(p))),
                    s.price.map_or(DASH.into(), |_| self.grade(s.rating)),
                    cell(s.co.founded.to_string()),
                ],
            );
        }
        ListPage {
            title: self.a("Companies"),
            table: t,
        }
    }
}

// ---- train detail: instrument panel (screens.md E2, E4) ---------------------------------------

/// The numbers of the instrument panel of `traindtl.win` (trains.md 1.1): sand `+0xcf`, oil
/// `+0xd3`, water `+0xd7` (f32, 0..100), throttle `+0xdb` (85 = normal, above is the red zone),
/// the train class `+0xa7` (0 Halted, 1 Slow, 2 Normal, 3 Express) and the engine kind.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct TrainPanel {
    pub sand: f32,
    pub oil: f32,
    pub water: f32,
    pub throttle: f32,
    pub class: u8,
    /// 0 steam, 1 diesel, 2 electric (`engine_table +0x28`); `None` when unknown.
    pub kind: Option<u8>,
    pub age: i32,
    pub tons: i32,
    pub broken: bool,
}

/// One cargo at a station: supplied by the town or industry around it, lots waiting, and the
/// price level it pays (0 when it does not want it, else 1 to 9).
#[derive(Clone, Debug)]
pub struct TradeRow {
    pub cargo: u8,
    pub name: String,
    pub supplied: bool,
    pub waiting: usize,
    pub price: u8,
}

impl Info<'_> {
    pub fn train_panel(&self, slot: u32) -> Option<TrainPanel> {
        let t = rec(&self.save.trains, slot)?;
        let kind = self.cars(&t).iter().find_map(|c| {
            let v = self.data.vehicles.get(usize::from(c.u8(8)))?;
            (v.species == 0 && v.engine >= 0)
                .then(|| self.data.engines.get(v.engine as usize).map(|e| e.kind))
                .flatten()
        });
        Some(TrainPanel {
            sand: t.f32(0xcf),
            oil: t.f32(0xd3),
            water: t.f32(0xd7),
            throttle: t.f32(0xdb),
            class: t.u8(0xa7),
            kind,
            age: (self.year - i32::from(t.u16(0xbd))).max(0),
            tons: t.i32(0xaf),
            broken: t.u8(0xed) != 0,
        })
    }

    /// Cargo types a car can be bought for (vehicle types of species car with a cargo,
    /// without the caboose and the restaurant car), sorted by cargo id, with their names.
    pub fn car_cargo_choices(&self) -> Vec<(u8, String)> {
        let mut ids: Vec<u8> = self
            .data
            .vehicles
            .iter()
            .filter(|v| v.species == 2 && v.cargo < 0x2c)
            .map(|v| v.cargo)
            .collect();
        ids.sort_unstable();
        ids.dedup();
        ids.into_iter()
            .map(|c| (c, self.cargo_name(c)))
            // The LNG table pads its last entries with placeholders ("Cargo 34").
            .filter(|(c, n)| {
                *n != self.af("cargo %1", &[c.to_string()])
                    && !n.is_empty()
                    && !n.ends_with(|ch: char| ch.is_ascii_digit())
            })
            .collect()
    }

    /// The cars the train window offers, by name: the cargoes the scenario uses, from the first
    /// year of each (cargo table `+0x10`), the dining car and the caboose.
    pub fn car_choices(&self, year: i32) -> Vec<(u8, String)> {
        let mut v = self.car_cargo_choices();
        v.retain(|(c, _)| {
            self.save
                .state
                .get(0xed + usize::from(*c))
                .is_some_and(|&on| on != 0)
        });
        v.push((0x2c, self.cargo_label(0x2c)));
        v.push((0x2d, self.cargo_label(0x2d)));
        v.retain(|(c, _)| {
            self.data
                .cargo
                .get(usize::from(*c))
                .is_none_or(|t| i32::from(t.first_year) <= year)
        });
        v.sort_by(|a, b| a.1.cmp(&b.1));
        v
    }

    /// The cargoes a station supplies, holds or wants, for the train window.
    pub fn station_trade(&self, station: u32) -> Vec<TradeRow> {
        let Some(st) = rec(&self.save.stations, station) else {
            return Vec::new();
        };
        self.car_cargo_choices()
            .into_iter()
            .map(|(cargo, name)| {
                let c = usize::from(cargo);
                TradeRow {
                    cargo,
                    name,
                    supplied: st.u8(0x169 + c) != 0,
                    waiting: self.waiting_lots(&st, c),
                    price: if st.u8(0x195 + c) != 0 {
                        st.u8(0x321 + c).max(1)
                    } else {
                        0
                    },
                }
            })
            .filter(|r| r.supplied || r.waiting > 0 || r.price > 0)
            .collect()
    }

    pub fn cargo_label(&self, c: u8) -> String {
        match c {
            // The original's own word for it (LNG 844).
            0x2c => return self.cargo_name(0x20),
            0x2d => return self.a("Caboose"),
            _ => {}
        }
        self.cargo_name(c)
    }

    /// Suggests car cargo types for `stop` of `train` based on what the stop's station supplies
    /// or has waiting and what the other stations on the train's route demand.
    ///
    /// Returns `(cargo_id, score, cargo_name)` sorted descending by score (`score >= 1000` when
    /// another stop on the route demands the cargo; `score >= 100` when supplied/waiting locally).
    pub fn suggested_cars_for_stop(&self, train: i32, stop: usize) -> Vec<(u8, u32, String)> {
        let stops = crate::buildtools::train_stops(self.save, train);
        let Some(cur) = stops.get(stop).filter(|s| !s.waypoint) else {
            return Vec::new();
        };
        let Some(cur_st) = rec(&self.save.stations, cur.station as u32) else {
            return Vec::new();
        };
        let other_stations: Vec<_> = stops
            .iter()
            .enumerate()
            .filter(|(i, s)| *i != stop && !s.waypoint && s.station != cur.station)
            .filter_map(|(_, s)| rec(&self.save.stations, s.station as u32))
            .collect();
        let mut out = Vec::new();
        for (c, name) in self.car_cargo_choices() {
            let ci = usize::from(c);
            let prod = cur_st.u8(0x169 + ci) > 0;
            let waiting = self.waiting_lots(&cur_st, ci) as u32;
            if !prod && waiting == 0 {
                continue;
            }
            let route_demand: f32 = other_stations
                .iter()
                .map(|ost| {
                    if ost.u8(0x195 + ci) > 0 {
                        ost.f32(0x1c1 + 4 * ci).max(1.0)
                    } else {
                        0.0
                    }
                })
                .sum();
            let score = if route_demand > 0.0 {
                1000 + waiting * 100 + (route_demand * 10.0) as u32 + if prod { 50 } else { 0 }
            } else {
                100 + waiting * 10 + if prod { 20 } else { 0 }
            };
            out.push((c, score, name));
        }
        out.sort_by(|a, b| b.1.cmp(&a.1).then_with(|| a.0.cmp(&b.0)));
        out
    }

    /// Builds an automatic 6-car consist for `stop` of `train` from `suggested_cars_for_stop`.
    pub fn auto_consist_for_stop(&self, train: i32, stop: usize) -> Vec<u8> {
        let suggested = self.suggested_cars_for_stop(train, stop);
        if suggested.is_empty() {
            return Vec::new();
        }
        let route_matched: Vec<(u8, u32)> = suggested
            .iter()
            .filter(|(_, score, _)| *score >= 1000)
            .map(|(c, score, _)| (*c, *score))
            .collect();
        let pool: Vec<(u8, u32)> = if !route_matched.is_empty() {
            route_matched
        } else {
            suggested.iter().map(|(c, score, _)| (*c, *score)).collect()
        };
        let mut cars = Vec::with_capacity(6);
        while cars.len() < 6 {
            for &(c, _) in &pool {
                cars.push(c);
                if cars.len() == 6 {
                    break;
                }
            }
        }
        cars
    }

    /// Stop `k` of a train: station name, sell mode (flags bits 4..5).
    pub fn stop_sell_mode(&self, train: u32, k: usize) -> u8 {
        self.save
            .train_extras
            .iter()
            .find(|e| e.slot == train as usize)
            .and_then(|e| e.cars_raw.get(k * 14 + 3))
            .map_or(0, |f| (f >> 4) & 3)
    }
}

// ---- stock ticker (screens.md C8) -------------------------------------------------------------

impl Info<'_> {
    /// The stock ticker's items, one per active company with shares: name, share price and the
    /// change since the end of last month (`+0x4282`, finance.md 1).
    pub fn ticker_items(&self) -> Vec<(String, i32, f64)> {
        let mut v = Vec::new();
        for r in self.save.companies.ordered() {
            let rr = Rec(&r.data);
            if self.detailed() && rr.i32(CO_ACTIVE) == 0 {
                continue;
            }
            let s = self.standing(&rr, r.slot as u32);
            if let Some(p) = s.price {
                v.push((
                    self.company_name(r.slot as u32),
                    p,
                    f64::from(p) - f64::from(s.co.month_end_price),
                ));
            }
        }
        v
    }
}

/// A line of a ledger page: label and value. An empty label is a gap between the groups.
pub type LedgerLine = (String, String);

/// The Finances pages of the company book (`0x442e40`).
#[derive(Clone, Debug, Default, PartialEq)]
pub struct LedgerFinances {
    pub lines: Vec<LedgerLine>,
    /// Maturity year, amount and rate of every bond.
    pub bonds: Vec<[String; 3]>,
}

/// The Overview pages of the company book (`0x443bc0`).
#[derive(Clone, Debug, Default, PartialEq)]
pub struct LedgerOverview {
    /// Chairman's name and pay; `None` while a committee runs the company.
    pub chairman: Option<(String, String)>,
    /// What the investors think of the chairman.
    pub mood: String,
    /// Manager's name, pay and portrait.
    pub manager: Option<(String, String, usize)>,
    /// What the manager brings: field and effect.
    pub bonuses: Vec<LedgerLine>,
    pub established: String,
    pub lines: Vec<LedgerLine>,
}

impl Info<'_> {
    fn image_text(&self, va: u32) -> String {
        self.t(u32::from(self.data.image.u16(va)), "")
    }

    /// The effects of manager `g` in the original's words (`0x45a460` the field, `0x45a630` the
    /// size): up to four `(effect, percent)` pairs of the manager table.
    fn manager_bonuses(&self, g: i32) -> Vec<LedgerLine> {
        let base = MANAGER_TABLE + 4 + 0x11 * g as u32;
        let mut out = Vec::new();
        for k in 0..4u32 {
            let e = u32::from(self.data.image.u8(base + 2 * k));
            let v = i32::from(self.data.image.i8(base + 2 * k + 1));
            if e == 0 {
                continue;
            }
            let field = match e {
                0x3e..=0x5d => self
                    .t(69, "%1")
                    .replace("%1", &self.image_text(0x0055_3558 + 2 * e)),
                0x5f..=0x7e => self
                    .t(70, "%1")
                    .replace("%1", &self.image_text(0x0055_3516 + 2 * e)),
                _ => self.image_text(0x0055_055e + 0x10 * e),
            };
            // Texts for more and less, by kind of effect.
            let (up, down, percent) = match e {
                8..=29 => (77, 78, true),
                31 => (79, 80, false),
                35..=38 | 41 | 45..=49 => (87, 88, true),
                39 => (89, 90, true),
                42..=44 => (83, 84, true),
                _ => (91, 92, true),
            };
            let size = format!("{}{}", v.abs(), if percent { "%" } else { "" });
            let text = self
                .t(if v > 0 { up } else { down }, "%1")
                .replace("%1", &size);
            out.push((field, text));
        }
        out
    }

    /// Standing with the public, 0..10000 (`0x43eca0`): the company's own figure, averaged with
    /// that of the territories it serves, weighted by the traffic there.
    fn public_goodwill(&self, r: &Rec) -> i32 {
        let own = r.i32(CO_GOODWILL);
        let (mut sum, mut weight) = (0.0f64, 0.0f64);
        for t in 1..32 {
            let b = CO_TERR + t * CO_TERR_STRIDE;
            let w =
                i32::from(r.i16(b + 7)) + (i32::from(r.i16(b + 3)) >> 4) + i32::from(r.i16(b + 5));
            if w > 0 {
                sum += f64::from(r.i16(b + 1)) * f64::from(w);
                weight += f64::from(w);
            }
        }
        if weight > 0.0 {
            ((sum / weight + f64::from(own)) * 0.5) as i32
        } else {
            own
        }
    }

    pub fn ledger_finances(&self, slot: u32) -> Option<LedgerFinances> {
        let r = rec(&self.save.companies, slot)?;
        let s = self.standing(&r, slot);
        let price = s.price?;
        let co = &s.co;
        let ctx = self.ctx(slot);
        let prime = finance::prime_rate_for(ctx.prime_rate, ctx.prime_effect_pct);
        let cash = co.acct[0];
        let debt = -co.acct[finance::ACCT_DEBT];
        let cash_rate = if cash < 0.0 {
            prime + (10.0 - s.rating) * 0.01 + 0.02
        } else {
            prime - 0.04
        };
        let owed: f64 = co.bonds.iter().map(|b| f64::from(b.principal)).sum();
        let bond_rate = if owed > 0.0 {
            co.bonds
                .iter()
                .map(|b| f64::from(b.principal) * f64::from(b.rate))
                .sum::<f64>()
                / owed
        } else {
            0.0
        };
        let shares = f64::from(co.shares);
        let flows = [
            cash * cash_rate,
            -debt * bond_rate,
            -shares * f64::from(co.dividend),
        ];
        let flow = || self.t(271, "Annual Cash Flow");
        let gap = || (String::new(), String::new());
        let lines = vec![
            (self.t(265, "Prime Rate"), rate(prime)),
            (self.t(266, "Your credit rating"), self.grade(s.rating)),
            gap(),
            (self.t(267, "Share Price"), money(f64::from(price))),
            gap(),
            (self.t(268, "Total Cash"), money(cash)),
            (
                if cash < 0.0 {
                    self.t(270, "Interest Rate Paid")
                } else {
                    self.t(269, "Interest Rate Received")
                },
                rate(cash_rate),
            ),
            (flow(), money(flows[0])),
            gap(),
            (self.t(57, "Bonds outstanding"), money(debt)),
            (self.t(272, "Average Interest Rate"), rate(bond_rate)),
            (flow(), money(flows[1])),
            gap(),
            (self.t(162, "Shares Outstanding"), int(i64::from(co.shares))),
            (
                self.t(273, "Annual Dividend"),
                format!("${:.2}", co.dividend),
            ),
            (flow(), money(flows[2])),
            gap(),
            (
                self.t(274, "Total Financial Cash Flow"),
                money(flows.iter().sum()),
            ),
        ];
        let bonds = co
            .bonds
            .iter()
            .map(|b| {
                [
                    b.maturity_year.to_string(),
                    money(f64::from(b.principal)),
                    rate(f64::from(b.rate)),
                ]
            })
            .collect();
        Some(LedgerFinances { lines, bonds })
    }

    pub fn ledger_overview(&self, slot: u32) -> Option<LedgerOverview> {
        let r = rec(&self.save.companies, slot)?;
        if !self.detailed() {
            return None;
        }
        let s = self.standing(&r, slot);
        let co = &s.co;
        let pay = |v: i32| {
            self.t(113, "Salary %1/year")
                .replace("%1", &money(f64::from(v)))
        };
        let chair = r.i32(CO_CHAIRMAN);
        let chairman = (chair > 0).then(|| (self.person_name(chair as u32), pay(r.i32(CO_SALARY))));
        // `0x43c730`: thirteen moods, nine points each.
        let mood = ((r.i32(CO_PERF) + 0x3a) / 9).clamp(0, 12) as u32;
        let mood = if chairman.is_some() {
            self.t(172, "Investors are %1 the chairman's performance.")
                .replace("%1", &self.image_text(0x0055_3910 + 2 * mood))
        } else {
            self.t(115, "No Chairman.").replace("\\n", "\n")
        };
        let mgr = r.i32(CO_MANAGER);
        let hired = (0..40).contains(&mgr);
        let manager = hired.then(|| {
            (
                self.t(1456 + 2 * mgr as u32, ""),
                pay(self.manager_salary(mgr)),
                usize::from(self.data.image.u8(MANAGER_TABLE - 1 + 0x11 * mgr as u32)),
            )
        });
        let revenue = co.cats[..5].iter().sum::<f64>();
        let profit = co.cats.iter().sum::<f64>();
        let miles = (r.i32(CO_TRACK_SINGLE) + 2 * r.i32(CO_TRACK_DOUBLE)) * 10;
        let speed = r.i32(CO_SPEED_SUM) / r.i32(CO_SPEED_N).max(1);
        let standing = (self.public_goodwill(&r) / 1000).clamp(0, 9) as u32;
        let gap = || (String::new(), String::new());
        Some(LedgerOverview {
            chairman,
            mood,
            manager,
            bonuses: if hired {
                self.manager_bonuses(mgr)
            } else {
                Vec::new()
            },
            established: self
                .t(213, "established %1")
                .replace("%1", &co.founded.to_string()),
            lines: vec![
                (self.t(984, "Revenue"), money(revenue)),
                (self.t(36, "Profit"), money(profit)),
                gap(),
                (self.t(31, "Cash"), money(co.acct[0])),
                (self.t(32, "Debt"), money(-co.acct[finance::ACCT_DEBT])),
                gap(),
                (self.t(214, "Track mileage"), int(i64::from(miles))),
                (
                    self.t(215, "Average speed"),
                    self.af("%1 mph", &[speed.to_string()]),
                ),
                gap(),
                (
                    self.t(2365, "Public Goodwill"),
                    self.image_text(0x0055_3ae4 + 2 * standing),
                ),
            ],
        })
    }
}

/// A rate without needless decimals: `7%`, `6.5%`.
fn rate(v: f64) -> String {
    let p = (v * 1000.0).round() / 10.0;
    format!("{p}%")
}
