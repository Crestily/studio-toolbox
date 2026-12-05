"""Every face in the cut build whose three VERTEX normals span more than 20 degrees: a face that spans a sharp edge.
The renderer shades from area-weighted per-vertex normals, so a face spanning a 90 degree edge interpolates between two
planes and can cross the key light direction anywhere in its interior. The opening is only where the key light happened to
make it visible; this counts the defect over the whole build."""
import sys, numpy as np, collections
sys.path[:0] = ['/downloads', '/downloads/core']
z = np.load('/downloads/exports/twr1_mesh_cut.npz')
V = np.asarray(z['stone_V'], float); F = np.asarray(z['stone_F'], np.int64)
tri = V[F]
fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); A = 0.5 * np.linalg.norm(fn, axis=1)
fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
vn = np.zeros_like(V)
for k in range(3): np.add.at(vn, F[:, k], fn * A[:, None])
vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
nv = vn[F]                                        # (nface, 3, 3)
d = np.stack([np.einsum('ij,ij->i', nv[:, a], nv[:, b]) for a, b in ((0, 1), (1, 2), (2, 0))], 1)
spread = np.degrees(np.arccos(np.clip(d, -1, 1))).max(1)
for thr in (20.0, 40.0, 60.0, 80.0):
    m = spread > thr
    print('[sharp] faces with vertex-normal spread over %4.1f deg: %6d of %d (%.3f %%), area %.4f m2 of %.1f (%.4f %%)'
          % (thr, m.sum(), len(F), 100.0 * m.mean(), A[m].sum(), A.sum(), 100.0 * A[m].sum() / A.sum()))
m = spread > 20.0
print('[sharp] median edge of the flagged faces %.4f m (build median %.4f m)'
      % (np.median(np.linalg.norm(tri[m][:, 1] - tri[m][:, 0], axis=1)), np.median(np.linalg.norm(tri[:, 1] - tri[:, 0], axis=1))))
c = tri.mean(1)
print('[sharp] flagged faces by z decile:', collections.Counter((np.round(c[m, 2] / 10.0) * 10).astype(int)).most_common(8))
print('[sharp] flagged faces by azimuth sector (30 deg):',
      collections.Counter((np.round(np.degrees(np.arctan2(c[m, 1], c[m, 0])) / 30.0) * 30).astype(int)).most_common(6))
