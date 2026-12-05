"""Crown and shoot audit for the leaf target: per-order shoot length, crown footprint, crown volume, occupancy.

python3 scenes/branch1_audit.py   (sources scenes/tips.env first, like every build)

WHY THIS EXISTS: the leaf plate printed 460.8 m of shoot in one line and divided 614.4 m by 187 m2 in another, so the
sheet carried two different shoot lengths against one denominator. This prints every candidate explicitly.
"""
import sys, numpy as np
sys.path[:0]=['/tmp/studio-toolbox','/tmp/studio-toolbox/scenes','/tmp/studio-toolbox/core','/tmp/studio-toolbox/subjects','/tmp/studio-toolbox/engine']
import branch1_tree as T
N = T.NET
print('branches', len(N.branches), 'nodes', len(N.P))
# PER-ORDER LENGTH, COUNT, RADIUS. Kind is the engine's own order label; print what the branch carries too.
rows = {}
for b, br in enumerate(N.branches):
    Q = np.asarray(N.P[br['path']], float)
    L = float(np.linalg.norm(np.diff(Q, axis=0), axis=1).sum()) if len(Q) > 1 else 0.0
    k = N.kind[b]
    r = np.array([float(N.r[n]) for n in br['path']])
    d = rows.setdefault(k, dict(n=0, L=0.0, r=[], nodes=0, one=0))
    d['n'] += 1; d['L'] += L; d['r'].append(float(np.median(r))); d['nodes'] += len(Q)
    d['one'] += 1 if len(br['path']) < 2 else 0
tot = sum(d['L'] for d in rows.values())
print('%-10s %6s %9s %8s %9s %9s %6s' % ('kind', 'count', 'length m', 'share', 'med r m', 'mean len', 'one-node'))
for k, d in rows.items():
    print('%-10s %6d %9.1f %8.3f %9.4f %9.2f %6d' % (k, d['n'], d['L'], d['L']/tot, np.median(d['r']), d['L']/d['n'], d['one']))
print('TOTAL shoot length %.1f m' % tot)
# CROWN FOOTPRINT AND VOLUME, measured on a grid rather than assumed from a radius.
allp = np.vstack([np.asarray(N.P[br['path']], float) for br in N.branches])
crown_base = 10.40
up = allp[allp[:, 2] >= crown_base]
zmax = float(allp[:, 2].max())
cell = 0.25
ix = np.floor(up[:, 0] / cell).astype(int); iy = np.floor(up[:, 1] / cell).astype(int)
foot = len(set(zip(ix, iy))) * cell * cell
h = zmax - crown_base
print('crown base %.2f m, top %.2f m, height %.2f m' % (crown_base, zmax, h))
print('FOOTPRINT (0.25 m grid, occupied cells) %.1f m2   circle pi*r^2 with r=spread/2: %.1f m2' % (foot, np.pi*(15.45/2)**2))
print('VOLUME prism %.0f m3   ellipsoid %.0f m3' % (foot*h, (4/3)*np.pi*(np.sqrt(foot/np.pi))**2*(h/2)))
# OCCUPANCY in 3D, 0.5 m cells, and the largest empty gap inside the crown prism.
c2 = 0.5
gx = np.floor(up[:, 0]/c2).astype(int); gy = np.floor(up[:, 1]/c2).astype(int); gz = np.floor((up[:, 2]-crown_base)/c2).astype(int)
occ = set(zip(gx, gy, gz))
nx = np.floor((up[:,0].max()-up[:,0].min())/c2).astype(int)+1
ny = np.floor((up[:,1].max()-up[:,1].min())/c2).astype(int)+1
nz = np.floor(h/c2).astype(int)+1
grid = np.zeros((nx, ny, nz), bool)
for a, b_, c_ in occ:
    if 0 <= a < nx and 0 <= b_ < ny and 0 <= c_ < nz: grid[a, b_, c_] = True
print('OCCUPANCY 0.5 m cells: %d occupied of %d in the crown box = %.3f' % (grid.sum(), grid.size, grid.sum()/grid.size))
print('shoot length per crown footprint: total %.2f m/m2, planted (0.75) %.2f m/m2' % (tot/foot, 0.75*tot/foot))
print('shoot length per crown volume: total %.2f m/m3, planted %.2f m/m3' % (tot/(foot*h), 0.75*tot/(foot*h)))
# LAI AT 40 LEAVES PER METRE, the leaf layer untouched: leaves = 40 x planted twig+fine length + 3 per one-node spur.
_tf = rows.get('twig', dict(L=0.0, one=0))['L'] + rows.get('fine', dict(L=0.0, one=0))['L']
_spur = rows.get('twig', dict(one=0))['one'] + rows.get('fine', dict(one=0))['one']
_planted = 0.75 * _tf
_leaves = 40.0 * _planted + 3.0 * _spur
_area = _leaves * 0.002184
print('LEAF PROJECTION at 40/m: twig+fine %.1f m, planted %.1f m, %d leaves, %.0f m2 blade, LAI %.2f, %d triangles'
      % (_tf, _planted, int(_leaves), _area, _area / foot, int(8 * _leaves)))
