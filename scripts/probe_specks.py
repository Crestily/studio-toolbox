#!/usr/bin/env python3
"""scripts/probe_specks.py VIEW OUT.png [W H]
Renders the face scene through the shade1 pipeline, then reads the same frame's vertex-id buffer
(core/shade1.splat_cam) and reports, for every dark pixel cluster, which PART and which source
vertex produced it, that vertex's position and its facing to the camera, and (for skin) the
smallest incident triangle area at the nearest mesh vertex. Purpose: decide whether a dark speck
is geometry (a real groove, a sliver, a hole) or the renderer drawing a back-facing splat.
VIEW: side | below"""
import os, sys
import numpy as np
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/core', ROOT + '/scenes', ROOT]
VIEW = sys.argv[1] if len(sys.argv) > 1 else 'side'
OUT = sys.argv[2] if len(sys.argv) > 2 else '/tmp/probe.png'
W = int(sys.argv[3]) if len(sys.argv) > 3 else 600
H = int(sys.argv[4]) if len(sys.argv) > 4 else 480
os.environ['MSC_VIEW'] = {'side': 'side', 'pass': 'side'}.get(VIEW, 'front')
import skin_face as S
import shade1
# PATH PIN (added when the coverage path became a default-able axis (c) change). Every number this file prints, or every
# picture it writes, is derived from a render, so the render path is NAMED here instead of inherited: when the default
# flips, these numbers stay where they were measured. Remove the pin deliberately, and re-measure if you do.
_pin_render_parts = shade1.render_parts
def _pinned_render_parts(*a, **k):
    k['subpixel_coverage'] = False
    return _pin_render_parts(*a, **k)
shade1.render_parts = _pinned_render_parts

import numpy as _np
from cam import _cam

PARTS = S.PARTS
if '--resample' in sys.argv:          # feed the mesh (verts+faces) so shade1 resamples at the pixel rule
    _V, _F = S.R.V, S.R.F
    _fn = _np.cross(_V[_F[:, 1]] - _V[_F[:, 0]], _V[_F[:, 2]] - _V[_F[:, 0]])
    _vn = _np.zeros_like(_V)
    for _i in range(3):
        _np.add.at(_vn, _F[:, _i], _fn)
    _vn /= _np.maximum(_np.linalg.norm(_vn, axis=1, keepdims=True), 1e-12)
    PARTS = [dict(verts=_V, faces=_F, normals=_vn, colors=(0.72, 0.60, 0.52), spacing=0.0010, rough=0.55)] + PARTS[1:]
if VIEW == 'side':
    CAM = dict(pos=(0.28 * _np.sin(1.45), -0.28 * _np.cos(1.45), 0.02), target=(0, -0.085, -0.005), fov=24)
elif VIEW == 'pass':                       # the pass-16 side camera, 600x600: 0.5 mm/px
    CAM = dict(pos=(0.62 * _np.sin(1.45), -0.62 * _np.cos(1.45), 0.62 * 0.05), target=(0, -0.01, 0.0), fov=22)
else:
    CAM = dict(pos=(0.0, -0.22, -0.34), target=(0, -0.055, -0.015), fov=30)

lin, hitm = shade1.render_parts(PARTS, CAM, W, H, ss=2, lights=S.LIGHTS, return_linear=True,
                                bg=(0.5, 0.5, 0.5), bloom=0.0)
img = shade1.tonemap(lin, 1.0, 1.0)
img = _np.where(hitm[..., None], img, _np.clip(lin, 0, 1))
from PIL import Image
Image.fromarray((_np.clip(img, 0, 1) * 255).astype(_np.uint8)).save(OUT)
lum = 0.2126 * img[..., 0] + 0.7152 * img[..., 1] + 0.0722 * img[..., 2]

# --- id buffer from the same camera, per part so the part index is known ---
pos, fw, rt, up, sc = _cam(W, H, CAM['pos'], CAM['target'], CAM['fov'], CAM.get('up'))
Wf, Hf = W * 2, H * 2
zb = _np.full((Hf, Wf), _np.inf)
vid = _np.full((Hf, Wf), -1, _np.int64)
pid = _np.full((Hf, Wf), -1, _np.int64)
for k, p in enumerate(PARTS):
    z, v, _cp = shade1.splat_cam(_np.asarray(p['verts'], float), _np.asarray(p['normals'], float),
                            CAM, W, H, p.get('spacing', 0.001), 2)
    z = z.reshape(Hf, Wf); v = v.reshape(Hf, Wf)
    take = z < zb
    zb[take] = z[take]; vid[take] = v[take]; pid[take] = k
V = S.R.V; F = S.R.F
from scipy.spatial import cKDTree
kd = cKDTree(V)
fv = V[F]
farea = 0.5 * _np.linalg.norm(_np.cross(fv[:, 1] - fv[:, 0], fv[:, 2] - fv[:, 0]), axis=1)
inc = [[] for _ in range(len(V))]
for i, f in enumerate(F):
    for j in f:
        inc[j].append(i)

if '--margin' in sys.argv:                     # local contrast, the threshold the eye uses
    _m = float(sys.argv[sys.argv.index('--margin') + 1])
    dark = hitm & (ndimage.median_filter(lum, size=9) - lum > _m)
else:
    dark = (lum < 0.22) & hitm
lab, n = ndimage.label(dark)
print('frame %s  dark pixels %d  clusters %d  dark fraction %.4f' % (VIEW, dark.sum(), n, dark.sum() / max(1, hitm.sum())))
print('size  px(x,y)      part  vertex        pos mm                     n.cam  min-tri-mm2  incident')
order = _np.argsort(-ndimage.sum(dark, lab, range(1, n + 1)))
for ci in order[:14]:
    k = ci + 1
    m = lab == k
    cnt = int(m.sum())
    if cnt < 2:
        continue
    ys, xs = _np.nonzero(m)
    y0, x0 = int(_np.median(ys)), int(_np.median(xs))
    p_k = int(pid[y0 * 2, x0 * 2]) if pid[y0 * 2, x0 * 2] >= 0 else -1
    v_k = int(vid[y0 * 2, x0 * 2]) if vid[y0 * 2, x0 * 2] >= 0 else -1
    if p_k < 0 or v_k < 0:
        print('%4d  (%4d,%4d)  no id' % (cnt, x0, y0)); continue
    vp = _np.asarray(PARTS[p_k]['verts'][v_k], float)
    nn = _np.asarray(PARTS[p_k]['normals'][v_k], float)
    toc = _np.asarray(CAM['pos'], float) - vp; toc /= _np.linalg.norm(toc)
    if p_k == 0:
        _, mv = kd.query(vp)
        a = farea[inc[mv]]
        tri = '%.5f' % (a.min() * 1e6) if len(a) else 'n/a'
        ni = len(a)
    else:
        tri, ni = '(globe)', 0
    print('%4d  (%4d,%4d)  %4d  %6d  %8.2f %8.2f %8.2f  %+.2f  %11s  %d'
          % (cnt, x0, y0, p_k, v_k, vp[0] * 1e3, vp[1] * 1e3, vp[2] * 1e3, float(nn @ toc), tri, ni))
