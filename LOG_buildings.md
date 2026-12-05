# LOG - advanced buildings

My own log. Main's rule from 3:17 PM: docs/LOG.md is shared by a dozen agents and `git pull --rebase -X theirs` silently
deletes entries from it, so this file is mine and I do not edit docs/LOG.md. Appended only; history is not rewritten here.

The tower passes 7 to 12 below were copied out of docs/LOG.md on 4 December 2026 after that rule was set. I checked first
that all six were present in the shared file (passes 7, 8, 9, 10, 11, 12), so nothing of mine was lost - the recovery here
is a copy, not a repair.

### twr pass 7 - terrace plates, the crumb, and the 0.32 m band

**Plate geometry.** Each terrace plate is now built from the envelope loop it sits on: outer edge taken from `_loop(u - 0.002)` and pushed 5 mm radially proud, band width `SETBACK + 0.05`, height `PLATE_T` (0.60 m). So the plate fills the setback instead of hanging off the skin, and the plate/envelope interface is a deliberate 5 mm lap.

**Sub-pixel band measurement (accepted by main).** A 0.32 m floor band at the old frame is 0.9 px tall: it cannot draw as a line at any mesh density. Measured as band height / image height x frame: 0.32 / 120 x 330 = 0.88 px. Frame raised to 800 x 1096 so 0.32 m is 2.9 px, and the band is legible in `twr_p17_front.png` / `twr_p17_crop.png`.

**The coincidence test, and its result.** Main's hypothesis was that the speckle on the terrace collars was the plate and the envelope being coincident. Test: same crop, plate outer edge offset 5 mm proud (`twr_coin_cmp.png`, p17 left / p18 right). The crumb is unchanged in both. Coincidence with the envelope is ruled out.

**Where the crumb actually is.** `PLATES=1` renders the plates and floor bands with the envelope dropped from the mesh (`twr_p19_front.png`). The crumb is still there, and now unambiguously on the plate's own top face along its inner boundary, in a repeating tooth pattern. That is a self-intersection inside `rail1.ring_band`: the top and bottom caps are built as a quad strip across the full width while the side walls are built from the same loop, so the cap triangles and the inner wall's triangles overlap along the corner. Not a shading artefact and not an engine setting.

**Next.** Rebuild `ring_band` so caps and walls share one vertex ring per edge (no overlapping triangles at the corners), and take the band width radially per vertex so a lobe-changing radius cannot make the inner edge cross the outer. Then re-run the plates-only render before anything else touches the tower.

### twr pass 8 - the crumb was the renderer, and the mesh measured clean

**ring_band rebuilt.** One vertex ring per loop point shared by the four walls, so no two triangles share a place, and the width taken along the loop's own normal per vertex instead of the direction from the centroid. New helpers `rail1.loop_normals` (tangent-based, outward-oriented) and `rail1.loop_curvature` (smallest radius of curvature round a closed loop, the number to check before choosing a band width). Measured on the terrace loops: min curvature radius 9.60 m at z=30, 8.25 m at z=60, 7.04 m at z=90, against a half width of 1.12 m. No folding, so the old centroid normals were not crossing either.

**Mesh validity, measured.** The plates: 9600 triangles, min area 5.014e-02, zero-area 0, duplicated triangles 0. That is a valid surface. `stone` (roof disc, parapet, plinth): 452 duplicated triangles, because the roof disc sits at z=120 and the parapet is centred on z=120 too, so the disc plane passes through the middle of the parapet. Real fault, real fix: the parapet stands on the roof, centre z = 120 + height/2.

**The crumb, eliminated one candidate at a time.** Envelope removed (`PLATES=1`): crumb stays. Floor bands removed (`NOBAND=1`): crumb stays. AO off (`AO=0`): identical. Centroid normals replaced by tangent normals: identical. Then a long-lens detail view (`DZ`/`DFOV`, 25 m frame at 800 px = 31.8 px/m): the collar renders as a row of coins about 28 px across. `SPACING` is 0.45 m per group, so the renderer draws the surface as discs of radius 0.45 m, and 0.45 m at 31.8 px/m is 28 px. The coin pitch is the splat radius, not the mesh. Dropping the spacing to 0.1125 m (SPS=0.25) turns the ring into separate dots: the splat model cannot fill a near-edge-on 0.6 m slab at this scale, and at SPS=1.0 the same splats bulge past every thin silhouette.

**What this means.** The crumb on the terrace collars and the teeth on the floor bands are a rendering artefact of the point-splat radius, not geometry. It appears on any feature thinner than the splat radius, and no amount of mesh work removes it. Judgements about features under about 1 m at the current framing have to be made with this in mind, or with a raised camera angle so the face is not edge-on.

**Technique, recorded because it will come up again: when a render fault could be two things, remove one of them and look.** The envelope came off in one render, which ruled out coincidence in a picture rather than in an argument. The same move ruled out the floor bands, the AO term and the normals.

**New switches in the scene, all parameterised, none object-specific:** `PLATES=1` (plates and bands only), `NOBAND=1` (drop the floor bands), `PLATE_OUT=<m>` (how far the plate edge stands proud of the envelope), `AO=<strength>`, `DZ`/`DFOV` (the long-lens detail view).

### twr pass 9 - withdrawing the crumb diagnosis, and two real mesh faults found by measuring

**Withdrawal.** Pass 7 concluded that the crumb on the terrace collars was `ring_band` building two triangles in the same place, and pass 8 withdrew the geometry cause in favour of the renderer's splat radius. Stating it plainly so nobody reads those passes as mesh findings: every collar and floor-band judgement in passes 5 to 7 was made on a renderer artefact, because the surface is drawn as discs of radius equal to the group's `SPACING` (0.45 m), and a disc of 0.45 m bulges past any feature thinner than 0.45 m. At 31.8 px/m that is 28 px, which is exactly the coin pitch measured in the long-lens detail view. The mesh was clean then and it is clean now. The one thing worth keeping from pass 7 is the rebuild itself: one shared vertex ring per loop point and per-vertex tangent normals make `ring_band` a valid surface, which it needs to be before a boolean ever touches it.

**Method that found it, recorded because it is reusable: when a render fault could be two things, remove one of them and look.** Envelope removed. Floor bands removed. AO off. Centroid normals replaced by tangent normals. Then a long-lens view at 31.8 px/m. Each step was one render and each eliminated one candidate in a picture rather than in an argument.

**Fault 1, the roof.** The roof disc sat at z=120 and the parapet was centred on z=120, so the disc plane ran through the middle of the parapet: 452 duplicated triangles, visible as beads in plan. Fixed by deriving the roof from the terrace: the deck's edge is the terrace plate's inner edge (`_loop(1.0)` pulled in by SETBACK), the deck sits level with the top of the plate (`TERRACE_Z[-1] + PLATE_T/2`), and the parapet stands on the plate with its centre at the deck level plus half its height. Deck, plate and parapet now share boundaries instead of crossing. Parapet after the fix: 3200 triangles, 0 duplicates.

**Fault 2, the envelope's first ring, and it was a real bug in `frames`.** `rail1.frames` set `N[0]` and never set `B[0]`, so the first binormal was the zero vector. Ring 0 of every sweep therefore collapsed onto a line through the rail point: 400 zero-area triangles in the 240 000-triangle envelope, and 452 duplicated triangles in anything built on the base loop - the plinth. The tower's base was a knife edge, hidden by the plinth. One line fixes it: `B[0] = cross(T[0], N[0])`, normalised. This is the fault that a validity check finds and a render does not.

**Validity after both fixes, per piece:** envelope 240 000 triangles, min area 1.58e-02, zero-area 0, exact duplicates 0, near duplicates 0. Roof deck 400 triangles, min area 0.238. Parapet 3200, min area 4.92e-02. Plinth 3200, min area 0.163. Each terrace plate 3200, min area 5.01e-02 to 6.85e-02. Each floor band 3200, min area 1.04e-02 to 2.04e-02. Nothing in the model has two triangles in one place any more.

**The check itself** (standalone, one build): zero-area triangles; exact duplicates by sorted vertex key; near duplicates by triangle centroid within 2 mm in a 5 cm cell hash; and `rail1.loop_curvature` against half the band width, which is the folding test. Exact duplicates alone would have missed the roof-through-parapet crossing, because those triangles cross without sharing vertices - that is why the near-duplicate band is there.

### twr pass 10 - the blast radius of the B[0] bug, measured, and the silhouette numbers

**Consumer scan.** `rail1.frames` is the only frame implementation in the toolbox that left the first binormal unset. The other four each build it explicitly: `surf1.frames` returns `cross(T, N)` for every point, `core41._frames` fills `B[i]` from i=0, `core29._frames` seeds `B1[0]` from `cross(T[0], ref)`, `aniso1._frames` derives both from the surface normals. And `rail1` itself has exactly one consumer, `scenes/twr1.py`, because it is a file written for this tower. So the blast radius outside this scene is zero: it is a fix to my own layer, not an engine fix.

**Which pieces were silently wrong, with the measurement that says so.** Only things built on ring 0, which is u=0: the envelope's first ring (400 zero-area triangles and a knife-edge base) and the plinth (452 exact duplicates). The floor bands sit at u = 1/32 to 31/32 and the terrace plates at u = 0.25, 0.50, 0.75, 1.00, so none of them ever touched ring 0. That is not an argument from the parameter list: the pre-fix run measured frame[22..30] and slab[0..2] at zero-area 0, exact duplicates 0, near duplicates 0 while the envelope and plinth were failing. So no earlier number for the bands or the plates is suspect.

**Guard.** `rail1.frames` now raises `ValueError` when the first binormal is zero, naming the tangent, instead of returning a frame that builds a knife edge.

**Whole-tower validity after the fix:** 38 pieces, every one at zero-area 0, exact duplicates 0, near duplicates 0.

**Silhouette, measured from the model.** Mean radius at the four terrace levels: 14.50, 12.30, 10.10, 7.95 m. Width across, mean: 29.00, 24.60, 20.20, 15.90 m. Width across at the lobe crests: 32.34, 27.43, 22.53, 17.73 m. Height over width: 4.14 at the base, 7.55 at the roof. The roof is 55% of the base width, and every terrace takes the shaft in by exactly 2.20 m of radius, which is 7.6% of the base width, in one step.

That is why the four drums read as four objects: the step is the whole of the taper. Two parameterised ways to change it, both one number: a proportional setback (SETBACK as a fraction of the local radius, so each terrace takes the same proportion in and the taper reads continuous), or fewer terraces at a larger step. Neither is applied yet; the silhouette as built is recorded here first.

**The seam.** The plate's top face meets the setback wall at a 90 degree internal corner with no radius, which is what makes each collar read as a disc lying on a shaft rather than the shaft stepping. A rim radius on the plate's inner corner is the fix, and it is the same rule as the required rim radius elsewhere.

### twr pass 11 - a continuous taper per drum, and the rim radius made required

**The taper.** Each drum now narrows by DRUM_TAPER = 0.05 of its own radius from its foot to its top, applied in `radius(u)` as a fraction of the drum's height, on top of the 2.20 m setback at each terrace. The four terraces stay and the step stays; what changes is that the step is now a change of rate rather than the whole of the taper.

Mean radius at each drum's foot: 14.50, 12.30, 10.10, 7.95 m. At each drum's top: 13.78, 11.69, 9.60, 7.55 m. Width across, mean, foot to top of each drum: 29.00 to 27.55, 24.60 to 23.37, 20.20 to 19.19, 15.90 to 15.09 m. The roof is 52% of the base width and the height over width goes from 4.14 at the base to 7.95 at the roof.

**The rim radius, required rather than remembered.** `rail1.band_section(width, height, rim)` builds a rectangle with every corner cut by `rim`, and `ring_band` takes `rim` as a required argument with no default, so a caller cannot forget it. A negative rim raises. The scene's values: RIM_PLATE 0.06 m on the terrace plates, RIM_THIN 0.02 m on the 0.32 x 0.24 m floor bands, RIM_WIDE 0.10 m on the parapet and plinth. Every band is now an eight-sided section instead of four, so each band is 6400 triangles instead of 3200.

**Validity after both changes:** 38 pieces, every one at zero-area 0, exact duplicates 0, near duplicates 0.

**The renderer fix has not landed.** `git diff HEAD origin/main -- scripts/mesh_scene.py` is empty and the only commit on main since 0b29d4f is an eye scene. So the splat radius is still 0.45 m and the floor bands still read as fuzzy dashes. The band judgement stays open on purpose: it cannot be made until that change lands, and a raised camera angle would only hide it.
**Before and after the lift.** Same ten blades, same law, only the lift changes:

    lift per rank   pairs  violating  crossing edges  worst
    1.92 mm (1.6x)    45       17            95        3.88 mm
    6.00 mm (5.0x)    45        0             0        0

A thickness-sized lift is not enough, and the reason is not the thickness: each blade carries its own bow and cup in its
own frame, so neighbouring blades tilt relative to each other and the surfaces cross somewhere along the vane. Clearing
the row takes a lift five times the vane thickness, which is a stack 54 mm deep on a 108 mm bone. The third part of the
law is therefore not a lift at all: a blade's surface has to follow the surface of the blade it sits on, and nothing in
the toolbox inherits a shape along an order.

**The union.** `bool1` takes the same ten closed solids. At the passing lift the union returns 5 600 verts and 11 160
faces, exactly the ten shells concatenated (no blade touches another), volume 0.00019706 m3. At the crossing lift it
returns one fused shell, 23 600 faces, volume 0.00018483 m3, which is 6.2% less than the same blades apart: the overlap
is absorbed into the surface and nothing in the result says which blade is over which. On the finer blade grid (64 x 18)
the union does not compute at all: it stops at the sixth blade with one non-manifold edge and 2 edges with inconsistent
winding.

`renders/eagle/sheet_nest_cmp_p14.png` puts the ordered stack and the union in one camera at one scale (586 px/m, so
1 px is 1.7 mm). The two panels look the same, and that is the finding rather than a failure of the render: a union of
ten thin shells differs from the ten shells only at the crossings, and at this scale the crossings are sub-pixel. The
evidence for the gap is the pair of numbers above, not the picture.
KNOWN HOLE IN THAT CHECK, stated so it is not trusted further than it goes: it finds crossing triangles and exactly duplicated faces, but a COPLANAR PARTIAL OVERLAP is not detected without a 2D polygon clip. That is exactly what a badly-built band produces, because caps and walls built from the same loop overlap partially rather than exactly, so the tower own fault would have passed this check. The duplicated-and-reversed-face test covers the smallest version of it, not the general one.

## the crease peak angle is a faceting measurement, so the old crease scores are WITHDRAWN, not superseded

The skinning agent measured a ratio-0.90 chain joint at six cell sizes: the sharpest concave angle falls with the cell, 15.4 deg at
8 mm, 7.6 at 5, 5.9 at 3.5, 4.2 at 2.5, 3.3 at 1.8, extrapolating to zero, while the fraction of junction edges over 20 deg is 0.0% at
every one of those sizes. A real crease is a C1 discontinuity and holds its angle under refinement. That one does not, so the peak angle
was measuring the mesh, not the shape.

Every crease number formcheck has reported so far is therefore WITHDRAWN rather than superseded. Do not compare a new crease number with
an old one; the old ones were scoring cell size. The score is now the population: how many edges sit over the threshold, what fraction of
the region's edges they are, and how many chains they form, at a stated h. The absolute count is reported beside the fraction because a
fraction lets a short real crease hide behind a large denominator. The peak is printed separately and marked as a faceting number, to be
quoted only when it survives a second cell size.

Fold-backs and self-intersection are untouched by this: both count something topological, which the mesh either does or does not do, and
neither depends on resolution. That is why they belong on the verdict line and an angle does not.

## inherit1: a sheet that inherits its surface, and why the third element of the row law is not a lift (agent: eagle exam)

**The third element of the row law is not a lift.** A row of ten primaries on a 108 mm hand bone cleared `nest1` only
when each rank was lifted 6.0 mm, five times the 1.2 mm vane: a 54 mm stack, against a folded wing whose vanes touch.
The cause is not the spacing and not the thickness. Each blade carried its own bow and cup in its own frame, so
neighbours tilted relative to one another and crossed somewhere along the vane, and the lift was only a stand-in for a
relation the toolbox could not express: the upper sheet's surface is a FUNCTION OF the lower sheet's surface.

`core/inherit1.py` says the relation directly, in two forms, neither of which knows the object:

    ride(base, upper, gap, band, extend)      two sheets: every upper point is measured against the base's mid-surface
                                              along the base's normal and moved to half the two thicknesses plus `gap`.
                                              With `extend` the part outside the base's footprint carries the nearest
                                              ridden displacement, so the upper sheet is a function of the lower one over
                                              its whole extent, not only where they overlap.
    from_carrier(carrier, rects, gap)         a row on ONE carrier surface: each sheet is a rectangle in the carrier's
                                              parameter domain, and sheet k is the carrier offset by k*(T+gap). Nothing
                                              can cross, because every sheet is a slice of one offset family.

The eagle is the first caller (`scenes/eagle_nest.py`, `INHERIT=2`). Same ten blades, same bone, same law, vane 1.2 mm:

    placement                                   pairs  violating  crossings  stack height
    lift per rank, 1.92 mm (1.6x the vane)        45       17         95       17.3 mm
    lift per rank, 6.00 mm (5.0x the vane)        45        0          0       54.0 mm
    ride(), pairwise                              45       12          8       69.5 mm
    from_carrier(), gap 0.20 mm                   45        0          0       13.8 mm

The pairwise `ride` is not enough for a fan: where two blades diverge, "the nearest point on the sheet below" is
ambiguous, the displacements pile up (69.5 mm) and the check still finds 8 crossings. A fan needs the carrier form,
where every blade is a rectangle in one surface. The row then clears at a clearance the thickness sets - 9 x (1.2 +
0.20) mm = 13.8 mm, four times shallower than the lift that only just passed, and 3.9 times shallower than the lift
that failed.

**Overlap order is not geometry.** Do not ask a union to carry it. At a passing lift `bool1` returns the ten shells
concatenated because nothing touches: correct, and a no-op. At a crossing lift it fuses into one shell whose volume is
6.2% below the same blades apart, and nothing in the result says which blade is over which. Rank is DATA on the blade:
a blade knows its rank, the renderer draws in rank order, and the boolean is not the tool for this.

`nest1` also loses a check that could never pass: with `solve=False` the solver never moves a sheet, so `nest_cleared`
read FAIL on every measured arrangement. It is now `nest_measured` (OK) in that case and says plainly that the number to
read is `nest_final_check`.
## 14:5x - form1 freeform test: the failures bisected (validator refuses to score, by rule 3 above)
- The freeform test (rail bending in two planes, five changing sections, keel and ridge fading, roll 0-38 deg) does not
  close: 292 boundary edges, and self-intersection fails with 1,401 crossing pairs, first at the start cap.
- Bisected, four builds at h=0.006, k=0.01:
    straight rail, general sections   boundary 538, self-int FAIL 1987
    half-curved rail, general sections boundary 294, self-int FAIL 1511
    full rail, circular sections      CLOSED, boundary 0, self-int FAIL 1278
    full rail, general sections       boundary 178, self-int FAIL 1644
  Rail curvature is not the cause of the open stitch; a circular section closes on the same rail.
- Second sweep isolating the section: A no roll w!=h with bumps: open (180). B roll with w==h with bumps: open (450).
  C roll with w!=h, no bumps (circle scaled by w,h): CLOSED, boundary 0. So the open stitch follows the OUTLINE BEING
  NON-CIRCULAR (a radius that varies with the section angle), not roll, not w!=h, not rail curvature, not the cap
  (cap flat and round both fail). That points at the kernel's handling of a callable shape whose radius varies per
  station: the ring is stitched as if consecutive stations had matching angular parameter, which a bump breaks.
- Self-intersection fails even in the closed case C, with a plain scaled circle on this rail: 1,693 pairs. That is the
  test case being infeasible rather than a mesher bug - sections up to 0.10 m wide on a rail whose radius of curvature
  is near 0.1 m must pass through themselves on the inside of the bend. The freeform test needs a rail whose curvature
  radius stays above the section half-width, or narrower sections. Recorded so nobody chases a mesher ghost.

## 15:0x - CORRECTION: the freeform case was NOT infeasible. The crossings are a stitching fault.
- The 14:5x entry said the freeform test was infeasible because the section was too wide for the bend. The
  arithmetic does not support that and the claim is WITHDRAWN. Measured on the rail as built:
    smallest radius of curvature 0.1459 m; largest section half-extent 0.0499 m; ratio 2.92
  A sweep of that section round that bend does not have to pass through itself at any resolution.
- Where the crossings actually are (build C, closed, 1,693 pairs, scripts/probe_freeform_crossings.py):
    ring gap between the two triangles: 5th/50th/95th percentile 0.3/1.0/1.3 ring spacings
    ALL 1,693 pairs are on the same ring or on adjacent rings; 193 of them are within one ring
    u distribution: 57/8/26/10/45 in the first half, 312/366/335/260/274 in the second
    local curvature radius at the crossings: median 0.65 m (5th 0.24, 95th 5.1) - nowhere near the bound
    section frame rotation: max 2.21 rad/m, that is 126.9 deg/m and 0.76 deg per 6 mm ring
  So the crossings are not a fold of the shape and not twist from roll. They are inside the stitch: faces
  within one ring band passing through each other. That is the same fault family as the open mesh with a
  bump, which is a correspondence fault: consecutive rings are joined by angular parameter, and once the
  radius varies with the parameter the joined points are not corresponding points. Arc-length fraction of
  the outline is the fix, and it is a kernel rule (core41), not something this module can patch.
- The curvature precondition stays in the builder anyway (form1.Mass.check_feasible, raises when the
  smallest curvature radius is below the section half-extent), because an infeasible sweep should be
  refused at construction rather than reported as a self-intersection afterwards. It is necessary, not
  sufficient, and it does not catch this case. Recorded so nobody reads a PASS from it as a promise.

## 15:1x - freeform re-authored to a stated margin; the reach is not w or h
- The kernel agent's 0.2238 m reach is right and my first check_feasible was wrong: it compared the curvature radius with
  the section's w and h, which the keel and the ridge push past by a factor of about two, so it passed a mass that was
  infeasible. check_feasible now measures the OUTLINE'S REACH - the farthest surface point from the spine - on a coarse
  build of the mass, not from a formula (a formula disagreed with the built geometry by 10 per cent, which is exactly the
  kind of silent value this project keeps finding), and raises when the smallest curvature radius is below it.
- Measured: reach 0.204 m at h = 0.012 (kernel 0.224 m at its own size), rail curvature radius 0.146 m as authored, ratio
  0.72. Infeasible, and it was infeasible when it was authored.
- Re-authored the way the parent asked, option 1: keep the keel and the ridge, open the bend. The rail's lateral offsets
  are scaled by 0.45, giving a smallest curvature radius of 0.375 m against a reach of 0.204 m, ratio 1.84, above the
  stated 1.5 margin. The margin is now declared in the script before the mass is built, and the script opens the bend
  automatically until the requirement holds, so the authoring step cannot quietly produce an infeasible sweep again.
- STILL NOT JUDGED: at f = 0.45 the mesh is closed? No - 306 boundary edges, and self-intersection FAILs with 1,514
  crossing pairs. The crossings are stitch-local, as localised earlier, so the freeform cannot be judged until the kernel
  joins rings by arc-length fraction. The verdict line refuses crease and fold-back numbers, which is correct.
- Local-edit locality, measured but not yet a judgement: one key's keel deepened 50 per cent moves 5.7 mm at most and
  moves 0.0 per cent of the surface more than 0.5 per cent of the diagonal. That number is not quotable until the mesh is
  valid, and it is recorded here only so the next run can compare.

- NOTE ON A DUPLICATE: another agent committed the same reach fix to form1.py at about the same time (check_feasible
  comparing the curvature radius with the outline's reach). This branch's version is the one kept, because it measures
  the reach on a coarse build of the mass rather than from a formula and the freeform script opens the bend until the
  margin holds. The other version refused the freeform at ratio 0.65 with the same conclusion; nothing was lost but the
  duplicate, and both of us were right that w and h were the wrong comparison.

### twr pass 12 - the plan is a rounded square, and the twist has corners to move

**The section, changed and nothing else.** The plan was a lobed circle, which is why the elevation had no straight line in it: a round plan gives the twist nothing to move and the eye nothing to read, so the form read as a turned object. The section is now a superellipse - `SECTION_N = 8.22`, solved numerically rather than guessed, against the target corner radius - with `LOBE = 0` and the lobe parameters kept in the file so a lobed plan is still one number away. Everything else is unchanged: same height, floors, terraces, setback, taper, twist, plates, bands.

Measured at mid height, from the built loop: corner radius 2.19 m = 0.178 of the half width (target 0.18), width across the flats 24.60 m, width across the corners 31.94 m. At the base the same ratios give 29.00 m across the flats and 37.66 m across the corners.

The exponent was found by bisection on the curvature radius of a sampled superellipse: n=4.6 gives 0.338 of the half width, n=6.0 gives 0.252, n=8.22 gives 0.180, n=12 gives 0.121. The first attempt at 4.6 was reported as 0.333 by the build and corrected in the same pass, which is the reason the number is printed at all.

**Twist, reported as asked.** TWIST_PER_FLOOR = 4.5 degrees, so 36 degrees per drum (eight floors) and 144 degrees from base to top. That is well above the 20 degree threshold where corners barely move between terraces, so no change was needed and none was made.

**The renderer rule.** `shade1`'s pixel-rule splat commit (b461499) is an ancestor of HEAD, so the rule is in the build being rendered. No metre-spacing warning is printed for this scene, and the floor bands still read as fuzzy dashes, so the rule is not engaging on this scene's path and the fuzz is NOT yet attributable to the band. The judgement stays open; it needs either the warning to appear or the spacing to be measured per render.

**Build times.** core41.sweep_field became about 20x more expensive with the outline-sampling change; the tower's own build is unchanged at about 45 s per render including the render, so nothing here is attributed to it.

### twr pass 13 - the first opening, and the renderer path that never had the fix

**The opening, cut with bool1.** One opening, 3.00 x 1.20 m, in the shaft wall 3 m above the z=30 terrace, cut with a
prism whose outer face stands 0.25 m proud and whose inner face is 0.60 m inside the wall. The prism is placed on the
surface normal at the opening's centre, and the centre is chosen as the middle of the flattest run of wall facing the
camera - an opening that straddles a corner gets a shallow reveal at its edges, and that is a placement fault, not a
cutter fault. Measured flat-run deviation over +-1.6 m: 0.00 degrees, so the face is flat to the tolerance of the sample.

Result: subtract 2.7 s, 240 196 triangles, closed True, manifold True, boundary edges 0, non-manifold edges 0. Volume
81 560.16 to 81 557.98 m3, a drop of 2.180, and the cutter-body intersection measured independently is also 2.180 - the
boolean removes exactly the material the cutter overlaps.

Reveal depth at four points, marched along the local wall normal into the result until the first solid: top 0.60 m,
bottom 0.60 m, left 0.00 m, right 0.00 m. The two zeros are not shallow reveals: those points sit on the opening's side
wall, so the march meets solid at zero. On a flat face the reveal is 0.60 m at top and bottom and the jambs are the
cutter's own vertical side walls, which is what a prism produces. Proudness at the same four points: 0.25 m at all four.

Rim dihedral over the whole result: 360 294 edges, 3 547 between 15 and 175 degrees, median 76.1, 10th percentile 63.7,
90th 110.7. That is the whole mesh, not the rim: the per-rim subset needs the dihedral midpoints filtered against the
opening's own bounding box, which is the next measurement, not this one.

An earlier run placed the same opening where the normal simply faced the camera and got reveal depths of 0.23, 0.38,
0.61 and 0.60 m - a 62 per cent variation - because that point sat near a corner of the rounded square. Same cutter, same
size, different placement. That is the difference between measuring and assuming.

**The renderer finding.** My clay renders go through core16.soft_render, which has no face path and no pixel rule: every
part is a point cloud carrying the scene's SPACING, which was 0.45 m for every group. shade1's pixel rule (commit
b461499) applies only to parts passed with `faces`, and scripts/mesh_scene.py never imports shade1 - there is no
reference to it in the file. So the pixel rule had never applied to a render of mine, which is why no warning printed.
Three spacings on the same view settled the band question: at 0.45 m a 0.32 x 0.24 m band is smaller than one splat and
can only be drawn as a lump; at 0.1125 m it reads as a thin line and the drum speckles at SS=1; at 0.10 m with SS=2 the
bands are continuous thin lines at all 31 levels and the fuzz is gone. The band was never wrong.

Recipe from here: 0.10 m spacing with SS=2 for the record set, 0.45 m only for look-sees and labelled as such.

**Facade decisions, recorded as decisions.**
- The openings follow the face, so the array spirals 36 degrees per drum and 144 degrees over the height, and the spiral
  is the motif. Fixed compass directions would slide an opening 144 degrees across the wall, which reads as a mistake.
- Four calls, one per drum, because the azimuth is continuous and the radius is not: each terrace steps the surface in by
  2.20 m and a single call cannot place a row across a 2.20 m cliff. Each call carries its own drum radius, its own 5 per
  cent taper and its own column count.
- The far side is a second call with the side turned 180 degrees, never a mirror: on a body that turns 144 degrees a
  mirror maps azimuth a to 180-a and lands up to 61.6 degrees away from the true far side.
- STEP MODE, not count mode. The 3.00 m module is the design intent, so the spacing is kept exact and the end margin is
  reported. Count mode would shorten every step by the rounding, which is 1.53 per cent on a 10.34 m row.

### twr pass 14 - the opening in the scene, and a filename that shadows a core module

**The opening, wired into the scene.** `CUT=1` cuts one opening out of the envelope with bool1 and rebuilds MESHES, so the
picture and the numbers come from the same build. Numbers at build time: 2.40 x 1.20 m opening at z=33 m, module 3.00 m,
pier 0.60 m, flat-run deviation 0.00 degrees, 240 174 triangles, closed True, manifold True, boundary edges 0,
non-manifold 0, volume 81 560.16 to 81 558.42, a drop of 1.740 against a cutter volume of 2.40 x 1.20 x 0.60 = 1.728
(the 0.7 per cent over is the curved wall the cutter passes through).

**Pier, decided.** The module is the design intent and the opening is narrower than it: OPEN_W = PANEL_W - PIER with
PIER = 0.60 m. A row of openings at a 3.00 m module therefore leaves a 0.60 m pier instead of butting openings against
each other.

**The reveal instrument is still wrong at the jambs.** Top and bottom read 0.61 m, which is right. Left and right jamb
read 0.00 m even after the points were inset 0.15 m from the rim and the march was started 0.05 m outside the wall, so
the first sample is being classified inside the solid at a point that is in the void. That is an instrument fault, not a
geometry fault, and it is not yet isolated: the fix is to test `B.inside` against the cutter's own volume at those points
rather than against the result, or to march from the void side with a finer step. Do not read the 0.00 as a shallow
reveal.

**The opening reads weakly in clay.** In the front view at 0.10 m spacing the recess is a faint rectangle on the second
drum: a 0.60 m blind recess in a flat wall under a soft key light casts almost no shadow. It is there and it is cut, but
a picture of record will need either the light at a lower angle or a deeper reveal.

**A scene filename shadows a core module.** `scenes/bool1.py` - another agent's boolean proof sheet - is on the same
sys.path entry list as `core/`, and my scene put `HERE` (scenes) first, so `import bool1` loaded their SCENE instead of
the boolean library and failed with "partially initialized module". Fixed in my scene by putting `core` before `HERE`.
Any scene that imports a core module whose name matches a scene file has the same trap, and the failure looks like a
circular import rather than a name collision.

### twr pass 15 - the reveal measured properly, and where the memory actually goes

**The jamb measurement was the cutter's frame, not the wall's curvature.** All four reveal points now read 0.60 m, spread
0 per cent, after one change: `bool1.prism(..., up=_tan)`. Without `up`, prism picks its own in-plane frame from the
extrusion axis, so the opening was rotated in-plane relative to the wall tangent and the two jamb probe points fell on
solid wall - which is why they marched to solid at t=0 and reported 0.00. Main's hypothesis was that the cutter's side
planes go tangent to a curved wall at some azimuth; that is not the cause here. The left and right cutter planes are the
JAMBS, not the reveals: the reveal is measured along the wall normal to the cutter's inner face, and that distance is
0.60 m at every azimuth. The lesson is smaller and more useful: a prism's in-plane frame must be stated, or the opening
is rotated by however the axis happened to be oriented.

**Where the memory goes, measured at each stage (peak RSS):**
- envelope swept: 140 MB
- floor bands and plates: 140 MB
- MESHES merged: 140 MB
- after the opening boolean: 1394 MB
- MESHES rebuilt after the cut: 1394 MB

So the scene build costs 140 MB and the boolean costs 1.25 GB. That is the OOM the point renderer is hitting at about 20
seconds: it is not the scene, not the face array, not the merged duplicates - it is `bool1.subtract` on a 240 000-triangle
solid. The scene is fine; the subtraction is what needs a box.

**The exported mesh.** `CUT=1 EXPORT=1` writes `exports/twr1_mesh.npz`: 3.51 MB compressed, groups stone/slab/frame,
470 986 triangles, with the opening already cut. Arrays are `<group>_V` (float32) and `<group>_F` (int32). That file is
committed so another agent can render the tower without building it, and so the morning catalogue never has to run the
boolean.

**Section through the opening: attempted, not finished.** The horizontal cut at z=33 (`SCUT=1`) did not complete inside
the render timeout - `bool1.cut_plane` on the same 240 000-triangle solid costs a second boolean's worth of memory and
time. It is queued behind the export: the section should be cut from the exported mesh in a separate step, not inside the
scene build.

### twr pass 16 - the export carries per-piece meshes, and the section is a clip

**The export now carries both.** `exports/twr1_mesh.npz` (7.04 MB) holds the merged groups for rendering (stone_V/F,
slab_V/F, frame_V/F) and every piece separately as `<group><i>_V/_F`. The per-piece arrays matter because a merged group
is not one closed solid: `bool1.check` refuses the merged stone with 400 open boundary edges, and it is right to - the
roof deck is a fan disc, which is a sheet, not a solid. The envelope alone is `stone0_V/stone0_F` and it is closed.

**The section, cut as a clip rather than a boolean.** At z=33 the envelope clipped below the plane keeps 62 798 of its
240 186 triangles in 4.4 s and no memory worth reporting, against `bool1.cut_plane` on the same solid which did not
finish inside a 115 s timeout. The picture shows the rounded square in plan with the drum above it rotated 36 degrees,
which is the twist reading in section. It does NOT yet show the recess: the clip leaves an open shell, so the section has
no filled cap and the 0.60 m reveal is a small notch against a dark inner face. A section drawing needs the plane
intersection as a closed 2D polygon with the reveal dimensioned, which is the next step and is a drawing job, not a
boolean job.

**Rules added to the toolbox list:**
- A prism needs its in-plane frame stated (`up=`), or the opening is rotated against whatever tangent you placed it with.
- Never cut a boolean inside a scene build: cut once, export, render from the file. The scene builds in 140 MB; the
  subtraction peaks at 1.4 GB on a 240 000-triangle solid.

### twr pass 17 - the section shows the reveal, and a height is not a rail parameter

**A height is not a rail parameter.** `_loop(OPEN_Z / H)` put the opening 2.3 m higher than its own label said, because
the rail's z is not linear in u: its control points are at u = 0, 0.35, 0.70, 1.00, so u = 0.275 is at about 35.3 m, not
33.0 m. The opening is now placed with `u_at_z(z)`, a bisection on the section's own mean height, and the build prints
the height it actually reached - 33.75 m for a point on a ring whose mean is 33.00 m, because the ring is tilted by the
rail's drift. A label that is not checked against the geometry is a guess.

**The section drawing.** Plane intersection at the opening's own height: 818 segments, chained by union-find on endpoints
rounded to 1 mm. ONE loop, and the recess reads as a notch in it at the lower left. That is the correct answer for a blind
recess: a second loop appears only for an opening that goes through the wall. So the loop count is one, and any section
with two loops would mean the cutter had breached the far side.

The drawing is `renders_adv1/twr_p43_section.png`: black outline on white, scale 26 px/m, 36.50 m across, the recess notch
visible. It is a better picture of record for this feature than any render, because it does not depend on lighting.

**Still to do on the section:** the 0.60 m depth annotated as a dimension line. The notch is visible but nothing on the
sheet states its depth yet.

### twr pass 18 - the roof is a slab, the height audit, and the edge-length distribution

**The roof deck is now a solid slab.** A fan disc is a sheet: 400 open boundary edges, not a solid, and it made the whole
stone group non-manifold for volume and boolean work. The deck is now top fan, soffit fan and a rim wall between them,
ROOF_T = 0.30 m thick, with the winding set from the signed volume. After the change, on the merged groups:

    stone  closed True  manifold True  boundary 0  non-manifold 0  254 584 tris
    slab   closed True  manifold True  boundary 0  non-manifold 0   19 200 tris
    frame  closed True  manifold True  boundary 0  non-manifold 0  198 400 tris

**The height audit, as asked.** u is not linear in z, because the rail is sampled by index through catmull with control
points at u = 0, 0.35, 0.70, 1.00. Every placement made as z/H is therefore at the wrong height:

    terrace nominal 30.0 m -> achieved 31.50 m  (+1.50)
    terrace nominal 60.0 m -> achieved 63.21 m  (+3.21)
    terrace nominal 90.0 m -> achieved 92.92 m  (+2.92)
    terrace nominal 120.0 m -> achieved 120.00 m ( 0.00)

So the terrace levels have been 1.5 to 3.2 m high all along, the floor bands with them, and the section plane at H/2 was
2.9 m off. Withdrawn: every "z = 30/60/90 m" in my earlier reports means 31.5/63.2/92.9 m as built. The opening is the
first placement to go through `u_at_z`. Everything else is next.

**Edge lengths in stone0** (720 552 edges, the envelope with the opening):
min 0.000462, p1 0.1075, p5 0.1495, p25 0.2813, median 0.4026, p75 0.453, p95 0.524, p99 1.452, max 21.90 m.
Below 1 mm: 28 edges (0.004 per cent). Below 1 cm: 64. Below 5 cm: 98. Below 0.1 m: 2 708 (0.38 per cent).

The sub-millimetre edges are the boolean's T-junction repair at the opening's rim - 28 of them, created by the subtract,
not by the envelope. The envelope's own p1 is 0.1075 m. The 21.9 m maximum is a coarse fan edge on the roof deck. So the
47 000:1 ratio is 28 rim edges against one roof fan, not a sliver-ridden surface.

**Boolean memory on current main.** Peak RSS 1 446 MB, build plus cut 68.7 s, subtract itself about 2-3 s. That is
unchanged from before the per-size-class broad phase, so either the fix is not on main yet or it does not help this case.
The mesh is 89 per cent of edges under 0.5 m and 0.4 per cent under 0.1 m, which is the mixed-size trigger the boolean
agent described.

## pass 20: memory, and three instruments that failed toward a clean-looking answer

**Boolean memory after the 250k-batch fix.** Ran in a worktree pinned at origin/main b43b081, whose history contains
b3d80c0 (bool1.inside: 250k-pair batches). Per-stage peak RSS, measured with resource.ru_maxrss in-process:
envelope 147 MB, floor bands 147 MB, merged meshes 147 MB, after subtract **614 MB**. So 1 446 -> 614 MB, a drop of
832 MB (58 per cent), and the build floor is 147 MB. Correctness unchanged: closed, manifold, 0 boundary edges,
0 non-manifold, 240 196 tris, volume drop 2.169 against cutter-body intersection 2.169. Subtract went 2-3 s -> 8.0-8.5 s
with the chunking; that is a real cost and not a regression to be alarmed about. The remaining 467 MB above the build
floor is a candidate for the `big` branch (triangles spanning more than 3x3 cells), which my 21.9 m roof fan edge hits.

**The probe class: an instrument that fails toward a clean answer.** Two separate faults in the measuring script, both
producing plausible numbers, neither in the model:
1. The reveal march started at a point that sat up to 2 cm *inside* the wall and took the first inside sample, so it
   returned 0.000 m whatever was behind it. A march must start from a point proven outside and record the surface offset.
2. The cutter was built with `up=(0,0,1)`, which in bool1.prism is the polygon's **x axis**, not a vertical hint, so the
   probe's cutter was 1.20 m wide by 3.00 m tall while the scene's (line 415, `up=_tan`) was 3.00 by 1.20. The probe was
   measuring a slot that does not exist. The scene was always correct.
The general lesson: a broken instrument that returns a plausible constant hides a real defect behind it, and is worse
than one that returns nonsense. Both tables now print the instrument's own configuration - the cutter's world extents and
poly_x_axis - in the same output as the measurement.

**Reveal, with the instrument stated.** Cutter poly_x_axis = tan = (0.875, -0.483, 0), world extents x 3.037 y 2.194
z 1.200 (x and y mix width and depth; z 1.200 is the height). March step 0.0025 m:
left 0.603, right 0.603, top 0.600, bottom 0.603; surface offset 0.000 at all four. Spread 0.0025 m = **0.007 of a cell**
(median edge 0.375 m, p10 0.173, p90 0.513). The earlier 0.605/0.605/0.600/0.605 was the 5 mm march quantum, not geometry.

**The reveal is 1.6 cells and precond1 refuses it.** `precond1.feature_cells('opening reveal depth', 0.60, 0.375, 0.375)`
raises: feature 600 mm, cell 375 mm, 1.60 cells (need >= 2). Its own words: thin the cell to <= 300 mm or thicken the
feature to >= 750 mm. So the 600 mm dimension is not representable on a 375 mm mesh, and that belongs on the section
drawing beside the dimension, not only here.

**Floor bands: no groove.** The floor line is an additive bead, radial width 0.32 m, height 0.24 m, section corners cut
by RIM_THIN 0.02 m, at every floor line (pitch 3.75 m, 31 bands). Nothing is cut out of the drum. Band facet step test
(one normal per ring, outer-face row, consecutive step): median 0.032 deg, p90 3.60, p99 6.43, max 6.45, 88 of 400 rings
over 1 deg - smooth on the flats, faceted at the four corners, which is corner sampling (0.235 m of section spacing over
a 2.09 m radius) and not a normal problem.

**Corner sampling, in but not yet validated.** `rail1.section_points`/`sweep` now take an optional `t`; the scene passes
a four-fold clustered parameter, theta = 2*pi*s - 0.22*sin(4*(2*pi*s - pi/4)). Step min 0.0019, max 0.0295 rad against
0.0157 uniform, corner/flat density ratio 15.6. A factor of 8 clusters at the flats as well and made the facet step worse
(12.2 deg against 6.5), so the plan's four-fold symmetry decides the factor. The step test on the re-exported band does
NOT yet confirm an improvement, and the reason is my reconstruction of the loop points from the export: the per-ring
centroid of the exported band gives radii 4.40 to 12.40 m at a height where the plan radius is about 8.1 m, so the ring
indexing into the exported piece is wrong. Measure the step inside the scene, where the loop is in hand, before any
conclusion about corner sampling is drawn.

**Non-finite scan** of exports/twr1_mesh.npz: 82 arrays, no non-finite values. Every prism call site in this scene passes
poly_x_axis = tan = z x n, perpendicular to the extrusion axis by construction, so the projection cannot collapse. The
boolean's NaN guard is insurance here, not a fix; this scene was never exposed.

**Corner sampling, second attempt: equal turning angle, and it failed.** The metric a renderer shows is the normal step
between neighbouring faces, and that step IS the turning angle between neighbouring points, so the right parameter is
one that equalises turning angle. Implemented as `_equal_turn`: dense theta, cumulative turning, resample at equal
increments. It produced a degenerate parameter - reported total turning 12.6 deg where a closed convex loop must show
360 deg - and loops with segments from 0.0001 to 18.9 m. So the sampler itself is wrong and TURN_EQUAL is off; the scene
ships uniform theta, which measures median 0.032, p90 3.60, max 6.50 deg. Next attempt must print the dense loop's
total turning and its closure error before using it, because a total turning of 12.6 deg is a self-check that would have
stopped this in one line.

**Why corner clustering made it worse, which is the useful part.** Clustering at the four corners fixed the corner apex
and moved the maximum from 6.5 to 12.0 deg, because the coarser flat left a single segment spanning the whole
flat-to-corner transition - the worst turning is at the transition, not at the apex. A factor of 8 clusters at the flat
middles as well. Both attempts are recorded so the next one does not repeat them: the target is a uniform step, not a
dense corner.

**Equal-turn sampler: the bug was radians, and the target is still not met across heights.** First version wrapped
radian angle differences with a mod-360 rule, which reported 12.56 deg of total turning on a closed loop; converting to
degrees first gave exactly 360.00. The four invariants now print before anything uses the result (total turning, closure
gap against a few dense spacings - not zero, since the gap between the last sample and the first IS one spacing - max
segment against the loop's diameter, min segment against tolerance), and any failure raises.

With the measure = max(share of perimeter, share of turning) per dense segment, at u = 0.5 the resampled loop is nearly
uniform: 400 samples, segments 0.057 to 0.379 m, facet step median 1.476, p90 1.489, max 1.50 deg. That is the target
met - on that loop.

It does NOT transfer. The same parameter applied at z = 116.25 gives facet step median 0.008, p90 3.06, max 10.89 deg;
at z = 3.75, median 0.010, p90 3.18, max 10.73. Uniform theta gives 6.50 at both. So the parameter that equalises the
step at mid height makes it worse at the top and the bottom, which means the plan's shape is not self-similar across
height in the way the sampler assumes - a sampler built at one u cannot be reused at another. TURN_EQUAL is therefore
False and the scene ships uniform theta.

Next attempt must build the parameter per u (the cost is one 8 000-point evaluation per section, which the sweep cannot
afford at 300 rings unless it is built once per drum) and must verify on the SAME loop it was built from, not on a
reference loop.

**Equal-turn parameter per ring: the target is met, and it needed M_SECTION 600.** The plan is not self-similar across
height, so the parameter is now built from each ring's own dense polyline (`_turn_param`, vectorised through
`_sec_vec`), and `rail1.sweep` accepts a callable `t(u)` for that. Measured facet step, one normal per ring, outer-face
row, in-scene:

  M_SECTION 400, uniform theta:      median 0.032, p90 3.60, p99 6.43, max 6.50 deg
  M_SECTION 400, equal turn per ring: median 1.469, p90 1.495, p99 1.503, max 1.505 deg
  M_SECTION 600, equal turn per ring: median 0.978, p90 0.996, p99 1.000, max 1.001 deg
and identical at z = 3.75 and z = 116.25 to three decimals, which is the point: the step no longer depends on height.

The residual 1.5 deg at 400 is the arc-length cap's cost, not a sampler error: the measure is max(share of perimeter,
share of turning), so the length term adds weight where turning is zero and the turning budget per sample rises above
360/m = 0.9 deg. At 600 samples the cap costs 0.1 deg and the measured step is 0.98.

Cost at 600: envelope 180 002 verts / 360 000 faces, peak RSS 163 MB at build, export 10.52 MB, 708 000 tris. The export
carries the same groups (stone/slab/frame) and the same per-piece arrays.

**The rings are sloped, and the scene was printing a mean as if it were a height.** Measured on the loop the opening's
placement uses: at u = 0.26254 (asked z 33.0) the ring spans z 31.366 to 34.156, mean 32.761 - a spread of 2.790 m. At
the other levels the spread is 3.426 m (z 30), 4.436 m (z 60), 2.512 m (z 90), 2.886 m (z 120). A mean over a sloped
ring is not a height, and the scene's "[open] ... at z = 32.23 m" line was printing the mean.

The cutter is built at the loop point P0, whose z is 33.747 m, so the opening is 0.75 m HIGH of the asked 33.0, not
0.77 m low. The placement picks the loop point with the flattest wall facing the camera, and on a sloped ring that point
is not at the asked height. Fix: among the flat run, pick the point whose own z is nearest OPEN_Z, and print its z and
the ring's spread beside it. A sheet must carry P0's z and the spread, never the mean.

**A sheet was cut from an uncut mesh.** exports/twr1_mesh.npz is written by builds without CUT=1, so it carries no
opening; the first section sheet was cut from it and its recess detectors were fitting the plan's own flats (a 0.5 m
"inward deviation" at heights where no opening exists). The fix in use: scenes/sec_sheet_twr1.py imports the scene with
CUT=1 and sections the mesh in-process, so no file sits between the build and the sheet. Every sheet must state which
build produced its input.

**Detectors that measure the plan instead of the opening.** Three failed in a row on this cut: a global median-radius
comparison (3.47 m of "depth"), a PCA line fitted across the curved wall (0.05 m, and a 3239 mm "width" where the
opening is 2437 mm - a straight line across a curve flags sqrt(8*R*thr) either side, 1.9 m at R = 15 m), and a 1 m
arc-length median residual (0.328 m). The mouth width is settled at 2437 mm against 2400 declared; the depth on the
sheet (416 mm) is still a detector fault against the scene's four marching probes at 0.61/0.60/0.60/0.61. A depth is a
distance along the wall's own normal from the mouth to the back face, not a distance from a chord.

**The rings are sloped because the sweep frame is, and the design is level.** The scene asks for terraces at z = 30/60/90/120
with plates and floor bands at every floor line; nothing in it asks for a sloped floor. But `rail1.sweep` builds each ring
in the rail's own frame, and that frame's binormal is not horizontal:
  rail   0: N.z +0.0925, B.z +0.0000, section plane tilted 0.00 deg
  rail  75: N.z +0.0807, B.z +0.0095, tilt 0.54 deg
  rail 150: N.z -0.0332, B.z +0.1243, tilt 7.14 deg
  rail 225: N.z -0.1055, B.z -0.0202, tilt 1.16 deg
  rail 299: N.z -0.1138, B.z -0.0329, tilt 1.89 deg
A 7.14 deg tilt over a 34 m ring gives 2.8 m of z spread, which is the 2.790 m measured on the opening's ring. So every
terrace, plate and band carries a 2.5 to 4.4 m tilt that the design does not ask for. The rail's own wall slope is
-1.54 deg, so the tilt is the frame's, not the taper's.
Fix: sweep in a horizontal frame (B = +z, N = horizontal radial), keeping the rail point and the twist. Plan dimensions
move by the taper angle (1.54 deg) and must be reported before and after.

**"Section at z" is a chord on a sloped ring.** A constant-z cut through a wall sloped by theta is 1/cos(theta) longer than
the wall's true width - 0.55 per cent at 6 deg. Of the 1.5 per cent excess on the 2437 mm mouth against 2400 declared, at
most 0.6 is the slope; the rest is unexplained and the width stays open. Every sheet now carries the ring's z spread
beside the z it claims.

## pass 24: the floors were tilted, and the fix is one frame

**Measure the shape before the frame.** Plane fitted by SVD to four rings of the pre-fix mesh (600 points each): residual
median / p90 / max all 0.000 m, fitted normal tilted 3.36 / 7.39 / 4.49 / 7.70 deg, z spread 1.821 / 4.030 / 2.358 /
2.331 m. PLANAR AND TILTED, not warped - so the frame change is necessary and sufficient and the section needs no rebuild.
This is the first move for any "the floors are wrong" report: a warped surface and a tilted plane look identical in a
picture and need different fixes, and one SVD fit per ring separates them in a minute.

**The fix.** The section is swept in a horizontal frame: N = the rail's radial direction projected into the horizontal
plane, B = z x N. NOTE: B is NOT +z. The section point is P + r cos(theta) N + r sin(theta) B, so putting +z in B builds a
VERTICAL circle - first attempt gave a z spread of 37.3 m. After: z spread 0.0000 m at asked 33 / 60 / 90 / 120.

**Quantisation, not error.** surface_point snapped to the nearest rail sample, so the rail's height stepped by 0.40 m and
every placement was limited to +-0.20 m; u_at_z bisected to a step boundary and reported a 0.24 m residual. A RESIDUAL
EQUAL TO HALF THE SAMPLING STEP IS A QUANTISATION. surface_point now interpolates between samples; u_at_z is exact
(asked 33.00 -> 33.000). Any future "it will not go where I asked" starts by asking what the sampling step is.

**After the fix, measured:** opening at z = 33.00 m (asked 33.0), 2.40 x 1.20, closed, manifold, 0 boundary edges,
volume drop 1.730; reveal 0.600 / 0.600 / 0.600 / 0.600 with 0.0 per cent spread (was 0.61 / 0.60 / 0.60 / 0.61); facet
step median 0.983, p90 0.992, max 1.00 deg at 600 equal-turn samples; plan 24.60 m across the flats, 31.96 m across the
corners, corner radius 2.21 m (0.180 of the half width).

**CONSUMER: scenes/tower_openings.py (the layout builder) must adopt both changes before it re-issues the sheet of record:
B = z x N, and surface_point interpolating rather than snapping.**

**STALE EXPORT WARNING.** exports/twr1_mesh.npz is written by builds WITHOUT CUT=1 and therefore carries NO OPENING. No
sheet may be cut from it. The cut mesh is exports/twr1_mesh_cut.npz (180 078 verts, 360 154 faces, 4.03 MB), written by a
CUT=1 build; a sheet states which build produced its input. A stale export named the same as a fresh one is how a wrong
sheet gets made at speed.

**Width closed, depth not measurable on this mesh.** On a constant-z cut of the CUT mesh at z = 33.00 the mouth width is
2.401 m against 2.400 declared - so the earlier 2437 mm was the slope chord (1/cos of the 6 deg tilt) plus a chord-fit
detector, and the 1.5 per cent excess is gone. The depth disagrees between two probes on the same mesh: the scene's four
marches inset 0.15 m from the rim read 0.600 four times, while a march from the mouth centre reads 0.426 m. Leading
candidate is precond1's own finding - 600 mm in 375 mm cells is 1.60 cells and the cut is coarse at the centre, where the
rim probes have more vertices. The test is the ordered refinement to a 300 mm cell at the opening, not another probe.

**Loop chaining is an instrument too.** Keying section-segment endpoints in 3D produced a "loop" of 2 253 points from 1 207
segments - a doubled path - and a mouth width of 0.000 m. Keyed in 2D it is a clean 1 202-point loop. A chaining routine
that does not check its loop length against its segment count will report a width of zero and look like a real answer.

## Pass 27-29: the reference plane was the answer, and the module does not close

**The 426 was my detector, not the mesh.** The recess detector returns the first loop point more than 150 mm inside the
wall, so the two "jamb points" it hands back sit 175 mm inside the wall, and the chord between them is not the wall.
Depth from that chord: 425.5 mm. Depth from the wall plane (a line through the loop points 1.30-3.20 m out, flat to
0.8 mm, circle fit R = 789 m): 600.7 mm. 425.5 + 175.3 = 600.8, so the declared 600 stands. AN INSTRUMENT'S THRESHOLD
CAN BE ITS ANSWER: if a result depends on a number you chose, that number belongs beside the result.

**Direction matters and this one broke the pattern.** Every other instrument fault tonight failed toward a clean-looking
answer. This one failed toward a FAULT - it invented a 175 mm shortfall and cost a run. So the defence is not suspicion of
good news; it is that the answer closes arithmetically against something independent. Only 425.5 + 175.3 = 600.8 caught it.

**refine1 was the falsifier, not the fix.** Prediction written before the run: linear in cell predicts 0.64 m at 0.200
cells; 0.426 again means the trend was coincidence. refine1 refined 1 479 of 361 328 faces (base 0.2956 -> nominal 0.1478,
measured 0.0838 m), closed after, non-manifold 0, volume change exactly 0.00e+00 (the check that it is a refinement and
not a rebuild), and a 9 x 6 depth grid across the whole mouth read 0.426 everywhere - the falsifier fired. The cause was
the reference plane. Volume unchanged plus closure is what makes a refined count quotable.

**Two more independent instruments agree at 601 mm.** Five wall-plane marches (top, bottom, left jamb, right jamb,
centre) all 0.602. Jamb face area 0.721 m2 over the 1.200 m height = 0.601 m mean depth by area, from a face that already
existed. The sill and soffit areas split 1.57 / 1.307 m2 (0.654 / 0.545 m of depth) and their MEAN is 0.5995: a wall that
twists across the mouth is a different depth at sill height than at soffit height, so those two faces cannot be equal.

**The split was predicted and the prediction held.** Predicted difference 0.109 m. Measured with exact ray-triangle
intersections (no inside test, so no tolerance to argue about): the outer surface sits 0.1328 m further out at z = 33.70
than at z = 32.30, over 1.40 m of height = 0.0949 m/m, so over the 1.20 m between sill and soffit 0.1138 m against 0.109
predicted, 4.8 mm apart. The split measures the wall.

**Reveal planes against vertical:** jambs 0.000 deg (group mean normal (+0.8603, -0.5098, -0.0000)), sill and soffit
90.000 deg. Zero inherited from a level floor and an axis-aligned cutter, verified from the group mean and not the
per-face medians, which read 0.000 for a tilted plane with symmetric faces.

**The 3.00 m module does not close on any drum.** Step mode walks the loop's own arc length; arc spacing is exactly
3.000 by construction, chord between centres median 3.000 (min 2.895 on drum 1, 2.691 on drum 4 - the curvature eating
into the module). Perimeters and the seam they leave: drum 1 122.605 m, 40 modules, 2.605 m left (pier at the seam
0.205 m against 0.600 declared); drum 2 106.200 m, 35 modules, 1.200 m left (a NEGATIVE pier of -1.200 m, the last
opening does not fit); drum 3 90.393 m, 30 modules, 0.393 m left (-2.007 m); drum 4 53.501 m, 17 modules, 2.501 m left
(0.101 m). The module is a straight-line convention on a closed curve of arbitrary perimeter: the seam has to be a
DECISION (absorb it in one pier, or vary the module at one place), not a residue nobody looked at.

**Measured drum radii against the declared setback.** Mean radius of the opening centres: 18.441, 15.907, 13.569, 8.062 m,
so the steps are -2.533, -2.338, -5.507 m against SETBACK = 2.20 m per terrace. The top drum steps more than twice the
declared setback. Unexplained; recorded here rather than smoothed over.

**The scale bar's 2.3 per cent was a rounded denominator, not antialiasing.** 4-row window at a threshold counting partial
coverage reads 115.0 px, the same as a strict threshold, so antialiasing was never the cause. The bar is 115.0 px/m; the
sheet printed 1:17 from an exact 1:17.39. Print the unrounded denominator: a rounded scale on a drawing is a wrong scale
that looks tidy.

**Radius profile, and where the declared setback is not what the mesh does.** Mean radius of the outer loop from the CUT
export, every 10 m: 19.811 at z=5, 19.432 at 15, 19.063 at 25, 17.112 at 35, 16.834 at 45, 16.569 at 55, 14.558 at 65,
14.325 at 75, 14.084 at 85, 11.799 at 95, 8.480 at 105, 7.924 at 115, 10.429 at 119.
- within a drum the taper is steady: about 0.38 m per 10 m of height (0.038 m/m)
- the three terrace steps measure -1.95 m (z 25->35), -2.01 m (55->65), -2.28 m (85->95) against SETBACK = 2.20 declared,
  so the setback itself is real
- drum 4 loses a further -3.32 m between z=95 and z=105, which is NOT a terrace height: 11.799 -> 8.480 over 10 m
- at z=119 the radius rises again to 10.429, so the roof region flares outward over the last metres
The extra contraction in drum 4 and the flare at 119 are both unaccounted for by the declared parameters. Recorded as
measured, not smoothed: a taper that changes rate inside a drum is either a roof cone starting early or a bug, and the
next pass should say which.
