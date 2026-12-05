# LOG_kinem: capability 6, kinematic assembly + continuous collision detection (own lane log)

## 2026-12-05 9:40 AM  first build: core/kinem1.py, core/test_kinem1.py, scripts/kinem_chair.py

CLAIM: see the docstring of core/kinem1.py. Kinematic tree (fixed/revolute/continuous/prismatic, joint-local frames, dof by count,
limits raise or clamp loudly, loops refused, coupling), a driver, and CCD by conservative advancement with a rigorous per-pair
speed bound (joint-chain reach including downstream travel). Output per pair: first time of contact, or a certificate that the
gap is >= tol at EVERY t, not at sampled poses.

REFERENCE: sampled poses + bool1.inside parity on surface samples; shares no code with kinem1's distance. Validated against three
closed forms first (prismatic stroke 0.4, hinge asin(c/R)-atan(w/L), tunnelling plate 0.529) and it MISSES the tunnelling plate at
10 poses, which is the known failure of sampling.

RESULT: core/test_kinem1.py 44/44, ~19 s, one core. CCD times vs closed form: 0.399960/0.4, 0.377186/0.377266, 0.528990/0.529; chair
over-travel 0.76633/0.76667. Certificate sharpness: gap 2 x tol clear, 0.5 x tol hit.

NOT COVERED
- The chair in the test is a PROXY at chair dimensions (hub, 5 arms, sleeve, column, seat slab, 5 fork+wheel casters), not the chair
  lane's parts. The claim has NOT yet been shown on the real chair; scripts/kinem_chair.py runs the same checks on real parts
  (needs per-part npz in the rest pose and joint origins/axes from the chair lane).
- Straight-line joint-space motion per segment only. Rigid bodies. No self-collision inside a body. Contact = distance <= tol (+0.1%).
- Speed is bound-limited: a loose bound (long reach, tiny tol) costs iterations, never correctness; a run that cannot finish raises.
- Cost: brute-force broadphase per pair (box-gap cull). Fine for bodies of thousands of triangles, not tens of thousands per pair: untested at the chair's 68k-triangle scale.
- Not pinned: core/test_kinem1.py is NOT in scripts/pins.txt (gate is contended). Proposed line, 19 s: core/test_kinem1.py

## 2026-12-05 10:02 AM  broadphase, real chair first results (core/kinem1.py, scripts/kinem_chair_real.py)

BROADPHASE MEASURED. Brute force box-gap culling, one distance call, two spheres: 930 tris 0.05 s, 4900 tris 1.3 s, 19740 tris 19.9 s,
67600 tris did not finish in 100 s (quadratic; peak 304 MB at 20k). Replaced for large pairs by a rigid-invariant SPHERE TREE (built once per
body in its rest frame, posed by moving centres): 930 / 4900 / 19740 / 67600 tris -> 0.05 / 0.21 / 0.79 / 1.78 s per distance, build 1.0 s at
68k, peak 149 MB. Far pairs use a relative-slack lower bound (rel 0.25: returns best/1.25, sound for the advancement step; exact below 8 x tol).
Seat vs hub went 4.5 s -> 0.00 s that way. Tiny pairs (< 60000 tri pairs) keep brute force. Tree == brute force to 0.0 on 40 random poses.

SPEED BOUND WAS UNSOUND IN ONE CASE, FIXED. reach() used the REST distance of a downstream body's vertices to a joint origin; a hinge between them can
swing the point outward. Now bounded by the triangle inequality along the joint chain, per body (reach_body); pinned by G3 (swung point, true 2.107,
bound 2.109). Per-body reach also tightened the bound (only the points of the downstream body of a joint move because of it).

REAL CHAIR (22 parts, 12 joints, chair lane spec.json; /tmp/data/desk_chair), tol 0.1 mm (below the two 0.5 mm rest clearances):
 - REST GAPS measured: column_inner/mech 0.500 mm, arm_i/fork_i 0.584 mm (all 5), fork_i/wheel_i 0.988 mm (all 5), sleeve/column_inner 1.000 mm.
   No other cross-link pair is within 5 mm. No rest contact.
 - COLUMN TRAVEL 0 -> 0.1 m: CLEAR, certified gap >= 0.1 mm over the whole stroke, all 204 cross-link pairs, 57 s.
 - SEAT SWIVEL, CASTER SWIVEL, CASTER ROLL: NOT RUN TO COMPLETION. The cost is one pair: mech/column_inner, a 0.5 mm gap that rotation about
   the shared axis never changes. Conservative advancement cannot see that: its step is (gap - tol) / (omega x reach) = 0.4 mm / 0.256 = 1.6e-3 of the
   quarter-turn, so ~640 distance calls per quarter-turn (~14 s). Every other seat-swivel pair certified in 0.1-0.9 s each. This is a cost, not a
   finding about the chair; no contact seen on any pair that finished. The sound fix is a pair-local closing-speed bound (normal component at the
   nearest points, not the full reach); not built.
