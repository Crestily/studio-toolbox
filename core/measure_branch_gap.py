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
Wc = np.full(len(base), np.nan)   # coarse width per line: the whole distribution, not its minimum
bt = 0.0                          # t of the slab midpoint on the narrowest line, so the normal is taken IN the slab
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
        Wc[i] = w
    if 1e-7 < w < best[0]:
        best = (w, base[i].copy()); bt = 0.5 * (cross(max(lo - 1, 0), lo) + cross(hi, min(hi + 1, len(ts) - 1)))

# SECOND PASS AT THE FINE STEP. A slab narrower than one coarse step can be sampled clean inside it and never seen, so
# the coarse fraction is a LOWER bound and its widths are step-limited: 'wide' steps 40 um and cannot report 10 um at
# all. Every line whose coarse slab is under 2 mm is a near contact, so it gets re-measured at 2 um over its own slab
# plus one coarse step either side, all lines in one field call (the field costs per call, not per point).
FINE = 2e-6
W = Wc[~np.isnan(Wc)]
near = [i for i in range(len(base)) if not np.isnan(Wc[i]) and Wc[i] < 2e-3]
WF = []
if near:
    step = float(ts[1] - ts[0])
    spans = []
    for i in near:
        j = np.where(pos[i])[0]
        spans.append((float(ts[j[0]] - step), float(ts[j[-1]] + step)))
    n = min(int(np.ceil(max(b - a for a, b in spans) / FINE)) + 1, 4000)
    u = np.linspace(0.0, 1.0, n)
    Q = np.stack([base[i][None, :] + (a + u * (b - a))[:, None] * np.array([0.0, 1.0, 0.0])
                  for i, (a, b) in zip(near, spans)])
    Vf = np.asarray(F(Q.reshape(-1, 3)), float).reshape(len(near), n)
    pf = Vf > 0
    for r in range(len(near)):
        if not pf[r].any():
            continue
        j = np.where(pf[r])[0]; lo, hi = int(j[0]), int(j[-1])
        a, b = spans[r]
        zlo = (u[lo - 1] + (u[lo] - u[lo - 1]) * (Vf[r][lo - 1] / (Vf[r][lo - 1] - Vf[r][lo]))) if lo > 0 and Vf[r][lo - 1] != Vf[r][lo] else u[lo]
        zhi = (u[hi] + (u[hi + 1] - u[hi]) * (Vf[r][hi] / (Vf[r][hi] - Vf[r][hi + 1]))) if hi < n - 1 and Vf[r][hi] != Vf[r][hi + 1] else u[hi]
        WF.append((zhi - zlo) * (b - a))
    WF = np.asarray(WF)
    if len(WF) and WF.min() < best[0]:
        r = int(np.argmin(WF))
        j = np.where(pf[r])[0]; lo, hi = int(j[0]), int(j[-1])
        a, b = spans[r]
        best = (float(WF[r]), base[near[r]].copy())
        bt = a + 0.5 * (u[lo] + u[hi]) * (b - a)      # the slab's midpoint: a point that IS in the outside slab
    WF = np.sort(WF)

# The narrowest slab in a grid is a wandering minimum: move a parameter and the narrowest SITE migrates between nodes,
# so the minimum jumps between different places and reads as a response to the parameter. What does not move is how
# much of the region carries a slab at all. Report that, with the spread, and keep the narrowest only as a location.
def dist(W, label):
    W = np.sort(np.asarray(W))
    q = lambda f: float(np.percentile(W, f))
    print('%s: slab on %d of %d lines (%.0f%%)  width um: median %.0f  q25 %.0f  q75 %.0f  min %.0f  max %.0f  under 100 um %d'
          % (label, len(W), len(base), 100.0 * len(W) / len(base), 1e6 * q(50), 1e6 * q(25), 1e6 * q(75),
             1e6 * W[0], 1e6 * W[-1], int((W < 1e-4).sum())), flush=True)

if len(W):
    dist(W, 'coarse step %.0f um (fraction is a LOWER bound; widths are step-limited)' % (1e6 * (ts[1] - ts[0])))
    if len(WF):
        dist(WF, 'near contacts (<2 mm) re-measured at %.0f um' % (1e6 * FINE))
else:
    print('slab on 0 of %d lines at a %.0f um step: no line in the region has outside space between the branches'
          % (len(base), 1e6 * (ts[1] - ts[0])), flush=True)

# The distance is not the pass/fail test, the CELL is. A slot narrower than one build cell cannot be represented by the
# mesh: the two sheets collapse onto each other along a line, and that line is the crease. Either the slot closes
# completely (one surface) or it opens past the cell (two surfaces the mesh keeps apart). Anything between is a seam.
H_CELL = 0.010
if len(WF):
    print('against the build cell h=%.3f m: narrowest near contact %.2f cells, median near contact %.2f cells '
          '-> %s' % (H_CELL, WF[0] / H_CELL, float(np.median(WF)) / H_CELL,
                     'sub-cell, the mesh collapses it to a line (a seam)' if WF[0] < H_CELL else 'the mesh can keep them apart'),
          flush=True)

if best[1] is None:
    print('no positive slab found in the search region: the field is not positive anywhere between the sheets there, '
          'which is itself the answer - the branches have no outside space between them.')
else:
    print('branch gap %.6f m at (%.4f, %.4f, %.4f), measured along y  [field measure, no cell size]  core %s / core41 %s'
          % (best[0], best[1][0], best[1][1], best[1][2], st['core_commit'], st['core41_commit']), flush=True)
# The y direction is not the gap's own normal. Take the gradient normal at the narrowest line and re-measure along it.
if best[1] is not None:
    p0 = best[1].copy(); p0[1] += bt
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
        gn = float(np.linalg.norm(g))
        if lo == 0 or hi == len(ts) - 1:
            # The run containing the point does not close inside the range: this point is in OPEN outside space, not in
            # a slab between two sheets, so the number is the length of the search range and not a gap.
            print('along the gradient normal: the outside run does not close inside %.0f um of the point, so this site '
                  'is in open outside space and the reading is not a gap  (|g| %.3g)' % (1e6 * ts[-1], gn), flush=True)
        else:
            print('along the gradient normal at the slab midpoint: %.6f m  (normal %.3f %.3f %.3f, |g| %.3g)'
                  % (w, n[0], n[1], n[2], gn), flush=True)
    else:
        print('along the gradient normal the field is not positive anywhere: the branches have no outside slab '
              'between them in that direction, which means they touch', flush=True)

print('grid %s: %d lines x %d samples, y %.4f +/- %.4f m; %d lines had a positive slab'
      % (REGION, len(base), len(ts), ymid, ts[-1], int(pos.any(1).sum())), flush=True)
sys.stdout.flush(); os._exit(0)
