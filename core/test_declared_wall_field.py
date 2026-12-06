"""Pinned: THE DECLARED WALL IS CHECKED AGAINST THE FIELD IT WAS DECLARED IN, through the chain that gives the wall verdict.

The chain had two instruments (the ray and the vertex pairing) and a disagreement refusal between them, and both measure the BUILT
surface - so on a body built from a field that is not a distance they agree with each other and disagree with nothing. core/wallroute1.py
reads the field's own gradient; this pin drives it THROUGH scripts/declared_wall_check.py, because a detector that sits next to the
verdict path and is not called from it is a detector nobody's verdict uses.

WHAT THIS PIN ASSERTS, in the order the failure would matter:

  1. THE WIRING IS LOAD-BEARING, shown on the same body twice: a 12 mm slab whose declared wall is an offset of the chair's cove field
     (3.2x a distance at the bottom face) is REFUSED by the chain, and the SAME call without the field gives a PASS. So the verdict
     changes because the step exists, not because the body changed.
  2. THE REFUSAL FIRES BEFORE THE MEASUREMENT: `declared_vs_measured` reads NOT RUN and no p5 is produced, so the refused number never
     reaches the check that used to be the last word.
  3. A TRUE DISTANCE FIELD STILL PASSES, through the whole chain, with the ray reading the declared 12.00 mm - the wiring does not
     refuse sound bodies.
  4. NO FIELD IS NOT A PASS: the chain says the step did not run, in the dict and on the line, so the gap is visible in the verdict
     rather than in someone's memory.
  5. A FIELD WITH NO POINT TO EVALUATE IS REFUSED, because silence there would read as agreement.
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT, os.path.join(ROOT, 'scripts')]
import declared_wall_check as D

ok = True


def chk(name, cond, extra=''):
    global ok
    ok = ok and bool(cond)
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, ('  [%s]' % extra) if extra else ''))


T = 0.012          # a 12 mm slab, the wall declared in the chair's terms


def slab(t, Wx=0.040, Wy=0.040, n=5):
    """A closed box of thickness t. The top and bottom faces measure the wall by ray; the four sides are beyond `reach` and drop out."""
    def grid(z, dx, dy):
        xs = np.linspace(-Wx / 2 + dx, Wx / 2 + dx, n + 1); ys = np.linspace(-Wy / 2 + dy, Wy / 2 + dy, n + 1)
        return np.array([[x, y, z] for x in xs for y in ys])
    top, bot = grid(t, 0, 0), grid(0.0, 0, 0)
    V = np.vstack([top, bot]); F = []
    for base, flip in ((0, False), (len(top), True)):
        for i in range(n):
            for j in range(n):
                a = base + i * (n + 1) + j; b = a + 1; c = a + (n + 1); dd = c + 1
                F.extend([[a, b, c], [b, dd, c]] if flip else [[a, c, b], [b, c, dd]])
    return V, np.array(F)


def slab_sdf(P, t=T):
    """The box's EXACT distance field: |grad f| = 1 off the medial surface, so the declared offset is a distance."""
    P = np.atleast_2d(np.asarray(P, float))
    q = np.abs(P) - np.array([0.020, 0.020, t / 2.0])
    return np.linalg.norm(np.maximum(q, 0.0), axis=1) + np.minimum(q.max(1), 0.0)


def cove_sdf(P, t=T, gain=3.2):
    """THE F33 SHAPE, on this body: the same slab, scaled by a factor that ramps from 1 at the top face to `gain` at the bottom one.
    A level set of a field scaled by `gain` sits offset/gain from f = 0, so a wall declared 12 mm is 3.75 mm of geometry at the
    bottom face - the chair's coves, where 12 mm measured 2.6 to 4.6 mm."""
    P = np.atleast_2d(np.asarray(P, float))
    z = np.clip(P[:, 2] / (t / 2.0), -1.0, 1.0)
    s = 1.0 + (gain - 1.0) * 0.5 * (1.0 - z)
    return s * slab_sdf(P, t)


BOTTOM = [[0.0, 0.0, -T / 2.0]]      # the point on the bottom face where the field is 3.2x a distance
V, F = slab(T)

# 1. THE WIRING IS LOAD-BEARING. Same body, same declared wall, the field supplied or not.
o_wired = D.check('pin cove field', V, F, T, 0.0005, 0.0045, field=cove_sdf, field_points=BOTTOM)
chk('THE CHAIN REFUSES the declared wall on the cove field',
    o_wired['declared_vs_measured'].startswith('REFUSED'), o_wired['declared_vs_measured'][:120])
o_bare = D.check('pin cove field, no field supplied', V, F, T, 0.0005, 0.0045)
chk('...and the SAME body and declared wall PASS without the field, so the wiring is what changes the verdict',
    o_bare['declared_vs_measured'] == 'PASS', o_bare['declared_vs_measured'][:80])

# 2. THE REFUSAL COMES BEFORE THE MEASUREMENT. The wall number never reaches declared_vs_measured, which is the whole point of a step
# zero: a refused number must not be measured and then argued about.
chk('...the field route is what refused', o_wired['field_route'].startswith('REFUSED'), o_wired['field_route'][:100])
chk('...declared_vs_measured NEVER RAN, so no wall number was produced',
    o_wired['declared_vs_measured'].startswith('REFUSED') and o_wired['feature_cells'].startswith('NOT RUN'),
    o_wired['feature_cells'][:90])
chk('...and no p5 reached the dict, so a later reader cannot quote one', 'p5_mm' not in o_wired)
chk('...the refusal carries both routes and the gradient, so it is evidence rather than a shrug',
    'route A' in o_wired['field_route'] and 'route B' in o_wired['field_route'] and '|grad f|' in o_wired['field_route'],
    o_wired['field_route'][:160])

# 3. A TRUE DISTANCE FIELD PASSES THE WHOLE CHAIN, and the ray reads the declared wall. Without this arm the wiring could be refusing
# every body with a field attached and this pin would still be green.
o_ok = D.check('pin slab, distance field', V, F, T, 0.0005, 0.0045, field=slab_sdf, field_points=BOTTOM)
chk('A TRUE DISTANCE FIELD PASSES the field route', o_ok['field_route'].startswith('PASS'), o_ok['field_route'][:110])
chk('...and the chain gives the ordinary verdict on the ray', o_ok['declared_vs_measured'] == 'PASS'
    and abs(o_ok['ray_p5_mm'] - 12.0) < 1e-6, 'ray p5 %.4f mm, %s' % (o_ok['ray_p5_mm'], o_ok['declared_vs_measured']))

# 4. NO FIELD IS NOT A PASS. The gap is printed and returned, so a verdict that never checked the field says so.
chk('NO FIELD SUPPLIED is recorded as NOT RUN, not as a pass', o_bare['field_route'].startswith('NOT RUN'), o_bare['field_route'][:90])

# 5. A FIELD WITH NOWHERE TO EVALUATE IT IS REFUSED.
o_nopts = D.check('pin field without points', V, F, T, 0.0005, 0.0045, field=slab_sdf)
chk('A FIELD WITH NO POINTS IS REFUSED rather than read as agreement', o_nopts['declared_vs_measured'].startswith('REFUSED'),
    o_nopts['field_route'][:100])

# 6. MANY POINTS: every sampled point must agree, the counts travel with the verdict, and one bad point among good ones refuses.
def half_cove(P):
    """A true distance field except on the bottom face, where it is the cove (3.2x a distance): ONE bad region among good points."""
    P = np.atleast_2d(np.asarray(P, float))
    return np.where(P[:, 2] < -T / 4.0, cove_sdf(P), slab_sdf(P))


TOPS = [[x, 0.0, T / 2.0] for x in np.linspace(-0.015, 0.015, 200)]      # 200 points on the top face, where half_cove is a distance
o_many = D.check('pin many good points', V, F, T, 0.0005, 0.0045, field=half_cove, field_points=TOPS)
chk('200 GOOD POINTS PASS and the line says 64 were sampled from 200', o_many['field_route'].startswith('PASS')
    and 'sampled from 200' in o_many['field_route'] and '64 point(s)' in o_many['field_route'], o_many['field_route'][:150])
o_first = D.check('pin many, bad first', V, F, T, 0.0005, 0.0045, field=half_cove, field_points=BOTTOM + TOPS)
chk('...a bad point FIRST in 201 is refused, naming the sample size', o_first['field_route'].startswith('REFUSED')
    and 'sampled from 201' in o_first['field_route'], o_first['field_route'][:140])
o_last = D.check('pin many, bad last', V, F, T, 0.0005, 0.0045, field=half_cove, field_points=TOPS + BOTTOM)
chk('...a bad point LAST in 201 is refused (the even sample keeps both ends)', o_last['field_route'].startswith('REFUSED')
    and 'sampled from 201' in o_last['field_route'], o_last['field_route'][:140])

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
