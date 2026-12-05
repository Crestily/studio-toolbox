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
# EVERY ORDER REPORTS, EVEN THE ONE THAT RAISES (main approved 7:36 AM, F5). The line used to be printed only after the whole order
# finished, and the ladder call was outside any try, so the first order that raised killed the run and the remaining orders printed
# nothing - a partial run that read as a complete one, and its "4 boundary edges" error text was quoted as the OPERAND's figure when
# it was one order's. Now each order's line is printed BEFORE the ladder, a raise is printed with the order and the loop carries on.
for order in itertools.permutations(range(3)):
    acc = ms[order[0]]; per = []; raised = None
    for j in order[1:]:
        try:
            r = B._bool_once(acc, ms[j], 'union'); c = B.check(r)
            per.append('nm %d flip %d open %d' % (c['nonmanifold_edges'], c['flipped_edges'], c['boundary_edges']))
            if B._defects(r): bad.append(order)
        except Exception as e:
            raised = 'raised on step %d: %s' % (len(per) + 1, str(e).split(':')[-1].strip()[:120]); break
        try:
            acc = B.union(acc, ms[j], allow_defect=True)   # the ladder column inspects the result on purpose: STRICT_OUTPUT raises by default now
        except Exception as e:
            raised = 'ladder raised after step %d: %s' % (len(per), str(e).split(':')[-1].strip()[:120]); break
    print('%s : %s%s' % (order, ' | '.join(per) if per else '(none)', ('  [' + raised + ']') if raised else ''), flush=True)
print('FAIL: %d of 6 orders have raw defects' % len(set(bad)) if bad else 'ALL OK'); sys.exit(1 if bad else 0)
