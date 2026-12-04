"""The wing fan: a row of stiff blades hinged along the hand bone, as child bones of the skinning skeleton.
Does the engine generalise to a limb whose skeleton is one bone chain with a fan of stiff elements off it?
  FAN_N=10 FAN_W=0.0006 python3 scenes/eagle_fan.py    real vane half-thickness (1.2 mm thick feather)
  FAN_N=10 FAN_W=0.002  ...                            4 mm thick: the coarsest thing a 3.5 mm cell can hold
Prints what the mesh did with them, not what was asked for.
"""
import os
import sys
import time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, 'core')]
import core41 as C          # noqa: E402
import skin1 as S           # noqa: E402
import eagle as E           # noqa: E402

FAN_N = int(os.environ.get('FAN_N', '10'))
FAN_W = float(os.environ.get('FAN_W', '0.0006'))
FAN_H = float(os.environ.get('FAN_H', '0.024'))
FAN_L = float(os.environ.get('FAN_L', '0.42'))


def vane_section(w, h):
    def f(u):
        u = np.asarray(u, float)
        ww = w * (1.0 - 0.75 * u)
        hh = h * (0.45 + 0.55 * np.sin(np.pi * np.clip(u * 0.92 + 0.06, 0, 1)) ** 0.5)
        return (ww, hh, 2.0)
    return f


def fan_bones():
    b = []
    for s, sfx in ((1.0, 'R'), (-1.0, 'L')):
        wr = np.array([E.WING_ROOT['wrist'][0], s * E.WING_ROOT['wrist'][1], E.WING_ROOT['wrist'][2]])
        hd = np.array([E.WING_ROOT['hand'][0], s * E.WING_ROOT['hand'][1], E.WING_ROOT['hand'][2]])
        for k in range(FAN_N):
            t = k / max(FAN_N - 1, 1)
            root = wr + (hd - wr) * t
            ang = np.radians(-18.0 + 96.0 * t)
            d = np.array([-np.sin(ang), s * np.cos(ang), -0.02])
            d /= np.linalg.norm(d)
            ln = FAN_L * (1.0 - 0.32 * t)
            ctrl = [root, root + d * ln * 0.45 + np.array([0, 0, 0.004]),
                    root + d * ln + np.array([0, 0, -0.010])]
            b.append(S.Bone('primary%d%s' % (k, sfx), ctrl, vane_section(FAN_W, FAN_H), up=(0, 0, 1),
                            parent='hand' + sfx))
    return b


def build():
    bones = E.bones() + fan_bones()
    net = S.Network(bones, h=E.H, fillet=E.FILLET, cap='round')
    t = time.time()
    V, F = net.mesh()
    return net, V, F, time.time() - t


if __name__ == '__main__':
    net, V, F, dt = build()
    print('FAN_N %d  vane half-thickness %.4f (%.1f mm thick)  h %.4f  -> %d bones, %d verts, %.1f s'
          % (FAN_N, FAN_W, 2000 * FAN_W, E.H, len(net.bones0), len(V), dt))
    if len(V):
        W = net.weights(V)
        tot = 0
        for k in range(FAN_N):
            for sfx in ('R', 'L'):
                i = net.index['primary%d%s' % (k, sfx)]
                tot += int((W[:, i] > 0.6).sum())
        print('  vertices whose nearest bone is a primary: %d (%.2f%% of the mesh)' % (tot, 100.0 * tot / len(V)))
        for k in (0, FAN_N - 1):
            nm = 'primary%dR' % k
            p = net.paths[net.index[nm]][len(net.paths[net.index[nm]]) // 2]
            print('  %-12s field at its own mid-vane: %.5f (negative = solid there)' % (nm, float(net.field(p[None, :])[0])))
