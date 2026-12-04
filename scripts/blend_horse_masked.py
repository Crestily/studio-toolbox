import sys, json; sys.path.insert(0, '/home/sandbox/studio-toolbox/scripts')
import numpy as np, blend_horse as BH, blend1 as BL, skin1 as S2, skin_horse as H0
cfg = json.loads(sys.argv[1]); h = cfg['h']
tag = cfg.pop('tag', 'x'); o, M = BH.run(**cfg)
if M is None: print(json.dumps(o)); sys.exit()
V, F = M
np.savez('/tmp/horse_%s.npz' % tag, V=V, F=F)
def hs(u):
    u = np.asarray(u, float); return (0.095 - 0.042 * u + 0.024 * H0._g(u, 0.32, 0.18), 0.068 - 0.028 * u + 0.014 * H0._g(u, 0.36, 0.20), 2.30)
if not cfg['collar']: H0.head_section = hs
net = S2.Network(H0.bones(), h=h, fillet=H0.FILLET, muscle=0, cap='round', joint_k={**H0.JOINT_K, 'head': 0.0}); pose, _ = H0.plant(net); net.pose(pose)
R, P = BL.curve_radii(net.fields[net.index['neck']], net.fields[net.index['head']], h)
q = np.array(o['q'])
mp = BL.masked_pop(V, F, P, h, 25, window=lambda m: np.linalg.norm(m - q, axis=1) < 0.12)
print(json.dumps(dict(cfg=cfg, window_creases=mp['total_creases'], window_edges=mp['total_edges'], within3_creases=mp['creases_within_3_cells'], within3_edges=mp['edges_within_3_cells'],
  pop_share_within_3_cells=mp['edges_within_3_cells'] / mp['total_edges'], crease_share_within_3=mp['share_of_creases_within_3_cells'],
  outside3_creases=mp['total_creases'] - mp['creases_within_3_cells'], curve_pts=len(P), curve_min_radius=float(np.min(R[np.isfinite(R)])), mesh=o['mesh'])))
