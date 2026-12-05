"""PINS for core/sweep1 - the swept tube is judged by numbers, not by existing.

Every case must be CLOSED (no boundary edge), chi +2 (validated first: an odd chi would mean a pinch and the genus
reading would be meaningless), and carry ZERO degenerate faces. Volumes are checked against the analytic solid
because a closed surface with the wrong winding or a missing fan still passes every topology test.

THE CASE THAT MATTERS: a taper to r = 0. That is the claw, and it is the case the tail's vane grids fail (22
zero-area triangles at a collapsed tip row, which is what PRIM_TIP_FLOOR in the scene papers over).
"""
import sys
import numpy as np
import sweep1 as SW

DEG = 1e-12          # m^2 - a face smaller than this is degenerate


def stats(V, F):
    e = np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    uniq, cnt = np.unique(e, axis=0, return_counts=True)
    boundary = int((cnt == 1).sum())
    d = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    _, dc = np.unique(d, axis=0, return_counts=True)
    # A CLOSED SURFACE WITH INCONSISTENT WINDING still reports boundary 0 and chi +2 and passes every topology
    # test - my first taper came out at HALF its analytic volume for exactly this reason, one fan flipped against
    # the sides. Each directed edge of a closed, consistently oriented surface appears exactly once.
    bad = int((dc > 1).sum())
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    return boundary, int((area < DEG).sum()), SW.chi(V, F), bad


def case(name, V, F, vol_ok=None, want_vol=None, tol=0.015):
    b, d, x, w = stats(V, F)
    ok = (b == 0) and (d == 0) and (x == 2) and (w == 0)
    line = "  %-26s boundary %3d  degenerate %3d  chi %+3d  winding %3d" % (name, b, d, x, w)
    if want_vol is not None:
        got = SW.volume(V, F)
        # A WHOLLY INVERTED SOLID IS CLOSED, MANIFOLD, chi +2 AND NEGATIVE-VOLUME. "within 1.5 % of analytic"
        # written as an absolute difference passes it, so the sign is asserted on its own line.
        if not (got > 0.0):
            print("  %-26s signed volume %.6e is NOT POSITIVE - the solid is inside out  FAIL" % (name, got))
            return False
        rel = abs(got - want_vol) / want_vol
        line += "  volume %.6e vs %.6e (%.2f %%, limit %.1f %%)" % (got, want_vol, 100 * rel, 100 * tol)
        ok = ok and rel < tol
    print(line + ("  PASS" if ok else "  FAIL"))
    return ok


def main():
    ok = True
    # 1. a straight cylinder: both ends are rings, so both ends are capped by a fan to their own centre
    L, r, n = 0.100, 0.010, 24
    P = np.array([[0.0, 0.0, 0.0], [0.0, 0.0, L / 2], [0.0, 0.0, L]])
    V, F = SW.sweep_tube(P, r, n=n)
    ok &= case("cylinder r10 L100", V, F, want_vol=np.pi * r * r * L)
    # 2. THE CLAW: a taper to a point, which must be an apex and not a collapsed ring
    L2, r2 = 0.050, 0.010
    P2 = np.array([[0.0, 0.0, 0.0], [0.0, 0.0, L2 / 2], [0.0, 0.0, L2]])
    V, F = SW.sweep_tube(P2, np.array([r2, r2 * 0.5, 0.0]), n=n)
    ok &= case("taper to a point (claw)", V, F, want_vol=np.pi * r2 * r2 * L2 / 3.0, tol=0.06)
    # 3. a curved taper to a point: parallel transport must not twist the section into itself
    t = np.linspace(0.0, np.pi / 2, 12)
    P3 = np.stack([0.040 * np.sin(t), np.zeros_like(t), 0.040 * (1.0 - np.cos(t))], 1)
    V, F = SW.sweep_tube(P3, np.linspace(0.008, 0.0, 12), n=n)
    ok &= case("curved taper to a point", V, F)
    # 4. a blunt toe: wide at the root, narrow but NOT zero at the tip
    P4 = np.array([[0.0, 0.0, 0.0], [0.030, 0.0, -0.004], [0.060, 0.0, -0.008]])
    V, F = SW.sweep_tube(P4, np.array([0.0095, 0.0075, 0.0062]), n=n)
    ok &= case("blunt toe (ring end)", V, F)
    # 5. a PLATE: a superellipse section, which is what a tail is. Volume against the superellipse prism.
    from math import gamma
    w5, h5, L5, e5 = 0.0063, 0.0743, 0.100, 2.6
    P5 = np.array([[0.0, 0.0, 0.0], [0.0, 0.0, L5 / 2], [0.0, 0.0, L5]])
    V, F = SW.sweep_tube(P5, w5, h5, n=n, e=e5)
    A = 4.0 * w5 * h5 * gamma(1 + 1 / e5) ** 2 / gamma(1 + 2 / e5)
    ok &= case("plate (superellipse e2.6)", V, F, want_vol=A * L5, tol=0.03)
    print("PASSED" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
