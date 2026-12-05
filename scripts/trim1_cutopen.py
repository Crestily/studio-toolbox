"""Where are the 8 boundary edges of the conforming-cut body, and what are they made of?

Main's reading (11:19): "the seam is welded and the sheets are not, so the cut is closing along the crossing and leaving each
sheet's own boundary open - a stitching problem at the crossing". This measures it instead of agreeing with it: every boundary
edge of the welded body, with its endpoints in uv, in xyz, and how far each endpoint is from the base plane Z0.

Usage: python3 scripts/trim1_cutopen.py [refine]
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ('core', 'scenes', 'scripts'):
    sys.path.insert(0, os.path.join(HERE, d))
import trimbool1 as tb          # noqa: E402
import bool1                    # noqa: E402
import cutconform1 as cc        # noqa: E402
from trimbool1_bodies import hills, height_patch   # noqa: E402
from trim1_halfbody import load_loop, seam_u, Z0   # noqa: E402

VREF = 1892.369709189


def boundary_edges(F):
    from collections import Counter
    c = Counter()
    for tri in F:
        for e in range(3):
            a, b = int(tri[e]), int(tri[(e + 1) % 3])
            c[(min(a, b), max(a, b))] += 1
    return [k for k, v in c.items() if v == 1]


def main(argv):
    lv = int(argv[1]) if len(argv) > 1 else 2
    h2 = hills()
    S = height_patch(lambda x, y: float(h2(x, y)), name='hills')
    loop = load_loop()
    zl = np.array([S.point(float(u), float(v))[2] for u, v in loop])
    print('the loop is where the surface meets the plane: max |z - Z0| over its %d samples = %.3e mm' % (len(loop), np.abs(zl - Z0).max()))

    v_mid = 0.5 * (loop[:, 1].min() + loop[:, 1].max())
    u22 = seam_u(S, v_mid)
    r = cc.cut(S, loop, 0, u22, refine=lv, chord_crossing_open_body=True)
    V, uv = r['V'], r['uv']
    Vb = np.column_stack([V[:, 0], V[:, 1], np.full(len(V), Z0)])
    parts = [dict(V=V, F=r['FA']), dict(V=V, F=r['FB']), dict(V=Vb, F=r['FA'][:, ::-1]), dict(V=Vb, F=r['FB'][:, ::-1])]
    Vw, Fw, _m = tb.weld_and_check(parts)
    ck = bool1.check((Vw, Fw))
    print('refine %d: faces %d, closed %s, manifold %s, boundary %d, non-manifold %d, chi %s, volume %.4f (ref %.4f, %+.3f)'
          % (lv, int(ck['tris']), ck['closed'], ck['manifold'], int(ck['boundary_edges']), int(ck['nonmanifold_edges']),
             ck.get('chi'), float(ck['volume']), VREF, float(ck['volume']) - VREF))

    be = boundary_edges(Fw)
    print('boundary edges: %d' % len(be))
    # map each welded vertex back to a uv: the weld is a union of the parts' vertices, so match by position
    alluv = np.vstack([uv, uv])          # top and base share (u,v) by construction
    def uvof(i):
        P = Vw[i]
        if abs(P[2] - Z0) < 1e-9:
            # base vertex: match on xy against the top set
            k = int(np.argmin(np.linalg.norm(V[:, :2] - P[:2], axis=1)))
            return uv[k], 'base'
        k = int(np.argmin(np.linalg.norm(V - P, axis=1)))
        return uv[k], 'top'
    for (a, b) in be:
        pa, pb = Vw[a], Vw[b]
        ua, ka = uvof(a); ub, kb = uvof(b)
        print('  edge %4d-%4d  %s/%s  uv (%8.5f,%8.5f)-(%8.5f,%8.5f)  z-Z0 %+9.2e %+9.2e  |xy| %.3f' %
              (a, b, ka, kb, ua[0], ua[1], ub[0], ub[1], pa[2] - Z0, pb[2] - Z0, np.linalg.norm(pa[:2] - pb[:2])))

    # the crossing vertices themselves: where the seam meets the loop
    seam = np.array(r['seam'], int)
    print('seam vertices: %d; the two ends in uv:' % len(seam))
    ends = sorted(seam, key=lambda i: uv[i][1])[:2] + sorted(seam, key=lambda i: uv[i][1])[-2:]
    for i in ends:
        print('   v%-4d uv (%8.5f,%8.5f)  z-Z0 %+9.2e' % (i, uv[i][0], uv[i][1], V[i][2] - Z0))


if __name__ == '__main__':
    main(sys.argv)
