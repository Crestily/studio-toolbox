"""Where the surface is SHARP, across the whole model, and at every joint the skeleton has.

Why this and not near-contact pairs: a slot narrower than one build cell is not represented in the mesh as two sheets.
The mesher merges them, and the merge is a CREASE - the surface turns sharply along the line where the two sheets became
one. So a sub-cell slot is invisible to any measure that looks for two facing surfaces (the mesh never has them) and
visible as a dihedral. That is the instrument for "does the render show a seam", because the render shows the mesh.

    python3 -u core/sweep_creases.py [h]
Reported: the dihedral distribution over every edge, the sharp edges clustered into sites with positions and sizes, and
the sharpest edge near the root of every child bone - so a leg leaving a barrel and a jaw leaving a head can be compared
on one number instead of an opinion.
"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'scenes')]
import prov1 as prov
import skin1 as S
import skin_horse as HH
from scipy.spatial import cKDTree as KDT

prov.assert_clean(None, 'core/sweep_creases.py')
st = prov.stamp_fields()
H = float(sys.argv[1]) if len(sys.argv) > 1 else 0.010
CFG = dict(h=H, cap_follow=True, cap=HH.HORSE_CAP, tip_search=__import__('core41').SWEEP_TIP_SEARCH,
           fillet=HH.FILLET, muscle=HH.MUSCLE, collar_d=HH.COLLAR_D, collar_w=HH.COLLAR_W,
           joint_k_head=HH.JOINT_K['head'], joint_k_jaw=HH.JOINT_K.get('jaw', 'derived'))
print('config ' + ' '.join('%s=%s' % kv for kv in sorted(CFG.items())), flush=True)

CACHE = '/tmp/seam_mesh_%s.npz' % ('%.4f' % H).replace('.', '')
if not os.path.exists(CACHE):
    print('no mesh cache at %s - run core/sweep_seams.py once to build it (58 s)' % CACHE)
    sys.stdout.flush(); os._exit(1)
z = np.load(CACHE); V, F = z['V'], z['F']
print('mesh %d verts %d faces at h=%.4f m  [the mesh the renderer receives]' % (len(V), len(F), H), flush=True)

ang, ca, mid = S.edge_dihedral(V, F)
n = len(ca)
print('dihedral over %d edges: median %.1f deg  p99 %.1f  max %.1f' % (n, np.median(ca), np.percentile(ca, 99), ca.max()), flush=True)
for t in (25, 45, 60, 90, 120, 150):
    print('  over %3d deg: %6d edges (%.2f%%)' % (t, int((ca > t).sum()), 100.0 * np.mean(ca > t)), flush=True)

# A hole is not a crease: a crease is a dihedral, a hole is a BOUNDARY - an edge with one face. The two dark dots in the
# render at the withers are nowhere near any sharp edge, so they are either holes or shading, and this decides which.
EA = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
EA = np.sort(EA, axis=1).astype(np.int64)
key = EA[:, 0] * (len(V) + 1) + EA[:, 1]
uk, cnt = np.unique(key, return_counts=True)
bnd = uk[cnt == 1]
print('boundary edges (one face only, so an open surface): %d of %d distinct edges' % (len(bnd), len(uk)), flush=True)
if len(bnd):
    a = (bnd // (len(V) + 1)).astype(int); b = (bnd % (len(V) + 1)).astype(int)
    BP = 0.5 * (V[a] + V[b])
    lab = -np.ones(len(BP), int); bt = KDT(BP)
    for i in range(len(BP)):
        if lab[i] >= 0: continue
        stack = [i]; lab[i] = i
        while stack:
            x = stack.pop()
            for y in bt.query_ball_point(BP[x], 2 * H):
                if lab[y] < 0:
                    lab[y] = x; stack.append(y)
    holes = np.unique(lab)
    print('hole sites (boundary edges linked at %.4f m): %d' % (2 * H, len(holes)), flush=True)
    for hh_ in sorted(holes, key=lambda q: -int((lab == q).sum()))[:8]:
        m = lab == hh_
        c = BP[m].mean(0)
        print('  (%.3f, %.3f, %.3f)  %3d boundary edges  extent %.3f m'
              % (c[0], c[1], c[2], int(m.sum()), np.ptp(BP[m], axis=0).max()), flush=True)

# A dark dot on a smooth, watertight surface is neither a hole (no boundary edges) nor a crease (no sharp edges). The
# remaining candidate is a face whose winding disagrees with the field, i.e. a normal pointing INTO the material: a
# shading artifact that looks like a defect and is not one. Test it against the field's own gradient, which is the only
# definition of outward that does not depend on the mesh.
net0 = S.Network(HH.bones(), h=H, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP, joint_k=HH.JOINT_K,
                 cap_follow=True)
pose0, _ = HH.plant(net0); net0.pose(pose0)
# cost: the field is a Python loop per point here, so 193k faces is minutes. Test a deterministic stride and SAY the
# stride, so the count is a sample of faces and not the whole mesh.
STRIDE = max(1, len(F) // 8000)
Fs = F[::STRIDE]
fc = V[Fs].mean(1)
fn = np.cross(V[Fs[:, 1]] - V[Fs[:, 0]], V[Fs[:, 2]] - V[Fs[:, 0]])
fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-30)
e = 2e-4
gr = np.stack([np.asarray(net0.field(fc + e * v), float) - np.asarray(net0.field(fc - e * v), float)
               for v in np.eye(3)], 1) / (2 * e)
gr /= np.maximum(np.linalg.norm(gr, axis=1, keepdims=True), 1e-30)
bad = np.einsum('ij,ij->i', fn, gr) < 0
print('faces whose winding points INTO the material (the field is the only definition of outward): %d of %d sampled '
      '(every %dth face of %d)' % (int(bad.sum()), len(Fs), STRIDE, len(F)), flush=True)
if bad.any():
    BP0 = fc[bad]
    lab = -np.ones(len(BP0), int); bt = KDT(BP0)
    for i in range(len(BP0)):
        if lab[i] >= 0: continue
        stack = [i]; lab[i] = i
        while stack:
            x = stack.pop()
            for y in bt.query_ball_point(BP0[x], 2 * H):
                if lab[y] < 0:
                    lab[y] = x; stack.append(y)
    fl = np.unique(lab)
    print('flipped-face sites (linked at %.4f m): %d' % (2 * H, len(fl)), flush=True)
    for q in sorted(fl, key=lambda z: -int((lab == z).sum()))[:8]:
        m = lab == q
        c = BP0[m].mean(0)
        print('  (%.3f, %.3f, %.3f)  %4d faces  extent %.3f m' % (c[0], c[1], c[2], int(m.sum()), np.ptp(BP0[m], axis=0).max()), flush=True)

# sites of sharp surface: single linkage at two cells, so one crease line is one site however many edges it has
sharp = ca > 45
P = mid[sharp]
if len(P):
    lab = -np.ones(len(P), int); tree = KDT(P)
    for s in range(len(P)):
        if lab[s] >= 0: continue
        stack = [s]; lab[s] = s
        while stack:
            a = stack.pop()
            for b in tree.query_ball_point(P[a], 2 * H):
                if lab[b] < 0: lab[b] = s; stack.append(b)
    sites = np.unique(lab)
    order = sorted(sites, key=lambda s: -int((lab == s).sum()))
    print('sharp sites (edges over 45 deg, linked at %.4f m): %d' % (2 * H, len(sites)), flush=True)
    for s in order[:10]:
        m = lab == s
        c = P[m].mean(0)
        print('  (%.3f, %.3f, %.3f)  %4d edges  max %.0f deg  extent %.3f m'
              % (c[0], c[1], c[2], int(m.sum()), ca[sharp][m].max(), np.ptp(P[m], axis=0).max()), flush=True)

# every child bone, on one number: the sharpest surface edge near where the child LEAVES the parent. The bone's root
# point is inside the material, so a ball around it usually contains no surface at all - what has to be measured is the
# surface along the child's own path, which is where its sheet emerges from the parent's.
# Every child bone, on one number, with no radius guessed: take the surface vertices whose NEAREST medial axis is that
# child's, and whose station along it is in the first quarter - that is the child's own sheet as it leaves the parent -
# then report the sharpest edge between two such vertices. A fixed ball around the path was wrong: the jaw's surface is
# 80 mm from its centreline, so a 15 mm ball found no surface at all.
net = S.Network(HH.bones(), h=H, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP, joint_k=HH.JOINT_K,
                cap_follow=True)
pose, _ = HH.plant(net); net.pose(pose)
paths = [np.asarray(q, float) for q in net.paths]
names = [b.name for b in HH.bones()]
dist = np.stack([KDT(q).query(V)[0] for q in paths], 1)
near_bone = np.argmin(dist, 1)
print('sharpest surface edge on each child bone own sheet near its root (nearest axis = that bone, first quarter):',
      flush=True)
# ca and mid are per UNIQUE edge, in the same sorted order as uk, so the per-edge test has to be built on uk and not on
# the three-edges-per-face array (370644 rows against 185322)
EA0 = (uk // (len(V) + 1)).astype(int); EB0 = (uk % (len(V) + 1)).astype(int)
for b in HH.bones():
    if not b.parent: continue
    k = names.index(b.name)
    q = paths[k]
    L = float(np.sum(np.linalg.norm(np.diff(q, axis=0), axis=1)))
    s_of = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    dq, iq = KDT(q).query(V)
    station = s_of[iq]
    onb = (near_bone == k) & (station < 0.25 * L)
    em = onb[EA0] & onb[EB0]
    if not em.any():
        print('  %-11s parent %-11s no edges on its own sheet in the first quarter' % (b.name, b.parent), flush=True)
        continue
    c = ca[em]
    j = int(np.argmax(c))
    print('  %-11s parent %-11s edges %5d  max %.0f deg at (%.3f, %.3f, %.3f)  p95 %.0f  over 25 deg %d'
          % (b.name, b.parent, int(em.sum()), c.max(), *mid[em][j], np.percentile(c, 95), int((c > 25).sum())), flush=True)

try:
    print(prov.stamp(prov.snapshot()), flush=True)
except Exception as e:
    print('(stamp unavailable: %s)' % e, flush=True)
sys.stdout.flush(); os._exit(0)
