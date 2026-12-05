"""Scratch: does a bicubic Coons patch with prescribed cross-boundary derivatives carry exact G1 on BOTH shared edges?

If this works, core/vertex1.py is a lift of it. If it does not, the finding is the answer and nothing goes into core.

The construction: a square-domain bicubic Hermite (Coons) patch whose boundary data is
  edge 1 (t=0)  = neighbour B's free edge,   dS/dt(s,0) = B's cross-boundary direction, negated (the patch sits on the other side)
  edge 2 (s=0)  = neighbour C's free edge,   dS/ds(0,t) = C's cross-boundary direction, negated
  far sides     = designer's choice, here straight lines to a far corner
  twists        = 0 (they are free; a twist only changes the interior, not the G1 along the two shared edges)

Run: python3 scripts/vertex1_scratch.py
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ('core', 'scenes', 'scripts'):
    sys.path.insert(0, os.path.join(HERE, d))
import freeform1 as ff          # noqa: E402
from freeform1_vertex import patch_A, cont, angle   # noqa: E402


def h00(s): return 2 * s ** 3 - 3 * s ** 2 + 1
def h10(s): return s ** 3 - 2 * s ** 2 + s
def h01(s): return -2 * s ** 3 + 3 * s ** 2
def h11(s): return s ** 3 - s ** 2


def coons(M, s, t):
    """S(s,t) = H(s)^T M H(t), M the 4x4 of [P, dP/dt, dP/ds, twist] data."""
    Hs = np.array([h00(s), h10(s), h01(s), h11(s)])
    Ht = np.array([h00(t), h10(t), h01(t), h11(t)])
    return np.einsum('i,ijk,j->k', Hs, M, Ht)


def build(B, C, nf=9):
    """The patch filling the wedge between B's free edge (row 0) and C's free edge (row 0)."""
    nu = B.P.shape[1]
    s = np.linspace(0, 1, nu)
    # edge 1: B's row 0, from V outward. edge 2: C's row 0, from V outward.
    E1 = np.array([B.point(0.0, float(u)) for u in s])      # B's v=0 edge
    E2 = np.array([C.point(float(u), 0.0) for u in s])      # C's u=0 edge
    V = 0.5 * (E1[0] + E2[0])
    # the cross-boundary directions of the neighbours at those edges, negated: the patch leaves on the far side
    T1 = np.array([-np.asarray(B.derivs(0.0, float(u))[2], float) for u in s])   # -Sv of B
    T2 = np.array([-np.asarray(C.derivs(float(u), 0.0)[1], float) for u in s])   # -Su of C
    # scale the cross tangents to a fraction of the edge length so the patch is well shaped
    L1 = np.linalg.norm(E1[-1] - V); L2 = np.linalg.norm(E2[-1] - V)
    T1 *= 0.5 * L1 / np.maximum(np.linalg.norm(T1, axis=1, keepdims=True), 1e-15)
    T2 *= 0.5 * L2 / np.maximum(np.linalg.norm(T2, axis=1, keepdims=True), 1e-15)
    far1, far2 = E1[-1], E2[-1]
    F = V + 1.35 * ((far1 - V) + (far2 - V))
    # far sides as straight lines, with their own end tangents so the far boundary is smooth
    C3 = lambda u: far2 + (F - far2) * u      # s=1 side, from far2 to F
    C4 = lambda u: far1 + (F - far1) * u      # t=1 side, from far1 to F

    def M_of(si, ti):
        # bilinear corners + prescribed cross derivatives at t=0 and s=0; far-side derivatives from the straight lines
        P00 = V
        P01 = E2[0] if ti == 0 else None
        return None

    def grid(n=33):
        g = np.linspace(0, 1, n)
        P = np.zeros((n, n, 3))
        for i, si in enumerate(g):
            for j, tj in enumerate(g):
                P[i, j] = point(si, tj)
        return P

    def point(si, tj):
        # boundary curves
        e1 = E1[min(len(E1) - 1, int(round(si * (len(E1) - 1))))]
        e2 = E2[min(len(E2) - 1, int(round(tj * (len(E2) - 1))))]
        t1 = T1[min(len(T1) - 1, int(round(si * (len(T1) - 1))))]
        t2 = T2[min(len(T2) - 1, int(round(tj * (len(T2) - 1))))]
        c3 = C3(si)          # s=1 edge
        c4 = C4(tj)          # t=1 edge
        # Coons with derivative blending in both directions (bicubically blended, twists zero)
        blend = (h00(tj) * e1 + h01(tj) * c3 + h10(tj) * t1
                 + h00(si) * e2 + h01(si) * c4 + h10(si) * t2)
        corr = (h00(si) * h00(tj) * V + h01(si) * h00(tj) * far1 + h00(si) * h01(tj) * far2
                + h01(si) * h01(tj) * F)
        return blend - corr

    P = grid(25)
    return ff.interpolate_grid(P, p=3, q=3, name='wedge'), P, (E1, E2, T1, T2, V)


def main():
    A, a, b = patch_A(120.0)
    V = A.P[0, 0].copy()
    B = cont(A, 'v0', 0.25, 1)
    At = A.swap_uv()
    C0 = cont(At, 'v0', 0.25, 1)
    far = C0.P[:, 3:].transpose(1, 0, 2).copy(); far[:, 0] = B.P[0, 3:]
    C = ff.continue_surface(At, 'v0', 0.25, 1, far)
    S, P, (E1, E2, T1, T2, V) = build(B, C)
    print('patch grid %s, uv area sanity %.4f' % (P.shape, 0.0))
    # G0 along both shared edges
    g0_1 = max(np.linalg.norm(S.point(0.0, u) - B.point(0.0, u)) for u in np.linspace(0, 1, 9))
    g0_2 = max(np.linalg.norm(S.point(u, 0.0) - C.point(u, 0.0)) for u in np.linspace(0, 1, 9))
    print('G0 along B edge %.3e mm, along C edge %.3e mm' % (g0_1, g0_2))
    # G1: the patch's cross-boundary derivative against the neighbour's, negated
    worst1 = worst2 = 0.0
    for u in np.linspace(0.02, 0.98, 9):
        dS = np.asarray(S.derivs(0.0, float(u))[2], float)      # dS/dt at t=0
        dB = -np.asarray(B.derivs(0.0, float(u))[2], float)
        worst1 = max(worst1, angle(dS, dB))
        dS2 = np.asarray(S.derivs(float(u), 0.0)[1], float)     # dS/ds at s=0
        dC = -np.asarray(C.derivs(float(u), 0.0)[1], float)
        worst2 = max(worst2, angle(dS2, dC))
    print('G1 worst angle along B edge %.6f deg, along C edge %.6f deg' % (worst1, worst2))
    _, Su, Sv = A.derivs(0.0, 0.0)[:3]
    corner = angle(np.asarray(S.derivs(0.0, 0.0)[1], float), np.asarray(S.derivs(0.0, 0.0)[2], float))
    print('corner angle of the patch at V: %.6f deg (the wedge is %.6f)' % (corner, angle(-np.asarray(Sv, float), -np.asarray(Su, float))))


if __name__ == '__main__':
    main()
