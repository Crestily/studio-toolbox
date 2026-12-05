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
