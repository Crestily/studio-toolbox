"""Finite + gradient check for every tool in core11 (phase 1 and phase 2)."""
import numpy as np, core11 as C

n = 22
xs = np.linspace(-0.9, 0.9, n); ys = np.linspace(-0.7, 0.7, n); zs = np.linspace(-0.1, 1.3, n)
X, Y, Z = np.meshgrid(xs, ys, zs, indexing='ij')
P = np.stack([X.ravel(), Y.ravel(), Z.ravel()], -1)
body = C.sphere(P, C.V3(0, 0, 0.6), 0.5)
other = C.sphere(P, C.V3(0.42, 0, 0.72), 0.3)
pts3 = [(0.0, -0.6, 0.75), (0.0, 0.0, 0.8), (0.0, 0.6, 0.72)]
sec = [(0.0, 0.0, 0.0, 0.10, 0.20), (0.4, 0.0, 0.0, 0.16, 0.24), (1.2, 0.02, 0.0, 0.09, 0.14)]


def gradmax(f):
    g = np.zeros_like(P)
    for k in range(3):
        e = np.zeros(3); e[k] = 1e-4
        g[:, k] = (f(P + e) - f(P - e)) / 2e-4
    return float(np.linalg.norm(g, axis=1).max())


cases = {
 'blend_round':    lambda Q: C.blend(body, other, 0.06, 'round'),
 'blend_tight':    lambda Q: C.blend(body, other, 0.06, 'tight'),
 'blend_sharp':    lambda Q: C.blend(body, other, 0.06, 'sharp'),
 'blend_chamfer':  lambda Q: C.blend(body, other, 0.06, 'chamfer'),
 'blend_wide':     lambda Q: C.blend(body, other, 0.06, 'wide'),
 'blend_sub':      lambda Q: C.blend(body, other, 0.06, 'round', 'subtract'),
 'bound_blend':    lambda Q: C.bound_blend(C.sphere(Q, C.V3(0, 0, 0.6), 0.5), C.sphere(Q, C.V3(0.42, 0, 0.72), 0.3), 0.06, bound=(Q[:, 2] - 0.55), profile='round'),
 'bound_sub':      lambda Q: C.bound_blend(C.sphere(Q, C.V3(0, 0, 0.6), 0.5), C.sphere(Q, C.V3(0.42, 0, 0.72), 0.3), 0.06, bound=(Q[:, 2] - 0.55), mode='subtract'),
 'warp_twist':     lambda Q: C.sphere(C.warp_twist(Q, 'z', 2.4), C.V3(0, 0, 0.6), 0.4),
 'warp_bend':      lambda Q: C.capsule(C.warp_bend(Q, 'x', 'z', 1.2), C.V3(-0.4, 0, 0.5), C.V3(0.4, 0, 0.5), 0.06),
 'warp_taper':     lambda Q: C.sphere(C.warp_taper(Q, 'z', 0.2, 1.0, 1.0, 0.5), C.V3(0, 0, 0.6), 0.4) * C.warp_taper_scale(Q, 'z', 0.2, 1.0, 1.0, 0.5),
 'warp_shear':     lambda Q: C.sphere(C.warp_shear(Q, 'z', 'x', 0.4), C.V3(0, 0, 0.6), 0.4),
 'repeat_field':   lambda Q: C.repeat_field(lambda R: C.sphere(R, C.V3(0, 0, 0.6), 0.08),
                                            cell=(0.2, 0.2, 1.0), count=(5, 5, 1), center=(0, 0, 0.6))(Q),
 'loft_sections':  lambda Q: C.loft_sections(Q, 'z', sec, power=2.0, cap=0.03),
 'taper_capsule':  lambda Q: C.taper_capsule(Q, (0.0, 0.0, 0.2), (0.1, 0.0, 1.0), 0.12, 0.03),
 'cavity':         lambda Q: C.cavity(body, Q, (0.5, 0.0, 0.6), (0.12, 0.10), 0.05, axis='x', rim=0.02, rim_h=0.006),
 'cavity_gated':   lambda Q: C.cavity(body, Q, (0.5, 0.0, 0.6), (0.12, 0.10), 0.05, axis='x', gate=(Q[:, 1] - 0.0)),
 'swept_sheet':    lambda Q: C.swept_sheet(Q, pts3, half_w=0.05, half_t=0.008, taper=(1.0, 0.4), twist=0.6),
 'shell_offset':   lambda Q: C.shell_offset(body, Q, 0.03, region=(Q[:, 2] - 0.6), rim=0.02, rim_h=0.01),
 'jointed_chain':  lambda Q: C.jointed_chain(Q, [(0, 0, 0.2), (0, 0, 0.6), (0.3, 0, 0.9)], [0.09, 0.07, 0.03], crease=0.006, crease_w=0.02),
 'jointed_smooth': lambda Q: C.jointed_chain(Q, [(0, 0, 0.2), (0, 0, 0.6), (0.3, 0, 0.9)], [0.09, 0.07, 0.03], k=0.05),
 'planar_cut':     lambda Q: C.planar_cut(body, Q, (0.6, 0.0, 0.8), 0.55, gate=(Q[:, 1] - 0.1), depth=0.12),
 'revolve':        lambda Q: C.revolve(Q, 'z', (0, 0, 0), [(0, 0), (0.25, 0), (0.25, 0.5), (0.12, 1.0), (0, 1.0)]),
 'revolve_wall':   lambda Q: C.revolve(Q, 'z', (0, 0, 0), [(0, 0), (0.25, 0), (0.25, 0.5), (0.12, 1.0), (0, 1.0)], wall=0.02),
}
bad = 0
for k, f in cases.items():
    d = f(P); gm = gradmax(f)
    ok = np.isfinite(d).all() and gm < 3.0
    bad += (not ok)
    print('%-15s finite=%-5s min=%7.3f max=%6.3f gradmax=%5.2f %s' % (k, np.isfinite(d).all(), d.min(), d.max(), gm, 'OK' if ok else 'CHECK'))
# far-field check: a shape tool must never claim material far away from its own geometry.
# This is the check that would have caught swept_sheet leaking a thin shell across the whole box.
rng = np.random.default_rng(3)
dv = rng.normal(size=(3000, 3)); dv /= np.linalg.norm(dv, axis=1)[:, None]
FAR = dv * rng.uniform(1.5, 2.2, (3000, 1)) + np.array([0.0, 0.0, 0.5])
B = lambda Q: C.sphere(Q, C.V3(0, 0, 0.6), 0.5)
pure = {
 'blend':         lambda Q: C.blend(B(Q), C.sphere(Q, C.V3(0.42, 0, 0.72), 0.3), 0.06, 'round'),
 'bound_blend':   lambda Q: C.bound_blend(B(Q), C.sphere(Q, C.V3(0.42, 0, 0.72), 0.3), 0.06, bound=(Q[:, 2] - 0.55)),
 'warp_twist':    lambda Q: C.sphere(C.warp_twist(Q, 'z', 2.4), C.V3(0, 0, 0.6), 0.4),
 'warp_bend':     lambda Q: C.capsule(C.warp_bend(Q, 'x', 'z', 1.2), C.V3(-0.4, 0, 0.5), C.V3(0.4, 0, 0.5), 0.06),
 'repeat_field':  lambda Q: C.repeat_field(lambda R: C.sphere(R, C.V3(0, 0, 0.6), 0.08), cell=(0.2, 0.2, 1.0), count=(5, 5, 1), center=(0, 0, 0.6))(Q),
 'loft_sections': lambda Q: C.loft_sections(Q, 'z', sec, power=2.0, cap=0.03),
 'taper_capsule': lambda Q: C.taper_capsule(Q, (0.0, 0.0, 0.2), (0.1, 0.0, 1.0), 0.12, 0.03),
 'cavity':        lambda Q: C.cavity(B(Q), Q, (0.5, 0.0, 0.6), (0.12, 0.10), 0.05, axis='x', rim=0.02, rim_h=0.006),
 'swept_sheet':   lambda Q: C.swept_sheet(Q, pts3, half_w=0.05, half_t=0.008, taper=(1.0, 0.4), twist=0.6),
 'shell_offset':  lambda Q: C.shell_offset(B(Q), Q, 0.03, region=(Q[:, 2] - 0.6), rim=0.02, rim_h=0.01),
 'jointed_chain': lambda Q: C.jointed_chain(Q, [(0, 0, 0.2), (0, 0, 0.6), (0.3, 0, 0.9)], [0.09, 0.07, 0.03], crease=0.006, crease_w=0.02),
 'planar_cut':    lambda Q: C.planar_cut(B(Q), Q, (0.6, 0.0, 0.8), 0.55, gate=(Q[:, 1] - 0.1), depth=0.12),
 'revolve':       lambda Q: C.revolve(Q, 'z', (0, 0, 0), [(0, 0), (0.25, 0), (0.25, 0.5), (0.12, 1.0), (0, 1.0)]),
}
far_bad = []
for k, f in pure.items():
    d = f(FAR)
    if not np.isfinite(d).all() or (d < 0.05).any():
        far_bad.append((k, round(float(d.min()), 4)))
print('far-field: %d/%d clean%s' % (len(pure) - len(far_bad), len(pure),
                                    '' if not far_bad else '  BAD ' + str(far_bad)))

raw = lambda Q: C.sphere(C.warp_taper(Q, 'z', 0.2, 1.0, 1.0, 0.5), C.V3(0, 0, 0.6), 0.4)
print('INFO warp_taper without its scale helper: gradmax=%.2f (overestimates distance, so always\n'
      '     multiply a narrowed warp by warp_taper_scale)' % gradmax(raw))
print('\n%d/%d ok, tools=%d' % (len(cases) - bad, len(cases), C.tool_report()[0]))
