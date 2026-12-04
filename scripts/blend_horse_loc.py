import sys, json; sys.path.insert(0, '/home/sandbox/studio-toolbox/scripts')
import numpy as np, blend_horse as BH, blend1 as BL
from scipy.spatial import cKDTree
cfg = json.loads(sys.argv[1]); h = cfg['h']
o, M = BH.run(**cfg)
V, F = M
# the junction curve: neck vs head bone fields of the NO-collar build (same as the run), built again cheaply
import skin1 as S2, skin_horse as H0
def hs(u):
    u = np.asarray(u, float); return (0.095 - 0.042 * u + 0.024 * H0._g(u, 0.32, 0.18), 0.068 - 0.028 * u + 0.014 * H0._g(u, 0.36, 0.20), 2.30)
if not cfg['collar']: H0.head_section = hs
net = S2.Network(H0.bones(), h=h, fillet=H0.FILLET, muscle=0, cap='round', joint_k={**H0.JOINT_K, 'head': 0.0}); pose, _ = H0.plant(net); net.pose(pose)
R, P = BL.curve_radii(net.fields[net.index['neck']], net.fields[net.index['head']], h)
q = np.array(o['q']); ang, mid = BL.edge_dihedrals(V, F)
w = np.linalg.norm(mid - q, axis=1) < 0.12
hit = w & (np.abs(ang) > 25)
d, _ = cKDTree(P).query(mid[hit])
bins = np.array([0, 0.5, 1, 2, 3, 5, 8, 12, 20]) * h
hist = np.histogram(d, bins)[0]
allw = cKDTree(P).query(mid[w])[0]; hall = np.histogram(allw, bins)[0]
E = BH.EARS; de = np.linalg.norm(mid[hit][:, None] - E[None], axis=2).min(1)
dq = np.linalg.norm(mid[hit] - q, axis=1)
extra = dict(dist_to_ear_root_pct_m=np.percentile(de, [0, 25, 50, 75, 100]).round(4).tolist(), dist_to_q_pct_m=np.percentile(dq, [0, 50, 100]).round(4).tolist(),
             n_within_0p05_of_ear=int((de < 0.05).sum()), mean_z_minus_qz=float((mid[hit][:, 2] - q[2]).mean()), mean_x_minus_qx=float((mid[hit][:, 0] - q[0]).mean()))
r = o.get('r')
print(json.dumps(dict(cfg=cfg, r=r, any=o['any'], concave=o['concave'], bins_cells=[0, .5, 1, 2, 3, 5, 8, 12, 20], crease_by_dist=hist.tolist(), edges_by_dist=hall.tolist(),
                      frac_in_1p5r=(float((d < 1.5 * r).mean()) if r else None), median_dist_m=float(np.median(d)), median_dist_cells=float(np.median(d) / h), mesh=o['mesh'], **extra)))
