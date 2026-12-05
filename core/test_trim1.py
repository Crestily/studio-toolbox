"""The trim's refusals, on the loop that actually failed, plus the one that has to pass.

WHY THIS FILE EXISTS. scenes/trimbool1_bodies.py built a CLOSED, MANIFOLD body from a loop that crosses itself 12 times in
parameter space, and the trimmed-boundary distance audit PASSED it (mean 0.73 mm against a 4.00 mm tolerance). The audit is a
distance instrument over a built body: it can see a trim that went somewhere wrong, and it cannot see malformed input, because
at the moment the loop is malformed there is no body to measure. Main's diagnosis, 2026-12-05 11:14: the refusal belongs at
the loop, on the polyline, in parameter space, before any body exists.

So the loop is validated in TrimmedPatch.__init__ itself and there is no constructor argument that turns the check off. The only
way to hold a patch whose loop the trim refuses is .unchecked(): a different name, a required reason, and validated=False on the
object, because every body in this repo built from a refused loop is one built to show what ignoring the trim costs.

CASES, each one a case that has been observed to fail:
  1. the REAL refused loop - the saddle row ssi1 refused, 12 self-crossings, out/ssi1_state.pkl - is refused at the loop by
     both entry points, with the COUNT and the crossing POINTS in the refusal;
  2. the constructor refuses it too: a bypass that builds a TrimmedPatch directly was the hole;
  3. .unchecked() is the only route to such a patch, and it cannot be taken without saying why;
  4. the honest loop passes, with a real area, and the crossing counter reports zero on it;
  5. a doubled segment - the same edge walked twice - is refused too, because no sign test sees it.

Run: python3 core/test_trim1.py
"""
import os
import sys
import pickle
import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ('core', 'scenes', 'scripts'):
    sys.path.insert(0, os.path.join(HERE, d))
import trim1                    # noqa: E402
import trimbool1 as tb          # noqa: E402
from trimbool1_bodies import hills, height_patch   # noqa: E402
from trim1_halfbody import load_loop, Z0            # noqa: E402


def refused(fn):
    try:
        fn()
        return None
    except trim1.TrimRefusal as e:
        return e


def wrong_loop():
    """The loop the intersector REFUSED, taken from its own refused answer: the row where the truth is two loops and the
    intersector reported one. This is the loop the audit passed a body built from."""
    st = pickle.load(open(os.path.join(HERE, 'out', 'ssi1_state.pkl'), 'rb'))
    C = st['C']
    Q = C['store'][0.01]
    from trim1_halfbody import closed_uvs
    uvs = closed_uvs(Q)
    assert Q['status'] == 'REFUSED' and len(uvs) == 1, 'the recorded row is not the refused one-loop row'
    return np.asarray(uvs[0], float)


def main():
    h2 = hills()
    S = height_patch(lambda x, y: float(h2(x, y)), name='hills')
    P = wrong_loop()
    good = load_loop()

    print('== 1. the loop that crosses itself, refused at the loop, by both entry points')
    sc = tb.loop_self_crossings(P)
    assert sc['count'] == 12, 'the recorded refused loop has 12 self-crossings (LOG_trimbool1.md, T3); this one has %d' % sc['count']
    e = refused(lambda: trim1.trim_by_uv(S, np.vstack([P, P[:1]]), which=1))
    assert e is not None and e.kind == 'self-intersecting', 'trim_by_uv did not refuse the self-crossing loop: %r' % e
    assert e.detail['count'] == 12, 'the refusal carries count %r, the loop has 12' % e.detail.get('count')
    assert len(e.detail['points']) == 12 and len(e.detail['pairs']) == 12, 'the refusal must carry every crossing point and pair'
    assert '12 time(s)' in e.msg, 'the refusal message does not name the count: %r' % e.msg
    u, v = e.detail['points'][0]
    assert 0.0 <= u <= 1.0 and 0.0 <= v <= 1.0, 'the first crossing point is not in parameter space: %r' % (e.detail['points'][0],)
    print('   refused: %s' % e.msg)
    print('   detail: count %d, kinds %s, first point %s' % (e.detail['count'], e.detail['kinds'], np.round(e.detail['points'][0], 4).tolist()))

    print('== 2. the CONSTRUCTOR refuses it: there is no bypass into a TrimmedPatch')
    e2 = refused(lambda: trim1.TrimmedPatch(S, P, 1))
    assert e2 is not None and e2.kind == 'self-intersecting', 'TrimmedPatch(S, crossed_loop) did not refuse: %r' % e2

    print('== 3. .unchecked() is the only route to such a patch, and it cannot be silent')
    e3 = refused(lambda: trim1.TrimmedPatch.unchecked(S, P, 1, why=''))
    assert e3 is not None and e3.kind == 'unchecked-needs-reason', 'unchecked() accepted an empty reason: %r' % e3
    tp = trim1.TrimmedPatch.unchecked(S, P, 1, why='pin: what a mask-only body does with a loop the trim refuses')
    assert tp.validated is False and tp.why and 'pin' in tp.why, 'the unchecked patch does not record that it is unchecked'

    print('== 4. the honest loop passes, and the crossing counter reports zero on it')
    assert trim1._self_crossings(good) == [], 'the good loop reports self-crossings'
    TPG = trim1.TrimmedPatch(S, good, 1)          # a POLYGON: closed by its last edge, the form every region here is written in
    assert TPG.validated is True and TPG.why is None
    assert TPG.stats['area_uv'] > 0 and TPG.stats['n'] == len(good), 'the validated stats are not the loop stats: %r' % (TPG.stats,)
    assert refused(lambda: trim1.trim_by_uv(S, good, which=1)) is None, 'the good loop was refused'
    print('   good loop: %d points, uv area %.6f, perimeter %.4f' % (TPG.stats['n'], TPG.stats['area_uv'], TPG.stats['perimeter_uv']))
    print('   a polygon is closed by its last edge; the closure question is asked of the intersector branch, where it means something')
    Rbad = dict(status='OK', branches=[dict(kind='closed', params=[[0.2, 0.2, 0.0, 0.0], [0.8, 0.2, 0.0, 0.0],
                                                                     [0.8, 0.8, 0.0, 0.0], [0.2, 0.8, 0.0, 0.0],
                                                                     [0.21, 0.2, 0.0, 0.0]])])
    e4 = refused(lambda: trim1.loop_uv(Rbad, 1))
    assert e4 is not None and e4.kind == 'open-loop', 'an intersector branch closed in 3D and open in uv was not refused: %r' % e4
    assert abs(e4.detail['gap'] - 0.01) < 1e-9, 'the open-loop refusal does not carry the gap: %r' % (e4.detail,)
    Rgood = dict(status='OK', branches=[dict(kind='closed', params=[[0.2, 0.2, 0.0, 0.0], [0.8, 0.2, 0.0, 0.0],
                                                                      [0.8, 0.8, 0.0, 0.0], [0.2, 0.8, 0.0, 0.0],
                                                                      [0.2, 0.2, 0.0, 0.0]])])
    uv_g = trim1.loop_uv(Rgood, 1)
    assert len(uv_g) == 4, 'the closed branch was not normalised to a 4-point polygon: %d' % len(uv_g)

    print('== 5. a doubled segment: the same edge walked twice, which no sign test sees')
    D = np.vstack([good, good[10:14], good[:1]])   # a four-point stretch of the honest loop walked a second time, non-adjacently
    e5 = refused(lambda: trim1.trim_by_uv(S, D, which=1))
    assert e5 is not None and e5.kind == 'self-intersecting', 'the doubled segment was not refused: %r' % e5
    assert 'doubled' in e5.detail['kinds'], 'the doubled segment was not named as one: %r' % (e5.detail['kinds'],)
    print('   refused: %s' % e5.msg)

    print('TRIM LOOP PIN: OK')


if __name__ == '__main__':
    main()
