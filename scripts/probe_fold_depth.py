# THE FOLD SPLIT REDONE, from a depth that has no binning in it (core/plandepth.py). For every edge with two faces: how far inside the plan
# boundary it sits at its own height, then which part of the wall that is. Also the area of the faces at a fold, because a 180 deg fold between
# two zero-area slivers is a degenerate offset and a 180 deg fold between two full triangles is a doubled sheet - different faults, different fixes.
# python3 -u scripts/probe_fold_depth.py
import os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path[:0] = [os.path.join(ROOT, 'core')]
import numpy as np
import plandepth as PD
src = open('scenes/tower_openings.py').read()
g = {'__file__': os.path.join(ROOT, 'scenes', 'tower_openings.py'), '__name__': 'head7'}
exec(compile(src[:src.index("os.makedirs('scenes/renders'")], 'head7', 'exec'), g)
t0 = time.time(); body, rows = g['build'](0.50, 20, 'plumb', 0.0)
V = np.asarray(body[0], float); F = np.asarray(body[1], np.int64)
print('built in %.0f s: %d faces' % (time.time() - t0, len(F)), flush=True)
diag = float(np.linalg.norm(V.max(0) - V.min(0))); tol = 1e-9 * diag
key = np.round(V / max(tol, 1e-12)).astype(np.int64)
_, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); Vw = V[first]; Fw = inv.ravel()[F]
tri = Vw[Fw]; nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
ar = 0.5 * np.linalg.norm(nrm, axis=1)
nrm = nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-300)
E = np.r_[Fw[:, [0, 1]], Fw[:, [1, 2]], Fw[:, [2, 0]]]; fi = np.tile(np.arange(len(Fw)), 3)
ke = np.sort(E, axis=1); order = np.lexsort((ke[:, 1], ke[:, 0])); ks = ke[order]; fs = fi[order]
same = np.all(ks[1:] == ks[:-1], axis=1); pairs = np.nonzero(same)[0]
a, b = fs[pairs], fs[pairs + 1]
ang = np.degrees(np.arccos(np.clip((nrm[a] * nrm[b]).sum(1), -1, 1)))
M = 0.5 * (Vw[ks[pairs][:, 0]] + Vw[ks[pairs][:, 1]])
KW = dict(W0=g['W0'], SETBACK=g['SETBACK'], TAPER=g['TAPER'], CR=g['CR'], TWIST=g['TWIST'], DRUM_H=g['DRUM_H'])
dep = PD.depth_inside(M[:, 0], M[:, 1], M[:, 2], **KW)
wall = g['WALL']
print('edges with two faces %d; depth percentiles %s m (wall declared %.3f)' % (len(dep), np.round(np.percentile(dep, [1, 25, 50, 75, 99]), 3).tolist(), wall), flush=True)
cls = np.where(dep < 0.05, 0, np.where(dep < 0.30, 1, np.where(dep < 0.40, 2, 3)))
names = ['outer face (depth < 0.05)', 'wall body (0.05 to 0.30)', 'inner face (0.30 to 0.40)', 'deeper than 0.40 (hollow side)']
fold = ang > 150.0
print('ALL EDGES by class, and the FOLD edges in each:' % (), flush=True)
for i, nm in enumerate(names):
    s = cls == i
    print('  %-32s all %6d (%5.1f per cent)   fold %4d (%5.1f per cent of that class)' % (nm, int(s.sum()), 100.0 * s.mean(), int((s & fold).sum()), 100.0 * (s & fold).sum() / max(1, s.sum())), flush=True)
print('  fold edges: %d of %d (%.3f per cent of all edges)' % (int(fold.sum()), len(fold), 100.0 * fold.mean()), flush=True)
# what kind of fault: the faces at a fold, their areas against the body's own areas
med_ar = np.median(ar)
fa = np.minimum(ar[a[fold]], ar[b[fold]])
print('  triangle areas: body median %.4f m2; at a fold, the smaller of the two faces: percentiles %s m2'
      % (med_ar, np.round(np.percentile(fa, [10, 25, 50, 75, 90]), 6).tolist()), flush=True)
for lo, hi, nm in ((0, 1e-6, 'zero area (< 1e-6 m2)'), (1e-6, 1e-4, 'sliver (1e-6 to 1e-4)'), (1e-4, 1e-2, 'small (1e-4 to 1e-2)'), (1e-2, 1e9, 'full size (over 1e-2)')):
    print('    %-24s %4d (%.1f per cent of the folds)' % (nm, int(((fa >= lo) & (fa < hi)).sum()), 100.0 * ((fa >= lo) & (fa < hi)).mean()), flush=True)
# and the exactly-180 ones, the pure folds
pure = ang > 179.5
print('  exactly 180 (over 179.5 deg): %d; their smaller face areas: median %.6f m2, min %.6f, max %.6f'
      % (int(pure.sum()), float(np.median(fa[pure])) if pure.any() else -1, float(fa[pure].min()) if pure.any() else -1, float(fa[pure].max()) if pure.any() else -1), flush=True)
