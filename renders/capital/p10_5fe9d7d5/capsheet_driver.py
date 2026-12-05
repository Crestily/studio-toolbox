#!/usr/bin/env python3
"""Four near-orthographic clay views of the 4.5 mm capital body + a labelled sheet.
Drives core/shade1.render_parts with the same render-path pin ortho_sheet.py uses
(subpixel_coverage=False), so the pixels come from the house renderer at house settings.
usage: python3 /tmp/capsheet.py NPZ OUTPREFIX [W H SS]
"""
import os, sys, time, hashlib, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = '/tmp/studio-toolbox'
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes'), ROOT]
import shade1

npz, prefix = sys.argv[1], sys.argv[2]
W = int(sys.argv[3]) if len(sys.argv) > 3 else 900
H = int(sys.argv[4]) if len(sys.argv) > 4 else 700
SS = int(sys.argv[5]) if len(sys.argv) > 5 else 2

z = np.load(npz)
V, F = np.asarray(z['V'], float), np.asarray(z['F'], np.int64)

tri = V[F]
n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
Nv = np.zeros_like(V)
for k in range(3):
    np.add.at(Nv, F[:, k], n)
ln = np.linalg.norm(Nv, axis=1, keepdims=True); ln[ln == 0] = 1.0
Nv /= ln

PARTS = [dict(verts=V, normals=Nv, colors=(0.72, 0.72, 0.72), rough=0.6, metal=0.0, faces=F)]
_pin = shade1.render_parts
def _pinned(*a, **k):
    k['subpixel_coverage'] = False
    return _pin(*a, **k)
shade1.render_parts = _pinned

bmin, bmax = V.min(0), V.max(0)
center = 0.5 * (bmin + bmax)
zc = float(bmax[2] - bmin[2]); rad = float(np.hypot(V[:, 0], V[:, 1]).max())
VH = 0.95 * max(zc, 2.0 * rad)
dist = 60.0
def ortho(direction, up=None):
    d = np.asarray(direction, float); d = d / np.linalg.norm(d)
    cam = dict(pos=tuple(center - d * dist), target=tuple(center),
               fov=float(np.degrees(2 * np.arctan(VH / (2 * dist)))))
    if up is not None:
        cam['up'] = tuple(up)
    return cam

VIEWS = dict(front=ortho((0, 1, 0)), side=ortho((1, 0, 0)),
             top=ortho((0, 0, -1), up=(0, 1, 0)), tq=ortho((0.10, 0.58, -0.20)))
try:
    font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 15)
    fontb = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 17)
except Exception:
    font = fontb = ImageFont.load_default()

margins = {}
for nm, cam in VIEWS.items():
    png = '%s_%s.png' % (prefix, nm)
    t = time.time()
    lin, hit = shade1.render_parts(PARTS, cam, W, H, ss=SS, bg=(0.5, 0.5, 0.5), bloom=0.0, return_linear=True)
    img = np.clip(shade1.tonemap(lin, 1.0, 1.0), 0, 1)
    Image.fromarray((img * 255).astype(np.uint8)).save(png)
    m = hit > 0.5
    rows = np.where(m.any(1))[0]; cols = np.where(m.any(0))[0]
    if len(rows) == 0:
        print('%s EMPTY' % nm); margins[nm] = dict(ok=False); continue
    mg = dict(left=int(cols[0]), right=int(W - 1 - cols[-1]), top=int(rows[0]), bottom=int(H - 1 - rows[-1]))
    mg['min'] = min(mg['left'], mg['right'], mg['top'], mg['bottom'])
    mg['ok'] = bool(mg['min'] >= 8)
    mg['rows'] = [int(rows[0]), int(rows[-1])]; mg['cols'] = [int(cols[0]), int(cols[-1])]
    mg['coverage'] = float(m.mean())
    margins[nm] = mg
    print('%-6s %5.1f s  coverage %.3f  margins L%d R%d T%d B%d  min %d px %s'
          % (nm, time.time() - t, mg['coverage'], mg['left'], mg['right'], mg['top'], mg['bottom'], mg['min'],
             'OK' if mg['ok'] else 'TOO TIGHT'), flush=True)
json.dump(dict(margins=margins, W=W, H=H, ss=SS, VH=VH, n_verts=int(len(V)), n_faces=int(len(F))),
          open(prefix + '_margins.json', 'w'), indent=1)
print('sha256', hashlib.sha256(open(npz, 'rb').read()).hexdigest())
