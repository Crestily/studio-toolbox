"""The CONFORMING reference on a densified loop: the other half of the shell claim.

The claim is conditional on the loop until the reference and the shell are both run on a loop whose own convergence is below the
mesher's error. This script produces the reference for that: densify the intersector's loop by Newton-projecting every chord
midpoint onto the intersection curve, then integrate with the boundary-conforming rule (scripts/trim1_quad.py), which is exact
for the polygonal loop it is given.

Usage: python3 scripts/trim1_quad_loops.py 284 [N]
"""
import os
import sys
import pickle
import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'core'))
sys.path.insert(0, os.path.join(HERE, 'scenes'))
sys.path.insert(0, os.path.join(HERE, 'scripts'))
import trim1_quad as tq                    # noqa: E402
import ssi1                                # noqa: E402
from trimbool1_bodies import hills, height_patch   # noqa: E402
from ssi1_bodies import plane_patch                # noqa: E402
from trim1_loop_density import densify             # noqa: E402

Z0 = 10.0


def main(argv):
    target = int(argv[1]) if len(argv) > 1 else 284
    N = int(argv[2]) if len(argv) > 2 else 100
    h2 = hills()
    H = height_patch(lambda x, y: float(h2(x, y)), name='hills')
    PL = plane_patch(Z0)
    d1 = H.domain() if hasattr(H, 'domain') else ((0.0, 1.0), (0.0, 1.0))
    d2 = PL.domain() if hasattr(PL, 'domain') else ((0.0, 1.0), (0.0, 1.0))
    st = pickle.load(open(os.path.join(HERE, 'out/ssi1_state.pkl'), 'rb'))
    Q = st['C']['store'][round(Z0 - st['C']['saddle'], 3)]
    br = [b for b in Q['branches'] if b['kind'] == 'closed'][0]
    params = np.asarray(br['params'], float)
    if np.allclose(params[0], params[-1]):
        params = params[:-1]
    print('densifying from %d samples toward %d' % (len(params), target))
    while len(params) < target:
        params, worst = densify(H, PL, params, d1, d2)
        print('  %d samples, worst projection residual %.2e' % (len(params), worst))
        sys.stdout.flush()
    v, t, nc = tq.quad_conforming(H, params[:, :2], z0=Z0, N=N)
    print('CONFORMING REFERENCE on the %d-sample loop, N=%d: V = %.9f mm3  (%d clipped cells, %.1f s)'
          % (len(params), N, v, nc, t))


if __name__ == '__main__':
    main(sys.argv)
