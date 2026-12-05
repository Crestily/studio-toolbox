"""Pin: a body with a bowtie is not a solid, whatever its edge counts and its chi say.

Run: python3 core/test_fanbowtie1.py   (python3 core/pinrun.py core/test_fanbowtie1.py counts the checks)

Two halves, and the order matters: the detector is validated on cases with known answers FIRST, because
the first version of it reported 0 bowties on a mesh that has 4, and a plausible zero is worse than a
crash. Only then does it judge the bird.
"""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, 'scenes')]
import numpy as np
import fanbowtie1 as FB


def ok(name, cond, info=''):
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + info if info else ''))
    assert cond, name


# ---------------------------------------------------------------- 1. the detector, on known cases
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

# ---------------------------------------------------------------- 2. the eagle's body
import scenes.eagle as E
h = float(os.environ.get('EH', '0.013'))
V = np.asarray(E.V, float)
F = np.asarray(E.F, np.int64)
uk, cnt, _ = FB.edge_keys(F)
nfan, bad = FB.fans(V, F)
print('eagle body: V %d F %d, boundary %d, non-manifold-edge %d, chi %+d'
      % (len(V), len(F), int((cnt == 1).sum()), int((cnt > 2).sum()), len(V) - len(uk) + len(F)))
for v in bad:
    print('    BOWTIE vertex %6d at (%.4f, %.4f, %.4f): %d fans'
          % (v, V[v, 0], V[v, 1], V[v, 2], nfan[v]))
ok('the eagle body is a solid: no vertex has more than one face fan at h %.2f mm' % (h * 1e3), bad == [],
   '%d bowtie vertices: %s' % (len(bad), bad))
print('checks: 4 detector cases + 1 body case')
