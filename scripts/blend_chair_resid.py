"""Where are the 4 and 6 concave edges left at h 0.0045? Population A sits at z 0.4060-0.4064 (90 deg), population B at z 0.410-0.415 (40 deg)."""
import sys, os; sys.path.insert(0, '../core'); sys.path.insert(0, '.'); sys.path.append('../scenes')
import numpy as np, blend1 as BL, core41 as C, bool1 as BOOL
import chair_moulded as CM
from core12 import mesh_extract
P = CM.P; cx, cy = -P['leg_in_x'], -P['leg_in_y']
def wrap(f, lo, hi):
    g = lambda Q: np.asarray(f(Q), float); g.bmin = np.array(lo, float); g.bmax = np.array(hi, float); return g
seat = wrap(CM.seat(), (-0.25, -0.24, 0.36), (0.25, 0.24, 0.47))
leg = wrap(CM.leg(cx, cy), (cx - 0.04, cy - 0.04, -0.04), (cx + 0.04, cy + 0.04, 0.45 - 0.044 + 0.022))
h = 0.0045; r = 0.022
a, b = BL._union(seat), BL._union(leg)
lo = np.minimum(a.bmin, b.bmin) - 0.03
d = lambda Q: C._runion(a(Q), b(Q), r)
hi = np.maximum(a.bmax, b.bmax) + 0.03
V, F = mesh_extract(d, lo, hi, h=h)[:2]; V, F = np.asarray(V, float), np.asarray(F, int)
V, F, _ = C.fix_pinch(V, F, field=d); V, F = BOOL.weld((V, F), 0.15 * h)
win = lambda m: (np.abs(m[:, 0] - cx) < 0.06) & (np.abs(m[:, 1] - cy) < 0.06) & (m[:, 2] > 0.33) & (m[:, 2] < 0.45)
ang, mid = BL.edge_dihedrals(V, F); m = win(mid)
sel = m & (ang < -25)
R = np.maximum(np.abs(mid[sel, 0] - cx), np.abs(mid[sel, 1] - cy))
tight = lambda m: (np.abs(m[:, 0] - cx) < 0.06) & (np.abs(m[:, 1] - cy) < 0.06) & (m[:, 2] > 0.395) & (m[:, 2] < 0.425)
Vh, Fh = mesh_extract(lambda Q: np.minimum(a(Q), b(Q)), lo, hi, h=h)[:2]
Vh, Fh = np.asarray(Vh, float), np.asarray(Fh, int); Vh, Fh, _ = C.fix_pinch(Vh, Fh, field=lambda Q: np.minimum(a(Q), b(Q)))
Vh, Fh = BOOL.weld((Vh, Fh), 0.15 * h)
ah, mh = BL.edge_dihedrals(Vh, Fh)
print('TIGHT junction window z 0.395..0.425: hard concave>25 %d of %d, blend %d of %d'
      % (int((tight(mh) & (ah < -25)).sum()), int(tight(mh).sum()),
         int((tight(mid) & (ang < -25)).sum()), int(tight(mid).sum())), flush=True)
print('WIDE window z 0.33..0.45: hard concave>25 %d, blend %d' % (int((win(mh) & (ah < -25)).sum()), int((win(mid) & (ang < -25)).sum())), flush=True)
print('residual concave > 25 deg:', int(sel.sum()), flush=True)
for i in np.argsort(-np.abs(ang[sel])):
    print('  turn %6.1f deg  at (%.4f, %.4f, %.4f)  leg-r %.4f' % (-ang[sel][i], mid[sel][i][0], mid[sel][i][1], mid[sel][i][2], R[i]), flush=True)
print('core', os.popen('git rev-parse --short HEAD').read().strip(), flush=True)
