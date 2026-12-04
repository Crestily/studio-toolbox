# Authoring a body: what to use, and the one operator that was wrong

Worked recipes for common forms live with the boolean agent; this page holds the rules that decide whether a fused
body reads as one skin or as a stack of parts. Every number here was measured in this repo, not estimated.

## Joining two parts: use a rounded union (fillet), not a smooth min

The toolbox joined parts with `smooth_min(a, b, k)` (core41.fuse). That operator is why every fused body inflates at
the joint. It replaces min(a,b) with a blend that is **below** min(a,b) wherever the two fields are within k of each
other, by up to k/4, and that lift is applied to the whole overlap, not only to the corner. So both surfaces are
pushed out across the joint and the part gets fatter where it meets its neighbour.

A rounded union does the opposite. `skin1.fillet_union(a, b, r)` returns min(a,b) everywhere except inside the corner,
where it returns the distance to an arc of radius r that is **tangent to both surfaces**. Both surfaces stay exactly
where they were, the corner is filled, and the join is G1 (no crease line). It adds material only inside the crease.

Measured on one junction, one limb leaving one trunk, same skeleton, same camera, same mesher (scenes/skin_junction.py):

| join | sharpest concave edge at the joint | added volume vs the plain union | crease visible in clay |
| --- | --- | --- | --- |
| plain min (exact union) | 53.6 deg | 0 (reference) | yes, a hard line |
| smooth min, same radius | 7.5 deg | **+2.4%** | no, but the trunk swells under the join |
| fillet union | 8.3 deg | **+0.6%** | no |

Same crease removal, four times less material. The fillet is the default for anything organic.

Rules that come with it:

- **Gate the fillet to a real joint.** The operator is degenerate when the two surfaces are parallel and coincident
  (a straight chain of two bones): there every point is "corner" and the fillet inflates the whole overlap. skin1
  detects the two joint kinds from the skeleton: a *branch* (the child leaves the middle of the parent - crease all
  round, fillet all round) and a *chain* (the child continues from the end of the parent - the crease only exists on
  the crook side, so the fillet is gated to the crook and switched off when the joint is nearly straight).
- **Radius from local thickness, not from taste.** `fillet = 0.75 x the smaller of the two radii at the joint` is the
  default and it is a good one. A fillet much larger than the limb reads as a web.
- **Sections must be continuous across a joint.** If the parent ends at w=0.05 and the child starts at w=0.04, the
  round caps no longer coincide and the step shows as a ring. The section is the part's shape; make it continuous.
- **A crease is not always a fault.** The crook of a bent joint is a real fold. Use `Network(groove=...)` to mark it
  with a rounded groove rather than trying to smooth it away.

## What the joint costs when it bends (same mesh, same weights)

Two-bone limb, 0.05 m radius, 90 degree bend, `scenes/skin_elbow.py`:

| method | joint-plane area | joint slab volume | sharpest concave edge |
| --- | --- | --- | --- |
| linear blend skinning | -46.7% | -14.4% | 39.1 deg |
| dual quaternions | -24.6% | -3.4% | 30.7 deg |
| implicit skinning (skin1) | +11.6% | -0.3% | 16.9 deg |

Read the first column before choosing a skinning method for anything that bends: LBS loses half the joint.

# AUTHORING: read this before you build anything

General. No object names. If your subject came out as a sausage, a block or a row of identical tubes, the primitives were not the problem. Almost always the author used one thing: a straight path, `w`, `h`, `n=2` and flat caps. This page says what else exists.

## 1. The mental model

A part is a **path** plus a **section that changes along it**.

- Path: control points, smoothed by `spline`. Bends in the path are knees, hocks, curls, necks. A straight 2-point path is a rod.
- Section at every `u` in 0..1: `section(u) -> (w, h, n, dx, dy)`. `w` is the half size along B, `h` the half size along N, `n` the superellipse exponent (2 = ellipse, 3.5 = squarish), `dx, dy` shift the section sideways inside the frame (off-axis).
- Every one of those is a **curve of u**. Use `curve1d([(u, value), ...])` for each. Detail below the scale of the profile (a knee, a hoof flare, a jaw sag) is a **knot in a curve**, not a new part.

**If you used a straight path, constant w and h, n=2 and flat caps, you will get a sausage.** Put knots in w, h, n, dx, dy, put bends in the path, and use `cap='round'` where an end must not be a disc.

Axis convention (verified with `section_axes`): B = the part of `up` perpendicular to the tangent T; N = T x B. phi (the angle `.coords` returns) is 0 on the +B side, +pi/2 on the +N side. Tangent +x with up=(0,0,1): B = +z (top), N = -y. N flips when the tangent reverses. Never guess a side from the sign of phi; call `section_axes(ctrl, up)`. A near-vertical member needs a different `up` than a horizontal one: pass `up='auto'` (it fails for a member that bends from horizontal to vertical: pass `up` yourself).

Parts are `sweep_field`s. `fuse(fields, k, h)` unions them with a smooth-min blend (radius about k). Measured (bool1, `core/test_fuse_join.py`, crossing cylinders r=0.05): smooth min lifts both surfaces by up to k/4 across the whole overlap, so the fused body inflates (+0.25% enclosed volume at k=0.01, +1.17% at k=0.02, max outward exactly k/4, and the lift is BROAD: 4.7% of the surface sits above a fifth of the peak at k=0.01). The alternative `fuse(..., op='round')` is the tangent-arc fillet (iq's opUnionRound): flanks exact outside the crease band, material only in the crease. Compare at MATCHED crease removal, not equal k: at equal k round removes more crease, so it costs more for work done. At the same residual crease angle round wins on every axis (at ~16 deg residual: +0.28% vs +0.54% volume, smaller peak, tighter bump: 4.6% vs 6.2% lifted area; at ~8 deg: +1.19% vs +2.14%). On a limb, broad flank lift is the visible defect; a small tight bump at a joint is not. Default is smooth min until main rules on the matched-crease numbers. `fuse` only unions: concave things use `carve`.

## 2. Recipes (numbers are starting points; all run in `scenes/authoring_recipes.py`)

All sizes in metres, for a member about 0.5 to 1 m long. Scale with the subject.

**End flare with a flat sole (hoof-like).** Last member of a limb: narrowing just before the end (pastern), then a flare over the last 8% of u, squarer at the end, flat end cap.
- `w, h` knots: `(0.88, base)`, `(0.95, 1.25*base)`, `(1.0, 1.35*base)` after a dip of 0.9*base at u 0.6-0.88.
- `n` knots: `(0, 2.0), (0.9, 2.0), (1.0, 3.5)`.
- `cap='flat'` for the bottom (that is the sole); the top joins the limb.
- If the sole is not square enough, use `shape=` (section 3).

**Knee / hock (a joint).**
- A knob: in `w` and `h` a bump of +30% to +40% over about 0.1 of u around the joint (e.g. knots `(0.4, 1.0), (0.5, 1.4), (0.6, 1.0)` times the base), then a waist (-20%) just below it.
- The angle: one extra control point behind or ahead of the joint so the path bends (a hock is a 10-20 degree kink, not a straight run).
- Off-axis: `dx` or `dy` of about 0.2 * h across the joint so the profile is not centred.
- `swell(u)` only raises both ends of a sweep; it does not make a mid-member knob. Use `curve1d` knots for a knob.

**Jaw and cheek.**
- Head sweep: `h` swells (+15%) around u 0.5-0.6 and `dy` goes negative (about -0.25 * h) there so the lower side sags. That is the mandible.
- Cheek: a `blob(center, (along, across))` fused with `k` about 0.03 to 0.05. `blob` is a general superellipsoid, not a face tool.
- Muzzle end: taper `w, h` to 40% over the last 30% of u and use `cap='round', cap_depth=1.4`. A flat cut at the end is what you get by default.

**Thick curled blade (ear-like).**
- `h` = 4 to 8 mm (real thickness), constant; `n` = 2.5 for a lens edge.
- `w`: a leaf curve, `0.045 * sin(pi*u)^0.6 + 0.004` (never zero at the ends).
- Path: 3 or 4 control points that bend (that is the curl along the length).
- Twist about its own axis: `roll=lambda u: 0.9*u` (radians). **`sweep_field` has no twist without `roll`.**
- `cap='round'` at both ends.
- For a cup, carve (section 4).

**Rounded end instead of a flat cut (tail tip, muzzle, finger).** Taper `w` and `h` towards the end (to 30-40%), then `cap='round'` with `cap_depth` 1.0 to 1.5. Do not shrink the radius to nearly zero by hand to hide a disc.

## 3. When n is not enough: `shape=`

`sweep_field(..., shape=section_polygon(r_of_theta, m))` replaces the superellipse by any closed outline (flat sole, teardrop, egg, lens, cupped blade). `section_polygon` builds it from a polar radius function (theta from +B towards +N); give extremes of about 1, and `w, h` scale it per u.

Cost: **11.5x a superellipse per evaluation at 96 points; about 4 to 6x at 32 to 48 points.** So use it on one or two fields per subject, not thirteen. A 32 point outline is enough for most shapes. Distance away from the surface is first-order and anisotropic (up to 20% low when w and h differ a lot); the surface itself is exact, so meshing is right and smooth-min radii near very anisotropic sections are slightly off.

## 4. Concave things: `carve`

`fuse` only unions. For an eye socket, nostril, cheek hollow, ear cup, or a hock hollow, make a small solid (a round-capped `sweep_field` or a `blob`) and subtract it in the field:
`fuse(fields, k, h, carve=[(socket_field, 0.006)])`. The rim keeps a fillet, which is why it is done in the field and not as a boolean cut after extraction.

Caveats, stated plainly:
- `carve` does not change owner. A vertex on a carved surface keeps the part it was cut from, and `own1.channels` reports a large `geo_gap` there.
- The rim is mesh-limited. `k` is not literally the radius: a 3 mm cell cannot show a sub-millimetre rim. Measured: rim curvature 2900 rad/m at k=0.5 mm against 1190 rad/m at k=10 mm on a 3 mm mesh.
- The carve field must reach through the surface you want to cut. A tool that stays inside the solid does nothing.

## 5. After meshing

Surface nets output is not guaranteed manifold. Weld at about **0.15 of a cell**, then `bool1.check`; do not assume it is clean. (1e-7 finds nothing. `bool1` raises `InputError` naming the fault and never repairs silently.) The one systematic defect seen here was the surface-nets checkerboard pinch: a grid face whose corners alternate in/out makes the extractor stack 4 triangles on one edge (bool1.check: 1 non-manifold + 2 flipped), most likely at a flat cap lying near a grid plane, and it comes and goes with the voxel size h. The pinch and the sign-tie sliver are ONE class, worth recognising as such: naive surface nets fails at grid coincidences. Exact field zeros landing on grid nodes (e.g. a Pythagorean coincidence like (0.03, 0.04, 0.05) putting zeros on a grid-aligned wall) give sign ties: degenerate zero-area slivers with garbage normals, stable across h; the 0.15-cell weld removes them. Checkerboard faces give the 4-quad pinch; the decider repairs it. When a mesh misbehaves, check for a grid coincidence first. `fuse` repairs the pinch by default (`pinch=True`, see `core41.fix_pinch`: re-pairs the 4 triangles across the other diagonal, chosen by the field value, kept only if the mesh is still closed, oriented and same-volume; the same decider runs inside `core12.mesh_extract` itself, and `pinch=False` skips only the fuse pass). `core41.fuse` and `core12.mesh_extract` both carry the ambiguity decider, so new meshes do not pinch. Meshes built before the decider, or from any other extractor, can carry it: weld and validate those when you meet them, or re-mesh. For per-part colour use `own1.channels(fields, V, k)` on the **final** vertices. For a marking that crosses parts use `own1.Marking` with one piece per part.

## 6. Failure signatures: what you see, and what is missing

| What you see | What is missing |
|---|---|
| A uniform tube, same width end to end | No knots in `w`, `h`; no swell; no `dx`, `dy` |
| A limb that is straight and stiff | The path has only 2 control points; add bends at joints |
| No knee, hock or fetlock | No knob in `w`, `h`, no off-axis `dx`, `dy`, no path kink |
| A boxy head, flat-cut muzzle | Flat caps and no `dy`; use `cap='round'` and a taper |
| A flat disc at a tail or limb end | Default `cap='flat'`; use `cap='round'`, or a taper plus `cap_depth` |
| A flat blade, no thickness or curl | `h` is the same as `w`, or no bend, or no `roll` |
| A hard ring where two members join | `k` too small, or no fillet at the transition; raise `k` for that field only |
| A seam at a shoulder or neck | The blend, not the section: raise `k` there, check the two parts' radii match at the joint |
| A hoof or sole that is round | Superellipse cannot be flat-soled with a round front: use `shape=` |
| A hollow that is missing (eye, nostril) | `fuse` only unions: use `carve` |
| A marking that stops at a joint | The marking is only on one part: give it a piece on every part it crosses, with its own `k` |
| A surface that reads as dots or a hollow wireframe (thin wall, punched openings, twigs) | Sampling, before the renderer: resample the mesh with `sample1.sample_mesh_blue(V, F, density)` (blue noise, area-uniform). Derive density from the splat disc radius at view depth, about 2 px point spacing, and add about 15% on steep slopes (achieved density is 0.92-0.94 of target). Only after that is it a renderer problem |
| 100+ thin triangles in an output mesh | Zero-length edges from surface nets: weld first (see section 5) |

## Sampler density: the formula (do not guess it)

When routing a group through `sample1.sample_mesh_blue` (default-on in mesh_scene.py, or
`BLUE_DENSITY` per group), derive the density from the splat disc radius at view depth:

    density = (px_per_metre / 2)^2     points per square metre, then x1.15 for steep slopes

Worked example: a 760 px frame of a 91 m subject is 8.35 px/m, so density = (8.35/2)^2 ~ 17,
or ~20 pts/m2 with the slope allowance. Three agents guessed this by hand in one session and one
was 35x too high, which burned two 100 s runs - measure the frame, use the formula.

Feed sample1 output (points + normals) straight into the part arrays, never as micro-triangles:
the renderer eats points+normals natively, and micro-triangles cost 3.5x the memory (4.1 GB vs
1.2 GB at 23M points) and 3x the splat writes - the density ceiling is a micro-triangle limit,
not a renderer limit.

The hard limit is memory, not time: the sampler's oversample kd-tree costs about 1 GB per million
points. Above BLUE_MAX (default 1M points per group) mesh_scene.py keeps raw sampling and prints a
loud skip; set BLUE_DENSITY explicitly only when the group fits the budget at the density the
formula gives. A few hundred thousand triangles in one call is fine (416k verts sampled in 1.9 s).

## Displaced surfaces: two rules (a regular dotted pattern is never noise)

A regular ladder or grid of dots on a displaced, bisected or subdivided surface is a lattice artifact. It cost four agents
time across a trunk, a mountain and a tree before it was named. Two rules prevent it. Both are measured on the trunk relief
mesh (`scenes/relief_trunk.py`, `core/relief1.py`).

1. **Weld before normals.** Any mesh that has been bisected or subdivided must be welded (`relief1.weld`) before normals are
   computed. Split triangles that each add their own midpoint leave duplicate positions. Duplicates get different normals
   (p90 7 deg, max 90 deg on the trunk), so displacing along each one pulls the copies apart and a crack opens at every
   midpoint, spaced at the edge length. Count duplicate positions first: on the relief mesh 49 percent of 1.34M verts were
   duplicates (678k unique). After welding: same triangles, half the verts, no cracks.
2. **A sharp fold needs a width of at least 3 times the point spacing, per octave.** A crease finer than the lattice aliases
   into evenly spaced dots along every crest. Same 3-points-per-wavelength rule as the octave band limit. In `relief1.field` the
   ridged fold is a soft abs with eps = min_period * spacing / octave wavelength. Test: set ridge to 0; if the dots vanish, the
   fold was the cause.

Check both whenever a surface shows a regular pattern. Do not raise amplitude to cover a weak relief: a softer true relief beats a
strong false one. Real fine relief needs density (adaptive), not amplitude. At 0.018 m spacing the finest feature is 0.054 m.
Note: the section "Sampler density: the formula" above appears twice in this file (merge duplicate, content differs slightly).
## Layered thin sheets: warn with the sector rule, decide with the exact crossing test (nest1)

For anything made of layered thin sheets (petals, scales, feathers, tiles, cladding), clearance work splits in two, and the split is the point:

- **The sector rule is the authoring-time warning.** `nest1.sector_clearance(azimuths, radii, half_widths, ...)`: two blades dphi apart at radius r have centrelines 2 r sin(dphi/2) apart; they cross laterally when w_i + w_j exceeds that (plus the needed face gap). It costs nothing, so run it while choosing the law, not after building.
- **The exact edge-triangle crossing test is the arbiter.** `nest1.nest(..., solve=False)` measures the built arrangement exactly. Any flared or curled layout needs this, not the warning.
- **The radial gate is the non-obvious half.** A pair stacked at least the needed gap apart in radius passes over itself and is exempt. Without the gate every azimuth-adjacent pair of a stacked arrangement fails and the rule is useless; with it the rule flags exactly the range that crosses. General lesson: an ordering assumption that is true for flat layers (azimuth neighbours conflict) is false for stacked ones, and the gate is what restores it.
- **The sector rule assumes straight blades on their centrelines.** A curled petal leaves its centreline radius, and the gate then exempts pairs that in fact cross. That blindness is the price of a fast warning; do not try to make the sector rule exact, its conservatism is the feature.
- **Two formulas circulate for the lateral limit, and they differ by a factor of about 2.4 at 137.5 degrees:** `w_i + w_j < 2 r sin(dphi/2)` (centrelines as chords from a shared hinge; nest1's form) versus `w < r / tan(dphi/2)`. On the 34-petal flower the exact test's crossings start where the chord form predicts (pairs 25-26 onward), which backs the chord form, on one case. If you derive this again, check which form you got.
- **Stacking on a shared hinge has its own arithmetic:** layers dtheta apart in tilt are dtheta x d apart at distance d, so they clear only where dtheta x d >= the needed gap (`nest1.stack_capacity`, an authoring-time check), and where that cannot hold, per-layer radial attachment offsets close it (`nest1.stack_offsets`). No solver can clear a stack that fails stack_capacity; the fix is the placement law.

## Clay renders: neutral ambient, white lights, saturation zero (terrain1, found on the mountain)

A clay render shows shape only. Setting every albedo to one grey is not enough: `shade1.render(sky=..., ground=...)` colours the ambient term, and a warm sun plus a blue fill colour the direct light. On the mountain this put blue shadows and warm highlights on a "clay" picture, which looked like depth and was a sky in the shading.

Rule: under clay, pass neutral grey `sky` and `ground`, use white lights, no fill tint. Check it, do not eyeball it: the saturation (max channel minus min channel, 0..255) of every subject pixel must be 0. Mountain: median 14, p99 33 before the fix; 0 and 0 after. Three lines of numpy:
`a=np.asarray(Image.open(f)).astype(float); m=a[...,0]!=a[5,5,0]; print((a.max(2)-a.min(2))[m].max())`

## Dark dots on steep crest faces: test coverage first (terrain1)
Same field, same camera, only the sample density changed (extra sub-cell points on every cell steeper than 15 deg instead of 54 deg, 1.58M points): isolated dark pixels fell from 777 to 73 (components 246 to 26). If dots shrink with density, it is coverage (renderer), not geometry. The field had 0 of 233,500 cells with a normal swing over 30 deg.

## Measurement rules (skin engine)

Four rules learned on the horse, each of them paid for with a wrong report first.

1. **Measure the object the renderer receives, not a rebuild.** Before debugging a render that disagrees with
   a measurement, hash and bound the V,F the renderer actually got, and check those bounds against what the
   thing is supposed to be. A 0.4 m limb whose vertex cloud spans 1.1 m is a self-contradiction, and it cost a
   whole pass to find because the two numbers came from two different builds.

2. **A limb's proximal end terminates inside the parent mass.** A capsule whose axis crosses the parent surface
   produces a fold where the two isosurfaces intersect, and no blend parameter removes it. The check is a fold
   angle near 180 deg in the region where the two meet, and it can be run as a number before rendering.
   Burying the hind femur root in the trunk took the hip fold from 178.4 deg to none.

3. **On a symmetric model, measure both sides and quote the difference as the noise floor.** The horse is exact
   in x and mirrored in y, and the same hip region measured 54.4 deg on one side and 71.6 on the other. A 17 deg
   noise floor is wider than the effects being chased, so a single worst-edge number there is a range, not a value.

4. **Report a crease as mean and p90 along the line, plus the line's length, not the sharpest single edge.** A
   maximum over thousands of edges picks up surface-net face alignment. It is the least stable statistic available.

### Contact length is a property of placement, not of the operator

Two data points, both on the hind femur leaving the trunk:

- burying the root (fold gone) left the flank crease at 48.1 deg from 48.9 - the fold and the crease were
  different defects, and placement fixed only the fold;
- thickening the femur root (0.118 -> 0.132 with a stronger proximal swell) made the crease **worse**, 54.4 deg
  right and 71.6 left, because a fatter tube leaves the trunk at a shallower effective angle and the contact line
  gets longer. Enlarging the radius is not the fix for a long contact line; shortening the contact is.

A fillet radius cannot round a contact line longer than itself: at a shallow junction the fillet leaves a hard
line where it would leave a bump at a right angle. That is the case smooth min blurs over a wide band instead.
No matched-crease measurement exists for a shallow junction yet, so the default operator is unchanged.
