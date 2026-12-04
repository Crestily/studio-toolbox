import sys, os, numpy as np
sys.path[:0] = ['core', 'scenes', '.']
os.environ['MSC_VIEW'] = 'front'
import skin_face as S, shade1, head_masses as HM
from cam import _cam
V, F = S.R.V, S.R.F
fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
vn = np.zeros_like(V)
for i in range(3):
    np.add.at(vn, F[:, i], fn)
vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
P = [dict(verts=V, faces=F, normals=vn, colors=(0.72, 0.60, 0.52), spacing=0.0010, rough=0.55)] + S.PARTS[1:]
c = np.array(HM.eye_center(1)); tgt = (float(c[0]), -0.083, float(c[2]))
CAM = dict(pos=(tgt[0], tgt[1] - 0.13, tgt[2] + 0.0078), target=tgt, fov=26)
W, H = 640, 480; Wf, Hf = W * 2, H * 2
zb = np.full((Hf, Wf), np.inf); vid = np.full((Hf, Wf), -1, np.int64); pid = np.full((Hf, Wf), -1, np.int64)
for k, p in enumerate(P):
    z, v, _ = shade1.splat_cam(np.asarray(p['verts'], float), np.asarray(p['normals'], float), CAM, W, H, p.get('spacing', 0.001), 2)
    z = z.reshape(Hf, Wf); v = v.reshape(Hf, Wf); t = z < zb
    zb[t] = z[t]; vid[t] = v[t]; pid[t] = k
row = int(np.argmax((pid == 1).sum(1)))
mmpp = float(np.median(zb[row][pid[row] >= 0])) * (np.median(zb[row][pid[row] >= 0]) * 0 + 1) * 0
pos, fw, rt, up, sc = _cam(W, H, CAM['pos'], CAM['target'], CAM['fov'], CAM.get('up'))
mmpp = float(np.median(zb[row][pid[row] >= 0])) * sc / Hf * 1000
print('row %d, mm/px %.4f, eye centre x 31 mm' % (row, mmpp))
print('  px   part  vertex x (mm)  y (mm)   screen x (mm)')
xs = np.nonzero(pid[row] >= 0)[0]
for x in range(int(xs.min()), int(xs.max()) + 1, 16):
    k = pid[row, x]
    if k < 0:
        continue
    vp = np.asarray(P[k]['verts'][vid[row, x]], float) * 1e3
    print('  %4d  %2d   %8.2f   %8.2f   %8.1f' % (x, k, vp[0], vp[1], 31.0 + (x - Wf / 2) * mmpp))
