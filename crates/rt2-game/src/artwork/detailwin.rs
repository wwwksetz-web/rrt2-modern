//! Original window artwork for detail dialogs (`statndtl.win`, `odbottom.imb`, etc.).

use rt2_render::assets::{GameAssets, RgbaImage};
use rt2_render::atlas::scale2x;
use rt2_ui::{SkinBuilder, SpriteId};

use super::buywin::Placed;
use super::{to_skin_image, ui_record_pub};

/// Art for the station detail window (`statndtl.win`) and its shared `odbottom.imb` bar.
#[derive(Clone, Debug, Default)]
pub struct DetailArt {
    /// `statndtl.imb` rec 0: lower console frame (`0, 0`).
    pub statndtl_frame: Option<Placed>,
    /// `statndtl.imb` rec 1, 2: Buy buildings button (up, down) at `(929, 509, 82, 46)`.
    pub statndtl_buy: Option<(SpriteId, SpriteId)>,
    /// `odbottom.imb` rec 0: bottom toolbar background at `(0, 728)`.
    pub odbottom_bg: Option<Placed>,
    /// `odbottom.imb` rec 11: 4-tab strip with Stations active at `(0, 729)`.
    pub odbottom_tabs: Option<Placed>,
    /// `odbottom.imb` rec 12: 4-tab strip with Trains active at `(0, 729)`.
    pub odbottom_tabs_trains: Option<Placed>,
    /// `odbottom.imb` rec 5, 6: previous item button `<` at `(845, 735, 32, 29)`.
    pub odbottom_prev: Option<(SpriteId, SpriteId)>,
    /// `odbottom.imb` rec 7, 8: next item button `>` at `(880, 735, 32, 29)`.
    pub odbottom_next: Option<(SpriteId, SpriteId)>,
    /// `odbottom.imb` rec 1, 2 (cropped to `40x31`): list button at `(916, 735, 40, 31)`.
    pub odbottom_list: Option<(SpriteId, SpriteId)>,
    /// `odbottom.imb` rec 9, 10: OK button at `(962, 734, 60, 32)`.
    pub odbottom_ok: Option<(SpriteId, SpriteId)>,
    /// `bpovervw.win` control 2000: game-mode Map Overview 458x166 background.
    pub bpovervw_bg: Option<SpriteId>,
    /// `bpovervw.win` control 3603: All button (up, down) at `(256, 138, 60, 21)`.
    pub bpovervw_all: Option<(SpriteId, SpriteId)>,
    /// `bpovervw.win` control 3604: Clear button (up, down) at `(323, 138, 60, 21)`.
    pub bpovervw_clear: Option<(SpriteId, SpriteId)>,
    /// `traindtl.win` art and exact control rectangles.
    pub traindtl: Option<TrainDtlArt>,
}

/// Size of the picture of the route map in the train window (twice the 509x499 panel).
pub const ROUTE_MAP: (u32, u32) = (1018, 998);

/// Art of the train window (`traindtl.win`, 1024x768): one dashboard per kind of engine (steam,
/// diesel, electric), the instruments in all their positions and the pieces of the stop list.
#[derive(Clone, Debug)]
pub struct TrainDtlArt {
    /// `td_steam`, `td_diese`, `td_elect` over dark leather (`filltext.imb` 0), 1024x768.
    pub frames: [Option<SpriteId>; 3],
    /// Oil, sand and throttle for each kind; water only for steam (`tds_*`, `tdd_*`, `tde_*`).
    pub oil: [Vec<Placed>; 3],
    pub sand: [Vec<Placed>; 3],
    pub throttle: [Vec<Placed>; 3],
    pub water: Vec<Placed>,
    /// `traindtl.imb` 0: the brackets of the three oval buttons and the line under the consist.
    pub brackets: Option<Placed>,
    /// `trndbut.imb` 0..=5: Clear, OK, Cancel; 10, 11: the small plate (up, down).
    pub ovals: [Option<(SpriteId, SpriteId)>; 3],
    pub plate: Option<(SpriteId, SpriteId)>,
    /// `trndbut.imb` 6, 7: radio button off and on; 8, 9: the lever at the map and the car list.
    pub radio: Option<(SpriteId, SpriteId)>,
    pub lever: [Option<Placed>; 2],
    /// `trndlb.imb`: up, up pressed, down, down pressed, track, thumb.
    pub scroll: Option<[Placed; 6]>,
    /// `tdmisc.imb` 2, 3: the arrow of the next station and of the others; 6..=8: the stoplight
    /// at green, yellow and red; 5: the line under a row with the box of its Delete button.
    pub arrows: [Option<Placed>; 2],
    pub lights: [Option<Placed>; 3],
    pub row_line: Option<Placed>,
    /// Reserved for the route map, painted at run time.
    pub map: SpriteId,
}

fn crop_if_needed(img: RgbaImage, max_w: Option<usize>, max_h: Option<usize>) -> RgbaImage {
    let w = max_w.map_or(img.width, |m| img.width.min(m));
    let h = max_h.map_or(img.height, |m| img.height.min(m));
    if w == img.width && h == img.height {
        return img;
    }
    let mut rgba = Vec::with_capacity(w * h * 4);
    for row in 0..h {
        let start = row * img.width * 4;
        let end = start + w * 4;
        rgba.extend_from_slice(&img.rgba[start..end]);
    }
    RgbaImage {
        width: w,
        height: h,
        rgba,
        x: img.x,
        y: img.y,
    }
}

fn add2x(
    assets: &GameAssets,
    bank: &str,
    rec: usize,
    max_w: Option<usize>,
    max_h: Option<usize>,
    b: &mut SkinBuilder,
) -> Option<(SpriteId, RgbaImage)> {
    let img = crop_if_needed(ui_record_pub(assets, bank, rec)?, max_w, max_h);
    let id = b.add(to_skin_image(&scale2x(&img), 2));
    Some((id, img))
}

pub(super) fn placed(
    assets: &GameAssets,
    bank: &str,
    rec: usize,
    ox: i32,
    oy: i32,
    b: &mut SkinBuilder,
) -> Option<Placed> {
    let (sprite, img) = add2x(assets, bank, rec, None, None, b)?;
    Some(Placed {
        sprite,
        x: ox + img.x,
        y: oy + img.y,
        w: img.width as f32,
        h: img.height as f32,
    })
}

pub(super) fn pair(
    assets: &GameAssets,
    bank: &str,
    up: usize,
    down: usize,
    max_w: Option<usize>,
    max_h: Option<usize>,
    b: &mut SkinBuilder,
) -> Option<(SpriteId, SpriteId)> {
    let (u, _) = add2x(assets, bank, up, max_w, max_h, b)?;
    let (d, _) = add2x(assets, bank, down, max_w, max_h, b)?;
    Some((u, d))
}

fn win_btn(
    assets: &GameAssets,
    win: &str,
    id: u16,
    b: &mut SkinBuilder,
) -> Option<(SpriteId, SpriteId)> {
    let w = rt2_formats::ui::Window::parse(assets.blob(win)?).ok()?;
    let c = w.controls.iter().find(|c| c.id == id)?;
    let up = usize::from(c.tail_u16(0)?);
    let down = usize::from(c.tail_u16(2).unwrap_or(up as u16));
    pair(assets, &c.bank, up, down, None, None, b)
}

fn win_img(assets: &GameAssets, win: &str, id: u16, b: &mut SkinBuilder) -> Option<SpriteId> {
    let w = rt2_formats::ui::Window::parse(assets.blob(win)?).ok()?;
    let c = w.controls.iter().find(|c| c.id == id)?;
    let rec = usize::from(c.image_record()?);
    add2x(assets, &c.bank, rec, None, None, b).map(|(id, _)| id)
}

pub(super) fn blend(dst: &mut RgbaImage, src: &RgbaImage, dx: i32, dy: i32) {
    for sy in 0..src.height {
        let ty = dy + src.y + sy as i32;
        if ty < 0 || ty >= dst.height as i32 {
            continue;
        }
        for sx in 0..src.width {
            let tx = dx + src.x + sx as i32;
            if tx < 0 || tx >= dst.width as i32 {
                continue;
            }
            let si = (sy * src.width + sx) * 4;
            if src.rgba[si + 3] == 0 {
                continue;
            }
            let di = (ty as usize * dst.width + tx as usize) * 4;
            dst.rgba[di..di + 4].copy_from_slice(&src.rgba[si..si + 4]);
        }
    }
}

/// Every picture of a bank with its place.
fn all_placed(assets: &GameAssets, bank: &str, b: &mut SkinBuilder) -> Vec<Placed> {
    (0..64)
        .map_while(|r| placed(assets, bank, r, 0, 0, b))
        .collect()
}

/// The leather behind the lists, darkened so that light text reads well on it.
fn leather(canvas: &mut RgbaImage, tile: &RgbaImage) {
    for (i, p) in canvas.rgba.as_chunks_mut::<4>().0.iter_mut().enumerate() {
        let (x, y) = (i % canvas.width, i / canvas.width);
        let t = ((y % tile.height) * tile.width + x % tile.width) * 4;
        for c in 0..3 {
            p[c] = (u32::from(tile.rgba[t + c]) * 55 / 100) as u8;
        }
        p[3] = 255;
    }
}

fn load_traindtl(assets: &GameAssets, b: &mut SkinBuilder) -> Option<TrainDtlArt> {
    let tile = ui_record_pub(assets, "filltext.imb", 0)?;
    let mut frames = [None; 3];
    for (kind, bank) in ["td_steam.imb", "td_diese.imb", "td_elect.imb"]
        .into_iter()
        .enumerate()
    {
        let Some(frame) = ui_record_pub(assets, bank, 0) else {
            continue;
        };
        let mut canvas = RgbaImage {
            width: 1024,
            height: 768,
            rgba: vec![0; 1024 * 768 * 4],
            x: 0,
            y: 0,
        };
        leather(&mut canvas, &tile);
        if let Some(mut plate) = ui_record_pub(assets, bank, 2) {
            for c in &mut plate
                .rgba
                .as_chunks_mut::<4>()
                .0
                .iter_mut()
                .flat_map(|p| &mut p[..3])
            {
                *c = (u32::from(*c) * 80 / 100) as u8;
            }
            blend(&mut canvas, &plate, 0, 0);
        }
        blend(&mut canvas, &frame, 0, 0);
        frames[kind] = Some(b.add(to_skin_image(&scale2x(&canvas), 2)));
    }
    frames[0]?;
    let kinds = |b: &mut SkinBuilder, what: &str| {
        ["tds", "tdd", "tde"].map(|k| all_placed(assets, &format!("{k}_{what}.imb"), b))
    };
    let scroll: Vec<Placed> = all_placed(assets, "trndlb.imb", b);
    let btn = |b: &mut SkinBuilder, up| pair(assets, "trndbut.imb", up, up + 1, None, None, b);
    Some(TrainDtlArt {
        frames,
        oil: kinds(b, "oil"),
        sand: kinds(b, "sand"),
        throttle: kinds(b, "thro"),
        water: all_placed(assets, "tds_wate.imb", b),
        brackets: placed(assets, "traindtl.imb", 0, 0, 0, b),
        ovals: [btn(b, 0), btn(b, 2), btn(b, 4)],
        plate: btn(b, 10),
        radio: btn(b, 6),
        lever: [
            placed(assets, "trndbut.imb", 8, 664, 11, b),
            placed(assets, "trndbut.imb", 9, 664, 11, b),
        ],
        scroll: scroll.try_into().ok(),
        arrows: [
            placed(assets, "tdmisc.imb", 2, 0, 0, b),
            placed(assets, "tdmisc.imb", 3, 0, 0, b),
        ],
        lights: [6, 7, 8].map(|r| placed(assets, "tdmisc.imb", r, 0, 0, b)),
        row_line: add2x(assets, "tdmisc.imb", 5, Some(402), Some(32), b).map(|(sprite, img)| {
            Placed {
                sprite,
                x: img.x,
                y: img.y,
                w: img.width as f32,
                h: img.height as f32,
            }
        }),
        map: b.reserve(ROUTE_MAP.0, ROUTE_MAP.1),
    })
}

pub(crate) fn load(assets: &GameAssets, b: &mut SkinBuilder) -> DetailArt {
    DetailArt {
        statndtl_frame: placed(assets, "statndtl.imb", 0, 0, 0, b),
        statndtl_buy: pair(assets, "statndtl.imb", 1, 2, None, None, b),
        odbottom_bg: placed(assets, "odbottom.imb", 0, 0, 728, b),
        odbottom_tabs: placed(assets, "odbottom.imb", 11, 0, 729, b),
        odbottom_tabs_trains: placed(assets, "odbottom.imb", 12, 0, 729, b),
        odbottom_prev: pair(assets, "odbottom.imb", 5, 6, None, None, b),
        odbottom_next: pair(assets, "odbottom.imb", 7, 8, None, None, b),
        odbottom_list: pair(assets, "odbottom.imb", 1, 2, Some(40), Some(31), b),
        odbottom_ok: pair(assets, "odbottom.imb", 9, 10, None, None, b),
        bpovervw_bg: win_img(assets, "bpovervw.win", 2000, b),
        bpovervw_all: win_btn(assets, "bpovervw.win", 3603, b),
        bpovervw_clear: win_btn(assets, "bpovervw.win", 3604, b),
        traindtl: load_traindtl(assets, b),
    }
}
