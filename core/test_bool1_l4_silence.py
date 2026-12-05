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
ok('uncovered surface is 3.048466e-05, measured against the committed body',
   abs(unc - 3.048466e-05) <= 1e-6 * 3.048466e-05, 'uncovered %.6e' % unc)
ok('the retired cross-frame subtraction disagrees in SIGN, which is why it is retired',
   old < 0.0 < unc, 'old %.6e  new %.6e' % (old, unc))

lost = B.FIX_LAST.get('face_lost', [])
ok('two faces were lost', len(lost) == 2, '%d' % len(lost))
ok('both were refused dupe_directed_edge with no exemption',
   all(('dupe_directed_edge' in (r.get('refused') or [])) and not r.get('exempt') for r in lost),
   str([(r.get('face'), r.get('refused'), r.get('exempt')) for r in lost]))
# THE POINT OF THE FIX, as an assertion: the retired per-face coverage counted pieces that are not in the committed body, so it
# read about fifty per cent, while coverage by the committed body is zero. Both numbers are pinned here, because the gap between
# them IS the defect the guard now measures correctly.
uf = last.get('uncovered_faces', [])
ok('both lost faces are covered by nothing in the COMMITTED body', len(uf) == 2 and all(float(u[2]) < 1e-12 for u in uf),
   str([('measure %.3e committed-coverage %.3e' % (float(u[1]), float(u[2]))) for u in uf]))
ok('the retired piece-based coverage read about half, on pieces that did not survive',
   all(0.4 < float(r.get('coverage', 0.0)) / float(r.get('measure', 1.0)) < 0.6 for r in lost),
   str([('%.1f%%' % (100.0 * float(r.get('coverage', 0.0)) / float(r.get('measure', 1.0)))) for r in lost]))

print('')
print('VERDICT: %d pass, %d failure(s)   [the guard measures coverage against the COMMITTED body at PASS END; '
      '3.048466e-05 uncovered on a closed, manifold body]' % (9 - len(_fail), len(_fail)))
sys.exit(1 if _fail else 0)
