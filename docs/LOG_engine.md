# Construction engine log (engine/)

## Capability 1 (12:58 PST): graph + interpreter + fields + instancing + adapters, first milestone
Files: engine/{graph,ops,interp,fields,expr,geom,render,draw,run}.py, engine/programs/{tree_v1,building_v1}.json. Run:
`python3 -m engine.run engine/programs/tree_v1.json --struct --full` (renders to engine/renders/).
- **Graph** (graph.py): every element is a frame (origin o, edge vectors U,V,W) + shape hint (seg/box/panel/sweep/loft/point), tag, layer
  (skeleton or detail), numeric props, a parent. Relations: connect, attach, branch, contain, support, align. Point sets and instance sets
  are columnar. JSON out (`*_graph.json`) + npz for sets. Geometry only exists after `geom.realize()`.
- **Operations** (ops.py, all data-driven): Seed (create/derive elements), Split (faces/axis), Repeat (cells, field-varied), Branch
  (turtle / recursive / space colonisation), Measure (depth, tips, strahler, pipe radii), Distribute (along/surface/volume/grid/edge),
  Instance, Connect (nearest/pair/drop/diagonals/edges, as seg or box), Attach, Sweep (chains -> one sweep element), Loft, Field, Set,
  Constraint (contain, prune_tips, connected, align, snap, support), Optimize. Control: Call, Loop, Rewrite (CGA-style rewriting by tag).
- **Fields** (fields.py): const, vec, noise, gradient, ellipsoid, box, plane, influence, curl, toward, swirl, grad_of, remap, combine, expr.
- **Instancing**: InstanceSet = proto name + per-instance pos/rot/scale + property columns; protos built once (box, cylinder, sphere,
  loft_rings, sweep, or a nested program with its own instance sets). Tree: 1 leaf mesh, 1 clump proto, N matrices.
- **Adapters** (geom.py): core41.rods / sweep_field / fuse, surf1.sweep / loft / superellipse / catmull_clark, layout1.box / apply,
  bool1.box / subtract / check. Struct mode drops the detail layer and instances.
- Programs: tree_v1 (trunk, 8 limbs on golden angle, recursive subtrees inside an envelope field, prune, leaf clumps) and building_v1
  (mass derivation by Rewrite from the buildings agent's pass-13 vocabulary, walls, bays, storeys, fins, bands, diagrid, cages, columns, bridges).
- Failures are recorded in `graph.reports` (constraint, checked, failed, failed ids, worst residual) and shown in the graph JSON.

## Capability 2 (13:03 PST): leaves bound to branch order (tree_v2)
Image: engine/renders/tree_v2_full_three4.png (+ _struct, _graph). Program engine/programs/tree_v2.json = tree_v1 with two edits:
Measure pipe=true, and the leaf Distribute selects `where: strahler<=1` with density `1.0*(1+0.8*crown)` (per unit length of the finest order).
Strahler histogram of the 11.8k twig segments: 1:7718, 2:2657, 3:946, 4:336, 5:117, 6:45, 7:13. Leaves sit only on order 1: 1174 clumps (v1: 1547 by length).
No tree code: the selector reads a property that the generic Measure op computed.

## Capability 3 (13:03 PST): per-node inspector
`python3 -m engine.inspect_graph engine/renders/<name>_graph node ID | reports | tag TAG | order TAG PROP`.
node prints frame, props, parent, in/out relations by tag, emitted child ids, instances hosted by that node, constraint reports naming it.

## Capability 4 (13:04 PST): Constraint calls core/constrain1.py
Constraint with `points: <set>` and kind `spacing` (constrain1.min_distance) or `inside_field` (constrain1.inside, sdf = -field). The constrain1 report
entries are copied into graph.reports unchanged (name, ok, worst, failed point indices) plus point and host element ids that moved more than warn_move.
`apply:false` = check only. tree_v2: spacing r=0.35 -> 860 of 1174 clump points moved (max 0.38), ok. inside_field(crown) check-only: ok=False, 218 points
outside the crown (worst 0.007 outside), listed. prune_tips reports now carry the removed ids.

## Capability 5 (13:05 PST): root flares, fuse adapter exercised (tree_v3)
Images: tree_v3_full_three4.png, tree_v2_fuse_full_three4.png. tree_v3 = tree_v2 + flared base seg (r 0.95->0.58) + 7 roots (Distribute along base, Branch turtle,
direction and length by expressions of k) + realize rule `fuse` on base/root/trunkpath. core41.fuse with k=0.3 melts roots into trunk (3.7 s full realise).
tree_v2_fuse: fuse on trunk + 7 limbs, junctions smooth. Weak: roots read as a starfish (7 near-equal arms, too straight, tips rise); not tuned, per instructions.
Trunk taper is still the linear Branch radius; no non-linear taper yet.

## Capability 6 (13:05 PST): rounded + subtract adapters exercised, rounded was wrong and is fixed
rounded_test_full_three4.png: first version (plain Catmull-Clark of a cube) produced ellipsoids/eggs, not rounded boxes. Fixed: all box edges creased (sharp=2, levels=3) -> rounded boxes.
subtract_test_full_three4.png: slab minus 16 opening boxes made by Repeat + Split in the graph; bool1.check = closed, manifold, 0 boundary/nonmanifold/flipped edges, 758 tris.
Cutter elements are hidden from the default draw (hide_cutters). Building with both rules: engine/programs/building_v1_adapters.json (9 masses cut by the 2 bridge boxes, all checks closed+manifold).

## Capability 7 (13:07 PST): trunk profile, descending/unequal/forking roots, bounds output, leash in apply mode
- run.py prints and stores `BOUNDS` (size x y z, max horizontal, height, of skeleton+detail elements before instances). tree_v3: 13.18 x 13.99 x 12.84 (roots included).
- Set op on the trunk computes radius from height with one expression: 0.30 + 0.12*(1-t)^2.5 (fast low, slow high taper) + 0.16*exp(-12 t) (flare in the lowest ~10%).
- Roots: Distribute on base, Branch turtle, per-socket start radius and length by heavy-tailed exp(-c*k), steps use new `radius_frac` (taper relative to start) and `sink` (downward pull per piece); two more Branch ops fork tips with r>0.05 in opposite phases into thin children.
- Constraint inside_field now passes origin + max_move to constrain1 (leash); apply on, max_move 0.6: 199 of 1028 points moved, ok False, worst 0.635 outside (leash held them), failed list in the report.

## Capability 8 (13:10 PST): ground plane, variant wiring, limb elevation by socket height
- Program key `plane: {z, report_tags}`: geom.realize(plane=) clips triangle meshes and cuts line segments at z (generic, not tied to roots); run.py prints per-chain length, fraction below the plane and max height above it for the report tags.
  tree_v3 roots with plane z=0: 7 chains, below-plane fractions 73/61/55/22/0/0/0 %, max height above 0.09 to 0.80 m.
- Instance accepts `proto: [..]` + `variant: {by, weights, zone, mix, seed}`: calls core/vary1.assign_variants, one InstanceSet per variant (clumps_v0..2), report entry 'variants' in graph.reports. tree_v3: 3 clump protos (3 leaf shapes), 552/328/217 = 50/30/20 %, clustering 1.14x random, ok.
- Limb aim: socket elevation = 78 deg at the lowest socket falling to 26 deg at the highest (one expression of k), limb length scale 0.55 + 0.45 k/6. Subtract-test strip fixed (pier, opening, pier split).

## Capability 9 (13:12 PST): buttress roots
tree_v3 roots: 5 sockets high on the base (t 0.55..0.95), initial direction z -0.5, step 1 steeply down-out then step 2 flattens with a negative `sink` (lift) of -0.1, heavy-tailed size exp(-0.5k).
Plane report: below-plane 85/79/64/0/0 %, max height above 0.50 to 0.78 m. Reads as a buttressed trunk with one flat arm at left; right side is a cone, not separate arms from this camera.

## Capability 10 (13:14 PST): leaf variants back to v1 footprint, trunk thicker, roots with a floor
- Turtle steps accept `floor` (z): a chain that reaches it slides along it and levels out. Negative `sink` now only levels toward horizontal and never rises (the earlier lift ran away on two roots).
- Roots: dir z -0.55, floor -0.1, 5 chains. Plane report: below ground 83/77/64/0/0 %, max height above 0.50 to 0.78. Two chains are still fully above ground (their descent is too short to reach the floor), so the target 30-70 % for all five is NOT met. Chains are 3.0 to 5.8 m long, flat on the ground.
- Leaf protos b and c now have the same footprint as leaf a (v1 leaf), variation is rim shape and curl only. Clumps 9 leaves each. Counts 622/377/244 = 1243 clumps (v1 1547, v3 first cut 1097). Not scored by me.
- Trunk radius profile 0.36 + 0.10(1-t)^2.5 + 0.22 exp(-5t), base seg r1 0.68: thicker mid trunk and a fuller waist than the first profile (0.30 + ...exp(-12t)). Not scored by me.

## Capability 11 (13:16 PST): derived roots, trunk from the measured ratio, clump density x2, hashed render names
- Roots: socket direction z = -(start height + 0.15)/1.5 so every chain reaches the floor (-0.15) 1.5 m from the trunk; step-0 length scale = path length to that point; ground run 1.2 x scale ~1.9 m. Plane report: below ground 74/74/71/62/71 %, length 4.4-4.7 m (cap of 3.5 not applied yet: forks add length), all five reach the floor.
- Trunk: radius 0.84 + 0.10(1-t)^2.5 + 0.22 exp(-5t), base r0 1.3 r1 1.16. Derived from "trunk width 0.144 of silhouette height" assuming silhouette height = bounds height 11.6-13 m, i.e. diameter ~1.7 m. UNVERIFIED: the picture shows a very heavy trunk; I could not sample the reference here.
- Leaf clump density 1.0 -> 2.0 (per unit length, crown field factor kept): 1259/759/496 = 2514 clumps.
- Renders now named <prefix>_<mode>_<view>_<sha8>.png and never overwritten; old unhashed tree_v3 PNGs removed.

## Capability 12 (13:18 PST): one clump per terminal tip, by rule
Leaf placement is Distribute on `{tag: twig, tips: true}` with count 1 at t 0.8-1.0 of the tip segment, replacing density per unit length (which hit 26 % of tips). 2085 tips -> 2085 clumps (variants 1043/633/409, report ok, clustering 1.12x random).
constrain1 spacing r=0.35 on those points: moved 1433, ok False (8 pairs still within r, worst 0.0009), ids in graph.reports. Measured on the graph before this change: tips ran about 6 % of crown radius past the leaves (q90 6.39 vs 6.04 m), 74 % of tips bare. Render: engine/renders/tree_v3_full_three4_1c7d856e.png.

## Capability 13 (13:19 PST): one swept trunk with the reference flare profile, roots removed
tree_v3.json: base seg + trunk now one chain from z=0 (21 pieces, length 4.2) swept once, radius = (0.06 + 0.13 exp(-((f-0.09)/0.09)^2) + 0.125 f) * H/2 with f = z/H, H=12 (params.H). The coefficients are a grid-search fit to the scorer's reference widths (diameter/H: 0.095 at f 0.30, 0.118 at 0.20, 0.17 at 0.15, 0.19 at 0.10 and 0.06, 0.105 at 0): fitted values 0.108/0.184/0.201/0.162/0.114/0.098 at f = 0/0.06/0.10/0.15/0.20/0.30. Roots deleted (previous program kept as tree_v3_prev_roots.json). Limb sockets t 0.68-1.0.
Measured from my own render engine/renders/tree_v3_full_three4_38874ccd.png (width of the run through the base centreline / silhouette height 471 px): f 0.30 0.265, 0.20 0.163, 0.15 0.183, 0.10 0.210, 0.06 0.180, 0.02 0.132. Rows at 0.30 and 0.20 include limbs and leaves crossing the trunk, so they are not the trunk alone.
Result looks like a pot under a crown: the trunk is only 4.2 m tall, the crown's lowest limbs start at about f 0.24, so the flared zone IS the visible trunk. Not fixed in this run.

## Capability 14 (13:25 PST): monotone trunk profile, swept roots from inside the flare, front camera
- Trunk profile refit on the real rows only (f 0.06-0.30) with a monotone non-increasing form: diameter/H = 0.09 + 0.10/(1+(f/0.18)^6). Values f 0/0.06/0.10/0.15/0.20/0.30/0.35 = 0.19/0.19/0.187/0.165/0.125/0.094/0.092, 20%/30% ratio 1.32 (target 1.24). Widest at the ground, no bulge.
- Roots: Distribute along trunkpath t 0.04-0.14 (inside the flare), Branch turtle with descent derived from start height to reach the floor 2.2 m from the axis, then 1 x scale along it, Sweep -> 5 rootpath elements, fuse with the trunk (core41.fuse k 0.25). Heavy-tailed start radius 0.8 exp(-0.45k)+0.25.
- Views: three4, front (az 0), side (az 90). Silhouette width/height from my render pixels: front 1.30 (vs 1.15-1.25 three-quarter), consistent with the model number 1.33: the crown is not narrow, the camera foreshortens it.
- Files: engine/renders/tree_v3_full_front_7acc33b6.png (this state), tree_v3_full_three4_31b0d923.png, tree_v3_full_side_27e3a51c.png.

## Capability 15 (13:26 PST): clay renders
`python3 -m engine.run PROGRAM --full --clay` renders every tag in one grey (0.66), no colour columns; file names carry _clay and the sha8. The preview renderer never had background, sky, ground plane, haze or post-processing: flat (0.96,0.96,0.95) background, one directional light. Nothing in my pictures was carried by a background. Clay shows: the trunk is a bulb widening above the roots then narrowing, thick limbs are visibly faceted (few segments per limb), leaves and wood have no contrast in clay.
Files: engine/renders/tree_v3_full_front_clay_63eec17b.png, tree_v3_full_three4_clay_39a6d204.png.

## Capability 16 (13:29 PST): derived side count
Program keys `facet` (target facet width) and `max_sides`: rod sides = ceil(2 pi r / facet), min 5, bucketed per batch. Sweep op also accepts `facet`, `max_sides` (used by the mesh sweep adapter, not by fuse). Limbs went from 5 sides to up to 24 and now read round. The fused trunk is a marching-cubes surface at h=0.08, not a 16-sided sweep, so it never had facets; the 16 only applies if a sweep is drawn unfused.
Measured (mine): fused trunk radius vs the profile used as input, by z: z=1.5 1.13 vs 1.08; z=2.0 1.00 vs 0.91; z=2.5 0.84 vs 0.72; z=3 0.77 vs 0.61; z=4 0.81 vs 0.55 (rmax of vertices in a 0.12 m slab; includes limb sockets above z~2.5). Union inflation at the root join is <=0.1 m (5-10%); the belly is the profile itself (r 1.14 flat to z=1.5, halves by z=3).

## Capability 17 (13:31 PST): trunk profile from the reference rows; correction on the belly
Correction on record: main read the belly as smooth-union inflation at the root join. Measured (mine): the fused trunk is within 0.1 m of the profile I feed it (5-10%), no larger at the root than above. The belly was the profile, a sigmoid column with a shoulder.
Expression language gained `interp(x, xs, ys)` and list literals. Trunk radius is now interp over the tree agent's reference rows (docs/LOG.md, "Tree trunk and proportions", fractions of silhouette height, Hs=11.0): f 0.30 -> 0.095, 0.20 -> 0.118, 0.16..0.06 -> 0.19 (the 0.19 plateau is the reference's buttress zone).
Mine, fused base mesh width vs target d at z: 1.0 2.12/2.09, 1.8 1.98/2.02, 2.2 1.40/1.30, 2.6 1.21/1.21, 3.3 1.06/1.04.
Mine, front silhouette width/silhouette height at f=0.30 / 0.20 / 0.16 / 0.14: 0.099/0.170/0.176/0.177 (reference 0.095/0.118/0.19/0.19). The 0.20 row is 0.05 wide of the mesh target: something else in the silhouette (not the base mesh) sits at that height. At f 0.06..0.10 my roots make the silhouette 0.5 wide against 0.19 in the reference.
Files: engine/renders/tree_v3_full_front_clay_c26eb7f6.png, tree_v3_full_three4_clay_dcaad28d.png.

## Entry 18 (13:33 PST): row 0.20 contamination, crown envelope experiment (not kept)
Row f=0.20 (z 2.2): base mesh alone is 1.54 m wide there (x -0.73..0.81); leaf clump instances are centred as low as z 2.43 at x about +-1.1, so the clump meshes add the rest to the silhouette (1.87 m). The trunk profile is right and the row is contaminated by leaves. Reference limitation: rows below f 0.10 are not a target (ground clip), per main.
Crown envelope experiment, band widths (bbox width per 5% band / silhouette height, measured by me on the reference mask docs/refmasks/tree_ref.png and on my clay front; bands 7-13 = 35-70% of height): reference 1.36 1.30 1.33 1.37 1.36 1.33 1.26; mine 1.11 1.09 1.13 1.18 1.17 1.07 1.01 (deficit 0.15-0.27). Reference crown starts at band 7 (35%); the top bands 14-19 are 1.06 1.00 0.92 0.83 0.67 0.48; mine 1.03 1.07 1.07 1.06 0.81 0.65 (0.04-0.24 wide at 15-19).
Experiment: t_low, t_mid, t_main radii +1.2 m, t_up, t_top -0.45 m. Result: mid bands moved only +0.02..0.05 (1.2 m of radius should have given +0.2), and the silhouette got shorter (H 710 -> 679 px) so the top bands got relatively wider. So the crown fields are not what sets the silhouette width in the mid crown. The twig process is (limb reach, 16 generations, length, light seek), crown only prunes tips and leashes clumps. Reverted; nothing committed from this experiment.

## Entry 19 (13:35 PST): limb scale ramp, tried and reverted
Change: limb `scale` 0.55+0.45k/6 -> 0.45+0.85k/6 (lowest sockets shorter, flattest sockets 1.3x). Same band measure as entry 18 (mine; clay front 093bfe12 vs reference mask).
Bands 7-13 deficit (mine minus reference): before -0.25 -0.16 -0.15 -0.18 -0.18 -0.25 -0.25 (mean -0.20); after -0.25 -0.16 -0.20 -0.24 -0.19 -0.15 -0.16 (mean -0.19). No move beyond noise.
Bands 15-19 excess: before +0.07 +0.15 +0.23 +0.14 +0.17 (ref 1.00 .92 .83 .67 .48, ours 1.07 1.07 1.06 .81 .65); after +0.14 +0.20 +0.20 +0.26 +0.29. Worse. Silhouette H 710 -> 695 px. Band 6 (30-35% height) is 0.81 wide against the reference 0.25: our foliage starts one band lower than the reference.
So limb reach does not move the mid bands, and the crown fields did not either (entry 18). Both levers acted on the top, not the middle. Not kept. What I have not tested: the clump leash (max_move 0.6), twig `contain` field crown_grow, twig length, and the clump point density by height.

## Capability 20 (13:36 PST): `profile` field (authored width-by-height envelope)
General field type: `{"type":"profile","centre":[x,y],"z0":..,"z1":..,"table":[[h,r],...],"wobble":..}`. Solid of revolution, radius r interpolated from the table by h = (z-z0)/(z1-z0); value 1 - rho/r (negative outside, also above/below z0..z1). Any field role can use it, so any object that wants a width-by-height envelope (bush, plume, cauliflower, animal torso) writes a table. No tree knowledge in it.
Tree crown now = profile. Table measured from the reference mask docs/refmasks/tree_ref.png (my code, 20 bands from the bottom, bbox width/silhouette height, r = w*Hs/2 with Hs=11.0, bands 7-19 used, crown base z0 = 0.34 Hs): h,r = [[0,0.9],[.053,7.477],[.129,7.131],[.205,7.325],[.280,7.561],[.356,7.485],[.432,7.3],[.508,6.919],[.583,5.829],[.659,5.483],[.735,5.061],[.811,4.545],[.886,3.692],[.962,2.636],[1,0.1]].
Result (mine, clay front 79a706bf vs reference mask, same bands as entries 18/19), deficit mine minus reference, before (c26eb7f6) -> after: band 7 -.25 -> -.24; 8 -.21 -> -.17; 9 -.20 -> -.17; 10 -.20 -> -.16; 11 -.19 -> -.17; 12 -.26 -> -.18; 13 -.24 -> -.21. Bands 14-19 deficit/excess before -> after: 14 -.04 -> -.01; 15 +.07 -> +.08; 16 +.13 -> +.12; 17 +.11 -> +.19; 18 +.03 -> +.15; 19 +.08 -> +.13. Band 6: 0.18-0.25 -> 0.97 (reference 0.25). Silhouette height 710 -> 692 px. Mid mean deficit -0.22 -> -0.18, inside noise for a 1.5-point-style threshold; the envelope does not close the mid bands.
Conclusion: even with the envelope radius set to the reference's own band widths (7.1-7.6 m in the mid, i.e. a 14.2-15 m wide field), the rendered mid bands stay about 0.18 H short, so the field is not binding and the residue is clump and twig placement inside it. My table's first segment (h 0 -> 0.053, r 0.9 -> 7.5) opens the crown shelf too early: band 6 is 0.97 against 0.25. Score: not quoted, no scorer run by me.
Untested candidates, for whoever picks this up: clump leash (max_move 0.6), twig `contain` field crown_grow, twig length, clump density by height, the shelf start in the table.

## Entry 21 (13:37 PST): shelf fix did not move band 6 (my diagnosis in entry 20 was wrong)
Table now holds r 0.9 until h 0.045 before opening to 7.48 (extra row [0.045, 0.9]). Clay front 4557033b: band 6 0.97 -> 0.98 (reference 0.25), mid bands 7-13 deficit -0.25 -0.16 -0.17 -0.16 -0.16 -0.17 -0.20, top bands 15-19 +.08 +.12 +.19 +.14 +.12, silhouette height 687 px. So the early shelf was not the cause of band 6. What is wide at 30-35% height (z 3.3-3.85): the limb sockets sit on the trunk at z 2.9-4.2 and the lowest limbs leave at 26-40 degrees, so limbs, twigs and clumps fill that band regardless of the crown field. Unchecked: I have not isolated which tag it is. Same untested candidates as entry 20, plus socket height (t_range 0.68-1.0 of the trunk).
