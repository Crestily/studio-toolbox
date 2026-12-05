"""deskchair_joint_angles: angle between OUTWARD NORMALS (phi) along the crease of every field pair of the 7-field chair junction, how many exceed 165 deg,
and the real solving fraction using the cone test per pair (not the c>0 prefilter). HARNESS ONLY."""
import sys, itertools, numpy as np
sys.path[:0] = ['core', 'scripts']
import deskchair_junction as J, deskchair_rolling as DR
r = 10.0
names = ['hub', 'column'] + ['arm%d' % k for k in range(5)]
fs = [J.hub_field(), J.column_field()] + [J.arm_field(np.radians(90 + 72 * k)) for k in range(5)]
lo = np.min([f.bmin for f in fs], 0) - 6; hi = np.max([f.bmax for f in fs], 0) + 6
rng = np.random.default_rng(7)
P = lo + rng.random((1_500_000, 3)) * (hi - lo)
A = np.stack([f(P) for f in fs], 1)
def unit_grad(f, Q):
    g = DR.grad_fd(f, Q)[1]; n = np.linalg.norm(g, axis=1, keepdims=True); return g / np.maximum(n, 1e-12), n[:, 0]
print('pair         crease pts   phi min / median / max (deg)   n > 165   n > 90')
def project(f, Q, K=4):
    X = Q.copy()
    for _ in range(K):
        v = f(X); g = DR.grad_fd(f, X)[1]; X = X - v[:, None] * g / np.maximum((g * g).sum(1, keepdims=True), 1e-12)
    return X
allphi = []
for i, j in itertools.combinations(range(7), 2):
    m0 = (np.abs(A[:, i]) < 4) & (A[:, j] < 4) & (A[:, j] > -4)
    if m0.sum() < 50: continue
    X = project(fs[i], P[m0]); Aj = fs[j](X); X = X[np.abs(Aj) < 0.15]    # surface i points that lie on surface j: the crease
    if len(X) < 10: continue
    others = [k for k in range(7) if k not in (i, j)]
    Ao = np.stack([fs[k](X) for k in others], 1); X = X[(Ao > -0.15).all(1)]    # outside every other field: an EXTERIOR crease
    if len(X) < 10: continue
    gi, ni = unit_grad(fs[i], X); gj, nj = unit_grad(fs[j], X)
    ok = (ni > 0.5) & (nj > 0.5); phi = np.degrees(np.arccos(np.clip((gi * gj).sum(1), -1, 1)))[ok]
    if len(phi) < 10: continue
    allphi.append(phi)
    print('%-6s-%-6s %9d   %6.1f / %6.1f / %6.1f    %6d   %6d' % (names[i], names[j], len(phi), phi.min(), np.median(phi), phi.max(), (phi > 165).sum(), (phi > 90).sum()))
if allphi: ap = np.concatenate(allphi); print('all exterior crease points %d: phi range %.1f..%.1f, > 165: %d, > 90: %d (%.1f%%)' % (len(ap), ap.min(), ap.max(), (ap > 165).sum(), (ap > 90).sum(), 100 * (ap > 90).mean()))
# real solving fraction: outside all, and in the cone of at least one pair (c from gradients at P)
S = np.sort(A, 1); cand = (S[:, 0] > 0) & (S[:, 0] < r); Qc = P[cand]; Ac = A[cand]
inside = np.zeros(len(Qc), bool); G = [unit_grad(f, Qc)[0] for f in fs]
for i, j in itertools.combinations(range(7), 2):
    al = Ac[:, i] - r; be = Ac[:, j] - r; c = np.clip((G[i] * G[j]).sum(1), -0.999, 0.999)
    inside |= (al - c * be <= 0) & (be - c * al <= 0) & (Ac[:, i] < r) & (Ac[:, j] < r)
print('random 1.5M points in the bbox: outside-all & min<r %.2f%%; in the cone of at least one pair (c from gradients at P, both < r) %.2f%%; prefilter two-smallest<r %.2f%%' % (100 * cand.sum() / len(P), 100 * inside.sum() / len(P), 100 * ((S[:, 0] > 0) & (S[:, 1] < r)).sum() / len(P)))
# overlaps: how many cone points lie in the cone of TWO OR MORE different pairs (where two blends overlap), and in how many fields are within r
cnt = np.zeros(len(Qc), int); pairs_hit = []
for i, j in itertools.combinations(range(7), 2):
    al = Ac[:, i] - r; be = Ac[:, j] - r; c = np.clip((G[i] * G[j]).sum(1), -0.999, 0.999)
    h = (al - c * be <= 0) & (be - c * al <= 0) & (Ac[:, i] < r) & (Ac[:, j] < r); cnt += h; pairs_hit.append(((names[i], names[j]), h.sum()))
print('cone points in >=1 pair: %d, in >=2 pairs: %d (%.1f%% of cone points), in >=3: %d' % ((cnt >= 1).sum(), (cnt >= 2).sum(), 100 * (cnt >= 2).sum() / max((cnt >= 1).sum(), 1), (cnt >= 3).sum()))
print('per pair cone points:', {'%s-%s' % k: int(v) for k, v in pairs_hit if v})
k3 = (Ac < r).sum(1); print('cone-candidate points with >=3 fields within r: %d of %d' % ((k3 >= 3).sum(), len(Qc)))
i, j = 2, 3
al = Ac[:, i] - r; be = Ac[:, j] - r; c = np.clip((G[i] * G[j]).sum(1), -0.999, 0.999)
h = (al - c * be <= 0) & (be - c * al <= 0) & (Ac[:, i] < r) & (Ac[:, j] < r)
ph = np.degrees(np.arccos(c[h])); print('arm0-arm1 cone points: phi min/median/max %.1f / %.1f / %.1f ; >165: %d of %d ; position range x %s..%s r_xy %.0f..%.0f' % (ph.min(), np.median(ph), ph.max(), (ph > 165).sum(), h.sum(), Qc[h][:,0].min().round(0), Qc[h][:,0].max().round(0), np.hypot(Qc[h][:,0],Qc[h][:,1]).min(), np.hypot(Qc[h][:,0],Qc[h][:,1]).max()))
