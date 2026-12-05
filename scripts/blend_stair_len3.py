"""Stair junction length per tread: two arcs (top and bottom face against the newel wall) and two vertical lines (end
faces against the wall) per tread. Traced from refined junction points, checked against an oracle from the section."""
import sys, os; sys.path.insert(0, '../core'); sys.path.insert(0, '.'); sys.path.append('../scenes')
import numpy as np, blend1 as BL
import blend_stair as S
h = float(sys.argv[1]) if len(sys.argv) > 1 else 0.0047
A, B = S.cyl, BL._union(S.treads)
P0 = BL.junction_points(A, B, h); Q, ok = BL.refine_curve(A, B, P0, h); Q = Q[ok]
Q = np.unique(np.round(Q, 6), axis=0)
ang = (np.degrees(np.arctan2(Q[:, 1], Q[:, 0])) + 360) % 360
arcs = 0.0; vert = 0.0; nac = 0; nvt = 0
for i in range(S.N):
    a0 = np.degrees(i * S.STEP); a1 = a0 + np.degrees(S.SPAN); z0 = 0.08 + i * (S.ZT - 0.2) / S.N
    inang = (ang >= a0 - 0.6) & (ang <= a1 + 0.6)
    for face in (0.0, S.TH):
        m = inang & (np.abs(Q[:, 2] - (z0 + face)) < 0.0015)
        if m.sum() < 4: continue
        a = np.sort(ang[m]); span = a.max() - a.min()
        if span > 1.0:
            arcs += S.RC * np.radians(span); nac += 1
    for aa in (a0, a1):
        m = inang & (np.abs(((ang - aa + 180) % 360) - 180) < 0.6) & (Q[:, 2] > z0 - 0.002) & (Q[:, 2] < z0 + S.TH + 0.002)
        if m.sum() < 4: continue
        z = Q[m, 2]; dz = z.max() - z.min()
        if dz > 0.5 * S.TH:
            vert += dz; nvt += 1
oa = S.N * 2 * S.RC * S.SPAN; ov = S.N * 2 * S.TH
print('arcs: %d of 32 found, traced %.4f m vs oracle %.4f (ratio %.3f)' % (nac, arcs, oa, arcs / oa), flush=True)
print('vertical: %d of 32 found, traced %.4f m vs oracle %.4f (ratio %.3f)' % (nvt, vert, ov, vert / ov), flush=True)
print('TOTAL traced %.4f m vs oracle %.4f m, ratio %.3f' % (arcs + vert, oa + ov, (arcs + vert) / (oa + ov)), flush=True)
print('core', os.popen('git rev-parse --short HEAD').read().strip(), flush=True)
