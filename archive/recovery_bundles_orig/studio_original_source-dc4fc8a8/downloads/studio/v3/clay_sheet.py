# clay_sheet: structure-only views. One matte material for every part, near-orthographic
# cameras, so the body shape is what you judge. No paint, no trim colour, no lamp glow.
# usage: python3 clay_sheet.py outdir [W] [H] [passes]
import sys, os, time
import numpy as np
from car_scene import *
from core7 import *

outdir = sys.argv[1]; W = int(sys.argv[2]) if len(sys.argv) > 2 else 640
H = int(sys.argv[3]) if len(sys.argv) > 3 else 360
passes = int(sys.argv[4]) if len(sys.argv) > 4 else 1
os.makedirs(outdir, exist_ok=True)

CLAY = plastic((0.33, 0.33, 0.345), rough=0.42)
clay_objs = [Obj(o.name, o.sdf, CLAY, []) for o in objs]
clay = Scene3(clay_objs, lights)


def ortho_cam(center, direction, height_m, dist=60.0):
    """Near-orthographic camera: a long lens from far away, framed to `height_m`."""
    fw = vnorm(np.array(direction, float))
    pos = np.array(center, float) - fw * dist
    fov = np.degrees(2 * np.arctan(height_m / (2 * dist)))
    return dict(pos=tuple(pos), target=tuple(np.array(center, float)), fov=float(fov))


views = {
    'side':   ortho_cam((0.0, 0, 0.72), (0, 1, 0), 1.85),
    'front':  ortho_cam((0.0, 0, 0.72), (-1, 0, 0), 1.85),
    'rear':   ortho_cam((0.0, 0, 0.72), (1, 0, 0), 1.85),
    'top':    ortho_cam((0.0, 0, 0.72), (0, 0, -1), 5.2),
    'front34': ortho_cam((0.0, 0, 0.70), (-0.75, 0.62, -0.18), 4.9),
}

for name, cam in views.items():
    t0 = time.time()
    acc = np.zeros((H * W, 3))
    for k in range(passes):
        offs = [(0.0, 0.0), (0.5, 0.5), (0.5, 0.0), (0.0, 0.5)][k % 4]
        acc += np.minimum(clay.render(W, H, cam, np.array(offs) - 0.5, seed=k), 60.0)
    hdr = (acc / passes).reshape(H, W, 3)
    np.save(f'{outdir}/{name}.hdr.npy', hdr.astype('float32'))
    develop3(hdr, f'{outdir}/{name}.png', 0.5, 0.05, 0.0, cam['fov'])
    print(name, round(time.time() - t0), 's', flush=True)

print('TOOLS', tool_report())
