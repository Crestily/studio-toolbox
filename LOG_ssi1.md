# LOG_ssi1: capability 2, surface-surface intersection
Files: core/ssi1.py, scenes/ssi1_bodies.py (core/freeform1.py gained grid_fast and flip_b), core/test_ssi1.py (the pin). Run: python3 scenes/ssi1_bodies.py A|B|C [--crows i:j]|D|panel|all - one body at a time, because a three-level call on the two-hill patch costs about 58 s and the whole scene no longer fits in a commit window. State in out/ssi1_state.pkl, panel in out/ssi1_panel.png, per-mode text in out/ssi1_run_<mode>.txt.
METHOD: SAMPLED THEN REFINED, NOT MARCHED. All triangle pairs are intersected, endpoints merged and chained, every point Newton-refined to ~1e-13, densified to a chord tolerance. Nothing is seeded, so a second loop cannot be skipped the way a seeded marcher skips it. Price: anything smaller than a mesh cell is invisible, and the engine does not know.
LOOP COUNT KNOWN INDEPENDENTLY: scipy.ndimage.label region counting on a 1200x1200 analytic height grid (loops = regions above + regions below - 1), plus the analytic saddle height. Shares no code with ssi1.
LIMIT DEMONSTRATED: a 0.22 mm loop on a 2.5 mm cell is missed at n and 2n and verify says stable. Engine 0, truth 1.
NEAR-SADDLE BAND (measured, not a pass): count wrong at c-saddle +0.05 and +0.01 at n=48 (merged hills). The verify rerun flagged both unstable, +0.01 by length change (counts equal at 1/1), not by count. A silent wrong row exists somewhere closer to the saddle; the band was not swept finer.
PREDICTION that landed: wrong at n for c-saddle < 0.1, right at 2n down to ~0.03: +0.05 wrong at n, right at 2n.
NOT DONE: tangential contact classification, branch points/self-intersection beyond reporting 'junction', trimmed surfaces (capability 3), exact (not chord-tolerance) curves.

## Refusal pass
STATUS-FIRST: intersect() returns status OK or REFUSED and WITHHOLDS counts on refusal (counts_ignored_refusal keeps them for diagnosis only). Refusal kinds: near-miss (a non-crossing triangle pair that is the mutual nearest partner of both and closer than SAFETY x (deviation estimate 1 + 2)), junction, an open curve ending in the interior of both patches, coplanar pairs, a Newton refine failure, and three levels disagreeing on count OR on total length (5e-3 relative).
THE THRESHOLD IS AN ESTIMATE, NOT A PROOF: SAFETY = 2.0 multiplies the mesh's own deviation estimate. A loop smaller than that estimate can still be missed and still be reported OK. That is the remaining blind spot, and it is written on the panel, not only here.
THREE LEVELS: n, 2n, 3n, stopping at the base mesh if it already refuses (a refused call is cheap). Counts AND total length compared.
MEASURED (one row at a time):
  A cylinder x tilted plane: OK, 1 closed loop, length 194.1308 mm against analytic 194.1420; levels [48,96,144] lengths 194.1308 / 194.1385 / 194.1405; deviation estimate 7.45e-02 mm so threshold 1.49e-01 mm; 6 checks; 53.1 s for the three levels.
  B paraboloid delta 0.5 mm (loop radius 7.071 mm, about 2.8 cells): OK, radius 7.0711 against analytic 7.0711, 0 near-miss pairs, threshold 4.527e-02 mm. The cell-size rule (the first proposal) also flagged 0 here. The 0.22 mm row was NOT measured this round: the three-case run was killed at 60 s.
  C saddle sweep +0.05: REFUSED (levels-disagree-count AND levels-disagree-length), would have said 1, truth 2, 58.4 s, 0 near-miss pairs.
  C saddle sweep +0.01: REFUSED (levels-disagree-count), would have said 1, truth 2, 59.4 s, 0 near-miss pairs.
WHICH RULE FIRED MATTERS: on both saddle rows the refusal came from the levels disagreeing, NOT from the near-miss rule. The near-miss rule is proven separately by the pin: a plane 0.02 mm outside the cylinder is refused, the same plane 3 mm outside is answered with zero loops.
  B paraboloid delta 0.0005 mm, THE MOTIVATING CASE (loop radius 0.224 mm, far below the 2.55 mm cell): REFUSED by NEAR-MISS. 126 mutual-nearest non-crossing pairs, the closest 0.02213 mm against a threshold of 0.04527 mm (deviation estimates 0.0226 and 3.55e-14, x2), at (2.48, 1.77, -0.11). Counts withheld; ignoring the refusal the engine would have said 0 closed loops against a truth of 1. 1.1 s. The cell-size rule flags the same 126 pairs here.
  C saddle sweep c-saddle +6.615 (c = 10): OK, 2 closed loops, both on the plane, Newton residual 9.3e-13, 57.3 s. The refusal does not swallow the sweep.
NOT MEASURED YET: 12 of the 15 sweep rows (2.0, 0.3, 0.1, 0.02, 0.003, 0.001, -0.001, -0.003, -0.01, -0.05, -0.3, -2.0) and body D. The sweep guarantee "no row is answered wrongly" is not claimable until every row is in, so the scene says PENDING rather than PASS while rows are missing from the saved state. [SUPERSEDED 2026-12-05 05:22 by "THE SWEEP IS COMPLETE" below: all 15 rows and body D are in. This line stays as the record of what was open at the time.]
PINNED: core/test_ssi1.py, 1.3 s, 8 checks, 16 assertions. Coarse on purpose (n=16, levels 1-2): at n=16 the cylinder's deviation estimate is 0.72 mm, so its threshold is 1.44 mm. The SAFETY 0 control runs on EVERY run rather than behind a --prove flag, because the pin gate refused the first version for a check site that never executed, and it was right to.

## Is the near-miss rule a guard against missed intersections, or only against small loops?
THIS IS AN ARGUMENT, NOT A MEASUREMENT: wherever two surfaces pass through each other there are triangles from each surface that nearly touch without crossing at any resolution coarser than the crossing, so a missed loop must leave near-miss pairs behind whatever the reason it was missed, and the threshold scaling with the mesh's own deviation estimate is what lets it resolve smaller crossings as the mesh refines rather than being switched off.
FALSIFICATION ATTEMPT, scenes/ssi1_falsify.py, 7.7 s, three constructions each with its own reason it might beat the rule. A falsifier is a body whose truth is one loop where the engine says OK with zero near-miss pairs.
  F1 small loop in open space, no other feature within 20 mm (paraboloid vs plane, delta 0.02 mm, radius 1.41 mm against a 2.55 mm cell): REFUSED, near-miss, 26 pairs, threshold 4.527e-02 mm, 0.8 s.
  F2 crossing at 0.3 degrees, long thin loop: OK, 1 closed loop, 0 near-miss pairs, 3.2 s.
  F3 loop crossing the cylinder's parameter seam, where the engine does not densify seam pairs: OK, 1 closed loop, 0 near-miss pairs, 3.4 s.
RESULT: 0 of 3 falsified. The claim survives this attempt and nothing more than this attempt: three constructions are not a proof, and the settings are smaller than the scene's (n 32 and 48, two or three levels) because a coarser mesh misses more, which makes it a harder test of the rule rather than an easier one.
CONSEQUENCE: the caller-declares-smallest-feature contract is NOT built. The engine's resolution is a stated property of the mesh plus this rule, not an unstated caveat.

## THE SWEEP IS COMPLETE (2026-12-05 05:22): 15 of 15 rows, and body D
The 12 rows that were PENDING are now in out/ssi1_state.pkl. The scene saves after EVERY row now, not only at the end of the mode: a row costs about 36 s and the pass no longer fits in one commit window, so a cut run keeps the rows it finished instead of losing the whole pass.
  ANSWERED, correct count (10 rows): 6.615 (2 loops), 2.0 (2), 0.3 (2), 0.1 (2), -0.001 (1), -0.003 (1), -0.01 (1), -0.05 (1), -0.3 (1), -2.0 (1).
  REFUSED (5 rows): 0.05, 0.02, 0.01, 0.003, 0.001 - all on the positive side near the saddle, all "would have said 1" where the truth is 2, refused by levels-disagree-count or levels-disagree-length.
  NO ROW IS ANSWERED WRONGLY. That is the guarantee the sweep exists to support, and it is now measured over all 15 rows rather than 3.
BODY D, the ring crater at plane z = 8 (a loop inside a loop): status OK, 2 closed loops, 0 open, 0 junction, and the same counts at all three levels. Mean radii 22.34 and 37.66 mm against the analytic 22.342 and 37.658 - agreement 0.002 mm. Loop lengths 140.35 and 236.6 mm.
COST this pass, separate from any chair clock: A 53.11 s, C at c = 10 three levels 57.33 s, D 67.42 s wall.
WHAT BODY D DOES NOT PROVE: it was measured as an INTERSECTION result at ONE configuration. It has not been put through a boolean at multiple cutter placements, so it proves less than it looks - given the placement dependence measured in trimbool1's T4 (three of five cutter positions refuse on a fixed operand), a body that passes at one placement is not a body that passes.

## THE LOOP CERTIFICATE (check 1, 2026-12-05): s per loop, and the measured bar 0.1206
s = min over a loop's refined samples of |n_a x n_b|, the sin of the crossing angle. One cross product per sample, computed on the Newton-refined points the engine already has. Every branch now carries s and a band: CERTIFIED at or above 0.50, CERTIFIED WITH REVIEW in [0.1206, 0.50), UNCERTIFIED below 0.1206. A closed UNCERTIFIED loop is REFUSED by kind 'uncertified-loop' with its counts withheld, so no trim or boolean can consume a loop the levels could have agreed on wrongly.
THE SWEEP MEASUREMENT THE BAR COMES FROM (s computed per stored sweep row, same formula, on the refined branch points of the 15-row saddle sweep completed 05:22):
  c-saddle  status    s          c-saddle  status    s          c-saddle  status    s
  -2.000    OK        0.1845     -0.003    OK        0.0146     +0.020    REFUSED   0.0777
  -0.300    OK        0.1334     -0.001    OK        0.0105     +0.050    REFUSED   0.1206
  -0.050    OK        0.0579     +0.001    REFUSED   0.0166     +0.100    OK        0.1625
  -0.010    OK        0.0285     +0.003    REFUSED   0.0299     +0.300    OK        0.2745
  +0.010    REFUSED   0.0522     +2.000    OK        0.5828     +6.615    OK        0.7557
Sorted by s the statuses INTERLEAVE: OK 0.0105, OK 0.0146, REFUSED 0.0166, OK 0.0285, REFUSED 0.0299, REFUSED 0.0522, OK 0.0579, REFUSED 0.0777, REFUSED 0.1206, then all OK from 0.1334 up. No s separates the refused rows from the correct ones: above 0.1334 every row answered correctly, below 0.0166 every row answered correctly, in between they are mixed. What actually discriminated the wrong rows on this body was the levels disagreeing at the topology flip (2 loops to 1), not tangency.
THE BAR: Main's provisional 0.30 is retired; the measured 0.1206 replaces it, and s does not separate refused rows from correct ones on this body. 0.1206 is the largest s among the five refused rows (the c-saddle +0.05 row), measured on the 2026-12-05 saddle sweep, not chosen, exact, unrounded. The retirement direction is the one the instruction did not name: the measured bar came out BELOW the provisional number, because 0.30 would have refused 13 of the 15 sweep rows, 8 of them measured correct - a blanket refusal, against the scene's own far-row guarantee.
WHAT 0.1206 BUYS: every row the engine actually refused falls below it, so no refused loop is ever certified.
WHAT 0.1206 COSTS, in the same breath: four of the ten correct rows also fall below it (all on the single-loop side of the saddle, s 0.0105 to 0.0579). The certificate over-refuses good loops. s is insurance against the both-levels-agree-wrong case, not a predictor of refusal.
THE 0.50 UPPER EDGE stays provisional and unswept. It is not measured and must not read as if it were; cert_legend() prints the word provisional beside it on every scene row.
BEHAVIOUR CHANGE, stated plainly: re-running the sweep with the certificate in would newly refuse the four correct single-loop rows by name (uncertified-loop) - the certificate working as designed, not a regression: the guarantee 'no row is answered wrongly' is untouched, and the far-row answered checks (|c-saddle| >= 0.3, all s >= 0.1334) still pass.
PINNED: core/test_ssi1_cert.py - a below-bar loop refused by name with counts withheld, a mid-band loop answered CERTIFIED WITH REVIEW (measured s 0.287 against analytic 0.28735), the cylinder x tilt-0.35 body CERTIFIED (0.9438), all three measured s matching analytic within 0.02, and the legend contract.
SUPERSEDED AT THIS LINE (2026-12-05 14:57): check 2 was built the same afternoon; see THE BRIDGE TEST below. NOT DONE: check 2 (the arclength-distance bridge test: the minimum 3D distance between non-adjacent arcs of a loop, refused rather than corrected, because a genuine thin neck and a bridge look the same) follows this in Main's order. The 0.50 edge is unswept. Tangential contact classification, branch points beyond reporting 'junction', trimmed surfaces, exact curves: unchanged from the list at the top of this file.

## THE BRIDGE TEST (check 2), 2026-12-05

WHAT IT IS. A bridged neck is the one wrong row the residual and closure audits cannot see: every sample sits on both
surfaces, the loop closes, and the count and the enclosed area are what are wrong. This test is independent of the
marcher and geometric: for each closed loop, the minimum 3D distance between its own arcs separated by at least a
quarter of the loop's arclength (non-adjacent arcs); for each pair of closed loops, the minimum 3D distance between
them. A distance under the LOCAL mesh step at the approach refuses by kind 'arc-bridge', counts withheld. It refuses
rather than corrects because a genuine thin neck and a bridge look the same at this resolution; a thin neck is not a
defect, but the engine cannot tell the two apart, so neither is answered.

THE STEP IS LOCAL, and that is a design decision with a measured reason. The first draft used the mesh's global worst
triangle edge (out['cell'], the longest 3D edge anywhere). On the pin's own double-well field that measure is 50.39 mm,
set by corner triangles 137 mm tall, nothing to do with the loop; with it, a good 24.2 mm waist was refused and the
pin's thick-waist control caught it before commit. The step is now the quad diagonal hypot(|S_u| du, |S_v| dv) at the
approaching points themselves, on the mesh with the LARGER deviation estimate (the inexact mesh: a flat patch's coarse
triangles sit exactly on it and hide nothing, so the plane's 40 mm cells never set the step). For the wells body that
is 11.40 mm at the 8.4 mm waist; for the hills pair 13.4 mm against a 20.7 mm gap. No multiplier, no tuned constant:
the step is the engine's own local resolution.

RED BEFORE GREEN. Before the test existed, core/test_ssi1_bridge.py against HEAD's ssi1.py failed on its first
assertion with status OK: the 8.4 mm waist loop was ANSWERED. The levels agreed on it and the certificate passed it
(s 0.169), so every rule that existed read that row as good. That is the both-levels-agree-wrong case, not excluded
by anything that came before this test.

GREEN, measured (n=16, cell 10.6 mm in xy, 3 mm height grid; core/test_ssi1_bridge.py, 5.99 s at load 0.11 on the
workspace box 2026-12-05, the 1.45x-slower box):
  thin waist (analytic 8.4 mm):  REFUSED by 'arc-bridge' ALONE, measured 8.4082 mm, local step 11.3966 mm, counts
                                 withheld, certificate passed it (CERTIFIED WITH REVIEW, s 0.169)
  thick waist (analytic 24.2 mm): ANSWERED, one closed loop, measured 24.2499 mm, no arc-bridge
  far pair (analytic 20.7 mm):   ANSWERED as two closed loops, measured 20.590 mm, no arc-bridge
The measured waist is the analytic waist to three digits; the 3 mm sampling grid is what the pin's range tolerance covers.

WHAT IT BUYS: a loop or pair the sampling could have bridged under the step is refused by name, so no trim or boolean
consumes it. WHAT IT COSTS: it cannot tell a genuine thin neck from a bridge, so thin necks are refused too; and the
quarter-loop separation is a definition, not a measurement - a bridge whose two arcs stay within a quarter loop of each
other along the loop is invisible to it.

NOT DONE, unchanged and honest: both-levels-agree-wrong is not excluded for bridges the step cannot see (below the local
step, or within the quarter-loop window). The 0.50 certificate edge stays provisional and unswept. Tangential contact
classification, branch points beyond 'junction', trimmed surfaces (capability 3), exact curves: as listed at the top.
PINNED: core/test_ssi1_bridge.py.
