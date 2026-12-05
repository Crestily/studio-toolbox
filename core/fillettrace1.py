import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import profile1 as P, skin1 as S
net = P.build()
print('FILLET %.3f; joint rho as built vs fillet x min(rp, rc) recomputed from the sections' % net.fillet)
for (i, j, rho, q, reach, gate, bis, rm) in net.joints:
    pb, cb = net.bones[i], net.bones[j]
    Pp = net.paths[i]; uj = float(np.argmin(np.linalg.norm(Pp - q, axis=1))) / max(len(Pp) - 1, 1)
    rp, rc = S._radius(pb.section, uj), S._radius(cb.section, 0.0)
    rule = net.fillet * min(rp, rc)
    if 'Hoof' in cb.name or 'Pastern' in cb.name or 'Cannon' in cb.name:
        print('%-12s <- %-12s uj %.2f rp %.1f rc %.1f mm | built rho %.2f mm | rule %.2f mm | %s | gate %.0f' % (cb.name, pb.name, uj, 1000*rp, 1000*rc, 1000*rho, 1000*rule, 'MATCH' if abs(rho-rule) < 1e-9 else 'DIFFERS', gate))
