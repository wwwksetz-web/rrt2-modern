"""Master Blender driver for rendering railway station scene layers (local preview & cloud full-res).

Usage:
  blender --background -t 4 -P scripts/art/scenes/render_scenes.py -- stage1 --samples 48 --threads 4
  blender --background -t 4 -P scripts/art/scenes/render_scenes.py -- sdvstat3 --samples 8 --scale 0.25
"""

import sys
import time
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import bpy

from scene_core import RAW_DIR, TRACK1_N, TRACK2_N, add_fitted_shadow_catcher, reset_scene, set_render_border
from scene_mats import clear_cache, common_palette
import build_tracks_roads
import build_stations
import build_buildings
import build_new


STAGES = {
    "stage1": ["sdvtrak1", "sdvtrak2", "sdvstat3", "sdvrestb"],
    "stage2": [
        "sdvstat1", "sdvstat2",
        "sdcstat1", "sdcstat2", "sdcstat3",
        "sdmstat1", "sdmstat2", "sdmstat3",
        "sdtstat1", "sdtstat2", "sdtstat3",
        "sdkstat1", "sdkstat2", "sdkstat3",
    ],
    "stage3": [
        "sdvroad_", "sdvroadb",
        "sdvengin", "sdvround",
        "sdvwareh", "sdvgrain", "sdvrefrg", "sdvliqid",
        "sdvhotls", "sdvhotlb",
        "sdvturnt",
        "sdvtrees", "sdvwater", "sdvsandt",
        "sdvcustm", "sdvposto", "sdvsaloo", "sdvrests",
        "sdvgraph", "sdvphone",
    ],
    "stage4": ["sdvcanop", "sdvnews", "sdvcrane", "sdvpens", "sdvgardn"],
}


def get_builder(name):
    if len(name) == 8 and name.startswith("sd") and name[2] in "vcmtk" and name[3:7] == "stat" and name[7] in "123":
        style = name[2].upper()
        size = int(name[7])
        return lambda scene, pal: build_stations.build_station(scene, pal, style, size)

    for mod in (build_tracks_roads, build_buildings, build_new):
        fn = getattr(mod, f"build_{name}", None)
        if fn is not None:
            return fn
    raise KeyError(f"Unknown scene layer: {name}")


def render_layer(name, samples=48, threads=4, res_scale=1.0, out_dir=None, wide=False):
    t0 = time.time()
    clear_cache()
    scene = reset_scene(samples=samples, threads=threads, res_scale=res_scale)
    pal = common_palette()

    builder = get_builder(name)
    objs = builder(scene, pal)
    if not isinstance(objs, (list, tuple)):
        objs = [objs]

    # Tight feathered shadow catcher per layer (fades to 0.0 well inside render border -> zero rectangle!)
    if name == "sdvtrak1":
        add_fitted_shadow_catcher(scene, objs, ribbon_half_n=1.95, ribbon_n=TRACK1_N)
    elif name == "sdvtrak2":
        add_fitted_shadow_catcher(scene, objs, ribbon_half_n=1.95, ribbon_n=TRACK2_N)
    elif name in ("sdvroad_", "sdvroadb"):
        add_fitted_shadow_catcher(scene, objs, pad_s=1.5, pad_n=1.5)
    else:
        add_fitted_shadow_catcher(scene, objs, pad_s=4.5, pad_n=4.2)

    if name in ("sdvtrak1", "sdvtrak2", "sdvroad_", "sdvgraph", "sdvphone"):
        set_render_border(scene, objs, margin_px=36, include_shadows=True)
        scene.render.border_max_x = 1.0
        scene.render.border_min_y = 0.0
    elif name in ("sdvhotlb", "sdvhotls", "sdvengin", "sdvround", "sdvroadb", "sdvstat3", "sdcstat3", "sdmstat3", "sdtstat3", "sdkstat3"):
        set_render_border(scene, objs, margin_px=38, include_shadows=True)
        scene.render.border_min_x = 0.0
        if name == "sdvhotlb":
            scene.render.border_max_y = 1.0
    elif name == "sdvcustm":
        set_render_border(scene, objs, margin_px=38, include_shadows=True)
        scene.render.border_max_x = 1.0
    else:
        set_render_border(scene, objs, margin_px=38, include_shadows=True)

    if wide:
        # The whole building, also what lies outside the scene: twice the view, same pixels.
        scene.camera.data.sensor_width *= 2
        scene.camera.data.shift_x -= 0.15
        scene.render.resolution_x *= 2
        scene.render.resolution_y *= 2
        scene.render.use_border = False

    target_dir = Path(out_dir) if out_dir else RAW_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    out_png = target_dir / f"{name}.png"
    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)

    dt = time.time() - t0
    bx0, bx1 = scene.render.border_min_x, scene.render.border_max_x
    by0, by1 = scene.render.border_min_y, scene.render.border_max_y
    pct = (bx1 - bx0) * (by1 - by0) * 100.0 if scene.render.use_border else 100.0
    print(f"[RENDER] {name:10s} -> {out_png.name}  ({dt:5.1f}s, border={pct:4.1f}%, samples={samples}, scale={res_scale})", flush=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    samples = 48
    threads = 4
    res_scale = 1.0
    out_dir = None
    wide = "--wide" in argv
    argv = [a for a in argv if a != "--wide"]
    targets = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--samples" and i + 1 < len(argv):
            samples = int(argv[i + 1])
            i += 2
        elif a == "--threads" and i + 1 < len(argv):
            threads = int(argv[i + 1])
            i += 2
        elif a == "--scale" and i + 1 < len(argv):
            res_scale = float(argv[i + 1])
            i += 2
        elif a == "--out" and i + 1 < len(argv):
            out_dir = argv[i + 1]
            i += 2
        elif a in STAGES:
            targets.extend(STAGES[a])
            i += 1
        elif a == "all":
            for st in ("stage1", "stage2", "stage3", "stage4"):
                targets.extend(STAGES[st])
            i += 1
        else:
            targets.append(a)
            i += 1

    if not targets:
        print("No layers specified. Pass stage1..stage4, all, or layer names.", flush=True)
        return

    t_all = time.time()
    for name in targets:
        render_layer(name, samples=samples, threads=threads, res_scale=res_scale, out_dir=out_dir, wide=wide)
    print(f"[DONE] Rendered {len(targets)} layers in {time.time() - t_all:.1f}s", flush=True)


if __name__ == "__main__":
    main()
