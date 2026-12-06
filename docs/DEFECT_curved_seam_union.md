# DEFECT: a cylinder unioned onto a curved surface leaves the seam open

Status: OPEN (the seam). The retry-ladder defect found beside it is fixed, see below. Fixture: `core/test_union_curved_seam.py` (RED today, and it is meant to be red until this is fixed).

## What failed

The lamp's head bar was a 45x17x17 box. Replacing it with the same bar as a cylinder, so that the head reads as a bar
rather than a cube, made `bool1.union` return a body with 9 boundary edges:

    OutputError: bool1.union result is not a valid solid after retries: 0 non-manifold edges, 0 flipped,
    9 boundary edges (holes). First bad edge near [-7.418577254, 25.109472634, 211.572718678] (edge 0.0174).

The workaround was to keep the box and write a comment saying a round head "needs a pin boss designed for it". That comment
was wrong, and Mohamed said why: a cylinder meeting a curved surface and leaving a hole is not a design constraint, it is
the fusion tool failing. If every shape change needs a human-designed boss, the engine does not do what it exists to do.

## The two controls that make the failing case mean something

| case | result |
| --- | --- |
| `tube u round bar` | CLOSED |
| `pin u knuckle u tube u BOX bar u head pin` | CLOSED |
| `(knuckle u tube) u round bar` | 9 boundary edges |
| `pin u knuckle u tube u ROUND bar u head pin` | 9 boundary edges |

The pair alone closes and the whole chain with the box bar closes, so this is not the geometry being wrong and it is not
the chain being long. It needs the knuckle-and-tube body plus the round bar.

## Where it is

Every open edge sits on the curve where the tube's cylinder (R7.5 about z at y=24) crosses the bar's cylinder (R8.5 about x
at y=24, z=220), next to the bar's end cap at x=-7.5. Sample open edge: (-7.5, 25.1095, 211.5727) to (-7.4273, 25.1095,
211.5727). Both endpoints are 7.5 from the tube's axis and 8.5 from the bar's axis, so they lie on both surfaces: the
intersection curve is being cut but its seam is not being closed.

The T-junction pass says so itself: `exit=no-splits-found after 4 round(s): examined 1001 open half-edge(s), made 402
split(s), 7 open half-edge(s) REMAIN`. It can only split an edge at a vertex that already exists, and there is none left to
split at, so it stops with the seam open.

## Defect 2, found on the way: the nudge ladder cannot repair this class at all

The retry ladder prints

    degenerate split (min margin 1.43e-12 < 1e-06); nudge off grid 2.49e-05 m and re-run

four times, with the margin identical to the last digit every time, because it translates BOTH operands:

    A2 = (A[0] + eps * d_, A[1]); B2 = (B[0] + eps * d_, B[1]); ... return r2[0] - eps * d_ + _org

A translation that moves both operands by the same vector leaves every relative distance unchanged, so every margin the
split measures is unchanged, so all four retries reproduce the same degeneracy and the ladder spends four full boolean runs
to arrive where it started. The ladder is right for a tie that depends on where the body sits in the world; it is a no-op
for a degeneracy that depends only on the operands' relative position, which is this one. It should not be counted as a
repair attempt for this class.

### Defect 2 is FIXED (05:39, core/bool1.py)

Two changes, both about not claiming work that cannot be done:

- **The common nudge is measured, not assumed.** It is still attempted once, because a weld or a rounding decision can depend
  on absolute position, but the margin is recomputed on the retried result. When it comes back the same to the last digit the
  line says so and the UN-NUDGED result is what returns. Before this the retried result was returned as if it were a repair,
  which moved the caller's geometry by 2.5e-5 m for nothing.
- **The retry ladder stops when a new cutter offset reproduces the same margin to the last digit**, and prints how far the
  margin actually moved across the attempts. Measured on the fixture: four attempts before, three now, and the third stops
  with the margin (1.429967e-12) and the movement stated. Before this the log printed "attempt 4 of 4" for a direction that
  could not change the outcome.

Regression check: the full gate on the body of record (102123a2dfd0) is unchanged, every row identical, verdict CLOSED. A
clean union never enters either branch, which is why the numbers cannot move.

## The seam is TWO MISSING PATCHES, not a T-junction, and the 1.43e-12 vertex is a bystander

Measured 05:42, in this order.

**The split margin does not localize anything.** `split_margins` returns the minimum over every result vertex in the whole
mesh, and the vertex it names sits at (6.74515665, 10.38886026, 25.95407477), which is in the knuckle at z=26, about 190 mm
from the seam at z=211.6. The nearest operand vertex to it is 8.882e-16 m away and not bit-identical, so it is a real
1-ULP duplicate, but it is not the seam.

**Snapping that class away does not close the seam.** A pass that snaps every result vertex onto the operand vertex it
coincides with (within 1e-9 x scale, 0.3 um here) snapped 2844 vertices and the result still had the same 9 boundary edges
at the same coordinates. The pass was reverted; it changed the sliver and not the defect.

**Each open edge has no partner at all.** For every one of the 9 open edges, a search for another result edge lying on the
same line within 1e-6 m and overlapping it finds exactly one hit: the edge itself. A T-junction would show a shorter edge
lying along it. So the two sides of the seam are not the same curve cut differently: the surface is simply absent there.

The open edges form two small loops, one near y=25.11 and one near y=22.89, both at the bar's cap on the tube's surface:

    -7.5000 25.1095 211.5727 -> -7.4273 25.1095 211.5727 -> -7.4099 25.1095 211.5727 -> -7.4094 25.1117 211.5732 -> -7.2449 25.9391 211.7377 -> back

That is a hole where faces were dropped or refused, and the stderr says which rule: `LOST A FACE AT PASS END ... refused
['dupe_directed_edge']` and `UNRECORDED SURFACE CHANGE`. The `dupe_directed_edge` clause exists to stop a doubled face; here
the face it refuses is the one that would close the hole. That clause, not the split margin and not the T-junction pass, is
where the next attempt belongs.

## Four eliminations, measured, so the next attempt starts from a map

1. **The 1.43e-12 split vertex is a bystander.** It sits in the knuckle at z=26, about 190 mm from the seam, because
   `split_margins` returns a minimum over the whole mesh and does not localize anything. Snapping every result vertex onto
   the operand vertex it coincides with (2844 of them, within 1e-9 x scale) left the same 9 boundary edges at the same
   coordinates. Reverted.
2. **It is not a T-junction.** For each of the 9 open edges, a search for another result edge lying on the same line within
   1e-6 m and overlapping it finds exactly one hit: the edge itself. A T-junction would show a shorter edge lying along the
   open one, and none does. The surface is absent, not mis-cut. That is also why the T-junction pass reports
   `no-splits-found`: there is no vertex to split at.
3. **The uncovered-commit guard does not fire here.** `REFUSE_UNCOVERED_COMMIT = True` gives the identical result
   (9 boundary edges, 829 vertices, 1649 faces), even though the pass prints `LOST A FACE AT PASS END ... refused
   ['dupe_directed_edge']; NO EXEMPTION`. Narrowing the `dupe_directed_edge` clause itself is already recorded as
   catastrophic in the code (6 -> 960 boundary edges on another operand), so that is not the way in either.
4. **The post-repair AREA FILTER in `_cleanup` destroys surface, and it accounts for 2 of the 9 edges.** With
   `BOOL1_CLEANUP_TRACE=1` the filter reports `dropped 31 faces (1651 -> 1620), bnd now 96`: it removes 31 faces and turns 7
   boundary edges into 96. The T-junction pass then stitches most of that back, to 9. With the filter switched off the same
   union ends at **7 boundary edges** (829 vertices, 1651 faces) instead of 9. So the filter costs 2 edges and 31 faces that
   the surface needs, and 7 edges remain that the pass cannot close at all.

The filter is worth guarding on its own: a face should only be dropped when its edges are covered by other faces, which is
the same rule the second repair pass already applies to its own drops. That guard would take this union from 9 to 7, which is
an improvement and not a fix, so it is written down here rather than half-done at the end of a run.

The remaining 7 edges are the real defect and they are not the filter's: with the filter off, the pass still ends at 7 and
says `no-splits-found`.

## A dead end, recorded so the next attempt does not repeat it

The obvious fix is to snap a crossing that lands within a tolerance of an edge endpoint onto that endpoint, so a tangency
produces a shared vertex instead of a sliver. That was patched into `_clip` and `_split_pieces` (snap when the edge
parameter is within 1e-6 of 0 or 1), and the margin came back **bit-identical** at 1.4312995233467518e-12. So the offending
vertex is not created by the plane/triangle split at all; it comes from the weld or the local retriangulation pass. The
patch was reverted, not kept: it changed the kernel without changing the result.

## The rule this produces, for the catalogue

A shape change that costs a redesign is an engine defect, not a constraint on the design. The test for it is a fixture made
of the failing configuration plus the controls that pass, so the fixture proves it can tell the difference.

## The refusal is a degenerate partner; removing its veto closes this seam and wrecks another body

Measured 06:41-06:45 on lamp-complex1 a00c6de6, box 1 vCPU, loadavg 0.65. Instrument: `core/measure_seam_provenance.py`
and `core/measure_seam_figure.py`.

**The mechanism, measured in the pass frame** (shift `org = np.minimum(A.min(0), B.min(0))` = (-14.0, 15.5, -14.0) mm, so the
earlier comparison against `LAST['origin']` was measuring the shift and not the pieces):

- the patch that would close the hole: `(657, 402, 774)`, 3.928e-02 mm2
- the piece that refused it: `(774, 400, 402)`, 2.002e-14 mm2 - three nearly collinear points, not a face
- they share the directed edge `(402, 774)`, and that is the whole of the refusal

So the surface is PRODUCED by `_split_pieces`, classified correctly, and then dropped by the T-junction pass's
`dupe_directed_edge` clause, because a piece that is not a face already holds one of its directed edges.

**The rule tried** (`DEGENERATE_PARTNER_CANNOT_VETO`, off by default): a partner whose own area is at or below `tol^2` may not
hold a directed edge against a piece. Its directed edges leave the veto sets, the partner itself stays in the body untouched,
and the piece is judged again. It is conditioned on the partner, never on narrowing the clause - narrowing the clause is
recorded above as costing 954 boundary edges on the perm-test operand.

| body | flag OFF | flag ON |
| --- | --- | --- |
| `(knuckle u tube) u round bar` | REFUSED, 9 boundary edges | **SOLID, 0 boundary, 0 non-manifold** |
| `pin u knuckle u tube u ROUND bar u head pin` | REFUSED, 9 boundary edges | **SOLID, 0 boundary, 0 non-manifold** |
| the two controls in the same fixture | PASS | PASS |
| spiral stair tread vs newel (`test_bool1_tangent`) | 4 open half-edges remain | identical, same lines |

The perm operand (`test_bool1_perm`), open edges at step 1 | step 2, six orders:

| order | OFF | ON |
| --- | --- | --- |
| (0, 1, 2) | 7 \| 20 | 7 \| 20 |
| (0, 2, 1) | 16 \| 14 | 16 \| 14 |
| (1, 0, 2) | 4 \| 20 | 25 \| 17, and a non-manifold edge and a flipped face appear |
| (1, 2, 0) | 12 \| 20 | 12 \| **1215** |
| (2, 0, 1) | 24 \| 11 | 24 \| 11 |
| (2, 1, 0) | 0 \| 19 | 0 \| 19 |

**Verdict: the rule as stated trades one body's seam for another's, so it ships OFF.** A rule that closes the fixture and
takes one order from 20 open edges to 1215 is not a fix, and a measurement on the body that motivated it would have called it
one. What the next attempt needs is a condition that separates the two cases, and the candidates are measurable here: on the
perm operand the degenerate partner may be holding the edge on behalf of a fan that a real piece also holds, or the refused
piece may itself be a sliver. The next rule to measure: require the refused piece's area to exceed the partner's by a large
factor (here 2e11) *and* the partner's three vertices to be collinear within `tol`, then re-run all three bodies in the table.

The rule this produces, for the catalogue: a fix measured only on the body that motivated it is not measured. The fixture
that closes is evidence that the mechanism is understood; the second body is what decides whether the rule is allowed.

## The producer question: _split_pieces emits no degenerate piece on any of the three bodies

Measured 06:48 (instrument: `_split_pieces` wrapped, area of every emitted piece against `tol^2`):

| body | pieces emitted | degenerate (<= tol^2) | min piece area | tol |
| --- | --- | --- | --- | --- |
| lamp seam, `(knuckle u tube) u round bar` (mm) | 23,692 | 0 | 1.566e-10 mm2 | 2.5e-07 |
| perm operand, `ms[1] u ms[2]` (m) | 4,258 | 0 | 6.917e-14 m2 | 4.8e-10 |
| spiral stair, tread vs newel (m) | 620 | 0 | 9.471e-08 m2 | 3.2e-09 |

So the 2.002e-14 mm2 piece that vetoed the seam patch is **not** a `_split_pieces` product. It is manufactured by the
T-junction pass itself, when that pass splits a committed face and adds the pieces to its own veto sets. The producer is
the consumer.

**The upstream rule tried** (`DEGENERATE_PIECES_NOT_ADDED`): this pass may not add a piece whose area is at or below `tol^2`.
Such a piece covers no area, so dropping it moves no surface; it only removes a phantom from the veto sets and a zero-area
face from the body. The clause is untouched.

| body | flag OFF | flag ON |
| --- | --- | --- |
| `(knuckle u tube) u round bar` | REFUSED, 9 boundary | SOLID, 0 boundary |
| `pin u knuckle u tube u ROUND bar u head pin` | REFUSED, 9 boundary | SOLID, 0 boundary |
| the fixture's two controls | PASS | PASS |
| spiral stair | 4 open half-edges | identical |
| perm (0,1,2) | 7 \| 20 | 9 \| 25 |
| perm (0,2,1) | 16 \| 14 | 16 \| 14 |
| perm (1,0,2) | 4 \| 20 | 4 \| 18 |
| perm (1,2,0) | 12 \| 20 | 10 \| 21 |
| perm (2,0,1) | 24 \| 11 | 24 \| 18, and a non-manifold edge appears |
| perm (2,1,0) | 0 \| 19 | 0 \| 21 |

Better on the fixture, mixed on the perm operand, and it grows a non-manifold edge where there was none - so it ships OFF
too, on the same rule as the first one. What it establishes is where the garbage is born: not in `_split_pieces`, in this
pass. The next attempt should look at the split that produces it - which face, which cut, and why a cut that covers no area
is emitted at all - rather than at any tolerance on the veto.
