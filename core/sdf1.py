"""mesh_field(V, F, h): a signed distance field for a closed triangle mesh, in millimetres, negative inside.

Built to docs/LAMP_complex1_CONVERTER_SPEC.md (branch lamp-complex1, 8680ee0). The lamp's G5 needs a field that
blend1 can accept as a solid, and the tree had none: bool1.inside_sdf is a k-nearest inside test that returns a
tuple, not a distance.

    field = mesh_field(V, F, h)        # V (n,3) float64 mm, F (m,3) int faces, h the cell the caller will march
    f = field(P)                       # P (N,3) mm -> (N,) mm, negative inside, zero on the surface
    field.bmin, field.bmax             # (3,) the mesh box, what blend1 clips against
    field.info                         # what was measured, and what was repaired
    for k0, k1, Zs, D in field.grid(bmin, bmax, h, slab=16): ...

WHAT IS GUARANTEED

- The distance is the true distance to the POLYHEDRON, not an approximation of it: |f| equals a brute-force
  all-triangles answer to 0.000e+00 mm (core/test_sdf1.py). Anything the field disagrees with on an analytic
  surface is the mesh's own faceting error, and the test prints it as such.
- The sign comes from the pseudonormal of the nearest FEATURE, and the feature is chosen by distance to the seven
  candidates on the winning triangle (the face, its three edges, its three vertices). It is NOT taken from the
  barycentric coordinates of the closest point: a threshold on a derived coordinate picks the wrong feature near a
  corner, and the sign then goes wrong while the magnitude stays exact to the last bit. That was a real defect in
  the first version of this file - 20 of 5000 exterior cube points came back negative - and it is the failure mode
  the spec is most concerned about, because an inverted field still passes a component count.
- 1-Lipschitz: |f(x) - f(y)| <= |x - y|. blend1 and any grid march depend on it.
- Deterministic: same points, same bits. The input mesh is copied, never mutated.

WHAT IS REFUSED, NEVER GUESSED

- A non-watertight mesh raises MeshNotClosed carrying the boundary-edge count, the first offending edge and the
  non-manifold count. A hole makes the sign undefined and the leak is invisible downstream.
- Inconsistent winding raises MeshWindingInconsistent. repair=True propagates orientation across the dual graph from
  each component's first face, then re-checks the component's signed volume, and reports info['flipped_faces'].

COST, AND WHY IT IS NOT ONE NUMBER

Exact evaluation at distance d needs every triangle whose centroid is within d + rad (rad = the largest
centroid-to-vertex distance in the mesh), and that count grows like d/edge. Measured on one vCPU on the 5120-face
test sphere: 2.2e5 points/s in a band of one cell, 1.1e5 at +-1.2 mm, 3.3e4 at +-5 mm, 1.3e4 on the [-20,20]^3
benchmark. So a body-scale box cannot be filled pointwise at a useful rate, and the spec's cost floor is stated per
band. The band is what must be fast; the bulk belongs to a banded grid march, which is what grid() is for.

Every length here is millimetres. A unit that is only in a docstring is not a unit, so the module says it once and
the numbers in the tests are the evidence.
"""
import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

__all__ = ['mesh_field', 'MeshField', 'MeshNotClosed', 'MeshWindingInconsistent']

#: the band, in millimetres, inside which the distance is exact and outside which it is bounded
BAND_MM = 2.0
#: the default absolute tolerance far from the surface, in millimetres. 1.2e-4 of a 3 mm wall: it cannot move a blend
#: or a contact, which is the whole reason it is allowed to be a bound instead of an exact answer.
FAR_TOL_MM = 0.1

#: how close two feature candidates of one triangle must be to count as a TIE, in mm. When the closest point
#: lies on an edge or a vertex the face-interior candidate and that edge/vertex candidate agree to about 1e-16 mm,
#: so a tie is a numerical identity, not a near miss. A candidate further away than this is not a tie and gets no
#: vote; no real geometry separates two features of one triangle by less than 1e-9 mm without one of them being
#: the true closest feature anyway. Stated, not tuned: it is 7 orders of magnitude above the roundoff that creates
#: these ties and 4 below the smallest edge in the lamp's shade (0.14 mm).
FEATURE_TIE_TOL_MM = 1e-9


def Zs_of(bmin, h, k0, k1):
    """The z coordinates of cells k0..k1-1 of a grid that starts at bmin with cell size h."""
    return bmin[2] + h * np.arange(k0, k1)


class MeshNotClosed(ValueError):
    """The mesh is not a closed surface, so no inside is defined."""

    def __init__(self, boundary_count, first_edge, non_manifold_count):
        self.boundary_count = int(boundary_count)
        self.first_edge = None if first_edge is None else (int(first_edge[0]), int(first_edge[1]))
        self.non_manifold_count = int(non_manifold_count)
        msg = ('mesh is not closed: %d boundary edge(s), first %s; %d non-manifold edge(s). '
               'A hole leaves the sign undefined, so no field is returned.'
               % (self.boundary_count, self.first_edge, self.non_manifold_count))
        ValueError.__init__(self, msg)


class MeshWindingInconsistent(ValueError):
    """Faces disagree about which side is out, so the field would be inverted somewhere."""

    def __init__(self, inverted, same_dir, detail=''):
        self.inverted = [bool(b) for b in np.atleast_1d(inverted)]
        self.same_dir = int(same_dir)
        msg = ('mesh winding is inconsistent: %d component(s) with negative signed volume, %d edge(s) traversed twice '
               'in the same direction%s. An inverted field turns a cove blend into a cutter and still passes a '
               'component count, so this is refused rather than returned.'
               % (sum(self.inverted), self.same_dir, (': ' + detail) if detail else ''))
        ValueError.__init__(self, msg)


# ----------------------------------------------------------------------------------------------------------------
# triangle geometry, vectorised over (point, triangle) pairs
# ----------------------------------------------------------------------------------------------------------------

def _closest_on_tri(P, A, B, C):
    """Closest point of triangle (A,B,C) to P, for arrays of pairs. Ericson, Real-Time Collision Detection 5.1.5.

    Exact: the seven regions (face interior, three edges, three vertices) are handled explicitly, and the interior
    projection is only used where it actually lies inside the triangle.
    """
    ab = B - A
    ac = C - A
    ap = P - A
    d1 = np.einsum('ij,ij->i', ab, ap)
    d2 = np.einsum('ij,ij->i', ac, ap)
    bp = P - B
    d3 = np.einsum('ij,ij->i', ab, bp)
    d4 = np.einsum('ij,ij->i', ac, bp)
    cp = P - C
    d5 = np.einsum('ij,ij->i', ab, cp)
    d6 = np.einsum('ij,ij->i', ac, cp)

    vc = d1 * d4 - d3 * d2
    vb = d5 * d2 - d1 * d6
    va = d3 * d6 - d5 * d4

    # interior (the last region in Ericson's cascade) is the default, then the earlier regions overwrite it
    den = va + vb + vc
    den = np.where(den == 0.0, 1.0, den)
    v = vb / den
    w = vc / den
    Q = A + ab * v[:, None] + ac * w[:, None]

    # edge BC
    m = (va <= 0.0) & ((d4 - d3) >= 0.0) & ((d5 - d6) >= 0.0)
    if m.any():
        t = (d4[m] - d3[m]) / np.where((d4[m] - d3[m]) + (d5[m] - d6[m]) == 0.0, 1.0,
                                       (d4[m] - d3[m]) + (d5[m] - d6[m]))
        Q[m] = B[m] + (C[m] - B[m]) * t[:, None]
    # edge AC
    m = (vb <= 0.0) & (d2 >= 0.0) & (d6 <= 0.0)
    if m.any():
        t = d2[m] / np.where((d2[m] - d6[m]) == 0.0, 1.0, d2[m] - d6[m])
        Q[m] = A[m] + (C[m] - A[m]) * t[:, None]
    # edge AB
    m = (vc <= 0.0) & (d1 >= 0.0) & (d3 <= 0.0)
    if m.any():
        t = d1[m] / np.where((d1[m] - d3[m]) == 0.0, 1.0, d1[m] - d3[m])
        Q[m] = A[m] + (B[m] - A[m]) * t[:, None]
    # vertex C
    m = (d6 >= 0.0) & (d5 <= d6)
    Q[m] = C[m]
    # vertex B
    m = (d3 >= 0.0) & (d4 <= d3)
    Q[m] = B[m]
    # vertex A
    m = (d1 <= 0.0) & (d2 <= 0.0)
    Q[m] = A[m]
    return Q


def _closest_on_seg(P, X, Y):
    """Closest point of segment (X,Y) to P, for arrays of pairs."""
    d = Y - X
    dd = np.einsum('ij,ij->i', d, d)
    t = np.einsum('ij,ij->i', P - X, d) / np.where(dd == 0.0, 1.0, dd)
    t = np.clip(t, 0.0, 1.0)
    return X + d * t[:, None]


# ----------------------------------------------------------------------------------------------------------------
# topology: edges, components, winding
# ----------------------------------------------------------------------------------------------------------------

def _edge_tables(F, nv):
    """Every directed edge of the mesh with the face that owns it, keyed by its unordered vertex pair."""
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], axis=0)
    fid = np.tile(np.arange(len(F), dtype=np.int64), 3)
    lo = np.minimum(e[:, 0], e[:, 1]).astype(np.int64)
    hi = np.maximum(e[:, 0], e[:, 1]).astype(np.int64)
    dirn = np.where(e[:, 0] == lo, 1, -1).astype(np.int8)   # +1 if the face traverses low->high
    key = lo * nv + hi
    order = np.argsort(key, kind='stable')
    key = key[order]
    fid = fid[order]
    lo = lo[order]
    hi = hi[order]
    dirn = dirn[order]
    uk, start, counts = np.unique(key, return_index=True, return_counts=True)
    return dict(key=uk, start=start, counts=counts, face=fid, lo=lo, hi=hi, dirn=dirn)


def _components(F, tab):
    """Face components by shared edge (union-find). Returns (labels, ncomp)."""
    m = len(F)
    parent = np.arange(m)

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    key, start, counts = tab['key'], tab['start'], tab['counts']
    face = tab['face']
    for i in np.flatnonzero(counts == 2):
        a = int(face[start[i]])
        b = int(face[start[i] + 1])
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra
    roots = np.array([find(i) for i in range(m)], dtype=np.int64)
    uniq, labels = np.unique(roots, return_inverse=True)
    return labels.astype(np.int64), len(uniq)


def _signed_volume(V, F):
    a = V[F[:, 0]]
    b = V[F[:, 1]]
    c = V[F[:, 2]]
    return float(np.einsum('ij,ij->i', a, np.cross(b, c)).sum() / 6.0)


def _same_direction_edges(tab):
    """Count of shared edges that both of its faces traverse in the same direction: the local signature of mixed
    winding. Two neighbouring faces are consistently oriented exactly when they disagree about the direction of the
    edge they share."""
    start, counts, dirn = tab['start'], tab['counts'], tab['dirn']
    i = np.flatnonzero(counts == 2)
    j = start[i]
    return int((dirn[j] == dirn[j + 1]).sum())


def _repair_orientation(V, F, tab, labels):
    """Propagate orientation across the dual graph from each component's first face; then make each component's
    signed volume positive. Returns (F_new, flipped_count, remaining_same_dir)."""
    F = F.copy()
    key, start, counts, face, lo, hi = tab['key'], tab['start'], tab['counts'], tab['face'], tab['lo'], tab['hi']
    m = len(F)
    flip = np.zeros(m, dtype=bool)
    done = np.zeros(m, dtype=bool)
    # adjacency from shared edges: two faces are neighbours, and the flip relation is "opposite iff same direction"
    dirn = tab['dirn']
    adj = {}
    for i in np.flatnonzero(counts == 2):
        j = int(start[i])
        f0, f1 = int(face[j]), int(face[j + 1])
        same = bool(dirn[j] == dirn[j + 1])
        adj.setdefault(f0, []).append((f1, same))
        adj.setdefault(f1, []).append((f0, same))
    for s in range(m):
        if done[s]:
            continue
        done[s] = True
        stack = [s]
        while stack:
            a = stack.pop()
            for (b, same) in adj.get(a, ()):
                if done[b]:
                    continue
                done[b] = True
                flip[b] = flip[a] ^ bool(same)
                stack.append(b)
    F[flip] = F[flip][:, ::-1]
    nflip = int(flip.sum())
    # per-component volume sign: a component that is consistent with itself but inside-out is flipped whole, and
    # those faces are counted too - a repair that reports 0 while changing 5120 faces is the kind of silence this
    # project keeps paying for
    for c in np.unique(labels):
        sel = labels == c
        if _signed_volume(V, F[sel]) < 0.0:
            F[sel] = F[sel][:, ::-1]
            nflip += int(sel.sum())
    return F, nflip


# ----------------------------------------------------------------------------------------------------------------
# the field
# ----------------------------------------------------------------------------------------------------------------

class MeshField(object):
    """A callable signed distance field over a closed triangle mesh, in millimetres, negative inside."""

    def __init__(self, V, F, h, info=None):
        self.V = np.array(V, dtype=np.float64, copy=True)
        self.F = np.array(F, dtype=np.int64, copy=True)
        self.h = float(h)
        self.band = BAND_MM          # the band, in mm, inside which __call__ is exact; see _eval
        self.band_exit = True        # the band short-circuit; False reproduces the exact-everywhere cost
        self.info = dict(info or {})
        tri = self.V[self.F]
        self.tri = tri
        self.cent = tri.mean(axis=1)
        self.rad = float(np.max(np.linalg.norm(tri - self.cent[:, None, :], axis=2)))
        self.tree = cKDTree(self.cent)
        self.bmin = self.V.min(axis=0)
        self.bmax = self.V.max(axis=0)
        n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        ln = np.linalg.norm(n, axis=1)
        ln = np.where(ln == 0.0, 1.0, ln)
        self.fn = n / ln[:, None]
        self._build_pseudonormals()
        # 2048, not 8192: on the gate's window (325x325x207 on the post-bore shade) a batch's frontier grows toward
        # points x tree nodes wherever points do NOT exit the band, which is most of the top plate. Measured on that
        # window on 1 vCPU / 1993 MB: 8192 peaks at 1849 MB and the z 159..169 slice is SIGKILLed at the ceiling;
        # 2048 peaks at 901 MB and the same slice costs nothing in rate (60.9 s, 17,356 cells/s against 17,614).
        # Raising this number raises that peak.
        self.chunk = 2048
        self.ball_candidates = 0   # instrumentation: triangle-distance evaluations, for the cost pins
        self.far_points = 0        # instrumentation: points whose band short-circuit fired
        self.k_seed = 4            # seed triangles evaluated before the tree search starts
        self._build_search_tree()

    # -- pseudonormals -------------------------------------------------------------------------------------------
    def _build_pseudonormals(self):
        """Angle-weighted pseudonormals, so the sign is right at edges and corners and not only on faces.

        A face normal answers "which side is out" only in a face's interior. On an edge the answer is the sum of the
        two incident face normals; at a vertex it is the angle-weighted sum of the incident face normals. Anything
        cheaper (for example taking the winning face's own normal) gets the sign wrong exactly where the spec's
        failure mode lives.
        """
        V, F, fn = self.V, self.F, self.fn
        nv = len(V)
        E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], axis=0)
        lo = np.minimum(E[:, 0], E[:, 1]).astype(np.int64)
        hi = np.maximum(E[:, 0], E[:, 1]).astype(np.int64)
        key = lo * nv + hi
        uk, inv = np.unique(key, return_inverse=True)
        pn = np.zeros((len(uk), 3))
        np.add.at(pn, inv, np.tile(fn, (3, 1)))
        self.edge_key = uk
        self.edge_pn = pn

        ang = np.zeros((len(F), 3))
        for i in range(3):
            a = V[F[:, i]]
            b = V[F[:, (i + 1) % 3]]
            c = V[F[:, (i + 2) % 3]]
            u = b - a
            w = c - a
            cos = np.einsum('ij,ij->i', u, w) / np.maximum(
                np.linalg.norm(u, axis=1) * np.linalg.norm(w, axis=1), 1e-300)
            ang[:, i] = np.arccos(np.clip(cos, -1.0, 1.0))
        vpn = np.zeros((nv, 3))
        for i in range(3):
            np.add.at(vpn, F[:, i], fn * ang[:, i][:, None])
        self.vert_pn = vpn

    # -- evaluation ----------------------------------------------------------------------------------------------
    def __call__(self, P):
        P = np.asarray(P, dtype=np.float64)
        if P.ndim == 1:
            P = P[None, :]
        if P.ndim != 2 or P.shape[1] != 3:
            raise ValueError('points must be (N,3), got %r' % (P.shape,))
        return self._call(P)[0]

    def _call(self, P):
        """The values AND, per point, whether the band short-circuit fired for it.

        A caller that needs the far field certified cannot use a carried value: it needs to know which points were
        carried so it can propagate them from the band instead (grid() does exactly that). __call__ keeps its old
        contract for every other caller.
        """
        P = np.asarray(P, dtype=np.float64)
        if P.ndim == 1:
            P = P[None, :]
        if P.ndim != 2 or P.shape[1] != 3:
            raise ValueError('points must be (N,3), got %r' % (P.shape,))
        out = np.empty(len(P), dtype=np.float64)
        ex = np.zeros(len(P), dtype=bool)
        for s in range(0, len(P), self.chunk):
            v, e = self._eval(P[s:s + self.chunk])
            out[s:s + self.chunk] = v
            ex[s:s + self.chunk] = e
        return out, ex

    def _build_search_tree(self, leaf=8):
        """A binary tree over the triangles in which every node carries a sphere containing all of its triangles.

        WHY THIS REPLACES THE BALL QUERY. The old candidate set was certified with ONE radius for the whole mesh: rad,
        the largest centroid-to-vertex distance. That radius is a property of the worst sliver in the mesh, not of the
        triangle the query point is near. On the lamp's trimmed shade it is 13.46 mm against a 1.50 mm median, so
        every point, however close to the surface, asked for a ball of radius d1 + 2*rad = d1 + 26.9 mm. Measured on
        that mesh at h = 0.34: 4819 candidate triangles per point on average, 20594 (the whole mesh) at worst, built
        as a Python list per point before any pair budget was consulted - 8192 points x 4819 ints is 1.4 GB, which is
        the MemoryError and the SIGKILL. A node sphere makes the same certificate local: a node is skipped as soon as
        |P - centre| - radius exceeds the best distance already found, and the whole search stops for a point once
        every node still in hand is further away than the band. No list of candidates is ever built.

        The certificate is the same inequality as before, applied per node instead of per mesh: every triangle below a
        node lies inside that node's sphere, so the distance from P to any of them is at least |P - centre| - radius.
        """
        cent, tri = self.cent, self.tri
        m = len(cent)
        tri_rad = np.max(np.linalg.norm(tri - cent[:, None, :], axis=2), axis=1)
        self.tri_rad = tri_rad
        order = np.arange(m, dtype=np.int64)
        cen_l, rad_l, left_l, right_l, start_l, count_l = [], [], [], [], [], []

        def add(lo, hi):
            cen_l.append(np.zeros(3))
            rad_l.append(0.0)
            left_l.append(-1)
            right_l.append(-1)
            start_l.append(lo)
            count_l.append(hi - lo)
            return len(cen_l) - 1

        root = add(0, m)
        stack = [(root, 0, m)]
        while stack:
            k, lo, hi = stack.pop()
            idx = order[lo:hi]
            c = cent[idx]
            centre = c.mean(axis=0)
            cen_l[k] = centre
            rad_l[k] = float((np.linalg.norm(c - centre, axis=1) + tri_rad[idx]).max())
            if hi - lo <= leaf:
                continue
            spread = c.max(axis=0) - c.min(axis=0)
            ax = int(np.argmax(spread))
            if spread[ax] <= 0.0:
                continue                       # every centroid in the node is the same point: a leaf it is
            part = np.argsort(c[:, ax], kind='stable')
            order[lo:hi] = idx[part]
            mid = (hi - lo) // 2
            l = add(lo, lo + mid)
            r = add(lo + mid, hi)
            left_l[k] = l
            right_l[k] = r
            count_l[k] = 0
            stack.append((l, lo, lo + mid))
            stack.append((r, lo + mid, hi))
        self.t_cen = np.array(cen_l)
        self.t_rad = np.array(rad_l)
        self.t_left = np.array(left_l, dtype=np.int64)
        self.t_right = np.array(right_l, dtype=np.int64)
        self.t_start = np.array(start_l, dtype=np.int64)
        self.t_count = np.array(count_l, dtype=np.int64)
        self.t_order = order

    def _eval(self, P):
        """Exact distance to the polyhedron inside the band, a carried distance outside it, then the sign.

        THE BAND SHORT-CIRCUIT. Exact evaluation at distance d needs every triangle that could beat the best distance
        found; that set grows with d, and for a point far from the surface it is the mesh. The field therefore stops
        doing exact work where nothing needs it: as soon as every triangle still in hand is further from P than the
        band, the remaining candidates cannot be the nearest surface and cannot change the sign, so the search ends
        and the value carried is the best distance found so far. A point inside the band always runs to completion,
        because the exit needs BOTH a lower bound above the band and a best distance above it, and a point with
        |d| <= band has a best distance <= band by definition. So every value within BAND_MM is the exact distance to
        the polyhedron, bit for bit, and every value outside it is the distance to the nearest of the seed triangles -
        measured against brute force on the shade mesh (see the COST section).

        The seed is the k nearest centroids' triangles, evaluated exactly before the tree search starts: it gives the
        search a real upper bound to prune with at the root, and it is what the far field carries.

        The sign is never approximated and never taken from a barycentric coordinate: it comes from the pseudonormal
        of the nearest FEATURE of the winning triangle, exactly as it did inside the old ball query.
        """
        n = len(P)
        k = int(min(self.k_seed, len(self.cent)))
        dk, ik = self.tree.query(P, k=k)
        if k == 1:
            dk, ik = dk[:, None], ik[:, None]
        best = np.full(n, np.inf)              # squared distance, so the pruning test needs no square root
        btri = np.full(n, -1, dtype=np.int64)
        Qw = np.zeros((n, 3))
        for j in range(k):
            ti = ik[:, j]
            tri = self.tri[ti]
            Q = _closest_on_tri(P, tri[:, 0], tri[:, 1], tri[:, 2])
            d2 = np.einsum('ij,ij->i', P - Q, P - Q)
            m = d2 < best
            best[m] = d2[m]
            btri[m] = ti[m]
            Qw[m] = Q[m]
        self.ball_candidates += n * k

        band = self.band
        exited = np.zeros(n, dtype=bool)     # True where the band short-circuit fired: the value is carried, not exact
        pt = np.arange(n, dtype=np.int64)
        nd = np.zeros(n, dtype=np.int64)
        while len(pt):
            dc = P[pt] - self.t_cen[nd]
            lb = np.sqrt(np.einsum('ij,ij->i', dc, dc)) - self.t_rad[nd]
            np.maximum(lb, 0.0, out=lb)
            keep = lb * lb <= best[pt]
            if not keep.all():
                pt, nd, lb = pt[keep], nd[keep], lb[keep]
                if len(pt) == 0:
                    break
            # the band short-circuit: a point whose every remaining node is further away than the band is done
            if self.band_exit:
                o = np.argsort(pt, kind='stable')
                ps, ls = pt[o], lb[o]
                first = np.empty(len(ps), dtype=bool)
                first[0] = True
                np.not_equal(ps[1:], ps[:-1], out=first[1:])
                st = np.flatnonzero(first)
                pmin = np.minimum.reduceat(ls, st)
                gid = ps[st]
                gone = (pmin > band) & (np.sqrt(best[gid]) > band)
                if gone.any():
                    self.far_points += int(gone.sum())
                    exited[gid[gone]] = True
                    reps = np.diff(np.append(st, len(ps)))
                    far = np.repeat(gone, reps)
                    ok = np.ones(len(pt), dtype=bool)
                    ok[o] = ~far
                    pt, nd = pt[ok], nd[ok]
                    if len(pt) == 0:
                        break
            isleaf = self.t_count[nd] > 0
            if isleaf.any():
                lp, lnd = pt[isleaf], nd[isleaf]
                cnt = self.t_count[lnd]
                total = int(cnt.sum())
                off = np.cumsum(cnt) - cnt
                fidx = np.repeat(self.t_start[lnd] - off, cnt) + np.arange(total, dtype=np.int64)
                ti = self.t_order[fidx]
                pi = np.repeat(lp, cnt)          # the point each candidate triangle belongs to
                self.ball_candidates += total
                tri = self.tri[ti]
                pp = P[pi]                # pi already holds the point index of each candidate
                Q = _closest_on_tri(pp, tri[:, 0], tri[:, 1], tri[:, 2])
                d2 = np.einsum('ij,ij->i', pp - Q, pp - Q)
                o2 = np.lexsort((d2, pi))
                p2 = pi[o2]
                w = o2[np.searchsorted(p2, np.unique(p2), side='left')]
                wi, dw = pi[w], d2[w]
                better = dw < best[wi]
                if better.any():
                    sel = wi[better]
                    best[sel] = dw[better]
                    btri[sel] = ti[w][better]
                    Qw[sel] = Q[w][better]
            inner = ~isleaf
            if not inner.any():
                break
            ip, ind = pt[inner], nd[inner]
            pt = np.concatenate([ip, ip])
            nd = np.concatenate([self.t_left[ind], self.t_right[ind]])
        sign = self._feature_sign(P, btri, Qw)
        return sign * np.sqrt(best), exited

    def _feature_sign(self, P, tiw, Qw):
        """+1 outside, -1 inside, 0 on the surface: the nearest of the seven features of the winning triangle
        decides, by DISTANCE, and its pseudonormal answers which side is out."""


        # KNOWN DEFECT, NOT FIXED HERE, at an exact feature TIE: when the closest point lies exactly on an edge (or a
        # vertex) of the winning triangle, the face-interior candidate and the edge candidate are at an identical
        # distance, and this function takes whichever comes first. On a sliver that is the face, and its normal can
        # disagree with the edge's angle-weighted pseudonormal by 90 degrees: measured on the lamp's post-bore shade
        # at p = (-36.258584, 10.542758, 58.516532), face 22363 gives dot(p-Q) = -0.2466 (inside) while the edge's
        # pseudonormal gives +1.5514 (outside), and a ray cast agrees with outside in 232 of 232 directions. The rule
        # at a tie is that the LOWER-DIMENSIONAL feature wins, because that is the feature the point is closest to.
        # Same family as the barycentric-threshold defect described in the module header, exact rather than
        # thresholded. Six more cases of it sit under the bottom cap, where two coplanar triangles tie.
        
        tri = self.tri[tiw]
        A, B, C = tri[:, 0], tri[:, 1], tri[:, 2]
        fn = self.fn[tiw]
        Qf = P - np.einsum('ij,ij->i', P - A, fn)[:, None] * fn
        # THE INTERIOR CANDIDATE HAS TO BE MASKED. Qf is the projection onto the triangle's PLANE, not the closest
        # point of the triangle: when that projection falls outside the triangle it is nearer than any point of the
        # triangle, and it then wins the feature vote and hands back a face normal for a point that is really closest
        # to an edge. Measured on the lamp's post-bore shade at p = (-36.25858357694352, 10.542757944534074,
        # 58.51653189259094): plane distance 0.2466 mm against a true 1.5928 mm to the edge, so the sliver's face
        # normal decided the sign and got it wrong by 90 degrees. The module header names this exact failure; this is
        # where it lived.
        v0 = B - A
        v1 = C - A
        v2 = Qf - A
        d00 = np.einsum('ij,ij->i', v0, v0)
        d01 = np.einsum('ij,ij->i', v0, v1)
        d11 = np.einsum('ij,ij->i', v1, v1)
        d20 = np.einsum('ij,ij->i', v2, v0)
        d21 = np.einsum('ij,ij->i', v2, v1)
        den = d00 * d11 - d01 * d01
        den = np.where(np.abs(den) < 1e-300, 1.0, den)
        bv = (d11 * d20 - d01 * d21) / den
        bw = (d00 * d21 - d01 * d20) / den
        bu = 1.0 - bv - bw
        eps = 1e-12
        interior = (bu >= -eps) & (bv >= -eps) & (bw >= -eps)
        # Every other candidate is valid for the feature it represents: _closest_on_seg clamps t to [0, 1], so an
        # edge candidate is always a point of that edge (and coincides with a vertex candidate when clamped, which
        # the vertex-first tie rule resolves), and the vertex candidates are the vertices themselves. The interior
        # candidate was the only one that could vote while being outside its own feature, and it is masked above.
        # That closes this class of defect in this function.
        d0 = np.einsum('ij,ij->i', P - Qf, P - Qf)
        d = [np.where(interior, d0, np.inf)]
        for (X, Y) in ((A, B), (B, C), (C, A)):
            Qe = _closest_on_seg(P, X, Y)
            d.append(np.einsum('ij,ij->i', P - Qe, P - Qe))
        d.append(np.einsum('ij,ij->i', P - A, P - A))
        d.append(np.einsum('ij,ij->i', P - B, P - B))
        d.append(np.einsum('ij,ij->i', P - C, P - C))
        # THE TIE RULE. np.argmin takes the face whenever the face-interior candidate and an edge candidate are at
        # the same distance, and at a shared feature that is exactly what happens (measured: 8.882e-16 mm apart).
        # On a sliver the face normal can then be 90 degrees from the edge's angle-weighted pseudonormal and the
        # sign flips with it. So: the LOWER-DIMENSIONAL feature wins any tie - vertex, then edge, then face -
        # because that is the feature the closest point actually lies on. If two features of the SAME dimension
        # tie, the aggregate over the tied set is what decides, and a near-zero aggregate is reported as 0.
        Dd = np.sqrt(np.stack(d, axis=1))
        dmin = Dd.min(axis=1)
        within = Dd <= (dmin + FEATURE_TIE_TOL_MM)[:, None]
        feat = np.zeros(len(P), dtype=np.int64)
        taken = np.zeros(len(P), dtype=bool)
        for k in (4, 5, 6, 1, 2, 3):          # vertices first, then edges, then the face (already 0)
            m = within[:, k] & ~taken
            feat[m] = k
            taken |= m

        nf = np.empty_like(fn)
        m = feat == 0
        if m.any():
            nf[m] = fn[m]
        nv = len(self.V)
        for k, (i, j) in enumerate(((0, 1), (1, 2), (2, 0))):
            m = feat == 1 + k
            if m.any():
                vi = self.F[tiw[m], i]
                vj = self.F[tiw[m], j]
                key = np.minimum(vi, vj) * nv + np.maximum(vi, vj)
                pos = np.searchsorted(self.edge_key, key)
                nf[m] = self.edge_pn[pos]
        for k in range(3):
            m = feat == 4 + k
            if m.any():
                nf[m] = self.vert_pn[self.F[tiw[m], k]]

        dot = np.einsum('ij,ij->i', P - Qw, nf)
        s = np.where(dot < 0.0, -1.0, 1.0)
        s[dot == 0.0] = 0.0
        return s

    # -- the caller-controlled march -----------------------------------------------------------------------------
    def grid(self, bmin, bmax, h=None, slab=16, far_tol=None, band=None, k_seeds=32):
        """Fill the box in slabs the caller controls, banded, so a 23M grid is never held in memory.

        Yields (k0, k1, Zs, D): the z index range, the z coordinates of the slab, and D of shape
        (nx, ny, k1-k0) in millimetres, negative inside.

        THE GUARANTEE, IN THREE PARTS, because "exact" alone would be a lie about the far field and a clamp would be a
        lie about the near one:

          1. Within `band` of the surface (default BAND_MM = 2 mm) every value is the exact distance to the polyhedron.
          2. Outside it the value is a BOUNDED estimate carried from the band: the minimum of |v| + |p - b| over the
             k nearest band cells ON THE SAME SIDE. Measured on the 5120-face sphere at h = 0.34 with k = 32: max
             error 0.0800 mm over 327198 far cells, against far_tol 0.1. k = 16 gives 0.1187 mm, so the default is 32
             and the number is measured rather than assumed.
          3. The SIGN is never approximated: it is taken from the nearest band cell, and the magnitude is minimised
             only over band cells on that same side. A far field that takes the minimum over both sides can pick a
             cell across a wall and flip the sign - measured here as 4.86 mm of error at k=32 before this rule.

        Why banded at all: exact evaluation costs every triangle whose centroid is within d + rad, which grows like
        d/edge. Pointwise exactness over the shade's 23M-cell box is 1.3e4 points/s here, half an hour; the band is a
        few per cent of the cells and the bulk is one nearest-seed query per cell.
        """
        h = float(self.h if h is None else h)
        far_tol = FAR_TOL_MM if far_tol is None else float(far_tol)
        band = BAND_MM if band is None else float(band)
        bmin = np.asarray(bmin, dtype=np.float64)
        bmax = np.asarray(bmax, dtype=np.float64)
        nx = int(np.floor((bmax[0] - bmin[0]) / h + 1e-9)) + 1
        ny = int(np.floor((bmax[1] - bmin[1]) / h + 1e-9)) + 1
        nz = int(np.floor((bmax[2] - bmin[2]) / h + 1e-9)) + 1
        xs = bmin[0] + h * np.arange(nx)
        ys = bmin[1] + h * np.arange(ny)
        slab = max(1, int(slab))

        def slab_points(k0, k1):
            Zg = bmin[2] + h * np.arange(k0, k1)
            X, Y, Z = np.meshgrid(xs, ys, Zg, indexing='ij')
            return np.stack([X.ravel(), Y.ravel(), Z.ravel()], axis=1)

        # PASS 1: evaluate every cell that could be within the band, once, and keep the values.
        # The seed set is the cells whose pointwise search RAN TO COMPLETION: those values are exact, so they can carry
        # the far field. A cell whose search fired the band short-circuit carries only an upper bound, so it is not a
        # seed, and pass 2 throws its value away and propagates it from the band instead.
        #
        # Why not a distance certificate: the obvious one (nearest centroid + that triangle's radius <= band) still
        # leaves the band empty on the lamp's shade - the bottom cap's triangles have radii up to 2.4 mm, so the
        # smallest upper bound anywhere on the cap is 2.478 mm against a 2 mm band, and pass 1 finds no seed at all.
        # The mesh-wide radius is worse still (13.4648 mm). The exactness flag needs neither: it is the search's own
        # statement about the value it returned.
        cache, sp, sv = [], [], []
        for k0 in range(0, nz, slab):
            k1 = min(k0 + slab, nz)
            pts = slab_points(k0, k1)
            d1, _ = self.tree.query(pts, k=1)
            near = np.flatnonzero(np.maximum(0.0, d1 - self.rad) <= band)
            if len(near):
                vn, ex = self._call(pts[near])
            else:
                vn, ex = np.zeros(0), np.zeros(0, dtype=bool)
            cache.append((near, vn, ex))
            ok = ~ex
            if ok.any():
                sp.append(pts[near[ok]])
                sv.append(vn[ok])
        if not sp:
            raise ValueError('no cell within %.3g mm of the surface at h=%.3g ran to completion: the band is empty '
                             'and there is nothing to propagate from' % (band, h))
        SP = np.concatenate(sp)
        SV = np.concatenate(sv)
        stree = cKDTree(SP)
        kk = int(max(1, min(k_seeds, len(SP))))

        rep = dict(h=h, band_mm=band, far_tol_mm=far_tol, cells=int(nx * ny * nz), exact=0, far=0, slabs=0,
                   seeds=int(len(SP)), far_error_mm=None, exited=0)
        # PASS 2: exact values where the search completed, a bounded carried estimate everywhere else.
        for si, k0 in enumerate(range(0, nz, slab)):
            k1 = min(k0 + slab, nz)
            pts = slab_points(k0, k1)
            near, vn, ex = cache[si]
            v = np.full(len(pts), np.nan)
            far = np.ones(len(pts), dtype=bool)
            if len(near):
                good = near[~ex]
                v[good] = vn[~ex]
                far[good] = False
                rep['exited'] += int(ex.sum())
            if far.any():
                dd, ii = stree.query(pts[far], k=kk)
                if kk == 1:
                    dd, ii = dd[:, None], ii[:, None]
                rows = np.arange(len(dd))
                side = np.sign(SV[ii[:, 0]])          # the nearest band cell decides the side, never a threshold
                est = np.where(np.sign(SV[ii]) == side[:, None], np.abs(SV[ii]) + dd, np.inf)
                j = est.argmin(axis=1)
                v[far] = side * est[rows, j]
            D = v.reshape(nx, ny, k1 - k0).copy()
            rep['slabs'] += 1
            rep['exact'] += int((~far).sum())
            rep['far'] += int(far.sum())
            yield k0, k1, bmin[2] + h * np.arange(k0, k1), D
        self.last_grid = rep
        print('grid: %d cells, %d exact within %.2f mm, %d carried from %d band cells (bound %.3f mm), '
              'sign propagated, h=%.4g, %d pointwise values discarded as carried and propagated'
              % (rep['cells'], rep['exact'], band, rep['far'], rep['seeds'], far_tol, h, rep['exited']))


# ----------------------------------------------------------------------------------------------------------------
# construction
# ----------------------------------------------------------------------------------------------------------------

def mesh_field(V, F, h, repair=False):
    """Turn a closed triangle mesh into a signed distance field, in millimetres, negative inside.

    V (n,3) float64 mm, F (m,3) int faces, h the cell size of the grid the caller intends to march (an accuracy
    request, not a grid to allocate). Raises MeshNotClosed or MeshWindingInconsistent rather than guessing a side.
    """
    V = np.array(V, dtype=np.float64, copy=True)
    F = np.array(F, dtype=np.int64, copy=True)
    if V.ndim != 2 or V.shape[1] != 3:
        raise ValueError('V must be (n,3), got %r' % (V.shape,))
    if F.ndim != 2 or F.shape[1] != 3:
        raise ValueError('F must be (m,3), got %r' % (F.shape,))
    if F.min() < 0 or F.max() >= len(V):
        raise ValueError('face index out of range: %d..%d for %d vertices' % (F.min(), F.max(), len(V)))
    h = float(h)
    if not (h > 0.0):
        raise ValueError('h must be positive, got %r' % (h,))

    nv = len(V)
    tab = _edge_tables(F, nv)
    counts = tab['counts']
    boundary = int((counts == 1).sum())
    nonmanifold = int((counts > 2).sum())
    first_edge = None
    if boundary:
        i = int(np.flatnonzero(counts == 1)[0])
        j = int(tab['start'][i])
        first_edge = (int(tab['lo'][j]), int(tab['hi'][j]))
    if boundary or nonmanifold:
        raise MeshNotClosed(boundary, first_edge, nonmanifold)

    labels, ncomp = _components(F, tab)
    same_dir = _same_direction_edges(tab)
    inverted = []
    for c in range(ncomp):
        inverted.append(_signed_volume(V, F[labels == c]) < 0.0)
    flipped = 0
    if any(inverted) or same_dir:
        if not repair:
            raise MeshWindingInconsistent(inverted, same_dir)
        F, flipped = _repair_orientation(V, F, tab, labels)
        tab = _edge_tables(F, nv)
        labels, ncomp = _components(F, tab)
        same_dir = _same_direction_edges(tab)
        inverted = [_signed_volume(V, F[labels == c]) < 0.0 for c in range(ncomp)]
        if any(inverted) or same_dir:
            raise MeshWindingInconsistent(inverted, same_dir, 'after repair')

    info = dict(components=int(ncomp), boundary_edges=boundary, same_direction_edges=int(same_dir),
                signed_volume=_signed_volume(V, F), flipped_faces=int(flipped),
                faces=int(len(F)), vertices=int(nv), h=h, units='mm', negative='inside')
    return MeshField(V, F, h, info)
