"""ssi1's LOOP CERTIFICATE pin (check 1 of the 2026-12-05 near-saddle work).

Run: python3 core/pinrun.py core/test_ssi1_cert.py

s = min over a loop's refined samples of |n_a x n_b|, the sin of the crossing angle. Below 0.1206 the loop is UNCERTIFIED
and the call REFUSES by kind 'uncertified-loop' - a near-tangent loop the levels could agree on wrongly must not reach a
trim or a boolean. 0.1206 is MEASURED, not chosen: the largest s among the five rows the engine refused on the 2026-12-05
saddle sweep (the c-saddle +0.05 row, LOG_ssi1.md). The 0.50 CERTIFIED edge above is provisional, never swept.

Three cheap bodies, one per band, each with its s known analytically: a paraboloid x plane loop is a circle of known slope,
a cylinder x tilted plane loop has min s = 1/sqrt(1+t^2). Coarse on purpose (n=16, two levels), same as test_ssi1.py.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import numpy as np
import freeform1 as ff
import ssi1


def plane(c, half=60.0, tilt=(0.0, 0.0)):
    g = np.linspace(-half, half, 4)
    P = np.array([[(x, y, c + tilt[0] * x + tilt[1] * y) for y in g] for x in g])
    return ff.NurbsSurface(P, name='plane')


def cylinder(r=30.0, half_z=40.0):
    w = np.sqrt(2) / 2
    circ = np.array([[r, 0], [r, r], [0, r], [-r, r], [-r, 0], [-r, -r], [0, -r], [r, -r], [r, 0]], float)
    P = np.zeros((9, 2, 3)); P[:, 0, :2] = circ; P[:, 1, :2] = circ; P[:, 0, 2] = -half_z; P[:, 1, 2] = half_z
    W = np.tile(np.array([1, w, 1, w, 1, w, 1, w, 1.0])[:, None], (1, 2))
    return ff.NurbsSurface(P, W, np.array([0, 0, 0, .25, .25, .5, .5, .75, .75, 1, 1, 1.]), np.array([0, 0, 1, 1.]), 2, 1, 'cyl')


def paraboloid(k, half=60.0, n=41):
    g = np.linspace(-half, half, n)
    Q = np.array([[(x, y, k * (x * x + y * y) / 2) for y in g] for x in g])
    return ff.interpolate_grid(Q, name='para', uniform=True)


def chk(name, ok, detail=''):
    print(('  ok   ' if ok else '  FAIL ') + name + ('  ' + detail if detail else ''))
    assert ok, name


def main():
    print('ssi1 loop certificate pin. ' + ssi1.cert_legend())

    # the bar is the measured value, exact, no rounding
    chk('the refusal bar is the measured 0.1206, exact', ssi1.S_LOOP_REFUSE == 0.1206, str(ssi1.S_LOOP_REFUSE))
    chk('the legend prints MEASURED beside the bar and provisional beside the unswept 0.50 edge',
        'MEASURED' in ssi1.cert_legend() and 'provisional' in ssi1.cert_legend() and '0.1206' in ssi1.cert_legend(),
        ssi1.cert_legend())

    # 1. UNCERTIFIED: paraboloid k = 0.005 x plane z = 1.0. Loop a circle of radius 20 mm, slope k*r = 0.1,
    #    s_analytic = 0.1/sqrt(1.01) = 0.09950... < 0.1206. The loop is big and clean: only the certificate can refuse it.
    R = ssi1.intersect(paraboloid(0.005), plane(1.0), n=16, tol=0.05, levels=(1, 2))
    kinds = [r_['kind'] for r_ in R['refusals']]
    print('  case 1 (slope 0.1): status %s, kinds %s, certs %s' % (R['status'], kinds, R.get('loop_certs')))
    s_an = 0.1 / np.sqrt(1.01)
    chk('a near-tangent loop (s %.4f) is REFUSED' % s_an, R['status'] == 'REFUSED', R['status'])
    chk('the refusal names uncertified-loop', 'uncertified-loop' in kinds, str(kinds))
    chk('the refusal message carries the loop s and the measured bar',
        any('uncertified-loop' == r_['kind'] and ('%.4f' % r_['s']) in r_['msg'] and '0.1206' in r_['msg'] for r_ in R['refusals']))
    chk('counts are withheld on the certificate refusal (the loop exists and is not reported)',
        R['counts'] is None and R['counts_ignored_refusal']['closed'] == 1, str(R['counts_ignored_refusal']))
    chk('the measured s matches the analytic 0.09950 within 0.02 (the certificate measures, it does not recite)',
        abs(R['loop_certs'][0][1] - s_an) < 0.02, '%.4f vs %.4f' % (R['loop_certs'][0][1], s_an))

    # 2. CERTIFIED WITH REVIEW: paraboloid k = 0.02 x plane z = 2.25. Loop radius 15 mm, slope 0.3,
    #    s_analytic = 0.3/sqrt(1.09) = 0.28735, inside [0.1206, 0.50).
    R2 = ssi1.intersect(paraboloid(0.02), plane(2.25), n=16, tol=0.05, levels=(1, 2))
    print('  case 2 (slope 0.3): status %s, certs %s' % (R2['status'], R2.get('loop_certs')))
    s_an2 = 0.3 / np.sqrt(1.09)
    chk('a mid-band loop (s %.4f) is ANSWERED, one closed loop' % s_an2,
        R2['status'] == 'OK' and R2['counts'] == dict(closed=1, open=0, junction=0), str(R2['counts']))
    chk('its band is CERTIFIED WITH REVIEW and its s matches the analytic value within 0.02',
        R2['loop_certs'][0][2] == 'CERTIFIED WITH REVIEW' and abs(R2['loop_certs'][0][1] - s_an2) < 0.02,
        str(R2['loop_certs'][0]))

    # 3. CERTIFIED: cylinder x plane tilt 0.35 (the body of test_ssi1.py). min s along the loop = 1/sqrt(1+0.35^2) = 0.94383.
    R3 = ssi1.intersect(cylinder(), plane(5.0, tilt=(0.35, 0.0)), n=16, tol=0.05, levels=(1, 2))
    print('  case 3 (cylinder x tilt 0.35): status %s, certs %s' % (R3['status'], R3.get('loop_certs')))
    s_an3 = 1.0 / np.sqrt(1 + 0.35 ** 2)
    chk('a steep crossing (s %.4f) is CERTIFIED' % s_an3,
        R3['status'] == 'OK' and R3['loop_certs'][0][2] == 'CERTIFIED' and abs(R3['loop_certs'][0][1] - s_an3) < 0.02,
        str(R3['loop_certs'][0]))

    # 4. the certificate is per loop and from its own samples: the three measured s are three different numbers
    ss = [R['loop_certs'][0][1], R2['loop_certs'][0][1], R3['loop_certs'][0][1]]
    chk('three bodies give three different s values, ordered as the slopes are', ss[0] < ss[1] < ss[2], str([round(x, 4) for x in ss]))

    print('SSI1 CERT PIN: OK')


if __name__ == '__main__':
    main()
