"""Pinned: the re-weld ladder's ACCEPT and REFUSE paths, observed rather than assumed.

The ladder decides a re-weld candidate with two conditions - zero defects AND |dV|/V within OUTPUT_TOL_VOL of the defective
result - and on every real body measured so far it never got to decide anything: all four candidates (weld multipliers 3, 10,
30, 100 on hub+arm) were refused for open edges first. A gate that has only ever been seen saying no has not been shown to say
yes correctly, so this pin drives the REAL ladder in bool1._bool2 with controlled candidates at its boundary:

  1. A candidate with ZERO defects whose volume is inside the tolerance is ACCEPTED (LAST['reweld_mult'] names it).
  2. A candidate with ZERO defects whose volume is outside the tolerance is REFUSED, and the ladder moves on to the next
     multiplier. This is the case that has never occurred naturally: clean topology, wrong volume.

The stub is at the operand boundary (_bool_once), not at the decision: the conditions under test are the ones in _bool2, and
this file re-implements neither of them. Volume and edge counts are printed for every candidate, so the observation carries
its own numbers instead of an inference.
"""
import sys, numpy as np
sys.path[:0] = ['core']
import bool1

ok = True
def chk(name, cond, note=''):
    global ok; ok &= bool(cond); print(('PASS ' if cond else 'FAIL ') + name, note)

box = bool1.box((0.0, 0.0, 0.0), (1.0, 1.0, 1.0))          # closed unit cube
Vb, Fb = box
openF = Fb[:-2]                                            # drop two triangles = one open face
first = (Vb, openF)
v_first = bool1.volume(first)
c0 = bool1.check(first)
print('defective result: boundary %d nonmanifold %d flipped %d  divergence volume %.9e'
      % (c0['boundary_edges'], c0['nonmanifold_edges'], c0['flipped_edges'], v_first))
chk('the defective result really has defects (the ladder only runs when it does)', bool1._defects(first) > 0, bool1._defects(first))

def closed_at(rel):
    """A CLOSED cube whose volume is v_first * (1 + rel): zero defects, volume off by exactly `rel`."""
    s = (abs(v_first) * (1.0 + rel)) ** (1.0 / 3.0)
    return bool1.box((0.0, 0.0, 0.0), (s, s, s))

CALLS = []
def stub(A, B, op, tol=None, wmult=1.0, _nudged=False):
    """Stand in for the boolean at the operand boundary. wmult 1.0 is the un-nudged/nudged attempt (always defective);
    the ladder multipliers return controlled candidates."""
    if wmult == 1.0:
        CALLS.append((1.0, bool1._defects(first), v_first))
        return first
    r = closed_at(2.0 * bool1.OUTPUT_TOL_VOL if wmult == 3 else 5e-7)
    c = bool1.check(r); v = bool1.volume(r)
    CALLS.append((wmult, bool1._defects(r), v))
    print('  candidate wmult %3d: boundary %d nonmanifold %d flipped %d  volume %.9e  |dV|/V %.3e'
          % (wmult, c['boundary_edges'], c['nonmanifold_edges'], c['flipped_edges'], v, abs(v - v_first) / abs(v_first)))
    return r

real = bool1._bool_once
bool1._bool_once = stub
try:
    got = bool1._bool2(box, box, 'union', retries=1)
finally:
    bool1._bool_once = real

# 1. the volume-off candidate was REFUSED even though its topology is clean
chk('a CLEAN candidate with |dV|/V over OUTPUT_TOL_VOL is refused (clean topology, wrong volume)',
    any(w == 3.0 for w, d, v in CALLS) and bool1.LAST.get('reweld_mult') != 3,
    'reweld_mult = %r' % (bool1.LAST.get('reweld_mult'),))
# 2. the clean, in-tolerance candidate was ACCEPTED, and the ladder names which one
chk('a CLEAN candidate with |dV|/V inside OUTPUT_TOL_VOL is ACCEPTED, and LAST names the multiplier',
    bool1.LAST.get('reweld_mult') == 10 and bool1.LAST.get('defects') == 0,
    'reweld_mult = %r defects = %r' % (bool1.LAST.get('reweld_mult'), bool1.LAST.get('defects')))
chk('the accepted body is the one returned, and it is closed',
    len(got[1]) > 0 and bool1._defects(got) == 0, bool1._defects(got))
# 3. the ladder stopped at the first acceptance rather than trying every multiplier
chk('the ladder stops at the accepted multiplier (no 30, no 100 after it)',
    not any(w in (30.0, 100.0) for w, d, v in CALLS), [w for w, d, v in CALLS])
print('ASSERTIONS DONE; ALL OK' if ok else 'FAILED')
sys.exit(0 if ok else 1)
