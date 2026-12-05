"""Pin: a body with a bowtie is not a solid, whatever its edge counts and its chi say.

Run: python3 core/test_fanbowtie1.py   (python3 core/pinrun.py core/test_fanbowtie1.py counts the checks)

Three outcomes, and they are deliberately different:
  0 bowties            -> the criterion PASSES (exit 0). The register line in expected_red.txt must then be deleted in the
                          same commit: pins.py's rot check fails the gate on a registered test that goes green, which is
                          the only thing that stops an exemption outliving its reason.
  exactly the 4 known  -> REGISTERED RED (exit 1), named as registered, with the addresses.
  any other set        -> NEW NUMBER (exit 1), named as a new number. A worsening is not covered by the register: the
                          register names four specific vertices, not "some bowties".

The detector is validated on cases with known answers FIRST, because the first version of it reported 0 bowties on a mesh
that has 4, and a plausible zero is worse than a crash.
"""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, 'scenes')]
import numpy as np
import fanbowtie1 as FB

# THE REGISTERED FOUR. Addresses, not a count: a count alone would hide one bowtie moving and another appearing.
REGISTERED = {
    840: (-0.0297, -0.2490, 0.3639),
    1027: (-0.0295, 0.2473, 0.3638),
    3309: (0.1206, -0.0663, 0.3396),
    3374: (0.1210, 0.0640, 0.3398),
}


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
nfan, bad0 = FB.fans(Vb, Fb)
ok('a known bowtie is found', bad0 == [0] and nfan[0] == 2, 'bowties %s, fans at vertex 0 = %d' % (bad0, nfan[0]))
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
    print('    BOWTIE vertex %6d at (%.4f, %.4f, %.4f): %d fans' % (v, V[v, 0], V[v, 1], V[v, 2], nfan[v]))
print('checks: 4 detector cases + 1 body case')

if not bad:
    print('UNEXPECTED PASS: the eagle body has no bowtie vertex at h %.2f mm. The criterion is met, so the line for this '
          'file in expected_red.txt MUST BE DELETED IN THIS SAME COMMIT - a registered red that goes green and stays '
          'registered is a defect that has become a permission.' % (h * 1e3))
    sys.exit(0)

if set(bad) == set(REGISTERED):
    print('REGISTERED RED: the %d known bowtie vertices named in expected_red.txt are still present and are still the only '
          'ones: %s' % (len(bad), ', '.join('%d (%.4f, %.4f, %.4f)' % ((v,) + REGISTERED[v]) for v in sorted(bad))))
    sys.exit(1)

print('NEW NUMBER: the eagle body has %d bowtie vertices %s. The register names exactly %d, at %s. A different set is not '
      'covered by that registration - it is a new fault, and it is reported as one.'
      % (len(bad), bad, len(REGISTERED), sorted(REGISTERED)))
sys.exit(1)
