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


def _clip(poly, inside, cut):
    out = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ia, ib = inside(a), inside(b)
        if ia:
            out.append(a)
            if not ib:
                out.append(cut(a, b))
        elif ib:
            out.append(cut(a, b))
    return out


def clip_cell(P, x0, x1, y0, y1):
    """The loop polygon clipped to one grid cell (Sutherland-Hodgman, the cell as the convex clip).

    This is what makes the rule BOUNDARY-CONFORMING: a cell that the boundary crosses is clipped exactly rather than sampled, so
    the covered fraction carries no O(h) error. The subject may be non-convex; for a cell small enough to hold one piece of the
    intersection - which is the regime a quadrature runs in - one polygon is the right answer, and a multi-piece cell would show
    up as an area that disagrees with the corner classification.
    """
    def ix(a, b, x):
        tt = (x - a[0]) / (b[0] - a[0])
        return (x, a[1] + tt * (b[1] - a[1]))

    def iy(a, b, y):
        tt = (y - a[1]) / (b[1] - a[1])
        return (a[0] + tt * (b[0] - a[0]), y)

    poly = [(float(q[0]), float(q[1])) for q in P]
    for inside, cut in ((lambda q: q[0] >= x0, lambda a, b: ix(a, b, x0)),
                        (lambda q: q[0] <= x1, lambda a, b: ix(a, b, x1)),
                        (lambda q: q[1] >= y0, lambda a, b: iy(a, b, y0)),
                        (lambda q: q[1] <= y1, lambda a, b: iy(a, b, y1))):
        if not poly:
            return []
        poly = _clip(poly, inside, cut)
    return poly


# 3-point Gauss on a triangle, exact for quadratics: barycentric permutations of (2/3, 1/6, 1/6), equal weights.
_GAUSS3 = ((2.0 / 3.0, 1.0 / 6.0, 1.0 / 6.0), (1.0 / 6.0, 2.0 / 3.0, 1.0 / 6.0), (1.0 / 6.0, 1.0 / 6.0, 2.0 / 3.0))


def _fan(poly):
    return [(poly[0], poly[k], poly[k + 1]) for k in range(1, len(poly) - 1)]


def quad_conforming(S, P, z0=Z0, N=400):
    """The quadrature with a BOUNDARY-CONFORMING cell rule: cells fully inside are integrated whole, cells fully outside are
    skipped, and cells the boundary crosses are CLIPPED exactly and integrated with a 3-point Gauss rule per triangle. No cell is
    ever partly counted by sampling, which is what removes the O(h) bias the 3x3 sub-sampling rule had (measured 0.55 per
    doubling on a closed form)."""
    u0, u1 = P[:, 0].min(), P[:, 0].max()
    v0, v1 = P[:, 1].min(), P[:, 1].max()
    du, dv = (u1 - u0) / N, (v1 - v0) / N
    h = 1e-6
    total = 0.0
    n_clip = 0
    t0 = time.time()
    for i in range(N):
        for j in range(N):
            xa, xb = u0 + i * du, u0 + (i + 1) * du
            ya, yb = v0 + j * dv, v0 + (j + 1) * dv
            corners = [(xa, ya), (xb, ya), (xb, yb), (xa, yb)]
            ins = [inside(P, c[0], c[1]) for c in corners]
            if not any(ins):
                continue
            if all(ins):
                poly = corners
            else:
                poly = clip_cell(P, xa, xb, ya, yb)
                n_clip += 1
                if len(poly) < 3:
                    continue
            for (a, b, c) in _fan(poly):
                area = 0.5 * abs((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1]))
                if area == 0.0:
                    continue
                w = area / 3.0
                for (l0, l1, l2) in _GAUSS3:
                    u = l0 * a[0] + l1 * b[0] + l2 * c[0]
                    v = l0 * a[1] + l1 * b[1] + l2 * c[1]
                    pp = S.point(float(u), float(v))
                    x, y, z = float(pp[0]), float(pp[1]), float(pp[2])
                    pu = S.point(float(u) + h, float(v))
                    pv = S.point(float(u), float(v) + h)
                    jac = abs(((pu[0] - x) * (pv[1] - y) - (pv[0] - x) * (pu[1] - y)) / (h * h))
                    total += w * jac * (z - z0)
    return total, time.time() - t0, n_clip
