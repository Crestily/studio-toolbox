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
# A CONSTRAINT MEASURED AGAINST A CONSTANT CAN BE SATISFIED BY MOVING THE CONSTANT. The crown base used to be the
# literal 10.40 m, which was the trunk top of one build; the pass condition now binds on crown height, so that literal
# became a reference under a constraint. Two columns instead: the fixed z keeps every row in LOG_tree.md comparable,
# and the build's own branching start - the lowest node not on the axis branch class, where the first lateral leaves
# the trunk - is the true crown height and the one the verdict reads.
_CB_FIXED = 10.40
_cb_build = float(getattr(T, 'CROWN_START', _CB_FIXED))
_ax = [np.asarray(N.P[br['path']], float) for b, br in enumerate(N.branches) if N.kind[b] == 'axis']
_trunk_top = float(max(float(q[:, 2].max()) for q in _ax)) if _ax else _CB_FIXED
crown_base = _CB_FIXED          # the footprint denominator stays on the fixed z, because every logged row was
up = allp[allp[:, 2] >= crown_base]   # measured on it; the height column is printed against both references
zmax = float(allp[:, 2].max())
cell = 0.25
ix = np.floor(up[:, 0] / cell).astype(int); iy = np.floor(up[:, 1] / cell).astype(int)
foot = len(set(zip(ix, iy))) * cell * cell
h = zmax - crown_base
_h_build = zmax - _cb_build
_rad = np.hypot(up[:, 0], up[:, 1])
_r90 = float(np.percentile(_rad, 90)); _rmax = float(_rad.max()); _req = float(np.sqrt(foot / np.pi))
print('crown base: fixed z %.2f m (footprint and every logged row use this), build declares its first lateral at z %.2f m,'
      ' trunk top z %.2f m' % (_CB_FIXED, _cb_build, _trunk_top))
print('crown top %.2f m; height %.2f m above the fixed z, %.2f m above the build\'s own branching start'
      % (zmax, h, _h_build))
print('crown radius: equivalent sqrt(foot/pi) %.2f m, p90 %.2f m, max %.2f m; height/equiv-radius %.2f' % (_req, _r90, _rmax, h / max(1e-9, _req)))
print('FOOTPRINT (0.25 m grid, occupied cells) %.1f m2' % foot)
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
_lai = _area / foot
print('LEAF PROJECTION at 40/m: twig+fine %.1f m, planted %.1f m, %d leaves, %.0f m2 blade, LAI %.2f, %d triangles'
      % (_tf, _planted, int(_leaves), _area, _lai, int(8 * _leaves)))
# THE PASS CONDITION CARRIES THE CROWN HEIGHT AS A CONSTRAINT, NOT AS A COLUMN. LAI can be bought by shrinking the tree,
# so a row is only a pass when the height is in band AND the leaf area index is in band. The bands are declared here.
_H_BAND = (11.0, 13.0)
_LAI_BAND = (2.0, 4.0)
_DEN_BAND = (32.0, 64.0)
_fails = []
if not (_H_BAND[0] <= h <= _H_BAND[1]):
    _fails.append('crown height %.2f m outside %.1f-%.1f' % (h, _H_BAND[0], _H_BAND[1]))
if not (_LAI_BAND[0] <= _lai <= _LAI_BAND[1]):
    _fails.append('LAI %.2f outside %.1f-%.1f' % (_lai, _LAI_BAND[0], _LAI_BAND[1]))
if not (_DEN_BAND[0] <= tot / foot <= _DEN_BAND[1]):
    _fails.append('shoot %.2f m/m2 outside %.0f-%.0f' % (tot / foot, _DEN_BAND[0], _DEN_BAND[1]))
# TWO VERDICTS, ONE PER HEIGHT REFERENCE, BECAUSE THE BAND WAS DECLARED AGAINST ONE OF THEM. The 11-13 m band was set
# on the fixed z every logged row uses; the build's own branching start sits 6.2 m lower, so the same crown reads 6.2 m
# taller against it. Printing one number would let the reference choose the verdict.
_hb_fails = []
if not (_H_BAND[0] <= _h_build <= _H_BAND[1]):
    _hb_fails.append('crown height %.2f m outside %.1f-%.1f' % (_h_build, _H_BAND[0], _H_BAND[1]))
_hb_fails += [f for f in _fails if not f.startswith('crown height')]
_ratio = ('  (LAI/density ratio %.4f; it is NOT a constant: leaves are not exactly linear in shoot because the spur '
          'cluster and per-branch rounding break it, it varies row to row - 0.047 at the baseline, 0.063 at step 0.06 - '
          'so it is a diagnostic, not a conversion)' % (_lai / (tot / foot)))
print('VERDICT [base = fixed z %.2f m, the reference every logged row uses]: %s%s'
      % (_CB_FIXED, 'PASS - height, leaf area index and shoot density all in band' if not _fails else 'FAIL - ' + '; '.join(_fails), _ratio))
print('VERDICT [base = build\'s own branching start z %.2f m]: %s'
      % (_cb_build, 'PASS - height, leaf area index and shoot density all in band' if not _hb_fails else 'FAIL - ' + '; '.join(_hb_fails)))
