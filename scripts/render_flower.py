import sys, os, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
import numpy as np
from PIL import Image
from scipy import ndimage
import shade1, flower_legend as F
# PATH PIN (added when the coverage path became a default-able axis (c) change). Every number this file prints, or every
# picture it writes, is derived from a render, so the render path is NAMED here instead of inherited: when the default
# flips, these numbers stay where they were measured. Remove the pin deliberately, and re-measure if you do.
_pin_render_parts = shade1.render_parts
def _pinned_render_parts(*a, **k):
    k['subpixel_coverage'] = False
    return _pin_render_parts(*a, **k)
shade1.render_parts = _pinned_render_parts

W, H = int(sys.argv[2]), int(sys.argv[3]); SS = int(sys.argv[4]) if len(sys.argv) > 4 else 2
EXPO = float(sys.argv[5]) if len(sys.argv) > 5 else 1.0
t = time.time(); parts, V = F.assemble(); print('build %.1fs pts %d' % (time.time() - t, sum(len(p['verts']) for p in parts)), flush=True)
t = time.time()
lin, hit = shade1.render_parts(parts, F.CAM, W, H, ss=SS, lights=F.LIGHTS, return_linear=True, sky=F.ENV['sky'], ground=F.ENV['ground'], ao=0.5, bloom=0.0, wrap=0.5)
print('render %.1fs' % (time.time() - t), flush=True)
img = shade1.tonemap(lin, EXPO, 1.0)
# background: vertical gradient with a halo behind the bloom, then a bloom of the bright foreground
yy, xx = np.mgrid[0:H, 0:W].astype(float)
cx, cy = W * 0.5, H * 0.44
d = np.hypot((xx - cx) / W, (yy - cy) / H * 0.8)
bg = np.zeros((H, W, 3)); top = np.array([0.012, 0.015, 0.045]); bot = np.array([0.03, 0.02, 0.05])
g = (yy / H)[..., None]; bg = top * (1 - g) + bot * g
bg += np.exp(-(d / 0.30) ** 2)[..., None] * np.array([0.20, 0.10, 0.20]) * 0.9
bg *= (1 - 0.6 * np.clip((d - 0.35) / 0.6, 0, 1))[..., None]
out = np.where(hit[..., None], img, bg)
bright = np.clip(out - 0.62, 0, None)
bl = sum(ndimage.gaussian_filter(bright, (s, s, 0)) * w for s, w in ((H * 0.006, 0.5), (H * 0.02, 0.35), (H * 0.06, 0.3)))
out = np.clip(out + bl * 0.9, 0, 1)
Image.fromarray((out * 255).astype(np.uint8)).save(sys.argv[1]); print('saved', sys.argv[1])
