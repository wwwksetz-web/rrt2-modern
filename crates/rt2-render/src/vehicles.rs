//! Shared, on-demand GPU atlas for replacement vehicle artwork.
//!
//! Because live vehicles use screen-space direction `dir8`, one shared texture serves all four
//! camera rotations without enlarging the per-rotation map atlases. Vehicles are decoded and
//! uploaded lazily as they appear in the live layer, growing up to 2048x4096 (or the GPU's max
//! 2D texture dimension) and evicting off-screen vehicles if a massive map exceeds that cap.

use std::collections::{HashMap, HashSet};

use crate::assets::RgbaImage;
use crate::atlas::{ATLAS_MIPS, GUTTER};
use crate::replacements::{self, VehicleSheet};
use crate::textures::{downsample, premultiply};

/// Shelf slot alignment in texels (`1 << (ATLAS_MIPS - 1)` = 8) so sub-rect uploads land on
/// exact integer texels at every mip level without bleeding across neighbours.
const ALIGN: usize = 1 << (ATLAS_MIPS - 1);

/// Allowed texture sizes in growth order, capped at 2048x4096 (~44.7 MB VRAM with 4 mips):
/// 5.3 MB -> 10.7 MB -> 21.3 MB -> 44.7 MB (clamped to `device.limits().max_texture_dimension_2d`).
const TIERS: [(usize, usize); 4] = [(1024, 1024), (2048, 1024), (2048, 2048), (2048, 4096)];

#[derive(Debug, Clone, Copy, PartialEq)]
pub struct VehicleEntry {
    pub uv: [f32; 4],
    pub rect: Option<[f32; 4]>,
}

struct Shelf {
    width: usize,
    height: usize,
    cx: usize,
    cy: usize,
    shelf_h: usize,
}

impl Shelf {
    fn new(width: usize, height: usize) -> Self {
        Self {
            width,
            height,
            cx: 0,
            cy: 0,
            shelf_h: 0,
        }
    }

    /// Reserve an aligned slot `(slot_x, slot_y, slot_w, slot_h)` holding an image of `(w, h)`
    /// plus `GUTTER` transparent border on all four sides.
    fn alloc(&mut self, w: usize, h: usize) -> Option<(usize, usize, usize, usize)> {
        let sw = (w + 2 * GUTTER).next_multiple_of(ALIGN);
        let sh = (h + 2 * GUTTER).next_multiple_of(ALIGN);
        if sw > self.width || sh > self.height {
            return None;
        }
        if self.cx + sw > self.width {
            self.cx = 0;
            self.cy += self.shelf_h;
            self.shelf_h = 0;
        }
        if self.cy + sh > self.height {
            return None;
        }
        let pos = (self.cx, self.cy, sw, sh);
        self.cx += sw;
        self.shelf_h = self.shelf_h.max(sh);
        Some(pos)
    }
}

struct GpuTarget {
    width: usize,
    height: usize,
    tier: usize,
    half_scale: bool,
    texture: wgpu::Texture,
    bind_group: wgpu::BindGroup,
    shelf: Shelf,
}

pub struct VehicleAtlas {
    gpu: Option<GpuTarget>,
    /// Loaded stems in insertion order (used to re-pack if the texture tier grows).
    loaded_stems: Vec<String>,
    /// Per-stem direction table; an all-`None` entry caches a stem with no replacement art.
    entries: HashMap<String, [Option<VehicleEntry>; 8]>,
}

fn tier_dims(tier: usize, max_dim: usize) -> (usize, usize) {
    let (w, h) = TIERS[tier];
    (w.min(max_dim).max(ALIGN), h.min(max_dim).max(ALIGN))
}

/// Texture memory in bytes for a `width x height` RGBA8 texture with `ATLAS_MIPS` levels.
pub fn mip_chain_bytes(mut w: usize, mut h: usize) -> usize {
    let mut total = 0usize;
    for _ in 0..ATLAS_MIPS {
        total += w * h * 4;
        w = (w / 2).max(1);
        h = (h / 2).max(1);
    }
    total
}

impl VehicleAtlas {
    pub fn new() -> Self {
        Self {
            gpu: None,
            loaded_stems: Vec::new(),
            entries: HashMap::new(),
        }
    }

    pub fn bind_group(&self) -> Option<&wgpu::BindGroup> {
        self.gpu.as_ref().map(|g| &g.bind_group)
    }

    /// Approximate GPU memory in bytes for the currently allocated texture and its mip chain.
    pub fn texture_bytes(&self) -> usize {
        self.gpu
            .as_ref()
            .map_or(0, |g| mip_chain_bytes(g.width, g.height))
    }

    pub fn get(&self, stem: &str, dir8: usize) -> Option<VehicleEntry> {
        self.entries
            .get(&stem.to_ascii_lowercase())
            .and_then(|e| e.get(dir8).copied().flatten())
    }

    /// Ensures all `active_stems` of the current frame have been checked and, where replacement
    /// art exists, uploaded to the shared texture. Grows up to `2048x4096` (clamped by device
    /// limits), and if full, evicts stems not in `active_stems` before falling back to originals.
    pub fn ensure_frame(
        &mut self,
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        layout: &wgpu::BindGroupLayout,
        sampler: &wgpu::Sampler,
        active_stems: &[&str],
    ) {
        let active_set: HashSet<String> = active_stems
            .iter()
            .map(|s| s.to_ascii_lowercase())
            .collect();
        for stem in &active_set {
            self.ensure_vehicle(device, queue, layout, sampler, stem, &active_set);
        }
    }

    fn ensure_vehicle(
        &mut self,
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        layout: &wgpu::BindGroupLayout,
        sampler: &wgpu::Sampler,
        key: &str,
        active_set: &HashSet<String>,
    ) {
        if self.entries.contains_key(key) {
            return;
        }
        if !replacements::has_vehicle(key) {
            self.entries.insert(key.to_string(), [None; 8]);
            return;
        }
        let Some(mut sheet) = replacements::load_vehicle(key) else {
            self.entries.insert(key.to_string(), [None; 8]);
            return;
        };

        let max_dim = device.limits().max_texture_dimension_2d as usize;
        if self.gpu.is_none() {
            self.gpu = Some(create_target(device, layout, sampler, 0, max_dim, false));
        }

        if self.gpu.as_ref().is_some_and(|g| g.half_scale) {
            halve_sheet(&mut sheet);
        }

        if let Some(table) = self.try_insert_sheet(queue, &sheet) {
            self.loaded_stems.push(key.to_string());
            self.entries.insert(key.to_string(), table);
            return;
        }

        // Did not fit in the current tier: grow up to the cap (2048x4096 or device max).
        let cur_tier = self.gpu.as_ref().map_or(0, |g| g.tier);
        let cur_half = self.gpu.as_ref().is_some_and(|g| g.half_scale);
        if !cur_half {
            for tier in (cur_tier + 1)..TIERS.len() {
                if self.repack_into(
                    device,
                    queue,
                    layout,
                    sampler,
                    tier,
                    max_dim,
                    &self.loaded_stems.clone(),
                    key,
                    &sheet,
                    false,
                ) {
                    return;
                }
            }
        }

        // At max tier: evict inactive stems (not present in this frame) and repack only live ones.
        let live_only: Vec<String> = self
            .loaded_stems
            .iter()
            .filter(|s| active_set.contains(s.as_str()))
            .cloned()
            .collect();
        let top_tier = TIERS.len() - 1;
        if !cur_half
            && live_only.len() < self.loaded_stems.len()
            && self.repack_into(
                device, queue, layout, sampler, top_tier, max_dim, &live_only, key, &sheet, false,
            )
        {
            return;
        }

        // If a very crowded late-game map still exceeds 2048x4096 at 4x, repack live stems at
        // half resolution (2x native) so every vehicle keeps 3D artwork within the 2048x4096 cap.
        if !cur_half {
            halve_sheet(&mut sheet);
        }
        if self.repack_into(
            device, queue, layout, sampler, top_tier, max_dim, &live_only, key, &sheet, true,
        ) {
            return;
        }

        // Even at half resolution in max tier this vehicle does not fit: fall back to original.
        self.entries.insert(key.to_string(), [None; 8]);
    }

    #[allow(clippy::too_many_arguments)]
    fn repack_into(
        &mut self,
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        layout: &wgpu::BindGroupLayout,
        sampler: &wgpu::Sampler,
        tier: usize,
        max_dim: usize,
        keep_stems: &[String],
        new_key: &str,
        new_sheet: &VehicleSheet,
        half_scale: bool,
    ) -> bool {
        let mut new_gpu = create_target(device, layout, sampler, tier, max_dim, half_scale);
        let mut sheets: Vec<(String, VehicleSheet)> = Vec::with_capacity(keep_stems.len() + 1);
        for old_stem in keep_stems {
            if let Some(mut old_sheet) = replacements::load_vehicle(old_stem) {
                if half_scale {
                    halve_sheet(&mut old_sheet);
                }
                sheets.push((old_stem.clone(), old_sheet));
            }
        }
        let new_ref = new_sheet;
        // Pack all frames across every vehicle tallest-first for tight shelf utilization.
        let mut items: Vec<(usize, usize, usize)> = Vec::new(); // (sheet_idx, img_idx, height)
        for (si, (_, s)) in sheets.iter().enumerate() {
            for (ii, rep) in s.images.iter().enumerate() {
                items.push((si, ii, rep.image.height));
            }
        }
        let new_si = sheets.len();
        for (ii, rep) in new_ref.images.iter().enumerate() {
            items.push((new_si, ii, rep.image.height));
        }
        items.sort_by_key(|&(_, _, h)| std::cmp::Reverse(h));

        let mut slots: Vec<Vec<(usize, usize, usize, usize)>> = sheets
            .iter()
            .map(|(_, s)| vec![(0, 0, 0, 0); s.images.len()])
            .collect();
        slots.push(vec![(0, 0, 0, 0); new_ref.images.len()]);

        for &(si, ii, _) in &items {
            let rep = if si == new_si {
                &new_ref.images[ii]
            } else {
                &sheets[si].1.images[ii]
            };
            let Some(slot) = new_gpu.shelf.alloc(rep.image.width, rep.image.height) else {
                return false;
            };
            slots[si][ii] = slot;
        }

        let mut new_entries: HashMap<String, [Option<VehicleEntry>; 8]> = HashMap::new();
        let mut new_loaded: Vec<String> = Vec::with_capacity(sheets.len() + 1);
        for (si, (stem, sheet)) in sheets.iter().enumerate() {
            let table = commit_sheet_slots(&new_gpu, queue, sheet, &slots[si]);
            new_entries.insert(stem.clone(), table);
            new_loaded.push(stem.clone());
        }
        let table = commit_sheet_slots(&new_gpu, queue, new_ref, &slots[new_si]);
        // Preserve negative cache entries so missing stems are not re-scanned.
        for (k, v) in &self.entries {
            if v.iter().all(Option::is_none) {
                new_entries.entry(k.clone()).or_insert(*v);
            }
        }
        new_entries.insert(new_key.to_string(), table);
        new_loaded.push(new_key.to_string());
        self.loaded_stems = new_loaded;
        self.entries = new_entries;
        self.gpu = Some(new_gpu);
        true
    }

    fn try_insert_sheet(
        &mut self,
        queue: &wgpu::Queue,
        sheet: &VehicleSheet,
    ) -> Option<[Option<VehicleEntry>; 8]> {
        let gpu = self.gpu.as_mut()?;
        upload_sheet(gpu, queue, sheet)
    }
}

fn create_target(
    device: &wgpu::Device,
    layout: &wgpu::BindGroupLayout,
    sampler: &wgpu::Sampler,
    tier: usize,
    max_dim: usize,
    half_scale: bool,
) -> GpuTarget {
    let (w, h) = tier_dims(tier, max_dim);
    let texture = device.create_texture(&wgpu::TextureDescriptor {
        label: Some("vehicle replacement atlas"),
        size: wgpu::Extent3d {
            width: w as u32,
            height: h as u32,
            depth_or_array_layers: 1,
        },
        mip_level_count: ATLAS_MIPS as u32,
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format: wgpu::TextureFormat::Rgba8Unorm,
        usage: wgpu::TextureUsages::TEXTURE_BINDING | wgpu::TextureUsages::COPY_DST,
        view_formats: &[],
    });
    let view = texture.create_view(&wgpu::TextureViewDescriptor::default());
    let bind_group = device.create_bind_group(&wgpu::BindGroupDescriptor {
        label: Some("vehicle replacement atlas"),
        layout,
        entries: &[
            wgpu::BindGroupEntry {
                binding: 0,
                resource: wgpu::BindingResource::TextureView(&view),
            },
            wgpu::BindGroupEntry {
                binding: 1,
                resource: wgpu::BindingResource::Sampler(sampler),
            },
        ],
    });
    GpuTarget {
        width: w,
        height: h,
        tier,
        half_scale,
        texture,
        bind_group,
        shelf: Shelf::new(w, h),
    }
}

fn upload_sheet(
    gpu: &mut GpuTarget,
    queue: &wgpu::Queue,
    sheet: &VehicleSheet,
) -> Option<[Option<VehicleEntry>; 8]> {
    let saved = (gpu.shelf.cx, gpu.shelf.cy, gpu.shelf.shelf_h);
    // Pack tallest frames first within each vehicle for tighter shelf density.
    let mut order: Vec<usize> = (0..sheet.images.len()).collect();
    order.sort_by_key(|&i| std::cmp::Reverse(sheet.images[i].image.height));
    let mut slots = vec![(0, 0, 0, 0); sheet.images.len()];
    for &i in &order {
        let rep = &sheet.images[i];
        let Some(slot) = gpu.shelf.alloc(rep.image.width, rep.image.height) else {
            (gpu.shelf.cx, gpu.shelf.cy, gpu.shelf.shelf_h) = saved;
            return None;
        };
        slots[i] = slot;
    }

    Some(commit_sheet_slots(gpu, queue, sheet, &slots))
}

fn commit_sheet_slots(
    gpu: &GpuTarget,
    queue: &wgpu::Queue,
    sheet: &VehicleSheet,
    slots: &[(usize, usize, usize, usize)],
) -> [Option<VehicleEntry>; 8] {
    let (fw, fh) = (gpu.shelf.width as f32, gpu.shelf.height as f32);
    let mut entries_by_img = Vec::with_capacity(sheet.images.len());
    for (rep, &(sx, sy, sw, sh)) in sheet.images.iter().zip(slots) {
        upload_padded_image(&gpu.texture, queue, &rep.image, sx, sy, sw, sh);
        let px = sx + GUTTER;
        let py = sy + GUTTER;
        entries_by_img.push(VehicleEntry {
            uv: [
                px as f32 / fw,
                py as f32 / fh,
                (px + rep.image.width) as f32 / fw,
                (py + rep.image.height) as f32 / fh,
            ],
            rect: rep.rect,
        });
    }

    let mut table = [None; 8];
    for (dir, slot_idx) in sheet.frames.iter().enumerate() {
        if let Some(i) = *slot_idx {
            table[dir] = Some(entries_by_img[i]);
        }
    }
    table
}

fn upload_padded_image(
    texture: &wgpu::Texture,
    queue: &wgpu::Queue,
    img: &RgbaImage,
    sx: usize,
    sy: usize,
    sw: usize,
    sh: usize,
) {
    let mut buf = vec![0u8; sw * sh * 4];
    let mut rgba = img.rgba.clone();
    premultiply(&mut rgba);
    for row in 0..img.height {
        let dst = ((GUTTER + row) * sw + GUTTER) * 4;
        buf[dst..dst + img.width * 4]
            .copy_from_slice(&rgba[row * img.width * 4..(row + 1) * img.width * 4]);
    }
    let (mut mw, mut mh) = (sw, sh);
    let (mut ox, mut oy) = (sx, sy);
    let mut mip = buf;
    for level in 0..ATLAS_MIPS {
        queue.write_texture(
            wgpu::TexelCopyTextureInfo {
                texture,
                mip_level: level as u32,
                origin: wgpu::Origin3d {
                    x: ox as u32,
                    y: oy as u32,
                    z: 0,
                },
                aspect: wgpu::TextureAspect::All,
            },
            &mip,
            wgpu::TexelCopyBufferLayout {
                offset: 0,
                bytes_per_row: Some((mw * 4) as u32),
                rows_per_image: Some(mh as u32),
            },
            wgpu::Extent3d {
                width: mw as u32,
                height: mh as u32,
                depth_or_array_layers: 1,
            },
        );
        if level + 1 < ATLAS_MIPS {
            (mip, mw, mh) = downsample(&mip, mw, mh);
            ox /= 2;
            oy /= 2;
        }
    }
}

fn halve_sheet(sheet: &mut VehicleSheet) {
    for rep in &mut sheet.images {
        rep.image = downsample_straight(&rep.image);
    }
}

/// 2x2 alpha-weighted box downsample of a straight-alpha RGBA image (keeps transparent edges clean).
fn downsample_straight(img: &RgbaImage) -> RgbaImage {
    let (w, h) = (img.width, img.height);
    let (nw, nh) = ((w / 2).max(1), (h / 2).max(1));
    let mut out = vec![0u8; nw * nh * 4];
    for y in 0..nh {
        for x in 0..nw {
            let (mut r, mut g, mut b, mut a) = (0u32, 0u32, 0u32, 0u32);
            for dy in 0..2 {
                for dx in 0..2 {
                    let sx = (2 * x + dx).min(w - 1);
                    let sy = (2 * y + dy).min(h - 1);
                    let o = (sy * w + sx) * 4;
                    let pa = img.rgba[o + 3] as u32;
                    r += img.rgba[o] as u32 * pa;
                    g += img.rgba[o + 1] as u32 * pa;
                    b += img.rgba[o + 2] as u32 * pa;
                    a += pa;
                }
            }
            let dst = (y * nw + x) * 4;
            let oa = ((a + 2) / 4) as u8;
            if a > 0 {
                out[dst] = ((r + a / 2) / a).min(255) as u8;
                out[dst + 1] = ((g + a / 2) / a).min(255) as u8;
                out[dst + 2] = ((b + a / 2) / a).min(255) as u8;
            }
            out[dst + 3] = oa;
        }
    }
    RgbaImage {
        width: nw,
        height: nh,
        x: img.x / 2,
        y: img.y / 2,
        rgba: out,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn shelf_slots_align_to_mip_boundaries_and_do_not_overlap() {
        let mut shelf = Shelf::new(2048, 4096);
        let mut rects = Vec::new();
        for (w, h) in [(240, 140), (88, 210), (320, 112), (480, 160), (260, 180)] {
            let (x, y, sw, sh) = shelf.alloc(w, h).expect("fits");
            assert_eq!(x % ALIGN, 0);
            assert_eq!(y % ALIGN, 0);
            assert_eq!(sw % ALIGN, 0);
            assert_eq!(sh % ALIGN, 0);
            assert!(sw >= w + 2 * GUTTER && sh >= h + 2 * GUTTER);
            rects.push((x, y, x + sw, y + sh));
        }
        for (i, a) in rects.iter().enumerate() {
            for b in &rects[i + 1..] {
                let apart = a.2 <= b.0 || b.2 <= a.0 || a.3 <= b.1 || b.3 <= a.1;
                assert!(apart, "{a:?} overlaps {b:?}");
            }
        }
    }

    #[test]
    fn shelf_returns_none_when_full() {
        let mut shelf = Shelf::new(128, 128);
        assert!(shelf.alloc(100, 100).is_some());
        assert!(shelf.alloc(100, 100).is_none());
    }

    #[test]
    fn max_tier_stays_within_2048x4096_and_device_limit() {
        let (w, h) = tier_dims(TIERS.len() - 1, 8192);
        assert_eq!((w, h), (2048, 4096));
        // 4 mip levels of 2048x4096 RGBA8 = 44,564,480 bytes (~42.5 MiB).
        assert_eq!(mip_chain_bytes(w, h), 44_564_480);
        assert_eq!(tier_dims(TIERS.len() - 1, 2048), (2048, 2048));
    }

    #[test]
    fn downsample_straight_preserves_opaque_colour_at_transparent_edges() {
        // One opaque red pixel next to three transparent black pixels must stay pure red
        // with 25% alpha rather than darkening toward black.
        let src = RgbaImage {
            width: 2,
            height: 2,
            x: -10,
            y: -6,
            rgba: vec![
                200, 40, 20, 255, // opaque red
                0, 0, 0, 0, // transparent
                0, 0, 0, 0, // transparent
                0, 0, 0, 0, // transparent
            ],
        };
        let dst = downsample_straight(&src);
        assert_eq!((dst.width, dst.height), (1, 1));
        assert_eq!((dst.x, dst.y), (-5, -3));
        assert_eq!(dst.rgba, vec![200, 40, 20, 64]);
    }
}
