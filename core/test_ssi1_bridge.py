"""ssi1's BRIDGE TEST pin (check 2 of the 2026-12-05 near-saddle work).

Run: python3 core/pinrun.py core/test_ssi1_bridge.py

A bridged neck is a topology error the residual and closure audits cannot see: every sample sits on both surfaces, the
loop closes, and the count and enclosed area are what are wrong. The test is geometric and independent of the marcher:
the minimum 3D distance between a closed loop's own arcs a quarter-loop or more apart, and between each pair of closed
loops, against the mesh's own step (the longest triangle edge, out['cell']). Under the step a bridge and a genuine thin
neck look the same, so it REFUSES by kind 'arc-bridge' rather than corrects.

The body is a double-well height field h = (x^2/400 - 1)^2 + y^2/49 whose level set at z = c is ONE closed loop with a
waist at x = 0 of analytic half-width 7*sqrt(c - 1). The certificate's s at the waist is 2*sqrt(c-1)/7 / sqrt(1 + that^2),
so the c = 1.36 row passes the s certificate (s 0.169 > 0.1206) and only the bridge test can refuse it. Coarse on purpose
(n=16, two levels; cell = 10.6 mm). The far-pair control reuses the scene's two-hill field at z = 10, two loops an
analytic 20.7 mm apart.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import numpy as np
import freeform1 as ff
import ssi1


def height(h, half=60.0, n=41, name='h'):
    g = np.linspace(-half, half, n)
    Q = np.array([[(x, y, h(x, y)) for y in g] for x in g])
    return ff.interpolate_grid(Q, name=name, uniform=True)


def plane(c, half=60.0):
    g = np.linspace(-half, half, 4)
    P = np.array([[(x, y, c) for y in g] for x in g])
    return ff.NurbsSurface(P, name='plane')


def chk(name, ok, detail=''):
    print(('  ok   ' if ok else '  FAIL ') + name + ('  ' + detail if detail else ''))
    assert ok, name


W2 = 49.0     # y^2 / W2 in the double well; W = 7

def wells(c):
    w_ = 20.0
    return lambda x, y: (x * x / (w_ * w_) - 1) ** 2 + y * y / W2

def main():
    print('ssi1 bridge test pin. step = the mesh cell (longest triangle edge of the two meshes).')

    # 1. THIN WAIST: c = 1.36, analytic waist 2*7*sqrt(0.36) = 8.4 mm < cell. s at the waist 0.169, ABOVE the
    #    certificate's bar, so the certificate alone would answer this loop. Only the bridge test refuses it.
    R = ssi1.intersect(height(wells(1.36)), plane(1.36), n=16, tol=0.05, levels=(1, 2))
    kinds = [r_['kind'] for r_ in R['refusals']]
    certs = R.get('loop_certs')
    print('  case 1 (waist 8.4 mm): status %s, kinds %s, certs %s, bridge %s' %
          (R['status'], kinds, certs, [round(b.get('bridge', -1), 3) for b in R['branches']]))
    chk('a loop with an 8.4 mm waist under the mesh step is REFUSED', R['status'] == 'REFUSED', R['status'])
    chk('the refusal names arc-bridge', 'arc-bridge' in kinds, str(kinds))
    msg = next((r_['msg'] for r_ in R['refusals'] if r_['kind'] == 'arc-bridge'), '')
    chk('the refusal message carries the measured distance and the mesh step', 'mesh step' in msg, msg[:130])
    chk('counts are withheld (it refuses rather than corrects)', R['counts'] is None, str(R['counts']))
    chk('the certificate passed this loop (s above 0.1206): the bridge test, not tangency, is what refuses it',
        bool(certs) and all(c[1] >= ssi1.S_LOOP_REFUSE or c[0] != 'closed' for c in certs), str(certs))
    d = next((r_['distance'] for r_ in R['refusals'] if r_['kind'] == 'arc-bridge' and 'distance' in r_), None)
    chk('the measured arc distance is the waist, 8.4 mm within [4, 14] (the 3 mm sampling grid rounds it)',
        d is not None and 4.0 <= d <= 14.0, str(d))

    # 2. THICK WAIST: c = 4.0, analytic waist 2*7*sqrt(3) = 24.2 mm > cell: ANSWERED, one closed loop, no arc-bridge.
    R2 = ssi1.intersect(height(wells(4.0)), plane(4.0), n=16, tol=0.05, levels=(1, 2))
    kinds2 = [r_['kind'] for r_ in R2['refusals']]
    b2 = R2['branches'][0].get('bridge') if R2['branches'] else None
    print('  case 2 (waist 24.2 mm): status %s, kinds %s, bridge %s' % (R2['status'], kinds2, b2))
    chk('a loop with a 24.2 mm waist over the mesh step is ANSWERED, one closed loop',
        R2['status'] == 'OK' and R2['counts'] == dict(closed=1, open=0, junction=0), str(R2['counts']))
    chk('no arc-bridge refusal on the thick waist', 'arc-bridge' not in kinds2, str(kinds2))
    chk('the measured self-distance is the waist, 24.2 mm within [16, 34]',
        b2 is not None and 16.0 <= b2 <= 34.0, str(b2))

    # 3. FAR PAIR: the scene's two-hill field at z = 10, two loops an analytic 20.7 mm apart (> cell): no pair refusal.
    h2 = lambda x, y: 20 * (np.exp(-((x - 22.0) ** 2 + y * y) / 196.0) + np.exp(-((x + 22.0) ** 2 + y * y) / 196.0))
    R3 = ssi1.intersect(height(h2, name='hills'), plane(10.0), n=16, tol=0.05, levels=(1, 2))
    kinds3 = [r_['kind'] for r_ in R3['refusals']]
    pb = min((b.get('pair_bridge', 1e300) for b in R3['branches'] if b['kind'] == 'closed'), default=None)
    print('  case 3 (pair 20.7 mm apart): status %s, kinds %s, pair_bridge %s' % (R3['status'], kinds3, pb))
    chk('two loops 20.7 mm apart are ANSWERED as two closed loops',
        R3['status'] == 'OK' and R3['counts'] == dict(closed=2, open=0, junction=0), str(R3['counts']))
    chk('no arc-bridge refusal on the far pair', 'arc-bridge' not in kinds3, str(kinds3))
    chk('the measured pair distance is 20.7 mm within [13, 30]', pb is not None and 13.0 <= pb <= 30.0, str(pb))

    print('SSI1 BRIDGE PIN: OK')


if __name__ == '__main__':
    main()
