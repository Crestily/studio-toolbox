# Same X-braced facade block built three ways, one camera, one light, one scorer. Numbers only.
# python3 scenes/surf1_vs_bldg.py out.png
import sys, os, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np
from PIL import Image, ImageDraw
import surf1 as S, adv1
from surf_view import render
from core12 import mesh_extract
out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/surf1_vs_bldg.png'
O = np.array([0, 0, 0.0]); U = np.array([12.0, 0, 0]); Vv = np.array([0, 0, 9.0]); NU, NV = 4, 3
W, D = 0.12, 0.25; FACE = np.array([0, 1.0, 0])
segs = []
for i in range(NU + 1): a = O + U * i / NU; segs.append((a, a + Vv))
for j in range(NV + 1): a = O + Vv * j / NV; segs.append((a, a + U))
for i in range(NU):
    for j in range(NV):
        a = O + U * i / NU + Vv * j / NV; b = O + U * (i + 1) / NU + Vv * (j + 1) / NV
        c = O + U * i / NU + Vv * (j + 1) / NV; d = O + U * (i + 1) / NU + Vv * j / NV
        segs += [(a, b), (c, d)]
print(len(segs), 'members')
res = []
# A. field route: bars as a distance field, extracted at a cell, then snap_features
def sdf(P):
    P = np.asarray(P, float); best = np.full(len(P), 1e9)
    for a, b in segs:
        ab = b - a; t = np.clip(((P - a) @ ab) / (ab @ ab), 0, 1); q = a + t[:, None] * ab
        dxz = np.hypot(P[:, 0] - q[:, 0], P[:, 2] - q[:, 2])
        # rectangular section: across-face half width W/2 measured perpendicular to the member, half depth D/2 along y
        perp = np.cross(ab / np.linalg.norm(ab), FACE); dw = np.abs((P - q) @ perp) - W / 2; dd = np.abs(P[:, 1]) - D / 2
        best = np.minimum(best, np.maximum(dw, dd))
    return best
t = time.time(); CELL = 0.10
vA, fA, _ = mesh_extract(sdf, (-0.5, -0.4, -0.5), (12.5, 0.4, 9.5), h=CELL)
bA = time.time() - t; t = time.time(); vA2 = S.snap_features(vA, fA, sdf, angle=25, iters=2); bA2 = time.time() - t
res.append(('A field route, cell %.2f m' % CELL, vA, fA, bA)); res.append(('A+ same, snap_features', vA2, fA, bA + bA2))
# B. current mesh-space pipeline (adv1.square_bars)
t = time.time(); vB, fB = adv1.square_bars(segs, W, D, FACE, step=0.5); res.append(('B adv1 square_bars', vB, fB, time.time() - t))
# C1. kernel, same plain rectangle section
rect = np.array([[-D / 2, -W / 2], [D / 2, -W / 2], [D / 2, W / 2], [-D / 2, W / 2]], float)
def kernel(section, scale=1.0, n=16, st=10):
    parts = []
    for a, b in segs: parts.append(S.sweep([a, b], section, scale=scale, stations=st, n=n, samples=1, up=FACE))
    return S.merge(*parts)
t = time.time(); vC, fC = kernel(S.resample_loop(rect, 64) , n=64, st=4); res.append(('C1 kernel sweep, same section', vC, fC, time.time() - t))
# C2. kernel, section the field/flat route cannot give: filleted (superellipse) section, bars swell toward the nodes
sec2 = S.superellipse(48, D / 2, W / 2, 6.0)
t = time.time(); vD, fD = kernel(sec2, scale=lambda s: 1.0 + 0.9 * (2 * s - 1) ** 4, n=48, st=14); res.append(('C2 kernel: filleted, node swell', vD, fD, time.time() - t))

# scorer: front orthographic silhouette IoU against the ideal bars, plus triangle count and build time
PX = 80; Wp, Hp = int(13 * PX), int(10.2 * PX)
def mask_mesh(V, F):
    im = Image.new('L', (Wp, Hp), 0); d = ImageDraw.Draw(im); T = S.tri(F)
    P = np.stack([(V[:, 0] + 0.5) * PX, Hp - (V[:, 2] + 0.6) * PX], 1)
    for t in T: d.polygon([tuple(P[k]) for k in t], fill=255)
    return np.array(im) > 0
ideal = Image.new('L', (Wp, Hp), 0); di = ImageDraw.Draw(ideal)
for a, b in segs:
    ab = (b - a)[[0, 2]]; nrm = np.array([-ab[1], ab[0]]) / np.linalg.norm(ab) * W / 2; A_ = a[[0, 2]]; B_ = b[[0, 2]]
    pts = [A_ + nrm, B_ + nrm, B_ - nrm, A_ - nrm]
    di.polygon([((p[0] + 0.5) * PX, Hp - (p[1] + 0.6) * PX) for p in pts], fill=255)
ideal = np.array(ideal) > 0
tiles = []
cam = dict(az=18, el=14, fov=26, target=(6, 0, 4.5), dist=34, ss=1, size=(640, 520))
for nm, V, F, bt in res:
    m = mask_mesh(V, F); iou = (m & ideal).sum() / max(1, (m | ideal).sum())
    # edge crispness: 1 - mean |sdf| / half width, using the true field as the judge
    err = np.abs(sdf(V[::7])).mean()
    print('%-34s tris %7d  build %5.2fs  silhouette IoU %.3f  mean |field| on verts %.4f' % (nm, len(S.tri(F)), bt, iou, err))
    tiles.append((nm, render(V, F, color=(0.72, 0.72, 0.74), **cam), len(S.tri(F)), bt, iou))
w, h = 640, 520; sheet = Image.new('RGB', (w * 3, (h + 40) * 2), (255, 255, 255)); dr = ImageDraw.Draw(sheet)
for k, (nm, im, nt, bt, iou) in enumerate(tiles):
    x, y = (k % 3) * w, (k // 3) * (h + 40); sheet.paste(Image.fromarray(im), (x, y + 40))
    dr.text((x + 8, y + 6), nm, fill=(0, 0, 0)); dr.text((x + 8, y + 22), '%d tris | build %.2fs | silhouette IoU %.3f' % (nt, bt, iou), fill=(0, 0, 0))
sheet.save(out); print('saved', out)
