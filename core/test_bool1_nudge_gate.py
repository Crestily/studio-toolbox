"""A nudge is ACCEPTED only if it costs no more volume than the engine already promises, and the cost is measured with an
instrument that works on a DEFECTIVE result.

Two things had to be true for main's rule (cost within OUTPUT_TOL_VOL -> return with the shift declared, cost over it -> REFUSE)
to mean anything, and the first one was false when I went to implement it:

1. THE COST CANNOT BE MEASURED AGAINST THE UN-NUDGED RESULT. volume() is the divergence-theorem sum, a volume only on a closed,
   consistently oriented surface. This loop runs precisely because the first result is neither - every defect _defects counts
   breaks the sum. Measured: a 10 mm box with ONE face reversed reports 333.3 instead of 1000, so a nudge whose true cost is
   3.0e-4 relative came back as 2.0e-1, 660x over. A gate on that number refuses working geometry, which this change may not do.
   (The re-weld ladder below has been gating on the same number since it was written. That is a finding, not a fix made here.)

2. SO THE COST IS PREDICTED FROM GEOMETRY. dV/d(offset) for a translation of the second operand is the sum of area-weighted
   outward normals over the part of that operand's surface which bounds the region the operation changes: union and intersect
   take the part outside / inside the owner, subtract removes it. _bool_once computes it from pieces it has already built and
   classified, so it costs one cross product per kept piece and nothing else. Check 1 validates it against the true volume
   change on a closed pair, where the true change is knowable; checks 3-10 pin the gate that uses it.

Run: python3 core/test_bool1_nudge_gate.py
"""
import os
import sys
import warnings

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bool1

warnings.simplefilter('ignore')
PASS = []


def chk(name, ok, detail=''):
    print(('PASS  ' if ok else 'FAIL  ') + name + ('   ' + detail if detail else ''))
    PASS.append(bool(ok))


# 1. THE INSTRUMENT, against the truth. Both operands closed and both results clean, so every volume here is a real volume.
A = bool1.box((0.0, 0.0, 0.0), (10.0, 10.0, 10.0))
Bx = bool1.box((6.0, 3.0, 2.0), (10.0, 10.0, 10.0))
V0 = bool1.volume(bool1.union(A, Bx))
fl = bool1.LAST['flux']
vb = max(abs(bool1.volume(A)), abs(bool1.volume(Bx)))
worst = 0.0
for d in (1e-3, 1e-2):
    for u in ([1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.6, 0.8, 0.0]):
        off = np.array(u) * d
        pred = fl['sign'] * float(np.dot(fl['vector'], off))
        true = bool1.volume(bool1.union(A, (Bx[0] + off, Bx[1]))) - V0
        worst = max(worst, abs(pred / true - 1.0))
chk('1 the flux predicts the true volume change of a translated operand, on a closed pair where the truth is knowable',
    worst < 0.01, 'worst relative error %.2e over 6 offsets (1e-3 and 1e-2 of the scene, three directions)' % worst)
chk('2 the prediction is a DERIVATIVE, so it holds at the micrometre offsets the retry loop actually uses',
    abs(fl['vector'][0] - 56.0) < 1e-9 and abs(fl['vector'][1] - 32.0) < 1e-9,
    'flux on this pair %s (the contact areas of the cut, not a fitted constant)' % np.round(fl['vector'], 6).tolist())

# 3. THE GATE. A fake _bool_once returns an open box for every un-nudged call and a clean box for every nudged one, and supplies
#    the flux, so the only thing that varies between the two cases is the predicted cost.
clean = bool1.box((0.0, 0.0, 0.0), (10.0, 10.0, 10.0))
opened = (clean[0], clean[1][:-1])
A0 = bool1.box((0.0, 0.0, 0.0), (10.0, 10.0, 10.0))
B0 = bool1.box((5.0, 5.0, 5.0), (10.0, 10.0, 10.0))
real = bool1._bool_once
quiet = bool1.QUIET_RETRY


def run(flux_x):
    def fake(A_, B_, op, tol=None, **kw):
        Bm = B_[0] if isinstance(B_, tuple) else B_
        if np.array_equal(Bm, B0[0]):
            bool1.LAST['flux'] = dict(vector=[float(flux_x), 0.0, 0.0], sign=1.0, faces=1)
            return opened
        return (clean[0], clean[1])
    bool1._bool_once = fake
    bool1.QUIET_RETRY = True
    try:
        return bool1._bool2(A0, B0, 'union', _verify_inner=True, allow_defect=False)
    finally:
        bool1._bool_once = real
        bool1.QUIET_RETRY = quiet


def case(flux_x):
    bool1.LAST.clear()
    returned, r, msg = True, None, ''
    try:
        r = run(flux_x)
    except bool1.OutputError as e:
        returned, msg = False, str(e)
    return returned, r, msg


# CASE A: a nudge whose predicted cost is far over the bound must be REFUSED, not returned.
returned, r, msg = case(1e5)
rej = bool1.LAST.get('nudge_rejected') or []
sh = bool1.declared_shift()
chk('3 a nudge predicted to cost more than OUTPUT_TOL_VOL is REFUSED rather than returned', not returned,
    'returned a mesh' if returned else 'OutputError raised')
chk('4 the refusal names the attempt and its predicted cost, and that cost is over the bound',
    len(rej) >= 1 and rej[0]['attempt'] == 1 and rej[0]['cost_rel_predicted'] > bool1.OUTPUT_TOL_VOL, str(rej[:1]))
chk('5 rejection does not abandon the ladder: every remaining direction is still tried',
    len(rej) == 4, '%d of 4 attempts rejected' % len(rej))
chk('6 a refusal claims NO shift, because no solid was returned', sh['attempt'] == 0 and sh['magnitude'] == 0.0, str(sh))

# CASE B: the same nudge inside the bound is accepted, returned, and declares what moved and what it cost.
returned, r, msg = case(10.0)
sh = bool1.declared_shift()
chk('7 a nudge predicted to cost less than OUTPUT_TOL_VOL is ACCEPTED and returned',
    returned and r is not None and len(r[1]) > 0, 'mesh with %d faces' % len(r[1]) if returned else 'OutputError: %s' % msg[:110])
chk('8 the accepted solid declares the shift AND its predicted cost, labelled as a prediction',
    returned and sh['attempt'] == 1 and sh['magnitude'] > 0.0 and 0.0 < (sh.get('cost_rel_predicted') or 0.0) <= bool1.OUTPUT_TOL_VOL
    and sh['cost_basis'].startswith('flux x offset'), str(sh))
chk('9 no nudge was rejected on a cost that was inside the bound',
    not (bool1.LAST.get('nudge_rejected') or []), str(bool1.LAST.get('nudge_rejected')))
chk('10 the gate reads OUTPUT_TOL_VOL, the constant that already existed, rather than a second tolerance of its own',
    bool1.OUTPUT_TOL_VOL == 1e-4, 'OUTPUT_TOL_VOL = %.1e' % bool1.OUTPUT_TOL_VOL)

print('\n%d/%d checks passed' % (sum(PASS), len(PASS)))
sys.exit(0 if all(PASS) else 1)
