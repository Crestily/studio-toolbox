"""A fan of stiff elements off a bone chain - the one thing the skinning engine cannot weight.

A wing is a limb whose skeleton is one bone chain with a fan of stiff elements off it. The chain half
is what the engine was built for. The fan half needs each element to move RIGIDLY with the one bone it
is bolted to: a primary that changes length under a wrist bend is a primary that shears.

The engine has exactly one source of weights - Network.weights(), inverse distance to each bone's
medial axis, sharp=3 - and distance has no topology. It cannot tell a feather bolted to the hand from a
surface that merely lies near the forearm, so it splits one stiff element across three bones. Measured
here, and the split is printed because the number is the whole argument.

  LBS  field weights   -9.08 %   FAIL
  DQ   field weights   -3.24 %   FAIL
  LBS  one bone/elem    0.00 %   PASS
  DQ   one bone/elem    0.00 %   PASS

So skin() generalises and weights() does not. THE GAP: a way to say "this element belongs to this bone".
Run: python3 core/test_skin_fan.py
"""
import os, sys, math, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import skin1 as S

SH = np.array([0.060, 0.050, 0.330]); EL = np.array([0.048, 0.215, 0.326])
WR = np.array([0.022, 0.430, 0.318]); HD = np.array([-0.018, 0.530, 0.310])
sec = lambda r: (lambda u: (r, r, 2.0))


def wing():
    b = [S.Bone('humerus', [SH, EL], sec(0.014)),
         S.Bone('forearm', [EL, WR], sec(0.011), parent='humerus'),
         S.Bone('hand', [WR, HD], sec(0.008), parent='forearm')]
    return S.Network(b, h=0.008, fillet=0.75, cap='round')


def fan(L=0.30, n=6):
    """n stiff rods off the hand: (n,2,3) rest endpoints, root first."""
    out = []
    for k in range(n):
        u = 0.15 + (0.80 / max(n - 1, 1)) * k
        r = WR + (HD - WR) * u
        a = math.radians(20 + 8 * k)
        out.append([r, r + L * np.array([-math.cos(a), 0.55 * math.sin(a), -0.10])])
    return np.array(out, float)


def onehot(net, n, bone='hand'):
    W = np.zeros((2 * n, len(net.bones)))
    W[:, [b.name for b in net.bones].index(bone)] = 1.0
    return W


def main():
    net, R = wing(), fan()
    n = len(R)
    V = R.reshape(-1, 3)
    L0 = np.linalg.norm(R[:, 1] - R[:, 0], axis=1)
    Wf = net.weights(V)
    print('weights on one stiff element (humerus, forearm, hand):')
    for k in range(n):
        print('  rod %d  root %6.3f %6.3f %6.3f | tip %6.3f %6.3f %6.3f' % (
            k, *Wf[2 * k], *Wf[2 * k + 1]))
    split = int(((Wf[1::2] > 0.01).sum(1) > 1).sum())
    print('  elements split across more than one bone: %d of %d' % (split, n))

    net.pose({'hand': ((0, 0, 1), 40.0)})
    Ms = [net.transforms()[b.name] for b in net.bones]
    print('\nlength change under a 40 deg wrist fold (a stiff element is rigid: limit 0.000 mm)')
    ok = True
    for tag, W in (('LBS field', Wf), ('DQ field', Wf),
                   ('LBS one-hot', onehot(net, n)), ('DQ one-hot', onehot(net, n))):
        meth = 'dq' if tag.startswith('DQ') else 'lbs'
        Vp = S.skin(V, W, Ms, meth)
        d = (np.linalg.norm(Vp[1::2] - Vp[0::2], axis=1) - L0) * 1000.0
        i = int(np.argmax(abs(d)))
        rigid = abs(d[i]) < 1e-6
        print('  %-12s worst %+8.4f mm of %6.1f mm (%+7.2f %%)  %s' % (
            tag, d[i], 1000 * L0[i], 100 * d[i] / (1000 * L0[i]), 'PASS' if rigid else 'FAIL'))
        if 'one-hot' in tag:
            ok = ok and rigid
        else:
            ok = ok and not rigid          # the field must FAIL, or this test has stopped testing the gap
    print('\nALL OK' if ok else '\nFAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
