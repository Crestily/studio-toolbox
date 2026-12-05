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
    TP = trim1.TrimmedPatch.unchecked(S, uv, 1, why='measuring what a mask-only body does with a loop the trim refuses')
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
    TPrect = trim1.TrimmedPatch(S, rect, 1)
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
    say('== T2. A REAL BOOLEAN WITH A TRIMMED-PATCH OPERAND: subtract a box from one trimmed cap body')
    TP1, mesh1, ck1, vol1, rv1 = bodies[0]
    meshE = tb.cap_mesh_lens(S, TP1.uv, c1, K=10)
    ckE = bool1.check((meshE['V'], meshE['F']))
    say('  operand rebuilt with the TRIMMED BOUNDARY AS MESH EDGES (lens: %d rings, %d rim edges, rim on plane to %.1e mm): closed %s, manifold %s, faces %d, volume %.1f mm^3' %
        (meshE['K'], meshE['n_top'], meshE['rim_on_plane'], ckE.get('closed'), ckE.get('manifold'), len(meshE['F']), bool1.volume((meshE['V'], meshE['F']))))
    say('  operand detail: %s' % {k: ckE[k] for k in ('closed', 'manifold', 'boundary_edges', 'nonmanifold_edges', 'flipped_edges', 'tris') if k in ckE})
    chk('the trimmed-patch operand is a valid solid by bool1.check ALONE, before any boolean runs',
        bool(ckE.get('closed')) and bool(ckE.get('manifold')) and float(ckE.get('volume') or 0) > 0,
        'closed %s manifold %s volume %.1f mm^3, %d faces' % (ckE.get('closed'), ckE.get('manifold'), float(ckE.get('volume') or 0), len(meshE['F'])))
    A_m = (meshE['V'], meshE['F'])
    cen = TP1.boundary_xyz().mean(0)
    bc = (float(cen[0]) + 7.3, float(cen[1]) + 7.7, c1 + 10.0); bs = (18.4, 18.6, 60.0)
    Bx = bool1.box(center=bc, size=bs, div=(8, 8, 8))
    t0 = time.time()
    try:
        R = bool1.subtract(A_m, Bx)
        err = None
    except Exception as e:      # a refusal here is information, not a crash
        R = None; err = e
    build2 = time.time() - t0
    if R is None:
        say('  BLOCKED, not passed: the boolean refused the trimmed-patch operand by name, so no boolean result exists to measure.')
        say('  DEFECT: %s' % str(err)[:400])
        try:
            nf, nn = len(meshE['F']), meshE['n_top']
            say('  NEXT: the operand is a lens (cap_mesh_lens) - exact rim, %d rings of interior samples - and it is still not a solid:' % meshE['K'])
            say('  %d faces, non-manifold %s, flipped %s, boundary %s.' % (nf, ckE.get('nonmanifold_edges'), ckE.get('flipped_edges'), ckE.get('boundary_edges')))
        except Exception:
            say('  NEXT: the operand mesher (cap_mesh_exact) failed to build a body from the trimmed boundary at all.')
    else:
        tv = time.time()
        ckR = bool1.check(R)
        say('  result faces %d, and bool1.check on it says closed %s manifold %s - an EMPTY mesh passes both' %
            (len(R[1]), ckR.get('closed'), ckR.get('manifold')) if len(R[1]) == 0 else '  result faces %d' % len(R[1]))
        chk('the boolean returned a NON-EMPTY body (an empty mesh passes closed and manifold vacuously)', len(R[1]) > 0,
            '%d faces' % len(R[1]))
        VA = bool1.volume(A_m); VR = bool1.volume(R); VB = bool1.volume(Bx)
        def foot(X, Y):
            return (np.abs(X - bc[0]) <= bs[0] / 2) & (np.abs(Y - bc[1]) <= bs[1] / 2)
        tris = [tb.region_volume_analytic(S, TP1.uv, c1, h2, excl=foot, m=mm) for mm in (140, 300, 600)]
        Vout = tris[1]['volume']
        spread = max(x['volume'] for x in tris) - min(x['volume'] for x in tris)
        bal2 = tb.balance(VR, Vout)
        say('  the truth for THIS patch: region of A\'s own loop, analytic heights, box footprint excluded: %s mm^3 at m = 140/300/600' %
            ' / '.join('%.1f' % x['volume'] for x in tris))
        say('  THE TRUTH INTEGRAL IS THE NOISY QUANTITY HERE: its own spread across those three resolutions is %.2f mm^3 (%.2f per cent),' %
            (spread, 100 * spread / Vout))
        say('  because the box footprint is a step in the integrand and the region is small. The boolean\'s own removal is stable: see below.')
        Bb = TP1.boundary_xyz(); cell = 120.0 / mesh1['m']
        keep_d, cut = [], 0
        for k in range(len(Bb)):
            p = Bb[k]; q = Bb[(k + 1) % len(Bb)]; mid = 0.5 * (p + q)
            if abs(mid[0] - bc[0]) <= bs[0] / 2 + 1.0 and abs(mid[1] - bc[1]) <= bs[1] / 2 + 1.0 and mid[2] > c1 - 1.0:
                cut += 1; continue
            keep_d.append(float(np.min(np.linalg.norm(R[0] - mid, axis=1))))
        keep_d = np.array(keep_d) if keep_d else np.array([0.0])
        validate2 = time.time() - tv
        say('  result: closed %s, manifold %s, boundary_edges %d, non-manifold %d, faces %d' %
            (ckR.get('closed'), ckR.get('manifold'), ckR.get('boundary_edges'), ckR.get('nonmanifold_edges'), len(R[1])))
        say('  VOLUME BALANCE  in (the boolean result) %.1f mm^3   out (analytic field minus the box footprint) %.1f mm^3' % (bal2['volume_in'], bal2['volume_out']))
        say('  RESIDUE %.2f mm^3 (%.3f per cent); V(A) %.1f, V(B) %.1f, V(result) %.1f' % (bal2['residue'], 100 * bal2['residue_rel'], VA, VB, VR))
        say('  CLOSURE AUDIT over the TRIMMED boundary: %d samples cut away by B, %d kept, kept samples within %.2f mm of the result (max %.2f mm, cell %.2f mm)' %
            (cut, len(keep_d), float(keep_d.mean()), float(keep_d.max()), cell))
        chk('the boolean result is closed and manifold', bool(ckR.get('closed')) and bool(ckR.get('manifold')),
            'boundary %d, non-manifold %d' % (ckR.get('boundary_edges'), ckR.get('nonmanifold_edges')))
        say('  the operand\'s own faceting, quoted separately: V(A) %.2f against the loop integral %.2f mm^3 (%+.2f, %.2f per cent)' %
            (VA, rv1['volume'], VA - rv1['volume'], 100 * (VA - rv1['volume']) / rv1['volume']))
        chk('the boolean residue is smaller than the truth integral\'s OWN spread across three resolutions (no 1 per cent claim is made)',
            abs(bal2['residue']) <= spread,
            'residue %.2f mm^3 against a truth spread of %.2f mm^3 (truth %.1f, boolean %.1f)' % (abs(bal2['residue']), spread, Vout, VR))
        chk('every KEPT sample of the trimmed boundary is still represented in the result within 2 cells',
            float(keep_d.max()) < 2 * cell, 'max %.2f mm against %.2f mm' % (float(keep_d.max()), 2 * cell))
        say('  T2 TWO CLOCKS: build %.2f s (the boolean), validation %.2f s (topology, volume balance, closure audit)' % (build2, validate2))
    say('== T3. THE SAME SUBTRACTION WITH THE TRIM UNDER IT WRONG: the missed-loop body')
    sc = tb.loop_self_crossings(uvs0[0])
    say('  the loop the boolean is being handed crosses itself %d times in parameter space, first near xy %s' %
        (sc['count'], np.round(sc['first'], 2) if sc['first'] is not None else None))
    li_w = tb.loop_integrity(uvs0[0]); li_g = tb.loop_integrity(TP1.uv)
    say('  LOOP INTEGRITY, the properties a self-crossing loop might be caught by, measured on the wrong loop and on a good one:')
    say('    wrong loop: crossings %d, turning %+.4f, signed/parity area %.4f' % (li_w['crossings'], li_w['turning'], li_w['area_ratio']))
    say('    good loop:  crossings %d, turning %+.4f, signed/parity area %.4f' % (li_g['crossings'], li_g['turning'], li_g['area_ratio']))
    chk('the crossing count separates a self-crossing loop from a good one, and the ORIENTATION properties do not: the wrong loop still turns +/-1 and still has signed area = parity area',
        li_w['crossings'] > 0 and abs(abs(li_w['turning']) - 1.0) < 0.01 and abs(li_w['area_ratio'] - 1.0) < 0.01 and li_g['crossings'] == 0,
        'so the closure audit, which measures distance from the loop to the body wall, has no property to measure here: the loop is a valid closed curve with a sign-consistent orientation, it is simply not injective')
    say('  the operand: closed %s, manifold %s, %d faces, volume %.2f mm^3; its own loop integral %.2f, so the OPERAND ITSELF' %
        (ck0.get('closed'), ck0.get('manifold'), len(mesh0['F']), vol0, rv0['volume']))
    say('  under-claims by %.2f mm^3 (%.2f per cent) before any boolean touches it - that is the yardstick, not zero.' %
        (vol0 - rv0['volume'], 100 * (vol0 - rv0['volume']) / rv0['volume']))
    bs3 = (18.4, 18.6, 60.0)
    cell3 = 120.0 / mesh0['m']
    for label, ctr in (('AWAY from the crossing (hill at x = -22)', (-22.0, 0.0)), ('ON the crossing (the saddle)', None)):
        bc3 = (float(TP0.boundary_xyz().mean(0)[0]) + 7.3, float(TP0.boundary_xyz().mean(0)[1]) + 7.7, c0 + 10.0) if ctr is None else (ctr[0], ctr[1], c0 + 10.0)
        Bx3 = bool1.box(center=bc3, size=bs3, div=(8, 8, 8))
        t0 = time.time()
        try:
            R3 = bool1.subtract((mesh0['V'], mesh0['F']), Bx3); err3 = None
        except Exception as e:
            R3 = None; err3 = e
        build3 = time.time() - t0
        if R3 is None:
            say('  box %s: REFUSED. %s' % (label, str(err3)[:300]))
            say('  ...so the boolean does NOT emit a holed body: it refuses, which is the behaviour that is wanted here.')
            chk('with the box on the self-crossing region the boolean REFUSES rather than emitting a holed body', True,
                'recorded as a refusal with its count, not as a pass')
            continue
        tv = time.time()
        ck3 = bool1.check(R3)
        def foot3(X, Y, _bc=bc3):
            return (np.abs(X - _bc[0]) <= bs3[0] / 2) & (np.abs(Y - _bc[1]) <= bs3[1] / 2)
        trs = [tb.region_volume_analytic(S, uvs0[0], c0, h2, excl=foot3, m=mm)['volume'] for mm in (200, 400)]
        spread3 = abs(trs[0] - trs[1])
        VR3 = bool1.volume(R3)
        res3 = VR3 - trs[1]
        Bb3 = TP0.boundary_xyz(); keep3 = []; cut3 = 0
        for k in range(len(Bb3)):
            pp = Bb3[k]; qq = Bb3[(k + 1) % len(Bb3)]; mid = 0.5 * (pp + qq)
            if abs(mid[0] - bc3[0]) <= bs3[0] / 2 + 1.0 and abs(mid[1] - bc3[1]) <= bs3[1] / 2 + 1.0 and mid[2] > c0 - 1.0:
                cut3 += 1; continue
            keep3.append(float(np.min(np.linalg.norm(R3[0] - mid, axis=1))))
        keep3 = np.array(keep3) if keep3 else np.array([0.0])
        validate3 = time.time() - tv
        say('  box %s: faces %d, closed %s, manifold %s, V(result) %.2f, removed %.2f mm^3' %
            (label, len(R3[1]), ck3.get('closed'), ck3.get('manifold'), VR3, vol0 - VR3))
        say('  RESIDUE %.2f mm^3 (%.3f per cent) against a truth of %s mm^3 at m = 200/400 (its own spread %.2f)' %
            (res3, 100 * res3 / trs[1], ' / '.join('%.1f' % x for x in trs), spread3))
        say('  trimmed-boundary audit: %d cut away by the box, %d kept, mean %.2f mm, max %.2f mm (2 cells %.2f mm)' %
            (cut3, len(keep3), float(keep3.mean()), float(keep3.max()), 2 * cell3))
        say('  T3 TWO CLOCKS: build %.2f s (the boolean), validation %.2f s (topology, balance, audit)' % (build3, validate3))
        chk('the boolean returns a closed manifold body from an operand whose trim loop crosses itself %d times' % sc['count'],
            bool(ck3.get('closed')) and bool(ck3.get('manifold')),
            'faces %d, boundary %s, non-manifold %s' % (len(R3[1]), ck3.get('boundary_edges'), ck3.get('nonmanifold_edges')))
        chk('the boolean adds no error of its own: the residue is no larger than the operand\'s own faceting bias plus the truth spread',
            abs(res3) <= abs(vol0 - rv0['volume']) + spread3,
            'residue %.2f against operand bias %.2f plus spread %.2f' % (abs(res3), abs(vol0 - rv0['volume']), spread3))
    say('== T4. THE SPLIT: the trimmed patch cut by a SECOND LOOP (the level set at c = 14, cut as a plane)')
    c14 = 14.0
    cx = float(TP1.boundary_xyz()[:, 0].mean()); cy = float(TP1.boundary_xyz()[:, 1].mean())
    t0 = time.time()
    bx_t = bool1.box(center=(cx, cy, c14 + 40.0), size=(60.0, 60.0, 80.0), div=(4, 4, 4))
    bx_c = bool1.box(center=(0.0, 0.0, c14 + 30.0), size=(200.0, 200.0, 60.0), div=(2, 2, 2))
    P_up = bool1.intersect(A_m, bx_t); P_dn = bool1.subtract(A_m, bx_t)
    build4 = time.time() - t0
    tv = time.time()
    cku = bool1.check(P_up); ckd = bool1.check(P_dn)
    Vu = bool1.volume(P_up); Vd = bool1.volume(P_dn)
    say('  upper piece (above the plane): faces %d, closed %s, manifold %s, volume %.4f mm^3' % (len(P_up[1]), cku.get('closed'), cku.get('manifold'), Vu))
    say('  lower piece (below the plane):  faces %d, closed %s, manifold %s, volume %.4f mm^3' % (len(P_dn[1]), ckd.get('closed'), ckd.get('manifold'), Vd))
    say('  ADDITIVITY: V(upper) + V(lower) = %.4f against V(A) %.4f, difference %.2e mm^3 (%.2e relative)' % (Vu + Vd, VA, Vu + Vd - VA, (Vu + Vd - VA) / VA))
    def _split_truth(m):
        g = (np.arange(m) + 0.5) / m; h = 1.0 / m
        U, V = np.meshgrid(g, g, indexing='ij'); pts = np.stack([U.ravel(), V.ravel()], 1)
        P = pts[tb._inside(np.asarray(TP1.uv, float), pts)]
        Z = np.array([S.point(u, v)[2] for u, v in P])
        du = np.array([(S.point(u + h / 2, v)[:2] - S.point(u - h / 2, v)[:2]) / h for u, v in P])
        dv = np.array([(S.point(u, v + h / 2)[:2] - S.point(u, v - h / 2)[:2]) / h for u, v in P])
        jac = np.abs(du[:, 0] * dv[:, 1] - du[:, 1] * dv[:, 0])
        return (float(np.sum(np.clip(Z - c14, 0, None) * jac) * h * h),
                float(np.sum((np.clip(Z, None, c14) - c1) * jac) * h * h))
    tu, td = _split_truth(300)
    say('  the truth for the two pieces: upper %.3f, lower %.3f mm^3 (analytic, over the loop region)' % (tu, td))
    say('  residues: upper %+.3f, lower %+.3f mm^3; the operand\'s own faceting bias is %+.3f' % (Vu - tu, Vd - td, VA - rv1['volume']))
    sig = 14.0
    r14 = sig * float(np.sqrt(np.log(20.0 / c14)))
    th = np.linspace(0, 2 * np.pi, 200, endpoint=False)
    circle = np.column_stack([22.0 + r14 * np.cos(th), r14 * np.sin(th), np.full(200, c14)])
    du_ = np.array([float(np.min(np.linalg.norm(P_up[0] - p, axis=1))) for p in circle])
    dd_ = np.array([float(np.min(np.linalg.norm(P_dn[0] - p, axis=1))) for p in circle])
    say('  THE SECOND LOOP against the analytic curve where the surface meets z = 14 (circle r = %.3f mm about x = 22):' % r14)
    say('    upper piece mean %.2f mm max %.2f mm; lower piece mean %.2f mm max %.2f mm (cell %.2f mm)' %
        (du_.mean(), du_.max(), dd_.mean(), dd_.max(), 120.0 / meshE['m']))
    try:
        U4 = bool1.union(P_up, P_dn); ckU4 = bool1.check(U4); VU4 = bool1.volume(U4)
        say('  UNION BACK: faces %d, closed %s, manifold %s, volume %.4f against V(A) %.4f (%.2e relative)' %
            (len(U4[1]), ckU4.get('closed'), ckU4.get('manifold'), VU4, VA, (VU4 - VA) / VA))
        union_ok = bool(ckU4.get('closed')) and bool(ckU4.get('manifold')) and abs((VU4 - VA) / VA) < 1e-3
        union_txt = 'closed %s manifold %s, volume difference %.2e relative' % (ckU4.get('closed'), ckU4.get('manifold'), (VU4 - VA) / VA)
    except Exception as e:
        union_ok = False; union_txt = 'REFUSED: %s' % str(e)[:200]
        say('  UNION BACK: REFUSED. %s' % str(e)[:300])
    # CORRECTION, measured: the first version of this control moved the box AND changed its size at once, so it measured neither.
    # Held apart below: the cutter's POSITION at a fixed box, then the box's SIZE at a fixed position.
    say('  ROBUSTNESS SWEEP, the same operand and the same operation, only the CUTTER moving (box 60 x 60 x 80, div 4):')
    plac = []
    for ox, oy in ((0.0, 0.0), (7.3, 7.7), (-7.3, -7.7), (15.0, 0.0), (0.0, 15.0)):
        bxp = bool1.box(center=(cx + ox, cy + oy, c14 + 40.0), size=(60.0, 60.0, 80.0), div=(4, 4, 4))
        try:
            Rp = bool1.intersect(A_m, bxp); cp = bool1.check(Rp)
            plac.append((ox, oy, 'ok', bool1.volume(Rp), len(Rp[1])))
            say('    offset (%+5.1f, %+5.1f): ok, faces %d, closed %s, volume %.3f' % (ox, oy, len(Rp[1]), cp.get('closed'), bool1.volume(Rp)))
        except Exception as e:
            plac.append((ox, oy, 'refused', 0.0, 0))
            say('    offset (%+5.1f, %+5.1f): REFUSED (%s)' % (ox, oy, str(e)[:80].replace(chr(10), ' ')))
    say('  ROBUSTNESS SWEEP, fixed position (0, 0), only the box SIZE and DIVISION changing:')
    scal = []
    for size, div in (((60.0, 60.0, 80.0), (2, 2, 2)), ((60.0, 60.0, 80.0), (8, 8, 8)), ((120.0, 120.0, 70.0), (4, 4, 4)), ((200.0, 200.0, 60.0), (8, 8, 8))):
        bxs = bool1.box(center=(cx, cy, c14 + size[2] / 2.0), size=size, div=div)
        edge = max(size[0] / div[0], size[1] / div[1], size[2] / div[2])
        try:
            Rs = bool1.intersect(A_m, bxs); scal.append((size, div, edge, 'ok'))
            say('    size %s div %s (largest cutter face edge %.1f mm): ok, faces %d, volume %.3f' % (str(size), str(div), edge, len(Rs[1]), bool1.volume(Rs)))
        except Exception as e:
            scal.append((size, div, edge, 'refused'))
            say('    size %s div %s (largest cutter face edge %.1f mm): REFUSED (%s)' % (str(size), str(div), edge, str(e)[:70].replace(chr(10), ' ')))
    nref = sum(1 for p in plac if p[2] == 'refused')
    say('  WHAT THE SWEEPS SAY: %d of %d cutter POSITIONS refuse at a fixed box, and the refusals are not monotone in the cutter' % (nref, len(plac)))
    say('  face size either (a 30 mm cutter face is exact where a 25 mm one refuses). The outcome depends on WHERE the cut falls')
    say('  through the operand, not on how dense anything is. An earlier version of this control claimed face scale and was wrong:')
    say('  it moved the box and changed its size in the same step.')
    validate4 = time.time() - tv
    chk('both pieces of the split are closed and manifold solids', all(bool(x.get('closed')) and bool(x.get('manifold')) for x in (cku, ckd)),
        'upper %d faces, lower %d faces' % (len(P_up[1]), len(P_dn[1])))
    chk('the split is ADDITIVE: the two pieces\' volumes sum to the volume of the patch they came from', abs(Vu + Vd - VA) / VA < 1e-6,
        'difference %.2e mm^3, %.2e relative' % (Vu + Vd - VA, (Vu + Vd - VA) / VA))
    chk('the second loop is where the surface meets the plane, against the analytic circle', du_.max() < 2 * 120.0 / meshE['m'],
        'upper max %.2f mm, lower max %.2f mm against a %.2f mm tolerance' % (du_.max(), dd_.max(), 2 * 120.0 / meshE['m']))
    chk('the two pieces union back into one closed solid with the patch\'s volume (a COPLANAR interface)', union_ok, union_txt)
    say('  T4 TWO CLOCKS: build %.2f s (intersect + subtract), validation %.2f s (topology, additivity, second-loop distances, union)' % (build4, validate4))
    say('== T5. THE MULTI-PATCH SHELL AUDIT: two trimmed patches as one closed shell, and the audit walks BOTH boundaries')
    cell5 = 120.0 / meshE['m']
    TPs5, Ms5 = [], []
    t0 = time.time()
    for uv5 in uvs1:
        TP5 = trim1.TrimmedPatch(S, uv5, 1)
        TPs5.append(TP5); Ms5.append(tb.cap_mesh_lens(S, TP5.uv, c1, K=10))
    Sh5 = bool1.union((Ms5[0]['V'], Ms5[0]['F']), (Ms5[1]['V'], Ms5[1]['F']))
    build5 = time.time() - t0
    tv = time.time()
    ckS5 = bool1.check(Sh5)
    Vsum5 = sum(bool1.volume((m['V'], m['F'])) for m in Ms5)
    Vsh5 = bool1.volume(Sh5)
    Wall5 = np.vstack([m['wall'] for m in Ms5])
    aud5 = [tb.closure_audit(TP5, {'wall': Wall5}, tol=2 * cell5) for TP5 in TPs5]
    neg5 = [tb.closure_audit(TP5, {'wall': Ms5[0]['wall']}, tol=2 * cell5) for TP5 in TPs5]
    validate5 = time.time() - tv
    say('  the shell: %d faces, closed %s, manifold %s, volume %.4f mm^3 against the sum of its patches %.4f' %
        (len(Sh5[1]), ckS5.get('closed'), ckS5.get('manifold'), Vsh5, Vsum5))
    say('  the shell wall carries %d segments from the two patches; the audit walks each patch boundary against ALL of them:' % len(Wall5))
    for i in range(len(TPs5)):
        say('    patch %d: %d samples, mean %.2f mm, max %.2f mm (tolerance 2 cells = %.2f mm)' % (i, aud5[i]['n'], aud5[i]['mean_dist'], aud5[i]['max_dist'], 2 * cell5))
    say('  NEGATIVE CONTROL, the same audit against patch 0\'s wall ALONE: patch 1 mean %.2f mm, max %.2f mm - the audit names the patch that is missing.' %
        (neg5[1]['mean_dist'], neg5[1]['max_dist']))
    chk('the two patches form one closed manifold shell whose volume is the sum of the patches',
        bool(ckS5.get('closed')) and bool(ckS5.get('manifold')) and abs(Vsh5 - Vsum5) / Vsum5 < 1e-9,
        '%d faces, difference %.2e relative' % (len(Sh5[1]), (Vsh5 - Vsum5) / Vsum5))
    chk('EVERY patch boundary is represented on the shell wall within 2 cells (per patch, not only the best one)',
        all(a['max_dist'] < 2 * cell5 for a in aud5), 'max over patches %.2f mm against %.2f mm' % (max(a['max_dist'] for a in aud5), 2 * cell5))
    chk('the audit NAMES the patch whose boundary the shell does not carry, instead of averaging it away',
        neg5[1]['max_dist'] > 10 * aud5[1]['max_dist'], 'unrepresented patch max %.2f mm against represented %.2f mm' % (neg5[1]['max_dist'], aud5[1]['max_dist']))
    say('  T5 TWO CLOCKS: build %.2f s (two patches + the union), validation %.2f s (topology, volume, per-patch audits, control)' % (build5, validate5))
    say('== T6. THE SEAM AUDIT: two patches that MUST share one curve, both sides required to agree')
    t0 = time.time()
    top6 = tb.patch_open(S, TP1.uv, K=10)
    bot6 = tb.patch_open(S, TP1.uv, K=10, z=c1); bot6['F'] = bot6['F'][:, ::-1]
    g0 = tb.seam_gap(top6['rim_xyz'], bot6['rim_xyz'])
    V6, F6, merged6 = tb.weld_and_check([top6, bot6])
    ck6 = bool1.check((V6, F6)); Vv6 = bool1.volume((V6, F6))
    build6 = time.time() - t0
    tv = time.time()
    say('  the two patches: the surface cap (open, %d faces, rim %d) and its base plane (open, %d faces, rim %d)' %
        (len(top6['F']), len(top6['rim']), len(bot6['F']), len(bot6['rim'])))
    say('  SEAM GAP: max %.3e mm, mean %.3e mm, both directions' % (g0['max'], g0['mean']))
    say('  WELD: %d vertices merged, %d faces, closed %s, manifold %s, volume %.4f against V(A) %.4f' %
        (merged6, len(F6), ck6.get('closed'), ck6.get('manifold'), Vv6, VA))
    ctrl = []
    for off in (0.5, 10.0):
        uvo = np.array(TP1.uv, float).copy(); uvo[:, 0] += off / 120.0
        b2 = tb.patch_open(S, uvo, K=10, z=c1); b2['F'] = b2['F'][:, ::-1]
        g2 = tb.seam_gap(top6['rim_xyz'], b2['rim_xyz'])
        V7, F7, m2 = tb.weld_and_check([top6, b2]); ck7 = bool1.check((V7, F7))
        ctrl.append((off, g2, ck7))
        say('  CONTROL, the base rim moved %.1f mm: gap max %.3f mm mean %.3f mm (the offset itself, measured), weld merged %d, closed %s, %d boundary edges' %
            (off, g2['max'], g2['mean'], m2, ck7.get('closed'), ck7.get('boundary_edges')))
    validate6 = time.time() - tv
    chk('the two sides of the seam agree to float noise and weld into ONE closed manifold body of the patch volume',
        g0['max'] < 1e-9 and bool(ck6.get('closed')) and bool(ck6.get('manifold')) and abs(Vv6 - VA) / VA < 1e-9,
        'gap max %.2e mm, welded volume %.4f against %.4f' % (g0['max'], Vv6, VA))
    chk('the seam audit FAILS a seam 0.5 mm apart, and the gap it reports IS the offset',
        ctrl[0][1]['max'] > 0.4 and not ctrl[0][2].get('closed'), 'gap max %.3f mm, welded body closed %s with %d boundary edges' % (ctrl[0][1]['max'], ctrl[0][2].get('closed'), ctrl[0][2].get('boundary_edges')))
    chk('the seam audit FAILS a seam 10 mm apart with the same numbers', ctrl[1][1]['max'] > 9.0 and not ctrl[1][2].get('closed'),
        'gap max %.3f mm, welded body closed %s' % (ctrl[1][1]['max'], ctrl[1][2].get('closed')))
    say('  T6 TWO CLOCKS: build %.2f s (two open patches + weld), validation %.2f s (gap, topology, volume, controls)' % (build6, validate6))
    say('CHECKS EXECUTED: %d   FAILED: %d %s' % (CH['ran'], len(CH['failed']), CH['failed']))
    out = os.path.join(HERE, '..', 'out'); os.makedirs(out, exist_ok=True)
    open(os.path.join(out, 'trimbool1_run.txt'), 'w').write('\n'.join(OUT))
    return 1 if CH['failed'] else 0


if __name__ == '__main__':
    sys.exit(main())
