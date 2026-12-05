# Chair exam: timber and moulded

Exam, not a product. No chair-specific tool was added. Where the toolbox cannot do what the chair needs, that is the finding.

Every sheet carries its pass number and the 8-char hash of the build it drew, in its own directory under `renders/chair/`. All views are orthographic, flat neutral background, clay alongside colour, shape only.

## VERDICT

**TIMBER, pass 10, hash b6e65c5b, h=3.0 and 4.0 mm.** Re-measured under the corrected wall test, so it is not the pass-9 verdict from a different instrument.
Fold-backs PASS. Resolution floor PASS, no opposed pair (solid members: the timber chair has no two sheets to be thin). Self-intersection PASS, 0 crossing pairs on the exact triangle test (plane-straddle-only 1411). Creases 19301 of 387942 edges (4.98%) over 25 deg at h=3.0 mm and 15579 of 216444 (7.20%) at h=4.0 mm; concave over 2023 and 1451; peak NOT quoted, because it moves with the cell (90 deg at 3.0 mm, 97 deg at 4.0 mm).

**MOULDED, honest build, pass 12, hash e365c131, h=2.5 mm reference and 3.0 mm second cell, split shading at 25 deg.**
Fold-backs PASS. Resolution floor PASS, no opposed pair thinner than 5.48 mm found at h=2.5 mm (2.19 cells, 2.19x the threshold; converging from above - a sampled minimum can only fall as the cell refines). Self-intersection PASS, 0 crossing pairs on the exact triangle test (plane-straddle-only 1236). Creases 10212 of 1108884 edges (0.92%) over 25 deg at h=2.5 mm and 8724 of 766200 (1.14%) at h=3.0 mm; concave over 8121 and 6903. One closed manifold, 0 non-manifold edges, 0 of 400 odd rays. It carries a visible step at the seat-back junction, which is gap 4 below.

The moulded chair is the one the toolbox cannot finish, and it fails at exactly one place: the seat-back cove.

**MOULDED, fade workaround for gap 4, hashes 4257e8ca (12 mm) and c0a79256 (40 mm), h=4.0 mm.** Not the exam result. The workaround fails at both ends, and that failure is the finding.
At 12 mm (4257e8ca): fold-backs PASS, resolution floor PASS at 7.54 mm = 1.89 cells, self-intersection PASS (0 exact, plane-straddle-only 241), creases 6760 of 430284 (1.57%), peak 81 deg not quoted. The step is still visible.
At 40 mm (c0a79256): fold-backs PASS, resolution floor PASS at 8.77 mm = 2.19 cells, self-intersection PASS (0 exact, plane-straddle-only 216), creases 5986 of 428454 (1.40%), peak 75 deg not quoted. The step is gone and the design has changed with it: the seat-back junction's blend spreads across the seat's rear, pulling the seat's back edge in 5.1 mm (depth 455.2 -> 450.2 mm) and turning the side profile into one continuous curve from front edge to back instead of a seat meeting a back. The seat's FRONT edge is unchanged to the millimetre: the front surface's y position in 2 mm z bands from 425 to 470 mm is identical between the honest build and the 40 mm fade, so the loss is at the junction, not at the front edge.
There is no fade value where the step goes and the form holds, which is what a smoothstep on a gate field with no curvature control should be expected to do: one knob, trading joint against form.

## 1. Timber: the toolbox can do this chair
Every edge a small round, every joint a visible boolean (hard union, no fillet). Four legs 32 mm square tapering to 24 mm, stretchers 20 mm, flat seat 32 mm with a 6 mm round on the top edge and 3 mm underneath, seven vertical slats 20 x 12 mm, rear leg and raked post one member bent at seat height.
Measured: height 850.0 mm, width 460.9, rake 12.06 deg, dish 7.96 mm, seat 450.0. Creases are the cell's faceting, not the shape: 4.98% at a 3.0 mm cell against 7.20% at 4.0, and the two are not comparable with each other.
The whole chair is a boolean expression over rounded boxes. Nothing had to be worked around, and no tool was added.

## 2. Moulded: the toolbox can do the shell, not the joint
Seat and back are one shell: a single blended solid (fillet_union, seat-back radius 75 mm, leg radius 50 mm), then a two-sided wall of 12 mm as a band of the distance field, open at the feet. Legs flow into the seat with no joint line; the shell is one closed manifold.
It cannot make the seat-back cove disappear. The cove has to be gated, because ungated fillet_union flares outside both parts at the end of the crease curve (measured: 22 mm each side at r = 75 mm, width 505 mm against 460), and a gate cut on a plane leaves a step: a flat cut cove is a knife edge with a 90 deg crease, and it is visible in every view and in the side section at y 0.21 to 0.24.
The fade workaround replaces the plane cut with a smoothstep over the gate field. Its numbers improve monotonically with the fade: thinnest opposed pair 6.62 -> 7.54 -> 8.77 mm and creases 1.66% -> 1.57% -> 1.40% at fade 0, 12 and 40 mm. But the numbers improve while the form degrades: at 40 mm the fade is more than three times the wall, and it smooths the design rather than the joint. The workaround cannot remove the step without removing the seat's edge, so it is not a substitute for the primitive. It is a scene expression on an existing blend, not a toolbox primitive.

## The gap, in one sentence
The toolbox has no fade-gated fillet: a cove that must be gated to stop it flaring can only be cut flat, which leaves a visible step and a knife edge, and a scene-level fade can only remove that step by also removing the seat's own edge, so a moulded chair with no visible joint cannot be built from it yet.

## Shading: what the pictures are drawn with, and why
Every sheet is drawn with **split shading at 25 deg**, declared per sheet and printed on it with the count of edges it leaves hard. The number is a per-sheet declaration, defaulting to the crease angle; it is not a property of the mesh.

The reason is measured, not chosen. A grazing scanline across the cove crosses 38-58 cells of surface in 92-142 triangles, about one triangle per 0.4 cells, so a scanline sees far more facets than cells. At those triangle boundaries the median grey step is 0.0 levels in both modes, because most neighbouring triangles are near-coplanar. The banding lives in a minority of boundaries: 9, 11, 13 and 9 of 125, 141, 120 and 91 step more than 2 levels under **flat**, and 0, 0, 3 and 3 under **split**. So the facet banding is concentrated where the dihedral is large, and split shading removes it.

The same measurement is the correction to my own first band counter: a plateau count over the whole row called a smooth 8-bit ramp 77 bands, because a steep gradient at 8 bits also produces plateaus of 2-3 px. The instrument has to measure the quantity the hypothesis is about, so the count is now taken at triangle boundaries, where a facet boundary actually is.

## The resolution floor: three cells, and two laws
Measured on the same geometry at three cells, n=120000 samples, seed 0, with the three-condition wall test:

| cell | thinnest opposed pair | in cells | margin over the 2.5 mm threshold |
|---|---|---|---|
| 4.0 mm | 6.62 mm | 1.66 | 2.65x |
| 3.0 mm | 5.58 mm | 1.86 | 2.23x |
| 2.5 mm | 5.48 mm | 2.19 | 2.19x |

The pair drops 1.04 mm from 4.0 to 3.0 and 0.10 mm from 3.0 to 2.5: it is converging to about 5.5 mm, not still descending. The floor was measured on a surface whose own facet deviation falls with refinement (3.186 deg at 4.0 mm to 1.648 deg at 2.5 mm on the flat rim), so the surface is not what limits the number, and a failure-to-find on it is not discounted by any roughness of its own.

**Law 1. A margin that grows in cells as the cell refines is a geometric clearance; one that shrinks is the sampling.** 1.66 -> 1.86 -> 2.19 cells while the pair went 6.62 -> 5.58 -> 5.48 mm. If the thinnest pair were an artefact of the sampling, refining would shrink the margin; it grows, so the clearance is real geometry and the verdict gets stronger at the finest cell.

**Law 2. A sampled minimum is an upper bound and a failure to find, not a proof.** A finer cell finds more pairs, so the measured minimum can only fall as the cell refines, and nothing can be said about the gaps between samples. So the line says what the instrument found and how far above the threshold it is, never "at least", and it quotes the finest cell rather than a middle one - quoting a middle cell throws the stronger result away.

## Creases: what the fraction means, and the exponent of the population
The crease fraction is the number of edges whose dihedral exceeds 25 deg, over the total edge count, at a stated cell. It is a faceting number: it falls as the cell refines (moulded 1.66% at 4.0 mm to 0.92% at 2.5 mm) because the same curves are carried by more edges, and the total grows as 1/h^2.

What the fraction cannot say is whether the crease population is a set of curves or area noise. The count against 1/h can. Moulded, four cells:

| cell | crease edges | total edges | fraction |
|---|---|---|---|
| 4.0 mm | 7161 | 430620 | 1.66% |
| 3.0 mm | 8724 | 766200 | 1.14% |
| 2.5 mm | 10212 | 1108884 | 0.92% |
| 2.4 mm | 10392 | 1199652 | 0.87% |

Fit against 1/h: **exponent 0.74** over 1.67x in 1/h. Area noise would be 2, a line population 1, a fixed unresolved set 0. Local exponents are 0.69 (4.0 to 3.0), 0.86 (3.0 to 2.5) and 0.43 (2.5 to 2.4). The population is line-like, so the creases are curves on the surface rather than tessellation noise. But the exponent is not stable over this range and the last step is nearly flat - 10392 against 10212 for a 4% finer cell - so it is quoted with its four cells and its three local values, never alone. It says the creases are lines; it does not say they have converged.

Peaks are withdrawn project-wide. A peak angle is a faceting number and moves with the cell (80 deg at 4.0 mm, 97 deg at 4.0 mm on the timber chair), so the fraction over a stated angle carries the crease statement on its own.

## The ripple on the seat pan, measured and closed
The pass-12 top view shows a faint ripple across the seat pan that the 3.0 and 4.0 mm sheets do not. It was measured rather than explained, and the explanation that seemed most likely was wrong.

**The member at fault is the pan, not the wall.** The whole exam argues about the wall - the resolution floor, the 12 mm member, the two-sided band - and this ripple is on the seat pan, which has 12 mm of wall nowhere near it. A reader who has followed the wall argument will otherwise assume the ripple is a wall effect.

The likely one was that 12 mm is not an integer number of cells at 2.5 mm (it is 4.8, against 4.0 at 3.0 mm and 3.0 at 4.0 mm). A build at **h=2.4 mm, where 12 mm is exactly 5.0 cells**, was the test, and it failed: the structure is still there and slightly stronger, 85 direction reversals along a seat row against 83, at the same median pitch of 4.77 mm.

What it is, measured:
- **Not concentric bands.** An azimuthal average of the grey about the dish axis has zero steps of 2 grey levels or more at every cell, including 3.0 and 4.0 mm. "Concentric rings" was a reading of the picture, not its content.
- **The pitch follows the cell, not the shape and not the image grid.** Median pitch along a seat row: 4.77 mm at 2.5 (1.91 cells), 4.77 mm at 2.4 (1.99), 5.57 mm at 3.0 (1.86), 7.16 mm at 4.0 (1.79). A dish contour would hold its pitch in mm across cells; this does not.
- **Control on the image grid.** The same 2.5 mm mesh drawn at 720 px and at 1440 px keeps the pitch at 4.77 mm while it doubles in pixels (3.00 px to 6.00 px), and halves the per-pixel grey step (1.09 levels to 0.57). The pitch is in the mesh; the pixel grid only decides how many pixels one cycle gets.

**The alternating-diagonal hypothesis, tested and dead.** A two-cell period is the signature of a checkerboard diagonal orientation, which was the leading mechanism. Measured on the pan at 2.5 mm: 31468 pan triangles, 2.23 per cell, each triangle's normal compared with the area-weighted mean of its edge-neighbours, binned by cell. A checkerboard puts neighbouring cells in antiphase, so the lag-1 autocorrelation would be negative. It is +0.36 in x and +0.36 in y at 2.5 mm (+0.28 and +0.31 at 4.0 mm), falling to +0.16 at lag 2 and +0.29 across the diagonal: a smooth, spatially correlated field that decays with distance, with no antiphase anywhere. The diagonals do not alternate, so the ripple is not a triangulation artefact and the fix is not a consistent diagonal.

**The near-tangent-dish hypothesis, tested and dead.** Two tests at a fixed 2.5 mm cell. First, the dished pan against the flat rim, each triangle's facet angle against the area-weighted mean of its edge-neighbours, with the rim window defined by DISTANCE TO THE SEAT EDGE (more than 22 mm from it, past the 14 mm edge round) rather than by radius: dish 0.825 deg against rim 0.707 deg at 2.5 mm. Second, the dish radius moved by rebuilding at dish depths of 4, 8 and 16 mm (R = 4.51, 2.26 and 1.14 m): 0.639, 0.844 and 2.218 deg on the same window, with the rim control identical to three decimals between the 4 and 8 mm builds because it is the same triangles. A near-tangent field would make the FLATTER dish the rougher one and would carry the roughness with R; it does the opposite. Tangency is innocent.

The facet deviation does not trend with the cell: rim 0.540 deg at 4.0 mm, 0.406 at 3.0, 0.707 at 2.5, 0.425 at 2.4; dished pan 0.364, 0.120, 0.825, 0.750. It sits at a noise floor of about half a degree at every cell. So the surface neither roughens nor visibly converges over this range; it is already at the resolution it can be measured to.

Two earlier versions of this paragraph were wrong, and both are worth naming because both are instrument faults. The first selected triangles by normal z > 0.5, which caught the wall band and the seat's edge roll, and quoted the rms of a normal DOT PRODUCT as a figure in radians - a dimensionless cosine, quadratic in the angle at small angles. Together they made the pan look ten times rougher at the fine cell than it is. The second kept a rim window keyed on radius alone, which caught the edge roll at some cells and not others and read the rim at 3.186 deg against a dish at 0.329 - a control five times its subject, which is how that error announced itself. A selection window is part of the instrument, and a control that reads far from its subject is not a control.

**What sets the 2-cell period: the field, not the extractor.** Three builds at h=2.5 mm with the same row instrument. An analytic sphere of the dish's own radius, R = 2.2603 m, extracted by the same surface nets, reads 14 reversals at a 1.34-cell pitch and 0.02 grey levels of step: smooth. So the extractor does not ripple on a clean smooth surface at this cell, and the topology is innocent. The chair's solid field extracted alone, without the wall band and without the redistance, reads 25 reversals at 1.90 cells and 0.29 levels: the period is there at a seventh of the amplitude. The full build reads 83 reversals at 1.91 cells and 1.09 levels. The seat top is the same sphere in all three, so the difference is not the shape: the chair's field is a composition whose gradient magnitude varies across the pan, and a surface-nets vertex, which is the mean of the edge crossings, is only unbiased where |grad| = 1. Two details make the result readable to someone who was not here. The sphere's 14 reversals at 0.02 grey levels is the INSTRUMENT'S FLOOR at this cell, not a small ripple: it is what smooth means here, so the solid field's 0.29 is a real signal at fifteen times the floor rather than a judgement about what counts as rough. And the PERIODS differ - 1.34 cells on the sphere against 1.90 and 1.91 on the chair - which is a second refutation of the extraction lattice: an artefact of the grid would carry the same period in both builds, and instead the period moved with the field. The band and the redistance amplify the pattern 0.29 to 1.09 levels without moving its period, which is what an amplifier does rather than what a source does. This is the same finding as gap 3 below, seen at the pan instead of at the cove.

**So what the pan's surface is: sound, and the ripple is the readout.** The last sub-degree of facet-to-facet normal change is enough to move the grey by one or two levels, and it is read out at 3 px per cycle at 2.5 mm against 4.5 px at 4.0 mm. The surface is not rough; the picture of it is.

**The back-panel striping is a different animal and it is the readout entirely.** Same instrument on the back panel: at 720 px the row shows 32 reversals at a 4.77 mm pitch, which is 3.00 px; at 1440 px the reversals collapse to 4 with no fine pitch left, and the mean grey step falls from 0.51 to 0.31 levels. The 3-px structure is gone at double resolution, so it is an image-grid artefact and not mesh structure at all - which is the opposite of the seat pan, whose pitch held at 4.77 mm while doubling in pixels. The two are not the same phenomenon, and the back panel needs no geometry work.

So it is a tessellation-scale shading ripple of about 2 cells period, present in every build, with an excursion of 2-3 grey levels per cycle. What changes is visibility: a cycle is 3 px wide at 2.5 mm and 4.5 px wide at 4.0 mm at 629 px/m, so only the fine builds put a visible ripple inside one pixel. It is a render-side visibility of a mesh-side ripple, and the two are not quoted as one number.

The rule it leaves: a feature needs enough cells, and the cell size also has to be quoted against the render resolution, because a ripple of 2 cells period is invisible above about 4 px per cell and visible below about 3.5.

## Scale bar: measured back out of the saved file
The bar is the only long run of its own colour on the sheet, so it is found and measured after the fact rather than trusted as declared: "62 px at 587.3 px/m = 0.1056 m (+/- 0.0017 m, one pixel), declared 0.1024 m - agrees within two endpoint pixels". A declared scale on a sheet whose job is dimensions is the one place a declared number is not good enough. This is a project convention, not a chair note.

## Dimensions, both chairs
| | timber (b6e65c5b, h=3.0 mm) | moulded (b5d41330, h=4.0 mm) |
|---|---|---|
| seat height | 450.0 mm | 450.0 mm (rim 452.5 in a window that catches the cove) |
| width | 460.9 mm | 461.8 mm |
| depth | 523.5 mm | 523.3 mm |
| height | 850.0 mm | 849.9 mm |
| dish | 7.96 mm | 8.0 mm by design, 10.4 in numbers.json whose rim window catches the cove |
| back rake | 12.06 deg | 11.97 deg |
| wall | 32 mm seat, 20 x 12 slats | 12 mm two-sided, 14 mm under the seat centre |
Cell sizes are stated with every number; numbers at different cells are never compared.

## Section: loops labelled by their own areas
A panel with three loops and one total area cannot say which loop is the outline, which is the cavity and which is the feature a reader is trying to identify. Every loop is now labelled in the caption line with its area, largest first, and the drawing carries the markers only - text inside the drawing either covers the subject or is too small to serve.

The dish contour was identified by area, not by eye: at z = 0.443 m the plan section has three loops - seat outline 209909 mm2, back 42631 mm2, and a circle at the centre of 14144 mm2, equivalent radius 67.1 mm. The design's dish sphere has R = 2.2603 m, so a plane 7 mm below the seat top cuts it at r = 60 mm; measured 67.1 mm against 60 mm predicted on a 4 mm cell. The circle at z = 0.434 m is NOT the dish: the same sphere has no intersection there at all, its lowest point being 0.442.

## Named gaps (all still open)
1. fillet_union flares and bumps where a part ends inside another, or at the end of a crease curve: 22 mm each side at r = 75 mm. A gate is needed, and there is no gated fillet.
2. shell_offset and thin_shell take a scalar only. The wall as a function of position works as a field expression, and a two-sided wall carries at most (t - core)/2 of the local thickness; that budget is now a refusal (offset1.wall_budget) with both numbers.
3. A field offset is a distance only where |grad| = 1, so a wall declared as a field offset is not the declared thickness under blends. The re-distanced field fixes it (coves went 4.4 and 4.6 mm to 12.02 and 12.06 median). This is now a statement about the composition operators rather than about one feature: it has TWO sites on this one object, the cove and the seat pan, and at the pan it shows as a tessellation-scale ripple because the surface-nets vertex, the mean of the edge crossings, is unbiased only where |grad| = 1.
4. No fade-gated fillet: the gap above, seen a second time at the leg, where the same gate problem leaves a 90 deg leg-seat edge. Gaps 1 and 4 are ONE fault with TWO sites, which is what makes it a property of the operator rather than of the moulding - exactly as gap 3 has two sites at the cove and the pan.
5. mesh_extract is one dense grid, so a fine cell over the whole chair is out of reach. The seat rear corner and the leg foot can only be verified at a local 1 mm cell, where they read 11.25 and 11.00 mm minimum with medians of 12.00 and 12.28.

## Toolbox findings from this exam
- **Fixed tonight:** mesh_extract produced zero-area faces and 180 deg edges whenever a declared offset was an exact multiple of the cell (the isosurface lands on grid nodes). Pinned in core/test_cellalign.py; the chair's own patch went from 2712 degenerate faces and 4 non-manifold edges to zero, with no extra triangles.
- **Fixed tonight:** component_roles raised UnboundLocalError on the array form, so every multi-component mesh died inside Mesh(). Pinned in core/test_component_roles.py.
- **Fixed tonight:** the sheet_separation wall test. It now requires all three conditions - the two faces are antiparallel, material lies between the sheets, and the faces are not adjacent - because either of the first two alone admits a class of pair that is not a wall: antiparallel alone misses a hollow's cavity shell (a 9.7 mm wall reading PASS), material-between alone admits a corner. The pass-10 FAIL that followed was the instrument, not the chair, and it is logged as an open finding naming the instrument and its commit (297e4a7).
- **Fixed tonight:** the closure test's edge key was a*len(V)+b in int32, which overflows above 46340 vertices. This mesh has 143536. Re-measured with a key-free ray-parity script: 0 non-manifold of 430620 edges, 0 of 400 odd rays. The two measures fail differently and they agree.
- **New rule:** exact coincidence between a declared number and the grid is a degenerate configuration. offset1.cell_coincidence warns with both numbers at the point of declaration.
- **New rule:** a two-sided wall must satisfy wall <= (t - core)/2, checked before the field is built.
- **New rule:** a test must not be replaced by a weaker one. A new condition is added alongside the old one, never instead of it, and a verdict that changes when a test is replaced is telling you the replacement was a regression. A test that fails on a feature every object has is broken, not strict.
- **New rule:** text never shares pixels with the subject. A caption strip inside the drawing area occludes, so the band is reserved (34 px under each panel row), and every panel prints its fit margin - 70 px for the orthographic views, 166 px for the top, 19 px for the three-quarter, which is the panel where the fit is nearly exhausted.

## Not done
- The seat-pan ripple is measured and explained (above); the back-panel striping is separately measured and closed as a 3-px image-grid artefact. Redistance and point-splat aliasing are ruled out and a flat plate through the same path is clean, but the period measurement (11.6 px at h=4 against 4.1 px at h=3) is too weak to be a result, and it should be re-taken with the pitch-in-cells instrument that settled the seat pan.
- The timber section series is verified: 24 panels, the 32 mm seat sampled by four sections at about 8 mm steps (50, 52, 52 and 53 per cent of the height), four ~1000 mm2 leg loops below the seat summing to 4014 mm2, and the dish contour again identified by area at 52 per cent. The moulded series has the finer dense band.
- The seat rear corner and the leg foot are verified only at a local 1 mm cell (gap 5). That is not an unstarted check and not a chair fault: it is blocked on the extractor, which is one dense grid and has no local refinement path, so a whole-chair fine cell is out of reach at any useful cost. If mesh_extract gains a local path, these two come back and the exam has nothing left that its own instrument cannot reach.
- The moulded chair has sheets at 4.0, 3.0 and 2.5 mm and a 2.4 mm build exists for the ripple test but has no sheet. The timber chair has two cells (3.0 and 4.0 mm).
