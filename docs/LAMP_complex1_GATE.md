# Complex lamp 1: gate status, line by line

## THE LINE THAT JUSTIFIES THE APPARATUS

The sampled lattice reported base-shade's minimum clearance as 12.6933 mm. The certificate walked into a corner of the joint
box the lattice never touched - base 114.97 deg, elbow 134.98 deg, head 60.5 deg, i.e. full lean, elbow fully raised, shade
swung down - and measured 0.1213 mm there. A factor of 100 in the safe direction, on a number that would have shipped.
At that pose the shade rim (radius 81.17 mm from the base axis) passes 0.12 mm outside the base disc rim (R80).

Design decision recorded (main, 13:04): DO NOT change the design. Certify it as built. 0.1213 mm is positive, so the pair
passes G4; it is certified by local refinement to about 0.025 deg around that corner only, and the worst measured clearance is
printed with its pose. Recorded as a named design margin with the honest sentence: this is a capability demonstration, not a
manufacturable part, and a manufacturable version needs real clearance at full lean with the elbow raised, because 0.12 mm is
inside any real tolerance. The ranges are not narrowed either: the combination is reachable and that is a fact about the
mechanism. A body that passes at 0.12 mm is a better demonstration of the timing than a body that passes at 3 mm after
iterating, and the iteration would be scope creep paid for in the number the stopwatch is for.

## G4 IS RED: THE SHADE INTERPENETRATES THE BASE

Measured 13:32 at base 114.5508, elbow 134.8682, head 60.2344 (all inside the declared ranges): mesh_distance 0.00000 mm, which
is its clamp for crossing, and bool1.inside_sdf finds 3 shade vertices INSIDE the base solid, nearest shade-to-base vertex
distance 0.0435 mm. Perturbation shows a pocket rather than a tangency: elbow +0.1 deg still 4 inside, head -0.1 deg still 4
inside, elbow -0.1 deg clears to 0 inside with a 0.03559 mm gap, head +0.1 deg clears with 0.04660 mm. So the shade rim dips
into the base disc by roughly 0.04 to 0.06 mm at full lean with the elbow raised and the head near 60 deg.

Three numbers for the same pair, each worse: a 5-point lattice said 12.6933 mm, the certificate found 0.1213 mm, and the cell
that would not prune holds an interference. That cell is why the queue stopped draining - a gap of 0 can never satisfy
gap minus bound > 0, so the recursion kept splitting it.

The 0.1213 mm design margin recorded above was measured OUTSIDE this pocket and is superseded: the true margin at the worst
declared pose is negative. The body cannot be certified as built. Design options, none chosen here: shorten the shade rim
(contact at the rim, radius 81.17 mm), reduce the base disc below R80, narrow a declared range (base to about 114 deg or head to
about 61 deg at that elbow), or rotate the shade spin.

## THE FIX APPLIED: base disc R80 -> R72

Measured option cost at 13:48-13:50 over a 168-pose grid (base 110-115, elbow 132-135, head 55-61, 1 deg steps):
  DISC_R 80.0  deepest penetration 3.4326 mm at (110, 135, 57)
  DISC_R 77.0  2.1854 mm at (111, 135, 58)
  DISC_R 75.5  1.2020 mm at (115, 135, 59)
  DISC_R 75.0  1.1332 mm at (110, 135, 59)
  DISC_R 74.0  0.7822 mm at (110, 135, 59)
  DISC_R 73.0  0.1004 mm at (110, 135, 59)
  DISC_R 72.5  0.0000 mm - first clean radius
  DISC_R 72.0  0.0000 mm - chosen, 0.5 mm margin
Cost: footprint diameter 160 -> 144 mm (-10 percent), base area -19 percent, and the tipping margin for the same lateral load
falls with the support radius, so -10 percent. The full declared joint range is kept, per main's ruling that the body moves and
the envelope does not.

Option 1, shade rim: NOT radial. The penetrating shade vertices sit at z 7.96 to 11.97 inside a disc whose top is at z 12, so
shrinking the shade radially moves the rim inward over the disc and does not clear it; only raising the rim does, by about 4.2 mm
on a 70 mm shade (-6 percent of shade height). Not implemented: it needs a re-run of the SSI, trim and weld on the shade.

Option 3, shade spin: NOT MEASURED VALIDLY. A reconstruction outside the real pipeline returned zero penetration at every spin
including 180 deg, where the real body shows 3.43 mm, so that test was measuring a different body and its result is discarded.

## RESUME ORDER, first thing a resuming run must do

1. Finish the corner refinement on base-shade. Checkpoint is now data/g4ckpt_base-shade.json (and /tmp/g4ckpt_base-shade.pkl):
   850 nodes, 401 certified and pruned, 0 unresolved leaves, queue 35, worst certified margin 0.866 mm at (114.83, 134.99, 60.52),
   refined at a 0.003 deg floor. It is converging but the queue is not yet draining: the corner cells need a bound below the
   0.1213 mm measured minimum, which is about 0.0125 deg, and each node costs about 1.6 s. Resume with
   python3 scenes/lamp_complex1_g4b.py base-shade 60 0.003 0.0125 until the queue is empty.
2. arm1-shade, same method, from scratch (/tmp/g4ckpt_arm1-shade.pkl).
3. The slabbed real-shade blend, h = 0.34 mm, 21,864,375 cells on the mesh in hand (11,573 verts / 23,146 faces, bbox
   110.0 x 110.0 x 70.0 mm).
4. The one full G1-G8 run: scenes/lamp_complex1_gate_run.py runs it in a single execution in 46 s and was run at 13:16 and
   13:17 on 2026-12-05. Its output is data/lamp_gate_run_1317.json. Verdict CLOSED with G4b and G5 named open, every other row
   PASS with its number, G3 marked CARRIED because it was computed in an earlier execution.
The clock keeps running through the resume: it is one continuous measurement of one body.


Body: four rigid links (base, arm1, arm2, shade) built in this lane. Branch lamp-complex1. Clock start 12:09:02 PST.
This file is the state a cold reader needs. Every number here was produced by a script in this repo or is marked as unrun.

## Gate lines

G1  inventory and verdict - 8 native inventory entries present in docs/LAMP_complex1_TABLE.txt; verdict stays CLOSED because
    rows below are open. The 7 EXTRA features are script-level and are NOT covered by G1 (agreed with main at 12:07).

G2  closure - each of the four links is 1 component, 0 boundary edges, 0 non-manifold edges (base 521 V, arm1 1140, arm2 806,
    shade 11573). NOT YET RUN: the planted open body that must be seen to fail.

G3  bore volume - CLOSED by two unrelated methods. Ray-cast thickness integral along the bore axis, exact line-cone roots,
    uniform rays over the R4.5 disc, chord clipped to the bore's 20 mm half length: 1238.50 mm3 at N=1000 (812 rays) and
    1238.70 mm3 at N=4000 (3228 rays). bool1 reported 1235.4 mm3. Agreement 0.27 percent; spread between the two N values
    0.20 mm3. CAVEAT, stated in the gate line: both numbers measure the same mesh, so this certifies the subtraction
    arithmetic, not the shade body.

G4  clearance - adjacent pairs are in designed contact (bearing and stop), so "clearance > 0" cannot hold for them; what holds
    is non-interpenetration plus the bore fit, and each was measured on its own joint:
      base-arm1   stop contact at +0.25 deg; 0.06206 mm at 0 deg, 0.48637 mm at +2 deg. Below 0 the tab is inside lugA, which
                  is why the range is 0..115 and not -15..115 (see the table's overrule row).
      arm1-arm2   min 0.48351 mm at 27 deg over an 11-pose sweep of j_elbow 0..135.
      arm2-shade  min 0.49132 mm at -30 deg over the declared -30..90; first contact at -36.2385 deg, 6.24 deg outside the range.
    Non-adjacent pairs, by sphere bound then exact distance then the R_max*dtheta motion bound as a pruning rule:
      base-arm2   CERTIFIED: 13 nodes, 7 pruned by the bound, 13 exact, worst certified margin 848.333 mm.
      base-shade  sampled min 12.6933 mm at (base 50, elbow 135, head 45). CONTINUOUS CERTIFICATION IN PROGRESS.
                  scenes/lamp_complex1_g4b.py runs the motion bound as the pruning rule with an EXACT distance at every node and
                  checkpoints every 20 nodes, so the pair can be finished across runs. At 225 nodes: 100 nodes certified and
                  pruned, 0 unresolved leaves, queue 26, worst certified margin 43.766 mm at (base 114.55, elbow 134.21,
                  head 62.34). The recursion prunes far better than a uniform lattice would: the earlier estimate of about 2500
                  poses came from sizing a uniform lattice at the 4.4 deg elbow step that 12.69 mm requires, and the adaptive
                  recursion does not need a uniform step, because away from the tight region the gap is large and the same
                  bound prunes at a coarse step. What it does need is a few hundred nodes at about 1.6 s each, i.e. tens of
                  minutes, not an hour.
                  A bounding sphere per link is only a cheap pre-filter here and it does NOT tighten the certificate: the
                  governing term is R_max * half_width, how far a vertex can travel, not how well the body's location is known.
                  A sphere tree would improve the distance estimate and leave the bound untouched, so it is not the fix and it
                  was not built.
      arm1-shade  sampled min 23.6172 mm at (base 82.5, elbow 135, head 90). Same method, same open status.
    NOT a G4 failure: nothing sampled went negative. The open rows are unclosed, not red.

G5  blend - refusal control FIRES: on an analytic reproduction of the shade shell (outer cone R55 at z0 to R20 at z70, inner
    offset 3 mm normal) plus the R10 collar on the 35 deg axis, measured local feature size 3.000 mm, cap 0.500 x lfs = 1.500 mm,
    and r = 3.0 mm is refused naming r, the cap, the lfs and the junction point.
    Planned r = 1.2 mm blend at h = 0.3 mm: GREEN AT PATCH LEVEL. 22.2 s, r_used 1.200, capped False, mesh 1 component,
    0 boundary, 0 non-manifold, volume 62458.30 mm3. Curve check over 6000 junction points: rho_min 7.287 mm (72.9 percent of
    the nominal R10), rho_p10 8.478 mm, tight 0.0, cap_half_min 5.210 mm. The plain union of the same two fields at the same h
    has 20 non-manifold edges and the blend removes all 20, so the fillet is also doing topology repair at the junction.
    Added volume 46.176 mm3 against 2 x 19.937 = 39.87 mm3 from pappus for two loops, 16 percent over, in the direction the
    measured rho_min predicts: consistent, not certified.
    PATCH-LEVEL GREEN IS NOT BODY-LEVEL GREEN. The body still needs this blend on the real trimmed shade mesh, which is
    sized at 21,864,375 cells at h = 0.34 (325 x 325 x 207 over the shade bbox 110.0 x 110.0 x 70.0 mm, measured 06:50: the mesh
    the gate marches is 11,573 verts / 23,146 faces, which is `build_shade_assembly` at 11,163 / 22,322 AFTER the head bore is
    subtracted; the 112 x 112 x 72 this line used to carry was unverified and is wrong) and needs its own slabbed run. h is forced
    below 0.343 mm by r/h >= 3.5 with r = 1.2 mm, and r is forced at or below 1.5 mm by the cap, so there is no cheaper h.

G6  junction topology - the collar-shade junction is SSI topology plus a trimmed mesh (ssi1.intersect on both cones, trim1.trim
    validating both loops, cone_with_hole filling the annulus by Delaunay of the stair boundary plus the SSI points, pieces
    welded by trimbool1.weld_and_check). It is NOT capability 3 (boolean on trimmed patches) and it is not a blended junction.
    Blended junctions, where used, are named as distance-field junctions. Degenerate faces: 0 triangles with area < 1e-9 mm2,
    0 edges < 1e-9 mm, 0 duplicate vertices on all four links; worst case shade min area 1.117e-7 mm2, min edge 5.966e-4 mm.
    NOT YET RUN: the planted overlap-only link that must fail.

G7  boolean path named per call - every call in this lane named its path: the junction used the separate ssi1/trim1/trimbool1
    route explicitly, not cutconform1.cut and not a default trimmed boolean; the links used bool1.union/subtract only.

G8  machine line - 1 core, 2 GB, 1-minute load 0.08 at 12:09:02, nothing else running on the box. Known script timed:
    core/test_ssi1.py 1.431 s (timed 12:07 before a box restart, not re-run after it).

## What the gate caught, and what it cost

Two range guesses (j_elbow copied from j_base; the j_head contact bound) and one overrule of the person directing the run
(base -15 was main's preference and the measurement refused it). Sin-theta 0.8794 on both loops, CERTIFIED against the
>= 0.50 policy band.

## Open rows

1. G2 planted open body, G6 planted overlap-only link: neither control has been run yet.
2. G4 base-shade and arm1-shade continuous certification: needs a sphere-tree bound, not a finer lattice.
3. G5 the blend on the real trimmed shade mesh (21,864,375 cells at h = 0.34, slabbed run; the count is measured on the mesh
   the gate actually marches, 11,573 verts / 23,146 faces).
4. The one full G1-G8 run in a single execution with a date stamp. Until that exists there is no interval and no number.

## Planted controls, run 12:54

G2 control, planted open body: arm1 as built is 1140 V, 2280 F, 0 boundary, 0 non-manifold, closed True, verdict SOLID.
With one triangle removed: 1140 V, 2279 F, 3 boundary edges, closed False, verdict DEFECT. The closure check goes RED on the
planted body, so the check is seen to fail before it is trusted. CLOSED.

G6 control, planted overlap-only link: two 20 mm boxes offset 8 mm along x, combined as one link with no trim and no weld.
Result: components 2, closed True, boundary 0, non-manifold 0, volume 16000.0, verdict SOLID.
THIS IS A FINDING, not a pass. bool1.check answers SOLID for an interpenetrating pair, because each box is separately closed;
the overlap is only visible from (a) the component count, which is 2 and not 1, and (b) the volume, 16000 mm3 against the
analytic union 8000 + 8000 - 3200 = 12800 mm3. So the G6 control must assert components == 1 AND volume against the analytic
union; bool1.check on its own does not catch an overlap-only link and must not be read as if it did. The gate line for G6
carries that condition from here on.

## G4b base-shade, restarted on the R72 body (13:58-14:05)

The R80 checkpoint was archived to `data/archive/g4ckpt_base-shade_R80_1332.json` and the recursion was
restarted from scratch on the R72 body. The R80 state is evidence about a body that no longer exists.

State at 14:05 local, `python3 scenes/lamp_complex1_g4b.py base-shade 60 0.003 0.0125`, resumable:

- 140 nodes done, 0 unresolved leaves, queue 21, worst margin 0.0647 mm at base 113.203 / elbow 133.945 / head 69.375 deg.
- At 120 nodes the run printed: bound-pruned 51, unresolved leaves 0.
- Contrast with the R80 body, which reached 1085 nodes with unresolved leaves and a gap of exactly 0 at the pocket.
  The pocket was the cause of the stall, and with it gone the recursion prunes by the motion bound instead of subdividing.

This is PARTIAL. The queue is not empty, so it is not a certificate and G4b stays OPEN. The checkpoint is in
`data/g4ckpt_base-shade.pkl` (with a JSON status beside it) so the resume is a command, not a re-run.

### The fine verification of the R72 fix is unfinished

The 168-pose 1 deg grid (13:48-13:50) is the only clean scan of the fix. The 0.5 deg scan (4896 poses) and a
narrowed 1575-pose retry were both killed by the 115 s call limit before printing. So "the fix clears across the
joint box" rests on the 1 deg grid, not on a fine grid, and that stays stated until a chunked scan lands.

## 19:41-19:58 window: box quiet, base-shade pushed, still not closed

Box `modal`, 1 core, load printed at the start and end of every unit: 0.00 at 19:41:53 (start of window),
0.72-1.05 through the gate run and the recursion units, never above 1.2.

Full gate pass at 19:48:19-19:48:53 (34 s): G1 PASS, G2 PASS, G6 PASS, G4a PASS, G7 PASS, G8 PASS,
G4b OPEN, G5 OPEN, G3 CARRIED. VERDICT CLOSED, so still no interval.

base-shade on the R72 body, resumed from the 140-node checkpoint at 0.003 deg:

| nodes | bound-pruned | unresolved leaves | queue | worst certified margin |
|---|---|---|---|---|
| 180 | 78 | 0 | 25 | 2.914 mm |
| 300 | 139 | 0 | 23 | 0.255 mm |
| 420 | 199 | 0 | 23 | 0.255 mm |
| 580 | 280 | 0 | 21 | 0.029 mm |
| 660 | 319 | 0 | 23 | 0.029 mm |

Reading: it converges rather than exploding - no unresolved leaf in 660 nodes, and the certified margin
falls as cells shrink because it is closing in on the true minimum gap, now 0.029 mm at
base 113.96 / elbow 134.98 / head 60.03. The queue hovers at 21-23: of every 80 nodes about 40 prune and
40 split, so the sweep is balanced, not stuck. It needs more box time, not a body change and not a range cut.

The R72 body's real base-shade clearance is therefore about 0.03 mm, not the 0.5 mm the R80->R72 commit
message claims - that figure was a lattice number, and this is the same lesson as 12.6933 mm then 0.1213 mm.

End of the 19:41-20:09 window: base-shade at 1140 nodes, 559 bound-pruned, 0 unresolved leaves, queue 23,
worst certified margin 0.029 mm. Load stayed at or below 1.05 on 1 core throughout. Not closed; the sweep is
balanced (about 40 prunes and 40 splits per 80 nodes) and needs more box time. arm1-shade still unrun.

## 21:17-21:41 window: arm1-shade CERTIFIED, base-shade still grinding

Box `modal`, 1 core, load 0.00 at 21:17:48 start, 0.81-1.00 for every unit after the first second, nothing else running.

arm1-shade, first ever run, from scratch at 0.003 deg: CERTIFIED in 21 nodes, 11 bound-pruned, queue 0,
0 unresolved leaves, worst certified margin 1164.961 mm at elbow 130.78 / head 75.0. The pair is 1.16 m apart
everywhere in its declared box, so this pair was never a risk and the "NOT RUN" was the only thing wrong with it.

base-shade: 1140 -> 1780 nodes this window, 0 unresolved leaves, queue oscillating 15-23, worst certified margin
0.029 mm. The frontier is deepening (smallest queued cell went 0.117 -> 0.0586 deg over about 1000 nodes) but the
median queued cell is still 7.5 deg, so this is a multi-hour sweep, not a window's work.

Correction to what I said at 21:18: the 0.029 mm is the CERTIFIED MARGIN, i.e. gap minus the motion bound, not the
clearance. The gap at that pose is larger - at neighbouring poses the measured gaps are 1.25 mm and 13.09 mm.
My sentence "the real clearance is 0.03 mm" was wrong and is retracted here.

The gate's G4b line now reads both checkpoints live instead of printing a hardcoded NOT RUN and a carried minimum
from the R80 body. Gate pass at 21:39:46-21:40:30 (44 s): G4b OPEN with arm1-shade CERTIFIED, base-shade IN PROGRESS.

## Overnight grind, 21:42-00:53: steady sweep, no certificate yet

Box `modal`, 1 core, load 0.0-1.08 through the night, never above 1.2, nothing else running.

base-shade went 1840 -> 8620 nodes. Zero unresolved leaves the whole way. The queue holds between 15 and 25,
median queued cell width stays at 7.5 deg, and the worst certified margin record fell from 0.028 mm to
0.015 mm at base 98.098 / elbow 134.967 / head 60.293. Node rate is 0.63-0.65 nodes/s.

Two diagnostics worth recording:

- The 0.028 mm margin pose had a measured gap of 255.4 mm. So the tight margins are NOT near-contact poses;
  they are coarse cells where the motion bound is nearly as large as the gap. Any future reading of "margin"
  as "clearance" is wrong, and this is the number that proves it.
- The frontier is not deepening yet: the smallest queued cell was 0.2246 deg at 8200 nodes, and cells as wide
  as 120 deg are still queued. That is a steady sweep over the box, not the endgame.

So the certificate needs hours of box time, not a body change, and the 07:00 stop is likely to arrive first.

### Correction, 01:51: two numbers above were reported 1000x too large

`kinem1.mesh_distance` already returns millimetres. A diagnostic script of mine multiplied its
result by 1000, so two figures written earlier are wrong by that factor and are corrected here:

- "the margin pose has a measured gap of 255.4 mm" - the gap there is 0.2554 mm. The tight margins
  ARE relatively tight poses, not coarse cells with a huge gap. My earlier reading is withdrawn.
- The current margin record pose (base 98.098 / elbow 134.967 / head 60.293) has a measured gap of
  **0.4070 mm**, a motion bound of 0.392 mm, and therefore a certified margin of 0.0148 mm.

What that changes is the projection. Certification of a cell needs bound < gap, i.e. half-width
< gap / sum(R_max) = 0.407 / 546.71 rad = 0.0427 deg, or a full cell width of about 0.085 deg. The
smallest queued cell is already 0.059 deg full width, and the floor MINW = 0.003 deg is far below
what this body needs. So the recursion should terminate CERTIFIED rather than run out of floor -
the close region needs roughly one more halving, and the wide cells still queued (median 7.5 deg)
should prune on pop because the gap across most of the box is hundreds of millimetres.

This is a projection, not a certificate. It stays OPEN until the queue is empty with no unresolved leaves.

### Grind rate and cost structure, 02:05

Box `modal`, 1 core, 1 GB RAM, load 0.83-1.00, nothing else running. Steady rate **50-55 nodes per 76-83 s**,
about 0.65 nodes/s, measured over ten consecutive units. Checkpoint saves are cheap; a unit that is killed
before its budget loses only the un-dumped nodes, so a 55-node budget inside a 110 s call is the safe shape.

Queue behaviour over 10571 -> 10726 nodes: queue 20, 20, 17, zero unresolved leaves throughout, margin record
unchanged at 0.0148 mm. So the sweep is in a stable regime: roughly half of each unit prunes, half splits.

Cost note for whoever picks this up: a node whose two bounding boxes overlap makes `kinem1.mesh_distance`
consider every triangle pair, and that is where a unit's seconds go. Cells near the base/shade contact are the
expensive ones; that is inherent to the exact-distance engine and is not a defect introduced here.

## 02:57 - base-shade will not certify by refinement, and the reason is measured

Stopped the overnight grind at 11,826 nodes, 0 unresolved leaves, queue 21, worst certified margin 0.0148 mm.
It was not stalled and it was not failing. It was descending a recursion that cannot reach the bottom, and here
is the arithmetic.

**The body has a 0.13 mm clearance along a whole ring.** Measured on the built R72 body with `kinem1.mesh_distance`:

- At elbow 135 deg / head 60 deg, sweeping base 0 -> 115 deg: gap stays between 0.12 and 0.14 mm the whole way.
- At base 60 / elbow 135, sweeping head: 37.2 mm at 30, 20.7 at 45, 6.78 at 55, **0.122 at 60**, 5.95 at 65,
  20.6 at 75, 19.6 at 90.
- At base 60 / head 60, sweeping elbow: 113.4 mm at 110, 44.7 at 125, 13.2 at 132, 4.20 at 134, **0.122 at 135**.

So the near-contact set is a curve: the whole base rotation, crossed with a narrow band in (elbow, head) about
a degree wide.

**What the certificate needs.** A cell certifies only when sum_j R_max(j) * half_width(j) < gap. With
R_max = 105.84 / 329.89 / 110.97 mm per radian (sum 546.71 mm/rad):

| cell width | motion bound | clears a 0.13 mm gap |
|---|---|---|
| 0.44 deg | 2.10 mm | no |
| 0.22 deg (smallest cell reached) | 1.05 mm | no |
| 0.11 deg | 0.525 mm | no |
| 0.054 deg | 0.258 mm | no |
| **0.027 deg** | 0.130 mm | yes |

**The count.** At 0.027 deg cells, the base sweep alone is 115 / 0.027 = 4,260 slices, and each slice must cover
the (elbow, head) band with roughly 185 cells, so the order of magnitude is 10^6 cells. The measured rate is
0.66 nodes/s on this box, which is **about 17 days**. Not a window, not a night, and not a different night.

**Why the earlier projection was wrong.** I said at 02:05 that a 0.085 deg cell would do, from the single pose
that held the margin record (gap 0.407 mm). That pose is not the minimum: the ring is at 0.12-0.13 mm, three
times tighter, and the tighter gap moves the required cell size from 0.085 deg to 0.027 deg and the cell count
up by an order of magnitude on its own. The lesson is the same one this gate keeps teaching: one pose is not the
body.

**The structural point, stated plainly.** The certificate is sound and the bound is honest, but its cost is a
property of the body's clearance, not of the engine's speed. A body with 2 mm there certifies at 0.44 deg cells
in a few hundred nodes. This body has 0.13 mm across a ring, so the same certificate costs 10^6 cells. No amount
of box time changes that, and no range cut is allowed to hide it.

Options, for whoever decides (not decided here):
1. Report G4b base-shade as open with this reason, and the gate as 8 of 9 items.
2. Move the body so the folded clearance is millimetres rather than tenths (raise the shade rim, or shrink the
   base disc further). That is a body change inside the timed interval, which the interval definition permits,
   but it is a design decision and it restarts G4a and G4b on the new body.
3. Engine work: a tighter per-body motion bound (sphere-tree bound rather than the subtree R_max), which is the
   proposal already rejected once for a different reason, or a certificate that does not pay 546.71 mm/rad.

## 03:50 - G4b base-shade is RED, not expensive. The 0.13 mm ring was the gap at head 60; 0.26 deg away it is zero

This supersedes the cost analysis I wrote at 02:57. That analysis was correct arithmetic on the wrong number.

**The measurement.** `kinem1.mesh_distance` returns exactly 0.0000000 (its crossing clamp) at base 60 /
elbow 135 / head 59.74, and over a band:

| head (base 60, elbow 135) | gap |
|---|---|
| 59.730 | 0.0046723 mm |
| 59.738 | 0.0006396 |
| 59.740 | **0.0000000** |
| 59.742 | **0.0000000** |
| 59.744 | **0.0000000** |
| 59.746 | **0.0000000** |
| 59.748 | 0.0003676 |
| 59.752 | 0.0022613 |

A 0.006 deg band of exact zeros with positive values on both sides is a crossing, not a tangency. Sweeping base
at elbow 135 / head 59.74 shows it is not one pose: base 0, 15, 30, 45, 60, 75, 90, 105 all return exactly 0.0,
with 0.070-0.089 mm between them on a 15 deg period - the period of the base disc's own facets. So the shade rim
and the base disc rim interpenetrate at most base angles at head ~ 59.74.

**Depth.** `bool1.inside_sdf` finds zero shade *vertices* inside the base there, so the penetration is
edge-through-face and shallow: the largest positive gap just outside the zero band is 0.00037 mm, so the depth
is of order 1 micron. It is a facet-scale graze, the same class of fault as the 13:32 one at base 114.55, two
orders of magnitude smaller.

**Why it was missed.** The R72 verification at 13:48 scanned base 108-115 only, because the 13:32 interference
was found there. The head 59.7 locus is at every other base angle and was never in the scanned region. The
option-cost table (R73 0.1004 mm, R72.5 clean, R72 chosen) was measured on the same narrow region, so "R72 is
clean" was never a statement about the whole box.

**What it means.** A gap of zero cannot be certified by any bound: gap minus bound is never positive. So G4b
base-shade was never going to terminate green at any cell size, and the 11,991 nodes spent were descending
toward unresolved leaves at the 0.003 deg floor, not toward a certificate. The 17-day estimate is withdrawn: the
real outcome of continuing would have been FAILS, not CERTIFIED, and sooner.

**Verdict.** G4b base-shade is RED: the body interpenetrates inside the declared envelope at
base <= ~110 / elbow 135 / head ~ 59.74. Under the standing rule - do not certify a body with an interference in
it - the body moves, not the envelope.

## 05:00 body change: DISC_R 72 -> 71 (base-shade interference at base 60 / head 59.74)

**Why the disc and not the shade rim, in one sentence, for whoever moves this body next:** per millimetre of change the disc
buys 0.65 mm of radial clearance while raising the shade rim moves the rim radius only 0.5 mm/mm (the cone half angle is
fixed) and shortens the shade as well, so the rim would have to move 1.35 mm for the same gap, and the disc's radius carries
no visible detail while the rim is the lamp's face.

**0.673 mm is NOT the certified margin.** It is the minimum measured over a 91-pose window (base 57-63 at 1 deg, head
59.40-60.00 at 0.05 deg, elbow 135). A measured minimum over a window is not a certificate over the box: the window was
chosen around the fault we already knew about, which is the defect this document is named for. The certified margin is the
bound sweep's claim over the whole declared box, and it is the different and larger claim. Measured on that window:

| DISC_R | min over the 91 poses | pose |
| --- | --- | --- |
| 72.0 (before) | 0.001314 mm | base 60.00 / head 59.750 |
| 71.5 | 0.323880 mm | base 60.00 / head 59.950 |
| 71.0 (after) | 0.673387 mm | base 61.00 / head 60.000 |

On the DISC_R 71 body before the design change of 05:16 (body 3a5ce7c73d18) the old contact pose base 60 / elbow 135 /
head 59.74 reads 0.944579 mm, and base-arm2 at the old 13:32 pose reads 98.916267 mm (98.258541 on R72); on the body
with the knuckle and mount (102123a2dfd0) base-arm2 reads 12.276658 mm. The R72 checkpoint is archived to data/archive/g4ckpt_base-shade_R72body.*,
because a checkpoint belongs to the body it was computed on.

**Coverage record.** A uniform grid cannot cover this box at any affordable spacing, so the coverage record is the
certificate's own subdivision, printed beside its result: axis order base, elbow, head; split on the axis with the largest
motion contribution; minimum cell width 0.05 deg; node count, bound-pruned count, unresolved leaves. A uniform scan may be
printed beside it only when labelled explicitly non-covering, and it is never the number a reader should take as the check.

## The body changed for design reasons at 05:16, and every number here was re-derived on the new one

Two design faults were visible in the render: standard cubes in the joints, and nothing at the base to mount the lamp with.
The joints were reworked into cylindrical knuckles (hub with a bore, barrel on the other link, a real 0.6 mm joint line),
and the base got a boss with a stepped collar and a set screw through its wall. The head bar is still a box: a round bar
makes the union fail where the head pin exits through the curved surface (3 boundary edges, a hole near
[28.020, 32.282, 216.484]), so a round head needs a pin boss designed for it rather than a swap, and a body with a hole in
it is not shippable.

Every number in this document was re-derived on the new body, hash 102123a2dfd0. The previous body's checkpoints are
archived to data/archive/g4ckpt_*_preknuckle.json (body 3a5ce7c73d18) and are not evidence for this one.

**A test result belongs to the body it was computed on.** Each G4b checkpoint now carries the hash of the geometry it was
computed on, and the gate's G4b line prints that hash rather than restating which body someone believed it was. Until this
change the line carried the fixed sentence "all three from scratch on the DISC_R 71 body", which went on looking true
after the body changed. That is the defect, and the rule it produces is that **a verdict line reads its own evidence
rather than restating it.** The G4b row now goes RED when the three stamped bodies disagree with the body loaded in that
run.

**Why base-shade reads exactly the same as before, and why that is a measurement and not a resumed checkpoint.** It comes
out at 12,867 nodes, 6,434 bound-pruned, 0 unresolved leaves and the same worst certified margin 0.000089 mm at base
44.248 / elbow 134.934 / head 60.586, because the binding pair is the disc rim against the shade lip, which the knuckle,
the collar and the screw do not touch. The stamps differ (102123a2dfd0 against 3a5ce7c73d18), so the identical numbers were
computed on the new body. What did move is G4a arm1-arm2, which now binds at 108.0 deg (0.48351 mm) instead of 27 deg
because arm2's shape changed, and base-arm2 clearance, which went from 0.848333 mm to 12.276658 mm.

**The 91-pose window, re-measured on the new body:** minimum 0.673387 mm at base 61.00 / head 60.000 over 91 poses. It agrees with the
0.673387 mm measured on the previous body for the same reason base-shade does: the disc rim to shade lip pair is unchanged.
Both remain window measurements. The certificate is the bound sweep over the whole box, whose margin on this body is
0.000089 mm, and that is the claim a reader should take as the check.

## 07:25 - the coverage pass: every row now says what it can and cannot certify

Main's order: a sub-check that runs out of budget or straddles a bound reports UNCERTIFIED, never clean, and the gate shows the
refused surface rather than leaving a reader to assume an open boundary came from somewhere else. Both are in the run now, and
each row prints its own limit beside its number, so a reader cannot take a sampled figure for a certificate.

**G4a is now UNCERTIFIED, and that is the substantive change.** It always read PASS on the minima over 6 poses per joint. A
6-pose sample of a 115, 135 and 120 deg range is not a certificate of non-interpenetration, and this document already holds the
counter-example: the 5-point lattice that read 12.6933 mm where refinement found 0.1213 mm, and the head-59.74 locus that was
a crossing 0.006 deg wide. The row keeps its sampled minima (base-arm1 0.06206 mm at 0.0 deg, arm1-arm2 0.48351 mm at 108.0,
arm2-shade 0.49040 mm at -6.0) and no longer claims they certify the joint box. A covering check on the adjacent pairs does not
exist yet; the cheap version is the same bound recursion G4b uses, with the contact poses excluded by name.

**G4b base-shade is CERTIFIED and this supersedes the OPEN line above.** The bound sweep finished: 12,867 nodes, 6,434
bound-pruned, queue 0, 0 unresolved leaves, worst certified margin 0.000089 mm, computed on body 102123a2dfd0. All three
non-adjacent pairs are now CERTIFIED on the body this run loaded (base-arm2 12.276658 mm at 15 nodes, arm1-shade 1.164961 mm at
21 nodes). Read the margin honestly: 0.000089 mm is the certified margin, gap minus motion bound, at the closest certified cell,
so the certificate is thin rather than comfortable, and it says bound < gap everywhere in the box, not that the clearance is
large. The 0.673 mm window figure from 05:16 and the 0.000089 mm certificate are different claims about different sets.

**G6b, refused surface, measured in the run that printed it.** The one boolean in this lane that loses surface is the round-bar
seam fixture (`core/measure_seam_provenance.py`), not the shipped body: 365 pieces refused, 111 of them within 5 mm of an open
edge, totalling 0.325504 mm2, and the mesh it leaves has 9 open boundary edges totalling 2.1114 mm. So the open boundary there
is accounted for by the surface the pass refused, and not by a defect arriving from somewhere else. On the body the gate marches
all four links read 0 open edges and 0.000000 mm, so no refused surface is hiding in the shipped mesh. The fixture is a test
pair and the row says so: what it establishes is that a boolean which loses surface gets measured and named.

**The rows that still certify less than their titles claim:** G4a (sampled, above), G5 (body-level blend uncertified), and G3
(CARRIED, and both its integrals measure the same mesh, so it certifies the subtraction arithmetic rather than the shade). The
verdict line is now computed from the rows rather than typed: `GATE VERDICT: CLOSED - not every row is green. PASS 7,
UNCERTIFIED 1, OPEN 1, CARRIED 1. Rows that establish less than their title claims: G4a, G5`. G1 and G7 carry the honest note
that they read a document and a log respectively, and G2 that closure of a link is silent about the assembly and about
interference.

## 07:29 body change: the shade rim raised 4.2 mm (RIM_Z 0 -> 4.2), body 102123a2dfd0 -> 3454402afbf0

Main's call, and the reason is the certificate itself: base-shade certified at a margin of 0.000089 mm. A certificate whose
margin is a tenth of a micron does not certify clearance, it describes how close two surfaces pass, so the body moved instead of
the margin being reported again. The lever is the rim, not the radius: the penetrating vertices sat at z 7.96-11.97 inside a disc
whose top is at z 12, so shrinking the shade radially moves the rim inward over the disc and cannot clear it.

Geometry: `scenes/lamp_complex1_junction.py`, RIM_Z = 4.2. The cone line is fixed and its bottom 4.2 mm is trimmed, so the shade
is 65.8 mm tall instead of 70 (-6 percent), the rim radius is 52.9 instead of 55, and the rim annulus closes at z = 4.2. The
collar junction is at z = 45, above the trim; that it survived is measured, not assumed: the shade rebuilt to 11,559 v / 23,118 f,
closed, 0 boundary edges, 0 non-manifold edges, 1 component, volume 59393.83 mm3.

Measured gaps on the new body (kinem1.mesh_distance, base vs shade, mm):

| pose (base / elbow / head) | R71 body | RIM_Z 4.2 body |
| --- | --- | --- |
| 60 / 135 / 59.74 - the crossing | 0.0000000 (crossing clamp) | 4.885757 |
| 0 / 135 / 59.74 - the ring at every base angle | 0.0000000 | 4.885757 |
| 114.55 / 134.87 / 60.23 - the 13:32 interference | 0.00000 | 5.526253 |
| 61 / 135 / 60.00 - the old window minimum | 0.673387 (window) | 5.045189 |
| 110 / 135 / 59.00 | - | 4.629680 |

Window base 57-63 x head 59.40-60.00 at elbow 135: 20 of the 35 poses measured before the budget stop, minimum **4.681609 mm**
at base 58 / head 59.40. That is a window measurement and not a certificate, exactly as the 0.673 mm line above was.

**G4b is now RED on this body and that is the stamp rule working, not a regression.** The three checkpoints are stamped
102123a2dfd0 and this run loads 3454402afbf0, so the row refuses to read them. Re-certifying base-shade on the new body is a
bound sweep and has not been run.

Sheet: `renders/lamp_rim_raised_sheet.png` (four views at the pose the gate was red at, a close-up of the rim above the disc,
and the numbers), from `scenes/lamp_complex1_sheet.py`.

## 07:33 the march, and the h = 1.0 equivalence main asked for: EQUIVALENT at 1.0, and not yet a win

`core/blend1.py` gains `junction_march` (curve following: seed from a 4h lattice, step 0.5h along nA x nB, project every step
onto A = B = 0 by the minimum-norm Newton step, drop and count a step that will not project) and `junction_select`, the one place
the blend asks for junction points so the selection is named per call. `JUNCTION_SELECT = 'scan'` - the march ships OFF until it
is measured, which is what `core/measure_junction_march.py` does. Fixture: the analytic shade/collar pair, box printed in the run.

**h = 1.0, tol 0.25h = 0.25:** lattice 10,433 raw points refined on the curve in 0.2 s; march 2,457 points in 6.9 s (18 seeds, 18
loops, 0 rejected steps). Every lattice point has a march partner within 0.1112 and every march point a lattice partner within
0.2074; median 0.0204 and 0.0047; **0 unmatched in either direction. EQUIVALENT.**

**Two planted controls, both seen to fail before the match was trusted.** Disjoint pair of boxes: lattice 0, march 0, both empty
as required. The same march with a 4h step: 3,236 lattice points with no partner, max gap 0.767 - the match goes RED, so it is a
test and not a formality.

**What the h = 1.0 numbers also say, and it is not flattering to the march:** 6.9 s for 2,457 points is 2.8 ms per point against
the lattice's 19 us per point, so at the h where the lattice is affordable the march is 35 times slower. Its advantage can only
appear where the lattice's cost explodes with 1/h^3 and the march's grows with curve length; that comparison has not been made.

**At h = 0.34 the run is not evidence either way.** The march was capped at max_pts 4000 (the default), so it was subsampled after
selection, and the match then reports 125 of 30,729 lattice points unmatched - a property of the cap, not of the selection. The
uncapped run needs ~10 to 20k points at 16 ms each, i.e. minutes, because the projection is done one point at a time and is
overhead-bound. Next step is to march the seeds as one batch (the same vectorised Newton step `refine_curve` already uses), then
re-run the h = 0.34 match uncapped and report the cost ratio at the gate's own h. Until then no junction number from the march is
trusted, and the blend still selects with the lattice.

## 07:36 the march: built, proven equivalent, batched, and still not faster at the gate's h - so it is not adopted

Main's stopping rule (07:35): after the batched step, run the h = 0.34 match uncapped and print the cost ratio; 3x or better keeps
the march, anything less abandons it with one LOG line carrying both ratios. Measured on the analytic shade/collar fixture, box
1 core, load 0.29-0.45:

| h | lattice | march | ratio |
| --- | --- | --- | --- |
| 1.0 | 10,433 points, 0.2 s (19 us/point) | 826 points, 0.4 s (484 us/point) | march 2x slower |
| 0.34 | 30,729 points, 2.8 s (91 us/point) | 2,552 points, 1.5 s (588 us/point) | march 1.9x faster |

Equivalence holds at both: 0 unmatched in either direction, max gap 0.1621/0.1989 at h = 1.0 (tol 0.25) and 0.0404/0.0691 at
h = 0.34 (tol 0.085). Both planted controls go red before the match is trusted: the disjoint pair gives 0 and 0, and the 4h-step
march leaves 3,288 (h = 1.0) and 1,012 (h = 0.34) lattice points with no partner. Batching all seeds into one vectorised Newton
step took the march from 6.9 s to 0.4 s at h = 1.0, and from a capped 63 s to 1.5 s at h = 0.34.

**The ratio at the gate's h is 1.9x, under the 3x bar, so the march is not adopted.** The number that would really decide it - the
march's cost on the gate's own window at h = 0.34 - is unmeasured, because building that field is the other lane's 14 min 12 s
converter run; the lattice cost there is measured at 1,911 s over 9,297,505 points (4,880 points/s). Extrapolating from the
fixture is not evidence, and the rule is applied as written: JUNCTION_SELECT stays 'scan', the march stays in the tree behind that
flag as a measured equivalent that did not pay, and no junction number comes from it.

Two lines for whoever lands the converter (main, 07:35): the same tool asked two ways reads 25,659 cells/s on a structured box
against the junction lattice's 4,880 points/s, and that comparison is what decides which way the gate asks for a field. The
converter peaks at 1849 MB and is SIGKILLed at 1993 MB on the top plate with the shipped chunk of 8192 points, reproducibly, and
peaks at 703-707 MB at the same rate with chunk 2048, whole window 901 MB - so chunk 2048 with that reason beside it.

## 07:37 the aggregation, measured against every tie we know: it does NOT resolve the rim case, and the dimension rule is the fix

sdf1 v5 installed, then superseded by v7 (chunk 2048 default, both memory numbers and the reason beside the constant; the full gate
window on v7 is 852.1 s = 14 min 12 s at 25,659 cells/s, peak RSS 742 MB - the v5 run's 942.6 s and its one-layer overlap caveat
are withdrawn with it). On top of it, `sign_aggregate`: the sign at a tie from the angle-weighted sum of every
triangle within `tol` of the minimum distance, `tol` derived as the mesh's own weld tolerance (WTOL_REL x max |V| = 2.100e-04 mm on
this body), a near-zero sum reported as undefined rather than as a side. `SIGN_AGGREGATE` ships OFF; the field path is unchanged.

Measured on every tie we know about, h 0.34, load 0.17-0.32, one core (`core/measure_sign_aggregate.py`):

| point | converter (shipped path) | plain vote | near tris | angle-weighted sum | aggregate sign | expected |
| --- | --- | --- | --- | --- | --- | --- |
| hollow i=576 | -8.689824 | 2 | 4 | -0.0002 | -1 | inside |
| hollow i=1297 | -24.375942 | 3 | 9 | 0.0000 | +1 | inside |
| hollow i=1383 | -10.480906 | 2 | 8 | -0.0000 | -1 | inside |
| hollow i=1763 | -1.555200 | 0 | 2 | 0.0000 | undefined | inside |
| rim i=466 | +1.592840 | 0 | 2 | 0.0000 | undefined | outside |

**It fails the case main named as the test.** At i=466 the two faces are opposite and their solid-angle-weighted normals cancel to
0.0000 exactly, so the aggregate reports undefined; the edge pseudonormal there gives +1.551426, outside, which is the right
answer and the one 232 of 232 rays give. And at i=1297 the aggregate returns +1 where the field is inside, so it is not merely
incomplete, it is wrong somewhere the vote was right.

**The conclusion is main's rule 2, not this aggregation:** at an exact tie between features of different dimension the
lower-dimensional feature wins, because that is the feature the point is closest to. A 0.5 degree sliver's face normal must not
outvote the edge it shares. So the fix to implement is the tie-break by dimension, taking the EDGE pseudonormal when a face
candidate and an edge candidate are equidistant - and the aggregation stays as the second opinion that shows a tie rather than
guessing it.

One more measurement worth carrying: at i=466 this lane's field reads **+1.592840** where main's converter reads **-1.592840**.
The magnitudes agree to 1e-6, so it is the same point at the same distance and the two lanes disagree about the SIGN there. That
is the defect itself, caught from both sides at one coordinate.

## 07:37 the dimension tie-break, implemented: it fires nowhere on this lane's five points, and that is itself the finding

`_feature_sign` now prefers the lower-dimensional feature at an exact tie (`SIGN_TIE_DIMENSION`, tie window mesh_tol() = 2.100e-04
mm): among features equidistant within that window, a vertex beats an edge and an edge beats a face, which is main's rule for the
rim case stated in the code. Measured on the five known points, one core, load 0.15-0.31:

    tie-break off:  i=576 -8.689824  i=1297 -24.375942  i=1383 -10.480906  i=1763 -1.555200  i=466 +1.592840
    tie-break on:   i=576 -8.689824  i=1297 -24.375942  i=1383 -10.480906  i=1763 -1.555200  i=466 +1.592840

**No number moved.** That is not the rule failing; it is this lane's field not presenting the tie. Main's diagnosis has the
closest point at i=466 lying exactly on edge (11542, 11103) with triangle 22363 winning and the converter reading -1.592840
(inside); this lane's field at the same coordinate reads **+1.592840** (outside), so the winning triangle here is the other one and
its closest feature is its own face interior, with nothing to break a tie against. Two lanes, one coordinate, same distance to
1e-6, opposite sign - which is the defect, seen from both sides.

So the tie-break stays in, it costs nothing when no tie exists, and it is not yet measured against a control: the sphere, the cube,
the 40-face in/out control and the six bore-cap ties have not been run with it on. Until they are, this is a rule in the code and
not a fix in the field.

## 07:39 the cache: one blend invocation scans the same junction three times, and every invocation scans it again

Instrumented `junction_points` during one `blend` at h = 0.3 on the analytic fixture, 1 core, load 0.20-0.45:

| call | caller | points | time |
| --- | --- | --- | --- |
| 1 | tangency | 4,000 | 4.20 s |
| 2 | feature_size | 4,000 | 4.30 s |
| 3 | curve_check -> curve_radii | 6,000 | 4.45 s |

13.0 s of a 22.8 s blend, 57 percent, and all three on the SAME (A, B, h, band): one distinct key. A content-keyed cache
(body hash, h, band) removes 2 of the 3 scans inside a single invocation. The gate's G5 row makes two blend calls on the same body
at the same h, so one gate run pays five scans for one curve. At the measured 1,911 s per scan on the real body at h = 0.34 that
is 9,555 s of one gate run for one curve, and the gate needs about two dozen invocations: 23 of 24 are pure recompute, which is
the 24x-for-1x-of-information main named, measured rather than argued.

A probe note, so nobody chases it: my first instrumented run printed "refused: tuple indices must be integers or slices, not str".
That was the probe unpacking `blend`'s return as a dict. `blend` returns (V, F, info), the h = 0.3 case completes in 22.8 s, and
nothing in blend1 changed.

## 07:41 the cache, built: content-keyed on (V bytes, F bytes, h, band), holding the lattice hits, with a stale-key control

`blend1.junction_points` now caches on a content key - md5 of V and F as float64/int64 arrays, h, and the band - and stores the
LATTICE HITS rather than a subsample, so the caller asking 4,000 points and the caller asking 6,000 subsample the same work with
the same seed instead of one cache entry being unable to serve the other. `CACHE_STATS` counts hit, miss and stored, and the gate's
G5 row prints them: on the run at 07:41 it reads {'hit': 3, 'miss': 2, 'stored': 2} for the row's two blend calls, so 3 of the 5
scans in that row were served from cache. Gate run 48 s against 59 s before, same rows.

**The deliverable is the stale-key control** (`core/measure_junction_cache.py`, all PASS, load 0.15-0.28, one core):
  same key hits and returns identical points - 1 miss then 1 hit, 0.258 s then 0.000 s
  a larger max_pts is served from the same scan, not a new one - miss still 1, 4,007 points against 4,000
  a MOVED VERTEX (1e-3 mm) misses and the curve differs - max |dP| 24.0 mm
  a changed h misses and the curve differs
  a changed band misses and the curve differs
  a second field object with identical geometry HITS, so the key is content and not identity

What is deliberately NOT in the key, stated rather than left implicit: max_pts (a view of the work, not a different question),
and the search constants no caller sets - the 0.5h lattice step, the 6e7 grid ceiling, the subsample seed. Two calls differing
only in those cannot happen in one process; if one is ever made per-call it joins the key or the cache serves a curve computed at
another resolution.

The number, beside the 31 minutes: one gate run paid five scans for one curve, 9,555 s at the measured 1,911 s per scan on this
body at h = 0.34, and now pays 1,911 s once - the same curve asked for five times, four of them answered by the cache.

## 07:44 sdf1 v7 landed on both branches, and the cache now survives the process boundary

`core/sdf1.py` md5 002e66d7e23a467e2dc7943e127fdae3 on main 9c59f710 and lamp-complex1 7cd437f1; the handed v5 and this lane's
aa204eab copy are gone from the tree. v7 masks the face-interior candidate to its triangle - unmasked, a plane projection that fell
outside the triangle was nearer than any point of the triangle, won the feature vote, and returned a face normal for a point whose
closest feature was an edge (0.246600 mm against a true 1.592840 at i=466) - and adds the feature tie rule at
FEATURE_TIE_TOL_MM = 1e-9. Re-run on this box with the landed file: **25 PASS 0 FAIL in 26 s**, one core, load 0.41-0.46, so the
result belongs to the body it was computed on here too.

The cache's second half: one file per key on disk, named by the key's hash, with CACHE_VERSION = 1 in the key so a change to the
lattice rule orphans every old file rather than serving a curve computed under a rule that no longer exists. Control: memory
cleared and fresh field objects, so it reads as a new process; the second call is served from disk with identical points
(disk_hit 1, miss 1, identical True). In-process caching saves the five scans inside a run; this is the part that makes the gate's
two dozen invocations one recompute.

**The v7 numbers, one set, no v5 figures left describing the same tool.** Full gate window 325 x 325 x 207 = 21,864,375 cells
exactly, 21 disjoint slices, slowest 59.1 s, total 852.1 s = 14 min 12 s, 25,659 cells/s, peak RSS 742 MB, chunk 2048, post-bore
mesh, 1 vCPU / 1993 MB / no swap. 25 PASS 0 FAIL in 20 s, the shade ray-cast pin green at a zero threshold. In-band exactness
0.000e+00 mm, and 236 of 237 in-band points bitwise identical to the handed file, the single change being the point the handed file
had wrong.

**A pin built on the four hollow-body points alone would have been green on a broken converter.** v7 does not change them and the
handed file already had them right, so they do not exercise the plane-projection bug on this mesh at all; the bore rim is what
exposed it. That is why the pin's named set has to carry i=466 as well as the four.

**Why the class is closed:** the edge candidate was never able to make this mistake - `_closest_on_seg` clips t to [0, 1], so the
closest point on a segment is always ON that segment - while the face-interior candidate was a projection onto the triangle's
plane with nothing clipping it, so it was the only candidate that could vote while sitting outside its own feature. The mask in
`_feature_sign` removes the possibility rather than correcting the arithmetic, and that argument is a comment beside the mask.

NOT DONE, and deliberately: no G5 run on the settled body and no gate stamp, because the rim change is his to accept and a gate
stamp on a body he has not accepted is a stamp on the wrong body. The cache holds nothing for this body at h = 0.34 yet, so the
first G5 invocation after his answer pays one full scan and the rest are hits.

## 08:05 CACHE_VERSION bumped to 2 for v7: "carried far field plus the tie/sliver sign fix"

My first reading was that the version could stay at 1 because `junction_points` selects on |A| and |B| and the sign cannot move a
magnitude. That is true of the sign path and it is not all of what v7 changed. The sdf lane measured the handed file against v7 on
the post-bore mesh over 2000 uniform points: 12 values differ, 7 sign corrections and **5 magnitude changes outside the band**,
where the band short-circuit now returns the carried upper bound instead of the exact distance. Outside the band the number a point
returns is a different kind of number, and whether a selection threshold can ever see one is an argument I should not be winning
against a measured scan.

The asymmetry decides it: a wrong bump costs one full scan, measured at 852.1 s and 742 MB and already in this LOG. A wrong
non-bump serves a stale curve silently, which is the defect class this whole night has been about - a pin softened to green, a
reference sharing code with the thing it tests, a sign wrong where nothing looked. A stale cache is that defect with a version
number on it.

Measured after the bump, on the control suite and on a planted old entry:
  an entry written under version 1 is UNREACHABLE, not served and not wrong - the same question under version 2 misses (disk_hit 0,
  miss +1), writes a new file, and leaves the old file untouched on disk; the curve it returns is identical to the version-1 answer,
  which is what the bump is: insurance at the price of one scan, not a correction.
  the suite itself is green on version 2 (all seven cases, including a new process reading from disk with identical points).
