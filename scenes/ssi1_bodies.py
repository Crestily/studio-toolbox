"""ssi1 proof bodies. Numbers only. Modes: A | B | C [--crows i:j] | D | panel | all. State in out/ssi1_state.pkl, panel in out/ssi1_panel.png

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
import os, sys, time, pickle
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


STATE_PATH = os.path.join(HERE, '..', 'out', 'ssi1_state.pkl')
MODE = 'all'
CROWS = None
BROWS = None


def load_state():
    try:
        with open(STATE_PATH, 'rb') as f:
            return pickle.load(f)
    except Exception:
        return {}


def save_state(key, val):
    st = load_state(); st[key] = val
    os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
    with open(STATE_PATH, 'wb') as f:
        pickle.dump(st, f)


def c_checks(store, saddle, sweep):
    say('  %-8s %-9s %-11s %-9s %-8s %s' % ('c-saddle', 'expected', 'flood-fill', 'status', 'count', 'detail'))
    okwrong = 0; nref = 0; nok = 0; okfar = []; missing = []
    h2 = lambda x, y: 20 * (np.exp(-((x - 22.0) ** 2 + y ** 2) / 14.0 ** 2) + np.exp(-((x + 22.0) ** 2 + y ** 2) / 14.0 ** 2))
    for ds in sweep:
        key = round(ds, 3)
        if key not in store:
            missing.append(key); continue
        Q = store[key]; c = saddle + ds; exp_ = 2 if ds > 0 else 1
        ind = independent_loops(h2, c)
        if Q['status'] == 'OK':
            nok += 1; cnt = Q['counts']['closed']; okwrong += int(cnt != exp_); det = 'ANSWERED %d' % cnt
            if abs(ds) >= 0.3:
                okfar.append((ds, cnt == exp_))
        else:
            nref += 1; cnt = '-'; det = 'withheld (would have said %d); %s' % (Q['counts_ignored_refusal']['closed'], Q['refusals'][0]['kind'])
        say('  %-8.3f %-9s %-11s %-9s %-8s %s' % (ds, exp_, ind, Q['status'], cnt, det))
    if missing:
        say('  MISSING ROWS: %s' % missing)
    say('  expected = analytic (2 loops iff c > saddle). flood-fill is the area cross-check with its own 0.1 mm cell; inside a sub-0.3 mm neck it is not trusted.')
    if missing:
        say('  PENDING: %d of %d rows not run yet %s - the sweep guarantee and the far-row check are not claimable until they are' % (len(missing), len(sweep), missing))
    else:
        chk('C: THE GUARANTEE: across %d rows, no row is answered wrongly (status OK and count != expected)' % len(sweep), okwrong == 0, '%d answered, %d refused, %d answered wrongly' % (nok, nref, okwrong))
        chk('C: the rows far from the saddle are still ANSWERED and correct (refusal is not a blanket)', len(okfar) >= 2 and all(ok for _, ok in okfar), '%d far rows answered' % len(okfar))
    chk('C: the near-saddle rows that the old engine got wrong (+0.05, +0.01) are refused', all(store.get(d, {}).get('status') == 'REFUSED' for d in (0.05, 0.01)), str([store.get(d, {}).get('status') for d in (0.05, 0.01)]))
    k10 = round(10.0 - saddle, 3)
    if k10 in store:
        q10 = store[k10]; res = max(bb['residual_max'] for bb in q10['branches'])
        chk('C: at c = 10 the two loops are distinct curves, each closed, residual < 1e-9', q10['status'] == 'OK' and q10['counts']['closed'] == 2 and res < 1e-9 and all(bb['closure_gap'] < 1e-9 for bb in q10['branches']), 'residual %.1e' % res)
        zz = max(np.abs(bb['xyz'][:, 2] - 10.0).max() for bb in q10['branches'])
        say('  both loops of c = 10 lie on the plane to %.1e mm; loop lengths %s mm' % (zz, [round(bb['length'], 3) for bb in q10['branches']]))


def main():
    global MODE, CROWS, BROWS
    MODE = sys.argv[1] if len(sys.argv) > 1 else 'all'
    CROWS = None; BROWS = None
    if '--crows' in sys.argv:
        a_, b_ = sys.argv[sys.argv.index('--crows') + 1].split(':'); CROWS = (int(a_), int(b_))
    if '--brows' in sys.argv:
        a_, b_ = sys.argv[sys.argv.index('--brows') + 1].split(':'); BROWS = (int(a_), int(b_))
    t0 = time.time()
    say('MODE %s  crows %s' % (MODE, CROWS))
    if MODE in ('all', 'A'):
        say('== A. cylinder (r 30, rational 9-point circle) x tilted plane z = 0.35 x + 5')
        r = 30.0; w = np.sqrt(2) / 2
        circ = np.array([[r, 0], [r, r], [0, r], [-r, r], [-r, 0], [-r, -r], [0, -r], [r, -r], [r, 0]], float)
        P = np.zeros((9, 2, 3)); P[:, 0, :2] = circ; P[:, 1, :2] = circ; P[:, 0, 2] = -40; P[:, 1, 2] = 40
        W = np.tile(np.array([1, w, 1, w, 1, w, 1, w, 1.0])[:, None], (1, 2))
        cyl = ff.NurbsSurface(P, W, np.array([0, 0, 0, .25, .25, .5, .5, .75, .75, 1, 1, 1.]), np.array([0, 0, 1, 1.]), 2, 1, 'cyl')
        pl = plane_patch(5.0, tilt=(0.35, 0.0))
        t0 = time.time(); R = ssi1.intersect(cyl, pl, n=48, tol=0.02); tA = time.time() - t0
        chk('A: status OK (no near-miss, no junction, three mesh levels agree)', R['status'] == 'OK', str([r_['msg'] for r_ in R['refusals']][:2]))
        say('  status %s  counts %s  segments %d  pairs tested %d  newton calls %d  refine failures %d' % (R['status'], R['counts'], R['segments'], R['pairs'], R['newton_calls'], R['refine_fail']))
        b = R['branches'][0]
        ana = np.abs(b['xyz'][:, 0] ** 2 + b['xyz'][:, 1] ** 2 - r * r).max() / (2 * r)
        ana2 = np.abs(b['xyz'][:, 2] - (0.35 * b['xyz'][:, 0] + 5)).max()
        phi = np.linspace(0, 2 * np.pi, 200001); Lx = np.sqrt((r * np.sin(phi)) ** 2 + (r * np.cos(phi)) ** 2 + (0.35 * r * np.sin(phi)) ** 2)
        Lan = float(np.trapezoid(Lx, phi))
        say('  ' + ssi1.cert_legend())
        say('  certificate: %s' % ', '.join('%s s %.4f %s' % c for c in R.get('loop_certs', [])))
        say('  loop: %d points, length %.4f mm (analytic %.4f), residual |S1-S2| max %.1e, closure gap %.1e mm, seam pairs not densified %d' %
            (b['n_points'], b['length'], Lan, b['residual_max'], b['closure_gap'], b['unrefined_seam_pairs']))
        say('  analytic implicit check on the curve: |r - 30| max %.1e mm, plane equation max %.1e mm' % (ana * 2 * r / 2 / r * 1, ana2))
        chk('A: exactly one closed loop and nothing else (independent: the plane crosses every generator of the cylinder once, a graph over the angle)',
            R['counts'] == dict(closed=1, open=0, junction=0))
        chk('A: curve satisfies BOTH analytic equations (cylinder radius, plane) to 1e-6 mm, independent of the NURBS evaluator', ana * 2 * r < 1e-6 and ana2 < 1e-6)
        chk('A: Newton residual |S1-S2| max < 1e-9 mm at every point', b['residual_max'] < 1e-9)
        chk('A: length within 0.05 per cent of numerical integration of the analytic ellipse', abs(b['length'] - Lan) / Lan < 5e-4, 'rel %.2e' % (abs(b['length'] - Lan) / Lan))
        chk('A: loop closes (end to start gap < 1e-9 mm) although it crosses the parameter seam', b['closure_gap'] < 1e-9)
        say('  A levels %s lengths %s mm, mesh deviation estimates %.2e / %.2e mm, refusal threshold %.2e mm' % (R['levels_run'], [round(x, 4) for x in R['lengths']], R['deviation'][0], R['deviation'][1], R['threshold']))
        say('  cost A: all three levels %.2f s (n=48, 96, 144)' % tA)

        save_state('A', dict(R=R, cyl=cyl, tA=tA))
    if MODE in ('all', 'B'):
        say('== B. paraboloid z = -k(x^2+y^2)/2, k 0.02/mm, x plane z = -delta. Mesh cell 120/47 = 2.55 mm. Loop radius R = sqrt(2 delta / k)')
        k = 0.02
        para = height_patch(lambda x, y: -k * (x * x + y * y) / 2, half=50.0, name='para')
        e = max(abs(para.point(a, b)[2] - (-k * (para.point(a, b)[0] ** 2 + para.point(a, b)[1] ** 2) / 2)) for a, b in np.random.default_rng(3).uniform(.05, .95, (50, 2)))
        say('  paraboloid NURBS vs the analytic surface at its own points: max z error %.1e mm' % e)
        cases = [(0.5, 'about 2.8 cells across'), (0.04, 'about 1 cell across'), (0.0005, 'far below one cell')]
        rows = []
        for dl, note in (cases[BROWS[0]:BROWS[1]] if BROWS else cases):
            Rr = np.sqrt(2 * dl / k); pln = plane_patch(-dl, half=50.0)
            Q = ssi1.intersect(pln if False else para, pln, n=48, tol=0.01)
            say('  delta %.4f mm: R %.3f mm (%s). independent count 1 (apex above the plane by %.4f; 1 region above, 1 below, 1+1-1). STATUS %s' % (dl, Rr, note, dl, Q['status']))
            if Q['status'] == 'REFUSED':
                for rr_ in Q['refusals'][:2]:
                    say('       refusal: [%s] %s  at %s' % (rr_['kind'], rr_['msg'][:150], np.round(rr_.get('xyz', [0, 0, 0]), 2)))
                say('       (counts withheld; ignoring the refusal the engine would have said %s)' % Q['counts_ignored_refusal'])
            else:
                bb = Q['branches'][0]; rad = np.hypot(bb['xyz'][:, 0], bb['xyz'][:, 1])
                say('       counts %s; loop radius mean %.4f (analytic %.4f)' % (Q['counts'], rad.mean(), Rr))
                chk('B: delta %.4f status OK and loop radius within 0.5 per cent of analytic' % dl, abs(rad.mean() - Rr) / Rr < 5e-3 and Q['counts']['closed'] == 1)
            say('       cell-size rule (the first proposal) would flag %d mutual-nearest non-crossing pairs here; deviation-based threshold %.3e mm flagged %d' % (Q['cell_rule_pairs'], Q['threshold'], len(Q['near_miss'])))
            rows.append((dl, Q['status'], Q['counts_ignored_refusal']['closed']))
        if BROWS:
            say('  PENDING: %d of %d B rows run in this pass; the three B checks need all of them' % (len(rows), len(cases)))
        else:
            chk('B: the 2.8-cell loop is accepted with the right count', rows[0][1] == 'OK' and rows[0][2] == 1)
            chk('B: GUARANTEE: the 0.22 mm loop (the earlier silent miss) is now REFUSED, not answered', rows[2][1] == 'REFUSED', 'status %s, withheld count %s, truth 1' % (rows[2][1], rows[2][2]))
            chk('B: for every row, status OK implies the count equals the independent count 1', all((r_[1] != 'OK') or r_[2] == 1 for r_ in rows))

    if MODE in ('all', 'C'):
        say('== C. two hills h = 20 exp(-((x-22)^2+y^2)/14^2) + 20 exp(-((x+22)^2+y^2)/14^2), plane z = c, sweep c across the saddle')
        s_, x1 = 14.0, 22.0
        h2 = lambda x, y: 20 * (np.exp(-((x - x1) ** 2 + y ** 2) / s_ ** 2) + np.exp(-((x + x1) ** 2 + y ** 2) / s_ ** 2))
        saddle = float(h2(0.0, 0.0))
        hills = height_patch(lambda x, y: float(h2(x, y)), name='hills')
        fe = max(abs(hills.point(a, b)[2] - float(h2(*hills.point(a, b)[:2]))) for a, b in np.random.default_rng(5).uniform(.05, .95, (60, 2)))
        say('  saddle height analytic %.4f; NURBS fit to the field: max z error %.3f mm (interpolation of a 41 x 41 grid)' % (saddle, fe))
        say('  %-8s %-9s %-11s %-9s %-8s %s' % ('c-saddle', 'expected', 'flood-fill', 'status', 'count', 'detail'))
        say('  ' + ssi1.cert_legend())
        sweep = [10.0 - saddle, 2.0, 0.3, 0.1, 0.05, 0.02, 0.01, 0.003, 0.001, -0.001, -0.003, -0.01, -0.05, -0.3, -2.0]
        full = list(sweep)
        if CROWS: sweep = sweep[CROWS[0]:CROWS[1]]
        store = dict(load_state().get('C', {}).get('store', {})); okwrong = 0; nref = 0; nok = 0; okfar = []
        for ds in sweep:
            c = saddle + ds; exp_ = 2 if ds > 0 else 1
            ind = independent_loops(h2, c)
            Q = ssi1.intersect(hills, plane_patch(c), n=48, tol=0.05); store[round(ds, 3)] = Q
            if Q['status'] == 'OK':
                nok += 1; cnt = Q['counts']['closed']; okwrong += int(cnt != exp_); det = 'ANSWERED %d' % cnt
                if abs(ds) >= 0.3:
                    okfar.append((ds, cnt == exp_))
            else:
                nref += 1; cnt = '-'; det = 'withheld (would have said %d); %s' % (Q['counts_ignored_refusal']['closed'], Q['refusals'][0]['kind'])
            say('  %-8.3f %-9s %-11s %-9s %-8s %s' % (ds, exp_, ind, Q['status'], cnt, det))
            certs = Q.get('loop_certs')
            say('       certificate: %s' % (', '.join('%s s %.4f %s' % c for c in certs) if certs is not None else 'row pre-dates the certificate (stored before check 1)'))
            say('       (cost %.1f s, %d pairs, %d near-miss pairs, threshold %.2e mm)' % (Q['t_total'], Q['pairs'], len(Q['near_miss']), Q['threshold']))
            # SAVED PER ROW, not only at the end: a sweep row costs about a minute, the scene no longer fits in one commit
            # window, and a run cut short must keep the rows it did finish instead of losing the whole pass.
            save_state('C', dict(store=store, saddle=saddle, sweep=full))
        say('  expected = analytic (2 loops iff c > saddle). flood-fill is the area cross-check with its own 0.1 mm cell; inside a sub-0.3 mm neck it is not trusted.')
        c_checks(store, saddle, full)
        a1 = [d for d in full if store.get(round(d, 3), {}).get('status') == 'OK']
        say('  answered rows (c-saddle): %s' % [round(d, 3) for d in a1])
        say('  refused rows: %s' % [round(d, 3) for d in full if store.get(round(d, 3), {}).get('status') == 'REFUSED'])
        save_state('C', dict(store=store, saddle=saddle, sweep=full))
    if MODE in ('all', 'D'):
        say('== D. ring crater h = 20 exp(-((r-30)/8)^2), plane z = 8: annulus level set, a loop inside a loop')
        hr = lambda x, y: 20 * np.exp(-((np.sqrt(x * x + y * y) - 30.0) / 8.0) ** 2)
        ring = height_patch(lambda x, y: float(hr(x, y)), n=49, name='ring')
        ind = independent_loops(hr, 8.0)
        Q = ssi1.intersect(ring, plane_patch(8.0), n=56, tol=0.05)
        ls = sorted(round(bb['length'], 2) for bb in Q['branches'])
        rr = [np.hypot(bb['xyz'][:, 0], bb['xyz'][:, 1]) for bb in Q['branches']]
        say('  independent loop count %d (1 region above + 2 below - 1). status %s, counts %s, per-level %s' % (ind, Q['status'], Q['counts'], Q['per_level_counts']))
        say('  ' + ssi1.cert_legend())
        say('  certificate: %s' % ', '.join('%s s %.4f %s' % c for c in Q.get('loop_certs', [])))
        say('  loop mean radii %s mm, lengths %s' % ([round(float(x.mean()), 2) for x in rr], ls))
        chk('D: status OK and both loops of the annulus found (independent count 2)', Q['status'] == 'OK' and Q['counts']['closed'] == ind == 2, str([r_['msg'][:120] for r_ in Q['refusals']][:1]))
        chk('D: the two loops are nested concentric circles (inner mean radius < outer, ratio plausible)', len(rr) == 2 and abs(rr[0].mean() - rr[1].mean()) > 8)
        hmax = lambda r_: 20 * np.exp(-((r_ - 30.0) / 8.0) ** 2)
        ro = 30 + 8 * np.sqrt(np.log(20 / 8)); ri = 30 - 8 * np.sqrt(np.log(20 / 8))
        say('  analytic radii where h = 8: inner %.3f outer %.3f; engine %s' % (ri, ro, sorted(round(float(x.mean()), 3) for x in rr)))
        chk('D: both radii within 0.3 mm of the analytic radii', np.allclose(sorted(float(x.mean()) for x in rr), [ri, ro], atol=0.3))

        save_state('D', dict(Q=Q))
    st_ = load_state()
    tA = st_.get('A', {}).get('tA', float('nan'))
    R = st_.get('A', {}).get('R'); cyl = st_.get('A', {}).get('cyl')
    store = st_.get('C', {}).get('store', {}); saddle = st_.get('C', {}).get('saddle', 0.0)
    Q = st_.get('D', {}).get('Q')
    if store and R is not None and round(10.0 - saddle, 3) in store:
        say('== COST (separate from any chair clock): A %.2f s; C c=10 three levels %.2f s; a refused call stops at the base mesh and is cheap' % (tA, store[round(10.0 - saddle, 3)]['t_total']))
    say('CHECKS EXECUTED (this pass): %d   FAILED: %d %s' % (CH['ran'], len(CH['failed']), CH['failed']))
    out = os.path.join(HERE, '..', 'out'); os.makedirs(out, exist_ok=True)
    open(os.path.join(out, 'ssi1_run_%s.txt' % MODE), 'w').write('\n'.join(OUT))
    if R is None or Q is None or not store:
        say('  panel skipped: needs saved state for A, C and D')
        return 1 if CH['failed'] else 0

    try:
        import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
        fig = plt.figure(figsize=(14, 9))
        ax = fig.add_subplot(2, 3, 1, projection='3d'); G = cyl.grid(40, 4)
        ax.plot_surface(G[..., 0], G[..., 1], G[..., 2], alpha=.25, color='tab:blue'); bb = R['branches'][0]['xyz']
        ax.plot(bb[:, 0], bb[:, 1], bb[:, 2], 'r-', lw=2); ax.set_title('A cylinder x plane: 1 closed loop, crosses the seam', fontsize=9)
        for k, (key, ttl) in enumerate(((round(10.0 - saddle, 3), 'C c=10: 2 loops'), (0.01 - 0.0, 'C c=saddle+0.01: expected 2, REFUSED'), (-0.3, 'C c=saddle-0.3: 1 loop'))):
            a2 = fig.add_subplot(2, 3, 2 + k)
            for bb in store[key]['branches']:
                a2.plot(bb['xyz'][:, 0], bb['xyz'][:, 1], lw=2)
            a2.set_aspect('equal'); a2.set_xlim(-60, 60); a2.set_ylim(-60, 60); a2.set_title(ttl + ' [%s]' % store[key]['status'], fontsize=9)
        a5 = fig.add_subplot(2, 3, 5)
        for bb in Q['branches']:
            a5.plot(bb['xyz'][:, 0], bb['xyz'][:, 1], lw=2)
        a5.set_aspect('equal'); a5.set_title('D annulus: loop inside a loop (%d)' % Q['counts']['closed'], fontsize=9)
        a6 = fig.add_subplot(2, 3, 6); a6.axis('off')
        a6.text(0, 1, 'METHOD: SAMPLED THEN REFINED, NOT MARCHED.\nEvery triangle pair is intersected, points Newton-refined.\n'
                'It cannot see anything smaller than the mesh resolves.\nSo it REFUSES instead of guessing: a non-crossing triangle\npair nearer than the mesh deviation (x2) is a refusal,\n'
                'as are junctions, interior open ends and disagreement\nbetween three mesh levels. Counts are withheld on refusal.\n'
                'Top right: saddle+0.01, truth 2 loops. The old engine said 1.\nNow: REFUSED (curve shown is what it would have said).\n'
                'The refusal threshold is an ESTIMATE of mesh deviation,\nnot a proof; a smaller loop than the estimate is the\nremaining blind spot.',
                va='top', fontsize=10, family='monospace', bbox=dict(boxstyle='round', fc='#fff3cd'))
        fig.tight_layout(); fig.savefig(os.path.join(out, 'ssi1_panel.png'), dpi=100); plt.close(fig)
    except Exception as ex:  # noqa: BLE001
        say('  panel skipped: %s' % ex)
    say('wall this pass: %.2f s' % (time.time() - t0))
    return 1 if CH['failed'] else 0


if __name__ == '__main__':
    sys.exit(main())
