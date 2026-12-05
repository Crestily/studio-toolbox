"""trimbool1: the boolean half of capability 3, as an INSTRUMENT rather than a verdict.

A trim refuses when its loop is wrong (trim1). A BOOLEAN cannot: it is a global operation over a shell, so a wrong loop on one
operand produces a body that can be closed, manifold and chi-correct and still be wrong. The question here is therefore not
"does it raise" but "what does the result CLAIM that the truth does not", and the answer has to be a number.

Three numbers, all measured:
  volume_in     what the body claims, integrated over the region its OWN trim loop encloses
  volume_out    what the truth has, integrated over the region the analytic field actually has above the plane
  residue       volume_in - volume_out, in mm^3 and as a fraction
plus the topology the body really has (closed, manifold) from bool1.check, so a body that is topologically perfect and
volumetrically wrong shows up as exactly that, and a body that is topologically broken shows up as that instead.

The CLOSURE AUDIT is over the TRIMMED boundary, not over the original faces. A trimmed patch's boundary is not a seam, so an
audit that only walks the original faces passes on a body that ignored the trim entirely. closure_audit() measures how far each
sample of the trimmed boundary sits from the body's own wall, so a body that honours the trim and a body that ignored it give
different numbers instead of the same green.
"""
import numpy as np

TOL = 1e-6


def _inside(uv_loop, pts):
    """Ray crossing, vectorised over points. uv_loop is a cycle without a duplicated end."""
    x = pts[:, 0][:, None]; y = pts[:, 1][:, None]
    x0 = uv_loop[:, 0][None, :]; y0 = uv_loop[:, 1][None, :]
    x1 = np.roll(uv_loop[:, 0], -1)[None, :]; y1 = np.roll(uv_loop[:, 1], -1)[None, :]
    cond = (y0 > y) != (y1 > y)
    with np.errstate(divide='ignore', invalid='ignore'):
        xint = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
    return (np.sum(cond & (x < xint), axis=1) % 2) == 1


def region_volume(S, uv_loop, z0, m=90):
    """Volume between the patch and the plane z = z0 over the parameter region INSIDE the loop. Cell centres, Jacobian-weighted."""
    g = (np.arange(m) + 0.5) / m
    h = 1.0 / m
    U, V = np.meshgrid(g, g, indexing='ij')
    pts = np.stack([U.ravel(), V.ravel()], 1)
    P = pts[_inside(uv_loop, pts)]
    if len(P) == 0:
        return dict(volume=0.0, area=0.0, cells=0)
    Z = np.array([S.point(u, v)[2] for u, v in P])
    du = np.array([(S.point(u + h / 2, v)[:2] - S.point(u - h / 2, v)[:2]) / h for u, v in P])
    dv = np.array([(S.point(u, v + h / 2)[:2] - S.point(u, v - h / 2)[:2]) / h for u, v in P])
    jac = np.abs(du[:, 0] * dv[:, 1] - du[:, 1] * dv[:, 0])
    return dict(volume=float(np.sum((Z - z0) * jac) * h * h), area=float(np.sum(jac) * h * h), cells=int(len(P)))


def region_volume_analytic(S, uv_loop, z0, hfun, excl=None, m=140):
    """The truth for ONE trimmed patch: the region the trim loop encloses (parameter space, inside the loop), heights from the
    ANALYTIC field rather than from the mesh's surface, optionally with a footprint excluded (a box that was subtracted).
    Kept separate from region_volume() on purpose: that one quotes what the body claims, this one what the truth has."""
    g = (np.arange(m) + 0.5) / m
    h = 1.0 / m
    U, V = np.meshgrid(g, g, indexing='ij')
    pts = np.stack([U.ravel(), V.ravel()], 1)
    P = pts[_inside(uv_loop, pts)]
    if len(P) == 0:
        return dict(volume=0.0, area=0.0, cells=0)
    XYZ = np.array([S.point(u, v) for u, v in P])
    du = np.array([(S.point(u + h / 2, v)[:2] - S.point(u - h / 2, v)[:2]) / h for u, v in P])
    dv = np.array([(S.point(u, v + h / 2)[:2] - S.point(u, v - h / 2)[:2]) / h for u, v in P])
    jac = np.abs(du[:, 0] * dv[:, 1] - du[:, 1] * dv[:, 0])
    Z = np.asarray(hfun(XYZ[:, 0], XYZ[:, 1]), float) - z0
    Z[Z <= 0] = 0.0
    if excl is not None:
        Z[excl(XYZ[:, 0], XYZ[:, 1])] = 0.0
    return dict(volume=float(np.sum(Z * jac) * h * h), area=float(np.sum(jac) * h * h), cells=int(len(P)))


def field_volume(hfun, z0, half=60.0, m=700):
    """The truth: volume above z = z0 of the analytic field, on its own grid, sharing no code with the trim."""
    g = np.linspace(-half, half, m)
    X, Y = np.meshgrid(g, g, indexing='ij')
    H = hfun(X, Y) - z0
    H[H <= 0] = 0.0
    return dict(volume=float(H.sum() * (g[1] - g[0]) ** 2), area=float((H > 0).sum() * (g[1] - g[0]) ** 2))


def balance(vin, vout):
    return dict(volume_in=vin, volume_out=vout, residue=vin - vout,
                residue_rel=(vin - vout) / vout if vout else float('inf'))


def volume_signed(V, F):
    A, B, C = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    return float(np.sum(np.einsum('ij,ij->i', A, np.cross(B, C))) / 6.0)


def cap_mesh(S, uv_loop, z0, m=60):
    """A closed body for the trimmed cap: the cells whose CENTRE is inside the loop become top triangles, the same cells at z0
    become the base, and every cell side facing an excluded cell gets a vertical wall quad. Cell-based on purpose: a
    vertex-based mask leaves unmatched edges wherever the mask has a one-vertex-wide tongue, and then the body is not closed
    for a reason that has nothing to do with the trim. The staircase gives the body an O(cell) volume bias: the quoted volume
    comes from region_volume(), and this mesh is what the TOPOLOGY checks and the closure audit run on."""
    g = np.linspace(0.0, 1.0, m + 1)
    cen = (np.arange(m) + 0.5) / m
    CU, CV = np.meshgrid(cen, cen, indexing='ij')
    inc = _inside(uv_loop, np.stack([CU.ravel(), CV.ravel()], 1)).reshape(m, m)
    vid = {}
    Vt = []

    def top(i, j):
        k = (i, j)
        if k not in vid:
            vid[k] = len(Vt); Vt.append(S.point(g[i], g[j]))
        return vid[k]

    F = []
    for i in range(m):
        for j in range(m):
            if not inc[i, j]:
                continue
            a, b, c, d = top(i, j), top(i + 1, j), top(i + 1, j + 1), top(i, j + 1)
            F.append((a, b, c)); F.append((a, c, d))
    nt = len(Vt)
    V = np.array(Vt + [(p[0], p[1], z0) for p in Vt], float)
    for i in range(m):
        for j in range(m):
            if not inc[i, j]:
                continue
            a, b, c, d = vid[(i, j)], vid[(i + 1, j)], vid[(i + 1, j + 1)], vid[(i, j + 1)]
            F.append((a + nt, c + nt, b + nt)); F.append((a + nt, d + nt, c + nt))
    wall = []
    sides = (((0, -1), (0, 0), (1, 0), 0), ((0, 1), (0, 1), (1, 1), 1), ((-1, 0), (0, 0), (0, 1), 1), ((1, 0), (1, 0), (1, 1), 0))
    for i in range(m):
        for j in range(m):
            if not inc[i, j]:
                continue
            for (di, dj), (pi, pj), (qi, qj), flip in sides:
                ii, jj = i + di, j + dj
                if 0 <= ii < m and 0 <= jj < m and inc[ii, jj]:
                    continue
                a, b = vid[(i + pi, j + pj)], vid[(i + qi, j + qj)]
                if flip:
                    F.append((a, b + nt, a + nt)); F.append((a, b, b + nt))
                else:
                    F.append((a, a + nt, b + nt)); F.append((a, b + nt, b))
                wall.append((V[a], V[b]))
    F = np.array(F, int)
    if volume_signed(V, F) < 0:
        F = F[:, ::-1]
    return dict(V=V, F=F, inc=inc, m=m, n_top=int(inc.sum()), wall=np.array(wall) if wall else np.zeros((0, 2, 3)))


def loop_integrity(uv):
    """The properties a self-crossing loop might be caught by, measured rather than assumed: the turning number (rotation
    number, exactly +/-1 for a simple closed curve), the signed area against the parity area (a doubly-wound lune makes the
    signed area larger than the parity area), and the crossing count itself. Reported together because on the loops this project
    has, the first two DO NOT DISCRIMINATE and only the crossing count does - which is the finding, not the measurement."""
    P = np.asarray(uv, float)
    n = len(P)
    tot = 0.0
    for i in range(n):
        a = P[i] - P[i - 1]; b = P[(i + 1) % n] - P[i]
        na = float(np.hypot(a[0], a[1])); nb = float(np.hypot(b[0], b[1]))
        if na < 1e-12 or nb < 1e-12:
            continue
        tot += float(np.arctan2(a[0] * b[1] - a[1] * b[0], a[0] * b[0] + a[1] * b[1]))
    area = 0.5 * float(sum(P[i, 0] * P[(i + 1) % n, 1] - P[(i + 1) % n, 0] * P[i, 1] for i in range(n)))
    m = 400
    g = (np.arange(m) + 0.5) / m
    U, V = np.meshgrid(g, g, indexing='ij')
    pts = np.stack([U.ravel(), V.ravel()], 1)
    parity = float(_inside(P, pts).mean())
    return dict(turning=tot / (2 * np.pi), area_signed=area, area_parity=parity,
                area_ratio=(area / parity if parity else float('nan')),
                crossings=loop_self_crossings(P)['count'])


def patch_open(S, uv_loop, K=10, z=None, keep_collinear=False):
    """One trimmed patch as an OPEN surface: the exact rim ring plus K-1 concentric interior rings, no base and no wall. Two
    patches that must share one curve are two of these whose rims are the same curve; whether they are is a measurement
    (seam_gap), not an assumption. z=None takes the surface heights; z=const builds the flat patch at that height, which is how
    a cap and its base are the two patches of one shell."""
    # collinear points are KEPT here: a seam is a straight line in parameter space, so dropping collinear points would collapse
    # the very samples the two patches have to share, and the weld would then leave a T-junction instead of a seam.
    uv = _dedup_loop(uv_loop, drop_collinear=not keep_collinear)
    s_ = 0.0
    for i in range(len(uv)):
        j = (i + 1) % len(uv)
        s_ += uv[i, 0] * uv[j, 1] - uv[j, 0] * uv[i, 1]
    if s_ < 0:
        uv = uv[::-1].copy()
    n = len(uv)
    P0, vis = _seed(uv)
    V, top = [], {}
    for k in range(1, K):
        t = k / float(K)
        top[k] = []
        for i in range(n):
            q = P0 + t * (uv[i] - P0)
            w = S.point(float(q[0]), float(q[1]))
            V.append((float(w[0]), float(w[1]), float(w[2]) if z is None else float(z)))
            top[k].append(len(V) - 1)
    rim = []
    for i in range(n):
        w = S.point(float(uv[i, 0]), float(uv[i, 1]))
        V.append((float(w[0]), float(w[1]), float(w[2]) if z is None else float(z)))
        rim.append(len(V) - 1)
    ap = len(V)
    w = S.point(float(P0[0]), float(P0[1])); V.append((float(w[0]), float(w[1]), float(w[2]) if z is None else float(z)))
    F = []
    for i in range(n):
        j = (i + 1) % n
        F.append((ap, top[1][i], top[1][j]))
    for k in range(1, K - 1):
        for i in range(n):
            j = (i + 1) % n
            a, b = top[k][i], top[k][j]; c, d = top[k + 1][j], top[k + 1][i]
            F.append((a, c, b)); F.append((a, d, c))
    for i in range(n):
        j = (i + 1) % n
        F.append((top[K - 1][i], rim[j], top[K - 1][j])); F.append((top[K - 1][i], rim[i], rim[j]))
    return dict(V=np.array(V, float), F=np.array(F, int), rim=rim, rim_xyz=np.array([V[i] for i in rim]),
                seed=P0, K=K, n_top=n)


def patch_tri(S, uv_loop, refine=2, z=None):
    """A trimmed patch as an OPEN surface, triangulated so that the region does NOT have to be star-shaped: ear clipping of
    the boundary polygon (which is exact for any simple polygon), the collinear boundary samples re-inserted along the edges
    they belong to, and the mesh refined by EDGE BISECTION IN UV (see _bisect_uv): every interior edge is bisected, boundary
    edges are never touched, and the new vertices are uv midpoints mapped through S.point, so they land exactly on the
    surface. A centroid split adds a vertex and subdivides no edge, which converges only first order (measured 0.52 per step
    on the four-patch shell); uv bisection converges at about a quarter per step. patch_open shrinks concentric rings toward one interior
    seed, which is only valid when every boundary point can see that seed; a clipped or concave region violates it and the rings
    self-intersect. THIS function has no such assumption. Boundary edges are never subdivided, so the rim and any seam keep
    exactly the samples they were given - which is what two patches that must share a curve need."""
    P = _dedup_loop(uv_loop, drop_collinear=False)
    s_ = 0.0
    for i in range(len(P)):
        j = (i + 1) % len(P)
        s_ += P[i, 0] * P[j, 1] - P[j, 0] * P[i, 1]
    if s_ < 0:
        P = P[::-1].copy()
    n = len(P)
    keep, changed, guard = list(range(n)), True, 0
    while changed and guard < 50:
        guard += 1
        changed = False
        out = []
        m = len(keep)
        for a in range(m):
            i0, i1, i2 = keep[a - 1], keep[a], keep[(a + 1) % m]
            A, B, C = P[i0], P[i1], P[i2]
            ab = C - A
            L = float(np.hypot(ab[0], ab[1]))
            if L > 0 and abs((B[0] - A[0]) * ab[1] - (B[1] - A[1]) * ab[0]) / L < 1e-9:
                changed = True
                continue
            out.append(i1)
        if len(out) >= 3:
            keep = out
    R = P[keep]
    tris = earclip(R)
    if len(tris) != len(R) - 2:
        raise ValueError('ear clipping gave %d triangles for %d boundary vertices (needs %d): the region is not simple' %
                         (len(tris), len(R), len(R) - 2))
    # boundary runs: for consecutive reduced vertices, the collinear samples between them in P
    # keys are POSITIONS in keep (0..m-1), the same index space earclip returns, not the original loop indices:
    # keyed by original indices the lookup below almost never matched, so the collinear boundary samples were dropped
    # and a curved seam silently became a straight chord (found 2026-12-05, curved-seam shell 28.6 % low on volume).
    between = {}
    for k in range(len(keep)):
        a = int(keep[k]); b = int(keep[(k + 1) % len(keep)])
        run, cur = [], (a + 1) % n
        while cur != b:
            run.append(P[cur]); cur = (cur + 1) % n
        between[(k, (k + 1) % len(keep))] = run
    Vuv = [P[i] for i in keep]
    F = []
    for (i, j, k) in tris:
        # earclip's winding is not guaranteed to follow the reduced polygon, and the polygon below is built by walking
        # (i,j), (j,k), (k,i) IN ORDER: a clockwise triangle would make the fan overlap itself. Measured 2026-12-05: with
        # clockwise triangles the seam route went from 29218 clean faces to 524 non-manifold and 1048 flipped edges at
        # refine 3 and a volume of 103 mm3 instead of 1876. Orient every triangle to the polygon's own sense first.
        if ((P[keep[j]][0] - P[keep[i]][0]) * (P[keep[k]][1] - P[keep[i]][1])
                - (P[keep[j]][1] - P[keep[i]][1]) * (P[keep[k]][0] - P[keep[i]][0])) < 0.0:
            j, k = k, j
        # EVERY boundary edge of the triangle gets its collinear samples reinserted, not just the first one that has any.
        # The old code ran `break` after the first non-empty run, and every corner triangle of a region has TWO boundary
        # edges - so one run per corner triangle was silently dropped: those samples vanished from the mesh and the
        # boundary there became a chord. On the square below that lost half of the 72 samples; the rim check further down
        # is what caught it (2026-12-05). The polygon is a triangle with subdivided edges, fanned from a real corner.
        poly = [i]
        for (u_, v_) in ((i, j), (j, k), (k, i)):
            # `between` is keyed by the loop's own direction, so a triangle whose edge runs the other way needs the run
            # looked up reversed - the reversal the old code did before its break. Dropping it loses the run entirely.
            extra = between.get((u_, v_))
            if extra is None:
                extra = list(between.get((v_, u_), []))[::-1]
            if extra:
                poly.extend(len(Vuv) + t for t in range(len(extra)))
                Vuv.extend(extra)
            # the closing edge of the walk is (k, i), so its end vertex IS the polygon's first vertex: appending it again
            # would repeat i, and the fan would then contain a degenerate triangle and a reversed one. Measured 2026-12-05
            # on a square: 74 one-face edges instead of 72, one edge with three faces, 15 faces wound downward.
            if v_ != i:
                poly.append(v_)
        if len(poly) == 3:
            F.append((i, j, k))
        else:
            # Fan from the triangle's CENTROID, not from a corner. Every sample on a seam line is collinear with the two
            # corners of that edge, so a fan from a corner makes every triangle on that chain have EXACTLY ZERO area in
            # parameter space - and three points on a curved surface along one parameter line do span a real 3D triangle,
            # so those zero-area faces carried 3D area with no uv footprint: a spurious volume that does not shrink when
            # the interior is refined. Measured 2026-12-05 on a square with 18 collinear samples per edge: 18 of 70 faces
            # were zero-area at refine 0. The centroid is strictly interior, so every fan triangle has positive area.
            cu = (P[keep[i]] + P[keep[j]] + P[keep[k]]) / 3.0
            c = len(Vuv)
            Vuv.append(cu)
            for t in range(len(poly)):
                F.append((c, poly[t], poly[(t + 1) % len(poly)]))
    Vuv, F = _bisect_uv(Vuv, F, refine)
    Vuv = np.asarray(Vuv, float)
    if z is None:
        V = np.array([S.point(float(u), float(v)) for u, v in Vuv], float)
    else:
        XY = np.array([S.point(float(u), float(v))[:2] for u, v in Vuv], float)
        V = np.column_stack([XY, np.full(len(Vuv), float(z))])
    # rim: the patch's boundary as indices into V, in the loop's OWN order, so rim_xyz is the boundary CURVE.
    # The old line was `[int(keep[k]) for k in range(len(keep))]` - indices into the input loop P used as indices into V.
    # That is valid only when nothing was dropped. With collinear boundary samples (which is exactly what a seam line is)
    # the reduced vertices are few and the reinserted samples many, so the rim either raised IndexError (a small region,
    # found 2026-12-05 on a square) or - when V happened to be long enough - silently pointed at INTERIOR vertices. No
    # consumer read it yet, so no measured number is affected; it is fixed here rather than left as a trap for the seam work.
    # Every loop sample must be ON the patch boundary: this raises when one is missing instead of returning a rim that skips it.
    rim = []
    for p in P:
        hit = np.nonzero(np.abs(Vuv - p).max(axis=1) <= 1e-12)[0]
        if len(hit) == 0:
            raise ValueError('a loop sample is missing from the patch boundary: %r' % (p,))
        rim.append(int(hit[0]))
    return dict(V=V, F=np.array(F, int), rim=rim, rim_xyz=V[rim], n_top=len(rim), refine=refine, uv=Vuv)


def wall_faces(top, bot, offset=0):
    """Faces for a vertical wall between two rims that are the same polygon in the same order, wound OUTWARD.

    The quad is (top_k, top_k+1, bot_k+1, bot_k), and its winding is decided by two things at once: the rim's own winding in
    xy, and WHICH SIDE OF THE PLANE the surface is on. A body above the plane and a body below it need opposite windings for
    the same rim order, because the outward horizontal direction is the same in both cases while the quad's vertex order
    reverses. Measured 2026-12-05: a rule that used the vertical edge (base of the SAME rim vertex) instead of the quad's
    own edge lost the horizontal component and so always picked the same branch - correct for a region below the plane,
    inverted for one above it, which left a CONSTANT 1898.75 mm3 error on a 944.65 mm3 half body. A fixed error that
    refinement cannot remove reads exactly like a first-order defect, and it was the harness (F4).

    Both rims must be the same polygon in the same order, which patch_tri guarantees: it derives the rim from the loop it
    was given. Returns faces indexing V = vstack([top['V'], bot['V']]) with `offset` added to the base's indices."""
    rt = [int(i) for i in top['rim']]
    rb = [int(i) + int(offset) for i in bot['rim']]
    if len(rt) != len(rb):
        raise ValueError('rims differ in length: %d vs %d' % (len(rt), len(rb)))
    Vt = np.asarray(top['V'], float)
    Vb = np.asarray(bot['V'], float)
    a2 = 0.0
    for k in range(len(rt)):
        j = (k + 1) % len(rt)
        a2 += Vt[rt[k], 0] * Vt[rt[j], 1] - Vt[rt[j], 0] * Vt[rt[k], 1]
    F = []
    for k in range(len(rt)):
        j = (k + 1) % len(rt)
        a, b = rt[k], rt[j]
        c, d = rb[j], rb[k]
        pa, pb = Vt[a], Vt[b]
        pc = Vb[rb[j] - int(offset)]
        out = np.array([pb[1] - pa[1], -(pb[0] - pa[0]), 0.0])
        if a2 < 0.0:
            out = -out
        n = np.cross(pb - pa, pc - pa)
        if float(np.dot(n, out)) > 0.0:
            F.append((a, b, c)); F.append((a, c, d))
        else:
            F.append((a, c, b)); F.append((a, d, c))
    return F


def seam_gap(rimA, rimB):
    """How far apart two boundary curves are, both directions: mean and max of the point-to-polyline distance. This is the
    measurement a seam audit needs, and it is a measurement that can fail - a seam that is 10 mm apart reports 10 mm."""
    def _to_seg(P, Q):
        d = np.full(len(P), np.inf)
        for k in range(len(Q)):
            a = Q[k]; b = Q[(k + 1) % len(Q)]
            ab = b - a
            L2 = float(ab @ ab)
            for i, p in enumerate(P):
                t = 0.0 if L2 <= 0 else max(0.0, min(1.0, float((p - a) @ ab) / L2))
                d[i] = min(d[i], float(np.linalg.norm(p - (a + t * ab))))
        return d
    dAB = _to_seg(np.asarray(rimA, float), np.asarray(rimB, float))
    dBA = _to_seg(np.asarray(rimB, float), np.asarray(rimA, float))
    return dict(max=max(float(dAB.max()), float(dBA.max())), mean=float(0.5 * (dAB.mean() + dBA.mean())),
                a_to_b_max=float(dAB.max()), b_to_a_max=float(dBA.max()), n=len(rimA), n_other=len(rimB))


def weld_and_check(parts, tol=1e-6):
    """Assemble open patches into one body by welding coincident vertices, and return the body with bool1's topology. A seam
    that does not coincide leaves boundary edges, so the weld is where a bad seam shows up as a count."""
    V = np.vstack([np.asarray(p['V'], float) for p in parts])
    F = []
    off = 0
    for p in parts:
        F.append(np.asarray(p['F'], int) + off)
        off += len(p['V'])
    F = np.vstack(F)
    key = np.round(V / tol).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    V2 = V[first]
    F2 = inv[F]
    F2 = F2[(F2[:, 0] != F2[:, 1]) & (F2[:, 1] != F2[:, 2]) & (F2[:, 0] != F2[:, 2])]
    return V2, F2, len(V) - len(V2)


def loop_self_crossings(uv):
    """Count the pairs of non-adjacent loop edges that cross, and return the first crossing point. A loop that crosses itself
    does not define an inside, so no body built from it can be a body of the trimmed surface - but a mask-only body still has a
    volume, which is why the count is worth a number rather than a verdict."""
    P = np.asarray(uv, float)
    n = len(P)
    hits = []

    def _cr(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    for i in range(n):
        p1, p2 = P[i], P[(i + 1) % n]
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            p3, p4 = P[j], P[(j + 1) % n]
            d1 = _cr(p1, p2, p3); d2 = _cr(p1, p2, p4); d3 = _cr(p3, p4, p1); d4 = _cr(p3, p4, p2)
            if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and d1 != 0 and d2 != 0 and d3 != 0 and d4 != 0:
                hits.append(((p1 + p2 + p3 + p4) / 4.0, (i, j)))
    return dict(count=len(hits), first=(hits[0][0] if hits else None), pairs=[h[1] for h in hits])


def _pt_seg(P, A, B):
    AB = B - A
    L2 = float(AB @ AB)
    if L2 <= 0:
        return float(np.linalg.norm(P - A))
    t = float(np.clip((P - A) @ AB / L2, 0.0, 1.0))
    return float(np.linalg.norm(P - (A + t * AB)))


def closure_audit(TP, mesh, tol=None):
    """How far the TRIMMED boundary sits from the body's own wall. The cell size is the scale that matters: a body that honours
    the trim is within about a cell, a body that ignored the trim is tens of cells away."""
    B = TP.boundary_xyz()
    W = mesh['wall']
    if len(W) == 0:
        return dict(max_dist=float('inf'), mean_dist=float('inf'), boundary_len=0.0, n=0, frac_over=1.0)
    dists = []
    for k in range(len(B)):
        p = B[k]; q = B[(k + 1) % len(B)]
        mid = 0.5 * (p + q)
        dists.append(min(_pt_seg(mid, A, C) for A, C in W))
    dists = np.array(dists)
    total = float(np.sum(np.linalg.norm(np.roll(B, -1, axis=0) - B, axis=1)))
    return dict(max_dist=float(dists.max()), mean_dist=float(dists.mean()), boundary_len=total, n=len(B),
                frac_over=float((dists > (tol if tol else 1e9)).mean()))


def _pt_in_tri(p, a, b, c):
    d1 = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    d2 = (c[0] - b[0]) * (p[1] - b[1]) - (c[1] - b[1]) * (p[0] - b[0])
    d3 = (a[0] - c[0]) * (p[1] - c[1]) - (a[1] - c[1]) * (p[0] - c[0])
    return (d1 >= 0 and d2 >= 0 and d3 >= 0) or (d1 <= 0 and d2 <= 0 and d3 <= 0)


def earclip(P):
    """Triangulate a simple closed polygon by ear clipping. P is a cycle without a duplicated end. Returns index triples."""
    P = np.asarray(P, float)
    n = len(P)
    idx = list(range(n))
    s = 0.0
    for i in range(n):
        j = (i + 1) % n
        s += P[i, 0] * P[j, 1] - P[j, 0] * P[i, 1]
    if s < 0:
        idx.reverse()
    tris = []
    guard = 0
    while len(idx) > 3 and guard < 5000:
        guard += 1
        cut = False
        for k in range(len(idx)):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = P[i0], P[i1], P[i2]
            cr = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if cr <= 1e-14:
                continue
            bad = False
            for j in idx:
                if j in (i0, i1, i2):
                    continue
                if _pt_in_tri(P[j], a, b, c):
                    bad = True; break
            if bad:
                continue
            tris.append((i0, i1, i2)); idx.pop(k); cut = True; break
        if not cut:
            break
    if len(idx) == 3:
        tris.append((idx[0], idx[1], idx[2]))
    return tris


def cap_mesh_exact(S, uv_loop, z0):
    """The same body as cap_mesh, but with the TRIMMED BOUNDARY ITSELF as mesh edges: the cap is an ear-clipped triangulation
    of the loop, the wall drops every loop edge to z0, the base is the same triangulation at z0. No staircase, so the trimmed
    boundary is in the body exactly and a boolean has a real boundary to work with."""
    uv = np.asarray(uv_loop, float)
    keep = [0]
    for i in range(1, len(uv)):
        if float(np.linalg.norm(uv[i] - uv[keep[-1]])) > 1e-6:
            keep.append(i)
    while len(keep) > 3 and float(np.linalg.norm(uv[keep[-1]] - uv[keep[0]])) <= 1e-6:
        keep.pop()
    uv = uv[keep]
    # drop points that lie on the line between their neighbours: an ear cut on a nearly-straight run makes slivers, and a sliver
    # welds into a zero-area triangle that bool1 reports as debris and refuses the operand for
    changed = True
    guard = 0
    while changed and guard < 50:
        guard += 1
        changed = False
        out = []
        n_ = len(uv)
        for i in range(n_):
            a, b, c = uv[(i - 1) % n_], uv[i], uv[(i + 1) % n_]
            ab = c - a
            L = float(np.hypot(ab[0], ab[1]))
            if L <= 0:
                continue
            d = abs((b[0] - a[0]) * ab[1] - (b[1] - a[1]) * ab[0]) / L
            if d < 1e-4:
                changed = True
                continue
            out.append(b)
        if len(out) >= 4:
            uv = np.array(out)
    n = len(uv)
    Vt = np.array([S.point(u, v) for u, v in uv])
    V = np.vstack([Vt, np.column_stack([Vt[:, 0], Vt[:, 1], np.full(n, z0)])])
    tris = earclip(uv)
    if len(tris) != n - 2:
        raise ValueError('ear clipping produced %d triangles for a %d-point loop (needs %d): the loop is not simple' % (len(tris), n, n - 2))
    F = [(a, b, c) for a, b, c in tris]
    F += [(a + n, c + n, b + n) for a, b, c in tris]
    wall = []
    for i in range(n):
        j = (i + 1) % n
        F.append((i, i + n, j + n)); F.append((i, j + n, j))
        wall.append((V[i], V[j]))
    F = np.array(F, int)
    if volume_signed(V, F) < 0:
        F = F[:, ::-1]
    return dict(V=V, F=F, wall=np.array(wall), m=60, n_top=n, tris=len(tris))


def _dedup_loop(uv_loop, tol=1e-6, drop_collinear=True):
    uv = np.asarray(uv_loop, float)
    keep = [0]
    for i in range(1, len(uv)):
        if float(np.linalg.norm(uv[i] - uv[keep[-1]])) > tol:
            keep.append(i)
    while len(keep) > 3 and float(np.linalg.norm(uv[keep[-1]] - uv[keep[0]])) <= tol:
        keep.pop()
    uv = uv[keep]
    if not drop_collinear:
        return uv
    changed, guard = True, 0
    while changed and guard < 50:
        guard += 1
        changed = False
        out = []
        n_ = len(uv)
        for i in range(n_):
            a, b, c = uv[(i - 1) % n_], uv[i], uv[(i + 1) % n_]
            ab = c - a
            L = float(np.hypot(ab[0], ab[1]))
            if L <= 0:
                continue
            d = abs((b[0] - a[0]) * ab[1] - (b[1] - a[1]) * ab[0]) / L
            if d < 1e-4:
                changed = True
                continue
            out.append(b)
        if len(out) >= 4:
            uv = np.array(out)
    return uv


def _seed(uv):
    """An interior point every loop vertex can see: the centroid if it works, else the best of a coarse grid. Returns the point
    and the fraction of ring vertices with a clear line to it, so a region that is not star-shaped shows up as a number."""
    n = len(uv)
    cands = [uv.mean(0)]
    lo, hi = uv.min(0), uv.max(0)
    for a in np.linspace(0.15, 0.85, 8):
        for b in np.linspace(0.15, 0.85, 8):
            cands.append(np.array([lo[0] + a * (hi[0] - lo[0]), lo[1] + b * (hi[1] - lo[1])]))
    best, best_v = None, -1.0
    for c in cands:
        if not _inside(uv, c[None, :])[0]:
            continue
        mids = 0.5 * (uv + c[None, :])
        v = float(_inside(uv, mids).mean())
        if v > best_v:
            best, best_v = c, v
            if v >= 1.0:
                break
    if best is None:
        best, best_v = uv.mean(0), 0.0
    return best, best_v


def cap_mesh_lens(S, uv_loop, z0, K=10):
    """The trimmed cap as a genuine LENS: the exact loop ring is the rim, the interior is sampled and stitched to it by
    concentric rings shrinking to one interior point, and the base is the same triangulation dropped to z0.

    Why the boundary alone cannot be meshed: every point of the loop lies ON the cut plane z = z0, so any triangulation whose
    only vertices are loop vertices is a flat disk of zero volume. The cap's volume lives in the INTERIOR, where the surface
    stands above the plane. Here the interior is sampled (K-1 rings), the rim is the loop itself, and the rim vertices are
    shared by the top and the base, which is what makes the body closed with no wall at all.
    """
    uv = _dedup_loop(uv_loop)
    s = 0.0
    for i in range(len(uv)):
        j = (i + 1) % len(uv)
        s += uv[i, 0] * uv[j, 1] - uv[j, 0] * uv[i, 1]
    if s < 0:
        uv = uv[::-1].copy()
    n = len(uv)
    P0, vis = _seed(uv)
    V = []
    top, bot = {}, {}
    for k in range(1, K):
        t = k / float(K)
        top[k], bot[k] = [], []
        for i in range(n):
            p = P0 + t * (uv[i] - P0)
            q = S.point(float(p[0]), float(p[1]))
            top[k].append(len(V)); V.append((float(q[0]), float(q[1]), float(q[2])))
            bot[k].append(len(V)); V.append((float(p[0]), float(p[1]), float(z0)))
    rim = []
    for i in range(n):
        q = S.point(float(uv[i, 0]), float(uv[i, 1]))
        rim.append(len(V)); V.append((float(q[0]), float(q[1]), float(q[2])))
    ap_t = len(V); q0 = S.point(float(P0[0]), float(P0[1])); V.append((float(q0[0]), float(q0[1]), float(q0[2])))
    ap_b = len(V); V.append((float(P0[0]), float(P0[1]), float(z0)))
    F = []
    for i in range(n):
        j = (i + 1) % n
        F.append((ap_t, top[1][i], top[1][j]))
        F.append((ap_b, bot[1][j], bot[1][i]))
    for k in range(1, K - 1):
        for i in range(n):
            j = (i + 1) % n
            a, b = top[k][i], top[k][j]; c, d = top[k + 1][j], top[k + 1][i]
            F.append((a, c, b)); F.append((a, d, c))
            a, b = bot[k][i], bot[k][j]; c, d = bot[k + 1][j], bot[k + 1][i]
            F.append((a, b, c)); F.append((a, c, d))
    for i in range(n):
        j = (i + 1) % n
        F.append((top[K - 1][i], rim[j], top[K - 1][j])); F.append((top[K - 1][i], rim[i], rim[j]))
        F.append((bot[K - 1][i], bot[K - 1][j], rim[j])); F.append((bot[K - 1][i], rim[j], rim[i]))
    V = np.array(V, float); F = np.array(F, int)
    if volume_signed(V, F) < 0:
        F = F[:, ::-1]
    # representative cell size: the longest rim edge and the mean ring spacing, so a tolerance quoted in cells is honest
    rimP = V[rim]
    rim_e = float(np.max(np.linalg.norm(rimP - np.roll(rimP, -1, axis=0), axis=1)))
    dz = float(np.max(np.abs(V[rim][:, 2] - z0)))
    return dict(V=V, F=F, wall=np.array([[rimP[i], rimP[(i + 1) % n]] for i in range(n)]), n_top=n, rim=rim,
                seed=P0, seed_visible=vis, K=K, rim_edge=rim_e, rim_on_plane=dz, m=int(round(120.0 / max(rim_e, 1e-9))))


def _bisect_uv(Vuv, F, passes=1):
    """Conforming edge bisection in the patch's OWN uv: every edge used by two triangles is bisected at its uv midpoint, an
    edge used by one triangle (the rim, or a seam that two patches must share) is never touched, so the rim keeps exactly the
    samples it was given while the interior's longest edge really shortens. The mark is decided once per edge over the whole
    mesh, so the split is conforming by construction: 1-to-4 when all three edges are marked, 1-to-3 for two, 1-to-2 for one.

    This lives here, inside patch_tri, because the bisection has to happen where the parameterisation is known. The same
    algorithm applied to a 3D mesh (refine_bisect) needs the caller to project the new vertices, and a caller that projects
    through the wrong map produces a body that is not the body it claims to be - measured, 2026-12-05.
    """
    V = [np.array(p, float) for p in Vuv]
    F = [tuple(int(x) for x in f) for f in F]
    for _ in range(int(passes)):
        cnt = {}
        for f in F:
            for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
                e = (a, b) if a < b else (b, a)
                cnt[e] = cnt.get(e, 0) + 1
        mark = set(e for e, c in cnt.items() if c == 2)
        if not mark:
            break
        mid = {}
        for e in mark:
            mid[e] = len(V)
            V.append((V[e[0]] + V[e[1]]) / 2.0)
        out = []
        for f in F:
            es = []
            for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
                es.append((a, b) if a < b else (b, a))
            m = [e in mark for e in es]
            k = sum(m)
            if k == 0:
                out.append(f)
            elif k == 3:
                a, b, c = f
                m0, m1, m2 = mid[es[0]], mid[es[1]], mid[es[2]]
                out += [(a, m0, m2), (m0, b, m1), (m2, m1, c), (m0, m1, m2)]
            elif k == 1:
                i = m.index(True)
                a, b, c = f[i], f[(i + 1) % 3], f[(i + 2) % 3]
                mp = mid[es[i]]
                out += [(a, mp, c), (mp, b, c)]
            else:
                r = [i for i in range(3) if m[i] and m[(i + 1) % 3]][0]
                a, b, c = f[r], f[(r + 1) % 3], f[(r + 2) % 3]
                m0, m1 = mid[es[r]], mid[es[(r + 1) % 3]]
                out += [(a, m0, m1), (m0, b, m1), (a, m1, c)]
        F = out
    return V, F


def refine_bisect(V, F, passes=1):
    """Conforming interior edge bisection: every edge used by TWO faces is bisected, an edge used by one face is never
    touched. That keeps a rim or a seam at exactly the samples it was given (which is what two patches that must share a
    curve need) while the longest edge inside the patch really shortens, so a curved surface converges second order.

    patch_tri's 1-to-3 centroid split adds a vertex and subdivides NO edge, so its longest edge never shortens and the
    volume error only halves per step (measured 0.52). This one measured 0.19-0.22 per step on the same body.

    The decision is made once per edge over the whole mesh, so every face sharing a marked edge splits it identically and
    the mesh stays conforming. New vertices are plain edge midpoints; the CALLER puts them on the surface (see
    scenes/trimbool1_bodies.py, which projects every vertex back onto the height field), because only the caller knows
    which surface and which height each patch is on.
    """
    V = [np.array(v, float) for v in V]
    F = [tuple(int(x) for x in f) for f in F]
    for _ in range(int(passes)):
        cnt = {}
        for f in F:
            for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
                e = (a, b) if a < b else (b, a)
                cnt[e] = cnt.get(e, 0) + 1
        mark = set(e for e, c in cnt.items() if c == 2)
        if not mark:
            break
        mid = {}
        for e in mark:
            mid[e] = len(V)
            V.append((V[e[0]] + V[e[1]]) / 2.0)
        out = []
        for f in F:
            es = []
            for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
                es.append((a, b) if a < b else (b, a))
            m = [e in mark for e in es]
            k = sum(m)
            if k == 0:
                out.append(f)
            elif k == 3:
                a, b, c = f
                m0, m1, m2 = mid[es[0]], mid[es[1]], mid[es[2]]
                out += [(a, m0, m2), (m0, b, m1), (m2, m1, c), (m0, m1, m2)]
            elif k == 1:
                i = m.index(True)
                a, b, c = f[i], f[(i + 1) % 3], f[(i + 2) % 3]
                mp = mid[es[i]]
                out += [(a, mp, c), (mp, b, c)]
            else:
                r = [i for i in range(3) if m[i] and m[(i + 1) % 3]][0]
                a, b, c = f[r], f[(r + 1) % 3], f[(r + 2) % 3]
                m0, m1 = mid[es[r]], mid[es[(r + 1) % 3]]
                out += [(a, m0, m1), (m0, b, m1), (a, m1, c)]
        F = out
    return np.array(V, float), np.array(F, dtype=int)


def split_loop(S, uv_loop, resid, axis=0, value=None, tol=1e-12, maxit=200, label=''):
    """Split a closed uv loop by a STRAIGHT line in parameter space (u = value, or v = value when axis=1), and solve each
    crossing ON THE SURFACE instead of interpolating it in parameter space.

    WHY THIS EXISTS (2026-12-05, four-patch shell, 8 corner boundary edges). The crossing of a closed loop with the line
    u = value was computed by linear interpolation along the loop's CHORD in uv. A chord is a straight line in parameter
    space and the trimmed boundary is not: at u = value the interpolated point sits at the surface height of the chord, not
    at the surface height of the boundary. Measured on the c = 10 cap: the two crossings came out at z - 10 = +0.00778 and
    +0.02159 mm, which is 4 orders of magnitude above the 1e-6 weld tolerance, so the cap patch's seam endpoints and the
    base patch's seam endpoints (which are at z = 10 exactly) could not weld, and the shell reported 8 boundary edges at
    every refinement level. The endpoints were never the cap plane disagreeing with the loop - the loop's own samples are
    on the plane to 9.255e-13. They were an interpolant of the loop being read as a sample of the loop.

    HOW: `resid(uv) -> float` is the scalar whose zero IS the trimmed boundary - for a cap at z0 that is
    S.point(u, v)[2] - z0. With u pinned to `value`, the boundary crosses the line at the root of resid as a function of
    the free coordinate, so each crossing is a 1-D root find bracketed around the chord, bisected to `tol`, and the routine
    RAISES if a bracket or the tolerance is not reached. It never returns a plausible point instead of a converged one.

    THE RULE, generalised beyond this function: any polyline whose vertices are claimed to lie on a curve must have its
    vertices projected onto that curve, endpoints included, because endpoints are the ones a clip never re-samples; and a
    routine that projects must say WHICH curve it projected onto and WITH WHAT RESIDUAL, so a caller can tell a projection
    that converged from one that landed somewhere plausible. This returns `label`, `resid` per crossing, `tol` and
    `loop_resid` (the residual at the loop's own samples, the evidence that the loop itself is on the boundary) for exactly
    that reason. See docs/AUTHORING.md, "A projection says which curve and what residual".
    """
    P = np.asarray(uv_loop, float)
    if len(P) > 1 and np.allclose(P[0], P[-1]):
        P = P[:-1]
    if len(P) < 4:
        raise ValueError('split_loop: a loop needs at least 4 samples, got %d' % len(P))
    s_ = 0.0
    for i in range(len(P)):
        j = (i + 1) % len(P)
        s_ += P[i, 0] * P[j, 1] - P[j, 0] * P[i, 1]
    if s_ < 0:
        P = P[::-1].copy()
    axis = int(axis)
    free = 1 - axis
    if value is None:
        value = 0.5 * (P[:, axis].min() + P[:, axis].max())
    value = float(value)
    loop_resid = float(max(abs(resid(p)) for p in P))

    def pt(w):
        q = np.empty(2)
        q[axis] = value
        q[free] = w
        return q

    found = []
    n = len(P)
    for i in range(n):
        a, b = P[i], P[(i + 1) % n]
        fa, fb = a[axis] - value, b[axis] - value
        if fa * fb >= 0.0:
            continue
        lo, hi = (a[free], b[free]) if a[free] < b[free] else (b[free], a[free])
        flo, fhi = resid(pt(lo)), resid(pt(hi))
        span = (hi - lo) if hi > lo else 1e-6
        for _ in range(60):
            if flo * fhi < 0.0:
                break
            lo2, hi2 = lo - span, hi + span
            flo2, fhi2 = resid(pt(lo2)), resid(pt(hi2))
            if flo2 * flo < 0.0:
                hi, fhi = lo, flo
                lo, flo = lo2, flo2
            elif fhi2 * fhi < 0.0:
                lo, flo = hi, fhi
                hi, fhi = hi2, fhi2
            else:
                lo, hi, flo, fhi = lo2, hi2, flo2, fhi2
            span *= 1.5
        else:
            raise ValueError('split_loop: no bracket for a crossing of %s = %.12f on edge %d (label %r) - the seam is '
                             'tangent to the boundary there, or the loop is not on the level set of resid'
                             % ('uv'[axis], value, i, label))
        # THE TOLERANCE IS ON THE RESIDUAL, NOT ON THE BRACKET WIDTH. A bracket 1e-12 wide leaves a residual of
        # slope x 1e-12 - measured 6.2e-11 at a slope of about 60 on the cap - so gating on the width would pass a point
        # that is nowhere near the surface and then report it as converged. Bisect until the residual itself is inside tol,
        # stop early only when the bracket has collapsed to float spacing, and let the check below refuse the rest.
        w, it = lo, 0
        for it in range(1, maxit + 1):
            mid = 0.5 * (lo + hi)
            fm = resid(pt(mid))
            w = mid
            if fm == 0.0 or abs(fm) <= tol:
                break
            if abs(hi - lo) <= 4.0 * np.finfo(float).eps * max(1.0, abs(mid)):
                break
            # the sign test compares fm against flo, not against zero: the bracket works whichever way round the two
            # ends' signs are, so no swap is needed and none can desynchronise a value from its coordinate.
            if (fm < 0.0) == (flo < 0.0):
                lo, flo = mid, fm
            else:
                hi, fhi = mid, fm
        r = float(resid(pt(w)))
        if abs(r) > tol:
            raise ValueError('split_loop: crossing on edge %d converged to residual %.3e > tol %.1e after %d iterations '
                             '(label %r)' % (i, r, tol, it, label))
        found.append((i, pt(w), r, it))
    if len(found) != 2:
        raise ValueError('split_loop: a straight seam must cross a closed loop exactly twice, got %d crossings of '
                         '%s = %.12f (label %r)' % (len(found), 'uv'[axis], value, label))
    found.sort(key=lambda t: t[0])
    (i1, q1, r1, it1), (i2, q2, r2, it2) = found
    A = [q1] + [P[j] for j in range(i1 + 1, i2 + 1)] + [q2]
    B = [q2] + [P[j % n] for j in range(i2 + 1, i1 + 1 + n)] + [q1]
    return dict(A=np.array(A, float), B=np.array(B, float), crossings=np.array([q1, q2], float),
                resid=np.array([r1, r2], float), loop_resid=loop_resid, axis=axis, value=value, tol=float(tol),
                iterations=(it1, it2), label=label)
