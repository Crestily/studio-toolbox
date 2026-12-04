"""Pinned regression for bool1 on an ordered stack of thin crossing shells (found by the eagle agent, scenes/eagle_nest.py).

Ten blades, each a 0.42 m shell with a 1.2 mm vane (curved: bow and cup), roots fanned along a bone, neighbours crossing
along the vane when the per-rank lift is 1.6 vane thicknesses (at 5.0 thicknesses nothing touches). The generator below is a
self-contained copy of the scene's (constants inlined) so this test does not move when the scene does.

History (all deterministic): chaining bool1.union on blades 0,1,2 returned a result with 1 non-manifold edge and 2 edges with
inconsistent winding at grids 28x10, 32x10 and 64x18 and said nothing; the next union then raised InputError. Cause: two
vertices of one intersection curve 4e-6 m apart not welded (weld tolerance 3e-6 x scene scale 0.5 = 1.5e-6), plus a
zero-thickness double-sided triangle pair. The faulty union also silently kept the defect (only LAST['defects'] said so).

Asserts, per union step: result closed and manifold (non-manifold edges, flipped edges and boundary edges are asserted
SEPARATELY and reported separately), and the volume identity V(A u B) = V(A) + V(B) - V(A n B) within 1e-4. Run: python3 core/test_bool1_stack.py
"""
import os, sys, time, warnings
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bool1 as B

L_B, W0, SPACE, TH, CURL, CUP = 0.42, 0.050, 0.25, 0.0012, 0.030, 0.10
NB = 10
BONE_P0 = np.array([0.022, 0.430, 0.318]); BONE_P1 = np.array([-0.018, 0.530, 0.310])
LB = float(np.linalg.norm(BONE_P1 - BONE_P0)); BD = (BONE_P1 - BONE_P0) / LB
ZUP = np.array([0.0, 0.0, 1.0]); MB = np.cross(ZUP, BD); MB /= np.linalg.norm(MB)
NU, NV, LIFT = 28, 10, 1.6


def blade_local(L, W, nu=None, nv=None):
    """Mid-surface of one blade in its own frame: length +y, width +x, face normal +z."""
    nu = NU if nu is None else nu
    nv = NV if nv is None else nv
    u = np.linspace(0.0, 1.0, nu)
    v = np.linspace(-1.0, 1.0, nv)
    U, V = np.meshgrid(u, v, indexing='ij')
    w = 0.5 * W * (0.55 + 0.45 * np.sin(np.pi * np.clip(0.08 + 0.88 * U, 0, 1)) ** 0.5)
    w = np.maximum(w, 0.03 * W)
    P = np.stack([V * w, L * U, CURL * U ** 2 + CUP * W * V ** 2], -1)
    return P, U, V



def law():
    """The row: (root, dir, cross, normal, own width, lift) for each blade, from the three rules above."""
    out = []
    step = 0.0
    for i in range(NB):
        t = i / max(NB - 1, 1)
        W = W0 * (1.0 - 0.35 * t)                       # the blade's own width, tapering along the row
        if i > 0:
            step += SPACE * 0.5 * (W + prev_W)          # spacing = a fraction of the two blades' own widths
        prev_W = W
        s = step / LB                                    # root position as a fraction of the BONE's own length
        ang = np.radians(8.0 + 62.0 * t)
        d = BD * np.cos(ang) + MB * np.sin(ang)
        d /= np.linalg.norm(d)
        n = ZUP.copy()
        c = np.cross(n, d)
        c /= np.linalg.norm(c)
        lift = LIFT * TH * (NB - 1 - i)                  # ORDER: blade 1 over blade 2, under nothing
        out.append(dict(i=i, s=s, root=BONE_P0 + BD * step, d=d, c=c, n=n, W=W, lift=lift))
    return out



def build_row():
    rows = law()
    grids = []
    for r in rows:
        P, U, V = blade_local(L_B, r['W'])
        W3 = (r['root'][None, None, :] + r['d'][None, None, :] * P[..., 1:2]
              + r['c'][None, None, :] * P[..., 0:1] + r['n'][None, None, :] * (P[..., 2:3] + r['lift']))
        grids.append((W3, U, V))
    return rows, grids



def solid(P, T):
    """Closed shell from a mid-surface grid and a thickness grid: two offset surfaces plus the four rim strips.
    Each face is built with an intended outward direction and flipped if its geometric normal disagrees, so the shell
    is consistently outward without relying on a winding argument that is easy to get wrong."""
    nu, nv = P.shape[:2]
    du = np.gradient(P, axis=0)
    dv = np.gradient(P, axis=1)
    Nn = np.cross(du, dv)
    Nn /= np.maximum(np.linalg.norm(Nn, axis=2, keepdims=True), 1e-12)
    top = P + 0.5 * T[..., None] * Nn
    bot = P - 0.5 * T[..., None] * Nn
    n = nu * nv
    Vv = np.vstack([top.reshape(-1, 3), bot.reshape(-1, 3)])
    idx = lambda i, j, k: k * n + i * nv + j
    faces, want = [], []

    def add(a, b, c, w):
        faces.append((a, b, c)); want.append(w)

    for i in range(nu - 1):
        for j in range(nv - 1):
            nrm = Nn[i, j]
            add(idx(i, j, 0), idx(i + 1, j, 0), idx(i + 1, j + 1, 0), nrm)
            add(idx(i, j, 0), idx(i + 1, j + 1, 0), idx(i, j + 1, 0), nrm)
            add(idx(i, j, 1), idx(i + 1, j + 1, 1), idx(i + 1, j, 1), -nrm)
            add(idx(i, j, 1), idx(i, j + 1, 1), idx(i + 1, j + 1, 1), -nrm)
    for j in range(nv - 1):                     # root (-du) and tip (+du) rims
        add(idx(0, j, 0), idx(0, j, 1), idx(0, j + 1, 1), -du[0, j])
        add(idx(0, j, 0), idx(0, j + 1, 1), idx(0, j + 1, 0), -du[0, j])
        add(idx(nu - 1, j, 0), idx(nu - 1, j + 1, 1), idx(nu - 1, j, 1), du[nu - 1, j])
        add(idx(nu - 1, j, 0), idx(nu - 1, j + 1, 0), idx(nu - 1, j + 1, 1), du[nu - 1, j])
    for i in range(nu - 1):                     # the two long edges (-dv, +dv)
        add(idx(i, 0, 0), idx(i, 0, 1), idx(i + 1, 0, 1), -dv[i, 0])
        add(idx(i, 0, 0), idx(i + 1, 0, 1), idx(i + 1, 0, 0), -dv[i, 0])
        add(idx(i, nv - 1, 0), idx(i + 1, nv - 1, 1), idx(i, nv - 1, 1), dv[i, nv - 1])
        add(idx(i, nv - 1, 0), idx(i + 1, nv - 1, 0), idx(i + 1, nv - 1, 1), dv[i, nv - 1])
    F = []
    for (a, b, c), w in zip(faces, want):
        g = np.cross(Vv[b] - Vv[a], Vv[c] - Vv[a])
        F.append((a, b, c) if float(g @ w) >= 0.0 else (a, c, b))
    return Vv, np.array(F, dtype=np.int64)




def run(nu, nv, lift, verify=True):
    global NU, NV, LIFT
    NU, NV, LIFT = nu, nv, lift
    rows, grids = build_row()
    meshes = [solid(P, np.full(P.shape[:2], TH)) for P, U, V in grids]
    sumv = sum(B.volume(m) for m in meshes)
    acc = meshes[0]; worst = 0.0; fails = []
    for i in range(1, len(meshes)):
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter('always')
            acc = B.union(acc, meshes[i], verify=verify)
        c = B.check(acc)
        rel = B.LAST.get('volume_residual_rel', 0.0) if verify else 0.0
        worst = max(worst, rel)
        if c['nonmanifold_edges']: fails.append('step %d: %d non-manifold edges' % (i, c['nonmanifold_edges']))
        if c['flipped_edges']: fails.append('step %d: %d edges with inconsistent winding' % (i, c['flipped_edges']))
        if c['boundary_edges']: fails.append('step %d: %d boundary edges' % (i, c['boundary_edges']))
        if rel > 1e-4: fails.append('step %d: volume identity residual %.2e' % (i, rel))
        fails += ['step %d warning: %s' % (i, str(x.message)[:120]) for x in w if 'not a valid solid' in str(x.message) or 'volume check' in str(x.message)]
    return dict(sum=sumv, union=B.volume(acc), worst_rel=worst, fails=fails, tris=len(acc[1]))


if __name__ == '__main__':
    bad = []
    for nu, nv, lift in ((28, 10, 5.0), (28, 10, 1.6), (32, 10, 1.6), (64, 18, 1.6)):
        t0 = time.time(); r = run(nu, nv, lift)
        print('grid %2dx%-2d lift %.1fx: union %.8e vs sum of blades %.8e (%.2f%% below: overlap counted once), worst volume-identity residual %.1e, %d tris, %.1f s%s'
              % (nu, nv, lift, r['union'], r['sum'], (1 - r['union'] / r['sum']) * 100, r['worst_rel'], r['tris'], time.time() - t0,
                 '' if not r['fails'] else '  FAIL ' + '; '.join(r['fails'][:3])))
        bad += r['fails']
        if lift == 5.0 and abs(r['union'] - r['sum']) > 1e-9 * r['sum']: bad.append('lift 5.0 (no contact) should equal the sum')
    print('FAIL' if bad else 'ALL OK')
    sys.exit(1 if bad else 0)
