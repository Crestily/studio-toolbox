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

Surface nets output is not guaranteed manifold. Weld at about **0.15 of a cell**, then `bool1.check`; do not assume it is clean. (1e-7 finds nothing. `bool1` raises `InputError` naming the fault and never repairs silently.) The one systematic defect seen here was the surface-nets checkerboard pinch: a grid face whose corners alternate in/out makes the extractor stack 4 triangles on one edge (bool1.check: 1 non-manifold + 2 flipped), most likely at a flat cap lying near a grid plane, and it comes and goes with the voxel size h. `fuse` repairs it by default (`pinch=True`, see `core41.fix_pinch`: re-pairs the 4 triangles across the other diagonal, chosen by the field value, kept only if the mesh is still closed, oriented and same-volume; `pinch=False` gives the raw extractor output). If you mesh through `core12.mesh_extract` directly you do not get the repair: weld and validate every time. For per-part colour use `own1.channels(fields, V, k)` on the **final** vertices. For a marking that crosses parts use `own1.Marking` with one piece per part.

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

The hard limit is memory, not time: the sampler's oversample kd-tree costs about 1 GB per million
points. Above BLUE_MAX (default 1M points per group) mesh_scene.py keeps raw sampling and prints a
loud skip; set BLUE_DENSITY explicitly only when the group fits the budget at the density the
formula gives. A few hundred thousand triangles in one call is fine (416k verts sampled in 1.9 s).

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

The hard limit is memory, not time: the sampler oversample kd-tree costs about 1 GB per million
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
