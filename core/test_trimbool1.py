"""The trimmed-boundary audit: what it sees, what it cannot see, and what the conforming cut's body may not be asked.

THE AUDIT IS GOOD AT ONE THING, and this file pins that it is good at it while asserting its blind spot rather than describing it.

  honest body   the trim was honoured: the trimmed boundary sits within a quarter of a cell of the body's own wall.
  ignored body  the body was built from the parameter rectangle, the trim ignored: tens of cells away.
  BOTH ARE CLOSED AND MANIFOLD. That is asserted, not remarked on: no topology check separates an honoured trim from an ignored
  one, which is why the audit exists.

WHAT IT CANNOT DO, and where the refusal had to go instead. A loop that crosses itself is malformed INPUT: at that moment there
is no body, so a distance audit over a body has nothing to measure. The body built from the refused saddle loop - 12
self-crossings - is closed, manifold, and PASSES the audit here, which is the measurement that made the point. The refusal
belongs on the loop, in parameter space, before the build: core/trim1.py's, pinned by core/test_trim1.py.

THE CONFORMING CUT'S BODY WAS OPEN AT THE CROSSINGS, and it closes when the crossing is solved ON THE RIM. The chord crossing
sits off the rim curve by O(chord^2) - measured +2.48e-02 and +1.13e-02 mm off the plane at refine 2 - so the top sheet's
crossing vertex and its base copy were two vertices 2.5e-2 mm apart and the rim edges there did not pair: 8 boundary edges, four
per crossing, one per sheet. With cutconform1.rim_plane_solver the crossing is the point of the surface that is on the seam AND on
the plane, the two copies coincide, and the body is SOLID with 0 boundary edges. Both are asserted here, the open one as the
CONTROL: without it the closure could be reading something other than the rim solve.

Run: python3 core/test_trimbool1.py
"""
import os
import sys
import pickle
import time
import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ('core', 'scenes', 'scripts'):
    sys.path.insert(0, os.path.join(HERE, d))
import trim1                    # noqa: E402
import trimbool1 as tb          # noqa: E402
import bool1                    # noqa: E402
import cutconform1 as cc        # noqa: E402
from trimbool1_bodies import hills, height_patch, closed_uvs   # noqa: E402
from trim1_halfbody import load_loop, seam_u, Z0                # noqa: E402

VREF = 1892.369709189


def main():
    t_all = time.time()
    h2 = hills()
    S = height_patch(lambda x, y: float(h2(x, y)), name='hills')
    loop = load_loop()
    rect = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]])
    m = 24
    cell = 120.0 / m

    print('== 1. the audit separates an honoured trim from an ignored one, and topology separates neither')
    TP = trim1.TrimmedPatch(S, loop, 1)
    TPrect = trim1.TrimmedPatch(S, rect, 1)
    mesh_h = tb.cap_mesh(S, loop, Z0, m=m)
    mesh_r = tb.cap_mesh(S, rect, Z0, m=m)
    a_h = tb.closure_audit(TP, mesh_h, tol=2 * cell)
    a_i = tb.closure_audit(TP, mesh_r, tol=2 * cell)
    ck_h = bool1.check((mesh_h['V'], mesh_h['F']))
    ck_i = bool1.check((mesh_r['V'], mesh_r['F']))
    print('   honest : mean %.3f mm (%.2f cells), max %.3f mm, closed %s manifold %s'
          % (a_h['mean_dist'], a_h['mean_dist'] / cell, a_h['max_dist'], ck_h.get('closed'), ck_h.get('manifold')))
    print('   ignored: mean %.3f mm (%.2f cells), max %.3f mm, closed %s manifold %s'
          % (a_i['mean_dist'], a_i['mean_dist'] / cell, a_i['max_dist'], ck_i.get('closed'), ck_i.get('manifold')))
    assert ck_h.get('closed') and ck_h.get('manifold'), 'the honest body is not a solid: %r' % (ck_h,)
    assert ck_i.get('closed') and ck_i.get('manifold'), ('the IGNORED-trim body is not closed and manifold, so topology would '
                                                         'have caught it and the audit would be redundant: %r' % (ck_i,))
    assert a_h['mean_dist'] < 0.4 * cell, 'the honoured trim is %.3f mm from the wall, more than 0.4 cells (%.3f mm)' % (
        a_h['mean_dist'], 0.4 * cell)
    assert a_i['mean_dist'] > 5.0 * cell, 'the ignored trim reads %.3f mm, under 5 cells (%.3f mm): the instrument cannot see it' % (
        a_i['mean_dist'], 5.0 * cell)
    assert a_i['mean_dist'] > 10 * a_h['mean_dist'], 'the two are not separated by an order of magnitude'

    print('== 2. the loop that crosses itself: the body is built anyway, and the audit PASSES it')
    st = pickle.load(open(os.path.join(HERE, 'out', 'ssi1_state.pkl'), 'rb'))
    C = st['C']
    c0 = C['saddle'] + 0.01
    uv0 = closed_uvs(C['store'][0.01])[0]
    sc = tb.loop_self_crossings(uv0)
    assert sc['count'] == 12, 'the recorded refused loop has 12 self-crossings; this one has %d' % sc['count']
    assert trim1._self_crossings(uv0) != [], 'the trim loop check does not see the 12 crossings'
    TPbad = trim1.TrimmedPatch.unchecked(S, uv0, 1, why='pin: the body a mask-only build emits from a loop the trim refuses')
    mesh_b = tb.cap_mesh(S, uv0, c0, m=m)
    a_b = tb.closure_audit(TPbad, mesh_b, tol=2 * cell)
    ck_b = bool1.check((mesh_b['V'], mesh_b['F']))
    print('   %d self-crossings, body closed %s manifold %s, audit mean %.3f mm against a %.2f mm tolerance: PASSES'
          % (sc['count'], ck_b.get('closed'), ck_b.get('manifold'), a_b['mean_dist'], 2 * cell))
    assert ck_b.get('closed') and ck_b.get('manifold'), 'the malformed-loop body is not a solid, so topology WOULD catch it'
    assert a_b['mean_dist'] < 2 * cell, ('the audit does NOT pass the malformed-loop body (mean %.3f mm against %.2f mm), so the '
                                         'recorded finding that the audit cannot see malformed input no longer holds' % (
                                             a_b['mean_dist'], 2 * cell))

    print('== 3. the conforming cut: the seam is conformal, and the body CLOSES only when the crossing is solved on the rim')
    v_mid = 0.5 * (loop[:, 1].min() + loop[:, 1].max())
    u22 = seam_u(S, v_mid)

    def body(rim_solve, **kw):
        r = cc.cut(S, loop, 0, u22, refine=2, rim_solve=rim_solve, **kw)
        assert r['segA'] == r['segB'], 'the two sides do not use the same seam edges'
        V = r['V']
        Vb = np.column_stack([V[:, 0], V[:, 1], np.full(len(V), Z0)])
        parts = [dict(V=V, F=r['FA']), dict(V=V, F=r['FB']),
                 dict(V=Vb, F=r['FA'][:, ::-1]), dict(V=Vb, F=r['FB'][:, ::-1])]
        Vw, Fw, _m = tb.weld_and_check(parts)
        n, _bow, _ = cc.pair_bowties(Vw, Fw, np.zeros((0, 3), int))
        return bool1.check((Vw, Fw)), n

    ck_chord, n_chord = body(None, chord_crossing_open_body=True)
    ck_rim, n_rim = body(cc.rim_plane_solver(S, Z0))
    ck_plain, n_plain = body(None)
    print('   PLAIN call (no rim_solve): closed %s, boundary edges %d, bowties %d, volume %+.3f'
          % (ck_plain['closed'], int(ck_plain['boundary_edges']), n_plain, float(ck_plain['volume']) - VREF))
    assert ck_plain['closed'] and int(ck_plain['boundary_edges']) == 0 and n_plain == 0, (
        'the PLAIN call returned an open body (%d boundary edges): a caller who does not know rim_solve gets a non-solid'
        % int(ck_plain['boundary_edges']))
    assert abs(float(ck_plain['volume']) - float(ck_rim['volume'])) < 1e-9, 'the plain call is not the rim-solved body'
    # non-planar rim: the plain call must REFUSE, naming the crossing, not return the chord body
    h2 = hills()
    St = height_patch(lambda x, y: float(h2(x, y)) + 0.5 * float(x), name='hills_tilted')
    try:
        cc.cut(St, loop, 0, seam_u(St, v_mid), refine=2)
        raise AssertionError('the plain call on a rim that is not on one plane returned a body instead of refusing')
    except ValueError as e:
        msg = str(e)
        assert 'rim solver cannot resolve' in msg and 'crosses the rim at uv' in msg, msg
        print('   non-planar rim, plain call REFUSES: ' + msg[:150] + '...')
    print('   chord crossing (chord_crossing_open_body=True): closed %s, boundary edges %d, bowties %d, volume %+.3f from the conforming reference'
          % (ck_chord['closed'], int(ck_chord['boundary_edges']), n_chord, float(ck_chord['volume']) - VREF))
    print('   crossing solved on the rim    : closed %s, boundary edges %d, bowties %d, volume %+.3f from the conforming reference'
          % (ck_rim['closed'], int(ck_rim['boundary_edges']), n_rim, float(ck_rim['volume']) - VREF))
    assert n_chord == 0 and n_rim == 0, 'the seam is not conformal: %d and %d bowties' % (n_chord, n_rim)
    assert int(ck_chord['boundary_edges']) == 8 and not ck_chord['closed'], (
        'the chord-crossing control no longer shows the open body it was recorded with (%d boundary edges, closed %s) - without '
        'that control the closure below could be reading something other than the rim solve'
        % (int(ck_chord['boundary_edges']), ck_chord['closed']))
    assert ck_rim['closed'] and ck_rim['manifold'] and ck_rim['verdict'] == 'SOLID', (
        'the cut body does not close: closed %s, manifold %s, verdict %s, boundary %d'
        % (ck_rim['closed'], ck_rim['manifold'], ck_rim['verdict'], int(ck_rim['boundary_edges'])))
    assert int(ck_rim['boundary_edges']) == 0 and int(ck_rim['nonmanifold_edges']) == 0, (
        'the closed body still has %d boundary and %d non-manifold edges'
        % (int(ck_rim['boundary_edges']), int(ck_rim['nonmanifold_edges'])))
    print('   the volume is a volume now: a balance may be quoted from this body, and the pin says so')

    print('TRIM AUDIT PIN: OK  (%.1f s)' % (time.time() - t_all))


if __name__ == '__main__':
    main()
