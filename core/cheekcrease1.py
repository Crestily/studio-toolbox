"""The cheek's crease as a NUMBER at three jaw root settings, on the mesh, with the same edge-dihedral
instrument that scored the whole body's creases. The renders show a soft fold that looks deeper at 0.45;
a render that argues against a fix must be converted to a number before it is allowed to.
Neighbourhood: edges whose midpoint is within 60 mm of the cheek point (0.96, 0, 1.53), both sides.
PREDICTION: flat across the three settings within 3 degrees. The fillet's radius at the cheek is rho, which
falls 54.0 -> 42.4 -> 25.5 mm, so the fill gets SMALLER and the corner should get SHARPER, not flatter - if
it is flat, the shading difference in the render is the render.
Usage: HJAW_ROOTR=k python3 core/cheekcrease1.py
"""
import sys, os, time
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH, skin1 as S

t = time.time()
net = S.Network(HH.bones(), h=0.010, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                joint_k=HH.JOINT_K, cap_follow=True)
pose, soles = HH.plant(net); net.pose(pose)
V, F = net.mesh()
ang, sgn, mid = S.edge_dihedral(V, F)
c = np.array([0.960, 0.0, 1.530])
near = np.linalg.norm(mid - c, axis=1) < 0.060
a = ang[near]; s = sgn[near]
conc = a[s > 0]
print('HJAW_ROOTR=%.2f  mesh %d v / %d f  (%.0f s)' % (HH.JAW_ROOTR, len(V), len(F), time.time() - t))
print('  cheek neighbourhood: %d edges, %d concave' % (int(near.sum()), len(conc)))
print('  whole body: edges over 25 deg: %d   (this is the count the body sheet uses)' % int((ang > 25).sum()))
if len(conc):
    print('  cheek concave: max %.1f deg, p99 %.1f, p95 %.1f, median %.1f, edges over 25 deg: %d'
          % (conc.max(), np.percentile(conc, 99), np.percentile(conc, 95), np.median(conc), int((conc > 25).sum())))
