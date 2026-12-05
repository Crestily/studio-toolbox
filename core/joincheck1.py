"""JOIN QUALITY on two raw implicit fields: does a crossing curve exist, how many grids see it, and at what angle.

The crossing of two forms IS the connection (parent, 10:10). This measures the quality of that join, not a defect.
Takes any two callables phi_a(P), phi_b(P) (P is (n,3), negative inside) and a station band; no mesh, no object name.
Per station grid h: bisect y on A's raw surface (only stations where A is inside at y=0 and outside at ytop are VALID),
evaluate phi_b there, signed = phi_b/|grad phi_b|. Reports, per grid: valid stations, min|d|, SIGN FLIPS between valid
neighbours (a crossing curve gives a count ~ 1/h), and the crossing angle psi = acute angle between the two surface tangent
planes (folded to 0-90), and nu = the UNFOLDED angle between the two OUTWARD normals (0 = smooth internal tangency,
180 = antiparallel crevice, as external touching), both from the normals at stations next to a flip (median), None if no flip.
The fold loses which side: psi 43.2 can be nu 43.2 (shallow overlap, smooth) or nu 136.8 (deep crevice).
Depth is NOT measured here (see LOG_skinning.md named gap).
"""
import numpy as np


def grad(g, P, eps=2e-4):
    o = np.zeros_like(P)
    for k in range(3):
        d = np.zeros(3); d[k] = eps
        o[:, k] = (np.asarray(g(P + d)).ravel() - np.asarray(g(P - d)).ravel()) / (2 * eps)
    return o


def surf(ga, G2, ytop):
    lo = np.zeros(len(G2)); hi = np.full(len(G2), ytop)
    for _ in range(45):
        mid = 0.5 * (lo + hi)
        ins = np.asarray(ga(np.c_[G2[:, 0], mid, G2[:, 1]])).ravel() < 0
        lo = np.where(ins, mid, lo); hi = np.where(ins, hi, mid)
    return 0.5 * (lo + hi)


def join_report(fa, fb, band, grids, ytop):
    X0, X1, Z0, Z1 = band
    rows = []
    for h in grids:
        XS = np.arange(X0, X1 + 1e-12, h); ZS = np.arange(Z0, Z1 + 1e-12, h)
        G2 = np.array([(x, z) for x in XS for z in ZS])
        ok = (np.asarray(fa(np.c_[G2[:, 0], np.zeros(len(G2)), G2[:, 1]])).ravel() < 0) & \
             (np.asarray(fa(np.c_[G2[:, 0], np.full(len(G2), ytop), G2[:, 1]])).ravel() > 0)
        if not ok.any():
            rows.append(dict(h=h, valid=0, mind=None, flips=0, psi=None, nu=None, nu_pctl=None, frac_nu_gt120=None)); continue
        y = surf(fa, G2, ytop); P = np.c_[G2[:, 0], y, G2[:, 1]]
        gb = grad(fb, P); ga = grad(fa, P)
        sd = np.asarray(fb(P)).ravel() / np.maximum(np.linalg.norm(gb, axis=1), 1e-12)
        neg = (sd < 0).reshape(len(XS), len(ZS)); okm = ok.reshape(len(XS), len(ZS))
        pairs = []
        for (i0, j0, i1, j1) in ((slice(1, None), slice(None), slice(None, -1), slice(None)),
                                 (slice(None), slice(1, None), slice(None), slice(None, -1))):
            m = okm[i0, j0] & okm[i1, j1] & (neg[i0, j0] != neg[i1, j1])
            ia = np.argwhere(m)
            for a, b in ia:
                if i0 == slice(1, None) and j0 == slice(None):
                    pairs += [(a + 1) * len(ZS) + b, a * len(ZS) + b]
                else:
                    pairs += [a * len(ZS) + b + 1, a * len(ZS) + b]
        flips = len(pairs) // 2
        psi = None; nu = None; pc = None; f120 = None
        if pairs:
            idx = np.unique(pairs)
            na = ga[idx] / np.linalg.norm(ga[idx], axis=1)[:, None]
            nb = gb[idx] / np.linalg.norm(gb[idx], axis=1)[:, None]
            cs = np.clip((na * nb).sum(1), -1, 1)
            psi = float(np.degrees(np.median(np.arccos(np.abs(cs)))))
            nu = float(np.degrees(np.median(np.arccos(cs))))
            nua = np.degrees(np.arccos(cs)); pc = np.percentile(nua, [5, 25, 50, 75, 95]).round(1).tolist(); f120 = round(float((nua > 120).mean()), 3)
        rows.append(dict(h=h, valid=int(ok.sum()), mind=1000 * float(np.abs(sd[ok]).min()), flips=flips, psi=psi, nu=nu, nu_pctl=pc, frac_nu_gt120=f120))
    return rows


def classify(rows):
    """Three-way verdict. SEPARATED: no flip on any grid. UNRESOLVED: flips on fewer than TWO grids (a crossing smaller than ~the station
    spacing is invisible whatever its angle; the bound is a LENGTH, not a psi). CROSSING: flips on the two finest grids, never falling with
    refinement. Only CROSSING passes. UNRESOLVED MEANS REFINE THE GRID AND ASK AGAIN, NEVER 'SEPARATED' (one sweep cell, r 50 mm psi 5, reads UNRESOLVED on a genuine crossing: lattice alignment). Returns (verdict, psi_spread_over_flip_grids or None); the spread is reported, not asserted."""
    fl = [q['flips'] for q in rows]
    ps = [q['psi'] for q in rows if q['psi'] is not None]
    if sum(fl) == 0:
        return 'SEPARATED', None
    if fl[-1] == 0 or fl[-2] == 0 or any(b < a for a, b in zip(fl, fl[1:])):
        return 'UNRESOLVED', None
    return 'CROSSING', max(ps) - min(ps)


def spheres(r, D):
    ca = np.array([-D / 2, 0, 0.]); cb = np.array([D / 2, 0, 0.])
    return (lambda P: np.linalg.norm(P - ca, axis=1) - r), (lambda P: np.linalg.norm(P - cb, axis=1) - r)


def psi_exact(r, D):
    return float(np.degrees(np.arccos(abs(1 - D * D / (2 * r * r)))))
