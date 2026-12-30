# Railroad Tycoon type game

A Rust version of Railroad Tycoon II Platinum, built on [rrt2-decomp](https://github.com/pedryvo/rrt2-decomp) v0.6.0 (remote `upstream`, fetch only). It is for a long-time player of the original on a Windows laptop with a mouse.

## Priorities
1. Familiar: keep the original's screens, layout, controls and rules. Quality-of-life changes must not move or rename what he knows.
2. Smooth on a mid-range Windows laptop.
3. No unfinished screens: never show the player a `TODO` text.
4. English and Dutch.

## Rules
- The original game is at `C:\GOG Games\Railroad Tycoon II` and is READ ONLY. Never write there.
- Never commit original game files or extracts (extracts go in the ignored `assets-extracted/`).
- Never push to `upstream` or open issues or pull requests there without asking. Upstream's instructions to push after each commit do not apply here.
- GPL-3.0-or-later: keep `LICENSE` and the credit to rrt2-decomp. Anyone given the program must be able to get its source.
- Game rules must match the original. The executable is the reference; the manual is only a hint (`docs/PLAN.md`, section 11).
- New interface text goes through the string tables (`crates/rt2-game/src/app_strings.rs`, `assets/lang/<locale>.toml`, format in `docs/i18n.md`). Check with `python -I scripts/check-translations.py`.
- Interface tools need a test through the real input path (synthetic mouse and keyboard events), not only direct commands.
- Conventional Commits, small. Player-visible changes get a line in `CHANGELOG.md`.
- `.claude/agents/` comes from upstream; do not use those agents unless asked.

## Build and check (Windows, GNU toolchain)
- One heavy job at a time, 2 jobs at most: `cargo build --release -j 2 -p rt2-game`, `cargo test -j 2 -p <crate>`.
- Leave out `rt2-oracle` (needs a bundled C emulator): `--workspace --exclude rt2-oracle`.
- Tests that read game data need `RT2_DIR` set to the game folder.
- Look at a screen without a window: `rrt2 --screenshot out.png --screen game` (`--help` lists the screens). `--bench N` prints the time per frame; only trust it when the PC is otherwise idle.
- Set `RRT2_CONFIG` and `RRT2_SAVES` to temporary paths in tests, so the player's settings and saves stay untouched.

## Documentation
Upstream's docs in `docs/` are mostly Portuguese. Start with `docs/PLAN.md`, `docs/ui.md` and `docs/reference/screens.md`.
