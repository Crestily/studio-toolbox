"""Members that extend along curves, bundle, merge and carry hard fissured relief. Numbers only.

walk(origin, direction, stages, pieces, seed) -> (pts, radii)
    Multi-stage extend. Each stage is dict(length, bend, bend_dir (deg about the heading), turn (deg of
    twist of the bend plane per piece), radius (end radius, linear within the stage), wobble).
bundle(pts, radii, count, spread, twist, share, vary, seed) -> list of members (pts, radii, phase)
    Many members laid along one curve. `spread` is a list of (t, offset in metres) so members start
    apart and merge; `twist` is turns over the whole length; `share` the radius share of each member.
member_field(P, members, blend, lobes, lobe_amp, relief) -> signed distance
    Smooth union of every member (blend = metres of fillet; small = creases), cross-section with
    `lobes` lobes, then fissure relief driven in each member's own (arc length, angle) coordinates.
fissure(u, v, ...) -> crack mask 0..1 from cell edges of a warped cell pattern, several scales,
    fine detail only inside the coarse cracks.
"""
import numpy as np
from scipy.spatial import cKDTree


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def walk(origin, direction, stages, pieces=8, seed=0.0, radius0=0.2):
    rng = np.random.default_rng(int(abs(seed) * 977 + 3))
    p = np.asarray(origin, float); h = _unit(np.asarray(direction, float)); r = float(radius0)
    pts, rad = [p.copy()], [r]
    for st in stages:
        L = float(st.get('length', 1.0)); n = int(st.get('pieces', pieces)); r1 = float(st.get('radius', r))
        bend = np.radians(float(st.get('bend', 0.0))) / n; ba = np.radians(float(st.get('bend_dir', 0.0)))
        turn = np.radians(float(st.get('turn', 0.0))); wob = float(st.get('wobble', 0.0))
        for k in range(n):
            ref = np.array([0, 0, 1.0]) if abs(h[2]) < 0.9 else np.array([1.0, 0, 0])
            e1 = _unit(np.cross(h, ref)); e2 = np.cross(h, e1)
            side = np.cos(ba) * e1 + np.sin(ba) * e2
            h = _unit(h + side * np.tan(bend) + (e1 * rng.normal() + e2 * rng.normal()) * wob)
            ba += turn
            p = p + h * L / n; r = r + (r1 - r) / (n - k)
            pts.append(p.copy()); rad.append(r)
    return np.array(pts), np.array(rad)


def _frames(pts):
    T = _unit(np.gradient(pts, axis=0))
    ref = np.array([0, 0, 1.0]) if abs(T[0, 2]) < 0.9 else np.array([1.0, 0, 0])
    b1 = _unit(np.cross(T[0], ref)); B1 = [b1]
    for i in range(1, len(T)):                       # rotation-minimising transport
        b = B1[-1] - T[i] * np.dot(B1[-1], T[i]); B1.append(_unit(b))
    B1 = np.array(B1); B2 = np.cross(T, B1)
    return T, B1, B2


def _interp(profile, t):
    pr = np.array(profile, float)
    return np.interp(t, pr[:, 0], pr[:, 1])


def bundle(pts, radii, count=7, spread=((0, 0.2), (1, 0.05)), twist=0.5, share=0.55, vary=0.2, seed=0.0,
           samples=40):
    """Lay `count` members along a curve. Offsets sit on a circle (plus a centre member when count is
    odd-ish) that rotates by `twist` turns, so members wind around each other."""
    rng = np.random.default_rng(int(abs(seed) * 977 + 11))
    pts = np.asarray(pts, float); radii = np.asarray(radii, float)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]; t = s / s[-1]
    tt = np.linspace(0, 1, samples)
    P = np.stack([np.interp(tt, t, pts[:, i]) for i in range(3)], 1); R = np.interp(tt, t, radii)
    T, B1, B2 = _frames(P)
    out = []
    for m in range(count):
        a0 = 2 * np.pi * (m + rng.normal(0, 0.15)) / count
        a = a0 + 2 * np.pi * twist * tt
        off = _interp(spread, tt) * (1 + rng.normal(0, vary))
        c = P + (np.cos(a)[:, None] * B1 + np.sin(a)[:, None] * B2) * off[:, None]
        r = R * share * (1 + rng.normal(0, vary * 0.5)) * (1 + 0.15 * np.sin(6 * tt + rng.uniform(0, 6)))
        out.append((c, r, rng.uniform(0, 6.28)))
    return out


def _hash2(ix, iy, seed):
    h = (ix * 374761393 + iy * 668265263 + int(seed) * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    a = (h & 0xFFFF) / 65535.0; b = ((h >> 16) & 0xFFFF) / 65535.0
    return a, b


def _worley_edge(u, v, seed):
    """F2 - F1 of a 2D cell pattern: zero on the cell edges, grows toward the cell centres."""
    iu = np.floor(u).astype(np.int64); iv = np.floor(v).astype(np.int64)
    f1 = np.full(u.shape, 9.0); f2 = np.full(u.shape, 9.0)
    for du in (-1, 0, 1):
        for dv in (-1, 0, 1):
            a, b = _hash2(iu + du, iv + dv, seed)
            d = np.hypot(iu + du + a - u, iv + dv + b - v)
            nf1 = np.minimum(f1, d); f2 = np.minimum(f2, np.maximum(f1, d)); f1 = nf1
    return f2 - f1


def fissure(u, v, scales=((0.30, 1.0, 5.0), (0.11, 0.45, 4.0), (0.04, 0.18, 3.0)), width=0.16, warp=0.35, seed=0.0):
    """Crack depth 0..1 at (u, v) in metres. scales = (cell size, amplitude, stretch along u). Cells are
    warped so cracks wander, fork and join instead of running in lines. Each finer scale only shows inside
    the coarser cracks, which puts high detail in the cracks themselves."""
    total = np.zeros(u.shape); gate = np.ones(u.shape); amp_sum = sum(s[1] for s in scales)
    for k, (cell, amp, stretch) in enumerate(scales):
        uu = u / (cell * stretch); vv = v / cell
        w = warp * np.sin(vv * 2.3 + uu * 1.7 + seed + k) ; w2 = warp * np.sin(uu * 2.9 - vv * 1.9 + 2 * seed + k)
        e = _worley_edge(uu + w, vv + w2, seed * 7 + k * 31)
        crack = 1.0 - np.clip(e / width, 0, 1); crack = crack * crack * (3 - 2 * crack)
        total += amp * crack * (gate if k else 1.0)
        gate = np.clip(gate * (0.35 + 0.65 * (1 - crack)) if False else (0.25 + 0.75 * crack), 0, 1)
    return np.clip(total / amp_sum, 0, 1)


class Members:
    def __init__(self, members, step=0.012):
        S, T, B1, B2, ID, ARC, R, PH = [], [], [], [], [], [], [], []
        for i, (c, r, ph) in enumerate(members):
            c = np.asarray(c, float); r = np.asarray(r, float)
            L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
            n = max(2, int(L[-1] / step)); ss = np.linspace(0, L[-1], n)
            cc = np.stack([np.interp(ss, L, c[:, k]) for k in range(3)], 1); rr = np.interp(ss, L, r)
            Tt, b1, b2 = _frames(cc)
            S.append(cc); T.append(Tt); B1.append(b1); B2.append(b2); ID.append(np.full(n, i)); ARC.append(ss)
            R.append(rr); PH.append(np.full(n, ph))
        self.S = np.concatenate(S); self.T = np.concatenate(T); self.B1 = np.concatenate(B1); self.B2 = np.concatenate(B2)
        self.ID = np.concatenate(ID); self.ARC = np.concatenate(ARC); self.R = np.concatenate(R); self.PH = np.concatenate(PH)
        self.tree = cKDTree(self.S)


def member_field(P, members, blend=0.03, lobes=0, lobe_amp=0.0, relief=None, k=14):
    """relief = dict(scales=..., depth=metres, width=, warp=, seed=) or None."""
    M = members if isinstance(members, Members) else Members(members)
    P = np.asarray(P, float)
    dist, idx = M.tree.query(P, k=k)
    D = np.empty_like(dist); TH = np.empty_like(dist)
    rel = P[:, None, :] - M.S[idx]
    d1 = np.einsum('nkc,nkc->nk', rel, M.B1[idx]); d2 = np.einsum('nkc,nkc->nk', rel, M.B2[idx])
    th = np.arctan2(d2, d1)
    rr = M.R[idx]
    if lobes:
        rr = rr * (1 + lobe_amp * np.cos(lobes * th + M.PH[idx] + 4.0 * M.ARC[idx]))
    D = dist - rr
    ids = M.ID[idx]
    # best sample per member, up to three members, then smooth union of those
    order = np.arange(len(P))
    taken = np.zeros_like(D, bool); best = []
    Dm = D.copy()
    for _ in range(3):
        j = np.argmin(np.where(taken, 1e9, Dm), axis=1)
        dj = Dm[order, j]; best.append((dj, idx[order, j], th[order, j]))
        same = ids == ids[order, j][:, None]; taken |= same
    d = best[0][0]
    for dj, _, _ in best[1:]:
        dj = np.where(dj > 5.0, 1e3, dj)
        h = np.clip(0.5 + 0.5 * (dj - d) / blend, 0, 1) if blend > 0 else (dj > d).astype(float)
        d = dj * (1 - h) + d * h - blend * h * (1 - h)
    if relief:
        near = np.abs(d) < relief.get('band', 3.0 * relief['depth'])
        if near.any():
            sel = np.where(near)[0]; j0 = best[0][1][sel]; th0 = best[0][2][sel]
            u = M.ARC[j0] + 3.1 * M.ID[j0]; v = th0 * M.R[j0].mean() * 1.0 + 0.0
            v = th0 * np.maximum(M.R[j0], 0.03)
            g_ = 1.0 + relief.get('grade', 0.0) * np.maximum(P[sel, 2], 0.0); u = u * g_; v = v * g_
            c = fissure(u, v, scales=relief.get('scales', ((0.30, 1.0, 5.0), (0.11, 0.45, 4.0), (0.04, 0.18, 3.0))),
                        width=relief.get('width', 0.16), warp=relief.get('warp', 0.35), seed=relief.get('seed', 0.0))
            d = d.copy(); d[sel] = d[sel] + relief['depth'] * c
    return d


def crack_at(P, members, relief):
    """Crack depth 0..1 at points, from the nearest member's own coordinates (for colour, no geometry)."""
    M = members if isinstance(members, Members) else Members(members)
    P = np.asarray(P, float); dist, j = M.tree.query(P)
    rel = P - M.S[j]; th = np.arctan2(np.einsum('nc,nc->n', rel, M.B2[j]), np.einsum('nc,nc->n', rel, M.B1[j]))
    u = M.ARC[j] + 3.1 * M.ID[j]; v = th * np.maximum(M.R[j], 0.03)
    g_ = 1.0 + relief.get('grade', 0.0) * np.maximum(P[:, 2], 0.0); u = u * g_; v = v * g_
    return fissure(u, v, scales=relief.get('scales'), width=relief.get('width', 0.16), warp=relief.get('warp', 0.35), seed=relief.get('seed', 0.0))


def crack_colour(members, relief, plate=((0.46, 0.38, 0.30), (0.62, 0.55, 0.45)), crack=(0.12, 0.09, 0.07),
                 moss=(0.30, 0.38, 0.16), moss_amount=0.35, scale=0.9):
    """A paint rule function: dark in cracks, plates varying between two tones, moss on up-facing, low, damp parts."""
    def fn(V, N, C, mask):
        C = C.copy(); idx = np.where(mask)[0]
        if not len(idx): return C
        c = crack_at(V[idx], members, relief)
        t = 0.5 + 0.5 * np.sin(V[idx, 0] * 11 + V[idx, 2] * 5) * np.sin(V[idx, 1] * 9 - V[idx, 2] * 7)
        base = np.array(plate[0])[None] * (1 - t[:, None]) + np.array(plate[1])[None] * t[:, None]
        col = base * (1 - c[:, None]) + np.array(crack)[None] * c[:, None]
        m = np.clip(N[idx, 2], 0, 1) * np.exp(-V[idx, 2] / scale) * (0.5 + 0.5 * np.sin(V[idx, 0] * 17 + V[idx, 1] * 13)) * (1 - c)
        m = np.clip(m * moss_amount * 3, 0, 1)
        col = col * (1 - m[:, None]) + np.array(moss)[None] * m[:, None]
        C[idx] = col; return C
    return fn
