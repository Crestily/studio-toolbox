"""Per-angle quadrature along the chair's real junction: the blend's own added area per unit length at each population,
compared with the circular-arc formula f(psi) r^2. No mesh, so no extractor floor."""
import sys, os; sys.path.insert(0, '../core'); sys.path.insert(0, '.'); sys.path.append('../scenes')
import numpy as np, blend1 as BL, core41 as C
import chair_moulded as CM
P = CM.P; cx, cy = -P['leg_in_x'], -P['leg_in_y']
def wrap(f, lo, hi):
    g = lambda Q: np.asarray(f(Q), float); g.bmin = np.array(lo, float); g.bmax = np.array(hi, float); return g
seat = wrap(CM.seat(), (-0.25, -0.24, 0.36), (0.25, 0.24, 0.47))
leg = wrap(CM.leg(cx, cy), (cx - 0.04, cy - 0.04, -0.04), (cx + 0.04, cy + 0.04, 0.45 - 0.044 + 0.022))
h = float(sys.argv[1]) if len(sys.argv) > 1 else 0.003; r = 0.022
f_theta = lambda th: 1 / np.tan(th / 2) - (np.pi - th) / 2
P0 = BL.junction_points(seat, leg, h); Q, ok = BL.refine_curve(seat, leg, P0, h); Q = Q[ok]
# refine_curve collapses many band points onto the same curve point, so dedupe before measuring any length
Q = np.unique(np.round(Q, 6), axis=0)
print('deduped junction points', len(Q), flush=True)
def nrm(F, Pt, e=0.5 * h):
    g = np.stack([(np.asarray(F(Pt + v), float) - np.asarray(F(Pt - v), float)) / (2 * e)
                  for v in (np.array([e,0,0]), np.array([0,e,0]), np.array([0,0,e]))], 1)
    return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-30)
nA, nB = nrm(seat, Q), nrm(leg, Q)
psi = np.degrees(np.arccos(np.clip(np.einsum('ij,ij->i', nA, nB), -1, 1)))
def area_at(i, half=2.2 * r, n=241):
    """Added area per unit length in the plane perpendicular to the junction tangent, by quadrature of the fields."""
    t = np.cross(nA[i], nB[i]); t /= np.linalg.norm(t)
    u = np.cross(t, np.array([0.0, 0.0, 1.0])); u /= np.linalg.norm(u)
    w = np.cross(t, u)
    g = np.linspace(-half, half, n)
    U, W = np.meshgrid(g, g, indexing='ij')
    X = Q[i] + U.ravel()[:, None] * u + W.ravel()[:, None] * w
    a, b = np.asarray(seat(X), float), np.asarray(leg(X), float)
    hard = np.minimum(a, b); sm = np.asarray(C._runion(a, b, r), float)
    da = (g[1] - g[0]) ** 2
    return float(((sm < 0) & (hard > 0)).sum() * da)
TOT = []
for name, m in (('A 90 deg', psi > 85), ('B 40 deg', (psi > 30) & (psi < 60))):
    idx = np.nonzero(m)[0]
    pick = idx[np.linspace(0, len(idx) - 1, min(6, len(idx))).astype(int)]
    rows = [(float(psi[i]), area_at(i)) for i in pick]
    ar = np.array([x[1] for x in rows]); th = np.radians(np.array([x[0] for x in rows]))
    arc = f_theta(np.median(th)) * r * r
    print('%s  share %.3f of %d pts  psi %s  area/length %s  arc f(psi)r^2 %.4e  measured/arc %.3f'
          % (name, m.mean(), len(Q), np.round(rows[0][0], 2),
             ' '.join('%.4e' % x for x in ar), arc, ar.mean() / arc), flush=True)
    TOT.append((m.mean(), float(ar.mean()), float(arc)))
def loop_length(S):
    """Arc length of a closed loop around the leg axis: order the points by polar angle and sum consecutive chords."""
    if len(S) < 8: return float('nan')
    th = np.arctan2(S[:, 1] - cy, S[:, 0] - cx)
    o = np.argsort(th); S = S[o]
    d = np.linalg.norm(np.diff(np.vstack([S, S[:1]]), axis=0), axis=1)
    return float(d.sum())
lenA = loop_length(Q[psi > 85]); lenB = loop_length(Q[(psi > 30) & (psi < 60)]); lenT = lenA + lenB
print('measured arc length: A %.4f m  B %.4f m  total %.4f m  (point share A %.3f vs length share A %.3f)'
      % (lenA, lenB, lenT, (psi > 85).mean(), lenA / lenT), flush=True)
L = lenT
pred = lenA * TOT[0][1] + lenB * TOT[1][1]
arcmix = lenA * TOT[0][2] + lenB * TOT[1][2]
print('MEASURED SPLIT: predicted added volume %.4e m3; mixed-angle arc %.4e; measured 3.04e-5 -> predicted/measured %.3f, arc/measured %.3f'
      % (pred, arcmix, pred / 3.04e-5, arcmix / 3.04e-5), flush=True)
print('core', os.popen('git rev-parse --short HEAD').read().strip(), 'h', h, flush=True)
