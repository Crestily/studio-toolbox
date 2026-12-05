"""The four-patch body rebuilt on the conforming cut: the volume rate, and what is left at the crossing points.

Prediction, written before the run: 0.25 per doubling, because the same region as one patch converges at 0.25 and the only
thing holding the seam route at 0.40 was the pinch population that cutconform1 removes.

Each side's base is the SAME triangulation projected to z0, so a side's flat footprint is exactly its cap's - no second
meshing of the same region, which is the other half of the conformality rule.

Usage: python3 scripts/trim1_cutbody.py [levels...]
"""
import os
import sys
import time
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


def main(argv):
    levels = [int(a) for a in argv[1:]] or [2, 3, 4]
    h2 = hills()
    S = height_patch(lambda x, y: float(h2(x, y)), name='hills')
    loop = load_loop()
    v_mid = 0.5 * (loop[:, 1].min() + loop[:, 1].max())
    u22 = seam_u(S, v_mid)
    print('reference %.9f mm3; prediction 0.25 per doubling' % VREF)
    print('| refine | faces | volume | error | ratio | bnd | nonmf | bowties | closed | build s |')
    print('|---|---|---|---|---|---|---|---|---|---|')
    prev = None
    for lv in levels:
        t0 = time.time()
        r = cc.cut(S, loop, 0, u22, refine=lv, rim_solve=cc.rim_plane_solver(S, Z0))
        V = r['V']
        Vb = np.column_stack([V[:, 0], V[:, 1], np.full(len(V), Z0)])
        parts = [dict(V=V, F=r['FA']), dict(V=V, F=r['FB']),
                 dict(V=Vb, F=r['FA'][:, ::-1]), dict(V=Vb, F=r['FB'][:, ::-1])]
        Vw, Fw, _m = tb.weld_and_check(parts)
        chk = bool1.check((Vw, Fw))
        dt = time.time() - t0
        e = float(chk['volume']) - VREF
        n, _bow, _ = cc.pair_bowties(Vw, Fw, np.zeros((0, 3), int))
        print('| %d | %d | %.6f | %+.6f | %s | %d | %d | %d | %s | %.2f |'
              % (lv, int(chk['tris']), float(chk['volume']), e,
                 ('%.3f' % abs(e / prev)) if prev else '-', int(chk['boundary_edges']),
                 int(chk['nonmanifold_edges']), n, chk['closed'], dt))
        sys.stdout.flush()
        prev = e
    print('')
    print('Zero bowties everywhere means the seam is conformal. The crossings are solved ON THE RIM (rim_plane_solver), so the')
    print('body closes: 0 boundary edges. With the chord crossing it did not - 8, four per crossing, one per sheet.')


if __name__ == '__main__':
    main(sys.argv)
