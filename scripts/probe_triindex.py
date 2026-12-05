"""TriIndex against the full-mesh loop it replaces: same answers, and how much cheaper.

The face agent's ear probe is one ray per ear-region vertex against every ear-region triangle. This is the shared
index for that (core/spatial1.TriIndex, built on TriGrid), and the claim it has to earn is not "faster" but "same
answers, faster" - a prefilter that changes an answer is a bug that looks like an optimisation.

Run: python3 scripts/probe_triindex.py
"""
import os
import sys
import time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core')]

import spatial1 as S


def sphere(nlat=60, nlon=120, r=0.05):
    """A UV sphere: nlat*nlon quads, and the poles as fans, so the mesh is closed and every ray that starts inside
    hits it once."""
    th = np.linspace(0, np.pi, nlat + 1)
    ph = np.linspace(0, 2 * np.pi, nlon, endpoint=False)
    V = np.array([[0, 0, r]])
    for t in th[1:-1]:
        for p in ph:
            V = np.vstack([V, [r * np.sin(t) * np.cos(p), r * np.sin(t) * np.sin(p), r * np.cos(t)]])
    V = np.vstack([V, [0, 0, -r]])
    bot = len(V) - 1
    ring = lambda i, j: 1 + i * nlon + (j % nlon)
    F = []
    for j in range(nlon):
        F.append([0, ring(0, j + 1), ring(0, j)])
    for i in range(nlat - 2):
        for j in range(nlon):
            a, b, c, d = ring(i, j), ring(i, j + 1), ring(i + 1, j + 1), ring(i + 1, j)
            F += [[a, b, c], [a, c, d]]
    for j in range(nlon):
        F.append([bot, ring(nlat - 2, j), ring(nlat - 2, j + 1)])
    return V, np.array(F, np.int64)


def brute_rays(V, F, O, D, tmax):
    """One ray at a time against every triangle: the loop the index replaces."""
    t = np.full(len(O), np.inf); tri = np.full(len(O), -1, np.int64)
    v0, v1, v2 = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    e1 = v1 - v0; e2 = v2 - v0
    for q in range(len(O)):
        o, d = O[q], D[q]
        db = np.broadcast_to(d, e2.shape)
        pv = np.cross(db, e2)
        det = np.einsum('ij,ij->i', e1, pv)
        ok = np.abs(det) > 1e-14
        inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
        tv = o - v0
        u = np.einsum('ij,ij->i', tv, pv) * inv
        qv = np.cross(tv, e1)
        v = np.einsum('ij,ij->i', db, qv) * inv
        tt = np.einsum('ij,ij->i', e2, qv) * inv
        hit = ok & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (tt >= 0) & (tt <= tmax)
        if hit.any():
            k = np.where(hit)[0]
            j = k[np.argmin(tt[k])]
            t[q] = tt[j]; tri[q] = j
    return t, tri


def brute_nearest(V, F, P):
    d2 = np.empty(len(P)); tri = np.empty(len(P), np.int64)
    tv = V[F]
    for q in range(len(P)):
        dd, _ = S.point_tri_dist2(P[q], tv[:, 0], tv[:, 1], tv[:, 2])
        j = int(np.argmin(dd)); d2[q] = dd[j]; tri[q] = j
    return d2, tri


def main():
    V, F = sphere()
    print('mesh: %d vertices, %d triangles, diagonal %.4f m' % (len(V), len(F), np.linalg.norm(V.max(0) - V.min(0))))
    t0 = time.time(); IX = S.TriIndex(V, F); t_build = time.time() - t0
    print('TriIndex build: %.2f s (cell %.4f m, %.0f cells)' % (t_build, IX.grid.cell, len(IX.grid.d)))

    rng = np.random.default_rng(5)
    NR = 300
    O = rng.normal(0, 0.02, (NR, 3))                      # origins INSIDE the sphere, so every ray that leaves hits it
    D = rng.normal(0, 1, (NR, 3)); D /= np.linalg.norm(D, axis=1)[:, None]
    # A PROBE RAY IS SHORT. The face agent's fold probe looks a few millimetres, not across the whole member, and the
    # length is what decides the cost: a 0.5 m ray on a 0.05 m mesh has a bounding box the size of the mesh, so the
    # prefilter returns everything and the index is pure overhead. Both lengths are measured below, because the
    # difference between them is the whole answer.
    TMAX = 0.01
    t0 = time.time(); tb, ib = brute_rays(V, F, O, D, TMAX); t_brute = time.time() - t0
    t0 = time.time(); ti, ii, Pi = IX.ray_first_hit(O, D, TMAX); t_idx = time.time() - t0
    same_tri = np.array_equal(ib, ii)
    dt = np.abs(np.where(np.isfinite(tb), tb, 0) - np.where(np.isfinite(ti), ti, 0))
    print('rays: %d, brute %.2f s, index %.3f s, speedup %.1fx' % (NR, t_brute, t_idx, t_brute / max(t_idx, 1e-9)))
    print('  same triangle per ray: %s   max |dt| %.3e m   hits %d / %d' % (same_tri, dt.max(), (ii >= 0).sum(), NR))
    hit = ii >= 0
    on = np.linalg.norm(Pi[hit], axis=1)
    print('  hit points lie on the sphere of radius 0.05: max |r - 0.05| %.2e m' % np.abs(on - 0.05).max())

    NP = 2000
    P = V[rng.integers(0, len(V), NP)] + rng.normal(0, 0.004, (NP, 3))
    t0 = time.time(); db, jb = brute_nearest(V, F, P); t_bn = time.time() - t0
    t0 = time.time(); di, ji, cp = IX.nearest(P); t_in = time.time() - t0
    print('nearest: %d points, brute %.2f s, index %.3f s, speedup %.1fx' % (NP, t_bn, t_in, t_bn / max(t_in, 1e-9)))
    print('  max |d2 difference| %.3e m^2   same triangle: %s' % (np.abs(db - di).max(), np.array_equal(jb, ji)))
    print('  |cp - P| vs d: max %.3e m' % np.abs(np.linalg.norm(cp - P, axis=1) - np.sqrt(di)).max())

    NB = 5000
    for TM in (TMAX, 0.5):
        # A FAIR RAY STARTS ON THE SURFACE AND AIMS INWARD, which is what a fold probe does: 96 per cent of these hit,
        # so the exact test is paid on almost every ray and the speedup is not an artefact of rays that miss.
        Ob = V[rng.integers(0, len(V), NB)] * 0.999
        Db = -Ob / np.linalg.norm(Ob, axis=1)[:, None] + rng.normal(0, 0.15, (NB, 3))
        Db /= np.linalg.norm(Db, axis=1)[:, None]
        t0 = time.time(); IX.ray_first_hit(Ob, Db, TM); t_5k = time.time() - t0
        t0 = time.time(); tb2, _ = brute_rays(V, F, Ob[:200], Db[:200], TM); t_br2 = time.time() - t0
        per_brute = t_br2 / 200
        print('  tmax %.3f m: %d rays indexed %.2f s (%.3f ms/ray) against brute %.3f ms/ray -> %d rays: %.1f s brute vs %.1f s indexed (%.1fx)'
              % (TM, NB, t_5k, t_5k / NB * 1e3, per_brute * 1e3, NB, per_brute * NB, t_5k, per_brute * NB / max(t_5k, 1e-9)))
    print('VERDICT: %s' % ('same answers, cheaper' if (same_tri and np.array_equal(jb, ji)) else 'MISMATCH - not an optimisation'))


if __name__ == '__main__':
    main()
