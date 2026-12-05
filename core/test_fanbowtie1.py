"""GATE PIN: the vertex-fan detector itself, on cases with known answers. Milliseconds, no build.

The body case lives in core/test_fanbowtie1_body.py, which is NOT in the gate: it builds the eagle body (~22 s) and a gate
already 85 s long cannot carry a body build for a parked exam. The split is deliberate - the detector is what stops a broken
instrument from passing, so it is where every commit pays for it, and the body case is a baseline case with an expected-red
registration attached.

Why the detector needs its own pin at all: the first version of it ran a global union-find over all faces and then counted
roots per vertex, which joins two fans at v through a path elsewhere in the mesh. It reported 0 bowties on a mesh that has 4.
Its selftest passed too, because the second tetrahedron was built at vertices 4-7 and shared nothing with the first.
"""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE]
import numpy as np
import fanbowtie1 as FB


def ok(name, cond, info=''):
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + info if info else ''))
    assert cond, name


t1 = np.array([[0., 0., 0.], [1., 0., 0.], [0., 1., 0.], [0., 0., 1.]])
F1 = np.array([[0, 2, 1], [0, 1, 3], [0, 3, 2], [1, 2, 3]])
t2 = np.array([[-1., 0., 0.], [0., -1., 0.], [0., 0., -1.]])
F2 = np.array([[0, 4, 5], [0, 5, 6], [0, 6, 4], [4, 5, 6]])       # vertex 0 shared by both tetrahedra
Vb = np.vstack([t1, t2])
Fb = np.vstack([F1, F2])
uk, cnt, _ = FB.edge_keys(Fb)
nfan, bad = FB.fans(Vb, Fb)
ok('a known bowtie is found', bad == [0] and nfan[0] == 2, 'bowties %s, fans at vertex 0 = %d' % (bad, nfan[0]))
ok('and no edge test can see it', int((cnt == 1).sum()) == 0 and int((cnt > 2).sum()) == 0,
   'boundary %d, non-manifold-edge %d' % (int((cnt == 1).sum()), int((cnt > 2).sum())))
ok('and its chi is odd, which is impossible for a closed surface',
   (len(Vb) - len(uk) + len(Fb)) % 2 == 1, 'chi %+d' % (len(Vb) - len(uk) + len(Fb)))
nfan1, bad1 = FB.fans(t1, F1)
ok('a known solid has no bowtie', bad1 == [], 'bowties %s' % (bad1,))
print('checks: 4 detector cases')
