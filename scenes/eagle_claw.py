"""Two different limits in one table: THINNESS (can the cell hold the shape at all) and POINTEDNESS (can the end
come to a point). A feather sits in the first column, a claw/thorn/beak tip/needle/hair in the second.
  python3 scenes/eagle_claw.py
"""
import sys, os, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), ROOT, HERE]
import skin1 as S           # noqa: E402


def claw_section(root, tip):
    def f(u):
        u = np.asarray(u, float)
        r = root + (tip - root) * u ** 0.85
        return (r, r * 0.75, 2.3)
    return f


def tip_stats(V, p0, p1):
    d = (p1 - p0) / np.linalg.norm(p1 - p0)
    t = (V - p0) @ d
    r = np.linalg.norm((V - p0) - np.outer(t, d), axis=1)
    tm = t.max()
    near = t > tm - 0.001
    return tm, (r[near].max() if near.any() else 0.0)


print('POINTEDNESS: one claw bone, root r 0.0090, path 40 mm, round cap')
print('%-7s %-8s %-7s %-10s %-16s %s' % ('cell', 'tip r', 'verts', 'past end', 'half-width @1mm', 'verdict'))
for h in (0.004, 0.002, 0.001, 0.0005):
    for tip in (0.0015, 0.0005):
        ctrl = [(0, 0, 0), (0.020, 0, -0.008), (0.040, 0, -0.024)]
        net = S.Network([S.Bone('claw', ctrl, claw_section(0.0090, tip))], h=h, cap='round')
        V, F = net.mesh()
        if not len(V):
            print('%-7.4f %-8.4f %-7s' % (h, tip, 'none')); continue
        tm, hw = tip_stats(V, np.array(ctrl[0], float), np.array(ctrl[-1], float))
        print('%-7.4f %-8.4f %-7d %-10.4f %-16.4f %s' % (h, tip, len(V), tm, hw,
              'holds' if hw < 0.0025 else 'blunt'))
print()
print('THINNESS: a straight taper, root radius varied at each cell')
for h in (0.004, 0.002, 0.001):
    for root in (0.0090, 0.0030, 0.0012):
        net = S.Network([S.Bone('c', [(0, 0, 0), (0.04, 0, 0)], claw_section(root, root * 0.2))], h=h, cap='round')
        V, F = net.mesh()
        print('  cell %.4f  root radius %.4f (%.2f cells across): %6d verts' % (h, root, 2 * root / h, len(V)))
