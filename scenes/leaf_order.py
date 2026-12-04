# Leaf distribution experiment. Imports the tree's branch structure READ-ONLY from tree5 (nothing there is
# modified, no topology change) and swaps only the leaf placement.
#   LEAVES=scatter  the tree's own placement (clumps through the crown envelope), unchanged
#   LEAVES=ordered  leaves attached to the branch hierarchy by leafgen.ordered (scenes/leafgen.py)
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
from tree5 import *
import numpy as np
MODE = os.environ.get('LEAVES', 'scatter')
if MODE == 'ordered':
    import leafgen
    LEAF_AT, LEAF_AIM = leafgen.ordered(SEGS, seed=float(os.environ.get('LSEED', 1.0)), n_leaves=int(os.environ.get('LN', 34000)), r_decay=float(os.environ.get('LDEC', 0.010)), r_max=float(os.environ.get('LRMAX', 0.040)), levels=tuple((a, b, c * float(os.environ.get('LP0', 1.0))) for a, b, c in leafgen.LEVELS))
    INSTANCES = {'leaves': dict(INSTANCES['leaves'], at=LEAF_AT, aim=LEAF_AIM)}
print('leaf mode', MODE, 'leaves', len(INSTANCES['leaves']['at']))
