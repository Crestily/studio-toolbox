"""The second-difference crease rule, measured against the histogram threshold.

An absolute threshold works only while the object separates its tessellation angles from its geometry angles. The rule that
survives a change in facet count is local: an edge is a crease when its dihedral angle stands out against the angles of the
edges AROUND it. This measures how many edges that flags, and whether it agrees with the 20 deg absolute rule on this mesh.
"""
import sys, numpy as np
from collections import defaultdict
sys.path[:0] = ['/downloads', '/downloads/core']
z = np.load('/downloads/exports/twr1_mesh_cut.npz')
V = np.asarray(z['stone_V'], float); F = np.asarray(z['stone_F'], np.int64)
tri = V[F]
fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
A = 0.5 * np.linalg.norm(fn, axis=1); fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); e.sort(1)
fi = np.tile(np.arange(len(F)), 3)
o = np.lexsort((fi, e[:, 1], e[:, 0])); e = e[o]; fi = fi[o]
same = (e[1:, 0] == e[:-1, 0]) & (e[1:, 1] == e[:-1, 1])
a = fi[:-1][same]; b = fi[1:][same]
ang = np.degrees(np.arccos(np.clip(np.einsum('ij,ij->i', fn[a], fn[b]), -1, 1)))
ue = e[:-1][same]                                  # the interior edge each angle belongs to
ve = defaultdict(list)
for i, (p, q) in enumerate(ue):
    ve[int(p)].append(i); ve[int(q)].append(i)
loc = np.empty(len(ang))
for i in range(len(ang)):
    p, q = ue[i]
    nb = set(ve[int(p)]) | set(ve[int(q)]); nb.discard(i)
    loc[i] = np.median(ang[list(nb)]) if nb else 0.0
flag = (ang > np.maximum(5.0, 6.0 * np.maximum(loc, 1e-6)))
print('[crease2] edges %d; local median of the edges around each one: median %.2f deg, p90 %.2f' % (len(ang), np.median(loc), np.percentile(loc, 90)))
print('[crease2] second-difference rule (angle > max(5 deg, 6x local median)): %d creases (%.2f %%)' % (flag.sum(), 100.0 * flag.mean()))
abs20 = ang > 20.0
print('[crease2] absolute 20 deg rule: %d creases' % abs20.sum())
print('[crease2] agreement: both %d, only 2-diff %d, only absolute %d' % ((flag & abs20).sum(), (flag & ~abs20).sum(), (~flag & abs20).sum()))
if (flag & ~abs20).sum():
    ex = np.where(flag & ~abs20)[0][:5]
    print('[crease2] edges the 2-difference rule catches and the absolute one misses (angle, local median):',
          [(round(float(ang[i]), 2), round(float(loc[i]), 2)) for i in ex])
