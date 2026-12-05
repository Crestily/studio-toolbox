"""Raw render: shade1 output only. No bloom, glow, motes, gradient, grade or vignette. Flat neutral background. mode: colour|clay"""
import sys, os, hashlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
import numpy as np
from PIL import Image
import shade1, flower_legend as F
# PATH PIN (added when the coverage path became a default-able axis (c) change). Every number this file prints, or every
# picture it writes, is derived from a render, so the render path is NAMED here instead of inherited: when the default
# flips, these numbers stay where they were measured. Remove the pin deliberately, and re-measure if you do.
_pin_render_parts = shade1.render_parts
def _pinned_render_parts(*a, **k):
    k['subpixel_coverage'] = False
    return _pin_render_parts(*a, **k)
shade1.render_parts = _pinned_render_parts

mode, pre = sys.argv[1], sys.argv[2]
NEUTRAL = [dict(dir=tuple(F.LIGHT), color=(1, 1, 1), intensity=1.0, shadow=True), dict(dir=(0.7, 0.55, 0.3), color=(1, 1, 1), intensity=0.35, shadow=False)]
W, H, SS, EXPO = 1200, 1450, 2, 1.2
parts, V = F.assemble(); parts = parts[:-1]            # drop the motes part
if mode == 'clay':
    for p in parts:
        n = len(p['verts']); p['colors'] = np.full((n, 3), 0.72); p['emissive'] = np.zeros((n, 3))
lin, hit = shade1.render_parts(parts, F.CAM, W, H, ss=SS, lights=NEUTRAL, return_linear=True, sky=(0.55, 0.55, 0.55), ground=(0.35, 0.35, 0.35), ao=0.5, bloom=0.0, wrap=0.5)
img = shade1.tonemap(lin, EXPO, 1.0)
out = np.where(hit[..., None], img, np.array([0.5, 0.5, 0.5]))
tmp = pre + '_tmp.png'; Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)).save(tmp)
h = hashlib.sha256(open(tmp, 'rb').read()).hexdigest()[:8]; fn = '%s_%s.png' % (pre, h); os.rename(tmp, fn); print(fn)
