"""subdiv1 chain, links 3 and 4: the limit mesh into the real boolean, and the wall.

Run: python3 scripts/subdiv1_bool_wall.py
Everything is a model unit (the repo declares no physical unit); the wall thickness is named as a FRACTION of the smallest
concave radius, which is the only unit-free way to say it, and every run prints that ratio.

  LINK 3  a real subtraction at each density, the same cutter every time, with the CONTACT SET counted beside the
          topology and the volume balance - and the engine's own loss record quoted, because a closed manifold result
          that lost surface silently is the defect this whole route was questioned about.
  LINK 4  a real wall (body minus inward offset) at the production density, at three thickness-to-radius ratios, with the
          fold looked for BEFORE the boolean sees the operand.
"""
import contextlib
import io
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), HERE]

import numpy as np
import subdiv1 as SD
import thick1 as TK
import contact1 as CT
import bool1
import importlib.util

_spec = importlib.util.spec_from_file_location('subdiv1_chain', os.path.join(HERE, 'subdiv1_chain.py'))
CH = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CH)

CUTTER = dict(center=(0.55, 0.30, 0.0), size=(0.9, 0.9, 1.6))     # transverse: no face coplanar with anything


def loss_lines(fn, *a, **k):
    """Run the boolean with its own report captured (STDOUT AND STDERR: the loss lines go to stderr, and a capture that
    only watched stdout reported 0 lost on a pass that printed two lost faces), and quote what it said."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        out = fn(*a, **k)
    txt = buf.getvalue()
    return out, dict(lost=int(txt.count('LOST A FACE AT PASS END')), unrecorded=int(txt.count('UNRECORDED SURFACE CHANGE')),
                     lines=[ln.strip() for ln in txt.splitlines()
                            if 'LOST A FACE AT PASS END' in ln or 'UNRECORDED SURFACE CHANGE' in ln][:3])


def overlap_mc(A, B, n=60000, seed=3):
    """Overlap volume by Monte Carlo, because the engine's own intersect REFUSES this pair at the production density and a
    balance against a refused reference is not a balance. Uniform samples in the overlapping bbox, inside tested by the
    engine's own parity test; the standard error is reported so the residue can be read against it."""
    (Va, Fa), (Vb, Fb) = A, B
    lo = np.maximum(Va.min(0), Vb.min(0))
    hi = np.minimum(Va.max(0), Vb.max(0))
    rng = np.random.default_rng(seed)
    P = lo + (hi - lo) * rng.random((n, 3))
    ia = bool1.contains((Va, Fa), P)
    ib = bool1.contains((Vb, Fb), P)
    p = float((ia & ib).mean())
    box = float(np.prod(hi - lo))
    return dict(volume=p * box, se=float(np.sqrt(max(p * (1 - p), 1e-12) / n) * box), samples=n)


def build(bump=None):
    if bump is not None:
        CH.BUMP = bump
    V, Q, crep = SD.cage_from_patches(CH.build_patches(), m=CH.M_CAGE)
    return V, Q


def main():
    t_cage = time.time()
    V, Q = build()
    t_cage = time.time() - t_cage
    diag = SD.cage_check(V, Q)['bbox_diag']
    body = {}
    timings = {}
    for rel, name in ((1.0 / 50, 'L2'), (1.0 / 200, 'L3'), (1.0 / 800, 'L4')):
        t0 = time.time()
        r = SD.to_target(V, Q, SD.target_rel(V, Q, rel))
        t1 = time.time()
        Vc, Qc = r['V'], r['Q']
        t2 = time.time()
        Vt, Ft = SD.triangles(Vc, Qc)
        t3 = time.time()
        rv = bool1.check((Vt, Ft))
        t4 = time.time()
        if not (rv['closed'] and rv['manifold']):
            raise SystemExit('REFUSED: %s limit mesh is not a solid: %s' % (name, rv))
        body[name] = (Vt, Ft, rv, r)
        timings[name] = dict(search=t1 - t0, build=(t2 - t1) + (t3 - t2), check=t4 - t3)
        print('%s: %d tris, volume %.4f, solid %s, chord %.4e, search %.3f s, build %.3f s, check %.3f s'
              % (name, rv['tris'], rv['volume'], rv['verdict'], r['error']['max'], t1 - t0,
                 (t2 - t1) + (t3 - t2), t4 - t3), flush=True)

    cutter = bool1.box(center=CUTTER['center'], size=CUTTER['size'])
    sub = {}
    print('')
    print('LINK 3 - subtraction, transverse cutter (box %s, no face coplanar with the body)' % (CUTTER,), flush=True)
    print('body    tris  coplanar same/opposite   near<=1e-3  near<=1e-2   result  tris   volume   balance rel (mc se)      lost  unrec   t s', flush=True)
    for name in ('L2', 'L3', 'L4'):
        Vm, Fm, rv, r = body[name]
        t0 = time.time()
        cp = CT.coplanar((Vm, Fm), cutter, tol_plane=1e-6 * diag)
        nr1 = CT.near((Vm, Fm), cutter, 1e-3 * diag)
        nr2 = CT.near((Vm, Fm), cutter, 1e-2 * diag)
        res, loss = loss_lines(bool1.subtract, (Vm, Fm), cutter)
        dt = time.time() - t0
        rr = bool1.check(res)
        sub[name] = dt
        ov = overlap_mc((Vm, Fm), cutter)
        expect = rv['volume'] - ov['volume']
        bal = (rr['volume'] - expect) / max(abs(expect), 1e-300)
        se = ov['se'] / max(abs(expect), 1e-300)
        print('%-6s %6d  %5d / %-6d        %8d   %8d   %-6s %6d  %8.4f  %+11.3e (%.1e)  %4d  %4d  %5.2f'
              % (name, rv['tris'], cp['same_side'], cp['opposite'], nr1['faces'], nr2['faces'], rr['verdict'],
                 rr['tris'], rr['volume'], bal, se, loss['lost'], loss['unrecorded'], dt), flush=True)
        for ln in loss['lines']:
            print('        ENGINE: %s' % ln[:190], flush=True)

    print('')
    print('END TO END (the cage is built once, %.3f s, and counted in each density; every stage is clocked separately and no '
          'stage is counted twice)' % t_cage, flush=True)
    print('density  cage+search  build  check  subtract  TOTAL s', flush=True)
    for name in ('L2', 'L3', 'L4'):
        tt = timings[name]
        print('%-7s  %11.3f  %5.3f  %5.3f  %8.3f  %6.2f'
              % (name, t_cage + tt['search'], tt['build'], tt['check'], sub[name],
                 t_cage + tt['search'] + tt['build'] + tt['check'] + sub[name]), flush=True)

    Vm, Fm, rv, r = body['L4']
    ztop = float(Vm[:, 2].max())
    graze = bool1.box(center=(0.0, 0.0, ztop - 0.004 * diag + 0.8), size=(4.0, 4.0, 1.6))
    print('')
    print('LINK 3b - grazing cutter: bottom face %.4f above the body top (0.004 of the diagonal)' % (0.004 * diag), flush=True)
    cp = CT.coplanar((Vm, Fm), graze, tol_plane=1e-6 * diag)
    nr1 = CT.near((Vm, Fm), graze, 1e-3 * diag)
    res, loss = loss_lines(bool1.subtract, (Vm, Fm), graze)
    rr = bool1.check(res)
    ov = overlap_mc((Vm, Fm), graze)
    expect = rv['volume'] - ov['volume']
    bal = (rr['volume'] - expect) / max(abs(expect), 1e-300)
    print('  contact coplanar same-side %d opposite %d; faces within 1e-3 of the cutter: %d' % (cp['same_side'], cp['opposite'], nr1['faces']), flush=True)
    print('  result %s, tris %d, volume %.4f, balance rel %+.3e (mc se %.1e), lost %d, unrecorded %d'
          % (rr['verdict'], rr['tris'], rr['volume'], bal, ov['se'] / max(abs(expect), 1e-300), loss['lost'], loss['unrecorded']), flush=True)
    for ln in loss['lines']:
        print('  ENGINE: %s' % ln[:190], flush=True)

    Vm0, Fm0, rv0, r0 = body['L4']
    cur0 = TK.curvature(*bool1.orient((Vm0, Fm0)))
    print('')
    print('LINK 4 - wall. The smooth body has %d concave vertices (k2 min %+.3f), so its smallest concave radius is undefined '
          'and a wall has nothing to fold against: R = %s. The wall link is therefore run on a DENTED cage (one Gaussian '
          'dent, h = -0.42, sigma 0.22 of the face), which is the same authoring path with a concave region in it.'
          % (cur0['concave_verts'], cur0['k2'].min(), cur0['R_concave']), flush=True)
    Vd, Qd = build(dict(face=2, sign=+1, u0=0.50, v0=0.50, h=-0.42))
    rd = SD.to_target(Vd, Qd, SD.target_rel(Vd, Qd, 1.0 / 800))
    Vm, Fm, rv = SD.mesh_at(rd['V'], rd['Q'], 0)
    Vm, Fm = bool1.orient((Vm, Fm))
    cur = TK.curvature(Vm, Fm)
    R = cur['R_safe']
    print('  dented body: %d tris, chord %.4e, volume %.4f, solid %s' % (rv['tris'], rd['error']['max'], rv['volume'], rv['verdict']), flush=True)
    print('  curvature: k1 max %.3f, k2 min %.3f, %d concave vertices. smallest CONVEX radius %.4f, smallest CONCAVE radius %.4f, safe distance %.4f'
          % (cur['k1'].max(), cur['k2'].min(), cur['concave_verts'], cur['R_convex'], cur['R_concave'], R), flush=True)
    print('ratio  t         inverted  min_n_dot  offset solid  wall verdict  tris   volume   wall/solid   t/Rconc  t/Rconv   t s', flush=True)
    for ratio in (0.25, 0.60, 0.95):
        t = -ratio * R
        t0 = time.time()
        try:
            Vw, Fw, rep = TK.shell(Vm, Fm, t, ratio=ratio)
        except TK.FoldError as e:
            print('%-5.2f  %9.5f  REFUSED: %s' % (ratio, t, e), flush=True)
            continue
        dt = time.time() - t0
        rw = bool1.check((Vw, Fw))
        print('%-5.2f  %9.5f  %8d  %9.4f  %-12s  %-12s %6d  %8.4f  %11.4f  %7.3f  %7.3f  %6.2f'
              % (ratio, t, rep['inverted'], rep['min_normal_dot'], rep['inner']['verdict'], rw['verdict'],
                 rw['tris'], rw['volume'], rw['volume'] / rv['volume'], abs(t) / cur['R_concave'],
                 abs(t) / cur['R_convex'], dt), flush=True)

    print('')
    print('NOT COVERED: one cage and one cutter shape; the grazing case is one offset; a wall whose thickness varies over the '
          'body is not attempted; the boolean ran with its own retry policy, so its cost includes whatever retries it chose; '
          'the balance reference is a Monte Carlo overlap, not the engine\'s intersect (which refuses this pair at L4).')


if __name__ == '__main__':
    main()
