"""adapt1: per-field resolution for fused solids, crack-free by construction.

Problem: one global cell size h means a thin member dies unless h is below about half its thickness, and every thick part pays for it.
Method (vertex clustering on a size field, one mesh, one topology):
  1. extract the fused surface once at the finest declared size h0 = min(hs) (core12 surface nets, band-sparse),
  2. size field at a vertex  s(x) = min_i ( hs[i] + grade * max(f_i(x), 0) )   (each field's size spreads out with gradient `grade`),
  3. vertices are clustered on a per-level grid whose cell is s(x); a cluster becomes ONE vertex (mean, pulled back onto the fused
     surface by Newton steps); triangles are remapped through the vertex map.
A remap of a closed mesh cannot open a crack: every triangle keeps sharing vertices with its neighbours. Different-size clusters meet in
transition triangles (grade controls their shape). Risks that remain and are measured: fold-overs (normal flips), non-manifold pinches.
Cost: extraction still evaluates fields at the fine h in the surface band. Output vertices follow the size field. Not a speedup of the extraction itself."""
import numpy as np


def fused_value(fields, ks, P):
    run = fields[0](P)
    for f, k in zip(fields[1:], ks[1:]):
        b = f(P)
        if k <= 0: run = np.minimum(run, b)
        else:
            t = np.clip(0.5 + 0.5 * (b - run) / k, 0, 1); run = b + (run - b) * t - k * t * (1 - t)
    return run


def _project(fields, ks, P, iters=2, e=None):
    P = P.copy()
    for _ in range(iters):
        d = fused_value(fields, ks, P)
        g = np.stack([(fused_value(fields, ks, P + e * np.eye(3)[a]) - fused_value(fields, ks, P - e * np.eye(3)[a])) / (2 * e) for a in range(3)], 1)
        P -= (d / np.maximum((g * g).sum(1), 1e-12))[:, None] * g
    return P


def fuse_adaptive(fields, hs, k=0.01, grade=0.6, coarse=4, ratio=1.3, project=True, fuse_fn=None, weld_cell=0.15, max_rounds=60):
    """hs: one target cell size per field. Returns (V, F, info). info: counts, level histogram, fold-overs, manifold report."""
    if fuse_fn is None:
        import core41; fuse_fn = core41.fuse
    ks = list(k) if isinstance(k, (list, tuple)) else [k] * len(fields)
    h0 = float(min(hs))
    V0, F0 = fuse_fn(fields, k=k, h=h0, coarse=coarse)
    if weld_cell:   # surface nets leaves pinches: weld at a fraction of the finest cell (0.15 cleans donkey-scale output), keep only if it stays closed+manifold
        import bool1 as B
        c0 = B.check((V0, F0)); Vw, Fw = B.weld((V0, F0), weld_cell * h0); cw = B.check((Vw, Fw))
        if cw['closed'] and cw['manifold'] and abs(cw['volume'] - c0['volume']) <= 2e-3 * abs(c0['volume']): V0, F0 = _compact_mesh(Vw, Fw)
    s = np.min([hs[i] + grade * np.maximum(fields[i](V0), 0) for i in range(len(fields))], 0)
    lev = np.floor(np.log(np.maximum(s / h0, 1.0)) / np.log(ratio) + 0.5).astype(np.int64)
    lev[ratio ** lev < 1.5] = 0                                  # below 1.5 cells: leave the vertex alone
    cell = h0 * ratio ** lev.astype(float)
    idx = np.floor(V0 / cell[:, None]).astype(np.int64)
    nV0 = len(V0); forced = lev == 0; rounds = 0
    p0 = V0[F0]; n0 = np.cross(p0[:, 1] - p0[:, 0], p0[:, 2] - p0[:, 0])
    while True:
        keys = np.concatenate([np.where(forced, -1, lev)[:, None], np.where(forced[:, None], np.stack([np.arange(nV0), 0 * np.arange(nV0), 0 * np.arange(nV0)], 1), idx)], 1)
        _, inv, cnt = np.unique(keys, axis=0, return_inverse=True, return_counts=True)
        inv = inv.reshape(-1); nC = len(cnt)
        Vc = np.stack([np.bincount(inv, V0[:, a], nC) for a in range(3)], 1) / cnt[:, None]
        if project:
            m = cnt > 1
            if m.any(): Vc[m] = _project(fields, ks, Vc[m], e=0.1 * h0)
        Fm = inv[F0]
        keep = (Fm[:, 0] != Fm[:, 1]) & (Fm[:, 1] != Fm[:, 2]) & (Fm[:, 2] != Fm[:, 0])
        Fk = Fm[keep]; src = np.nonzero(keep)[0]
        p1 = Vc[Fk]; n1 = np.cross(p1[:, 1] - p1[:, 0], p1[:, 2] - p1[:, 0])
        bad_f = (n0[src] * n1).sum(1) < 0                                       # fold-over
        srt = np.sort(Fk, axis=1)
        _, ui2, uc2 = np.unique(srt, axis=0, return_inverse=True, return_counts=True); ui2 = ui2.reshape(-1)
        bad_f |= uc2[ui2] > 1                                                   # duplicate (collapsed sheet)
        d = Fk[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2); dk = d[:, 0] * nC + d[:, 1]
        _, di, dc = np.unique(dk, return_inverse=True, return_counts=True); di = di.reshape(-1)
        e = np.sort(d, axis=1); ek = e[:, 0] * nC + e[:, 1]
        _, ei, ec = np.unique(ek, return_inverse=True, return_counts=True); ei = ei.reshape(-1)
        bad_e = (dc[di] > 1) | (ec[ei] != 2)
        bad_f |= bad_e.reshape(-1, 3).any(1)
        if not bad_f.any() or rounds >= max_rounds: break
        badc = np.unique(Fk[bad_f]); badc = np.unique(np.concatenate([badc, Fk[bad_f].ravel()]))
        # also ungroup the 1-ring clusters of the bad triangles' original vertices
        orig = np.unique(F0[src[bad_f]]); badset = np.zeros(nC, bool); badset[badc] = True; badset[inv[orig]] = True
        forced |= badset[inv]; rounds += 1
    F = Fk
    fold = int(((n0[src] * n1).sum(1) < 0).sum())
    info = dict(h0=h0, extracted_verts=len(V0), extracted_tris=len(F0), verts=nC, tris=len(F), levels=np.bincount(lev).tolist(), foldovers=fold, rounds=rounds)
    return Vc, F, info


# ----------------------------------------------------------------------------- sliver reduction on curved meshes
def _aspect(V, F):
    p = V[F]
    e = np.stack([np.linalg.norm(p[:, 1] - p[:, 0], axis=1), np.linalg.norm(p[:, 2] - p[:, 1], axis=1), np.linalg.norm(p[:, 0] - p[:, 2], axis=1)], 1)
    ar = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) / 2
    return e.max(1) ** 2 * np.sqrt(3) / (4 * np.maximum(ar, 1e-300))


def _nrm(V, F):
    p = V[F]; c = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]); return c / np.maximum(np.linalg.norm(c, axis=1), 1e-300)[:, None]


def flip_curved(V, F, max_dev=0.35, rounds=6):
    """Edge flips on a curved closed mesh, accepted only when the worse of the two aspect ratios improves, both new normals stay within
    max_dev (radians) of both old normals, the quad is convex in its mean-normal plane, and the new edge does not already exist."""
    F = F.copy(); n = _nrm(V, F); cd = np.cos(max_dev); total = 0
    for _ in range(rounds):
        edges = {}
        for f in range(len(F)):
            for i in range(3): edges[(int(F[f, i]), int(F[f, (i + 1) % 3]))] = f
        flips = 0; touched = set()
        asp = _aspect(V, F)
        order = np.argsort(-asp)
        for f in order:
            f = int(f)
            if f in touched or asp[f] < 3.0: continue
            best = None
            for i in range(3):
                a, b = int(F[f, i]), int(F[f, (i + 1) % 3]); c = int(F[f, (i + 2) % 3])
                g = edges.get((b, a))
                if g is None or g in touched: continue
                d = [int(x) for x in F[g] if x != a and x != b][0]
                if (c, d) in edges or (d, c) in edges: continue
                t1 = np.array([[c, a, d]]); t2 = np.array([[d, b, c]])
                n1 = _nrm(V, t1)[0]; n2 = _nrm(V, t2)[0]
                if n1 @ n[f] < cd or n1 @ n[g] < cd or n2 @ n[f] < cd or n2 @ n[g] < cd or n1 @ n2 < cd: continue
                nm = n[f] + n[g]; nm /= np.linalg.norm(nm)
                # convexity: c and d on opposite sides of ab already; a and b must be on opposite sides of cd
                sa = np.cross(V[d] - V[c], V[a] - V[c]) @ nm; sb = np.cross(V[d] - V[c], V[b] - V[c]) @ nm
                if sa * sb >= 0: continue
                old = max(asp[f], asp[g]); new = max(_aspect(V, t1)[0], _aspect(V, t2)[0])
                if new < old * 0.9 and (best is None or new < best[0]): best = (new, a, b, c, d, g, t1[0], t2[0])
            if best is None: continue
            _, a, b, c, d, g, t1, t2 = best
            for t in (f, g):
                for i in range(3): edges.pop((int(F[t, i]), int(F[t, (i + 1) % 3])), None)
            F[f] = t1; F[g] = t2
            for t in (f, g):
                for i in range(3): edges[(int(F[t, i]), int(F[t, (i + 1) % 3]))] = t
            touched.update((f, g)); flips += 1
        n = _nrm(V, F); total += flips
        if not flips: break
    return F, total


def relax_surface(V, F, fields, ks, iters=4, step=0.6, e=1e-3):
    """Tangential smoothing: each vertex moves towards the centroid of its neighbours (tangent part only), is pulled back onto the fused
    surface, and the move is reverted for any vertex whose incident triangles get worse or fold. Vertex count and connectivity unchanged."""
    V = V.copy(); nV = len(V)
    for _ in range(iters):
        nb = np.zeros((nV, 3)); cn = np.zeros(nV)
        for a, b in ((0, 1), (1, 2), (2, 0)):
            np.add.at(nb, F[:, a], V[F[:, b]]); np.add.at(cn, F[:, a], 1); np.add.at(nb, F[:, b], V[F[:, a]]); np.add.at(cn, F[:, b], 1)
        cen = nb / np.maximum(cn, 1)[:, None]
        n = _nrm(V, F); vn = np.zeros((nV, 3))
        for k in range(3): np.add.at(vn, F[:, k], n)
        vn /= np.maximum(np.linalg.norm(vn, axis=1), 1e-12)[:, None]
        mv = cen - V; mv -= (mv * vn).sum(1)[:, None] * vn
        Vn = V + step * mv
        Vn = _project(fields, ks, Vn, iters=2, e=e)
        # per-vertex acceptance: worst incident aspect must not grow, no normal flip
        oa = _aspect(V, F); on = _nrm(V, F)
        Vt = np.where(np.ones((nV, 1), bool), Vn, V)
        na = _aspect(Vt, F); nn = _nrm(Vt, F)
        badt = (na > oa * 1.0 + 1e-9) | ((nn * on).sum(1) < 0.5)
        bv = np.zeros(nV, bool); bv[F[badt].ravel()] = True
        Vacc = np.where(bv[:, None], V, Vn)
        # second check with only accepted moves
        na2 = _aspect(Vacc, F); nn2 = _nrm(Vacc, F)
        bad2 = (na2 > np.maximum(oa, 1.0) * 1.0 + 1e-9) & (na2 > oa) | ((nn2 * on).sum(1) < 0.5)
        bv2 = np.zeros(nV, bool); bv2[F[bad2].ravel()] = True
        V = np.where(bv2[:, None], V, Vacc)
    return V


def _compact_mesh(V, F):
    used = np.unique(F); m = -np.ones(len(V), np.int64); m[used] = np.arange(len(used)); return V[used], m[F]


def reduce_slivers(V, F, fields, k=0.01, rounds=3):
    """flip_curved + relax_surface + fix_degenerate, repeated; the result is kept only if it is still closed, manifold and has the same
    volume within 0.5%. Otherwise the input is returned unchanged (and info['kept']=False)."""
    import bool1 as B
    ks = list(k) if isinstance(k, (list, tuple)) else [k] * len(fields)
    c0 = B.check((V, F)); V1, F1 = V, F
    # step 0: coincident vertices (core12 surface nets leaves hundreds of zero-length edges) are welded; this alone removes most slivers
    Vw, Fw = B.weld((V, F), 1e-7 * B._scale((V, F)))
    cw = B.check((Vw, Fw))
    if cw['closed'] and cw['manifold'] and abs(cw['volume'] - c0['volume']) <= 1e-6 * abs(c0['volume']): V1, F1 = _compact_mesh(Vw, Fw)
    for _ in range(rounds):
        V1, F1 = B.fix_degenerate((V1, F1))
        F1, nf = flip_curved(V1, F1)
        V1 = relax_surface(V1, F1, fields, ks)
    c1 = B.check((V1, F1))
    ok = c1['closed'] and c1['manifold'] and abs(c1['volume'] - c0['volume']) <= 5e-3 * abs(c0['volume'])
    return (V1, F1, dict(kept=True)) if ok else (V, F, dict(kept=False, closed=c1['closed'], manifold=c1['manifold']))
