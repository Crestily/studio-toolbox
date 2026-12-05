"""The dihedral angles of the cut build's edges: a crease threshold is only defensible if the angles it has to separate
are actually separated. Facet joints on the wall are small angles; band edges are right angles; anything in between is
where a threshold choice changes the picture."""
import sys, numpy as np
sys.path[:0] = ['/downloads', '/downloads/core']
z = np.load('/downloads/exports/twr1_mesh_cut.npz')
V = np.asarray(z['stone_V'], float); F = np.asarray(z['stone_F'], np.int64)
tri = V[F]
fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
A = 0.5 * np.linalg.norm(fn, axis=1); fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
e.sort(1)
fi = np.tile(np.arange(len(F)), 3)
o = np.lexsort((fi, e[:, 1], e[:, 0])); e = e[o]; fi = fi[o]
same = (e[1:, 0] == e[:-1, 0]) & (e[1:, 1] == e[:-1, 1])
a = fi[:-1][same]; b = fi[1:][same]
ang = np.degrees(np.arccos(np.clip(np.einsum('ij,ij->i', fn[a], fn[b]), -1, 1)))
L = np.array([0.45, -0.55, 0.72]); L /= np.linalg.norm(L)
print('[crease] interior edges paired: %d of %d' % (len(ang), len(e)))
h = np.histogram(ang, bins=[0, 2, 5, 10, 15, 20, 25, 30, 40, 60, 80, 90.1])
for lo, cnt in zip(h[1][:-1], h[0]):
    print('   %5.0f-%5.0f deg: %8d' % (lo, h[1][list(h[1]).index(lo) + 1], cnt))
for thr in (20.0, 30.0, 45.0):
    m = ang > thr
    print('[crease] threshold %.0f deg: %d edges (%.2f %%) are creases; the rest are smooth' % (thr, m.sum(), 100.0 * m.mean()))
# the wall's own facet joints: faces whose centroid radius is on the outer surface and whose normal is horizontal
c = tri.mean(1); r = np.linalg.norm(c[:, :2], axis=1)
horiz = np.abs(fn[:, 2]) < 0.2
m = horiz[a] & horiz[b] & (ang < 40)
print('[crease] horizontal-normal edges under 40 deg: %d; median angle %.2f deg, p90 %.2f, max %.2f'
      % (m.sum(), np.median(ang[m]) if m.any() else -1, np.percentile(ang[m], 90) if m.any() else -1, ang[m].max() if m.any() else -1))
