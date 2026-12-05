"""The junction census, for ANY scene: is a sharp surface junction a property of the junction, or a number fitted to one body?

Per child bone it reports the surface dihedral on the child's own sheet near its root (max and the RATE over 25 deg,
normalised by that junction's edge count), plus the two geometric quantities the rate might be tracking: the joint's
radius (the child's section half-width at its root) and the child's length. If the dihedral tracks joint radius over limb
length, a threshold on it is a law. If it does not, no sample size fixes it.

    python3 -u core/census1.py <scene module> [h]
Reported: the whole-mesh dihedral distribution, the boundary-edge count, the sharp sites, and the per-junction table.
"""
import os, sys, importlib, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'scenes')]
import prov1 as prov
import skin1 as S
from scipy.spatial import cKDTree as KDT

prov.assert_clean(None, 'core/census1.py')
st = prov.stamp_fields()
SCENE = sys.argv[1] if len(sys.argv) > 1 else 'skin_horse'
mod = importlib.import_module(SCENE)
H = float(sys.argv[2]) if len(sys.argv) > 2 else float(getattr(mod, 'H', 0.008))
FILLET = float(getattr(mod, 'FILLET', 0.75)); MUSCLE = float(getattr(mod, 'MUSCLE', 0.0))
GROOVE = float(getattr(mod, 'GROOVE', 0.0)); CAP = getattr(mod, 'CAP', 'round')
JK = getattr(mod, 'JOINT_K', None)
print('scene %s  config h=%s fillet=%s muscle=%s groove=%s cap=%s joint_k=%s  core41 tip_search=%s'
      % (SCENE, H, FILLET, MUSCLE, GROOVE, CAP, JK, __import__('core41').SWEEP_TIP_SEARCH), flush=True)

bones = mod.bones()
net = S.Network(bones, h=H, fillet=FILLET, muscle=MUSCLE, groove=GROOVE, cap=CAP, joint_k=JK)
plant = getattr(mod, 'plant', None)
if plant is not None:
    pose, _ = plant(net); net.pose(pose)

CACHE = '/tmp/census_%s_%s.npz' % (SCENE, ('%.4f' % H).replace('.', ''))
if os.path.exists(CACHE):
    z = np.load(CACHE); V, F = z['V'], z['F']
    print('mesh from %s' % CACHE, flush=True)
else:
    V, F = net.mesh(); np.savez(CACHE, V=V, F=F)
    print('mesh built and cached at %s' % CACHE, flush=True)
print('mesh %d verts %d faces at h=%.4f m' % (len(V), len(F), H), flush=True)

ang, ca, mid = S.edge_dihedral(V, F)
print('dihedral over %d edges: median %.1f  p99 %.1f  max %.1f' % (len(ca), np.median(ca), np.percentile(ca, 99), ca.max()), flush=True)
for t in (25, 45, 90, 150):
    print('  over %3d deg: %6d edges (%.2f%%)' % (t, int((ca > t).sum()), 100.0 * np.mean(ca > t)), flush=True)

EA = np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1).astype(np.int64)
key = EA[:, 0] * (len(V) + 1) + EA[:, 1]
uk, cnt = np.unique(key, return_counts=True)
print('boundary edges (one face only): %d of %d distinct edges' % (int((cnt == 1).sum()), len(uk)), flush=True)
EA0 = (uk // (len(V) + 1)).astype(int); EB0 = (uk % (len(V) + 1)).astype(int)

paths = [np.asarray(q, float) for q in net.paths]
names = [b.name for b in bones]
dist = np.stack([KDT(q).query(V)[0] for q in paths], 1)
near_bone = np.argmin(dist, 1)
print('per junction: max dihedral on the child own sheet in the first quarter, the RATE over 25 deg, and the geometry',
      flush=True)
print('  %-12s %-12s %6s %8s %8s %8s %8s' % ('child', 'parent', 'edges', 'max_deg', 'rate25', 'r_mm', 'L_mm'), flush=True)
print('  (r_mm is the child section half-width at its root, in millimetres; UNNAMED means the section did not return one)', flush=True)
rows = []
for b in bones:
    if not b.parent:
        continue
    k = names.index(b.name)
    q = paths[k]
    seg = np.linalg.norm(np.diff(q, axis=0), axis=1)
    L = float(seg.sum()); s_of = np.concatenate([[0.0], np.cumsum(seg)])
    dq, iq = KDT(q).query(V); station = s_of[iq]
    onb = (near_bone == k) & (station < 0.25 * L)
    em = onb[EA0] & onb[EB0]
    if not em.any():
        print('  %-12s %-12s  no edges on its own sheet in the first quarter' % (b.name, b.parent), flush=True)
        continue
    c = ca[em]
    # a section returns (half-width, half-height) and often a superellipse exponent as a third number - max() over the
    # whole tuple picks the EXPONENT and reports every bone as 2.2 m across, which is what this column did first
    try:
        arr = np.atleast_1d(np.asarray(b.section(0.0), float)).ravel()
        r = float(np.max(arr[:2])) if arr.size >= 2 else float(arr[0])
    except Exception:
        r = float('nan')
    rate = float((c > 25).sum()) / len(c)
    rows.append((b.name, b.parent, len(c), c.max(), rate, 1000 * r, 1000 * L))
    # a number must name its unit or it does not print: a section that returns a parameter instead of a half-width reads
    # 2.2 m across, and 2.2 m across is not a radius on any body in this repo, so the column refuses it
    rtxt = '%8.1f' % (1000 * r) if (r == r and 0.0 < r < 0.5) else '  UNNAMED'
    print('  %-12s %-12s %6d %8.0f %8.4f %s %8.1f'
          % (b.name, b.parent, len(c), c.max(), rate, rtxt, 1000 * L), flush=True)

print('does the rate track radius over length?  junction      r/L      rate25', flush=True)
for name, par, n, mx, rate, r, L in sorted(rows, key=lambda t: -t[4]):
    print('  %-12s %-12s  %.4f   %.4f' % (name, par, (r / L) if L else float('nan'), rate), flush=True)
try:
    print(prov.stamp(prov.snapshot()), flush=True)
except Exception as e:
    print('(stamp unavailable: %s)' % e, flush=True)
sys.stdout.flush(); os._exit(0)
