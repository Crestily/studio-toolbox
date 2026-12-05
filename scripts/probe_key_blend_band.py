"""Does the KEY BLEND put a band in the field's distance? A stepping section, asked as an A/B/C.

THE QUESTION (asked 19:26, after two caps came back flat across a CONSTANT section, which could not have shown a key
blend at all - a null instrument, not a null result): if the PCHIP key interpolation in `shape=keys` is the author of a
band, a section that STEPS at keys must show one.

THE PREDICTION, WRITTEN BEFORE THIS RAN (LOG_kernel 19:27): if the blend is the author, the p99.9 series by path
position shows A BAND CENTRED ON A KEY with the inter-key intervals FLAT. If it rises across the whole key interval
instead of peaking at the key, the blend is not doing it and the cause is in the section interpolation itself.
Recorded first so the result cannot be read to fit whichever answer arrives.

THE ANSWER: NO BAND FROM THE BLEND. Three cases, one instrument, 20000 points within 3 mm of the surface:

  A  keys carry the step         p99.9 by 20th of u, the ramp bins: 1.85 at 0.20, 2.93 at 0.45, 1.54/1.48 at 0.70/0.75
                                 flat bins 0.59 - 0.87 mm
  B  the same keys, all w,h equal p99.9 flat everywhere: 0.56 - 0.67 mm (the keys machinery alone adds NOTHING)
  C  the same geometry from a smooth section function, NO keys, one plain outline
                                 p99.9 1.85 / 2.92 / 1.52 / 1.48 - case A to two decimals, and the same 1.0-1.5 mm shell series

So the band follows the GEOMETRY's rate of change and not how the geometry got there: a section function that never
touches the key code reproduces it exactly. The cause is the first-order distance form where the surface's radius of
curvature (~2.5 mm at the steepest flare) is the same order as the measurement distance (up to 2.5 mm) - which is what
"exact on the surface, first-order away from it" predicts, and is not a defect of the blend.
The third branch, which the prediction did not list: the author can be neither the blend nor the interpolation but the
distance ESTIMATE, and only a case with the key code removed can say so.

The u = 0 bin reads 1.14 - 1.15 in ALL THREE cases, including the constant section, so it is an end effect at the cap
plane and not a key effect; the other end does not show it.

Run: python3 scripts/probe_key_blend_band.py
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core')]

import core41 as C
from scipy.spatial import cKDTree

DS = 0.003
CTRL = [(0, 0, 0), (0.30, 0, 0)]                  # a 0.30 m straight run: the section changes, the path does not
TH = np.linspace(0, 2 * np.pi, 96, endpoint=False)
CIR = np.stack([np.cos(TH), np.sin(TH)], 1)       # unit circle; the section supplies the metres
STEPS = [(0.20, 0.26, 0.030, 0.050), (0.45, 0.50, 0.050, 0.028), (0.72, 0.78, 0.028, 0.046)]   # u0, u1, w0, w1
KEYS = [(0.00, CIR, 0.030, 0.030), (0.20, CIR, 0.030, 0.030), (0.26, CIR, 0.050, 0.050),
        (0.45, CIR, 0.050, 0.050), (0.50, CIR, 0.028, 0.028), (0.72, CIR, 0.028, 0.028),
        (0.78, CIR, 0.046, 0.046), (1.00, CIR, 0.046, 0.046)]
KEYU = np.array([k[0] for k in KEYS])
NPT = 20000
BINS = 20


def wfun(u):
    """The same three ramps as STEPS, as a smooth section function: smoothstep between the keys, flat elsewhere."""
    w = np.full_like(np.asarray(u, float), 0.030)
    for a, b, w0, w1 in STEPS:
        s = np.clip((np.asarray(u, float) - a) / (b - a), 0, 1)
        w = np.where(np.asarray(u, float) >= a, w0 + (w1 - w0) * (s * s * (3 - 2 * s)), w)
    return w


def reference(sec, shape):
    """The surface the field should represent, assembled the way sweep_field assembles it: the kernel's own
    _resample / _frames / _interp_keys / _resample_closed, so the reference is the field's geometry and not a
    second opinion about it."""
    P = C._resample(np.asarray(CTRL, float), DS)[0]
    u = np.linspace(0, 1, len(P))
    w0, h0 = sec(u)[0], sec(u)[1]
    if isinstance(shape, (list, tuple)) and shape and isinstance(shape[0], (list, tuple)):
        K = C._parse_shape_keys(shape)
        K = (K[0], C._resample_closed(K[1], C._ol_spacing(w0, h0)), K[2], K[3])
        SHT, kw, kh = C._interp_keys(K, u)
    else:                                        # a plain outline: one key, the same distance code, w,h from the section
        o_ = C._resample_closed(np.asarray(shape, float)[None], C._ol_spacing(w0, h0))[0]
        SHT = np.broadcast_to(o_, (len(u),) + o_.shape).copy()
        kw, kh = w0, h0
    X = SHT[:, :, 0] * kw[:, None]
    Y = SHT[:, :, 1] * kh[:, None]
    T, B, N = C._frames(P, (0, 1, 0))
    return P[:, None, :] + X[:, :, None] * B[:, None, :] + Y[:, :, None] * N[:, None, :]


def surface_points(ring):
    """Dense samples of the ring grid's triangles: centroid plus three points near each vertex, so the KD-tree holds
    the surface rather than the mesh's vertices."""
    V = ring.reshape(-1, 3)
    nR, nC = ring.shape[0], ring.shape[1]
    ix = lambda i, j: i * nC + (j % nC)
    A, Bq, Cq = [], [], []
    for i in range(nR - 1):
        a = ix(i, 0) + np.arange(nC); b = ix(i + 1, 0) + np.arange(nC)
        ar, br = np.roll(a, -1), np.roll(b, -1)
        A += [a, b]; Bq += [b, br]; Cq += [ar, ar]
    A, Bq, Cq = np.concatenate(A), np.concatenate(Bq), np.concatenate(Cq)
    S = [(V[A] + V[Bq] + V[Cq]) / 3.0]
    for w_ in (0.92, 0.06, 0.02):
        S += [w_ * V[A] + (1 - w_) / 2 * (V[Bq] + V[Cq]),
              w_ * V[Bq] + (1 - w_) / 2 * (V[A] + V[Cq]),
              w_ * V[Cq] + (1 - w_) / 2 * (V[A] + V[Bq])]
    return np.concatenate(S), nC


def series(err, uu, m, tag):
    out = []
    for i in range(BINS):
        lo, hi = i / BINS, (i + 1) / BINS
        b = m & (uu >= lo) & (uu < hi)
        mark = '*' if np.any((KEYU >= lo) & (KEYU < hi)) else ' '
        out.append('%.2f:%s%s' % (lo, mark, ('%5.2f' % np.percentile(err[b], 99.9)) if b.sum() > 20 else '  n/a'))
    print('   %s: %s' % (tag, '  '.join(out)))


def case(name, sec, shape, note=''):
    ring = reference(sec, shape)
    SURF, nC = surface_points(ring)
    tree = cKDTree(SURF)
    f = C.sweep_field(CTRL, sec, ds=DS, up=(0, 1, 0), cap='flat', shape=shape)
    rng = np.random.default_rng(11)
    v = rng.normal(0, 1, (NPT, 3)); v /= np.linalg.norm(v, axis=1)[:, None]
    Pq = SURF[rng.integers(0, len(SURF), NPT)] + v * rng.uniform(0, 0.0025, NPT)[:, None]
    dref, _ = tree.query(Pq)
    keep = dref <= 0.003
    Pq, dref = Pq[keep], dref[keep]
    ctrlp = np.abs(f(SURF[rng.integers(0, len(SURF), 3000)])) * 1e3
    err = np.abs(np.abs(f(Pq)) - dref) * 1e3
    uu = np.asarray(f.coords(Pq)[0], float)
    shell = (dref >= 0.001) & (dref <= 0.0015)
    print('== %s  %s' % (name, note))
    print('   n=%d  outline %d  CONTROL field at its own surface: median %.4f max %.4f mm (0 means the reference IS the field\'s geometry)'
          % (len(Pq), nC, np.median(ctrlp), ctrlp.max()))
    print('   all   median %.4f  p95 %.4f  p99 %.4f  p99.9 %.4f  max %.3f mm'
          % (np.median(err), np.percentile(err, 95), np.percentile(err, 99), np.percentile(err, 99.9), err.max()))
    print('   1.0-1.5 mm shell (n=%d): median %.4f  p99 %.4f  max %.3f mm'
          % (shell.sum(), np.median(err[shell]), np.percentile(err[shell], 99), err[shell].max()))
    series(err, uu, np.ones_like(err, bool), 'p99.9 by 20th of u, all points within 3 mm')
    series(err, uu, shell, 'p99.9 by 20th of u, 1.0-1.5 mm shell')
    print()
    return err, uu


def main():
    print('probe_key_blend_band: metric v%s, rim band %.2f mm, outline ds %.4f, %d points per case'
          % (C.SWEEP_METRIC_VERSION, C.SWEEP_RIM_BAND * 1e3, C.SWEEP_OUTLINE_DS, NPT))
    print('(* marks a bin that contains a key. Keys at u = %s)' % ' '.join('%.2f' % k for k in KEYU))
    print()
    sec_step = lambda u: (0.030 + 0 * u, 0.030 + 0 * u, 2.0 + 0 * u, 0 * u, 0 * u)
    case('A  keys carry the step', sec_step, KEYS, '(the shape blend is the only thing that steps)')
    K0 = [(k[0], k[1], 0.030, 0.030) for k in KEYS]
    case('B  the same keys, every w,h equal', sec_step, K0, '(the keys machinery with nothing to interpolate)')
    case('C  the same geometry, no keys at all', lambda u: (wfun(u), wfun(u), 2.0 + 0 * u, 0 * u, 0 * u), CIR,
         '(one plain outline, w,h from a smoothstep section function)')
    print('VERDICT: C reproduces A. The band is the geometry\'s rate of change, not the key blend.')


if __name__ == '__main__':
    main()
