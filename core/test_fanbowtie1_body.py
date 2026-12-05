"""BASELINE PIN, NOT IN THE GATE: the eagle body is a solid - no vertex has more than one face fan.

It builds the eagle body at EH (default 13 mm), which costs about 22 s, so it is excluded from scripts/pins.txt and recorded
there with its reason. It is registered EXPECTED-RED in expected_red.txt as ACCEPTED, NOT OWED.

Three outcomes, deliberately different:
  0 bowties            -> PASS (exit 0). pins.py's rot check then fails the gate on a registered test that went green, so
                          the register line has to be deleted in the same commit that fixes the four.
  exactly the 4 known  -> REGISTERED RED (exit 1), named as registered, with the addresses.
  any other set        -> NEW NUMBER (exit 1). A worsening is not covered by the registration: the register names four
                          specific vertices, not "some bowties".

Run: python3 core/test_fanbowtie1_body.py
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

if not bad:
    print('UNEXPECTED PASS: the eagle body has no bowtie vertex at h %.2f mm. The criterion is met, so the line for this file '
          'in expected_red.txt MUST BE DELETED IN THIS SAME COMMIT - a registered red that goes green and stays registered is '
          'a defect that has become a permission.' % (h * 1e3))
    sys.exit(0)

if set(bad) == set(REGISTERED):
    print('REGISTERED RED: the %d known bowtie vertices named in expected_red.txt are still present and are still the only '
          'ones: %s' % (len(bad), ', '.join('%d (%.4f, %.4f, %.4f)' % ((v,) + REGISTERED[v]) for v in sorted(bad))))
    sys.exit(1)

print('NEW NUMBER: the eagle body has %d bowtie vertices %s. The register names exactly %d, at %s. A different set is not '
      'covered by that registration - it is a new fault, and it is reported as one.'
      % (len(bad), bad, len(REGISTERED), sorted(REGISTERED)))
sys.exit(1)
