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
