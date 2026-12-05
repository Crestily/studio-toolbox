"""The gap between two isosurface branches of the blended field, in metres, with no cell size in it.

Why this exists: a minimum distance between band vertices scales with the cell, so it cannot tell two sheets that touch
from two sheets running half a cell apart - refining shrinks it either way, and a number that shrinks when you refine is
measuring the cell. The blended field has no h. Along a line through a near-contact point the field is positive in the
thin slab of OUTSIDE between the two branches and negative on both sides; the width of that slab is the separation.

Cost note, measured: net.field costs 8 ms per CALL whether the array holds 1 point or 61 - it is a Python loop over 25
bone fields at 0.32 ms each, so the cost is per call, not per point. This tool evaluates whole bundles of lines in
single calls and does its root finding in numpy, with no field call inside it.

    python3 -u core/measure_branch_gap.py
Reported: the narrowest positive slab in metres and where it is. No cells column: there is no cell in this measure.
"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'scenes')]
import prov1 as prov
import skin1 as S
import skin_horse as HH

prov.assert_clean(None, 'core/measure_branch_gap.py')
st = prov.stamp_fields()
HH.COLLAR = 1.0; HH.JOINT_K['head'] = float(os.environ.get('HJ_K', '0.090'))
if 'HJ_K_JAW' in os.environ: HH.JOINT_K['jaw'] = float(os.environ['HJ_K_JAW'])   # the jaw's OWN root blend
import core41 as _C
CFG = dict(cap_follow=True, cap=HH.HORSE_CAP, tip_search=_C.SWEEP_TIP_SEARCH,
           fillet=HH.FILLET, muscle=HH.MUSCLE, collar_d=HH.COLLAR_D, collar_w=HH.COLLAR_W, joint_k_head=HH.JOINT_K['head'],
           joint_k_jaw=HH.JOINT_K.get('jaw', 'derived'))
print('config ' + ' '.join('%s=%s' % kv for kv in sorted(CFG.items())), flush=True)
net = S.Network(HH.bones(), h=0.010, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP, joint_k=HH.JOINT_K, cap_follow=True)
pose, _ = HH.plant(net); net.pose(pose)
F = net.field

REGION = (sys.argv[1] if len(sys.argv) > 1 else 'narrow')
if REGION == 'narrow':      # the jaw-to-head slot: comparable with every reading before this tool was widened
    xs = np.linspace(0.92, 0.98, 13); zs = np.linspace(1.55, 1.61, 13); ymid = 0.079
    ts = np.linspace(-0.0005, 0.0005, 501)
else:                       # the whole junction, for claims that a slab is absent
    xs = np.linspace(0.88, 1.02, 8); zs = np.linspace(1.50, 1.66, 9); ymid = 0.070
    ts = np.linspace(-0.012, 0.012, 601)
X, Z = np.meshgrid(xs, zs, indexing='ij')
base = np.stack([X.ravel(), np.full(X.size, ymid), Z.ravel()], 1)
P = base[:, None, :] + ts[None, :, None] * np.array([0.0, 1.0, 0.0])
V = np.asarray(F(P.reshape(-1, 3)), float).reshape(len(base), len(ts))

pos = V > 0
W = []                      # one width per line that carries a slab: the whole distribution, not its minimum
best = (1e9, None)
for i in range(len(base)):
    if not pos[i].any():
        continue
    idx = np.where(pos[i])[0]
    k = int(np.argmin(np.abs(ts)))
    j = idx[np.argmin(np.abs(idx - k))]
    lo = j
    while lo > 0 and pos[i][lo - 1]: lo -= 1
    hi = j
    while hi < len(ts) - 1 and pos[i][hi + 1]: hi += 1

    def cross(a, b):
        fa, fbv = V[i][a], V[i][b]
        return ts[a] + (ts[b] - ts[a]) * (fa / (fa - fbv)) if fa != fbv else ts[a]

    w = cross(hi, min(hi + 1, len(ts) - 1)) - cross(max(lo - 1, 0), lo)
    if w > 1e-7:
        W.append(w)
    if 1e-7 < w < best[0]:
        best = (w, base[i].copy())

# The narrowest slab in a grid is a wandering minimum: move a parameter and the narrowest SITE migrates between nodes,
# so the minimum jumps between different places and reads as a response to the parameter. What does not move is how
# much of the region carries a slab at all. Report that, with the spread, and keep the narrowest only as a location.
if W:
    W = np.sort(np.asarray(W))
    q = lambda f: float(np.percentile(W, f))
    print('slab on %d of %d lines (%.0f%%)  width um: median %.0f  q25 %.0f  q75 %.0f  min %.0f  max %.0f  under 100 um %d'
          % (len(W), len(base), 100.0 * len(W) / len(base), 1e6 * q(50), 1e6 * q(25), 1e6 * q(75),
             1e6 * W[0], 1e6 * W[-1], int((W < 1e-4).sum())), flush=True)
else:
    print('slab on 0 of %d lines: no line in the region has outside space between the branches' % len(base), flush=True)

if best[1] is None:
    print('no positive slab found in the search region: the field is not positive anywhere between the sheets there, '
          'which is itself the answer - the branches have no outside space between them.')
else:
    print('branch gap %.6f m at (%.4f, %.4f, %.4f), measured along y  [field measure, no cell size]  core %s / core41 %s'
          % (best[0], best[1][0], best[1][1], best[1][2], st['core_commit'], st['core41_commit']), flush=True)
# The y direction is not the gap's own normal. Take the gradient normal at the narrowest line and re-measure along it.
if best[1] is not None:
    p0 = best[1].copy()
    eps = 2e-5
    Q = np.vstack([p0] + [p0 + eps * e for e in np.eye(3)] + [p0 - eps * e for e in np.eye(3)])
    v = np.asarray(F(Q), float).reshape(-1)
    g = (v[1:4] - v[4:7]) / (2 * eps)
    n = g / max(np.linalg.norm(g), 1e-12)
    P2 = p0[None, :] + ts[:, None] * n[None, :]
    V2 = np.asarray(F(P2), float).reshape(-1)
    pos2 = V2 > 0
    if pos2.any():
        idx = np.where(pos2)[0]
        k = int(np.argmin(np.abs(ts)))
        j = idx[np.argmin(np.abs(idx - k))]
        lo = j
        while lo > 0 and pos2[lo - 1]: lo -= 1
        hi = j
        while hi < len(ts) - 1 and pos2[hi + 1]: hi += 1
        def cr(a, b):
            fa, fbv = V2[a], V2[b]
            return ts[a] + (ts[b] - ts[a]) * (fa / (fa - fbv)) if fa != fbv else ts[a]
        w = cr(hi, min(hi + 1, len(ts) - 1)) - cr(max(lo - 1, 0), lo)
        print('along the gradient normal at the same point: %.6f m  (normal %.3f %.3f %.3f)'
              % (w, n[0], n[1], n[2]), flush=True)
    else:
        print('along the gradient normal the field is not positive anywhere: the branches have no outside slab '
              'between them in that direction, which means they touch', flush=True)

print('grid %s: %d lines x %d samples, y %.4f +/- %.4f m; %d lines had a positive slab'
      % (REGION, len(base), len(ts), ymid, ts[-1], int(pos.any(1).sum())), flush=True)
sys.stdout.flush(); os._exit(0)
