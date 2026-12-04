"""bend1 checks against closed forms and invariants."""
import sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [os.path.join(ROOT, 'core')]
import numpy as np, bend1
L, t, flex = 0.4, 0.004, 3e-7
ok = True
def chk(name, c, info=''):
    global ok; ok &= bool(c); print(('PASS ' if c else 'FAIL ') + name, info)
# 1. small load: tip deflection = q L^4 / (8 EI) -> in these units (12 flex / t^3) * L^4 / 8 (g_hat = unit)
fl = 1e-9; p = bend1.blade_spine(L, t, fl, (0, 0, -1), n=60); exact = 12 * fl / t ** 3 * L ** 4 / 8
chk('small deflection vs closed form', abs(-p[-1, 1] - exact) / exact < 0.03, 'got %.5f exact %.5f' % (-p[-1, 1], exact))
# 2. no gravity and axial gravity: straight
p = bend1.blade_spine(L, t, flex, (0, 0, 0)); chk('no gravity straight', np.abs(p[:, 1]).max() < 1e-12)
p = bend1.blade_spine(L, t, flex, (0, -1, 0)); chk('axial gravity straight', np.abs(p[:, 1]).max() < 1e-9)
# 3. arclength preserved, large deflection converges
p = bend1.blade_spine(L, t, 7e-7, (0, 0, -1), n=40); arc = np.linalg.norm(np.diff(p, axis=0), axis=1).sum()
chk('large deflection converges and bends a lot', abs(arc - L) / L < 0.01 and bend1.blade_spine.last['residual'] < 1e-3 and abs(bend1.blade_spine.last['tip_angle']) > 0.8, 'tip angle %.2f rad residual %.1e' % (bend1.blade_spine.last['tip_angle'], bend1.blade_spine.last['residual']))
# 4. sign: opposite gravity bends the other way, equal magnitude
a = bend1.blade_spine(L, t, flex, (0, 0, -1)); b = bend1.blade_spine(L, t, flex, (0, 0, 1)); chk('mirror symmetry', np.allclose(a[:, 1], -b[:, 1], atol=1e-9))
# 5. scaling: deflection angle ~ L^3 / t^2 ... doubling t gives 1/8 of the curvature
a1 = bend1.blade_spine(L, t, 1e-9, (0, 0, -1), n=40); a2 = bend1.blade_spine(L, 2 * t, 1e-9, (0, 0, -1), n=40); chk('t cubed law', abs(a1[-1, 1] / a2[-1, 1] - 8) < 0.3, 'ratio %.2f' % (a1[-1, 1] / a2[-1, 1]))
# 6. calibration round trip
f = bend1.flex_from_droop(L, t, -0.7); bend1.blade_spine(L, t, f, (0, 0, -1)); chk('flex_from_droop round trip', abs(abs(bend1.blade_spine.last['tip_angle']) - 0.7) < 1e-3, 'flex %.3e' % f)
# 7. ring width: 34 blades, r 0.47, one tier at s=0.15 touching: circumference/n/2
w = bend1.ring_halfwidth(34, 0.47, 0.15, tiers=2, cover=1.0); chk('ring_halfwidth', abs(w - np.pi * 0.62 / 17) < 1e-9, 'half-width %.4f' % w)
print('ALL PASS' if ok else 'FAILURES'); sys.exit(0 if ok else 1)
