"""usage: [CLAY=1] python3 scripts/render_calla.py out.png view W H [ss]    view: front | three4 | side"""
import sys, os, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
import numpy as np
from PIL import Image
import shade1, calla as F
# PATH PIN (added when the coverage path became a default-able axis (c) change). Every number this file prints, or every
# picture it writes, is derived from a render, so the render path is NAMED here instead of inherited: when the default
# flips, these numbers stay where they were measured. Remove the pin deliberately, and re-measure if you do.
_pin_render_parts = shade1.render_parts
def _pinned_render_parts(*a, **k):
    k['subpixel_coverage'] = False
    return _pin_render_parts(*a, **k)
shade1.render_parts = _pinned_render_parts

out, view, W, H = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]); SS = int(sys.argv[5]) if len(sys.argv) > 5 else 2
pos = F.VIEWS[view]; t = time.time(); parts, sh = F.assemble(pos); print('build %.1fs pts %d' % (time.time() - t, sum(len(p['verts']) for p in parts)), flush=True)
cam = dict(pos=pos, target=F.TARGET, fov=40)
lin, hit = shade1.render_parts(parts, cam, W, H, ss=SS, lights=F.LIGHTS, return_linear=True, sky=F.ENV['sky'], ground=F.ENV['ground'], ao=0.5, bloom=0.0, wrap=0.5)
img = shade1.tonemap(lin, 1.0, 1.0)
bg = np.zeros((H, W, 3)) + 0.5
res = np.where(hit[..., None], img, bg); Image.fromarray((np.clip(res, 0, 1) * 255).astype(np.uint8)).save(out); print('saved', out)
