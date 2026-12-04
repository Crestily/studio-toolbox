# splat_scene: renders the same car with the splat pipeline instead of ray marching.
# usage: python3 splat_scene.py W H out.png [levels] [coarse]
import sys, os, json, time
import numpy as np
from car_scene import *
from core6 import *

W, H, path = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
levels = int(sys.argv[4]) if len(sys.argv) > 4 else 3
coarse = float(sys.argv[5]) if len(sys.argv) > 5 else 0.06
cam = dict(pos=(5.1, -5.0, 1.45), target=(0.05, 0.0, 0.58), fov=29)
if os.environ.get('CAM'): cam.update(json.loads(os.environ['CAM']))

t0 = time.time()
# 1. surface points from the SDF
P = sdf_points(scene.sdf, scene.bmin, scene.bmax, coarse=coarse, levels=levels, eps=0.004)
h = coarse / (2 ** levels)
print('points', len(P), 'spacing', round(h, 4), round(time.time() - t0), 's', flush=True)

# 2. normals and shading at the points (depth=1: no shadow/AO rays, that is the point of splats)
N = scene.normal(P); print('normals', round(time.time() - t0), 's', flush=True)
pos = np.array(cam['pos'], float); V = vnorm(pos[None] - P)
C = scene.shade(P, N, V, depth=1); print('shaded', round(time.time() - t0), 's', flush=True)

# 3. splat with depth test
img, alpha, zbuf = splat_buffer(P, C, cam, W, H, spacing=h * 1.0, radius_scale=1.7)
print('splatted', round(time.time() - t0), 's holes', round(coverage_holes(alpha), 4), flush=True)

# 4. background: the same studio floor and wall, car removed but its shadow kept
bg = Scene3([], lights)
bg.sdf = lambda Q: scene.sdf(Q); bg.bmin, bg.bmax = scene.bmin, scene.bmax
bgimg = bg.render(W, H, cam, np.zeros(2))
out = composite(bgimg, img, alpha)
np.save(path + '.hdr.npy', out.astype('float32'))
develop3(out, path, 0.6, 0.2, 0.012, 26)
print('done', round(time.time() - t0), 's', 'TOOLS', tool_report())
