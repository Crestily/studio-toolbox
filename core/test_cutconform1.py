"""The conforming cut's pass condition, with a control that can actually fail.

docs/CONFORMALITY.md's rule for a stage that makes two surfaces meet: the shared representation must be refinable on both
sides at once and a function of the cell. core/cutconform1.cut does that by triangulating the region ONCE and cutting that one
triangulation, keyed by edge rather than by coordinate, so both sides take the same vertex ids and the same seam segments.

WHAT WAS WRONG BEFORE, measured: each cap meshed ALONE has zero bowtie vertices, and welding two independently meshed caps
gave 4, 44 and 240 bowtie vertices at refine 2, 3 and 4 - all on the seam, all two-fan. The sides agreed on the seam points
and disagreed about which boundary EDGES they use at them.

THE CONTROLS, and why the second one is not the same region with the seam removed (which could never fail):
  positive: the OLD route's two caps, welded - a body known to have bowties. If the detector goes blind this fails.
  clean:    the whole region as one patch - a body known to have none.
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
from trim1_halfbody import load_loop, seam_u, seam_samples, Z0   # noqa: E402


def main():
    h2 = hills()
    S = height_patch(lambda x, y: float(h2(x, y)), name='hills')
    loop = load_loop()
    v_mid = 0.5 * (loop[:, 1].min() + loop[:, 1].max())
    u22 = seam_u(S, v_mid)

    rows = []
    for lv in (2, 3, 4):
        r = cc.cut(S, loop, 0, u22, refine=lv)
        assert r['segA'] == r['segB'], 'refine %d: the two sides do not use the same seam edges' % lv
        n, bow, _ = cc.pair_bowties(r['V'], r['FA'], r['FB'])
        assert n == 0, 'refine %d: %d bowtie vertices on the cut pair (the seam is not shared)' % (lv, n)
        rows.append((lv, len(r['FA']), len(r['FB']), len(r['seam']), len(r['segA']), n))

    # the seam must REFINE with the cell, not be a fixed list: more samples at every level, on both sides
    assert rows[0][3] < rows[1][3] < rows[2][3], 'the seam does not refine with the cell: %r' % [r[3] for r in rows]

    # POSITIVE CONTROL: the old route, two independently meshed caps welded at the same seam sample array
    sp = tb.split_loop(S, loop, lambda q: float(S.point(float(q[0]), float(q[1]))[2]) - Z0,
                       axis=0, value=u22, tol=1e-12, label='x')
    sA = seam_samples(sp, 24)
    pA = tb.patch_tri(S, np.vstack([sp['A'], sA]), refine=3)
    pB = tb.patch_tri(S, np.vstack([sp['B'], sA[::-1]]), refine=3)
    V, F, _m = tb.weld_and_check([pA, pB])
    npos, _bow, _ = cc.pair_bowties(V, F, np.zeros((0, 3), int))
    assert npos >= 10, ('the positive control is not bowtied (%d): a detector that cannot see a known bowtie makes the zeros '
                        'above meaningless' % npos)

    # CLEAN CONTROL: one patch over the whole region
    p = tb.patch_tri(S, loop, refine=3)
    nclean, _bow, _ = cc.pair_bowties(p['V'], p['F'], np.zeros((0, 3), int))
    assert nclean == 0, 'the clean control has %d bowtie vertices: the detector is reporting something other than the seam' % nclean

    for (lv, fa, fb, ns, ne, n) in rows:
        print('conforming cut refine %d: faces %d/%d, seam %d vertices %d edges (identical on both sides), bowties %d'
              % (lv, fa, fb, ns, ne, n))
    print('positive control (old route, welded): %d bowties   clean control (one patch): %d' % (npos, nclean))
    print('CUT CONFORMANCE PIN: OK')


if __name__ == '__main__':
    main()
