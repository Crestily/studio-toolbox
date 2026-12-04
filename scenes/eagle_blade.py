"""One stiff blade on its own: how fine a cell a vane needs before surface nets can hold it at all.
  python3 scenes/eagle_blade.py
"""
import sys, os, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, 'core')]
import skin1 as S           # noqa: E402


def vane(w, h):
    def f(u):
        u = np.asarray(u, float)
        return (w * (1.0 - 0.75 * u), h * (0.45 + 0.55 * np.sin(np.pi * np.clip(u * 0.92 + 0.06, 0, 1)) ** 0.5), 2.0)
    return f


for half in (0.004, 0.002, 0.0006):
    ctrl = [(0, 0, 0), (0.18, 0, 0.004), (0.36, 0, -0.006)]
    for h in (0.0035, 0.0015, 0.0006):
        net = S.Network([S.Bone('blade', ctrl, vane(half, 0.024))], h=h, cap='round')
        t = time.time()
        V, F = net.mesh()
        mid = np.array([[0.18, 0.0, 0.004]])
        print('  vane %.1f mm thick, cell %.4f (%.2f cells across): %6d verts  field at the vane centre %+.5f  %.1f s'
              % (2000 * half, h, 2 * half / h, len(V), float(net.field(mid)[0]), time.time() - t))
