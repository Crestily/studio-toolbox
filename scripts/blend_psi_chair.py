import sys, os; sys.path.insert(0, '../core'); sys.path.insert(0, '.'); sys.path.append('../scenes')
import numpy as np, blend1 as BL
import chair_moulded as CM
P = CM.P; cx, cy = -P['leg_in_x'], -P['leg_in_y']
def wrap(f, lo, hi):
    g = lambda Q: np.asarray(f(Q), float); g.bmin = np.array(lo, float); g.bmax = np.array(hi, float); return g
seat = wrap(CM.seat(), (-0.25, -0.24, 0.36), (0.25, 0.24, 0.47))
leg = wrap(CM.leg(cx, cy), (cx - 0.04, cy - 0.04, -0.04), (cx + 0.04, cy + 0.04, 0.45 - 0.044 + 0.022))
h = float(sys.argv[1]) if len(sys.argv) > 1 else 0.003
P0 = BL.junction_points(seat, leg, h); Q, ok = BL.refine_curve(seat, leg, P0, h); Q = Q[ok]
def nrm(F, Pt):
    e = 0.5 * h
    g = np.stack([(np.asarray(F(Pt + v), float) - np.asarray(F(Pt - v), float)) / (2 * e)
                  for v in (np.array([e,0,0]), np.array([0,e,0]), np.array([0,0,e]))], 1)
    return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-30)
nA, nB = nrm(seat, Q), nrm(leg, Q)
psi = np.degrees(np.arccos(np.clip(np.einsum('ij,ij->i', nA, nB), -1, 1)))
print('n', len(Q), 'psi pct', np.round(np.percentile(psi, [0, 5, 10, 25, 50, 75, 90, 95, 100]), 2).tolist(), flush=True)
hist, edges = np.histogram(psi, bins=np.arange(0, 185, 15))
print('hist', dict(zip([int(e) for e in edges[:-1]], hist.tolist())), flush=True)
for lo, hi in ((0, 30), (30, 60), (60, 85), (85, 95), (95, 180)):
    m = (psi >= lo) & (psi < hi)
    if m.sum() == 0: continue
    R = np.maximum(np.abs(Q[m, 0] - cx), np.abs(Q[m, 1] - cy))
    print('psi %3d-%3d  n %5d  z %.4f..%.4f  leg-r %.4f..%.4f  corner(|x|,|y| both near 0.016): %d'
          % (lo, hi, m.sum(), Q[m, 2].min(), Q[m, 2].max(), R.min(), R.max(),
             int(((np.abs(np.abs(Q[m,0]-cx) - 0.016) < 0.004) & (np.abs(np.abs(Q[m,1]-cy) - 0.016) < 0.004)).sum())), flush=True)
print('example low-psi points', np.round(Q[psi < 30][:5], 4).tolist(), flush=True)
print('core', os.popen('git rev-parse --short HEAD').read().strip(), flush=True)
