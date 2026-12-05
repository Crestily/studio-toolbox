"""Exclusive sector recount: assign each of the 36 ten-degree sectors to one population, and report A-only, B-only,
transition-only, mixed, empty. Main: 17+19+4 = 40 against 36 sectors, so the populations overlap and the sector route
may be dead."""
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
Q = np.unique(np.round(Q, 6), axis=0)
def nrm(F, Pt, e=0.5 * h):
    g = np.stack([(np.asarray(F(Pt + v), float) - np.asarray(F(Pt - v), float)) / (2 * e)
                  for v in (np.array([e,0,0]), np.array([0,e,0]), np.array([0,0,e]))], 1)
    return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-30)
nA, nB = nrm(seat, Q), nrm(leg, Q)
psi = np.degrees(np.arccos(np.clip(np.einsum('ij,ij->i', nA, nB), -1, 1)))
th = (np.degrees(np.arctan2(Q[:, 1] - cy, Q[:, 0] - cx)) + 360) % 360
sec = (th // 10).astype(int) % 36
A = psi > 85; B = (psi > 30) & (psi < 60); T = (psi >= 60) & (psi <= 85)
nA_, nB_, nT_ = np.bincount(sec[A], minlength=36), np.bincount(sec[B], minlength=36), np.bincount(sec[T], minlength=36)
kinds = {'A only': 0, 'B only': 0, 'T only': 0, 'mixed': 0, 'empty': 0}
for s in range(36):
    present = [n for n, c in (('A', nA_[s]), ('B', nB_[s]), ('T', nT_[s])) if c > 0]
    if not present: kinds['empty'] += 1
    elif len(present) > 1: kinds['mixed'] += 1
    else: kinds[{'A': 'A only', 'B': 'B only', 'T': 'T only'}[present[0]]] += 1
print('exclusive recount over 36 ten-degree sectors:', kinds, flush=True)
print('sectors with more than one population: %s' % [s for s in range(36) if sum(1 for c in (nA_[s], nB_[s], nT_[s]) if c > 0) > 1], flush=True)
print('per-sector counts (A/B/T):', [(int(nA_[s]), int(nB_[s]), int(nT_[s])) for s in range(36)], flush=True)
print('core', os.popen('git rev-parse --short HEAD').read().strip(), flush=True)
