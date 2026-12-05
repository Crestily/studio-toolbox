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
# OUTER FOLD PLACE: where on the plan do the outer skin's own folds sit? Undo the twist and the taper, express each in the plan's own frame,
# and ask whether they sit at the plan's sampling vertices (the arc steps) or inside a segment.
print('  OUTER FOLD PLACE, in the plan frame (units of the half width):', flush=True)
Mo_f = M[of]
seg = []
for m in Mo_f:
    x, y, z = float(m[0]), float(m[1]), float(m[2])
    k = min(3, int(z // 8.0)); f = 1.0 - g['TAPER'] * (z - 8.0 * k) / 8.0
    half = (g['W0'] - g['SETBACK'] * k) * f; c = g['CR'] * 2 * half
    a0 = np.radians(g['TWIST'] * z / 8.0); cc, ss = np.cos(-a0), np.sin(-a0)
    qx, qy = (x * cc - y * ss) / half, (x * ss + y * cc) / half
    cn = 1.0 - g['CR'] * 2
    if np.hypot(abs(qx) - cn, abs(qy) - cn) <= g['CR'] * 2 * 1.05:
        seg.append(('fillet', np.degrees(np.arctan2(abs(qy) - cn, abs(qx) - cn)), c * np.radians(1.0)))
    else:
        seg.append(('flat', min(1.0 - abs(qx), 1.0 - abs(qy)) * half, 0.0))
nf = sum(1 for s0 in seg if s0[0] == 'fillet')
print('    fillet %d, flat %d' % (nf, len(seg) - nf), flush=True)
fl = [s0 for s0 in seg if s0[0] == 'flat']
if fl:
    print('    flat folds: distance from the nearest face plane, m: percentiles %s' % np.round(np.percentile([s0[1] for s0 in fl], [10, 50, 90]), 3).tolist(), flush=True)
fi_ = [s0[1] for s0 in seg if s0[0] == 'fillet']
if fi_:
    step = np.degrees(0.50 / max(1e-9, np.median([s0[2] for s0 in seg if s0[0] == 'fillet'])))
    print('    fillet folds: angle along the arc, deg: percentiles %s; the plan samples the arc at %.2f deg steps (PLAN_STEP 0.50 m)'
          % (np.round(np.percentile(fi_, [10, 50, 90]), 2).tolist(), step), flush=True)
# DEPTH CHECK ON THE OUTER FOLDS: is the "outer skin" classification right for them, or are they inner edges that happened to be the largest
# radius in their bin? Depth = wall radius in that direction and height, minus the edge's own radius.
def wall_radius(x, y, z):
    k = min(3, int(z // 8.0)); f = 1.0 - g['TAPER'] * (z - 8.0 * k) / 8.0
    half = (g['W0'] - g['SETBACK'] * k) * f
    P = g['plan_u'](half, g['CR'] * 2 * half, 0.50); Q = np.r_[P, P[:1]]
    a0 = np.radians(g['TWIST'] * z / 8.0); c, s0 = np.cos(-a0), np.sin(-a0)
    d = np.array([x * c - y * s0, x * s0 + y * c]); d = d / max(np.linalg.norm(d), 1e-12)
    best = 0.0
    for i in range(len(Q) - 1):
        aa = Q[i]; e = Q[i + 1] - Q[i]
        MM = np.array([[d[0], -e[0]], [d[1], -e[1]]])
        if abs(np.linalg.det(MM)) < 1e-12: continue
        t, u = np.linalg.solve(MM, aa)
        if 0 <= u <= 1 and t > 0: best = max(best, t)
    return best
print('  DEPTH CHECK ON THE OUTER FOLDS (%d):' % int(of.sum()), flush=True)
dd = np.array([wall_radius(m[0], m[1], m[2]) - float(np.hypot(m[0], m[1])) for m in M[of]])
print('    depth inside the wall: percentiles %s; at the outer face (<0.05): %d; at the inner face (0.30 to 0.40): %d; deeper: %d'
      % (np.round(np.percentile(dd, [10, 50, 90]), 3).tolist(), int((dd < 0.05).sum()), int(((dd >= 0.30) & (dd < 0.40)).sum()), int((dd >= 0.40).sum())), flush=True)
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
# INNER SEAM TEST: at the folds where the outer skin is SMOOTH (the offset-made half), what is the dihedral of the inner surface's own
# neighbouring edges? A miter needs a crease to miter: if the inner seams there are around 58 deg the miter is confirmed, if they are smooth
# something else makes a 180 where nothing is creased.
smooth_place = Mf[bang <= 10.0]
print('  INNER SEAM TEST on %d fold edges whose outer skin is smooth:' % len(smooth_place), flush=True)
inner = (~outer) & (R < rmax[flat] - 0.30)
Mi = M[inner]; Ai = ang[inner]
near_ang = []
for mp in smooth_place[:400]:
    d = np.linalg.norm(Mi - mp, axis=1)
    near_ang += Ai[d <= 0.25].tolist()
near_ang = np.array(near_ang)
print('    dihedral of inner-surface edges within 0.25 m of those folds (%d edges): percentiles %s'
      % (len(near_ang), np.round(np.percentile(near_ang, [10, 25, 50, 75, 90, 99]), 1).tolist()), flush=True)
for lo, hi in ((0, 10), (10, 40), (40, 70), (70, 120), (120, 179), (179, 181)):
    print('      between %3d and %3d deg: %5d (%.1f per cent)' % (lo, hi, int(((near_ang >= lo) & (near_ang < hi)).sum()), 100.0 * ((near_ang >= lo) & (near_ang < hi)).mean()), flush=True)
rng = np.random.default_rng(0); sel = np.nonzero(~fold)[0]; sel = sel[rng.choice(len(sel), size=min(1500, len(sel)), replace=False)]
bn = np.full(len(sel), np.nan); bs = np.full(len(sel), 1e9)
for i in range(0, len(sel), 250):
    d = np.linalg.norm(M[sel][i:i + 250, None, :] - Mo[None, :, :], axis=2); j = d.argmin(1)
    bs[i:i + 250] = d[np.arange(len(j)), j]; bn[i:i + 250] = Ao[j]
okk = bs <= 1.0
print('  contrast, non-fold edges (sample of %d): nearest outer dihedral percentiles %s' % (int(okk.sum()), np.round(np.percentile(bn[okk], q), 1).tolist()), flush=True)
