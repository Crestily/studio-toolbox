# LOG_precision: numbers that cannot be read wrong

2026-12-05, night. The lane is "the thing that makes the model good at maths, calculation and precision", which is not a training
problem: the day's faults were numbers that lost their unit, their provenance or their scope after they were computed correctly. So
the deliverable is a set of mechanisms that make a number impossible to read wrong, each with a falsification test that has been seen
red.

Four mechanisms were named. Two were built tonight; the third (units in the type) is scoped in docs/PLAN_UNITS_LAYER.md and the
fourth (exact arithmetic for topology) is not started. That split was deliberate: the units layer touches 300 modules and 143 tolerance
comparison sites, and a half-migrated tree is worse than an unmigrated one.

## 1. The redundant route, on the wall number - core/wallroute1.py

The number: the wall thickness at a declared offset, which is what precond1.declared_vs_measured gates and what F33 in
docs/FAULTS.md got wrong (a wall defined as f = -12 mm measured 2.6 to 4.6 mm at the coves). F33's entry ends with the sentence the
module answers: "There is NO detector for 'this field is not a distance'".

Two routes that share the offset and nothing else:

    route A  |offset|                      the number the field claims, a distance only if |grad f| = 1
    route B  |offset| / |grad f|           the number the field's own derivative gives

The routes are independent in the sense that matters, and the pin asserts it rather than saying it: scaling the field by 2 leaves
route A at 12.000 mm and halves route B to 6.000 mm. A second route that restated the first one could not do that.

The tolerance is a record, not a number. `derive_tolerance(kind, value, terms, statement)` refuses a bare number, refuses a kind that
names no error, refuses a statement shorter than a derivation, and refuses a value that is not the EXACT sum of its own terms. The
terms here are computed from the samples: the central difference is taken at d and at d/2, their difference is the leading truncation
term (Richardson), and the rounding term is eps * |f| * sqrt(3) / d. Propagation through wall = offset / L is first order, so
tol = offset * err / L^2 + eps * (offset / L).

Result on the F33 reconstruction: route A 12.000 mm, route B 3.750 mm at |grad f| = 3.2, inside the 2.6-4.6 mm band the chair actually
measured, against a derived tolerance of 1.3e-16 m. REFUSED. And the pin asserts the other half too: today's chain PASSES the same
fault, because the achieved wall is read through the field that declared it - |f| on the surface is 12.000 mm by construction - so
nothing in the tree compares that number to the geometry.

## 2. Boundary fixtures, and the fault they found on the first try - core/edge1.py

The fixtures are: an input exactly on the boundary, one ulp either side, and a degenerate case. The first one found a real fault in a
pinned check.

`precond1.declared_vs_measured('wall', 0.010, 0.0095, 0.0005)` REFUSED a wall sitting exactly on its tolerance. Its docstring says it
refuses when |achieved - declared| > tol_m, so that boundary is a PASS - but 0.010 - 0.0005 is not representable in binary, the
difference lands at 5.000000000000004e-4, and the boundary was decided by the arithmetic instead of by the convention written down.
That is F13's family: a value landing exactly on the boundary of what the arithmetic can produce, read as a finding.

The fix is core/edge1.py: the three numbers are decimals the caller wrote, the comparison runs on those decimals exactly, and the answer
has three states - INSIDE, AT_THE_EDGE, OUTSIDE. AT_THE_EDGE is not a quiet pass: precond1 records it in
_MEASURED[name]['at_edge'], carries the line that says so, and prints it, so a wall that cleared its tolerance by nothing cannot read
like one that cleared it by a mile.

The pin keeps the old float line as `old_decision` and asserts it REFUSES the boundary input, then asserts the new comparison passes
it. Both halves run on every gate, so the fixture can never quietly stop being able to fail. Against the pre-fix module the pin printed
four FAILs (the boundary pass, the at_edge record, the line, and the one-ulp-inside record); with it, ALL OK.

## 3. What was not done, and why

- Units in the type: scoped in docs/PLAN_UNITS_LAYER.md. The measured size is 300 core modules, 52,446 lines, 143 tolerance
  comparisons outside the tests, 193 dimension-ish parameters, 22 volume functions, 23 declared_vs_measured call sites.
- Exact arithmetic for topology (F03's int32 edge key): not started.
- The redundant route for the CLOSED VOLUME was scoped and dropped tonight, on a finding: a second route that recomputes the same
  divergence-theorem sum in exact rationals, or that integrates cross-sections, still reads the face winding. Both routes flip together
  on a flipped or duplicated face, so they catch implementation drift and not the geometry. The route that catches geometry is an
  occupancy/winding-count one, and its error bound at a pin-affordable grid is h * area / volume - about 18 per cent on a 20 mm sphere
  at h = L/32, which cannot see anything smaller than a gross fault. That is worth doing with a proper error model, not tonight.

## 4. The wiring: the field route is called from the verdict path - scripts/declared_wall_check.py

A detector that sits next to the verdict and is not called from it is a detector nobody's verdict uses. The chain now runs
core/wallroute1.py as step 0, before the ray is cast and before declared_vs_measured is asked anything, so a declared wall whose two
routes disagree never reaches the check that used to be the last word.

What it took: one optional argument group on check() (field, field_points, field_step_m), one helper, and one early return. The scenes
that declare a wall in a field still have to pass it, and until they do the chain prints "NOT RUN: no field was supplied" in the
verdict dict on every call - the gap is visible rather than silent, which is the most that can be said for a step whose input is
optional.

Load-bearing, proved on one body twice (core/test_declared_wall_field.py): a 12 mm slab whose declared wall is an offset of the
chair's cove field is REFUSED, and the same call without the field PASSES. Route A 12.000 mm, route B 3.755 mm at |grad f| = 3.1954,
against a derived tolerance of 5.4e-6 m.

## 2026-12-06 field route at the declaring sites: what wired, what did not, and why

Wired: scripts/leaf_scene_check.py passes field=base (the leaf field, RAW, not redistanced) with 64 surface vertices, step 1 mm. It is the F33
shape itself. Refused at the field route: route A 10.000 mm, route B 9.126 mm (|grad f| 1.0958), 249x the derived bound. Across 64 vertices
|grad f| is 0.9999 to 4.65 at 0.5 mm, 13 of 64 more than 10 per cent off at 1 mm (B from 3.0 mm to 10.7 mm). The same script ran its ray
refusal (8.34 mm) before; the field route now refuses first, so the ray never runs. The path fix (33299dca) is its own commit.

NOT wired, scripts/form1_offset.py (and, by the same construction, form1_panels groove depth): the field there is g_env, the REDISTANCE,
interpolated from a grid with a stated accuracy of h_surface/4 = 1 mm. Measured on the envelope scene at 128 points (outer skin and cavity sheet):
  raw f   |grad| 0.92 to 1.38 at every step from 1 to 8 mm (a stable property of the field: 26 of 128 points more than 10 per cent off)
  g_env   |grad| 0.71 to 1.85 at 1 mm (interpolation noise), 0.99 to 1.10 at 4 mm (the redistance's own cell), 1 of 128 more than 10 per cent off
The route works at step = h_surface. But its tolerance is derived from finite-difference error alone, so a field that is a distance only to
within its grid refuses a wall the declaration's own tolerance accepts: at h = 6 mm it refuses (B 9.869 mm against 10.000, bound 0.068 mm)
a wall whose measured minimum is 9.61 mm against a 1.0 mm tolerance. At h = 10 mm it refuses at B 9.138 mm and the measurement also refuses
(8.91 mm), which is two instruments agreeing. Wired as is, the script would refuse sound walls. A yardstick that includes the field's stated
accuracy would make the bound about 4 mm on a 10 mm wall, which is a green that says almost nothing. That is a decision, not an edit, so the
site is registered one-route with the reason. The 33-line prototype is kept here so it is not rebuilt:

```diff
diff --git a/scripts/form1_offset.py b/scripts/form1_offset.py
index 3add3e5a..5d5f56a0 100644
--- a/scripts/form1_offset.py
+++ b/scripts/form1_offset.py
@@ -68,6 +68,17 @@ d, _ = cKDTree(outer).query(cv)
 print('wall achieved: requested %.2f mm = %.2f cells; measured from %d cavity vertices to the outer surface: min %.2f mm, '
       'median %.2f mm, p95 %.2f mm' % (1000 * WALL, WALL / H, len(cv), 1000 * d.min(), 1000 * np.median(d), 1000 * np.percentile(d, 95)))
 
+# THE SECOND ROUTE, read from the FIELD the wall was declared in (core/wallroute1.py through declared_wall_check.field_route): the
+# cavity sheet is the level set g_env = -WALL, so the declaration means WALL metres only where |grad g_env| = 1. Points are the outer
+# skin and the cavity sheet, 64 of each sampled evenly; the step is the redistance's own cell, because below it the interpolated
+# field's gradient is noise (measured: |grad| 0.71 to 1.85 at 1 mm, 0.99 to 1.10 at 4 mm on this scene).
+# WHAT THIS ROUTE IS NOT: g_env is the REDISTANCE, so this checks whether the redistance held its own claim, not the raw field `f`
+# where F33 failed. That is the right check for this construction and it is recorded as such in scripts/route_registry.txt.
+import declared_wall_check as DW
+_sub = lambda A: np.asarray(A, float)[np.linspace(0, len(A) - 1, min(64, len(A))).round().astype(int)]
+FIELD_ROUTE = DW.field_route('wall thickness', g_env, np.vstack([_sub(outer), _sub(cv)]), WALL, HS)
+print('field route:', FIELD_ROUTE)
+
 # the declared dimension is a claim, and this is where it is checked against the measurement
 try:
     P1.declared_vs_measured('wall thickness', WALL, float(d.min()), tol_m=0.001, h_m=H)
@@ -79,6 +90,10 @@ try:
     DECLARED = 'PASS: declared %.2f mm, measured min %.2f mm' % (1000 * WALL, 1000 * d.min())
 except P1.PreconditionError as e:
     DECLARED = 'REFUSED: ' + str(e)
+# EITHER ROUTE REFUSING REFUSES THE WALL, and the line says which: the measured wall and the field route are different instruments.
+if FIELD_ROUTE.startswith('REFUSED'):
+    DECLARED = 'REFUSED at the FIELD ROUTE (' + FIELD_ROUTE + ')' + (' | the measurement ALSO refused' if DECLARED.startswith('REFUSED') else
+               ' | the measurement alone: ' + DECLARED)
 print(DECLARED)
 
 ME = K.Mesh(V, Fc).edge_median
```
