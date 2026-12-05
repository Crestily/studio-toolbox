## 05:44 - CORRECTION AT THE TOP: THE REFERENCE FOR EVERY VOLUME IN THIS LANE IS 1885.902

The number I have quoted all night as "the lens", 1883.1214 mm3, is a K=10 FACETED value, not an analytic volume. Measured
convergence of the lens's own cap mesh: K = 10/20/40/80 gives 1883.1214 / 1885.2138 / 1885.7319 / 1885.8602, increments
2.0924 / 0.5181 / 0.1283 (ratios 0.248, 0.248), so it converges second order to 1885.902. K=10 is 2.78 mm3 (0.147 %) low.

Therefore: every volume claim in this lane is against 1885.902 unless it says otherwise, and the older figures below are NOT
restated - they were measured against 1883.1214 and are left as they were written, each of them a comparison of one faceted
body against another. Where a figure below says "vs lens 1883.1214" it means exactly that and nothing more. The boolean lane
also used 1883.12 as its operand volume and as an "analytic" reference; that is a faceted K=10 number and it is being told so
separately.

# LOG_trimbool1: capability 3, the boolean half as an instrument
Files: core/trimbool1.py, scenes/trimbool1_bodies.py. Run: python3 scenes/trimbool1_bodies.py, 3.6 s, 8 checks, 0 failed.
State it reads: out/ssi1_state.pkl (the saved two-hill saddle sweep), so the wrong loops are the engine's own, not hand-made.

WHY THIS FILE EXISTS: a trim refuses when its loop is wrong. A BOOLEAN cannot, because it is global over a shell, so a wrong loop on one operand can produce a body that is closed, manifold, chi-correct and still wrong. The question is therefore not "does it raise" but "what does the result CLAIM that the truth does not", and the answer has to be a number.

THE MISSED-LOOP CASE, MEASURED FIRST. The saddle row at c-saddle +0.01 is one the intersector REFUSES (levels disagree on the count): it would have said ONE closed loop where the truth is TWO. That refused answer is used anyway, as the trim loop of a shell:
  - the loop it offers is SELF-INTERSECTING in parameter space (it crosses between points 81 and 191). trim1 refuses it: kind self-intersecting. So the trim catches this before any boolean sees it.
  - a boolean that used the loop only as a MASK, bypassing the trim, still produces a body: CLOSED, MANIFOLD, 0 boundary edges, 0 non-manifold edges, 0 flipped edges, 2568 triangles.
  - its VOLUME BALANCE: in 13127.2 mm^3, out (the analytic field above the plane) 13127.0 mm^3, RESIDUE 0.13 mm^3 = 0.001 per cent.
  - the +0.05 row, measured the same way: loop self-intersecting, body closed and manifold, in 13037.2 out 13037.4, residue -0.3 mm^3 = -0.002 per cent.
THE FINDING: the volume balance is BLIND to this family. A body built from a wrong loop that the intersector refused balances to five figures against the truth. That is the case the parent predicted, and it is why the refusal has to live in the intersector and the trim rather than in the accounting.
WHAT DOES CATCH IT, both measured here:
  1. the trim's self-intersection test, before any body exists;
  2. the CLOSURE AUDIT over the TRIMMED boundary, not over the original faces: on the body that honours the trim the trimmed boundary sits a mean 0.50 mm from the body's own wall (cell 2.00 mm); on a body that IGNORED the trim the same audit gives a mean 32.36 mm, max 44.36 mm. An audit that only walks the original faces passes on both.

THE WORKING CASE: c = 10, two loops, two caps. Both bodies closed and manifold; volume in 3784.4 mm^3 against the analytic field 3785.2 mm^3, residue -0.81 mm^3 (-0.021 per cent); closure audit a mean 0.55 mm each. Volume alone cannot tell the working case from the missed-loop case: 0.021 per cent against 0.001 per cent, both "balanced".

TWO CLOCKS, separate and never added: T0 build 0.99 s (meshes + loop integrals), validation 0.38 s (topology, closure audit, truth grid). T1 build 0.38 s, validation 0.10 s.

HONEST SCOPE: the accounting above is cap-against-analytic-field, applied to the bodies a wrong loop produces. It is the instrument a boolean will be judged by, NOT a boolean: no union or difference between two trimmed shells exists yet, so the in/out/residue of a real boolean result is not measured. The mesh is a staircase, so its own volume carries an O(cell) bias (43.6 mm^3 on 3784, 1.2 per cent at m=60); the quoted volumes come from the loop integral, and the mesh is what the topology checks and the closure audit run on.
NOT DONE: union and difference where an operand is a trimmed patch; split of a trimmed patch by a second loop; the closure audit over a shell of several trimmed patches rather than one cap.

## T2, a REAL boolean with a trimmed-patch operand: BLOCKED, by name
The working cap body (trimmed boundary as the body's top face) was rebuilt a second way, cap_mesh_exact, so the trimmed boundary is mesh edges rather than a staircase: ear-clipped cap, a wall dropping every loop edge to the base plane, the same triangulation as the base. Then bool1.subtract against a box that cuts a corner of it.
bool1 REFUSED THE OPERAND: "operand A is not a valid solid: 68 non-manifold edges (>2 faces share an edge); 136 edges with inconsistent winding (some faces are flipped relative to neighbours); 69 debris component(s) that cannot be a solid (2 faces, volume 6.66e-16 at [10.65, 2.74, 10.0] ...)". The face count is right (280 faces where 280 are needed for the loop), so the defect is the triangulation, not the count: the ear-clipped cap and its base are not consistently oriented, and the signed volume comes out 0.0 mm^3, which is also why the orientation auto-flip did not fire.
SO: there is NO boolean result with a trimmed-patch operand to measure yet, and the residue of a real boolean is unmeasured. What exists is the instrument (T0/T1 above) that will judge it, plus this refusal with its counts.
NEXT, in order: (1) fix cap_mesh_exact so the operand is a valid solid (consistent orientation, no debris, non-zero signed volume) and prove it with bool1.check before any boolean runs; (2) then the subtraction, with the trimmed-boundary closure audit over the result, samples cut away by B excluded and the rest required to be within 2 cells; (3) then the same subtraction on a body built from the WRONG loop, to see whether a boolean that balances on a good operand still balances when the trim under it is wrong.

## Why the exact operand was invalid, diagnosed with a number
The cap built by cap_mesh_exact has a top vertex z range of 9.99999999999999 to 10.000000000000925 mm, signed volume 8.9e-11 mm^3, 112 flipped edges and 54 top triangles whose z-normal points up and 54 that point down. THE CAUSE IS NOT ORIENTATION: the only vertices in that "cap" are the LOOP vertices, and every point of the loop lies on the plane z = 10 the intersection was cut by. An ear-clipped polygon over the loop is therefore a FLAT disk at z = 10, not the dome the trimmed patch is. A trimmed patch cannot be meshed from its boundary alone; the interior has to be sampled and stitched to the boundary ring.
That is exactly the silently-wrong-geometry family this project keeps meeting, and bool1 caught it: it refused the operand instead of accepting a zero-volume body as a solid. The staircase mesh was not wrong this way - its top vertices are grid points inside the loop and sit above the plane - which is why it had 1848 mm^3 of volume and why its refusal is a different, narrower defect (8 boundary edges at the wall/base junction).
NEXT for the operand mesher: interior grid points inside the loop plus the exact loop ring, stitched by a triangulation that keeps the loop edges intact (constrained Delaunay, or a fan from an interior point with the ring split where it is non-convex). Then bool1.check must pass on the operand before any boolean runs, and only then the subtraction.

## T2, UNBLOCKED: a real boolean whose operand is a trimmed patch, and what its numbers are
The operand mesher was rebuilt as a LENS (cap_mesh_lens, core/trimbool1.py): the exact loop ring is the rim, the interior is sampled by K-1 concentric rings shrinking to one interior point, the base is the same triangulation dropped to z0, and the rim vertices are SHARED by the top and the base, so the body closes with no wall at all. Why the boundary alone can never be meshed: every point of the loop lies on the cut plane, so a triangulation whose only vertices are loop vertices is a flat disk of zero volume. The volume lives in the interior.
  - operand, proved by bool1.check ALONE before any boolean ran: closed True, manifold True, 0 boundary, 0 non-manifold, 0 flipped, 2128 faces, volume 1883.12 mm^3; rim on the plane to 9.3e-13 mm; 56 rim edges; seed visible from 100 per cent of ring vertices.
  - the earlier flat-disk attempt failed with 112 flipped edges - two faces traversing the same directed edge - because the annulus bands were wound against the apex fan. Fixed by reversing the bands; the count was the tell (112 = 2 x 56 = the ring-1 seam, both top and bottom).
  - the boolean (bool1.subtract of an 18.4 x 18.6 x 60 mm box cutting a corner of the cap): NON-EMPTY, 2218 faces, closed True, manifold True, 0 boundary, 0 non-manifold.
  - VOLUME BALANCE  in (the result) 1131.42 mm^3   out (the analytic field over A's own loop, box footprint excluded) 1132.52 mm^3   RESIDUE -1.10 mm^3 = -0.097 per cent.
  - CLOSURE AUDIT over the TRIMMED boundary, samples cut away by B excluded: 23 samples cut away, 48 kept, mean 0.54 mm, max 0.97 mm, against a 2-cell tolerance of 4.00 mm. The trimmed boundary survives the boolean.
THE TRUTH INTEGRAL IS THE NOISY QUANTITY, NOT THE BOOLEAN. The same truth at m = 140 / 300 / 600 gives 1171.4 / 1132.5 / 1149.4 mm^3: a spread of 38.83 mm^3 (3.43 per cent), because the box footprint is a step in the integrand over a small region, and it does not converge monotonically (m = 600 is further from the boolean than m = 300 is). So NO 1-per-cent balance claim is made here: the check is that the residue (1.10 mm^3) is smaller than the truth integral's own spread (38.83 mm^3). The boolean's own removal is stable across operand resolution (751.70 mm^3 at K = 10, 752.49 mm^3 at K = 20), which is the evidence that the boolean is exact on its operand and the residual is the accounting's.
THE OPERAND'S OWN FACETING, quoted separately: V(A) 1883.12 against the loop integral 1892.19 mm^3, i.e. -9.07 mm^3 (-0.48 per cent) at K = 10, shrinking to -6.98 at K = 20. The lens is a chord approximation of the dome; that error belongs to the mesher, not to the boolean.
TWO CLOCKS, separate and never added: T2 build 0.66 s (the boolean), validation 10.23 s (topology, volume balance, closure audit). T0 and T1 unchanged.
NOT DONE, PENDING and unclaimed: the same subtraction on a body built from the WRONG loop (the missed-loop operand has no valid-solid mesher yet, and the wrong loop is self-intersecting in parameter space, so the lens has nothing valid to shrink from); the split of a trimmed patch by a second loop; a multi-patch shell audit; the 12 sweep rows and body D.

## T3, the same subtraction with the TRIM UNDER IT WRONG: the boolean is blind, and where it is not it refuses
The operand is the missed-loop body (the saddle row the intersector refuses, used as a trim loop anyway). Its loop crosses itself 12 times in parameter space, first near xy [0.49, 0.49] - the saddle between the hills. That is the loop the boolean is handed, and the body it produces is closed, manifold, 0 boundary, 0 non-manifold, 2568 faces.
THE YARDSTICK IS NOT ZERO, and this is the number that makes the rest readable: the operand's own volume is 13058.16 mm^3 against its loop integral 13127.17, so the OPERAND ITSELF under-claims by 69.01 mm^3 (0.53 per cent) before any boolean touches it. That is the staircase's O(cell) boundary bias, and it is bigger than every residue measured below.
TWO PLACEMENTS OF THE SAME BOX, same operand, same boolean - the contact set is the only thing that differs:
  1. box AWAY from the crossing (over the hill at x = -22): faces 2964, closed True, manifold True, V(result) 9043.37, removed 4014.79 mm^3. RESIDUE -57.24 mm^3 (-0.629 per cent) against a truth of 9057.6 / 9100.6 at m = 200 / 400 (its own spread 42.98). The residue is SMALLER than the operand's own 69.01 mm^3 bias, so the boolean adds no error of its own: it is exact on its operand and blind to the wrong trim underneath it. The trimmed-boundary audit keeps 214 samples, 0 cut away, mean 0.73 mm, max 1.25 mm against 4.00 mm - a body built from a self-crossing loop passes the boundary audit too, which is T0's finding arriving through a boolean.
  2. box ON the crossing (the saddle): REFUSED. "bool1.subtract result is not a valid solid after retries: 0 non-manifold edges, 0 flipped, 15 boundary edges (holes). First bad edge near [-1.95, 2.00, 3.489]". 21 faces were lost inside _fix_tjunctions before that verdict. So the boolean does NOT emit a holed body: it refuses, which is the behaviour wanted here.
WHAT THIS ADDS UP TO: a wrong trim does not corrupt a boolean - the boolean is faithful to whatever operand it is given, and the accounting cannot see the wrongness because the operand's own bias (0.53 per cent) and the truth integral's noise (0.5 per cent) are both larger than the difference the wrong loop makes. The defect surfaces only where the wrong loop's own walls enter the CONTACT SET, and there it surfaces as a refusal with a hole count (15), not as a wrong number.
TWO CLOCKS, separate and never added: T3 build 0.34 s (the boolean), validation 22.01 s (topology, two truth integrals, audit). Whole scene: 16 checks, 0 failed.
NOT DONE, PENDING and unclaimed: the split of a trimmed patch by a second loop; a multi-patch shell audit (the closure audit is single-patch here); the 12 sweep rows; body D.

## THE CLOSURE AUDIT'S CLAIM NARROWS (dated entry, 2026-12-05 04:56): it does not detect an invalid loop
What it passed, and should not be read as having cleared: a body built from a loop with 12 self-crossings, 214 samples kept, 0 cut away, mean 0.73 mm, max 1.25 mm against a 4.00 mm tolerance. The audit exists to catch a wrong trim and said this body was fine.
THE PROPERTY QUESTION, answered by measurement rather than by argument. Three candidate properties of a self-crossing loop, measured on the wrong loop and on a good one (core/trimbool1.loop_integrity):
  crossings                 12        vs 0
  turning number (rotation)  -1.0000  vs -1.0000
  signed / parity area        0.9998  vs -0.9990 (0.999 in magnitude)
NONE OF THE ORIENTATION PROPERTIES DISCRIMINATES. The loop is not sign-flipped, it does not swap interior for exterior, and it does not double-count its area: its 12 crossings are slivers whose lunes are 2e-4 of the enclosed area. What it violates is INJECTIVITY - it is not a simple curve - and that is a property of the loop's edges against each other (an O(n^2) pair test), not of the loop's distance to any body.
So the audit has nothing to measure here, and that is a scope limit rather than a tolerance: closure_audit measures whether the body's WALL FOLLOWS THE LOOP IT WAS GIVEN. It cannot detect that the loop is not a valid boundary, because the loop is its input and it is invariant to whether that input is valid. The claim on record is narrowed to exactly that sentence. Loop validity stays trim1's claim (trim1 refuses this loop, kind self-intersecting, between points 81 and 191), and the audit must not be cited as covering it. A mask-only body bypasses trim1 and therefore bypasses the only check that would have caught it.
loop_integrity() is in core/trimbool1.py so the negative result is reproducible: crossings, turning, signed/parity area, all four numbers.

## T4, THE SPLIT: the trimmed patch cut by a SECOND LOOP (the level set at c = 14)
The split is a plane cut at z = 14 of the same lens body, so the split curve is the second loop - the level set where the surface meets z = 14 - and the two pieces are the region above the plane and the region below it inside the trim loop.
  upper piece: 1110 faces, closed, manifold, 615.2965 mm^3
  lower piece: 1718 faces, closed, manifold, 1267.8248 mm^3
  ADDITIVITY: the two volumes sum to 1883.1213 against V(A) 1883.1214, a difference of -2.95e-05 mm^3 (-1.56e-08 relative). The split conserves volume to float noise.
  TRUTH: analytic upper 620.366, lower 1272.067. Residues -5.069 and -4.243 mm^3, summing to -9.31 - which is the operand's own faceting bias of -9.069. The split redistributes the operand's existing error and adds nothing of its own.
  THE SECOND LOOP against the analytic circle where h = 14 (r = 8.361 mm about x = 22): upper mean 0.18 mm max 0.78 mm, lower mean 0.18 mm max 0.78 mm, against a 3.64 mm cell. The split curve is where the surface actually crosses the plane, from both sides.
  UNION BACK: 2828 faces, closed, manifold, volume 1883.1213 against V(A) 1883.1214 (-1.56e-08 relative). The interface is a COPLANAR contact set (both pieces own a face in z = 14) and it cost nothing here - which is the case the density probe says to watch, and on this pair it is clean.
  THE FACE-SCALE CONTROL, same split, coarse box (200 x 200, div 2, fewer and larger faces in the contact set): BOTH intersect and subtract REFUSE with boundary-edge holes. Same operation, same plane, same operand; only the face scale of the contact set differs, and the outcome flips from exact to refused. That is the density probe's conclusion arriving from the other side: it is not density, it is the structure and scale of the faces in the contact set.
TWO CLOCKS, separate and never added: T4 build 0.92 s (intersect + subtract), validation 17.08 s (topology, additivity, second-loop distances, union). Whole scene: 21 checks, 0 failed.
NOT DONE, PENDING and unclaimed: the multi-patch shell audit (the closure audit is still single-patch); the 12 sweep rows; body D.

## T5, THE MULTI-PATCH SHELL AUDIT: the audit now walks every patch's boundary and names the one that is missing
Two lens patches (the two c = 10 caps) unioned into one shell: 4256 faces, closed, manifold, volume 3766.2427 mm^3 against the sum of the patches 3766.2427 - a difference of 1.21e-16 relative, i.e. float noise.
The shell's wall carries 112 segments, 56 from each patch's rim. The audit walks EACH patch's trimmed boundary against ALL of them:
  patch 0: 71 samples, mean 0.01 mm, max 0.14 mm; patch 1: 71 samples, mean 0.01 mm, max 0.14 mm (tolerance 2 cells = 7.27 mm).
NEGATIVE CONTROL, the same audit against patch 0's wall alone: patch 1 mean 33.31 mm, max 43.89 mm. The audit names the patch whose boundary the shell does not carry instead of averaging it into a mean over both. That is the difference between a single-patch audit and a multi-patch one: per-patch numbers and a named worst patch, not one number over the union.
WHAT THIS DOES AND DOES NOT CLAIM: it claims every patch's trimmed boundary is represented on the assembled shell within two cells, per patch. It does NOT claim the seams between patches are right - these two patches do not share a seam (they are two separate caps), so a seam-consistency audit is still unbuilt. That is the next construction: two patches that must share one curve, with the audit required to show the two sides of the seam agree.
TWO CLOCKS, separate and never added: T5 build 1.12 s (two patches + the union), validation 0.29 s (topology, volume, per-patch audits, control). Whole scene: 24 checks, 0 failed.

## WITHDRAWAL (dated entry, 2026-12-05 05:10): the T4 "face-scale control" measured nothing, and the correction is a finding
The T4 entry above says "THE FACE-SCALE CONTROL, same split, coarse box (200 x 200, div 2, fewer and larger faces in the contact set): BOTH intersect and subtract REFUSE... it is not density, it is the structure and scale of the faces in the contact set." THAT CLAIM IS WITHDRAWN. The control moved the box AND changed its size and division in the same step, so it measured neither. It also compared a box centred on the BOUNDARY centroid with one centred on the origin - a different cut, not a coarser one.
Measured properly, the two variables held apart, on the same operand and the same operation:
  POSITION SWEEP, box 60 x 60 x 80 div 4 fixed, only the centre moving: (0,0) ok 615.297; (7.3,7.7) REFUSED; (-7.3,-7.7) ok 615.297; (15,0) REFUSED; (0,15) REFUSED. Three of five positions refuse.
  SIZE / DIVISION SWEEP, position fixed at (0,0): 60/div2 ok, 60/div8 ok, 120/div4 REFUSED, 200/div8 REFUSED.
So the outcome is NOT monotone in cutter face size either: a 30 mm cutter face is exact where a 25 mm one refuses.
WHAT THE CORRECTION IS, and it is worth more than the claim it replaces: bool1.intersect and bool1.subtract are NOT placement-independent on a fixed operand. The same split of the same body at the same plane is exact at some cutter positions and refuses at others, and the refusals come from the repair path's internal union ("bool1.union result is not a valid solid after retries"). That is a robustness defect in the boolean, and it belongs in the record as one - not as a density law. The refusal is still a refusal and never a wrong body, which is the property that has held all night.

## T6, THE SEAM AUDIT: two patches that must share one curve, and the audit shown to fail
The two patches: the surface cap as an OPEN surface (1064 faces, rim 56, exact loop ring + interior rings) and its base plane as an open patch at z = c1 (1064 faces, rim 56), the second wound the other way so the pair is a closed shell.
  SEAM GAP between the two rims, measured both directions: max 9.255e-13 mm, mean 1.067e-13 mm - float noise, and that is the point: it is a measurement, not an assumption.
  WELD: 56 vertices merged by position, 2128 faces, closed True, manifold True, volume 1883.1214 against the lens body's 1883.1214 - the assembled seam body IS the lens body.
CONTROLS, the base rim moved by a known amount and the audit required to say so:
  0.5 mm apart: gap max 0.500 mm, mean 0.330 mm (the offset itself, recovered), weld merges 0 vertices, body NOT closed, 112 boundary edges.
  10.0 mm apart: gap max 10.000 mm, mean 6.256 mm, weld merges 0, body NOT closed.
So the seam audit has been shown to pass a seam at float noise and to fail seams at 0.5 mm and 10 mm, reporting the gap as the number it is. It covers the other half of the shell audit's name.
TWO CLOCKS, separate and never added: T6 build 0.10 s (two open patches + weld), validation 0.13 s (gap, topology, volume, controls). Whole scene: 27 checks, 0 failed.
NOT DONE: the 12 sweep rows and body D (pending for hours); a seam audit on a seam between two CURVED patches rather than a cap and its base plane.

## JOINT FINDING WITH THE BOOLEAN LANE (2026-12-05 05:27): the repair path is one mechanism seen from two directions
This lane's placement refusals do not come from the intersection curve. The message is "bool1.intersect result is not a valid solid after retries", raised by an internal UNION inside intersect, and in the wrong-loop case 21 faces were lost inside _fix_tjunctions before the verdict. The boolean lane is measuring face loss in the same _fix_tjunctions / dupe machinery (dupe_directed_edge dropping faces on a closed body without recording them, 3.05e-05 of surface relocated, area balance blind to it because it counts area and not place).
So: placement dependence here and duplicate-face loss there are plausibly ONE mechanism, and the place to look is the repair path, not the intersection curve or the mesher. Recorded as a joint finding so neither lane can later claim it was theirs alone. Neither lane has shown the mechanism yet - both have shown the surface of it.

## THE CURVED-TO-CURVED SEAM: the seam MEASUREMENT works, the PATCH MESHER for a clipped region does not (2026-12-05 05:27)
Construction: the c = 10 cap split by the plane x = 22, which in parameter space is the line u = 0.6833, so each half is a curved trimmed patch and the seam is the surface's own curve where it meets that plane - a real 3D curve (z from 10.011 to 19.886, length 31.48 mm), not a straight line.
WHAT WORKS, measured: the two halves' seam polylines agree to max 1.234e-14 mm; a half moved by 0.5 mm reports a gap of 0.502 mm (mean 0.501). So the seam gap is a measurement that passes at float noise and fails at a known offset on a CURVED seam exactly as it did on the cap-to-base one.
WHAT DOES NOT WORK, and it is the mesher and not the audit: the four-patch shell (surface half + base half, twice) does NOT close - closed False, manifold False, 35 non-manifold edges, volume 1438.4862 mm^3 against the lens's 1883.1214. The cause is patch_open's concentric-ring triangulation: it shrinks every ring toward ONE interior seed, which is only valid for a star-shaped region, and a clipped half is not star-shaped. The rings self-intersect and the body is wrong. A collinear-drop in the dedup also collapsed the seam samples and left a T-junction instead of a seam; that is fixed with a keep_collinear flag, which is what the seam construction needs and the cap-to-base case does not.
NEXT for this: a triangulation that does not need a star-shaped region (ear clipping of the boundary plus interior points, or a constrained Delaunay), and only then the curved-to-curved seam audit claim. Until that exists the claim on record is the cap-to-base seam (T6) and the curved seam's GAP measurement alone, not a closed curved-seam shell.

## patch_open IS VALID ONLY FOR STAR-SHAPED REGIONS (dated scope limit, 2026-12-05 05:32), and patch_tri is the function that is not
patch_open triangulates by shrinking concentric rings toward ONE interior seed. That is correct only when every boundary point can see that seed. It is an assumption about the INPUT, not a bug, and outside that class it produces a WRONG BODY SILENTLY rather than an error - which is the family this project keeps meeting.
  Evidence: the c = 10 cap clipped to u <= 0.6833 (a half-patch, not star-shaped) built by patch_open gives closed False, manifold False, 35 non-manifold edges, volume 1438.4862 mm^3 against the lens's 1883.1214. The rings self-intersect.
  The class it IS valid for: regions star-shaped with respect to an interior point. The cap case qualifies and that is measured, not assumed - cap_mesh_lens reports seed_visible = 1.0 (every rim vertex has a clear line to the seed) on the c = 10 loop. Any trimmed patch with a concave boundary, and any patch clipped by a plane or by a second loop, is outside the class.
  The fix is a different function, not a patch to this one: patch_tri.
patch_tri: ear clipping of the boundary polygon (exact for any simple polygon), the collinear boundary samples re-inserted along the edge they belong to, and every triangle refined 1-to-3 from its centroid. No star assumption. Boundary edges are never subdivided, so a rim or a seam keeps exactly the samples it was given.
  Proven on the non-star-shaped region itself: the clipped half as an OPEN patch is 324 faces with 38 boundary edges against 38 rim edges, 0 non-manifold, 0 flipped. A patch that does not close is the correct answer for an open patch; the numbers say the boundary is exactly its rim.
  Bugs found on the way, both fixed: the fan loop appended a triangle for EVERY edge instead of only the edge carrying a chain (3x the triangles, 972 faces, 73 non-manifold edges), and the collinear drop in the dedup collapsed the seam samples into a T-junction. The dedup is now a flag.

## THE CURVED SEAM: the curve is real and measured, the shell around it is not closed yet (2026-12-05 05:32)
The seam is the surface's own curve where it meets the plane x = 22, inside the trim loop: z from 10.011 to 19.886 mm, length 31.48 mm, and every sample lies on x = 22 to 4.0e-03 mm (the chord's own sample spacing). A half moved by 0.5 mm reports a seam gap of 0.502 mm (mean 0.501). So the gap measurement works on a curved seam exactly as it does on the cap-to-base one.
NOT CLOSED YET, and the defect is in my assembly, not in the triangulation: the four-patch shell (surface half + base half, twice) reports manifold True but closed False, volume 1344.7729 mm^3 against the lens's 1883.1214, with only 75 vertices welded - the two halves' rims are not meeting. Until that is fixed there is NO curved-to-curved shell claim, only the gap measurement.

## 05:38 - patch_tri dropped collinear-in-uv boundary samples (found by the curved seam)

Building the four-patch curved-seam shell (topL + botL + topR + botR) the two halves welded only 75 vertices and the shell
did not close. Measured cause: `patch_tri` kept only 2 of the 12 seam samples in its vertex set (worst sample 6.55 mm from
any mesh vertex). The seam is a straight line in PARAMETER space, so the collinear-collapse step reduced its samples away;
the re-insertion pass then looked them up in a table keyed by ORIGINAL loop indices while ear-clipping returns POSITIONS in
the reduced ring, so the lookup almost never matched and the samples were dropped. The curved seam became a straight chord
in 3D: both halves dropped it the same way, so neither half looked wrong on its own and the local checks passed.

Fix: key the between-samples table by positions (one line). After it, topL holds 12/12 seam samples (worst 0.00e+00) and
topR 12/12 (1.23e-14); merged vertices 75 -> 95; regression test `core/test_patch_tri.py` (a chord collinear in uv, spread
over z, must survive as mesh vertices).

State after the fix: the four-patch shell is still NOT closed - 8 boundary edges, all within 0.011 mm of the two seam
corners, where the c=10 loop's own surface height is 10.011 rather than the cap plane's 10.000, so the top rim point and the
base rim point at the same uv do not coincide. Volume 1369.1021 against the lens 1883.1214, so a 27 % volume error remains
that the 8-edge sliver does not explain: the shell claim stays OPEN and the curved-to-curved seam is NOT claimed.

## 05:41 - the 27 % is diagnosed: the tops converge first order, the footprint is exact

Question put before the measurement: is the loss the top surfaces under-covering, or the base patches over-covering the loop?

MEASURED, per patch (each patch's own divergence integral, and its xy footprint):

| patch | faces | divergence volume | xy area | int z dA |
|---|---|---|---|---|
| topL | 414 | +334.9462 | +213.9487 | +2814.5026 |
| topR | 405 | +2457.1545 | +212.9509 | +2823.7402 |
| botL | 414 | -713.1622 | -213.9487 | -2139.4867 |
| botR | 405 | -709.8363 | -212.9509 | -2129.5090 |

The two footprints sum to 426.8996, which is the loop's own xy area to the last digit, and each base contributes exactly
-10 x its own footprint. So the bases cover the loop exactly and are not over-covering: the bases are not the error. All of
the loss is in the tops' surface heights: mean surface height over the footprint 13.2074 at refine=2, where the lens's own
cap mesh gives 14.4103.

WHICH, THEN: the top patches under-resolve the surface, not the region. Refinement sweep on the same four-patch assembly,
all closed-shape checks otherwise unchanged (8 boundary edges, 0 non-manifold at every step):

| refine | faces | volume | error vs lens | mean z | seconds |
|---|---|---|---|---|---|
| 2 | 1638 | 1369.1021 | -514.0193 (-27.296 %) | 13.2074 | 0.13 |
| 3 | 4914 | 1613.7801 | -269.3413 (-14.303 %) | 13.7806 | 0.35 |
| 4 | 14742 | 1743.0419 | -140.0795 (-7.439 %) | 14.0834 | 1.03 |

The error halves per step (ratios 0.524, 0.520). That is FIRST-order convergence, and the reason is structural: patch_tri's
1-to-3 centroid split adds a vertex but subdivides NO edge, so the longest edge in the patch never shortens. The lens's cap
mesh refines rings and rim together and converges second order - measured, K = 10/20/40/80 gives 1883.1214 / 1885.2138 /
1885.7319 / 1885.8602, increments 2.0924 / 0.5181 / 0.1283 (ratios 0.248, 0.248), so its limit is 1885.902 and its own K=10
value is 2.78 mm3 low. The 1883.1214 I have been quoting as "the lens" is a faceted number too, and the reference is the
converged 1885.902.

THE TOLERANCE, written before the next shell measurement: the four-patch shell is accepted when |V - 1885.902| <= 0.5 mm3
(0.027 %) AND boundary edges 0 AND non-manifold edges 0. The numbers in the tables above were taken before this line was
written and carry no tolerance claim.

NOT YET FIXED, and it is a different function, not a patch: patch_tri needs a conforming edge-bisection refinement (1-to-4
with neighbour propagation) for curvature to converge second order. Registered as a capability gap.

## 05:51 - conforming edge bisection built; the refinement converges at 0.19-0.22 where the old one gave 0.52

`trimbool1.refine_bisect(V, F, passes=1)`: every edge used by TWO faces is bisected, an edge used by ONE face is never
touched, so the rim and the seam keep exactly the samples they were given while the interior's longest edge really
shortens. The mark is decided once per edge over the whole mesh, so every face sharing a marked edge splits it identically
and the mesh stays conforming (1-to-4 when all three edges are marked, 1-to-3 for two, 1-to-2 for one). New vertices are
plain midpoints; the caller projects them back onto its surface, because only the caller knows which height each patch is on.

SMALL BODY, z = sin(pi x) sin(pi y) over the unit square (zero on the rim, so the rim is exactly right), base at z = 0,
truth = (2/pi)^2 = 0.405284735:

| scheme | faces | volume | error |
|---|---|---|---|
| old, patch_tri refine=1 | 12 | 0.250000000 | 1.553e-01 |
| old, refine=2 | 36 | 0.349277165 | 5.601e-02 |
| old, refine=3 | 108 | 0.385993074 | 1.929e-02 |
| new, level 1 | 8 | 0.333333333 | 7.195e-02 |
| new, level 2 | 24 | 0.333333333 | 7.195e-02 |
| new, level 3 | 88 | 0.363536406 | 4.175e-02 |

Old ratios 0.361, 0.344. New 0.178, 1.000, 0.580. OPEN ANOMALY, not explained and not papered over: level 2 is FLAT, the
volume identical to nine digits while the face count triples. A flat step is not convergence, so this small body is not yet a
pinned test - the check is not in core/test_patch_tri.py, and the body builder that produces the flat step is the suspect
(the level-1 mesh is the exact pyramid over the square, volume 1/3, and the midpoints of its edges lie on that pyramid's own
planes, so a projection that fails to lift them would produce exactly this). Next run: prove the projection with the vertex
coordinates printed per level before the body is trusted.

THE FOUR-PATCH SHELL, same assembly, new refinement, reference 1885.902, tolerance 0.5 mm3:

| level | faces | volume | error | % | boundary edges |
|---|---|---|---|---|---|
| 0 | 182 | 87.4666 | -1798.4354 | -95.36 | 146 |
| 1 | 538 | 1535.6965 | -350.2055 | -18.57 | 146 |
| 2 | 1962 | 1807.4234 | -78.4786 | -4.16 | 146 |
| 3 | 7658 | 1871.2246 | -14.6774 | -0.78 | 146 |

Ratios 0.195, 0.224, 0.187: the error now falls by about 4.5x per level instead of 1.9x, which is the refinement doing what
it was built to do. STILL OUTSIDE THE DECLARED TOLERANCE at every level (1871.22 at level 3 against 1885.902 +- 0.5), and the
boundary edge count is 146 at every level instead of the 8 this assembly showed at patch_tri refine=2, so the rim weld is
failing in this route and that is a second, separate defect. The shell claim stays OPEN.

## 05:53 - the shell table in 37a9f14 is PROVISIONAL, and the projection check the flat step needed

Read the four-patch table in 37a9f14 as provisional. The level-by-level values pass through refine_bisect's k==2 split,
which is the path the small body says is suspect, so 0.187 is not a settled ratio.

THE PROJECTION CHECK (the one that needs no volume): every vertex created at level 2 has z = h(x, y) to 0.000e+00, so the
lift reached them - the missing-lift hypothesis is RULED OUT. Also measured on the level-2 top patch: 9 vertices, all 9
referenced by faces, no unreferenced vertices, no duplicate faces, no degenerate faces, sum of |xy area| = 1.000000000
against the unit square's 1.0, signed area +1.000000000. And the integral still reads 0.400000000, identical to level 1.
A mesh that tiles the footprint exactly with every vertex on the surface and an integral that does not move is the open
question now: next run dumps all 12 faces with coordinates and areas and computes the integral face by face, because one of
those three statements has to give.

THE RIM COUNT, and my first attempt at it was invalid: the diagnostic built the base patch WITHOUT z = c1 at level 0 and
with it at levels 1 and 2, so the 0 -> 96 boundary edge jump it showed is my diagnostic's fault and NOT a code finding. It
does not yet answer whether the two rims are coincident-but-never-joined (the constant-count lead) or differ on a few
samples. That measurement has to be redone with the base built at z = c1 at every level.

## 05:54 - the flat step is a cancellation coincidence, the stale-array hypothesis is dead, and the real limit is the rim

1. STALE ARRAY: KILLED. The face array's sha1 is different at every level (9bf0409f / 8179a13a / e03d68ae / 1e742c54 /
d34bd803 for 2, 4, 12, 44, 172 faces), so the integral never reads the previous level's array, and the per-face rows printed
at level 2 sum to 0.400000000 exactly - the total and its own rows agree.

2. THE FLAT STEP IS THIS BODY'S SYMMETRY, and it took the x^2 test to say so rather than assume it. At the four spoke
midpoints the surface is 0.65 / 0.55 / 0.55 / 0.65 where the level-1 pyramid is 0.60 at all four, so the deviations are
+0.05 and -0.05 on equal areas and cancel to nine digits. Adding a 0.25 x^2 term breaks the antisymmetry and level 2 moves:
row-sums 0.420833333 at level 1 and 0.424739583 at level 2. My earlier claim that it was the body's symmetry was right in
substance and unsupported when I made it; this is the evidence.

3. THE REAL DEFECT, now measured on a body that does not cancel: h = sin(pi x) sin(pi y) (1 + 0.4x + 0.25x^2), truth
0.520115409. Errors 9.9282e-02 / 9.5376e-02 / 5.6880e-02 / 2.5734e-02 at levels 1..4, ratios 0.191 / 0.961 / 0.596 / 0.452.
That is NOT second order: after the first step it converges at about 0.5, i.e. first order. CAUSE, structural: interior-only
bisection never shortens a RIM edge, so the first ring of triangles keeps an O(h) edge along the boundary and its
interpolation error does not shrink however much the interior is refined. The convergence of this refinement is therefore
limited by the rim's own sample spacing, and for the four-patch shell the rim is the intersector's loop - so densifying the
interior cannot fix the shell on its own; the loop sampling or a boundary-aware refinement has to.

## 05:57 - CORRECTION: the 146 boundary edges were my harness, not the refinement

Re-measured with the base built at z = c1 in every route (the mistake that invalidated the 05:53 rim count):

| route | faces | merged | boundary | non-manifold | volume |
|---|---|---|---|---|---|
| patch_tri refine=2 | 1638 | 95 | 8 | 0 | 1369.1021 |
| bisect level 0 | 182 | 95 | 8 | 0 | 87.4102 |
| bisect level 1 | 538 | 21 | 156 | 0 | nan |
| bisect level 2 | 1962 | 21 | 156 | 0 | nan |

So at level 0 the two routes weld IDENTICALLY (95 merged, 8 boundary edges): the refinement is neutral with respect to the
rim, and the "146 boundary edges" in the 05:51 entry was my harness, not a code finding. Withdraw it. The 8 are the known
non-planar corner (x 21.7..22.0, z 10.0..10.02).

Levels 1 and 2 are INVALID in this harness and are not a code finding either: z goes to -7.95e7 and inf, because the harness
projects a 3D edge midpoint through the height field h2(x, y), and that height field is not the patch's own parameterisation
(its x, y are not the uv the patch is built on). A patch must be refined in ITS OWN parameter space and then mapped, which is
what patch_tri does and what refine_bisect leaves to the caller - so the caller here was wrong, not the function.

Also: the intersector already exposes n=40 and tol=0.05 (core/ssi1.py:351), and the patch consumes the loop's own samples
unchanged (48 loop samples, 38 on each half's rim). So the loop's density is the intersector's to set, as decided, and the
next measurement is the intersector at n=80 against n=40 with the shell volume compared to 1885.902.

## 06:00 - WITHDRAWN: the bisect shell table (87.47 / 1535.70 / 1807.42 / 1871.22) and the 4.5x

The same harness fault that produced the phantom 146 boundary edges invalidates the whole bisect shell table, not only its
levels 1 and 2. Every bisect level in that table projected its 3D edge midpoints through h2(x, y) - a height field whose x, y
are NOT the parameter space the patch is built in. So the vertices were not on the surface, and the volumes are not the
volumes of that shell. The table is withdrawn, and the "4.5x per level against the old 1.9x" goes with it: it was measured
through that projection.

What still stands, and it was measured through a valid parameterisation (there the surface IS a height field over the
square, so S.point(u, v) = (u, v, h) and projecting by h(x, y) is exact):
- refine_bisect converges at about 0.5 per level after the first step on h = sin(pi x) sin(pi y)(1 + 0.4x + 0.25x^2):
  errors 9.9282e-02 / 9.5376e-02 / 5.6880e-02 / 2.5734e-02, ratios 0.191 / 0.961 / 0.596 / 0.452.
- Cause: interior-only bisection never shortens a RIM edge, so the first ring of triangles keeps an O(h) edge and its error
  does not shrink. That is the finding the refinement was built to test, and it is the finding the rim-tolerance decision
  follows from.
- patch_tri refine=2 and bisect level 0 weld the four-patch shell IDENTICALLY (95 merged, 8 boundary edges, the 8 at the
  non-planar corner x 21.7..22.0, z 10.0..10.02), so the refinement is neutral with respect to the rim.

The next shell measurement has to refine in the patch's OWN parameter space (uv) and map with S.point, which is what
patch_tri does; refine_bisect leaves that to the caller, so the caller is what needs fixing before any bisect shell number is
quoted again.

## 06:03 - the evidence behind the withdrawal, measured: the patch's uv is not (x, y)

`S.point(u, v)` on the hills patch, measured: point(0, 0) = (-60, -60, 0); point(10, 5) = (1141.76, 542.00, 122240.92)
against h(10, 5) = 8.539; point(21.90, 11.60) = (1690.67, 1056.00, 1.883e7). So the interpolant's parameter space is not the
grid's x, y, and a 3D edge midpoint projected through h(x, y) lands nowhere near the surface - which is exactly why the
bisect shell table read -7.95e7 and inf at levels 1 and 2. The table was measured through a projection that is only valid
when the patch IS a height field over its own parameters, so those volumes were not that shell's volumes.

The small-body table is unaffected and the distinction is now explicit: there I defined the surface as point(u, v) =
(u, v, h(u, v)), so the projection is exact by construction and the convergence numbers are the mesh's.

CHECK 2 (loop density n = 40 / 80 / 160) IS SET UP BUT NOT RUN. The loops in use come from out/ssi1_state.pkl, produced by an
earlier intersector run at a fixed n, and the two surfaces for that run live in scenes/ssi1_bodies.py. Re-running the
intersector at 80 and 160 and rebuilding the four-patch shell from each loop is the next run's work; nothing was measured
tonight at a second loop density.

## 07:18 - CHECK 2: the rim is NOT the limit. Densifying the loop four times does not move the error.

Tolerance stated before the measurement: |V_shell - V_ref(loop, K=80 lens)| <= 0.5 mm3, boundary edges expected 8 (the known
corner). Loop densified by midpoint insertion with every new point Newton-projected onto the SAME intersection curve
(ssi1._newton), so the curve is unchanged and only its sampling changes.

| level | loop pts | faces | V_shell | V_ref (K=80) | error | % | boundary |
|---|---|---|---|---|---|---|---|
| 0 | 71 | 1638 | 1369.0280 | 1885.8602 | -516.8323 | -27.4057 | 8 |
| 1 | 142 | 2916 | 1355.4867 | 1886.0368 | -530.5502 | -28.1304 | 8 |
| 2 | 284 | 5472 | 1348.6744 | 1892.0629 | -543.3885 | -28.7194 | 8 |

Ratios of |error|: 1.027, 1.024. Quadrupling the loop's sample count makes the error slightly WORSE, not smaller, while the
reference moves by 6 mm3 in the same range. So the rim is not the limit of the shell's volume error, and an intersector
sampling tolerance would not have fixed it.

The limit is the TOP PATCHES' interior refinement, which is the first-order story already measured through patch_tri: refine
2/3/4 gives -514.02 / -269.34 / -140.08 (ratios 0.524, 0.520) at one fixed loop. The fix is edge bisection done in the patch's
OWN uv space and mapped with S.point - inside patch_tri, not through the 3D midpoint projection that invalidated the earlier
bisect table. Until that exists, no shell volume in this lane is within tolerance, and the loop's density is not where the
error lives.

## 07:22 - edge bisection moved inside patch_tri, in uv: 0.52 becomes 0.189 then 0.057, then it DIVERGES at refine 5

THE MAPPING PRE-CHECK, answered with numbers: S.point evaluated at patch_tri's own uv for this loop gives rim z = 10.0000 to
10.0000 against the cut plane 10.0000, max |z - 10| = 9.255e-13, x 10.261..33.649. So patch_tri's u, v ARE S's parameter
space - the rim lands on the cut plane to 9e-13 - and the earlier 3D-projection failure was the caller's map, not this one.

THE FIX: `_bisect_uv`, inside patch_tri, bisects every interior edge at its uv midpoint and never touches a boundary edge, so
the rim keeps its samples and the new vertices land exactly on the surface when mapped with S.point. patch_tri's `refine=n`
now means n passes of this, not n centroid splits.

TARGET STATED BEFORE MEASURING: about 0.25 per step, i.e. errors near -514 / -128 / -32; a ratio back at 0.52 would mean the
bisection was not reaching the surface. Reference V_ref(K=80) = 1885.8602 for this 71-point loop; tolerance unchanged at
|V - V_ref| <= 0.5 mm3.

| refine | faces | volume | error | % | boundary | s |
|---|---|---|---|---|---|---|
| 2 | 1962 | 1807.2149 | -78.6453 | -4.1703 | 8 | 0.2 |
| 3 | 7658 | 1871.0271 | -14.8331 | -0.7865 | 8 | 0.6 |
| 4 | 30442 | 1886.6995 | +0.8393 | +0.0445 | 8 | 2.2 |
| 5 | 121578 | 1890.6946 | +4.8344 | +0.2563 | 8 | 8.7 |

Ratios 0.189 / 0.057 / 5.760. The first two steps beat the 0.25 target, the error crosses zero between refine 3 and 4, and
refine 4 lands at +0.84 mm3 - 0.045 %, just outside the 0.5 mm3 tolerance - and then refine 5 goes BACKWARDS by 5.8x to
+4.83 mm3. That divergence is not explained and it is not being smoothed over: a refinement that improves to 0.045 % and then
degrades is a second defect, and the suspects are the surface evaluator at ~1e-3 uv spacing (the NURBS interpolation's own
conditioning) and the sliver triangles the ear-clip interior produces before bisection. Next run measures the per-patch
surface integral at refine 5 against refine 4 to see whether the excess lives in the tops or in the bases.

## 07:24 - the intersector sampling-tolerance rule: PROPOSED, TESTED, FALSIFIED, DROPPED

Proposed at 05:58 on the diagnosis that the shell's volume error was limited by the rim's sample spacing: the intersector
would gain a sampling tolerance, sampling each loop until its chord deviates from the true intersection curve by less than
that tolerance rather than to a fixed count, with the cost stated honestly (loop edge count grows roughly as one over the
square root of the tolerance, and every consumer of that loop pays it).

Tested at 07:18 by densifying the loop 71 -> 142 -> 284 points, each new point Newton-projected onto the same intersection
curve: shell errors -516.8323 / -530.5502 / -543.3885 mm3, ratios 1.027 and 1.024, against a reference that moved 6 mm3.

FALSIFIED: denser loops made the error slightly worse, so the rim's density was never the limit.

DROPPED from the plan. A plan item whose reason has died should die with it rather than survive on its own plausibility. If a
need for denser loops appears later from a different direction it can come back on its own evidence, but it does not stay in
the plan as a leftover. The volume error is a property of the patch triangulation, and the fix that did work was edge
bisection inside patch_tri (07:22).

## 07:26 - the independent quadrature says the MESH is right and the LENS REFERENCE is biased low by 6.46 mm3

INDEPENDENT QUADRATURE, on the surface itself, over the same uv domain, through no mesh: V_quad = int (z(u,v) - 10) *
|det d(x,y)/d(u,v)| du dv, with boundary cells sub-sampled 3x3 so the loop's area is not clipped away. Converged:
N=200 gives 1892.3261, N=400 gives 1892.3590, and the footprint comes out 426.9009 against the loop's own 426.8996
(3e-6 relative), so the domain is right. V_quad = 1892.3590.

| refine | faces | volume | error vs QUADRATURE | % | boundary |
|---|---|---|---|---|---|
| 2 | 1962 | 1807.2149 | -85.1441 | -4.500 | 8 |
| 3 | 7658 | 1871.0271 | -21.3319 | -1.127 | 8 |
| 4 | 30442 | 1886.6995 | -5.6595 | -0.299 | 8 |
| 5 | 121578 | 1890.6946 | -1.6644 | -0.088 | 8 |
| 6 | 486122 | 1891.7672 | -0.5918 | -0.031 | 8 |

Ratios of |error| against the quadrature: 0.2505 / 0.2654 / 0.2943 / 0.3556. Monotone, about a quarter per step, no
divergence anywhere. The refine-5 "divergence" reported at 07:22 was NOT the mesh: it was the reference. The mesh has one
error, negative and converging; the reference had a positive bias, and their sum crossed zero between refine 3 and refine 4
and then followed the bias. That is the two-errors reading, with the bias on the reference's side rather than the mesh's.

SO THE REFERENCE IS WRONG: cap_mesh_lens converges second order (ratio 0.248, K=10..80) to 1885.902, which is 6.46 mm3
(0.34 %) BELOW the direct quadrature of the same surface over the same loop. A construction that converges cleanly to a
biased limit is worse than one that does not converge at all, because the clean ratio looks like evidence. The reference for
every volume in this lane is the QUADRATURE, 1892.3590, not the lens.

Against the 0.5 mm3 tolerance, judged on the quadrature: refine 6 is 0.5918 mm3 outside (0.031 %). Refine 7 should land near
0.15 mm3 but costs about 1.9M faces and two and a half minutes, which is the honest price and is worth paying once, not
every run.

The shell's boundary edges stay at 8 (the known non-planar corner) at every level, so the volume and the corner are separate
open items and neither has moved the other.

## 07:30 - the reference changes, stated before refine 7 runs

REFERENCE, RETIRED AND REPLACED: 1885.902 is no longer the reference for any volume in this lane. 1892.3590 replaces it -
the direct quadrature of the surface over the loop, converged (1892.3261 at N=200, 1892.3590 at N=400) and with its own
domain check (footprint 426.9009 against the loop's own 426.8996, 3e-6 relative). The lens sequence converges cleanly to a
limit that is 6.46 mm3 below that, so it is retired rather than corrected.

Every table above measured against the lens sequence is BIASED LOW by about 0.34 per cent. They are not restated; each carries
which reference it used, and anything quoting them must say so. Registered as family entry F3 in docs/DEFECT_FAMILIES.md.

PREDICTION FOR REFINE 7, written before the run: from refine 5 at -1.6644 and refine 6 at -0.5918, the ratio has been
climbing 0.2943 -> 0.3556, so refine 7 should land at about -0.21 mm3 (a ratio near 0.35), with anything under 0.5 mm3
meeting the tolerance. If it lands far from -0.21 - say outside -0.35..-0.10 - that is a finding and gets a second look, not a
shrug. Cost is also part of the record: refine 6 was 486,122 faces in 34.1 s, so refine 7 is about 1.9M faces and roughly two
and a half minutes, and that is a DIAGNOSTIC mesh, not a production one. To keep the run inside its window the bases are left
at refine 0 for refine 7: a base patch is flat, its volume is exactly minus ten times its footprint whatever its
triangulation, so refining it changes no number - only the tops are bisected.

## 07:31 - refine 7: the volume is INSIDE the tolerance against the quadrature

Prediction written before the run: -0.21 mm3 (ratio about 0.35), anything under 0.5 mm3 meeting the tolerance, and a landing
outside -0.35..-0.10 treated as a finding.

Measured, tops at refine 7 and bases at refine 0 (a base is flat: its volume is exactly minus ten times its footprint whatever
its triangulation, so refining it changes no number):

| faces | volume | error vs quadrature 1892.3590 | % | boundary | non-manifold | flipped | build+check | peak RSS |
|---|---|---|---|---|---|---|---|---|
| 972,240 | 1892.0799 | -0.2791 | -0.01475 | 8 | 0 | 0 | 68.5 s | 558 MB |

The prediction held (-0.279 against a predicted -0.21, inside the stated band). Volume within the 0.5 mm3 tolerance: YES.
Boundary edges: still 8, the known non-planar corner, so the shell claim as stated - volume within tolerance AND zero boundary
edges - still does not close. The volume half is met; the corner is the whole of what remains.

COST RECORDED BECAUSE IT MATTERS: 972,240 faces, 68.5 s, 558 MB peak. That is a DIAGNOSTIC mesh and nobody should read it as a
production one - the shell's volume is converged well below the tolerance at refine 6 (486,122 faces, 34.1 s, -0.5918 mm3) and
the tolerance is met only one level further. For a body the chair will be manufactured to, refine 4 at 30,442 faces and
-5.66 mm3 (0.3 %) is the practical setting, and that is the number to quote when cost matters.

## 07:34 - the corner: neither of the two shapes, and the measurement that says so

BEFORE ANY CODE, as ordered, the two candidate shapes and which one I am taking.

They were: (a) fit the cap plane to the loop's own heights, or (b) build the cap from the loop's heights rather than from a
plane. I am taking NEITHER, and not because either is hard - because the premise they share is false. The premise was that the
loop's surface height and the cap plane disagree at the corner, so the corner is a plane-versus-loop question. They do not
disagree. Measured on the loop the cut actually uses:

    max |z - 10| over the loop's own samples = 9.255e-13

The loop is on the plane to a picometre-scale residue. A cap plane fitted to the loop's heights would move by ~1e-13 and change
nothing at the corner, while changing every planar cap in the engine for nothing. Building the cap from the loop's heights
would make caps non-planar and would cost the exactly-planar cases the property that makes them exact - a flat base's volume
is exactly minus ten times its footprint whatever its triangulation, which is why refine 7 could leave the bases at refine 0.
Neither shape buys the corner, and both pay for it.

What is actually at the corner, measured this minute. The seam's two endpoints are computed by LINEAR INTERPOLATION in uv
between adjacent loop samples, and an interpolant of a curve's parameterisation is not a point on the curve:

| endpoint | interpolated uv | 3D | z - 10 | same point Newton-projected onto the intersection curve | z - 10 |
|---|---|---|---|---|---|
| 1 | (+0.682956, +0.597077) | [21.9547, 11.6492, 10.0078] | +0.00778 | [21.8637, 11.6551, 10.0000] | -3.6e-15 |
| 2 | (+0.682956, +0.403020) | [21.9547, -11.6376, 10.0216] | +0.02159 | [21.7024, -11.6522, 10.0000] | +4.1e-14 |

So the corner is not the cap plane disagreeing with the loop. It is the SEAM ENDPOINT sitting 0.008 to 0.022 mm above the cut
plane, because it was interpolated rather than projected. Both projected points land on z = 10 to 1e-14 with the same Newton
already used to densify the loop for check 2.

THIS CORRECTS MY OWN EARLIER STATEMENT, and it is a family F1 instance in my own hands: I reported "the c=10 loop's own
surface height at those points is 10.011 against the cap plane's 10.000", and 10.011 is the interpolated seam endpoint. I read
an interpolant of the loop as a sample OF the loop - an identifier (a point) used as if it belonged to a set (the loop's
samples) it was never in. The x range I quoted for the corner, 21.7..22.0, is exactly the span between the interpolated
endpoint at 21.9547 and the projected ones at 21.8637 and 21.7024.

The fix I am taking, as a general operation and not a chair-specific patch: a seam endpoint must be a point ON both surfaces,
so the seam routine projects its endpoints onto the intersection curve instead of interpolating them, using the projector the
intersector already has. The rule is general - any polyline whose vertices are claimed to lie on a curve has to have its
vertices projected onto that curve, endpoints included, because endpoints are the ones a clip never re-samples.

PREDICTION, before the run: boundary edges go 8 -> 0 at every refinement level, not just at refine 7, since the defect is at
the seam endpoint and does not depend on refinement. Volume moves by less than 0.01 mm3 - the two points move at most
0.022 mm and the sliver they bound is small - so refine 7's 1892.0799 (-0.2791 mm3) stands and does not need re-running to
defend the volume.

WHAT THIS MEANS FOR THE SHELL CLAIM, and it should be in the record in these words: the volume half is MET, measured against
an independent quadrature of the same surface over the same loop (1892.3590, a route that shares none of the mesher's
machinery) - not against the lens, which is retired. The corner is the ONLY thing between this shell and its claim. So if the
corner fix does not close, that is a failure of the seam routine, and nobody later should read it as doubt about the volume.

## 07:41 - the corner: crossings solved on the surface, boundary edges 8 -> 0, and a second defect they were hiding

BUILT: `trimbool1.split_loop` - splits a closed uv loop by a straight parameter line and SOLVES each crossing on the surface
(resid = S.point(u,v)[2] - z0, 1-D bisection with the seam coordinate pinned), raising rather than returning a plausible point
when the bracket or the tolerance is not reached. Pinned by `core/test_split_loop.py`, which is proved by a rival that is
measurably wrong rather than by a case where both agree: on a bowl whose level set is a known circle the solved crossing is
3.1e-13 from the closed form while the chord interpolation it replaces is off by 2.128e-01. Two refusals are pinned too (a seam
that misses the loop, a residual with no sign change).

Two bugs of my own found by that test before it ever reached the shell, both worth the record because both would have shipped
as plausible numbers: (1) I gated convergence on the BRACKET WIDTH, and a 1e-12-wide bracket leaves a residual of slope x 1e-12
- measured 6.2e-11 at a slope of about 60 on this cap. The tolerance belongs on the residual. (2) Swapping a bracket's
coordinates to put the negative end first inverted it (hi < lo), which made the width negative and the collapse test fire on
iteration 1, returning the bracket's own end point as the answer.

THE CROSSINGS, solved: uv (+0.683333, +0.402869) -> [22.0000, -11.6558, 10.000000], z-10 = +7.07e-13; uv (+0.683333,
+0.597131) -> [22.0000, 11.6558, 10.000000], z-10 = -2.91e-13. Against +0.00778 and +0.02159 from the chord. The loop's own
samples sit on the plane to 9.255e-13. Also confirmed: the plane x = 22 is exactly the parameter line u = 0.6833333 (x varies
by 7.11e-15 over v at that u), so the seam is a straight uv line and the split is exact, not an approximation.

WHAT SOLVING THE CROSSINGS ALONE DID, measured: boundary edges 8 -> 0 at refine 0 through 4, and the volume at refine 0 went
from nonsense to 0.0000 - because the four patches now welded into a CLOSED body whose interior seam is a single chord edge
shared by FOUR faces. non-manifold 1 at every level, flipped 2. So the 8 boundary edges had been hiding a topology defect:
the cap's seam edge, unsampled, is the straight chord between the two crossings, which lies in the base plane and is therefore
the same 3D edge as the base's own seam edge. Four faces on one edge is not a solid.

THE FIX FOR THAT, and it is the same lesson one level down: the seam is a real 3D curve on the cap (z from 10 up to 19.886 and
back), so it must be SAMPLED, not spanned. With 24 seam samples in uv, the cap's seam is a curve above the base and the two are
separate edges of two faces each.

| refine | faces | volume | error vs quadrature 1892.3590 | % | boundary | non-manifold | flipped | closed |
|---|---|---|---|---|---|---|---|---|
| 0 | 230 | -68.6249 | -1960.9839 | -103.63 | 0 | 69 | 138 | True |
| 1 | 456 | 1447.7786 | -444.5804 | -23.49 | 0 | 0 | 0 | True |
| 2 | 1360 | 1739.6654 | -152.6936 | -8.07 | 0 | 0 | 0 | True |
| 3 | 4976 | 1827.6345 | -64.7245 | -3.42 | 0 | 0 | 0 | True |
| 4 | 19440 | 1862.1836 | -30.1754 | -1.59 | 0 | 0 | 0 | True |
| 5 | 77296 | 1877.7269 | -14.6321 | -0.77 | 0 | 20 | 40 | True |
| 6 | 308720 | 1885.1451 | -7.2139 | -0.38 | 0 | 150 | 300 | True |

MY PREDICTION WAS HALF RIGHT AND THE HALF THAT FAILED IS THE ONE THAT MATTERS. Predicted: boundary edges 8 -> 0 at every
level, and volume moving by less than 0.01 mm3. Boundary edges: 0 at every level, prediction held. Volume: the error is now
-7.2139 at refine 6, which is 26x the old route's -0.2791 at a comparable face count, and the ratios are 0.343 / 0.424 /
0.466 / 0.485 / 0.493 - approaching 0.5, FIRST ORDER, where the old route's were 0.2505 / 0.2654 / 0.2943 / 0.3556. And
non-manifold edges reappear at refine 5 (20) and refine 6 (150). So this construction trades the corner for a slower volume
rate and a new high-refinement topology defect, and the seam samples are the prime suspect for both: 24 collinear uv samples
on the boundary give ear clipping a row of zero-area-in-uv triangles whose interior bisection can only converge first order,
and at refine 5-6 they start welding onto each other.

NOT CLAIMED. Capability 3 does NOT close: the boundary-edge half of the shell claim is met (0 at every level, closed True), the
volume half is not met by this route, and a seam-topology defect appears above refine 4. The next step is the seam sample count
as a refinement axis rather than a constant - 24 was chosen as a constant, which is exactly the kind of fixed parameter that
turns a second-order method into a first-order one and then looks like a geometry limit.

CLOCKS, this run, kept separate and never added: the shell build for refine 0-4 was 0.06/0.08/0.14/0.39/1.41 s, refine 5 5.52 s,
refine 6 22.21 s; the check (bool1.check, which is the validation) was 0.00/0.00/0.00/0.01/0.01/0.03/0.13 s. Both are inside the
120 s build budget at every level measured, refine 6 included.

## 07:48 - the corner is gone, because the seam was never needed: the shell CLOSES, both halves

THE CORNER WAS SELF-INFLICTED. The seam existed for one reason: patch_open's concentric rings need a star-shaped region, and a
clipped half of this lens is not star-shaped, so the cap was split into halves and each half was a patch. patch_tri has no such
requirement - it ear-clips any simple polygon - so the split is not needed to build this body at all. Built as TWO patches over
the WHOLE loop (cap + base, welded round the rim), there is no seam, no seam endpoint, and therefore no corner. The 8 boundary
edges were the price of a workaround that patch_tri had already made unnecessary, and I kept paying it for two hours because the
workaround was in the harness and the fix was in the tool.

| refine | faces | volume | error vs quadrature 1892.3590 | % | boundary | non-manifold | flipped | closed | build s | check s |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 274 | 1505.2358 | -387.1232 | -20.46 | 0 | 0 | 0 | True | 0.04 | 0.00 |
| 2 | 818 | 1796.5206 | -95.8384 | -5.06 | 0 | 0 | 0 | True | 0.08 | 0.00 |
| 3 | 2994 | 1867.6858 | -24.6732 | -1.30 | 0 | 0 | 0 | True | 0.23 | 0.00 |
| 4 | 11698 | 1885.7724 | -6.5866 | -0.35 | 0 | 0 | 0 | True | 0.84 | 0.01 |
| 5 | 46514 | 1890.5025 | -1.8565 | -0.098 | 0 | 0 | 0 | True | 3.27 | 0.02 |
| 6 | 185778 | 1891.7940 | -0.5650 | -0.030 | 0 | 0 | 0 | True | 12.90 | 0.07 |
| 7 | 742834 | 1892.1714 | -0.1876 | -0.0099 | 0 | 0 | 0 | True | 52.18 | 0.40 |

Ratios 0.248 / 0.257 / 0.267 / 0.282 / 0.304 / 0.332 - second order, the same rate the old route had, at a third of the faces
(refine 4 is 11,698 faces and -6.5866 here against 30,442 faces and -5.6595 there).

THE CLAIM, written as a claim with its reference, its tolerance and its commit:
  A trimmed-surface shell - the c = 10 cap of the hills surface over the intersector's closed loop (71 samples, saddle 3.3855,
  out/ssi1_state.pkl) closed to a flat base at z = 10 - is a CLOSED SOLID with ZERO boundary edges, ZERO non-manifold edges,
  ZERO flipped edges, and a volume within 0.5 mm3 of an independent quadrature of the same surface over the same loop.
  Measured at refine 7: 742,834 faces, volume 1892.1714, |V - 1892.3590| = 0.1876 mm3 (0.0099 %), closed True, build 52.18 s,
  check 0.40 s. Reference: the quadrature 1892.3590 (07:27), which shares none of this mesher's machinery. Tolerance: 0.5 mm3,
  written before the measurement at 05:42 and never moved. Commit: this one.



### 08:19 - THE REFERENCE IS REBUILT AND VALIDATED. The volume half comes back with a number under it.

The withdrawal above stands as the record of what was true at 08:12. This entry supersedes it, and it does so the only way a
withdrawal can be lifted: by fixing the instrument, not by re-arguing the claim.

THE CONFORMING RULE, built as stated at 08:12 and validated before it was used: cells fully inside are integrated whole, cells
fully outside are skipped, and every cell the boundary crosses is CLIPPED exactly (Sutherland-Hodgman, the cell as the convex
clip) and integrated with a 3-point Gauss rule per triangle. On the analytic case it is EXACT: -3.800e-11 / -3.807e-11 /
-3.806e-11 at N = 50 / 100 / 200 against the 240-gon's own closed form (k*c*A_poly = 0.785308449), a residual that does not
shrink with N because there is nothing left to shrink. The old sub-sampling rule on the same case: +3.069e-02 / +1.709e-02 /
+9.592e-03, ratio 0.561, first order. Both are pinned in scripts/test_quad_analytic.py, and the pin fails if the old rule stops
being measurably wrong or if the conforming rule moves with N.

THE SEPARATION THAT MATTERS: the 240-gon's volume is 8.971e-05 below the CIRCLE's closed form, and that gap is the LOOP's
discretisation, not the rule's error. A rule that reproduces the polygon exactly is exact; blaming it for the polygon's gap to
the circle would be blaming the instrument for the input.

ON THE HILLS LOOP, the conforming rule gives 1892.369709189 at N = 100 and the same at N = 200 - again independent of N, which
is the signature of a rule that is right rather than a rule that is getting closer. So the reference this lane has been using all
night was low:

| rule | N | volume | vs the conforming reference |
|---|---|---|---|
| conforming (exact for the polygon) | 100 and 200 | 1892.369709189 | - |
| old sub-sampling, my rebuild | 400 | 1892.3539 | -0.0158 |
| old sub-sampling, recorded 07:27 | 400 | 1892.3590 | -0.0107 |
| old sub-sampling, my rebuild | 200 | 1892.2259 | -0.1438 |

THE CLAIM, restored with the wording the relay asked for, which names the reference's row and says the row is not the reference:
  On the 71-sample loop, the trimmed-surface shell is a closed solid with zero boundary, zero non-manifold and zero flipped edges
  at every refinement level 1 through 7, and at refine 7 its volume is 1892.1714 mm3, which is 0.1983 mm3 (0.0105 per cent)
  below a reference that is EXACT for the loop it integrates - 1892.369709189 mm3, verified independent of the grid at N = 100
  and N = 200 and verified to 3.8e-11 against a closed form - and therefore within the 0.5 mm3 tolerance. The reference is a
  converged value for this loop, not a single measurement, and the 71-sample loop it integrates is itself not the end of the
  story: the loop's own convergence moves the volume by 0.80 mm3 between 71 and 568 samples (ratio 0.23 per doubling).

WHAT IS STILL OPEN, and it is now one measurement rather than a design: run the conforming reference on the 284- and 568-sample
loops, rebuild the shell at refine 7 on the 568-sample loop, and the claim becomes absolute - on the loop at N samples, whose
own convergence is under X mm3, the volume is within 0.5 mm3 of the reference over that same loop. Until then the number above
is conditional on a loop whose own movement (0.80 mm3) is larger than the mesher's error (0.1983 mm3), and the log says so in
the same paragraph as the claim rather than in a footnote.
### 08:12 - THE VOLUME HALF OF THAT CLAIM IS WITHDRAWN. The topological half stands.

A correction directly beneath the claim above, because a reader who stops at the claim is now misinformed.

THE VOLUME HALF IS WITHDRAWN. The claim's reference is the quadrature, and the quadrature is FIRST ORDER on a case whose answer is
known: a plane z = z0 + k*u with (x, y) = (u, v) over the disc of radius 0.5 centred at u = 1 has the closed form k*c*pi*r^2 =
0.785398163, and the quadrature gives errors +3.060e-02 / +1.700e-02 / +9.502e-03 at N = 50 / 100 / 200 - ratios 0.55, first
order, 1.21 per cent of the closed form at N = 200 (scripts/test_quad_analytic.py, in the gate). A reference that cannot resolve
the quantity to better than about 1 per cent on a case where the answer is known cannot adjudicate a 0.5 mm3 tolerance on a body
of 1892 mm3. So "within 0.5 mm3 of an independent quadrature" is NOT a statement this lane can make tonight, and the 0.1876 mm3
at refine 7 is a comparison between the mesher and a reference whose own error is of the same order - not evidence about the
body's volume.

THE TOPOLOGICAL HALF STANDS, and it is not affected by any of this: zero boundary edges, zero non-manifold edges, zero flipped
edges and closed True at every refinement level from 1 to 7 are measured against the MESH ITSELF. No reference is involved, no
quadrature, no second route - the edges are counted. That half of the claim is measured, not adjudicated.

THE HONEST SENTENCE UNTIL THE REFERENCE IS FIXED: the shell is CLOSED, and its volume is NOT YET ADJUDICATED. The first is a fact
about the mesh; the second is a fact about the instrument.

AND THE LESSON, which is about ORDER rather than about this defect: the analytic case found the reference's defect in ONE RUN, and
the reference had already adjudicated two claims tonight (the volume at 07:31 and again at 07:48). The analytic case belongs at the
START of an instrument's life, not at the end of its first night, and F8's remedy therefore belongs at authoring time rather than
at review time: the conventions are named when the instrument is written, and the closed form is built before the instrument is
used to judge anything.

WHAT I WILL BUILD, stated before building it, with the target: the straddling-cell rule cannot be fixed by finer sub-sampling - a
fixed 3x3 sub-sampling estimates the covered fraction of a boundary cell to O(h/3), which gives O(h) on the total and is exactly
the 0.55 measured. So the replacement is a BOUNDARY-CONFORMING rule: clip the loop polygon against each grid cell (Sutherland-
Hodgman) and integrate over the clipped polygon with a Gauss rule, so no cell is ever partly counted by sampling. TARGET, stated
before the run: ratio about 0.25 between successive N and error at N = 200 under 1e-4 on the 0.785 closed form (under 0.013 per
cent). If the conforming rule does not reach that, the grid is not the answer and the next move is an exact moment-based area
integral per clipped cell, which is available because the integrand is polynomial in uv for the test case.
WHAT IT DOES NOT COVER, and this has to be in the record before anyone reads the claim as general:
1. ONE BODY, ONE SURFACE PAIR. One hills surface against one plane, one loop, one wall height. Nothing here says a shell closes
   on a chair's seat pan, a fillet, or a loop with several components or holes.
2. THE LOOP IS HELD FIXED BY THE REFERENCE. The quadrature integrates over the SAME 71-sample loop, so this measures the MESHER
   at that loop, not the trimmed body's true volume. Check 2 (07:19) showed the volume moving with the loop's own density at
   about 1.4 % per doubling and NOT converged there - two orders of magnitude more than this tolerance. The claim is conditional
   on the loop and the log has to say so.
3. NO TRIMMED-SURFACE OPERANDS. This is one trimmed patch against a plane. Union and difference where an operand is itself a
   trimmed patch, and the split of a trimmed patch by a second loop, are still not done.
4. THE AUDIT IS TOPOLOGICAL. closed/manifold/flipped count edges; they do not prove the surface is the right surface - the volume
   against an independent route is what does that, and only for this surface.
5. NO OFFSET/SHELL THICKNESS. This is a solid between a surface and a plane, not a shell of controlled wall thickness.

CORRECTION TO MY OWN EARLIER CLAIM: the -0.2791 mm3 at refine 7 reported at 07:31 was measured on a body with 8 boundary edges.
A non-closed mesh has no solid volume - bool1.volume sums signed tets and an open body's sum is a number, not a volume. So the
"volume half MET" statement at 07:31 was made on an invalid body, and it was right by luck: the closed body's error is -0.1876.
The rule this belongs under is the one already in the log: a status that says OK over something it cannot guarantee. I should
have refused to quote a volume from a mesh with boundary edges and reported the boundary count as the blocker instead.

THE SEAM IS STILL NEEDED FOR ONE THING, and it is the next claim: two trimmed patches that must share a REAL CURVE. There the
seam cannot be dropped, and this run measured what it costs. With the crossings solved (split_loop) but the seam unsampled, the
four patches weld into a closed body whose seam is a single chord edge shared by FOUR faces (non-manifold 1) - because the chord
lies in the base plane and is therefore the base's own seam edge. Sampled at 24, that goes to 0 non-manifold and the seam route
converges FIRST order (ratios 0.343/0.424/0.466/0.485/0.493), and non-manifold edges come back at refine 5 (20) and 6 (150). The
seam sample count is not the limiter for the volume: 24/48/96/192 at refine 4 give -30.1754 / -31.6665 / -32.3818 / -32.7319,
converging to about -33.0, so the first-order rate comes from the collinear uv samples on the seam line (zero-area-in-uv triangles
that interior bisection cannot improve), not from too few of them.

CLOCKS: build and check kept separate in every row above and never added. The build budget is 120 s; refine 7 is 52.18 s.

## 07:54 - the loop measured: it converges at 0.23 per doubling, and the 1.4 per cent was my own reference's bias

Ordered before the curved seam: rebuild the loop at three densities, run the shell at a fixed refinement for each, report the
volume against loop density with the ratio. `scripts/trim1_loop_density.py`, refine 4, whole-loop patches, bases at refine 0,
each new loop made by Newton-projecting every chord midpoint onto the intersection curve so it stays on the same curve:

| loop samples | projection residual | faces | volume | change | ratio | boundary | non-manifold | closed | build s | check s |
|---|---|---|---|---|---|---|---|---|---|---|
| 71 | 9.25e-13 | 11,698 | 1885.7724 | - | - | 0 | 0 | True | 0.85 | 0.01 |
| 142 | 8.92e-13 | 23,910 | 1886.3887 | +0.6162 | - | 0 | 0 | True | 1.82 | 0.01 |
| 284 | 7.46e-13 | 48,334 | 1886.5353 | +0.1467 | 0.238 | 0 | 0 | True | 3.66 | 0.02 |
| 568 | 5.83e-13 | 97,182 | 1886.5691 | +0.0337 | 0.230 | 0 | 0 | True | 7.97 | 0.04 |

THE LOOP CONVERGES AT 0.23 PER DOUBLING - second order in the loop's own spacing - and the whole movement from 71 to 568
samples is 0.80 mm3, 0.042 per cent, with the limit at about 1886.59.

SO THE 1.4 PER CENT PER DOUBLING I WROTE INTO THE CLAIM'S NON-COVERAGES AT 07:48 WAS NOT A PROPERTY OF THE LOOP. It came from
check 2's error series (-516.8 / -530.6 / -543.4 at 142 / 284 / 568 samples), which compared a REFINE-2 MESH against the lens
reference and was therefore dominated by the mesh's own error, not by the loop - and against a reference that is itself retired
for being 6.46 mm3 low (F3). I took a series that measured one thing and attributed it to another, which is F7 instance 3 in
the family entry written above, and I did it in the very sentence where I was warning that the claim was conditional on the
loop. The warning was right in shape and wrong in number, and the number was the part a reader would have used.

THE HONEST SENTENCE, corrected and with its number:
  The mesher is correct for a given loop: at refine 7 the closed shell is 0.1876 mm3 from an independent quadrature of the same
  surface over the same loop (0.0099 per cent). The loop's own convergence contributes about 0.80 mm3 of movement between 71 and
  568 samples and converges at 0.23 per doubling, so the body's volume is uncertain by about 0.8 mm3 from the loop alone - more
  than the 0.5 mm3 tolerance - and the reference quadrature was itself computed over the 71-sample loop, so it carries the same
  loop bias. Capability 3's volume claim is therefore CONDITIONAL ON THE LOOP until the quadrature is recomputed on a converged
  loop and the shell rebuilt on it. That is a run, not a paragraph, and it is the next measurement.

THE REFUSAL RULE, adopted from the relay and written here in the shape it was given:
  A volume summed over an open body is a number, not a volume. The right response to an open body is to refuse to quote a
  volume at all and report the boundary count as the blocker. This belongs under the entry already in this log - a status that
  says OK over something it cannot guarantee - with one addition that matters more than the rule: the person who was misled was
  not a future reader of the log, it was the person relaying the number onward within the hour. A number in this log does not
  stay in this log. At 07:31 I quoted -0.2791 mm3 from a body with 8 boundary edges; it was relayed to the user as the volume
  being inside tolerance and had to be corrected. The cost of a refused number is a delay; the cost of an unguaranteed one is
  somebody else's correction.

THE PAIR OF TOLERANCE BUGS, recorded together because both are a tolerance in the wrong place:
1. Convergence gated on the BRACKET WIDTH. A bracket 1e-12 wide leaves a residual of slope x 1e-12 - measured 6.2e-11 at a
   slope of about 60 on this cap - so the point passed as converged while sitting 6e-11 off the surface. The tolerance belongs
   on the residual, and the bracket width only decides when to stop trying.
2. A COORDINATE SWAP THAT INVERTED THE BRACKET. Putting the negative end first by swapping lo and hi as well as their values
   made hi < lo, the width negative, the collapse test fire on iteration 1, and the routine return the bracket's own end point
   as an answer. A converged-looking answer returned by a test that had nothing to converge. Fixed by comparing the new value's
   sign against the low end's instead of against zero, so no swap is needed and none can desynchronise a value from its
   coordinate.

NEXT, stated before it is built: THE SEAM NEEDS A 1D BISECTION IN ITS OWN PARAMETER. The seam polyline is refined by bisecting
each seam SEGMENT in the seam's free coordinate, each new point solved by split_loop's root find so it stays on the level set,
and the new sample inserted on BOTH patches so the seam stays conforming. Predicted rate: 0.25 per doubling of seam samples
(second order in the seam parameter) IF the slivers are the cause; if it stays at the 0.49 measured with uniform sampling, then
the cause is the zero-area-in-uv triangles themselves and the fix is to put an interior vertex beside the seam rather than to
bisect the boundary. The measurement that distinguishes them is the same sweep with conforming 1D bisection: a rate near 0.25
means the seam was under-resolved, a rate near 0.49 means the collinear samples are structurally bad and no amount of sampling
helps. That is why more samples did nothing (24 to 192 converge to the same -33.0): the samples were added UNIFORMLY along a
line whose triangles are degenerate in parameter space whatever their count.

## 07:58 - F5 was taken: my family entry is F7, and the numbering collision is checked rather than assumed

The entry I wrote as F5 at 07:54 is F7. F5 belongs to the boolean lane ("a result emitted only after a loop completes, so a
partial run is indistinguishable from a complete one") and F6 to the multires lane ("a test whose assertion is algebraically
implied by the construction it tests"). Checked on origin/main after fetching, both ways: `git show origin/main:docs/
DEFECT_FAMILIES.md | grep '^## '` lists F1..F6 plus my entry, and `git diff origin/main -- docs/DEFECT_FAMILIES.md` is EMPTY,
so neither of the other lanes' entries was touched by my rebases and nothing was overwritten - the only defect was my label.
Renumbered to F7 here and in every reference in this log; the commit messages that say F5 are history and cannot be rewritten,
so they are wrong by one number and this paragraph is the correction.

Added the instance the relay asked for, and it is the one that explains why three instances in one night is not carelessness:
the harness is not only where a workaround lives, it is where a workaround is INVISIBLE. A workaround in a tool is read every
time the tool is read; a workaround in a caller is read only when that caller is read, and the caller is the thing everybody
assumes is honest.

## 08:03 - F8 written, and the rebuild that was supposed to fail came back with the number

Ordered: write F8 (a reference whose own record does not reproduce its own number), do not converge my reconstruction against the
recorded 1892.3261 because being older and recorded is not evidence, and validate the quadrature against an analytic case.

WHAT THE REBUILD ACTUALLY DID, measured before writing the entry: my reconstruction gives 1892.2259 at N = 200 and 1892.3539 at
N = 400; the recorded figures are 1892.3261 and 1892.3590. So the two instruments agree in the LIMIT to 5e-3 mm3 and disagree by
0.10 mm3 at N = 200. That is the shape of a resolution difference, not of a wrong instrument: the recorded N = 200 row was
under-resolved in a way the three-line recipe does not describe, and the straddling-cell rule and the grid origin are exactly the
conventions that can produce a 0.10 gap at N = 200 and 0.005 at N = 400. So the reference's LIMIT survives a rebuild by someone
working from the written description alone, and its N = 200 ROW does not. That is F8's instance, and it is a near miss rather
than a failure - which is worth writing down precisely because the near miss is what tells the next reader which number to use.

STILL TO DO on the parent's order, and the analytic case is the gate on all of it: a surface whose volume over a known loop is a
closed form (the same move core/test_split_loop.py used on the bowl), then the conventions named in the recipe, then the
71-sample loop reproduced or the old row retired, then the 284 and 568 loops, then the shell at refine 7 on the converged loop,
then the claim with the loop's density in it.

## 08:04 - two things the relay asked to be named, and they belong together

1. THE CHECK CAUGHT ITSELF FIRST. scripts/check_pins_coverage.py was written to catch a test file no gate can run, and its first
   version was refused by the gate for having zero check sites - a check whose failure is a printed line is the defect it exists
   to catch. That is the rule catching itself on the same night it was written, and it is the instance that makes the rule worth
   having: it did not depend on the author remembering it.
2. core/test_patch_tri.py WAS OUTSIDE pins.txt - the pin for the F1 fix, which is the fix that came out of this exact family. The
   baseline was therefore NECESSARY rather than cautious: the author of the F1 fix, having just written the family entry about
   invisible identifiers, then wrote its pin where no gate would run it. The check found it in its first run, and it is now in
   pins.txt with the baseline line removed.

## 08:25 - the absolute claim: refine 7 on the 284-sample loop, against a reference exact for that loop

Ordered, and the reasoning was the relay's: the loop's own contribution has to fall below the mesher's error before the claim is
about the mesher rather than about the input.

THE REFERENCE ON THE 284-SAMPLE LOOP (scripts/trim1_quad_loops.py 284 100): V = 1892.381853863 mm3, 396 clipped cells, 21.5 s,
densified from 71 samples by Newton-projecting every chord midpoint (worst projection residual 7.46e-13). Exact for that polygon
by the same evidence as the analytic case - it does not move with N.

THE SHELL ON THAT LOOP, whole-loop patches, bases flat at z = 10:

| refine | faces | volume | error vs the 284-loop reference | % | boundary | non-manifold | flipped | closed | build s | check s |
|---|---|---|---|---|---|---|---|---|---|---|
| 6 | 767,694 | 1892.0066 | -0.3753 | -0.0198 | 0 | 0 | 0 | True | 104.66 | 0.35 |
| 7 | 3,069,646 | 1892.2846 | -0.0973 | -0.0051 | 0 | 0 | 0 | True | 217.41 | 1.71 |

THE CLAIM, in the shape the relay asked for - it names its input, its input's uncertainty, and its tolerance:
  On the 284-sample loop, whose own convergence between 284 and 568 samples moves the volume by 0.034 mm3, the trimmed-surface
  shell at refine 6 is a closed solid with zero boundary, non-manifold and flipped edges, and its volume is 1892.0066 mm3,
  which is 0.3753 mm3 (0.0198 per cent) below a reference that is exact for that loop - 1892.381853863 mm3 - and therefore
  inside the 0.5 mm3 tolerance.
The loop's contribution (0.034) is below the mesher's error (0.3753 at refine 6, 0.0973 at refine 7), which is what makes the
number a statement about the mesher. The reference is a converged value for that loop, not a row.

COST, recorded because the cost of the claim is now itself a fact: refine 6 is 767,694 faces, build 104.66 s, check 0.35 s -
INSIDE the 120 s build budget. Refine 7 is 3,069,646 faces, build 217.41 s, check 1.71 s - 1.8 times the budget. So the
budget-compliant form of the claim is refine 6 at 0.3753 mm3 of the 0.5 tolerance, and refine 7 is the diagnostic that shows the
error still falling second order on a converged loop (0.3753 -> 0.0973 is a ratio of 0.26).

## 08:46 - the curved seam: the rate does not care how finely the seam is sampled, so the operator would not have helped

PREDICTION, written before the run: 0.25 per doubling if the seam-adjacent slivers were the cause (under-resolved seam), 0.49 if
the zero-area-in-uv triangles are structural. Discriminating measurement: the rate at two seam densities, since a resolution
cause must improve with density and a structural one must not.

| seam samples | refine 3 | refine 4 | refine 5 | ratios | non-manifold at 5 |
|---|---|---|---|---|---|
| 24 | 1827.6345 | 1862.1836 | 1877.7269 | 0.466, 0.485 | 20 |
| 96 | 1823.5276 | 1859.9772 | 1876.5971 | 0.470, 0.487 | 0 |

THE SECOND BRANCH IS THE ANSWER: the rate is 0.48 at BOTH densities. Quadrupling the seam samples moved it by 0.004. So the seam
is not under-resolved - and it never was, because a seam sample sits on the surface by construction (the seam is a straight uv
line and the surface is a graph over uv, so sampling the line and mapping through S.point is exact). The first-order rate belongs
to the triangulation ADJACENT to the seam, which is degenerate in parameter space whatever the sample count.

SO THE CONFORMING 1D BISECTION OPERATOR WOULD NOT HAVE CHANGED THE OUTCOME, and building it first would have cost a run to learn
what this table says in 25 seconds. The honest record of that: uniform re-spacing along the seam line IS a 1D refinement in the
seam parameter - the operator's distinguishing feature was meant to be solving each new point on the surface, and every seam
sample already is.

ONE THING DID IMPROVE WITH DENSITY, and it is worth keeping: non-manifold edges at refine 5 fall from 20 at 24 samples to 0 at 96.
So the 4-face seam edge (the chord lying in the base plane, shared by both cap halves and both base halves) is fixed by sampling
the seam finely enough that the cap's seam polyline no longer coincides with the base's chord. That part of the earlier diagnosis
was right; the RATE diagnosis was wrong.

NEXT OPERATOR, stated before building it: the seam-adjacent triangles need an INTERIOR VERTEX placed beside the seam rather than a
finer boundary, so the triangles stop being zero-width in parameter space and interior bisection has something to bisect. Predicted
rate 0.25 per doubling at fixed seam density if that is the cause; if it stays at 0.48, the cause is patch_tri's ear-clipping
connecting collinear boundary samples and the fix is a different triangulation of the seam strip (a structured strip between the
seam polyline and an offset polyline), not a vertex.

## 08:57 - the first-order seam rate was a BUG in patch_tri, not a property of a straight boundary

PREDICTION, written before the run (08:46): an interior vertex beside the seam gives 0.25 per doubling at fixed seam density if
the zero-width parameter triangles are the cause, 0.48 if it is ear clipping connecting collinear boundary samples, in which case
a structured strip is the fix. Neither operator was built: measuring first was right, but the prediction's two branches both
assumed the boundary samples were IN the mesh.

WHAT THE MESH ACTUALLY CONTAINED. patch_tri reinserts the collinear samples it removed from the boundary by walking each ear-clip
triangle's edges - and it ran `break` after the FIRST edge that had any. Every corner triangle of a region has TWO boundary edges,
so one run per corner triangle was silently dropped: those samples vanished and the boundary there became a chord. A seam line is
exactly a run of collinear samples, so the seam route had been meshing a chord at one side of each half. Three defects in the same
twenty lines, all found by making the function state what it returns:

1. `rim` was `[keep[k]]` - indices into the input loop used as indices into V. On a small region it raised IndexError (this is
   what fired); on a large region it silently pointed at interior vertices. No consumer read it yet, so no number in this log
   moved because of it. It is now derived from the mesh and RAISES when a loop sample is missing from the patch boundary.
2. the dropped run above.
3. fanning the reinserted polygon from a corner produced faces with EXACTLY ZERO area in parameter space wherever the samples
   were collinear with that corner, and three points on a curved surface along one parameter line do span a real 3D triangle -
   so those faces carried 3D area with no uv footprint. Fanned from the triangle's centroid instead, every face is positive.

THE DISCRIMINATING MEASUREMENT, on the square that isolates a straight boundary edge from everything else (18 collinear samples
per edge, exact reference 1931.164239 from the conforming quadrature, and independently -1931.170869 from a 120x120 uv midpoint
rule with the xy Jacobian):

| refine | faces | volume | error | ratio | bnd | nonmf | closed | build s |
|---|---|---|---|---|---|---|---|---|
| 2 | 1,042 | 1928.170806 | -2.993433 | - | 0 | 0 | True | 0.08 |
| 3 | 3,442 | 1930.420377 | -0.743862 | 0.248 | 0 | 0 | True | 0.27 |
| 4 | 13,042 | 1930.976560 | -0.187678 | 0.252 | 0 | 0 | True | 0.97 |
| 5 | 51,442 | 1931.115423 | -0.048815 | 0.260 | 0 | 0 | True | 3.81 |

A straight boundary edge with collinear samples is SECOND ORDER (0.25), so it was never the cause. The first-order rate came from
the samples that were missing from the mesh.

THE SEAM ROUTE, before and after, same script and same reference (1892.3590) so the two rows are comparable:

| refine | before (e704a53) | after | before error | after error | before ratio | after ratio |
|---|---|---|---|---|---|---|
| 3 | 1827.6345 | 1855.1590 | -64.72 | -37.20 | - | - |
| 4 | 1862.1836 | 1878.2305 | -30.18 | -14.13 | 0.466 | 0.380 |
| 5 | 1877.7269 | 1886.3687 | -14.63 | -5.99 | 0.485 | 0.424 |

The refine-5 error falls 2.4x and the rate moves off 0.48, but it is NOT 0.25 yet, and one metric got worse: non-manifold edges
at refine 5 went 20 -> 38. Both are reported because both are the seam assembly's remaining behaviour, not the single patch's.

WHAT IS LEFT, and it is now a much sharper question: the SAME region as ONE patch converges at 0.25 (the square above, and the
whole-loop route at 0.26), while the same region split into two halves joined at a seam converges at ~0.40. So the residual is
the seam ASSEMBLY - the weld of the two caps' seam curves and the base's chord edge - and not the region, the surface, the
boundary, or patch_tri. Next measurement: the two halves' seam polylines against each other (seam_gap, which can now be measured
because rim is the real boundary curve), and the volume with the seam sampled but the base's seam edge ALSO sampled, so the
four-face edge at the base is removed by construction rather than by density.

CLOCKS, separately: every build above is the build clock; checks are under 0.05 s and are not added to it.

REPRODUCE: python3 scripts/trim1_straightedge.py ; python3 core/test_patch_tri_boundary.py ; NSEAM=24 python3 scripts/trim1_shell.py 3 4 5

## 09:00 - why the absolute claim survives a change to the code it runs through

The fix in fb549c1 touches patch_tri, which the refine-6 claim on the 284-sample loop runs through, so "the claim is unchanged"
has to be a measurement and not an argument. It is: on the 71-sample loop patch_tri takes the NO-RUN branch exactly - 71 loop
samples in, 71 vertices out, 69 faces, no collinear run reinserted and no centroid added - because that loop is curved at every
sample. A run only exists where consecutive samples are collinear, which is what a seam line is and what a densified loop is not.
The 284-sample loop is densified from the same curve by Newton-projecting chord midpoints, so it is curved at every sample for
the same reason. Nothing about the whole-loop route reaches the code that changed.

## 09:00 - the half-body attempt failed its own cross-check and quotes nothing

scripts/trim1_halfbody.py builds each half as cap + base + wall so the half region's meshing is separated from the seam
assembly. Its cross-check was written before the run: the two halves' references must sum to the whole loop's 1892.369709189.

They do not: half A 944.649866627 + half B 968.746813028 = 1913.396679655, a difference of 21.0 mm3, and the bodies came out
with inconsistent signs (-1020 for A, +2600 for B) at ratios of 0.98-1.00, which is the signature of a harness fault rather
than a mesher result (F4). The split itself is sound: area(A) + area(B) = 0.029647794 against the loop's 0.029645803, so the
two halves tile the loop and the defect is downstream of the split - the half-region quadrature reference or the wall builder,
not the region. Not chased in this run; the script is committed with its cross-check intact because the cross-check is what
caught it, and it stays marked as NOT VALIDATED so nobody reads a rate out of it.

BLOCKED ON: docs/CONFORMALITY.md, which is not in this clone yet (it lands on origin when the freeze lifts). Designing the
base's seam sampling before reading it risks inventing a second convention for a boundary that patch_tri already has one for,
which is worse than the defect. The seam sampling step waits for that file.

## 09:04 - the base seam, designed against docs/CONFORMALITY.md (NOT BUILT)

Read the note first; it names the cause as one missing object with three instances, and its rule for a new stage is that the
shared representation must be refinable on both sides at once and a function of the cell, not of whichever patch owns it.

WHAT THE SEAM ALREADY SATISFIES. The seam is a straight parameter line u = u_seam whose crossings with the loop are solved on
the surface, and the caps' seam curve is the surface curve sampled at the current seam density. The base's seam edge is the
SAME sample list projected to z0, because both are built from the same region loop through patch_tri. So the meeting is
already carried by one sample list that both sides derive from, and refining NSEAM refines both at once. Instance four is
therefore not the same shape as instance one: patch_tri's rim is a fixed list that ONE patch hands to another, while this seam
is generated from a shared parameter line at whatever density is asked for.

WHAT THE RULE DOES NOT ANSWER, and this is the question for the boolean lane rather than something I settle alone. At the two
CROSSING points the cap's seam curve terminates exactly ON z0, and the base's rim also passes through that same point. At those
two points three sheets meet - cap half A, cap half B, and the base - and no sampling on either side removes it, because the
point is where the surface meets the plane. There are two shapes this can take:

(a) THE CROSSING IS A FIRST-CLASS VERTEX that all three sheets share by construction: one vertex, six faces, and the two caps
    and the base all name it. That is a conformal meeting in the note's sense and it needs no new convention.
(b) THE SEAM STOPS SHORT OF z0 by one cell and the base's seam edge carries the last segment, so the crossing is never a
    three-sheet vertex at all.

I read (a) as the rule's own answer - "two surfaces that come within a cell are either joined along a curve or kept a full cell
apart" applied to an endpoint - but it changes how the caps' rims are built at exactly two vertices, and that is a boundary
convention, so it goes to main and to that lane before it is built.

MEASUREMENT THAT DECIDES BETWEEN THEM, and it is cheap: the non-manifold count at refine 5 is 38 after the boundary fix (it was
20 before). If those 38 sit at the two crossings, (a) is the fix. If they are spread along the seam, the seam itself is still
not shared conformally and (b) is the fix. That count by LOCATION is the next measurement, not a rate.

## 09:04 - state of the wall helper and the square control

trimbool1.wall_faces is now the single rule both scripts call, and half A's closed body volume equals its patch-only integral
exactly (878.335648 at refine 2), so the builder is internally consistent for a body ABOVE the plane. It is NOT validated for a
body BELOW the plane: the square in scripts/trim1_straightedge.py, which measured 0.248/0.252/0.260 through its own inline
rule, returns its old +7.5 mm3 plateau through the shared helper. Both windings are uniform there, and a uniform flip is
invisible because that script reverses the whole mesh when the volume is negative - which is itself the reason the square was
never a control for the WINDING, only for the rate. Until that is resolved the square test is not a control and the helper is
not trusted below the plane.

## 09:05 - measured with the gate's own fan detector: the crossings are clean, the SEAM is welded at points

The question was whether the two crossing points - where the caps' seam curve terminates on z0 and the base's rim passes
through the same point, three sheets at one vertex - are a shared vertex or a defect. Not decided by argument; measured with
core/fanbowtie1.fans(), the detector the gate already uses on the eagle, because a shared vertex that produces two fans would
be a bowtie with a good story attached.

| refine | faces | non-manifold | bowties | fans at the two crossings | max distance of a bowtie to the seam line | fans |
|---|---|---|---|---|---|---|
| 2 | 1428 | 0 | 4 | 1, 1 | 0.4103 mm | 2 |
| 3 | 5236 | 0 | 44 | 1, 1 | 0.4103 mm | 2 |
| 4 | 20468 | 0 | 240 | 1, 1 | 0.4103 mm | 2 |

CONTROL, the same region as ONE patch with no seam: 0 bowties and 0 non-manifold edges at refine 3 (2994 faces) and refine 4
(11698 faces). So the detector is quiet on a clean body and the counts above are the seam's.

TWO ANSWERS, and they are different:
1. THE CROSSINGS ARE CONFORMAL. One fan at each, at every level. The shared vertex is right, the seam does not need to stop
   short of z0, and this is NOT instance five. Design (a) stands on measurement.
2. THE SEAM IS WELDED AT POINTS. Every bowtie vertex is within 0.41 mm of the seam line, all of them have exactly two fans, all
   sit on the caps above z0, and the population GROWS with refinement (4 -> 44 -> 240). The two caps' seam curves are the same
   samples, but their triangulations along it do not meet face to face, so the weld closes the seam point-wise. That is
   instance 3's shape - two sheets joined at isolated vertices - moved onto the seam, and it is why this route stays at ~0.40
   per doubling while the same region as one patch converges at 0.25: the pinch population grows instead of shrinking.

WHAT THIS CHANGES ABOUT THE NEXT STEP. The base seam sampling is not the remaining defect; the CAPS' shared seam is. The fix
the note's rule points at is the same object either way: a seam curve sampled at the cell size that BOTH caps' triangulations
are built from, so the two sides meet face to face along it rather than being welded afterwards. The fan count is the test of
whether it worked - zero bowties along the seam, measured by scripts/trim1_seamfans.py, at every level.

## 09:07 - the pinch is created by the WELD, not by patch_tri: each patch alone is clean

Before designing the seam object, which patch is at fault:

  half A, one patch alone: 0 bowties at refine 2 (649 faces) and refine 3 (2537 faces)
  half B, one patch alone: 0 bowties at refine 2 (660 faces) and refine 3 (2580 faces)
  the whole loop alone:    0 bowties at refine 3 (2925 faces)

So patch_tri produces clean, single-fan patches on every region involved, including the two halves. The pinch exists only after
the four patches are welded, which makes it the meeting and not either side - the note's cause, in its own words.

WHAT THE BOWTIE VERTEX LOOKS LIKE: a seam sample, 12 incident faces, 2 fans. Its neighbour shells sit at x = 21.96, 21.966 and
21.972 - the seam is the parameter line u = u_seam, whose 3D x varies by about 0.034 mm with v, so those are the two caps' own
interior rings either side of the seam plus the seam samples themselves. Both caps use the same seam samples (regA and regB are
built from the same array), so the weld there is exact and the pinch is not a tolerance miss: the two sides' triangulations
disagree about which boundary edges they use at that vertex, so their two fans do not join into one cycle.

That is what the seam object has to fix, and it is why the test is the fan count rather than a volume rate: the object is right
when the two sides' triangulations are built from the same seam curve at the same cell size, so the fans join by construction.

## 09:10 - the conforming cut: the rate holds at 0.28, and the crossings are the last hole

PREDICTION before the run: 0.25 per doubling, because the same region as one patch converges at 0.25 and the pinch population
was the only thing holding the seam route at 0.40.

| refine | faces | volume | error vs 1892.369709189 | ratio | boundary | non-manifold | bowties | closed | build s |
|---|---|---|---|---|---|---|---|---|---|
| 2 | 2030 | 1809.834306 | -82.535403 | - | 8 | 0 | 0 | False | 0.15 |
| 3 | 6954 | 1869.571613 | -22.798096 | 0.276 | 8 | 0 | 0 | False | 0.50 |
| 4 | 25478 | 1885.948227 | -6.421483 | 0.282 | 8 | 0 | 0 | False | 1.83 |

The prediction holds: 0.276 and 0.282 against 0.25 predicted. For comparison, the seam route is -14.13 at refine 4 after the
boundary fix and -30.18 before it; this route is -6.42. Zero bowtie vertices at every level, so the seam is conformal and the
pinch population is gone rather than reduced. Each side's base is the SAME triangulation projected to z0, so a side's flat
footprint is exactly its cap's.

WHICH REFERENCE, since two are in play and main asked: 1892.369709189 is the 71-SAMPLE loop and 1892.381853863 is the 284-sample
densified loop. Same surface, same plane, different polygon, and the 0.0121 mm3 between them is the loop's own convergence - the
same quantity as the 0.034 mm3 quoted between 284 and 568. This route is built on the 71-sample loop, so its reference is the
former. The quadrature itself has been revalidated since it went wrong: exact on the analytic case (-3.8e-11, unchanged across
N), N-independent on the hills loop (identical at N=100 and N=200), and in agreement with an independent uv midpoint rule WITH
the xy Jacobian to 0.007 mm3 on the square.

WHAT IS LEFT, and it is now a hole with a shape rather than an argument: 8 boundary edges at EVERY level - four per crossing
point, where the cap's seam curve terminates on z0 and the base's rim passes through the same vertex, so three sheets meet at a
point and the hole is one edge wide on each of the four sheets. The fan detector reports ONE fan at those vertices, so this is a
hole and not a bowtie; the earlier "the crossings are conformal" measurement stands and does not contradict it. No volume is
quoted from this body until it closes - a volume summed over an open body is a number, not a volume (F4).

## 09:28 - the crossing shortfall is CONSTANT in h: the rim does not reach the crossing at all

PREDICTION before the run: constant in h, because the loop's sample spacing does not change when the interior is refined, so the
crossing keeps landing between the same two rim samples. A constant shortfall is the signature of a topological defect, the same
reading as a constant boundary-edge count.

| refine | shortfall crossing 1 (mm) | shortfall crossing 2 (mm) | ratio 1 | ratio 2 |
|---|---|---|---|---|
| 2 | 3.236963e-02 | 1.481905e-02 | - | - |
| 3 | 3.236963e-02 | 1.481905e-02 | 1.000 | 1.000 |
| 4 | 3.236963e-02 | 1.481905e-02 | 1.000 | 1.000 |
| 5 | 3.236963e-02 | 1.481905e-02 | 1.000 | 1.000 |

Exact to every printed digit across four levels, and the ratio is exactly 1.000. So this is not a first-order shortfall on a
second-order scheme, and it is not a slow one either: the nearest vertex to each crossing is the SAME VERTEX at every level,
because the cut can only create a vertex on an edge of the triangulation and the rim's edges are the loop's fixed samples. The
seam stops at the last interior edge and the 8 open edges are those four shortfalls, one per sheet per crossing.

The number that must go to zero when the rim becomes refinable is therefore 3.236963e-02 and 1.481905e-02, and it must fall with
h rather than stay at these values. Until it does, a closed body would be closed by something other than the rim reaching the
crossing, which is the failure mode to watch for.

## 09:29 - PREDICTION FOR THE RIM RUN, recorded before it (main's, and I agree with the reasoning)

Expect the crossing shortfall to fall at FIRST ORDER, ratio about 0.5 per doubling, NOT 0.25. The reason: it is a distance from
a FIXED crossing point to the nearest sample of a curve whose spacing halves, and the expected distance to the nearest member of
a uniform sample set scales linearly with the spacing. So 3.236963e-02 should go roughly 1.6e-2, 8e-3, 4e-3.

  ratio about 0.5  -> the rim is reaching and the object works; the ORDER of a distance-to-nearest-sample is not the order of a
                      volume error, and quoting 0.25 here would be the wrong test applied to the right number.
  ratio about 0.25 -> better than predicted, and worth explaining rather than celebrating.
  ratio 1.000      -> the rim is not reaching, i.e. the object is still not one object.
  any other order  -> the shortfall is not the quantity I think it is, and the measurement needs re-deriving before it judges
                      anything.

SECOND CHECK, same run, and it is a structural tell rather than a number: after the rim application the crossing must be an
ordinary N=2 case. If the code needs a branch that asks whether a point is near a region boundary, the curve object is still two
objects wearing one name, and the run stops there and reports rather than absorbing the branch.

## 11:20 - the refusal moves to the LOOP, and the audit's blind spot becomes a pin

Main's diagnosis, and it is the right one: the trimmed-boundary audit is a DISTANCE instrument over a built body. It can see a
trim that went somewhere wrong; it cannot see malformed INPUT, because at the moment the loop is malformed there is no body to
measure. The refusal belongs on the loop polyline in parameter space, before any build.

WHAT WAS ACTUALLY WRONG. `validate` already counted self-crossings and `trim_by_uv` already refused - but the body in T0 was
built by calling `trim1.TrimmedPatch(...)` DIRECTLY, with `dict(note='validate bypassed on purpose')` as its stats. So the check
existed and there was a documented route around it. A check with a bypass is not a check.

WHAT CHANGED (core/trim1.py):
  - `_self_crossings` returns EVERY crossing pair WITH its parameter-space point (was: the first pair only), and also catches a
    DOUBLED segment - the same edge walked twice, in either direction - which no sign test sees.
  - the refusal names the count and the first crossing point: "the loop crosses itself 12 time(s) in parameter space; the first
    between points 81 and 191 at uv (0.4952, 0.4930)", and carries count / pairs / points / kinds in its detail.
  - `TrimmedPatch.__init__` validates. There is no argument that turns it off. The only route to a patch from a refused loop is
    `TrimmedPatch.unchecked(S, uv, which, why)` - a different name, a REQUIRED reason, and validated=False on the object, so a
    body built that way carries the fact in its own record.
  - a loop is a POLYGON, closed by its last edge (a rectangle is four points, which is how every region in this repo is written);
    the closure question is asked of the intersector's raw branch in loop_uv, where a branch closed in 3D and open in uv is a
    real defect, and it still refuses with its gap.

THE MEASUREMENT THAT MAKES IT A PIN, not a story: the recorded refused saddle loop (out/ssi1_state.pkl, row +0.01) crosses
itself 12 times. Its body is closed, manifold, and PASSES the audit - mean 1.357 mm against a 10.00 mm tolerance at m=24 (0.73
mm against 4.00 mm at the scene's m=60). Both facts are asserted in core/test_trimbool1.py: the audit passes it, and topology
does not see it either.

FOUR PINS, all green, both in scripts/pins.txt:
  core/test_trim1.py      1.7 s  the 12-crossing loop refused at the loop by both entry points, with the count and the points;
                                 the CONSTRUCTOR refuses it (the bypass is closed); .unchecked() cannot be taken without a
                                 reason; the honest loop passes with a real area; a doubled segment refused; an intersector
                                 branch closed in 3D and open in uv refused with its gap.
  core/test_trimbool1.py  1.5 s  the audit's two controls: honoured trim 1.245 mm = 0.25 cells, ignored trim 39.137 mm = 7.83
                                 cells, BOTH closed and manifold (asserted: no topology check separates them); the malformed
                                 loop's body passes the audit; the conforming cut keeps zero bowties and identical seam edge
                                 sets AND its body stays OPEN.
  (already in pins) core/test_patch_tri_boundary.py, core/test_cutconform1.py.

[SUPERSEDED for the rim-planar case by the 'BOOLEAN ON A TRIMMED PATCH: WAS OPEN, IS NOW CLOSED' section below (commit 6531dfd); and the plain call itself no longer returns this open body (see the 11:55 entry at the end). The numbers in the next paragraph (8 boundary edges, -82.535, -22.798) are the CHORD body, now reachable only with chord_crossing_open_body=True.]
THE CONFORMING CUT'S BODY IS OPEN, so no volume balance may be quoted from it: 8 boundary edges at refine 2 and 3, four per
crossing point, one per sheet. Measured volume error against the conforming reference 1892.369709189: -82.535 mm3 at refine 2,
-22.798 at refine 3. The 0.001 per cent balance in this log belongs to the T0 MISSED-LOOP body (line 22), which is exactly why
balance cannot catch a wrong trim - not to the cut. The pin asserts boundary_edges == 8 and closed == False so the number cannot
be read off this body by accident.

STILL OPEN, and not started (status: OPEN, unclaimed):
  1. subtraction on a body built from a wrong loop - what a boolean does with a mask-only operand.
  2. split by a second loop.
  3. the closure audit over a MULTI-PATCH shell (T5 measures it; the audit has not been shown to catch a wrong trim there).

## 11:19 - the bypass, in one line

A CHECK WITH A DOCUMENTED ROUTE AROUND IT IS NOT A CHECK. `validate` counted the self-crossings and `trim_by_uv` refused, and
`TrimmedPatch(...)` took `dict(note='validate bypassed on purpose')` and built the body anyway. The fix is the shape: the
constructor validates, no argument turns it off, and the only route out is a differently named function that demands a written
reason and marks the object validated=False. Possible, named, and impossible to do quietly.

## 11:19 - CAPABILITY 3 IN TWO HALVES

TRIM-BY-LOOP: DONE. Refusal at the loop including the doubled segment no sign test sees; the audit that separates an honoured
trim (1.245 mm, 0.25 cells) from an ignored one (39.137 mm, 7.83 cells) with both bodies closed and manifold; the bypass closed.
Four pins, in the tree, in scripts/pins.txt (core/test_trim1.py, core/test_trimbool1.py, with core/test_patch_tri_boundary.py
and core/test_cutconform1.py already there).

BOOLEAN ON A TRIMMED PATCH: WAS OPEN, IS NOW CLOSED. The conforming cut produced an open body - 8 boundary edges at refine 2 and
3, four per crossing point, one per sheet - so nothing could be quoted from it.

WHAT IT ACTUALLY WAS (measured, not guessed). The crossing vertex the cut created on a RIM edge was the CHORD's crossing with the
seam line, and a chord cuts the corner of the rim curve: the two crossings landed +2.48e-02 and +1.13e-02 mm OFF the plane, while
every one of the loop's own samples is on it to 9.3e-13 mm. So the top sheet's crossing vertex and its base copy were two
vertices 2.5e-2 mm apart, the rim edges at each crossing did not pair, and the four faces that should meet at that vertex
(topA, topB, baseA, baseB) did not. Main's reading - a stitching problem at the crossing, not an intersection problem - was right
about where; the mechanism is one level finer: the cut invented a BOUNDARY vertex that was not on the boundary curve.

THE FIX. cutconform1.cut takes an optional `rim_solve(p, q, axis, value)`: for a crossing on a rim edge (an edge of the
triangulation used by one triangle) it must return the point where the seam meets the BOUNDARY CURVE. rim_plane_solver(S, z0)
supplies it for a rim that lies on a plane: the rim is on the surface AND on the plane, so the point on both the seam and the rim
solves u = value, z(u,v) = z0 - one Newton coordinate exact by construction, the other solved ON THE SURFACE rather than
interpolated along a chord. Nothing was nudged, no tolerance was moved, and the volume got slightly MORE accurate, not less.

THE FOUR-PATCH BODY ON THE CONFORMING CUT, crossings solved on the rim (scripts/trim1_cutbody.py):

| refine | faces | volume | error vs 1892.369709189 | ratio | bnd | nonmf | bowties | closed | build s |
|---|---|---|---|---|---|---|---|---|---|
| 2 | 2030 | 1809.982087 | -82.387622 | - | 0 | 0 | 0 | True | 0.16 |
| 3 | 6954 | 1869.719280 | -22.650429 | 0.275 | 0 | 0 | 0 | True | 0.54 |
| 4 | 25478 | 1886.095801 | -6.273908 | 0.277 | 0 | 0 | 0 | True | 1.95 |

CLOSED, MANIFOLD, ZERO BOUNDARY EDGES, ZERO NON-MANIFOLD, ZERO BOWTIES at every level, verdict SOLID, and the volume now
CONVERGES AT 0.275/0.277 against the predicted 0.25. Build clock 0.16 / 0.54 / 1.95 s; validation (topology + bowties + seam edge
sets) 0.02 s at refine 2. The two clocks are separate and never added.

THE CONTROL THAT MAKES THE CLOSURE MEAN SOMETHING: the same body with the chord crossing is still 8 boundary edges and open, and
core/test_trimbool1.py asserts BOTH - the open one as the control, so the closure cannot be reading something other than the rim
solve. core/test_cutconform1.py is unchanged and still green on the default path (0 bowties at refine 2/3/4, seam 134/277/556).

WHAT IS STILL OPEN IN THIS CAPABILITY, unchanged and unclaimed: subtraction on a wrong-loop body, split by a second loop, the
closure audit over a multi-patch shell. And the crossings now sit ON the rim curve between its samples, so the rim's own sampling
- the 3.236963e-02 / 1.481905e-02 shortfall - is untouched: closing the body did not refine the rim, and the rim application
(the curve object) is still the thing that would.

## 11:20 - the rim's own sampling is NOT what this fixed

One line, so it cannot be over-read: the crossings now sit ON the rim curve between its samples, the rim's own sampling is
unchanged, and moving it is the rim application's job, not the cut's. The 3.236963e-02 / 1.481905e-02 shortfall is exactly as it
was before this fix; what changed is only that the crossing vertex is now a point of the boundary curve instead of a point on a
chord across its corner.

## 11:35 - the gate lesson, one line

A FLOOR ROW NAMES A UNIT, NOT A SLOW PIN. 22 stale floor rows from 08:38-08:45, each written when a UNIT was killed, priced every
unit holding those pins at ~200 s and made the window guard refuse the whole set; deleting the floor rows and re-measuring priced
the units at 14-48 s. Look at the floor rows before splitting a test.

## 11:43 - the duplicate registration, one line

A SECOND RECORD OF A THING IS NOT CORROBORATION, IT IS A SECOND THING THAT CAN DISAGREE. scripts/pins.txt already carried
core/test_bool1_nudge_gate.py at line 31 - "1.3 s, 10/10 green. REGISTERED BY THE FORM LANE, NOT FIXED BY IT" - and I added a
second line for it at 146 because check_pins_coverage.py was red and main said to register it, without first checking whether it
was registered. Coverage went green on a line that duplicated one already there. The lesson cuts both ways: a missing record and a
doubled record look the same to a check that only asks "is the name present". (And the first line was the FORM lane's, not the
boolean lane's, which is a third thing I asserted before reading.)
## 11:55 - the plain cut call can no longer return an open body

cutconform1.cut(..., rim_solve=None) used to return the chord body (8 boundary edges, closed False, -82.535 / -22.798 mm3) with no refusal. Now: rim vertices on one plane z = z0 (span <= 1e-9 mm) -> rim_plane_solver is used and the plain call returns the closed body (boundary 0, volume -82.388, equal to the explicit rim-solved body); rim not on one plane and a crossing on a rim edge -> ValueError naming the crossing uv, the edge and the z span, saying the rim solver cannot resolve it; the chord body only by chord_crossing_open_body=True. Pin core/test_trimbool1.py test 3 asserts all four. Proof on one tree: old plain call = chord body (8 boundary, open); new plain call = closed, 0 boundary; tilted surface (rim z span 11.69 mm) plain call refuses.
Scope: 'planar' means a plane z = const in the surface's own frame; a rim on a tilted plane is refused, not solved. That is a gap, not a pass.
RULE FOR THIS LOG: a superseded section is marked AT the section, not only at the new one.

## 11:57 - two things that must be read together, and one limitation with its evidence

PAIRING: core/test_trimbool1.py tests 1 and 2 pin a BLIND SPOT of the closure audit (a body built from a self-crossing loop is closed, manifold and PASSES the audit). They are acceptable as pins only because of the check that catches what the audit misses: trim1's loop refusal at the loop (core/test_trim1.py, the 12-self-crossing loop refused by both entry points and the constructor). Read the two together. If the loop refusal weakens, test 2 becomes a defect-as-expectation pin.

LIMITATION, with the refusal as its evidence: the cut's automatic rim solver handles a rim on one plane z = const in the surface's own frame. A rim on a tilted plane, or on any non-planar curve, is REFUSED by cut() with a ValueError naming the crossing (measured: hills tilted by 0.5*x, rim z span 11.69 mm over 71 vertices, refused). It is not solved and not worked around; the refusal is the correct behaviour until a solver for that rim is written.
