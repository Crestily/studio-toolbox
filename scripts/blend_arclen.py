"""Arc length along each population's actual curve, checked against the fraction of the leg perimeter its occupied
sectors imply. Two independent numbers that must agree (main's oracle rule)."""
import sys, os; sys.path.insert(0, '../core'); sys.path.insert(0, '.'); sys.path.append('../scenes')
import numpy as np, blend1 as BL
import chair_moulded as CM
P = CM.P; cx, cy = -P['leg_in_x'], -P['leg_in_y']
def wrap(f, lo, hi):
    g = lambda Q: np.asarray(f(Q), float); g.bmin = np.array(lo, float); g.bmax = np.array(hi, float); return g
seat = wrap(CM.seat(), (-0.25, -0.24, 0.36), (0.25, 0.24, 0.47))
leg = wrap(CM.leg(cx, cy), (cx - 0.04, cy - 0.04, -0.04), (cx + 0.04, cy + 0.04, 0.45 - 0.044 + 0.022))
h = float(sys.argv[1]) if len(sys.argv) > 1 else 0.003
hw = P['leg_top'] / 2; rc = P['r_leg']
perim = 4 * (2 * hw - 2 * rc) + 2 * np.pi * rc
P0 = BL.junction_points(seat, leg, h); Q, ok = BL.refine_curve(seat, leg, P0, h); Q = Q[ok]
Q = np.unique(np.round(Q, 6), axis=0)
def nrm(F, Pt, e=0.5 * h):
    g = np.stack([(np.asarray(F(Pt + v), float) - np.asarray(F(Pt - v), float)) / (2 * e)
                  for v in (np.array([e,0,0]), np.array([0,e,0]), np.array([0,0,e]))], 1)
    return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-30)
nA, nB = nrm(seat, Q), nrm(leg, Q)
psi = np.degrees(np.arccos(np.clip(np.einsum('ij,ij->i', nA, nB), -1, 1)))
th = (np.degrees(np.arctan2(Q[:, 1] - cy, Q[:, 0] - cx)) + 360) % 360
def arclen(S, T, gap=15.0):
    o = np.argsort(T); S, T = S[o], T[o]
    dth = np.diff(T); d = np.linalg.norm(np.diff(S, axis=0), axis=1)
    keep = dth < gap
    return float(d[keep].sum()), float(dth[keep].sum())
print('oracle: one full loop %.5f m' % perim, flush=True)
tot = 0.0
for name, m in (('A 90 deg', psi > 85), ('transition 60-85', (psi >= 60) & (psi <= 85)), ('B 38.9 deg', (psi > 30) & (psi < 60))):
    L, cov = arclen(Q[m], th[m])
    implied = perim * cov / 360.0
    print('%-18s n %4d  traced %.4f m  coverage %.1f deg -> implied %.4f m  traced/implied %.3f  traced/oracle %.3f'
          % (name, m.sum(), L, cov, implied, L / max(implied, 1e-9), L / perim), flush=True)
    tot += L
print('total traced junction length %.4f m (oracle for one full loop %.4f)' % (tot, perim), flush=True)
print('core', os.popen('git rev-parse --short HEAD').read().strip(), flush=True)
