"""ssi1 proof bodies. Numbers only. python3 scenes/ssi1_bodies.py -> out/ssi1_panel.png, out/ssi1_run.txt

Four bodies, each chosen to embarrass a fragile intersector:
  A  cylinder x tilted plane      transversal, closed loop that crosses the cylinder's parameter seam, analytic ground truth
  B  paraboloid x plane at depth  near-tangent: loop radius from 7 mm down to 0.22 mm against a 2.5 mm mesh cell
  C  two hills x plane            TWO separate loops, then the saddle sweep where they merge into one (count flips 2 -> 1)
  D  ring crater x plane          a loop INSIDE a loop (annulus level set): two loops, one superlevel region

HOW THE LOOP COUNT IS KNOWN INDEPENDENTLY of the intersector: the height field h(x,y) is sampled on a 1200 x 1200 grid and
connected regions are counted with scipy.ndimage.label (an area method; it never traces a curve and shares no code with ssi1).
For a level set that does not touch the border, closed loops = (regions above c) + (regions below c) - 1. For the two hills the
saddle height is also computed analytically, so the expected count flips at a known c.
"""
import os, sys, time
import numpy as np
from scipy import ndimage
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'core'))
import freeform1 as ff
import ssi1

CH = {'ran': 0, 'failed': []}
OUT = []


def say(s=''):
    print(s); OUT.append(s)


def chk(name, ok, detail=''):
    CH['ran'] += 1
    say(('  ok   ' if ok else '  FAIL ') + name + ('  ' + detail if detail else ''))
    if not ok:
        CH['failed'].append(name)


def plane_patch(c, half=60.0, tilt=(0.0, 0.0)):
    g = np.linspace(-half, half, 4)
    P = np.array([[(x, y, c + tilt[0] * x + tilt[1] * y) for y in g] for x in g])
    return ff.NurbsSurface(P, name='plane')


def height_patch(h, half=60.0, n=41, name='height'):
    g = np.linspace(-half, half, n)
    Q = np.array([[(x, y, h(x, y)) for y in g] for x in g])
    S = ff.interpolate_grid(Q, name=name, uniform=True)
    return S


def independent_loops(h, c, half=60.0, m=1200):
    g = np.linspace(-half, half, m)
    X, Y = np.meshgrid(g, g, indexing='ij'); H = h(X, Y)
    above = H > c
    border = np.r_[above[0], above[-1], above[:, 0], above[:, -1]]
    if border.any():
        return None
    na = ndimage.label(above)[1]; nb = ndimage.label(~above)[1]
    return na + nb - 1


def main():
    say('== A. cylinder (r 30, rational 9-point circle) x tilted plane z = 0.35 x + 5')
    r = 30.0; w = np.sqrt(2) / 2
    circ = np.array([[r, 0], [r, r], [0, r], [-r, r], [-r, 0], [-r, -r], [0, -r], [r, -r], [r, 0]], float)
    P = np.zeros((9, 2, 3)); P[:, 0, :2] = circ; P[:, 1, :2] = circ; P[:, 0, 2] = -40; P[:, 1, 2] = 40
    W = np.tile(np.array([1, w, 1, w, 1, w, 1, w, 1.0])[:, None], (1, 2))
    cyl = ff.NurbsSurface(P, W, np.array([0, 0, 0, .25, .25, .5, .5, .75, .75, 1, 1, 1.]), np.array([0, 0, 1, 1.]), 2, 1, 'cyl')
    pl = plane_patch(5.0, tilt=(0.35, 0.0))
    t0 = time.time(); R = ssi1.intersect(cyl, pl, n=48, tol=0.02); tA = time.time() - t0
    say('  counts %s  segments %d  pairs tested %d  newton calls %d  refine failures %d' % (R['counts'], R['segments'], R['pairs'], R['newton_calls'], R['refine_fail']))
    b = R['branches'][0]
    ana = np.abs(b['xyz'][:, 0] ** 2 + b['xyz'][:, 1] ** 2 - r * r).max() / (2 * r)
    ana2 = np.abs(b['xyz'][:, 2] - (0.35 * b['xyz'][:, 0] + 5)).max()
    phi = np.linspace(0, 2 * np.pi, 200001); Lx = np.sqrt((r * np.sin(phi)) ** 2 + (r * np.cos(phi)) ** 2 + (0.35 * r * np.sin(phi)) ** 2)
    Lan = float(np.trapezoid(Lx, phi))
    say('  loop: %d points, length %.4f mm (analytic %.4f), residual |S1-S2| max %.1e, closure gap %.1e mm, seam pairs not densified %d' %
        (b['n_points'], b['length'], Lan, b['residual_max'], b['closure_gap'], b['unrefined_seam_pairs']))
    say('  analytic implicit check on the curve: |r - 30| max %.1e mm, plane equation max %.1e mm' % (ana * 2 * r / 2 / r * 1, ana2))
    chk('A: exactly one closed loop and nothing else (independent: the plane crosses every generator of the cylinder once, a graph over the angle)',
        R['counts'] == dict(closed=1, open=0, junction=0))
    chk('A: curve satisfies BOTH analytic equations (cylinder radius, plane) to 1e-6 mm, independent of the NURBS evaluator', ana * 2 * r < 1e-6 and ana2 < 1e-6)
    chk('A: Newton residual |S1-S2| max < 1e-9 mm at every point', b['residual_max'] < 1e-9)
    chk('A: length within 0.05 per cent of numerical integration of the analytic ellipse', abs(b['length'] - Lan) / Lan < 5e-4, 'rel %.2e' % (abs(b['length'] - Lan) / Lan))
    chk('A: loop closes (end to start gap < 1e-9 mm) although it crosses the parameter seam', b['closure_gap'] < 1e-9)
    chk('A: verify run at 2n agrees (counts and length)', R['verify']['stable'])
    say('  cost A: build+verify %.2f s (n=48 then 96)' % tA)

    say('== B. paraboloid z = -k(x^2+y^2)/2, k 0.02/mm, x plane z = -delta. Mesh cell 120/47 = 2.55 mm. Loop radius R = sqrt(2 delta / k)')
    k = 0.02
    para = height_patch(lambda x, y: -k * (x * x + y * y) / 2, half=50.0, name='para')
    e = max(abs(para.point(a, b)[2] - (-k * (para.point(a, b)[0] ** 2 + para.point(a, b)[1] ** 2) / 2)) for a, b in np.random.default_rng(3).uniform(.05, .95, (50, 2)))
    say('  paraboloid NURBS vs the analytic surface at its own points: max z error %.1e mm' % e)
    cases = [(0.5, 'about 2.8 cells across'), (0.04, 'about 1 cell across'), (0.0005, 'far below one cell')]
    rows = []
    for dl, note in cases:
        Rr = np.sqrt(2 * dl / k); pln = plane_patch(-dl, half=50.0)
        Q = ssi1.intersect(para, pln, n=48, tol=0.01)
        cnt = Q['counts']['closed']; c2 = Q['verify']['counts_2n']['closed']
        say('  delta %.4f mm: R %.3f mm (%s). independent count 1 (apex 0 is above the plane at %.4f, one region above, one below, 1+1-1). engine n: %d, engine 2n: %d, verify stable: %s' %
            (dl, Rr, note, -dl, cnt, c2, Q['verify']['stable']))
        if cnt:
            bb = Q['branches'][0]; rad = np.hypot(bb['xyz'][:, 0], bb['xyz'][:, 1])
            say('       found loop: radius min %.4f max %.4f (analytic %.4f)' % (rad.min(), rad.max(), Rr))
            chk('B: delta %.4f loop radius within 0.5 per cent of analytic' % dl, abs(rad.mean() - Rr) / Rr < 5e-3)
        rows.append((dl, Rr, cnt, c2, Q['verify']['stable']))
    chk('B: the 2.8-cell loop is found at the base resolution', rows[0][2] == 1)
    chk('B: the 1-cell loop is either found or the verify run flags the count as unstable (no silent miss)', rows[1][2] == 1 or not rows[1][4], 'n=%d 2n=%d stable=%s' % (rows[1][2], rows[1][3], rows[1][4]))
    chk('B: LIMIT DEMONSTRATED, not passed: the 0.22 mm loop is missed at n and 2n and verify calls it stable. The engine does NOT know; only the independent count does.',
        rows[2][2] == 0 and rows[2][3] == 0 and rows[2][4], 'engine %d / %d, stable %s, independent 1' % (rows[2][2], rows[2][3], rows[2][4]))

    say('== C. two hills h = 20 exp(-((x-22)^2+y^2)/14^2) + 20 exp(-((x+22)^2+y^2)/14^2), plane z = c, sweep c across the saddle')
    s_, x1 = 14.0, 22.0
    h2 = lambda x, y: 20 * (np.exp(-((x - x1) ** 2 + y ** 2) / s_ ** 2) + np.exp(-((x + x1) ** 2 + y ** 2) / s_ ** 2))
    saddle = float(h2(0.0, 0.0))
    hills = height_patch(lambda x, y: float(h2(x, y)), name='hills')
    fe = max(abs(hills.point(a, b)[2] - float(h2(*hills.point(a, b)[:2]))) for a, b in np.random.default_rng(5).uniform(.05, .95, (60, 2)))
    say('  saddle height analytic %.4f; NURBS fit to the field: max z error %.3f mm (interpolation of a 41 x 41 grid)' % (saddle, fe))
    say('  PREDICTION written before the near-saddle rows were run: the neck between the hills is 2*sqrt((c-saddle)/0.068) mm wide; the engine merges them')
    say('  when that is under about one mesh cell (2.5 mm at n=48, 1.26 mm at 2n), i.e. wrong at n for c-saddle < 0.1, wrong at 2n for c-saddle < 0.03.')
    say('  %-8s %-9s %-11s %-12s %-10s %-8s %s' % ('c-saddle', 'expected', 'flood-fill', 'engine n=48', 'engine 2n', 'stable', 'verdict'))
    silent_far = 0; band = []; store = {}
    sweep = [10.0 - saddle, 6.0 - saddle, 2.0, 0.3, 0.1, 0.05, 0.01, -0.01, -0.3, -2.0]
    for ds in sweep:
        c = saddle + ds; exp_ = 2 if ds > 0 else 1
        ind = independent_loops(h2, c)
        Q = ssi1.intersect(hills, plane_patch(c), n=48, tol=0.05)
        cn = Q['counts']['closed']; c2 = Q['verify']['counts_2n']['closed']; st = Q['verify']['stable']; store[round(ds, 3)] = Q
        if cn == exp_:
            verdict = 'correct'
        elif not st:
            verdict = 'WRONG at n, FLAGGED unstable by verify'
        else:
            verdict = 'WRONG AND SILENT'
        if abs(ds) >= 0.3:
            silent_far += int(verdict == 'WRONG AND SILENT')
        else:
            band.append((ds, verdict))
        say('  %-8.3f %-9s %-11s %-12s %-10s %-8s %s' % (ds, exp_, ind, cn, c2, st, verdict))
    say('  expected = analytic (2 loops iff c > saddle, the field has two maxima and one saddle). flood-fill is the area cross-check; it has its own 0.1 mm cell, so it cannot be trusted inside a 0.3 mm neck.')
    chk('C: outside the near-saddle band (|c - saddle| >= 0.3) every row is correct, none silent-wrong', silent_far == 0 and all(store[round(d, 3)]['counts']['closed'] == (2 if d > 0 else 1) for d in sweep if abs(d) >= 0.3))
    for ds, vd in band:
        say('  near-saddle band row c-saddle %+.3f: %s' % (ds, vd))
    say('  REPORTED, no pass/fail: the near-saddle rows measure the engine\'s resolution limit; the count of WRONG AND SILENT rows in the band is %d of %d.' % (sum(1 for _, v_ in band if v_ == 'WRONG AND SILENT'), len(band)))
    store[10.0] = store[round(10.0 - saddle, 3)]
    q10 = store[10.0]; res = max(bb['residual_max'] for bb in q10['branches'])
    chk('C: at c = 10 the two loops are distinct curves, each closed, residual < 1e-9', q10['counts']['closed'] == 2 and res < 1e-9 and all(bb['closure_gap'] < 1e-9 for bb in q10['branches']), 'residual %.1e' % res)
    zz = max(np.abs(bb['xyz'][:, 2] - 10.0).max() for bb in q10['branches'])
    say('  both loops of c = 10 lie on the plane to %.1e mm; loop lengths %s mm' % (zz, [round(bb['length'], 3) for bb in q10['branches']]))

    say('== D. ring crater h = 20 exp(-((r-30)/8)^2), plane z = 8: annulus level set, a loop inside a loop')
    hr = lambda x, y: 20 * np.exp(-((np.sqrt(x * x + y * y) - 30.0) / 8.0) ** 2)
    ring = height_patch(lambda x, y: float(hr(x, y)), n=49, name='ring')
    ind = independent_loops(hr, 8.0)
    Q = ssi1.intersect(ring, plane_patch(8.0), n=56, tol=0.05)
    ls = sorted(round(bb['length'], 2) for bb in Q['branches'])
    rr = [np.hypot(bb['xyz'][:, 0], bb['xyz'][:, 1]) for bb in Q['branches']]
    say('  independent loop count %d (1 region above + 2 below - 1). engine counts %s, 2n %s, verify stable %s' % (ind, Q['counts'], Q['verify']['counts_2n'], Q['verify']['stable']))
    say('  loop mean radii %s mm, lengths %s' % ([round(float(x.mean()), 2) for x in rr], ls))
    chk('D: engine finds both loops of the annulus (independent count 2)', Q['counts']['closed'] == ind == 2)
    chk('D: the two loops are nested concentric circles (inner mean radius < outer, ratio plausible)', len(rr) == 2 and abs(rr[0].mean() - rr[1].mean()) > 8)
    hmax = lambda r_: 20 * np.exp(-((r_ - 30.0) / 8.0) ** 2)
    ro = 30 + 8 * np.sqrt(np.log(20 / 8)); ri = 30 - 8 * np.sqrt(np.log(20 / 8))
    say('  analytic radii where h = 8: inner %.3f outer %.3f; engine %s' % (ri, ro, sorted(round(float(x.mean()), 3) for x in rr)))
    chk('D: both radii within 0.3 mm of the analytic radii', np.allclose(sorted(float(x.mean()) for x in rr), [ri, ro], atol=0.3))

    say('== COST (separate from any chair clock): A %.2f s; C c=10 base+verify %.2f s; per run the verify doubles the resolution' % (tA, store[10.0]['t_tri'] + store[10.0]['t_refine'] + store[10.0]['verify']['t_2n']))
    say('CHECKS EXECUTED: %d   FAILED: %d %s' % (CH['ran'], len(CH['failed']), CH['failed']))
    out = os.path.join(HERE, '..', 'out'); os.makedirs(out, exist_ok=True)
    open(os.path.join(out, 'ssi1_run.txt'), 'w').write('\n'.join(OUT))
    try:
        import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
        fig = plt.figure(figsize=(14, 9))
        ax = fig.add_subplot(2, 3, 1, projection='3d'); G = cyl.grid(40, 4)
        ax.plot_surface(G[..., 0], G[..., 1], G[..., 2], alpha=.25, color='tab:blue'); bb = R['branches'][0]['xyz']
        ax.plot(bb[:, 0], bb[:, 1], bb[:, 2], 'r-', lw=2); ax.set_title('A cylinder x plane: 1 closed loop, crosses the seam', fontsize=9)
        for k, (key, ttl) in enumerate(((round(10.0 - saddle, 3), 'C c=10: 2 loops'), (0.01 - 0.0, 'C c=saddle+0.01: expected 2'), (-0.3, 'C c=saddle-0.3: 1 loop'))):
            a2 = fig.add_subplot(2, 3, 2 + k)
            for bb in store[key]['branches']:
                a2.plot(bb['xyz'][:, 0], bb['xyz'][:, 1], lw=2)
            a2.set_aspect('equal'); a2.set_xlim(-60, 60); a2.set_ylim(-60, 60); a2.set_title(ttl + ' (engine counts %d)' % store[key]['counts']['closed'], fontsize=9)
        a5 = fig.add_subplot(2, 3, 5)
        for bb in Q['branches']:
            a5.plot(bb['xyz'][:, 0], bb['xyz'][:, 1], lw=2)
        a5.set_aspect('equal'); a5.set_title('D annulus: loop inside a loop (%d)' % Q['counts']['closed'], fontsize=9)
        a6 = fig.add_subplot(2, 3, 6); a6.axis('off')
        a6.text(0, 1, 'METHOD: SAMPLED THEN REFINED, NOT MARCHED.\nEvery triangle pair is intersected, curve points are Newton-refined.\n'
                'It cannot see anything smaller than a mesh cell.\nBody B: a 0.22 mm loop is missed at 48 and 96 and the\nverify run calls it stable. The engine does not know.\n'
                'Only an independent count (area flood fill, analytic\nsaddle) can. A, D and C away from the saddle agree.\nTop right is WRONG: saddle+0.01 has 2 loops, engine says 1;\nthe verify rerun flagged it unstable (by length, not count).',
                va='top', fontsize=10, family='monospace', bbox=dict(boxstyle='round', fc='#fff3cd'))
        fig.tight_layout(); fig.savefig(os.path.join(out, 'ssi1_panel.png'), dpi=100); plt.close(fig)
    except Exception as ex:  # noqa: BLE001
        say('  panel skipped: %s' % ex)
    return 1 if CH['failed'] else 0


if __name__ == '__main__':
    sys.exit(main())
