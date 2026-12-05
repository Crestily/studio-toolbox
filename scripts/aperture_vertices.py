#!/usr/bin/env python3
"""Aperture from the lid's inner wall, not from a ray.

The aperture is the separation between the upper and lower lid margins, and its ends are the two canthi. The lid
margin is the free edge, and its inner side is the wall that faces the eye axis. So: classify every vertex whose
normal faces the globe's axis (the lid's underside), bin by angle around that axis, and the margin at each angle is
the outermost such vertex. The loop that traces out is the aperture outline; its two extreme radii are the canthi.
No ray, no pocket, no standoff.
usage: python3 scripts/aperture_vertices.py [--ears] [--plot]"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import head_masses as H

V, F = H.head(ears='--ears' in sys.argv)
fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
vn = np.zeros_like(V)
for i in range(3):
    np.add.at(vn, F[:, i], fn)
vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)

print('aperture outline from the lid inner wall (normal facing the eye axis), 2 deg bins')
for s in (1, -1):
    c = np.array(H.eye_center(s))
    d = V - c
    rho = np.hypot(d[:, 0], d[:, 2])
    u = np.stack([d[:, 0] / np.maximum(rho, 1e-12), np.zeros(len(V)), d[:, 2] / np.maximum(rho, 1e-12)], 1)
    facing = (vn * u).sum(1)
    inner = (facing < -0.55) & (rho < 0.016) & (rho > 0.002) & (np.abs(d[:, 1]) < 0.010)
    th = np.degrees(np.arctan2(d[:, 2], d[:, 0] * s))
    if inner.sum() < 20:
        print('  side %+d: only %d inner-wall vertices' % (s, inner.sum())); continue
    bins = np.floor((th + 180.0) / 2.0).astype(int)
    prof = {}
    for b in np.unique(bins[inner]):
        m = inner & (bins == b)
        k = np.nonzero(m)[0]
        j = k[np.argmax(rho[k])]
        prof[b] = (j, th[j], rho[j])
    bs = sorted(prof)
    line = ' '.join('%3.0f:%4.1f' % (prof[b][1], prof[b][2] * 1e3) for b in bs)
    print('  side %+d outline (angle deg : radius mm)' % s)
    print('   ', line)
    # canthi = the two ends of the outline: the largest radii nearest 0 deg and nearest 180 deg
    lat = max((prof[b] for b in bs if abs(prof[b][1]) < 70), key=lambda t: t[2])
    med = max((prof[b] for b in bs if abs(prof[b][1]) > 110), key=lambda t: t[2])
    a, b2 = V[lat[0]], V[med[0]]
    print('    lateral canthus (%6.2f, %7.2f, %6.2f)  medial canthus (%6.2f, %7.2f, %6.2f) mm'
          % (a[0] * 1e3, a[1] * 1e3, a[2] * 1e3, b2[0] * 1e3, b2[1] * 1e3, b2[2] * 1e3))
    print('    APERTURE canthus to canthus %.2f mm (x projection %.2f, z difference %.2f); target 27.0 x 8.0'
          % (np.linalg.norm(a - b2) * 1e3, abs(a[0] - b2[0]) * 1e3, abs(a[2] - b2[2]) * 1e3))
    vert = min((prof[b] for b in bs if abs(prof[b][1]) > 60), key=lambda t: t[2], default=None)
    if vert:
        print('    narrowest vertical radius %.2f mm at angle %.0f deg -> aperture height about %.2f mm'
              % (vert[2] * 1e3, vert[1], 2 * vert[2] * 1e3))
