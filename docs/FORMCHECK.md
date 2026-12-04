# formcheck: the multi-view form validator

One command, any mesh (`.npz` with V, F, or `.obj`):

    python3 scripts/formcheck.py MESH --out DIR [--up 0,0,1] [--front 0,-1,0] [--axis auto|up|x,y,z] [--crease 20] [--against AFTER]

`up` and `front` are the only facts about the object it is given (the object faces along +front). Code: `core/formcheck1.py`,
tests: `python3 core/test_formcheck1.py` (analytic cases: sphere, torus, tube with waist, one-sided bump, crossing tubes against the
original `dihedral_sharpest_concave`, a box).

| Bare Form criterion | how it is reported |
| --- | --- |
| basic form without texture | `*_sheet.png`: clay only, no colour or material channel exists in the renderer |
| front and side silhouette proportional | numbers: height, front width, side width, ratios, silhouette areas, width per height band |
| three-quarter shows no deformity | `*_sheet.png` three-quarter cell, orthographic, same scale and light |
| connections do not look cut | numbers: every concave crease chain above the threshold, angle and location; `*_creases.png` close-ups |
| cross sections proportional | `*_sections.png` outlines at one scale with area printed; numbers: area progression, pinches, bulges, loop counts |
| local edits do not corrupt neighbours | `--against AFTER`: `*_edit.png` before / after / difference in four views, for the eye |
| left-right deviation | number: mirror distance between halves, max and percentiles, with the location of the max |

## Refusal (precondition)

If the mesh is not a closed manifold (any boundary edge, any non-manifold edge, any open component), the tool REFUSES the crease,
fold-back and pinch/bulge numbers and prints why. A caveated number still gets quoted, a refusal cannot be. Silhouette,
left-right deviation and the section progression (as outline length, not area) are still reported: they mean something on open
geometry. Reason: the first tree pass was scored on an open mesh and produced 8,283 chains topping out at 180 deg (branch stubs
ending inside other branches). The switch is `REFUSE_OPEN` in the threshold block; tested on an open box.

## Three fault classes, kept apart (they need different fixes)

1. **Fold-back** (`|signed dihedral| > FOLD_DEG`, 150): two ADJACENT faces lie over each other, the mesh has folded through itself.
   A mesh fault. It is listed first and never ranked as a crease. Adjacent means they share an edge, so this is not two separate
   surfaces touching.
2. **Crease** (concave, `CREASE_DEG` 20 up to 150): a real shape junction. Listed by chain with angle and location.
3. **Thin geometry**: a chain hosted on a closed component whose estimated radius (2 V / A) is under `THIN_RATIO` x the chain's own
   edge length. Angles there are mesh resolution, so they are counted, not ranked.

Measured on the unfused tree (first pass): 4701 chains became 2567 creases + 2071 thin; the fixed 4-edge filter and a per-edge
length scale are the same rule and do not collapse the count. The thin-host test removes 45 percent. The remaining 2567 are mostly
steep (1948 are 50 deg or more), so the tree list is still not a junction list; it needs the collar mask. Do not read a tree
crease count as a form measure until it is masked.

## The appendage signature (observed, two shapes, eight places)

Concave chains of 50 to 68 degrees sit at the root of every appendage built as a separate mass: horse ears (62, 56), hip (57),
shoulder (52); face ears (65, 64), eyelid slots (65, 67). Horse fillet sweep (same shape, `HFILLET`): fillet 0 gives 70 to 150 deg at
the same junctions, fillet 0.75 gives 52 to 62, fillet 2.0 gives 51 to 68. So blending takes a junction from 70-150 down to the 50-68
band and then stops: more fillet does not remove it. A crease in that band says "this was added", not "this was shaped badly". It
is an observation on two shapes, not yet a law.

## Reading the numbers (limits, measured)

- Views are orthographic, share one scale (0.96 x cell / bounding diagonal), one camera-fixed light and one flat background.
  Faint guide lines at bbox top, 25, 50, 75 percent and bottom are the same in every side view.
- Crease angle is the signed dihedral of `core/test_fuse_join.py`. That function takes a junction mask for a KNOWN junction. A
  universal tool has none, so every edge is measured, edges above the threshold are chained, chains under 4 edges are dropped
  as dimpling noise and counted. A 180 degree chain is a fold-back (two faces on top of each other), often a sheet or a tube
  thinner than the mesh edge. Open sheets have no outward side, so their crease sign is not reported.
- Section area is a shoelace sum over the cut segments, oriented by face normals: holes subtract, no chaining needed. It is
  exact only for closed outward components. With many overlapping components (an unfused tree) the area is a per-component sum
  and says so. With under 90 percent of faces in closed components the progression is run on outline length and says so.
- Pinch and bulge are judged only where the loop count is the same on both neighbours (branching is not a pinch).
- Left-right deviation: the mirror plane is searched within 5 percent of the width around the bounding box centre for the best
  fit, so a shape built off-centre is not punished for it. A shape that is asymmetric on purpose will report the asymmetry.
- Section axis defaults to the PCA axis of the surface. It can be oblique (the horse). `--axis up` slices level.

## Verdict: two things are PASS or FAIL, the rest are numbers

Creases are scored: an angle, a location, a chain length, and the eye decides. Two other faults are not scores, because a number next to
them invites a comparison that does not exist:

- **Fold-backs.** `|signed dihedral| > FOLD_DEG` (150 deg): two adjacent faces lie over each other, so the surface is inside out across
  those edges and its volume, its normals and anything built on it are wrong. Reported as `verdict.fold_backs` = PASS or FAIL, with the
  FAIL as the first flag in the report. A 178 deg fold-back is not a worse crease than a 60 deg crease; it is a broken object, and the
  report says so before it prints any crease number. The mesh is still scored for creases elsewhere, because the rest of it is still
  readable.
- **The resolution floor.** `sheet_separation`: area-weighted surface samples, pairs closer than the mesh's own median edge whose normals
  are at least `SHEET_OPPOSED` (-0.5) opposed. Two sheets closer together than one cell cannot be meshed: the mesher bridges them and the
  mesh folds back on itself, at a place where the field is a perfectly good distance. `verdict.resolution_floor` is PASS or FAIL, with the
  distance and the place. This is the check that names a 1.2 mm feather vane, a 1.5 mm claw tip and a 0.136 mm ear rim before anything is
  rendered, and no fillet fixes any of them: the cell, the representation or a declared minimum feature size has to change. On a coarse mesh
  whose median edge is over 5% of the diagonal the check reports `not_meaningful` rather than a fake pass.

The text report opens with:

    VERDICT   fold-backs: FAIL   |   resolution floor: FAIL   |   creases: scored
              thinnest opposite-facing pair 0.136 mm at [-0.073, 0.023, 0.025], against a 1.53 mm median edge (27 pairs under it, ...)

Thresholds live in the same block at the top of `core/formcheck1.py`: `FOLD_DEG`, `SHEET_FACTOR`, `SHEET_OPPOSED`. Tests for both are in
`core/test_formcheck1.py` (a flipped face on a closed box must FAIL fold-backs and still be scored; a 2.5 mm shell meshed at 20 mm cells
must FAIL the resolution floor; a solid sphere must PASS both).

## Self-intersection is the third validity fault

`self_intersections`: PASS or FAIL, on the same verdict line as fold-backs and the resolution floor. Two classes, because they need
different tests. **Crossing**: two non-adjacent triangles straddle each other's plane by more than a tolerance (default 2% of the median
edge, which keeps shared-edge neighbours out because their shared vertices sit on the plane). **Duplicate**: three vertices in the same
places as another face's three, any order, either winding. Broad phase is a KDTree on triangle centroids sized from the triangles
themselves, so it is O(n log n) and the pair tests are vectorised: the 340k-triangle p14 face takes 4 seconds.

Pinned cases in `core/test_formcheck1.py`: a closed box and a sphere PASS, a box with one face duplicated and reversed FAILS (that is the
tower's terrace fault in miniature), two crossing triangles FAIL. Known limit, stated in the result rather than hidden: a coplanar partial
overlap that is not an exact duplicate (two faces in one plane, partly overlapping, different vertices) is not detected; that needs a 2D
polygon clip.

The verdict line now reads, at the top of every report, before any score:

    VERDICT   fold-backs: FAIL | resolution floor: FAIL | self-intersection: FAIL | creases: scored
