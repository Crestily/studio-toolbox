"""PINNED, CURRENTLY FAILING (main's rule, 3:23 PM): all six orders of a three-solid stack must give zero defects from the RAW
boolean (_bool_once, no retry ladder, no nudge). Measured at 28x10 on 4 Dec: only (1,0,2) is clean; the others have 3 to 6
defect edges (non-manifold + flipped counted separately below). Exit 1 until the T-junction / split fix lands; do not weaken it.
Run: python3 core/test_bool1_perm.py"""
import os, sys, itertools, warnings, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bool1 as B, test_bool1_stack as T
warnings.simplefilter('ignore')
T.NU, T.NV, T.LIFT = 28, 10, 1.6
rows, grids = T.build_row(); ms = [T.solid(P, np.full(P.shape[:2], T.TH)) for P, U, V in grids][:3]
bad = []
for order in itertools.permutations(range(3)):
    acc = ms[order[0]]; per = []
    for j in order[1:]:
        r = B._bool_once(acc, ms[j], 'union'); c = B.check(r)
        per.append('nm %d flip %d open %d' % (c['nonmanifold_edges'], c['flipped_edges'], c['boundary_edges']))
        if B._defects(r): bad.append(order)
        acc = B.union(acc, ms[j], allow_defect=True)   # the ladder column inspects the result on purpose: STRICT_OUTPUT raises by default now
    print(order, ' | '.join(per))
print('FAIL: %d of 6 orders have raw defects' % len(set(bad)) if bad else 'ALL OK'); sys.exit(1 if bad else 0)
