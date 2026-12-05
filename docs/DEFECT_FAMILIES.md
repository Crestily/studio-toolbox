# Defect families

Shared, cross-lane. A family entry states the mechanism in general terms; each lane lists its own instances under it with the
commit where it was fixed. No lane owns a family entry and no lane gets to quote it as "their" defect.

---

## F1. An identifier used after the thing it indexes has been rebuilt

An index, offset, key or position is produced against one array (or ring, or record set), the array is then rebuilt, reduced,
filtered or reordered, and the identifier is used against the new array as if nothing had moved. The failure is silent
whenever the stale identifier still lands inside the new array: nothing raises, a value is read from the wrong element, and
every local check on the result can pass. It is not an off-by-one and not a bounds bug - the numbers are all in range and all
plausible.

The general test: for every identifier that crosses a rebuild, say which array it is an index INTO, and check that the two
arrays have the same length and the same order. If the answer is "it was built from the same polygon", check whether the
polygon was reduced in between.

### Instances, boolean lane
1. An id resolved outside the array the record was written from. b1c5b39, correcting the 5:15 AM dupe table: face ids taken from a
   pass record were looked up in the INPUT vertex array Vm instead of the array the pass wrote them from, and every area in that table
   was wrong by up to a factor of 11300 (5:20 AM entry in docs/LOG_bool1.md).
2. Coordinates read as ids (a position passed where an index was expected). 5ba4990, the coverage guard passing `V[face]` where the
   function takes an id triple; it crashed the pipeline with `ValueError: The truth value of an array with more than one element is
   ambiguous` (5:35 AM entry).
3. A face index surviving a rebuild of the face list. OPEN, no commit: face (2836, 2453, 849) reads as fully covered by one instrument
   and as uncovered by another, because the same id triple exists in more than one pass's vertex array and the two readings resolve it
   in different ones. Stated as an open hole in docs/LOG_bool1.md (5:45 AM entry); not resolved tonight.

4. A COORDINATE identity held in the wrong frame: `_bool_once` translates the body to a canonical origin, so a point that is
   [-0.102379, 0.635522, 0.328416] in world coordinates is a different triple inside every stage output, and testing stage outputs
   against the world coordinates finds nothing at all - which is what my first two stage instruments reported (124 and 60 stage
   outputs, zero hits). The edge was found only after carrying the identity as `point - origin` per call. Same family as the
   others: an identifier that crosses a rebuild, here a rebuild of the frame. 6bd823a (the commit that named the stage), 5:56 AM
   entry in docs/LOG_bool1.md.

### Instances, trim/boolean-surface lane
4. `trimbool1.patch_tri` keyed its collinear-boundary-sample table by ORIGINAL loop indices, while ear-clipping returns
   POSITIONS in the reduced ring. The lookup almost never matched, the samples between reduced vertices were dropped, and a
   seam that is straight in parameter space but curved in 3D became a straight chord. Both halves of a two-patch shell dropped
   it the same way, so neither half looked wrong on its own. Fixed eccedb7 (local 4367bda), pinned by core/test_patch_tri.py.

---

## F2. A test body whose error can cancel is not a test body

A convergence table is only a measurement if the body's error cannot cancel between its own terms. If the discretisation
error on one part of the body is equal and opposite to the error on another, the total can sit still to nine digits while
the mesh underneath is refining normally - which reads as "the refinement does nothing" and sends the next hour into the
refinement instead of the body.

Test: break the symmetry before believing the table. One extra term in the surface (0.25 x^2 was enough here) either moves
the number or it does not, and both answers are cheap.

Instances:
1. trim/boolean-surface lane, 2026-12-05: z = sin(pi x) sin(pi y) over the unit square gave identical integrals at refine
   levels 1 and 2 (0.400000000 both). The four spoke midpoints read 0.65 / 0.55 / 0.55 / 0.65 against the level-1 pyramid's
   0.60 at all four, equal and opposite on equal areas. Adding 0.25 x^2 broke the antisymmetry and level 2 moved to
   0.424739583. Fixed nothing - the body was replaced, not the code. commit d7b9283.

---

## F3. A construction that converges cleanly to a biased limit

A converging sequence is evidence of nothing unless the limit it converges to is checked by an independent route. A method
can shrink its own discretisation error at a clean ratio and still converge to the wrong number, because the bias is not in
the discretisation - it is in the construction. The clean ratio then reads as proof, which makes this worse than a method
that visibly fails to converge.

Test: for every quantity that a method converges to, get the same quantity a second way that shares none of the method's
machinery, and compare the LIMIT, not just the sequence. Two routes agreeing is evidence; one route being smooth is not.

Instances:
1. trim/boolean-surface lane, 2026-12-05: `cap_mesh_lens` converged second order at a 0.248 ratio over K = 10/20/40/80
   (1883.1214 / 1885.2138 / 1885.7319 / 1885.8602) to an extrapolated limit of 1885.902, and that limit was 6.46 mm3
   (0.34 %) BELOW a direct quadrature of the same surface over the same loop (1892.3590, footprint 426.9009 against the
   loop's 426.8996). The lens sequence had been the reference for every volume in the lane, including the boolean lane's
   "analytic" operand figure, for the whole night. Found by building the quadrature, not by any check inside the lens.
   commit 75d7389.

Companion, same lesson from the other side: an instrument that cannot say no (a check that passes on an empty body, a
control that moves two variables, a test body whose error cancels - see F2) and an instrument that says yes convincingly
about the wrong thing (this entry) are both caught only by an independent route to the same quantity.

---

## F4. A value landing exactly on the boundary of what is arithmetically possible

A number that comes out EXACTLY at the edge of the range the arithmetic permits is not a measurement of the world. It is a
convention showing through: the formula's own construction set that ceiling, and the geometry was never consulted. The tell is
the exactness, and the exactness repeats - the same boundary value appears on independent cases, which reads like a consistent
finding and is in fact the same constant every time.

The distinction matters because a boundary value looks like a strong result. "Both failing faces are exactly 50 per cent
covered" reads as two agreeing measurements. It is one number, and that number belongs to the harness.

Test: before believing any value, ask what convention would produce EXACTLY that boundary. If a plausible convention exists,
the value is uninformative until the measure is rebuilt so the boundary moves or disappears. Then measure again: a quantity
whose ceiling is a property of the geometry will land at different values on different cases, and none of them exactly at the
arithmetic edge.

The neighbouring case is the value that CANNOT reach the boundary at all (a ratio that saturates low because the numerator
carries a units or half-factor error). Same root: the number was set by the formula, not by the body. Both are found by
asking what the measure is capable of reading before asking what it read.

### Instances
1. trim/boolean-surface lane, 2026-12-05: a coverage guard reported EXACTLY 50.0 per cent on both lost faces. Two faces
   agreeing to the digit was read as a consistent geometric finding. It was a convention: the numerator measured a
   parallelogram's area while the denominator measured a HALVED area (the reference was one triangle of the pair), so the ratio
   could never exceed 0.5 - the guard was reporting its own ceiling on every face, and the two "agreeing" faces were the same
   constant. Nothing was learned about either face until the measure was rebuilt against an unhalved reference.

Companion to F3, and the pair is worth reading together. F3 is a number that converges beautifully to the wrong limit; F4 is a
number that arrives at a limit set by the formula rather than by the body. Both are failures of the measure rather than of the
geometry, both survive every internal check the method has, and both are caught only by asking what the number is ABLE to say
before asking what it said. A converging sequence is not a measurement (F3); a boundary value is not a measurement (F4).
## F5. A result emitted only after a loop completes, so a partial run is indistinguishable from a complete one

The instrument reports its result at the END of the loop, and the first member that raises leaves the loop, so everything it did
before the raise is unreported and everything after it never runs. The run exits with a number, the number is quoted, and nothing in
the output says which part of the population produced it. This is the same failure as F3 and F2 from the reader's side: the
instrument lies not by computing wrong but by not saying what it did and did not do.

Test: for every number a harness emits, ask (a) does it name the set it counted over, and (b) is there a line proving the run reached
the end. A harness whose per-member line is printed after the work, and whose work is not individually guarded, fails both.

Instances:
1. boolean lane, 2026-12-05 7:36 AM: `core/test_bool1_perm.py` printed its per-order line only after `B.check` returned and ran the
   ladder call OUTSIDE any try, so the first order that raised killed the run. On the baseline the file printed NO per-order line at
   all, and the "4 boundary edges" in its error text - read all night as the operand's figure - was one order's (two orders' ladders
   raise with that same text). Fixed by printing each order's line before the ladder and catching per order: the same tree then
   reports all six orders, four of which raise and are marked. Consequence: the gate takes 72 s instead of 27 s, and the operand's
   per-order population exists for the first time.

## F6. A test whose assertion is algebraically implied by the construction it tests

A test that cannot fail is not a test, and the dangerous ones do not look vacuous: they compare two quantities the
construction has already forced to be equal. The tell is not the green line, it is that the assertion holds to rounding on
every input, including the inputs that should break it. Ask what implementation would make this assertion fail. If the
answer is none, the number is the identity restated in the language of a measurement.

Test: find the quantity the construction does NOT determine, and assert on that. In a hierarchy that stores detail as a
per-vertex field and re-applies the same field after a primary-form edit, the recovered field is the stored field by
algebra - Vd = B + d n, so (Vd - B).n = d - and survival reads amplitude 1.000 and relative error 3e-15 no matter what the
base can hold. The quantity the construction does not determine is whether the SURFACE has that detail between its
vertices. On the same three carriers, with the same edit, the representation error reads 1.169, 1.064 and 0.491 where the
survival test reads 1.000 three times.

### Instances
1. multires lane, 2026-12-05: Phase 3's Test 3 reported amplitude 1.000 / rel 3e-15 on a level-2 carrier, a level-3 carrier
   and a level-4 carrier for a detail band whose wavelength the first two cannot represent at all (0.79 and 1.57 samples per
   wavelength). The test passed a detail the base never carried, because the hierarchy path's recovery is an identity. The
   representation measure was added beside it and the same three carriers separate cleanly: 1.169 / 1.064 / 0.491. The
   measurement that mattered had to be a different quantity, not a stricter threshold on the same one.

Companion to F3 and F4, and all three are the same failure at different depths: F3 is a sequence that converges cleanly to
the wrong limit, F4 is a value that arrives at a limit the formula set rather than the body, F6 is a test that never had a
limit to reach because its assertion is the construction. All three survive every internal check the method has, and all
three are caught only by an independent route to the same quantity - a second measure the construction does not determine.

---

## F7. An artefact of the assembly read as a property of the body

The thing being measured is built by an assembly - a harness, a workaround, a split, a parameter map, a projection - and a
feature that belongs to the assembly is then read as a feature of the geometry. Nothing in the measurement is wrong: the
number is real, it reproduces, and it moves the way the claimed cause would move it. What is wrong is the attribution. This is
the family that costs the most time, because the artefact is stable, so every repeat measurement confirms it.

The reason it survives is structural, and it is two things. First, THE WORKAROUND LIVES IN THE HARNESS AND THE FIX LIVES IN THE
TOOL, so when the tool is fixed the workaround stays, and the artefact it creates outlives the reason for it. Second, AND THIS IS
WHY IT SURVIVES REVIEW: the harness is not only where a workaround lives, it is where a workaround is INVISIBLE. A workaround in a
tool is read every time the tool is read; a workaround in a caller is read only when that caller is read, and the caller is the
thing everybody assumes is honest. Three instances in one night in one lane is the argument for a standing check rather than for
more care. The test: for every feature of the result,
ask what in the ASSEMBLY would produce exactly that feature, and then delete that part of the assembly and see whether the
feature goes with it. A feature that disappears when the workaround is removed was never the body's.

### Instances, trim/boolean-surface lane, 2026-12-05
1. EIGHT CORNER BOUNDARY EDGES, carried for two hours as a non-planar corner of the cap: "the loop's own surface height there
   is 10.011 against the cap plane's 10.000". There is no corner. The cap was split into two halves because patch_open's
   concentric rings need a star-shaped region and a clipped half is not; patch_tri needs no such thing, so the split was never
   needed, and the 8 edges were the two seam endpoints of a seam that did not have to exist. Built as two whole-loop patches:
   closed, 0 boundary, 0 non-manifold, at every refinement level, and second order at a third of the faces. The workaround
   outlived the tool it worked around.
2. AN INTERPOLANT OF THE LOOP READ AS A SAMPLE OF THE LOOP: the seam endpoints were computed by linear interpolation along the
   loop's chord in parameter space, giving z - 10 = +0.00778 and +0.02159, and those were quoted as the loop's own heights at
   the corner. The loop's samples are on the plane to 9.255e-13. Also an F1 instance (a point used as if it belonged to a set
   it was never in).
3. A PARAMETER MAP ASSUMED RATHER THAN MEASURED: a 3D edge midpoint was projected through the height function as h(x, y) when
   the patch's uv is not (x, y), which produced volumes of -7.95e7 and inf and supported a bisect-shell table that was
   withdrawn at 06:01. The map was the harness's assumption, and the numbers were read as the method failing.

The pair worth reading with F4: F4 is a number the FORMULA could not exceed; F5 is a number the ASSEMBLY produced and the body
was credited with. Both look like findings. Neither is.

---

## F8. A reference whose own record does not reproduce its own number

An independent reference is only independent if somebody else can build it and get the same number. A recorded figure plus a
three-line description of the method is not a specification: the description leaves out every convention that moves the answer,
and the figure then reads as a fact about the body when it is a fact about a private implementation. This is worse than no
reference, because a number with a date and a method attached looks checkable and nobody checks it.

Independence is not a property of the ROUTE, it is a property of the RECORD. Two routes through the same person's head are one
route. The test: hand the written recipe to someone who has not seen the code and ask for the number back. If they cannot get it,
the recipe is a private measurement wearing a reference's clothes - and any tolerance judged against it was judged against
whatever that implementation happened to do.

The remedy is that the recipe NAMES EVERY CONVENTION THAT MOVES THE NUMBER: the rule for partially-covered cells, the grid's
origin, the sub-sampling, the weight, the integrand, and the order the boundary is traversed in. A convention that is not
written down is not a detail; it is the part of the method that decides the last digits, which is exactly the part a tolerance
is compared against.

Family: F3 (a construction converging to a biased limit), F4 (a value at the arithmetic boundary), F6 (an assertion implied by
the construction), F7 (an artefact of the assembly read as a property of the body) and this one are all failures of the
INSTRUMENT rather than of the geometry, and none of them is caught by the instrument itself.

F8 ATTACHES TO F3 AND IS NOT A SIBLING OF IT. F3's test is "get the same quantity by a second route sharing none of the method's
machinery and compare the LIMIT". F8 is the condition under which that test means anything: the second route has to be
REBUILDABLE from its record, or the project has one instrument written down twice and believes it has two. A project that adopts
F3 without F8 will do exactly that. Read every claim in this project about an independent reference through both, including the
ones made tonight: the volume quadrature and the mesher were written by the same person within a few hours of each other, so their
agreement is evidence only to the extent that the quadrature's record is rebuildable and that it reproduces a case whose answer
nobody in the project wrote - and the analytic case below shows it does not.

### Instances
1. trim/boolean-surface lane, 2026-12-05: the volume reference 1892.3590 was recorded at 07:27 with a three-line recipe (grid
   over the loop's parameter box, straddling cells sub-sampled 3x3, weight |det d(x,y)/d(u,v)| du dv, integrand z - z0). Rebuilt
   from that description alone, the same loop gives 1892.2259 at N = 200 against the recorded 1892.3261, and 1892.3539 at N = 400
   against the recorded 1892.3590 - so the two instruments AGREE IN THE LIMIT to 5e-3 mm3 while disagreeing by 0.10 at N = 200,
   which means the recorded N = 200 row was under-resolved in a way the recipe does not describe (the straddling-cell rule and
   the grid origin are the two conventions that can produce exactly that gap). The limit survived the rebuild; the row did not,
   and nothing in the record said which row was the number.

### The ten-second check for a frame fault, beside the canonical-origin trap

A distance table whose EVERY ROW lands in a narrow band around a number the code already contains is a frame offset, not a measurement.
The canonical-origin translation in `_bool_once` is 0.477662 on the perm operand; a table of refused-piece-to-open-edge distances read
0.39 to 0.60 on every row of every step at 8:31 AM, and the correct within-pass measurement reads 1e-5 to 1e-3. Two more of the night's
seven instrument faults were caught the same way: by a value that looked like a constant rather than a distribution. The check costs ten
seconds - compare the band the table sits in with the constants the stage already uses - and it would have caught three of the seven
before they reached a report.

## F9. A CLOSURE CHECK AT EVERY STAGE BOUNDARY, IN AND OUT, NOT AT PASS EXIT

THE RULE: in any pipeline that is supposed to preserve an invariant (closed, manifold, watertight), assert the invariant on the way
IN and on the way OUT of every stage boundary, and record both numbers. A boundary is any function that takes a body and returns a
body. One count in, one count out, per stage, per run. A stage that receives an open body is not being tested by its output count
alone, and a pipeline whose first closed body appears halfway down has not been measured at all above that point.

WHY IT IS A RULE AND NOT A HABIT: a fault one level upstream is invisible at the boundary below it, and it presents as a fault in
whatever stands at that boundary. This lane spent nineteen hours measuring one pass exit. Every count taken there - refusals, swaps,
coverage, tiling, debts, the five-bucket attribution - was correct and was measuring the wrong level. The check that would have
caught it is a boundary count on the way IN, which costs one line and one number.

### Instance
1. trim/boolean-surface lane, 2026-12-05 08:37: 84 stage-boundary measurements at `_cleanup`'s entry on the perm operand show the
   body arriving at 304 to 981 open half-edges on 849 to 3149 faces. The t-junction pass closes 88 to 99 per cent of them and the
   residue at exit (4 to 100) tracks WHICH WAY THE PASS EXITED - converged exits leave at most 9, non-converged exits leave 10 to
   100 - rather than the geometry it was handed. Closedness is manufactured inside the pass, never inherited from upstream, so the
   boolean's output can only be as closed as a heuristic repair's stopping policy makes it. Nineteen hours of measurement at the
   exit boundary could not have found this, and one inbound count did.

### Corollary
A boundary whose IN count is never zero is not a repair boundary, it is a construction boundary. If a pipeline relies on a repair
pass to close what construction left open, the repair's exit policy is part of the pipeline's correctness and must be stated as
such, not filed under cleanup. Diagnostics for this rule ship off by default (`STAGE_TRACE`), because a diagnostic must never slow
the pipeline.
