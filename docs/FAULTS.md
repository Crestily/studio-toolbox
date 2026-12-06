# FAULTS: the catalogue that is read before a new body starts

The fixes in this repo are general and they live in `core/`. The writing was per-exam: `LOG_chair.md`, `LOG_eagle.md`,
`LOG_kernel.md`, `LOG_toolbox.md` and the rest each hold their own faults, so a general rule sat inside one exam's log and was
never read before the next body began. That is what would make a body of a new type cost hours again. This file is the index
that gets read first. The per-exam logs keep their narrative and their evidence and are not rewritten; where they disagree with
the code, the code is the fact and the log is the intent, and the discrepancy is recorded in the entry.

`docs/DEFECT_FAMILIES.md` holds the mechanisms (F1 to F9) with their instances. This file holds, per fault, the four things a
mechanism cannot give you: the fault stated so you recognise it before you hit it, the rule it produced, the instrument in the
code that catches it, named by file and function, and the falsification test, the specific input that makes that instrument go
red. A check nobody has seen fail is a sentence, not a check.

At the time of writing: 52 entries, 42 of them carrying a real falsification test, 14 guarded by nothing.

## The holes, in one place

The 14 unguarded entries are the point of this file, not a footnote. A catalogue that listed only the 42 would be a catalogue
of our confidence; the 14 are the list of what we are trusting without a check. Count them here without reading the other 52
entries.

No instrument at all (10). Each was found, each produced a rule, and nothing stands between the next body and the same fault.

    F13  a value landing exactly on the arithmetic boundary (exactly 50.0 per cent coverage); the measure was rebuilt by hand
    F15  a bin that catches one vertex reports a narrower body (44.60 mm, larger than any defect it could find)
    F17  a count of a continuous fault quoted as a census; a convention, enforced by review
    F18  an artefact of the assembly read as a property of the body; the test is deleting the workaround, by hand
    F33  a field offset that is not a distance (a wall declared 12 mm, measured 2.6 to 4.6 mm at the coves)
    F37  a vertex count compared across kernel revisions; the rate convention has no checker
    F49  the one dense grid kills a fine cell silently (chair at h 1.5 and 1.0 mm, no message, no mesh)
    F50  a value located at one height, slab or call and reported at another, and a flag whose consuming line is never read
    F51  the accepted eagle fault, whose register entry was deleted; no gate enforces anything about it
    F52  a total that sums two different quantities

Instrument exists and no gate runs it (4). The same state as having none, recorded so it is not mistaken for coverage.

    F06  core/keys1.py second-derivative jumps; driven only by scripts/probe_key_modes.py
    F10  core/spatial1.py TriIndex.nearest exactness; driven only by scripts/probe_triindex.py
    F42  the mutation debt: pins that have never been observed red
    F46  the commit path itself; core/test_commit_notoken.py is in scripts/pins_invisible_baseline.txt

## Why this is the second attempt

The first attempt already exists: `docs/DEFECT_FAMILIES.md`, families F1 to F9, each with a mechanism, a general test and the
lane instances. It is good and it is not enough, and it has already decayed in the way catalogues decay: inside family F1 two
DIFFERENT instances are numbered "4" (one under the boolean lane, one under the trim/boolean-surface lane), so "F1 instance 4"
identifies nothing, and the document is not old. A mechanism with a general test and no named instrument is a reading aid: it
cannot refuse anything, and it does not say which check in the code would go red if the fault came back.

So this file was built the other way round, from the code. Each entry names a file and a function, and each carries the input
that makes that instrument fail. Where the mechanism catalogue and the code disagree, the entry says so. Where a fault produced
a rule and no instrument, the entry says that too and is listed above. Anyone building a third catalogue should start from the
instruments, count the holes first, and treat every prose pointer (a line number, an instance number, a state name) as a claim
with an expiry date.

## How to read an entry

    Fault.          what went wrong, in the words that make it recognisable in the next body
    Rule.           what to do instead, stated so it can be applied without the story
    Instrument.     file and function in the code that catches it (read from the code, not quoted from the log)
    Falsification.  the input that makes the instrument go red, and what it printed
    Guard.          the pin that runs it at commit time; "nothing" if no gate sees it
    Source.         the log section and the commit, so the evidence can be re-read
    Discrepancy.    only where the log and the code, or two logs, do not say the same thing

An entry that is marked **guarded by nothing** is the most valuable row in this file. It means a fault was found, a rule was
written, and no instrument stands between the next body and the same fault. Those entries are listed together at the end.

## How to add an entry

Add the row when a fault produces a rule, not when it produces a fix. Name the instrument from the code, and if the fix has no
instrument, add the row anyway and mark it guarded by nothing: an unguarded rule that is written down is visible, and an
unguarded rule that lives in one exam's log is not. Do not delete a row when the fault is fixed; the row is the reason the
instrument exists, and a fault that stops being possible is a row whose falsification test has become unreachable, which is
itself worth saying.

---

# A. The instrument lied

## F01. A plane-straddling pair counted as a crossing

**Fault.** `formcheck1.self_intersections` counted two triangles that straddle each other's planes as a crossing. On a curved
surface, near pairs that share no vertex straddle each other's planes without touching, so a valid sphere r=20 mm reported 108
crossing pairs at h=2 mm and 192 at 1 mm, and the chair's first mesh "failed" with 4,462.

**Rule.** Straddling both planes is necessary and not sufficient: a crossing needs the triangles' intervals to overlap in both
planes as well. Keep the old count under its own name so every number already quoted with it can be re-read.

**Instrument.** `core/formcheck1.py` `self_intersections(exact=True)`, with `_intervals_overlap()`; `exact=False` is the old
test and the old count is still reported as `n_plane_straddle_pairs`.

**Falsification.** Sphere r=20 mm at h=2 mm: 0 pairs exact against 108 plane-only. Positive control: two overlapping sphere
meshes still FAIL (269 pairs exact against 1,288 plane-only), so the exact test is not a blanket pass.

**Guard.** `core/test_formcheck_selfx.py` (in `scripts/pins.txt`). The six-control file `core/test_selfint.py` exists and no
gate runs it: it is listed in `scripts/pins_invisible_baseline.txt`.

**Source.** `LOG_chair.md` "Findings on the toolbox" item 1; `LOG_toolbox.md` 21:07 (six controls, and case 3 as the control
the pin was missing).

**Discrepancy.** `LOG_chair.md` names `core/test_selfint.py` as where these controls live, and the gate's pin is
`core/test_formcheck_selfx.py`. The chair's file is debt, not coverage.

## F02. A duplicate-face hash that decides instead of nominating

**Fault.** Duplicate faces were detected by hashing vertices rounded to 2 per cent of the MEDIAN edge. On a mesh with a wide
range of edge sizes, distinct slivers land in the same cell: a clean union produced 14 false duplicates. A second fault sat
behind it: "duplicate faces" meant a pair count in one place and a face count in another, and one copied face read 2.

**Rule.** A hash nominates and never decides; every nominated group is confirmed against the faces' own shortest edge. Two
measurements that share a name will eventually be quoted as one, so the pair count and the face count are reported separately.

**Instrument.** `core/formcheck1.py` `self_intersections`, the confirmation loop (`lim = 0.10 x the pair's own shorter edge`)
and the split between duplicate faces and duplicate pairs.

**Falsification.** A sphere plus one copied face reads 2 faces involved, not 1 pair (`LOG_toolbox.md` 21:07 case 5); the 14
false duplicates were measured on a clean union before the confirmation existed.

**Guard.** `core/test_formcheck_selfx.py`.

**Source.** `LOG_toolbox.md` 21:07; `core/formcheck1.py` comment "THE HASH ONLY NOMINATES".

## F03. An int32 edge key that wrapped and impersonated a phase effect

**Fault.** `blend1.mesh_report` keyed edges as `a*len(V)+b` in the dtype of `F`. `mesh_extract` and `bool1.weld` return int32,
so above 46,340 vertices the keys wrapped and collided: a closed manifold mesh reported non-manifold edges (4, 27, 271 on the
stair union). The count moved with the extraction box's phase, so it was read as a property of the lattice, and a phase sweep
was built on top of it.

**Rule.** An integer key is computed in a width that cannot overflow on the largest array the repo builds. And a count that
moves with a parameter is tested against a case whose answer is known before the parameter is blamed.

**Instrument.** `core/blend1.py` `mesh_report` (keys widened); `core/formcheck1.py` edge counters.

**Falsification.** A closed torus at n=400 (160,000 faces, well above the wrap point) must read 0 non-manifold; before the fix
it read non-manifold on a body that is closed by construction.

**Guard.** `core/test_meshcount_int32.py` (in the gate).

**Source.** `core/test_meshcount_int32.py` docstring, fault at core `54c7b59`; the phase retraction in `README.md` provenance.

## F04. A windowed count quoted as the population's

**Fault.** A windowed number was reported as the whole population's. A view's tonal range was quoted as the panel's: 25.8 grey
levels of a 137-level view, 18.8 per cent of it. In the same night a count that depended on set iteration order disagreed with
itself (112 of 3,556 edges against 110 of 3,552 for the same config and inputs).

**Rule.** Any metric that counts something inside a window prints its fraction beside the count, in the same line.

**Instrument.** `core/window1.py` `fraction_line()`, `range_line()`, `window()`, `window_mask()`.

**Falsification.** `core/test_window1.py`; the 137-level case is the measured instance recorded in `range_line`'s own docstring,
and it is the case the line is asserted against.

**Guard.** `core/test_window1.py` (in the gate).

**Source.** `LOG_render.md` pixel rule and `LOG_toolbox.md` 15:50 (`core/window1.py`).

## F05. An instrument measuring its own setup and calling it a result

**Fault.** Seven instrument defects in one table, every one of them failing toward a plausible number: `frame_error` compared
two DIFFERENT up vectors at 89.58 deg and reported it as frame error; the density field was declared along the carrier and
measured across it; "13 joints" was printed as 13 blocks (fourteen joints make thirteen voussoirs); every degree of tangent
error sat at the two ends (arch interior 0.0001 deg) and read as the whole story; `surf1.curve_points` parameterises a
Catmull-Rom by arclength AFTER evaluating it, so its samples are not the curve's own parameter; the frame's end tangents were
one-sided chords of its own samples (20.13 deg on the near-reversal path, invisible to a finer reference); a closed curve's
stencil wrapped by the wrong modulus (0.15 deg of tangent error on a circle, read as a property of the curve).

**Rule.** An instrument that measures its own setup and reports it as the subject is the commonest instrument fault. Ends and
interior are reported separately, a sample parameter is the curve's own, a tangent comes from the curve and not from the
samples, and every measured helper states its limit in its docstring.

**Instrument.** `core/kernel1.py` `rmf()` (Wang double reflection) and the `frames()` methods; `core/surf1.py` `curve_points()`,
`frames()`.

**Falsification.** `core/test_kernel1.py`: RMF roll about 0 against Frenet's 180 on an inflection; a torus knot's closure
residual against its solid angle (under 0.5 deg); each of the four degenerate-tangent fallbacks firing and leaving an
orthonormal frame; a no-extent path RAISING rather than returning nan; and that no identifier in `kernel1.py` names a body.

**Guard.** `core/test_kernel1.py` (in the gate).

**Source.** `LOG_kernel.md` 01:05 "INSTRUMENT DEFECTS THE TABLES CAUGHT (permanent list)"; 00:52 frames.

## F06. A test whose passing case is guaranteed by construction

**Fault.** The form lane's key-mode acceptance test asked that identical circular sections read zero curvature everywhere. It
passed at 3.5e-18 on 9,696 points and it could not fail: identical keys give a constant, and a constant has no step to find.
The defect it was written for was real and lived in the second derivative.

**Rule.** Find the quantity the construction does NOT determine and assert on that. An assertion that holds to rounding on every
input, including the inputs that should break it, is the identity restated in the language of a measurement.

**Instrument.** `core/keys1.py` `jumps()` (the jump in each order at a key), `residual_jump()`, `overshoot()`, `report()`. A
30 to 50 to 30 mm section reads slope jumps 0.067 and 0.13 on linear, curvature jumps 1.332 and 1.599 on pchip, and C2 at
5.98 mm of overshoot: three modes, three distinguishable numbers.

**Falsification.** Keys that DIFFER, which the old test never used. The separation above is the observed one; the old test's
green line is the same on all three modes, which is the point.

**Guard.** Nothing. `scripts/probe_key_modes.py` is a probe, not a pin. `LOG_toolbox.md` 21:03 states the rule: an instrument
with no pin is a script.

**Source.** `LOG_toolbox.md` 19:45 and 21:03.

## F07. An empty body read as closed and manifold

**Fault.** `bool1.check` on an empty mesh answered `closed True`, `manifold True`, 0 boundary edges. A cutter swallowed the
whole body, `subtract` returned an empty mesh, and every closure question passed on a body that was not there.

**Rule.** A check must be able to say no. "No faces" is its own verdict, not a pass, and a caller that asks "is this closed"
must not be able to pass on nothing.

**Instrument.** `core/bool1.py` `check()`: verdict `EMPTY`, `closed False`, `manifold False`, `why='no faces: an empty mesh
makes no closure claim'`.

**Falsification.** `core/test_bool1_empty.py`, which asserts the EMPTY answer and was red before the fix.

**Guard.** `core/test_bool1_empty.py` (in the gate).

**Source.** `scripts/pins.txt` (the pin's own line); `scenes/trimbool1_bodies.py` hit it when a cutter swallowed the body.

## F08. Closure read as solidity

**Fault.** Two overlapping closed boxes read `SOLID`. `check()` was answering closure (every edge used twice) and callers were
reading solidity, so the summed volume read 16,000 against an analytic union of 12,800.

**Rule.** Closure, solidity and hollowness are three questions. A body with more than one shell is SOLID_HOLLOW only when every
extra shell is an opposite-signed cavity with a vertex inside its container; anything else is a refusal that carries the
component count and the volumes.

**Instrument.** `core/bool1.py` `check()` and `_classify_components()`: `SOLID`, `SOLID_HOLLOW`, `MULTI`.

**Falsification.** `core/test_bool1_components.py`: two 20 mm boxes offset 8 mm read MULTI with components 2 and the volume
shown 3,200 above the analytic union; controls are a single box SOLID, a hollow shell SOLID_HOLLOW at 7,784, an inverted shell
outside the first MULTI, and two disjoint shells MULTI. Red before the fix (SOLID, components None).

**Guard.** `core/test_bool1_components.py` (in the gate).

**Source.** `scripts/pins.txt`; `docs/DEFECT_FAMILIES.md` family F7 for the attribution shape.

## F09. A folded offset that still reads closed and manifold

**Fault.** An inward offset past the safe distance folds the surface, and the folded body is still combinatorially closed and
manifold, so `bool1.check` reads it clean. Both signs bind: an inward offset collapses a convex region of radius r at t = r and
folds a concave region of radius R at t = R.

**Rule.** A topology check cannot see a fold, so the refusal belongs before the boolean and not after it, and the safe distance
is the smaller of the two radii rather than the one the caller had in mind.

**Instrument.** `core/thick1.py` `inverted()` (faces whose normal turned over, plus the minimum dot) and `offset_report()`,
which refuses naming t and the ratio it was asked for.

**Falsification.** `core/test_thick1.py` and `core/test_shell_wall.py`. The fold detector was forced to return (0, 1.0), that
is blind to every fold, and the pin printed "FAILURES PRESENT (9 checks)" before being restored.

**Guard.** `core/test_thick1.py`, `core/test_shell_wall.py` (both in the gate).

**Source.** `LOG_kernel.md` 10:52 (the three pins broken at the thing they assert); `core/thick1.py` docstrings.

## F10. An AABB overlap used as a distance bound, and a prefilter allowed to decide the answer

**Fault.** `spatial1.TriIndex.nearest()` grew its search radius only while the shortlist was EMPTY, so a point could take a
finite answer from a triangle outside the searched radius and stop growing while a nearer triangle sat outside the box. One of
300 points got the wrong triangle, and no timing would ever have shown it. Beside it: a prefilter that is allowed to decide the
answer is not a prefilter, only the exact test returns a number.

**Rule.** A box overlap is not a distance bound. Grow while the ANSWER is farther than the radius searched, and let only the
exact test produce the value. A helper like this is handed the ray's length, because the same code is 19x faster on a 10 mm
ray and 0.2x on a 0.5 m ray.

**Instrument.** `core/spatial1.py` `TriIndex.nearest()` (growth condition), `ray_first_hit()`, `point_tri_dist2()`;
`TriGrid.nearest_tri()`.

**Falsification.** The 300-point case that produced one wrong triangle before the growth condition; and the cost split, 5,000
rays 10 mm long indexed 0.22 s against 4.3 s brute (19.1x) while 5,000 rays 0.5 m long indexed 23.4 s against 4.3 s brute
(0.2x), which is the argument for handing the ray its length.

**Guard.** Nothing. `scripts/probe_triindex.py` is a probe; there is no `core/test_spatial1.py` and `scripts/pins.txt` does not
name the index.

**Source.** `LOG_toolbox.md` 19:43.

## F11. The reference was the fault

**Fault.** A 12 mm residual between the kernel's cap and an independent reference was chased through the field, the search, the
floor and the apex before the reference itself was read: the half-extents were swapped in the instrument. Earlier in the same
night the blend's "wrong" volume was the arc used as its reference.

**Rule.** When a residual is stable, suspect the reference before the subject. An instrument that carries a closed-form control
has to be built so the control can go red, and the control is part of the instrument.

**Instrument.** `scripts/hub_arm_ref_check.py`: two half-planes at 90 and 52.1 degrees have an exact answer (an arc of radius R
about a closed-form centre) and both operators must read zero there; they read 6.2e-13 mm. The junction part verifies the true
ball centre against the exact primitives before measuring anything, and prints the fitted radius beside the measured one, never
instead of it.

**Falsification.** `scripts/hub_curvature_scaling.py` (in `scripts/pins.txt`): the flat control at Rb = 1e6 must realise the
nominal radius 10.000 for every hub radius, the 90 degree crease must be exact at Rb 40 to 320, and the fitted centre must land
on the true centre. That control caught two errors in the instrument before any number was believed.

**Guard.** `scripts/hub_curvature_scaling.py`, `scripts/hub_arm_ref_check.py` (both in the gate).

**Source.** `LOG_kernel.md` 17:22 ("CORRECTION: the 12 mm residual is MY REFERENCE, not the kernel") and 17:24;
`LOG_blend.md` p26.

## F12. A solve that closes to a place touching neither operand, with every counter reading zero

**Fault.** The fillet's centre solve closed to a place that touches neither operand: near the wall-side tangency it returned
-32.805 / -19.878 / -5.168 where the reference says -0.008 / -0.010 / -0.012, centres 42.8, 29.9 and 15.2 mm from a point
10.01 mm off the true arc. And `fallback_points` and `domain_refusals` both read 0 after three false centres, so the failure
was invisible to the counters built to see it.

**Rule.** A root is not a solution because the solve converged to it: the centre must belong to P. Solve from P and from a
nudged P and refuse when they land on different roots, and count the refusal, because a silent fallback is a number with no
provenance.

**Instrument.** `core/skin1.py` `_solve_centre()` and `_fillet_centre()` (the two-start rule, refusing on a second root and
counting it), with the fallback counters on the record.

**Falsification.** `core/test_skin1_false_centre.py`: near the wall-side tangency at s = 0.96 of the 52.101 degree arc the old
operator reads -32.805 against a reference of -0.008; the control at s = 0.90 passes at 1.9e-10, so the test can pass where the
operator is right; the third check asserts the invisibility itself (both counters 0 after three false centres). It was RED ON
PURPOSE and is green since the two-start rule, and the `expected_red.txt` line came out with it.

**Guard.** `core/test_skin1_false_centre.py` (in the gate).

**Source.** `scripts/pins.txt`; commits `2bd7331b` (the two-start rule), `a57374dc`, `1e528f31`, `314f084c`, `a14ef813`.

## F13. A value landing exactly on the boundary of what the arithmetic can produce

**Fault.** A coverage guard reported EXACTLY 50.0 per cent on both lost faces, and two faces agreeing to the digit was read as a
consistent geometric finding. It was a convention: the numerator measured a parallelogram's area and the denominator a HALVED
area, so the ratio could never exceed 0.5 and both faces were reporting the guard's own ceiling.

**Rule.** Before believing a value, ask what convention would produce exactly that boundary. If one exists, the value is
uninformative until the measure is rebuilt so the boundary moves or disappears, and then measured again.

**Instrument.** None. The measure was rebuilt by hand and the rebuild is not in `core/`.

**Falsification.** None that a gate runs. The test the family doc names is the rebuild itself: a quantity whose ceiling is a
property of the geometry lands at different values on different cases and never exactly at the arithmetic edge.

**Guard.** Nothing.

**Source.** `docs/DEFECT_FAMILIES.md` family F4, instance 1 (trim/boolean-surface lane, 2026-12-05).

## F14. A sequence that converges cleanly to a biased limit

**Fault.** `cap_mesh_lens` converged second order at a 0.248 ratio over K = 10/20/40/80 to an extrapolated 1,885.902, which was
6.46 mm3 (0.34 per cent) BELOW a direct quadrature of the same surface (1,892.3590). The lens sequence had been the reference
for every volume in the lane, including the boolean lane's "analytic" operand, for a whole night.

**Rule.** A converging sequence is evidence of nothing unless the limit is checked by a second route that shares none of the
method's machinery, and the LIMIT is what gets compared, not the sequence. The second route has to be rebuildable from its
record, or the project has one instrument written down twice.

**Instrument.** `scripts/test_quad_analytic.py`: the quadrature against a CLOSED FORM (a plane over a disc = k*c*pi*r^2).

**Falsification.** The analytic case itself: the straddling-cell rule is first order (ratios 0.55), so the reference the
shell's tolerance is judged against carries an O(h) bias of 9.5e-3 on a volume of 0.785 at N=200. That finding came out of the
pin, not out of the lens.

**Guard.** `scripts/test_quad_analytic.py` (in the gate).

**Source.** `docs/DEFECT_FAMILIES.md` family F3 and F8, instance 1 (commit `75d7389`); `scripts/pins.txt`.

## F15. A bin that catches one vertex reports a narrower body

**Fault.** A width row read off the MESH, with a bin that catches one vertex, was used to measure an envelope. It fails
silently and always in one direction, toward "the body is narrower than it is", and its error was 44.60 mm, larger than any
defect it could have found.

**Rule.** An instrument whose error exceeds the defect it is looking for is worse than no instrument, because it still
produces a number. Measure the thing at the level it exists (an envelope from the envelope, not from the mesh that samples it),
and when a width instrument is rejected, record the rejection with its sweep.

**Instrument.** None. The instrument was rejected, and the rejection is a log entry.

**Falsification.** The bin sweep that produced 44.60 mm on a body whose envelope is known; it is the number that rejected the
instrument.

**Guard.** Nothing.

**Source.** `LOG_face.md` "A REJECTED INSTRUMENT, with the bin sweep" and "THE LAW: A BIN THAT CATCHES ONE VERTEX REPORTS A
NARROWER BODY".

## F16. A verdict that does not name its arm or its code commit

**Fault.** The exact self-intersection arm existed for eight minutes without its pierce filter, and a number measured inside
that window was invisible to any commit-time check, because the verdict line did not say which arm or which code produced it.

**Rule.** A verdict prints its own arm and the commit of the code that produced it. A verdict that names neither is a number
with no instrument behind it, and an unstated arm is loud rather than blank.

**Instrument.** `core/formcheck1.py` `arm_label()` (prints `exact+pierce@0f4f806`, or `ARM UNSTATED`) and `code_commit()`
(short hash with `-dirty`, `nogit` when git cannot answer).

**Falsification.** `core/test_verdict_arm.py`: the pin goes red if a line can ever print without an arm, which is exactly the
state the arm was in between 15:09 and 15:17.

**Guard.** `core/test_verdict_arm.py` (in the gate).

**Source.** `scripts/pins.txt`; `LOG_toolbox.md` 19:33; `core/formcheck1.py` `code_commit` docstring.

## F17. A count of a continuous fault quoted as a census

**Fault.** A count of a continuous fault is a sampling rate, and it understates in proportion to the sampling. The volute
count of 4 was a lower bound on a gap present at all four corners; a leaf series 8, 6, 4 was a lower bound with a trend. The
direction that costs is treating the sample as the fault, which makes a defect look smaller than it is.

**Rule.** A sampled maximum is a lower bound: print "at least X, sampled here, on this body". A count of a continuous fault
prints the sampling that produced it beside it.

**Instrument.** `core/window1.py` `fraction_line()` for the population, and the stamping convention in `prov1.stamp()` for the
body. There is no instrument that refuses an unqualified count.

**Falsification.** None. The convention is enforced by review, and the commit that states it (`d76c8dcc`, "sampled maxima are
lower bounds: at least X, sampled here, on this body") is the only record.

**Guard.** Nothing.

**Source.** `LOG_capital.md` "LAW: a count of a continuous fault is a SAMPLING RATE".

## F18. An artefact of the assembly read as a property of the body

**Fault.** Three instances in one lane in one night. Eight corner boundary edges carried for two hours as a non-planar corner
of the cap: the cap had been split into two halves because one patch routine needed a star-shaped region, and the 8 edges were
the two seam endpoints of a seam that did not have to exist. An interpolant of the loop read as a sample of the loop: seam
endpoints interpolated along the chord gave z - 10 = +0.00778 and +0.02159, quoted as the loop's own heights at the corner,
where the loop's samples are on the plane to 9.255e-13. A parameter map assumed rather than measured: a 3D edge midpoint
projected through h(x, y) when the patch's uv is not (x, y), producing volumes of -7.95e7 and inf, and supporting a
bisect-shell table that was withdrawn.

**Rule.** For every feature of the result, ask what in the ASSEMBLY would produce exactly that feature, then delete that part
of the assembly and see whether the feature goes with it. A workaround lives in the harness, where it is invisible: a
workaround in a tool is read every time the tool is read, and the caller is the thing everybody assumes is honest.

**Instrument.** None in `core/`. The test is the deletion, and it is performed by hand.

**Falsification.** The deletion itself: built as two whole-loop patches, the body is closed with 0 boundary and 0 non-manifold
edges at every refinement level, and second order at a third of the faces.

**Guard.** Nothing.

**Source.** `docs/DEFECT_FAMILIES.md` family F7, instances 1 to 3 (trim/boolean-surface lane, 2026-12-05).

---

# B. The construction was wrong, and what catches it

## F19. An identifier used after the array it indexes has been rebuilt

**Fault.** `trimbool1.patch_tri` keyed its collinear-boundary-sample table by ORIGINAL loop indices while ear-clipping returns
POSITIONS in the reduced ring. The lookup almost never matched, the samples between reduced vertices were dropped, and a seam
that is straight in parameter space but curved in 3D became a straight chord. Both halves of a two-patch shell dropped it the
same way, so neither half looked wrong on its own.

**Rule.** For every identifier that crosses a rebuild, say which array it is an index INTO, and check that the two arrays have
the same length and the same order. If the answer is "it was built from the same polygon", check whether the polygon was
reduced in between. Key by the edge, not by the position in a list that has since been reordered.

**Instrument.** `core/trimbool1.py` `patch_tri()` (crossings keyed by the edge they lie on), `seam_gap()`.

**Falsification.** The seam route's order: first order (0.48 ratio per doubling) with the broken key, second order (0.28) once
fixed. `core/test_patch_tri.py` is the F1 fix's own pin, and `core/test_patch_tri_boundary.py` holds three defects in one
place: rim indices into the input loop used as indices into V (IndexError on a small region, interior vertices on a large
one), the collinear-run reinsertion running `break` after the FIRST edge of a triangle with a run (one run per corner triangle
dropped), and fanning from a corner producing faces with exactly zero area in parameter space that carry 3D area with no uv
footprint. The ratio is asserted below 0.35.

**Guard.** `core/test_patch_tri.py`, `core/test_patch_tri_boundary.py` (both in the gate). `core/test_patch_tri.py` was itself
outside the pin list until `scripts/check_pins_coverage.py` named it: the second invisible pin of one night.

**Source.** `docs/DEFECT_FAMILIES.md` family F1, trim/boolean lane instance; `scripts/pins.txt`; commit `eccedb7` (local
`4367bda`).

**Discrepancy.** `docs/DEFECT_FAMILIES.md` numbers two different instances "4" inside F1 (one under the boolean lane, one under
the trim/boolean-surface lane), so a reference to "F1 instance 4" does not identify one fault. Cite the commit, not the number.

## F20. A check with a bypass is not a check

**Fault.** The trim's loop refusal existed and was correct, and the body that failed in the log had been built by calling
`TrimmedPatch` directly, past the check.

**Rule.** The check lives in the constructor, not in a helper a caller may skip. A route that bypasses it is a named method that
demands a reason, and the reason is recorded with the object.

**Instrument.** `core/trim1.py` `TrimmedPatch.__init__()` (validates the loop), `validate()`, `TrimRefusal` with a kind and a
count, and `TrimmedPatch.unchecked(..., why)` as the only bypass.

**Falsification.** `core/test_trim1.py`: the recorded saddle loop with 12 self-crossings is refused by both entry points with
the count and the crossing points, and the CONSTRUCTOR refuses it too; plus a doubled segment (invisible to any sign test) and
an intersector branch closed in 3D and open in uv.

**Guard.** `core/test_trim1.py` (in the gate).

**Source.** `scripts/pins.txt`; `LOG_trimbool1.md`.

## F21. Two independently meshed caps welded into bowties

**Fault.** Cutting one region and meshing both sides separately, then welding, produced bowtie vertices: 4 at refine 2, 44 at
refine 3, 240 at refine 4. Each side was valid alone.

**Rule.** A seam is shared or it is not: crossings are keyed by the edge they lie on so both sides take the same vertex id and
the same seam segment, and a cut whose two sides disagree about their seam edges RAISES instead of returning a cut that only
looks shared.

**Instrument.** `core/cutconform1.py` `cut()` (refuses on differing seam edge sets), `pair_bowties()`, `rim_plane_solver()`.

**Falsification.** `core/test_cutconform1.py`: zero bowtie vertices at refine 2/3/4, the seam refines with the cell (134/277/556
vertices), and both controls are carried: the old route welded as a body KNOWN to have 44 bowties (so a blind detector fails
the pin) and one patch as a body known to have none.

**Guard.** `core/test_cutconform1.py` (in the gate).

**Source.** `scripts/pins.txt`; `LOG_trimbool1.md`; `LOG_bool1.md`.

## F22. A malformed loop that passes every topology check

**Fault.** A trimmed patch built from a malformed loop is closed, manifold and PASSES the trimmed-boundary audit. No topology
check separates it from a good body, and the two faults that matter (a trim honoured at 1.245 mm against one ignored at
39.137 mm) read identically in every count.

**Rule.** Where topology cannot separate two bodies, the separating measurement is a DISTANCE in cells, and it is asserted on
both a body that honours its trim and a body that ignores it. A pair of pins that keeps the hole visible is worth more than a
check that closes it.

**Instrument.** `core/trimbool1.py` `loop_integrity()` (refusals by kind with counts) and the trimmed-boundary audit's
per-boundary distance.

**Falsification.** `core/test_trimbool1.py`: honoured trim 1.245 mm = 0.25 cells, ignored trim 39.137 mm = 7.83 cells, and
BOTH bodies closed and manifold, asserted as the hole; the malformed-loop body is asserted to pass the audit; the chord-crossing
body is the control and it still fails (8 boundary edges), and the pin asserts that too. The failure was kept, not fixed, so
neither half can be read alone.

**Guard.** `core/test_trimbool1.py` (in the gate).

**Source.** `scripts/pins.txt`; `docs/DEFECT_FAMILIES.md` F9 corollary.

## F23. An open cage that returned a partial body

**Fault.** `subdiv1.mesh_at` would return a mesh from an open cage, so a caller could build a body from a cage that is not a
solid and get a partial surface with no refusal.

**Rule.** A subdivision surface is defined on a closed cage; an open cage is refused BY NAME, and the target selector returns
the lowest level that meets the tolerance rather than the level the caller guessed.

**Instrument.** `core/subdiv1.py` `mesh_at()` (`NotACage`), `cage_check()`, `target_rel()`, `chord_error()`, `orient_quads()`.

**Falsification.** `core/test_subdiv1.py`: an open cage is refused by name and `mesh_at` returns no partial body; the limit
stencil is invariant under subdivision (0.0) and subdivision converges to it (7.7e-4 at 3 levels, 3.6e-6 at 6); chord error
falls more than 2.5x per level; the target selector returns the LOWEST level meeting it; one reversed quad is found (4 flipped
edges) and repaired by flipping exactly 1 face; a freeform stitch is exact (measured gap 0.0, not a weld).

**Guard.** `core/test_subdiv1.py` (in the gate).

**Source.** `scripts/pins.txt`.

## F24. A detector that reported 0 bowties on a mesh with 4

**Fault.** The first vertex-fan detector joined two fans at a vertex through a path elsewhere in the mesh and reported 0
bowties on a mesh that has 4. No edge test sees a bowtie, and its chi is odd, so every cheaper check was green.

**Rule.** A detector is pinned on cases with known answers, both ways: a known bowtie is found, a known solid has none, and no
edge test is allowed to stand in for it. A detector that has only been run on clean bodies has not been tested.

**Instrument.** `core/fanbowtie1.py` `fans()`, `report()`, `signed_volume()`.

**Falsification.** `core/test_fanbowtie1.py`: a known bowtie is found, no edge test sees it, its chi is odd, a known solid has
no bowtie. The eagle BODY case is `core/test_fanbowtie1_body.py`, which builds the body (22 s) and is NOT in the gate: it is a
baseline run by `pins.py --all`.

**Guard.** `core/test_fanbowtie1.py` (in the gate); the body case is guarded by nothing at commit time.

**Source.** `scripts/pins.txt`; `LOG_eagle.md` 08:24 and 08:58.

## F25. A declared feature thinner than the grid can represent

**Fault.** A 1.2 mm vane at a 6 mm cell extracts an empty mesh; a 24 mm post at h 0.0437 m is 0.55 cells and cannot be unioned
into a 50 mm rail. Both were declared dimensions that the grid could not carry, and the build said nothing until the mesh
came back wrong. The capital added the second half: the declared number flatters, 1.74 cells measured on the wall against
comfortably above two on the declaration.

**Rule.** A declared feature thinner than two cells is refused BEFORE the build, with the cell and h both printed so a wrong
convention is visible in the message. And the cell count is refused unless the same name has been MEASURED in the same run: a
count for a declared dimension is a count for a wall that may not have been built.

**Instrument.** `core/precond1.py` `feature_cells()` (raises `PreconditionError`, and refuses when
`declared_vs_measured()` has not been called for the same name in the same run), `cells()`, `declared_vs_measured()`.

**Falsification.** `core/test_precond1.py`; and the case in `LOG_form.md` 16:19, "the feature_cells refusal caught this scene".
The refusal message itself is the falsification: it names the feature, h, the cell and the cells measured, and it prints the
cell and the thickness that would pass.

**Guard.** `core/test_precond1.py` (in the gate).

**Source.** `LOG_toolbox.md` 15:39 and 16:15; `LOG_form.md` 16:19; `core/precond1.py` docstrings.

## F26. A wall declared on an exact multiple of the cell

**Fault.** A wall or offset that lands exactly on a cell multiple puts the isosurface on grid nodes, which is a different
surface-nets case, and a declared wall and a built wall that are merely close read as the same number.

**Rule.** A declared wall is nudged off the grid deliberately, and a wall and a cell that are coincident are reported as such
rather than measured through.

**Instrument.** `core/precond1.py` `wall_on_grid()` (returns ratio, nearest integer, off_by_cells), `nudge_off_grid()`,
`coincident()`, `solid_gap()`, `outline_normalisation()`.

**Falsification.** `core/test_precond1.py`; `core/test_declared_wall.py` and `core/test_wall_ray.py` for the wall's own
measurement.

**Guard.** `core/test_precond1.py`, `core/test_declared_wall.py`, `core/test_wall_ray.py` (all in the gate).

**Source.** `LOG_toolbox.md` 15:39, 15:44, 15:48.

## F27. A coplanar cap union that asked for 1.9 GB and died

**Fault.** A 112-triangle cylinder and a 192-triangle box with caps coplanar at z=52, both closed and manifold, asked for
1.9 GB and the kernel killed the process. Cause: 17,070 vertices at weld tolerance 2.22e-4 carry 146,999,180 pairs within
tolerance, because the coplanar cap is cut into thousands of pieces sharing boundary vertices, and `query_pairs` materialises
that list.

**Rule.** Count before allocating. A refusal that costs nothing and comes first is the right shape for a degeneracy, and the
refusal says which degeneracy it is, so the caller fixes the geometry rather than raising a limit. A kernel kill is an outage
for every other lane on a shared box.

**Instrument.** `core/bool1.py` `weld()`: `tree.count_neighbors()` for the same number without building the pairs, then
`SizeRefusal` naming the pair count, the tolerance, the vertex count and the limit (`MAX_WELD_PAIRS`), stating that the pair
list was NOT built.

**Falsification.** `core/test_bool1_sizerefuse.py` drives the chair lane's repro (`tests/data/bool1_coplanar_cap.npz`) and
requires the refusal instead of the kill.

**Guard.** `core/test_bool1_sizerefuse.py` (in the gate).

**Source.** `scripts/pins.txt`; commit `8baffb9` (the coplanar union refuses).

## F28. A retry that moved the operand and did not say so

**Fault.** The boolean's retry nudges the SECOND operand by 1e-5 x scale x attempt, up to 4e-5 x scale over four attempts, and
does not undo it. A result from a nudged attempt is the solid of the operand as passed in, MOVED, and nothing in the result
said so.

**Rule.** A retry that changes the input is a declared shift, reported unconditionally (zero when none was taken), and the
boolean is deterministic in the ways that matter: twice in one process, and in fresh processes at different hash seeds.

**Instrument.** `core/bool1.py` `_bool2()` (the retry ladder) and `declared_shift()`, which returns the shift unconditionally.

**Falsification.** `core/test_bool1_shift.py` (7.7 s): the chair lane's hub+arm repro in `tests/data` must refuse with boundary
edges named and declare no shift; determinism is pinned in one process and in fresh processes at `PYTHONHASHSEED=1` and `2`,
which is what catches anything keyed to process state.

**Guard.** `core/test_bool1_shift.py` (in the gate).

**Source.** `scripts/pins.txt`.

## F29. A gate whose accept path had never been seen

**Fault.** On every real body measured (hub+arm, four multipliers 3/10/30/100) all re-weld candidates were refused for open
edges first, so the volume condition was never reached. The gate had only ever been observed saying no: clean topology with
the wrong volume is the case that had never occurred naturally.

**Rule.** A gate whose accept path has never run is half a gate. Drive the real ladder with a stub at the operand boundary so
both arms are observed, and assert that the ladder STOPS on acceptance instead of trying the remaining multipliers.

**Instrument.** `core/bool1.py` `_bool2()` re-weld ladder and its volume condition (`OUTPUT_TOL_VOL`).

**Falsification.** `core/test_bool1_reweld_gate.py`: a clean candidate at `|dV|/V` 2e-4 (twice `OUTPUT_TOL_VOL`) is REFUSED; a
clean candidate at 5e-7 is ACCEPTED, `LAST` names its multiplier, and the ladder stops there. Neither condition is
re-implemented in the test.

**Guard.** `core/test_bool1_reweld_gate.py` (in the gate).

**Source.** `scripts/pins.txt`.

## F30. A cap taken from the section's bounding box, and the check that then refused its own input

**Fault.** The round cap was a half-ellipsoid of the section's BOUNDING box, so the capital's leaf passed h=30 mm on a 10 mm
wall and every leaf ended in a lens 56 mm thick, 5.6x the wall. The first fix REFUSED non-elliptical sections, which stopped
the eagle's egg trunk (3.99 mm off, 5.4 per cent) and its wing airfoil (46.5 mm, 238 per cent), objects that build fine.

**Rule.** A check on a derived quantity must not refuse the input it was derived from. A cap follows the outline and is flat
only when the caller asks for flat; the dome is only where the section really is an ellipse. And a pin asserts the FIELD, not
the flag: a pin that asserts some flag equals 1 is testing a label.

**Instrument.** the sweep's cap in `core/core41.py` `sweep_field(..., cap=, cap_follow=, shape=)`, asserted through the
field. `cap_follow` is the per-call switch and it is authoritative; `SWEEP_CAP_LIMIT` is a deprecated seed kept only so a
scene that assigns it still builds.

**Falsification.** `core/test_cap_ellipse.py`: on a SQUARE section the two caps differ by millimetres at the same point, the
section-following cap reaching `sqrt(2)*sc*w` along the diagonal where the dome reaches `sc*w`, so a cap that is secretly the
bounding box fails the pin. The pin is asserted in both directions.

**Guard.** `core/test_cap_ellipse.py` (in the gate).

**Source.** `core/test_cap_ellipse.py` docstring; `LOG_kernel.md` 15:38, 16:38, 16:55, 17:00.

## F31. A terminal leaf that does not taper

**Fault.** The tree's leaves ended in a blunt stub: 0.329 m on a 0.454 m trunk. A branching structure can be closed, manifold
and structurally wrong at the same time, and no mesh check sees it.

**Rule.** Every terminal leaf tapers below a declared fraction of its parent's radius, and every offender is reported with its
leaf radius, its parent's radius, the ratio and the coordinate. Zero-length branches are a defect and not a population
question, and the root is not a leaf.

**Instrument.** `engine/graph.py` `terminal_radius()`, `report_terminal()`; the graph carries parent, r0, r1 and columns so
the check lives with the structure it checks.

**Falsification.** `core/test_terminal_radius.py`.

**Guard.** `core/test_terminal_radius.py` (in the gate).

**Source.** `README.md` (engine section); `LOG_toolbox.md` 16:19, 16:24, 16:25.

## F32. A threshold comparison that is never evaluated

**Fault.** A declared threshold comparison that is never reached is indistinguishable from one that passes: two faults with
two different fixes (never within an order of magnitude, and never evaluated at all) read the same in a report, and an empty
scan reads as clean.

**Rule.** Every declared comparison is recorded with its margin, ranked by how close it came, and classified: IN CHARGE,
MARGINAL, DEAD BY MARGIN or NEVER EVALUATED. The coverage line is printed so an empty scan cannot read as clean, and the two
dead states are never merged.

**Instrument.** `engine/thresholds.py` `ThresholdRecorder.declare()`, `check()`, `taxonomy()`, `counts()`, `report()`.

**Falsification.** `core/test_thresholds.py`.

**Guard.** `core/test_thresholds.py` (in the gate).

**Source.** `README.md` engine section; `LOG_toolbox.md` 16:23.

**Discrepancy.** `README.md` names the fourth state DEAD BY PATHWAY (declared, never evaluated); the code's state string is
`never_evaluated`. The meaning is the same and a report greps for the code's word.

## F33. A field offset that is not a distance

**Fault.** A wall defined as f = -12 mm measured 2.6 to 4.6 mm at the gate edges and coves. A field offset is exact only where
the field is a distance; under a fillet, a smooth subtract or a gate it is not, so the wall number was wrong where the shape
was most interesting.

**Rule.** Before a wall number is trusted, the field is re-distanced, and the wall is measured as a distance in cells against
two cell sizes. A gate that cuts a cove flat leaves a knife edge at the gate plane, which is a shape fault and not a mesh
fault.

**Instrument.** `core/offset1.py` `redistance()` (the fix, with `REDIST` in the scene), `wall_budget()`,
`cell_coincidence()`. There is NO detector for "this field is not a distance": the check was `scripts/field_ray.py`, a script.

**Falsification.** The chair's pass 3 to pass 4 comparison: the resolution floor read 1.17 mm = 0.39 cells at
[-0.228,-0.217,0.398] with 50 pairs, and 0 pairs after re-distancing; the coves went 4.37/4.60 mm to 12.02/12.06 mm median.
No gate runs it.

**Guard.** Nothing.

**Source.** `LOG_chair.md` "Gaps (named)" item 3 and the pass 3 to pass 4 change list.

## F34. A floor that says PASS without saying which condition it passed

**Fault.** The report printed "resolution floor: PASS" and nothing else, so a body clearing the two-sample condition by
0.043 mm at exactly two samples per feature read the same as a body passing by a mile. A word that cannot say which of the
two it is is the same defect as a counter that reports zero of zero.

**Rule.** A floor line names the arm that decided it, the samples per feature, and the margin to BOTH landmarks: the
representability floor (2 samples per feature, below which content is not represented at all) and the cleanly-resolved level
(6 samples, measured clean elsewhere). A vocabulary change in an instrument ships with a pin that can see it.

**Instrument.** `scripts/formcheck.py`, the resolution floor line (`FLOOR_SAMPLES` 2.0, `CLEAN_SAMPLES` 6.0);
`core/formcheck1.py` `sheet_separation()` for the floor itself.

**Falsification.** `core/test_formcheck_report.py`: eight assertion sites, one per branch, seven of the eight seen to fail
under the old bare word and the eighth under a restored dash default. `core/test_formcheck1.py` carries the vocabulary
control: a spacing above half the threshold must answer UNPROVEN, not PASS.

**Guard.** `core/test_formcheck_report.py`, `core/test_formcheck1.py` (both in the gate).

**Source.** `scripts/pins.txt`; `LOG_chair.md` 225 ("a test must not be replaced by a weaker one").

## F35. Zero fold-backs is not a pass on its own

**Fault.** A fold-back count of zero was read as a pass on its own, on a body whose wall had not been measured and whose
closest approach was never quoted. The number was true and the verdict was empty.

**Rule.** A zero count is quoted with the population it counted over and the closest approach that produced it, in cells at
two cell sizes. The verdict is the pair, never the zero.

**Instrument.** `core/formcheck1.py` `sheet_separation()` and `wall_between_components()` (opposed pairs, factor in cells,
`_role_sign()`, `_face_neighbours()`); the verdict line prints the closest approach with the count.

**Falsification.** `core/test_wall_ray.py`, `core/test_declared_wall.py`, `core/test_sheet1.py`. The chair's own record is the
measured pair: pass 3, 1.17 mm = 0.39 cells FAIL; pass 4, 9.14 mm = 3.05 cells and 9.77 mm = 2.44 cells PASS at two cells,
with the two thin spots at 9.14 mm named rather than rounded into the pass.

**Guard.** `core/test_wall_ray.py`, `core/test_declared_wall.py`, `core/test_sheet1.py` (all in the gate).

**Source.** `LOG_face.md` "RULE: a zero fold-back count is not a pass on its own"; `LOG_chair.md` pass 4 acceptance.

---

# C. The check was not there, or was not run

## F36. A number with no provenance

**Fault.** Two faults in one night. A dirty tree produced numbers that cannot be reproduced, because HEAD does not describe the
working tree. And the core moved under a running build: `commit.sh` runs `git pull --rebase` inside a live session, so any
agent's push rewrites the working tree of every other agent mid-run. One agent spent an hour chasing a "state leak between
builds" that does not exist; what changed its geometry was another agent's edit to `core/core41.py` landing at 15:39, and HEAD
alone would not have caught it.

**Rule.** Every number carries the commit it was measured on and whether the tree was clean; a dirty tree is not a number; a
build snapshots the core at process start and refuses to publish if it moved, naming both hashes. The kernel commit (the last
commit that touched the file under test) travels beside the repo commit, because the repo commit only says when a build ran.

**Instrument.** `core/prov1.py`: `snapshot()`, `stamp()`, `stamp_fields()`, `kernel_rev()`, `log_write()` and `log_append()`
(refusing `DirtyTree`), `check_unchanged()` (refusing `CoreMoved` and naming both hashes).

**Falsification.** `core/test_prov1.py`; and the live case, the 15:36 to 15:39 `core41` move that shifted a count with no change
to the scene.

**Guard.** `core/test_prov1.py` (in the gate).

**Source.** `README.md` provenance section; `LOG_toolbox.md` 16:00.

**Discrepancy.** `prov1`'s own docstring states its limit: it proves the commit and the working-tree state, nothing about a
dependency outside the repo, and it cannot see an edit committed and reverted inside one run. It catches a moved core, not a
stale idea.

## F37. A vertex count compared across kernel revisions

**Fault.** Three readings of the same collar-on head-neck case, 5,716 verts and 18 of 4,388 (0.41 per cent) on `0b825e6`;
5,830 and 16 of 4,407 (0.36) on `74391f2`; 5,718 and 18 of 4,409 (0.41) on `5a3116d`. Comparing 5,830 to 5,716 reports a
regression or an improvement that is neither: the rate has not left 0.36 to 0.41 per cent across three revisions and the count
wanders by about a hundred.

**Rule.** A count is not comparable across kernel revisions; a RATE is. Both are kept, side by side, rather than replaced.

**Instrument.** `core/prov1.py` `stamp()` and `kernel_rev()` for the revision; the rate convention is carried by the log lines
and by the counts that print their population (`core/window1.py` `fraction_line()`).

**Falsification.** None that a gate runs. The three readings are the evidence and no check refuses a bare count.

**Guard.** Nothing.

**Source.** `README.md` provenance section.

## F38. A non-manifold count set by the extraction box's grid phase

**Fault.** The same union, the same cell, the same operands, and the count went 271, 4, 6, 0 by shifting the extraction box. A
count with no phase is not comparable with another count, and a count with the WRONG phase is worse than one with none,
because it looks controlled.

**Rule.** Every non-manifold, boundary and degenerate-face count carries its grid phase unless its phase is stated, and a
declared box (`snapped_box`) is used so a design change cannot move the phase as a side effect. A phase control moves ONE of
the box and the object, never both. A field stamped for a reason that was withdrawn carries the withdrawal, or the stamp
resurrects the reason.

**Instrument.** `core/prov1.py` `phase()`, `phase_line()` (appends the withdrawal sentence by default), `snapped_box()`,
`phase_changed()`, `stamp(..., ph=...)`; `core/test_phasebias.py`.

**Falsification.** `core/test_phasebias.py`; the capital's phase control at 4.5 mm (half a cell of shift changes nothing but
the coordinates) after the stamps on every slabbled build were found to be WRONG, taken from the last slab and reported as the
grid's.

**Guard.** `core/test_phasebias.py` (in the gate).

**Source.** `README.md`; `LOG_capital.md` "SLABS CLEARED" and "LAW: a count with the wrong phase is worse than a count with no
phase"; `LOG_blend.md` (the 271/4/6/0 measurement).

**Discrepancy.** The phase axis was retracted as a fault on 2026-12-04 (int32 edge-key overflow, fixed; see F03), and
`prov1.phase_line` still prints the phase on every count with a note saying so. A reader who sees the phase without the note
concludes it is load-bearing.

## F39. A cache key that did not include the code, the environment, or the variant axis

**Fault.** Three versions of one fault. A build was served a cache entry made by different code. A scene read a
process-surroundings name (`scenes/twr1.py` read `SHELL` as a boolean flag) while the cut key excludes those names, so a build
made with it set was served an entry made without it. And a `STUDIO_`-prefixed key could be read as a mesh variant.

**Rule.** A cache key is every input that can change the output: the code stamp, the environment axis the module actually
reads, the camera, the clay flag and the variant. A name that is a render knob may not also be a mesh input, and a prefixed
key is not a variant.

**Instrument.** `core/scenecache.py` `code_stamp()`, `_axes()`, `_key()`, `_draw_key()`, `_watching_env()`, `_recorded_env()`;
`core/test_env_ambient_clash.py` (a scene may not read `HOME`, `LANG`, `SHELL` and friends),
`core/test_env_audit.py` (no name is a render knob and a mesh input; every mesh input moves the cut key),
`core/test_variant1.py` (a `STUDIO_`-prefixed key must not be readable as a mesh variant).

**Falsification.** `core/test_scenecache_key.py`, `core/test_env_ambient_clash.py`, `core/test_env_audit.py`,
`core/test_variant1.py`; the `SHELL` case in `LOG_toolbox.md` 01:26 is the one that was live.

**Guard.** All four pins are in the gate.

**Source.** `LOG_kernel.md` 18:17 ("THE CACHE KEY NOW INCLUDES THE CODE, and `core/scenecache.py` had the same fault");
`LOG_toolbox.md` 01:26.

## F40. A pin outside `scripts/pins.txt` is documentation

**Fault.** Two pins were written and pushed outside the pin list in one night: `core/test_split_loop.py` at 07:41 and
`core/test_patch_tri.py`, the F1 fix's own pin. The gate could not see either, and the lesson ("the gate can't see it") had
already been written down and did not stop the second.

**Rule.** Every `core/test_*.py` is either in `scripts/pins.txt` or recorded by name in `scripts/pins_invisible_baseline.txt`,
and a NEW invisible one fails the gate by name. The lesson does not catch it; the check does.

**Instrument.** `scripts/check_pins_coverage.py` (in the pin set), `scripts/pins_invisible_baseline.txt` (the named debt).

**Falsification.** Plant a new `core/test_*.py` and run the coverage check: it fails naming the file. Removing a line from the
baseline without adding the pin fails it too.

**Guard.** `scripts/check_pins_coverage.py` (in the gate).

**Source.** `scripts/pins.txt`; `LOG_toolbox.md` 07:58 and 18:50.

## F41. An exemption that outlives its reason

**Fault.** An expected-red exemption is a permission, and a permission outlives the fault that justified it. A test named in
`expected_red.txt` that starts passing leaves a red test permanently permitted; a test that is red and unnamed refuses the
push, whether or not it was ever green.

**Rule.** The rot check is the only thing that stops it: a listed test that PASSES fails the gate, and the reason is a claim
its owner makes, printed as a claim. A never-ran exception carries a pinned COUNT, an expiry, and one renewal with a reason.

**Instrument.** `expected_red.txt` (the register and its rot check), `never_ran_ok.txt` (count, expiry, renewed 0/1),
`scripts/pins.py`.

**Falsification.** The rot check fired on its first real occurrence (`LOG_toolbox.md` 18:50) and the registry was empty again;
a named never-ran entry whose count is exceeded is refused as loudly as an expired one.

**Guard.** `scripts/pins.py` at commit time; `core/test_pin_notrun.py`, `core/test_gate_state.py`.

**Source.** `expected_red.txt`, `never_ran_ok.txt`; `LOG_toolbox.md` 18:36, 18:50, 01:19, 01:22, 02:36.

## F42. A pin that has never been seen red

**Fault.** "0 of 61 guards have ever fired" (`LOG_toolbox.md` 19:35). A pin that has never failed is a candidate for the
"assertion that was never executed": three pins in the kernel lane had never been red, and each was then broken at the thing
it asserts.

**Rule.** A check nobody has seen fail is a sentence. Break the instrument at the thing it asserts, run it, and restore it, and
record the red. Mutation testing is the standing debt, and its size is the finding.

**Instrument.** the pins themselves, plus the assertion-count enumerator and `scripts/check_pins_coverage.py`.

**Falsification.** Three breaks, all observed: `corner1` `np.maximum(r, d)` to `np.minimum(r, d)` printed "VERDICT: 3 pass,
4 failure(s)"; `thick1`'s fold detector forced to return (0, 1.0) printed "FAILURES PRESENT (9 checks)"; `ssi1`'s `_newton`
loop `it=40` to `it=0` raised "cylinder x tilted plane is ANSWERED, one closed loop". All three restored and green in the same
run.

**Guard.** Nothing automatic. The count was later narrowed from 61 to 28 guards and 460 assertions to 370, which is the same
fault in the enumerator.

**Source.** `LOG_kernel.md` 10:52; `LOG_toolbox.md` 19:35, 19:41.

## F43. A gate unit too big to report inside the window that runs it

**Fault.** Unit pin1 was annotated at about 447 s against a 118 s window, so it could not report its own verdict inside the
window that ran it. The gate then refused before running any unit and the branch carried commits that no gate saw; a unit that
needs 24 invocations is a gate people route around, and the sizing is the bug.

**Rule.** A unit reports inside its window or it is split by what it examines. A pin with no measured cost has no price: it
sorts last, is never packed into a priced unit, and gets a MEASURE unit whose run is the measurement. A timeout is not a
failure, and a not-run unit is its own status: the verdict reads PASS ON WHAT RAN, 1 NOT RUN, and never ALL OK.

**Instrument.** `scripts/pins.py` plan and `PIN_BOUND` rule, `scripts/pin_costs.json`, `scripts/pin_state.json`.

**Falsification.** `core/test_pin_unpriced.py` (a pin that has never been measured has NO price; prose in `pins.txt` prices
nothing; route 3 needs an explicit `@cost 2.1s` marker); `core/test_pin_notrun.py` (exit 6 is not_run, 7 stays red, and the
verdict never reads ALL OK).

**Guard.** `core/test_pin_unpriced.py`, `core/test_pin_notrun.py`, `core/test_notrun_arm.py` (all in the gate).

**Source.** `ungated_commits.json` ("why_the_gate_stopped"); `LOG_toolbox.md` 21:02, 01:10, 01:15.

## F44. A refusal keyed to a string, and a cache hit written as a measurement

**Fault.** Two members of one family. A refusal that matched a STRING instead of an exit code (two instances), so the wrong
condition produced the right message. And a cache hit written as a measurement, so a served unit reported a number it had not
measured.

**Rule.** A refusal keys on the exit status, not on the text. A cache may skip a pin only if every input it read is
byte-identical, and a red, timeout or zero-assertion run is never stored; a served unit says which assertions were served.

**Instrument.** `scripts/pin_cache.py` (`core/test_pin_cache.py` for the input rule), `scripts/commit.sh` exit codes 2/3/4 (no
token, rebase conflict, token refused) with the fix printed for each.

**Falsification.** `core/test_pin_cache.py`: a helper change, a computed-path data change and a listed directory gaining a file
all MUST rerun; an unread file changing MUST NOT; a child-process pin is never cached; a red, timeout or zero-assertion run is
never stored. The cache was falsified in both directions (`LOG_toolbox.md` 04:10).

**Guard.** `core/test_pin_cache.py` (in the gate).

**Source.** `LOG_toolbox.md` 04:10, 05:47, 06:00; `README.md` start-here.

## F45. A gate that fails without naming its subject, against a tree that is not the one being read

**Fault.** The old gate died with `BadZipFile` and no filename, and three agents spent an evening hunting a corrupt file that
had already been deleted upstream. A clean working tree said nothing about it: the truncated export was a COMMITTED blob
(`8d9c2f7`, 5,891,720 bytes), and the clone was 417 commits behind, past the deletion and the gate hardening.

**Rule.** A gate names the file it refuses, and it reads the COMMITTED blob, not the working tree. A check that only ever
looks at the disk cannot see what was pushed.

**Instrument.** `scripts/gate.py` (one table per array, non-zero exit on any non-closed manifold, the failing file named);
`core/test_gate_staged.py` (the STAGED bytes of a binary this commit adds or changes, before the commit exists);
`scripts/check_tree.sh`.

**Falsification.** `core/test_gate_staged.py` against a planted truncated binary in the index; the hand-run of the blob check
on the pushed tree read 1,640 committed blobs, 0 would not open.

**Guard.** `core/test_gate_staged.py` (in the gate).

**Source.** `LOG_kernel.md` 19:33; `LOG_toolbox.md` 16:49, 16:51, 19:31.

## F46. A check that runs only inside a larger script inherits every fault of that script

**Fault.** The post-push blob check was correct and never ran: `commit.sh` printed `$DRIFT_NOTE` on the success path, that
variable is only assigned inside the `--push` branches, and `set -u` killed the script three lines after a push that had
already worked. For thirteen minutes a successful push reported itself as a failure.

**Rule.** An instrument is runnable alone, from a command, with its own exit status. A script says which irreversible things it
did, and a success path does not depend on a variable that only the other path assigns.

**Instrument.** `scripts/check_tree.sh` (a command), `scripts/commit.sh` (prints the irreversible actions it took).

**Falsification.** Running the check by hand on the pushed tree: 1,640 committed blobs, 0 would not open. The push path itself
was the red case, and it was red for thirteen minutes.

**Guard.** `core/test_commit_notoken.py` is listed in `scripts/pins_invisible_baseline.txt`: no gate runs the commit path.

**Source.** `LOG_kernel.md` 19:33; `LOG_toolbox.md` 19:33, 16:52.

## F47. A scoped result read as a universal one

**Fault.** "ALL OK, 0 FILES IN SCOPE, 0 SKIPPED BY SCOPE, 0 EXPECTED RED" is honest only with the parenthetical that says 0
pins were in scope against 20 skipped, and without it the verdict reads as a statement about the repository.

**Rule.** A scoped result carries its scope count in the same line as its verdict, and a scoped pass is closed with a full run
of the same check.

**Instrument.** `scripts/check_pins_coverage.py` and the verdict line; `scripts/check_ungated.py` (a reporting tool, explicitly
NOT a gate unit, because its exit code depends on the thing whose passing it would gate).

**Falsification.** `core/test_pin_notrun.py` asserts the verdict over a set with one NOT RUN reads PASS ON WHAT RAN, 1 NOT RUN
and never ALL OK.

**Guard.** `core/test_pin_notrun.py` (in the gate).

**Source.** `LOG_kernel.md` 19:33; `ungated_commits.json` ("_checker_is_not_a_gate_unit", "_scope").

## F48. A scene reaching for a name its module does not bind

**Fault.** Every scene is an import away from a build, so a scene that reaches for a name its module does not export fails
hours into a build, and nothing else in the repo says so. Seventeen such references were live when the check was written.

**Rule.** A static check parses every scene and every `module.name` it reaches for, without importing (importing one scene
BUILDS it). A known miss is a register entry with an owner and a seven-day expiry, not a red pin.

**Instrument.** `core/test_scene_refs.py` and `core/scene_refs_baseline.txt`: 161 scene files, 1,149 repo-module references,
17 known misses; a reference not in the baseline fails on the commit that introduces it, a line whose reference no longer
occurs fails until deleted, and a line older than seven days fails with no renewal.

**Falsification.** All three paths fired by planting one: a new scene with `S.no_such_name_xyz`, a fake baseline line, and
`calla.py`'s line backdated to 2026-11-01. Names a module supplies through a module-level `__getattr__` are skipped and the
module is named in a DYNAMIC line, so the blind spot is in the output.

**Guard.** `core/test_scene_refs.py` (in the gate).

**Source.** `scripts/pins.txt`.

---

# D. Guarded by nothing

These are the rows where a fault was found, a rule was written, and no instrument stands between the next body and the same
fault. The four below were never given an instrument at all. The other ten unguarded rows are marked in place where they
belong, and the whole list of fourteen is in "The count": four of those have an instrument that exists and that no gate runs,
which is the same state as having none, recorded so it is not mistaken for coverage.

## F49. The one dense grid: a fine cell is killed silently

**Fault.** `core12.mesh_extract` allocates one dense grid over the whole bounding box. A fine cell size on a bounded object is
killed by the box (silent, no message, no mesh), so the scene looks like it ran. The chair at h=1.5 mm and h=1.0 mm over
0.6 x 0.6 x 0.87 m: killed on a 1 GB box, twice.

**Rule.** Estimate the grid's memory before allocating, print the estimate, and refuse loudly. Tiled extraction with welding,
on one global lattice so seam vertices coincide, is the route the exams named.

**Instrument.** None. `precond1.feature_cells` guards a feature too THIN for the cell, which is the opposite direction, and
nothing guards a grid too large for the box.

**Falsification.** The chair at h=1.5 and h=1.0 mm: killed, nothing printed. A refusal that names the estimated bytes would be
the instrument; it does not exist.

**Guard.** Nothing.

**Source.** `LOG_chair.md` "NAMED GAP: one dense grid at a fine h is the project's most-hit limit".

## F50. A value located at one height, slab or call, reported at another

**Fault.** Four instances in two files: a discarded assignment, the apex sign, the cone gate, and a phase stamp taken from the
LAST slab and reported as the grid's. The same family reaches a flag: `SWEEP_METRIC` is read once at import
(`core/core41.py` line 473), but a sweep with an explicit `shape=` outline takes the exact-key branch in versions 2 and 3 alike
(the `shape is None and SWEEP_METRIC_VERSION >= 2` branch, line 695), so for that leaf the switch changes nothing. "Identical
with SWEEP_METRIC=2" was a no-op switch reported as a finding about the cheap metric.

**Rule.** A flag is not evidence until the line that consumes it is read. A value is reported at the height, slab and call it
was taken at, and a switch whose branch the input does not reach is stated as unreached.

**Instrument.** None. The instrument for this is reading the consuming line, and it is not automatable in the form the repo has.

**Falsification.** The two branch readings above are the falsification of the claim, and nothing goes red.

**Discrepancy.** `LOG_capital.md` cites lines 472 and 633-640 for these two branches; the code has them at 473 and 695. The
file has moved since the log was written, so a line number in a log is a pointer that expires, and this entry carries the
symbolic form (`SWEEP_METRIC_VERSION` at import, the `shape is None` branch) as well.

**Guard.** Nothing.

**Source.** `LOG_capital.md` "RULE: a flag is not evidence until the line that consumes it is read" and "PROJECT PATTERN,
fourth instance in two files"; `LOG_kernel.md` 17:12.

## F51. An accepted fault whose register entry was deleted

**Fault.** The eagle body carries registered bowtie vertices. The fault was accepted, registered in `expected_red.txt`, and the
registration was then deleted because `pins.py` appends every registered test to EVERY gate unit after the plan is cut, so the
22 s body build ran six times, unpriced, and did not finish inside 100 s under load. The accepted fault now lives only in
`LOG_eagle.md`, and no gate enforces anything about it.

**Rule.** An accepted fault needs a home that a gate can see, and a parked exam is not a pin. If the register cannot carry it,
the accepted fault is stated where the exam lives and the absence of enforcement is stated with it.

**Instrument.** None. `core/test_fanbowtie1_body.py` runs only under `pins.py --all`.

**Falsification.** None at commit time. The number (four bowtie vertices on the body) is re-measured only when someone runs the
body case by hand.

**Guard.** Nothing.

**Source.** `LOG_eagle.md` 08:58 ("THE ACCEPTED FAULT, RECORDED HERE BECAUSE THE GATE NO LONGER ENFORCES IT");
`scripts/pins.txt` (the commented-out body pin and the reason).

## F52. A total that sums two different quantities

**Fault.** A verdict line added two counts that measure different things and printed one number, so one junction's count and
another's were read as a single population.

**Rule.** A total that sums two different quantities is a fault: the verdict reads as one line per junction, each with its own
count and its own mechanism.

**Instrument.** None in `core/`. The rule was applied in the scene's verdict printer, where the two lines are printed.

**Falsification.** The capital's verdict line at both cells, read as two lines, one per junction. Nothing goes red if a later
edit adds them again.

**Guard.** Nothing.

**Source.** `LOG_capital.md` "RULE (Main, 5:08 pm): a total that sums two different quantities is a fault".

---

# The count

At the time this file was written:

- **52 entries.**
- **42 carry a real falsification test**: a specific input, named in the entry, that has been observed to make the instrument
  go red (or is driven both ways in a pin that is in the gate).
- **10 carry none**, because there is no instrument to go red: F13, F15, F17, F18, F33, F37, F49, F50, F51, F52.
- **14 are guarded by nothing**: the 10 above, plus four whose instrument exists but no gate runs it (F06 `keys1`, F10
  `spatial1`, F42 the mutation debt, F46 the commit path). All 14 are listed together at the top of the file, under "The
  holes, in one place", so the holes can be counted without reading the entries.

The 42 are not all equal. A falsification test is worth what its pin is worth, and a pin is worth what the gate does with it:
`core/test_selfint.py` (F01) and `core/test_fanbowtie1_body.py` (F24) both exist and neither is run at commit time, which is
the same state as having no test at all, recorded here so it is not mistaken for coverage.

# Read these three first, for a body of a type nobody has built

1. **F25, a declared feature thinner than the grid can represent.** It is the cheapest fault in the file to avoid and the most
   expensive to discover: the refusal costs a line and comes before the build, and a new body type's smallest feature is
   exactly the number nobody has checked against a cell yet.
2. **F08, closure read as solidity (with F09 beside it).** A new type is assembled from parts, and the check you trust most,
   "is it closed", answers a different question than "is it a solid". Both faults produce a clean, closed, manifold body that
   is wrong, which is the shape that survives review.
3. **F36, a number with no provenance.** The first numbers on a new body are the ones nobody can re-derive later, and a tree
   that was dirty or a core that moved under the run turns every one of them into an anecdote. Two agents lost real time to a
   moving core in one night.

The runner-up is F04: on a new type, every count is a windowed count over a population nobody has characterised yet, so a
count without its fraction is the most likely number in the file to be quoted wrongly.

# What this file does not do

It does not replace the per-exam logs, and it does not shorten them: they keep the narrative, the numbers and the evidence, and
they are the place a fault's history belongs. It does not restate `docs/DEFECT_FAMILIES.md`, which owns the mechanisms and the
cross-lane instances. And it does not claim coverage: an entry exists because a fault was written down somewhere, and the
faults nobody wrote down are not in here, which is the one gap a catalogue cannot close by itself.
