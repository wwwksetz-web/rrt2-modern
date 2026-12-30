//! Linear scene colour, quarter-resolution highlight scatter and a single SDR resolve.
//! The application draws the UI directly on the resolved surface afterwards.
use wgpu::*;

pub const HDR: TextureFormat = TextureFormat::Rgba16Float;

pub struct Post {
    pub scene: TextureView,
    glow: TextureView,
    extract: RenderPipeline,
    resolve: RenderPipeline,
    bright: BindGroup,
    composite: BindGroup,
}

fn image(device: &Device, size: (u32, u32), divisor: u32) -> TextureView {
    device
        .create_texture(&TextureDescriptor {
            label: Some("map light"),
            size: Extent3d {
                width: size.0.div_ceil(divisor).max(1),
                height: size.1.div_ceil(divisor).max(1),
                depth_or_array_layers: 1,
            },
            mip_level_count: 1,
            sample_count: 1,
            dimension: TextureDimension::D2,
            format: HDR,
            usage: TextureUsages::RENDER_ATTACHMENT
                | TextureUsages::TEXTURE_BINDING
                | TextureUsages::COPY_DST,
            view_formats: &[],
        })
        .create_view(&Default::default())
}

impl Post {
    pub fn new(device: &Device, format: TextureFormat, size: (u32, u32)) -> Self {
        let shader = device.create_shader_module(ShaderModuleDescriptor {
            label: Some("map finish"),
            source: ShaderSource::Wgsl(include_str!("post.wgsl").into()),
        });
        let pipeline = |entry: &str, format: TextureFormat| {
            device.create_render_pipeline(&RenderPipelineDescriptor {
                label: Some(entry),
                layout: None,
                vertex: VertexState {
                    module: &shader,
                    entry_point: Some("screen"),
                    compilation_options: Default::default(),
                    buffers: &[],
                },
                primitive: Default::default(),
                depth_stencil: None,
                multisample: Default::default(),
                fragment: Some(FragmentState {
                    module: &shader,
                    entry_point: Some(entry),
                    compilation_options: Default::default(),
                    targets: &[Some(format.into())],
                }),
                multiview_mask: None,
                cache: None,
            })
        };
        Self::targets(
            device,
            size,
            pipeline("extract", HDR),
            pipeline("resolve", format),
        )
    }

    fn targets(
        device: &Device,
        size: (u32, u32),
        extract: RenderPipeline,
        resolve: RenderPipeline,
    ) -> Self {
        let scene = image(device, size, 1);
        let glow = image(device, size, 4);
        let sampler = device.create_sampler(&SamplerDescriptor {
            mag_filter: FilterMode::Linear,
            min_filter: FilterMode::Linear,
            ..Default::default()
        });
        let entries = [
            BindGroupEntry {
                binding: 0,
                resource: BindingResource::TextureView(&scene),
            },
            BindGroupEntry {
                binding: 1,
                resource: BindingResource::Sampler(&sampler),
            },
            BindGroupEntry {
                binding: 2,
                resource: BindingResource::TextureView(&glow),
            },
        ];
        let group = |pipeline: &RenderPipeline, count| {
            device.create_bind_group(&BindGroupDescriptor {
                label: Some("map finish"),
                layout: &pipeline.get_bind_group_layout(0),
                entries: &entries[..count],
            })
        };
        let bright = group(&extract, 2);
        let composite = group(&resolve, 3);
        Self {
            scene,
            glow,
            extract,
            resolve,
            bright,
            composite,
        }
    }

    pub fn resize(&mut self, device: &Device, size: (u32, u32)) {
        *self = Self::targets(device, size, self.extract.clone(), self.resolve.clone());
    }

    pub fn draw(&self, encoder: &mut CommandEncoder, target: &TextureView) {
        for (view, pipeline, group) in [
            (&self.glow, &self.extract, &self.bright),
            (target, &self.resolve, &self.composite),
        ] {
            let mut pass = encoder.begin_render_pass(&RenderPassDescriptor {
                label: Some("map finish"),
                color_attachments: &[Some(RenderPassColorAttachment {
                    view,
                    depth_slice: None,
                    resolve_target: None,
                    ops: Operations {
                        load: LoadOp::Clear(Color::BLACK),
                        store: StoreOp::Store,
                    },
                })],
                ..Default::default()
            });
            pass.set_pipeline(pipeline);
            pass.set_bind_group(0, group, &[]);
            pass.draw(0..3, 0..1);
        }
    }
}
