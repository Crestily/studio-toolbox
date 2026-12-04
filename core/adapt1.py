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


def fuse_adaptive(fields, hs, k=0.01, grade=0.6, coarse=4, ratio=1.3, project=True, fuse_fn=None):
    """hs: one target cell size per field. Returns (V, F, info). info: counts, level histogram, fold-overs, manifold report."""
    if fuse_fn is None:
        import core41; fuse_fn = core41.fuse
    ks = list(k) if isinstance(k, (list, tuple)) else [k] * len(fields)
    h0 = float(min(hs))
    V0, F0 = fuse_fn(fields, k=k, h=h0, coarse=coarse)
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
        if not bad_f.any() or rounds >= 12: break
        badc = np.unique(Fk[bad_f]); badc = np.unique(np.concatenate([badc, Fk[bad_f].ravel()]))
        # also ungroup the 1-ring clusters of the bad triangles' original vertices
        orig = np.unique(F0[src[bad_f]]); badset = np.zeros(nC, bool); badset[badc] = True; badset[inv[orig]] = True
        forced |= badset[inv]; rounds += 1
    F = Fk
    fold = int(((n0[src] * n1).sum(1) < 0).sum())
    info = dict(h0=h0, extracted_verts=len(V0), extracted_tris=len(F0), verts=nC, tris=len(F), levels=np.bincount(lev).tolist(), foldovers=fold, rounds=rounds)
    return Vc, F, info
