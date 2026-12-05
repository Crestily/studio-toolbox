"""The transition zone with a model that has an angle: trace each transition arc, measure the local angle at stations
along it, and integrate the added material station by station instead of assigning one nominal angle."""
import sys, os; sys.path.insert(0, '../core'); sys.path.insert(0, '.'); sys.path.append('../scenes')
import numpy as np, blend1 as BL, core41 as C
import chair_moulded as CM
P = CM.P; cx, cy = -P['leg_in_x'], -P['leg_in_y']
def wrap(f, lo, hi):
    g = lambda Q: np.asarray(f(Q), float); g.bmin = np.array(lo, float); g.bmax = np.array(hi, float); return g
seat = wrap(CM.seat(), (-0.25, -0.24, 0.36), (0.25, 0.24, 0.47))
leg = wrap(CM.leg(cx, cy), (cx - 0.04, cy - 0.04, -0.04), (cx + 0.04, cy + 0.04, 0.45 - 0.044 + 0.022))
h = float(sys.argv[1]) if len(sys.argv) > 1 else 0.003; r = 0.022
P0 = BL.junction_points(seat, leg, h); Q, ok = BL.refine_curve(seat, leg, P0, h); Q = Q[ok]
Q = np.unique(np.round(Q, 6), axis=0)
def nrm(F, Pt, e=0.5 * h):
    g = np.stack([(np.asarray(F(Pt + v), float) - np.asarray(F(Pt - v), float)) / (2 * e)
                  for v in (np.array([e,0,0]), np.array([0,e,0]), np.array([0,0,e]))], 1)
    return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-30)
nA, nB = nrm(seat, Q), nrm(leg, Q)
psi = np.degrees(np.arccos(np.clip(np.einsum('ij,ij->i', nA, nB), -1, 1)))
th = (np.degrees(np.arctan2(Q[:, 1] - cy, Q[:, 0] - cx)) + 360) % 360
def area_at(i, half=2.2 * r, n=241):
    t = np.cross(nA[i], nB[i]); t /= np.linalg.norm(t)
    u = np.cross(t, np.array([0.0, 0.0, 1.0])); u /= np.linalg.norm(u)
    w = np.cross(t, u); g = np.linspace(-half, half, n)
    U, W = np.meshgrid(g, g, indexing='ij')
    X = Q[i] + U.ravel()[:, None] * u + W.ravel()[:, None] * w
    a, b = np.asarray(seat(X), float), np.asarray(leg(X), float)
    sm = np.asarray(C._runion(a, b, r), float)
    return float(((sm < 0) & (np.minimum(a, b) > 0)).sum() * (g[1] - g[0]) ** 2)
m = np.nonzero((psi >= 60) & (psi <= 85))[0]
o = np.argsort(th[m]); idx = m[o]; T = th[idx]
# split into contiguous arcs where the angular step stays under 15 degrees
cut = np.nonzero(np.diff(T) >= 15.0)[0]
runs = np.split(idx, cut + 1)
tot = 0.0; Lall = 0.0
for k, run in enumerate(runs):
    if len(run) < 5: continue
    S = Q[run]; TT = th[run]
    L = float(np.linalg.norm(np.diff(S, axis=0), axis=1).sum()); Lall += L
    picks = run[np.linspace(0, len(run) - 1, min(7, len(run))).astype(int)]
    areas = np.array([area_at(i) for i in picks]); ang = psi[picks]
    # integrate along the arc with the angle that is actually there (trapezoid on the station areas)
    tot += L * float(np.trapezoid(areas, dx=1.0 / (len(areas) - 1))) if len(areas) > 1 else L * areas[0]
    print('arc %d: L %.4f m  angle along it %s  local area/length %s'
          % (k, L, np.array2string(np.round(ang, 1), separator=' '), ' '.join('%.3e' % a for a in areas)), flush=True)
print('TRANSITION total: length %.4f m  angle range %.1f..%.1f deg  station-integrated added volume %.3e m3'
      % (Lall, psi[m].min(), psi[m].max(), tot), flush=True)
print('core', os.popen('git rev-parse --short HEAD').read().strip(), flush=True)
