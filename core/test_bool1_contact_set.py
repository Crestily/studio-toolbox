"""PINNED DEFECT: an exact coplanar contact set of two or more separate contacts on one plane, inside a large merge, and the raw boolean
leaves boundary edges at the contact sites. Run as a script: python3 core/test_bool1_contact_set.py

This test pins the defect. It was written at 11:07 PM to assert the defect was there; at 11:59 PM the raw boolean was changed (a guarded
second _fix_tjunctions pass when boundary edges survive the cleanup, see _bool_once) and the counts moved. What it asserts NOW is the
measured state after that change, and every number carries the measurement that produced it:

    tests/data/bool1_final_merge_pair.npz   A 1536 faces + B 1850 faces -> 5391 faces, 21 boundary edges (WAS 27 before the change)
    tests/data/bool1_windows_176_cutters.npz  union_many(boxes[0:88]) + {block 175, cutters 165, 174} -> 7382 faces, 0 boundary edges
                                              (WAS 3 before the change: this is the pinned target and it is now GREEN)
Every proper subset is clean: a single cutter, either half of boxes[0:88], every two-of-three group of 66, the first 50 and 58 cutters.
So the failing object is the whole contact set and there is no smaller reproduction; these operands ARE the defect report.
"""
import sys, os, warnings
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bool1 as B
warnings.simplefilter('ignore')

HERE = os.path.dirname(os.path.abspath(__file__))
FAIL = []; PASSED = [0]
def ok(name, cond, detail=''):
    print(('PASS  ' if cond else 'FAIL  ') + name + (('  ' + detail) if detail else ''), flush=True)
    if cond: PASSED[0] += 1
    else: FAIL.append(name)

def pair():
    z = np.load(os.path.join(HERE, '..', 'tests', 'data', 'bool1_final_merge_pair.npz'))
    return (z['AV'], z['AF']), (z['BV'], z['BF'])

def boxes():
    z = np.load(os.path.join(HERE, '..', 'tests', 'data', 'bool1_windows_176_cutters.npz'))
    n = len([k for k in z.files if k.startswith('V')])
    return [(z['V%03d' % k], z['F%03d' % k]) for k in range(n)]

A, Bm = pair()
r = B._bool_once(A, Bm, 'union', None); c = B.check(r)
ok('the captured pair still leaves boundary edges in the raw boolean (reduced from 27, NOT fixed)', c['boundary_edges'] == 21,
   '%d faces, bnd %d, nm %d, flipped %d' % (len(r[1]), c['boundary_edges'], c['nonmanifold_edges'], c['flipped_edges']))
sites = B._defect_sites(r)
ok('the bad sites are still on the contact planes', len(sites) >= 1,
   'first site %s' % (np.round(sites[0][0], 6).tolist() if sites else None))

Ms = boxes()
# THE CONSTRUCTION THAT REPRODUCES, exactly: A is the CAPTURED left operand of the failing level 7 step (1536 faces) - NOT a fresh
# union_many(boxes[0:88]), which merges to a different mesh and gives a different count (5006 faces, 6 bnd). A reconstruction of a
# population is not the population. The trio's order matters too: [175,165,174] does not reproduce.
S = B.union_many([Ms[165], Ms[174], Ms[175]])
r2 = B._bool_once(A, S, 'union', None); c2 = B.check(r2)
ok('captured A + the three added bodies now closes (the pinned target: was 3 boundary edges)', c2['boundary_edges'] == 0,
   '%d faces, bnd %d' % (len(r2[1]), c2['boundary_edges']))

# every proper subset is clean: each half of boxes[0:88] merged on its own, then the same trio added, in ONE union_many call
for tag, subs in (('boxes[0:44]', Ms[0:44]), ('boxes[44:88]', Ms[44:88])):
    S1 = B.union_many(subs + [Ms[165], Ms[174], Ms[175]])
    c3 = B.check(S1)
    ok('%s + trio is still clean' % tag, c3['boundary_edges'] == 0, '%d faces, bnd %d' % (len(S1[1]), c3['boundary_edges']))

# THE VERDICT LINE CARRIES WHAT THE BODY DID, NOT ONLY WHAT THE ASSERTIONS SAID (main, 3:00 AM). Measured 3:00 AM: this run
# reported 5 pass / 0 failures while _fix_tjunctions lost two faces inside it, and the area guard was silent on both. Passes and
# failures are a statement about the assertions; faces lost is a statement about the body. A green test that changed the body must
# not read the same as a green test that did not, so the count goes on the same line as the verdict, and the count is monotone over
# the whole process (bool1.LOSS_TOTAL), not per call. The exit code still follows the assertions only: making a lost face fail here
# would turn a pinned target red for a reason nobody has yet established, and a test that goes red for an unproved cause is not a
# test. When the cause is established, the exemption-free count is the thing to assert on.
_lost = B.LOSS_TOTAL.get('faces_lost', 0); _real = B.LOSS_TOTAL.get('faces_lost_unexempted', 0)
# EVERY NUMBER CARRIES ITS MOMENT AND ITS POPULATION (main, 3:53 AM). The lost-face counts are taken at PASS END against the
# committed body; the runs quoted before 3:55 AM counted the same event MID-LOOP, on a body still under construction, and are not
# comparable with these. That is why the moment is on the verdict line and not in a footnote: a number that has lost either its
# moment or its population is a claim, not a measurement.
print('\nVERDICT: %d pass, %d failure(s), %d face(s) lost (%d with no exemption)   [counted at PASS END on the committed body; pre-3:55 AM figures were mid-loop and are NOT comparable]%s'
      % (PASSED[0], len(FAIL), _lost, _real, '   <-- GREEN TEST THAT ALTERED THE BODY' if (not FAIL and _real) else ''))
sys.exit(1 if FAIL else 0)
