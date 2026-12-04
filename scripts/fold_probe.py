import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import head_masses as H
V, F = H.head(ears=False)
for x0 in (0.022, 0.031, 0.040):
    out = []
    for z in (28, 30, 32, 34, 36, 38):
        m = (np.abs(V[:, 0] - x0) < 0.0008) & (np.abs(V[:, 2] - z * 1e-3) < 0.0008) & (V[:, 1] < -0.05)
        out.append('%d:%6.1f' % (z, V[m, 1].min() * 1e3 if m.any() else np.nan))
    print('x %4.0f mm: front y by z  ' % (x0 * 1e3) + '  '.join(out))
