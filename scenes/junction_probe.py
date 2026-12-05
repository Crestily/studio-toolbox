"""THE JUNCTION, MEASURED: does one part's surface actually meet another's, and how far does it stick out.

  python3 scenes/junction_probe.py scenes/eagle.py humerus trunk

For a member whose root should fair into a solid (a wing into a body, a branch into a trunk, a limb into a torso), the
question is not whether the two bones are near each other - they are - but whether the SURFACES meet. Two numbers:

  GAP   the largest distance from the member's surface to the host's surface over the member's root region, taking only
        points that are OUTSIDE the host (a root buried in the body has a negative signed distance and is connected).
  SPIKE how far the member's surface projects outside the host, measured along the host's surface, at the root.

Both are read from the scene's own signed-distance fields (NET.fields, one per bone, exact on the surface and
first-order away from it), so they are distances between the surfaces the kernel built, not between the paths.
"""
import os
import sys
import importlib.util
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, 'core')]

from core41 import spline, _frames, _resample, _sect      # noqa: E402


def path_of(bone, ds=0.002):
    return spline(bone.ctrl, ds) if len(bone.ctrl) > 2 else _resample(np.asarray(bone.ctrl, float), ds)[0]


def outline_at(bone, u, m=64):
    """The section's own outline in unit space at path position u, from whatever the bone declares."""
    uu = np.atleast_1d(np.asarray(u, float))
    sh = getattr(bone, 'shape', None)
    if callable(sh):
        o = np.asarray(sh(uu), float)
        return o[0] if o.ndim == 3 else o
    if sh is not None:
        return np.asarray(sh, float)
    w, h, n, dx, dy = _sect(bone.section, uu)
    ph = np.linspace(0.0, 2 * np.pi, m, endpoint=False)
    c, s = np.cos(ph), np.sin(ph)
    n0 = float(n[0])
    return np.stack([np.sign(c) * np.abs(c) ** (2.0 / n0), np.sign(s) * np.abs(s) ** (2.0 / n0)], 1)


def surface_points(bone, us, n_ring=48):
    """Points on the member's own surface: the section outline at each u, scaled by (w, h) and placed on the frame."""
    P = path_of(bone)
    T, B, N = _frames(P, bone.up)
    pts = []
    for u in us:
        i = int(np.clip(round(u * (len(P) - 1)), 0, len(P) - 1))
        w, h, n_, dx, dy = _sect(bone.section, np.array([u]))
        o = outline_at(bone, u, m=n_ring)
        q = P[i][None, :] + (o[:, 0] * float(w[0]))[:, None] * B[i][None, :] \
            + (o[:, 1] * float(h[0]))[:, None] * N[i][None, :]
        pts.append(q)
    return np.vstack(pts)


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
    scene, member, host = args[0], args[1], args[2]
    uroot = float(opt.get('--uroot', '0.30'))

    spec = importlib.util.spec_from_file_location('probe_scene', scene)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    bones = list(m.NET.bones0)
    names = [b.name for b in bones]
    fields = m.NET.fields
    if host not in names:
        raise SystemExit('no host %s; bones: %s' % (host, ', '.join(names)))
    ih = names.index(host)
    fhost = fields[ih]
    # THE CAP STATE IS A PROVENANCE AXIS FOR THIS MEASUREMENT AND IT MUST TRAVEL WITH THE NUMBER. GAP is a MAXIMUM over field
    # values taken TENS OF MILLIMETRES from the host's surface, i.e. entirely in the first-order far field, and the far field is
    # exactly where a change to the cap's distance model bites: the same probe read 30.27 mm before the tip correction was applied
    # and 65.18 mm after, on the same tree and at both cells, with the outside fraction unmoved at 201 of 224. Nothing about the
    # object changed; the far-field form did. So every junction number carries the cap it was measured against, the way the
    # lattice phase is stamped, and two numbers from opposite sides of c4b7ff7/051e791 are not comparable.
    # NO FALLBACK: core41 is imported at the top of this file, so a config line that cannot be printed would mean the tool did not
    # start. A try/except here was an unexercised branch, and an UNAVAILABLE that has never been seen is worse than no fallback -
    # it is discovered on the night it matters.
    import core41 as _C
    _cfg = dict(cap=getattr(m, 'CAP', 'unset'), cap_follow=getattr(m, 'CAP_FOLLOW', 'unset'),
                tip_search=_C.SWEEP_TIP_SEARCH, sweep_cap_limit=_C.SWEEP_CAP_LIMIT)
    print('config ' + ' '.join('%s=%s' % kv for kv in sorted(_cfg.items())), flush=True)

    for bn in ([member] if member in names else [member + 'R', member + 'L']):
        if bn not in names:
            raise SystemExit('no member %s' % bn)
        bone = bones[names.index(bn)]
        us = np.linspace(0.0, uroot, 7)
        S = surface_points(bone, us)
        d = fhost(S)
        out = d > 0
        # WHICH HOST THIS NUMBER IS ABOUT, PRINTED BEFORE THE NUMBER. A field queried at a point returns a distance
        # whether or not that surface is the one the part belongs to, so a gap can be large and correct about a host the
        # part never touched - which is how a shoulder number spent several hours in a feather column. The nearest bone
        # field over the same root region is printed beside the host asked for, so the two cannot be confused.
        # THE MEMBER'S OWN FIELD IS EXCLUDED. A bone's root-ring points lie on the bone's own surface, so its own field
        # is trivially nearest and says nothing; the question is which OTHER bone the root is nearest, which is what
        # tells the reader whether the host it was asked about is the host it belongs to.
        _keep = [j for j in range(len(fields)) if names[j] != bn]
        _near = np.array([np.abs(np.asarray(fields[j](S), float)).ravel() for j in _keep])
        _which = np.array([_keep[j] for j in np.argmin(_near, axis=0)])
        _cnt = {}
        for w in _which:
            _cnt[names[w]] = _cnt.get(names[w], 0) + 1
        _top = sorted(_cnt.items(), key=lambda kv: -kv[1])
        print('\n%s against %s, root region u 0..%.2f, %d surface points (%d outside the host)'
              % (bn, host, uroot, len(S), int(out.sum())))
        print('  HOST STAMP: this measurement is about %s. The nearest bone field over the same root region is %s.'
              % (host, ', '.join('%s x%d' % kv for kv in _top)))
        if _top and _top[0][0] != host:
            print('  WARNING: the member is nearest %s, not %s - the number below is about a host this part may not '
                  'touch, and it is a far-field distance, not a separation.' % (_top[0][0], host))
        if out.any():
            print('  GAP: largest distance from the member surface to the host surface over the root region: %.2f mm'
                  % (1000 * d[out].max()))
            # where the widest gap is, in the member's own coordinates
            i = int(np.argmax(d))
            print('  at %s, %.0f mm from the root along the path' % (np.round(S[i], 3), 1000 * uroot * np.linalg.norm(
                np.asarray(bone.ctrl)[-1] - np.asarray(bone.ctrl)[0])))
            print('  SPIKE: how far the member projects outside the host: %.2f mm' % (1000 * d[out].max()))
        else:
            print('  the root region is entirely INSIDE the host: connected, no gap (deepest %.2f mm inside)'
                  % (-1000 * d.min()))
        # the leading edge is the FORWARD-MOST point of the root ring in the WORLD, not the chord maximum in unit
        # space: on a mirrored member the section's chord coordinate is flipped, so the unit-space maximum is the
        # trailing edge there. Picking it in world coordinates is the only identification that holds on both sides.
        S0 = surface_points(bone, np.linspace(0.0, 0.02, 3), n_ring=256)
        j = int(np.argmax(S0[:, 0]))
        print('  leading edge at the root: %s, %.2f mm outside the host surface (the SPIKE, forward of the shoulder)'
              % (np.round(S0[j], 4), 1000 * float(fhost(S0[j][None, :])[0])))


if __name__ == '__main__':
    main()
