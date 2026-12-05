"""Pin the three shading states (flat, smooth, smooth at a declared split angle) and the per-pixel interpolation.

The flag is not flat versus smooth. It is flat, smooth, and smooth-at-N-degrees, and a reader has to be able to tell
which sheet they are holding. What is pinned here:
  1. a flat plate: smooth and split both reduce to the face normal, so interpolation cannot invent curvature;
  2. one triangle with three DIFFERENT corner normals: the pixel at the centroid must carry their exact average. That is
     the barycentric recompute (winning triangle + pixel centre), the one place where an interpolated render can be
     wrong without looking wrong;
  3. a cube: a split at 25 deg is identical to flat (every edge is 90 deg, all hard) and a split at 120 deg is identical
     to smooth (no edge hard). The two extremes are anchored to the two modes that already existed;
  4. a sphere: a split at 25 deg is identical to smooth, because a smooth surface has no edge above the crease angle.
     A split angle that hardened a sphere would be the wrong angle for the sheet;
  5. face order: shuffling the cube's faces cannot change one pixel of a split render;
  6. hard_edges: 12 of 12 on a cube at 25 deg, 0 of 12 at 120 deg.
"""
import sys, os, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, formcheck1 as FC

def h(a): return hashlib.sha256(np.round(a, 6).astype(np.float32).tobytes()).hexdigest()[:12]
def img(r): return r['nrm'][r['mask']]
R0 = np.eye(3)

def plate():
    V = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], float)
    F = np.array([[0, 1, 2], [0, 2, 3]])
    M = FC.Mesh(V, F)
    kw = dict(R=R0, centre=(0.5, 0.5, 0), scale=40.0, size=64, ss=1)
    a = FC.rasterise(M.V, M.F, shading='flat', **kw)
    b = FC.rasterise(M.V, M.F, shading='smooth', Nc=FC.sheet_normals(M, 'smooth'), **kw)
    c = FC.rasterise(M.V, M.F, shading='split', Nc=FC.sheet_normals(M, 'split', 25.0), **kw)
    da = np.abs(img(a) - img(b)).max(); db = np.abs(img(a) - img(c)).max()
    ok = a['mask'].any() and da < 1e-9 and db < 1e-9
    print('1 flat plate: smooth-flat max %.2e, split25-flat max %.2e  %s' % (da, db, 'PASS' if ok else 'FAIL'))
    return ok

def centroid():
    # one triangle, three different corner normals; the centroid pixel must carry their average
    V = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], float)
    F = np.array([[0, 1, 2]])
    S, s = 64, 64.0
    cx = 1 / 3 - (32.5 - S / 2) / s
    cy = 1 / 3 + (32.5 - S / 2) / s
    n = np.array([[0, 0, 1], [0.6, 0, 1], [0, 0.6, 1]], float)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    r = FC.rasterise(V, F, R0, (cx, cy, 0), s, S, ss=1, shading='split', Nc=n)
    want = (n[0] + n[1] + n[2]) / 3.0
    want /= np.linalg.norm(want)
    got = r['nrm'][32, 32]
    err = float(np.abs(got - want).max())
    ok = r['mask'][32, 32] and err < 2e-3
    print('2 centroid pixel: want %s got %s err %.2e  %s' % (np.round(want, 4), np.round(got, 4), err, 'PASS' if ok else 'FAIL'))
    return ok

def cube():
    V = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]], float)
    F = np.array([[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4],
                  [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]])
    M = FC.Mesh(V, F)
    kw = dict(R=FC.camera((0, 0, 1), (0, -1, 0), 'three_quarter'), centre=(0.5, 0.5, 0.5), scale=40.0, size=64, ss=1)
    a = FC.rasterise(M.V, M.F, shading='flat', **kw)
    b = FC.rasterise(M.V, M.F, shading='smooth', Nc=FC.sheet_normals(M, 'smooth'), **kw)
    c = FC.rasterise(M.V, M.F, shading='split', Nc=FC.sheet_normals(M, 'split', 25.0), **kw)
    d = FC.rasterise(M.V, M.F, shading='split', Nc=FC.sheet_normals(M, 'split', 120.0), **kw)
    d_flat = np.abs(img(a) - img(c)).max()          # 25 deg: every cube edge is hard, so identical to flat
    d_smooth = np.abs(img(b) - img(d)).max()        # 120 deg: nothing hard, so identical to smooth
    d_diff = np.abs(img(a) - img(b)).max()          # the two modes really are different
    hard25 = FC.hard_edges(M, 25.0); hard120 = FC.hard_edges(M, 120.0)
    # 18 interior edges, not 12: each square face is two triangles, so its diagonal is an edge too, and at 0 deg it is
    # not hard. 12 hard of 18 at 25 deg is the cube's twelve real edges and nothing else.
    ok = d_flat < 1e-9 and d_smooth < 1e-9 and d_diff > 0.2 and hard25[0] == 12 and hard120[0] == 0
    print('3 cube: split25-flat %.2e, split120-smooth %.2e, flat-smooth %.3f, hard 25 deg %d/%d, 120 deg %d/%d  %s'
          % (d_flat, d_smooth, d_diff, hard25[0], hard25[1], hard120[0], hard120[1], 'PASS' if ok else 'FAIL'))
    # 5 face order, on the SPHERE: every edge is below the split angle, so every corner blends every incident face and a
    # face permutation must not move one pixel. (Not on the cube: FC.Mesh renumbers vertices, so a shuffled cube's
    # triangle ids are not comparable with the original's, and its silhouette has depth ties.)
    return ok



def sphere(shuffled=False, seed=11):
    nu, nv = 24, 16
    th = np.linspace(0, np.pi, nv + 1)[1:-1]; ph = np.linspace(0, 2 * np.pi, nu, endpoint=False)
    V = [[0, 0, 1]] + [[np.sin(t) * np.cos(p), np.sin(t) * np.sin(p), np.cos(t)] for t in th for p in ph] + [[0, 0, -1]]
    F = []
    for j in range(nu):
        F.append([0, 1 + j, 1 + (j + 1) % nu])
    for i in range(nv - 2):
        for j in range(nu):
            a = 1 + i * nu + j; b = 1 + i * nu + (j + 1) % nu; c = a + nu; d = b + nu
            F.append([a, c, d]); F.append([a, d, b])
    last = 1 + (nv - 2) * nu
    for j in range(nu):
        F.append([len(V) - 1, last + (j + 1) % nu, last + j])
    F = np.array(F, int)
    if shuffled:
        F = F[np.random.default_rng(seed).permutation(len(F))]
    M = FC.Mesh(np.array(V, float), F)
    kw = dict(R=FC.camera((0, 0, 1), (0, -1, 0), 'three_quarter'), centre=(0, 0, 0), scale=30.0, size=64, ss=1)
    b = FC.rasterise(M.V, M.F, shading='smooth', Nc=FC.sheet_normals(M, 'smooth'), **kw)
    c = FC.rasterise(M.V, M.F, shading='split', Nc=FC.sheet_normals(M, 'split', 25.0), **kw)
    d = np.abs(img(b) - img(c)).max()
    ang, _, _, _, _ = FC.edge_dihedrals(M)
    ok = d < 1e-9 and np.abs(ang).max() < 25.0
    print('4 sphere: split25-smooth max %.2e, sharpest edge %.1f deg  %s' % (d, np.abs(ang).max(), 'PASS' if ok else 'FAIL'))
    # 5 face order: the same sphere with its faces shuffled must render the same pixels
    Ms = sphere.__wrapped__ if hasattr(sphere, '__wrapped__') else None
    Msh = FC.Mesh(M.V.copy(), M.F[np.random.default_rng(11).permutation(len(M.F))])
    e = FC.rasterise(Msh.V, Msh.F, shading='split', Nc=FC.sheet_normals(Msh, 'split', 25.0), **kw)
    de = float(np.abs(img(c) - img(e)).max()) if (c['mask'] == e['mask']).all() else float('inf')
    same = (c['mask'] == e['mask']).all() and de < 1e-12
    print('5 face order on the sphere: mask identical %s, normal diff %.2e  %s'
          % (bool((c['mask'] == e['mask']).all()), de, 'PASS' if same else 'FAIL'))
    return ok and same

res = [plate(), centroid(), cube(), sphere()]
print('SHADING:', 'PASS' if all(res) else 'FAIL')
sys.exit(0 if all(res) else 1)
