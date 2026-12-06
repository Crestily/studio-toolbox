"""bool1: mesh booleans for closed triangle meshes. numpy + scipy.spatial only. General tools, numbers in, meshes out.

Meshes are (V, F): V (n,3) float, F (m,3) int (polygon lists are fanned), outward normals (CCW seen from outside).
    union(A, B) / subtract(A, B) / intersect(A, B)           B may be a list (cutters)
    union_many([...]), subtract(A, [cutters...]), intersect_many([...])
    cut_plane(M, point, normal, keep='below', cap=True)      half-space cut, flat cap (holes in the section are kept)
    drill(M, centers, axis, radius, depth=None, n=24)        array of holes, through (depth None) or blind from each centre
    grid_points(origin, u, v, nu, nv)                        helper for hole arrays
    box / cylinder / sphere / prism                          primitives, same conventions
    check(M) -> dict(closed, manifold, boundary_edges, nonmanifold_edges, volume, tris)
Method: broad phase on a uniform grid; every triangle is split along the chords where the other mesh's triangles cross it
(coplanar overlaps are split along the other triangle's edges); each piece is classified by a signed ray cast (or tagged
coplanar same/opposite); kept pieces are welded and T-junctions are repaired so the result has no cracks.
Limits: inputs must be closed and outward oriented per shell (orient() fixes sign per shell); cutters in a list should
not overlap each other unless union_many is used first (done automatically when their boxes overlap).
"""
import os, warnings, weakref
import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

LAST = {}
DEBUG = False
TOL_REL = 1e-9; WTOL_REL = 3e-6  # timing / counts of the most recent operation
CLASSIFY_ON_DEFECT = False  # OFF BY DEFAULT, AND THE REASON IS UNPROVEN RATHER THAN HARMFUL (main, 6:23 PM, withdrawing the predicate
                            # ruling it made one message earlier). The branch now runs, the control discriminates three ways, and on the
                            # pair union it fires ONCE: 14 over-used / 89 boundary with the channel against 12 / 92 without. One face and
                            # two edges is not a measurement of anything, and a default must be earned by a measurement - "it does not
                            # hurt much" is not one.
FIX_LAST = {}
# MONOTONE, NEVER CLEARED: how many faces a scheduled split dropped and nothing put back, over the whole process. FIX_LAST is a
# per-call record and a caller that inspects it sees only its own pass; a verdict line needs the run. The count is the claim
# itself (main, 2:58 AM): a scheduled face must contribute at least one piece, so zero is a measurement, not a proxy.
LOSS_TOTAL = {}
COMMIT_POLICY = 'strict'   # strict = all-or-nothing per pass (rolled back if the pass would raise boundary or non-manifold edges);
                           # lenient = commit anyway and let the next rung try to clear what the pass introduced. Both are policies, not
                           # facts: measured 6:37 PM, every rollback on the tower pair was an IMPROVED pass discarded for a new defect.   # per-call record of _fix_tjunctions: refused faces (as vertex triples), replaced faces, skipped splits
REFUSE_PASS_ON_DUPE = False   # DIAGNOSTIC ONLY, default off: refuse the whole call when a piece is refused as a duplicate among this pass's own
                              # pieces (the `dupe_*` clauses - the ones that can delete a face), but not when the decision channel is absent
                              # (`no_channel`, which is a property of how the pass was called, not of the geometry).
REFUSE_PASS_ON_ANY_REFUSAL = False  # DIAGNOSTIC ONLY, default off: if any face's split is refused, the whole call refuses and the body
                                   # is returned exactly as it went in. This is the strict reading of A PARTIAL OPERATION MUST NOT COMMIT HALF at
                                   # pass granularity: nothing is deleted and nothing half-commits, at the cost of not stitching at all on a
                                   # body where any piece is refused. Measured 2:49 AM: turning this on is a measurement, not a fix - see the log.
RESTORE_REFUSED = False  # a refused split puts its parent face back. MEASURED FALSE IS BETTER ON ALL THREE BODIES THAT EXERCISE IT:
                        #   tower first subtract   5 boundary edges with restore off, 10 with restore on (6:26 PM)
                        #   spiral stair (coarse)  6 with restore off, 32 with restore on (6:56 PM, guard reverted)
                        #   test_bool1_perm operand A  6 with restore off, 960 with restore on (6:57 PM, guard reverted)
                        # The flag was turned on at 39bfc0d to keep a refusal from losing the face it cut. It keeps that face and leaves
                        # a hole instead. Off by default until a body shows a case where it helps. Every number above was measured with
                        # REPAIR_ON_DEFECT off and COMMIT_POLICY strict.
TJ_PREDICATE = 'centroid'  # centroid | allverts. THE GEOMETRY QUESTION STAYS OPEN AND IS NOT A RULING: a centroid inside is not a
                            # triangle inside, since a straddling face can have its centroid in while two vertices are out, and dropping
                            # it would remove surface the result needs. 'allverts' (drop only when all three vertices are inside) is
                            # implemented and selectable, but nothing has fired often enough to choose between them. Do not pick one
                            # without a body that fires more than once.
REPAIR_ON_DEFECT = False   # OFF BY DEFAULT (main, 6:05 PM). _repair deletes faces and moves the volume (measured on the 64x18 chain:
                           # -15/-70/-138 faces, 4.3e-06/9.1e-06/6.9e-06 relative), so a count taken after it is the repair's count and
                           # not the build's. With it off, the result that comes back is what the boolean actually produced and the
                           # defect counts are honest. Set it True to have _repair run as a named, measured step: it then prints its face
                           # and volume deltas beside the result, and the refusal message says the counts are post-repair.


# ----------------------------------------------------------------------------- basics
def _tri(F):
    out = []
    for f in F:
        f = list(f)
        for k in range(1, len(f) - 1): out.append((f[0], f[k], f[k + 1]))
    return np.array(out, dtype=np.int64).reshape(-1, 3)


def _asmesh(M):
    V, F = M
    V = np.asarray(V, float)
    F = np.asarray(F)
    if F.dtype == object or F.ndim != 2 or F.shape[1] != 3: F = _tri(F)
    return V, F.astype(np.int64)


def volume(M):
    V, F = _asmesh(M)
    p = V[F]
    return float(np.einsum('ij,ij->i', p[:, 0], np.cross(p[:, 1], p[:, 2])).sum() / 6)


def area(M):
    V, F = _asmesh(M); p = V[F]
    return float(np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1).sum() / 2)


def _scale(*Ms):
    lo = np.min([m[0].min(0) for m in Ms], 0); hi = np.max([m[0].max(0) for m in Ms], 0)
    return float(np.linalg.norm(hi - lo)) or 1.0


def weld(M, tol, keep_mask=False):
    """keep_mask=True also returns the mask of faces that survived: a caller that carries a per-face array (the splitter's side channel)
    needs to filter it alongside the faces, because weld drops a face whenever two of its vertices merge, and an array indexed against the
    pre-weld list would silently describe the wrong faces afterwards."""
    V, F = _asmesh(M)
    n = len(V)
    if n == 0: return (V, F, np.ones(len(F), bool)) if keep_mask else (V, F)
    tree = cKDTree(V)
    # COUNT BEFORE ALLOCATING. query_pairs materialises every pair within tol, so a vertex cluster that is dense on the scale of
    # tol turns the weld into a list whose size is the cluster's square: 17070 vertices at tol 2.22e-4 took the process past 1.5 GB
    # and the kernel killed it, which is an outage for every other lane on a shared box. count_neighbors returns the same number
    # WITHOUT building the pairs, so the refusal costs nothing and comes first.
    npairs = int(tree.count_neighbors(tree, tol))
    if npairs > MAX_WELD_PAIRS:
        raise SizeRefusal(
            'bool1: REFUSED BEFORE THE WELD ALLOCATED - %d vertex pairs lie within the weld tolerance %g on a mesh of %d vertices '
            '(limit %d pairs). That is what a coplanar or coincident sheet produces: the splitter cuts one face into thousands of '
            'pieces that share their boundary vertices, so the near-coincident set is dense on the scale of tol and the pair list '
            'grows as its square. The pair list was NOT built. This is a DEGENERACY refusal, not a size limit: identify the '
            'coplanar faces (they share a plane to the coplanarity tolerance) and remove the contact or offset it, and the weld '
            'falls back to the geometry. Set bool1.MAX_WELD_PAIRS to raise the ceiling deliberately.' % (npairs, tol, n, MAX_WELD_PAIRS))
    pairs = tree.query_pairs(tol, output_type='ndarray')
    if len(pairs):
        g = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(n, n))
        nc, lab = connected_components(g, directed=False)
    else:
        nc, lab = n, np.arange(n)
    cnt = np.bincount(lab, minlength=nc)
    Vn = np.stack([np.bincount(lab, V[:, k], nc) / cnt for k in range(3)], 1)
    F = lab[F]
    keep = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])
    return (Vn, F[keep], keep) if keep_mask else (Vn, F[keep])


def _compact(V, F):
    used = np.unique(F)
    m = -np.ones(len(V), np.int64); m[used] = np.arange(len(used))
    return V[used], m[F]


def orient(M):
    """Orient every shell OUTWARD or INWARD by NESTING PARITY (main, 6:41 PM).

    The old rule flipped every shell whose own signed volume was negative. That is a LOCAL decision about a GLOBAL fact: on a body
    with a cavity the inner shell is SUPPOSED to be negative, so the old rule turned the cavity inside out and the wall stopped
    existing. Measured on the hollow shell in tests/data/bool1_hollow_then_cut.npz: volume 609.204150 -> 8326.488004, per-shell
    [+4467.8461, -3858.6419] -> [+4467.8461, +3858.6419]; the arithmetic closes exactly (4467.8461 - 3858.6419 = 609.2042 and
    4467.8461 + 3858.6419 = 8326.488), so this is not a tolerance question.

    A shell contained by an ODD number of other shells is a cavity and must point inward; an even number means outward. The parity is
    counted against SHELLS, not faces or regions. Containment is the module's own ray test; a shell whose test raises is counted in
    LAST['orient_ambiguous'] rather than being guessed.
    """
    V, F = _asmesh(M)
    n = len(V)
    if n == 0 or len(F) == 0: return V, F
    g = coo_matrix((np.ones(2 * len(F)), (np.r_[F[:, 0], F[:, 1]], np.r_[F[:, 1], F[:, 2]])), shape=(n, n))
    nc, lab = connected_components(g, directed=False)
    comp = lab[F[:, 0]]
    p = V[F]
    vol = np.bincount(comp, np.einsum('ij,ij->i', p[:, 0], np.cross(p[:, 1], p[:, 2])) / 6, nc)
    shells = [np.nonzero(comp == c)[0] for c in range(nc)]
    depth = np.zeros(nc, np.int64); amb = 0
    span = float(np.linalg.norm(V.max(0) - V.min(0))) or 1.0
    for c in range(nc):
        fs = shells[c]
        ar = np.linalg.norm(np.cross(p[fs, 1] - p[fs, 0], p[fs, 2] - p[fs, 0]), axis=1)
        f0 = int(fs[int(np.argmax(ar))]); tri = p[f0]
        nrm = np.cross(tri[1] - tri[0], tri[2] - tri[0]); ln = float(np.linalg.norm(nrm))
        q = tri.mean(0) + (1e-7 * span) * (nrm / ln if ln > 0 else np.array([0.0, 0.0, 1.0]))
        for d in range(nc):
            if d == c: continue
            fd = shells[d]
            # CONTAINMENT IS A COUNT, NOT A SIGN (main, 7:10 PM). inside()'s own control asks that a point stepped inward from the
            # largest face read INSIDE - true of a solid and false of a cavity shell, whose geometric interior is the void. Measured
            # 7:36 PM: the cavity shell raises InsideUncontrolled at every query point whether its winding is stored or flipped, and
            # the message names the control, not the query. So the walk asks the orientation-free question only: a ray parity count
            # with the control off, plus the one check that is orientation-free and true of any closed surface - a point three
            # diameters away reads outside. Winding is not consulted; it is what this function is deciding.
            far = q + 3.0 * span * np.array([1.0, 0.0, 0.0])
            try:
                # PARITY IS NOT WINDING-FREE IN THIS MODULE, measured 7:38 PM: the cavity shell answers False at (2,0,0) as stored and
                # True at the same point flipped, so the shell is wound outward for the query only. REVERSING THE FACE LIST IS NOT
                # REVERSING THE WINDING - fd[::-1] reorders the same triangles and leaves every
                # normal where it was. Measured 7:40 PM: with fd[::-1] the cavity shell still answered False for a point inside it.
                _sub = (V, F[fd][:, [0, 2, 1]] if vol[d] < 0 else F[fd])
                if bool(inside(_sub, far[None, :], method='parity', control=False)[0]):
                    amb += 1; continue
                if bool(inside(_sub, q[None, :], method='parity', control=False)[0]): depth[c] += 1
            except Exception:
                amb += 1
    LAST['orient_ambiguous'] = amb
    LAST['orient_depth'] = depth.tolist()
    flip = np.zeros(nc, bool)
    for c in range(nc):
        want_negative = (depth[c] % 2 == 1)
        if (vol[c] > 0) == want_negative: flip[c] = True
    F = F.copy(); F[flip[comp]] = F[flip[comp]][:, [0, 2, 1]]
    return V, F

def check(M):
    V, F = _asmesh(M)
    if len(F) == 0:
        # AN EMPTY BODY IS NOT A SOLID, and answering closed=True about it is a verdict nobody asked for about a body that is not
        # there. Every caller that asks "is this closed" gets False, and a caller that wants to know WHY gets verdict EMPTY.
        return dict(closed=False, manifold=False, empty=True, verdict='EMPTY',
                    boundary_edges=0, nonmanifold_edges=0, flipped_edges=0,
                    volume=0.0, tris=0, verts=len(V),
                    why='no faces: an empty mesh makes no closure claim')
    e = np.sort(F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), axis=1)
    key = e[:, 0] * len(V) + e[:, 1]
    _, cnt = np.unique(key, return_counts=True)
    # an edge used twice in the same direction also breaks orientation
    d = F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
    dk = d[:, 0] * len(V) + d[:, 1]
    _, dc = np.unique(dk, return_counts=True)
    b = int((cnt == 1).sum()); nm = int((cnt > 2).sum()); badorient = int((dc > 1).sum())
    good = (b == 0 and nm == 0 and badorient == 0)
    return dict(closed=b == 0, manifold=(nm == 0 and badorient == 0), empty=False,
                verdict='SOLID' if good else 'DEFECT',
                boundary_edges=b, nonmanifold_edges=nm,
                flipped_edges=badorient, volume=volume((V, F)), tris=len(F), verts=len(V))


# ----------------------------------------------------------------------------- primitives
def _grid_face(o, u, v, nu, nv):
    """quad face with nu x nv cells, CCW seen from +(u x v)."""
    s = np.linspace(0, 1, nu + 1); t = np.linspace(0, 1, nv + 1)
    S, Tt = np.meshgrid(s, t, indexing='ij')
    V = (np.asarray(o, float) + S[..., None] * np.asarray(u, float) + Tt[..., None] * np.asarray(v, float)).reshape(-1, 3)
    idx = lambda i, j: i * (nv + 1) + j
    F = []
    for i in range(nu):
        for j in range(nv):
            a, b, c, d = idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)
            if (i + j) % 2 == 0: F += [(a, b, c), (a, c, d)]
            else: F += [(a, b, d), (b, c, d)]
    return V, np.array(F, np.int64)


def box(center=(0, 0, 0), size=(1, 1, 1), div=(1, 1, 1)):
    c = np.asarray(center, float); h = np.asarray(size, float) / 2
    nx, ny, nz = div
    lo = c - h; X, Y, Z = (2 * h[0], 0, 0), (0, 2 * h[1], 0), (0, 0, 2 * h[2])
    faces = [(lo, Y, X, ny, nx),                                    # -z  (normal -z)
             (lo + Z, X, Y, nx, ny),                                # +z
             (lo, X, Z, nx, nz),                                    # -y
             (lo + Y, Z, X, nz, nx),                                # +y
             (lo, Z, Y, nz, ny),                                    # -x
             (lo + X, Y, Z, ny, nz)]                                # +x
    Vs, Fs, off = [], [], 0
    for o, u, v, a, b in faces:
        V, F = _grid_face(o, u, v, a, b); Vs.append(V); Fs.append(F + off); off += len(V)
    V, F = weld((np.vstack(Vs), np.vstack(Fs)), 1e-9 * float(h.max() or 1))
    return orient((V, F))


def _frame(axis):
    a = np.asarray(axis, float); a = a / np.linalg.norm(a)
    h = np.array([1, 0, 0.]) if abs(a[0]) < 0.9 else np.array([0, 1, 0.])
    u = np.cross(a, h); u /= np.linalg.norm(u); v = np.cross(a, u)
    return a, u, v


PRISM_REPORT = True   # print each prism's WORLD-axis bbox extents, one stderr line per call. The local->world frame mapping is the
                      # thing callers get wrong and it is invisible in the local numbers (buildings, 4 Dec: a 3.00 m axis went vertical).


def _world_extents(name, V):
    if not PRISM_REPORT: return
    import sys
    d = V.max(0) - V.min(0)
    print('bool1.%s: world extents x %.4g, y %.4g, z %.4g' % (name, d[0], d[1], d[2]), file=sys.stderr)


def prism(poly2d, p0, p1, poly_x_axis=None, *, up=None, label=''):
    """Closed prism: a convex or star-shaped 2D polygon (x,y) swept from p0 to p1 (any 3D points). Caps are fans from the centroid.

    FRAME: poly[:, 0] maps to poly_x_axis and poly[:, 1] to cross(p1 - p0, poly_x_axis). poly_x_axis is the polygon's x axis,
    NOT a vertical hint: passing (0, 0, 1) for a vertical extrusion makes poly[:, 0] vertical. The world-axis bbox is printed
    on every call (PRISM_REPORT) so the mapping is visible in the caller's own units. Omit poly_x_axis to use _frame()."""
    poly = np.asarray(poly2d, float); p0 = np.asarray(p0, float); p1 = np.asarray(p1, float)
    a, u, v = _frame(p1 - p0)
    if up is not None:
        if poly_x_axis is not None: raise TypeError('bool1.prism: pass poly_x_axis, not up (up is the old name of poly_x_axis)')
        warnings.warn('bool1.prism: up is poly_x_axis, the POLYGON x axis that poly[:, 0] maps to, not a vertical hint. Pass poly_x_axis.', DeprecationWarning, stacklevel=2)
        poly_x_axis = up
    if poly_x_axis is not None:
        u0 = np.asarray(poly_x_axis, float)
        u = u0 - a * (u0 @ a); nu_ = np.linalg.norm(u)
        if nu_ <= 1e-9 * max(np.linalg.norm(u0), 1e-300):
            raise InputError('bool1.prism: poly_x_axis %s is parallel to the extrusion axis %s, so it cannot be the polygon x axis '
                             '(poly[:, 0] maps to it and must lie in the cap plane)' % (np.round(u0, 6).tolist(), np.round(a, 6).tolist()))
        u /= nu_; v = np.cross(a, u)
    n = len(poly)
    ring = poly[:, 0:1] * u + poly[:, 1:2] * v
    c = poly.mean(0); cc = c[0] * u + c[1] * v
    V = np.vstack([p0 + ring, p1 + ring, p0 + cc, p1 + cc])
    F = []
    for i in range(n):
        j = (i + 1) % n
        F += [(i, j, n + j), (i, n + j, n + i), (2 * n, j, i), (2 * n + 1, n + i, n + j)]
    _world_extents('prism' + (':' + label if label else ''), V)
    return orient((V, np.array(F, np.int64)))


def cylinder(p0, p1, r, n=24):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return prism(np.stack([r * np.cos(t), r * np.sin(t)], 1), p0, p1)


def sphere(center=(0, 0, 0), r=1.0, nu=24, nv=12):
    th = np.linspace(0, 2 * np.pi, nu, endpoint=False); ph = np.linspace(0, np.pi, nv + 1)[1:-1]
    V = [(0, 0, r), (0, 0, -r)]
    for p in ph:
        for t in th: V.append((r * np.sin(p) * np.cos(t), r * np.sin(p) * np.sin(t), r * np.cos(p)))
    V = np.array(V) + np.asarray(center, float)
    F = []
    for i in range(nu):
        j = (i + 1) % nu
        F.append((0, 2 + i, 2 + j)); F.append((1, 2 + (nv - 2) * nu + j, 2 + (nv - 2) * nu + i))
        for k in range(nv - 2):
            a, b, c, d = 2 + k * nu + i, 2 + k * nu + j, 2 + (k + 1) * nu + j, 2 + (k + 1) * nu + i
            F += [(a, d, c), (a, c, b)]
    return orient((V, np.array(F, np.int64)))


def grid_points(origin, u, v, nu, nv):
    o = np.asarray(origin, float)
    return np.array([o + i * np.asarray(u, float) + j * np.asarray(v, float) for i in range(nu) for j in range(nv)])


def merge(*Ms):
    Vs, Fs, off = [], [], 0
    for M in Ms:
        V, F = _asmesh(M); Vs.append(V); Fs.append(F + off); off += len(V)
    return np.vstack(Vs), np.vstack(Fs)


# ----------------------------------------------------------------------------- broad phase
MAX_PAIR_CANDIDATES = 20_000_000
MAX_PIECES_PER_FACE = 4096
MAX_WELD_PAIRS = 8_000_000


def _pairs(PA, PB, tol):
    """Candidate (a, b) triangle pairs whose boxes overlap and that pass the two plane straddle tests."""
    nA, nB = len(PA), len(PB)
    if nA == 0 or nB == 0: return np.zeros(0, np.int64), np.zeros(0, np.int64)
    loA, hiA = PA.min(1) - tol, PA.max(1) + tol; loB, hiB = PB.min(1) - tol, PB.max(1) + tol
    ext = np.concatenate([(hiA - loA).max(1), (hiB - loB).max(1)])
    h = max(float(np.median(ext)) * 1.5, tol * 10)
    lo0 = np.minimum(loA.min(0), loB.min(0))
    def cells(lo, hi):
        i0 = np.floor((lo - lo0) / h).astype(np.int64); i1 = np.floor((hi - lo0) / h).astype(np.int64)
        return i0, i1, (i1 - i0 + 1).max(1)
    a0, a1, sa = cells(loA, hiA); b0, b1, sb = cells(loB, hiB)
    G = int(max(a1.max(), b1.max())) + 4
    def entries(i0, i1, span):
        small = span <= 3
        ks, ids = [], []
        for dx in range(3):
            for dy in range(3):
                for dz in range(3):
                    m = small & (i0[:, 0] + dx <= i1[:, 0]) & (i0[:, 1] + dy <= i1[:, 1]) & (i0[:, 2] + dz <= i1[:, 2])
                    w = np.nonzero(m)[0]
                    ks.append((i0[w, 0] + dx) + G * ((i0[w, 1] + dy) + G * (i0[w, 2] + dz))); ids.append(w)
        return np.concatenate(ks), np.concatenate(ids), np.nonzero(~small)[0]
    kA, iA, bigA = entries(a0, a1, sa); kB, iB, bigB = entries(b0, b1, sb)
    o = np.argsort(kA, kind='stable'); kA, iA = kA[o], iA[o]
    s = np.searchsorted(kA, kB, 'left'); e = np.searchsorted(kA, kB, 'right'); cnt = e - s
    tot = int(cnt.sum())
    if tot > MAX_PAIR_CANDIDATES:
        raise SizeRefusal(
            'bool1: REFUSED BEFORE ALLOCATION - the broad phase found %d candidate triangle pairs (limit %d) between %d and %d '
            'faces. That product is what coincident or coplanar sheets produce: two faces lying in one plane overlap every cell '
            'the other covers, so the pair list grows as a product rather than with the geometry. The allocation was NOT '
            'attempted. This is a degeneracy refusal, not a size limit: identify the coplanar or coincident faces (they share a '
            'plane to the coplanarity tolerance) and remove the contact or offset it, and the pair count falls back to the '
            'geometry. Set bool1.MAX_PAIR_CANDIDATES to raise the ceiling deliberately.' % (tot, MAX_PAIR_CANDIDATES, nA, nB))
    qb = np.repeat(iB, cnt); off = np.arange(tot) - np.repeat(np.cumsum(cnt) - cnt, cnt)
    pa = iA[np.repeat(s, cnt) + off]
    ia, ib = [pa], [qb]
    for big, other_n, isA in ((bigA, nB, True), (bigB, nA, False)):
        for g in big:
            if isA: w = np.nonzero((loB <= hiA[g]).all(1) & (hiB >= loA[g]).all(1))[0]; ia.append(np.full(len(w), g)); ib.append(w)
            else: w = np.nonzero((loA <= hiB[g]).all(1) & (hiA >= loB[g]).all(1))[0]; ia.append(w); ib.append(np.full(len(w), g))
            tot += len(w)
            if tot > MAX_PAIR_CANDIDATES:
                raise SizeRefusal(
                    'bool1: REFUSED BEFORE ALLOCATION - a face spanning more than 3 grid cells in the broad phase matched %d '
                    'faces of the other operand, taking the candidate pair list past the %d limit. That is what a coplanar or '
                    'coincident sheet looks like: one face lies in the same plane as many others, so every one of them is a '
                    'candidate. The allocation was NOT attempted. This is a degeneracy refusal, not a size limit. Set '
                    'bool1.MAX_PAIR_CANDIDATES to raise the ceiling deliberately.' % (len(w), MAX_PAIR_CANDIDATES))
    ia = np.concatenate(ia); ib = np.concatenate(ib)
    key = np.unique(ia * nB + ib); ia, ib = key // nB, key % nB
    ok = (loA[ia] <= hiB[ib]).all(1) & (hiA[ia] >= loB[ib]).all(1)
    ia, ib = ia[ok], ib[ok]
    # plane straddle tests both ways
    nAv = np.cross(PA[:, 1] - PA[:, 0], PA[:, 2] - PA[:, 0]); nAv /= np.maximum(np.linalg.norm(nAv, axis=1, keepdims=True), 1e-300)
    nBv = np.cross(PB[:, 1] - PB[:, 0], PB[:, 2] - PB[:, 0]); nBv /= np.maximum(np.linalg.norm(nBv, axis=1, keepdims=True), 1e-300)
    d1 = np.einsum('kij,kj->ki', PA[ia] - PB[ib][:, :1], nBv[ib]); d2 = np.einsum('kij,kj->ki', PB[ib] - PA[ia][:, :1], nAv[ia])
    ok = ~((d1 > tol).all(1) | (d1 < -tol).all(1) | (d2 > tol).all(1) | (d2 < -tol).all(1))
    return ia[ok], ib[ok]


# ----------------------------------------------------------------------------- inside test (signed ray cast)
_R = None
def _rot():
    global _R
    if _R is None:
        ax = np.array([0.5773502, 0.3141592, 0.7547096]); ax /= np.linalg.norm(ax); ang = 1.1234567
        K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
        _R = np.eye(3) + np.sin(ang) * K + (1 - np.cos(ang)) * K @ K
    return _R


class InsideUncontrolled(RuntimeError):
    """Raised when a membership test cannot show its own control. A count from an uncontrolled instrument is not a measurement
    (main, 4:55 PM): the eagle's containment test read 9 of 416 points inside for a pair separated by 5 mm, so every count it had
    produced was misclassification."""


def inside_control(M, Q, sep_factor=3.0):
    """KNOWN-SEPARATION CONTROL for inside(): the same query points translated by sep_factor x the mesh diameter must ALL be outside.
    No geometry can dispute that separation, so a non-zero count means the membership test is broken (sign, parity, degenerate face)
    and its counts must not be reported. Returns dict(n_inside, separation, ok)."""
    V, F = _asmesh(M); Q = np.asarray(Q, float)
    if len(Q) == 0 or len(F) == 0: return dict(n_inside=0, separation=0.0, interior_probe=None, ok=True)
    diam = float(np.linalg.norm(V.max(0) - V.min(0)))
    sep = sep_factor * max(diam, 1e-300)
    n = int(_inside_raw(M, Q + np.array([sep, 0.0, 0.0])).sum())
    # SECOND HALF OF THE CONTROL: a point known to be INSIDE must read inside. The far-field test alone cannot see an inverted
    # orientation - flipping every face makes the far points read OUTSIDE too, so only an interior probe catches it.
    tri = V[F]; ar = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
    i = int(np.argmax(ar)); a, b, c = tri[i]
    nrm = np.cross(b - a, c - a); nrm = nrm / max(float(np.linalg.norm(nrm)), 1e-300)
    short = float(min(np.linalg.norm(b - a), np.linalg.norm(c - b), np.linalg.norm(a - c)))
    inner = None
    for frac in (0.05, 0.02, 0.01):
        pp = tri[i].mean(0) - nrm * (frac * short)
        if bool(_inside_raw(M, pp[None, :])[0]): inner = float(frac); break
    ok = (n == 0) and (inner is not None)
    return dict(n_inside=n, separation=sep, interior_probe=inner, ok=ok)


def _pt_tri_dist(Q, tri):
    """Exact distance from each point to its paired triangle, vectorised (Q (n,3), tri (n,3,3))."""
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    ab, ac, aq = b - a, c - a, Q - a
    n = np.cross(ab, ac)
    planar = np.abs(np.einsum('ij,ij->i', n, aq)) / np.maximum(np.linalg.norm(n, axis=1), 1e-300)
    d00 = np.einsum('ij,ij->i', ab, ab); d01 = np.einsum('ij,ij->i', ab, ac); d11 = np.einsum('ij,ij->i', ac, ac)
    d20 = np.einsum('ij,ij->i', aq, ab); d21 = np.einsum('ij,ij->i', aq, ac)
    den = d00 * d11 - d01 * d01
    v = (d11 * d20 - d01 * d21) / np.maximum(den, 1e-300)
    w = (d00 * d21 - d01 * d20) / np.maximum(den, 1e-300)
    inside_tri = (v >= 0) & (w >= 0) & (v + w <= 1)

    def seg(P, A, B):
        abv = B - A; t = np.einsum('ij,ij->i', P - A, abv) / np.maximum(np.einsum('ij,ij->i', abv, abv), 1e-300)
        t = np.clip(t, 0.0, 1.0); return np.linalg.norm(P - (A + abv * t[:, None]), axis=1)
    edge = np.minimum(np.minimum(seg(Q, a, b), seg(Q, b, c)), seg(Q, c, a))
    return np.where(inside_tri, planar, edge)


def _rot_from(seed):
    """A rotation about a random axis: the parity test is only as good as its ray direction, and the honest way to know whether one
    direction was good is to ask another the same question."""
    r = np.random.default_rng(seed)
    ax = r.normal(size=3); ax /= np.linalg.norm(ax); ang = float(r.uniform(0.3, 2.8))
    K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
    return np.eye(3) + np.sin(ang) * K + (1 - np.cos(ang)) * K @ K


def _closest_on_tri(Q, tri):
    """Closest point on each paired triangle to its point (vectorised: face barycentrics, then the three edges)."""
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    v0, v1 = b - a, c - a; v2 = Q - a
    d00 = np.einsum('ij,ij->i', v0, v0); d01 = np.einsum('ij,ij->i', v0, v1); d11 = np.einsum('ij,ij->i', v1, v1)
    d20 = np.einsum('ij,ij->i', v2, v0); d21 = np.einsum('ij,ij->i', v2, v1)
    dd = d00 * d11 - d01 * d01
    v = (d11 * d20 - d01 * d21) / np.maximum(dd, 1e-300)
    w = (d00 * d21 - d01 * d20) / np.maximum(dd, 1e-300)
    face = (v >= 0) & (w >= 0) & (v + w <= 1)
    out = np.where(face[:, None], a + v[:, None] * v0 + w[:, None] * v1, a)

    def seg(P, A, B):
        abv = B - A
        t = np.clip(np.einsum('ij,ij->i', P - A, abv) / np.maximum(np.einsum('ij,ij->i', abv, abv), 1e-300), 0.0, 1.0)
        return A + abv * t[:, None]
    for cnd in (seg(Q, a, b), seg(Q, b, c), seg(Q, c, a)):
        better = (~face) & (np.linalg.norm(Q - cnd, axis=1) < np.linalg.norm(Q - out, axis=1))
        out = np.where(better[:, None], cnd, out)
    return out


def inside_sdf(M, Q, k=12):
    """Membership from the SIGNED DISTANCE rather than ray parity: closest point on the mesh, sign of (q - closest).n for that
    triangle's outward normal. There is no ray direction, so the grazing failure cannot occur; what it can still get wrong is a point
    on the medial axis of a thin slab, which parity cannot decide either. core/measure_branch_gap.py already measures geometry from a
    blended field with no cell size in it (and does NOT decide membership - it has no inside() call and its own root finding, so there
    is no second implementation of one decision to retire); this is the mesh-side analogue. Returns (mask_inside, distance)."""
    V, F = _asmesh(M); Q = np.asarray(Q, float)
    if len(F) == 0 or len(Q) == 0: return np.zeros(len(Q), bool), np.zeros(len(Q))
    tri = V[F]; cen = tri.mean(1)
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    nn = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-300)
    kk = int(min(k, len(F)))
    dist, idx = cKDTree(cen).query(Q, k=kk)
    dist = np.atleast_2d(dist).reshape(len(Q), kk); idx = np.atleast_2d(idx).reshape(len(Q), kk)
    best = np.full(len(Q), np.inf); btri = np.zeros(len(Q), np.int64)
    for j in range(kk):
        t = idx[:, j]
        cp = _closest_on_tri(Q, tri[t])
        d = np.linalg.norm(Q - cp, axis=1)
        take = d < best
        best = np.where(take, d, best); btri = np.where(take, t, btri)
    cp = _closest_on_tri(Q, tri[btri])
    sign = np.einsum('ij,ij->i', Q - cp, nn[btri])
    return sign < 0, best


def inside_stability(M, Q, n_dirs=3):
    """Points whose membership DEPENDS ON THE RAY DIRECTION: the same queries tested along several independent directions, any
    disagreement returned as undecidable. This measures the failure mode itself rather than a geometric proxy - measured 4:59 PM, a
    distance-to-surface proxy flagged every interior point of a 1.2 mm slab even on a 1.5 mm-triangle mesh, where the answers are in
    fact stable. Returns (mask_undecidable, majority_result)."""
    V, F = _asmesh(M); Q = np.asarray(Q, float)
    if len(F) == 0 or len(Q) == 0: return np.zeros(len(Q), bool), np.zeros(len(Q), bool)
    res = [_inside_raw(M, Q, R=_rot() if d == 0 else _rot_from(101 + d)) for d in range(n_dirs)]
    R = np.stack(res, 0)
    und = R.any(0) != R.all(0)
    return und, (R.sum(0) * 2 > n_dirs)


def inside_resolution(M, Q, k=8):
    """DIAGNOSTIC ONLY - IT NEVER GATES. Points closer to the nearest triangle surface than half that triangle's longest edge.
    Recorded in LAST['inside_resolution_flag'] and never used to refuse a count: main's rule, 5:00 PM - a second opinion that cannot
    change the answer must be named a diagnostic or deleted. inside_stability() is the only decider of undecidability, because it
    measures the actual test along three ray directions instead of predicting which points will be hard."""
    V, F = _asmesh(M); Q = np.asarray(Q, float)
    if len(F) == 0 or len(Q) == 0: return np.zeros(len(Q), bool)
    tri = V[F]; cen = tri.mean(1)
    el = np.linalg.norm(tri - tri[:, [1, 2, 0]], axis=2).max(1)
    kk = int(min(k, len(F)))
    dist, idx = cKDTree(cen).query(Q, k=kk)
    dist = np.atleast_2d(dist).reshape(len(Q), kk); idx = np.atleast_2d(idx).reshape(len(Q), kk)
    best = np.full(len(Q), np.inf); best_el = np.full(len(Q), np.inf)
    for j in range(kk):
        t = idx[:, j]
        d = _pt_tri_dist(Q, tri[t])
        take = d < best
        best = np.where(take, d, best); best_el = np.where(take, el[t], best_el)
    return best < 0.5 * best_el


def inside(M, Q, chunk=250_000, control=True, method='parity'):
    """Winding-style test: True where Q (k,3) lies inside the closed outward-oriented mesh M (several shells = union).

    THE DEFAULT IS PARITY, and the signed-distance test is NOT the default: measured 5:05 PM on the 70600-face tower, inside_sdf was
    wrong on 1996 of 60000 points and parity was right on all 1996 of them, truth from the generalized winding number (|w|>0.5), which
    reproduces |w|=1 inside a clean box and 0 outside. inside_sdf takes its sign from the closest of the 12 nearest triangle CENTROIDS;
    that is exact on a 12-triangle box (where k covers every triangle) and wrong near the surface of a dense mesh, where the nearest
    centroid is not the nearest triangle. So the 480/480 edge-grazing result did not generalise, and the switch was reverted the same
    evening it was made. Both paths are named explicitly at every call site: no threshold, no automatic fallback, because a threshold
    would make the same query return different answers depending on how many points were asked about (main, 5:01 PM).

    THE CONTROL RUNS EVERY TIME unless switched off explicitly: inside_control() translates the queries 3 mesh diameters away, where
    the answer is undisputable, and a non-zero count raises InsideUncontrolled instead of returning a number. LAST['inside_control']
    and LAST['inside_unresolved'] record both diagnostics either way. inside_resolution() flags the points this mesh cannot decide;
    they are counted and printed, because a count that silently includes them is the eagle's failure mode."""
    import sys
    if control:
        c = inside_control(M, Q)
        LAST['inside_control'] = c
        if not c['ok']:
            why = ('%d of %d query points read as INSIDE after being translated %.6g m (3 mesh diameters) away'
                   % (c['n_inside'], len(np.asarray(Q)), c['separation'])) if c['n_inside'] else \
                  'a point stepped 1-5 percent of a face width inward from the largest face does NOT read as inside (inverted orientation?)'
            raise InsideUncontrolled('bool1.inside: UNCONTROLLED - %s; the test cannot distinguish its own control, so no count from it '
                                     'is a measurement' % why)
        un, maj = inside_stability(M, Q)
        geo = inside_resolution(M, Q)
        LAST['inside_unresolved'] = int(un.sum()); LAST['inside_resolution_flag'] = int(geo.sum())
        if un.any():
            print('bool1.inside: %d of %d query points give DIFFERENT answers along different ray directions and cannot be decided '
                  'from this triangulation (thin solid vs coarse mesh); returning the majority, recorded in LAST[inside_unresolved]'
                  % (int(un.sum()), len(un)), file=sys.stderr)
        return maj
    if method == 'sdf':
        ins, _d = inside_sdf(M, Q)
        LAST['inside_method'] = 'sdf'
        return ins
    if method != 'parity':
        raise ValueError("bool1.inside: method must be 'sdf' (default: no ray direction, exact on edge-grazing rays) or 'parity' "
                         "(ray cast, MISCLASSIFIES rays through a shared edge - measured 69 of 480 on a box against a truth built "
                         "from three inequalities). A caller that takes 'parity' accepts that error at the call site.")
    LAST['inside_method'] = 'parity'
    return _inside_raw(M, Q, chunk)


def _inside_raw(M, Q, chunk=250_000, R=None):
    """Winding-style test: True where Q (k,3) lies inside the closed outward-oriented mesh M (several shells = union)."""
    V, F = _asmesh(M); Q = np.asarray(Q, float)
    nq = len(Q)
    if len(F) == 0 or nq == 0: return np.zeros(nq, bool)
    R = _rot() if R is None else R; Vr = V @ R.T; Qr = Q @ R.T
    P = Vr[F]; x, y, z = P[..., 0], P[..., 1], P[..., 2]
    d = (x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (x[:, 2] - x[:, 0]) * (y[:, 1] - y[:, 0])
    good = np.abs(d) > 1e-14 * max(1.0, float(np.abs(Vr).max()) ** 2)
    lox, hix, loy, hiy = x.min(1), x.max(1), y.min(1), y.max(1)
    ext = np.maximum(hix - lox, hiy - loy)
    h = max(float(np.median(ext[good])) if good.any() else 1.0, 1e-9)
    ox, oy = lox.min(), loy.min()
    i0 = np.floor((lox - ox) / h).astype(np.int64); i1 = np.floor((hix - ox) / h).astype(np.int64)
    j0 = np.floor((loy - oy) / h).astype(np.int64); j1 = np.floor((hiy - oy) / h).astype(np.int64)
    nx = int(i1.max()) + 4
    small = good & ((i1 - i0 + 1) <= 3) & ((j1 - j0 + 1) <= 3); big = np.nonzero(good & ~small)[0]
    ks, ids = [], []
    for dx in range(3):
        for dy in range(3):
            m = small & (i0 + dx <= i1) & (j0 + dy <= j1); w = np.nonzero(m)[0]
            ks.append((i0[w] + dx) + nx * (j0[w] + dy)); ids.append(w)
    ks = np.concatenate(ks); ids = np.concatenate(ids); o = np.argsort(ks, kind='stable'); ks, ids = ks[o], ids[o]
    qi = np.floor((Qr[:, 0] - ox) / h).astype(np.int64); qj = np.floor((Qr[:, 1] - oy) / h).astype(np.int64)
    qk = np.where((qi >= 0) & (qj >= 0) & (qi < nx) & (qj < 10 ** 6), qi + nx * qj, -1)
    acc = np.zeros(nq)

    def hits(q, t):
        x0, x1, x2 = x[t, 0], x[t, 1], x[t, 2]; y0, y1, y2 = y[t, 0], y[t, 1], y[t, 2]
        qx, qy, qz = Qr[q, 0], Qr[q, 1], Qr[q, 2]; dd = d[t]
        l1 = ((qx - x0) * (y2 - y0) - (x2 - x0) * (qy - y0)) / dd
        l2 = ((x1 - x0) * (qy - y0) - (qx - x0) * (y1 - y0)) / dd
        l0 = 1 - l1 - l2
        zh = l0 * z[t, 0] + l1 * z[t, 1] + l2 * z[t, 2]
        hit = (l0 > 0) & (l1 > 0) & (l2 > 0) & (zh > qz)
        np.add.at(acc, q[hit], np.sign(dd[hit]))
    s = np.searchsorted(ks, qk, 'left'); e = np.searchsorted(ks, qk, 'right'); cnt = np.where(qk >= 0, e - s, 0)
    c = np.cumsum(cnt); start = 0
    while start < nq:
        end = int(np.searchsorted(c, (c[start - 1] if start else 0) + chunk, 'right')); end = max(end, start + 1); end = min(end, nq)
        cc = cnt[start:end]; tot = int(cc.sum())
        if tot:
            q = np.repeat(np.arange(start, end), cc); off = np.arange(tot) - np.repeat(np.cumsum(cc) - cc, cc)
            hits(q, ids[np.repeat(s[start:end], cc) + off])
        start = end
    if len(big):
        step = max(1, int(chunk // len(big)))
        for a in range(0, nq, step):
            qs = np.arange(a, min(a + step, nq)); q = np.repeat(qs, len(big)); t = np.tile(big, len(qs)); hits(q, t)
    return acc > 0.5


# ----------------------------------------------------------------------------- splitting
def _clip(poly, n, p0, tol):
    d = (poly - p0) @ n
    fr, bk = [], []
    m = len(poly)
    for i in range(m):
        a = poly[i]; b = poly[(i + 1) % m]; da = d[i]; db = d[(i + 1) % m]
        sa = 1 if da > tol else (-1 if da < -tol else 0); sb = 1 if db > tol else (-1 if db < -tol else 0)
        if sa == 0: fr.append(a); bk.append(a)
        elif sa > 0: fr.append(a)
        else: bk.append(a)
        if sa * sb < 0:
            p = a + (b - a) * (da / (da - db)); fr.append(p); bk.append(p)
    return (np.array(fr) if len(fr) >= 3 else None), (np.array(bk) if len(bk) >= 3 else None)


def _poly_area2(p):
    a = p[1:-1] - p[0]; b = p[2:] - p[0]
    cx = a[:, 1] * b[:, 2] - a[:, 2] * b[:, 1]; cy = a[:, 2] * b[:, 0] - a[:, 0] * b[:, 2]; cz = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
    return float(np.sqrt(cx * cx + cy * cy + cz * cz).sum())


def _prefilter(PA, PB, ia, ib, nBv, MB, tol):
    """Vectorised: coplanar flag per pair, and keep only pairs whose triangle-wide chord overlaps the other triangle's prism
    (pieces lie inside the triangle, so a pair that fails here can never split any piece)."""
    TA = PA[ia]; n = nBv[ib]; p0 = PB[ib][:, 0]
    d = np.einsum('kij,kj->ki', TA - p0[:, None], n)
    cop = (np.abs(d) <= tol).all(1)
    cand = np.concatenate([TA, TA + (np.roll(TA, -1, 1) - TA) * (d / np.where(np.abs(d - np.roll(d, -1, 1)) < 1e-300, 1, d - np.roll(d, -1, 1)))[..., None]], axis=1)   # 3 vertices, 3 edge crossings
    onp = np.abs(d) <= tol
    cross = (d * np.roll(d, -1, 1) < 0) & ~onp & ~np.roll(onp, -1, 1)
    valid = np.concatenate([onp, cross], axis=1)
    has = valid.sum(1) >= 2
    first = np.argmax(valid, axis=1); P = cand[np.arange(len(ia)), first]
    dist = np.where(valid, ((cand - P[:, None]) ** 2).sum(2), -1.0); Q = cand[np.arange(len(ia)), np.argmax(dist, axis=1)]
    L = np.sqrt(((Q - P) ** 2).sum(1))
    lo = np.zeros(len(ia)); hi = np.ones(len(ia)); empty = np.zeros(len(ia), bool)
    for i in range(3):
        m = MB[ib][:, i]; q0 = PB[ib][:, i]
        f0 = ((P - q0) * m).sum(1); f1 = ((Q - q0) * m).sum(1); df = f1 - f0
        small = np.abs(df) < 1e-15
        empty |= small & (f0 < -tol)
        with np.errstate(divide='ignore', invalid='ignore'):
            t = (-tol - f0) / df
        lo = np.where(~small & (df > 0), np.maximum(lo, t), lo); hi = np.where(~small & (df < 0), np.minimum(hi, t), hi)
    keep = cop | (has & ~empty & ((hi - lo) * L > tol) & (L > tol))
    return keep, cop


def _split_pieces(PA, PB, ia, ib, tol):
    """Split every A triangle by the B triangles paired with it. Returns pieces (k,3,3), parent, tag (0 plain, +1/-1 coplanar same/opposite)."""
    nA = len(PA)
    nAv = np.cross(PA[:, 1] - PA[:, 0], PA[:, 2] - PA[:, 0]); nAv /= np.maximum(np.linalg.norm(nAv, axis=1, keepdims=True), 1e-300)
    nBv = np.cross(PB[:, 1] - PB[:, 0], PB[:, 2] - PB[:, 0]); nBv /= np.maximum(np.linalg.norm(nBv, axis=1, keepdims=True), 1e-300)
    E = np.roll(PB, -1, axis=1) - PB                                   # edges of B tris
    MB = np.cross(nBv[:, None, :], E); MB /= np.maximum(np.linalg.norm(MB, axis=2, keepdims=True), 1e-300)  # inward in-plane normals
    keep, cop = _prefilter(PA, PB, ia, ib, nBv, MB, tol)
    ia, ib, cop = ia[keep], ib[keep], cop[keep]
    touched = np.zeros(nA, bool); touched[ia] = True
    plain = np.nonzero(~touched)[0]
    out_t = [PA[plain]]; out_p = [plain]; out_g = [np.zeros(len(plain), np.int8)]
    order = np.argsort(ia, kind='stable'); ia_s, ib_s, cop_s = ia[order], ib[order], cop[order]
    ua, st = np.unique(ia_s, return_index=True); en = np.r_[st[1:], len(ia_s)]
    ot, op, og = [], [], []
    for a, s0, e0 in zip(ua, st, en):
        tri = PA[a]; polys = [tri]; co = []
        for t, iscop in zip(ib_s[s0:e0].tolist(), cop_s[s0:e0].tolist()):
            n = nBv[t]; p0 = PB[t, 0]
            if iscop:
                co.append(t)
                for i in range(3):
                    np_ = []
                    for poly in polys:
                        fr, bk = _clip(poly, MB[t, i], PB[t, i], tol)
                        if fr is not None and bk is not None and _poly_area2(fr) > tol * tol and _poly_area2(bk) > tol * tol: np_ += [fr, bk]
                        else: np_.append(poly)
                    polys = np_
                    if len(polys) > MAX_PIECES_PER_FACE:
                        raise SizeRefusal(
                            'bool1: REFUSED BEFORE THE PIECE LIST GREW WITHOUT BOUND - one face of the first operand has %d '
                            'coplanar partners in the second, and each coplanar partner splits every piece already cut, so the '
                            'piece count doubles per partner: %d pieces from one face after %d partners (limit %d per face). '
                            'That is what two caps in the SAME PLANE produce, and it is why a box unioned with a cylinder '
                            'whose end cap lies in the face plane of the box was killed at 1.9 GB instead of returning. The '
                            'allocation was NOT attempted. This is a DEGENERACY refusal, not a size limit: identify the '
                            'coplanar faces (they share a plane to the coplanarity tolerance) and remove the contact or '
                            'offset it, and the piece count falls back to the geometry. Set bool1.MAX_PIECES_PER_FACE to '
                            'raise the ceiling deliberately.' % (len(co), len(polys), len(co), MAX_PIECES_PER_FACE))
                continue
            np_ = []
            for poly in polys:
                dd = (poly - p0) @ n
                if dd.min() >= -tol or dd.max() <= tol: np_.append(poly); continue
                pts = []; m = len(poly)
                for i in range(m):
                    j = (i + 1) % m
                    if abs(dd[i]) <= tol: pts.append(poly[i])
                    elif dd[i] * dd[j] < 0 and abs(dd[j]) > tol: pts.append(poly[i] + (poly[j] - poly[i]) * (dd[i] / (dd[i] - dd[j])))
                if len(pts) < 2: np_.append(poly); continue
                P = pts[0]; Q = max(pts, key=lambda q: float(((q - P) ** 2).sum()))
                L = float(np.linalg.norm(Q - P))
                if L <= tol: np_.append(poly); continue
                lo, hi = 0.0, 1.0; empty = False
                for i in range(3):
                    f0 = float((P - PB[t, i]) @ MB[t, i]); f1 = float((Q - PB[t, i]) @ MB[t, i]); df = f1 - f0
                    if abs(df) < 1e-15:
                        if f0 < -tol: empty = True; break
                    elif df > 0: lo = max(lo, (-tol - f0) / df)
                    else: hi = min(hi, (-tol - f0) / df)
                if empty or (hi - lo) * L <= tol: np_.append(poly); continue
                fr, bk = _clip(poly, n, p0, tol)
                if fr is not None and bk is not None and _poly_area2(fr) > tol * tol and _poly_area2(bk) > tol * tol: np_ += [fr, bk]
                else: np_.append(poly)
            polys = np_
        for poly in polys:
            tag = 0
            c = poly.mean(0)
            for t in co:
                if abs((c - PB[t, 0]) @ nBv[t]) <= tol and all(float((c - PB[t, i]) @ MB[t, i]) >= -tol for i in range(3)):
                    tag = 1 if nAv[a] @ nBv[t] > 0 else -1; break
            for k in range(1, len(poly) - 1):
                tr = poly[[0, k, k + 1]]
                if np.linalg.norm(np.cross(tr[1] - tr[0], tr[2] - tr[0])) > tol * tol:
                    ot.append(tr); op.append(a); og.append(tag)
    if ot:
        out_t.append(np.array(ot)); out_p.append(np.array(op)); out_g.append(np.array(og, np.int8))
    return np.concatenate(out_t), np.concatenate(out_p), np.concatenate(out_g)


CONTAIN_ORACLE = 'material'   # 'material' = inside() with its own control; 'closure' = an orientation-free count whose only
                              # precondition is closure. The material control asks a point stepped inward from the largest face to read
                              # inside: true of a solid, FALSE of a cavity shell and false of a mesh with a hole. Measured 7:35 PM on
                              # shade1_building's 27-boundary result: _classify dies there, which blocks studying the very bodies the
                              # boolean produces when it fails. Set by measurement, never by preference.


def contains(M, Q, method='parity'):
    """CONTAINMENT IS A COUNT, NOT A SIGN (main, 7:10 PM): True where Q lies inside the closed surface M, asked without any view on
    winding and with closure as the only precondition.

    Two checks, both orientation-free and both true of any closed surface: a point translated three mesh diameters away must read
    OUTSIDE, and the same point must get the same answer when the query is made from a second direction. Winding is not consulted,
    because whether a shell is outward is a separate fact and, in the caller this exists for, it is the fact being decided.
    """
    V, F = _asmesh(M); Q = np.asarray(Q, float)
    if len(F) == 0 or len(Q) == 0: return np.zeros(len(Q), bool)
    d = float(np.linalg.norm(V.max(0) - V.min(0))) or 1.0
    for k, axis in enumerate((np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0]))):
        far = Q + 3.0 * d * axis
        if bool(inside(M, far, method=method, control=False).any()):
            raise InsideUncontrolled('bool1.contains: UNCONTROLLED - a query point translated %.6g m (3 mesh diameters) along %s reads '
                                     'as INSIDE a surface it is outside of; the surface is not closed, so no count from it is a '
                                     'measurement' % (3.0 * d, 'xyz'[k]))
    a = inside(M, Q, method=method, control=False)
    b = inside(M, Q + 1e-3 * d * np.array([0.0, 0.0, 1.0]), method=method, control=False)
    n = int((a != b).sum())
    if n:
        LAST['contains_unstable'] = n
    return a


def _classify(PA, PB_mesh, tris, tag):
    """in/out for untagged pieces by ray cast against B."""
    c = tris.mean(1)
    ins = np.zeros(len(tris), bool)
    w = np.nonzero(tag == 0)[0]
    if len(w):
        ins[w] = (inside(PB_mesh, c[w], method='parity') if CONTAIN_ORACLE == 'material'
                  else contains(PB_mesh, c[w]))
    return ins


# ----------------------------------------------------------------------------- cleanup
def _defect_counts(F):
    """boundary edges and non-manifold edges, as counts, for the pass transaction's accept/reject test."""
    if len(F) == 0: return 0, 0
    e = np.sort(F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), axis=1)
    _, cnt = np.unique(e, axis=0, return_counts=True)
    return int((cnt == 1).sum()), int((cnt > 2).sum())


def _class_counts(V, F, tol, label='', factors=(0.1, 1.0, 10.0), quiet=False):
    """DIAGNOSTIC, never used to decide anything: classify every open edge of (V,F) by its collinear partner, at several tolerances.

    Why three tolerances (main, 2:54 AM): a class count that moves when the tolerance moves is an instrument choosing its own answer,
    and the cheapest guard is to print the count at 0.1x, 1x and 10x every time. Measured 2:54 AM on the 65-face splitter case: the
    count of open edges with a collinear overlapping partner was 8 of 18 at all three settings, which is what a count that is not
    tolerance-driven looks like.

    Classes per open edge: an edge is not its own partner; coincident ends are allowed, because a pair that shares one endpoint is the
    commonest T-junction there is and a strict-inequality bucket puts it in the wrong class (measured 2:52 AM).
    Returns {factor: {class: count}} and prints one line per factor unless quiet.
    """
    d = F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2); u = np.sort(d, axis=1)
    key = u[:, 0].astype(np.int64) * len(V) + u[:, 1]
    uk, inv, cnt = np.unique(key, return_inverse=True, return_counts=True)
    ukp = np.stack([uk // len(V), uk % len(V)], axis=1)
    opidx = np.nonzero(cnt == 1)[0]
    if len(opidx) == 0:
        return {f: {} for f in factors}
    C = V[ukp[:, 0]]; D = V[ukp[:, 1]]
    eps = 1e-12 * max(1.0, float(np.linalg.norm(V.max(0) - V.min(0))))
    # THE ONLY PATH TO A CLASS COUNT (main, 3:00 AM). The classifier is a CLOSURE, not a module-level function: a bespoke loop
    # cannot import it, so counting classes any other way means reimplementing this, and a reimplementation is visible in a diff.
    # That is cheaper than a policy nobody can enforce. Do not hoist it to module scope.
    def _tally_at(lt):
        tally = {}
        for oi in opidx:
            a, b = ukp[oi]
            A_, B_ = V[a], V[b]; ab = B_ - A_; Ln = float(np.linalg.norm(ab))
            if Ln <= 0: continue
            uu = ab / Ln
            v1 = C - A_; v2 = D - A_
            d1 = np.linalg.norm(v1 - (v1 @ uu)[:, None] * uu, axis=1)
            d2 = np.linalg.norm(v2 - (v2 @ uu)[:, None] * uu, axis=1)
            m = (d1 < lt) & (d2 < lt); m[oi] = False
            if not m.any():
                tally['no collinear partner'] = tally.get('no collinear partner', 0) + 1; continue
            t1 = v1 @ uu; t2 = v2 @ uu; lo = np.minimum(t1, t2); hi = np.maximum(t1, t2)
            ov = m & (lo < Ln - eps) & (hi > eps)
            if not ov.any():
                tally['collinear, no overlap'] = tally.get('collinear, no overlap', 0) + 1; continue
            lo2 = lo[ov]; hi2 = hi[ov]
            sup = bool(((lo2 <= eps) & (hi2 >= Ln - eps)).any())
            sub = bool(((lo2 >= -eps) & (hi2 <= Ln + eps)).any())
            if sup and sub: k = 'coincident span'
            elif sup: k = 'this edge inside the partner'
            elif sub: k = 'partner inside this edge (tip)'
            else: k = 'true mutual overshoot'
            tally[k] = tally.get(k, 0) + 1
        return tally

    out = {}
    for fac in factors:
        tally = _tally_at(tol * fac)
        out[fac] = tally
        if not quiet:
            print('bool1: _class_counts %s tol %.3e (x%g): %d open half-edge(s); %s'
                  % (label, tol * fac, fac, len(opidx), ', '.join('%s %d' % (k, tally[k]) for k in sorted(tally, key=lambda x: -tally[x]))),
                  file=__import__('sys').stderr)
    return out


def _delivered(V, F, tol):
    """The body as the cleanup will actually deliver it: faces at or below tol^2 * 0.01 are dropped, exactly as the
    post-repair area filter in _cleanup drops them. A pass must be judged on this body, not on the raw candidate, because a
    boundary gain that exists only through faces the cleanup will delete is not a gain - it is a hole that has been moved and
    will be reopened (main, 1:05 AM; measured on the pass-through cut: the repair closed 33 boundary edges to 33 and the area
    filter then reopened 12 of them, 33 -> 45)."""
    if len(F) == 0: return F
    p = V[F]
    # TRUE AREA, NOT THE PARALLELOGRAM (measured 5:47 AM). Without the half this compares twice each face's area against a threshold
    # that is an area, so it kept every face down to half the intended size: the pipeline was delivering debris it was designed to
    # drop. Measured with the comparison made both ways on one tree, perm and stack, in the log entry of 5:50 AM.
    ar = 0.5 * np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1)
    return F[ar > tol * tol * 0.01]


def _tri_overlap_area(V, t1, t2, tol):
    """Area of the intersection of two coplanar triangles: Sutherland-Hodgman, clipping t1's polygon against t2's three
    half-planes in a 2D basis taken from t2. Zero when they are not coplanar within tol. This is the COVERAGE measure: a piece
    that overshoots a face by a rounding hair still covers it, where a strict all-vertices-inside test calls it a miss and turns a
    near-tie into a category (measured 3:41 AM: face (336, 974, 342) was covered to 100.02 per cent of its own measure and read as
    untiled). tol is used as the 2D side threshold as well; it is a diagnostic number, not a decision."""
    q = V[np.asarray(t2, np.int64)]; t = V[np.asarray(t1, np.int64)]
    nq = np.cross(q[1] - q[0], q[2] - q[0]); nl = float(np.linalg.norm(nq))
    if nl <= 0.0: return 0.0
    nh = nq / nl
    if (np.abs((t - q[0]) @ nh) > tol).any(): return 0.0
    u = q[1] - q[0]; lu = float(np.linalg.norm(u))
    if lu <= 0.0: return 0.0
    u = u / lu; w = np.cross(nh, u)
    q2 = np.stack([(q - q[0]) @ u, (q - q[0]) @ w], -1)
    if (q2[1, 0] - q2[0, 0]) * (q2[2, 1] - q2[0, 1]) - (q2[1, 1] - q2[0, 1]) * (q2[2, 0] - q2[0, 0]) < 0: q2 = q2[::-1]
    # THE SIDE THRESHOLD IS ZERO, NOT tol (measured 3:48 AM). Using the pass's tol as the half-plane threshold makes the clip
    # meaningless whenever the face is small compared with tol: on fin's slivers (measure 3.886e-09, tol about 4e-05) every piece
    # passed every half-plane and "coverage" came out at 3.357e-06 - 860 times the face's own measure - which then exempted the
    # loss. The clipping is exact float arithmetic; tol belongs to the coplanarity test above and nowhere else.
    pts = list(np.stack([(t - q[0]) @ u, (t - q[0]) @ w], -1))
    for k in range(3):
        if not pts: return 0.0
        a = q2[k]; b = q2[(k + 1) % 3]
        out = []
        for i in range(len(pts)):
            pt = pts[i]; rt = pts[(i + 1) % len(pts)]
            sp = (b[0] - a[0]) * (pt[1] - a[1]) - (b[1] - a[1]) * (pt[0] - a[0])
            sr = (b[0] - a[0]) * (rt[1] - a[1]) - (b[1] - a[1]) * (rt[0] - a[0])
            if sp >= 0.0: out.append(pt)
            if (sp > 0.0 and sr < 0.0) or (sp < 0.0 and sr > 0.0):
                out.append(pt + (sp / (sp - sr)) * (rt - pt))
        pts = out
    if len(pts) < 3: return 0.0
    P = np.asarray(pts); x = P[:, 0]; y = P[:, 1]
    return 0.5 * abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))


def _piece_in_face(V, tri, face, tol):
    """True when all three vertices of `tri` lie in the plane of `face` and inside its triangle, both within the pass's tol.
    One instrument, two uses: a piece inside a face that SURVIVED is an overlap, and a before face covered by added pieces is a
    tiling. No chosen number: plane and barycentric signs at tol, which the pass already runs at."""
    q = V[np.asarray(face, np.int64)]; t = V[np.asarray(tri, np.int64)]
    nq = np.cross(q[1] - q[0], q[2] - q[0]); nl = float(np.linalg.norm(nq))
    if nl <= 0.0: return False
    nh = nq / nl
    if (np.abs((t - q[0]) @ nh) > tol).any(): return False
    u = q[1] - q[0]; lu = float(np.linalg.norm(u))
    if lu <= 0.0: return False
    u = u / lu; w = np.cross(nh, u)
    q2 = np.stack([(q - q[0]) @ u, (q - q[0]) @ w], -1)
    t2 = np.stack([(t - q[0]) @ u, (t - q[0]) @ w], -1)
    S = np.stack([(q2[(k + 1) % 3, 0] - q2[k, 0]) * (t2[:, 1] - q2[k, 1])
                  - (q2[(k + 1) % 3, 1] - q2[k, 1]) * (t2[:, 0] - q2[k, 0]) for k in range(3)], -1)
    return bool((((S >= -tol).all(1)) | ((S <= tol).all(1))).all())


def _residue_cannot_veto(tr, V, tol, st):
    """RULE, STATED BEFORE IT IS APPLIED (main, 7:28 AM). A piece may not veto another piece on the strength of one shared directed
    edge when its own HEIGHT above that edge is below the weld tolerance AND it lies in the refused piece's plane - that is, when it
    is a residue inside the piece it vetoes rather than a neighbour beside it. THE RESIDUE'S DESTINATION, named: it is REMOVED from
    the pass and the refused piece is PLACED IN ITS PLACE. The residue's whole area lies inside the refused piece's region (the two
    are coplanar and on the same side of the shared edge, which is why the directed edge repeats), so the region keeps exactly one
    cover, the full-size one, and nothing is left uncovered by the swap. Where the two are NOT coplanar, or the residue's height is at
    or above wtol, the veto STANDS: the rule only removes a veto where the residue is inside the piece it vetoes, and it never removes
    a veto held by a piece that is really beside the refused one."""
    _ds = [(int(tr[_i]), int(tr[(_i + 1) % 3])) for _i in range(3)]
    _tr = os.environ.get('RT_TRACE')
    _p = lambda _i: np.asarray(V[_i], float)
    _A, _B, _C = _p(int(tr[0])), _p(int(tr[1])), _p(int(tr[2]))
    _n = np.cross(_B - _A, _C - _A); _nl = float(np.linalg.norm(_n))
    if _nl <= 0: return False
    _n = _n / _nl
    for _de in _ds:
        if _de not in st['newdir']: continue
        _src = st['newdirsrc'].get(_de)
        if _src is None: continue
        _m = tuple(int(x) for x in _src[1])
        mk = (min(_m), int(np.median(_m)), max(_m))
        pos = st['newpos'].get(mk)
        if pos is None: continue
        _a, _b = _p(int(_de[0])), _p(int(_de[1]))
        _L = float(np.linalg.norm(_b - _a))
        if _L <= 0: continue
        _ap = [int(x) for x in _m if int(x) not in (int(_de[0]), int(_de[1]))]
        if len(_ap) != 1: continue
        _D = _p(_ap[0])
        _area = 0.5 * float(np.linalg.norm(np.cross(_b - _a, _D - _a)))
        _h = 2.0 * _area / _L                       # the residue's own height above the edge it shares
        _off = abs(float(np.dot(_D - _a, _n)))      # out of the refused piece's plane
        if _tr: print('RTV residue=%s h=%.3e offplane=%.3e tol=%.3e area=%.3e %s' % (_m, _h, _off, tol, _area,
                     'VETO REMOVED' if (_h < tol and _off < tol) else 'veto stands'), flush=True)
        if not (_h < tol and _off < tol): continue
        k = (int(tr[0]), int(tr[1]), int(tr[2])); k = (min(k), int(np.median(k)), max(k))
        if k in st['newk']: continue
        _e = [(_m[_i], _m[(_i + 1) % 3]) for _i in range(3)]
        _held = {}
        for _ee in _e:
            if st['newdirsrc'].get(_ee) == _src:
                _held[_ee] = st['newdirsrc'].pop(_ee); st['newdir'].discard(_ee)
        st['newk'].discard(mk)
        _te = [(int(tr[_i]), int(tr[(_i + 1) % 3])) for _i in range(3)]
        if any(_ee in st['newdir'] for _ee in _te):
            for _ee, _v in _held.items(): st['newdir'].add(_ee); st['newdirsrc'][_ee] = _v
            st['newk'].add(mk)
            if _tr: print('RTV declined: refused piece collides elsewhere', flush=True)
            continue
        # THE PROMOTED PIECE HAS TO SIT IN THE RESIDUE'S PLACE, NOT ACROSS A NEIGHBOUR (7:33 AM). Removing a veto and placing the
        # refused piece is only the rule if the placed piece covers the residue's region; a key or directed-edge clash does not test
        # that, and the 70-edge order at 7:29 AM is what a piece landing across its neighbours looks like. Coverage measure, not a
        # category: the overlap area against every edge-adjacent piece, refused above the delivery threshold.
        _ov = 0.0; _ovp = None
        for _ee in _te:
            for _q in (_ee, (_ee[1], _ee[0])):
                _s2 = st['newdirsrc'].get(_q)
                if _s2 is None or tuple(_s2[1]) == tuple(int(x) for x in tr): continue
                _a = _tri_overlap_area(V, tuple(int(x) for x in tr), _s2[1], tol)
                if _a > _ov: _ov, _ovp = _a, _s2[1]
        if _ov > tol * tol * 0.01:
            for _ee, _v in _held.items(): st['newdir'].add(_ee); st['newdirsrc'][_ee] = _v
            st['newk'].add(mk)
            try:
                _c2 = float(_tri_overlap_area(V, _m, tuple(int(x) for x in tr), tol)) / max(_area, 1e-300)
            except Exception:
                _c2 = -1.0
            RES_SITES.append(dict(res=tuple(int(x) for x in _m), pro=tuple(int(x) for x in tr), area=float(_area),
                                  cov=_c2, accepted=False, centroid=np.asarray(V[np.asarray(_m, np.int64)], float).mean(axis=0),
                                  pro_centroid=np.asarray(V[np.asarray(tuple(int(x) for x in tr), np.int64)], float).mean(axis=0),
                                  res_v=[tuple(map(float, V[int(x)])) for x in _m],
                                  pro_v=[tuple(map(float, V[int(x)])) for x in tr]))
            if _tr: print('RTV declined: promoted piece overlaps %s by %.3e (threshold %.3e), coverage %.6f' % (_ovp, _ov, tol * tol * 0.01, _c2), flush=True)
            continue
        st['new'][pos] = tuple(int(x) for x in tr)
        st['newk'].add(k); st['newsrc'][k] = (_src[0], tuple(int(x) for x in tr))
        for _ee in _te:
            st['newdir'].add(_ee); st['newdirsrc'][_ee] = (_src[0], tuple(int(x) for x in tr))
        st['newpos'][k] = pos; st['newpos'].pop(mk, None)
        _c = 0.0
        try:
            _c = float(_tri_overlap_area(V, _m, tuple(int(x) for x in tr), tol)) / max(_area, 1e-300)
        except Exception:
            _c = -1.0
        RES_SITES.append(dict(res=tuple(int(x) for x in _m), pro=tuple(int(x) for x in tr), area=float(_area),
                              cov=_c, accepted=True, centroid=np.asarray(V[np.asarray(_m, np.int64)], float).mean(axis=0),
                              pro_centroid=np.asarray(V[np.asarray(tuple(int(x) for x in tr), np.int64)], float).mean(axis=0),
                              res_v=[tuple(map(float, V[int(x)])) for x in _m],
                              pro_v=[tuple(map(float, V[int(x)])) for x in tr]))
        if _tr: print('RTV placed %s where residue %s was (coverage %.6f)' % (tuple(int(x) for x in tr), _m, _c), flush=True)
        return True
    return False


def _retriangulate_pair(tr, st):
    """LOCAL RETRIANGULATION OF A REFUSED PAIR (main, 7:15 AM). A piece refused by the `dupe_directed_edge` clause collided on ONE
    directed edge with a piece this pass already added. Those two triangles share that edge and lie on opposite sides of it, so
    together they are a quadrilateral, and the collision exists only because the shared edge is the diagonal. Retriangulating the quad
    along its OTHER diagonal covers exactly the same region with two triangles that do not use the shared directed edge, so the patch
    is placed and nothing is invented: every vertex used is already in the two pieces. Measured at 6:10 AM: the refused piece was
    (387, 380, 376) at 2.357716305307e-06, coplanar with its face to 1e-18 and inside it to 4e-4 barycentric, vetoed by the sliver
    (387, 380, 386) at 1.083452234792e-09 sharing the directed edge (387, 380).

    The colliding piece's own entries have to leave the pass sets BEFORE the replacement is checked: two of the replacement's three
    edges per side ARE the colliding piece's edges (b->d and d->a below), so checking against the unmodified sets rejects every
    replacement for a reason the replacement itself removes. Measured 7:17 AM: with that ordering bug all 154 refusals in perm were
    declined (122 directed-edge clashes, 46 key clashes)."""
    _ds = [(int(tr[_i]), int(tr[(_i + 1) % 3])) for _i in range(3)]
    _tr = os.environ.get('RT_TRACE')
    for _de in _ds:
        if _de not in st['newdir']: continue
        _src = st['newdirsrc'].get(_de)
        if _src is None: continue
        a, b = int(_de[0]), int(_de[1])
        _c = [int(x) for x in tr if int(x) not in (a, b)]
        _d = [int(x) for x in _src[1] if int(x) not in (a, b)]
        if len(_c) != 1 or len(_d) != 1: continue
        c, d = _c[0], _d[0]
        if len({a, b, c, d}) < 4: continue                    # a quad needs four distinct vertices
        _m = tuple(int(x) for x in _src[1])
        mk = (min(_m), int(np.median(_m)), max(_m))
        pos = st['newpos'].get(mk)
        if pos is None: continue
        t1 = (c, b, d); t2 = (c, d, a)
        k1 = (min(t1), int(np.median(t1)), max(t1)); k2 = (min(t2), int(np.median(t2)), max(t2))
        _me = [(_m[_i], _m[(_i + 1) % 3]) for _i in range(3)]
        _held = {}
        for _e in _me:
            if st['newdirsrc'].get(_e) == _src:
                _held[_e] = st['newdirsrc'].pop(_e)
                st['newdir'].discard(_e)
        st['newk'].discard(mk)
        _e1 = [(t1[_i], t1[(_i + 1) % 3]) for _i in range(3)]
        _e2 = [(t2[_i], t2[(_i + 1) % 3]) for _i in range(3)]
        if k1 in st['newk'] or k2 in st['newk'] or any(_e in st['newdir'] for _e in _e1 + _e2):
            for _e, _v in _held.items():
                st['newdir'].add(_e); st['newdirsrc'][_e] = _v
            st['newk'].add(mk)
            if _tr: print('RTD clash %s %s' % (t1, t2), flush=True)
            continue
        st['new'][pos] = t1
        st['new'].append(t2); st['new_face'].append(st['new_face'][pos])
        for _k2, _t2 in ((k1, t1), (k2, t2)):
            st['newk'].add(_k2); st['newsrc'][_k2] = (_src[0], _t2)
            for _e in [(_t2[_i], _t2[(_i + 1) % 3]) for _i in range(3)]:
                st['newdir'].add(_e); st['newdirsrc'][_e] = (_src[0], _t2)
        st['newpos'][k1] = pos; st['newpos'][k2] = len(st['new']) - 1; st['newpos'].pop(mk, None)
        if _tr:
            _V = st.get('V')
            if _V is not None:
                _p = lambda _i: np.asarray(_V[_i], float)
                _A, _B, _C, _D = _p(a), _p(b), _p(c), _p(d)
                _n = np.cross(_B - _A, _C - _A); _n = _n / max(float(np.linalg.norm(_n)), 1e-300)
                _w = _B - _A; _w = _w / max(float(np.linalg.norm(_w)), 1e-300)
                _ne = np.cross(_n, _w)                     # in-plane perpendicular to the shared edge
                _sc = float(np.dot(_C - _A, _ne)); _sd = float(np.dot(_D - _A, _ne))
                _a1 = 0.5 * float(np.dot(np.cross(_B - _C, _D - _C), _n))
                _a2 = 0.5 * float(np.dot(np.cross(_D - _C, _A - _C), _n))
                _am = 0.5 * float(np.dot(np.cross(_B - _A, _D - _A), _n))
                _ar = 0.5 * float(np.dot(np.cross(_B - _A, _C - _A), _n))
                print('RTQ piece=%s pair=%s sides=%.3e/%.3e area_refused=%.6e area_pair=%.6e repl=%.6e/%.6e'
                      % (tuple(int(x) for x in tr), _m, _sc, _sd, abs(_ar), abs(_am), _a1, _a2), flush=True)
            print('RT ok %s -> %s %s' % (tr, t1, t2), flush=True)
        return True
    return False


REFUSED_SITES = []  # 8:31 AM, the register check: (face key, refused piece, centroid) per refusal in the pass now running
DECISIONS = []      # 8:29 AM, the cascade instrument: (round, face centroid rounded to 1e-6, 'add'|'refuse') per decision
RES_SITES = []      # 8:22 AM, the attribution instrument: one record per residue swap attempt in the pass now running
RES_REPORT = []     # one record per pass that left open edges or made swap attempts


def _fix_tjunctions(V, F, tol, rounds=6, side=None, other=None):
    F = F.copy()
    del RES_SITES[:]; del REFUSED_SITES[:]            # the attribution and the refusal check are per pass; nothing carries over
    # A PASS THAT GIVES UP MUST SAY SO (main, 2:17 AM). The loop used to leave through the same `break` for a closed body and for one
    # still carrying open edges, so the caller could not tell "nothing to do" from "gave up" - the same shape as a gate line that is
    # silent both on success and on not-running. Measured 2:18 AM: on the 360207-face pass-through body the pass took 225 open
    # half-edges to 63 in round 1, then found nothing in rounds 2-14 and returned 63 open edges with no error and no count.
    # This is a reporting change only: no coordinate, no tolerance, no split decision moves, and the geometry is identical before and after.
    _tj = dict(examined=0, splits=0, rounds_used=0, open_before=None, open_after=None, exit='rounds-exhausted')
    _owed = {}                                   # undirected edge -> the refusal that removed it (EDGE_DEBT_REGISTER)
    new = []; new_face = []; _pieces_all = []   # carried across rounds: a face lost in round 2 may be tiled by a piece round 1 added
    _losses = []; _losses_committed = []   # losses are recorded mid-loop and DECIDED at pass end, against the committed body
    _Apass0 = 0.5 * float(np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1).sum()) if len(F) else 0.0
    _F0 = F.copy(); _F0row = {tuple(sorted(int(x) for x in t)): i for i, t in enumerate(F)}   # the pass's own input, kept for the full accounting
    for _rd in range(rounds):
        d = F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2); u = np.sort(d, axis=1)
        key = u[:, 0].astype(np.int64) * len(V) + u[:, 1]
        uk, inv, cnt = np.unique(key, return_inverse=True, return_counts=True)
        bnd = np.nonzero(cnt[inv] == 1)[0]                           # half-edge slots on boundary edges
        if _tj['open_before'] is None: _tj['open_before'] = int(len(bnd))
        _tj['examined'] += int(len(bnd)); _tj['rounds_used'] += 1
        if len(bnd) == 0:
            _tj['exit'] = 'closed'; break
        bv = np.unique(d[bnd]); tree = cKDTree(V[bv])
        ea, eb = d[bnd, 0], d[bnd, 1]
        mid = (V[ea] + V[eb]) / 2; rad = np.linalg.norm(V[eb] - V[ea], axis=1) / 2 + tol
        splits = {}                                                  # face -> list of (edge local idx, vertex)
        found = 0
        for k in range(len(bnd)):
            cand = tree.query_ball_point(mid[k], rad[k])
            if not cand: continue
            a, b = V[ea[k]], V[eb[k]]; ab = b - a; L2 = float(ab @ ab)
            for ci in cand:
                v = bv[ci]
                if v == ea[k] or v == eb[k]: continue
                t = float((V[v] - a) @ ab) / L2
                if t <= 1e-9 or t >= 1 - 1e-9: continue
                if np.linalg.norm(V[v] - (a + t * ab)) <= tol:
                    splits.setdefault(int(bnd[k] // 3), []).append((int(bnd[k] % 3), int(v), t)); found += 1
        _tj['splits'] += int(found)
        if not found:
            _tj['exit'] = 'no-splits-found'; break
        keep = np.ones(len(F), bool); _pieces_all.extend(new); new = []; new_face = []; _losses = []
        _kid = np.nonzero(keep)[0]; _BP = V[F[_kid]] if len(_kid) else np.zeros((0, 3, 3)); _Blo = _BP.min(1) if len(_BP) else None; _Bhi = _BP.max(1) if len(_BP) else None   # _kid hoisted with the boxes: keep changes during the round (drops), so re-deriving it per face would misalign index and box   # the kept faces' coordinates and boxes, hoisted once per round: the coverage test below runs per lost face and must not rebuild them   # new_face: the face each entry of `new` was cut from, so the pieces a single face contributed can be identified and rolled back together; _pieces_all: every piece any earlier round of this pass added, so a tiling partner from an earlier round is in scope
        for f in splits: keep[f] = False
        # A SPLIT MUST NOT EMIT A TRIANGLE THAT ALREADY EXISTS. Measured 6:09 PM: this function took the 2 over-used edges the weld leaves
        # and produced 104, every one a same-direction doubling, and the duplicate-triple filter downstream then deleted BOTH copies of
        # the identical triples it emitted, turning a doubled face into a hole (45 faces removed, 49 boundary edges left beside the 37
        # over-used ones). The check is index-level, against the faces that are staying plus the ones already added in this round: no
        # coordinate moves, and the downstream filter has nothing left to delete.
        # A COLLISION WITH AN EXISTING FACE IS A DECISION; A COLLISION WITH A PIECE THIS PASS ALREADY ADDED IS A DUPLICATE.
        # Measured 6:20 PM on a constructed control: the earlier guard tested every kept face, so any split triangle touching an
        # existing face was classed a duplicate and skipped before the classification could run. The drop branch was unreachable
        # for every input and _replaced was structurally 0 - a zero that was never a measurement. The two sets are now separate:
        # _orig_* are the faces that were already on the surface (collision -> classify), _new* are the pieces added in this pass
        # (collision -> duplicate, refuse, nothing to decide).
        _have = set(); _dir = set(); _by_key = {}; _by_dir = {}; _drop = set(); _replaced = 0
        for _fi in np.nonzero(keep)[0]:
            _tr = F[_fi]
            _kk = (int(min(_tr)), int(np.median(_tr)), int(max(_tr)))
            _have.add(_kk); _by_key.setdefault(_kk, int(_fi))
            for _i in range(3):
                _de = (int(_tr[_i]), int(_tr[(_i + 1) % 3])); _dir.add(_de); _by_dir.setdefault(_de, int(_fi))
        _orig_key, _orig_dir = dict(_by_key), dict(_by_dir)
        _newk, _newdir = set(), set(); _newsrc = {}; _newdirsrc = {}
        _newpos = {}                                          # key -> position in `new`, so a refused pair's committed piece can be replaced in place
        _ecnt = {}
        for _fi in np.nonzero(keep)[0]:
            _tr = F[_fi]
            for _i in range(3):
                _u = (min(int(_tr[_i]), int(_tr[(_i + 1) % 3])), max(int(_tr[_i]), int(_tr[(_i + 1) % 3])))
                _ecnt[_u] = _ecnt.get(_u, 0) + 1
        _skipped = 0
        for f, lst in splits.items():
            tris = [tuple(F[f])]
            _drops_f = []                                        # existing faces this face's pieces displaced, so a refusal can put them back
            for _e, v, _t in lst:
                for ti, tr in enumerate(tris):
                    done = False
                    for i in range(3):
                        a, b, c = tr[i], tr[(i + 1) % 3], tr[(i + 2) % 3]
                        pa, pb = V[a], V[b]; ab = pb - pa; t = float((V[v] - pa) @ ab) / float(ab @ ab)
                        if 1e-9 < t < 1 - 1e-9 and np.linalg.norm(V[v] - (pa + t * ab)) <= tol and v not in tr:
                            tris[ti] = (a, v, c); tris.append((v, b, c)); done = True; break
                    if done: break
            _refused = False; _new_mark = len(new)
            _why_f = []                                          # every refusal this face collected, in order (an exemption reads the list, not the last word)
            if DEGENERATE_PIECES_NOT_ADDED:
                # A PIECE WITH NO AREA IS NOT ADDED (main, 06:47). The producer was measured first, as asked: _split_pieces emits no
                # degenerate piece on any of the three bodies (lamp seam 23,692 pieces, min area 1.566e-10 mm2 against tol^2 6.3e-14;
                # perm operand 4,258 pieces, min 6.917e-14 m2 against 2.3e-19; spiral stair 620, min 9.471e-08). So the 2.002e-14 mm2
                # piece that vetoed the seam patch is manufactured HERE, by this pass's own splitting. It covers no area, so dropping it
                # changes the surface by nothing; what it changes is that a phantom can no longer hold a directed edge against a real
                # patch, and the body no longer carries a zero-area face. The clause itself is untouched.
                _keep_tris = []
                for _tr in tris:
                    _a0 = np.asarray(_tr, np.int64)
                    _ar0 = 0.5 * float(np.linalg.norm(np.cross(V[_a0[1]] - V[_a0[0]], V[_a0[2]] - V[_a0[0]])))
                    if _ar0 <= max(1e-12, tol * tol):
                        FIX_LAST.setdefault('degenerate_pieces_not_added', []).append(dict(piece=tuple(int(x) for x in _tr), area=_ar0,
                            xyz=V[np.asarray(_tr, np.int64)].tolist(), face=tuple(int(x) for x in F[f])))
                    else:
                        _keep_tris.append(_tr)
                tris = _keep_tris
            for tr in tris:
                _k = (int(min(tr)), int(np.median(tr)), int(max(tr)))
                _ds = [(int(tr[_i]), int(tr[(_i + 1) % 3])) for _i in range(3)]
                # THE OBJECT A GUARD MATCHES ON MUST BE THE OBJECT IT NAMES (main, 6:38 PM). This test named a triangle and matched a
                # single directed edge, so every split that shared an edge with a piece already added in this pass - which is every
                # neighbour in a fan around a split vertex - was refused as a duplicate of a triangle that was not a duplicate of
                # anything. Measured 6:37 PM: 424 refusals on the tower pair, all ten sampled through the edge clause, none through
                # the key clause; the pass could not close a fan and the last four rungs added nothing. Now it compares the whole
                # oriented triangle: same three vertex ids, same winding. That is STRICTER about real duplicates and correct about fans.
                # REVERTED (main, 6:54 PM). The narrowing below (exact triangle plus an edge-count-of-two constraint) was measured on the
                # tower pair as IDENTICAL to this test and on two other bodies as catastrophic: the perm test's operand went from 6 open
                # boundary edges at f246633 to 960 with the narrowing, and the spiral stair's newel/tread union from 6 to 32. A guard
                # change that costs 954 edges on a body the audit did not cover is not a guard. The original directed-edge clause is
                # restored verbatim, and what survives of the reading is only this: THE CLAUSE DOES REAL WORK AND NOBODY HAS YET
                # MEASURED WHICH CONSTRAINT IT STANDS IN FOR. Do not narrow it again without a body where this test fails and the
                # narrowing does not.
                _clause = 'key' if _k in _newk else ('directed_edge' if any(_de in _newdir for _de in _ds) else None)
                if _clause == 'directed_edge' and DEGENERATE_PARTNER_CANNOT_VETO:
                    # A PARTNER WITH NO AREA CANNOT HOLD AN EDGE (main, 06:27). Measured on the curved-seam fixture: the patch that
                    # closes the hole, (657,402,774) at 3.928e-02 mm2, was refused because a piece already added in this pass held one
                    # of its directed edges - and that piece, (774,400,402), measures 2.002e-14 mm2: three nearly collinear points. The
                    # clause exists to stop a doubled face, and a piece whose area is below the weld tolerance's own square is not a
                    # face. Its directed edges leave the veto sets (the piece itself stays in the body, untouched) and the piece is
                    # judged again. This is conditioned on the partner, never on narrowing the clause: the record in this function says
                    # narrowing it cost 954 boundary edges on the perm-test operand and 26 on the spiral stair.
                    for _de in _ds:
                        _mm1 = _newdirsrc.get(_de)
                        if _mm1 is None: continue
                        _pt1 = np.asarray(_mm1[1], np.int64)
                        _pa1 = 0.5 * float(np.linalg.norm(np.cross(V[_pt1[1]] - V[_pt1[0]], V[_pt1[2]] - V[_pt1[0]])))
                        if _pa1 <= max(1e-12, tol * tol):
                            for _i4 in range(3):
                                _dd = (int(_mm1[1][_i4]), int(_mm1[1][(_i4 + 1) % 3]))
                                _newdir.discard(_dd); _newdirsrc.pop(_dd, None)
                            FIX_LAST.setdefault('degenerate_partners', []).append(
                                dict(piece=tuple(int(x) for x in _mm1[1]), area=_pa1, refused=tuple(int(x) for x in tr), edge=_de))
                    _clause = 'key' if _k in _newk else ('directed_edge' if any(_de in _newdir for _de in _ds) else None)
                if _clause is not None:
                    if SUB_WTOL_RESIDUE_CANNOT_VETO and _clause == 'directed_edge':
                        if _residue_cannot_veto(tr, V, tol, dict(newk=_newk, newdir=_newdir, newsrc=_newsrc,
                                                                 newdirsrc=_newdirsrc, newpos=_newpos, new=new)):
                            FIX_LAST.setdefault('residue_vetoes_removed', []).append(
                                dict(face=tuple(int(x) for x in F[f]), piece=tuple(int(x) for x in tr)))
                            continue
                    if os.environ.get('RT_TRACE'):
                        print('RT clause=%s face=%s piece=%s ndir=%d' % (_clause, tuple(int(x) for x in F[f]), tuple(int(x) for x in tr), len(_newdir)), flush=True)
                    if RETRIANGULATE_REFUSED_PAIR and _clause == 'directed_edge':
                        if _retriangulate_pair(tr, dict(newk=_newk, newdir=_newdir, newsrc=_newsrc, newdirsrc=_newdirsrc,
                                                       newpos=_newpos, new=new, new_face=new_face, V=V)):
                            if os.environ.get('RT_TRACE'): print('RT ok %s' % (tuple(int(x) for x in tr),), flush=True)
                            FIX_LAST.setdefault('retriangulated_pairs', []).append(
                                dict(face=tuple(int(x) for x in F[f]), piece=tuple(int(x) for x in tr)))
                            continue
                    if os.environ.get('DEC_TRACE'):
                        DECISIONS.append((int(_rd), tuple(np.round(np.asarray(V[F[f]], float).mean(axis=0), 6)), 'refuse'))
                    if os.environ.get('RES_TRACE'):
                        _rp = tuple(int(x) for x in tr)
                        REFUSED_SITES.append(dict(piece=_rp, face=tuple(int(x) for x in F[f]), why=str(_clause),
                                                  edges=[(min(_rp[i], _rp[(i + 1) % 3]), max(_rp[i], _rp[(i + 1) % 3])) for i in range(3)],
                                                  centroid=tuple(map(float, np.asarray(V[np.asarray(_rp, np.int64)], float).mean(axis=0))),
                                                  area=0.5 * float(np.linalg.norm(np.cross(V[_rp[1]] - V[_rp[0]], V[_rp[2]] - V[_rp[0]])))))
                    if EDGE_DEBT_REGISTER:
                        for _i in range(3):
                            _u2 = (min(int(tr[_i]), int(tr[(_i + 1) % 3])), max(int(tr[_i]), int(tr[(_i + 1) % 3])))
                            _owed.setdefault(_u2, tuple(int(x) for x in F[f]))
                    _skipped += 1; _refused = True; _why = 'dupe_' + str(_clause); _why_f.append(_why)
                    FIX_LAST.setdefault('stuck', []).append(dict(clause=_clause, tri=tuple(int(x) for x in tr), face=tuple(int(x) for x in F[f]),
                        edges=[(min(int(tr[_i]), int(tr[(_i + 1) % 3])), max(int(tr[_i]), int(tr[(_i + 1) % 3])), _ecnt.get((min(int(tr[_i]), int(tr[(_i + 1) % 3])), max(int(tr[_i]), int(tr[(_i + 1) % 3]))), 0)) for _i in range(3)]))
                    # WHICH SET DID THE DUPLICATE CHECK TEST AGAINST, AND IS IT THE LIVE MESH (main, 6:36 PM). Record the proposed
                    # triangle, the triangle it matched, the face each came from, and the set the match came out of, so the table can
                    # say whether the "duplicate" is a face this pass already replaced rather than a face still on the surface.
                    _m = _newsrc.get(_k)
                    _viaset = 'new_key'
                    if _m is None:
                        for _de in _ds:
                            if _de in _newdirsrc: _m = _newdirsrc[_de]; _viaset = 'new_directed_edge'; break
                    if RECORD_DUPE_GEOMETRY:
                        # DIAGNOSTIC, off by default: the coordinates of the refused piece, the piece it matched, and the face it came
                        # from, in the pass's own frame at the moment of the refusal. Without them the ids in the record cannot be
                        # resolved later (F1 instance 1), and with them the geometric question - is the refused piece the patch
                        # itself, valid and coplanar - can be answered at all.
                        _mm0 = _newsrc.get(_k)
                        if _mm0 is None:
                            for _de in _ds:
                                if _de in _newdirsrc: _mm0 = _newdirsrc[_de]; break
                        FIX_LAST.setdefault('dupe_geometry', []).append(dict(
                            face=tuple(int(x) for x in F[f]), face_xyz=np.array(V[F[f]], float).tolist(),
                            tri=tuple(int(x) for x in tr), tri_xyz=np.array(V[np.asarray(tr, np.int64)], float).tolist(),
                            matched=(tuple(int(x) for x in _mm0[1]) if _mm0 else None),
                            matched_xyz=(np.array(V[np.asarray(_mm0[1], np.int64)], float).tolist() if _mm0 else None),
                            matched_face=(tuple(int(x) for x in F[_mm0[0]]) if _mm0 else None)))
                    FIX_LAST.setdefault('dupes', []).append(dict(face=tuple(int(x) for x in F[f]), tri=tuple(int(x) for x in tr),
                                                                 matched=(tuple(int(x) for x in _m[1]) if _m else None),
                                                                 matched_face=(tuple(int(x) for x in F[_m[0]]) if _m else None), via=_viaset))
                    break   # duplicate among this pass's own pieces
                _hit = _orig_key.get(_k)
                if _hit is None:
                    for _de in _ds:
                        if _de in _orig_dir: _hit = _orig_dir[_de]; break
                if _hit is None:
                    _newk.add(_k); _newdir.update(_ds); _newsrc[_k] = (f, tr); _newpos[_k] = len(new)
                    for _de in _ds: _newdirsrc[_de] = (f, tr)
                    for _i in range(3):
                        _u = (min(tr[_i], tr[(_i + 1) % 3]), max(tr[_i], tr[(_i + 1) % 3]))
                        _ecnt[_u] = _ecnt.get(_u, 0) + 1
                    _have.add(_k)
                    for _de in _ds: _dir.add(_de)
                    if os.environ.get('DEC_TRACE'):
                        DECISIONS.append((int(_rd), tuple(np.round(np.asarray(V[F[f]], float).mean(axis=0), 6)), 'add'))
                    if EDGE_DEBT_REGISTER:
                        for _i in range(3):
                            _owed.pop((min(int(tr[_i]), int(tr[(_i + 1) % 3])), max(int(tr[_i]), int(tr[(_i + 1) % 3]))), None)
                    new.append(tr); new_face.append(f); continue
                # THE COLLISION IS A DECISION, NOT A REFUSAL (main, 6:10 PM). The new triangle inherits the winding of the face it
                # was cut from, so it always agrees with its own piece; the disagreement lives in the EXISTING face E. E belongs on
                # this surface only if it is OUTSIDE the other operand, which is the same test that kept its piece in the first
                # place. Classify E's centroid against the other operand: inside -> E is spurious, drop it and take the split
                # triangle; outside -> E is legitimate, refuse the split AND RESTORE the face that was cut, so a refusal leaves
                # the surface exactly as it was instead of deleting a face and closing nothing (measured 6:20 PM: a refused split
                # used to remove its parent face and add nothing, which is a hole the code made, not one it declined to close).
                _decided = False
                if side is not None and other is not None and _hit < len(side):
                    _sd = int(side[_hit]); _om = other[1 - _sd] if _sd in (0, 1) else None
                    if _om is not None and len(_om[1]):
                        try:
                            if TJ_PREDICATE == 'allverts':
                                _pts = V[F[_hit]]
                                _ins = bool(inside(_om, _pts, method='parity').all())
                            else:
                                _cE = V[F[_hit]].mean(0)
                                _ins = bool(inside(_om, _cE[None, :], method='parity')[0])
                        except Exception: _ins = None
                        if _ins is True:
                            _drop.add(_hit); _drops_f.append(_hit)
                            _newk.add(_k); _newdir.update(_ds)
                            _have.add(_k)
                            for _de in _ds: _dir.add(_de)
                            new.append(tr); new_face.append(f); _decided = True; _replaced += 1
                        elif _ins is False:
                            _skipped += 1; _decided = True; _refused = True; _why = 'predicate_outside'; _why_f.append(_why)
                if not _decided:
                    _skipped += 1; _refused = True
                    _why = 'no_channel' if (side is None or other is None) else 'undecided'; _why_f.append(_why)
            if _refused:
                FIX_LAST.setdefault('refused', []).append(tuple(int(x) for x in F[f]))
                FIX_LAST.setdefault('why', {})
                FIX_LAST['why'][_why] = FIX_LAST['why'].get(_why, 0) + 1
            if _refused and (REFUSE_PASS_ON_ANY_REFUSAL or (REFUSE_PASS_ON_DUPE and str(_why).startswith('dupe'))):
                _tj['exit'] = 'refused-whole'
                LAST.setdefault('tj_passes', []).append(dict(_tj))
                if not QUIET_RETRY:
                    print('bool1: _fix_tjunctions REFUSED THE WHOLE PASS: a split on face %s was refused (%s), so the body is returned unchanged rather than committed in part'
                          % (tuple(int(x) for x in F[f]), _why), file=__import__('sys').stderr)
                return V, F.copy()
            # A SPLIT OF k EDGES ADDS k FACES - THAT IS THE CLAIM ITSELF, NOT A PROXY FOR IT (main, 2:58 AM). Area catches a split that
            # removes part of the body; it does not catch a split that duplicates a face or moves one without changing the total. The
            # count does, and it needs no tolerance: a scheduled face leaves the body, so it must contribute at least one piece, and a
            # restored face must contribute none. Measured 2:24 AM: face 2 was scheduled, contributed nothing, and the body lost 0.5 m2
            # while the open-edge count fell. This check fires on that control and on nothing else measured so far.
            _emitted = len(new) - _new_mark
            if not keep[f] and _emitted == 0:
                # A ZERO CONTRIBUTION IS EXEMPT IN EXACTLY TWO CASES, AND NEITHER ONE IS A TOLERANCE ON THE COUNT (main, 3:00 AM).
                # (a) DUPLICATE: every piece this face proposed carried the same vertex triple as a piece already added and
                #     contributing, so the surface already holds that geometry - the refusal lost nothing. This is an identity on
                #     vertex ids; a piece that merely SHARES AN EDGE is not a duplicate and is not exempt (measured 2:24 AM: a
                #     triangle matched one from another face through `new_directed_edge` and 0.5 of a 0.7 m2 body went with it).
                # (b) BELOW THE DELIVERY THRESHOLD: the face's own measure is at or below the area filter `_delivered` applies
                #     (tol^2 * 0.01), so the body the cleanup hands on would not contain it whether the split was refused or not.
                # Neither number is chosen here: (a) is an identity and (b) is the threshold the cleanup already runs at.
                # A zero contribution with NEITHER exemption is a REAL LOSS: the body shrank and nothing put the geometry back.
                # It is recorded with what changed, printed, and counted on the test's verdict line.
                _p = V[F[f]]
                # THE MEASURE IS THE TRIANGLE'S OWN AREA, NOT THE PARALLELOGRAM'S (measured 5:38 AM, L4). `norm(cross(...))` without
                # the half is twice the area, and every coverage figure in this file is a true area, so the two were being compared
                # across a factor of two: coverage could never exceed 50 per cent of a lost face's measure, the uncovered total was
                # always at least half the lost surface, and the `tiled_by_committed_body` exemption below - coverage >= measure -
                # COULD NEVER FIRE AT ALL, which is why two fully covered faces on L4 were reported as lost with no exemption. Both
                # L4 faces read 2.000000 on measure/area and 100.0 per cent on coverage once the convention matched. The threshold
                # is halved with it, so exemption (c) exempts exactly the faces it exempted before: the cleanup's own delivery
                # filter compares the parallelogram against tol^2*0.01, i.e. a true area against half that.
                _meas = 0.5 * float(np.linalg.norm(np.cross(_p[1] - _p[0], _p[2] - _p[0])))
                _thr = 0.5 * tol * tol * 0.01
                # A MID-LOOP NUMBER IS A MEASUREMENT OF WHERE THE LOOP HAD GOT TO, NOT OF WHAT THE PASS DID (main, 3:53 AM). The
                # coverage test used to run HERE, against a body still under construction: the pieces that tile this face are added
                # later in this round or in a later round, so at this moment they are absent and the guard called a split a loss. It
                # was unreliable in the other direction too - pieces belonging to a round that never committed read as a tiling. The
                # loss is therefore RECORDED here and DECIDED once, at pass end, against the committed body. Face-local facts that do
                # not depend on the body (the refusal reasons, the face's own measure) travel with the record.
                _losses.append(dict(face=tuple(int(x) for x in F[f]), measure=_meas, threshold=_thr, refused=list(_why_f)))
                if not QUIET_RETRY:
                    print('bool1: _fix_tjunctions LOST A FACE (mid-loop record, exemption decided at pass end): %s was scheduled for a split, contributed 0 piece(s), and left the body; refused %s; measure %.3e; delivery threshold %.3e'
                          % (tuple(int(x) for x in F[f]), _why_f, _meas, _thr), file=__import__('sys').stderr)
            elif keep[f] and _emitted:
                FIX_LAST.setdefault('face_kept_and_split', []).append(tuple(int(x) for x in F[f]))
            if _refused and RESTORE_REFUSED:
                # A PARTIAL OPERATION MUST NOT COMMIT HALF (main, 2:24 AM). A face leaves the body only when every replacement
                # triangle for it is accepted; a split refused in part is refused whole. Measured 2:24 AM on a two-triangle
                # control: face 2 was scheduled for a split, one of its two pieces was refused by the `new_directed_edge` clause
                # (it matched a DIFFERENT triangle from another face that merely shares a directed edge), the refusal broke out
                # and abandoned the rest, and face 2 left the body - 6 open half-edges became 4 while 0.5 of the body's 0.7 m2
                # went with it. The count improved by exactly the number of edges the deleted face carried.
                # ROLLING BACK EXACTLY (main, 2:24 AM): the earlier restore truncated `new` and left the duplicate sets stale, so a
                # piece that no longer existed kept refusing real triangles. That is why restore-on measured worse than restore-off
                # (tower first subtract 5 -> 10, spiral stair 6 -> 32); the sets are now rebuilt from what actually survives, so
                # those numbers are a confound to re-take, not a verdict on restoring. _have/_dir/_ecnt are not read by any decision
                # in this pass and are left alone.
                keep[f] = True                                   # put the uncut face back
                del new[_new_mark:]; del new_face[_new_mark:]    # and drop whatever this face had already contributed
                for _E in _drops_f:
                    if _E in _drop:
                        _drop.discard(_E); _replaced -= 1        # a displaced face comes back too
                _newk.clear(); _newdir.clear(); _newsrc.clear(); _newdirsrc.clear()
                for _fj, _tn in zip(new_face, new):
                    _kk = (int(min(_tn)), int(np.median(_tn)), int(max(_tn)))
                    _newk.add(_kk); _newsrc[_kk] = (_fj, _tn)
                    for _i in range(3):
                        _de = (int(_tn[_i]), int(_tn[(_i + 1) % 3]))
                        _newdir.add(_de); _newdirsrc[_de] = (_fj, _tn)
        if _drop:
            keep[np.fromiter(_drop, int)] = False
            FIX_LAST.setdefault('dropped', []).extend(tuple(int(x) for x in F[i]) for i in _drop)
        # THE PASS IS A TRANSACTION (main, 6:28 PM). A per-face decision cannot preserve a property defined over the neighbourhood:
        # a face kept whole beside a neighbour that was split leaves a T-junction or an unpaired edge, and that is what the tower
        # pair measured - 3 boundary edges before the fix, 5 with the ordering fix alone, 10 with the restore, all at the same hole.
        # So the whole pass is proposed first, checked as a candidate, and committed only if it does not make the body worse.
        # The criterion is RELATIVE because this runs on imperfect bodies: boundary edges and non-manifold edges may not increase.
        # A rollback is reported, never silent - a pass that rolls back every time has disabled the splitter, not fixed it.
        _Fc = np.vstack([F[keep], np.array(new, np.int64).reshape(-1, 3)])
        if PASS_ACCOUNTING:
            # THE TILING TEST BACKWARDS (main, 3:08 AM). A hole is a body that is not closed. An OVERLAP is a body that claims surface
            # twice: every closure check stays green while the area and the volume are both wrong. So every piece this pass added is tested
            # against every face that SURVIVED the pass - faces that were already on the body, not pieces of this pass. A piece whose three
            # vertices lie in a surviving face's plane and inside its triangle is an overlap. Same instrument as the forward test, pointed
            # the other way: plane and inside by the pass's own tol, measure as a float sum. Records and prints; decides nothing.
            _adds = _pieces_all + new
            if _adds:
                _Aadd = np.asarray(_adds, np.int64)
                _addk = {tuple(sorted(int(x) for x in t)) for t in _Aadd}
                _surv = np.array([t for t in F[keep] if tuple(sorted(int(x) for x in t)) not in _addk], np.int64)
                if len(_surv):
                    _Ps = V[_surv]; _lo = _Ps.min(1); _hi = _Ps.max(1)
                    _PA = V[_Aadd]; _PAc = _PA.mean(1)
                    _ov = 0; _ovarea = 0.0; _ovrec = []
                    for _i in range(len(_Aadd)):
                        _c = _PAc[_i]
                        _mm = ((_c >= _lo - tol) & (_c <= _hi + tol)).all(1)
                        if not _mm.any(): continue
                        _t = _PA[_i]
                        for _j in np.nonzero(_mm)[0]:
                            _q = _Ps[_j]
                            _nq = np.cross(_q[1] - _q[0], _q[2] - _q[0]); _nl = float(np.linalg.norm(_nq))
                            if _nl <= 0.0: continue
                            _nh = _nq / _nl
                            if (np.abs((_t - _q[0]) @ _nh) > tol).any(): continue
                            _u = _q[1] - _q[0]; _u = _u / float(np.linalg.norm(_u)); _w = np.cross(_nh, _u)
                            _q2 = np.stack([(_q - _q[0]) @ _u, (_q - _q[0]) @ _w], -1)
                            _t2 = np.stack([(_t - _q[0]) @ _u, (_t - _q[0]) @ _w], -1)
                            _S = np.stack([(_q2[(k + 1) % 3, 0] - _q2[k, 0]) * (_t2[:, 1] - _q2[k, 1])
                                           - (_q2[(k + 1) % 3, 1] - _q2[k, 1]) * (_t2[:, 0] - _q2[k, 0]) for k in range(3)], -1)
                            if not (((_S >= -tol).all(1) | (_S <= tol).all(1)).all()): continue
                            _pm = 0.5 * float(np.linalg.norm(np.cross(_t[1] - _t[0], _t[2] - _t[0])))
                            _ov += 1; _ovarea += _pm
                            _ovrec.append(dict(piece=tuple(int(x) for x in _Aadd[_i]), inside=tuple(int(x) for x in _surv[_j]), area=_pm))
                            break
                    if _ov:
                        FIX_LAST.setdefault('piece_overlaps', []).append(dict(count=_ov, area=_ovarea, pairs=_ovrec[:20]))
                        if not QUIET_RETRY:
                            print('bool1: _fix_tjunctions ADDED A PIECE INSIDE A FACE THAT SURVIVED THE PASS: %d piece(s), %.3e of surface claimed twice (first %s inside %s); every closure check stays green while the area and the volume are wrong'
                                  % (_ov, _ovarea, _ovrec[0]['piece'], _ovrec[0]['inside']), file=__import__('sys').stderr)
        # JUDGED ON THE DELIVERED BODY (main, 1:05 AM). The counts below are taken after the same area filter the cleanup applies
        # to its output, so a pass whose boundary gain disappears when its degenerate faces are removed scores as no gain here
        # instead of as a success that the next stage silently undoes. The unfiltered counts are kept beside them for the report.
        if PASS_ACCOUNTING:
            # FULL ACCOUNTING OF THE PASS (main, 3:09 AM), because the two instruments each saw half of it and neither saw the leak.
            # Every face before is either present after, or covered by pieces the after set added (the tiling test), or LOST with its
            # measure. Every face after is either a before face, or ADDED with its measure and the before face it lies in (the overlap
            # test). Two sums side by side: if lost and added are both zero the pass did nothing, if they balance the pass rearranged
            # triangles, and if they do not balance the difference is the leak to the digit. Records and prints, decides nothing.
            _mk = [tuple(sorted(int(x) for x in t)) for t in _Fc]
            _a0l = 0.5 * float(np.linalg.norm(np.cross(V[_F0[:, 1]] - V[_F0[:, 0]], V[_F0[:, 2]] - V[_F0[:, 0]]), axis=1).sum())
            _a1l = 0.5 * float(np.linalg.norm(np.cross(V[_Fc[:, 1]] - V[_Fc[:, 0]], V[_Fc[:, 2]] - V[_Fc[:, 0]]), axis=1).sum())
            _k0 = set(_F0row); _k1 = set(_mk)
            _lost_i = [i for k, i in _F0row.items() if k not in _k1]
            _add_i = [i for i, k in enumerate(_mk) if k not in _k0]
            _mfun = lambda A: 0.5 * float(np.linalg.norm(np.cross(V[A[:, 1]] - V[A[:, 0]], V[A[:, 2]] - V[A[:, 0]]), axis=1).sum())
            _Aadd2 = _Fc[np.asarray(_add_i, np.int64)] if _add_i else np.zeros((0, 3), np.int64)
            _a_lost = _mfun(_F0[np.asarray(_lost_i, np.int64)]) if _lost_i else 0.0
            _a_add = _mfun(_Aadd2) if len(_Aadd2) else 0.0
            # COVERAGE, NOT STRICT CONTAINMENT (measured 3:41 AM): a piece that overshoots a face by a rounding hair covers it, and
            # an all-vertices-inside test calls that a miss. Coverage is the intersection area summed over the added pieces that can
            # touch the face at all (bounding box first, then exact), so the number is a measure and not a category. Summing pieces
            # rather than measuring the union means two pieces over the same spot count twice: an UPPER BOUND on coverage, stated.
            _tiled_sum = 0.0; _lost_untiled = []
            _Padd_all = V[_Aadd2] if len(_Aadd2) else np.zeros((0, 3, 3))
            _plo = _Padd_all.min(1) if len(_Aadd2) else None
            _phi = _Padd_all.max(1) if len(_Aadd2) else None
            for _i in _lost_i:
                _ft = _F0[_i]; _got = 0.0
                _fp = V[_ft]; _fm = 0.5 * float(np.linalg.norm(np.cross(_fp[1] - _fp[0], _fp[2] - _fp[0])))
                if len(_Aadd2):
                    _flo = _fp.min(0); _fhi = _fp.max(0)
                    _cand = np.nonzero(((_phi >= _flo - tol) & (_plo <= _fhi + tol)).all(1))[0]
                    for _j in _cand:
                        _got += _tri_overlap_area(V, _Aadd2[_j], _ft, tol)
                if _fm > 0.0 and _got >= (1.0 - 1e-9) * _fm:
                    _tiled_sum += _fm
                else:
                    _lost_untiled.append((tuple(int(x) for x in _ft), _fm, _got))
            _ov_sum = 0.0; _ov_n = 0; _ov_pairs = []
            if len(_Aadd2) and len(_F0):
                _Ps = V[_F0]; _lo = _Ps.min(1); _hi = _Ps.max(1)
                for _j in range(len(_Aadd2)):
                    _c = V[_Aadd2[_j]].mean(0)
                    _mm = ((_c >= _lo - tol) & (_c <= _hi + tol)).all(1)
                    for _f in np.nonzero(_mm)[0]:
                        if _piece_in_face(V, _Aadd2[_j], _F0[_f], tol):
                            _ov_n += 1
                            _ov_sum += 0.5 * float(np.linalg.norm(np.cross(V[_Aadd2[_j][1]] - V[_Aadd2[_j][0]], V[_Aadd2[_j][2]] - V[_Aadd2[_j][0]])))
                            _ov_pairs.append((tuple(int(x) for x in _Aadd2[_j]), tuple(int(x) for x in _F0[_f])))
                            break
            if _lost_i or _add_i:
                # THE RECORD LIST IS A SAMPLE AND SAYS SO (measured 5:00 AM): it is capped at 20 entries, so the SUM of its measures is
                # NOT the untiled total and the two must never be compared. Reading a capped list as the population behind a scalar is
                # family member 4 (a count over the wrong set) and it cost me a wrong finding at 5:02 - the scalar and the list differed
                # by 8.6 purely because the list stopped at 20. The cap, the full count and the shown sum now travel with the records.
                _unt_cap = 20
                _unt_shown = _lost_untiled[:_unt_cap]
                FIX_LAST.setdefault('accounting', []).append(dict(before=len(_F0), after=len(_Fc), lost_n=len(_lost_i), lost_area=_a_lost,
                    lost_tiled_area=_tiled_sum, lost_untiled=_unt_shown, added_n=len(_add_i), added_area=_a_add,
                    overlap_n=_ov_n, overlap_area=_ov_sum, overlap_pairs=_ov_pairs[:_unt_cap], area_before=_a0l, area_after=_a1l,
                    lost_untiled_n=len(_lost_untiled), lost_untiled_shown=len(_unt_shown),
                    lost_untiled_shown_sum=float(sum(r[1] for r in _unt_shown)), lost_untiled_cap=_unt_cap))
                if not QUIET_RETRY:
                    print('bool1: _fix_tjunctions PASS ACCOUNTING: before %d faces, after %d; LOST %d face(s) %.3e (tiled by added pieces %.3e, untiled %.3e over %d face(s), of which %d are stored and their measures sum to %.3e - THE STORED SUM IS NOT THE UNTILED TOTAL); ADDED %d piece(s) %.3e (inside a before face %d piece(s) %.3e, an upper bound); area %.6e -> %.6e'
                          % (len(_F0), len(_Fc), len(_lost_i), _a_lost, _tiled_sum, _a_lost - _tiled_sum, len(_lost_untiled), len(_unt_shown), float(sum(r[1] for r in _unt_shown)), len(_add_i), _a_add, _ov_n, _ov_sum, _a0l, _a1l),
                          file=__import__('sys').stderr)
        _b0, _n0p = _defect_counts(F)
        _b1, _n1p = _defect_counts(_Fc)
        _b0d, _n0pd = _defect_counts(_delivered(V, F, tol))
        _b1d, _n1pd = _defect_counts(_delivered(V, _Fc, tol))
        # THE GEOMETRY TOTAL IS THE GUARD A DEFECT COUNT CANNOT GIVE (main, 2:54 AM). A split subdivides triangles and cannot change the
        # area; so if a pass that claims an improvement changes the area, it did not improve the body, it removed part of it. Measured
        # 2:24 AM on a two-triangle control: 6 open half-edges became 4 while 0.5 of the body's 0.7 m2 left with a face the pass dropped.
        # Recorded and printed, never silently accepted, and never used to refuse - refusing here would change behaviour that the pinned
        # test and the four known-red bodies depend on, and a guard that silently changes the result is the family's next member.
        _a0 = 0.5 * float(np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1).sum())
        _a1 = 0.5 * float(np.linalg.norm(np.cross(V[_Fc[:, 1]] - V[_Fc[:, 0]], V[_Fc[:, 2]] - V[_Fc[:, 0]]), axis=1).sum())
        # THE THRESHOLD IS DERIVED, NOT CHOSEN (main, 2:54 AM - a tolerance that decides the answer is the defect one level down). A split
        # may move a vertex by at most `tol`, so it can change a face's area by at most about tol x that face's perimeter, and the whole body
        # by at most tol x total perimeter. Measured 2:54 AM: with a flat 1e-9 relative threshold the guard fired four times on the pinned
        # test for +-1.4e-04 on 2536.7 (5.5e-08 relative), which is ordinary split noise, and a guard that cries wolf is ignored.
        _perim = float(np.linalg.norm(V[F[:, 1]] - V[F[:, 0]], axis=1).sum()
                       + np.linalg.norm(V[F[:, 2]] - V[F[:, 1]], axis=1).sum()
                       + np.linalg.norm(V[F[:, 0]] - V[F[:, 2]], axis=1).sum())
        if abs(_a1 - _a0) > tol * _perim:
            # WHEN THE GUARD FIRES, NAME WHAT CHANGED (main, 2:58 AM). The next question after "the geometry changed" is always which
            # geometry, and both face sets are in hand here, so the removed faces are recorded rather than re-derived by hand later.
            _kf = {tuple(sorted(int(x) for x in t)) for t in _Fc}
            _removed = [tuple(int(x) for x in t) for t in F if tuple(sorted(int(x) for x in t)) not in _kf]
            FIX_LAST.setdefault('area_changed', []).append(dict(before=_a0, after=_a1, delta=_a1 - _a0, faces=len(F) - len(_Fc),
                                                               removed=_removed[:20], removed_count=len(_removed)))
            if not QUIET_RETRY:
                print('bool1: _fix_tjunctions CHANGED THE GEOMETRY: surface area %.6e -> %.6e (delta %+.3e) while claiming an improvement; '
                      'a split cannot change the area, so this pass removed part of the body' % (_a0, _a1, _a1 - _a0),
                      file=__import__('sys').stderr)
        _p = dict(proposals=len(splits), refused=_skipped, replaced=_replaced, committed=0, rolled_back=0, b0=_b0, b1=_b1, nm0=_n0p, nm1=_n1p,
                  b0_delivered=_b0d, b1_delivered=_b1d, nm0_delivered=_n0pd, nm1_delivered=_n1pd)
        if (_b1d > _b0d or _n1pd > _n0pd) and COMMIT_POLICY == 'strict':
            _p['rolled_back'] = 1
            # AN ALL-OR-NOTHING GUARD MUST REPORT WHAT IT THREW AWAY (main, 6:34 PM). Pass 0 took boundary 7775 -> 20 and was rolled
            # back for a single non-manifold edge: a 7755-edge gain discarded for one defect, silently. Two kinds are counted apart
            # because they call for different answers: "worse" is a pass to throw away, "improved but introduced a new defect" is a
            # pass to repair rather than discard.
            _rb = FIX_LAST.setdefault('rollback', {'worse': 0, 'improved_new_defect': 0})
            if _b1 < _b0 and _n1p > _n0p:
                _rb['improved_new_defect'] += 1
                _p['kind'] = 'improved_new_defect'
            else:
                _rb['worse'] += 1
                _p['kind'] = 'worse'
            FIX_LAST.setdefault('passes', []).append(_p)
            if not QUIET_RETRY:
                print('bool1: _fix_tjunctions ROLLED BACK the whole pass: boundary edges %d -> %d, non-manifold %d -> %d, %d proposals, %d refused'
                      % (_b0, _b1, _n0p, _n1p, len(splits), _skipped), file=__import__('sys').stderr)
            _tj['exit'] = 'rolled-back'
            break
        _p['committed'] = 1
        FIX_LAST.setdefault('passes', []).append(_p)
        FIX_LAST['last_pass'] = dict(F_pre=F.copy(), split_faces={tuple(int(x) for x in F[f]) for f in splits},
                                     new={tuple(int(x) for x in t) for t in new},
                                     dropped={tuple(int(x) for x in F[i]) for i in _drop},
                                     refused_all=set(FIX_LAST.get('refused', [])))
        if (_skipped or _replaced) and not QUIET_RETRY:
            print('bool1: _fix_tjunctions skipped %d split triangle(s) that would have doubled the surface, and REPLACED %d existing '
                  'face(s) whose own classification says they are inside the other operand' % (_skipped, _replaced),
                  file=__import__('sys').stderr)
        F = _Fc
        _losses_committed.extend(_losses)
    _d = F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2); _u = np.sort(_d, axis=1)
    _k = _u[:, 0].astype(np.int64) * len(V) + _u[:, 1]
    _cnt = np.unique(_k, return_counts=True)[1]
    _tj['open_after'] = int((_cnt == 1).sum())
    if os.environ.get('BUCKET_TRACE'):
        # FIVE BUCKETS FOR EVERY OPEN EDGE AT EXIT (main, 8:34 AM): which mechanism last touched its face. inherited = open in the body
        # the pass started from; refusal = an edge of a refused piece; swap = an edge of a residue or of the piece that replaced it;
        # dupe = refused by the 'key' clause; placement = anything else the pass added.
        _uk3, _uck3 = np.unique(_k, return_counts=True)
        _op3 = _uk3[_uck3 == 1]
        _d0 = _F0[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2); _u0 = np.sort(_d0, axis=1)
        _k0 = _u0[:, 0].astype(np.int64) * len(V) + _u0[:, 1]
        _uk0, _uck0 = np.unique(_k0, return_counts=True)
        _open0 = set(_uk0[_uck0 == 1].tolist())
        _sw = set()
        for _r in RES_SITES:
            _ids = list(_r['res']) + list(_r['pro'])
            _sw.add(tuple(sorted((int(_ids[0]), int(_ids[1])))))
            _sw.add(tuple(sorted((int(_ids[1]), int(_ids[2])))))
            _sw.add(tuple(sorted((int(_ids[0]), int(_ids[2])))))
        _key_clause = set()
        for _q in REFUSED_SITES:
            if _q['why'] == 'key':
                for _e2 in _q['edges']: _key_clause.add(tuple(sorted(_e2)))
        _b = dict(inherited=0, refusal=0, dupe=0, swap=0, placement=0)
        for _key in _op3.tolist():
            _u3, _v3 = _key // len(V), _key % len(V)
            if _key in _open0: _b['inherited'] += 1
            elif (_u3, _v3) in _key_clause: _b['dupe'] += 1
            elif (_u3, _v3) in _owed: _b['refusal'] += 1
            elif (_u3, _v3) in _sw: _b['swap'] += 1
            else: _b['placement'] += 1
        print('BUCKET exit=%s open=%d %s' % (_tj['exit'], len(_op3), _b), file=__import__('sys').stderr)
    if EDGE_DEBT_REGISTER and _owed:
        _uk2, _uck2 = np.unique(_k, return_counts=True)
        _own = dict(zip(_uk2.tolist(), _uck2.tolist()))
        # OWED MEANS OPEN, NOT ABSENT (8:34 AM). First version counted every owed edge that did not have exactly two owners, and it
        # reported 8 owed edges on a CLOSED body - those edges had zero owners because the piece was dropped and the region was re-tiled
        # without them, which is not a debt at all. A debt is an edge the refusal left with ONE owner.
        _out = [e for e in _owed if _own.get(int(e[0]) * len(V) + int(e[1]), 0) == 1]
        _tj['owed_at_exit'] = len(_out)
        if _out and not QUIET_RETRY:
            print('bool1: _fix_tjunctions OWES %d edge(s) at exit=%s: %d refusal(s) took edges the body did not get back'
                  % (len(_out), _tj['exit'], len({_owed[e] for e in _out})), file=__import__('sys').stderr)
    if os.environ.get('RES_TRACE') and (RES_SITES or _tj['open_after']):   # diagnostic only: never on the pipeline's path
        _uk, _uck = np.unique(_k, return_counts=True)          # counts are per UNIQUE edge; _u has one row per face-edge
        _op = _uk[_uck == 1]
        _open = np.stack([_op // len(V), _op % len(V)], axis=1) if len(_op) else np.zeros((0, 2), np.int64)
        _mid = 0.5 * (np.asarray(V, float)[_open[:, 0]] + np.asarray(V, float)[_open[:, 1]]) if len(_open) else np.zeros((0, 3))
        _rec = dict(pass_index=len(LAST.get('tj_passes', [])), open=int(len(_open)), sites=len(RES_SITES),
                    accepted=sum(1 for _r in RES_SITES if _r['accepted']),
                    cov=[_r['cov'] for _r in RES_SITES], area=[_r['area'] for _r in RES_SITES],
                    acc=[_r['accepted'] for _r in RES_SITES], open_mid=[tuple(map(float, m)) for m in _mid[:4000]],
                    res_cent=[tuple(map(float, _r['centroid'])) for _r in RES_SITES],
                    pro_cent=[tuple(map(float, _r['pro_centroid'])) for _r in RES_SITES],
                    res_v=[_r['res_v'] for _r in RES_SITES], pro_v=[_r['pro_v'] for _r in RES_SITES],
                    refused=[dict(piece=_q['piece'], face=_q['face'], why=_q['why'], edges=_q['edges'],
                                  centroid=_q['centroid'], area=_q['area']) for _q in REFUSED_SITES],
                    open_edges=[tuple(int(x) for x in e) for e in _open[:4000]], _V=np.array(V, float, copy=True))
        RES_REPORT.append(_rec)
    LAST.setdefault('tj_passes', []).append(_tj)
    if _tj['open_after'] and not QUIET_RETRY:
        print('bool1: _fix_tjunctions exit=%s after %d round(s): examined %d open half-edge(s), made %d split(s), %d open half-edge(s) REMAIN'
              % (_tj['exit'], _tj['rounds_used'], _tj['examined'], _tj['splits'], _tj['open_after']), file=__import__('sys').stderr)
    # THE TILING EXEMPTION IS DECIDED HERE, ONCE, AGAINST THE COMMITTED BODY (main, 3:53 AM). A face that left a committed pass
    # is exempt only if (a) the body that came out covers it - coverage, not containment, because a piece that overshoots by a
    # rounding hair still covers; or (b) every piece it proposed was a key duplicate, an identity on vertex ids; or (c) its own
    # measure is at or below the delivery threshold the cleanup already applies (tol^2 * 0.01). None of the three is a chosen
    # number. Anything else is a REAL LOSS: the body shrank and nothing put the geometry back. Recorded, printed, and counted on
    # the verdict line, which now carries the moment this count was taken.
    _unc_unexempt = 0
    if _losses_committed:
        # ONE SUBTRACTION DECIDES WHICH HUNT THIS IS (main, 4:21 AM). If the pass's total surface is unchanged, no surface is missing
        # and the "loss" is an ATTRIBUTION artifact - the region is covered by geometry the test does not count as that face's tiling.
        # If the total shrank by the lost measure, surface is genuinely gone from a closed manifold and the body's shape changed, which
        # is a bigger finding than a tiling miss. Printed for every pass that lost a face, before any exemption is decided.
        _Apass1 = 0.5 * float(np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1).sum()) if len(F) else 0.0
        _lostm = sum(_L['measure'] for _L in _losses_committed)
        if not QUIET_RETRY:
            print('bool1: _fix_tjunctions PASS AREA: %.9e -> %.9e (delta %+.3e) with %d lost face(s) totalling %.3e - %s'
                  % (_Apass0, _Apass1, _Apass1 - _Apass0, len(_losses_committed), _lostm,
                     'ATTRIBUTION artifact: no surface missing' if abs(_Apass1 - _Apass0) <= 1e-9 * max(_Apass0, 1.0) else 'SURFACE CHANGED'),
                  file=__import__('sys').stderr)
        # THE PASS-END COUNTERPART TO THE AREA GUARD, AND IT HAS NO CHOSEN THRESHOLD (main, 4:22 AM). The per-round area guard compares
        # each round against a threshold derived per round (tol x perimeter), so it is blind to the accumulation - measured 4:22 AM:
        # the pinned target pass removed 3.604e-02 of surface while the guard stayed silent and the loss record accounted for only
        # 1.249e-02 of it. The honest form is not a bigger threshold: it is that ANY surface the pass removes must be surface the loss
        # record names, so the check is a subtraction against the record, and the only tolerance in it is floating-point noise
        # (1e-12 relative), not a shape-dependent limit. Recorded and printed, never used to refuse - refusing here would change
        # behaviour the pinned test and the known-red bodies depend on.
        _unrec = (_Apass0 - _Apass1) - _lostm
        # COVERAGE IS THE MEASUREMENT; THE SUBTRACTION ABOVE IS NOT ONE (measured 5:15 AM, L4 limit surface). The subtraction compares
        # the pass's whole-body net area change against the sum of the lost faces' own measures - two populations - and on L4 it reports
        # -3.051e-05 with the wrong sign while the truth is that 3.048466e-05 of surface is absent from the committed body and an equal
        # area was added elsewhere. So the number the guard acts on is a coverage test: for every lost face, how much of it does the
        # COMMITTED body cover. The pieces the pass added are not evidence - on L4 the guard counted them as fifty per cent coverage of
        # faces they are not in the body to cover.
        # ONLY UNDER PASS_ACCOUNTING: this loop is O(lost faces x candidate faces) and it made fin and union_step slower than the
        # baseline when it ran unconditionally (measured 5:22 AM: fin and union_step both hit a 50 s cap that they clear in 47 s
        # without it). A diagnostic must never slow the pipeline - main's rule - so it runs where the rest of the accounting runs.
        _unc = 0.0; _unc_faces = []
        if PASS_ACCOUNTING and len(F) and _losses_committed:
            # A KD-TREE ON FACE CENTROIDS, because the first version scanned every face of the body for every lost face and made the
            # captured-pair union run longer than two minutes (measured 5:28 AM: 301 lost faces x 6 passes x ~5000 faces). The
            # candidate set is the 64 nearest face centroids; the bounding-box test below still decides, so the tree only narrows the
            # search and never changes the answer.
            _cf = V[F]; _clo = _cf.min(1); _chi = _cf.max(1)
            _tree = cKDTree(_cf.mean(1))
            _k = min(64, len(F))
            for _L in _losses_committed:
                _p = V[np.asarray(_L['face'], np.int64)]
                _dd, _ii = _tree.query(_p.mean(0), k=_k)
                _cand = np.atleast_1d(_ii)
                _mm = ((_chi[_cand] >= _p.min(0) - tol) & (_clo[_cand] <= _p.max(0) + tol)).all(1)
                _cov = 0.0
                for _f in _cand[_mm]:
                    _cov += _tri_overlap_area(V, _L['face'], F[_f], tol)
                _gap = _L['measure'] - _cov
                if _gap > _L.get('threshold', 0.0):
                    _unc += _gap; _unc_faces.append((tuple(int(x) for x in _L['face']), _L['measure'], _cov, _gap))
        _unc_thr = 1e-12 * max(_Apass0, 1.0)
        if PASS_ACCOUNTING and not QUIET_RETRY:
            print('bool1: _fix_tjunctions UNCOVERED SURFACE, measured against the COMMITTED body: %.6e of the %.6e named by the loss record is covered by nothing in the result (%d face(s)); the subtraction below compares the pass net against the loss record and is NOT a measurement'
                  % (_unc, _lostm, len(_unc_faces)), file=__import__('sys').stderr)
        if abs(_unrec) > 1e-12 * max(_Apass0, 1.0) or _unc > _unc_thr:
            FIX_LAST.setdefault('unrecorded_surface', []).append(dict(before=_Apass0, after=_Apass1, removed=_Apass0 - _Apass1,
                recorded=_lostm, unrecorded=_unrec, uncovered=_unc, uncovered_faces=_unc_faces[:20],
                lost_n=len(_losses_committed), faces=[_L['face'] for _L in _losses_committed[:20]]))
            if not QUIET_RETRY:
                print('bool1: _fix_tjunctions UNRECORDED SURFACE CHANGE: the pass removed %.6e and the loss record names only %.6e, so %.6e of surface left the body without passing through the record (%d lost face(s) named)'
                      % (_Apass0 - _Apass1, _lostm, _unrec, len(_losses_committed)), file=__import__('sys').stderr)
            if UNRECORDED_SURFACE_REFUSES:
                # THE FLIP (see the flag's note). A pass that removes surface the record cannot name is refused whole and the body is
                # returned exactly as it came in, so the refusal can only ever cost a repair, never a shape change nobody wrote down.
                _tj['exit'] = 'refused-unrecorded-surface'
                LAST.setdefault('tj_passes', []).append(dict(_tj))
                if not QUIET_RETRY:
                    print('bool1: _fix_tjunctions REFUSED THE WHOLE PASS: %.6e of surface left the body and the loss record names only %.6e of it, so the body is returned unchanged'
                          % (_Apass0 - _Apass1, _lostm), file=__import__('sys').stderr)
                return V, _F0.copy()
        _Pc = V[F]; _clo = _Pc.min(1); _chi = _Pc.max(1)
        # COPLANARITY IS FILTERED VECTORISED, BEFORE ANY CLIP (measured 4:13 AM: the per-face clip call is what made fin run past 60 s -
        # 709 losses against a body of thousands of faces is millions of Python calls). A tiling piece must lie in the lost face's plane,
        # so the exact clipper only ever sees faces whose normal is parallel to the face's and whose vertices are in its plane.
        _FN = np.cross(_Pc[:, 1] - _Pc[:, 0], _Pc[:, 2] - _Pc[:, 0]) if len(_Pc) else np.zeros((0, 3))
        _FL = np.linalg.norm(_FN, axis=1) if len(_Pc) else np.zeros(0)
        _FU = _FN / np.maximum(_FL, 1e-300)[:, None] if len(_Pc) else np.zeros((0, 3))
        _ck = [tuple(sorted(int(x) for x in t)) for t in F]
        for _L in _losses_committed:
            _ft = np.asarray(_L['face'], np.int64); _p = V[_ft]
            _meas = _L['measure']; _thr = _L['threshold']
            _cov = 0.0; _npz = 0
            _flo = _p.min(0); _fhi = _p.max(0)
            _kf = tuple(sorted(int(x) for x in _ft))
            if len(_Pc):
                _nrm = np.cross(_p[1] - _p[0], _p[2] - _p[0]); _nl = float(np.linalg.norm(_nrm))
                _nh = _nrm / _nl if _nl > 0.0 else np.zeros(3)
                _box = ((_chi >= _flo - tol) & (_clo <= _fhi + tol)).all(1)
                _par = (np.abs(_FU @ _nh) >= 1.0 - 1e-6) if _nl > 0.0 else np.zeros(len(_Pc), bool)
                _plane = (np.abs((_Pc - _p[0]) @ _nh) <= tol).all(1) if _nl > 0.0 else np.zeros(len(_Pc), bool)
                for _j in np.nonzero(_box & _par & _plane)[0]:
                    if _ck[_j] == _kf: continue
                    _o = _tri_overlap_area(V, F[_j], _ft, tol)
                    if _o > 0.0: _cov += _o; _npz += 1
            # THE CHEAP EXEMPTIONS ARE DECIDED FIRST AND THE COVERAGE SCAN ONLY RUNS FOR WHAT IS LEFT (measured 4:17 AM: union_step
            # has 565 losses and the scan alone pushed it past its timeout). The order changes which label a face gets, never whether
            # it is exempt: a key duplicate and a face below the delivery threshold are exempt whatever the body says.
            if _L['refused'] and all(w == 'dupe_key' for w in _L['refused']): _ex = 'duplicate'
            elif _meas <= _thr: _ex = 'below_delivery_threshold'
            elif _meas > 0.0 and _cov >= (1.0 - 1e-9) * _meas: _ex = 'tiled_by_committed_body'
            else: _ex = None
            LOSS_TOTAL['faces_lost'] = LOSS_TOTAL.get('faces_lost', 0) + 1
            if _ex is None: LOSS_TOTAL['faces_lost_unexempted'] = LOSS_TOTAL.get('faces_lost_unexempted', 0) + 1
            FIX_LAST.setdefault('face_lost', []).append(dict(face=_L['face'], exempt=_ex, refused=_L['refused'], measure=_meas,
                threshold=_thr, coverage=_cov, pieces=_npz, moment='pass_end'))
            if _ex is None and not QUIET_RETRY:
                print('bool1: _fix_tjunctions LOST A FACE AT PASS END: %s left the committed body, contributed 0 piece(s), and the body covers it to %.3e of its %.3e measure; refused %s; NO EXEMPTION'
                      % (_L['face'], _cov, _meas, _L['refused']), file=__import__('sys').stderr)
            # A DROP MUST NOT BE COMMITTED (main, 5:55 AM). A face that leaves the body, is not exempt, and is covered by nothing in the
            # committed body is surface the pass removed and nothing replaced - the shape measured at 5:56 AM on perm, where a
            # `dupe_directed_edge` refusal removed a patch of 3.953616e-06 and opened a 4-edge hole. The clause is not changed (narrowing
            # it was measured catastrophic on perm's own operand, 6 -> 960 boundary edges at f246633); the COMMIT is. The test is the
            # coverage number already computed here, not the retired cross-frame subtraction that UNRECORDED_SURFACE_REFUSES uses, and
            # that is why this is its own flag and its own name.
            if _ex is None and (_meas - _cov) > _thr:
                _unc_unexempt += 1
    if REFUSE_UNCOVERED_COMMIT and _unc_unexempt:
        LAST['tj_refused_uncovered'] = LAST.get('tj_refused_uncovered', 0) + 1
        _tj['exit'] = 'refused-uncovered-commit'
        LAST.setdefault('tj_passes', []).append(dict(_tj))
        if not QUIET_RETRY:
            print('bool1: _fix_tjunctions REFUSED TO COMMIT: %d face(s) left the body with no exemption and are covered by nothing in it, '
                  'so the body is returned as it came in rather than committed with a hole' % _unc_unexempt, file=__import__('sys').stderr)
        return V, _F0.copy()
    return V, F


def _call_tj(V, F, tol, refuse=True, **kw):
    """EVERY CALL TO _fix_tjunctions GOES THROUGH HERE, so that a refusal is visible to the caller (main, 5:55 AM). Without this a
    pass that returns its input unchanged is indistinguishable from a pass that ran and produced that body, and a caller that treats
    an unchanged input as a result commits a broken body - a late loud failure replaced by an early silent one."""
    n0 = LAST.get('tj_refused_uncovered', 0)
    _save = globals().get('REFUSE_UNCOVERED_COMMIT', True)
    globals()['REFUSE_UNCOVERED_COMMIT'] = bool(refuse) and _save
    try:
        V2, F2 = _fix_tjunctions(V, F, tol, **kw)
    finally:
        globals()['REFUSE_UNCOVERED_COMMIT'] = _save
    if LAST.get('tj_refused_uncovered', 0) > n0:
        LAST['tj_refusal_seen_by_caller'] = LAST.get('tj_refusal_seen_by_caller', 0) + 1
        print('bool1: CALLER SAW THE REFUSAL: the pass declined to commit uncovered surface and returned its input unchanged (%d faces)'
              % len(F2), file=__import__('sys').stderr)
    return V2, F2


def _repair(V, F, wtol, max_loop=24, rounds=6):
    """Drop the smallest faces on over-used / double-direction edges, then close small boundary loops with fans.
    Only touches defect spots (slivers where a seam passed within ~1e-5 of a vertex)."""
    F = F.copy()
    for _ in range(rounds):
        changed = False
        for _inner in range(6):
            d = F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
            dk = d[:, 0].astype(np.int64) * len(V) + d[:, 1]
            u = np.sort(d, axis=1); uk = u[:, 0].astype(np.int64) * len(V) + u[:, 1]
            _, uinv, ucnt = np.unique(uk, return_inverse=True, return_counts=True)
            _, dinv, dcnt = np.unique(dk, return_inverse=True, return_counts=True)
            badslot = (ucnt[uinv] > 2) | (dcnt[dinv] > 1)
            if not badslot.any(): break
            fs = np.unique(np.nonzero(badslot)[0] // 3)
            p = V[F[fs]]; ar = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1)
            drop = fs[ar <= np.sort(ar)[max(0, len(ar) // 2 - 1)] + 1e-300] if len(fs) > 1 else fs
            keepm = np.ones(len(F), bool); keepm[drop] = False; F = F[keepm]; changed = True
        d = F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
        dk = d[:, 0].astype(np.int64) * len(V) + d[:, 1]; rk = d[:, 1].astype(np.int64) * len(V) + d[:, 0]
        bset = ~np.isin(dk, rk)                                          # half-edges with no partner
        if not bset.any(): break
        bs = d[bset]; nxt = {}
        multi = False
        for a, b in bs.tolist():
            if a in nxt: multi = True
            nxt.setdefault(a, []).append(b)
        used = set(); new = []
        from collections import deque
        for a0, b0 in bs.tolist():
            if (a0, b0) in used: continue
            prev = {b0: None}; dq = deque([b0]); found = False
            while dq and not found:
                cur = dq.popleft()
                if len(prev) > 400: break
                for nx in nxt.get(cur, []):
                    if (cur, nx) in used or nx in prev and nx != a0: continue
                    if nx == a0: prev[('end',)] = cur; found = True; break
                    prev[nx] = cur; dq.append(nx)
            if not found: continue
            ring = []; cur = prev[('end',)]
            while cur is not None: ring.append(cur); cur = prev[cur]
            ring = [a0] + ring[::-1]                                   # a0 -> b0 -> ... -> last
            if not (3 <= len(ring) <= max_loop): continue
            for i in range(len(ring)): used.add((ring[i], ring[(i + 1) % len(ring)]))
            r = ring[::-1]
            for i in range(1, len(r) - 1): new.append((r[0], r[i], r[i + 1]))
        if not new and not changed: break
        if new: F = np.vstack([F, np.array(new, np.int64)]); changed = True
        if not changed: break
    return F


CALL_LABEL = ['']   # set by a caller/probe so a STAGE line says which order it belongs to
STAGE_TRACE = bool(int(__import__('os').environ.get('STAGE_TRACE', '0')))
CLEANUP_TRACE = __import__('os').environ.get('BOOL1_CLEANUP_TRACE') == '1'   # diagnostic only; off unless asked, so the common path pays nothing


def _cleanup(V, F, tol, side=None, other=None):
    _n0 = len(F)
    if side is not None:
        V, F, _wm = weld((V, F), tol, keep_mask=True)
        side = np.asarray(side)
        side = side[_wm] if len(side) == len(_wm) else None
    else:
        V, F = weld((V, F), tol); _wm = None
    # THE SIDE CHANNEL MUST LINE UP WITH THE FACES OR IT IS NOT USED. weld can change the face count, and a side array indexed against a
    # different face list would silently classify the wrong face - the worst failure available here, because it would look like a
    # decision. Mismatch -> the classification test is switched off for this operation and says so.
    if side is not None and len(side) != len(F):
        if not QUIET_RETRY:
            print('bool1: side channel dropped (%d faces after weld, %d pieces before) - the classification test is OFF for this operation'
                  % (len(F), _n0), file=__import__('sys').stderr)
        side = None
    if STAGE_TRACE:
        print('STAGE%s weld-out: %d faces, bnd %d' % (CALL_LABEL[0], len(F), _defect_counts(F)[0]), file=__import__('sys').stderr)
    p = V[F]; ar = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1)
    _k0 = ar > tol * tol
    if side is not None: side = np.asarray(side)[_k0]
    F = F[_k0]
    if CLEANUP_TRACE and len(F) != len(_k0):
        print('bool1._cleanup: %d faces before, %d degenerate (area <= tol^2) dropped BEFORE the repair' % (len(_k0), len(_k0) - len(F)), file=__import__('sys').stderr)
    if STAGE_TRACE:
        print('STAGE%s degen-filter-out: %d faces (dropped %d), bnd %d' % (CALL_LABEL[0], len(F), len(_k0) - len(F), _defect_counts(F)[0]), file=__import__('sys').stderr)
    _m0 = len(F)
    V, F = _call_tj(V, F, tol, refuse=False, side=side, other=other)
    if CLEANUP_TRACE:
        print('bool1._cleanup: repair returned %d faces (was %d), bnd %d' % (len(F), _m0, _defect_counts(F)[0]), file=__import__('sys').stderr)
    p = V[F]; ar = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1)
    _m1 = len(F)
    F = F[ar > tol * tol * 0.01]
    if CLEANUP_TRACE and len(F) != _m1:
        print('bool1._cleanup: AREA FILTER AFTER THE REPAIR dropped %d faces (%d -> %d), bnd now %d' % (_m1 - len(F), _m1, len(F), _defect_counts(F)[0]), file=__import__('sys').stderr)
    # internal faces: identical triple appearing more than once (cancelled or duplicated) is dropped
    s = np.sort(F, axis=1); k = (s[:, 0] * len(V) + s[:, 1]) * len(V) + s[:, 2]
    _, inv, cnt = np.unique(k, return_inverse=True, return_counts=True)
    _m2 = len(F)
    F = F[cnt[inv] == 1]
    if CLEANUP_TRACE and len(F) != _m2:
        print('bool1._cleanup: DUPLICATE-TRIPLE FILTER AFTER THE REPAIR dropped %d faces (%d -> %d), bnd now %d' % (_m2 - len(F), _m2, len(F), _defect_counts(F)[0]), file=__import__('sys').stderr)
    c = check((V, F))
    if not (c['closed'] and c['manifold']) and REPAIR_ON_DEFECT:
        # A REPAIR THAT MOVES GEOMETRY AND REPORTS SUCCESS IS A MEASUREMENT OF THE REPAIR, NOT OF THE BUILD (main, 6:05 PM). It runs
        # only when asked for, and when it runs it states what it bought: face delta and volume delta, recorded in LAST['repair'] so the
        # refusal message can carry them beside the counts they produced.
        _v0 = volume((V, F)); _n0 = len(F)
        F = _repair(V, F, tol)
        LAST['repair'] = dict(faces=len(F) - _n0, dv=volume((V, F)) - _v0,
                              rel=abs(volume((V, F)) - _v0) / max(abs(_v0), 1e-300), before=(c['nonmanifold_edges'], c['flipped_edges'], c['boundary_edges']))
        if not QUIET_RETRY:
            print('bool1: REPAIR applied to a defective result: %+d faces, volume change %.2e relative (raw defects %d non-manifold / %d '
                  'flipped / %d boundary); every count after this line is the repair\'s, not the build\'s'
                  % (LAST['repair']['faces'], LAST['repair']['rel'], c['nonmanifold_edges'], c['flipped_edges'], c['boundary_edges']),
                  file=__import__('sys').stderr)
    return _compact(V, F)


# ----------------------------------------------------------------------------- booleans
import warnings


class SizeRefusal(RuntimeError):
    """REFUSED BEFORE THE ALLOCATION, not after it. The broad phase is about to build an array whose size is a product of the
    two operands' face counts, which for coincident or coplanar sheets is unbounded in practice: a box unioned with a cylinder
    whose end caps lie in the same plane as the box's face produced a 1.9 GB request on a 2 GB box and the process was KILLED,
    which is an outage for every other lane sharing the machine, not a result for this one. A refusal is a result.

    The message names the degeneracy and says the allocation was NOT attempted, so it cannot be mistaken for a size-limit
    refusal on a body that is not coplanar."""

class InputError(ValueError):
    """Raised when an operand is not a valid closed, outward-oriented solid. The tool never repairs input silently."""


STRICT = True      # False: old behaviour (silently flip inverted shells); open meshes still raise


_TRUSTED = {}   # id(V) -> (weakref, V.sum(), len(F)): our own boolean results, already known to be free of self-intersection


def _trust(M):
    V, F = M
    try: _TRUSTED[id(V)] = (weakref.ref(V), float(V.sum()), len(F))
    except TypeError: pass
    return M


def _is_trusted(V, F):
    t = _TRUSTED.get(id(V))
    return bool(t and t[0]() is V and t[1] == float(V.sum()) and t[2] == len(F))


def _seg_tri(P0, P1, T, eps=1e-6):
    """Vectorised segment P0P1 against triangles T (n,3,3): True where the open segment pierces the triangle's interior
    (Moller-Trumbore on the segment; ends, rim and parallel cases do not count)."""
    D = P1 - P0; e1 = T[:, 1] - T[:, 0]; e2 = T[:, 2] - T[:, 0]
    h = np.cross(D, e2); a = np.einsum('ij,ij->i', e1, h)
    ok = np.abs(a) > 1e-14 * (np.linalg.norm(e1, axis=1) * np.linalg.norm(D, axis=1) * np.linalg.norm(e2, axis=1) + 1e-300)
    f = np.where(ok, 1.0 / np.where(ok, a, 1.0), 0.0); sv = P0 - T[:, 0]
    u = f * np.einsum('ij,ij->i', sv, h); q = np.cross(sv, e1); v = f * np.einsum('ij,ij->i', D, q); t = f * np.einsum('ij,ij->i', e2, q)
    return ok & (u > eps) & (v > eps) & (u + v < 1 - eps) & (t > eps) & (t < 1 - eps)


def self_intersection_report(M, tol_factor=0.02, chunk=20000, max_hits=200000):
    """Self-intersection of one mesh. Algorithm borrowed from formcheck1.self_intersections (the form validator's detector):
    KDTree broad phase on triangle centroids, pairs that share a vertex excluded, 'duplicate' = three vertices in the same
    places as another face's (nominated by a hash at tol_factor x median edge, CONFIRMED against the triangles' own edge length; any order/winding), 'crossing' counted
    separately. ONE CHANGE from that detector: its crossing test (both triangles straddle the other's plane by more than the
    tolerance) is necessary but not sufficient, and it flagged the 18 pairs around a legitimate concave union edge as crossing. Here
    a pair that passes the straddle test must also have an edge of one piercing the interior of the other, so the count is of
    triangles that really pass through each other. Known limit (same as formcheck1): a coplanar partial overlap that is not an
    exact duplicate is not detected."""
    V, F = _asmesh(M)
    tri = V[F]; el = np.linalg.norm(tri - tri[:, [1, 2, 0]], axis=2).ravel(); med = float(np.median(el)); tol = tol_factor * med
    C = tri.mean(1); rad = np.linalg.norm(tri - C[:, None, :], axis=2).max(1)
    q = np.round(V / max(tol, 1e-12)).astype(np.int64); keys = np.sort(q[F], axis=1)
    _, inv, cnt = np.unique(keys, axis=0, return_inverse=True, return_counts=True); inv = inv.ravel()
    # The hash only NOMINATES: with a 2%-of-median-edge cell, small triangles (intersection slivers on a mesh with a wide edge-size
    # range) land in one cell without being duplicates (measured: 14 of 14 flagged faces were false in a cylinder/prism union whose
    # median edge was 0.11 and whose slivers were 1e-3). A nominated pair counts only if one's vertices sit on the other's within
    # 10% of the shorter triangle's shortest edge, in some vertex order.
    import itertools
    n_dup = 0; dup_at = None; dup_set = np.zeros(len(F), bool)
    for g in np.nonzero(cnt > 1)[0]:
        mem = np.nonzero(inv == g)[0]
        for a_, b_ in itertools.combinations(mem[:50], 2):
            tol_p = 0.1 * min(el.reshape(-1, 3)[a_].min(), el.reshape(-1, 3)[b_].min())
            if min(np.linalg.norm(tri[a_] - tri[b_][list(p)], axis=1).max() for p in itertools.permutations(range(3))) <= tol_p:
                dup_set[a_] = dup_set[b_] = True
    n_dup = int(dup_set.sum())
    if n_dup: dup_at = C[int(np.nonzero(dup_set)[0][0])].tolist()
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-300)
    hits = []
    # Broad phase by SIZE CLASS (log2 of the triangle's circumradius). formcheck1 uses one radius for everything (2 x the 99th percentile
    # of radii); on a mesh whose small triangles are 96% of the count and whose large ones are 4%, every small centroid then finds
    # thousands of large-radius neighbours: measured 1.2 GB at 50,400 triangles (a 240,000-triangle tower subtract peaked at 1.25 GB).
    # Here a pair is looked up with the two classes' own maximum radii, so the candidate count follows real proximity.
    cls = np.floor(np.log2(np.maximum(rad, 1e-300) / max(rad.min(), 1e-300))).astype(np.int64)
    uc = np.unique(cls); members = {c: np.nonzero(cls == c)[0] for c in uc}
    trees = {c: cKDTree(C[members[c]]) for c in uc}; rmax = {c: float(rad[members[c]].max()) for c in uc}
    for ca in uc:
        ma = members[ca]
        for cb in uc:
            if cb < ca: continue
            r_ab = rmax[ca] + rmax[cb] + tol
            for i0 in range(0, len(ma), chunk):
                idx = ma[i0:i0 + chunk]
                cand = trees[cb].query_ball_point(C[idx], r_ab)
                lens = np.fromiter((len(l) for l in cand), np.int64, len(cand))
                if lens.sum() == 0: continue
                pi = np.repeat(idx, lens); pj = members[cb][np.fromiter((x for l in cand for x in l), np.int64, int(lens.sum()))]
                k = (pj > pi) if ca == cb else np.ones(len(pi), bool)
                pi, pj = pi[k], pj[k]
                if not len(pi): continue
                k = np.linalg.norm(C[pi] - C[pj], axis=1) < (rad[pi] + rad[pj] + tol); pi, pj = pi[k], pj[k]
                sh = np.zeros(len(pi), bool)
                for a_ in range(3):
                    for b_ in range(3): sh |= (F[pi, a_] == F[pj, b_])
                pi, pj = pi[~sh], pj[~sh]
                if not len(pi): continue
                dj = np.stack([np.einsum('ij,ij->i', n[pi], tri[pj, m] - tri[pi, 0]) for m in range(3)], 1)
                di = np.stack([np.einsum('ij,ij->i', n[pj], tri[pi, m] - tri[pj, 0]) for m in range(3)], 1)
                k = (dj.max(1) > tol) & (dj.min(1) < -tol) & (di.max(1) > tol) & (di.min(1) < -tol); pi, pj = pi[k], pj[k]
                if not len(pi): continue
                pierce = np.zeros(len(pi), bool)
                for m in range(3):
                    m2 = (m + 1) % 3
                    pierce |= _seg_tri(tri[pi, m], tri[pi, m2], tri[pj]) | _seg_tri(tri[pj, m], tri[pj, m2], tri[pi])
                if pierce.any(): hits.append(np.stack([pi[pierce], pj[pierce]], 1))
                if sum(len(h) for h in hits) > max_hits: break
    H = np.concatenate(hits, 0) if hits else np.zeros((0, 2), np.int64)
    return dict(verdict='FAIL' if (len(H) or n_dup) else 'PASS', tol=tol, median_edge=med, n_crossing_pairs=int(len(H)), n_duplicate_faces=n_dup,
                crossing_at=(C[H[0, 0]].tolist() if len(H) else None), duplicate_at=dup_at,
                note='coplanar partial overlap that is not an exact duplicate is not detected')


def validate(M, name='mesh', self_intersection=True):
    """Raise InputError saying exactly what is wrong with an operand. Returns (V, F). self_intersection=False skips the
    (costlier) self-intersection test; our own boolean results are known good and skip it automatically."""
    V, F = _asmesh(M); bad = []
    if len(F) == 0: raise InputError('%s: no triangles' % name)
    if not np.isfinite(V).all(): bad.append('%d non-finite vertex coordinates' % int((~np.isfinite(V).all(1)).sum()))
    if F.min() < 0 or F.max() >= len(V): raise InputError('%s: face indices out of range [0, %d)' % (name, len(V)))
    p = V[F]; ar = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1)
    sc = _scale((V, F))
    nz = int((ar <= 1e-14 * sc * sc).sum())
    if nz: warnings.warn('%s has %d degenerate (zero-area) triangles; they are tolerated, call fix_degenerate() to remove them' % (name, nz))
    Vw, Fw = weld((V, F), 1e-9 * sc)
    c = check((Vw, Fw))
    if c['boundary_edges']: bad.append('%d open boundary edges (mesh is not closed; sheets/splat surfaces are not solids)' % c['boundary_edges'])
    if c['nonmanifold_edges']: bad.append('%d non-manifold edges (>2 faces share an edge)' % c['nonmanifold_edges'])
    if c['flipped_edges']: bad.append('%d edges with inconsistent winding (some faces are flipped relative to neighbours)' % c['flipped_edges'])
    if not bad and STRICT and c['volume'] < 0: bad.append('shell is inside-out (negative volume %.4g); normals must point outward' % c['volume'])
    if not bad and self_intersection and _is_trusted(*_asmesh(M)):
        # our own boolean result: the crossing test is skipped (that is what _trust buys) but the skip is RECORDED and the cheap
        # duplicate-face test still runs, so a trusted mesh cannot look identical to a clean one. A and B of the eagle crossing
        # pair carry 25 and 8 duplicate faces that only a cold validate sees; this is what makes them visible in-process.
        import sys
        nd = duplicate_triples((Vw, Fw))
        LAST['trust_skipped_faces'] = len(Fw); LAST['trust_duplicate_faces'] = nd
        if not QUIET_TRUST:
            print('bool1.validate: %s is a trusted boolean result: crossing test skipped on %d faces; duplicate triples %d; '
                  'coincident triangles NOT tested (that is the skipped pass); stage: post-weld at 1e-9 x scale'
                  % (name, len(Fw), nd), file=sys.stderr)
        if nd:
            warnings.warn('%s: %d duplicate triples (identical vertex triples) on a trusted boolean result; coincident triangles were '
                          'not tested because the crossing pass was skipped, so this is the only structural check the mesh got' % (name, nd))
    elif not bad and self_intersection:
        si = self_intersection_report((Vw, Fw))
        if si['verdict'] == 'FAIL':
            bad.append('the mesh passes through itself: %d crossing triangle pairs, %d duplicate faces (first near %s); a boolean on it is undefined'
                       % (si['n_crossing_pairs'], si['n_duplicate_faces'], np.round(si['crossing_at'] or si['duplicate_at'] or [0, 0, 0], 4).tolist()))
    db = debris_report((Vw, Fw))
    if db:
        txt = ('%d debris component(s) that cannot be a solid (%s); a fragment of fewer than %d faces or a component below %g of the '
               'mesh volume is not material' % (len(db), ', '.join('%d faces, volume %.2e at %s' % (x['faces'], x['volume'], x['at']) for x in db[:3]),
                                                 DEBRIS_FACES, DEBRIS_VOL_REL))
        LAST['debris'] = db
        if _is_trusted(*_asmesh(M)):
            warnings.warn('%s: %s' % (name, txt))       # our own result: reported, not refused (the ladder must be fixed, not the test)
        else:
            bad.append(txt)                              # an operand that arrives with debris is refused by name
    if bad: raise InputError('%s is not a valid solid: ' % name + '; '.join(bad))
    return V, F


def quality(M, thresh=10.0):
    """Triangle aspect = longest edge^2 * sqrt(3) / (4 * area): 1 for equilateral, large for slivers.
    Threshold 10 is about a 1:5 isoceles needle; shading interpolation visibly bands beyond it. Returns worst, count > thresh, p99."""
    V, F = _asmesh(M); p = V[F]
    e = np.stack([np.linalg.norm(p[:, 1] - p[:, 0], axis=1), np.linalg.norm(p[:, 2] - p[:, 1], axis=1), np.linalg.norm(p[:, 0] - p[:, 2], axis=1)], 1)
    ar = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) / 2
    asp = e.max(1) ** 2 * np.sqrt(3) / (4 * np.maximum(ar, 1e-300))
    return dict(worst=float(asp.max()), over=int((asp > thresh).sum()), thresh=thresh, p99=float(np.percentile(asp, 99)), tris=len(F))


def _bool_once(A, B, op, tol=None, wmult=1.0, _nudged=False):
    import time
    t0 = time.time()
    A = orient(weld(_asmesh(A), 1e-12 + 0)); B = orient(weld(_asmesh(B), 1e-12 + 0))
    # CANONICAL ORIGIN: the broad phase's cell boundaries are a function of absolute coordinates, so the same relative geometry at a
    # different world position could give a different topology (measured 4 Dec: one rigid shift in six moved the raw count from 3/6 to
    # 4/8). Translate the pair so the combined bbox minimum is at the origin, run, translate back: translation-invariant by construction.
    _org = np.minimum(A[0].min(0), B[0].min(0))
    A = (A[0] - _org, A[1]); B = (B[0] - _org, B[1])
    scale = _scale(A, B); tol = tol or TOL_REL * scale; wtol = max(WTOL_REL * wmult * scale, 2 * tol)   # tol: side tests, wtol: weld / T-junction merge
    A = weld(A, tol); B = weld(B, tol)
    PA, PB = A[0][A[1]], B[0][B[1]]
    ia, ib = _pairs(PA, PB, tol)
    t1 = time.time()
    trA, paA, tgA = _split_pieces(PA, PB, ia, ib, tol)
    trB, paB, tgB = _split_pieces(PB, PA, ib, ia, tol)
    t2 = time.time()
    inA = _classify(PA, B, trA, tgA); inB = _classify(PB, A, trB, tgB)
    t3 = time.time()
    if op == 'union':
        kA = ((tgA == 0) & ~inA) | (tgA == 1); kB = (tgB == 0) & ~inB; flipB = False
    elif op == 'subtract':
        kA = ((tgA == 0) & ~inA) | (tgA == -1); kB = (tgB == 0) & inB; flipB = True
    elif op == 'intersect':
        kA = ((tgA == 0) & inA) | (tgA == 1); kB = (tgB == 0) & inB; flipB = False
    else: raise ValueError(op)
    # FLUX: the first-order volume cost of translating the SECOND operand, measured on faces this call has already built and
    # classified. It is the only volume cost available when the result is defective, because a defective surface has no volume
    # (the divergence sum needs closure AND consistent winding, and this is the path a defect takes). dV = flux . delta, with the
    # sign of the region the operation changes: union and intersect add the outside / inside part of B, subtract removes it.
    _tf = trB[kB]
    if len(_tf):
        _fl = 0.5 * np.cross(_tf[:, 1] - _tf[:, 0], _tf[:, 2] - _tf[:, 0]).sum(0)
    else:
        _fl = np.zeros(3)
    LAST['flux'] = dict(vector=[float(_fl[0]), float(_fl[1]), float(_fl[2])],
                        sign=(-1.0 if op == 'subtract' else 1.0), faces=int(len(_tf)))
    tb = trB[kB]
    if flipB: tb = tb[:, [0, 2, 1]]
    T = np.concatenate([trA[kA], tb]).reshape(-1, 3)
    n = len(T)
    if n == 0:
        LAST.update(op=op, pairs=len(ia), tris=0, t_broad=t1 - t0, t_split=t2 - t1, t_classify=t3 - t2, t_total=time.time() - t0)
        return np.zeros((0, 3)), np.zeros((0, 3), np.int64)
    Vall = T.reshape(-1, 3); Fall = np.arange(len(Vall)).reshape(-1, 3)
    _side = np.concatenate([np.zeros(int(np.count_nonzero(kA)), np.int8), np.ones(int(np.count_nonzero(kB)), np.int8)])
    if CLASSIFY_ON_DEFECT:
        V, F = _cleanup(Vall, Fall, wtol, side=_side, other=(A, B))   # A and B here are the translated, welded operands: the frame the pieces live in
    else:
        V, F = _cleanup(Vall, Fall, wtol)                            # channel OFF by default: measured harm, see CLASSIFY_ON_DEFECT
    # A T-JUNCTION THE CLEANUP ITSELF LEAVES (measured 11:53 PM 4 Dec). On the pinned contact-set defect the final mesh has 3 boundary
    # edges forming one closed 3-edge loop, and a SECOND run of _fix_tjunctions on that same final mesh closes it: 7381 faces / 3 bnd ->
    # 7382 faces / 0 bnd / 0 nm, by adding two proper non-degenerate triangles (areas 1.364845e-04 and 1.192470e-01) in the second
    # contact plane, with the volume unchanged at 6423.699762. So the repair CAN close it and simply is not run again after the stage
    # that creates it. Guarded so the common path pays nothing and nothing can get worse: it runs only when boundary edges survive, and
    # its result is kept only when boundary edges strictly fall and non-manifold edges do not rise.
    _b0r, _n0r = _defect_counts(F)
    if _b0r:
        _V2r, _F2r = _call_tj(V, F, wtol)
        _b2r, _n2r = _defect_counts(_F2r)
        LAST['retj_b0'], LAST['retj_b1'] = _b0r, _b2r
        if _b2r < _b0r and _n2r <= _n0r:
            V, F = _V2r, _F2r
            # THE CLEANUP IS NOT THE LAST WORD ON THE BODY (measured 1:46 AM on the pass-through cut): this pass runs AFTER the
            # cleanup's post-repair area filter and its result no filter sees, so it returned a face of area 3.528e-18 on the
            # cutter's floor plane and the delivered body carried a degenerate face. Dropped here at the same threshold, and the
            # count recorded: a body whose closure depends on a face with no area is filled, not closed.
            # Measured consequence, and it is a correction rather than drift (main, 1:50 AM): an edge with exactly one incident face
            # stops being an edge at all when its only face is dropped, so union_step's open-boundary count falls by exactly 1
            # (45 -> 44). The 45 included an edge that existed only because a zero-area face was there.
            _pk = V[F]; _ark = np.linalg.norm(np.cross(_pk[:, 1] - _pk[:, 0], _pk[:, 2] - _pk[:, 0]), axis=1)
            _keepk = _ark > wtol * wtol * 0.01
            if not _keepk.all():
                # THE MOVEMENT IS ASSERTED, NOT OBSERVED (main, 1:50 AM). An edge with exactly one incident face stops being an edge
                # at all when its only face is dropped, so a count of open edges loses it: that is why union_step's operand reads 44
                # where it used to read 45. Assert the mechanism here, by index, on every run that drops a face - the edges owned
                # only by the dropped faces must be absent from the kept body, and the count of open edges must fall by the number
                # of them that were open.
                _ek = lambda FF: np.sort(FF[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), axis=1)
                _F2k = F[_keepk]
                _eb, _ea = _ek(F[~_keepk]), _ek(_F2k)
                _eakey = set(map(lambda r: (int(r[0]), int(r[1])), _ea))
                _gone = [e for e in _eb if (int(e[0]), int(e[1])) not in _eakey]
                _b_pre, _ = _defect_counts(F)
                _b_post, _ = _defect_counts(_F2k)
                LAST['retj_degenerate_dropped'] = int((~_keepk).sum())
                LAST['retj_degenerate_edges'] = len(_eb)
                LAST['retj_degenerate_edges_gone'] = len(_gone)
                LAST['retj_bnd_before_filter'], LAST['retj_bnd_after_filter'] = _b_pre, _b_post
                if not QUIET_RETRY:
                    print('bool1: second repair pass emitted %d face(s) with area <= %.3e (the cleanup already filtered its own output, so '
                          'nothing else would have caught these); dropped, with %d of their %d edges gone from the body - boundary edges %d -> %d'
                          % (int((~_keepk).sum()), wtol * wtol * 0.01, len(_gone), len(_eb), _b_pre, _b_post), file=__import__('sys').stderr)
                V, F = V, _F2k
    LAST.update(op=op, pairs=len(ia), pieces=len(trA) + len(trB), tris=len(F), t_broad=t1 - t0, t_split=t2 - t1, t_classify=t3 - t2,
                t_total=time.time() - t0, origin=np.round(_org, 9).tolist())
    # DEGENERATE SPLIT: a split landing within MARGIN_TOL of a vertex resolves differently depending on where the object sits in the
    # world. Break the tie deterministically with a scale-relative nudge and re-run once, printing it, rather than letting the
    # absolute position decide. (Not a claim of translation invariance: a claim that a degenerate configuration always resolves the same.)
    if _defects((V, F)) and not _nudged:
        m = split_margins(A, B, (V, F))
        m0 = float(m.min()) if len(m) else None
        LAST['split_min_margin'] = m0
        if m0 is not None and m0 < MARGIN_TOL:
            eps = NUDGE_OFF_GRID * _scale(A, B)
            d_ = np.array([0.3141592, 0.5773502, -0.7547096]); d_ /= np.linalg.norm(d_)
            # THIS NUDGE MOVES BOTH OPERANDS, SO IT CANNOT CHANGE A RELATIVE MARGIN (main, 05:38). The split margin is a function of
            # where the two operands sit relative to each other; adding the same vector to both leaves every relative distance
            # unchanged, so the retry is arithmetically incapable of changing what it was invoked to change. It is still attempted
            # once, because a weld or a rounding decision may depend on absolute position, but the outcome is MEASURED: if the margin
            # comes back identical, the retry did nothing, one line says so, and the un-nudged result is what is returned. A repair
            # attempt that cannot change the outcome must not be counted as one, and must not move the caller's geometry.
            A2 = (A[0] + eps * d_, A[1]); B2 = (B[0] + eps * d_, B[1])
            r2 = _bool_once(A2, B2, op, tol, wmult, _nudged=True)
            m2 = split_margins(A2, B2, r2)
            m2v = float(m2.min()) if len(m2) else None
            LAST['nudge_off_grid'] = eps
            LAST['nudge_changed_margin'] = bool(m2v is not None and m2v != m0)
            if not QUIET_RETRY:
                if LAST['nudge_changed_margin']:
                    print('bool1.%s: degenerate split (min margin %.6e < %.0e); a common nudge off grid %.2e m moved the margin to %.6e'
                          % (op, m0, MARGIN_TOL, eps, m2v), file=__import__('sys').stderr)
                else:
                    print('bool1.%s: degenerate split (min margin %.6e < %.0e). The only repair this branch performs is a COMMON '
                          'translation of both operands, which cannot change a relative margin, and the retry came back with the same '
                          'margin bit-identically (%.6e): no repair was made and the defect stands. NOT counted as an attempt.'
                          % (op, m0, MARGIN_TOL, float('nan') if m2v is None else m2v), file=__import__('sys').stderr)
            if LAST['nudge_changed_margin']:
                return r2[0] - eps * d_ + _org, r2[1]
            return V + _org, F
    return V + _org, F


NUDGE_OFF_GRID = 1e-7     # scale-relative epsilon used to break a split that lands within MARGIN_TOL of a vertex
MARGIN_TOL = 1e-6         # a split whose normalised distance to an edge endpoint is below this is degenerate


def split_margins(A, B, R):
    """For every vertex of R that lies on an edge of A or B (a split point), its distance to the nearest endpoint of that edge as a
    fraction of the edge length: min(t, 1-t). Returns the array of margins. Endpoint-coincident vertices (the operands' own vertices)
    are excluded. This measures how close each split came to a vertex, i.e. how degenerate the configuration is."""
    from scipy.spatial import cKDTree

    def ed(M):
        V, F = _asmesh(M); e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
        e = np.unique(np.sort(e, 1), axis=0); return V[e[:, 0]], V[e[:, 1]]
    Pa, Qa = ed(A); Pb, Qb = ed(B)
    S = np.vstack([Pa, Pb]); E = np.vstack([Qa, Qb])
    tr = cKDTree((S + E) / 2); V = _asmesh(R)[0]
    tv = cKDTree(np.vstack([Pa, Pb]))          # every operand vertex: a split landing near one is the degenerate coincidence
    _, idx = tr.query(V, k=3); out = []; fv = []
    for v, ii in zip(V, idx):
        for j in ii:
            a, b = S[j], E[j]; ab = b - a; L2 = ab @ ab
            t = float((v - a) @ ab) / L2; d = float(np.linalg.norm(v - (a + np.clip(t, 0, 1) * ab)))
            if d <= 1e-6 * np.sqrt(L2):
                if 1e-12 < t < 1 - 1e-12:
                    out.append(min(t, 1 - t))
                    dvv, _ = tv.query(v)
                    fv.append(float(dvv) / np.sqrt(L2))     # distance to the nearest operand vertex, in edge lengths
                break
    out = np.array(out); fv = np.array(fv)
    try:                                            # record both comparisons in the shared instrument, if it is importable
        from engine.thresholds import REC
        if len(out): REC.check('bool1/split_edge_param', float(out.min()), MARGIN_TOL)
        if len(fv): REC.check('bool1/split_to_operand_vertex', float(fv.min()), MARGIN_TOL)
    except ImportError:                             # no instrument on this path: the numbers are still returned below, unrecorded
        pass
    except Exception as _e:                         # ANY OTHER failure is a broken instrument, and it used to vanish here. A recorder
        print('bool1: threshold recording failed (%s: %s); the margins below are still returned, UNRECORDED' % (type(_e).__name__, _e))
    LAST['split_min_margin'] = float(out.min()) if len(out) else None
    LAST['split_min_to_vertex'] = float(fv.min()) if len(fv) else None
    return out


def _defects(M):
    c = check(M); return c['boundary_edges'] + c['nonmanifold_edges'] + c['flipped_edges']


def drop_fins(M):
    """Remove back-to-back duplicate faces: two faces on the same three vertices with opposite orientation enclose zero volume
    (a zero-thickness double-sided sheet) and make every edge they touch carry four faces. Removing both is exactly
    volume-preserving. Returns (V, F, n_pairs_removed); the input is returned untouched when there are none."""
    V, F = _asmesh(M)
    if len(F) == 0: return V, F, 0
    srt = np.sort(F, axis=1)
    # orientation parity of each face relative to its sorted vertex order: even permutation = +1
    par = np.where(((F[:, 0] > F[:, 1]) ^ (F[:, 1] > F[:, 2]) ^ (F[:, 0] > F[:, 2])), -1, 1)
    key = (srt[:, 0] * len(V) + srt[:, 1]) * len(V) + srt[:, 2]
    o = np.argsort(key, kind='stable'); ks = key[o]
    same = np.nonzero(ks[1:] == ks[:-1])[0]
    drop = np.zeros(len(F), bool); n = 0
    for s_ in same:
        i, j = o[s_], o[s_ + 1]
        if par[i] != par[j] and not drop[i] and not drop[j]:
            drop[i] = drop[j] = True; n += 1
    if not n: return V, F, 0
    return V, F[~drop], n


OUTPUT_TOL_VOL = 1e-4   # a re-weld candidate is accepted only if its volume is within this (relative) of the defective result's


def _describe(M):
    c = check(M)
    return '%d non-manifold edges (>2 faces on an edge), %d edges with inconsistent winding (flipped faces), %d boundary edges (holes)' % (
        c['nonmanifold_edges'], c['flipped_edges'], c['boundary_edges'])


QUIET_TRUST = False   # False: one stderr line whenever validate() skips the crossing test on a trusted result, with the count


def duplicate_triples(M):
    """Number of identical vertex triples appearing as more than one face: an exact index-level duplicate (no geometry, a cheap
    hash). NOT the same test as coincident_triangles(): distinct vertices can carry coincident triangles, which this does not see."""
    V, F = _asmesh(M)
    s = np.sort(F, axis=1); k = (s[:, 0] * len(V) + s[:, 1]) * len(V) + s[:, 2]
    _, c = np.unique(k, return_counts=True)
    return int((c > 1).sum())


def coincident_triangles(M, tol_factor=0.02):
    """Number of triangle pairs with distinct vertices but coincident geometry (same centroid and normal within tol). This is the
    geometric duplicate test inside self_intersection_report; it is the one that finds the eagle pair-union operands (25 and 8),
    while duplicate_triples() finds 0 on those same meshes. Two different questions, two different names."""
    si = self_intersection_report(M, tol_factor=tol_factor)
    return int(si['n_duplicate_faces'])   # STAGE: post-weld. Vertices 1e-9 apart were already welded into one index at construction,
    # so this counts distinct-but-coincident triangles; duplicate_triples() counts identical indices. Same mesh, different stage.


def _edge_multiplicities(M):
    """Histogram of face counts on the over-used edges: {3: n_edges_shared_by_3_faces, 4: ...}. An edge shared by exactly three
    faces is three sheets meeting along it, which has NO manifold resolution: any output that claims to be manifold there has moved
    the geometry. Refuse that configuration rather than repair it (main's ruling, 4 Dec)."""
    V, F = _asmesh(M)
    e = np.sort(F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), 1)
    k = e[:, 0] * len(V) + e[:, 1]
    u, c = np.unique(k, return_counts=True)
    out = {}
    for n in np.unique(c[c > 2]): out[int(n)] = int((c == n).sum())
    return out


def _face_components(V, F):
    """Face-connectivity components: faces are joined across edges that exactly two faces share. Over-used edges (3+ faces) are
    NOT joined across, so a defect cannot fuse two surfaces into one component."""
    e = F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
    key = np.sort(e, 1); key = key[:, 0] * len(V) + key[:, 1]
    order = np.argsort(key, kind='stable'); key = key[order]; half = order
    n = len(F); par = np.arange(n)
    def find(x):
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    start = 0
    while start < len(key):
        stop = start + 1
        while stop < len(key) and key[stop] == key[start]: stop += 1
        if stop - start == 2:
            a, b = int(half[start] // 3), int(half[start + 1] // 3)
            ra, rb = find(a), find(b)
            if ra != rb: par[ra] = rb
        start = stop
    lab = np.array([find(i) for i in range(n)])
    _, lab = np.unique(lab, return_inverse=True)
    return lab


def _edge_face_pair_geometry(V, F, faces):
    """MEASURED relationship between the faces that share one over-used edge: for every pair, the angle between their normals in
    degrees and the distance from one face's plane to the other's centroid. Sorted by angle, so entry 0 is the most nearly
    coincident pair. Coincident sheets read near 0 deg and 0 m; a surface cut across another reads tens of degrees. This reports a
    measurement and does not decide a remedy: the previous text here named "two coincident shells, a placement problem, move a
    sheet" from the component counts alone, and on the 64x18 step-4 case the faces are a transversal cut (56.4 deg, 4.795e-04 m
    from the nearest cutter face), so the message sent the reader at a placement problem that did not exist (main, 6:01 PM)."""
    p = V[F[faces]]
    cr = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    ar = np.linalg.norm(cr, axis=1) / 2
    n = cr / np.maximum(2 * ar, 1e-300)[:, None]
    cen = p.mean(1)
    # A FACE A MILLIONTH OF THE LARGEST ON THIS EDGE HAS NO RELIABLE NORMAL - its normal is the cross product of two nearly
    # collinear vectors, so it reports whatever the rounding gave it, and two such faces always look exactly coplanar. Comparing
    # them produces a confident 0.0 deg that means nothing. They are excluded from the comparison and their AREAS are printed
    # instead, because "three of the four faces have no area" is the measurement, and it is a different statement from "the
    # surfaces are coplanar".
    big = np.nonzero(ar >= 1e-6 * ar.max())[0] if len(ar) else np.array([], int)
    out = []
    for ia in range(len(big)):
        for ib in range(ia + 1, len(big)):
            a, b = int(big[ia]), int(big[ib])
            ang = float(np.degrees(np.arccos(np.clip(abs(float(n[a] @ n[b])), -1.0, 1.0))))
            off = float(abs((cen[b] - cen[a]) @ n[a]))
            out.append((ang, off))
    out.sort()
    return ar, out


def _defect_components(M):
    """For each over-used edge: its face count, where those faces sit in face-connectivity components, and the MEASURED angle and
    offset between the faces on it. The numbers are the report; no remedy is named, because the same component counts arise from a
    coincident placement and from a transversal cut and the two need opposite handling."""
    V, F = _asmesh(M); lab = _face_components(V, F)
    e = F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
    key = np.sort(e, 1); key = key[:, 0] * len(V) + key[:, 1]
    u, inv, cnt = np.unique(key, return_inverse=True, return_counts=True)
    out = []
    for k in np.nonzero(cnt > 2)[0]:
        faces = np.unique(np.nonzero(inv == k)[0] // 3)
        comps = sorted(int(c) for c in lab[faces])
        i, j = int(u[k] // len(V)), int(u[k] % len(V)); mid = (V[i] + V[j]) / 2.0
        groups = {}
        for c in comps: groups[c] = groups.get(c, 0) + 1
        split = sorted(groups.values(), reverse=True)
        areas, pairs = _edge_face_pair_geometry(V, F, faces)
        _nd = int((areas < 1e-6 * areas.max()).sum()) if len(areas) else 0
        verdict = ('%d face(s) on this edge, in %d component(s) of %s faces, areas %.3e..%.3e m2 (%d of them below a millionth of the '
                   'largest, so no reliable normal)' % (len(faces), len(groups), split, areas.min(), areas.max(), _nd))
        if pairs:
            verdict += ('; among the rest the closest pair is %.1f deg apart in normal direction and %.3e m from one face plane to the '
                        'other centroid (coincident sheets read near 0 and 0, a surface cut across another reads tens of degrees, and a '
                        'FAN of faces lying in one plane reads 0 and 0 as well - which is why the areas are printed beside the angle)'
                        % (pairs[0][0], pairs[0][1]))
        else:
            verdict += '; fewer than two of them have a usable normal, so there is no angle to report'
        out.append(dict(mid=mid, k=len(faces), components=comps, component_faces=split, pairs=pairs[:3], areas=areas, verdict=verdict))
    return out


DEBRIS_VOL_REL = 1e-9   # THE criterion: a component whose |signed volume| is below this fraction of the mesh's own cannot be material
DEBRIS_FACES = 4        # a hard guard only, set below a tetrahedron: fewer than 4 faces cannot be closed at all. The face count is
                        # CONTEXT printed beside the volume, never a criterion on its own - a tetrahedron is a solid with 4 faces, so a
                        # higher face threshold would refuse legitimate small components and get the check switched off.


def debris_report(M):
    """Components that cannot be a solid: fewer than DEBRIS_FACES faces, or |signed volume| below DEBRIS_VOL_REL of the mesh's own.
    The eagle crossing union emits 2, 2, 2 and 4-face fragments with volumes at 1e-19 next to a 25692-face surface; the component
    COUNT catches those only by accident, this catches them directly at every separation. Returns a list of dicts."""
    V, F = _asmesh(M); lab = _face_components(V, F)
    tot = abs(volume((V, F))) or 1.0
    out = []
    for c in np.unique(lab):
        m = lab == c; Fc = F[m]; nf = int(m.sum())
        v = volume((V, Fc)); idx = np.unique(Fc); mid = V[idx].mean(0)
        if nf < DEBRIS_FACES or abs(v) < DEBRIS_VOL_REL * tot:   # volume is the criterion; faces < 4 can only be unclosable
            out.append(dict(component=int(c), faces=nf, volume=v, at=np.round(mid, 5).tolist()))
    return out


def edge_report(M, p0, p1, tol=None):
    """Diagnose one edge by its two endpoints: the faces on it, their face-connectivity components, and whether each face has a
    COINCIDENT partner (distinct vertices, same geometry) among the others on that edge. That last number is what separates two
    coincident shells (every face has a partner: weld, the duplicate caps are not material) from genuinely concurrent sheets (no
    partners: no weld can help). Prints nothing; returns a dict."""
    V, F = _asmesh(M); p0 = np.asarray(p0, float); p1 = np.asarray(p1, float)
    if np.linalg.norm(p1 - p0) <= 1e-12 * _scale(M):
        raise ValueError('edge_report: the two endpoints are the same point, so the query carries no information - pass the edge\'s two '
                         'vertex coordinates (a query that cannot distinguish its own inputs cannot produce evidence)')
    tol = tol or 1e-6 * _scale(M)
    d0 = np.linalg.norm(V - p0, axis=1); d1 = np.linalg.norm(V - p1, axis=1)
    i0 = int(np.argmin(d0)); i1 = int(np.argmin(d1))
    if d0[i0] > 1e-3 * _scale(M) or d1[i1] > 1e-3 * _scale(M):
        raise ValueError('edge_report: no vertex within 1e-3 of scene scale of both endpoints (nearest %.3g, %.3g)' % (d0[i0], d1[i1]))
    want = {i0, i1}
    faces = [k for k in range(len(F)) if want <= set(int(x) for x in F[k])]
    lab = _face_components(V, F)
    cen = V[F].mean(1); nor = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    nor = nor / np.maximum(np.linalg.norm(nor, axis=1), 1e-300)[:, None]
    partners = {}
    for k in faces:
        c = [j for j in faces if j != k and np.linalg.norm(cen[j] - cen[k]) <= tol
             and abs(float(nor[j] @ nor[k])) > 1 - 1e-6]
        partners[k] = c
    return dict(vertices=(i0, i1), length=float(np.linalg.norm(V[i0] - V[i1])), faces=faces,
                components=[int(lab[k]) for k in faces], coincident_partners=partners,
                verdict=('two coincident shells: every face has a coincident partner, so the duplicate pair is not material - weld'
                         if faces and all(partners[k] for k in faces) else
                         'no coincident partners: the faces are genuinely concurrent - no weld can help, the scene must move a sheet'))


DOUBLED_TOL_FACTOR = 1e-3   # coincidence tolerance as a fraction of the median edge (STATED, not scene-relative: on the tower mesh
                           # the real doubled pair's centroids are 3.7e-5 m apart while 1e-9 x scene scale would be 5e-8 - a tolerance
                           # 700x too tight, which reports the defect as clean)
DOUBLED_AREA_REL = 1e-3    # equal area to this relative difference (tower's real pair: 0.015600 vs 0.015611, 7e-4 apart)
# A SLIVER IS A FACE WHOSE WIDTH IS BELOW ONE CELL, decided PER FACE against the mesh before any pairing (main, 4:33 PM: an area
# ratio against the median face is a proxy that drifts with tessellation density, and a sliver is a property of a face, not a pair).
# width = 2 x area / longest edge. Measured: fin union 1065 faces below one cell (p1 width 0.03 cells, median 284 cells); tower 1525.
SLIVER_WIDTH_CELLS = 1.0


def coincident_face_report(M, tol_factor=DOUBLED_TOL_FACTOR, area_rel=DOUBLED_AREA_REL):
    """Faces that lie on top of each other, sorted into the three DIFFERENT conditions they are, because only one of them can be
    dropped and even that one only in a special case.

      sheet     coincident + OPPOSITE normals + EQUAL area + THE SAME TRIANGLE: a doubled sheet. The only droppable case.
      fold      coincident + OPPOSITE normals + EQUAL area + ONE SHARED EDGE and a different third vertex: a ZERO-THICKNESS FOLD -
                the surface goes out along one triangle and comes back along the other. Manifold by construction (which is why the
                stored mesh reads 0 non-manifold), and the weld is what breaks it. NOT droppable: the fold is load-bearing topology
                and removing it opens the surface. It has to be moved. (The tower's pair 42097/42098 is this, not a doubled sheet;
                main's correction, 4:32 PM - the name was driving the wrong remedy.)
      stacked   coincident + OPPOSITE normals + EQUAL area + NO SHARED VERTEX: two separate sheets on top of each other. Dropping
                both removes two surfaces, so it is named, not dropped.
      duplicate coincident + SAME normal: a surface laid twice, same side out. Dropping both removes material.
      partial   coincident + OPPOSITE normals + UNEQUAL area: a partial overlap. Dropping both removes material.
      sliver    coincident, but at least one of the two faces is a SLIVER by its own width (below one cell) - decided per face, so a
                sliver can never reach the partial bucket.

    Two stages, kept apart: a grid on centroids at the tolerance GENERATES candidates, comparing each face with its own cell and the
    26 neighbours so no true pair is split across a bucket boundary; exact geometry DECIDES - vertex-set agreement within 10% of the
    shorter face's shortest edge (the same confirmation self_intersection_report uses), then normal sign and area.

    Centroid coincidence alone is NOT coincidence: on the tower mesh it nominates 62 'pairs' that are all slivers 1e-4 m apart with
    areas 1e-6..1e-5, which is small triangles near each other, not two sheets on top of each other. Requiring the vertex sets to
    agree is what separates them (tower: 5 real pairs, 62 sliver nominations rejected).

    Replaces drop_fins' index-only test where vertices are distinct: drop_fins removes 0 pairs on the tower mesh, which carries 10
    coincident faces (4 same-normal pairs + 1 cancelling pair at 0.0156 m2)."""
    V, F = _asmesh(M)
    if len(F) == 0: return dict(sheet=[], fold=[], stacked=[], duplicate=[], partial=[], sliver=[], rejected=0, tol=0.0,
                               median_edge=0.0, n_sliver_faces=0, sliver_width_range=(0.0, 0.0))
    tri = V[F]; el = np.linalg.norm(tri - tri[:, [1, 2, 0]], axis=2)
    med = float(np.median(el)); tol = tol_factor * med
    cen = tri.mean(1); cr = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    ar = np.linalg.norm(cr, axis=1) / 2; nrm = cr / np.maximum(2 * ar, 1e-300)[:, None]
    # CANDIDATES: a KD-tree on centroids at the tolerance. No grid, so there is no cell boundary for a true pair to fall across
    # (the fault main named in the rounded-hash plan, and the reason the int64 flat key before it collided silently).
    cand = cKDTree(cen).query_pairs(tol, output_type='ndarray') if len(F) > 1 else np.zeros((0, 2), np.int64)
    wid = 2 * ar / np.maximum(el.max(1), 1e-300)          # face width; one cell is tol
    sliver_face = wid < SLIVER_WIDTH_CELLS * tol
    n_sliv_faces = int(sliver_face.sum())
    sliv_w = wid[sliver_face]
    sheet = []; fold = []; stacked = []; dup = []; part = []; sliv = []; rejected = 0
    if len(cand):
        pi, pj = cand[:, 0], cand[:, 1]
        # DECISION, exact and vectorised: the vertex sets must agree within 10% of the shorter face's shortest edge, in some order
        best = None
        for perm in ((0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0)):
            d = np.linalg.norm(tri[pi] - tri[pj][:, list(perm)], axis=2).max(1)
            best = d if best is None else np.minimum(best, d)
        keep = best <= 0.1 * np.minimum(el[pi].min(1), el[pj].min(1))
        rejected = int((~keep).sum())
        pi, pj = pi[keep], pj[keep]
        dot = np.einsum('ij,ij->i', nrm[pi], nrm[pj])
        amax = np.maximum(ar[pi], ar[pj]); amin = np.minimum(ar[pi], ar[pj])
        equal = (amax - amin) <= area_rel * amax
        is_sliv = sliver_face[pi] | sliver_face[pj]
        shared = np.array([len(set(F[a].tolist()) & set(F[b].tolist())) for a, b in zip(pi.tolist(), pj.tolist())], np.int64) \
            if len(pi) else np.zeros(0, np.int64)
        for a, b, d_, eq, sl, sh, aa in zip(pi.tolist(), pj.tolist(), dot.tolist(), equal.tolist(), is_sliv.tolist(),
                                            shared.tolist(), ar[pi].tolist()):
            if sl: sliv.append((a, b, float(aa))); continue
            if not eq: part.append((a, b, float(aa))); continue
            if d_ < -1 + 1e-6: (sheet if sh == 3 else fold if sh == 2 else stacked).append((a, b, float(aa)))
            elif d_ > 1 - 1e-6: dup.append((a, b, float(aa)))
    return dict(sheet=sheet, fold=fold, stacked=stacked, duplicate=dup, partial=part, sliver=sliv, rejected=rejected, tol=tol,
                median_edge=med, n_sliver_faces=n_sliv_faces,
                sliver_width_range=((float(sliv_w.min()), float(sliv_w.max())) if len(sliv_w) else (0.0, 0.0)))


# A KERNEL PARAMETER, NAMED AND DEFAULTED AGAINST A CELL, not a bare number (main's decision, 5:35 PM): when two sheets come within this
# fraction of a meshing cell of each other at a junction, the kernel MERGES them and PRINTS the amount merged. Measured 5:35 PM at step 4 of
# the 64x18 row: blade 2's sheet and blade 4's sheet pass 4.715e-06 m apart against a median face edge of 3.75e-03 m, which is 1.26e-3 of a
# cell - 4.7 microns in a 3.75 mm cell. At any resolution this project meshes at, those are the same surface, and the kernel is the only thing
# in the pipeline that can tell them apart. The alternatives were REFUSE (defensible, and it makes the kernel weaker than the objects it is
# for) and PUSH THE OPERANDS APART (rejected: it changes the input to make the test pass, the same fault as the nudge that was hiding step 4).
# The merge is LOCAL: only vertices incident to an over-used edge are considered, because a blanket weld at this tolerance is what produced 6
# non-manifold and 12 flipped edges on the tower mesh at 1e-5 x scale.
GRAZE_MERGE_CELL_FRACTION = 2e-3


def merge_grazing_vertices(M, cell_fraction=None, quiet=False):
    """Merge vertices that are within cell_fraction x the mesh's median face edge of each other AND incident to an over-used edge, then drop
    the faces that collapse to a repeated index. Local by construction: the vertex pool is the vertices of the faces on edges carrying more
    than two faces, so a whole-mesh weld never happens here. Returns (V, F, n_pairs_merged, max_distance_merged).

    MEASURED 5:36 PM AND IT DOES NOT FIX THE STEP-4 DEFECT - IT MAKES IT WORSE, so it is NOT wired into _bool2. On the step-4 result it
    merges one pair at 4.715e-06 m (cf 2e-3 and 5e-3 both) with the volume unchanged to 4.2e-19, and the result goes from 1 non-manifold
    edge and 2 inconsistent-winding edges to TWO non-manifold edges and FOUR. At cf 1e-3 it merges nothing and the defect is unchanged.
    So the step-4 structure is not two sheets grazing: the two vertices are 4.7e-06 apart, but merging them collapses faces in a fan that
    already has four faces on one edge, which reproduces the fault on the neighbouring edges. Kept in the tree as a measured instrument
    with its result stated, not as a repair."""
    V, F = _asmesh(M)
    cf = GRAZE_MERGE_CELL_FRACTION if cell_fraction is None else float(cell_fraction)
    if len(F) < 2: return V, F, 0, 0.0
    tri = V[F]
    med = float(np.median(np.linalg.norm(tri - tri[:, [1, 2, 0]], axis=2)))
    tol = cf * med
    emap = {}
    for fi, t in enumerate(F):
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            emap.setdefault((min(a, b), max(a, b)), []).append(int(fi))
    bad = [e for e, l in emap.items() if len(l) > 2]
    if not bad: return V, F, 0, 0.0
    pool = sorted({int(v) for e in bad for v in e} | {int(v) for e in bad for f in emap[e] for v in F[f]})
    P = V[np.array(pool)]
    pairs = cKDTree(P).query_pairs(tol, output_type='ndarray')
    if not len(pairs): return V, F, 0, 0.0
    par = {v: v for v in pool}

    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]; x = par[x]
        return x
    dists = []
    for i, j in pairs:
        a, b = pool[int(i)], pool[int(j)]
        ra, rb = find(a), find(b)
        if ra != rb:
            par[max(ra, rb)] = min(ra, rb); dists.append(float(np.linalg.norm(V[a] - V[b])))
    if not dists: return V, F, 0, 0.0
    F2 = F.copy()
    for v in pool:
        r = find(v)
        if r != v: F2[F2 == v] = r
    keep = (F2[:, 0] != F2[:, 1]) & (F2[:, 1] != F2[:, 2]) & (F2[:, 0] != F2[:, 2])
    F2 = F2[keep]
    if not quiet:
        print('bool1: merged %d grazing vertex pair(s) at %.2e m (%.2e x the median face edge %.2e m), largest %.3e m, dropped %d collapsed '
              'face(s)' % (len(dists), tol, cf, med, max(dists), int((~keep).sum())), file=__import__('sys').stderr)
    return V, F2, len(dists), max(dists)


def resolve_fold_flaps(M, max_rounds=4):
    """Remove a CLOSED ZERO-THICKNESS APPENDAGE and retriangulate its footprint. Found from the DEFECT, not from a coincidence bucket:
    a fold pair (two faces, opposite normals, one shared edge) is normally load-bearing topology and must be moved, not cut. The one
    case that can be cut is when the two faces' OTHER edges each land on the SAME pair of outer faces - then the pair is a flap sewn
    onto the surface along both outer edges, the surface is doubled there, and removing the pair leaves a four-edge hole bounded by
    those outer faces. The hole is retriangulated with the diagonal that does not already exist as an edge (choosing the existing one
    would put four faces back on the defect edge), and each new triangle is wound to agree with the faces across its boundary edges.
    Volume-preserving by construction: the pair is coincident, so it encloses nothing.

    Why the defect and not coincident_face_report: measured 5:26 PM, the flap's two faces are NOT a coincidence candidate at all - their
    centroids are further apart than the coincidence tolerance and their vertex sets differ, so the report never nominates them, and they
    are in neither 'fold' (their areas differ by 12%) nor 'partial'. The signature that identifies them is topological: two faces on one
    over-used edge whose outer edges land on the same two faces. Measured 5:21 PM on the four-blade eagle crossing result: 25694
    [6281,6282,12766] and 25695 [6281,12766,6283], outer neighbours 25564 and 25446 on both sides, boundary loop 6281-6282-12766-6283.
    Returns (V, F, n_resolved)."""
    V, F = _asmesh(M)
    if len(F) < 5: return V, F, 0
    emap = {}
    for fi, t in enumerate(F):
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            emap.setdefault((min(a, b), max(a, b)), []).append(int(fi))
    tri = V[F]
    pairs = []
    for e, lst in emap.items():
        if len(lst) > 2:
            for a in range(len(lst)):
                for b in range(a + 1, len(lst)):
                    pairs.append((lst[a], lst[b], e))
    drop = set(); add = []
    for f1, f2, shared_edge in pairs:
        if f1 in drop or f2 in drop: continue
        e1 = [(min(a, b), max(a, b)) for a, b in ((F[f1][0], F[f1][1]), (F[f1][1], F[f1][2]), (F[f1][2], F[f1][0]))]
        e2 = [(min(a, b), max(a, b)) for a, b in ((F[f2][0], F[f2][1]), (F[f2][1], F[f2][2]), (F[f2][2], F[f2][0]))]
        shared = set(e1) & set(e2)
        if len(shared) != 1 or shared_edge not in shared: continue
        n1 = np.cross(tri[f1][1] - tri[f1][0], tri[f1][2] - tri[f1][0])
        n2 = np.cross(tri[f2][1] - tri[f2][0], tri[f2][2] - tri[f2][0])
        if float(n1 @ n2) >= 0.0: continue
        outer = [e for e in e1 if e not in shared] + [e for e in e2 if e not in shared]
        nb = []; ok = True
        for e in outer:
            others = [g for g in emap.get(e, []) if g not in (f1, f2)]
            if len(others) != 1: ok = False; break
            nb.append(others[0])
        if not ok or len(set(nb)) != 2: continue
        loop = [outer[0][0], outer[0][1]]; rest = outer[1:]
        while rest:
            for i, e in enumerate(rest):
                if e[0] == loop[-1]: loop.append(e[1]); rest.pop(i); break
                if e[1] == loop[-1]: loop.append(e[0]); rest.pop(i); break
            else: ok = False; break
        if not ok or len(loop) != 5 or loop[0] != loop[-1]: continue
        quad = loop[:4]
        if len(set(quad)) != 4: continue
        def free(d):
            return len(emap.get((min(d), max(d)), [])) == 0
        def min_area(ts):
            return min(float(np.linalg.norm(np.cross(V[t[1]] - V[t[0]], V[t[2]] - V[t[0]])) / 2) for t in ts)
        opts = [((quad[0], quad[2]), [(quad[0], quad[1], quad[2]), (quad[0], quad[2], quad[3])]),
                ((quad[1], quad[3]), [(quad[0], quad[1], quad[3]), (quad[1], quad[2], quad[3])])]
        # TWO WAYS A FLAP CAN BE SEWN, and the measurement at 5:28 PM says which one this is. If a diagonal is free, the footprint is
        # open and the pair is retriangulated into it. If BOTH diagonals already exist, the pair's four outer edges are already covered
        # by its neighbours - the flap and those neighbours form a closed ZERO-VOLUME POCKET hung off the defect edge - and the repair is
        # to remove the pocket, not to add anything. Measured: quad 6281-6282-12766-6283 with diagonal (6281,12766) carrying the four
        # defect faces and diagonal (6282,6283) carrying the neighbours 25564 and 25446, whose only other edges are each other's. So the
        # pocket is exactly {25694, 25695, 25564, 25446} and peeling it leaves edge (6281,12766) with 25283 and 25565, manifold.
        opts = [o for o in opts if free(o[0]) and min_area(o[1]) > 0.0]
        if opts:
            diag, tris = max(opts, key=lambda o: min_area(o[1]))
            ref = np.zeros(3)
            for g in set(nb):
                tg = tri[g]; ref += np.cross(tg[1] - tg[0], tg[2] - tg[0])
            for t in tris:
                g = np.cross(V[t[1]] - V[t[0]], V[t[2]] - V[t[0]])
                add.append(t if float(g @ ref) >= 0.0 else (t[0], t[2], t[1]))
            drop.add(f1); drop.add(f2)
            continue
        # peel: remove the pair, then any face left hanging on an edge that now has exactly one face
        peel = {f1, f2}; frontier = {f1, f2}
        while frontier:
            nxt = set()
            for g in frontier:
                for a, b in ((F[g][0], F[g][1]), (F[g][1], F[g][2]), (F[g][2], F[g][0])):
                    e = (min(a, b), max(a, b))
                    rem = [h for h in emap.get(e, []) if h not in peel]
                    if len(rem) == 1 and rem[0] not in peel:
                        nxt.add(rem[0])
            peel |= nxt; frontier = nxt
        drop |= peel
    if not drop: return V, F, 0
    keep = [i for i in range(len(F)) if i not in drop]
    F2 = np.vstack([F[keep], np.array(add, np.int64)]) if add else F[keep]
    return V, F2, len(drop)


def drop_doubled_sheets(M, pairs=None):
    """Drop both faces of a cancelling doubled-sheet pair ONLY when they are the same triangle with opposite winding - that is the
    one case where removing both is provably closed and volume-preserving. A coincident-but-not-identical pair is REFUSED and
    reported: dropping it was measured on the tower mesh (faces 42097/42098, 0.0156 m2, opposite normals, 3.7e-5 m apart) and it
    opened 4 boundary edges and moved the volume by 1.09e-05. Returns (V, F, n_dropped, refused)."""
    V, F = _asmesh(M)
    if pairs is None: pairs = coincident_face_report(M)['sheet']
    if not pairs: return V, F, 0, []
    drop = np.zeros(len(F), bool); n = 0; refused = []
    for i, j, _a in pairs:
        if set(F[i].tolist()) == set(F[j].tolist()):
            drop[i] = drop[j] = True; n += 1
        else:
            refused.append((i, j, 'coincident but not the same triangle: dropping both opens the surface'))
    if not n: return V, F, 0, refused
    return V, F[~drop], n, refused


def _defect_sites(M, k=4):
    """Coordinates of the first bad edges of a defective result: list of (midpoint, edge length, how many bad edges share that
    midpoint). Used in the error message so a defect names a place, not only a count."""
    V, F = _asmesh(M)
    e = F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
    key = np.sort(e, 1); key = key[:, 0] * len(V) + key[:, 1]
    u, c = np.unique(key, return_counts=True)
    dk = e[:, 0] * len(V) + e[:, 1]; du, dc = np.unique(dk, return_counts=True)
    bad = np.concatenate([u[c > 2], u[c == 1], du[dc > 1]])
    if not len(bad): return []
    pts = {}
    for kk in bad:
        i, j = int(kk // len(V)), int(kk % len(V))
        mid = (V[i] + V[j]) / 2.0
        tag = tuple(np.round(mid, 6))
        pts.setdefault(tag, [mid, float(np.linalg.norm(V[i] - V[j])), 0])[2] += 1
    out = sorted(pts.values(), key=lambda t: -t[2])
    return [(t[0], t[1], t[2]) for t in out[:k]]


def _bool2(A, B, op, tol=None, retries=4, _verify_inner=False, allow_defect=None):
    validate(A, 'operand A'); validate(B, 'operand B (cutter)')
    """Run the boolean; if the result is not closed and manifold, retry with the second operand nudged by ~1e-5 of the scene
    size (moves a seam off a near-degenerate vertex), then with a coarser weld (x3, x10, x30, x100: a candidate counts only
    if it has zero defects AND its volume is within OUTPUT_TOL_VOL of the defective result, so a repair that cannot prove
    it did not break the mesh is not taken), and keep the cleanest result. If defects remain the result is still returned
    but a UserWarning names the three counts separately and LAST['defects'] is set: it is never silent. Set
    STRICT_OUTPUT = True to raise OutputError instead."""
    LAST.pop('reweld_mult', None); LAST.pop('fins_dropped', None); LAST.pop('retry_how', None)
    # THE SHIFT IS DECLARED FROM THE START, not only when one happens. A caller must be able to read it unconditionally and get
    # zero rather than a missing key, because a missing key reads as "no nudge" only to someone who knows the key exists.
    LAST['shift'] = dict(vector=[0.0, 0.0, 0.0], magnitude=0.0, attempt=0, retries=int(retries))
    best = _bool_once(A, B, op, tol); bd = _defects(best) if len(best[1]) else 0; bd_raw = bd   # raw = before any repair; every
    # report quotes BOTH from here on: a filter reported as a fix makes the queue look shorter than it is.
    if bd:
        # ZERO-VOLUME POCKET PEEL, BEFORE THE LADDER. A closed zero-thickness pocket hung off an over-used edge (two opposite-facing faces
        # whose outer edges are already covered by the same two neighbours) is a repair, not a nudge: it is taken only when it clears
        # EVERY defect and changes the volume by less than 1e-9 relative, otherwise the ladder runs as before on the original result.
        _v0 = volume(best)
        Vp, Fp, _npeel = resolve_fold_flaps(best)
        if _npeel:
            cand = _compact(Vp, Fp) if '_compact' in globals() else (Vp, Fp)
            _dv = abs(volume(cand) - _v0)
            if _defects(cand) == 0 and _dv <= 1e-9 * max(abs(_v0), 1e-300):
                LAST['pockets_peeled'] = _npeel; LAST['pockets_peeled_dv'] = _dv
                if not QUIET_RETRY:
                    print('bool1.%s: peeled %d face(s) of a closed zero-volume pocket on an over-used edge (raw defect %d, after peel 0), '
                          'volume change %.1e of %.6e' % (op, _npeel, bd_raw, _dv, _v0), file=__import__('sys').stderr)
                best = cand; bd = 0
    if bd == 0:
        # A CLEAN RESULT IS NOT A RESULT THAT NEEDS NO CLEANING: a fin (two faces on the same three vertices, opposite winding) is
        # perfectly manifold, so check() reports the result clean and the ladder below never runs the one step that removes it. Fin
        # dropping is volume-preserving and returns the input untouched when there are none, so it runs unconditionally.
        Vf, Ff, nf = drop_fins(best)
        if nf:
            best = _compact(Vf, Ff) if '_compact' in globals() else (Vf, Ff)
            LAST['fins_dropped'] = nf; LAST['fins_dropped_clean'] = True
            if not QUIET_RETRY:
                print('bool1.%s: %d fin pair(s) dropped from a CLEAN result (manifold, zero volume, invisible to the defect gate)' % (op, nf),
                      file=__import__('sys').stderr)
        ds = coincident_face_report(best)
        if ds['sheet'] or ds['fold'] or ds['stacked'] or ds['duplicate'] or ds['partial']:
            _a_all = [a for k_ in ('sheet', 'fold', 'stacked', 'duplicate', 'partial') for _i, _j, a in ds[k_]]
            LAST['doubled_sheet_areas'] = (min(_a_all), max(_a_all))
            LAST['doubled_sheets'] = dict(sheet=len(ds['sheet']), fold=len(ds['fold']), stacked=len(ds['stacked']),
                                          duplicate=len(ds['duplicate']), partial=len(ds['partial']), sliver=len(ds['sliver']),
                                          sliver_faces=ds['n_sliver_faces'])
            if not QUIET_RETRY:
                print('bool1.%s: NAMED CONDITION coincident faces on a CLEAN result: %d doubled sheet(s) [droppable], %d fold(s) '
                      '[NOT droppable, move it], %d stacked pair(s), %d same-normal duplicate(s), '
                      '%d partial overlap(s) [%d sliver pair(s) excluded: %d faces below one cell of width, %.1e..%.1e m] at tol %.2e m (%.1e x median edge), areas %.1e..%.1e m2. Manifold by this module\'s measure and NON-MANIFOLD '
                      'after any consumer welds it (measured on the tower mesh: weld at 1e-5 x scale merged 236 vertices and produced '
                      '6 non-manifold and 12 flipped edges, volume -2.3e-04). Not dropped: these faces are not the same triangle, so '
                      'removing both opens the surface (4 boundary edges, volume +1.09e-05). Move a sheet, do not weld.'
                      % (op, len(ds['sheet']), len(ds['fold']), len(ds['stacked']), len(ds['duplicate']), len(ds['partial']),
                         len(ds['sliver']), ds['n_sliver_faces'], ds['sliver_width_range'][0], ds['sliver_width_range'][1], ds['tol'], ds['tol'] / max(ds['median_edge'], 1e-300),
                         min(_a_all), max(_a_all)),
                      file=__import__('sys').stderr)
        LAST['retries'] = 0; LAST.pop('defects', None); return _trust(best) if len(best[1]) else best
    first = best; v_first = volume(first)
    Vf, Ff, nf = drop_fins(best)
    if nf:
        cand = _compact(Vf, Ff) if '_compact' in globals() else (Vf, Ff)
        if _defects(cand) == 0 and abs(volume(cand) - v_first) <= 1e-9 * max(abs(v_first), 1e-300):
            LAST['retries'] = 0; LAST['defects'] = 0; LAST['fins_dropped'] = nf
            if _verify_inner is False: _note_retry(op, 'fin drop (%d pairs)' % nf, v_first, cand, A, B, bd); _auto_verify(A, B, op, cand, tol)
            return _trust(cand)
    Bm = _asmesh(B); rng = np.random.default_rng(7); sc = _scale(_asmesh(A), Bm)
    # THE UN-NUDGED RESULT HAS NO VOLUME, so a nudge's cost cannot be measured against it. volume() is the divergence-theorem sum,
    # which is a volume only on a closed, consistently oriented surface, and this loop runs precisely because `first` is neither:
    # every defect _defects counts breaks the sum. Measured on a controlled case, a 10 mm box with ONE face reversed reports 333.3
    # instead of 1000, so a nudge whose true cost is 3.0e-4 relative came back as 2.0e-1 - 660x over. A gate on that number refuses
    # working geometry, which this change may not do, and the re-weld ladder below has been gating on the same number.
    # SO THE COST IS PREDICTED FROM GEOMETRY: dV/d(offset) = the sum of area-weighted outward normals over the part of the second
    # operand's surface that bounds the region the boolean changes (computed in _bool_once, stashed as LAST['flux']). First order
    # in the offset, exact as a derivative, and available on a result that has no volume. The denominator is the larger OPERAND,
    # which is a real volume because both operands are validated closed.
    _flux0 = LAST.get('flux')
    _last_m = None; _m_first = None
    _vbasis = max(abs(volume(_asmesh(A))), abs(volume(_asmesh(B)))) or 1.0
    for k in range(retries):
        off = rng.normal(size=3); off = off / np.linalg.norm(off) * 1e-5 * sc * (k + 1)
        if not QUIET_RETRY:
            # THE NUDGE IS PRINTED, because a retry line that says "attempt 3" and not where it moved cannot be reasoned
            # about afterwards. Deterministic by seed, so the same body explores the same directions every run.
            u = off / np.linalg.norm(off)
            print('bool1.%s: nudge attempt %d of %d, unit (%.4f, %.4f, %.4f), distance %.3e m (%.1e x scale)'
                  % (op, k + 1, retries, u[0], u[1], u[2], np.linalg.norm(off), 1e-5 * (k + 1)),
                  file=__import__('sys').stderr)
        r = _bool_once(A, (Bm[0] + off, Bm[1]), op, tol)
        _m_now = LAST.get('split_min_margin')
        if (_m_now is not None and _last_m is not None and _m_now == _last_m and not LAST.get('nudge_changed_margin', False)):
            # THE SAME MARGIN FROM A DIFFERENT DIRECTION IS NOT A NEW ATTEMPT. The margin did not move when the cutter moved, so it does
            # not depend on the cutter's position at all: every further direction explores the configuration already measured, and a log
            # line saying "attempt 3 of 4" for it would claim work that cannot be done. Stop and say so.
            if not QUIET_RETRY:
                # THE MOVEMENT IS MEASURED AGAINST THE FIRST ATTEMPT, NOT AGAINST THE PREVIOUS ONE. The first version of this line
                # compared the margin with itself and printed "moved by 0.0e+00", a number that measured nothing while looking like
                # evidence: the same defect as the hardcoded provenance sentence, one layer down.
                print('bool1.%s: attempt %d reproduced the degenerate split margin %.6e to the last digit with a different cutter offset; '
                      'against attempt 1 (%.6e) the margin moved by %.1e relative, so a further direction cannot change the outcome and '
                      'the remaining %d attempt(s) are not run'
                      % (op, k + 1, _m_now, _m_first,
                         abs(_m_now - _m_first) / max(abs(_m_first), 1e-300), retries - k - 1),
                      file=__import__('sys').stderr)
            LAST['ladder_stopped_early'] = int(k + 1)
            break
        _last_m = _m_now
        if _m_first is None and _m_now is not None:
            _m_first = _m_now
        _cr = check(r) if len(r[1]) else None
        d = (_cr['boundary_edges'] + _cr['nonmanifold_edges'] + _cr['flipped_edges']) if _cr else 0
        # A NUDGE THAT COSTS MORE VOLUME THAN THE ENGINE PROMISES IS NOT ACCEPTED. OUTPUT_TOL_VOL was applied to every re-weld
        # candidate and to nothing else, so the one path that MOVES the caller's geometry was the one path with no acceptance
        # rule. This is the engine becoming honest about its own tolerance, not a capability being lost: raising OUTPUT_TOL_VOL to
        # make a case pass again is the wrong answer, and docs/LOG_bool1.md says so beside the number.
        _dv_nudge = None
        if _cr is not None and d < bd:
            if _flux0 is None:
                LAST.setdefault('nudge_cost_unmeasurable', []).append(dict(attempt=int(k + 1), why='no flux from the un-nudged call'))
            else:
                # PREDICTED, not measured, and that word is the point: the result of a nudge is compared against a defective result
                # whose volume() is not a volume (see the note above the loop), so the cost is predicted from geometry instead.
                _dv_nudge = abs(_flux0['sign'] * float(np.dot(_flux0['vector'], off))) / _vbasis
                if _dv_nudge > OUTPUT_TOL_VOL:
                    LAST.setdefault('nudge_rejected', []).append(dict(attempt=int(k + 1), cost_rel_predicted=float(_dv_nudge),
                                                                      magnitude=float(np.linalg.norm(off))))
                    if not QUIET_RETRY:
                        print('bool1.%s: nudge attempt %d REFUSED as an accepted result: its predicted volume cost %.3e relative '
                              'exceeds OUTPUT_TOL_VOL %.1e, so the solid would rest on geometry moved outside the engine own '
                              'tolerance' % (op, k + 1, _dv_nudge, OUTPUT_TOL_VOL), file=__import__('sys').stderr)
                    d = bd
        if d < bd:
            best, bd = r, d
            # DECLARED, not implied. This result is the solid of the SECOND OPERAND MOVED BY `off`: the shift is not undone
            # before returning, so the caller's geometry differs from the one it passed in by exactly this vector. stderr and
            # LAST alone are not a return value - a caller that reads neither cannot know.
            LAST['shift'] = dict(vector=[float(off[0]), float(off[1]), float(off[2])],
                                 magnitude=float(np.linalg.norm(off)), attempt=int(k + 1), retries=int(retries),
                                 cost_rel_predicted=(None if _dv_nudge is None else float(_dv_nudge)),
                                 cost_basis=('flux x offset / larger operand, first order' if _dv_nudge is not None
                                             else 'unmeasurable: the un-nudged result has no volume and no flux was available'))
        if bd == 0: break
    LAST['retries'] = k + 1; LAST['defects'] = bd; LAST['defects_raw'] = bd_raw
    if bd:
        for m in (3, 10, 30, 100):
            r = _bool_once(A, B, op, tol, wmult=m)
            if len(r[1]) and _defects(r) == 0 and abs(volume(r) - v_first) <= OUTPUT_TOL_VOL * max(abs(v_first), 1e-300):
                best, bd = r, 0; LAST['defects'] = 0; LAST['reweld_mult'] = m; break
    if bd:
        # the peel also runs on the LADDER's result: a nudge or re-weld can leave the pocket where the raw result did not have it, and the
        # repair is valid on any result that carries the signature. Same two conditions as above, so it cannot mask a real defect.
        _v0 = volume(best)
        Vp, Fp, _npeel = resolve_fold_flaps(best)
        if _npeel:
            cand = _compact(Vp, Fp) if '_compact' in globals() else (Vp, Fp)
            _dv = abs(volume(cand) - _v0)
            if _defects(cand) == 0 and _dv <= 1e-9 * max(abs(_v0), 1e-300):
                LAST['pockets_peeled'] = _npeel; LAST['pockets_peeled_dv'] = _dv; LAST['defects'] = 0
                if not QUIET_RETRY:
                    print('bool1.%s: peeled %d face(s) of a closed zero-volume pocket on the ladder result (raw defect %d, after peel 0), '
                          'volume change %.1e of %.6e' % (op, _npeel, bd, _dv, _v0), file=__import__('sys').stderr)
                best = cand; bd = 0
    if bd:
        msg = 'bool1.%s result is not a valid solid after retries: %s. Do not feed it to another boolean.' % (op, _describe(best))
        if LAST.get('repair'):
            msg += (' This result was REPAIRED to get this far: %+d faces, volume change %.2e relative, so the counts above are the '
                    'repair\'s and not the build\'s.' % (LAST['repair']['faces'], LAST['repair']['rel']))
        if len(best[1]):
            mult = _edge_multiplicities(best)
            if mult:
                msg += (' Over-used edges by face count %s: an edge carrying %d or more faces has NO manifold resolution - no weld, nudge '
                        'or re-weld can close it, because closure is a question of which faces exist, not of where their vertices sit. '
                        'Only changing the geometry that produced it, or accepting the defect with allow_defect=True, resolves it. What '
                        'was measured at the first such edge follows; it is not a diagnosis.' % (mult, min(mult)))
                dc = _defect_components(best)
                if dc:
                    d0 = dc[0]
                    msg += (' First such edge %s carries %d faces in components %s: %s.' % (np.round(d0['mid'], 5).tolist(), d0['k'], d0['components'], d0['verdict']))
            sites = _defect_sites(best)
            if sites: msg += ' First bad edge near %s (edge %.3g, %d more at the same point).' % (sites[0][0].tolist(), sites[0][1], sites[0][2])
        strict = STRICT_OUTPUT if allow_defect is None else (not allow_defect)
        if strict: raise OutputError(msg)
        warnings.warn(msg)
    elif _verify_inner is False:
        _note_retry(op, ('re-weld x%s' % LAST['reweld_mult']) if 'reweld_mult' in LAST and LAST.get('retries') and LAST.get('defects') == 0 and LAST.get('reweld_mult') else 'nudge retry k=%d' % LAST.get('retries', 0), v_first, best, A, B, _defects(first))
        _auto_verify(A, B, op, best, tol)      # the result came through a retry: it is suspect, so pay for the volume check here
    return _trust(best) if (len(best[1]) and not bd) else best


# BASIS (one stack, n=5 successful nudges, so a thin basis): the nudge moves the cutter by up to 4e-5 x scale. Volume change of the
# accepted nudged result against the defective one, as a fraction of the larger operand, on the 64x18 eagle stack steps 3,5,8,9:
# 1.1e-4, 6.4e-5, 1.8e-5, 2.4e-5, 3.7e-5 (docs/LOG_bool1.md). The largest, 1.1e-4, is the clean nudge's own effect; the constant is
# 2.7x that. Re-derive it if a second stack gives a larger clean value.
AUTO_VERIFY_TOL = 3e-4


# FLIP CONDITION, DATED 2026-12-05 (main, 4:25 AM). The unrecorded-surface check prints while the cause of the unrecorded change is
# unknown, and REFUSES the pass once it is located. The case it is proven on is the pinned body's own 2.355501e-02 of surface that left
# without passing through the loss record: by the time this flag goes True that number must be zero, and if it cannot be driven to zero
# then the finding is bigger than the guard and the guard refuses anyway with the residue named. A diagnostic that prints on every run
# and never fails is a line everyone learns to read past - that is how the 2.355e-02 stayed invisible. A number nobody is required to
# act on is not a check.
UNRECORDED_SURFACE_REFUSES = False   # 2026-12-05: prints. FLIP TO TRUE when the cause is located and the pinned residue is zero.
EDGE_DEBT_REGISTER = False          # 2026-12-05 8:33 AM, the register. RULE: a refusal owes the edges it removes. Each refusal records the
                                   # three undirected edges of the piece it dropped, each placement that contains such an edge settles it, and the
                                   # pass may not return quietly while an edge it took is still owed - it states the count on its exit record.
                                   # WHAT IT IS NOT: the re-proposal half is ALREADY IN THE PASS - `bnd` is recomputed every round from the
                                   # body's edge counts, so every open edge is re-examined each round and a refusal's dropped edges appear as
                                   # open edges in the next one. Measured 8:33 AM: passes end owing for two reasons only, `no-splits-found`
                                   # (nothing left to propose) and `rounds-exhausted` (the 6-round budget). So the register adds the
                                   # VERDICT, not the proposal.
SUB_WTOL_RESIDUE_CANNOT_VETO = False  # 2026-12-05 7:30 AM, shape 2. RULE: a piece whose own HEIGHT above the shared directed edge
                                   # is below wtol AND which lies in the refused piece's plane may not veto. Its destination is named in
                                   # the rule: it is removed and the refused piece is placed in its place, because the residue's area lies
                                   # inside the piece it vetoes. Not coplanar, or height at/above wtol -> the veto stands. Ships off until
                                   # measured on perm (its own before-and-after) and the five pins.
RETRIANGULATE_REFUSED_PAIR = False  # 2026-12-05 7:20 AM: a piece refused by the dupe clause on ONE directed edge is retriangulated
                                   # together with the piece it collided with, along the quad's other diagonal. Same region, no vertex
                                   # invented, and the shared directed edge is gone. MEASURED 7:20 AM AND SHIPPED OFF: it fires 260 times on
                                   # perm and takes that operand from 4 boundary edges to 814, because the vetoing sliver is 2000 times
                                   # smaller and does not sit beside the refused piece. The refusal is still topological, the piece is
                                   # still valid, and the veto belongs to the sliver-height rule (shape 2), not here. See LOG 7:20 AM.
DEGENERATE_PIECES_NOT_ADDED = False  # 2026-12-06 6:48 AM. RULE: this pass may not add a piece whose own area is at or below
                                     # tol^2. Measured: _split_pieces emits none on three bodies, so such a piece is this pass's own
                                     # product; it covers no area, so dropping it moves no surface, and it can no longer veto a real patch. MEASURED: closes the
                                     # curved-seam fixture (both cases SOLID, 0 boundary) and leaves the spiral stair identical, but on the perm
                                     # operand (0,1,2) goes 7|20 -> 9|25, (2,0,1) goes 24|11 -> 24|18 and grows a non-manifold edge, (2,1,0) 0|19
                                     # -> 0|21. OFF until that is understood; the table is in docs/DEFECT_curved_seam_union.md.
DEGENERATE_PARTNER_CANNOT_VETO = False  # 2026-12-06 6:41 AM. RULE: the dupe_directed_edge clause may only be held against a piece
                                      # by a partner that IS a face. A partner whose own area is at or below the weld tolerance squared is three
                                      # nearly collinear points; it leaves the veto sets and the refused piece is judged again. Measured on the
                                      # curved-seam fixture: both failing cases go from 9 boundary edges to SOLID, 0 boundary. BUT measured the same hour on the
                                      # perm-test operand: order (1,2,0) step 2 went 20 -> 1215 open edges and order (1,0,2) grew a non-manifold
                                      # edge, so the rule as stated trades one body's seam for another's. OFF until a condition that separates
                                      # them is measured. The measurement is in docs/DEFECT_curved_seam_union.md.
RECORD_DUPE_GEOMETRY = False      # 2026-12-05 6:08 AM: DIAGNOSTIC. Records the refused piece's coordinates, the piece it matched
                                  # and the face it came from, in the pass frame at the moment of the refusal. Off by default.
REFUSE_UNCOVERED_COMMIT = False   # 2026-12-05 6:00 AM: a pass that would commit a body with a face uncovered and unexempted returns
                                  # its input unchanged and says so, and every caller records that it saw the refusal. SEPARATE from the
                                  # flag above on purpose: that one triggers on the retired cross-frame subtraction (pass net minus loss
                                  # record), which fires on nearly every pass that loses a face; this one triggers on the coverage gap,
                                  # the number proved correct at 5:38 AM. Measured not to fire on L4, whose two lost faces are covered.
                                  # OFF, because it does not fix perm and in its broad form makes the delivered body worse: at both call
                                  # sites perm's error moves from 4 boundary edges to 814, because the pass that drops the patch is
                                  # INSIDE _cleanup, where the pass input is an intermediate split soup (830 boundary edges) and
                                  # refusing returns that soup rather than a good body; restricted to the post-cleanup repair, perm is
                                  # unchanged at the same 4 edges and the same point. Kept with the machinery and both measurements so
                                  # the next attempt starts from them instead of re-deriving them.
PASS_ACCOUNTING = False   # True: every pass prints its full before/after accounting and the overlap test runs. DIAGNOSTIC ONLY -
                          # it costs a pass-wide containment scan, measured 3:11 AM: with it on, the pinned test did not finish inside 100 s
                          # against 22 s with it off. A diagnostic that makes the pipeline slower is a diagnostic that gets left on.
QUIET_RETRY = False   # False: every retry that changed a result prints one line to stderr with its volume cost


def _note_retry(op, how, v_before, res, A, B, d_before):
    """A nudge, re-weld or fin drop is a silent geometric change made to make a mesh valid. State it, with its volume cost as a
    fraction of the larger operand next to AUTO_VERIFY_TOL, in LAST and (unless QUIET_RETRY) on stderr, on every call."""
    import sys
    rel = abs(volume(res) - v_before) / max(abs(volume(A)), abs(volume(B)), 1e-300)
    LAST['retry_how'] = how; LAST['retry_volume_change_rel'] = rel; LAST['retry_volume_tol'] = AUTO_VERIFY_TOL
    if not QUIET_RETRY:
        print('bool1.%s: %s applied to clear %d defect edges (raw defect %s, after ladder %s); volume change %.2e of the larger operand (AUTO_VERIFY_TOL %.0e)'
              % (op, how, d_before, LAST.get('defects_raw', d_before), LAST.get('defects'), rel, AUTO_VERIFY_TOL), file=sys.stderr)


def _auto_verify(A, B, op, res, tol):
    """Volume identity for a result that needed a retry: union V = Va + Vb - Vi, subtract V = Va - Vi, intersect V = Va + Vb - Vu.
    Stores LAST['volume_residual_rel'] and warns above OUTPUT_TOL_VOL (here 1e-4: the nudge retry moves the cutter by up to
    4e-5 x scale, so a clean retried result can sit near it)."""
    saved = dict(LAST)
    try:
        va, vb, vr = volume(A), volume(B), volume(res)
        if op == 'subtract':
            i = _bool2(A, B, 'intersect', tol, _verify_inner=True); exp = va - (volume(i) if len(i[1]) else 0.0)
        elif op == 'union':
            i = _bool2(A, B, 'intersect', tol, _verify_inner=True); exp = va + vb - (volume(i) if len(i[1]) else 0.0)
        else:
            u = _bool2(A, B, 'union', tol, _verify_inner=True); exp = va + vb - volume(u)
    finally:
        LAST.clear(); LAST.update(saved)
    rel = abs(vr - exp) / max(abs(va), abs(vb), 1e-300); LAST['volume_residual_rel_result'] = abs(vr - exp) / max(abs(vr), abs(exp), 1e-300); LAST['volume_residual_rel'] = rel; LAST['volume_checked_after_retry'] = True
    if rel > AUTO_VERIFY_TOL:
        warnings.warn('bool1.%s volume check failed after a retry: result %.6e vs expected %.6e (residual %.2e of the larger operand volume > %.1e; %.2e of the result)' % (op, vr, exp, rel, AUTO_VERIFY_TOL, LAST['volume_residual_rel_result']))


class OutputError(ValueError):
    """Raised (when STRICT_OUTPUT is True) for a boolean result that is not closed and manifold."""


STRICT_OUTPUT = True    # a boolean that cannot clear its defects RAISES by default (main's order, 4 Dec): a caller that wants to
                        # inspect a defective result on purpose passes allow_defect=True and gets the mesh plus a UserWarning.


def volume_identity(A, B, tol=None):
    """Check union volume against the inputs: V(A u B) must equal V(A) + V(B) - V(A n B). Returns dict(union, a, b, inter,
    residual, rel) with rel = |residual| / union. A union that silently loses or gains volume shows up here, and a union
    that is merely smaller than the sum (the overlap counted once) shows up as agreeing."""
    u = union(A, B, tol); i = intersect(A, B, tol)
    va, vb, vu = volume(A), volume(B), volume(u); vi = volume(i) if len(i[1]) else 0.0
    res = vu - (va + vb - vi)
    return dict(union=vu, a=va, b=vb, inter=vi, residual=res, rel=abs(res) / max(abs(vu), 1e-300))


def _bboxes_overlap(a, b):
    return bool((a[0].min(0) <= b[0].max(0)).all() and (a[0].max(0) >= b[0].min(0)).all())


def declared_shift():
    """The translation the retry loop applied to the SECOND operand of the last boolean call, and whether the result came from it.

    dict(vector=[dx,dy,dz], magnitude, attempt, retries), zero when no nudge was taken. THE SHIFT IS NOT UNDONE: a result whose
    attempt is non-zero is the solid of the operand you passed in MOVED BY vector, and every measurement of that solid carries the
    shift. The magnitude is bounded by 1e-5 x scene scale x attempt, i.e. at most 4e-5 x scale over four attempts, and the volume
    cost of each accepted nudge is checked against OUTPUT_TOL_VOL (1e-4 relative).

    Also a property of the operation: only the SECOND operand moves, so union(A,B) and union(B,A) can differ on the same pair.
    """
    sh = LAST.get('shift')
    if sh is None:
        return dict(vector=[0.0, 0.0, 0.0], magnitude=0.0, attempt=0, retries=0)
    # THE WHOLE RECORD, not four chosen fields: a caller that has to know which keys exist to find the cost is the same trap as a
    # missing key reading as "no nudge". cost_rel_predicted is None when the cost could not be measured, which is a statement.
    out = dict(sh); out['vector'] = list(out['vector']); return out


def union(A, B, tol=None, verify=False, verify_tol=1e-4, allow_defect=None):
    """verify=True also checks V(A u B) = V(A) + V(B) - V(A n B) (costs one extra intersect) and warns when the relative
    residual exceeds verify_tol; the residual is stored in LAST['volume_residual_rel']."""
    u = _bool2(A, B, 'union', tol, allow_defect=allow_defect)
    if verify:
        i = _bool2(A, B, 'intersect', tol); va, vb, vu = volume(A), volume(B), volume(u); vi = volume(i) if len(i[1]) else 0.0
        rel = abs(vu - (va + vb - vi)) / max(abs(vu), 1e-300); LAST['volume_residual_rel'] = rel
        if rel > verify_tol:
            warnings.warn('bool1.union volume check failed: union %.6e vs a + b - inter = %.6e (relative residual %.2e > %.1e); the union lost or gained volume that the intersection does not explain' % (vu, va + vb - vi, rel, verify_tol))
    return u


def intersect(A, B, tol=None, allow_defect=None):
    return _bool2(A, B, 'intersect', tol, allow_defect=allow_defect)


MANY_TRACE = []   # one dict per pairwise step of the last union_many call: level, pair index, input face counts, defect counts


def union_many(Ms, tol=None, verify=False):
    """Union of several solids by pairwise reduction (0+1, 2+3, ...; then the results pairwise). Every step's result is checked and
    recorded in MANY_TRACE; the FIRST step that returns a mesh with non-manifold, flipped or boundary edges raises OutputError naming
    that step, its two inputs (which operands each is made of, face counts) and the three counts, instead of carrying the defect into
    the next step where validate() would blame an operand."""
    Ms = [_asmesh(m) for m in Ms]; MANY_TRACE.clear()
    ids = [[i] for i in range(len(Ms))]; level = 0
    while len(Ms) > 1:
        nxt, nid = [], []
        for i in range(0, len(Ms), 2):
            if i + 1 >= len(Ms): nxt.append(Ms[i]); nid.append(ids[i]); continue
            r = union(Ms[i], Ms[i + 1], tol, verify=verify, allow_defect=True)   # this function's own check names the step
            c = check(r) if len(r[1]) else dict(nonmanifold_edges=0, flipped_edges=0, boundary_edges=0)
            MANY_TRACE.append(dict(level=level, a=ids[i], b=ids[i + 1], faces_a=len(Ms[i][1]), faces_b=len(Ms[i + 1][1]), faces_out=len(r[1]),
                                   nm=c['nonmanifold_edges'], flipped=c['flipped_edges'], boundary=c['boundary_edges'], retry=LAST.get('retry_how')))
            if c['nonmanifold_edges'] or c['flipped_edges'] or c['boundary_edges']:
                sites = _defect_sites(r) if len(r[1]) else []
                where = (' First bad edge near %s (edge %.3g, %d bad edges at that point).' % (sites[0][0].tolist(), sites[0][1], sites[0][2])) if sites else ''
                mult = _edge_multiplicities(r) if len(r[1]) else {}
                LAST['many_bad_site'] = (sites[0][0].tolist() if sites else None)
                three = (' Over-used edges by face count %s: sheets meeting along an edge have no manifold resolution.' % mult) if mult else ''
                raise OutputError('bool1.union_many: step at level %d, operands %s (%d faces) + %s (%d faces) produced a mesh with %d non-manifold edges, %d flipped edges, '
                                  '%d boundary edges (%d faces out). Earlier steps were clean: %s.%s' % (level, ids[i], len(Ms[i][1]), ids[i + 1], len(Ms[i + 1][1]),
                                  c['nonmanifold_edges'], c['flipped_edges'], c['boundary_edges'], len(r[1]), 'all' if len(MANY_TRACE) == 1 else '%d steps' % (len(MANY_TRACE) - 1), where + three))
            nxt.append(r); nid.append(ids[i] + ids[i + 1])
        Ms, ids = nxt, nid; level += 1
    return Ms[0]


class NoVerdict(OutputError):
    """Raised when two merge orders of ONE population give two different outcomes. Neither is returned: a boolean that can give two
    answers for one body has no verdict to give, and picking one of them is not a result (main, 9:37 PM). Determinism is not
    correctness - a canonical order makes an answer reproducible, and reproducible is not the same as right."""


def _geom_order(Ms):
    """Canonical, geometry-based operand order: bounding-box centre along x, then y, then z, then the extents. It is a function of
    the solids, not of the caller's list order, so the same set of solids always merges in the same tree."""
    keyed = []
    for k, m in enumerate(Ms):
        V = np.asarray(_asmesh(m)[0], float); lo = V.min(0); hi = V.max(0)
        keyed.append((tuple(np.round(np.concatenate([(lo + hi) * 0.5, hi - lo]), 12)), k, m))
    keyed.sort(key=lambda kv: (kv[0], kv[1]))
    return [m for _, _, m in keyed]


def _many_outcome(Ms, tol=None, verify=False):
    """One union_many, described as an ADDRESS rather than as a message: ('clean', faces, bnd, nm) or ('raised', kind, level,
    faces_out, nm, flipped, bnd, first bad point). The refusal compares addresses, never text."""
    LAST.pop('many_bad_site', None); MANY_TRACE.clear()
    try:
        r = union_many(Ms, tol, verify=verify)
    except Exception as e:
        st = MANY_TRACE[-1] if MANY_TRACE else {}
        return (('raised', type(e).__name__, st.get('level'), st.get('faces_out'), st.get('nm'), st.get('flipped'), st.get('boundary'),
                 tuple(np.round(LAST.get('many_bad_site'), 9)) if LAST.get('many_bad_site') else None), None, e)
    c = check(r) if len(r[1]) else dict(nonmanifold_edges=0, flipped_edges=0, boundary_edges=0)
    return (('clean', len(r[1]), c['boundary_edges'], c['nonmanifold_edges']), r, None)


PLANE_EPS = 1e-9   # metres. A DECLARED epsilon, not a tuned threshold: it asks one question, whether two faces lie in the same plane.


def _face_planes(Ms, eps=PLANE_EPS):
    """Every face plane of every operand, as (canonical normal, offset, operand index). The canonical sign makes n and -n the same
    plane, so an outward face and an inward one on one plane are recognised as one plane."""
    rows, own = [], []
    for k, m in enumerate(Ms):
        V, F = _asmesh(m)
        if len(F) == 0: continue
        T = V[np.asarray(F)]
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        a = np.linalg.norm(n, axis=1); good = a > eps * eps
        if not good.any(): continue
        n = n[good] / a[good][:, None]; T0 = T[good][:, 0]
        d = np.einsum('ij,ij->i', n, T0)
        ax = np.argmax(np.abs(n), axis=1)
        sg = np.sign(n[np.arange(len(n)), ax]); sg[sg == 0] = 1.0
        rows.append(np.column_stack([n * sg[:, None], d * sg])); own.append(np.full(len(n), k))
    if not rows: return np.zeros((0, 4)), np.zeros(0, np.int64)
    return np.vstack(rows), np.concatenate(own)


def degenerate_population(Ms, eps=PLANE_EPS, look=4):
    """Do two DIFFERENT operands have a face lying in the same plane? A sort over the face planes, then offsets compared between
    NEARBY rows in the same normal group, so a pair within eps is found without an all-pairs test. Cost is a sort of the face planes.

    LIMIT, stated rather than hidden: normals are grouped by rounding at eps, so two planes whose normals differ by less than eps but
    fall either side of a rounding boundary are not compared. Axis-aligned cutters from one builder cannot land there; a rotated
    population could, and this then reports non-degenerate - the pre-flight is a proof only within its stated grouping."""
    P, own = _face_planes(Ms, eps)
    n = len(P)
    if n < 2: return False, dict(n_planes=n, n_operands=len(Ms), pair=None)
    key = np.round(P[:, :3] / eps).astype(np.int64)
    order = np.lexsort((P[:, 3], key[:, 2], key[:, 1], key[:, 0]))
    P, own, key = P[order], own[order], key[order]
    for step in range(1, look + 1):
        if step >= n: break
        m = (np.all(key[step:] == key[:-step], axis=1) & (own[step:] != own[:-step])
             & (np.abs(P[step:, 3] - P[:-step, 3]) <= eps))
        if m.any():
            i = int(np.nonzero(m)[0][0])
            return True, dict(n_planes=n, n_operands=len(Ms),
                              pair=(int(own[i]), int(own[i + step])),
                              plane=[round(float(x), 12) for x in P[i, :3]],
                              offsets=[round(float(P[i, 3]), 12), round(float(P[i + step, 3]), 12)])
    return False, dict(n_planes=n, n_operands=len(Ms), pair=None)

def union_many_verdict(Ms, tol=None, verify=False, strict=True, eps=PLANE_EPS):
    """union_many WITH A VERDICT. Merges the population in the caller's order; if that raises, merges the same population in the
    canonical geometry order and compares the two outcomes.

      clean, non-degenerate        -> returned at once, WITH the reason printed: a pre-flight proved no two operands share a face
                                      plane within eps, so one order was enough and the second merge is skipped. Nearly free.
      clean, degenerate            -> both orders merged and compared; a disagreement is refused, never returned.
      strict=False                 -> the caller's choice: never merge a second order. It CANNOT see a population that is clean in the
                                      caller's order and broken in the canonical one, which is the one outcome this tool must not
                                      produce silently - so it is not the default.
      same outcome, both raising   -> the original error propagates: one reproducible defect, one verdict.
      anything else                -> NoVerdict naming BOTH outcomes, because the population has no verdict to give. A population
                                      that is clean in one order and raises in the other is refused, never returned.

    LIMIT: this makes a disagreement LOUD. It does not make either order right, and it cannot detect a defect both orders share -
    two orders agreeing on a wrong answer pass here, which is why the coplanar-plane work is not replaced by this."""
    Ms = list(Ms)
    if len(Ms) < 2: raise ValueError('union_many_verdict needs at least two operands')
    a, mesh, err = _many_outcome(Ms, tol, verify)
    if mesh is not None and not strict: return mesh
    deg, ev = degenerate_population(Ms, eps)
    if not deg:
        note = ('bool1.union_many_verdict: one order was enough - no two of the %d operands share a face plane within %.3g m (%d face '
                'planes checked, none shared), so this population is non-degenerate and the second merge is skipped'
                % (len(Ms), eps, ev['n_planes']))
        LAST['verdict_note'] = note
        if not QUIET_RETRY:
            import sys as _sys; print(note, file=_sys.stderr)
        if mesh is not None: return mesh
        raise err
    LAST['verdict_note'] = 'degenerate: operands %s share the plane %s at offsets %s' % (ev['pair'], ev['plane'], ev['offsets'])
    b, mesh2, err2 = _many_outcome(_geom_order(Ms), tol, verify)
    if mesh is not None and mesh2 is not None:
        if b == a: return mesh
        raise NoVerdict('bool1.union_many_verdict: NO VERDICT - one population (%d operands), two merge orders, two different CLEAN results, '
                        'so this body has no answer to give and neither is returned. Caller order: %s. Canonical geometry order: %s.'
                        % (len(Ms), _fmt_many_addr(a), _fmt_many_addr(b)))
    if mesh2 is None and b == a: raise err
    raise NoVerdict('bool1.union_many_verdict: NO VERDICT - one population (%d operands), two merge orders, two different outcomes, so '
                    'this body has no answer to give and neither outcome is returned. Caller order: %s. Canonical geometry order: %s.'
                    % (len(Ms), _fmt_many_addr(a), _fmt_many_addr(b)))


def _fmt_many_addr(a):
    if a[0] == 'clean': return 'clean (%d faces, %d boundary, %d non-manifold)' % (a[1], a[2], a[3])
    return ('raised %s at level %s (%s faces out, %d nm, %d flipped, %d boundary, first bad point %s)'
            % (a[1], a[2], a[3], a[4] or 0, a[5] or 0, a[6] or 0, [round(float(x), 9) for x in a[7]] if a[7] else None))

def intersect_many(Ms, tol=None, allow_defect=None):
    r = _asmesh(Ms[0])
    for m in Ms[1:]: r = intersect(r, m, tol, allow_defect=allow_defect)
    return r


def subtract(A, B, tol=None, allow_defect=None):
    """A minus B. B may be a mesh or a list of cutter meshes (disjoint cutters are merged without extra work).
    Refuses (OutputError, nothing returned) a result whose volume is above V(A) or below V(A) - V(B), slack 1e-4 x V(A). LIMIT: this
    catches an IMPOSSIBLE result, not every loss. If the cutter overhangs A, V(A) - V(B) is a loose lower bound (the true removed
    volume is only V(A n B)), so a result that lost material but stays above that bound passes. The union identity
    V(A u B) = V(A) + V(B) - V(A n B) (union(verify=True)) is the tighter check; it costs a second boolean."""
    if isinstance(B, (list, tuple)) and len(B) and isinstance(B[0], (list, tuple)) and len(B[0]) == 2 and not np.isscalar(B[0][0]):
        Bs = [_asmesh(b) for b in B]
        # cutters whose boxes overlap are unioned first, so cutter shells never overlap each other (vectorised grouping)
        lo = np.array([b[0].min(0) for b in Bs]); hi = np.array([b[0].max(0) for b in Bs]); n_ = len(Bs)
        ov = ((lo[:, None] <= hi[None]).all(2) & (hi[:, None] >= lo[None]).all(2)); np.fill_diagonal(ov, False)
        groups = []
        if ov.any():
            nc_, lab_ = connected_components(coo_matrix(ov), directed=False)
            for c_ in range(nc_):
                mem = np.nonzero(lab_ == c_)[0]
                groups.append(union_many([Bs[i] for i in mem], tol) if len(mem) > 1 else Bs[mem[0]])
        else: groups = Bs
        B = merge(*groups)
    r = _bool2(A, B, 'subtract', tol, allow_defect=allow_defect)
    va, vb = volume(A), volume(B); vr = volume(r) if len(r[1]) else 0.0; slack = OUTPUT_TOL_VOL * max(abs(va), 1e-300)
    if vr > va + slack or vr < va - vb - slack:       # a difference can never be larger than A or smaller than A minus B: refuse, never warn
        raise OutputError('bool1.subtract result volume %.6g is outside [V(A) - V(B), V(A)] = [%.6g, %.6g] (V(A) %.6g, V(B) %.6g, slack %.2g); the result is not returned. '
                          'Typical causes: an operand that is not a clean solid (a hollow shell with thin walls, a cutter that crosses itself) or a defect the retries could not clear. defects: %s'
                          % (vr, va - vb, va, va, vb, slack, _describe(r) if len(r[1]) else 'empty result'))
    return r


def cut_plane(M, point, normal, keep='below', cap=True, tol=None):
    """Keep the half-space on one side of a plane ('below' = opposite the normal). cap=True closes the cut with flat faces
    (sections with holes stay correct); cap=False only clips (use for open meshes)."""
    V, F = _asmesh(M); p = np.asarray(point, float); n = np.asarray(normal, float); n = n / np.linalg.norm(n)
    if keep == 'above': n = -n                                      # remove what lies on +n
    if not cap:
        d = (V - p) @ n
        out_t = []
        for tri in V[F]:
            dd = (tri - p) @ n
            if dd.max() <= 0: out_t.append(tri); continue
            if dd.min() >= 0: continue
            fr, bk = _clip(tri, n, p, 0.0)
            if bk is not None and len(bk) >= 3:
                for k in range(1, len(bk) - 1): out_t.append(bk[[0, k, k + 1]])
        if not out_t: return np.zeros((0, 3)), np.zeros((0, 3), np.int64)
        T = np.array(out_t); Vn, Fn = weld((T.reshape(-1, 3), np.arange(3 * len(T)).reshape(-1, 3)), 1e-9 * _scale(_asmesh(M)))
        return _compact(Vn, Fn)
    a, u, v = _frame(n)
    c = (V.min(0) + V.max(0)) / 2; r = float(np.linalg.norm(V.max(0) - V.min(0))) * 1.2 + 1e-6
    base = c - ((c - p) @ a) * a                                  # centre of the cutter's face lying on the plane
    tool = prism([(-r, -r), (r, -r), (r, r), (-r, r)], base, base + a * 2 * r, up=u)
    return subtract((V, F), tool, tol)


def drill(M, centers, axis, radius, depth=None, n=24, start_offset=0.0, tol=None):
    """Array of holes. centers (k,3) are points on the entry face; holes run along `axis` (unit direction into the part).
    depth=None means through (long enough to leave the part); otherwise blind with that depth. radius may be an array."""
    V, F = _asmesh(M); C = np.atleast_2d(np.asarray(centers, float)); a = np.asarray(axis, float); a /= np.linalg.norm(a)
    rad = np.broadcast_to(np.asarray(radius, float), (len(C),))
    cut = []
    for c, r in zip(C, rad):
        s_ = (V - c) @ a; margin = 0.05 * (s_.max() - s_.min()) + 1e-6 + start_offset
        if depth is None: p0 = c + a * (s_.min() - margin); p1 = c + a * (s_.max() + margin)
        else: p0 = c - a * margin; p1 = c + a * depth
        cut.append(cylinder(p0, p1, r, n))
    return subtract((V, F), cut, tol)


# ----------------------------------------------------------------------------- simplify: merge coplanar fragments, clean caps
def _seg_cross_any(M, q, SA, SB, eps):
    """True if open segment M-q properly crosses any segment SA[i]-SB[i] that does not touch M or q."""
    d = q - M
    def orient(a, b, c): return (b[..., 0] - a[..., 0]) * (c[..., 1] - a[..., 1]) - (b[..., 1] - a[..., 1]) * (c[..., 0] - a[..., 0])
    skip = (np.linalg.norm(SA - M, axis=1) < eps) | (np.linalg.norm(SB - M, axis=1) < eps) | (np.linalg.norm(SA - q, axis=1) < eps) | (np.linalg.norm(SB - q, axis=1) < eps)
    o1 = orient(M[None], q[None], SA); o2 = orient(M[None], q[None], SB)
    o3 = orient(SA, SB, M[None]); o4 = orient(SA, SB, q[None])
    hit = (o1 * o2 < 0) & (o3 * o4 < 0) & ~skip
    if hit.any(): return True
    L2 = float(d @ d); t = np.clip(((SA - M) @ d) / L2, 0, 1); dist = np.linalg.norm(SA - (M + t[:, None] * d), axis=1)   # vertex touching the bridge
    near = (dist < eps * 10) & (np.linalg.norm(SA - M, axis=1) > eps) & (np.linalg.norm(SA - q, axis=1) > eps)
    return bool(near.any())


def _pip(pt, loops2d):
    """even-odd point in region test against several closed loops (arrays (k,2))."""
    c = False
    for L in loops2d:
        a = L; b = np.roll(L, -1, axis=0)
        cond = (a[:, 1] > pt[1]) != (b[:, 1] > pt[1])
        xi = a[:, 0] + (pt[1] - a[:, 1]) * (b[:, 0] - a[:, 0]) / np.where(cond, b[:, 1] - a[:, 1], 1)
        c ^= bool((cond & (pt[0] < xi)).sum() % 2)
    return c


def _triangulate_polygon(outer, holes, P, eps, seed=11):
    """Ear clipping with hole bridging. outer CCW, holes CW (vertex id lists), P (n,2). Returns list of (a,b,c) ids or None."""
    ext = float(np.ptp(P, axis=0).max()) or 1.0
    P = P + np.random.default_rng(seed).normal(size=P.shape) * 1e-7 * ext      # break exact collinear ties; flat slivers stay valid topology
    eps = max(eps, 1e-9 * ext)
    loops2d = [P[outer]] + [P[h] for h in holes]
    ring = list(outer)
    hs = sorted([list(h) for h in holes], key=lambda h: -P[h][:, 0].max())
    for hi, h in enumerate(hs):
        k = int(np.argmax(P[h][:, 0])); hh = h[k:] + h[:k]; M = P[hh[0]]
        rp = P[ring]
        segA = [rp, np.roll(rp, -1, 0)]
        for h2 in hs[hi:]:
            q = P[h2]; segA[0] = np.vstack([segA[0], q]); segA[1] = np.vstack([segA[1], np.roll(q, -1, 0)])
        SA, SB = segA
        order = np.argsort(np.linalg.norm(rp - M, axis=1))
        done = False
        for j in order[:200]:
            q = rp[j]
            if np.linalg.norm(q - M) < eps: continue
            pp = rp[j - 1]; nn_ = rp[(j + 1) % len(rp)]
            c1 = (q[0] - pp[0]) * (M[1] - pp[1]) - (q[1] - pp[1]) * (M[0] - pp[0]); c2 = (nn_[0] - q[0]) * (M[1] - q[1]) - (nn_[1] - q[1]) * (M[0] - q[0])
            convex = (q[0] - pp[0]) * (nn_[1] - q[1]) - (q[1] - pp[1]) * (nn_[0] - q[0]) >= 0
            if not ((c1 > 0 and c2 > 0) if convex else (c1 > 0 or c2 > 0)): continue            # M must lie inside this occurrence's wedge
            if _seg_cross_any(M, q, SA, SB, eps): continue
            if not _pip((M + q) / 2, loops2d): continue
            ring = ring[:j + 1] + hh + [hh[0]] + [ring[j]] + ring[j + 1:]; done = True; break
        if not done:
            if DEBUG: print('bridge fail hole', hi)
            return None
    n = len(ring); X = P[ring]
    prv = list(range(-1, n - 1)); prv[0] = n - 1; nxt = list(range(1, n + 1)); nxt[-1] = 0
    alive = np.ones(n, bool); tris = []; cnt = n; i = 0; stall = 0
    while cnt > 3:
        a, c = prv[i], nxt[i]; A, Bp, C = X[a], X[i], X[c]
        cr = (Bp[0] - A[0]) * (C[1] - A[1]) - (Bp[1] - A[1]) * (C[0] - A[0])
        ear = False
        if cr > 0:
            w = alive.copy(); w[[a, i, c]] = False
            Q = X[w]
            s1 = (Bp[0] - A[0]) * (Q[:, 1] - A[1]) - (Bp[1] - A[1]) * (Q[:, 0] - A[0])
            s2 = (C[0] - Bp[0]) * (Q[:, 1] - Bp[1]) - (C[1] - Bp[1]) * (Q[:, 0] - Bp[0])
            s3 = (A[0] - C[0]) * (Q[:, 1] - C[1]) - (A[1] - C[1]) * (Q[:, 0] - C[0])
            inside_ = (s1 >= 0) & (s2 >= 0) & (s3 >= 0)
            if inside_.any():
                eq = (np.linalg.norm(Q - A, axis=1) < eps) | (np.linalg.norm(Q - Bp, axis=1) < eps) | (np.linalg.norm(Q - C, axis=1) < eps)
                inside_ &= ~eq
            ear = not inside_.any()
        if ear:
            tris.append((ring[a], ring[i], ring[c])); alive[i] = False; nxt[a] = c; prv[c] = a; cnt -= 1; stall = 0; i = a
        else:
            i = nxt[i]; stall += 1
            if stall > 2 * cnt + 4:
                if DEBUG:
                    print('ear stall cnt', cnt); idxs=[k for k in range(n) if alive[k]]; j=idxs[0]; st=[]
                    for _ in range(cnt): st.append((ring[j], tuple(X[j].round(2))));  j=nxt[j]
                    print(st)
                return None
    a = [k for k in range(n) if alive[k]]
    A, Bp, C = X[a[0]], X[a[1]], X[a[2]]
    if (Bp[0] - A[0]) * (C[1] - A[1]) - (Bp[1] - A[1]) * (C[0] - A[0]) > eps * eps: tris.append((ring[a[0]], ring[a[1]], ring[a[2]]))
    return tris


def simplify(M, wtol=None, merge=True, flip=True):
    """Merge coplanar triangle fragments into patches and re-triangulate each patch from its boundary loops only
    (interior vertices dropped, straight-through vertices between two clean patches dissolved). Seams stay watertight.
    Typical use: call once on the final result of a chain of booleans. Returns (V, F)."""
    from collections import Counter, defaultdict
    V, F = _asmesh(M); nF = len(F)
    if nF == 0: return V, F
    scale = _scale((V, F)); wtol = wtol or 3e-6 * scale; eps = 1e-3 * wtol
    p = V[F]; cr = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]); ar = np.linalg.norm(cr, axis=1); n = cr / np.maximum(ar[:, None], 1e-300)
    d = F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2); fid = np.repeat(np.arange(nF), 3)
    u = np.sort(d, axis=1); key = u[:, 0].astype(np.int64) * len(V) + u[:, 1]
    o = np.argsort(key, kind='stable'); ks = key[o]; same = ks[1:] == ks[:-1]
    f0 = fid[o[:-1][same]]; f1 = fid[o[1:][same]]
    ok = ((n[f0] * n[f1]).sum(1) > 1 - 1e-9) & (np.abs(((V[F[f1, 0]] - V[F[f0, 0]]) * n[f0]).sum(1)) <= wtol) & (np.abs(((V[F[f0, 0]] - V[F[f1, 0]]) * n[f1]).sum(1)) <= wtol)
    g = coo_matrix((np.ones(ok.sum()), (f0[ok], f1[ok])), shape=(nF, nF))
    nc, lab = connected_components(g, directed=False)
    sizes = np.bincount(lab, minlength=nc)
    members = defaultdict(list)
    for f in np.nonzero(sizes[lab] >= 2)[0]: members[lab[f]].append(int(f))
    info = {}
    for c, fs in members.items():
        de = [(int(F[f, i]), int(F[f, (i + 1) % 3])) for f in fs for i in range(3)]
        cn = Counter((min(a, b), max(a, b)) for a, b in de)
        bd = [(a, b) for a, b in de if cn[(min(a, b), max(a, b))] == 1]
        if any(v > 2 for v in cn.values()): continue
        nxt = {}; bad = False
        for a, b in bd:
            if a in nxt: bad = True; break
            nxt[a] = b
        if bad or not bd: continue
        loops = []; seen = set()
        for a0 in nxt:
            if a0 in seen: continue
            L = [a0]; seen.add(a0); cur = nxt[a0]
            while cur != a0 and cur in nxt and cur not in seen: L.append(cur); seen.add(cur); cur = nxt[cur]
            if cur != a0: bad = True; break
            loops.append(L)
        if bad: continue
        bv = set(v for a, b in bd for v in (a, b)); allv = set(v for a, b in de for v in (a, b))
        nn = n[fs[0]]
        info[c] = dict(fs=fs, loops=loops, interior=allv - bv, nrm=nn, bv=bv)
    # vertex -> labels
    vl = defaultdict(set)
    for f in range(nF):
        for k in range(3): vl[int(F[f, k])].add(int(lab[f]))
    blocked = set(); result = None; seeds = {}
    for attempt in range(6):
        D = set(); pos = {}
        for c, I in info.items():
            for L in I['loops']:
                for i, v in enumerate(L): pos[(c, v)] = (L[i - 1], L[(i + 1) % len(L)])
        for v, ls in vl.items():
            if v in blocked or len(ls) != 2 or not all(l in info for l in ls): continue
            ok2 = True
            for l in ls:
                if (l, v) not in pos: ok2 = False; break
                a, b = pos[(l, v)]; e1 = V[v] - V[a]; e2 = V[b] - V[v]
                if np.linalg.norm(np.cross(e1, e2)) > 1e-5 * np.linalg.norm(e1) * np.linalg.norm(e2) or e1 @ e2 <= 0: ok2 = False; break
            if ok2: D.add(v)
        if DEBUG: print('D', len(D), 'cand2', sum(1 for v,ls in vl.items() if len(ls)==2), 'eligible2', sum(1 for v,ls in vl.items() if len(ls)==2 and all(l in info for l in ls)), 'info sizes', sorted(len(I['fs']) for I in info.values())[-8:])
        newF = []; owner = []; replaced = set(); fail = []
        for c, I in info.items():
            has_d = bool(D & I['bv'])
            if not I['interior'] and not has_d: continue
            nn = I['nrm']; a, _, _ = _frame(nn); uu = np.cross(nn, [1, 0, 0] if abs(nn[0]) < 0.9 else [0, 1, 0]); uu /= np.linalg.norm(uu); vv = np.cross(nn, uu)
            vs = sorted(I['bv']); idx = {v: i for i, v in enumerate(vs)}
            P = np.stack([V[vs] @ uu, V[vs] @ vv], 1)
            loops = [[v for v in L if v not in D] for L in I['loops']]
            if any(len(L) < 3 for L in loops): fail.append(c); continue
            ids = [[idx[v] for v in L] for L in loops]
            sa = [0.5 * float(np.sum(P[L][:, 0] * np.roll(P[L][:, 1], -1) - np.roll(P[L][:, 0], -1) * P[L][:, 1])) for L in ids]
            outs = [i for i, s in enumerate(sa) if s > 0]
            if len(outs) != 1: fail.append(c); continue
            holes = [ids[i] for i in range(len(ids)) if i != outs[0]]
            tr = _triangulate_polygon(ids[outs[0]], holes, P, eps, seed=11 + 13 * seeds.get(c, 0))
            area_ok = tr is not None and abs(sum(0.5 * float((P[b][0] - P[a][0]) * (P[cc][1] - P[a][1]) - (P[b][1] - P[a][1]) * (P[cc][0] - P[a][0])) for a, b, cc in tr) - sum(sa)) <= 1e-6 * max(abs(sum(sa)), 1e-30)
            if DEBUG and not area_ok: print('  comp fail', len(I['fs']), 'loops', [len(L) for L in loops], 'tr', None if tr is None else len(tr), 'sa', [round(x,3) for x in sa][:4])
            if not area_ok: fail.append(c); continue
            newF += [(vs[a], vs[b], vs[cc]) for a, b, cc in tr]; owner += [c] * len(tr); replaced.update(I['fs'])
        if not fail:
            keep = np.ones(nF, bool); keep[list(replaced)] = False
            Ft = np.vstack([F[keep], np.array(newF, np.int64).reshape(-1, 3)]) if newF else F
            dd = Ft[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2); uu_ = np.sort(dd, axis=1); kk = uu_[:, 0].astype(np.int64) * len(V) + uu_[:, 1]
            _, ui, uc = np.unique(kk, return_inverse=True, return_counts=True); dk_ = dd[:, 0].astype(np.int64) * len(V) + dd[:, 1]
            _, di, dc = np.unique(dk_, return_inverse=True, return_counts=True)
            badf = np.unique(np.nonzero((uc[ui] != 2) | (dc[di] > 1))[0] // 3)
            nk = int(keep.sum()); badnew = [owner[f - nk] for f in badf if f >= nk]
            if len(badf) == 0 or attempt == 5 or not badnew: result = (newF, replaced); break
            bn = sorted(set(badnew))
            if attempt < 3:
                for c in bn: seeds[c] = seeds.get(c, 0) + 1
                continue
            fail = bn
        for c in fail:
            blocked |= (D & info[c]['bv'])
            info[c]['interior'] = set()       # a failed patch keeps its original triangles
            info[c]['_skip'] = True
        # patches that failed keep every boundary vertex: block those so neighbours keep them too
        for c in fail: blocked |= info[c]['bv']
    if DEBUG: print("simplify: comps", len(info), "fail", len(fail), "result", result is not None)
    if result is None: return V, F
    newF, replaced = result
    keep = np.ones(nF, bool); keep[list(replaced)] = False
    Fn = np.vstack([F[keep], np.array(newF, np.int64).reshape(-1, 3)])
    V2, F2 = _compact(V, Fn)
    c0, c1 = check((V, F)), check((V2, F2))
    if DEBUG: print('simplify result check', c1['boundary_edges'], c1['nonmanifold_edges'], c1['flipped_edges'], 'dissolved', len(D))
    if (c1['closed'] and c1['manifold']) or not (c0['closed'] and c0['manifold']):
        if flip:
            V3, Fd = fix_degenerate((V2, F2)); cd = check((V3, Fd))
            if DEBUG: print('fixdeg', len(F2), len(Fd), cd['closed'], cd['manifold'], cd['volume'], c1['volume'])
            if not (cd['closed'] and cd['manifold'] and abs(cd['volume'] - c1['volume']) <= 1e-9 * abs(c1['volume'])): Fd = F2
            F3, nfl = _flip_delaunay(V2, Fd); c3 = check((V2, F3))
            if DEBUG: print('flips', nfl)
            if c3['closed'] and c3['manifold'] and abs(c3['volume'] - c1['volume']) <= 1e-9 * max(abs(c1['volume']), 1e-30) + 1e-12: return V2, F3
        return V2, F2
    return V, F


def fix_degenerate(M, rel=1e-9):
    """Remove collinear (zero-area) triangles by splitting the neighbour across their long edge at the middle vertex (geometry unchanged,
    stays closed). Returns (V, F)."""
    V, F = _asmesh(M); F = [tuple(map(int, f)) for f in F]
    alive = [True] * len(F); edges = {}
    for i, f in enumerate(F):
        for k in range(3): edges[(f[k], f[(k + 1) % 3])] = i
    def area_bad(f):
        p = V[list(f)]; l = max(np.linalg.norm(p[1] - p[0]), np.linalg.norm(p[2] - p[1]), np.linalg.norm(p[0] - p[2]))
        return np.linalg.norm(np.cross(p[1] - p[0], p[2] - p[0])) <= rel * l * l
    stack = [i for i, f in enumerate(F) if area_bad(f)]
    def rm(i):
        alive[i] = False
        for k in range(3): edges.pop((F[i][k], F[i][(k + 1) % 3]), None)
    def add(f):
        F.append(f); alive.append(True); i = len(F) - 1
        for k in range(3): edges[(f[k], f[(k + 1) % 3])] = i
        return i
    guard = 0; gmax = 20 * len(stack) + 100
    while stack and guard < gmax:
        guard += 1; i = stack.pop()
        if not alive[i]: continue
        f = F[i]; p = V[list(f)]
        L = [np.linalg.norm(p[(k + 1) % 3] - p[k]) for k in range(3)]; k = int(np.argmax(L))
        a, c, b = f[k], f[(k + 1) % 3], f[(k + 2) % 3]           # long edge a->c, middle vertex b
        j = edges.get((c, a))
        if j is None or j == i: continue
        g = F[j]; d = [x for x in g if x != a and x != c][0]
        if (b, d) in edges or (d, b) in edges: continue
        rm(i); rm(j)
        for t in ((c, b, d), (b, a, d)):
            n = add(t)
            if area_bad(t): stack.append(n)
    Fo = np.array([f for f, al in zip(F, alive) if al], np.int64).reshape(-1, 3)
    return V, Fo


def _flip_delaunay(V, F, max_pass=30):
    """Delaunay edge flips restricted to coplanar triangle pairs (geometry is unchanged): flip an interior edge of a flat patch when
    the two opposite angles sum to more than pi and the quad is strictly convex. Cures long thin cap triangles."""
    F = F.copy(); nF = len(F)
    p = V[F]; cr = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]); nrm = cr / np.maximum(np.linalg.norm(cr, axis=1), 1e-300)[:, None]
    scale = _scale((V, F)); ptol = 1e-7 * scale
    def ang(a, b, c):
        u = V[b] - V[a]; w = V[c] - V[a]
        return np.arctan2(np.linalg.norm(np.cross(u, w)), u @ w)
    edges = {}
    for f in range(nF):
        for i in range(3): edges[(int(F[f, i]), int(F[f, (i + 1) % 3]))] = f
    work = list(edges.keys()); flips = 0
    for _ in range(max_pass * 4):
        if not work: break
        nxt = []
        for (a, b) in work:
            f = edges.get((a, b)); g = edges.get((b, a))
            if f is None or g is None or f == g: continue
            if F[f, 0] not in (a, b) and F[f, 1] not in (a, b): continue
            if np.dot(nrm[f], nrm[g]) < 1 - 1e-9: continue
            if abs(np.dot(V[F[g, 0]] - V[F[f, 0]], nrm[f])) > ptol: continue
            c = [x for x in F[f] if x != a and x != b][0]; d = [x for x in F[g] if x != a and x != b][0]
            if (min(c, d), max(c, d)) in ((min(x, y), max(x, y)) for (x, y) in [(c, d)]) and ((c, d) in edges or (d, c) in edges): continue
            ac = ang(c, a, b); ad = ang(d, b, a)
            if ac + ad <= np.pi + 1e-9: continue
            # strict convexity at a and b
            ok = True
            for v, o1, o2 in ((a, c, d), (b, d, c)):
                if np.dot(np.cross(V[o1] - V[v], V[o2] - V[v]), nrm[f]) * (1 if v == a else 1) == 0: ok = False
            sa = np.dot(np.cross(V[c] - V[a], V[d] - V[a]), nrm[f]); sb = np.dot(np.cross(V[d] - V[b], V[c] - V[b]), nrm[f])
            if not (sa < -1e-12 * scale ** 2 and sb < -1e-12 * scale ** 2) and not (sa > 1e-12 * scale ** 2 and sb > 1e-12 * scale ** 2): continue
            # f has (a,b,c) winding, g has (b,a,d): new tris (c,a,d)?? choose by winding of f
            fi = list(F[f]); ia = fi.index(a)
            if fi[(ia + 1) % 3] == b: t1 = (c, a, d); t2 = (c, d, b)
            else: continue
            for t in (f, g):
                for i in range(3): edges.pop((int(F[t, i]), int(F[t, (i + 1) % 3])), None)
            F[f] = t1; F[g] = t2
            for t in (f, g):
                for i in range(3): edges[(int(F[t, i]), int(F[t, (i + 1) % 3]))] = t
            flips += 1
            nxt += [(c, a), (a, d), (d, b), (b, c)]
        work = nxt
    return F, flips


def run(op, A, B=None, **kw):
    """Single entry point: run('union'|'subtract'|'intersect'|'cut_plane'|'drill'|'simplify'|'check', ...). Pure function: returns a new (V, F)."""
    ops = dict(union=union, subtract=subtract, intersect=intersect, union_many=union_many, intersect_many=intersect_many,
               cut_plane=cut_plane, drill=drill, simplify=simplify)
    if op == 'check': return check(A)
    clean = kw.pop('clean', False)
    r = ops[op](A, **kw) if B is None else ops[op](A, B, **kw)
    return simplify(r) if clean else r
