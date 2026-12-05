"""A MEASUREMENT, NOT A MODULE: this file defines no names and must never be imported.

It was core/form1.py at 1acaf8c, where it replaced the form1 library (Mass, Key, modes_from_radius, radius, bump) with a
print script. Eight modules import form1 as a library, so that replacement broke all of them and nothing in the pin set
noticed for two and a half hours: the one test that would have failed on the import was outside the gate. The library is
back at core/form1.py; this script lives here. USAGE python3 scripts/form1_candidates.py
"""
"""THE THREE-CANDIDATE FORM COMPARISON, measured before the sheet. Jaw root 1.00 / 0.75 / 0.45, blending frozen at the
jaw joint's 60 mm, one cell size for every candidate (h=0.010) so the comparison is not a resolution comparison.

THE THREE MEASURES, each defined before the numbers, all on the RAW fields in the mid-plane y=0 (exact field values, no
mesh, no cell size, so they are comparable across candidates by construction):
  JAW PROJECTION   x_chin - x_muzzle, in mm. x_chin is the forward-most x at which the JAW's raw field is inside, over the
                   chin band z 1.36-1.52; x_muzzle is the forward-most x at which the HEAD's raw field is inside, over the
                   same band. Positive means the chin projects forward of the muzzle, negative means it is set back.
  CHIN SILHOUETTE  the radius of curvature of the jaw's lower silhouette at its forward-most point, in mm, from three
                   points on the boundary 6 mm apart: SMALL is a pointed chin, LARGE is a blunt one. Plus the chin's
                   vertical thickness: the z-range over which the jaw's boundary is within 10 mm of x_chin.
  CHEEK TRANSITION the lateral step at the crossing ring: the jaw's half-width minus the head's half-width at the
                   station where the jaw's root emerges (x 1.020, z 1.530), in mm; and, from the h=0.010 mesh, the count
                   of edges over 25 deg in the jaw-root box with the sharpest among them. Those two mesh numbers are
                   quoted from the runs already made at this cell size, not re-measured here.

PREDICTION, before the run: jaw projection grows monotonically with the root (a bigger root radius is a bigger jaw), the
chin radius of curvature grows with it too, and the cheek step grows while the crease count FALLS - so no candidate wins
all three, which is the point of a form comparison and the reason the choice is the user's.
USAGE  python3 core/form1.py
"""
import sys, os
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin1 as S, skin_horse as HH
XS = np.arange(0.940, 1.4601, 0.002); ZS = np.arange(1.340, 1.5401, 0.002)
G2 = np.array([(x, z) for x in XS for z in ZS])
print('BODY skin_horse h=0.010 jaw joint %.3f (frozen for all three) | mid-plane y=0, field values, 2 mm sampling' % HH.JOINT_K['jaw'])
print('\n  root | jaw proj mm | chin R mm | chin thick mm | jaw hw mm | head hw mm | cheek step mm | mesh >25 / sharpest')
# 0.90 added 09:09 5 Dec as a FOURTH point on the same axes, by main's instruction, so the series is read as four points
# of one quantity rather than a new quantity. PREDICTION, written before the run: jaw root width and cheek step are
# monotone and near-linear in the root, so 0.90 gives a root width near 60-61 mm and a cheek step near +6 mm, both
# BETWEEN the 0.75 and 1.00 values; the chin measures (projection -32.00, thickness 38.0, straight silhouette) stay
# identical to the other three, because the knob has never moved the chin. If any of that fails, the failure is the
# finding and is reported as one.
import os as _os
for root in ([float(x) for x in _os.environ['ROOTS'].split(',')] if 'ROOTS' in _os.environ
             else (1.00, 0.90, 0.75, 0.45)):
    os.environ['HJAW_ROOTR'] = '%.2f' % root
    import importlib; importlib.reload(HH)
    net = S.Network(HH.bones(), h=0.010, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP, joint_k=HH.JOINT_K, cap_follow=True)
    pose, soles = HH.plant(net); net.pose(pose)
    f = {b.name: g for b, g in zip(net.bones, net.fields)}
    hj = np.asarray(f['jaw'](np.c_[G2[:, 0], np.zeros(len(G2)), G2[:, 1]])).ravel() < 0
    hh = np.asarray(f['head'](np.c_[G2[:, 0], np.zeros(len(G2)), G2[:, 1]])).ravel() < 0
    xc = G2[hj, 0].max(); zc = G2[hj & (G2[:, 0] > xc - 0.002), 1].mean()
    xm = G2[hh, 0].max()
    # lower silhouette of the jaw: for each x, the lowest z where the jaw is inside
    bx, bz = [], []
    for x in np.arange(xc - 0.060, xc + 0.001, 0.004):
        col = hj & (np.abs(G2[:, 0] - x) < 0.0011)
        if col.any():
            bx.append(x); bz.append(G2[col, 1].min())
    bx = np.array(bx); bz = np.array(bz)
    k = int(np.argmax(bx)); i0 = max(0, k - 2); i2 = min(len(bx) - 1, k)
    if i2 - i0 >= 2:
        a, b, c = np.array([bx[i0], bz[i0]]), np.array([bx[k], bz[k]]), np.array([bx[i2], bz[i2]])
        A = np.linalg.norm(b - c); B = np.linalg.norm(a - c); C = np.linalg.norm(a - b)
        area = abs(np.cross(b - a, c - a)) / 2
        R = (A * B * C) / (4 * area) if area > 1e-12 else float('inf')
    else:
        R = float('nan')
    thick = bz.max() - bz.min()
    yw = np.arange(0, 0.1401, 0.002)
    jw = np.asarray(f['jaw'](np.c_[np.full(len(yw), 1.020), yw, np.full(len(yw), 1.530)])).ravel() < 0
    hw = np.asarray(f['head'](np.c_[np.full(len(yw), 1.020), yw, np.full(len(yw), 1.530)])).ravel() < 0
    jaw_hw = yw[jw].max() if jw.any() else 0.0
    head_hw = yw[hw].max() if hw.any() else 0.0
    # the mesh column is MEASURED here, not quoted from an earlier run: a hardcoded result inside a measurement script is a
    # number nobody re-checks. Same box and cell size as the ridge work (x 0.860-1.000, z 1.470-1.590, h=0.010).
    V, F = net.mesh(); _a, _ca, _mid = S.edge_dihedral(V, F)
    _ca = np.asarray(_ca); _P = np.asarray(_mid)
    _b = (_P[:, 0] > 0.860) & (_P[:, 0] < 1.000) & (_P[:, 2] > 1.470) & (_P[:, 2] < 1.590)
    _n = int((_ca[_b] > 25).sum()); _mx = float(_ca[_b].max()) if _b.any() else float('nan')
    print('  %.2f | %10.2f | %9.2f | %13.1f | %9.1f | %9.1f | %13.2f | %d / %.1f'
          % (root, 1000 * (xc - xm), 1000 * R, 1000 * thick, 1000 * jaw_hw, 1000 * head_hw, 1000 * (jaw_hw - head_hw),
             _n, _mx))
