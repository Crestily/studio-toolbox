#!/usr/bin/env python3
"""Read the eye out of a render: how much of the aperture actually shows eyeball, and how much of that is
sclera. usage: python3 scripts/eye_read.py OUT.png az el dist [side]
Renders the face scene from a stated camera, then reads the vertex-id buffer and each globe vertex's colour
class (iris/pupil/sclera) so the sclera width can be quoted in millimetres against the aperture geometry."""
import os, sys, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/core', ROOT + '/scenes', ROOT]
os.environ['MSC_VIEW'] = 'front'
import skin_face as S, shade1, head_masses as HM
# PATH PIN: every number this file prints is derived from a render, so the render path is NAMED here, not inherited.
_pin_render_parts = shade1.render_parts
def _pinned_render_parts(*a, **k):
    k['subpixel_coverage'] = False
    return _pin_render_parts(*a, **k)
shade1.render_parts = _pinned_render_parts

from PIL import Image
from cam import _cam
OUT = sys.argv[1]; az = float(sys.argv[2]); el = float(sys.argv[3]); d = float(sys.argv[4])
SIDE = int(sys.argv[5]) if len(sys.argv) > 5 else 1
if '--faces' in sys.argv:            # skin from the mesh so shade1 resamples at the pixel rule (no speck field)
    _V, _F = S.R.V, S.R.F
    _fn = np.cross(_V[_F[:, 1]] - _V[_F[:, 0]], _V[_F[:, 2]] - _V[_F[:, 0]])
    _vn = np.zeros_like(_V)
    for _i in range(3):
        np.add.at(_vn, _F[:, _i], _fn)
    _vn /= np.maximum(np.linalg.norm(_vn, axis=1, keepdims=True), 1e-12)
    S.PARTS = [dict(verts=_V, faces=_F, normals=_vn, colors=(0.72, 0.60, 0.52), spacing=0.0010, rough=0.55)] + S.PARTS[1:]
W, H = 640, 480
c = np.array(HM.eye_center(SIDE)); tgt = (float(c[0]), -0.083, float(c[2]))
CAM = dict(pos=(tgt[0] + d * np.sin(az) * np.cos(el), tgt[1] - d * np.cos(az) * np.cos(el), tgt[2] + d * np.sin(el)), target=tgt, fov=26)
lin, hitm = shade1.render_parts(S.PARTS, CAM, W, H, ss=2, lights=S.LIGHTS, return_linear=True, bg=(0.5, 0.5, 0.5), bloom=0.0)
img = np.where(hitm[..., None], shade1.tonemap(lin, 1.0, 1.0), np.clip(lin, 0, 1))
Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).save(OUT)
lum = 0.2126 * img[..., 0] + 0.7152 * img[..., 1] + 0.0722 * img[..., 2]
Wf, Hf = W * 2, H * 2
zb = np.full((Hf, Wf), np.inf); vid = np.full((Hf, Wf), -1, np.int64); pid = np.full((Hf, Wf), -1, np.int64)
for k, p in enumerate(S.PARTS):
    z, v, _ = shade1.splat_cam(np.asarray(p['verts'], float), np.asarray(p['normals'], float), CAM, W, H, p.get('spacing', 0.001), 2)
    z = z.reshape(Hf, Wf); v = v.reshape(Hf, Wf); take = z < zb
    zb[take] = z[take]; vid[take] = v[take]; pid[take] = k
pos, fw, rt, up, sc = _cam(W, H, CAM['pos'], CAM['target'], CAM['fov'], CAM.get('up'))
scale = zb * sc / Hf * 1000.0                       # mm per output pixel at that depth
gi = 1 if SIDE == 1 else 2
gb = (pid == gi)
iris = np.zeros_like(gb); scl = np.zeros_like(gb)
if gb.any():
    cols = np.asarray(S.PARTS[gi]['colors'], float)
    for y in range(0, Hf):
        for x in np.nonzero(gb[y])[0]:
            cc = cols[vid[y, x]]
            if abs(cc[0] - 0.30) < 0.02 and abs(cc[1] - 0.20) < 0.02: iris[y, x] = True
            else: scl[y, x] = True
tot_globe = gb.sum() / 4.0
print('%s  az %.2f  globe px %6.0f  iris px %6.0f  sclera px %6.0f' % (OUT.split('/')[-1], az, tot_globe, iris.sum() / 4.0, scl.sum() / 4.0))
# horizontal runs through the eye centre row
best = int(np.argmax(gb.sum(1)))     # the row through the widest part of the visible globe
if best is not None:
    row_g = np.nonzero(gb[best])[0]
    if len(row_g):
        x0, x1 = row_g.min(), row_g.max()
        mmpp = float(np.median(scale[best, row_g]))
        irow = np.nonzero(iris[best])[0]
        print('   row %d: globe spans x %d..%d = %.1f mm; iris spans %s; sclera left %.1f mm, right %.1f mm (mm/px %.4f)'
              % (best // 2, x0 // 2, x1 // 2, (x1 - x0) / 2.0 * mmpp,
                 ('%.1f mm' % ((irow.max() - irow.min()) / 2.0 * mmpp)) if len(irow) else 'none visible',
                 ((irow.min() - x0) / 2.0 * mmpp) if len(irow) else float('nan'),
                 ((x1 - irow.max()) / 2.0 * mmpp) if len(irow) else float('nan'), mmpp))
# what occupies the aperture row: contiguous runs of part, in mm from the globe's left edge
    cls = np.where(pid[best] == gi, 'G', np.where(pid[best] == 0, 'S', '?'))
    runs, x = [], 0
    while x < len(cls):
        k = x
        while k + 1 < len(cls) and cls[k + 1] == cls[x]:
            k += 1
        if cls[x] != '?':
            runs.append('%s %.2f-%.2f' % (cls[x], (x - x0) / 2.0 * mmpp, (k - x0) / 2.0 * mmpp))
        x = k + 1
    print('   aperture row from the globe edge (mm): ' + ' | '.join(runs[:9]))
print('   geometry says: aperture 24.0 mm wide, iris 12.2 mm -> sclera 5.9 mm each side')
