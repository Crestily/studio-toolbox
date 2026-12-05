
## Duplicate faces and folds on the 120 m tower, with the tolerance that produced the count

Measured on the merged body in exports/twr1_mesh_cut.npz (180 078 verts, 360 154 faces, one body after the boolean,
written by scenes/exp_cut_twr1.py which reopens and counts its own file): median edge of THIS mesh 0.4101 m, edge length
p1 0.0323 m and p99 1.6044 m. The wide edge range is why the tolerance has to be stated.

  tolerance 0.5 per cent of the median edge (0.0021 m):  0 duplicate faces of 360 154
  tolerance 2.0 per cent of the median edge (0.0082 m):  2 duplicate faces of 360 154 (0.0006 per cent)
  tolerance 10.0 per cent of the median edge (0.0410 m): 2 duplicate faces of 360 154

So the count is 2, and it is stable from 2 to 10 per cent, which is what makes it a real pair rather than a hash
artefact: a hash cell shared by two slivers shows up at a loose tolerance and disappears at a tight one, and this one
does not. The pair sits at (-3.531, -11.718, 33.600) m, faces 360 144 and 360 149 - the z = 33.600 plane, which is the
soffit of the opening, i.e. the top edge of the recess where the cutter's top face meets the wall it was cut from.
At 0.5 per cent it is not detected, so the pair's separation is between 0.0021 and 0.0082 m.

Topology of the same body: closed True, manifold True, boundary edges 0, non-manifold edges 0, flipped edges 0, volume
84 819.48 m3. So the 2 duplicates do not tear the mesh: they are a zero-thickness fold inside a closed, manifold body,
which is why nothing downstream has ever failed on them.

THE CAVEAT THAT MAKES THE NUMBER COMPARABLE TO NOTHING ELSE: the detector hashes vertices into cells of tol_factor x the
tested mesh's own median edge, so this count is on the merged body and is not comparable to a count per drum (each drum
has its own median edge), and it is not comparable to a count on the same tower at another sampling density. Any quoted
duplicate count from this repo must carry its tolerance and its mesh. The count at 0.5 per cent is 0 and the count at
2 per cent is 2, and both are true statements about the same mesh.

### Law: stability across tolerances is what separates a property of the mesh from a property of the tolerance

A relative tolerance makes a duplicate count a function of the population it is measured on, because the cell is a
fraction of the tested mesh's own median edge. So a count quoted without its tolerance is not a number about the mesh.
The test that turns it into one is to sweep the tolerance: a real pair stays counted from a loose cell down to a tight
one and only disappears when the cell falls below the pair's own separation (here 2 faces at 2 and at 10 per cent, 0 at
0.5 per cent, so the pair's separation lies between 2.1 and 8.2 mm); a hash artefact appears at a loose tolerance and
vanishes as the cell tightens. The first law says the number can move with the tolerance; this one says how to tell
whether it moved because the mesh has a defect or because the cell found a neighbour that is not one.

### Law: a step measured across a fixed height interval on a tapered body is a step plus the taper over that interval

The terrace step was reported as -1.95 / -2.01 / -2.28 m against 2.20 declared by comparing the mean radius at z-5 with z+5.
On a body that tapers at 0.038 m/m, five metres of taper inside each drum is 0.38 m added to the step, and the probe that
produced it looked entirely reasonable - two samples either side of the feature, difference taken, compared to the
declared value. Measuring each drum's own trend line from its mid-heights and extrapolating to the terrace plane gives
-1.63 / -2.03 / -1.95 m, and the taper accounts for most of the shortfall (a drum ends at 95 per cent of its radius, which
subtracts 0.73 / 0.62 / 0.51 m), leaving 0.16 to 0.45 m unexplained with the largest on the second drum.
Two rules follow. A step is a discontinuity: measure it by extrapolating the two trend lines to the plane, never by
differencing two samples a fixed distance apart. And a residual quoted as a range must contain the largest measured
residual - 0.1 to 0.2 m was a narrower range than the numbers supported.

### The detail elevation is blocked on the coverage path, not on a missing face mode

Corrected after looking at the numbers rather than the picture. The failed detail render came back with splat radius
median 4.0 px, p95 4.0, max 5.0 - a radius that is essentially CONSTANT - in a 900 px frame covering 4.2 m, where the
point spacing at SPS 0.10 is about 21 px. A 4 px splat cannot fill a 21 px gap whatever the coverage does, so the failure
is a CAP, not a redistribution. The cap is correct in the regime it was written for (at low px/m an unbounded splat
swallows thin features - the 2.1x and 5.0x widening on the footer) and wrong in this one, where the cloud is sparse and
the splat has to grow to meet it.
The fix is the renderer's coverage path, which assigns each point its own CELL AREA instead of a fixed disc, so at 21 px
spacing each point covers 21 x 21 px and the surface fills; it was measured to conserve area to about 1 per cent with the
interior at 1.0000 on flat surfaces at any angle. It is not on yet. So the detail elevation is BLOCKED ON THE COVERAGE
PATH and it is the first render to run after that switch, because a sparse cloud at high zoom is where a cell-area splat
and a capped disc differ most and the subject is real.

### The sill/soffit split is the wall, and the grouping was hiding it

Sill 1.5701 m2 against soffit 1.3069 m2 for two faces geometry calls identical. Plan-projected areas are the SAME as the
3D areas on both (1.5701 and 1.3069), and both have a tangent extent of 2.4001 m, so the opening IS the 2.400 m wide box
the rest of the figure claims and the asymmetry is not a projection effect.
The grouping was the first fault: with only the 0.75 normal test, the sill group held faces at z 32.4000 to 33.6000 -
1.2000 m of height inside a group that should be one plane. Filtering by height as well (sill z < 32.45, soffit z > 33.55)
leaves 11 and 34 faces and the areas do not change, so the extra faces were small.
What remains, and it is the answer: the sill reaches 0.6706 m into the wall and the soffit 0.5589 m, a difference of
0.1117 m, against the 0.109 m predicted from the wall's outer surface being further out at sill height than at soffit
height (measured 0.1328 m over 1.40 m of height). Areas 1.5701 / 1.3069 = 1.2014 and depths 0.6706 / 0.5589 = 1.1999 -
the same ratio, which is the closure. The split measures the wall, to 2.7 mm against a prediction made from a different
instrument.

### The detail elevation has no window in it because the render build has no openings

Three renders aimed with the probe's mouth (p56 at 3 deg, p57 at 12 deg, p58 at 30 deg) all came back as wall with floor
bands and no opening. The camera was not the only fault, and the sampler was not the fault at all.
The detail view's field of view is in DEGREES, not radians: at fov 4.0 from 2400 m the frame is 167 m wide, so the earlier
DFOV=0.12 was a 5.9 cm window at 17 280 px/m. That is why the p53 detail was a field of dots: it was a 6 cm frame.
Then the measurement: the render build's own meshes have no sill and no soffit anywhere.
  stone 381 600 faces, 15 322.9 m2: 12 000 horizontal faces, 3 600 down-facing, and every down-facing face is at z = 0
        or z = 119.5-120.3 - the base and the roof. Nothing faces down between them.
  frame 297 600 faces: down-facing faces at z 3.6, 7.4, 11.1, 14.9, 18.6, 22.4 - the floor slab undersides, every 3.75 m.
  slab 28 800 faces: down-facing at 29.4, 59.4, 89.5 - the three terrace slabs.
A recess must have an up-facing sill and a down-facing soffit 1.2 m apart. There is no such pair in the render build at any
height. The openings exist only under CUT=1, which calls _cut_openings(); the render path never does.
So every elevation produced so far - p51 four views, p52 sheet, p53 detail - is a windowless shell. The openings were
developed, measured and drawn from the CUT build only, and the render was never given them.

The reveal figure now prints TWO depths with two names: area / 2.4001 (0.654 / 0.545 m) and the vertex span across the wall
normal (0.671 / 0.559 m). The 2.5 per cent disagreement between the figure and the message was these two quantities: the
message quoted the span, the figure the mean depth. With one definition the mechanism is tighter, not looser: mean depths
0.6542 / 0.5445 differ by 0.1097 m against 0.109 m predicted from the wall's slope (0.7 mm), and the area ratio 1.2014
matches the depth ratio 1.2013.

### The cut is in the build now, and the build's opening count is ONE

The cut is no longer behind a render flag: _cut_openings() runs on every build (NOCUT=1 is the debug escape and prints
that the mesh is not the object the measurements describe). A render-time option made the picture and the measurement two
different objects, which is what produced three passes of windowless elevations beside a measured window.
What the build then reports: one opening 2.40 x 1.20 m at z=33.00, module 3.00 m, pier 0.60 m, flat run deviation 0.00
deg, tris 360 154, closed, manifold, 0 boundary, 0 non-manifold, volume 84 821.21 -> 84 819.48 (drop 1.730 m3), reveal
depth 0.60 / 0.60 / 0.60 / 0.61 at the four inset points.
ONE opening, because _cut_openings() cuts exactly one - it is the instrument for developing and measuring the window, not
a distribution. So the build's down-facing faces inside the body are 34 faces, 1.31 m2, all at z = 33.6: one soffit. The
130 design openings and the 88 cutter placements are the layout builder's file, not this one.

### The 5.9 cm explanation was wrong, and here is the right one

The detail view's field of view is in degrees - fov 4.0 from 2400 m is 167.6 m of frame, which is how the orthographic set
is built. But 0.12 deg at 2400 m is 5.03 m, not 5.9 cm: the 5.9 cm came from computing the same fov at the NEW 40 m camera
distance, which is 60 times nearer. The old detail camera stood at 2400 m, so the p53 frame was 5.03 m wide at 159 px/m,
and the dots were the metre-spaced point set (0.33 m pitch = 52 px) with 11 px splats - the sampler, not the frame. A
plausible cause with arithmetic that does not reproduce is how a false law gets written; this one did not reproduce.

### The serrated rim is the coverage path, and the old path cannot be its control

Main's test - render the same view on the old path and see whether the serration vanishes - cannot be run at this
magnification: the old path produces 145 240 points at this zoom with a median splat of 8.5 px and 92.7 per cent of
points wider than 4 px, so p63 is a field of coins and resolves no edge at all. A control that cannot resolve the feature
is not a control.
What settles it is the mesh plus the crop: the soffit's own rim sits at z 33.6000-33.6012, a 1.2 mm spread over 2.4 m of
width, which at the 229 px/m of p61 is 0.27 px. A rim straight to a quarter of a pixel cannot produce a dotted edge. The
full-size crop of the soffit edge (_edge_ss2.png) shows one-pixel dots along the rim, which is what a 1 px splat does to a
rim that is not axis-aligned. So the rim is the coverage path's, the mesh is clean, and the file to open is the renderer's.

### Framing

p64 is the same view with a 3.4 m frame and the target lifted to z=33.15: the opening, both jambs, the wall above and
below, and the floor band above all inside the frame. That is the acceptance view for the coverage path.

### The bright rim is a band, and the rim carries two defects from two owners

The pixel check was read wrong the first time: the peaks at image x about 140 and x about 300-440 are a 140 px RANGE, not
two points, so what is there is a bright BAND along the sill's lower edge, brightest in two places. The thing to explain is
why the band is brighter at two places, not why a 5 px face is too small for a 30 px patch.
ONE SENTENCE FOR THE FILE: the rim carries two independent defects from two owners at the same line of pixels - the
renderer's dotted rim (a 1 px splat on an oblique edge) and the build's bright rim (a blended normal crossing the key
light) - and fixing either leaves the edge still wrong, so a later pass must not go looking in the other file.

### How general the blended-normal defect is

Every face in the cut build whose three vertex normals span more than 20 degrees (scenes/probe_sharp_twr1.py):
  over 20 deg: 10 159 of 360 154 faces, 2.821 per cent, 391.41 m2 of 13 806.8 (2.835 per cent)
  over 40 deg:  9 735 faces, 328.07 m2
  over 60 deg:  6 883 faces, 206.42 m2
  over 80 deg:  1 105 faces, 44.76 m2
The flagged faces' median edge is 0.3462 m against the build's 0.3601 m, so they are not slivers - they are ordinary faces
that happen to span an edge. They sit at z deciles 0, 30, 60, 90 and 120 (1200 to 2535 faces each), which is the terrace
and floor band levels, and they are spread evenly round the azimuths. So this is not a corner artefact at the window: it is
2.8 per cent of the whole surface, concentrated where a horizontal band meets a vertical wall, and the window corner is
only where the key light made it visible.

### Crease split: the defect is addressed, and the picture went flat

_split_creases() in twr1.py: one vertex copy per cluster of faces whose normals agree within CREASE (default 30 deg), so a
face carries the normal of its own plane. The surface is untouched - no vertex moves, no face is added - and the export
still writes MESHES_TRUE, the unsplit measured mesh. SPLIT=0 turns it off and says so.
  stone 190 880 -> 206 593 verts, faces 381 754 -> 381 754
  frame 148 800 -> 297 600 verts (every vertex duplicated: the frame is all 90 deg edges, so it is now flat shaded)
  slab   14 400 ->  28 800 verts, same
p66 is p64's exact view with the split. The sill band's median falls 175 -> 139, p99 225 -> 209, max 232 -> 230. So the
bright band was the blended normals and it is gone, but the whole picture is FLATTER and darker than before: the wall
reads about 140 where it read 175. That is consistent with the wall's own 24 facets (15 deg apart, under the threshold)
having been shaded with slightly averaged normals that tilted toward the key light, and it needs checking rather than
calling a fix: an over-split and a correct split look the same in a single image.
Next: run CREASE=45 and CREASE=20 on the same view, and report the wall's per-facet normal spread, so the threshold is
chosen from a measurement rather than from this picture.

### The crease threshold is decided by the geometry, and it is not the cause of the flattening

Dihedral angles across every interior edge of the cut build (scenes/probe_crease_twr1.py, 540 231 paired edges):
    0-2 deg 521 338 | 2-5 13 417 | 5-10 190 | 10-15 414 | 15-20 0 | 20-25 0 | 25-30 0 | 30-40 2 | 40-60 66 | 60-80 3 037 | 80-90 1 344
There is NOTHING between 15 and 30 degrees, so the threshold is insensitive: 20, 30 and 45 degrees give 4 872, 4 872 and
4 870 creases. 30 stays, and the flattening in p66 cannot be an over-split.
The wall's own joints: horizontal-normal edges have a median dihedral of 0.48 deg, p90 1.09, max 6.09 - the outer surface is
SMOOTH, not 24 facets 15 deg apart. So the split does not touch the wall at all, and the wall's 175 -> 140 fall in p66 has
another cause that is not yet found. That is the open question, not the threshold.

### The flattening was my measurement region, not the render

p64's 175 and p66's 139 were the SAME rows measuring different things: in p64 the sill's front edge was a wide bright
band because its normals were blends, so the median of rows 435-475 was the band; in p66 those rows are the wall and the
sill is a single bright row. Profiles across the sill's front edge in p66:
  x=250: ... 134 133 132 | 180 166 | 145 145 145 ...        x=350: ... 133 132 | 230 167 | 146 146 ...
  x=450: ... 134 133 132 | 209 147 | 147 147 ...
ONE bright pixel and one transition pixel. A nosing catching the key light is one pixel of edge doing its job, so the
acceptance view is right on that count.
The wall did not darken. Row 380 reads 143-148 across the wall and 139 across the recess back face - and the back face is
PARALLEL to the wall, so near-equal is the correct answer, not a flat-shaded plane. The wall carries a 9-level gradient
across a 3.4 m frame, which is what 16 deg of normal rotation on a 12 m drum looks like under this light.
CREASE 30 against CREASE 45 on the same view: max absolute pixel difference 80, mean 0.23 - they agree, as the dihedral gap
said they would.

### The threshold now comes from the object

The build prints the dihedral histogram before it splits, finds the widest empty band between 10 and 60 degrees, and puts
CREASE inside it; CREASE still overrides. On this object: 0-2:542 914 | 2-5:13 417 | 5-10:190 | 10-15:414 | 15-20:0 |
20-25:0 | 25-30:0 | 30-40:2 | 40-60:9 666 | 60-80:3 037 | 80-90.1:2 544, so the widest empty band is 15-25 deg, the smooth
population's median is 0.44 deg, and the build chooses 20 deg and says why. If there were no empty band it would say so and
fall back to a placeholder, because an absolute threshold over overlapping populations is a coin toss and the
second-difference rule is the right one there.

### The second-difference rule, measured against the absolute one

scenes/probe_crease2_twr1.py flags an edge when its dihedral exceeds max(5 deg, 6x the median of the edges sharing a vertex
with it). On the cut export:
  local median around an edge: median 0.36 deg, p90 0.76 deg
  second-difference rule: 5 472 creases (1.01 per cent)
  absolute 20 deg rule:   4 872 creases
  agreement: both 4 869, only 2-difference 603, only absolute 3
The 603 edges the absolute rule misses are shallow but locally anomalous - 5.6 to 11.4 deg against a local median of 0.11
to 0.51 deg - which is exactly the population an absolute threshold cannot see: a crease too shallow to pass 20 deg in a
neighbourhood that is otherwise nearly flat. The 3 the absolute rule catches and the 2-difference rule does not sit inside
the opening, where the whole neighbourhood is sharp so nothing stands out.
So on this object the two rules agree on 4 869 of 4 872 absolute creases and the second difference adds 603. The histogram
guard stays the default; the second-difference rule is the fallback and it is the stricter of the two.

### The four-view sheet, rebuilt from the cut build

twr_p68_fourview.png, 1542x1081, 4.534 px/m, all four panels from the same cut build (p62 front/side/back/top at 560x760
SS=2). Two defects fixed while composing it: the 2.5x plan inset was wider than the right-hand margin and covered the plan
panel it explains (now 1.5x, placed after the fourth panel, caption clamped to the page), and the caption ran off the right
edge. The sheet states, in its own lines: THIS SHEET IS ONE OBJECT - the tower with one instrument opening at z=33.00, the
130-opening distribution belongs to the layout builder's 32 m study and is not in this build; and the bright lines at
z = 30/60/90/120 are terrace slab edges catching the key light, not a shading artefact.
It is at 4.534 px/m against p52's 6.539, because p62 was rendered at 560x760 rather than 800x1096; a finer sheet is a
re-render, not a recompose.

### The sheet makes its headline checkable, and its open list is not empty

A callout at z = 33.00 on the front elevation with a leader to "opening z 33.00 / detail p64", because at 4.534 px/m the
opening is 11 x 5 px and a sheet whose headline sentence is "this is the tower with ONE instrument opening" has to let the
reader find it. First attempt put the label right of the box and it was clipped by the panel edge; second attempt put it
left and it was clipped on the other side; it is now right-aligned inside the panel, which is the only placement that
cannot clip. The enlarged plan moved to 1.2x and into the blank beside the back elevation, so the four at-scale panels read
as one row.
AND THE OPEN LIST IS NOT EMPTY: the step shortfall of 0.16 to 0.45 m, largest on drum 2, is stated on this sheet and it is
an open measurement, not a closed one. The tower has one open item after tonight and this is it.

### The caption band is a column, and the third clause of the placement rule

The callout's words moved out of the drawing and landed on the scale bar: the red line and "10 m" overprinted each other. So
the rule needs a third clause - A CAPTION LINE MUST NOT LAND ON A MARK THAT IS NOT A CAPTION - and the band is now laid out
as a column: panel label, subject height, then the callout line on its own row, with the scale bar moved to the right end of
the sheet where nothing else is, and the notes block pushed down 24 px to clear it. Verified by cropping the band at full
size: "front az 0 deg / subject 555 px = 122.41 m" then "opening z 33.00, detail p64" in red with clear space around it,
the bar and "10 m" at the right, and the notes starting below.
The lesson is the one that caught it: a line I had not looked at is not verified, and the line I had not looked at was the
one with the fault.

### The terrace step is closed: SETBACK is not the step, and the residual was never geometry

The old number was "steps -1.63/-2.03/-1.95 m against 2.20 declared, 0.16-0.45 m unexplained". Both halves of that are wrong,
and the second one was wrong because the first was: 2.20 was never the step that should be measured.
What the scene's own formula does (twr1.py:127):
    r(u) = (interp(R_KEYS,u)*H - SETBACK*k + SETBACK) * (1 - DRUM_TAPER*frac)
Across a terrace the k term adds one SETBACK and the (1 - 0.05*frac) term goes from 0.95 to 1.0, so the step in the scene's
own scale is SETBACK - DRUM_TAPER*r_scale + small k terms = 1.3657 / 1.4755 / 1.5854 m, NOT 2.20. The drum's 5 per cent
taper eats about 0.73 m of it, by construction.
And the instrument's radius is not the scene's: the area-equivalent radius R = sqrt(A/pi) of a slice is 1.1214 times the
scene's scale parameter (measured at nine heights, spread 1.1174 to 1.1235 - stable, so it is a shape factor and not scatter).
Measured steps, by two trend lines extrapolated to the step plane, on the area-equivalent radius:
    terrace 30: 1.5493 m   predicted 1.5315   residual +0.0178
    terrace 60: 1.6474 m   predicted 1.6547   residual -0.0073
    terrace 90: 1.7702 m   predicted 1.7780   residual -0.0078
So the step is explained to 18 mm at worst. The 0.16-0.45 m "unexplained" was the taper term plus the shape factor, both of
which are known quantities, and the old probe measured across a fixed interval so it carried the interval's taper as well.

STILL OPEN, and it is a POSITION question rather than a magnitude one: the MESH steps at z = 31.25 / 63.00 / 93.00, i.e. 1.25,
3.00 and 3.00 m ABOVE the nominal terrace heights where the formula puts the discontinuity (30 / 60 / 90). The magnitude
matches the formula to 18 mm, so the profile is right; where the transition sits in z is not explained yet.

## pass 70 - the step POSITION is not the instrument: the setback is placed at u, not at z

Measured the scene's own section function rather than a mesh instrument: `_loop(u)` at the three u values where the
section's terrace term changes (u = 0.25, 0.50, 0.75) returns a ring at

    u=0.25 -> z 31.396 m      u=0.50 -> z 62.994 m      u=0.75 -> z 93.014 m

while the declared terraces, the plates and the labels are at TERRACE_Z = 30 / 60 / 90 m, which is

    u_at_z(30) = 0.23888      u_at_z(60) = 0.47642      u_at_z(90) = 0.72261

The rail's z is not linear in u (its control points are at u = 0, 0.35, 0.70, 1.00 - the same non-linearity that
once put an opening 2.3 m above its label). So the envelope's setback lands 1.396 / 2.994 / 3.014 m above the terrace
it is meant to be the edge of. That is the whole position offset; it is not a measurement artefact and it is not
the taper.

Ramp width, measured on the 0.05 m area-equivalent profile of the cut export: the profile leaves the drum's trend at
z 31.05 and rejoins the drum above at 31.55 (0.50 m), and at 62.80 / 63.25 (0.45 m), at 3.66 and 3.91 m/m (75 and 76
deg). The mesh closes the discontinuity over one vertex row, so a peak detector reports the middle of that row - about
0.25 m high - which accounts for the last quarter metre and none of the first 1.4 to 3.0.

Consequence for the object: the plates at 30/60/90 are buried. The wall above each plate keeps the wide radius for
another 1.4-3.0 m before the setback, so the deck at the declared height is inside stone and reads as the 5 mm proud
ring PLATE_OUT makes. The terraces as built are chamfered drum transitions, not decks at their declared heights.

Instrument note: probe_step6 (wall-only, face-area weighted) and probe_step7 (max radius per band) are both
contaminated - the rail bands and the plates add stone at the same heights, and the upper trend fits came out at
-2.29 m/m in places. Neither figure is used. probe_step7 is kept as the record of that.

## pass 71 - the setback keyed to HEIGHT, and the plates become the decks

Fixed at the source, not at the three call sites: one accessor `z_at_u(u)` next to `u_at_z(z)` in twr1.py, and
`radius()` now takes its terrace index from the section's own height:

    _z = z_at_u(u);  k = number of TERRACE_Z strictly below _z;  frac = (_z - k * 30.0) / 30.0

The rule is in the docstring so the next instance cannot repeat it: a term keyed to a DECLARED HEIGHT goes through
u_at_z(z); a term keyed to a rail PARAMETER goes through z_at_u(u). TERRACE_Z moved up to the constants block, because
radius() needs it while the section parameter is being built.

Audit added, and it is the check that would have caught the old fault:
  [audit] setback keyed to height: declared terrace z, height at which the section steps in: [(30.0, 30.0), (60.0, 60.0), (90.0, 90.0)]
  [audit] u=0.25/0.50/0.75 sit at z=[31.396, 62.994, 93.014] - the rail is not linear in u, so u is never a height

BEFORE / AFTER on the same instrument:
  volume            84 819.48 -> 83 286.32 m3   (-1 533.16 m3 of stone that was on the wrong side of the step)
  setback height    +1.396 / +2.994 / +3.014 m above the terrace  ->  exactly at 30.0 / 60.0 / 90.0
  opening           2.40 x 1.20 m at z=33.00, tris 360 156, closed, manifold, 0 boundary edges, drop 1.729 m3 (unchanged)
  reveal            0.60 / 0.61 / 0.61 / 0.61 m (unchanged)
  plates            buried inside the wall above them -> now the deck edge, standing 5 mm proud of the drum below

The boolean is now cached to /tmp/twr1_cut_<scene-hash>.npz and reloaded, so a render cannot draw an uncut shell while
a measurement is taken on a cut one. FRESHCUT=1 forces the recompute.

NOT DONE, and carried: the four-view sheet at 800x1096 with every number marked changed or unchanged; the oblique
detail view of a deck (a straight elevation shows a deck edge-on by construction, so the plate lip is what this view
can show); the plate-edge field check prints 0.16 / 1.62 / 1.45 m against a target of 1.20 m and I have not yet
established whether that predates this change; the two presentation notes.

## pass 72 - the dotted rows in the elevation are the floor bands at the pixel limit, not damage

Measured, not guessed. The scene has no seam geometry (no 'seam' anywhere in twr1.py); the only horizontal features on a
drum face are the floor bands (FLOOR_BAND_W 0.32 m proud, FLOOR_BAND_H 0.24 m tall, one per floor).

  dark rows down a column of drum 2, at 760 px for 120 m (6.33 px/m): rows at 397, 414, 431, 448, 465, 482, 500, 514 -
  spacing 17, 17, 17, 17, 17, 18, 13 px = 3.75 m, which is FLOOR_H exactly. The rows ARE the floor bands.

  band height in pixels: 0.24 m x 6.33 = 1.5 px at 760 px tall; 0.24 x 9.13 = 2.2 px at 1096 px tall.

  the same crop rendered twice, SS=1 and SS=2, same view and camera: at SS=1 the band rows are broken into dashes with
  gaps; at SS=2 they are continuous thin lines with a stipple. Supersampling closed the gaps, and that is a POSITIVE test
  for sampling rather than an absence of evidence for a seam: a geometric gap cannot be closed by sampling density, while
  a sub-pixel feature must become more solid as the sample count rises. A 1.5 px band is 3 subpixels tall at SS=2, so the
  box filter averages it to near full coverage in two output rows; a real hole stays a hole at any density.
  (Corrected: the first version of this entry said supersampling made the row sparser, which is the opposite of what the
  two panels show. The conclusion is unchanged and the argument for it is now the right one.)

  the same view at 800 x 1096, which is 9.13 px/m and the scale the sheet is built at: the bands read as continuous
  lines with a stipple, not as dotted rows. What is left is the point renderer's boundary stipple on a 2 px feature, the
  same sub-pixel class as the sill edge.

Verdict: geometry, correctly drawn, below the resolving power of a 760 px elevation and resolved at the sheet's own
1096 px. No mesh change. The band is left at 0.24 m: growing it to 0.45 m would make it read at 760 px, but it would
also change the object to suit one preview, and the sheet is the deliverable.

Caption rule, general form: a feature that resolves at the deliverable's scale and not at a preview's is a property of
the SCALE, not of the object. Below about 900 px tall the floor rhythm will not read at this tower's height; that number
belongs on the sheet so the next person who renders a small preview knows why before filing it as a defect.

## pass 73 - two corrections and a stale sheet

1. The 1096 px render is 6.54 px/m, not 9.13. px/m = H_PX / (2 * D * tan(fov/2)) = 1096 / (2 * 2400 * tan 2 deg) = 6.539.
   The 120 m tower occupies 785 px of the 1096, and the sheet's own print says subject 799 px = 122.20 m at 6.539 px/m.
   So the band is 1.57 px at 1096 against 1.50 px at 760 - the scale does NOT resolve it. The crop I judged as
   "continuous at the sheet's scale" was upscaled 3x with LANCZOS before I looked at it, so what I saw was the
   interpolation. The correct statement is Main's: SUPERSAMPLING closes the gaps and scale does not.
2. The sheet rebuilt at 800x1096 is NOT deliverable. It carries the previous build's text (volume 84 819.48, the
   "0.16 to 0.45 m unexplained" step item) and its header says "SS 2" while its panels were rendered at SS=1. It needs
   the new numbers and SS=2 panels before it can be read as the object.

Build provenance: the cut cache /tmp/twr1_cut_599ae0b1b3.npz was computed at 18:01 from the scene file as it stood then.
Every number reported for the height-keyed fix belongs to that build, i.e. to the boolean before 7e7b8c3. 7e7b8c3 is not
in this repository's history as fetched here; the next build after a rebase will pick it up and will say whether it builds.

## pass 74 - repair is off by default in the new boolean, and my cut no longer finishes in one run

core/bool1.py at 7e7b8c3 (now in this tree after a rebase) sets REPAIR_ON_DEFECT = False and reaches _repair only from
line 784, guarded by `if not (closed and manifold) and REPAIR_ON_DEFECT`. So _repair cannot run under the default and the
2 duplicate faces in this build are a property of the geometry the boolean produced, not the repair's handiwork.

With the repair wrapper in place (scenes/wrap_build_twr1.py) and FRESHCUT=1, the build ran 112 s with no [open] line, no
[repair] line and no exception: it was cut off inside the boolean. The same cut took about 37 s before 7e7b8c3. Not yet
established whether the new boolean is slower or stuck on this cut; that is the first job next run, before any render.

Every number reported tonight comes from the cached cut computed at 18:01 under the boolean BEFORE 7e7b8c3.

## pass 75 - the ladder is the repair flag, measured A/B on one body; the SS=2 sheet; the export re-issued

THE A/B, same body, same code, one flag (commit f9b7285, bool1 ef08ede):

  REPAIR_ON_DEFECT=True   1 _bool_once pass, 12.00 s, build 64.7 s
                          tris 360154, closed, manifold, 0 boundary, 0 non-manifold, volume 83288.05 -> 83286.32 (drop 1.729)
                          reveal 0.60 / 0.61 / 0.61 / 0.61
  REPAIR_ON_DEFECT=False  passes 12.06, 12.19, 9.07, 8.98 s, four rungs, no completion at 110 s, no [open] line

THE PER-RUNG SERIES HOLDS, IT DOES NOT RISE, so the body is hard and not being made worse: the hole factory would show a
rising t_total and it does not. THE COST IS THE FLAG AND NOTHING ELSE.

AND THE NUMBERS REPRODUCE IN EVERY DIGIT: with the repair on, today's tree produces the same cut as the 18:01 cache taken
before 7e7b8c3. THE BODY EVERY MEASUREMENT TONIGHT WAS TAKEN ON IS THE BODY THIS TREE PRODUCES WITH THE REPAIR ON. The
qualifier is no longer "a body of unknown commit" but "a body this tree reproduces".

THIS BODY WAS BUILT WITH THE REPAIR ON. With the repair off the same scene does not complete inside 110 s. A flag that
changes the body is part of the body's name: the sheet header now reads REPAIR_ON_DEFECT=True, 1 pass beside the commit,
and /tmp/twr1_cut_599ae0b1b3.PROVENANCE.txt carries the commit, bool1, the flag, the pass count and the numbers.

The sandbox wiped /tmp between runs and the cache had to be recomputed, and the recomputation agreed to the digit - the
first time a cache here has been rebuilt and verified rather than assumed.

Sheet rebuilt from four SS=2 panels at 800 x 1096 (p71_front/side/back/top), header "clay, SS 2 | REPAIR_ON_DEFECT=True,
1 pass | 6.539 px/m", footer "built from f9b7285". The floor bands read as continuous lines at SS=2, which is what Main
established and what the earlier SS=1 panels could not show.

The export exports/twr1_mesh_cut.npz was from 17:05, i.e. BEFORE the height keying, so the sheet's hash named a body that
was not the one rendered. Re-issued from this build: 9.04 MB, tris 708154, sha256 first 8 = 7a60c91c.

## pass 76 - four faults on the sheet, three fixed, one explained and not yet tested

1. THE PLAN PANEL AND THE HEADER DISAGREED ABOUT SCALE. The footer said "plan scale factor 0.9231 applied (2400/2600 m)" -
   a dimensionless ratio of two camera distances, labelled in metres on a line where everything else is metric. The plan's
   own crop measures 246 px = 37.623 m at 6.539 px/m, the same scale as the elevations, so the panel was right and the
   footer line was the fault. It now reads "plan panel resampled by the ratio of the two camera distances, 0.9231
   (dimensionless)".
2. "plan enlarged 1.5x: 7.846 px/m" - the two halves disagreed: 6.539 x 1.5 = 9.809. Replaced with the measured scale from
   the panel's own crop, which is the only number on the sheet that can be checked against the pixels beside it.
3. THE RED CALLOUT POINTED AT NOTHING. "opening z 33.00, detail p64" sat over a box in the front elevation with a leader
   that ran off the bottom edge of the panel, to a detail panel this sheet does not carry. Removed, and the caption now
   says the opening is a number on this sheet and not a panel.
4. THREE SUBJECT HEIGHTS, 799 / 800 / 800 px = 122.20 / 122.35 / 122.35 m, a 310 mm spread, unexplained. px/m is identical
   across the three (6.5385 against 6.5386), so it is not framing. The caption now states the cause as the near corner
   radius varying with azimuth under the twist, so the nearest point projects differently in each view. THAT IS AN
   EXPLANATION AND NOT YET A MEASUREMENT: the test is the same three views at twice the camera distance, where the
   perspective term halves; the scene hardcodes _D = 2400, so the test needs a camera-distance knob and has not been run.

The oblique deck detail (DAZ 40, MZ 30.4, DFOV 12, DD 60) shows two floor bands and no deck: the camera is looking at the
wall, not down onto the terrace. It needs an elevation above the deck (MZ above 30.6 with a downward tilt) rather than a
swing round the wall. Not fixed.

## pass 77 - the band panel explained by its own normals; the plan scale calibrated at half-max; three numbers retired

THE BAND PANEL. The scene now prints its own camera on every band render, and that print is what ended a four-round
misreading: `surface_point(u, theta)` takes theta in the SECTION's rotated frame, so the camera I reconstructed by hand
was on the opposite side of the tower - (2.0406, 19.0126, 35.7068) against my (-6.84, -19.05, 35.64) - and I had
verified it against a second computation of the same wrong azimuth. One guess computed twice agreed with itself.

  With the real camera the deck column ray-casts to the deck at every row (t 5.39-5.83, z 30.05-30.32) and the hit
  triangle's own normal names THREE surfaces in one column:
    rows 150-270  normal (0,0,1)              0.0 deg    r 20.42 -> 19.77   the flat walking plane
    rows 310-390  normal (+0.12,+0.24,+0.96)  15.3-15.6  r 19.56 -> 19.15   a chamfer rising 0.26 m
    row  430      normal (+0.44,+0.89,+0.14)  82.1 deg   r 18.95            the wall it meets at the inner rim

  The cream/grey boundary at row 290 is exactly the 0 deg -> 15.5 deg turn. Deck width at this azimuth 1.702 m outer
  rim (row 163.3) to inner rim (row 426.4), of which 0.65 m is the flat, 0.41 m the chamfer and the rest the wall.
  MY 24 DEGREES IS WITHDRAWN: differencing coarse z samples across 0.61 m approximates a slope; the surface's normal
  IS the slope, and it says 15.5. A differenced slope is an approximation of a normal.
  Cross-check: the earlier 20 deg group at r 12.94-13.44 is a different feature at a different radius, and the drum
  above the deck has its own rim near r 13 - a column at one azimuth can pass near a surface of the storey above, so a
  surface count in a column needs its radii printed beside it.

THE PLAN SCALE, CALIBRATED. Half-max per row on the plan's own render (renders_adv1/p71_top.png): plateau is the 90th
percentile of the row's deviation from background inside the mask, edges where the row crosses half of that. 265 rows.
  half-max, plan's own render   6.041 px/m   (widest row 275 px, plateau 350, half 175)
  threshold 24, same render     6.063 px/m   (276 px)
  sheet scale, labelled         6.539 px/m
  plan's own value, old label   6.107 px/m
  6.261 "re-measured"           the RESAMPLED plan on the sheet, LANCZOS edge under a threshold of 24
  6.041 x 2600/2400 = 6.545 against 6.539 labelled: residual 0.09 per cent, 0.4 px over 45.5 m.
  The threshold choice moves the measurement 0.4 per cent; the 7.7 per cent between 6.041 and 6.539 is the distance
  ratio, not an error. 6.539 was never a measurement of the plan render - it is the sheet scale the plan is PUT AT.
  The earlier "6.261 against 6.539, 4.3 per cent" compared two different objects, and it is retired.

THE THREE PLATE-EDGE NUMBERS, RETIRED AS UNINSTRUMENTED. 0.16 / 1.62 / 1.45 m against a target of 1.20 m is carried from
an earlier pass and NO SCRIPT IN THE TREE PRODUCES IT: scenes/probe_step5_twr1.py is the terrace-step-vs-shape-factor
check (it prints 1.1165 and the three terrace residuals) and /tmp/twr1_pre_u2z.py is a pre-change copy of the scene, not
a probe. By their own standard those three numbers are A HYPOTHESIS ABOUT A MEASUREMENT RATHER THAN A MEASUREMENT. They
survived by being quoted, and every quotation made them look more established. The probe is to be rewritten from the
plate-edge definition in twr1.py so the three field distances print with the plate's own coordinates beside them; if it
returns different numbers, these do not stay on any sheet unlabelled.

## pass 78 - the plate-edge check reproduces, and the plates are not where its nominal says

THE INSTRUMENT EXISTS AND IT IS A PRINT IN THE BUILD. scenes/twr1.py line 486 prints, every build, the field at the
plate's outer edge against TERRACE_PROJ = 1.2. My earlier entry in pass 77 headed these numbers "uninstrumented" and
that heading was wrong: they are measured and reproducible, and I could not find them because I searched my probe
scripts and the check is a print. A number I cannot find the instrument for is a number whose instrument I have not
looked for in the right place.

WHAT IT PRINTS, current tree, 200x200 build 42.5 s:
  [terrace] loop-vs-field at the plate edge, 0.002 u below each step (nominal 1.20, never matched):
    [(30.0, 0.16), (60.0, 1.62), (90.0, 1.45)]
  against the nominal 1.20:  -1.04 / +0.42 / +0.25. The sign flips between the first and the other two, so this is not
  a constant offset and not a scale error. IT IS A GEOMETRY FAULT IN THE PLATE, produced by a placement fault at the
  step: the plate's outer edge is BUILT from _loop(max(0.0, u - 0.002)) and the field at that point is 0.16, 1.62 and
  1.45 m from the envelope. The plate does not meet the building at z 60 by 1.62 m and sits inside it by 0.16 m at z 30.
  "The plates are where the loop puts them" is a restatement, not a finding: the loop puts them where the label and the
  nominal both deny.

THE CONTROL, AND IT DECIDES WHICH ONE IS THE SUBJECT. The field is right and the loop's step placement is wrong.
  [terrace] CONTROL u=0.125  loop point (-14.351, -5.840,  15.698)  field -0.070  nominal 0.000
  [terrace] CONTROL u=0.375  loop point (-12.456, -4.569,  47.115)  field -0.010  nominal 0.000
  [terrace] CONTROL u=0.625  loop point ( -9.632,  0.173,  78.650)  field -0.039  nominal 0.000
  [terrace] CONTROL u=0.875  loop point (-12.268, -1.142, 106.534)  field -0.475  nominal 0.000
  Three points agree to within 0.07 m away from any step, so the loop and the field agree there and the step edge is
  what parts them. THE FOURTH IS PLACED BY ARITHMETIC AND INHERITS THE FAULT IT TESTS: u is not a height (the rail is
  not linear in u; u = 0.25/0.50/0.75 sat at z 31.4/62.99/93.01 before the step was keyed to height), so u 0.875 is not
  at a height anyone chose and its -0.475 m is the map drifting, not a surface disagreement. Three points are placed by
  a property, one by arithmetic, and only the first three are evidence.
  WHAT MAKES THE CONTROL SIMPLE: the mid-interval heights are at least 0.25 u (about 30 m) from any step and the
  section has no other discontinuity in that span. That is a property of TERRACE_EVERY 8 floors x FLOOR_H 3.75, not a
  choice made to flatter the number.

THE PRINT'S LABEL IS THE SMALLEST OF THE THREE THINGS WRONG. A label that disagrees with its number does not make the
number a labelling problem - it makes the number unread, and the number is still a measurement of the geometry. The line
now reads "loop-vs-field at the plate edge, 0.002 u below each step (nominal 1.20, never matched)" and the check prints
the quadruple (u, the loop's point, the field's value, the nominal) so the reader can see which of the four moves.
OPEN, and it decides the panel: whether 1.20 is the intended horizontal setback or the intended distance to the surface
is a question the print was never asking, and the plates are not at 1.20 by any reading since 1.20 appears nowhere in
the three. The terrace plates are on the band panel, and the panel does not go on the sheet without this stated.

## pass 79 - state at the stop: four things closed, one fault found, one edge never measured

THE FINDING, FIRST, because the morning should read this before anything else: THE TERRACE PLATE'S OUTER EDGE IS OFF THE
ENVELOPE BY 0.16 / 1.62 / 1.45 m AT z 30 / 60 / 90, against a nominal of ON IT. rail1.field is signed positive outside,
so all three stand PROUD: the z 30 plate is 1.04 m too tight to the building and the z 60 and z 90 plates stick out 0.42
and 0.25 m too far. The sign flip is in the miss, not in the plates.
THE INNER EDGE IS UNMEASURED. A feature defined by two edges cannot be called correct when only one has been measured,
and the step the plate actually spans has never been printed against the declared SETBACK of 2.20 m.

THE CHECK THAT SHOULD HAVE CAUGHT IT NEVER COMPUTED THE QUANTITY IT NAMED. TERRACE_PROJ = 1.2 is documented as "metres
the field is queried out to"; the code queries the raw loop point and never applies the offset, so a point on the lower
envelope reads 0.000 and a point 1.20 m out would read +1.200 - and the check asks about neither. Three quantities had
been collapsed into one line: the setback (2.20), the query offset (1.20), and the plate edge's own distance from the
envelope (0.16 / 1.62 / 1.45). The print reported the third under the label of the first.

THE PLAN SCALE IS DERIVED AT BUILD TIME. Half-max on the plan's own render reads 6.041 px/m over 265 rows; the bounding
box at threshold 24 read 6.107 and the sheet was resampled from the recording. The caption, the resample factor and the
scale check now all read one derived number, and the factor came out 1.0823 against the camera ratio 2600/2400 = 1.0833,
0.09 per cent apart. The sheet's scale line prints it with an assert on the residual.
  NOTE FOR ANYONE WHO MEASURES THE PLAN PANEL ON THE SHEET: the threshold-24 mask reads 6.349 there, 2.9 per cent below
  the 6.539 it is placed at. That is not a scale error - it is LANCZOS ringing sitting under the mask on a resampled
  edge, the same artifact as the old 6.261. The scale that counts is 6.041 measured on the un-resampled render.

THE CIRCULAR LINE IS GONE. My first scale check read "6.107 x 1.0706 = 6.539, residual 0.0 px", and 1.0706 was
px_per_m / _own0, so the residual could only ever be zero. The cure was not a better ratio but removing the second value
of the same quantity.

THE BAND PANEL IS EXPLAINED AND CLOSED. The scene prints its own camera; with the real camera the deck column
ray-casts to the deck at every row and the normals name three surfaces - flat walking plane (0 deg) outboard, a 15.5 deg
chamfer at r 19.15-19.56, and the wall at 82 deg at r 18.95. Deck width 1.702 m, outer rim row 163.3, inner rim row
426.4. My 24 degrees is withdrawn: a differenced slope is an approximation of a normal, and the normal is the
measurement. Panel drawing: renders_adv1/p71_band10_dim.png.

NEXT RUN, IN ORDER: (1) the three prints - offset the plate edge 1.20 m outward and query expecting +1.20 (tests the
field), the raw plate-edge field (tests the plate), and the step the plate spans against 2.20 (tests the inner edge);
(2) fix the loop's step placement; (3) the band panel onto the sheet with the plate fault carried as numbers.

## pass 80 - the plate is not placed at its step, and its depth is a parameter offset pretending to be metres

THE INNER EDGE, MEASURED AT LAST. The plate's span is built as `_loop(u_at_z(z))` to `_loop(u_at_z(z) - 0.002)`:
a CONSTANT OFFSET IN A PARAMETER standing in for a declared 2.20 m. Over all 32 floor stations (du/dz 0.0046..0.0093,
nearly constant) the span is a BINARY, not a range:
  0.05-0.11 m everywhere, and 1.63 / 1.89 m only where a step happens to fall inside the 0.002 u window.
  worst 1.888 m at z 90.0, least 0.043 m at z 93.8, against SETBACK 2.20.
AT THE THREE TERRACES: 1.636 / 0.060 / 1.893 m, short by 0.56 / 2.14 / 0.31. At z 60 the plate is SIX CENTIMETRES DEEP.
AND THE u VALUES NAME THE CAUSE: terraces are declared at z 30 / 60 / 90 and u_at_z returns 0.2389 / 0.4764 / 0.7226,
while the section steps at fixed u 0.25 / 0.50 / 0.75. z 30 sits 0.011 u below its step and catches it, z 90 sits 0.027
below and catches it, z 60 sits 0.024 below and misses it. The plate is not placed at its step at all - it is placed at
u_at_z(z) minus a constant and hopes the step is nearby.

THE FIELD IS PROVEN RIGHT BY ITS OWN ARITHMETIC. A point offset 1.20 m out from the plate edge reads +1.396 / +2.823 /
+2.651, which is the plate-edge field (+0.160 / +1.620 / +1.450) plus exactly 1.20 to within 0.036 / 0.003 / 0.001. So
the +1.20 nominal was never reachable while the edge was off by the same amount, and the instrument measures what it says.

THE SHEET LOOKS CORRECT AND THE BODY IS NOT. The front elevation shows three projecting ledges and the z 60 one reads the
same as the other two - the 6 cm plate does not show as a hole at 6.539 px/m. Nothing in the picture would make anyone
look, so both plate faults are printed in red above the scale line: outer edge 0.16 / 1.62 / 1.45 off the envelope, inner
edge spans 1.636 / 0.060 / 1.893 against SETBACK 2.20.

THE FIX IS BOTH HALVES OR NEITHER: place the plate at the step's own u, AND solve the second edge for 2.20 m of real
separation. Doing only the first leaves every plate correctly placed and 5 cm deep.

## pass 81 - WITHDRAWAL of pass 80's inner-edge table

THE HEAD OF THIS ENTRY IS A WITHDRAWAL, so the wrong number stays readable beside its correction.

WITHDRAWN: "the plate spans 1.636 / 0.060 / 1.893 m against SETBACK 2.20" and "at z 60 the plate is a 6 cm sliver". Both
are false statements about the plate. THE PLATE'S DEPTH IS 2.25 m BY CONSTRUCTION:
  add('slab', rail1.ring_band(_out, width=SETBACK + 0.05, height=PLATE_T, rim=RIM_PLATE))
and ring_band takes its width along the loop's own normal, per vertex, so the depth is explicit in metres and is not
derived from two loops. The two loops I measured were never the plate's two edges.
WHAT I ACTUALLY MEASURED: the point-to-point distance between the envelope loop at u and at u - 0.002, which is a
mixture of a small radial change over about 0.25 m of height and a tangential shift from the section's turning. The
arithmetic that exposed it: 0.002 / 0.007962 = 0.251 m of HEIGHT, while the measured distance was 0.066 m - a factor of
3.8, because a height and a plan distance are not the same quantity. An explanation that does not reproduce its own
number is not an explanation.
WHAT SURVIVES FROM PASS 80: the envelope's radial change over 0.002 u is 0.05-0.11 m at 29 of 32 floor stations and
1.6-1.9 m at three, because a step falls inside that window at three of them. That is a fact about where the steps are
and about u_at_z missing the step window at z 60. It is not a statement about plate depth.
THE REAL PLATE FAULT STANDS, and it is the outer edge only: +0.16 / +1.62 / +1.45 m outside the envelope at z 30 / 60 /
90. The inner edge is UNMEASURED - it is the outer edge less 2.25 m radially, so it inherits the outer edge's error, and
nobody has printed it.
THE FIX IS THEREFORE ONE THING, NOT TWO: place the plate's outer edge on the envelope. There is no second edge to solve,
because the width was never offset in the parameter.
THE SHEET: the inner-edge line is off it as of d637d2f, the outer-edge line stays and now carries its numbers on the mark
and says "Inner edge unmeasured". A red line whose meaning lives in a message is decoration.

## pass 82 - the outer-edge standoff is a field sample at a discontinuity, and it is withdrawn

THE SWEEP, controlled du on the plate's placement, same instrument, seven settings per terrace:
  z 30  du -0.040 +0.101 | -0.020 +0.153 | -0.010 +0.144 | 0.000 +0.159 | +0.010 -1.493 | +0.020 +0.146 | +0.040 +0.084
  z 60  du -0.040 +0.010 | -0.020 +0.048 | -0.010 +0.043 | 0.000 +1.621 | +0.010 +0.026 | +0.020 +0.023 | +0.040 +0.016
  z 90  du -0.040 -0.084 | -0.020 -0.108 | -0.010 -0.173 | 0.000 +1.451 | +0.010 -0.139 | +0.020 -0.152 | +0.040 -0.250
A 0.010 u move - about 1.25 m of height - takes z 60 from +1.621 to +0.026, a factor of 62. A quantity that unstable is
not measuring the plate's placement; it is measuring proximity to a step, where the surface is discontinuous and the
nearest-surface answer is whatever the nearest rail sample happens to be. The three large values sit at du = 0 exactly -
the built position - because that is the one setting that puts the sample ON the step.
WITHDRAWN: "the plate's outer edge is 0.16 / 1.62 / 1.45 m off the envelope". It was a field query at a discontinuity and
it does not survive a 1.25 m perturbation. The sheet's red line has to be replaced, not annotated, and the lap numbers
(2.09 / 0.63 / 0.80) are not printed anywhere because they are 2.25 minus an unstable number.
ESTABLISHED: the plate is built from _loop(u_at_z(z) - 0.002) with ring_band width 2.25 m. Whether that lands its outer
edge on the envelope is UNMEASURED.
THE MEASUREMENT THAT SETTLES IT, for the morning: the radius difference between the plate's outer loop and the envelope
loop just below the step at the same theta - a loop-to-loop comparison, not a field query at a corner.
LESSON, AND IT IS THE HARDEST OF THE NIGHT: AN INSTRUMENT THAT IS DISCONTINUOUS AT THE FEATURE IT IS ASKED ABOUT WILL
RETURN A NUMBER AT EVERY SETTING AND MEAN NOTHING AT ONE. The check must be placed a known distance from the
discontinuity, or it must not use that instrument at all.

## pass 83 - the plate's outer edge is on the envelope; the standoff was the step seen through a field query

LOOP-TO-LOOP, no field query, at the three terraces:
  z 30  plate loop at z 29.75 (0.25 m below the step at z 30) | radius change over 0.004 u BELOW the step -0.014 m | ACROSS the step +1.621 m (1.311..1.839)
  z 60  plate loop at z 59.75 (0.25 m below the step at z 60) | -0.012 m | ACROSS the step +1.729 m (1.348..1.946)
  z 90  plate loop at z 89.78 (0.22 m below the step at z 90) | -0.014 m | ACROSS the step +1.832 m (1.398..2.092)
  the plate's edge sits +0.005 m out of the loop below it at every terrace, which is PLATE_OUT exactly.
SO THE PLATE'S OUTER EDGE IS ON THE ENVELOPE, 5 mm proud, and always was: it is built from the envelope's own loop, so it
cannot be off it. Below the step the envelope is continuous (-0.014 m of radius over 0.004 u); the +1.6 to +1.8 m jump
is the SETBACK itself, seen in mean radius across the seam.
WHAT THE +0.16 / +1.62 / +1.45 WERE: the step, measured by a nearest-sample field query at the one place the surface is
discontinuous. The values sit just under the step's own size, which is why they looked like a plate fault and why they
ordered themselves against the u gap.
WITHDRAWN, FINALLY AND COMPLETELY: there is no terrace plate standoff fault. The sheet's red line now reads the true
finding: outer edge +0.005 m out of the envelope below each step (loop-to-loop), step across the seam +1.62 / +1.73 /
+1.83 m, and the earlier field readings were the step and not a standoff.
THE LAW THIS COST: A NEAREST-SURFACE FIELD QUERY AT A DISCONTINUITY IS NOT A MEASUREMENT OF PLACEMENT. Any quantity named
after placement must be measured between the two loops that build the feature, not between a point and a field that
snaps to the nearest sample across a step.

## pass 84 - the band panel on the sheet, and what the four-hour negative cost

THE BAND PANEL IS A FIFTH PANEL, below the caption block, with its own caption column: its scale is computed from the
scene's printed camera (pos 2.0406, 19.0126, 35.7068 / target 2.3445, 19.5251, 30.6000 / fov 31.4358 deg / 5.14 m) and
comes out 193.5 px/m against the sheet's 6.539, and the caption says NOT the sheet scale. Its three surfaces are named
with their normals and widths, both rims with their rows, and the row-290 boundary is named as the 0-to-15.5 deg turn.
Two defects in adding it, both caught before the sheet shipped: the caption assert measured against the sheet's left edge
rather than from where the text starts, so three lines ran off the right edge while the assert passed; and one line was
1171 px against 1086 available. The assert now measures from the text's own start.

WHAT THE PLATE LINE OF INQUIRY COST, since it is a fact about the toolbox rather than the tower. The plate standoff took
four rounds and produced a clean negative. If the loop-to-loop measurement had been the FIRST instrument instead of the
fourth, the rounds spent on it would not have happened: the nearest-sample field query can only return the step at a
step, so every number it produced pointed at a plate fault that did not exist, and the three reconciliations after it -
the "6 cm sliver", the "72 per cent hanging", the "outer edge 1.62 m proud" - were all attempts to make a discontinuity
read like a distance. THE COST OF THE WRONG INSTRUMENT WAS THE WHOLE INQUIRY, not the four hours alone: a clean negative
costs what the wrong instrument charges to disprove it.
TOOLBOX NOTE FOR THE MORNING: a nearest-sample field query should REFUSE at a step, the way the band frame refusal
refuses, instead of returning a plausible number. An instrument that cannot say "not here" will be believed everywhere.

## pass 85 - the cost of the missing refusal, written beside the proposal

THE PROPOSAL: a nearest-sample field query must REFUSE at a step, the way the band frame refusal refuses, instead of
returning a plausible number. An instrument that cannot say "not here" will be believed everywhere.

THE COST, which is what makes the proposal more than a preference. The terrace plate line of inquiry produced four rounds
of reconciliation, and every one of them came from the field query being pointed at a discontinuity:
  1. "the plate spans 1.636 / 0.060 / 1.893 m against SETBACK 2.20" - a loop-to-loop distance I named after the plate's
     depth, when the depth is ring_band width 2.25 m by construction. Withdrawn in pass 81.
  2. "at z 60 the plate is a 6 cm sliver, 72 per cent of the terrace hangs over nothing" - the lap derived from round 1.
     Wrong, not merely unstable: the true offset is nearer 0.005 m, so the lap is nearer 2.245 m. Withdrawn in pass 82.
  3. "the plate's outer edge is 0.16 / 1.62 / 1.45 m off the envelope" - the field's answer at the step, quoted four
     times before a controlled du sweep showed it moves by a factor of 62 under a 1.25 m perturbation. Withdrawn in
     pass 82.
  4. the withdrawal of all three, which took the loop-to-loop measurement to establish what the field could never have
     said: the outer edge is +0.005 m out of the envelope at every terrace, which is PLATE_OUT exactly.
Four rounds, one clean negative, and a red line on the sheet that had to be replaced twice. The fault was never in the
body: it was in an instrument that answered a question it could not answer, at the one place the surface is
discontinuous, in a number that looked like a distance.
IF THE QUERY HAD REFUSED AT THE STEP, round 1 would have read "not here", and rounds 2, 3 and 4 would not have existed.
That is the whole cost of the missing refusal, and it is the argument for building it.
