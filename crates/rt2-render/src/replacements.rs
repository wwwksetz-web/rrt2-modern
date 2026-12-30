//! Optional static art. The original sprite remains available if a replacement
//! fails decoding, has no appropriate view or direction, or does not fit in the atlas.
use std::collections::HashMap;

use crate::assets::RgbaImage;
use crate::textures::{decode_png, decode_webp};

type Picture<'a> = (&'a str, &'a [u8], &'a str);
const ART: &[Picture<'static>] = include!(concat!(env!("OUT_DIR"), "/pictures.rs"));

pub struct Replacement {
    /// File name, the same for building types that share a picture.
    pub name: &'static str,
    pub image: RgbaImage,
    pub rect: Option<[f32; 4]>,
}

/// Decoded direction frames of one vehicle stem.
///
/// `frames[dir8]` indexes into `images` (multiple directions may share one image when a
/// symmetrical wagon reuses opposite directions in a strip); `None` falls back to the original.
pub struct VehicleSheet {
    pub images: Vec<Replacement>,
    pub frames: [Option<usize>; 8],
}

fn decode_image(data: &[u8]) -> Option<RgbaImage> {
    if data.starts_with(b"RIFF") {
        decode_webp(data)
    } else {
        decode_png(data)
    }
}

fn choose<'a>(art: &[Picture<'a>], stem: &str, rotation: u8) -> Vec<Picture<'a>> {
    let mut variants = std::collections::BTreeMap::new();
    for &(name, data, meta) in art {
        let mut parts = name.split('.');
        if !parts.next().unwrap_or_default().eq_ignore_ascii_case(stem) {
            continue;
        }
        let mut variant = 0u32;
        let mut view = None;
        let mut valid = true;
        for item in parts {
            if let Some(n) = item.strip_prefix('v').and_then(|v| v.parse().ok()) {
                variant = n;
            } else if let Some(n) = item.strip_prefix('r').and_then(|v| v.parse::<u8>().ok()) {
                view = Some(n);
            } else {
                valid = false;
            }
        }
        if !valid || view.is_some_and(|r| r != rotation) {
            continue;
        }
        if view.is_some() || !variants.contains_key(&variant) {
            variants.insert(variant, (name, data, meta));
        }
    }
    variants.into_values().collect()
}

fn parse(name: &'static str, data: &[u8], meta: &str) -> Option<Replacement> {
    let image = decode_image(data)?;
    // The station window (`sd*`) draws its scene straight to the screen at twice the size.
    let most = match name {
        "life" => 2688,
        "traffic" => 3744,
        _ if name.starts_with("sd") => 2048,
        _ => 1024,
    };
    if image.width > most || image.height > most {
        return None;
    }
    let rect = if meta.trim().is_empty() {
        // A station must keep its projected origin even if a sidecar is lost.
        if name.contains(".f") {
            return None;
        }
        None
    } else {
        let values = meta
            .split_whitespace()
            .map(str::parse::<f32>)
            .collect::<Result<Vec<_>, _>>()
            .ok()?;
        let [x, y, h] = values.as_slice() else {
            return None;
        };
        if !values.iter().all(|n| n.is_finite()) || *h <= 0.0 {
            return None;
        }
        let k = h / image.height as f32;
        Some([-x * k, -y * k, image.width as f32 * k, *h])
    };
    Some(Replacement { name, image, rect })
}

/// Building types that borrow the artwork of a close relative until they have their own.
const RELATIVES: [(&str, &str); 23] = [
    ("house", "housb"),
    ("housf", "housg"),
    ("housh", "housc"),
    ("th1ac", "th1ab"),
    ("th2ca", "th3ab"),
    ("th2cb", "th1ab"),
    ("th3ab", "th1ab"),
    ("th3ac", "th3ab"),
    ("th4ba", "th1ab"),
    ("th4bc", "th3ab"),
    ("com1a", "com2b"),
    ("com1b", "com2b"),
    ("com2c", "com1a"),
    ("com3a", "com1a"),
    ("com3b", "com2b"),
    ("com4a", "com1a"),
    ("com4c", "com1a"),
    ("ret1a", "ret1b"),
    ("ret2b", "ret3a"),
    ("ret2c", "ret3a"),
    ("ret3a", "ret1b"),
    ("ret3b", "ret3a"),
    ("ret4a", "ret1b"),
];

fn find<'a>(art: &[Picture<'a>], stem: &str, rotation: u8) -> Vec<Picture<'a>> {
    // One quarter turn of the map moves two steps around the station.
    if let [b's', b't', style, size @ b'1'..=b'3', orient @ b'0'..=b'7'] = *stem.as_bytes() {
        let style = match style.to_ascii_lowercase() {
            b'b' => 'v',
            c => char::from(c),
        };
        let facing = (orient - b'0' + 8 - 2 * (rotation % 4)) % 8;
        let name = format!("{style}{}.f{facing}", char::from(size));
        return art
            .iter()
            .copied()
            .find(|p| p.0 == name)
            .into_iter()
            .collect();
    }
    let mut stem = stem;
    loop {
        let found = choose(art, stem, rotation);
        let relative = RELATIVES.iter().find(|(s, _)| *s == stem);
        match relative {
            Some((_, next)) if found.is_empty() => stem = next,
            _ => return found,
        }
    }
}

/// The picture with exactly this name.
pub fn exact(name: &str) -> Option<Replacement> {
    ART.iter()
        .find(|p| p.0 == name)
        .and_then(|&(name, data, meta)| parse(name, data, meta))
}

/// A picture of the station window (`assets/art/scenes`) and its place in the 1024x569 scene
/// (`[x, y, w, h]`; none for a backdrop, which fills it).
pub fn scene(name: &str) -> Option<(RgbaImage, Option<[f32; 4]>)> {
    exact(name).map(|r| (r.image, r.rect))
}

pub fn load(stem: &str, rotation: u8) -> impl Iterator<Item = Replacement> {
    find(ART, stem, rotation)
        .into_iter()
        .filter_map(|(name, data, meta)| parse(name, data, meta))
}

fn parse_dir_suffix(part: &str) -> Option<usize> {
    let n: usize = part.strip_prefix('d')?.parse().ok()?;
    (n < 8).then_some(n)
}

fn crop(src: &RgbaImage, x: usize, y: usize, w: usize, h: usize) -> Option<RgbaImage> {
    if w == 0 || h == 0 || w > 1024 || h > 1024 || x + w > src.width || y + h > src.height {
        return None;
    }
    let mut rgba = Vec::with_capacity(w * h * 4);
    for row in 0..h {
        let start = ((y + row) * src.width + x) * 4;
        rgba.extend_from_slice(&src.rgba[start..start + w * 4]);
    }
    Some(RgbaImage {
        width: w,
        height: h,
        x: 0,
        y: 0,
        rgba,
    })
}

fn has_vehicle_in(art: &[Picture<'_>], stem: &str) -> bool {
    art.iter().any(|&(name, _, _)| {
        let mut parts = name.split('.');
        if !parts.next().unwrap_or_default().eq_ignore_ascii_case(stem) {
            return false;
        }
        match (parts.next(), parts.next()) {
            (Some("strip"), None) => true,
            (Some(d), None) => parse_dir_suffix(d).is_some(),
            _ => false,
        }
    })
}

fn load_vehicle_from(art: &[Picture<'_>], stem: &str) -> Option<VehicleSheet> {
    let mut images: Vec<Replacement> = Vec::new();
    let mut frames: [Option<usize>; 8] = [None; 8];

    // 1. Optional packed strip `<stem>.strip.{png,webp}` + `<stem>.strip.txt`:
    //    each line is `d<0..7> <x> <y> <w> <h> <anchor_x> <anchor_y> <native_h>`.
    if let Some(&(_, data, meta)) = art.iter().find(|&&(name, _, _)| {
        let mut parts = name.split('.');
        parts.next().unwrap_or_default().eq_ignore_ascii_case(stem)
            && parts.next() == Some("strip")
            && parts.next().is_none()
    }) && let Some(strip) = decode_image(data)
    {
        let mut dedup: HashMap<(usize, usize, usize, usize, u32, u32, u32), usize> = HashMap::new();
        for line in meta.lines() {
            let line = line.trim();
            if line.is_empty() || line.starts_with('#') {
                continue;
            }
            let toks: Vec<&str> = line.split_whitespace().collect();
            let [d_str, xs, ys, ws, hs, axs, ays, nhs] = toks.as_slice() else {
                continue;
            };
            let Some(dir) = parse_dir_suffix(d_str) else {
                continue;
            };
            let (Ok(x), Ok(y), Ok(w), Ok(h)) = (
                xs.parse::<usize>(),
                ys.parse::<usize>(),
                ws.parse::<usize>(),
                hs.parse::<usize>(),
            ) else {
                continue;
            };
            let (Ok(ax), Ok(ay), Ok(nh)) =
                (axs.parse::<f32>(), ays.parse::<f32>(), nhs.parse::<f32>())
            else {
                continue;
            };
            if !ax.is_finite() || !ay.is_finite() || !nh.is_finite() || nh <= 0.0 || h == 0 {
                continue;
            }
            let key = (x, y, w, h, ax.to_bits(), ay.to_bits(), nh.to_bits());
            let idx = if let Some(&existing) = dedup.get(&key) {
                existing
            } else {
                let Some(sub) = crop(&strip, x, y, w, h) else {
                    continue;
                };
                let k = nh / h as f32;
                let rect = Some([-ax * k, -ay * k, w as f32 * k, nh]);
                let i = images.len();
                images.push(Replacement {
                    name: "",
                    image: sub,
                    rect,
                });
                dedup.insert(key, i);
                i
            };
            frames[dir] = Some(idx);
        }
    }

    // 2. Individual `<stem>.d0.{png,webp}`..`<stem>.d7.{png,webp}` override any strip direction.
    for &(name, data, meta) in art {
        let mut parts = name.split('.');
        if !parts.next().unwrap_or_default().eq_ignore_ascii_case(stem) {
            continue;
        }
        let (Some(d_part), None) = (parts.next(), parts.next()) else {
            continue;
        };
        let Some(dir) = parse_dir_suffix(d_part) else {
            continue;
        };
        if let Some(rep) = parse("", data, meta) {
            let i = images.len();
            images.push(rep);
            frames[dir] = Some(i);
        }
    }

    frames
        .iter()
        .any(Option::is_some)
        .then_some(VehicleSheet { images, frames })
}

/// Fast check whether any embedded replacement art exists for `stem`.
pub fn has_vehicle(stem: &str) -> bool {
    has_vehicle_in(ART, stem)
}

/// Loads all available replacement directions (`dir8` = `0..8`) for a vehicle stem.
pub fn load_vehicle(stem: &str) -> Option<VehicleSheet> {
    load_vehicle_from(ART, stem)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn make_png(w: u32, h: u32, pixels: &[u8]) -> Vec<u8> {
        let mut data = Vec::new();
        let mut enc = png::Encoder::new(&mut data, w, h);
        enc.set_color(png::ColorType::Rgba);
        enc.set_depth(png::BitDepth::Eight);
        enc.write_header()
            .unwrap()
            .write_image_data(pixels)
            .unwrap();
        data
    }

    #[test]
    fn station_views_use_one_picture_per_facing() {
        for (index, style) in ['v', 'c', 'm', 't', 'v', 'k'].into_iter().enumerate() {
            for size in 0..3 {
                for orient in 0..8 {
                    let stem = crate::scene::station_bank_stem(size, orient, index).unwrap();
                    for (view, offset) in [0, 6, 4, 2].into_iter().enumerate() {
                        let found = find(ART, &stem, view as u8);
                        let expected = format!("{style}{}.f{}", size + 1, (orient + offset) % 8);
                        assert_eq!(found.len(), 1, "{stem} view {view}");
                        assert_eq!(found[0].0, expected);
                    }
                }
            }
        }
    }

    #[test]
    fn missing_station_view_keeps_classic_sprite() {
        let art: &[Picture] = &[("v2.f0", &[], "")];
        assert_eq!(find(art, "stB20", 0).len(), 1);
        assert!(find(art, "stV20", 1).is_empty());
        assert!(find(art, "stC20", 0).is_empty());
        assert!(find(art, "stV10", 0).is_empty());
    }

    #[test]
    fn exact_view_overrides_only_its_variant() {
        let art: &[Picture<'_>] = &[
            ("oak", &[], ""),
            ("oak.v1", &[], ""),
            ("oak.r2", &[], ""),
            ("oak.v1.r3", &[], ""),
            ("oak.d0", &[], ""),
            ("oak.strip", &[], ""),
        ];
        let names = |r| {
            choose(art, "Oak", r)
                .into_iter()
                .map(|a| a.0)
                .collect::<Vec<_>>()
        };
        assert_eq!(names(2), ["oak.r2", "oak.v1"]);
        assert_eq!(names(3), ["oak", "oak.v1.r3"]);
    }

    #[test]
    fn a_type_without_artwork_borrows_from_a_relative() {
        let art: &[Picture<'_>] = &[("th1ab.r0", &[], ""), ("housb", &[], "")];
        assert_eq!(find(art, "th4bc", 0)[0].0, "th1ab.r0");
        assert_eq!(find(art, "house", 3)[0].0, "housb");
        assert!(find(art, "textl", 0).is_empty());
        for (stem, _) in RELATIVES {
            find(&[], stem, 0); // ends, so there are no circles
        }
    }

    #[test]
    fn every_packaged_picture_can_be_drawn() {
        for &(name, data, meta) in ART {
            if name.starts_with("sdmbkg") {
                // The landscapes of the station window fill it.
                let (image, rect) = scene(name).unwrap_or_else(|| panic!("{name}"));
                assert_eq!((image.width, image.height), (2048, 1138), "{name}");
                assert!(rect.is_none(), "{name}");
            } else if name.starts_with("sdbuy") {
                let (image, _) = scene(name).unwrap_or_else(|| panic!("{name}"));
                assert_eq!((image.width, image.height), (436, 268), "{name}");
            } else if name.starts_with("sdadd") {
                // The station cards: whole pictures as well.
                let (image, _) = scene(name).unwrap_or_else(|| panic!("{name}"));
                assert_eq!((image.width, image.height), (340, 288), "{name}");
            } else if name == "life" {
                let (image, _) = scene(name).unwrap();
                assert_eq!((image.width, image.height), (1536, 2688));
            } else if name == "traffic" {
                let (image, _) = scene(name).unwrap();
                let size = (image.width as f32, image.height as f32);
                assert_eq!(size, crate::traffic::SHEET);
            } else if let Some(stem) = name.strip_suffix(".strip") {
                let sheet = load_vehicle_from(&[(name, data, meta)], stem)
                    .unwrap_or_else(|| panic!("{name}"));
                assert!(
                    sheet.frames.iter().all(Option::is_some),
                    "{name} missing one or more directions"
                );
                assert!(
                    sheet.images.iter().all(|rep| rep.rect.is_some()),
                    "{name} has a frame without an anchor"
                );
            } else {
                let picture = parse(name, data, meta).unwrap_or_else(|| panic!("{name}"));
                assert!(picture.rect.is_some(), "{name} has no anchor");
                if let Some((model, _)) = name
                    .split_once(".f")
                    .filter(|(_, n)| n.starts_with(|c: char| c.is_ascii_digit()))
                {
                    let density = if model.ends_with('3') { 2.45 } else { 3.5 };
                    let height = picture.rect.unwrap()[3];
                    assert!(
                        (picture.image.height as f32 / height - density).abs() < 0.0001,
                        "{name}"
                    );
                    assert!(
                        picture.image.width.max(picture.image.height) <= 800,
                        "{name}"
                    );
                }
            }
        }
    }

    #[test]
    fn synthetic_png_respects_alpha_and_anchor() {
        let data = make_png(2, 1, &[0, 0, 0, 0, 20, 90, 20, 180]);
        let picture = parse("a", &data, "1 1 32").unwrap();
        assert_eq!(picture.rect, Some([-32.0, -32.0, 64.0, 32.0]));
        assert_eq!(picture.image.rgba[7], 180);
        assert!(parse("a", &data, "0 0 NaN").is_none());
        assert!(parse("a", &[], "").is_none());
    }

    #[test]
    fn vehicle_direction_choice_override_and_fallback() {
        let strip_png = make_png(
            4,
            2,
            &[
                10, 20, 30, 255, 11, 21, 31, 255, 40, 50, 60, 255, 41, 51, 61, 255, 12, 22, 32,
                255, 13, 23, 33, 255, 42, 52, 62, 255, 43, 53, 63, 255,
            ],
        );
        let override_pixels = [200u8, 10, 10, 255].repeat(4);
        let override_png = make_png(2, 2, &override_pixels);
        let strip_meta = "d0 0 0 2 2 1 1 20\nd4 0 0 2 2 1 1 20\nd2 2 0 2 2 1 2 16\n";
        let art: &[Picture<'_>] = &[
            ("s440_.strip", &strip_png, strip_meta),
            ("s440_.d2", &override_png, "1 1 24"),
            ("s440_.d9", &override_png, ""),
        ];
        assert!(has_vehicle_in(art, "S440_"));
        assert!(!has_vehicle_in(art, "t440_"));

        let sheet = load_vehicle_from(art, "S440_").unwrap();
        // d0 and d4 share the exact same deduplicated frame from the strip.
        assert_eq!(sheet.frames[0], sheet.frames[4]);
        let f0 = &sheet.images[sheet.frames[0].unwrap()];
        assert_eq!((f0.image.width, f0.image.height), (2, 2));
        assert_eq!(f0.rect, Some([-10.0, -10.0, 20.0, 20.0]));
        assert_eq!(&f0.image.rgba[0..4], &[10, 20, 30, 255]);

        // d2 is overridden by the individual .d2 file.
        let f2 = &sheet.images[sheet.frames[2].unwrap()];
        assert_eq!(f2.rect, Some([-12.0, -12.0, 24.0, 24.0]));
        assert_eq!(&f2.image.rgba[0..4], &[200, 10, 10, 255]);

        // Unspecified directions return None so the renderer falls back to original sprites.
        for missing in [1, 3, 5, 6, 7] {
            assert!(sheet.frames[missing].is_none());
        }
        assert!(load_vehicle_from(art, "t440_").is_none());
    }
}
