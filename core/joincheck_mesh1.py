"""joincheck1 for two exported CLOSED MESHES (no fields): crossing flips, psi and nu, three-way verdict.
Stations are A's own surface, refined by midpoint subdivision of the triangles near B (levels = edge length 1, 1/2, 1/4 of the start).
phi_B = signed distance to B's mesh (nearest of K candidate triangles by centroid, exact point-triangle distance; sign from that face's
outward normal, outward checked by signed volume). FLIP = an edge of A's refined mesh whose two ends have phi_B of opposite sign.
nu/psi (medians AND nu percentiles: a median of a bimodal nu is meaningless) from A's face normal at the edge and B's face normal at the nearest triangle. Same verdict rules as core/joincheck1.classify.
Limits (not hidden): sign at points nearest a B edge/vertex uses one face's normal and can be wrong within ~1 tile of a B crease;
min|d| is exact to the mesh, not to the body it approximates."""
import numpy as np
from scipy.spatial import cKDTree


def _orient(V, F):
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    if np.einsum('ij,ij->i', a, np.cross(b, c)).sum() < 0:
        F = F[:, ::-1]
    return F


class MeshField:
    def __init__(self, V, F, K=12):
        self.V = V; self.F = _orient(V, F)
        a, b, c = V[self.F[:, 0]], V[self.F[:, 1]], V[self.F[:, 2]]
        self.a, self.b, self.c = a, b, c
        n = np.cross(b - a, c - a); self.n = n / np.maximum(np.linalg.norm(n, axis=1), 1e-30)[:, None]
        self.tree = cKDTree((a + b + c) / 3); self.K = K
        self.rad = max(np.linalg.norm(a - b, axis=1).max(), np.linalg.norm(b - c, axis=1).max(), np.linalg.norm(a - c, axis=1).max())

    def query(self, P):
        _, idx = self.tree.query(P, k=self.K)
        best = np.full(len(P), np.inf); bi = np.zeros(len(P), int)
        for j in range(self.K):
            t = idx[:, j]
            d = _pt_tri(P, self.a[t], self.b[t], self.c[t])
            m = d < best; best = np.where(m, d, best); bi = np.where(m, t, bi)
        s = np.einsum('ij,ij->i', P - self.a[bi], self.n[bi])
        return np.where(s < 0, -best, best), bi

    def phi(self, P):
        return self.query(P)[0]


def _pt_tri(P, a, b, c):
    ab, ac, ap = b - a, c - a, P - a
    d1, d2 = (ab * ap).sum(1), (ac * ap).sum(1)
    bp = P - b; d3, d4 = (ab * bp).sum(1), (ac * bp).sum(1)
    cp = P - c; d5, d6 = (ab * cp).sum(1), (ac * cp).sum(1)
    out = np.zeros_like(P)
    vc = d1 * d4 - d3 * d2; vb = d5 * d2 - d1 * d6; va = d3 * d6 - d5 * d4
    with np.errstate(all='ignore'):
        denom = 1.0 / (va + vb + vc)
        v = vb * denom; w = vc * denom
        q = a + ab * v[:, None] + ac * w[:, None]
        # edge/vertex regions
        def seg(p0, p1):
            e = p1 - p0; t = np.clip(((P - p0) * e).sum(1) / np.maximum((e * e).sum(1), 1e-30), 0, 1)
            return p0 + e * t[:, None]
        inside = (va >= 0) & (vb >= 0) & (vc >= 0)
        q1, q2, q3 = seg(a, b), seg(b, c), seg(a, c)
        d = [np.linalg.norm(P - x, axis=1) for x in (q1, q2, q3)]
        dm = np.minimum(np.minimum(d[0], d[1]), d[2])
        din = np.linalg.norm(P - q, axis=1)
    return np.where(inside, din, dm)


def refine(V, F, keep, levels):
    """returns per level (points, edges) for the triangles in `keep`, subdividing 1->4"""
    tri = np.stack([V[F[keep, 0]], V[F[keep, 1]], V[F[keep, 2]]], 1)   # (m,3,3)
    out = []
    for lv in range(levels):
        if lv:
            a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
            ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
            tri = np.concatenate([np.stack(t, 1) for t in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))])
        pts = tri.reshape(-1, 3); key = np.round(pts / 1e-7).astype(np.int64)
        uq, inv = np.unique(key, axis=0, return_inverse=True)
        P = np.zeros((len(uq), 3)); P[inv.ravel()] = pts
        ids = inv.ravel().reshape(-1, 3)
        E = np.sort(np.concatenate([ids[:, [0, 1]], ids[:, [1, 2]], ids[:, [0, 2]]]), axis=1)
        E = np.unique(E, axis=0)
        out.append((P, E, tri))
    return out


def mesh_join_report(VA, FA, VB, FB, levels=3, near=0.03):
    B = MeshField(VB, FB); A = MeshField(VA, FA)
    cen = (A.a + A.b + A.c) / 3
    dB = cKDTree(np.vstack([B.a, B.b, B.c])).query(cen)[0]
    keep = np.where(dB < near + A.rad)[0]
    if len(keep) == 0:   # nothing of A within `near` of B: exact distance from the A vertex nearest B, flips 0 on every level
        j = int(np.argmin(dB)); P = np.vstack([A.a[j], A.b[j], A.c[j]])
        m = 1000 * float(np.abs(B.phi(P)).min())
        return [dict(h=None, valid=0, mind=m, flips=0, psi=None, nu=None, where=cen[j].round(4).tolist()) for _ in range(levels)]
    lv = refine(A.V, A.F, keep, levels)
    # A face normal per refined point: use A's own nearest-face normal
    rows = []
    for L, (P, E, tri) in enumerate(lv):
        d, bi = B.query(P)
        flip = (np.sign(d[E[:, 0]]) != np.sign(d[E[:, 1]])) & (np.abs(d[E[:, 0]]) < 1e8)
        fe = E[flip]
        psi = nu = pc = f120 = f60 = None
        if len(fe):
            mid = (P[fe[:, 0]] + P[fe[:, 1]]) / 2
            _, ai = A.query(mid); _, bj = B.query(mid)
            c = np.clip((A.n[ai] * B.n[bj]).sum(1), -1, 1)
            psi = float(np.degrees(np.median(np.arccos(np.abs(c))))); nu = float(np.degrees(np.median(np.arccos(c))))
            nu_all = np.degrees(np.arccos(c)); pc = np.percentile(nu_all, [5, 25, 50, 75, 95]).round(1).tolist(); f120 = round(float((nu_all > 120).mean()), 3); f60 = round(float((nu_all < 60).mean()), 3)
        h = float(np.median(np.linalg.norm(P[E[:, 0]] - P[E[:, 1]], axis=1)))
        rows.append(dict(h=h, valid=len(P), mind=1000 * float(np.abs(d).min()), flips=int(flip.sum()), psi=psi, nu=nu, nu_pctl=pc, frac_nu_gt120=f120, frac_nu_lt60=f60,
                         where=(None if not len(fe) else ((P[fe[:, 0]] + P[fe[:, 1]]) / 2).mean(0).round(4).tolist())))
    return rows


def rows_table(rows, name=''):
    """Render one refinement table, with two rules built in because both were learned the hard way.

    A REFINEMENT TABLE WHOSE LEVELS ARE IDENTICAL PRINTS ONCE WITH A NOTE. Identical rows read as convergence and are usually a
    signal that nothing refined: the zero-candidate path below returns one number copied `levels` times, so three rows of the same
    value looked like three levels of agreement over one measurement.

    EVERY min|d| IS LABELLED MEASURED OR BOUND. MEASURED: candidate triangles were found, so it is a surface distance sampled at
    that level (and it moves with refinement). BOUND: no candidate triangles were found in the band, so it is the exact
    A-vertex-nearest-B distance taken over the WHOLE body - an upper bound by vertex sampling, not a surface distance, and not
    improved by refining. The label is not a hedge; it says which quantity the number is.
    """
    out = []
    head = ('%-14s %s' % (name, rows[0].get('verdict') or '')) if name else (rows[0].get('verdict') or '')
    out.append(head)
    same = all(r['mind'] == rows[0]['mind'] and r['flips'] == rows[0]['flips'] for r in rows)
    if same and len(rows) > 1:
        r = rows[0]
        lab = ('BOUND (no candidate triangles in the band: exact A-vertex-nearest-B over the whole body)' if not r['valid']
               else 'MEASURED (a surface distance at the finest level)')
        out.append('   identical at all %d levels - ONE number, not %d refinements' % (len(rows), len(rows)))
        out.append('   min|d| %.3f mm %s  flips %d' % (r['mind'], lab, r['flips']))
        if r.get('where'):
            out.append('   at %s' % (r['where'],))
        return out
    for i, r in enumerate(rows, 1):
        lab = 'MEASURED' if r['valid'] else 'BOUND'
        line = '   L%d edge %5.2f mm %6d pts  min|d| %8.3f mm %-8s flips %4d' % (i, 1000 * (r['h'] or 0), r['valid'], r['mind'], lab, r['flips'])
        if r['psi'] is not None:
            line += '  psi %5.1f  nu %5.1f' % (r['psi'], r['nu'])
        out.append(line)
        if r.get('nu_pctl'):
            out.append('      nu pctl 5/25/50/75/95 %s  frac>120 %s  frac<60 %s  at %s'
                       % (r['nu_pctl'], r['frac_nu_gt120'], r['frac_nu_lt60'], r.get('where')))
    return out
