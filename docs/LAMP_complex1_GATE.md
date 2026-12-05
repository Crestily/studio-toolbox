# Complex lamp 1: gate status, line by line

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
    sized at about 23 million cells at h = 0.34 (shade bbox 112 x 112 x 72 mm) and needs its own slabbed run. h is forced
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
3. G5 the blend on the real trimmed shade mesh (23 million cells, slabbed run).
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
