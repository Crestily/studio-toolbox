"""Watertightness at a smaller jaw root: boundary edges, non-manifold edges, and signed volume.
The default body is watertight (0 boundary, 0 non-manifold, volume 0.284134001 m3) and the scene has no
boolean stage, so the union of two fields cannot open a hole by construction - but a root small enough to sit
ENTIRELY inside the head changes which surface is the body's, and that is worth a count rather than an argument.
Usage: HJAW_ROOTR=0.75 python3 core/wt1.py
"""
import sys, os, time
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH, skin1 as S

t = time.time()
net = S.Network(HH.bones(), h=float(os.environ.get('HH', '0.010')), fillet=HH.FILLET, muscle=HH.MUSCLE,
                cap=HH.HORSE_CAP, joint_k=HH.JOINT_K, cap_follow=True)
pose, soles = HH.plant(net); net.pose(pose)
V, F = net.mesh()
E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
key = np.sort(E, 1)
_, cnt = np.unique(key, axis=0, return_counts=True)
vol = np.einsum('ij,ij->i', V[F[:, 0]], np.cross(V[F[:, 1]], V[F[:, 2]])).sum() / 6.0
print('HJAW_ROOTR=%.2f  h=%.4f  mesh %d v / %d f in %.0f s' % (HH.JAW_ROOTR, net.h, len(V), len(F), time.time() - t))
print('  boundary edges (used once): %d   non-manifold edges (used >2): %d' % (int((cnt == 1).sum()), int((cnt > 2).sum())))
print('  signed volume %.9f m3   bbox z %.4f..%.4f' % (vol, V[:, 2].min(), V[:, 2].max()))
