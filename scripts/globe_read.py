"""Globe alone, front view: how wide does the iris read on screen against its 12.22 mm mesh size?"""
import sys, os, numpy as np
sys.path[:0] = ['core', 'scenes', '.']
os.environ['MSC_VIEW'] = 'front'
import skin_face as S, shade1, head_masses as HM
c = np.array(HM.eye_center(1)); tgt = (float(c[0]), -0.083, float(c[2]))
CAM = dict(pos=(tgt[0], tgt[1] - 0.13, tgt[2] + 0.0078), target=tgt, fov=26)
W, H = 640, 480; Wf, Hf = W * 2, H * 2
for tag, parts in (('globe only', S.PARTS[1:2]), ('skin + globe', S.PARTS)):
    zb = np.full((Hf, Wf), np.inf); vid = np.full((Hf, Wf), -1, np.int64); pid = np.full((Hf, Wf), -1, np.int64)
    for k, p in enumerate(parts):
        z, v, _ = shade1.splat_cam(np.asarray(p['verts'], float), np.asarray(p['normals'], float), CAM, W, H, p.get('spacing', 0.001), 2)
        z = z.reshape(Hf, Wf); v = v.reshape(Hf, Wf); t = z < zb
        zb[t] = z[t]; vid[t] = v[t]; pid[t] = k
    gi = 0 if tag == 'globe only' else 1
    cols = np.asarray(parts[gi]['colors'], float)
    gb = pid == gi
    iris = np.zeros_like(gb); pup = np.zeros_like(gb)
    ys, xs = np.nonzero(gb)
    for y, x in zip(ys, xs):
        cc = cols[vid[y, x]]
        if cc[0] < 0.1:
            pup[y, x] = True
        elif abs(cc[0] - 0.30) < 0.02 and abs(cc[1] - 0.20) < 0.02:
            iris[y, x] = True
    mmpp = float(np.median(zb[gb])) * 1.0
    from cam import _cam
    pos, fw, rt, up, sc = _cam(W, H, CAM['pos'], CAM['target'], CAM['fov'], CAM.get('up'))
    mmpp = float(np.median(zb[gb])) * sc / Hf * 1000
    def span(m):
        yy, xx = np.nonzero(m)
        return (xx.max() - xx.min()) / 2.0 * mmpp if len(xx) else float('nan')
    print('%-12s globe %6.1f mm on screen (world %.1f) | iris %5.2f mm | pupil %5.2f mm | iris/globe %.2f'
          % (tag, span(gb), (parts[gi]['verts'][:, 0].max() - parts[gi]['verts'][:, 0].min()) * 1e3,
             span(iris), span(pup), span(iris) / max(span(gb), 1e-9)))
