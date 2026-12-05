"""Is a STRAIGHT boundary edge what makes patch_tri converge first order?

The seam route converges at ~0.48 per doubling where the whole-loop route converges at 0.25-0.33, and the one structural
difference between the two regions is that the seam route's region has a long STRAIGHT edge in parameter space (the seam
line) whose samples are collinear in uv, while the whole loop's boundary is curved everywhere and drops nothing.

This measures that difference alone: a square region on the same surface, 18 samples per edge (all collinear, exactly what
a seam line is), against the exact volume of that region from the boundary-conforming quadrature.

The body is closed the way the seam route closes one - a base patch at z0 plus a WALL strip between the two rims - because
a square region does not lie on the z0 plane, so a bare top patch has an open rim. The first attempt at this measurement
compared a body that was not a body (19.4 mm3, 136 boundary edges, 64 non-manifold edges at refine 2); that is the same
mistake F4 records, one level up.

The reference: scripts/trim1_quad.py quad_conforming on this polygon gives -1931.164238510 at N=80 and -1931.164238559 at
N=160, a difference of 4.96e-08, so it is converged and not in question. It is stored here as a constant with that
provenance rather than recomputed (84 s of a 120 s window). Recompute it if the surface, z0 or the region changes.

Usage: python3 scripts/trim1_straightedge.py
"""
import os
import sys
import time
import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'core'))
sys.path.insert(0, os.path.join(HERE, 'scenes'))
import trimbool1 as tb          # noqa: E402
import bool1                    # noqa: E402
from trimbool1_bodies import hills, height_patch   # noqa: E402

Z0 = 10.0
V_REF = 1931.164238559      # the region's volume above z0, in the body's own sign convention


def square_loop(c0=0.62, c1=0.75, n=18):
    pts = []
    for k in range(n):
        pts.append((c0 + (c1 - c0) * k / n, c0))
    for k in range(n):
        pts.append((c1, c0 + (c1 - c0) * k / n))
    for k in range(n):
        pts.append((c1 - (c1 - c0) * k / n, c1))
    for k in range(n):
        pts.append((c0, c1 - (c1 - c0) * k / n))
    return np.array(pts, float)


def build(S, P, refine):
    """Top patch + base at z0 + a wall between the two rims. Both rims are the same polygon in the same order (patch_tri
    derives the rim from the input loop), so the wall is one quad per rim edge; the wall is planar, so it is exact and its
    only job is to make the body closed."""
    top = tb.patch_tri(S, P, refine=refine)
    bot = tb.patch_tri(S, P, refine=0, z=Z0)
    rt = [int(i) for i in top['rim']]
    rb = [int(i) for i in bot['rim']]
    if len(rt) != len(rb):
        raise ValueError('rims differ in length: %d vs %d' % (len(rt), len(rb)))
    V = np.vstack([top['V'], bot['V']])
    F = [tuple(int(x) for x in f) for f in top['F']]
    F += [tuple(int(x) + len(top['V']) for x in f[::-1]) for f in bot['F']]
    rt = [int(i) for i in top['rim']]
    rb = [int(i) + len(top['V']) for i in bot['rim']]
    for k in range(len(rt)):
        a, b = rt[k], rt[(k + 1) % len(rt)]
        c, d = rb[(k + 1) % len(rt)], rb[k]
        # outward for a CCW polygon in xy is (dy, -dx) on the edge a->b; the wall must be wound so its normal agrees,
        # otherwise the closed mesh has a globally inconsistent orientation and its volume is off by twice the wall's
        # divergence term. Measured 2026-12-05: the wrong winding left a fixed +7.5 mm3 on a 1931 mm3 body that did not
        # shrink with refinement, which reads exactly like a first-order defect and is not one.
        out = np.array([V[b][1] - V[a][1], -(V[b][0] - V[a][0]), 0.0])
        n = np.cross(V[b] - V[a], V[d] - V[a])
        if float(np.dot(n, out)) < 0.0:
            F.append((a, b, c))
            F.append((a, c, d))
        else:
            F.append((a, c, b))
            F.append((a, d, c))
    return np.array(V, float), np.array(F, int)


def main():
    h2 = hills()
    S = height_patch(lambda x, y: float(h2(x, y)), name='hills')
    P = square_loop()
    print('square region in uv, %d boundary samples (18 per edge, all collinear - a seam line is the same thing)' % len(P))
    print('exact reference %.6f mm3 (conforming quadrature; N=80 vs N=160 differ by 4.96e-08)' % V_REF)
    print('| refine | faces | volume | error | ratio | bnd | nonmf | closed | rim samples | build s |')
    print('|---|---|---|---|---|---|---|---|---|---|')
    n_rim = len(tb.patch_tri(S, P, refine=0)['rim'])
    prev = None
    for lv in (2, 3, 4, 5):
        t0 = time.time()
        V, F = build(S, P, lv)
        chk = bool1.check((V, F))
        # This region sits BELOW z0 (the surface height in it is 0.2-5.2, not 19), so the surface patch is the body's
        # LOWER boundary and the winding that makes the volume positive is the opposite of the seam route's. Pick the
        # outward orientation from the sign of the volume rather than hard-coding it: closed and non-manifold counts do
        # not depend on the global orientation, and the magnitude is what is compared with the reference.
        if float(chk['volume']) < 0.0:
            chk = bool1.check((V, F[:, ::-1]))
        dt = time.time() - t0
        e = float(chk['volume']) - V_REF
        print('| %d | %d | %.6f | %+.6f | %s | %d | %d | %s | %d | %.2f |'
              % (lv, int(chk['tris']), float(chk['volume']), e,
                 ('%.3f' % abs(e / prev)) if prev else '-',
                 int(chk['boundary_edges']), int(chk['nonmanifold_edges']), chk['closed'], n_rim, dt))
        sys.stdout.flush()
        prev = e
    print('')
    print('A straight boundary edge is the cause if the ratio sits near 0.48; it is not if it sits near 0.25.')


if __name__ == '__main__':
    main()
