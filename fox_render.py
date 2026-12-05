import sys, os, time, numpy as np
sys.path[:0] = ['/tmp/tb/core']
import shade1
# PATH PIN (added when the coverage path became a default-able axis (c) change). Every number this file prints, or every
# picture it writes, is derived from a render, so the render path is NAMED here instead of inherited: when the default
# flips, these numbers stay where they were measured. Remove the pin deliberately, and re-measure if you do.
_pin_render_parts = shade1.render_parts
def _pinned_render_parts(*a, **k):
    k['subpixel_coverage'] = False
    return _pin_render_parts(*a, **k)
shade1.render_parts = _pinned_render_parts

from PIL import Image
prefix, W, H = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
d = np.load('/tmp/tb/out/fox_%s.npz' % prefix)
P, N, C, sp = d['P'], d['N'], d['C'], float(d['sp'])
# ground: flat disc of points, soft fall-off colour
rng = np.random.default_rng(1)
g = 0.008
r = 1.7 * np.sqrt(rng.random(int(np.pi*1.7**2/g**2)))
a = rng.random(len(r)) * 2 * np.pi
G = np.stack([0.0 + r*np.cos(a), r*np.sin(a), np.full(len(r), -0.002)], 1)
GC = np.broadcast_to(np.array([0.34, 0.36, 0.25]), G.shape) * (0.9 + 0.2*rng.random(len(r)))[:, None]
parts = [dict(verts=P, normals=N, colors=C, rough=0.85, spacing=sp*1.0),
         dict(verts=G, normals=np.tile([0, 0, 1.0], (len(G), 1)), colors=GC, rough=0.95, spacing=g)]
cam = dict(pos=(1.15, -1.25, 0.62), target=(0.02, 0.0, 0.29), fov=float(os.environ.get('FOV', 30)))
lights = [dict(dir=(0.5, -0.6, 0.65), color=(1.0, 0.95, 0.88), intensity=1.15, shadow=True),
          dict(dir=(-0.6, 0.5, 0.35), color=(0.55, 0.65, 0.9), intensity=0.3, shadow=False)]
t = time.time()
img = shade1.render_parts(parts, cam, W, H, ss=int(os.environ.get('SS', 2)), lights=lights, exposure=float(os.environ.get('EXP', 1.0)),
                          sky=(0.72, 0.78, 0.86), ground=(0.4, 0.38, 0.3), bg=(0.80, 0.84, 0.88))
Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).save('/tmp/tb/out/fox_%s.png' % prefix)
print('render %.0fs' % (time.time() - t))
