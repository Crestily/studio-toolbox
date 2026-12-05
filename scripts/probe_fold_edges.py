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
rows_z = np.array([8.0 * k + z for k in range(4) for z in (1.58, 3.98)])
near = np.min(np.abs(Zs[:, None] - rows_z[None, :]), axis=1)
print('  fold edges within 0.15 m of a row height: %d of %d (%.1f per cent); within 0.30 m: %d (%.1f per cent)'
      % (int((near < 0.15).sum()), len(Zs), 100.0 * (near < 0.15).mean(), int((near < 0.30).sum()), 100.0 * (near < 0.30).mean()), flush=True)
# INNER FACE ATTRIBUTION: where each fold edge sits across the wall at its own direction and height.
def wall_radius(x, y, z):
    k = min(3, int(z // 8.0)); f = 1.0 - g['TAPER'] * (z - 8.0 * k) / 8.0
    half = (g['W0'] - g['SETBACK'] * k) * f
    P = g['plan_u'](half, g['CR'] * 2 * half, 0.50); Q = np.r_[P, P[:1]]
    a0 = np.radians(g['TWIST'] * z / 8.0); c, s0 = np.cos(-a0), np.sin(-a0)
    d = np.array([x * c - y * s0, x * s0 + y * c]); d = d / max(np.linalg.norm(d), 1e-12)
    best = 0.0
    for i in range(len(Q) - 1):
        a = Q[i]; e = Q[i + 1] - Q[i]
        MM = np.array([[d[0], -e[0]], [d[1], -e[1]]])
        if abs(np.linalg.det(MM)) < 1e-12: continue
        t, u = np.linalg.solve(MM, a)
        if 0 <= u <= 1 and t > 0: best = max(best, t)
    return best
depth = np.array([wall_radius(m[0], m[1], m[2]) - float(np.hypot(m[0], m[1])) for m in M[over]])
wall = 0.350
print('  depth inside the outer wall for the %d fold edges: min %.3f, 10%% %.3f, median %.3f, 90%% %.3f, max %.3f m (wall declared %.3f)'
      % (len(depth), depth.min(), np.percentile(depth, 10), np.median(depth), np.percentile(depth, 90), depth.max(), wall), flush=True)
buckets = [('outside the wall (<0)', (depth < 0).sum()), ('0 to 0.05 m in (outer face)', ((depth >= 0) & (depth < 0.05)).sum()),
           ('0.05 to 0.30 m in (wall body)', ((depth >= 0.05) & (depth < 0.30)).sum()),
           ('0.30 to 0.40 m in (INNER face, wall %.2f)' % wall, ((depth >= 0.30) & (depth < 0.40)).sum()),
           ('0.40 m or more in (hollow side)', (depth >= 0.40).sum())]
for name, cnt in buckets:
    print('    %-42s %4d  (%.1f per cent)' % (name, int(cnt), 100.0 * cnt / len(depth)), flush=True)
# CORNER ATTRIBUTION: is each fold edge on a corner fillet or on a flat run? The plan is a rounded square: half width h(z),
# corner radius c = CR * 2 * h(z). Undo the twist and the taper, then ask which part of the plan the midpoint sits over.
print('  corner radius against the wall, per drum: ', end='', flush=True)
for k in range(4):
    half = (g['W0'] - g['SETBACK'] * k) * (1.0 - g['TAPER'] * 0.5)
    print('drum %d %.2f m (%.1f x the 0.350 m wall); ' % (k, g['CR'] * 2 * half, g['CR'] * 2 * half / 0.350), end='', flush=True)
print('', flush=True)
corner = 0; flat = 0; arc_s = []
for m in M[over]:
    x, y, z = float(m[0]), float(m[1]), float(m[2])
    k = min(3, int(z // 8.0)); f = 1.0 - g['TAPER'] * (z - 8.0 * k) / 8.0
    half = (g['W0'] - g['SETBACK'] * k) * f; c = g['CR'] * 2 * half
    a0 = np.radians(g['TWIST'] * z / 8.0); cc, ss = np.cos(-a0), np.sin(-a0)
    qx, qy = (x * cc - y * ss) / half, (x * ss + y * cc) / half
    cn = 1.0 - g['CR'] * 2  # corner centre, in units of the half width
    d = np.hypot(abs(qx) - cn, abs(qy) - cn)
    if d <= g['CR'] * 2 * 1.02:   # within the fillet band
        corner += 1; arc_s.append(np.degrees(np.arctan2(abs(qy) - cn, abs(qx) - cn)))
    else:
        flat += 1
print('  fold edges on a corner fillet: %d (%.1f per cent); on a flat run: %d (%.1f per cent)'
      % (corner, 100.0 * corner / (corner + flat), flat, 100.0 * flat / (corner + flat)), flush=True)
if arc_s:
    h_, e_ = np.histogram(np.array(arc_s), bins=[0, 22.5, 45, 67.5, 90.01])
    print('  of the corner folds, by position along the fillet arc (0 to 90 deg): %s' % h_.tolist(), flush=True)
for i in np.argsort(-ang)[:6]:
    m = 0.5 * (Vw[ks[pairs][i, 0]] + Vw[ks[pairs][i, 1]])
    print('  sharpest %.1f deg at (%.2f, %.2f, %.2f)' % (ang[i], m[0], m[1], m[2]), flush=True)
