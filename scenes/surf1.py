# Surface kernel proof sheet. Numbers only: every call below takes points, loops, cages, nets. python3 scenes/surf1.py out.png
import sys, os, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np
from PIL import Image, ImageDraw
import surf1 as S
from surf_view import render
out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/surf1_sheet.png'
tiles = []; t0 = time.time()

# 1. loft/sweep: one 3D curve, sections change (circle -> 6-point star -> rounded square -> thin ellipse), scale and twist vary
path = [(0, 0, 0), (1.2, 0.2, 1.0), (1.6, 1.4, 2.0), (0.4, 2.2, 3.0), (-1.0, 1.6, 4.0), (-1.2, 0.2, 5.0)]
secs = [S.circle(96, 0.55), S.star(96, 6, 0.8, 0.38, 0.5), S.superellipse(96, 0.6, 0.6, 5.0), S.superellipse(96, 0.9, 0.18, 2.0)]
V, F = S.sweep(path, secs, scale=lambda s: 1.0 + 0.5 * np.sin(3.1 * s), twist=lambda s: 5.0 * s, stations=60, n=96, samples=3)
tiles.append(('sweep: 4 sections, scale+twist, caps', render(V, F, az=30, el=18, color=(0.74, 0.62, 0.50)), len(V), len(S.tri(F))))

# 2. Catmull-Clark: a cage (L-bracket-like extruded slab with a notch) with creases; shown cage vs level 3
P = [(0, 0), (3, 0), (3, 1), (1, 1), (1, 3), (0, 3)]
cv = [(x, y, 0.0) for x, y in P] + [(x, y, 1.0) for x, y in P]
n = len(P); cf = [list(range(n))[::-1], [n + i for i in range(n)]] + [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
cr = {}
for i in range(n): cr[(i, (i + 1) % n)] = 2; cr[(n + i, n + (i + 1) % n)] = 2          # outline edges crease for two levels
cr[(3, 4)] = 3; cr[(9, 10)] = 3
Vc, Fc = S.catmull_clark(np.array(cv, float), cf, cr, levels=3)
Vn, Fn = S.catmull_clark(np.array(cv, float), cf, {}, levels=3)
tiles.append(('subdivision: creased cage, level 3', render(Vc, Fc, az=35, el=30, color=(0.66, 0.72, 0.80)), len(Vc), len(S.tri(Fc))))

# 3. NURBS patch: 6x5 net, weights, adaptive tessellation, trimmed by a disc
net = np.array([[(i * 0.6, j * 0.6, 0.45 * np.sin(1.3 * i) * np.cos(0.9 * j) + (1.2 if (i, j) == (2, 2) else 0) + (0.9 if (i, j) == (3, 1) else 0)) for j in range(5)] for i in range(6)])
Wt = np.ones((6, 5)); Wt[2, 2] = 3.0
Vp, Fp = S.nurbs_tessellate(net, Wt, p=3, q=3, tol=0.004, trim=lambda u, v: (u - 0.5) ** 2 + (v - 0.5) ** 2 < 0.22)
tiles.append(('NURBS: weights, adaptive cells, disc trim', render(Vp, Fp, az=25, el=38, color=(0.55, 0.74, 0.62), wire=True), len(Vp), len(S.tri(Fp))))

# 4. field path: plate with a drilled hole and a cut corner. Raw surface-net mesh vs after snap_features
from core12 import mesh_extract
def sdf(P):
    P = np.asarray(P, float); d = np.abs(P) - np.array([1.0, 1.0, 0.45]); box = np.linalg.norm(np.maximum(d, 0), axis=-1) + np.minimum(d.max(-1), 0)
    hole = np.hypot(P[:, 0] - 0.3, P[:, 1] + 0.2) - 0.42
    cut = (P[:, 0] + P[:, 1] - 1.45) * 0.7071
    return np.maximum(np.maximum(box, -hole), cut)
h = 0.07
v0, f0, _ = mesh_extract(sdf, (-1.3, -1.3, -0.7), (1.3, 1.3, 0.7), h=h)
t1 = time.time(); v1 = S.snap_features(v0, f0, sdf, angle=25, iters=2); tsn = time.time() - t1
dev = np.abs(sdf(v1)).mean(), np.abs(sdf(v0)).mean()
print('snap: mean |sdf| raw %.5f snapped %.5f, %.2fs' % (dev[1], dev[0], tsn))
tiles.append(('field mesh raw (cell %.2f)' % h, render(v0, f0, flat=True, az=30, el=35, color=(0.8, 0.7, 0.6)), len(v0), len(f0)))
tiles.append(('same mesh, snap_features', render(v1, f0, flat=True, az=30, el=35, color=(0.8, 0.7, 0.6)), len(v1), len(f0)))

# also: bare cage vs subdivided without creases, to show what a crease buys
tiles.insert(2, ('same cage, no creases', render(Vn, Fn, az=35, el=30, color=(0.66, 0.72, 0.80)), len(Vn), len(S.tri(Fn))))
w, hh = 520, 520; cols = 3; rows = (len(tiles) + cols - 1) // cols
sheet = Image.new('RGB', (w * cols, (hh + 26) * rows), (255, 255, 255)); d = ImageDraw.Draw(sheet)
for k, (nm, im, nv, nf) in enumerate(tiles):
    x, y = (k % cols) * w, (k // cols) * (hh + 26); sheet.paste(Image.fromarray(im), (x, y + 26)); d.text((x + 8, y + 7), '%s | %d v, %d tris' % (nm, nv, nf), fill=(0, 0, 0))
sheet.save(out); print('saved', out, 'total %.1fs' % (time.time() - t0))
