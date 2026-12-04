"""The intersection curve of a junction, and the fillet radius against its minimum curvature radius.

A fillet can only be as large as the curvature radius of the curve it has to round. Where a thin child leaves a
thick parent at a near-straight angle, that curve is nearly a small circle whose radius is on the order of the
CHILD's radius, and a fillet of 0.75 x min(parent, child) is then three quarters of the radius it must wrap.

For each junction: walk phi around the child, solve along the child's surface for where the parent's field is zero,
and measure the curvature radius of that closed curve. Report rho / min curvature radius.

Run: python3 -u core/measure_junction_curve.py
"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'scenes')]
import skin1 as S
import skin_horse as HH

h = float(sys.argv[1]) if len(sys.argv) > 1 else 0.010
net = S.Network(HH.bones(), h=h, fillet=HH.FILLET, muscle=HH.MUSCLE, cap='round', joint_k=HH.JOINT_K)
pose, soles = HH.plant(net)
net.pose(pose)


def surf_pt(b, path, u, phi):
    T = S._tangent(b.ctrl, u)
    up = np.asarray(b.up, float)
    B = up - (up @ T) * T
    B = B / max(np.linalg.norm(B), 1e-12)
    N = np.cross(T, B)
    w, hh = S._sec(b.section, u)[:2]
    p = path[int(round(u * (len(path) - 1)))]
    return p + float(w) * np.cos(phi) * B + float(hh) * np.sin(phi) * N


def curve(child):
    ci = net.index[child]
    b, par = net.bones[ci], net.index[net.bones[ci].parent]
    path, fpar = net.paths[ci], net.fields[par]
    us = np.linspace(0.02, 0.95, 120)
    pts, miss = [], 0
    for phi in np.linspace(0, 2 * np.pi, 72, endpoint=False):
        vals = np.array([float(fpar(surf_pt(b, path, u, phi)[None, :])[0]) for u in us])
        k = np.nonzero(np.sign(vals[:-1]) != np.sign(vals[1:]))[0]
        if not len(k):
            miss += 1
            continue
        lo, hi, flo = us[k[0]], us[k[0] + 1], vals[k[0]]
        for _ in range(30):
            mid = 0.5 * (lo + hi)
            fm = float(fpar(surf_pt(b, path, mid, phi)[None, :])[0])
            if flo * fm <= 0:
                hi = mid
            else:
                lo, flo = mid, fm
        pts.append(surf_pt(b, path, 0.5 * (lo + hi), phi))
    return np.array(pts), miss


def curv_rad(P):
    if len(P) < 8:
        return np.nan
    a, b_, c = P[:-2], P[1:-1], P[2:]
    ab, cb = a - b_, c - b_
    A = 0.5 * np.linalg.norm(np.cross(ab, cb), axis=1)
    l = np.linalg.norm(ab, axis=1) * np.linalg.norm(cb, axis=1) * np.linalg.norm(a - c, axis=1)
    R = np.where(A > 1e-18, l / (4.0 * A), np.inf)
    return float(np.min(R))


print('junction      rho     min curve R   rho/minR   points  misses')
for child in ('head', 'earR', 'earL', 'jaw', 'foreArmR', 'hindFemurR', 'tail'):
    ci = net.index[child]
    rho = [j[2] for j in net.joints if j[1] == ci][0]
    P, miss = curve(child)
    R = curv_rad(P)
    print('%-12s %7.4f %12.4f %10.2f %7d %7d' % (child, rho, R, rho / R if R == R else float('nan'), len(P), miss))
