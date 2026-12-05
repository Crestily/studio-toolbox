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

## 2026-12-05 10:12 AM  pair-local bound: the PROFILE CERTIFICATE (seat swivel certified on the real chair)

BLIND SPOT NAMED. Conservative advancement cannot conclude "this gap never closes": a 0.5 mm gap kept constant by rotation about a shared axis costs
(gap - tol) / (omega x reach) per step, 1434 steps for a QUARTER turn on a rod-and-plate pair (test H1 control). Not a cost problem, a missing
conclusion.

THE BOUND (soundness first). When the relative motion on a segment is ONE rotation about ONE fixed axis, a point at (rho, z) stays at (rho, z) however far it turns,
and its distance to a point (rho', z') is sqrt(dz^2 + rho^2 + rho'^2 - 2 rho rho' cos(dphi)) >= sqrt(dz^2 + (rho - rho')^2). So the distance between the two bodies in the
(rho, z) half-plane bounds their distance at EVERY angle, in one shot. It is a lower bound by construction: per-triangle (rho, z) boxes never smaller than the triangle
(rho_min is the distance from the axis to the projected triangle, 0 if it covers the axis), box gaps are lower bounds of point gaps, and the minimum over box pairs
is a lower bound of the minimum. It can only DECLINE (return None, or a bound below tol) and then advancement runs exactly as before; it never takes a step.
A translation along one axis has the same form in the perpendicular plane (weak on curved concentric surfaces: boxes; column rod in sleeve stays on advancement).
Containment is checked first, since surfaces that never touch cannot change containment along the segment.

TESTS, both kinds required. H1: rod/plate 0.5 mm axial, 1 mm radial, FULL revolution: 0 iterations, certificate 0.000500 (true gap 0.5 mm); WITHOUT it a quarter turn takes 1434.
H2 (the same first contact with and without the bound): hinge into a wall 0.377186 / 0.377186 (closed form 0.377266), swing into a post 0.475168 / 0.475168 with no certificate issued.
H3 (soundness): 34 random rotating box pairs, sampled-angle minimum distance >= the bound in all 34. H4: slab past a wall, 5 mm lateral, 5 m stroke, certified in 0 steps = 0.005.

REAL CHAIR, tol 0.1 mm: SEAT SWIVEL 360 deg at column 0 and at column 0.1: CLEAR, certified, all 204 cross-link pairs (every seat_assy-vs-base pair certifies in 0 iterations).
STILL OPEN: caster swivel and caster roll (x5) not yet run on the real chair; column travel was CLEAR before this change and must be re-run after it (same 0.1 mm, same 204).
Holds on proxies, on the real chair's column travel (pre-change) and seat swivel. NOT yet certified: caster swivel, caster roll, and column travel after the change. No workaround was used.

## 2026-12-05 10:26 AM  all three motion families certified on the real chair (rebuilt after a sandbox reset from patches 0001-0003)

The distance between two rigid bodies depends only on their relative transform, so a pair with no relative motion on a segment has a constant distance on that segment and skipping it is exact, not an approximation.
(That is the rule behind the ccd_path skip: static pairs are checked on the first segment and skipped on later ones.)

RE-RUN AFTER THE SKIP CHANGE, real chair (22 parts, 12 joints, 204 cross-link pairs, tol 0.1 mm, one motion per call, rest-gap pass skipped here, measured earlier):
  column travel 0 -> 0.1 m    CLEAR, certified >= 0.1 mm, 204 pairs, 55.9 s  (same verdict and pair count as before the change)
  caster 0..4 swivel 360      CLEAR, certified >= 0.1 mm each (52.4 to 53.9 s)
  caster 0..4 roll 360        CLEAR, certified >= 0.1 mm each (43.0 to 44.4 s)
  seat swivel 360 at column 0 and 0.1: CLEAR (previous entry, after the profile certificate).
Gate pin core/test_kinem1.py: 54/54, 59.5 s wall on one core this run (60.8 s earlier); the pins.txt cost was re-measured and set to 60 s, not adjusted.

NOT COVERED: motions are certified one at a time, not combined; only the 204 cross-link pairs (parts of one link overlap by design); tolerance 0.1 mm, so
"CLEAR" means no approach under 0.1 mm, and the 0.5 mm rest clearances are deliberate; downward column travel is not modelled (the column only extends);
the wheel is its own closed body on its own axle, as the chair lane specified. The certificate says nothing about the parts' own mesh quality.
Holds on proxies, and on the real chair's column travel (re-run after the change), seat swivel, and caster swivel and roll on all five casters. No workaround used.

## 2026-12-05 11:15 AM  combined motion certified; push precedent; pin1 diagnosis; kinem1 phase split (patch for pins.py prepared, NOT applied)

COMBINED MOTION, real chair (22 parts, 12 joints, 204 cross-link pairs, tol 0.1 mm), joints move at the SAME time on every straight segment:
  seat swivel 360 + caster k roll 360 at column 0.1, k = 0..4, 8 segments of 45 deg each: all five CLEAR, certified >= 0.1 mm (47.9 to 49.7 s each).
  EVERYTHING at once: column 0 -> 0.1 m, seat swivel, 5 caster swivels and 5 rolls, all 360 deg, 8 segments: CLEAR, certified >= 0.1 mm, 36.0 s.
  NEGATIVE CONTROL on the same combined path with tol 0.6 mm (above the 0.5 mm rest clearances): CONTACT at t = 0 on exactly arm0..arm4/fork0..fork4 (0.584 mm) and column_inner/mech (0.500 mm), nothing else. So the combined run can see a contact; the CLEAR is not a blind run.
  How the bound handles it: a segment where two or more joints move at once is NOT a single rotation or translation, so the profile certificate declines (it never over-steps) and conservative advancement runs on the full reach bound. That is slower per pair, and it is the reason the combined cases cost about as much as one single motion.
  Not covered: the straight-line segments of a combined path (8 per revolution) are the driver; a path that is not straight in joint space between two segments is not certified between them. Joint velocities and timing do not matter (distance depends on pose only). Downward column travel: NAMED GAP. The column only extends; downward travel is not modelled in the chair spec and the range was not widened. It is not dropped, it is not tested.

PUSH PRECEDENT (authorized by Main as the rule working, not a deviation). Capability 6 went to main as 9bcc906 by hand-rebase and fast-forward push (no force). Gates ran green at c2d447e. Origin then moved by one commit, 65d36cf, which touched only scripts/deskchair_back_rim_scan.py and scripts/deskchair_edge_control.py. The rule: a push by another lane invalidates a gate stamp only if it touches core/, scripts/pins.*, a test or a gate script. Neither path is in any of those, so the stamp covered the rebased tree. The same rule is now in scripts/stamp_scope.sh (97effe9) and applied by commit.sh, with scripts/test_stamp_scope.sh showing both outcomes. 97effe9 itself went in by hand under Main's one-time STUDIO_ALLOW_OVERSIZE approval, WITHOUT a complete gate: any change to a gate script puts all 59 pins in scope and the unit holding my 60 s file refused at the window guard.

PIN1 DIAGNOSIS (general point). Re-cutting a unit count cannot fix a floor. The packer puts the two heaviest items together; the heaviest single pins were core/test_slab1_seam.py (79 s, phased already) and core/test_kinem1.py (60 s, mine, unphased). The only lever is the heaviest item. Look at the distribution before reshuffling units.

KINEM1 PHASE SPLIT (core/test_kinem1.py, committed locally, passes by itself): STUDIO_KINEM_PHASE=a|b, unset = all. Phase a = sections A-E, G, H (37 checks, 34.2 s wall). Phase b = section F, the chair joints (17 checks, 25.6 s). The union PROVEN, not assumed: the single run gives 54/54; sorted check names of phase a plus phase b equal the single run's 54 names exactly (comm showed 0 differences, 0 names in both phases); no FAIL in any of the three runs.
PATCH FOR scripts/pins.py (the pins lane's file; to land with the next gate-script change, one override, both at once):
  in PHASED add:    'core/test_kinem1.py': ('STUDIO_KINEM_PHASE', ('a', 'b')),
  scripts/pins.txt, restated cost line for core/test_kinem1.py:  # whole file 60 s measured (re-measured 59.5 and 60.8 s); SCHEDULED AS TWO PHASE ITEMS (::a 34 s, ::b 26 s). Sum 60 s: setup is paid twice but is small here.
Not applied, not run through the gate with it: the PHASED entry has not been exercised in pins.py. First --gates after it lands must show kinem1::a and ::b as two items.

## 2026-12-05 11:35 AM  kinem1 split applied: three phases, F8 combined control in the pin
The earlier two-phase patch is superseded. The combined-motion negative control now lives IN THE PIN, as phase c (F8): the proxy chair with height, seat rotation, all five swivels and all five rolls moving at once (2 half-turn segments). Clear at 1 mm over the 17 pairs within 100 mm at rest (the full 78 pairs cost about 3x more, so the clear check is on the near set and says so in its name), and the control at tol 12 mm must report contact at t = 0 on exactly the pairs closer than 12 mm at rest (base/column and the five fork/wheel pairs), found independently by mesh_distance, and on no others.
Phases measured alone: a 34 s (37 checks), b 26 s (17), c 50 s (2): the whole file is about 110 s, so it only fits a window phased. scripts/pins.py PHASED gets 'core/test_kinem1.py': ('STUDIO_KINEM_PHASE', ('a', 'b', 'c')); pins.txt carries the restated cost line.
UNION PROOF to copy when splitting a test: run the single file and each phase, take the sorted check names of each (strip the numbers that vary), then (1) comm of the single run against the union shows nothing missing, (2) uniq -d over the concatenated phases shows no name in two phases, (3) no FAIL in any run. Here: union 56 = the single run's 54 + the two new F8 checks, 0 missing, 0 duplicated, 0 FAIL. F0-F2 (chair setup checks) run in phase b only; phase c builds the chair but does not repeat them.

LOST EDIT, said plainly (11:32 AM): I overwrote my own uncommitted F8 edit in core/test_kinem1.py with a checkout from the wrong branch and had to rebuild it from a script. The rebuilt version passed all three phases and then the full 12-unit gate (tree f59e02f7, commit 1de9912); that rerun, not my memory of the first version, is the evidence. LANDED: origin/main 1de9912 (three-phase kinem1 pin, F8 combined control inside it). The cost line in pins.txt says the whole file is about 110 s and only fits phased. A superseded whole-file row (59.09 s, n=6) remains in each clone's local .git/pin_costs.json; it describes the file before F8 and must be deleted on any clone that measures, it is not in the repo.

12:42 SIGNED DISTANCE (defect found by the lamp run: mesh_distance read 0.0000 for a pose that was 3 mm interpenetrating)
DEFECT: mesh_distance clamped every crossing to exactly 0.0, so "touching" and "inside by 3 mm" were the same number. The clamp was in _mesh_distance itself (return 0.0 on a crossing), not in a caller or the type. A measurement that cannot express the failure it should catch.
RED RUN, before any change (box 1 core, 0.5 s; /tmp/red.py): 3 mm overlap -> 0.0; sweep of 20 steps from a 1.875 mm gap to 2.875 mm of overlap read +1.875 ... +0.125 mm and then 0.00000 for all twelve overlapping steps. GREEN after the fix: the same sweep reads -0.125 ... -2.875 mm, one sign flip between steps 7 and 8, d equal to the gap at every step to 1.3e-16 (pin I4), 3 mm overlap -> -3.000 mm (I1).
FIX (core/kinem1.py): mesh_signed_distance(M1, M2) -> (d, crossed); clear: d > 0 exact; penetrating (surfaces cross, or one body wholly inside the other): crossed True, d = -L with L a LOWER BOUND on the depth. Why it is a lower bound: L is the largest distance from a tested vertex lying inside the other mesh to the other surface, and a vertex must move at least that far to leave, so any separating translation is at least L; it is NOT the depth and must be printed "at least". Do not sharpen it into an equality. mesh_distance(on_cross='raise') is now the default and raises KinemPenetration naming the pair with the lower bound; on_cross='zero' returns the old 0.0 and a caller has to write that down. ccd_pair passes 'zero' on purpose (a crossing is contact there, the decision is d <= tol). Pins I1-I6 in phase a. KNOWN LIMIT: plain mesh_distance does not see one body wholly inside another (no surface crossing; it reads the positive surface gap); only mesh_signed_distance reports containment. tree_distance still reads 0.0 on a crossing (it is the lower-bound instrument CCD uses; not changed).
CALLERS in test_kinem1, which way a clamp error would have pushed each (luck where it was luck):
 - A3 control (sampled poses see no overlap): the check asks "overlap?", so a clamped 0 reads as overlap: safe direction, BY DESIGN. Now reads the crossed flag.
 - H3 (sampled minimum distance >= profile bound): a penetration gave 0 < bound and counted as a violation: safe direction, but LUCK, I never wrote it for that reason. Now on_cross='zero' with the reason in the comment.
 - F8 rest distances (which pairs are within 12 mm at rest): rest clearances are 0.5 mm and above, positive; a penetrating pair at rest would have listed as "near" with no depth: LUCK that no pair penetrated. Now raises if one does.
 - G1 (tree vs brute on random poses): on a crossing both read 0.0 and agree, so two clamps agreeing could hide a crossing fault: the one place a clamp could have helped a green. LUCK. Now on_cross='zero' written down; a crossing-specific comparison is NOT added, and G1 on crossing poses still only compares 0 with 0.
 - CCD itself: unaffected, d <= tol is contact. What was missing was the depth in the report; mesh_signed_distance now gives the "at least" depth for a hit.
NOT RUN YET (box hold): phase a as a whole (A3, G1 and H3 callers changed, I1-I6 ran alone 6/6) and the gate. Section I ran alone, 0.5 s. pins.txt cost line for phase a is not restated until the box opens.

12:44 TWO HOLES CLOSED in the signed-distance change (found by Main on reading, both real):
HOLE 1: mesh_distance read ONE BODY WHOLLY INSIDE ANOTHER as the comfortable positive surface gap (0.4 m for a 0.2 box centred in a unit box), because no surface crosses; on_cross='raise' never fired. A green from a total failure, worse than the clamp. Now containment raises (or reads 0.0 under on_cross='zero'), same refusal as a crossing, lower bound 400 mm.
HOLE 2: tree_distance read 0.0 on a crossing, the same defect one function over. Now tree_distance(on_cross='raise') is the default, raises KinemPenetration with the pair and an "AT LEAST" depth, and also refuses containment (it poses the meshes and tests one vertex each way, cheap and off the CCD path). The CCD hot loop (ccd_pair, both tree_distance calls) passes on_cross='zero' ON PURPOSE: a crossing is contact there, the decision is d <= tol, and containment is tested once at t = 0 by ccd_pair, not per step. scripts/kinem_chair_real.py's rest pass uses the default, so a chair pair that PENETRATES at rest now raises instead of reading 0.0 (before, it would have listed as a gap of 0).
RED (HEAD b4a4976, /tmp/red2.py): mesh_distance(contained) -> 0.39999999999999997, no raise; tree_distance(3 mm overlap) -> 0.0, no raise; tree_distance(contained) -> 0.3999..., no raise. GREEN: all three raise KinemPenetration. Pins I7 (tree 3 mm: raises, pair, "AT LEAST", 0.003 bound, 'zero' still 0.0 for CCD, 3 mm gap exactly 3 mm) and I8 (contained: both functions refuse, 400 mm, 'zero' 0.0) ran alone: pass.
G1, kept visible as asked: G1 still compares the tree to the brute reading as value against value, and on a crossing that value is 0.0 against 0.0. What it compares INSTEAD on crossings is new G1b: the tree reads exactly 0.0 on the poses mesh_signed_distance calls penetrating, and non-zero on all others. 12 of the 40 random poses cross, 0 disagreements. So G1b exercises the crossing branch and a disagreement of flags would fail it; but it still does not compare DEPTHS between the tree and the brute path, because the tree has no depth (it reads 0.0 by design in the CCD loop). Section G and I ran alone, 11/11, 6 s.
PHASE a is now 37 + G1b + I1-I8 = 46 checks (was 37). pins.txt line says 37 + 17 + 2: WRONG until corrected with the split; to be restated when the box opens and phases are remeasured. Not rerun: the whole of phase a (A3, H3 callers).

2:34 PM F8 SPLIT AND QUIET-BOX REMEASURE (the box named): 1 core (nproc 1), box idle but for this run (load 0.13 at start, 0.5-0.9 during the runs, which is the test itself). One session, same code (the signed-distance commits), a / b / c-before-split / c / d wall times: 51.8 s / 38.7 s / 72.6 s / 42.0 s / 30.7 s; checks 46 / 17 / 2 / 1 / 1. Earlier figures 34 / 26 / 50 s were from an earlier box: this one is about 1.45-1.5x slower on the same code (a and b gained 9 checks in section I, so a is not a clean comparison; b and c are: 26 -> 38.7 and 50 -> 72.6). So the 50 s was REAL for that box and WRONG as a registration without the box named; the toolbox lane's 98.8 s for ::c is about 1.36x this box's 72.6 s, consistent with a loaded box. ::c is now split: c = clear run (42.0 s), d = negative control (30.7 s). Neither is the unit bound, and the control still runs on every gate pass. Union proof (copy it): sorted check names of a, b, c, d = 65 unique names, FAIL 0, no name in two phases; the first single run's 54 names (/tmp/ph_all.txt) are all in it, and the 11 extra are exactly F8 x 2, G1b and I1-I8. The cost line in pins.txt now names the box and says the whole file is about 190 s on it.
