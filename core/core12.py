# core12: the mesh path. A field is the source of a shape; this file turns it into a mesh once
# and then draws and edits the mesh. General: nothing here knows about any subject.
import time
import numpy as np
from core11 import *
from scipy import ndimage

_CORNERS = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0), (0, 0, 1), (1, 0, 1), (0, 1, 1), (1, 1, 1)]
_EDGES = [(0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7)]


def _eval_chunks(field, P, chunk=200000):
    out = np.empty(len(P), np.float32)
    for a in range(0, len(P), chunk):
        out[a:a + chunk] = field(P[a:a + chunk])
    return out


_T_EPS = 0.02          # keep a surface-nets crossing off the grid nodes (see the note in the edge loop)


@tool('mesh')


def mesh_extract(field, bmin, bmax, h=0.005, coarse=4, slack=1.25):
    """Turn any field into a triangle mesh with surface nets (one vertex per cell the surface
    crosses, placed at the mean of the edge crossings, quads for every crossed grid edge).
    A coarse grid (coarse * h) finds where the surface is, then only those cells are sampled at
    h, so the cost follows the surface area, not the volume. Returns (verts, faces, normals) with
    area weighted vertex normals. The field is called on (N, 3) arrays, nothing else is needed.
    mesh_extract_ci is the same call and also returns each vertex's ACTIVE CELL - an exact integer identity, which a
    position rounded to a tolerance cannot promise. Anything that has to merge two meshes of the same grid wants it."""
    return mesh_extract_ci(field, bmin, bmax, h=h, coarse=coarse, slack=slack)[:3]


def coarse_cull(field, bmin, bmax, h=0.005, coarse=4, slack=1.25, pad_blocks=2):
    """The coarse cells that may hold the surface, computed ONCE for a whole grid, so every slab reads the same decision.

    THE DECISION THAT DECIDES WHICH FINE CELLS ARE SAMPLED MUST NOT BE TAKEN PER SLAB FROM A LOCAL QUANTITY. When each slab
    computed this from its own coarse block, the block stopped at that slab's pad, so two slabs could disagree about a cell
    near a seam and triangulate the same region differently: each side closed, the union not (measured on a sphere whose
    whole-grid mesh is chi 2: the slabbed mesh came back chi 4 with 12 edges used by more than two faces, at a vertex set
    that was exact - 423 998 vertices, 423 998 distinct cells, no cell holding two). The pad is a MEMORY BOUND and never a
    correctness argument. Returns dict(cell, lo, nc, step): cell has shape nc - 1 and cell[i] is the coarse cell whose first
    node is lo + i * coarse * h. Pass it to mesh_extract_ci(cull=...) as many times as you like."""
    bmin = np.asarray(bmin, float); bmax = np.asarray(bmax, float)
    step = coarse * h
    lo = bmin - pad_blocks * step
    n = np.ceil((bmax + pad_blocks * step - lo) / h).astype(int) + 1
    n = ((n + coarse - 1) // coarse) * coarse + 1
    nc = (n - 1) // coarse + 1
    ax = [lo[i] + np.arange(nc[i]) * step for i in range(3)]
    G = np.stack(np.meshgrid(*ax, indexing='ij'), -1).reshape(-1, 3)
    vc = _eval_chunks(field, G).reshape(nc)
    diag = np.sqrt(3.0) * step * slack
    near = np.abs(vc) < diag
    cell = np.zeros(nc - 1, bool)
    for dx, dy, dz in _CORNERS:
        cell |= near[dx:nc[0] - 1 + dx, dy:nc[1] - 1 + dy, dz:nc[2] - 1 + dz]
    return dict(cell=cell, lo=lo, nc=nc, step=step)


def mesh_extract_ci(field, bmin, bmax, h=0.005, coarse=4, slack=1.25, cull=None):
    """mesh_extract plus the active cell index of each vertex: (verts, faces, normals, cells). One vertex per active cell, so
    the cell index identifies the vertex exactly, in the whole grid, with no tolerance. cells is None when the checkerboard
    repair ran, because that adds and moves vertices and the cell mapping no longer holds - a caller that needs the identity
    must then fall back to a position key and say so."""
    bmin = np.asarray(bmin, float)
    bmax = np.asarray(bmax, float)
    n = np.ceil((bmax - bmin) / h).astype(int) + 1
    n = ((n + coarse - 1) // coarse) * coarse + 1               # fine points, multiple of coarse + 1
    nc = (n - 1) // coarse + 1
    # 1) coarse values
    # NODE POSITIONS FROM ONE SHARED ORIGIN. A node's absolute position must be the SAME FLOAT whoever computes it: the field
    # value there decides the discrete sign in `ins`, so two grids that place the same node a ulp apart can disagree about
    # whether the surface crosses it, and two slabs then triangulate the same cell differently. With a shared origin and an
    # integer node offset, org + (off + i) * h is bit-identical in every slab - exact, no tolerance. Measured on a sphere at
    # R/h = 150 cells: identical sampled cell sets and identical vertex counts still gave chi 4 and 12 edges used by more than
    # two faces until the node positions came from the shared origin.
    org = np.asarray(cull['lo'], float) if cull is not None else bmin
    off = np.round((bmin - org) / h).astype(int) if cull is not None else np.zeros(3, int)
    ax = [org[i] + (off[i] + np.arange(nc[i]) * coarse) * h for i in range(3)]
    G = np.stack(np.meshgrid(*ax, indexing='ij'), -1).reshape(-1, 3)
    vc = _eval_chunks(field, G).reshape(nc)
    if cull is None:
        diag = np.sqrt(3.0) * coarse * h * slack
        near = np.abs(vc) < diag
        cell = np.zeros(nc - 1, bool)                            # coarse cells that may hold surface
        for dx, dy, dz in _CORNERS:
            cell |= near[dx:nc[0] - 1 + dx, dy:nc[1] - 1 + dy, dz:nc[2] - 1 + dz]
    else:
        # THE SHARED CULL: this slab reads the same booleans as its neighbours, so it cannot disagree with them about which
        # cells exist. bmin must sit on the shared grid (a whole number of coarse blocks from cull['lo']).
        step = cull['step']
        o = np.round((bmin - cull['lo']) / step).astype(int)
        cell = cull['cell'][o[0]:o[0] + nc[0] - 1, o[1]:o[1] + nc[1] - 1, o[2]:o[2] + nc[2] - 1]
        if cell.shape != tuple(nc - 1):
            raise ValueError('mesh_extract_ci: this box does not sit on the shared cull grid (%s against %s); compute the '
                             'cull with the same coarse and h, and pass a bmin that is a whole number of coarse blocks from '
                             'its lo' % (cell.shape, tuple(nc - 1)))
    # 2) fine sampling inside flagged cells only
    up = np.repeat(np.repeat(np.repeat(cell, coarse, 0), coarse, 1), coarse, 2)
    mask = np.zeros(n, bool)
    mask[:up.shape[0], :up.shape[1], :up.shape[2]] = up
    mask = ndimage.binary_dilation(mask, iterations=1)
    V = np.repeat(np.repeat(np.repeat(vc, coarse, 0), coarse, 1), coarse, 2)[:n[0], :n[1], :n[2]]
    V = np.ascontiguousarray(V, dtype=np.float32)
    ii = np.argwhere(mask)
    P = org + (off + ii) * h
    V[mask] = _eval_chunks(field, P)
    # 3) surface nets
    ins = V < 0
    c = [ins[dx:n[0] - 1 + dx, dy:n[1] - 1 + dy, dz:n[2] - 1 + dz] for dx, dy, dz in _CORNERS]
    anyin = np.zeros(n - 1, bool)
    allin = np.ones(n - 1, bool)
    for x in c:
        anyin |= x
        allin &= x
    act = anyin & ~allin
    ci = np.argwhere(act)
    ids = -np.ones(n - 1, np.int32)
    ids[act] = np.arange(len(ci), dtype=np.int32)
    acc = np.zeros((len(ci), 3), np.float64)
    cnt = np.zeros(len(ci), np.float64)
    for (a, b) in _EDGES:
        pa, pb = np.array(_CORNERS[a]), np.array(_CORNERS[b])
        va = V[ci[:, 0] + pa[0], ci[:, 1] + pa[1], ci[:, 2] + pa[2]].astype(np.float64)
        vb = V[ci[:, 0] + pb[0], ci[:, 1] + pb[1], ci[:, 2] + pb[2]].astype(np.float64)
        m = (va < 0) != (vb < 0)
        t = np.where(m, va / np.where(m, va - vb, 1.0), 0.0)
        # A declared offset that is an exact multiple of h puts the isosurface exactly through grid NODES, so
        # t lands on 0 or 1 and the cell vertices around an edge coincide: zero-area faces and 180 deg edges
        # (measured: h=0.0015, wall 12 mm = 8.000 cells, 2712 degenerate faces, 4 non-manifold edges, all on
        # the plane z=0.438). Nudge the parameter off the nodes; only crossings within 2% of a node move, and
        # by at most 2% of a cell, so generic geometry is untouched.
        t = np.clip(t, _T_EPS, 1.0 - _T_EPS)
        acc += m[:, None] * (pa[None] + t[:, None] * (pb - pa)[None])
        cnt += m
    verts = org + (off + ci + acc / np.maximum(cnt, 1)[:, None]) * h
    faces = []
    for axis in range(3):
        b, cc = (axis + 1) % 3, (axis + 2) % 3
        s0 = ins
        sl_a = [slice(None)] * 3
        sl_b = [slice(None)] * 3
        sl_a[axis] = slice(0, n[axis] - 1)
        sl_b[axis] = slice(1, n[axis])
        e0, e1 = s0[tuple(sl_a)], s0[tuple(sl_b)]
        cross = e0 != e1
        pts = np.argwhere(cross)
        keep = (pts[:, b] >= 1) & (pts[:, cc] >= 1) & (pts[:, b] <= n[b] - 2) & (pts[:, cc] <= n[cc] - 2)
        pts = pts[keep]
        flip = e1[tuple(pts.T)] if len(pts) else np.zeros(0, bool)

        def cid(db, dc):
            q = pts.copy()
            q[:, b] += db
            q[:, cc] += dc
            return ids[q[:, 0], q[:, 1], q[:, 2]]
        q0, q1, q2, q3 = cid(-1, -1), cid(0, -1), cid(0, 0), cid(-1, 0)
        ok = (q0 >= 0) & (q1 >= 0) & (q2 >= 0) & (q3 >= 0)
        q0, q1, q2, q3, flip = q0[ok], q1[ok], q2[ok], q3[ok], flip[ok]
        t1 = np.where(flip[:, None], np.stack([q0, q2, q1], 1), np.stack([q0, q1, q2], 1))
        t2 = np.where(flip[:, None], np.stack([q0, q3, q2], 1), np.stack([q0, q2, q3], 1))
        faces.append(t1)
        faces.append(t2)
    faces = np.concatenate(faces).astype(np.int32)
    cells = ci
    if _checkerboard(ins, n):
        verts, faces, _ = _resolve_pinch(verts, faces, field)
        cells = None
    return verts.astype(np.float32), faces, mesh_normals(verts, faces), cells


def _checkerboard(ins, n):
    """True when any interior grid face has alternating in/out corners. Such a face is ambiguous and makes
    naive surface nets stack 4 quads on its dual edge (4 triangles, 2 wound each way = 1 non-manifold edge +
    2 flipped). Rare: three cheap boolean passes so the repair below only runs when it can find anything."""
    for axis in range(3):
        b, cc = (axis + 1) % 3, (axis + 2) % 3
        s = [slice(None)] * 3
        s[axis] = slice(1, n[axis] - 1)
        c = ins[tuple(s)]
        c00 = take2(c, b, cc, 0, 0)
        c10 = take2(c, b, cc, 1, 0)
        c11 = take2(c, b, cc, 1, 1)
        c01 = take2(c, b, cc, 0, 1)
        if ((c00 != c10) & (c10 != c11) & (c11 != c01) & (c01 != c00)).any():
            return True
    return False


def take2(c, b, cc, db, dc):
    """c sliced [db:-1+db] along axis b and [dc:-1+dc] along axis cc."""
    sl = [slice(None)] * 3
    sl[b] = slice(db, c.shape[b] - 1 + db)
    sl[cc] = slice(dc, c.shape[cc] - 1 + dc)
    return c[tuple(sl)]


def _resolve_pinch(verts, faces, field=None):
    """Repair the checkerboard pinch: an edge with 4 triangles in two orientation pairs is re-paired into two
    sheets joined by the other diagonal (the dual edge disappears), the pairing chosen by the field value at
    the candidate diagonal midpoints (asymptotic decider; shortest diagonals when no field is given).
    Anything that is not exactly that pattern is left alone. The repair is kept only if the non-manifold and
    flipped counts did not grow and the volume moved by less than 0.1%; otherwise the input is returned
    unchanged. Returns (verts, faces, n_repaired). Same contract as core41.fix_pinch."""
    V = np.asarray(verts, np.float64)
    F = np.asarray(faces, np.int64)
    nV = len(V)

    def edgemaps(F):
        E = F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
        lo = np.minimum(E[:, 0], E[:, 1]); hi = np.maximum(E[:, 0], E[:, 1])
        key = lo * nV + hi
        uk, inv, cnt = np.unique(key, return_inverse=True, return_counts=True)
        dk = E[:, 0] * nV + E[:, 1]
        _, dcnt = np.unique(dk, return_counts=True)
        nm = int((cnt != 2).sum()); fl = int((dcnt > 1).sum())
        return E, uk, inv, cnt, nm, fl

    def vol(F):
        return float(np.einsum('ij,ij->i', V[F[:, 0]], np.cross(V[F[:, 1]], V[F[:, 2]])).sum() / 6.0)

    _, _, _, _, nm0, fl0 = edgemaps(F)
    vol0 = vol(F)
    repaired = 0
    for _ in range(8):
        E, uk, inv, cnt, nm, fl = edgemaps(F)
        slots = np.nonzero(cnt == 4)[0]
        if not len(slots):
            break
        drop = np.zeros(len(F), bool)
        add = []
        eset = set(map(int, uk))
        for sl_ in slots:
            a, b = divmod(int(uk[sl_]), nV)
            rows = np.nonzero(inv == sl_)[0]
            fis = rows // 3
            plus = [int(fi) for fi in fis if (a, b) in zip(F[fi], np.roll(F[fi], -1))]
            minus = [int(fi) for fi in fis if fi not in plus]
            if len(plus) != 2 or len(minus) != 2:
                continue
            third = lambda fi: int((set(F[fi]) - {a, b}).pop())
            S = [third(f) for f in plus]
            T = [third(f) for f in minus]
            if len(set(S + T)) != 4:
                continue
            pairings = [((S[0], T[0]), (S[1], T[1])), ((S[0], T[1]), (S[1], T[0]))]
            pairings = [p for p in pairings
                        if min(p[0]) * nV + max(p[0]) not in eset and min(p[1]) * nV + max(p[1]) not in eset]
            if not pairings:
                continue
            if field is not None:
                def score(p):
                    mid = np.array([(V[p[0][0]] + V[p[0][1]]) / 2, (V[p[1][0]] + V[p[1][1]]) / 2])
                    return float(np.abs(field(mid)).sum())
            else:
                def score(p):
                    return float(np.linalg.norm(V[p[0][0]] - V[p[0][1]]) + np.linalg.norm(V[p[1][0]] - V[p[1][1]]))
            p = min(pairings, key=score)
            drop[plus + minus] = True
            for s, t in p:
                add.append((b, s, t))
                add.append((s, a, t))
            repaired += 1
        if not add:
            break
        F = np.concatenate([F[~drop], np.array(add, np.int64)], 0)
    _, _, _, _, nm1, fl1 = edgemaps(F)
    if repaired and (nm1 > nm0 or fl1 > fl0 or abs(vol(F) - vol0) > 1e-3 * max(abs(vol0), 1e-12)):
        return np.asarray(verts, np.float64), np.asarray(faces, np.int64), 0
    return V, F, repaired


@tool('mesh')
@tool('mesh')
def field_normals(verts, sdf, e=0.0006):
    """Vertex normals straight from the field's gradient: exact on a signed distance field and immune to
    triangle winding, so a carved surface shades cleanly however the mesh came out."""
    P = np.asarray(verts, np.float64)
    g = np.zeros_like(P)
    for k in range(3):
        d = np.zeros(3); d[k] = e
        g[:, k] = sdf(P + d) - sdf(P - d)
    n = g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-12)
    return n.astype(np.float32)

def mesh_normals(verts, faces, chunk=400_000):
    """Area weighted vertex normals. Faces are summed in chunks, so a mesh with millions of faces
    (many repeated copies of one shape) costs a fixed scratch buffer instead of one buffer per face."""
    v = np.asarray(verts, np.float64)
    f = np.asarray(faces)
    n = len(v)
    acc = [np.zeros(n), np.zeros(n), np.zeros(n)]
    for s0 in range(0, len(f), int(chunk)):
        fc = f[s0:s0 + int(chunk)]
        fn = np.cross(v[fc[:, 1]] - v[fc[:, 0]], v[fc[:, 2]] - v[fc[:, 0]])
        for k in range(3):
            idx = fc[:, k]
            for ax in range(3):
                acc[ax] += np.bincount(idx, weights=fn[:, ax], minlength=n)
    nrm = np.stack(acc, 1)
    ln = np.linalg.norm(nrm, axis=1, keepdims=True)
    return (nrm / np.maximum(ln, 1e-12)).astype(np.float32)


@tool('mesh')
def mesh_smooth(verts, faces, iters=2, lam=0.5):
    """Laplacian smoothing over the face edges (move each vertex toward the mean of its neighbours)."""
    v = np.asarray(verts, np.float64).copy()
    e = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    e = np.concatenate([e, e[:, ::-1]])
    deg = np.bincount(e[:, 0], minlength=len(v)).astype(np.float64)
    for _ in range(iters):
        s = np.zeros_like(v)
        for k in range(3):
            s[:, k] = np.bincount(e[:, 0], weights=v[e[:, 1], k], minlength=len(v))
        v += lam * (s / np.maximum(deg, 1)[:, None] - v)
    return v.astype(np.float32)


@tool('mesh')
def mesh_save_obj(path, verts, faces, normals=None):
    """Write a Wavefront .obj (vertices, optional normals, triangles)."""
    with open(path, 'w') as fh:
        np.savetxt(fh, verts, fmt='v %.5f %.5f %.5f')
        if normals is not None:
            np.savetxt(fh, normals, fmt='vn %.4f %.4f %.4f')
            np.savetxt(fh, faces + 1, fmt='f %d//%d %d//%d %d//%d'.replace('%d//%d', '%d')
                       if False else 'f %d %d %d')
        else:
            np.savetxt(fh, faces + 1, fmt='f %d %d %d')


from cam import _cam   # moved to core/cam.py (numpy only); still importable from here


@tool('mesh')
def mesh_render(verts, normals, cam, W, H, lights, albedo=(0.42, 0.42, 0.44), spacing=0.005, ss=2,
                ao=0.55, bg=((0.045, 0.05, 0.065), (0.012, 0.012, 0.016))):
    """Draw a vertex cloud with normals as depth tested round splats, shade it with the same baked
    studio light the field renderer uses (irradiance plus a soft reflection), darken creases with a
    screen space occlusion pass, and return an HDR image ready for develop(). ss is the
    supersampling factor. Everything is numpy; one view takes seconds, whatever the shape."""
    pos, fw, rt, up, sc = _cam(W, H, cam['pos'], cam['target'], cam['fov'])
    Wf, Hf = W * ss, H * ss
    v = np.asarray(verts, np.float64) - pos
    zc = v @ fw
    xc, yc = v @ rt, v @ up
    face = (normals.astype(np.float64) * (-v)).sum(1) > 0.02 * np.linalg.norm(v, axis=1)
    sel = np.nonzero(face & (zc > 0.1))[0]
    px = np.round((xc[sel] / zc[sel] / sc) * Hf + Wf / 2 - 0.5).astype(np.int64)
    py = np.round(Hf / 2 - 0.5 - (yc[sel] / zc[sel] / sc) * Hf).astype(np.int64)
    z = zc[sel]
    order = np.argsort(-z)
    sel, px, py, z = sel[order], px[order], py[order], z[order]
    pix_world = np.median(z) * sc / Hf
    sp_arr = np.broadcast_to(np.asarray(spacing, float), (len(verts),))[sel]
    rv = np.maximum(1, np.ceil(sp_arr * 0.9 / (z * sc / Hf)).astype(int))     # splat radius in pixels, per vertex
    r = int(np.ceil(np.median(rv)))
    zbuf = np.full(Hf * Wf, np.inf)
    vid = np.full(Hf * Wf, -1, np.int64)
    for rr in np.unique(rv):
        g = rv == rr
        gpx, gpy, gz, gsel = px[g], py[g], z[g], sel[g]
        for dy in range(-rr, rr + 1):
            for dx in range(-rr, rr + 1):
                if dx * dx + dy * dy > rr * rr + 0.5:
                    continue
                x, y = gpx + dx, gpy + dy
                ok = (x >= 0) & (x < Wf) & (y >= 0) & (y < Hf)
                idx = y[ok] * Wf + x[ok]
                zz = gz[ok]
                m = zz < zbuf[idx]
                zbuf[idx[m]] = zz[m]
                vid[idx[m]] = gsel[ok][m]
    hit = vid >= 0
    N = np.zeros((Hf * Wf, 3))
    N[hit] = normals[vid[hit]]
    N = N.reshape(Hf, Wf, 3)
    for k in range(3):
        N[..., k] = ndimage.gaussian_filter(N[..., k], r * 0.55)
    N = N / np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9)
    hit2 = hit.reshape(Hf, Wf)
    Nf = N[hit2]
    zf = zbuf.reshape(Hf, Wf)
    # shading
    img = np.zeros((Hf, Wf, 3))
    ys, xs = np.nonzero(hit2)
    d = fw[None] + rt[None] * (((xs + 0.5 - Wf / 2) / Hf) * sc)[:, None] \
        + up[None] * ((-(ys + 0.5 - Hf / 2) / Hf) * sc)[:, None]
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    irr = lights.irradiance(Nf)
    refl = d - 2 * (d * Nf).sum(1, keepdims=True) * Nf
    cosv = np.clip(-(d * Nf).sum(1), 0.0, 1.0)
    fres = 0.04 + 0.96 * (1 - cosv) ** 5
    spec = lights.env(refl, 0.35) * (fres * 0.6)[:, None]
    alb = np.asarray(albedo)[None]
    col = alb * irr + spec
    # screen space occlusion
    zz = np.where(np.isfinite(zf), zf, 0.0)
    occ = np.zeros((Hf, Wf))
    rad = max(4, int(0.04 / pix_world))
    offs = [(rad, 0), (-rad, 0), (0, rad), (0, -rad), (rad * 2 // 3, rad * 2 // 3), (-rad * 2 // 3, rad * 2 // 3),
            (rad * 2 // 3, -rad * 2 // 3), (-rad * 2 // 3, -rad * 2 // 3)]
    for ox, oy in offs:
        nb = np.roll(np.roll(zz, oy, 0), ox, 1)
        nbhit = np.roll(np.roll(hit2, oy, 0), ox, 1)
        dz = zz - nb                                   # positive when the neighbour is closer
        occ += (nbhit & (dz > 0.006) & (dz < 0.10)) * np.clip(dz / 0.05, 0, 1)
    occ = ndimage.gaussian_filter(occ / len(offs), r * 0.5)
    ao_f = 1.0 - ao * np.clip(occ[hit2], 0, 1)
    col = col * ao_f[:, None]
    # background gradient
    yy = (np.arange(Hf) / Hf)[:, None, None]
    bgc = np.asarray(bg[0])[None, None] * (1 - yy) + np.asarray(bg[1])[None, None] * yy
    img[:] = bgc
    img[hit2] = col
    # downsample
    img = img.reshape(H, ss, W, ss, 3).mean((1, 3))
    return img.astype(np.float64)


# ---- displacement on a mesh (general: any mesh, any scalar function) ----
def mesh_displace(verts, normals, fn):
    """Move every vertex along its normal by fn(verts, normals) (metres, signed). Any pattern is a fn."""
    return verts + normals * np.asarray(fn(verts, normals), float)[:, None]


def mesh_curvature(verts, faces, iters=6):
    """Signed mean curvature proxy: how far the Laplacian-smoothed point sits behind (+, concave) or in front of (-) the
    surface. Metres. Larger iters = broader scale."""
    sm = mesh_smooth(verts, faces, iters=iters, lam=0.5)
    n = mesh_normals(verts, faces)
    return np.sum((sm - verts) * n, 1)


def mesh_wrinkle(verts, faces, normals, direction, freq, amp, mask=None, curv_gain=None, curv_iters=6, seed=0):
    """Ridges across `direction` (unit vector the ridges travel along, wavelength 1/freq), broken by low noise.
    Strength = mask(verts) (0..1) times, if curv_gain is set, how concave the surface is (cloth bunching in a bend)."""
    d = np.asarray(direction, float); d = d / np.linalg.norm(d)
    rng = np.random.RandomState(seed)
    # bend the phase by a smooth random field so ridges are not parallel rulers
    k = rng.randn(3, 3) * 14.0; ph = rng.rand(3) * 6.28
    wob = sum(np.sin(verts @ k[i] + ph[i]) for i in range(3)) / 3.0
    phase = (verts @ d) * freq * 2 * np.pi + wob * 1.6
    ridge = np.sin(phase) * 0.5 + 0.5
    ridge = ridge ** 1.5
    w = np.ones(len(verts))
    if mask is not None:
        w = w * np.asarray(mask(verts), float)
    if curv_gain is not None:
        c = mesh_curvature(verts, faces, curv_iters)
        w = w * np.clip(c * curv_gain, 0, 1)
    return mesh_displace(verts, normals, lambda P, N: amp * w * (ridge - 0.5) * 2)


# ---- automatic checks on a mesh (no reference needed) ----
def mesh_components(faces, n):
    """Connected component label per vertex, and the size of each component (vertices)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    f = np.asarray(faces)
    a = np.r_[f[:, 0], f[:, 1], f[:, 2]]; b = np.r_[f[:, 1], f[:, 2], f[:, 0]]
    g = coo_matrix((np.ones(len(a)), (a, b)), shape=(n, n))
    k, lab = connected_components(g, directed=False)
    return lab, np.bincount(lab, minlength=k)


def check_floating(verts, faces, min_frac=0.02):
    """Pieces that are not attached to the main surface: components smaller than min_frac of the largest."""
    lab, sz = mesh_components(faces, len(verts))
    big = sz.max(); out = []
    for c in np.argsort(-sz):
        if sz[c] < big * min_frac and sz[c] > 0:
            p = verts[lab == c]
            out.append({'verts': int(sz[c]), 'centre': np.round(p.mean(0), 3).tolist(), 'size_m': np.round(p.max(0) - p.min(0), 3).tolist()})
    return {'components': int((sz > 0).sum()), 'floating': out}


def check_intersections(parts, tol=0.008):
    """parts: {name: (verts, field)}. Reports how deep each part's surface sits inside every other part.
    A cloth over a body is expected to bury the body; flag only where depth > tol and say which pair."""
    out = []
    names = list(parts)
    for a in names:
        va = parts[a][0]
        for b in names:
            if a == b: continue
            d = parts[b][1](va)
            m = d < -tol
            if m.sum() > 20:
                out.append({'inside': a, 'of': b, 'verts': int(m.sum()), 'max_depth_mm': round(float(-d.min() * 1000), 1),
                            'centre': np.round(va[m].mean(0), 3).tolist()})
    return out


def check_flat(verts, normals, cell=0.04, max_spread=0.0015, min_verts=15):
    """Patches where the normal barely turns inside a cell: flat plates. spread = 1 - |mean normal|."""
    key = np.floor(verts / cell).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.ravel(); k = inv.max() + 1
    cnt = np.bincount(inv, minlength=k)
    mn = np.stack([np.bincount(inv, normals[:, i], minlength=k) for i in range(3)], 1) / np.maximum(cnt, 1)[:, None]
    spread = 1 - np.linalg.norm(mn, axis=1)
    ctr = np.stack([np.bincount(inv, verts[:, i], minlength=k) for i in range(3)], 1) / np.maximum(cnt, 1)[:, None]
    ok = (cnt >= min_verts) & (spread < max_spread)
    return {'cells': int(((cnt >= min_verts)).sum()), 'flat_cells': int(ok.sum()),
            'flat_area_frac': float(cnt[ok].sum() / len(verts)), 'centres': np.round(ctr[ok], 2).tolist()[:12]}


# ---- more displacement tools (general) ----
def mesh_bumps(verts, normals, bumps):
    """Soft one-sided bumps on a mesh: each bump is (centre, radii(3), amount metres, signed). Distance is 3D, so a bump on a
    front face does not push the back face. Use for grooves (negative), ridges, sags, plates."""
    d = np.zeros(len(verts))
    for c, r, a in bumps:
        q = np.sum(((verts - np.asarray(c)) / np.asarray(r)) ** 2, 1)
        u = np.clip(1 - q, 0, 1)
        d += a * u * u
    return verts + normals * d[:, None]


def mesh_folds(verts, normals, region, n, length=(0.06, 0.14), width=(0.006, 0.012), amp=(0.006, 0.012),
               bias=(0, 0, 1), spread=0.7, pair=0.5, pair_angle=(0.25, 0.6), seed=0):
    """Irregular folds: n ridges, each with its own random root (picked where region(verts) is high), direction (bias turned by up
    to +-spread rad inside the surface), length, width and height, a shallow valley beside it, and with probability `pair` a second
    ridge from the same root at a small angle so the two meet (cloth pulled from one point). Ridges taper to nothing at the tip."""
    rng = np.random.RandomState(seed)
    w = np.asarray(region(verts), float)
    idx = np.nonzero(w > 0.25)[0]
    if len(idx) == 0:
        return verts
    prob = w[idx] / w[idx].sum()
    b = np.asarray(bias, float); b = b / np.linalg.norm(b)
    out = np.zeros(len(verts))
    folds = []
    for _ in range(n):
        r = idx[rng.choice(len(idx), p=prob)]
        folds.append((r, rng.uniform(-spread, spread)))
        if rng.rand() < pair:
            folds.append((r, folds[-1][1] + rng.choice([-1, 1]) * rng.uniform(*pair_angle)))
    for r, ang in folds:
        nr = normals[r]; t = b - nr * (b @ nr)
        if np.linalg.norm(t) < 1e-6: continue
        t /= np.linalg.norm(t); s = np.cross(nr, t)
        dd = np.cos(ang) * t + np.sin(ang) * s; sd = np.cross(nr, dd)
        L_ = rng.uniform(*length); W_ = rng.uniform(*width); A_ = rng.uniform(*amp)
        rel = verts - verts[r]
        near = np.nonzero(np.sum(rel * rel, 1) < (L_ + 4 * W_) ** 2)[0]
        rl = rel[near]; al = rl @ dd; pp = rl @ sd; hh = rl @ nr
        ok = (np.abs(hh) < 0.05)
        tt = np.clip(al / L_, 0, 1)
        env = np.where((al > -W_) & (al < L_), np.sin(np.pi * np.clip(tt, 0, 1) ** 0.5) ** 1.0 * (1 - tt) ** 0.6 + 0.0, 0.0)
        env = np.clip(env, 0, 1)
        prof = np.exp(-(pp / W_) ** 2) - 0.45 * np.exp(-((np.abs(pp) - 2.2 * W_) / (0.9 * W_)) ** 2)
        out[near] += np.where(ok, A_ * env * prof, 0.0)
    return verts + normals * out[:, None]


# ---- cloth drape solve (numpy only; any sheet, any pins, any body field) ----
def field_grid(field, bmin, bmax, h):
    """Sample a field on a regular grid once. Returns (grid, origin, h). Use with grid_sample for fast distance and gradient."""
    ax = [np.arange(bmin[i], bmax[i] + h, h) for i in range(3)]
    G = np.stack(np.meshgrid(*ax, indexing='ij'), -1).reshape(-1, 3)
    d = _eval_chunks(field, G)
    return d.reshape(len(ax[0]), len(ax[1]), len(ax[2])), np.asarray(bmin, float), h


def grid_sample(grid, P):
    """Trilinear value and central-difference gradient of a sampled field at points P."""
    from scipy.ndimage import map_coordinates
    g, o, h = grid
    q = ((P - o) / h).T
    val = map_coordinates(g, q, order=1, mode='nearest')
    grad = np.zeros_like(P)
    for i in range(3):
        e = np.zeros((3, 1)); e[i] = 1.0
        grad[:, i] = (map_coordinates(g, q + e, order=1, mode='nearest') - map_coordinates(g, q - e, order=1, mode='nearest')) / (2 * h)
    return val, grad


def mesh_subdivide(verts, faces):
    """One midpoint subdivision: every triangle into four. Shares edge midpoints."""
    f = np.asarray(faces)
    e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1)
    u, inv = np.unique(e, axis=0, return_inverse=True)
    inv = inv.ravel(); m = len(f)
    mid = verts[u[:, 0]] * 0.5 + verts[u[:, 1]] * 0.5
    nv = np.concatenate([verts, mid]); base = len(verts)
    a, b, c = f[:, 0], f[:, 1], f[:, 2]
    ab, bc, ca = base + inv[:m], base + inv[m:2 * m], base + inv[2 * m:]
    nf = np.concatenate([np.stack([a, ab, ca], 1), np.stack([ab, b, bc], 1), np.stack([ca, bc, c], 1), np.stack([ab, bc, ca], 1)])
    return nv, nf


def drape(verts, faces, pinned, body_grid, thickness=0.012, frames=160, gravity=-9.8, dt=0.012, iters=6,
          damping=0.985, bend=0.04, friction=0.3, pull=None, compress_limit=None, compress_soft=0.08, rest_scale=None):
    """Position-based cloth. rest_scale: optional per-vertex pattern ease (>1 = the panel is cut larger than the surface it covers, so it must fold). `pinned` is a bool mask of fixed vertices. Edge lengths are kept, the body (a sampled field) pushes the
    cloth out to `thickness`, a little Laplacian term resists crumpling (bend), and tangential motion on contact is damped (friction).
    pull: optional (mask, targets, strength) drags some vertices toward target points (a cinched hem, a tied cuff)."""
    X = verts.astype(float).copy(); Xp = X.copy(); fx = X.copy()
    f = np.asarray(faces)
    e = np.unique(np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1), axis=0)
    i0, i1 = e[:, 0], e[:, 1]
    rest = np.linalg.norm(X[i0] - X[i1], axis=1)
    if rest_scale is not None: rest = rest * 0.5 * (rest_scale[i0] + rest_scale[i1])
    n = len(X); deg = np.bincount(np.r_[i0, i1], minlength=n).astype(float)
    free = ~pinned
    nb0 = np.stack([np.bincount(i0, X[i1, k], minlength=n) + np.bincount(i1, X[i0, k], minlength=n) for k in range(3)], 1) / np.maximum(deg, 1)[:, None]
    lap0 = nb0 - X                      # the rest curvature: bending resists change from it, not curvature itself (no shrinking)
    for fr in range(frames):
        V = (X - Xp) * damping
        Xp = X.copy()
        V[:, 2] += gravity * dt
        X = X + V * dt
        X[pinned] = fx[pinned]
        for it in range(iters):
            d = X[i1] - X[i0]; L_ = np.linalg.norm(d, axis=1) + 1e-12
            dev = L_ - rest
            if compress_limit is not None:      # two-step stiffness: weak push-back up to the limit, full beyond it
                lim = -compress_limit * rest
                soft = compress_soft
                dev = np.where(dev >= 0, dev, np.where(dev >= lim, soft * dev, soft * lim + (dev - lim)))
            corr = (dev / L_)[:, None] * d * 0.5
            dx = np.stack([np.bincount(i0, corr[:, k], minlength=n) - np.bincount(i1, corr[:, k], minlength=n) for k in range(3)], 1)
            X += dx / np.maximum(deg, 1)[:, None] * 1.6 * free[:, None]
            val, grad = grid_sample(body_grid, X)
            pen = thickness - val
            m = (pen > 0) & free
            gn = np.linalg.norm(grad, axis=1)[:, None] + 1e-12
            X[m] += (grad[m] / gn[m]) * pen[m][:, None]
        if bend > 0:
            nb = np.stack([np.bincount(i0, X[i1, k], minlength=n) + np.bincount(i1, X[i0, k], minlength=n) for k in range(3)], 1) / np.maximum(deg, 1)[:, None]
            X += bend * ((nb - X) - lap0) * free[:, None]
        if pull is not None:
            pm, tg, st = pull
            X[pm] += (tg - X[pm]) * (st[pm][:, None] if np.ndim(st) else st)
        # friction: on contact, remove part of the tangential step
        val, grad = grid_sample(body_grid, X)
        c = (val < thickness + 0.002) & free
        if c.any():
            step = X[c] - Xp[c]; g = grad[c] / (np.linalg.norm(grad[c], axis=1)[:, None] + 1e-12)
            tang = step - g * np.sum(step * g, 1)[:, None]
            X[c] -= tang * friction
    return X


# ---- playbook batch 1: relax, two-step compression, strain wrinkles ----
def mesh_relax(verts, faces, field=None, iters=4, lam=0.5, mu=-0.53, e=0.003):
    """Taubin smoothing (lambda then mu, so the mesh does not shrink), then each pass projects every vertex back onto the
    field's zero set: p -= f(p) * unit gradient (tetrahedron gradient). Removes stair steps without drifting off the shape."""
    f = np.asarray(faces); n = len(verts)
    a = np.r_[f[:, 0], f[:, 1], f[:, 2]]; b = np.r_[f[:, 1], f[:, 2], f[:, 0]]
    ii = np.r_[a, b]; jj = np.r_[b, a]
    deg = np.maximum(np.bincount(ii, minlength=n), 1).astype(float)
    X = verts.astype(float).copy()
    k = np.array([[1, 1, 1], [1, -1, -1], [-1, 1, -1], [-1, -1, 1]], float)
    for it in range(iters):
        for s in (lam, mu):
            nb = np.stack([np.bincount(ii, X[jj, c], minlength=n) for c in range(3)], 1) / deg[:, None]
            X = X + s * (nb - X)
        if field is not None:
            v = _eval_chunks(field, X)
            g = sum(k[i] * _eval_chunks(field, X + k[i] * e)[:, None] for i in range(4))
            g = g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-12)
            X = X - np.clip(v, -0.006, 0.006)[:, None] * g
    return X


def mesh_strain(rest, cur, faces, rest_scale=None):
    """Per vertex: compression c = 1 - mean(current/rest edge length) (>0 when squeezed), and the unit direction of the most
    compressed incident edges (smoothed over neighbours). Returns c, direction."""
    f = np.asarray(faces); n = len(cur)
    e = np.unique(np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1), axis=0)
    i0, i1 = e[:, 0], e[:, 1]
    r = np.linalg.norm(rest[i0] - rest[i1], axis=1) + 1e-12
    if rest_scale is not None: r = r * 0.5 * (rest_scale[i0] + rest_scale[i1])
    d = cur[i1] - cur[i0]; l = np.linalg.norm(d, axis=1) + 1e-12
    ratio = l / r
    deg = np.maximum(np.bincount(np.r_[i0, i1], minlength=n), 1).astype(float)
    mean = (np.bincount(i0, ratio, minlength=n) + np.bincount(i1, ratio, minlength=n)) / deg
    c = np.clip(1 - mean, 0, 1)
    w = np.clip(1 - ratio, 0, 1) ** 2
    u = d / l[:, None]
    T = np.zeros((n, 3, 3))
    for a in range(3):
        for b in range(3):
            val = w * u[:, a] * u[:, b]
            T[:, a, b] = np.bincount(i0, val, minlength=n) + np.bincount(i1, val, minlength=n)
    for _ in range(3):
        Tn = np.zeros_like(T)
        for a in range(3):
            for b in range(3):
                Tn[:, a, b] = (np.bincount(i0, T[i1, a, b], minlength=n) + np.bincount(i1, T[i0, a, b], minlength=n)) / deg
        T = 0.5 * T + 0.5 * Tn
    T = T + np.eye(3) * 1e-12
    w_, v_ = np.linalg.eigh(T)
    return c, v_[:, :, -1]


def strain_wrinkles(cur, normals, c, direction, c_min=0.01, c_max=0.06, wavelength=0.035, amp=0.006, radius=0.012, seed=0):
    """Playbook item 3: folds where cloth is compressed. Ridges run across the compression direction, wavelength set by the
    fabric, phase hashed from position (no lockstep), a second octave at 0.4 wavelength, amplitude gated by compression
    (smoothstep c_min..c_max), and every vertex capped at `radius` from its base position."""
    t = np.clip((c - c_min) / max(c_max - c_min, 1e-9), 0, 1); gate = t * t * (3 - 2 * t)
    nrm = normals
    dirt = direction - nrm * np.sum(direction * nrm, 1)[:, None]
    dirt = dirt / np.maximum(np.linalg.norm(dirt, axis=1, keepdims=True), 1e-12)
    s = np.sum(cur * dirt, 1)
    rng = np.random.RandomState(seed); k = rng.randn(3) * 18.0
    ph = np.sin(cur @ k) * 2.0 + np.sin(cur @ rng.randn(3) * 11.0) * 1.3
    h = np.sin(2 * np.pi * s / wavelength + ph) + 0.35 * np.sin(2 * np.pi * s / (0.4 * wavelength) + ph * 1.7)
    disp = np.clip(amp * gate * h, -radius, radius)
    return cur + nrm * disp[:, None], gate


# ---- check passes (playbook item 2): planes, silhouette, squint, occlusion ----
def mesh_pass(verts, normals, cam, W, H, mode='planes', spacing=0.0045, buckets=8, ss=2):
    """Diagnostic renders. 'planes': the normal is quantised into `buckets` directions and drawn as flat grey values, so a
    form with plane structure shows facets and a smooth balloon shows a gradient of bands. 'sil': mask only. 'squint':
    the planes pass box-averaged to 64 px tall. Returns (image 0..1 HxW(x3), stats dict)."""
    pos, fw, rt, up, sc = _cam(W, H, cam['pos'], cam['target'], cam['fov'])
    Wf, Hf = W * ss, H * ss
    v = np.asarray(verts, float) - pos; zc = v @ fw; xc, yc = v @ rt, v @ up
    face = (normals * (-v)).sum(1) > 0.02 * np.linalg.norm(v, axis=1)
    sel = np.nonzero(face & (zc > 0.1))[0]
    px = np.round((xc[sel] / zc[sel] / sc) * Hf + Wf / 2 - 0.5).astype(np.int64)
    py = np.round(Hf / 2 - 0.5 - (yc[sel] / zc[sel] / sc) * Hf).astype(np.int64); z = zc[sel]
    sp = np.broadcast_to(np.asarray(spacing, float), (len(verts),))[sel]
    rv = np.maximum(1, np.ceil(sp * 0.9 / (z * sc / Hf)).astype(int))
    zb = np.full(Hf * Wf, np.inf); vid = np.full(Hf * Wf, -1, np.int64)
    for rr in np.unique(rv):
        g = rv == rr
        for dy in range(-rr, rr + 1):
            for dx in range(-rr, rr + 1):
                if dx * dx + dy * dy > rr * rr + 0.5: continue
                x, y = px[g] + dx, py[g] + dy
                ok = (x >= 0) & (x < Wf) & (y >= 0) & (y < Hf)
                idx = y[ok] * Wf + x[ok]; zz = z[g][ok]; m = zz < zb[idx]
                zb[idx[m]] = zz[m]; vid[idx[m]] = sel[g][ok][m]
    hit = (vid >= 0).reshape(Hf, Wf)
    Nc = np.zeros((Hf * Wf, 3)); Nc[vid >= 0] = normals[vid[vid >= 0]]
    nx, ny, nz = Nc @ rt, Nc @ up, -(Nc @ fw)          # camera space normal
    ang = np.arctan2(ny, nx); tilt = np.arccos(np.clip(nz, -1, 1))
    b = np.floor((ang + np.pi) / (2 * np.pi) * buckets).astype(int) % buckets
    b = np.where(tilt < 0.35, buckets, b).reshape(Hf, Wf)          # facing the viewer: its own bucket
    val = (b + 1) / (buckets + 1.0)
    img = np.where(hit, val, 0.0)
    stat = {}
    if mode == 'sil':
        img = hit.astype(float)
    area = np.bincount(b[hit], minlength=buckets + 1) / max(hit.sum(), 1)
    ch = ((b[:, 1:] != b[:, :-1]) & hit[:, 1:] & hit[:, :-1]).sum() + ((b[1:] != b[:-1]) & hit[1:] & hit[:-1]).sum()
    stat = {'buckets_used': int((area > 0.02).sum()), 'largest_share': float(area.max()),
            'plane_breaks_per_100px': float(100 * ch / max(hit.sum(), 1))}
    img = img.reshape(H, ss, W, ss).mean((1, 3))
    if mode == 'squint':
        k = max(1, H // 64); h2 = (H // k) * k; img = img[:h2].reshape(h2 // k, k, W // k * k // k if False else W, 1).mean(1) if False else img[:h2, :W // k * k].reshape(h2 // k, k, W // k, k).mean((1, 3))
    return img, stat


def subdivide_attr(a, faces):
    """Carry a per-vertex attribute through mesh_subdivide (midpoints get the mean of their two ends)."""
    f = np.asarray(faces)
    e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1)
    u = np.unique(e, axis=0)
    return np.concatenate([a, 0.5 * a[u[:, 0]] + 0.5 * a[u[:, 1]]])
