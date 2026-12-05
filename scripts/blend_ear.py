import sys, os, json; sys.path.insert(0, '../core'); sys.path.append('../scenes'); sys.path.insert(0, '.')
import numpy as np, blend1 as BL, skin1 as S, skin_horse as HH
from scipy.spatial import cKDTree
h = 0.004
net = S.Network(HH.bones(), h=h, fillet=HH.FILLET, muscle=HH.MUSCLE, cap='round', joint_k={**HH.JOINT_K, 'earR': 0.0, 'earL': 0.0})
pose, soles = HH.plant(net); net.pose(pose)
A, B = net.fields[net.index['head']], net.fields[net.index['earR']]
box_lo, box_hi = np.array([0.84, 0.0, 1.60]), np.array([1.02, 0.09, 1.84])
# restrict the fields to the ear box so the junction search is local
for f in (A, B):
    f.bmin = np.maximum(f.bmin, box_lo); f.bmax = np.minimum(f.bmax, box_hi)
print('tangency (fraction parallel, n pts):', BL.tangency(A, B, h))
fs = BL.feature_size(A, B, h); print('feature size', {k: (round(v, 5) if isinstance(v, float) else v) for k, v in fs.items()})
for r in (0.030, 0.0105):
    try:
        print('curve_check r', r, BL.curve_check(A, B, r, h))
    except BL.BlendRefused as e: print('curve_check r', r, 'REFUSED', e)
    try:
        V, F, info = BL.blend(A, B, r, h); print('blend r', r, 'OK', info['mesh'])
    except BL.BlendRefused as e: print('blend r', r, 'REFUSED:', e)
# closest approach on the shipped case, skinning agent's definition
d = np.load('../handover/horse_ear.npz'); V, F = d['V'], d['F']
band = (V[:, 2] > 1.68) & (V[:, 0] > 0.82); idx = np.nonzero(band)[0]
adj = {i: set() for i in idx}
for t in F:
    for a in t:
        if a in adj: adj[a].update(int(x) for x in t)
T = cKDTree(V[idx]); dd, nn = T.query(V[idx], k=12)
best = np.inf
for i, row in enumerate(nn):
    for j, dist in zip(row[1:], dd[i][1:]):
        if int(idx[j]) not in adj[int(idx[i])]: best = min(best, dist); break
print('closest approach (band verts not sharing an edge): %.5f m = %.2f cells at h %g; verts %d' % (best, best / h, h, len(V)))
