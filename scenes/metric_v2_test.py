"""Is the superellipse sweep distance the real distance in metres? Brute-force reference, no reuse of the kernel's own polygon code.
Part 1: flat ends, distance in the cross-section plane vs a dense superellipse.
Part 2: round cap, distance vs a dense point cloud of the body + the ellipsoid dome (cloud spacing sets a ~0.1 mm floor on the reference).
python3 scenes/metric_v2_test.py       (SWEEP_METRIC=1 python3 scenes/metric_v2_test.py for the old metric)"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, '..', 'core')]
import core41 as C
M = C.SWEEP_METRIC_VERSION
END = 0.2

def sup(t, w, h, n):
    e = 2.0 / n; return w * np.sign(np.cos(t)) * np.abs(np.cos(t)) ** e, h * np.sign(np.sin(t)) * np.abs(np.sin(t)) ** e

def grad3(f, Q, eps=1e-5):
    return np.sqrt(sum(((f(Q + eps * np.eye(3)[k]) - f(Q - eps * np.eye(3)[k])) / (2 * eps)) ** 2 for k in range(3)))

def part1():
    rng = np.random.default_rng(3); rows = []
    for w, h in ((0.050, 0.050), (0.060, 0.040), (0.060, 0.050), (0.100, 0.040), (0.150, 0.030)):
        for n in (2.0, 2.6, 3.2, 5.0):
            f = C.sweep_field([(0, 0, 0), (END, 0, 0)], lambda u: (w + 0 * u, h + 0 * u, n + 0 * u, 0 * u, 0 * u), ds=0.004, up=(0, 0, 1))
            t = rng.random(3000) * 2 * np.pi; sy, sz = sup(t, w, h, n)
            off = rng.uniform(-0.030, 0.030, 3000)          # within 3 cm of the surface, both sides
            ny, nz = sy / np.maximum(np.hypot(sy, sz), 1e-12), sz / np.maximum(np.hypot(sy, sz), 1e-12)
            b, nn = sy + off * ny, sz + off * nz             # section space: b along B, nn along N
            Q = np.stack([np.full(3000, END / 2), -nn, b], 1)   # tangent +x, up +z  ->  B = +z, N = -y
            d = f(Q)
            r = np.sqrt((b[:, None] - sy[None]) ** 2 + (nn[:, None] - sz[None]) ** 2).min(1)
            r *= np.where((np.abs(b / w) ** n + np.abs(nn / h) ** n) < 1.0, -1.0, 1.0)
            g = grad3(f, Q); err = np.abs(d - r)
            rows.append((w / h, n, np.median(err) * 1e3, err.max() * 1e3, np.percentile(g, 5), np.percentile(g, 95), int((np.sign(d) != np.sign(r)).sum())))
    print('PART 1 flat ends   w/h   n   |err| med mm   |err| max mm   |grad| p5  p95   sign flips')
    for a, b_, c, dd, e1, e2, sg in rows: print('                 %5.1f %4.1f  %9.3f  %10.2f  %8.3f %6.3f   %d' % (a, b_, c, dd, e1, e2, sg))

def cloud(w, h, n, CL, ns=200, nt=800):
    """Boundary point cloud of the body + the ellipsoid dome, in world space (tangent +x, up +z -> B = +z, N = -y)."""
    t = np.linspace(0, 2 * np.pi, nt, endpoint=False); b, nn = sup(t, w, h, n)
    body = np.concatenate([np.stack([np.full(nt, x), -nn, b], 1) for x in np.linspace(0, END, ns)])
    dome = [np.stack([np.full(nt, END + CL * np.sin(ph)), -(h * np.cos(ph) * np.sin(t)), w * np.cos(ph) * np.cos(t)], 1)
            for ph in np.linspace(0, np.pi / 2, 60)[1:]]
    return np.concatenate([body] + dome)

def part2():
    rng = np.random.default_rng(5); rows = []
    for w, h, n in ((0.050, 0.020, 3.0), (0.060, 0.050, 2.0), (0.120, 0.030, 4.0)):
        for CL in (0.006, 0.012):
            f = C.sweep_field([(0, 0, 0), (END, 0, 0)], lambda u: (w + 0 * u, h + 0 * u, n + 0 * u, 0 * u, 0 * u), ds=0.004, up=(0, 0, 1), cap='round', cap_len=CL)
            P = cloud(w, h, n, CL)
            idx = rng.choice(len(P), 400, replace=False); Q = P[idx] + rng.normal(0, 0.012, (400, 3))
            r = np.empty(len(Q))
            for i in range(0, len(Q), 40):
                r[i:i + 40] = np.sqrt(((Q[i:i + 40, None] - P[None]) ** 2).sum(-1)).min(1)
            b, nn, x = np.abs(Q[:, 2]), -Q[:, 1], Q[:, 0]
            ins = np.where(x <= END, (b / w) ** n + (nn / h) ** n <= 1.0, ((x - END) / CL) ** 2 + (b / w) ** 2 + (nn / h) ** 2 <= 1.0)
            r *= np.where(ins, -1.0, 1.0)
            d = f(Q); g = grad3(f, Q); err = np.abs(d - r)
            # seam: value just inside and just outside the end plane at the section surface must match the section distance
            t = rng.random(400) * 2 * np.pi; sb, sn = sup(t, w, h, n)
            Qs = np.stack([np.full(400, END - 1e-7), -sn, sb], 1); ds0 = f(Qs); Qo = Qs.copy(); Qo[:, 0] = END + 1e-7
            seam = np.abs(f(Qo) - ds0).max() * 1e3
            near = np.abs(r) <= 0.003; rim = near & (b / w > 0.95); body = near & ~rim
            rows.append((w / h, n, CL * 1e3, np.median(err[near]) * 1e3, err[body].max() * 1e3, err[rim].max() * 1e3,
                         np.percentile(err[near], 95) * 1e3, np.percentile(g[body], 5), np.percentile(g[body], 95), seam))
    print('PART 2 round cap (|err| in mm within 3 mm of the surface)   w/h   n  cap_len mm   med   p95   max away from rim   max at rim (b/w>0.95)   |grad| p5  p95   seam jump mm')
    for a, b_, c, dd, e1, e2, e3, e4, e5, sm in rows:
        print('                                                          %5.1f %4.1f  %6.1f  %7.3f %6.3f %10.2f %14.2f %10.3f %6.3f   %.4f' % (a, b_, c, dd, e3, e1, e2, e4, e5, sm))

if __name__ == '__main__':
    part1(); print(); part2()
