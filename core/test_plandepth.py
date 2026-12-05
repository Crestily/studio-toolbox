"""Pins core/plandepth.py against the plan the scene actually builds: the analytic boundary radius must equal a numeric ray walk of plan_u.

The point of the analytic form is that it has no binning in it, so it cannot be contaminated by which edges happen to share a bin (that was the
failure of the radius-bin outer-skin classifier). The test therefore compares against the polygon itself, not against a binned statistic.
"""
import os, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
import numpy as np
import plandepth as PD

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(ROOT, 'scenes', 'tower_openings.py')).read()
g = {'__file__': os.path.join(ROOT, 'scenes', 'tower_openings.py'), '__name__': 'head_tp'}
exec(compile(src[:src.index('def build(')], 'head_tp', 'exec'), g)
KW = dict(W0=g['W0'], SETBACK=g['SETBACK'], TAPER=g['TAPER'], CR=g['CR'], TWIST=g['TWIST'], DRUM_H=g['DRUM_H'])


def numeric(theta, z):
    k = min(3, int(z // 8.0)); f = 1.0 - g['TAPER'] * (z - 8 * k) / 8.0
    half = (g['W0'] - g['SETBACK'] * k) * f
    P = g['plan_u'](half, g['CR'] * 2 * half, 0.02); Q = np.r_[P, P[:1]]
    a0 = np.radians(g['TWIST'] * z / 8.0); d = np.array([np.cos(theta - a0), np.sin(theta - a0)])
    best = 0.0
    for j in range(len(Q) - 1):
        aa = Q[j]; e = Q[j + 1] - Q[j]
        M = np.array([[d[0], -e[0]], [d[1], -e[1]]])
        if abs(np.linalg.det(M)) < 1e-12: continue
        t, u = np.linalg.solve(M, aa)
        if 0 <= u <= 1 and t > 0: best = max(best, t)
    return best


def test_matches_the_plan_the_scene_builds():
    rng = np.random.default_rng(1)
    th = rng.uniform(0, 2 * np.pi, 120); z = rng.uniform(0.05, 31.95, 120)
    an = PD.boundary_radius(np.cos(th), np.sin(th), z, **KW)
    num = np.array([numeric(t, zi) for t, zi in zip(th, z)])
    err = np.abs(an - num)
    # the numeric side samples the arc at 0.02 m, so a few millimetres of disagreement is the walk's own error, not the analytic form's
    assert err.max() < 5e-3, 'analytic %.6f vs numeric %.6f at the worst direction' % (an[err.argmax()], num[err.argmax()])


def test_face_centre_and_corner():
    # a face centre sits exactly on the half width; the diagonal is the corner's own radius plus (h - c) * sqrt(2)
    z = 4.0; k = 0; f = 1.0 - g['TAPER'] * (z - 8 * k) / 8.0; half = (g['W0'] - g['SETBACK'] * k) * f
    c = g['CR'] * 2 * half; a0 = np.radians(g['TWIST'] * z / 8.0)
    r = PD.boundary_radius(np.array([np.cos(a0)]), np.array([np.sin(a0)]), np.array([z]), **KW)[0]
    assert abs(r - half) < 1e-9, 'face centre reads %.6f against a half width of %.6f' % (r, half)
    r45 = PD.boundary_radius(np.array([np.cos(a0 + np.pi / 4)]), np.array([np.sin(a0 + np.pi / 4)]), np.array([z]), **KW)[0]
    want = (half - c) * np.sqrt(2.0) + c
    assert abs(r45 - want) < 1e-9, 'diagonal reads %.6f against %.6f' % (r45, want)


if __name__ == '__main__':
    test_matches_the_plan_the_scene_builds(); test_face_centre_and_corner(); print('test_plandepth: 2 of 2 pass')
