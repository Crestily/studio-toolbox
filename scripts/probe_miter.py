# ONE-EDGE TEST OF THE MITER READING. For every fold edge on the inner surface, find the nearest edge on the OUTER skin at the same place and
# print its dihedral. Outer is identified by radius: within a (z, angle) bin the outer skin is the largest radius, so an edge is outer when its
# radius is within 0.03 m of its bin's maximum. That keeps the probe vectorised (no per-edge polygon walk) so it finishes inside a run.
# python3 -u scripts/probe_miter.py
import os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path[:0] = [os.path.join(ROOT, 'core')]
import numpy as np
src = open('scenes/tower_openings.py').read()
g = {'__file__': os.path.join(ROOT, 'scenes/tower_openings.py'), '__name__': 'head6'}
exec(compile(src[:src.index("os.makedirs('scenes/renders'")], 'head6', 'exec'), g)
t0 = time.time(); body, rows = g['build'](0.50, 20, 'plumb', 0.0)
V = np.asarray(body[0], float); F = np.asarray(body[1], np.int64)
print('built in %.0f s: %d faces' % (time.time() - t0, len(F)), flush=True)
diag = float(np.linalg.norm(V.max(0) - V.min(0))); tol = 1e-9 * diag
key = np.round(V / max(tol, 1e-12)).astype(np.int64)
_, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); Vw = V[first]; Fw = inv.ravel()[F]
tri = Vw[Fw]; nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
nrm = nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-300)
E = np.r_[Fw[:, [0, 1]], Fw[:, [1, 2]], Fw[:, [2, 0]]]; fi = np.tile(np.arange(len(Fw)), 3)
ke = np.sort(E, axis=1); order = np.lexsort((ke[:, 1], ke[:, 0])); ks = ke[order]; fs = fi[order]
same = np.all(ks[1:] == ks[:-1], axis=1); pairs = np.nonzero(same)[0]
a, b = fs[pairs], fs[pairs + 1]
ang = np.degrees(np.arccos(np.clip((nrm[a] * nrm[b]).sum(1), -1, 1)))
M = 0.5 * (Vw[ks[pairs][:, 0]] + Vw[ks[pairs][:, 1]])
R = np.hypot(M[:, 0], M[:, 1]); TH = np.degrees(np.arctan2(M[:, 1], M[:, 0])) % 360.0
zb = np.clip((M[:, 2] // 0.25).astype(int), 0, 400); tb = (TH // 1.0).astype(int)
flat = zb * 361 + tb
rmax = np.zeros(flat.max() + 1); np.maximum.at(rmax, flat, R)
outer = R > rmax[flat] - 0.03
fold = ang > 150.0
print('edges %d, fold %d, outer-skin edges %d' % (len(ang), int(fold.sum()), int(outer.sum())), flush=True)
Mf = M[fold]; Mo = M[outer]; Ao = ang[outer]; Ro = R[outer]
print('  outer-skin edges: radius %.2f to %.2f m' % (Ro.min(), Ro.max()), flush=True)
# does the OUTER skin itself fold? count its own edges over 150 deg
of = outer & (ang > 150.0)
print('  outer-skin edges over 150 deg: %d of %d (%.1f per cent)' % (int(of.sum()), int(outer.sum()), 100.0 * of.mean()), flush=True)
for k in range(4):
    zk = (M[:, 2] >= 8 * k) & (M[:, 2] < 8 * (k + 1))
    print('    drum %d: %d outer-skin fold edges' % (k, int((of & zk).sum())), flush=True)
if of.sum():
    for i in np.argsort(-ang[of])[:4]:
        print('    outer skin %.1f deg at (%.2f, %.2f, %.2f)' % (ang[of][i], M[of][i, 0], M[of][i, 1], M[of][i, 2]), flush=True)
best = np.full(len(Mf), 1e9); bang = np.full(len(Mf), np.nan)
for i in range(0, len(Mf), 64):
    d = np.linalg.norm(Mf[i:i + 64, None, :] - Mo[None, :, :], axis=2)
    j = d.argmin(1); best[i:i + 64] = d[np.arange(len(j)), j]; bang[i:i + 64] = Ao[j]
ok = best <= 1.0
q = np.array([10, 25, 50, 75, 90, 99])
print('  fold edges with an outer edge within 1.0 m: %d of %d (median nearest distance %.3f m)' % (int(ok.sum()), len(Mf), float(np.median(best[ok]))), flush=True)
print('  dihedral of the nearest OUTER edge: percentiles %s' % np.round(np.percentile(bang[ok], q), 1).tolist(), flush=True)
for thr in (25.0, 40.0, 58.0):
    print('    outer edge sharper than %.0f deg at the fold\'s own place: %d of %d (%.1f per cent)' % (thr, int((bang[ok] > thr).sum()), int(ok.sum()), 100.0 * (bang[ok] > thr).mean()), flush=True)
rng = np.random.default_rng(0); sel = np.nonzero(~fold)[0]; sel = sel[rng.choice(len(sel), size=min(1500, len(sel)), replace=False)]
bn = np.full(len(sel), np.nan); bs = np.full(len(sel), 1e9)
for i in range(0, len(sel), 250):
    d = np.linalg.norm(M[sel][i:i + 250, None, :] - Mo[None, :, :], axis=2); j = d.argmin(1)
    bs[i:i + 250] = d[np.arange(len(j)), j]; bn[i:i + 250] = Ao[j]
okk = bs <= 1.0
print('  contrast, non-fold edges (sample of %d): nearest outer dihedral percentiles %s' % (int(okk.sum()), np.round(np.percentile(bn[okk], q), 1).tolist()), flush=True)
