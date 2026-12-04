import sys, json; sys.path.insert(0, '/home/sandbox/studio-toolbox/scripts')
import numpy as np, blend_horse as BH, blend1 as BL, skin1 as S2, skin_horse as H0
from collections import Counter
h = 0.008
o, M = BH.run(h, False, 'hard'); V, F = M
net = S2.Network(H0.bones(), h=h, fillet=H0.FILLET, muscle=0, cap='round', joint_k={**H0.JOINT_K, 'head': 0.0}); pose, _ = H0.plant(net); net.pose(pose)
q = np.array(o['q']); ang, mid = BL.edge_dihedrals(V, F)
hit = (np.linalg.norm(mid - q, axis=1) < 0.12) & (np.abs(ang) > 25); M_ = mid[hit]
names = [b.name for b in net.bones]; D = np.stack([np.linalg.norm(M_[:, None] - net.paths[i][None], axis=2).min(1) for i in range(len(names))], 1)
# nearest bone by distance to that bone's SURFACE: use the bone's own field value
Fv = np.stack([net.fields[i](M_) for i in range(len(names))], 1)
own = Fv.argmin(1)
print(json.dumps(dict(n=int(hit.sum()), nearest_surface_bone=Counter(names[i] for i in own), 
   by_bone_pos={names[i]: np.round(M_[own == i].mean(0), 3).tolist() for i in set(own)})))
# are they on a surface of exactly one bone (not at a joint)? second-smallest minus smallest field
s = np.sort(Fv, 1); gap = s[:, 1] - s[:, 0]
print('gap between nearest and second bone field (m): pct', np.percentile(gap, [0, 25, 50, 75, 100]).round(4).tolist())
