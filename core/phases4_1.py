import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import profile1 as P, skin_horse as HH
net = P.build(); M = net.transforms(); bmin, bmax = net.bounds()
print('h=%.4f bmin %s' % (P.H, np.round(bmin, 4)))
for nm in [b.name for b in net.bones if 'Hoof' in b.name]:
    b = [x for x in net.bones if x.name == nm][0]; p = (M[nm] @ np.r_[np.asarray(b.ctrl, float)[-1], 1.0])[:3]
    print('%-11s pos (%+.4f %+.4f %+.4f)  phase x %.3f y %.3f z %.3f' % (nm, *p, *(((p - bmin) / P.H) % 1)))
print('FILLET', HH.FILLET, 'MUSCLE', HH.MUSCLE, 'JOINT_K', HH.JOINT_K)
