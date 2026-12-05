"""Close the chair's total added volume with the checked lengths (p29) and a per-population cross-section."""
import sys, os; sys.path.insert(0, '../core'); sys.path.insert(0, '.'); sys.path.append('../scenes')
import numpy as np, blend1 as BL, core41 as C
import chair_moulded as CM
P = CM.P; cx, cy = -P['leg_in_x'], -P['leg_in_y']
def wrap(f, lo, hi):
    g = lambda Q: np.asarray(f(Q), float); g.bmin = np.array(lo, float); g.bmax = np.array(hi, float); return g
seat = wrap(CM.seat(), (-0.25, -0.24, 0.36), (0.25, 0.24, 0.47))
leg = wrap(CM.leg(cx, cy), (cx - 0.04, cy - 0.04, -0.04), (cx + 0.04, cy + 0.04, 0.45 - 0.044 + 0.022))
h = float(sys.argv[1]) if len(sys.argv) > 1 else 0.003; r = 0.022
f_theta = lambda t: 1 / np.tan(t / 2) - (np.pi - t) / 2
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
    return float(d[dth < gap].sum())
def area_at(i, half=2.2 * r, n=241):
    t = np.cross(nA[i], nB[i]); t /= np.linalg.norm(t)
    u = np.cross(t, np.array([0.0, 0.0, 1.0])); u /= np.linalg.norm(u)
    w = np.cross(t, u); g = np.linspace(-half, half, n)
    U, W = np.meshgrid(g, g, indexing='ij')
    X = Q[i] + U.ravel()[:, None] * u + W.ravel()[:, None] * w
    a, b = np.asarray(seat(X), float), np.asarray(leg(X), float)
    sm = np.asarray(C._runion(a, b, r), float)
    return float(((sm < 0) & (np.minimum(a, b) > 0)).sum() * (g[1] - g[0]) ** 2)
tot = 0.0; arc = 0.0
for name, m in (('A 90 deg', psi > 85), ('transition 60-85', (psi >= 60) & (psi <= 85)), ('B 38.9 deg', (psi > 30) & (psi < 60))):
    idx = np.nonzero(m)[0]
    if len(idx) < 10: continue
    pick = idx[np.linspace(0, len(idx) - 1, min(6, len(idx))).astype(int)]
    ar = np.array([area_at(i) for i in pick]); med = float(np.median(psi[idx]))
    L = arclen(Q[m], th[m]); fa = f_theta(np.radians(med)) * r * r
    tot += L * ar.mean(); arc += L * fa
    print('%-18s L %.4f m  psi med %.1f  area/length %.4e (%.4e..%.4e)  arc %.4e  ratio %.3f'
          % (name, L, med, ar.mean(), ar.min(), ar.max(), fa, ar.mean() / fa), flush=True)
print('TOTAL per-angle quadrature %.4e m3  arc formula %.4e  measured 3.04e-5 -> quadrature/measured %.3f  arc/measured %.3f'
      % (tot, arc, tot / 3.04e-5, arc / 3.04e-5), flush=True)
print('core', os.popen('git rev-parse --short HEAD').read().strip(), flush=True)
