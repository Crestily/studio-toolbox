"""Which joints blend at a point, with what radius, gate and mask, and the two fields' signed distances there. A READ."""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import profile1 as P, skin1 as S
net = P.build()
for pt in ((1.14, 0.0, 1.43), (1.14, 0.045, 1.43), (1.10, 0.06, 1.46)):
    Pt = np.array([pt]); D = net.dists(Pt)
    print('point %s  raw field values (mm, <0 inside): ' % (pt,) + ', '.join('%s %+.1f' % (b.name, 1000*float(np.asarray(D[k]).ravel()[0])) for k, b in enumerate(net.bones) if abs(float(np.asarray(D[k]).ravel()[0])) < 0.12))
    print('   blended %+.1f mm  raw min %+.1f mm' % (1000*float(net.field(Pt)[0]), 1000*min(float(np.asarray(d).ravel()[0]) for d in D)))
    for (i, j, rho, q, reach, gate, bis, rm) in net.joints:
        m = float(S._smoothstep((reach - np.linalg.norm(Pt - q, axis=1)) / max(reach * 0.35, 1e-9))[0]) * gate
        di, dj = float(np.asarray(D[i]).ravel()[0]), float(np.asarray(D[j]).ravel()[0])
        if m > 1e-3 and max(di, dj) < 1.5 * rho * m + 1e-9 and rho * m > 0 and min(di, dj) < rho * m:
            print('   ACTS  %-9s <- %-9s rho %.1f mm  mask %.2f  radius used %.1f mm  fields %+.1f / %+.1f mm' % (net.bones[j].name, net.bones[i].name, 1000*rho, m, 1000*rho*m, 1000*di, 1000*dj))
