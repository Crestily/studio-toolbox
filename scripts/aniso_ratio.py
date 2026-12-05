#!/usr/bin/env python3
"""THE NUMBER THAT SEPARATES AN ANISOTROPIC SURFACE FROM STACKED OCTAVES: the measured ratio of feature wavelength
along the two principal directions, against the ratio that was specified.

WHY THIS IS THE TEST. An isotropic engine can be made to look multi-scale by summing octaves at several wavelengths -
every octave's spectrum is a circle, so the surface has the same wavelength in every direction and the measured ratio
stays at 1 however many octaves are added. A surface that varies at different rates in two directions on the SAME
patch cannot be produced that way: it needs a metric, two lengths per octave, and the ratio must track the spec.

WHAT IS MEASURED, and it is measured on the GEOMETRY, not on the field function that made it: the patch is a triangle
mesh, the operator displaces its vertices along the normal, and the height field is read back out of the mesh vertices
and Fourier transformed. The wavelength along an axis is the peak of the axis-integrated power spectrum, refined
parabolically in log power; the autocorrelation's first minimum is reported beside it as an independent estimate.

NOT MEASURED YET, and deliberately absent from the table: a metric rotated inside the patch (angle=30). The engine
supports it, but this instrument measures along the PATCH axes, so a rotated ellipse reads as a projection of itself -
it returned 1.31 for a specified 2.00 and that number is the instrument's frame, not the engine. The fix is to resample
the height field into the metric's own frame before the transform, and until that is done the rotated case is unmeasured.

usage: python3 scripts/aniso_ratio.py [--out DIR]
"""
import argparse, hashlib, json, os, sys
import numpy as np
sys.path[:0] = ['core']
import aniso1

L = 160.0          # patch side, mm
DX = 0.5           # vertex spacing, mm
AMP = 0.6          # peak normal displacement of the first octave, mm


def patch():
    n = int(round(L / DX)) + 1
    g = np.linspace(-L / 2, L / 2, n)
    X, Y = np.meshgrid(g, g, indexing='ij')
    V = np.stack([X.ravel(), Y.ravel(), np.zeros(X.size)], 1)
    idx = np.arange(n * n).reshape(n, n)
    a = idx[:-1, :-1].ravel(); b = idx[1:, :-1].ravel(); c = idx[1:, 1:].ravel(); d = idx[:-1, 1:].ravel()
    F = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
    return V, F, n


def apply(V, F, op):
    R = aniso1.Region(center=(0, 0, 0), axes=np.eye(3), radii=(2 * L, 2 * L, 1.0), profile='flat')   # weight 1 everywhere on the patch
    return aniso1.deform(V, F, [(R, op)], mode='add')


def height(V, n):
    z = V[:, 2].reshape(n, n).astype(float)
    yy, xx = np.mgrid[0:n, 0:n]
    A = np.stack([np.ones(n * n), xx.ravel(), yy.ravel()], 1)
    co, *_ = np.linalg.lstsq(A, z.ravel(), rcond=None)
    return z - (A @ co).reshape(n, n)


def axis_spectrum(h, axis, band=3, sm=5):
    """peak wavelength along `axis`: power integrated over the narrow band of the other axis, smoothed, searched between
    two vertices (2*DX) and half the patch. The rfft2 first axis is FULL length, so it is halved here - without that the
    negative frequencies alias back in and the peak lands on the vertex spacing, which is exactly what a first draft of
    this script reported."""
    n = h.shape[0]
    P = np.abs(np.fft.rfft2(h)) ** 2
    S = (P[:n // 2, :band + 1].sum(1) if axis == 0 else P[:band + 1, :].sum(0))
    df = 1.0 / (n * DX)
    S = S[1:]
    S = np.convolve(S, np.ones(sm) / sm, 'same')
    f = np.arange(1, len(S) + 1) * df
    ok = (f > 1.0 / (L / 2)) & (f < 1.0 / (2 * DX))
    k = int(np.argmax(np.where(ok, S, 0))) + 1
    lo, mid, hi = np.log(S[k - 1] + 1e-300), np.log(S[k] + 1e-300), np.log(S[k + 1] + 1e-300)
    den = (lo - 2 * mid + hi)
    off = 0.5 * (lo - hi) / den if abs(den) > 1e-12 else 0.0
    return 1.0 / ((k + off) * df)


def autocorr_wavelength(h, axis):
    if axis == 1:
        h = h.T
    n = h.shape[0]
    prof = h.mean(1); prof = prof - prof.mean()
    ac = np.correlate(prof, prof, 'full')[n - 1:]
    ac /= ac[0]
    for i in range(1, len(ac) - 1):
        if ac[i] < ac[i + 1] and ac[i] < 0:
            return 2.0 * i * DX
    k = int(np.argmin(ac[: n // 2]))
    return 2.0 * k * DX


def measure(h):
    lu = axis_spectrum(h, 0); lv = axis_spectrum(h, 1)
    return dict(lam_u_mm=float(lu), lam_v_mm=float(lv), ratio=float(lu / lv),
                ac_u_mm=float(autocorr_wavelength(h, 0)), ac_v_mm=float(autocorr_wavelength(h, 1)),
                rms_mm=float(h.std()), p2v_mm=float(h.max() - h.min()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=None)
    a = ap.parse_args()
    V, F, n = patch()
    hsh = hashlib.sha256(np.round(V, 6).astype(np.float32).tobytes() +
                         np.asarray(F, np.int32).tobytes()).hexdigest()[:8]
    out = a.out or 'renders/aniso/p01_%s' % hsh
    os.makedirs(out, exist_ok=True)
    print('patch %.0f x %.0f mm at %.2f mm, %d verts, %d faces, hash %s' % (L, L, DX, len(V), len(F), hsh))

    cases = [
        ('metric 1:1     lam 10 / 10', dict(lam_u=10.0, lam_v=10.0), 1.0),
        ('metric 2:1     lam 10 / 5', dict(lam_u=10.0, lam_v=5.0), 2.0),
        ('metric 3:1     lam 10 / 3.333', dict(lam_u=10.0, lam_v=10 / 3.0), 3.0),
        ('metric 1:3     lam 4 / 12', dict(lam_u=4.0, lam_v=12.0), 1 / 3.0),
        ('metric 3:1, 3 octaves', dict(lam_u=10.0, lam_v=10 / 3.0, octaves=3), 3.0),
    ]
    rows = []
    print('\n%-28s %-8s %-9s %-9s %-7s %-8s %s' % ('case', 'spec', 'lam_u', 'lam_v', 'ratio', 'err', 'autocorr u/v'))
    for name, kw, spec in cases:
        op = aniso1.metric_field(AMP, seed=3, **kw)
        z = height(apply(V, F, op), n)
        m = measure(z); m.update(case=name, spec_ratio=float(spec), spec=kw)
        rows.append(m)
        print('%-28s %-8.3f %-9.3f %-9.3f %-7.3f %+7.1f%%  %.2f / %.2f'
              % (name, spec, m['lam_u_mm'], m['lam_v_mm'], m['ratio'], 100 * (m['ratio'] / spec - 1), m['ac_u_mm'], m['ac_v_mm']))

    op = aniso1.metric_field(AMP, lam_u=10.0, lam_v=10.0, seed=3)
    z = height(apply(V, F, op), n)
    m = measure(z); m.update(case='CONTROL single isotropic band', spec_ratio=1.0, spec=dict(lam_u=10.0, lam_v=10.0))
    rows.append(m)
    print('%-28s %-8.3f %-9.3f %-9.3f %-7.3f %+7.1f%%  %.2f / %.2f'
          % (m['case'], 1.0, m['lam_u_mm'], m['lam_v_mm'], m['ratio'], 100 * (m['ratio'] - 1), m['ac_u_mm'], m['ac_v_mm']))

    ctrl = aniso1.stacked_isotropic(AMP, lam_min=10 / 3.0, lam_max=10.0, octaves=3, seed=3)
    z = height(apply(V, F, ctrl), n)
    m = measure(z); m.update(case='STACKED ISOTROPIC, 3 octaves', spec_ratio=1.0, spec=dict(lam_min=10 / 3.0, lam_max=10.0))
    rows.append(m)
    print('%-28s %-8.3f %-9.3f %-9.3f %-7.3f %+7.1f%%  %.2f / %.2f'
          % (m['case'], 1.0, m['lam_u_mm'], m['lam_v_mm'], m['ratio'], 100 * (m['ratio'] - 1), m['ac_u_mm'], m['ac_v_mm']))

    res = dict(patch_mm=L, dx_mm=DX, amp_mm=AMP, hash=hsh, verts=int(len(V)), faces=int(len(F)), rows=rows)
    json.dump(res, open(os.path.join(out, 'ratio.json'), 'w'), indent=1)

    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    k = len(rows); cols = (k + 1) // 2
    fig, axs = plt.subplots(2, cols, figsize=(3.4 * cols, 7.2), facecolor='white')
    axs = axs.ravel()
    for i, r in enumerate(rows):
        kw = dict(r['spec'])
        op = (aniso1.metric_field(AMP, seed=3, **kw) if not r['case'].startswith('STACKED')
              else aniso1.stacked_isotropic(AMP, kw['lam_min'], kw['lam_max'], 3, seed=3))
        z = height(apply(V, F, op), n)
        ax = axs[i]
        ax.imshow(z, cmap='gray', origin='lower', extent=[-L / 2, L / 2, -L / 2, L / 2])
        ax.set_title('%s\nmeasured %.2f : %.2f  (spec %.2f)' % (r['case'], r['lam_u_mm'], r['lam_v_mm'], r['spec_ratio']),
                     fontsize=7)
        ax.tick_params(labelsize=6)
    for j in range(k, len(axs)):
        axs[j].axis('off')
    fig.suptitle('anisotropic relief measured back off the mesh: wavelength along the two principal directions', fontsize=9)
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(os.path.join(out, 'ratio.png'), dpi=150, facecolor='white')
    print('\nwrote %s' % out)


if __name__ == '__main__':
    main()
