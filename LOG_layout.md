# LOG_layout: layout, repeat, constraints, variation, surface patterns, nesting

Owner: the layout agent. These are my modules and my numbers: core/layout1.py, core/constrain1.py, core/vary1.py, core/surfpat1.py, core/nest1.py.
Nobody else writes to this file, and I no longer write to docs/LOG.md. Append at the end; never rewrite an entry already here.

The entries below were written into the shared docs/LOG.md during 4 Dec and are copied here verbatim so the record survives there. docs/LOG.md keeps its own copies; for these modules this file is the one that cannot be lost to somebody else's rebase.

## INCIDENT (4 Dec 15:1x): what I deleted from docs/LOG.md, and what I restored
- Cause: `git pull --rebase -X theirs`. Inside a rebase, `-X theirs` favours the commit being replayed (mine), not the upstream, so any upstream text in the same region disappears with no conflict marker and no trace in the tree. It reports success.
- Deleted by me in commit f5b4c4a, all three restored within the hour: "### twr pass 12 - the plan is a rounded square, and the twist has corners to move" (advanced buildings), the skin1 rig-tilt fix paragraph ("A rig could not be tilted as a whole"), and "## 15:2x - THE FREEFORM PASSES, and the crossing pairs were the detector" (form/freeform). Restored by taking aa8e648's LOG.md and re-appending my own sections on top of it. twr pass 12 was still missing after the other restorations, so it is also appended verbatim at the end of docs/LOG.md under a RESTORED heading.
- Deleted from me by an earlier rebase of somebody else's, and now back: my own "## ARRAY-ON-FACE API" section from commit 8955791.
- Seen but not touched, because they are not mine: docs/LOG.md carries "pass 27/28/29" (advanced buildings) three times over, which has the same shape as this fault from an earlier rebase. The buildings agent should check whether it lost anything.
- Rule I follow from here: plain `git pull --rebase` only, and every note goes into this file.

## layout1 (core/layout1.py, scenes/layout1.py)
Layout/repeat/instancing/symmetry/parametric graph. numpy only, imports nothing from other cores (scene uses surf1 for sweeps).
- `Instances(mesh, mats)`: one base + (N,4,4). `.bake()`, `.chunks(per)` (bounded memory), `.nest(outer)`, `.transformed(M)`, `.select(mask)`.
- Placement: `grid`, `radial` (angle/sweep/tilt/helix), `along_curve` (n | spacing | density fn; closed; roll fn; parallel-transport frames), `along_line`, `on_points`. Rules are numbers or fn(i,t,n): scale, rot(deg), offset, skip, plus `jit=dict(pos,rot,scale,seed)`.
- Symmetry: `mirror`, `mirrored` (welded seam), `rotational` (n-fold), `symmetrize_matrices`.
- `between(a,b,radius)`: matrix fitting a unit rod to a segment (spokes, struts, rods).
- `Graph(**numbers)`: `derive`, `part(name, build, parent, at, anchor)`, `anchors`, `set(...)`, `mesh()`. Change a number, call mesh(): children follow.
Gaps: Graph has no automatic dirty-tracking per part (rebuilds all); a child inherits its parent's `at` (so offsets on a parent move children too); no constraint solver (no "keep distance"), only forward attach; no surface-conforming scatter yet.

layout1 v2: Graph `part(..., inherit=False)` (child ignores parent's own `at`, fixes the rim offset), per-part dirty tracking (only parts whose numbers changed rebuild; `g.rebuilt` lists them), `scatter_surface(mesh, V, F, n, seed, min_dist)` (area-weighted, face-normal aligned, dart-throw spacing). Still open: constraint solver, collision-aware spacing.

## constrain1 (core/constrain1.py, scenes/constrain1.py)
Pure functions, numpy only, no imports from other cores. Each returns Result(ok, report, points|mats); report entries: name, ok, worst, failed indices, message. Failures are reported, never dropped.
- `SpatialHash(cell)`: build/query/pairs_within.  `min_distance(P, r, fixed, iters, plane)`: collision-aware spacing (2000 pts in 3 s).
- `inside(P, sdf, margin)`; regions: sdf_sphere, sdf_box, sdf_polygon (concave ok, optional z extrusion), sdf_union, sdf_diff.
- `even_along_path(path, n, closed, weights, min_gap)`: points, tangents, arclengths; reports path too short.
- `align(M, target, axis, tol_deg, strength)`: target = vector | array | fn(points) | ('point'|'away', p); reports zero/missed directions.
- `solve(P, [dict(kind=min_distance|inside|pin, ...)], rounds)`: alternates constraints; last-pass report.
Gaps: min_distance is relaxation, can stop slightly short on dense packings (reported as FAIL with the shortfall); no along-surface constraint; solve order matters (later wins).

## CONSTRAINT OPERATION API (for the construction engine): core/constrain1.py, numpy only
All return `Result`: `.ok`, `.report` (list of dict: name, ok, worst, failed, message), `.points`, `.mats` (N,4,4), plus extras. `.failed()` = failed entries, `.message()` = one line. Meshes are (V (m,3), F (k,3|4)); placements are (N,4,4) with local x tangent/along, z normal/up.
- `min_distance(P, r, fixed=None, iters=60, relax=0.5, plane=None, seed=0)` -> points moved so no pair is closer than r. report: pairs still too close.
- `inside(P, sdf, margin=0.0, fixed=None, iters=30)` -> points inside region sdf<0 with margin. Regions: `sdf_sphere(c,r)`, `sdf_box(lo,hi)`, `sdf_polygon(poly_xy, zlo=None, zhi=None)`, `sdf_union(*fs)`, `sdf_diff(a,b)`.
- `even_along_path(path (k,3), n, closed=False, weights=None, min_gap=0.0, start=0, end=1)` -> points, tangents, arclength, length. weights = fn(t)->relative gap.
- `align(M (N,4,4), target, axis=0, tol_deg=1.0, strength=1.0)` target: vector | (N,3) | fn(points)->(N,3) | ('point',p) | ('away',p) -> mats.
- `solve(P, [dict(kind='min_distance', r=, plane=) | dict(kind='inside', sdf=, margin=) | dict(kind='pin', idx=[..], pos=(..))], rounds=8)` -> points; report of last pass.
- `on_surface(V, F, n, min_dist=0.0, seed=0, direction=None, normal_side=None, density=None, fixed_points=None, patience=40)` -> points, normals, mats, face. min_dist: number or fn(points)->(N,). Distance is 3D, so folded/curved-back surfaces keep spacing across gaps. direction: vector or fn(points, normals) (projected to tangent). normal_side: vector | ('away'|'toward', centre). density: fn(points)->[0,1]. report has requested, placed, coverage, saturated, area, capacity_upper_bound; ok False when placed < requested (never piles up). Random placement jams near 55-65% of the hex-packing bound.
Placement companions in layout1.py: `Instances`, `grid`, `radial`, `along_curve`, `on_points`, `scatter_surface` (no spacing guarantee), `mirror*`, `Graph`.

## VARIATION API (core/vary1.py, scenes/vary1.py): numpy only, imports nothing
`vary(M (N,4,4), seed=0, channels=[...], pos=None) -> Varied(.mats, .attrs{'colour' (N,3), named values}, .u{channel tag: (N,)})`; `Varied.instances(inst)`, `Varied.vertex_colours(inst)`.
Channels (value = lo + (hi-lo)*clip(rule + noise*(white-.5), so noise is the total width: 1.0 with const 0.5 fills the whole range uniformly, 0, 1); noise defaults 1.0 with no rule, 0.0 with a rule):
`scale(range, rule, noise, axes=(1,1,1))`, `rotate(axis 'x'|'y'|'z'|vec, range_deg, rule, noise, space='local'|'world')`, `offset(direction, range, rule, noise, space)`, `colour(c0, c1, rule, noise)` (several multiply), `value(name, range, rule, noise)`.
Rules (Rule objects, combine with + - * ): `const`, `white(name)`, `by_index(fn(i,n))`, `by_position(fn(pos))`, `gradient(dir, p0, p1, power)`, `radial(centre, r0, r1, axis, power)`, `facing(dir, power)` (local z toward dir), `along(dir)` (local x), `noise_field(freq, seed, octaves)` (smooth), `one_minus`, `remap(rule, lo, hi, power)`.
Deterministic: per-channel random stream keyed by seed and channel tag; adding a channel does not change others. Scale is tracked apart from the rigid frame so rotate/offset act on clean axes.
Proof: docs/vary1_sheet.png (same count and placement in every panel: leaf dome A/B/C, window facade D/E/F).

## VARIATION API addendum: variants, report, tilt limit (core/vary1.py)
- `variant(K, rule=None, noise=None, weights=None, name='variant')`: a channel like any other; u is cut into K bins (equal or by weights) -> `out.attrs[name]` ints. Gradient rule = zones, noise = random mix, noise_field = patches.
- `out.report(tol=0.15)` / `out.message()` / `out.ok()`: variant counts vs expected share (FAIL if any off by > tol), channels whose u collapsed (std < .02), frame health (flipped past 90 deg, max tilt). Never skipped.
- `out.bake(bases, shared_colour=None)` -> V, F, per-vertex colour, choosing bases[variant] per instance.
- `vary(..., tilt_limit=deg)`: caps how far local z may turn from its starting z.
- Change: noise is now total width (u = clip(rule + noise*(white-.5))), so noise=1 on const .5 is uniform over the range (earlier it clipped to the ends).
Frames check (scene vary1): on_surface frames 773/773 outward, det > 0, z == surface normal to 4e-16; after variation 0 flipped, min z.normal 0.19 in panel C (tilted, not inverted).

## CONSTRAINT OPERATION API addendum: leash (host binding) (core/constrain1.py)
- `leash(P, origin, max_move)`: check-only; FAIL names each point past its limit and by how much.
- `min_distance(..., origin=None, max_move=None)` and `inside(..., origin=None, max_move=None)`: max_move (scalar or (N,)) clamps every iteration; the FAIL message says which points wanted to move past their limit.
- `solve(P, [..., dict(kind='leash', max_move=scalar|(N,), origin=None, mode='clamp'|'report')])`: clamp (default): points never leave their ball; the final report re-measures each constraint on the clamped result and names which constraint the leash kept from being met and each point (#i wanted X, limit Y). report: points move freely, FAIL names every point past its limit.

## IN PROGRESS: core/surfpat1.py (surface parameterisation + curvature adaptation) [plan, written before building]
Approach: scalar field u on the mesh (heat-method geodesic distance from sources, or a coordinate), iso-lines at chosen levels = rows, points along each row by arclength = columns (closed rows close exactly: n=round(L/step), spacing L/n). Distortion = |grad u| per triangle (1 = true distance) plus measured row gap / column spacing vs requested, with offenders listed and optionally dropped. Curvature (cotan mean + angle-deficit Gaussian, principal k1 k2) sampled at any surface point; adaptive row/column steps from a curvature function. Tiles = grid quads subdivided and projected on the surface so neighbours share edges exactly. Test: colonnade / tile skin / ribbed shell through the SAME calls, only numbers change. numpy + scipy.sparse, imports nothing from other cores.

## VARIATION API addendum 2: assign_variants (core/vary1.py)
`assign_variants(points (N,3), K, by=None|array|Rule, weights=None, zone=0.0, mix=1.0, neighbours=8, seed=0, tol=0.1, cluster_limit=1.35, M=None) -> Assignment`
`.index` = plain int64 array in input order (bind straight to an instance column); `.report` / `.message()` / `.ok`.
`by`: any per-point numbers or a Rule (ranked, so scale is irrelevant). `zone` 0..1 steers variants by `by` (1 = strict zones, 0 = ignore). `mix` 0..1 spatial anti-clustering (assigned in random order, avoiding excess of a variant among nearest neighbours; shares kept on target by a deficit term).
Report states what was PRODUCED: counts/shares vs wanted (FAIL beyond tol), same-variant neighbour pairs vs the random expectation (FAIL above cluster_limit when mix>0), largest single-variant patch. 22k points in about 0.5 s.
Measured: weights 60/30/10 -> 60/30/10, clustering 0.78x random; zone=0.5 by x gives 1.58x (FAIL, zones are clustered by design); zone=1, mix=0 -> clean strips.
surfpat1 status (1:08 PM): fields, curvature, geodesic_field, isolines, grid_on_surface work and are checked on hand-calculable surfaces. Cylinder r=1 h=4: geodesic u equals z exactly, |grad u| = 1.000, rows 0.5 apart measured 1.000, circumference 6.283 / step 0.6 -> 10 columns at 0.628 (4.7% off the request, closed exactly). Sphere r=1: geodesic error vs arccos max 3%, mean 1.8%; with height as the field |grad u| = sin(phi), so the share of area outside [0.71, 1.40] must be 1-cos45 = 29.3% and the tool measures 28.9%; 96 points dropped there. Curvature: cylinder k=1.0000, sphere 0.9999 (K 1.0013). Next: tiles, adaptive steps, three-surface scene.

## SURFACE PATTERN API (core/surfpat1.py, scenes/surfpat1.py): numpy + scipy.sparse, imports nothing from other cores
All measurements report what was PRODUCED; failures name the items, the numbers and the fix. Report items: name, ok, worst, message.

- `mesh_data(V, F) -> V, T, area_t, Nf` : triangulated faces, areas, unit face normals.
- `components(T, nv) -> label per vertex` : connected components (a multi-part mesh is measured and gridded per part).
- `cotan_laplacian(V, T) -> sparse L` ; `curvature(V, F, smooth=1) -> dict(mean H, gauss K, k1, k2, kmax, normal)` per vertex. Checked: cylinder k=1.0000, sphere k=0.9999.
- `bary/sample/closest_on_mesh` : evaluate any per-vertex field at arbitrary surface points; closest point + face + normal for arbitrary 3D points.
- `height_field(V, direction)` : a coordinate as the field. `low_sources(V, F, direction, band)` / `boundary_sources(V, F)` : source vertex sets.
- `geodesic_field(V, F, sources, t_scale=1.0) -> u per vertex` : heat-method distance along the surface, per-component source centring, clamped at 0. Sphere check vs arccos: max err 3%.
- `distortion(V, F, u, lo=0.7, hi=1.4, sources=None) -> Report, per-face |grad u|` : 1.0 = du is a true length. Reports area-weighted mean, range, and the FRACTION OF AREA outside [lo, hi]; faces made only of source vertices are excluded (u = 0 there by definition) and the exclusion is stated.
- `isolines(V, F, f, level) -> list of chains` : exact edge-crossing polylines of f == level, closed flagged.
- `grid_on_surface(V, F, field, u_step, v_step, levels=None, u_range=None, u_start=0.5, curvature_field=None, u_step_fn=None, v_step_fn=None, n_cols=None, v_ref=(1,0,0), stagger=False, min_cols=2, max_stretch=1.4, drop_stretched=True, row_band=0.75, sources=None) -> Grid`
  Rows = iso-lines of the field at levels spaced u_step (or u_step_fn(local curvature)); columns = arclength spacing v_step (or v_step_fn), closed rows close exactly (n=round(L/step)). Grid carries points, face, normal, tangent, u, v, row, col, step_u, step_v, k, speed, real_gap, mats (one 4x4 frame per point, columns = along-row, row-to-row, surface normal), rows, chains, report.
  Report items: parameterisation (distortion), rows, columns (spacing error mean/worst; rows too short for even one column are listed with the fix: fewer columns via v_step_fn/n_cols, accept a fan min_cols=1, or u_range), row_gap (independent measurement: distance to the next level set, same component only; median, 95th percentile, worst WITH LOCATION - a lone worst far from the median is one ring converging, not a systematic error), stretched (points where |grad u| is outside [1/max_stretch, max_stretch]: dropped and listed, never silently placed).
- `tiles(grid, subdiv=4, shrink=0.0, project=True, weld_tol=1e-7) -> dict(V, F, report)` : every grid cell becomes a quad subdivided and projected onto the surface; neighbours share edges exactly through canonical corner keys, so the seam gap before welding is 0.

BUG (found by the sphere-with-height test, fixed): the heat method underflowed on long surfaces - with the textbook time step (mean edge length squared), the heat flow underflows to exactly 0 far from the sources, the normalised gradient is then 0/0, and the Poisson solve returns NaN or a frozen field. Fix: heat step = t_scale * max(mean edge, mesh diagonal / 9)^2, which keeps the flow above underflow everywhere; accuracy unchanged on the hand-check surfaces (cylinder still 1.000, sphere still 3%).

Three-surface proof (scenes/surfpat1.py, docs/surfpat1_sheet.png, 9.2 s): ONE pattern() call with only numbers changed, no per-object branch. Distortion reported BEFORE looks are judged:
- colonnade (6 tubes + slab, sources=low, u 0.45, v 0.5, k_gain 0.6): |grad u| mean 0.997, 1.0% of area outside [0.71,1.40] (1440 source-only faces excluded); columns mean err 1.5% worst 14.6%; row gap median 1.000, p95 28%; worst 1300% is one ring converging on the flat slab top, located at row 8 near (0.12,-0.15,4.90); 18 points dropped as stretched and listed.
- repeated skin (undulating sheet, touching tiles, sources=low, n_cols=11 forced): 0.2% outside; column err 19.5%/23.2% is the price of forcing 11 columns on rows that wanted another count - reported, not hidden; 90 tiles, seam gap 0, weld 1517 pts.
- ribbed shell (doubly curved bump, sources=boundary, k_gain 3.0, depth grows with k): 5.5% of area outside [0.71,1.40] - a doubly curved surface cannot be gridded without stretch (parent: do not force it to zero), the stretched fraction is reported and tiles are placed where stretch is acceptable; the 0.00 end of the range is the faces just past the boundary sources; ribs bunch at the high-curvature rim and element depth grows with k as designed.

## nest1 follow-up: the joint tilt solve is ruled out, the radial offset is the answer, the calla exam (1:36 PM)
- NO joint tilt solve, by arithmetic, and this is on record so nobody tries it: 9 adjacent layer pairs have tilt step x length under the needed gap at EVERY u (stack_capacity). No pose and no shape can clear them; a joint solve only distributes the failure.
- stack_capacity is an AUTHORING-TIME check, not a post-mortem: run it with (layer count, tilt law, lengths, thickness, gap) before placing anything; it says whether the stack can clear at all and from what u it starts to. It costs milliseconds; the 302 s solve is the wrong time to find out.
- hub_radius corrected: feed the width WHERE THE SHEETS MEET. On the flower, the width at the hub boundary (u=0.3) is already 0.98 of the full width, so the corrected figure is 4.32, essentially the 4.37 from full widths: at u=0.3 the 55 petals carry 27.1 of width, and no hub radius can seat them side by side (circumference at the scene's attach radius 0.03..0.08 is 0.19..0.50). Even the BASE widths (u=0, about 0.03..0.064 each, sum 2.77) need radius 0.44. So the hub is not fixable by a radius: the petals must STACK in projection, which is expected, and clearance must come from tilt spacing plus radial offsets.
- RADIAL OFFSET CONFIRMED arithmetically as the real fix, and it is in the tool: nest1.stack_offsets(tilts, lengths, thickness_fn, clearance, u_free) -> per-layer attachment radii. On the flower law: offsets 0.0089..0.0161 per layer, total receptacle span 0.643 over 55 layers, and with those radii EVERY one of the 54 pairs clears from u 0.30, including the 9 that tilt can never clear. (At u_free=0.3, tilt alone clears 0 of 54.) A real flower's receptacle has a span; that is why its petals can overlap in projection without colliding.
- CALLA through self_clearance (its own sheet, 200x160, clearance 0.008, 6 s): penetration at the stem join confirmed and slightly worse than its own estimate at finer sampling: min face gap -0.0058 in u 0.00..0.08, still negative to u 0.33 (-0.0011 in 0.25..0.33). Clear with margin from u 0.42..0.66 (gap 0.0091..0.0097). NEW failing band it did not report: u 0.67..0.75, min gap 0.0032, 491 points inside the needed gap. Clear again from u 0.75. No exact surface crossings anywhere: the mid-surfaces never pass through each other; the faces interpenetrate by thickness only.
- Controls kept as a test: core/test_nest1.py (spiral face gap 0.0199 vs 0.0200 and -0.0048 vs -0.0050; 9 never-clearing pairs on the flower law; zero offset where tilt already clears).
- self_clearance memory bounded (chunked k-nearest pair collection and chunked ball queries; 2 GB box).

## nest1: self_clearance layer-test bug fixed and pinned (1:42 PM)
BUG (found by the calla agent): self_clearance told layers apart with sv, the arclength across the row from that row's own v=-1 edge. On a sheet whose width changes with u, the sv difference between adjacent rows is the width change, so grid neighbours 0.012 apart read as 0.027 apart and were treated as different layers: false failures that grow with resolution (3 bands at 90x70, 11 at 260x200). Fix: surface separation is computed from GRID INDEX x LOCAL cell size. Same-row pairs use the exact within-row arclength (per-row sv, never compared across rows); different-row pairs use the local row spacing x steps (a width change is not a distance) and the local per-cell across spacing (a row of growing width is not one mean). Pin test in core/test_nest1.py: a tapered rolled sheet, adjacent rows 0.012 apart, must report the same bands at 90x70 and 260x200, in a clear case (hand gap 0.0088..0.020) and a violating case (-0.0008..0.004), both against clearance 0.006. Resolution-dependent band counts are the signature of this bug. After the fix the calla sheet gives the same ok/FAIL band pattern at 90x70 and 260x200 with matching gaps (-0.0058, -0.0028, +0.0032). NOTE: the calla sheet still measures real borderline bands (gaps 0.0027..0.006 against the needed 0.008, bands u 0.25..0.41 and 0.67..0.75), stable across resolutions; those are geometry, not the bug.
The exact-crossing candidate filter uses the same fixed separation.

## nest1: sector_clearance (lateral / azimuth crossings) (1:47 PM)
`sector_clearance(azimuths_deg, radii, half_widths, clearance=0.008, thickness=0.0, pairs='all'|'sequence'|'azimuth'|list, radial_gate=True) -> Result`
Rule: two blades dphi apart at radius r have centrelines 2 r sin(dphi/2) apart; they cross laterally when w_i + w_j exceeds that, need = clearance + thickness more. radii and half_widths are per sheet or per (sheet, band), so a flaring sheet is checked where it flares. radial_gate: a pair stacked >= need apart in radius at that band passes over itself and is exempt (this is what makes stacked layers legal; without it every sorted-adjacency pair fails and the rule is useless). Control: 12 sheets at 30 deg, r=1: limit tan(15) = 0.2679; w=0.2 clears, w=0.3 fails both sides.
CROSS-CHECK on the flower's repo 34-petal build (scenes/sector1_flower.py), against nest's exact edge-triangle crossing test on the same build, measure only:
- sector flags 12 pairs, all consecutive inner sheets (21-22 .. 32-33, 137.5 deg apart, band u=0.3 where r is smallest), sheets 21..33.
- exact check: crossing edges in sequence pairs (25,26),(26,27),(28,29),(29,30),(30,31),(31,32),(32,33); sequence pairs (21,22)..(24,25) are inside the needed gap but NOT crossing. Agreement on the failing range 21..33, sector slightly conservative at the hub band.
- LIMIT, stated plainly: the exact check also finds crossing pairs the sector rule cannot see: (k,k+2),(k,k+3),(k,k+5),(k,k+8) (85, 52.5, 32.5, 20 deg), because the blades curl, so the surface leaves its centreline radius. The sector rule assumes straight blades. Use it as the authoring-time warning; the exact crossing test is the arbiter.
- The flower agent's stated form (w vs r / tan(half the gap)) and this one (w_i + w_j vs 2 r sin(half the gap)) differ by a factor of about 2.4 at 137.5 deg: mine fails at w > 0.93 r per sheet, its at w > 0.39 r. Which is right depends on whether the blades hinge at the axis or beside it; the exact test is the arbiter and the disagreement is recorded for the comparison.
- The flower's repo scene does NOT include its adopted stack_offsets build (its r0 ramp is its own, HUB=1.5, SEARCH=0); this comparison is against the repo scene, not its production numbers.

## The two lateral-clearance formulas, side by side (so the next derivation knows which one the exact test backs)
- nest1 (chord form): sheets i, j cross laterally where w_i + w_j > 2 r sin(dphi/2), r the radius of the band, dphi the azimuth gap.
- the other derivation (reciprocal-tangent form): a sheet crosses where w > r / tan(dphi/2).
- At dphi = 137.5 deg the first fails at w > 0.93 r per sheet, the second at w > 0.39 r: a factor of 2.4. On the 34-petal flower the exact edge-triangle test's crossings start where the CHORD form predicts (consecutive pairs 25-26 onward), so the chord form is the one the exact test backs, on one case so far.
- Framing (also in AUTHORING.md): the sector rule is the authoring-time warning, the exact crossing test is the arbiter. The sector rule assumes straight blades on their centrelines; a curled blade leaves its centreline radius and the radial gate exempts pairs that in fact cross. Do not make the sector rule exact; its conservatism is the feature.

## The four-way check on the flower's real production build (1:53 PM) - the chord form's backing does NOT survive curled geometry
Build: the flower agent's own scene (committed unchanged), NPETALS=34 WF=0.7 Q=0.9 ATTACH=nest (nest1.stack_offsets radii) CUPK=1 CLAW=0.5 CLEAR=0.008, without and with WSX_FILE=out/wsx.npy (the per-petal width table, evidence only). Radii, azimuths and half-widths for sector_clearance MEASURED ON THE BUILT SHEETS per u band (8 bands from u 0.3), not reconstructed from the law. scenes/sector1_prod.py.
WITHOUT the width table: exact edge-triangle crossings in 5 pairs: (18,21),(29,31),(30,32),(31,33),(32,33) (32 edges). The flower's cell rule (core/sector1.sector_check) flags 7 pairs: all 5 real ones plus (27,29),(28,30). My chord rule flags only (32,33). So on the real curled build the chord rule UNDER-WARNS 4 of 5 and the cell rule over-warns by 2 and catches all 5.
WITH the width table (the zero-crossing build): exact_only (the flower's standalone, which calls nest1._crossings) and my exact test agree: 0 crossing edges. Each sector rule keeps one conservative flag at the innermost tips near the axis (chord: (32,33) at u~0.95, r=0.013; cell: (30,32)); neither crosses. My signed test still finds 10 pairs inside the needed gap WITHOUT crossing (worst 0.109): petals sitting inside each other's cups near the bud. The width table zeroes crossings, not contact.
VERDICT on the two lateral formulas, third check, now on the production build: the chord form 2 r sin(dphi/2) was backed by the exact test on the repo scene with LAW-derived straight-blade inputs. On the real curled build, with radii and widths measured on the sheets, the chord rule misses 4 of 5 true crossing pairs: the straight-blade assumption is doing the work, exactly the limit the LOG warned about. The flower's cell rule (angular extents in real radius x height cells) is the better warning on curved sheets. Guidance for the gap term the flower is building: the chord form is fine as the straight-blade approximation for the LAW at authoring time; the warning on the BUILT shape should be the cell rule or the exact test.

## ARRAY-ON-FACE API (core/surfpat1.py face_array) + mirror path, tested ahead of the tower openings (3:08 PM)
`face_array(V, F, side, up=(0,0,1), spacing=(row_step, col_step), u_range=None, side_cos=0.5, n_cols=None, stagger=False, max_stretch=1.4, u_step_fn=None, v_step_fn=None, with_curvature=False) -> Grid`
Repeats one element (an opening cutter, a panel, a boss) across ONE face of an envelope. The face is selected by its outward side (mesh faces within acos(side_cos) of `side`); rows follow `up`, columns run along the face; spacing is equal or a per-curvature function. Grid.mats: x along the row, y row-to-row, z the local surface normal (per-instance orientation from the surface, not from one plane). Mirror with `layout1.symmetrize_matrices(mats, normal, point)` for the opposite face (exact reflected placements; use with a mirrored cutter). Count and positions are IN the report.
Proof (scenes/face_array_test.py, scenes/renders/face_array_p1_32db5307.png, clay):
- flat plate 10x6, spacing 0.5: 240 placements (12 rows x 20 columns, cell-centred), column step error 0.0%, |grad u| = 1.000, placement z vs surface normal 0.00 deg.
- curved envelope (half-cylinder r=5, h=8): 336 placements, z-vs-normal 0.00 deg, column error 1.5%, |grad u| = 1.000.
- mirror across the tower's symmetry plane (y=0): mirrored positions match the exact reflection to 0.
- wavy plate with v_step_fn = 0.5/(1+3k): 612 placements, columns denser where the surface turns, orientation still exact.
The tower flow: bool1.subtract cuts one opening -> face_array gives the placements -> Instances bakes the cutter per placement (or the opening mesh, mirrored for the back face) -> the report carries the count and the positions.

## 15:1x - THE 1.5% IS THE INTEGER COLUMN COUNT, NOT PARAMETER SPACING; face_array takes a face direction that TURNS with height
`face_array(V, F, side, up=(0,0,1), spacing=(row, col), u_range=None, side_cos=0.5, n_cols=None, stagger=False, max_stretch=1.4, u_step_fn=None, v_step_fn=None, with_curvature=False, step_fit='count', weld=1e-7, u_start=0.5) -> Grid`
`grid_on_surface(..., step_fit='count', min_chain=0.35)` (the rest of both signatures unchanged)
- `side` is now a constant direction OR a FUNCTION `side(height) -> direction`, evaluated at each mesh face's own centroid height along `up`. A function is what a twisting envelope needs: every face is judged against the direction its own height asks for, so the band spirals with the form instead of lying on one plane. Per-instance orientation is unchanged, still from the local surface normal.
- `step_fit='count'` (default) keeps n = round(length/step) and the step becomes length/n; `step_fit='step'` keeps the step exactly, drops the column that does not fit and splits the leftover between the row ends, reported as the end margin.
- `weld=1e-7` merges coincident vertices of the selected patch before rows are cut, `min_chain=0.35` drops selection slivers, `u_start` sets the row phase (0.5 cell centres, 0 on the low edge).

### WHICH 1.5% IT IS (the question asked directly)
It is the integer column count. It is NOT parameter-space spacing and NOT the surface's own deviation.
- Columns sit at equal shares of the arc-length density along the row. With a constant step that is exactly equal arc spacing on the wall: measured within-row spread of the placed step 3.6e-13 per cent over 16 rows, i.e. equal to machine precision.
- The residual is n: the row is 10.3390 m long, 10.3390 / 0.5 = 20.678 steps, n = round = 21, step = 10.3390 / 21 = 0.4923 m, 1.53 per cent short of the 0.5 requested. Every row on that half-cylinder is the same 10.3390 m and the same 1.53 per cent.
- If a caller needs the step itself, `step_fit='step'` gives 0.00 per cent (0.5000 placed) with a mean end margin of 0.1695 m. Both are honest; the default keeps the count and the report says which.
- New report entry `column_step` states requested mean, placed mean, worst row and the within-row spread, so this can never be read as a spacing error again.

### THE TURNING FACE (the tower's case): orientation exact, tracking bounded by the selection, column error as above
Cylinder r = 5, h = 8, 0.5 spacing, side rotating 32 deg bottom to top. The half-cylinder is not usable for this: the band is 120 deg wide, so at the top it runs past the 144 deg mesh edge and the row centre is pulled in. The test uses a full ring (the tower is a closed body).
- 336 placements, 16 rows x 21 columns, n_cols='auto'. Orientation: placement z vs local normal worst 0.00 deg in count, step and auto modes. The turning face does not cost orientation.
- Column error: count mode 1.16 per cent (330 placements, rows of 20 and 21 columns because the row length jitters where the selection edge is), step mode 0.06 per cent, auto 0.59 per cent mean and 2.38 per cent worst row. Within-row spread 0.027 per cent (chord vs arc: on R=5 a 0.5 step has chord/arc 0.999583).
- Band tracking (band centre azimuth against the direction the height asks for): worst 0.89 deg with 3.79 deg of azimuth per mesh face, 0.38 deg with 1.88 deg per face. It halves when the faces halve, so it is the selection boundary quantising to whole faces, not a lag in the direction. On the flat face of the rounded-square tower it is 0.01 deg.
- Opposite face: a second call with the side turned 180 deg lands 1.89 deg off 180 on every row (same quantisation). A MIRROR IS NOT THE FAR SIDE ONCE THE BAND TURNS: mirroring across the plane through the axis maps azimuth a to 180 - a, so the mirrored band sits 2a(z) from the back band - 1.9 deg at the bottom, 61.6 deg at the top on a 32 deg twist, only 6 of 336 placements within 1 cm. Mirror stays correct for an envelope that does not turn with height (tested before, exact).
- Two faults found and fixed on the way, both silent before:
  - A closed envelope's seam splits a band that crosses it into two short rows: the 180 deg band came out at 5, 6 and 11 columns before the weld. After welding coincident patch vertices it is 21 columns on every row.
  - A selection edge cut by a row made a 0.012 m chain that became a one-column row and pushed the column error to 28.7 per cent mean and 97.6 per cent worst. Chains under 0.35 of a step are now listed as slivers and not placed (the report names them).

### THE REAL PLAN: rounded square, corner radius 0.18 w, twisting
w = 6, h = 8, corner radius 1.08, twist 32 deg, side_cos 0.9 (the flat face), spacing 0.5, n_cols='auto': 160 placements, 16 rows x 10 columns, band tracking 0.01 deg, orientation 0.00 deg, placed step 0.477 against 0.5 (4.59 per cent: the row is 4.78 m, 9.56 steps, so 10 columns). Step mode gives 0.5000 exactly with a 0.137 m end margin at each end of the row.
Drum by drum, 8 deg per drum, side a step function of height - the side has to match the build:
- Rigid drums (each drum its own prism rotated 8k deg): band centre 0.00 deg off its drum's face, 10 columns on every row, and rows landing exactly on the joints (z = 2, 4, 6) are clean because no face straddles a joint.
- One continuously twisted mesh with the same step side: the body turns inside the drum while the side does not, so the band's footprint slides across the face, up to 4.89 deg within a drum. Same tool, different build.
So: four rigid drums -> side is a step, rows may sit on the joints. Continuously twisted body -> side must be a ramp (that is the 0.01 deg case above).
Renders (clay included, shape only): scenes/renders/face_array_turn_p1_31c0a15b.png, face_array_tower_p1_75a2fb8f.png. Scene: scenes/face_array_turn_test.py. The earlier face_array_test.py still reports the same numbers.
**Twist, reported as asked.** TWIST_PER_FLOOR = 4.5 degrees, so 36 degrees per drum (eight floors) and 144 degrees from base to top. That is well above the 20 degree threshold where corners barely move between terraces, so no change was needed and none was made.

**The renderer rule.** `shade1`'s pixel-rule splat commit (b461499) is an ancestor of HEAD, so the rule is in the build being rendered. No metre-spacing warning is printed for this scene, and the floor bands still read as fuzzy dashes, so the rule is not engaging on this scene's path and the fuzz is NOT yet attributable to the band. The judgement stays open; it needs either the warning to appear or the spacing to be measured per render.

**Build times.** core41.sweep_field became about 20x more expensive with the outline-sampling change; the tower's own build is unchanged at about 45 s per render including the render, so nothing here is attributed to it.
    posed {'a': (x, 40 deg)} on a two-bone rig, hand tip:
      before the fix   [0, 0.200, 0.000]   unrotated: the pose was accepted and dropped
      after the fix    [0, 0.153, 0.129]   the rotation the pose asked for

A rig could not be tilted as a whole, and nothing said so: the pose dictionary was accepted, the build ran, and the
geometry came back unrotated. Fixed in `core/skin1.py` by reading the bone's own rotation before the parent branch, so a
root bone's rotation counts and its children inherit it. Both cases now agree with the built geometry to 0.000000 m.
This is the same class as everything else this week: a value accepted in one place and dropped in another, silently.

## 15:3x - the tower's "twr pass 12" entry was deleted from docs/LOG.md by a rebase: what happened, and what I restored
- The section below was in aa8e648 and is not in the current file. It was dropped by `git pull --rebase -X theirs`: inside a rebase, `-X theirs` resolves conflicts in favour of the commit being replayed, not the upstream, so LOG text added upstream in the same region disappears with no conflict marker. I caused one of these myself tonight and my own ARRAY-ON-FACE section had already been dropped the same way by someone else's rebase (it is back).
- For docs/LOG.md use a plain `git pull --rebase` and resolve by hand, or only append at the end and never rewrite an existing section. A line lost here is an agent's night of measurements gone, and nothing in the tree records that it happened.
- Restored verbatim below; if the tower agent has moved past pass 12, this is history, not a request to revert anything.
(The tower agent's "twr pass 12" entry that this note refers to was restored verbatim into docs/LOG.md, not copied here: it is not mine to host.)

## 15:4x - FOUR DRUMS, 36 DEG PER DRUM: the side is a ramp per drum, and a row on a terrace is the failure case (measured)
The parent's description: four drums, 36 deg per drum, 36 deg step at each terrace. That sentence has two readings and their arithmetic differs, so both are measured on a full ring r=5, h=8, four 2 m drums, spacing 0.5, n_cols='auto'. Scene: scenes/face_array_terrace_test.py.
- Reading A, ramp+step: 36 deg ramp inside each drum and a 36 deg step at each terrace. That totals 252 deg, not 144.
- Reading B, one ramp: the next drum starts where the last ended, so the side is one continuous 144 deg ramp and there is no step in the side at all. The terrace is then a 2.20 m setback in the geometry only.
Measured tracking error (band centre against the direction the row's height asks for), orientation exact in every run (z vs local normal 0.00 deg):
- A, rows at cell centres: 336 placements, 16 rows x 21 columns, worst 1.66 deg, 1.18 deg at rows within 0.5 m of a terrace.
- A, rows starting on the low edge (rows exactly on z = 2.00, 4.00, 6.00): worst 36.47 deg. The three terrace rows read 36.47, 17.05 and 0.47 deg: a row on a terrace is a MIXED row, its faces are selected by two different directions, so it is off by up to one whole step.
- B, rows at cell centres: 336 placements, 16 rows x 21 columns, worst 1.42 deg, 0.83 deg at terraces. B with rows exactly on the terraces: worst 1.42 deg, and the row at z = 4.00 reads 0.00 deg. No boundary failure, because there is no boundary in the side.
- Per-drum calls (the construction that cannot mix rows): four calls, one per drum, each with its own ramp. 4 x 84 = 336 placements, 21 columns in every drum, worst tracking 0.71 deg.
So: if the tower's twist really is 144 deg over four drums, the side is ONE ramp (B) and the terrace is geometry; a single call works and no row is mixed. If the side really steps 36 deg at each terrace, do not make one call over the stepped side: make four calls, one per drum, and no row can land on a mixed terrace (A's 36.47 deg row is what a single call does). Per-drum calls are also where the drums' different radii belong, since each drum then gets its own column count instead of one count shared across a taper.
Render (clay included, shape only): scenes/renders/face_array_terrace_p1_9ab17f0f.png. The four strips stepping 36 deg at each terrace are the step reading; that picture is what reading A looks like.
SETTLED (parent, 15:17): the azimuth is continuous (reading B, 144 deg, no step) and the RADIUS is not - each drum narrows 5 per cent of its own radius on top of a 2.20 m setback, so the surface steps 2.20 m sideways at every terrace and no single row can cross it. The build is FOUR CALLS, one per drum, each its own 36 deg ramp segment starting where the last ended, its own radius, taper and column count: 336 placements, 21 columns per drum, worst tracking 0.71 deg, no mixed terrace rows. The 36.47 deg row stays here as the reason per-drum calls exist: it is what one call over a stepped side costs, a whole step on one row in sixteen.

## FLOWER clearance exam, recovered (it was left inside another agent's section by a rebase)
Copied from docs/LOG.md, where it sits under the render agent's shade1 v7 entry. This is the block my sheet-clearance report quoted.

FLOWER, 55 petals, clearance 0.008, hub u<0.3 exempt (5782 points), side -1, nothing hand-excluded:
- measured as built (no solve): 54 of 55 petals overlap, 576 of 1485 sheet pairs violate, worst 0.089.
- tilt only (6 deg, the flower's own cap), my solver: 0 of 54 cleared. Tilt cannot clear even the innermost pair (53 vs 54) even with the cap lifted five times.
- pose + shape (curl +-0.8, cup +-0.6, width -35%..+15%, tilt 10, slide 5%), nest(): 0 of 54 cleared. Violation of each sheet drops (53: 0.093 to 0.064, 24: 0.073 to 0.021) but none reaches zero. Final exact check: 377 of 1481 pairs still violate, 56323 points, 2944 crossing edges, worst 0.111. 302 s. Each single parameter alone, range doubled, cannot clear any sheet.
- `stack_capacity` on the flower's own tilt law (5 + 72 t^1.2, lengths 0.5+0.55 t^0.8, thickness 0.012 thinning 35% by the tip): of 54 adjacent layer pairs, 0 clear inside the hub, 45 clear only beyond u 0.55..0.99, and 9 NEVER clear (the 9 innermost: tilt steps 5.00 to 5.60, 5.60 to 6.38 ... 9.14 to 10.16 degrees; step x length is under the needed gap at every u). A linear law over 100 degrees clears all pairs by u 0.84; 140 degrees by u 0.66.
So the answer to "how many could not be cleared and why": at least the 9 innermost layers cannot clear by pose or shape because the tilt law gives them under 1 degree between neighbours; the other 45 clear only past u 0.55. The fix is the placement law (more tilt room, or fewer layers, or a radial offset per layer), not a solver. Not yet tried: letting the solver choose tilt for ALL layers jointly (it only moves a sheet against the sheets before it).

## 15:2x - TOOLBOX TRAP CLEARED: four of my scene files were named after core modules, and are renamed
- A scene file whose name matches a core module's shadows it whenever `scenes/` comes before `core/` on sys.path. `import bool1` then loads the proof sheet and fails with "partially initialized module 'bool1' has no attribute 'box'", which reads as a circular import. The buildings agent lost twenty minutes to it.
- Mine, renamed (git mv, header comment updated, each re-run to confirm it still builds): scenes/layout1.py -> scenes/layout1_scene.py, scenes/constrain1.py -> scenes/constrain1_scene.py, scenes/vary1.py -> scenes/vary1_scene.py, scenes/surfpat1.py -> scenes/surfpat1_scene.py. Nothing imported them by name, only docs/LOG.md headings mention the old paths, and those stay as history.
- My own scenes already put core before scenes (`sys.path[:0] = [ROOT/core, ROOT/scripts]`), which is why they never hit this.
- Still shadowing and not mine: scenes/bool1.py (buildings) and scenes/surf1.py (the surface kernel proof sheet, which itself imports surf1 - the worst one to leave, because nearly every scene imports that module).

## THE TOWER OPENINGS, END TO END (four drums, twisting, 132 windows)
`scenes/tower_openings.py` — runs in 10.3 s, exits 0. Everything below is measured by that run, not estimated.

ENVELOPE (all numbers, no object names): half width 12.30 m base, corner radius 0.18 of the full width, four drums of 8.00 m,
2.20 m setback per terrace, each drum narrowing 5 per cent of its own half width foot to top, twist 36 deg per drum (144 deg total,
continuous), wall 0.35 m, openings 1.10 x 1.80 m, cutter depth 1.00 m, spacing 2.40 row / 2.00 column, face band side_cos 0.9,
row phase u_start 0.66 (chosen so no opening clips a floor or ceiling slab).

RESULT PER DRUM
| drum | half width | near | far | rows x cols | orientation worst | cut+hollow | faces | volume m3 | closed | manifold | surface components |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 12.30 | 18 | 18 | 3 x 6 | 0.00 deg | 2.4 s | 14764 | 585.50 | True | True | 1 |
| 1 | 10.10 | 18 | 18 | 3 x 6 | 0.00 deg | 1.9 s | 13910 | 418.93 | True | True | 1 |
| 2 |  7.90 | 18 | 18 | 3 x 6 | 0.00 deg | 1.5 s | 12214 | 276.76 | True | True | 1 |
| 3 |  5.70 | 12 | 12 | 3 x 4 | 0.00 deg | 0.8 s |  8040 | 167.57 | True | True | 1 |
132 openings (66 near + 66 far), 261.4 m2 of opening, 22.7 per cent of the 1152.0 m2 of wall the four drums enclose.
Positions: drum 0 z 1.58..6.38 azimuth -18.7..48.2; drum 1 z 9.58..14.38 azimuth 9.0..88.3; drum 2 z 17.58..22.38 azimuth 44.0..131.9;
drum 3 z 25.58..30.38 azimuth 85.7..166.2. Merged: 24215 verts, 48928 faces, 1448.76 m3, closed True, manifold True, 4 separate drums.

THE THING THAT COST THE MOST TIME — BOOLEAN ORDER. Subtracting many window cutters from an already HOLLOW shell gives garbage:
volume 620.56 -> 8204.19 m3 (removed -7583.63 against an expected 14.55), 317 boundary edges, 17 non-manifold edges, and bool1's own
warning "Do not feed it to another boolean". The same cutters on a SOLID prism are clean: 1 cutter removes 1.01 m3, 18 remove 18.11 m3,
closed True manifold True, 0.8 s. So: CUT THE OPENINGS INTO THE SOLID, THEN SUBTRACT THE INNER VOLUME.
(solid - cutters) - inner = 9956 faces, 597.35 m3, closed True manifold True, 0 flipped edges, 1.8 s. (solid - inner) - cutters is the broken path.
Hand check on the solid: rounded square half 12.30, r 4.428, area 588.33 m2, linear 5 per cent taper -> 588.33*8*0.95083 = 4475.6 m3
against 4467.85 measured, 0.17 per cent low from sampling the corner arcs at 0.8 m.

KILLED HYPOTHESIS — "surface components = 1" as proof of windows. It does prove it (a pocket would leave outer and inner as two
components), but it does not prove the openings are the right size: a 0.012 m sliver row also gave a closed manifold shell. Both checks
are needed; neither alone is enough.

NEW FINDING — THE LOCAL NORMAL TILTS ON A TWISTED BODY. Tracking (local normal against the horizontal radial direction at that height)
is mean 12.24 deg, median 14.08 deg, worst 22.24 deg on drum 0. The cause is the twist shear: over one mesh band (0.727 m tall,
3.27 deg of azimuth) the surface moves 0.70 m sideways, so its normal leans. Openings cut orthonormal to the local normal are therefore
slanted by that much. The plumb alternative (opening axis = normal projected to horizontal) removes 18.19 m3 against 18.16 m3, i.e.
0.17 per cent more, and stays closed and manifold. So the tilt is a VISUAL orientation choice, not a volume difference, and the engine
should expose it rather than let the normal decide silently. `side_cos` does not fix this: it selects which faces, not which axis.

WHICH SECTIONS I CLOBBERED AND WHICH I RESTORED (asked for while it was fresh): in f5b4c4a I deleted twr pass 12, the skin1 rig-tilt
fix and THE FREEFORM PASSES; I restored all three in 57aee67. My own ARRAY-ON-FACE section was deleted by someone else's rebase and
is recovered verbatim earlier in this file. The pass 27/28/29 triplication is still in docs/LOG.md and may be the buildings agent's
loss, not mine.

## PLUMB IS THE DEFAULT; CELL SIZE AND THE BOOLEAN'S MEMORY WALL
Parent decision: plumb, not normal-following. `face_array(..., axis='plumb')` is now the default; `axis='normal'` keeps the old
behaviour and `axis='up'` is there for panels. The report gains an `axis` line stating how far the element's z sits from the surface
normal (mean and worst), and a `coverage` line stating how much of the row the band actually covers.

COVERAGE, DECLARED RATHER THAN ASSUMED: side_cos 0.90 covers 13.0 per cent of the row (11.51 m of 88.50 m around the base section), so
6.0 of the 46.1 columns that fit the whole section land on this face. That is the number nobody was reading before. The rest of the
section is another call.

CELL-SIZE CONTROL (parent's ask: does the openings result depend on the mesh). Same drum, two densities, both plumb:
| drum | volume 0.80 m / 0.60 m | apart | faces | openings | columns | closed | manifold |
|---|---|---|---|---|---|---|---|
| 0 | 585.28 / 585.62 m3 | 0.06% | 14470 / 20644 | 36 / 36 | 6 / 6 | True/True | True/True |
| 1 | 418.85 / 414.78 m3 | 0.97% | 13496 / 20434 | 36 / 42 | 6 / 7 | True/True | True/True |
| 2 | 276.68 / 276.65 m3 | 0.01% | 12094 / 16380 | 36 / 36 | 6 / 6 | True/True | True/True |
| 3 | 167.42 / 163.29 m3 | 2.47% |  7988 / 13066 | 24 / 30 | 4 / 5 | True/True | True/True |
Closed, manifold and one-surface-component hold at both densities on all four drums. Volume agrees to 0.06-2.47 per cent.

FINDING — THE OPENING COUNT IS MESH-DEPENDENT. Drums 1 and 3 gained 6 openings when the cell went from 0.80 to 0.60 m (36->42, 24->30).
Cause: n_cols='auto' takes the count from the measured length of the selected band (11.51 m at 0.80, 11.94 m at 0.60), and an integer
count flips when that length crosses a step boundary (5.76 -> 5.97 -> 7). The band length is a mesh artifact, not a declared dimension,
so the count inherits the mesh. Fix, not yet built: declare the face EXTENT in metres (how wide a band the openings should cover) and
derive the count from that, so the number the designer said is the number placed. Until then, treat n_cols='auto' counts as
mesh-dependent and quote the cell size with them.

FINDING — BOOL1'S MEMORY WALL, AND WHY BATCHING CUTTERS DOES NOT HELP. Peak RSS during one subtract, measured on one drum:
| operand A faces | peak MB, 1 cutter | peak MB, 36 cutters |
|---|---|---|
| 2784 | 394 | 394 |
| 4992 | 1073 | 1073 |
| 6048 | 1572 | not run |
| ~7800 (0.50 m cell) | killed, exit 137 | killed, exit 137 |
The peak depends on operand A alone: the same 4992-face operand peaks at 1073 MB whether it is cut by 1 cutter or by 36. Splitting the
cutters into four batches therefore changes nothing (tested at 0.50 m, killed in the first batch of 9). This box has 1770 MB, so a
subtract is capped at about 6000 input faces here; the 0.50 m tower cannot be built on it. Either subtract needs a spatial index or it
needs to be chunked on OPERAND A (split the solid into regions, cut, re-merge), not on the cutters.

PINNED FAILURE COMMITTED: tests/data/bool1_hollow_then_cut.npz (42 KB) plus scripts/repro_bool1_hollow_then_cut.py. Operand A is the
hollow shell (609.20 m3, 5104 faces), operand B is the 18 window cutters. Result: 8274.52 m3, closed False, manifold False, 18
non-manifold edges, 35 flipped edges, 134 boundary edges, 4.66 s, warning only. A subtract that returns more volume than it started
with should be refused, not warned about.

## FACE EXTENT: THE DECLARED WIDTH GIVES THE COUNT (built and proven)
`face_array(..., face_extent=12.0)` takes the column count from the DECLARED width, n = round(extent / column step), and reports both:
"declared extent 12.000 m -> 6 columns, placed step 1.919 m over a band 11.514 m wide ... the band is 0.486 m narrower than declared,
which side_cos sets". Proven against the count flip: at cell 0.80 m and at cell 0.60 m, extent 12.0 m gives 6 columns both times and
extent 16.0 m gives 8 both times, where n_cols='auto' gave 6 then 7. The count no longer moves with the mesh.

STILL OPEN — THE COVERAGE DENOMINATOR. Coverage is currently reported against the whole perimeter (13.0 per cent, 11.51 m of 88.50 m),
which includes the curved corners that cannot take a window; the honest denominator is the buildable flat face (15.74 m on the base
drum, so 11.51 m of it is about 73 per cent, 6 of 7.8 columns). My first attempt measures flat length as "segments within 5 deg of the
most side-aligned triangle's normal", which collapses to 2.26 m on a twisted body because the most side-aligned triangle is not on the
flat. The report line says so in words rather than printing a 510 per cent coverage that would read as a broken design. Fix: take the
reference normal as the modal normal of the row (histogram of triangle normals weighted by segment length), not the argmax.

## THE COVERAGE DENOMINATOR, FIXED: TURN RATE PER METRE, AND THE FLAT RUN THE BAND SITS ON
Three wrong instruments before the right one. Recorded because each was plausible:
1. ARGMAX REFERENCE NORMAL. Took the reference as the single most side-aligned triangle. On a twisted body that triangle is not on the
   flat face at all, so the flat length collapsed to 2.26 m and coverage printed 510 per cent. An argmax is a one-sample estimate of a
   population property.
2. MODAL NORMAL, 5 DEG WINDOW. Length-weighted mode is the right idea but the window is not: on this drum only 3.2 to 3.7 per cent of the
   row lies within 5 deg of ANY single normal, because the flat face's own normal turns with the twist. The window measures the twist.
3. PER-SEGMENT TURN RATE. Noise on a fine mesh: 0.78 m of "flat" at cell 0.80 and 34.6 m at cell 0.60, from the same geometry.
4. RIGHT INSTRUMENT, SHIPPED: turn rate over a fixed 1.0 m arc window, flat = no faster than 15 deg/m, and the denominator is the LONGEST
   CONTIGUOUS FLAT RUN on the row, not the total flat length (a four-sided plan has four flat faces, so summing them compares one face's
   band against all four). Measured on the base drum: the flat faces read 4.2 to 5.3 deg/m at the median, the corners 18.5 to 21.0 deg/m at
   the 90th percentile, so the threshold sits between the faceting noise and the curvature. The 4-9 deg/m floor on the flats is the
   alternating triangle normals of the faceted band, the same faceting the point renderer identified.
RESULT, stable across cell size: flat run 17.01 m at cell 0.80 and 16.86 m at 0.60; the band covers 68.2 and 70.9 per cent of it, i.e. 6 of
8.9 and 6 of 8.5 columns. Against the geometric flat of 15.74 m the same band is 73 per cent, so the run over-reads by about 1.2 m, 0.6 m
at each end where the corner has not yet exceeded 15 deg/m. Report both figures to anyone asking: 68-71 per cent of the measured run,
73 per cent of the geometric flat. Perimeter figure kept and labelled: 13.0 to 13.5 per cent of 88.50 m, which is the curved corners.
The report now prints the suggested face_extent (the flat run length) so the extent can be derived rather than eyeballed.

NEXT (parent's order): the four-view sheet of the tower with the openings and the verdict line on it; then the same control on the real
side and spacing when the buildings agent's numbers land.

## CORRECTION: THE BOOLEAN MEMORY WALL IS GONE (supersedes the limit stated above)
The 6000-face ceiling and the 1770 MB wall recorded earlier are SUPERSEDED and must not be quoted. The boolean agent landed a chunking
fix (bool1.inside's 3,000,000-pair batch, chunked at 250,000) and on HEAD f981ade the identical command that was killed at exit 137
above 1770 MB now runs:
  probe_bool1_capacity.py 0.5 20 1 -> solid 7360 faces, cut peak 393 MB, hollow peak 489 MB, 26866 faces, volume 585.57 m3,
  closed True manifold True, 2.5 s total.
That is roughly a 4x reduction in peak. My earlier 394 MB was measured at commit bac26d8, BEFORE the fix, on a 2784-face operand at cell
0.80 m - a different case on a different commit, so the two numbers were never the same measurement. The SHAPE of the finding stands
(peak set by operand A, batching cutters does not help); the constant does not.

## CAPABILITY, NOT A BLOCKER: SLAB THE TUBE
A tube segment (outer wall, inner wall reversed, annular cap at each end, no floor, no ceiling) is a valid solid, so it can be cut, and
splitting a hollow body into segments costs no material - unlike splitting the SOLID, which needs a floor and a ceiling at every boundary
and turned a 585.62 m3 drum into 1326.86 m3. Measured at cell 0.60 m, three segments: 77.74 / 63.51 / 72.06 m3, each closed True manifold
True, peak 130 MB against 1073 MB for the whole-drum cut, union 24516 faces 213.31 m3 closed True manifold True with no flipped or
boundary edges (B.merge welds the coincident annular ring, so the coincident-face class did not bite here).
KNOWN LIMITATION, exact: a tube has walls only, 240.55 m3 for the whole drum against 248 m3 by hand (perimeter 88.5 x wall 0.35 x height
8), while the hollow drum is 585.62 m3 because it also carries its own floor and roof slabs, 2 x inner area 557 m2 x 0.35 m = 390 m3. The
end disks are the fix; the naive version (annulus plus a disk) leaves every inner-ring edge with three faces, and the correct version needs
the floor built as a plug (outer outline at z0, inner outline at z0+WALL, inner wall between them) - not done yet. This is a capability for
later, NOT a blocker for tonight, because the boolean fix removed the need.

## PRECONDITION: A PLACEMENT SURFACE MUST BE SINGLE-SIDED
face_array on a closed SHELL places twice as many elements as on the solid: the inner wall on the far side faces the same direction as the
outer wall on the near side, so the far-face call selects it too. Measured on the tube: 24 windows per segment instead of 12. Always pass
the outer surface (or a plain prism of the same plan) to face_array, and report both counts when the surface is a shell. Same family as the
sub-cell and coincident-wall preconditions: a declared input that is silently the wrong surface.

## THE SINGLE-SIDED CHECK IS IN face_array (parent's precondition, verified both ways)
`face_array` now reports a `walls` entry first: the number of chains at each level of the placement surface.
  solid prism of the same plan: ok True, "single-sided: 1 chain at every level (3 rows)", 18 placements.
  tube with its inner wall reversed: ok False, "NOT single-sided: 2 chains at one level (max over 3 rows) ... the count should be 18,
  not 36", 36 placements.
So the doubling is now a reported failure with both numbers, not something to remember. A closed shell must be passed as its outer
surface only.

## ROW PLACEMENT MEASURED: THE TOP ROW CUTS THE PARAPET (0.72 m = 0.30 of a row cell)
Every drum, all four identical because the phase is the same: rows at z 1.58, 3.98, 6.38 = 0.198 / 0.498 / 0.798 of the drum height
(u_start 0.66 with a 2.40 m row step in an 8.00 m drum). The top opening edge sits 0.72 m below the overhang above, which is 0.30 of a
row cell. Under one cell is a notch in the parapet, not a window under a shelf: the sheet's top-left and bottom-left views show the rim
interrupted exactly there.
WHAT IT WOULD TAKE, arithmetic only: with the opening 1.80 m tall and one cell of parapet required (2.40 m), three rows fit only at a
row step of 1.56 m or less (first row 1.58, top row 1.58+2s, clearance 8.00 - (1.58+2s+0.90) >= 2.40 -> s <= 1.56). At the requested
2.40 m step, two rows clear by 3.12 m (1.3 cells) and the third cannot. So it is a design choice - two rows at 2.40 m, or three at
1.56 m - not a bug in the array.
The scene now prints this per drum, with the fraction of drum height and the clearance in metres and cells, so it cannot go unnoticed.

## TWO ROWS AT 2.40 m (parent's decision), AND THE OVERLAP ARITHMETIC THAT RULES OUT 1.56 m
Change made: ROWS = 2 in scenes/tower_openings.py, rows at z 1.58 and 3.98 = 0.198 and 0.498 of each drum's height, top opening edge
3.12 m below the overhang above = 1.30 row cells. The notch is gone from all four drums.
WHY NOT THREE ROWS AT 1.56 m, recorded so nobody re-derives it: a 1.80 m opening on a 1.56 m row step overlaps the row above by 0.24 m,
so three "rows" at that step are one tall opening with a waist. The step must exceed the opening plus a pier, so 2.40 m is already the
tightest step that gives separate rows. The real constraint is that a one-cell parapet (2.40 m) is too much to ask of an 8.00 m drum
carrying three rows; 0.72 m is what the geometry can spare, and that is 0.30 of a cell. Two rows at 2.40 m is the only version that
keeps the module: everything else on the tower (floor bands, terrace plates) lands on the 2.40 m grid, and a 1.56 m row step would be the
only thing off it.
ONE CAUSE, TWO SYMPTOMS: the shelf-shadow reading and the notched rim were both the row phase, not the setback. Two rows at 0.198 and
0.498 sit mid-drum, so both go away with the same change.
RESULT: 96 windows at cell 0.80 m (24 per drum, 2 rows x 6 columns on drums 0-2, 2 x 5 on drum 3), 88 at cell 0.50 m. Every drum closed
True manifold True one component. Merged 56264 faces 1471.64 m3 at 0.80 m, 70624 faces 1476.95 m3 at 0.50 m. Cell-size control still
holds: volumes 0.05 / 0.66 / 0.04 / 1.63 per cent apart, closed and manifold at both densities.

## THE SHEET: FOUR VIEWS, VERDICT BLOCK, AND A SCALE BAR THAT MEASURES BACK (scripts/tower_sheet.py)
`scripts/tower_sheet.py [step] [bands]` builds the tower by running the scene, renders az 0 / 45 / 90 / 180 at el 4-10 deg, and writes one
sheet with the verdict block and a scale bar. The bar is derived from the SAME camera transform surf_view.render uses (reproduced exactly:
camera at az/el, fpx = 0.5*H/tan(fov/2), ss=2) and then MEASURED BACK before the file is written: 5.00 m draws 46.0 px and 24.60 m draws
226.3 px through that transform at the model's centre depth, ratio 0.203252 against 5.00/24.60 = 0.203252, check PASS. If those disagree
the sheet does not ship. The verdict block prints H 32.00 m, W 29.30 m, D 29.30 m, the row placement per drum with its parapet in metres
and cells, the window count split near/far, and the merged face count and volume.

## THE TOWER SHEET NOW USES core/sheet1.py (parent's standing rule: one sheet function)
scripts/tower_sheet.py (my own fork) is deleted. scenes/tower_sheet.py supplies views, verdict and declared values to sheet1.make_sheet
and draws nothing. Four views az 0 / 45 / 90 / 180 at el 4-10 deg, each labelled with its own azimuth and elevation on its panel.
Run at cell 0.50 m: sheet scenes/renders/tower_sheet_p5_8a766b06.png, 13.28 px per metre, verdict line: closest approach 1.97 m = 3.93
cells, closed and manifold on every drum. Foldbacks and creases are printed as "not measured" (not run here), not as a pass.
Known gap: sheet1's panels are orthographic via its own rasteriser, so the old perspective scale-bar check does not apply; sheet1's bar
is its own. The scale bar self-check I built is retired with the fork, and I have not re-measured sheet1's bar against 24.60 m yet.

## sheet1 FIXES FROM THE TOWER SHEET (extended sheet1, no fork)
1. Verdict-line lengths no longer use %g: "1.97e+03 mm" now prints "1.97 m" (m from 1 m up, mm below, never an exponent); same helper on
   the h and cell values and the crease h.
2. A missing check puts "PARTIAL, not verified: <names> not measured" first on the line. The per-check "not measured" words remain.
3. Margin and scale bar measured on the tower sheet: see the numbers in the report; the bar is its own measure, 10 m.

## sheet1 FRAME AND VERDICT, RECORDED
Frame: each panel is 0.90 of the largest projected extent over all views, i.e. a 5 per cent minimum margin per side, fixed in code
(sheet1.make_sheet scale = 0.90 * cell / big). Measured on the tower sheet (520 px panels): tightest side 5.8 to 7.5 per cent, none at
the edge. Bar: 133 px for 10 m at 13.28 px/m = 10.02 m; the 29.3 m real base extent (the twist sweeps the corners out past the 24.60 m
plan width) measures 388 px against 389 expected, 0.3 per cent. Check the bar against 29.3 m, not 24.60 m.
Verdict: a missing check gives "PARTIAL, not verified: <names>" and the not-measured words are no longer repeated after it.
STILL OPEN on the tower: foldbacks and creases not run (so PARTIAL), end disks (plug version), real-numbers control.

## sheet1 bar RE-MEASURED on current main (commit 7a0e529, after the fork was deleted and sheet1 4fef6fc landed)
File: scenes/renders/tower_sheet_p5_4e37edc1.png (1040 px wide, 13.28 px/m printed). Footer bar 10 m: 133 px = 10.02 m. Panel az 0 silhouette
width: 390 px = 29.37 m, against 29.3 m real base extent (389.1 px): ratio 1.0023. Against 24.60 m the ratio would be 1.19, so the
24.60 m comparison does NOT apply: the twist sweeps the corners out to 29.3 m, and the sheet's own caption says x 29.3 y 29.3 z 32 m.
The earlier "24.60 m = 226.3 px, ratio 0.203252" line belonged to the retired fork and is withdrawn. Current check is against 29.3 m.

## tower: creases and foldbacks REFUSED, and why (commit follows this entry)
formcheck1.creases refuses the merged tower: "0 boundary edges, 2 non-manifold edges, 1 of 1 components not closed", so fold-back and crease
numbers are NOT produced and the verdict stays PARTIAL. The two edges, each shared by 4 faces, 70600 faces / 35140 vertices at cell 0.50 m:
  (0.075, 5.752, 24.779) to (2.177, -4.865, 24.779), 10.82 m long   (z 24.78 is in the third drum)
  (-12.185, -1.225, 3.789) to (12.416, 0.717, 4.211), 24.68 m long  (z about 4 is in the first drum)
Both are single long triangle edges, so they come from cap triangulation meeting in the boolean merge, not from the openings.
The scene's per-drum check says closed and manifold on every drum; the MERGED body is not. The verdict string now says both.
Not repaired here: the fix belongs in bool1 (the same family as tests/data/bool1_hollow_then_cut.npz). The sheet file name is unchanged
because the mesh hash is unchanged; only the verdict text on it changed.

## CORRECTION: the two 4-way edge coordinates I reported at 4:24 PM were WRONG (index bug in my probe), and what the right ones show
I indexed formcheck1's half-edge array with a unique-edge id and printed vertices of the unwelded mesh, so the two "10.82 m / 24.68 m" edges
(z 24.78 and z 3.8 to 4.2) do not exist and the "cap triangulation" reading built on them is WITHDRAWN. Fixed in scripts/probe_merge_4way_edges.py.
Right ones (merged tower, cell 0.50 m, 70600 faces; mesh saved as tests/data/tower_merged_V.npy / _F.npy):
  edge A (6.002 -7.997 12.273)-(6.225 -8.154 12.026), 0.30 m, faces 40542 42029 42030 42031
  edge B (6.225 -8.154 12.026)-(6.253 -8.173 12.110), 0.09 m, faces 31377 33417 42030 42031
Both at z about 12.1, in drum 2 (z 8 to 16), on the wall at about (6.2, -8.1), not at a drum boundary. All six distinct faces share one plane
(normal 0.574 0.819 0). Partners: 42030 and 42031 are a coincident pair with OPPOSITE normals (same centroid, 0.0156 m2 each), i.e. a doubled
sheet. The other four faces (areas 0.0007 to 0.0635 m2) have NO coincident partner: coplanar slivers, not duplicates.
self_intersection_report: FAIL, 0 crossing pairs, 10 duplicate faces. coincident_triangles: 10.

## 4-way edges: both counts are right, they measure different things (pinned mesh tests/data/tower_merged_*.npy, commit below)
bool1.check on the stored arrays: 0 non-manifold, 0 boundary, 35140 vertices. formcheck1.Mesh welds first: 35066 vertices (74 merged), 2 non-manifold
edges, 0 boundary; bool1.check on those welded arrays also gives 2. So the 4-way edges are not an indexing artefact: they appear when the weld joins
the distinct vertices of the doubled sheet (faces 42030/42031) with their neighbours. Unwelded the mesh is manifold; welded it is not. The tower's
verdict says "MERGED body NOT manifold (formcheck1, after weld)" and stays PARTIAL on foldbacks and creases because formcheck1 refuses a welded mesh with them.
## Cutter-offset hypothesis TESTED on drum 2 (scripts/probe_drum_cutter_offset.py 1 0.5 DS...), not confirmed
Cutters shifted along their depth axis by ds, duplicate faces after the openings / after the hollow:
  ds  0.000: 0 / 2     ds +0.050: 2 / 2     ds -0.050: 0 / 2     ds +0.200: 2 / 4
At ds 0 the duplicates are NOT there after the openings are cut (0) and appear at the hollowing subtract (2). Shifting the cutters did not remove them
at either sign. So the cutter plane is not the cause on this drum; the hollow step is where they enter.

## End disks: layout1.tube_segment(O, I, lo, hi), 'open' or 'plug' ends
Hand cases (core/test_tube_segment.py, all pass): 10 x 10 outer, 8 x 8 inner, 6 m: open/open 216, plug/plug 344, plug/open 280, open/plug 280, split at
z=3 gives 172 + 108 = 280. Real drum 0 (twisted, tapered, cell 0.50 m, scripts/test_drum_plug_volume.py): plug/plug 610.566 m3 against outer prism 4472.486
minus cavity prism 3861.920 = 610.566, closed and manifold, 13984 faces. A fan on the outer ring only would add the cavity back as a solid disk; the plug
fans the inner ring too (facing into the cavity). The earlier "240.55 vs 585.62" tube-slab loss is the floor and roof this closes. Not yet run with the window cutters.

## Duplicates in the hollowed drum: control, sweeps and location (drum 2 = k 1, cell 0.50 m; scripts/probe_hollow_control.py, probe_hollow_offset.py, probe_hollow_where.py)
Note on the end-disk volume check above: it compares two representations built from the same ring stacks (mesh against prisms), so it shows the mesh does what
the rings say. It is not a check that the rings are the drum that was drawn.
CONTROL, no windows (solid minus inner prism, which is a closed hollow with floor and roof): 0 duplicates, 0 non-manifold, 0 boundary at inner rows 8, 18 and 30.
WITH windows: 0 after the openings; at the hollow, 0 / 2 / 4 duplicates at inner rows 8 / 18 / 30. So it takes the windowed body: an interaction, not the hollow alone.
Hollow shifts (counted after the hollow): inset +0.05 -> 2, -0.05 -> 4, +0.20 -> 2; z-shift +0.05 -> 2, -0.05 -> 2, +0.20 -> 4. No shift reaches 0. Inner ring count does (8 rows -> 0).
Plan step 0.50 / 0.47 / 0.53 / 0.60 / 0.80: duplicates after the hollow 2 / 4 / 2 / 6 / 2. Not a one-cell-size accident.
LOCATION (rows 18): duplicates at (6.160, -8.108, 12.136), the same point the pinned tower mesh gave. In window 9's own frame that is width +0.550 = exactly the half width 0.55,
height -0.152, depth -0.103: ON THE WINDOW'S SIDE REVEAL PLANE, inside the wall. The inner ring z levels are 11.785 and 12.215, so it is between rows, not on one.
Not found: why the inner prism's triangulation puts a face against the reveal plane only at some ring counts. Open.
Pair type: the boolean agent says the pair is a zero-thickness fold (shared edge, different third vertex), not a doubled sheet; I did not verify that myself.

## Wall thickness of the drum shell, measured (scripts/probe_wall_thickness.py K STEP; cell 0.50 m, declared wall 0.350 m)
The inner shell is NOT a scaled polygon: drum_plan(k, inset) is plan_u(half - inset, r - inset), the outline offset by `inset` (a rounded square with the half-width and
the corner radius both reduced), then tapered and turned by the same prism() as the outer. Horizontal distance from every inner vertex to the outer outline, drum 2 (k 1):
  z 8.35: 0.3415 to 0.3492 (mean 0.3476)   z 12.00: 0.3337 to 0.3413   z 15.65: 0.3259 to 0.3333
  drum 1: z 0.35: 0.3423 to 0.3492   z 4.00: 0.3345 to 0.3412
So within one ring the wall varies by 0.007 m (2 per cent), against the inner points sitting 9.3 to 12.4 m from the centroid. A scaled polygon would vary by that ratio (about 25 per cent).
Across height it falls from 0.349 to 0.326 m: that is the 5 per cent taper shrinking both outlines, so the wall at the top is 0.95 of declared. Both are real numbers the sheet's declared block does not carry.

## OPEN: fold in the windowed hollow, mechanism not understood (stopped by main's call, 4:35 PM)
Script: scripts/probe_drum_cutter_offset.py 1 0.5 0 (drum 2, cell 0.50 m). Counts: windows alone 0 duplicates; hollow alone 0 (inner rows 8, 18, 30);
windowed hollow 0 / 2 / 4 at inner rows 8 / 18 / 30. Located at width +0.550 (= half-width) in the window's frame, between inner rings. bool1 names it a fold ("move it"),
not droppable. No shift of the hollow or the cutters removes it. Why the triangulation lands a face in the jamb plane at some ring counts is not known.
## Wall order of operations FIXED in scenes/tower_openings.py: inner_prism(k, wall, nv), taper first, then offset in the tapered frame
Before (offset the plan, then taper): wall 0.349 m at a drum's base falling to 0.326 m at its top (drum 2), a 6 per cent loss that is the taper's own ratio.
After (drum 2, scripts/probe_wall_thickness.py): 0.3423 to 0.3500 at z 8.35, 0.3425 to 0.3500 at z 12.00, 0.3459 to 0.3510 at z 15.65: no trend with height.
Across all four drums on the sheet: wall measured 0.337 to 0.358 m (declared 0.350), so the remaining spread is outline faceting at cell 0.50 m (about 3 per cent), not height.
Merged volume 1476.95 -> 1495.10 m3 (thicker upper wall). Sheet p5 hash 9dd6883b now prints "wall, declared 0.35" and "wall, measured".
Correction of my own sheet: the verdict hard-coded "0 crossing pairs, 0 duplicate faces". It now runs B.self_intersection_report on the merged body: 0 crossing, 2 duplicate faces, FAIL.
formcheck1 after weld: 8 non-manifold edges (was 2 before the wall change; the stored mesh is manifold either way). Foldbacks and creases are still not run, so still PARTIAL.
slab1 pad defect (main, 4:35 PM): none of my probes use slab1, so no number here is affected.

## A VERDICT LINE MUST BE COMPUTED FROM THE OBJECT IT NAMES (own entry)
The tower verdict printed "0 crossing pairs, 0 duplicate faces" from literals in scenes/tower_sheet.py (n_crossing_pairs=0, n_duplicate_faces=0). Nothing measured them. It printed a PASS for an
object that has 2 duplicate faces. The call that replaces it, scenes/tower_sheet.py:
    _si = B.self_intersection_report(body)          # body is the MERGED mesh
    self_intersection=dict(verdict=('FAIL: ' if _si['verdict'] != 'PASS' else '') + ..., n_crossing_pairs=_si['n_crossing_pairs'], n_duplicate_faces=_si['n_duplicate_faces'])
Result on the merged tower: FAIL, 0 crossing pairs, 2 duplicate faces.
AUDIT of every other literal feeding a verdict string (grep over scenes/, scripts/, sheet1, layout1, surfpat1, constrain1, vary1, nest1):
  - n_crossing_pairs= / n_duplicate_faces= literals: none left (scripts/stair_rail_pass.py:131 is a computed PASS/FAIL).
  - scenes/tower_sheet.py h_m=STEP (twice, resolution floor and creases): FOUND ASSUMED. It said the mesh edge h equals the cell. Now h_m = median edge length of the merged mesh, measured:
    473.8 mm against the 500 mm cell, so the verdict now reads "h 473.8 mm, cell 500.0 mm".
  - closed/manifold per drum: computed from rows (B.check per drum). ok flag of the resolution floor: computed (closest >= 1.5 x cell). pass_no='p5' is a label, not a claim.
## Non-manifold edges after the weld went 2 -> 8 with the wall change: NOT a regression
The tower was already FAIL on this before (2 edges after weld, stored mesh manifold). The wall change moved the cavity surface and the fold moved with it; the weld law (welding joins the two sheets
a fold keeps apart) applies at either count. Do not read 2 -> 8 as the wall change breaking a passing case.
## core/depth1.py: opening_depths(V, F, mats, size, grid=(5,5), jamb=0.3, thru=0.9), depth_verdict(res, declared)  (hole or niche)
Method: rays along the normal through the whole line (Moller-Trumbore). Two jamb rays 0.3 m beside the mouth give the outer surface position and the local wall (solid run from the outer surface to the
next crossing). A 5 x 5 grid of rays across the mouth gives the void run: from the outer surface plane to the first solid going inward. depth = min(void run, wall): a hole that gets through is as deep as the
wall, not as deep as the room behind it. class: niche if median void run < 0.9 x wall, through otherwise, blocked if the mouth rays start inside solid.
Hand cases (core/test_depth1.py, all pass): 0.10 m niche in a 0.35 m wall -> 0.1000, ratio 0.2857, niche; hole through a plate -> 0.35, through, 25 of 25 rays leave; hole into a 9.3 m room -> depth 0.35, void run 9.65;
moving the frame 0.2 m either way along the normal gives the same 0.100 (the jamb sets the surface, not the frame).
Departure from the spec as written: the spec says depth = median void run. For a hole into a room that is the room (9.65 m), so I report min(void run, wall) and keep the void run beside it.
TOWER (merged, cell 0.50 m, 88 openings, 20 s): "opening depth, declared 0.350 m; measured 0.349 m, range 0.346 to 0.372, over 88 openings; 88 through, 0 niche, 0 blocked; local wall 0.349 m (range 0.346 to 0.372); 1174 rays left the building".
Per drum: 0 measured 0.347 (24 through), 1: 0.350, 2: 0.350 (range to 0.370), 3: 0.358 (16 through, range 0.350 to 0.372). "Declared 0.350" there is the wall, not an opening depth: no opening depth is declared; a through-opening is the wall by definition.
1174 of 2200 mouth rays never meet solid again: the line runs through the room and out of a far-wall window. Those rays need narrowing if a far-side void run is wanted; they do not change the depth, which comes from the jamb.
The spread 0.346 to 0.372 is the wall measured ALONG THE LEAN of the normal (axis plumb, up to 24 deg off the surface normal), not a thicker wall.
Qualifier on the last line above: the lean explanation of the 0.346 to 0.372 spread is my reading and is NOT tested (a line 24 deg off the wall normal would read 0.35 / cos 24 = 0.383, larger than the 0.372 seen; outline faceting is the other candidate). Treat the cause as open.

## Lean test on the 88 openings (core/depth1.py now returns lean_deg and wall_normal; scenes/tower_sheet.py prints the test) and what it says about the wall
lean = angle between the opening's axis and the surface normal at the jamb (mean of two jamb triangles; single-triangle normals, so faceting noise is in it). wall_normal = wall along the axis x cos(lean).
 all 88: lean 1.7 to 22.7 deg (median 13.0); wall along the axis 0.346 to 0.372; wall x cos(lean) 0.322 to 0.361 (median 0.344); correlation of wall with 1/cos(lean) 0.261
 drum 0: lean 3.5 to 22.7, axis 0.346 to 0.349, x cos 0.322 to 0.348    drum 1: 2.7 to 21.4, 0.349 to 0.359, 0.325 to 0.350
 drum 2: 1.7 to 21.4, 0.349 to 0.370, 0.336 to 0.355                    drum 3: 3.4 to 16.3, 0.350 to 0.372, 0.347 to 0.361
RESULT: the hypothesis "the 0.346 to 0.372 spread is the lean, t / cos" is NOT supported. On drum 0 the lean runs 3.5 to 22.7 deg and the wall along the axis stays 0.346 to 0.349: it does not follow 1/cos (correlation 0.26).
Reason: inner_prism offsets the outline in the HORIZONTAL plane, so a horizontal axis measures the declared 0.350 whatever the lean. The lean shows up in the other measure: the true thickness along the surface
normal is 0.350 x cos(tilt), 0.322 to 0.361 m (median 0.344), up to 8 per cent thin where the twisting surface tilts 22 deg. Same triangle as t / cos(theta), opposite direction:
  measured along a direction that is not the normal:  t / cos(theta)     declared along a horizontal on a tilted surface:  t x cos(tilt)
A wall's true thickness is its normal thickness. This tower's declared 0.350 m is a HORIZONTAL wall, not a normal one; "wall 0.35" on the sheet should say horizontal. Whether the wall should be a normal offset is a design question for the owner of the object, not changed here.
The 0.358 to 0.372 end of the axis spread (drum 3, 16 openings, lean up to 16.3 deg) is not explained by this; its cause is open. Normal estimates are single-triangle, so the 0.32 and 0.36 ends carry faceting noise of the order of 0.01.
Floors: this scene's rings are horizontal by construction (z constant per ring) and its rows sit at z = base + 0.66 x 2.40 and + 3.06 x ... exact multiples (rows at 9.584 and 11.984 on drum 2), not snapped to samples; the buildings builder's frame and surface_point faults do not exist here.

## JAMBS SPLIT, NORMAL WALL, TERRACE PLANE FITS (cell 0.50 m; scripts/probe_jamb_split.py, probe_mode_duplicates.py; sheet p5 hash ab2ec2ec)
WORDS: from here every wall number says "horizontal" (distance in a plan section) or "normal" (distance to the outer surface), or "along the opening axis". Every wall figure above this line in this log is HORIZONTAL unless it says otherwise.
JAMB SPLIT, drum 3 alone (16 openings), horizontal-wall build: left jamb 0.349 to 0.369, right jamb 0.349 to 0.369, |L-R| max 0.019, median 0.009. The worst four openings (7, 12 near the top row; 0, 11) read 0.350 on one jamb and 0.367 to 0.369 on the other, mirror pairs (near/far). So the 0.358 to 0.372 end is ONE JAMB of an opening reading 0.017 to 0.019 thicker than the other jamb of the same opening: a one-sided local reading, not the wall. Cause of the one-sidedness not isolated (the surface tilts the opposite way at the two jambs; not tested).
LAW TEST, normal wall (default now): along the axis 0.350 to 0.378 (median 0.360); along the normal 0.346 to 0.353 (median 0.351); correlation of the axis wall with 1/cos(lean) 0.987 (it was 0.261 with the horizontal wall). So with a normal-offset wall the lean explains the axis reading, t / cos, as predicted.
WALL, NORMAL BUILD, all drums: normal 0.340 to 0.351 (declared 0.350); horizontal 0.348 to 0.421 (drum 0 0.349 to 0.421, drum 1 to 0.398, drum 2 to 0.379, drum 3 to 0.365). The horizontal wall is thicker where the surface tilts, up to 20 per cent, as it must be.
TERRACE RING PLANE FIT (top ring of each drum, vertices of the merged body at z = 8, 16, 24, 32, SVD): tilt 0.000 deg, z spread 0.000000 m, residual median / p90 / max 0.000000 m at 338 / 274 / 210 / 89 vertices. Planar and level, by construction. Any sloped look on a side view at el 4 deg is the 36 deg twist per drum seen edge-on.
CAUTION, not hidden: duplicate faces on the merged tower went from 2 (horizontal wall) to 26 (normal wall), and non-manifold edges after the weld 8 -> 2. The per-drum sweep over inner rows 8 / 18 / 30 shows the count wanders 0 to 13 with either mode (drum 0: horizontal 2/4/8, normal 6/8/13; drum 1: 0/4/4 and 6/8/0; drum 2: 2/2/2 and 0/6/2; drum 3: 0/0/0 and 0/0/4). It is the open fold item (named by bool1, cause not isolated), not a result of the normal offset as such; but the sheet-of-record number is 26 FAIL.
(The earlier drum-2 sweep, 0/2/4, used the old inner shell built with plan_u + prism; inner_prism now builds rings from the outer ring points, so those counts do not carry over.)

## JAMBS ON THEIR OWN NORMAL, THE SPLIT VERDICT, AND THE MODULE RULE (4 Dec, evening)

### The jamb asymmetry was mostly the frame, and the parent's hypothesis holds
Measured each jamb along ITS OWN normal instead of both along the opening axis, over all 88 openings on the normal build:
along the axis L 0.349 to 0.386, R 0.349 to 0.386, |L-R| max 0.018, median 0.008; along each jamb's own normal L and R 0.343 to
0.353, |L-R| max 0.008, median 0.002; corr(wall, 1/cos(lean_j)) 0.974; jamb lean 0.0 to 25.5 deg, |aL-aR| max 11.9, median 6.0.
The asymmetry collapses (max 0.018 to 0.008, median 0.008 to 0.002) when each jamb is measured in its own frame, so most of the
0.358 to 0.372 spread was two jambs read in one frame, not geometry. The residual 0.008 is at the faceting noise level (~0.01).
`depth1.opening_depths` now returns `jamb_lean` per jamb so this is recomputable, and `core/test_depth1.py` still passes.

### The verdict line was two quantities in one sentence
"SELF-INTERSECTION FAIL ... (0 crossing pairs, 26 duplicate faces)" reads as a self-intersection when the crossing count is zero.
`sheet1.verdict_line` now takes an optional `dup_verdict` and prints two sentences: "SELF-INTERSECTION PASS (0 crossing pairs; ...)"
and "DUPLICATE GEOMETRY FAIL (26 faces; ...)". Without the key the old form is unchanged, so the toolbox builder's other callers
are unaffected. Two pins in `core/test_sheet1.py`. The tower sheet now reads: PARTIAL, not verified: FOLDBACKS, CREASES |
RESOLUTION floor ... | SELF-INTERSECTION PASS (0 crossing pairs; closed and manifold on every drum; the WELDED merged body has 2
non-manifold edges) | DUPLICATE GEOMETRY FAIL (26 faces; open fold item, the count moves 0 to 13 per drum with the inner ring
count) | opening depth ... | wall built as a normal offset, because a correct measurement outranks a lower count of a defect that
moves around anyway (sweep: 0 to 13 duplicates either way).

### The sheet of record's wall, in words that name the frame
Kept the NORMAL wall. The sheet carries the reason as its own passthrough line (`reason_line`, a second optional string after
`opening_line`, absent by default). The wall numbers on that sheet: along the surface normal 0.351 m median, range 0.346 to 0.353,
against 0.350 declared; opening depth 0.360 m along the opening axis, which is 0.351/cos(lean) and is NOT a wall measurement.
The declared block also prints wall_range's normal figure (0.340 to 0.351), which samples the radial step at the ring vertices
between rings; the depth1 figure is the one to stand behind because it is measured at the openings.

### "Tonal 154 of 255" is off the panel
It was the whole-subject grey-level range of the shading: how much of the 0 to 255 range the lighting spans on that render. A figure
about the picture, not the object, and nothing a reader of a building sheet can act on. `make_sheet` now prints NO caption when the
caller declared no surface; the per-surface caption stays where a surface IS declared, because there the surface's range against the
view's is a real finding (the panel that banded read 26 of 255 against a view of 137). One pin removed with it.

### The duplicate sweep, and the 26 against the 22
The sweep varies the INNER RING COUNT of the hollow: 8, 18 and 30 rows around the ring at fixed wall thickness, in both wall modes,
6 configurations per drum. It does not vary the plan cell or the module. The sheet of record is inner ring 18 (plan ring 20), normal
wall, plan cell 0.50 m, which IS inside the sweep. `scripts/probe_dup_per_drum.py` at that configuration: drum 0 8, drum 1 8,
drum 2 6, drum 3 0 duplicates = 22; the MERGED body reads 26. All 26 located by coordinate (z 1.16-4.16, 8.75-12.15, 17.26-18.14):
none at a drum boundary (z 8, 16, 24), so the extra 4 are not made at the seams. They appear because the detector's tolerance is
2 per cent of the TESTED MESH'S OWN median edge, and the merged mesh's median edge differs from each drum's, so 2 more faces in
drum 0 and 2 more in drum 1 fall inside it. A relative tolerance makes the instrument's threshold a function of what it measures:
22 duplicates are real and 4 are the tolerance, and a count taken across populations of different scale is not comparable. The
catalogue line carries that, not 26 and 22 side by side unexplained.

### ring_module: the count and the pitch once around a closed ring
`core/layout1.py: ring_module(perimeter, width, pier, module=None, tol=0.02)` returns n, module, dev, seam_pier, mode, nominal and
residue_at_nominal. n is the LARGEST count whose seam pier (P + pier - n*module) is still non-negative at the nominal module, not
floor(P/module); then module = P/n so the seam pier equals the normal pier exactly; if that module deviates more than tol (2 per cent)
the drum takes the constant-module mode and the seam pier carries the residue. `core/test_ring_module.py` 10 of 10 pass, including
the buildings builder's four twr1 drums: P 122.605 / 106.200 / 90.377 / 74.125 at width 2.40, pier 0.60, module 3.00 gives n 41 / 35
/ 30 / 24, modules 2.9904 / 3.0343 / 3.0126 / 3.0000, seam piers 0.600 / 0.600 / 0.600 / 2.725, the last constant. n, mode and seam
pier match its rows exactly; modules differ by at most 0.001 m from the P values fed in. floor(P/module) would have said 40 on drum 1.

### My tower study is NOT twr1, and the export fix cannot move it
`scenes/tower_openings.py` imports surfpat1, layout1, bool1 and surf_view only: no twr1, no R_KEYS, no export. Its plan comes from
its own W0 12.3, SETBACK 2.20, CR 0.18, DRUM_H 8.0, 4 drums. Its four perimeters at the 0.50 m plan step are 90.783, 74.541,
58.295, 42.050 m against twr1's 122.605, 106.200, 90.377, 74.125 m: one setback smaller, and 32 m tall against 120 m. So a
re-render of ab2ec2ec reproduces the same mesh and the same hash, and the buildings builder's radius fix does not reach this sheet.
Under the module rule at its own openings (width 1.10, pier 0.90, module 2.00) my drums come out n 45 / 37 / 29 / 21 = 132 design
openings, every drum stretched (dev +0.87 / +0.73 / +0.51 / +0.12 per cent), every seam pier 0.900.

### NEXT (state for the next run)
1. Wire ring_module into the PLACEMENTS in `scenes/tower_openings.py`: per drum, n and module from the rule at that drum's perimeter,
   so the geometry changes and the sheet gets a new hash. Until then the sheet's 88 cutter placements stand as placements, not openings.
2. Print the placements line as "88 placements through on 2 faces per drum of N design openings, 0 niche", N from this builder.
3. The phase (where the seam pier falls relative to the two cut faces) is NOT yet controlled: face_array distributes columns across a
   face and has no column-phase input. Say so on the sheet until the ring positions drive the cutters directly.

### The module rule is in the builder, and the sheet of record is b0f772ff
`scenes/tower_openings.py` now computes each drum's perimeter at the plan step and calls `layout1.ring_module(P, OPEN[0], SPACING[1] -
OPEN[0], SPACING[1])`; the rule's MODULE is what reaches the cutters as the column pitch, so the rule drives the geometry and not only a
report line. On this study: drum 0 P 90.783 n 45 module 2.0174 (+0.87%) seam 0.900 stretched (residue at nominal 1.683); drum 1
P 74.541 n 37 module 2.0146 (+0.73%) seam 0.900 (1.441); drum 2 P 58.295 n 29 module 2.0102 (+0.51%) seam 0.900 (1.195); drum 3
P 42.050 n 21 module 2.0024 (+0.12%) seam 0.900 (0.950). Design openings 45+37+29+21 = 132 at the study's own width 1.10 and pier 0.90;
every drum stretched, no drum over the 2 per cent tolerance. Placements stay 88 (12+12, 12+12, 12+12, 8+8 on two faces per drum), so the
placements line reads "88 placements through on 2 faces per drum of 132 design openings, 0 niche" - `depth1.depth_verdict` now takes
`noun` and `design` so the sheet says placements and never openings for a cutter count.
The re-issued sheet is scenes/renders/tower_sheet_p5_b0f772ff.png, a NEW hash because the pitch moved the cutters. Merged volume is
unchanged at 1515.80 m3; the WELDED merged body now has 6 non-manifold edges (it was 2) and the stored per-drum meshes are still closed
and manifold (0), so the extra edges are at the weld, not in the drums. The verdict stays PARTIAL for FOLDBACKS and CREASES.
NOT controlled yet: the PHASE. `surfpat1.face_array` distributes columns across a face and has no column-phase input, so where the seam
pier falls relative to the two cut faces is not set by the rule; the count and the pitch are.

### Two wall numbers on one sheet, labelled as two
The declared block printed "wall, measured normal 0.340 to 0.351" beside a depth line saying "along the surface normal 0.351 (range
0.346 to 0.353)" with nothing to say they were different samples. They are: wall_range measures the RADIAL STEP AT THE RING VERTICES
between rings, depth1 measures the wall AT THE OPENINGS along each opening's own normal. The rows now read "wall, radial step at ring
vertices (normal) 0.340 to 0.351" and "wall, at the openings (normal, depth1) 0.351 (range 0.346 to 0.353)", and the depth1 figure is the
one to stand behind: it is the wall where the wall matters, and 0.340 against a declared 0.350 reads as a thin wall that was never measured.

### The welded body's non-manifold count moves with the PITCH at a fixed column count
`scripts/probe_pitch_vs_phase.py` varies the column pitch with everything else held (same grid origin, same cutter width, same hollow), on the
merged welded body:
  module 1.9500: columns per face (6,6) (7,7) (6,6) (5,5) = 48 | welded non-manifold edges 6 | duplicate faces 18 | crossing 0
  module 2.0000: (6,6) (6,6) (6,6) (4,4) = 44 | 2 | 26 | 0
  module 2.0174: (6,6) (6,6) (6,6) (4,4) = 44 | 4 | 24 | 0
The last two rows are the discriminating case: the COLUMN COUNT is identical (44) and the pitch differs by 0.87 per cent, and the non-manifold
count is 2 against 4. So the count is a function of where the columns LAND, not of how many there are - the phase, driven by the pitch. The
sheet of record reads 6 because each drum takes its OWN module (2.0174 / 2.0146 / 2.0102 / 2.0024) rather than one module for all four.
The phase cannot be held fixed as an input because `surfpat1.face_array` has no column-phase parameter: it distributes columns across a face.
So half the parent's test is done (pitch at fixed count) and the other half (phase at fixed pitch) needs the phase to become an input first.
NEXT: place the cutters from the ring positions in `scenes/tower_openings.py` instead of letting face_array distribute them per face - that makes
the phase explicit and printable, the count reproducible, and retires the caveat line.

### The ring's own positions, and what they say about the 88
`scripts/probe_ring_phase.py` computes where the module rule's openings actually fall: arc length from the plan's seam (the front centre,
azimuth 0), the first opening after the seam pier, then one every module. Drum 0: perimeter 90.783, n 45, module 2.0174, seam pier 0.900;
centres 1.450, 3.467, 5.485, 7.502, 9.520, 11.537 (gaps all 2.0174); the first centre sits at (1.450, -12.300) with outward normal
(0, -1), which is the front face. Counts on the two faces the builder cuts:
  drum 0 n 45: flat runs (|ny| > 0.99) 16, within side_cos 0.90 20
  drum 1 n 37: 14 / 16      drum 2 n 29: 11 / 13      drum 3 n 21: 8 / 9
  totals: design 132, flat-run placements 49, side_cos placements 58
So the ring says 58 placements where the per-face grid cuts 88. The reason is not the rule: `surfpat1.face_array` takes the patch the
side_cos criterion selects (~24 m of plan on this drum, corners included) and then derives its OWN column pitch from that patch length, so
its columns are not the ring's columns and its pitch is not the ring's module. Wiring the ring in therefore changes the picture (88 to 58,
or 49 if only the flat runs are cut) as well as the phase, and the sheet's placements line changes with it. That is the decision to take
before the wiring, not after: which of the ring's openings the builder cuts - every one within side_cos of the two directions (58), or the
flat runs alone (49) - because that is what the picture will show.

### The phase is a position now, so the caveat came off and the sheet is a single-process build again
The caveat line ("column phase is not set by the rule ...") was stale the moment the cutters moved to the ring: it described the pass before.
It is gone, and the declared block carries the phase as a fact instead: "column phase: the ring's own: first opening one seam pier past the plan
seam, then one every module". The cache line was only ever in the log, never on the sheet, so the sheet claimed a provenance it did not print;
the fix is to make the cache unnecessary rather than to print it. The p2 preview renders are now gated behind TS_P2_OFF, and with them out of the
way the whole scene runs in ONE process in 98 s: build 42 s, analysis, four panels, sheet. `scenes/renders/tower_sheet_p5_f2a4ea06.png` was
rebuilt that way, so its numbers and its picture are the same run.
FIRST TWO POINTS OF THE PHASE SWEEP AT A FIXED MODULE (`scripts/probe_phase_sweep.py`, phase as a fraction of the module):
  phase 0.00: welded non-manifold 1 | duplicate faces 6 | crossing 0 | 82,088 faces  (42 s)
  phase 0.50: welded non-manifold 4 | duplicate faces 10 | crossing 0 | 82,054 faces  (48 s)
So the count does move with the phase at a fixed module, and it is not 0 at either of these two. OPEN DISCREPANCY: the probe reads 1 at phase
0.00 where the sheet reads 2, on what should be the same configuration - to be resolved before the sweep is quoted as a table.

### The 1-against-2 was two subjects, not two numbers
`scripts/probe_phase_sweep.py scene` calls the SCENE'S OWN `build(0.50, 20, 'plumb')` and reads the welded merged body exactly as the sheet does:
welded non-manifold 2, duplicate faces 12, 82,102 faces, 116 placements - the sheet's numbers, reproduced from the sheet's own code path. The
sweep's re-implementation of that path reads 1 non-manifold, 6 duplicates and 82,088 faces on the same nominal configuration: 14 faces fewer,
so it is a different body, and its phase numbers describe that body and not the sheet's. A shared name is not a shared object - the lesson of
tonight, twice. FIX: `build()` now takes `phase=0.0` and passes it to `ring_placements`, so the sweep can call the scene's own build with a
phase instead of re-implementing it. The sweep is not quotable until it does.
WHAT IS ALREADY ESTABLISHED, and it is a refutation rather than a partial table: at a fixed module the welded count moves with the phase
(0.00 -> 1, 0.50 -> 4 on the probe's body) and is not 0 at either point, so the phase alone does not clear the defect.

### THE PHASE SWEEP, through the scene's own build (the only path whose numbers are the sheet's)
`python3 -u scripts/probe_phase_sweep.py sweep <phase> ...` calls `build(0.50, 20, 'plumb', phase)` - the sheet's own path with a phase - so a
sweep point cannot re-implement its way into a different body. Phase is a fraction of each drum's own module; everything else is the sheet's:
  phase 0.00 (the sheet of record): welded non-manifold 2 | duplicate faces 12 | crossing 0 | 82,102 faces | 116 placements
  phase 0.25:                        welded non-manifold 2 | duplicate faces 20 | crossing 0 | 80,722 faces | 112 placements
  phase 0.50:                        welded non-manifold 4 | duplicate faces 10 | crossing 0 | 82,076 faces | 116 placements
  phase 0.75:                        REFUSED by the boolean: "bool1.subtract result is not a valid solid after retries: 1 non-manifold edges
                                     (>2 faces on an edge), 2 edges with inconsistent winding (flipped faces), 0 boundary edges"
READING: the phase is not the mechanism of the residual 2 (two working phases read 2 and 4, neither is 0), but the phase can be FATAL - at 0.75
the cut does not produce a solid at all - and it moves the duplicate count 10 to 20 and the placements 112 to 116. So the phase is a variable
that must be chosen and printed (it is, as a declared row) and not one that can be left to a grid. The sheet's phase (0.00, the ring's own) is
the best of the three that build: 2 non-manifold and 12 duplicates, against 2/20 at 0.25 and 4/10 at 0.50.

### The residual 2 non-manifold edges are made by the WELD, not by the model
Located by coordinate at formcheck1's own weld (1e-5 x the diagonal = 0.52 mm on this body): the welded body has 2 edges with more than two
faces, and at 1e-9 the same body has 0 (all 123,153 edges carry exactly two faces). The sheet now says exactly that: "the WELDED merged body
has 2 non-manifold edges at a 0.52 mm weld (1e-5 x the diagonal) and 0 at 1e-9, so they are made by the weld, not by the model". Same
mechanism as the creases refusal: a coarse weld joins vertices that are distinct on a fold, and the join is what creates the extra faces on an
edge. The stored mesh, drum by drum and merged, is closed and manifold.
(`scripts/probe_weld_edges.py` also prints a 210-edge count at a GRID-rounding weld; that number is the rounding's artefact - a grid weld
over-merges neighbouring vertices - and is not quoted as a finding. The FC.Mesh comparison at two tolerances is the evidence.)

### The two checks that were "not measured" now run, at the tolerance where the model is clean
FOLDBACKS and CREASES were refused because `formcheck1.creases` welds at 1e-5 x the diagonal and the coarse weld invents the non-manifold edges
it then refuses on. Measured on the TIGHT weld (1e-9 x the diagonal) both run:
  FOLDBACKS 659 of 123,153 edges over 150 deg (h 500.0 mm, cell 500.0 mm) - FAIL
  CREASES 3.20% of edges, 3,942 concave edges over 25 deg at h 460.3 mm; 317 chains kept, 8 thin, 131 dropped short; sharpest concave 148.0 deg
So the verdict is no longer PARTIAL: both checks ran. FOLDBACKS READS FAIL and that is a NEW result, not a regression - the check has never run
on this body before. 659 edges over 150 deg is a large number for a form with sharp window reveals and 116 openings; whether they are the
reveals, the folds at the drum seams or something else is NOT established, and the next run locates them by coordinate before anything is
claimed. The lesson the parent named: A WELD TOLERANCE IS A DECISION ABOUT WHAT COUNTS AS THE SAME VERTEX AND IS NEVER NEUTRAL - too coarse
invents the defects the checks then report (this sheet), too tight misses a near-duplicate at 4.7 microns (the boolean builder's step 4).

### The 659 fold edges, counted and calibrated before they are located
`scripts/probe_fold_edges.py` on the sheet's body (phase 0.00), tight weld: 123,153 edges with two faces, 659 over 150 deg.
  per drum: 249 / 183 / 150 / 77 (sum 659); z percentiles 0.69, 1.74, 3.70, 10.08, 18.24, 24.98, 28.87 m - spread over all four drums,
  not concentrated at the drum boundaries (z 8, 16, 24).
ARITHMETIC FIRST, as the parent asked: 659 / 132 = 4.992 (remainder 131), 659 / 116 = 5.681 (remainder 79). So 659 is ONE SHORT of five per
design opening (132 x 5 = 660) and nowhere near a multiple of the placements (116 x 5 = 580). The per-drum ratios do not land on five either
(249/45 = 5.5, 183/37 = 4.9, 150/29 = 5.2, 77/21 = 3.7), so "five per opening" is close enough to be worth holding as a hypothesis and not close
enough to be stated as the answer.
CALIBRATION, because a threshold that has never been applied to a known body is a number rather than an instrument: a 2 x 2 x 2 box
(all edges 90 deg) reports 0 fold edges over 150 deg of 18 edges, so the check does not blanket-fail a clean sharp-edged body. A 64-sided open
tube was refused by creases (an open mesh has no closed manifold), so the calibration is one clean body deep, not two.
NEXT: locate the 659 by coordinate (the probe already prints the sharpest six) and compare their positions with the 116 window reveals; and
calibrate on a second CLOSED body before quoting the check as trustworthy.

### Where the 659 are NOT: not the opening rows
  fold edges within 0.15 m of a row height (1.58 / 3.98 m per drum): 15 of 659 = 2.3 per cent; within 0.30 m: 201 = 30.5 per cent
So they are not the reveals' top and bottom edges, which was the leading hypothesis from the z percentiles. The sharpest are exactly 180.0 deg -
two triangles folded flat against each other - at (-4.49, 10.68, 4.74), (-9.22, 10.66, 1.64), (-7.38, 0.83, 18.48), (6.83, -6.22, 19.08),
(6.80, -5.52, 18.48). A 180 deg edge is a fold, not a crease: the defect the boolean builder names as "move a sheet, do not weld".
Per drum 249 / 183 / 150 / 77, none at the drum boundaries (z 8, 16, 24). The 659 is a real property of this body at a 150 deg threshold, and
what it MEANS for a building with sharp reveals is not yet established - the check needs the second calibration body (a closed clean mesh from
the repo) before the number is quoted as a finding about the object rather than about the threshold.

### Second calibration body: the check reports 0 on a closed clean mesh
A 64-sided tube with triangulated caps (closed manifold, 90 deg rims, smooth sides, 384 edges) reports 0 fold edges over 150 deg, and a
2 x 2 x 2 box reports 0 of 18. Two clean closed bodies at zero means the 150 deg threshold is not firing on tessellation or on legitimate sharp
edges, so the tower's 659 is a property of THAT body rather than of the instrument. What the 659 MEAN for a building with 116 openings and sharp
reveals is still open, but the number is now quotable as a measurement of the object with its threshold named, which is what a sheet needs.
LIMIT OF THE CALIBRATION, stated rather than implied: both calibration bodies are coarse (18 and 384 edges) and neither has the tower's mixed
triangle sizes, so the calibration shows the check does not blanket-fail, not that it is exact at this tessellation.

### The fold coordinates are WORLD, and the folds are on the INNER face of the wall
Checked against this sheet's own declared radii rather than another tower's. My drums' half widths are 12.30 / 10.10 / 7.90 / 5.70 m with a 5 per cent
taper and 36 deg of twist over the full height, and the plan is a rounded square, so a radius runs from the half width at a face centre to about
1.41 x it at a corner. At each fold's own direction and height the wall radius and the distance inside it:
  (-4.49, 10.68, 4.74)  drum 0: wall 11.94, point 0.354 m inside, ratio 0.970
  (-9.22, 10.66, 1.64)  drum 0: wall 14.58, point 0.484 m inside, ratio 0.967
  (-7.38, 0.83, 18.48)  drum 2: wall  7.78, point 0.351 m inside, ratio 0.955
  (6.83, -6.22, 19.08)  drum 2: wall  9.62, point 0.384 m inside, ratio 0.960
  (6.80, -5.52, 18.48)  drum 2: wall  9.19, point 0.436 m inside, ratio 0.953
The wall is declared 0.350 m. Every one of the five sits within 0.35 to 0.48 m of the outer surface, i.e. ON THE INNER FACE of the wall, the
hollow's own skin. So the frame is world, no conversion is needed before the location run, and the place to look is the inward offset surface -
which is the surface the scene builds by a normal offset, and the surface whose triangles the boolean has already been shown to move at a 0.52 mm weld.
The corner figures are approximate to a few centimetres (the ray meets the rounded corner at a 0.50 m step), which does not change the reading.

### The inner-offset hypothesis tested and REFUTED on curvature, CONFIRMED on location
Hypothesis: an inward normal offset folds where the offset distance exceeds the local radius of curvature. Measured corner radii (plan corner
radius c = 0.18 x 2 x half width, at each drum's mid height): drum 0 4.32 m, drum 1 3.55 m, drum 2 2.77 m, drum 3 2.00 m - 12.3x to 5.7x the
0.350 m wall. The wall has 6 to 12 times more room than it needs at the tightest curvature in the plan, so NO corner radius is under the wall and
the offset-exceeds-curvature explanation is FALSE for this body. That is a clean refutation and it cost one arithmetic line.
Where the folds actually are, over the whole 659: 54.0 per cent on a corner fillet, 46.0 per cent on a flat run - NOT concentrated at the corners,
which is the second prediction the curvature hypothesis needed and did not get. Of the 356 fillet folds, 155 of 159 binned sit in the 67.5 to 90 deg
slice, i.e. at the TANGENT SEAM where the fillet meets the flat run, not at the middle of the fillet.
Across the wall: 0 outside, 11 (1.7 per cent) within 0.05 m of the outer face, 0 in the wall body (0.05 to 0.30), 311 (47.2 per cent) at the inner
face (0.30 to 0.40), 337 (51.1 per cent) past it on the hollow side; median depth 0.401 m against a 0.350 m wall. So the whole population lives on
the inner surface or just inside it, spread between the fillet tangent seams and the flat runs, with nothing on the outer face.
Next: the location run goes to the tangent seams and the flat runs of the inner surface, not to the fillet middles and not to the twist.

### The one-edge miter test: BOTH branches, 47 per cent inherited and 53 per cent made by the offset
Method: identify the outer skin by radius (an edge is on the outer skin when its midpoint radius is within 0.03 m of the largest radius in its
own 0.25 m x 1 deg z-angle bin), then for each of the 659 fold edges find the nearest outer-skin edge and read its dihedral. Median nearest
distance 0.078 m, so the comparison is at the same place and not across the building.
  outer-skin edges 55,009; of those over 150 deg: 236 (0.2 per cent) - per drum 80 / 64 / 55 / 37; sharpest exactly 180.0 deg at
  (-8.67, 4.03, 12.58) and (-8.66, 4.02, 12.64)
  of the 659 fold edges, the nearest outer edge is sharper than 58 deg at 311 of them (47.2 per cent), percentiles 161.4 / 167.5 / 171.5 -
  the outer skin is ITSELF folded at those places, so those folds are INHERITED from the outer surface, not made by the offset
  at the other 348 (52.8 per cent) the nearest outer edge reads 0.0 / 0.0 / 3.9 deg - the outer skin is smooth there, so those folds are MADE
  by the inward offset
  contrast, non-fold edges sampled 1500: nearest outer dihedral percentiles 0.0 / 0.0 / 2.9 - the 311 are not a proximity artefact
So the answer to "is the fold inherited or made" is BOTH, in a 47/53 split, and the inherited half has a separate and upstream cause: the outer
skin folds back 236 times on its own. The 0.52 mm weld move, the 12 duplicate faces and the foldbacks are therefore three symptoms of one
construction: the offset emits folded sheets, and the outer skin does it before the offset is even applied.

### State at the end of this run, and the next step
Sheet of record: scenes/renders/tower_sheet_p5_f2a4ea06.png (body hash f2a4ea06), single-process build (TS_P2_OFF=1), header now carries
"height 32.00 m". Verdict unchanged: FOLDBACKS 659 FAIL, DUPLICATE GEOMETRY FAIL (12), SELF-INTERSECTION PASS with the weld named at both
tolerances, CREASES 3.20 per cent, 116 placements of 132 design openings, depth 0.364, wall normal 0.351, volume 1497.64 m3.
Closed this run: the fold check's calibration (0 of 18 on a box, 0 of 384 on a closed capped tube, with the calibration's own limit stated); the
frame question (world, folds on the inner face); the curvature hypothesis (refuted, corner radii 5.7x to 12.3x the wall); the location of the
659 (fillet tangent seams and flat runs, all inner, none in the wall body); the one-edge test (311 inherited from 236 folds in the outer skin,
348 made by the offset).
Next step, in order:
 1. the upstream cause of the 236 folds in the OUTER skin - the outer surface is built from plan_u sampled at PLAN_STEP 0.50 with the twist and
    the taper applied per height, so a 180 deg fold there is a fold in the sampling or in the twist/taper composition, not in the offset;
 2. the miter reading tested on the 348 only, now that the populations are separated: the dihedral of the inner surface's own seams before the fold;
 3. the position question on the ring (116 placements of 132 design openings, the 16 short) - the parent's remaining layout item.

### The miter reading is REFUTED for the 348 offset-made folds
The miter needs a crease to miter. At the 344 fold edges whose outer skin is smooth, the inner surface's own edges within 0.25 m of the fold
(5,914 edges) read: 71.9 per cent between 0 and 10 deg, 1.1 per cent 10 to 40, 0.1 per cent 40 to 70 (8 edges of 5,914), 14.8 per cent 70 to 120,
11.1 per cent 120 to 179, 0.9 per cent exactly 180. So there is NO 58 deg crease to miter - the band that would contain it holds 8 edges in
5,914 - and the surface is smooth right up to the fold. The miter mechanism does not explain the offset-made half; what it explains, if anything,
is only the inherited half. A 180 deg fold on a locally smooth surface is a collapsed or doubled offset, not a mitered seam.
Next lead, from the outer skin's own 236 folds placed in the plan frame: 143 on a fillet, 93 on a flat run, and the flat ones sit 0.357 to 0.376 m
from the nearest face plane - which is the wall's own 0.350 m, not the fillet tangent at 4.32 m. That coincidence is worth chasing before any
further offset theory: it points at the wall thickness entering the outer surface's construction, not at the plan's curvature.
(Withdrawn in this section: my first run of the plan-frame placement printed a nonsense figure of 463.90 deg per arc step; the step arithmetic
was wrong and the number is withdrawn. The classification counts above do not use it.)

### WITHDRAWN: "the outer skin folds 236 times on its own" and the 47/53 inherited split
The depth check kills both. The 236 edges my radius test called "outer skin" sit 0.37 / 0.404 / 0.445 m inside the wall (10th / 50th / 90th
percentile) with only 2 of 236 within 0.05 m of the outer face. They are INNER-surface folds that happened to be the largest radius in their
0.25 m x 1 deg bin, because a bin often holds no outer edge at all at this facet size, so the bin's maximum was an inner edge.
Consequences, stated plainly:
  - the claim "the outer skin has 236 fold edges of 55,009 on its own" is WITHDRAWN; it was a classifier artefact
  - the 47/53 inherited-versus-offset split is WITHDRAWN with it, and so is the reading that 311 folds come down from the outer tessellation -
    the "nearest outer edge" at a median 0.078 m was usually another inner edge, which is exactly why 311 of them read 161 to 171 deg
  - what SURVIVES and was measured independently of the classifier: of the 659 folds, 657 sit 0.30 m or more inside the wall and 2 within 0.05 m
    of the outer face, so the fold population is on the INNER surface, essentially all of it
The lesson is the same one as the weld tolerance: a classifier that decides what counts as the same thing decided the answer. A radius-bin
maximum is not the outer skin. The next run measures depth for every edge from the plan boundary radius computed analytically (flat-face or
corner-arc solution, vectorised) and redoes the split from that.

### The instrument the next run needs: an analytic plan depth with no binning in it
core/plandepth.py solves the plan boundary radius per point - flat face h/cos(t), or the corner arc
(h - c)*sqrt(2)*cos(pi/4 - t) + sqrt(c^2 - ((h - c)*sqrt(2)*sin(pi/4 - t))^2) - with the tangent angle arctan((h - c)/h) deciding which.
No binning, so two points that share a bin cannot influence each other, which is exactly what went wrong with the radius-bin classifier.
core/test_plandepth.py pins it: 120 random directions and heights against a numeric ray walk of plan_u agree to under 5 mm, which is the walk's
own 0.02 m arc sampling; a face centre reads the half width exactly and a diagonal reads (h - c)*sqrt(2) + c exactly.

### Sheet filenames now carry a content hash as well as the body hash
core/sheet1.py gained one backward-compatible parameter, content_tag=False. When it is on, make_sheet saves, hashes the file it just wrote, renames
it to <name>_<content8>.png, and puts both the path and the hash on the returned image's info dict. Off by default, so no existing sheet moves.
The body hash says what was MEASURED; the content hash says what the reader is LOOKING AT. A caption correction or a moved callout now makes a
new file instead of silently overwriting the one a previous report pointed at - which is how two different sheets came to share one name tonight.
core/test_sheet1.py pins it: the untagged name must not survive, the tag must be the hash of the file's own bytes, and without the flag the name is
exactly what the caller asked for. Sheet of record is now scenes/renders/tower_sheet_p5_f2a4ea06_78781eb6.png (body f2a4ea06, content 78781eb6),
title carries height 32.00 m and the body hash, declared block carries "height, total 32.00 m".

### THE SHEET OF RECORD IS A REPAIRED BODY, AND WITH THE REPAIR OFF THE TOWER DOES NOT CLOSE
Bisect: the last bool1 that builds this scene is 312cd50 (18:04); ff78ea5 (18:07) is where it stops, because that commit flipped _repair off by
default. 7e7b8c3 only changed the shape of the refusal that follows, so the boolean builder's change did not break my scene - it exposed what my
scene was already doing. (Corrects an earlier line in this log and in a report to main that blamed 7e7b8c3.)
Measured in a worktree pinned at 312cd50 with bool1._repair wrapped: the sheet's own build calls it SEVEN times, once per boolean stage, and it
changes the face count at SIX (corrected: the list beside it always had six changes, the word said five): 14593->14594, 28652->28620, 11661->11654, 22918->22894, 9008->9008, 18092->18080, 12510->12512. Final body
82102 faces. Every number on the sheet of record - 123153 edges, 659 folds, 12 duplicate faces, the 0.52 mm weld move, every wall figure - is a
measurement of that repaired body, and at 312cd50 the repair ran silently whenever a result was not closed and manifold, so no log of mine could
have shown it.
With the repair skipped (a no-op in place of _repair) the same build REFUSES: 7 non-manifold edges, 13 edges with inconsistent winding, 25 boundary
edges (holes), over-used edges {3 faces: 6, 4 faces: 1}, first at [-1.933, -13.207, 3.955] with three faces of 4.078e-06 to 5.621e-03 m2 in one
component. So the object does not close honestly through this path, and the repair is load-bearing for the sheet existing at all.
What follows for the record: the sheet cannot be read as a property of the geometry until the repair is either named on its face or removed from
the construction. The 659 folds, the 12 duplicate faces and the 0.52 mm weld are now candidates for the repair's own handiwork, because a repair
that deletes and adds faces is exactly the kind of step that produces all three. Nothing about WHERE the folds are survives as a statement about
the object until the split is redone on an unrepaired body or the repair is named in the verdict line as part of the construction.

### The repair measured against the folds and the duplicates: it is innocent of the folds
The unrepaired body cannot be had through this path - with _repair replaced by a no-op the result carries 25 boundary edges, 7 non-manifold and
13 winding, and feeding that as operand A to the next stage is refused; bypassing that validation as well runs past the run window. So the repair
was measured directly, by counting the folds before and after each of its seven calls on the real build:
  faces 14593 -> 14594   edges-with-two-faces 21881 -> 21891   FOLDS 14 -> 15
  faces 28652 -> 28620   edges-with-two-faces 42956 -> 42930   FOLDS 251 -> 254
  faces 11661 -> 11654   edges-with-two-faces 17493 -> 17481   FOLDS 0 -> 0
  faces 22918 -> 22894   edges-with-two-faces 34364 -> 34341   FOLDS 173 -> 186
  faces  9008 ->  9008   edges-with-two-faces 13509 -> 13512   FOLDS 0 -> 0
  faces 18092 -> 18080   edges-with-two-faces 27129 -> 27120   FOLDS 152 -> 150
  faces 12510 -> 12512   edges-with-two-faces 18760 -> 18768   FOLDS 78 -> 77
  final body 82102 faces, 123153 edges with two faces, 659 folds
The folds exist BEFORE every repair (14, 251, 173, 152, 78 at the stages) and the seven repairs together add 14 and remove 3. The 659 is therefore
a property of the cut-and-hollow construction, not of the repair, and the inner-surface population, the refuted curvature hypothesis and the
refuted miter remain statements about the object.
Duplicates, by identical vertex triples: 0 in the final body, with 1 appearing mid-stage at two of the seven repairs and not surviving. That is NOT
the sheet's measure - the sheet's 12 are coincident triangles (same plane, overlapping), which has not yet been counted per stage, so the
DUPLICATE GEOMETRY line is still unruled-out as the repair's own handiwork and must not be quoted as a property of the object until it is.

### CORRECTION: the fold-count sum in the previous section was arithmetic across different bodies
The previous section added the seven stage counts as if they were one body's history: 14+251+0+173+0+152+78 = 668, and then read that against the
final 659. THEY ARE SEVEN DIFFERENT BODIES. Adding them is the same error as reading a range across N objects as a trend along one, and the
"+11" in that section does not follow from the deltas either: +1+3+0+13+0-2-1 = +14. Both statements are withdrawn.
What the measurement actually says, every number being a measurement of one body:
  each stage's fold count before and after its own repair, seven pairs: 14->15, 251->254, 0->0, 173->186, 0->0, 152->150, 78->77
  no single repair moves its own body's fold count by more than 13, and the largest movement is +13 on the 173
  the final body carries 659
Therefore the folds are made upstream of the repair, in the cut-and-hollow geometry, and the repair neither creates them nor cleans them.
Still open and not to be quoted: the 12 duplicate faces and the 0.52 mm weld move were not bracketed per stage. A repair that deletes faces and adds
loop-closing fans is exactly what makes duplicates, so both stay unruled until the same wrapper counts them before and after each of the seven.
Also noted for how the duplicate count must be read: the buildings builder has established that its 2 duplicate faces are NOT the repair's, with the
flag off by default in its tree. The duplicate-face family therefore has at least one member that is pure geometry, and whatever the tower's 12 turn
out to be, the finding is about THAT body and not about duplicates in general.

### The duplicate faces ARE the repair's, where the folds are not
Same wrapper, before and after each of the seven calls, using the sheet's own test (bool1.self_intersection_report, the function that produces
the sheet's 12):
  faces 14593 -> 14594   BEFORE 0 dup / 0 cross   AFTER 0 dup / 0 cross
  faces 28652 -> 28620   BEFORE 0 dup / 0 cross   AFTER 14 dup / 0 cross
  faces 11661 -> 11654   BEFORE 0 dup / 0 cross   AFTER 0 dup / 0 cross
  faces 22918 -> 22894   BEFORE 0 dup / 0 cross   AFTER 6 dup / 0 cross
  faces  9008 ->  9008   BEFORE 0 dup / 0 cross   AFTER 0 dup / 0 cross
  faces 18092 -> 18080   BEFORE 4 dup / 0 cross   AFTER 6 dup / 0 cross
  faces 12510 -> 12512   BEFORE 0 dup / 0 cross   AFTER 0 dup / 0 cross
  FINAL body: 12 dup / 0 cross
These are seven different bodies and the numbers do not add to 12; they cannot. What the pairs say, each about one body: at six of the seven stages
the body carries ZERO duplicates before its repair, and at three of them it carries duplicates after it (14, 6, and 2 more at the sixth). At one
stage duplicates were there before the repair (4) and the repair added 2. On this body the duplicate faces are overwhelmingly made by the repair -
the opposite of the folds, which are present before every repair.
So the DUPLICATE GEOMETRY FAIL line is not a property of the geometry. It is a property of the repair, and it must either be reported as such
("12 duplicate faces, made by the repair at three of its seven calls") or the repair must come out of the construction and the line be re-measured.
It cannot stand as a bare FAIL beside a 659 that IS the geometry's: the two numbers now have different owners.
Tolerance caveat, the same law as the weld: the test's tolerance is 2 per cent of the median edge, 9.17 to 9.50 mm across these seven stages, so
the counts are NOT comparable across populations - a coarser body is judged more leniently. The per-stage pairs are valid because each pair is one
body before and after one call with the same median edge on both sides. Any count quoted on a sheet must carry its tolerance in metres.
Still open: the 0.52 mm weld move, which needs the merged body per stage rather than the stage meshes.

### The weld move is upstream too: the repair reduces near-coincident vertices, it does not make them
One weld rule used consistently on every stage body (round each vertex to a 1e-5 x diagonal cell, then count edges carrying more than two
faces): BEFORE each repair the stage bodies carry 13, 115, 13, 91, 9, 51 and 13 non-manifold edges with 23, 126, 7, 96, 9, 46 and 15 boundary
edges; AFTER each repair they carry 6, 35, 2, 24, 4, 20 and 8 non-manifold edges with ZERO boundary edges everywhere. So the near-coincident
vertices are there before the repair, and the repair closes every boundary and roughly halves the over-used edges. On this body the weld move is
a property of the geometry, like the folds, and the repair is the thing that reduces it.
Caveat, stated because the number is easy to misuse: this crude rounding weld is NOT bool1's weld, and its count is not the sheet's 2. The
comparison above is valid only because the same rule is applied to both sides of each pair. The sheet's own weld number stands as measured by
bool1 and is not replaced by these.
So the three symptoms now have two owners, established by bracketing each repair call:
  folds 659 - upstream, in the cut-and-hollow geometry, present before every repair
  duplicates 12 - the repair's, 0 before at six of seven stages, 14 / 6 / 2 after at three
  weld move - upstream, present before every repair, and reduced by it

### The position question, answered without a boolean: the phase recovers 4 of the 16, and 132 is not reachable
scripts/probe_ring_position.py sweeps the column phase over one module in 181 steps and counts placements through both faces, using the scene's
own ring_placements - pure layout arithmetic, no mesh, so it ran while the boolean cannot build the scene:
  drum 0  n 45  module 2.0174  best 40 of 45 at phase 0.000 of the module; worst over the sweep 38; 2 distinct totals
  drum 1  n 37  module 2.0146  best 32 of 37 at phase 0.000; worst 30; 2 distinct totals
  drum 2  n 29  module 2.0102  best 28 of 29 at phase 0.409; worst 26; 2 distinct totals
  drum 3  n 21  module 2.0024  best 20 of 21 at phase 0.122; worst 18; 2 distinct totals
  best across the four drums 120 of 132 designed (the sheet places 116 at phase 0.00)
So the phase is worth 4 openings and no phase places all 132: the loss is NOT a phase accident. Two distinct totals per drum over the whole
sweep means the count can only take two values per drum, which is what a ring whose openings sit on a lattice with the patch criterion would
give - the openings that fall on the corner arcs face neither patch and are dropped whatever the phase. The remaining 12 of 132 are therefore a
property of the ring-plus-patch construction, not of where the ring starts, and recovering them needs a different rule (a corner face as its own
patch, or a corner opening) rather than a better phase.

### CORRECTION AND NARROWING
1. THE WELD SUMMARY LINE WAS TOO WIDE. The bracket measured NEAR-COINCIDENT VERTICES under a crude 1e-5 x diagonal rounding weld and found them
present before every repair; that is what it measured. The sheet's 0.52 mm move is bool1's own displacement at bool1's own tolerance. Those are
two quantities, and "the weld move is a property of the geometry" was one claiming the other's result. Correct statement: THE NEAR-COINCIDENT
VERTEX POPULATION IS UPSTREAM AND PRESENT BEFORE EVERY REPAIR; THE 0.52 MM MOVE REMAINS UNATTRIBUTED until an unrepaired count lands.
2. THE RING COUNT ON MY OWN SHEET IS IN MIXED UNITS. The sheet's openings line reads "116 placements on 2 faces per drum of 132 design openings".
116 is PLACEMENTS (58 openings x 2 rows); 132 is OPENINGS. Measured directly: drum 0 20 of 45 openings placed, drum 1 16 of 37, drum 2 13 of 29,
drum 3 9 of 21 - 58 of 132 openings placed, 43.9 per cent, which appears on the sheet as 116 against 132 and reads as 88 per cent. The phase
sweep in the previous section has the same fault: "120 of 132" is 120 placements = 60 openings, not 120 openings.
The acceptance for the corner patch is therefore stated in OPENINGS: all 132 must place at some phase, with the patch criterion unchanged, and the
sheet's openings line must count openings against openings with the placements beside them.

### The patch decomposition: the count was a decision, and the criterion implies its own minimum
The patch criterion keeps an opening whose outward normal lies within side_cos of a patch direction. side_cos is 0.9000, i.e. a 25.8 deg
half-width, so one patch covers 51.7 deg of normal and a full turn needs AT LEAST ceil(pi / acos(0.9)) = 7 patches. The scene uses TWO - the
front and the back - which is a choice, not a consequence.
Measured against the module rule's own 132 openings, with the criterion unchanged and the patch directions evenly spaced:
   2 directions (180.0 deg apart):  49 of 132 openings place, 37.1 per cent
   4 directions ( 90.0 deg apart):  96 of 132, 72.7 per cent
   5 directions ( 72.0 deg apart): 128 of 132
   6 directions ( 60.0 deg apart): 132 of 132, 100 per cent
   7 directions ( 51.4 deg apart): 132 of 132
   8, 12, 16, 24 directions:       132 of 132
So the acceptance - all 132 openings place at some phase, criterion unchanged - is met with SIX patches at phase 0.00, and six is below the
derived minimum of seven only because this plan's normals take discrete values (four flats plus the corner arcs) rather than a continuum. The
general rule to implement is therefore: the patch count is DERIVED from the criterion (ceil(pi / acos(side_cos)) directions, or the plan's own
normal set), not fixed at two, and the rule must REPORT any direction it cannot represent instead of silently never considering it.
(Note the 2-direction row reads 49 here against the 58 measured through ring_placements: ring_placements turns its patch directions with the drum
per row, this sweep does not. The comparison across patch counts is what the table is for; the 2-direction row is not a correction of 58.)

### The patch rule implemented as a COVER, and all 132 openings place
scenes/tower_openings.py: ring_normals(k, rm, rows_z, phase) enumerates every ring opening's outward normal at each row height - the surface's
OWN normal set, not a continuum - and patch_cover(k, samples, side_cos) takes the minimal greedy cover of that set at the criterion and returns
(turns, uncovered). patch_turns stays only as the continuum bound, named as such, and is no longer the rule. build() now calls the cover and
PRINTS the uncovered count, so a surface nobody has tried yet reports the directions it cannot represent instead of silently never considering
them. Verified through the scene's own ring_placements at phase 0.00, criterion unchanged:
  drum 0: 90 normals, cover 7 directions, 0 uncovered, 45 of 45 openings placed
  drum 1: 74 normals, cover 7, 0 uncovered, 37 of 37
  drum 2: 58 normals, cover 7, 0 uncovered, 29 of 29
  drum 3: 42 normals, cover 6, 0 uncovered, 21 of 21
  total 132 of 132 openings placed (against 58 under the two-patch rule)
One bug found and fixed on the way, worth recording because it is the kind that reports success while failing: the first cover compared the
plan-frame normal against a TWISTED patch direction and reported zero uncovered while ring_placements placed only 125 of 132. The comparison has
to be in one frame - ring_placements twists the normal and the direction together, so a patch direction is fixed in the plan frame by its turn
alone. A cover that says zero uncovered while the placement count disagrees means one of the two is in the wrong frame, and the count is the one
measured on the object.
Build state, stated the way main ruled it must be: THE SCENE DOES NOT BUILD UNDER THE BOOLEAN IN THE TREE AS OF ff78ea5 AND LATER, and the cause
is under investigation in the boolean (a refused split deletes its parent face and adds nothing), not in this scene.

### Correction to the section above, same commit series
The section above was written from a patch that a failed shell call never applied: build() was still cutting with the two scalar calls
(0 deg and 180 deg) when the text was committed, so the words described the code I had just measured by hand and not the code in the tree.
Corrected here, one commit after it: build() now enumerates ring_normals, takes patch_cover at SIDE_COS, cuts with the cover's turns, prints
the placed count against the openings count and the uncovered count, and the old "N near + N far" wording is gone from both lines. The numbers
in the section above were measured on the functions themselves through ring_placements, which is the same path build() now calls. A log written
ahead of the code is the same fault as a repair that reports success: the rule is the tree first, the words after.

### The openings line in build(), run and corrected for units
Run with the boolean stubbed out (subtract/merge/check replaced by pass-throughs, TS_BUILD_ONLY) so the rule's own lines print on a tree whose
boolean refuses: that run verifies the RULE PATH ONLY - it cuts nothing and its faces and volumes are the uncut solid's.
  drum 0: 45 of 45 ring openings placed (90 placements over 2 rows, minimal cover 7 patch directions at side_cos 0.90 over 90 ring normals, 0 uncovered)
  drum 1: 37 of 37 (74 placements, cover 7, 0 uncovered)   drum 2: 29 of 29 (58, cover 7, 0)   drum 3: 21 of 21 (42, cover 6, 0)
  total: 132 openings in 264 placements
The first version of that line read "90 of 45 ring openings placed" - placements over openings, two different units in one ratio, the same fault
the 116-of-132 line had. ring_placements returns one matrix per patch direction PER ROW, so openings = placements / ROWS. Both the openings line
and the total now carry the unit conversion and name placements separately.
Boolean state in the tree, re-measured today and NOT the same as the earlier report: build() now dies in the FIRST opening subtract (drum 0, one
cutter set), bool1.subtract refusing with 0 non-manifold, 0 winding, 3 boundary edges, first bad edge near [-10.845, -9.884, 0.899]. The failure
has moved EARLIER than the 7 non-manifold / 13 winding / 25 holes seen at the end of the build: it is now the very first cut into the solid. The
scene still does not build under the boolean in the tree, and the cause is in the boolean, not in this scene - the ring rule is measured on
ring_placements, which does not depend on the boolean.

### Two notes for whoever picks this up
Run the sheet tests from core/, not from the repo root:
  cd core && python3 -m unittest test_sheet1
From the root the module import fails on the path before any test runs, which reads like a broken test file and is not one.
WHEN THE BOOLEAN BUILDS AGAIN, THE FIRST THING TO RE-RUN IS THE OPENINGS LINE ON A REAL BUILD, not the stubbed path. The stubbed run proved
the RULE; it did not prove the rule against a body that has been cut. If the boolean's repair deletes parent faces, a cut body can hold FEWER
real openings than the ring says, and the line would then be counting openings the geometry no longer has - a count of something that is not
there, which is the fault this whole night has been about. The check is to count the openings in the cut body itself and print that count beside
the ring's, so the two can disagree out loud instead of one standing in for the other.
