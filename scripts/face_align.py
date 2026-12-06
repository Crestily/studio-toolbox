#!/usr/bin/env python3
"""scripts/face_align.py: the scan's pose, re-derived from the meshes instead of inherited.

WHY. scenes/face_vs_scan.py puts the scan upright with a literal 62 deg rotation ("measured by rotating until the face
stands level, then checked in a render"). That is a number carried in from an earlier lane. Every vertical distance on
this face is measured against it, and a pitch error of a few degrees moves the menton by about 0.6 mm per degree, so
the pose has to be measured rather than inherited.

HOW. Ours is the frame (it is our body). The scan is registered to it rigidly - rotation and translation, NO scale -
by point-to-point ICP against the region that has already been matched feature by feature: the mid-face (brow, nasion,
orbital rims, nose). The rotation that best fits that region IS the residual pitch, and it is printed rather than
assumed. The same registration is repeated on three regions, because a pose estimate is only as good as its region:
  MID-FACE   |x| < 50 mm, -45 < z < 45 mm, front only   (the region our features were matched on)
  CRANIUM    z > 50 mm                                  (the skull above the brow: no expression, no lips)
  WHOLE FACE y < -50 mm, z > -50 mm                     (everything above the chin)
If the three disagree, the disagreement is the uncertainty in the pose, and it is reported as such.

WHAT IS NOT CLAIMED. ICP finds the rotation that minimises the distance between two DIFFERENT heads, so it absorbs some
real shape difference as pose. That is why three regions are reported instead of one: the part of the rotation that all
three agree on is pose, and the part they disagree on is shape.
"""
import os, sys
import numpy as np
from scipy.spatial import cKDTree
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes'), os.path.join(ROOT, 'scripts')]
import head_masses as HM
import face_vs_scan as FVS
import face_profile as FP

MM = 1e3


def rigid(A, B):
    """The rotation and translation taking point set A onto B (Kabsch)."""
    ca, cb = A.mean(0), B.mean(0)
    H = (A - ca).T @ (B - cb)
    U, S, Vt = np.linalg.svd(H)
    d = np.sign(np.linalg.det(Vt.T @ U.T))
    D = np.diag([1, 1, d])
    R = Vt.T @ D @ U.T
    return R, cb - R @ ca


def icp(src, tgt_tree, tgt_pts, iters=30, trim=0.8):
    P = src.copy()
    R_all, t_all = np.eye(3), np.zeros(3)
    for _ in range(iters):
        d, i = tgt_tree.query(P)
        k = int(trim * len(P))
        keep = np.argsort(d)[:k]
        R, t = rigid(P[keep], tgt_pts[i[keep]])
        P = P @ R.T + t
        R_all = R @ R_all
        t_all = R @ t_all + t
    d, _ = tgt_tree.query(P)
    return R_all, t_all, P, float(np.median(d)), float(np.percentile(d, 90))


def euler(R):
    """pitch, roll, yaw in degrees about x, y, z (x right, y back, z up)."""
    sy = -R[2, 0]
    pitch = np.degrees(np.arcsin(np.clip(sy, -1, 1)))
    roll = np.degrees(np.arctan2(R[2, 1], R[2, 2]))
    yaw = np.degrees(np.arctan2(R[1, 0], R[0, 0]))
    return pitch, roll, yaw


REGIONS = {
    'MID-FACE': lambda V: (np.abs(V[:, 0]) < 0.050) & (V[:, 2] > -0.045) & (V[:, 2] < 0.045) & (V[:, 1] < -0.060),
    'CRANIUM': lambda V: (V[:, 2] > 0.050) & (V[:, 1] < 0.050),
    'WHOLE FACE': lambda V: (V[:, 1] < -0.050) & (V[:, 2] > -0.050),
}


def run(verbose=True):
    OV, OF = HM.head()
    SV, SF, SN = FVS.scan()
    out = {}
    for name, sel in REGIONS.items():
        s = SV[sel(SV)]
        t = OV[sel(OV)]
        if len(s) < 50 or len(t) < 50:
            continue
        tree = cKDTree(t)
        R, tr, P, med, p90 = icp(s, tree, t)
        p, r, y = euler(R)
        out[name] = (R, tr, med, p90, p, r, y)
        if verbose:
            print('%-11s n %4d -> %6d   residual median %5.2f mm p90 %5.2f   PITCH %+6.2f deg  roll %+5.2f  yaw %+5.2f'
                  % (name, len(s), len(t), med * MM, p90 * MM, p, r, y))
    return SV, SF, OV, OF, out


if __name__ == '__main__':
    print('== registration of the scan onto our head, rigid, no scale (ours is the frame)')
    SV, SF, OV, OF, out = run()
    ps = [v[4] for v in out.values()]
    print('   pitch across the three regions: %s   spread %.2f deg'
          % (' '.join('%+.2f' % p for p in ps), max(ps) - min(ps)))
    print('   a pitch of 1 deg moves the menton (z -80 mm, 60 mm below the pivot) by about %.2f mm'
          % (60 * np.sin(np.radians(1))))


def pitch_sweep(region='MID-FACE', lo=-15, hi=15, step=1.0):
    """The pitch that puts the scan's region closest to our surface, by direct search rather than by ICP.
    One degree of freedom, one objective (median distance from the scan's points to our mesh), so the answer cannot
    slide the way a six-degree-of-freedom fit can. The pivot is the region's centroid, which is where the features
    that were already matched sit."""
    OV, OF = HM.head()
    SV, SF, SN = FVS.scan()
    sel = REGIONS[region]
    s = SV[sel(SV)]
    tree = cKDTree(OV[sel(OV)])
    piv = s.mean(0)
    rows = []
    for p in np.arange(lo, hi + 1e-9, step):
        th = np.radians(p); c, sn = np.cos(th), np.sin(th)
        R = np.array([[1, 0, 0], [0, c, -sn], [0, sn, c]])
        d, _ = tree.query((s - piv) @ R.T + piv)
        rows.append((p, float(np.median(d)), float(np.percentile(d, 75))))
    best = min(rows, key=lambda r: r[1])
    print('\n== PITCH SWEEP on %s: median distance from the scan to our surface, per degree' % region)
    for p, m, q in rows:
        if abs(p) % 5 == 0 or abs(p - best[0]) < 1e-6:
            print('   pitch %+5.1f deg   median %5.2f mm   p75 %5.2f' % (p, m * MM, q * MM))
    near = [r for r in rows if abs(r[0] - best[0]) <= 2.0]
    print('   BEST %+5.1f deg at median %.2f mm; within 0.05 mm of the best: %s'
          % (best[0], best[1] * MM, ', '.join('%+.0f' % r[0] for r in near if r[1] - best[1] < 0.00005)))
    return best[0], rows


def profile_trend(zlo=-0.050, zhi=0.045):
    """THE PITCH SIGNATURE. A head pitched by delta against another shows up as a LINEAR trend in the difference of
    their midline profiles: dy/dz = tan(delta), across the whole face, because a rotation moves every station in y in
    proportion to its height. A shape difference, by contrast, is local: it appears where the two heads differ and
    nowhere else. So the slope of the profile difference over the region where both heads are the same kind of surface
    is a pose estimate that does not need a landmark, and its scatter says how much of the difference is shape."""
    OV, OF = HM.head()
    SV, SF, SN = FVS.scan()
    zo, yo = FP.midline_profile(OV, OF, 0.0005, 0.0010)
    zs, ys = FP.midline_profile(SV, SF, 0.0005, 0.0010)
    m = (zo > zlo) & (zo < zhi)
    d = yo[m] - np.array([FP.at(zs, ys, z) for z in zo[m]])
    A = np.stack([zo[m], np.ones(m.sum())], 1)
    coef, res, *_ = np.linalg.lstsq(A, d, rcond=None)
    fit = A @ coef
    print('\n== PITCH FROM THE PROFILE TREND, z %+.0f to %+.0f mm (where both heads are the same kind of surface)'
          % (zlo * MM, zhi * MM))
    print('   dy/dz = %+.4f mm/mm  ->  a pitch of %+.2f deg' % (coef[0], np.degrees(np.arctan(coef[0]))))
    print('   scatter about that line: rms %.2f mm, max %.2f mm over %d stations'
          % (np.sqrt(((d - fit) ** 2).mean()) * MM, np.abs(d - fit).max() * MM, m.sum()))
    for z in np.arange(-0.09, 0.051, 0.01):
        print('   z %+6.0f  ours - scan  %+6.2f mm' % (z * MM, (FP.at(zo, yo, z) - FP.at(zs, ys, z)) * MM))
    return coef[0]


def neck_verticality():
    """An independent check that does not use our head at all: in a standing pose the front of the neck is close to
    vertical. In the inherited 62 deg frame, how vertical is the scan's?"""
    SV, SF, SN = FVS.scan()
    z, y = FP.midline_profile(SV, SF, 0.0005, 0.0010)
    m = (z < -0.095) & (z > -0.130)
    A = np.stack([z[m], np.ones(m.sum())], 1)
    coef, *_ = np.linalg.lstsq(A, y[m], rcond=None)
    print('\n== THE SCAN NECK FRONT, z -130 to -95 mm: dy/dz = %+.4f mm/mm  ->  %.2f deg from vertical'
          % (coef[0], np.degrees(np.arctan(coef[0]))))
