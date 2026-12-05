"""The gap between two isosurface branches of the blended field, in metres, with no cell size in it.

Why this exists: a minimum distance between band vertices scales with the cell, so it cannot tell two sheets that touch
from two sheets running half a cell apart - refining shrinks it either way. The field has no h. Along the surface normal
at a near-contact point, the field is positive in the thin slab of OUTSIDE between the two branches and negative on both
sides of it; the width of that positive slab is the separation, exactly, at any resolution.

    python3 -u core/measure_branch_gap.py
Reported: the smallest gap in metres and where it is. No cells column, because there is no cell in the measure.
"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'scenes')]
import provenance as prov
import skin1 as S
import skin_horse as HH

commit = prov.require_clean('core/measure_branch_gap.py')
st = prov.stamp(commit)
HH.COLLAR = 1.0; HH.JOINT_K['head'] = 0.090
net = S.Network(HH.bones(), h=0.010, fillet=HH.FILLET, muscle=HH.MUSCLE, cap='round', joint_k=HH.JOINT_K)
pose, _ = HH.plant(net); net.pose(pose)
F = net.field


def fb(P):
    """Field at many points in ONE call: the sweep field costs ~10 ms per call, so batching is the difference
    between seconds and minutes."""
    return np.asarray(F(np.atleast_2d(np.asarray(P, float))), float).reshape(-1)


def f(p):
    return float(fb(np.asarray(p, float)[None, :])[0])


def gap_at(p, d, span=0.006, n=61):
    ts = np.linspace(-span, span, n)
    vals = fb(p[None, :] + ts[:, None] * d[None, :])
    k = int(np.argmin(np.abs(ts)))
    if vals[k] <= 0:
        return 0.0
    lo = k
    while lo > 0 and vals[lo - 1] > 0: lo -= 1
    hi = k
    while hi < n - 1 and vals[hi + 1] > 0: hi += 1

    def root(a, b):
        # both crossings bisected together: two points per evaluation instead of two calls per iteration
        A = np.array([a]); B = np.array([b])
        fa = fb(p[None, :] + A[:, None] * d[None, :])
        for _ in range(30):
            M = 0.5 * (A + B)
            fm = fb(p[None, :] + M[:, None] * d[None, :])
            same = (fm > 0) == (fa > 0)
            A = np.where(same, M, A); fa = np.where(same, fm, fa); B = np.where(same, B, M)
        return 0.5 * (A + B)[0]

    return root(ts[max(lo - 1, 0)], ts[lo]) * -1 + root(ts[hi], ts[min(hi + 1, n - 1)])


def normal(p, eps=1e-4):
    g = np.array([(f(p + eps * e) - f(p - eps * e)) for e in np.eye(3)]) / (2 * eps)
    n = np.linalg.norm(g)
    return g / n if n > 0 else np.array([0.0, 1.0, 0.0])


# The near-contact points found by the vertex measure at h 0.0025 and h 0.00125. One point per run, no grid: the
# field costs about 10 ms a call, and a grid is what made this tool take minutes.
PTS = [(0.9401, 0.0787, 1.5797), (0.9730, 0.0850, 1.5644)]
best = (1e9, None)
for q in PTS:
    p = np.array(q)
    if f(p) <= 0:                     # not in the outside slab: skip, do not report a zero that means "inside"
        print('  (%.4f, %.4f, %.4f) is inside the surface (f=%.4f), skipped' % (p[0], p[1], p[2], f(p)), flush=True)
        continue
    g = gap_at(p, normal(p))
    print('  at (%.4f, %.4f, %.4f): slab width %.5f m' % (p[0], p[1], p[2], g), flush=True)
    if 1e-6 < g < best[0]:
        best = (g, p.copy())
if best[1] is None:
    print('no outside slab found at the listed points: the field is not positive between the sheets there, which is itself the answer')
    sys.stdout.flush(); os._exit(0)
print('branch gap %.5f m at (%.3f, %.3f, %.3f)  [field measure, no cell size]  core %s / core41 %s'
      % (best[0], best[1][0], best[1][1], best[1][2], st['core_commit'], st['core41_commit']), flush=True)
sys.stdout.flush(); os._exit(0)
