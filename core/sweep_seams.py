"""Every near-contact site in the whole model, at the mesh the renderer actually receives.

Why this exists: the gap tool searched two boxes near the jaw and reported the narrowest slab in each. That answers
"how narrow is the slot I already know about", not "how many slots are there". Two sites at two junctions made the count
UNKNOWN, and a count of found-sites is not a count of sites.

The instrument is the mesh, not the field, because the mesh is what the render shows. Two sheets closer than one build
cell cannot both be represented: the mesher collapses them along a line, and that line is the crease. So a seam site is a
pair of mesh vertices that do not share an edge and are closer than h. Sites are those pairs clustered.

Each site then goes through the refusal test: sample the field along the pair's own direction and ask whether the
positive run containing the midpoint CLOSES on both sides. If it does, the site is a slab with a measured width. If it
does not, the point is in open outside space seen across, there is no pocket there, and the site does not count.

    python3 -u core/sweep_seams.py [h]
Reported: the count of sites under one cell with their positions and widths in cells, and the count refused.
"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'scenes')]
import prov1 as prov
import skin1 as S
import skin_horse as HH
from scipy.spatial import cKDTree as KDT

prov.assert_clean(None, 'core/sweep_seams.py')
st = prov.stamp_fields()
H = float(sys.argv[1]) if len(sys.argv) > 1 else 0.010
CFG = dict(h=H, cap_follow=True, cap=HH.HORSE_CAP, tip_search=__import__('core41').SWEEP_TIP_SEARCH,
           fillet=HH.FILLET, muscle=HH.MUSCLE, collar_d=HH.COLLAR_D, collar_w=HH.COLLAR_W,
           joint_k_head=HH.JOINT_K['head'], joint_k_jaw=HH.JOINT_K.get('jaw', 'derived'))
print('config ' + ' '.join('%s=%s' % kv for kv in sorted(CFG.items())), flush=True)

net = S.Network(HH.bones(), h=H, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP, joint_k=HH.JOINT_K,
                cap_follow=True)
pose, _ = HH.plant(net); net.pose(pose)
Fld0 = net.field
CACHE = '/tmp/seam_mesh_%s.npz' % ('%.4f' % H).replace('.', '')
if os.path.exists(CACHE):
    z = np.load(CACHE); V, F = z['V'], z['F']
    print('mesh from %s (built once at h=%.4f by this same script; meshing 62k verts takes 58 s and does not fit one run)'
          % (CACHE, H), flush=True)
else:
    V, F = net.mesh()
    np.savez(CACHE, V=V, F=F)
    print('mesh built and cached at %s' % CACHE, flush=True)
N = len(V)
print('mesh %d verts %d faces at h=%.4f m  [the mesh the renderer receives, not the field]' % (N, len(F), H), flush=True)

# adjacency: the three edge columns of every face, packed so a pair can be looked up as one integer
E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
E = np.sort(E, axis=1)
key = np.unique(E[:, 0].astype(np.int64) * N + E[:, 1])

# every vertex against its 24 nearest, keeping pairs that do not share an edge
K = 24
d, ii = KDT(V).query(V, k=K)
i = np.repeat(np.arange(N), K); j = ii.ravel(); dd = d.ravel()
# A pair closer than a cell is not a seam on its own: on any curved surface two vertices two rings apart are a cell
# apart and share no edge. The separator is the NORMALS. Two points on one sheet face the same way; two points across a
# slot face each other. So the field's own gradient at each vertex decides, and a pair only counts if it is OPPOSED.
eps = 1e-4
G = np.stack([np.asarray(Fld0(V + eps * e), float) - np.asarray(Fld0(V - eps * e), float)
              for e in np.eye(3)], 1) / (2 * eps)
G /= np.maximum(np.linalg.norm(G, axis=1, keepdims=True), 1e-12)
dot = np.einsum('ij,ij->i', G[i], G[j])
print('normal agreement over all near pairs: median %.2f; opposed pairs (dot < -0.5): %d of %d'
      % (float(np.median(dot[dd < H])), int((dot[dd < H] < -0.5).sum()), int((dd < H).sum())), flush=True)
ok = (i != j) & (dd < H) & (dot < -0.5)
lo = np.minimum(i[ok], j[ok]).astype(np.int64); hi = np.maximum(i[ok], j[ok]).astype(np.int64)
adj = np.isin(lo * N + hi, key)
lo, hi, dd = lo[~adj], hi[~adj], dd[ok][~adj]
print('pairs closer than one cell (%.4f m) and not edge-adjacent: %d' % (H, len(lo)), flush=True)

if not len(lo):
    print('no site: every vertex pair in the mesh is either edge-adjacent or at least one cell apart')
    sys.stdout.flush(); os._exit(0)

# cluster the pairs into sites: single linkage at one cell, so one slot is one site however many vertex pairs it has
mid = 0.5 * (V[lo] + V[hi])
lab = -np.ones(len(mid), int)
tree = KDT(mid)
for s in range(len(mid)):
    if lab[s] >= 0:
        continue
    stack = [s]; lab[s] = s
    while stack:
        a = stack.pop()
        for b in tree.query_ball_point(mid[a], H):
            if lab[b] < 0:
                lab[b] = s; stack.append(b)
sites = np.unique(lab)
print('sites: %d  (single linkage at %.4f m, so one slot is one site however many vertex pairs it has)' % (len(sites), H), flush=True)

Fld = net.field


def refusal_test(p, u):
    """Width of the outside run through p along u, or None if that run does not close inside 2 cells."""
    ts = np.linspace(-2 * H, 2 * H, 1601)
    Q = p[None, :] + ts[:, None] * u[None, :]
    v = np.asarray(Fld(Q), float).reshape(-1)
    pos = v > 0
    k = int(np.argmin(np.abs(ts)))
    if not pos[k]:
        return None, 'midpoint is INSIDE the material: the two sheets are one surface folded, not a slot'
    a = k
    while a > 0 and pos[a - 1]: a -= 1
    b = k
    while b < len(ts) - 1 and pos[b + 1]: b += 1
    if a == 0 or b == len(ts) - 1:
        return None, 'outside run does not close inside 2 cells: open outside space seen across, not a pocket'
    ca = ts[a - 1] + (ts[a] - ts[a - 1]) * (v[a - 1] / (v[a - 1] - v[a]))
    cb = ts[b] + (ts[b + 1] - ts[b]) * (v[b] / (v[b] - v[b + 1]))
    return cb - ca, 'slab'


kept = refused = 0
rows = []
for s in sites:
    m = lab == s
    k = int(np.argmin(dd[m]))
    a, b = lo[m][k], hi[m][k]
    p = mid[m][k]
    u = V[b] - V[a]; u = u / max(np.linalg.norm(u), 1e-12)
    w, why = refusal_test(p, u)
    if w is None:
        refused += 1
        rows.append((float(dd[m].min()), p, None, why, int(m.sum())))
    else:
        kept += 1
        rows.append((float(dd[m].min()), p, w, why, int(m.sum())))

rows.sort(key=lambda r: r[0])
print('%d sites counted, %d refused' % (kept, refused), flush=True)
for dmin, p, w, why, npair in rows:
    if w is None:
        print('  (%.4f, %.4f, %.4f)  %.4f m = %.2f cells  REFUSED: %s  [%d pairs]'
              % (p[0], p[1], p[2], dmin, dmin / H, why, npair), flush=True)
    else:
        print('  (%.4f, %.4f, %.4f)  %.4f m = %.2f cells  slab width %.2f cells  [%d pairs]'
              % (p[0], p[1], p[2], dmin, dmin / H, w / H, npair), flush=True)
try:
    print(prov.stamp(prov.snapshot()), flush=True)
except Exception as e:
    print('(stamp unavailable: %s)' % e, flush=True)
sys.stdout.flush(); os._exit(0)
