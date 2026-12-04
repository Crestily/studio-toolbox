"""Finite + gradient check for every tool added after r3."""
import numpy as np, core9 as C

n = 24
xs = np.linspace(-1.2, 1.2, n); ys = np.linspace(-0.8, 0.8, n); zs = np.linspace(0.0, 1.2, n)
X, Y, Z = np.meshgrid(xs, ys, zs, indexing='ij')
P = np.stack([X.ravel(), Y.ravel(), Z.ravel()], -1)
body = C.sphere(P, C.V3(0, 0, 0.6), 0.5)
line = [(0.0, -0.6, 0.75), (0.0, 0.0, 0.8), (0.0, 0.6, 0.72)]

def gradmax(f):
    g = np.zeros_like(P)
    for k in range(3):
        e = np.zeros(3); e[k] = 1e-4
        g[:, k] = (f(P + e) - f(P - e)) / 2e-4
    return float(np.linalg.norm(g, axis=1).max())

cases = {
 'smin_safe':      lambda Q: C.smin_safe(body, C.sphere(Q, C.V3(0.4, 0, 0.7), 0.3), 0.05),
 'smax_safe':      lambda Q: C.smax_safe(body, C.sphere(Q, C.V3(0.4, 0, 0.7), 0.3), 0.05),
 'plan_taper_above': lambda Q: C.plan_taper_above(body, Q, 0.5, 0.9, 0.5, 0.3, 0.02),
 'skin_inset':     lambda Q: C.skin_inset(body, Q, C.box(Q, C.V3(0, 0.5, 0.7), C.V3(0.25, 0.1, 0.2), 0.02), 0.01, 0.002),
 'opening_lip':    lambda Q: C.opening_lip(body, Q, (0.0, 0.6), 0.28, 0.026, 0.014, 0.30),
 'wrapped_cut':    lambda Q: C.wrapped_cut(body, Q, line, 0.02, 0.03, 0.2, 0.002),
 'character_line': lambda Q: C.character_line(body, Q, line, 0.01, 0.008, 0.1, 0.001),
 'crease_join':    lambda Q: C.crease_join(body, C.sphere(Q, C.V3(0.45, 0, 0.55), 0.3), 0.01),
 'chamfer_edge':   lambda Q: C.chamfer_edge(body, Q, (0, 1, 0), (0, 0.55, 0.6), 0.02),
 'dome':           lambda Q: C.dome(body, Q, (0.0, 0.0), 0.35, 0.03, 'z', 0.004),
 'plan_clamp':     lambda Q: C.plan_clamp(body, Q, C.curve([(-1.2, 0.45), (0.0, 0.5), (1.2, 0.30)]), -1.2, 1.2, 'x', 0.02),
 'panel_gap':      lambda Q: C.panel_gap(body, Q, line, 0.003, 0.005),
 'fender_flare':   lambda Q: C.fender_flare(body, Q, (0.45, 0.45), 0.4, 0.04, 0.01),
 'spoked_wheel':   lambda Q: C.spoked_wheel(Q, (0.0, 0.0, 0.3), 0.34, 0.07, 5, 0.02, 0.03, 0.11, 'y', 0.02),
 'subtract_shape': lambda Q: C.subtract_shape(body, C.sphere(Q, C.V3(0, 0, 0.6), 0.35)),
}
bad = 0
for k, f in cases.items():
    d = f(P); gm = gradmax(f)
    ok = np.isfinite(d).all() and gm < 3.0
    bad += (not ok)
    print('%-16s finite=%-5s min=%7.3f max=%6.3f gradmax=%5.2f %s' % (k, np.isfinite(d).all(), d.min(), d.max(), gm, 'OK' if ok else 'CHECK'))
print('\n%d/%d ok, tools=%d' % (len(cases) - bad, len(cases), C.tool_report()[0]))

# second batch
line2 = [(0.0, -0.5, 0.5), (0.0, 0.0, 0.55), (0.0, 0.5, 0.5)]
more = {
 'section_loft':  lambda Q: C.section_loft(Q, 'x', -1.2, 1.2, C.curve([(-1.2, 0.9), (1.2, 0.9)]), C.curve([(-1.2, 0.0), (1.2, 0.0)]), C.curve([(-1.2, 0.6), (1.2, 0.4)]), 0.05, lean=(0.5, 1.0, 0.55, 0.30), roof_r=0.03),
 'canopy_shell':  lambda Q: C.canopy_shell(Q, -0.6, 0.6, 0.5, 1.1, 0.7, 0.5, 0.02),
 'recess_frame':  lambda Q: C.recess_frame(body, Q, C.box(Q, C.V3(0, 0.5, 0.7), C.V3(0.25, 0.1, 0.2), 0.02), 0.012, 0.02),
 'blade_cut':     lambda Q: C.blade_cut(body, Q, (0, 1, 0), (0, 0.45, 0.7), 0.03, 0.03),
 'lip_blade':     lambda Q: C.lip_blade(Q, line2, 0.014, 0.03),
}
for k, f in more.items():
    d = f(P); gm = gradmax(f)
    print('%-16s finite=%-5s min=%7.3f max=%6.3f gradmax=%5.2f %s' % (k, np.isfinite(d).all(), d.min(), d.max(), gm, 'OK' if (np.isfinite(d).all() and gm < 3) else 'CHECK'))
print('tools now', C.tool_report()[0])
lg = C.Lights3([(0.2, 1.25, 0.9, 0.38, 5.0, 1, 0.55), (0.0, 0.2, 0.3, 0.2, 1.0, -1)])
print('Lights3 ok, boxes', len(lg.boxes))
