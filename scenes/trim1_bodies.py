"""trim1 proof bodies. THE MISSED LOOP FIRST, the working case second.

Run: python3 scenes/trim1_bodies.py

T0 is the finding the trim exists to avoid: a loop that is missing, gapped or off the patch must produce a REFUSAL, because a
missing trim is a hole in a shell that passes every closure check we have.
T1 is the working case: the plane patch trimmed by the cylinder loop, its boundary checked against the analytic curve, not
against ssi1's own curve.
Two clocks, separate and never added: build (the trimmed patch constructed) and validation (the boundary checked).
"""
import os, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'core'))
import freeform1 as ff
import ssi1
import trim1

OUT = []
CH = {'ran': 0, 'failed': []}


def say(s=''):
    print(s); OUT.append(s)


def chk(name, ok, detail=''):
    CH['ran'] += 1
    say(('  ok   ' if ok else '  FAIL ') + name + ('  ' + detail if detail else ''))
    if not ok:
        CH['failed'].append(name)


def plane(c, half=60.0, tilt=(0.0, 0.0)):
    g = np.linspace(-half, half, 4)
    P = np.array([[(x, y, c + tilt[0] * x + tilt[1] * y) for y in g] for x in g])
    return ff.NurbsSurface(P, name='plane')


def cylinder(r=30.0, half_z=40.0):
    w = np.sqrt(2) / 2
    circ = np.array([[r, 0], [r, r], [0, r], [-r, r], [-r, 0], [-r, -r], [0, -r], [r, -r], [r, 0]], float)
    P = np.zeros((9, 2, 3)); P[:, 0, :2] = circ; P[:, 1, :2] = circ; P[:, 0, 2] = -half_z; P[:, 1, 2] = half_z
    W = np.tile(np.array([1, w, 1, w, 1, w, 1, w, 1.0])[:, None], (1, 2))
    return ff.NurbsSurface(P, W, np.array([0, 0, 0, .25, .25, .5, .5, .75, .75, 1, 1, 1.]), np.array([0, 0, 1, 1.]), 2, 1, 'cyl')


def height_patch(h, half=50.0, n=41, name='h'):
    g = np.linspace(-half, half, n)
    Q = np.array([[(x, y, h(x, y)) for y in g] for x in g])
    return ff.interpolate_grid(Q, name=name, uniform=True)


def refusal_of(fn):
    try:
        fn()
    except trim1.TrimRefusal as e:
        return e
    return None


def main():
    say('== T0. THE MISSED LOOP FIRST: what the trim does when the loop is not there, is gapped, or leaves the patch')
    k = 0.02
    para = height_patch(lambda x, y: -k * (x * x + y * y) / 2)
    Rb = ssi1.intersect(para, plane(-0.0005), n=48, tol=0.01)
    say('  the intersector on the 0.22 mm loop: status %s, %s' % (Rb['status'], sorted({r_['kind'] for r_ in Rb['refusals']})))
    e0 = refusal_of(lambda: trim1.trim(plane(-0.0005), Rb, which=2))
    chk('a MISSED loop refuses the trim instead of producing an untrimmed patch', e0 is not None and e0.kind == 'no-loop',
        '%s' % (e0.kind if e0 else 'NOT REFUSED'))
    chk('the trim refusal carries the intersector\'s own reasons', e0 is not None and bool(e0.detail.get('refusals')),
        str([r_['kind'] for r_ in (e0.detail.get('refusals') if e0 else [])]))

    CYL = cylinder(); PL = plane(5.0, tilt=(0.35, 0.0))
    t0 = time.time(); R = ssi1.intersect(CYL, PL, n=16, tol=0.05, levels=(1, 2)); t_int = time.time() - t0
    uv = trim1.loop_uv(R, which=2)
    say('  working loop on the plane patch: %d uv points, uv range %s..%s, intersector %.1f s' %
        (len(uv), np.round(uv.min(0), 3).tolist(), np.round(uv.max(0), 3).tolist(), t_int))
    gapped = uv[:int(0.8 * len(uv))]
    e1 = refusal_of(lambda: trim1.trim_by_uv(PL, gapped, which=2))
    chk('a GAPPED loop (20 per cent of the points removed, ends not joined) refuses the trim', e1 is not None and e1.kind == 'open-loop',
        '%s' % (e1.kind if e1 else 'NOT REFUSED'))
    e2 = refusal_of(lambda: trim1.trim_by_uv(PL, np.vstack([uv * 1.4, (uv * 1.4)[:1]]), which=2))
    chk('a loop that leaves the parameter domain refuses the trim', e2 is not None and e2.kind == 'outside-domain',
        '%s' % (e2.kind if e2 else 'NOT REFUSED'))
    crossed = np.vstack([uv, uv[:1], np.roll(uv, len(uv) // 3, axis=0), np.roll(uv, len(uv) // 3, axis=0)[:1], uv[:1]])
    e3 = refusal_of(lambda: trim1.trim_by_uv(PL, crossed, which=2))
    chk('a loop that crosses itself refuses the trim', e3 is not None and e3.kind in ('self-intersecting', 'zero-area'),
        '%s' % (e3.kind if e3 else 'NOT REFUSED'))
    say('  T0 cost: 4 refusal paths, build 0.0 s each, the intersector call above is %.1f s and is not part of a trim' % t_int)

    say('== T1. THE WORKING CASE: the plane patch trimmed by the cylinder loop')
    tb = time.time(); TP = trim1.trim(PL, R, which=2); build = time.time() - tb
    tv = time.time()
    B = TP.boundary_xyz()
    r = np.hypot(B[:, 0], B[:, 1])
    dev_cyl = float(np.abs(r - 30.0).max())
    dev_pl = float(np.abs(B[:, 2] - (0.35 * B[:, 0] + 5.0)).max())
    L = TP.boundary_length()
    phi = np.linspace(0, 2 * np.pi, 200001)
    Lan = float(np.trapezoid(np.sqrt((30 * np.sin(phi)) ** 2 + (30 * np.cos(phi)) ** 2 + (0.35 * 30 * np.sin(phi)) ** 2), phi))
    area = TP.area_xyz(m=30)
    validate = time.time() - tv
    say('  boundary: %d points, length %.4f mm (analytic %.4f), max |r-30| %.1e mm, max plane residual %.1e mm' % (len(B), L, Lan, dev_cyl, dev_pl))
    say('  trimmed region: uv area %.6f, sampled 3D area %.2f mm^2, perimeter in uv %.4f' % (TP.stats['area_uv'], area, TP.stats['perimeter_uv']))
    chk('the trimmed boundary lies ON the analytic cylinder to 1e-6 mm', dev_cyl < 1e-6, '%.1e' % dev_cyl)
    chk('the trimmed boundary lies on the analytic plane to 1e-6 mm', dev_pl < 1e-6, '%.1e' % dev_pl)
    chk('the trimmed boundary length is within 0.5 per cent of the analytic curve', abs(L - Lan) / Lan < 5e-3, 'rel %.2e' % (abs(L - Lan) / Lan))
    chk('the trimmed region is non-empty and the loop is a real boundary (uv area > 0)', TP.stats['area_uv'] > 0)
    chk('every boundary point is inside the patch parameter domain', bool(np.all(TP.uv >= -1e-9) and np.all(TP.uv <= 1 + 1e-9)))
    say('  TWO CLOCKS, separate: build %.3f s (loop -> validated trimmed patch); validation %.2f s (boundary vs analytic, length, area)' % (build, validate))
    say('  CAVEAT: this trim is only as good as the loop it was given. It is sampled then refined, not marched, and it cannot see a loop the intersector missed. That case is T0 above and it refuses.')
    say('CHECKS EXECUTED: %d   FAILED: %d %s' % (CH['ran'], len(CH['failed']), CH['failed']))
    out = os.path.join(HERE, '..', 'out'); os.makedirs(out, exist_ok=True)
    open(os.path.join(out, 'trim1_run.txt'), 'w').write('\n'.join(OUT))
    return 1 if CH['failed'] else 0


if __name__ == '__main__':
    sys.exit(main())
