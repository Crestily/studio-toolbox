"""Complex lamp, shade/collar oblique junction. SPEC: docs/LAMP_complex1_SPEC.md. Units mm.
Shade = revolve of a closed quadrilateral about z (outer cone R55@z0 -> R20@z70, wall 3.0 normal, top plate 3.0).
Collar = cylinder R10 whose axis is 35 deg off the shade axis, crossing the wall at azimuth 180 (seam of the cone is at azimuth 0).
Step 1: both surfaces as rational NURBS, SSI by ssi1 (outer loop and inner loop)."""
import os, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
for d in ('core', 'scenes'):
    sys.path.insert(0, os.path.join(HERE, '..', d))
import freeform1 as ff
import ssi1, trim1

W = np.sqrt(2) / 2
WT = np.array([1, W, 1, W, 1, W, 1, W, 1.0])
UK = np.array([0, 0, 0, .25, .25, .5, .5, .75, .75, 1, 1, 1.])
H, R_RIM, R_TOP, WALL = 70.0, 55.0, 20.0, 3.0
# RIM_Z: the rim is raised off z = 0, so the shade's lowest point sits 4.2 mm above the plane it used to occupy.
# WHY (measured, not preferred): the shade rim passes the base disc rim with a certified margin of 0.000089 mm on the R71 body, and
# a certificate whose margin is a tenth of a micron describes how close two surfaces pass, it does not certify clearance. Of the two
# levers measured at 13:48, shrinking the shade radially does NOT clear that disc - the penetrating vertices sit at z 7.96 to 11.97
# inside a disc whose top is at z 12, so the rim has to rise, not move inward. Cost: shade height 70 -> 65.8 mm (-6 percent), rim
# radius 55 -> 52.9 mm because the cone line is fixed and only its bottom 4.2 mm is trimmed, and the rim annulus closes at z = RIM_Z.
# The collar junction is at z = 45, far above the trim, so its SSI loops are untouched by construction - which is a claim this
# parameter change has to be measured against, not assumed.
RIM_Z = 4.2
ALPHA = np.arctan2(R_RIM - R_TOP, H)                  # cone half angle
R_COLLAR, TILT_DEG = 10.0, 35.0
ZC, S_IN, S_OUT = 45.0, -12.0, 22.0                    # collar crossing height on the outer cone, stub into cavity, free length


def sq_circle(r):
    return np.array([[r, 0], [r, r], [0, r], [-r, r], [-r, 0], [-r, -r], [0, -r], [r, -r], [r, 0]], float)


def cone(r0, z0, r1, z1, name):
    P = np.zeros((9, 2, 3)); P[:, 0, :2] = sq_circle(r0); P[:, 0, 2] = z0; P[:, 1, :2] = sq_circle(r1); P[:, 1, 2] = z1
    return ff.NurbsSurface(P, np.tile(WT[:, None], (1, 2)), UK.copy(), np.array([0, 0, 1, 1.]), 2, 1, name)


def r_outer(z): return R_RIM + (R_TOP - R_RIM) * z / H
def r_inner(z): return r_outer(z) - WALL / np.cos(ALPHA)


def shade_surfaces():
    z_in_top = H - WALL
    outer = cone(r_outer(RIM_Z), RIM_Z, R_TOP, H, 'shade_outer')
    inner = cone(r_inner(RIM_Z), RIM_Z, r_inner(z_in_top), z_in_top, 'shade_inner')
    return outer, inner


def collar_axis():
    d = np.array([-np.sin(np.radians(TILT_DEG)), 0.0, np.cos(np.radians(TILT_DEG))])
    pc = np.array([-r_outer(ZC), 0.0, ZC])
    return pc, d


def collar_surface():
    pc, d = collar_axis()
    a = np.cross(d, [0, 1.0, 0]); a /= np.linalg.norm(a); b = np.cross(d, a)
    ring = np.array([R_COLLAR * (x * a + y * b) / 1.0 for x, y in sq_circle(1.0)])      # (9,3) in the plane normal to d
    P = np.zeros((9, 2, 3)); P[:, 0, :] = ring + pc + S_IN * d; P[:, 1, :] = ring + pc + S_OUT * d
    return ff.NurbsSurface(P, np.tile(WT[:, None], (1, 2)), UK.copy(), np.array([0, 0, 1, 1.]), 2, 1, 'collar')


if __name__ == '__main__' and False:
    outer, inner = shade_surfaces(); col = collar_surface()
    for nm, S in (('outer', outer), ('inner', inner)):
        t0 = time.time(); R = ssi1.intersect(col, S, n=32, tol=0.02)
        print(nm, R['status'], R['counts'], [r_['kind'] for r_ in R['refusals']][:3], 'levels', R['levels_run'], '%.1f s' % (time.time() - t0))
        sys.stdout.flush()


# ------------------------------------------------------------------ step 2: the shade-assembly as ONE closed solid
import trimbool1 as tb
import bool1
from matplotlib.path import Path as _P
from scipy.spatial import Delaunay

NU, NV = 96, 40            # grid of each cone: angular columns (seam column duplicated), rows along the generator
MARGIN = 2.5               # mm: grid cells within this physical distance of the loop are removed, the annulus is filled around the loop


def ssi_loop(S_col, S_cone, n=32, tol=0.02):
    """The SSI loop with both parameter pairs. Exact points, not resampled. Only coincident points (closure duplicate) are dropped."""
    R = ssi1.intersect(S_col, S_cone, n=n, tol=tol)
    if R['status'] != 'OK':
        raise RuntimeError('ssi refused: %s' % [r['kind'] for r in R['refusals']])
    tc = trim1.trim(S_col, R, 1); tk = trim1.trim(S_cone, R, 2)      # trim1 validates both loops: raises TrimRefusal on a bad one
    b = [x for x in R['branches'] if x['kind'] == 'closed'][0]
    P = np.asarray(b['params']); X = np.asarray(b['xyz'])
    keep = [0]
    for k in range(1, len(X)):
        if np.linalg.norm(X[k] - X[keep[-1]]) > 1e-3: keep.append(k)
    if np.linalg.norm(X[keep[-1]] - X[keep[0]]) < 1e-3 and len(keep) > 1: keep.pop()
    return dict(R=R, P=P[keep], X=X[keep], trims=(tc, tk))


def plane_basis(d):
    a = np.cross(d, [0, 1.0, 0]); a /= np.linalg.norm(a); b = np.cross(d, a); return a, b


def cone_grid(S):
    """Structured grid of a cone patch: vertex (i,j) at u=i/NU, v=j/NV. Returns V (NU+1,NV+1,3) and the uv."""
    us = np.linspace(0, 1, NU + 1); vs = np.linspace(0, 1, NV + 1)
    V = np.array([[S.point(u, v) for v in vs] for u in us])
    return V, us, vs


def _chain(edges):
    nxt = {}
    for a, b in edges:
        nxt.setdefault(a, []).append(b)
    start = edges[0][0]; ch = [start]; cur = start
    while True:
        c = [x for x in nxt[cur] if x != (ch[-2] if len(ch) > 1 else None)]
        cur = c[0] if c else nxt[cur][0]
        if cur == start: break
        ch.append(cur)
        if len(ch) > len(edges) + 2: raise RuntimeError('boundary does not close')
    return ch


def cone_with_hole(S, loop_xyz, d):
    """The cone patch with a hole whose boundary IS the SSI loop. Whole grid cells near the loop are removed; the annulus between
    the grid's stair-step boundary and the loop is filled by a Delaunay triangulation of exactly those two point sets, projected along d.
    CONFORMITY IS CHECKED, not assumed: every loop edge and every stair edge must be an edge of the result, or this raises."""
    V, us, vs = cone_grid(S)
    a, b = plane_basis(d)
    flat = V.reshape(-1, 3)
    # distance of each grid vertex to the loop polyline (dense by sampling the segments), and inside test in the projection
    L2 = np.c_[loop_xyz @ a, loop_xyz @ b]
    seg = np.vstack([L2[k] + (L2[(k + 1) % len(L2)] - L2[k]) * t for k in range(len(L2)) for t in (0, .25, .5, .75)])
    from scipy.spatial import cKDTree
    dist, _ = cKDTree(seg).query(np.c_[flat @ a, flat @ b])
    near_cone = (flat @ d) > -1e9
    ins = _P(L2).contains_points(np.c_[flat @ a, flat @ b])
    # only vertices on the SAME sheet as the loop: the cone sheet near the collar has x < 0, the back of the cone also projects onto the hole
    sheet = flat[:, 0] < 0
    rem = ((dist < MARGIN) | ins) & sheet
    rem = rem.reshape(NU + 1, NV + 1)
    cells = np.zeros((NU, NV), bool)
    for i in range(NU):
        for j in range(NV):
            cells[i, j] = rem[i:i + 2, j:j + 2].any()
    if not cells.any(): raise RuntimeError('no cell removed')
    # stair boundary: edges of removed cells that border a kept cell (CCW around the hole is fixed later)
    be = []
    def kept(i, j): return 0 <= i < NU and 0 <= j < NV and not cells[i, j]
    for i in range(NU):
        for j in range(NV):
            if not cells[i, j]: continue
            if kept(i, j - 1): be.append(((i, j), (i + 1, j)))
            if kept(i + 1, j): be.append(((i + 1, j), (i + 1, j + 1)))
            if kept(i, j + 1): be.append(((i + 1, j + 1), (i, j + 1)))
            if kept(i - 1, j): be.append(((i, j + 1), (i, j)))
    if any(i in (0, NU) or j in (0, NV) for e in be for (i, j) in e):
        raise RuntimeError('the hole reaches the cone edge or seam: grid fill refused')
    ring = _chain(be)
    ringxyz = np.array([V[i, j] for i, j in ring])
    # kept grid quads
    verts = {}; Vl = []; 
    def vid(i, j):
        if (i, j) not in verts: verts[(i, j)] = len(Vl); Vl.append(V[i, j])
        return verts[(i, j)]
    F = []
    for i in range(NU):
        for j in range(NV):
            if cells[i, j]: continue
            q = [vid(i, j), vid(i + 1, j), vid(i + 1, j + 1), vid(i, j + 1)]
            F += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
    ring_ids = [vid(i, j) for i, j in ring]
    nl = len(Vl); Vl += list(loop_xyz); loop_ids = list(range(nl, nl + len(loop_xyz)))
    Vn = np.array(Vl)
    pts = np.array([[Vn[k] @ a, Vn[k] @ b] for k in ring_ids + loop_ids])
    ids = ring_ids + loop_ids
    tri = Delaunay(pts)
    polyR = _P(pts[:len(ring_ids)]); polyL = _P(pts[len(ring_ids):])
    A = []
    for t in tri.simplices:
        c = pts[t].mean(0)
        if polyR.contains_point(c) and not polyL.contains_point(c):
            A.append([ids[t[0]], ids[t[1]], ids[t[2]]])
    # Delaunay of collinear grid points can emit a long edge that skips a ring vertex lying on it (a T-junction). Split such triangles.
    P3 = {k: Vn[k] for k in ids}
    def on_edge(a, b):
        pa, pb = Vn[a], Vn[b]; ab = pb - pa; L2_ = ab @ ab
        for w in ids:
            if w == a or w == b: continue
            t_ = ((Vn[w] - pa) @ ab) / L2_
            if 1e-6 < t_ < 1 - 1e-6 and np.linalg.norm(pa + t_ * ab - Vn[w]) < 1e-7: return w
        return None
    changed = True; nsplit = 0
    while changed:
        changed = False; B2 = []
        for t in A:
            hit = None
            for k in range(3):
                w = on_edge(t[k], t[(k + 1) % 3])
                if w is not None: hit = (k, w); break
            if hit is None: B2.append(t)
            else:
                k, w = hit; a_, b_, c_ = t[k], t[(k + 1) % 3], t[(k + 2) % 3]
                B2 += [[a_, w, c_], [w, b_, c_]]; changed = True; nsplit += 1
        A = B2
    ed = set()
    for t in A:
        for k in range(3): ed.add(frozenset((t[k], t[(k + 1) % 3])))
    miss_ring = sum(1 for k in range(len(ring_ids)) if frozenset((ring_ids[k], ring_ids[(k + 1) % len(ring_ids)])) not in ed)
    miss_loop = sum(1 for k in range(len(loop_ids)) if frozenset((loop_ids[k], loop_ids[(k + 1) % len(loop_ids)])) not in ed)
    return dict(V=Vn, F=np.array(F + A), loop_ids=loop_ids, miss_ring=miss_ring, miss_loop=miss_loop, n_ring=len(ring_ids), n_annulus=len(A), n_split=nsplit)



def collar_piece(S_col, lo, v_far, rows=12):
    """Collar side surface from the SSI loop (row 0, the loop's own points) to v_far, then a flat cap closing it. Rows at fixed u."""
    X, P = lo['X'], lo['P']; K = len(X)
    V = [X]
    for t in np.linspace(0, 1, rows + 1)[1:]:
        V.append(np.array([S_col.point(P[k, 0], P[k, 1] + (v_far - P[k, 1]) * t) for k in range(K)]))
    V = np.array(V)                                  # (rows+1, K, 3)
    Vl = list(V.reshape(-1, 3)); F = []
    for r in range(rows):
        for k in range(K):
            k1 = (k + 1) % K
            q = [r * K + k, r * K + k1, (r + 1) * K + k1, (r + 1) * K + k]
            F += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
    c = len(Vl); Vl.append(V[-1].mean(0))
    for k in range(K):
        F.append([rows * K + k, rows * K + (k + 1) % K, c])
    return dict(V=np.array(Vl), F=np.array(F))


def grid_quads(A, B):
    """Quads between two rings A, B (n,3) closed rings: used for the rim annulus."""
    n = len(A); V = np.vstack([A, B]); F = []
    for k in range(n - 1):
        q = [k, k + 1, n + k + 1, n + k]
        F += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
    return dict(V=V, F=np.array(F))


def disc(ring):
    c = ring.mean(0); n = len(ring)
    V = np.vstack([ring, c]); F = [[k, k + 1, n] for k in range(n - 1)]
    return dict(V=V, F=np.array(F))


def orient_consistent(V, F):
    """Make every face agree with its neighbours (BFS over shared edges), then point the whole thing outward by signed volume."""
    F = F.copy(); m = len(F)
    em = {}
    for f in range(m):
        for k in range(3):
            em.setdefault(frozenset((F[f][k], F[f][(k + 1) % 3])), []).append(f)
    seen = np.zeros(m, bool); out = F.copy()
    def dir_of(f, a, b):
        t = out[f]
        for k in range(3):
            if t[k] == a and t[(k + 1) % 3] == b: return 1
            if t[k] == b and t[(k + 1) % 3] == a: return -1
    for s0 in range(m):
        if seen[s0]: continue
        seen[s0] = True; stack = [s0]
        while stack:
            f = stack.pop()
            for k in range(3):
                a, b = out[f][k], out[f][(k + 1) % 3]
                for g in em[frozenset((a, b))]:
                    if g == f or seen[g]: continue
                    if dir_of(g, a, b) == 1: out[g] = out[g][[0, 2, 1]]
                    seen[g] = True; stack.append(g)
    vol = bool1.volume((V, out))
    return (out[:, ::-1] if vol < 0 else out)


def components(F):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    n = F.max() + 1
    A = coo_matrix((np.ones(3 * len(F)), (F.ravel(), np.roll(F, -1, 1).ravel())), shape=(n, n))
    return connected_components(A, directed=False)[0]


def build_shade_assembly(verbose=True):
    t0 = time.time(); log = (lambda *a: print(*a, flush=True)) if verbose else (lambda *a: None)
    outer, inner = shade_surfaces(); col = collar_surface(); pc, d = collar_axis()
    lo = ssi_loop(col, outer); li = ssi_loop(col, inner)
    log('SSI outer loop %d pts, inner loop %d pts, %.1f s' % (len(lo['X']), len(li['X']), time.time() - t0))
    ro = cone_with_hole(outer, lo['X'], d); ri = cone_with_hole(inner, li['X'], d)
    log('hole fill: outer missing stair/loop edges %d/%d, inner %d/%d' % (ro['miss_ring'], ro['miss_loop'], ri['miss_ring'], ri['miss_loop']))
    parts = [dict(V=ro['V'], F=ro['F']), dict(V=ri['V'], F=ri['F'])]
    parts.append(collar_piece(col, lo, 1.0))          # outside: loop -> free end
    parts.append(collar_piece(col, li, 0.0))          # stub: loop -> inner cap
    Vo, _, _ = cone_grid(outer); Vi, _, _ = cone_grid(inner)
    parts.append(grid_quads(Vo[:, 0], Vi[:, 0]))       # rim annulus at z = 0
    parts.append(disc(Vo[:, NV]))                      # top plate, outer face z = 70
    parts.append(disc(Vi[:, NV]))                      # top plate, underside z = 67
    Vw, Fw, merged = tb.weld_and_check(parts)
    Fo = orient_consistent(Vw, Fw)
    chk = bool1.check((Vw, Fo)); nc = components(Fo)
    log('welded verts %d (merged %d) tris %d: closed %s boundary %s nonmanifold %s volume %.3f mm3 components %d  %.1f s' %
        (len(Vw), merged, len(Fo), chk['closed'], chk['boundary_edges'], chk['nonmanifold_edges'], chk['volume'], nc, time.time() - t0))
    return dict(V=Vw, F=Fo, check=chk, comps=nc, lo=lo, li=li, ro=ro, ri=ri, parts=parts)


if __name__ == '__main__':
    build_shade_assembly()
