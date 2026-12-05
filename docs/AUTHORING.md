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

Parts are `sweep_field`s. `fuse(fields, k, h)` unions them with a rounded fillet (smooth min, radius about k). `fuse` only unions: concave things use `carve`.

Shallow joins (measured, same test, parts C and D): both operators leave a uniform-height ridge along the OUTER crease for the full length of the contact (round's is ~0.30k high, smin's ~k/4 at equal k; at matched crease round's is lower). The ridge is as long as the contact line L_c: 2r/sin(a/2) for two r cylinders crossing at angle a, so a shallow limb join carries a long ridge. And no fillet rounds a long contact: the residual crease falls roughly with k/L_c but also with the angle - keeping it under ~15 deg needs k >= L_c/7 down to 45 deg crossings, and at 30-20 deg even k = L_c/7 leaves 20-30 deg. Set k from the contact length, not from the part radius: estimate L_c = 2r/sin(a/2) (longer when the child axis runs deep inside the parent), and if the needed k would distort the part, expect a visible crease and say so.

**Parent shape decides the crease (part E headline).** Same child, same contact length, same k: a tube-shaped parent leaves a far worse crease than a blob-shaped one, and the gap opens at shallow angles. Child rc=0.1 at 45 deg, k = 0.5 to 0.95 rc: cylinder parent leaves 15 to 33 deg residual (smin), sphere parent 2 to 6 deg; plain crease 77 to 90 for the cylinder, 40 to 61 for the sphere. At 90 deg the gap is small (about 4 deg sphere vs 3 to 14 deg cylinder). So a limb entering a tube-shaped mass will crease and the same limb entering a blob-shaped mass will not. A mass over a limb root must be locally blob-shaped where the limb enters; a bulge on a cylinder is still a cylinder where it counts. (Measured on 8 configs, one mesh size h=0.003, no repeats: treat the factor as indicative, the direction as firm.)

**Warning: a bigger k is not a monotone improvement.** Round on a large cylinder parent at 45 deg gave 34.7 deg at k=0.02, 51.5 at k=0.05, 12.7 at k=0.095. Unexplained, not chased. Measure the crease at the k you use rather than assuming more k means less crease.

**Limits of the contact-length formula (part E, curved parent).** L_c = 2r/sin(a/2) is for two cylinders of EQUAL radius crossing at angle a. When a child of radius rc enters a larger parent (cylinder or sphere, Rp 1.3 to 2.5 rc) the measured contact loop is about 2rc/sin(a): 0.21 at 90 deg and 0.30 at 45 deg for rc=0.1, nearly independent of Rp (0.213/0.213/0.211/0.210 across Rp 0.13 and 0.25, cylinder and sphere). So parent curvature did NOT lengthen the contact in these rigs; the formula is valid only for equal radii, and for a child in a bigger parent use 2rc/sin(a). Measure L_c on the plain-min mesh when it matters. What the parent's shape DOES change is the residual crease: a cylinder parent at 45 deg leaves 15 to 33 deg at k = 0.5 to 0.95 rc where a sphere parent leaves 2 to 6, and the plain crease itself differs (sphere 40 to 60 deg, cylinder 77 to 90). Round is not monotonic in k on a large cylinder parent at 45 deg (51.5 deg at k=0.05 vs 34.7 at 0.02): do not assume a bigger k always helps; measure.

**A class of bug: code properties that make a picture look almost right.** Three instances found in two days, none caused by the subject: (1) a silent default that changed what the output was (antialiasing flag 1 vs a code default of 2 or 3, per main; also why `join1.join` has no default for `op`); (2) a shadowed definition (eight names defined twice, the last one won, per main's buildings report); (3) a grid coincidence (a surface on a mesher grid node: pinch, sign-tie slivers, aspect up to 1358 with no join at all). The general rule: any value that coincides exactly with the sampling grid is a bug, whatever the value is. Where a check is cheap, make it say so out loud: `join(..., declared=tangent_planes(center, r))` warns when a declared radius or plane is within 0.02 cell of a grid node, and lists it in `info['grid_coincidences']`. It only knows what you declare (planar cuts, symmetry planes, wall radii); it cannot see a coincidence you did not name.

**One entry point: `core/join1.py`.** `join(fields, k, op, h)` wraps `core41.fuse`, welds at 0.15 cell, validates and returns `(V, F, info)`. `op` has no default on purpose: pass `'round'` for a blend with no mass over the join, `'smin'` for scenes built before this. Bad input raises `JoinError` naming the fault. `junction_report(V, F, fields, k)` gives crease angle at the junction, material cost (volume vs the plain union), max outward, lift area, worst triangle aspect and count over 10. `run_fixed(op)` runs six fixed junctions at fixed k so numbers compare across runs; `python3 core/test_join1.py` is the suite (validation, Monte Carlo ground truth, validity, baseline comparison in `core/join1_baseline.json`). `core/test_fuse_join.py` is the research record behind it, not the standing suite. Limits: crease angle is mesh-scale (about 1.5 deg noise, and it moves with h: the fixed set is at h=0.003 so do not compare it to the h=0.002 research tables); `return_owner` is not wrapped, use `core41.fuse` directly for owner channels.

**Join policy (main's ruling, same day).** Neither operator solves a shallow limb junction: both leave a flat ridge the full length of the contact, and on a limb that ridge reads as a raised seam. A bigger k does not fix a limb. For limbs the answer is a mass over the root (a haunch, a shoulder), not an operator. Where a junction has to be blended and no mass covers it, use `fuse(..., op='round')`: at matched crease its ridge is lower and shorter than smooth min's on every axis measured. Smooth min stays available and stays the right choice for anything already built on it; the `fuse` signature default remains `op='smin'` so existing scenes do not change silently, so pass `op='round'` explicitly for new blended junctions.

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

Surface nets output is not guaranteed manifold. Weld at about **0.15 of a cell**, then `bool1.check`; do not assume it is clean. (1e-7 finds nothing. `bool1` raises `InputError` naming the fault and never repairs silently.) The one systematic defect seen here was the surface-nets checkerboard pinch: a grid face whose corners alternate in/out makes the extractor stack 4 triangles on one edge (bool1.check: 1 non-manifold + 2 flipped), most likely at a flat cap lying near a grid plane, and it comes and goes with the voxel size h. `fuse` repairs it by default (`pinch=True`, see `core41.fix_pinch`: re-pairs the 4 triangles across the other diagonal, chosen by the field value, kept only if the mesh is still closed, oriented and same-volume; the same decider runs inside `core12.mesh_extract` itself, and `pinch=False` skips only the fuse pass). `core41.fuse` and `core12.mesh_extract` both carry the ambiguity decider, so new meshes do not pinch. Meshes built before the decider, or from any other extractor, can carry it: weld and validate those when you meet them, or re-mesh. For per-part colour use `own1.channels(fields, V, k)` on the **final** vertices. For a marking that crosses parts use `own1.Marking` with one piece per part.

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
## A visible regular pattern is never noise (advanced buildings)

A surface treatment that shows up as a pattern is not reading as material, it is reading as sampling. That is the flower's radial stripes and the tree's confetti and the mountain's dots arriving in a fourth place, on a punched building wall, and the rule that covers all four is the same: **a visible regular pattern is never noise, it is the sampler telling you about itself.** If you can see the sampler's own structure, the treatment is not doing the job the material needs; change the material, not the density.

## A render identical to the last one is a claim the edit did not take

Before judging whether an idea was right, check that the edit reached the build. The cheapest check is at build time: print every definition's source hash and shout when a name is defined twice in one file, because Python keeps the last definition and the first body is dead code. `scenes/bldg1.py` carries `_guard()`, which does exactly that and printed eight shadowed names the first time it ran. Two passes were spent reading a dead edit as a wrong idea.

## Dark specks: turn the shadow off first, then read what is at the pixel (shade1)
One flag separates the mechanisms. Render once with every light's `shadow` False. Specks gone: the speck pixel shows something that is
in shadow, i.e. the FAR side of the model through a hole (or a back-facing disc), not a lighting error. Specks stay: coverage or geometry.
Do not raise density first: the speck count is not monotone in density (trunk, 6 mm sampling: 302 specks; 4.2 mm: 127; 3 mm: 410, because
the splat radius is `ceil(0.9 * spacing / pixel)` and steps at integer pixels).
Cause, measured on the trunk (relief on or off, 720x760, camera 3.2 m): 223 of 223 depth pinholes had a back-facing winner; a pixel
more than 3 spacings behind 6 of its 8 neighbours. On the mountain a second one: the disc of a grazing back-facing vertex just past a
crest is nearer than the crest's own points and wins whole 9x5 px blobs.
Fix is in `shade1.splat_cam`, a renderer rule, not a scene setting; no scene opts in. Three passes after the splat:
1. `see_through`: a hit pixel more than 2.5 spacings behind at least 13 of its 24 neighbours takes the nearest neighbour's depth and
   vertex, BUT only if its candidate group (connected pixels behind at least 7 of 24 neighbours) is no wider than the widest gap the
   sampler leaves (1.3 spacings in pixels, at least 2), or the winner faces away from the camera and the group is under 3x that.
   Without the width rule the pass welds every opening under about 3 px: a lattice of 3 px bars with 3 px openings lost 100% of its
   openings (thin test, synthetic bars over a wall); with it, openings of 3 px and wider keep 99-100%, 2 px and narrower are
   not guaranteed. An opening narrower than the sampling spacing cannot be told from a hole.
2. `back_grazing`: a back-facing winner with cos in (-0.35, 0] adopts the nearest front-facing neighbour within its own disc radius + 1
   whose depth is within 8 spacings. The hit mask never changes, so no silhouette moves.
3. The hole fill takes depth and vertex from the same neighbour.
Counts (specks = pixels more than 25/255 darker than their 7x7 median, subject interior): trunk relief on 302 -> 6, relief off 371 -> 39,
mountain 674 -> 279 (the rest are 1-3 px shadow-terminator pixels, median component 1 px). Cost: +0.1 s on a 3 s frame
(about 3-8 percent), see `scripts/` harness in LOG.md.
Rule for a new subject: if openings under 3 px matter (a grille seen from far away), render at a higher SS or closer, do not lower the
width rule, and check with `see_through=False` that the openings were there before the pass.

## Sections that are not symmetric: sweep_field shape (keys, callable) and roll

`core41.sweep_field(..., shape=...)` takes (a) one closed outline (m,2) from `section_polygon(r(theta))`, (b) a list of keys
`(u, outline)` or `(u, outline, w, h)`, or (c) a callable `shape(u) -> (len(u), m, 2)`. A keel is a bump in r(theta), a belly a flat
region, an edge a sharp minimum. skin1.Bone forwards `shape`, `cap_depth`, `roll`, `cap_len`. Superellipse is only the default.
- Keys interpolate the outline in polygon-vertex space (PCHIP per vertex). Two keels 90 degrees apart blend to a keel 35% of its height
  at the midpoint: a rotation cannot be blended, it must be a number. So do not rotate by blending keys. Use the callable and blend your
  own way, and carry rotation in `roll`.
- `roll(u)` (radians) rotates the WHOLE section frame about the path, including the w and h axes. For a round body that equals turning
  the outline. For w != h the ellipse axes turn too. If you want the outline to turn inside fixed axes, bake the rotation into the
  outline you return. That is your choice; the kernel does not make it for you.
- Key lists must have the same point count, strictly increasing u in [0,1], and keys either all carry w,h or none. Mismatches raise ValueError
  (no silent resampling). Keys that carry w,h replace the section's w,h inside sweep_field only; skin1 joints and fillets still read `section`.
- `cap_len` (metres) sets a round cap's depth directly. `cap_depth` stays a multiple of min(w, h): a flat fan (h = 0.01) gets a 1 cm cap
  from cap_depth = 1, a 5 cm cap from cap_len = 0.05.

### A check that only looks at the surface passes a wrong distance
The old plain shape= distance had correct normals at the surface (median 0 deg error) and wrong distance off it (up to 23 mm, gradient 0.2
at w/h = 5). Fillet radii, smooth-min blends and offsets work in metres off that distance. Measure the field away from the surface too
(`scenes/shape_keys_test.py` tests 5, 7, 8: distance and |grad| within 3 cm, normal direction at 2 mm). A measure can be right where you look
and wrong where you use it. The superellipse default had the same flaw at w/h = 5 (max 21 mm, |grad| 0.59 to 3.2).
Regression: `python3 scripts/regress_sweep.py check` (bit-exact on the horse network and eight sweep variants; `save` a baseline first).

### Metric v2: the superellipse distance is exact, and old renders are not comparable
`core41.SWEEP_METRIC_VERSION` (env `SWEEP_METRIC`, default 2) is printed in the header of every build that sweeps.
- v1 (before this pass) measured the superellipse with a first-order estimate: up to 2.3 mm median, 17 mm max error at w/h = 5,
  and |grad| between 0 and 4.2, so fillets, blends and offsets in metres were wrong off the surface.
- v2 measures every section the same way, superellipse included: the exact distance to the section outline scaled by (w, h).
  Measured against a brute-force reference (`scenes/metric_v2_test.py`): error 0.006-0.013 mm median, 0.17 mm max, |grad| 1.000
  at w/h 1.2, 2.5, 5 and n 2, 2.6, 3.2, 5. Flat caps: max 0.5 mm within 3 mm of the end plane, |grad| 1.000.
- RENDERS BEFORE V2 USED THE FLAWED DISTANCE AND RENDERS AFTER DO NOT. They are not comparable: a difference between them is
  the metric, not the form. `SWEEP_METRIC=1` restores the old distance for a like-for-like comparison.
- KNOWN LIMIT, unchanged by v2: the round cap is exact on the axis and at the seam, but where the dome meets the section rim
  the distance is a blend, not a distance: up to 13 mm wrong within 3 mm of the cap surface with |grad| up to 3.5 at w/h = 4.
  A cap that matters needs that corner fixed.

## Every curve of u is a pure function of u
`curve1d` smooths on a fixed grid of its own: 5-tap binomial (1 4 6 4 1)/16, taps 0.01 apart in u, odd reflection at the end knots
so the ends are exact. The value at u therefore depends only on the knots and that width, never on the other u values in the same
call. That is a contract, not an implementation detail.
- Before this pass the smoothing ran over whatever sample array the caller handed in, so the same curve gave 0.17348 at u = 0.5
  with 101 samples and 0.18268 with 9. Every section built with `curve1d` moved by about 0.5 mm when it was fixed.
- `scenes/curve_pure_test.py` evaluates each curve at u alone, inside an array of 9, inside 101 and inside a shuffled array and
  asserts the four are bit-identical. `OLD=1` runs the pre-fix code as an expected-fail control (it fails at all four u values).
- Every new curve of u (a profile, a radius, a taper, a roll) gets the same test. Put the probe u INSIDE the sorted array: appended
  at the end it passes on a broken curve, because the old code pinned the last element.
## Splat radius is a pixel quantity, never a metre quantity (shade1)
Pass `faces` with every mesh part and do not pass a `spacing` in metres: `render_parts` samples at the pixel footprint and sizes the
splat from it, so a feature's silhouette error stays near 2 px at 6.7, 31.8 and 100 px/m (slab test, scripts/slab_edge_test.py).
A metre spacing grew the error with zoom (3.8 -> 13.8 -> 20.7 px). If you must hand point clouds, use `shade1.spacing_for_pixels`. Before
calling a thin feature a mesh fault, render it at 3x the magnification: if the artefact grew, it is the renderer.

### Point budget (draft vs record)
(PIXEL_RULE=1 on scripts/mesh_scene.py CLAY renders resamples mesh groups with the same sampler, `shade1.resample_faces_for_screen`; posed or instanced scenes are refused.)
`render_parts` resamples mesh parts at 0.9 px, spending `point_budget` on VISIBLE triangles only (a coarse depth-tested sample drops hidden ones).
`report=True` prints part, screen share, demand, budget, points, pitch. When the budget binds, every part coarsens by the SAME factor
(`allocation='uniform'`); a limit of 1.5x (`MAX_RELAX`) is declared, past it `RenderBudgetError` names the budget needed. A draft at
`point_budget=500_000` on the building needs `max_relax=2`; the record picture (1.5M) is about 10 s and 1.5 GB at 640x800. The
budget counts resampled points; a part's original vertices stay on top, so `points` can exceed `budget`. Estimated peak memory is checked
first and the render is refused with a suggested budget instead of being killed (set STUDIO_MEM_MB to pin the limit). Every render
prints a `[render path]` line: shade1.render_parts has the pixel rule; core16.splat_buffers (soft_render, toon_render) does not.

### Declared radius and the sub-pixel report
A part may carry `radius` (metres): a scalar, or one value per vertex (the generator's own taper; export it beside V/F). `render_parts` converts it to
px at each vertex's depth and prints, per part, the declared radius (min/median/max), the median width in px and the share of visible vertices
under 0.9 px, plus a header with the scale (px/m), ss, the target and the total share. Rendering is unchanged: the geometry is never thickened and the
pixel rule draws a sub-pixel member as a 1 px line. The report is how a reader knows how much of a picture that is. px are splat-grid (SS) px.
Check with scripts/tube_width_probe.py (tapered tube, radius 1.5 to 3 mm at 187 px/m: 60% under 0.9 px; 6 to 12.5 mm: 0%).

## Loading an exports npz: merged groups vs per-piece arrays (mesh_npz)

Exports may carry BOTH merged group arrays (`stone_V`/`stone_F`) and the same geometry piece by piece
(`stone0_V` .. `stone3_V`, ...). A loader that globs every `*_V` key gets the geometry twice: on twr1
pass 19 that read 472,192 verts against the true 236,096 - every render did double work and every
count in every report was 2x. Never glob `*_V` keys.

Use `scripts/mesh_npz.py`: `V, F, parts = load_mesh_npz(path)` loads the merged groups (default) or
`source='pieces'` for the pieces, never both, and `check_npz(path)` runs the invariant standalone:
for each group present in both forms, len(merged) must equal the sum of its pieces, verts and faces,
else the loader refuses with MeshConsistencyError. A trailing digit is a piece index only when the
bare group arrays also exist, so a standalone name like `drum2_V` still loads.

## Every invariant asserts its own input is non-trivial first

A check that passes on a degenerate input is not a check. A pin's test box was wound mixed, so its signed volume summed to
zero: the "volume unchanged by refinement" assertion compared 0 with 0 and would have passed while proving nothing. The fix is
the general form: assert the input is non-trivial BEFORE asserting anything about the output. `volume_before == 1.0` first,
then `volume_after == volume_before`.

Same family, from the other side: a report line that can be blank and is trusted while empty, and a helper that reported a
level-2 cell it never built. A number that describes the intention rather than the artefact is not a measurement.

## A render answers what it looks like; closure and parity answer what it is

Four instrument faults in one night used one to answer the other's question. An offset spindle showed a circle on a rendered
face that read as a hole - the outer sheet was closed (170332 faces, 255498 edges, every edge shared by exactly two) and 400
rays from outside gave zero odd crossing counts, and the circle was the pointed end of the envelope seen down the long axis.
A reconstruction inflated a radius; a probe measured a fillet instead of a wall; a window reported the view's tonal range
instead of the panel's. None of them made the result look worse, which is why none prompted a second look.

So: when a picture raises a question about topology, answer it with a closure test - cast N rays from outside the bounding box,
count crossings per ray, and report the rays with an odd count. Zero odd means closed; anything else names the rays and the
faces they hit. Cheap, general, and it answers the one question a render cannot.

## Prefer the formulation whose correctness does not depend on enumerating cases

Marching tetrahedra over marching cubes, for this reason: every tetrahedron has 16 sign cases with an unambiguous answer, so
there is no ambiguous-case table and no asymptotic decider to get wrong. A case table is a place where a mistake is silent.
Same instinct as a ramp with a declared exponent rather than a threshold: if correctness rests on a list, the list is the
fragile part.

## A pin whose subject is symmetric cannot detect an indexing or ordering fault

A sphere passed a grid-stride bug that had the flat index running along the wrong axis - it came out at 0.0003 of its radius -
while the torus put 70318 of its 82470 vertices off the surface. Every geometry pin needs at least one ASYMMETRIC case, or it
is testing the bug's best friend.

## Check the same object with two independent measures

A closed sphere came out with the right area to four digits (3.1403 against 3.1416) and a volume twenty times too small
(0.0257 against 0.5236). The faces were all there; the winding was arbitrary. One number agreed and the other did not, and the
disagreement was the finding: a single measure can be right by accident and you will never know which one you are looking at.

## A closure claim needs an edge measure AND a ray measure

They fail differently and either alone can be wrong. Edge parity is blind to a key collision - edges were keyed as
a*len(V)+b in the face array's int32 dtype, so above 46340 vertices unrelated edges collide, and a collision between two
boundary edges produces a key with two faces, which READS AS CLOSED. Ray parity is blind to bookkeeping entirely and asks the
geometry, but it is noisy on degenerate faces. `formcheck1.closure(M)` returns both, and a DISAGREE verdict says so instead of
picking one. Where only one measure exists, the claim is single-instrument and must say so.

## Read is not the same as reaching the output

liveness1's 2x2, a different verdict in every cell: not read and output still -> DEAD BY PATHWAY (nothing can make it live);
read and output still -> DEAD IN FACT (read and discarded downstream - donkey_agent's H); read and output moves -> LIVE; not
read and output MOVES -> NON-DETERMINISTIC BUILD, a fault in the build, not a pass. A validated parameter the builder reads is
CONNECTED, UNPROVEN and must never drift into live.

## When two independent instruments disagree, the disagreement IS the result

It is not a tiebreak and not a reason to prefer the instrument that looks more like what you expected. A DISAGREE means one of
the two is faulty and you do not yet know which, so both answers are suspect until you do. `formcheck1.closure()` returns
DISAGREE rather than picking a side; that is the rule applied. Every one of tonight's instrument faults - an inflated radius, a
fillet measured as a wall, a view's tonal range reported as a panel's, an int32 edge key that read as closed - would have been
caught by this rule rather than by luck.

## Phase is relative, so moving the box and the object together tests nothing

The capital's first phase sweep translated the leaf and dragged the extraction box along with it: the phase between them never
changed, so the sweep measured nothing and returned a flat line that read as "phase does not matter". Anything stated as a
relation between two things - grid phase, clearance, overlap, registration, parallax - can only be swept by moving ONE side of
it. If a sweep moves both, the parameter is constant and the result is a no-op wearing a result's clothes. It is the fourth
silent no-op of the night, and the same shape as GROUND='0' and an unwired BUMP_MIN_W: a test that could not have failed.

The tell is the same in all four: the output never moved, and nothing in the run said the input had never moved either. So a
sweep states its own parameter range as measured values, not as requested ones - the phase the build actually used, printed,
before and after - and a sweep whose parameter did not move refuses.

## A refusal that does not reach the flag list is a refusal nobody can act on

`resolution_floor` was literally `rep['sheets']['verdict']`: it failed inside one report and never reached the flag list, so the
run printed a FAIL with nothing to act on and the flag list said clean. Every check in the box has two paths - the one that
prints where it was raised, and the one people actually read - and a check that only reaches the first has not reported at all.
So a refusal carries itself to the flag list, with the name of the check, the number, the threshold and where it was found.

## Every corner, inside or outside, needs a declared radius of at least two cells

Outside: an 8 mm radius refused at 1.78 cells, 9 mm accepted at 2.00. Inside: a zero-radius junction refused at 0.82 cells.
Same threshold, same cause, both directions. A corner is a curvature feature, and a feature under two cells is a sampling
limit, not a shape: the extractor cannot resolve which side of the surface a cell is on, so the corner comes out rounded,
chamfered or torn depending on where the grid happens to land. Declare the radius and check it against the cell before the
build; `precond1.feature_cells` is the check, and 2.0 is its floor for a reason.

## A tolerance is a zero the build can reach, or it is a defect report about the extractor

Flatness was being measured against a tolerance of zero. Surface nets puts each vertex at the mean of its cell's edge crossings,
so a perfectly flat plane measures 0.14 cells and can never measure zero at any cell size: every scene that measured flatness
failed against a number no build could reach, and the honest answer read as a defect. `precond1.EXTRACTOR_FLATNESS_FLOOR` is
0.14 cells, declared once as a FLOOR rather than a default (a larger caller tolerance wins), and a flatness refusal says the
floor is what it measured against. Before setting a tolerance, ask what the instrument's own floor is: a tolerance under it
measures the instrument, not the object.

## A sheet defined by a vertical offset has a normal wall of t x cos(slope)

Declare a wall ALONG THE NORMAL. The capital's leaf was offset vertically by 10 mm, so its rim wall thinned to 10 x cos(slope)
and handed the extractor a multi-sheet cell: control at 16 boundary and 11 non-manifold edges, normal offset at 0 and 0 across
seven phases. The same 10 mm is a different solid depending on which direction it is measured in, and only the normal one is the
wall the extractor sees.

And `declared_vs_measured` must read the MINIMUM over the surface, not the median. On that leaf the median read 10.01 mm and was
right; the minimum read 8.50 mm and was the defect. The median was never the defect. A population average over a surface says
nothing about the one place the surface fails, and the failure is always in the tail: this is the window rule with slope as the
factor, so the tail is the population rather than the bulk.

## A vertex pairing cannot measure a gap wider than its own sampling step

Pairing opposed vertices at 4.5 mm across a 10 mm wall returns a LOWER BOUND on the wall, and a lower bound on a thickness makes a
good wall look thin - the instrument reports a defect where the geometry is sound. Wall and gap thicknesses are RAY measures: cast
along the inward normal, take the first hit, and quote that distance. Whatever reads thickness needs a ray path, and a thickness
reported from a vertex pairing alone must be refused rather than quoted with a caveat, because a caveat is not read.

## A pin must contain the case where its subject's defining decision changes the answer

Five of eleven pins in the gate set passed with their subject broken, and the reason was the same in every one: each tested its
subject in the subject's EASY configuration.

- the winding pin built every case inside-negative, so the global winding correction never had to act;
- the refinement pin's torn mesh happened to carry a four-face edge as well as the three-face one it was testing, so a definition
  of "non-manifold" as more than three survived;
- the threshold pin had nothing sitting between one and ten times its threshold, so a collapsed marginal band survived;
- the terminal-radius pin's parents were all straight, so the parent's start and its end were the same point;
- the liveness pin never called `taxonomy()` at all - it pinned a different function's buckets.

A pin whose cases all sit in the easy configuration certifies nothing, and it certifies nothing LOUDLY, which is worse than
silence: a green pin is counted as coverage. So a pin has to contain the case where the decision under test actually changes the
answer - the inverted sign, the exactly-three-face edge, the ratio between the bands, the tapering parent, the function that is
actually being changed. It is the window rule from the other side: there the population was defined by what the factor acts on,
and here the cases are defined by what the decision changes.

And the corollary, from the same exercise: A MUTATION THAT DOES NOT MUTATE IS NOT A PIN GAP. One injected fault survived because
the injected line was a no-op - casting an edge key to int32 after computing it in int64 with an int32 face array, where the
product had already wrapped before the cast. Say so plainly when it happens, or the next reader sees "1 survivor" and assumes a
hole that is not there.

## A refusal belongs on the input; a fallback belongs on the derived choice

A check on a DERIVED quantity must not refuse the INPUT it was derived from. The cap is derived from the section; the section is
the caller's object. So when the section is not an ellipse the right answer is not "refuse the object" - it is "degrade the cap,
and say so with the measurement". The first version of that check refused, and it stopped the eagle's egg trunk (3.99 mm from its
bounding ellipse, 5.4%) and its wing airfoil (46.5 mm, 238%), two objects that build perfectly well with a flat end. It also
turned a tolerance into a switch with one working setting: "the section is an ellipse".

So `sweep_field` builds round when the section is within tolerance, and otherwise builds FLAT and prints the deviation in mm, as a
fraction of min(w,h), the path position and the tolerance. The object always builds; the derived thing degrades, in the open. The
only refusal left is `cap_fallback=False`, for a caller who explicitly demands a round cap and supplies no fallback.

This is not the same as the `feature_cells` refusal, which is kept loud: that one refuses a missing PRECONDITION, where the object
genuinely cannot be built correctly. A refusal on the input protects the object; a refusal on a derived choice punishes it.

And the pin lesson from the same fix: pin BOTH directions. A pin that only tested the refusal passed on the refusing version and
told nobody it was breaking every scene. The two cases that matter are the ellipse that builds round with nothing said, and the
airfoil that builds flat with its deviation reported.

## Every measurement has a floor, and the floor is measured on the same instrument first

The blend agent withdrew every volume line in its log because the floor under them had never been measured. Same field, no blend,
meshed at grid phases 0.0 and 0.5 of a cell: 0.025159007 against 0.025175170 m3 - a bias of 1.616e-5 m3, which is 3.1 times the
entire 90 degree fillet it was trying to measure. "Added volume against analytic" was noise divided by noise for a whole evening,
and unlike the other instrument faults tonight this one has NO visible failure mode: the number looks like a number.

So the extractor's phase bias is measured at the cell in use and printed beside the cell: `core/phasebias.py` builds the same field
at phases 0.0 and 0.5 and prints "phase bias at this cell: X m3 (cell H m, phases 0.0/0.5)". It is a property of the field and the
cell, so it is measured on the field being quoted rather than taken from a table, and no agent can quote a smaller local measure
without seeing that it cannot.

The general form: before quoting a number, measure what the instrument reports when the thing being measured is not there. A floor
that is never measured is a floor that gets quoted through.

## A pin must test the object, not the label

The lesson of the audit in one line. "n=5 builds a real cap (the field is negative past the end, so it is not a flat cut) and says
SECTION-FOLLOWING" tests the object and the line; a pin that only checked the message string would have passed on a build that got
the wrong cap and printed the right word. Five of eleven pins certified nothing, and every one of them would have passed a label
test - they were checking that the code said the thing, not that the thing happened.

So the assertion is on the measurable consequence: the field's sign past the end, the volume, the boundary count, the non-manifold
count, the returned empty set. The message is asserted too, because a wrong label on a right picture is its own fault, but it is
never the only assertion.

## A cache key must identify the thing the value depends on, not the thing that holds it

`phasebias` caches the extractor's floor per (key, cell), and the key is the caller's stable identity for the FIELD and its
parameters - ('leaf', 0.030, 0.010) - never the object's identity. A rebuilt closure is a different object with the same field, so
`id()` would cache nothing while looking like it caches: every call a miss, every miss the full two-mesh cost, and a reader who sees
a cache stops asking whether the value is reused at all.

A SILENT NO-OP CACHE IS WORSE THAN NO CACHE, for the same reason a pin that certifies nothing is worse than no pin and a verdict
line that prints a constant is worse than no line: the mechanism reports success without doing the thing. Those three faults are one
fault. So the key names the inputs the value is a function of - field parameters and cell - and the pin tests the behaviour that
matters, including the zero-cost hit and the no-key miss, rather than asserting that the function exists.

## A pairing-derived thickness is a floor, and the sampling step is its resolution

A thickness instrument that pairs vertices on opposite surfaces cannot report a gap wider than its own sampling step: past that
width there is no opposing vertex to pair with, so the instrument returns its own resolution and reads like a measurement. Every
thickness number that came from a pairing is therefore a LOWER BOUND, and it has to be stamped as one where it is written, with
the step that bounds it - not in a note at the bottom of the file, because the numbers travel and the note does not. A floor read as
a measurement is the same fault as an extraction-grid phase read as a property.

## An instrument is proved by a case where its rival is measurably wrong, not by a case where both agree

Three decisive tests in one night had this shape, and none of them was "the new number matches the old one":
- the cap's square section, where a point at 11 mm is INSIDE the section-following cap and OUTSIDE the dome (12.25 against 8.66 mm
  at half depth), so a cap that is secretly the bounding box fails the pin;
- the boolean builder's ray through a box edge, where parity misclassified 69 of 480 rays against an independently known truth;
- the thickness ray path, whose pin is built on a gap WIDER than the pairing's sampling step, with the true gap known
  independently, so the old instrument is measurably wrong on it rather than merely less convenient.
A pin on a case where both instruments agree passes for both and proves nothing about either. So construct the case where the
rival's error is visible, then assert on the object.

## An instrument with a frame convention in it must be checked against the object's own symmetry before it accuses the object

A reference that disagrees with the kernel by exactly a transposition is not measuring the kernel. The worked case: a brute-force
cap distance built with the section's w along x and h along y, while the sweep carries them the other way round, reported a 12.5 mm
defect at mid-radius and a 26 mm one at the rim, and both were the instrument. THE CHECK IS TEN SECONDS AND MUST COME FIRST:

    evaluate the MIRROR point - (x, y) against (y, x) at the same height, and compare each with the reference.
    If the field's two readings are the reference's two readings EXCHANGED, the frame is wrong and the object is fine.

Two more consequences worth carrying. (1) The sign agreement across a seam is the test that a derived piece matches the piece it
was derived from: at z just below the end the section governs, at z just above it the cap governs, and if the signs differ the cap
is rotated against the body. That test is cheap and it is independent of any reference. (2) A RETRACTION SPLITS BY METHOD, NOT BY
CONFIDENCE: every negative result survives, because each was produced by replacing a candidate in the KERNEL and watching the answer
not move, and a frame error in a reference cannot manufacture that; every positive claim built on the reference goes. State the
split that way, or a reader who sees one retraction will discount the negatives too.

## A lower bound that can exceed the true value is not a lower bound

A vertex pairing was treated as a conservative instrument: it reads a wall thin, so a pairing FAIL is a real defect and a pairing PASS
is at worst cautious. MEASURED, THAT IS FALSE IN THE DIRECTION THAT MATTERS. A constructed wall 8.30 mm thick, sampled at a 4.5 mm
step, reads 10.04 mm by pairing - it would PASS a declared 10.00 mm check - while the ray on the same body reads 8.30. So a pairing
can read a 17 per cent-short wall as the declared thickness, and the two failures have opposite signs: at a converging rim it reads
thin (the capital's min 0.91 mm is a rim pair), on a coarse offset grid it reads thick enough to pass.

The rule that follows: FOR A PAIRING-DERIVED THICKNESS THE FAILS SURVIVE AND THE PASSES DO NOT. A refusal is still evidence, because
the instrument had to find something closer than the tolerance to produce it. A pass is not evidence, because the instrument's error
is not bounded on the side that would make the wall safe.

## A refusal for the wrong reason reads as a measurement

`declared_vs_measured` and `feature_cells` are keyed by a NAME, and `feature_cells` refuses unless `declared_vs_measured` ran under the
same name in the same run. The chain in scripts/declared_wall_check.py passed two different names for one function, so STEP 3 COULD
NEVER EVALUATE: every feature_cells line it printed was a refusal for the name mismatch, phrased as "the cell count is for a wall that
was not built", with a real cell count sitting inside the sentence. Read in a log it looks like a verdict about the geometry.

The same shape twice in one night (with the boolean's unreachable classification branch, whose `_replaced` counter was structurally
zero and read exactly like a counter that found nothing) makes it a class rather than a coincidence: a path that cannot run still
produces output, and the output is indistinguishable from a result. So a check must be shown to FIRE on a case that satisfies it
before its silence means anything, and any refusal that quotes a number should be read as a question about which reason produced it.

## A gate line names its gate and the files it covered

There is more than one gate in this repo. `scripts/pins.py` runs a named set of python tests; the point renderer's
`scripts/gate.py --check` checks npz exports and a render-path invariant. Neither covers the other's files, and until now neither
printed what it had run, so "gate green" meant "one of several gates, unnamed, was green" - read by everyone as a property of the
repo.

The rule: A REPORT THAT SAYS A GATE IS GREEN NAMES THE GATE AND THE FILES IT COVERED, or it says nothing. `scripts/pins.py` now
prints its own count line (`ALL OK, N FILES, K EXPECTED RED`), and `scripts/gate.py` names the artefact set it opened. A green line
that does not name its scope gets quoted later as if it covered work it never touched - and a test outside every gate is exactly
where an unexecuted pin hides.

THE AUTHORITY FOR THIS RULE IS THIS FILE. Log entries in LOG_<subject>.md record it, and an agent may state it in its own words,
but docs/AUTHORING.md is what a later reader is held to; do not maintain two copies of a law.

The second half of the rule is the exemption: `expected_red.txt` at the repo root names tests that are red ON PURPOSE, with the
commit that made them red, the reason and an owner. A named red does not fail the gate; a NAMED RED THAT PASSES DOES, because an
exemption that outlives its reason is how a red test becomes a permanent permission.

## A registry of known-bad things decays in both directions

`expected_red.txt` names tests that are red on purpose. Its rot check fails the gate when a named test PASSES, and that check fired
on its first real occurrence, within hours of being written: the eagle closed the slab seam (9e5dfbb), the test went green, and the
registration that said "this is red on purpose" was suddenly a lie about the tree. A stale green is one thing; A STALE RED IS THE
OTHER, AND BOTH ARE A REGISTRY THAT NO LONGER DESCRIBES THE TREE. A check that only catches one direction is half a check.

The same rule governs the other side: a red test that is NOT named refuses the push. Being red and unnamed is how a test stays
invisible - core/test_slab1_seam.py sat outside every gate for a night precisely because nothing required it to be either green or
registered.

And the limit, stated so nobody mistakes the registry for a safety net: it is a REGISTER OF CLAIMS, NOT A PROOF. The rot check
catches a stale green; nothing catches a dishonest reason. That is acceptable because a bad reason is visible in review while an
unrun test is not - but it means a line in the file is a claim its owner makes, and review is where it is checked.

## A counter that reports zero of zero is not reporting a clean file

`core/test_cellalign.py` has no counted check sites: its checks are `ok &= good` expressions, not `assert` statements and not `chk(...)`
calls. An instrument that counts assertions reports it as `0 checks, 0/0 sites`, which reads exactly like a file where everything
ran and nothing failed. IT IS THE OPPOSITE: it is a file the instrument cannot see.

The rule: ZERO SITES IS A REFUSAL OR A NAMED EXCEPTION, NEVER A PASS. A file the counter cannot see appears on an explicit list with
its style named - `expression style: ok &= <cond>` for test_cellalign - so that "0 of 0" can never be read as green again. The
named-exception list is the honest form of the asymmetry `expected_red.txt` already carries: it says what the instrument does not
cover, in the same place a reader looks for what it does.

The same rule governs the files it CAN see but only partly: a site the source contains and the run never reaches is a finding, not a
pass, and it is printed per file (`N checks, M of K sites never ran`) whether or not it refuses the push yet.

## A carrier holds detail only to about six samples per wavelength, and an aliased band is worse than a missing one

A displacement field sampled at a mesh's vertices is not the detail. Between the vertices the surface carries the LINEAR
INTERPOLATION of those samples, and for a sinusoid that interpolation keeps (sin x / x)^2 of the amplitude, with
x = pi / (samples per wavelength). Measured on the multires chain (`LOG_multires1.md`, `scripts/multires2_chain.py`), the
carrier's mean edge against the band's wavelength, and what the surface actually kept:

    band    level  tris   mean edge  samples/wl  amplitude kept  (sin x/x)^2  relative error  correlation
    0.25    L2     1728   0.11465    2.18        0.658           0.474        0.803           0.599
    0.25    L3     6912   0.05718    4.37        0.790           0.839        0.295           0.973
    0.25    L4     27648  0.02857    8.75        0.938           0.958        0.081           0.999
    0.09    L2     1728   0.11465    0.79        0.663           below Nyq.   1.169           0.055
    0.09    L3     6912   0.05718    1.57        0.691           below Nyq.   1.064           0.250
    0.09    L4     27648  0.02857    3.15        0.695           0.709        0.491           0.894

Rule: about six samples per wavelength keeps detail to within ten per cent, so a carrier's edge must be at most a sixth of
the finest detail's wavelength. Cost follows from the level the band forces, not from the field: the level-2 base cannot hold
a 0.09 band at any cost, and holding it takes a level-4 carrier (16x the triangles, 17x the time to build and sample).

Corollary, and the reason the hierarchy is worth building at all: a band finer than the carrier can hold is NOT carried at
lower amplitude. It is ALIASED, which is worse than absent, because it reports a wrong shape instead of a missing one. At
1.57 samples per wavelength the 0.09 band's relative error is 1.064 with correlation 0.250 - the surface reads as detailed
and is not - and the amplitude ratio of 0.691 there is noise, not attenuation.

## Specify the hierarchy by a band-to-carrier mapping, not by level names

A level name describes a form's RANK in the hierarchy - primary form, secondary form, fine geometry, surface detail. It does
not describe the mesh that can hold that rank's detail, and the two must not be read as the same thing. Measured
(`LOG_multires1.md`): Level 2's own band keeps 66 per cent of its amplitude on the level-2 carrier and 79 per cent on the
level-3 carrier, and neither reaches the six-sample rule. Anyone who reads "Level 2 detail" as "detail carried at Level 2"
will build something that silently aliases.

Specify a mapping instead, band by band: each band's wavelength and amplitude, the carrier whose edge satisfies
edge <= wavelength/6, and the cost of that carrier. The level names then say what the form is for; the mapping says what mesh
each band needs, and a model whose bands need different carriers is a model whose final mesh is set by its finest band, not
by its primary form.

## A claim about what a file contains is written after a grep of the file, not from the intent to edit it

A commit message said "F8 attaches to F3 in the family file" when the edit had silently failed to apply - the patch matched on
wrapped text that the file did not contain, and nothing in the toolchain complained. The record then asserted a state the tree did
not have, which is F8 (a reference whose own record does not reproduce its own number) applied to a commit message.

The guard is one line and it is mechanical: after any edit that a message, a log entry or a report claims was made, grep the file
for the new text and print the count. An edit that returns successfully is not an edit that applied. This belongs in the same pass
as the assertion-count line and the pins-coverage check: the record has to be checked against the tree, because the intent to
change a file is indistinguishable from the change once the sentence describing it has been written.
## When a GROWN flag fires

The per-pin cost table marks a pin GROWN when its measured cost is above max(1.5, the box's own swing) times the number written beside it in `scripts/pins.txt`. That flag compares a measurement against a note recorded at an unknown load, so it can only tell you the cost moved; it cannot tell you why.

The standard response, in this order:

1. **Run the pin from the commit that wrote its note, on today's box.** About 15 s:
   `git worktree add -q /tmp/wt <commit> && python3 /tmp/wt/core/pinrun.py /tmp/wt/<pin>`
   If it takes the same seconds as today's tree, the flag is the box and there is nothing to fix: `check_face_csr` read 2.0x and took 16.4 s at its note's own commit against 16.3 s now. If it takes the note's seconds, the growth is real and you go to step 2.
2. **Compare what the pin proves now against what it proved then.** Real growth is often the pin doing more: `test_sheet_min_chunked` went 3.03 s / 10 assertions to 8.57 s / 19 assertions, so its 2.8x is the check growing and any "saving" would delete a check.
3. **Only then profile it, and look for one shape first: work done per caller that is a property of the thing being called.** A stamp recomputed once per item (418 times in `test_env_audit`), a module's `__getattr__` parsed once per reference (1308 times in `test_scene_refs`), a set counted with a per-face Python dict of sorted tuples (`test_slab1_seam`, 17 million lookups). Memoise on the arguments or vectorise the arithmetic, keep the old implementation beside it as the reference, and show the verdicts or the printed numbers are byte-identical before and after.

A flag is not a finding. Act on the worktree test and the profile, never on the ratio alone.

## After resolving a rebase conflict in a shared file

A rebase cannot drop another lane's COMMIT, because git only replays your own. A conflict resolution in a shared docs file can still drop that lane's CONTENT: it nearly happened when two lanes each wrote a defect family and the resolution kept one. After resolving any conflict in a shared file, grep for the other lane's identifier before you push. Never resolve by taking one side wholesale.
