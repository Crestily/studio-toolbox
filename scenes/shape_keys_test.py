"""sweep_field shape keys (u, outline[, w, h]): equivalence, keel that fades, loud errors, and the w != h distance error. python3 scenes/shape_keys_test.py"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, '..', 'core')]
import core41 as C
rng = np.random.default_rng(0)
circ = C.section_polygon(lambda t: np.ones_like(t), 96)
keel = C.section_polygon(lambda t: 1 + 0.45 * np.exp(-(((t + np.pi / 2 + np.pi) % (2 * np.pi) - np.pi) / 0.30) ** 2), 96)   # bump on the -N side
sec = lambda u: (np.full_like(u, 0.15), np.full_like(u, 0.12), np.full_like(u, 2.0))
ctrl = [(0, 0, 0), (0.6, 0, 0)]
Q = rng.random((40000, 3)) * [0.8, 0.5, 0.5] - [0.1, 0.25, 0.25]
# 1. identical-outline keys == plain shape=
a = C.sweep_field(ctrl, sec, ds=0.004, up=(0, 0, 1), shape=circ)(Q)
b = C.sweep_field(ctrl, sec, ds=0.004, up=(0, 0, 1), shape=[(0.0, circ), (1.0, circ)])(Q)
print('1. two identical keys vs plain shape= (both exact metric now): max|diff| %.2e' % np.abs(a - b).max())
# 2. keel fades in then out along u: section at the keel angle, along the path
f = C.sweep_field(ctrl, sec, ds=0.004, up=(0, 0, 1), shape=[(0.0, circ), (0.5, keel), (1.0, circ)])
# frame: tangent +x, up=z: B=+z, N=-y. -N side = +y. The keel is on world +y.
for u in (0.0, 0.25, 0.5, 0.75, 1.0):
    x = 0.6 * u; ys = np.linspace(0.05, 0.3, 4000); d = f(np.stack([np.full_like(ys, x), ys, np.zeros_like(ys)], 1)); y0 = ys[np.argmin(np.abs(d))]
    print('2. u=%.2f surface reaches y=%.4f on the keel side (circle 0.1200, full keel 0.1740)' % (u, y0))
# 2b. field quality: gradient norm by central differences near the surface
P0 = Q[np.abs(f(Q)) < 0.02]; P0 = P0[(P0[:, 0] > 0.05) & (P0[:, 0] < 0.55)]; e = 1e-4
g = np.stack([(f(P0 + np.eye(3)[k] * e) - f(P0 - np.eye(3)[k] * e)) / (2 * e) for k in range(3)], 1); gn = np.linalg.norm(g, axis=1)
print('2b. |grad| near surface: median %.3f p5 %.3f p95 %.3f (n=%d)' % (np.median(gn), np.percentile(gn, 5), np.percentile(gn, 95), len(gn)))
# 3. keys carrying w, h: one bone, three keys (wide/low, narrow/tall, wide/low)
f3 = C.sweep_field(ctrl, lambda u: (np.full_like(u, 0.01), np.full_like(u, 0.01), np.full_like(u, 2.0)), ds=0.004, up=(0, 0, 1), shape=[(0.0, circ, 0.20, 0.08), (0.5, circ, 0.10, 0.20), (1.0, circ, 0.20, 0.08)])
for u in (0.0, 0.25, 0.5, 1.0):
    x = 0.6 * u; zs = np.linspace(0, 0.3, 4000); dz = f3(np.stack([np.full_like(zs, x), np.zeros_like(zs), zs], 1)); ys = np.linspace(0, 0.3, 4000); dy = f3(np.stack([np.full_like(ys, x), ys, np.zeros_like(ys)], 1))
    print('3. u=%.2f half-extent along B(z) %.4f, along N(y) %.4f' % (u, zs[np.argmin(np.abs(dz))], ys[np.argmin(np.abs(dy))]))
# 4. loud errors
for name, bad in (('mismatched point count', [(0, circ), (1, C.section_polygon(lambda t: np.ones_like(t), 48))]), ('mixed w,h', [(0, circ, .1, .1), (1, circ)]), ('u not increasing', [(0.5, circ), (0.5, keel)]), ('u out of range', [(0, circ), (1.5, circ)])):
    try: C.sweep_field(ctrl, sec, up=(0, 0, 1), shape=bad); print('4. %s: NOT REFUSED' % name)
    except ValueError as ex: print('4. %s: refused (%s...)' % (name, str(ex)[:60]))
# 5. distance error with w != h: brute-force exact 2D distance of the scaled polygon vs the field, straight path, mid-section points
for (w, h) in ((0.15, 0.12), (0.30, 0.12), (0.30, 0.06)):
    secw = lambda u, w=w, h=h: (np.full_like(u, w), np.full_like(u, h), np.full_like(u, 2.0))
    fs = C.sweep_field(ctrl, secw, ds=0.004, up=(0, 0, 1), shape=circ); fe = C.sweep_field(ctrl, secw, ds=0.004, up=(0, 0, 1))
    Pm = np.stack([np.full(6000, 0.3), rng.uniform(-1.4, 1.4, 6000) * w, rng.uniform(-1.4, 1.4, 6000) * w], 1)
    # B = +z, N = -y: unit coords x = z/w..., true distance in metres to the polygon scaled by (w, h)
    poly = circ * [w, h]; true = C._poly_sdf(Pm[:, 2], -Pm[:, 1], poly)
    near = np.abs(true) < 0.03; er = np.abs(fs(Pm) - true)[near]; ee = np.abs(fe(Pm) - true)[near]
    P0 = Pm[near][:800]; e = 1e-4
    gr = lambda fn: np.linalg.norm(np.stack([(fn(P0 + np.eye(3)[k] * e) - fn(P0 - np.eye(3)[k] * e)) / (2 * e) for k in range(3)], 1), axis=1)
    print('5. w=%.2f h=%.2f (ratio %.1f): within 3 cm of the surface, |field - true| polygon: median %.5f max %.5f m, |grad| %.3f..%.3f; superellipse n=2: median %.5f max %.5f, |grad| %.3f..%.3f'
          % (w, h, w / h, np.median(er), er.max(), gr(fs).min(), gr(fs).max(), np.median(ee), ee.max(), gr(fe).min(), gr(fe).max()))
# 6. callable shape(u): same result as keys when it returns the keys' PCHIP outlines; and the vertex-space pinch for two rotated keys
fc = C.sweep_field(ctrl, sec, ds=0.004, up=(0, 0, 1), shape=lambda u: np.broadcast_to(circ, (len(u),) + circ.shape))(Q)
print('6. callable circle vs plain shape=: max|diff| %.2e' % np.abs(fc - a).max())
th = np.linspace(0, 2 * np.pi, 96, endpoint=False); R0 = 1 + 0.45 * np.exp(-(((th + np.pi / 2 + np.pi) % (2 * np.pi) - np.pi) / 0.30) ** 2)
k0 = np.stack([R0 * np.cos(th), R0 * np.sin(th)], 1); sh = 48; k90 = np.roll(k0, sh // 2 * 2 * 0 + 24, axis=0)   # same outline, phase rotated by 90 degrees (24 of 96 vertices)
mid = 0.5 * (k0 + k90); rm = np.hypot(mid[:, 0], mid[:, 1])
print('6. two keel keys 90 deg apart, vertex-space blend at the midpoint: max radius %.3f (keys 1.450), mean radius %.3f (keys %.3f): the keel is %.0f%% of its height' % (rm.max(), rm.mean(), np.hypot(k0[:, 0], k0[:, 1]).mean(), 100 * (rm.max() - rm.mean()) / (1.45 - np.hypot(k0[:, 0], k0[:, 1]).mean())))
# 7. normal direction near the surface for w != h (|true| < 2 mm): angle between field gradient and the true polygon normal
for (w, h) in ((0.30, 0.12), (0.30, 0.06)):
    secw = lambda u, w=w, h=h: (np.full_like(u, w), np.full_like(u, h), np.full_like(u, 2.0)); fs = C.sweep_field(ctrl, secw, ds=0.004, up=(0, 0, 1), shape=circ)
    Pm = np.stack([np.full(40000, 0.3), rng.uniform(-1.2, 1.2, 40000) * w, rng.uniform(-1.2, 1.2, 40000) * w], 1); poly = circ * [w, h]; tr = C._poly_sdf(Pm[:, 2], -Pm[:, 1], poly)
    P0 = Pm[np.abs(tr) < 0.002][:600]; e = 1e-4
    gf = np.stack([(fs(P0 + np.eye(3)[k] * e) - fs(P0 - np.eye(3)[k] * e)) / (2 * e) for k in range(3)], 1)
    sd = lambda y_, z_: C._poly_sdf(z_, -y_, poly)   # world (y, z) -> true polygon distance; B = +z, N = -y
    gt = np.stack([np.zeros(len(P0)), (sd(P0[:, 1] + e, P0[:, 2]) - sd(P0[:, 1] - e, P0[:, 2])) / (2 * e), (sd(P0[:, 1], P0[:, 2] + e) - sd(P0[:, 1], P0[:, 2] - e)) / (2 * e)], 1)
    cosang = (gf * gt).sum(1) / np.maximum(np.linalg.norm(gf, axis=1) * np.linalg.norm(gt, axis=1), 1e-12); ang = np.degrees(np.arccos(np.clip(cosang, -1, 1)))
    print('7. w=%.2f h=%.2f: normal direction error at the surface: median %.2f deg, p95 %.2f, max %.2f; |grad| there %.2f..%.2f' % (w, h, np.median(ang), np.percentile(ang, 95), ang.max(), np.linalg.norm(gf, axis=1).min(), np.linalg.norm(gf, axis=1).max()))
# 8. the same w != h check through the keys / callable path (exact metric distance)
for (w, h) in ((0.15, 0.12), (0.30, 0.12), (0.30, 0.06)):
    secw = lambda u, w=w, h=h: (np.full_like(u, w), np.full_like(u, h), np.full_like(u, 2.0))
    fk = C.sweep_field(ctrl, secw, ds=0.004, up=(0, 0, 1), shape=[(0.0, circ), (1.0, circ)])
    Pm = np.stack([np.full(6000, 0.3), rng.uniform(-1.4, 1.4, 6000) * w, rng.uniform(-1.4, 1.4, 6000) * w], 1); poly = circ * [w, h]; true = C._poly_sdf(Pm[:, 2], -Pm[:, 1], poly)
    near = np.abs(true) < 0.03; er = np.abs(fk(Pm) - true)[near]; P0 = Pm[near][:800]; e = 1e-4
    gk = np.linalg.norm(np.stack([(fk(P0 + np.eye(3)[k] * e) - fk(P0 - np.eye(3)[k] * e)) / (2 * e) for k in range(3)], 1), axis=1)
    print('8. keys path w=%.2f h=%.2f: |field - true| median %.5f max %.5f m, |grad| %.3f..%.3f' % (w, h, np.median(er), er.max(), gk.min(), gk.max()))
# 9. cap_len: a flat fan (h tiny) with a round cap; how far past the last path point does the solid reach along the axis?
fan = lambda u: (np.full_like(u, 0.15), np.full_like(u, 0.01), np.full_like(u, 2.0))
xs = np.linspace(0.6, 0.75, 6000); pts = np.stack([xs, np.zeros_like(xs), np.zeros_like(xs)], 1)
for name, kw in (('cap_depth=1 (default)', {}), ('cap_depth=3', dict(cap_depth=3.0)), ('cap_len=0.05 m', dict(cap_len=0.05)), ('cap_len=0.05 m and cap_depth=9 (ignored)', dict(cap_len=0.05, cap_depth=9.0))):
    fc = C.sweep_field(ctrl, fan, ds=0.004, up=(0, 0, 1), cap='round', **kw); d = fc(pts); print('9. fan w=0.15 h=0.01 %-40s cap reaches %.4f m past the end (path ends at x=0.6)' % (name, xs[np.argmin(np.abs(d))] - 0.6))
