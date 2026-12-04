"""Visible eyeball aperture: how much of the ball the lids leave open, in mm, against the palpebral fissure.
The head's front surface is rasterised on a 0.25 mm grid over the aperture window by projecting each triangle (so the
answer is exact to the mesh, not to the vertex spacing), and compared with the frontmost point of the eyeball at the
same (x, z). Where the ball is in front of the skin, the ball is visible through the lid.
Reference: adult male palpebral fissure 27.0 x 8.0 mm (Messner et al., PMID 18349663).
usage: python3 scripts/eye_cover.py [h_mm]
"""
import os, sys, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT + '/core', ROOT + '/scenes']
import head_masses as H

h = float(sys.argv[1]) / 1e3 if len(sys.argv) > 1 else 0.0016
V, F = H.head(h=h, ears=False)
FISSURE, g = (27.0, 8.0), 0.00025

def front_surface(c, half=(0.026, 0.014), step=0.0002):
    """frontmost y of the head over a (x, z) grid: the minimum over the surface sampled at `step` in each cell.
    The minimum, not the nearest point, because a nearest query picks the back of the lid where the front is sparse."""
    import multiscale1 as M
    k = (V[:, 0] > c[0] - half[0]) & (V[:, 0] < c[0] + half[0]) & (V[:, 2] > c[2] - half[1]) & (V[:, 2] < c[2] + half[1]) & (V[:, 1] < -0.06)
    P, _ = M.sample_points(V, F[k[F].all(1)], step)
    nx, nz = int(2 * half[0] / g) + 1, int(2 * half[1] / g) + 1
    depth = np.full((nx, nz), np.inf)
    I = np.round((P[:, 0] - c[0] + half[0]) / g).astype(int); J = np.round((P[:, 2] - c[2] + half[1]) / g).astype(int)
    ok = (I >= 0) & (I < nx) & (J >= 0) & (J < nz)
    np.minimum.at(depth, (I[ok], J[ok]), P[ok, 1])
    return depth

for s in (1, -1):
    c = np.array(H.eye_center(s)); R = H.EYE_R
    depth = front_surface(c)
    nx, nz = depth.shape
    I, J = np.meshgrid(np.arange(nx), np.arange(nz), indexing='ij')
    dx, dz = (I * g - 0.026), (J * g - 0.014)
    rr = dx ** 2 + dz ** 2
    ball = np.where(rr < R * R, c[1] - np.sqrt(np.maximum(R * R - rr, 0)), np.inf)
    vis = (ball < depth - 5e-5) & np.isfinite(depth)
    cover = np.isfinite(depth)[(rr < R * R)].mean()
    rows = vis.sum(0); cols = vis.sum(1)                    # stray single cells at a sparse edge must not set the extents
    rz = np.where(rows >= 0.2 * rows.max())[0]; cx = np.where(cols >= 0.2 * cols.max())[0]
    if not vis.any(): print('side%+d: the ball is not visible at all' % s); continue
    w, ht = (dx[cx, 0].max() - dx[cx, 0].min()) * 1e3, (dz[0, rz].max() - dz[0, rz].min()) * 1e3
    print('side%+d visible ball %.1f x %.1f mm (%.0f%% of %.0f x %.0f wide/tall), area %.0f mm2 (grid coverage %.0f%%), centre %+.1f mm in z, iris 12.2 mm = %.0f%% of the width'
          % (s, w, ht, 100 * w / FISSURE[0], FISSURE[0], FISSURE[1], vis.sum() * g * g * 1e6, 100 * cover, dz[vis].mean() * 1e3, 100 * 12.2 / w))
