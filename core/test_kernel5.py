"""Pinned: module 5, continuity across a seam, against the six acceptance cases whose numbers were written down in
LOG_kernel.md (12:48, REV 3) BEFORE this code existed. A first run that disagrees with that table is a defect, not a
surprise, and every expected zero is a bound of 1e-6 rather than an equality.

The two things this file is really protecting:
  - the tangent angle is ORIENTED. Case 4 is two patches in the same plane with opposed normals: positionally perfect,
    a fold, and the sign-blind reading calls it 0.000 deg. Both readings are asserted on identical geometry, because a
    control that only ever sees the right answer is a sentence.
  - ok and meets are different questions. Case 1 is a 0.5 mm translation: the tangents are identical, so ok['G1'] is
    True while meets['G1'] is False. Reporting one flag would blame the tangents for a translation.
"""
import sys
import os

import numpy as np

_CORE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(_CORE), _CORE]
import kernel1 as K                                            # noqa: E402

ok = True


def chk(name, cond, note=''):
    global ok
    ok &= bool(cond)
    print(('PASS ' if cond else 'FAIL ') + name, note)


def near(a, b, tol=1e-6):
    return abs(a - b) < tol


VS = np.linspace(0.1, 0.9, 9)
SEAM_U = 0.5
SA = np.array([[SEAM_U, v] for v in VS])
SB = np.array([[SEAM_U, v] for v in VS])

flat = K.Surface(lambda u, v: np.array([u, v, 0.0]), name='flat')
drop = K.Surface(lambda u, v: np.array([u, v, 0.0005]), name='flat+0.5mm')      # 0.5 mm with the metre as model unit
c12, s12 = np.cos(np.radians(12.0)), np.sin(np.radians(12.0))
crease = K.Surface(lambda u, v: np.array([SEAM_U + (u - SEAM_U) * c12, v, (u - SEAM_U) * s12]), name='creased-12deg')
fold = K.Surface(lambda u, v: np.array([1.0 - u, v, 0.0]), name='fold-opposed-normal')
R = 0.1
kappa_a = K.Surface(lambda u, v: np.array([u, v, (u - SEAM_U) ** 2 / (2 * R)]), name='kappa-A')
kappa_b = K.Surface(lambda u, v: np.array([u, v, 0.6 * (u - SEAM_U) ** 2 / (2 * R)]), name='kappa-B')

# ---- case 1: G0 broken by a 0.5 mm translation. The tangents do not move, and the report has to say so.
r1 = K.continuity(flat, drop, {'A': SA, 'B': SB}, order='G2')
print(K.continuity_table(r1))
chk('case 1 gap is 0.500 mm', near(r1['measured']['gap_mm'], 0.5, 1e-4), '%.6f' % r1['measured']['gap_mm'])
chk('case 1 tangent is identical (a translation rotates nothing)', r1['measured']['tangent_deg'] < 1e-6,
    '%.3e deg' % r1['measured']['tangent_deg'])
chk('case 1 curvature below the floor, absolute form, reason stated',
    r1['measured']['curvature_pct'] is None and r1['measured']['curvature_abs'] < 1e-6
    and r1['reason'].get('G2') == 'below floor',
    '%r %r' % (r1['measured']['curvature_abs'], r1['reason'].get('G2')))
chk('case 1 flags are ok F/T/T and meets F/F/F', r1['ok'] == {'G0': False, 'G1': True, 'G2': True}
    and r1['meets'] == {'G0': False, 'G1': False, 'G2': False}, '%r %r' % (r1['ok'], r1['meets']))

# ---- case 2: G1 broken by a 12 deg crease with no gap. Curvature across a crease is undefined, so it must be None.
r2 = K.continuity(flat, crease, {'A': SA, 'B': SB}, order='G2')
print(K.continuity_table(r2))
chk('case 2 gap is a bound of 1e-6 mm', r2['measured']['gap_mm'] < 1e-6, '%.3e' % r2['measured']['gap_mm'])
chk('case 2 tangent is 12.000 deg', near(r2['measured']['tangent_deg'], 12.0, 1e-6), '%.6f' % r2['measured']['tangent_deg'])
chk('case 2 curvature is None with reason "not measurable"',
    r2['measured']['curvature_pct'] is None and r2['measured']['curvature_abs'] is None
    and r2['reason'].get('G2') == 'not measurable', '%r' % (r2['reason'],))
chk('case 2 flags are ok T/F/None and meets T/F/F', r2['ok'] == {'G0': True, 'G1': False, 'G2': None}
    and r2['meets'] == {'G0': True, 'G1': False, 'G2': False}, '%r %r' % (r2['ok'], r2['meets']))

# ---- case 3: G2 broken, curvature jumps from 1/R to 0.6/R with the tangent plane shared. The only row where a
# percentage is the honest answer.
r3 = K.continuity(kappa_a, kappa_b, {'A': SA, 'B': SB}, order='G2')
print(K.continuity_table(r3))
chk('case 3 gap is a bound of 1e-6 mm', r3['measured']['gap_mm'] < 1e-6, '%.3e' % r3['measured']['gap_mm'])
chk('case 3 tangent is a bound of 1e-6 deg', r3['measured']['tangent_deg'] < 1e-6, '%.3e' % r3['measured']['tangent_deg'])
chk('case 3 curvature is 40.0 per cent', near(r3['measured']['curvature_pct'], 40.0, 0.05),
    '%.6f' % r3['measured']['curvature_pct'])
chk('case 3 flags are ok T/T/F and meets T/T/F', r3['ok'] == {'G0': True, 'G1': True, 'G2': False}
    and r3['meets'] == {'G0': True, 'G1': True, 'G2': False}, '%r %r' % (r3['ok'], r3['meets']))

# ---- case 4: the zero-gap control. Same plane, opposed normals: positionally perfect, a fold. Both readings asserted.
r4 = K.continuity(flat, fold, {'A': SA, 'B': SB}, order='G2')
print(K.continuity_table(r4))
chk('case 4 gap is a bound of 1e-6 mm (the fold is positionally perfect)', r4['measured']['gap_mm'] < 1e-6,
    '%.3e' % r4['measured']['gap_mm'])
chk('case 4 sign-aware tangent is 180.000 deg', near(r4['measured']['tangent_deg'], 180.0, 1e-6),
    '%.6f' % r4['measured']['tangent_deg'])
chk('case 4 flags are ok T/F/None and meets T/F/F', r4['ok'] == {'G0': True, 'G1': False, 'G2': None}
    and r4['meets'] == {'G0': True, 'G1': False, 'G2': False}, '%r %r' % (r4['ok'], r4['meets']))
r4b = K.continuity(flat, fold, {'A': SA, 'B': SB}, order='G2', sign_aware=False)
chk('case 4 sign-blind reads 0.000 deg on the SAME geometry, which is the wrong answer this control exists to catch',
    r4b['measured']['tangent_deg'] < 1e-6 and r4b['ok']['G1'] is True, '%.3e deg %r'
    % (r4b['measured']['tangent_deg'], r4b['ok']))
# And the sign-blind instrument does not merely miss the tangent: it cannot tell the seam is a fold at all, so it goes on
# to compare curvatures and passes those too. A fold reads as a fully continuous seam on every field. REV 4 corrects the
# table here: the design said G2 would be None, and None would have meant "this instrument knows something is wrong",
# which is exactly what a broken instrument does not know.
chk('case 4 sign-blind reports the fold as G2 as well - a broken instrument does not flag what it cannot see',
    r4b['ok'] == {'G0': True, 'G1': True, 'G2': True} and r4b['meets'] == {'G0': True, 'G1': True, 'G2': True},
    '%r %r' % (r4b['ok'], r4b['meets']))

# ---- case 5: a correct body.
r5 = K.continuity(flat, K.Surface(lambda u, v: np.array([u, v, 0.0])), {'A': SA, 'B': SB}, order='G2')
print(K.continuity_table(r5))
chk('case 5 all three are bounds of 1e-6 and the flags are all True',
    r5['measured']['gap_mm'] < 1e-6 and r5['measured']['tangent_deg'] < 1e-6
    and r5['measured']['curvature_abs'] < 1e-6
    and r5['ok'] == {'G0': True, 'G1': True, 'G2': True}
    and r5['meets'] == {'G0': True, 'G1': True, 'G2': True}, '%r %r' % (r5['ok'], r5['meets']))

# ---- case 6: the correspondence reversed. The requirement is a DIAGNOSIS, not a number: a large gap at EVERY sample,
# worst at one END of the seam, so the next person blames the caller and not the geometry.
# An EVEN sample count, because a reversed correspondence on an odd count has a fixed point: the middle sample
# corresponds to itself and reads zero gap. That is not a defect, it is a signature (see the odd-count row below), but it
# means "large at every sample" can only be asserted where the reversal has no fixed point.
VS10 = np.linspace(0.1, 0.9, 10)
S10 = np.array([[SEAM_U, v] for v in VS10])
r6 = K.continuity(flat, K.Surface(lambda u, v: np.array([u, v, 0.0])), {'A': S10, 'B': S10[::-1]}, order='G2')
print(K.continuity_table(r6))
gaps = [r['gap_mm'] for r in r6['samples']]
chk('case 6 gap is large at EVERY sample', min(gaps) > 10.0, 'min %.3f mm' % min(gaps))
wi = int(np.argmax(gaps))
chk('case 6 worst gap is at an END of the seam (index 0 or n-1)', wi in (0, len(gaps) - 1), 'worst at %d of %d'
    % (wi, len(gaps)))
chk('case 6 flags are ok F/T/True and meets F/F/F', r6['ok'] == {'G0': False, 'G1': True, 'G2': True}
    and r6['meets'] == {'G0': False, 'G1': False, 'G2': False}, '%r %r' % (r6['ok'], r6['meets']))
# REV 4 corrects the table here too: the tangents agree on a reversed correspondence in one plane, so curvature IS
# measurable and comes back as a real number, and ok['G2'] is a real True. The G0 failure is what carries the verdict,
# and meets is False on all three because it is cumulative. One flag would have let this body through.
r6o = K.continuity(flat, K.Surface(lambda u, v: np.array([u, v, 0.0])), {'A': SA, 'B': SB[::-1]}, order='G2')
g6o = [r['gap_mm'] for r in r6o['samples']]
mid = len(g6o) // 2
chk('an ODD count has a fixed point at the middle, so the reversed gap dips to zero exactly there and nowhere else',
    g6o[mid] < 1e-9 and all(g6o[i] > 10.0 for i in range(len(g6o)) if i != mid),
    'middle %.3e, others min %.3f' % (g6o[mid], min(g6o[i] for i in range(len(g6o)) if i != mid)))


# ---- the refusals. Each one is a question this module will not answer, never a weaker answer.
def refuses(name, fn, word=''):
    try:
        fn()
    except K.ContinuityError as e:
        msg = str(e)
        chk(name, word in msg, msg[:110])
        return
    except Exception as e:                                          # a wrong error type is a wrong refusal
        chk(name, False, '%s: %s' % (type(e).__name__, e))
        return
    chk(name, False, 'no refusal')


refuses('an order outside G0/G1/G2 is refused, not lowered',
        lambda: K.continuity(flat, flat, {'A': SA, 'B': SB}, order='G3'), 'never lowered')
refuses('unequal seam lengths are refused',
        lambda: K.continuity(flat, flat, {'A': SA, 'B': SB[:5]}), 'one per sample')
refuses('two seam samples are refused (a chord is not a seam)',
        lambda: K.continuity(flat, flat, {'A': SA[:2], 'B': SB[:2]}), 'n >= 3')
refuses('a seam point outside the patch parameter box is refused',
        lambda: K.continuity(flat, flat, {'A': SA, 'B': np.array([[1.5, 0.5]] * 9)}), 'outside that patch')


class NoSecond:
    """A patch that can be measured at G1 and cannot at G2. It exists to prove the order is not quietly dropped."""
    def __init__(self):
        self.fn = lambda u, v: np.array([u, v, 0.0])

    def partials(self, u, v):
        return np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0])

    def param_bounds(self):
        return ((0.0, 1.0), (0.0, 1.0))


refuses('a patch without second derivatives refuses G2 instead of answering G1',
        lambda: K.continuity(NoSecond(), NoSecond(), {'A': SA, 'B': SB}, order='G2'), 'ask it as G1')
chk('the same patch pair answers G1', K.continuity(NoSecond(), NoSecond(), {'A': SA, 'B': SB}, order='G1')['meets']['G1'])

# ---- the module measures and does not move: a patch is read, never written.
_probe = K.Surface(lambda u, v: np.array([u, v, 0.0]))
_before = np.array(_probe.fn(0.3, 0.7))
K.continuity(_probe, flat, {'A': SA, 'B': SB}, order='G2')
chk('continuity moves nothing: the patch reads the same after the call', np.array_equal(_before, np.array(_probe.fn(0.3, 0.7))))
chk('the ledger records the call', K.ledger().get('continuity', 0) > 0, str(K.ledger().get('continuity')))
chk('the report prints the mm assumption rather than making it silently', 'metre' in r1['units']['gap'])
chk('the report carries the curvature floor it switched on', r1['curvature_floor'] == K.CONTINUITY_FLOOR)

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
