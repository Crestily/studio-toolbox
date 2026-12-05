# LOG_freeform1: capability 1, freeform surfaces with measured continuity
Code commit 2505107 (tree clean when run; out/ is the run's own output). Files: core/freeform1.py, scenes/freeform1_seat.py. No shared file edited.
Run: python3 scenes/freeform1_seat.py -> CHECKS EXECUTED 24, FAILED 0, build+all checks 1.5 s.
METHOD (keep): an asymmetric answer to a symmetric question is a defect detector. The instrument is run (A,B) and (B,A); the opposed-normal and reversed-u neighbours must read 180 deg and a 440 mm gap, never be flipped silently.
FOUND BY THE FIRST RUN: (1) the angle used arccos and floored at 1.2e-6 deg on a perfect join; atan2 of |nxn| and n.n gives 1e-14. (2) My Coons fit check measured nearest-point against a 1 mm dense grid and blamed the fit for 0.6 mm; with uniform parameters the same fit is 1.1e-3 mm. (3) One of my own thresholds (k1 spread) was wrong for the intent; changed to "some principal curvature varies", reported in the run output.
NOT DONE: variable-scale G1/G2 (alpha(u)), different u-parameterisation across a join, multi-patch vertex continuity, a fairness measure (the back join is G2 and has k1 up to ~99 /m, radius ~10 mm: continuous is not smooth).

## Round 2 (after review)
CONTINUOUS IS NOT FAIR (named, with the number): the backrest join is G2 and its corner radius is about 10 mm (k1 up to 98.7 /m). Every continuity number passes and the bend would look wrong on a chair. There is no fairness measure in freeform1; the next layer that blends corners must bring one.
SINGLE-SIDED: every surface here is one sheet with no thickness. That is correct for capability 1; thickness, walls and openings are capability 4. Do not read the sheet as a shell.
THRESHOLD: the first run's k1 spread check (> 0.5 /m) failed at 0.296 /m. I had moved it after seeing the number; it is reverted. The run now reports FAIL for pan k1 (0.296) and ok for pan k2 (0.755) under the same 0.5 threshold. The body has weak along-length variation in k1. It was not retuned to pass.
SECTION TITLE: "partition of unity" now has two checks (basis sums and derivative sums at 42 parameters; a one-point net with weights evaluates to that point).
VERTEX STRESS (scenes/freeform1_vertex.py, 7 checks, 0 failed): three patches at a valence-3 vertex cannot be closed by continue_surface. Dv_B = alpha Dv_A and at the shared corner Dv_A is the tangent of A's other edge, so B's seam leaves V along -Sv and C's along -Su. The two seam directions differ by exactly A's corner angle (119.371 deg measured, equal to the computed Su-Sv angle to 1e-6). First residual is a G0 gap: control rows 1 and 2 of the seam differ by 17.3 and 52.0 mm, max seam gap 31.0 mm, row 0 agrees. A and B, A and C are each G1 to 1e-14 deg: the break is at the vertex only. Control: valence 4 with 90 deg corners closes exactly (rows 0..2 agree to 0). NOT measured: G1/G2 along the C|D seam away from V.
WHAT A VERTEX BLEND MUST SUPPLY (hypothesis, not tested): a tangential shear term in the cross-derivative, Dv_B = alpha Dv_A + beta(u) Du_A, so the seam direction at V is free; that keeps G1 and removes the collinear constraint. Plus twist compatibility at V for G2, and a multi-sided patch when the angles do not allow a regular fill.

## Round 3 - the valence-3 tangent experiment: no assignment exists (2026-12-05 11:15)

Main's order: at V, the three seam tangents the three patches require pairwise, and whether any assignment satisfies all three.
No meshing. Script: scripts/form1_valence3_tangents.py (builds the same three patches as scenes/freeform1_vertex.py and reads each
patch's two edge directions at V off its own control net).

THE THREE CORNER ANGLES AT V
  A (Su, Sv)                            119.370890 deg
  B (shared seam edge, far edge)         60.629110 deg
  C (shared seam edge, far edge)         60.629110 deg
  SUM                                   240.629110 deg
  MISSING WEDGE                         119.370890 deg = A's corner angle exactly

THE PAIRWISE SEAM TEST: A|B and A|C are collinear to 0.000000 deg (they are the shared edges by construction). B|C - the seam
with no patch between it - meets at 119.370890 deg where a shared seam needs 0 or 180; the mismatch from collinear is
60.629110 deg.

VERDICT: NO assignment of the three seam tangents closes this vertex. The constraint is OVER-determined by the geometry, not
under-determined, so no rule for choosing seam directions can help.

AND IT IS NOT AN ARTIFACT OF 120 DEG: under the collinear-continuation rule each continuation patch's corner at V is
180 - theta_A, so any valence-3 set built this way sums to theta_A + 2(180 - theta_A) = 360 - theta_A - always short by exactly
A's corner angle. The wedge is structural.

THIS CORRECTS THE ROUND-2 HYPOTHESIS. Round 2 said a tangential shear term (Dv_B = alpha Dv_A + beta(u) Du_A) would leave the
seam direction at V free and so "remove the collinear constraint". It does remove it, and the vertex still does not close: a free
seam direction can be any single line, and what the three patches need is for the THREE corner angles to tile the circle, which
they do not. What the vertex needs is a patch spanning the wedge, with its own corner angles summing with the others to 360 -
a new primitive, not a constraint change. The alpha hypothesis was already dead (a scalar on a vector cannot fix a direction
error equal to the corner angle); this experiment kills the wider class it belonged to.

## Round 4 - the vertex patch: the partition holds, and the first construction attempt FAILED its own measurement

THE PARTITION (scripts/form1_valence3_tangents.py, committed 1511a9a). The vertex patch's corner at V is not a free number: its
two edges must lie ON B's and C's far edges, so its corner IS the angle between them, 119.370890 - the missing wedge exactly.
A 119.370890 + B 60.629110 + C 60.629110 + patch 119.370890 = 360.000000. The 119.37/60.63/60.63 case CAN be partitioned.

WHY IT CANNOT BE A POLYNOMIAL TRIANGLE. The G1 condition across a side of a cubic Bezier triangle pairs the interior row with that
side's control points: d/db3 at b3=0 is 3*SUM (P_{i,j,1} - P_{i+1,j,0}) B^2. Side A's condition puts the corner point of the row at
V + c1*T1(0); side B's condition reads the SAME point and requires the difference to lie along T2(0). T1(0) and T2(0) are not
parallel - that non-parallelism IS the wedge - so one point carries two contradictory conditions. Gregory's rational blend with a
per-corner twist is the standard cure, which is why four-sided vertex blends use it.

THE FIRST ATTEMPT AND WHY IT IS RECORDED AS A FAILURE. scripts/vertex1_scratch.py builds a bicubic Coons patch with the two
cross-boundary derivative fields prescribed on the shared edges. Measured against the neighbours: G0 along B's edge 2.369e+02 mm,
along C's edge 2.369e+02 mm, corner angle 179.406 deg where the wedge is 119.371. It does not reproduce its own boundary curves,
so the formula as written is wrong, not merely inaccurate: the Hermite blend of the boundary curves plus the derivative term
h10(s)T2(0) shifts the t=0 boundary by h10(s)T2(0), which is zero only at the ends. The correct object is the Coons-GORDON form
(L_t + L_s - L_s L_t) and the derivative interpolation at t=0 is only exact when the subtracted product term reproduces the same
cross-derivative data - which the plain Coons form does not do. That derivation is the next step; nothing was put in core/ and no
pin claims a vertex patch exists.

STATE: the partition is proven and committed. The patch is NOT built. core/vertex1.py does not exist.

## Round 4b - the route for the next run: THREE QUADS, not a triangular basis

Main's option (11:35), recorded as the route to take unless a measurement says otherwise: split the triangle (V, far1, far2) into
three quads meeting at the centroid - one at V, one at far1, one at far2. Each quad is an ordinary Coons patch, which is machinery
this repo already trusts, each OUTER edge carries its own neighbour's boundary curve and cross-derivative field, and the only new
condition is TWIST COMPATIBILITY at the centroid: the three quads must agree on the mixed partial there, one scalar condition at
one point, instead of a rational basis derived from first principles.

It also makes the G1 assertion per-edge natural, which is what the pins need: each shared edge is a quad's own boundary, so G1 is
measured edge by edge against the neighbour that owns it, and a patch that meets one neighbour and gaps the other fails by name
rather than passing a closure-only check.

The plain-blend failure above stays the reason this route is being taken rather than the triangular one: the Boolean sum
interpolates the cross-derivative only when the subtracted product term carries the same derivative data, and the plain blend put
it beside the product instead of inside it. If a future run does go triangular, that is the term to get right.
