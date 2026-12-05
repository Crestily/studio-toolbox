"""A leaf primitive and a placement rule that works on ANY branching structure, not on one tree.

The primitive is a parameterised blade: a lanceolate outline w(u) with a folded midrib, built from three stations and two
halves so a leaf is EIGHT TRIANGLES, and transformed by a frame the caller supplies. The placement rule walks the paths of
a chosen set of branch kinds at a declared spacing, sets each leaf's azimuth by golden-angle phyllotaxis around its own
shoot, and orients the blade by a LIGHT-AND-OUTWARD rule rather than by any fixed world direction: the normal is a blend
of world up and the leaf's own radial direction away from the shoot, so a leaf on a horizontal shoot and a leaf on a
vertical one do not end up in the same plane, and no view is the one the leaves were built for.

Nothing here knows what a tree is. It takes node positions, paths and radii, which any branching structure has.
"""
import numpy as np

GOLDEN = np.radians(137.507764)


def blade(length=1.0, width=0.42, fold=0.25, stations=(0.0, 0.5, 1.0)):
    """Template blade in local coordinates: +x along the blade, +y across it, +z out of its face."""
    V, F = [], []
    us = np.asarray(stations, float)
    w = 0.5 * width * np.sin(np.pi * us) ** 0.6           # lanceolate: pointed at both ends
    for u, ww in zip(us, w):
        V.append([u * length, -ww, 0.0])
        V.append([u * length, 0.0, fold * ww])            # midrib raised
        V.append([u * length, ww, 0.0])
    V = np.asarray(V, float)
    for i in range(len(us) - 1):
        a = 3 * i; b = 3 * (i + 1)
        for (p, q) in ((0, 1), (1, 2)):                   # left half, then right half
            F.append([a + p, b + p, b + q])
            F.append([a + p, b + q, a + q])
    return V, np.asarray(F, int)


def frame(axis, normal):
    """Orthonormal frame: x along the blade, z its normal, y = z cross x."""
    x = np.asarray(axis, float); x = x / max(1e-9, np.linalg.norm(x))
    z = np.asarray(normal, float)
    z = z - x * float(np.dot(z, x))
    z = z / max(1e-9, np.linalg.norm(z))
    y = np.cross(z, x)
    return np.stack([x, y, z], 1)


def place_leaves(net, kinds=('twig', 'fine'), per_metre=6.0, start_frac=0.25, size=0.09, size_spread=0.25,
                 up_weight=0.55, out_weight=0.45, droop=0.25, seed=7, max_leaves=None, cluster=3, petiole_deg=65.0):
    """Walk the chosen kinds' paths and put leaves on them.

    azimuth: golden-angle phyllotaxis around the shoot, so successive leaves never sit above one another.
    normal:  normalize(up_weight * world_up + out_weight * radial_out), then tilted away from the shoot by `droop` so the
             blade hangs slightly instead of standing at attention.
    returns (V, F, info) with info: leaves, triangles, length walked, mean |normal.z| (how much the leaves face up).
    """
    rng = np.random.default_rng(seed)
    Vt, Ft = blade()
    Vs, Fs, nrm = [], [], []
    walked = 0.0
    planted = 0.0
    n = 0
    for b, br in enumerate(net.branches):
        if net.kind[b] not in kinds:
            continue
        path = br['path']
        if len(path) < 2:
            # A SHORT SHOOT HAS NO LENGTH AND STILL CARRIES LEAVES. A one-node branch is a spur, and on a real tree the
            # spurs are where the leaves cluster; walking arc length would give them nothing. They get a declared cluster
            # at their own node instead, at the same phyllotaxis.
            p0 = np.asarray(net.P[path[0]], float)
            for k in range(int(cluster)):
                az = k * GOLDEN + b * 0.7
                ref = np.array([1.0, 0.0, 0.0])
                e1 = np.cross(np.array([0.0, 0.0, 1.0]), ref); e1 /= max(1e-9, np.linalg.norm(e1))
                e2 = np.cross(np.array([0.0, 0.0, 1.0]), e1)
                radial = np.cos(az) * e1 + np.sin(az) * e2
                up = np.array([0.0, 0.0, 1.0])
                nv = up_weight * up + out_weight * radial
                nv = nv / max(1e-9, np.linalg.norm(nv))
                axis = 0.75 * radial - droop * up
                axis = axis / max(1e-9, np.linalg.norm(axis))
                M = frame(axis, nv)
                sc = size * (1.0 + size_spread * (rng.random() - 0.5))
                Vs.append(Vt @ M.T * sc + p0)
                Fs.append(Ft + 9 * n)
                nrm.append(M[:, 2])
                n += 1
            continue
        Q = np.asarray(net.P[path], float)
        seg = np.linalg.norm(np.diff(Q, axis=0), axis=1)
        s = np.concatenate([[0.0], np.cumsum(seg)])
        L = float(s[-1])
        if L <= 1e-6:
            continue
        walked += L
        s0 = start_frac * L
        planted += max(0.0, L - s0)
        ss = np.arange(s0, L, 1.0 / max(1e-6, per_metre))
        for k, si in enumerate(ss):
            i = int(np.clip(np.searchsorted(s, si) - 1, 0, len(Q) - 2))
            t = float((si - s[i]) / max(1e-9, seg[i]))
            p = Q[i] * (1 - t) + Q[i + 1] * t
            tang = Q[i + 1] - Q[i]
            tang = tang / max(1e-9, np.linalg.norm(tang))
            az = k * GOLDEN + b * 0.7
            # a vector perpendicular to the shoot, at this leaf's azimuth
            ref = np.array([0.0, 0.0, 1.0]) if abs(tang[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
            e1 = np.cross(tang, ref); e1 /= max(1e-9, np.linalg.norm(e1))
            e2 = np.cross(tang, e1)
            radial = np.cos(az) * e1 + np.sin(az) * e2
            up = np.array([0.0, 0.0, 1.0])
            nv = up_weight * up + out_weight * radial
            nv = nv / max(1e-9, np.linalg.norm(nv))
            # THE BLADE MUST LEAVE THE SHOOT, NOT LIE ALONG IT. Weighting the blade axis mostly on the tangent put the
            # leaf flat against its twig and the leaves fused into a sausage (p99): a placement law, not a count. The
            # angle from the shoot is now declared in degrees, so 0 is flat against the twig and 90 is straight out.
            _pt = np.radians(petiole_deg)
            axis = np.cos(_pt) * tang + np.sin(_pt) * radial - droop * up
            axis = axis / max(1e-9, np.linalg.norm(axis))
            M = frame(axis, nv)
            sc = size * (1.0 + size_spread * (rng.random() - 0.5))
            Vs.append(Vt @ M.T * sc + p)
            Fs.append(Ft + 9 * n)
            nrm.append(M[:, 2])
            n += 1
            if max_leaves and n >= max_leaves:
                break
        if max_leaves and n >= max_leaves:
            break
    if not n:
        return np.zeros((0, 3)), np.zeros((0, 3), int), dict(leaves=0, triangles=0, walked=walked)
    V = np.vstack(Vs); F = np.vstack(Fs); N = np.asarray(nrm)
    # COST IN THE UNITS THE LEAF LAYER IS BOUGHT IN: how much shoot it was offered, how much it used, how much blade
    # area it produced, and the leaf area index that follows once a caller supplies the crown's footprint. A density is
    # not a count: 150 per metre of shoot is one leaf every 6.7 mm, and saying so is the point.
    _a = V[F[:, 0]]; _b = V[F[:, 1]]; _c = V[F[:, 2]]
    _area = 0.5 * float(np.linalg.norm(np.cross(_b - _a, _c - _a), axis=1).sum())
    info = dict(leaves=n, triangles=int(len(F)), walked=round(walked, 1), planted_m=round(planted, 1),
                spacing_mm=round(1000.0 * planted / max(1, n), 1), petiole_deg=petiole_deg, blade_area_m2=round(_area / n, 6),
                leaf_area_m2=round(_area, 2), size_m=size,
                mean_abs_nz=round(float(np.abs(N[:, 2]).mean()), 3),
                normal_elev_deg=[round(float(np.degrees(np.arcsin(np.clip(v, -1, 1)))), 1) for v in np.percentile(N[:, 2], [10, 50, 90])])
    return V, F, info
