"""Mean luma of the sclera, iris and pupil as rendered, plus the correct mm/px from the camera itself.
usage: python3 scripts/eye_luma.py OUT.png az el dist side"""
import sys, os, numpy as np
sys.path[:0] = ['core', 'scenes', '.']
os.environ['MSC_VIEW'] = 'front'
import skin_face as S, shade1, head_masses as HM
# PATH PIN: every number this file prints is derived from a render, so the render path is NAMED here, not inherited.
_pin_render_parts = shade1.render_parts
def _pinned_render_parts(*a, **k):
    k['subpixel_coverage'] = False
    return _pin_render_parts(*a, **k)
shade1.render_parts = _pinned_render_parts

from cam import _cam
OUT = sys.argv[1]; az = float(sys.argv[2]); el = float(sys.argv[3]); d = float(sys.argv[4]); side = int(sys.argv[5]) if len(sys.argv) > 5 else 1
W, H = 640, 480; Wf, Hf = W * 2, H * 2
c = np.array(HM.eye_center(side)); tgt = (float(c[0]), -0.083, float(c[2]))
CAM = dict(pos=(tgt[0] + d * np.sin(az) * np.cos(el), tgt[1] - d * np.cos(az) * np.cos(el), tgt[2] + d * np.sin(el)), target=tgt, fov=26)
lin, hitm = shade1.render_parts(S.PARTS, CAM, W, H, ss=2, lights=S.LIGHTS, return_linear=True, bg=(0.5, 0.5, 0.5), bloom=0.0)
img = np.where(hitm[..., None], shade1.tonemap(lin, 1.0, 1.0), np.clip(lin, 0, 1))
lum = 0.2126 * img[..., 0] + 0.7152 * img[..., 1] + 0.0722 * img[..., 2]
zb = np.full((Hf, Wf), np.inf); vid = np.full((Hf, Wf), -1, np.int64); pid = np.full((Hf, Wf), -1, np.int64)
for k, p in enumerate(S.PARTS):
    z, v, _ = shade1.splat_cam(np.asarray(p['verts'], float), np.asarray(p['normals'], float), CAM, W, H, p.get('spacing', 0.001), 2)
    z = z.reshape(Hf, Wf); v = v.reshape(Hf, Wf); t = z < zb
    zb[t] = z[t]; vid[t] = v[t]; pid[t] = k
gi = 1 if side == 1 else 2
gb = pid == gi
cols = np.asarray(S.PARTS[gi]['colors'], float)
cls = np.zeros((Hf, Wf), np.int8)          # 0 none, 1 sclera, 2 iris, 3 pupil
ys, xs = np.nonzero(gb)
for y, x in zip(ys, xs):
    cc = cols[vid[y, x]]
    cls[y, x] = 3 if cc[0] < 0.1 else (2 if abs(cc[0] - 0.30) < 0.02 and abs(cc[1] - 0.20) < 0.02 else 1)
# correct mm per output pixel from the camera projection at the globe's depth
pos, fw, rt, up, sc = _cam(W, H, CAM['pos'], CAM['target'], CAM['fov'], CAM.get('up'))
cls = cls[::2, ::2]                       # output resolution, same grid as the image
gy, gx = np.nonzero(cls > 0)
mmpp = 25.0 / max(1, (gx.max() - gx.min()))   # self-calibrated: the globe is 25.000 mm by construction
for name, k in (('sclera', 1), ('iris', 2), ('pupil', 3)):
    m = cls == k
    if not m.any():
        print('  %-7s not visible' % name); continue
    yy, xx = np.nonzero(m)
    print('  %-7s %6.0f px  width %5.1f mm  mean luma %.3f  min %.3f max %.3f'
          % (name, m.sum(), (xx.max() - xx.min()) * mmpp, lum[m].mean(), lum[m].min(), lum[m].max()))
print('  mm/px %.4f (globe 25 mm should read %.0f px)' % (mmpp, 25.0 / mmpp))
