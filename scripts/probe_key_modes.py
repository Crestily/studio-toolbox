"""Does a C2 key blend remove the band at the keys? The test that can fail, run BEFORE any new spline.

THE QUESTION, from the form agent: the bands on the envelope survive both section shapes, so they are not the section -
they are w, h and the coefficients stepping at every key along u, and the proposed fix is a blend with a continuous
second derivative. core41's blend is PCHIP, which is C1: the value and the slope are continuous and the CURVATURE steps
at every key (measured in core/keys1.py: 1.332 and 1.599 on a 30 -> 50 -> 30 mm section).

THE FORM AGENT'S ACCEPTANCE TEST CANNOT FAIL, so it cannot decide this: "keys that all describe the SAME circular
section at different positions should read zero curvature everywhere" is satisfied by construction, because identical
keys give a constant and a constant has no step to find. A cylinder built from 8 identical keys is a cylinder to
3.5e-18 m (LOG_kernel 19:45). A test whose input cannot produce the fault cannot pass or fail.

THE PREDICTION, WRITTEN BEFORE THIS RAN: a C2 blend removes the curvature JUMP at the keys and LEAVES THE BAND, because
the band is the MAGNITUDE of the curvature (a radius of about 2.5 mm at the flare) and not its discontinuity. So expect
cubic2 to show a curvature jump of ~0 at every key, the same overshoot cost as keys1 reports, and the SAME 20-bin band
as pchip. If the band instead disappears, the jump was the author and the form agent's fix is the right one.
Recorded first, so the result cannot be read to fit whichever answer arrives.

THE RESULT: the prediction's second branch. No mode bands at the keys. p99.9 by 20th of u, four cases, keys that
differ (30 50 28 46 30 mm):
  raw, 5 keys (the kernel's own PCHIP, curvature jump 0.16 - 0.27)   0.58 - 0.83 mm, flat, median 0.0780 p99 0.5896
  linear, 201 dense keys (slope jumps 0.13 - 0.17 at the keys)       0.60 - 0.88 mm, flat, median 0.0701 p99 0.5824
  pchip, 201 dense keys                                              0.58 - 0.80 mm, flat, and IDENTICAL to raw
  cubic2, 201 dense keys (curvature jump 0.00, overshoot 0.057 mm)    0.59 - 0.80 mm, flat, median 0.0771
So a curvature jump of 0.27 and a curvature jump of 0.00 give the same field to four decimals, and densifying changes
nothing (raw == pchip exactly). THE KEY MODE IS NOT AN AUTHOR OF ANY BAND IN THE DISTANCE FIELD.
WHAT THIS DOES NOT MEASURE, and the reason it cannot clear the form agent's bands: this is the DISTANCE FIELD against
its own geometry. Their band is a curvature row on their ENVELOPE, which is a different instrument, and the curve's
curvature is the one thing here that does differ between modes - keys1.jumps is that instrument (pchip 1.332 and 1.599,
cubic2 0.00). So the honest split is: a C2 blend removes a REAL GEOMETRIC discontinuity, measured; it does not remove a
band in the distance field; and the envelope's band still needs its own curvature measurement to be attributed.

Run: python3 scripts/probe_key_modes.py
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), HERE]

import core41 as C
import keys1
from scipy.spatial import cKDTree
from probe_key_blend_band import reference, surface_points

DS = 0.003
CTRL = [(0, 0, 0), (0.30, 0, 0)]
US = np.array([0.00, 0.20, 0.50, 0.80, 1.00])
WS = np.array([0.030, 0.050, 0.028, 0.046, 0.030])       # keys that DIFFER: the only kind that can show a key defect
NPT = 20000
BINS = 20


def sec(u):
    return (0.030 + 0 * np.asarray(u), 0.030 + 0 * np.asarray(u), 2.0 + 0 * np.asarray(u),
            0 * np.asarray(u), 0 * np.asarray(u))


def run(mode, dense=201):
    if mode == 'raw':
        # THE KERNEL'S OWN BLEND, UNDENSIFIED: five keys and its PCHIP, which is the only blend core41 has. Every other
        # mode is handed to the kernel as a dense resampling, and a dense resampling of ANY curve makes the kernel's own
        # slope kink ~1e-5 (keys1.residual_jump), so the modes can only differ from each other ABOVE that floor.
        th = np.linspace(0, 2 * np.pi, 96, endpoint=False)
        cir = np.stack([np.cos(th), np.sin(th)], 1)
        K = [(float(US[i]), cir, float(WS[i]), float(WS[i])) for i in range(len(US))]
    else:
        K = keys1.section_keys(US, WS, mode=mode, dense=dense)
    ring = reference(sec, K)
    SURF, nC = surface_points(ring)
    tree = cKDTree(SURF)
    f = C.sweep_field(CTRL, sec, ds=DS, up=(0, 1, 0), cap='flat', shape=K)
    rng = np.random.default_rng(11)
    v = rng.normal(0, 1, (NPT, 3)); v /= np.linalg.norm(v, axis=1)[:, None]
    Pq = SURF[rng.integers(0, len(SURF), NPT)] + v * rng.uniform(0, 0.0025, NPT)[:, None]
    dref, _ = tree.query(Pq)
    keep = dref <= 0.003
    Pq, dref = Pq[keep], dref[keep]
    err = np.abs(np.abs(f(Pq)) - dref) * 1e3
    uu = np.asarray(f.coords(Pq)[0], float)
    ctrl = np.abs(f(SURF[rng.integers(0, len(SURF), 2000)])) * 1e3
    print('== %-7s  keys %d  control at surface median %.4f max %.4f mm   all: median %.4f p99 %.4f p99.9 %.4f max %.3f'
          % (mode, len(K), np.median(ctrl), ctrl.max(), np.median(err), np.percentile(err, 99),
             np.percentile(err, 99.9), err.max()))
    print('   p99.9 by 20th of u (* = bin holds a key): ' +
          '  '.join('%.2f:%s%5.2f' % (i / BINS, '*' if np.any((US >= i / BINS) & (US < (i + 1) / BINS)) else ' ',
                                      np.percentile(err[(uu >= i / BINS) & (uu < (i + 1) / BINS)], 99.9))
                   for i in range(BINS)))
    return err, uu


def main():
    print('probe_key_modes: the same geometry, three key modes, keys that differ (%s mm)'
          % ' '.join('%.0f' % (1e3 * w) for w in WS))
    keys1.report(US, WS)
    print()
    out = {}
    for mode in ('raw',) + keys1.MODES:
        out[mode] = run(mode)
    print()
    e_l, u_l = out['linear']; e_p, u_p = out['pchip']; e_c, u_c = out['cubic2']; e_r, u_r = out['raw']
    print('VERDICT by 20th of u (p99.9 mm): raw-5-keys vs linear vs pchip vs cubic2 (all dense 201)')
    for i in range(BINS):
        lo, hi = i / BINS, (i + 1) / BINS
        m = lambda e, u: np.percentile(e[(u >= lo) & (u < hi)], 99.9)
        print('  %.2f  %5.2f  %5.2f  %5.2f  %5.2f' % (lo, m(e_r, u_r), m(e_l, u_l), m(e_p, u_p), m(e_c, u_c)))


if __name__ == '__main__':
    main()
