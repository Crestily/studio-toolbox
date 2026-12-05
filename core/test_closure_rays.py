"""Pin for closure-by-ray parity, and for the rule that a closure claim needs BOTH measures.

Why it exists: edge keys were built as a*len(V)+b in the face array's int32 dtype, so above 46340 vertices the keys overflow
and unrelated edges collide. A collision between two boundary edges produces a key with two faces, which READS AS CLOSED. Ray
parity never looks at an edge key, so it is the independent measure that survives that fault."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import formcheck1 as FC
import iso1

ok = True
def chk(name, cond, extra=''):
    global ok
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if extra else ''))
    ok = ok and bool(cond)

ax = [np.arange(-0.6, 0.6, 0.03)] * 3
X, Y, Z = np.meshgrid(*ax, indexing='ij')
V, F = iso1.isosurface(np.sqrt(X ** 2 + Y ** 2 + Z ** 2) - 0.5, lo=(-0.6,) * 3, h=0.03, level=0.0)

# 1. a closed sphere: both measures agree
M = FC.Mesh(V, F)
c = FC.closure(M, n=60)
chk('closed sphere: edge parity closed', c['edge']['closed'] is True, c['edge'])
chk('closed sphere: ray parity finds no odd crossing count', c['ray']['verdict'] == 'CLOSED' and c['ray']['odd'] == 0, c['ray'])
chk('closed sphere: the two measures agree and the verdict is CLOSED', c['agree'] and c['verdict'] == 'CLOSED', c['verdict'])

# 2. an OPEN mesh: both measures agree the other way
Mo = FC.Mesh(V, F[:len(F) // 2])
co = FC.closure(Mo, n=60)
chk('open mesh: edge parity open', co['edge']['closed'] is False, co['edge'])
chk('open mesh: ray parity finds odd crossing counts', co['ray']['verdict'] == 'OPEN' and co['ray']['odd'] > 0, co['ray'])
chk('open mesh: verdict OPEN, not a single-instrument pass', co['verdict'] == 'OPEN', co['verdict'])

# 3. THE COLLISION CASE: a doctored edge count that claims closed. This is what an int32 key collision looks like from the
#    outside, and it is the reason the second measure exists.
Md = FC.Mesh(V, F[:len(F) // 2])
Md.n_boundary_edges = 0
Md.all_closed = True
cd_ = FC.closure(Md, n=60)
chk('a false edge-closed claim is caught by ray parity', cd_['verdict'].startswith('DISAGREE'), cd_['verdict'][:80])
chk('the disagreement names both measures', 'by edge parity' in cd_['verdict'] and 'by ray parity' in cd_['verdict'], cd_['verdict'][:90])

# 4. deterministic for a given seed, and the odd ray indices are named
a = FC.closure_rays(Mo, n=40, seed=3)
b = FC.closure_rays(Mo, n=40, seed=3)
chk('the same seed gives the same answer', a['odd'] == b['odd'] and a['odd_rays'] == b['odd_rays'], (a['odd'], b['odd']))
chk('the odd rays are named, not just counted', len(a['odd_rays']) == a['odd'] and all(isinstance(i, int) for i in a['odd_rays']))

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
