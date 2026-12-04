"""Subtraction in the skin field: a sphere cut out of a blob, checked four ways.

The cut operator in Network.field is the easiest thing in the layer to get backwards, and it was: for a while it
deleted everything EXCEPT the region asked for, turning points far outside the body into solid. Nothing caught it
because groove defaulted to 0 and no scene used it. So this test asserts the things a flipped sign breaks, on the
smallest shape that shows it:

  1. the point at the centre of the cutter is OUTSIDE the result (it was inside the body before the cut);
  2. a point far from the cutter, inside the body, is still INSIDE;
  3. a point far from everything, outside the body, is still OUTSIDE - and its distance is unchanged, which is
     what a subtraction has to do: the far field is untouched;
  4. the enclosed volume falls by roughly the volume of the intersection of cutter and body.

Run: python3 core/test_skin_cut.py     (exit 1 if any assertion fails)
"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import skin1 as S


def blob(h=0.010):
    """One fat short bone with round caps: a blob with a known, simple field."""
    return S.Network([S.Bone('body', [(0.0, 0, 0), (0.30, 0, 0)], lambda u: (0.15, 0.15, 2.0))],
                     h=h, cap='round')


def build(cut):
    net = blob()
    net.cuts = [] if cut is None else [cut]
    V, F = net.mesh()
    return net, V, F


def main():
    c, r, k = np.array([0.15, 0.10, 0.0]), 0.060, 0.004
    cut = (c, np.array([r, r, r]), k)
    net0, V0, F0 = build(None)
    net1, V1, F1 = build(cut)
    v0, v1 = S.volume(V0, F0), S.volume(V1, F1)

    g = np.random.default_rng(7)
    p = g.normal(size=(400000, 3))
    p = p / np.linalg.norm(p, axis=1, keepdims=True) * (r * g.random(400000) ** (1.0 / 3.0))[:, None] + c
    v_int = (4.0 / 3.0 * np.pi * r ** 3) * float(np.mean(net0.field(p) < 0.0))

    probes = {
        'cutter centre (must be outside)': c,
        'deep inside, far from cutter (must stay inside)': np.array([0.04, 0.0, 0.0]),
        'far outside everything (must stay outside, distance unchanged)': np.array([0.15, 0.42, 0.0]),
        'outside, near the cutter (must stay outside)': np.array([0.15, 0.34, 0.0]),
    }
    print('volume before %.5f  after %.5f  drop %.5f  intersection estimate %.5f'
          % (v0, v1, v0 - v1, v_int))
    ok = True
    for name, q in probes.items():
        f0, f1 = float(net0.field(q[None, :])[0]), float(net1.field(q[None, :])[0])
        print('  %-58s before %+.4f  after %+.4f' % (name, f0, f1))
        if 'must be outside' in name:
            ok &= f1 > 0.0
        if 'must stay inside' in name:
            ok &= f1 < 0.0
        if 'distance unchanged' in name:
            ok &= abs(f1 - f0) < 1e-6
    drop_ok = 0.5 * v_int < (v0 - v1) < 1.5 * v_int
    print('  volume drop within 50-150%% of the intersection: %s' % drop_ok)
    ok &= drop_ok
    print('CUT TEST:', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
