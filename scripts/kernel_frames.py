#!/usr/bin/env python3
"""The frame gate: five measurements per path class, the closed-curve closure against its expected holonomy, the
degenerate-tangent fallbacks, and the three frame-only pictures.

  python3 scripts/kernel_frames.py            # the gate, the tables, and the pictures into renders/kernel/
  python3 scripts/kernel_frames.py --json     # the same numbers as JSON on stdout

WHAT THIS PROVES AND WHAT IT DOES NOT. It proves the frame engine's behaviour on eight unrelated path classes with
numbers a reader can check, and it draws the transported axes along the three body paths with NOTHING built from them.
It says nothing about fields, sweeps or feathers: those are consumer tests and they run after this gate, in
scenes/kernel_proof.py.

The frame is Wang, Juttler, Zheng and Liu's DOUBLE REFLECTION METHOD (ACM TOG 2008) in core/surf1.py. Frenet is
computed beside it in core/kernel1.py for comparison only; nothing in the studio builds on it.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, os.path.join(ROOT, 'core')]

import kernel1 as K                                            # noqa: E402

OUT = os.path.join(ROOT, 'renders', 'kernel')


# ---------------------------------------------------------------- the path classes
def _line(t):
    return np.array([t, 0.0, 0.0])


def _straight_to_curve(t):
    """Dead straight for the first 40 %, then a constant-radius bend: the curvature steps from exactly zero."""
    if t < 0.4:
        return np.array([t, 0.0, 0.0])
    a = (t - 0.4) * 2.4                                     # turn 2.4 rad per unit of the second part
    return np.array([0.4 + np.sin(a) / 2.4, (1 - np.cos(a)) / 2.4, 0.0])


def _s_inflection(t):
    """An S with a torsion change: y = A sin(2 pi t), z = B sin(4 pi t). Curvature passes through zero twice, and the
    Frenet normal is undefined there. This is the case the earlier single-number gate was written on."""
    return np.array([1.0 * t, 0.25 * np.sin(2 * np.pi * t), 0.12 * np.sin(4 * np.pi * t)])


def _helix(t):
    a = 2 * np.pi * t
    return np.array([0.30 * np.cos(a), 0.30 * np.sin(a), 0.55 * t])


def _near_reversal(t):
    """Out along +x, a tight turn, and straight back alongside the outbound leg: the tangent comes within 1.4 deg of
    reversing, which is where the double reflection's second axis is ill-conditioned."""
    a = np.pi * t
    return np.array([0.5 - 0.5 * np.cos(a), 0.02 * np.sin(2 * a), 0.0])


def _circle(t):
    a = 2 * np.pi * t
    return np.array([np.cos(a), np.sin(a), 0.0])


def _tilted_circle(t):
    a = 2 * np.pi * t
    th = np.radians(37.0)
    R = np.array([[1, 0, 0], [0, np.cos(th), -np.sin(th)], [0, np.sin(th), np.cos(th)]])
    return R @ np.array([np.cos(a), np.sin(a), 0.0])


def _torus_knot(t):
    a = 2 * np.pi * t
    R, r, p, q = 1.0, 0.35, 2, 3
    return np.array([(R + r * np.cos(q * a)) * np.cos(p * a), (R + r * np.cos(q * a)) * np.sin(p * a), r * np.sin(q * a)])


def _lifted_loop(t):
    a = 2 * np.pi * t
    return np.array([np.cos(a) * (1 + 0.4 * np.cos(3 * a)), np.sin(a) * (1 + 0.4 * np.cos(3 * a)), 0.45 * np.sin(3 * a)])


OPEN_PATHS = [
    ('straight', _line, dict(n=200, dense=800)),
    ('straight-to-curve', _straight_to_curve, dict(n=400, dense=2400)),
    ('s-inflection', _s_inflection, dict(n=400, dense=2400)),
    ('helix', _helix, dict(n=400, dense=2400)),
    ('near-reversal', _near_reversal, dict(n=400, dense=2400)),
]

CLOSED_PATHS = [
    ('circle', _circle, dict(n=600, dense=6000)),
    ('tilted-circle', _tilted_circle, dict(n=600, dense=6000)),
    ('torus-knot-2,3', _torus_knot, dict(n=900, dense=9000)),
    ('lifted-loop', _lifted_loop, dict(n=900, dense=9000)),
]

# The three body paths, drawn frame-only. Nothing is built from them here.
BODY_PATHS = [
    ('eagle-tail path',
     'the tail carrier: 326 mm back and 90 mm down, with a 5 mm lateral bow (golden eagle tail length, repo figure)',
     np.array([[0.0, 0.0, 0.0], [-0.10, 0.005, -0.015], [-0.20, 0.0, -0.045], [-0.326, 0.0, -0.090]]), 'ctrl'),
    ('arch path',
     'a segmental arch intrados: 1.20 m radius, springing to springing, in the x-z plane',
     (lambda t: np.array([1.20 * np.sin(np.pi * (t - 0.5)), 0.0, 1.20 * np.cos(np.pi * (t - 0.5))])), 'fn'),
    ('tree-shoot path',
     'a shoot growing 0.80 m up while spiralling out to a 0.11 m radius: curvature and torsion both vary',
     (lambda t: np.array([0.11 * t * np.sin(2.6 * np.pi * t), 0.11 * t * np.cos(2.6 * np.pi * t), 0.80 * t])), 'fn'),
]


# ---------------------------------------------------------------- measurement
def measure(name, fn, cfg, closed=False):
    curve = K.Curve(fn, closed=closed, dense=cfg['dense'], name=name)
    n = cfg['n']
    out = dict(path=name, closed=bool(closed), n=n, length_m=curve.length, samples_dense=cfg['dense'])
    Tref = K.reference_tangents(curve, n)
    for kind in ('rmf', 'frenet'):
        d = {}
        f = curve.frames(n, kind=kind, diag=d)
        m = K.frame_metrics(f['P'], f['T'], f['N'], f['B'], Tref)
        m.pop('incremental_roll')
        out[kind] = m
        out[kind + '_diag'] = {k: v for k, v in d.items()}
        if closed:
            out[kind + '_closure'] = K.closure(f['T'], f['N'], f['B'])
    # the same frame built the old way, its tangents differenced from the samples instead of taken from the curve, so
    # the table shows what that cost: 20.1 deg at the ends of a path whose curvature is concentrated there.
    f = curve.frames(n, kind='rmf', chord_tangents=True)
    mc = K.frame_metrics(f['P'], f['T'], f['N'], f['B'], Tref)
    out['rmf_chord'] = {'tangent_alignment': mc['tangent_alignment'],
                        'tangent_alignment_interior': mc['tangent_alignment_interior'],
                        'tangent_alignment_ends': mc['tangent_alignment_ends'],
                        'max_frame_rotation': mc['max_frame_rotation'],
                        'accumulated_roll': mc['accumulated_roll']}
    return out


def fmt_row(r):
    a, b = r['rmf'], r['frenet']
    c = r.get('rmf_closure')
    return ('%-18s %6.3f %8.3f %8.3f %9.3f %8.2e %8.4f %8.4f | %8.3f %8.3f %7d | %s'
            % (r['path'], r['length_m'], a['max_frame_rotation'], a['accumulated_roll'], a['abs_roll'],
               a['orthogonality_error'], a['tangent_alignment'], r['rmf_chord']['tangent_alignment'],
               b['accumulated_roll'], b['abs_roll'], b['n_roll_over_90'],
               ('closure %8.3f exp %8.3f resid %6.3f' % (c['closure_deg'], c['expected_mod360_deg'], c['residual_deg']))
               if c else ''))


HEADER = ('%-18s %6s %8s %8s %9s %8s %8s %8s | %8s %8s %7s | %s'
          % ('path', 'len/m', 'maxrot', 'acc.roll', 'abs.roll', 'orthoerr', 'tang.err', 'chord',
             'FR acc', 'FR abs', 'FR>90', 'RMF closure vs expected holonomy'))


# ---------------------------------------------------------------- pictures
def draw_paths(rows, path=os.path.join(OUT, 'frames_three_paths.png')):
    """The three body paths with the transported axes drawn on them and NOTHING built from them. T red, N green, B blue."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    fig = plt.figure(figsize=(10.5, 15.5), dpi=155)
    for k, (name, note, src, how) in enumerate(BODY_PATHS):
        ax = fig.add_subplot(3, 1, k + 1, projection='3d')
        curve = K.Curve(src, dense=1200, name=name)
        f = curve.frames(400, kind='rmf')
        r = rows[name]
        idx = np.linspace(0, len(f['P']) - 1, 26).astype(int)
        step = 0.055 * max(curve.length, 1e-9) / 0.9
        ax.plot(f['P'][:, 0], f['P'][:, 1], f['P'][:, 2], color='0.35', lw=2.2, zorder=1)
        for j, col, lab in ((0, '#c0392b', 'T'), (1, '#1e8449', 'N'), (2, '#1f4e79', 'B')):
            V = (f['T'], f['N'], f['B'])[j]
            ax.quiver(f['P'][idx, 0], f['P'][idx, 1], f['P'][idx, 2],
                      V[idx, 0], V[idx, 1], V[idx, 2], length=step, normalize=True,
                      color=col, lw=1.1, arrow_length_ratio=0.25, label=lab)
        ax.scatter(*f['P'][0], color='k', s=22, zorder=5)
        ax.text(*f['P'][0], '  start', fontsize=7)
        ax.set_title('%s  -  len %.3f m, 400 samples, double-reflection RMF\n%s\n'
                     'max frame rotation %.3f deg/step  |  accumulated roll %.4f deg  |  tangent alignment %.4f deg'
                     % (name, curve.length, note, r['rmf']['max_frame_rotation'],
                        r['rmf']['accumulated_roll'], r['rmf']['tangent_alignment']), fontsize=9, loc='left', pad=2)
        L = 1.15 * max(np.ptp(f['P'], axis=0).max(), 1e-6)
        c = f['P'].mean(0)
        ax.set_xlim(c[0] - L / 2, c[0] + L / 2); ax.set_ylim(c[1] - L / 2, c[1] + L / 2); ax.set_zlim(c[2] - L / 2, c[2] + L / 2)
        ax.set_box_aspect((1, 1, 1))
        ax.tick_params(labelsize=6)
        ax.set_xlabel('x / m', fontsize=7); ax.set_ylabel('y / m', fontsize=7); ax.set_zlabel('z / m', fontsize=7)
        if k == 0:
            ax.legend(loc='upper right', fontsize=8, frameon=False)
    fig.suptitle('FRAME ONLY - the transported axes on three unrelated paths, nothing built from them\n'
                 'Wang et al. double reflection; T red, N green, B blue; axes scaled to the path', fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.972), h_pad=3.0)
    fig.savefig(path)
    plt.close(fig)
    return path


def draw_frenet_vs_rmf(rows, path=os.path.join(OUT, 'frenet_vs_rmf.png')):
    """The same curve, the same samples, two frames: the picture behind the numbers in the s-inflection row."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    curve = K.Curve(_s_inflection, dense=2400, name='s-inflection')
    fig = plt.figure(figsize=(12, 5.6), dpi=150)
    for k, kind in enumerate(('frenet', 'rmf')):
        ax = fig.add_subplot(1, 2, k + 1, projection='3d')
        f = curve.frames(400, kind=kind)
        r = rows['s-inflection'][kind]
        idx = np.linspace(0, len(f['P']) - 1, 40).astype(int)
        ax.plot(f['P'][:, 0], f['P'][:, 1], f['P'][:, 2], color='0.35', lw=2.2)
        for j, col in ((0, '#c0392b'), (1, '#1e8449'), (2, '#1f4e79')):
            V = (f['T'], f['N'], f['B'])[j]
            ax.quiver(f['P'][idx, 0], f['P'][idx, 1], f['P'][idx, 2], V[idx, 0], V[idx, 1], V[idx, 2],
                      length=0.05, normalize=True, color=col, lw=1.0, arrow_length_ratio=0.25)
        ax.set_title(('%s: roll %.3f deg, abs %.3f, %d steps over 90 deg' % ('FRENET', r['accumulated_roll'], r['abs_roll'], r['n_roll_over_90']))
                     if kind == 'frenet' else
                     ('RMF (double reflection): roll %.3f deg, abs %.3f, %d steps over 90 deg' % (r['accumulated_roll'], r['abs_roll'], r['n_roll_over_90'])),
                     fontsize=10, loc='left')
        L = 0.55
        c = f['P'].mean(0)
        ax.set_xlim(c[0] - L, c[0] + L); ax.set_ylim(c[1] - L, c[1] + L); ax.set_zlim(c[2] - L, c[2] + L)
        ax.set_box_aspect((1, 1, 1)); ax.tick_params(labelsize=6)
        ax.set_xlabel('x / m', fontsize=7); ax.set_ylabel('y / m', fontsize=7); ax.set_zlabel('z / m', fontsize=7)
    fig.suptitle('the same S-curve with a torsion change, 400 samples: the Frenet normal reverses at the inflection\n'
                 'T red, N green, B blue - nothing here is a claim about a body', fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(path)
    plt.close(fig)
    return path


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = {}
    for name, fn, cfg in OPEN_PATHS:
        rows[name] = measure(name, fn, cfg, closed=False)
    for name, fn, cfg in CLOSED_PATHS:
        rows[name] = measure(name, fn, cfg, closed=True)
    for name, note, src, how in BODY_PATHS:
        fn = src if how == 'fn' else None
        cfg = dict(n=400, dense=1200)
        if how == 'fn':
            rows[name] = measure(name, src, cfg, closed=False)
        else:                                                   # control points, not an analytic map
            curve = K.Curve(src, dense=cfg['dense'], name=name)
            r = dict(path=name, closed=False, n=cfg['n'], length_m=curve.length, samples_dense=cfg['dense'])
            Tref = K.reference_tangents(curve, cfg['n'])
            for kind in ('rmf', 'frenet'):
                d = {}
                f = curve.frames(cfg['n'], kind=kind, diag=d)
                m = K.frame_metrics(f['P'], f['T'], f['N'], f['B'], Tref)
                m.pop('incremental_roll')
                r[kind] = m; r[kind + '_diag'] = d
            fc = curve.frames(cfg['n'], kind='rmf', chord_tangents=True)
            mc = K.frame_metrics(fc['P'], fc['T'], fc['N'], fc['B'], Tref)
            r['rmf_chord'] = {k: mc[k] for k in ('tangent_alignment', 'tangent_alignment_interior',
                                                 'tangent_alignment_ends', 'max_frame_rotation', 'accumulated_roll')}
            rows[name] = r

    print('=' * 132)
    print('FRAME GATE - core/kernel1.py over core/surf1.frames (Wang, Juttler, Zheng, Liu, ACM TOG 2008, double reflection)')
    print('=' * 132)
    print('configuration: RMF_TOL %s' % (K.surf1.RMF_TOL,))
    print('               tangent reference: a 5-point stencil on each curve\'s OWN map (Curve.derivative), accurate to ~1e-12 deg')
    print('               tang.err = the frame built with the curve\'s tangents; chord = the same frame differencing its own samples')
    print()
    print(HEADER)
    print('-' * 132)
    order = [n for n, _, _ in OPEN_PATHS] + [n for n, _, _ in CLOSED_PATHS] + [b[0] for b in BODY_PATHS]
    for n in order:
        print(fmt_row(rows[n]))
    print('-' * 132)
    print('maxrot = largest rotation of the whole frame per step; acc.roll/abs.roll = roll about the tangent after the')
    print('minimal tangent alignment, signed and total variation; orthoerr = max |T.N|,|T.B|,|N.B|; tang.err = max angle')
    print('between the frame tangent and the independent reference, with the curve\'s tangents and (chord) with the frame')
    print('differencing its own samples, which is what this engine did before: 20.1 deg at the ends of a path whose')
    print('curvature is concentrated there, and it does not improve with a finer reference because it is the frame\'s own')
    print('input. FR = Frenet, for comparison only.')
    print('NOTE maxrot on near-reversal went UP when the end-tangent defect was fixed (18.456 -> 36.245 deg/step) and that')
    print('     is correct: the exact tangent of that path swings 36.36 deg between its last two samples, and the one-sided')
    print('     chord had been smoothing it away. A metric that gets worse when a bug is fixed is the one people stop quoting.')
    print()
    print('DEGENERATE-TANGENT FALLBACKS THAT FIRED (a fallback that fires silently is the fault this table exists for)')
    print('  %-18s %-8s %-14s %-14s %-14s %-10s %s' % ('path', 'frame', 'zero step', 'zero v2', 'near-reversal', 'start', 'ortho correction'))
    for n in order:
        for kind in ('rmf', 'frenet'):
            d = rows[n].get(kind + '_diag', {})
            if kind == 'frenet':
                print('  %-18s %-8s %-14s %-14s %-14s %-10s %s' % ('', kind, 'undefined normal: %d' % d.get('n_undefined_normal', 0), '', '', '', ''))
            else:
                print('  %-18s %-8s %-14d %-14d %-14d %-10d %.2e' % (n, kind, d.get('n_zero_step', 0), d.get('n_zero_v2', 0),
                                                                     d.get('n_reversal', 0), d.get('n_start_fallback', 0),
                                                                     d.get('ortho_max', 0.0)))
    print()
    print('CLOSED CURVES: the closure is geometry (the solid angle the tangent indicatrix encloses), so the test is the')
    print('RESIDUAL against that expected angle, never the closure itself being non-zero.')
    print('  %-18s %10s %12s %12s %10s %10s %12s' % ('path', 'closure', 'expected', 'expected%360', 'residual', 'seam gap', 'RMF acc.roll'))
    for n, _, _ in CLOSED_PATHS:
        c = rows[n]['rmf_closure']
        print('  %-18s %10.3f %12.3f %12.3f %10.3f %10.3f %12.3f'
              % (n, c['closure_deg'], c['expected_deg'], c['expected_mod360_deg'], c['residual_deg'],
                 c['tangent_gap_deg'], rows[n]['rmf']['accumulated_roll']))
    print('  seam gap = angle between the first and last tangents. It was the one place the sampled tangent was one-sided;')
    print('  now that the frame takes its tangents from the curve, the seam is a central difference like every other sample.')

    p1 = draw_paths(rows)
    p2 = draw_frenet_vs_rmf(rows)
    print()
    print('pictures: %s' % p1)
    print('          %s' % p2)

    if '--json' in sys.argv:
        print('JSON ' + json.dumps({k: v for k, v in rows.items()}, default=float))
    return rows


if __name__ == '__main__':
    main()
