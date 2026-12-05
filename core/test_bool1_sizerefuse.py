"""The coplanar-cap union must come back as a NAMED REFUSAL, not as a process death.

The chair lane's repro (tests/data/bool1_coplanar_cap.npz): a 112-triangle cylinder and a 192-triangle box whose caps are
coplanar at z = 52. Both operands are closed 0/0/0 and tiny. bool1.union on them asked for 1.9 GB and was killed by the kernel
on a 2 GB box shared by four lanes, which is an outage for the other lanes, not a result for this one.

Measured cause, not guessed: at the weld, 17070 vertices at tol 2.22e-4 carry 146,999,180 vertex pairs within tolerance, because
the coplanar cap is cut into thousands of pieces that share their boundary vertices. query_pairs materialises that list, so the
allocation is the cluster's square. The guard counts with cKDTree.count_neighbors, which returns the same number without
building the pairs, and refuses before the list exists.

This pin asserts the refusal NAMES the degeneracy and says the list was not built, and that it is not mistakable for a size
limit - main's contract, 9:22: a refusal that reads like a size-limit refusal will be confused with one the first time someone
sees it on a body that is not coplanar.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bool1

PASS = []


def chk(name, ok, detail=''):
    print(('PASS  ' if ok else 'FAIL  ') + name + ('   ' + detail if detail else ''))
    PASS.append(bool(ok))


def closed(V, F):
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    k = np.sort(e, 1)
    _, cnt = np.unique(k, axis=0, return_counts=True)
    return int((cnt == 1).sum()), int((cnt > 2).sum())


here = os.path.dirname(os.path.abspath(__file__))
d = np.load(os.path.join(here, '..', 'tests', 'data', 'bool1_coplanar_cap.npz'))
cyl = (d['cylV'], d['cylF'])
box = (d['boxV'], d['boxF'])

b1, n1 = closed(*cyl)
b2, n2 = closed(*box)
chk('1 the two operands are individually closed (the refusal is not about the input being invalid)', b1 == 0 and n1 == 0 and b2 == 0 and n2 == 0,
    'cyl boundary %d non-manifold %d; box boundary %d non-manifold %d' % (b1, n1, b2, n2))

refusal = None
try:
    bool1.union(cyl, box)
except bool1.SizeRefusal as e:
    refusal = str(e)
except MemoryError:
    chk('2 the coplanar union raises SizeRefusal, not MemoryError', False, 'it raised MemoryError: the guard is not before the allocation')
    print('\nVERDICT: %d pass, %d failure(s)' % (sum(PASS), len(PASS) - sum(PASS)))
    raise SystemExit(1)

chk('2 the coplanar union raises SizeRefusal, not MemoryError', refusal is not None,
    (refusal or 'no exception: the union returned, so this repro no longer reproduces the defect and the pin must be re-aimed at the new behaviour')[:120])

if refusal:
    low = refusal.lower()
    chk('3 the refusal names the DEGENERACY (coplanar / same plane), not a size', 'coplanar' in low and 'plane' in low,
        refusal[:120])
    chk('4 the refusal says the allocation was NOT made', ('not built' in low) or ('not attempted' in low), refusal[:120])
    chk('5 the refusal says it is not a size limit', 'not a size limit' in low, refusal[:120])
    chk('6 the refusal carries the measured pair count, so the next reader sees the square', 'pairs' in low,
        [x for x in refusal.split('. ') if 'pairs' in x][0][:120])

# the guard must not fire on a well-formed pair: a box unioned with a cylinder that does NOT touch a face plane
cyl2 = bool1.cylinder((330.0, 0.0, 53.0), (330.0, 0.0, 84.0), 15.0, 28)
ok = True
try:
    V, F = bool1.union(cyl2, box)
    ok = len(F) > 0
except Exception as e:
    ok = False
    detail = '%s: %s' % (type(e).__name__, str(e)[:100])
chk('7 the same pair OFFSET by 1 mm unions normally (the guard is a degeneracy refusal, not a blanket limit)', ok,
    'cylinder moved from z=52 to z=53, i.e. off the box face plane')

print('\nVERDICT: %d pass, %d failure(s)' % (sum(PASS), len(PASS) - sum(PASS)))
raise SystemExit(0 if all(PASS) else 1)
