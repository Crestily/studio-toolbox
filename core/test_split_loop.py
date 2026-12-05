"""split_loop must solve a seam crossing ON the surface, and must refuse when it cannot.

The rival is the interpolation it replaces: a crossing taken by linear interpolation along the loop's chord in parameter
space. On the bowl below the trimmed boundary is a circle and the seam is a vertical line, so both the exact crossing and
the chord interpolation are known in closed form - the test is proved by a case where the rival is measurably wrong, not by
one where the two agree.
"""
import numpy as np
import trimbool1 as tb


class Bowl:
    """z = z0 + k (u^2 + v^2); the level set z = zc is the circle of radius sqrt((zc - z0)/k)."""
    def __init__(self, z0=0.0, k=1.0, zc=4.0):
        self.z0, self.k, self.zc = z0, k, zc
        self.R = float(np.sqrt((zc - z0) / k))

    def point(self, u, v):
        return np.array([u, v, self.z0 + self.k * (u * u + v * v)])

    def resid(self, q):
        return float(self.point(q[0], q[1])[2] - self.zc)


def loop_on_circle(R, n=12):
    t = np.linspace(0.0, 2.0 * np.pi, n, endpoint=False)
    return np.column_stack([R * np.cos(t), R * np.sin(t)])


def main():
    S = Bowl()
    uv = loop_on_circle(S.R, n=12)
    value = 0.6 * S.R
    out = tb.split_loop(S, uv, S.resid, axis=0, value=value, tol=1e-12, label='bowl z=4 circle')
    v_exact = float(np.sqrt(S.R ** 2 - value ** 2))
    got = np.sort(np.abs(out['crossings'][:, 1]))
    print('exact v  %+.15f' % v_exact)
    print('solved v %+.15f and %+.15f' % (got[0], got[1]))
    err = float(np.max(np.abs(got - v_exact)))
    print('error vs closed form      %.3e' % err)
    print('residual at each crossing %.3e / %.3e (tol 1e-12)' % (out['resid'][0], out['resid'][1]))
    print('residual at the loop own samples %.3e' % out['loop_resid'])
    ok = err < 1e-11 and float(np.max(np.abs(out['resid']))) < 1e-12
    ok &= out['loop_resid'] < 1e-12

    # THE RIVAL: linear interpolation along the chord in parameter space, which is what the 8 corner edges came from.
    n = len(uv)
    worst = 0.0
    for i in range(n):
        a, b = uv[i], uv[(i + 1) % n]
        if (a[0] - value) * (b[0] - value) < 0:
            s = (value - a[0]) / (b[0] - a[0])
            q = a + s * (b - a)
            worst = max(worst, abs(S.resid(q)))
    print('residual of the chord interpolation it replaces %.3e' % worst)
    ok &= worst > 1e-4                       # the rival must be measurably wrong, or this test proves nothing

    # REFUSAL: a seam that does not cross the loop must raise, not return something plausible.
    refused = False
    try:
        tb.split_loop(S, uv, S.resid, axis=0, value=2.0 * S.R, tol=1e-12, label='no crossing')
    except ValueError:
        refused = True
    print('refuses a seam that misses the loop: %s' % refused)
    ok &= refused

    # REFUSAL: a residual with no sign change along the seam line, so no bracket exists. The routine must raise rather than
    # return the chord interpolation it started from.
    refused2 = False
    try:
        tb.split_loop(S, uv, lambda q: S.resid(q) ** 2 + 1e-3, axis=0, value=value, tol=1e-12, label='no sign change')
    except ValueError:
        refused2 = True
    print('refuses a residual with no sign change: %s' % refused2)
    ok &= refused2

    print('test_split_loop: %s' % ('ok' if ok else 'FAILED'))
    if not ok:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
