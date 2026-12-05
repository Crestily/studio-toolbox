"""freeform1 proof body: a seat shell of three patches (seat pan, backrest, front waterfall), numbers only.
Run: python3 scenes/freeform1_seat.py   (writes out/freeform1_*.npz|png and prints every measurement)

The numbers are a parameter table. The body is a small stand-in for a chair seat's surfaces, built ONLY to give capability 1
one measurable, falsifiable exam. It is not the chair. Every call is a general freeform1 call.
"""
import os, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'core'))
import freeform1 as ff

T = dict(  # mm
    len_rows=5, across=7,
    y_front=0.0, y_rear=400.0,
    width=[330, 360, 400, 430, 440],         # seat width per row, front to rear
    dish=[8, 12, 17, 22, 26],                # across-the-seat dish depth per row (edges rise)
    crown=30.0,                              # along-the-length hump of the pan
    back_rows=[(95, 430, 215), (200, 455, 205), (330, 445, 195)],   # z, y, half width of back control rows
    back_wrap=34.0,                          # back edges curl forward
    back_alpha=0.2, front_alpha=0.25,
    front_rows=[(-45, -45, 0.97), (-90, -55, 0.93), (-125, -60, 0.90)],
)
CHECKS = {'ran': 0, 'failed': []}


def chk(name, ok, detail=''):
    CHECKS['ran'] += 1
    print(('  ok   ' if ok else '  FAIL ') + name + ('  ' + detail if detail else ''))
    if not ok:
        CHECKS['failed'].append(name)


def seat_pan():
    xs = np.linspace(-1, 1, T['across']); P = np.zeros((T['across'], T['len_rows'], 3))
    for j in range(T['len_rows']):
        y = T['y_front'] + (T['y_rear'] - T['y_front']) * j / (T['len_rows'] - 1)
        hw = T['width'][j] / 2
        crown = T['crown'] * (1 - ((y - 200) / 200) ** 2)
        for i, x in enumerate(xs):
            P[i, j] = (x * hw, y, crown + T['dish'][j] * x ** 2)
    return ff.NurbsSurface(P, name='pan')


def back_far_rows():
    xs = np.linspace(-1, 1, T['across']); rows = []
    for z, y, hw in T['back_rows']:
        rows.append([(x * hw, y - T['back_wrap'] * x ** 2, z) for x in xs])
    return np.array(rows)


def front_far_rows(pan):
    xs = np.linspace(-1, 1, T['across']); rows = []
    base = pan.P[:, 0]
    for dz, dy, s in T['front_rows']:
        rows.append([(b[0] * s, b[1] + dy, b[2] + dz) for b in base])
    return np.array(rows)


def main():
    t_all = time.time(); R = {}
    print('== 1. evaluator: analytic derivatives against finite differences, rational circle, basis partition of unity, affine invariance')
    rng = np.random.default_rng(1)
    S = ff.NurbsSurface(rng.normal(size=(6, 5, 3)), rng.uniform(.5, 2, (6, 5)), name='rand')
    worst = 0.0
    for u, v in rng.uniform(.05, .95, (30, 2)):
        d = S.derivs(u, v); h = 1e-5
        fd = [(S.point(u + h, v) - S.point(u - h, v)) / (2 * h), (S.point(u, v + h) - S.point(u, v - h)) / (2 * h),
              (S.derivs(u + h, v)[1] - S.derivs(u - h, v)[1]) / (2 * h), (S.derivs(u + h, v)[2] - S.derivs(u - h, v)[2]) / (2 * h),
              (S.derivs(u, v + h)[2] - S.derivs(u, v - h)[2]) / (2 * h)]
        an = [d[1], d[2], d[3], d[4], d[5]]
        worst = max(worst, max(np.abs(a - b).max() / (1 + np.abs(a).max()) for a, b in zip(an, fd)))
    chk('derivs Su Sv Suu Suv Svv match central differences on 30 random rational points', worst < 1e-6, 'worst rel %.2e' % worst)
    # exact quarter-circle in u (degree 2 rational), extruded linearly in v: radius must be 1 everywhere
    w = np.sqrt(2) / 2
    ring = np.array([[1, 0, 0], [1, 1, 0], [0, 1, 0]], float)
    P = np.stack([ring, ring + [0, 0, 2]], 1); W = np.array([[1, 1], [w, w], [1, 1]])
    C = ff.NurbsSurface(P, W, p=2, q=1, name='quarter')
    rr = max(abs(np.hypot(*C.point(u, .3)[:2]) - 1) for u in np.linspace(0, 1, 41))
    k1, k2, K, H = C.principal(.4, .5)
    chk('rational quarter circle is exactly radius 1 (weights are honoured)', rr < 1e-12, 'max |r-1| %.2e' % rr)
    chk('its principal curvatures are 1 and 0 (a cylinder)', sorted([abs(k1), abs(k2)]) [1] > 1 - 1e-9 and sorted([abs(k1), abs(k2)])[0] < 1e-9, 'k1 %.6f k2 %.2e' % (k1, k2))
    pu = 0.0; dz = 0.0
    for u in np.r_[rng.uniform(0, 1, 40), 0.0, 1.0]:
        i = ff.find_span(S.P.shape[0] - 1, S.p, u, S.U); Bd = ff.basis_ders(i, u, S.p, S.U, 2)
        pu = max(pu, abs(Bd[0].sum() - 1)); dz = max(dz, abs(Bd[1].sum()), abs(Bd[2].sum()))
    chk('basis functions sum to 1 and their first and second derivatives sum to 0 (42 parameters incl. both ends)', pu < 1e-12 and dz < 1e-9, 'sum-1 %.1e, deriv sums %.1e' % (pu, dz))
    Sc = ff.NurbsSurface(np.tile(np.array([3., -2., 5.]), (6, 5, 1)), rng.uniform(.5, 2, (6, 5)))
    chk('a net of one repeated point evaluates to that point with weights present (rational partition of unity)', max(np.linalg.norm(Sc.point(a, b) - [3, -2, 5]) for a, b in rng.uniform(0, 1, (30, 2))) < 1e-12)
    G = rng.normal(size=(7, 6, 3)); I = ff.interpolate_grid(G, name='interp')
    err = max(np.linalg.norm(I.point(*[np.interp(0, [0, 1], [0, 1])] * 2) - G[0, 0]), 0)
    # interpolation parameters are internal; reproduce grid corners and check the 4 corners exactly
    corners = max(np.linalg.norm(I.point(a, b) - G[i, j]) for (a, b, i, j) in
                  [(0, 0, 0, 0), (1, 0, -1, 0), (0, 1, 0, -1), (1, 1, -1, -1)])
    chk('interpolate_grid passes through the grid corners', corners < 1e-10, '%.2e' % corners)

    print('== 2. the body: pan (G0 start), backrest (G2 off the rear edge), waterfall (G1 off the front edge)')
    pan = seat_pan()
    back = ff.continue_surface(pan, 'v1', T['back_alpha'], 2, back_far_rows(), name='back')
    front = ff.continue_surface(pan, 'v0', T['front_alpha'], 1, front_far_rows(pan), name='front')
    panr = pan.reversed_v()
    jb = ff.measure_join(pan, 'v1', back, 'v0')
    jf = ff.measure_join(panr, 'v1', front, 'v0')
    R['jb'], R['jf'] = jb, jf
    print('  pan|back  (built G2, alpha %.2f): stations %d  g0 %.2e mm  g1 %.2e deg  g2 dS %.2e /mm  rel %.2e   (|S| scale %.3e /mm)' %
          (T['back_alpha'], jb['stations'], jb['g0_gap_max'], jb['g1_deg_max'], jb['g2_dS_max'], jb['g2_rel'], jb['s_scale']))
    print('  pan|front (built G1, alpha %.2f): stations %d  g0 %.2e mm  g1 %.2e deg  g2 dS %.2e /mm  rel %.2e   (|S| scale %.3e /mm)' %
          (T['front_alpha'], jf['stations'], jf['g0_gap_max'], jf['g1_deg_max'], jf['g2_dS_max'], jf['g2_rel'], jf['s_scale']))
    chk('back join is G0 (gap < 1e-9 mm)', jb['g0_gap_max'] < 1e-9)
    chk('back join is G1 (normal angle < 1e-6 deg)', jb['g1_deg_max'] < 1e-6)
    chk('back join is G2 (shape operator difference < 1e-6 of scale)', jb['g2_rel'] < 1e-6)
    chk('front join is G0 and G1', jf['g0_gap_max'] < 1e-9 and jf['g1_deg_max'] < 1e-6)
    chk('front join is NOT G2 (built G1 only; instrument must see the curvature jump, rel > 1e-3)', jf['g2_rel'] > 1e-3, 'rel %.3e' % jf['g2_rel'])

    print('== 3. the instrument must bite: negative controls and invariances')
    naive = ff.continue_surface(pan, 'v1', 1.0, 0, back_far_rows(), name='naive')
    jn = ff.measure_join(pan, 'v1', naive, 'v0')
    print('  naive join (shared edge only): g0 %.2e mm  g1 %.3f deg  g2 rel %.3f' % (jn['g0_gap_max'], jn['g1_deg_max'], jn['g2_rel']))
    chk('naive join is G0 but the instrument reports its G1 angle > 1 deg', jn['g0_gap_max'] < 1e-9 and jn['g1_deg_max'] > 1.0)
    jr = ff.measure_join(back, 'v0', pan, 'v1')
    chk('symmetry: measuring (B, A) gives the same G1 and G2 as (A, B)',
        abs(jr['g1_deg_max'] - jb['g1_deg_max']) < 1e-6 and abs(jr['g2_dS_max'] - jb['g2_dS_max']) < 1e-9,
        'dg1 %.2e dg2 %.2e' % (abs(jr['g1_deg_max'] - jb['g1_deg_max']), abs(jr['g2_dS_max'] - jb['g2_dS_max'])))
    jo = ff.measure_join(pan, 'v0', front, 'v0')      # un-reversed pan against the front patch: normals opposed
    print('  orientation check (pan un-reversed vs front): g1 %.1f deg' % jo['g1_deg_max'])
    chk('a neighbour with opposed normals reads ~180 deg, it is not silently flipped', jo['g1_deg_max'] > 179.0)
    flipped = ff.NurbsSurface(back.P[::-1], None, back.U, back.V, back.p, back.q, 'back~u')
    jfl = ff.measure_join(pan, 'v1', flipped, 'v0')
    chk('a neighbour with reversed u direction reads a G0 gap > 1 mm', jfl['g0_gap_max'] > 1.0, 'gap %.1f mm' % jfl['g0_gap_max'])
    # geometric, not parametric: for alpha != 1 the v-derivatives differ across the edge, yet G2 holds
    ua = 0.37; va = pan.V[-pan.q - 1]
    dA = pan.derivs(ua, va)[2]; dB = back.derivs(ua, back.V[back.q])[2]
    print('  |Sv| pan %.3f  |Sv| back %.3f   ratio %.4f (alpha %.2f)' % (np.linalg.norm(dA), np.linalg.norm(dB), np.linalg.norm(dB) / np.linalg.norm(dA), T['back_alpha']))
    chk('the join is geometric: |Sv| ratio equals alpha, so it is NOT parametric C1', abs(np.linalg.norm(dB) / np.linalg.norm(dA) - T['back_alpha']) < 1e-9)
    for al in (0.4, 1.0, 2.5):
        b2 = ff.continue_surface(pan, 'v1', al, 2, back_far_rows(), name='b%.1f' % al)
        m = ff.measure_join(pan, 'v1', b2, 'v0')
        chk('G2 holds for alpha %.1f (g1 %.1e deg, g2 rel %.1e)' % (al, m['g1_deg_max'], m['g2_rel']), m['g1_deg_max'] < 1e-6 and m['g2_rel'] < 1e-6)

    print('== 4. two-directional curvature is a number, not a picture')
    cr = ff.curvature_report(pan, 7, 7)
    k1, k2, K = cr['k1'], cr['k2'], cr['K']
    mid = k1.shape[0] // 2
    print('  pan principal curvatures (1/m) along the centreline, front to rear:')
    for j in range(k1.shape[1]):
        print('    v=%.2f  k1 %8.3f  k2 %8.3f  K %9.3f' % (cr['vs'][j], k1[mid, j] * 1000, k2[mid, j] * 1000, K[mid, j] * 1e6))
    crb = ff.curvature_report(back, 7, 7)
    print('  back k1 range %.3f..%.3f /m, k2 range %.3f..%.3f /m' % (crb['k1'].min() * 1000, crb['k1'].max() * 1000, crb['k2'].min() * 1000, crb['k2'].max() * 1000))
    chk('pan curves both ways: |k1| and |k2| both > 0.2 /m somewhere', (np.abs(k1) > 0.2e-3).any() and (np.abs(k2) > 0.2e-3).any())
    s1 = (k1[mid].max() - k1[mid].min()) * 1000; s2 = (k2[mid].max() - k2[mid].min()) * 1000
    print('  centreline spread: k1 %.3f /m, k2 %.3f /m' % (s1, s2))
    chk('pan k1 varies along its length (spread > 0.5 /m, the threshold written BEFORE the first run)', s1 > 0.5, 'spread %.3f /m' % s1)
    chk('pan k2 varies along its length (spread > 0.5 /m, same threshold applied to the other direction)', s2 > 0.5, 'spread %.3f /m' % s2)
    widths = []
    for v in np.linspace(pan.V[pan.q], pan.V[-pan.q - 1], 5):
        xs = np.array([pan.point(u, v)[0] for u in np.linspace(0, 1, 41)]); widths.append(xs.max() - xs.min())
    print('  pan width at 5 stations front to rear (mm): ' + ' '.join('%.1f' % w for w in widths))
    chk('pan width varies along length (> 80 mm between ends)', max(widths) - min(widths) > 80)
    chk('curvature sign: back is not developable (Gaussian curvature nonzero somewhere, |K| > 1e-9 /mm2)', (np.abs(crb['K']) > 1e-9).any())

    print('== 5. coons: a patch from four boundary curves, with the fit error against the rule')
    c0 = lambda u: np.array([100 * u, 0, 12 * np.sin(np.pi * u)]); c1 = lambda u: np.array([100 * u, 80, 5 * np.sin(2 * np.pi * u)])
    d0 = lambda v: np.array([0, 80 * v, 0 + 0 * v]); d1 = lambda v: np.array([100, 80 * v, 0 + 0 * v])
    Cp, rep = ff.coons_patch(c0, c1, d0, d1, n=17)
    print('  coons fit n=%d: off-rule max %.3e mm mean %.3e mm over %d probes' % (rep['n'], rep['off_surface_max'], rep['off_surface_mean'], rep['probes']))
    chk('coons NURBS fit is within 0.01 mm of the Coons rule at 200 unseen points', rep['off_surface_max'] < 0.01, '%.3e' % rep['off_surface_max'])
    e0 = np.max(np.linalg.norm(Cp.edge('v0', 33) - np.array([c0(t) for t in np.linspace(0, 1, 33)]), axis=1))
    print('  coons v0 edge vs the c0 curve at equal u: %.3e mm' % e0)
    chk('coons boundary edge reproduces its curve at equal u within 0.01 mm', e0 < 0.01)
    try:
        ff.coons_patch(lambda u: np.array([u, 0, 0.]), lambda u: np.array([u, 1, 0.]), lambda v: np.array([0.5, v, 0.]), lambda v: np.array([1, v, 0.]), n=5)
        chk('coons refuses boundary curves that disagree at a corner', False)
    except ValueError as e:
        chk('coons refuses boundary curves that disagree at a corner', 'disagree' in str(e))

    print('== 6. cost')
    t0 = time.time(); V, F = back.mesh(48, 48); tm = time.time() - t0
    t0 = time.time(); ff.measure_join(pan, 'v1', back, 'v0'); tj = time.time() - t0
    print('  build 3 patches + all checks %.2f s; mesh 48x48 (%d tris) %.2f s; measure_join (%d stations) %.2f s; ledger %s' %
          (time.time() - t_all, len(F), tm, jb['stations'], tj, ff.ledger()))
    out = os.path.join(HERE, '..', 'out'); os.makedirs(out, exist_ok=True)
    meshes = {}
    for s in (pan, back, front):
        Vv, Ff = s.mesh(40, 40); meshes[s.name + '_V'] = Vv; meshes[s.name + '_F'] = Ff
    np.savez(os.path.join(out, 'freeform1_seat.npz'), **meshes)
    try:
        import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
        from mpl_toolkits.mplot3d import Axes3D  # noqa
        fig = plt.figure(figsize=(12, 5))
        for k, (el, az) in enumerate(((22, -60), (5, -90))):
            ax = fig.add_subplot(1, 2, k + 1, projection='3d')
            for s, c in ((pan, 'tab:blue'), (back, 'tab:green'), (front, 'tab:orange')):
                G = s.grid(24, 24); ax.plot_surface(G[..., 0], G[..., 1], G[..., 2], color=c, alpha=.85, linewidth=0.2, edgecolor='k')
            ax.view_init(el, az); ax.set_box_aspect((1, 1.2, 1)); ax.set_axis_off()
        fig.suptitle('freeform1 proof: pan (blue) | back G2 (green) | front G1 (orange)')
        fig.savefig(os.path.join(out, 'freeform1_seat.png'), dpi=110); plt.close(fig)
    except Exception as e:  # noqa: BLE001
        print('  render skipped:', e)
    print('CHECKS EXECUTED: %d   FAILED: %d %s' % (CHECKS['ran'], len(CHECKS['failed']), CHECKS['failed']))
    return 1 if CHECKS['failed'] else 0


if __name__ == '__main__':
    sys.exit(main())
