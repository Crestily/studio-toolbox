"""Where are the self-intersections in the closed freeform case (build C)? Annotate each crossing with u, local curvature radius, and roll rate per station."""
import sys
import numpy as np
from scipy.spatial import cKDTree
sys.path[:0] = ['/tmp/studio-toolbox/core']
import form1 as F
import formcheck1 as K
import core41 as C

RAIL = np.array([[0, 0, 0], [0.22, 0.055, 0.075], [0.50, 0.030, 0.115], [0.76, -0.055, 0.070], [0.98, -0.020, -0.020]])
KS = [F.Key(0.00, F.bump(0, 0, 24), 0.030, 0.030, roll=0.0),
      F.Key(0.22, F.bump(0, 0, 24), 0.072, 0.052, roll=14.0),
      F.Key(0.52, F.bump(0, 0, 24), 0.100, 0.068, roll=38.0),
      F.Key(0.78, F.bump(0, 0, 24), 0.068, 0.082, roll=16.0),
      F.Key(1.00, F.bump(0, 0, 24), 0.024, 0.024, roll=0.0)]

m = F.Mass(RAIL, KS, cap='round')
V, Fc = m.mesh(h=0.006, k=0.01, feasible=False)
M = K.Mesh(V, Fc)
print('closed', M.all_closed, 'boundary', M.n_boundary_edges)

# --- same broad/narrow phase as formcheck1.self_intersections, but returning the pairs
tol = 0.02 * M.edge_median
tri = V[Fc]
CEN = tri.mean(1)
rad = np.linalg.norm(tri - CEN[:, None, :], axis=2).max(1)
N = K.face_normals(V, Fc)
tree = cKDTree(CEN)
rq = 2.0 * np.percentile(rad, 99.0) + tol
pi, pj = [], []
for i0 in range(0, len(Fc), 20000):
    idx = np.arange(i0, min(i0 + 20000, len(Fc)))
    for a_, lst in zip(idx, tree.query_ball_point(CEN[idx], rq)):
        for b_ in lst:
            if b_ > a_:
                pi.append(a_); pj.append(b_)
pi = np.asarray(pi); pj = np.asarray(pj)
close = np.linalg.norm(CEN[pi] - CEN[pj], axis=1) < (rad[pi] + rad[pj] + tol)
pi, pj = pi[close], pj[close]
shared = np.zeros(len(pi), bool)
for k in range(3):
    for mm in range(3):
        shared |= (Fc[pi, k] == Fc[pj, mm])
pi, pj = pi[~shared], pj[~shared]
dj = np.stack([np.einsum('ij,ij->i', N[pi], tri[pj, q] - tri[pi, 0]) for q in range(3)], 1)
di = np.stack([np.einsum('ij,ij->i', N[pj], tri[pi, q] - tri[pj, 0]) for q in range(3)], 1)
hit = (dj.max(1) > tol) & (dj.min(1) < -tol) & (di.max(1) > tol) & (di.min(1) < -tol)
H = np.stack([pi[hit], pj[hit]], 1)
print('crossing pairs', len(H))

# --- arc-length frame along the spine
P = np.asarray(C.spline(RAIL, ds=0.002), float)
s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
s /= s[-1]
d1 = np.gradient(P, axis=0)
d2 = np.gradient(d1, axis=0)
sp = np.linalg.norm(d1, axis=1)
cr = np.linalg.norm(np.cross(d1, d2), axis=1)
Rloc = np.where(cr > 1e-12, sp ** 3 / np.maximum(cr, 1e-12), np.inf)

mid = 0.5 * (CEN[H[:, 0]] + CEN[H[:, 1]])
d = ((mid[:, None, :] - P[None, :, :]) ** 2).sum(-1)
near = d.argmin(1)
u = s[near]
off = np.sqrt(d.min(1))
print('crossings by u tenth:', np.histogram(u, bins=10, range=(0, 1))[0].tolist())
print('u percentiles 5/25/50/75/95:', np.round(np.percentile(u, [5, 25, 50, 75, 95]), 3).tolist())
print('R at crossing m 5/50/95:', np.round(np.percentile(Rloc[near], [5, 50, 95]), 3).tolist())
print('offset from spine mm 5/50/95:', np.round(np.percentile(off, [5, 50, 95]) * 1000, 1).tolist())

# --- roll per station
us = np.linspace(0, 1, 401)
j, t = m._weights(us)
roll = np.array([m._lin(jj, tt, [k.roll for k in KS]) for jj, tt in zip(j, t)])
arc = s[-1]
dr = np.abs(np.gradient(roll, us)) / (np.gradient(us) * arc) * (np.pi / 180)   # rad per metre
print('roll rate rad/m 5/50/95 at crossings:',
      np.round(np.percentile(np.interp(u, us, dr), [5, 50, 95]), 2).tolist())
print('max roll rate rad/m %.2f at u %.2f; max R %.3f' % (dr.max(), us[dr.argmax()], Rloc.min()))
print('ring spacing median edge mm %.2f' % (M.edge_median * 1000))
