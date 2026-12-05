"""Independent quadrature of the surface over a trim loop: the reference the shell's volume is judged against.

It shares NOTHING with the mesher. No triangulation, no patch, no weld, no bisection: a grid over the loop's parameter bounding
box, cells classified inside/outside/straddling by the loop polygon, straddling cells sub-sampled 3x3, each sample weighted by
the surface's own Jacobian |det d(x,y)/d(u,v)| du dv, integrand (z - z0). It is the second route that defect family F3 requires
- two routes agreeing is evidence, one route converging smoothly is not.

The instrument is only trustworthy if it reproduces the number it produced before on the same loop: on the 71-sample loop,
N = 200 gives 1892.3261 and N = 400 gives 1892.3590 (docs/LOG_trimbool1.md, 07:27). This script prints both so a reader can see
whether it is the same instrument or a new one.

Usage: python3 scripts/trim1_quad.py [N]        default runs N = 200 and N = 400
"""
import os
import sys
import time
import pickle
import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'core'))
sys.path.insert(0, os.path.join(HERE, 'scenes'))
import ssi1                     # noqa: E402
from trimbool1_bodies import hills, height_patch   # noqa: E402
from ssi1_bodies import plane_patch                # noqa: E402

Z0 = 10.0


def inside(P, x, y):
    """Crossing number, vectorised over the polygon's edges."""
    a = P
    b = np.roll(P, -1, axis=0)
    cond = ((a[:, 1] > y) != (b[:, 1] > y))
    with np.errstate(divide='ignore', invalid='ignore'):
        xc = a[:, 0] + (y - a[:, 1]) * (b[:, 0] - a[:, 0]) / (b[:, 1] - a[:, 1])
    return bool(np.count_nonzero(cond & (x < xc)) % 2)


def quad(S, P, z0=Z0, N=400, sub=3):
    u0, u1 = P[:, 0].min(), P[:, 0].max()
    v0, v1 = P[:, 1].min(), P[:, 1].max()
    du, dv = (u1 - u0) / N, (v1 - v0) / N
    total = 0.0
    t0 = time.time()
    for i in range(N):
        for j in range(N):
            uc, vc = u0 + (i + 0.5) * du, v0 + (j + 0.5) * dv
            corners = [(u0 + i * du, v0 + j * dv), (u0 + (i + 1) * du, v0 + j * dv),
                       (u0 + (i + 1) * du, v0 + (j + 1) * dv), (u0 + i * du, v0 + (j + 1) * dv)]
            ins = [inside(P, c[0], c[1]) for c in corners]
            if all(ins):
                samples = [(uc, vc, du * dv)]
            elif not any(ins):
                continue
            else:
                samples = []
                w = du * dv / float(sub * sub)
                for a in range(sub):
                    for b in range(sub):
                        samples.append((u0 + (i + (a + 0.5) / sub) * du, v0 + (j + (b + 0.5) / sub) * dv, w))
            for (u, v, w) in samples:
                p = S.point(float(u), float(v))
                x, y, z = float(p[0]), float(p[1]), float(p[2])
                h = 1e-6
                pu = S.point(float(u) + h, float(v))
                pv = S.point(float(u), float(v) + h)
                jac = abs(((pu[0] - x) * (pv[1] - y) - (pv[0] - x) * (pu[1] - y)) / (h * h))
                total += w * jac * (z - z0)
    return total, time.time() - t0


def main(argv):
    ns = [int(a) for a in argv[1:]] or [200, 400]
    h2 = hills()
    S = height_patch(lambda x, y: float(h2(x, y)), name='hills')
    st = pickle.load(open(os.path.join(HERE, 'out/ssi1_state.pkl'), 'rb'))
    Q = st['C']['store'][round(Z0 - st['C']['saddle'], 3)]
    br = [b for b in Q['branches'] if b['kind'] == 'closed'][0]
    params = np.asarray(br['params'], float)
    if np.allclose(params[0], params[-1]):
        params = params[:-1]
    P = params[:, :2]
    print('loop %d samples; instrument check against 07:27: N=200 -> 1892.3261, N=400 -> 1892.3590' % len(P))
    for N in ns:
        v, t = quad(S, P, N=N)
        print('  N=%-4d  V_quad = %.4f   (%.1f s)' % (N, v, t))
        sys.stdout.flush()


if __name__ == '__main__':
    main(sys.argv)
