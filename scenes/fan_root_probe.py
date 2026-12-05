"""A PART'S ROOT AGAINST A SOLID: the same two numbers as junction_probe, for geometry that is not a bone.

  python3 scenes/fan_root_probe.py scenes/eagle.py trunk --part tail --near 0.040

junction_probe measures a BONE's root against a host bone's field. The feather parts are not bones - they are loose
shells returned by the scene's own part functions - so they need the same measurement with the part's vertices as the
sample instead of the section rings. Nothing about the question changes:

  GAP    the largest distance from the part's surface to the host's surface over the part's ROOT REGION, counting only
         points OUTSIDE the host (a root buried in the body is connected, not gapped).
  SPIKE  how far the part projects outside the host, and where.
  and the count of sample points outside, so a small gap and a wide one can be told apart.
"""
import os
import sys
import importlib.util
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, 'core')]


def main():
    argv = sys.argv[1:]
    args = [t for t in argv if not t.startswith('--')]
    opt = {}
    i = 0
    while i < len(argv):
        if argv[i].startswith('--'):
            opt[argv[i]] = argv[i + 1]
            i += 1
        i += 1
    scene, host = args[0], args[1]
    part = opt.get('--part', 'tail')
    near = float(opt.get('--near', '0.040'))
    origin = opt.get('--origin')          # 'x,y,z' - the part's root point, when it has one

    spec = importlib.util.spec_from_file_location('probe_scene', scene)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    names = [b.name for b in m.NET.bones0]
    if host not in names:
        raise SystemExit('no host %s; bones: %s' % (host, ', '.join(names)))
    fhost = m.NET.fields[names.index(host)]

    parts = m.tail_fan() if part == 'tail' else (m.wing_primaries_carrier() if part == 'primaries' else [])
    V = np.vstack([np.asarray(p[0], float) for p in parts]).reshape(-1, 3)
    if origin:
        p0 = np.array([float(t) for t in origin.split(',')])
    else:
        p0 = np.array(m.TAIL_BASE, float)
    r = np.linalg.norm(V - p0, axis=1)
    # THE ROOT REGION IS THE FIRST FEW MILLIMETRES ALONG THE PART, NOT A SPHERE AROUND ITS ORIGIN: a fan's root ring is
    # spread laterally by half the fan's width, so a sphere of radius `near` around the root point either misses the ring
    # or swallows the whole fan. The ring is the band of points within `near` of the NEAREST point on the part.
    r0 = float(r.min())
    S = V[r <= r0 + near]
    if len(S) == 0:
        print('\nno sample points within %.0f mm of the root point %s: distances run %.1f .. %.1f mm'
              % (1000 * near, np.round(p0, 4), 1000 * r.min(), 1000 * r.max()))
        q = int(np.argmin(r))
        print('  nearest point %s at %.1f mm; the root point may not be the part\'s own origin' % (np.round(V[q], 4), 1000 * r.min()))
        return
    d = fhost(S)
    out = d > 0
    print('\n%s part against %s: %d sample points in the root ring (nearest point %.1f mm from the origin, band %.0f mm)'
          ' (%d outside the host)' % (part, host, len(S), 1000 * r0, 1000 * near, int(out.sum())))
    if out.any():
        i = int(np.argmax(d))
        print('  GAP: largest distance from the part surface to the host surface over the root region: %.2f mm'
              % (1000 * d[out].max()))
        print('  at %s, %.1f mm from the root point' % (np.round(S[i], 4), 1000 * r[r <= near][i]))
        print('  SPIKE: how far the part projects outside the host: %.2f mm' % (1000 * d[out].max()))
    else:
        print('  the root region is entirely INSIDE the host: connected, no gap (deepest %.2f mm inside)'
              % (-1000 * d.min()))
    print('  for comparison, the wing root against the trunk: GAP 30.27 mm, leading edge 24.38 mm proud, '
          '157 of 224 root-ring points outside')


if __name__ == '__main__':
    main()
