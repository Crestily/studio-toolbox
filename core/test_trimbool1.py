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

THE CONFORMING CUT'S BODY IS OPEN, so NO VOLUME BALANCE MAY BE QUOTED FROM IT. It is the four-patch body of
scripts/trim1_cutbody.py: the seam is conformal (zero bowties, identical seam edge sets on both sides, pinned by
core/test_cutconform1.py), and 8 boundary edges remain at every level - four per crossing point, one per sheet. The pin asserts
the boundary count and the openness so that a balance cannot be read off this body by accident.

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

    print('== 3. the conforming cut: the seam is conformal, and the body is OPEN so no balance is quoted from it')
    v_mid = 0.5 * (loop[:, 1].min() + loop[:, 1].max())
    u22 = seam_u(S, v_mid)
    r = cc.cut(S, loop, 0, u22, refine=2)
    assert r['segA'] == r['segB'], 'the two sides do not use the same seam edges'
    nbow, _bow, _ = cc.pair_bowties(r['V'], r['FA'], r['FB'])
    assert nbow == 0, '%d bowtie vertices on the cut pair' % nbow
    V = r['V']
    Vb = np.column_stack([V[:, 0], V[:, 1], np.full(len(V), Z0)])
    parts = [dict(V=V, F=r['FA']), dict(V=V, F=r['FB']), dict(V=Vb, F=r['FA'][:, ::-1]), dict(V=Vb, F=r['FB'][:, ::-1])]
    Vw, Fw, _m = tb.weld_and_check(parts)
    ck = bool1.check((Vw, Fw))
    err = float(ck['volume']) - VREF
    print('   refine 2: faces %d, bowties %d, boundary edges %d, closed %s, volume %+.3f mm3 from the conforming reference'
          % (int(ck['tris']), nbow, int(ck['boundary_edges']), ck['closed'], err))
    assert int(ck['boundary_edges']) == 8, ('the cut body has %d boundary edges, not the recorded 8 (four per crossing point, one '
                                            'per sheet); if it is CLOSED now the crossing-point closure has been fixed and this pin '
                                            'must be updated with the new balance, not relaxed' % int(ck['boundary_edges']))
    assert not ck['closed'], 'the cut body reads closed with 8 boundary edges: the checker and the count disagree'
    print('   -> an open body has no volume to balance. The cut\'s pass condition is the seam (zero bowties, identical edge sets).')

    print('TRIM AUDIT PIN: OK  (%.1f s)' % (time.time() - t_all))


if __name__ == '__main__':
    main()
