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
    n = 240
    P = disc(r, c, n)
    exact_circle = k * c * np.pi * r * r
    # THE LOOP IS A POLYGON, NOT THE CIRCLE. Its own closed form is the number a quadrature of THAT loop must return, and the
    # gap to the circle is the loop's discretisation, not the rule's error. Keeping the two apart is the whole point: a rule
    # that reproduces the polygon exactly is exact, and calling its 8.97e-5 gap to the circle "rule error" would blame the
    # instrument for the input.
    area_poly = 0.5 * n * r * r * np.sin(2.0 * np.pi / n)
    exact_poly = k * c * area_poly
    print('closed form of the CIRCLE  k*c*pi*r^2 = %.9f' % exact_circle)
    print('closed form of the 240-gon  k*c*A_poly = %.9f  (the gap is the loop, not the rule)' % exact_poly)

    print('')
    print('THE RULE THAT WAS USED TO ADJUDICATE TONIGHT (3x3 sub-sampling of straddling cells):')
    vals = []
    for N in (50, 100, 200):
        v, tt = tq.quad(S, P, z0=z0, N=N)
        vals.append(v)
        print('  N=%-4d V=%.9f  error vs the polygon %+.3e  (%.1f s)' % (N, v, v - exact_poly, tt))
        sys.stdout.flush()
    order_old = abs(vals[2] - exact_poly) / abs(vals[1] - exact_poly)
    print('  ORDER %.3f per doubling - FIRST order, so this rule cannot adjudicate a tolerance' % order_old)

    print('')
    print('THE CONFORMING RULE (cells clipped exactly, 3-point Gauss per triangle):')
    cvals = []
    for N in (50, 100, 200):
        v, tt, nc = tq.quad_conforming(S, P, z0=z0, N=N)
        cvals.append(v)
        print('  N=%-4d V=%.9f  error vs the polygon %+.3e  clipped cells %d  (%.1f s)' % (N, v, v - exact_poly, nc, tt))
        sys.stdout.flush()

    print('')
    print('ORDER: the old rule %.3f per doubling (first order); the conforming rule %.3e / %.3e / %.3e - it does not'
          % (order_old, cvals[0] - exact_poly, cvals[1] - exact_poly, cvals[2] - exact_poly))
    print('converge to the polygon, it IS the polygon: the residual does not shrink with N because there is nothing left to')
    print('shrink. That is what makes it usable as a reference, and it is the difference between a rule that gets closer and a')
    print('rule that is right.')

    # 1. THE OLD RULE must stay measurably wrong, or the improvement is invisible.
    assert abs(vals[2] - exact_poly) > 1e-3, 'the old rule is no longer measurably wrong, so this test cannot see the defect'
    assert order_old > 0.4, 'the old rule is no longer first order (ratio %.3f): re-measure before trusting the finding' % order_old
    # 2. THE CONFORMING RULE MUST BE EXACT ON THE POLYGON: a constant residual with N is the signature of exactness.
    for N, v in zip((50, 100, 200), cvals):
        assert abs(v - exact_poly) < 1e-8, 'the conforming rule is %.3e from the polygon closed form at N=%d' % (v - exact_poly, N)
    assert abs(cvals[0] - cvals[2]) < 1e-9, 'the conforming rule still moves with N: it is not exact on the polygon'
    # 3. THE LOOP'S OWN GAP IS RECORDED, NOT BLAMED ON THE RULE.
    print("  loop discretisation gap (240-gon vs circle): %.3e, recorded as the input error, not the rule error" % (exact_poly - exact_circle))
    print('test_quad_analytic: ok (the reference is exact on the polygon, and the old rule is pinned as wrong)')

if __name__ == '__main__':
    main()
