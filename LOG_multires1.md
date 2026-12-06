# LOG_multires1 - Phase 3, first slice: Level 0 + Level 1 + Level 2 and a detail-restoration path, measured

Owner: the subdivision interface build. Append only.

## What this is, and what it is not

The document's Phase 3 asks for a hierarchy that separates primary form, secondary form and fine detail so that a primary-form
edit does not destroy the detail, and Test 3 is the measurement: modify the primary form, then measure how much of the detail
survived. This commit builds Levels 0, 1 and 2 and the restoration path, and runs Test 3. LEVEL 3 IS NOT BUILT.

Files: `core/multires1.py`, `scripts/multires1_chain.py`. No pin yet - see NOT COVERED.

## Why it is a hierarchy and not four resolutions of one mesh

A primary-form edit moves the CAGE vertices only. Catmull-Clark subdivision has fixed combinatorics, so the level-L mesh of
the edited cage has the same vertices in the same order as the level-L mesh of the original. A detail field stored as a
per-vertex normal displacement on that mesh therefore has a well-defined home after the edit: nothing is re-fitted,
resampled, or baked into a texture. That correspondence is the whole mechanism, and it is why the restoration is exact
rather than approximate.

## DETAIL, DEFINED AS A NUMBER BEFORE IT WAS MEASURED

- detail = the signed normal displacement between the Level 0 form and the detailed surface, per vertex.
- survived = the field RECOVERED from the final geometry (not the field that was stored) against the authored field:
  amplitude = rms(recovered)/rms(authored), rel = ||recovered - authored||/||authored||, corr = cosine.
- Two bands, authored separately so each is measured on its own: Level 1 secondary (one broad bump, amplitude 0.030, rms
  0.01095) and Level 2 fine (a standing wave of wavelength about 0.25, amplitude 0.006, rms 0.00318).

The edit: a taper (x,y scaled by 1 + 0.25 t in height) and a stretch (z x 1.20), applied to the cage only.

## TEST 3, MEASURED

    PATH                          band    topology     amplitude      rel        corr
    A no hierarchy (vertices)     band1   SOLID             1.180  +1.918e-01     0.998
    B hierarchy (field on base)   band1   SOLID             1.000  +3.386e-15     1.000
    A no hierarchy (vertices)     band2   SOLID             1.149  +1.680e-01     0.997
    B hierarchy (field on base)   band2   SOLID             1.000  +1.086e-14     1.000

- THE HIERARCHY KEEPS THE DETAIL: the field recovered from the final geometry matches the authored field to 3.4e-15
  (band 1) and 1.1e-14 (band 2) relative, amplitude 1.000, correlation 1.000.
- WITHOUT IT THE DETAIL IS DISTORTED, NOT LOST: the vertex-baked path inflates band 1 by 18.0 per cent and band 2 by 14.9
  per cent, because the deformation moves the detail with the geometry and the taper stretches it where the body stretches.
  Correlation stays at 0.997-0.998, so the shape of the detail is intact and only its amplitude is wrong - which is exactly
  the kind of error a picture would not show and a closure check cannot see.
- BOTH PATHS ARE SOLID: every body in the table is closed, manifold, 0 boundary, 0 non-manifold, 0 flipped. Topology cannot
  tell the two paths apart. Only the recovered field can, and that is the measurement the document asked for.

## NOT COVERED

- Level 3 (very fine) is not built. Level 2 is the finest band measured.
- The detail is sampled at the level-2 vertices only (1728 tris): detail finer than that level is not represented at all, so
  this is a hierarchy of three levels over a fixed base resolution, not an adaptive one.
- One edit (taper + stretch), not a sculpt; the edit is applied to the cage, which is the assumption the whole mechanism
  rests on. An edit that changes the cage's TOPOLOGY would break the correspondence and is not attempted.
- No pin yet. The four claims above (amplitude 1.000 / rel 1e-14 for B, 1.18 / 1.9e-1 for A, both SOLID) are the pin's
  contents and it is the next thing to write.
- No physical unit: every length is a model unit, and every number in the table is a ratio.

## METHOD, written down because it is the reusable part rather than the result

Two things about how Test 3 was built, both of which the parent asked to have in the log.

**The metric was defined before the measurement, not after it.** Detail was fixed as "the signed normal displacement field,
recovered from the final geometry" and survival as three numbers on that field - amplitude ratio, relative L2 error,
correlation - and only then was anything deformed. That is the difference between this table and a table of numbers nobody
can argue with: every quantity in it could have come out badly for the hierarchy and been reported anyway, and the
comparison had no freedom to be redefined once the answer was known. The one threshold that WAS set after seeing a number is
named as such in the pin (the 1.10 amplitude bound, against measured 1.149 and 1.180), so it is visible rather than folded in.

**The two paths being indistinguishable by every topology check is the finding, not a footnote.** Tonight produced four
other cases of a body passing every closure check while something was wrong with it - the unrecorded surface loss on the
pinned boolean body, the empty mesh that read closed, the module the gate could not see deleted, the trimmed operand whose
volume balanced while the trim was ignored. This is the fifth, and the first where the instrument that catches it was
designed before the test rather than after. The rule it supports is narrow and usable: WHEN A TEST CANNOT SEPARATE TWO
PATHS THAT DIFFER, THE TEST IS NOT THE INSTRUMENT - the measurement has to be taken on the thing that differs (here, the
recovered field), not on a property both paths are expected to keep (closure).

## Priority correction from the parent, carried forward

A cage-TOPOLOGY-CHANGING edit is to be attempted BEFORE Level 3. The hierarchy here only survives edits that move the cage's
vertices; a hierarchy that survives a topology change is a stronger claim, and the weaker claim should be stated as the limit
rather than discovered later. Nothing in this commit attempts it, and the limit is now written down rather than implied.

## Level 2 detail finer than the base: COST STATED BEFORE THE MEASUREMENT

This section is written and committed BEFORE any measurement of a band finer than the level-2 base exists. That ordering is
the point: the cost and the prediction below cannot be a justification written after the answer was known.

THE QUESTION. The field is sampled at the level-2 vertices (1728 triangles, mean edge to be measured). A band whose
wavelength approaches that spacing is not represented by it - it aliases. What does representing it properly cost?

COST, PREDICTED (arithmetic where it is exact, estimate where it is not):

    quantity            L2 (base)        L3               ratio
    triangles           1728             6912             exactly 4x  (Catmull-Clark quadruples cells per level)
    vertices            866              3458             exactly 4x
    detail field        6.9 KB           27.7 KB          4x           (one float64 per vertex)
    mesh storage        ~103 KB          ~415 KB          4x           (V 3 doubles + F 3 int64)
    apply + recover     ~1e-3 s         ~4e-3 s          4x, and negligible against the boolean's seconds

The real cost is not bytes or seconds. It is that every downstream operation runs at four times the triangles, and the L4
measurement showed the boolean's cost is not linear in faces - it is set by the retry path its own defects force (8.91 s at
L4 against 0.30 s at L3).

THE PREDICTION, stated so it can be wrong in public:
- At L3 the fine band (wavelength 0.09, amplitude 0.0015) should survive a primary-form edit at amplitude 1.000 and relative
  error ~1e-14, the same as the coarse bands, because the correspondence holds at every level.
- At L2 the same band should NOT survive. A 0.09 wavelength on a ~0.07 mean edge is fewer than two samples per wavelength,
  so the pattern cannot be represented at all: the predicted amplitude ratio is far from 1 (anywhere from 0 to 1.5 - the
  width of that prediction is the point) and the predicted surface error is of the order of the band's own amplitude. That
  is detail replaced by noise of the same size, which is exactly the failure the hierarchy exists to prevent.

## Level 2 detail finer than the base: THE MEASUREMENT

Files: `scripts/multires2_chain.py`, `core/test_multires2.py` (pin, 0.91 s). Run: `python3 scripts/multires2_chain.py`,
and `... --bool` for the boolean rows (they spend their time inside the engine's own retries, so a run can select rows with
`MULTIRES2_ROWS`). Levels here are subdivisions of the cage: L2 = 1728 tris, L3 = 6912, L4 = 27648. `subdiv1_chain`'s table
numbers the same 1728-tri mesh L3, so match the two logs on triangle counts, not on level names.

### The prediction missed, and this is where it missed

The cost and the prediction were committed before this script existed (previous section, commit `ea9f90f`). Measured:

- Predicted "the fine band survives at L3 at amplitude 1.000 and rel ~1e-14". IT DOES NOT. At L3 the band's relative error
  is 1.064 and its correlation is 0.250: the level-3 base offers 1.57 samples per wavelength for a 0.09 band, still under
  Nyquist, so what comes out is an alias, not a weak copy. The claim is restated, not the threshold moved.
- Predicted cost "4x triangles for one level". True, and exactly true (1728 / 6912 / 27648), but ONE LEVEL IS NOT ENOUGH,
  so the real cost of carrying this band is 16x, not 4x.
- Predicted "amplitude ratio anywhere from 0 to 1.5 and surface error of the order of the band amplitude at L2". The
  numbers land inside that (0.663 and 8.7e-4 against a 7.4e-4 band rms) but for the reason the prediction got wrong: at
  0.79 samples per wavelength the amplitude ratio is not attenuation, it is noise (correlation 0.055).
- Predicted "4x verts, exactly". Not exact: 3.9931x, because a subdivision level adds one face point per face and one edge
  point per edge (V' = V + E + F), not four verts per vert.

### 1. A carrier's spacing bounds what it can hold

    level  tris   verts   mean edge  max edge  samples/wavelength (0.09 band)
    L2     1728   866       0.11465   0.19296                0.79   below Nyquist
    L3     6912   3458      0.05718   0.09657                1.57   below Nyquist
    L4     27648  13826     0.02857   0.04829                3.15   above

### 2. The field the SURFACE has, between its vertices (the number Test 3 does not contain)

    band   wavelength  level  rms(true)  rms(error)  amplitude   rel       corr   samples/wl  kernel keeps
    band1  broad       L2     1.236e-02   1.185e-04     0.992   +9.593e-03  1.000      -         -
    band1  broad       L3     1.239e-02   2.964e-05     0.998   +2.392e-03  1.000      -         -
    band1  broad       L4     1.240e-02   7.410e-06     1.000   +5.976e-04  1.000      -         -
    band2  0.25        L2     3.096e-03   2.486e-03     0.658   +8.031e-01  0.599     2.18      0.474
    band2  0.25        L3     3.096e-03   9.146e-04     0.790   +2.954e-01  0.973     4.37      0.839
    band2  0.25        L4     3.099e-03   2.505e-04     0.938   +8.085e-02  0.999     8.75      0.958
    band3  0.09        L2     7.431e-04   8.688e-04     0.663   +1.169e+00  0.055     0.79      below
    band3  0.09        L3     7.465e-04   7.943e-04     0.691   +1.064e+00  0.250     1.57      below
    band3  0.09        L4     7.485e-04   3.675e-04     0.695   +4.909e-01  0.894     3.15      0.709

The last column is the explanation, and it is printed every run: a piecewise-linear carrier keeps (sin x / x)^2 of a
sinusoid's amplitude, with x = pi / (samples per wavelength). It matches the measurement to 0.014 at L4 on the fine band and
to 0.02 on the 0.25 band, so the level-4 loss is the interpolation kernel, not a defect in the hierarchy. Above Nyquist the
amplitude a level keeps is therefore predictable before the model is built, which is the design rule this slice buys:

    about 6 samples per wavelength keeps detail to within ten per cent - the carrier's edge must be at most a sixth of
    the finest detail's wavelength. At 0.09 that means an edge of 0.015, which is a level-5 carrier.

### 3. Cost, measured, against the cost that was written down first

    level  tris   verts   field KB  mesh KB   base s   apply s  recover s  total s  tris ratio  time ratio
    L2     1728   866         6.77    60.80   0.0089   0.00024   0.00024  0.0094      1.00        1.00
    L3     6912   3458       27.02   243.05   0.0373   0.00090   0.00089  0.0398      4.00        4.24
    L4     27648  13826     108.02   972.05   0.1556   0.00347   0.00343  0.1633     16.00       17.38

Subdivision and the field are cheap at every level; the level is not what costs. What costs is the boolean, below.

### 4. Test 3 on each carrier: the finding is that it cannot fail

    carrier  tris   verdict  survival amplitude    rel      corr   representation rel (0.09 band)
    L2      1728   SOLID       1.000          +3.073e-15  1.000          1.169
    L3      6912   SOLID       1.000          +3.161e-15  1.000          1.064
    L4      27648  SOLID       1.000          +3.119e-15  1.000          0.491

In the hierarchy path the recovered field is the stored field by algebra: Vd = B + d n, so (Vd - B).n = d. Test 3's
amplitude 1.000 and rel 3e-15 on that path are therefore not evidence about the model - they are the identity, and they are
identical on a carrier that holds the band and on two carriers that do not. A detail the base never carried passes Test 3 at
1.000. Test 3 as written is a valid test of the correspondence and an invalid test of the detail, and the document's Test 3
needs the representation number beside it or it will pass noise.

### 5. Downstream cost: the detail at the level that carries it breaks the boolean

Same transverse cutter as link 3, every row a run, the engine's own loss record read (stdout AND stderr):

    carrier                 level  tris    boolean s  verdict   faces lost  unrecorded
    all three bands         L2     1728        0.12    SOLID          1          1  (-9.777260e-09 removed)
    all three bands         L3     6912        0.36    SOLID          0          0
    all three bands         L4     27648      48.19    REFUSED        -          -   11 boundary edges, first bad edge
                                                                                   [0.96768, -0.15000, 0.13393]
    control: no fine band   L4     27648      31.67    REFUSED        -          -   6 boundary edges, first bad edge
                                                                                   [0.09992, 0.39950, -0.51279]
    control: no detail      L4     27648      22.85    SOLID          2          3  (-1.109585e-05 removed)

THE REFUSAL IS THE RESULT AND IS NOT ROUTED ROUND: `bool1.subtract` raised `OutputError` after its retries on both detailed
level-4 bodies - 11 boundary edges with the fine band, 6 without it - and returned no body. So at the density that can hold
the detail, the boolean does not lose a face quietly, it declines the cut. The no-detail control at the same density returns
SOLID and still loses 2 faces and reports 3 unrecorded surface changes of 1.1e-05, so that density is at the engine's limit
whether or not detail is carried; the detail is what pushes it from dirty to refused. One cutter at one place: this is one
observation, not a law about density.

PROVENANCE OF THESE FIVE ROWS: they were first taken on `46a5717`, and `core/bool1.py` grew 164 lines under them before
this commit. Every row was re-run on HEAD (`df69dc5`): same verdicts, same face and unrecorded counts, and the same first bad
edge to 17 digits (0.9676807244885098 / 0.09991578003413826); times moved by under 2 per cent (48.19 -> 47.82, 31.67 ->
30.39, 22.85 -> 22.84, 0.36 -> 0.38). The table is HEAD's numbers, not the older engine's.

### What this changes in the phase

- Detail finer than the base is not a matter of memory: it is a matter of the carrier's edge against the band's wavelength,
  and the cost is set by the level the band forces, not by the field.
- Level 2 fine geometry (0.25 band) is also not fully held at L2 (rel 0.803, corr 0.599) - the phase's own Level 2 number
  was measured on a band its carrier could not represent. That band is held at L3 (rel 0.295, corr 0.973), so the phase's
  Level 2 should be carried at L3, and Level 3 detail at L5.
- The document's Test 3 needs the representation measure added. Without it the test passes a hierarchy that carries noise.

### NOT COVERED

- An adaptive base (subdividing only where the fine band lives) is NOT built. It would give up the fixed vertex ordering the
  correspondence rests on, and that trade is named, not taken.
- The kernel formula is checked against this one band family (two standing waves and a broad bump), not arbitrary detail.
- The boolean rows are one cutter at one place at one density each.
- No unit anywhere: every length is a model unit, every number a ratio or a count.

## A cage edit that changes TOPOLOGY: the design question, answered before anything is built

Everything in this log rests on one premise, asserted in the multires1 pin: a primary-form edit moves the cage's VERTICES and
leaves the face set alone, so the level-L mesh of the edited cage has the same vertices in the same order, and a per-vertex
field has a home. A topology-changing edit removes exactly that. The question is not "does the detail survive" but "what
correspondence is there to survive through", and the answer has to be stated before a measurement can mean anything.

WHAT FAILS. Vertex identity. After an edit that adds faces - an extrude, a bevel, a loop insertion - the edited cage has a
different vertex set, so "the same vertex" is not defined, and a material per-vertex field cannot be carried. There is no
order-preserving map from the old vertex list to the new one, and inventing one by index is the workaround that would make
the numbers look right while measuring nothing.

WHAT SURVIVES. A spatial correspondence, and only that: a point on the old detailed surface maps to a point on the new one.
The field therefore has to be TRANSFERRED - nearest point on the new base, offset along the new base normal - and the
transfer is now part of the measurement rather than an implementation detail. That changes what Test 3 is allowed to claim:

  Test 3 across a topology change = (transfer the field, then edit, then recover), and its error is the SUM of two things
  that must be reported separately: the transfer's own resampling error, measured by transferring the field across the
  unedited topology change, and the edit's contribution, measured as the difference between that floor and the total.

Without that split, a projection that loses detail reads as an edit that loses detail, and the hierarchy gets blamed for the
transfer. The limit, stated plainly: after a topology-changing edit, "the detail survived" is no longer a property of the
hierarchy at all. It is a property of the transfer, and a hierarchy that cannot state its transfer function has no claim
about detail across such an edit. The document should say that, because the alternative - quoting a survival number across a
topology change - is a number whose meaning nobody can recover later.

WHAT WOULD MAKE IT CLEAN. An edit that is itself subdivision-consistent - subdividing a band of the cage - keeps a vertex
map from old to new by construction (every new vertex lies on a known old edge or face), so the transfer is exact there and
the floor is zero by proof, not by measurement. A general design edit (extrude, bevel, loop) does not, and gets the
projection and its measured floor.

PREDICTIONS, stated before the run, so they can be wrong in public:
  - the transfer floor alone, on the unedited topology change, is small for the broad band (below 1e-2 relative) and large
    for the fine 0.09 band (above 0.5 relative) - the fine band is finer than the sampling, and a projection cannot beat the
    sampling any more than a field can;
  - the 0.25 band lands between them, of order 1e-1;
  - the body stays SOLID through the edit, and if `bool1.subtract` is later handed it, the loss record is read as in
    section 5 rather than the verdict alone.

## Level 2's own band, measured on a carrier that can hold it (the phase's claim, without the tautology)

Level 2's fine geometry is the 0.25 band. It was measured at Level 2, whose carrier holds 2.18 samples per wavelength of it,
so the phase's Level 2 number rested on Test 3 - the tautology this log now records as F6. Re-measured with the
representation number beside it, on both carriers, same edit, same field:

    carrier  tris   amplitude kept   relative error   correlation   Test 3 survival   field KB   build+sample s
    L2       1728   0.658            0.803            0.599         1.000 / 3.1e-15   6.77       0.0094
    L3       6912   0.790            0.295            0.973         1.000 / 3.2e-15   27.02      0.0398

WHAT LEVEL 2 DELIVERS: 66 per cent of its band's amplitude on its own carrier, 79 per cent on the level-3 carrier, for 4.00x
the triangles and 4.24x the build-and-sample time. Even the level-3 carrier does not reach the ten-per-cent rule (it holds
4.37 samples per wavelength against the six the rule asks for); a level-4 carrier reaches 94 per cent, at 16x. So the honest
doc sentence is: Level 2 fine geometry as specified needs a carrier one level denser than the level it is named after, and
even that carrier loses about a fifth of its amplitude. That is a cost line, not a footnote.

## The boolean rows, characterised precisely: variation at FIXED operand size

The five rows in section 5 differ in what the surface carries, and three of them share one triangle count (27648), which is
what makes them a comparison rather than three anecdotes:

    27648 tris, no detail          SOLID    2 faces lost, 3 unrecorded (-1.109585e-05)
    27648 tris, broad + 0.25 bands REFUSED  6 boundary edges
    27648 tris, all three bands    REFUSED  11 boundary edges

So at a fixed triangle count the boolean degrades monotonically as the surface gains variation: it tolerates a smooth operand
and refuses a varied one, and the more variation the more boundary edges. Precisely: THREE SURFACE STATES IN INCREASING
VARIATION, which is not a controlled sweep - the middle row moves two bands at once, so these rows cannot separate "more
triangles made it worse" from "more curvature made it worse" from "two bands interacting made it worse", and no row here is
the broad band alone. That is a statement about SURFACE VARIATION at
fixed operand size - it says operand size is not the only variable, which is the part the boolean lane may not have. It is
recorded here as information for that lane, not as a direction: that lane is working a different defect and should not
switch. The caveat travels with it: one cutter, one place, one density per row, three rows at the top density, and no
claim about why the retriangulation leaves boundary edges.

## Two things moved out of this log

- F6 in `docs/DEFECT_FAMILIES.md`: a test whose assertion is algebraically implied by the construction it tests, with the
  rule "ask what implementation would make this assertion fail; if the answer is none it is not a test", and the sibling
  line tying F3, F4 and F6 together as one failure at three depths, all surviving every internal check and caught only by an
  independent route to the same quantity.
- QUEUED, not run, and deliberately behind the transfer measurement: a controlled four-row sweep at a fixed 27,648
  triangles - no detail, the 0.25 band alone, the broad band alone, both - which turns the ordering above into a
  single-variable comparison for the cost of one run.
- A standing line in the gate output (`scripts/commit.sh`): `PINS: N assertions executed`, and where N is zero it says in
  words that zero assertions is not a pass. A gate that reports green while asserting nothing is the same defect as a test
  whose assertion its construction implies - a pass that cannot fail - and the fix is to make the zero unreadable as one.
- The carrier rule and its table in `docs/AUTHORING.md`: (sin x / x)^2, about six samples per wavelength for ten per cent,
  a carrier's edge at most a sixth of the finest detail's wavelength, and the corollary that an aliased band is worse than
  an absent one because it reports a wrong shape instead of a missing one.

## The gate-standing-print change is split out of this commit, on purpose

The commit that carried this log and the authoring change also carried a one-line standing print in `scripts/commit.sh` -
`PINS: N assertions executed`, and where N is zero, in words, that zero assertions is not a pass. That half is deliberately
NOT on origin with the rest: touching the gate puts the whole pin set in scope, one pin file is measured at ~76 s against a
100 s bound with a 1.67x box swing, and the gate refuses it before it runs. The refusal is right - the alternatives were to
widen the bound or to take the oversize escape, and a green after either is a pass that was never given a chance to fail,
which is F6 one layer out. The change waits as a separate local commit until the owning lane splits that pin. Nothing was
dropped; a reader who finds the authoring rule on origin without the print is reading a split, not an omission.

## A topology-changing cage edit, measured: what the correspondence preserves, what it recomputes, what it costs

Files: `scripts/multires3_topo.py`, pin `core/test_multires3.py` (4.34 s, PASS). Run: `python3 scripts/multires3_topo.py` (65 s).
The design and the predictions were committed in `56c1aff` before this file existed.

THE EDIT: one quad of the 54-quad cage (the highest one, face 40) is replaced by a roof - 4 new vertices, 5 faces in place of
1. Cage before 54 quads / 56 verts, after 58 quads / 60 verts, CLOSED and MANIFOLD both sides. That is a real topology change:
the vertex set differs, so no vertex keeps its identity and the correspondence can only be a projection.

THREE NUMBERS, because two of them are geometry and one is detail. `raw` is the transferred field as-is; it carries the
surface's own displacement, which is not detail (raw relative error 4.6 / 17.4 / 74 - it is measuring the roof). `geom` is the
same transfer run on the undetailed old base: the pure geometry term, up to 0.3374 overall and 0.0584 outside the affected
radius. `detail` is raw minus geom, and that is the only one of the three that answers "did the detail survive".

    L  band   floor rel   detail rel  detail corr  amplitude   t_floor s  t_total s   AFFECTED (rel / corr)   REST (rel / corr)
    L2 broad   1.32e-02     0.219       0.979       0.905        0.62       0.67     0.401 / 0.954          0.048 / 0.999
    L2 0.25    2.25e-02     0.377       0.930       1.019        0.58       0.63     1.874 / 0.088          0.039 / 0.999
    L2 0.09    1.12e-02     0.615       0.834       1.106        0.58       0.62     1.809 / 0.292          0.267 / 0.964
    L3 broad   4.81e-03     0.218       0.978       0.910        8.68       9.35     0.402 / 0.953          0.057 / 0.998
    L3 0.25    1.77e-02     0.690       0.826       1.225        8.43       8.96     2.473 / 0.512          0.099 / 0.995
    L3 0.09    6.40e-03     0.936       0.707       1.321        8.18       8.90     3.001 / 0.167          0.217 / 0.976

`floor` is the same detail term with NO topology change: the projection's own error, 4.8e-3 to 2.3e-2 on every band at every
carrier. `AFFECTED` is the 8 per cent of vertices inside 0.45 of the roof (76 of 930 at L2, 294 of 3714 at L3); `REST` is
everything else. Every body in the run is SOLID.

WHAT THE CORRESPONDENCE PRESERVES: outside the edited region, the detail, at 0.039-0.099 relative on the two smooth bands and
0.217-0.267 on the finest - i.e. the topology change costs the unedited surface about what the projection costs it and no more
(compare `floor`). WHAT IT HAS TO RECOMPUTE: the detail on the edited region, where the surfaces no longer correspond at all -
relative error 1.8-3.0 with correlation 0.09-0.51 on the two finer bands. The broad band is the exception and is worth stating
plainly: at 0.401 relative with correlation 0.954 it survives the edit region in shape, because it is smooth against the roof.

THE PREDICTIONS MISSED, all three, and in the same direction. Committed: floor below 1e-2 on the broad band, order 1e-1 on the
0.25 band, ABOVE 0.5 on the 0.09 band. Measured: 1.32e-2 and 4.81e-3 (broad - missed at L2 by 30 per cent, holds at L3),
2.25e-2 and 1.77e-2 (0.25 - five to six times smaller than predicted), 1.12e-2 and 6.40e-3 (0.09 - predicted above 0.5,
measured 0.011, wrong by two orders of magnitude). The reasoning behind the 0.09 prediction was wrong in kind, not in degree:
I argued a projection cannot beat the sampling, but a projection is not a resampling at a coarser rate - it recovers the field
the surface ACTUALLY HAS, including whatever the sampling already aliased, to about 1e-2. The sampling loss is a different
number (the representation error in the section above) and the transfer does not charge it again. So the floor is not where
detail dies, and the measurement moved the sentence: detail dies in the edited region, not in the projection.

WHAT IT COSTS, MEASURED
- The transfer is the expensive step: nearest point on the old detailed surface, brute force, 0.58-0.68 s at L2 and 8.2-9.4 s
  at L3 - about 14x for 4x the triangles, so the projection is quadratic in density, not linear.
- Re-running detail synthesis on the edited region: the 8 per cent of vertices cost 0.000029 s at L2 and 0.000055 s at L3
  against 0.00009 s and 0.00032 s for the whole mesh. That is a LOWER BOUND and nothing more: the bands here are closed forms,
  and a sculpted band would cost whatever its operator costs. What the measurement does establish is that the region is small
  (8 per cent of the vertices) and that re-synthesising it is not what makes an edit slow - the transfer is.

EDITING OR DEFORMATION: the fixed vertex ordering does NOT survive. 866 vertices became 930 at L2 and 3458 became 3714 at L3, so
the correspondence across a topology change is a projection and the field must be re-derived, not moved. The honest statement
of the capability: this hierarchy is a DEFORMATION tool - a vertex-moving edit carries the detail exactly, to 3e-15 - and it is
an EDITING tool only with two extra steps, a transfer of 0.6 s at L2 / 8.2 s at L3 and a re-synthesis on the edited region.

THE SMALLEST CHANGE THAT WOULD MAKE THE ORDERING SURVIVE, named and NOT built: carry the field in a topology-independent domain,
per-patch (u,v) parameter space, instead of per vertex. Memory: 16 bytes per vertex for the uv on top of the 8-byte field, so 24
bytes per vertex against 8 - three times the field storage (6.8 KB to 20.8 KB at L2, 27.0 KB to 83.0 KB at L3) - and no
transfer at all where the parameterization survives. What it does NOT fix, and this is why it is not a cure: an extrusion does
not preserve the parameterization either, so the uv route buys loop insertion and local refinement, not extrude or bevel. Those
edits still end in re-synthesis of the region they touch.

NOT COVERED: one extrusion at one face, at one height; nearest point on the old detailed surface is the cheapest correspondence
and not the only one (a closest-point-on-the-old-BASE transfer, or a harmonic map, were not tried); re-synthesis is measured on
analytic bands, so its cost is a lower bound; no boolean in this run, so the transferred-field bodies were checked by
`bool1.check` only and no loss record was read because no body was cut; no unit.

### The falsified prediction, stated as the headline, with the corrected reasoning beside it

I predicted the projection floor would be above 0.5 relative on the 0.09 band. Measured: 1.12e-02 at L2 and 6.40e-03 at L3.
Two orders of magnitude out, on all three bands, in the same direction (broad predicted below 1e-2, measured 1.32e-2 at L2 and
4.81e-3 at L3; 0.25 predicted order 1e-1, measured 2.25e-2 and 1.77e-2).

A PROJECTION IS NOT A RESAMPLING AT A COARSER RATE. That was the error in the reasoning, and it is the reasoning anyone would
have given: "the band is finer than the sampling, so a projection cannot beat the sampling". But the projection is not
sampling anything - it finds the nearest point on the surface that exists and reads the field there, so it recovers the field
the surface ACTUALLY HAS, including whatever the sampling already aliased, to about 1e-2. The sampling loss is a different
number - the representation error measured in the section above - and the transfer does not charge it a second time. The floor
is therefore not where detail dies, and that sentence replaces the assumption that used to be in the design.

### Two different failures in the edited region, and only one of them is a loss

In the edited region the detail is not killed, it is DISPLACED: amplitude 1.87 and 1.81 at L2 (correlation 0.088 and 0.292),
2.47 and 3.00 at L3 (correlation 0.512 and 0.167) on the 0.25 and 0.09 bands. Amplitude at or above its authored value with
correlation near zero is the ALIASING SIGNATURE - the energy is conserved and the structure is lost, the same signature the
carrier itself shows below Nyquist (correlation 0.055 and 0.250 in the section above). That is a different failure from a band
whose amplitude is attenuated, and the fix is different too: an aliased band has to be re-synthesised on the edited region,
whereas an attenuated one only has to be scaled. No band in this run is attenuated by the transfer - every failure here is
displacement, and the broad band is not even displaced (0.401 relative, correlation 0.954).

### Three things settled by this run

1. THE FLOOR IS NOT WHERE DETAIL DIES. The projection recovers 4.8e-3 to 2.3e-2 on every band at every carrier; the loss is in
   the edited region, at 1.8-3.0 relative.
2. THIS IS A DEFORMATION TOOL. A vertex-moving edit carries the detail to 3e-15. An edit that changes topology needs a
   transfer plus a re-synthesis on the touched region. Those are different products and the roadmap should say which one it is
   promising.
3. THE COST IS TRANSFER-DOMINATED, AND THE TRANSFER IS QUADRATIC IN DENSITY: 0.58-0.68 s at L2 against 8.2-9.4 s at L3, about
   14x for 4x the triangles. Re-synthesis of the edited region is 0.000029 s and 0.000055 s. The intuition that re-synthesising
   detail is the expensive part of an edit is wrong by four orders of magnitude here.

### The controlled boolean sweep, all four rows: the monotone ordering is FALSIFIED

CORRECTION, and it is a correction of this log's own work: the flag that stood here said the same body and cutter gave
2 lost / 3 unrecorded on one run and 0 / 0 on another, and read that as a determinism question. THAT WAS A TRANSCRIPTION
ERROR. Both runs of the no-detail row report 2 faces lost and 3 unrecorded surface changes, at 22.85 s and at 36.25 s; the
0 / 0 belongs to the broad-alone row directly below it in the table, and I carried it up a row. The two real numbers agree
exactly, including the size of the unrecorded change (-1.109585e-05 both times). Three independent runs of the same operands
now read 2 / 3 at 22.85 s, 2 / 3 at 36.25 s and 2 / 3 at 36.37 s with `bool1.declared_shift()` returning magnitude 0 and
attempt 0 and `LAST['retries']` 4 - so no nudge was applied and the count is stable. The 13-second spread is the box's load.
The boolean lane's determinism work is not challenged by this log.

The two numbers stay here as the worked example, because the lesson is not about the engine: a single cell taken from the
wrong row produced a finding that looked bigger than the lane that produced it, and it survived until the row was re-run.
Re-quote from captured output, never from memory of a table.

THE ORDERING IS NOT MONOTONE, so the three-state reading recorded above is withdrawn: the 0.25 band alone refuses with 12
boundary edges and adding the BROAD band on top of it reduces the count to 6. More variation gave FEWER defects. The earlier
"degrades monotonically as the surface gains variation" sentence was an artefact of the middle row moving two bands at once,
which is exactly what a controlled sweep is for; the sweep cost one run and took the claim away.

What survives: a smooth operand (no detail, or the broad band alone) is cut cleanly, and the 0.25 band is the one that breaks
it - alone at 12 boundary edges, and in company at 6. What does not survive: any statement that defect count tracks variation
monotonically, and therefore any inference about density from these rows. The refusal's bad edge also moves between rows
(0.5105, -0.15, 0.5372 against 0.0999, 0.3995, -0.5128), so these are different defects, not one defect at different counts.
Handed to the boolean lane as information, with the one-cutter-one-place caveat and no direction.

## The two refusal rows, three runs each: the sets are IDENTICAL and the counts are stable

`scripts/multires2_stability.py`, operands built once per invocation and handed to every repetition unchanged. Each run records
the verdict, the boundary-edge count, and the SET of boundary-edge midpoints rounded to 1e-6 and sorted - the set, because a
count that agrees can still be a different set, and a set that moves is an order-dependent retriangulation.

    row             runs  boundary edges  set across runs  nudge magnitude  attempt  seconds
    0.25 alone        3    12 every run   IDENTICAL        0.0e+00          0        53.00 / 53.40 / 53.81
    broad + 0.25      3     6 every run   IDENTICAL        1.2e-04          4        49.96 / 49.99 / 50.03

So the one-line answer to the question this was built to settle: the sets are IDENTICAL, the counts are stable, and there is no
order-dependent retriangulation. The retriangulation is reproducible on both rows, which is what the boolean lane's determinism
work predicts.

BUT THE TWO ROWS ARE NOT COMPARABLE ON EQUAL FOOTING, and this is the part that changes the sweep's conclusion rather than
confirming it. The 0.25-alone row reaches its 12 boundary edges with `declared_shift` magnitude 0 and attempt 0 - no nudge at
all. The broad+0.25 row reaches its 6 boundary edges only at attempt 4, with the engine having moved the second operand by
1.2e-04. A nudge is not a detail: the result is the solid of the operand that was PASSED IN, moved. So "adding the broad band
reduced the defect count from 12 to 6" compares an un-nudged result against a nudged one, and the difference cannot be
attributed to the bands. What the sweep establishes is narrower than what it was built to establish:

    measured and stable:  0.25 alone refuses at 12 boundary edges, reproducibly, with no nudge.
    measured and stable:  broad+0.25 refuses at 6 boundary edges, reproducibly, but only after a 1.2e-04 nudge at attempt 4.
    NOT established:      that the broad band's presence reduces the defect count. The comparison crosses a nudge.

The non-monotonicity is therefore withdrawn as a claim about variation, and what remains is a claim about two operands: one of
them needs the engine to move it before it can be cut at all, and the other does not. That is a more useful statement for the
boolean lane than the ordering was, because it names a row where the cutter is being applied to a surface 1.2e-04 away from the
one that was handed in.

## Level 3, built: surface detail at wavelength 0.045, and the carrier it needs

Files: `scripts/multires4_level3.py`. Run: `python3 scripts/multires4_level3.py` (12.8 s). No pin yet - owed.
The band is half the wavelength and two thirds the amplitude of the Level 2 band already measured: wavelength 0.045,
amplitude 0.0008.

THE PREDICTIONS WERE STATED FROM THE RULE BEFORE THE RUN, and all three held - the first time tonight a prediction of mine has
survived contact:

    level  tris     verts    mean edge  samples/wl  rel     corr    amplitude  kernel  field KB  mesh KB  base s  apply+rec s
    L4      27648   13826    0.02857       1.58     1.060   0.269     0.711    below    108.0     972.0   0.241    0.0122
    L5     110592   55298    0.01428       3.15     0.497   0.890     0.692    0.710    432.0    3888.0   0.966    0.0499
    L6     442368  221186    0.00714       6.30     0.151   0.994     0.888    0.920   1728.0   15552.0   4.042    0.2125

Predicted at L4: under Nyquist, an alias, relative error above 1.0 with correlation near zero - measured 1.060 and 0.269.
Predicted at L5: amplitude about 0.71 with correlation above 0.85 - measured 0.692 and 0.890.
Predicted at L6: amplitude about 0.92 with correlation above 0.99 - measured 0.888 and 0.994. The kernel column is the
(sin x / x)^2 value, printed beside the measurement so the explanation stays checkable.

TEST 3 AT THE CARRIER THE RULE NAMES, level 6: survival amplitude 1.000, relative 8.89e-14, correlation 1.000 - the identity
again, unchanged, which is the point of F6 - and the representation number beside it is 0.151 with correlation 0.994. Both bodies
SOLID, before and after the primary-form edit; the edited carrier rebuilds in 4.15 s.

WHAT LEVEL 3 COSTS: 442,368 triangles and 221,186 vertices at the carrier that satisfies the six-sample rule, which is 256x the
level-2 base's 1,728 triangles, with a 1,728 KB field and a 15.5 MB mesh, 4.0 s to build the carrier and 0.21 s to apply and
recover the field. Level 3 detail does not come at Level 3's size: the band's wavelength sets the carrier, and the carrier is
four levels denser than the base the hierarchy is built on. Whether that is affordable is a product question, not a
measurement, but the number it is a question about is 442,368 triangles for one band at 88.8 per cent of its amplitude.

NOT COVERED: one band shape, one edit, one carrier per row; a boolean on the level-6 carrier was NOT attempted, because the
level-4 carrier already refuses at 27,648 triangles and 442,368 would be a different experiment, not a bigger one; no pin for
this script yet; no unit.

## The level-6 residual, SEPARATED: it is AMPLITUDE, not phase

Files: `scripts/multires4_phase.py`. Run: `python3 scripts/multires4_phase.py` (17.5 s). Every number below comes from that one command.

THE QUESTION, and the reading it invites. A relative error of 0.151 with correlation 0.994 looks like a PHASE shift: a shift keeps
the shape and only turns the cosine, so a large rel with a high corr reads as "the detail is there, it has just moved". It is not a
shift, and the algebra excludes it before any fit runs:

    a pure shift with the amplitude kept forces   rel = sqrt(2 - 2*corr)
    at the measured corr that bound is            0.107
    the measured rel is                           0.151, which is 41 per cent above it

The mirror error is to read the high corr as good news at all: correlation is the COSINE, so a pure SCALE leaves it at exactly
1.000 by construction. corr is blind to amplitude. A high corr beside a large rel could only ever have been amplitude.

THE SECOND TRAP, named so it is not sprung twice. corr(residual, band) after a least-squares scale is 1.3e-15 - zero BY
CONSTRUCTION, because the scale was fitted against the band. It is printed by the script as a construction check and is not
evidence about the carrier. A test the construction decides cannot discriminate.

THE MEASUREMENT. The band A sin(kx)cos(ky) shifts into four product terms, so the fit uses all four (a two-term fit can only hold
a shift along x); the amplitude is re-solved at each trial shift, and what neither amplitude nor shift explains is reported on its
own. A shift that WOULD produce rel 0.151 with the amplitude kept is 0.0240 wavelength, 0.15 mean edges, about 800x the shift the
field actually has.

    level  samples/wl  rel    corr   amplitude  shift (wavelengths)   rel after amplitude  rel with amplitude forced to 1
    L4          1.58   1.060  0.268    0.191   (+0.0004, +0.0006)            0.685                   1.060  (aliased: no amplitude is meaningful)
    L5          3.15   0.497  0.890    0.615   (-0.0001, +0.0000)            0.315                   0.497
    L6          6.30   0.151  0.994    0.883   (-0.0000, -0.0000)            0.095                   0.151

At L6 the shift terms are 1.7e-4 and 1.9e-4 of the in-phase term, which is 0.0002 of a mean edge. Freeing the amplitude takes
0.151 down to 0.095; forcing it to 1 at the best shift leaves 0.151 unchanged, i.e. no shift helps at all.

THE VERDICT, and it is the opposite of the convenient one: the carrier is NOT better than its own headline number. corr 0.994 must
not be read as "the detail is there, it just moved". The 0.151 is real loss - about a tenth of it structure and the rest amplitude.

## A global fidelity number on a non-uniform mesh is a MIXTURE

Same script, same run. The mesh is not uniform: face mean edge spans 0.00187 to 0.00964, a 5.15x range, and area-weighted the
middle half of the surface sits between 5.41 and 6.81 samples per wavelength (across faces, 4.67 to 23.21). So the kernel is
evaluated at EACH REGION's own spacing and compared with the amplitude measured there:

    bin  samples   mean edge  samples/wl  measured amp  kernel there  rel in bin  rel after LOCAL amp
    1    100000      0.00608        7.40         0.936         0.941       0.085                0.056
    2    100000      0.00701        6.42         0.906         0.923       0.115                0.066
    3     99999      0.00793        5.67         0.866         0.902       0.160                0.087
    4    100001      0.00887        5.07         0.827         0.879       0.210                0.120

Letting the amplitude vary by region takes the residual from 0.095 to 0.086, and the amplitude in each region is the kernel's value
at that region's spacing. THE AMPLITUDE LOSS AND THE STRUCTURE ARE ONE DEFECT: piecewise-linear shrinkage, evaluated locally. The
global 0.883 is a mixture across a 5.15x edge range, not a property of the carrier. Bin 1 measuring 0.936, ABOVE the body's global
kernel of 0.920, is what a mixture predicts and what a single-defect story would not.

The kernel is right to 0.005 where the mesh is finest and 0.052 optimistic in the coarsest bin, because (sin x/x)^2 is a 1D
uniform-grid result and a mean triangle edge is not the sample spacing along the band's own direction - this band runs at 45
degrees to the axes. That is a correction term that grows with coarseness, not a constant, and it is why the measured amplitude sits
below the body-average kernel rather than above it.

THE LAW, for whoever reads this next:

    A GLOBAL FIDELITY NUMBER ON A NON-UNIFORM MESH IS A MIXTURE. Its value is set by the edge-size distribution, not by the
    carrier, and two carriers cannot be compared by one global number unless they are compared at the same spacing.

AND ITS COROLLARY, which is the trap in the very next step: THE ADAPTIVE BASE WILL IMPROVE THE GLOBAL NUMBER FOR FREE. Adaptive
puts fine triangles where the detail is, so the mixture shifts toward the fine bins and the global residual drops without the
carrier being any better. Acceptance is therefore quoted PER BIN, at matched spacing, against the uniform L6 bin it replaces. If the
fine-bin number does not move, the carrier did not improve and only the mixture did.

CROSS-LANE, and it is the same boundary twice in one morning: the multi-scale lane measured an aliasing boundary at 1.66 samples per
wavelength on a grid, from its finest octave falling below Nyquist; this band aliases at 1.58 samples per wavelength (rel 1.060,
corr 0.268) and needs 6.30 to be clean. Two lanes, two problems, one threshold either side of Nyquist - so the six-sample rule is
not a local observation about this carrier.

## The boolean on the level-6 carrier: a cost curve, and NO survival number

The carrier was built, checked and handed to the same transverse cutter as every earlier row. It was not cut.

    carrier   tris     bool1.check                  subtract
    L6        442,368  SOLID, 0 boundary, 0.4 s     DID NOT FINISH in 112 s (217 loss lines, still inside _fix_tjunctions)
    L5        110,592  -                            DID NOT FINISH in 108 s (207 loss lines)
    L4         27,648  -                            REFUSED after 48.0 s: 2 non-manifold edges, 3 edges with inconsistent
                                                    winding, 11 boundary edges (824 loss lines)

The first carrier that finishes REFUSES, and the two above it do not finish. A single process here cannot be held longer than about
115 s, so the L6 cut is UNOBSERVED - not refused, not passed. Extrapolating the two measured points (48 s at 27,648 triangles, >108 s
at 110,592, four times the triangles per level) puts the L6 cut at ten-plus minutes; that is an extrapolation and it is labelled as
one. The carrier is still a REPRESENTATION, not a body.

## The transfer measurement, re-run on a quiet box: the predictions checked, the ordering pinned

Script: `scripts/multires3_topo.py`, unchanged. Box `modal`, nproc 1, load 0.08 0.02 0.01 at the start and 0.69 0.21 0.08 at
the end; whole run 64.50 s, wall 64.7 s. EVERY TIMING ROW BELOW IS ONE SAMPLE - a sample of unknown bias, not a cost.

WHAT COUNTS AS DETAIL, in numbers, before the measurement: detail = (raw - geom), where raw is the transferred field as-is and
geom is the SAME transfer run on the UNDETAILED old base. The difference is what remains once the surface's own displacement is
removed, and it is compared with the authored band at the new carrier: detail rel = ||(raw - geom) - band|| / ||band||. The FLOOR
is that same detail term with the topology held fixed, so the projection's own error is visible with no edit in it.

    L  band   floor rel   detail rel  detail corr  amplitude   raw rel   geom max   t_floor s  t_total s
    L2 broad   1.32e-02   2.19e-01       0.979      0.905   4.63e+00    0.3374      0.619     0.660
    L2 0.25    2.25e-02   3.77e-01       0.930      1.019   1.74e+01    0.3374      0.577     0.620
    L2 0.09    1.12e-02   6.15e-01       0.834      1.106   7.42e+01    0.3374      0.567     0.608
    L3 broad   4.81e-03   2.18e-01       0.978      0.910   4.54e+00    0.3345      8.548     9.120
    L3 0.25    1.77e-02   6.90e-01       0.826      1.225   1.73e+01    0.3345      8.285     8.850
    L3 0.09    6.40e-03   9.36e-01       0.707      1.321   7.24e+01    0.3345      8.207     8.869

THE PREDICTIONS, committed in 56c1aff before the script existed, checked one row at a time: broad floor below 1e-2 - MISSED at
L2 by 32 per cent (1.32e-02), held at L3 (4.81e-03), so the prediction was level-dependent and was stated as if it were not; the
0.09 floor above 0.5 - refuted by 45x at L2 and 78x at L3 (1.12e-02, 6.40e-03); the 0.25 floor of order 1e-1 - refuted by 4.4x
and 5.6x in the same direction (2.25e-02, 1.77e-02). Two of three refuted, and every miss in the same direction: the projection
loses far less than predicted, because it is not a resampling at a coarser rate.

WHERE THE DETAIL DIES - inside the edited region, not in the projection. L2 affected 76 of 930 vertices, L3 294 of 3714:
L2 broad 0.401 inside / 0.048 outside, 0.25: 1.874 / 0.039, 0.09: 1.809 / 0.267; L3 broad 0.402 / 0.057, 0.25: 2.473 / 0.099,
0.09: 3.001 / 0.217. Every body with the transferred field is SOLID on both sides of the edit, so no topology check separates
a body whose detail survived from one whose detail died in the edited region.

RE-SYNTHESIS COST on the edited region: L2 all 930 vertices 0.00010 s, the 76 affected 0.000028 s (8.17 per cent of the
vertices); L3 all 3714 vertices 0.00031 s, the 294 affected 0.000055 s (7.92 per cent). The cost tracks the affected vertex
count, not the body - re-synthesising the whole field costs 3.6x and 5.6x more for the same result.

THE VERTEX ORDERING IS FIXED, and the check is one that could fail: two FRESH processes at PYTHONHASHSEED=1 and 2, fingerprinting
the cage vertices and quads, the L2 and L3 base vertices and faces, and the transferred field. All six arrays IDENTICAL under both
seeds, so the projection lands on the same vertex set in every process. Comparing two calls inside ONE process would have been a
test the construction decides, because extrude() is a pure function; that is why the seeds are separate processes.

AND THE NUMBERS REPRODUCE THE COMMITTED ROWS TO THE DIGIT - floors 1.32e-02 / 2.25e-02 / 1.12e-02 at L2 and 4.81e-03 / 1.77e-02 /
6.40e-03 at L3, timings 0.567-0.660 s at L2 and 8.207-9.120 s at L3 against the committed 0.58-0.68 s and 8.2-9.4 s. That is a
reproduction across boxes, and it is also a caution: a claimed 1.45x difference between boxes does not show in this workload, so
neither box's timing should be quoted as a cost without saying which box produced it.

## CORRECTION to the transfer predictions in 56c1aff, beside the original and not in place of it

The original claim, left standing exactly as it was committed: "the floor is below 1e-2 relative on the broad band, above 0.5 on
the 0.09 band, and of order 1e-1 on the 0.25 band."

What the measurement says, band by band:
  - BROAD, below 1e-2: TRUE ONLY AT L3. Measured 1.32e-02 at L2 - a miss of 32 per cent - and 4.81e-03 at L3. The claim was
    written as if it were level-independent and it is not: the projection's own error depends on the carrier as well as on the
    band, and the sentence named only the band.
  - 0.09, above 0.5: REFUTED, by 45x at L2 (1.12e-02) and 78x at L3 (6.40e-03). The reason is the one already recorded: a
    projection is NOT a resampling at a coarser rate, so it recovers the field the surface actually has and does not re-charge
    the sampling loss the carrier would impose on a re-synthesis.
  - 0.25, of order 1e-1: REFUTED, by 4.4x at L2 (2.25e-02) and 5.6x at L3 (1.77e-02), in the same direction as the 0.09 miss.
So two of the three committed predictions are refuted and the third holds only at the denser carrier. Every miss is in the same
direction, which is the useful part: the projection loses far less than predicted, and the prediction that failed the other way
failed by a third of a decade.

ALSO WITHDRAWN, a claim made outside the log and repeated into it: that this box runs about 1.45x slower than the box the earlier
numbers came from. The re-run reproduced the committed rows TO THE DIGIT - floors 1.32e-02 / 2.25e-02 / 1.12e-02 at L2 and
4.81e-03 / 1.77e-02 / 6.40e-03 at L3, timings 0.567-0.660 s at L2 and 8.207-9.120 s at L3 against the committed 0.58-0.68 s and
8.2-9.4 s - so the factor does not apply to this workload and must not be used to scale any number in this log. From here every
timing carries its box, its nproc and its load, and a number that reproduces an earlier one is reported as reproducing it rather
than as scaling it.

## The check that a topology check cannot make: detail measured inside and outside the edit

Files: `core/detailreg1.py` (the instrument), `core/test_detail_region.py` (its pin, 1.3 s, in `scripts/pins.txt`).
Box `modal`, nproc 1, load 0.54 at the run.

WHY IT EXISTS. Every body in the transfer measurement is SOLID before and after the edit, so `bool1.check` reads green over a body
whose detail died inside the edited region. That is the same shape as every false green in this repo: an instrument reading green
over the thing it is supposed to guard. This check reads the two numbers separately and refuses to average them.

WHAT IT MEASURES. Relative error of the transferred detail field against the authored band, on disjoint vertex sets - INSIDE the
edit's radius and OUTSIDE it - plus the ratio between them, because "detail survived everywhere except where you edited" and
"detail survived everywhere" are different claims.

THE LIMITS ARE SET FROM THE MEASURED SPREAD: inside 0.60 (1.5x the measured 0.401, and 40 per cent below the 1.0 a total loss
gives), outside 0.15 (3.1x the measured 0.048), separation 3.0x against a measured 8.4x. None of the three is a round number
chosen for comfort.

IT HAS BEEN SEEN TO FAIL, which is the only reason to trust it green:

    REAL        inside 0.401  outside 0.048  separation 8.39x  -> SURVIVED
    PLANTED     inside 1.000  outside 0.048                     -> DETAIL LOST   inside 1.000 > 0.60
    EVERYWHERE  inside 1.000  outside 1.000                     -> DETAIL LOST   inside > 0.60; outside > 0.15; separation 1.00x < 3.0x
    HALF        inside 0.500  outside 0.048                     -> SURVIVED

The planted body has its detail zeroed inside the region and nothing else changed; the pin asserts it goes red AND names the inside
number. The everywhere case goes red on the OUTSIDE number and on the separation instead, so the three limits are three checks and
not one dressed as three. And the HALF row is asserted as SURVIVED on purpose: a region that kept half its amplitude reads 0.500,
which is under the limit, so this check is a guard against detail that DIED and not a measure of detail that faded. That gap is
written into the docstring and into the pin rather than left for whoever reads a green line next.

NOT COVERED: one edit, one radius, one band per row (the broad band at L2 in the pin; the other five rows are printed by
`scripts/multires3_topo.py` and not asserted); the radius is the measurement's own AFFECT_R and a different radius would move both
numbers.
