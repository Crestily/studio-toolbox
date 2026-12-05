"""How far the seam stops short of each crossing, per refinement level. The rim's own convergence, isolated.

The cut can only create a vertex on an EDGE of the triangulation, and the region rim's edges are the loop's own samples because
patch_tri never subdivides a boundary edge. So the seam reaches the rim only where a rim sample lies on the cut line, and
otherwise it stops at the last interior edge.

PREDICTION, written before the run: the shortfall is CONSTANT in h, because the loop's sample spacing does not change when the
interior is refined - the crossing keeps landing between the same two rim samples. A constant shortfall is the signature of a
topological defect (the same reading as a constant boundary-edge count), and it is the number that must go to zero when the rim
becomes refinable. If instead it falls, the rim was already reaching and something else explains the 8 open edges.

Usage: python3 scripts/trim1_crossgap.py [levels...]
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ('core', 'scenes', 'scripts'):
    sys.path.insert(0, os.path.join(HERE, d))
import trimbool1 as tb          # noqa: E402
import cutconform1 as cc        # noqa: E402
from trimbool1_bodies import hills, height_patch   # noqa: E402
from trim1_halfbody import load_loop, seam_u, Z0   # noqa: E402


def main(argv):
    levels = [int(a) for a in argv[1:]] or [2, 3, 4, 5]
    h2 = hills()
    S = height_patch(lambda x, y: float(h2(x, y)), name='hills')
    loop = load_loop()
    v_mid = 0.5 * (loop[:, 1].min() + loop[:, 1].max())
    u22 = seam_u(S, v_mid)
    sp = tb.split_loop(S, loop, lambda q: float(S.point(float(q[0]), float(q[1]))[2]) - Z0,
                       axis=0, value=u22, tol=1e-12, label='x')
    cr = [S.point(float(q[0]), float(q[1])) for q in sp['crossings']]
    print('prediction: the shortfall is CONSTANT in h, because the loop sample spacing does not change with the interior')
    print('| refine | shortfall crossing 1 (mm) | shortfall crossing 2 (mm) | ratio 1 | ratio 2 |')
    print('|---|---|---|---|---|')
    prev = None
    for lv in levels:
        r = cc.cut(S, loop, 0, u22, refine=lv, chord_crossing_open_body=True)
        V = r['V']
        d = []
        for c in cr:
            i = int(np.argmin(np.linalg.norm(V - c[None, :], axis=1)))
            d.append(float(np.linalg.norm(V[i] - c)))
        r1 = ('%.3f' % (d[0] / prev[0])) if prev else '-'
        r2 = ('%.3f' % (d[1] / prev[1])) if prev else '-'
        print('| %d | %.6e | %.6e | %s | %s |' % (lv, d[0], d[1], r1, r2))
        sys.stdout.flush()
        prev = d


if __name__ == '__main__':
    main(sys.argv)
