"""The nest law on ten primaries, and the same ten blades through a plain union, one frame.

What the row needs, written here by hand because no engine places it:
  1. placement along the bone chain parameterised by the BONE's own length (root i at t_i = spacing/L_bone)
  2. spacing as a fraction of each BLADE's own width, not an absolute distance
  3. an overlap ORDER: blade 1 over blade 2, under nothing (a lift per rank), which a union cannot carry

nest1 measures the arrangement as given (solve=False, nothing moved) and its independent final check counts
exact surface crossings. bool1 unions the same ten solids. Both are printed, then rendered in one camera.

  python3 scenes/eagle_nest.py                 # measure + union, writes nothing
  python3 scenes/eagle_render.py scenes/eagle_nest.py 11 three4,top --w 900 --h 900 --ss 2 --tag nest
"""
import os
import sys
import time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), ROOT, HERE]
import nest1 as N           # noqa: E402
import inherit1 as INH      # noqa: E402
import bool1 as B           # noqa: E402

NB = int(os.environ.get('NB', '10'))          # blades in the row
L_B = 0.42              # blade length (a golden eagle primary is ~0.42 m)
W0 = 0.050              # own full width at the root
SPACE = float(os.environ.get('SPACE', '0.25'))  # root spacing as a FRACTION of the blade's own width
TH = 0.0012             # 1.2 mm thick vane
LIFT = float(os.environ.get('LIFT', '5.0'))     # each rank sits LIFT x TH above the one outside it: the overlap order
CURL = float(os.environ.get('CURL', '0.030'))   # lengthwise bow, m
CUP = float(os.environ.get('CUP', '0.10'))      # across-cup as a fraction of the blade's own width
CLEAR = 0.0002          # 0.2 mm face gap (nest1's clearance is in metres, absolute)
U_FREE = 0.15
NU, NV = int(os.environ.get('NU', '28')), int(os.environ.get('NV', '10'))
INHERIT = int(os.environ.get('INHERIT', '2'))   # 1: each blade rides on the one below (inherit1); 0: a lift per rank
GAP = float(os.environ.get('GAP', '0.0002'))

# the hand bone, from scenes/eagle.py: wrist -> hand tip
BONE_P0 = np.array([0.022, 0.430, 0.318])
BONE_P1 = np.array([-0.018, 0.530, 0.310])
LB = float(np.linalg.norm(BONE_P1 - BONE_P0))
BD = (BONE_P1 - BONE_P0) / LB
ZUP = np.array([0.0, 0.0, 1.0])
MB = np.cross(ZUP, BD)
MB /= np.linalg.norm(MB)            # in-plane, pointing back along the wing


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
    if INHERIT:                                      # no lift at all: the surface relation replaces it
        for r in rows:
            r['lift'] = 0.0
    grids = []
    for r in rows:
        P, U, V = blade_local(L_B, r['W'])
        W3 = (r['root'][None, None, :] + r['d'][None, None, :] * P[..., 1:2]
              + r['c'][None, None, :] * P[..., 0:1] + r['n'][None, None, :] * (P[..., 2:3] + r['lift']))
        grids.append((W3, U, V))
    if INHERIT == 2:
        # one carrier surface for the whole row: polar about the row's apex, parameterised by (radius, arc length),
        # so a constant-width vane is a rectangle on the carrier and the fan is a set of rectangles in it
        apex = BONE_P0 - BD * 0.20
        rho_max = float(np.linalg.norm(rows[0]['root'] + rows[0]['d'] * L_B - apex))
        half = 0.5 * W0 * 1.6
        S = half + float(np.sum([SPACE * 0.5 * (rows[k]['W'] + rows[k + 1]['W']) for k in range(NB - 1)])) + half
        nrho, ns = 64, 96
        rho0 = float(np.linalg.norm(rows[0]['root'] - apex))   # the row starts at the ROOT, not behind it
        rr = np.linspace(rho0 / rho_max, 1.0, nrho)             # and not at rho=0, where the polar grid folds
        ss = np.linspace(-S, S, ns)
        R, Sm = np.meshgrid(rr, ss, indexing='ij')
        ang0 = np.arctan2(rows[0]['d'][1], rows[0]['d'][0])
        rho = R * rho_max
        phi = ang0 + Sm / np.maximum(rho, 1e-4)
        Pc = np.stack([apex[0] + rho * np.cos(phi), apex[1] + rho * np.sin(phi), apex[2] + CURL * R ** 2], -1)
        car = dict(P=Pc, T=TH)
        rects = []
        for r in rows:
            s_i = float(np.dot(r['root'] - apex, np.array([-np.sin(ang0), np.cos(ang0), 0.0])))
            rects.append((0.0, 1.0, (s_i - 0.5 * r['W'] + S) / (2 * S), (s_i + 0.5 * r['W'] + S) / (2 * S)))
        gs, rep = INH.from_carrier(car, rects, gap=GAP, nu=NU, nv=NV)
        print('== inherit1.from_carrier: %d blades on one carrier, %d x %d grid, vane %.1f mm, gap %.2f mm'
              % (rep['n'], NU, NV, 1000 * TH, 1000 * GAP))
        print('   stack height %.1f mm = 9 x (%.1f mm + %.2f mm); the same row needed 54.0 mm with a lift per rank'
              % (1000 * rep['height'], 1000 * TH, 1000 * GAP))
        grids = [(gs[i]['P'], gs[i]['U'], gs[i]['V']) for i in range(NB)]
        for r, g in zip(rows, gs):
            r['lift'] = g['lift']
    elif INHERIT:
        sheets = [dict(P=g[0], T=TH, U=g[1], V=g[2]) for g in grids]
        order = list(range(len(grids) - 1, -1, -1))
        Ps, reps = INH.chain(sheets, gap=GAP, order=order, band=0.12)
        print('== inherit1: each blade placed on the offset surface of the one below, gap %.2f mm' % (1000 * GAP))
        for r in reps:
            print('   blade %d rides on blade %d: %d of %d points ridden, move p50 %.2f mm max %.2f mm, realised gap %.3f..%.3f mm'
                  % (r['above'], r['below'], r['n_ridden'], r['n_points'], 1000 * r['move_p50'], 1000 * r['move_max'],
                     1000 * r['gap_min'], 1000 * r['gap_max']))
        grids = [(Ps[i], grids[i][1], grids[i][2]) for i in range(len(grids))]
        zt = [float(g[0][..., 2].max()) for g in grids]
        print('   stack height %.1f mm' % (1000 * (max(zt) - min(zt))))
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


def main():
    rows, grids = build_row()
    print('== the law, as written in this scene (nothing general in the toolbox places a row along a chain)')
    print('   hand bone length %.4f m; %d blades; spacing = %.2f x the blades\' own width; lift = %.1f x %.1f mm' % (LB, NB, SPACE, LIFT, 1000 * TH))
    print('   i   root t (of bone)  root offset m   own width mm   gap to next mm   lift mm')
    for k, r in enumerate(rows):
        gap = (rows[k + 1]['s'] - r['s']) * LB * 1000 if k + 1 < len(rows) else float('nan')
        print('  %2d   %.4f            %.4f          %5.1f          %6.1f           %5.2f'
              % (r['i'], r['s'], r['s'] * LB, 1000 * r['W'], gap, 1000 * r['lift']))
    print('   row fills %.1f%% of the bone length; neighbouring blades overlap by %.0f%% of their width'
          % (100.0 * rows[-1]['s'], 100.0 * (1.0 - SPACE)))

    def make(i, p):
        P, U, V = grids[i]
        return dict(P=P, T=np.full(P.shape[:2], TH), U=U, V=V)

    M = [np.eye(4) for _ in range(NB)]
    t0 = time.time()
    SIDE = int(os.environ.get('SIDE', '-1' if INHERIT == 2 else '1'))
    ORD = os.environ.get('ORD', 'asc')          # 'asc': blade 1 first, so blade 1 is over blade 2 (side +1 = above)
    order = list(range(NB)) if ORD == 'asc' else list(range(NB - 1, -1, -1))
    r = N.nest(NB, make, M, order=order, side=SIDE, clearance=((0.9 * GAP) if INHERIT else CLEAR), u_free=U_FREE, solve=False)
    print('== nest1, measured arrangement, solve=False, nothing moved (%.1f s)' % (time.time() - t0))
    print(r.message())
    fin = r.final
    print('   final check: %d overlapping pairs, %d violating, %d crossing edges, worst %.5f m'
          % (fin['pairs'], fin['bad_pairs'], fin['crossing_edges'], fin['worst']))

    print('== the same ten blades through a plain union')
    meshes = []
    for i in range(NB):
        P, U, V = grids[i]
        Vv, F = solid(P, np.full(P.shape[:2], TH))
        meshes.append((Vv, F))
    t0 = time.time()
    Uv, Uf = B.union_many(meshes)
    chk = B.check((Uv, Uf))
    print('   union: %d in-shells -> %d verts %d faces, closed %s, volume %.8f m3 (%.1f s)'
          % (NB, len(Uv), len(Uf), chk.get('closed'), chk.get('volume', float('nan')), time.time() - t0))
    print('   the union is one surface: which blade is on top is not in it. nest1 reports the order as %d cleared / %d violations.'
          % (NB - fin['bad_pairs'], fin['bad_pairs']))

    # one mesh, both groups, one camera: the ordered stack where the bone is, the union beside it
    SHIFT = np.array([0.60, -0.30, 0.0])
    Vstack = np.vstack([m[0] for m in meshes])
    Fstack = np.vstack([m[1] + sum(len(mm[0]) for mm in meshes[:k]) for k, m in enumerate(meshes)])
    Funion = Uf + len(Vstack)
    # one mesh per blade, ordered FAR to NEAR from the camera: the rank order a stack is drawn in
    LAY = []
    for i in range(NB):
        P, U, V = grids[i]
        LAY.append(solid(P, np.full(P.shape[:2], TH)))
    LAY.sort(key=lambda m: -float(m[0][:, 1].mean()))
    globals()['LAYERS'] = LAY
    GROUP = os.environ.get('GROUP', 'both')
    if GROUP == 'stack':
        V, F = Vstack, Fstack
    elif GROUP == 'union':
        V, F = Uv, Uf          # same place as the stack: one camera, one scale, two treatments
    else:
        V = np.vstack([Vstack, Uv + SHIFT]); F = np.vstack([Fstack, Funion])
    print('== scene: stack %d verts, union %d verts, both in one frame; union shifted %s' % (len(Vstack), len(Uv), SHIFT))
    return V, F

# IMPORTING MUST NOT BUILD. This module used to end with `V, F = main()`, so every import of it built a ten-blade row
# (over 90 s) and published LAYERS into globals() as a side effect. eagle_wing reads EN.LAYERS, so the name existed only
# if something else had already run main(): a name that resolves by accident, with the accident load-bearing. The build
# now happens on the first access to V, F or LAYERS through the module __getattr__ below, so the name is still there for
# every caller and the import costs nothing.
def __getattr__(name):
    if name in ('V', 'F', 'LAYERS'):
        if 'V' not in globals():
            v, f = main()
            globals()['V'] = v
            globals()['F'] = f
        return globals()[name]
    raise AttributeError(name)


if __name__ == '__main__':
    V, F = main()
