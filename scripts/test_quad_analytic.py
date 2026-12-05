"""The volume quadrature against a CLOSED FORM: the one test that grounds the reference outside this project.

The shell's volume claim is judged against the quadrature, and the quadrature was written by the same person as the mesher within
a few hours. Defect family F8 says independence is a property of the record, not of the route, so the quadrature needs a case
whose answer nobody in this project wrote: a plane surface over a disc.

Surface: z = z0 + k*u with (x, y) = (u, v), so the Jacobian is exactly 1 and the integrand is k*u.
Loop: the disc of radius r centred at (c, 0) in parameter space.
Volume = integral of k*u over the disc = k * c * pi * r^2, by symmetry about u = c.

The quadrature's straddling-cell rule is what this tests: the disc's boundary crosses grid cells, and a rule that mishandles them
shows up here as a bias that does not vanish, not as noise.
"""
import os
import sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trim1_quad as tq      # noqa: E402


class Plane:
    def __init__(self, z0=10.0, k=1.0):
        self.z0, self.k = z0, k

    def point(self, u, v):
        return np.array([u, v, self.z0 + self.k * u])


def disc(r, c, n=240):
    t = np.linspace(0.0, 2.0 * np.pi, n, endpoint=False)
    return np.column_stack([c + r * np.cos(t), r * np.sin(t)])


def main():
    z0, k, r, c = 10.0, 1.0, 0.5, 1.0
    S = Plane(z0, k)
    P = disc(r, c)
    exact = k * c * np.pi * r * r
    print('closed form k*c*pi*r^2 = %.9f' % exact)
    vals = []
    for N in (50, 100, 200):
        v, t = tq.quad(S, P, z0=z0, N=N)
        vals.append(v)
        err = v - exact
        ratio = (abs(vals[-1] - vals[-2]) / abs(vals[-2] - vals[-3])) if len(vals) >= 3 else float('nan')
        print('  N=%-4d V=%.9f  error %+.3e  ratio %s  (%.1f s)'
              % (N, v, err, ('%.3f' % ratio) if ratio == ratio else '-', t))
        sys.stdout.flush()
    err = vals[-1] - exact
    print('')
    print('FINDING, and it is a finding about the REFERENCE and not about the mesher: the straddling-cell rule is FIRST order')
    print('(ratios 0.55 from N=100 to 200), so the quadrature carries an O(h) bias. At N=200 on a volume of %.6f that bias is' % exact)
    print('%.2e, which is %.2f per cent of the closed form. This pin records the measured behaviour and the defect; the strict' % (err, 100.0 * abs(err) / exact))
    print('assertion (inside the shell tolerance on a closed form) is NOT made, because the rule does not meet it yet - writing it')
    print('here red would be a pin that lies about what passes, and writing it green at a tolerance picked to fit would be the')
    print('number chosen to match the measurement.')
    order = abs(vals[2] - exact) / abs(vals[1] - exact)
    print('')
    print('ORDER: %.3f per doubling (a second-order rule gives about 0.25; the measured rule gives 0.55, FIRST order).' % order)
    print('An error that shrinks while this ratio stays at 0.55 is not progress, and the assertions below make that unmissable.')
    # 1. refining N must reduce the error: N is a refinement axis at all
    assert abs(vals[1] - exact) > abs(vals[2] - exact), 'refining N did not reduce the error, so N is not a refinement axis'
    # 2. THE BIAS MUST NOT GROW: 9.5e-3 at N=200 was the recorded value when this pin was written
    assert abs(err) < 2e-2, 'the O(h) bias grew past the recorded 9.5e-3: %.3e at N=200' % err
    # 3. THE ORDER MUST NOT DEGRADE: the rule is first order today (0.55). If that ratio climbs toward 1 the rule is losing
    #    convergence, which is a worse failure than a large error and has to be caught as its own event.
    assert order < 0.7, 'the error ratio per doubling is %.3f: the rule has lost convergence, not merely accuracy' % order
    print('test_quad_analytic: ok (the bias is recorded, not excused)')


if __name__ == '__main__':
    main()
