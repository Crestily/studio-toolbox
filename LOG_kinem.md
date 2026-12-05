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
