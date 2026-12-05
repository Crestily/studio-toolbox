"""Render a scene module's parts: shape only. Flat neutral background, flat neutral ambient (sky = ground), two lights, no bloom, no haze, no vignette.
Usage: python3 scripts/render_parts.py <scene_module> <view> <out.png> [W H SS] [--clay]
The scene module provides assemble(cam_pos, clay) -> (parts, names, info), cams() -> {view: cam}, LIGHTS."""
import sys, os, time, importlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
import numpy as np
from PIL import Image
import shade1
# PATH PIN (added when the coverage path became a default-able axis (c) change). Every number this file prints, or every
# picture it writes, is derived from a render, so the render path is NAMED here instead of inherited: when the default
# flips, these numbers stay where they were measured. Remove the pin deliberately, and re-measure if you do.
_pin_render_parts = shade1.render_parts
def _pinned_render_parts(*a, **k):
    k['subpixel_coverage'] = False
    return _pin_render_parts(*a, **k)
shade1.render_parts = _pinned_render_parts

a = [x for x in sys.argv[1:] if not x.startswith('--')]; clay = '--clay' in sys.argv
S = importlib.import_module(a[0]); view = a[1]; out = a[2]
W = int(a[3]) if len(a) > 3 else 900; H = int(a[4]) if len(a) > 4 else 900; SS = int(a[5]) if len(a) > 5 else 2
cam = S.cams()[view]
t = time.time(); parts, names, info = S.assemble(cam['pos'], clay=clay)
print('build %.1fs' % (time.time() - t), {k: round(v, 1) for k, v in info['timings'].items()}, 'pts', sum(len(p['verts']) for p in parts), flush=True)
GREY = (0.5, 0.5, 0.5)
t = time.time()
lin, hit = shade1.render_parts(parts, cam, W, H, ss=SS, lights=S.LIGHTS, return_linear=True, sky=GREY, ground=GREY, ao=0.5, bloom=0.0, wrap=0.5, tile_rows=int(os.environ.get("TILE", 256)))
print('render %.1fs' % (time.time() - t), flush=True)
img = shade1.tonemap(lin, 1.0, 1.0)
bg = np.full((H, W, 3), 0.55)
res = np.where(hit[..., None], img, bg)
Image.fromarray((np.clip(res, 0, 1) * 255).astype(np.uint8)).save(out); print('saved', out)
