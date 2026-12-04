# Seed head test (composite flower head on a nodding stem)

Question: can the toolbox make a flower that is not a bloom of petals? Three structural demands: (1) hundreds of tiny instances on a divergence-angle spiral, (2) a ring of large flat sheets on the same object, (3) a disc that curves, tilts its parts outward and nods.

Scene: `scenes/seedhead.py`. Render: `scripts/render_parts.py` (shape only: flat grey background, flat grey ambient, two lights, no bloom/haze). Check: `scripts/check_spiral.py`.
Renders: `renders/seedhead/{front,three_quarter,side,macro}.png` and `*_clay.png` (one grey, no emission). No score1 number: score1 needs a reference photograph and there is none for this; no number is quoted.

## Reused
- flower_legend placement law: golden-angle azimuth by index, size and angle as smooth functions of t, vary1 rules for variation, sheet1.push_apart for clearance (ray tiers).
- sheet1.sheet (rays, bracts: cup, curl, ruffle, twist, thickness), surf1.star + surf1.sweep (the small tubular instance), layout1.Instances.bake, core41.sweep_field + fuse(return_owner) + own1.channels (stem and head fused into one mesh, colour from ownership and head u), shade1.render_parts.

## Added (general)
- `core/phyllo1.py`: divergence-angle spiral / ring placement on a surface of revolution. `profile_from_field` derives z(r) from the signed-distance solid that is meshed, so the instances sit on the surface that exists, not on a typed formula. `place` gives each instance a frame (x tangent, y outward along the surface, z surface normal) with tilt, roll, lift. `neighbour_spacing` sizes instances from the placement. `measure` reads the law back from the matrices.
- `scripts/render_parts.py`, `scripts/check_spiral.py`: generic scene runner and spiral check.

## Measured (from the placed matrices, 1000 florets)
divergence 137.5078 deg (error 0.000), radius exponent 0.4993 (law 0.5), fit R2 0.999999, visible spirals 34, 55, 89 (all Fibonacci), nearest-neighbour spacing spread 1.1% (cv). Rays: 34 on the same angle, clearance unresolved: none, largest push 5 deg.
Dome: z(0)=0.150, z(rim)=0.051 on a 0.47 radius (derived). Nod 32 deg (head axis = end tangent of the stem).
Cost: florets build 0.2 s for 92k vertices; whole scene build 6.6 s of which 6.2 s is meshing the stem+head solid.

## Hand-tuned that a tool should derive
- Floret height law, width fill factor (0.98 of the neighbour spacing), tilt law (4 to 30 deg by r^1.5): typed numbers. Spacing is derived, the rest is not.
- Ray length, width, curl, two-tier lift and droop; bract hinge radius, lift and reflex angle: typed. No rule yet ties ray width to hinge spacing.
- Head solid radius profile (knots), stem path, dome depth.
- Clearance for sheets is checked by sample points past u>0.25, tier neighbours chosen by azimuth rank in the scene, not by the tool.
- Colour ramps for florets and rays, all typed.

## Wrong and not fixed
- Rays are too regular: same outline, even spacing, mostly flat. Real rays droop, twist and fold individually, and gaps open. The variation is only vary1 noise of a few percent.
- Bracts behind the rays are barely visible; they hide behind the rays from every camera. Not verified from behind.
- Floret is a single 5-lobed tube. No inner buds, no ring of opening florets with a pollen band, no stamens. The rim florets sit on the steep dome edge and read as a dark band.
- The disc dome is a round cap with a typed depth; the real centre is flatter and the rim rolls over. Silhouette in the side view shows a bowl, not that.
- Florets and body are rendered as splats with typed spacing (0.002 to 0.005). The body is not densified (faces off) because densify ran out of memory at 1000 px with 1 GB; DENSIFY=1 turns it on. The macro still shows splat-disc edges.
- No leaves. Stem is a plain tube, no hairs, no node.
- Clay light: the camera-facing key light puts the left lower rays of the front view in shade; the clay looks grey-flat on the rays because their curvature is small. Not fixed with colour.
- Back-face selection for sheets is per camera (assemble takes the camera position), so a scene built for one view cannot be reused for another.

## What the background was hiding
Nothing: no background or ground is used. The earlier test frame with a dark gradient made the yellow rays read better than their form deserved.
