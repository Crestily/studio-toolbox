# Facade stress test for bool1: stacked cantilevered volumes (numbers from the buildings scene's scale), every bay and floor
# gets a recessed window pocket cut in the solid, reveals must survive simplify. python3 scenes/bool1_facade.py out.png [mod floor]
import sys, os, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np
from PIL import Image
import bool1 as B
from surf_view import render
out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/facade.png'
MOD = float(sys.argv[2]) if len(sys.argv) > 2 else 2.6; FLOOR = float(sys.argv[3]) if len(sys.argv) > 3 else 4.2
WIN_W, WIN_H, DEPTH, OUT = MOD * 0.72, FLOOR * 0.68, 0.45, 0.4
# volumes: (cx, cy, hx, hy, z0, z1)
VOLS = [(7.0, 0.0, 23.0, 20.0, 0.0, 21.0),            # podium
        (-2.0, 2.0, 12.0, 9.0, 0.0, 92.0),            # main tower
        (14.0, 3.0, 8.0, 7.0, 38.0, 76.0),            # east cantilever
        (-4.0, -12.0, 9.0, 6.0, 52.0, 92.0)]          # south cantilever
t0 = time.time()
solids = []
for cx, cy, hx, hy, z0, z1 in VOLS:
    div = (max(1, int(round(2 * hx / MOD))), max(1, int(round(2 * hy / MOD))), max(1, int(round((z1 - z0) / FLOOR))))
    solids.append(B.box((cx, cy, (z0 + z1) / 2), (2 * hx, 2 * hy, z1 - z0), div=div))
U = B.union_many(solids); t_union = time.time() - t0
print('union of %d volumes: %d tris, %.2fs, %s' % (len(VOLS), len(U[1]), t_union, {k: v for k, v in B.check(U).items() if k in ('closed', 'manifold', 'volume')}))
# window cutters on each face, kept only where the face is exposed (the point just outside is not inside the union)
cut = []; probes = []
for cx, cy, hx, hy, z0, z1 in VOLS:
    nfl = int((z1 - z0) // FLOOR)
    for axis, sgn in ((0, 1), (0, -1), (1, 1), (1, -1)):
        half = (hx, hy)[axis]; lat = (hy, hx)[axis]; nb = int(2 * lat // MOD)
        for i in range(nb):
            u = -lat + (i + 0.5) * (2 * lat / nb)
            if abs(u) > lat - WIN_W: continue
            for k in range(nfl):
                z = z0 + (k + 0.5) * FLOOR + 0.2
                if z + WIN_H / 2 > z1 - 0.6 or z - WIN_H / 2 < z0 + 0.5: continue
                if axis == 0: c = np.array([cx + sgn * half, cy + u, z]); size = (DEPTH + OUT, WIN_W, WIN_H); off = np.array([sgn * (OUT - DEPTH) / 2, 0, 0])
                else: c = np.array([cx + u, cy + sgn * half, z]); size = (WIN_W, DEPTH + OUT, WIN_H); off = np.array([0, sgn * (OUT - DEPTH) / 2, 0])
                cut.append((c + off, size)); probes.append(c + np.array([sgn, 0, 0]) * 0.6 if axis == 0 else c + np.array([0, sgn, 0]) * 0.6)
probes = np.array(probes); ex = ~B.inside(U, probes)
cutters = [B.box(c, s) for (c, s), e in zip(cut, ex) if e]
print('openings', len(cutters), 'of', len(cut), 'candidates')
t0 = time.time(); M = B.subtract(U, cutters); t_sub = time.time() - t0; L = dict(B.LAST)
c1 = B.check(M)
t0 = time.time(); S = B.simplify(M, flip=False); t_simp = time.time() - t0; print('quality no flips', B.quality(S)); S0=S; S = B.simplify(M); c2 = B.check(S); print('quality with flips', B.quality(S))
t0 = time.time(); I = B.intersect(U, B.merge(*cutters)); vol_exp = B.volume(U) - B.volume(I)   # independent route: vol(U) - vol(U n cutters)
print('independent intersect check %.1fs' % (time.time() - t0))
print('subtract %.1fs (split %.1f classify %.1f) -> %d tris closed=%s manifold=%s' % (t_sub, L['t_split'], L['t_classify'], len(M[1]), c1['closed'], c1['manifold']))
print('simplify %.1fs -> %d tris closed=%s manifold=%s' % (t_simp, len(S[1]), c2['closed'], c2['manifold']))
print('volume %.3f expected %.3f err %.2e' % (c2['volume'], vol_exp, abs(c2['volume'] - vol_exp)))
# reveal check: pocket back wall + 4 reveal faces per opening must survive: count faces whose centroid sits inside any opening box region
V, F = S; cen = V[F].mean(1)
pocket_tris = 0
lo = np.array([c - np.array(s) / 2 for c, s in zip([c for (c, s), e in zip(cut, ex) if e], [s for (c, s), e in zip(cut, ex) if e])]); hi = np.array([c + np.array(s) / 2 for c, s in zip([c for (c, s), e in zip(cut, ex) if e], [s for (c, s), e in zip(cut, ex) if e])])
inpocket = np.zeros(len(F), bool)
for i in range(0, len(F), 4000):
    ce = cen[i:i + 4000]; inpocket[i:i + 4000] = ((ce[:, None] >= lo[None] - 1e-4) & (ce[:, None] <= hi[None] + 1e-4)).all(2).any(1)
print('tris lying on reveals/back walls:', int(inpocket.sum()), 'of', len(F))
if '--norender' not in sys.argv:
    t0 = time.time()
    a = render(V, F, size=(900, 700), az=-38, el=16, color=(0.78, 0.76, 0.72), flat=True, ss=1)
    b = render(V, F, size=(900, 700), az=-38, el=16, color=(0.78, 0.76, 0.72), flat=True, ss=2, target=np.array([-2.0 + 12, 2.0 - 9, 60.0]), dist=95, fov=30)
    Image.fromarray(np.concatenate([a, b], 1)).save(out); print('rendered', out, '%.0fs' % (time.time() - t0))
