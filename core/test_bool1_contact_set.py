"""PINNED DEFECT: an exact coplanar contact set of two or more separate contacts on one plane, inside a large merge, and the raw boolean
leaves boundary edges at the contact sites. Run as a script: python3 core/test_bool1_contact_set.py

This test asserts the DEFECT IS STILL THERE. When a fix lands, it goes green by changing the expected counts, and the counts it expects are
written next to the measurement that produced them so the change is deliberate rather than incidental.

Measured 11:07 PM on the captured operands (default 'material' oracle, no retry ladder - _bool_once, so this measures the raw boolean):
    tests/data/bool1_final_merge_pair.npz   A 1536 faces + B 1850 faces -> 5389 faces, 27 boundary edges, 7.6 s
    tests/data/bool1_windows_176_cutters.npz  union_many(boxes[0:88]) + {block 175, cutters 165, 174} -> 7381 faces, 3 boundary edges
Every proper subset is clean: a single cutter, either half of boxes[0:88], every two-of-three group of 66, the first 50 and 58 cutters.
So the failing object is the whole contact set and there is no smaller reproduction; these operands ARE the defect report.
"""
import sys, os, warnings
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bool1 as B
warnings.simplefilter('ignore')

HERE = os.path.dirname(os.path.abspath(__file__))
FAIL = []
def ok(name, cond, detail=''):
    print(('PASS  ' if cond else 'FAIL  ') + name + (('  ' + detail) if detail else ''), flush=True)
    if not cond: FAIL.append(name)

def pair():
    z = np.load(os.path.join(HERE, '..', 'tests', 'data', 'bool1_final_merge_pair.npz'))
    return (z['AV'], z['AF']), (z['BV'], z['BF'])

def boxes():
    z = np.load(os.path.join(HERE, '..', 'tests', 'data', 'bool1_windows_176_cutters.npz'))
    n = len([k for k in z.files if k.startswith('V')])
    return [(z['V%03d' % k], z['F%03d' % k]) for k in range(n)]

A, Bm = pair()
r = B._bool_once(A, Bm, 'union', None); c = B.check(r)
ok('the captured pair still leaves boundary edges in the raw boolean', c['boundary_edges'] == 27,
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
ok('captured A + the three added bodies still breaks', c2['boundary_edges'] == 3,
   '%d faces, bnd %d' % (len(r2[1]), c2['boundary_edges']))

# every proper subset is clean: each half of boxes[0:88] merged on its own, then the same trio added, in ONE union_many call
for tag, subs in (('boxes[0:44]', Ms[0:44]), ('boxes[44:88]', Ms[44:88])):
    S1 = B.union_many(subs + [Ms[165], Ms[174], Ms[175]])
    c3 = B.check(S1)
    ok('%s + trio is still clean' % tag, c3['boundary_edges'] == 0, '%d faces, bnd %d' % (len(S1[1]), c3['boundary_edges']))

print('\n%d failure(s)' % len(FAIL))
sys.exit(1 if FAIL else 0)
