"""Stair junction length, traced along the structure it actually has: arcs at constant z (tread top and bottom against
the newel wall) and vertical lines at constant angle (tread end faces against the wall). Checked against an oracle
built from the section geometry without tracing anything."""
import sys, os; sys.path.insert(0, '../core'); sys.path.insert(0, '.'); sys.path.append('../scenes')
import numpy as np, blend1 as BL
import blend_stair as S
h = float(sys.argv[1]) if len(sys.argv) > 1 else 0.0047
oracle_arc = S.N * 2 * S.RC * S.SPAN; oracle_vert = S.N * 2 * S.TH
A, B = S.cyl, BL._union(S.treads)
P0 = BL.junction_points(A, B, h); Q, ok = BL.refine_curve(A, B, P0, h); Q = Q[ok]
Q = np.unique(np.round(Q, 6), axis=0)
rho = np.hypot(Q[:, 0], Q[:, 1]); ang = (np.degrees(np.arctan2(Q[:, 1], Q[:, 0])) + 360) % 360
print('traced points %d  rho %.5f..%.5f (wall %.5f)' % (len(Q), rho.min(), rho.max(), S.RC), flush=True)
zg = np.round(Q[:, 2], 3); arcs = 0.0; ngrp = 0
for z in np.unique(zg):
    m = zg == z
    if m.sum() < 4: continue
    a = np.sort(ang[m]); gaps = np.diff(np.r_[a, a[0] + 360])
    span = 360.0 - gaps.max()
    arcs += S.RC * np.radians(span); ngrp += 1
print('arcs: %d z-groups, traced %.4f m against oracle %.4f m (ratio %.3f)' % (ngrp, arcs, oracle_arc, arcs / oracle_arc), flush=True)
ab = np.floor(ang / 0.5).astype(int); vert = 0.0; nv = 0
for a in np.unique(ab):
    m = ab == a
    if m.sum() < 4: continue
    z = Q[m, 2]; dz = z.max() - z.min()
    if dz > 0.5 * S.TH: vert += dz; nv += 1
print('vertical: %d angle groups, traced %.4f m against oracle %.4f m (ratio %.3f)' % (nv, vert, oracle_vert, vert / oracle_vert), flush=True)
print('TOTAL traced %.4f m against oracle %.4f m, ratio %.3f' % (arcs + vert, oracle_arc + oracle_vert, (arcs + vert) / (oracle_arc + oracle_vert)), flush=True)
print('core', os.popen('git rev-parse --short HEAD').read().strip(), flush=True)
