"""Pin for the round cap's capability check: the cap is a half-ellipsoid of the section's BOUNDING box, so it ends a
non-elliptical section in a shape the section is not. A limit nobody checks their own case against is the same as no limit, so
the limit is now an assertion with the measured deviation in its message.

Measured case behind it: the capital's leaf passes h = 30 mm on a 10 mm wall, and every leaf in every render ended in a lens
56 mm thick, 5.6x the wall, tapering over about 25 mm.
"""
import os, sys
import numpy as np
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
import core41 as C

ok = True
def chk(name, cond, extra=''):
    global ok
    cond = bool(np.all(cond))
    tail = '' if (isinstance(extra, str) and extra == '') else ' ' + str(extra)
    print(('PASS ' if cond else 'FAIL ') + name + tail)
    ok = ok and cond

ctrl = np.array([[0, 0, 0], [0, 0, 0.3], [0, 0, 0.6]], float)

# ---- the measuring function: an ellipse measures zero, anything else measures its own deviation
d2 = C._ellipse_deviation(np.array([0.010]), np.array([0.030]), np.array([2.0]))
chk('an ellipse deviates from itself by nothing', d2[0] < 1e-12 and d2[1] < 1e-10, d2)
d5 = C._ellipse_deviation(np.array([0.010]), np.array([0.030]), np.array([5.0]))
chk('a superellipse with n = 5 deviates by millimetres, and says so as a fraction too', d5[0] > 0.001 and d5[1] > 0.1, d5)
sq = np.array([[[1.0, 1.0], [-1.0, 1.0], [-1.0, -1.0], [1.0, -1.0]]])
dsq = C._ellipse_deviation(np.array([0.010]), np.array([0.010]), None, sq)
chk('a square outline is far from its ellipse', dsq[1] > 0.2, dsq)

# ---- an ELLIPTICAL section gets the cap: the check does not fire on the case the cap was designed for
f = C.sweep_field(ctrl, (0.010, 0.030, 2.0, 0.0, 0.0), ds=0.005, cap='round')
Q = np.array([[0.0, 0.0, 0.6 + 0.004], [0.0, 0.0, 0.3], [0.0, 0.0, 0.62]])
v = f(Q)
chk('an elliptical section still builds, and the field is finite out in the cap', np.all(np.isfinite(v)), np.round(v, 4))

# ---- a NON-ELLIPTICAL section is refused, with the deviation and the ways out in the message
try:
    C.sweep_field(ctrl, (0.010, 0.030, 5.0, 0.0, 0.0), ds=0.005, cap='round')
    chk('a superellipse with n = 5 is REFUSED with cap=round', False)
except ValueError as e:
    m = str(e)
    chk('a superellipse with n = 5 is REFUSED with cap=round', 'not an ellipse' in m, m[:80])
    chk('the message measures the deviation in mm and as a fraction',
        'mm from that ellipse' in m and '% of min(w,h)' in m, m[m.find('sits'):m.find('sits') + 90])
    chk('the message names the section it refused', 'superellipse with n = 5.00' in m, m[:200])
    chk('the message names the path position', 'path position' in m, m[m.find('path position'):m.find('path position') + 30])
    chk('the message gives the three ways out', "cap='flat'" in m and 'cap_len' in m and 'SWEEP_CAP=1' in m, m[-160:])
    chk('the tolerance is printed as an absolute mm as well as a fraction, so the comparison needs no arithmetic',
        'against a stated tolerance of 1.0% (' in m and 'mm at min(w,h)' in m, m[m.find('against a stated'):m.find('against a stated') + 70])
    chk('the message carries the measured case', '56 mm' in m and '5.6x the wall' in m, m[-200:])

# ---- the ways out work
C.sweep_field(ctrl, (0.010, 0.030, 5.0, 0.0, 0.0), ds=0.005, cap='flat')
chk("cap='flat' is unaffected", True)
_keep = C.SWEEP_CAP_LIMIT
try:
    C.SWEEP_CAP_LIMIT = 1
    C.sweep_field(ctrl, (0.010, 0.030, 5.0, 0.0, 0.0), ds=0.005, cap='round')
    chk('SWEEP_CAP=1 (the cap as the sweep own limit) is allowed: that cap follows the section', True)
finally:
    C.SWEEP_CAP_LIMIT = _keep

# ---- an OUTLINE section: an ellipse outline passes, a non-ellipse outline refuses and names its point count
t = np.linspace(0, 2 * np.pi, 64, endpoint=False)
ell = np.stack([np.cos(t), np.sin(t)], -1)
C.sweep_field(ctrl, (0.010, 0.030, 2.0, 0.0, 0.0), ds=0.005, cap='round', shape=ell)
chk('an elliptical outline passes', True)
try:
    C.sweep_field(ctrl, (0.010, 0.030, 2.0, 0.0, 0.0), ds=0.005, cap='round', shape=ell ** 3)
    chk('a non-elliptical outline is REFUSED and the message names it as an outline', False)
except ValueError as e:
    chk('a non-elliptical outline is REFUSED and the message names it as an outline',
        'not an ellipse' in str(e) and 'an outline of' in str(e), str(e)[:120])

# the refusal names the way out the caller is already nearest, so it reads as a next step
try:
    C.sweep_field(ctrl, (0.010, 0.030, 2.2, 0.0, 0.0), ds=0.005, cap='round')
    chk('a nearly-elliptical section is refused but told it is nearly there', False)
except ValueError as e:
    chk('a nearly-elliptical section is refused but told it is nearly there',
        'Nearest:' in str(e) and 'nearly an ellipse (n = 2.20' in str(e), str(e)[-120:])
try:
    C.sweep_field(ctrl, (0.010, 0.030, 5.0, 0.0, 0.0), ds=0.005, cap='round', cap_len=0.004)
    chk('a caller already setting cap_len is told it does not fix the shape', False)
except ValueError as e:
    chk('a caller already setting cap_len is told it does not fix the shape',
        'not its shape' in str(e), str(e)[-150:])

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
