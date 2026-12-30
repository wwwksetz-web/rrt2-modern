//! GPU side of the game: the map renderer (when a game is open) and the UI renderer on top.

use anyhow::{Context, Result};
use rt2_render::Renderer;
use rt2_ui::{Skin, UiRenderer};

use crate::gamedir::GameDirScreen;
use crate::state::AppState;

pub struct Gfx {
    pub device: wgpu::Device,
    pub queue: wgpu::Queue,
    format: wgpu::TextureFormat,
    size: (u32, u32),
    ui: UiRenderer,
    map: Option<Renderer>,
    /// The renderer of the game-folder screen (its own flat skin with the logo), built on demand
    /// and kept next to the game's, so the screen can open over a running game.
    setup_ui: Option<UiRenderer>,
}

/// Menu background while no art is loaded behind it (linear colour).
const CLEAR: wgpu::Color = wgpu::Color {
    r: 0.008,
    g: 0.010,
    b: 0.008,
    a: 1.0,
};

impl Gfx {
    pub fn new(
        device: wgpu::Device,
        queue: wgpu::Queue,
        format: wgpu::TextureFormat,
        size: (u32, u32),
        skin: Skin,
    ) -> Gfx {
        let ui = UiRenderer::new(&device, &queue, format, skin);
        Gfx {
            device,
            queue,
            format,
            size,
            ui,
            map: None,
            setup_ui: None,
        }
    }

    pub fn resize(&mut self, size: (u32, u32)) {
        if size.0 == 0 || size.1 == 0 {
            return;
        }
        self.size = size;
        if let Some(m) = &mut self.map {
            m.resize(&self.device, size);
        }
    }

    pub fn draw(&mut self, state: &mut AppState, target: &wgpu::TextureView, water_frame: u32) {
        self.ui.set_script(state.script());
        for (id, rgba) in state.take_sprite_uploads() {
            self.ui.upload_sprite(&self.queue, id, &rgba);
        }
        if let Some(scene) = state.take_scene() {
            match &mut self.map {
                Some(m) => m.replace_scene(&self.device, scene),
                None => {
                    self.map = Some(Renderer::new(
                        &self.device,
                        &self.queue,
                        self.format,
                        self.size,
                        scene,
                    ));
                }
            }
        }
        match (state.camera(), &mut self.map) {
            (Some(camera), Some(map)) => {
                if let Some((frame, reset)) = state.take_live() {
                    if reset {
                        map.reset_live(frame);
                    } else {
                        map.push_live(frame);
                    }
                }
                map.set_enhanced(
                    state.config().display.graphics == crate::config::Graphics::Enhanced,
                );
                map.set_life(state.life_clock());
                map.set_live_alpha(state.live_alpha());
                map.set_water_frame(water_frame);
                map.set_ghost_station(state.station_ghost());
                map.render(&self.device, &self.queue, target, &camera);
                self.ui.render(
                    &self.device,
                    &self.queue,
                    target,
                    self.size,
                    &mut state.ui,
                    None,
                );
            }
            _ => {
                self.ui.render(
                    &self.device,
                    &self.queue,
                    target,
                    self.size,
                    &mut state.ui,
                    Some(CLEAR),
                );
            }
        }
    }
}

/// Behind the game-folder screen (linear colour): the logo's navy.
const SETUP_CLEAR: wgpu::Color = wgpu::Color {
    r: 0.005,
    g: 0.008,
    b: 0.013,
    a: 1.0,
};

impl Gfx {
    /// Draws the game-folder screen (no map, no original art).
    pub fn draw_setup(&mut self, screen: &mut GameDirScreen, target: &wgpu::TextureView) {
        if let Some(art) = screen.take_art() {
            self.setup_ui = Some(UiRenderer::new(
                &self.device,
                &self.queue,
                self.format,
                art.skin,
            ));
        }
        let Some(ui) = &mut self.setup_ui else {
            return;
        };
        ui.set_script(screen.script());
        ui.render(
            &self.device,
            &self.queue,
            target,
            self.size,
            &mut screen.ui,
            Some(SETUP_CLEAR),
        );
    }

    /// A new game replaces the UI skin and the map (another install: other art).
    pub fn replace_skin(&mut self, skin: Skin) {
        self.ui = UiRenderer::new(&self.device, &self.queue, self.format, skin);
        self.map = None;
    }
}

/// Whether this adapter needs DirectX instead: the Vulkan drivers of Intel's built-in chips crash
/// while the pipelines are made (UHD Graphics, driver 27.20.100.9664).
fn prefers_directx(info: &wgpu::AdapterInfo) -> bool {
    const INTEL: u32 = 0x8086;
    cfg!(windows) && info.backend == wgpu::Backend::Vulkan && info.vendor == INTEL
}

/// The adapter to draw with, and the surface `make_surface` creates for it (none when headless).
pub fn pick_adapter<'w>(
    power_preference: wgpu::PowerPreference,
    make_surface: impl Fn(&wgpu::Instance) -> Result<Option<wgpu::Surface<'w>>>,
) -> Result<(wgpu::Adapter, Option<wgpu::Surface<'w>>)> {
    let pick = |backends: Option<wgpu::Backends>| {
        let mut desc = wgpu::InstanceDescriptor::new_without_display_handle();
        if let Some(backends) = backends {
            desc.backends = backends;
        }
        let instance = wgpu::Instance::new(desc);
        let surface = make_surface(&instance)?;
        let adapter = pollster::block_on(instance.request_adapter(&wgpu::RequestAdapterOptions {
            compatible_surface: surface.as_ref(),
            power_preference,
            ..Default::default()
        }))
        .context("no suitable GPU adapter")?;
        anyhow::Ok((adapter, surface))
    };
    let first = pick(None)?;
    if prefers_directx(&first.0.get_info()) {
        // One surface per window at a time.
        drop(first);
        return pick(Some(wgpu::Backends::DX12)).or_else(|_| pick(None));
    }
    Ok(first)
}

/// A headless device (software or hardware adapter).
pub fn headless_device(report_adapter: bool) -> Result<(wgpu::Device, wgpu::Queue)> {
    // `RRT2_GPU=low` measures the slower chip of a laptop that has two.
    let power = if std::env::var_os("RRT2_GPU").is_some_and(|v| v == "low") {
        wgpu::PowerPreference::LowPower
    } else {
        wgpu::PowerPreference::HighPerformance
    };
    let (adapter, _) = pick_adapter(power, |_| Ok(None))?;
    if report_adapter {
        let info = adapter.get_info();
        eprintln!("{} ({:?}, {:?})", info.name, info.device_type, info.backend);
    }
    pollster::block_on(adapter.request_device(&rt2_render::renderer::device_descriptor()))
        .context("cannot create the GPU device")
}

/// Renders one frame of `state` offscreen and returns tightly packed RGBA8 (sRGB) pixels.
pub fn render_offscreen(gfx: &mut Gfx, state: &mut AppState, size: (u32, u32)) -> Result<Vec<u8>> {
    render_with(gfx, size, |g, view| g.draw(state, view, 0))
}

/// Like [`render_offscreen`] for the game-folder screen.
pub fn render_setup_offscreen(
    gfx: &mut Gfx,
    screen: &mut GameDirScreen,
    size: (u32, u32),
) -> Result<Vec<u8>> {
    render_with(gfx, size, |g, view| g.draw_setup(screen, view))
}

fn screenshot_target(gfx: &Gfx, size: (u32, u32)) -> wgpu::Texture {
    gfx.device.create_texture(&wgpu::TextureDescriptor {
        label: Some("screenshot"),
        size: wgpu::Extent3d {
            width: size.0,
            height: size.1,
            depth_or_array_layers: 1,
        },
        mip_level_count: 1,
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format: gfx.format,
        usage: wgpu::TextureUsages::RENDER_ATTACHMENT | wgpu::TextureUsages::COPY_SRC,
        view_formats: &[],
    })
}

pub fn report_times(label: &str, samples: &mut [std::time::Duration]) {
    samples.sort_unstable();
    let ms = |p: usize| samples[(samples.len() * p).div_ceil(100) - 1].as_secs_f64() * 1000.0;
    eprintln!(
        "{label} ms p50 {:.3} p95 {:.3} p99 {:.3} max {:.3}",
        ms(50),
        ms(95),
        ms(99),
        ms(100)
    );
}

/// Warm the pipelines and scene once, then time steady-state throughput, including GPU drain.
pub fn bench_draw(
    gfx: &mut Gfx,
    state: &mut AppState,
    size: (u32, u32),
    frames: u32,
    sync: bool,
    pan: Option<f32>,
) -> Result<()> {
    gfx.resize(size);
    let target = screenshot_target(gfx, size);
    let view = target.create_view(&Default::default());
    let first = std::time::Instant::now();
    gfx.draw(state, &view, 0);
    let drain = |device: &wgpu::Device| {
        device
            .poll(wgpu::PollType::wait_indefinitely())
            .map_err(|e| anyhow::anyhow!("{e}"))
    };
    drain(&gfx.device)?;
    eprintln!("First draw in {:.2?}", first.elapsed());
    let mut updates = Vec::new();
    let mut samples = Vec::new();
    let start = std::time::Instant::now();
    for frame in 0..frames {
        let tick = std::time::Instant::now();
        if let (Some(dx), Some(c)) = (pan, state.camera()) {
            state.set_view(
                c.target.x + dx,
                c.target.y,
                c.zoom / rt2_render::NATIVE_ZOOM,
                c.rotation,
            );
        }
        state.update(16.7);
        updates.push(tick.elapsed());
        gfx.draw(state, &view, frame / 6);
        if sync {
            drain(&gfx.device)?;
        }
        samples.push(tick.elapsed());
    }
    drain(&gfx.device)?;
    let ms = start.elapsed().as_secs_f64() * 1000.0 / f64::from(frames);
    report_times("update", &mut updates);
    if sync {
        report_times("frame", &mut samples);
    }
    eprintln!("{ms:.2} ms/frame (warm, sync={sync}, no readback) over {frames} frames");
    Ok(())
}

fn render_with(
    gfx: &mut Gfx,
    size: (u32, u32),
    draw: impl FnOnce(&mut Gfx, &wgpu::TextureView),
) -> Result<Vec<u8>> {
    gfx.resize(size);
    let texture = screenshot_target(gfx, size);
    let view = texture.create_view(&Default::default());
    draw(gfx, &view);

    let padded_row = (size.0 * 4).next_multiple_of(wgpu::COPY_BYTES_PER_ROW_ALIGNMENT);
    let readback = gfx.device.create_buffer(&wgpu::BufferDescriptor {
        label: Some("readback"),
        size: u64::from(padded_row) * u64::from(size.1),
        usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
        mapped_at_creation: false,
    });
    let mut encoder = gfx.device.create_command_encoder(&Default::default());
    encoder.copy_texture_to_buffer(
        texture.as_image_copy(),
        wgpu::TexelCopyBufferInfo {
            buffer: &readback,
            layout: wgpu::TexelCopyBufferLayout {
                offset: 0,
                bytes_per_row: Some(padded_row),
                rows_per_image: Some(size.1),
            },
        },
        wgpu::Extent3d {
            width: size.0,
            height: size.1,
            depth_or_array_layers: 1,
        },
    );
    gfx.queue.submit([encoder.finish()]);
    let (tx, rx) = std::sync::mpsc::channel();
    readback.slice(..).map_async(wgpu::MapMode::Read, move |r| {
        let _ = tx.send(r);
    });
    gfx.device
        .poll(wgpu::PollType::wait_indefinitely())
        .map_err(|e| anyhow::anyhow!("{e}"))?;
    rx.recv()??;
    let mapped = readback
        .slice(..)
        .get_mapped_range()
        .map_err(|e| anyhow::anyhow!("{e}"))?;
    let mut pixels = Vec::with_capacity((size.0 * size.1 * 4) as usize);
    for row in mapped.chunks_exact(padded_row as usize) {
        pixels.extend_from_slice(&row[..(size.0 * 4) as usize]);
    }
    Ok(pixels)
}

pub const SCREENSHOT_FORMAT: wgpu::TextureFormat = wgpu::TextureFormat::Rgba8UnormSrgb;
