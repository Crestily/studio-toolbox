#!/usr/bin/env python3
"""scripts/ortho_sheet.py: render one scene at several near-orthographic cameras and glue a labelled sheet.

General: works for any scene module that exposes PARTS (render2 contract) and VIEWS = {name: cam}, where cam is
dict(pos, target, fov). Views are rendered at ONE scale - the same vertical framing for every view - so the four
pictures can be compared with each other. Clay only: one matte material, flat background, no bloom, no emission.

usage: python3 scripts/ortho_sheet.py scenes/foo.py out_prefix [W] [H] [--ss N] [--views side,front,top,tq]
writes out_prefix_<view>.png per view and out_prefix_sheet.png
"""
import sys, os, time, importlib.util
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes'), ROOT]

sp_file, prefix = sys.argv[1], sys.argv[2]
W = int(sys.argv[3]) if len(sys.argv) > 3 else 900
H = int(sys.argv[4]) if len(sys.argv) > 4 else 700
SS = int(sys.argv[sys.argv.index('--ss') + 1]) if '--ss' in sys.argv else 2
ONLY = sys.argv[sys.argv.index('--views') + 1].split(',') if '--views' in sys.argv else None

spec = importlib.util.spec_from_file_location('m', sp_file)
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
PARTS = m.PARTS
VIEWS = m.VIEWS
for _p in PARTS:
    _p['colors'] = (0.70, 0.70, 0.70)
    _p['emissive'] = 0.0
    _p['metal'] = 0.0
    for _k in ('icolors', 'iemissive'):
        _p.pop(_k, None)

import shade1
# PATH PIN (added when the coverage path became a default-able axis (c) change). Every number this file prints, or every
# picture it writes, is derived from a render, so the render path is NAMED here instead of inherited: when the default
# flips, these numbers stay where they were measured. Remove the pin deliberately, and re-measure if you do.
_pin_render_parts = shade1.render_parts
def _pinned_render_parts(*a, **k):
    k['subpixel_coverage'] = False
    return _pin_render_parts(*a, **k)
shade1.render_parts = _pinned_render_parts


names = [n for n in VIEWS if ONLY is None or n in ONLY]
os.makedirs(os.path.dirname(prefix) or '.', exist_ok=True)
imgs = []
for n in names:
    t = time.time()
    lin, hit = shade1.render_parts(PARTS, VIEWS[n], W, H, ss=SS, bg=(0.5, 0.5, 0.5), bloom=0.0, return_linear=True)
    img = np.clip(shade1.tonemap(lin, 1.0, 1.0), 0, 1)
    im = Image.fromarray((img * 255).astype(np.uint8))
    im.save('%s_%s.png' % (prefix, n))
    imgs.append((n, im))
    print('%-6s %.1f s  coverage %.3f' % (n, time.time() - t, float(hit.mean())), flush=True)

lab, pad = 22, 6
cols = 2 if len(imgs) > 1 else 1
rows = (len(imgs) + cols - 1) // cols
sheet = Image.new('RGB', (cols * (W + pad) + pad, rows * (H + lab + pad) + pad), (16, 16, 18))
dr = ImageDraw.Draw(sheet)
try:
    font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 14)
except Exception:
    font = ImageFont.load_default()
for i, (n, im) in enumerate(imgs):
    x = pad + (i % cols) * (W + pad); y = pad + (i // cols) * (H + lab + pad)
    dr.text((x + 4, y + 4), n, fill=(225, 225, 230), font=font)
    sheet.paste(im, (x, y + lab))
sheet.save('%s_sheet.png' % prefix)
print('sheet', sheet.size, '%s_sheet.png' % prefix)
