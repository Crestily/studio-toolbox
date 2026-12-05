"""Measure the junction angle each volume line depends on, then compute the analytic fillet volume AT that angle.
Main's rule: a closed-form comparison is valid only for the population it was derived from - here corners of one angle."""
import sys, os; sys.path.insert(0, '../core'); sys.path.insert(0, '..'); sys.path.insert(0, '.'); sys.path.append('../scenes')
import numpy as np, blend1 as BL
import blend_stair as S
import chair_moulded as CM
from core12 import mesh_extract

def f_theta(th):
    """Added fillet area per unit length for interior angle th (radians): r^2 (cot(th/2) - (pi - th)/2). th = pi/2 gives 1 - pi/4."""
    return 1.0 / np.tan(th / 2) - (np.pi - th) / 2

def angles(V, F, win):
    ang, mid = BL.edge_dihedrals(V, F)
    m = win(mid)
    a = ang[m]
    neg = a[a < 0]                       # concave only; |turn| = normal turn across the junction
    turn = -neg
    th = np.pi - np.radians(turn)
    return dict(n=int(len(a)), n_concave=int(len(neg)),
                turn_med=float(np.median(turn)) if len(neg) else None,
                turn_p10=float(np.percentile(turn, 10)) if len(neg) else None,
                turn_p90=float(np.percentile(turn, 90)) if len(neg) else None,
                theta_med_deg=float(np.degrees(np.median(th))) if len(neg) else None,
                theta_p10_deg=float(np.degrees(np.percentile(th, 10))) if len(neg) else None,
                theta_p90_deg=float(np.degrees(np.percentile(th, 90))) if len(neg) else None)

def psi_field(A, B, h):
    """Angle between the two outward normals at the junction points: the void wedge the fillet fills.
    Measured from the FIELDS, not from a mesh - a 90 deg corner resolved at 2 cells spreads over two ~45 deg mesh edges,
    which is why the mesh turn angle understates it (chair median turn 0.16 deg, p90 15.6)."""
    P = BL.junction_points(A, B, h)
    if len(P) == 0:
        return None
    P, ok = BL.refine_curve(A, B, P, h)
    P = P[ok]
    if len(P) < 10:
        return dict(n=int(len(P)), note='few points on the curve')
    def nrm(F):
        g = np.stack([(np.asarray(F(P + e), float) - np.asarray(F(P - e), float)) / (2 * h)
                      for e in (np.array([h, 0, 0]), np.array([0, h, 0]), np.array([0, 0, h]))], 1)
        return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-30)
    nA, nB = nrm(A), nrm(B)
    c = np.clip(np.einsum('ij,ij->i', nA, nB), -1, 1)
    psi = np.degrees(np.arccos(c))
    return dict(n=int(len(P)), psi_med=float(np.median(psi)), psi_p10=float(np.percentile(psi, 10)),
                psi_p90=float(np.percentile(psi, 90)), f_med=float(f_theta(np.radians(np.median(psi)))),
                f_p10=float(f_theta(np.radians(np.percentile(psi, 10)))),
                f_p90=float(f_theta(np.radians(np.percentile(psi, 90)))))

out = {}
# --- chair leg-seat
P = CM.P; cx, cy = -P['leg_in_x'], -P['leg_in_y']
def wrap(f, lo, hi):
    g = lambda Q: np.asarray(f(Q), float); g.bmin = np.array(lo, float); g.bmax = np.array(hi, float); return g
seat = wrap(CM.seat(), (-0.25, -0.24, 0.36), (0.25, 0.24, 0.47))
leg = wrap(CM.leg(cx, cy), (cx - 0.04, cy - 0.04, -0.04), (cx + 0.04, cy + 0.04, 0.45 - 0.044 + 0.022))
h = 0.003
V, F = BL.plain_union(seat, leg, h)
win = lambda m: (np.abs(m[:, 0] - cx) < 0.06) & (np.abs(m[:, 1] - cy) < 0.06) & (m[:, 2] > 0.33) & (m[:, 2] < 0.45)
a = angles(V, F, win); r = 0.022; L = 0.227
ana90 = L * r * r * f_theta(np.pi / 2)
th = np.radians(a['theta_med_deg'])
ana = L * r * r * f_theta(th)
ps = psi_field(seat, leg, h)
ana_psi = L * r * r * ps['f_med']
out['chair'] = dict(angle=a, psi=ps, h=h, r=r, L=L, analytic90=ana90, analytic_at_psi=ana_psi,
                    excess_at_psi=[3.04e-5 / ana_psi - 1, 3.06e-5 / ana_psi - 1], analytic_at_theta=ana,
                    measured=[3.04e-5, 3.06e-5], excess90=[3.04e-5 / ana90 - 1, 3.06e-5 / ana90 - 1],
                    excess_at_theta=[3.04e-5 / ana - 1, 3.06e-5 / ana - 1])
print('chair', out['chair'], flush=True)
# --- stair tread root
h = 0.0047; r = 0.020
V, F = BL.plain_union(S.cyl, S.treads, h)
rho = lambda m: np.hypot(m[:, 0], m[:, 1])
near = lambda m: (np.abs(rho(m) - S.RC) < 0.035) & (m[:, 2] > 0.05) & (m[:, 2] < S.ZT - 0.05)
a = angles(V, F, near)
Larc = S.N * 2 * (S.RC + 0.2234 * r) * S.SPAN; Lend = S.N * 2 * S.TH
ana90 = Larc * r * r * f_theta(np.pi / 2) + Lend * r * r * f_theta(np.pi / 2)
th = np.radians(a['theta_med_deg'])
ana = Larc * r * r * f_theta(th) + Lend * r * r * f_theta(th)
meas = 3.06e-4
ps = psi_field(S.cyl, BL._union(S.treads), h)
ana_psi = (Larc + Lend) * r * r * ps['f_med']
out['stair'] = dict(angle=a, psi=ps, h=h, r=r, L_arc=Larc, L_end=Lend, analytic90=ana90, analytic_at_psi=ana_psi,
                    excess_at_psi=meas / ana_psi - 1, analytic_at_theta=ana,
                    measured=meas, excess90=meas / ana90 - 1, excess_at_theta=meas / ana - 1)
print('stair', out['stair'], flush=True)
print('core', os.popen('git rev-parse --short HEAD').read().strip(), flush=True)
