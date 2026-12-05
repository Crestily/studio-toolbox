"""BASELINE TEST, NOT IN THE GATE: the eagle body is a solid - no vertex has more than one face fan.

It builds the eagle body at EH (default 13 mm), about 22 s alone and more under load, so it runs only under
`python3 scripts/pins.py --all` and is named on a commented line in scripts/pins.txt with that reason. It is NOT registered in
expected_red.txt: pins.py appends every registered test to every gate unit after the plan is cut, which pulled this one into
the gate six times unpriced. The accepted-fault record lives in LOG_eagle.md, where a parked exam's accepted fault belongs.

Three outcomes, deliberately different:
  0 bowties            -> PASS (exit 0), and LOG_eagle.md's accepted-fault entry must be closed in the same commit.
  exactly the 4 known  -> KNOWN RED (exit 1), named, with the addresses.
  any other set        -> NEW NUMBER (exit 1). A worsening is not covered by the record: the log names four specific
                          vertices, not "some bowties".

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
    print('UNEXPECTED PASS: the eagle body has no bowtie vertex at h %.2f mm. The criterion is met, so the accepted-fault entry '
          'in LOG_eagle.md MUST BE CLOSED IN THIS SAME COMMIT - an accepted fault that goes away and stays written is a defect '
          'that has become a permission.' % (h * 1e3))
    sys.exit(0)

if set(bad) == set(REGISTERED):
    print('KNOWN RED: the %d bowtie vertices recorded in LOG_eagle.md (accepted, not owed) are still present and are still the only '
          'ones: %s' % (len(bad), ', '.join('%d (%.4f, %.4f, %.4f)' % ((v,) + REGISTERED[v]) for v in sorted(bad))))
    sys.exit(1)

print('NEW NUMBER: the eagle body has %d bowtie vertices %s. The log names exactly %d, at %s. A different set is not '
      'covered by that record - it is a new fault, and it is reported as one.'
      % (len(bad), bad, len(REGISTERED), sorted(REGISTERED)))
sys.exit(1)
