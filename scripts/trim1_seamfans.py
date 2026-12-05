"""Where the seam route's non-conformality actually lives: the crossing points are clean, the SEAM is welded at points.

docs/CONFORMALITY.md names the cause as one missing object with three instances and says any new stage must declare a shared
representation refinable on both sides. The base seam is the candidate fourth instance, and the question was whether the two
crossing points - where the caps' seam curve terminates on z0 and the base's rim passes through the same point, so three
sheets meet - are a shared vertex or a defect.

Measured with the gate's own vertex-fan detector (core/fanbowtie1.py: fans()), because a shared vertex that produces two fans
would be a bowtie with a good story attached:

  at the two crossings:  ONE fan each, at refine 2, 3 and 4. The shared vertex is conformal. Not instance five.
  along the seam:        bowtie vertices 4 -> 44 -> 240 at refine 2 -> 3 -> 4, every one of them within 0.41 mm of the seam
                         line in xy, all with exactly 2 fans, all on the caps above z0.
  control, no seam:      0 bowties at refine 3 and 4 on the same region as ONE patch.

So the two caps' seam curves are the same samples but their triangulations do not meet face-to-face along it, and the weld
closes the seam point-wise instead. That is instance 3's shape - two sheets joined at isolated vertices - moved onto the seam,
and it is why the seam route stays at ~0.40 per doubling while the same region as one patch converges at 0.25: the pinch
population grows with refinement instead of shrinking.

Usage: python3 scripts/trim1_seamfans.py [levels...]
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ('core', 'scenes', 'scripts'):
    sys.path.insert(0, os.path.join(HERE, d))
import trimbool1 as tb          # noqa: E402
import bool1                    # noqa: E402
import fanbowtie1 as fb         # noqa: E402
from trimbool1_bodies import hills, height_patch   # noqa: E402
from trim1_halfbody import load_loop, seam_u, seam_samples, Z0   # noqa: E402


def dseg(P, a, b):
    ap = P - a
    ab = b - a
    t = np.clip(ap @ ab / (ab @ ab), 0.0, 1.0)
    return float(np.linalg.norm(P - (a + t * ab)))


def main(argv):
    levels = [int(a) for a in argv[1:]] or [2, 3, 4]
    h2 = hills()
    S = height_patch(lambda x, y: float(h2(x, y)), name='hills')
    loop = load_loop()
    v_mid = 0.5 * (loop[:, 1].min() + loop[:, 1].max())
    u22 = seam_u(S, v_mid)
    sp = tb.split_loop(S, loop, lambda q: float(S.point(float(q[0]), float(q[1]))[2]) - Z0,
                       axis=0, value=u22, tol=1e-12, label='x')
    cr = [S.point(float(q[0]), float(q[1])) for q in sp['crossings']]
    sA = seam_samples(sp, 24)
    regA = np.vstack([sp['A'], sA])
    regB = np.vstack([sp['B'], sA[::-1]])
    print('| refine | faces | non-manifold | bowties | at the crossings | max distance to the seam | fans |')
    print('|---|---|---|---|---|---|---|')
    for lv in levels:
        topA = tb.patch_tri(S, regA, refine=lv)
        topB = tb.patch_tri(S, regB, refine=lv)
        botA = tb.patch_tri(S, regA, refine=0, z=Z0); botA['F'] = botA['F'][:, ::-1]
        botB = tb.patch_tri(S, regB, refine=0, z=Z0); botB['F'] = botB['F'][:, ::-1]
        V, F, _m = tb.weld_and_check([topA, topB, botA, botB])
        chk = bool1.check((V, F))
        nfan, bow = fb.fans(V, F)
        bow = list(bow)
        cross = []
        for c in cr:
            i = int(np.argmin(np.linalg.norm(V - c[None, :], axis=1)))
            cross.append(int(nfan[i]))
        ds = [dseg(V[b][:2], cr[0][:2], cr[1][:2]) for b in bow]
        print('| %d | %d | %d | %d | %s | %s | %s |'
              % (lv, int(chk['tris']), int(chk['nonmanifold_edges']), len(bow), cross,
                 ('%.4f' % max(ds)) if ds else '-', sorted(set(int(nfan[b]) for b in bow)) or '-'))
        sys.stdout.flush()
    print('')
    print('CONTROL, the same region as ONE patch with no seam (a bowtie here would mean the detector is noisy):')
    for lv in levels[-2:]:
        top = tb.patch_tri(S, loop, refine=lv)
        bot = tb.patch_tri(S, loop, refine=0, z=Z0); bot['F'] = bot['F'][:, ::-1]
        V, F, _m = tb.weld_and_check([top, bot])
        chk = bool1.check((V, F))
        _nfan, bow = fb.fans(V, F)
        print('  refine %d: faces %d non-manifold %d bowties %d closed %s'
              % (lv, int(chk['tris']), int(chk['nonmanifold_edges']), len(list(bow)), chk['closed']))


if __name__ == '__main__':
    main(sys.argv)
