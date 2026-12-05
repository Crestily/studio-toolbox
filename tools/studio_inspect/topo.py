"""Geometry analysis on the mesh as shipped: weld, edges, components, genus, volume, sharp edges, region boundaries, sections."""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

def weld(regions, nd=6):
    allV = []; allF = []; rid_of = []; base = 0
    for k, (rid, (V, F)) in enumerate(regions.items()):
        allV.append(np.asarray(V, np.float64)); allF.append(np.asarray(F, np.int64) + base); rid_of += [k] * len(F); base += len(V)
    V = np.vstack(allV); F = np.vstack(allF)
    key = np.round(V, nd) + 0.0
    u, inv = np.unique(key, axis=0, return_inverse=True)
    return u, inv.reshape(-1)[F], np.array(rid_of, np.int64)

def analyze(regions, parts_of=None, sharp_deg=30.0):
    ids = list(regions.keys())
    V, F, rof = weld(regions)
    # drop degenerate (zero index repeat) faces after weld
    good = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2]); F = F[good]; rof = rof[good]
    nt = len(F)
    tri = V[F]; fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); area2 = np.linalg.norm(fn, axis=1)
    fnu = fn / np.maximum(area2[:, None], 1e-300)
    # directed edges
    de = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); tid = np.tile(np.arange(nt), 3)
    a = np.minimum(de[:, 0], de[:, 1]); b = np.maximum(de[:, 0], de[:, 1]); nv = len(V)
    key = a * nv + b; o = np.argsort(key, kind='stable'); ks = key[o]
    first = np.r_[True, ks[1:] != ks[:-1]]; gid = np.cumsum(first) - 1; cnt = np.bincount(gid)
    ea = a[o][first]; eb = b[o][first]
    # per-edge: count, directions
    fwd = (de[:, 0] < de[:, 1])[o]
    nfwd = np.bincount(gid, weights=fwd.astype(float)); nbwd = cnt - nfwd
    boundary = cnt == 1; nonman = cnt > 2
    inconsistent = (cnt == 2) & ((nfwd != 1) | (nbwd != 1))
    # components (vertex-connected over used verts)
    used = np.zeros(nv, bool); used[F.ravel()] = True
    g = coo_matrix((np.ones(nt * 3), (np.r_[F[:, 0], F[:, 1], F[:, 2]], np.r_[F[:, 1], F[:, 2], F[:, 0]])), shape=(nv, nv))
    ncomp_all, lab = connected_components(g, directed=False)
    tcomp = lab[F[:, 0]]; cu, tcomp = np.unique(tcomp, return_inverse=True); nc = len(cu)
    # signed volume, area per comp
    vol6 = np.einsum('ij,ij->i', tri[:, 0], np.cross(tri[:, 1], tri[:, 2])); vol = np.bincount(tcomp, weights=vol6, minlength=nc) / 6.0
    area = np.bincount(tcomp, weights=area2 / 2, minlength=nc)
    ecomp = lab[ea]; ecomp = np.searchsorted(cu, ecomp)
    comps = []
    for c in range(nc):
        m = tcomp == c; vs = np.unique(F[m]); em = ecomp == c
        nE = int(em.sum()); nV = len(vs); nF = int(m.sum()); chi = nV - nE + nF
        nb = int((boundary & em).sum()); nn = int((nonman & em).sum()); ni = int((inconsistent & em).sum())
        closed = nb == 0; manifold = nn == 0 and ni == 0
        genus = (2 - chi) / 2 if (closed and manifold) else None
        lo = V[vs].min(0); hi = V[vs].max(0)
        comps.append({'id': c, 'tris': nF, 'verts': nV, 'edges': nE, 'euler': int(chi), 'closed': closed, 'manifold': manifold, 'boundary_edges': nb,
                      'nonmanifold_edges': nn, 'inconsistent_edges': ni, 'genus': genus, 'volume': float(vol[c]), 'area': float(area[c]),
                      'bbox': [lo.tolist(), hi.tolist()], 'cavity': bool(vol[c] < 0 and closed)})
    # non-manifold seams: for every edge with more than two faces, which regions meet there.
    # A count with no names reads as a defect; the names are what make it a seam.
    seam = {}
    if nonman.any():
        tid_sorted = tid[o]                      # face id per directed-edge entry, grouped by edge
        starts = np.r_[0, np.cumsum(cnt)[:-1]]
        for gi in np.where(nonman)[0]:
            fs = tid_sorted[starts[gi]:starts[gi] + cnt[gi]]
            rs = sorted({ids[int(rof[f])] for f in fs})
            key = tuple(rs) if len(rs) > 1 else (rs[0], rs[0])
            seam[key] = seam.get(key, 0) + 1
    A_nonman_seams = [{'a': k[0], 'b': k[1], 'n': v} for k, v in sorted(seam.items(), key=lambda kv: -kv[1])]
    # boundary loops (open edges chained)
    def loops(emask):
        idx = np.where(emask)[0]
        if len(idx) == 0: return 0
        A = ea[idx]; B = eb[idx]; uu, inv = np.unique(np.r_[A, B], return_inverse=True); n = len(uu)
        gg = coo_matrix((np.ones(len(idx)), (inv[:len(idx)], inv[len(idx):])), shape=(n, n)); return int(connected_components(gg, directed=False)[0])
    # per-edge owning region (the first triangle that touches the edge): needed to draw
    # overlays in each region's own frame when a joint moves
    t_sorted = tid[o]; starts = np.where(first)[0]
    reg_of_edge = rof[t_sorted[starts]]
    # sharp edges (manifold, dihedral)
    two = np.where(cnt == 2)[0]; sharp = np.zeros(len(cnt), bool)
    if len(two):
        # triangles per edge pair
        t0 = t_sorted[starts[two]]; t1 = t_sorted[starts[two] + 1]
        cosd = np.einsum('ij,ij->i', fnu[t0], fnu[t1]); sharp[two] = cosd < np.cos(np.radians(sharp_deg))
        # region / part boundary edges
        r0 = rof[t0]; r1 = rof[t1]
        rb = np.zeros(len(cnt), bool); rb[two] = r0 != r1
        if parts_of:
            pm = np.array([parts_of[i] for i in ids]); pb = np.zeros(len(cnt), bool); pb[two] = pm[r0] != pm[r1]
        else: pb = rb.copy()
    else:
        rb = np.zeros(len(cnt), bool); pb = rb.copy()
    seg = lambda m: np.stack([V[ea[m]], V[eb[m]]], 1)
    # per region stats (area, tris, open edges counted in the welded mesh, bbox)
    regs = {}
    for k, rid in enumerate(ids):
        m = rof == k
        if not m.any(): regs[rid] = {'tris': 0}; continue
        vs = np.unique(F[m]); regs[rid] = {'tris': int(m.sum()), 'verts': int(len(vs)), 'area': float(area2[m].sum() / 2),
              'bbox': [V[vs].min(0).tolist(), V[vs].max(0).tolist()], 'components': sorted(set(int(x) for x in tcomp[m]))}
        e = np.concatenate([F[m][:, [0, 1]], F[m][:, [1, 2]], F[m][:, [2, 0]]])
        ka = np.minimum(e[:, 0], e[:, 1]).astype(np.int64); kb = np.maximum(e[:, 0], e[:, 1]).astype(np.int64)
        _, cc = np.unique(ka * len(V) + kb, return_counts=True)
        regs[rid]['boundary_edges'] = int((cc == 1).sum()); regs[rid]['nonmanifold_edges'] = int((cc > 2).sum())
        regs[rid]['closed'] = bool((cc == 1).sum() == 0)
    seg_by_region = {}
    for k, rid in enumerate(ids):
        mk = reg_of_edge == k
        seg_by_region[rid] = {'sharp': seg(sharp & mk), 'open': seg(boundary & mk), 'nonman': seg((nonman | inconsistent) & mk),
                              'region': seg(rb & mk), 'part': seg(pb & mk)}
    lo = V[used].min(0); hi = V[used].max(0)
    return {'V': V, 'F': F, 'rof': rof, 'tcomp': tcomp, 'ids': ids, 'comps': comps, 'regions': regs,
            'bbox': [lo.tolist(), hi.tolist()], 'tris': int(nt), 'verts': int(used.sum()),
            'edges': int(len(cnt)), 'boundary_edges': int(boundary.sum()), 'nonmanifold_edges': int(nonman.sum()),
            'inconsistent_edges': int(inconsistent.sum()), 'boundary_loops': loops(boundary), 'sharp_deg': sharp_deg, 'n_sharp': int(sharp.sum()),
            'seg_sharp': seg(sharp), 'seg_open': seg(boundary), 'seg_nonman': seg(nonman | inconsistent), 'seg_region': seg(rb), 'seg_part': seg(pb),
            'volume': float(vol.sum()), 'area': float(area.sum()), 'seg_by_region': seg_by_region, 'nonman_seams': A_nonman_seams}

def section(V, F, axis, val):
    """segments of the mesh cut by the plane coord[axis]=val; returns (n,2,3)"""
    t = V[F]; s = t[:, :, axis] - val; sg = s > 0
    cross = (sg.sum(1) == 1) | (sg.sum(1) == 2); out = []
    T = t[cross]; S = s[cross]
    for i in range(len(T)):
        pts = []
        for e0, e1 in ((0, 1), (1, 2), (2, 0)):
            if (S[i, e0] > 0) != (S[i, e1] > 0):
                u = S[i, e0] / (S[i, e0] - S[i, e1]); pts.append(T[i, e0] + u * (T[i, e1] - T[i, e0]))
        if len(pts) == 2: out.append(pts)
    return np.array(out) if out else np.zeros((0, 2, 3))
