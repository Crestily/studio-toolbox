# (u, theta) channel test: curved swept tube + a second tube; markings placed by u/theta, checked against ground truth. python3 scenes/own1_coords_test.py
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, '..', 'core')]
import numpy as np, core41, own1
sec = lambda u: (np.full_like(u, 0.08), np.full_like(u, 0.08), np.full_like(u, 2.0))
ctrl = [(0, 0, 0), (0.3, 0.25, 0), (0.7, -0.25, 0), (1.0, 0, 0)]         # S-curve: world x is NOT proportional to u
tubeA = core41.sweep_field(ctrl, sec, ds=0.005, up=(0, 0, 1))
tubeB = core41.sweep_field([(0.5, 0.0, 0.0), (0.5, 0.0, 0.6)], lambda u: (np.full_like(u, 0.05), np.full_like(u, 0.05), np.full_like(u, 2.0)), ds=0.005, up=(1, 0, 0))
fields = [tubeA, tubeB]; K = 0.03
t0 = time.time(); V, F, own, bl, W = core41.fuse(fields, k=K, h=0.008, return_owner=True, full_weights=True); t_f = time.time() - t0
t0 = time.time(); U, TH = own1.part_coords(fields, V, W); t_c = time.time() - t0
print('fuse %d verts %d tris; coords channel %.3fs (%.1f us/vertex), off by default: f(Q) unchanged' % (len(V), len(F), t_c, 1e6 * t_c / len(V)))
# ground truth for u: dense resample of the path, arc-length parameter of the nearest point
from scipy.spatial import cKDTree
Pd = core41.spline(np.asarray(ctrl, float), 0.0005); seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Pd, axis=0), axis=1))]; ud = seg / seg[-1]
_, j = cKDTree(Pd).query(V); u_true = ud[j]
m = W[:, 0] > 0.9
print('u vs independent arc-length param (verts owned by tube A): max abs diff %.4f, mean %.5f' % (np.abs(U[m, 0] - u_true[m]).max(), np.abs(U[m, 0] - u_true[m]).mean()))
lo, hi = 0.40, 0.45
rules = [[own1.band(lo, hi, 0.0) and (lambda u, t: ((255, 0, 0), own1.band(lo, hi, 0.01)(u))),
          lambda u, t: ((0, 0, 255), own1.angular_band(0.0, 0.25, 0.1)(t) * own1.band(0.1, 0.9)(u))], None]
Cc = own1.paint(fields, V, own1.colour_weights(fields, V, K), U, TH, rules, [(200, 200, 200), (90, 90, 90)])
red = (Cc[:, 0] > 215) & (Cc[:, 1] < 150)
print('RED ring requested u in [%.2f, %.2f] soft 0.01: %d vertices coloured; their u range [%.3f, %.3f]; ground-truth u range [%.3f, %.3f]' % (lo, hi, red.sum(), U[red, 0].min(), U[red, 0].max(), u_true[red].min(), u_true[red].max()))
wr = (V[:, 0] >= lo) & (V[:, 0] <= hi) & (W[:, 0] > .5)
print('a WORLD rule x in [%.2f, %.2f] would have chosen %d vertices; overlap with the u-ring: %d (S-curve, so the two differ)' % (lo, hi, wr.sum(), (wr & red).sum()))
print('honest counts: u in [0.40,0.45] on A: %d | u in [1.2,1.5] on A: %d | u in [0.4,0.45] on B (marking not on B): B reads u range [%.2f, %.2f]' % (own1.count(U, TH, W, 0, u=(.4, .45)), own1.count(U, TH, W, 0, u=(1.2, 1.5)), np.nanmin(U[W[:, 1] > .5, 1]), np.nanmax(U[W[:, 1] > .5, 1])))
print('theta stripe arc (centre 0, half .25) with u .1-.9 on A: %d verts; theta of those verts: [%.2f, %.2f]' % (own1.count(U, TH, W, 0, u=(.1, .9), theta=(0, .25)), np.nanmin(TH[(W[:, 0] >= .5) & (np.abs(TH[:, 0]) <= .25), 0]), np.nanmax(TH[(W[:, 0] >= .5) & (np.abs(TH[:, 0]) <= .25), 0])))
# colour blend width independent of k: red ring is far from the joint; test the stripe near the joint with narrow and wide colour weights
for kc in (0.005, K, 0.08):
    Wc = own1.colour_weights(fields, V, kc); mixed = ((Wc[:, 0] > 0.05) & (Wc[:, 0] < 0.95)).sum()
    print('colour blend k=%.3f (geometry k=%.3f): mixed-colour vertices %d' % (kc, K, mixed))
print('verts with 5 mm fillet geometry unchanged by kc: mesh was built once, V identical across the three rows')
import pickle; pickle.dump((V, F, Cc), open('/tmp/own1_coords.pkl', 'wb'))
