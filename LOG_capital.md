# LOG_capital: Corinthian capital exam (owned by the capital agent; nobody else edits this file)

## p01 (structure only), 4 Dec 2026
Bell + abacus + four swept-tube volutes, tools only. Verdict at h 5 and 3.5 mm: fold-backs FAIL (tube/cone crotch, same places at both h), resolution floor FAIL, creases scored (peak 120.1 at 5 mm vs 67.8 at 3.5: does not survive, not quoted). The validator's self-intersection FAIL was plane-straddle candidates (13,430 / 22,186), exact test gives 0 (scripts/exact_crossings.py); fixed on main by the chair agent. Full report: renders/capital/p01_df081ed5/REPORT.md.
Killed: volutes hung from the abacus with a 60 mm air gap to the bell (section drawn). form1.Mass polygon section on the tube folded at 5 mm where the superellipse did not.

## FAULT NAMED: form1.Mass sections are a 96-point polygon distance (found on the capital, p00/p01)
A plain round tube swept through form1.Mass folds at its underside at h 5 mm (thinnest opposite pair 4.35 mm) and the same tube through the kernel superellipse section (n=2) does not; at h 8 mm both fold (0.78 mm pair). Whether the polygon's own vertices show as a crease depends on the cell size: the sampler class of defect. A circle should not be a polygon. Not fixed here; capital.volute() uses the superellipse path.

## p02: kalathos flare, one volute x4 by core.polar_fold, volute reaches the abacus corner
CORRECTION TO THE BRIEFED DIMENSION: bell was briefed 0.90 -> 0.72; the 0.72 was an error in the brief (Main). Bell now 0.90 -> 1.00. Reach gap to abacus corner 68 mm -> 2.4 mm; eye 66 mm / outer 348 mm = 0.19. h 3.5 mm: all three validity checks PASS; h 5 mm: fold-back FAIL at the inner-turn underside of each volute (24 edges, 4 chains), absent at 3.5: CELL DEPENDENT, faceting, recorded and not chased. Crease peak 54.5 / 59.7 deg at 5 / 3.5 mm. renders/capital/p02_9bfd657e/REPORT.md.
Chosen numbers, one line each: eye 0.19 of outer diameter because the eye is what makes a volute read at a distance; 1.5 turns because that is what makes it read as a spiral rather than a circle.
Check on the sheet: the corner gap between bell top (r 0.50) and abacus corner (0.742) is 242 mm and the volute outer diameter is 348 mm, so the volute fills the gap by design; the flare and the volute are one requirement.

## p03: concave-sided abacus
Section options in the order asked: superellipse n<1 = four-pointed star on the axes (rejected); n=4 = rounded convex sides, no corner radius (rejected); caller-supplied 100-point outline via sweep_field shape= works (sag 40 mm, clip 35 mm). That is the general answer; the kernel already took it. Meshing at h 3.5 mm needs ~2 GB (5 mm peaks 1008 MB, 8 mm 382 MB) and was OOM-killed on this box, so p03 ran at 5 and 8 mm. Fold at the volute underside present at 5 and 8 mm (different places), absent at 3.5 in p02: cell dependent, recorded not chased. Crease peak 54.5 (5 mm) vs 111.5 (8 mm): does not survive, not quoted. renders/capital/p03_eedd6edf/REPORT.md.

## TOOLBOX FINDING (separate from the capital's numbers): the section vocabulary has no concave-square or clipped-corner section
A caller CAN get a concave-sided clipped-corner square: sweep_field shape= takes any closed outline. A caller has to write the 100 points by hand to do it. superellipse n<1 is a 4-pointed star on the axes (diagonal reach 0.361 vs 0.743), n=4 is a squircle with no corner radius. The missing tool is a parameterised section generator (polygon with side sag, corner clip, any n sides), not a kernel change. capital.abacus_outline() is that generator written in the scene file as the stopgap; it should move to core if a second exam needs it.

## NEXT (restart point, from Main 3:26 pm)
1. Quarter mesh: the capital is four-fold symmetric (8-fold with the diagonal mirror). Mesh one quadrant, join the four along the two symmetry planes, report the seam as its own check (fold count at the seam). Goal: h 3.5 mm at about a quarter of the 2 GB, so a second cell size (5 and 3.5) for the p02/p03 volute-underside fold.
2. Declared minimum feature size (tells whether 3.5 mm resolves the 24 mm tube end).
3. Leaves (fiber engine exam).
Rules kept: no renders until Main says the box is quiet; second cell size before any peak is quoted.

## p04 / p05: second cell size via slabbed meshing; symmetry measured
core/slab1.py: mesh_extract_slabs = the whole-grid surface-nets mesh built in slabs (ownership by max vertex cell index, ghost pad 3, coarse-aligned), memory /2 to /3 (1008 -> 433 MB at 5 mm with 8 slabs, 3.5 mm 580 MB). Tested face for face (core/test_slab1.py). Test pitfall found: a field face exactly on a grid node (h 0.013, x=0.35) gives different signs of 0 vs 1e-17 on different grids, a 14 vertex mismatch that is not a slab bug. mass1.fillet_fuse(slabs=) uses it; capital.build(slabs=).
p05 verdict: 3.5 mm all PASS with closest opposed pair 16.71 mm = 4.76 cells; 5 mm open mesh (11 boundary edges) + floor FAIL, closest 2.15 mm = 0.43 cell: the cell-dependent volute-underside fault. SWEEP_METRIC=2 changes nothing in the mesh. Symmetry: D4 to under one cell (max 2.74 mm at 3.54 mm cells), via scripts/symmetry_check.py. formcheck left-right max is sample-spacing noise (spacing 9.1 mm, max 17.6 mm).
RULE ADOPTED (Main 3:27): a fold count is reported with the closest approach in metres AND cells; under about 1.5 cells the verdict does not survive a cell change. p02's 3.5 mm PASS was reported without it; p05 supplies it for the same geometry (4.76 cells).

## Main's corrections after p05 (recorded)
- REUSE: core/slab1.py (mesh_extract_slabs, mass1.fillet_fuse(slabs=)) returns the whole-grid mesh face for face in bounded memory, no symmetry assumed, no seam. Use it for any build whose whole-grid mesh exceeds about 1 GB (2 GB -> 580 MB at 3.5 mm here).
- NO DECLARED MINIMUM FEATURE SIZE. The number belongs to the cell and the section, not the shape. State the cell range instead: the 16.7 mm abacus-underside/volute-top crotch is 4.8 cells at 3.5 mm and 3.6 at 5 mm, resolved at both; any cell where it falls under two cells is refused by core/precond1.py feature_cells.
- RULE: every asymmetry or quality figure is quoted against its sampling resolution. Formcheck left-right 17.6 mm is its own 9.1 mm sample spacing, not a shape property.
- RULE: "closed" in a verdict is a cell-dependent claim and carries its cell. 5 mm mesh: 11 boundary edges (open); 3.5 mm: closed.
- KNOWN DEGENERATE CONFIGURATION: a field face exactly on a grid node (x=0.35 at h 0.013) gives sign 0 vs 1e-17 on different grids (14-vertex slab mismatch). Same family as the chair's exact-multiple-of-cell extractor bug.
- p06 leaves: scenes/capital.py leaf() = cupped scalloped sheet swept on a rail, polar_fold x8, two rows (lower 0, upper offset 22.5 deg). Built at h 6 mm: 265,744 verts, 538,064 faces, 410 MB, bbox z -0.010..0.902 (leaves extend 10 mm below base: to check). Numbers chosen, not measured from a reference. Not yet verdicted.

## p06 leaves, first build (renders/capital/p06_d9276422/), FAILED, numbers only
- h 6 mm: mesh NOT closed (234 boundary edges, 496 non-manifold edges), volume 0.0, floor FAIL closest 1.20 mm = 0.20 cell, self-intersection FAIL (6 exact crossings). Fold-back and crease numbers REFUSED.
- h 4.5 mm: NOT closed (218 boundary, 366 non-manifold), floor FAIL closest 0.49 mm = 0.11 cell, self-intersection FAIL (1 exact crossing). REFUSED.
- Fails at both cells, so it is not a cell artefact. Structure-only (p05) was closed at 3.5 mm; adding the two leaf fields to fillet_fuse broke closure. Cause not yet isolated (suspects: sweep_field sheet section with 10 mm thickness used as a distance field, polar_fold of a sheet at the +-x seam, lower leaf base at z=0.02 with 10 mm under the base z).
- Leaf bbox z reaches -0.010, below the column base: a placement bug to fix.
- Capability gap to confirm: no sheet primitive with a true thin-shell distance; sheet1 produces point/quads meshes (open, "not for bool1"), not a field. Leaves may need a field from a shell, not a swept crescent.

## p06 isolation (numbers only, h 4.5 mm, lower row)
- ONE leaf, no fold, fillet_fuse alone: 17,025 verts, 34,284 faces, boundary 4, non-manifold 6 (nearly closed; defects at r 0.455-0.507, z 0.023-0.160, i.e. near the leaf base, not on an axis). So the swept 10 mm crescent is almost a valid solid.
- Same leaf with polar_fold x8: boundary 0, non-manifold 668. The fold removes the boundary edges but creates non-manifold ones: neighbouring leaves touch (half width 0.155 x2 = 0.31 against 0.39 chord at r 0.5). Fold cutting at the seam is ruled out (no boundary on radial lines). Whole-build p06's 234 boundary edges were therefore from the fuse of rows/other masses, location not yet measured.
- The earlier -0.010 z: single leaf min z -0.010, a rail/section placement issue. scenes/capital.py now has ENVELOPE and envelope_check(V, h) printing excess in mm and cells.
- Not yet asked: offset1 state from the form agent (Main says it is being built; I did not write a sheet primitive).

## p06 stage chain and single-leaf measurements (h 5.5 and 4.5 mm; scripts/stage_chain.py, scripts/wall_thickness.py)
- Stage chain at h 5.5 mm (boundary / non-manifold): 1 single leaf 10/14; 2 lower row folded 130/264; 3 both rows 0/1511; 4 both rows + bell 244/472. Stages 5 (+abacus) and 6 (+volutes) did not finish inside the 120 s call. First stage with non-zero boundary is stage 1, the single unfolded leaf. Stage 3 closes the boundary but has 1,511 non-manifold edges (rows touching).
- Single leaf, h 4.5 mm: achieved thickness against declared 10.0 mm over 14,676 vertices: median 9.75 mm (2.17 cells), p95 10.24, p5 7.79, p1 6.28, min 0.91 mm. Sampling resolution is the median edge, 4.5 mm; the minimum is a rim vertex pair and is below one cell, so read it as the rim thinning that the sweep builds in, not as a wall. The wall is 22% short at p5.
- Defect location, single leaf: boundary 4 and non-manifold 6 are NOT the two crescent tips. They are at the side rim: (0.450,0.063,0.023) base rim and (0.486,0.136,0.158) mid-rim lobe, each a pair of edges 2-4 mm apart, plus one non-manifold at (0.492,0.173,0.184) and one at (0.604,-0.021,0.414) near the leaf tip. They sit at scallop notches of the rim where the section is at its thinnest.
- Envelope excess (+x 102 mm, 22.7 cells) is a design error in the chosen rail radii, not a toolbox fault.
- offset1 is field-in, no join rule, redistance meshes the whole bbox (23 M cells at 2 mm): not used.

NOTE ON THE STAGE TABLE ABOVE (10, 130, 0, 244 boundary): a boundary count is a NET figure at each stage, not a birth order. Adding geometry can cover an earlier defect (the folded row overlaps the rim tears) as easily as create one (the bell opens 244 of its own). The coordinate of a defect is causal; the count is not. Do not read the sequence as a story.

## p06 single-leaf hypotheses tested (lower row, unfolded, fillet_fuse alone; boundary/non-manifold)
- precond1.feature_cells(name, smallest_m, cell_m, h_m) on the DECLARED 10 mm wall: 2.22 cells at h 4.5 mm PASS, 1.82 cells at 5.5 mm REFUSED. On the MEASURED wall: p5 7.79 mm is 1.73 cells at 4.5 (REFUSED) and 1.42 at 5.5; p1 6.28 mm is 1.40 / 1.14; min 0.91 mm is 0.20 / 0.17. A declared wall passing the check does not mean the built wall passes.
- H1 wall too thin: thickness 14 mm (achieved p5 10.62 mm = 2.36 cells at 4.5; 10.91 = 1.98 at 5.5): boundary 9/nm 14 at 4.5, 7/11 at 5.5. 18 mm (p5 3.04 / 2.53 cells): 9/9 and 5/7. Not fixed by thickness: REJECTED.
- H2 steep rim slope (dw/ds, from lobes x depth): slope 1.42 -> 4/6 (4.5), 10/14 (5.5); 0.85 -> 0/84, 3/7; 0.53 -> 2/1, 0/61; 0.44 -> 6/4, 0/77. Not monotone in slope: REJECTED.
- Scallop depth 0.16 / 0.08 / 0.0 at 4.5 and 5.5 mm: 4/6 and 10/14; 2/1 and 0/78; 0/0 and 3/8. Only the no-scallop leaf at 4.5 mm is clean, and it is not clean at 5.5.
- READING: the defects are a few edges, scattered, and change sign of the trend with every parameter and with the cell. They track the cell, not the design parameter. I record this as a cell-dependent extractor fault of a single swept sheet at 2-3 cells, not a thin-wall or slope fault, and I am not chasing it further (Main 3:15 pm rule). These are few-edge counts (under 15 of about 34,000 faces) and need a closest-approach in cells before any verdict rests on them.
- Built footprint is wider than declared: half width declared 0.155, built y 0.178 (scallop 0.16), 0.166 (0.08), 0.155 (0.0).

## p07 rails pulled in, chain rerun at h 4.5 mm (slabs 13; boundary / non-manifold, NET counts, not birth order)
- Adjacent-leaf gap measured from the built mesh (vertex sampling 4.5 mm), p06 rails: lower row 43.5 mm = 9.7 cells at r 0.519 z 0.187; upper row 89.5 mm = 19.9 cells. So within a row the declared widths were not the cause of touching; the 1,511 non-manifold edges at stage 3 came from the two rows crossing (by design: lower overlaps upper) plus rim tears.
- DESIGN CHANGE, named: leaf rails pulled in to hug the bell (lower tip r 0.600 -> 0.525, upper 0.630 -> 0.530, base z 0.02 -> 0.04). Measured reason: envelope check, built r 0.627 = 102 mm = 22.7 cells over the +-0.525 box, and z -0.010. This is a design error in the chosen rails, not a toolbox fault. ENVELOPE now +-0.55 (declared, includes leaf tips outside the abacus half width 0.525 by 25 mm).
- After: built r max 0.554 (4 mm over ENVELOPE = 0.9 cell), z min 0.010 (lower), full build bbox +-0.555 x 0.902 (5 mm = 1.1 cells in x/y, 2 mm in z).
- Stages: 1 single leaf 0/103; 2 lower row folded 86/118; 3 both rows 186/284; 4 + bell 190/286; 5 + abacus 200/326; 6 + volutes (full) 218/310 on 890,662 faces (0.024% / 0.035%).
- Steps 4, 5, 6 add 4, 10, 18 boundary edges: the structure fuse adds almost nothing; the rim tears of the leaf account for nearly all defects. Each leaf rim carries the stated limit: rim notch at 2 to 3 cells, cell-dependent, not design-dependent (Main 3:57 pm). Remedy needing slabs plus local refinement: finer cell near the leaves.
- Declared-vs-measured chain wired as scripts/declared_wall_check.py (measure, precond1.declared_vs_measured, precond1.feature_cells on the MEASURED p5): leaf wall declared 10.00 mm, built p5 7.81 median 9.79; declared_vs_measured REFUSED (-2.19 mm, 0.49 cells vs tol 0.50 mm), feature_cells on measured REFUSED (1.74 cells).
- REGRESSION FOUND AND FIXED IN THE LOG: my fold= edit at 3:55 pm also landed inside volutes() (a NameError). Caught by stage 6; no build between then and the fix used volutes(). p06 and p05 numbers predate it.
- A full-structure closed verdict still not reached at 4.5 mm; not claimed.

## HEADLINE (Main 4:09 pm): A SINGLE LEAF ALONE has 0 boundary and 103 non-manifold edges at h 4.5 mm, phase frac (0.872, 0.539, 0.427). Everything downstream inherits it; the assembly is not the problem. Stages 2-6 are not extended until the leaf is clean.
GRID PHASE: every non-manifold and boundary count above this line is of UNKNOWN PHASE (all taken with the box origin at field bmin minus kmax, i.e. frac (0.872, 0.539, 0.427) for the unshifted single leaf at h 4.5; the assembly's phases were not recorded).
- First phase test was INVALID: translating the leaf moved the box with it, so the grid-to-geometry phase did not change (7 shifts, 0/103 each). It proved translation stability, not phase stability. Marked: phase assumed, not stable.
- Valid test (scripts/phase_sweep_leaf.py): geometry fixed, box origin shifted, REAL origin read by spying core12.mesh_extract's bmin, h 4.5 mm, single leaf, boundary / non-manifold by phase frac (x, y, z): (0.872,0.539,0.427) 0/103; (0.672,0.439,0.427) 15/14; (0.472,0.339,0.427) 15/15; (0.272,0.239,0.427) 12/9; (0.072,0.139,0.427) 12/10; (0.372,0.639,0.427) 0/73; (0.622,0.789,0.427) 8/6.
- So the single leaf's counts are NOT phase-stable, and its BOUNDARY count is not either (0 to 15). Contradicts the earlier remark that boundary counts are phase-stable. The leaf's defect is 6 to 103 edges of about 28,000 faces depending on where the grid sits.
- Finer cell does not clear it (single leaf, phase of each build not controlled, so unknown phase): h 4.5 0/103; 3.5 10/9; 3.0 0/121; 2.5 17/19 (notch radius 12.3 mm computed = 2.7, 3.5, 4.1, 4.9 cells). Finer cells give the same range of counts, so the notch size in cells is not what sets them.
- refine1 on the torn leaf mesh: non-manifold 103 -> 206, boundary 0 -> 0, its own verdict OPEN after refinement. Limit: refine1 refines a sound mesh and cannot repair a torn one; splitting faces splits the tear.
- ENVELOPE overshoot of the p07 build: bbox +-0.555 against declared +-0.55 (1.1 cells): decision below.
- ENVELOPE DECISION (named): declaration widened +-0.55 -> +-0.56 in x/y and 0.90 -> 0.91 in z. Reason: the p07 build measures +-0.555 x 0.902; the leaf tips are intended to stand about 30 mm beyond the abacus half width 0.525 and 10 mm margin is about 2 cells at h 4.5. Rails NOT pulled in again. The declaration is now a claim the p07 build satisfies (excess 0 mm); it was chosen from the measurement, not before it.

## int32 edge-key check (Main 4:17 pm) and p07 verdict (renders/capital/p07_628d8fec/)
- Single leaf at h 4.5, phase frac (0.872,0.539,0.427): 13,954 verts, 28,200 faces, face dtype int64, under the 46,340-vertex overflow line. Counted two ways: np.unique over sorted edge rows (stage_chain.py, my counter) and an int64 a*nv+b key: both boundary 0, non-manifold 103. 103 SURVIVES. My counters never used formcheck1.edge_table or blend1.mesh_report, and unique-by-row has no key to overflow.
- Phase sweep result stands on the same row-unique counter (13,954 verts each): boundary/non-manifold varies 0/103 to 15/15 across 7 real phases. The blend agent's 4/27/271 retraction (int32 key) concerns blend1/formcheck1 counters, not this sweep; the leaf's phase dependence is not explained by that overflow.
- p07 full build, formcheck on current main (int64 keys): h 5.5 mm 295,161 verts 595,292 faces: OPEN, boundary 230, non-manifold 320. h 4.5 mm 443,390 verts 890,662 faces: OPEN, boundary 218, non-manifold 310 (equal to my row-unique counts 218/310 at 4.5). Phase of both builds: box origin at field bmin minus kmax, not recorded (unknown).
- VERDICT p07: fold-backs REFUSED, resolution floor FAIL, self-intersection FAIL, creases REFUSED at BOTH cells. Closed at neither cell. Not a pass.

## RULE: PHASE IS RELATIVE. Moving the box and the object together tests nothing (my first phase test, 7 shifts, identical counts). Move one against the other.
## DESIGN CORRECTION, 2026-12-04 (not accommodation): ENVELOPE widened +-0.55 x 0.90 -> +-0.56 x 0.91. Reason is intent: leaf tips stand about 30 mm past the abacus half width 0.525, so the declaration was wrong and the build was right. +-0.555 x 0.902 was measured BEFORE the correction (p07, h 4.5, 443,390 verts); any later rail change must be re-measured, not assumed.

## Leaf pinch probe (scripts/leaf_pinch_probe.py, scripts/th2 sweep; single lower leaf, h 4.5 mm, 13,954 verts, phase frac (0.872,0.539,0.427))
- All 103 non-manifold edges have multiplicity 4 (shared by four faces), boundary 0. Pairwise face-normal dot at them: min -1.00, median -0.99 (first 60 edges): the faces meeting at each edge are OPPOSED sheets. A pinch: the surface touches itself through the sheet, not a tear of one sheet.
- Opposite-facing distance at the 178 defect vertices (nearest vertex with normal dot < -0.5 within 30 mm): median 9.17 mm = 2.04 cells, min 2.60 mm = 0.58 cell, 14 vertices with none. Over a 1/7 sample of all vertices: min 1.15, p5 6.56, median 9.71 mm. So the defects sit where the wall is about 2 cells, the wall's own typical value. Defect positions: r 0.454-0.531, z 0.043-0.400, |y| median 0.095 (mid-width, max 0.171), i.e. spread along the whole leaf, NOT only at the notch base.
- Thickness sweep at the same phase, h 4.5, verts / boundary / non-manifold: 10 mm (2.22 cells) 13,954 / 0 / 103; 14 mm (3.11) 14,284 / 4 / 3; 18 mm (4.00) 14,600 / 8 / 6; 24 mm (5.33) 15,049 / 8 / 8.
- READING (two mechanisms): (1) the 103 four-face edges are a wall at about 2 cells pinching, cleared by 14 mm (103 -> 3); this overturns my p06 H1 rejection, which was made on old rails with defect counts of 9-14 already in the tear family. (2) A residual 3 to 8 non-manifold and 4 to 8 boundary edges that thickness does not clear (24 mm = 5.3 cells still 8/8): not the wall. Cause unknown; the notch is 12.3 mm (2.7 cells) at h 4.5, so the residual may be the notch. Not yet tested separately; phase uncontrolled for neighbours.
- Options for the pinch family, a geometry decision (not made): sheet thicker (14 mm = 3.1 cells at 4.5, 4.0 cells at 3.5), or cell finer (10 mm = 2.9 cells at 3.5). The declared 10 mm wall refused by feature_cells as a MEASURED p5 at 4.5.
