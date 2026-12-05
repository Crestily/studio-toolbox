# LOG_trim1: capability 3, trim first slice
Files: core/trim1.py, scenes/trim1_bodies.py. Run: python3 scenes/trim1_bodies.py, 2.5 s, 10 checks, 0 failed.

WHAT EXISTS: a TrimmedPatch is a NURBS patch plus ONE validated closed loop in its parameter space. A refusal is an EXCEPTION (trim1.TrimRefusal), not a status string in a dict, because a caller that ignores a returned status is the bug this file exists to prevent: it cannot build a trimmed patch without handling the refusal.
REFUSAL KINDS: no-loop (the intersector refused, or found no single closed loop), open-loop, outside-domain, self-intersecting (including a doubled segment, which no orientation sign test catches), zero-area.

THE MISSED LOOP IS TESTED FIRST, as ordered, and it refuses rather than producing an untrimmed patch:
  T0a the intersector on the 0.22 mm loop returns REFUSED (near-miss). trim() raises no-loop and CARRIES the intersector's own reasons. No untrimmed patch, no silently wrong solid.
  T0b the working loop with 20 per cent of its points removed and its ends not joined raises open-loop. A trim with a gap cannot become a shell with a hole.
  T0c the same loop scaled 1.4x about the origin raises outside-domain.
  T0d the same loop walked twice (a doubled segment) raises self-intersecting.
  Build cost of each refusal path: 0.0 s. The intersector call in T0a is 1.1 s and is NOT part of a trim.

THE WORKING CASE, T1: the plane patch trimmed by the cylinder loop (112 uv points, n=16, levels 1-2).
  boundary length 194.0988 mm against analytic 194.1420 (rel 2.2e-04); max |r - 30| 9.0e-13 mm; max plane residual 5.3e-15 mm.
  uv area 0.196175, sampled 3D area 2915.69 mm^2, uv perimeter 1.5704.
  The boundary is checked against the ANALYTIC curve, not against ssi1's own curve.
TWO CLOCKS, separate and never added: build 0.035 s (loop -> validated trimmed patch); validation 0.38 s (boundary vs analytic, length, area). The intersector's own 1.0 s is a third number and is neither of them.

CAVEAT, also printed by the scene: the trim is only as good as the loop it was given. It is sampled then refined, not marched, and it cannot see a loop the intersector missed. That case is T0a and it refuses.

NOT DONE: boolean on trimmed patches (union/subtract where one operand is a trimmed patch), split of a trimmed patch by a second loop, and the closure audit of a shell built from trimmed patches. The trim is the first half of capability 3 only.
