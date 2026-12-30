//! The New Scenario dialogs (`setup.win`): the Game Setup plate, the Map plate and the Options
//! plate, 514x441 each, with the horses, arrows, buttons and player signs of `setupb.imb`.

use rt2_render::assets::{GameAssets, RgbaImage};
use rt2_render::atlas::scale2x;
use rt2_ui::{SkinBuilder, SpriteId};

use super::buywin::blend;
use super::{to_skin_image, ui_record_pub};

/// Size of a plate.
pub const PLATE: (f32, f32) = (514.0, 441.0);
/// Where `setup.win` puts the Game Setup plate; the rectangles below are relative to it.
const AT: (i32, i32) = (499, 297);

type Pair = (SpriteId, SpriteId);

#[derive(Clone, Debug)]
pub struct SetupArt {
    /// Game Setup: the plate, and the frames that go over its lists and horses.
    pub setup: SpriteId,
    pub setup_top: SpriteId,
    pub map: SpriteId,
    pub map_top: SpriteId,
    pub options: SpriteId,
    /// The large button (106x43) and the one of Map and Options (80x38), up and down.
    pub button: Pair,
    pub small: Pair,
    pub arrow_up: Pair,
    pub arrow_down: Pair,
    pub horses: [SpriteId; 5],
    pub horse_frame: SpriteId,
    pub computer: SpriteId,
    pub human: SpriteId,
    pub check: Pair,
    pub radio: Pair,
    /// Slider: left (up, down), right (up, down), bar, thumb.
    pub slider: [SpriteId; 6],
}

fn plate() -> RgbaImage {
    let (w, h) = (PLATE.0 as usize, PLATE.1 as usize);
    RgbaImage {
        width: w,
        height: h,
        rgba: vec![0; w * h * 4],
        x: 0,
        y: 0,
    }
}

/// Tiles the leather over `[x, y, w, h]` of the window.
fn leather(canvas: &mut RgbaImage, tile: &RgbaImage, [x, y, w, h]: [i32; 4]) {
    for cy in y - AT.1..y - AT.1 + h {
        for cx in x - AT.0..x - AT.0 + w {
            let d = (cy as usize * canvas.width + cx as usize) * 4;
            let (tx, ty) = (cx as usize % tile.width, cy as usize % tile.height);
            let s = (ty * tile.width + tx) * 4;
            canvas.rgba[d..d + 4].copy_from_slice(&tile.rgba[s..s + 4]);
        }
    }
}

pub(crate) fn load(assets: &GameAssets, b: &mut SkinBuilder) -> Option<SetupArt> {
    let plates = |i: usize| ui_record_pub(assets, "setupp.imb", i);
    let tile = ui_record_pub(assets, "filltext.imb", 2)?;

    let mut setup = plate();
    blend(&mut setup, &plates(7)?, 0, 0);
    blend(&mut setup, &plates(15)?, 0, 0);
    leather(&mut setup, &tile, [660, 333, 313, 33]);
    leather(&mut setup, &tile, [566, 513, 33, 31]);
    leather(&mut setup, &tile, [660, 464, 316, 128]);
    let mut setup_top = plate();
    blend(&mut setup_top, &plates(8)?, 0, 0);
    blend(&mut setup_top, &plates(16)?, 0, 0);
    blend(&mut setup_top, &plates(19)?, -AT.0, -AT.1);

    let mut map = plate();
    blend(&mut map, &plates(5)?, 0, 0);
    leather(&mut map, &tile, [564, 327, 413, 114]);
    leather(&mut map, &tile, [564, 463, 264, 155]);
    leather(&mut map, &tile, [891, 593, 47, 25]);
    let mut map_top = plate();
    blend(&mut map_top, &plates(6)?, 0, 0);

    let mut options = plate();
    blend(&mut options, &plates(14)?, 0, 0);

    let mut one = |img: &RgbaImage| b.add(to_skin_image(img, 1));
    let [setup, setup_top, map, map_top, options] =
        [&setup, &setup_top, &map, &map_top, &options].map(&mut one);
    let mut piece = |bank: &str, i: usize| {
        let img = ui_record_pub(assets, bank, i)?;
        Some(b.add(to_skin_image(&scale2x(&img), 2)))
    };
    let mut but = |i: usize| piece("setupb.imb", i);
    Some(SetupArt {
        setup,
        setup_top,
        map,
        map_top,
        options,
        button: (but(0)?, but(1)?),
        small: (but(2)?, but(3)?),
        arrow_up: (but(4)?, but(5)?),
        arrow_down: (but(6)?, but(7)?),
        horses: [but(8)?, but(9)?, but(10)?, but(11)?, but(12)?],
        horse_frame: but(13)?,
        computer: but(14)?,
        human: but(15)?,
        check: (but(18)?, but(19)?),
        radio: (but(20)?, but(21)?),
        slider: {
            let mut s = |i: usize| piece("setupl5.imb", i);
            [s(0)?, s(1)?, s(2)?, s(3)?, s(4)?, s(5)?]
        },
    })
}
