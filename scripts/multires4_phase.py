"""multires4_phase: the L6 carrier's residual, SEPARATED - amplitude or phase - and then evaluated where it lives.

Run: python3 scripts/multires4_phase.py
Unit-free: every length is a model unit, every number a ratio or a count.

THE QUESTION THIS ANSWERS, and the wrong answer it rules out first. A residual of 0.151 with correlation 0.994 looks like a
PHASE shift, because a shift of phi keeps the shape and drops the cosine to cos(phi). It is not a shift, and the algebra says
so before any fit runs: a pure shift with the amplitude kept forces rel = sqrt(2 - 2*corr) exactly, which is 0.110 at
corr 0.994. The measured 0.151 is 38 per cent above what any pure shift could produce at that correlation. The mirror error
is to read a high corr as "the detail is there, it has just moved": correlation is the COSINE, so a pure scale leaves it at
exactly 1.000 by construction and it is blind to amplitude.

THE SECOND TRAP, named so it is not sprung twice. corr(residual, band) after a least-squares scale is 1.3e-15 - zero BY
CONSTRUCTION, because the scale was fitted against the band. A test the construction decides cannot discriminate, so it is
printed here as a construction check and is not evidence about the carrier.

THE MEASUREMENT. The band A sin(kx)cos(ky) shifts into four product terms, so the fit uses all four (a two-term fit can only
hold a shift along x); the amplitude is then re-solved at each trial shift, and what neither the amplitude nor the shift
explains is reported separately. Then the same question is asked LOCALLY: the mesh is not uniform, so the kernel is evaluated
at each region's own spacing and compared with the amplitude measured there.
"""
import importlib.util
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), HERE]

import numpy as np
import multires1 as MR
import subdiv1 as SD


def _mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


CH = _mod('subdiv1_chain', os.path.join(HERE, 'subdiv1_chain.py'))
M2 = _mod('multires2_chain', os.path.join(HERE, 'multires2_chain.py'))
M4 = _mod('multires4_level3', os.path.join(HERE, 'multires4_level3.py'))

WL3, A3 = M4.WL3, M4.A3
K = 2 * np.pi / WL3
N = 400000


def band(P):
    return A3 * np.sin(K * P[:, 0]) * np.cos(K * P[:, 1])


def basis(P):
    """The four products a shift of the band can mix: sin/cos in x times sin/cos in y."""
    sx, cx = np.sin(K * P[:, 0]), np.cos(K * P[:, 0])
    sy, cy = np.sin(K * P[:, 1]), np.cos(K * P[:, 1])
    return np.stack([sx * cy, cx * cy, sx * sy, cx * sy], axis=1) * A3


def main():
    t_all = time.time()
    V, Q, _ = SD.cage_from_patches(CH.build_patches(), m=CH.M_CAGE)
    print('level  samples/wl  rel    corr   amplitude  shift (wavelengths)   rel after amplitude  rel with amplitude forced to 1')
    rows = {}
    for L in (4, 5, 6):
        Vt, Ft = MR.base(V, Q, L)
        e = M2.mean_edge(Vt, Ft)['mean']
        rng = np.random.default_rng(11)
        P, W, fi = M2.sample_surface(Vt, Ft, N, rng)
        true = band(P)
        d = band(Vt)
        interp = W[0] * d[Ft[fi, 0]] + W[1] * d[Ft[fi, 1]] + W[2] * d[Ft[fi, 2]]
        s = MR.survival(true, interp)
        B = basis(P)
        c, *_ = np.linalg.lstsq(B, interp, rcond=None)
        # a*band(x - dx, y - dy) expands to a[cos(k dx) sin kx cos ky - sin(k dx) cos kx cos ky + cos(k dy) sin kx sin ky
        #                                - sin(k dy) sin kx cos ky]
        dx = np.arctan2(-c[1], c[0]) / K
        dy = np.arctan2(c[2], c[0]) / K

        def at(dx_, dy_):
            t = A3 * np.sin(K * (P[:, 0] - dx_)) * np.cos(K * (P[:, 1] - dy_))
            a = float((interp * t).sum() / (t * t).sum())
            return a, float(np.linalg.norm(interp - a * t) / np.linalg.norm(true)), \
                float(np.linalg.norm(interp - t) / np.linalg.norm(true))

        best = (1e9, 0.0, 0.0, 0.0, 0.0)
        for sx in (dx, 0.0):
            for sy in (dy, 0.0):
                gx, gy, step = sx, sy, WL3 / 32.0
                a, r1, r1f = at(gx, gy)
                while step > WL3 * 1e-4:
                    moved = False
                    for cx_, cy_ in ((gx + step, gy), (gx - step, gy), (gx, gy + step), (gx, gy - step)):
                        ab, rb, rbf = at(cx_, cy_)
                        if rb < r1:
                            gx, gy, a, r1, r1f, moved = cx_, cy_, ab, rb, rbf, True
                    if not moved:
                        step *= 0.5
                if r1 < best[0]:
                    best = (r1, gx, gy, a, r1f)
        r1, gx, gy, a, r1f = best
        rows[L] = (Vt, Ft, e, s, interp, true, P, fi, c, a, gx, gy, r1, r1f)
        print('L%-5d %10.2f  %6.3f %6.3f  %9.3f  (%+.4f, %+.4f)  %20.3f  %28.3f'
              % (L, WL3 / e, s['rel'], s['corr'], a, gx / WL3, gy / WL3, r1, r1f), flush=True)
    print('')

    # the algebra that rules the phase reading out, stated as a number rather than a fit
    L = 6
    Vt, Ft, e, s, interp, true, P, fi, c, a, gx, gy, r1, r1f = rows[L]
    print('THE IDENTITY: a pure shift with the amplitude kept forces rel = sqrt(2 - 2*corr) = %.3f at corr %.3f; measured rel %.3f'
          % (np.sqrt(max(2 - 2 * s['corr'], 0)), s['corr'], s['rel']))
    print('THE SHIFT TERMS at L%d, as a fraction of the in-phase term: %.1e and %.1e  (%.4f and %.4f of a mean edge)'
          % (L, abs(c[1] / c[0]), abs(c[3] / c[0]), abs(c[1] / c[0]) / K / e, abs(c[3] / c[0]) / K / e))
    need = (2 / K) * np.arcsin(min(s['rel'] / 2, 1.0))
    print('A SHIFT THAT WOULD produce rel %.3f with the amplitude kept is %.4f wavelength = %.2f mean edges, %.0fx the shift measured'
          % (s['rel'], need / WL3, need / e, need / max(abs(gx) + abs(gy), 1e-12)))
    print('')

    # ---- the same question asked LOCALLY: a global number on a non-uniform mesh is a mixture
    E = np.stack([np.linalg.norm(Vt[Ft[:, 1]] - Vt[Ft[:, 0]], axis=1),
                  np.linalg.norm(Vt[Ft[:, 2]] - Vt[Ft[:, 1]], axis=1),
                  np.linalg.norm(Vt[Ft[:, 0]] - Vt[Ft[:, 2]], axis=1)], axis=1).mean(axis=1)
    h = E[fi]
    alpha = float((interp * true).sum() / (true * true).sum())
    r = interp - alpha * true
    print('LOCAL KERNEL at L%d. Face mean edge spans %.5f to %.5f (%.2fx); the area-weighted samples that carry the surface span'
          % (L, E.min(), E.max(), E.max() / E.min()))
    print('  across faces that is %.2f to %.2f samples per wavelength; area-weighted, the middle half of the surface sits between'
          % (WL3 / h.max(), WL3 / h.min()))
    print('  %.2f and %.2f, which is why one global number cannot describe it.' % (WL3 / np.quantile(h, 0.75), WL3 / np.quantile(h, 0.25)))
    print('  corr(residual, band) = %.1e - ZERO BY CONSTRUCTION, printed as a construction check, not as evidence.'
          % float((r * true).sum() / (np.linalg.norm(r) * np.linalg.norm(true))))
    print('  bin  samples   mean edge  samples/wl  measured amp  kernel there  rel in bin  rel after LOCAL amp')
    qs = np.quantile(h, [0, 0.25, 0.5, 0.75, 1.0])
    aloc = np.empty_like(true)
    for b in range(4):
        m = (h >= qs[b]) & ((h <= qs[b + 1]) if b == 3 else (h < qs[b + 1]))
        tb, ib, hb = true[m], interp[m], h[m].mean()
        ab = float((ib * tb).sum() / (tb * tb).sum())
        aloc[m] = ab * tb
        kern = M2.kernel(WL3 / hb)
        print('  %-4d %-9d %9.5f  %10.2f  %12.3f  %12s  %10.3f  %20.3f'
              % (b + 1, int(m.sum()), hb, WL3 / hb, ab, ('%.3f' % kern) if kern is not None else 'below',
                 float(np.linalg.norm(ib - tb) / np.linalg.norm(tb)),
                 float(np.linalg.norm(ib - ab * tb) / np.linalg.norm(tb))), flush=True)
    print('  rel with the amplitude allowed to vary by region: %.3f  (against %.3f with one global scale)'
          % (float(np.linalg.norm(interp - aloc) / np.linalg.norm(true)), float(np.linalg.norm(r) / np.linalg.norm(true))))
    print('')
    print('total %.2f s' % (time.time() - t_all))


if __name__ == '__main__':
    main()
