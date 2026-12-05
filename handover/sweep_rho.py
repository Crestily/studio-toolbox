"""Blend radius (rho) against crease population at one junction, with provenance.

rho is joint_k['head'] on the horse's head-neck. Everything else is fixed: collar 0.040, the same box, the same h.
Reported per rho: edges over 25 degrees in the band core/measure_horse_head.py uses, the fraction, fold-backs, and
CLOSEST APPROACH in metres and in cells - the last of these is what decides whether the number survives a cell
change, so it is printed beside every count, not after it.

    python3 -u handover/sweep_rho.py 0.090 0.0025 8      # rho, h, box
    box: 8 = the head box used by measure_horse_head.py (x 0.70-1.24), 9 = a tight box around the junction

Refuses to run on a dirty tree: a number from a dirty tree has no provenance.
"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
import prov1 as prov
from _notes import PHASE_NOTE
import skin1 as S
import skin_horse as HH
from scipy.spatial import cKDTree as KDT

BOX = {8: (np.array([0.70, -0.10, 1.30]), np.array([1.24, 0.10, 1.82])),
       9: (np.array([0.80, -0.09, 1.40]), np.array([1.05, 0.09, 1.80])),
       10: (np.array([0.90, 0.02, 1.47]), np.array([1.05, 0.10, 1.66]))}   # around the closest pair at (0.973, 0.085, 1.564)


def closest(V, F, vb):
    idx = np.where(vb)[0]
    Vb = V[idx]; t = KDT(Vb); pos = {v: i for i, v in enumerate(idx)}
    E = set()
    for f in F:
        for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
            if a in pos and b in pos: E.add((min(pos[a], pos[b]), max(pos[a], pos[b])))
    d, ii = t.query(Vb, k=16); best = 1e9; where = None
    for i in range(len(Vb)):
        for dij, j in zip(d[i], ii[i]):
            j = int(j)
            if j == i or (min(i, j), max(i, j)) in E: continue
            if dij < best: best = dij; where = 0.5 * (Vb[i] + Vb[j])
    return best, where


rho = float(sys.argv[1]); h = float(sys.argv[2]); box = int(sys.argv[3])
prov.assert_clean(None, 'handover/sweep_rho.py')
st = prov.stamp_fields()
snap = prov.snapshot()
lo, hi = BOX[box]
HH.COLLAR = 1.0; HH.JOINT_K['head'] = rho
net = S.Network(HH.bones(), h=h, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP, joint_k=HH.JOINT_K, cap_follow=True)
pose, _ = HH.plant(net); net.pose(pose); net.bounds = lambda pad=0.02: (lo, hi)
V, F = net.mesh()
ang, ca, mid = S.edge_dihedral(V, F)
m = (mid[:, 0] > 0.85) & (mid[:, 0] < 1.00) & (mid[:, 2] > 1.45) & (mid[:, 2] < 1.75)
c = ca[m]
vb = (V[:, 0] > 0.85) & (V[:, 0] < 1.00) & (V[:, 2] > 1.45) & (V[:, 2] < 1.75)
cb, where = closest(V, F, vb)
print('rho %.3f  h %.4f  box %d  verts %d  edges>25 %d of %d (%.2f%%)  folds %d  closest %.4f m = %.2f cells  %s'
      % (rho, h, box, len(V), int((c > 25).sum()), int(m.sum()), 100 * np.mean(c > 25),
         int((c > 150).sum()), cb, cb / h, prov.stamp(snap, ph=prov.phase(lo, h)) + '; ' + PHASE_NOTE), flush=True)
if where is not None:
    print('  closest pair midpoint %.4f %.4f %.4f' % tuple(where), flush=True)
    print('  NOTE closest approach here is a min distance between band VERTICES that do not share an edge: an UPPER BOUND on the surface separation, tightening as h falls. It says the true gap is at most this, never more.', flush=True)
sys.stdout.flush(); os._exit(0)
