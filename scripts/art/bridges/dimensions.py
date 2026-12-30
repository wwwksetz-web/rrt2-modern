"""Run headlessly with Blender -b -t 4 --python-exit-code 1 -P dimensions.py."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_bridges import BUILDERS, LAYERED, geometry, bay_length

for model in BUILDERS:
    for h in range(4 if model in LAYERED or model == 'arch' else 8):
        g = geometry(model, h)
        points = [v for (layer, _), part in g.parts.items() if layer != 'shadow' for v in part[0]]
        x, y, z = zip(*points)
        if model in LAYERED:
            assert max(map(abs, x)) <= (36 if model.endswith('2') else 22)
            assert min(z) >= -32 and max(z) <= 60
            length = 271 if h % 2 else 256
            assert any(layer == 'front' for layer, _ in g.parts)
        elif model.startswith('mast'):
            assert abs(max(z)-52) < .001
            continue
        else:
            assert max(map(abs, x)) <= 22 and min(z) >= -32
            length = bay_length(h)
        assert abs(min(y)+length/2) < .001 and abs(max(y)-length/2) < .001
        rails = g.parts['back', 'rail_head'][0]
        assert abs(max(p[2] for p in rails)-1.5) < .001
    print(model, 'dimensions checked')
