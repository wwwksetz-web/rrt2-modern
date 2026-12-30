# Map rendering performance on Windows

The example save had two distinct problems. At speed 10, placing two more sprites cost roughly 740 ms to bake and upload an atlas containing the same pictures. On the regular save, moving cars and smoke triggered five scene rebuilds in 120 frames, each taking about 57 ms of CPU time. The first applied the converted terrain from the save. The other four repeated the same work. The ordinary update alone took under 1 ms at the 99th percentile. In separate NVIDIA runs the median frame took 24.2 ms with all drawing enabled, 9.3 ms without terrain, 22.1 ms without sprites and 18.2 ms without the final lighting pass.

The renderer now retains atlas coordinates and the GPU texture when the picture banks and selected structures match. It rebuilds placement, occlusion and draw order. After the initial terrain conversion, cars and steam update only the live layer. At a fixed camera, Enhanced mode reuses terrain colour, depth and shadows between animation ticks. Trains and previews still draw every frame. Changing the view uses the original single pass.

## Measurements

Each cell gives **before / after in milliseconds**. The baseline was `14e85dc` with benchmark instrumentation and the optimized build was `d47c3ba`. Both used the same Windows laptop, Enhanced graphics, default settings, the same local game data and new processes for each run. Each row averages two runs of 120 frames, except Worst, which takes the largest observed frame. Percentiles use nearest ranks within each run. Startup sums asset and UI setup, device and scenario loading, and the first completed draw. Driver and OS caches were left intact. These are local headless measurements while the agent was active. Window presentation and input latency are outside the measurement.

The synchronized rows wait for GPU completion after each frame. Pipelined measures throughput with one final GPU wait. Readback includes the first draw, a fresh target and a GPU-to-CPU copy per frame, so its maximum includes startup work. The simulation receives 16.7 ms per frame and the benchmark advances water and clouds every six frames. In play these effects advance every 125 ms of wall time, so the reuse rate depends on actual frame rate.

## GeForce GTX 1650 Max-Q (Vulkan)

| Scenario | Startup | Mean | p50 | p95 | p99 | Worst |
|---|---:|---:|---:|---:|---:|---:|
| Example save | 3207.1 / 3818.2 | 26.9 / 16.3 | 24.2 / 13.6 | 24.8 / 25.9 | 88.1 / 26.3 | 88.8 / 89.0 |
| Speed 10 | 3113.6 / 3356.1 | 35.6 / 18.4 | 25.9 / 15.3 | 26.7 / 27.7 | 96.3 / 90.0 | 982.7 / 106.1 |
| Speed 10, pan | 3173.9 / 3296.7 | 36.1 / 26.1 | 27.1 / 25.2 | 28.2 / 26.1 | 91.8 / 88.3 | 903.9 / 103.0 |
| 2x zoom | 3113.5 / 3292.2 | 25.3 / 15.1 | 22.4 / 12.4 | 23.1 / 23.6 | 86.4 / 52.5 | 111.7 / 87.1 |
| 0.2x zoom | 3149.2 / 3288.3 | 31.1 / 17.5 | 28.3 / 14.0 | 28.9 / 29.5 | 94.3 / 58.4 | 115.3 / 95.5 |
| Benelux | 3869.1 / 4017.7 | 28.6 / 15.9 | 28.5 / 13.3 | 29.2 / 28.9 | 29.3 / 29.2 | 29.9 / 29.5 |
| Benelux 0.2x | 3875.1 / 4024.6 | 30.3 / 17.3 | 30.2 / 14.5 | 31.0 / 30.9 | 31.1 / 31.3 | 31.1 / 31.7 |
| Pipelined | 3117.4 / 3326.6 | 24.0 / 15.2 | - | - | - | - |
| Readback | - | 45.8 / 32.9 | 29.2 / 18.2 | 30.1 / 18.6 | 93.8 / 93.6 | 1696.9 / 1703.6 |
| 3840 x 2160 | 3173.1 / 3529.4 | 87.6 / 53.8 | 84.9 / 45.2 | 85.6 / 91.3 | 148.6 / 91.8 | 151.0 / 157.6 |

## Intel UHD Graphics (DX12)

| Scenario | Startup | Mean | p50 | p95 | p99 | Worst |
|---|---:|---:|---:|---:|---:|---:|
| Example save | 11716.4 / 12317.2 | 23.6 / 11.4 | 20.7 / 7.6 | 36.6 / 22.6 | 66.9 / 40.2 | 77.3 / 91.8 |
| Speed 10 | 12101.3 / 12160.9 | 32.4 / 12.8 | 21.5 / 8.2 | 38.6 / 26.8 | 75.5 / 84.8 | 978.1 / 89.0 |
| Speed 10, pan | 12038.0 / 12108.8 | 33.5 / 23.8 | 22.6 / 22.2 | 38.7 / 29.0 | 77.5 / 78.6 | 1001.7 / 82.3 |
| 2x zoom | 12051.7 / 11984.3 | 23.4 / 11.3 | 20.5 / 7.5 | 36.6 / 22.2 | 70.0 / 40.5 | 78.3 / 86.2 |
| 0.2x zoom | 12578.9 / 12590.1 | 27.0 / 12.4 | 24.1 / 7.7 | 42.3 / 26.1 | 70.6 / 47.3 | 82.9 / 99.8 |
| Benelux | 11898.7 / 11843.5 | 25.4 / 11.6 | 24.5 / 7.7 | 29.3 / 26.2 | 43.8 / 45.4 | 61.6 / 50.1 |
| Benelux 0.2x | 11783.6 / 12041.8 | 26.1 / 11.8 | 25.3 / 7.8 | 29.2 / 26.7 | 44.6 / 46.4 | 46.1 / 48.4 |
| Pipelined | 11782.0 / 12060.3 | 20.8 / 9.8 | - | - | - | - |
| Readback | - | 99.9 / 93.2 | 24.9 / 17.8 | 44.2 / 19.4 | 91.0 / 92.5 | 9161.9 / 8982.6 |
| 3840 x 2160 | 11842.3 / 11687.2 | 77.0 / 35.0 | 74.8 / 24.5 | 83.2 / 80.5 | 120.7 / 108.1 | 123.1 / 149.0 |

## Reproduction

Build the release binary in each revision with the same timing instrumentation. For the baseline, apply the benchmark changes from `3020e11`. Use a temporary settings file and save directory. The Benelux input is the locally generated version 2 scenario from New Scenario, produced by `extra_maps::create` with Local Industry.MP2 as its template. No game data is included here.

```powershell
$env:CARGO_INCREMENTAL = "0"
$env:RT2_DIR = "C:/GOG Games/Railroad Tycoon II"
$work = Join-Path $PWD "target/perf"
$env:RRT2_CONFIG = "$work/config.toml"
$env:RRT2_SAVES = "$work/saves"
cargo build --release -j 2 -p rt2-game
$exe = "$PWD/target/release/rrt2.exe"
$save = "$env:RT2_DIR/games/Example save game.GAM"
$ben = "$env:RRT2_SAVES/scenarios/Benelux 2.MP2"
$common = @("--screenshot", "$work/out.png", "--screen", "game")
$hd = @("--size", "1920x1080")
$sync = @("--bench-draw", "120", "--bench-sync")
foreach ($repeat in 1,2) {
    foreach ($gpu in "high","low") {
        $env:RRT2_GPU = $gpu
        & $exe @common @hd @sync $save
        & $exe @common @hd @sync --bench-speed 10 $save
        & $exe @common @hd @sync --bench-speed 10 --bench-pan 0.06 $save
        & $exe @common @hd @sync --focus 221,234 --zoom 2 $save
        & $exe @common @hd @sync --focus 221,234 --zoom 0.2 $save
        & $exe @common @hd @sync $ben
        & $exe @common @hd @sync --focus 175,255 --zoom 0.2 $ben
        & $exe @common @hd --bench-draw 120 $save
        & $exe @common @hd --bench 120 $save
        & $exe @common --size 3840x2160 @sync $save
    }
}
```

For image comparison, keep a separate output per build, GPU and row. Both optimized repetitions matched the corresponding baseline PNG byte for byte for all 20 GPU/scenario pairs. This checks the final frame of each run, including readback with a cached background. It does not compare every intermediate animation frame. Separate 12-frame NVIDIA runs also matched byte for byte with Classic graphics and with Enhanced graphics.

## Limits

- Rendering a fresh background still costs a full terrain pass plus a copy. This raises some NVIDIA p95 values, particularly at 4K. The extra HDR texture uses about 16 MiB at 1080p or 63 MiB at 4K. Continuously panning bypasses the copy.
- Converting the initial map and placing new buildings can still produce individual slow frames. A new picture bank, bridge variant or rotation can still require an atlas bake.
- Startup did not improve. Two additional interleaved runs on NVIDIA measured 0.86 to 0.87 seconds for device and scenario setup before and 1.06 to 1.07 seconds after. The cause of this increase is unresolved. On Intel a diagnostic first draw spent 3.2 seconds creating terrain and sprite pipelines alone. Device and scenario setup and further rendering initialization also contributed. Local driver cache and process startup variation matter here.
- Reducing resolution or switching to Classic can trade detail for speed. No resolution, filtering, animation cadence or simulation rules changed.
