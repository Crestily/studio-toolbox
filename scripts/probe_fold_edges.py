# WHERE THE 659 FOLD EDGES ARE. Builds the sheet's body (phase 0.00), welds at 1e-9 as formcheck1 does, and reports every edge whose dihedral
# angle exceeds 150 deg with its midpoint, grouped by drum, so the foldbacks are attributed by coordinate instead of guessed.
# python3 -u scripts/probe_fold_edges.py
import os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np
src = open('scenes/tower_openings.py').read()
g = {'__file__': os.path.join(ROOT, 'scenes/tower_openings.py'), '__name__': 'head5'}
exec(compile(src[:src.index("os.makedirs('scenes/renders'")], 'head5', 'exec'), g)
t0 = time.time(); body, rows = g['build'](0.50, 20, 'plumb', 0.0)
V = np.asarray(body[0], float); F = np.asarray(body[1], np.int64)
print('built in %.0f s: %d faces' % (time.time() - t0, len(F)), flush=True)
diag = float(np.linalg.norm(V.max(0) - V.min(0))); tol = 1e-9 * diag
key = np.round(V / max(tol, 1e-12)).astype(np.int64)
_, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); Vw = V[first]; Fw = inv.ravel()[F]
tri = Vw[Fw]; n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-300)
C = tri.mean(1)
E = np.r_[Fw[:, [0, 1]], Fw[:, [1, 2]], Fw[:, [2, 0]]]
fi = np.tile(np.arange(len(Fw)), 3)
key_e = np.sort(E, axis=1)
order = np.lexsort((key_e[:, 1], key_e[:, 0])); ks = key_e[order]; fs = fi[order]
same = np.all(ks[1:] == ks[:-1], axis=1)
pairs = np.nonzero(same)[0]
a, b = fs[pairs], fs[pairs + 1]
cosang = np.clip((n[a] * n[b]).sum(1), -1, 1); ang = np.degrees(np.arccos(cosang))
over = ang > 150.0
print('edges with two faces: %d; over 150 deg: %d' % (len(a), int(over.sum())), flush=True)
M = 0.5 * (Vw[ks[pairs][:, 0]] + Vw[ks[pairs][:, 1]])
Zs = M[over][:, 2]
for k in range(4):
    sel = (Zs >= 8 * k) & (Zs < 8 * (k + 1))
    print('  drum %d: %d fold edges' % (k, int(sel.sum())), flush=True)
print('  z percentiles of the fold edges: %s' % np.round(np.percentile(Zs, [0, 10, 25, 50, 75, 90, 100]), 2).tolist(), flush=True)
print('  659 against the design: 659/132 = %.3f (rem %d), 659/116 = %.3f (rem %d), 132x5 = %d, 116x5 = %d'
      % (659/132.0, 659 % 132, 659/116.0, 659 % 116, 132*5, 116*5), flush=True)
import layout1 as L, formcheck1 as FC
for nm, mk in (('box', lambda: L.box(2.0, 2.0, 2.0)), ('cylinder 64', lambda: L.cylinder(1.0, 3.0, 64))):
    Vb_, Fb_ = mk(); mm = FC.Mesh(np.asarray(Vb_, float), np.asarray(Fb_))
    cb = FC.creases(mm)
    print('  CALIBRATION %-12s: fold edges over %.0f deg = %s of %s edges' % (nm, cb.get('fold_deg', float('nan')), cb.get('n_fold_edges'), cb.get('n_edges')), flush=True)
for i in np.argsort(-ang)[:6]:
    m = 0.5 * (Vw[ks[pairs][i, 0]] + Vw[ks[pairs][i, 1]])
    print('  sharpest %.1f deg at (%.2f, %.2f, %.2f)' % (ang[i], m[0], m[1], m[2]), flush=True)
