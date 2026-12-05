"""trimbool1 proof bodies: THE MISSED LOOP FIRST, as a NUMBER rather than a verdict.

Run: python3 scenes/trimbool1_bodies.py

T0 is the case a boolean cannot refuse its way out of. The two-hill saddle row at c-saddle +0.01 is one the intersector now
REFUSES, because the three levels disagree on the count: it would have said ONE closed loop where the truth is TWO. Here that
refused answer is used anyway, on purpose, as the trim loop of a shell. The body that comes out is closed, manifold and
chi-correct, and the question is what it claims that the truth does not.

T1 is the working case: the c = 10 row, two loops, two caps, checked against the analytic field on its own grid.
Two clocks, separate and never added: build (bodies meshed, volumes integrated) and validation (topology, closure audit).
"""
import os, sys, time, pickle
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'core'))
import freeform1 as ff
import trim1
import trimbool1 as tb
import bool1

OUT = []
CH = {'ran': 0, 'failed': []}


def say(s=''):
    print(s); OUT.append(s)


def chk(name, ok, detail=''):
    CH['ran'] += 1
    say(('  ok   ' if ok else '  FAIL ') + name + ('  ' + detail if detail else ''))
    if not ok:
        CH['failed'].append(name)


def hills():
    s_, x1 = 14.0, 22.0
    return lambda x, y: 20 * (np.exp(-((x - x1) ** 2 + y ** 2) / s_ ** 2) + np.exp(-((x + x1) ** 2 + y ** 2) / s_ ** 2))


def height_patch(h, half=60.0, n=41, name='h'):
    g = np.linspace(-half, half, n)
    Q = np.array([[(x, y, float(h(x, y))) for y in g] for x in g])
    return ff.interpolate_grid(Q, name=name, uniform=True)


def closed_uvs(Q, which=1):
    out = []
    for b in Q['branches']:
        if b['kind'] != 'closed':
            continue
        P = np.asarray(b['params'])[:, 2 * (which - 1):2 * which].astype(float)
        out.append(P[:-1] if np.allclose(P[0], P[-1]) else P)
    return out


def body(S, uv, z0, m=60):
    """DELIBERATELY BYPASSES trim1.validate: this builds the body a boolean would emit if it treated the loop only as a mask."""
    TP = trim1.TrimmedPatch(S, uv, 1, dict(note='validate bypassed on purpose'))
    mesh = tb.cap_mesh(S, uv, z0, m=m)
    chk_ = bool1.check((mesh['V'], mesh['F']))
    vol = bool1.volume((mesh['V'], mesh['F']))
    rv = tb.region_volume(S, uv, z0)
    return TP, mesh, chk_, vol, rv


def main():
    h2 = hills()
    S = height_patch(lambda x, y: float(h2(x, y)), name='hills')
    st = pickle.load(open(os.path.join(HERE, '..', 'out', 'ssi1_state.pkl'), 'rb'))
    store = st['C']['store']; saddle = st['C']['saddle']

    say('== T0. THE MISSED LOOP: the saddle row the intersector REFUSES, used as a trim loop anyway')
    ds0 = 0.01
    Q0 = store[ds0]; c0 = saddle + ds0
    say('  intersector: status %s, %s, would have said %s closed loop(s); the truth is 2' %
        (Q0['status'], sorted({r_['kind'] for r_ in Q0['refusals']}), Q0['counts_ignored_refusal']['closed']))
    uvs0 = closed_uvs(Q0)
    say('  loops available in the refused answer: %d' % len(uvs0))
    try:
        trim1.trim_by_uv(S, np.vstack([uvs0[0], uvs0[0][:1]]), which=1)
        refused0 = None
    except trim1.TrimRefusal as e:
        refused0 = e
    chk('the TRIM refuses the wrong loop outright', refused0 is not None, refused0.kind if refused0 else 'NOT REFUSED')
    say('  ...and a boolean that used it only as a mask would still produce a body. That body is what gets measured below.')
    t0 = time.time()
    TP0, mesh0, ck0, vol0, rv0 = body(S, uvs0[0], c0)
    build0 = time.time() - t0
    tv = time.time()
    truth0 = tb.field_volume(h2, c0)
    bal0 = tb.balance(rv0['volume'], truth0['volume'])
    audit0 = tb.closure_audit(TP0, mesh0, tol=2.0 / mesh0['m'])
    rect = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]])
    TPrect = trim1.TrimmedPatch(S, rect, 1, dict())
    audit_ignored = tb.closure_audit(TPrect, mesh0, tol=2.0 / mesh0['m'])
    validate0 = time.time() - tv
    say('  the body it produces: closed %s, manifold %s, chi %s, faces %d' % (ck0.get('closed'), ck0.get('manifold'), ck0.get('chi'), len(mesh0['F'])))
    say('  topology detail: %s' % {k: ck0[k] for k in ('closed', 'manifold', 'boundary_edges', 'nonmanifold_edges', 'flipped_edges', 'tris')})
    say('  VOLUME BALANCE  in (what the body claims) %.1f mm^3   out (the analytic field above the plane) %.1f mm^3' % (bal0['volume_in'], bal0['volume_out']))
    say('  RESIDUE %.1f mm^3 = %.2f per cent of the truth, from ONE missed loop' % (bal0['residue'], 100 * bal0['residue_rel']))
    say('  closure audit against the TRIMMED boundary: max %.2f mm, mean %.2f mm (cell %.2f mm)' % (audit0['max_dist'], audit0['mean_dist'], 1.0 / mesh0['m'] * 120))
    say('  the same audit on a body that IGNORED the trim: max %.2f mm, mean %.2f mm' % (audit_ignored['max_dist'], audit_ignored['mean_dist']))
    chk('the missed-loop body is CLOSED and manifold: topology cannot see this defect', bool(ck0.get('closed')) and bool(ck0.get('manifold')),
        'chi %s' % ck0.get('chi'))
    chk('it was built from ONE loop where the truth has TWO', len(uvs0) == 1)
    chk('the volume balance does NOT catch it: the residue stays under 1 per cent of the truth', abs(bal0['residue_rel']) < 0.01,
        '%.3f per cent, %.2f mm^3 - a body with a wrong loop balances like a correct one' % (100 * bal0['residue_rel'], bal0['residue']))
    chk('the closure audit separates an honoured trim from an ignored one', audit0['mean_dist'] < audit_ignored['mean_dist'],
        'honoured %.2f mm vs ignored %.2f mm' % (audit0['mean_dist'], audit_ignored['mean_dist']))
    say('  T0 TWO CLOCKS: build %.2f s (meshes + volumes), validation %.2f s (topology + closure audit + truth grid)' % (build0, validate0))

    say('  the other refused saddle row, +0.05, measured the same way:')
    Q05 = store[0.05]; uvs05 = closed_uvs(Q05); c05 = saddle + 0.05
    if uvs05:
        TP05, mesh05, ck05, vol05, rv05 = body(S, uvs05[0], c05, m=60)
        truth05 = tb.field_volume(h2, c05)
        bal05 = tb.balance(rv05['volume'], truth05['volume'])
        try:
            trim1.trim_by_uv(S, np.vstack([uvs05[0], uvs05[0][:1]]), which=1); k05 = 'NOT REFUSED'
        except trim1.TrimRefusal as e:
            k05 = e.kind
        say('    loops %d, trim %s, closed %s, manifold %s, in %.1f out %.1f residue %.1f mm^3 (%.3f per cent)' %
            (len(uvs05), k05, ck05.get('closed'), ck05.get('manifold'), bal05['volume_in'], bal05['volume_out'], bal05['residue'], 100 * bal05['residue_rel']))
    say('== T1. THE WORKING CASE: c = 10, two loops, two caps')
    ds1 = round(10.0 - saddle, 3)
    Q1 = store[ds1]; c1 = 10.0
    uvs1 = closed_uvs(Q1)
    say('  intersector: status %s, %d closed loop(s), independent flood-fill 2' % (Q1['status'], len(uvs1)))
    t0 = time.time()
    bodies = [body(S, uv, c1) for uv in uvs1]
    build1 = time.time() - t0
    tv = time.time()
    truth1 = tb.field_volume(h2, c1)
    vin = sum(b[4]['volume'] for b in bodies)
    bal1 = tb.balance(vin, truth1['volume'])
    audits = [tb.closure_audit(b[0], b[1], tol=2.0 / b[1]['m']) for b in bodies]
    validate1 = time.time() - tv
    say('  bodies: %d, all closed %s, chi %s' % (len(bodies), [b[2].get('closed') for b in bodies], [b[2].get('chi') for b in bodies]))
    say('  VOLUME BALANCE  in %.1f mm^3   out %.1f mm^3   residue %.2f mm^3 (%.3f per cent)' %
        (bal1['volume_in'], bal1['volume_out'], bal1['residue'], 100 * bal1['residue_rel']))
    say('  closure audit: %s' % [(round(a['max_dist'], 2), round(a['mean_dist'], 2)) for a in audits])
    chk('the working case is closed and manifold on every body', all(bool(b[2].get('closed')) and bool(b[2].get('manifold')) for b in bodies))
    chk('the working case balances to within 1 per cent of the analytic field', abs(bal1['residue_rel']) < 0.01,
        '%.3f per cent, %.2f mm^3' % (100 * bal1['residue_rel'], bal1['residue']))
    chk('the working residue is under 1 per cent as well: volume alone cannot tell the two cases apart',
        abs(bal1['residue_rel']) < 0.01, 'missed %.3f per cent vs working %.3f per cent' % (100 * abs(bal0['residue_rel']), 100 * abs(bal1['residue_rel'])))
    say('  T1 TWO CLOCKS: build %.2f s, validation %.2f s' % (build1, validate1))
    say('  CAVEAT: the volume that is quoted comes from the loop integral, not from the mesh; the mesh is a staircase and its own')
    say('  volume carries an O(cell) bias (%.1f mm^3 here). The residue above is a REGION difference, which is what a missed loop is.' %
        (bodies[0][3] - bodies[0][4]['volume']))
    say('CHECKS EXECUTED: %d   FAILED: %d %s' % (CH['ran'], len(CH['failed']), CH['failed']))
    out = os.path.join(HERE, '..', 'out'); os.makedirs(out, exist_ok=True)
    open(os.path.join(out, 'trimbool1_run.txt'), 'w').write('\n'.join(OUT))
    return 1 if CH['failed'] else 0


if __name__ == '__main__':
    sys.exit(main())
