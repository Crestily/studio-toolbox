"""split_loop must solve a seam crossing ON the surface, and must refuse when it cannot.

The rival is the interpolation it replaces: a crossing taken by linear interpolation along the loop's chord in parameter
space. On the bowl below the trimmed boundary is a circle and the seam is a vertical line, so both the exact crossing and the
chord interpolation are known in closed form - the test is proved by a case where the rival is measurably wrong, not by one
where the two agree.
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


def chord_residual(S, uv, value):
    """The rival: the crossing taken by linear interpolation along the loop's chord in parameter space."""
    n = len(uv)
    worst = 0.0
    for i in range(n):
        a, b = uv[i], uv[(i + 1) % n]
        if (a[0] - value) * (b[0] - value) < 0:
            s = (value - a[0]) / (b[0] - a[0])
            worst = max(worst, abs(S.resid(a + s * (b - a))))
    return worst


def main():
    S = Bowl()
    uv = loop_on_circle(S.R, n=12)
    value = 0.6 * S.R
    out = tb.split_loop(S, uv, S.resid, axis=0, value=value, tol=1e-12, label='bowl z=4 circle')
    v_exact = float(np.sqrt(S.R ** 2 - value ** 2))
    got = np.sort(np.abs(out['crossings'][:, 1]))
    err = float(np.max(np.abs(got - v_exact)))
    print('exact v %.15f, solved %.15f and %.15f, error %.3e' % (v_exact, got[0], got[1], err))
    print('residual at each crossing %.3e / %.3e (tol 1e-12); at the loop own samples %.3e'
          % (out['resid'][0], out['resid'][1], out['loop_resid']))
    assert err < 1e-11, 'crossing is %.3e from the closed form' % err
    assert float(np.max(np.abs(out['resid']))) < 1e-12, 'crossing residual outside tol'
    assert out['loop_resid'] < 1e-12, 'the loop itself is not on the level set'

    # THE RIVAL must be measurably wrong, or this test proves nothing about the change.
    worst = chord_residual(S, uv, value)
    print('residual of the chord interpolation it replaces %.3e' % worst)
    assert worst > 1e-4, 'the rival is not measurably wrong (%.3e), so this test cannot see the defect' % worst

    # REFUSAL: a seam that does not cross the loop must raise, not return something plausible.
    raised = False
    try:
        tb.split_loop(S, uv, S.resid, axis=0, value=2.0 * S.R, tol=1e-12, label='no crossing')
    except ValueError:
        raised = True
    print('refuses a seam that misses the loop: %s' % raised)
    assert raised, 'a seam that misses the loop was accepted'

    # REFUSAL: a residual with no sign change along the seam line, so no bracket exists.
    raised2 = False
    try:
        tb.split_loop(S, uv, lambda q: S.resid(q) ** 2 + 1e-3, axis=0, value=value, tol=1e-12, label='no sign change')
    except ValueError:
        raised2 = True
    print('refuses a residual with no sign change: %s' % raised2)
    assert raised2, 'a residual with no sign change was accepted'

    # THE SEAM IS SHARED: both chains start and end on the same two solved crossings, to the last bit.
    assert np.allclose(out['A'][0], out['crossings'][0], atol=0.0, rtol=0.0), 'chain A does not start at crossing 1'
    assert np.allclose(out['A'][-1], out['crossings'][1], atol=0.0, rtol=0.0), 'chain A does not end at crossing 2'
    assert np.allclose(out['B'][0], out['crossings'][1], atol=0.0, rtol=0.0), 'chain B does not start at crossing 2'
    assert np.allclose(out['B'][-1], out['crossings'][0], atol=0.0, rtol=0.0), 'chain B does not end at crossing 1'
    print('test_split_loop: ok')


if __name__ == '__main__':
    main()
