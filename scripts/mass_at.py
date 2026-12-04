import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import head_masses as H
rec = []
_orig = H.E


def E(c, h, rot=(0, 0, 0), power=2.0, taper=None):
    f = _orig(c, h, rot, power, taper) if taper is None else _orig(c, h, rot, power, taper)
    rec.append((tuple(np.round(c, 5)), tuple(np.round(h, 5))))
    return f


H.E = E
H._head(0.0016, False)
print('%d masses recorded' % len(rec))
for pt in [(0.050, -0.0794, 0.020), (0.056, -0.0735, 0.020), (0.044, -0.0821, 0.020), (0.050, -0.077, 0.014)]:
    p = np.array(pt)
    best = []
    for c, h in rec:
        c = np.array(c); h = np.array(h)
        best.append(((((p - c) / h) ** 2).sum() ** 0.5, c * 1e3, h * 1e3))
    best.sort(key=lambda t: t[0])
    print('probe %s mm:' % (np.round(p * 1e3, 1),))
    for v, c, h in best[:3]:
        print('    r %.2f  centre %s  half %s' % (v, np.round(c, 1), np.round(h, 1)))
