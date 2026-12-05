"""Pin for the round cap's capability check, in BOTH directions: an ellipse builds round with nothing said, and a section that is
not an ellipse BUILDS with a flat cap and a printed deviation.

Measured case behind it: the capital's leaf passes h = 30 mm on a 10 mm wall and every leaf ended in a lens 56 mm thick, 5.6x the
wall, because the round cap is a half-ellipsoid of the section's BOUNDING box.

And the correction behind the pin: the first version REFUSED the non-elliptical section, which stopped the eagle's egg trunk
(3.99 mm off, 5.4%) and its wing airfoil (46.5 mm, 238%) - objects that build perfectly well with a flat end. A check on a derived
quantity must not refuse the input it was derived from, so the cap degrades and the run says so. A pin that tested only the
refusal would have passed on that version and told nobody.
"""
import io, os, sys, contextlib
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
PROBE = np.array([[0.0, 0.0, 0.602]])          # just past the end: negative inside a cap, positive outside a flat end

def build(section, **kw):
    """sweep_field with stdout captured: (field, printed text)."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        f = C.sweep_field(ctrl, section, ds=0.005, **kw)
    return f, buf.getvalue()

# ---- the measuring function
d2 = C._ellipse_deviation(np.array([0.010]), np.array([0.030]), np.array([2.0]))
chk('an ellipse deviates from itself by nothing', d2[0] < 1e-12 and d2[1] < 1e-10, d2)
d5 = C._ellipse_deviation(np.array([0.010]), np.array([0.030]), np.array([5.0]))
chk('a superellipse with n = 5 deviates by millimetres, and says so as a fraction too', d5[0] > 0.001 and d5[1] > 0.1, d5)
sq = np.array([[[1.0, 1.0], [-1.0, 1.0], [-1.0, -1.0], [1.0, -1.0]]])
chk('a square outline is far from its ellipse', C._ellipse_deviation(np.array([0.010]), np.array([0.010]), None, sq)[1] > 0.2)

# ---- DIRECTION ONE: an ellipse gets the round cap, and nothing is said
f, out = build((0.010, 0.030, 2.0, 0.0, 0.0), cap='round')
chk('an elliptical section builds ROUND', float(f(PROBE)[0]) < 0.0, float(f(PROBE)[0]))
chk('and says nothing: no degradation line for a case the cap was designed for', 'ROUND ->' not in out, out.strip()[:80])

# ---- DIRECTION TWO: a section that is not an ellipse BUILDS, with a flat cap and the deviation on the record
f5, out5 = build((0.010, 0.030, 5.0, 0.0, 0.0), cap='round')
chk('a superellipse with n = 5 BUILDS - the object is not refused', True, float(f5(PROBE)[0]))
chk('the cap it got is a REAL cap, not a flat cut: the field is negative past the end', float(f5(PROBE)[0]) < 0.0, float(f5(PROBE)[0]))
chk('the line says the fallback is the SECTION-FOLLOWING cap', 'ROUND -> SECTION-FOLLOWING' in out5, out5.strip()[:70])
chk('the line measures the deviation in mm and as a fraction', 'mm from the ellipse' in out5 and '% of min(w,h)' in out5,
    out5[out5.find('sits'):out5.find('sits') + 80])
chk('the line prints the tolerance as an absolute mm as well as a fraction',
    'against a tolerance of 1.0% (' in out5, out5[out5.find('against a tolerance'):out5.find('against a tolerance') + 60])
chk('the line names the section and the path position', 'superellipse with n = 5.00' in out5 and 'path position' in out5, '')
chk('the line carries the measured 56 mm case', '56 mm' in out5 and '5.6x the wall' in out5, '')

# ---- the only refusal is a caller who demands round AND supplies no fallback
try:
    C.sweep_field(ctrl, (0.010, 0.030, 5.0, 0.0, 0.0), ds=0.005, cap='round', cap_fallback=False)
    chk('cap_fallback=False is the one refusal left', False)
except ValueError as e:
    chk('cap_fallback=False is the one refusal left', 'demanded with cap_fallback=False' in str(e), str(e)[:90])
    chk('and that refusal names the rule', 'refusal belongs on the input' in str(e), str(e)[-140:])

# ---- the other ways out still work
_keep = C.SWEEP_CAP_LIMIT
try:
    C.SWEEP_CAP_LIMIT = 1
    f_lim, out_lim = build((0.010, 0.030, 5.0, 0.0, 0.0), cap='round')
    chk('SWEEP_CAP=1 keeps a real cap and says nothing: it is the same cap the fallback picks',
        'ROUND ->' not in out_lim and float(f_lim(PROBE)[0]) < 0.0, (out_lim.strip()[:60], float(f_lim(PROBE)[0])))
finally:
    C.SWEEP_CAP_LIMIT = _keep
f_flat, _ = build((0.010, 0.030, 5.0, 0.0, 0.0), cap='flat')
chk("cap='flat' is unaffected", float(f_flat(PROBE)[0]) > 0.0, float(f_flat(PROBE)[0]))

# ---- outlines: an elliptical outline keeps its cap, a non-elliptical one degrades and says so
t = np.linspace(0, 2 * np.pi, 64, endpoint=False)
ell = np.stack([np.cos(t), np.sin(t)], -1)
f_o, out_o = build((0.010, 0.030, 2.0, 0.0, 0.0), cap='round', shape=ell)
chk('an elliptical outline builds round and says nothing', 'ROUND ->' not in out_o and float(f_o(PROBE)[0]) < 0.0, out_o.strip()[:60])
f_s, out_s = build((0.010, 0.030, 2.0, 0.0, 0.0), cap='round', shape=ell ** 3)
chk('a non-elliptical outline BUILDS with a real cap and names itself as an outline',
    float(f_s(PROBE)[0]) < 0.0 and 'an outline of' in out_s and 'SECTION-FOLLOWING' in out_s,
    out_s[out_s.find('section is'):out_s.find('section is') + 40])

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
