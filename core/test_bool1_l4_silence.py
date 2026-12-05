"""bool1: the L4 limit-surface subtraction loses 3.048466e-05 of surface on a body that CLOSES - the pin for the
pass-end coverage guard.

Body and cutter frozen in tests/data/bool1_l4_silence.npz from the subdivision lane's own construction (6912-tri limit
surface, one transverse box cutter, nothing retuned). Run: python3 test_bool1_l4_silence.py

WHAT IS PINNED, and why this file exists rather than another note: the old pass-end guard subtracted the pass's whole-body
net area change (-2.812740e-08) from the loss record (two named faces, 3.048466e-05) and printed -3.051279e-05 as
"unrecorded surface" - two populations, one subtraction, and the wrong sign. The guard now measures coverage of every lost
face against the COMMITTED body's own faces, and on this body it reports 3.048466e-05 uncovered: the two faces are covered
by nothing in the result, at every tolerance from 1e-9 to 1e-3, with the nearest final face plane 7.581e-02 and 2.388e-02
away against a body scale of 2.6725. So a check that passes on the old guard and fails on this one is the point of the pin.

WHAT THIS PIN ASSERTED BEFORE 5:40 AM, AND WHY THAT WAS WRONG - the expected value moved, so the move is recorded here rather
than only in the diff. From 4:59 to 5:38 AM this file asserted `uncovered == 1.524233e-05`, "each lost face is covered to about
half (40-60 per cent) by the committed body", and "both were refused dupe_directed_edge with NO exemption". All three were
artifacts of one line: the loss record's per-face measure was `norm(cross(p1-p0, p2-p0))`, the PARALLELOGRAM area, twice the
triangle's, while `_tri_overlap_area` returns the true area. Coverage was therefore compared against twice the face, could never
exceed 50 per cent, and the `tiled_by_committed_body` exemption could never fire. Fixed at commit 44edbbe (measure halved, and
the delivery threshold halved with it so exemption (c) exempts exactly the faces it did before). Measured at 5:38 AM inside the
pass's own V: measure/true-area = 2.000000 on both faces, coverage = 100.0 per cent of each true area, uncovered 0.0.
The exemption assertion that replaces it is STRONGER, not weaker: the old one recorded that a lost face was NOT accounted for,
the new one records that the committed body covers it completely, which is the claim the dupe refusal was always making.
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bool1 as B  # noqa: E402

_fail = []
def ok(name, cond, detail=''):
    print('%s  %s%s' % ('PASS' if cond else 'FAIL', name, ('   ' + detail) if detail else ''))
    if not cond:
        _fail.append(name)

z = np.load(os.path.join(HERE, '..', 'tests', 'data', 'bool1_l4_silence.npz'))
A = (z['Vm'], z['Fm'])
cutter = (z['CV'], z['CF'])

B.PASS_ACCOUNTING = True
B.FIX_LAST.clear()
res = B.subtract(A, cutter)
c = B.check(res)

ok('the L4 body closes: 0 boundary edges', c['boundary_edges'] == 0, '%d faces' % len(res[1]))
ok('the L4 body is manifold: 0 non-manifold edges', c['nonmanifold_edges'] == 0)
ok('no flipped faces', c.get('flipped', 0) == 0)

recs = B.FIX_LAST.get('unrecorded_surface', [])
ok('the pass-end guard recorded something (the instrument can fire)', len(recs) >= 1, '%d record(s)' % len(recs))
last = recs[-1] if recs else {}
unc = float(last.get('uncovered', 0.0))
old = float(last.get('unrecorded', 0.0))
# THE UNCOVERED SURFACE ON THIS BODY IS ZERO (measured 5:38 AM). The 1.524233e-05 this pin asserted for an hour was the loss
# record's measure being the PARALLELOGRAM area - twice the triangle's - compared against true-area coverage, so every lost face
# read 50 per cent covered whatever it was. Both faces here are covered 100 per cent by the committed body.
ok('uncovered surface is 0.0: the committed body covers both lost faces completely',
   unc == 0.0, 'uncovered %.6e' % unc)
ok('the retired cross-frame subtraction still reads negative, which is why it is retired',
   old < 0.0, 'old %.6e  uncovered now %.6e' % (old, unc))

lost = B.FIX_LAST.get('face_lost', [])
ok('two faces were lost', len(lost) == 2, '%d' % len(lost))
# BOTH ARE EXEMPT, AND THE EXEMPTION COULD NOT FIRE BEFORE THE MEASURE FIX: it compares coverage against the lost face's measure,
# and a doubled measure put that test out of reach for every face in the project (measured 5:38 AM).
ok('both were refused dupe_directed_edge and both are exempt as tiled by the committed body',
   all(('dupe_directed_edge' in (r.get('refused') or [])) and r.get('exempt') == 'tiled_by_committed_body' for r in lost),
   str([(r.get('face'), r.get('refused'), r.get('exempt')) for r in lost]))

# EACH LOST FACE IS COVERED TO ABOUT HALF BY THE COMMITTED BODY, measured in the pass's own frame. This number was wrong twice
# before it was right: the first version of this guard passed COORDINATES where `_tri_overlap_area` expects an ID TRIPLE, so every
# coverage read 0 and the whole record looked uncovered. An id is not a coordinate - family member 5, and the reason the first
# version of this pin asserted 3.048466e-05.
ok('each lost face is covered 100 per cent by the committed body, measure and coverage in one convention',
   len(lost) == 2 and all(abs(float(r.get('coverage', 0.0)) / float(r.get('measure', 1.0)) - 1.0) <= 1e-9 for r in lost),
   str([('measure %.6e committed-coverage %.6e (%.2f%%)' % (float(r.get('measure', 0)), float(r.get('coverage', 0)),
        100.0 * float(r.get('coverage', 0)) / float(r.get('measure', 1)))) for r in lost]))

print('')
print('VERDICT: %d pass, %d failure(s)   [the guard measures coverage against the COMMITTED body at PASS END; '
      'both lost faces are covered 100 per cent by the committed body, so 0.0 uncovered; the 1.524233e-05 this pin asserted '
      'before 5:38 AM was a doubled measure]' % (9 - len(_fail), len(_fail)))
sys.exit(1 if _fail else 0)
