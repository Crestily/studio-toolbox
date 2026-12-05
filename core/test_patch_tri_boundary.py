"""patch_tri must keep EVERY boundary sample it was given, and must not fabricate area to do it.

Three defects, all found on 2026-12-05 while isolating a first-order volume rate in the seam route, all in the same twenty
lines of patch_tri, and all silent until something measured them:

1. `rim` was `[keep[k]]` - indices into the input loop used as indices into V. With collinear boundary samples dropped and
   reinserted, that either raised IndexError (small region) or pointed at interior vertices (large region).
2. The collinear-run reinsertion ran `break` after the first edge of a triangle that had a run. Every corner triangle of a
   region has TWO boundary edges, so one run per corner triangle was dropped and the boundary there became a chord. On the
   square below that was half the samples. This is the defect that made the seam route converge first order (0.48 per
   doubling) - with it fixed the same route goes to ~0.40 and its refine-5 error falls 2.4x.
3. Fanning the reinserted polygon from a corner gave triangles with EXACTLY ZERO area in parameter space whenever the
   samples were collinear with that corner (which is what a seam line is), and three points on a curved surface along one
   parameter line do span a real 3D triangle - so those faces carried 3D area with no uv footprint. Fanned from the
   triangle's centroid instead, every face has positive area and the same region converges at 0.25 per doubling.

The body here is closed with a vertical wall, wound outward from the CCW polygon, because a region that does not lie on the
z0 plane is not a body on its own: the first version of this measurement compared an open patch and reported +1950 mm3.
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'core'))
sys.path.insert(0, os.path.join(HERE, 'scenes'))
import trimbool1 as tb          # noqa: E402
import bool1                    # noqa: E402
from trimbool1_bodies import hills, height_patch   # noqa: E402

Z0 = 10.0
# the region's volume above z0, from the boundary-conforming quadrature: -1931.164238510 at N=80 and -1931.164238559 at
# N=160 (difference 4.96e-08), and independently -1931.170869 from a 120x120 uv midpoint rule with the xy Jacobian.
V_REF = 1931.164238559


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


def body(S, P, refine):
    top = tb.patch_tri(S, P, refine=refine)
    bot = tb.patch_tri(S, P, refine=0, z=Z0)
    rt = [int(i) for i in top['rim']]
    rb = [int(i) for i in bot['rim']]
    V = np.vstack([top['V'], bot['V']])
    F = [tuple(int(x) for x in f) for f in top['F']]
    F += [tuple(int(x) + len(top['V']) for x in f[::-1]) for f in bot['F']]
    for k in range(len(rt)):
        a, b = rt[k], rt[(k + 1) % len(rt)]
        c, d = rb[(k + 1) % len(rt)] + len(top['V']), rb[k] + len(top['V'])
        out = np.array([V[b][1] - V[a][1], -(V[b][0] - V[a][0]), 0.0])
        if float(np.dot(np.cross(V[b] - V[a], V[d] - V[a]), out)) < 0.0:
            F.append((a, b, c)); F.append((a, c, d))
        else:
            F.append((a, c, b)); F.append((a, d, c))
    return np.array(V, float), np.array(F, int)


def main():
    h2 = hills()
    S = height_patch(lambda x, y: float(h2(x, y)), name='hills')
    P = square_loop()
    top = tb.patch_tri(S, P, refine=2)

    # 1. the rim is the loop, in order, and every sample of it is on the patch boundary
    rim = [int(i) for i in top['rim']]
    assert len(rim) == len(P), 'rim has %d samples for a %d-sample loop' % (len(rim), len(P))
    got = top['V'][rim][:, :2]
    want = np.array([S.point(float(u), float(v))[:2] for u, v in P])
    err = float(np.abs(got - want).max())
    assert err < 1e-12, 'rim is not the loop: max |xy| difference %.3e' % err

    # 2. the boundary is exactly the rim: no edge has one face unless it is a rim edge, none has more than two
    from collections import Counter
    cnt = Counter()
    for f in top['F']:
        for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
            cnt[(min(int(a), int(b)), max(int(a), int(b)))] += 1
    one = [e for e, c in cnt.items() if c == 1]
    over = [e for e, c in cnt.items() if c > 2]
    assert len(one) == len(P), '%d one-face edges for a %d-sample rim' % (len(one), len(P))
    assert not over, '%d edges shared by more than two faces' % len(over)

    # 3. no face has zero area in parameter space: a zero-uv-area face on a curved surface carries 3D area with no uv
    #    footprint, which is a volume that never shrinks with refinement
    zero = 0
    for f in top['F']:
        a, b, c = top['V'][f[0]], top['V'][f[1]], top['V'][f[2]]
        ar = 0.5 * ((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
        if abs(ar) <= 1e-14:
            zero += 1
    assert zero == 0, '%d faces have zero area in parameter space' % zero

    # 4. and the closed body's volume converges at 0.25 per doubling on a region whose boundary is four straight edges
    #    with collinear samples on them: a straight boundary edge is not by itself a first-order defect
    prev = None
    for lv in (2, 3):
        V, F = body(S, P, lv)
        chk = bool1.check((V, F))
        assert chk['closed'] and int(chk['boundary_edges']) == 0 and int(chk['nonmanifold_edges']) == 0, \
            'body at refine %d is not closed and clean: %r' % (lv, chk)
        e = abs(abs(float(chk['volume'])) - V_REF)   # the body sits below z0, so its outward volume is negative
        if prev is not None:
            ratio = e / prev
            assert ratio < 0.35, 'volume error ratio %.3f at refine %d is not second order' % (ratio, lv)
        prev = e
    print('patch_tri boundary pin: OK (rim %d samples, %d faces, no zero-area faces, |volume| %.6f vs %.6f, ratio %.3f)'
          % (len(P), len(top['F']), abs(float(chk['volume'])), V_REF, ratio))


if __name__ == '__main__':
    main()
