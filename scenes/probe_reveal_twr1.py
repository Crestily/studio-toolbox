"""The window cutter's reveal planes against vertical, measured on the CUT export.

A reveal is vertical when its plane contains the vertical axis, which means its normal is horizontal: the angle to report
is asin(|n_z|), the lean of the plane out of vertical, and the angle of its normal below horizontal is the same number.
Every group prints its own face count and the direction test that put each face in it, because a group chosen by a
threshold is a group whose threshold is part of the answer.
"""
import sys, numpy as np
from collections import defaultdict
sys.path[:0] = ['/downloads', '/downloads/core']
z = np.load('/downloads/exports/twr1_mesh_cut.npz')
V = np.asarray(z['stone_V'], float); F = np.asarray(z['stone_F'], np.int64)
Z = 33.0
tri = V[F]; segs = []
for f in range(len(F)):
    zz = tri[f, :, 2] - Z
    if (zz > 0).all() or (zz < 0).all(): continue
    pts = []
    for a, b in ((0, 1), (1, 2), (2, 0)):
        if (zz[a] > 0) != (zz[b] > 0):
            t = zz[a] / (zz[a] - zz[b]); pts.append(tri[f, a] + t * (tri[f, b] - tri[f, a]))
    if len(pts) == 2: segs.append((pts[0][:2], pts[1][:2]))
adj = defaultdict(list)
for a, b in segs:
    ka = (round(a[0], 3), round(a[1], 3)); kb = (round(b[0], 3), round(b[1], 3)); adj[ka].append(kb); adj[kb].append(ka)
seen = set(); best = []
for s0 in adj:
    if s0 in seen: continue
    comp = [s0]; seen.add(s0); i = 0
    while i < len(comp):
        for nb in adj[comp[i]]:
            if nb not in seen: seen.add(nb); comp.append(nb)
        i += 1
    if len(comp) > len(best): best = comp
st = best[0]; poly = [st]; prev = None; cur = st
while True:
    nx = [p for p in adj[cur] if p != prev and p not in poly[-3:]]
    if not nx: break
    poly.append(nx[0]); prev, cur = cur, nx[0]
    if cur == st: break
P = np.array(poly); c = P.mean(0); r = np.linalg.norm(P - c, axis=1)
sg = np.linalg.norm(np.diff(np.vstack([P, P[:1]]), axis=0), axis=1); arc = np.r_[0, np.cumsum(sg)[:-1]]
res = np.array([r[i] - np.median(r[np.abs(((arc - arc[i] + arc[-1] / 2) % arc[-1]) - arc[-1] / 2) < 0.5]) for i in range(len(P))])
idx = np.where(res < -0.15)[0]; cl = []
for i in idx:
    if cl and i - cl[-1][-1] <= 3: cl[-1].append(i)
    else: cl.append([i])
cl = [q for q in cl if len(q) >= 3]; b = max(cl, key=len); a0, b0 = b[0], b[-1]
ja, jb = P[a0], P[b0]; mid = (ja + jb) / 2
nrm = np.array([-(jb - ja)[1], (jb - ja)[0]]); nrm /= np.linalg.norm(nrm)
if nrm @ (mid - c) < 0: nrm = -nrm
ex = (jb - ja) / np.linalg.norm(jb - ja)
dw = np.linalg.norm(P - mid, axis=1); Qw = P[(dw > 1.30) & (dw < 3.20)]
wc = Qw.mean(0); _, _, Vt = np.linalg.svd(Qw - wc); wdir = Vt[0]
wn = np.array([-wdir[1], wdir[0]]); wn /= np.linalg.norm(wn)
if wn @ (mid - c) < 0: wn = -wn
foot = mid - wn * float((mid - wc) @ wn)
W3 = np.array([wn[0], wn[1], 0.0]); T3 = np.array([ex[0], ex[1], 0.0]); Z3 = np.array([0.0, 0.0, 1.0])
print('[reveal] mouth foot on the wall (%+.4f, %+.4f, %.2f); wall normal (%+.3f, %+.3f, 0); tangent (%+.3f, %+.3f, 0)'
      % (foot[0], foot[1], Z, wn[0], wn[1], ex[0], ex[1]), flush=True)
cen = tri.mean(1)
n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
# the recess interior: within the mouth rectangle in x and z, and between the wall plane and 0.9 m inside it
dwall = (cen[:, :2] - foot) @ wn
dt = (cen[:, :2] - foot) @ ex
dz = cen[:, 2] - Z
box = (np.abs(dt) < 1.35) & (dwall < 0.05) & (dwall > -0.95) & (np.abs(dz) < 0.75)
print('[reveal] faces within the mouth box (|t| < 1.35 m, 0.05 m outside to 0.95 m inside the wall, |z-33| < 0.75 m): %d' % box.sum(), flush=True)
nt = n @ T3; nw = n @ W3; nz = n @ Z3
# The horizontal pair is filtered by HEIGHT as well as by normal. Without the height filter the sill group held faces at
# z 32.4000 to 33.6000 - 1.2000 m of height inside a group that should be one plane - and its area came out 9 per cent
# over the soffit's. A face whose normal is +z but which spans the opening height is not the sill.
groups = {
    'left jamb  (normal -t)': box & (nt < -0.75),
    'right jamb (normal +t)': box & (nt > 0.75),
    'sill       (normal +z, z<32.45)': box & (nz > 0.75) & (dz < -0.55),
    'soffit     (normal -z, z>33.55)': box & (nz < -0.75) & (dz > 0.55),
}
print('[reveal] groups are chosen by a normal test of 0.75 against the face axis; every face in a group passes it by construction', flush=True)
alltilt = []
for nm, m in groups.items():
    if m.sum() == 0:
        print('[reveal] %-24s 0 faces' % nm, flush=True); continue
    tilt = np.degrees(np.arcsin(np.clip(np.abs(nz[m]), 0, 1)))
    alltilt.append(tilt)
    print('[reveal] %-24s %3d faces  lean out of vertical: median %.3f  p90 %.3f  max %.3f deg  (face area %.2f m2)'
          % (nm, m.sum(), np.median(tilt), np.percentile(tilt, 90), tilt.max(),
             0.5 * np.linalg.norm(np.cross(tri[m, 1] - tri[m, 0], tri[m, 2] - tri[m, 0]), axis=1).sum()), flush=True)
    # the plane the group makes as a whole: mean normal, and its lean
    mw = n[m] * 0.5 * np.linalg.norm(np.cross(tri[m, 1] - tri[m, 0], tri[m, 2] - tri[m, 0]), axis=1)[:, None]
    mn = mw.sum(0); mn /= np.linalg.norm(mn)
    print('[reveal] %-24s group mean normal (%+.4f, %+.4f, %+.4f): leans %.3f deg out of vertical'
          % ('', mn[0], mn[1], mn[2], np.degrees(np.arcsin(abs(mn[2])))), flush=True)
if alltilt:
    a = np.concatenate(alltilt)
    print('[reveal] all reveal faces: %d, lean out of vertical median %.3f  p90 %.3f  max %.3f deg'
          % (len(a), np.median(a), np.percentile(a, 90), a.max()), flush=True)
