# LOG: form authoring and the validator (this agent's own record)

**THIS FILE IS APPEND-ONLY AND OWNED BY ONE AGENT.** Everything here was written by the agent that owns core/form1.py,
core/form2.py and core/formcheck1.py. The shared docs/LOG.md is written by a dozen agents at once and a rebase can drop a
section without a marker, so this agent's measurements live here from now on. Append at the end; do not rewrite history.

One entry below (the one naming form1.Mass sections as a 96-point polygon distance, found on the capital) was written by
another agent in docs/LOG.md and is copied here verbatim so it is not lost; it is not this agent's work.

## formcheck (validator) and a known refusal
`scripts/formcheck.py MESH` is the ruler (docs/FORMCHECK.md). It refuses crease, fold-back and pinch numbers on a mesh that is not a closed
manifold. KNOWN REFUSALS: the legendary flower (petal sheets welded into 55 components with 158 non-manifold edges; the scene is point
splats, a petals-only mesh exists via scripts/formcheck_export_flower.py) and the first tree pass (424 boundary edges). If they stop
scoring, that is why: close or fuse the mesh, do not lower the precondition. First results: renders/formcheck/.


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


## 15:2x - THE FREEFORM PASSES, and the crossing pairs were the detector
- Exact self-intersection test (chair agent's fix) on the re-authored mass, h = 0.006, k = 0.01:
    128 section samples: 25,750 verts, closed, 0 boundary edges, exact 0 pairs, OLD test 1,658 pairs
    256 section samples: 25,760 verts, closed, 0 boundary edges, exact 0 pairs, OLD test 1,664 pairs
  So the old plane-straddle test was counting adjacent triangles that merely touch, and every self-intersection FAIL
  quoted tonight (1,514 here, 1,727 on the earlier mass, 1,401 on the first freeform) is WITHDRAWN with it. The mass at
  ratio 1.65 is not self-intersecting and is not infeasible. My "the crossings are stitch-local" reading was wrong in
  cause and right in conclusion: they were not geometry and not the seam, they were the instrument.
- Freeform verdict line at f = 0.45, h = 6 mm: fold-backs PASS, resolution floor PASS, self-intersection PASS,
  creases scored. 25,752 verts, 51,500 faces, 1 component, closed, 0 boundary, volume 0.0320 m3, median edge 5.85 mm.
- Creases: ONE chain, 5 edges, 27.0 deg peak, at the keel root. So the keel is a real (nearly sharp) feature, not a soft
  swell: the crease criterion is APPLICABLE here and returns a small, located result rather than zero. The earlier "0
  chains" reading came from a refused/older build.
- Section-area bulge at 52 per cent, ratio 33.6 against the higher trough. That is the keel/ridge station against the
  tapered ends, which is the mass as designed, not a fault; it is recorded as expected rather than suppressed.
- Local-edit locality, now quotable: one key's keel 0.12 -> 0.18 m moves the surface 6.1 mm at most and moves 0.0 per cent
  of it more than 0.5 per cent of the diagonal (5.8 mm); 25,752 -> 25,870 verts. A local edit stays local.
- Sheet (formcheck1.contact_sheet, shared): each view is now centred on its own projected bounds at ONE shared scale, so
  the subject fills its panel and a front-versus-side size difference is real; proportions are printed beside front, left
  and top; a footer line carries the local-edit number. Every agent's four-view sheet changes with this.


## FAULT NAMED: form1.Mass sections are a 96-point polygon distance (found on the capital, p00/p01, 4 Dec)
A plain round tube swept through form1.Mass folds at its underside at h 5 mm (thinnest opposite pair 4.35 mm) and the same tube through the kernel's superellipse section (n=2) does not; at h 8 mm both fold (0.78 mm pair). Whether the polygon's own vertices show as a crease depends on the cell size: the sampler class of defect (128 vs 256). A circle should not be a polygon. Not fixed here; capital.volute() uses the superellipse path.

## 15:3x - ENVELOPE CONSTRUCTION (core/form2.py): keys solved, not authored, and the fit is checked on the built field
- An envelope is the same object as a mass: a spine plus keys (FORM_AUTHORING.md). So form2.fit solves the keys instead of
  asking for them: at each of n_keys stations the section is an ellipse (w, h, dx, dy) in the kernel's own frame, chosen to
  contain every point, then the built field is asked whether the points are actually inside. The fit runs in the frames of a
  sampled spine; the field is what gets built; the fit can be right and the mass still wrong, so the check is on the field.
  If points are outside the keys widen and rebuild, and if it still cannot contain them it RAISES rather than returning a
  mass that does not do what it says.
- Tested on the freeform mass's own surface (core/test_form2.py, all pass):
    25,752 of 25,752 surface points inside, min clearance 103.6 mm, worst outside 0.0000 m
    envelope volume 0.0617 m3 against the mass 0.0320 m3, so it is 1.93x the volume of what it encloses
    mesh valid: closed, 0 boundary edges, fold-backs PASS, resolution floor PASS, self-intersection PASS, creases 0 chains
      (correct: an ellipse envelope has no sharp feature, and unlike the keel question this zero is the right answer)
    negative control: a point 5 m away reads 7.90 m outside. The instrument fails when the thing it measures is absent.
    straight case: a straight spine with a wavy point run, contained, closed, min clearance 13.9 mm
- KNOWN LOOSENESS, recorded rather than hidden: the fit takes the max extent per key window and then the smallest ellipse
  round that box, so the clearance is 10x the 10 mm margin asked for, and the max-per-window rule leaves visible ridges at
  the key stations (below the 20 deg crease threshold, so they score zero, but they are there in the clay). The next step is
  a least-squares key fit with the containment as a constraint instead of a max, which should remove both.


## 15:4x - CURVATURE DISCONTINUITY: attempted, and it does NOT pass its own controls. Not on the verdict line.
- Why the row exists: the envelope scored 0 crease chains and showed four plainly visible bands. Crease angle is a C0
  measure; a band between two key windows is a curvature step with continuous tangent, so no dihedral threshold can see it.
- Three formulations were tried on four meshes. The number is a curvature step per edge, |k_e - mean(k neighbours)| divided
  by a local curvature scale, k = dihedral / edge length, with a significance floor (the dihedral itself must move by more
  than 1 deg across the edge) and a chain rule (>= 4 connected hot edges).
    1. neighbours = all edges sharing a face: 34.6 per cent of edges hot on the envelope and 35.6 per cent on the freeform.
       Noise. The across-band and along-band neighbours cancel each other in the mean.
    2. neighbours = parallel edges only (along the band): envelope PASS 4.66 per cent, freeform PASS 4.54 per cent, and a
       deliberate curvature step on a plate read 0.00 per cent. It cannot see the thing it is for.
    3. neighbours = perpendicular edges only (across the band): envelope 5.22 per cent, freeform 5.57 per cent, smooth sphere
       0.74 per cent, deliberate band 0.00 per cent, and NO chains anywhere, so the verdict is PASS everywhere. It does not
       separate the envelope from the freeform either.
- So the row is NOT on the verdict line and is not reported as a check. An instrument that never fires is worse than no
  instrument, and shipping one that fails its own positive control would be the exact fault this file keeps recording.
- What it probably needs: the banding is a step in u, and the kernel already knows u - sweep_field.coords(Q) returns (u, phi)
  for any point. Measuring curvature along the u direction, on a grid of u, turns the question into a one-dimensional step
  detection with a known axis instead of an unstructured edge graph. That is the next attempt, and it should be tested on
  the same four meshes plus a smooth sphere before it goes anywhere near the verdict line.


## 15:5x - curvature bands measured ALONG u (form2.curvature_profile / band_report), and the control reads zero
- The three edge-graph formulations above are KILLED HYPOTHESES and stay here so nobody rebuilds them: every-neighbour
  cancels the step in the mean; parallel-only cannot see a band; perpendicular-only sees the band and the freeform equally
  and produces no chains at all.
- The working version is one-dimensional and uses the axis the kernel already has: sample the surface analytically at a
  fixed phi along u (form2.surface_points), take the curvature of that u-curve, and measure the STEP between neighbouring
  u samples as a multiple of the profile's own curvature. The scale is floored at a tenth of the profile's largest
  curvature, because a straight surface has k ~ 0 and any ratio against it is arithmetic noise (the first run returned
  9.0e15 on a cylinder, which is the instrument telling you it had no scale to divide by).
- Test set and results (24 phi per mass, u step 400, flag at 2.5x):
    straight cylinder, 3 identical keys   PASS, 0 bands, max step 0.00x      <- the control that must read zero
    freeform mass                         FAIL, 1 band at u 0.78, 3.2x across 7 of 24 phi
    envelope, 7 solved keys               FAIL, 3 bands at u 0.17 / 0.66 / 0.83, 3.0x / 3.7x / 4.3x, up to 11 of 24 phi
  So the row fires on the banded envelope, reads zero on a surface that has no bands, and reports the freeform's own mild
  band at one key station rather than pretending it has none. The envelope's bands are both stronger and wider in phi,
  which matches what the eye sees on the sheet.
- Honest limits: the 2.5x flag is calibrated on these three cases and has not been tested against a fourth surface, so the
  row is a REPORT (spike u, spike size, how much of the section sees it) and not yet a verdict-line PASS/FAIL. The band
  sizes are the useful number; the threshold is a convenience. The acceptance for the least-squares envelope fit is that
  this report goes from 3 bands to 0 without the freeform's 1 band changing.

## 15:6x - crossing rule needed a PIERCE test; the smooth envelope fit removes one band and shows why the rest stays
- self_intersections: plane straddling is necessary and not sufficient. Around a CONCAVE junction two triangles straddle each
  other's planes while lying on opposite sides of the surface (the boolean agent measured 18 such pairs on a union of two
  boxes). Added: an edge of one triangle must pierce the INTERIOR of the other (barycentric strictly inside), or the symmetric
  case. Controls, all run:
    single closed box          PASS, 0 pairs
    two boxes interpenetrating FAIL, 6 pairs   <- the positive control that must count
    two boxes face to face     PASS, 0 pairs
    freeform mass              PASS, 0 pairs
    envelope                   PASS, 0 pairs
  Known limit, unchanged and still stated: an edge passing exactly through the other triangle's rim or diagonal is not a pierce
  and is not counted.
- Envelope, least-squares keys with a curvature penalty and containment as a hard floor (form2.fit_smooth):
    first fit (max per key window)  bands 3, worst 4.30x, clearance 103.6 mm, volume 0.0617 m3, ratio 1.93
    smooth fit (lam 1)              bands 2, worst 3.62x, clearance  93.0 mm, volume 0.0600 m3, ratio 1.88
    both contained all 25,752 surface points, both closed, both self-intersection PASS
  The penalty removes one band and softens the worst; the clearance barely moves. That says the looseness is NOT key spacing
  but SECTION SHAPE: the fit picks the smallest ellipse round each station's box, and an ellipse round a box is up to 41 per
  cent bigger than the box. Fitting the section's Fourier modes per key (the vocabulary FORM_AUTHORING.md already defines)
  instead of only w and h is the next step, and it is what should take 93 mm towards the 12 mm target and 1.88 towards 1.3-1.4.
- Freeform's own two rows, untouched by any of the above: curvature band 1 at u 0.778 (3.21x), crease chain 1 at u 1.000
  (5 edges, 27.0 deg, the cap seam).

## 15:7x - mode-fitted envelope: the convention table, a metric bug in my own check, and parity with the ellipse fit
- THE CONVENTION QUESTION IS SETTLED, by measurement rather than by candidate (table at u = 0.5, theta = 0, on +B):
    a0 0.1942, |C|max 0.0365, |S|max 0.0100, w 1.000, h 1.000
    r = a0 + sum(C cos + S sin)      [metres]      = 0.2420
    r = a0 * (1 + sum(...))          [normalized]  = 0.2035
    r = (a0 + sum(...)) * w                        = 0.2420
    r = a0 normalized, size from w                 = 0.1942
    outline point at theta = 0                     = 0.2420
    BUILT FIELD zero crossing along +B             = 0.2410   <- matches the first convention, 1 mm
  So the callable is read exactly as form1 documents: r = a0 + sum in metres, w and h as a further scale. There was no
  scaling bug. The factor-of-four "disagreement" I reported was in MY clearance metric: contains() returned -sd.min(), the
  depth of the MOST INTERIOR point, not the tightest approach. On a mass with a long thin body that reads as a metre of
  slack. Fixed: contains() now returns the smallest |distance| among the inside points.
- One real construction constraint found by the failure: with w = h = 1.0 and the metres carried in a0, the kernel sizes the
  end cap from max(w, h), so the cap becomes a metre across and the mesh does not close. The coefficients are now kept
  NORMALIZED (a0 = 1) with the size in w = h = a0, which is what a mass is supposed to look like.
- mode-fitted vs ellipse-fitted envelope, same points, same margin 12 mm, h = 6 mm:
    ellipse  bands 2, worst 3.62x, tightest 4.3 mm, volume 0.0600 m3 (1.88x the mass), closed, self-intersection PASS
    modes    bands 2, worst 4.28x, tightest 6.6 mm, volume 0.0595 m3 (1.86x), closed, self-intersection PASS
  PARITY, not an improvement. My "the ellipse is 41 per cent too big" diagnosis does not explain the volume ratio, and I am
  withdrawing it as the explanation rather than dressing the result up: the ellipse and the mode fit land in the same place.
  The volume ratio is also a poor measure on this object - the mass tapers to 24 mm ends with almost no volume, while an
  envelope must close its ends with a cap, so the ends dominate the ratio. The clearance distribution is the honest number:
  mode fit median clearance 37 mm, 99th percentile 13 mm, tightest 6.6 mm against a 12 mm margin.
- Both fits still carry 2 bands at the key stations. Whatever produces them survives both section shapes, so it is not the
  section: it is the linear blend of keys along u (the curvature of w, h and the coefficients steps at every key). That is a
  property of the Mass, not of the envelope, and the freeform mass has the same one at u 0.778. It is now a shared question
  for the kernel rather than an envelope bug.

## 15:8x - duplicate-face hash now only NOMINATES; the helix sweep and its roll limit
- Duplicate faces: the hash (tolerance 2 per cent of the MEDIAN edge) was deciding, and on any mesh with a wide range of edge
  sizes distinct slivers land in one cell - the boolean agent measured 14 false duplicates on a clean union. The hash now
  nominates and the pair is confirmed against the two faces' OWN shortest edge (10 per cent of it). Controls:
    single closed box  dup 0  PASS        box duplicated in place  dup 24  FAIL   <- positive control
    two boxes          dup 0  PASS        freeform / envelope / helix  dup 0  PASS
- HELIX RAIL SWEEP (scripts/form1_helix.py): 1.75 turns, radius 0.16 m, pitch 0.10 m, five keys with the keel fading and
  rolling 0 -> 40 deg along the spine. Curvature radius 0.1177 m against an outline reach of 0.0474 m, ratio 2.48.
- A HELIX HAS A SECOND INFEASIBILITY THE CURVATURE TEST CANNOT SEE: consecutive turns are one PITCH apart along the axis, so
  a section taller than the pitch passes through its own neighbour a turn away. First run at pitch 0.055 m against a section
  0.068 m tall: fold-backs FAIL over 500 edges at 147 deg and the resolution floor FAIL, mesh still closed and
  self-intersection PASS - the fold-backs were the only witness. At pitch 0.10 m those went away and the crease list fell
  from 19 chains to 1. The check is now in the script: pitch against the section's axial extent, refused when smaller.
- WHAT REMAINS ON THE HELIX IS ROLL: with roll 0 -> 40 deg along the spine the mass has 6 fold-back edges in 1 chain near
  [0.053, 0.155, -0.014] and the resolution floor FAILs; the same keys with roll set to zero are clean (0 folds, floor PASS).
  So a rolled section on a helical spine is where this construction breaks, and it is the one thing the helix item has not
  settled. Not a validator problem: the fold-backs are real and the mesh is closed.
- RETIRE THE VOLUME RATIO as an envelope target. A mass that tapers to 24 mm ends has almost no volume there, while an
  envelope must close its ends with a cap, so the ends dominate the ratio and 1.3-1.4 is unreachable for a structural
  reason. The clearance distribution is the measure: mode fit median 37 mm, 99th percentile 13 mm, tightest 6.6 mm.

## 15:9x - the helix fold is an INTERACTION: roll alone is clean, taper alone is clean, roll WITH taper folds
- Four builds at h = 0.006 on the same helical spine (1.75 turns, R 0.16, pitch 0.10):
    roll 0,  taper      folds 0, resolution floor PASS
    roll 40, taper      folds 6 in 1 chain (peak 178.4 deg at u 0.111), resolution floor FAIL
    roll 0,  no taper   folds 0, floor PASS
    roll 40, no taper   folds 0, floor PASS      <- the constant-section build is CLEAN with the same roll
  So neither variable alone produces the fault. It is the pair: a section that GROWS while it is ROLLED. That kills the
  "taper is the cause" reading and the "roll is the cause" reading in the same table, which is what a two-variable
  comparison is for.
- Also disproved, with numbers: the feasibility hypothesis. Reach toward the curvature centre is 0.0356 m at every roll from
  0 to 40 degrees (ratio 0.22 of the local curvature radius of 0.1414 m), because the sections are centred (dx = dy = 0) and
  a radial keel asymmetry cannot change its support under rotation. Roll does not move the reach at all.
- What is left to test: whether the growth rate against the roll rate is the binding quantity (both are linear in u, so the
  product is quadratic) or whether the baked-roll outline and the changing w, h are applied in an order that twists. The
  measurement that separates them: hold the roll RATE and change the size RATE, then the reverse, on a spine with no
  curvature (a straight line), which removes the frame from the question entirely.
- formcheck1.rasterise now returns fid, the face id per pixel, so instance-coloured views can be built on the house
  rasteriser instead of a copy (the stair agent needed it and had to fork the function).

## 15:9y - the fold needs a TURNING spine, and it survives a cell change (rule change: a count never travels without a distance)
- The straight-spine control. Same keys, same rolls, spine straight (constant frame, same 0.175 m length):
    roll 0, taper PASS | roll 40, taper PASS | roll 0, no taper PASS | roll 40, no taper PASS   (all four clean)
  So roll + taper on a straight spine is harmless: a turning spine is the third ingredient. On a straight spine a roll is a
  static rotation of the section, not a twist, which is exactly why it cannot fold.
- Thresholds on the helix, one variable at a time:
    full taper, roll 0/10/20 clean, roll 30/40 FAIL (1 chain, peak 178.1 / 178.4) -> roll threshold between 20 and 30 deg
    roll 40, growth 1.00/1.27/1.55/1.83 clean, growth 2.10 FAIL (peak 178.4)   -> the full taper is needed; 1.83x is clean
- NOT a cell artefact. The failing build at three cells:
    h .0060 round cap: 1 chain, peak 178.4, closest opposite-facing approach 1.564 mm = 0.27 cells
    h .0045 round cap: 2 chains, peak 178.5, closest 0.830 mm = 0.19 cells
    h .0060 FLAT cap:  1 chain, peak 178.4 at the same point [0.053, 0.155, -0.014], closest 0.969 mm = 0.16 cells
  The fold survives a finer cell and survives the cap being removed, at the same location, so it is geometry rather than a
  resolution floor or a cap construction fault. What is still unknown is which geometric quantity reverses there; the fold
  sits in the first span where the section nearly doubles (0.016 -> 0.034) and the keel appears.
- RULE CHANGE APPLIED (main, 15:9x): a fold-back or crease count is not a pass on its own. sheet_separation now searches out to
  3x the resolution threshold and excludes faces that share a vertex (one ring apart is the same sheet, not a second one), so
  every build carries a closest approach in metres AND in cells, PASS or FAIL. A PASS under 1.5 cells is now flagged
  UNSUPPORTED; a PASS with no opposite-facing pair inside 3 cells says so in those words.
- Envelope margin shortfall, measured and written into the tests: the requested margin is not the achieved clearance. 0.88x on
  the freeform (0.0088 m against 0.010 m) and 0.90x on the straight case, because contains() measures to the nearest surface
  point and the fit solves for a radial gap. The tests now assert 0.85x and print the ratio; closing the gap in fit() is a job,
  not a test tweak. The committed freeform.npz was also stale against the current script (25 752 verts on disk vs 57 966
  rebuilt), so the containment test had been running against old geometry; the rebuilt data is committed with this entry.

## 15:9z - dP/du says the sweep does NOT run backward; crease scoring goes population; fit() now delivers its margin
- dP/du against the spine tangent, measured on the surface the kernel builds (frames from core41._frames, outline from form1,
  nothing re-derived). Reconstruction control: the sampled surface lands on the built mesh at median 2.7 mm, p99 5.1 mm for
  h = 8 mm, so the parametrisation is the one that was meshed.
    taper roll40 (folds in the mesh): min cos +0.983, cells against the tangent 0.000%
    taper roll20 (clean):            min cos +0.983, 0.000%
    growth 1.83 roll40 (clean):      min cos +0.988, 0.000%
  No station, at any angle round the section, runs backward along the spine - not even in the build whose mesh folds. So the
  fold is NOT a longitudinal reversal of the sweep's parametrisation, and a fix aimed at the frame or at dP/du would be aimed
  at nothing. What is left standing is the sub-cell self-approach the sheet test reports (0.16-0.27 cells at the fold).
  WITHDRAWN: "it is geometry, not a resolution floor". The surface really does come that close, and a feature thinner than the
  cell IS a resolution-floor failure by our own definition. Both statements were in the same paragraph and only one can stand:
  the fold is a resolution-floor failure on geometry that approaches itself at 0.16-0.27 cells, not a parametrisation fault.
  The analytic self-approach probe that would put a cell-free number on that gap is unfinished: two versions ran, the first
  read the grid's own spacing as the answer (3.662 mm, identical on a clean build), the second found no pair at all once the
  exclusion window was widened, which means it was excluding the fold along with the grid. Do not quote a number from it yet.
- ROLL-FRAME CONTROL, answered from the straight-spine table already measured: a straight spine with the same roll ramp (0 to
  40 deg) and the full taper is CLEAN. On a straight spine the roll ramp is exactly a turning roll frame. So the fold needs the
  spine's curvature, not the frame's rotation: geometric, not a frame-transport bug.
- CREASE SCORING IS NOW POPULATION BASED (main, 15:9z): count and fraction of concave edges above 25 deg, always with the cell
  size stated, never a peak. CREASE_DEG is 25 and the flag line reads "N concave edges of M (x%) above 25 deg at median edge
  h, in C chains", with the peak kept only for reference. WITHDRAWN as scoring numbers: the peak angles quoted in 15:6x-15:9x
  (35.2, 25.7, 33.8 deg and the 1-chain cap seam at u 1.000). They stay in this log as history, not as evidence.
- fit() DELIVERS ITS MARGIN NOW. It used to return as soon as no point was outside, and the field's own clearance was reported
  as the clearance; the measured distance to the built surface was 0.88x the requested margin (freeform) and 0.90x (straight).
  fit() now corrects the padding on the MEASURED clearance (contains) until it reaches the margin: 1.01x on both cases, and the
  tests assert 0.99x again instead of the 0.85x that was documenting the shortfall.
- STALE FIXTURE CHECK. scripts/form1_freeform.py now stamps renders/form1/freeform.meta.json with the sha256 of its own source
  and of the V and F arrays; test_fixture_is_current fails loudly when the script has changed since the fixture was written.
  This is the check that would have caught the 25,752-vert fixture the containment test was passing against.

## 15:9w - the helix fold is a CELL artefact: it goes away at a cell that resolves the 14 mm thin end
- Parameter-space self-approach (main's formulation): min |P(u1,v1) - P(u2,v2)| over pairs whose |u1-u2| and |v1-v2| are both
  above a declared separation, P from the kernel's frames and form1's outline. Results at two samplings (400 and 800 stations),
  separations from (2 stations, 2 outline points) to (32, 8):
    helix taper roll40, the build whose MESH folds: no pair within 6 mm at ANY separation
    straight taper roll40, clean control:          2.778 mm between (u 0.984, v 11) and (u 0.988, v 8), i.e. the small end's
                                                   own outline three points apart - local sharpness, not a fault
  So by main's acceptance test this instrument does NOT fire on the folding build, and no number from it is quoted. What it
  does say is the opposite of what I expected: the sweep's own surface has no self-approach at all.
- The control those probes were missing, run afterwards: evaluate the kernel's OWN field at the reconstructed points. It reads
  median 0.032 mm, p95 0.109 mm on the folding build (the built mesh's own vertices read 0.123 mm / 0.296 mm), so the
  reconstruction IS the kernel's surface and the probes were measuring the right object. That control passes; the instrument
  still does not fire.
- The decisive build: same keys, same spine, a cell that resolves the 14 mm thin end.
    h 0.0060 (median edge 5.88 mm): folds FAIL, 1 chain, closest 1.56 mm = 0.27 cells
    h 0.0045:                       folds FAIL, 2 chains, closest 0.83 mm = 0.19 cells
    h 0.0035 (median edge ~3.4 mm): folds PASS, 0 chains, no opposite-facing pair inside 3 cells, 83,780 faces
  The fold disappears when the cell is fine enough. It is a resolution-floor artefact, not a shape fault.
- WITHDRAWN: "the fold survives a finer cell" (15:9y) - it survived ONE step finer (0.006 -> 0.0045) and not two. One step is
  not a convergence test, and I reported it as one. Also WITHDRAWN: the roll+taper interaction read as a property of the
  sweep; at h 0.0035 there is no fold to attribute, so the thresholds (roll 20-30 deg, growth 1.83-2.10) are thresholds at
  which the mesh stops resolving the thin end, not a geometric limit of a rolled tapering sweep. The straight-spine control
  stands as measured, but its meaning is now "the same cell resolves the same sections on a straight spine".
- The kernel's fuse prints its own warning on these builds: section thickness 14.00 mm under a 15.00 mm cell, "this cell cannot
  resolve it, so the surface and any crease or fold count from it are the cell's, not the shape's". It printed the same 15.00 mm
  string at h 0.0035 as at h 0.006, so the message is not tracking h and cannot be used as the precondition check; the empirical
  build is what settled it.
- The lesson that belongs in the toolbox, and it is main's rule arriving from the fourth side: a fold count with no closest
  approach beside it said FAIL at two cells and PASS at a third. The count was never the verdict; the distance in cells was.

## 15:9v - THE CONVERGENCE RULE (main, 15:9v): refine twice and watch the trend
A real self-intersection converges to a NONZERO gap under refinement; a mesher artefact shrinks and then vanishes. One finer
cell is not a convergence test. The three numbers that establish it on the helix build:
    h 0.0060 -> fold FAIL, closest opposite-facing approach 1.56 mm = 0.27 cells
    h 0.0045 -> fold FAIL, closest 0.83 mm = 0.19 cells
    h 0.0035 -> fold PASS, no opposite-facing pair inside 3 cells, 0 self-intersections
The gap shrank with the cell and then the fault disappeared, which is the artefact signature, not the shape signature. This is
the rule from here on: any fold, crease or thinness verdict is quoted only after two refinements, with the closest approach at
each cell.

## 15:9u - helix rail sweep DELIVERED at the cell that resolves it
scripts/form1_helix.py now defaults to h = 0.0035 (cell 8.75 mm) and REFUSES before building when the cell does not resolve
the thinnest section by 2.5x, with both numbers in the message. That refusal is the shared precondition, stated once:
"the thinnest section is 14.0 mm and h = 6.0 mm (cell 15.0 mm) does not resolve it by 2.5x; build at h <= 5.6 mm or thicken
the section". A fixed minimum feature size was rejected as the form of the check: it would refuse a build that is fine at
h 0.0035, so the number belongs to the cell and the section, not to the shape.
Verdict at h 0.0035: fold-backs PASS, resolution floor PASS (no opposite-facing pair inside 3 cells), self-intersection PASS,
creases 0 chains, closed, 41,892 verts, volume 0.00549 m3. Preconditions: curvature radius 0.1177 m against outline reach
0.0474 m (ratio 2.48, required 1.50); pitch 0.100 m against section axial extent 0.068 m. Sections show one pinch at 53% of the
axis (area 0.48 of the lower neighbouring peak) - a real waist in the sweep, reported, not a fault.

## 15:9t - NEXT: offset / thickening, and exactly where it starts
Not started. State of the ground it stands on:
- core/offset1.py already provides the three pieces a wall needs, from another agent's work: redistance() for a TRUE distance
  field (so an offset means what it says), wall_budget(t, wall, core) which checks a two-sided hollow wall BEFORE building, and
  cell_coincidence(value, h) which refuses a declared thickness that coincides with the cell. Read all three before writing a
  scene; do not re-derive a distance field.
- The scene to write: scripts/form1_offset.py. Load renders/form1/freeform.npz, declare a wall thickness and an offset, refuse
  on wall_budget and cell_coincidence with both numbers, build, then judge with formcheck1.analyse exactly as the other three
  scenes do. The first question is not "does it look right" but "at what wall thickness does the shell stop being resolvable",
  and the answer is a table over thickness against the closest opposite-facing approach in cells, two refinements per row
  (15:9v).
- The precondition to state in the scene before the mesh exists: the wall thickness against the cell, and the wall against the
  thinnest section of the mass it is hollowing (the helix's 14 mm section is the case that taught this at h 0.006).

## 15:9s - WITHDRAWN: "the fuse warning does not track h". It does. My copy was stale.
core41.py:939 prints the message with h in it ('... under a %.2f mm cell ...' % (mf*1e3, h*1e3)), so the identical "15.00 mm"
string I saw at h 0.006 and h 0.0035 came from a stale core41.py in my working tree, not from the kernel. Main measured the same
warning tracking correctly on the 1.2 mm vane ("0.60 mm under a 3.50 mm cell" at h 0.0035, "0.60 mm under a 6.00 mm cell" at
h 0.006). The lesson is not about the kernel: an identical number at two different cells is a reason to check WHICH copy of the
code produced it before writing a finding about the code.

## 15:9r - THREE CONVENTIONS, ONE DISTANCE (house form, main 15:9r)
Every number that counts in cells now reads, in this order, on one line:
    h = 6.00 mm, cell = 6.00 mm, median edge = 5.88 mm; closest opposite-facing approach 1.56 mm = 0.26 cells = 0.27 median edges
- h is the mesher's target spacing and IS the kernel's cell (core41.py:939 puts h in the cell slot). cell = h. My earlier
  "cell = 2.5h" was a misread of a stale core41 whose version of that line printed 2.5h; it had no physical meaning.
- formcheck1's closest-approach count has always divided by the MEDIAN EDGE of the built mesh, not by h. That is the unit most
  of tonight's "cells" figures are in. They agreed with h-cells to 2% only because the median edge came out at 0.98h.
- The validator's 1.5 threshold STAYS on the median edge, because what decides whether a mesher can resolve a gap is the local
  edge length. It is now stated as "under 1.5 median edges", with the h-cell count beside it.
WARNING ABOUT STALE COPIES, one line as main asked: a stale core41.py in one agent's tree had its own bug - it printed 2.5h in
the cell slot - and it seeded a wrong unit into a downstream agent's findings before anyone noticed. Two agents, one file, two
versions, no version string. Check which copy printed a number before writing a finding about the code that printed it.

## 16:0x - the unit fix is in the code, not just in the log
- formcheck1 now takes h, builds one units line per report and prints it on every line that counts in cells:
    units_line(h, median_edge)   -> 'h = 3.50 mm, cell = 3.50 mm, median edge = 3.45 mm'
    counts_in_units(sep, h, me)  -> '1.560 mm = 0.26 cells = 0.27 median edges'
  min_separation_cells is renamed min_separation_median_edges, because that is what it always was. The 1.5 threshold is
  stated as "under 1.5 MEDIAN EDGES" everywhere, with the h-cell count beside it.
- The sheet footer is wrapped to the sheet's width. It was a single line and ran off the right edge: the cell range was
  written and then cut off, which is the same defect class as a number with no unit - a fact that looks present and is not.
- The sheet is redrawn once the verdict exists, so the verdict line, the units and the scene's footer are all ON the sheet:
    VERDICT  fold-backs PASS | resolution floor PASS | self-intersection PASS | creases scored
    [h = 3.50 mm, cell = 3.50 mm, median edge = 3.45 mm] ... CELL RANGE: this verdict holds at h = 3.50 mm. The same build
    folds at h = 6.00 mm (1.56 mm = 0.26 cells = 0.27 median edges) and at h = 4.50 mm (0.83 mm).
- The envelope sheet now carries its margin in both conventions: 'margin 10.057 mm = 1.68 cells = 1.68 median edges against a
  requested 10.00 mm (1.01x)'. 1.68 median edges is the number that decides whether it survives the next cell change; it is
  above the 1.5 threshold, so the envelope's margin verdict holds one cell finer and no further.

## 16:1x - offset/thickening, first build: the wall is there and MEASURED short, and the validator cannot see it
scripts/form1_offset.py, built on the envelope (E.fit through form2_envelope.build(), so the rail and keys are not re-authored).
Preconditions, all before the field exists:
    wall_budget: t = 98.8 mm, wall = 10.0 mm from each face -> core 78.8 mm (minimum 8.0 mm); the most a two-sided wall can
                 carry here is 45.4 mm, so 10 mm is comfortably inside the budget
    feature_cells('wall thickness', 10.0 mm, cell 4.0 mm, h 4.0 mm, min 2.0) -> 2.50 cells, passes
    cell_coincidence(10.0 mm, 4.0 mm) -> 2.5 cells, not an exact multiple, no warning
Measured after the build, from 77,944 cavity vertices to the outer surface:
    requested 10.00 mm = 2.50 cells; achieved min 6.53 mm, median 9.72 mm, p95 10.03 mm
  The wall is 35% short at its tightest point: the field's |grad| is not 1 at a cove, so the declared wall is in the field's
  units and the field is not a distance there. That is what offset1.redistance() exists for; the redistance call was killed for
  memory (the envelope's box is 1.08 x 0.35 x 0.49 m and h_surface = H/2 = 2 mm is 23 million cells). The wall is therefore
  built in field units and MEASURED, which is the honest order; the fix is a bounded-band redistance, not a bigger machine.
TWO INSTRUMENT DEFECTS THIS BUILD FOUND, both in formcheck1 and both the same family as everything else tonight:
  1. VOLUME OF A HOLLOW IS WRONG BY 14x. Mesh.volume sums the components: outer 0.06322 m3 + cavity 0.05479 m3 = 0.11801 m3,
     while the material is 0.06322 - 0.05479 = 0.00843 m3 (a 9.5 mm wall over 0.89 m2 of outer surface, which agrees with the
     measured 9.72 mm median). Both components carry POSITIVE volume, i.e. the cavity shell is wound outward, so nothing in the
     validator knows it is a cavity. A volume is exactly what a downstream boolean or a mass estimate would trust.
  2. THE SHEET TEST MISSES THE WALL. sheet_separation reports "no opposite-facing pair inside 3 cells" on a 9.7 mm wall at a
     4.0 mm cell (2.4 cells), because it requires the two sheets to be OPPOSED and the cavity's outward winding makes them face
     the same way. So the resolution floor read PASS on the one feature this scene exists to check. A validator that passes the
     thing it was built to catch is worse than no validator.
  Both are fixable in formcheck1 and neither is a fault of the geometry: nesting-aware volume (a shell inside a shell subtracts)
  and orientation-aware sheet separation (use each component's own outward direction, not the raw face normal). Next run.

## 16:2x - component_roles(): the missing fact, fixed once
- component_roles(V, F, lab, comp_closed) -> depth, role ('solid'/'cavity'), sign. Depth by ray-cast parity from a representative
  vertex of each component through every other closed component: no winding convention, which matters because the Mesh
  constructor orients every closed component outward, so a cavity and a skin are identical by winding.
- Volume is now a signed sum over roles: the hollow reads material volume 0.00844 m3 (was 0.11801), nesting depth [0, 1], roles
  [solid, cavity], and 0.06322 - 0.05479 = 0.00843 as it should. The freeform is unchanged at 0.03199 m3, which is the control.
  rep['topology'] carries components, nesting depth, roles and the note "volume is a signed sum over roles", so the depth can be
  printed on the sheet beside the volume and a reader can see the validator understood the topology.
- sheet_separation now tests MATERIAL BETWEEN THE SHEETS (each point behind the other's outward direction) instead of comparing
  the two normals with each other, which is winding-free.
- THE SHEET TEST STILL MISSES THE WALL, and the fix is not in yet. Diagnostic on the saved hollow mesh: 40,000 samples, 275,570
  pairs inside 12 mm, minimum distance 0.02 mm, and ZERO pairs with both cosines under -0.5; the median pair cosine is -0.01,
  i.e. almost every close pair lies along a sheet rather than across the wall. So either the cross-wall pairs are being lost in
  the sampling (6.7 mm spacing against a 6.5-9.7 mm wall means the nearest cross pair can be far off the normal direction) or the
  normals are not what the criterion assumes. NEXT: print the ca/cb distribution for pairs whose two faces are in DIFFERENT
  components - that is a one-line split on face_comp and it will say which of the two it is. Do not quote a hollow verdict until
  this fires on the 9.7 mm wall it currently passes.

## 16:3x - the wall test fires: the failure was the SAMPLING, not the geometry
- wall_between_components(M, h): for every vertex of each component, its NEAREST vertex on each other component, then the
  material-between test on the SEGMENT, with the material direction at a vertex = -role_sign * N (inward for a solid skin,
  outward for a cavity shell). Linear, and it guarantees a cross-component pair for every vertex, so a wall cannot be missed by
  luck - which is exactly what uniform sampling was doing (275,570 pairs inside 12 mm, median cosine -0.01, no cross-wall pair).
- Result on the hollow envelope, wall declared 10.00 mm at h = 4.00 mm:
    solid <-> cavity: closest 6.538 mm = 1.63 cells (1.64 median edges), median 9.83 mm, 85168/85168 vertices facing (100%)
    cavity <-> solid: closest 6.538 mm = 1.63 cells (1.64 median edges), median 9.81 mm, 77944/77944 vertices facing (100%)
    topology: 2 components, nesting depth [0, 1], roles [solid, cavity], material volume 0.00844 m3
  The wall exists, it is 1.63 cells at its thinnest, and the validator now says so. The offset build is judgeable.
- THE RULE, and it is a rule for every validator in the toolbox, not for this one: a validator that samples two surfaces uniformly
  will keep missing thin features everywhere it is used. Drive the sampling from the geometry - nearest neighbour across
  components - and the wall cannot be missed. Note that the failure was the sampling and not the geometry: the mesh was right the
  whole time and the measurement was wrong, which is the direction that hurts, because it makes a correct design look fine when it
  might not be.
- Still open on this item: the 6.538 mm wall is 35% under the 10.00 mm declared, because the wall is built in the envelope field's
  own units and |grad| is not 1 at a cove. Bounded-band redistance is the fix. Until then the offset scene is honest about the
  achieved wall and does not claim the declared one.

## 16:4x - component_roles(M) is the pinned entry point; two duplicate tests now have two names
- component_roles now accepts EITHER a Mesh (component_roles(M), the entry point the boolean builder's validate() calls and
  pins) or the internal (V, F, lab, comp_closed). The signature stays put; if it has to move, it moves deliberately and this log
  says so. Returns depth, role ('solid'/'cavity') and sign, per component.
- SELF-INTERSECTION now reports TWO measurements under two names, on separate lines:
    n_exact_duplicate_triples / n_exact_duplicate_faces  - the same three vertex INDICES (structural, index hash)
    n_coincident_distinct_vertex_faces                   - same place within tolerance, DISTINCT vertices (geometric)
  The boolean agent had both under "duplicate faces" and they looked like two checks disagreeing when they were answering
  different questions. Controls: a closed box plus one face repeated with the same indices reads 1 exact triple (2 faces) and 0
  coincident-distinct; the freeform reads 0 and 0.
  AND A FINDING FROM THE CONTROL ITSELF: the "coincident with distinct vertices" case, built as three new vertices 1e-9 from the
  old ones, comes back as an EXACT TRIPLE - because Mesh construction welds coincident vertices first, so by the time any check
  runs, distinct-but-coincident vertices have already become one index. That is a real reason a cold check and an in-process
  check can disagree without either being wrong, and it belongs in the same note.
- precond1.declared_vs_measured(name, declared, achieved, tol, h) added: a declared dimension is a claim about the build and a
  claim is only true if something measured it. Refuses when they differ by more than the tolerance, printing both in mm and in
  cells. First worked example, the hollow wall: DECLARED 10.000 mm (2.50 cells) but MEASURED 6.532 mm (1.63 cells), a difference
  of -3.468 mm (0.87 cells) against a 1.000 mm tolerance -> REFUSED, and the refusal is now the first line on the offset sheet.

## 16:05 offset: hollow built from a redistanced envelope field - wall holds at 2.4-2.5 cells

The wall was the open defect from the first offset build: requested 10.00 mm, and the closest
cavity-to-outer-surface distance came out at 6.538 mm = 1.63 cells. Two changes:

1. REDISTANCE THE BASE FIELD, NOT THE HOLLOW. Offsetting the finished hollow cannot recover a wall
   the field never had - the base field's zero set is what places both sheets, so the band is
   rebuilt there: h_surface 4.00 mm over |field| < 20.0 mm, 766496 surface samples, exact to about
   1.00 mm. The hollow is then built off that field, not pushed off itself.
2. The wall metric is nearest-vertex across components, driven by the cavity's own vertices
   (77584 of them), not a uniform sample of both surfaces. Uniform sampling on the two sheets is
   what read PASS on a 9.7 mm wall at a 4.0 mm cell in the first place.

Result, in cells at h = 3.50 mm, cell = 3.50 mm, median edge = 3.45 mm:

  WALL solid<->cavity: closest 9.682 mm = 2.42 cells (2.43 median edges), median 10.09 mm,
    85168/85168 vertices facing (100%)
  WALL cavity<->solid: closest 9.682 mm = 2.42 cells (2.43 median edges), median 10.08 mm,
    77584/77584 vertices facing (100%)
  DECLARED VS MEASURED PASS: declared 10.00 mm, measured min 9.89 mm (1 mm tolerance)

Note the two minima are different measurements and both are reported: 9.89 mm is nearest distance
from cavity vertices to the outer surface (what the refusal is defined on), 9.682 mm is the
bidirectional closest-pair across the wall. The 2.5-cell request lands at 2.42 cells closest,
10.09 mm median - the wall is now the declared wall, not a 1.63-cell pinch.

VERDICT {'fold_backs': 'PASS', 'creases': 'scored', 'resolution_floor': 'PASS',
'self_intersection': 'PASS'} - topology 2 components, nesting depth [0, 1], roles
['solid', 'cavity'], material volume 0.00888 m3 (cavity subtracted, not summed).

Why the first run died on UnboundLocalError: component_roles(V, F, lab, comp_closed) - the
positional form the Mesh constructor calls - left V unbound, so every multi-component Mesh raised
before any check ran. The traceback in the offset log was that path, not the stable
component_roles(M) pin. The toolbox builder fixed it upstream; this build is the first offset run on
the merged tree and both entry points now agree (positional: 2 comps, depth [0 1], volume 0.00888;
stable: roles ['solid', 'cavity']).

Remaining on this scene: the sheet still carries the known footer/label defect; geometry is done.

## 16:05 the occlusion test: the circle in the axial views is the pointed end, not the cavity and not a hole

The offset sheet shows a circle inside the silhouette in LEFT and RIGHT. Two readings - the outer sheet has a
hole, or the renderer draws what is behind the near sheet - and the picture cannot tell them apart. Asked the
surface instead of the picture (scripts/form1_offset_occlusion.py, committed with this entry):

  components 2, roles ['solid', 'cavity'], faces [170332, 155164], comp_closed [True, True]
  comp 0 (solid): 170332 faces, 255498 edges, 0 edges not shared by exactly two faces
  comp 1 (cavity): 155164 faces, 232746 edges, 0 edges not shared by exactly two faces
  ray parity, outer sheet alone: 0/400 directions odd (0 = closed, no holes) - every ray crosses it twice
  ray parity, both components: 0/200 odd
  outer-only topology: 1 component, depth [0], roles ['solid'], volume 0.06321 m3

So: the outer sheet is closed by two independent tests, and the circle is not the cavity - the outer-only
render carries it too. It is the POINTED END of the envelope seen down the long axis: a spindle's tip head-on
is a small bright disc inside a shoulder ring, which is exactly what the LEFT and RIGHT views show, and it is
visible in both renders because it is real geometry.

The rule for the log, because this is the second time an image has been read as a defect: a sheet is not
evidence of occlusion. "Does something show through" is answered by closure and ray parity, never by the
picture. The outer-only render stays in the repo as the control.

Re-run on current main after the rebase (8ebb9a0) - every offset number identical: wall closest 9.682 mm =
2.42 cells, median 10.09/10.08 mm, 100% facing both directions, declared vs measured PASS (9.89 vs 10.00 mm),
VERDICT folds PASS / floor PASS / self-intersection PASS, volume 0.00888 m3. Nothing in core moved under the
offset scene.

## 16:13 floor plates, first pass: the union was an intersection, and the plate top is a half-cell staircase

Four findings, one of them mine and three of them instruments. The scene is scripts/form1_plate.py; the plate is
13.5 mm thick = 3.00 cells at h = 4.50 mm, the floor plane is snapped to a multiple of h, the body is cut one
cell below the plate top so the union has real interior overlap, and the plate is 15 mm wider than the cut
section with a 9 mm corner radius (2.0 cells - it was 8 mm = 1.78 cells and resolution_floor refused it).

1. MIN IS UNION, MAX IS INTERSECTION. I wrote union = max(body_cut, plate). max() of two fields is their
   intersection, and the plate's outside test is positive everywhere above the plate top, so the union erased
   the entire body: the extracted mesh was the slab alone, bbox z -67.7..-64.2 mm, x 54.7..853.2 mm, reported as
   2 "components" with a material volume of 0.00048 m3 against a body of 0.05853. With min() the same scene is
   1 closed component, 152112 faces, 228168 edges, 0 boundary edges, 0/200 odd rays, volume 0.05853 m3.
   A volume three orders of magnitude off is the cheapest detector of this class of error and I should have
   looked at it before the closure numbers.

2. A FLOOR PLANE MUST BE SNAPPED TO THE EXTRACTOR'S GRID PHASE, NOT TO A MULTIPLE OF h. Snapping to a multiple
   of h is not the same as snapping to a node: the plate top now measures 2.065 mm = 0.46 cells of deviation
   from its own fitted plane (control, the body above it, reads 188.0 mm = 41.77 cells, so the instrument
   fires). A flat plate cannot be 0.46 cells out, so the top face is a half-cell staircase: the grid phase,
   not the plane, is what is wrong. The repo already has prov1's grid phase and snapped_box for exactly this;
   the next pass snaps the floor to the phase the extractor actually uses and re-reads flatness, which should
   go to 0.000 mm. NOT DONE - this is where the scene stands.

3. A NaN MEASUREMENT PASSES declared_vs_measured. Before the bottom-face selector was fixed it returned nan and
   the refusal printed PASS: nan > tol is False, so the comparison is false and the precondition is satisfied.
   The scene now guards it, but the hole is in precond1, which the toolbox builder owns: a non-finite measured
   value must REFUSE, with the same weight as a 35% shortfall. Reported, not fixed by me.

4. resolution_floor still FAILS on this scene and the report does not say why - the flag list carries the
   crease line (1087 concave edges above 25 deg, 0.48%, in 5 chains) and nothing else, and rep has no
   resolution detail key to print. Open: either the plate rim is under the floor somewhere or the analysis is
   counting a facet class it does not name. Next pass prints the floor's own reason line before anything else.

Also fixed in this pass, both my own instrument faults: flatness selected vertices by z == z0 exactly (an
isosurface vertex is interpolated along a grid edge, so it found 0 vertices on a plane the extractor had just
laid flat), and it included the corner shoulder, which is off the plane by construction.

## 16:16 floor plates: the floor is on the extractor's grid phase; resolution_floor's reason is the junction crease

Two of the three open items closed, the third named.

1. THE GRID PHASE IS bmin, NOT ZERO. core12.mesh_extract samples the field at P = bmin + i*h, so a plane is on the
   grid only at bmin + k*h. Snapping the floor to a multiple of h put the plate top between nodes and the flat top
   read 2.065 mm = 0.46 cells from its own fitted plane. Snapped to bmin + k*h (z0 = -65.972 mm): 93.7% of the
   plate-top vertices sit exactly on z0 and the max deviation is 0.634 mm = 0.14 cells, with the control (the body
   above the plate) at 185.2 mm = 41.15 cells. The residual 6% is the corner shoulder, which is off the plane by
   construction. A flat plate reads 0.14 cells, not zero, because surface nets places each vertex at the mean of its
   cell's edge crossings - that is the extractor's floor, and it is the number a flatness claim has to be judged at.

2. resolution_floor = rep['sheets']['verdict'], so the reason was never in the flag list. It is sheet_separation:
   FAIL at 3.687 mm = 0.82 median edges, 49 pairs, at [0.676, 0.165, -0.0677] - the plate top plane, at the point
   where the body's wall crosses it. THE PLATE-TO-BODY JUNCTION IS A ZERO-RADIUS CONCAVE CREASE, and the extractor
   renders it as a one-cell groove: two sheets 0.82 cells apart, opposed. That is not a mesher artefact to be
   explained away - an inside corner with no radius is not authorable at this cell size, and the fix is a declared
   cove radius at the junction of at least two cells, exactly as the plate's own corner radius had to go from 8 mm
   (1.78 cells, refused) to 9 mm (2.0 cells, accepted). Open: build the junction cove and re-read sheet_separation.

3. The weld=0 control is still not built, so the "welded, not touching" claim is untested.

Also: commit.sh's push retry is now a fetch-rebase-push LOOP (MAX_PUSH_TRIES, default 5), each retry fetching first.
It failed twice tonight with "PUSH FAILED AGAIN after a clean rebase" when origin/main had simply moved once more,
and a hand fetch + rebase + push went through both times; a single retry loses that race on a repo this busy.

House rule added tonight, from the union bug: TOPOLOGY IS SCALE-FREE. A slab and a cube and a dust speck are all
closed, manifold and even in ray parity. VOLUME AND BBOX FIRST, THEN TOPOLOGY - they are the only checks that know
how big the thing is. The slab that replaced the body read 0.00048 m3 against 0.05853 and every closure number was
clean.

## 16:19 the feature_cells refusal caught this scene, and the junction crease survives the corrected sheet test

precond1.feature_cells now refuses unless declared_vs_measured has been called for the same name in the same run, so
form1_plate.py died at its first precondition:

  PreconditionError: plate thickness: the cell count is for a wall that was not built - declared_vs_measured(...)
  has not been called in this run

That is the capital's spec working, and it caught MY scene, which had been asking whether the grid could represent a
thickness it had not yet measured. The scene now measures first and asks second, on the measured value:

  DECLARED VS MEASURED PASS: declared 13.50 mm, measured 13.50 mm
  FEATURE CELLS plate thickness: 13.50 mm = 3.00 cells (measured, not declared)

A precondition that refuses the author's own ordering is worth more than one that documents it, and the first thing
it did was refuse me.

RE-RUN ON CURRENT MAIN (6c95b37, after 8f5c455's corrected sheet test): every plate number holds - 1 component,
0 boundary edges, 0/200 odd rays, volume 0.05859 m3, flatness 0.634 mm = 0.14 cells with the control at 41.15 cells,
plate 9.40 mm clear of the body. resolution_floor still FAILS, and the reason is the same under the corrected test:
sheet_separation min 3.687 mm = 0.82 median edges, 49 pairs, at [0.6762, 0.1654, -0.0677] - the plate top plane where
the body's wall crosses it. The corrected test did not explain it away.

So the junction cove is the next build, at least two cells, and after it sheet_separation and the component count are
read together: a cove that is too small leaves the groove, a cove that is right closes it, and if the two numbers do
not move together the cove is not doing what it is supposed to.

## 16:22 floor plates: the junction cove closes the groove and resolution_floor flips to PASS

One rule, applied in both directions: EVERY CORNER, INSIDE OR OUTSIDE, NEEDS A DECLARED RADIUS OF AT LEAST TWO CELLS.
The plate's outside corner was refused at 1.78 cells and accepted at 2.0. The inside corner - where the body's wall
crosses the plate top - was a zero-radius crease and sheet_separation read 0.82 cells there. The cove is a polynomial
smooth union (smin) with radius k = 9.0 mm = 2.00 cells, and the plate footprint grew from 15 mm to 30 mm of margin so
the cove has room on the plate top.

The two numbers moved together, which is the test of whether the cove did what it was supposed to:

  sheet_separation   before 3.687 mm = 0.82 cells, 49 pairs, resolution_floor FAIL
                     after  resolution_floor PASS
  components         before 1, after 1 (unchanged - the cove welds, it does not split)
  concave chains     before 4, after 2 (the junction chains are gone)
  material volume    before 0.05859 m3, after 0.05910 m3 (the fillet adds material, as a fillet must)
  plate clearance    before 9.40 mm, after 15.43 mm (the wider footprint)

VERDICT folds PASS, resolution floor PASS, self-intersection PASS, creases scored. 1 component, 0 boundary edges,
0/200 odd rays.

One number moved the wrong way and it is the selector, not the plate: flatness read 0.634 mm = 0.14 cells before the
cove and 1.532 mm = 0.34 cells after. The flat-top selector takes vertices within half a cell of the plane that are
clear of the body by more than one cell, and the cove's own surface now sits inside that window near the junction. A
flatness claim on this scene needs a selector that excludes the cove's reach (distance from the junction curve greater
than the cove radius), or it is measuring the fillet and calling it a wobble in the plate.

Still open on this scene: the weld=0 control (a plate that only touches must show a boundary edge or a second
component, or "welded" is an assertion), the flatness selector above, and the sheet check.

## 16:24 the weld control did NOT fire, and the weld was what created the crease

Two controls, both on the same scene at h = 4.50 mm, plate 13.50 mm, floor z0 = -65.972 mm:

  weld 1 cell, cove 2.00 cells   resolution_floor PASS, 1 component, 0 boundary edges, 0/200 odd rays, 0.05910 m3
  weld 0,       cove 2.00 cells  resolution_floor PASS, 1 component, 0 boundary edges, 0/200 odd rays, 0.05910 m3
  weld 0,       cove 0 (hard)    resolution_floor PASS, 1 component, 0 boundary edges, 0/200 odd rays, 0.05907 m3

The weld changes nothing once the cove exists - identical volume, identical counts - and, worse for my own story, the
hard-union touching case (weld 0, cove 0) is ALSO closed: 1 component, no boundary edges, no odd rays, and
resolution_floor PASSES. The pinhole I added the weld to prevent did not appear.

So the sequence that actually happened: the first plate was built with a ONE-CELL WELD and failed sheet_separation at
0.82 cells; the 1-cell weld is what put a one-cell step between the body's cut cap and the plate top, inside the
plate, and that step is the groove the test found. Touching, with no weld at all, does not have it. The cove then
removed the remaining crease at any weld depth. THE WELD WAS A FIX FOR A DEFECT IT CREATED, and "a plate that only
touches is not welded" is withdrawn as a claim about this geometry - it was asserted, the control was built, and the
control did not fire.

What survives: the cove rule (2.00 cells, outside and inside both measured), and the observation that at h = 4.50 mm a
coplanar plate-to-body contact extracts as one closed component. What does NOT survive: any statement that the weld
depth is needed. If a pinhole exists at all it needs a configuration where the contact ring is sub-cell (a tangential
contact, or a much finer cell), and that is a different experiment, not a fix.

## 16:27 flatness selector: distance from the feature under test, not distance to the plane

The cove sits near the plate top, so a selector defined by distance to the plane swallowed it. The selector now takes
plate-top vertices that are clear of the body by more than the COVE radius - distance from the junction, which is the
feature under test:

  FLATNESS plate top (clear of the body by more than the cove): 0.333 mm = 0.07 cells over 6141 vertices
  FLATNESS old selector (clear of the body by one cell, includes the cove): 1.532 mm = 0.34 cells
  FLATNESS control (the body above the plate, same instrument): 200.2 mm = 44.49 cells
  FLATNESS phase check: 86.6% of the plate top vertices sit exactly on z0 = -65.972 mm

Both selectors are printed, so the difference is a measurement and not a choice of tolerance. 0.07 cells is the plate;
0.34 was the fillet. VERDICT unchanged: folds PASS, resolution floor PASS, self-intersection PASS, creases scored.

THE RULE, and it generalises past flatness: A SELECTOR DEFINED BY DISTANCE TO A PLANE WILL ALWAYS CATCH WHATEVER IS PUT
NEAR THE PLANE. Define the population by distance from the feature under test, or the next piece of geometry someone
adds gets measured as a defect in the last one.

Cove rule provenance, per the correction: the OUTSIDE half stands alone (plate corner 8 mm = 1.78 cells refused, 9 mm
= 2.00 accepted). The INSIDE half was demonstrated on a crease whose origin was the 1-cell weld step, so what it shows
is that a 2-cell cove fixes a 1-cell step; that a genuine zero-radius inside corner needs two cells is not yet shown
by an independent instance. Open.

## 16:29 UV panelization: the plan for the next pass, and the one thing that decides it

A panelized shell divides the surface into panels with declared gaps between them. The layout is authored in the
surface's own UV domain, and that is where the trap is:

  A GAP DECLARED IN UV IS NOT A GAP IN METRES. A doubly curved surface stretches the parameter domain, so a
  constant-width strip in (u, v) lands as a strip whose width in metres varies with the local metric - wide where the
  surface stretches, narrow where it compresses, and closed entirely where the stretch factor goes to zero (a pole or
  a degenerate edge). The declared gap has to be in metres and the layout corrected by the first fundamental form:
  gap_uv = gap_m / sqrt(E du^2 + 2F du dv + G dv^2), evaluated along the seam curve.

Order for the next pass:
  1. UV domain from the envelope's own parameterization; seam curves at fixed u and fixed v.
  2. Gap width corrected by the metric so the measured gap is the declared gap everywhere along each seam.
  3. The groove between panels is an INSIDE corner at both lips: it needs the cove radius, at least two cells, or the
     same sheet_separation refusal that the plate junction produced.
  4. Instruments, in the order that has been earning its keep tonight: volume and bbox FIRST (topology is scale-free),
     then closure (edge parity + ray parity), then declared_vs_measured on the gap at several points along each seam,
     then sheet_separation for the groove, then the sheet in six views.
  5. A gap on the concave side of a curve converges: two lips approach each other where the surface curves toward the
     panel, and where the local radius falls below half the gap the lips cross. That has to be REFUSED before it is
     built, on the local curvature against the gap, in the same way the helix pitch was refused against the section's
     axial extent.

## 16:31 correction: the metric is the diagnostic, the (s, d) frame is the answer

The first fundamental form gives the LOCAL scale, so gap_uv varies along a seam: a constant-width strip in (u, v)
cannot deliver a constant gap in metres, and correcting it point by point is still wrong at the next point. The
correction is not the fix; it is the check.

  THE FRAME: author the seam in (s, d), s = arc length ALONG the seam and d = geodesic distance ACROSS it, both on the
  surface. In that frame E = 1, F = 0, G = 1 by construction, so gap_uv = gap_m exactly, everywhere, with nothing to
  correct. A constant width in (s, d) IS a constant width in metres.

  THE CHECK: measure the gap in metres at several points along each seam and expect THE SAME number, not a corrected
  one. If the corrected and uncorrected numbers agree, the frame is sound. The metric stops being a thing to fight and
  becomes the instrument that proves the frame.

ONE LAW, TWO INSTANCES - logged once so it does not become two names for one rule:

  A FEATURE CLOSES ON ITSELF WHEN ITS SIZE EXCEEDS TWICE THE LOCAL RADIUS OF CURVATURE.

  blend agent: a fillet of radius r needs the solid at the junction at least 2r thick.
  this scene:  a gap g on the concave side needs the local radius at least g/2, i.e. 2R >= g.

Both are preconditions, applied before the geometry is built: the helix pitch refusal was the same family (pitch
against the section's axial extent), and it is why that refusal was cheap.

## 16:33 the (s, d) frame's two edges: the wrap and the terminus

A closed seam has no arc-length parameterisation until the wrap is chosen, and the frame then has a seam of its own at
that point. If the metric is not continuous across it, the gap jumps once per loop - one bad pair on a sheet of good
ones, blamed on the mesh.

  THE WRAP: state which vertex is s = 0, which side d is measured on so the frame stays right-handed, and CHECK
  CONTINUITY ACROSS IT: the gap at s just below L against s just above 0. If they differ, the frame is wrong at one
  place and nowhere else.

  THE TERMINUS (open seam): what d is at the end, since there is no across-direction there. A strip that ends mid-surface
  has no groove on its last cell, and it should say so rather than close silently.

Both get printed by the frame builder before any panel is authored: the wrap vertex, the handedness, the continuity
pair, and the terminus behaviour.

## 18:34 UV panelization, first build: the scene runs, the gap is REFUSED, and fold-backs appear

scripts/form1_panels.py, h = 4.50 mm, declared gap 18.00 mm = 4.00 cells, depth 9.00 mm = 2.00 cells, cove 9.00 mm =
2.00 cells, three ring seams at 25/50/75% of the body's x extent plus one open longitudinal seam.

WHAT IS TRUE OF THE BUILD: 1 component, 0 boundary edges, 0/200 odd rays, volume 0.06302 m3 against a body of the same
bbox (1082 x 346 x 488 mm), and the groove floor measures 8.32 mm = 1.85 cells against 9.00 declared - PASS.

WHAT IS NOT: VERDICT fold_backs FAIL, 12 edges in 2 chains. That is a real defect and it comes first - the note is
right that the surface is inside out across those edges and the volume, the normals and any downstream boolean are
wrong until they are gone. Everything else on this scene is provisional until it is fixed.

AND THE DECLARED GAP IS REFUSED: declared 18.00 mm, measured median 27.75 mm over 38 stations, min 18.00, max 72.00.
The opening is not constant along a seam, and the (s, d) frame says it should be: the seams are level sets, the walk is
across the surface, and the tube is built short by the cove radius. Three candidate causes, none established:
  (a) the 3D distance to the seam curve is not the geodesic distance across it wherever the surface curves away;
  (b) the smooth max's blend width is measured from the hard edge, so the lip lands somewhere between tube+0 and
      tube+cove depending on the local field gradient;
  (c) the seam samples themselves - a polyline of mesh vertices - are not the curve the surface has, so the tube's
      centre wanders by up to a cell and the two lips do not sit symmetrically about it.
The wrap pairs disagree by 3.0 and 9.0 mm on two of the three ring seams, which is the same disease: the frame is
right and the construction is not delivering it yet.

FOUR INSTRUMENT FAULTS FOUND AND FIXED IN THIS ONE SCENE, all of them mine:
  1. smax's blend weight is the MIRROR of smin's (h = 0.5 + 0.5*(a-b)/k, not (b-a)). With the smin weight it returns
     the minimum: the first carve meshed 20838 vertices where the body extracts to 137536, volume 0.00000 m3.
  2. The lip walk tested for the field turning POSITIVE. At a groove centre the carved field is positive (material
     removed), so the walk stopped at the seam and every gap read 3.00 mm - one step on each side.
  3. A SMOOTH UNION WITH RADIUS k MOVES THE FEATURE'S EDGE BY ABOUT k. The cove widened both lips by 9 mm and the
     opening measured 46.5 mm for a declared 18.00. The tube is now built short by the cove radius.
  4. A chord between the nearest mesh lip vertices is not a gap: 748 vertices landed in the lip band, the nearest on
     each side can be a cell away along the seam, and the result was 28.1 mm median with a 367 mm outlier.
The volume-first guard caught (1) before any topology number was printed, which is the rule doing its job one hour
after it was written.

Next: fix the fold-backs, then settle the gap with (b) measured directly - the lip position as a function of the cove
radius - before touching (a) or (c).

## 18:38 the fold-backs are the coves outgrowing the groove, and the gap instrument now reads both ways

TWO MECHANISMS, BOTH MEASURED, AND THE FOLD-BACK IS A DESIGN LAW RATHER THAN A MESHER ARTEFACT.

1. FOLD-BACKS AT gap 18.00 mm, GONE AT gap 36.00 mm, same cove 9.00 mm, same h. A groove with a cove at each lip and
   one at the floor carries THREE cove radii across it: 3k = 27.00 mm. At gap 18.00 mm the coves overlap and the
   surface inverts - 12 fold edges in 2 chains. At gap 36.00 mm the same build is fold-back PASS. So:

     A GROOVE MUST BE WIDER ACROSS THAN THE SUM OF THE COVE RADII IT CARRIES (gap > n*k, n = lips + floor = 3).

   This is the same family as 2R >= g and as the two-cell corner rule: a feature whose fillets do not fit inside it is
   not a feature, it is an inversion.

2. THE GAP INSTRUMENT WAS ONE-SIDED AND THE MINIMUM WAS THE TELL. A walk in one fixed direction measures an arc that
   can only be too long, so it never reads below the true gap: min 18.00 for a declared 18.00, median 27.75, max 72.00.
   The walk now repeats over a fan of 11 directions about the across direction and keeps the SHORTEST on each side, so
   it measures the perpendicular. Same build, same stations, gap 36.00 declared:

     ring 25%   min 33.00  median 35.25  max 37.50
     ring 50%   min 33.00  median 34.50  max 51.00
     ring 75%   min 34.50  median 36.75  max 42.00
     long.      min 31.50  median 33.00  max 46.50

   The measurement now reads on BOTH sides of the declared value, which is what a measurement of the declared quantity
   looks like. It lands 1.50 mm under on the median, which is 0.33 cells and exactly at the refusal tolerance - so the
   tube-short-by-cove construction is right in direction and still 1.5 mm short in size.

3. THE WRAP IS NOW CLEAN where the instrument is clean: ring 25% difference 0.000 mm, ring 50% 1.50 mm, ring 75%
   7.50 mm. The 3.0 and 9.0 mm disagreements reported earlier were the chord instrument on a curved seam, not the frame.

LAW FOR THE INSTRUMENT LOG: A MEASUREMENT THAT NEVER READS BELOW THE DECLARED VALUE IS MEASURING THE DECLARED QUANTITY
PLUS A ONE-SIDED ERROR. Print min, median and max side by side; the minimum is the tell and the median alone hides it.

GATE COVERAGE NOTE (for its owner, not for me to fix): commit 7107cbb touched only scripts/ and LOG_form.md and the
pre-push gate reported green without examining any file in that commit. That is a gate passing on files it did not look
at, which is the coverage hole the toolbox builder is enumerating.

## 18:41 the 3k prediction is REFUTED, and the confound that produced it was mine

I predicted the fold-back threshold at gap = 3k = 27.00 mm and said the prediction was the test. It failed:

  gap 18.00, cove 9.00   fold_backs FAIL   (tube half-width 0.00 -> clamped to 0.5H = 2.25 mm)
  gap 18.00, cove 4.50   fold_backs FAIL   (tube half-width 4.50 mm)
  gap 24.00, cove 9.00   fold_backs PASS   (tube half-width 3.00 mm)
  gap 36.00, cove 9.00   fold_backs PASS   (tube half-width 9.00 mm)

TWO THINGS FALL OUT AND BOTH MATTER:

1. THE FLIP IS BETWEEN 18.00 AND 24.00, NOT AT 27.00. n = 3 is refuted as stated: 24.00 < 27.00 and it passes.
2. AND gap 18.00 FAILS EVEN WITH THE COVE HALVED TO 4.50 mm, which rules out "the sum of the cove radii across the
   groove" as the sole criterion. If three coves of 4.50 had to fit in 18.00 mm they would (13.50 < 18.00) and it would
   have passed. It did not.

THE CONFOUND IS MINE AND IT IS WHY THE LAW LOOKED CLEAN ON TWO POINTS: the original gap 18.00 failure ran with the
tube-short-by-cove correction, and at that gap 0.5*GAP - COVE = 9.00 - 9.00 = 0.00 mm, so the tube was CLAMPED to
half a cell. The groove that failed was not an 18.00 mm groove at all - it was a 4.50 mm slot, and the fold-backs were
about the slot's ASPECT (4.50 mm wide against 9.00 mm deep), not about its width alone. A correction that clamps is a
correction that silently changes the experiment, and two points agreed with the wrong story because one of them was a
different experiment.

NEW HYPOTHESIS, and it is the one the numbers point at: a groove's coves must fit in BOTH directions across it - the
width AND the depth - so the refusal is min(width, 2*depth) > n*k, not width > n*k. At gap 18.00 / cove 4.50 the width
is 18.00 and 2*depth is 18.00, and 2k = 9.00 is close enough to bite at the floor and at both lips. At gap 24.00 /
cove 9.00 the slot is 6.00 mm wide at the floor and 9.00 mm deep, and it passes - so this hypothesis is not yet right
either, and the next run measures it rather than asserting it.

WHAT IS NOT IN DOUBT: the fixed fan-min instrument reads on both sides of the declared value, the wrap is clean where
the instrument is clean, and the scenes at gap 24.00 and 36.00 build closed with every verdict line passing.

THE LESSON, in the same family as tonight's others: A THRESHOLD LAW FOUND FROM TWO POINTS AGREES WITH THE WRONG STORY
WHEN ONE OF THE POINTS IS A DIFFERENT EXPERIMENT. Clamping is the usual way a parameter silently becomes a different
experiment, and the clamp is invisible in the output unless it is printed. It is now printed.

## 18:46 the 2x2: the fold-back is the COVE UNDER TWO CELLS, and it was never about the groove

Four builds, none clamped (tube = gap/2 - cove >= 0.5H in every cell, printed each time), depth 9.00 mm, h 4.50 mm:

  gap 24.00, cove 4.50 = 1.00 cell   fold_backs FAIL  62 edges in 12 chains   gap measured 25.50 median
  gap 36.00, cove 4.50 = 1.00 cell   fold_backs FAIL  89 edges in 26 chains   gap measured 37.50 median
  gap 24.00, cove 9.00 = 2.00 cells  fold_backs PASS                          gap measured 21.00 median
  gap 36.00, cove 9.00 = 2.00 cells  fold_backs PASS                          gap measured 34.50 median

READ IT: FLAT IN GAP, MONOTONE IN COVE. Every 1.00-cell cove fails at both gaps; every 2.00-cell cove passes at both.
The fold-back count rises with tube half-width only because a bigger tube at a fixed small cove sharpens the blend
further - the driver is the cove radius in CELLS.

SO THE FOLD-BACK WAS NEVER ABOUT THE GROOVE WIDTH. It is the two-cell corner rule, the same rule that refused the
plate's outside corner at 1.78 cells and accepted 2.00, arriving in a new place: A COVE BELOW TWO CELLS IS NOT A
RADIUS, IT IS A FACET, AND THE SURFACE FOLDS ACROSS IT. The 3k law is dead, and so is the aspect-ratio hypothesis I
stated one entry ago - both were fitted to a clamped tube and neither survives a no-clamp 2x2.

THE RESIDUAL TRACKS THE COVE TOO: at a 1.00-cell cove the declared gap is delivered (24.00 -> 25.50, 18.00 -> 18.75,
both PASS); at a 2.00-cell cove it is 1.50 mm short at both gaps (24.00 -> 21.00, 36.00 -> 34.50). So the widening the
cove causes is not k but about 0.83k, which is the "about k" in the law measured rather than assumed. The correction
should be the measured widening at the cove in use, not the nominal radius - the fault the parent named, now with a
number attached to it.

Two things this changes in the scene: the cove floor of two cells has to be enforced in the panels scene as it is in
the plate scene (I dropped it when wiring the sweep argument, which is how a 1.00-cell cove got built at all), and the
gap correction becomes gap/2 - 0.83*COVE with the coefficient measured, not the parameter.

## 18:48 the residual table, computed: no single coefficient, and the correction is a one-step solve

Every row measured the same way (fan-min perpendicular walk, 10 stations per seam, 4 seams), tube = gap/2 - cove
(WIDEN never took effect - the tube line still carries the nominal cove, so every row below is nominal):

  gap    cove (cells)  tube    measured median   shortfall (measured - declared)
  18.00  4.50 (1.00)   4.50    18.75             +0.75  over
  24.00  4.50 (1.00)   7.50    25.50             +1.50  over
  36.00  4.50 (1.00)  13.50    37.50             +1.50  over
  24.00  9.00 (2.00)   3.00    21.00             -3.00  under
  36.00  9.00 (2.00)   9.00    34.50             -1.50  under
  36.00 13.50 (3.00)   4.50    37.50             +1.50  over

THE SHORTFALL CHANGES SIGN ACROSS THE PARAMETERS, so it is not a scale error and no coefficient on the cove alone can
fix it - and the arithmetic in my previous message was wrong too (I called 24.00 -> 21.00 a 1.50 mm shortfall; it is
3.00).

SOLVED FOR THE WIDENING: delivered = 2*(tube + alpha*cove) gives alpha = 1.17 at cove 4.50, 0.83-0.92 at cove 9.00,
1.06 at cove 13.50. alpha is NOT constant: it falls then rises across the cove size, which is exactly what a residual
with two effects looks like, and a single coefficient fitted anywhere in this table is wrong at both ends of it.

SO THE CORRECTION IS NOT A COEFFICIENT. The response of the delivered gap to the tube is 2 to one across every row
above, so the correction is a ONE-STEP SOLVE: build, measure the median, adjust the tube by half the residual, rebuild
once. That is a correction applied as the MEASURED effect rather than as the parameter that causes it, and it needs no
coefficient to be assumed or fitted.

Also recorded: the spread is 33.00 to 52.50 around a 36.00 declared gap. A blend that is over at some stations and
under at others has no single delivered gap, and the median hides that - so the solve runs on the median and the spread
is reported beside it, not folded into it.

## 18:50 the one-step solve, and the cove cannot be the knob

alpha is deleted - a model with one free parameter per row fits any table. What is left is the 2:1 (a tube is a
half-width, so d(gap)/d(tube) = 2 exactly) and the sign flip, which is the real finding.

THE SOLVE RUN, and it changed two things at once because the tube is derived from the cove (tube = gap/2 - cove):
requested gap 36.00, cove 8.25 (1.83 cells) -> tube 9.75 mm, used 9.75, clamp did not fire.

  measured median 37.50 against 34.50 at (cove 9.00, tube 9.00). Delivered moved +3.00 for tube +0.75 and cove -0.75.

Split with the 2:1 that is geometry: tube accounts for +1.50, so the cove accounts for +1.50 over -0.75 mm, i.e. the
cove NARROWS the delivered gap about 2:1 - one mm of cove removes about one mm from the opening, which is the "about k"
in the widening law landing on k after all, on this surface, at these settings.

AND THE SOLVE BROKE THE TWO-CELL RULE DOING IT: cove 8.25 mm is 1.83 cells and fold_backs FAILED. That is an
independent confirmation of the two-cell rule from a build that was not designed to test it - 1.83 folds, 2.00 passes,
on the same scene, the same day, as the plate's 1.78 refused and 2.00 accepted.

SO THE COVE CANNOT BE THE SOLVE'S KNOB. With gap and cove fixed the tube is fixed, and the cove is floored at two
cells, so the knob has to be a SEPARATE tube offset - a parameter that moves the tube without touching the cove - and
the solve adjusts that by half the measured residual. That is the next build.

THE SPREAD DID NOT SHRINK: 33.00 to 58.50 before the solve, 33.00 to 58.50 after. The solve moves the median and
cannot move the spread, so the spread is a separate fault in the blend and it is now the more interesting number: a
19.5 mm spread on a 36 mm feature means the blend delivers a different gap at different stations along one seam, and no
correction to the tube will change that.

## 18:51 the spread has a location, and it clusters: max at s = 0.75 on three of four seams

  ring 25%      min 36.00 at s=0.25   median 37.50   max 51.00 at s=0.75
  ring 50%      min 34.50 at s=0.55   median 37.50   max 52.50 at s=0.75
  ring 75%      min 36.00 at s=0.05   median 39.00   max 46.50 at s=0.55
  longitudinal  min 33.00 at s=0.45   median 36.75   max 49.50 at s=0.75

THE MAXIMA ARE NOT SCATTERED: three of four seams put their worst station at s = 0.75 and the fourth at 0.55, while the
minima scatter across 0.05, 0.25, 0.45, 0.55. A range whose upper end lands in the same place on independent seams is
a LOCAL FAULT with a location, not blend variance - the wrap line on ring 75% agrees, reading 46.50 just below L, which
is the same neighbourhood.

So the 19.5 mm spread is not a distribution and the tube-offset solve would have been fitting a number that does not
exist at three quarters of the way round the section. That is the second time tonight a "spread" turned out to be a
place - the first was the offset scene's circle, which was the pointed end.

NEXT: look at what is at s = 0.75 on the section - whether the seam passes a high-curvature region there, whether the
walk is stepping onto a neighbouring feature, or whether the groove is genuinely wider - before any solve.

A SPREAD IS NOT A PROPERTY UNTIL YOU KNOW WHERE ITS EXTREMES ARE.

## 18:56 the junction is excluded and the gap passes: declared 36.00, measured 36.00

THE EXCLUSION, WITH ITS DENOMINATOR PRINTED. A station within the tube radius of another seam is in a merged groove and
has no gap of its own. Excluded, per seam, with the s-range and the distance to the nearest other seam:

  JUNCTION ring 25%       1 of 10 EXCLUDED (s = 0.75, nearest other seam 0.0 mm)
  JUNCTION ring 50%       1 of 10 EXCLUDED (s = 0.75, nearest other seam 0.0 mm)
  JUNCTION ring 75%       1 of 10 EXCLUDED (s = 0.75, nearest other seam 0.0 mm)
  JUNCTION longitudinal   2 of 10 EXCLUDED (s = 0.55-0.75, nearest other seam 0.0 / 0.0 mm)

No junction number is defined and none is invented: the merged groove's width is not the gap with another label, and a
made-up metric is worse than a blank. The junction is excluded and nothing more.

ALONE, the gap table stops being a spread and becomes a table (offset 0):

  ring 25%      min 36.00 (s 0.25)  median 37.50  max 43.50 (s 0.85)
  ring 50%      min 34.50 (s 0.55)  median 37.50  max 40.50 (s 0.85)
  ring 75%      min 36.00 (s 0.05)  median 39.00  max 46.50 (s 0.55)     <- still the odd one
  longitudinal  min 33.00 (s 0.45)  median 36.00  max 37.50 (s 0.25)

19.5 mm of spread was 16.5 mm of junction. What is left is 13.5 mm, and 10.5 of that is ring 75% alone.

THE TUBE SOLVE, ONE STEP, AND IT LANDED. The median excess over the declared 36.00 was +1.50 mm, so the tube moved inward
by half of it, 0.75 mm, and nothing else changed:

  panels: tube half-width requested 9.78 mm, used 9.78 mm (offset -0.75 mm), clamp fired no
  DECLARED VS MEASURED gap PASS: declared 36.00 mm, measured median 36.00 mm

A 0.75 mm tube move produced exactly 1.50 mm of opening: the 2:1 is now measured on the build, not assumed. One step,
no iteration, and the clamp did not fire - which is the only reason the number is a number.

AND THE INSTRUMENT WAS LYING ABOUT ITS OWN TUBE. It printed "TUBE USED BY THE BUILD: requested 9.00 mm, used 9.00 mm"
while the carve used 0.5*GAP - WIDEN*COVE = 10.53 mm. Two definitions of the tube, one printed and one built. Fixed: TUBE
is defined once and requested, used, offset and clamp are printed together. A printed value that is not the used value is
not an instrument, and this one had been wrong since the cove was introduced.

WHAT PASSES AND WHAT THE PASS HIDES: the declared-vs-measured uses the median across all four seams, and the four seams'
own medians are 36.00 / 36.00 / 39.00 / 33.75. A global median of 36.00 is a PASS over seams that disagree by 5.25 mm.
Ring 75% is the only unexplained fault left: median 39.00, max 46.50 at s = 0.55, wrap difference 10.50 against 0.00 and
3.00 on the others, and its wrap stations are 192.8 mm from any other seam.

## 19:06 the pooled PASS hid two members, and ring 75% was the instrument, not the geometry

PER SEAM, as ordered, with the pooled number demoted to a count:

  DECLARED VS MEASURED gap, ring 25%       PASS     declared 36.00, measured median 36.00 (+0.00)
  DECLARED VS MEASURED gap, ring 50%       PASS     declared 36.00, measured median 36.00 (+0.00)
  DECLARED VS MEASURED gap, ring 75%       REFUSED  declared 36.00, measured median 39.00 (+3.00)
  DECLARED VS MEASURED gap, longitudinal   REFUSED  declared 36.00, measured median 33.75 (-2.25)
  flag: 2 of 4 seams within tolerance; ring 75% median 39.00 mm against declared 36.00 mm, max 46.50 mm at s=0.55

The pooled median read 36.00 and the flag read PASS. Two of the four members were out, and one of them by 3.00 mm - six
per cent of the declared gap. A PASS COMPUTED ON A POOLED STATISTIC IS NOT A PASS ON ITS MEMBERS: it describes the
disagreement, it is not evidence of agreement.

THEN RING 75% TURNED OUT TO BE THE INSTRUMENT. Every station is now flagged when its shortest arc is found AT THE FAN
EDGE, because that means the true shortest lies outside the fan and the number is too long:

  ring 25%   6 of 9 alone stations at the fan edge
  ring 50%   1 of 9
  ring 75%   8 of 9        <- the seam that refused, saturated on the instrument
  longitudinal 3 of 8

The fan was +-50 deg in 11 directions. Widened to +-85 deg in 13 (FANWIDE=1), nothing else changed:

  ring 75%   REFUSED 39.00  ->  PASS 36.00 (+0.00)
  ring 75%   wrap difference 10.50 mm  ->  1.50 mm
  ring 75%   fine spread along the seam 16.50 mm  ->  6.00 mm
  flag: 3 of 4 seams within tolerance; longitudinal median 34.50 mm against declared 36.00 mm, max 36.00 mm at s=0.15

So the 10.50 mm wrap difference, the 39.00 median and the 16.50 mm spread along ring 75% were ONE fault: a fan too narrow
for a surface that curves away from the across direction there. The geometry was never wrong. That is the fourth spread
tonight that was not a spread, and the first one that was the instrument's field of view rather than its selectivity.

WHAT IS LEFT, AND IT IS THE RESOLUTION: the longitudinal reads a median of 34.50 against 36.00, one quantum low, and its
max is exactly 36.00. The walk's step is H/3 = 1.50 mm and the tolerance is 1.50 mm - THE INSTRUMENT'S RESOLUTION IS THE
TOLERANCE. Every station reading in this scene is an exact multiple of 1.50 mm. So a one-step refusal cannot be told apart
from a resolution limit, and the next move is H/6 with the wide fan, not a geometry change.

GATES: gate.py --check exit 0 (3 lines, no reds). pins.py --check on this clone is still the 180s-per-pin version and
passes at 105.84 s over 20 files - but the cost is one file: core/test_slab1_seam.py takes 92.25 s of the 105.84. That is
the file the new 100 s bound will name on this clone. NOT PUSHED: the new bound would refuse this commit and the order is
not to route around it. Held for the builder's scope flag.

## 19:10 the fan is monotone once the grids nest - and my own test was not nested at first

The longitudinal median went 33.75 -> 34.50 when the fan widened, which a minimum search cannot do. Test: the same build at
three fan widths, same 10 deg step, the grids NESTED so each window contains the last.

  FANTEST longitudinal  fan +- 50 deg, 11 directions: median 33.75 mm, min 28.50, max 37.50, n=6
  FANTEST longitudinal  fan +- 80 deg, 17 directions: median 33.75 mm, min 28.50, max 37.50, n=6
  FANTEST longitudinal  fan +-110 deg, 23 directions: median 33.00 mm, min 28.50, max 36.00, n=6

Non-increasing in the median and in the min: it IS a minimum search, and it is monotone in its own window.

THE 33.75 -> 34.50 WAS A CHANGE OF GRID, NOT OF WINDOW, AND THE FLAW WAS IN MY TEST. +-50 in 11 directions lands on EVEN
multiples of 10 (-50, -40, ... 50). +-85 in 13 lands on odd ones (-85, -75, ... 85), which share only 0 with the first set.
Two fans whose grids are not nested are not a wider window, they are a different set of candidates, and comparing their
medians compares two instruments. The first version of this very test used +-85 as the middle point and produced a min that
ROSE from 28.50 to 30.00 - the tell. Fixed by keeping the parity: 50 / 80 / 110 are all even multiples, the grids nest, and
both the median and the min are non-increasing.

A SEARCH THAT RETURNS ITS OWN BOUNDARY IS A SEARCH THAT FAILED - and a search whose window cannot be widened monotonically
is not a search whose answer can be compared with a narrower one. Both statements were needed tonight; the second one
caught my own instrument.

WHAT IT MEANS FOR THE LONGITUDINAL: the shortfall is not the fan. It sits at 33.75 for both +-50 and +-80 and only drops one
quantum at +-110, so it is stable, one to two quanta below the declared 36.00, and resolution-limited. H/6 with the wide
fan, readings at both steps side by side, is the next measurement.

## 19:13 the ladder is still falling at +-170, so the definition is wrong, not the window

Five nested widths, same 10 deg step, same build, H/3:

  +- 50 deg  11 dirs  median 33.75 mm  min 28.50  max 37.50
  +- 80 deg  17 dirs  median 33.75 mm  min 28.50  max 37.50
  +-110 deg  23 dirs  median 33.00 mm  min 28.50  max 36.00
  +-140 deg  29 dirs  median 32.25 mm  min 28.50  max 33.00
  +-170 deg  35 dirs  median 31.50 mm  min 28.50  max 33.00

STILL FALLING AT THE WIDEST WINDOW. No two successive widenings agree, so the search has NOT converged and every number in
this column is a LOWER BOUND ON ITSELF, not an answer. And by the same rule, the equality at 50 and 80 was evidence of
nothing - 80 can only be less than or equal to 50 and it was equal, which says only that no candidate between them helped.

AND THE STEP MOVES IT THE SAME WAY, WHICH IS THE DECISIVE PART: at H/6 the same six stations read 32.25 / 32.25 / 32.25 at
50 / 80 / 110, against 33.75 / 33.75 / 33.00 at H/3. A FINER STEP READS LOWER. So the coarser instrument was flattering
this seam, and the longitudinal is not one quantum short of the declared 36.00 - it is at least 3.75 mm short, and the
number is still falling.

WHAT THAT MEANS: the arc being minimised is not the perpendicular distance across the groove. The groove is a CURVE, and
the shortest path from one lip to the other across a curved band is a chord that runs oblique to the seam's tangent; the
perpendicular walk is not that chord. So the search is correctly minimising, and what it minimises is the wrong quantity.
The definition needs looking at, not the window and not the step.

THIS IS THE POINT TO STOP MEASURING AND FIX THE DEFINITION: the gap across a groove should be the geodesic chord between
the two lips, which for a straight groove equals the perpendicular and for a curved groove does not. Until that is
defined, the longitudinal's gap is unknown and no verdict on it - PASS or REFUSED - means anything.

## 19:15 the gap gets a definition that is a property of the lips, and it is a toolbox tool: core/geo1.py

THE GAP ACROSS A GROOVE IS THE GEODESIC CHORD BETWEEN THE TWO LIPS. Not the perpendicular walk - the perpendicular is a
direction we chose, and on a curved groove it is an UPPER BOUND on the chord. That is why the ladder never settled:
33.75 / 33.75 / 33.00 / 32.25 / 31.50 as the window widened, 32.25 at half the step. The family had no minimum because
the chord is oblique and the family has no oblique member. A MEASUREMENT THAT DEPENDS ON A DIRECTION MUST BE DEFINED BY A
PROPERTY OF THE GEOMETRY.

core/geo1.py is the general tool, not a panel tool: two sets of vertices on one mesh, shortest path along the surface.
Dijkstra on the mesh's own edge graph - exact along the edges, an upper bound between them, converging with refinement.
  loop_gap(V, F, A, B)            -> (distance, path)
  chord_between_lips(V, F, A, B)  -> (surface chord, straight chord, path): the pair is the diagnosis, because on a
                                     straight groove they agree and where the surface bends only the surface chord is a width.

VALIDATION ON A CYLINDER R = 10 mm, analytic helix as the control:
  geodesic 28.166 mm, analytic 25.431 mm, straight 24.495 mm  -> 11 per cent OVER, on a coarse mesh
  straight case: chord 2.000 mm against the axial step 2.000 mm -> exact
So the tool is an upper bound that converges, and its error at a given mesh is real: the cylinder above is 64 x 20 with a
2 mm axial step. It must be run with the SAME convergence ladder that the perpendicular walk failed - refine and watch the
trend - or it is just another number whose error nobody has bounded.

AND THE RINGS REOPEN. Every ring verdict tonight was taken with the perpendicular, which is an upper bound on the chord.
The ring seams' curvature is small over 36 mm, so the perpendicular was CLOSE to the chord - and close is not equal. Ring
75% may well stay closed; it will stay closed on the right quantity rather than on a quantity that happened to be near it.

## 19:16 geo1's own ladder does NOT converge: the error plateaus at +17.8 per cent, so it is not a discretisation error

Same cylinder, R = 10 mm, the two points held at FIXED PHYSICAL positions (x = 20 mm and x = 30 mm at +90 deg) across the
refinement, analytic helix 18.621 mm:

     64 x  20    1344 verts   geodesic 21.934 mm   error +3.313 mm  (+17.8 per cent)
    128 x  40    5248 verts   geodesic 21.938 mm   error +3.317 mm  (+17.8 per cent)
    256 x  80   20736 verts   geodesic 21.939 mm   error +3.318 mm  (+17.8 per cent)
    512 x 160   82432 verts   geodesic 21.939 mm   error +3.318 mm  (+17.8 per cent)
   1024 x 320  328704 verts   geodesic 21.939 mm   error +3.318 mm  (+17.8 per cent)

A 245-FOLD REFINEMENT MOVES THE ERROR BY 0.005 mm. That is not a discretisation error and refinement will never fix it.

WHY: Dijkstra on the edge graph can only travel along EDGE DIRECTIONS. On a uniformly refined quad mesh those directions are
fixed - axial, circumferential, and one diagonal - so as the mesh refines the path converges to the length of the best broken
line IN THOSE THREE DIRECTIONS, which is not the straight line. The mesh has an intrinsic metric that is direction-quantised,
and the tool reports that metric. The first cylinder run (28.166 against 25.431) looked like an 11 per cent discretisation
error only because the two points were being moved by the refinement at the same time: the indices were held fixed while the
mesh doubled, so the axial separation shrank with every refinement and the answer was chasing a moving target. Holding the
PHYSICAL positions still is what exposed the plateau.

WHAT IT MEANS, IN THE PARENT'S OWN LAW: an instrument's error must be smaller than the effect it is asked to resolve. Here
18 per cent of a 36 mm seam is 6.5 mm, and the effect under test is 3.75 mm. geo1 as written CANNOT answer the question, and
no amount of mesh will make it. The fix is a continuous geodesic - fast marching across triangles, or exact polyhedral
geodesics - not a finer edge graph.

THE GENERAL LESSON, AND IT COST AN HOUR TONIGHT TO LEARN TWICE: A CONSTANT ERROR UNDER REFINEMENT IS NOT SMALL, IT IS A
DIFFERENT QUANTITY. The perpendicular walk had no minimum in its family; the edge-graph geodesic has a minimum in a metric
that is not the surface's. Both look like instruments, and both were measuring the instrument.

## 19:47 geo2 (fast marching across triangles) is written and WRONG: it under-estimates, and it gets worse with refinement

  flat plane 20 x 20 at 1 mm, corner to corner: 25.351 mm against an analytic 28.284 (-10.4 per cent)
    the two axis distances are exact at 20.000 mm, so the fault is in the diagonal, not in the propagation
  cylinder R = 10 mm, helix control: 17.993 / 16.586 / 15.781 / 15.622 against 18.621 - WORSE at every refinement
  oblique control (about 20 deg to the axial edges): 10.445 / 10.271 / 8.792 / 8.742 against 10.642

A first-order upwind eikonal scheme over-estimates and converges from above. This one under-estimates and diverges, so it is
not a discretisation error - the scheme is not consistent. Four causes tried, none fixed it: a single-source start (nothing
propagated at all, because the triangle solve needs TWO known values - fixed by seeding the 1-ring), the obtuse-triangle
guard, requiring both triangle partners to be accepted, and the seeding itself. The remaining suspect is the local solve:
taking the minimum over EVERY triangle of a vertex mixes arrivals from triangles that are not in one upwind stencil, and a
minimum can only be too low.

NOTHING USES IT. The plane control must read 28.284 +- 0.1 mm and both cylinder ladders must FALL before a seam is measured
with it. The panelization gap therefore stands as UNMEASURED, with two failed instruments and a stated reason for each:
the perpendicular walk has no minimum in its family (ladder 33.75 -> 31.50, still falling at +-170), and the edge-graph
geodesic converges to the mesh's direction-quantised metric (17.8 per cent flat under a 245-fold refinement).

THE METHOD NOTE, since it has now caught three faults in one night: THE CONTROL IS THE ONLY THING THAT KNOWS. geo2 looked
plausible on the cylinder at the coarse mesh (-3.4 per cent) and was already 10.4 per cent wrong on a plane.

## 19:48 geo2's fault is LOCAL, and it is proved by feeding the solve the exact answers

Test: on the flat plane, give the local solve the EXACT distances at both known vertices of every triangle and see whether the
candidate for the third is below the exact distance at that vertex.

  WORST local solve given EXACT inputs: vertex 46 from (25,24): candidate 4.400 mm, exact 4.472 mm, err -0.072 mm
  211 of 441 vertices end below the exact distance after the full march

So the marching logic is not the fault: the update formula itself returns a value SHORTER than the true distance even when its
inputs are perfect. T1 = T2 + alpha*x0 + y0*sqrt(1 - alpha^2) is the linear interpolant over the triangle with |grad T| = 1, and
on a CURVED front that interpolation under-estimates off the base edge. A first-order upwind eikonal scheme is supposed to
over-estimate; this one cannot, by construction.

THE DIAGNOSTIC THAT MATTERS, AND IT IS THE ONE TO KEEP: WHEN AN ITERATIVE SOLVER IS WRONG, FEED ITS LOCAL STEP THE EXACT
ANSWER AND TEST THE STEP ALONE. It separates the marching from the update in one run, and it says which of the two to fix. Here
it is the update, and no amount of heap or causality work would have found that.

NEXT: the local solve must be replaced, not tuned. The two candidates are the Kimmel-Sethian quadratic with the causality test on
both base vertices, or a scheme that cannot under-estimate by construction - barycentric subdivision of each triangle and
Dijkstra on the subdivided graph, which converges to the surface metric because the subdivided edges span every direction. The
second is slower and provable; the first is standard and needs care.

## 19:49 the straight-line lower bound is in, and it RETIRES the perpendicular's numbers: they were below it

Any path along the surface is at least as long as the straight line through space, so the straight-line distance between the
two lips is an EXACT lower bound on the intrinsic gap - no geodesic, no scheme, no convergence argument. Measured on the
current build (gap 36.00 declared, cove 2 cells, tube offset -0.75 mm), junction stations excluded:

  LOWER BOUND ring 25%       min 35.40 mm at s=0.05, median 37.82, max 40.81
  LOWER BOUND ring 50%       min 36.55 mm at s=0.05, median 38.69, max 42.70
  LOWER BOUND ring 75%       min 10.11 mm at s=0.65, median 39.26, max 47.74     <- the 10.11 is an artefact, see below
  LOWER BOUND longitudinal   min 34.55 mm at s=0.45, median 35.52, max 36.66

THE LONGITUDINAL'S LOWER BOUND IS 34.55 mm, AND THE PERPENDICULAR WALK READ 33.00 mm ON THE SAME SEAM. A surface path cannot
be shorter than the straight line, so a reading below the lower bound is not an imprecise measurement - it is not a
measurement of a path at all. The perpendicular walk accumulates distance until it leaves a lip BAND, and it can leave on the
near side of the far lip, so its total is shorter than the straight line between the two lips. That retires the whole
perpendicular column, including the "at least 3.75 mm short" sentence: the sentence is now AT MOST 1.45 mm short, on a
quantity that is a bound rather than the gap.

THE 10.11 mm ON RING 75% IS THE BOUND INSTRUMENT'S OWN FAULT AND IT IS THE SAME FAMILY AS THE JUNCTION: the lip candidates
are every lip vertex on the mesh, so at a station where another groove comes near, the nearest lip on one side can belong to
the OTHER groove. The lower bound must take its lip candidates from the seam's own groove, and until it does, that station's
number is a number from the wrong place. It is printed rather than hidden because a bound instrument that can silently pick a
neighbouring feature is exactly how tonight's other three faults happened.

THE THREE FAILED INSTRUMENTS, IN ONE LINE, SO THE FOURTH ATTEMPT STARTS HERE: the perpendicular walk has no minimum in its
family (its ladder was still falling at +-170 deg) and its readings fall below the exact straight-line lower bound, so they
are not paths; the edge-graph geodesic converges to the mesh's direction-quantised metric (17.8 per cent, FLAT under a
245-fold refinement); fast marching is non-monotone on this mesh (under-estimates with exact inputs, 4.400 against 4.472).
Three instruments, three different failures, one quantity. That is a finding about the quantity's measurement, not bad luck.

## 19:51 geo3 is the fourth failed instrument, and the count invariants say it is not a connectivity fault

Barycentric subdivision plus Dijkstra cannot under-estimate, so every error it shows is TOO LONG, and a too-long answer from a
scheme that cannot be too short is a connectivity fault. The three invariants say the graph is sound:

  m=1: faces 800 (expect 800), verts 441, used 441, max faces per edge 2, boundary edges 80
  m=2: faces 3200 (expect 3200), verts 1681, used 1681, max faces per edge 2, boundary edges 160
  m=3: faces 7200 (expect 7200), verts 3721, used 3721, max faces per edge 2, boundary edges 240
  m=4: faces 12800 (expect 12800), verts 6561, used 6561, max faces per edge 2, boundary edges 320

Every face count is m^2 times the original, every vertex is used, no edge is in more than two faces, and the boundary count
grows as 80*m. So the lattice is joined correctly and the fault is elsewhere.

THE OBLIQUE PLANE CONTROL, which is the one that cannot be passed by an existing edge (two points inside triangles, the line
cutting many elements):

  m=1 +1.58 per cent   m=2 +0.00   m=3 +14.51   m=4 +4.71   m=6 -0.00   m=8 +0.41

and the cylinder helix, analytic 18.621 mm: m=1 21.934 (+17.8), m=2 21.934 (+17.8), m=3 28.371 (+52.4), m=4 22.915 (+23.1).

NOT MONOTONE IN m, AND THAT IS THE FAILURE. Subdividing adds directions to the graph but not densely: the lattice's direction
set is fixed by the order, so the metric error OSCILLATES with m instead of falling - the answer is good when the true path
happens to lie along a lattice direction and bad when it does not. That is the same family as geo1 (a graph metric is not the
surface metric), one level finer, and it is why the plane reads 0.00 at m=2 and m=6 and 14.5 per cent at m=3.

FOUR INSTRUMENTS, FOUR FAILURES, ONE QUANTITY:
  the perpendicular walk        no minimum in its family (ladder still falling at +-170 deg), and its readings fall below
                                the exact straight-line floor, so they are not paths at all
  the edge-graph geodesic       converges to the mesh's direction-quantised metric: 17.8 per cent, FLAT over a 245-fold
                                refinement
  fast marching                 non-monotone: under-estimates even with exact inputs (4.400 against 4.472)
  subdivided-graph geodesic     not monotone in the subdivision order: +0.00 to +14.5 per cent on a plane, +52.4 on the
                                cylinder at m=3, with all three count invariants passing
THE SHEET SHIPS ON THE BOUND. The lower bound is exact, already in hand, and nothing waits for a fifth instrument.

## 19:55 the sheet, inspected, and it says which quantity its gaps are

renders/form1/panels_sheet.png, six views at one scale, inspected rather than assumed. Footer, in the LOG's words:

  VERDICT fold-backs PASS | resolution floor PASS | self-intersection PASS | creases scored   h = 4.50 mm, cell = 4.50 mm,
  median edge = 4.49 mm | panelized shell: gap 36.0 mm = 8.00 cells, depth 9.0 mm = 2.00 cells, cove 9.0 mm = 2.00 cells;
  4 seams (3 ring, 1 open)
  GAP: the perpendicular column is RETIRED - its readings fall below the straight-line floor, so they are not paths at all.
  INTRINSIC GAP UNMEASURED: four instruments failed - perpendicular walk (no minimum in its family), edge-graph geodesic
  (direction-quantised), fast marching (non-monotone), subdivided graph (not monotone in order).
  LOWER BOUND, EXACT by straight-line minimum: longitudinal >= 34.55 mm, ring 25% >= 35.40 mm, ring 50% >= 36.55 mm,
  ring 75% >= 10.11 mm. So the longitudinal gap is AT MOST 1.45 mm short of the declared 36.00 mm.

THE FOOTER TOOK TWO ATTEMPTS AND THE FAULT WAS MINE: the first version hand-broke the text with newlines, and the sheet wraps
its footer itself, so the newlines collapsed and the last line was clipped at the canvas edge. Written as one blob and wrapped
by the sheet, all five lines render and none is cut. A caption that is clipped is worse than no caption: it looks complete.

WHAT THE RENDER SHOWS AND WHAT IT CANNOT: the three ring seams and the longitudinal seam are visible on the body in all six
views, and at 0.35 px/mm a 36 mm groove is about 13 px, which is the scale the bands read at. A RENDER ANSWERS WHAT SOMETHING
LOOKS LIKE; it cannot measure a 36 mm gap to a millimetre and nothing here is read off the picture.

## Two laws from the geodesic work, both about controls

AN EXACT ZERO IN A SUBDIVISION LADDER IS NOT EXACTNESS, IT IS AN ALIGNMENT. geo3's oblique plane control read +0.00 per cent
at m=2 and m=6 and +14.51 per cent at m=3. A discretisation that is exact at two orders and fourteen per cent wrong between
them is not converging - at those orders the true path lay along a lattice direction. A CONTROL MUST BE HELD IN THE COORDINATE
SYSTEM THE SCHEME OPERATES IN: holding indices fails on a moving mesh, holding physical positions fails on a moving lattice,
and only the barycentric position inside an element is invariant under refinement. Three layers of one fault tonight, each of
which looked like a fix.

FOUR INSTRUMENTS ON ONE QUANTITY IS ENOUGH TO SAY THE QUANTITY IS BADLY POSED AS STATED. The next person should change the
question - measure the gap at a FIXED STATION along a NAMED DIRECTION - rather than try a fifth scheme.

## And one for the gate, from the skinning agent's measurement

A TIMEOUT BOUND EXPRESSED IN SECONDS IS A BOUND ON THE MACHINE, NOT ON THE TEST. The same core/test_slab1_seam.py took 86 s
alone and more than 180 s under a render load in the same clone: a 2.1x swing. Express the bound as a multiple of a WARM time
measured in the same run, or print the warm time beside it and refuse on the ratio, and make the per-file line say TIMED OUT
rather than RED - a wall-clock refusal and a failed assertion are different facts. A TIMING GATE AND A RENDER MUST NOT RUN AT
THE SAME TIME, or the gate measures the render.

## 19:58 the clipped footer, and the check that catches it: scripts/sheet_fit.py

THE FIRST FOOTER WAS CLIPPED AND MY EYE PASSED IT. The rendered line ended at the right edge with "is AT MO" and the next line
began "short of the declared 36.00 mm" - the headline number of the night, cut off. I looked at the sheet, read "AT MO" as the
end of a line because lines do end, and reported it as complete. AN INSPECTION THAT CAN PASS A CLIPPED FOOTER IS NOT AN
INSPECTION: a look answers "does this look like the thing", never "did every character fit".

THE CAUSE IS ARITHMETIC AND IT IS IN THE SHEET'S OWN WRAP. contact_sheet wraps the footer at (3*cell - 20)/7.2 = 263 characters,
which assumes 7.2 px per character; the font renders this text at about 7.6-8.9 px per character, so a full-width wrapped line
is 1900-2340 px on a 1920 px canvas. Any footer long enough to fill a line can therefore clip, and no footer of mine could fix
that from the call site - the wrap constant belongs to formcheck1, which is not mine to edit.

SO THE CHECK IS MECHANICAL AND IT MEASURES THE PIXELS. scripts/sheet_fit.py walks the bottom band row by row, groups the text
lines and reports the rightmost ink against the canvas:

  before: line 1 ink to x=1919 of 1920 (gap 0) CLIPPED; line 5 ink to x=1919 (gap 0) CLIPPED -> CLIPS THE MARGIN
  after:  3 footer lines, widest ink x=1908 of 1920 (gap 11 px), 1876 (gap 43), 1516 (gap 403) -> FITS

The footer is now: GAP: perpendicular column RETIRED (below the straight-line floor). INTRINSIC GAP UNMEASURED (4 instruments
failed). LOWER BOUND, EXACT: longitudinal >= 34.55 mm = AT MOST 1.45 mm short of 36.00. Three lines, all complete, and the
sentence that matters ends "... short of 36.00." inside the canvas.

WHAT IS STILL TOUCHING THE EDGE, SAID PLAINLY: the per-panel caption row under THREE-QUARTER reaches x=1919. That is the sheet's
own caption (view name, tonal range, fit margin), drawn per cell by formcheck1, not the footer, and it is flush rather than
demonstrably clipped. It is the same 7.2 px/char assumption in a different line, and it is for the builder to fix.

A SHEET THAT WOULD CLIP ITS OWN FOOTER MUST REFUSE TO RENDER. Overflow is arithmetic and it is known before the image is
written; a clipped sheet is a sheet that chose not to check. The check now exists and runs on the artifact.

## 20:05 the floor verdict changed under this sheet: UNPROVEN, not PASS

The instrument changed tonight and this sheet printed the old word. After rebasing onto the builder's formcheck1, the SAME body,
same build, same call returns:

  VERDICT {'fold_backs': 'PASS', 'creases': 'scored', 'resolution_floor': 'UNPROVEN', 'self_intersection': 'PASS', 'note': ''}

so the sheet's verdict line now reads "resolution floor UNPROVEN". A THRESHOLD MUST BE ABOVE TWICE THE SPACING OF THE SEARCH
THAT TESTS IT, or a pair sitting at the threshold falls between two samples and is stepped over by every one of them - a PASS
on that spacing is a statement about the spacing, not about the mesh. This body joins the enumeration as one of the call sites
that printed the old word.

TWO THINGS STILL OWED ON THAT LINE, AND THEY ARE NOT DONE: the threshold and the sample spacing for THIS body are not yet in
the footer - the instrument returns them in the floor dict, not in rep['verdict'], and the sheet needs one more pass to carry
them. Until then the sheet says UNPROVEN without its two numbers, which is the right word and an incomplete line.

THE FOOTER, MEASURED THREE TIMES TONIGHT AND CLIPPED TWICE:
  attempt 1: 6 footer lines, ink to x=1919 of 1920 on lines 1 and 5  -> CLIPS
  attempt 2: 3 footer lines, widest x=1918 (1 px)                    -> CLIPS
  attempt 3: 3 footer lines, widest x=1908 (11 px clear), 1870, 1560 -> FITS
and the current footer carries: BODY named (this panelized envelope only, tube offset -0.75 mm), the exact lower bound
(longitudinal >= 34.55 mm = AT MOST 1.45 mm short of 36.00), and ring 75% marked INVALID rather than printed as a sound number
beside three true ones. A LOWER BOUND THAT IS TOO SMALL IS NOT SAFE: it is a false alarm pointing the opposite way, and it
would have been believed because the three numbers beside it are correct.

## 20:15 FOLD-BACKS ARE ALIGNMENT-DEPENDENT ON THIS BODY, AND THE WORD COMES OFF THE VERDICT LINE

The panelized envelope's fold-back PASS was taken on ONE sampling lattice. Eight phases of the same carved field, lattice
origin moved 0 or half a cell in each axis, h 4.50 mm throughout:

  x-phase 0    000:0  001:0  010:0  011:0     (concave edges 660 / 670 / 706 / 588, chains 25 / 21 / 32 / 17)
  x-phase 1/2  100:22 101:18 110:17 111:21    (concave edges 890 / 790 / 895 / 846, chains 46 / 39 / 51 / 45)

CONTROL: phase 000 on a box padded one cell per axis returns the nominal body exactly - 0 folds, 660 concave edges, 25 chains,
369 dropped. So the padding does nothing and every difference above is the alignment.

THE SPLIT IS ON THE X PHASE ALONE, which is the axis the ring seams are stationed along: a half-cell shift there re-samples
every groove's lips and cove corners differently. Eight distinct fold centroids across the four failing phases, one recurring
(x 750.8 mm, y 50-55, z 168-181) and the rest appearing in some phases and not others. A SURFACE FAULT IS INVARIANT UNDER
RESAMPLING; A SAMPLER FAULT MOVES WITH THE ALIGNMENT. The one-alignment PASS is a statement about the lattice.

THE RECORD is renders/form1/fold_phases.json, keyed to the build signature [h, gap, depth, cove, tube offset] and, per phase,
to the run and log that produced it. The eight phases do not fit one 120 s call, so they are three runs; all three printed
the same six header lines (tube requested/used, h/gap/depth/cove, the four seams with their point counts, the field probe,
the volume and the ray parity), asserted equal before the record was pushed. A count can agree while the membership is wrong:
a record stitched from three runs is a membership question, and the pedigree is the answer to it.

THE SHEET'S VERDICT LINE NOW READS: fold-backs UNPROVEN | resolution floor UNPROVEN | self-intersection PASS | creases scored.
The script redraws the sheet after the instrument's one-alignment word. The footer does NOT restate it: the clause that did
was 15 characters past the margin (1908 px, 11 clear without it; 1914, 5 with it), and a footer that repeats the verdict line
buys nothing. The four counts live in the record and here.

## 20:18 THREE LAWS OUT OF THIS, EACH ONE EARNED TONIGHT

1. "CREASES SCORED" NEEDS ITS RANGE. 588 to 706 without folds, 790 to 895 with them, chains 17 to 51 - quoted as a range with
   the phases named, or it will be read as a fixed number. A population that moves 21 per cent with the alignment is a
   property of the body AND the lattice, not of the body.

2. THE WORD THAT KEEPS BEING WRONG IS THE ONE THAT SUMMARISES. PASS, FAIL, watertight, scored, flat - each died because it
   summarised a population of measurements in one word, and the population moved when the sampling moved. The numbers
   survived; the words did not. Five bodies now.

3. THE WINDOW LAW. An eight-phase sweep does not fit one 120 s call, so it became three runs and a stitched record; a footer
   fix is 70 s render plus 75 s pins plus 24 s gate plus a push, which is four windows for one line of text; and the fix that
   made the footer clip was a sentence nobody needed, because the verdict line already said it. EVERY TIME THE WORK WAS RIGHT
   AND THE UNIT WAS WRONG: the measurement was a whole-body sweep, the unit was one call; the edit was one clause, the unit
   was a render, a fit check, a pin set, a gate and a push. Size the unit to the work before starting it.

## 20:24 THE FOOTER NOW CHECKS ITSELF, IN PIXELS, IN THE SHEET'S OWN FONT

Three renders went into one line of text, and the reason is worth more than the fix: the sheet wraps its footer on a
CHARACTER count (263 chars, an assumed 7.2 px per character) while the footer is DRAWN at 14 px, where ordinary words run
about 7.28 px per character. So a greedy line can end five pixels past the margin, and it did: x=1914 of 1920, twice, with
the middle line filled to the limit while the third line had 359 px of slack.

Two fit checks were wrong before one was right, and each was wrong in a way worth naming:
  - measured at 13 px it read 1770 px where the sheet drew 1914. A FIT CHECK IN THE WRONG FONT IS A FIT CHECK OF ANOTHER LINE.
  - at 14 px it read 1907 where the ink landed at 1914. getlength UNDERSTATES THE INK by about seven pixels, so the limit
    for a getlength is about seven below the pixel limit the render actually accepts (1908 of ink passed, 1914 clipped).

The check now lives in scripts/form1_panels.py before the sheet is drawn: it wraps with the sheet's own width, measures every
line in the sheet's own footer font, and trims a stated list of clauses in a stated order until the widest line fits, printing
each trim. If no trim closes the gap it REFUSES to render. Tonight it trimmed three: the parenthetical on ring 75%, the word
"panelized" in the BODY line, and "panelized shell:" to "gap". Measured after: FITS, widest footer line x=1895 of 1920, 24 px
clear, third line 1099.

THE TRIM ORDER WAS WRONG ON THE FIRST PASS AND THE SHEET SHOWED IT. Cutting in list order removed ring 75%'s parenthetical -
the only text on the sheet that says WHY that number is off - while the sentence-labelling prefix "panelized shell:" survived.
A verdict word with its reason trimmed away is the exact failure this sheet was built to avoid, so the order now goes
LAST-CLASS-FIRST: prefixes and duplicates of the title go before anything that carries a reason. Re-run: one trim fires
("panelized shell:" -> "gap"), the parenthetical stays, FITS at x=1895 with 24 px clear.

AND THE FIRST FIX WAS A SENTENCE NOBODY NEEDED. The footer repeated the verdict line in a longer form ("FOLD-BACKS UNPROVEN:
0/0/0/0 vs 22/18/17/21...") on a sheet whose verdict line already says "fold-backs UNPROVEN". Cutting it was the right first
move and I went the other way: shortened it, which moved the wrap and clipped again.

## 03:05 FORM1 IS A LIBRARY AGAIN: A MODULE WITH EIGHT CONSUMERS WAS REPLACED BY A SCRIPT AND NOTHING NOTICED

Commit 1acaf8c (00:26 tonight) replaced core/form1.py - 182 lines defining Mass, Key, modes_from_radius, radius and bump -
with a 63-line print script that defines no names at all. The diff is -182 +63. Every consumer then failed at import:
form2, form1_freeform, form1_helix, form1_offset, form2_envelope, probe_freeform_crossings, test_form2, and scenes/capital.py
(which imports fine but dies at its first F.modes_from_radius). My own panelization chain imports form2_envelope, so it was
dead too.

THE CAUSE IS THE GATE, AND IT IS WORTH SAYING IN THESE WORDS: the one test that would have failed on the import was outside
the gate. core/test_form1.py and core/test_form2.py were not in scripts/pins.txt, so a library with eight consumers was
replaced by a script and nothing in the suite noticed for two and a half hours.

TWO INDEPENDENT INSTRUMENTS FOUND IT WITHIN AN HOUR, NEITHER OF THEM THE TEST SUITE: a repo-wide static scene-reference check,
written by another agent for another reason, flagged the capital reading form1 as a module of names while form1 defined none;
and I found it by importing every consumer after being asked a one-line question about the capital. That is the argument for
keeping the scene-reference check as a pin: it caught what the test suite could not, because the test suite was not running.

THE FIX, byte for byte: core/form1.py is restored from 1acaf8c^ (the pre-image, not 1ad61e2 - the library grew between those
two commits). The print script is not deleted: it moves to scripts/form1_candidates.py with a header saying where it came from
and that it defines nothing, because it is the ridge agent's work and it gets a home.

## 03:12 THE PRE-IMAGE CHECK, AND WHY THE OBVIOUS INSTRUCTION WAS WRONG

The instruction was to restore from 1ad61e2, the commit that built the Mass/Key library. THE FILE HAD GROWN SINCE. core/form1.py
was 134 lines at 1ad61e2 and 182 lines at 1acaf8c^, the commit immediately before the overwrite, and the diff that broke it was
-182 +63. Following the instruction as written would have restored a 48-line-older version and quietly deleted 48 lines of
someone else's later work on the same file - and it would have looked like a clean restore, because the five names would all
have been present. NEW LAW: A RESTORE IS FROM THE PRE-IMAGE OF THE CHANGE THAT BROKE IT, NEVER FROM THE COMMIT THAT LAST LOOKED
LIKE THE THING YOU REMEMBER. The pre-image is the only version whose absence is the fault.

## 03:12 OPEN, DATED, AND NOT TO BE CARRIED AS MEMORY: core/test_form1.py:127

  assert rep['verdict']['resolution_floor'] == 'PASS', (nm, rep['sheets'])

Raised 2026-12-05 03:10. The instrument's vocabulary changed tonight: resolution_floor returns UNPROVEN when the threshold is not
above twice the sample spacing, and PASS otherwise. An assertion pinned to the word PASS is an assertion about the vocabulary,
not about the mesh - the same fault as the stored-report assertion beside it. THE FIX: call the instrument on a fixture body and
assert on what comes back TOGETHER WITH the threshold and the spacing it was decided on, so the test fails when the decision
changes and says which two numbers made it. It is not in scripts/pins.txt until it has been seen green: A PIN NOBODY HAS SEEN
PASS IS A RED LIGHT WITH A STORY ATTACHED.

AND IT IS NOT PINNED FOR A SECOND REASON THAT IS NOT ABOUT THIS LINE: it takes 55 to 92 s, and once over 180 s tonight. A pin
that slow cannot live in a gate three agents share. The fix is to make it fast or to pin the cheap part, not to pin it as it is.
The break it would have caught is caught in under a second by the toolbox agent's check that refuses a commit removing a name
something imports - that is the fast path and it is in flight.

## 10:10 core/test_form1.py:127 - WHAT IT WAS DOING WRONG, AND THE CONTROL THAT MAKES IT A TEST

IN ONE SENTENCE: it asserted a verdict WORD for a decision the test never looked at - the resolution floor is decided by
comparing its threshold against its own sample spacing, and an assertion on "PASS" cannot tell "there is no thin wall here"
from "this search could not have seen one", so on 2026-12-04 when the instrument learned to say UNPROVEN for the second case
the test would have failed on a body that had not changed, and read as a mesh regression.

WHAT IT DOES NOW: it asserts the decision, branch by branch, and carries both numbers in the failure message -
not_meaningful -> PASS, pairs found -> FAIL with min_separation under the threshold, threshold above twice the spacing ->
PASS, otherwise UNPROVEN. The two fixture bodies land at threshold 6.007 mm against spacing 2.982 mm (keeled) and 6.010
against 2.856 (unkeeled), so the keeled body clears the two-sample condition by 0.043 mm - it was one vocabulary change away
from being read as a failure, which is exactly the fault.

AND THE CONTROL, WITHOUT WHICH THE ASSERTION ABOVE TESTS NOTHING: the same mesh, same threshold, sampled at n = 2000 so the
spacing is 23.099 mm against a 6.007 mm threshold, must answer UNPROVEN. It does. THIS ASSERTION FAILS ON THE INSTRUMENT AS IT
STOOD BEFORE 9708126, because that instrument had only PASS and FAIL and returned PASS for exactly this case - the word did not
exist in the file. That is the only reason to believe the test tests anything.

WHY IT COULD NOT BE PINNED BEFORE: 105 s of the file's 114 s was mA.mesh(h=0.006, k=0.01) - one mesh build. Every instrument
check on it is seconds. So the mesh is a FIXTURE now: renders/form1/keeled.npz and unkeeled.npz, both already committed, loaded
when current and REBUILT when not, keyed on the sha256 of core/form1.py, the sha256 of this test file and (h, k), with the
npz's own V hash checked so a hand-edited file cannot pass as the one the meta names - the pattern renders/form1/freeform.npz
already uses. The file now runs in 29 s and joins scripts/pins.txt.
NOTE ON THE FIXTURES' PEDIGREE: the two npz files were built before the meta existed (keeled at 10:07 today, unkeeled at 16:07
yesterday), from the same library content - form1.py was restored byte for byte from 1acaf8c^ at 03:02 - and masses() has not
changed. The meta's V hashes prove the files are the ones named. Delete renders/form1/keeled.meta.json and the pair rebuilds
from scratch in about 3.5 minutes if anyone wants that proof instead of this one.

## 10:18 THREE THINGS THE PIN GATE FOUND IN test_form1 THAT I DID NOT

1. A BRANCHED ASSERTION IS A CHECK SITE THAT NEVER RUNS. The decision table written as if/elif with an assert in each branch left
   three of four sites unexecuted on any one body, and "a pin whose checks did not all execute is not a pin". Rewritten as ONE
   expression with four outcomes, so every site runs on every body and the failure message still carries the threshold, the
   spacing and the expected word.
2. KEYING THE FIXTURE ON THIS FILE'S OWN SHA WAS WRONG, AND COST 3.5 MINUTES TO PROVE IT. Editing a comment invalidated both
   meshes and started a full rebuild that I then killed at the window. The key now covers what determines the fixture - the
   library, the source of masses() and the constants it closes over, and (h, k) - and stops there.
3. check_phase_blend_collapse HAD NEVER RUN. It was defined and never called from main(), so the assertion behind the whole
   representation choice (blend (amplitude, phase) linearly and a fading feature collapses) was dead coverage in its own test
   file. Now called. It is worse than the docstring says: the phase blend gives -0.363 at the midpoint where the coefficient
   blend gives 0.275, the correct half keel - the feature does not fade to 53%, it INVERTS.

## 10:28 THE FULL PIN SET, ALL EIGHT GROUPS, ON dfa87ae

Every group in its own call: `python3 scripts/pins.py --check --group N --of 8`, N = 1..8, on the pushed tree, against the 55 live
entries in scripts/pins.txt. SEVEN OF EIGHT GROUPS ALL OK. One red, and it is a real one, in another lane.

      1/8   2 files     5 assertions   0 unexecuted
      2/8   2 files    37               0
      3/8   6 files    67               0
      4/8   8 files    67   (+ 24 from a pin served from cache, every input byte-identical)
      5/8   9 files   114               0
      6/8   RED: scripts/check_pins_coverage.py - "1 test file(s) no gate can run: core/test_bool1_nudge_gate.py"
            plus 5 green files, 61 assertions
      7/8   6 files    49   (+ 10 cached)
      8/8   9 files   108   (+ 54 cached)

508 assertions executed across the eight groups. Every group that printed a summary reported 0 files with unexecuted sites (seven
did; group 6's summary is replaced by its red line), and group 6's five green files each printed 0 of their check sites never run.
The one sub-pin that shows fewer executed sites than it has - core/test_slab1_seam.py::c, 1 of 2 - is by design: the file has two
`assert` statements and a phase selects which configurations reach them, so phase c reaches one and the other two phases reach the
other. pins.py holds that mapping at line 882 (STUDIO_SEAM_PHASE, a/b/c), which is what makes three phase items one pin.

THE RED IS THE COVERAGE CHECK DOING ITS JOB, not a broken pin. core/test_bool1_nudge_gate.py was committed in c38cb05 and its path
appears nowhere in pins.txt, so no gate would ever have run it - the exact defect check_pins_coverage.py was written to catch, by
the same reasoning as the split_loop file in its own docstring. It is not in expected_red.txt either, so the gate refuses the push.
The fix is one live line in pins.txt, or one commented line carrying the reason. That line belongs to the lane that wrote the file,
not to this one; reported to the parent with the commit that introduced it.

## 10:30 DOES ANYTHING CHOOSE THE PHASE BLEND: NO. EVERY PLACE (AMPLITUDE, PHASE) SURVIVES IS A BASELINE OR A CONTROL.

Searched every .py in core/ and scripts/ for a linear blend of amplitude and phase, and for anything that selects between that and a
coefficient blend. Five places hold the representation; none is a production path, and no flag selects it.

  core/form1.py     modes(u) blends (a0, C, S) linearly; outline() turns each coefficient pair by k * roll and derives the polygon
                    from the coefficients. mesh() hands the kernel shape=self.outline, a CALLABLE, so core41's own key
                    interpolation never sees a form1 section.
  core/core41.py    _interp_keys PCHIPs outline POINTS. That is row A of scripts/blend_roll_test.py, not a phase blend, and form1
                    does not use it.
  core/keys1.py     linear / pchip / cubic2 on outline values by name, with the jumps printed. No phase.
  scripts/blend_roll_test.py   blend_modes() is the (amplitude, phase) blend, kept as the measured baseline row B. Imported by
                    nothing; cited by form1.py and docs/FORM_AUTHORING.md as the reason for the representation that was chosen.
  core/test_form1.py  check_phase_blend_collapse() is the control, and it now runs (10:18).

So the inverted blend is not live code. It is a property of the representation, and the module that avoided it states why in its
docstring. What is left to do with it is the opposite of removing it: keep the control that shows it inverting, so the next person
who proposes (amplitude, phase) is answered with a number.

## 10:35 THE SHEETS ARE REPRODUCIBLE, AND THE ONE LINE THAT IS NOT IS THE PROVENANCE STAMP

The two fixture sheets showed as modified after the verification run. A pixel diff against the committed bytes puts the whole
difference in one 14 px line at the foot: "@ae46cbe-dirty" became "@dfa87ae-dirty". Every number, the verdict line and the
footer's fit are identical, so a re-render reproduces the sheet except for the commit it names - the one line that must change when
the tree does. Committed with this entry.

## 10:44 CORRECTION TO 10:28, AND THE REASON A CHUNKED SWEEP CANNOT BE TRUSTED WITHOUT A UNION

Two corrections to the entry above, both found by checking it rather than by anything failing.

1. "group 6: 5 green files, 61 assertions" was a TAIL ARTIFACT. I had read that group through `tail -9`; the group holds more
   files than the tail showed. The counts in that table are right for the groups whose ALL OK line printed and unreliable for
   group 6, whose summary never printed because it went red. A count read off a truncated listing is not a count.

2. `pins.py --group N --of 8` IS NOT A PARTITION, AND THAT IS THE REAL FINDING OF THE RUN. The split is cost-balanced
   (split_plan) and the cost table is rewritten as pins are recorded, so the membership of "group 6" changes between two
   invocations minutes apart: the first pass put cutconform1, multires2, cellalign and slab1_seam::c in it, a later pass put
   check_face_csr, multires3, rail_arc, ssi1, subdiv1, ring_at and precond1 there, and the coverage pin landed in group 6, then
   group 8, then groups 3 and 5. A first sweep of all eight groups returned 7 ALL OK and one red and had covered 40 of the 55
   files in pins.txt; the other 15 were not skipped by the gate, they were never selected in that pass. Full coverage came only
   from taking the UNION of file names across three sweeps (30 group invocations) and diffing it against `pins.py --list`.

   So what the gate can honestly say is "the group I ran is green", never "the set is green". A chunked sweep without a union
   check is a report about whichever files happened to land in the chunk, and it reads exactly like a report about the set. That
   is the same fault as a counter that reports zero of zero, one level up: the number is real, the body it describes is not the
   one the reader thinks.

3. THE SET, FINALLY, ON dfa87ae: 54 of the 55 files in pins.txt green, one red, and every CHECK line in every completed group
   read "0 of N check site(s) NEVER RAN". The red is scripts/check_pins_coverage.py naming core/test_bool1_nudge_gate.py
   (committed in c38cb05, in pins.txt nowhere, in expected_red.txt nowhere), which is the coverage check doing its job, and the
   line that fixes it belongs to the bool1 lane. The set is 348 s over 58 pins; no single 119 s window runs it, which is why the
   planner says the bound applies per group and why the union check is not optional.

## 10:46 THE STANDARD FOR A CHUNKED SWEEP, AND TWO LINES NOBODY HAD EXECUTED

1. HOW TO SAY THE SET IS GREEN, from here on, in any lane:
   take the UNION of file names across every sweep, DIFF it against `pins.py --list`, and only then say the set is green. A
   single sweep says "the group I ran is green". Because the split is cost-balanced and the costs are rewritten as pins are
   recorded, a partition whose members change between calls cannot be swept, only sampled - and a sample wears the word sweep
   perfectly well, which is why the union check is the only thing that tells the two apart. On this tree the union of three
   sweeps (30 group invocations) was 54 of 55 files green and one red; the first sweep alone was 40 of 55, and it read as a
   complete result.

2. A COMMITTED SHEET CAN NEVER MATCH A GATE RUN. The sheet's footer carries the HEAD hash it was drawn at, so every commit
   changes the pixels of its own footer and the next verification run re-dirties the tracked file: the tree is permanently dirty
   and the sheet gets re-committed forever (80b7737 did exactly this). The fix is not to commit harder. The gate must render to an
   UNTRACKED path and check the render's measured properties - the numbers, the verdict line - while the committed sheet stays a
   deliverable regenerated at deliberate points, not on every run. Until that lands, a run that re-renders a tracked sheet will
   show it as modified and it should be left alone.

3. formcheck.py:49, THE LINE NOBODY HAD RUN, now run: `python3 scripts/formcheck.py renders/form1/keeled.npz --name keeled`,
   13.2 s, exit 0. What it actually says:
       VERDICT   fold-backs: PASS   |   resolution floor: PASS   |   self-intersection: PASS   |   creases: scored
   and the number behind that word, from the report json: threshold 6.0070 mm, median edge 6.0070 mm (factor 1.0), sample
   spacing 2.982 mm, n_pairs 0, min_separation None. So the floor is a PASS by the thr > 2 x spacing arm - 6.0070 against
   5.9640 - AND IT CLEARS THE TWO-SAMPLE CONDITION BY 0.043 mm. A body one per cent coarser, or a sample spacing one per cent
   finer, turns the same word into UNPROVEN. The text report prints the word and never the margin, so the line reads as a clean
   pass where the arithmetic says "pass by four hundredths of a millimetre". That is the stale floor line: not a wrong verdict,
   a verdict printed without the quantity that decides it.

## 11:11 THE CEILING WAS AN ADMISSION RULE FOR A GATE THAT NO LONGER RUNS AS ONE UNIT

The toolbox lane saw the gate print "REFUSED BY THE CEILING: 270 s of pins at minimum observed cost against admission limit
208 s" and then run the units anyway and go green. The question worth asking is not whether the greens are suspect. It is whether
anything ever consumed that refusal. Nothing did.

WHAT IT IS: pins.py `_ceiling()` (line 369) is a wall-clock budget for the WHOLE SET, 260 s by default, admission limit 208 s at a
20 per cent margin, overridable by STUDIO_GATE_CEILING. Its docstring is explicit that it is an admission rule on the set, not a
safety stop on a run, and that the answer to a set that is over is to cut work or split the gate rather than raise the ceiling.

WHAT WAS WRONG: `ceiling_check` is called in exactly one place, line 1208, inside the branch that plans the whole set. The grouped
path never consults it; its guard is a different one, `_bound()` and the inner 118 s window. So the refusal was computed by the
planner and thrown away by the runner. THE SET-WIDE BUDGET WAS MET BY SPLITTING THE GATE INTO UNITS, AND THE CHECK THAT ENFORCED
THE BUDGET WAS NEVER UPDATED TO THE SPLIT ARCHITECTURE. That is the history, and it is why the line fired on every run and bound
nothing.

THE CONTROL, same tree, same minute, one variable at a time:
  STUDIO_GATE_CEILING=100 pins.py --plan                 -> exit 8, "REFUSED BY THE CEILING ..."   (before the change)
  STUDIO_GATE_CEILING=100 pins.py --check --group 1 --of 8 -> exit 0, ALL OK, 8 files, 57 assertions, that string ZERO times
  STUDIO_WINDOW=40      pins.py --check --group 1 --of 8 -> exit 8, "REFUSED BY THE WINDOW: unit 1 of 8 is estimated at ~44 s
                                                            against the 32 s inner window"

WHAT CHANGED: the set-wide line no longer calls itself a refusal. It prints "OVER THE SET BUDGET" on every run, says in the same
breath that the set is split so it does not have to fit one window, that the split is how it fits, and that the binding constraint
is the PER-UNIT window. ceiling_check returns 0 always, and its docstring carries the history so the next reader does not
re-invent the refusal. The number stays loud: a budget you can see and cannot silently exceed is worth more than a refusal nobody
consumes.

THE GENERAL RULE, and it is the same family as the counter that reports zero of zero: A REFUSAL PRINTED BY A PATH WHOSE EXIT CODE
NOBODY CONSUMES IS NOT A REFUSAL, IT IS A SENTENCE. If a check is meant to stop something, the thing that stops must be the thing
that reads its answer; otherwise it is decoration with an exit code.
