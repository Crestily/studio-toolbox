"""Fold-back edges (dihedral > 150 deg) of the head masses, by region. usage: python3 scripts/foldcount.py"""
import os, sys, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT + '/core', ROOT + '/scenes']
import head_masses as H, skin1
V, F = H.head(); ang, sg, mid = skin1.edge_dihedral(V, F, 1e-12); fb = mid[ang > 150] * 1e3
reg = {'nose/philtrum': (np.abs(fb[:, 0]) < 20) & (fb[:, 1] < -85) & (fb[:, 2] < -25) & (fb[:, 2] > -50), 'ears': np.abs(fb[:, 0]) > 60, 'eyes': (fb[:, 2] > 5) & (fb[:, 1] < -60) & (fb[:, 2] < 35) & (np.abs(fb[:, 0]) > 15)}
print('verts', len(V), 'fold-back total', len(fb), {k: int(v.sum()) for k, v in reg.items()}, 'other', int((~np.any(list(reg.values()), 0)).sum()))
