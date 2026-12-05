"""Wall thickness, measured from the shipped mesh at three stations.

Generic: find the interior region (a region whose bounding box sits inside another region's
box), take its longest axis, cut three stations at 25/50/75 per cent along that axis, and cast
one ray per station through the axis line perpendicular to it. Every solid interval the ray
crosses is a wall or a rib; its length is the thickness, and the regions on each side are named.
Nothing here is typed in and nothing knows what the body is.

Surfaces that coincide to within COINC metres are merged into one crossing and the merge is
recorded: a body whose cavity skin is a separate mesh laid on the shell's inner skin reports
two surfaces at the same place, and counting them separately turns every wall into 0 mm.
"""
import numpy as np
COINC = 1e-5


def _bbox_of(A, rid):
    return np.array(A['regions'][rid]['bbox'][0]), np.array(A['regions'][rid]['bbox'][1])


def pick_interior(A):
    """the largest region whose box is strictly inside another region's box"""
    ids = [r for r in A['regions'] if A['regions'][r].get('tris')]
    best = None
    for inner in ids:
        ilo, ihi = _bbox_of(A, inner)
        for outer in ids:
            if outer == inner: continue
            olo, ohi = _bbox_of(A, outer)
            if np.all(ilo >= olo - 1e-9) and np.all(ihi <= ohi + 1e-9):
                d = float(np.linalg.norm(ihi - ilo))
                if d > 1e-6 and (best is None or d > best[0]): best = (d, inner, outer)
    return (best[1], best[2]) if best else (None, None)


def ray_hits(V, F, o, d):
    T = V[F]; v0 = T[:, 0]; e1 = T[:, 1] - v0; e2 = T[:, 2] - v0
    p = np.cross(np.broadcast_to(d, e2.shape), e2); det = (e1 * p).sum(1)
    ok = np.abs(det) > 1e-14
    inv = np.zeros_like(det); inv[ok] = 1.0 / det[ok]
    tv = o - v0
    u = (tv * p).sum(1) * inv
    q = np.cross(tv, e1)
    v = (d * q).sum(1) * inv
    t = (e2 * q).sum(1) * inv
    m = ok & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (t > 1e-12)
    idx = np.nonzero(m)[0]
    return t[m], idx


def crossings(t, idx, rof, ids):
    """merge coincident hits; returns [(t, [region, ...])]"""
    order = np.argsort(t); t = t[order]; idx = idx[order]
    out = []
    for ti, fi in zip(t, idx):
        rid = ids[rof[fi]]
        if out and abs(ti - out[-1][0]) <= COINC:
            if rid not in out[-1][1]: out[-1][1].append(rid)
        else:
            out.append((float(ti), [rid]))
    return out


def measure(A, fracs=(0.25, 0.5, 0.75), span=10.0):
    inner, outer = pick_interior(A)
    if inner is None: return None
    V, F = A['V'], A['F']; rof = A['rof']; ids = A['ids']
    ilo, ihi = _bbox_of(A, inner)
    ext = ihi - ilo; axis = int(np.argmax(ext))
    perps = [a for a in range(3) if a != axis]; pa = max(perps, key=lambda a: ext[a])
    ctr = (ilo + ihi) / 2
    stations = []
    for f in fracs:
        pos = float(ilo[axis] + f * ext[axis])
        o = ctr.copy(); o[axis] = pos; o[pa] -= span
        d = np.zeros(3); d[pa] = 1.0
        t, idx = ray_hits(V, F, o, d)
        cr = crossings(t, idx, rof, ids)
        pts = [o + x[0] * d for x in cr]
        # true normal thickness: from the first crossing, straight into the material along -n
        nm = []
        for kk in (0, len(cr) - 1):
            if kk < 0 or not len(cr): break
            hit_t = cr[kk][0]
            j = int(np.argmin(np.abs(t - hit_t)))
            tri = V[F[idx[j]]]; n = np.cross(tri[1] - tri[0], tri[2] - tri[0])
            ln = np.linalg.norm(n)
            if ln < 1e-16: continue
            n = n / ln
            if np.dot(n, d) > 0: n = -n
            p0 = o + hit_t * d - n * 1e-7
            tt, _ = ray_hits(V, F, p0, -n)
            if len(tt): nm.append(float(tt.min()) * 1000.0)
        ivs = []
        for k in range(0, len(cr) - 1, 2):
            a, b = k, k + 1
            ivs.append({'mm': (cr[b][0] - cr[a][0]) * 1000.0,
                        'from_region': cr[a][1][0], 'to_region': cr[b][1][0],
                        'from_surfaces': cr[a][1], 'to_surfaces': cr[b][1],
                        'a': pts[a].tolist(), 'b': pts[b].tolist()})
        stations.append({'frac': f, 'pos': pos, 'axis': 'xyz'[axis], 'perp': 'xyz'[pa],
                         'n_hits': int(len(t)), 'n_crossings': len(cr), 'intervals': ivs,
                         'wall_mm': min([x['mm'] for x in ivs]) if ivs else None,
                         'normal_mm': min(nm) if nm else None,
                         'coincident': sum(1 for c in cr if len(c[1]) > 1),
                         'ray': [pts[0].tolist(), pts[-1].tolist()] if pts else None})
    walls = [s['wall_mm'] for s in stations if s['wall_mm'] is not None]
    nws = [s['normal_mm'] for s in stations if s.get('normal_mm') is not None]
    return {'interior': inner, 'outer': outer, 'axis': 'xyz'[axis], 'perp': 'xyz'[pa],
            'inner_bbox': [ilo.tolist(), ihi.tolist()], 'stations': stations,
            'coincident_surfaces': sorted({r for s in stations for iv in s['intervals'] for r in iv['from_surfaces'] if len(iv['from_surfaces']) > 1}),
            'min_mm': min(walls) if walls else None, 'max_mm': max(walls) if walls else None,
            'mean_mm': (sum(walls) / len(walls)) if walls else None,
            'normal_min': min(nws) if nws else None, 'normal_mean': (sum(nws) / len(nws)) if nws else None, 'normal_max': max(nws) if nws else None}
