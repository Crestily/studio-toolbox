# Eagle: a bird from the general engines, and what it found (Dec 4 2026)

Scene `scenes/eagle.py` (+ `eagle_render.py`, `eagle_probe.py`, `eagle_fan.py`, `eagle_blade.py`, `eagle_claw.py`,
`eagle_section_demo.py`, `eagle_feathers.py`). skin1 only, no engine edits, no object tool. Proportions are a male
golden eagle from published standard measurements (Birds of the World appendix, male means; Wikipedia size section):
body 0.78 m bill to tail, tail 0.326, exposed culmen 0.041, tarsus 0.111, middle toe 0.0605, hallux claw 0.048,
half span 1.01, wing skeleton humerus 0.17 / forearm 0.22 / hand 0.11.

## The result: the feet pass, and that is the answer to the exam

Four toes leave one tarsus at four different angles, each with a claw, and there is no seam and no pinch at any of
them. Same skeleton, same fillet union, same section vocabulary, no new code, correct at the first attempt.
So the wing's failure is not a joint failure and not a crease failure: **it is the vocabulary failing at sections
and the representation failing at thin blades.** The hardest joint set in the bird is the one that worked.

Measured on the body pass (h = 3.5 mm): neck root on the trunk, sharpest concave 14.1 deg, no edge over 60 deg;
thigh root on the trunk, p99 13.7 deg, max 53.5 deg, no edge over 60 deg. Section area down the body, u = 0.25 to
0.85: 0.02306 / 0.02370 / 0.02313 / 0.02311 / 0.02366 / 0.02359 / 0.02158 - constant to within 3% over two thirds
of the body, a tube with a taper at each end. No chest, no waist, no hindquarters, for the reason in the section
finding below.

## The blade table: a stiff vane on its own, 0.36 m long, 48 mm wide (scenes/eagle_blade.py)

| vane thickness | 3.5 mm cell | 1.5 mm cell | 0.6 mm cell |
| --- | --- | --- | --- |
| 1.2 mm (a real primary) | 462 verts (0.34 cells across) | 7,268 (0.80) | 74,951 (2.00) |
| 4.0 mm | 1,466 (1.14) | 13,673 (2.67) | 93,656 (6.67) |
| 8.0 mm | 2,566 (2.29) | 15,781 (5.33) | 100,499 (13.33) |

At the body's own cell a real vane is a third of a cell thick, so the two faces cannot be separated and it comes
out a jagged sliver. Holding it needs a 0.6 mm cell: 5.8x finer in each dimension, about 34x the triangles for the
body alone (extrapolated from 33k at 3.5 mm), before 20 blades per wing. And a union of solids cannot
self-intersect, so overlapping feathers, a folded wing on the body, and a feather crossing the tail are impossible
in one field at any resolution. skin1's own docstring says this.

## The claw table: thinness and pointedness are two different limits (scenes/eagle_claw.py)

POINTEDNESS - one claw bone, root r 0.0090, 40 mm path, round cap. Half-width of the mesh 1 mm behind the tip:

| cell | tip radius asked | verts | surface past the last control point | half-width @1 mm | verdict |
| --- | --- | --- | --- | --- | --- |
| 4 mm | 1.5 mm | 148 | 0.0419 | 1.2 mm | holds |
| 4 mm | 0.5 mm | 136 | 0.0361 | **3.0 mm** | blunt |
| 2 mm | 1.5 mm | 586 | 0.0459 | 1.4 mm | holds |
| 2 mm | 0.5 mm | 532 | 0.0402 | 2.1 mm | marginal |
| 1 mm | 0.5 mm | 2,230 | 0.0468 | 0.3 mm | holds |

The cap depth is min(w,h), so the smallest tip is a hemisphere of that radius, and below about half a cell the
mesh fattens the tip instead of sharpening it: at a 4 mm cell, asking for 0.5 mm gives a 3.0 mm tip where asking
for 1.5 mm gives 1.2 mm. **Over-tapering below the cell makes a claw blunter.** A claw, thorn, beak tip, needle and
hair all sit in this column and the toolbox has no answer in it today: nothing produces a point, only a smaller
sphere.

THINNESS - a straight taper, root radius varied at each cell: r 1.2 mm (2.4 cells across) gives 192 verts at a
1 mm cell and **0 verts** at 2 mm and 4 mm; r 3.0 mm survives everywhere. A shape needs about 1.2 cells across to
exist at all.

## The inverted cut operator: the skinning layer has never been able to subtract

`Network.field`, the groove/cut path:

    t = clip(0.5 + 0.5*(v + d)/k) ;  d = d + (-v - d)*t + k*t*(1 - t)

t = 1 is the fully-cut branch, and far from the cutter v is large positive, so t = 1 there. The operator deletes
everything EXCEPT the region you asked to cut. Measured on one bone, one 12 mm cutter: a point inside the cutter
(cutter distance -0.010, body -0.002) is unchanged at -0.002; a point 0.09 m away (cutter +0.028, body +0.040,
outside the body) becomes -0.028, solid. On the eagle, adding one 11 mm eye socket collapsed a 35,778-vertex mesh
to 188. Dead code today (groove defaults to 0 everywhere), so nothing in the repo is affected - but it means the
toolbox has been additive-only by accident, and every head built on skin1 has the same hole in its vocabulary: no
socket, nostril, mouth line or ear cup.

## Local edits: the geometry passes, the correspondence fails

Two edits, one number changed each time, same h = 3.5 mm.

| edit | bbox corner moved | untouched vertices moving | p50 | p99 | max |
| --- | --- | --- | --- | --- | --- |
| beak 10% longer | max corner | 0 | 0.00000 m | 0.00000 | 0.00000 |
| tail 5% longer | min corner | 86.9% of head+torso | 0.40 cell | 0.68 cell | 0.86 cell |

The surface-nets lattice is anchored to the field's min corner, so an edit that moves it re-lattices the whole
model. The criterion is not "does the geometry move" (it does not) but **can anything be attached to the surface
and survive an edit** - a feather root, a groom, a marking. It cannot, and the cause is fixable: anchor the lattice
to a fixed origin or to a per-bone frame. This is a defect, not a limitation.

## One finding, four instances: the section vocabulary is too poor for any real form

The section is (w, h, n, dx, dy) and n is symmetric, so no section can have a defining feature on one side only.
Instances: (1) the eagle's keeled breast against a rounded back; (2) the beak's one-sided cutting edge (faked with
n = 1.35, which puts a ridge on the culmen too); (3) the feather vane's thick rachis with thin webs; (4) the
horse's sternum keel and spine, which is why its section area rises and falls in one hump with no chest, no waist
and no hindquarters - found independently by the form validator the same day.

The capability is not missing from the toolbox, only from the skinning layer. `core41.sweep_field` takes
`shape=(m,2)` and `core41.section_polygon(radius_fn, m)` builds it from an angular radius function. Measured at one
station, w = 0.100 h = 0.070: superellipse n = 1.83 gives r 0.100 at the top and 0.100 at the bottom, area 0.02119;
a keel outline gives r 0.130 at the bottom against 0.100 at the top, area 0.02424, and the field puts the surface
0.030 m lower below the axis than above; an edge outline gives r max/r min = 3.17 at one angle. `skin1.Bone`
forwards only `cap` and drops `shape`, `cap_depth` and `roll` - `Bone(shape=...)` raises TypeError. One fixed
outline per bone is the remaining limit: a keel strong at the chest and gone at the neck can only be scaled, not
morphed, which is what keys along the length fix.

## The wing: the chain generalises, the fan does not

Humerus 0.17, forearm 0.22, hand 0.11 as three bones with fillet joints, spread and folded 148 deg at the elbow and
120 deg at the wrist: both poses build and hold, no pinch, the crook keeps its mass. The fan does not: what the
engine produces is the arm, a 2 cm tube where the real wing has a 0.59 m chord. The surface is 96% feathers, so no
amount of skinning work makes a wing.

Where the toolbox does have an answer: `hybrid1` (thick as a field, thin as mesh sweeps, one merged mesh with owner
ids) plus `nest1` (layered thin sheets, exact crossing test, stack capacity and offsets). That split is right for
feathers, which are separate objects. What is missing is the general capability that **places a row of blades along
a moving bone chain**: nest1 takes placements from the caller, and `branch1.sites` binds attachments to a grown
graph, not to a skeleton. That is a wing, a fish fin, a frond and a fan.

fiber1 can only coat: per-point length, width and density, round strands with one normal, no per-object
parameters, no order between strands. Ten strands at 50 mm width come out as 100 points at 0.045 m spacing - a row
of overlapping discs, because a strand's width IS its splat diameter. Ten thin sweeps of the same row come out as
ten sheets (5,060 verts). `renders/eagle/feather_cmp2.png`.

## What is not done

- The trunk and beak sections are not rebuilt through `shape=`: the Bone change and the cut fix have to land first.
- The nest1 panel (the same ten blades placed by a caller law, ordered and cleared) is not built.
- No scorer was run, on instruction.

## nest1 on the wing: a row of blades along a bone, and what a union cannot carry (agent: eagle exam)

The wing's last question was placement. A fan of ten primaries on the hand bone needs three things no single engine has:
a root position along the bone parameterised by the BONE's own length, a spacing that is a fraction of each BLADE's own
width, and an overlap ORDER. `scenes/eagle_nest.py` writes all three by hand and hands the row to `nest1` with
`solve=False`, so the arrangement is measured rather than fixed.

The row, on the hand bone of `scenes/eagle.py` (wrist to hand tip, 108.0 mm):

    i   root t (of bone)  offset mm  own width mm  gap to next mm  lift mm
    0   0.0000             0.0        50.0          12.3            54.0
    1   0.1135            12.3        48.1          11.8            48.0
    ...
    9   0.8594            92.8        32.5           -               0.0

The ten roots fill 85.9% of the bone; spacing is 0.25 x the blade's own width, so neighbours overlap by 75% of a width.
Vane thickness 1.2 mm, blade length 0.42 m, lift = LIFT x the thickness per rank.

**The sign convention, in units.** nest1's `side` is measured along the sheet's own mid-surface normal N, which for a
grid with u along the blade and v across is `cross(du,dv)`; in this scene that normal points DOWN in world z. So with
`order` ascending (blade 0 innermost), `side=+1` puts a sheet ABOVE the sheets inside it and `side=-1` below. Get the
sign wrong and the check does not report a marginal miss: every pair reads as a violation of the whole lift,
0.0117 to 0.0193 m, on 37 to 45 of the 45 pairs. `nest_cleared` still reads FAIL with `solve=False` because nothing was
moved; the number that measures the arrangement is `nest_final_check`.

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

## The four views of the bird with the row in it, and my read of all four

`renders/eagle/sheet_wing2_p24.png`. One scale, 800 px per view, rendered one view per run and composed afterwards.
Build header: SWEEP PATH v1 FAST, rim error 2.3 mm median / 17 mm max at w/h 5 and |grad| down to 0 - not valid for a
quoted distance, displacement or normal. Of the eagle's sections only the TAIL is wide and flat (w/h up to 8.4: 9.5 mm
thick, 80 mm wide); the trunk is about 1.6, the beak 1.5, the wings round. So every tail number here is provisional and
the body and wing numbers are close to round-section, where the fast path is far less affected.

What I see, view by view:
- side: wings read as two thin bars with the blade rows as speckled strips along them. The body is a rounded mass; the
  head does not separate from the neck at this scale; the legs are two thin stubs with no foot reading.
- front: the beak reads, the body reads, and the row on the near wing reads as a dark speckled strip. The far wing is a
  thin bar with no thickness to it. One leg visible, one hidden behind the other.
- three4: body a blob, both wings thin, the row a strip. No wing surface to speak of.
- top: the plan is the clearest: body, a pointed tail fan, and two long bars for the wings with the rows as flat plates.
  The ten blades do not read as ten from above, which is the same result as the row panel and for the same reason.

So the row is placed and carried correctly, and the bird cannot yet carry it: the wings are bars with no surface, the
body is a blob, and the layers are under-sampled at a quarter density so they speckle. The next piece is the bird's own
body and wings, which is what this exam has left standing between it and a picture of record.

## The wing: a callable section must be normalised, and the picture that proved it (p27)

The wing is a lifting surface now, not a tube: each arm bone carries a cambered section whose chord is the wing's
chord there, the bone 30% of the chord behind the leading edge, chord 0.200 -> 0.175 -> 0.135 -> 0.105 from shoulder
to hand, thickness ratio 0.17 -> 0.09, camber 0.05. Thickness, camber and chord are COEFFICIENTS the caller varies
along the bone through the callable `shape(u)` path; nothing is blended vertex to vertex. The trunk is the same
treatment with one egg cross-section whose vertical and lateral half-sizes are read off u.

**THE KERNEL RULE, unstated until now and worth more than the wing: a callable outline must span +-1 in EACH axis.**
The kernel scales the outline by the section's (w, h), so an outline that spans 0.15 of an axis makes those numbers
scale something other than what the section declares. My thickness axis was written as 2*(yc +- yt) and the NACA
thickness form peaks at 0.075 chords, so the axis spanned 0.15 and the wing was built 6.7x too thin: 2.5 mm at the
shoulder instead of 34 mm. A 2.5 mm sheet under a 6 mm cell is below the thing being measured, so whole bands of u came
back with no surface, and because the cause was a scale defect and not a length, every bone lost the same FRACTION of
its own u: 0.60-0.70 on the forearm, 0.65 on the hand. That pattern reads exactly like a dropped run of samples, and
the sample-count explanation was inferred from it and was wrong. The cause was one layer up.
  before  wing faces 8912, zero-face span bands at y 0.345-0.365 and y 0.495, declared wing volume 0.000180 m3
  after   wing faces 13162, no zero-face band anywhere, declared wing volume 0.001228 m3 per wing
Plan view: solid planforms, leading and trailing edge both visible, no crescents. `renders/eagle/sheet_w5_p27.png`.

**Two checks that this defect taught, both of which belong in the toolbox rather than in this exam:**
- A closure check of built volume against the integral of the caller's own A(u) du CANNOT catch a uniformly scaled
  section: the reference and the mesh are computed from the same wrong axis and agree with each other. It catches
  holes. It is worth having, and it must not stand alone.
- What catches a scaled section is a per-station THICKNESS probe: measured thickness at a stated u against declared
  h(u), at three stations per bone, reported in millimetres AND in cells.

## Renderer: density is declared, the count is derived; and the view labels were swapped

`scenes/eagle_render.py` now prints `density: N points per pixel -> spacing s m; count derived from the frame, not
set`. A fixed point count is a guess the moment the subject's size changes: 17,667 points over a 1.1 m span at
0.0036 m spacing was sparser than the 4.5 mm cell, so the picture drew less than the geometry contained and the wing
looked torn. At 4 points per pixel the count is 713,675 and the same mesh draws solid. Layers are sampled at the same
declared density, not a quarter of it, so a 1.2 mm vane stops speckling.

`ANG` had side and front swapped: `_cam_dir(az, el) = (sin az, cos az, sin el) cos el`, so az 0 puts the camera on +y,
which is the SIDE, and az 90 is the front. A whole sheet was rendered and read under the wrong labels before it was
caught. The derivation is now a comment at the table.

## The pinned boolean operand pair, standalone

`scenes/eagle_bool_pair.py`, ten 1.2 mm shells written to `renders/eagle/bool_pair/blade_01..10.obj` plus a manifest,
so the pair survives without the scene. Defaults reproduce the pinned failure (NU=64, NV=18, INHERIT=0, LIFT=1.6):
`bool1.InputError: operand B (cutter) is not a valid solid: 1 non-manifold edges; 2 edges with inconsistent winding`,
from `bool1.validate` inside `union_many`, at the sixth blade. One env flip (INHERIT=2, the from_carrier row) gives the
passing row: 23040 verts, 46040 faces, closed True, 0 boundary edges, 0 non-manifold edges. That is what lets the
boolean agent separate "the union is broken" from "these operands are broken".

**The 6.2% volume loss is WITHDRAWN.** The union identity V(A u B) = V(A) + V(B) - V(A n B) holds at every grid
(residuals 4.4e-13 to 8.6e-5), so nothing was lost: 6.2% was the overlap counted once. Never report a volume loss
without the union identity beside it.

## Sweep path, re-stated

The kernel's rim band is now **0.2 mm**, not 6.0 mm: `[core41 sweep metric v3 - cheap distance, EXACT within 0.2 mm of
the surface (rim error 0.01 mm median)]`. The earlier note that a 1.2 mm vane sits entirely inside the band, so the
cheap path never takes over for sheets, is WITHDRAWN with that reason - it described the 6 mm band. Numbers quoted
before this pull are a different measurement regime; re-baseline before comparing across it.

## Still not done

- The tail: a blunt rounded slab. It needs the fan of rectrices on a near-flat carrier.
- The wing plan is paddle-shaped: leading and trailing edges nearly parallel, no sweep at the wrist, no narrowing at
  the hand. A law question (chord across all three bones plus a sweep), to be settled after the tail.
- Joint fillets at humerus/forearm read as a slight step in plan; not measured yet, and a fold-back count there will
  carry closest approach in metres and in cells.
- No scorer was run, on instruction.

## The mirrored wing carried a mirrored asymmetry, and the two closure checks

**The left wing's chord was not mirrored, it was offset.** The section frame's N is T x B, so on a bone running along -y
it points along -x: the chord coordinate runs backwards on the left wing and the section's ASYMMETRY (the bone at 30% of
the chord) mirrored with it. Measured at mid-forearm (y 0.29-0.35, bone at x 0.0353): right wing chord x -0.0667..+0.0899
(leading edge 0.055 m ahead, trailing edge 0.102 m behind); left wing chord x -0.0074..+0.1512 (0.116 m ahead, 0.043 m
behind). The asymmetry is not a property of the side, so the chord coordinate is flipped on the mirrored wing. After the
flip both wings read leading edge +0.0546 ahead and trailing edge -0.102 / -0.101 behind, spans 0.5344 / 0.5348 m, face
counts 12803 / 12872 (0.5% apart, from 3%). `renders/eagle/sheet_w7_p29.png`.

**THICKNESS PROBE** - measured thickness at the bone's x in a +-6 mm band, against the declared k(u)*c(u), cell 0.006 m:
  humerus u 0.25/0.50/0.75   +2.8% / +2.5% / +4.6%   (5.5 / 5.1 / 4.9 cells)
  forearm u 0.25/0.50/0.75   +2.1% / +4.0% / +6.1%   (4.0 / 3.6 / 3.3 cells)
  hand    u 0.25/0.50/0.75   +7.0% / +7.4% / +8.2%   (2.6 / 2.3 / 2.0 cells)
The error tracks CELLS, not the section: +2 to +5% at five cells, +7 to +8% at two. That is the bias a surface sampled
on a cell grid gives a thin section, and it is the signature of a correct section rather than a uniformly scaled one.
A first pass of this probe measured the z-extent of every face in the y band and reported +7 to +448%: at the humerus
root it was reading the fillet, not the section. A thickness probe has to fix the station in BOTH span and chord.

**PLANFORM CLOSURE** - declared 0.07758 m2 (integral of chord du along the three bones), measured 0.07320 / 0.07335 m2
for right / left: -5.6% / -5.5%, equal to 0.1%, which is the symmetry check passing. The 5.5% is the wing-root band
excluded by the measurement (faces with |y| > 0.055 only) plus discretisation, and it is the same on both wings.
A closed shell projects twice its planform area: the measured figure is half the summed projection, and reporting the
raw sum against a declared area would have shown a 89% error that is not there.

**GRID PERTURBATION** (the parent's test): same wing at cell 0.0060 and 0.0065 moves each wing's planform by 0.8-1.3%,
while the right/left gap stayed at 3.4% and 3.0% across both cells - so the gap was NOT discretisation, which is what
sent me looking for the mirrored asymmetry above. The perturbation did its job: it refused the convenient answer.

## THE FEATHER ROW: A SURFACE THAT INHERITS THE ONE BENEATH IT

**The exam's finding, and it closed.** A row of vanes on a curved carrier - a fan on a rounded rump, primaries on a
cambered hand, shingles, petals, scale rows - has a property per-sheet placement cannot express: each vane's surface is a
FUNCTION OF the one beneath it. Give every sheet its own frame and neighbours tilt relative to each other, so the only
fix a per-sheet law has is to lift them further apart, and the lift is a stand-in for a relation the toolbox could not
say.

`core/inherit1.py` says it: an upper sheet is evaluated ON the lower sheet's offset surface, cast along the base's normal
and placed at half the two thicknesses plus a declared clearance. `from_carrier` does it for a whole row at once: every
vane is a slice of ONE offset family of the carrier's own surface, so crossing is impossible by construction rather than
by tuning.

`scenes/feather_row.py`, carrier 300 x 58 mm, doubly curved (12 mm camber, 50 mm droop), 9 vanes 1.2 mm thick, declared
gap 0.2 mm, cell 0.6 mm:

| law | worst neighbour clearance | spread over the eight pairs |
|---|---|---|
| A, each vane its own frame, lifted rank*(th+gap) | **1.346 mm = 6.73x the gap** | 1.346 .. 3.223 mm |
| B, each vane a slice of the carrier offset family | **0.200 mm = 1.00x the gap** | 0.200 .. 0.421 mm |

Both curvatures in one place, because the second is what makes the first a measurement rather than a demonstration:

| carrier | A, per-sheet | B, inherited |
|---|---|---|
| camber 12 mm, droop 50 mm | worst 1.346 mm = **6.73x** the gap, pairs 1.346 .. 3.223 mm | worst 0.200 mm = **1.00x**, pairs 0.200 .. 0.421 mm |
| camber 42 mm, droop 175 mm (3.5x) | worst 1.777 mm = **8.89x** the gap, pairs 1.777 .. 4.643 mm | worst 0.200 mm = **1.00x**, pairs 0.200 .. 0.686 mm |

A per-sheet law cannot state what clearance it will get - it is whatever the crossings happened to need, and it moves
from 6.73x to 8.89x when the carrier is made three and a half times more curved. B holds 0.200 mm flat under the same
change. That is the difference between an engine that can make a feather row and one that can only make one feather
repeated.

**THE CAPABILITY ALREADY EXISTED AND HAD NEVER BEEN TESTED ON A CURVED CARRIER.** `core/inherit1.py` was written
earlier the same night; what it had never met was a carrier that was not flat. On a flat carrier the offset family is
trivial, so every row built before tonight was "inherited" by accident of being planar, and the per-sheet law looked
identical. The first curved test separated them by 6.7x. That is a fact about how this toolbox is tested, not about the
operator: a capability that only meets the geometry it was designed for has not been tested.

In B the pairs that only partly overlap sit higher (0.39-0.42 mm mild, 0.47-0.69 mm at 3.5x): the clearance is a
FLOOR, not a target, and an inherited row cannot be talked into being closer than the declared gap. Read that as a
guarantee and not as a miss - a target hit everywhere would mean the row had been pushed together where the geometry
did not need it, and a floor that is only reached where two sheets actually overlap is the stronger statement of the
two. Any future row that reports 0.2 mm on every pair should be checked for sheets that were made to overlap.

**The tail fan was never the test case.** It is flat by construction (vanes in one plane, separated in rank along that
plane's normal), so its offset family is trivial and it is already inherited. The operator's home in this bird is the
primaries on the cambered hand, which is the next step.

## THE WALL AT A TRAILING EDGE, AND WHAT A CELL DOES TO IT

A vertex-pair search cannot find an edge the mesh does not have. Cut the built mesh with the station plane and read the
two sheets off the SECTION CURVE instead (`scenes/section_probe.py`). At the hand's mid station, declared:

  wall at the trailing edge 0.25 mm; at xc 0.95 1.46 mm; at xc 0.90 2.60 mm. Hand tip 0.20 mm, humerus root 0.57 mm.

The trailing edge is a knife edge at 4% of a 6 mm cell, so the mesh CLOSES the section where the wall reaches one cell:
the built chord is 89.4 mm on the left wing against 100 mm declared, ending at +62 mm from the bone, which is exactly
the chord station where the declared wall reaches 6 mm. The visible chord is 11% shorter than the declared one and no
renderer can show the edge. **A section whose declared trailing edge is thinner than a cell is not built; the kernel
silently rounds it off at one cell, and the caller's chord is not what the mesh has.**

The right wing ends 18 mm earlier (+44 mm, chord 71.1 mm) and the cell does not explain that: a second asymmetry on the
wing that carried the mirrored-chord bug, open.

The 2.46 mm "trailing edge thickness" reported earlier was a BAND. The wall is 0.25 mm. Anything a render shows there is
the cell, not the edge.

## A PICTURE THAT CANNOT CONTAIN ITS SUBJECT

The tail fan lies in a VERTICAL plane (7 mm deep in y), so a top view cannot show it at all - it is a line under a
100 mm body. The top panel that appeared to show a wedge was the body's own rear taper. `--show body|extras|layers` in
`scenes/eagle_render.py` renders a declared subset and prints the subset in the panel label; with the body hidden the
fan is a 7 mm line in plan and a full fan in side view. **State which parts a view contains, and when a part lies under
another part, that view is not a check on it.**

## THE CAP ASSERTION STOPPED THE BUILD, AND IT GUARDED THE WRONG OBJECT

`9cf0e9f` makes `cap='round'` refuse a section that is not an ellipse, with the deviation, the path position and three
ways out. It is correct that a round cap on a non-ellipse ends the sweep in the ellipse of the section's bounding box and
not in the section's own shape. As an ASSERTION ON THE SECTION it stops every scene in the toolbox that uses a
superellipse or a callable outline, the eagle first: the egg sits 5.4% of min(w,h) from its bounding ellipse against a
1% tolerance, an n=2.15 section 2.6%, an n=1.35 section 17.9%, and the wing's airfoil 237.8% - so no value of
SWEEP_ELLIPSE_TOL rescues it short of disabling the check, and the message tells the caller its wing may never have a
round cap.

The check belongs to the CAP, not to the section: cap only when the section is within tolerance, otherwise fall back to
a declared cap_len or a flat end and REPORT the deviation. A section 0.74 mm from its ellipse is not the case it was
written for.

## THE TARSUS IS FEATHERED TO THE TOES

A golden eagle is booted. The tarsus was a bare 10.5 mm tube between 30 mm trousers and the foot, which reads as a
wading bird. It is now a feather envelope 17.5 mm at the ankle tapering to 12 mm into the toes, carrying a general SHAG
outline: the section's own polar form times (1 + amp(u) cos(k phi)), 9 lobes, amplitude 0.16 fading to zero by 55% of the
member, so any swept member gets a broken feather rim without a new sweep path. The width along the member, before and
after (the caller's own law, no mesh needed):

| u | 0 | 0.25 | 0.50 | 0.75 | 1.00 |
|---|---|---|---|---|---|
| tarsus before (bare tube) | 10.5 | 10.0 | 9.5 | 9.0 | 8.5 mm |
| tarsus after (feather envelope) | 17.5 | 16.1 | 14.8 | 13.4 | 12.0 mm |

The ankle is 1.67x its old width and the foot end 1.41x, so the change is a feathered column and not a fatter stick: the
taper is 5.5 mm over the member where the tube tapered 2.0 mm. `renders/eagle/sheet_tarsal_p47.png`,
side and front at 298.8 px/m. At that scale the silhouette is what changed; the 2.8 mm ripple is below the frame and is
not claimed to read as feathers.

## A PANEL IS FRAMED TO ITS SUBJECT

Three agents in one night put a subject in a corner of its own picture by fixing the scale first and letting the frame
land wherever it landed. The scale is an OUTPUT of the framing: project the subject's bounding box, solve the distance
that makes the box fill the panel with a declared margin, centre on the PROJECTED box (under perspective the near
corners project larger, so a target centred in metres still lands off centre in pixels), print the px/m that results,
and draw a scale bar so the number can be checked against the picture without arithmetic. `scenes/eagle_render.py` now
does this per view; the four views are no longer at one shared scale and no longer claim to be. The margin is printed.

## LAWS OF THE NIGHT, IN ONE PLACE

1. **A callable outline must span +-1 in BOTH axes.** The kernel scales the outline by the section's (w, h), so a unit
   outline that spans 0.15 in its thickness axis makes the declared (w, h) mean something else: the wing was built 6.7x
   too thin (2.5 mm against 34 mm), below the cell, which read as holes in a fixed fraction of u on every bone. The
   closure check could not see it - reference and mesh were wrong together - and only a per-station thickness probe
   could, fixed in BOTH span and chord or it measures the nearest big feature (the fillet, +448%).
2. **Thin a rim below a cell rather than to zero, in three places**: the vane's edge, the wing's trailing edge, the
   primaries' tips. Zero is non-manifold; a wall under a cell stops resolving and kills both the dark edge outline and
   the comb. Vane 1.2 mm, trailing edge 0.25 mm (4% of a 6 mm cell, and the mesh then closes the section where the wall
   reaches one cell - the visible chord is 11% short of the declared one, which is the cell and not the section).
3. **The fan laws.** Vanes in ONE plane; separated in rank along that plane's normal by rank*(th + gap), which makes
   crossing impossible by construction; staggered end radii; rounded tips; and the carrier takes the same droop and roll
   so it lies IN the plane. A fan that is vertical cannot be checked from above - see 5.
4. **A frame must include the parts added after the mesh.** EXTRA_PARTS live outside the body mesh, and a bbox taken
   from the body alone crops the wing tips out of the picture of record. Density is DECLARED in points per pixel and the
   count derived from the frame, never a fixed count that becomes a guess when the subject gets bigger.
5. **When a render contradicts a check, the render wins.** The check that was right for the previous configuration is
   the likeliest thing wrong in the new one: plan-view containment was carried over to a vertical tail fan and reported
   an 89% error that did not exist. State which parts a view contains, and when a part lies under another part, that
   view is not a check on it.
6. **A check on a derived quantity must not refuse the input it was derived from.** The cap is derived from the
   section; the section is the input. A refusal belongs on the input, a fallback belongs on the derived choice - round
   when the section is within tolerance, otherwise build flat or to the caller's cap_len and REPORT the deviation. The
   object always builds.
7. **A panel is framed to its subject, and the scale is an output of the framing.** Solve the distance that fills the
   panel with a printed margin, centre on the projected box, print the px/m, draw a scale bar.
8. **A per-sheet law cannot state the clearance it will produce; an inherited row can.** Same row, same carrier:
   6.73x the declared gap with per-sheet frames and 1.00x inherited (8.89x against 1.00x at 3.5x the curvature).
9. **A capability that has only met the geometry it was designed for has not been tested.** inherit1 existed for hours
   before a curved carrier separated it from the per-sheet law by 6.7x.
10. **Measure the wall as a distance between the two sheets of the BUILT section**, cut at the station - a vertex pair
    cannot find an edge the mesh does not have, and a band sample reports the band (2.46 mm) rather than the wall
    (0.25 mm).

## TWO FRAMING LAWS, AND THE WING HAS A SECTION

**1. A frame must be fitted to the DRAWN POINTS, not to the box that contains them.** A bounding box has empty corners -
the corner at the wing tip against the far side of the body is a place where there is nothing - so the box's projection
is strictly bigger than the subject's and the subject can never fill the frame. Measured on p49: the side panel filled
53% x 40% of its panel while the margin claimed 88%. Every sheet in this project that fitted a box was under-filled by
an unknown amount. Fixed by fitting the point cloud that is actually drawn; measured back out of the saved file, the
margins are now 0.056-0.059 against a declared 0.06 with 88-89% fill, and three4 grew 23% (417.9 -> 514.5 px/m).

**2. A fit solved about one origin is invalid at another.** The distance was solved about the bounding-box centre and
then the frame centre was moved for centring, and the distance is a function of the distance from that centre to every
point, so the move broke the solve: three4 came out at 0.14 margins from that cause alone. The centre and the distance
have to be solved TOGETHER (six passes, the distance re-solved about the current centre each time). Anything in this
repo that fits a parameter about one reference and then transforms the reference is invalid, and there may be more.

**THE WING HAS A SECTION.** Read from the scene's own coefficients: 39.1 mm on a 230 mm chord at the shoulder (17.0%),
33.2 on 208 at the humerus mid (16.0%), 20.6 on 152 at the forearm mid (13.5%), 10.5 on 100 at the hand mid (10.5%),
7.2 on 80 at the tip (9.0%). The built mesh at the hand's mid station measures 11.77 mm against 10.50 declared at a 6 mm
cell. `renders/eagle/wing_sections.png` draws all of them at one scale. The wing reads as a flat plate in the four-view
sheet for a reason that is not the geometry: no view in that sheet is ACROSS the span, and the front view looks along the
body axis, which is the chord direction, so a 33 mm section is 11 px at 336 px/m. A four-view sheet of a bird cannot show
a wing's section, and the sheet should say so rather than leave a reader to conclude there is none.

**THE PRIMARIES ARE ON THE BIRD**: 6 per wing, 300 mm outermost to 198 mm, 55 mm wide, 1.2 mm vanes, and they are the
scalloped trailing edge in the top view. At 336 px/m a 1.2 mm vane is 0.4 px, so the row reads as a scallop and not as
feathers. That is a resolution statement, not a missing part.

## TOOLBOX REQUEST: SHEET-TO-SOLID TANGENTIAL FAIRING

Same form as the stair's three. **The primitive:** a fairing that takes a sheet (a swept surface with a chord and a thin
edge) and a solid, and makes the sheet LEAVE the solid's surface tangentially along a stated line, rather than ending
inside it or standing off it. **The failure it is for, measured:** the eagle's wing root against the trunk - GAP 30.27 mm
at the widest point of the root region, the wing's leading edge 24.38 mm outside the trunk's surface, 157 of the 224
points on the first 10 mm of the root ring outside the body. **Why it is general:** every sheet meeting a solid at an
angle needs it - a wing into a body, a fin into a fuselage, a leaf blade into a stem, a roof plane into a wall, a plate
into a bracket. The feet passing proves a TUBE meeting a tube; this is a sheet meeting a solid, a different connection
with a different requirement, and the tool that builds one does not build the other.

## INHERIT1 NEEDED WEDGES, NOT SLICES

`from_carrier` took one (u0, u1, v0, v1) per sheet - parallel slices, which express a shingle course, a scale row or a
petal whorl. A FAN is not parallel slices: adjacent primaries overlap at the tips and not at the root, so each vane's
band has to WALK across the carrier as u grows. A rect may now be (u0, u1, band) with band(u) -> (v0(u), v1(u)).
Without it a fan could only be built as a different object.

**Precondition, stated as one and not as a fix:** the carrier must be as wide as the FAN, not one vane. With a
one-vane carrier the outer vanes leave the surface entirely, and the instrument then reports a clearance for a pair
that is not a pair: 4.8 / 9.2 / 10.2 mm on the outer pairs, numbers that look like clearances and are not. With the
carrier as wide as the fan the same row measures 1.00x on all five adjacent pairs (and 1.00x on all eight on a
generic nine-vane carrier, against 6.74x per-sheet). The 1.00x means something only because the precondition holds.

## A SHEET THAT CANNOT SHOW A PROPERTY MUST SAY SO ON THE SHEET

No view in a four-view of a bird is across the span, so the wing's SECTION cannot appear in any of them: 33 mm of
humerus is 11 px in the front view, 10.5 mm of hand is 3.5 px. The absence is a limitation of the projection, not a
property of the bird. The caption band therefore carries the sentence, and the four-view is not re-rendered to chase
it. This converts a defect into a stated limitation, which is the difference between a sheet that is wrong and a
sheet that is honest.

## THE SCALE BAR IS CHECKED BACK OUT OF THE SAVED FILE

The printed px/m is not evidence; the bar in the saved PNG is. Measured on the delivered files:

| sheet | panel | printed px/m | bar should be | bar measured | error |
|---|---|---|---|---|---|
| sheet_prim2_p53.png | three4 | 1416.2 | 70.81 px | 72 px | +1.7% |
| sheet_prim2_p53.png | top | 1493.5 | 74.68 px | 76 px | +1.8% |
| feather_row.png | A | 835 | 41.75 px | 42 px | +0.6% |
| feather_row.png | B | 835 | 41.75 px | 42 px | +0.6% |

Every bar is long by about one pixel at each end: antialiasing at the run's caps, not a scale error. The two panels of
p53 differ in bar length (72 vs 76 px) because each was framed to its own subject, so each carries its own px/m - the
bar shows that, it is not a fault. **A scale bar that is not measured back out of the saved file is a claim.**

## THE MARK ON THE FEATHER ROW IS A SEAM, NOT AN ARTEFACT

The dark mark near the outboard end of row B, unidentified on the first render, is one of the five vane seams: at each
seam two cambered vanes meet at different surface orientations, so the shading steps across it. It is REAL geometry
(a fan built from bands is faceted at its seams), and it is not the clearance: the step between the surfaces is
0.2 mm = 0.17 px at 835 px/m, invisible. The seam is visible because of the shading crease, and the clearance is
invisible because it is sub-pixel. Both facts are on the same sheet and only the caption separates them. The first
render showed one seam because the others crossed the crop.

## THE LAYER TAG ON A LABEL NAMES WHAT IS DRAWN

The panel labels read `three4 1416.2 px/m [extras]`. `[extras]` was the renderer's layer-subset flag printed raw -
an unexplained token on a rendered sheet is the same fault as an unlabelled green line. The label now says what is
drawn and what is missing: `(body, feathers on, layer edges)`, `(feathers on; body hidden)`, and so on.

## THE CLEARANCE IS READ FROM THE BAND FUNCTIONS, NOT FROM THE MESH

The question was whether 0.200 mm is a measurement or a ratio, and the two clauses in the earlier report ("exact at that
cell" and "error bound one cell") could not both be true of one number. Settled by computing it twice:

- **From the band functions (exact).** Every vane is a slice of ONE offset family of the same carrier, lifted by
  k*(th + gap) along the carrier's normal, so WHERE TWO BANDS OVERLAP the mid-surface separation is exactly th + gap at
  every point of the overlap - an identity of the construction, with no cell in it. On the eagle's row (6 vanes, 46 deg,
  300 x 55 mm) the bands overlap over u = 0..1.00, 100% of the length, on all five pairs: separation exactly 1.400 mm,
  clearance 0.200 mm. Where bands do NOT overlap the vanes are edge to edge and the distance is larger - the floor
  behaving as a floor, not a miss.
- **From the vane grids (the picture).** Nearest mid-surface distance between neighbouring 26x8 grids: 1.400 mm on all
  five pairs. A sampled minimum can only be LARGER than the true minimum, never smaller, so agreement at exactly
  th + gap confirms the identity rather than establishing it.

**So: 0.200 mm is a real absolute with no cell in it, and it is exact by construction.** The 6 mm figure is the render
sampling for the picture and has nothing to do with the measurement. The earlier report's "error bound one cell" applied
the picture's sampling to the number - the fault the parent caught. A ratio that survives both routes is strong; an
absolute that is only a ratio must never be printed as a clearance.

## A FEATURE THAT APPEARS ONCE CANNOT BE IDENTIFIED

The dark mark on the first feather_row render could not be identified because there was one of it, and one instance is
indistinguishable from an artefact. The re-rendered sheet showed the family - the seams of all six vanes - and the
family is what identified it: a fan built from bands is faceted at its seams by construction, so the shading step is the
construction showing. The clearance between the surfaces is 0.17 px at that scale and invisible. **Two facts, one
caption, correctly separated.** The rule for a render: an unexplained mark is identified by showing its family, not by
arguing about the one instance.

## A BAR THAT DIFFERS BETWEEN PANELS IS THE FRAMING LAW SHOWING

sheet_prim2_p53 carries a 72 px bar in one panel and a 76 px bar in the other because each panel was framed to its own
subject, so each carries its own px/m (1416.2 and 1493.5). A reader who sees two different bar lengths will assume one
is wrong. The sheet must say so where the bars are, not only in the log.

## A SAMPLED MINIMUM CAN ONLY BE LARGER THAN THE TRUE MINIMUM, NEVER SMALLER

The direction of a sampling error, not its size, decides whether a measurement can confirm a construction or merely
bound it. Nearest distance between two point sets is a minimum over a finite subset of the pairs of points on the two
surfaces, so it is **greater than or equal to** the true minimum over the surfaces.

That fixes what each row's number can claim, and it fixes the comparison in the per-sheet construction's favour only in
appearance:

- **Inherited row: exactly 1.00x.** Exact by construction (one offset family, normal offset th + gap). The grid agrees
  at 1.400 mm on all five pairs. A route that can only overestimate, landing exactly on the predicted value, is the
  strongest confirmation available.
- **Per-sheet row: AT LEAST 3.28x, not 3.28x.** The grid's 0.656 mm is an upper bound on the true minimum separation,
  so the true clearance is at most 0.656 mm and the excess over the declared 0.200 mm is at least 3.28x. No finer grid
  can make it look better; it can only revise the number upwards.
- **And the corollary, which is worse for the per-sheet row:** a positive sampled clearance cannot even prove that the
  vanes do not cross somewhere the sample missed. The grid can report a clean row over an interpenetration.

So the exam's two statements are: inherited, exactly 1.00x, confirmed by a route that could only overestimate;
per-sheet, at least 3.28x, a grid number that refinement can only make larger.

## A MEMBERSHIP TEST NEEDS ITS OWN CONTROL, AND THIS ONE FAILED ITS

The right instrument for crossing is membership, not distance: a point of one vane inside the other is an interpenetration
that no sampling distance can argue with. So `feather_row.py` now builds each vane as a closed thin shell and tests the
neighbour's surface with `bool1.inside`, both directions, point counts printed (`containment()`).

What it reported, and why none of it is a result:

- Row A (per-sheet): 22 of 384 built grid points inside a neighbour, spread across all five pairs.
- Row B (inherited): 8 of 416 inside, all on the first pair, all at ONE u station (station 9 of 26, u = 0.360), across all
  eight v columns.
- **CONTROL: translate vane 1 five millimetres further away - a separation no geometry can dispute - and the test still
  reports 9 of 416 inside. At 0.5 mm (a real 0.7 mm overlap) it reports 8.**

So the instrument cannot tell a 5 mm separation from an overlap, and neither row's count is evidence. The likely cause is
the shell: 1.2 mm thick with triangles up to 12 mm across, so the parity test runs on a solid whose thickness is a tenth
of its own triangulation. The other candidate cause is eliminated: the carrier's normal field has zero sign flips between
consecutive u stations and every normal is within 3 degrees of +z, so the offset family is not being inverted.

**The rule:** a membership test is a proof only after it has been run on a KNOWN-SEPARATED pair and returned zero. A test
that fails toward a clean-looking answer, in a configuration where it reports a crossing on a construction that cannot
cross, is worse than no test. **Row A's crossing question stays OPEN** - the 0.656 mm cannot see a crossing, and this
instrument cannot prove the absence of one yet. The gap this names is in `bool1`, not in the fan: a watertight parity test
that does not depend on triangle size relative to thickness, or a signed-distance field of the vane, is what would close
it.

## ROW A DOES NOT MERELY SIT TOO FAR APART - IT INTERPENETRATES

The shell test failed its control, so the crossing question was reopened and answered a different way: by the
construction instead of a mesh of it. Each vane in the per-sheet row is an EXACT FLAT SLAB - a rectangle of length L and
width W in its own frame, thickness TH about the carrier normal at its root - so membership is three inequalities with no
triangulation, no parity and no cell in them (`containment_flat()`).

**Result: 2207 of 27540 sample points lie inside a neighbour, on every one of the five pairs, in both directions**
(167/174, 153/164, 235/243, 232/238, 296/305 per pair, 2754 points per side). The per-sheet vanes pass through each other.

That is the same geometry on which the sampled clearance reported a POSITIVE 0.656 mm - a clean-looking pass for a
crossing. It is the fault class of the whole night, caught this time by an instrument that had no mesh in it:

- per-sheet row: **interpenetrating** (exact, from the construction), and its separation is AT LEAST 3.28x the declared gap.
- inherited row: **not interpenetrating by construction** - every vane is a slice of one offset family at normal distance
  th + gap, so containment is |signed distance to the mid-surface| < th/2 and no vane can reach its neighbour. Nothing to
  test.

The lesson stated plainly: the per-sheet law does not build a row that is too loose, it builds a row whose vanes cross,
and the loose number was the symptom. A distance measurement cannot see this, and a shell parity test on a 1.2 mm shell
with 12 mm triangles cannot be trusted to. The construction can.

## THE PER-SHEET ROW'S BEHAVIOUR CHANGES WITH CURVATURE IN KIND, NOT IN MAGNITUDE

The same analytic slab test, on the same per-sheet law, on two carriers:

| carrier | grid worst clearance | points inside a neighbour (exact) | verdict |
|---|---|---|---|
| generic 9-vane | +1.348 mm = 6.74x | **844 of 27540**, all eight pairs, both directions | INTERPENETRATING |
| generic 9-vane at 3.5x curvature | +1.841 mm = 9.20x | **0 of 27540** | clears |

The 6.74x is a positive distance measured on a row whose vanes pass through each other - wrong in sign, not in magnitude.
The 9.20x is a real separation on a row that does not cross.

**Why, in one line:** the lift is along the carrier normal AT THE ROOT, so the more the carrier curves, the more
neighbouring vanes tilt apart at their roots and the sooner they stop crossing. At low curvature they are nearly
parallel and cut through each other; at 3.5x they fan apart and clear.

**So the per-sheet law cannot be described by a gap at all.** Its fault changes kind with curvature: crossing at one
curvature, over-separation at another. Any sheet that quotes one number for it is quoting the wrong quantity for one of
the two carriers. The inherited row is 1.00x at both, by construction, and needs no test.

## HOW THE CROSSING WAS FOUND, IN ORDER - THE MOST VALUABLE SEQUENCE TONIGHT

1. A positive number: the per-sheet row's worst clearance 1.348 mm = 6.74x the declared floor. Nothing about it looked wrong.
2. A second instrument was proposed for a different question (can a point of one vane be inside the other?) and FAILED ITS
   OWN CONTROL - it reported 9 of 416 inside at a 5 mm separation.
3. The question was rebuilt analytically, with no mesh in it: three inequalities on an exact flat slab.
4. The fault appeared: 844 of 27540 sample points inside a neighbour.

A plausible number, a control that refused to let the first instrument pass, an analytic rebuild, a fault. The number was
never the problem; it was the wrong quantity, on geometry that crossed by 3 per cent of its samples. **A control is not
optional, and an instrument that fails toward a clean-looking answer is worse than none.**

## THE PER-SHEET CONSTRUCTION HAS A CURVATURE THRESHOLD BELOW WHICH IT SELF-INTERSECTS

A design rule, not a comparison. The lift is along the carrier normal AT THE ROOT, so neighbouring vanes tilt apart at
their roots in proportion to the curvature. Below the threshold the vanes are nearly parallel and cut through each other -
**and no gap makes the law valid there, because the vanes are not separated at all.** Above it the separation grows with
curvature and a clearance number becomes meaningful.

So the answer at low curvature is to stop using the construction, not to increase a number. **A law that states its own
domain is worth three that only state a result.** For a strongly curved carrier - a tail fan, a whorl on a bud - the
per-sheet behaviour should be the clear case rather than the crossing one; if it is not, that is a finding about the
threshold.

## 295 IS AN X-EXTENT, NOT A LENGTH

The tail fan's declared vane length is 330 mm. The built fan measures 295 mm in world x. Those are not the same quantity:
**an x-extent is a projection of the fan onto a world axis, and a vane length is a length.** Computed from the
construction (scenes/tail_probe.py, analytic - no mesh):

- extent ALONG THE FAN'S OWN AXIS: **330.0 mm** - the longest rectrix, exactly as declared.
- X-EXTENT, with the fan's stagger: 273.7 mm. Without stagger (every vane full length): 299.4 mm.

So the fan's length is not 35 mm short; it is exactly right, and the number that looked short was measuring a different
thing. The scene's 295 sits between the two x-extents because the fan is skewed (the width direction is not perpendicular
to the drooped axis: wid . axd = -sin 12 deg), so the x-extent is set by the outer rectrices and not by the longest one.
**The number does not need closing. The label on the sheet needs fixing.**

## THE OPERATOR EXPRESSES A TAIL FAN

`inherit1.from_carrier` with bands, carrier as wide as the FAN (289 mm, not one vane): 9 rectrices, clearance **exactly
1.00x on all eight adjacent pairs** (bands overlap over 100% of the length on every pair). The band form carries
everything the hand-built fan carried:

- the fan angle: the band's centre walks with u as u * sin(a);
- STAGGER, the middle pair longest: each rectrix gets its own u1 = L_i / L - a per-sheet u1, which the operator takes;
- the rounded tip: the band NARROWS above u = 0.85 on the same ellipse;
- thickness: the same lens profile in u and v.

`scenes/eagle.py` now builds the fan this way (`tail_fan_carrier`, dispatched from `tail_fan` behind `ETAILCARRY`,
default 1). The hand-built fan stays behind the switch so nothing regresses.

## THE CURVATURE THRESHOLD IS REALLY ABOUT THE LIFT DIRECTION

The design rule above says the per-sheet construction self-intersects below a curvature threshold. The tail tests it and
sharpens it: **the per-sheet TAIL fan does not cross at all** - 0 of 1586 sample points inside a neighbour on any of the
eight pairs, exact flat slabs - because every rectrix is lifted along ONE normal (the fan plane's), so all nine lie in
parallel planes and cannot cross whatever the curvature.

The wing's per-sheet row crosses because it lifts each vane along **its own root's carrier normal**, and those normals
diverge. So the discriminator is not curvature itself:

**A per-sheet row crosses when the lift direction VARIES from sheet to sheet. Curvature is only the reason it varies.**
A row lifted along one normal is crossing-free at any curvature; a row lifted along per-sheet normals crosses as soon as
those normals diverge faster than the gap can absorb - which is what a low-curvature carrier does.

## THE SCENE COSTS A LOT TO IMPORT

`import scenes.eagle` runs module-level sweeps and takes over 110 s before a single line of the caller runs (the cap
notices alone fill the log). Any probe that needs the scene's geometry should re-derive its frame, as
`scenes/tail_probe.py` does, rather than import it.

## WHAT ACTUALLY DECIDES WHETHER A PER-SHEET ROW CROSSES

The lift-direction law says WHEN a row can cross (per-sheet normals that diverge). This says WHETHER it does, and it is a
ratio of two lengths:

**A per-sheet row crosses when (W/2) * sin(fan step) > the perpendicular offset between neighbouring vanes.**

The crossing is at the SIDE EDGES. Each vane is fanned about its own root normal, so its corner stands (W/2)*sin(fan step)
above its centre relative to its neighbour, and that rise is what the offset between the two planes has to absorb.
Curvature helps because bending the carrier pushes each vane further below its neighbour's plane - the offset grows.
Curvature does NOT change the corner rise, which is set by the fan step alone.

Measured, sweeping the curvature amplitude on the generic 9-vane carrier (analytic flat slabs, 2754 points per side, exact):

| amp | normal step | perp offset at root | crossing points |
|---|---|---|---|
| 0.25 | 0.58 deg | 1.59 mm | 6278 |
| 0.50 | 1.16 | 1.78 | 2692 |
| 1.00 | 2.25 | 2.16 | 844 |
| 2.00 | 4.06 | 2.86 | 57 |
| 3.00 | 5.36 | 3.46 | 1 |
| 4.00 | 6.25 | 3.99 | 0 |
| 6.00 | 7.27 | 4.82 | 0 |

W = 55 mm and fan step = 9.2 deg give a corner rise of 4.37 mm, so the crossover is predicted at an offset of 4.37 mm; it is
observed between 3.46 (one point) and 3.99 (zero), within 10-25 per cent, the residual being the vane's own direction tilt.

## A PROBE THAT SAMPLES THE WRONG PART OF A RECTANGLE REPORTS THE OPPOSITE OF THE TRUTH

Two earlier probes of this mechanism measured the CENTRE LINE of a pair and found a clean negative distance at every
curvature - including the curvature where 6278 sample points are inside a neighbour. The centre line never crosses; the
corners do. The probes were consistent, plausible, and exactly wrong. **Sampling has to cover the part of the geometry
where the failure can be, and for a rectangle under a relative rotation that part is the corner.**

## THE SCENE BUILD DOES NOT FIT IN ONE RUN

`import scenes.eagle` costs over 110 s before the caller runs (module-level sweeps), and the full build plus a four-view
render was killed at 112 s with no sheet written. The carrier fan is verified through `scenes/tail_probe.py`, which
re-derives the frame instead of importing the scene. **The scene itself has not been rendered with ETAILCARRY=1 yet, and
is not reported as built.**

## THE SCENE NO LONGER BUILDS ITSELF AT IMPORT

`scenes/eagle.py` ran `NET, V, F = build()` at module level, so `import scenes.eagle` cost over 110 s and every probe,
renderer and test that wanted one function from the file was killed before its own first line ran. That is the second
victim in one night of A MODULE THAT BUILDS ITS OBJECT AT IMPORT CHARGES EVERY IMPORTER. The build is now behind
`_build_once()`, reached through the module's `__getattr__` on the first access to `NET`, `V`, `F` or `EXTRA_PARTS`.
`egg()` is lazy the same way.

Measured: `import scenes.eagle` **0.075 s** (was over 110 s). A probe can now import the scene and call one function.

## THE FAN IN THE SCENE IS THE CARRIER'S

`EH=0.006 ETAILCARRY=1 python3 scenes/eagle.py`:
`tail fan on its carrier: 9 rectrices as BANDS on one carrier 284 mm wide (the fan, not one vane); lift to 11.2 mm;
end radii 263..385 mm` - then `stage 5 wing spread: 37 bones, 20986 verts, 42021 faces, volume 0.00857 m3, build h 0.0060`,
bbox length 0.563, height 0.464, width 1.075. The object builds with the general fan in it. `ETAILCARRY=0` restores the
hand-built fan.

## A SWEEP OF A MODULE CONSTANT IS NOT A SWEEP

I ran a validation of the corner-rise predictor across fan steps (20, 46, 80 deg) by setting `FR_SPREAD` between calls
and got **844 crossing points at every fan step** - identical numbers, because `feather_row` reads its parameters into
module constants AT IMPORT and setting the environment afterwards changes nothing. The predictor is therefore
**unvalidated across fan steps**; the one carrier it was fitted on (46 deg, 9 vanes) is the only evidence for it.
Fitting a law on one configuration and then "validating" it by moving a knob that is not connected is the same fault
class as the centre-line probe: plausible, consistent, and measuring nothing.

## THE CORNER-RISE PREDICTOR, VALIDATED PROPERLY: 7 OF 9, AND THE MISSES ARE AT THE BOUNDARY

Parameters passed as ARGUMENTS (the module reads FR_* into constants at import, so sweeping the environment measures
nothing - see above). Fan step swept 20 / 46 / 80 deg at curvature amps 1, 3, 6; predictor (W/2)*sin(fan step) against the
perpendicular offset:

| spread | step | fan rise | amp | offset | predicted | crossing pts | |
|---|---|---|---|---|---|---|---|
| 20 | 2.50 | 1.26 | 1.0 | 2.16 | clear | 838 | MISS |
| 20 | 2.50 | 1.26 | 3.0 | 3.46 | clear | 0 | OK |
| 20 | 2.50 | 1.26 | 6.0 | 4.82 | clear | 0 | OK |
| 46 | 5.75 | 2.91 | 1.0 | 2.16 | crosses | 838 | OK |
| 46 | 5.75 | 2.91 | 3.0 | 3.46 | clear | 4 | MISS |
| 46 | 5.75 | 2.91 | 6.0 | 4.82 | clear | 0 | OK |
| 80 | 10.00 | 5.04 | 1.0 | 2.16 | crosses | 893 | OK |
| 80 | 10.00 | 5.04 | 3.0 | 3.46 | crosses | 40 | OK |
| 80 | 10.00 | 5.04 | 6.0 | 4.83 | crosses | 1 | OK |

**7 of 9, and both misses are at the boundary and in the same direction**: the law says clear where a handful of points
still cross (838 and 4). So it is a good predictor of the boundary within about a factor of 1.7 in the offset, and it is
conservative in the wrong direction - it will pass a row that has a few crossing points.

**The camber term I tried does not fix it and makes it worse (6 of 9).** Measuring the carrier's surface drop across the
vane's own side edge, along the root normal, gives 4.1 to 14.8 mm - far larger than the fan term - and pushes every case
to "crosses". That is the wrong quantity: the vane is a flat rectangle in its own frame and does not follow the surface,
so the surface's own drop across the width is not a rise the offset has to absorb. Recorded because it is the obvious
next correction and it is wrong.

## THE CARRIER'S FAN IS IN THE OBJECT, AND ITS ROOT IS NOT ATTACHED TO THE RUMP

`EH=0.006 ETAILCARRY=1 python3 scenes/eagle_render.py scenes/eagle.py 63 side --w 500 --h 500 --tag tailcarry3`
wrote `sheet_tailcarry3_p63.png` (723.9 px/m, margin 6% each side). Read off the saved file: the label now reads
`side 723.9 px/m (body, feathers on, layer edges)` - the `[extras]` fix verified on a sheet; the caption band draws; the
50 mm bar draws; and the build log above the render confirms the fan is the carrier's (9 rectrices as BANDS on one
carrier 284 mm wide, lift to 11.2 mm).

**What the sheet shows and the numbers did not: the fan reads as a flat plate standing off the rump.** There is daylight
between the fan's leading edge and the body, and the fan's root plane meets the body nowhere. That is the wing-body
junction fault (a sheet meeting a solid: 30.27 mm gap, 24.38 mm of leading edge proud) reproduced on a second part. The
operator is correct in its own terms; the fan's root is simply not attached to the rump, and the fairing gap is now the
exam's top open item with two instances.

Timing, so sheets are sized to what fits: build 55.2 s; one view at 500 px, ss=2, 94 s end to end (5.35 M points, clay
2.2 s). Two views did not complete inside the window and wrote no sheet.

## A SHEET MEETING A SOLID IS A TOOLBOX PROPERTY, NOT TWO EAGLE FAULTS

Two parts, one mechanism: the wing's root stands 30.27 mm off the trunk with 24.38 mm of leading edge proud, and the tail
fan's root plane meets the rump nowhere. Neither is a fault of the part. **The operator that attaches a sheet to a solid
produces a near-miss, not an intersection, and the gap is what it produces.** So the wing gap stops being carried as an
eagle fault, and the fix - a tangential fairing from the sheet into the solid - is a toolbox item with two named
instances. The tail's gap has not been measured yet; it gets the same probe as the wing (nearest surface point on the
trunk at a station on the fan's root) and the two numbers are reported side by side. Same order: one operator behaviour,
one fix. Different orders: two behaviours and the second is the interesting one.

## A CAPTION BAND THAT DRAWS IS NOT A CAPTION THAT SAYS SOMETHING

`sheet_tailcarry3_p63.png` went out with the caption band reading **"test"** - a placeholder - because the run that
produced it was sized to fit a window and the band's structure, not its text, was what was being checked. Two separate
checks from now on: the band exists, and the band says the sentence. A sheet whose caption reads "test" is not a sheet,
and the structural check passing is exactly why it would have gone out.

Re-rendering it with the real sentence did not complete in two attempts (110 s each: build 55 s, render past the rest),
so the corrected sheet is the next run's first item at a coarser build cell, and the label prints the cell and the px/m.

## THE SILHOUETTE IS NOT AN EAGLE'S, AND THAT IS RECORDED RATHER THAN INTENDED

The rump is bulbous and the neck thin, so the side view reads closer to a pigeon than to an eagle. This is a proportion
question, not a toolbox one, and the exam does not turn on it - but it is written here so that nobody later assumes the
proportions were chosen.

## THE RUMP AND THE FAN'S GAP ARE ABOUT THE SAME FEATURE

"Bulbous rump" and "the fan's root plane meets the rump nowhere" are statements about the same place, so the proportion
note is not automatically innocent of the gap. What I can say now, before measuring: the fan's carrier is a plane through
the tail root with its own width and lift, built without any reference to the trunk's surface, so **the gap is produced by
the fan's construction and not by the body plan** - the body's curvature only decides how large the gap turns out to be.
The proportion of the rump changes the SIZE of the near-miss, not its existence. The measurement next run (the same probe
as the wing, side by side) will say whether the rump's bulge is what makes the tail's number larger or smaller than the
wing's, and that is the one thing the body plan can be blamed for.

## THE WINDOW IS FIXED BY SPLITTING BUILD FROM RENDER, NOT BY COARSENING THE CELL

Build 55 s plus render 55 s does not fit one 110 s window, and coarsening EH to 0.010 buys tonight's sheet by changing the
thing being measured. The fix is to save the built scene after the build and reload it in a second call, so the render gets
a whole window at the cell that is actually wanted. EH=0.010 is used tonight only with the cell and px/m printed in the
label, and the save-and-reload path replaces it as soon as it is on the tree.

## A CAPTION THAT IS CLIPPED IS AS BAD AS A PLACEHOLDER, AND SO IS A LABEL THAT IS

Two more faults of the same family, both caught by reading the saved file rather than by the code:

- The first re-render with the real sentence drew it as ONE line at a fixed band height, so it ran off the right edge and
  ended at "the tail fa". A caption cut in half says nothing and does not look cut. The band now wraps to the sheet's
  width and grows to the number of lines it needs, and the run prints how many lines and how many characters per line.
- The panel label then read `side 731.5 px/m cell 10.0 mm (body, feathers on, layer edges)` and ran past the panel's own
  edge - the same fault in the label. The tokens are now short (`+feathers`, `+edges`) and the label fits.

`sheet_tailfinal_p69.png` (EH=0.010, cell 10.0 mm, 731.5 px/m, side view) is the corrected sheet: caption complete on
three lines, cell and px/m in the label, 50 mm bar drawn. **Three checks on any sheet before it is sent: the band exists,
the band says the sentence, and nothing on the sheet is cut off.**

## THE FAN WAS MISPLACED BY A BAND-PARAMETER BUG, NOT BY A SHEET-TO-SOLID GAP

I reported the tail fan as the second instance of the sheet-to-solid near-miss. **That was wrong, and the correction is
mine.** `inherit1._bilinear` takes its v parameter in **[0, 1]** and CLIPS anything outside it. Every caller here expressed
its band in the carrier's GEOMETRIC v units, [-1, 1]. The consequence, silent and complete:

- the vanes on the negative side of the fan were clipped to the carrier's v = 0 edge and **collapsed to a line**;
- the vanes on the positive side kept only the part of their band that fell inside [0, 1] - half their width;
- so the "fan" was a stack of degenerate sheets near one edge of the carrier, which is why it read as a detached plate in
  the render and why its nearest vertex sat 75.4 mm from the tail root instead of 6.6 mm.

The fix is one line per caller: `c01 = 0.5 * (1 + c)`, `half01 = 0.5 * half`. Checked on the built grids: the nine vanes
now sit at mean lateral y of -52.3 to +52.9 mm, each 58 mm wide at the root, across a carrier 264 mm wide. `sheet_vfix2_p71`
shows the fan meeting the rump, stepped tips and all.

**What this does and does not change.** The clearance result is unaffected: an offset family gives exactly thickness + gap
wherever two bands overlap, and that identity holds whatever the bands' parameter values are - 1.00x on all pairs before
and after. What was wrong was the LAYOUT, and with it every statement about the fan's position, including the one I made
about the gap. The tail's root gap has NOT been measured and the sheet-to-solid item now has **one** instance, the wing's,
not two.

**The rule:** a parameter domain is part of an operator's contract, and a clip at the boundary turns an out-of-domain call
into plausible geometry instead of an error. The cheapest detector was the render - a fan that is not a fan looks wrong
long before any number does - and the cheapest confirmation was a probe that measured where the geometry actually sat
(75.4 mm from its own root) rather than what it measured.

## THE JUNCTIONS, MEASURED ON THE FIXED TREE

**The tail fan is connected.** `scenes/fan_root_probe.py` (new): same probe as the wing, but for a part that is not a
bone, with the root ring taken as the first 10 mm of the part's own geometry - NOT a sphere around its origin, because a
fan's root ring is spread laterally by half the fan's width, so a sphere either misses the ring or swallows the fan.
Result at EH=0.010: 68 points in the root ring, nearest point 6.9 mm from the fan's origin, **0 of 68 outside the trunk,
root buried 33.78 mm inside.** No gap. The tail fan was never a near-miss.

**The wing's gap is cell-dependent.** `humerusR` against `trunk`, root region u 0..0.30:

| cell | GAP | leading edge proud | root-ring points outside |
|---|---|---|---|
| fine (the number quoted all night) | 30.27 mm | 24.38 mm | 157 of 224 |
| 10.0 mm | 65.18 mm | 17.68 mm | 201 of 224 |

The gap roughly doubles at the coarser cell while the leading-edge figure falls by about a quarter. The band-parameter bug
did not touch the wing root - it is a bone, not a band - so this is the field's accuracy away from the surface plus a
coarser ring sampling. **The near-miss is real at any cell (201 of 224 root-ring points outside), but its SIZE is not one
number, and 30.27 mm must carry its cell from now on or be dropped.**

**The sheet-to-solid item therefore reads:** one real instance (the wing root), size 30 to 65 mm depending on the cell,
and one part wrongly accused (the tail fan, buried 33.78 mm deep). A single number that a coarser cell doubles is not a
finding; a range with its dependence stated is.

## THE WING GAP DID NOT MOVE WITH THE CELL - IT MOVED WITH THE CAP

Measured on the current tree, humerus against trunk, root region u 0..0.30:

| cell | GAP | leading edge proud | root-ring points outside |
|---|---|---|---|
| 6.0 mm | 65.18 mm | 17.68 mm | 201 of 224 |
| 10.0 mm | 65.18 mm | 17.68 mm | 201 of 224 |

**Identical at both cells**, so the cell is not what changed. The 30.27 mm / 24.38 mm / 157 of 224 quoted earlier tonight
was measured on an EARLIER TREE, and the tree changed underneath it: `c4b7ff7` made the cone gate plus golden-section cap
tip search the default, and `051e791` restored that search's answer after `5a3116d` had discarded it. The humerus's root
end is a cap, so the wing's root cap is exactly what those commits changed.

**So the statement the instrument supports is:** 201 of 224 root-ring points lie outside the trunk - the FRACTION is
stable, and it is the claim; the gap is 65 mm on the current tree at every cell tested, and the 30 mm figure is withdrawn
because it does not reproduce. A number that changes when the cap does is a reading of the cap, not of the wing.

## THE ROW'S NUMBERS DO NOT MOVE ON THE FIXED BANDS

Re-run after the band-parameter fix, 6 vanes, 46 deg, 300 x 55 mm, gap 0.200 mm, exact flat slabs for crossing and the
band functions for clearance:

| row | worst clearance | crossing points |
|---|---|---|
| A, per-sheet | +0.656 mm = **3.28x** | **2207** of 27540, all five pairs |
| B, inherited | +0.200 mm = **1.00x** | none by construction |

So the bug changed the LAYOUT and not the two numbers, which is the expected outcome and worth stating: an offset family
gives exactly thickness + gap wherever two bands overlap, whatever the parameter values are, and the per-sheet row's
crossing and its 3.28x come from its own construction, not from the carrier's parameterisation. The band fix is a
position fix.

The shell test (`bool1.inside`) is now OFF by default (`FR_SHELL=0`) rather than crashing the script: it failed its own
control (9 of 416 inside at a 5 mm separation) and the inherited row needs no test at all.

## A NEW PROVENANCE AXIS: THE CAP STATE

Every junction number measured before `c4b7ff7` is incomparable with every one after it, because the cap state is a
configuration that the junction measurement does not pin. It sits beside the axes already carried (cell, sweep path,
frame, sampling) and it is the one most likely to bite, because the cap chain was closed tonight and everything
downstream of it now has a before and an after: the wing root read 30.27 mm with 24.38 mm of leading edge proud before,
and 65.18 mm with 17.68 mm after, at the same cell and on the same probe.

**What survives the axis is the fraction: 201 of 224 root-ring points outside the trunk, unchanged across two tree states
and every cell tested.** The fault is real and robust; the millimetres are a reading of what the cap was doing that night.
Any junction report states the commit it was measured on from now on.
## THE MILLIMETRES ARE A FAR-FIELD MAXIMUM, NOT A DISTANCE (correction from the probe's author)

`junction_probe`'s GAP is the largest distance from the member's surface to the host's surface over the root region,
read from the host's FIELD, and the root-ring points that are outside sit tens of millimetres out - the first-order far
field. A cap change is a change to exactly that far field. That is why the number moved by more than a factor of two
while 201 of 224 did not: the topology agreed and the far-field model changed underneath it.

So the claim is: **201 of 224 root-ring points outside the host, stable across tree states and cells; the gap is a
FAR-FIELD MAXIMUM of 65 mm on the current tree, not a true surface distance; 30.27 mm is withdrawn.** Weaker about the
millimetres, stronger about the fault, and that is the right trade.

The probe now prints `cap`, `cap_follow` and `tip_search` before it measures, so the cap state travels with the number
instead of depending on the reader to remember which night it was taken.
## A SECTION IS NOT A VIEW, AND THE CUT REFUSES THE FEATHER: THE VANE IS NOT A SOLID

Asked for the fifth panel, I rendered the side view with the body dropped (`--show extras`), which is the only camera
placement that looks down the span. It does not show a section. Looking along the span projects the whole wing onto its
thickness: the feathers read as one band 469 mm long and about 20 mm tall, which is the planform EDGE-ON plus the lift,
not a chord-thickness section at a station. No camera can produce a section, because a section is a CUT, not a view.

The toolbox has the operator: `bool1.cut_plane(M, point, normal, keep='below', cap=True)`. It refuses every feather
vane:

    bool1.InputError: operand A is not a valid solid: 35 edges with inconsistent winding (some faces are flipped
    relative to neighbours)

Measured on the built scene, cell 10.0 mm, parts 11 (right wing outermost primary) and 17 (its mirror), EH=0.010:

| part | verts | faces | edges | non-manifold | inconsistent winding |
|---|---|---|---|---|---|
| 11 | 216 | 428 | 642 | 0 | **46** |
| 17 | 216 | 428 | 642 | 0 | **46** |

`bool1.validate` reports 35 on the same parts; my count is 46 of 642 raw edges before its weld and degenerate
tolerance. Both numbers are the same fault; the count is instrument-dependent and the verdict is not.

**The flipped faces are not a tip defect.** Their edge midpoints span the vane's whole length (y 0.5295..0.8292, the full
300 mm) and its whole thickness (z 0.2965..0.3170), all at valence 2. A rounded tip built wrong would cluster at one end;
this is scattered through the sheet.

**It is not the carrier dispatch either.** `ETAILCARRY=1` (the fan as BANDS through `inherit1.from_carrier`) and
`ETAILCARRY=0` (the fan built by hand) give the SAME 216 verts, 428 faces and the SAME 35 invalid edges. The two paths
share the sheet's own mesh, so the fault is in the sheet net's `mesh()`, downstream of both the carrier parameterisation
and the fan layout - which is why the band-parameter bug could be fixed without touching it.

What this costs, and it is the reason it matters more than a cosmetic winding: a non-solid is refused by every solid
operation. No boolean, no cut, no section, no volume, and **no meaningful inside/outside** - so the shell test's failed
control (9 of 416 inside at a 5 mm separation) is most likely not a weak instrument but a membership test run on an
object whose inside is undefined. The fairing at the wing root, the section vocabulary and the membership instrument all
sit downstream of this one fault.

Also measured this run, on the same cell: **the render is killed by memory with no error.** 900 x 900 at ss=2 dies at
exit 137 (SIGKILL) about 3 s into the render, after the build printed "mesh 7258 verts 14557 faces built in 36.3 s" and
the bounds - nothing on stdout says why, and the file is simply absent. 560 x 560 at ss=1 renders the same scene in 63 s
(2.5 M splat points, median radius 1.0 px). The render's memory scales with W x H x ss^2 with no ceiling and no message,
which is the CLIP's class of fault again: a failure that looks like success unless you check for the file.
## THE VANE WAS NOT A SOLID: TWO RIM LOOPS BACKWARDS, AND IT WAS MY CODE, NOT THE TOOLBOX

Correcting the entry below: I attributed the inconsistent winding to "the sheet net's mesh()". That was wrong. The feather
parts never go through skin1's `Network.mesh()`; they are built by `_vane` in `scenes/eagle.py`, a 20-line closed-shell
helper written in this session. **The fault is object-side code, so it is not a toolbox gap and does not belong in the
toolbox's column.** What it does belong in is the list of things the exam found about its own construction.

Reproduced with no scene and no curvature: a flat 5 x 4 grid through the same face list gives 76 faces and 16
inconsistent-winding edges; a curved 26 x 8 grid gives 828 faces and 66. All of them involve rim faces (14 grid-rim and
2 rim-rim on the flat case). The cause, both parts of it:

1. **Two of the four rim loops were traversed the wrong way round.** With `N = du x dv` the CCW boundary of the (u,v)
   square seen from `+N` is: j=0 with i increasing, i=nu-1 with j increasing, j=nv-1 with i DECREASING, i=0 with j
   DECREASING. The old list ran loops 1 and 4 forward.
2. **Every rim quad was wound the same way as the surface it sits on** instead of opposite to it, so each rim face
   traversed its shared edge in the same direction as the grid face beside it.

Either one alone is enough to make the mesh non-orientable, and each was invisible on its own: fixing only the loops left
the count at 16, and fixing only the rim winding left it at 16. The tell that the loops were wrong was the SIGNED VOLUME:
the flat 1 m x 1 m x 1.2 mm sheet read 4.0e5 mm3 instead of 1.2e6 mm3, and it read 1.2e6 the moment the loops were
turned round - a number that cannot be right for a mesh whose faces disagree.

With both fixed, on the flat and the curved grid: 0 inconsistent edges, 0 non-manifold, correct positive volume. On the
built scene at cell 10.0 mm, parts 11 and 17 now pass `bool1.validate` as VALID solids, and `cut_plane` cuts them:

    CUT at y = 0.70 on the outermost primary: 32 capped faces, area 25.7 mm2, chord(x) 37.38 mm, thickness(z) 0.87 mm

The chord is under the vane's 55 mm and the thickness under its 1.2 mm because the plane is perpendicular to y and the
vane's axis is swept, so the cut is oblique - the section is real and measurable, which is the point.

**Four things were waiting on this and can move now**: the section (a cut, not a view), volume, membership - the shell
test's 9 of 416 was a membership test on an object whose inside was undefined - and the wing-root fairing.

## THE RENDER REFUSES WHAT IT CANNOT FINISH

`eagle_render.py` now estimates W x H x ss^2 pixels and REFUSES to start above `RENDER_PX_CEILING` (default 1.2 M px),
printing the estimate, the ceiling and the two measured points: 0.31 M px renders here in 63 s, 3.24 M px is killed by
the box at exit 137 with nothing on stdout and no file. A silent death is worse than a refusal, and the ceiling is
provisional between two measured points rather than derived.
## THE REAL GAP IS THAT THE TOOLBOX HAS NO THIN-SHELL OPERATOR, SO EVERY SCENE WRITES ONE AND THEY ARE BOTH WRONG

The row probe's vanes are built by a SECOND closed-shell helper, in `scenes/feather_row.py`, and it is wrong in a
different way from `eagle._vane`: it closes only the two i-direction rims and never closes the j=0 and j=nv-1 sides at
all, so its "closed thin shell" is an open sleeve. `bool1.inside` refuses it by name rather than answering:

    bool1.InsideUncontrolled: a point stepped 1-5 percent of a face width inward from the largest face does NOT read as
    inside (inverted orientation?); the test cannot distinguish its own control, so no count from it is a measurement

That is the anti-clip behaviour working exactly as it should, and it settles the 9 of 416: the number was never a
measurement, because the object it was asked about had no inside.

So the finding is not that an engine is broken. **`inherit1.from_carrier` returns grids, and turning a grid into a closed
thin solid is 20 lines that every scene writes for itself - and both copies in this repo are wrong.** The toolbox owns the
surface and owns the boolean, and it owns nothing that joins them. A `sheet_from_grid(P, N, thickness)` in core, with
`bool1.validate` and a signed-volume check in its own test, would have caught both faults before either scene existed.

The check that finds it in one line is the signed volume: a closed, consistently wound solid has positive volume equal to
its area times its thickness, and a 1 m x 1 m x 1.2 mm sheet reads 1.2e6 mm3 when it is right and 4.0e5 when two rim
loops are backwards.
## THE CUT READS THE LOCAL THICKNESS TO 0.6 PER CENT, AND THE TAPER IS NOT PROPORTIONAL

The section at a station, measured on the capped cut face of the outermost primary (part 11, cell 10.0 mm, EH=0.010,
plane perpendicular to the span), with the principal axes of the cut face rather than its x and z projections:

| station y | % of span | chord | thickness | area |
|---|---|---|---|---|
| 0.545 | 5 | 50.0 mm | 0.93 mm | 46.4 mm2 |
| 0.620 | 30 | 42.6 mm | 0.76 mm | 35.7 mm2 |
| 0.700 | 57 | **37.38 mm** | **0.86 mm** | 25.7 mm2 |
| 0.780 | 84 | 30.2 mm | 0.60 mm | 17.1 mm2 |
| 0.825 | 99 | 9.6 mm | 0.07 mm | 0.7 mm2 |

The scene builds the vane's thickness as a LENS that tapers outboard: `Tv = th*sqrt(1-(2q-1)^2)*(1-0.7 s) + 0.12 th`, so at
s = 0.57 on the centre line the design thickness is **0.865 mm** and the cut reads **0.86 mm** - agreement to 0.6 per
cent. The section instrument is therefore validated against the construction it is measuring, which is the check the
0.87 mm reading needed before it could be trusted.

**And it kills the proportional-taper reading.** The design tapers the chord from 55 mm to 35.75 mm over the span (0.65)
and the thickness from 1.344 mm to 0.504 mm (0.375): the thickness tapers about twice as fast as the chord. The two ratios
looked close only because 0.87/1.2 used the NOMINAL 1.2 mm, which is not the root thickness - the lens adds 0.12 th and
the root is 1.344 mm. A ratio computed against a nominal parameter is not a measurement of the object.

So the caption may say: this panel is a section at 57 per cent of the span; chord 37.4 mm, thickness 0.86 mm, and the cut
agrees with the built thickness to 0.6 per cent. It may not say the section scales proportionally.
## THE OPERATOR EXISTS NOW, AND ROW B'S CONTROL PASSES

`core/inherit1.sheet_from_grid(P, T, N=None)` is the operator the repo was missing: a mid-surface grid in, a closed
thin solid out, with the winding rule written in the docstring and the reason it is written down (two hand-written
copies in this repo, two different faults). `core/test_sheet_solid.py` asserts the two checks that cannot be fooled:

    flat 5x4         faces   76  inconsistent 0  non-manifold 0  volume 1200000.000 mm3  expected 1200000.000  PASS
    curved 26x8      faces  828  inconsistent 0  non-manifold 0  volume   21803.403 mm3  expected   21804.202  PASS
    curved, lens T   faces  828  inconsistent 0  non-manifold 0  volume   10693.340 mm3  expected   10693.732  PASS

Both scenes now delegate to it: `eagle._vane` and `feather_row.slab` are three-line wrappers, so there is one
implementation and one test instead of two implementations and no test.

**And the control that could not be built now runs and passes.** Row B, 2074 re-sampled points per vane per direction
through `bool1.inside`:

    TOTAL 0 sample points inside a neighbour  (no crossing found, both directions)

So the inherited row is non-crossing by membership as well as by construction, the instrument was never the problem,
and the 9 of 416 is explained completely: it was a membership test on an object with no inside.
## THE SECTION PANEL, AND THE MEMORY CEILING'S SECOND TERM

`scenes/eagle_section.py` cuts the wing feather row at a station with `bool1.cut_plane` and exposes the capped pieces to
the renderer, so the sheet can show a section at all. At y = 0.70 m, cell 10.0 mm, EH=0.010:

| part | chord | thickness | area |
|---|---|---|---|
| 11 (outermost) | 37.38 mm | 0.862 mm | 25.65 mm2 |
| 12 | 36.94 mm | 0.835 mm | 24.26 mm2 |
| 13 | 37.06 mm | 0.759 mm | 22.65 mm2 |
| 14 | 37.54 mm | 0.672 mm | 20.37 mm2 |
| 15 (innermost) | 23.72 mm | 0.509 mm | 8.71 mm2 |

The panel (`renders/eagle/sheet_section_p01.png`, 520 x 520, 2333.9 px/m) shows the five sections stacked. What it does
NOT show is the sharpening: at 2334 px/m a 0.5-0.86 mm thickness is 1.2-2 px, so the taper is a caption fact and not a
visual one. A panel that is meant to show a thickness needs a frame fitted to the sections, not to the row.

**The memory ceiling needs a second term.** The render cost is W x H x ss^2 x PPX^2, because the sampler lays PPX points
per pixel each way. 560 x 560 at ss 1 rendered the whole scene in 63 s at PPX 4, then was killed at PPX 4 on a SMALLER
object with the box otherwise loaded; 520 x 520 at PPX 2 is 4x cheaper and renders in 43 s. So the pre-flight now tests
the product, and the honest reading of the two points is that the margin between "works" and "killed" is real rather
than safe - the same settings worked once and failed once.
## A STATION IS A PARAMETER, A FRACTION OF THE OBJECT IS THE GEOMETRY

The first section table was cut at one y and read as a row: chord 37.4 to 23.7 mm, thickness 0.862 to 0.509 mm, and a
caption saying the row sharpens inboard. **It was not a comparison at all.** The vanes are different lengths, so y = 0.70
is 57, 62, 70, 81 and 96 per cent of five of them and 119 per cent of the sixth - past its own tip, which is why only
five rows appeared and should have been the alarm.

Cut at the SAME FRACTION of each vane's own span (50 per cent), cell 10.0 mm, EH=0.010:

| part | span | chord | thickness | t/chord |
|---|---|---|---|---|
| 11 outermost | 300 mm | 38.50 mm | 0.915 mm | 2.38% |
| 12 | 279 mm | 38.94 mm | 0.934 mm | 2.40% |
| 13 | 254 mm | 40.52 mm | 0.928 mm | 2.29% |
| 14 | 224 mm | 43.43 mm | 0.960 mm | 2.21% |
| 15 | 191 mm | 48.19 mm | 0.958 mm | 1.99% |
| 16 innermost | 157 mm | 55.74 mm | 0.975 mm | 1.75% |

So at equal fractions the chord GROWS inboard (38.5 to 55.7 mm), the thickness is nearly flat (0.915 to 0.975 mm), and
t/chord FALLS from 2.38 to 1.75 per cent inboard: the outer primaries are long and narrow and proportionally blunter, the
inner ones short and broad and proportionally sharper. Neither of the two sentences the table first produced survives.

The earlier spanwise sweep (5, 30, 57, 84, 99 per cent; chord 50.0 to 9.6 mm; thickness 0.93 to 0.07 mm) is NOT affected:
it was one vane, part 11, swept along its own span. The 0.6 per cent validation of the cut against the lens formula was
made at one station on that same vane and stands.

## ONE FRAME CANNOT DO BOTH JOBS, AND AT 520 PX IT DOES NEITHER

The equal-fraction panel (`renders/eagle/sheet_section_p01.png`) is not usable: the cut pieces extend from the cut back to
the wing root, so the frame is set by that extent, the sections land in a corner (margins 0.027 left against 0.514 right,
and the renderer warned "subject within 3% of the frame edge"), and at 797.6 px/m a 0.92 mm thickness is 0.7 px. The fix
is the frame rule, not the scene: a row-scale frame with the cut marked, and an inset fitted to the sections, as the
stair's two stations do. Not done yet.
## THE WING ROOT IS NOT 65 MM AWAY: IT IS WITHIN 5.4 MM AND PARTLY INSIDE

Measured with the instrument that owns the question - exact point-to-triangle distance from the part's root-ring points
to the BUILT BODY MESH, plus `bool1.inside` on the same mesh, cell 10.0 mm, EH=0.010, root ring = the first 10 mm of each
primary along its own span:

| part | ring pts | surface distance, median (min..max) | inside the body |
|---|---|---|---|
| 11 outermost | 12 | 2.75 mm (0.43..5.37) | 0 of 12 |
| 12 | 12 | 1.17 mm (0.29..5.25) | 2 of 12 |
| 13 | 8 | 0.60 mm (0.41..1.90) | 8 of 8 |
| 14 | 6 | 1.01 mm (0.57..1.90) | 6 of 6 |
| 15 | 4 | 0.13 mm (0.06..0.91) | 2 of 4 |
| 16 innermost | 6 | 1.62 mm (0.53..3.23) | 0 of 6 |
| **all** | **48** | **1.42 mm median, 5.37 mm max** | **18 of 48** |

So the wing root does not float 65 mm out in space. It sits within a few millimetres of the trunk, with 18 of its 48
ring points actually inside the body and every outside point within 5.37 mm of the surface. **The 65 mm is a far-field
maximum read from the host's first-order field at points tens of millimetres out; it is not a separation and it was never
comparable with one.** The fraction 201 of 224 and the field's 65 mm are both true statements about the FIELD; neither is
a statement about the geometric distance.

Error bound, and it matters here: the distance is to the FACETED body at cell 10.0 mm, whose faceting error is of the
order of the cell, so read the 5.37 mm as "within a few millimetres" and not as a precise 5.37. The inside/outside count
is exact for the faceted mesh.

**The job changes shape.** It is not filling a 65 mm hole. It is making a root that already overlaps the body into a
TANGENTIAL junction - and 18 of 48 points inside with the rest within 5 mm means the geometry is nearly there and the
missing thing is the fairing where the sheet crosses the surface, not a translation of the wing.

The earlier probe that reported "1.5 to 5.4 mm to the nearest body vertex" is withdrawn with its reason: a nearest-VERTEX
distance is not a surface distance, and its root-ring selector picked the TIP on the mirrored wing (294.3 mm on all ten
points of part 17). Both faults are named here so the next person does not rebuild them.
## THE TWO ENDS OF THE ROW ARE TWO DIFFERENT PROBLEMS

The inside/outside column is bimodal - 0 of 12, 2 of 12, 8 of 8, 6 of 6, 2 of 4, 0 of 6 - so the root enters and leaves
the trunk at the ends of the row, which is what a straight root line crossing a curved trunk does. But "buried" and
"needs a fairing" are not the same question, and the angle between the sheet's normal and the body's normal at the
nearest body face answers the second one (0 deg = the sheet lies in the surface, 90 deg = it meets it edge-on):

| part | points | sheet-vs-body normal angle, median (min..max) |
|---|---|---|
| 11 outermost | 12 | 23 deg (12..84) |
| 12 | 12 | 44 deg (5..77) |
| 13 | 8 | 26 deg (4..77) |
| 14 | 6 | 75 deg (11..80) |
| 15 | 4 | 84 deg (80..87) |
| 16 innermost | 6 | 87 deg (72..89) |
| all | 48 | 52 deg median, 87 deg p90, 89 deg max |

So the OUTER end meets the body close to tangentially (23 deg median) and the INNER end meets it edge-on (84 and 87 deg).
Those are different faults: a nearly tangential junction needs little or nothing, and an edge-on one is exactly what a
fillet is for. **The fairing is a job at the INNER end of the row**, and the buried middle needs nothing at all.

Caveat on the instrument: the body's normal is the nearest FACETED face's normal at cell 10.0 mm and the sheet's normal
is a mean over its faces within 4 mm, with 4 to 12 points per part, so the medians are coarse and an angle near 0 deg is
the fragile end. The 84-87 deg readings are the robust ones because they are near the maximum.
## THE FAIRING IS NOT A MISSING OPERATOR: IT IS AN OPERATOR WHOSE GRID CANNOT CARRY THE SCALE RATIO

`core/blend1.py` already does what I was about to build: a concave junction blend between two arbitrary solids, with the
radius bounded by a MEASURED feature size, a named refusal (`BlendRefused`) that carries r, the cap, the feature size and
where, and a `tangency()` and `junction_points()` to go with it. So the exam's last item is not a gap in capability.

It is a gap in COST, and the arithmetic is decisive. `CAP_FRACTION = 0.5` caps r at half the feature size, and the
feature size at this junction is the sheet's own thickness; `MIN_CELLS = 3.5` requires h < r / 3.5. With the measured
thicknesses from this session:

| sheet | r cap | h must be under | uniform grid over the body bbox (0.628 x 1.658 x 0.471 m) | memory at 8 B/cell |
|---|---|---|---|---|
| 0.509 mm (innermost) | 0.2545 mm | 0.0727 mm | 8637 x 22802 x 6478 = 1.28e12 cells | **10 TB** |
| 0.862 mm (outermost) | 0.4310 mm | 0.1231 mm | 5100 x 13465 x 3825 = 2.63e11 cells | **2 TB** |

A 0.5 mm sheet on a 1.66 m body is a scale ratio of about 3300:1, and a uniform grid is sized by the FINEST feature. That
is the whole finding: the operator is right and its domain is the uniform grid.

And the module already contains the machinery that would fix it - `refine_curve(A, B, P, h, iters)`,
`curve_radii(A, B, h, win=None, max_pts)` and `masked_pop(..., window=None)` all take a window or work on the junction
CURVE - but `blend(A, B, r, h, policy, coarse)` takes whole solids and no window, so the local path is not reachable
through the entry point that does the blend. **The general capability this exam asks for is a scale-separated field (or a
blend driven by the junction curve with a local parameterisation), not another blend.**

So the column's last item changes from "the toolbox cannot fair a sheet to a solid" to "the toolbox can fair it and cannot
afford it, and it already owns the pieces that would make it affordable".
## THE PRIMARIES ARE NOT ON THE TRUNK AT ALL: EVERY ROOT RING IS ON `handR`

The nearest bone field for every root-ring point of all six primaries, cell 10.0 mm, EH=0.010:

| part | nearest bone | points | nearest-field median |
|---|---|---|---|
| 11 | handR | 12 of 12 | 1.9 mm |
| 12 | handR | 12 of 12 | 1.3 mm |
| 13 | handR | 8 of 8 | 2.3 mm |
| 14 | handR | 6 of 6 | 1.8 mm |
| 15 | handR | 4 of 4 | 0.1 mm |
| 16 | handR | 6 of 6 | 1.6 mm |

**Not one point of any primary's root is nearest the trunk.** They are all on the hand bone, 0.1 to 2.3 mm from its
field. So the feather row has no sheet-to-solid gap at all: it is rooted on the wing it belongs to, and the "87 degree
junction with the trunk" in the entry above is a junction with the WING TUBE around `handR`, which is where a primary
should come out.

This also reframes the exam's headline. `junction_probe scenes/eagle.py humerus trunk` measures the HUMERUS's root
against the TRUNK - the shoulder - not the feather roots, and its 65 mm / 201 of 224 is a statement about the shoulder
bone's root ring. The primaries were never in that measurement, and neither the 65 mm nor the fraction says anything
about them.

**What is left of the fairing item**: nothing at the feather row. If there is a sheet-to-solid instance on this bird it is
the shoulder, which the skin engine owns through its FILLET, not a feather-to-body junction. The next check is whether the
humerus's root ring sits inside the built body mesh - the same instrument used above - and if it does, the fairing item
closes as "no instance on this bird" rather than "one instance, 65 mm".

The lesson, and it is the sharpest of the night: several hours went into a junction whose host was never the host. The
root-ring points were never compared with the bone they are actually rooted on until now, and one `argmin` over the bone
fields would have said so at any point.
## EVERY PROBE PRINTS WHICH HOST IT MEASURED

`junction_probe` now stamps its own output with the host the number is about AND the nearest bone field over the same
root region, with the member's own field excluded (a bone's root-ring points lie on its own surface, so its own field is
trivially nearest and says nothing). If the two disagree the probe prints a warning that the number is a far-field
distance about a host the part may not touch.

Re-run on the humerus against the trunk, cell 10.0 mm, EH=0.010:

    humerusL against trunk, root region u 0..0.30, 224 surface points (201 outside the host)
      HOST STAMP: this measurement is about trunk. The nearest bone field over the same root region is trunk x224.
      GAP: 65.18 mm at [0.121 -0.104 0.333], 50 mm from the root along the path

So for the SHOULDER the host was right and the number stands as what it is: the humerus's root ring against the trunk.
The stamp exists because the same instrument, aimed at the primaries, would have printed a 65 mm about a trunk those
feathers never touch - and would have been correct about the field and wrong about the object for hours.
## THE SHOULDER IS JOINED, SO THE FAIRING ITEM HAS NO INSTANCE ON THIS BIRD

The humerus's root region - the bone axis sampled at 1 mm for the first 20 mm from its trunk end, 15 points per side -
against the BUILT BODY MESH, exact point-to-triangle distance and `bool1.inside`, cell 10.0 mm, EH=0.010:

| bone | points | surface distance, median (min..max) | inside the body |
|---|---|---|---|
| humerusR | 15 | 16.27 mm (12.42..21.55) | 15 of 15 |
| humerusL | 15 | 16.12 mm (11.96..21.65) | 15 of 15 |

The humerus's root is 12 to 22 mm INSIDE the body on both sides. The shoulder is joined, the skin engine's FILLET owns
it, and the feather row is rooted on `handR` at 0.1 to 2.3 mm. **There is no sheet-to-solid instance on this bird.**
The item closes as a clean negative, which is the better result: it says the sheet-to-solid problem lives in the engine
and not in the eagle.

---

# THE EXAM'S RESULT: THE GAP LIST

Asked for a bird built only from general engines, as an exam of the toolbox. The list is what the bird found, and it is
short because every failure this night traced to object-side code or to a number read as something it was not.

**1. NO ENGINE IS BROKEN, AND THAT IS THE HEADLINE.** Nothing in `skin1`, `multiscale1`, `join1`, `fiber1`, `branch1`,
`inherit1` or `bool1` produced a wrong answer. `bool1.validate` refused a non-solid by name, `bool1.inside` refused an
undefined inside by name and said "no count from it is a measurement", and `blend1` refuses a radius above its measured
cap. The instruments held.

**2. A MISSING GRID-TO-SOLID OPERATOR - the one real gap, now closed.** `inherit1.from_carrier` returns grids and nothing
in core turned a grid into a solid, so every scene wrote its own twenty lines and BOTH copies in this repo were wrong in
different ways: one had two of four rim loops backwards and wound every rim quad with its surface (46 of 642 edges
inconsistent, 0 now), the other never closed two of the four sides and shipped an open sleeve. Fixed in core as
`inherit1.sheet_from_grid` with `core/test_sheet_solid.py` (zero inconsistent edges, volume = area x thickness on flat,
curved and lens-thickness sheets) and both scenes reduced to three-line wrappers. Commits be378aa, 583284b.

**3. A BLEND THAT CANNOT AFFORD THE SCALE RATIO.** `blend1.blend` exists and is well specified - measured feature size,
`CAP_FRACTION = 0.5`, `MIN_CELLS = 3.5`, a named refusal carrying r, the cap and where. At this bird's ratio it cannot
run: a 0.509 mm sheet needs h < 0.0727 mm, which over a 0.628 x 1.658 x 0.471 m body is 1.28e12 cells, **10 TB**
(2 TB for the 0.862 mm outermost vane). The module already owns the machinery that would fix it - `refine_curve`,
`curve_radii(win=)`, `masked_pop(window=)` - and `blend()` is the whole-solid uniform-grid path with no window. **The
capability the exam asks for is a scale-separated field, or a blend driven by the junction curve locally, not another
blend.** Commit bd43f7b.

**4. THE RENDER HAS NO MEMORY CONTRACT.** A render is killed by the box at exit 137 about three seconds in, with nothing
on stdout and no file written - the clip's class of fault in the render code. Cost is W x H x ss^2 x PPX^2; the same
settings rendered the whole scene once and were killed on a smaller object the next time, so the margin is real but not
safe. `eagle_render.py` now estimates and REFUSES above `RENDER_PX_CEILING` instead of dying silently. Commits 086e2ad,
75bc901.

**5. A SECTION IS A CUT, NOT A VIEW.** No camera can show a section: looking along the span projects the whole wing onto
its thickness and gives the planform edge-on. `bool1.cut_plane` produces the section once the part is a solid, and with
the winding fixed it does. The sheet vocabulary needs a cut panel, not another view. Commit 1a2985f.

**6. A PARAMETER IS NOT A GEOMETRY - the house rule, three instances in three files.** The nominal 1.2 mm thickness is
not the root's 1.344 mm (the lens adds 0.12 th). The 65 mm "gap" is a far-field MAXIMUM, not a distance: the real
separation is 1.4 mm median, 5.37 mm max, and 18 of 48 root-ring points are inside. A fixed y is not a fixed place on
five vanes of different lengths: it was 57 to 96 per cent of their spans, and the table it produced was five samples of
one lens.

**7. HOST PROVENANCE.** A field-based gap is happy to be large about a host the part never touched. Every probe must print
which host it measured: `junction_probe` now stamps the host and the nearest bone field over the same root region, with
the member's own field excluded, and warns when they disagree. Commit 68ae58f.

**8. THE CAP STATE IS A PROVENANCE AXIS** beside cell, sweep path, frame and sampling: every junction number before
`c4b7ff7` is incomparable with every after. The probe prints cap, cap_follow and tip_search before it measures.

**9. THE BIRD'S OWN SILHOUETTE FAULT IS STILL OPEN**: bulbous at the rump, thin at the neck, and the rump is where the
tail fan meets the body, so the two are one feature. Recorded so nobody later assumes it was intended.

What the bird produced that was worth having: the row's sections at equal fractions (chord grows inboard 38.5 to 55.7 mm
at flat thickness 0.915 to 0.975 mm, t/chord falling 2.38 to 1.75 per cent), the row's two ends as two different problems
(23 deg at the outer end, 84-87 deg at the inner), the primaries rooted on `handR` at 0.1 to 2.3 mm, and the winding rule
for a grid-to-solid operator written down where the next person will find it.
## A SECTION SHEET NEEDS SMALL MULTIPLES, NOT A BETTER FRAME

Two more attempts at the section panel, and both fail for the same reason, which is not the frame:

1. Framed tight on the sections (`--box -0.06,0.02,0.5,0.75,0.294,0.320`), the six sections land on top of each other and
   read as one silhouette: looking along the span, sections cut at six different y coincide in projection. The frame was
   never the problem; the OVERLAP is.
2. Exploded 5 mm in z so they separate, the six blades are 4 px apart at the framing the renderer chooses and each is
   about 1 px thick at 800.6 px/m. A 0.9 mm section over a 55 mm chord and a 120 mm stack cannot show thickness at a
   legible sheet size.

So the honest conclusion for the vocabulary item: **a thickness comparison needs SMALL MULTIPLES - one small panel per
section, each framed to its own box - not one frame, not two, and not an explode.** `eagle_render.py` draws one view per
call; a contact-sheet layout of six framed panels is the thing that is missing, and it is a renderer feature rather than a
geometry one.

And the renderer's cost estimate gained its own lesson: the pre-flight estimates points as surface area x (ppm x PPX)^2,
but it computes ppm from the --box span while the renderer then frames to the DRAWN POINTS, so the estimate said 1.88 M
where the render actually ran at 5272 px/m. The estimate is printed and the refusal gate exists; the number in it is only
right when the box is what frames the view.
## bool1._repair NEVER RAN ON THIS BIRD, AND THE MIRROR IS NOT EXACT

Wrapping `bool1._repair` and counting calls through the whole build and through ten `cut_plane` calls: **zero**. So the
face counts and every solid in this log are the mesher's own, item 1 needs no clause, and the tower's seven silent
repairs are not shared by the eagle.

The same run gives a free symmetry check, because the left and right sections are cut identically:

| part pair | chord L / R | thickness L / R |
|---|---|---|
| 11 / 17 | 38.50 / 38.50 | **0.915 / 0.941** |
| 12 / 18 | 38.94 / 38.94 | **0.934 / 0.922** |
| 13 / 19 | 40.52 / 40.52 | 0.927 / 0.927 |
| 14 / 20 | 43.43 / 43.43 | 0.960 / 0.938 |
| 15 / 21 | 48.19 / 48.19 | **0.958 / 0.954** |

**RETRACTED, and the retraction is the finding.** The chords are identical to 0.01 mm and the thicknesses differ by up to
26 um (2.8 per cent) - but 26 um against a 10.0 mm cell is **0.0026 cells**, and a number below the instrument's own cell
size cannot be evidence of asymmetry. Quoted in microns it looks like a fault; quoted in cells it is noise.

And the field itself is side-independent **by construction**, which settles it: `sgn` appears in `scenes/eagle.py` only in
POSITIONS (lines 439-441, 651-656, 685-690 - the y coordinate of the forearm, hand and wrist, and the sign of the lateral
direction). The thickness `Tv` and the width `wq` contain no `sgn` term, so at the mirrored point the field takes the same
`(s, q)` and returns the same value. **The mirror is exact in the field.** What differs by 26 um is the SAMPLE: the mesher's
grid anchor, the boolean, `fix_pinch` and the weld are not mirror-invariant operations, so the same field sampled twice
gives thicknesses that differ below the cell size.

So the row stands as: **the plan is mirrored exactly (0.01 mm) and the thickness is mirrored exactly in the field; the
26 um is sampling at 0.0026 cells.** A symmetry claim needs the cell in the same line as the microns, and then it needs
the field tested at the mirrored point rather than the sample compared across two grids.

## ITEM 3, THE SCALE-SEPARATED BLEND: THE ANALYSIS HALF IS ALREADY SEPARATED, THE CONSTRUCTION HALF IS NOT

Reading `core/blend1.py` for what it can and cannot do without writing new geometry. Every measurement `blend()` makes is
already windowed and already independent of the body's size:

| function | what it costs | windowed? |
|---|---|---|
| `junction_points(A,B,h)` | a 0.5h grid over the INTERSECTION of the two boxes | yes - the intersection, not the union |
| `refine_curve(A,B,P,h)` | Newton projection of those points onto A = B = 0 | yes, operates on the points found |
| `curve_radii(A,B,h,win=)` | KD-tree circle fits within `win` of each curve point | yes, `win` defaults to 3h |
| `feature_size(A,B,h)` | thickness of each solid along the normal, at the junction points | yes |
| `tangency(A,B,h)` | normal angle at the junction points | yes |
| `masked_pop(V,F,curve_pts,h,window=)` | dihedral population in bands around the curve | yes, takes a window |

So the whole gate chain - tangency, the radius cap, the local feature size, the curvature cap - runs at O(junction) cost on
a 1.66 m body. That is the half that is already scale-separated.

`blend()` then ends in one line that is not:

    V, F = mesh_extract(d, bmin, bmax, h=h, coarse=coarse)[:2]      # bmin/bmax = the UNION of both boxes

**The wall is arithmetic, not memory, and it is worse than the number I first reported.** Two constants and one measured
thickness decide it:

- cap = `CAP_FRACTION` x lfs = 0.5 x 0.509 mm = **0.2545 mm**
- floor: r >= `MIN_CELLS` x h = 3.5h, so h <= cap / 3.5 = **0.0727 mm**

The floor is SEVEN TIMES FINER than the sheet itself, and `policy='cap'` makes it worse, not better: capping r at 0.2545 mm
and then demanding r >= 3.5h forces h down. At h = 0.0727 mm the fine array over a 1.66 m box is (1.66/7.27e-5)^3 =
**1.2e13 cells**, and `mesh_extract` materialises the FULL fine array - `V` (float32), `mask` (bool) and `ins` (bool), plus a
`np.repeat` temporary and an `ascontiguousarray` copy - so `V` alone is 47 TB. My earlier 1.28e12 cells / 10 TB used the
SHEET's h, which the floor already refuses; the true figure is 10x that, and the mechanism is the full-array allocation,
not the number of cells the surface crosses. `mesh_extract` is area-adaptive in FIELD CALLS and volume-allocating in
MEMORY, and the memory is what kills it.

Measured, on this box (2 GB): a 1.0e9-cell box (1001^3, h 1 mm) whole-grid extract is **exit 137 with nothing on stdout** in
1.5 s; the same field in 20 slabs runs at **747 MB peak** and returns 954 138 vertices / 1 908 178 faces. So the memory half
of item 3 has a remedy already in the repo - `core/slab1.mesh_extract_slabs` - and `blend()` does not use it.

**AND THAT REMEDY HAS ITS OWN SILENT FAILURE, WHICH IS THE REAL FINDING OF THIS PASS.** `slab1` assigns each face to the slab
owning the largest cell index among its vertices, where the cell index comes from `floor((V - bmin)/h)` on a POSITION whose
origin is the slab's own `bmin`; it then merges vertices across slabs by a position key rounded to 1e-7 h. On a sphere at
R/h = 150 cells exactly - a node-exact surface - the key sits on a rounding boundary, two slabs compute different keys for
the same vertex, and the face between them is **dropped by both**. The result is an OPEN SURFACE with no error anywhere:

    sphere R 0.45 m, h 0.003 m, box 1 m, whole grid: 424 166 V / 848 328 F, 0 boundary edges
    slabs 10 pad  8 axis 0:  424 170 V / 848 330 F,  8 boundary edges
    slabs 20 pad  8 axis 0:  424 178 V / 848 334 F, 24 boundary edges
    slabs 20 pad  8 axis 2:  424 178 V / 848 328 F, 32 boundary edges
    slabs 40 pad 16 axis 2:  424 174 V / 848 332 F, 16 boundary edges

10 of 24 (slabs, pad, axis) configurations open the surface; every one of them is a BOUNDARY edge (used once), never a
non-manifold one, which is the signature of a face dropped by both owners rather than duplicated. `core/test_slab1.py`
passes because it compares face SETS at non-degenerate `h` and never counts boundary edges - its own comment says "not
0.013: that puts the bar end exactly on a grid node", so the test was written to avoid the one case that breaks it.

A general fix is designed and NOT written: **own a face by OVERLAP (keep it in every slab its cell span overlaps) and then
dedupe faces by sorted vertex ids**, which makes a face impossible to drop twice. I wrote and measured that ownership change
and it is not sufficient on its own - with the position key still ulp-fragile it turned 24 boundary edges into 24 boundary
plus 6 non-manifold, because half the duplicates merged and half did not. The key has to become exact first, which means the
cell index has to come out of `mesh_extract` (it already computes `ci`) instead of being re-derived from a position. Two
changes, in that order, and the second one is a return-signature change at 48 call sites. Reverted uncommitted; the
reproducer is `scripts/slab_seam_open.py`.

So item 3's honest state: **the analysis is scale-separated, the construction is not, the arithmetic forbids any global-h
fix, the memory remedy exists in core and is unwired, and the memory remedy can silently open the surface.** The wanted
capability remains a curve-driven LOCAL patch at local h stitched into the two operands' own meshes - the rounded union
differs from the plain union only within r of the junction curve, so the patch is a band of width ~r around a curve the
module already computes - but it now has to be built on a merger that is exact, and that is a prerequisite, not a detail.

## THE SEAM TEST EXISTS AND IT IS RED, ON PURPOSE, AND IT NAMES THE BOUNDARY TO THE CELL

`core/test_slab1_seam.py` counts BOUNDARY EDGES - the check `test_slab1.py` never makes - and runs the node-exact case its
own comment steps around. On the tree as it stands it fails, and the sweep either side of the boundary is the proof of the
diagnosis:

    R/h 149.630   whole 422 120 V / 844 236 F  boundary 0     slabs 10/20, axis 0/2: all closed, all identical to whole
    R/h 150.000   whole 423 992 V / 847 980 F  boundary 0     slabs 10 axis 0: 16 boundary | 20 axis 0: 14 | 10 axis 2: 16 | 20 axis 2: 16
    R/h 150.370   whole 426 296 V / 852 588 F  boundary 0     slabs 10/20, axis 0/2: all closed, all identical to whole

**A key on a rounding boundary fails at the boundary and nowhere else**: 0.37 cells either side is clean, the exact integer is
open. That is the same shape as the phase axis and the same shape as the fixed-y section table - the failure lives on a
measure, and a sweep across it is what makes the diagnosis instead of the symptom.

THE FIX IS IMPLEMENTED AND MEASURED AND **NOT SHIPPED**, because it closes the hole and does not yet reproduce the whole grid:

- `core12.mesh_extract_ci()` returns each vertex's active cell (it already computed `ci`); `mesh_extract` is a one-line
  wrapper over it, so all 48 call sites are untouched. No 48-site signature change for a rounding bug.
- `slab1` keys the seam merge on the CELL INDEX in the whole grid instead of a position rounded to 1e-7 h, owns a face by
  OVERLAP rather than by the largest cell index among its vertices, and dedupes faces by sorted vertex ids.
- Result at the failing configuration: **boundary edges 16 -> 0.** The surface closes.
- Result against the whole grid: **+6 vertices, +20 faces** (423 998 / 848 000 against 423 992 / 847 980). Not identical, so not
  shipped. And the face-set comparison itself needs care: comparing positions rounded to 1e-9 m reports 381 extra and 375
  missing vertices while the COUNT differs by 6, so most of that difference is the comparison's own rounding boundary, not
  the mesh - the same lesson one layer down, again.

Work in progress is saved outside the tree at `/tmp/slab_fix_wip.patch`. Next: attribute the 6 vertices and 20 faces, then prove
on the sphere sweep, the fixed `test_slab1.py` and `scripts/slab_face_equal.py` together, and only then re-point `blend()` at
the slabbed extract.

**A RED GATE IS NOW IN `core/`.** `python3 core/test_slab1_seam.py` fails on this commit and is meant to: it is the evidence
that the defect is real, and it goes green with the fix above. Nobody should read it as a regression introduced here.

## THE ORACLE ANSWERS: THE WHOLE GRID IS chi = 2 AND THE FIX IS NOT

The whole grid was never a reference - it is the path that dropped a face twice at the node-exact case - so the 6 vertices and
20 faces were attributed against something outside both: Euler, and the analytic area.

    whole grid   V 423 992  F 847 980   chi 2   boundary 0   >2 0    area 0.282735987   analytic 0.282743339
    fix slabs10  V 423 998  F 848 000   chi 4   boundary 0   >2 12   area 0.282738645
    fix slabs20  V 423 997  F 847 994   chi 3   boundary 0   >2 6    area 0.282737326

A closed triangulated sphere has chi = 2 and F = 2V - 4. **The whole grid satisfies both exactly** (423 992 / 847 980, and
2V - 4 = 847 980). **The fix does not**: chi 4 with twelve edges used by more than two faces, and chi 3 with six. So the oracle
that failed the case under test was right here, and the fix is the suspect. The 6 and 20 were not surface the whole grid was
missing.

AND THE CAUSE IS NOT THE DEDUPE. The vertex set is exact: 423 998 vertices, 423 998 distinct cells, ZERO cells holding more than
one vertex. So no face is a copy of another and nothing was left unmerged - the non-manifold edges come from **two slabs
triangulating the same cells differently**. That is the coarse culling: `near = |vc| < diag` decides which fine cells get sampled
at h, per slab, from a coarse block that stops at the slab's own pad. The pad does not guarantee an identical sampled set across
the seam, so the two sides of a seam can disagree about the local triangulation and the union is non-manifold even though each
side is closed.

**So no ownership rule can fix slab1's seam.** What has to be identical across the seam is the SAMPLED CELL SET: the coarse
culling has to be computed once for the whole grid and passed in, or the pad has to be proven sufficient for the coarse block
beyond it. It is the same class as the merge key - a decision taken per slab from a local quantity - one layer down, and it is
the third layer of the same fault in this one module.

**NEW LAW, recorded here with its answer: AN ORACLE THAT FAILED THE CASE UNDER TEST CANNOT BE THE REFERENCE FOR THE FIX.**
Here the oracle held and the fix did not, which is only knowable because the oracle was outside both.

**AND NO TOLERANCE ANYWHERE.** The 1e-9 face-set comparison was itself a proximity instrument: it reported 381 extra and 375
missing vertices against a true difference of 6. Every comparison in this work now uses exact identity - sorted vertex ids,
sorted edge keys, integer cell indices - and where a tolerance is unavoidable the line prints it and counts the differences it
produced on each side. That is the third proximity instrument to fail on clustered points in one night, so it is a class.

## THE SEAM IS CLOSED, AND IT TOOK FOUR LAYERS OF THE SAME FAULT

`core/slab1.py` can no longer return an open or a non-manifold surface, and the fix is four changes that are all the same
sentence: **any decision taken per slab from a local quantity will disagree across a seam.**

1. FACE OWNERSHIP by the largest cell index among a face's vertices, read off a position whose origin was the slab's own
   bmin - a vertex on a cell boundary was read into the wrong cell by both owners and the face was DROPPED BY BOTH. Fixed by
   owning a face by OVERLAP and deduping faces by sorted vertex ids: a face can be emitted twice and removed, never dropped
   twice.
2. THE VERTEX MERGE KEY, a position rounded to 1e-7 h, sitting on a rounding boundary exactly when the surface sits on grid
   nodes. Fixed by keying on the vertex's ACTIVE CELL in the whole grid, an exact integer, via the new
   `core12.mesh_extract_ci()` (`mesh_extract` is now a one-line wrapper, so all 48 call sites are untouched).
3. THE COARSE CULL, `near = |vc| < diag`, computed from a coarse block that stopped at the slab's own pad. Fixed by computing
   it ONCE for the whole grid (`core12.coarse_cull()`) and slicing it into every slab.
4. AND A FOURTH THAT ONLY APPEARED AFTER THE FIRST THREE WERE FIXED: the sampled cell sets were then identical at every seam
   and the vertex set was exact (423 980 vertices, 423 980 distinct cells), and the union was STILL non-manifold - chi 4 with
   12 edges used by more than two faces. Cause: THE NODE POSITION ITSELF. The field value at a node decides the discrete sign
   in `ins`, so two grids that place the same node a ulp apart can disagree about whether the surface crosses it. Fixed by
   computing every node as `org + (off + i) * h` from ONE shared origin - exact, no tolerance.

    whole grid   V 423 992  F 847 980  chi 2  boundary 0  >2 0   area 0.282735987  rel err -2.60e-05
    slabs 10     V 423 980  F 847 956  chi 2  boundary 0  >2 0   area 0.282735979  rel err -2.60e-05
    slabs 20     V 423 980  F 847 956  chi 2  boundary 0  >2 0   area 0.282735979  rel err -2.60e-05

Both are valid closed surfaces and their areas agree to 3e-8 relative. The 12-vertex difference from the whole grid is a
difference of two legitimate tessellations at a node-exact surface, not a defect in either - which is why the gate asks for
chi, boundary and non-manifold TOGETHER and for the seam cell sets to agree exactly, and does not ask for equality with the
whole grid. **A defect counter that counts one class certifies only that class**: the first version of this fix took boundary
edges 16 -> 0 and created 12 non-manifold edges doing it.

Gates, all three green: `core/test_slab1_seam.py` (12 configurations, R/h 149.630 / 150.000 / 150.370, all chi 2, 0 boundary,
0 >2, 0 seam-cell disagreements), `core/test_slab1.py`, and `scripts/slab_face_equal.py` (capital leaf: vertex sets equal,
25 204 faces both sides, 0 only-in-whole, 0 only-in-slab at slabs 2, 4 and 13).

**A NOTE ON WHY THE WHOLE GRID IS NOT THE ORACLE**, recorded because it cost a wrong verdict: the whole-grid mesh was the path
that dropped a face at the node-exact case, so when the first fix came back +6 vertices and +20 faces the honest question was
not "is it identical" but "which is right". Euler (chi 2, F = 2V - 4) and the analytic area answered it, and both are outside
both candidates.

## THE FLAT-FEATURE THRESHOLD IS NOT THE CULL, AND IT IS NOT FIXED HERE

The skinning agent swept an isolated hoof bone against the same extractor: 2.5 to 3.0 CELLS of footprint shrink at h >= 0.010
and a flat 0.56 cells below it, with the footprint unmoved when the sole plane was moved to 0.3, 1.1, 2.3 and 3.7 mm. Then it
ran the same field at coarse=4 and coarse=1 at five cells: IDENTICAL, bit for bit. My own check agrees - a flat 20 mm disc at
R 50 mm, `near` forced all-True by slack=1e6, gives the same footprint and the same mesh at h 0.020, 0.010 and 0.005:

    h 0.0200  cull 47.78 mm (V 64 F 124)    near=all 47.78 mm (V 64 F 124)    difference 0.00 mm
    h 0.0100  cull 50.14 mm (V 232 F 460)   near=all 50.14 mm (V 232 F 460)   difference 0.00 mm
    h 0.0050  cull 50.07 mm (V 944 F 1884)  near=all 50.07 mm (V 944 F 1884)  difference 0.00 mm

**So the cull is exonerated on a single grid and the flat-feature threshold lives somewhere else**: in VERTEX PLACEMENT, one
vertex per cell at the mean of its edge crossings, which pulls a sharp rim inward. That is a different fault in the same
function, it is NOT fixed here, and it waits until blend() is re-pointed. One fault at a time in a function two agents depend
on. The question to ask when it is picked up: one-vertex-per-cell predicts a SINGLE constant shrink, so it explains the coarse
regime and not the step; a step wants a change of kind, and at h = 0.040 that sole's across dimension is 0.0 - the section is a
line rather than a small disc.

## THE 12 VERTICES WERE THE COINCIDENCE, NOT A RESIDUAL DISAGREEMENT

The parent would not accept "two legitimate tessellations" as a verdict, and was right. A node where the field is exactly zero
has an UNDEFINED discrete sign, and the degeneracy there is a property of the test geometry, not of the method. So the sweep was
re-run with the sphere's centre moved off the grid by fractions of a cell, R/h held at 150.000 exactly:

    centre on a node        whole V 423 992 F 847 980 chi 2 | slabs 423 980 / 847 956 chi 2   DIFFERS by 12 V, 24 F
    offset half a cell      whole V 424 130 F 848 256 chi 2 | slabs 424 130 / 848 256 chi 2   EXACT
    offset 0.3 / 0.7 / 0.1  whole V 424 134 F 848 264 chi 2 | slabs 424 134 / 848 264 chi 2   EXACT
    offset 0.25 cell in x   whole V 424 012 F 848 020 chi 2 | slabs 424 012 / 848 020 chi 2   EXACT

**Off the degenerate configuration the slabbed mesh IS the whole grid's mesh, exactly - vertices, faces, chi, boundary,
non-manifold.** The 12 was the node-exact coincidence and the method has no residual disagreement. So the gate demands EXACT
equality wherever no node sits on the surface, and the node-exact case is a documented exception with its reason, not a
tolerance.

**A TOLERANCE CALIBRATED ON A DEGENERATE TEST CASE IS NOT A TOLERANCE, IT IS A DESCRIPTION OF THE DEGENERACY.**

## PROVENANCE: THE WHOLE GRID IS A SECOND PATH, AND ITS SCOPE IS NOW KNOWN

The slabbed extract is what production uses and the whole grid is not, so every earlier number in this log was measured on a path
that is no longer the production path. The off-node table above says how much that matters: **the two paths are the same mesh
everywhere except where a node lies exactly on the surface.** Nothing in this log is retracted; what each number needs is a stamp
saying which path produced it, and the only ones that could be affected are those taken at a node-exact configuration - none of
the eagle's panels were, at cell 10.0 mm and EH=0.010. The provenance axis is now: cell, sweep path, frame, sampling, cap state,
REPAIR STATE (bool1._repair never ran here), and EXTRACTION PATH (whole grid or slabbed).

## BLEND() IS RE-POINTED AND THE EXTRACT IS STILL THE WALL

`blend1.blend()` and `plain_union()` now take `slabs=` and hand the extraction to `slab1` (default 1, so nothing changes for
existing callers). Measured on a synthetic pair - a 10 mm sphere body and a 0.509 mm sheet piercing it, at the h the cap/floor
arithmetic demands (h = 0.05 mm; cap = 0.5 x 0.509 = 0.2545 mm; floor r >= 3.5h so h <= 0.0727 mm):

**the gate chain is cheap and correct at that h, and it is not what fails.** Junction grid 807 x 807 x 28 = 1.82e7 points,
tangency 0.042 against the 0.2 limit, local feature size 0.000509 m - the sheet's own thickness, which is exactly where the cap
comes from - curvature 4.9 per cent tight against the 0.5 limit. All three in 1.5 s.

**The extraction is the wall, and slab count does not get past it.** At h = 0.05 mm the union box is 3.7e8 cells; `blend()` dies
at exit 137 WITH NOTHING ON STDOUT at slabs=8 and again at slabs=48. The slab decomposition divides the fine array, but each slab
still allocates eight boolean corner copies of its own array plus a repeat temporary and a contiguous copy, and the whole-mesh
accumulation adds a vertex dict over the full surface. So the memory remedy that fixes slab1's correctness does not make a
global-h blend affordable, and it was never going to: **the arithmetic forbids a global-h blend, which is why the answer is a
curve-driven local patch at local h, not a better decomposition.** That is item 3's close for this body and the state the next
window starts from.

## AN OOM KILL IS NOT A REFUSAL: THE MEMORY CONTRACT REACHES slab1 AND blend()

Two corrections to the item 3 close above, both the parent's and both right.

1. **THE CURVATURE LINE WAS UNREADABLE AND IT WAS A PASS.** `curve_check` returns `tight` as a FRACTION and refuses above
   `TIGHT_FRACTION = 0.5`. So the measurement was 0.0487 = **4.87 per cent tight against a limit of 50 per cent: PASS, with 45
   percentage points of margin.** My report printed "4.9 per cent tight against the 0.5 limit", which reads as a fail by a
   factor of ten. A gate line whose number and limit are ambiguous is the thing this log has spent a night killing; the rule
   from here: **print the measured value, the limit, their units and the comparison sign, every time.**

2. **THE EXIT 137 WAS NOT A MEASUREMENT, IT WAS THE ABSENCE OF ONE.** An OOM kill names nothing - it cannot say whether the
   requirement was 4 GB or 47 TB - so "the extraction is the wall" was a slogan until the requirement was printed. It is now:

       slab1: grid 813 x 1113 x 413 = 3.74e+08 cells at h=5e-05 m; one slab of 8 = 5.24e+07 cells = 1.15 GB;
              accumulation 9.16e+06 vertices = 2.29 GB; need 2.29 GB against a 1.00 GB ceiling
       slab1 refuses before allocating: need 2.29 GB (fine array 1.15 GB per slab at slabs=8, accumulation 2.29 GB over
              9.16e+06 vertices), ceiling 1.00 GB.
       slabs=48: one slab of 48 = 1.35e+07 cells = 0.30 GB; accumulation still 2.29 GB -> REFUSED,
              "NO SLAB COUNT FIXES THIS: the accumulation is 9.16e+06 vertices and no slab count divides it."

`slab1.memory_requirement()` models the two things that bound an extraction separately, because they are bounded by different
quantities: the FINE ARRAY of one slab (cells x 22 bytes: V float32, its repeat temporary, the contiguous copy, mask, ins and
eight corner copies) and the ACCUMULATION over the whole surface (vertices x 250 bytes: the dict key, the list slot and the
position array), which no slab count divides. The vertex count comes from the surface area the cull already measured, so the
pre-flight costs no extra field evaluations. **An OOM kill is not a refusal: a refusal names the requirement, a kill names
nothing - and this one names which of the two bounds is in charge, which is the fact that decides whether a bigger slab count
is worth trying at all.**

Gates re-run after the contract went in: core/test_slab1_seam.py ALL OK, every configuration printing its requirement
(0.41 GB against 1.00 GB) and refusing nothing.

## The fan of stiff elements: skin() generalises, weights() cannot - a TOOLBOX gap (Saturday 5 December, after the 11:55 order)

A wing is a limb whose skeleton is one bone chain with a fan of stiff elements off it. Built the eagle's real
chain (humerus / forearm / hand at the WING_ROOT stations) and hung six stiff rods off the hand, 209-289 mm,
then folded the wrist 40 degrees. A stiff element must not change length. Measured:

    LBS, weights from net.weights()      worst -23.883 mm of 263.1 mm   (-9.08 %)   FAIL
    DQ,  weights from net.weights()      worst  -7.973 mm of 246.2 mm   (-3.24 %)   FAIL
    LBS, one bone per element            worst   0.000 mm                ( 0.00 %)   PASS
    DQ,  one bone per element            worst   0.000 mm                ( 0.00 %)   PASS

The weights are the whole argument in six numbers. One rod's ROOT, sitting on the hand, is
(0.000, 0.000, 1.000); its TIP, 290 mm out, is (0.113, 0.330, 0.557). One stiff element split across three
bones, with the split varying along the element - that is the shear, and no exponent on the field removes it.

WEIGHTS FROM A DISTANCE FIELD CANNOT EXPRESS OWNERSHIP, BECAUSE DISTANCE HAS NO TOPOLOGY. `Network.weights()`
is inverse distance to each bone's medial axis, normalised, sharp=3. It cannot tell a feather bolted to the
hand from a surface that merely lies near the forearm. `skin()` is fine - one-hot weights are exactly rigid
under both LBS and DQ - so the missing capability is small and general: A WAY TO SAY THIS ELEMENT BELONGS TO
THIS BONE. Every fan, every stiff plate, every claw that must not shear needs it, and none of them should have
to know it is a bird. THIS IS A TOOLBOX GAP, NOT AN EAGLE GAP. Open item; the eagle uses one-hot per element
as a LOCAL WORKAROUND, labelled as such on any sheet that shows it.

Second gap on the same fold, recorded so it does not hide behind the first: on the wing SURFACE, the engine's
own mesh-skinning baselines strain edges by max 20.7 % (LBS) and 21.1 % (DQ), mean 0.50 %. DQ does not help
the surface - it only helped the rods 3x. The mesh-skinning path is a comparison baseline, not a deformation
to build a wing on.

Test: `core/test_skin_fan.py` (asserts the one-hot case is rigid AND that the field case is not - if the field
ever passes, the test has stopped testing the gap).

And the planform numbers that came out of the same probe, because they say why the front view is a plank:
built dihedral -3.04 deg (dz/dy -0.0531), arm chord 209.5 mm at y=100 falling to 82.0 at y=500, primaries
adding 163.5 mm of chord total while extending the span by 300 mm, ASPECT RATIO 13.8 against the golden
eagle's 3.4. Rebuilt with the elements hanging BACK into the chord (0.72 m at 39 deg off the span axis, one
bone per element): span 2.088 m, chord 547.5 mm, AR 3.8 - within 12 % of the real bird, rigid to 0.000 mm in
both poses. The fold as posed overshoots: 118 deg at the wrist puts the tips 363 mm past the shoulder, so the
fold angle and the root placement are still wrong.

## The rebuilt fan is now a BUILDABLE SCENE, and the build prints what it measured (Saturday 5 December, 00:30)

The 2.088 m in the entry above came from an uncommitted probe on a bare bone chain. That is a number no committed
file could reproduce, so it was worth nothing as evidence. The fan is now in `scenes/eagle.py`:

    EH=0.012 STAGE=5 python3 scenes/eagle.py

    wing primaries: 6 per wing, 720 mm long (outermost) to 605 mm (innermost), 75 mm wide, 39 deg off the SPAN axis,
    hanging BACK into the chord
    stage 5 wing spread: 37 bones, 4977 verts, 9996 faces, volume 0.00820 m3, build h 0.0120
      bbox x -0.299..+0.257  y -0.529..+0.531  z -0.010..+0.453
      MEASURED span 2.004 m (golden eagle 2.020) | chord 624 mm at |y|>350 mm (real 593) | AR 3.2 (real 3.4)

THE MEASURED LINE IS COMPUTED FROM THE BUILT VERTICES, parts included, not from the intent - a span the builder
prints but the build did not produce is the fault the line exists to stop. And the number moved: the probe said
2.088 m, the build says 2.004 m, because in the scene the vanes are rooted 10-90 % along the hand and their lengths
taper 0.84-1.16 of PRIM_L, so the mean primary is shorter than the probe's single length. THE BUILD IS THE FACT; the
probe was the intent. Chord 624 mm against 593 and AR 3.2 against 3.4 are within 5 % - the plank is closed as a
planform question.

Knobs: PRIM_ANG (39 deg off the span axis) and PRIM_L (0.72 m). The row used to run along the arm at 46 deg of
spread: span +300 mm, chord +163 mm total, AR 13.8.

Four views at `renders/eagle/sheet_fan_p01.png` (EH 0.013, cell 13.0 mm, filling per view: side 4145 / front 237.0 /
three4 299.6 / top 214.9 px/m, scale bar on each panel).

WHAT THE FOUR VIEWS SAY, honestly: the TOP view carries the planform and it is now a swept wing with a broad chord at
the wrist and a primaries fan running back - not a plank. The FRONT view is still a line, and that is not the chord's
fault any more: a flat horizontal wing seen from the front IS a line, and it stays one until the wing gets dihedral
(measured -3.04 deg, i.e. droop) and camber thick enough to read. The SIDE and THREE-QUARTER views show the fan as
FILM, because the vanes are 1.2 mm thick and the cell here is 13.0 mm - the feather is a tenth of a cell, so no view
at this h can show its thickness. A sheet that has to judge the fan's own thickness needs a local patch at ~1 mm, not
the whole bird at 13 mm.

## The dihedral: from a -3.04 deg droop to +6.87 deg, and the front view stops being a line (Saturday 5 December, 00:39)

The wing's rest attitude drooped 3.04 deg, which is why the front view read as a straight line no matter how wide the
chord got. `EWING_DIHED` now rotates both wings about the fore-aft axis through the shoulder, and the vanes take the
same rotation as a matrix on their own vertices - A POSE DOES NOT REACH A SEPARATE MESH, so without that the arm
would lift and the feathers stay flat.

THE ANGLE IS A CHOICE AND IS LABELLED ONE. Two sources, neither with a number: HawkWatch International's golden
eagle flight account says the bird soars "with a dihedral (sometimes as steep as a Turkey Vulture)" and glides "with
bowed wings or modified dihedral"; Cornell's All About Birds says it "soars with wings slightly raised in a V, or
dihedral". So the value is set by the knob and JUDGED BY THE MEASUREMENT the build prints:

    MEASURED dihedral +6.87 deg (EWING_DIHED 8.0) | span 1.989 m | chord 618 mm | AR 3.2 | 4124 V 23 parts

Sheet `renders/eagle/sheet_dih2_p01.png` (EH 0.013, cell 13.0 mm, filling per view: side 415.1 / front 238.6 /
three4 298.3 / top 209.4 px/m). THE FRONT VIEW NOW READS AS A WING: a shallow V with the tips up, not a line. The top
view carries the planform: a swept plan, broad chord at the wrist, primaries running back.

What the sheet still shows wrong, in the order I would fix it: the primaries read as DASHES seen edge-on (1.2 mm
vanes, 13 mm cell, and the point sampler at 2 mm spacing - the fan's thickness cannot be judged at this scale, which
is the patch's job); the wing meets the body with a notch where the arm's trailing edge ends and the fan begins; the
tail is still a serrated trapezoid rather than nine rectrices; the neck is long and horizontal and the head sits low.

A CACHE FAULT WORTH RECORDING: `np.save('/tmp/eagle_full.npz')` reported success and the file on disk was unchanged
(mtime and shape both old), so the first sheet rendered from that cache was the OLD bird at the old span. The sheet
above is built in-process by the renderer, not from a cache. An artifact that reports success is not an artifact;
the picture is.

## The mesh audit, and where the 96 boundary edges actually are (Saturday 5 December, 00:45)

`core/audit1.py` takes ANY V/F pair and prints boundary edges, non-manifold edges, degenerate triangles, connected
components with face counts, bboxes and Euler characteristic per component, plus the number and sizes of boundary
loops (a count of open edges says nothing about whether it is one rim or twenty pinpricks). `core/test_audit1.py`
gates it on cases whose answers are arithmetic: closed cube (chi +2), cube minus a face (3 edges, 1 loop - the cube is
twelve triangles, so the hole is a triangle; the first test expected 4, the tool said 3, and the tool was right),
a fin on an edge (non-manifold 1), a collapsed triangle, two cubes (2 components). Nothing in it knows what a bird is.

AUDIT OF THE CURRENT BUILD (`EH=0.013 STAGE=5 python3 core/audit1.py scenes/eagle.py`):

    body      4124 V  8256 F | boundary 0 | non-manifold 0 | degenerate 0 | components 2
      comp 0   8220 F  4104 V  chi  -6  bbox 0.553 x 0.954 x 0.472 m
      comp 1     36 F    20 V  chi  +2  bbox 0.030 x 0.007 x 0.017 m  at (-0.070, +0.042, +0.008)
    part 0/1   288 V   528 F | boundary 48 each | degenerate 68 each          <- THE EYES
    part 6     416 V   828 F | boundary 0 | degenerate 30                     <- one rectrix
    part 11-22 216 V   428 F | boundary 0 | degenerate 22 each                <- the twelve primaries
    GATE boundary edges 96 (limit 0) | non-manifold edges 0 (limit 0) | degenerate triangles 430 (limit 0)

The second tool's numbers (98 boundary, 430 degenerate, 25 components) were taken on the older viewer file at 36,937
triangles; this build is 23,640 and reproduces 96 / 0 / 430 / 25 almost exactly. THE FAULTS ARE LOCALISED NOW, and
they are not where the shape argument was:

- BOUNDARY EDGES ARE THE EYES, ALL OF THEM: 48 per eye, 96 total. The eyeball grid is an open surface, so neither eye
  is a closed solid. The body itself has ZERO boundary edges - it is closed.
- DEGENERATE TRIANGLES ARE THE FEATHER SHEETS: 68 per eye (the poles), 22 per primary (12 of them), 30 on one
  rectrix. 430 total, and the body carries NONE.
- THE BODY IS CLOSED BUT NOT SIMPLY CONNECTED: chi -6 is genus 4. Four handles pass through the trunk - the wing and
  leg roots are the candidates, and a union that pierces a trunk twice makes a tunnel. A closed genus-4 body is a
  topology fault that no view would ever have shown me.
- AND THERE IS A STRAY 36-FACE ISLAND inside the belly at (-0.070, +0.042, +0.008), 30 x 7 x 17 mm, chi +2, closed.
  It is not the body and not a part; it is a piece of something that should not exist.

## The tail fans VERTICALLY, and it was nine rectrices the whole time (Saturday 5 December, 00:42)

The user called it a vertical fan and he was exactly right, in the same words, before I had measured it. Measured on
the built fan: whole fan 283 mm long, 16 mm wide in y, 277 mm TALL in z - each rectrix a vertical band 114-273 mm
tall. Nine rectrices were there all along, as bands on one carrier; THE PLANE WAS WRONG, not the count. Cause:
`tail_fan_carrier` spread the fan along `wid`, the vertical component perpendicular to the tail's axis, instead of
along `lat`, the horizontal one. One swap, and the fan is 235 mm wide in y and 272 mm long. Camber now rides on `wid`.

## Two rules that outlive the eagle (Saturday 5 December)

- A POSE DOES NOT REACH A SEPARATE MESH. A transform applied to a bone chain reaches nothing that is its own mesh:
  the vanes are separate parts, so rotating the shoulder lifted the arm and left the feathers flat. Every rig in the
  toolbox has this shape, so the rule is: any transform on a chain must be applied to the vertices of every part
  parented to it, as a matrix, explicitly.
- AN ARTIFACT THAT REPORTS SUCCESS IS NOT AN ARTIFACT. `np.save('/tmp/eagle_full.npz')` returned without error and the
  file on disk was unchanged (old mtime, old shape), so the first sheet under that tag was the OLD bird with a header
  claiming the new one. Caught by reading the image, not the exit code. The sheet that shipped is built in-process.

Also: `EWING_DIHED` is now `EWING_ROT_DEG`, because 8.0 of rotation measures 6.87 of dihedral - a knob named for its
output is a knob the next person sets to the output and gets something else.

## The eye: from an open tube to a closed solid, and boundary edges 96 -> 0 (Saturday 5 December, 00:48)

The audit said all 96 boundary edges were the two eyeballs, 48 each. Measured properly they were worse than "open":
each was chi +0 with TWO 24-edge boundary loops - an open TUBE with both poles missing - plus 68 degenerate triangles
in the collapsed pole rows. An open surface cannot be cut, shaded or boolean-tested as a solid, so no shape work on
those eyes could have been right.

`core/eye1.py` is the general operation: `ball()` (a closed sphere, pole fans over a real ring), `cap_shell()` (a
closed lid: a spherical shell over a cap, rimmed), `orbit_ring()` (a closed torus rim) and `eye_in_orbit()` (the four
per eye, aperture set by `lid_open`). It knows about spheres and rings, not about birds. `core/test_eye1.py` gates
each part closed with its volume against the analytic value:

    ball       closed, boundary 0, degenerate 0 | 3534.05 mm3 vs 4/3 pi r^3 3591.36  (1.60 %)
    cap_shell  closed, boundary 0, degenerate 0 |  567.28 mm3 vs analytic    573.40  (1.07 %)
    orbit_ring closed, boundary 0, degenerate 0 |  619.37 mm3 vs 2 pi^2 R r^2 627.51 (1.30 %)
    eye_in_orbit: 4 parts, 0 with a fault

Two faults in my own first draft, both caught by the gate: a list plus an (n,3) array BROADCASTS, so `[top] + rings`
added the pole to every ring vertex and left 480 vertices with faces indexing past the end; and a cap built from
theta = 0 collapses a whole ring onto the pole, which is 32 degenerate triangles and 32 open edges per surface - the
same fault, in miniature, as the eye it replaces.

In the eagle, `eye_parts()` now calls it (ball, two lid shells, orbit rim, per side):

    BEFORE  boundary 96 | non-manifold 0 | degenerate 430 | components 25 | 23 parts
    AFTER   boundary  0 | non-manifold 0 | degenerate 294 | components 31 | 29 parts
    mesh 15016 V 29932 F | export sha256 4931fa7c00c5cd4661dce1ab05b86d9e2b1bbd790577a45b943386b0b6d427ad

BOUNDARY EDGES ARE ZERO. The 294 remaining degenerate triangles are all feather sheets - 22 per primary, 30 on one
rectrix - and no longer any eye. Still open: the body's chi -6 (genus 4), the 36-face stray island inside the belly,
and the feather sheets' degenerate pole rows, which are the same class of fault the eye had and want the same
treatment in `_vane`.

## The whole build is clean by the audit's standard: 0 / 0 / 0 (Saturday 5 December, 00:49)

    mesh 15016 V 29932 F | boundary 0 | non-manifold 0 | degenerate 0 | components 31
    0 of 29 parts have a fault
    GATE boundary edges 0 (limit 0) | non-manifold edges 0 (limit 0) | degenerate triangles 0 (limit 0)

The 294 degenerate triangles were the feather sheets: a tip that narrows to a mathematical point collapses the
grid's last row onto a line and every quad there is degenerate. THE FIX AS APPLIED IS A LOCAL ONE and is labelled as
such: the three tip functions now floor at 15 % of the width, so the tip is rounded rather than a point - which is
also what a feather tip is - and no quad collapses. That is a scene patch, not the general primitive, and the general
primitive is still owed: a sheet or fan TERMINATED BY A RING instead of collapsing to a pole, proved on the vane, on
the eye (the control, already closed) and on one surface that is neither.

A component count that rises from 25 to 31 is not a regression and will be read as one by anyone who does not know
why: eight closed solids replaced two open grids. Print what the components ARE beside the count, always.

Still open: the body's chi -6 (genus 4) and the 36-face stray island at (-0.070, +0.042, +0.008).

## The thin-feature guard, and a correction to my own genus claim (Saturday 5 December, 00:53)

THE GUARD. `Network.build()` now prints, before anything is extracted:

    thin-feature guard: thinnest declared feature 1.20 mm (clawHalluxL) = 0.1 cells at h 13.00 mm;
    25 of 37 bones are thinner than one cell - EXPECT FRAGMENTS: clawHalluxL 1.20 mm, clawHalluxR 1.20 mm,
    clawtoeInL 1.20 mm, clawtoeInR 1.20 mm, clawtoeMidL 1.20 mm, clawtoeMidR 1.20 mm

That is the build explaining the island before an audit finds it. A feature 0.5 mm across at a 13 mm cell becomes
fragments; h was a parameter whose effect was invisible until someone measured the output, and now the build says
what to expect. 25 of 37 bones are under one cell, which is why the component count needs reading beside this line
rather than on its own.

THE CORRECTION. I reported chi -6 as "genus 4, so the wing and leg roots pierce the trunk twice". That was wrong on
both halves and the stage runs show it: with NO WINGS (STAGE=1) the body is already chi -6, so the wings are not
implicated at all. And chi is not a trustworthy genus here, because the audit found 18 PINCH vertices - points where
two surface sheets meet at a single vertex, all at the rump around (-0.244, -0.028..+0.046, +0.210) - and a pinch
makes Euler characteristic ODD (STAGE=3 measured chi -9, which no closed surface can have). `audit1.py` now reports
pinch vertices explicitly, because an odd chi is the tell that a genus number is meaningless until they are gone.

So the honest state of the body's topology: closed, manifold, no degenerate faces, at least four handles, and 18
pinch vertices at the rump that have to go before the handle count means anything. The pinches are where to look
first: they are a self-touching surface at the tail's root, not a wing or leg attachment.

## `_vane` was defined twice, and the dead copy was the better one (Saturday 5 December, 00:56)

A duplicate-definition scan of `scenes/eagle.py` finds exactly one duplicate in 33 top-level definitions: `_vane` at
502-511 (ten lines, delegating to `core/inherit1.sheet_from_grid`) and again at 515-544 (thirty lines, hand-written).
PYTHON KEPT THE LAST ONE, so the hand-written copy has built every feather all night and the delegated copy was dead.

My changes were NOT in the dead copy - the tip floors live in `tail_fan_carrier` and `wing_primaries`, both single
definitions - and the proof is a deletion rather than an argument: with the dead copy deleted the build is unchanged
(15016 V, 29932 F, boundary 0, non-manifold 0, degenerate 0, 31 components). Had a fix been in the dead copy,
deleting it would have moved the output. Nothing was moved, because nothing needed moving.

What the dead copy does cost is the record: the eagle has never used `inherit1.sheet_from_grid` for its feathers, and
that operator exists because the hand-written vane had two rim loops backwards and wound every rim quad with the
surface. The live copy's shells audit closed (chi +2, no boundary or non-manifold edges), so switching is not urgent,
but it is a separate change that has to be measured - the log should not imply the better operator is in use.

Gate: `core/dup1.py` lists duplicates and `core/audit1.py` refuses to audit a scene that has one, before building.
A duplicated definition is the cheapest way for a fix to be a no-op: it looks applied and it does nothing.

Two more from the same pass: CHI IS VALIDATED BEFORE IT IS INTERPRETED (odd chi prints as INVALID and names the
pinches, never as a genus - the eagle's -9 was a fault indicator read as a measurement), and the provenance prints a
GEOMETRY hash of the arrays because an npz is a zip with timestamps: the same mesh can hash differently twice, so
"identical export hash" was never the determinism proof it looked like. Geometry hash of the audited export:
7128ee0c2499b7947e65ada7283cfc2529ccd0f9f7b28a7a5650bc69401cb076.

## sheet_from_grid does not carry a sharper tip than the live vane, and audit1 had a syntax error in a pushed commit (Saturday 5 December, 00:57)

THE MEASUREMENT THE DEAD COPY EARNED. Same rectrix grid, both shell builders, four tip widths, audited each time:

    tip width    live _vane (hand-written)                 inherit1.sheet_from_grid
     100 %       closed yes bnd 0 deg  0 chi +2            closed yes bnd 0 deg  0 chi +2
      50 %       closed yes bnd 0 deg  0 chi +2            closed yes bnd 0 deg  0 chi +2
      15 %       closed yes bnd 0 deg  0 chi +2            closed yes bnd 0 deg  0 chi +2
       0 %       closed yes bnd 0 deg 22 chi +2            closed yes bnd 0 deg 22 chi +2

THEY ARE THE SAME OPERATOR ON THIS INPUT. `sheet_from_grid` does not carry a point that the hand-written copy cannot,
so PRIM_TIP_FLOOR is a real mesher limit and not a constraint that an existing operator had already removed. Both
collapse at a 0 % tip with exactly 22 degenerate triangles. The operator is therefore redundant on the feather rather
than better, and the eagle is not wrong to have run the hand-written one - but a dead copy of a better-intentioned
operator is still a liability, and the note at its old site says so. It is NOT deleted: `core/test_sheet_solid.py`
exercises it, so removing it is its own change with its own gate.

AND A NEAR MISS OF MINE, WORTH MORE THAN THE MEASUREMENT. When I added the geometry hash I left a stray `return` inside
`provenance()` and committed audit1.py with an IndentationError - a pushed commit whose module cannot be imported. It
surfaced one call later when a probe tried to import it. The audit that printed 0/0/0 had already run, so no number
was produced by broken code, but the tool was unimportable for two commits. The gate that would have caught it is the
same one this log keeps asking for: import what you are about to commit, or run its test, in the same command that
commits it.

## The sheet primitive has an acceptance test now, and one failed attempt (Saturday 5 December, 00:58)

THE GATE, written down so the next attempt is judged by a number instead of by existing. A rectrix grid at 100, 50,
15 and 0 % tip width, each built by the primitive, each audited: CLOSED, chi +2, ZERO degenerate triangles at every
one of the four, and with PRIM_TIP_FLOOR removed from the build. The 0 % case is the whole point - both existing
shell builders (`scenes/eagle._vane` and `core/inherit1.sheet_from_grid`) give exactly 22 degenerate triangles there,
which is why the floor exists at all. If the primitive passes 0 %, the floor goes for a reason. If it cannot, the
floor was the correct answer and stays, said plainly.

MY FIRST ATTEMPT FAILED ITS OWN GATE AND IS NOT COMMITTED. `rim_sheet` closed the sheet onto a ring round the tip
point, but the fan from the last grid row to that ring was mis-wired: measured boundary 30, chi -9, degenerate 38 at
the 0 % tip. A primitive that cannot pass its gate does not go into core - the same rule that kept a half-written wing
patch out of the tree earlier tonight. Deleted rather than committed broken; the gate above is the specification the
next attempt has to meet.

## core/sweep1.py: a swept tube that can end in a point (Saturday 5 December, 00:58)

THE PRIMITIVE THE CLAWS AND TOES NEED, and the first core operation tonight that passed its gate on the first
honest attempt. `sweep_tube(P, R, ry=None, n=24)` sweeps a closed solid along a polyline with per-station semi-axes,
carrying the section by parallel transport so a curved sweep does not spin about its own axis. A station with both
radii zero becomes ONE VERTEX and the surface meets it in a fan, so a claw tapers to a real point: no collapsed
last row, no zero-area triangles, no tip floor. That is the difference between this and the vane grids, which
narrow by collapsing a row of coincident vertices (22 degenerate triangles at 0 % tip, the reason PRIM_TIP_FLOOR
exists at all).

MEASURED, four cases, all closed / 0 degenerate / chi +2 / winding consistent:

  cylinder r10 L100          volume 3.1058e-05 vs 3.1416e-05  (1.14 %, limit 1.5 %)  PASS
  taper to a point (claw)    volume 5.1764e-06 vs 5.2360e-06  (1.14 %)               PASS
  curved taper to a point                                                           PASS
  blunt toe (ring end)                                                              PASS

The 1.14 % is the inscribed 24-gon against the circle, not error in the sweep.

A GATE THAT WOULD HAVE PASSED A BROKEN MESH: the first taper came out at HALF its analytic volume with boundary 0,
0 degenerate and chi +2 - because the apex fan was wound against the sides. Every topology test passed. So the pin
now checks three things a closed surface can still get wrong: each DIRECTED edge appears exactly once (inconsistent
winding), the signed volume against the analytic solid (orientation), and chi only after both. A closed mesh with
half its volume inside out is exactly the class of failure that reports success.

## A falsifiable prediction, stated before the run (Saturday 5 December, 00:58)

Wiring the claws and toes to core/sweep1.py replaces eight thin implicit bones per side with eight explicit swept
solids. THE PREDICTION, written down before the audit so the result cannot be explained after it:

  1. the 36-face hallux island at (-0.070, +0.042, +0.008) is GONE
  2. components fall from 31
  3. the thin-feature guard's "25 of 37 bones under one cell" falls by the eight claw and toe bones per side
  4. IF THE ISLAND SURVIVES, the cause was never resolution and the thin-feature story was wrong.

## A collision in core, named rather than left to happen twice (Saturday 5 December, 00:58)

core/sweep1.py is a second sweep in core. The kernel agent has landed `sweep_profile` and `ribbon` in core/kernel1.py
tonight, also with parallel-transport frames - I have not seen that file, it is not in this tree at 5d0df06, so this
note is written from what I was told rather than from the code. Two sweeps is exactly the duplication a kernel exists
to end, and the rule holds: a fix only goes in if it is the general one.

MY ARGUMENT, for the kernel agent to settle rather than for me to settle alone: sweep_tube carries the better apex
story. A station with both radii zero becomes ONE VERTEX met by a fan, so a taper to a point has no collapsed ring
and no degenerate faces - measured here at 0 degenerate on a claw-shaped taper, against 22 degenerate at a 0 % tip
for the vane grids that need PRIM_TIP_FLOOR. If sweep_profile closes a taper by collapsing a row, that difference is
worth keeping; if it does the same thing, sweep1.py should be deleted and this log entry is the reason it existed.

WHAT THIS MEANS FOR THE CLAWS: they are built on sweep1.py tonight because they need to exist, but they are not
evidence that core needs two sweeps. The reconciliation decides which module the claws import.

## The claws and toes are explicit swept solids, and the prediction is scored (Saturday 5 December, 01:01)

`foot_geometry()` now holds the feet as DATA - three toes and their claws, the hallux and its claw, per side - and two
meshers read it: `bones()` declares them as implicit bones when FOOT_MODE=implicit, `foot_parts()` builds them with
core/sweep1.py when FOOT_MODE=explicit. One set of numbers, so the A/B below changes the mesher and not the anatomy.
FOOT_MODE is a MEASUREMENT SWITCH and goes once this comparison is recorded.

EH=0.013 STAGE=5, the same build, only the mesher changed:

                        V      F     boundary  non-manifold  degenerate  parts  components
  implicit (old)     15,016  29,932      0          0            0        29       31
  explicit (new)     17,515  34,868      0          0            0        45       48

THE PREDICTION, SCORED AGAINST WHAT WAS WRITTEN BEFORE THE RUN:

  1. THE 36-FACE HALLUX ISLAND IS GONE. CONFIRMED, by A/B and not by inference: the implicit run contains a 36-face
     component at (-0.070, +0.042, +0.008) with chi +2; the explicit run contains no 36-face component anywhere. The
     island was resolution - a 0.5 mm claw tip sampled at a 13 mm cell - and meshing the feature instead of sampling
     it removed it. The thin-feature story holds.
  2. COMPONENTS FALL FROM 31. WRONG, AND THE PREDICTION WAS BADLY FORMED. They rise to 48, because sixteen explicit
     solids are sixteen separate connected components and the implicit body used to fuse the feet into itself. A
     component count is not comparable across two meshers: 29 parts + 2 slivers = 31 before, 45 parts + 2 slivers =
     47 after, and the build reports 48. THAT LAST ONE IS UNACCOUNTED. Two slivers remain, both 20 faces, at
     (-0.018, -0.528, +0.384) and (-0.019, +0.512, +0.384) - the same two the implicit run has - and I have not yet
     named the third. Nothing else changed in the body, so it is a bookkeeping fault somewhere in my reading of the
     audit's part list, and it is the first thing to name next run rather than an explanation to invent now.
  3. THE GUARD'S "25 of 37 BONES UNDER ONE CELL" FALLS BY THE EIGHT CLAW AND TOE BONES PER SIDE. CONFIRMED exactly:
     the explicit build declares 21 bones and reports 9 under one cell, thinnest 3.60 mm (browL) = 0.3 cells at
     h 13.00 mm. 37 - 16 = 21 and 25 - 16 = 9, so every claw and toe bone was one of the under-resolved ones and the
     six claws that headed the guard's list are gone from it.

Every one of the sixteen foot solids is closed, chi +2, 0 degenerate: toes 182 V / 360 F, claws 162 V / 320 F.

WHAT THIS DOES NOT SETTLE: the tip floor. The claws never used it - they are explicit now, and a swept tube ends at a
point without a collapsed row. The floor is still in the vane grids, and the sheet primitive that would remove it
still has an open gate.

## The feet, looked at: three views, and the claws are the wrong length (Saturday 5 December, 01:03)

renders/eagle/feet_explicit_p02.png - the RIGHT foot alone, 8 solids, side / three-quarter / from underneath. The four
digits are distinguishable (three forward, the hallux back), every digit ends in a point, and the picture is of a
grasping foot rather than of a bag of parts. That is what the render was for, because a closed chi +2 solid that
points its talons at the sky passes every test in the audit.

LOOKED AT, THEN MEASURED, and the measurement is the bad news:

  toe chords      middle 64.6 mm, inner 53.1 mm, outer 51.3 mm, hallux 49.5 mm   (reference: middle toe 60.5 mm,
                  so +7 % - the toes are right)
  claw bend       forward claws 23.9 / 24.2 / 25.7 deg, hallux 40.4 deg at the single kink
  claw length     forward claws 47.4-49.0 mm chord, hallux 61.4 mm chord and 65 mm along the path
                  (reference: hallux claw 48 mm) - SO THE HALLUX CLAW IS ABOUT 35 % TOO LONG AND THE HOOK IS SHALLOW

The claws are topologically perfect and anatomically wrong: too long, and bent 24-40 deg where a talon hooks much
harder. That is a SHAPE item and it queues behind the topology work rather than jumping it, but it is written down
because the render is the only instrument that found it and nothing in the audit could have.

## The component count, fully accounted (Saturday 5 December, 01:03)

The unaccounted component was the implicit NETWORK BODY itself, which the audit prints in the whole build and does not
list among the parts. Both modes close exactly:

  implicit   29 parts (8 eye solids + 21 bones) + body 1 comp + the 36-face hallux island       = 31
  explicit   45 parts (8 eyes + 21 bones + 16 foot solids) + body 1 comp + 2 slivers            = 48

AND THE TWO SLIVERS ARE NEW, at the WING TIPS: (-0.018, -0.528, +0.384) and (-0.019, +0.512, +0.384), 20 faces each.
They do not exist in the implicit run, which has the hallux island instead. Removing sixteen foot bones perturbed the
field everywhere and flipped two wing-tip cells into separate islands, so two features of the same class - thinner
than a cell - traded places between builds. The honest reading of "48 components" is therefore that the count is not
stable against an unrelated edit, and it will not be evidence of anything until those tips are meshed like the claws.

## The rump pinches: measured, and the carrier is not the base (Saturday 5 December, 01:04)

11 pinch vertices in the explicit build (18 in the earlier one - the count moves with the bones, which is itself the
lesson from the wing tips). Field sign first: negative is INSIDE the body (the carrier's root at TAIL_BASE
(-0.095, 0, 0.235) reads -0.042 m, which is where it belongs; the fan's far end at (-0.410, 0, 0.108) reads +0.139 m).

THE PINCH LINE, measured on the built body:

  x = -0.256, z = +0.208, y from -0.028 to +0.036    body field -0.0063 m at every one of them
  one further pinch at (-0.179, -0.029, +0.221)      body field -0.0076 m
  h = 13.00 mm, so HALF A CELL IS 6.50 mm

So the carrier's sheet sits 6.3 mm under the rump's skin - 0.48 of a cell - along a line 64 mm wide. That is the whole
fault: where two surfaces lie within half a cell of each other, marching cubes merges them AT ISOLATED VERTICES, which
is a pinch by definition (two sheets meeting at one point), and a pinch makes chi odd. It is not a modelling error and
not the fan's shape; it is the sheet failing to cross the skin cleanly.

CORRECTION TO THE BRIEF: this is NOT the carrier's base section. TAIL_BASE is at x = -0.095 and the pinches are at
x = -0.256, which is 50 % along the carrier - the line where the fan's carrier emerges from the rump, not where it is
attached. The base is 40 mm inside the body and fine.

THE RULE, and it is general: a sheet that leaves a body must CROSS the skin transversally and clear it by more than one
cell on both sides. A sheet that grazes the surface at half a cell produces pinches at every vertex along the graze,
and no amount of work on the sheet's shape can fix it - the fix is depth, not form.

## Two standing rules from the exam, written down so the next body inherits them (Saturday 5 December, 01:04)

1. A SHAPE MEASUREMENT RIDES WITH THE TOPOLOGY AUDIT ON EVERY BODY. Every topology test we own proves closure and none
of them can see form: a claw 35 % too long, hooking at 24 deg, passes closed, chi +2, 0 degenerate and analytic volume.
So the audit carries a measured-shape line beside the topology line, not a later correction.

2. THE CLAW SHAPE ITEM, made falsifiable rather than "make it better":
   - the bend is DISTRIBUTED along the claw with the tightest curvature in the last third; a single kink at any angle
     is the wrong construction, not merely too small an angle;
   - the hallux claw to a 48 mm chord (it is 61.4 now, 35 % long, and the hallux is the diagnostic claw);
   - the forward claws KEEP their 47-49 mm chords - against a 60.5 mm middle toe that ratio is plausible.
   - the side view is not the judge (the toes are near-coplanar and collapse into one tube); the three-quarter and
     underside views discriminate. On a sheet for the user, pose the foot in GRASP, never flat.

QUEUE, in order: rump pinches (measured, fix not yet applied), handle count, wing tips as explicit solids, claw shape.

## The pinches are the TAIL'S OWN EDGE, and my first answer was wrong (Saturday 5 December, 01:06)

MY EARLIER ENTRY IN THIS FILE IS WRONG and is left standing so the mistake is visible. I wrote that the fan's carrier
sits 6.3 mm under the rump's skin at 0.48 of a cell, and that the fix was depth. The measurements do not support it:

  the pinch points are 6.27 mm inside the TAIL bone's own field, and the NEXT nearest bone is 48 mm away
  the fan's carrier at that x is 67 mm OUTSIDE the body; the nearest rectrix is 51 mm away; the nearest other bone 121 mm

What I had done was read the body field AT the pinch points and attribute it to the carrier, without ever measuring the
carrier's clearance. The field value at a pinch says where the pinch is, not what made it.

WHAT IS ACTUALLY THERE. The tail bone at x = -0.256 is a slab about 13 mm thick: its own field runs +1.5 mm at
z 0.200, -3.5 at 0.205, -4.2 at 0.210, +0.8 at 0.215, and it is inside only between z 0.2005 and 0.2135. In y it is
inside to y +-0.06 and positive at +-0.08. So the pinch line lies along the slab's MIDPLANE at h 13 mm, and the slab
is 1.0 cells thick.

AND REFINING THE MESH DOES NOT FIX IT, WHICH IS THE IMPORTANT PART. At h = 10 mm the pinches do not go away, they
MOVE: from y -0.028..+0.036 (the slab's middle) to y -0.057..+0.053 (its edges), and there are more of them. So it is
not thickness and not a resolution setting. The tail's edge is a crease about one cell thick that the extractor cannot
resolve, and refining only relocates the fault to the edge where it belongs.

RULE: when refining a mesh MOVES a fault instead of removing it, the fault is a feature size relative to the cell, and
no h will remove it. The feature has to be meshed - the tail as an explicit plate with a real edge, the way the claws
now are - or its section needs an edge radius of two cells or more.

## The nine-station angle field, as asked (Saturday 5 December, 01:06)

Nine stations across the carrier's 284 mm width, spine tangent (-0.829, 0, -0.559), angle between the spine and the
local surface normal at the emergence:

  v -1.00  NO CROSSING, closest approach +32.1 mm at x -0.151
  v -0.75  NO CROSSING, +23.0 mm at x -0.141
  v -0.50  NO CROSSING, +13.0 mm at x -0.130
  v -0.25  emerges u 0.077 at x -0.119 z 0.226, spine-vs-normal 59.6 deg, normal (-0.05, 0.55, -0.83)
  v  0.00  emerges u 0.122 at x -0.132 z 0.217, spine-vs-normal 12.4 deg, normal (-0.69, 0.00, -0.72)
  v +0.25  emerges u 0.077 at x -0.119 z 0.226, spine-vs-normal 59.6 deg, normal (-0.05, -0.55, -0.83)
  v +0.50  NO CROSSING, +13.0 mm at x -0.130
  v +0.75  NO CROSSING, +23.0 mm at x -0.141
  v +1.00  NO CROSSING, +32.1 mm at x -0.151

So the 25 degrees on the centre line was a property of the centre line: the spine crosses steeply at the middle
(12.4 deg from the normal, i.e. 78 deg to the skin) and shallowly at the flanks (59.6 deg from the normal, 30 deg to the
skin). And SIX OF NINE STATIONS NEVER CROSS THE SKIN AT ALL - the carrier is entirely outside the body from its first
sample to its last at every station beyond v = +-0.25. The fan is attached at its centre third and floats at its flanks.
That is a modelling fact worth its own line, and it is not what makes the pinches.

## A retraction, and the lesson that covers three faults (Saturday 5 December, 01:06)

`Network.dists` IS NOT DEFECTIVE. It returns a LIST of per-bone field arrays, one per bone, and `Network.field` takes
their elementwise minimum (core/skin1.py:342-345). My probe treated that list as a 2-D array and indexed it by bone
number, which produced "247 mm away" for a point 6 mm inside a bone. The factor of fifty was my bug. Nothing to route.

THE COVERING LESSON, stated once for all three addresses: NO AGGREGATE COUNT OF THIS BODY IS AN INVARIANT. Components
went 31 -> 48 without a shape change, pinch vertices went 18 -> 11 and then moved across the tail's section under a
mesh refinement, and the slivers moved from the hallux to the wing tips under an edit that touched the feet. Only
per-feature facts survive - which is why the sixteen foot solids and the eight eye solids are the only component
numbers in this file worth quoting.

## The two candidate pinch fixes, and why neither is applied yet (Saturday 5 December, 01:06)

Neither applies now that the cause is the tail's own edge, but the reasoning is recorded because the next person will
propose both:

LIFTING THE CARRIER CLEAR BY 13 mm IS NOT A FIX. It translates the fan. It may zero the pinches and it moves the fan's
attachment to the rump, so its acceptance is that the fan's silhouette is unchanged in the four views that were signed
off. If the outline moves it is the wrong fix however clean the topology comes out.

SINKING THE FAN'S EXIT DEEPER ONLY HELPS IF THE SPINE STEEPENS. Burying the root further along the same path moves where
the sheet emerges without changing the angle at which it emerges. The nine-station measurement says the spine crosses at
78 deg to the skin at the centre and 30 deg at the flanks, so sinking would help the flanks and do nothing at the centre.

THE GATE ANY PINCH FIX HAS TO MEET: the spine meets the skin at about 45 deg or steeper, the sheet is more than one cell
clear on both sides within a short distance of the crossing, zero pinch vertices, even chi, and the fan's outline unmoved.

## sweep1 is the studio's sweep now (Saturday 5 December, 01:06)

The kernel agent measured its own sweep against core/sweep1.py on a taper driven to zero: its version collapses the
section to a ring of 24 distinct-but-coincident vertices and produces 48 zero-area faces; sweep1 meets the zero-radius
station with ONE VERTEX and a fan, 0 degenerate. sweep1 is therefore the studio's sweep, not the eagle's. Rules: do not
rewrite it, do not fork it, do not grow a second endpoint path beside it in a scene, and if a scene needs a different
endpoint the change goes into sweep1 with a pinned case that every user inherits. The four pins stay in the file, not in
the scene, because the kernel agent is writing an adapter in front of it and those four cases will run under it.

THE OPEN QUESTION IT RAISES, queued behind the pinches and the handle count: can a SHEET's tip terminate at a single
vertex met by a fan of the last row, instead of collapsing the last row? That is the same trick that removed the tube
end's degenerate ring, and if it works on a sheet then PRIM_TIP_FLOOR goes away for a reason rather than by replacement.

## The tail is an explicit plate, and the pinches fall 11 -> 2 to a different address (Saturday 5 December, 01:09)

`tail_parts()` builds the tail as its own closed solid from the same centreline the bone used: a superellipse plate
(e = 2.6, thin vertical, wide lateral, 13 stations) swept by core/sweep1, which gained a section exponent for this and a
fifth pinned case - a plate at e 2.6 whose volume is 1.12 % of the analytic superellipse prism, closed, chi +2, 0
degenerate, winding consistent. Not booleaned into the body, as directed: a component boundary inside another solid is
not a seam anyone can see, and the union is the studio's unproven operation.

MEASURED, EH=0.013 STAGE=5:

  implicit tail   17,578 V 34,972 F 46 parts 49 components   11 pinch vertices along the plate's midplane, body chi -9
  explicit plate  17,606 V 35,028 F 46 parts 49 components    2 pinch vertices, body chi +0 (EVEN - one handle)

THE ELEVEN ARE GONE. The two that remain are NOT the tail: they sit at (-0.087, -0.029, +0.325) and (-0.087, +0.035,
+0.326), where the body field is +0.50 and +1.88 mm and the nearest declared features are humerusL 4.18 mm and trunk
5.14 mm on one side, humerusR 3.39 mm on the other. That is the SHOULDER, where the wing's humerus root meets the
trunk - the same class of fault at the next address, and the address the handle count already points at, since the body
is now chi +0, i.e. genus one.

They were there all along. The earlier runs listed six pinch vertices and the audit prints the first six, so the two at
the shoulder were behind the tail's five in the queue of things it prints. A truncated list is not a short list.

A ROOT HAS TO BE BURIED, NOT LAID AGAINST. The plate's first build put its root cap exactly on the trunk's rear pole -
the same point - and pinched at two vertices. Sinking the root two cells (26 mm) inside the rump fixed it. That is the
rule from the earlier entry applied to a solid instead of a sheet: overlap by more than a cell, and the cap disappears
inside the body.

THE PLATE, BY THE ORIENTATION LADDER the claws set: 394 V 784 F | boundary 0 | degenerate 0 | chi +2 | winding 0 |
signed volume +3.3281e-04 m3 (POSITIVE). One closed component, and it is its own component in the build - it is not
unioned into the body and it does not need to be.

## The plate is in the wrong place, measured (Saturday 5 December, 01:12)

The render was read as a rigid blade with feathers underneath it, and the numbers agree with the eye:

  plate   x -0.303..-0.066 = 237 mm long, y +-0.085 = 170 mm wide, z 0.194..0.250 = 56 mm tall
  fan     x -0.374..-0.102 = 272 mm long, y +-0.118 = 235 mm wide, z 0.061..0.247 = 186 mm tall
  plate thickness 18.0 mm at the root, 11.0 mm at the tip - a blade all the way out, not a stubby base

Station by station, plate mid-surface against the fan's z envelope at the same x (mm):

  x -0.293  plate 201.2  fan  98.8..128.0  OUTSIDE, 73 mm above
  x -0.257  plate 207.4  fan 122.0..150.7  OUTSIDE, 57 mm above
  x -0.221  plate 212.7  fan 150.9..179.0  OUTSIDE, 34 mm above
  x -0.184  plate 219.9  fan 173.9..201.6  OUTSIDE, 18 mm above
  x -0.148  plate 227.7  fan 201.3..225.0  OUTSIDE,  3 mm above
  x -0.112  plate 233.9  fan 225.1..246.6  INSIDE

THE CAUSE IS NOT LENGTH OR THICKNESS: the plate follows the BONE's old centreline and the rectrices never lay on that
line. At x -0.257 the plate's mid-surface is at z 207 mm and the fan spans 122-151 mm - the fan hangs 57 mm below the
line the plate was built on. No thickness and no shortening would have fixed it; it would still have floated.

RULE: A PROXY SOLID IS POSITIONED RELATIVE TO WHAT IT IS HIDDEN INSIDE, NOT RELATIVE TO THE BONE IT REPLACED. The
bone's centreline is where the skeleton was, and the feathers are not there.

## The shoulder pinch is a blend, and the blend is 8 mm (Saturday 5 December, 01:12)

With the network's blend at 8 mm instead of 0.75 mm, the build comes out with ZERO pinch vertices and the body at chi +2:

  EFILLET=8, EH=0.013   20,102 V 40,016 F | boundary 0 | non-manifold 0 | degenerate 0 | body chi +2 | 0 pinches

So the two shoulder pinches are a crease the 0.75 mm blend cannot smooth at a 13 mm cell - the two surfaces approach
within a cell and the union's crease is sharper than the cell. The fix may be a blend rather than a burial. It is a
GLOBAL parameter: it changes every blend on the body, so it needs the silhouette gate before it counts, and it is not
adopted here.

## The plate, repositioned relative to the fan (Saturday 5 December, 01:13)

`tail_parts()` no longer reads the bone's centreline. It takes the FAN's own mid-envelope line station by station, thins
the section toward the tip, ends 60 mm inside the fan's tip, and keeps the 26 mm buried root. The same station table,
after the rebuild (mm):

   x -0.304  plate mid 105.6   fan  92.9..122.3   INSIDE
   x -0.268  plate mid 130.2   fan 116.2..145.0   INSIDE
   x -0.232  plate mid 154.4   fan 139.3..167.7   INSIDE
   x -0.196  plate mid 179.9   fan 168.1..191.2   INSIDE
   x -0.161  plate mid 203.3   fan 191.0..218.5   INSIDE
   x -0.125  plate mid 228.4   fan 213.8..241.0   INSIDE

Six of six INSIDE, against five of six OUTSIDE before. Plate 394 V 784 F, chi +2, signed volume +1.7683e-04 m3
(positive), x -0.316..-0.077 so it ends 58 mm before the fan's tip at -0.374, y +-0.085 inside the fan's +-0.118.
Its half-thickness now comes from the envelope (half_z minus one cell, clamped) instead of being a constant, so it is a
few millimetres thick along most of the tail rather than an 11-18 mm blade. The build is unchanged at 17,606 V 35,028 F
with the same two shoulder pinches, and the render now shows the plate inside the fan rather than above it.

## The humerus root buried, and the pinches move again (Saturday 5 December, 01:17)

Burying the humerus root 26 mm inside the trunk, the way the tail plate's root was buried:

  before   pinches 2, both at (-0.087, +-0.03, +0.325), body chi +0
           shoulder dihedral median 4.5 deg, p99 78.3, max 167.7, 90 face pairs above 60 deg
  after    pinches at (-0.030, -0.249, +0.364), (-0.029, +0.247, +0.364), (+0.121, -0.066, ...) - the SHOULDER PAIR
           IS GONE and the count did not fall; body chi -2
           shoulder dihedral median 4.2 deg, p99 73.4, max 176.9, 78 face pairs above 60 deg

So the burial worked at the address it was aimed at and the fault relocated to the wing at mid-span (y +-0.25) and to
the neck, exactly the signature the tail's own fix showed when the tail's eleven moved to the shoulder. A marginal
improvement in the crease with a slightly WORSE maximum fold: 176.9 deg, which is a fold and not a crease.

RULE, third time at a third address: BURYING A ROOT FIXES THE ADDRESS IT IS AIMED AT AND REVEALS THE NEXT ONE. That is
useful, not disappointing - each burial converts an unnameable fault into a named address - but it means the pinch count
is the wrong measure of progress and the addresses are the right one.

## The blend guard, resolved per joint (Saturday 5 December, 01:17)

core/skin1.py now prints, after the joints are built:

  blend guard: 19 joints, fillet = 0.75 x the smaller joint radius; 9 of 19 have a fillet below half a cell or
  switched off by the gate at h 13.00 mm - EXPECT A CREASE THERE: skull-beakLower 5.62 mm = 0.43 cells,
  skull-browR 2.40 mm = 0.18 cells, skull-browL 2.40 mm = 0.18 cells, skull-ringR 3.60 mm = 0.28 cells,
  skull-ringL 3.60 mm = 0.28 cells, humerusR-forearmR 10.41 mm = 0.80 cells GATED OFF

It prints in mm AND in cells so the next body inherits the rule rather than a number, and it names the joints that are
gated off - a joint with no fillet at all is a crease by construction. Not used to change any value: the fold at the
shoulder is not a fillet problem and melting the anatomy to pass a topology test is the worst trade available.

## The tail proxy is a ROOT STUB, and zero visibility is not achievable (Saturday 5 December, 01:18)

The plate now spans 55 mm into the fan from the buried root instead of the fan's whole length (TAIL_STUB, 0.055 default).
Visibility counted with a z-buffer rasteriser at a FIXED 0.4 mm per pixel anchored on the fan's box, so the numbers are
comparable between runs and are areas, not counts in a fitted frame:

                          side        top        front      three-quarter
  full plate (240 mm)   1,649 mm2  21,758 mm2  14,511 mm2   16,348 mm2
  root stub (55 mm)       435 mm2   3,532 mm2   1,952 mm2    2,289 mm2

The stub is four to seven times less visible and it is NOT invisible. ZERO IS NOT ACHIEVABLE while the proxy is a solid
under a fan of nine separated bands: the bands have gaps by design, so any solid beneath them shows through those gaps
from every direction, and moving it to the envelope's lower bound made it worse rather than better (113,330 against
107,497 pixels in the earlier fitted-frame count). The honest options are to accept a visible skin area with this
number attached, or to close the fan's gaps, which is a change to the fan and therefore to the outline.

Note also that in the full-plate top view the plate covered MORE pixels than the fan (135,988 against 124,528): the
proxy was the largest object on screen. At the stub it is 3,532 mm2 against the fan's 233,520.

## The tail stub closed, and the skull A/B with the price of the finer cell (Saturday 5 December, 01:27)

The stub is closed on the parent's reading of the render: it shows only at the root, a compact block where the nine bands
converge, and it reads as flesh rather than as a sheet. The four numbers stand on the table above. The same picture shows
the real fault: THE RECTRICES ARE FLAT PLANES STACKED LIKE A HAND OF CARDS - nine separate cards, parallel, with clear air
between them from base to tip. A real fan is closed at the root and separates only near the tips, each rectrix a curved
blade that overlaps its neighbours. That is the next modelling change and it is the parent's call, taken on the picture:
overlap of about a tenth of a rectrix width at the base tapering to touching at the tips, a named shingling order in z
rather than intersecting cards, a shallow dihedral along each rectrix, and the outer outline unchanged.

## Skull A/B: the four candidates are real form and they are thin (Saturday 5 December, 01:27)

One build per side, EH 0.013 STAGE 5, EBROW/ECERE/ERING 1 against 0. Both rasterised at a FIXED 0.4 mm per pixel in a
501 x 501 px window (200 mm) centred on the skull at (0.200, 0, 0.420), so only the head is in frame. A pixel is changed
when the builds disagree about having a surface there, or agree and differ in depth by more than one cell (13 mm).

  view            head px A   head px B   silhouette   depth > 1 cell   changed
  side                57,310      57,206          104                0       104
  front               37,537      37,537            0            1,211     1,211
  three-quarter       53,517      53,487           30               11        41
  top                 53,400      51,787        1,613                0     1,613

The head does not lose its brow: the shelf is in the silhouette from above (1,613 px = 258 mm2) and the ring and cere
stand off the skull in depth from the front (1,211 px = 194 mm2), about 3 per cent of the head's visible area in the two
views that see them. Side and three-quarter barely move.

AND REMOVING FOUR BONES CHANGED THE BODY MESH BY 2 VERTICES AND 4 FACES (3,700 V 7,400 F against 3,698 V 7,396 F). At a
13 mm cell the field can only just see these features - the same lesson as the joint fillets - which is why this A/B had
to be a pixel diff and not a face count. A face count would have said the features do not exist.

## The price of the finer cell (Saturday 5 December, 01:27)

The binding candidate is the brow's LATERAL thickness at its tip: brow_section is 11.0 mm radial and 6.4 mm lateral at
the root, 6.0 and 3.6 mm at the tip; cere is 23 to 19 mm; ring is 9.6 mm radial and 12.4 mm axial. So the h that makes
all four at least one cell is 3.6 mm, set by the brow's thin direction and not by its size.

Measured, head-and-neck mesh only (STAGE 2, same bones):

  h 13.0 mm   3,720 F   11.4 s
  h 6.5 mm   15,020 F   33.1 s     face ratio 4.04 against the 1/h^2 prediction of 4.00
  h 3.6 mm   did not finish inside a 112 s window, twice - so its time is a LOWER BOUND above 112 s and there is no
             wall-clock number for it

Extrapolated on the law that pair confirms (13.03x the faces at 3.6 mm): the same head mesh 48,500 F; the body mesh
7,400 -> 96,400 F; the whole object with its 27,900 F of separately-built parts about 124,000 F against 35,300 now. Time
from the measured 2.90x growth for 4.04x faces gives about 80 s for the head mesh and about four minutes for the full
body, and the measured lower bound already beats the head-mesh figure, so four minutes is optimistic. THE FACE COUNT IS
TRUSTWORTHY AND THE TIME IS NOT.

Reading: at 13 mm the cell already carries everything the head is read from - the hook, the cere, the ridge - and the
finer cell buys about 3 per cent of head area for 3.5x the faces. That is a decision for the parent, not a rebuild taken
on a number.

## The enclosed-hole gate has a before number, and the four views are never collapsed (Saturday 5 December, 01:28)

Instrument: /tmp/fanhole.py - nine rectrices only, z-buffered at a FIXED 0.4 mm per pixel in a window of the fan's own
box plus 8 mm, background flood-filled from the border, any background the flood cannot reach counted as enclosed,
components labelled. On the fan as it stands, BEFORE any change to a rectrix:

  view            fan px   hole px   hole mm2   holes   largest hole
  side            19,475     2,619      419.0   1,470   x 59..97 mm, y 39..65 mm
  top            240,549         0        0.0       0
  front          163,128         0        0.0       0
  three-quarter  195,269         0        0.0       0

ZERO IN THREE VIEWS AND 1,470 SLIVERS IN THE FOURTH. That is not a fan that is nearly right; it is three views that are
BLIND to this fault class, because the nine cards overlap in projection from above, in front and from three-quarter and
only separate edge-on.

RULE, and the parent's: NEVER COLLAPSE THE FOUR VIEWS INTO ONE NUMBER. Report them separately and require all four. A
combined figure would dilute 1,470 faults into something that reads like a rounding error, and a check that is blind in
three quarters of its field must not be the one that decides. For the same reason the silhouette judge stays REPORTED
and not gated until it has been calibrated.

So for the fan change the side view is the honest instrument and the other three are the check that the outline did not
break.

## The topology stated as two numbers, the stub's station table, and the first of the nine (Saturday 5 December, 02:15)

TOPOLOGY at HEAD c95b1ca, EH 0.013 STAGE 5, all 47 parts, 17,570 V and 34,964 F: boundary edges 0, non-manifold
edges 0, degenerate faces 0, no component with a negative signed volume, total 8.3411e-03 m3. The SAME body is 48
shells, chi +88, genus 4.0. Both are true and a reader needs both: the genus is 2 on the body's main shell (chi -2)
plus 1 on each of the two orbit rims (part3 and part7, 768 V 1,536 F, chi 0, one per side); 2 + 1 + 1 = 4 and
2 x 48 - 88 = 8 = 2 x 4, so the arithmetic closes on the body that audits clean.

THE STRAY ISLAND STILL EXISTS. The body is TWO shells: the main shell and a 12-face, 8-vertex closed shell at
(-0.047, 0.395, 0.371), signed volume +4.96e-11 m3 = 0.05 mm3, a cell-sized fragment and the smallest component in the
build by a factor of forty. It is what the engine's own thin-feature guard predicts: at h 13.00 mm it names browL at
3.60 mm = 0.3 cells as the thinnest declared feature and says 8 of 20 bones are thinner than one cell - browL, browR
3.60, beakLower 7.00, handL, handR 7.20, ringL, ringR 9.60 and two past the truncation - EXPECT FRAGMENTS. No radius
was bent to remove it.

## The stub re-measured: four views, and the station table that shows the diagnosis fixed (Saturday 5 December, 02:15)

Fixed 0.4 mm per pixel, plate pixels and the fan's own pixels in the same frame:

  side            2,721 px =   435.4 mm2   fan  17,723 px
  top            22,076 px = 3,532.2 mm2   fan 233,520 px
  front          12,197 px = 1,951.5 mm2   fan 154,142 px
  three-quarter  14,306 px = 2,289.0 mm2   fan 186,074 px

  station table - plate mid-surface against the rectrices' z envelope at the same x, mm:

  x -0.147   plate mid 213.2 +- 8.7   fan 201.3..227.4   INSIDE
  x -0.138   plate mid 219.2 +- 8.6   fan 207.3..235.4   INSIDE
  x -0.128   plate mid 225.1 +- 8.6   fan 213.4..241.0   INSIDE
  x -0.118   plate mid 230.9 +- 7.8   fan 219.4..246.6   INSIDE
  x -0.108   plate mid 235.5 +- 6.4   fan 225.1..246.6   INSIDE
  x -0.099   plate mid 238.7 +- 1.4   fan 230.7..246.6   INSIDE
  x -0.089   no samples - the plate ends at x -0.077

Six of six INSIDE against five of six OUTSIDE by 3-73 mm when the plate followed the bone's centreline. Plate 226 V 448 F,
chi +2, volume +3.6258e-05 m3, x -0.159..-0.077, half-thickness tapering 8.7 -> 1.4 mm as the envelope closes.

## The first of the nine joints: the six skull joints are kept, and the cell barely sees them (Saturday 5 December, 02:15)

Question: does the shape need this feature, or is it below what the cell can see. A/B at 0.4 mm/px over the head only,
browR/L, cere and ringR/L in the field against removed: top 1,613 px = 258 mm2, front 1,211 px = 194 mm2, side 104,
three-quarter 41 - about 3 per cent of the head's visible area in the two views that see them, and 2 vertices and 4
faces of mesh for four bones. VERDICT: keep all four; the creases at those four joints are the price of keeping them,
and this is the number behind the sheet's accepted-crease line.

## The fan is already overlapped in-plane; the air is the Z PITCH, and the gate measures it (Saturday 5 December, 02:16)

BEFORE touching a rectrix, two measurements, because the assumption behind the fan change was that the bases do not
overlap. They do. Adjacent-band gap in mm of fan width at a given t, negative meaning overlap (fan 284 mm, one rectrix
58 mm, band half-width 0.2044 of the fan):

  t        gap 0-1   gap 3-4   gap 4-5   gap 7-8
  0.00       -58.0     -58.0     -58.0     -58.0
  0.25       -51.1     -50.8     -50.8     -51.1
  0.60       -41.5     -40.7     -40.7     -41.5
  0.90       -30.0     -28.8     -28.8     -30.0
  1.00       +18.8     +20.1     +20.1     +18.8

So the fan overlaps in-plane by 58 mm at the root and 29 mm at t 0.9, and separates only in the last 5 per cent where
the tip ellipse narrows. WIDENING THE BANDS WOULD FIX NOTHING.

The air is in Z. Each rectrix's mid-surface, station by station, sits 0.0-5.2 mm from its neighbour (median 1.5 mm) on
1.2 mm plates, over a stack ~15 mm deep - nine plates seen edge-on, which is the 1,470 enclosed slivers.

THE GATE AS A FUNCTION OF Z PITCH (same instrument, side view, only the pitch varied):

  gap mm   pitch mm   side holes px   mm2   n holes
   +0.20       1.40            2,619   419.0     1,470     <- as built
    0.00       1.20            1,164   186.2       893
   -0.40       0.80              189    30.2       139
   -0.80       0.40                0     0.0         0
   -1.10       0.10                0     0.0         0

ZERO ENCLOSED HOLES IS REACHABLE AT A 0.4 mm PITCH - and at that pitch the solids INTERPENETRATE by 0.8 mm, because they
already overlap in-plane by 58 mm. The gate closes by passing plates through each other, which is not what a feather
does. A real shingled tail needs each rectrix THIN WHERE IT TUCKS UNDER THE NEXT, with the z offset driven by the
overlap: zero separation where the bands overlap, opening only where they have separated, and an alternating order so
the stack is a shingle and not a deck of cards. That is a modelling decision for the parent (interpenetration as a
shortcut against a thickness that falls away in the overlap), not a rebuild taken here.

## Decisions taken on the fan, and the first see-through metric failing its own test (Saturday 5 December, 02:17)

The parent ruled: NO INTERPENETRATION. Adjacent feather solids may not pass through each other as a modelling shortcut;
the thickness falls away in the overlap and the shingle is geometrically clean. The reason is a fault class no gate can
see - two interpenetrating solids are closed, manifold, zero boundary and zero degenerate, so every check passes, and it
would sit in the library as the accepted answer to a seam. Also ruled: the enclosed-hole gate is REPLACED by depth of
see-through (option a) rather than dropped, because dropping the side view removes the only witness to the fault class,
and a gate that stops looking is indistinguishable from a body that stopped failing. Three conditions on the change of
metric: the old gate is DEPRECATED WITH ITS PITCH TABLE BESIDE IT, never deleted; the new threshold is derived from what
a real shingled tail does, independently of this body, and fixed before the after number; and the new metric's before
number is taken on the fan as it stands and recorded beside the old one.

## The new metric, first attempt, and why it is not a gate (Saturday 5 December, 02:17)

Implemented the cheap way: at each enclosed background pixel, twice the distance to the nearest surface in the same
view, at 0.4 mm/px. On the fan as it stands:

  side   enclosed 2,619 px = 419.0 mm2   air width 0-1 mm: 2,619; 1-2: 0; 2-3: 0; 3-5: 0; >5: 0
         median 0.80 mm, p90 0.80, max 0.80   |  over a 3 mm threshold: 0 px
  top, front, three-quarter: no enclosed background

TODAY'S FAN PASSES IT. The measure saturates at 0.8 mm because the slivers are two pixels wide at 0.4 mm/px, so the
distance transform can only return one pixel: it measures the projected WIDTH of the sliver in the image, not how far a
ray travels through air. A metric that cannot exceed 0.8 mm cannot carry a 3 mm threshold, so it is not kept as a gate
and the old gate is NOT retired onto it.

What it does establish: the air gaps are THIN in projection (~0.8 mm, two pixels) and long along the ray. So this is not
a few wide gaps, it is many narrow ones running the length of the fan, and those want different fixes.

NEXT, contained: the free path along the ray - a second depth buffer looking the other way, chord = exit - entry for
enclosed pixels; or a much finer raster (0.1 mm/px) so the sliver width is real. Threshold fixed from the real-tail
statement BEFORE the after number. Then the taper (z offset driven by the overlap, alternating order) and the after.

Also measured and NOT quoted as a result: a linear ramp across each rectrix's width (k 0 to 1.4 mm) took the side holes
from 2,619 to about 1,030 px and the hole COUNT from 1,470 to 355, but my edge-gap measure there compared the wrong edges
of adjacent plates, so the no-interpenetration claim in that probe is unverified and it is not evidence of anything yet.

## eagle_nest built on import and published LAYERS as a side effect; the wing read the accident (Saturday 5 December, 03:08)

scenes/eagle_nest.py ended with `V, F = main()` at module scope, so importing it built a ten-blade row and published
LAYERS into globals() only as a side effect of that call. scenes/eagle_wing.py line 33 reads EN.LAYERS, so the reference
existed only if something had already run eagle_nest's main(): a name that resolves by accident, with the accident
load-bearing. Measured: importing eagle_nest printed the row's own scene output and the whole wing import took over 90 s.

FIX, in the module and not in the scene (the wing scene was not written by me; the module is the eagle's and the defect
is in it): the module-level build is gone, `V, F = main()` is under an `if __name__ == '__main__'` guard, and a module
__getattr__ builds on the FIRST ACCESS to V, F or LAYERS and caches the result. Importing must not build; eagle_nest.LAYERS
must still work for the wing. Both hold:

  import eagle_nest            0.11 s, no build
  EN.LAYERS                    builds on first access (1.6 s), cached on the second, 10 (V, F) pairs
  EN.__getattr__('V') / ('F')  same path

RULE, the parent's and the second time tonight: WHEN A STATIC CHECK SAYS A NAME IS MISSING AND THE RUNTIME SAYS IT
RESOLVES, THE RUNTIME IS USUALLY THE LIAR. A name that exists only after something else ran is not a name, it is an
ordering assumption.

## The enclosed-hole gate is RETIRED, and the chord gate has its before number (Saturday 5 December, 03:09)

DEPRECATED, not deleted, dated 5 December 2026: the "background pixels enclosed by the fan's outline" gate. What it
measured: background inside the fan's projected outline, at a fixed 0.4 mm/px, in four views. Why it is retired: it
cannot be passed by an honest shingle, because nine plates at a 1.2-1.4 mm pitch seen edge-on have air between them by
construction, and the only way to zero was to drive the plates through each other - its own pitch table (2,619 px /
419.0 mm2 / 1,470 holes at 1.40 mm, 1,164 / 186.2 / 893 at 1.20, 189 / 30.2 / 139 at 0.80, zero only at 0.40 where the
interpenetration is 0.8 mm) is the evidence and it stays beside this entry. The distance-transform replacement is also
kept as a tombstone: it saturated at 0.8 mm because the sliver is two pixels wide, so it measured the instrument.

THE CHORD GATE, replacement, and its BEFORE number on the fan as it stands: rays cast only inside the fan's own projected
footprint at 1.6 mm spacing; air gap = the largest distance between consecutive surfaces along the ray; instrument floor
0.4 mm (one pixel); threshold FIXED BEFORE ANY CHANGE at 3.0 mm, from a rectrix being 1.2 mm thick.

  view            rays in footprint   see-through (no surface)   air gap median   p90     max      over 3 mm
  side                        1,380                176 = 12.8 %       26.37 mm   51.03   58.24    1,178 = 97.8 %
  top                        15,041                 63 =  0.4 %        1.15 mm    1.33    1.60        0 = 0.0 %
  front                      10,183                 15 =  0.1 %        1.71 mm    1.97    2.56        0 = 0.0 %
  three-quarter              12,203                 19 =  0.2 %        1.50 mm    1.75    2.14        0 = 0.0 %

The side view's median free path is 26 mm against a 0.4 mm floor - sixty-five times the floor - and the other three sit
under 3 mm with a 2.56 mm maximum. The metric discriminates and is not resolution-bound. Four views, never collapsed.

TWO BUGS ON THE WAY, both the same shape - a ray caster that misses everything reports a catastrophe, which is the mirror
of a gate that passes everything: (1) origins in the view frame but triangles in world coordinates, so every ray missed
and all four views read 100 per cent see-through; (2) rays restricted to the footprint but the frame mix still present
for top and front. FIXED BY TRANSFORMING THE TRIANGLES INTO THE VIEW FRAME, and the check that would have caught both is
a single hand-cast ray through the fan's middle (6 hits, tt 0.154..0.158 s) before trusting the grid.

## The control that decided the side view: it measures the viewpoint, and the fan has no holes (Saturday 5 December, 03:09)

CONTROL: the same nine blades widened 1.5x in y about their own centres, so the in-plane overlap goes from 58 mm to far
more than a full width - a fan with no gaps in its own plane by construction. Chord metric, same instrument, same floor:

  body            view            rays   see-through      air median   p90     max     over 3 mm
  real fan        side           1,380   176 (12.8 %)      26.37 mm   51.03   58.24     97.8 %
  CONTROL 1.5x    side           1,380   176 (12.8 %)      37.87 mm   76.55   87.35     99.2 %
  real fan        three-quarter 12,203    19 ( 0.2 %)       1.50 mm    1.75    2.14      0.0 %
  CONTROL 1.5x    three-quarter 14,929    22 ( 0.1 %)       1.55 mm    1.83   10.40      0.0 %

THE SIDE VIEW IS UNCHANGED BY THE CONTROL AND GETS WORSE, NOT BETTER - same 176 see-through rays, median 26.4 -> 37.9 mm.
Widening the blades cannot improve it, because the reading is not about in-plane coverage: it is about standing in the
fan's own plane and looking between plates separated in z. The 26 mm is a statement about the viewpoint, and the old
enclosed-hole gate made the same mistake, which is why the two agreed. TWO INSTRUMENTS SHARING A VIEWPOINT SHARE ITS
BLIND SPOT.

THE COVERAGE NUMBER, view-independent - blades projected onto the fan's own plane (its axis and lateral), 0.4 mm/px,
floor 0.16 mm2 per pixel, uncovered = inside the fan's outline and covered by no blade:

  the fan as it stands   covered 288,372 px = 46,139.5 mm2   outline the same   UNCOVERED 0 px = 0.0 mm2, 0 pieces
  CONTROL 1.5x wide      covered 362,117 px = 57,938.7 mm2   outline the same   UNCOVERED 0 px = 0.0 mm2, 0 pieces

ZERO UNCOVERED IN BOTH: the fan has no holes in its own plane. The question the gate was always trying to ask has the
answer "closed", and what made the fan look like a hand of cards is the z separation seen edge-on, which is a shingle's
real structure and not a hole. Consequence for the work: the taper becomes a SHAPE improvement (thick where exposed,
thin where it tucks) and not a fix for a topology fault - a smaller brief than the one it was.

## RETIRED: the enclosed-hole gate, onto COVERAGE, with the control as its tombstone (Saturday 5 December, 03:10)

WHAT THE OLD GATE WAS: background pixels enclosed by the fan's projected outline, at a fixed 0.4 mm/px, counted in four
views, target zero. Dated 5 December 2026 and retired for a measured reason, not because a body would not pass it.

WHY IT WAS WRONG: it counts air seen from a viewpoint, and nine plates at a 1.2-1.4 mm pitch seen edge-on have air between
them by construction. Its pitch table is the evidence that zero was unreachable without interpenetration - 2,619 px /
419.0 mm2 / 1,470 holes at pitch 1.40 mm, 1,164 / 186.2 / 893 at 1.20, 189 / 30.2 / 139 at 0.80, zero only at 0.40 where
the plates pass through each other by 0.8 mm - and the CONTROL above is the evidence that the side view is not measuring
the body: widening the blades 1.5x leaves it at the same 176 see-through rays and makes the median air WORSE, 26.4 ->
37.9 mm. A metric that gets worse when the defect is removed is not measuring the defect.

WHAT REPLACES IT, view-independent: COVERAGE IN THE FAN'S OWN PLANE. Blades projected onto the plane of the fan (its own
axis and lateral), rasterised at 0.4 mm/px, uncovered = inside the fan's outline and covered by no blade.

  the fan as it stands   covered 288,372 px = 46,139.5 mm2   outline the same   UNCOVERED 0 px = 0.0 mm2, 0 pieces
  CONTROL 1.5x wide      covered 362,117 px = 57,938.7 mm2   outline the same   UNCOVERED 0 px = 0.0 mm2, 0 pieces

THE CLAIM CARRIES ITS FLOOR: no uncovered region above 0.16 mm2 (one pixel at 0.4 mm/px) exists in the fan's plane. A gap
narrower than a pixel is invisible to this instrument and might exist; a finer run (0.1 mm/px, floor 0.01 mm2) is on the
list rather than a claim of a continuum.

SECOND OPINION, KEPT AND LABELLED: the chord gate (rays inside the footprint, air gap between consecutive surfaces,
floor 0.4 mm) is REPORTED, not gating. Its numbers - side median 26.37 mm with 97.8 per cent of rays over 3 mm, top /
front / three-quarter at 1.15 / 1.71 / 1.50 mm median and none over 3 mm - are a statement about where you stand, and the
control says so.

CONSEQUENCE FOR THE WORK: THE FAN WAS NEVER BROKEN, THE GATE WAS. The z separation is a shingle's real structure. The
taper is therefore a SHAPE brief - thick where a feather is exposed, thin where it tucks under the next - and not a fix
for a topology fault. A defect found in the instrument retires a defect chased for hours, and that is a better night's
work than adding a feature.

THE PATTERN, second time tonight and the first time it was mine: TWO INSTRUMENTS AGREED AND THE AGREEMENT WAS TAKEN AS
CORROBORATION, when both were making the same mistake because they shared a viewpoint. Agreement is evidence only when
the paths are independent. This case is worse than the first because the two instruments were built for different reasons
by different hands and still shared a blind spot - that is the version that will fool us again.

Evidence in the tree, not in /tmp: core/fancover1.py (coverage, both bodies) and core/fanchord1.py (chord, four views).

## The finer coverage run: no uncovered region above 0.01 mm2 (Saturday 5 December, 03:11)

core/fancover1.py now takes its pixel from FPXM so the claim can carry the floor it was measured at. At 0.1 mm/px, floor
0.01 mm2 per pixel:

  the fan as it stands   covered 4,614,261 px = 46,142.6 mm2   outline the same   UNCOVERED 0 px = 0.0 mm2, 0 pieces
  CONTROL 1.5x wide      covered 5,793,951 px = 57,939.5 mm2   outline the same   UNCOVERED 0 px = 0.0 mm2, 0 pieces

So the fan's closure is stated as NO UNCOVERED REGION ABOVE 0.01 mm2 IN THE FAN'S OWN PLANE, and the two runs agree on the
covered area to 0.007 per cent (46,139.5 mm2 at 0.4 mm/px against 46,142.6 at 0.1), which is a cross-check of the
instrument across two decades of pixel size rather than a repeat of the same measurement.

## The fan's closure has two independent routes, and the tip is a sub-cell singularity (Saturday 5 December, 08:17)

EXACT COVERAGE, no raster: core/fanexact1.py projects the blades onto the fan's plane, builds every triangle as a
polygon, unions them and takes uncovered = the union's own exterior minus the union. Validated FIRST on a square annulus
with a known hole (outer 10 x 10, hole 4 x 4 = 16.0000): outline 100.0000, covered 84.0000, uncovered 16.0000 against a
known 16.0000, OK to 1e-9. Then on the fan:

  exact            covered 46,141.985200 mm2   outline the same   UNCOVERED 0.000000000 mm2 in 7 pieces
                   whose areas are 2.5e-24 down to 9.6e-29 mm2 - floating-point dust, largest 1.5e-26 of a cell's area
  raster 0.4 mm/px 46,139.5 mm2 = 2.485 mm2 LOW  (-0.0054 per cent)
  raster 0.1 mm/px 46,142.6 mm2 = 0.615 mm2 HIGH (+0.0013 per cent)

SO THE FAN IS EXACTLY CLOSED, not merely closed above a floor, and the raster's floor in the claim's units is a couple of
square millimetres on 46,142, erring in both directions as boundary quantisation should. There is no region the raster
called covered that the boolean calls uncovered: the largest exact uncovered piece is 2.5e-24 mm2. TWO INDEPENDENT ROUTES
this time - polygon boolean against pixel fill, no shared code, and the boolean validated against a known answer rather
than against the raster. The 0.007 per cent pixel-size comparison is superseded as standing evidence and is recorded as a
CONSISTENCY check only.

THE SHEET TIP IS A SUB-CELL SINGULARITY, and the ring alternative was measured and refused. Measured on the built meshes
(boundary 0, non-manifold 0, so these are closed solids):

  outer rectrices 0,1,2,6,7,8   2 vertices spanning 0.14 mm at the tip, min triangle angle 0.77 deg, smallest face 0.598 mm2
  centre rectrices 3,4,5        4 / 16 / 4 vertices spanning 6.44 / 8.73 / 6.45 mm, min triangle angle 0.41 deg
  primaries                     12 vertices spanning 6.24 mm, min triangle angle 0.22 and 0.18 deg, smallest face 0.074 mm2
  tip to nearest other vertex   8.3 mm (outer rectrix), 12.9 mm (centre), 35.6-42.4 mm (primary)

0.14 mm is 0.01 cells at h 13.00 mm - a feature ninety times smaller than the cell. A RING-TERMINATED TIP WOULD NOT FIX
IT: at r = 0.07 mm every k from 2 to 12 gives a smallest edge of 0.04 to 0.14 mm, all below one cell, and even at the
centre rectrix with r = 4.37 mm the best case is k=2 at 0.67 cells. A CONSTRUCTION THAT CANNOT BE RESOLVED AT THE CELL IS
NOT A CONSTRUCTION, and a ring there would have looked like a fix. The tip goes on the sheet as an ACCEPTED SINGULARITY
beside the accepted creases, with its number (0.14 mm = 0.01 cells, triangles down to 0.4 deg on the outer rectrices,
0.18 deg on the primary).

## The exact instrument is the standing one, and its dependency is recorded (Saturday 5 December, 08:18)

STANDING INSTRUMENT FOR CLOSURE CLAIMS ACROSS THE TOOLBOX, not just for the eagle: exact polygon-boolean coverage in
core/fanexact1.py - project the faces onto the surface's own plane, union them, uncovered = the union's own exterior minus
the union - validated against a case with a KNOWN uncovered area before use (square annulus, hole 4 x 4 = 16.0000, got
16.0000 to 1e-9). The raster (core/fancover1.py, FPXM) is kept as a CONSISTENCY CHECK and named as one.

THE RASTER ERRS IN BOTH DIRECTIONS: 2.485 mm2 low at 0.4 mm/px and 0.615 mm2 high at 0.1 mm/px on 46,142 mm2. A
ONE-DIRECTIONAL ERROR WOULD HAVE BEEN A DIFFERENT FINDING - a bias, not quantisation - and it is the reason the agreement
is credible.

THE DEPENDENCY IS PART OF THE INSTRUMENT. shapely 2.1.2 is now recorded in DEPENDENCIES.md at the repo root with the
packages the rest of the tree needs, and core/fanexact1.py raises a named SystemExit when shapely is missing. There is
deliberately NO FALLBACK to the raster: a fallback that produces a plausible number is worse than an import error, and the
raster is the instrument this one exists to check rather than a substitute for it.

## A closed, edge-manifold body is not a solid: the bowtie, and the interpenetration rule beside it (Saturday 5 December, 08:24)

ONE ENTRY FOR TWO FAULTS, because they are the same fault: both are things a body can carry while every gate in this tree
says it is fine.

A BOWTIE IS A VERTEX WHERE TWO OR MORE FACE FANS MEET AT A POINT. The body mesh has FOUR of them at h 13.00 mm, and
boundary edges are 0 and non-manifold edges are 0 on every one of the 47 parts, so every edge test passes:

  vertex  840  (-0.0297, -0.2490, 0.3639)  fans 2, 8 incident faces
  vertex 1027  (-0.0295,  0.2473, 0.3638)  fans 2, 8 incident faces
  vertex 3309  ( 0.1206, -0.0663, 0.3396)  fans 2, 8 incident faces
  vertex 3374  ( 0.1210,  0.0640, 0.3398)  fans 2, 6 incident faces

EVERY EDGE STILL HAS EXACTLY TWO FACES AND THE SURFACE STILL CLOSES. What fails is that a neighbourhood of the vertex is
two cones joined at their apex, not a disc. Chi cannot see it either: the vertex is counted once whichever way its fans are
joined. So a check that counts edges CANNOT see the thing the check exists to guarantee, and the body can be closed,
edge-manifold, and still not a solid.

THE TESTS THAT ESTABLISH SOLIDITY ARE VERTEX FAN CONNECTIVITY AND VOLUME CONSISTENCY, not boundary and non-manifold edge
counts. core/fanbowtie1.py is the fan test: for each vertex, take the faces incident to it, join two when they share an
edge that contains that vertex, count the components; more than one is a bowtie. It runs beside the signed volume, because
a bowtie pair can also close with the wrong orientation and only the volume knows.

THE INTERPENETRATION RULE IS THE SAME CLASS OF FAULT. Two closed solids that pass through each other are each closed and
each edge-manifold; the union is not a solid, and no per-part edge count reports it. Both need the same discipline: a
topology claim about a body is a claim about the SET of its parts, and the tests that carry it are per-vertex connectivity
and volume, not edge counts.

INTERPENETRATION HAS NO TEST IN THE TREE. Only the fan test exists as code. The paragraph above is an argument about a
class of fault, not coverage of it, and this entry must not be read as if a test were running.

THE INSTRUMENT FAILED ITS OWN SELFTEST FIRST, and that is the part worth keeping. Version one ran a global union-find over
all faces and then counted roots per vertex. That is wrong: two faces in DIFFERENT fans at v can be joined through a path
elsewhere in the mesh, so the two fans read as one. It reported 0 bowties on a mesh that has 4. Its selftest also passed a
broken detector, because the second tetrahedron was built at vertices 4-7 and shared nothing with the first. Fixed: the
union-find runs PER VERTEX over only that vertex's faces, and the selftest's second tetrahedron reuses vertex 0. The test
now prints PASS on a known bowtie (two tetrahedra at one point: boundary 0, non-manifold-edge 0, chi +3, two fans at the
shared vertex). CHI +3 IS ODD, AND AN ODD CHI IS IMPOSSIBLE FOR A CLOSED SURFACE, so chi is a detector for this fault too -
which is why the body's chi of +0 does NOT clear it: an even chi is what a bowtie pair produces when both fans close. and PASS on a single tetrahedron, and only then runs on the bird.

WHERE THEY ARE: the nearest bone SURFACE to any of the four is 71.5 mm away at the wing pair and 18.1 mm at the shoulder
pair - 11.6 cells and 1.4 cells. They are NOT bone-envelope contacts, so no root move and no bone radius is the answer, and
the nearest-centreline attribution that pointed at the forearm is meaningless on a cambered chord section, where the
surface is a membrane rather than a tube.

## The wing's trailing edge is a declared feature 16 to 65 times thinner than the cell (Saturday 5 December, 08:24)

The wing bones carry airfoil_unit, whose trailing-edge term is te = 0.0025 in unit section space. Measured in metres on the
built sections, at the last station before the trailing-edge point:

  humerus  u 0.0  chord 230.0 mm  TE 0.578 mm = 0.044 cells   sub-cell for the last 3.2 mm of chord
  humerus  u 1.0  chord 185.0 mm  TE 0.464 mm = 0.036 cells   sub-cell for the last 5.5 mm
  forearm  u 0.5  chord 152.5 mm  TE 0.382 mm = 0.029 cells   sub-cell for the last 8.9 mm
  forearm  u 1.0  chord 120.0 mm  TE 0.300 mm = 0.023 cells   sub-cell for the last 59.1 mm
  hand     u 1.0  chord  80.0 mm  TE 0.199 mm = 0.015 cells   sub-cell for the last 39.4 mm

A SHARP TRAILING EDGE IS THE SHAPE, NOT A FAULT OF THE SHAPE: a wing closing to a line at its trailing edge is what an
aerofoil does. What the number says is that at h 13 mm the cell merges the two surfaces over that band, and the trailing
edge is declared on the sheet beside the tip as a feature below the cell - the same family as the brow at 0.3 cells and the
tip at 0.01 cells. Thickening it to suit the mesh is the ring again: a construction that would look like a fix.

IT EXPLAINS THE MERGE AND NOT THE BOWTIES. A sub-cell band makes two sheets meet; it does not make them meet at a vertex
with two fans, and the four vertices need their own answer. The trailing edge is not accepted as their cause.

## The criterion is a pin now, and it is RED on purpose (Saturday 5 December, 08:26)

core/test_fanbowtie1.py, in the pin set so the criterion does not live in a lane's memory. Four cases validate the detector
on known answers and one case judges the bird:

  PASS  a known bowtie is found                     bowties [0], fans at vertex 0 = 2
  PASS  and no edge test can see it                 boundary 0, non-manifold-edge 0
  PASS  and its chi is odd                          chi +3, impossible for a closed surface
  PASS  a known solid has no bowtie                 bowties []
  FAIL  the eagle body is a solid                   4 bowtie vertices: [840, 1027, 3309, 3374]

THE FAILURE IS THE POINT. The pin is red because the body has four bowties and a body with a bowtie is not a solid, even at
boundary 0, non-manifold 0 and an even chi. It stays red until the four are gone, and it is not annotated away.

## What meets at the four vertices, and what it would cost to remove them (Saturday 5 December, 08:26)

Each vertex has exactly two fans, and the geometry is the same shape four times: TWO SURFACE PATCHES THAT COME CLOSE AND ARE
WELDED AT A SINGLE VERTEX. They are the two sides of the wing's own skin, one above the other, and the closest they come
anywhere except the shared vertex is about a cell:

  vertex  840  (-0.0297, -0.2490, 0.3639)  fans 3 and 5 faces, normals 133.6 deg apart, patches 15.10 mm apart elsewhere
  vertex 1027  (-0.0295,  0.2473, 0.3638)  fans 3 and 5 faces, normals 129.7 deg apart, 12.62 mm apart elsewhere
  vertex 3309  ( 0.1206, -0.0663, 0.3396)  fans 3 and 5 faces, normals  84.5 deg apart, 11.12 mm apart elsewhere
  vertex 3374  ( 0.1210,  0.0640, 0.3398)  fans 3 and 3 faces, normals  94.3 deg apart,  1.40 mm apart elsewhere

1.40 mm is 0.11 cells, and 11 to 15 mm is 0.9 to 1.2 cells. So at every one of the four the two sheets are inside or just
outside one cell of each other over the patch and the field closes them at a point: the mesher's answer to a neck narrower
than the cell it is resolved on.

THE PAIRS ARE THE SAME FEATURE AND THE MESHER RESOLVED THEM DIFFERENTLY. Reflected in y, the two wing vertices differ by
0.21, 1.66 and 0.13 mm and the two shoulder vertices by 0.32, 2.26 and 0.18 mm - up to 0.17 cells. An authored symmetric
feature would be exact to the model's own precision. This is the same fault landing on two sides of a symmetric body with
different cell alignment, which is why the fan counts differ at the shoulder pair.

READ, AND IT IS A READ: the fix is not a bone move - the nearest bone surface is 71.5 mm away at the wing pair and 18.1 mm
at the shoulder pair, so no root and no radius is involved. Removing the neck means either separating the two sheets by more
than a cell where they now come within a tenth of one, or joining them over a real face band instead of a vertex. Both
change the shape at the wing root and the shoulder, which is the eagle's shape and not a topology decision to make here.
Not fixed in this window, by instruction.

## A sub-cell separation does not only merge a feature: it can break solidity (Saturday 5 December, 08:28)

BESIDE THE TIP RULE AND NOT A RESTATEMENT OF IT. The tip rule says a feature smaller than the cell is a DECLARED SINGULARITY
INSIDE A SOLID - the feather tip at 0.14 mm = 0.01 cells is still a tip of a solid body, and declaring it costs nothing.
This is the same cause with a different consequence: where TWO SURFACES come within a cell of each other, the field can weld
them AT A SINGLE VERTEX and the body stops being a solid, while passing boundary 0, non-manifold-edge 0 and an even chi.

So the two rules read together: a sub-cell feature that lives inside the surface is a shape fact to declare; a sub-cell
SEPARATION between two sheets is a topology fault that a shape note cannot cover. The instance is the four vertices -
840, 1027, 3309, 3374 - where the two sheets come within 0.11 to 1.2 cells and are joined at one vertex each.

## Which sheet each fan came from: one bone's own skin, twice over (Saturday 5 December, 08:28)

Traced through the skeleton's own fields rather than inferred from normals: every mesh vertex attributed to the field that is
nearest at it, out of the 20 the network carries.

  vertex  840  fan 0: 3 faces, all 3 points on forearmL (median |f| 0.08 mm), next bone 15.7 mm away
               fan 1: 5 faces, all 5 points on forearmL (0.45 mm), next bone 25.0 mm away
  vertex 1027  fan 0: 3 faces, all forearmR (1.77 mm), next 11.0 mm
               fan 1: 5 faces, all forearmR (0.14 mm), next 23.9 mm
  vertex 3309  fan 0: 3 faces, all humerusL (0.72 mm), next 33.5 mm
               fan 1: 5 faces, all humerusL (0.82 mm), next 18.6 mm
  vertex 3374  fan 0: 3 faces, all humerusR (0.50 mm), next 23.7 mm
               fan 1: 3 faces, all humerusR (0.74 mm), next 31.1 mm

BOTH FANS AT EVERY VERTEX BELONG TO THE SAME BONE, and the second-nearest bone is 8.9 to 33.5 mm away. At the vertex itself
the field it sits in is NEGATIVE by 3.5 to 6.3 mm - the surface passes through a point that is inside its own section. So this
is ONE AUTHORED SHEET folding back on itself, not two authored sheets that genuinely meet at a point: nothing about the
eagle's shape is wrong at these addresses, and the fix is in the construction - how the section's two sides are closed where
they approach inside the cell - not in the surface Mohamed authored.

That distinction is the one that decides who pays for it, and it is why the trace came before any shape question.

## The body's surface SELF-INTERSECTS at four points, and only the fan test sees it (Saturday 5 December, 08:29)

SAID PLAINLY, because it is the sentence that matters: the eagle's body surface PASSES THROUGH ITSELF at four points - 840,
1027, 3309, 3374 - and every other topology instrument in the tree reports it clean: boundary edges 0, non-manifold edges 0,
chi +0, 47 parts, 48 shells. The vertex-fan test is the only one that sees it. At each of the four the surface sits INSIDE
its own section by 3.5 to 6.3 mm, which is what a fold through the surface looks like from inside.

THIS IS THE INTERPENETRATION RULE'S OWN CLASS, WITH ONE BODY IN PLACE OF TWO PARTS: two parts passing through each other and
one part passing through itself are the same fault - a set of closed surfaces that is not the boundary of a solid - and no
count of edges reports either. What differs is only that the second can hide inside a single part.

WHICH SIDES THE FANS ARE, AND WHAT THE FRAME RECONSTRUCTION COULD NOT SETTLE. Rebuilding the section frame from the bone's
control polyline and its up vector puts the thickness coordinate at 2.6 to 3.5 half-thicknesses, outside the section's own
+-1, so that frame is NOT the sweep's frame and the absolute chord/thickness positions from it are not quotable. What it does
establish is relative and it holds under either scale: at every one of the four, BOTH FANS SIT AT THE SAME CHORDWISE STATION
and differ ACROSS THE THICKNESS AXIS - wing pair chord +0.84 / +0.84 (left, mirrored to -0.85 / -0.83 on the right), thickness
+3.50 / +2.62; shoulder pair chord -0.51 / -0.56 (mirrored +0.55 / +0.53), thickness -0.05 / +0.70. So the fold is a
THICKNESS-DIRECTION fold, not a leading-edge or trailing-edge fold, and it is not at the root either: the path parameter
sits at 0.11 to 0.25 of the bone, a fifth of the way along it.

IS THE FOLD IN THE AUTHORED POLYGON OR DOWNSTREAM? NOT IN THE POLYGON. airfoil_unit's outline is a simple closed curve by
construction: the upper and lower surfaces are separated by 2*yt/tk > 0 at every station except xc = 0 and xc = 1, where the
NACA thickness form gives yt = 0 and the two surfaces meet at a single point each (the leading and trailing edges). A simple
curve cannot fold through itself. So the self-intersection is introduced DOWNSTREAM of the authored polygon - by the section
being swept along a curved path with chord and thickness changing from station to station - and that is the repair that does
not touch a shape.

THE VOLUME CARRIES ITS POPULATION NOW. 7,809,789 mm3 is the SIGNED VOLUME OF THE MESH, and a signed volume summed over a
surface that folds through itself double-counts the region between the two sides at each fold, so it is not a clean solid
volume. The term is not measured; it is bounded: at each fold the double-counted region is inside a ball of radius equal to
the separation between the two sheets there - 15.10, 12.62, 11.12 and 1.40 mm - which sums to 28,530 mm3, 0.37 per cent of
the reported figure. So the number is good to better than 0.4 per cent and is stated as a signed volume of the mesh, not as
the solid's volume, until the folds are gone.

## CORRECTION: in the sweep's own frame the fold is at a CHORD END, and the earlier paragraph is superseded (Saturday 5 December, 08:30)

THE EARLIER PARAGRAPH IS WRONG AND STAYS VISIBLE ABOVE. It called the fold "thickness-direction ... not the leading edge, not
the trailing edge ... downstream of a simple authored polygon", from a frame rebuilt off the bone's control polyline. That
frame was not the sweep's: the sweep resamples the path through a spline at ds 4 mm and reports the frame itself. Its own
coords() gives (u, phi) with phi = atan2(N-coord/h, B-coord/w), 0 on the +B (thickness) side and +-90 on the +-N (chord) side.

MEASURED IN THAT FRAME:

  vertex  840  forearmL  fan 0 u 0.1351 = station  7/55, phi +37.2 deg   |  fan 1 u 0.2069 = station 11/55, phi +90.3 deg
  vertex 1027  forearmR  fan 0 u 0.1221 = station  7/55, phi -41.8 deg   |  fan 1 u 0.1988 = station 11/55, phi -90.7 deg
  vertex 3309  humerusL  fan 0 u 0.2441 = station 12/48, phi -129.3 deg  |  fan 1 u 0.1650 = station  8/48, phi -58.1 deg
  vertex 3374  humerusR  fan 0 u 0.2020 = station 10/48, phi +55.3 deg   |  fan 1 u 0.2283 = station 11/48, phi +100.7 deg

SO: the two fans are NOT a mid-chord thickness pair. Each fan pair spans from the section's B side toward its +-N axis, i.e.
from the skin to a CHORD END, and the chord ends are the two places where the authored outline closes to a single point
(yt = 0 at xc = 0 and at xc = 1). The fold is at the edge of the section, not across its middle.

AND THE STATIONS ARE NOT ADJACENT AT THE WING PAIR: station 7 and station 11, four stations apart, 16 mm of path. The path is
nearly straight there - curvature radius 4,417 mm against a half-chord of 88 mm, h/R 0.02 - so this is not the inside of a
bend and not a station-density crossing between neighbours. At the right shoulder the two fans ARE adjacent (10 and 11) and
the curvature is negligible there too (h/R 0.02).

CONSEQUENCE FOR THE FIX: the bounded repair I proposed does not apply. A crossing four stations apart is not station density
and not the interpolation between neighbours, and the location is the section's own edge, where the authored polygon closes
to a point. That is a shape-side question with a construction side to it, and it is not inside the sub-millimetre bound, so
it stops here and goes back as a number rather than as a repair.

## A zero-thickness edge is a DEGENERATE SURFACE REGION - the third form of one root cause (Saturday 5 December, 08:31)

THE ROOT CAUSE HAS THREE FORMS AND THEY ARE NOT THE SAME RULE:

  1. INSIDE THE SURFACE - a feature smaller than the cell is a SINGULARITY TO DECLARE (the feather tip at 0.14 mm = 0.01 cells).
  2. BETWEEN TWO SHEETS - a separation smaller than the cell WELDS THEM AT A VERTEX and the body is not a solid (the four
     bowtie vertices, where the surface passes through itself).
  3. ALONG AN EDGE - A ZERO-THICKNESS EDGE IS A DEGENERATE SURFACE REGION. The two sides of the skin are ZERO apart along it,
     so a mesh cannot represent it, no edge count sees anything wrong, and it can produce a self-intersection.

THE CONSEQUENCES, STATED PLAINLY BECAUSE THEY ARE THE RULE: a sharp leading or trailing edge is a LEGITIMATE AUTHORED SHAPE
and must not be thickened to suit the mesh; it must be DECLARED, with its consequences, wherever the body is described; and
any consumer that assumes a manifold surface has to know that this region is exactly where that assumption ends. Declaring it
is not a licence to leave the body non-solid - the declaration is what tells the next instrument which assumption it may not
lean on.

THE EAGLE'S INSTANCE: airfoil_unit closes its outline to a single point at BOTH chord ends (yt = 0 at xc = 0 and at xc = 1), so
the wing carries a knife edge along the leading edge and along the trailing edge. Measured in the sweep's own frame, at each
of the four bowtie vertices one fan lies ON THE SKIN (unit section coords B/w +0.57 to +0.80, N/h 0.60 to 0.89) and the other
lies ON THE CHORD AXIS (B/w -0.19 to -0.01, |N/h| 1.00) - the axis is the only place on the section where the two sides are
zero apart. The wing pair is four stations apart with negligible curvature (h/R 0.02), so this is not a bend and not station
density; it is the edge, closing.

PREDICTION STATED BEFORE THE PROBE, and it is only HALF CONFIRMED: I predicted the closing point lands on the wrong side of
the section at one of the four stations rather than the outlines overlapping in their own plane - i.e. a construction fault
rather than a shape consequence. The probe is consistent with that (the chord-axis fan is the closing point, and the other
fan is the skin beside it) but it does NOT settle it: the (w, h) used in my reconstruction come from the chord law, not from
the sweep's own interpolated arrays, and at |N/h| = 1.00 the point sits between the outline's two ends (0.6 and 1.4 in unit
chord), which a surface point cannot. So the reconstruction is still not the sweep's, and the construction-versus-shape
verdict is NOT taken here. It goes back as an open measurement rather than as an answer.

## The accessor exists; the verdict does not, and it is UNDETERMINED for a stated reason (Saturday 5 December, 08:32)

core41.sweep_field now attaches the section it actually used, per station: station_u, station_w, station_h, station_outline
(the resampled closed outline, (n_all, m, 2) in unit section space), station_path, station_frames (T, B, N from the same
_frames the field divides by), station_ds, station_ctrl, station_up. Read-only, geometry untouched, distance untouched. The
field is still the same callable; the build ran and coords() answered from it, which is the evidence that the change is
inert.

MEASURED AGAINST THE OUTLINE THE POINT CLAIMS TO BE ON, four vertices, nine points: the distance from a mesh surface point to
its own station's outline ranges from +0.015 mm to -7.75 mm WITHIN A SINGLE FAN (vertex 840, fan 0: +0.0002, -0.090 and
-0.0078 in unit space, which is 0.015 mm, 7.75 mm and 0.67 mm at that section's h of 86 mm). A surface point cannot be 7.75 mm
inside its own outline while another point of the same fan is on it, so the reconstruction is STILL not the field's local
values: the field refines the nearest station to a FRACTIONAL u and interpolates the section there, while station j's frame,
(w, h) and outline are the values at the sample, not at the point.

UNDETERMINED, AND THAT IS THE VERDICT FOR THIS WINDOW. The accessor removes one layer of guessing (the arrays are now the
sweep's own) and one remains: the per-point fractional-u section. The next step is not another probe: it is to have coords()
or eval() return the (w, h) and outline it used at that point, or to expose the interpolated section at a fractional u. Until
then, whether the four points are off their outline (construction) or on it with the outlines crossing (shape) cannot be
answered, and it is not answered here.

## The interpolated section is exposed; the verdict is STILL UNDETERMINED, and that is the verdict (Saturday 5 December, 08:34)

f.local(Q) now returns the section a query was MEASURED on, at the fractional u the lookup refined to: (w, h, outline, unit
x, unit y), read off the same variables the distance was computed from. Read-only; the field, its distance and its gradient
are untouched, and the module imports and evaluates clean afterwards.

WHAT IT GIVES: the field's OWN unit coordinates for the nine surface points, no reconstruction anywhere.

  vertex  840  fan 0 (x +1.12, y +0.85), (+0.93, +0.87), (+1.19, +0.79)      fan 1 (-0.01, +0.85), (+0.70, +0.96), (-0.01, +0.99)
  vertex 1027  fan 0 (+0.96, -0.86), (+0.61, -0.98), (+1.12, -0.84)          fan 1 (-0.01, -0.84), (-0.01, -0.99), (-0.03, -0.84)
  vertex 3309  fan 0 (-0.42, -0.51), (-0.12, -0.53)                          fan 1 (+0.35, -0.56), (+0.54, -0.53), (+0.30, -0.58)

WHAT IS STILL MISSING, AND IT IS THE LAST PIECE: the outline that goes with those numbers came back None from the accessor -
the distance on this path is not computed through the SH branch the accessor reads - so the polygon comparison that decides
on-the-outline versus off-the-outline cannot be made. The unit coordinates alone are suggestive and not decisive: several
points sit at |x| above 1.0, past the outline's own thickness extent, which a surface point should not do, and the field
distance at those same points is -0.03 to -4.5 mm rather than 0.

VERDICT: UNDETERMINED. Per the rule set for this window, that means the four vertices are declared and the exam shelves. The
expected-red stays as it is and I have not made it permanent: that is your decision, not mine.

## SHELF STATE: the eagle exam is parked here (Saturday 5 December, 08:35)

THE EXAM IS ON THE SHELF until the taper question comes back from Mohamed. Nothing further runs on the eagle. This entry is
the resume point, so a later window starts here and does not re-measure any of it.

SETTLED
  - The body has FOUR BOWTIE VERTICES and no other part has any: 840, 1027, 3309, 3374, at both STAGE 3 (31 parts) and
    STAGE 5 (47 parts). A bowtie is a vertex with two face fans; the body passes boundary 0, non-manifold-edge 0, chi +0.
  - The body surface PASSES THROUGH ITSELF at those four points, so the body is not a solid. The vertex-fan test is the only
    instrument in the tree that sees it. Same class as the interpenetration rule, with one body in place of two parts.
  - ONE SHEET, ONE BONE, at every vertex: both fans belong to the same bone's own field (forearmL/R at the wing pair,
    humerusL/R at the shoulder pair), the second-nearest bone is 8.9 to 33.5 mm away, and the vertex sits 3.5 to 6.3 mm
    INSIDE its own section. Not two authored sheets meeting at a point.
  - THE FOLD IS AT THE CHORD ENDS, measured in the sweep's own frame: one fan on the skin (B/w +0.57 to +0.80), the other on
    the chord axis (B/w -0.19 to -0.01, |N/h| 1.00). The chord ends are where the authored outline closes to a single point
    (yt = 0 at xc = 0 and at xc = 1).
  - NOT A BEND: curvature radius 4,417 mm at the wing pair against a half-chord of 88 mm, h/R 0.02. NOT STATION DENSITY: the
    wing pair is FOUR STATIONS apart (7 and 11 of 55), 16 mm of path. NOT THE POLYGON: the authored outline is a simple closed
    curve, separated by 2*yt/tk > 0 everywhere except at its two endpoints.

NOT SETTLED
  - CONSTRUCTION VERSUS SHAPE. Whether the four surface points are OFF the outline they claim (a fault in how the sweep
    closes the point, touching no shape) or ON it with the outlines crossing in their own plane (a shape consequence for
    Mohamed). The last two windows narrowed it and did not answer it.

THE ONE MISSING PIECE
  - The OUTLINE a point was measured against. f.local(Q) exposes (w, h, outline, unit x, unit y) at the fractional u, and the
    outline comes back None because the distance on this path does not go through the branch the accessor reads. Expose it on
    the branch the distance actually takes, and the same nine points answer the question in one run.

THE NINE POINTS AND THEIR FIELD NUMBERS, so nobody re-measures them (unit section coords, field's own division):

  vertex  840  fan 0 (+1.12, +0.85), (+0.93, +0.87), (+1.19, +0.79)   fan 1 (-0.01, +0.85), (+0.70, +0.96), (-0.01, +0.99)
  vertex 1027  fan 0 (+0.96, -0.86), (+0.61, -0.98), (+1.12, -0.84)   fan 1 (-0.01, -0.84), (-0.01, -0.99), (-0.03, -0.84)
  vertex 3309  fan 0 (-0.42, -0.51), (-0.12, -0.53)                   fan 1 (+0.35, -0.56), (+0.54, -0.53), (+0.30, -0.58)

THE STRONGEST LEAD, AND IT IS A LEAD AND NOT A CONCLUSION: several of those points sit at |x| ABOVE 1.0, past the outline's
own thickness extent, where a surface point should not be, and the field distance at those same points reads -0.03 to
-4.5 mm rather than 0. That is what a surface folded through itself looks like from the field's side, and it is not proof:
the outline that would confirm it is the missing piece above.

THE REGISTER: core/test_fanbowtie1.py is EXPECTED-RED as ACCEPTED, NOT OWED, with the four addresses and the prohibition -
the body may not be used as an operand for any boolean, shell or assembly until the four are resolved. Its expiry date is a
requirement of scripts/pins.py, which refuses a dateless exemption and refuses an expired one; it is not a promise to fix.

## THE ACCEPTED FAULT, RECORDED HERE BECAUSE THE GATE NO LONGER ENFORCES IT (Saturday 5 December, 08:58)

core/test_fanbowtie1_body.py is a BASELINE TEST now, not a gate pin. It builds the eagle body at h 13 mm, takes about 22 s
alone and does not finish inside a 100 s gate unit under load, so it runs only under `python3 scripts/pins.py --all` and is
named on a commented line in scripts/pins.txt with that reason. Its expected_red.txt entry is DELETED: pins.py appends every
registered test to every gate unit after the plan is cut, so the registration was pulling it back into the gate six times
unpriced, and an entry guarding a test that no longer runs in the gate is the invisible-with-a-reason state the coverage
check exists to catch. The detector pin, four known-answer cases in milliseconds, stays in the gate.

THE FAULT, ACCEPTED AND NOT OWED:

  THE EAGLE BODY IS NOT A SOLID. It is a surface that passes through itself at four chord-end vertices:

    840  (-0.0297, -0.2490, 0.3639)
   1027  (-0.0295,  0.2473,  0.3638)
   3309  ( 0.1206, -0.0663,  0.3396)
   3374  ( 0.1210,  0.0640,  0.3398)

  THE CAUSE IS NOT DETERMINED. The body passes boundary 0, non-manifold-edge 0 and an even chi, and it is still not a solid;
  the vertex-fan test is the only instrument in the tree that sees it.

  CONSEQUENCE, AND IT IS THE OPERATIVE LINE: THE BODY MAY NOT BE USED AS AN OPERAND for any boolean, shell or assembly until
  the four are resolved. A declared fault that reads as harmless is worse than an owed one, because the next person treats a
  non-solid as a solid.

  REVIEW DATE: 2026-12-19. This is a date to re-read the fault, not a promise to fix it - the eagle exam is parked until the
  taper question comes back from Mohamed, and the four vertices stay declared until someone resolves them.

  WHERE THE EVIDENCE IS: the shelf-state entry above carries what is settled, what is not, the one missing piece (the outline
  on the branch the distance actually takes), the nine surface points with their field unit coordinates, and the |x| above
  1.0 with a negative field distance as the strongest lead - labelled a lead and not a conclusion.
