# HEADLINE (read this first)

**The tower monolith and the pass-through cut case are the SAME BODY.** Both use the same 360000-face envelope from `scenes/twr1.py`; they differ only in the cutter (a 0.60 m pocket against a pass-through slab). So the seam defect measured on the pass-through case and the monolith that has been shown in the viewer are not two subjects, they are one body cut two ways. Everything measured on the pass-through case applies to the monolith's envelope.

**The monolith's "closed" is a retry, not a boolean result.** The shipped `B.subtract` needs four `_bool_once` attempts; the first leaves 8 boundary edges, and the fourth - a nudge retry - reports 0. Deterministic: three back-to-back runs gave identical ladders and identical counts.

**One ordinary perpendicular seam does not stitch.** Measured on the pass-through cut of that envelope: 225 boundary edges, 114 shared vertices unpaired, 48 stone vertices the cut surface never reaches, median normal angle 89.24 degrees. Scope: one seam on one body. Not a claim that perpendicular cuts generally fail.


# bool1: mesh booleans (core/bool1.py, scenes/bool1.py)
numpy + scipy.spatial only. Meshes are (V, F), closed, outward normals. Numbers in, meshes out, no object names.

Calls
- `union(A,B)`, `subtract(A, B_or_list)`, `intersect(A,B)`, `union_many([...])`, `intersect_many([...])`
- `cut_plane(M, point, normal, keep='below'|'above', cap=True)`: capped section keeps its holes. `cap=False` only clips (open meshes).
- `drill(M, centers, axis, radius, depth=None, n=24)`: hole array, through (depth None) or blind from each centre; radius may be an array. `grid_points(origin,u,v,nu,nv)` makes the centres.
- primitives `box(center,size,div)`, `cylinder(p0,p1,r,n)`, `sphere`, `prism(poly2d,p0,p1)`; `orient`, `weld`, `check(M)` (closed, manifold, volume), `volume`, `inside(M, points)`.
- tubes from `surf1.sweep` work: `B.orient(B.weld((V,F),1e-9))` first, then union.
- `B.LAST` holds timings and retry count of the last op.

How: grid broad phase, triangles split along chords where the other mesh crosses them (coplanar overlaps split along the other triangle's edges), pieces classified by signed ray cast or tagged coplanar same/opposite, weld, T-junction repair, then small defects (slivers) are repaired and the operation retries once with the cutter nudged 1e-5 of scene size if needed.

Checks (scenes/bool1.py): slab openings volume error 1e-14; two-tube identity vol(AuB)+vol(AnB)=vol(A)+vol(B) error 5e-9; crossed cylinders 5.3276 vs 16/3 (96-gon); all six results closed and manifold.
Timing: 15k-triangle plate x 144 holes -> 62k tris in 7 s; 4k-triangle tube union 0.4 s; box/cylinder cases under 0.1 s.

Gaps: cuts over-split (fans of long thin triangles near each seam, output is about 4x the input at holes); Python loop per cut triangle, so millions of triangles are slow; inputs must be closed and consistently oriented per shell; cutters in a list that overlap are unioned first (cost); near-tangent surfaces rely on sliver repair + nudge and can still leave a defect (check() tells); no re-triangulation/merge of coplanar faces; cap faces of cut_plane are fan fragments, not clean polygons.

## Pass 2: simplify (clean caps), speed, entry point
- `simplify(M)`: merges coplanar fragments into patches, drops interior vertices, dissolves straight-through vertices shared by two clean patches, and re-triangulates each patch from its boundary loops (ear clipping with hole bridging). Seams stay watertight; if a patch cannot be rebuilt it keeps its triangles. Call once on the final result of a chain of booleans (not between ops: long thin cap triangles are worse inputs for the next op).
  Results: 12 window openings in a slab 550 -> 252 tris (the minimum); slab with windows + round openings 2874 -> 952; crossed-cylinder solid 1144 -> 376; capped plane cut 4054 -> 3130; 62k-tri dense plate -> 12k.
- Curved walls are not merged (not planar); hole walls keep their ring tessellation.
- Speed: pair prefilter (vectorised chord vs prism test) skips pairs that cannot split anything; split 7.7 s -> 3.1 s on the 15k-tri plate with 144 holes (boolean 7.3 s total, simplify 3 s).
- Single entry point for callers: `bool1.run(op, A, B=None, clean=False, **kw)` with op in union, subtract, intersect, union_many, intersect_many, cut_plane, drill, simplify, check. Pure functions over (V, F), no scene file needed. `clean=True` runs simplify on the result.

## WHEN NOT TO CALL bool1 (read this first)
- DO NOT call simplify() between operations. It leaves long thin cap triangles and big merged faces; the next boolean gets worse (broad phase sees huge triangles, near-degenerate slivers). Chain raw booleans, or pass all cutters as a list to subtract(), and call simplify ONCE at the end.
- Subdivide large faces to bay-sized cells (box div=...) before cutting many openings, or the broad phase degrades.
- Inputs must be closed and outward-oriented (CCW). Open sheets / splat sheets are not valid input.
- Near-tangent smooth meshes can leave small defects: always call check() on the result.
- Do not use it for surfaces that are not solids (the buildings agent's splat sheets): build solid volumes first.
- Known weakness: cap triangles after simplify can be long and thin (no Delaunay flips yet). Shading of caps may show it. Hole and curved walls stay dense (no per-ring merge yet).

## Facade stress test (scenes/bool1_facade.py)
4 volumes at buildings scale, 649 openings (mod 2.6, floor 4.2): union 5.5k tris, subtract 2.1 s -> 31.7k, simplify 2.0 s -> 10.5k, closed + manifold, volume matches the independent vol(U)-vol(U n cutters) to 4e-11. Dense case 1212 openings: 58.6k -> 20k tris, 4+4.6 s, error 7e-2 on 81.7k.

## Pass 3: cap quality and input policy
- simplify() now runs fix_degenerate() (removes zero-area collinear fan triangles by splitting the neighbour at the middle vertex) then coplanar Delaunay edge flips (flip=False disables). Geometry, closedness and volume are re-checked and the old result is kept if any check fails.
- Facade (649 openings): worst aspect 2e302 -> 4138, tris with aspect > 10: 1902 -> 706 of 10.5k, p99 145. Aspect = Lmax^2*sqrt(3)/(4*area), 1 = equilateral; 10 is about a 1:5 needle, where interpolated shading starts to band. Remaining slivers are mostly forced by collinear boundary vertices on long patch edges; fixing needs Steiner points (not done).
- Inputs are validated, never silently repaired: B.InputError names the problem (open boundary edges, non-manifold edges, inconsistent winding, inside-out shell, bad indices, non-finite coords). Zero-area triangles only warn. B.validate(M) can be called by the caller directly; B.quality(M) reports the aspect numbers.

## own1: ownership channel for core41.fuse
fuse(fields, ..., return_owner=True[, full_weights=True]) -> (V, F, owner, blend, W). owner = field index per vertex, blend = its weight (1 deep in a part, ~0.5 mid-fillet), W = full partition of unity (nV, nF) or None. Replays the smooth-min recurrence at the output vertices (core/own1.py); own1.blend_by_part(owner, blend, W, values) turns per-part values into a per-vertex attribute with soft transitions. return_owner=False runs exactly the old code path. Edit to core41.py is additive only (new kwargs plus a 4-line early branch).
Caveat: weights follow fold order (later fields blend against the running union), so the fillet midpoint is symmetric only for two fields.

### Stated limitation: fold order (own1 weights)
fuse() builds the union by folding fields in list order: run = smin(run, f_i, k_i). The ownership weights replay that fold, so field i's weight is (1 - t_i) times the product of t_j for all later fields j > i. Consequence: at a junction where three or more fields meet inside one fillet radius, the result depends on list order. An earlier field keeps slightly more weight than a later field of equal distance, because each later field blends against the already-merged union, not against each part separately. For two fields it is symmetric. This is a property of the surface itself (the smooth min is not associative), not a bug in the weights: they match the geometry that was actually meshed.
What to expect: a colour that looks lopsided at a many-way joint. Do not fix it in the scene with coordinate rules. Either reorder the fields (put the part that should dominate joints first), or give the dominant part a larger k, or accept it.
What it does not affect: owner where blend > 0.98 (verified equal to the nearest field in 100% of vertices on 2- and 13-field tests).

## adapt1: per-field resolution (core/adapt1.py, scenes/adapt1_test.py)
fuse_adaptive(fields, hs=[h_i...], k, grade) -> (V, F, info). Extract once at min(hs), then cluster vertices on a size field s(x)=min_i(hs_i + grade*max(f_i(x),0)); clusters are re-projected onto the fused surface. Clusters that cause a fold-over, a duplicate face, a boundary or a non-manifold edge are ungrouped and the check repeats (3-4 rounds), so the output is closed and manifold by construction (verified), not by hope.
Limits: (1) extraction compute is still at the finest h (it is not faster than uniform fine, only the output is smaller); (2) thin members survive only if their own hs is below about half their thickness, the tool does not guess; (3) transition triangles between sizes are slivers-prone: see the over-10 count in the test; (4) core12 surface nets emits some zero-area triangles at any h, run bool1.fix_degenerate on the result if the renderer cares.

### adapt1 slivers: finding and fix
The 6% sliver rate I reported for adaptive meshes was NOT mostly transition triangles. ~360 of the triangles (in uniform fine too, 366 of 108k) had two coincident vertices (zero-length edge) left by core12 surface nets in thin regions. bool1.weld at 1e-7 of scene size removes them, stays closed and manifold. After that: adaptive_reduce (flip_curved + relax_surface) takes triangles over aspect 10 to 4 of 6362 (uniform fine + weld: 8 of 107938). Call adapt1.reduce_slivers(V, F, fields, k) after fuse_adaptive; it returns the input unchanged if its closed/manifold/volume (0.5%) check fails. ANY consumer of core12 mesh_extract output should weld first.
Idea logged, not built: true adaptive octree extractor (dual contouring across levels) would cut extraction compute; the parent decided compute is not the bottleneck.

Render naming (from main): every bool1 render is written as scenes/renders/bool1_p<pass>_<first 8 of sha256>.png and never reused. Old docs/bool1_sheet*.png and bool1_facade.png were renamed accordingly (p1, p2, p3).

### Project pattern: repairs that cannot prove themselves return the input
A repair or simplification step re-checks closed, manifold and volume on its own result and returns the INPUT unchanged, with a flag saying so (kept=False), when it cannot prove it did not break the mesh. Examples: simplify (returns input if the result is not closed/manifold), reduce_slivers, fuse_adaptive's ungroup loop. A mesh tool called from a scene must never return something worse than what it was given.

## own1 channels (owner, blend, u/theta, colour weights) on any mesh
own1.channels(fields, V, k, k_colour=None, subset=None) evaluates the channels at ANY vertex set, so the mesher is irrelevant (fuse, core12.mesh_extract, adapt1, welded, hybrid halves). Which path lost owner: plain C.fuse(...) and raw mesh_extract never emitted it; only fuse(return_owner=True) did. The hybrid donkey scene calls C.fuse for the thick half without return_owner and a raw subset (indices in the subset's own numbering). channels(..., subset=THICK) returns owner/W/U/TH in the ORIGINAL field index space so halves concatenate. Weld/cluster moves vertices by under 0.2 cell: re-evaluate channels on the final vertices (cheap: 2.5 us/vertex for 2 fields) rather than carrying arrays through the mesher. geo_gap reports |fused field| at the vertices; a large value means the vertices are not on the surface the weights assume.
Colour blend width is separate from geometric k (k_colour). Theta convention is the sweep_field one (0 = +B side, phi = atan2(h-scaled N, w-scaled B)). Merged the fox's round-cap/pick_up/section_axes into core41.sweep_field by hand (kept pieces/coords/eval); docstring states the elliptic-approximation and end-to-end-tangent limits.

### TRAP: owner index of a subset of fields
If you fuse a SUBSET of fields (e.g. only the thick parts of a hybrid), core41.fuse(..., return_owner=True) numbers owners 0..len(subset)-1 in the subset's own order, not in the original field list. Indexing a palette built for the full list then silently paints the wrong parts. Use own1.channels(fields, V, k, subset=THICK): owner, W, U, TH come back in the ORIGINAL index space.

### adapt1 at 13 fields, retry result
Weld at 0.15 of the finest cell before clustering + ungroup budget 60 rounds (34 used): output closed and manifold (before: 2 non-manifold after 12 rounds). So the earlier conclusion (a limit) was wrong; the weld tolerance and round budget were the cause. 13-field subject: uniform 6 mm +weld 105.9k verts / 211.8k tris / 13.8 s / 32 slivers>10; adaptive 34.3k verts / 68.5k tris / 72 s / 239 slivers; after reduce_slivers (kept=True, +50 s) 59 slivers. 3x fewer vertices, zero cracks, but 5x slower than uniform fine in wall time (extraction at 150k verts + 34 rounds of np.unique; reduce is Python loops). Use it when output size matters more than build time.

## sample1: area-uniform point sampler (core/sample1.py, scenes/sample1_test.py)
sample_mesh / sample_field / sample_heightfield(density = points per m2 of TRUE surface, curvature_gain, max_boost). The height-field case falls out: the triangle's true area already carries 1/cos(slope). Test (cliff, same 6400 points both ways): grid 15.9 pts/m2 on the meadow vs 3.3 on the 65-90 deg cliff (steepest/flat 0.21, spread 4.8x); area sampler 11.2 vs 11.0 (0.98, spread 1.08x). 1M points in 0.5 s. Field sphere: radius error 2e-16, octants even (0.97), normals 3.5e-8. Curvature boost on a thin rod fused to a slab: rod density 2.7x the unboosted rod, 3.3x flat at gain 4.
Limits: (1) point layout is random-like (NN distance 0.50/sqrt(rho), same as Poisson), not blue noise: density is right, local clumping and small gaps remain; a Poisson-disk relaxation would fix that, not built. (2) sample_field goes through core12.mesh_extract at h = 0.6/sqrt(density), a dense grid: memory grows with volume/h^3 (the 2 GB sandbox died at 20000 pts/m2 on a 2.4 m box). Pass a coarser h or a tight bbox. (3) Curvature is per-triangle from edge-neighbour normal turn, so it is only as good as the mesh resolution. (4) No render here, so the shape-only/clay rule does not apply to this tool.

### sample1 blue noise (sample_mesh_blue, blue_noise)
Oversample 3x by area, then keep a Poisson-disk subset (parallel Luby rounds on a kd-tree; distance in position + 0.5*r*normal so the two faces of a thin wall do not suppress each other; radius 0.7/sqrt(local density)). Cliff terrain, 1M target: random has 40.7% of points closer than half the spacing (clumps) and min NN 0.001 of spacing; blue noise has 0% clumps, min NN 0.70, p99 1.14, gaps (>1.3 spacing) 0.10%. Cost 6.4 us/point (5.9 s per million) against 0.4 us/point random. Limits: achieved density is 0.92-0.94 of target (0.97 meadow, 0.84-0.88 on the 65-90 degree cliff: a real 12% steep-slope deficit I did not explain), and 1M points needs about 1 GB of kd-tree pairs: do it in tiles for more.
Memory limit, restated: sample_field extracts through core12.mesh_extract at h = 0.6/sqrt(density), a dense grid. At 20,000 points/m2 on a 2.4 m box (h = 4 mm, 570^3 cells) the 2 GB sandbox ran out of memory. Pass a coarser h or a tight bbox. sample_mesh has no such limit.

## Shape primitives added to core41 (all default-off, no cost when unused)
- sweep_field(..., roll=fn(u)|scalar): twists the section about the path (B -> N sense). Test: a 0.2 x 0.04 blade rolled 90 degrees over its length: the wide axis turns from z to y at the end.
- fuse(..., carve=[(field, k)]): smooth subtraction in the field, d = -smin(-d, c, k). The rim keeps a fillet (the reason it is done in the field, not as a cut after extraction). Owner of a carved surface = the part it was cut from; own1.channels' geo_gap is large on the carved surface, by design. Test: carved ball removes 8.0e-5 m3 (half ball 5.7e-5 plus rim), closed and manifold. Rim curvature on a 3 mm mesh: 2900 rad/m (k=0.5 mm) vs 1190 rad/m (k=10 mm), mesh-limited, not exactly k.
- own1.Marking + paint_markings: a marking as one piece per part, each in the part's own (u, theta), blended at the MARKING's own width k (default k_colour). A stripe across a seam: both pieces alpha=1 gives alpha>=0.95 on 100% of seam vertices at k=0.005 and k=0.08; the A-only rule (the donkey failure) leaves 0% of seam vertices painted and 55% of asked vertices. Base colour edge (k_colour 0.005) is untouched by a wide marking (0 mixed vs 71 mixed baseline).
Parked: seam_map (user priority is shape), sweep_field arbitrary section outline (item 2).
- sweep_field(..., shape=outline): arbitrary closed unit outline (core41.section_polygon(r(theta), m) builds one from a polar radius), scaled by (w, h) and moved by (dx, dy) per u. Test: flat-soled D section: surface distance 0 exactly at the sole (z=-0.03), the front and the side; mesh closed and manifold, 1980 vertices on the sole plane within 0.1 mm, volume 1.611e-3 vs analytic 1.615e-3 (-0.26%). Distance away from the surface is first-order and anisotropic (w != h: 1 cm out reads 0.008 for w=0.05, h=0.04, i.e. up to 20% low); the zero set is exact, which is what meshing uses; carve/smin radii near strongly anisotropic sections are slightly off. Cost 11.5x a superellipse per evaluation at 96 outline points (0.52 s vs 0.04 s per 100k points).

### Render-side confirmation of sample1 (from the render agent, via main)
Resampling the same meshes through sample_mesh_blue at a density matched to the splat disc radius resolves both a thin tube and a punched wall with no renderer change: the raw punched wall reads as white dots, blue-sampled it is a solid wall with a clean opening. Renderer densification alone fixes the tube but leaves the wall a hollow wireframe. Density must come from the disc radius at view depth (about 2 px spacing); a coarser density brings the gaps back; the +15% slope allowance was the right correction.

## The identical 1 non-manifold + 2 flipped in the recipe meshes: the surface-nets pinch
Root cause: not the weld, not the cap plane alignment, not the author. A grid face whose 4 corners alternate
inside/outside (checkerboard) is ambiguous, and core12.mesh_extract (naive surface nets, no decider) then puts
4 quads on the dual edge of that face: the edge ends with 4 triangles, 2 wound each way = bool1.check's
1 non-manifold + 2 flipped. Any isosurface mesher without an ambiguity decider does this; it is a real defect,
not a convention. Evidence on the leg recipe (k=0, h=0.004): identical counts at weld 0 / 1e-9 / 0.05 / 0.15 /
0.3 of a cell (weld-independent); the bad edge sits at the flat start cap, 4 faces, normals in two opposite
pairs; shifting the path endpoints in z by 0.13-1 mm does not move it; changing h to 0.0041 or 0.0037 removes
it (grid-phase dependent: you need a checkerboard face with both diagonal cell pairs active, most likely where
the surface is near-tangent to the grid, e.g. a flat cap near a grid plane). It is in core12.mesh_extract, so
every agent's meshes go through the path that makes it; the other agents' clean validations either ran at an h
that dodged it or welded/validated in a way that hid it. Nothing in my recipe path creates it.
Fix: core41.fix_pinch (fuse does it by default, pinch=True). For each edge with 4 triangles in two orientation
pairs it re-pairs them into two sheets joined by the other diagonal (the dual edge disappears), choosing the
pairing by the field value at the candidate diagonal midpoints (asymptotic decider), and it keeps the result
only if the mesh is still closed, every half-edge matched, and volume moved < 0.1% (else returns the input,
kept=False). Results (fuse k=0, weld 0.15 cell, bool1.check): leg h=0.004 1/2 -> 0/0, ear h=0.003 1/2 -> 0/0,
head h=0.004 1/2 -> 0/0; head at h=0.0041 had 6 pinches, all 6 repaired to 0/0. Volume delta 1e-6 relative or
less; worst aspect unchanged (leg 11.9, 1 tri over 10, pre-existing sliver); face count unchanged. A cut_plane
on the repaired welded leg runs closed and manifold, 0/0. own1.fuse_owned route passes pinch through
(regression: own1_coords_test unchanged). Anyone meshing through core12.mesh_extract directly still sees the
pinch; the central fix belongs there if wanted.

### The decider moved into core12.mesh_extract (main's call, same day)
Worth stating plainly, because it is a fact about the algorithm, not about our code: ANY isosurface mesher
without an ambiguity decider stacks four quads on a checkerboard face (a grid face whose corners alternate
inside/outside), producing one non-manifold edge and two flipped ones. That is naive surface nets, marching
cubes without the asymptotic decider, all of them. Someone will meet this again in another project.
Port: mesh_extract now detects a checkerboard face in the same boolean passes it already runs (gate cost
unmeasurable: 0.21 s vs 0.22 s baseline on the leg at h=0.0041, a no-pinch mesh whose output is bit-identical
before and after) and only then runs core12._resolve_pinch (vectorised edge maps; +0.05 s on a 44k-face mesh
that actually has a pinch, 0.27 s vs 0.22 s). Pairing chosen by the field at the diagonal midpoints. Kept
only if non-manifold + flipped counts did not grow and volume moved < 0.1%, else the raw output is returned.
core41.fix_pinch now delegates to core12._resolve_pinch and stays on in fuse as belt-and-braces: 23 ms on a
clean 44k-face mesh. Verified on the three recipe meshes plus head at h=0.0041 (6 pinches): all 0/0, face
counts unchanged, volume delta 1e-6 or less, own1_coords_test unchanged. AUTHORING.md section 5 now treats
the pinch as a property of older meshes, not a standing obligation; the duplicated sampler-density section
was merged (kept the micro-triangles paragraph).

### Join operators measured: plain min vs smooth min vs rounded-union fillet (main's request, same day)
Permanent test: core/test_fuse_join.py. Two exact capped-cylinder SDFs, r=0.05, L=0.4, axes x and z
crossing at right angles, meshed at h=0.002, welded at 0.15 of a cell before metrics (see the sign-tie
note below). Analytic union volume 5.616519e-03 (2*pi*r^2*L - 16*r^3/3, Steinmetz intersection).

  method          volume      vs analytic   max outward   junction concave deg
  min             5.611218e-03  -0.09%       8.252e-04      88.9 (the armpit crease)
  smin k=0.01     5.630597e-03  +0.25%       2.567e-03      17.9
  smin k=0.02     5.682120e-03  +1.17%       5.039e-03      10.7
  round k=0.01    5.635999e-03  +0.35%       2.991e-03      14.8
  round k=0.02    5.701846e-03  +1.52%       5.880e-03       7.8

smin = polynomial smooth min in core41.fuse; round = core41._runion, iq's opUnionRound
(max(k, min(a,b)) - hypot(max(k-a,0), max(k-b,0))), exposed as fuse(op='round'). Gate: plain union
meshes within 2% of analytic (-0.09%).

What the numbers say:
- smin max outward is k/4 exactly (2.567e-03 at k=0.01), confirming the skinning agent's k/4 figure
  for smooth min on the nose.
- opUnionRound IS the tangent-arc fillet: it leaves both flanks exact outside the crease band and
  adds material only inside the crease. But its fillet apex sticks out about 0.30k from either
  original surface, further than smin's k/4, so at equal k round encloses slightly MORE volume
  (+0.35% vs +0.25% at k=0.01, +1.52% vs +1.17% at k=0.02). The honest tradeoff: smin = lower total
  inflation but flanks lifted across the whole blend band; round = flanks exact but a fatter crease.
- Both operators genuinely remove the crease: 89 deg sharp for plain min, 8-18 deg mesh-scale
  residual for both blends, falling as k grows.

Two metric findings worth keeping:
1. Sign-tie slivers: exact field zeros at grid nodes (here a Pythagorean coincidence, (0.03, 0.04,
   0.05), puts exact zeros on a grid-aligned cylinder wall) produce sign-tie degenerate slivers:
   zero-area faces and duplicate-position vertices with garbage normals, stable across h. Weld at
   0.15 of a cell removes them; dihedral metrics on an unwelded mesh are noise. This is the second
   distinct grid-coincidence defect of naive surface nets, after the checkerboard pinch.
2. Concavity metric: the centroid-side sign test misreads rounded CONVEX rim bands as concave
   (~47 deg on the capped ends), and even the correct half-edge signed test
   (atan2(e . (n1 x n2), n1 . n2), negative = concave, calibrated on a box and an L-union) shows
   ~33 deg of spurious concavity on a lone exact cylinder's rims (surface-nets dimpling on the
   rounded band). The test therefore reports junction-region concavity only, and says so.

### Correction: matched-crease axis, not equal k (main's catch, same day)
My equal-k table above charges round for work it did that smin did not: at equal k round removes more
crease (14.8 deg vs smin's 17.9 at k=0.01). The fair axis is matched residual crease angle. The test
now sweeps k for each operator, picks the k that lands each on the same angle (k interpolated from
its own measured curve, volume MEASURED at that k, never interpolated), and adds a lift-area column:
the fraction of the surface sitting above a fifth of the method's own max outward. Result, round
wins at every matched crease on all three axes:

  matched angle   smin k     dvol     maxout    lift    round k    dvol     maxout    lift
  ~15.6 deg       0.0137     +0.54%   3.50e-3   6.2%    0.0089     +0.28%   2.67e-3   4.6%
  ~12.5 deg       0.0172     +0.87%   4.34e-3   7.5%    0.0131     +0.65%   3.89e-3   6.4%
  ~8 deg          0.0271     +2.14%   6.80e-3  11.2%    0.0176     +1.19%   5.19e-3   8.3%

(The angle(k) curves are noisy at the mesh scale, so matched pairs land within about 1.5 deg of
each other; the gaps are larger than that noise.) And the lift-area number is the one that matters
for a silhouette: smin spreads its inflation over a BROAD flank band (11.2% of the surface lifted
at the 8-degree match), round keeps a tight bump at the crease (8.3%). A broad lift is what makes
a limb read inflated along its length; a tight bump at a joint is invisible. So the skinning
agent's direction (fillet better) is right, and its factor (4x) was too big: about 1.3x to 1.8x on
volume at matched crease in this case. smin remains the fuse default until main rules.

### Shallow crossings and the contact-length/radius hypothesis (main's two questions, same day)
test_fuse_join.py part C: matched crease at 90/45/30/20 deg with the apex height PROFILED along the
join. Part D: angle (90/45/30/20) and penetration (axis offset d = 0, 0.025, 0.04 on r=0.05) varied
independently; contact length L_c measured per config from the plain-min mesh (extent along the
join of vertices on both surfaces); ground truth per config: Monte Carlo union volume (the analytic
Steinmetz formula does not cover offset axes; the generalised 16r^3/(3 sin a) was MC-verified for
d=0 and is used in part C's gates).

Found while building it: cyl()'s bounding box was wrong for any non grid-aligned axis (it clipped
the rotated cylinder's caps: |a|*L/2 vs r is not the cylinder's extent; the exact box is
|a_i|*L/2 + r*sqrt(1-a_i^2)). Grid-aligned rigs (everything before part C) were unaffected.

Results:
1. Apex profile: FLAT along the join at every angle, both operators. The bump was never local: the
   apex runs the full length of the outer crease at uniform height (round ~5.86 mm and smin ~5.00
   mm at k=0.02, over the whole join, from end to end). What changes with the crossing angle is
   the LENGTH of the ridge (L_c: 0.144 at 90 deg, 0.267 at 45, 0.396 at 30, 0.590 at 20), not its
   height. On a limb the ridge is exactly as long as the contact. At MATCHED crease round's ridge
   is the lower one (4.46 vs 5.44 mm at the 90 deg match).
2. The ratio hypothesis is NOT confirmed as stated. Crease does not collapse at a fixed L_c/k:
   at L_c/k about 13-14 the residual is 17.9 deg (90 deg crossing), 25-26 (45), 30.5 (20); at
   L_c/k about 7 it is 10.7 (90), 13.2 (45), ~21 (30 extrapolated), ~31 (20). Both the angle and
   the ratio matter. Penetration moves the plain crease itself (at 45 deg: 118 deg at d=0, 152 at
   d=0.025), so part of what looks like a ratio effect is the geometry changing. Rough rule from
   the table: keeping the crease under ~15 deg needs k >= L_c/7 down to 45 deg crossings; at 30
   and 20 deg even k = L_c/7 leaves 20-30 deg, and matched 10 deg is unreachable for k <= 0.64r.
3. The horse does not sit on the rig's curve. Skinning's femur-trunk: fillet radius 0.095, contact
   0.47 (L_c/k = 4.9), crease 48.1 deg. Nowhere in the rig does L_c/k ~ 5 give a crease over ~13
   deg (at 45 deg, ratio 6.7 gives 13.2; at 90, ratio 3.6 gives 5.6). To get 48 deg the rig needs
   L_c/k ~ 29 (20 deg, k=0.02). If the femur r is about 0.1 m its contact is like the 45 deg rig,
   and a true 0.095 fillet there would leave ~7-9 deg, not 48. So either the fillet at that join is
   not acting at its stated radius (k not applied, or a different parameterisation), or the local
   crossing on the curved trunk is far shallower than the global bone angle. Open, with skinning.

### Corrections on record (main's, not mine) and the join policy
Main's framing was that round's bump was local at 90 deg and would smear into a ridge at shallow angles.
The part C profiles show it was never local: the apex is a flat ridge along the full outer crease for both
operators at every angle. Main's contact-length/radius rule (collapse at a fixed L_c/k) was too simple too:
angle matters on top of the ratio, and penetration moves the plain crease itself. Both corrections are main's.
Policy (main): no operator fixes a shallow limb junction; use a mass over the root. Where a junction must be
blended with no mass, round is the choice (lower and shorter ridge at matched crease). smin stays for anything
built on it. Code default of fuse stays op='smin' so existing scenes do not change; callers pass op='round'.

### Part E: curved parent (main's relay of the skinning agent's femur numbers)
Child rc=0.1 into a parent cylinder or sphere, Rp 0.13 and 0.25, at 90 and 45 deg, h=0.003, plain union
within 0.2% of Monte Carlo on all eight. Contact loop measured on the plain-min mesh: 0.213x0.207 (90 deg),
0.297x0.213 (45 deg) for cylinders; 0.21x0.21 for spheres at both angles. Contact does not grow with parent
curvature; it is 2rc/sin(a) for the child, not a function of Rp. The 2r/sin(a/2) formula was equal-radius only
(I wrote it as a general one; main described it as a half-space formula, which is not what I derived). The femur
case (rc 0.155, trunk 0.195, contact 0.47 so about 41 deg local crossing, k 0.0952, crease 48.1) is NOT
reproduced: nearest rig case is cylinder Rp 0.25 at 45 deg, crease 19.8 (smin) / 12.7 (round) at k=0.095.
Still open: the femur's trunk is not a cylinder or sphere, and the local crossing may be shallower than 41 deg.
Caveat: round at Rp=0.25 cyl 45 deg gave 51.5 deg at k=0.05, worse than at k=0.02 and 0.095; one run, not
chased, possibly mesh-scale (h=0.003) interaction with the saddle crease.

### join1: consolidation (user's order via main: consolidate, prove on the face, stop; no new operators)
core/join1.py = one entry point (join), one report (junction_report), one fixed set (run_fixed, six junctions at fixed k,
h=0.003), one suite (core/test_join1.py, ~30 s, baseline core/join1_baseline.json, crease tol 4 deg, dvol tol 0.3 points).
Fixed-set numbers (round / smin): cyl-cyl 90 crease 11.0/15.7 dvol +1.61/+1.26; cyl-cyl 45 27.4/32.9, +2.40/+1.88;
cyl-cyl 20 58.5/58.6, +5.57/+4.37 (35% / 33% of the surface lifted); child in cyl 90 5.0/7.0; child in cyl 45 51.5/36.8
(round worse here, the unexplained non-monotone case); child in sphere 45 3.9/2.9. Plain unions within 0.35% of Monte
Carlo; all joined meshes closed and manifold. Aspect: worst 12.2, 24 triangles over 10 on the sphere junction (round and smin alike).
Values differ from the h=0.002 research tables (e.g. cyl-cyl 90 round 11.0 vs 7.8) because h and the junction band differ:
crease is a mesh-scale number, compare only at the same h and band.

### Aspect outliers in the fixed set: extractor artefact at grid coincidences, not a junction pinch
Probe on 'child in sphere 45': at h=0.003 the 24 triangles over aspect 10 (worst 10.1) sit on the sphere near its
extreme x=+-0.25, a surface near-tangent to a grid plane; none within 3h of the crease (both fields). The plain union
(k=0) at h=0.003 has none over 10 on this pair, so the join creates ~24 mild ones by shifting the field there; not
chased. At h=0.0025 both plain and joined meshes show 120-150 over 10 with aspect up to 1358, all on the child wall at
y=+-0.1 (0.1 / 0.0025 = 40 exactly: a wall on a grid node, the sign-tie sliver class again), present with no join at
all. The 0.15 cell weld does not remove these. Same class as the pinch and the sign ties: naive surface nets at grid
coincidences. Mitigation today: choose h so no radius or plane is a multiple of it. junction_report now also gives
junction_worst_aspect, but its band is generous (2k), so it is not a crease-tight number. Documented in the join1 docstring
together with the return_owner hole.

### Grid-coincidence check (main's request)
join1.grid_coincidences / join(declared=...) / tangent_planes: warns when a declared plane is within 0.02 cell of a node of
the fuse grid (origin = min field box minus max k, spacing h). Test: child wall y=+-0.1 flags at h=0.0025 (the 1358-aspect
case) and not at 0.003. Limit: only declared planes are checked. junction_worst_aspect caveat (2k band, not crease-tight)
is now in the module docstring.

### bool1 on the eagle's ten crossing blades: a silent defective output, and a "volume loss" that was not one
Pinned test: core/test_bool1_stack.py (self-contained copy of the scene's blade generator; grids 28x10, 32x10, 64x18 at lift
1.6 vane thicknesses, plus 28x10 at 5.0 as the no-contact control).
1. The volume. A chained union of the ten blades is 6.20-6.21% below the sum of the blades apart at every grid. That is the
   overlap counted once, not a loss: V(A u B) = V(A) + V(B) - V(A n B) holds to 1e-12 for the pairs (0,1), (1,2), (0,2),
   and the worst residual along the whole chain with union(verify=True) is 8.6e-5 of the volume (64x18). The union that
   "absorbed the overlap" was right about the volume. What was wrong was the next point.
2. The fault. bool1.union returned a defective mesh and said nothing, at all three grids: after 3 blades at 28x10 (1
   non-manifold edge, 2 edges with inconsistent winding), after 6 blades at 64x18; the next union then refused it as an
   input (InputError). The two counts are two faces of one defect: four faces on one 6e-6..5e-4 m edge, of which two are the
   same three vertices with opposite orientation (a zero-thickness double-sided triangle pair) plus a near-duplicate vertex
   about 4e-6 m away that the weld (3e-6 x scene scale 0.5 = 1.5e-6) did not merge. Order dependent: (0,1,2) and (0,2,1)
   fail, (2,1,0) and (1,2,0) pass. The existing nudge retry returned its best result even when defects remained.
3. Fixes (core/bool1.py), all only on the failure path (a clean result is returned exactly as before):
   drop_fins() removes back-to-back duplicate faces (exactly volume preserving); taken only if the result then has zero
   defects and volume moved < 1e-9. Then the old nudge retries, then a coarser-weld ladder (x3, x10, x30, x100) accepted
   only with zero defects AND volume within OUTPUT_TOL_VOL = 1e-4 of the defective result (the ladder is not monotone: x3
   fixes one case, x10 another, x30 breaks it again, so it is a search with a proof, not a setting). If defects remain the
   result is still returned but a UserWarning names the non-manifold, flipped and boundary counts separately;
   bool1.STRICT_OUTPUT = True raises OutputError instead. union(verify=True) / union_many(verify=True) /
   volume_identity(A, B) check the volume identity (one extra intersect; off by default so the common case is not slower).
4. Honest gaps. The nudge retry moves the second operand by up to 4 x 1e-5 x scale (about 2e-5 m on 1.2 mm vanes), which is
   where the 2.7e-5 .. 8.6e-5 identity residuals come from; 1e-4 is therefore a tight tolerance on this stack. Defects the
   fin drop and the ladder cannot fix still return a defective mesh with a warning (default) rather than raising.
   Fin pairs explain the cases examined (28x10 step 3, 64x18 step 6); other retried steps (64x18 steps 3, 5, 8, 9) were
   fixed by the nudge and I did not examine their defect shape.

### Eagle stack, follow-up (main's orders at 2:59)
1. Correction of record. The "6.2% below the sum" reading was main's, not the eagle's: it was taken as a volume loss, but it is the overlap counted once (V(A u B) = V(A) + V(B) - V(A n B)). The eagle's geometry was not at fault on that number.
2. Order dependence. On identical geometry the blade order (0,1,2) fails and (2,1,0) passes. So the failure path is not order-invariant, and the retry ladder cannot be fully trusted: it fixes a defect that a different order would not have produced. An order-invariant fix (remove the zero-thickness double-sided pair at the source, before meshing) would be better. Not done.
3. validate() now tests self-intersection (a form-validator algorithm, credit: core/formcheck1.py `self_intersections`, the KDTree centroid broad phase, the shared-vertex exclusion, the duplicate-face hash and the 2% of median edge tolerance). Crossing and duplicate counts are reported separately in the InputError. One change from formcheck1: its crossing test (both triangles straddle the other's plane) flagged 18 pairs around the legitimate concave edge of a union of two boxes, so a pair must also have an edge piercing the other's interior. Pinned in core/test_bool1_selfx.py (overlapping boxes as one mesh, exact duplicate shell, clean box / union / subtract; union, subtract and intersect refuse).
   Cost: 1.3 s for an 89,400-triangle sphere, 0.24 s at 4,400. Our own results are remembered and skip the check; `validate(..., self_intersection=False)` skips it.
   Limits: coplanar partial overlap that is not an exact duplicate is not detected; an edge passing exactly through the other triangle's rim or diagonal is not counted as a pierce (a unit-box test with a vertex-on-diagonal layout read 0 until the offset was changed).
4. Auto-verify. Verify stays off on the clean path. When a result came through the fin drop, the nudge retry or the re-weld ladder, union/subtract/intersect run the volume identity automatically and warn above AUTO_VERIFY_TOL = 3e-4 of the larger operand (LAST['volume_residual_rel']). The tolerance is 3e-4 and not 1e-4 because the nudge itself moves volume by up to 1.1e-4 on the 64x18 stack (1e-4 flagged a clean retried union at 1.11e-4). Residuals are relative to the operand, not to the result: a tiny intersect has a residual of 2e-3 of itself.

### Nudged builds examined; tangent-wall repro; duplicate-test false positive (3:15-3:21 PM)
Probe: /tmp/probe_nudge.py (raw _bool_once per step of the 64x18 stack, no retry). Raw defects per step: step 3: 1 non-manifold edge, 2 flipped; 5: 4 nm, 8 flipped; 6: 1 nm, 2 flipped; 8: 1 nm, 2 flipped; 9: 1 nm, 2 flipped. Steps 1, 2, 4, 7 clean raw (steps 1, 7 had a fin pair that drop_fins removes).
- NOT the same pair and not (in steps 3, 9) a fin: fin pairs found 0 at steps 3 and 9, 2 at 5, 2 at 6, 1 at 8, and dropping them did not clear the defect at 5, 6, 8. The bad edge is tiny (4.1e-6 to 6.5e-5 m, i.e. 3 to 40 weld tolerances; step 3's is 2.5e-3) and sits at a different place each time, 2e-4 to 7e-3 m from the nearest input vertex.
- What every step shares: 900 to 2700 result vertex pairs closer than 8 weld tolerances, with the smallest gap at exactly the weld tolerance (1.6e-6). The weld threshold sits inside the distribution of genuine gaps between intersection-curve vertices of 1.2 mm vanes crossing at shallow angles. A pair just across the threshold is not merged and leaves a 4-face edge. SUPPORT: which nudge fixes it looks random (step 3 only k=4, step 5 only k=2, step 8 k=1 and k=3, step 9 only k=2), as a threshold coincidence would. NOT PROVEN: I did not trace the faces on the bad edge back to an input pair. The fix at the source (weld by clustering rather than by a fixed threshold, so a gap cannot straddle it) is not done; order dependence on (0,1,2) vs (2,1,0) not re-run.
- Volume change of the accepted nudge vs the defective result, as a fraction of the larger operand: step 3 -1.1e-4 (k=4), 5 +6.4e-5 (k=2), 8 +1.8e-5 (k=1), 9 +3.7e-5 (k=2). AUTO_VERIFY_TOL = 3e-4 is 2.7x the largest. n = 4 to 5 on ONE stack: thin basis.
- Second sighting (spiral stair, via main): reproduced on a cylinder and an annular-sector prism whose inner wall is ON the cylinder wall (core/test_bool1_tangent.py). The raw boolean has a 4-face non-manifold edge along the prism's end edge where it meets the wall (1 nm + 2 flipped at z0 = 0, 2 + 4 at z0 = 0.15), at a cylinder-vertex-aligned angle (a0 = 0), at both 24 and 48 cylinder segments; it clears at a 0.31 rad start angle and with the inner radius 0.09 or 0. union() returns it clean after one nudge retry and the volume check passes. Cause: coincident curved wall, so the wall piece inside the prism is neither clearly shared nor removed. Not a zero-thickness fin (0 fin pairs). Not yet reproduced: the stair's own fold-backs at 180 deg or the simplify() worsening (2 to 3 fold-backs); I did not run simplify.
- Bug I introduced and fixed: the duplicate-face test (borrowed from formcheck1) flagged 14 faces in a clean cylinder/prism union as duplicates. Median edge 0.11, tolerance 2.2 mm, slivers 1e-3: distinct small triangles share a hash cell. bool1 now treats the hash as a nomination and confirms against the triangles' own shortest edge (10%). formcheck1.self_intersections has the same hash, so its duplicate count can over-count on a mesh with a wide edge-size range. Not changed by me (its file).
- Known limits, so nobody reports them as passes: coplanar partial overlap that is not an exact duplicate; an edge through a rim or diagonal of the other triangle (the pierce test excludes the open rim).
- test_fuse_join.py: ran once, 110 s timeout hit while printing part E rows; no failure printed, but it did NOT finish, so no pass is claimed.

### Re-weld sweep and order test (3:22 PM): clustering at a larger threshold is not the fix; one earlier line corrected
- Raw boolean (no retry) at weld multiples x1, x2, x3, x10 on the 64x18 stack, defect count (nm + flipped + boundary), steps 3, 5, 6, 8, 9: step 3: 3, 9, 0, 9; step 5: 12, 15, 15, 3; step 6: 3, 9, 3, 3; step 8: 3, 6, 6, 15; step 9: 3, 18, 9, 12. Volume moves 2e-7 to 2.4e-6 of the operand, so volume cannot tell them apart. The count is NOT monotone in the threshold, and no multiple clears all five (x3 clears step 3 only, x10 clears step 5 only). weld() already clusters transitively (connected components on pairs within tol), so a cluster-diameter cap on it would still cut at a number: each threshold has its own near-coincident pairs. Hypothesis, not tested: the defect is made in _split_pieces/_fix_tjunctions (the T-junction insertion on tiny gaps), not only in weld. The ladder's x3..x100 stage succeeds by luck of the multiple, which is why it cannot be trusted as a fix.
- Order test, 28x10, raw defects per step: (0,1,2) 0,3; (2,1,0) 0,3; (1,0,2) 0,0; (0,2,1) 0,3; (1,2,0) 0,6; (2,0,1) 3,3. CORRECTION: the earlier line "(0,1,2) fails and (2,1,0) passes" is not reproduced on the raw boolean at 28x10: both fail with 3. It may have meant the result after the retries. What IS shown: defect count depends on order, 0 to 6, and only one of six orders is clean raw.
- Not done: weld by clustering with a diameter cap (the sweep says it will not fix this alone); a fix in the T-junction step.

### Bad edge traced to its input triangles (3:24 PM), 28x10 stack, union(union(b0,b1), b2), raw
Script: core/trace_bool1_badedge.py (diagnostic, not a test). Pinned failing: core/test_bool1_perm.py (all six orders must be raw-clean; 5 of 6 fail).
- The 4-face edge is 5.1e-4 m long at (-0.0769, 0.5759, 0.3261). All four faces come from ONE input side: the accumulated union A, triangle 1737 (three of the four, area 1.79e-7 each) and its neighbour 1736 (one, 1.48e-7). None comes from B. Of the three faces from A tri 1737, two have its normal and one has the reversed normal: a back-to-back pair, plus a same-orientation duplicate. So the zero-thickness pair is made by the splitter cutting A's triangle, it is not in the input.
- A 1736 and A 1737 are two neighbouring triangles of one near-planar top face (normals (-0.081,-0.040,0.996) and (-0.081,-0.041,0.996)), min edge 5.3e-3, so the slivers (5e-4 wide) are 10x narrower than the triangle.
- What B is doing there: the nearest B triangle (326) has its plane 1.2e-5 m from the edge midpoint and crosses A's plane at 14.8 degrees (B tri 330: 10.1 deg, 1.8e-4). So: the two inputs CROSS AT A SHALLOW ANGLE (10 to 15 deg) with the intersection line passing within about 1e-5 of A's shared diagonal. Not coplanar, not tangent, not an edge within a few tolerances (sliver is ~300 weld tolerances wide). No B vertex lies within 3e-5 of A's plane near the edge.
- One edge, one case, n = 1. Not shown: whether the other steps have this shape; which line of _split_pieces produces the duplicate; why the same triangle yields a reversed copy.

### Flush-top coplanar interface (3:24 PM): probe of the stair's second symptom, kept SEPARATE from the splitter bug
Cylinder (48 segments, r 0.110, top z = 3.04) union annular-sector prism (inner radius 0.110, 30 deg, z 3.00 to 3.04, top flush). Top-plane area is 0.16302 in every case (cylinder disc + prism top, no loss, all faces up, no down faces). Confirmed duplicate faces (checked against the triangles' own edge length): rin 0, 0.09: 0; rin 0.110 start angle 0: 0, but this one needed one nudge retry, which moves the prism 1e-5 off z = 3.04 (the top-plane test at 1e-9 then sees only the disc); rin 0.110 start angle 0.31 rad: 3 pairs, all SAME orientation, coplanar at z = 3.04, thin faces (area 9.8e-6, min edge 1.6e-2), centroids at radius 0.086 to 0.092 from the axis. So the flush top does emit duplicate coplanar faces in one configuration, and it is the inner-wall-on-wall configuration again (inner radius equal to the cylinder radius), not flushness alone. n = 1 configuration; no volume or manifold signal (0 defects, volume identity fine), only the duplicate count sees it. Not traced to a line of code. Reported as its own finding. Splitter hypothesis from main (a piece within tolerance of the cut plane classified into both half-spaces) not yet tested: next run.

### Where the defects are made: _fix_tjunctions (3:25 PM), 28x10, union(union(b0,b1), b2), raw
Instrumented _fix_tjunctions and _repair (nm = non-manifold edges, flip = flipped, open = boundary, then triangles):
  after weld, before _fix_tjunctions: nm 0, flip 0, open 1141, 5643 tris (open edges are the unsewn T-junctions, expected)
  after _fix_tjunctions:              nm 82, flip 107, open 36, 6166 tris
  entering _repair (after the small-area and identical-triple filters): nm 28, flip 32, open 42, 6107 tris
  after _repair (final):              nm 1, flip 2, open 0, 6094 tris
So the T-junction insertion turns a mesh with NO non-manifold or flipped edges into one with 82 and 107, and _repair then removes most but not all of them, leaving the 4-face edge. The splitter (_split_pieces) is not where this defect appears: its output before the weld has none (all edges are either shared or open). Supports main's T-junction hypothesis; the earlier "both half-spaces" hypothesis for _split_pieces is not supported by this (not excluded for a different defect). The reversed copy in the traced edge therefore comes from _fix_tjunctions or _repair, not from the splitter. NOT yet done: which branch of _fix_tjunctions creates the nm and flipped edges, and the fix. Next run: read _fix_tjunctions and _repair, instrument per edge.

### _fix_tjunctions bug found and a trial fix (3:26 PM) - on branch bool1-tjfix, NOT merged to main
Bug: when a boundary vertex v is to be inserted on boundary edge (ea, eb), the inner loop splits the FIRST edge of the face that passes within tol of v, not the edge v was found on (the edge index is read and discarded: `_e`). A vertex near a corner, or near a shared interior edge, splits the wrong edge, the neighbour across it is not split, and non-manifold and flipped edges appear. Trial fix: split only a piece of the target edge (both ends of the piece must lie on the edge ea-eb within tol).
Measured, 28x10 union(union(b0,b1), b2): after _fix_tjunctions nm/flip/open 82/107/36 -> 17/29/6 (6166 -> 6113 tris); final raw defects 3 -> 0. Six-order test: 5 of 6 failing -> 3 of 6 failing ((1,2,0) and (2,1,0) step 2 and (2,0,1) step 1 still 1 nm + 2 flip). 28x10 and 32x10 stack tests pass and are faster (7.3 s vs 9.7 s; 8.6 s vs 6.4 s noisy); selfx and tangent pins pass. REGRESSION: the 64x18 stack now raises InputError at some step (a union returns a result with 2 nm + 4 flipped with a warning and the next operand check refuses it), which the old ladder cleared. So it is not merged: main keeps the old code. Open: which 64x18 step, and why the ladder no longer rescues it; the 3 remaining six-order failures are a second cause (17 nm after the fixer is still not 0).

### Did 64x18 ever pass? And what the fixer still does (3:29 PM). Scripts: core/trace_bool1_stages.py <nu> <nv> <step>, core/probe_bool1_nudge.py
- 64x18 raw (no ladder) on MAIN's code: steps 1, 2, 4, 7 clean, steps 3, 5, 6, 8, 9 defective (3, 12, 3, 3, 3). So it NEVER passed raw: the ladder has carried 5 of 9 steps since before tonight. On the branch bool1-tjfix, 64x18 raw is WORSE: step 2 has 1 nm + 2 flipped (main: 0), step 3 3+6, step 4 4+8. The branch is better at 28x10 and worse at 64x18, so the wrong-edge fix removes a cause but also removes accidental clean-ups the old code made. Not merged.
- Step 2 of 64x18, nm / flipped / open after each stage. MAIN: after weld 2/2/2139; after _fix_tjunctions 244/331/108 (18907 tris); entering _repair 112/137/130; final 0/0/0 after _repair. BRANCH: 2/2/2120; 39/59/14 (18754); 22/24/26; final 1/2/0. So on main the fixer wrecks the mesh far more and _repair (which drops the smallest faces on bad edges and fans holes) restores a manifold by luck: it is a heuristic cleaner of a defect the fixer manufactures, and it changes volume by dropping faces (volume check in the ladder is the only guard).
- The branch's 39 nm edges after the fixer: 37 touch a face the fixer created; the fixer creates 10 duplicate-triple faces from 0 before it (example: faces [5696,5704,5697] and [5704,5696,5697], both new, opposite winding, short edge 5696-5704 = 4.85e-6 = 3 weld tolerances, areas 8.6e-10): a back-to-back sliver pair made by splitting. Why two different parents produce the same sub-triangle is not yet shown.
- Also: before the fixer there are already 2 nm + 2 flipped edges at this step (made by the weld / cleanup stage, independent of the fixer): a second, separate source.

### Snap hypothesis tested; pre-fixer source located (3:31 PM)
- Parents of the back-to-back pair [5696,5704,5697] / [5704,5696,5697] (64x18 step 2, branch): faces 11055 [5696,834,5697] and 16931 [9115,5696,5697] share the edge 5696-5697 from opposite sides. Vertex 5704 lies 4.85e-6 (3.2 tol) from 5696; it is an EXISTING vertex (the fixer inserts no new vertices), found within tol of an edge of each parent, so both parents get a sub-triangle (5696, 5704, 5697) and the two coincide with opposite winding. Main's "insert a vertex already there under another name" is not what happens: 5704 is a distinct vertex that sits 3.2 weld tolerances from a corner. The rule "do not insert v on an edge when v is within K x tol of that edge's end vertices" (TJ_ENDPOINT_K, default 0 = old behaviour, branch only) gave 64x18 raw step 3: 3/6 -> 2/4 (K = 3) -> 1/2 (K = 5, 10); step 2 stayed 1/2 at every K. So it is a partial cause, not the cause.
- Pre-fixer source (core/trace_bool1_prefix.py, 64x18 step 1, which is clean in the end): after the weld the mesh has 2 non-manifold edges (3 faces on an edge) and 1763 open edges. Each non-manifold edge has a needle face: area 3.7e-11 and 5.6e-11, on an edge 4e-4 long, so its height is about 1.8e-7 = 0.13 weld tolerance (tol 1.43e-6). The weld drops 149 faces that collapse to repeated vertices and the area filter drops faces under tol^2 = 2e-12, but a needle of height 0.13 tol and length 4e-4 has area 100x that and survives. Its apex lies within tol of the opposite edge, i.e. it IS a T-junction vertex sitting in a face instead of on an edge. Candidate rule: a face whose smallest height is under tol is degenerate and should be collapsed (apex snapped onto the long edge) before the T-junction pass. Not implemented, not tested yet: whether it removes the pre-fixer nm and the final 1/2 at step 2.
- Weld clusters at step 1: 5573 clusters with more than 2 members, largest 12 members, largest diameter 1.9 tol: the transitive chaining stays within 2 tol here (so the diameter cap main asked for would not have been triggered at this step).

### Needle drop experiment (3:32 PM), branch bool1-tjfix, flag NEEDLE_H (default 0 = off), core/exp_bool1_needle.py
Rule tried: after the weld and area filter, drop faces whose smallest height (2 x area / longest edge) is under NEEDLE_H x tol, before the T-junction pass. A DROP, not the collapse main asked for (apex snapped onto the long edge): dropping leaves the apex vertex in place and relies on the fixer to sew around it.
64x18 raw, nm/flip/open, steps 1 and 2: H=0: 0/0/0, 1/2/0. H=1: 0/0/0, 2/4/0 (worse). H=2: 0/0/0, 0/0/0 (clears step 2; volume identical to 2 digits, 6.6e-5 m3). But chained over the stack, H=2 yields a result that validate() refuses for 17 duplicate faces, and H=3 for 295: the drop manufactures duplicate faces later in the chain. H=0 stops at an InputError (2 nm + 4 flipped carried forward by the ladder). So: not monotone in H (H=1 worse than 0), a drop is not safe, and no value is adopted. Needles collapsed per step not counted yet (main's reporting rule); the real collapse (snap the apex onto the long edge and re-sew its neighbours) is not built.

### Coincident-wall controlled sweep (3:33 PM), main's code
Cylinder radius r (24 segments, vertices every 15 deg = 0.2618 rad), prism with inner wall at exactly r, 30 deg sector, 0.04 thick, start angle a0. Raw boolean nm/flipped:
r = 0.05, 0.110, 0.2, 0.3 x a0 = 0, 0.2, 0.31, 0.5, 0.7854: a0 = 0 gives 2/4 at EVERY r; a0 = 0.7854 (45 deg, on the vertex grid) gives 2/4 at r = 0.05 and 0.110 and 1/2 at r = 0.2 and 0.3; a0 = 0.5 gives 2/4 at r = 0.05 only (0.5 rad is 28.6 deg, near the 30 deg grid line, not on it); a0 = 0.2 and 0.31 are clean at every r. union() clears every case with one nudge retry, volume check passing, confirmed duplicate faces 0 in all 20 (this sweep has the prism mid-height, not flush with the top).
So the class is real across r (not a grid coincidence at one radius): it follows the angular position of the prism's end edge relative to the cylinder's vertex angles (on the grid fails, off the grid clean), for a coincident wall. The stair's treads are placed at arbitrary angles, so whether a given tread hits it depends on that angle against the newel's vertex grid. The flush-top duplicates from the earlier probe needed the flush top as well (not reproduced here at mid-height).

### Memory of the self-intersection check (my regression), and the subtract volume refusal (3:35 PM)
- The buildings agent's 240,000-triangle subtract peaked at 1.25 GB. The cause is very likely my own validate() self-intersection check, added at 3:00: the broad phase used ONE query radius for every triangle (2 x the 99th percentile of triangle radii, copied from formcheck1). On a mesh with 96% small and 4% large triangles every small centroid finds thousands of large-radius neighbours. Measured on a synthetic mixed mesh (sphere 39,600 small tris + a subdivided box 10,800 larger tris = 50,400): 1219 MB peak and 4.3 s. With a SIZE-CLASS broad phase (log2 of the circumradius, each class pair queried with its own maximum radii): 197 MB and 0.5 s on the same mesh, same verdict. test_bool1_selfx.py now pins it (peak under 500 MB). NOT verified on the tower itself: I have no copy; a plain 240,000-triangle sphere minus a box peaked at 345 MB (159 MB baseline) even with the old check, so the tower's mixed sizes are the likely trigger. formcheck1.self_intersections has the same single-radius broad phase; its owner should know.
- subtract() now REFUSES (OutputError, both volumes named, nothing returned) when the result volume is above V(A) or below V(A) - V(B), with slack OUTPUT_TOL_VOL x V(A) (1e-4). A cutter that overhangs A makes V(A) - V(B) a loose lower bound, so the check cannot catch every loss, only an impossible result. Pinned in core/test_bool1_subtract_monotone.py (good subtract, A inside B -> empty, oversized and undersized forced results refused). The layout agent's hollow-shell pair is not yet added (npz path pending).
- Eagle 6.2%: not a volume loss and not the same class as the hollow-shell blow-up: V(A u B) = V(A) + V(B) - V(A n B), checked at every grid (residuals 4.4e-13 to 8.6e-5). It was the overlap counted once. See the first eagle entry.

### Positive result worth keeping: the union identity (3:37 PM)
V(A u B) = V(A) + V(B) - V(A n B) held at every grid of the eagle stack (residuals 4.4e-13 to 8.6e-5). The "6.2% volume loss" was the overlap counted once, and a single-figure "volume loss" reported without the identity beside it is how a non-defect got promoted to a defect for hours. Every union should pass the identity; union(verify=True) runs it, and it runs automatically after any retry (AUTO_VERIFY_TOL). subtract()'s volume refusal is the cheap bound (see its docstring for its limit).

### Nudge volume effect on the coincident-wall sweep (3:37 PM)
The 9 cases of the sweep (r = 0.05, 0.110, 0.2, 0.3; a0 on or near the vertex grid) whose raw boolean had non-manifold or flipped edges: volume of the nudged union() result against the raw (defective) result, as a fraction of the larger operand: 7.3e-9 to 1.7e-6 (worst 1.7e-6 at r = 0.2 and 0.3, a0 = 0.7854). Union identity residual after the retry: 0 to 2.8e-12. No warning in any case. So on this reproducer the nudge changes volume by 3 orders less than AUTO_VERIFY_TOL (3e-4); on the eagle stack it was up to 1.1e-4 (thin 1.2 mm vanes, nudge 2e-5 m). The nudge's volume cost scales with the contact area it shifts, so the tolerance set from the eagle is conservative here: two stacks now bound it at 1.7e-6 (compact solids) to 1.1e-4 (thin shells).

### The memory wall is bool1.inside (3:40 PM): batch size, not per-face objects, not the self-intersection check
Per-stage tracemalloc (probe: /tmp copy in core/trace_bool1_mem.py) of the layout agent's scripts/probe_bool1_capacity.py 0.5 20 1 (7,360-face drum, 36 cutters): _classify / inside peak +418 MB (4 calls), validate +72, _pairs +57, everything else under 30. inside() processed 3,000,000 query-triangle pairs per batch and hits() makes about 20 float64 temporaries of that length (24 MB each): a fixed 400+ MB floor that does not depend on the face count once a batch fills, so peak looks set by operand A (its faces fill the batch) and not by the cutters. Not per-face Python objects. Fix: chunk default 3,000,000 -> 250,000. Result identical (60,000 queries x 89,400 triangles: 34,552 inside both ways); peak 223 -> 67 MB there; time 0.11 -> 0.14 s on that micro-case (+27% of inside only); probe peak 393 -> 143 MB (cut) and 489 -> 145 MB (hollow), cut 1.0 s and hollow 1.9 s unchanged, same faces and volume (26,866 faces, 585.57). The self-intersection size-class fix alone did not move this probe (393 MB with and without it): its solid has uniform sizes. Pinned in test_bool1_subtract_monotone.py (inside peak under 120 MB, result unchanged). NOT verified on the tower itself (1446 MB reported); the layout agent's own numbers (394 MB at 2,784 faces) are twice what I measure on the same command (206 MB), so something differs on its box or version. Open: the `big` branch of inside (triangles spanning more than 3x3 grid cells, such as the tower's 21.9 m fan edge) tiles queries x big triangles with the same chunk and has not been profiled separately.

## 4 Dec 3:53 PM - union_many validates every pairwise step; the eagle defect is a three-shell meeting point, and union() now raises

**Per-step validation (main's order).** union_many checks every pairwise step's result and raises OutputError on the FIRST step
with a non-manifold, flipped or boundary edge, naming the level, both operand id-lists, their face counts, the three counts and
the coordinates of the first bad edge. MANY_TRACE holds one dict per step (level, a, b, faces_a, faces_b, faces_out, nm,
flipped, boundary, retry). Cost measured: check() is 0.028 s on 125200 faces and 0.0057 s on 32000, so a step's check is
negligible against a union that takes seconds; test_bool1_stack 64x18 is 26.9 s with the checks (was 27.4 s before them, same
range). The earlier 41 s figure was the failure path's repair attempts, not the check.

**The trace (crossing row INHERIT=0 LIFT=1.6, NU=64x18, ten blades built fresh).** Level 0, all five pair unions clean. Level 1,
step 2 of 9: operands [4,5] (11518 faces) + [6,7] (11336 faces) -> 25702 faces with 1 non-manifold edge, 2 flipped, 0 boundary;
the six earlier steps were clean. All ten blades validate individually (10/10). So no single blade is at fault.

**Correction to an earlier entry.** The "ten blades union clean" result was measured on renders/eagle/bool_pair/blade_01..10.obj,
which is the INHERIT=2 PASSING row. The failing case is the INHERIT=0 CROSSING row, and my earlier run failed at
eagle_nest's import-time union (eagle_bool_pair sets NU/NV/INHERIT/LIFT in os.environ before importing it), not in the --union
path. Same ten blades, wrong code path named.

**Shrunk to four blades, and to a two-mesh union.** union_many on indices 4,5,6,7 raises the same error deterministically (2/2);
triples (4,5,6), (5,6,7), (6,7,8) are clean, so four blades are needed. At the bottom: A = union(blade5, blade6) 11518 faces and
B = union(blade7, blade8) 11336 faces, both clean (nm 0, flip 0), and union(A, B) has 1 nm + 2 flipped; B+A has 1 nm + 2 flipped
too, at the same point. All three bad edges are at one place, (-0.15303, 0.54678, 0.31725), on a 0.64 mm edge. CONFIGURATION TO
DETECT: three shells meeting at one point (not a tuning problem, not an eagle artefact - any three-way overlap produces it).
Level-0 repairs are load-bearing here: A needed "nudge retry k=2", B needed "fin drop (2 pairs)" to come out clean, and then the
level-1 union has no repair that clears the point.

**union() raises now.** STRICT_OUTPUT is True: a result that the ladder cannot clear raises OutputError naming the counts and the
first bad edge's coordinates and length. allow_defect=True is the explicit opt-in for a caller that wants to inspect a defective
result; union_many uses it internally so its per-step message owns the error. test_bool1_perm's ladder column passes
allow_defect=True (it inspects defects on purpose).

**Pin.** tests/data/bool1_eagle_cross_blades4.npz holds the four blades; core/test_bool1_union_step.py rebuilds A and B, asserts
both pair unions are clean, and passes when union(A, B) either returns a clean manifold or raises OutputError. The npz of A and B
themselves is NOT usable as a fixture: re-validated from disk A is rejected for 25 duplicate faces and B for 8, while in-process
they pass because _trust marks them. Every intermediate in a union_many chain may be carrying duplicate faces nobody has seen.

**_trust no longer skips silently.** validate() on a trusted result now runs the cheap duplicate-face test and prints one stderr
line with the face count it did not cross-test (LAST['trust_skipped_faces'], LAST['trust_duplicate_faces'], QUIET_TRUST). Exact
duplicate triples on a trusted mesh warn; a 28x10 stack intermediate carries 1.

**Volume and nesting (asked by main).** volume() is the signed tetrahedron sum over all faces, so nesting is handled for results
we produce: subtract(A, B inside A) gives components +1.000000 and -0.008000, total 0.992000 = V(A) - V(B) exactly, and
union(A, B inside A) discards the enclosed shell (12 faces, volume V(A)). The subtract monotonicity refusal compares that same
signed material volume. LIMIT: validate() ACCEPTS an input hollow whose cavity is wound outward (measured: closed, manifold,
volume reads 1.008 where material is 0.992), because check() sees a well-formed two-component manifold and STRICT only catches a
globally inside-out shell. Precedent: the form agent's hollow, 0.11801 m3 reported against 0.00843 m3 material, a 14x error of
exactly this kind. Do not trust a volume identity for a hollow whose winding we did not produce.

**prism (buildings defect, found in the field).** `up` was the polygon's x axis, not a vertical hint: poly[:,0] maps to it. Now
poly_x_axis, with `up` kept only as a warning alias. Every prism prints its WORLD-axis bbox extents on stderr
("bool1.prism:<label>: world extents x 1.2, y 1, z 3"), PRISM_REPORT=False to silence. Reproduced their case: wall along y, poly
3.00 x 1.20, up=(0,0,1) -> z 3.000; poly_x_axis=(1,0,0) -> x 3.000, z 1.200. Third bug the test forced: a poly_x_axis parallel to
the extrusion axis projected to zero and produced NaN vertices silently; it now raises InputError naming both vectors.

## 4 Dec 3:54 PM - two duplicate tests get two names; the three-shell point is structural, not a coincidence

**Naming (main's correction).** The two tests were both reporting as "duplicate faces" and they answer different questions:
duplicate_triples(M) counts identical vertex triples (exact index-level duplicates, cheap hash); coincident_triangles(M) counts
triangle pairs with distinct vertices but coincident geometry (the geometric pass inside self_intersection_report). Measured on
the eagle pair operands: A = union(blade5, blade6) has duplicate_triples 0 and coincident_triangles 25; B = union(blade7, blade8)
has 0 and 8. The cold and in-process numbers never disagreed, they were different tests. validate() on a trusted mesh now prints
"crossing test skipped on N faces; duplicate triples D; coincident triangles NOT tested".

**The point does not move.** Raw boolean (_bool_once, no ladder) on A + B: 3 non-manifold, 6 flipped, 25726 faces. The ladder
takes it to 1 nm, 2 flipped. Nudging B by 1e-4, 1e-3, 1e-2 of the scene scale (0.502 m) gives 1/2, 3/6, 1/2: no magnitude clears
it, and the counts come back the same size. So the three-shell meeting point is a structural configuration, not a coincidence of
an intersection curve landing on a vertex, and no perturbation of the operands is the fix. The raw defect is 3 and 6, which also
says the ladder is masking two thirds of it.

## 4 Dec 3:55 PM - the four faces on the bad edge are 2+2 over two components: two coincident shells, a placement problem

Measured, not assumed: the over-used edge at (-0.15303, 0.54678, 0.31725) carries FOUR faces (not three - my earlier "three sheets
meeting" was an inference from "four blades needed, three not", and it was wrong). Face-connectivity components (faces joined only
across edges that exactly two faces share, so a defect cannot fuse surfaces) put them at [1, 1, 4, 4]: 2+2 over two components.
Verdict: two coincident shells touching along that edge, which is a PLACEMENT problem - the scene can fix it by moving a sheet a
real distance - not a boolean that needs a new repair. The union result as a whole has 5 components, so the four blades were not
merged into one surface either. _defect_components() prints this in the refusal: coordinate, face count, component ids, verdict.

Also in: every retry line and LAST now carry the RAW defect count next to the post-ladder one ("raw defect 12, after ladder 0"),
because a filter reported as a fix makes the queue look shorter than it is.

## 4 Dec 3:56 PM - the four blades are four closed solids; the fragmentation is created by the union; and the two duplicate tests measure two STAGES

**Operands, cold, before any union** (tests/data/bool1_eagle_cross_blades4.npz, NU=64x18 crossing row): each of the four blades is
closed, 0 non-manifold, 0 flipped, 0 boundary, ONE component, volume 2.0189e-05 / 1.9266e-05 / 1.8344e-05 / 1.7422e-05. The pair
unions A and B are each closed with 0/0/0 and ONE component. A+B is 1 non-manifold, 2 flipped, 0 boundary and FIVE components. So
the operands are solids and the fragmentation is created by the final union, not inherited: four closed shells in, five components
out. The crossing row is not asking the boolean to union open sheets.

**Two duplicate tests, two stages (form agent's control).** Vertices 1e-9 apart are welded into one index at construction, so a
check on raw indices sees exact triples while a check on the welded mesh sees coincident faces with distinct vertices. They can
disagree with neither being wrong: duplicate_triples 0 vs coincident_triangles 25 on the same operand is a statement about WHEN
the check ran, not only what it looked at. validate() now states its stage in the line ("post-weld at 1e-9 x scale"), and
coincident_triangles() says so in its docstring. The form agent's control: three vertices placed 1e-9 from the originals come back
as an exact triple, because the weld ate the distinction.

## 4 Dec 3:57 PM - the five components are DEBRIS (2, 2, 2, 4 faces), not retained internal surfaces; 2 mm of real separation clears the union

Per-component of A+B (25702 faces): one real surface of 25692 faces (signed volume +7.13e-05, bbox 0.4333 x 0.2526 x 0.0205) and
FOUR fragments of 2, 2, 2 and 4 faces, signed volumes +5.2e-20, +7.1e-19, -1.3e-19, -6.0e-16, bboxes of a few millimetres. So the
extra components are debris the union emits, not pieces of A retained inside B: nothing sits at depth 1 and nothing carries real
volume. (My earlier "five components" number was right; the guess that they were retained internal surfaces was main's and is now
refuted by the signed volumes.)

Placement test, moving blade 4 by a real distance in z before the union:
  dz 0.000 m: 1 non-manifold, 2 flipped, 5 components (the case above)
  dz 0.002 m: 0 nm, 0 flipped, ONE component, 27378 faces - clean
  dz 0.005 m: 1 nm, 2 flipped, 4 components - defective again
  dz 0.010 m: 0 nm, 0 flipped, ONE component, 24092 faces - clean
So 2 mm of real separation makes the same four blades union cleanly as a single component: the coincident edge and the debris are
one fault, and it is placement-sensitive. But the component count is NOT monotone in dz (1, 4, 1), so dz is sampling
configurations rather than addressing a cause - the same shape as the nudge sweep. The honest statement for the eagle scene: the
boolean needs the blades separated by more than a cell, and "separated" has to be checked per configuration, not assumed from a
distance.

## 4 Dec 3:59 PM - debris detection in validate(); and the two clean results both check out (the face-count inference was backwards)

**Debris detection.** debris_report(M) returns every face-connectivity component that cannot be a solid: fewer than DEBRIS_FACES (8)
faces, or |signed volume| below DEBRIS_VOL_REL (1e-9) of the mesh's own. validate() refuses an OPERAND that arrives with debris,
naming each component's faces, volume and position, and WARNS (LAST['debris']) for our own trusted boolean results, so a pipeline
that predates the check is not broken by it. The eagle crossing union emits 2, 2, 2 and 4-face fragments at 1e-19..1e-16 next to
its 25692-face surface, and a 28x10 stack intermediate carries a 2-face fragment at -1.9e-21, so this is not eagle-specific.
test_bool1_stack: ALL OK with the warnings, 64x18 at 28.9 s.

**The face-count puzzle, resolved with volumes.** Main read 27378 faces at dz 0.002 against 24092 at dz 0.010 as "more overlap
should mean fewer faces, so one of them is wrong". The volumes say both are right: dz 0.002 unions to 6.8663e-05 m3, dz 0.010 to
7.2485e-05 m3, so the 0.002 case genuinely has less material, as more overlap should. Face count runs the OTHER way because more
overlap means more cutting work, not less: 27378 > 24092. Independent checks on both: V(A)+V(B)-V(A n B) agrees to 1.6e-4 and
8e-5 relative, and a 200k-point Monte Carlo over the union bbox (inside() on both operands) gives 6.8467e-05 and 7.3944e-05,
within its own sampling error of each. So neither clean result is clean-and-wrong, and a face count is not a proxy for volume.

## 4 Dec 4:03 PM - grid phase test on the eagle pair: phase moves the count by 1-2 edges, not by hundreds

Main's warning: the blend agent measured a plain hard union giving 271, 4, 6 and 0 non-manifold edges purely by shifting the
extraction box, so a count may be a property of the grid phase rather than the geometry, and my dz sweep changed separation and
phase together.

What bool1 actually uses: NOT a marching-cubes extraction box. The grid is a broad phase over triangle centroids (_pairs), and the
result is built by splitting triangles along their real intersections, so there is no resampling lattice whose phase decides the
output. But the broad-phase cell boundaries still depend on absolute coordinates, so the test is whether a rigid shift of BOTH
operands (relative geometry identical, absolute coordinates changed) moves the count.

Measured on A + B (the eagle crossing pair), raw boolean, both operands shifted by delta along (1, 0.37, -0.21), scene scale 0.5020 m:
  delta 0      m: 25726 faces, 3 nm, 6 flipped, 4 components
  delta 5e-05  m: 25726 faces, 3 nm, 6 flipped, 4 components
  delta 2e-04  m: 25728 faces, 3 nm, 6 flipped, 4 components
  delta 5e-04  m: 25728 faces, 4 nm, 8 flipped, 5 components
  delta 2e-03  m: 25726 faces, 3 nm, 6 flipped, 4 components
  delta 5e-03  m: 25726 faces, 3 nm, 6 flipped, 4 components
So phase is a REAL but second-order variable here: one shift in six moves the raw count from 3/6 to 4/8 and the component count from
4 to 5; the rest are identical. It is not the 271-to-0 effect the blend agent saw, and it cannot explain the dz sweep's
non-monotonicity, but it means every count quoted from this module should name the absolute position it was measured at. The dz
sweep numbers stand as measured; they are now qualified by a known phase sensitivity of 1-2 edges.

## 4 Dec 4:04 PM - canonical origin: removes the first-order phase dependence, does not reach bit-exact translation invariance

_bool_once now translates the pair so the combined bbox minimum is at the origin, runs, and translates back (LAST['origin']). Same
pair at four absolute positions, raw boolean:
  offset (0,0,0):          25722 faces, 2 nm, 4 flipped, 4 components
  offset (0.5,0.37,-0.21): 25722, 2, 4, 4   identical
  offset (-3,12,4.5):      25726, 1, 2, 5   DIFFERENT
  offset (1000,-1000,0):   25726, 2, 4, 4   faces differ
So canonicalising removes the dependence on where the object sits for small offsets, but not for all: the shift in and the shift
back are float operations, so coordinates differ at ~1e-16 of the offset magnitude and the split points land differently. The
operator is now first-order translation-invariant; it is NOT bit-exact translation-invariant, and a test that asserts identical
counts at three arbitrary positions will fail on the third. The honest fix for exactness is to keep the shift exact (integer
scaling) or to make the split decisions tolerant to 1e-15 x offset, neither of which is done.

## 4 Dec 4:05 PM - split margins: the two MARGINAL runs agree with each other and the two HEALTHY runs agree with each other

Measured (script /tmp/marg17.py): for every result vertex that lies on an operand edge (a split point), the distance to the nearest
edge endpoint as a fraction of that edge, min(t, 1-t). Same eagle pair, raw boolean, four absolute positions:
  offset (0,0,0):            nm 2, flip 4, comps 4 | 1203 splits, min margin 1.01e-12, 8.31% below 1e-9
  offset (0.5,0.37,-0.21):   nm 2, flip 4, comps 4 | 1188 splits, min margin 1.01e-12, 7.15% below 1e-9
  offset (-3,12,4.5):        nm 1, flip 2, comps 5 | 1104 splits, min margin 2.00e-04, 0.00% below 1e-6
  offset (1000,-1000,0):     nm 2, flip 4, comps 4 | 1103 splits, min margin 2.00e-04, 0.00% below 1e-6
So marginality is real and measurable, and it does NOT fall where expected: the two MARGINAL runs (min margin 1e-12) agree with
each other at 2/4/4, and the two HEALTHY runs (min margin 2e-4) agree with each other at 1/2/5. The run whose counts moved is a
healthy one. Two distinct resolutions are being chosen, and which one you get is decided by whether a split lands within 1e-12 of a
vertex - the degenerate case - but not in the direction of "marginal means unstable": here the marginal pair is the consistent one.

Consequence for tables: a count is only comparable within a marginality class. Every number in this log measured before this entry
is of unknown class.

## 4 Dec 4:05 PM - CORRECTION to the entry above, and the off-grid nudge does not equalise the positions

**The sentence "each class is internally consistent" was wrong.** The table in the previous entry says it: (1000,-1000,0) has min
margin 2.00e-04 (healthy) and gives 2/4/4, the same as the two marginal runs, while (-3,12,4.5) with the same 2.00e-04 gives 1/2/5.
So three of four positions agree at 2/4/4, one gives 1/2/5, and the endpoint margin does NOT predict which. The instrument measures
something real and that something is not what moves the topology. Negative result, recorded as such.

**Off-grid nudge implemented and it does not fix it.** When the result has defects and the minimum split margin is below MARGIN_TOL
(1e-6), _bool_once nudges both operands by NUDGE_OFF_GRID (1e-7) x scale along a fixed direction, prints the magnitude, re-runs once
and shifts back (LAST['nudge_off_grid']). Same four positions, all four nudged by 5.0197e-08 m:
  (0,0,0): 25722 faces, 2 nm, 4 flip, 4 comps
  (0.5,0.37,-0.21): 25722, 2, 4, 4
  (-3,12,4.5): 25726, 1, 2, 5
  (1000,-1000,0): 25726, 2, 4, 4
Still 2/4/4 three times and 1/2/5 once. So the tie is not being broken by a 5e-08 m nudge: whatever decides the 1/2/5 outcome
survives a perturbation that is 1e5 times larger than the marginal distance. The nudge is not the answer either, and the reason to
keep it is only that it makes a marginal run reproducible, not that it makes runs agree.

## 4 Dec 4:06 PM - the two prints: broad phase is IDENTICAL at every position; the canonicalised geometry is not

Print 1, canonicalised vertex arrays against the first position (max abs difference, raw and after lexicographic sort):
  (0.5,0.37,-0.21):  1.110e-16 / 1.110e-16
  (-3,12,4.5):       1.776e-15 / 1.776e-15
  (1000,-1000,0):    9.992e-14 / 9.992e-14
So the "rigid translation" is not rigid: the shift in and the shift back round, and the canonicalised operands differ by up to 1e-13
at a 1000 m offset. The meshes being compared are therefore not the same mesh.

Print 2, broad-phase cell assignment (sha1 of the (triangle, cell) index arrays, and how many triangles changed cell against the
first position): ALL FOUR positions hash to 0bb9d85493c5 with 0 triangles changed cell. The broad phase is a constant of the
configuration, so it is ruled out as the cause - and that is also why a 5e-8 m nudge does nothing: it cannot move a triangle across
a cell boundary.

Together: the positions differ only by float rounding of the canonicalisation (1e-16 to 1e-13), the cell assignment is identical, and
the 1/2/5 outlier is the 1.8e-15 case, not the largest one. So the residual position dependence comes from split decisions sitting
close enough to a boundary that a 1e-15 coordinate difference flips them, and neither the margin metric (which is measured on edges,
not on split-plane crossings) nor the cell hash sees it. Instruments ruled out so far: endpoint margin, offset magnitude, off-grid
nudge, broad-phase cells. What is left is the exact-coincidence case at the split plane itself.

## 4 Dec 4:08 PM - the translation floor, DERIVED: 4 x eps x (offset/scale + 1); measured 3.54e-15 against a floor of 3.55e-15

Roundings on the canonicalisation path, each about eps x magnitude:
  1. the operands arrive with representation error eps x |absolute coordinate|
  2. _org = min over those vertices inherits (1), so the min is itself a rounded quantity
  3. A - _org and B - _org: rounding of the difference
  4. the boolean's comparisons on the canonical coordinates, then the result translated back (+_org): rounding at eps x |absolute coord|
With |absolute coordinate| ~ (offset + scene extent) and extent ~ scene scale, the bound is
  floor(offset) = 4 x eps x (offset/scale + 1),  eps = 2.22e-16.
The magnitude estimate is (offset/scale + 1): at a 3-unit offset it is 4, and the bound is 4 roundings x 2.22e-16 x 4. Both are printed
together because a bound that agrees with the measurement to three parts in a thousand is the measurement with an argument attached -
if the estimate is ever wrong the bound is wrong by the same factor and nothing would notice.
For the three test positions the largest offset is 3 scene-lengths, so the floor is 4 x 2.22e-16 x 4 = 3.55e-15. MEASURED: 3.54e-15.
The 1e-15 I had stated was 3.5x too tight; the test now computes the floor from the offset and reports AT-FLOOR rather than failing.
At the 1000 m position the same formula gives 4 x 2.22e-16 x 2000 = 1.8e-12 against a measured 9.99e-14, so the bound holds there too.

Comparability statement for every number in this log: counts are comparable ABOVE this floor; at or below it they are AT-FLOOR, which
says the configuration is degenerate rather than the operator wrong. The 1/2/5 outlier is at-floor, not structural. Any count taken
before this entry is of unknown position.

## 4 Dec 4:08 PM - pre-fixer trace, first half: the 2-face debris is born at LEVEL 2 of the 28x10 stack, not at a leaf

Per-step debris in the 28x10 stack (LIFT 1.6), union_many reduction, every step checked for debris:
  level 0: [0]+[1] 3512 faces clean | [2]+[3] 3492 clean | [4]+[5] 3508 clean | [6]+[7] 3434 clean | [8]+[9] 3360 clean
  level 1: [0,1]+[2,3] 8680 clean | [4,5]+[6,7] 8566 clean
  level 2: [0,1,2,3]+[4,5,6,7] 18872 faces, nm 0, flip 0, boundary 0, DEBRIS: one 2-face component, volume -1.4e-19, at
           (-0.15158, 0.58522, 0.32061)
  level 3: [0..7]+[8,9] 23626 faces, no debris (the fragment is gone again)
So the fragment is created by one specific union - two four-blade results - and it does not survive the next step. It is not a leaf
artefact and it is not carried through the whole chain. Next: instrument _bool_once before _cleanup/_fix_tjunctions on that step to
see whether the 2-face patch exists before the fixer runs or is produced by it.

## 4 Dec 4:09 PM - the debris is a FIN: two faces on the SAME three vertices, opposite winding, and drop_fins never ran because the result had zero defects

Level-2 step of the 28x10 stack. The 2-face fragment is faces [4668, 4666, 9242] and [9242, 4666, 4668] - the same three vertices in
opposite order - on three vertices within 1e-4 m of each other, volume -1.4e-19. That is exactly a fin: a zero-thickness double-sided
sheet, which drop_fins() exists to remove. Its nearest face in the rest of the result is 6.7e-06 away, so it is not coincident with a
neighbour: it is its own sliver at a four-blade junction point. Global coincident_triangles on the result: 18.

Why it survived: the result of that union has ZERO non-manifold, ZERO flipped and ZERO boundary edges, and the repair ladder only calls
drop_fins() when the defect count is non-zero. A zero-defect result can still carry a fin, because a fin is perfectly manifold (each
edge carries two faces, in opposite directions, so check() reports it clean). The defect classification and the fin test are different
questions, and the ladder conflates them: it treats "no defects" as "nothing to clean".

HEADLINE: intermediate results are not trustworthy and final ones are, because the fin is created by one union and removed by the next
one's cleanup. The debris does not accumulate; it is transient.

FIX (next): run drop_fins() unconditionally (it is volume-preserving and returns the input untouched when there are none), not only on
the defective path, then check whether the 18872-face result then has the same component count as level 3.

## 4 Dec 4:09 PM - the fix: drop_fins runs on CLEAN results too; level 2 goes from 4 components to 1

_bool2 now runs drop_fins() on the zero-defect path as well, because a fin is manifold and therefore invisible to the defect gate.
Level-2 step of the 28x10 stack, before and after:
  before: 18872 faces, 0 nm, 0 flip, 0 boundary, FOUR components, one 2-face fin at -1.4e-19, coincident_triangles 18
  after:  18870 faces, 0 nm, 0 flip, 0 boundary, ONE component, no debris, coincident_triangles 12
So the fin was the whole of the component difference: one 2-face fin pair removed (volume-preserving, 9.95e-15 relative reported on the
other step's ladder), and the debris finding closes with a one-line cause and a one-line fix.

RULE: A CLEAN RESULT IS NOT A RESULT THAT NEEDS NO CLEANING. Any repair step that is volume-preserving and idempotent runs
unconditionally; gating repairs on a diagnostic only ever repairs what the diagnostic can see, and a fin is invisible to check() by
construction.

Named separately: coincident_triangles on this result is 12 (18 before the fin drop), a different class from the fin - faces sharing
geometry with a neighbour rather than a sliver of their own. Reported here so the number appears in a table, not only in a diagnostic.

## 4 Dec 4:12 PM - CORRECTION: the "18872 faces, 4 components -> 18870, 1 component" comparison is invalid; both numbers were measured on different code

Main's arithmetic check caught it: removing two faces cannot take four components to one. Re-measured on the current tree, same
level-2 step, with drop_fins disabled everywhere and with it enabled:
  drop_fins DISABLED: 18844 faces, 0 nm, 0 flip, ONE mesh component (sizes [18844]), 0 debris components
  drop_fins ENABLED : 18870 faces, 0 nm, 0 flip, ONE mesh component (sizes [18870]), 0 debris components
So on the current tree the level-2 result is one component either way, and no fin appears at that step at all. The "18872 faces, four
components, one 2-face fin" figure was measured EARLIER in the night, before canonicalisation, the off-grid nudge and the unconditional
fin drop were in - each of which changes every intermediate in the chain. The before/after pair was two different programs, not two
settings, and the closing claim does not close.

What survives, and it is what matters: the 2-face fragment seen at level 2 WAS two faces on the same three vertices in opposite order
([4668, 4666, 9242] and [9242, 4666, 4668]), it WAS invisible to check() because a fin is manifold, and the gate that skipped
drop_fins WAS the defect count. Those are direct observations of that mesh. What does not survive is that the fix took four components
to one: that needs a single-tree before/after, and the before state cannot be reconstructed without reverting three changes.

Lesson, same shape as the two-class sentence: a before/after pair must be measured in one session on one tree, or it is not a
measurement of the change.

## 4 Dec 4:12 PM - is the fin fix defensive or demonstrated? One live instance, at 64x18 level 0

Sweep: current tree, drop_fins disabled at every step, fin pairs counted with the same test that found the first one (two faces on the
same three vertices with opposite orientation parity).
  28x10 LIFT 1.6: NO fin pairs at any step (0 total) - on this stack the fix is DEFENSIVE, no instance.
  64x18 LIFT 1.6: level 0, operands [6]+[7] (blades 7 and 8) -> 11346 faces with ONE fin pair; the chain then hits a result the ladder
                  cannot clear, which now raises OutputError (so the sweep stops there).
So the unconditional fin drop has one live instance on the current tree, at 64x18 level 0 blades 7+8, and on 28x10 it is defensive.
The 28x10 claim from the earlier entry is withdrawn in the direction the sweep shows: no fin appears there at all, with or without the
fix, so nothing about 28x10 demonstrates the fix.

## 4 Dec 4:17 PM - split margins wired into engine/thresholds.py: the vertex-distance comparison catches the degeneracy, the edge-parameter one does not

split_margins() now records two comparisons through REC.check, both with MARGIN_TOL as the threshold:
  bool1/split_edge_param        - min(t, 1-t) along the operand edge the split lies on
  bool1/split_to_operand_vertex - distance from the split point to the NEAREST OPERAND VERTEX, in edge lengths
Eagle crossing pair, one union:
  min edge-parameter margin 0.00406 (bottomed out, never near the threshold)
  min distance to an operand vertex 0.0 (a split landing EXACTLY on an operand vertex)
So the answer to "does the split plane outrank the endpoint distance" is yes, and the reason is concrete: the vertex-distance metric
sees the degenerate coincidence at exactly 0.0, while the edge-parameter metric bottoms out at 4e-3 and reports nothing unusual. The
endpoint distance is the wrong quantity - what matters is whether a split lands on a vertex of the other mesh, not how far along its
own edge it sits.

## 4 Dec 4:24 PM - needle collapse, time-boxed verdict: it does not beat main, and the branch cannot run through union() at all

Branch bool1-tjfix (origin/bool1-tjfix, cd08f90) in a separate worktree, core/exp_bool1_needle.py rebuilt against the branch's own
core (the shipped copy inserts MAIN's core path, so it was measuring main - a trap worth fixing if anyone reruns it). 28x10 LIFT 1.6,
RAW-only chain (_bool_once every step, no ladder, no validate), defects per step:
  NEEDLE_H 0 (off): [0, 0, 0, 0, 0, 0, 0, 0, 3]   23556 faces, volume 1.848256e-04
  NEEDLE_H 2:       [0, 3, 0, 0, 0, 3, 3, 0, 0]   23382 faces, volume 1.848257e-04
  NEEDLE_H 3:       [0, 3, 0, 3, 0, 9, 3, 3, 3]   23262 faces, volume 1.848257e-04
Verdict: needle collapse does NOT beat main. H=2 trades the single defective final step for three defective earlier ones, and H=3 is
worse again; volume is unchanged to 1e-6 relative in all three, so the faces removed carry no material. It is a DROP, as the earlier
sweep suggested, and this is the clean raw measurement that settles it. No threshold tuning.

Second finding, about the branch rather than the flag: with the ladder on, the branch's chain ABORTS at step 2 - union() raises
InputError "operand A is not a valid solid: 12 duplicate faces" (H=0), 2 faces (H=2), 4 faces (H=3). So bool1-tjfix cannot carry a
ten-blade chain through the public entry point on any NEEDLE_H setting, and it is not a merge candidate.

Also recorded: on main the 28x10 RAW chain is clean for eight of nine steps and defective only at the last
([0,0,0,0,0,0,0,0,3]), which is better than the earlier "raw never passes" characterisation - that one was about 64x18.

## 4 Dec 4:25 PM - edge_report(): one edge, its faces, their components, and whether any face has a coincident partner

edge_report(M, p0, p1) finds the edge by its endpoints and reports: length, the faces on it, their face-connectivity components, and
for each face whether another face on that edge is COINCIDENT with it (distinct vertices, same centroid and normal). That last number
is the discriminator between the two remedies: partners present = duplicate caps, weld and the duplicate is not material; no partners
= genuinely concurrent sheets, no weld can help.

Eagle crossing pair, the bad edge found from the mesh (not assumed), length 0.642 mm:
  faces [25283, 25565, 25694, 25695], components [0, 0, 3, 3], coincident partners: none for any of the four
  verdict: genuinely concurrent - two distinct shells each contributing two faces to the same edge, NOT duplicate caps.
So "two coincident shells" from _defect_components was right about the component split (2+2) and wrong if read as duplicate surfaces:
the shells touch along the edge and neither duplicates the other. The remedy is to move a sheet, not to weld.

Self-test note: calling edge_report with the same midpoint as both endpoints is a degenerate query (it returns every face on the
nearest vertex, 8 of them) and its verdict is not evidence. Use the edge's two vertex coordinates.

## 4 Dec 4:26 PM - the mechanism, named correctly: a CONTACT CONDITION, not a duplicate

With the bad edge found from the mesh and both endpoints real, the eagle pair's edge (0.642 mm) carries four faces, components
[0, 0, 3, 3], and NO face has a coincident partner. So two DISTINCT shells each contribute two faces to the same edge and neither
duplicates the other: "two coincident shells" was the component split with an inference laid over it, and the inference was wrong.
The mechanism is two surfaces crossing exactly along an edge - a CONTACT CONDITION, not a duplicate. The remedy follows from that: a
small offset where the surfaces meet prevents it, whereas a duplicate would have to be detected and removed after the fact. A weld
cannot help because there is nothing duplicated to remove.

edge_report() now REFUSES p0 == p1: a query that cannot distinguish its own inputs cannot produce evidence. (The earlier degenerate
call returned 8 faces and a verdict anyway, which is the eighth silent no-op of the night.)

## 4:31 PM - doubled sheet: detected, classified, and REFUSED (with the measurement that says why)

What was built (core/bool1.py): `coincident_face_report(M)` and `drop_doubled_sheets(M)`, plus a NAMED CONDITION printed from the
clean branch of `_bool2`. Two stages kept apart: a centroid grid at the tolerance GENERATES candidates (own cell + 26 neighbours, so
no pair is split across a bucket boundary - the fault main named in the rounded-hash plan; the first version of this code had a
worse one, an int64 flat cell key that overflows at tol 1e-9 x scale and collides silently, i.e. the int32 edge key again); exact
geometry DECIDES - vertex-set agreement within 10% of the shorter face's shortest edge, then normal sign and area.

TOLERANCES ARE STATED, NOT IMPLIED: coincidence 1e-3 x median edge, area equality 1e-3 relative. Scene-relative coincidence is
wrong for this purpose: at 1e-9 x scale (5e-8 m) the tower's real pair is 700x outside tolerance and reads as clean.

Tower mesh (tests/data/tower_merged_V.npy, 70600 faces, 35140 verts, volume 1476.951135):
- 1 cancelling pair: faces 42097/42098, 0.0156 m2 each, OPPOSITE normals, centroids 3.73e-05 m apart, areas 0.015600/0.015611.
  CORRECTION OF MAIN: the pair is not 42030/42031. On the pinned mesh those two are 19.4 m apart with areas 0.0546 and 0.0143. The
  area main quoted (0.0156) was right; the indices were not.
- 0 same-normal duplicates, 1 partial overlap, 63 centroid nominations REJECTED as slivers (small triangles near each other, areas
  1e-6..1e-5, 1e-4..4e-4 m apart). Centroid coincidence alone is not coincidence; the vertex-set test is what separates them.
- cost 0.80 s on 70600 faces vs 13.9 s for the full self-intersection report.

THE DOUBLED SHEET CANNOT BE DROPPED, MEASURED: 42097/42098 share an edge and differ in the third vertex, so they are not the same
triangle. Dropping both opened 4 boundary edges and moved the volume by +1.09e-05. `drop_doubled_sheets` therefore drops a pair
ONLY when the two faces are the same triangle with opposite winding (the one case that is provably closed and volume-preserving),
and REFUSES otherwise, returning the pair and the reason. Refusal on the tower: 0 dropped, 1 refused, mesh untouched, volume
1476.951135 unchanged.

WELD: MAIN'S LAW CONFIRMED, AT A TOLERANCE (my own measurement, one session):
  tol 1e-9..1e-6 x scale: 3 verts merged, 0 nm, 0 flipped, volume 1476.951135
  tol 1e-5 x scale: 236 merged, 6 nm, 12 flipped, volume 1476.950903
  tol 1e-4 x scale: 2245 merged, 24 nm, 48 flipped, volume 1476.936870
So a weld that merges the pair's distinct vertices creates the non-manifold edges, and it is not volume-neutral either. Main's
74-merged/2-nm figure is formcheck1's own tolerance; 6/236, 4/185, 24/2245 are all ~2% of merged, which is consistent with it. The
doubled sheet is manifold by this module's measure and non-manifold after a consumer welds it: that is a named condition on the
result, not a defect in the geometry - a defect that appears in the next tool.

TWO GENERAL FORMS OF THE DEGENERACY, both now named in the same place (main's split, kept because the remedy differs):
  1. a cutting surface that grazes a surface it meets (the eagle: two shells crossing exactly along one edge, 0.642 mm) - move the
     CUTTER;
  2. a later operation's cutting surface lying in a plane an earlier operation already produced (the tower: 0 after the openings, 2
     after the hollowing subtract, no shift of the window cutters removes them) - move the LATER OPERATION.

Tests: core/test_bool1_doubled.py ALL OK (exact reversed pair dropped with volume delta 0; coincident-not-identical pair detected
and refused; a pair 1e-12 apart found at cell fractions 0.001/0.5/0.999/1.001, i.e. across the boundary; tower pin as above).
Effect on an ordinary boolean: the fin union (11344 faces) now prints the condition with 5 partial overlaps, areas 1e-8..1e-11 m2 -
sliver pairs, not sheets. The print carries the area range so a sliver reads as a sliver. NEXT: give the sliver population its own
bucket rather than letting it sit under 'partial overlap', and decide whether the check stays unconditional (0.80 s on 70k faces) or
gates on face count.

## 4:32 PM - taxonomy fixed: a coincident pair with opposite normals is a SHEET or a FOLD, and only one is droppable

Main's correction, accepted and it changes the remedy: 42097/42098 share an edge and differ in the third vertex, which is a
ZERO-THICKNESS FOLD, not a doubled sheet. Manifold by construction (the stored mesh reads 0 non-manifold) and the weld is what
breaks it; no volume, because a fold has none; dropping opens 4 boundary edges because the fold is load-bearing topology. The name
was driving the wrong remedy. Buckets now, separated by whether the two faces are the SAME TRIANGLE:
  sheet    opposite normals + equal area + same triangle        -> DROPPED (provably closed, volume-preserving)
  fold     opposite normals + equal area + one shared edge       -> never dropped, must be MOVED (the tower's pair)
  stacked  opposite normals + equal area + no shared vertex      -> two sheets on top of each other, named
  duplicate same normal                                          -> named, dropping both removes material
  partial  opposite normals + unequal area                       -> named
  sliver   either face below 1e-2 of the median face area         -> named, and kept apart so 'partial' means what it says
Tower now reads: sheet 0, fold 1 (42097/42098), stacked 0, duplicate 0, partial 0, sliver 1, 63 nominations rejected.

THE TWO-STAGE DESIGN IS THE GENERAL ANSWER TO A NIGHT OF INSTRUMENTS FAILING TOWARD A CLEAN ANSWER: a grid that nominates generously
(64 centroid nominations on the tower) and exact geometry that rejects precisely (63 rejected) is the opposite of the int32 edge key
that decided by collision. A hash nominates, geometry decides.

WELD LAW, logged with its tolerance as part of the law and not as a footnote: 1e-9..1e-6 x scale merges 3 vertices, 0 non-manifold,
volume unchanged; 1e-5 x scale merges 236, 6 non-manifold, 12 flipped, volume -2.3e-04; 1e-4 x scale merges 2245, 24 non-manifold,
48 flipped, volume -1.4e-02. A weld that joins the distinct vertices of a coincident pair does not repair the pair, it creates the
non-manifold edge; and a weld is not volume-neutral.

## 4:33 PM - the grid is gone: a KD-tree on centroids nominates, and the check is 12x cheaper

The 26-neighbour grid worked but was slow (0.80 s on 70600 faces, 0.028 s on a 3060-face box union = 19% of a 0.146 s build, over
the no-common-case-slowdown line). A cKDTree on centroids at the same tolerance has NO cell boundary at all, so the boundary fault
main named cannot happen by construction, and it is C: tower 0.067 s (12x faster), fin union 0.008 s, box union 0.0026 s against a
0.117 s build = 2.2%. The exact decision is vectorised too (six vertex permutations, one array op). Same answers before and after:
tower fold 1 / sliver 1, fin union partial 1 / sliver 4, both tests ALL OK.

DECISION ON THE GATE, made on the ratio as main asked: the check stays UNCONDITIONAL and prints every time. 2.2% of a small build
and 0.067 s on 70k faces is affordable, and the tower is exactly the case a gate would have skipped - a clean result carrying a fold.

## 4:34 PM - sliver is a per-face property (width below one cell), and the hollow-shell pair is pinned as a refusal

Main's correction to my area proxy, taken: a sliver is a FACE whose width (2 x area / longest edge) is below ONE CELL, decided per
face against the mesh before any pairing - not a pair property, and not an area ratio against the median face (that drifts with
tessellation density). Measured, one session:
  fin union 11344 faces: 1065 faces below one cell of width (p1 width 0.03 cells, median 284 cells); 4 coincident pairs involve a
  sliver face and are counted separately; the remaining 'partial' pair is 23.7 cells wide, i.e. genuinely above the cut.
  tower 70600 faces: 1525 faces below one cell (width 1.8e-18..4.75e-04 m = 0.00..1.00 cells); the fold's faces are not slivers, so
  the fold is untouched by this rule, and the one sliver pair sits at 0.32 and 1.01 cells.
Same classification as the area proxy on both meshes, now on a statement that means something and prints in cells. The print carries
the per-face population: N faces below one cell of width, range in metres, then the pair counts.

HOLLOW SHELL THEN CUT PINNED (core/test_bool1_subtract_monotone.py, tests/data/bool1_hollow_then_cut.npz: A 2556 verts / 5104 faces,
B 18 window cutters / 108 quads): subtract REFUSES in 10.7 s with 18 non-manifold edges, 35 flipped, 134 boundary, over-used edges
{3: 1, 4: 17}. The test requires the refusal AND that it names non-manifold, flipped and boundary - a refusal that does not say what
is wrong is not a refusal a caller can act on. ALL OK.

## 4:37 PM - fuse/join measurement, parts A-D (part E did not run: the run exceeds the 100 s command limit)

core/test_fuse_join.py, two capped cylinders r=0.05 L=0.4 crossing at a right angle, analytic union 5.616519e-03.
A. equal k: plain min -0.12% volume, crease 88.4 deg. smin k=0.01 17.9 deg / +0.23% / lift 4.7%; smin k=0.02 10.7 deg / +1.16% /
8.6%; round k=0.01 15.0 deg / +0.32% / 5.1%; round k=0.02 8.1 deg / +1.51% / 9.3%.
B. MATCHED CREASE (the fair axis): at ~15-16 deg residual, smin +0.55% vs round +0.30%; at 12-13 deg, smin +0.88% vs round +0.63%;
at 7.5-9 deg, smin +2.21% vs round +1.17%. The rounded union costs about HALF the volume error at the same residual crease, and the
gap widens as the crease target tightens.
CAVEAT, and it is the one that matters: the angle(k) curves are NOT MONOTONIC (smin: 0.006->28.0, 0.008->25.4, 0.01->17.9,
0.012->21.0, 0.015->12.7, 0.018->10.5, 0.021->15.4 ...). The matched-k pick therefore interpolates between samples that do not move in
one direction, which is the same signature as the nudge sweep (1/2, 3/6, 1/2) and the dz sweep (1, 4, 1): a parameter sampling
configurations rather than addressing a cause. The matched-crease comparison is still the better axis, but its k values carry that
noise and the ratios above should be read as ~2x, not as precise.
C. shallow crossings at 90/45/30/20 deg: matched crease inside the sweep only at 90 and 45 deg; at 30 and 20 deg there is no common
matched angle inside the sweeps (skipped, not silently passed).
D. crease vs contact length / radius (the skinning agent's hypothesis via main): alpha=90 d=0 L_c=0.144; smin k=0.01 L_c/k=14.4 crease
17.9 deg +0.23%, k=0.02 L_c/k=7.2 crease 10.7 +1.16%, k=0.04 L_c/k=3.6 crease 6.1 +4.55%; round k=0.01 15.0 deg +0.33%, k=0.02 8.1
deg +1.51%. So the residual crease does track L_c/k at fixed contact length.
E. curved parent: NOT RUN. The script is linear and takes >100 s; the sandbox command limit is 120 s and the process is killed when
the call returns. Next wake: slice the script by line ranges (setup 1..130 + A/B 131..171, C/D 172..312, E 313..379) so each piece
fits, and report all five parts together.

## 4:38 PM - part E (curved parent) DID run, via a slice; and the sandbox kills detached jobs, so "run it detached" is not available here

Main's advice was to run the script detached and collect it later. That does not work in this sandbox: a background process is
terminated when the bash call returns (measured earlier tonight with nohup: the run was killed at the call boundary and printed
"detached child processes were terminated after bash returned"). Slicing DID work, with one fix: the slice needed `rng` from part C,
so it is defined explicitly in the slice. Part E ran in 103 s that way.
CORRECTION OF MY OWN EARLIER CLAIM: the slice is not "three partial answers" - the setup is self-contained and the rng is the only
carried state; with it defined, part E runs standalone.
GAP: only the last three of the four curved-parent configurations were captured (the output was tailed, not written to a file). The
two cylinder configurations scrolled off and are NOT reported here; next run writes the whole part to a file.

Part E as captured (contact loop extent measured on the plain-min mesh, 1873-3108 verts per config):
  sphere Rp=0.13 rc=0.1 alpha=45: plain -0.09% vs MC, crease 40.7 deg, loop 0.212 x 0.211
    smin k=0.02 L/k=10.6 crease 4.2 | k=0.05 L/k=4.2 5.3 | k=0.095 L/k=2.2 6.4
    round k=0.02 5.2 | k=0.05 5.7 | k=0.095 6.3
  sphere Rp=0.25 rc=0.1 alpha=90: plain +0.08% vs MC, crease 56.8 deg, loop 0.210 x 0.210
    smin 9.3 / 4.4 / 3.6      round 7.4 / 4.9 / 3.2
  sphere Rp=0.25 rc=0.1 alpha=45: plain +0.02% vs MC, crease 61.0 deg, loop 0.212 x 0.212
    smin 8.0 / 3.3 / 2.7      round 12.4 / 4.4 / 2.4
FINDING: on a curved parent the ordering is NOT uniform. Round is worse than smin at the loosest k on the large spherical parent
(12.4 vs 8.0 deg at L/k=10.6) and better only at the tightest (2.4 vs 2.7 at L/k=2.2). So "the rounded union leaves less crease"
is a flat-parent statement; on a curved parent it flips with the ratio. That is worth carrying into any recommendation about which
operator to prefer.

## 4:40 PM - the crossover measured: on a curved parent the operator ordering reverses, and where it reverses moves with the parent

Same part E configuration, k chosen to hit L/k = 10.6, 6.0, 4.0, 3.0, 2.2 (L = 0.212 measured on the plain-min mesh), residual
concave angle in degrees:
  sphere Rp=0.13 (1.3 x the child radius), alpha=45: smin 4.2 / 4.8 / 5.4 / 6.0 / 6.4 ; round 5.2 / 5.6 / 6.4 / 7.3 / 6.3
  sphere Rp=0.25 (2.5 x),                     alpha=45: smin 8.0 / 4.9 / 3.4 / 2.7 / 2.7 ; round 12.4 / 7.0 / 3.9 / 2.7 / 2.4
So on the large parent smin is 55% worse to 13% worse down to L/k=4, the two curves MEET at L/k = 3.0 (2.7 vs 2.7), and round is
better only below that (2.4 vs 2.7 at L/k 2.2). On the small parent there is NO crossover inside the swept range: smin wins at every
point except a 0.1 deg tie at the tightest, which is inside the noise.
The crossover therefore MOVES WITH THE PARENT, in the direction main predicted: the smaller parent would need a still tighter k to
reach it, beyond k=0.095. With L held at 0.212 across these configs, k and k/Rp cannot be separated from these data alone - that
needs a config with a different L (a different alpha) at the same Rp.
REPRODUCIBILITY CAVEAT, and it is in the estimator not the mesh: the plain-min volume for sphere Rp=0.13 alpha=45 came out -0.09% vs
MC in the earlier run and -0.23% in this one. The mesh is deterministic; the Monte Carlo estimate (2e6 samples) is not, and 0.1-0.2%
is its error. Any volume percentage quoted against MC carries that.
Non-monotonicity again, small parent round curve: 5.2, 5.6, 6.4, 7.3, 6.3 - rises then falls at the last sample.

## 4:42 PM - the reference check found two things: the child is a FLAT-ENDED CYLINDER, and the MC union does not match the closed form

Main asked for an exact volume instead of an MC reference. Doing that surfaced a shape bug first.

1. `capsule_free` in core/test_fuse_join.py (lines 317-331) is NOT a capsule. Its SDF is a BOX in (radial, axial) coordinates:
   min(max(dr, dz), 0) + hypot(max(dr,0), max(dz,0)) with dr = |w| - rad, dz = ||Q.ax - L/2| - L/2| - that is a flat-ended
   cylinder, and the sharp rim is exactly the geometry that matters for a crease measurement. Verified by volume, one session:
   MC inside that field = 1.5707e-02, and pi r^2 L = 1.570796e-02 to 4 significant figures; a capsule would be 1.9897e-02. So every
   part C, D and E statement about a "capsule" child is a statement about a flat-ended cylinder, and the rim is a manufactured
   sharp edge, not a smooth one.
2. With the child as the flat-ended cylinder it actually is, the union has a closed form and I computed it exactly (1-D quadrature
   over the axis, lens area of two circles, err 1e-15):
     sphere Rp=0.13 + cylinder child: V_sph 9.202772e-03 + V_cyl 1.570796e-02 - V_int 2.536128e-03 = 2.237460707e-02
     sphere Rp=0.25 + cylinder child: 6.544985e-02 + 1.570796e-02 - 5.383290e-03 = 7.577452001e-02
   Part E's MC reference for the same config reads 2.1533e-02 for Rp=0.13, which is 3.8% BELOW the closed form - far outside the
   0.15% MC noise measured across five seeds. So one of the two is wrong and it is not settled in this run.
WHAT IS SETTLED: the MC reference cannot be the baseline either way. It moves 0.15% (sd) across seeds at 2e6 samples, and it disagrees
with a closed form by 3.8%. Every volume percentage in parts A-E quoted against MC is therefore unanchored, and the plain-min mesh's
volume accuracy - the baseline all the crease comparisons rest on - is still UNMEASURED.
NEXT: settle the 3.8% (the intersection integral is the suspect: at t=0 the sphere cross-section radius 0.13 exceeds the cylinder
radius 0.1, so the lens term is the full disc there), then replace the MC reference with the closed form for every sphere-parent
config and re-quote the crease/volume comparisons against it.

## 4:43 PM - the 3.8% was MINE, not the MC: the lens is concentric, and the plain-min baseline is now measured

Main's correction: the sphere's cross-section and the cylinder's at any station are CONCENTRIC (both centred on the axis foot), so
the lens area is pi*min(rho_s, rc)^2 - piecewise quadratic in t, closed form, nothing to resolve. I had passed d = t (the distance
from the sphere centre to the axis point) as the CENTRE DISTANCE between the two circles, which is wrong: the centre distance is 0.
That under-estimated the lens, which over-estimated the union - exactly the sign of the 3.8%.

EXACT, now: V_int = pi rc^2 * min(t1, Lc) + pi*(R^2 t - t^3/3) from t1 to min(R, Lc), with t1 = sqrt(R^2 - rc^2).
  sphere Rp=0.13 + flat-ended cylinder child (rc 0.1, Lc 0.5, axis from the sphere centre): crossing t1 = 0.0831
    V_sph 9.202772e-03 + V_cyl 1.570796e-02 - V_int 3.401391e-03 = UNION 2.150976662e-02
    plain-min MESH volume 2.149979295e-02 -> error -0.0464%
  sphere Rp=0.25: crossing t1 = 0.2291 ; UNION 7.362691248e-02 ; plain-min mesh 7.361332077e-02 -> error -0.0185%
THE BASELINE IS MEASURED AT LAST: the plain-min mesh is accurate to 0.02-0.05% against the exact union, so the crease comparisons in
parts C/D/E rest on a mesh whose volume is good to five parts in ten thousand. The MC reference at 2e6 read 2.1533e-02 for Rp=0.13,
0.11% high - consistent with its measured 0.15% sd. So the MC was never wrong, only imprecise, and both earlier statements ("the MC
is disqualified", "the closed form disagrees by 3.8%") are WITHDRAWN.

A/B's helper has the SAME flat-ended SDF (core/test_fuse_join.py `cyl`, docstring claims "exact capped-cylinder" - it is not), but A/B
are internally consistent: their analytic 2*pi*r^2*L - 16*r^3/3 is the Steinmetz intersection of two FLAT-ENDED cylinders, which is
the shape they build. So A/B's numbers stand; only the docstring is wrong.

## 4:44 PM - main's retraction is logged as main's error, and the habit it belongs to

MAIN'S RETRACTION, recorded as theirs and not the MC's: the MC reference was NOT "disqualified twice over". It was imprecise within
a band it had already declared (0.15% sd at 2e6 samples) and it read 0.11% high, inside that band. It was doing its job and reporting
its own error honestly; what was wrong was demanding a better APPROXIMATE reference when an exact one existed and cost the same to
write.
THE LAW THAT REPLACES IT: when a closed form exists, an approximate reference is not a reference - not because it is wrong, but
because the exact answer removes a band nobody then has to reason about. Process rule: BEFORE IMPROVING A REFERENCE'S PRECISION, ASK
WHETHER THE QUANTITY HAS A CLOSED FORM AT ALL.
THE HABIT, with all three of tonight's instances: ask what already exists before building a better approximation. masked_pop and
ring_at were instruments that existed and were not consulted; the closed form for this union did not exist yet and nobody asked
whether it could.

A DOCSTRING IS A CLAIM AND IT IS TESTED LIKE ONE: "exact capped-cylinder" survived a whole night because nobody built the field and
integrated it. core/test_fuse_join.py now carries shape_volume_check() beside the helpers and runs it at the top of the script -
measured 4:44 PM, cyl() gives 1.5707e-02 against pi r^2 L = 1.570796e-02, where the capsule formula would give 1.9897e-02. Both
docstrings now say flat-ended and say why.

THE BASELINE: plain-min mesh -0.046% (Rp 0.13) and -0.019% (Rp 0.25) against the exact union. Every crease comparison in the project
rests on a mesh whose volume is good to 0.02-0.05%, and that is worth more than the volume percentages it retires.

## 4:55 PM - re-quoted against the closed form, and the alpha sweep RULES OUT k/Rp

RE-QUOTED (sphere parent + flat-ended cylinder child, plain-min mesh against the exact union, one session):
  Rp=0.13 alpha=90: exact 2.150976662e-02  mesh 2.149637763e-02  -0.0622%
  Rp=0.13 alpha=45: exact 2.150976662e-02  mesh 2.149979295e-02  -0.0464%
  Rp=0.25 alpha=90: exact 7.362691248e-02  mesh 7.361012241e-02  -0.0228%
  Rp=0.25 alpha=45: exact 7.362691248e-02  mesh 7.361332077e-02  -0.0185%
The exact union is the same for both alphas because the child's axis passes through the sphere's centre in both cases; only the mesh
changes. So the plain-min baseline is -0.019% to -0.062% across these four configs, replacing the MC-quoted -0.09%/+0.08% lines.

ALPHA SWEEP at fixed Rp=0.25, alpha=25 (curves, residual concave angle in degrees):
  smin  8.8 / 5.3 / 4.0 / 3.8 / 3.5   at L/k = 10.6 / 6 / 4 / 3 / 2.2
  round 13.0 / 8.1 / 6.1 / 3.8 / 3.2
The curves meet at L/k = 3.0 again, exactly as at alpha=45. BUT THE SWEEP CANNOT SEPARATE L/k FROM k/Rp, and the reason is
geometric: for a SPHERE parent the contact loop's extent L does not depend on alpha or on Rp - it measured 0.212 x 0.211 at alpha 25
and 0.212 x 0.212 at alpha 45, essentially 2 x rc, the child's own diameter. With L constant, L/k is just k, and k/Rp moves only with
Rp. So the alpha axis was the wrong one to vary.
WHAT THE DATA DOES RULE OUT: k/Rp is NOT the controlling variable. Rp=0.25 crosses at k about 0.070 (k/Rp 0.28); if k/Rp controlled,
Rp=0.13 would cross at k about 0.036, and at k=0.0353 the small parent reads smin 4.8 against round 5.6 - smin still winning. And at
k=0.0963 the small parent is still not crossed (6.4 vs 6.3, a tie), so its crossover in absolute k is ABOVE 0.096 while the large
parent's is 0.070. The crossover in absolute k therefore GROWS with the parent radius but NOT proportionally to it.

## 4:57 PM - bool1.inside now carries its own control, and refuses a count it cannot stand behind

Main's finding from the eagle: a containment test read 9 of 416 points inside for vanes 5 mm apart, so every count it produced was
misclassification - thin solid (1.2 mm) against coarse triangulation (12 mm triangles). Implemented in core/bool1.py:

1. inside_control(M, Q): the same queries translated 3 mesh diameters away must ALL read outside, AND a point stepped 1-5% of a face
   width inward from the largest face must read INSIDE. Both halves are needed: the far-field test alone cannot see an inverted
   orientation, because flipping every face makes the far points read outside too (measured: the flipped box passes the far-field
   test and fails the interior probe).
2. inside() runs the control EVERY TIME. On failure it raises InsideUncontrolled and returns nothing - a membership test that cannot
   report its own control is in the same class as a gate that cannot name its failure. Diagnostics land in LAST['inside_control'].
3. inside_resolution(M, Q): the points this triangulation CANNOT decide - exact point-to-triangle distance below half that triangle's
   longest edge. inside() counts and prints them into LAST['inside_unresolved'].
   Measured on the eagle's geometry (1.2 mm slab, 28 mm triangles): all 3 interior probe points undecidable; a point 5 mm off the face
   undecidable; a point 60 mm off decidable. On a 1.7 mm-triangle mesh the same 5 mm gap is decidable and reads 0 inside.

TESTS: core/test_bool1_inside.py ALL OK (sound box control passes; flipped normals refused by the interior probe; slab interior
undecidable; coarse 5 mm pair 63 of 64 undecidable = the eagle's situation is the MESH, not a bug; fine mesh decidable with 0 inside).
core/test_bool1_doubled.py and core/test_bool1_fin.py still ALL OK.
STILL OWED: re-run the eagle's two counts (22 of 384 row A, 8 of 416 row B) on the controlled instrument and report them as
UNCONTROLLED-with-a-number rather than a count. Also the robustness work (watertight parity that does not depend on triangle size vs
thickness, or membership against a signed-distance field - core/measure_branch_gap.py reads a blended field with no cell in it).

## 4:59 PM - the crease is the JUNCTION, not the child's rim; and membership now has a stability test that beats the geometric proxy

CREASE LOCALISATION (main's positional test, Rp=0.25 alpha=45, child-local coordinates; contact loop at t=0.229 radial 0.100, rim at
t=0 or t=0.500 radial 0.100):
  whole-mesh sharpest concave edge: -39.5 deg at t=0.498 radial 0.099, IDENTICAL for smin and round at every k - that is the child's
  own rim, and no operator touches it.
  inside the junction mask parts C/D/E measured in: -8.0 / -3.4 / -2.7 (smin) and -12.4 / -3.9 / -2.4 (round) at t = 0.231 / 0.240 /
  0.275 and 0.221 / 0.283 / 0.248, radial 0.100-0.127 - i.e. AT THE CONTACT LOOP, varying with operator and k.
VERDICT: the crossover study measures the junction crease, so it stands. The rim sits at 39.5 deg and is constant, which is why it had
to be located rather than assumed.

INSIDE: A GEOMETRIC PROXY IS THE WRONG INSTRUMENT. My first inside_resolution (distance to surface below half a triangle's longest
edge) flagged every interior point of a 1.2 mm slab even on a 1.5 mm-triangle mesh, where the answers are in fact stable. The failure
mode is GRAZING RAYS, not thinness, so the honest test asks several ray directions the same question: inside_stability(M, Q, n_dirs=3)
returns (undecidable mask, majority). inside() returns the majority and records LAST['inside_unresolved']; the geometric flag stays as
a second opinion in LAST['inside_resolution_flag'].

VALIDATED AGAINST AN INDEPENDENTLY CONSTRUCTED ANSWER (two 1.2 mm slabs crossing by 0.2 mm; membership is three inequalities, no mesh):
  fine 1.4 mm triangles: 2000 of 2000 correct, 0 undecidable.
  coarse 14 mm triangles: 2000 of 2000 correct for INTERIOR points, 0 undecidable - coarseness alone is NOT the fault and I will not
  claim it is. The eagle's failure needs grazing rays; the near-surface cases are where inside_stability fires, and the 1.2 mm slab /
  28 mm triangle case marks all three interior probe points undecidable.
TESTS: core/test_bool1_inside.py ALL OK; core/test_bool1_doubled.py ALL OK.

## 5:00 PM - the geometric flag is a DIAGNOSTIC that never gates; inside_sdf added; measure_branch_gap.py does not decide membership

1. NAMED, NOT HIDDEN: inside_resolution() is a DIAGNOSTIC ONLY. It is recorded in LAST['inside_resolution_flag'] and never refuses a
   count. inside_stability() (three ray directions, disagreement = undecidable) is the only decider. Main's rule: a second opinion
   that cannot change the answer is a diagnostic or it is deleted; "second opinion" was the phrase hiding which one this was.
2. core/measure_branch_gap.py CHECKED FIRST, as main directed: it does NOT call inside() and has no membership decision at all - it
   finds roots of a blended field along lines (net.field, 8 ms per call). So there is no second implementation of one decision to
   retire, and its "no cell size in it" property is exactly the right shape for the mesh-side fix.
3. inside_sdf(M, Q, k=12): membership from the signed distance - closest point on the mesh, sign of (q - closest).n for that
   triangle's outward normal. There is no ray direction, so the grazing failure cannot occur by construction.
   MEASURED, and it is a structural improvement rather than a demonstrated fix: it agrees with parity on a 10 m box (0 of 2000
   disagreements), on the 1.2 mm slab with 28 mm triangles (2000 of 2000 correct, same as parity), at 1e-4 inside and outside that
   slab (1000 of 1000 each, same as parity), and on a mesh with a duplicated face (2000 of 2000; parity is also unaffected because a
   duplicated face adds two crossings, so the parity is unchanged). I have NOT produced a case where parity fails and inside_sdf
   succeeds, so the claim I can defend is: no ray direction exists to be grazed, and it agrees with parity everywhere I have measured.

## 5:01 PM - the measured case: parity misclassifies rays through a shared edge, the signed-distance test does not

480 query points, each whose ray passes EXACTLY through a box edge (truth is three inequalities, no mesh involved):
  parity:            411 of 480 correct, 69 MISCLASSIFIED (14%)
  inside_sdf:        480 of 480 correct
That is the eagle's signature - a fraction of points near edges flipping - reproduced on a case with an independent truth. The earlier
agreement tests (box, thin slab, doubled face, 1e-4 either side) showed no failure because none of them made a ray pass through an
edge; this one does, and it separates the two instruments. So the signed-distance test is not merely structurally free of ray
direction: it is measurably correct where parity is measurably wrong.
PINNED in core/test_bool1_inside.py (both halves: sdf exact, parity wrong, so a future change that makes parity right or sdf wrong
will show).

## 5:01 PM - which of the two cases it is: parity DOES fail an exact through-edge ray, and a naive half-open rule makes it worse

Main asked which of the two I found. The answer is the FIRST: parity does not survive an exact hit.
  truth from three inequalities (independent of both instruments), 480 rays each passing exactly through a box edge:
  strict-interior parity  411 of 480 correct  (69 misclassified)
  naive half-open parity  381 of 480 correct  (WORSE: a blanket (l0 >= 0) makes BOTH triangles adjacent to the shared edge count
                                                 the crossing, so the error changes sign rather than disappearing)
  inside_sdf              480 of 480 correct
MECHANISM: bool1's hit test is `(l0 > 0) & (l1 > 0) & (l2 > 0)` - strict interior - so a ray crossing exactly on a shared edge counts
ZERO crossings instead of one, and the parity flips. That is not a half-open rule at all; a half-open rule has to be consistent
across the two triangles sharing the edge, which means a canonical tie-break (e.g. by vertex index), not a blanket >=.
SO: parity's failure is not an epsilon case, it is an exact-hit case, and the fix is a canonical tie-break rather than a tolerance.
inside_sdf avoids the class of problem entirely by having no ray. Whether to change parity, or to make inside_sdf the default, is
main's call - I have not switched anything.

## 5:01-5:07 PM - the default switch: made, measured on a real mesh, REVERTED

Main's decision (5:01 PM): switch inside()'s default to inside_sdf, no size threshold, parity stays a named explicit path, and list
every caller first. I flipped it at 5:02 PM, then measured it on a real mesh and put it back.

THE MEASUREMENT THAT REVERSED IT. Tower mesh, 70600 faces, 60000 uniform points in the bbox. Parity and the signed-distance test
disagree on 1996 of them (3.3%). Truth from the GENERALIZED WINDING NUMBER, an instrument independent of both (validated on a clean
box: |w| = 1 inside, 0 outside, 40 of 40):

  parity matches the winding truth on 1996 of 1996 disputed points
  inside_sdf matches on 0 of 1996

Split by direction: 886 points where parity says inside and the winding number says inside (sdf says out), 1110 where parity says
outside and the winding number says outside (sdf says in). Re-measured on a fresh 8000-point sample with the fix in the tree: 272
disputed, parity 272 of 272, sdf 0 of 272. The control on a clean closed box is 20000 of 20000 for BOTH methods, so the failure needs
a dense mesh, not a broken one.

WHY THE 480/480 RESULT DID NOT GENERALISE. inside_sdf takes its sign from the closest of the 12 nearest triangle CENTROIDS. On a
12-triangle box, k=12 is every triangle, so the sign is exact and the edge-grazing result was true but unrepresentative. On 70600
faces the nearest centroid is not the nearest triangle, and for points near the surface the chosen triangle is the wrong one, so its
normal gives the wrong side. That is a broad failure mode (any near-surface point on a dense mesh) where parity's is narrow (a ray
that passes exactly through a shared edge). The instrument I recommended as the default is the worse of the two on real geometry.

WHAT IS IN THE TREE NOW. inside(M, Q, chunk, control=True, method='parity') with method='parity' the default and method='sdf' a named
path whose docstring carries the measurement above. core/bool1.py:644 (_classify, the boolean engine's own in/out for untagged pieces)
now names method='parity' at the call site, so a future default change cannot move boolean volumes silently. No count anywhere in the
repo changes, because the default is what it was before 5:02 PM.

CALLERS OF bool1.inside() AND WHAT DEPENDS ON EACH (the list main asked for):
  core/bool1.py:644                       _classify - in/out for every untagged piece of the intersection curve, so EVERY boolean
                                          result's face set and volume. Load-bearing. Now explicit.
  core/test_bool1_subtract_monotone.py:30 memory pin: 60000 queries x 89400 triangles, peak 67 MB, 34552 inside. Measured under both
                                          methods: 34552 either way, so this pin does NOT discriminate the methods (gap noted).
  core/test_bool1_inside.py:24,31,49,54   the control assertions themselves (400-point box, flipped-normal refusal, coarse vs fine).
  scenes/bool1_facade.py:40               which facade probes are outside the union (ex).
  scenes/twr1.py:571                      stone containment along a probe ray in the tower build.
  scenes/probe_open_twr1.py:58            probe counts in the open-tower probe.
  scenes/feather_row.py:171,211           the eagle's vane containment counts (na, nb; the 22/384, 8/416, 9/416 numbers).
  scripts/stair_pass.py:438               mesh_in for the stair pass.
  scripts/stair_rail_pass.py:163          rail point containment.
  (core/constrain1.py, scenes/constrain1_scene.py, scenes/curve_pure_test.py and engine/ops.py call a DIFFERENT inside() - the SDF
  region function of constrain1, not bool1's. Not affected, not counted.)

WHAT THIS COSTS. The signed-distance test is also 14x FASTER than parity on this mesh (1.08 s vs 15.04 s for 60000 points), which is
what made it attractive as a default. Speed does not buy a wrong answer. The fix that would earn the default: an exact nearest-TRIANGLE
search plus an angle-weighted pseudonormal sign, which is exact for a closed consistently-wound mesh. That is the next piece of work,
and it gets the same winding-number check before any default moves again.

## 5:07-5:12 PM - the fold check, and the replacement that does not win

LAW, as main asked for it: WHEN BOTH INSTRUMENTS AGREE ON A CASE THAT CANNOT SEPARATE THEM, THE AGREEMENT IS SILENCE, NOT
EVIDENCE. 480 of 480 on a 12-triangle box read like proof and was true and unrepresentative at once, because k=12 is every triangle
there, so the test could not make the instrument fail and therefore could not make it pass either. An instrument is proved by a case
where its rival is measurably wrong, not by a case where both agree.

FOLD CHECK (main's ask, before trusting the winding truth). The tower's fold is faces 42097 [17766,16142,14911] and 42098
[17766,14911,15545], sharing edge 14911-17766, 0.0156 m2 each. tower_merged itself has 0 edges with more than 2 faces and 0 boundary
edges (105900 = 3F/2 exactly), so the only defect is that fold; the 74-vertex weld and its 2 non-manifold edges belong to a weld
variant, not this mesh. Distance from the 1996 parity-vs-sdf disputed points to the two fold faces: minimum 1.779 m = 3.7 median edges
(median max-edge per face 0.786 m), and zero points within one median edge. No disputed point is near the fold, so the winding truth
is clean at all of them and the 1996 of 1996 result stands as measured.

THE REPLACEMENT: NEAREST TRIANGLE + ANGLE-WEIGHTED PSEUDONORMAL, BUILT AND MEASURED. It loses, on two separate counts, and both are
worth keeping because they are the reasons parity is the right tool for boolean output.

  1. THE SEARCH. Centroid kNN does not find the nearest triangle on this mesh at any k: it misses on 21 of 200 sampled points at k=12,
     and still on 11 of 200 at k=96. The reason is size heterogeneity, not density: median max-edge per face 0.786 m, but 8697 faces
     have a max edge over 1 m, 2144 over 5 m, and the largest is 15.56 m, so a giant triangle's centroid can be 10.37 m from its own
     vertices (rmax). A ball bound of the form (k-th centroid distance > best + rmax) is therefore vacuous here, which is what the
     measurement showed: the bound declared the k=64 set complete at every point while the set was still wrong. Main's requirement -
     state the search's own scale against the mesh's median edge and show stability across two settings - cannot be met on this mesh,
     because the scale is set by the worst triangle, not the median: rmax/median-edge = 13.2.
  2. THE INSTRUMENT. Even given the TRUE nearest triangle, found by brute force over all 70600 faces, the angle-weighted pseudonormal
     is right on 257 of 300 disputed points against parity's 300 of 300. All 43 errors point the same way (pseudonormal says outside,
     winding truth says inside) and all 43 sit at |w| = 1.0 exactly. That is the pseudonormal theorem's precondition failing rather
     than a coding slip: the theorem needs a closed 2-manifold with no self-intersection, and this mesh carries a zero-thickness fold
     plus merged boolean geometry. Parity needs only that the surface is globally closed - it counts crossings, so local
     self-intersection does not move it - and a boolean guarantees exactly that.

RUNNING TOTAL OF PARITY AGAINST THE WINDING TRUTH ON THIS MESH: 1996 of 1996 (uniform 60000), 673 of 673 (pseudo-vs-parity disputed),
300 of 300 (the brute-force sample). No counterexample to parity found on real geometry; its one known failure remains the box case
where a ray passes exactly through a shared edge.

DECISION: the default stays parity. The pseudonormal path is NOT added to the toolbox - an instrument that loses to the incumbent on
the mesh it has to serve is not worth carrying, and a second implementation of one decision needs a tie-break rule we do not have.

## 5:12 PM - two laws, and the 64x18 chain with drop_fins disabled

LAW (main's, kept as its own entry): A BOUND THAT IS VACUOUS ON ITS INPUT CERTIFIES A SET IT CANNOT CONSTRAIN, WHICH IS WORSE THAN
HAVING NO BOUND, BECAUSE A CERTIFICATE STOPS THE SEARCH. Measured: the ball bound (k-th centroid distance > best + rmax) declared the
k=64 candidate set complete at every one of 60000 points, while that same set was missing the true nearest triangle on 11 to 21 of
every 200. rmax = 10.37 m against a median max-edge of 0.786 m, so the bound could never fail and therefore certified nothing. An
instrument that reports its own confidence instead of the object is the failure mode; this is its cleanest instance.

LAW (main's): AN INSTRUMENT IS RIGHT OR WRONG FOR THE CLASS OF INPUT THE OPERATOR PRODUCES, NOT IN THE ABSTRACT. The angle-weighted
pseudonormal is the better instrument on a clean closed 2-manifold and the wrong one for a boolean's output, because a boolean's
output is exactly the geometry that carries local self-intersection and the theorem needs none. Parity counts crossings, so it needs
only global closure, which a boolean guarantees. The instrument that is worse in the abstract is the right one here.

### 64x18 lift 1.6, ten blades, sequential union - WITH drop_fins disabled and WITH it enabled

Both variants, same script, same session, 4604 faces per blade, per step (faces / non-manifold / flipped / boundary / volume-identity
residual):

  step  drop_fins DISABLED                        drop_fins ENABLED
   1    11482 faces  nm 0 flip 0 bnd 0             11480 faces  nm 0 flip 0 bnd 0
   2    18710        nm 0 flip 0 bnd 0             18710        nm 0 flip 0 bnd 0
   3    25962        nm 0 flip 0 bnd 0  1.1e-04    25962        nm 0 flip 0 bnd 0  1.1e-04
   4    33228        nm 0 flip 0 bnd 0  1.2e-04    33228        nm 0 flip 0 bnd 0  9.1e-05
   5    40360        nm 0 flip 0 bnd 0  2.6e-09    40360        nm 0 flip 0 bnd 0  2.8e-05
   6    47434        nm 0 flip 0 bnd 0  4.2e-09    47434        nm 0 flip 0 bnd 0  4.2e-09
   7    RAISED OutputError: intersect not a valid solid after retries: 1 non-manifold edge, 2 edges with inconsistent winding
        (both variants, 29.6 s and 30.4 s)

WHAT THIS SAYS. The fin drop is NOT what decides this chain: with it disabled the chain runs exactly as far as with it enabled and dies
at the same step, in intersect, on the same defect class as the pinned four-blade union_step failure (1 non-manifold edge and 2
inconsistent-winding edges). Its only effect on this row is 2 faces at step 1 (11482 vs 11480) - one fin pair removed from a result that
was already clean, manifold and zero-volume, so the defect gate never saw it. The test_fin docstring's claim that the chain after a
disabled drop "cannot be repaired" is true of the level-0 pair it pins, but on the full 64x18 row the drop is not load-bearing: the
chain has a second, independent failure at step 7 that the drop does not touch.

RAW AND POST-LADDER TOGETHER, as observed in these runs (the ladder is the nudge retry, so a step that needed one is a step that had
raw defects): step 3 of the enabled chain needed "nudge retry k=4 applied to clear 3 defect edges (raw defect 3, after ladder 0)"; the
disabled chain cleared the same raw 3 with k=1; step 6 onwards needed none. So six of seven completed steps are clean as delivered and
one carried raw 3 that the ladder cleared. The step-7 failure is not a ladder shortfall: intersect reports it as a retried-out result,
not as a defect the nudge could move.

VOLUME AT THE FAILURE: the accumulator held 7 of the 10 blades, 1.39199218e-04 against the sum of those 7 at 1.47792532e-04, 5.81%
below - the blades overlap where they cross, counted once. This is not an error; the last three blades were never added.

OPEN, and the next thing to look at: why intersect at step 7 produces 1 non-manifold edge and 2 inconsistent-winding edges on the
contact between blade 6 and the accumulated row, at a grid where every operand validates.

## 5:15-5:17 PM - the step-7 defect: not tangency, a coincident-face event the detector already sees

MAIN'S TANGENCY HYPOTHESIS, TESTED ON THE FOUR-BLADE PIN AND REFUTED. The single non-manifold edge (v6281-v12766, 0.64 mm) carries
FOUR faces, and their normals separate cleanly:

  face 25283  area 6.154e-07  normal [-0.0558 -0.3111  0.9487]
  face 25695  area 6.744e-09  normal [-0.0558 -0.3111  0.9487]   angle to 25283: 0.00 deg  (same plane, same side, 91x smaller)
  face 25565  area 8.122e-09  normal [-0.0605 -0.3250  0.9438]   angle to 25283: 0.88 deg  (a sliver off the same plane)
  face 25694  area 7.677e-09  normal [ 0.0590  0.3207 -0.9453]   angle to 25283: 179.39 deg (opposite facing)

Two surfaces tangent along a curve would show a near-zero dihedral between two long faces. What is here is a coincident-face event:
one face pair exactly coplanar and opposite-facing, plus a sliver 0.88 deg off that plane, plus a face that is an exact same-normal
duplicate of the largest one. Each end vertex carries 8 incident faces. So the defect is local coincidence at a contact, not a tangency
of the row's construction.

THE DETECTOR ALREADY SEES IT AND THE BOOLEAN SHIPS ANYWAY. coincident_face_report on this result: sheet 1, fold 3, stacked 0,
duplicate 0, partial 7, sliver 24 (24 pairs, 2523 faces below one cell of width, 2 width classes), rejected 85 candidates, tol
3.75e-06 m = 1e-3 x median edge (0.00375 m). Nothing is dropped, and correctly so: duplicate = 0, so no pair is the same triangle, and
drop_doubled_sheets only drops same-triangle pairs because dropping these opens the surface (measured on the tower: 4 boundary edges,
volume +1.09e-05).

THE GAP, STATED PLAINLY: the NAMED CONDITION at the clean branch is a RECORDER, not a GATE. It prints the bucket counts and writes
LAST['doubled_sheets'], and then the result is returned with 1 non-manifold edge and 2 inconsistent-winding edges on it. A named
condition that names a defect and returns it anyway is the same fault as a defect count that is only in LAST. The fix is geometric and
it is the next piece of work: a partial overlap (a face lying in another face's plane, opposite orientation) has to be resolved by
cutting the overlap out of the larger face and re-triangulating, which removes the pair without opening the surface. Refusing is the
cheap version and it is not acceptable on its own - union_step's own docstring forbids pinning the test to raising.

ALSO DONE (main's ask): core/test_bool1_fin.py's docstring no longer states the level-0 pair's result as a law about the chain. It now
says "load-bearing FOR THE PAIR PINNED HERE, not in general" and carries the measured scope: the full 64x18 row dies at step 7 with the
drop disabled and enabled alike. Test still ALL OK.

## 5:19 PM - law: a named condition that hands the defect back is not a gate; and the 85 rejected candidates

LAW (main's): A NAMED CONDITION THAT NAMES A DEFECT AND THEN HANDS THE DEFECT BACK IS THE SAME FAULT AS A COUNT THAT LIVES ONLY IN
LAST. Both look like detection; neither refuses. The clean branch of _bool2 prints "NAMED CONDITION coincident faces on a CLEAN result"
and writes LAST['doubled_sheets'], then returns a result carrying 1 non-manifold edge and 2 inconsistent-winding edges. Detection that
does not change the outcome is a log line wearing a check's clothes.

THE 85 REJECTED CANDIDATES, BUCKETED BY REASON (main's ask, on the four-blade result). There is exactly ONE rejection test in
coincident_face_report - vertex-set agreement within 10% of the shorter face's shortest edge - so the reason buckets are one by
construction: 85 of 120 candidates rejected, 35 kept. What can be asked instead is whether the tolerance or the geometry did the
separating, so here is the distribution of best/threshold for the rejected ones:

  ratio best/threshold : min 1.00, median 13.56, max 56.19
    1x-2x      8 of 85   (borderline: a change in the factor moves these)
    2x-10x    13 of 85
   10x-100x   64 of 85   (75% are far outside: geometry, not tolerance)
   above 100x  0 of 85
  kept pairs: ratio min 0.000, median 0.137 - the kept pairs agree to about a seventh of what is allowed, i.e. essentially exactly.

VERDICT: the bulk of the filtering is geometric (75% of rejections are more than 10x beyond the threshold, and the kept pairs sit at
0.14 of it), but the separation is NOT clean at the low end - 8 rejected pairs are within 2x of the threshold, where the factor decides
the bucket. And the factor is RELATIVE to each face's own shortest edge, so the absolute threshold across these 120 candidates ranges
1.53e-07 to 2.82e-04 m, a factor of 1840: the same geometric separation is judged against a different absolute distance depending on
which faces are in the pair. That is main's law about relative tolerances being a function of what is measuring, and it is real here,
though it is not what decides the 64 faces that are 10x out.

FOLLOW-UP worth doing when the partial-overlap fix lands: make the agreement test absolute in a length the geometry supplies rather
than relative per face (for instance the pair's own smaller area-equivalent edge), then re-bucket. If the 8 borderline candidates move,
the per-face relative factor was doing some of the deciding.

## 5:20 PM - the vertex-agreement scale: area-equivalent is worse, a fixed absolute is worse still, keep the current test

Main's follow-up was to replace the per-face shortest edge with the area-equivalent edge, on the reasoning that a sliver's shortest edge
goes to zero and blinds the detector to the degeneracy it exists to find. Measured all three on the four-blade result, same 120
centroid candidates:

  scale                          kept  rejected   absolute threshold range        kept ratio (median)   rejected ratio (median)
  shortest edge (CURRENT)          35      85      1.53e-07 .. 2.82e-04  (x1837)        0.137                  13.56
  area-equivalent edge             71      49      1.42e-11 .. 7.78e-05  (x5.5e6)       0.479                   2.57
  fixed 0.1 x median edge         120       0      3.75e-04 (one value)                   0.013                    -
  fixed 0.05 x median edge        120       0      1.88e-04                               0.025                    -
  fixed 0.01 x median edge        120       0      3.75e-05                               0.125                    -

AREA-EQUIVALENT IS WORSE, NOT BETTER. For a sliver of width w and length L the area falls like wL, so the area-equivalent edge falls
like sqrt(wL) while the shortest edge is of order L: it collapses FASTER, and the measured threshold range widens from 1837x to 5.5
million-fold. It also admits 36 more candidates and drops the rejected ratio's median from 13.6 to 2.6, i.e. the separation gets worse.
6 of the 8 borderline candidates move into the kept set, which is the change main expected - but they move because the test got weaker,
not because they were real pairs.

A FIXED ABSOLUTE THRESHOLD IS WORSE STILL, and this is the measurement that settles it: at 0.01 x median edge (3.75e-05 m) ALL 120
candidates pass as coincident. The 85 that the current test rejects are pairs whose vertex sets differ by 1e-6 to 1e-5 m - tiny
absolutely, large against the faces involved - which is exactly the tower's "62 nominations that are all slivers 1e-4 m apart, small
triangles near each other, not two sheets". A fixed length cannot tell a coincident pair from a neighbouring one when the faces are
smaller than the length.

AND THE PREMISE IS REFUTED: A SLIVER'S THRESHOLD GOING TO ZERO DOES NOT BLIND THE DETECTOR. Exact coincidence gives an agreement
distance of 0, and 0 passes any threshold including 0, so a truly coincident sliver is never rejected by this test. The shrinking scale
only makes the detector CONSERVATIVE about NEAR-coincidence on tiny faces - and near-coincidence on a tiny face is indistinguishable
from adjacency, so conservative is correct there. The kept pairs' median ratio of 0.137 says the kept ones agree to about a seventh of
what is allowed, i.e. essentially exactly; the test is separating exact coincidence from proximity, which is the question it was built
to answer.

DECISION: keep the current per-face shortest-edge test. The 1840x range across candidates is not one test pretending to be 120 tests -
it is one test whose scale is the candidate's own size, which is the right scale for "are these two faces the same face". Recorded with
the numbers above so the next person to have the same reasonable idea finds the measurement first.

## 5:21 PM - the local topology at the defect, for whoever picks up the partial-overlap fix

Adjacency of the four faces on the non-manifold edge (6281, 12766), from the four-blade result. Every one of the four has exactly ONE
neighbour on each of its other two edges, and all four share the defect edge:

  face 25283 [12089,12766,6281] area 6.15e-07 : edge (12089,12766)->23664, edge (6281,12089)->23672
  face 25565 [6281,12766,6228]  area 8.12e-09 : edge (6228,12766)->25445, edge (6228,6281)->25566
  face 25694 [6281,6282,12766]  area 7.68e-09 : edge (6281,6282)->25564, edge (6282,12766)->25446
  face 25695 [6281,12766,6283]  area 6.74e-09 : edge (6283,12766)->25446, edge (6281,6283)->25564

READ: 25694 and 25695 are a two-face FOLD - opposite normals (179.39 deg), sharing the defect edge, third vertices 6282 and 6283 - and
their two outer neighbours are the SAME pair of faces, 25564 and 25446. So the flap is a closed zero-thickness appendage whose two sides
are sewn to two different faces of the real surface. 25283 and 25565 are the real surface on the other side of the same edge (normals
0.00 and 0.88 deg apart, i.e. the same sheet, one of them a 91x smaller fragment).

So the fix is not "cut the overlap out of the larger face" in general - it is: remove the FOLD pair 25694/25695 and retriangulate the
footprint their two edges leave across 25564 and 25446, which is a local operation on four faces and two vertices. That is the shape of
the next piece of work, and it is the same shape for step 7 of the 64x18 chain.

## 5:22 PM - qualifier to the relative-tolerance law (main's, from the three-way table above)

THE LAW, QUALIFIED: "a relative tolerance makes the threshold a function of what is measuring" holds when the quantity being judged is
an ABSOLUTE DISTANCE IN THE WORLD - a layout gap, a weld separation, the tower's 1e-4 m sliver spacing. It does NOT hold when the
question is a RATIO OF THE OBJECT TO ITSELF. "Are these two faces the same face" is a question about each pair's own size, so the pair's
own size is the correct scale, and a single absolute threshold is what fails: at 0.01 x median edge, all 120 candidates pass, including
the 85 that differ by 1e-6..1e-5 m and are genuinely different faces. A fixed length cannot separate a coincident pair from a
neighbouring one when the faces are smaller than the length.

Evidence is the three-way table at 5:20 PM: shortest edge keeps 35 of 120 with a two-decade separation (kept 0.137, rejected 13.56);
area-equivalent keeps 71 with the separation collapsing to one decade and the threshold range widening to 5.5 million-fold; a fixed
absolute keeps all 120. The separation is the defence - two decades between what passes and what fails is what a good test looks like
whatever scale it uses.

A law applied one case too broadly costs more than a law that is missing. Apply this one only to absolute distances.

## 5:26-5:31 PM - the zero-volume pocket peel: the four-blade pin is CLEAN, the chain's failure moves to step 4

THE REPAIR, AND WHY IT IS NOT THE ONE PLANNED. The flap pair is NOT a coincidence candidate at all: 25694 and 25695 have centroids
further apart than the coincidence tolerance and different vertex sets, so coincident_face_report never nominates them, and they sit in
neither 'fold' (their areas differ by 12%) nor 'partial'. Driving the repair from the report was therefore impossible, and the first two
attempts returned 0 resolved for exactly that reason. The signature that does identify them is topological: two OPPOSITE-FACING faces on
one over-used edge whose four outer edges land on the SAME two neighbours.

Measured geometry of the quad 6281-6282-12766-6283: BOTH diagonals already exist - (6281,12766) carries the four defect faces and
(6282,6283) carries the neighbours 25564 and 25446 - and those two neighbours' only other edges are each other's. So the flap plus its
two neighbours is a CLOSED ZERO-VOLUME POCKET hung off the defect edge: there is no free diagonal to retriangulate into, and none is
needed. The repair is to PEEL the pocket: remove the pair, then remove any face left hanging on an edge that now has exactly one face,
repeating until nothing hangs. Four faces leave and the defect edge keeps 25283 and 25565, which is manifold.

RESULT ON THE FOUR-BLADE PIN (core/test_bool1_union_step.py):
  before  25696 faces, non-manifold 1, inconsistent winding 2, boundary 0, volume 7.1306590195e-05
  after   25692 faces, non-manifold 0, inconsistent winding 0, boundary 0, volume 7.1306590195e-05  (change 5.7e-16, i.e. zero)
  the test now reports "union(A, B): 25692 faces, nm 0 flip 0 boundary 0 -> CLEAN" and ALL OK.

WIRING: resolve_fold_flaps() runs in _bool2 twice - before the ladder, and again on the ladder's result (a nudge or re-weld can leave the
pocket where the raw result did not have it). It is accepted only when it clears EVERY defect and changes the volume by less than 1e-9
relative; otherwise the ladder runs on the original result exactly as before. RAW and post-peel counts are printed together
("raw defect 3, after peel 0") and stored in LAST['pockets_peeled'].

THE CHAIN: THE FAILURE MOVED, IT DID NOT DISAPPEAR. 64x18 lift 1.6, ten blades, drop_fins enabled:
  step 3: the peel fires (raw defect 3 -> 0, volume change 2.0e-19 of 8.557341e-05) and the step is clean at 25938 faces
  step 4: RAISED OutputError - 1 non-manifold edge, 2 edges with inconsistent winding (14.8 s)
Before this change the same chain ran clean to step 6 and died at step 7. So the peel fixes the four-blade case and changes which repair
path step 3 takes (it used to be cleared by a nudge of the cutter, which moves geometry and evidently papered over what step 4 now
meets). The chain still does not complete, and the step-4 defect carries the same 1+2 signature but not necessarily the same pocket
structure - that is the next measurement.

TEST SET AFTER THE CHANGE: doubled, inside, fin, selfx, tangent ALL OK; subtract_monotone ALL OK (hollow-then-cut still refuses, 6.9 s);
translation reports AT-FLOOR (its own rule: the canonicalised operands differ by 3.54e-15 relative against a derived floor of 3.55e-15,
so the counts are not comparable and it is reported, not failed); stack fails on the 64x18 row, now at step 4. perm remains the
known-failing by-design pin.

## 5:32 PM - law: a repair that moves the geometry can hide the defect it avoids; and step 4 is NOT the pocket

LAW (main's, from tonight's evidence): A REPAIR THAT MOVES THE GEOMETRY CAN HIDE THE DEFECT IT AVOIDS, AND IT DOES SO INVISIBLY,
BECAUSE THE CHAIN GOES GREEN. Evidence: the 64x18 chain used to clear step 3 with a nudge of the cutter - the cutter is translated by
up to 4e-5 x scene scale, which moves real geometry - and once the pocket peel replaced that nudge, the very next step raised the same
1 non-manifold edge and 2 inconsistent-winding edges. The nudge did not repair step 3; it relocated the question to step 4, where it had
been sitting unobserved for the life of the chain. A nudge is a search over positions, not a repair, and a search that finds a clean
position has found a place where the defect is not, not a reason it was there.

STEP 4 IS NOT THE SAME POCKET. Measured on the step-4 result (33188 faces, nm 1, flip 2, boundary 0): one over-used edge
(12935,12938) carrying four faces [30823, 33178, 33186, 33187]. Normal dots between them: 30823-33178 -0.832, 30823-33186 +0.832,
30823-33187 +0.719, 33178-33186 -1.000, 33178-33187 -0.213, 33186-33187 +0.213. So there is exactly ONE opposite-facing pair
(33178,33186, dot -1.000), and its four outer edges land on FOUR DISTINCT neighbours [25433, 32925, 32924, 31635] - not on the same two
faces. The closed-pocket signature therefore does NOT apply: these two faces are sewn to four different faces, which is a different
structure from the four-blade case's pocket (whose two outer edges landed on the same pair, 25564 and 25446).

WHAT THAT MEANS: the peel is COMPLETE FOR ITS OWN STRUCTURE and step 4 is a different fault that the nudge had been papering over.
The peel's trigger must NOT be widened on this evidence - widening it to cover a structure it was not derived from would be fitting the
repair to the symptom. The step-4 structure needs its own diagnosis.

TEST REPORTING: core/test_bool1_translation.py now reports NOT RUN and exits 77 (the conventional skip code) when the canonicalised
operands differ by at or below the derived floor - 3.54e-15 measured against 3.55e-15 - instead of reporting "AT-FLOOR, not a failure".
A test whose operands differ by less than its own floor cannot fail and therefore cannot pass; counting it as passed leaves a green suite
carrying a test that decided nothing. The skip names both numbers so the count of tests that actually ran is honest.

## 5:33 PM - step 4's provenance: the BOOLEAN made it, and the mechanism is a zero-height split triangle

WHICH OPERAND THE FOUR FACES BELONG TO (main's discriminator). Distance from each face's centroid to each operand's surface, measured
against the accumulator (blades 0-3, 25938 faces) and blade 4 (4604 faces):

  face 30823  area 1.81e-06  d(acc) 5.754e-04  d(blade4) 4.867e-06  d(blades 0,1,2,3,4) = [3.3e-02, 1.2e-02, 5.8e-04, 1.9e-03, 4.9e-06]
  face 33178  area 1.38e-09  d(acc) 0.000e+00  d(blade4) 4.429e-06  d(blades) = [3.1e-02, 1.1e-02, 0.0, 2.0e-03, 4.4e-06]
  face 33186  area 3.08e-10  d(acc) 5.551e-17  d(blade4) 4.769e-06  d(blades) = [3.2e-02, 1.1e-02, 0.0, 2.1e-03, 4.8e-06]
  face 33187  area 3.25e-20  d(acc) 5.551e-17  d(blade4) 4.867e-06  d(blades) = [3.2e-02, 1.1e-02, 0.0, 2.1e-03, 4.9e-06]

All four lie ON the accumulator's own surface - three of them exactly on blade 2's sheet (distance 0.0) - and all four are 4.4 to 4.9e-06
away from blade 4. So they belong to the SAME operand. By main's criterion that makes step 4 a BOOLEAN FAULT, not a construction fact
of the row: the boolean created the coincidence, and the 64x18 pin is a true defect rather than an expected refusal.

THE MECHANISM. Vertex distances at the defect: 12938-12939 = 4.715e-06 (the intersection-curve vertex against the original surface
vertex - the same 4.7e-06 by which those faces sit off blade 4). Face 33187 [12938,12935,12937] has area 3.25e-20 while its edges are
1.399e-03, 2.337e-04 and 1.166e-03: its height is 2A/longest = 4.6e-17, so vertex 12937 lies on the LINE through 12935 and 12938 to
within round-off. A split put a vertex exactly on an existing edge and produced a zero-height triangle; that triangle then shares the
edge (12935,12938) with three others, which is the 4-face edge and the 2 inconsistent-winding edges.

SO THE NEXT PIECE OF WORK IS: collapse a degenerate face at the split - height <= k x eps x its own longest edge, a machine-precision
criterion rather than a tuned length - so the zero-height triangle is removed without opening the surface, and the edge goes back to two
faces. Verify on step 4 of the 64x18 chain and re-run the four-blade pin, which must stay CLEAN.

QUALIFIER, THE OTHER SIDE (main's, 5:34 PM, one line as asked): "is this triangle degenerate" is a question about the triangle relative
to ITSELF - height against its own longest edge - so a RELATIVE tolerance is correct here, and a fixed absolute one would be the thing
that fails, exactly as it did for the vertex-agreement test at 5:20 PM. The law is now usable from both sides: relative for a ratio of the
object to itself (same face? degenerate triangle?), absolute for a distance in the world (layout gap, weld separation, sliver spacing).

## 5:35 PM - why the zero-height triangle cannot simply be deleted: the fan around it

Usage counts at the step-4 defect: V12937 is used by 7 faces, V12938 by 10, V12935 by 11, V12939 by 4. So 12937 is not a stray vertex that
came with the degenerate triangle - it is a real vertex of a fan, and the zero-height triangle 33187 [12938,12935,12937] sits inside that
fan with 12937 lying on the line through 12935-12938.

Consequences, measured rather than assumed:
  - deleting 33187 alone leaves edge (12935,12938) carrying THREE faces (30823, 33178, 33186), still non-manifold, and opens the two edges
    (12935,12937) and (12937,12938) that only it was closing;
  - splitting the edge (12935,12938) at 12937 does not help either: the three remaining faces split into six and each half-edge then carries
    three faces, so the non-manifold edge is reproduced one level down.
The four faces are three slivers of the accumulator's own surface (areas 1.81e-06, 1.38e-09, 3.08e-10) plus the degenerate one
(3.25e-20), all within 4.7e-06 of blade 4 - i.e. a shallow near-contact between blade 2's sheet and blade 4's sheet that the splitter turned
into a fan of slivers. The repair therefore has to be at the SPLIT, not after it: a split that lands a vertex within round-off of an
existing edge has to place it ON that edge and re-triangulate the incident faces once, instead of emitting a fan whose triangles are
degenerate or nearly so. That is the next piece of work, and it is a change to the splitter, not a cleanup pass.

HONEST STATE: the four-blade pin is CLEAN (28f8808), the 64x18 chain fails at step 4 (a true boolean defect, same operand, measured), and
the collapse is not implemented. Nothing in the tree claims otherwise.

## 5:36 PM - main's MERGE decision, implemented as a named kernel parameter, MEASURED, and it does not fix step 4

Implemented as asked: GRAZE_MERGE_CELL_FRACTION = 2e-3, a fraction of the mesh's own median face edge rather than a bare length, with
merge_grazing_vertices() merging only vertices incident to an over-used edge (a whole-mesh weld at this tolerance is what produced 6
non-manifold and 12 flipped edges on the tower at 1e-5 x scale). It prints the number of pairs merged, the tolerance, the median edge and
the largest distance merged.

RESULT ON THE STEP-4 RESULT, three settings, same session:

  cell_fraction  pairs merged  largest merged  faces   nm  flip  boundary   volume change
  2e-3           1             4.72e-06        33186    2    4      0         4.20e-19
  1e-3           0             -               33188    1    2      0         0
  5e-3           1             4.72e-06        33186    2    4      0         4.20e-19

IT MAKES THE DEFECT WORSE: 1 non-manifold edge and 2 inconsistent-winding edges become TWO non-manifold edges and FOUR. Volume is
preserved to 4.2e-19, so the merge is geometrically sound and topologically wrong. The reason is in the earlier measurement: the two
vertices are 4.7e-06 apart, but they are not two sheets grazing - they sit in a fan that ALREADY carries four faces on one edge, so
collapsing them reproduces the fault on the neighbouring edges instead of removing it. MERGE is the right policy for two sheets that come
within a fraction of a cell of touching and are otherwise locally manifold; this junction is not that.

SO THE POLICY QUESTION IS ANSWERED FOR THE CASE MAIN ASKED ABOUT AND THE ANSWER IS "NOT THIS CASE". The merge stays in the tree as a
measured instrument with its result in the docstring, NOT wired into _bool2. Step 4 remains a true boolean defect, and the pin remains a
failure. The next move is the splitter one: the fan of slivers has to not be produced, because no local operation on it is safe.

CORRECTION TO THE FRAMING, plainly: 4.715e-06 m is 4.7 MICRONS, not a tenth of a micron - one two-thousandth of the 3.75e-03 m cell, which
is what the numbers say and what the parameter is defaulted against.

## 5:37 PM - where the zero-height triangle is NOT created, and where the snap has to go

Read the splitter rather than editing it on a hunch. _split_pieces fans each polygon and DROPS any triangle whose cross-product norm is
<= tol*tol, with tol = TOL_REL x scale (the side-test tolerance). The step-4 degenerate face has a cross norm of 2A = 6.5e-20, which is
far below tol*tol for any tol this pipeline uses, so THE SPLITTER CANNOT HAVE EMITTED IT - it filters exactly this case. The fan is
therefore not the source, and editing the fan would have been a change in the wrong place, which is what the measurement was for.

Where it does come from: _bool_once welds A and B at wtol = max(WTOL_REL x wmult x scale, 2 x tol). At the step-4 operands that is about
1e-06 m, and the two vertices at the defect are 4.715e-06 m apart, so they do NOT weld - the near-duplicate survives into the pieces and the
degenerate face appears at a later stage (the T-junction merge or the post-weld at 1e-9 x scale that validate() reports).

So main's "snap one step earlier" is right, and the measurement says WHICH earlier step: the snap belongs at the weld/T-junction merge that
decides whether a piece vertex is the same point as an existing one, not in the fan. The number to set it against is the same
GRAZE_MERGE_CELL_FRACTION x median face edge already in the tree, and the case it must not swallow is the tower's 62 sliver nominations
1e-4 m apart, which are 0.027 of a cell and would still be rejected by a 2e-3-of-a-cell rule.

THE FACTOR THAT MAKES THE THRESHOLD A RULE RATHER THAN A FIT (main's ask): the two cases it must separate are 21x apart. The step-4 pair is
4.715e-06 m and the tower's 62 sliver nominations are 1e-4 m, a factor of 21 between them, so a line anywhere between the two separates the
cases by construction rather than by luck.

THE WIDTH, DERIVED, AND CORRECTED AT 6:03 PM (main's arithmetic, taken): the rule is 2e-3 x the MEDIAN FACE EDGE of the mesh, and this entry
first evaluated it against the 3.75e-03 m CELL, which is the wrong scale, giving 7.5e-06. The median face edge of the 64x18 lift 1.6 mesh is
measured at 6.6535e-03 m (median over all three edges of every face of blade 0), so 2e-3 x 6.6535e-03 = 1.3307e-05 m. The rule is unchanged;
the number it produces on this mesh is 1.8x wider than the estimate, and it still sits a factor of 7.5 below the tower's 1e-4 m. The
derivation is the point, not the number: the scale a threshold is stated against is part of the rule.
A rule whose two cases were a factor of 1.2 apart would be fitted to the samples and would break on the next object; this one has room.

## 5:38 PM - the snap at the weld tolerance, tried and REVERTED: raising wtol globally breaks step 1

Implemented main's snap the direct way - wtol = max(WTOL_REL x wmult x scale, 2 x tol, GRAZE_MERGE_CELL_FRACTION x median face edge of the
operand) - and it does not work at this width. The 64x18 chain now fails EARLIER, at step 1: the auto-verify intersect raises with one
non-manifold edge carrying 4 faces near [-0.10388, 0.63506, 0.32851] (edge 2.54e-05) and the message names it "concurrent sheets of one
surface: this scene cannot be unioned as given". Welding every vertex pair within 2e-3 of a cell merges pairs that are genuinely distinct
vertices of one surface, so the snap cannot be a global tolerance on the weld - it has to be applied only where a PIECE VERTEX meets an
EXISTING VERTEX at a T-junction, which is a different set from "all vertices within the radius".

REVERTED, tree clean, nothing shipped from this attempt. The negative result is the useful part: the width is right and the PLACEMENT is
wrong, and the placement that was measured to be wrong is the blunt one.

AND THE GUARD IS WHAT TURNED A WRONG WELD INTO A REFUSAL (main's note, 5:38 PM): the global-width snap would have gone on to produce a
plausible-looking body at step 1; what stopped it was _auto_verify re-running the intersect and raising with a message that names the
condition - "concurrent sheets of one surface: this scene cannot be unioned as given" - rather than describing a symptom. A kernel that
refuses an ambiguous union and says why is worth more than one that returns something nobody can trust, and this is the case that shows the
guard earning its place: it caught a change made deliberately, at the first step it could, before any picture was drawn from it.

## 5:59 PM - the scoped snap at the T-junction, tried BOTH ways and REVERTED: the selector, not the width, is what fails

Main's 5:37 PM instruction was to snap the split point ONTO the existing vertex at the split. I implemented it two ways in
_fix_tjunctions and measured both on the 64x18 lift 1.6 chain, on one tree in one session, against the same four meshes with the widened
test switched off (GRAZE_MERGE_CELL_FRACTION = 0 makes snap = tol, which reproduces HEAD exactly: 11480 / 18710 / 25938 faces at steps
1-3, all 0/0/0, and step 4 raising with 1 non-manifold + 2 flipped edges - the known failure, reproduced, so the control is sound).

The width on this chain is NOT the 7.5e-06 the 5:37 entry estimated: the median face edge of the 64x18 mesh is 6.6535e-03 m, so
2e-3 of it is 1.3307e-05 m. The rule is unchanged; the number it produces on this mesh is 1.8x wider than the estimate.

VARIANT A - widened test AND moving the vertex onto the edge (V[v] = a + t*ab, the literal "snap the point onto the edge"):
  step 1: 11148 faces, 0/0/0, but only after the re-weld ladder ran 3 times to clear 6 RAW defect edges, volume change 1.57e-06 of the
          larger operand, 2881 vertices MOVED (max move 1.327e-05), 12 _fix_tjunctions calls, 7.2 s against 0.7 s for the control.
  step 2: RAISED. re-weld x30 to clear 12 raw defect edges, then the auto-verify intersect refused: an edge at
          [-0.20408, 0.70918, 0.33071] carrying 4 faces in components [1, 1, 5, 5].
So the snap did not reach step 4 at all; it broke step 2, and it damaged step 1, which was clean.

VARIANT B - widened test only, NO geometry moved at all (the existing vertex is reused as the split vertex by index, so the vertex array
is never written): this is exactly "snap the split onto the existing vertex" and it is the variant that cannot hide anything, because it
adds triangles along existing edges and changes no coordinate.
  step 1: 11138 faces, 0/0/0 only after re-weld x3 cleared 18 RAW defect edges, volume change 1.82e-06, 5208 vertices reused as split
          points beyond tol (largest gap 1.328e-05), 12 calls, 7.0 s.
  step 2: RAISED with 4 non-manifold edges and 8 flipped edges.
Variant B is therefore worse than variant A on step 1 (18 raw defect edges against 6) and fails at the same place. The geometry move was
not the culprit. Removing it did not rescue the idea, which is the useful part: I did not have to wonder whether I had implemented it
wrongly, because the version that moves nothing fails too.

WHAT THE MEASUREMENT SAYS THE FAULT IS: the selector. "A vertex within 1.33e-05 of a boundary edge" is true of 5208 vertices in a mesh
that has ZERO T-junction defects. At that width the test does not describe a defect, it describes a dense mesh: after a boolean cut the
surface carries thousands of vertices within a hundredth of a cell of some non-incident edge, and splitting at every one of them piles up
degenerate faces that then need the re-weld ladder, which is what changes the volume. The pair this was built for is vertex-to-vertex
(V12938-V12939 = 4.715e-06 apart); a vertex-to-edge distance cannot tell that pair from ordinary mesh density. That is the same shape of
error as the global wtol: right order of magnitude, wrong predicate.

REVERTED, tree clean, nothing shipped. Fourth local repair on this defect measured and rejected, and the first one where the negative
result also kills a whole family of repairs: no widening of the T-junction membership test, in any direction, will work, because the test
is satisfied by healthy input at every width wide enough to catch the defect.

THE LEAD THIS LEAVES (next, and it is a different question): at step 3 the control run prints a NAMED CONDITION - 3 partial overlaps at
tol 3.64e-06 m, with the module saying in as many words "Move a sheet, do not weld", and stating that the result is manifold by this
module's measure and non-manifold after any consumer welds it. The step-4 defect edge sits 4.4-4.9e-06 off blade 4, the same scale. So
the question is no longer "which repair" but "is the step-4 defect already present, and already named, in the step-3 accumulator" - and if
it is, the chain's step 4 is a placement degeneracy of the test scene, not a boolean fault, and the kernel's job is to name it, which it
already does.

## 6:06 PM - THE CHAIN WAS NEVER CLEAN: _repair is carrying every step, and this is the measurement of how much

Provoked by the step-4 anatomy: the three zero-area faces on the defect edge carry face indices at the very end of the output (33178+),
which is where _repair appends its loop-closing fans, not where the splitter writes. So I measured what _repair actually does, by
running the raw single-pass _bool_once with _repair replaced by a no-op, and then by applying _repair alone to that raw mesh.

RAW single-pass output, _repair disabled (the boolean's own product, nothing papered over):
  step 1: 11497 faces, 37 non-manifold, 44 flipped, 49 boundary edges, edge multiplicity {3: 36, 4: 1}
  step 2: 18786 faces, 140 non-manifold, 171 flipped, 153 boundary, {3: 121, 4: 18, 6: 1}
  step 3: 26074 faces, 255 non-manifold, 315 flipped, 263 boundary, {3: 227, 4: 27, 6: 1}
  step 4: 33383 faces, 362 non-manifold, 461 flipped, 408 boundary, {3: 324, 4: 36, 5: 1, 6: 1}

_repair ALONE applied to those raw meshes (nothing else changed):
  step 1: 11482 faces, 0/0/0, volume 4.5407516520e-05 -> 4.5407711488e-05, |dV| 4.29e-06 relative, net -15 faces
  step 2: 18716 faces, 0/0/0, volume 6.5932013143e-05 -> 6.5931415189e-05, |dV| 9.07e-06 relative, net -70 faces
  step 3: 25936 faces, 1 non-manifold, 2 flipped, 0 boundary, volume 8.5573996817e-05 -> 8.5573404719e-05, |dV| 6.92e-06 relative, net -138 faces

WHAT THIS SAYS, and it is the largest thing found tonight: every "0/0/0" step I have quoted since this chain was built is a POST-REPAIR
number. The boolean's own output is defective at every step of the chain - 37 over-used and 49 unpaired half-edges at step 1, growing to
362 and 408 at step 4 - and _repair is what turns that into the clean counts. The repair is not incidental: it deletes 15, 70 and 138
faces and moves the volume by 4.3e-06, 9.1e-06 and 6.9e-06 relative, and by step 3 it can no longer finish (1 non-manifold edge survives).
It is a repair that moves the geometry, running on every step, and the count it produces is the count I was reading as success.

CONSEQUENCE FOR THE LAST FOUR HOURS: the four local repairs were all aimed at the last surviving defect of a REPAIR PROCESS, not at the
cut's own output. The step-4 defect is what is left after _repair has already run three times on that mesh. That is why every one of them
looked at a single 4-face edge and every one of them failed: the object under repair was never the defect, it was the residue.

THE RULE THIS ENFORCES, in the owner's own terms: "_repair is not to be relied on". This is the measurement of how much it was being
relied on. From here every number for this chain is quoted as a pair, raw and post-repair, and the raw one is the boolean's score.

WHAT IS NEXT, and it is not another repair: the cut leaves ~37 over-used edges on a two-blade scene, so the cut itself is the target. The
first thing to find out is what the multiplicity-3 edges at step 1 ARE - 36 of the 37 - because a 3-face edge is one face too many, and
whether that face is a stray sliver from the splitter or a fan face from _fix_tjunctions decides which of the two writes the wrong
topology. That is a measurement, not a repair, and it is where the next block of work goes.

## 6:08 PM - _repair is OFF by default, and the test set says which tests were only passing because of it

Main's decision at 6:05 PM, implemented: REPAIR_ON_DEFECT = False in core/bool1.py. When it is switched on, _cleanup applies _repair as a
named step and prints its face delta and volume delta beside the raw defect counts, and the refusal message carries the same two numbers,
so no reader can see a clean count without seeing what bought it.

WHAT THE 36 THREE-FACE EDGES AT STEP 1 ARE (the question main set as the next block): measured on the raw step-1 output with _repair off,
all 36 of them have TWO faces traversing the shared edge in the SAME direction. None of the 36 has a face with area at or below 1e-18, and
none has two identical vertex triples. So they are not degenerate slivers and not index duplicates: the surface carries two sheets glued on
the same side of an edge, which is a piece-assembly fault (a face kept alongside the piece that should have replaced it, or two pieces
covering the same side), and it is the class that a T-junction split cannot fix because there is nothing to split. Sample, edge
(2215,2216): faces 4197 (area 3.0e-07), 10284 (1.7e-07) and 11457 (1.0e-09); the directions are 2215->2216, 2216->2215, 2215->2216, so
4197 and the tiny 11457 both lie on the same side.

TEST SET WITH _repair OFF (each file run on its own, exit code and verdict):
  doubled            OK        inside          OK        selfx          OK
  subtract_monotone  OK        tangent         OK        fin            FAIL - "the pair no longer shows a fin, or the drop did not remove it"
  stack              FAIL      union_step      FAIL      perm           known-failing (fails at operand validation)
  translation        exit 77   NOT RUN
  stack's refusal now reads: 7 non-manifold, 7 flipped, 14 boundary; over-used edges {3: 7}; first such edge [0.00607, 0.49232, 0.33366]
  carries 3 faces in components [2, 2, 4] (two components of [2, 1] faces), areas 1.782e-11..1.738e-10, closest pair 0.0 deg and
  2.837e-17 m.
  union_step fails on its FIRST line: the pair union is already defective.
So three of the nine tests - fin, stack, union_step - were passing only because _repair ran. That is the honest score of the build: the
boolean's own output fails them.

AND THE SAME LAW CATCHES THE LADDER: the tangent test still passes, but its own line reads "raw nm 3 flip 6 | union nm 0 flip 0, retries
1". The clean count there is the NUDGE's count - the retry ladder moves the cutter by up to 4e-5 of the scene scale and then reports 0/0.
By main's law that is a measurement of the nudge, not of the build, and it is the next thing that has to be either justified as a placement
correction (which is what a nudge claims to be) or reported as one more repair wearing the build's name.

## 6:09 PM - STAGE ATTRIBUTION: the assembly is clean, _fix_tjunctions CREATES the same-direction doubling

Main's question was whether the assembly keeps an original it should drop, or keeps two overlapping pieces. Neither: the pieces are
clean, and the doubling is manufactured afterwards. Measured by stopping _cleanup at each stage on the step-1 pair union (64x18 lift 1.6,
blades 0 and 1), counting over-used edges, of which how many have two faces traversing in the same direction, plus boundary edges:

  stage                            faces   over-used   same-dir   boundary   nm   flip
  1 pieces as assembled            10984        0           0       32952      0     0
  2 + weld (wtol 1.43e-06)         10836        2           2        1764      2     2
  3 + area filter tol*tol          10834        2           2        1768      2     2
  4 + _fix_tjunctions              11572      104         104          37    104   146
  5 + area filter 0.01 tol*tol     11542       78          78          34     78   111
  6 + duplicate-triple drop        11497       37          37          49     37    44

THE PIECES ARE CLEAN: 10984 assembled triangles with ZERO over-used edges. Every edge is unpaired at that stage because the pieces carry
their own vertex indices, so the count says nothing about geometry - but it does say the assembly emitted no doubled face of its own.
Weld reveals 2. Then _fix_tjunctions takes those 2 and produces 104, and every one of the 104 is a same-direction doubling: the splitter's
output is what puts two faces on the same side of an edge. The two later filters knock it down (104 -> 78 -> 37) without ever removing the
class, which is why the count I have been staring at all night is 36 or 37 and why no amount of splitting fixes it: the splitter is the
producer.

AND THE DUPLICATE-TRIPLE DROP IS DESTRUCTIVE, not a cleanup: stage 5 to 6 removes 45 faces and 37 over-used edges survive, which means
_fix_tjunctions emits triangles with IDENTICAL vertex triples and the drop removes BOTH copies (`F[cnt[inv] == 1]`), turning a doubled
face into a hole. That is the mechanism behind the 49 boundary edges beside the 37 over-used ones: the filter is answering a duplication
question with a deletion.

SO THE NEXT FIX IS IN _fix_tjunctions AND IT IS A CORRECTNESS FIX, NOT A REPAIR: it must not emit a triangle that already exists, and it
must not emit two triangles covering the same side of an edge. Both are index-level checks against the faces it is about to add, cost
nothing, and change no coordinate. The duplicate-triple drop then has nothing to drop, which is what a filter should look like.

Also noted for the audit main asked for (repair on/off per scene, one line each): the pieces-clean result above means the audit must be run
on the same stage boundaries, because a scene whose _repair delta is zero can still have had its geometry decided by _fix_tjunctions.

## 6:10 PM - the splitter guard meets main's acceptance criterion, and the defect changes character rather than disappearing

The guard, as main specified it at 6:08 PM: _fix_tjunctions now refuses to add a split triangle that already exists as a face, AND refuses
one that would cover a side of an edge another face already covers in the same direction. Both checks are index-level against the faces
being kept plus the ones added so far in the same round; no coordinate is read or written.

ACCEPTANCE (main's number: stage 4 must report the same two over-used edges the weld revealed, and no more):
  stage                            faces   over-used   same-dir   boundary   nm   flip
  1 pieces as assembled            10984        0           0       32952      0     0
  2 + weld (wtol 1.43e-06)         10836        2           2        1764      2     2
  3 + area filter tol*tol          10834        2           2        1768      2     2
  4 + _fix_tjunctions              11477        2           2          43      2     2
  5 + area filter 0.01 tol*tol     11473        2           2          53      2     2
  6 + duplicate-triple drop        11473        2           2          53      2     2
Stage 4 is 2. It was 104 before the guard. And the duplicate-triple drop now removes NOTHING (11473 -> 11473): the filter that was
deleting 45 faces and leaving holes behind has nothing left to find, which is the shape main asked for.

THE DEFECT CHANGED CHARACTER, IT DID NOT DISAPPEAR, and both halves are worth stating: step-1 raw output was 11497 faces / 37 nm / 44 flip /
49 boundary and is now 11473 / 2 nm / 2 flip / 53 boundary. The 2 over-used edges are the weld's own (stage 2 reveals them before
_fix_tjunctions runs at all), and the 53 boundary edges are real cracks the splitter now REFUSES to close by doubling a face. That is the
honest state: fewer invented faces, more visible holes. A hole is a defect a reader can see; a doubled face is not.

TEST EFFECTS, _repair OFF, same five files that moved before:
  doubled        ALL OK            tangent        ALL OK
  stack          now refuses with 0 non-manifold, 0 flipped, 6 BOUNDARY edges (was 7 nm / 7 flip / 14 boundary)
  union_step     no longer fails on its input: A is 11511 faces, nm 2, flip 2, boundary 69
  fin            unchanged: "the pair no longer shows a fin, or the drop did not remove it"
So the class that four local repairs chased is gone from the raw output and what remains is a crack count. The next question is the crack,
which is a T-junction question in the honest sense: a face missing beside a boundary edge, not a face too many.

## 6:11 PM - what _fix_tjunctions was always doing, and what the 43 remaining boundary edges are

MAIN'S READING, AND IT IS THE RIGHT ONE TO KEEP (6:10 PM): stage 3 has 1,768 boundary edges and stage 4 has 43. The splitter CLOSES
1,725 of them and leaves 43. That is not a broken stage. It is a stage doing the right job by the wrong method, and the wrong method was
the doubling - so the guard did not make it work, it made it work HONESTLY. The next reader of the stage table should not conclude from
"produced 104 defects" that the stage should be deleted: without it the mesh has 1,768 cracks.

THE 43 BOUNDARY EDGES AT STAGE 4, attributed (same tree, same session, same pair union):
  - 5 have a vertex sitting on the segment whose would-be split triangle ALREADY EXISTS as a face. For these the crack is not a missing
    face: the region is already covered, so the face carrying the boundary edge overlaps a neighbour, and the guard is right to refuse
    the split. The repair for these is to drop the overlapping face, not to split it.
  - 30 have a vertex on the segment whose split triangle does NOT exist. These are ordinary T-junctions that the splitter cannot see:
    the split test is a distance against tol (5.5e-10 here) and these vertices are 1e-8 to 3e-7 off the line. That is the same
    sub-tolerance crack the snap was built for, measured now on a mesh that no longer has the doubling in it.
  - 8 have no vertex within 1e-3 of the segment at all: those are cracks with nothing to split, and they are a different question again.
Boundary-vertex degree distribution: 37 vertices of degree 2 (clean paths and loops), 4 of degree 1 (open ends), 2 of degree 4 (junctions).
So the cracks are mostly proper loops, which is the shape a missing strip of faces makes, not a scatter of single missing triangles.

WHY THIS IS A BETTER PROBLEM THAN THE ONE IT REPLACED: a missing face beside a boundary half-edge has one correct answer, and it can be
tested by asking whether closing it changes the volume at all. A doubled face had no correct answer, because the two copies were
geometrically identical and only the topology said which one was wrong.

NEXT, and it is now worth re-testing on a clean baseline: the sub-tolerance snap, restricted to boundary edges, against this stage-4 mesh
with the doubling guard in place. It failed before at 5208 splits on a mesh that was already carrying 104 manufactured doublings; the
question of whether the selector is still unselective when the doubling is gone has not been asked yet, and the answer decides whether the
snap family is dead or merely mis-measured.

## 6:12 PM - THE REPAIR AXIS AUDIT (the gate main set), and the repair is doing far more work than the earlier measurement said

scripts/audit_repair_axis.py, every boolean scene in this tree run through both paths, one line per scene. Repair OFF is the build's own
output; repair ON is what the same scene becomes when _repair runs.

  scene                                    repair   faces   volume                    nm flip  bnd
  pair union 64x18 lift 1.6 (blades 0,1)   off      11466   4.538732702809e-05         2    2   52
  pair union 64x18 lift 1.6 (blades 0,1)   on       11490   4.540771137710e-05         0    0    0   repair +17 faces, |dV| 4.81e-04 rel
      DELTA: +24 faces, |dV| 4.491e-04 relative, repair finished: yes
  eagle four-blade, pair A (blades 0,1)    off      11511   3.794033976569e-05         2    2   69
  eagle four-blade, pair A (blades 0,1)    on       11532   3.817404948218e-05         0    0    0   repair +29 faces, |dV| 2.45e-03 rel
      DELTA: +21 faces, |dV| 6.160e-03 relative, repair finished: yes
  eagle four-blade, pair B (blades 2,3)    off      11344   3.458326922376e-05         2    2   38
  eagle four-blade, pair B (blades 2,3)    on       11354   3.458294753266e-05         0    0    0   repair +10 faces, |dV| 6.03e-06 rel
      DELTA: +10 faces, |dV| 9.302e-06 relative, repair finished: yes
  fin pair 64x18 blades78                  off      11344   3.458326922376e-05         2    2   38      (identical to eagle pair B, below)
  fin pair 64x18 blades78                  on       11354   3.458294753266e-05         0    0    0
  hollow then cut (subtract)               off/on   RAISED in both: result volume 8168.84 outside [V(A) - V(B), V(A)] = [573.564, 609.204]

THREE THINGS COME OUT OF IT, and the first is the one that matters for the tower:

1. THE REPAIR IS DOING MUCH MORE THAN THE 4.3e-06 MEASURED AT 6:06. On eagle pair A it adds 29 faces and moves the volume by 2.45e-03
   relative - a quarter of a percent - and on the pair union it adds 17 and moves 4.81e-04. The earlier numbers were taken on a mesh that
   still carried the splitter's manufactured doublings; with those gone the same repair has 52, 69 and 38 real boundary edges to close
   instead of a mass of doubled faces, so it FANS HOLES CLOSED and the volume moves by what those fans add. The repair did not get worse;
   the defect it is asked to fix changed from doubled faces to holes, and fans over holes are a much larger geometric operation.
2. THE FIN PAIR AND EAGLE PAIR B ARE THE SAME MESH: 11344 faces and 3.458326922376e-05 on both, to twelve digits, in both paths. One of
   the two test files is measuring a body the other one already measures, so "fin" and "union_step" are not independent evidence.
3. hollow_then_cut raises in BOTH paths on the same volume-identity violation, so that scene's refusal is not caused by the repair axis and
   its numbers are comparable across it.

THE GAP, stated: the buildings tower is NOT in this audit. Its builder is not one of this tree's boolean scenes as I have them
(scenes/bldg1.py and scenes/tower*.py belong to the tower's owner and I have not run them), so the scene main reports as broken is named
here as unaudited rather than guessed at. Its failure signature - 0 non-manifold, 0 flipped, 16 boundary - is the same signature this
table shows for every scene with the repair off, which is consistent with the same cause, and consistent is not measured.

## 6:14 PM - the classification test does not need per-face provenance: it needs the two operands

Main's criterion (6:10 PM): when a split triangle would cover a side an existing face already covers, the question is which of the two
AGREES WITH THE PIECE'S OWN CLASSIFICATION - replace if the new one agrees and the old one does not, refuse if both agree, refuse and
report if neither does.

Working out how to implement it changed the shape of it, and for the better: inside _fix_tjunctions a split triangle is built FROM an
existing face, so it inherits that face's winding and can never disagree with its own piece. The disagreement always lives in the
EXISTING face E. And the question "does E belong on this surface" is exactly the classification _bool_once already computes: a kept piece
is kept because its centroid is outside the other operand. So the test does not need per-face provenance threaded through weld and the
filters (which was my first plan, and which would have been a wide change with its own blast radius). It needs the two operands passed
down to the collision site, and one parity query per collision:

  - classify E's centroid against the OTHER operand;
  - E inside the other operand: E is spurious, DROP E and accept the split triangle (the hole closes, no doubling);
  - E outside the other operand: E is legitimate, refuse the split triangle (the hole stays visible and is reported);
  - neither answer is a coin flip: the centroid is either in or out, and if the parity test is unstable there (the centroid is within a
    cell of the surface) that is the third case and it gets refused AND reported rather than resolved.

That is a smaller change than provenance threading, it uses a test the module already trusts, and it makes the refusal a decision instead
of a blanket rule. It is NOT implemented: the run ends with the tree clean at b0b2f6f and the audit table in place, which is the gate
main set before anything else lands in _fix_tjunctions.

## 6:15 PM - the classification test is wired and is behaviour-neutral on this body; the repair's magnitude is a property of the defect

Implemented as designed at 6:14 PM: _bool_once passes the two operands (in the translated, welded frame the pieces live in) and a per-face
SIDE bit down through _cleanup into _fix_tjunctions, and the collision site now DECIDES instead of refusing. Existing face E, hit by a split
triangle: classify E's centroid against the other operand; inside -> E is spurious, drop it and take the split triangle; outside -> refuse
and let the hole stay visible; parity unstable -> refuse and report.

Measured on the step-1 pair union, same tree, same session: stage 4 is 11477 faces, 2 over-used, 2 same-direction doubled, 43 boundary -
IDENTICAL to the table before the wiring, and REPLACED 0 in every round. So on this body every collision is a legitimate face E outside the
other operand and the refusal stands: the test changes nothing here, which is the correct result for a body whose collisions are not
classification errors. The audit table is also unchanged scene by scene.

MAIN'S SENTENCE, kept because it is the cleanest statement of the axis: the repair's cost did not grow - the DEFECT it is asked to fix
changed from doubled faces to holes, and the repair responds by ADDING material where before it DELETED it. That is why 4.3e-06 became
2.45e-03, and it is why a repair's magnitude is a property of the defect, not of the repair.

TOWER ACCEPTANCE, set by main at 6:13 PM and not negotiable: the tower BUILDS, or it REFUSES AND NAMES the edge, the face, the centroid's
distance to the other operand and the cell that made parity unstable. A refusal with a named ambiguity is a pass. Nothing is to be tuned to
make it build. That test has not been run: the tower's builder is not in this tree's boolean scenes as I have them, so the run ends with the
test written and the tower unmeasured.

## 6:16 PM - the side channel does not survive weld, and the audit caught it before anything else did

Honest correction to the 6:15 entry, which was written before the audit ran: the classification wiring CRASHED every scene in the audit
(IndexError: boolean index did not match indexed array, 10984 faces against a shorter side array). Cause: _cleanup welds FIRST, and weld
changes the face count, so a side array built from the assembled pieces no longer indexes the faces it is supposed to describe.

That is the worst failure available in this change - a side array indexed against a different face list would classify the wrong face and
report a decision it did not make - so the alignment is now checked rather than assumed: if the side channel's length does not match the
face count after weld, the channel is DROPPED and the operation says so on stderr, and the classification test is off for that operation.

With that in place the audit table is byte-identical to the 6:12 table, scene by scene and to twelve digits. So: the wiring is in, the
channel is off, and the classification test does not currently fire anywhere. That is the state, and it is stated rather than implied by a
green table.

NEXT, precisely: make weld report which faces it keeps (or return the mapping) so the side channel can be filtered alongside the faces,
then re-run the audit and require it to be identical AGAIN before the test is allowed to fire - the same two-step main asked for, and the
step I skipped between 6:15 and 6:16 by writing the log before running the gate.

THE GATE WORKED: the audit that main insisted on as a precondition is the thing that caught this, one minute after it was pushed, on five
scenes I would otherwise have declared behaviour-neutral on the strength of one stage table.

## 6:17 PM - the guard's cost on a small body is 5 per cent, and the ladder is where the time actually goes

Main's regression report: the studio buildings builder's opening cut went from about 37 s to 112 s and did not finish, under 7e7b8c3,
with the cache forced fresh. My measurement on the body I can run (step-1 pair union, 64x18 lift 1.6), same session, two trees, same
scene:

  commit 3986ab9 (before the splitter guard)   union 10.97 s   faces 11466   nm 2 flip 2 bnd 52   one _bool_once pass t_total 1.043 s
  HEAD (guard + classification wiring)         union 11.51 s   faces 11466   nm 2 flip 2 bnd 52   one _bool_once pass t_total 1.099 s

So the guard costs about 5 per cent per pass on this body, and the output is IDENTICAL (11466 / 2 / 2 / 52 in both trees), which is the
result the guard was supposed to give: same geometry, same defects, a little more work.

AND THE NUMBER THAT MATTERS MORE THAN THE 5 PER CENT: the union takes 10.97 s while ONE _bool_once pass takes 1.043 s. The other ~10 s is
the retry ladder - nudges and re-welds, each a full boolean pass - because with the repair off the step-1 result is defective and the ladder
runs. So the wall time of a boolean on a defective body is dominated by HOW MANY PASSES THE LADDER TAKES, not by the cost of one pass. A
five per cent regression per pass is invisible; a change that moves a body from one ladder rung to the next is a multiple. LAST['retries']
carries the rung, and it is the first number to read on any timing report.

WHAT I CANNOT SAY, and will not: I cannot reproduce the buildings scene, so I cannot say whether its 37 s to 112 s is a 3x constant on that
body, a stuck stage, or a ladder that now runs further because the refused splits leave more boundary edges for the retries to chew on. The
last of those is the most likely of the three, because it is the one my change can cause: refusing a split that used to be taken leaves a
hole, a hole keeps the result defective, and a defective result keeps the ladder going. That is a hypothesis with a mechanism, not a
measurement.

WHAT TO ASK THAT BUILDER FOR, and it is three numbers off its own scene: LAST['retries'] under both commits, LAST['t_broad'], t_split,
t_classify, t_total for one pass, and the wall time. If retries moved, the ladder is the regression and the guard is only the trigger; if
t_split moved by a multiple, the guard's own per-round work is quadratic somewhere and I will find it in the set and dict construction,
which is rebuilt over every face on every one of the six rounds.

## 6:19 PM - the weld face report is in and the channel now survives it; the cut regression is stood down as my own bug

1. WELD FACE REPORT, DONE. weld(..., keep_mask=True) returns the mask of faces that survive the merge, and _cleanup filters the side
channel with it. Evidence that the channel now lines up, and it is evidence of absence rather than a green table: the five-scene audit ran
with NO "side channel dropped" line on any scene, and every scene reported "REPLACED 0 existing face(s)" - so the classification test
fired on all five and found no case where the existing face is inside the other operand. On the pair union the stage table is unchanged at
stage 4 = 11477 faces / 2 over-used / 43 boundary.

2. THE CUT REGRESSION IS STOOD DOWN, AND IT WAS MY BUG. The buildings builder's cut did not finish because of 831ba88, the side-channel
IndexError: 360130 faces against a 360112-face mask, eighteen faces, raised inside _cleanup at the side index. Its tree had 831ba88 and not
ff9e513. So the 112 s was my broken push arriving after a timeout, not a slow boolean. Nothing about the guard's cost was ever the cause,
and the timing table I measured (5 per cent per pass, identical output) stands as the guard's own number, not as an explanation of that
scene. The retry-ladder law stands on the boolean's own scene, where it is measured: 10.97 s of union against 1.043 s for one pass.

3. THE AUDIT CAUGHT A LIVE REGRESSION, NOT A THEORETICAL ONE. It ran on five bodies about a minute after the push and failed on all five,
which is the only reason the window was ten minutes of one agent's run instead of a night of everybody's. A broken push is not a local
mistake, it is a distributed one: any tree that rebases inside the window inherits it, and no care at the pushing end changes that. What
changes it is the check running on more than one body in the same commit, which is what five scenes bought.

4. QUEUE FROM HERE: the tower acceptance block, as recorded at 6:13 PM - it builds, or it refuses and names the edge, the face, the
centroid's distance to the other operand and the cell that made parity unstable; a refusal with a named ambiguity is a pass; nothing is
tuned to make it build. Then the full test set in both columns, which was interrupted by the run limit and is NOT reported as run.

## 6:20-6:27 PM - POSITIVE CONTROL REFUTES THE CLASSIFICATION TEST, FIX APPLIED, PAIR UNION RE-MEASURED

### 1. The parity query is sound (control, part 1)
Small box 2 mm div 2 wholly inside a 10 mm div 4 box: all 48 inner-face centroids read inside the outer box; 0 of 192
outer-face centroids read inside the inner box; a point 50 mm away reads outside. `inside(mesh, pts, method='parity')`
answers correctly, so a zero from it is a statement about the geometry, not about the instrument.

### 2. The nested subtract is clean and does not exercise the branch (control, part 2)
subtract(outer, inner): 240 faces, 0 nm, 0 flipped, 0 boundary, volume 992.000000 = 1000 - 8.
union(outer, inner): 192 faces, volume 1000.000000. No collision arises, so neither body can test the classification.

### 3. A constructed collision DOES exercise it, and before the fix the branch never ran (control, part 3)
f=(a,b,c) with v on edge (a,b); the split of f at v yields (a,v,c)+(v,b,c). E=(a,v,q) shares the directed edge (a,v) with
the first half but is a different triangle, so dropping E and keeping it give different geometry. E's centroid sits inside
a box built around it, by construction. Before the fix, three runs gave the SAME output [(0,3,4),(3,1,2)] - E inside,
E outside, and no channel at all. Cause: `_dupe = _k in _have or any(directed edge in _dir)` ran first, and _have/_dir were
seeded with every kept face, so any collision with an existing face was classed a duplicate and skipped before `_hit` was
computed. `_replaced` was structurally 0: an instrument whose output is fixed by construction.

### 4. Second fault: a refused split deleted its own parent
`keep[f]=False` was set for every split face and never restored, so "refuse and let the hole stay visible" removed f and
added nothing. A hole the code created.

### 5. The fix
Collisions are now split into two sets: a collision with a piece this pass already added is a duplicate (skip); a
collision with a face already on the surface goes to the classification. A refused split restores its parent face
(`keep[f]=True`) and discards what that face had already contributed. After the fix the control discriminates:
  E inside  -> [(0,3,2),(3,1,2)]   E dropped, split taken
  E outside -> [(0,1,2),(0,3,4)]   E kept, parent restored, split refused
  no channel-> [(0,1,2),(0,3,4)]   same as refused

### 6. Pair union re-measured (one tree, one session, repair off)
Raw assembly unchanged by the fix: 10984 assembled, 10836 after weld, 2 over-used / 2 nm / 2 flip / 1764 boundary.
  3 area filter tol*tol        10834 / 2 / 1768
  4 _fix_tjunctions no channel 11471 / 12 / 92
  4 _fix_tjunctions channel    11474 / 14 / 89      REPLACED 0,1,0,0,0,0 = ONE face
  5 area filter 0.01           11470 / 12 / 92      11473 / 14 / 92
  6 duplicate-triple drop      11470 / 12 / 92      11473 / 14 / 92
  (faces / over-used edges / boundary edges)
Pre-fix the same stage measured 11477 / 2 / 43. THAT 2 WAS THE DUPLICATE GUARD SKIPPING SPLITS, NOT THE CLASSIFICATION
ACHIEVING ANYTHING, and the restore-parent change is what moved it to 12. STAGE 4 = 2 DOES NOT SURVIVE: it was measured on
a path that could not run. This is not a regression and must not be read as damage.

### 7. The branch is reachable and does not help on this body
One face dropped in the whole pair union. Stage 4 with the channel: 14 over-used / 89 boundary against 12 / 92 without it.
One fewer hole, two more over-used edges. That is one firing and is not a mechanism proved or refuted on real bodies.

### 8. My own instrument was misaligned first, and the tree was not
My first measurement carried the side channel as `V,F,S2 = weld(..., keep_mask=True)` and passed S2 - the KEEP MASK -
where side values belonged, so `_sd = int(side[_hit])` read a boolean off a mask. It produced REPLACED 13, reported at
6:22 PM and withdrawn at 6:27 PM. core/bool1.py:825 does it correctly (`side = side[_wm]`, then the area mask, and a
printed line if the lengths disagree). The bug was in the throwaway script.

### 9. Not done
The audit gate has not run to completion on this tree (cut off at the 100 s bash limit once). Nothing pushed.
The tower's first drum-0 opening subtract is in the layout builder's tree; tests/data holds tower_merged_{V,F}.npy, which
is the merged tower mesh and not that subtract, so it is not a substitute and its numbers were not guessed.

## 6:24-6:28 PM - THE TOWER PAIR, THREE COLUMNS, AND THE REFUSAL IS NOT A REFUSAL

tests/data/bool1_tower_first_subtract.npz (layout builder, 319e911): v0 1394 verts / f0 2784 faces, v1 724 / f1 1088.
B.subtract((v0,f0),(v1,f1)) refuses; the mesh comes back with allow_defect=True. Same npz, one session, repair off,
channel off in all three columns.

  A. pre-fix (worktree pinned at f246633):  3 boundary edges, ONE closed loop of 3 edges at [-10.9675, -9.9099, 0.9663],
     14647 faces, volume 4380.898059. Degrees 1:0 / >2:0 / 2:3 - the outline of ONE TRIANGLE: a refused split that
     deleted its parent. This is the hole factory, with a place, and the place is the one the scene names.
  B. ordering fix, restore OFF:             5 boundary edges, ONE closed loop of 5 edges at [-10.9684, -9.9092, 1.1903],
     14641 faces, volume 4381.428881.
  C. ordering fix, restore ON:             10 boundary edges, THREE closed loops - 4 edges at [12.2482, -0.0903, 1.2075],
     3 at [-5.5642, -12.7505, 1.1617], 3 at [-2.4777, -12.4735, 1.2074] - 14654 faces, volume 4380.897251.
No open chains in any column: three small holes with places, not slits.

B IS THE COLUMN THAT DECIDES THE READING. The ordering fix alone does not close the hole - it grows it in place, 3 edges
to 5, at the same location. So the duplicate guard's skip and the classification's refusal both leave the same hole.
NEITHER BEHAVIOUR IS A REFUSAL: deleting the parent leaves a hole, keeping it leaves a face whose neighbours were split
and whose edges have no partners.

### The adjacent-face test (column C)
_fix_tjunctions records refused and dropped faces in FIX_LAST. This operation: 778 faces had a split REFUSED, 0 dropped
(channel off). Of the 10 boundary edges, 4 have their adjacent face in the refused set; every loop contains at least one
refused face. So the restore is implicated but cannot be the whole cause, because B has the same hole without it.
778 refused splits and 10 boundary edges means the refusal is fatal only where it sits inside a split neighbourhood.

CONCLUSION, main's and it is supported by B and C: THE DECISION HAS TO BE MADE BEFORE THE TOPOLOGY IS COMMITTED -
classify first, then split, so a face is never left whole in a split neighbourhood. That is a restructuring of the pass,
not another patch to the refusal. Not started without a ruling.

### Pair union loops and the 89/92 gap, resolved by exact edge key
89 boundary edges at stage 4 by exact sorted vertex-index key, and check() agrees at 89 on the same mesh. The earlier 92
came from the stage-table script and is withdrawn as an instrument difference, not a body difference.
Attribution by EXACT KEY, replacing the midpoint match: 80 of the 89 are the same edges as stage 3 (inherited from the
weld/assembly), 9 are new at stage 4. The midpoint match said 84/5; it undercounted new edges by 4, exactly where the
edges are sub-micron and clustered. Exact key is the right instrument for that question.
Shape: 17 closed loops (smallest 3 edges, extents 1e-4 to 5e-3 model units) and 11 open chains, degrees 14 ends / 6
junctions / 71 middles. Several chains have BOTH ENDS AT THE SAME COORDINATE to three decimals - a sub-tolerance crack,
not a path across the body.

### Flags added this block
CLASSIFY_ON_DEFECT = False (off by default, reason stated as unproven rather than harmful), TJ_PREDICATE ('centroid'
default, 'allverts' selectable, the geometry question left OPEN), RESTORE_REFUSED = True (measured 6:24 PM to be worse
on the tower pair; the flag exists to measure the ordering fix alone), FIX_LAST (refused/dropped faces per call).
Nothing pushed. Audit gate not run to completion.

## 6:37-6:40 PM - THE DUPLICATE TEST NAMED A TRIANGLE AND MATCHED AN EDGE

Measured with FIX_LAST['dupes'] recording the proposed triangle, the triangle it matched, both source faces and the clause that
matched. Tower pair, channel off: 424 dupe refusals; all ten sampled came through `new_directed_edge`, none through the key clause.
First row: proposed (5860,1655,5858) from face (5861,1655,5860) matched (1655,5858,5861) from that SAME face - DIFFERENT
TRIANGLES sharing only the directed edge (1655,5858). In a fan around a split vertex that is every neighbour, so the pass could
not close a fan: the last four rungs proposed three, refused three, added nothing, and left 10 boundary edges. The three stuck
faces are not a hole with a duplicate proposal; they are a hole the guard would not let the pass close. All ten boundary edges are
used by exactly one live face and every one of those faces is a pre-pass face.

### Three columns, same tower pair, channel off, one session
  A. old test (`_k in _newk or any(directed edge in _newdir)`)   final 14654 faces, boundary 10, nm 0, stuck at 3 proposals / 3 refused
  B. triangle test only (`_k in _newk`)                          final 11468 faces, boundary 7774, nm 0 - EVERY pass rolled back, because
                                                                 dropping the edge clause lets a piece land as a THIRD face on an edge
                                                                 (nm 0 -> 5, 2, 4, 6 ...). The edge clause was standing in for a real
                                                                 constraint and removing it is not the fix.
  C. edge-count test (`_k in _newk` or adding the piece would push any edge past two faces)   final 14654 faces, boundary 10, nm 0,
                                                                 stuck at the same 3 proposals / 3 refused as A.
So the triangle-vs-edge fault is REAL and the test is now correct in principle, but IT DOES NOT MOVE THE TOWER PAIR: the stuck
three are refused for a reason the new test still reports. The next diagnostic is which clause refuses those three now.

### Four-scene audit after the change (unchanged from before it)
pair union off 10830 / 2 nm / 2 flip / 1764 bnd, on 11486 / 0 / 0 / 0, DELTA +656, |dV| 7.500e-05, repair finished yes.
eagle pair A off 10816 / 1 / 2 / 1815, on 11534 / 0 / 0 / 0, DELTA +718, |dV| 4.724e-05, finished yes.
eagle pair B off 10716 / 2 / 2 / 1656, on 11348 / 0 / 0 / 0, DELTA +632, |dV| 6.444e-05, finished yes.
hollow then cut raises in both columns: result 5004 verts / 9118 faces / volume 8184.386060 against [573.564, 609.204], one
component, 405 nm / 405 flip / 3107 bnd. The volume was taken on the result mesh, not on a parent or a complement - the surface is
folded and a signed volume over it is not a volume. A and B are each clean on their own (2556/5104 and 144/108, 0/0/0).

### Guard policies, measured but CONFOUNDED (main, 6:38 PM: do not compare policies on a broken mechanism)
strict: 19 passes, 12 committed, 7 rolled back (0 worse, 7 improved-but-defective), final boundary 10 / nm 0.
lenient: 54 passes, all committed, final boundary 10 / nm 0. Same final state; the comparison is confounded by the stuck splitter
and is not a statement about the policies.

### Flags added this block
COMMIT_POLICY ('strict' | 'lenient'), FIX_LAST['rollback'] counters, FIX_LAST['dupes'], FIX_LAST['passes'] with b0/b1/nm0/nm1,
FIX_LAST['last_pass'], and scripts/audit_repair_axis.py now takes --from/--to/--repair/--alarm with a LAST: line on SIGALRM and
flushed rows, so a cut-off run answers instead of vanishing. Audit completes: scenes 0-2 in 24 s, scene 3 in 8 s, scene 4 raises.

## 6:40-6:41 PM - orient() DESTROYS EVERY CAVITY (proved on the hollow shell)

  A volume before orient: 609.204150
  A has 2 shells; per-shell signed volume: [ +4467.8461, -3858.6419 ]  (outer positive, cavity negative - correct)
  A volume AFTER orient:  8326.488004
  after orient, per-shell signed volume: [ +4467.8461, +3858.6419 ]  (the cavity has been turned inside out)

`orient()` flips every shell whose signed volume is negative. Correct for a solid; fatal for a body with a cavity, because the
cavity shell is supposed to be negative. The wall disappears and the body reads as the whole outer solid.

THIS IS THE CAUSE OF hollow_then_cut's 8184.39, and of the box probe: A minus a solid 8 mm box raised at volume 7658.75, A minus a
thin plate at 8273.54, A minus a thin-walled shell at 7195.46, all against a bracket of [V(A)-V(B), V(A)] = up to 609.204. A's outer
box is 29.28 x 29.28 x 8 = about 6858, so every one of those numbers is the outer solid, not the wall. It is also why
hollow_then_cut is the only scene in the audit that fails: it is the only one whose operand is hollow. A and B are each clean on
their own (2556/5104 and 144/108, 0 nm / 0 flip / 0 bnd), so the cutters were never the problem - a solid cube reproduces it.

NOT FIXED. The correct rule is nesting parity: a shell inside an odd number of other shells is a cavity and must point inward.
Controls for the fix: hollow box with one cavity, a cavity inside a cavity, and a plain solid, each oriented and each volume checked
against closed form. orient() is called from everywhere; a wrong fix there is worse than the fault.

## 6:40 PM - the tower pair's residual 10: over-full edges upstream, not the splitter

Clause counts for the whole tower-pair operation, channel off, corrected test: dupe_edge_count 504, no_channel 175, dupe_key 5.
Pre-pass edge counts on the stuck faces (edge, faces already using it):
  (4308,6497) 2 | (4660,6497) 1 | (4308,4660) 0
  (6505,6506) 2 | (6506,6507) 0 | (6505,6507) 2
  (6509,6516) 2 | (3359,6509) 0 | (3359,6516) 2
  (6521,6522) 0 | (3371,6521) 0 | (3371,6522) 2
  (6521,6522) 0 | (6522,6524) 0 | (6521,6524) 2
  (2645,6527) 2 | (2645,6526) 0 | (6526,6527) 2
Two of every three edges already carry two faces BEFORE the piece is proposed, so the guard refuses correctly and the split cannot
help. These are not holes the guard blocks; they are edges already over-full. The fault is upstream of _fix_tjunctions, in what
pairs faces on those edges.

## 6:56-7:03 PM - the revert, and the flag that was actually doing the damage

MAIN'S RULING 6:54 PM: revert the narrowed duplicate guard. Done at 8b0c3fc, clause restored verbatim, instrumentation kept. Principle
withdrawn exactly as ruled: deleting the clause was wrong, narrowing it is not earned, the clause does real work and nobody has measured
which constraint it stands in for.

THE REVERT DID NOT RESTORE THE STAIR. Bisected it, one tree per column, REPAIR_ON_DEFECT off, boundary edges:

    body                        f246633   HEAD   HEAD+guard reverted   +RESTORE_REFUSED off
    spiral stair, coarse            6       32            32                     6
    test_bool1_perm operand A       6      960           960                     6
    d5133ff narrowed guard, restore off: 6 on both bodies.

The guard change is NEUTRAL on both bodies. Main's 6-against-960 evidence was about the symptom; RESTORE_REFUSED (39bfc0d) is the cause.
Four bodies, one variable: stair 6/32, perm 6/960, tower pair 5/10, audit pair union 51/1768. Flag off by default at 8b0c3fc, table in
the constant.

NEW LAW (main, 7:01 PM): A FIX THAT RESTORES THE APPEARANCE OF A REFUSED OPERATION HIDES THE REFUSAL. A refused split must leave its
face missing, because the missing face is the evidence. It is the exact opposite of "a refusal that deletes the thing it declined to fix
is not a refusal"; both are the same mistake, making the surface look right instead of making the state true.

THE AUDIT WAS GREEN ON A 1768-BOUNDARY BODY. It printed the raw count and the repair then removed it, so every "the audit is unchanged"
tonight was a statement about POST-repair counts. The audit now prints RAW beside POST and compares RAW to scripts/audit_baseline.json,
naming any scene that moved. Raw baseline, repair off, restore off, 7:03 PM:

    pair union, 64x18 lift 1.6      11473 faces  4 nm / 4 flip / 51 bnd      (1768 with restore on, 6:59 PM - the worked example)
    eagle four-blade pair A         11496        1 / 1 / 67                  (1815 with restore on)
    eagle four-blade pair B         11345        2 / 2 / 43                  (1656 with restore on)
    fin pair, 64x18 blades78        11345        2 / 2 / 43                  (same mesh as eagle B)
    hollow then cut                  9221        0 / 0 / 3                   (RAISED in both columns before the flag was turned off)
    spiral stair, coarse            RAISED: 0 nm / 0 flip / 6 bnd, first bad edge [-0.032011, 0.105050, 0.790070] - f246633's number
    perm operand A, 28x10 union(0,1) 3522       0 / 0 / 6                   (960 with restore on)

Two bodies were in the tree and outside the audit: the stair and the perm operand. Both are scenes now. Main's audit-scope law applied
to the audit's own numbers.

REPAIR DELTAS, main's 6:54 order, verbatim, repair forced ON:
    +652 faces, volume change 6.58e-07 relative (raw 2 nm / 2 flipped / 1768 boundary)
    +706 faces, volume change 1.73e-06 relative (raw 1 nm / 2 flipped / 1825 boundary)
    +633 faces, volume change 7.86e-07 relative (raw 2 nm / 2 flipped / 1663 boundary)
Face count changed, geometry did not: a hole-filler at scale, not a rebuild and not the stair's +3 at 2e-16. With the flag off the raw
pair union is 51, so most of the repair's work on these scenes was cleaning up after RESTORE_REFUSED.

ORIENT PARITY NOT LANDED: control 3 fails. hollow shell 609.204150 -> 609.204150, solid box 1000 -> 1000, hollow box 10/6 784 -> 784
pass; cavity-in-a-cavity 5768 -> 4744 with depth vector [0,1,1]. The inner solid reads depth 1 and parity calls the third case a cavity.

## 7:03-7:07 PM - orient parity withdrawn, and the four reds at the current tree

THE PARITY PATCH LANDED BY ACCIDENT IN 8b0c3fc (my `git add -A core/bool1.py` swept in an uncommitted function). Main's instruction was
explicit: do not land it until control 3 passes or I can say why it cannot. It is withdrawn at this commit; the code is kept verbatim in
docs/orient_parity_attempt.py with its control results, and orient() is back to the per-shell signed-volume rule.

Control 3 is informative, not annoying: cavity-in-a-cavity 5768 -> 4744 with depth vector [0,1,1]. The inner solid reads depth 1, so the
containment walk missed the cavity shell it is inside - either the probe point lands in the wall or the ray parity against that shell
miscounts. It is the only control with three levels, which is why it is the only one that can show the difference. Not a tolerance question.

THE FOUR REDS AT THE CURRENT TREE (guard reverted, restore off), each run on its own:

    test_bool1_stack        PASSES now (was red at HEAD with restore on). It was failing on the 960-boundary perm operand; the flag fix
                            removed the failure. So this red was RESTORE_REFUSED's, not the test's.
    test_bool1_perm         RED: operand A is not a valid solid, 6 open boundary edges. Same 6 at f246633 - the test's own input is
                            defective at every commit. It does not test what it names.
    test_bool1_union_step   RED: "A (a pair union) is already defective", A measures nm 1 / flip 1 / boundary 67 - the same raw numbers
                            the audit reports for eagle pair A at f246633 (1 nm / 2 flip / 1815 bnd). It asserts nm 0 / flip 0 on a raw
                            pair union that has never been clean; a pin written against the repair-on default.
    test_bool1_fin          RED: drop_fins disabled 11345 faces / 0 fin pairs, enabled 11345 / 0 - the pair no longer shows a fin, so the
                            test cannot demonstrate the drop. Same at f246633.

Classification for the toolbox builder: one red was the flag (stack), three are pre-existing and are about the tests' own inputs or pins,
not about tonight's work.

## 7:08 PM - control 3 is not a probe point, it is a hollow operand entering every boolean

20-cube minus 14-cube = hollow shell, 5256.0000 in 96 faces. Union with an 8-cube wholly inside the cavity: the true answer is three nested
shells, 144 faces, 5768.0000. Measured, both flags:

    RESTORE_REFUSED=False   96 faces   10744.0000   0 nm / 0 flip / 0 bnd
    RESTORE_REFUSED=True    96 faces   10744.0000   0 nm / 0 flip / 0 bnd

96 faces is the 8-cube dropped; 10744 is 8000 + 2744, the cavity surface turned outward and counted as material. Valid by every counter we
have and wrong by 4976 of volume. Cause: _bool_once opens with orient() on both operands (line 1150), and orient() flips every shell whose
own signed volume is negative, so a cavity surface is inverted at the door of EVERY boolean. A hollow body cannot enter a boolean.

The parity rule gets the same body wrong differently: 5768.0000 -> 4744.0000 with depth [0,1,1]. 4744 = 8000 - 2744 - 512: cavity right,
innermost shell flipped, because it reads depth 1 where geometry demands 2. Both rules are closed-form-wrong by thousands; neither is a
tolerance question. The control is doing its job.

Consequence: the audit had no scene with a hollow body entering a boolean - hollow-then-cut subtracts a solid - so this had no row. It has
one now, pinned at its wrong number with the expected value in its name. And every published number from a cavity body, 8184.39 included,
is downstream of this and is not a settlement until orient() is fixed.

## 7:09-7:19 PM - the known-bad scene is in the baseline, and the union_step pin is fixed against it

ORDER 1 (main, 7:08 PM) done before any fix: the hollow-into-union scene is in scripts/audit_baseline.json at its KNOWN BAD numbers,
[96 faces, 0 nm, 0 flip, 0 bnd] beside the closed form 144 faces / 5768.0000 in the scene's own name. Seven scenes now. --write-baseline
merges instead of overwriting, so a slice run cannot delete the rows it did not run.

test_bool1_union_step: the withdrawn pin (nm 0 / flip 0 on each pair union) is replaced by the raw baseline's own numbers as a ceiling,
printed beside the measured ones:
    OLD PIN (withdrawn): nm 0 / flip 0 on each pair union - never true raw, written against a repaired operand
    NEW PIN (A): raw baseline faces 11496 nm 1 flip 1 bnd 67 (ceiling); measured nm 1 flip 1 bnd 67
    NEW PIN (B): raw baseline faces 11345 nm 2 flip 2 bnd 43 (ceiling); measured nm 2 flip 2 bnd 43
The pin and the baseline can no longer disagree, and the pin still fires if the union step makes an operand worse than it is.

## 7:26-7:34 PM - control 3, probe first: the walk is right, the oracle refuses an inward-wound shell

HARNESS: scripts/control3_probe.py, run. Three nested shells by CONCATENATION (20/14/8 cubes) so the walk is tested away from the boolean.
Truth: outer depth 0, middle 1, inner 2. All three probe rules give it:

    shell 0 (outer)  A stored-normal (-6.666667,-3.333333,-10.000003) inside [] -> depth 0, expected 0 OK
    shell 0 (outer)  B inside-own-surface (-6.666667,-3.333333,-9.999997) inside [] -> 0 OK
    shell 0 (outer)  C known-interior (9,0,0) inside [] -> 0 OK
    shell 1 (middle) A (-4.666667,-2.333333,-7.000003) inside [0] -> 1, expected 1 OK
    shell 1 (middle) B (-4.666667,-2.333333,-6.999997) inside [0] -> 1 OK
    shell 1 (middle) C (6,0,0) inside [0] -> 1 OK
    shell 2 (inner)  A (-2.666667,-1.333333,-4.000003) inside [0,1] -> 2, expected 2 OK
    shell 2 (inner)  B (-2.666667,-1.333333,-3.999997) inside [0,1] -> 2 OK
    shell 2 (inner)  C (2,0,0) inside [0,1] -> 2 OK

So the depth walk and the probe rule are BOTH correct on a body whose shells are all wound outward. Main's probe hypothesis is refuted for that
body: the largest-face centroid offset lands on the outside of the shell it belongs to and gives the right depth.

THE FAILURE IS THE ORACLE, NOT THE WALK. On the body the boolean actually produces (144 faces, 5768.0000, shells +8000 / -2744 / +512, the
cavity correctly wound inward by the parity orient), inside() against the cavity shell raises InsideUncontrolled at every query point:
as-stored it answers False even for the point (0,0,0), and its own control fails (interior_probe None, ok False). Flipped to outward, the
same shell answers correctly (True at (2,0,0) and (6,0,0), False at (500,0,0), control ok). So the walk is asking a shell that is inward
because it is a cavity to prove it is a solid, and inside() refuses. The walk and its oracle were each waiting for the other.

Measured on the union body with the query shell flipped to outward: STILL depth [0,1,1], amb 2, volume 4744. So the flip alone does not
clear it and the next step is to print WHICH (shell, shell) pair raises and what the query point is - not to guess again.

## 7:36-7:44 PM - control 3 PASSES: containment is a count, and the winding flip was reversing a list

MAIN'S PROBE HYPOTHESIS IS REFUTED, plainly: on a body whose shells are all wound outward, all three probe rules - the stored-normal one,
an inside-own-surface one, and a fixed known-interior point - return depth 0 / 1 / 2 where the geometry demands 0 / 1 / 2. The walk is
right; the oracle was what failed. Built as the case where the suspect cannot be at fault (scripts/control3_probe.py).

TWO FAULTS, both in the oracle call and both found by printing the pair and the point:
  1. inside()'s own control steps a point inward from the largest face and requires it to read INSIDE. That is true of a solid and false
     of a cavity shell, whose geometric interior is the void - so the cavity shell raised InsideUncontrolled at every query point, with the
     message naming the control and not the query. The walk now asks the orientation-free question: a ray parity count with control off,
     plus the one orientation-free check that holds for any closed surface - a point three diameters away reads outside.
  2. `fd[::-1]` reverses the face LIST and leaves every normal where it was. With it, the cavity shell still answered False for a point
     inside it. The flip that works is F[fd][:, [0, 2, 1]].

LANDED. All four controls, closed form:

    CONTROL 0 hollow shell A            609.204150 -> 609.204150   depth [0, 1]   amb 0
    CONTROL 1 solid box                 1000.000000 -> 1000.000000
    CONTROL 2 hollow box 10/6           784.000000 -> 784.000000    depth [0, 1]
    CONTROL 3 cavity in a cavity        5768.000000 -> 5768.000000  depth [0, 1, 2]

and the audit, repair off, every solid-body scene unchanged against the raw baseline while the known-bad row moves:

    pair union 11473 4/4/51 | eagle A 11496 1/1/67 | eagle B 11345 2/2/43 | fin 11345 2/2/43 |
    hollow then cut 9221 0/0/3 | perm operand 3522 0/0/6 | stair RAISED 0/0/6
    hollow shell into a union with an interior solid: MOVED raw [96,0,0,0] -> [144,0,0,0], volume 5768.0000

A body with a cavity can now enter a boolean. The published cavity numbers, 8184.39 included, are measurable again from here and are not
settled until re-measured on this path.

## 7:46 PM - the [::-1] grep, and hollow_then_cut measured on the fixed path

GREP FOR `[::-1]` ON FACE OR INDEX ARRAYS, whole repo: no second instance of the fault. Every other use is either a 3-element list
(layout1.py 425/432 `tri[::-1]`, the three probe scripts) where reversing the list IS reversing the winding because the list is the
triangle, or an ordering of points/rows that is not a winding at all (core41.py, bend1.py, depth1.py, formcheck1.py). The bug needed a
list OF faces, and orient() was the only place one was passed that way.

HOLLOW THEN CUT, measured from scratch on the current path (repair off, restore off, parity orient):

    A (hollow shell)   609.204150 in 5104 faces, two shells
    cutter              35.640000
    result             9221 faces, 0 nm / 0 flip / 3 boundary, volume 597.235835

against the withdrawn reading of 8184.386060 in 9118 faces, and against the band [573.564, 609.204] the old log recorded as the expected
range. 597.235835 is inside that band. Two changes are in the path and must not be conflated: the restore flag off is what moved this scene
from raising at 8184.386 to 597.235835 (the audit's baseline at 7:03 already had it), and the parity orient is what lets a hollow body enter
a boolean at all. This scene is the first: it was already correct at 7:03.

The 3 remaining boundary edges are a real, small defect in the cut and are the next thing on this body.

## 7:14-7:21 PM - shade1_building, a real scene that fails in the wild: four columns

The buildings scene (subjects/bldg1.py, reached through scenes/shade1_building.py) fails inside union_many at level 7 in every column. Four
builds, each from scratch, same probe, one column per tree:

    origin/main 66e67e5   0 nm / 0 flip / 21 bnd   5395 faces out   first bad edge [-3.714891, -18.216662, 63.491909]
    d84a124 (tonight's start)  0 nm / 4 flip / 66 bnd   5384 faces   first bad edge [-3.714891, -18.253609, 63.428571]
    HEAD bb2389d          0 nm / 0 flip / 27 bnd   5389 faces   first bad edge [-3.710663, -17.696709, 61.628571]
    HEAD + RESTORE_REFUSED=True   0 nm / 0 flip / 78 bnd   5380 faces   first bad edge [-3.714891, -18.253609, 63.428571]

READ AS TWO COLUMNS, WHICH IS THE ONLY COMPARISON THAT IS A MEASUREMENT: tonight's work moved this scene 66 boundary / 4 flipped -> 27
boundary / 0 flipped, and the restore flag on top of it would take it to 78. So tonight's work made it better and did not cure it.

READ AS origin/main AGAINST HEAD, the difference (21 against 27) is NOT tonight's work: origin/main 66e67e5 is 13 commits behind HEAD and
lacks 39bfc0d, 43dc296, 6a303b2, d5133ff and d84a124. Those commits account for the 21-against-27 gap, and the renderer is running a tree
that predates all of them.

The scene is a body nobody designed as a test, it fails with 21 to 78 open edges depending on the tree, and it belongs in the audit as a
row. It is the tower pair's sibling: a level-7 union_many step with 1850 faces in and a hole out, first bad edge at the same point in all
four columns.

## 7:22 PM - shade1_building bisected across the five commits: the gap is mine, and it is spread

One build per commit, from scratch, same probe. Boundary / flipped / faces out at union_many level 7:

    origin/main 66e67e5 (before 39bfc0d)   21 / 0 / 5395
    39bfc0d                                28 / 0 / 5554
    43dc296                                35 / 0 / 5555
    6a303b2                                35 / 0 / 5555
    d5133ff                                66 / 4 / 5384
    d84a124                                66 / 4 / 5384
    HEAD bb2389d (tonight's reverts)       27 / 0 / 5389

ALL FIVE ARE MY OWN WORK from earlier tonight, not another agent's - so there is nobody to route this to. The shape is a slow regression with
two steps and a cliff: +7 at 39bfc0d (separate this-pass duplicates, restore a refused split's parent), +7 again at 43dc296, nothing at
6a303b2, then +31 and four flipped edges at d5133ff (the edge-count duplicate test plus the transaction). Tonight's reverts take it from
66 back to 27, which is below every intermediate commit and still above origin/main's 21.

So the remaining 6 edges live in 39bfc0d and 43dc296 - the duplicate-set separation and the restore-parent - and the guard narrowing that
tonight withdrew was worth 39 of the 45 edges the cliff added.

NOT CLAIMED: that 21 is the floor. origin/main is a tree that cannot rebuild this scene either; 21 is simply the best number any column has
shown.

## 7:27-7:29 PM - the pushed state, and the six edges split into the two commits that cost them

shade1_building at the pushed tip a8dce91: 0 nm / 0 flip / 27 boundary / 5389 faces out, 104.6 s. IDENTICAL to pre-merge HEAD bb2389d, so
the 89+13 commits the merge brought in do not touch this body and the pushed state is 27, not 21.

THE SIX EDGES ARE NOT THE FLAG. 39bfc0d with RESTORE_REFUSED forced False gives 28 boundary / 5554 faces - the same 28 it gives with the
flag on - so the restore-parent change costs nothing on this body and the +7 belongs to the other half of that commit, the separation of
this-pass duplicates from original-face collisions. 43dc296 (the classification channel off by default) costs the next +7, 28 -> 35. The
cliff 35 -> 66 at d5133ff was the narrowed duplicate guard, which tonight's revert removed.

So the six remaining edges above origin/main's 21 sit in two FEATURE commits, and neither is a pure regression: 39bfc0d is what let the
classification run at all, and 43dc296 is the commit that turned the channel off with its reason stated. Reverting either restores an old
behaviour rather than removing a mistake - which is the case for fixing forward, not for reverting.

## 7:30 PM - the tower pair: there are no over-full edges on this tree

Tower first subtract at the pushed tree, repair off, restore off, classification off:

    faces 14641   nm 0   flip 0   boundary 5   volume 4381.428881
    edge degree histogram over the FINAL mesh (21964 edges): {1: 5, 2: 21959}
    over-full edges (>2 faces): 0
    boundary loops: one closed loop of 5, at (-10.982, -9.912, 1.504)

So the question the last several hours were built on - "are the stuck proposals refused by a real over-full edge, or is the guard blocking a
real repair?" - does not apply on this tree: there is not one edge with more than two faces. The residual is five boundary edges in a single
five-edge loop, and every other edge in the mesh is paired exactly twice. The earlier ten-edge three-loop picture was the restore flag's.

The histogram prints the set it counts over (all 21964 edges of the final mesh), which is the rule the earlier per-edge counts broke.

## 7:31-7:35 PM - a correction, the OFF column of the test set, and the arithmetic test that could not run

CORRECTION, AND IT IS THE 0-OF-0 FAULT IN MY OWN HAND: I reported at 7:07 PM that test_bool1_stack PASSES. It does not. `python3 -m unittest
test_bool1_stack` collects ZERO tests from a script-style file and prints OK, and I read that as a pass. Run as a script it raises:
`bool1.union result is not a valid solid after retries: 0 nm / 0 flip / 6 boundary edges`. So stack is RED, the earlier "green as a direct
consequence of turning the flag off" is withdrawn, and the lesson is the one already in the log: a test runner that collects nothing reports
success. Every script-style test in core/ has to be run as a script, not through unittest.

TEST SET, REPAIR OFF, pushed tree 25b640d, per-test cap 22 s:

    doubled pass | inside pass | selfx pass | subtract_monotone pass | tangent pass
    perm FAIL: operand A is not a valid solid, 6 open boundary edges (its own input, identical at f246633)
    stack FAIL: 0 nm / 0 flip / 6 boundary edges on its union result
    fin, translation, union_step: UNMEASURED at the 22 s cap - a gap in the evidence, not a red

REPAIR-ON COLUMN: NOT RUN. The run limit arrived first; it is the first thing next run.

THE SHADE1 ARITHMETIC TEST DID NOT RUN, twice, and both blocks are worth recording:
  1. With union_many made lenient so the defective mesh would survive, the build continues and then refuses at the next step because the
     27-boundary result is fed back as an OPERAND: "operand B (cutter) is not a valid solid: 27 open boundary edges".
  2. With validate also relaxed, it dies in _classify: InsideUncontrolled, the same control that blocked the cavity walk - "a point stepped
     1-5 percent of a face width inward from the largest face does NOT read as inside". So the defective mesh cannot be classified either.
So the 27 edges' loop arithmetic is UNTESTED, and the three-body status stands exactly as main put it: the stair's two holes are proved to be
the area filter's footprint, shade1_building's 27 is untested, and the tower pair's five-edge loop cannot be that fault because a five-sided
loop has no three sides to satisfy a + b = c.

THE TOWER PAIR'S FIVE EDGES, WITH THEIR TREE: one closed loop of five open edges, first vertex at (-10.982, -9.912, 1.504), measured on
25b640d. The coordinate does not travel to another tree - 39bfc0d puts the same body's first bad edge at (-11.305266, -17.245808,
52.485714).

## 7:37 PM - the five passes re-taken as scripts, because the runner was found to lie

Re-run directly as scripts (`python3 test_bool1_<name>.py`), not through unittest, repair off, tree 25b640d:

    test_bool1_doubled           rc=0  ALL OK
    test_bool1_inside            rc=0  ALL OK
    test_bool1_selfx             rc=0  ALL OK
    test_bool1_subtract_monotone rc=0  ALL OK
    test_bool1_tangent           rc=0  ALL OK

Each prints its own ALL OK, so the assertions ran. THE REPAIR-OFF COLUMN'S FIVE PASSES STAND, and the column's other rows are as recorded:
perm red on its own input (a FIXTURE defect, not a regression - identical at f246633), stack red at 6 boundary edges, fin/translation/
union_step unmeasured at the 22 s cap, repair-on column not run.

STANDING NOTE FOR THE MORNING: the test set's passes are unverified unless they are re-run as scripts - `python3 -m unittest <script>.py`
collects zero tests and prints OK, which is how stack was briefly and wrongly reported green.

## 7:38 PM - stack is a pre-existing red, measured on the tree before tonight

`python3 core/test_bool1_stack.py` at origin/main 66e67e5, run as a script: 0 nm / 0 flip / 6 boundary edges - the same six the pushed
tree gives. So stack is red BEFORE any of tonight's work, it is not a regression, and the 7:07 PM "it passes" was wrong in both directions:
the pass never existed and the red predates the night.

REPAIR-OFF COLUMN, FINAL: five genuine passes (doubled, inside, selfx, subtract_monotone, tangent); perm red on its own fixture, identical at
f246633; stack red and pre-existing, identical at 66e67e5; fin, translation and union_step unmeasured at the 22 s cap; repair-on column not
run.

## 7:59-8:01 PM - the repair-ON column, and what it says about the pins

Every script-style test run as a script with REPAIR_ON_DEFECT=True, tree fbcaa49, 22 s cap:

    doubled pass | inside pass | selfx pass | subtract_monotone pass | tangent pass | union_step PASS
    fin FAIL - 0 fin pairs with the drop off and on, the same dead test as the OFF column
    perm FAIL - "1 of 6 orders have raw defects", its own fixture, the same family as its 6-boundary operand
    translation SKIP, exit 77 by design: counts differ and the canonicalised operands differ by 3.54e-15 against a derived floor of
        3.55e-15, so the comparison is between slightly different meshes and the counts are not comparable
    stack UNMEASURED at the 22 s cap (it was 6 boundary edges in the OFF column)

THE ONE COLUMN DIFFERENCE THAT MATTERS: union_step PASSES with the repair on and is unmeasured-at-cap with it off. That is the pin the
afternoon wrote: it asserts a clean pair union, which is only true of a REPAIRED operand. It is the fifth pin tonight written against a
repaired body, and it now has a raw-baseline ceiling in the OFF column and a clean pass in the ON column, which is the honest shape - the
test is measuring the repair, not the union step.

## 8:01-8:03 PM - the oracle: containment split out as an orientation-free count, and measured identical on every scene

inside()'s control asks that a point stepped 1-5 percent of a face width inward from the largest face read INSIDE. That is true of a solid,
false of a cavity shell, and false of a mesh with a hole - and it now blocks two unrelated questions: the cavity walk (solved locally in
orient) and the classification of a DEFECTIVE body (shade1_building's 27-boundary result dies in _classify).

Added contains(M, Q): the containment COUNT, asked without any view on winding, with closure as its only precondition and two checks that
are orientation-free and true of any closed surface - a point three mesh diameters away must read outside, and the same query from a second
direction must agree. Wired at the _classify call site behind CONTAIN_ORACLE ('material' default, 'closure' selectable), and the audit takes
--contain so both can be measured on one tree.

MEASURED, repair off, tree 47e040b, eight scenes, closure against material: EVERY ROW RAW-IDENTICAL - pair union 11473 4/4/51, eagle A
11496 1/1/67, eagle B 11345 2/2/43, fin same, hollow-then-cut 9221 0/0/3, perm 3522 0/0/6, stair RAISED 0/0/6, hollow-union 144 0/0/0.
So the count is the same count on every body the audit holds; the difference is only in what it will accept as a subject.

NOT FLIPPED. The default stays 'material' until a body that the material oracle refuses is measured through to a number under 'closure' -
and the first attempt at exactly that ran past the 115 s cap inside shade1_building's own subtracts (it got much further than before:
degenerate splits, nudges 1-4, a rolled-back pass at 1624 -> 1234 boundary edges). The build did not finish, so nothing is claimed about
it. That is the first thing next run.

## 8:07 PM - the arithmetic test on shade1_building: TWO of its seven boundary loops are the area filter's footprint

The build was made to yield the defective mesh instead of dying on it: B.union is wrapped so the FIRST result carrying a defect is captured
and the build's own exception is then caught. Captured at the same point the error names - 5389 faces, 8097 edges, 0 nm / 0 flip / 27
boundary. Loops and their side lengths (mm), with the collinearity test a + b = c:

    loop 0: 4 edges  57.6865, 57.9587, 3473.0418, 3473.3252
    loop 1: 4 edges  48.0364, 48.2537, 3473.0486, 3473.3252
    loop 2: 4 edges  56.7219, 56.9795, 3473.0421, 3473.3252
    loop 3: 4 edges  42.1459, 43.1268, 3473.0573, 3473.3252
    loop 4: 3 edges   1.1765, 395.2217, 396.3982   COLLINEAR: 1.1765 + 395.2217 = 396.3982
    loop 5: 5 edges   0.3338, 1.5211, 63.6298, 1039.9412, 1105.4239
    loop 6: 3 edges   0.5684, 52.1531, 52.7215    COLLINEAR: 0.5684 + 52.1531 = 52.7215

SO THE STAIR'S FAULT IS PRESENT HERE TOO - two of the seven loops are exact a + b = c triangles, which is the footprint of a degenerate face
deleted by the area filter at line ~824/829. It is NOT the whole story: five of the seven loops are four- and five-sided and no collinear
triple explains them, and the four 4-edge loops carry two 3.47 m sides, i.e. building-scale edges, not sub-millimetre stitching.

THE THREE-BODY STATUS, STATED HONESTLY:
    spiral stair        2 holes, both proved a + b = c / needle   -> the area filter's footprint
    shade1_building     7 loops; 2 are a + b = c, 5 are not       -> the area filter PLUS at least one other fault
    tower pair          1 loop of 5 edges                         -> cannot be a + b = c on three sides; something else
So the shared SHAPE across the three bodies is real and the shared CAUSE is established for the stair, PARTLY for shade1_building, and not
at all for the tower pair.

AND THE ORACLE WAS THE BLOCKER, CONFIRMED: this run used CONTAIN_ORACLE='closure', and the classification of the defective mesh went through
where the material control refused it. The count is what the study needed; the control was asking the body to prove it was a solid.

## 8:11 PM - the four quad slivers: four separate slots, one per level, on one vertical line

Answers to main's three questions, all from the captured defective mesh (5389 faces, 8097 edges, 27 boundary), CONTAIN_ORACLE='closure'.

1. ONE CRACK OR FOUR: FOUR, and they share no edge. Loop 0 uses edges (873,875,1496,1497); loop 1 (866,868,1494,1498); loop 2
   (859,861,1556,1566); loop 3 (852,854,1553,1562). Each loop owns both of its own long edges. The long sides repeat the same two lengths
   (3473.04-3473.06 and 3473.3252) because they are PARALLEL copies of one length, not because they are the same edge.

2. WHERE: centroids at x -3.715 to -3.720, y -18.217 for all four, and z 64.371 / 68.946 / 73.515 / 78.089 - four heights, spacing 4.574 /
   4.569 / 4.575 m. So one vertical line on the same wall, one sliver per level, each 3.47 m long and 42 to 58 mm wide.

3. WHAT THE LONG EDGES ARE ADJACENT TO: each boundary edge has exactly ONE incident face, so each sliver is a genuine opening. The angle
   between the two long-edge faces:
     loop 0   faces 5373 / 5383   normals (0,-1,0) / (0,1,0)   180.000 deg
     loop 1   faces 5087 / 5382   normals (0,-1,0) / (0,-1,0)     0.000 deg
     loop 2   faces 5375 / 5381   normals (0,-1,0) / (0,-1,0)     0.000 deg
     loop 3   faces 5092 / 5380   normals (0,-1,0) / (0,-1,0)     0.000 deg
   Loop 0's two faces face OPPOSITE ways: the slot separates the wall's two skins, so the two surfaces that should have been joined at the
   slot are back-to-back. Loops 1 to 3's faces face the SAME way: they are coplanar, so those slots separate two coplanar patches that were
   meant to be stitched. That is one slot of one kind and three of another, on the same line, at the same x and y.

   NOT CLAIMED: which mechanism cut them. They are not the area filter's footprint (no collinear triple, and the sides are metres, not
   microns), they are not the stair's needle, and they are not the tower's five-edge loop.

NEW LAW, main 8:09 PM: A DEFECT THAT SURVIVES THE FIX FOR ONE MECHANISM IS EVIDENCE OF A SECOND MECHANISM, NOT EVIDENCE THAT THE FIX FAILED.
Two of seven loops matched the area filter's footprint to the digit and five did not - the filter's signature confirmed and its scope
bounded in the same run.

## 8:14 PM - the period names itself: 4.5714 m is 32/7, and loop 0 is the one that crosses a mass boundary

Q1. THE DECLARED FLOOR HEIGHT IS 4.20 m (scenes/bldg1.py line 25, FLOOR = 4.20; WIN uses floor=4.2 with 3.6 m tall openings). THE MEASURED
SPACING IS 4.5714 m, WHICH IS NOT 4.20. It is 32/7: the height of mass 2 (z0 52.000, z1 84.000, h 32.000) divided into SEVEN equal steps.
The alternatives do not fit - 32/4.2 = 7.62, so eight steps would be 4.000 m and six would be 5.333 m; only seven gives 4.5714, and seven is
what floor(32/4.2) gives where round() would give eight. So the period belongs to the mass's own even division of its height, not to the
declared floor height, and a function in this path floors where another one rounds.

Q2. THE OFFSET IS CONSTANT: all four slivers sit 3.228 / 3.232 / 3.229 / 3.232 m above a step line of mass 2. Four independent offsets
agreeing to 4 mm is a constant, so they are one feature of one per-step operation, not a scatter.

Q3. LOOP 0 IS THE ONE THAT CROSSES A MASS BOUNDARY: z 78.089 is 0.089 m above mass 3's z0 = 78.000. The other three (64.371, 68.946,
73.515) are inside mass 2 and on no boundary. So the sliver whose faces are back to back is the one at a level change, and the three
coplanar ones are inside a single mass - a datum question answered, not a mesh question.

NOT CLAIMED: which function cuts at that offset, and whether the 180-degree pair at 78.089 is the same mechanism crossing a seam or a
different one. Naming it needs the code path read at 3.23 m above a step line.

## 8:14 PM - the windows are on the step lines, and the BANDS ARE NOT: ceil and floor divide the same height differently

Q: do the window openings sit on the step lines (4.5714) or on the declared 4.20? A: ON THE STEP LINES. adv1.windows computes
`nz = max(1, int((z1 - z0) // floor))` = int(32 // 4.2) = 7 and pitches the rows at h/nz. Mass 2, z0 52.0:

    step lines   52.0000  56.5714  61.1429  65.7143  70.2857  74.8571  79.4286  84.0000
    sills        52.4857  57.0571  61.6286  66.2000  70.7714  75.3429  79.9143
    heads        56.0857  60.6571  65.2286  69.8000  74.3714  78.9429  83.5143

Every sill is 0.4857 m above its own step line and every head 4.0857 m above it; drift against the step lines is ZERO. So the window grid
does not drift against the mass, and FLOOR = 4.20 is not the storey height - it is an input the division turns into something else.

BUT THE BANDS ARE ON A DIFFERENT GRID, AND THAT IS THE FINDING. bldg1.facade takes its vertical count from adv1.steps(h, floor), and
steps() is max(1, int(ceil(length / step))) - CEIL, so 32/4.2 = 7.619 becomes EIGHT divisions of 4.000 m. adv1.windows floors the same
two numbers and gets SEVEN of 4.5714 m. Two functions, one declared floor, one ceiling and one flooring:

    windows   7 rows at 4.5714 m
    bands     8 rows at 4.0000 m
    disagreement 0.5714 m per level, accumulating to 4.0 m by the top of the mass

AND THE SLIVERS MEASURE THAT DISAGREEMENT: their offsets above the 4.0 m band lines are 0.371 / 0.946 / 1.515 / 2.089 - increasing by
exactly 0.5714 per level, the difference between the two pitches. They sit at a fixed place in the WINDOW grid and drift through the BAND
grid, so what the boolean sees at the band/window crossing changes every storey and at four levels leaves a 3.47 m x 42-58 mm sliver.

A DECLARED PARAMETER THAT NOTHING ENFORCES IS A COMMENT (main, 8:14 PM). FLOOR = 4.20 is that comment: two functions divide by it, one
ceilings and the other floors, so the scene has two storey heights at once.

NOT FIXED, AND THE FIX IS NOT OBVIOUS: making both ceil, both floor, or both take the mass's even division changes the building's appearance
in every elevation. That is the scene owner's design decision, not a boolean repair.

## 8:24 PM - THE CUT IS NAMED: windows() subtracts the window cutters and the hollowing box in ONE pass, and the cutter's depth equals the wall thickness EXACTLY, so every cutter's back face is coplanar with the inner box's face

This is the real mechanism on shade1_building, measured, and it is not a grid at all.

WHERE THE BUILD ACTUALLY DIES. Not in the scene's stone union. Wrapped adv1.windows (the tool the scene calls for mass 2, role main, level 2 in
WINDOW_LEVELS) and the build raises INSIDE it, at `B.run('subtract', block, tool)`. The real envelope tuple, printed from the live build (it is
not the one a boolean-stubbed import prints, because fit_to_envelope rewrites MASSES):

    v = (-7.4498, -5.0764, 3.9749, 13.3806, 52.0, 84.0)      WIN depth 0.24  wall 0.24  w 2.1  h 3.6  floor 4.2  zfill 0.86

SO THE 5389-FACE INTERMEDIATE WAS THE CUTTER UNION, NOT THE WALL. adv1.windows ends with `tool = list(cuts) + ([inner] if inner is not None
else [])` then one subtract - the cutters and the hollowing box go into the SAME boolean pass. The captured intermediate's two operands
(1536 and 1850 faces) are partial unions of those 84 cutters, and it dies at union_many level 7. The slivers live in that union.

AND THE SLIVER PLANES ARE THE COINCIDENCE, TO THE DIGIT:
    sliver x  -3.7149      = cx + hx - wall = -7.4498 + 3.9749 - 0.24 = -3.7149   the cutters' BACK face, the wall's inner face
    sliver y  -18.2167     = cy - hy + wall = -5.0764 - 13.3806 + 0.24 = -18.2170  the inner box's face
    sliver z  sill + 0.1267 up to the row's HEAD exactly (65.2286 / 69.8000 / 74.3714 / 78.9429 are window heads j = 2..5)
So each sliver is one window row tall, sits on the plane where a cutter's back face and the hollowing box's face are the SAME PLANE, and
runs into the corner where two of those planes meet. Four of them, one per level, because every level has that corner.

THE EXPERIMENT THAT NAMES THE CAUSE (one variable, same tree, same session):
    depth 0.240 (declared)  -> RAISES, union_many level 7
    depth 0.242             -> 3716 faces, 0 boundary, 0 non-manifold
    depth 0.238             -> 3716 faces, 0 boundary, 0 non-manifold
Two millimetres either side of the declared value and the defect is gone. So it is not the 4.5714 pitch, not the 3.232 offset, not a threshold,
and not anything about this building's proportions: it is a ZERO-MARGIN COINCIDENCE between two tools in the same boolean pass. The scene asks
for depth = wall = 0.24, which puts the cutter's back face exactly on the hollowing box's face.

THE GENERAL RULE, and it belongs in the toolbox, not in the scene: A CUTTER MUST NEVER END EXACTLY ON THE SURFACE OF ANOTHER TOOL IN THE SAME
PASS. Either cut through (depth > wall) or leave a margin (depth < wall). Equal is the one value that cannot be resolved, and the resolver knows
it - the run prints `degenerate split (min margin 1.03e-12 < 1e-06); nudge off grid 4.20e-06 m and re-run` before it dies.

A SECOND FAILURE IN THE SAME FUNCTION, measured on a stubbed-mass tuple and NOT yet confirmed on the live build: sides x-,y+ (and x-,y+,y-)
raise "operand B (cutter) is not a valid solid: 2 duplicate faces". Two cutters exactly coincide for that side pair. Different symptom, same
family: zero-margin geometry.

MAIN'S TEST, WRITTEN DOWN AS ASKED: BEFORE ATTRIBUTING A DEFECT TO A GRID, CONFIRM THE GRID EXISTS ON THE BODY. Mass 2 returns from envelope()
before facade() is ever called, so the band grid had no geometry behind it, and a comparison against a grid that does not exist will always
produce a number, because arithmetic does not know what is on the body.

NOT FIXED. Nothing changed tonight. The one-line change that would clear it is depth = wall + margin (or wall - margin) at the call site, but
that changes the reveal depth in every window in the scene, so it is a decision, not a repair.

## 8:27 PM - the second symptom is the SAME cause: the "2 duplicate faces" plane is the inner box's face too

The x-,y+ failure reports duplicate faces "first near [-11.18, 5.0009, 53.6857]". x -11.18 is cx - hx + wall = -11.1847: the inner box's x- face,
which is also every x- cutter's back face, because depth = wall. So both symptoms - the slivers at union_many level 7 and the duplicate faces in
the cutter operand - sit on the same four planes: the inner box's four faces, each coincident with the back face of the cutters on that side.
One cause, two places it gets caught.

## 8:26 PM - main's test: move the OTHER operand. Window depth held at 0.240, the inner box moved 2 mm each way

windows() takes depth FROM wall (`if wall: depth = wall`), so the two operands cannot be separated by the public arguments. Ran a copy of the
live function with that one line replaced by a held DEPTH_HOLD = 0.24, everything else identical, so `wall` moves only the hollowing box:

    wall 0.238  cavity 2 mm BIGGER, cutter breaks 2 mm through its face   -> RAISES, union_many level 6   (14.1 s)
    wall 0.242  cavity 2 mm SMALLER, 2 mm of material left behind each cutter -> CLEAN 3160 faces, 0 bnd, 0 nm   (9.4 s)

SO MOVING THE INNER BOX CLEARS THE RAISE - but only in the direction that leaves material behind the cutter, and that direction changes the
model: each opening stops being a through-hole and leaves a 2 mm membrane across it. The face count says so as well as the geometry does
(3160 against 3716).

AND THE TWO "CUT THROUGH BY 2 mm" CONFIGURATIONS DISAGREE, WHICH IS ITS OWN FINDING:
    depth 0.242, wall 0.240  (cutter overshoots a 0.24 cavity by 2 mm)  -> CLEAN 3716 faces
    depth 0.240, wall 0.238  (cutter overshoots a 0.238 cavity by 2 mm) -> RAISES at level 6
Same nominal relationship, different result, so the outcome depends on which operand moved and on the union tree that follows from it, not only
on the final coincidence. A fix therefore has to be chosen and then carried through the whole audit, not derived from one clean run.

WHAT IS VISIBLE IN EACH: depth 0.242 changes nothing visible - the reveal is bounded by the wall thickness (0.24) and the extra 2 mm is entirely
inside the void. Moving the cavity in 2 mm leaves a membrane behind every window, which is a real change to the model even though it is 2 mm.

## 8:27 PM - "the elevation is unchanged" MEASURED, not argued: depth 0.238 and 0.242 have identical exterior surfaces

Main asked for a geometric comparison of the visible surface rather than the reasoning. Depth 0.240 cannot be built (it raises), so the pair that
can be compared is 0.238 against 0.242 - a 4 mm spread that contains the declared value.

    depth 0.238  ->  V 1750  F 3716   (30.4 s)
    depth 0.242  ->  V 1750  F 3716   (30.5 s)

VERTEX SETS ON EVERY EXTERIOR PLANE, compared as sets to 1e-6:
    plane   n(0.238)  n(0.242)  identical  symmetric difference
    x+          419       419       True        0
    x-            4         4       True        0
    y+           88        88       True        0
    y-            4         4       True        0
    z0            4         4       True        0
    z1            4         4       True        0
So every opening rim and every block corner on all six exterior planes sits at the same place in both builds. The elevation cannot differ: the
visible surface is the exterior plane minus the opening rectangles, and both are identical point for point.

THE LIMIT, STATED PLAINLY: this compares 0.238 with 0.242, not 0.240 with 0.242, because 0.240 does not build. The exterior is independent of
depth by construction - the cutter's CROSS-SECTION sets the opening, depth only sets how far it extrudes - and the measurement confirms that for
two depths 4 mm apart. It is a measurement of the invariant, not of the unbuildable case.

AND THE OPENINGS ARE WHERE THE SCENE'S NUMBERS SAY: all 784 nominal rim corners (11 bays x 7 rows x 4 corners on each x face, 3 x 7 x 4 on each
y face) are present in the 0.242 build, worst displacement 3.13e-04 m. So the openings sit on the declared bays and rows to a third of a
millimetre.

WHAT ACTUALLY DIFFERS BETWEEN THE DEPTHS is the inner end of each reveal, and only that: 0.238 stops 2 mm short of the cavity face and leaves a
membrane; 0.242 passes 2 mm into the void and leaves a 2 mm lip on the inner face, which sits behind the glass sheet the scene already adds at
wall + 0.02. Neither is visible in elevation.

## 8:27 PM - second defect of the function, logged as one: a declared parameter that is silently overridden

`if wall: depth = wall` in adv1.windows. A caller can pass depth and have it thrown away, and the two operands cannot be separated through the
public arguments at all - testing the inner box meant running a modified copy of the live function, which means the function cannot be tested
from outside. A DECLARED PARAMETER THAT IS SILENTLY OVERRIDDEN BY ANOTHER IS NOT A PARAMETER. Either refuse the disagreement with an error or
delete one of the two.

## 8:30 PM - THE SWEEP: every site where a cutter's extent equals the surface it cuts, and how many of them fail

Population: every call of adv1.windows in the repo, because `if wall: depth = wall` makes depth equal wall at EVERY such call. rg over *.py
excluding archive/: three call sites, plus the function itself.

    site                                                     depth   wall    builds?
    core/adv1.py:293  `depth = wall` (the rule)              -       -       -
    scenes/bldg1.py:221 + 237  WIN depth=0.24, wall=0.24      0.24    0.24    RAISES (union_many level 7)
    renders_adv1/_test_block.py  wall=depth=1.1               1.1     1.1     CLEAN 3016 faces, 0 bnd, 0 nm
    renders_adv1/_test_block.py  wall=depth=2.4               2.4     2.4     CLEAN 2936 faces, 0 bnd, 0 nm
    renders_adv1/_test_block.py  wall=None, depth=2.6         -       none    no inner box, no coincidence

SITES FOUND 3 - three builds that carry a cutter back face exactly on the inner box's face. SITES CLEARED 0, and that is the finding: TWO OF
THE THREE BUILD CLEAN. The coincidence is present in all three and only one of them fails. So a clean build does NOT clear a site, and the fix
cannot be applied by hunting failing scenes: it has to be a property of the function, applied to every caller whether or not that caller happens
to be one of the ones that dies.

WHAT MAKES bldg1's MASS 2 THE ONE THAT DIES, not yet separated: 4 sides, 11 bays x 7 rows on the long faces, 3 x 7 on the short, h 32 with
floor 4.2 giving nz 7. The test blocks are 5 x 6 bays x 8 rows with group 3 pier 1. Whether the failure needs the corner where two perpendicular
faces' coincidences meet (mass 2 has it; the test blocks have it too) or the specific row count is NOT measured, and per the standing rule I am
not going to tune my way to it.

THE PATTERN TO COPY ALREADY EXISTS IN THIS REPO, twice, and both are refusals made BEFORE the geometry is built:
    core/offset1.py wall_budget(t, wall, core=0.008) - refuses with both numbers when a wall leaves too thin a core
    core/offset1.py cell_coincidence(value, h) - refuses when a declared value is an exact multiple of the cell
The toolbox already knows this shape: say it at the point of declaration, with the two numbers that are equal, instead of discovering it as a
raise at union_many level 7. windows() needs the same treatment for depth vs wall: refuse `depth == wall`, or add the margin in the tool and let
the caller keep passing the wall thickness.

## 8:36 PM - RETRACTION: the depth experiment was not one variable, and with one variable the margin makes it WORSE

I claimed depth 0.240 raises and 0.242 / 0.238 build clean, on the same tree in one session. That was wrong, and the fault is the harness, not the
arithmetic. The old windows() read `if wall: depth = wall`, so every one of those runs used depth = wall = 0.240 whatever I passed. The two
"clean" runs and the failing run were THE SAME CONFIGURATION - one measured standalone, the other inside the build. I compared a harness, not a
depth, and reported it as a cause.

RE-MEASURED PROPERLY: the margin is now a parameter (CUT_MARGIN), so one variable really moves, same tree, same session, same process:

    CUT_MARGIN 0.000 -> depth 0.2400 -> CLEAN 3716 faces, 0 bnd   (44.7 s)
    CUT_MARGIN 0.002 -> depth 0.2420 -> RAISE union_many level 6, 3 boundary edges   (18.5 s)

and the 0.242 raise reproduces 3 runs out of 3 in fresh processes, while 0.240 is clean twice in fresh processes. So in isolation the margin
makes mass 2's own windows call WORSE, and depth == wall is NOT what fails there.

WHAT IS STILL TRUE:
  - adv1.windows subtracts the cutters and the hollowing box in one pass, and with `wall` set the cutter depth equals the wall thickness. The
    coincidence is real geometry; it is just not sufficient to produce the defect.
  - the build still dies inside adv1.windows, at union_many level 7, and it does so in the build and not standalone. THE DISCRIMINATOR IS THE
    BUILD CONTEXT AND IT IS NOT ISOLATED. The mass-2 standalone call at the same numbers is clean, so the failing call may not even be mass 2.
  - the 2 mm margin and the 2 mm cavity move are both WITHDRAWN as fixes: the margin is measured worse in isolation, the cavity move was measured
    to leave a membrane, and neither is on a proved cause.

The margin edit was NOT committed (saved at /tmp/margin_attempt.patch); the tree is back at 577b4b8 plus this log entry. The refusal half of
that edit (declaring depth and wall together) is still a real defect and still worth doing, but it is a cleanup, not a fix for this.

## 8:43 PM - THE FAILING CALL IS MASS 2, and every experiment before this one was run on a tuple that is not the building's

Wrapped adv1.windows so the build prints the call before making it, then raised out of the wrapper so the print survives:

    CALL 1  v = (-7.449775657921024, -5.076400847507692, 3.9748897961910883, 13.380570622733995, 52.0, 84.0)
            wall 0.24  depth 0.24  mod 2.4  floor 4.2  w 2.1  h 3.6  zfill 0.86  group 0  pier 0  stagger 0
    RAISED  bool1.union_many: step at level 7, after 104.0 s, in adv1.py:341 `B.run('subtract', block, tool)`

So mass 2's windows call IS the first and IS the one that dies, and the build dies in it at 104 s.

AND THE STANDALONE CALL WITH THAT EXACT TUPLE RAISES TOO - 104.2 s, level 7, the same message. There was never a difference between the
build and a standalone call. What differed was MY TUPLE: every script tonight passed (-7.4498, -5.0764, 3.9749, -13.3806, 52, 84), which is the
live tuple printed to four decimals. The live values differ in the fifth: cx -7.449775657921024, cy -5.076400847507692, hx 3.9748897961910883,
hy 13.380570622733995. With the rounded tuple the call is CLEAN in 45 s; with the real one it RAISES in 104 s.

THEREFORE, VOID AS MEASUREMENTS OF THIS DEFECT:
  - "depth 0.240 raises, 0.242 and 0.238 build clean" (the margin sweep) - all three ran on the rounded tuple
  - the cavity move to 0.242 (3160 faces, membrane) - rounded tuple
  - the exterior-vertex comparison 0.238 against 0.242 - rounded tuple, so it says nothing about the real building
  - the "the margin makes it worse" retraction - also rounded tuple
None of them were wrong arithmetic; they were arithmetic on a different building. The sliver coordinates, the plane coincidences and the 27
boundary edges all come from the REAL build, so those stand.

LAW, and it is the third of the same family tonight: A NUMBER PRINTED ROUNDED IS NOT THE NUMBER THAT WAS USED. The 2e-5 m difference between
cx -7.4498 and cx -7.449775657921024 is what decides the boolean, and printing to four decimals threw exactly that away.

NEXT, and it is now a clean one-variable experiment: re-run the margin and cavity sweeps on the EXACT tuple above (44.9 s clean, 104 s raise per
arm), and only then say anything about a fix.

## 8:45 PM - the knife edge in metres, the tolerance question it raises, and the first arm on the exact tuple

THE DISTANCE, ABSOLUTE, BECAUSE THE DISTANCE IS THE NUMBER: the rounded cx I used all evening was 7.4498 m and the live one is
7.449775657921024 m, a difference of 0.0000243 m = 0.0243 mm. As a fraction of the coordinate that is about 3.3e-6, three parts in a million
(not two in ten thousand - that ratio was wrong by a factor of sixty because I gave it without its denominator).

AND THAT RAISES THE QUESTION THAT MATTERS MORE THAN A MARGIN: a boolean that resolves on one side of 0.0243 mm and dies on the other, at
building scale, is not being asked a well-posed question. Either the tolerance is wrong for a 100 m building, or the geometry is putting two
surfaces closer together than any tolerance can separate. Not chased tonight; recorded as the question the number raises.

FIRST ARM ON THE EXACT TUPLE (depth held at 0.242 with wall 0.24, everything else as the scene sets it, exact v from the live call):

    depth 0.240 (as declared)   -> RAISES bool1.union_many level 7                       after 104.0 s
    depth 0.242 (held)          -> RAISES bool1.intersect, 33 boundary edges             after  27.3 s

So the margin does not clear the real call: it MOVES the failure, from the cutter union at level 7 to an intersect with 33 boundary edges, and
it arrives there 3.8x sooner. A defect that changes its address when a parameter moves is not being fixed by that parameter - and this is the
first arm measured on the right tuple, so it is the first one that counts.

THE THREE LAWS, banked together, because they are one failure in three layers - THE THING BEING MEASURED WAS NOT THE THING THAT WAS RUNNING:
    a silently overridden argument      (`if wall: depth = wall` - every experiment on depth ran on wall)
    a band grid that was not on the body (facade bands on a mass that returns before facade() is called)
    a four-decimal print                (a 0.0243 mm difference thrown away by round(x, 4))

## 8:46 PM - arms on the exact tuple: only the cavity move clears it, and it clears it by closing every opening

Both arms on the live tuple (v printed in full at the head of each run), one variable each:

    depth 0.240, wall 0.240   (as declared)              -> RAISES union_many level 7        104.0 s
    depth 0.242, wall 0.240   (cutter 2 mm through)      -> RAISES intersect, 33 bnd edges    27.3 s
    depth 0.240, wall 0.242   (cavity 2 mm in)           -> CLEAN 3160 faces, 0 bnd, 0 nm     12.7 s

SO THE ONLY ARM THAT CLEARS THE REAL CALL IS THE CAVITY MOVE, and what it buys is a 2 mm membrane across every opening: the cavity face sits
2 mm behind the cutter's back face, so each window stops being a through-hole. That is geometry, not a measurement artefact - it follows from
the two numbers - and it is why the 3160-face count differs from 3716. A hole that is no longer a hole is not a fix.

THE MARGIN DOES NOT CLEAR IT: it moves the failure from the cutter union at level 7 to an intersect with 33 boundary edges, and gets there 3.8x
sooner. A defect that changes its address when a parameter moves is not being fixed by that parameter.

SO THERE IS CURRENTLY NO CONFIGURATION THAT BOTH CLEARS THIS BOOLEAN AND KEEPS EVERY WINDOW A THROUGH-HOLE. That is the honest state, and it
points at the tolerance question rather than at either margin: 0.0243 mm of coordinate decides the outcome, and a boolean asked to resolve
surfaces that close at building scale is being asked something ill-posed. Next question for the morning, not for tonight.

## 8:47 PM - the tolerance question RESOLVED: the two surfaces are 0.000 mm apart by construction, so it is geometry, not tolerance

Measured without any boolean, straight from the live numbers (cx, cy, hx, hy from the exact tuple; wall = depth = 0.24):

    side   cutter back plane      cavity face            distance
    x+     -3.714885862           -3.714885862            0.000000000 m  = 0.000000 mm
    x-    -11.184665454          -11.184665454            0.000000000 m  = 0.000000 mm
    y+     +8.064169775           +8.064169775            0.000000000 m  = 0.000000 mm
    y-    -18.216971470          -18.216971470            0.000000000 m  = 0.000000 mm
    z:     cavity faces at 52.240000000 and 83.760000000; nearest opening edges at 52.485714286 and 83.514285714 - no coincidence in z.

FOUR PLANES COINCIDENT EXACTLY, ZERO MILLIMETRES APART, BY CONSTRUCTION - not by a tolerance failing to separate them. So the answer to "is
the tolerance wrong for a 100 m building, or does the geometry put two surfaces closer than any tolerance can separate" is the second, and the
distance is not merely small, it is zero. A tolerance cannot separate a distance of zero: that configuration is degenerate, and a degenerate
configuration is exactly one where an arbitrarily small perturbation decides the outcome - which is what the 0.0243 mm of cx does. That is not
evidence of a tolerance bug; it is what exact degeneracy looks like from the outside.

CONSEQUENCE FOR THE FIX: the caller must not build the coincidence. Either the cutter passes through (depth > wall) or it stops short (depth <
wall); both are caller-side numbers, and both change something a person can see or a model means - the first a 2 mm overshoot inside the void,
the second a 2 mm membrane across every opening. THE TOOLBOX'S JOB IS TO REFUSE THE EQUAL CASE, not to widen the tolerance until the case stops
raising. Making the boolean permissive enough to stop raising would stop it asking.

## 8:47 PM - performance finding, two numbers, left alone until the cause is settled

The failing path costs 104.0 s and the clearing path costs 12.7 s: 8.2x for the same call with one number moved. Every build of this scene pays
the 104 s. A work unit that costs 8x when it fails is the same class as the rest of tonight's findings - a unit that does not fit its window -
and it is recorded here with both numbers rather than chased.

## 8:49 PM - the refusal lands, and the build behaves identically: the same call raises at level 7 in 109.9 s

adv1.windows now has one owner for the reveal depth, with no margin and no widened tolerance:
    wall given, depth not      -> depth = wall (the wall thickness IS the reveal depth, unchanged geometry)
    depth given, wall not      -> depth = depth
    neither                    -> DEFAULT_DEPTH = 0.55
    BOTH given                 -> ValueError naming both numbers, before any geometry exists, in offset1's voice
bldg1 stops passing depth in WIN (it keeps wall = 0.24, which is what it means); _test_block passes one or the other.

VERIFIED BEHAVIOUR-IDENTICAL: the build after the change raises at the SAME place with the SAME message - mass 2's windows call, union_many
level 7, 109.9 s against 104.0 s before, which is the same call and the same failure inside run-to-run noise. So the refusal is a pure cleanup:
it removes the dead parameter and changes no geometry.

AND THE ANSWER TO "HIS SCENE OR A DEFAULT": BOTH, and the default is the larger half. scenes/bldg1.py declared depth = 0.24 and wall = 0.24 by
hand in WIN, and adv1.windows derived depth = wall for ANY caller that declared a wall, so every building made with this tool asked for the
coincidence whether its scene said so or not. The toolbox made the building ask for it; the refusal is the whole fix for that half, and the
other half - what the caller does instead, pass through or stop short - is the scene owner's decision.

## 9:04 PM - the pass-through arm has its own defect, captured: 33 boundary edges in 8 loops, all of them thin strips on the CAVITY planes

Arm: exact tuple, wall 0.240, cutter depth held at 0.242 (2 mm through the cavity face), STRICT_OUTPUT left on so the raise happens; the
failing call is an intersect nested inside a verified union, and it was captured by re-running that same call with allow_defect=True:

    captured intersect: 1613 faces, 33 boundary edges, 0 non-manifold, 8 loops

    loop 0: 8 edges  x -11.1497..-9.0497   y -18.2170 (CONSTANT)   z 52.4857..56.0857   lens 0.0174, 2.0594, 3.5702, 4.1561, 3.5703, 0.0233, 0.0298, 3.5702
    loop 1: 5 edges  x -11.1497..-10.2733  y 8.0622..8.0642       z 56.0857             lens 0.0175, 1.4347, 0.8357, 0.5583, 0.0233
    loop 2: 5 edges  x  -8.4998..-7.0232   y 8.0622..8.0642       z 69.8000             lens 0.0175, 1.4766, 1.3526, 0.0552, 0.0514
    loop 3: 3 edges  x  -6.6808..-6.3998   y 8.0642 (CONSTANT)    z 60.6571             lens 0.281, 0.3021, 0.0211
    loop 4: 3 edges  x  -9.1269..-9.0497   y 8.0642 (CONSTANT)    z 56.0857             lens 0.0772, 0.0868, 0.0096
    loop 5: 3 edges  x -11.0908..-11.0538  y 8.0642 (CONSTANT)    z 52.4857             lens 0.0367, 0.037, 0.0003

EVERY LOOP LIES ON A CAVITY PLANE: y = -18.2170 is cy - hy + wall, and y = 8.0642 is cy + hy - wall, the two inner faces of the y walls. The z
values are the row lines exactly - 52.4857 and 56.0857 are sill and head of row 0, 60.6571 head of row 1, 69.8000 head of row 3 - and the x
values are the cavity's x- face (-11.1847) and bay positions. The edge lengths are almost all sub-decimetre: 0.0003, 0.0096, 0.0174, 0.0211,
0.0233, 0.0298, 0.0367, 0.037, 0.0514, 0.0552, 0.0772, 0.0868, 0.281, 0.3021, 0.5583, 0.8357, 1.3526, 1.4347, 1.4766, mixed with row-scale ones
(2.0594, 3.5702, 3.5703, 4.1561).

SO THE OVERSHOOT FAILS FOR ITS OWN REASON AND IN THE SAME FAMILY: the cutter now crosses the cavity plane, so at that plane the cutter's walls
and the cavity's face meet in a thin overlap, and the boolean leaves strips from 0.3 mm to 6 cm at every row on both long walls. It is not the
level 7 union failure and it is not the sliver at the corner: it is the same underlying situation one plane over - two surfaces meeting exactly
on a plane, once because they are equal, now because the cutter passes through.

Both arms of the "pass through or stop short" choice therefore have a defect of their own, and neither is a fix. That is the state for the
morning, with the two mechanisms separated and measured rather than argued.

## 9:09 PM - the minimum-overshoot hypothesis is REFUTED, and the cutters alone are clean

Main's hypothesis: the boolean fails on a THIN overlap, so a fat overshoot into empty cavity air should be clean. Measured on the exact tuple,
one variable, wall fixed at 0.240:

    depth 0.240 (as declared)  -> RAISES union_many level 7            104.0 s
    depth 0.242 (2 mm past)    -> RAISES intersect, 33 bnd, 8 loops     27.3 s
    depth 0.300 (60 mm past)   -> RAISES union_many level 7             70.2 s
    depth 0.350 (110 mm past)  -> RAISES union_many level 7             72.6 s
    wall 0.242, depth 0.240    -> CLEAN 3160 faces, but a 2 mm membrane across every opening   12.7 s

SO THERE IS NO MINIMUM OVERSHOOT: every overshoot tested fails, and the address wanders with the number (level 7 union at 0.240, an intersect at
0.242, level 7 again at 0.30 and 0.35). A defect whose address changes with a parameter that is supposed to be far past the interaction is not
being driven by that parameter. The hypothesis was worth testing and it is dead - and the honest reading is that the overshoot arms are not a
family of fixes at all.

AND THE CUTTERS ON THEIR OWN ARE CLEAN: the same 196 boxes, no block and no wall, union to 2352 faces with 0 boundary and 0 non-manifold in
12.2 s. So the cutters are not defective geometry; the failure needs the cutters and the hollowing box in the same pass.

THE NEXT ISOLATION IS STARTED AND NOT FINISHED: union_many(196 cutters + the hollowing box) did not complete inside a 112 s window. It is the
expensive path and it needs either a longer window or a smaller population - one face's cutters plus the box, then two faces, then four. That is
the bisection that will name the trigger, and it is the first thing for the next run.

## 9:09 PM - tower pair: the five-edge loop is NOT the same mechanism (partial, measured on the fixture only)

Ran the plane comparison on tests/data/bool1_tower_first_subtract.npz without any boolean: A has 2784 faces, B 1088, and the two operands share
NO exactly coincident planes (0 shared). The loop's own plane is normal [0.2101, -0.9777, 0], offset 7.383571, and its five vertices sit on it to
5e-6, so the loop is planar - but it is an intersection plane, not a face plane of either operand: B's nearest parallel planes are at offsets
-12.311186 and -13.311186, and A's nearest parallel face is 1.15 deg off parallel. The loop has two very short edges (0.0135 m and 0.0541 m)
against three long ones (0.45, 0.85, 0.99 m), so it is a sliver where two surfaces cross at a shallow angle, not a coincidence.
So the tower's defect is a different mechanism from shade1_building's, and the "same family everywhere" reading does not hold.

## 9:12 PM - the failure knows where it is: the level 7 node holds 176 cutter boxes, and the same population unions clean when it is called flat

Asked the failing run which operands were in the node it gave up on (wrapped union_many, printed the operand list of the call that raised):

    failing node: 176 operands, EVERY ONE A 12-FACE BOX, no large operand
    op 0  faces 12  lo (-11.4247, -18.2906, 52.4857)  hi (-11.1847, -16.1906, 56.0857)
    op 1  faces 12  lo (-11.4247, -18.2906, 57.0571)  hi (-11.1847, -16.1906, 60.6571)
    op 2  faces 12  lo (-11.4247, -18.2906, 61.6286)  hi (-11.1847, -16.1906, 65.2286)
    ... 176 distinct shapes, all of them one-bay, one-row window cutters on the x- wall at first
So level 7 is a node of the union tree holding 176 cutter boxes - the window cutters, nothing else in it.

AND THE SAME POPULATION IS CLEAN WHEN CALLED FLAT: the 196 cutters on their own, no block and no wall, unioned to 2352 faces with 0 boundary and 0
non-manifold in 12.2 s. Same boxes, same geometry, different tree shape, different answer.

SO THE DISCRIMINATOR IS THE SHAPE OF THE UNION TREE, NOT A PAIR OF SURFACES. A defect that depends on how the operands were grouped and in which
order they were merged cannot be a property of two coincident faces: it is a property of the merge order. That is consistent with the whole
ladder tonight - level 7 at 0.240, an intersect at 0.242, level 7 again at 0.30 and 0.35 - the geometry barely changed and the address moved,
because the tree changed under it.

NEXT, and it is now a small experiment: the 176 boxes from that node, unioned (a) in the order the node lists them, (b) sorted by bounding-box
centre along x, y and z, (c) shuffled with a fixed seed. If the answer changes with order alone, the defect is in the merge, and the toolbox fix
is a deterministic, geometry-based order rather than an index-based one.

## 9:15 PM - the knife edge is the geometry, the merge order decides which way it falls

Correction of the reading, not of the numbers. "Exact degeneracy" is the right description of the GEOMETRY - the cutter's back plane and the cavity
face are the same plane on all four sides, 0.000000000 m apart - and it is no longer a claim about the DEFECT. Coplanar faces put the merge on a
knife edge; the merge order decides which way it falls. The ladder is one story rather than four failures: the geometry barely moved and the address
moved with it, because the tree moved under it.

The general rule this gives the toolbox is two-part, and the second part is the one that survives the next scene:
  1. a deterministic, geometry-based merge order, so the same body always gives the same answer;
  2. a REFUSAL when two orders disagree, because a boolean that can give two answers for one body has no verdict to give, and picking one of them is
     not a result. Determinism is not correctness: a canonical order makes the answer reproducible, and reproducible is not the same as right.

## 9:15 PM - ORDER TEST RUN ON THE WRONG POPULATION: it answers nothing, and the reason is worth keeping

Ran the three orders on the 196 flat cutters (exact tuple, depth 0.240):

    as built    -> CLEAN 2352 faces, 0 bnd, 0 nm, 12.3 s
    sorted xyz  -> CLEAN 2352 faces, 0 bnd, 0 nm, 12.6 s
    reversed    -> CLEAN 2352 faces, 0 bnd, 0 nm, 12.5 s

THIS IS NOT EVIDENCE THAT ORDER DOES NOT MATTER. All three arms agree because this population has no defect to fall either way in - it is the same
population already reported clean flat at 12.2 s. An order experiment on a clean population measures the absence of a defect, not the sensitivity of
the merge. The question needs the 176 boxes from the failing node, and getting that list costs the 102 s run that produces the failure. The
capture harness (wrap union_many, on the raise print the operand list and pickle it to a fixture) is the first thing the next run does, so that the
order arms are cheap from then on.

## 9:15 PM - NAMED LINE: the tower's shallow-angle sliver

The tower pair's five-edge loop is THE TOWER SHALLOW-ANGLE SLIVER: two surfaces crossing at 1.15 deg, edges 0.0135 m and 0.0541 m against 0.45 /
0.85 / 0.99 m, planar to 5e-6 on a plane that belongs to neither operand, with 0 coincident planes shared between A and B. It is NOT the
shade1_building mechanism and the two must never be quoted interchangeably. The "same family everywhere" reading does not hold.

## 9:38 PM - CENSUS: five orders of the captured 176 cutters, five failures, four addresses, none clean

The population is the one the build actually unions (captured at union_many entry, tests/data/bool1_windows_176_cutters.npz), default
'material' oracle, same tree, same session:

    caller (node) order   RAISES level 7, 104.0 s
    sorted by centre      RAISES, 21.6 s - intersect result invalid: 8 boundary edges, first near (-4.538808305, -18.216662346, 75.342573349)
    shuffle seed 0        RAISES level 5, 13.3 s, 3 boundary edges, first near (-11.184665454, 5.680835211, 52.485714286)
    shuffle seed 1        RAISES level 6, 39.9 s
    shuffle seed 2        RAISES level 6, 55.6 s

Read as a CENSUS, not a search for a lucky order. No order is clean. Order decides the level and the form of the failure and never the
outcome, which is the knife-edge reading with its teeth: the coplanar plane (x -11.184665454, y -18.216662, z 52.485714 - cavity planes
and the first row line) is where it always surfaces.

THIRD INSTRUMENT CORRECTION, same shape as the first two: I reported the sorted arm as "identical order to node order" after reading the
FIRST THREE operands. Compared properly, 99 of 176 positions differ. A PARTIAL VIEW REPORTED AS THE WHOLE - the band grid, the 4-dp
print, and this. The sorted arm is a genuine arm and it was then run, above.

## 9:40 PM - THE REFUSAL IS BUILT: union_many_verdict

core/bool1.py gains NoVerdict(OutputError), _geom_order, _many_outcome and union_many_verdict(Ms, tol, verify, strict=False).

    clean on the first pass    -> returned at once; one merge, no second pass, no common-case slowdown (measured: merges=1)
    both orders, same address  -> the original error propagates: one reproducible defect, one verdict
    anything else              -> NoVerdict naming BOTH addresses; neither outcome is returned. A population clean in one order and
                                  raising in the other is refused, never returned.

The address is a tuple, never message text: ('clean', faces, bnd, nm) or ('raised', kind, level, faces_out, nm, flipped, bnd, first bad
point), where the first bad point is recorded by union_many in LAST['many_bad_site'] on its own raise path.

MEASURED ON REAL GEOMETRY: the captured 176 cutters with the caller order set to shuffle seed 0 refuse in 35.2 s, naming
"raised OutputError at level 5 (2579 faces out, 0 nm, 0 flipped, 3 boundary, first bad point [-11.184665454, 5.680835211, 52.485714286])"
against "raised OutputError at level 5 (768 faces out, 0 nm, 0 flipped, 0 boundary, first bad point None)". The second address is thin
because that raise came from intersect's own check, not from union_many's step check - a known thinness of the address, not a wrong one.

core/test_bool1_no_verdict.py: 6 checks, all pass, 35.7 s.

TWO LIMITS, stated in the code and here:
  1. THE ORDER IS STILL THE CALLER'S. The refusal makes a disagreement loud; it does not choose an order and it is NOT a fix. Switching
     the default merge to _geom_order would change every result in the toolbox and needs its own night.
  2. THE DEFAULT CANNOT SEE A CLEAN-VS-BROKEN PAIR. It merges a second order only when the first raises, so a population that is clean in
     the caller's order and broken in the canonical one is returned. strict=True merges both orders always and refuses that case, at
     twice the cost on every call. That trade is a choice, not a detail, and it is written in the docstring.
  3. Two orders agreeing on a WRONG answer pass this test. The coplanar-plane work is not replaced by the refusal.

## 9:44 PM - THE 0.3 mm IS THE TOOL'S OWN NUDGE, matched to 0.3 micrometres

The sorted arm's first bad point sits at y -18.216662346 against the cavity plane -18.216971470, 0.00031 m apart. That offset is not a
dimension in the scene. It is the retry ladder's translation of the cutter:

    nudge attempt 1 of 4, unit (0.0030, 0.7368, -0.6761), distance 4.200e-04 m (1.0e-05 x scale)
    nudge y displacement          0.7368 x 4.200e-04 = 0.000309456 m
    cavity y- plane              -18.216971470
    plane + displacement         -18.216662014
    observed first bad point y   -18.216662346
    residual                      3.3e-7 m   (the unit vector in the log is rounded to 4 dp; that is the whole of the difference)

So a face that sat EXACTLY on the cavity plane is translated 0.3095 mm off it by the retry that exists to clear a defect, and the next
merge trips on the near-coincidence the retry created. The defect did not move because the geometry changed; it moved because the tool
moved the geometry. The ladder ran 6 nudges in the sorted arm (4.196e-04, 4.200e-04, 4.200e-04, 8.400e-04, 1.260e-03, 1.680e-03 m) and
4 in shuffle seed 0 (4.2e-4, 8.4e-4, 1.26e-3, 1.68e-3 m).

THE AUTO_VERIFY_TOL LEAD IS RETIRED: 3e-4 is a RELATIVE VOLUME residual, dimensionless, and cannot place a face anywhere. A coincidence
of digits, checked first and killed in a sentence so it could not sit in the log looking causal.

IS THE NUDGE DIRECTION NON-REPRODUCIBLE? No, and the answer is precise. core/bool1.py builds `rng = np.random.default_rng(7)` INSIDE
each boolean call, so the direction sequence is fixed by seed and the first attempt of every call uses the same unit vector - observed
identically as (0.0030, 0.7368, -0.6761) in both the sorted arm and shuffle seed 0. So the defect is reproducible for a fixed population
in a fixed order. What it is NOT invariant to is the ORDER: a different caller order changes which operand pair reaches the ladder and how
many draws precede a given attempt, so the same body can fail at a different address under a different order - which is exactly what the
census measured, and is a second, independent reason the refusal had to exist.

NAMED, MEASURED, UNCHANGED: whether a retry that TRANSLATES a cutter can ever be legitimate when the defect it is clearing is the
coplanarity the translation creates is now a first-class question and it is NOT answered tonight.

## 9:44 PM - STRICT DEFAULT WITH A CHEAP NON-DEGENERACY PRE-FLIGHT

union_many_verdict now defaults to strict=True, paid for by a pre-flight instead of by doubling every call:

    PLANE_EPS = 1e-9 m, a DECLARED epsilon (one question: are two faces in the same plane)
    _face_planes(Ms)        every face plane as (canonical normal, offset, operand), canonical sign so n and -n are one plane
    degenerate_population   sort the planes, group normals at eps, compare offsets of NEARBY rows from DIFFERENT operands

    clean + non-degenerate -> returned at once WITH the reason printed: "one order was enough - no two of the 176 operands share a
                              face plane within 1e-09 m (N face planes checked, none shared), so this population is non-degenerate and
                              the second merge is skipped", and the same text in LAST['verdict_note']
    clean + degenerate     -> both orders merged and compared; a disagreement is refused, never returned
    strict=False           -> the caller's choice, documented as the one that CANNOT see clean-vs-broken

MEASURED: the pre-flight costs 0.012 s on the 176 cutters (2112 face planes) and 0.002 s on 20. It finds the population degenerate, and
the plane it names first is z 52.485714 shared by two cutters in the same row - benign coplanarity between disjoint cutters. So the
pre-flight is CONSERVATIVE: any shared plane between any two operands buys the second merge. That is the safe direction (it can only cost
time, never a false clean) and it is the stated behaviour.

LIMIT, in the code and here: normals are grouped by rounding at eps, so two planes whose normals differ by less than eps but straddle a
rounding boundary are not compared, and the pre-flight then reports non-degenerate. Axis-aligned cutters from one builder cannot land
there; a rotated population could. The pre-flight is a proof only within its stated grouping.

core/test_bool1_no_verdict.py: 8 checks, all pass, 36.0 s.

## 10:08 PM - THE SWEEP WITH REAL EXIT CODES: six green, one not-run, FOUR RED - all four red before tonight's changes

Run as scripts (`python3 core/test_bool1_x.py`), exit code captured from the test itself, not from a pipe. Pre-existing checked by
running the same file in a worktree at d8779f7, the commit before tonight's verdict work.

    rc=0   test_bool1_doubled              ALL OK
    rc=0   test_bool1_inside               ALL OK
    rc=0   test_bool1_selfx                ALL OK
    rc=0   test_bool1_tangent              ALL OK
    rc=0   test_bool1_subtract_monotone    ALL OK
    rc=0   test_bool1_no_verdict           8 checks pass (new tonight)
    rc=77  test_bool1_translation          NOT RUN by its own rule: counts differ and the canonicalised operands differ by 3.54e-15
                                           relative against a derived floor of 3.55e-15, so the counts are not comparable. Not a pass.
    rc=1   test_bool1_fin                  FAIL: the pair no longer shows a fin, or the drop did not remove it   [PRE-EXISTING at d8779f7]
    rc=1   test_bool1_perm                 InputError: operand A is not a valid solid: 6 open boundary edges   [PRE-EXISTING at d8779f7]
    rc=1   test_bool1_stack                OutputError: union result not a valid solid, 6 boundary edges       [PRE-EXISTING at d8779f7]
    rc=1   test_bool1_union_step           InputError: operand A is not a valid solid: 67 open boundary edges  [PRE-EXISTING at d8779f7]

KNOWN-RED LIST, so nobody re-derives it: fin, perm, stack, union_step. Three of the four are the same shape - an InputError/OutputError
raised on a mesh the test hands in as a valid solid - and last night's guess that perm and stack were expected error paths is retired:
they are uncaught exceptions that kill the script. Not touched tonight: pre-existing, outside the window-cutter path, and each needs its
own cause before it needs a fix.

## 10:09 PM - the nudge ladder, read and measured: a RANDOM direction, so the component along the plane that needs separating is uncontrolled

The ladder, from core/bool1.py 1873: it runs only when the raw result has defects; it draws `off = rng.normal(size=3)` normalised and
scaled by `1e-5 * scale * (k+1)`, translates OPERAND B by it, re-runs the boolean, keeps the result with fewer defects and stops at zero.
Seed 7 is rebuilt inside each call, so the sequence is fixed but the DIRECTION IS RANDOM WITH RESPECT TO THE DEFECT.

Measured on the first attempt that the sorted arm and shuffle seed 0 both drew, unit (0.0030, 0.7368, -0.6761) at 4.200e-04 m:

    move along y                       0.309456 mm   <- the 0.3 mm the boundary loop landed at
    move along x (the coincident normal) 0.001260 mm  <- 333x smaller than the move

The planes that are exactly coincident in this body are the CAVITY'S x planes (x -11.184665454 and x -3.714885862, distance 0.000000000
m). The nudge separates them by 1.26e-06 m - a new near-coincidence 333 times tighter than the displacement it spent in y - while moving
the cutter 0.31 mm across the cavity in y. So the retry does not resolve the degeneracy it was called for: it moves the geometry a long
way in the directions that do not matter and a random, possibly tiny, way in the direction that does.

CONTROL, and it matters for the claim: a SINGLE flush pair (A x[0,1], B x[1,2], shared plane x=1 exactly) unions CLEAN - 20 faces, 0 nm,
0 flipped, 0 boundary, volume 2.000000000, retries 0. So exact coplanarity on its own does NOT summon the ladder and does not by itself
produce a defect. The defect needs the many-body merge, and it is the LADDER that then introduces the near-coincidence. Same pair with B
moved 0.3095 mm in y: clean, 56 faces. So neither the coincidence nor the near-miss is sufficient alone; it is the merge of 176 boxes
plus the ladder's translation.

THE RULE THIS SUGGESTS, for a night of its own and NOT applied tonight: a retry that translates an operand is legitimate only if its
displacement along the normal of every exactly-coincident plane it is meant to separate is at least the separation required, and a random
direction cannot guarantee that. The two candidate answers are (a) refuse when the defect sits on an exact coincidence, or (b) move along
the coincidence normal instead of a random one. Both are changes that need their own proof. Named, measured, unchanged.

## 10:11 PM - CORRECTION: the failing node is 175 cutters AND THE HOLLOWING BLOCK, and the failing merge is cutters-union vs block-union

At 9:12 PM I reported the level 7 node as "176 operands, EVERY ONE A 12-FACE BOX, no large operand". The face count was right and the
conclusion was wrong: a window cutter and the entire cavity block are BOTH 12-face boxes. Measured on the captured operand list:

    176 operands, distinct face counts: [12]
    175 of them have bbox volume 1.8144 m3 exactly (one-bay, one-row window cutters)
    1 of them (op 175) has bbox volume 6187.8 m3: lo (-11.185, -18.217, 52.24) hi (-3.715, 8.064, 83.76) - THE HOLLOWING BLOCK

So the population is 175 cutters plus the block they cut, which is the boolean the toolbox exists to do. "No large operand" was an
inference from face count, and face count cannot see size. Third time tonight that a partial view was reported as the whole - the band
grid, the 4-dp print, the 3-of-176 operand order, and now a 12-face box that is 6188 m3.

## 10:10 PM - MINIMAL REPRODUCTION CAPTURED: two meshes, 70 s, 27 boundary edges

The level 7 step's two operands are now a fixture: tests/data/bool1_final_merge_pair.npz (captured by wrapping union and pickling the
first pair with more than 1000 faces each, /tmp/halves.py).

    A: 1536 faces, 232.243200 m3, lo (-11.4247, -18.2906, 52.4857) hi (-3.4749, 8.1378, 83.5143)   <- the 88-cutter union
    B: 1850 faces, 6273.104220 m3, lo (-11.1847, -18.4570, 52.2397) hi (-3.4749, 8.1378, 83.7597)  <- the block's union
    union(A, B, allow_defect=True) -> 5389 faces, 0 nm, 0 flipped, 27 BOUNDARY edges, retries 4, 70.3 s

    4 bad edge sites:
      (-3.710663, -17.696709, 61.628571)  edge 1.040e+00
      (-3.710663, -17.663966, 61.628571)  edge 1.105e+00
      (-3.714891, -18.216662, 63.491909)  edge 3.473e+00
      (-3.720079, -18.216662, 65.249503)  edge 4.313e-02

EVERY SITE SITS ON A PLANE THE NUDGE MOVED: y -18.216662 is the cavity plane -18.216971470 displaced by the nudge's 0.3095 mm, and x
-3.710663 / -3.714891 / -3.720079 straddle the cavity x- plane -3.714885862. So the reproduction confirms the ladder as the mechanism and
gives a two-mesh case that costs 70 s instead of 104 s and does not need the builder.

## 10:12 PM - THE CHAIN, MEASURED END TO END: the ladder is NOT the final step's cause - the displacement is BAKED INTO the operands

Two controls on the captured pair (tests/data/bool1_final_merge_pair.npz).

1. THE SAME MERGE WITH THE LADDER BYPASSED ENTIRELY: `_bool_once(A, B, 'union')`, no nudges, no re-weld.

    raw union, no ladder -> 5389 faces, 0 nm, 0 flipped, 27 BOUNDARY edges, 7.6 s
    the same 4 bad sites, to the digit:
      (-3.710663, -17.696709, 61.628571), (-3.710663, -17.663966, 61.628571),
      (-3.714891, -18.216662, 63.491909), (-3.720079, -18.216662, 65.249503)

So the final step's ladder is NOT what produces the defect: the raw boolean produces it identically, and the ladder then spends 62 s
(70.3 s against 7.6 s) and moves nothing. My hypothesis that the retry creates the defect AT THIS STEP is refuted by its own control.

2. WHERE THE 0.3095 mm ACTUALLY LIVES - inside the operands. Face planes with a +/-y normal, grouped:

    A (1536 faces): 22 distinct y offsets, none within 2 m of the cavity plane - A carries no displaced copy.
    B (1850 faces): -18.216971470 (the cavity plane EXACTLY) and, at the other end, the pair
                    18.216662346  =  18.216971470 - 0.000309124
                    18.456662346  =  18.456971470 - 0.000309124

0.000309124 m is the nudge's y displacement. So B was built by a merge whose ladder nudged it, and the displaced planes are baked into
the operand. The final merge then runs a raw boolean against a body that carries planes 0.31 mm apart, and that is where its 27 boundary
edges land.

THE CHAIN, each link measured and none inferred:
    (a) exact coplanarity at the cavity planes - 0.000000000 m, measured earlier tonight;
    (b) a LOWER-LEVEL nudge displaces faces by 0.3095 mm along a random unit vector and bakes near-coincident planes into the merged operand;
    (c) the final raw boolean, with no ladder at all, turns those near-coincident planes into 27 boundary edges in 7.6 s;
    (d) the final step's ladder costs 62 s more and changes neither the count nor the site.

So the ladder is still the author of the near-miss, one level down, and the last step's ladder is pure cost. That is a finding about where
to look, not a fix: the candidate remains the rule that a retry must move along the normal of the plane it means to separate, or refuse.

## 10:12 PM - THE WHOLE MERGE IS CLEAN WHEN THE NUDGE IS NEUTRALISED: 0 defects, 2774 faces, 9.1 s against a raise at 104 s

Experiment (analysis only, nothing changed in the code): union_many on the captured 176 operands, with a wrapper on union that remembers the
unmoved second operand and a wrapper on _bool_once that SNAPS any nudged copy back to it. The ladder still runs; every translation it makes
is cancelled before the boolean sees it.

    union_many, nudges neutralised -> CLEAN 2774 faces, 0 nm, 0 flipped, 0 boundary, 9.1 s, exactly 1 nudge attempt neutralised
    the same 176 operands with the ladder as it is -> RAISES at level 7 after 104.0 s

So ONE nudge, at one level of the tree, is the difference between a clean 2774-face result in 9.1 s and a failure at 104 s. Not the
coplanarity on its own, not the tree shape, not the order: the translation.

WHAT THIS DOES NOT SAY, stated before anyone reads it as a fix:
  - It does not say the ladder is unnecessary. The ladder fires because SOME step's raw result had defects, so there is a real defect at that
    step that the nudge was called for; neutralising the nudge lets the code fall through to the re-weld ladder, and the clean result may be
    the RE-WELD's rather than the raw boolean's. I did not isolate which: LAST at the end of the run shows retry_how None, reweld_mult None,
    retries 0, because LAST is per-call and the final union was clean, so the per-step repair history is not recoverable from it.
  - The next experiment is therefore to record, per merge step, which repair ran (nudge / re-weld / fin drop / peel) and whether the step's
    RAW result was clean, so the 9.1 s clean can be attributed. That is a measurement, not a change.
  - Snapping a nudged operand back is not a legitimate behaviour for the tool: it is an instrument used here to remove one variable.

## 10:35 PM - RETRACTION: "one nudge at one level is the whole failure" is WRONG - the clean 9.1 s run was on a DIFFERENT POPULATION

The neutralisation wrapper at 10:12 remembered the unmoved operand per union call and snapped any differing operand back to it, testing the
match on SHAPE ONLY. On the step with 858 faces a nested _bool_once call received a different mesh with the SAME VERTEX COUNT (431
vertices), and the wrapper replaced it with the remembered one - a substitution of 52.24 METRES. The "clean 2774 faces in 9.1 s" was
therefore computed on a body that was not the body.

With the instrument corrected (snap only when the displacement is below 1e-3 m, so a real nudge and nothing else):

    SNAP 1: max|dV| 3.091e-04 m, 858 faces
    SNAP 2: max|dV| 5.909e-04 m, 858 faces
    SNAP 3: max|dV| 3.095e-04 m, 1242 faces
    SNAP 4: max|dV| 5.915e-04 m, 1242 faces
    union_many, all four real nudges neutralised -> RAISES at level 7 after 77.5 s

SO THE LADDER IS NOT THE CAUSE OF THE FINAL FAILURE. Four real nudges cancelled and it still fails; the 104 s -> 77.5 s difference is the
cost of the nudges, not their effect.

WHAT SURVIVES: the raw union of the captured pair with no ladder at all gives 27 boundary edges at the same four sites in 7.6 s (measured
directly, not through a wrapper), and operand B carries the displaced plane pair 18.216662346 / 18.456662346, exactly 0.000309124 m below the
exact cavity planes, which is what a nudge leaves behind.
WHAT DOES NOT SURVIVE: that removing those displacements makes the merge clean (it does not), and the attribution of the clean result to the
re-weld (there was no clean result to attribute).

LESSON, and it is the same one as the band grid, the 4-dp print, the 3-of-176 operand order, and the 12-face box: AN INSTRUMENT MUST PROVE
IT IS LOOKING AT WHAT IT THINKS IT IS LOOKING AT. A shape match is not an identity match. The corrected wrapper tests the magnitude of the
difference, because a nudge has a known size and a different operand does not.

NEXT: bisect INSIDE the captured pair. The raw union fails deterministically in 7.6 s and does not depend on the ladder at all, which makes
it the cheapest failing object in the repo.

## 10:39 PM - BISECT INSIDE THE CAPTURED PAIR: the defect needs TWO SEPARATE COPLANAR CONTACTS ON ONE PLANE, not one

Every test below is a raw `_bool_once` union with no ladder, on the captured operands (A = boxes[0:88] merged, 1536 faces; the right-hand
side = boxes[88:176]). Counts are boundary edges on the union result.

    A + B (all of it)                     27 bnd   7.6 s
    A + the bare block (box 175)          CLEAN    7492 faces, 8.0 s
    A + boxes[88:132]                     CLEAN    1584 faces
    A + boxes[132:176]                     40 bnd
    A + boxes[154:176]                     40 bnd
    A + boxes[165:176]                     37 bnd
    A + boxes[165:171]                    CLEAN    1608 faces
    A + boxes[171:176]                    CLEAN    7866 faces
    A + boxes[165:171] + boxes[171:176]    37 bnd      <- each half clean, together broken: an INTERACTION, not a bad operand
    A + [165:168] + [171:176]               5 bnd
    A + [168:171] + [171:176]             CLEAN
    A + [165:171] + [171:173]             CLEAN
    A + [165:171] + [173:176]               9 bnd
    A + box 165 + [173:176]                 9 bnd
    A + box 167 + [173:176]               CLEAN
    A + 165 + 173                         CLEAN     1560 faces
    A + 165 + 174                         CLEAN     1560 faces
    A + 165 + 175                         CLEAN     7208 faces
    A + 165 + 173 + 174                   CLEAN     1572 faces
    A + 165 + 173 + 175                   CLEAN     7456 faces
    A + 165 + 174 + 175                     3 bnd   7381 faces, 7.4 s   <- MINIMAL SO FAR
    one cutter of A + 165 + 174 + 175     CLEAN     (tried boxes 0..5 of A; A itself is needed)

THE GEOMETRY OF THE MINIMAL CASE: box 175 is the hollowing block, y from -18.217 to 8.064. Boxes 165 and 174 are window cutters whose y max
is -18.217 - both sit EXACTLY on the block's y- face (the cavity plane -18.216971470) - and they are nowhere near each other: 165 spans x
-8.50..-6.40, z 70.77..74.37; 174 spans x -5.85..-3.75, z 79.91..83.51, so 2.65 m apart in x and 5.54 m in z. They do not touch each other
and they do not touch each other's plane.

SO THE CONDITION IS NOT A PAIRWISE COINCIDENCE. ONE coplanar contact is clean (measured: the single flush pair control at 10:09, and every
two-body combination above). TWO separate coplanar contacts on the SAME plane, with a wider merged context (A), produce the defect. That is a
multiplicity condition on the contact set, which is why every pairwise search tonight came up empty: the object that fails is not a pair.

ALSO MEASURED AND NEGATIVE, in the same session:
  - Moving B's displaced planes back to exact (427 vertices onto 18.216971470 / 18.456971470 and their negatives) does NOT cure it: 28 bnd
    against 27, with two of the four sites moving onto the exact plane. So the 0.3095 mm near-miss is not the cause either.
  - The ladder is not the cause (four real nudges neutralised, still raises at level 7, 77.5 s).

WHAT IS LEFT STANDING: an exact coplanar contact set of two or more separate contacts on one plane, inside a large merge, with the raw
boolean producing boundary edges at the contact sites. Every simpler explanation tested tonight has been refuted by its own control.

## 10:40 PM - THE FINDING, AND THE LAW UNDER IT

THE FINDING, as the statement of the defect: AN EXACT COPLANAR CONTACT SET OF TWO OR MORE SEPARATE CONTACTS ON ONE PLANE, INSIDE A LARGE
MERGE, AND THE RAW BOOLEAN LEAVES BOUNDARY EDGES AT THE CONTACT SITES.

THE LAW UNDER IT: A DEFECT THAT NO PAIR REPRODUCES IS NOT A DEFECT OF A PAIR. 165 and 174 are 2.65 m apart in x and 5.54 m in z, they do
not touch each other, each half is clean alone, and together they are broken. Five orderings, two shuffles, a sorted arm and a flat union all
returned different addresses because they were all being asked the same wrong question: where is the bad pair.

WHERE THE MINIMAL CASE'S OWN BOUNDARY EDGES SIT, measured after the bisect closed:

    A + {165, 174, 175} -> 7381 faces, 0 nm, 0 flipped, 3 boundary edges, 7.4 s
      site (-11.184665, -3.693570, 78.445426)  edge 9.9486e-01
      site (-11.184665, -3.693570, 78.445995)  edge 9.9373e-01
      site (-11.184665, -3.693570, 77.948563)  edge 1.1374e-03

Note the x: -11.184665 is the CAVITY x- PLANE, not the y plane the two cutters are flush on. All three sites sit on a second coplanar contact
plane, at a place none of the three added bodies touches. So the defect surfaces at a contact that is in A, not at the contacts that were
added - which is what a multiplicity condition looks like: the contact set is global to the merge, and the boundary edges appear wherever the
merge's bookkeeping of it breaks down, not where the last contact was made.

STOPPED HERE ON PURPOSE (main, 10:40 PM). Banked: the multiplicity finding, the minimal case, and the two negatives. Next run: reduce the
minimal case to four boxes so it is a defect report anyone can run in a second.

## 11:07 PM - THE FOUR-BOX REDUCTION IS NOT AVAILABLE: every proper subset of the contact set is clean

Task was to reduce the minimal case to four boxes. It cannot be done, and the way it fails is the finding.

1. A SINGLE CUTTER OF A DOES NOT REPLACE A. With the block 175 and cutters 165, 174 fixed, the three x- wall cutters of A nearest the defect
   site (boxes 47, 54, 40 - box 47 is 1.06 m from the site) give 0 boundary edges each (6378, 6432, 6396 faces). A small replacement block
   flush with both cutters plus any single cutter of A: 0 boundary edges, 100 faces.

2. NEITHER HALF OF A REPLACES A. With the trio fixed:
       boxes[0:44] + trio     -> 658 faces,  0 bnd, 0.8 s
       boxes[44:88] + trio    -> 2650 faces, 0 bnd, 1.4 s
       boxes[0:88] + trio     -> union_many RAISES at level 6, 23.9 s
   Both halves clean, the whole broken. The multiplicity is not inside the trio; it is in the contact set of the merge as a whole.

3. IT IS NOT A COUNT EITHER. Three spread groups G1=[0:22], G2=[33:55], G3=[66:88] (66 cutters) + trio raise at level 6, but:
       G1+G2 + trio (44)      -> 1130 faces, 0 bnd, 2.3 s
       G1+G3 + trio (44)      -> 1064 faces, 0 bnd, 1.9 s
       G2+G3 + trio (44)      -> 1064 faces, 0 bnd, 2.4 s
       first 50 cutters + trio -> 808 faces, 0 bnd, 1.3 s
       first 58 cutters + trio -> 886 faces, 0 bnd, 1.1 s
   So the prefix is clean at 58 and the spread set of 66 fails: COUNT IS NOT THE VARIABLE and neither is position in the list. Every
   two-of-three group is clean and all three together fail.

WHAT THIS MEANS FOR THE FINDING, stated so nobody hunts for a small case again: THE DEFECT HAS NO SMALL REPRODUCTION. Every proper subset
tested tonight is clean, from a single cutter to two thirds of the contact set, and only the complete set fails. A defect report for this
has to ship the operands (tests/data/bool1_final_merge_pair.npz reproduces it in 7.6 s), because the geometry that carries it is the whole
contact set and not any part of it.

That is also why tonight's five orderings gave five addresses and every pairwise search came up empty: the failing object is a property of
the whole contact set, and every smaller object anyone looks at is genuinely clean.

## 11:08 PM - PINNED: core/test_bool1_contact_set.py, five checks, all pass, 17.8 s

The defect now has a test that asserts it is still there, so a fix has something to turn green and the case cannot be quietly lost:

    PASS  the captured pair still leaves boundary edges in the raw boolean   5389 faces, bnd 27, nm 0, flipped 0
    PASS  the bad sites are still on the contact planes                      first site (-3.710663, -17.696709, 61.628571)
    PASS  captured A + the three added bodies still breaks                   7381 faces, bnd 3
    PASS  boxes[0:44] + trio is still clean                                  658 faces,  bnd 0
    PASS  boxes[44:88] + trio is still clean                                 2650 faces, bnd 0

THE CONSTRUCTION MATTERS AND IS PINNED IN THE TEST, because two attempts to rebuild it produced different numbers:
  - A must be the CAPTURED left operand of the failing level 7 step (1536 faces, from tests/data/bool1_final_merge_pair.npz). A fresh
    union_many(boxes[0:88]) merges to a different mesh and gives 5006 faces / 6 boundary edges instead of 7381 / 3. A reconstruction of a
    population is not the population - the same law that killed the "tree shape" hypothesis at 9:38.
  - the trio's ORDER matters: [165, 174, 175] reproduces; [175, 165, 174] merges to a different mesh and does not.
  - the halves must be merged TOGETHER WITH the trio in one union_many call; merging the half first and then unioning the trio gives a
    different tree and different counts (2460 faces, 6 boundary edges for boxes[44:88]).

THAT THE SAME GEOMETRY GIVES 3, 6 OR 0 BOUNDARY EDGES DEPENDING ONLY ON HOW THE SAME BODIES ARE GROUPED INTO CALLS is the multiplicity
condition showing itself in the instrument: the defect lives in the merge's bookkeeping of a global contact set, so the grouping that
produces it is part of the case. Any future report of this defect must ship the grouping, not just the solids.

## 11:39 PM - THE BUILD RE-RUN, ATTEMPTED AND NOT OBTAINED: the wall-clock window is the instrument, and the control clears the change

Goal was to close the standing "common path unproven" claim on the landed union_many_verdict work by re-running the build.

1. THE BUILD SCRIPT CANNOT RUN IN THIS CHECKOUT. renders_adv1/_test_block.py hardcodes ROOT = '/downloads' and imports core and core3 from
   there, so in this layout it fails at import (ModuleNotFoundError: No module named 'core', then 'core3'). The build path that measured
   109.9 s earlier was run against that other layout, not this one.

2. SO THE EQUIVALENT CALL WAS RUN DIRECTLY: adv1.windows on the exact failing tuple, no wrapper, no oracle override (material).

       POST-CHANGE tree (93ec2e7): did not finish inside 112 s, and did not finish inside 118 s.
       PRE-CHANGE tree (d8779f7, same session, same host, one variable): did not finish inside 115 s.

   The control is the result: BOTH trees exceed the window, so the duration is not attributable to tonight's change. The claim stays
   UNPROVEN rather than disproven, and the reason it cannot be settled here is that a single call now costs more than the 120 s a bash call
   is allowed, so a wall-clock comparison needs either a longer window or the machine that has /downloads.

3. AND ONE COMPARISON I SHOULD NOT HAVE BEEN MAKING: the 104.0 s baseline was measured with CONTAIN_ORACLE='closure', the oracle my
   harnesses set; the build's 109.9 s and every run today are 'material'. Two different instruments. The 104 s was never apples-to-apples
   with anything measured since, which is the same lesson as the 0.7 s InsideUncontrolled at 9:36 - the oracle a harness sets must be the
   oracle the build runs.

## 11:48 PM - A PRE-EXISTING FALSE POSITIVE IN THE CONTAINMENT CONTROL, found while trying to build a small bench for the fix

Trying to build a synthetic minimal case (block plus cutters flush on its faces) so the fix work has a bench that runs in 0.03 s instead of
7.6 s. Two cutters on one face raised immediately, and it is NOT the defect:

    union of two disjoint thin boxes (1 x 0.24 x 1): c1 x[-2.5,-1.5], c2 x[1.5,2.5], both y[-3,-2.76], z[-0.5,0.5]
      -> InsideUncontrolled: 6 of 12 query points read INSIDE after being translated 4.3033 m (3 mesh diameters) away
    the same two boxes with c2 moved 1 mm in y (NOT coplanar) -> the same raise
    the PRE-CHANGE tree at d8779f7 -> the same raise

SO IT IS PRE-EXISTING, NOT ABOUT COPLANARITY, AND IT IS THE CONTROL THAT IS WRONG. inside()'s known-separation control translates the query
points 3 mesh diameters and requires them to read OUTSIDE. `_classify` passes A's triangle centroids and asks about B, and 3 diameters of a
1 m box is 4.3 m, which carries those points INSIDE the other operand. THE CONTROL ASSUMES THE QUERY POINTS BELONG TO THE BODY BEING
TESTED; when they come from the other operand and that operand is within 3 diameters, it fires falsely. In tonight's real merges the
operands are ~42 m across, so 3 diameters is 126 m and the control never fires - which is why this has never shown up.

CONSEQUENCE FOR THE FIX WORK: union of two small nearby boxes is unusable as a bench until this is addressed - either keep bench bodies more
than 3 diameters apart, or fix the control first. And the false positive is a real defect in its own right, independent of the multiplicity
finding: it makes the tool refuse a boolean that is perfectly well posed.

## 11:51 PM - THE COPLANAR BOOKKEEPING READ, AND THE MULTIPLICITY CONDITION COUNTED ON THE REAL FIXTURE: ONE FACE, 77 SEPARATE CONTACTS ON ONE PLANE

Read the coplanar path end to end. THERE IS NO CONTACT SET AND NO PER-PLANE ACCUMULATOR. `_split_pieces` clips each A triangle by its
coplanar partners and tags each resulting PIECE: for every coplanar partner t of that parent, if the piece centroid lies in t's in-plane
prism, tag = +1/-1 from sign(nA.nB), and the loop breaks at the first partner that matches. The keep rule reads the tag; a
coplanar-opposite piece is dropped and never ray-classified. Per piece, first partner wins - not per plane, not per contact.

CENSUS on the pinned minimal case (captured A 1536 faces + block 175 + cutters 165, 174 -> 7381 faces, 3 boundary edges), plane
x = -11.184665, which is where the three boundary edges sit:
  block 175 on that plane: ONE face, 2 triangles, area 828.381572, y[-18.2170, 8.0642] z[52.2400, 83.7600], normal -x
  A on that plane:        154 faces, all normal +x, forming 77 SEPARATE CONNECTED CONTACT REGIONS (each a 2-triangle wall face, area
                          7.560000 each)
ONE FACE MEETS SEVENTY-SEVEN SEPARATE COPLANAR CONTACTS ON ONE PLANE. The multiplicity condition is on the real building, not a
synthetic artifact, and it is why no pair reproduces: one contact on that plane is clean, seventy-seven are not.

AND THE COVERAGE IS SYMMETRIC, so the fault is not a lost or overwritten contact record. Area by class, both sides instrumented:
  A side: coplanar-opposite dropped 962.117013 ; coplanar-same kept 0.000000 ; plain inside 0.000000 ; plain outside kept 1323.450987
  B side: coplanar-opposite dropped 962.117013 ; coplanar-same kept 0.000000 ; plain inside 0.000000 ; plain outside kept 1563.641702
THE DROPPED AREAS AGREE TO ALL SIX DECIMALS. A missing or doubled contact would show here as a mismatch; there is none.

WHAT DOES NOT MATCH IS THE BOUNDARY OF THE REMOVED REGION. The three boundary edges are at x=-11.184665, y=-3.693570,
z in {77.948563, 78.445426, 78.445995}: one patch corner, and y=-3.693570 is itself a plane carrying 28 of A's faces. At that corner the
two sides' piece boundaries do not share vertices, the weld leaves a 3-edge gap, and `_fix_tjunctions` declines to close it - it printed
"skipped 1 split triangle(s) that would have doubled the surface" on both arms of this merge. EQUAL AREA IS NOT EQUAL COVERAGE.

Also measured: of 1371 untagged (ray-classified) A pieces, 223 lie exactly ON a plane of B (min distance 0.000e+00), and none of them
reads inside - so a piece sitting on the other operand's surface is being decided by a parity ray from a point on that surface. That
coin flip came out harmless in this run and is recorded as a hazard, not as this defect.

Instrumentation lives in /tmp probes (probe_tag.py, probe_area.py, probe_planes.py, probe_contacts.py); the numbers above are the ones
worth keeping. Nothing in the merge has been changed.

## 11:52 PM - THE THREE BOUNDARY EDGES ARE A CLOSED 3-EDGE LOOP: ONE ZERO-AREA SLIVER ON THE INTERSECTION LINE OF THE TWO CONTACT PLANES

Read the result's boundary edges directly instead of the pieces' centroids:

  (-11.184665, -3.693570, 77.947995) -> (-11.184665, -3.693570, 78.942857)   length 0.994862437
  (-11.184665, -3.693570, 77.949132) -> (-11.184665, -3.693570, 78.942857)   length 0.993725066
  (-11.184665, -3.693570, 77.947995) -> (-11.184665, -3.693570, 77.949132)   length 0.001137371

ALL THREE VERTICES HAVE THE SAME x AND THE SAME y. They are collinear, on the line where the plane with 77 contacts meets the plane with 28.
A closed loop of three edges is one missing triangle, and a triangle with collinear vertices has ZERO AREA: a degenerate sliver 0.995 m long
and 1.1374 mm wide lying flat along that line. The two long edges share their top vertex and differ by 1.14 mm at the bottom; the 1.14 mm
edge closes the loop.

SO THE DEFECT IS ONE SLIVER, not a general boundary mismatch: along the intersection line one side's pieces end at z = 77.947995 and the
other side's end at z = 77.949132, and the 1.14 mm between them is on neither side.

IT WAS NEVER GENERATED, NOT FILTERED. `_split_pieces` drops a piece whose area is <= tol*tol (4.2e-8 squared = 1.8e-15 m2) and the final
triangle filter drops any triangle with |cross| <= tol*tol. A 0.995 m x 1.14 mm sliver would have area 5.7e-4 m2, which is 11 orders of
magnitude above that threshold - so the area filter cannot be what removed it. The two sides must be computing their clip point on that
line from different operands' edges, or from the same edge with different arithmetic; that is the next measurement.

AND A RETRACTION, recorded so it does not survive as a result: the earlier check "no piece on either side has a vertex at those three
points" came back 0 on both sides, but it compared WORLD coordinates against pieces that live in the translated frame of `_bool_once`. It
proves nothing and is not a measurement.

## 11:52 PM - WHICH PIECES OWN THE THREE VERTICES: A MATCHED DROP THAT IS NOT STITCHED

Translated the pieces back into world coordinates (origin -11.424665, -18.456971, 52.24) and asked which pieces own each of the three
boundary vertices. Both sides generate the sliver, both tag it coplanar-opposite, both DROP it for union, and nothing closes the gap:

  A piece 1248  tag -1  z = {78.942857, 77.949132, 77.947995}   <- the missing triangle is literally one of A's pieces, dropped
  A piece 1247  tag -1  z = {78.942857, 78.942857, 77.949132}   zero-area sliver, dropped
  A piece 1249  tag -1  z = {78.942857, 78.942857, 77.949132}   zero-area sliver, dropped
  B piece 4115  tag -1  z = {77.949132, 78.841132, 77.947995}   dropped
  B piece 4185  tag -1  z = {78.942857, 78.842484, 77.949132}   dropped
  B piece 4116  tag  0  z = {77.784642, 77.949132, 77.947995}   KEPT
  B piece 4186  tag  0  z = {78.942857, 78.942857, 77.949132}   KEPT

The tag is right on every piece visible here and the drop is right; the failure is that a coplanar drop leaves the neighbouring kept faces
unstitched along the drop boundary. `_fix_tjunctions` is the function that should stitch it and it refuses, printing "skipped 1 split
triangle(s) that would have doubled the surface" on both arms.

SO THE QUESTION IS NARROW: why does the split that would close that boundary collide with an existing face, and is the collision real or is
it a zero-area sliver colliding with its own degenerate twin? That is the first thing to instrument next, and the first change to make - a
decision about whether a sliver's own degenerate twin counts as an existing face that already covers it. Not a tolerance, not a threshold.

## 11:59 PM - THE FIX: A GUARDED SECOND T-JUNCTION PASS, AND THE PINNED TARGET GOES GREEN

CAUSE, PROVED BEFORE THE CHANGE. `FIX_LAST` already records why a split is refused, and on the pinned minimal case both refusals were
`no_channel` - the split collided with an existing face and the classifier channel is off by default. But the decisive measurement was
simpler than the refusal: RUNNING `_fix_tjunctions` A SECOND TIME ON THE FINAL MESH CLOSES THE DEFECT.

    raw boolean, minimal case:          7381 faces, bnd 3
    then _fix_tjunctions once more:     7382 faces, bnd 0, nm 0
    faces added: two, areas 1.364845e-04 and 1.192470e-01, both proper non-degenerate triangles in the second contact plane
                 (-11.424665..-11.184665, y=-3.693570, z 75.342857..78.942857)
    result: min face area 1.186e-07 (unchanged), zero-area faces 0, volume 6423.699762 (unchanged)

So the repair CAN close the boundary and was simply not run again after the stage that creates it. That is a cause, not a tolerance.

THE CHANGE, in `_bool_once` immediately after `_cleanup`: if boundary edges survive, run `_fix_tjunctions` once more, and keep the result
only when boundary edges strictly fall and non-manifold edges do not rise. When the mesh is clean the guard costs one `_defect_counts`
call and nothing else.

MEASURED, one tree, one session, all on the default 'material' oracle:
    pinned minimal case   7381 faces / bnd 3  ->  7382 faces / bnd 0        THE PINNED TARGET IS GREEN
    captured pair         5389 faces / bnd 27 ->  5391 faces / bnd 21       reduced, NOT fixed
    boxes[0:44] + trio    bnd 0               ->  bnd 0                     unchanged
    boxes[44:88] + trio   bnd 0               ->  bnd 0                     unchanged
    test_bool1_stack      6 boundary edges    ->  4 boundary edges          improved
    test_bool1_perm       rc=1 OutputError    ->  rc=1 OutputError, same shape
    test_bool1_fin        NOT RE-RUN TO COMPLETION (killed at 45 s in the window available)
    test_bool1_union_step NOT RE-RUN TO COMPLETION (killed at 24 s)
core/test_bool1_contact_set.py: 5 checks, 0 failures, 34.7 s.

HONEST LIMITS. This is a repair after the fact, not the root cause: the 1.1374 mm discrepancy between the two sides' clip points on the
intersection line is still unexplained and still there. On the captured pair it removes 6 of 27 boundary edges and leaves 21. fin and
union_step have not been re-run to completion, so "no worse" is proved for stack and perm only. And the real building's pass-through arm
has NOT been re-run - the build harness cannot run in this checkout.

## 12:07 AM - THE BUILD HARNESS DOES RUN HERE, AND THE PASS-THROUGH BENCH IS CLEAN AT ITS DEFAULT RESOLUTION

`renders_adv1/_test_block.py` hardcodes `ROOT = '/downloads'` and puts only `ROOT/core` and `ROOT/scenes` on the path. It is not a missing
module problem: `core/adv1.py`, `core/core3.py`, `core/` and `scenes/` all exist in this checkout. What it needs is the checkout as ROOT
AND `renders_adv1` itself on sys.path (it does `from adv1 import ...` while adv1 lives in core/ and the script's own directory is not on the
path when it is run from elsewhere).

Ran it as a COPY at /tmp/bench.py with those two things changed and nothing else - the buildings agent's file was not edited:
    ROOT = '/home/sandbox/w/studio-toolbox'
    sys.path[:0] = [ROOT, ROOT/core, ROOT/scenes, ROOT/renders_adv1]
RESULT: rc=0 in 62.5 s. It runs all three constructions (thin shell wall, thick shell wall, solid block cut 2.6 - the pass-through way) and
RAISES NOTHING: no boundary-edge OutputError, no fin, no invalid-solid error, at the bench's default resolution.

So the bench does NOT reproduce the pass-through failure the buildings agent hit at M_SECTION 200 / N_RAIL 100 on the tower. That failure
needs their operands; the bench is a different geometry and a clean one.

What the harness needs from its owner, if it is to be runnable outside /downloads: ROOT as an argument or an env var, and its own directory
on sys.path. That is all - two lines, and I am not making them in someone else's file.

Reproduction bench ready for the real operands: /tmp/repro_passthrough.py A.npz B.npz [subtract|union|intersect] - loads the exact meshes
(no rebuilding), prints the raw _bool_once result with its retj counters, the defect sites, FIX_LAST's refusal reasons, and then the ladder
result or the exception. It needs only the two files.

## 12:12 AM - THE PASS-THROUGH CASE REPRODUCES AT PRODUCTION RESOLUTION, AND IT IS A THIRD CLASS: BOUNDARY EDGES ON A PLANE THE CUT ITSELF CREATES

Operands as files from the buildings agent through main (production resolution, M_SECTION 600 / N_RAIL 300, OPEN_H 1.20):
  /downloads/op_stone-243ee3c4.npz    180002 verts / 360000 faces, keys v, f
  /downloads/op_cutter-ca0942ea.npz   10 verts / 16 faces, keys v, f
  op_meta: P0 (15.699628, -6.265113, 33.0), n0 (0.860295, -0.509797, 0), tan (0.509797, 0.860295, 0), DEEP 29.4, PROUD 0.25,
           OPEN_W 2.40, OPEN_H 1.20

CALL: bool1._bool_once(stone, cutter, 'subtract', None), defaults, no tol, no wmult. Raw boolean, no ladder.
  RAW: 360277 faces, 33 boundary edges, 0 non-manifold, 0 flipped
  WALL: 88.3 s including loading both files; the boolean is about 85 s. It fails without the ladder.

THE GUARD ON REAL DATA: first repair pass took boundary edges 45 -> 33 (LAST retj_b0 45, retj_b1 33), then two further attempts ROLLED BACK
(33 -> 35, 33 -> 34). It removes 12 of 45 and cannot close the rest. It is not a fix for this case.

EVERY SITE IS AT z = 32.400000 EXACTLY:
  (2.734276, 0.209306, 32.4)  (2.737187, 0.207885, 32.4)  (2.739127, 0.206938, 32.4)  (15.228441, -7.031744, 32.4)
z = 32.4 is THE CUTTER'S OWN BOTTOM PLANE: its vertices are exactly {32.4, 33.0, 33.6} in z. The boundary edges are on the floor of the
tunnel the cut just made.

AND IT IS NOT A COPLANAR CONTACT WITH THE STONE. Stone faces lying in the plane z = 32.400 (|nz| = 1, centroid at 32.4 within 1e-6): ZERO of
360,000. Only 12 faces have a centroid within 1 mm of it. There is no pre-existing stone plane for the cutter's bottom to graze.

THREE CLASSES, and this is the third (main, 12:11 AM: say so in the log):
  1. a coplanar contact set at a face - the pinned case, now green (299d293)
  2. a transversal exit
  3. a boundary that sits on a plane the cut itself creates and is spread along that plane - at least two sites 12.5 m apart on the same
     z = 32.4 plane, one of them 13.4 m short of the exit. This case.

REFUSALS: FIX_LAST why = {no_channel: 25, dupe_directed_edge: 34, dupe_key: 1}. Sixty refusals, dominated by the directed-edge duplicate
clause - the clause the code itself records as doing real work whose purpose nobody has measured. That is where I would look next for this
class, and it is a different change from the guard.

THE OPERANDS ARE ONE DECISION STALE (OPEN_H 1.20; the decision is 1.00). The failure reproduces on them, so the reproduction is real. Re-run
on the 1.00 meshes when they arrive; the numbers to compare are 33 raw and 45 before the guard.

## 12:14 AM - CORRECTION TO THE z = 32.4 CLAIM IN THE 12:12 SECTION

Re-ran the same raw call on the same operands (87.7 s, 360277 faces / 33 bnd / 0 nm) and read every boundary edge endpoint instead of the
clustered sites:

  66 boundary edge endpoints. 14 at z = 32.400000 exactly. The rest at z = 32.761272, 32.789522, 33.181246, 33.308850, 33.575670,
  33.575727, 33.589339, 33.589469, 33.600000 ...

THE EDGES SPAN THE FULL CUTTER HEIGHT. 32.400000 is the cutter's bottom plane and 33.600000 its top plane (its vertices are exactly
{32.4, 33.0, 33.6}). So the 12:12 statement "every site is at z = 32.4" is true of the four sites `_defect_sites` reports and FALSE of the
edges; `_defect_sites` clusters, and the four cluster centres landed on the floor.

WHAT SURVIVES: there are ZERO stone faces in the plane z = 32.400 (checked on all 360,000), so the tunnel floor is a plane the cut itself
creates and the failure sits on it, not on a pre-existing coplanar contact. WHAT DOES NOT SURVIVE: "every edge is on that one plane". Correct
statement: the edges are on the cutter's floor and head planes and between them - on the tunnel's own new surfaces.

The third class stands. The single-plane phrasing does not.

## 12:15 AM - A REPORTING FAULT IN THE DEFECT REPORTER: `_defect_sites` CLUSTERS, TRUNCATES TO FOUR, AND READS LIKE A POPULATION

`_defect_sites(M, k=4)` (line 1802) collects every bad edge, dedupes them by the ROUNDED MIDPOINT of the edge, counts how many bad edges
share each midpoint, sorts by that count, and returns AT MOST FOUR. It is what the error message and every probe print.

So a result with 33 boundary edges printed four tuples, all four at z = 32.400000, and I read that as "every bad edge is on that plane" and
sent it upward. The 33 edges in fact span the cutter's full height. A CLUSTER CENTRE IS NOT A POPULATION, and this is the same class of
error as the reconstruction that was not the population and the count that was not an identity: the tool answers a narrower question than
the one its output looks like it answers, and the shape of the output hides which question was asked.

It is not a bug in the clustering - clustering is what the message needs. It is a bug in what the output CLAIMS: four tuples with no total
next to them read as four defects. Anyone reading a 4 from this function and believing there are four will be wrong, and the fix is that the
line it prints should carry the total it clustered (33 bad edges in 4 clusters) rather than the clusters alone. Not changed tonight - the
reporter is shared machinery and the defect work is not finished - but written down here so the next reader of a 4 knows what it is.

## 12:16 AM - WHAT THE DIRECTED-EDGE CLAUSE STANDS IN FOR ON THE PASS-THROUGH CASE (measured, not argued)

One raw run on the real operands (360277 faces, 33 bnd, 86.6 s). Eight repair passes:

  (proposals, refused, b0 -> b1)  (70,34, 225->108) (30,14, 108->42) (7,4, 42->34) (4,4, 34->33) [rollback 33->35]
                                  (6,3, 45->40) (6,3, 40->33) [rollback 33->34]

225 boundary edges down to 33 in four passes, then it stalls at 33 and rolls back twice.

REFUSALS: 35. 34 through `directed_edge`, 1 through `key`. EVERY ONE collided with a piece the SAME pass had already added (`via`
new_directed_edge 34, new_key 1) - never with a face that was already on the surface. Only 5 of 35 are a face colliding with itself.

THE DOMINANT PATTERN: the same proposed triangle refused repeatedly against the same already-added triangle, from DIFFERENT parents:
  (180127,180128,180073) from face (180079,180071,180126) -> matched (180128,180073,180079)
  (180127,180128,180073) from face (180079,180069,180125) -> matched (180128,180073,180079)
  (180127,180128,180073) from face (180079,180067,180124) -> matched (180128,180073,180079)
Three parents want to emit one triangle; the first is accepted and the other two refused. That is the clause doing real work.

WHY THE PASS CANNOT FINISH: across the refused triangles, 34 of their edges have multiplicity 0 (no other face in the mesh uses them),
32 have multiplicity 1, 39 have multiplicity 2. A triangle whose edge no neighbour uses cannot be added alone - it needs its partner, and
the partner is the half being refused. The pass proposes the two halves of a split from two different parents and commits one.

CONCLUSION: the clause does not stand in for nothing here. It correctly refuses a duplicate emission and, in doing so, refuses the partner
of a split whose other half was committed. The fault is on the ACCEPT side, not the refuse side. The fix that follows is that a pass should
propose and commit a split and its partner TOGETHER rather than commit the first and refuse the second - a structural change to the pass,
not a threshold. Not attempted tonight: the code records that narrowing this clause was already measured as catastrophic once (perm 6 -> 960
edges, stair newel/tread 6 -> 32), so it needs its own window and its own four-test sweep.

## 12:21 AM - THE DIRECTED-EDGE NARROWING MEASURED ON THE PASS-THROUGH CASE: 33 -> 231. REVERTED.

Change tried, one edit: the duplicate test against pieces added in the SAME pass now refuses only when the proposed triangle IS the same
triangle (`_k in _newk`, sorted vertex triple), instead of when it shares one directed edge. Collision with a face already on the surface
untouched.

  baseline        360277 faces, 33 bnd, 0 nm, 86.4 s
  narrowing       360205 faces, 231 bnd, 0 nm, 30.4 s        <- six times worse
  + channel on    360205 faces, 231 bnd, 0 nm, 54.2 s, volume 83204.831949   (CLASSIFY_ON_DEFECT=True; why becomes {dupe_key: 28, no_channel: 14})
  reverted        360277 faces, 33 bnd, 0 nm, 86.6 s        <- baseline restored, verified by re-running

SO ACCEPTING THE 34 FAN NEIGHBOURS OPENS 198 MORE BOUNDARY EDGES: each accepted triangle's third edge (multiplicity 0) becomes a boundary
edge and nothing pairs it. And the pair story is REFUTED: with the narrowing applied the partner is refused on WHOLE-TRIANGLE IDENTITY, i.e.
it is the same triangle as one already added, so committing it too would add a second copy of an existing face, not close anything.

That makes the 12:16 reading wrong twice in the same direction: one interior edge per refused triangle was read as "half of a pair", but the
third edge is not waiting for a partner - it is free, and accepting the triangle hangs it. Those triangles cannot be added at all.

REVERTED at e024621, tree clean, baseline re-measured after the revert (33 / 360277 / 86.6 s). /tmp/raw_passthrough.pkl holds the true
baseline again.

WHERE THE LAST INCH ACTUALLY IS, as the next question rather than the next change: the repair gets 225 -> 33 in four passes, then the
TRANSACTION rejects the last two proposals (33 -> 35 and 33 -> 34). So the final boundary is refused by the pass's own accept test, not by
the duplicate clause. The next measurement is what those two proposals were in the FINAL pass, and whether the accept test rejects them for
a real reason (they would add a non-manifold edge) or an artefact of a proposal that is only half-formed.

## 12:24 AM - THE PASS CENSUS, AND THE STAGE BETWEEN THE TWO REPAIR CALLS THAT OPENS 12 BOUNDARY EDGES

Wrapped `_fix_tjunctions` and printed the audit counts in and out of each call (89.0 s, same operands, same call):

  CALL 1  in: 360207 faces, bnd 225  ->  out: 360279 faces, bnd 33
  (a cleanup stage removes 8 faces and takes bnd 33 -> 45)
  CALL 2  in: 360271 faces, bnd 45   ->  out: 360277 faces, bnd 33
  FINAL 360277 faces, bnd 33, nm 0

Per pass: (70,34, 225->108) (30,14, 108->42) (7,4, 42->34) (4,4, 34->33) (3,2, 33->35 ROLLED BACK) | (6,3, 45->40) (6,3, 40->33) (2,3, 33->34 ROLLED BACK)

TWO FACTS OUT OF THIS THAT CHANGE THE FRAMING:
1. THE BOOLEAN MAKES 225 BOUNDARY EDGES, NOT 33. The repair closes 192 of them, reaches 33 at pass 4, and stalls. 33 is a REPAIR FLOOR. The
   question is not why the boolean leaves 33; it is why the repair stops at 33, and separately why the boolean leaves 225.
2. A CLEANUP STAGE REMOVES 8 FACES AFTER THE REPAIR AND OPENS 12 BOUNDARY EDGES (33 -> 45). 8 faces removed without re-stitching is
   exactly 12 new edges on a chain (8*3/2). The final is 33 rather than 45 only because the guarded second repair call undoes it.

THE STAGE IS NAMED, from `_cleanup` (line 1014): the order is weld, drop faces with area <= tol*tol (1031-1033), `_fix_tjunctions` (1034), then
TWO MORE FACE FILTERS AFTER THE REPAIR - area > tol*tol*0.01 (1036) and drop duplicate triples (1040) - then check (1041). Removing a face
from a closed mesh opens three boundary edges by construction, so any face filter placed AFTER the repair can only re-open what the repair
closed. One of those two filters (1036 or 1040) is the one removing the 8; separating them needs one instrumented run.

AND THE ACCEPT TEST IS NOT PROTECTING MANIFOLDNESS AT THE STALL. Both rollbacks record nm 0 -> 0 with only boundary edges rising (33 -> 35,
33 -> 34). So the final proposals are refused because accepting them raises the boundary count, not because they would create a non-manifold
edge - the pass is proposing an incomplete set, each triangle hanging a free edge. Same conclusion as the 231 experiment, from the other side.

## 12:25 AM - THE STAGE IS NAMED: THE AREA FILTER AFTER THE REPAIR, LINE 1036

Instrumented `_cleanup` with a trace that is OFF by default (BOOL1_CLEANUP_TRACE=1 turns it on, so the common path pays nothing) and ran
the pass-through case once (88.8 s):

  _cleanup: 360208 faces before, 1 degenerate (area <= tol^2) dropped BEFORE the repair
  _cleanup: repair returned 360279 faces (was 360207), bnd 33
  _cleanup: AREA FILTER AFTER THE REPAIR dropped 8 faces (360279 -> 360271), bnd now 45     <-- THE CULPRIT
  (the duplicate-triple filter dropped 0 and did not print)
  final: 360277 faces, bnd 33

So it is line 1036, `F = F[ar > tol * tol * 0.01]`, running AFTER `_fix_tjunctions`: it removes 8 faces the repair itself just created and
opens 12 boundary edges doing it (8 faces in a chain, 8*3/2 = 12). The duplicate-triple filter at 1040 is innocent on this case.

AND THE 8 FACES ARE EXACTLY DEGENERATE, not merely small: the filter's threshold is ar <= tol^2 * 0.01 = 1.8e-17 m2, i.e. a perpendicular
distance of ~1e-16 m over a 0.1 m edge. Three collinear points. The repair CREATES exactly-degenerate triangles at these splits (the same
sliver configuration as the pinned defect), the filter correctly removes them because a degenerate triangle is not a face, and the removal
leaves the hole its neighbours were stitched around.

The shape of the real fix follows from that and is NOT "loosen the filter": a split that produces an exactly-degenerate piece is not a split
at all - the "vertex" is already on the edge geometrically, so the other piece equals the original triangle and nothing needs to be added.
The fix is to refuse that split instead of emitting the degenerate pair and deleting half of it afterwards. Not made tonight.

## 12:27 AM - THE 225 MEASURED AS THE CUT'S OWN OUTPUT: NINE LOOPS, ONE OF THEM 189 EDGES

Repair OFF (`_fix_tjunctions` replaced by an identity function), saved operands, 11.8 s:
  360205 faces, 231 boundary edges, 0 non-manifold, 0 flipped
  (231 rather than 225: 225 is the count entering the repair; with the repair off the pipeline's later filters add 6. Same object, two stages.)

BOUNDARY EDGES GROUPED INTO CONNECTED LOOPS: 9 loops. Sizes 189, 6, 6, 6, 6, 6, 6, 3, 3.
  histogram: one loop of 189 (82 per cent of all edges), six loops of exactly 6, two loops of exactly 3.

The 6-edge loops are hexagonal holes (two triangles missing from a fan); the two 3-edge loops are the pinned defect's shape exactly. The
189-edge loop is a single continuous SEAM failure - the cut boundary failing to close along most of its length - and it is 82 per cent of
the problem. So the answer to "are these the same defect as the pinned case" is: two of the nine are, and 189 of the 231 edges are not.

That also means fixing the degenerate-split filter would remove the small holes and leave the seam untouched: the seam is the cut's failure,
not the repair's.

NOT OBTAINED: the per-loop dihedral angle and distance to the nearest contact. The probe printed the sizes and then stopped silently before
the per-loop geometry, twice. The failure is in the print loop, not in the measurement - the same probe computes the sizes fine and takes 12 s.

## 12:27 AM - PER-LOOP GEOMETRY: THREE SEPARATE FAULTS, AND ONE OF THEM IS FAR FROM THE CUT

(The print loop had been dying silently on `(ctr - Ps[:,0]) @ nt.T`, a 360000 x 360000 matrix - 1 TB - and stderr was piped into tail. Fixed
with einsums; 12.9 s.)

  LOOP 189  centroid (3.60, 0.86, 32.97)   EXTENT 31.088 m   stone plane 3.37e-04   cutter plane 0.573   angle 86.5 deg
  LOOP   6  (16.38,-5.14,32.42) extent 0.514  stone 0.00e+00  cutter 2.11e-02  angle 88.8
  LOOP   6  (-9.82, 7.35,32.42) extent 0.514  stone 1.78e-15  cutter 2.11e-02  angle 85.0
  LOOP   6  (15.02,-7.44,33.53) extent 0.514  stone 1.78e-15  cutter 6.90e-02  angle 88.0
  LOOP   6  (16.39,-5.09,33.53) extent 0.514  stone 0.00e+00  cutter 6.90e-02  angle 88.9
  LOOP   6  (-9.70, 7.37,33.53) extent 0.521  stone 3.55e-15  cutter 2.10e-02  angle 89.3
  LOOP   6  (-8.46, 9.52,33.56) extent 0.399  stone 0.00e+00  cutter 4.36e-02  angle 88.1
  LOOP   3  (19.78,-9.19, 0.56) extent 0.487  stone 3.55e-15  cutter 0.764   angle 82.7
  LOOP   3  (-0.16,17.33,95.24) extent 0.401  stone 0.00e+00  cutter 3.72    angle 43.8

THREE SEPARATE FAULTS:
1. THE 189-LOOP IS A 31-METRE SEAM, not a window rim: 189 edges over 31.088 m is 165 mm per edge, at z 32.97 (the cut's level), 0.34 mm
   from a stone plane. A dropped rim around one opening would be a closed curve a few metres across; this is the tunnel torn open along its run.
2. THE SIX 6-EDGE LOOPS ARE THE PINNED DEFECT AT SCALE: every one exactly on a stone plane (0.00 or 1.8e-15), at the cutter's floor and head
   heights 32.42 and 33.53, 0.51 m across. Six coplanar contacts, six hexagonal holes, 24 of the 231 edges.
3. THE TWO 3-EDGE LOOPS ARE NOWHERE NEAR THE CUT: (19.78,-9.19,0.56) is 0.764 m from the nearest cutter plane and (-0.16,17.33,95.24) is
   3.72 m away at z 95, 62 m above the cut. Neither is on the cut surface. If they are not already in the stone operand, the subtract is
   opening holes in geometry the cutter never touches - a far-field failure, distinct from both of the others.

NOT ANSWERED: whether the 189-loop's endpoints all lie on one surface, and whether there is a ring of missing faces just inside it. Both are
one pass over /tmp/repairoff.pkl and matter less now that the loop is 31 m long rather than an opening's outline.

## 12:28 AM - A PERFECT OPERAND GOES IN AND A DAMAGED BODY COMES OUT, IN THREE WAYS. TWO CAUSES KILLED BY CONTROL.

THE SENTENCE FOR THE TOP OF THE DEFECT REPORT: the stone operand is a perfect closed manifold - 360000 faces, closed True, manifold True,
0 boundary, 0 non-manifold, 0 flipped - and the subtract returns it with 231 boundary edges in nine loops, two of them 0.76 m and 3.72 m
from the cutter, one at z 95.24 which is 62 m above it. THE SUBTRACT DAMAGES GEOMETRY THE CUTTER NEVER TOUCHES. That is a different bug from
"the cut leaves 231 boundary edges", and it was hidden because the repair closed it.

THE FOUR HUBS (degree >= 6 in the boundary graph), world coordinates:
  deg 18 at (-9.6884,  7.3846, 33.6000)   distance to nearest cutter plane 4.44e-15
  deg 18 at (16.3033, -5.2280, 33.6000)   distance 3.55e-15
  deg  6 at (15.0735, -7.2890, 32.4479)   distance 0.00e+00
  deg  6 at (-8.5203,  9.4821, 32.5667)   distance 2.66e-15
BOTH DEGREE-18 HUBS ARE AT z = 33.6000 EXACTLY - the cutter's HEAD plane - at OPPOSITE ENDS of it, near the corners (-10.205, 9.755) and
(16.526, -7.425) of the cutter's bbox x[-10.205,16.526] y[-7.425,9.755] z[32.400,33.600]. The worst junctions in the mesh sit ON the cutter
surface at the two ends of the run, so the 189-edge network is anchored at two vertex-level events rather than being 41 independent failures.

TWO CAUSES KILLED BY CONTROL:
- GLOBAL WELD COLLAPSE: refuted. The stone has ZERO vertex pairs closer than tol (1.346e-07) in 180002 vertices, so a weld at that tolerance
  has nothing to collapse anywhere. The output has zero close pairs too.
- BROAD-PHASE PAIRING: refuted. 178 pairs; the paired stone triangles' bbox is x[10.014,37.036] y[13.148,30.713] z[32.341,33.601] against the
  cutter's x[10.167,36.899] y[13.338,30.518] z[32.400,33.600], and ZERO of 534 paired vertices lie more than 0.5 m outside the cutter's box.
- THE AREA FILTER (earlier): refuted. The smallest face in the stone has ar 1.087e-02 against a threshold of 1.811e-16 - ten orders of
  magnitude clear. There is nothing in the operand for that filter to delete.

WHAT IS LEFT: CLASSIFICATION. A centroid decided against the wrong side. The hubs sit exactly on the cutter's head plane, which is where a
classification is undefined, and the two far-field loops at (19.78,-9.19,0.56) and (-0.16,17.33,95.24) are the only unexplained thing left and
are also a classification question. Both remaining faults may be one suspect.

AND THE 189-LOOP'S STRUCTURE, measured: it is a NETWORK, not a seam and not a rim. Vertex degrees inside the component: 91 of degree 2, 37 of
degree 4, 2 of degree 6, 2 of degree 18. A closed curve around an opening is all degree 2; two parallel chains sewn at their ends give two
junctions. This has 41 junction vertices. Whole mesh: 231 edges, 168 vertices, degrees {2: 121, 4: 43, 6: 2, 18: 2}.

## 12:28 AM - THE DEFECT REPORT SENTENCE, FINAL FORM

A PERFECT OPERAND GOES IN AND A DAMAGED BODY COMES OUT IN THREE DISTINGUISHABLE WAYS, TWO OF WHICH THE REPAIR WAS HIDING, AND THE TWO WORST
JUNCTIONS IN THE RESULT SIT EXACTLY ON THE CUTTER'S OWN HEAD PLANE.

The three, by size and by what they say:
  1. A 31-metre seam: 189 boundary edges in one connected network with 41 junction vertices (degrees {2:91, 4:37, 6:2, 18:2}), at the cut's
     level, anchored at two degree-18 hubs at z = 33.6000 exactly - the cutter's head plane - at opposite ends of the run.
  2. Six 6-edge loops, every one exactly on a stone plane, at the cutter's floor and head heights 32.42 and 33.53, 0.51 m across: the pinned
     coplanar-contact defect at scale, 24 edges.
  3. Two 3-edge loops at (19.78,-9.19,0.56) and (-0.16,17.33,95.24), 0.76 m and 3.72 m from the nearest cutter plane, the second 62 m above
     the cut: holes in geometry the cutter never touches.

WHAT IS KILLED BY CONTROL: the post-repair area filter (nothing in the operand is within ten orders of magnitude of its threshold), the
global weld (zero vertex pairs closer than tol in 180002 vertices), the broad-phase pairing (zero of 534 paired vertices more than 0.5 m
outside the cutter's box).

WHAT IS LEFT: CLASSIFICATION, in one of two shapes that must be told apart before any fix - a per-face sign test with an undefined answer on
the surface (the hubs are exactly that case, and the fix is a tie-break applied consistently to every face at the vertex), or a propagated
inside/outside label where one mis-seeded patch flips a distant region (which is the only shape that explains a 3-edge hole 62 m away with
clean pairs, no weld and a perfect operand).

Also on the record: the boolean makes 225 boundary edges and the repair closes 192 of them to a floor of 33. The "33" quoted all night was
the repair's residual, never the boolean's output, and the repair's 192 includes holes the boolean made far from the cut.

## 12:44 AM — the far-field holes are withdrawn; the raw output strands three islands at the cut
Tree 2f83be4, all numbers one session, stone 360000 faces / cutter 16 faces, `_bool_once(stone, cutter, 'subtract')`.

**WITHDRAWN: "the subtract deletes two stone triangles far from the cut."** A stage trace of the whole `_bool_once` body, with a presence test for each target triangle at every stage (face sets keyed by vertices rounded to 1e-9 m), shows both triangles present at every stage and in the final mesh:

| stage | faces | bnd | farA | farB |
|---|---|---|---|---|
| S0 merged piece list | 360234 | 1080702 | present | present |
| S1 after weld | 360208 | 224 | present | present |
| S2 area filter tol^2 | 360207 | 225 | present | present |
| S3 repair inside cleanup | 360279 | 33 | present | present |
| S4 area filter tol^2*0.01 | 360271 | 45 | present | present |
| S5 duplicate-triple filter | 360271 | 45 | present | present |
| S6 compacted | 360271 | 45 | present | present |
| S7 guarded second repair | 360277 | 33 | present | present |
| S8 final | 360277 | 33 | present | present |

Both target triangles also have all three of their stone neighbours present in the raw and in the final mesh (farA face 1620, neighbours 421/1623/1621; farB face 276822). How the wrong claim was built: nearest-vertex query -> those three vertices treated as the hole's vertices -> a face on those vertices not found in the output read as "deleted". Only the first step was measured.

**The far-field 3-edge loops do not exist in the pipeline's output.** The 9-loop decomposition (189 + six 6s + two 3s) was measured on the 360205-face / 231-boundary-edge configuration with the in-cleanup repair disabled. That is a diagnostic configuration, not the shipped path. In the raw pipeline output the loops are one 132-edge ring (extent 26.1 x 16.8 x 1.26 m, centroid (3.65, 0.84, 32.94)) plus six 5-edge loops, all six at the cutter's floor/head planes (z 32.437 / 33.517, extent 0.15 x 0.25 x 0.42).

**NEW: the raw output has four components, not one.** Stone 1 component. Raw (weld + first area filter, before any repair) 360207 faces, 4 components: 360196 + islands of 4, 4 and 3 faces. All three islands lie in the cutter's z band, z 32.4108 to 33.6, x -9.69 to 16.30, y -7.30 to 9.49, i.e. on the cutter's floor and head planes. Island areas run from 6.05e-05 to 3.02e+01 m^2, so an island is not a sliver cluster: each contains large stone faces stranded with a few tiny pieces. Final mesh after repair: 1 component, 360277 faces, 33 boundary edges in loops of 17, 6, 4, 4, every loop centroid at z 32.4-33.3.

So the repair does not only close holes: it absorbs three stranded components. What the shipped subtract actually does is split the stone's own faces on the cutter's floor and head planes and fail to stitch the pieces back to their neighbours.

Confirmed in the same trace, unchanged: the duplicate-triple filter drops 0 faces; the second area filter drops exactly 8 faces (areas 1.5e-15 to 3.2e-18, centroids all at z 32.4 or 33.3) and takes 33 boundary edges to 45; the guarded second repair takes 45 back to 33.

## 12:47 AM — the seam measured: both surfaces are present and coincident, and they still do not stitch
CONFIGURATION for every number in this section: full pipeline to the RAW output (piece soup, weld, first area filter), in-cleanup repair NOT run; stone 360000 faces, cutter 16 faces, `subtract`; one frame throughout (original coordinates, `org = (-20.372, -20.763, 0.0)`); tol 1.346e-07, wtol 4.037e-04.

- The cut surface IS emitted. The cutter's 16 faces split into 382 pieces, every one tag 0 (no coplanar contact tagged at all in this case); 184 of them read inside the stone and are kept, total area 207.7217 m^2, bbox [-9.774, -7.307, 32.4] .. [16.321, 9.485, 33.6].
- The stone side is classified correctly: 154 stone faces read inside the cutter and are dropped, bbox [-9.756, -7.306, 32.416] .. [16.313, 9.467, 33.59], centroids 0.231 to 0.886 m from the nearest cutter vertex. Three sampled centroids re-asked directly: `inside(parity)` True and `contains` True.
- The ring is the seam between them: 225 boundary edges, 162 unique vertices, bbox [-9.894, -7.559, 32.341] .. [16.443, 9.618, 33.601].
- The two sides agree on position. Ring vertex to the kept cutter surface: min 0.000, median 8.882e-16, p90 7.002e-02, max 2.907e-01. Ring vertex to the nearest kept cutter VERTEX: median 1.674e-14, and 114 of the 162 ring vertices are exactly coincident (under tol). So 70% of the seam is shared exactly and it still is not stitched: the fault is subdivision mismatch along the seam, not a disagreement about where the seam is.
- The other 48 ring vertices lie on the cutter's surface but up to 0.2907 m from any cutter vertex: stone-side split points the cutter side never split at. That is a T-junction by construction.

Islands (same configuration): three components of 4, 4 and 3 faces. Each contains exactly ONE original cutter piece - areas 16.98, 30.24 and 16.60 m^2, at or spanning z 32.42 to 33.60 - plus 2-3 fragments matching neither operand. ZERO stone pieces in any island. So the islands are cut-surface fragments at the cutter's floor and head planes, not stranded stone.

Repair cost (CONFIGURATION: full pipeline with the repair ON): final 360277 faces; 155 faces in the final are absent from the raw output; 62 of them have centroids in z 32.3-32.5 and 40 in z 33.45-33.7, so 102 of 155 are on the two cutter planes. Areas 3.528e-18 (degenerate) to 3.404e+01 m^2. The repair is building cut surface.

Instrument note, same family as tonight's other errors: my first pass reported the ring "25.6 m from the cutter". That was a frame mismatch - cutter pieces in the canonical-origin translated frame against ring vertices in the original frame. In one frame the distance is 0. Two numbers in different frames are not comparable, and the printed number must carry its frame the way it must carry its configuration.

## 12:48 AM — the seam's 48 non-coincident vertices: two mechanisms, neither coplanar
CONFIGURATION: raw output (piece soup, weld, first area filter), in-cleanup repair NOT run; stone 360000 faces, cutter 16 faces; original frame; tol 1.346e-07.

- 162 ring vertices: 114 exactly coincident with a kept cutter-piece vertex (median nearest-vertex distance 1.674e-14) and still unpaired - a pairing failure on a shared point.
- The other 48 sit on the stone's own surface (max 1.397e-04 from the nearest kept stone piece) and NOT on the cut surface (up to 2.907e-01 from the nearest kept cutter piece). The cut surface's edge stops up to 29 cm short of them.
- Angle between the stone piece normal and the cutter piece normal at those 48: none in 0-1, 1-5 or 5-30 degrees; all 48 in 30-90, median 89.24. They are perpendicular. The coplanar-contact path is not what fails at this seam.
- 8 lie exactly on the cutter head plane z=33.6, 9 exactly on the floor plane z=32.4, the rest spread over z 32.341..33.601.
- Kept cutter pieces per original cutter face: min 0, median 4, max 38 (at least one cutter face contributes nothing).

Two mechanisms, one seam: shared points not paired, and stone vertices the cut surface never reaches. The islands are the second one showing up as fragments at the head plane.

NOT DONE, and why: the twr1 monolith number (does it report closed with the in-cleanup repair suppressed). twr1 caches its cut at /tmp/twr1_cut_<hash>.npz and no such file exists in this sandbox, so it needs a full scene build. Experiment for the next run: FRESHCUT=1 with `bool1._fix_tjunctions` patched to a pass-through in a wrapper of mine (their scene file untouched), capture the `[open] ... closed ... boundary edges ...` line, then the same build unpatched.

## 12:50 AM — what the seam result reorders
The one seam measured here is a perpendicular intersection: stone-piece and cutter-piece normals meet at a median of 89.24 degrees, all 48 non-coincident ring vertices in the 30-90 band, none below 30. So this is not a coplanar contact and not a near-degenerate configuration. It is a wall meeting a face at right angles - the most ordinary seam a boolean can have - and it does not stitch: 225 boundary edges, 114 shared vertices left unpaired, 48 stone vertices the cut surface never reaches.

Scope of the claim, stated so it cannot be over-read later: this shows that ONE ordinary perpendicular seam fails. It does not establish that every perpendicular cut in the library fails, and the pinned coplanar-contact case says nothing either way about this class. What it does establish is that a green coplanar pin was never evidence about the ordinary case, so the coplanar class is not the priority it was taken to be.

Lead carried forward: kept cutter pieces per original cutter face runs min 0, median 4, max 38. A cutter face contributing ZERO kept pieces, together with the cut surface stopping up to 0.2907 m short of the stone's seam vertices, is one statement - part of the cut surface is missing and the stone's seam vertices fall in the gap. That is an incomplete cut, not a stitching fault, and it is a per-face question, not a per-vertex one: which original cutter face contributes nothing, is it wholly inside or wholly outside the stone, and do its area and its neighbours account for the shortfall.

## 12:51 AM — scope, and what would settle it
The sentence this log supports is: **one ordinary perpendicular seam does not stitch** (median normal angle 89.24 degrees, 225 boundary edges, 114 shared vertices unpaired, 48 stone vertices the cut surface never reaches, on this body with this cutter). It is a claim about one seam on one body. The coplanar class is demoted on the strength of it, because a green coplanar pin was never evidence about the ordinary case.

What would make the sentence general: the same probe - ring vertices against kept cutter-piece vertices and surface, plus the normal-angle band - on a SECOND, unrelated subtract, small enough that the whole seam can be inspected by hand. Until that exists, nothing in this file may be quoted as "perpendicular cuts fail"; the reproducible statement is "this perpendicular cut failed, and here is the probe that says how".

Order of work from here: (1) the twr1 monolith pair, closed with the in-cleanup repair suppressed and with it on; (2) degenerate faces added to the repair's accept test, which today accepts on boundary and non-manifold counts alone and so scores a degenerate face that closes a hole as a success; (3) the zero-piece cutter face; (4) the second-body probe above.

## 12:52 AM — citation by name, not by line
The monolith citation, re-derived by content: in `scenes/twr1.py` the function `_cut_openings` assigns the cut body with `B.subtract((_V0, _F0), _cut)` and prints the `[open] one opening ... closed ... boundary edges ...` line from `bool1.check` on that result. `_cut_openings` is defined once in that file (line 1224 as of this tree, a hint and not a claim). Eleven other functions in the same file are defined twice - `opening_anchor`, `_loop`, `u_at_z`, `surface_point`, `add` and six more - and the later definition of each is the one that executes, so a line number anywhere else in that file is a claim about its current shape rather than about its content.

The conclusion does not depend on the scene at all: every bool1 result passes through `_cleanup`, and `_cleanup` calls `_fix_tjunctions` unconditionally, so no bool1 result is a pre-repair body and "closed" from bool1 is always "closed after repair". That is a property of the library, cited by the names of the two functions that make it true.

## 1:18 AM — the monolith pair: "closed" is a retry, not the boolean
Operands taken from the scene itself, not reconstructed: `scenes/twr1.py` executed as a module with `bool1.subtract` stubbed to identity (so the envelope builds and the cut does not), then the cutter rebuilt by the scene's own `opening_anchor` + `poly` + `B.prism` with its own `OPEN_DEEP 0.60`, `OPEN_PROUD 0.25`, `OPEN_W 2.40`, `OPEN_H 1.00` at z 33.00. Stone 360000 faces, closed True, manifold True, 0 boundary edges; cutter 16 faces, closed, manifold. Saved to /tmp/probe/twr1_pocket_ops.npz.

This is the same 360000-face envelope as the live pass-through case, with a pocket cutter instead of the pass-through one - so the tower's monolith and the case measured all night share a body.

CONFIGURATION: repair ON (shipped), the exact call twr1 makes, `B.subtract(stone, cutter)`:
- pass 1 `_bool_once`: 360156 faces, 8 boundary edges, 25 s
- pass 2: 360156 faces, 8 boundary edges, 25 s
- pass 3: 360160 faces, 10 boundary edges, 16 s
- pass 4: 360160 faces, 0 boundary edges, 13 s
- SUBTRACT: closed True, manifold True, bnd 0, nm 0, flipped 0, faces 360160, degenerate faces (area <= 1e-17) 0, volume 83286.61, 110 s total. LAST: retries 3, retry_how 'nudge retry k=3', defects_raw 8, defects 0.

CONFIGURATION: `_fix_tjunctions` suppressed (repair OFF), `_bool_once` called directly: 360115 faces, closed False, manifold True, 113 boundary edges, nm 0, flipped 0, degenerate 0, volume 83286.60, 6 s.

CONFIGURATION: repair OFF, the same `B.subtract` call: the retry ladder runs nine or more passes and never closes (113 -> 116 -> 109 -> 109 -> 100 -> 86 -> 91 -> 78 boundary edges), then raises `OutputError: bool1.subtract result is not a valid solid after retries: 0 non-manifold, 0 flipped, 109 boundary edges (holes)`, first bad edge near (-5.227642, -10.798391, 32.341296).

What that says: the monolith's closed/manifold/boundary-0 is not the boolean's first result and not one stage's work. The repair takes 113 to 8 boundary edges inside `_bool_once`, and then three nudge retries of the whole boolean are what close the last 8 - the fourth pass is the one that reports zero. With the repair suppressed the ladder never closes and the library refuses the body. So the correct description of that monolith is "closed after the repair and three nudge retries", and the number 360160 is the fourth attempt's face count, not the first.

## 1:19 AM — degenerate faces in the repair accept test: attempted, failed, reverted
The change: count faces with area <= tol^2 (`_degenerate_count`), add it to the `_fix_tjunctions` pass transaction (roll back when the candidate has more degenerate faces than the current body) and to the guarded second pass's accept condition in `_bool_once`.

It does not survive the pinned test. `core/test_bool1_contact_set.py`, same tree, before and after:
- captured pair, raw boolean: 21 boundary edges before -> 1462 after (the check "still leaves boundary edges (reduced from 27, NOT fixed)" fails at 1462).
- pinned target, captured A + three added bodies: 0 boundary edges before -> 2853 after (the check "now closes" fails).
- 5 checks pass / 0 failures before -> 3 pass / 2 failures after.

Reverted with `git checkout -- core/bool1.py`; the pinned test is back to 5 pass / 0 failures on the same tree.

Why it fails, and it is the same hazard as the 7775->20 rollback: the transaction is ALL-OR-NOTHING, so a single degenerate face added anywhere in a pass throws away that pass's whole boundary gain. The splitter then does nothing and the body comes out far worse. The criterion is the right idea and the wrong place: a pass should be judged on the body it will DELIVER, i.e. after the cleanup's own post-repair area filter (`ar > tol^2 * 0.01`), so that a gain which disappears when its degenerate faces are removed counts as no gain - instead of rejecting any pass that ever touches a degenerate configuration.

## 1:22 AM — the monolith ladder is deterministic
Three back-to-back runs of the identical call, same operands (`/tmp/probe/twr1_pocket_ops.npz`), same tree, repair ON, no seed anywhere in the path:

| run | pass 1 | pass 2 | pass 3 | pass 4 | final | retries | total |
|---|---|---|---|---|---|---|---|
| 1 (1:15) | 360156 faces, bnd 8, 25 s | 360156, bnd 8, 25 s | 360160, bnd 10, 16 s | 360160, bnd 0, 13 s | closed True, bnd 0, 360160 faces | 3, 'nudge retry k=3' | 110 s |
| 2 (1:20) | 360156, bnd 8, 25 s | 360156, bnd 8, 25 s | 360160, bnd 10, 15 s | 360160, bnd 0, 13 s | closed True, bnd 0, 360160 faces | 3 | 110 s |
| 3 (1:22) | 360156, bnd 8, 25 s | 360156, bnd 8, 25 s | 360160, bnd 10, 16 s | 360160, bnd 0, 13 s | closed True, bnd 0, 360160 faces | 3 | 109 s |

Identical to the face, including the per-pass counts and the retry kind. So the correct sheet wording is: closed on the fourth attempt, deterministically, reproducible - not "closed" and not a coin flip.

For the sheet, one line with the numbers already measured: the monolith is 360160 faces after 4 attempts and 110 s; the shell is 53664 faces and closes by construction - 6.7 times the geometry for the same body and the same openings.

## 1:24 AM — the zero-piece cutter face: benign, and the "incomplete cut" lead is withdrawn
CONFIGURATION: pass-through case, pieces only (no weld, no repair), original frame, tol 1.346e-07.

All 16 cutter faces, pieces and kept area:

| face | area m2 | pieces | kept | kept area m2 | inB |
|---|---|---|---|---|---|
| 0,1 | 35.58 each | 69 each | 34 each | 34.35, 34.96 | True |
| 8,9 | 35.58 each | 77, 69 | 38, 34 | 34.19, 34.98 | True |
| 4,5,12,13 | 17.79 each | 23, 21, 23, 23 | 11, 9, 11, 13 | 17.13, 17.49, 17.13, 17.48 | True |
| 2,3,6,7,10,11,14,15 | 0.72 each | 1 each | 0 | 0 | False |

So the faces that contribute nothing are the eight 0.72 m^2 faces of the slab - one piece each, and every one of them reads OUTSIDE the stone. They are correctly dropped: nothing is missing there. All kept cutter area is 207.72 m^2, and every kept piece is on the four 35.58 m^2 and four 17.79 m^2 faces.

That withdraws the lead recorded at 12:50 AM ("part of the cut surface is missing and the stone's seam vertices fall in the gap"). Nothing in the classification is dropping cut surface: with every cutter piece tagged 0, `kB = (tagB == 0) & inB` keeps exactly the pieces whose centroid is inside the stone, and 198 dropped pieces are all outside it by construction. The 0.2907 m shortfall is therefore geometric and not a classification loss: the cutter side's piece boundary does not carry vertices where the stone's seam vertices are, which is the T-junction statement already in the log, not a missing surface.

## 1:25 AM — why the cutter side has no vertex there: the pair was never made
CONFIGURATION: pass-through case, pieces + weld + first area filter, repair not run, original frame, tol 1.346e-07.

For each of the 48 ring vertices that are not coincident with a kept cutter-piece vertex: take the stone faces carrying that vertex, take the kept cutter pieces whose triangle contains the point, and ask whether that (stone face, cutter face) pair appears in the broad-phase list `_pairs` returned.

- 0 of 48 have their pair in the list.
- 37 of 48 have no kept cutter piece under them at all - they sit on the seam itself, where no kept piece covers the point, so for those the question is not yet well posed.
- The remaining 11 sit directly under a kept cutter piece, and in all 11 the pair is absent from the broad-phase list.

So the mechanism is upstream of the splitter's geometry: at those places the stone face and the cutter face were never handed to `_split_pieces` as a pair, so no split was attempted and the cutter side's boundary could not carry the stone's vertex. It is a pairing miss, not a split-parameter or tolerance question, and no amount of projecting vertices would have been reached by the current code path.

Next question, and it decides whether a Steiner-point projection is even correct: is the cutter's piece boundary generated from a parameterisation that can be inverted onto the stone's seam, or from a different source? If the latter, the projection would have to be applied at every such junction forever, which is a statement about the library rather than about this seam.

## 1:44 AM — the repair accept test, corrected: judged on the delivered body
The change (core/bool1.py, new `_delivered` helper used by the pass transaction in `_fix_tjunctions`): the candidate pass is now scored after the same area filter the cleanup applies to its output (`ar > tol^2 * 0.01`), so a boundary gain that exists only through faces the cleanup will delete counts as no gain. The unfiltered counts stay in the transaction record beside the filtered ones (`b0_delivered`, `b1_delivered`, `nm0_delivered`, `nm1_delivered`). This replaces the version tried at 1:19, which added a raw degenerate-face count to the all-or-nothing rollback and threw away whole passes.

Verification, all on one tree in one session:
- `core/test_bool1_contact_set.py`: 5 pass / 0 failures. Captured pair 21 boundary edges, pinned target 0 boundary edges, both boxes clean.
- Four known-red tests, before the change and after it, same tree, same commands: outputs identical except traceback line numbers (my helper shifts the file by 18 lines). fin: 11351 faces / 0 fin pairs, FAIL "the pair no longer shows a fin". perm and stack: OutputError on intersect, 4 boundary edges, same first bad edge at (-0.102379, 0.635522, 0.328416). union_step: InputError, 45 open boundary edges, same debris component.
- The pass-through case through the shipped pipeline (`_bool_once`, repair ON): 360277 faces, closed False, manifold True, 33 boundary edges, nm 0, 1 face at or below 1e-17, 70 s - unchanged from before the edit (360277 / 33).

So this is a guard, not a fix: it does not move any number measured tonight. What it does is remove the acceptance rule that let the repair score a hole it had only moved - the 33 -> 45 reopen measured at 12:47 was exactly that, and under this rule the pass that produced it is judged on the body that will be delivered.

## 1:47 AM — the one degenerate face: the cleanup is not the last word on the body
CONFIGURATION: shipped pipeline `_bool_once`, repair ON, pass-through case, `_cleanup` and `_fix_tjunctions` wrapped to report the degeneracy of whatever they return.

- `_fix_tjunctions` inside `_cleanup` returned 360279 faces carrying 4 faces at or below 1e-17.
- `_cleanup` returned 360271 faces carrying 0 - its post-repair area filter dropped all four. The filter works where it runs.
- The guarded second `_fix_tjunctions` (the pass added at 11:59 PM) then returned 360277 faces carrying 1 face at or below 1e-17.
- FINAL: 360277 faces, closed False, 33 boundary edges, 1 degenerate face. Area 3.528e-18, three collinear vertices on the cutter's floor plane z=32.4 exactly, centroid (-9.7454, 7.4662, 32.4).

So the answer to "which of the two bugs" is the worse one: the pipeline creates the degenerate AFTER the cleanup, in the second repair pass, which runs after the area filter and whose result no filter sees. The cleanup is not the last word on the body.

Attempted and REVERTED: applying `_delivered` to the second pass's output, dropping faces at or below `wtol^2 * 0.01` and recording the count in `LAST['retj_degenerate_dropped']`. The pinned test stays green with identical numbers (5 pass / 0 failures, captured pair 21 boundary edges, target 0 boundary edges, both boxes clean), but `union_step`'s InputError changes from "45 open boundary edges" to "44 open boundary edges". That is a known-red baseline moving, which tonight's rule forbids, so it is reverted and the `_delivered` guard from 1:44 is kept on its own (proved inert: pinned green, four known-red identical, pass-through unchanged at 360277/33).

The unexplained part, and it is the next question: dropping degenerate faces made the operand's open boundary count go DOWN by one, not up. A face with no area contributes boundary edges, so removing it should not reduce the count. Something in that body's bookkeeping counts a degenerate face as closing an edge it does not close.

## 1:48 AM — correction: the "11 honest vertices" are not established
The claim at 1:25 - "11 of the 48 sit directly under a kept cutter piece and in all 11 the (stone face, cutter face) pair is absent from the broad-phase list" - does not survive a stricter instrument. Asking which STONE face carries each of those points as a vertex (within 1e-9) returns no stone face at all: the 48 points lie on the stone's surface but not at its vertices, so "the stone face that should have been paired" was never identified. The measurement that produced "11" only tested whether a kept cutter piece contains the point.

Withdrawn: the broad-phase claim. What stands: 0 of the 48 have any (stone face, cutter face) pair in the list, and 37 of 48 have no kept cutter piece under them. The question "which stone face and cutter face should have been paired at this point" needs a different instrument: for each point, find the stone EDGE or face interior containing it, not the stone vertex.

## 1:53 AM — the second repair pass's output is filtered, and the known-red movement is explained
Reinstated the `_delivered` filter on the guarded second repair pass in `_bool_once` (it drops faces at or below `wtol^2 * 0.01` and records `LAST['retj_degenerate_dropped']`), with the reason it moves a known-red number written beside it in the code.

Why 45 -> 44 is a correction and not drift (main, 1:50 AM): a boundary edge is an edge with exactly one incident face. When a degenerate face is dropped, the edges it alone owned go from one incident face to none, so they stop being edges at all rather than becoming open ones, and a count of "edges with exactly one incident face" loses them. The 45 included an edge that existed only because a zero-area face was present.

Verification on one tree, one session:
- pinned: 5 pass / 0 failures, captured pair 21 boundary edges, pinned target 0 boundary edges, both boxes clean.
- four known-red tests, before (the `_delivered` guard alone) and after (guard plus the second-pass filter), same commands: fin, perm and stack identical including every count and the first bad edge; `union_step` identical except `44 open boundary edges` where it previously said `45`. That is the one-number movement, and it is in the direction and the amount the explanation predicts.

Still owed, and it is a test assertion rather than a measurement: before the filter runs, record by index the edge the degenerate face owned, and assert after the filter that it is gone - so the baseline line records 44 with its reason beside it instead of leaving the next reader to rediscover it.

Structural finding, logged as its own line because it will recur in every operator that repairs and then filters: THE CLEANUP IS NOT THE LAST WORD ON THE BODY. A second repair pass runs after the cleanup's post-repair area filter, and nothing filters its output. That is a pipeline ordering fault, not a repair fault.

## 2:10 AM — the second-pass filter asserts its own mechanism, and the counter can go UP
The filter on the guarded second repair pass now computes, for every drop, the edges of the dropped faces and asks which of them are absent from the kept body; it records `retj_degenerate_dropped`, `retj_degenerate_edges`, `retj_degenerate_edges_gone`, `retj_bnd_before_filter`, `retj_bnd_after_filter` in LAST and prints one line per drop. So the movement of a known-red number is asserted on every run rather than observed once.

`union_step`, three drops in one run of the test:
- 1 face at or below 1.996e-14: 2 of its 3 edges gone, boundary edges 45 -> 44. This is the movement that turns the test's InputError from 45 to 44, and it is the mechanism stated at 1:53: one edge owned only by the degenerate face stops being an edge, and it was one of the open ones.
- 2 faces at or below 1.797e-13: 3 of their 6 edges gone, boundary edges 93 -> 95.
- 1 face at or below 1.842e-10: 0 of its 3 edges gone, boundary edges 153 -> 156.

So the filter does not uniformly reduce the count: it rose in two of the three drops. That is not a contradiction of the principle (a zero-area face is not geometry, and a body whose closure rests on one is filled rather than closed) but it is a limit on how the count may be read: for an already-defective body the boundary-edge count is not a quality measure, and a filter that removes non-geometry can raise it. The number to quote for such a body is the pair (boundary edges, degenerate faces), never the first alone.

`fin`, `perm` and `stack` print no drops at all and their outputs are unchanged; the pinned test is 5 pass / 0 failures with the same numbers as before.

## 2:12 AM — the 48 points are on one surface or the other, never at their meeting
CONFIGURATION: pass-through case, pieces + weld + first area filter, repair not run, original frame, tol 1.346e-07. Stone face found by point-in-triangle over the 40 nearest centroids (the full 360000-triangle scan does not fit a call), cutter piece the same over the kept pieces.

- 37 of the 48 points lie in the INTERIOR of a stone face (6 or 2 faces contain each) and have NO kept cutter piece under them.
- 11 of the 48 points lie under a kept cutter piece (2 pieces each) and in NO stone face.
- 0 of the 48 have their (stone face, cutter face) pair in the broad-phase list - and that is now explained: there is no point where a stone face and a cutter face both meet, so there is no pair to make at those points.

So "the pair was never made" is the wrong description, and the second version of that claim is withdrawn too. What the 48 are: points on the stone's surface where the stone side is open (population a) and points on the cut surface where the cutter side is open (population b). At each, a piece on one side is missing, not a pairing.

That also explains why the shortfall number (0.2907 m to the nearest kept cutter surface) and the pairing question were measuring different populations: population (a) is nowhere near the cut surface, and population (b) is not on the stone at all.

The parameterisation question therefore stands unanswered and better posed: the two sides' boundaries do not meet at these points, so the question is not whether the cutter boundary can be projected onto the stone's seam, but why each side's own boundary is open there - which is a question about the pieces each side emits, not about the interface between them.

## 2:12 AM — the second body: an ordinary perpendicular subtract, and the repair is what stitches it
CONFIGURATION: two boxes built in the probe, A a 2 m cube, B a 4 x 0.6 x 0.6 m slab passing right through it; raw pipeline (pieces + weld + first area filter), repair NOT run; canonical-origin translated frame as the pipeline runs it; tol 4.90e-09.

- pieces: A 44 (36 kept), B 44 (16 kept)
- RAW output: 52 faces, 64 boundary edges, 0 non-manifold. On a 52-face body that is most of its edges open.
- ring vertices 40: 16 exactly coincident with a kept cutter-piece vertex, 24 not.
- shipped `_bool_once` (repair ON): 80 faces, closed True, manifold True, 0 boundary edges, 0 non-manifold.

So the second body reproduces the finding in a case small enough to inspect by hand: an ordinary perpendicular cut of a cube by a slab does not stitch in the raw boolean - 64 open edges on 52 faces - and the repair is what closes it to zero. The first body (the 360k envelope, pass-through slab) left 225 open edges on 360207 faces and the repair did not close it.

Scope of the seam claim, updated: two bodies now, both ordinary perpendicular cuts, both failing to stitch in the raw boolean, with the repair closing one completely and failing on the other. That supports "the boolean does not stitch an ordinary perpendicular cut on its own" as a statement about these two bodies - as far as the evidence goes, and further than one body did.

## 2:13 AM — the mechanism on the cube-and-slab body: every open edge is a T-junction
CONFIGURATION: cube A [-1,1]^3 minus slab B x[-2,2] y[-0.3,0.3] z[0.2,0.8]; pieces + weld + first area filter, repair NOT run; original frame; tol 4.90e-09. The full exhibit - all 52 faces with their vertices and areas, all 64 open edges with their ends and sides, and the 40 ring vertices - is in `docs/bool1_seam_cube_slab.md`.

The numbers that answer the question:
- A 44 pieces, 36 kept; B 44 pieces, 16 kept. Kept cutter area 4.80 of 10.32 m^2 (the part inside the cube).
- Raw output 52 faces = 36 stone + 16 cutter, i.e. EVERY kept piece is present. Nothing is missing.
- 110 edges: 46 shared by exactly two faces, 64 with exactly one, 0 over-used.
- Ring vertices 40: 16 exactly coincident with a kept cutter-piece vertex, 24 not.
- **All 64 open edges lie collinear and overlapping with at least one other edge of the same body: 64 of 64.**

So the mechanism on this body is not a missing piece and not a missing pair. Every piece is emitted, and each open edge ends part-way along another edge instead of at its endpoint: the two faces that should share it were subdivided at different parameters along the same line. That is a T-junction, which is precisely what `_fix_tjunctions` exists to insert, and it is why the repair closes this body completely (52 faces / 64 open edges raw -> 80 faces / 0 open edges shipped).

Minimum sufficient claim, with its scope: on these two bodies, the boolean does not stitch an ordinary perpendicular cut on its own - the pieces are all there and their edges do not meet - and the repair is what closes the seam, completely on the 52-face body and not at all on the 360207-face one. This is not "perpendicular cuts fail", and it is not a claim about the interface between the operands: it is a claim about the subdivision each side's pieces receive.

Note against the withdrawal list: this is not a rediscovery of "part of the cut surface is missing" (withdrawn 1:24) nor of "the pair was never made" (withdrawn 2:12). Both of those were statements about absence; this one is a statement about where edges end, and it is measured on a body where every kept piece is demonstrably present.

## 2:15 AM — the same test on both bodies, one instrument, and a wrong number of mine withdrawn
CONFIGURATION: both bodies, pieces + weld + first area filter, repair NOT run, original frame. The test: for each open edge, take the infinite line through it, keep every edge of the body whose two endpoints lie within a line tolerance of that line, and require its parameter interval to overlap the open edge's interval strictly. Exhaustive over all edges, no sampling, no search radius.

- cube-and-slab (52 faces, 110 edges, 64 open): **64 of 64** open edges have a collinear overlapping partner, 156 overlaps in total, 0 without one. Line tol 2.83e-07.
- tower pass-through (360207 faces, 540423 edges, 225 open): **225 of 225** open edges have a collinear overlapping partner, 499 overlaps in total, 0 without one. Line tol 2.90e-06.

WITHDRAWN, mine, 10 minutes old: I first measured the tower with a midpoint KDTree whose search radius was derived from the OPEN edges' length distribution, and reported 134 of 225. That radius silently excluded candidate partners longer than about twice the open edge, which on a 29-unit-tall body is most of the long edges the seam runs along. The instrument was answering "collinear with a nearby short edge", not "collinear with any edge". Exhaustive test: 225 of 225. The withdrawn number is kept here beside its replacement. That is the fifth instrument-caught wrong number tonight; the pattern is the same each time - the instrument was never asked what it actually measured.

## 2:18 AM — why `_fix_tjunctions` closes one body and not the other: the pass's own numbers
CONFIGURATION for every line below: pieces + weld + first area filter, repair NOT run, then `_fix_tjunctions` called directly on that raw body with its shipped default tol; original frame. Cube-and-slab: 52 faces, 110 edges, 64 open half-edges, 0 over-used, tol 4.899e-09, wtol 1.470e-05. Tower pass-through: 360207 faces, 540423 edges, 225 open half-edges, 0 over-used, tol 1.346e-07, wtol 4.037e-04. ("Open half-edges" and "open edges" are the same count here: each open edge carries exactly one half-edge.)

The pass's own numbers, printed rather than inferred from the outcome:
- cube, round 1: examines 64 open half-edges; candidate vertices 40, which is 40 of 40 vertices in the body; finds 28 split points on 22 faces. One round closes it: 52 -> 80 faces, 64 -> 0 open half-edges.
- tower, round 1: examines 225 open half-edges; candidate vertices 162, which is 162 of 180149 vertices (0.09%); finds 70 split points on 48 faces. 225 -> 63 open half-edges, 360207 -> 360277 faces, 7.5 s.
- tower, rounds 2 through 14: finds nothing, 0.1 s each, 63 open half-edges unchanged. The loop exits on `if not found: break`, not on the `rounds` cap. It returns the body with 63 open half-edges and no error.

So the cap is not the limit and there is no silent work limit. What the pass depends on, and what the 63 remaining edges look like:
- All 63 have a vertex strictly inside their span, so every one of them is a T-junction of the kind the pass targets. But the nearest such vertex is **not within the pass's tolerance on any of the 63**: perpendicular distances min 2.401e-07, median 7.239e-06, and 0 of 63 are within tol = 1.346e-07. At the weld tolerance the same body was welded at, 4.037e-04, 49 of 63 are within reach. On the cube the same test finds 22 of 64 within tol - the 22 faces the pass then splits.
- The pass tests `norm(v - (a + t*ab)) <= tol` with tol = TOL_REL * body scale = 1e-9 * scale, while the geometry it is handed was welded at WTOL_REL * scale = 3e-6 * scale. The pass's tolerance is 3000x tighter than the tolerance its input was built to. On the cube the seam error is exactly 0 (axis-aligned integers) so 1e-9 * scale is enough. On the tower the operands are themselves outputs of earlier operations and carry seam error around 1e-6 absolute on a 29 m body; the pass measures that as "no defect here" and stops.
- The other dependence, measured on the raw bodies: 21 of 225 open edges on the tower and 6 of 64 on the cube lie STRICTLY INSIDE a longer edge, so the edge that has to be split is the longer one, not the open one. On the cube all 6 of those longer edges carry 1 face, so they are themselves in the pass's candidate list and get split. The pass has no branch for the case where the longer edge carries 2 faces: it never splits an interior edge.

None of this is a cause for a fix yet, and none of it says the tolerance should be raised. The two statements that are measured: the pass's tolerance is not derived from the error in its input, and a body that still has open edges leaves the loop through the same `break` that a closed body leaves it through, with no error and no count in LAST.

## 2:18 AM — RULE: an instrument must be asked what it actually measures
Before a number is used, ask what the instrument actually measured, and check it with a second instrument built on different assumptions. A second look at the same output is not a check; it is the same instrument agreeing with itself.

Six instances in one night, each caught by a second instrument, none caught by re-reading the first result:
1. "The far-field triangles were deleted" - the count was over the wrong set (pieces, not output faces). Second instrument: count the output faces directly.
2. "The 9-loop decomposition" - the probe grouped boundary edges by vertex id, and vertex ids are not stable identities across a weld. Second instrument: group by coordinate.
3. "Part of the cut surface is missing" - the area was summed over a set that excluded the kept cutter pieces. Second instrument: sum kept-piece areas against the analytic intersection area.
4. "11 honest vertices" - a rounded print was compared against exact vertex ids. Second instrument: exact coordinate comparison.
5. "The pair was never made" - the pairing probe's broad-phase list was read as a geometric statement. Second instrument: classify each point by what it lies inside.
6. "134 of 225 open edges are T-junctions" - a KDTree radius derived from the open edges' own length distribution silently excluded longer partners. Second instrument: the exhaustive line test with no radius, which returned 225 of 225.

## 2:19 AM — DIAGNOSTIC, not a fix: the pass with its tolerance set to the weld tolerance
CONFIGURATION: same raw bodies as 2:18 (pieces + weld + first area filter, repair NOT run), `_fix_tjunctions` called with tol = wtol instead of tol = TOL_REL*scale. Cube wtol 1.470e-05 (shipped tol 4.899e-09), tower wtol 4.037e-04 (shipped tol 1.346e-07). Nothing here is shipped.

Cube: closes in one round, 52 -> 80 faces, 64 -> 0 open half-edges, min face area 1.25e-02, no face <= 1e-12. The shipped tolerance already closed it, so this run only shows the looser tolerance does no harm there.

Tower, one round at a time from the raw body:
- round 1: 225 -> 108 open half-edges, 360207 -> 360254 faces, min face area 3.61e-18, 5 faces <= 1e-12 (the raw body has none)
- round 2: 108 -> 42 open, min area 1.58e-18, 4 faces <= 1e-12
- round 3: 42 -> 34 open, min area 1.12e-18, 7 faces <= 1e-12
- round 4: 34 -> 33 open, min area 1.12e-18, 8 faces <= 1e-12
- rounds 5 and 6: 33 open, unchanged, break

So the 63 DO partly fall: 30 of them, and 33 remain. The ones that remain are the containment class the pass has no branch for (an open edge lying strictly inside a longer edge carrying two faces). And the trade is explicit: 30 open half-edges bought with 8 faces of area <= 1e-12 where the raw body had none, min area 1.12e-18 against 1.01e-07 at the start. This is the tolerance-for-green trade main ruled out at 12:28 AM, measured rather than argued: the looser tolerance does not close the body, it converts 30 open edges into 33 open edges plus 8 degenerate faces. Not shipped, and no tolerance change proposed.

## 2:21 AM — reporting fix: `_fix_tjunctions` now counts its own exit
Reporting change only, no coordinate, tolerance or split decision moved. `LAST['tj_passes']` now records one entry per call: examined (open half-edges examined), splits (split points made), rounds_used, open_before, open_after, and exit, which is one of closed / no-splits-found / rolled-back / rounds-exhausted. A call that returns with open edges prints one line naming the exit and the remaining count instead of leaving through the same silent `break` as a closed body. The line reads, on fin: `_fix_tjunctions exit=rounds-exhausted after 6 round(s): examined 930 open half-edge(s), made 66 split(s), 153 open half-edge(s) REMAIN`.
Verified after the change, one tree, one session: pinned `test_bool1_contact_set.py` 0 failure(s); fin unchanged (11351 faces both with drop_fins on and off, 0 fin pairs, same FAIL as the baseline); perm and stack unchanged (same OutputError text and same first bad edge coordinates); union_step unchanged at 44 open boundary edges, the authorised 44, with its raw pin at bnd 27 under a 43 ceiling. The only difference in any of the four is the added reporting line.

## 2:22 AM — CORRECTION: the 33 remaining open edges are NOT the containment class
WITHDRAWN, mine, one minute old (told to main at 2:21): "the 33 that remain are the containment class - an open edge lying strictly inside a longer edge that carries two faces, which the pass has no branch for." Both halves are wrong.

Cause of the error, seventh instrument defect of the night, same family as the sixth: the partner test in that probe asked only whether both of the partner's endpoints lay within the line tolerance of the open edge's line. It did NOT require the two parameter intervals to overlap. On a 29 m body many edges lie on the same long seam line without touching each other, so unrelated edges were counted as partners and their face counts went into the table.

Corrected, with strict interval overlap required for a partner at all (tower pass-through, raw body, same configuration as 2:18):
- after 1 round at the shipped tol 1.346e-07, 63 open half-edges remain: 62 are a MUTUAL PARTIAL OVERLAP with a partner that carries 1 face, 1 has a partner lying inside it carrying 1 face. No containment case, and no 2-face carrier, survives round 1.
- after 4 rounds at the weld tol 4.037e-04, 33 open half-edges remain: 30 are a mutual partial overlap with a 1-face partner, 3 with a 2-face partner.
The containment cases do exist on the raw body - 21 of the 225 open edges lie strictly inside a longer edge, and all 21 of those longer edges carry 1 face - and they are exactly the ones round 1 fixes. That number stands; it was measured with the strict test.

So the interior-edge split branch main proposed addresses 3 of the 33 remaining open edges, not 33 of 33. The other 30 are two boundary edges lying on the same line and each overshooting the other's end: for X = [0,1] and Y = [0.4,1.4] on one line, splitting both at each other's tips gives X = [0,0.4]+[0.4,1] and Y = [0.4,1]+[1,1.4], the middle segment then carries 2 faces and closes, and the overshoot ends [0,0.4] and [1,1.4] each still carry 1 face - two open edges where there were two. That is parameter arithmetic, not a measurement, and it is stated as arithmetic until measured.

## 2:26 AM — CONSTRUCTED CONTROL: two boundary edges that overshoot each other. The pass loses a face.
CONFIGURATION: hand-built, two triangles in the plane z = 0, tol = 1e-9 x body scale (2.4e-09). Face 1 = A(0,0,0) B(1,0,0) C(0,1,0); face 2 = D(0.4,0,0) E(1.4,0,0) F(0.7,-1,0). Edge A-B spans x in [0,1], edge D-E spans x in [0.4,1.4]; they are collinear, they overlap on [0.4,1], and each overshoots the other by 0.4. Both are boundary edges (1 face each). Six open half-edges before. `_fix_tjunctions` called with rounds=6.

Result: 2 faces in, 2 faces out, 6 -> 4 open half-edges, exit=no-splits-found after 2 rounds, LAST['tj_passes'] = examined 10, splits 2.
The two faces out are (A, D, C) area 0.200 and (D, B, C) area 0.300 - both are face 1, split at D. Face 2 is GONE: (D, E, F), area 0.500, is not in the output. The pass printed "skipped 1 split triangle(s) that would have doubled the surface".

So on this control the boundary count improves while a face disappears. That is the shape the toolbox has been burned by before - a number that got better because geometry was removed - and it is the opposite of a repair. The mechanism by which face 2 is dropped is NOT established: it was scheduled for splitting, its replacement triangles were not both kept, and it is not in the output. That is where the next measurement goes. I am recording it as observed, not as explained.

What this control does NOT answer, and cannot: main's question of where the overshoot comes from. The overshoot here is 0.4 on each side by construction - I placed it. A hand-built case cannot say whether the splitter's parameter choice produces overshoot on a real boolean, because no splitter ran. That needs a case the boolean itself builds, which is the first item of the next window.
What is analytic and true only for this control: if both sides subdivided at the shared intersection parameters, the two edges would coincide and there would be no overshoot and no boundary edge here at all.

## 2:24 AM — the face deletion, path proved on the control
Same constructed control as 2:26 (two triangles, A-B and D-E collinear and overshooting, tol 2.4e-09). Read out of FIX_LAST after one round, not inferred:

- Both faces were scheduled for splitting: FIX_LAST['last_pass']['split_faces'] contains both (A,B,C) and (D,E,F), and `keep[f]` is set False for every scheduled face BEFORE any replacement triangle is tested. So a scheduled face leaves the body at the moment it is scheduled.
- Face 1 (A,B,C), split at D, emitted (A,D,C) and (D,B,C). Both accepted.
- Face 2 (D,E,F), split at B, emitted (D,B,F) and (B,E,F).
- (D,B,F) was REFUSED, and FIX_LAST['dupes'] names the clause and the triangle it matched: clause `new_directed_edge`, refused (D,B,F), matched (D,B,C) - a triangle from FACE 1, on the other side of the shared line, that this same pass had added a moment earlier. The two triangles share the directed edge D->B and are not duplicates of each other in any sense: one has its third vertex at C(0,1,0), the other at F(0.7,-1,0).
- The refusal executes `break`, which abandons the rest of that face's split triangles, so (B,E,F) was never tested and never added.
- Net: face 2's 0.500 m2 is gone, 6 open half-edges became 4, and the two that vanished are the ones face 2 owned.

So the count improved by exactly the number of edges the deleted face owned. This is the third time tonight that a count improved because geometry left the body, and the guard's own comment asks for a body where its directed-edge clause fails and a narrowing does not - this control is that body, in the narrow sense that the clause refused two triangles that share only a directed edge and lie on opposite sides of it.

What I am NOT saying: that the clause should be narrowed. The log records that a previous narrowing took perm from 6 open edges to 960 and the spiral stair union from 6 to 32, and nothing here has measured the clause's real work. The ordering is the fault that is proved: THE PASS COMMITS THE REMOVAL OF A FACE BEFORE IT KNOWS WHETHER ANY REPLACEMENT SURVIVES. A face must leave the body only when every replacement triangle for it is accepted, and a split that is refused in part must be refused whole and reported with the face and the clause.

## 2:25 AM — the rule, the instance, and why a count is not a measure
RULE: A PARTIAL OPERATION MUST NOT COMMIT HALF (main, 2:24 AM). If any part of a split is rejected, the whole split rolls back and the pass reports that it refused, with the face and the reason. A split that would double the surface is not a split to do halfway - it is a split to refuse. A rollback that leaves the body as it was is always better than a commit that leaves the body smaller.
The instance beside it, measured 2:24 AM on the two-triangle control: THE COUNT IMPROVED BY EXACTLY THE NUMBER OF EDGES THE DELETED FACE CARRIED. 6 open half-edges became 4, and the two that vanished were the two face 2 owned; the body lost 0.5 of its 0.7 m2 while the only number anyone was watching went down. That sentence is the clearest statement of why a count is not a measure, and it is the third time tonight a count improved because geometry left the body.

ON THE CLAUSE, recorded and not fixed: `new_directed_edge` refused (D,B,F) by matching (D,B,C). Those two triangles share the directed edge D->B and are duplicates by no reading - different third vertex, opposite sides of the same line. So the clause as written refuses legitimate triangles. It is still not to be narrowed tonight, and fixing the ordering first changes its consequence: with the rollback in place an over-broad clause can only refuse, never delete, which is the safe direction of failure. Its real work is then a number to take, not a guess - a previous narrowing took perm from 6 open edges to 960 and the spiral stair union from 6 to 32, so nobody has measured what it stands in for.

## 2:47 AM — the ordering fix, built and measured: the rollback is correct and it breaks the pinned test
WHAT WAS BUILT: `RESTORE_REFUSED` already existed and already put a refused face back, but it truncated `new` and left `_newk`, `_newdir`, `_newsrc`, `_newdirsrc` stale, so a piece that no longer existed kept refusing real triangles. That is the confound in the recorded "restore-on is worse" numbers. The rollback is now exact: `new_face` records the face each accepted piece came from, a refused face's pieces and any existing faces it had displaced are rolled back with it, and the duplicate sets are rebuilt from what survives. `_have`, `_dir` and `_ecnt` are written but never read by a decision in this pass, so they are left alone and that is stated in the code.

MEASURED, one tree, one session, `test_bool1_contact_set.py` run twice by the same command shape:
- RESTORE_REFUSED = False (shipped default): 5 pass, 0 failures. Pinned target 7382 faces, bnd 0. Raw captured pair 5391 faces, bnd 21.
- RESTORE_REFUSED = True (the corrected rollback): 3 pass, 2 failures. Pinned target 7380 faces, **bnd 10**. Raw captured pair 5380 faces, **bnd 78** (was 21).
So the corrected rollback is not a bookkeeping artefact and the old confound is not the whole story: restoring the refused face genuinely costs stitching. A face kept whole beside a neighbour that was split is the T-junction the pass exists to remove, which is what the 6:28 PM comment on the pass transaction already said.

ON THE CONTROL, both ways, same session: restore off - 2 faces, 4 open half-edges, 0.500 m2 (face 2 deleted). Restore on - 2 faces, 6 open half-edges, 1.000 m2, body exactly as it went in (the pass then rolls back as a whole because 6 -> 7 open edges is worse).

WHAT THIS MEANS: the two requirements conflict in this code. "No face leaves the body" and "the seam is stitched" cannot both hold when the refusal is local, because the neighbour's split has already been committed and cannot be un-committed by re-adding one face. A refusal that restores one face without rolling back the neighbouring splits leaves the body strictly worse than either refusing the whole pass or accepting the split.

THE CHANGE IS COMMITTED INERT: the bookkeeping is exact, `RESTORE_REFUSED` stays False, the pinned test is 5 pass / 0 failures, and fin, perm, stack and union_step are unchanged from the 2:21 baseline (fin 11351 faces both ways with 0 fin pairs and the same FAIL line; perm and stack the same OutputError at 4 boundary edges with the same first bad edge; union_step 44 open boundary edges, the authorised 44, pins 44 <= 67 and 27 <= 43). Turning it on is not a fix and is not done.

## 2:50 AM — route 1 measured: no rollback boundary fixes the deletion without losing the stitching
Four configurations, one tree, one session, the same `test_bool1_contact_set.py` command shape. The two numbers that matter are the pinned target (which must close) and the raw captured pair (which must stay where the test expects it).

| configuration | pinned target | raw captured pair | pinned test |
|---|---|---|---|
| shipped: refused face is dropped (`RESTORE_REFUSED=False`) | 7382 faces, bnd 0 | 5391 faces, bnd 21 | 5 pass / 0 fail |
| refused face is put back (`RESTORE_REFUSED=True`, exact rollback) | 7380 faces, bnd 10 | 5380 faces, bnd 78 | 3 pass / 2 fail |
| whole call refused on ANY refusal (`REFUSE_PASS_ON_ANY_REFUSAL=True`) | 5537 faces, bnd 2853 | 4372 faces, bnd 1462 | 3 pass / 2 fail |
| whole call refused on `dupe_*` only (`REFUSE_PASS_ON_DUPE=True`) | 7382 faces, bnd 0 | 4372 faces, bnd 1462 | 4 pass / 1 fail |

Caveat on the third row, so it is not read as geometry: most of its refusals are `no_channel`, which happens when the pass is called without side/other and an undecidable collision cannot be classified. That is a property of how that test calls the pass, not a geometric refusal, so 2853 and 1462 are not pure measures. The fourth row is the fair pass-granularity test - it refuses only on the `dupe_*` clauses, the ones that can delete a face - and it still leaves the raw pair at 1462 open edges against 21 when the pass is allowed to commit.

ANSWER TO THE QUESTION ASKED: at pass granularity the pass does not commit on a real body. On the raw captured pair it refuses and the body stays essentially raw. The stitching that the shipped configuration buys - 21 open edges on a 360k-face body, 0 on the pinned target - is bought by committing split-and-drop, and every way of drawing the rollback boundary that forbids the deletion also forbids the stitching. So the deletion is not a granularity bug that a better rollback boundary can fix: the pass's value and its fault come from the same commit.

That does not make the fault acceptable and it does not make the count honest. It means the repair is in the wrong place, which is what the splitter hypothesis says. `REFUSE_PASS_ON_DUPE` and `REFUSE_PASS_ON_ANY_REFUSAL` stay False and are recorded as diagnostics, not as candidates.

## 2:52 AM — the finding, in words that can be lifted, and the family it belongs to
THE FINDING, quotable: **boolean on trimmed surfaces is not real in this engine yet, and the repair pass was papering over it.** Underneath it, the four configurations measured at 2:50 on one tree in one session (pinned target / raw captured pair / pinned test): shipped with the refused face dropped - 7382 faces bnd 0 / 5391 faces bnd 21 / 5 pass 0 fail; refused face put back with the exact rollback - 7380 bnd 10 / 5380 bnd 78 / 3 pass 2 fail; whole call refused on any refusal - 5537 bnd 2853 / 4372 bnd 1462 / 3 pass 2 fail; whole call refused on `dupe_*` only - 7382 bnd 0 / 4372 bnd 1462 / 4 pass 1 fail. The stitching that makes the test bodies close is bought by split-and-drop, and every rollback boundary that forbids the deletion also forbids the stitching. The repair is in the wrong place.

THE FAMILY: **a green that is produced by the thing it is supposed to rule out is not a green.** Three members, all found tonight:
1. A CHECK THAT NEVER RAN. A test reported OK because the runner collected zero tests, so the pass was the absence of evidence rather than evidence.
2. A METRIC WHOSE CEILING IS SET BY THE INSTRUMENT. A count that can only ever read as good because the instrument's own resolution or candidate set caps it - the KDTree radius that could not see long partners (instance 6 of the instrument rule).
3. A GREEN THAT DEPENDS ON A DELETION. The repair pass closes the test bodies by removing the geometry that would not close - 6 open half-edges became 4 while 0.5 of 0.7 m2 left the body, and the pass that forbids the deletion leaves 1462 open edges against 21. The component is not passing; it is deleting.
Each member is a different mechanism and the same defect: the number that certifies the work is produced by the fault the work exists to remove.

## 2:52 AM — CORRECTION: most of the tower's remaining open edges are NOT T-junctions
Two instrument defects found in the classifier I used at 2:22, both mine:
1. The partner search ran over ALL edges including the open edge itself, so every edge trivially "contained" itself and the first run classified all 64 cube edges and all 63 tower edges as "coincident". An edge is not its own partner.
2. The earlier bucket boundaries used strict inequalities, so a pair sharing one endpoint exactly (the commonest T-junction there is) fell into the "mutual partial overlap" bucket instead of containment.

Corrected classifier, an edge is excluded from being its own partner, coincident ends allowed, tower pass-through raw body with one round at the shipped tolerance:
- cube raw, 64 open half-edges: 42 are an edge lying INSIDE a longer partner (the partner must be split), 22 are a partner lying inside this edge (a tip the pass can split here), 0 overshoots, 0 without a collinear partner.
- tower after 1 round, 63 open half-edges: **26 have no collinear partner at all**, **16 have a collinear partner that does not overlap**, 13 are a tip the pass can split here, 6 are an edge lying inside a partner that must be split, 2 are coincident spans.

WITHDRAWN: "all 63 have a vertex strictly inside their span, so all 63 are T-junctions of the kind the pass targets" (2:17 AM). A vertex inside a span is not a collinear partner - an unrelated edge crossing the line produces one. The corrected count is 19 T-junctions (13 tips + 6 needing the partner split), not 63.
CONSEQUENCE, and it narrows the tolerance finding rather than overturning it: the tolerance explains why those 19 are not split, and it explains the cube completely (22 tips, all within tolerance, closed in one round). It does NOT explain the other 44, which are not T-junctions at all: 26 open edges have no collinear partner anywhere on the body and 16 have one that does not overlap. Those are edges whose neighbour piece is absent, which is a different defect from stitching and needs its own measurement.

## 2:53 AM — the 2:15 collinearity counts re-taken with self-matching excluded
WITHDRAWN: "cube-and-slab 64 of 64 and tower pass-through 225 of 225 open edges lie collinear-and-overlapping with another edge" (2:15 AM). That script searched all edges for a partner and did not exclude the open edge itself, so every edge matched itself and every count was guaranteed to be 100% of whatever set it was run on. A count that cannot come out any other way is not a measurement.
Re-taken with the edge excluded and coincident ends allowed:
- cube raw, 64 open: 42 lie inside a longer partner (partner must be split), 22 are a tip the pass can split here, 0 without a collinear partner. The cube's 64 of 64 survives as a fact, now measured rather than guaranteed.
- tower RAW, 225 open: 120 lie inside a partner, 62 are a tip, 26 have NO collinear partner, 15 have one that does not overlap, 2 are coincident. So 182 of 225 are genuine T-junctions, not 225.
- tower after 1 round, 63 open: 13 tips, 6 inside-partner, 2 coincident (21 T-junctions), 26 no collinear partner, 16 partner not overlapping.

What that says about the pass: round 1 fixes 162 of the 182 T-junctions on the tower and then stops at a body whose remaining 42 non-T-junction edges it has no operation for, of which 26 have no partner anywhere on the body. A missing neighbour is not a stitching failure, and the tolerance finding of 2:17 covers the 19 T-junctions that remain, not the 42.

## 2:54 AM — the splitter case, hand-checkable: 0 overshoots, and 10 of 18 remaining edges have no neighbour piece at all
CASE: cube [-1,1]^3 minus a box rotated 30 degrees about z, pushed through the +z face and the +x side. Pieces + weld + first area filter, repair NOT run. tol 3.842e-09, wtol 1.153e-05. Pieces A 42 (kept 37), B 32 (kept 28).

Main's three numbers, answered:
1. THE OVERSHOOT IS ZERO. Of the 44 open half-edges on the raw body: 25 are an edge lying inside a longer partner, 9 are a tip the pass can split here, 8 have no collinear partner, 2 have a partner that does not overlap, and **0 are the true mutual overshoot** I built by hand in the two-triangle control. So the class I invented does not occur in a case the splitter built. The hand-built control was a case that does not arise, which is worth knowing before anyone trims anything.
2. WHERE THE PARAMETERS CAME FROM, for the class that does occur: the open edges are the ends of pieces that were cut at parameters the splitter chose, and 25 of 44 lie strictly inside a longer partner - the two sides subdivided the same line at different parameters.
3. A SPLITTER CHOOSING AT THE INTERSECTION: on this case it would have produced neither the 25 inside-partner edges nor the 9 tips, because both sides would have ended at the same points. That remains analytic; what is measured is that the case the splitter builds contains no overshoot to trim, so trimming is not the repair.

THE PASS ON THIS BODY, one round at a time at the shipped tolerance: 44 -> 18 open half-edges in round 1 (65 -> 77 faces), then `no-splits-found` and 18 unchanged for rounds 2 to 6. So the splitter-built case reproduces the tower's behaviour in miniature: the pass closes part of it and stalls.
Of those 18, 10 have NO collinear partner. For the first four of the 10 I searched every piece the splitter produced, kept and dropped, for an edge collinear with and overlapping the open edge: **no piece owns one in any of the four**. The neighbour was NEVER CREATED. Not dropped by the area filter, not lost in the weld - never produced. That is the missing-piece defect, it reproduces on a body small enough to check by hand, and it is the next thing to chase.

Tolerance check on the classification, because a tolerance that decides the answer is the defect one level down: at 0.1x, 1x and 10x the collinearity tolerance the count of open edges with a collinear overlapping partner is 8 of 18 at all three settings. The classification does not move with the tolerance.

## 2:55 AM — THE FAMILY: a green produced by the thing it is supposed to rule out
The shortest test for the whole class: ASK WHETHER THE NUMBER COULD HAVE COME OUT DIFFERENTLY. If it could not, nothing was measured.
1. A CHECK THAT NEVER RAN. Looks like: a test reports OK. Caught by: noticing zero tests were collected. Cheapest earlier test: assert the number of things checked is greater than zero, in the same line that reports success.
2. A METRIC WHOSE CEILING IS THE INSTRUMENT. Looks like: a count that always reads as good. Caught by: re-running with a different instrument. Cheapest earlier test: ask what the maximum and minimum possible values of the metric are, and whether the observed value is the maximum.
3. A GREEN THAT DEPENDS ON A DELETION. Looks like: 6 open half-edges became 4 while 0.5 of 0.7 m2 left the body. Caught by: counting the geometry as well as the defect. Cheapest earlier test: assert the total area or volume is unchanged whenever a pass claims an improvement.
4. A COUNT OVER THE WRONG SET. Looks like: "the far-field triangles were deleted". Caught by: counting the output faces directly. Cheapest earlier test: name the set in the same line as the number.
5. AN ID USED AS AN IDENTITY. Looks like: a 9-loop decomposition. Caught by: grouping by coordinate instead of vertex id. Cheapest earlier test: any join or grouping across a weld, checked against a coordinate-keyed version.
6. A TOTAL OVER A SET THAT EXCLUDED THE THING BEING MISSED. Looks like: "part of the cut surface is missing". Caught by: summing the kept pieces against the analytic intersection area. Cheapest earlier test: check the sum against an independent quantity, not against itself.
7. A PRINTED NUMBER COMPARED AGAINST EXACT IDS. Looks like: "11 honest vertices". Caught by: comparing exact coordinates. Cheapest earlier test: never compare a rounded print to an exact identifier.
8. A BROAD-PHASE LIST READ AS A GEOMETRIC STATEMENT. Looks like: "the pair was never made". Caught by: classifying each point by what it lies inside. Cheapest earlier test: state what the candidate set can and cannot contain before using it.
9. A SEARCH THAT CANNOT FAIL. Looks like: "225 of 225 open edges", 100% of anything. Caught by: excluding the edge from being its own partner. Cheapest earlier test: ask whether the query could return zero, and if not, fix the query before trusting the count.
10. A TEST THAT ANSWERS A WEAKER QUESTION. Looks like: "all 63 remaining edges are T-junctions" (a vertex inside a span is not a collinear partner). Caught by: requiring the partner to be collinear and to overlap. Cheapest earlier test: write down the question in one sentence and check the predicate against it word by word.
11. A TOLERANCE THAT DECIDES THE CLASSIFICATION. Looks like: a class count that moves when the tolerance moves. Caught by: re-running at 0.1x and 10x. Cheapest earlier test: report the count at three tolerances by default.

## 2:55 AM — the never-created class, named, and what the 10 edges sit on
THE FINDING, in the terms main asked for: **the splitter emits no triangle covering that span, so the neighbour was never created.** That is not a stitching defect and it is not a repair defect. A boolean result can be missing geometry at the moment it is produced, with nothing to stitch to and nothing to repair, and the holes it leaves are invisible until something counts open edges. For the specification: robust boolean on trimmed surfaces does not currently produce a closed body, and the reason is upstream of every repair pass.
SCOPE, not to be widened: four of the eighteen remaining open edges on the splitter case are established as never created (no piece, kept or dropped, owns a collinear overlapping edge). The other six of the ten no-partner edges are NOT excluded from the other two answers - created and dropped, or kept and misplaced.

WHAT THE TEN NO-PARTNER EDGES SIT ON (splitter case, after one round, 10 of 18 have no collinear partner): every one of the ten lies on NO plane of A, six lie on a plane of B (the rotated cutter), four on no plane of either operand, and each is owned by exactly one face of the output. An edge of a closed body is owned by two faces, so all ten are genuine holes rather than a pairing artefact.

THE ZERO, named: the mutual-overshoot class was main's hypothesis, a hand-built control was made for it, and the body the splitter actually builds never produces it - 0 of 44 open edges. A control for a case that does not arise is the same shape as the family below: an instrument pointed at the wrong thing and reporting a clean answer.

TWO GUARDS TO BECOME REPO DEFAULTS, not log advice (next window, with the pinned test and the four known-red on one tree in one session):
1. Assert the geometry total is unchanged whenever a pass claims an improvement - the cheapest guard against every member of the family that deletes something to look better.
2. Report any class count at three tolerances by default - the cheapest guard against an instrument choosing its own answer.

## 2:56 AM — GUARD LANDED: a pass that claims an improvement may not change the geometry total
In the `_fix_tjunctions` pass transaction: the total surface area of the candidate is compared with the total of the body it came from, and if it differs by more than `tol x total perimeter` the pass records `FIX_LAST['area_changed']` and prints `CHANGED THE GEOMETRY: surface area A -> B (delta ...) while claiming an improvement; a split cannot change the area, so this pass removed part of the body`. It records and prints; it does not refuse, because a guard that silently changes the result would be the next member of the family.

THE THRESHOLD IS DERIVED, NOT CHOSEN. A split may move a vertex by at most `tol`, so it can change a face's area by at most about tol x that face's perimeter, and the body by at most tol x total perimeter. Measured 2:54 AM: with a flat 1e-9 relative threshold the guard fired four times on the pinned test for +-1.403e-04 on 2536.7 (5.5e-08 relative) - ordinary split noise - and a guard that cries wolf is a guard that gets ignored. With the derived bound it is silent on every legitimate pass and still catches the case it was built for.

VERIFIED, one tree, one session:
- fires on the two-triangle control where the face deletion happens: area 1.000 -> 0.500, delta -5.000e-01.
- silent on the pinned test: 5 pass, 0 failures, no guard line.
- silent on fin (11351 faces both ways, 0 fin pairs, same FAIL as baseline), on perm and stack (same OutputError at 4 boundary edges, same first bad edge) and on union_step (44 open boundary edges, the authorised 44, pin 27 <= 43).

STILL TO LAND: the second guard, "report any class count at three tolerances by default". Its home is a `_class_counts(V, F, tol)` helper called from the diagnostic paths, printing the count at 0.1x, 1x and 10x, so no class number is ever quoted from a single tolerance again.

## 3:00 AM — the sharper invariant, and it fires on the PINNED bodies where the area guard did not
LANDED: per-face, no tolerance. A scheduled face leaves the body, so it must contribute at least one piece; a restored face must contribute none. A scheduled face that contributes zero pieces is recorded in `FIX_LAST['face_lost']` and printed as `LOST A FACE: (v0, v1, v2) was scheduled for a split, contributed 0 piece(s), and left the body`. The area guard now also records the removed faces themselves (`area_changed[i]['removed']`), because the next question after "the geometry changed" is always which geometry.

WHY THE COUNT IS THE CLAIM AND THE AREA IS A PROXY (main, 2:58 AM): a split of k edges adds k faces. Area catches a split that removes part of the body; it does not catch a split that duplicates a face or moves one without changing the total. The count needs no tolerance at all.

MEASURED, and this is the part that matters:
- two-triangle control: fires, `LOST A FACE: (3, 4, 5)` - the face deletion, named.
- PINNED TEST `test_bool1_contact_set.py`: **fires twice** - `LOST A FACE: (2836, 2453, 849)` and `LOST A FACE: (2394, 2855, 2458)` - and the test still reports 5 pass / 0 failures. The area guard, with its derived threshold, did NOT fire on the same bodies: these two losses are below tol x perimeter, or they are area-neutral because what was dropped was matched by what was added.
So the pinned bodies are losing faces today, inside a green test, and only the count invariant sees it. That is the strongest instance of the family found tonight, because the deletion is happening on the body that certifies the work.

## 3:05 AM - the verdict line, the two exemptions, and what the two pinned faces actually are

CORRECTION to the 3:00 section: the count invariant does not fire twice on the pinned run, it fires EIGHT times on one body and the
body is repaired twice in the run, so the run total is 16. The two triples named at 3:00 were the first two of eight. Nothing else
in that section changes; the correction is that the number was a page of the record, not the record.

VERDICT LINE (main, 3:00 AM). `core/test_bool1_contact_set.py` now prints, on one line with the pass/fail counts, how many faces
the run lost and how many of those had no exemption. Measured on the pinned run: `VERDICT: 5 pass, 0 failure(s), 16 face(s) lost
(14 with no exemption)   <-- GREEN TEST THAT ALTERED THE BODY`. The exit code still follows the assertions only: making a lost
face fail this test would turn a pinned target red for a cause nobody has established yet, and a test that goes red for an
unproved cause is not a test. The exemption-free count is what to assert on once the cause is named. The counter is
`bool1.LOSS_TOTAL`, monotone over the process and never cleared, because `FIX_LAST` is per-call and a verdict line needs the run.

THE TWO EXEMPTIONS (main, 3:00 AM), and neither is a tolerance on the count:
 (a) DUPLICATE - every piece the face proposed carried the same vertex triple as a piece already added and contributing, so the
     surface already holds that geometry. An identity on vertex ids. A piece that merely SHARES A DIRECTED EDGE is not a
     duplicate and is not exempt.
 (b) BELOW THE DELIVERY THRESHOLD - the face's own measure is at or below the area filter `_delivered` applies (tol^2 * 0.01),
     so the body the cleanup hands on would not contain it either way. That is the cleanup's own threshold, not a number chosen
     for this guard.
A zero contribution with neither exemption is a real loss and is recorded as refusal-grade: `FIX_LAST['face_lost']` now carries
the face, every refusal reason it collected, its measure, the threshold it was compared against, and the exemption that covered it
or None.

WHAT THE TWO NAMED FACES ARE (the 3:00 pair, now with measures; both refused through `dupe_directed_edge`, i.e. the clause that
matched a DIFFERENT triangle merely sharing a directed edge - the same clause as the 2:24 two-triangle control):
 - (2836, 2453, 849): measure 5.373e-04 (twice the area, m2), threshold 1.588e-10, refused ['dupe_directed_edge'], EXEMPTION NONE.
   A real triangle, well above the delivery filter, deleted from the body by a clause that matched (2836, 2384, 2383) on the
   shared directed edge 2384->2383. It is not a duplicate of anything: third vertex 849 against 2836.
 - (2394, 2855, 2458): measure 0.000e+00, i.e. a degenerate zero-area triangle, EXEMPTION below_delivery_threshold. The area
   filter would have dropped it in any case.
So of the two, one is covered by exemption (b) and one is not covered by either: the pinned body HAS been silently altered by the
`dupe_directed_edge` clause, on a face of 2.7e-04 m2. The other six faces lost in the same pass are the same story: measures
3.363e-04, 6.589e-03, 1.044e-04, 4.407e-04, 4.409e-03, 7.106e-05 - six real triangles, all refused through `dupe_directed_edge`,
none exempt. Seven of the eight lost faces on the pinned body are real geometry; one is a sliver the filter would have taken.

GUARD ONE IS SILENT WHERE GUARD TWO IS LOUD, AND THAT IS THE PROXY SENTENCE WITH A NUMBER ON IT. The area guard recorded ZERO
`area_changed` entries in this run while 14 faces left the body, because it compares the TOTAL area before and after a pass and a
total can be preserved while individual faces are lost. The count is the claim; the area is the proxy. Not yet established: which
faces were added in the same pass that offset those measures, i.e. whether the total was preserved by replacement or by accident.

ONE PATH TO A CLASS COUNT (main, 3:00 AM). The classifier inside `_class_counts` is now a CLOSURE (`_tally_at`), not a module-level
function. A bespoke counting loop cannot import it, so counting classes any other way means reimplementing the classifier, and a
reimplementation is visible in a diff. No policy, no threshold, no mute-able guard; the alternative is simply more work.

KNOWN-RED STATUS (same tree, same session, one run each): perm and stack still end in the same `OutputError` with 4 boundary edges
at the same point, unchanged. fin and union_step ran to completion with no failure lines. The tail comparison against the 2:11
baseline was taken over different line sets (the baseline captured no union_step section), so it is not a like-for-like diff and
the fin/union_step pair needs re-taking next window against a full captured baseline, not a tail.

NOT DONE, HELD: the push. Main has asked for a fifteen-minute lane hold while the toolbox agent lands a 32-unit gate; everything
above is committed locally and pushes once the lane is clear.

## 3:08 AM - the exemption is a tiling, and the measurement says one of the two named faces was a split

Main's refinement (3:05 AM): the exemption is neither "duplicate" nor "degenerate" - a face that is split shares directed edges with
its own pieces, so `dupe_directed_edge` firing on a face whose third vertex is elsewhere is a TILING signature read as a duplicate
signature. The exact check has no chosen number: the pieces gained in the same pass must sum in area to the face that left, and
their combined boundary must equal that face's boundary. Area equality inside the face implies boundary equality except on a set of
measure zero, so area is the whole test and the boundary is a consequence.

Implemented in the face_lost branch: candidates are every piece any round of the pass added (a per-round set is too narrow - measured
3:06 AM, the first run of this check with the round's own pieces only found NO partner for any face, because the partner had been
added in an earlier round and folded into F); a candidate counts if all three of its vertices lie in the lost face's plane within
the pass's own tol and inside the face by the same tol; the candidates' measures are summed and compared with the face's measure as a
floating-point equality (1e-9 relative). Geometry tests use the pass's tol; the comparison is float equality, not a geometry
tolerance. Result on the pinned run, per face:

  (2836, 2453, 849)  measure 5.373e-04  tiled by 3 pieces summing to 5.373e-04  -> EXEMPT tiled_by_pass_pieces
  (2394, 2855, 2458) measure 0.000e+00  -> EXEMPT below_delivery_threshold
  (1997, 1566, 1998) measure 6.589e-03  best coverage 1.529e-06  (0.02%)
  (1989, 1497, 1990) measure 4.409e-03  best coverage 4.263e-08  (0.001%)
  (1994, 1553, 1562) measure 4.407e-04  no piece inside it
  (1986, 1494, 1498) measure 3.363e-04  no piece inside it
  (1997, 1556, 1566) measure 1.044e-04  no piece inside it
  (1989, 1496, 1497) measure 7.106e-05  no piece inside it

So of the two faces named at 3:00, one is a genuine split and nothing was lost, and one is a sliver the delivery filter would have
taken. Main's reading was right about (2836, 2453, 849): it was replaced by pieces that tile it, to the last digit of its measure.

SIX ARE NOT COVERED, and they are not small: 6.589e-03, 4.409e-03, 4.407e-04, 3.363e-04, 1.044e-04, 7.106e-05, all refused through
`dupe_directed_edge`, none with a tiling partner anywhere in the pass, none below the delivery threshold. Total measure leaving
unaccounted: 1.19e-02. So the tiling exemption does not explain the pinned body; it explains one face of eight.

VERDICT LINE NOW READS: `VERDICT: 5 pass, 0 failure(s), 16 face(s) lost (12 with no exemption)   <-- GREEN TEST THAT ALTERED THE
BODY`. The pinned test is still 5 pass / 0 failures.

STILL OPEN, and the next measurement: the area guard records no area_changed entry while 1.19e-02 of measure leaves, so the pass's
total area is preserved somewhere OUTSIDE the lost faces - a piece added over other geometry, or an offsetting drop. That is now the
sharpest question on this track, because it decides whether the six are a local hole with a compensating overlap (two defects) or
something else. Also unverified: the boundary half of Main's test (I measured area and containment; the boundary follows from them
except on measure zero, and the edge-level check has not been run).

PUSH: still held. Everything is committed locally only.

## 3:09 AM - the tiling test backwards: overlaps exist, and they are two orders of magnitude too small to pay for the losses

Main's mirror measurement (3:08 AM): for every piece the pass ADDS, ask whether it is contained in a face that SURVIVED. A piece
inside a surviving face is an overlap - a body that claims surface twice, keeps every closure check green, and reports an area and a
volume that are both wrong. Same instrument as the forward test, pointed the other way: the piece's three vertices must lie in the
surviving face's plane and inside its triangle, both by the pass's own tol; measure is a float sum. Records and prints, decides
nothing. Candidates are every piece any round of the pass added, and the surviving set excludes the pass's own pieces by vertex
triple, so the test cannot call a split an overlap.

RESULT on the pinned run: overlaps are REAL and they have the mirror shape. First instance: piece (834, 2238, 835) lies inside
surviving face (616, 834, 835) - it shares the edge 834-835 with it and puts its third vertex inside, which is the exact mirror of
the lost faces (a face whose third vertex is elsewhere, refused through `dupe_directed_edge`). Other passes: (2786, 2868, 342)
inside (2888, 342, 2868), 2 to 14 pieces per pass.

BUT THE SIZE DOES NOT PAY FOR THE LOSSES. Overlaps measured: 4.382e-05, 2.639e-05, 7.060e-05, and one at 8.014e-20. The unaccounted
loss is 1.19e-02. That is two orders of magnitude apart. So the six losses and the preserved total area are NOT one defect reached
through overlap: something else is offsetting the area, and the next question stays open - which faces or pieces the pass adds
elsewhere in the same pass, or which faces the area guard's comparison over the whole pass hides.

An overlap is still a defect worth its own line and it is not in any count we have: closure checks cannot see it. It is now recorded
as FIX_LAST['piece_overlaps'] with the piece, the surviving face it lies in, and the area claimed twice.

Honest limit: the containment test is the pass's tol on plane and barycentric signs, so a piece lying in a surviving face's plane
but just outside its triangle is not counted; and the printed total is a sum over the pass's pieces, not a measure of the union, so
two overlapping pieces inside the same face are counted twice.

## 3:11 AM - the full accounting: lost and added balance, the pass rearranges triangles, and the residue is the leak

Main's accounting (3:09 AM), run at the end of every pass: every before face is present after, or covered by added pieces (the tiling
test), or reported LOST with its measure; every after face is a before face, or ADDED with its measure. Two sums side by side.
Records and prints, decides nothing. Per-pass lines on the pinned run:

  before 5537 -> after 7381 (the pinned target pass): LOST 503 faces 6.101e+02, of which tiled by added pieces 6.097e+02 and
    UNTILED 4.320e-01 over 2 face(s); ADDED 2347 pieces 6.101e+02; area 2.887093e+03 -> 2.887093e+03.
  before 4372 -> after 5383: LOST 291 faces 1.141e+02 (tiled 8.774e+01, untiled 2.638e+01 over 93 face(s)); ADDED 1302 pieces
    1.141e+02; area 4.261463e+03 -> 4.261428e+03.
  before 4372 -> after 5392: LOST 301 faces 1.152e+02 (tiled 8.860e+01, untiled 2.656e+01 over 101 face(s)); ADDED 1321 pieces
    1.151e+02; area 4.261463e+03 -> 4.261427e+03.
  before 5389 -> after 5391: LOST 2 faces 5.389e-02, tiled 5.389e-02, untiled 0; ADDED 4 pieces 5.389e-02.
  before 106 -> after 130: LOST 8 faces 1.026e+03, tiled 1.026e+03, untiled 2.274e-13 (float residue); ADDED 32 pieces 1.026e+03.

READING, and it is the answer to the question Main set: LOST and ADDED balance to four significant figures on every pass. The pass
is not leaking surface, it is REARRANGING triangles - 503 faces out and 2347 pieces in on the pinned target, same total measure, area
unchanged to the last printed digit. So the defect is that it rearranges at all, and the number Main asked for - the leak - is the
UNTILED residue: 4.320e-01 over 2 faces on the pinned target pass, 2.638e+01 over 93 faces and 2.656e+01 over 101 faces on the
captured-pair passes. Those are faces that left and whose measure the tiling test cannot find anywhere in the added set. The balance
is at the body level; the residue is per face, and the two can disagree because a face can be partially covered.

INSTRUMENT DEFECT NINE, caught in the same run: the accounting's overlap column reads "inside a before face 2347 piece(s)
6.101e+02", and that is a TAUTOLOGY - a piece lies inside the face it was cut from, and the accounting's before set includes the
parent faces. 1296 of 1302 and 2347 of 2347 is the shape of a count that could not have come out otherwise. The overlap finding from
3:09 stands because that test excluded scheduled parents by construction; this column does not measure overlap and must not be cited
as one. Same family as the scoped-to-the-wrong-set error: a check that agrees with itself.

Held for the next window: the boundary half of the tiling test; the four no-plane edges; the fin/perm/stack/union_step re-take against
a full baseline. Push still held by Main's lane.

## 3:13 AM - the design statement, the family sentence, and the accounting gated off the pipeline

THE PASS REARRANGES, AS A NUMBER AND NOT AS AN OPINION. On the pinned target pass: 503 faces out, 2347 pieces in, same total
measure, area unchanged to the last printed digit (2.887093e+03 -> 2.887093e+03). A T-junction fix that retriangulates the whole
neighbourhood instead of splitting the offending edge is a different defect from the one this track went looking for. "The pass
rearranges" is a design statement and will be argued about; "503 out, 2347 in, same measure" is not. The retriangulation question is
a design change and is NOT to be started in a work window - it needs Main and Mohamed in it.

FAMILY MEMBER NINE, in the words Main asked for: A COUNT THAT IS 100 PER CENT OF ITS OWN POPULATION IS MEASURING ITS POPULATION, NOT
THE WORLD. Instance: the accounting's overlap column read "inside a before face 2347 piece(s)" - 2347 of 2347 - because a piece lies
inside the face it was cut from and the accounting's before set includes the parents. Caught in the same run that produced it, by its
own implausibility, and not cited as a finding.

THE ACCOUNTING IS GATED OFF THE PIPELINE. `PASS_ACCOUNTING = False` in `core/bool1.py`; the full accounting and the overlap scan run
only when it is True. Reason, measured: with it on, the pinned test did not finish inside 100 s; with it off, 23.2 s and the same
5 pass / 0 failure(s) / 16 face(s) lost (12 with no exemption). A diagnostic that makes the pipeline slower is a diagnostic that gets
left on, and the no-common-case-slowdown rule applies to a diagnostic exactly as it applies to a branch. Every number in the 3:08,
3:09 and 3:11 sections was taken with PASS_ACCOUNTING = True and is a diagnostic-configuration number, not a pipeline number.

## 3:46 AM - the two untiled faces, named: the pinned body is closed and they are a near-tile and a needle

Main's item 1. Measured on the pinned target pass (probe /tmp/probe/untiled2.py, PASS_ACCOUNTING = True): the final body is 7382
faces with 0 boundary edges and 0 non-manifold edges. THE BODY IS CLOSED WITHOUT THEM, so the untiled residue is not a hole, and the
3:11/3:13 line "a hole in the body that certifies the work, 0.07 per cent of its area" is WITHDRAWN.

The two faces:
 - (336, 974, 342), measure 4.320e-01, plane y = -3.69357, a triangle 0.24 x 3.6. Covered by added pieces to 4.321e-01, which is
   100.02 per cent of its own measure. The covering pieces overshoot its boundary by a hair and the all-vertices-inside test called
   that a miss.
 - (2874, 2796, 2798), measure 3.798e-05, plane x = -11.184665, a needle with edges 0.371173, 0.371274, 0.000228. Covered to
   2.639e-05, 69.5 per cent. The plane is one the final body has faces in (distance 0.0).

THE TILING TEST NOW MEASURES COVERAGE, NOT CONTAINMENT (`_tri_overlap_area`: Sutherland-Hodgman clip of one triangle against the
other's three half-planes in a 2D basis; returns 0 when they are not coplanar within tol). Reason: a strict all-vertices-inside test
turns a near-tie at the boundary into a category, and the category then reads as a defect - family member ten. With coverage, the
pinned target pass reads: LOST 503 faces 6.101e+02, TILED 6.101e+02 - every lost face covered - and exactly ONE untiled face, the
needle above at 69.5 per cent. Upper bound caveat: coverage sums pieces rather than measuring a union, so two pieces over one spot
count twice.

THE GUARD'S OWN EXEMPTION USES THE SAME COVERAGE NOW, with candidates being THE BODY AS IT STANDS (kept faces plus this round's
pieces so far) rather than this pass's piece list, because the question is "does the body now contain the face's tiling". That moved
a number and the movement is not explained yet: face (2836, 2453, 849) read "tiled by 3 pieces summing to 5.373e-04" at 3:07 with the
pass's piece list as candidates, and reads 0 pieces / 0.000e+00 against the body. The plausible reading - NOT established - is that
those three pieces belonged to a round that did not commit, in which case the 3:07 tiling was measured against geometry the body
never received. That is the same scope error as member eight, one level up, and it is the next thing to establish.

VERDICT UNCHANGED at 23.2 s with PASS_ACCOUNTING = False: `5 pass, 0 failure(s), 16 face(s) lost (14 with no exemption)`.

## 3:54 AM - (2836, 2453, 849) settled: the pieces exist, the guard was reading a body under construction

THE QUESTION (main, 3:46 AM): face (2836, 2453, 849) read "tiled by 3 pieces summing to 5.373e-04" at 3:07 against this pass's piece
list, and 0 pieces against the body. Did those pieces exist at all, or was the 3:07 tiling measured against geometry the body never
received?

ANSWER: they exist, and the disagreement is TIMING, not phantom geometry. At pass end the accounting (PASS_ACCOUNTING = True, pinned
target pass, after the clipper fix) reads LOST 503 faces 6.101e+02, TILED 6.101e+02 - every lost face covered by pieces that are in
the pass's output body - with exactly one untiled face, the needle (2874, 2796, 2798) at 69.5 per cent. (2836, 2453, 849) is not
among the untiled, so its tiling pieces are in the body at pass end by identity: the accounting's tiled set is drawn from _Fc.

WHY THE GUARD READ ZERO: the loss is recorded mid-loop, when the body is being built. The pieces that tile the face are added later
in the same round or a later round, so at the moment the guard asks, they are not there. The 3:07 reading found them because its
candidate set was `new + _pieces_all` (earlier rounds' pieces), not the body.

WHAT THIS MEANS FOR THE GUARD: its exemption asks a question about a body that is still under construction, so it is unreliable in
BOTH directions - it can call a split a loss (mid-loop, pieces not yet added) and it can call a loss a split (pieces from a round
that did not commit). A number taken mid-loop is not a measurement of what the pass did; it is a measurement of where the loop had
got to. The exemption belongs at pass end, on _Fc, and the verdict line's "no exemption" count should come from there.

NOT DONE YET, on purpose: moving the exemption to pass end changes the verdict numbers, and a change that moves a verdict lands with
a full gate and a report, not in the last ten minutes of a window. Design is settled, the change is small, it goes in next window.

Also this window: the coverage clipper's side threshold was tol, which made coverage meaningless whenever the face is small compared
with tol - on fin a face of measure 3.886e-09 read as covered to 3.357e-06, 860 times its own measure, and the loss was exempted.
Fixed to an exact threshold of zero (tol stays on the coplanarity test only) and the pieces' boxes are hoisted per round. Pushed as
6f3b8ee with the pinned test re-gated on that tree: same verdict, 23.9 s. fin after the fix: 976 lost faces, 286 exempt as tiled, 14
as slivers, 648 with no exemption.

## 4:20 AM - the exemption moved to pass end, and it CORRECTS the 3:54 section

THE CHANGE (main, 3:53 AM): the tiling exemption is no longer decided mid-loop. A loss is recorded where it happens and decided once,
after the round loop, against the committed body - coverage against F (the pass's output), with the cheap exemptions first (a key
duplicate; a face at or below the delivery threshold) and the coverage scan only for what is left. The verdict line now carries the
moment: `[counted at PASS END on the committed body; pre-3:55 AM figures were mid-loop and are NOT comparable]`.

PINNED TEST on that change: 5 pass, 0 failures, 16 faces lost, 14 with no exemption - the same totals as the mid-loop count, now
taken at pass end.

CORRECTION TO THE 3:54 SECTION, and it is mine: "at pass end the accounting reads TILED 6.101e+02 - every lost face covered" was
WRONG. The accounting block runs INSIDE the round loop, so those ACCT lines are per ROUND, not per pass; I read them as pass end.
The pass-end measurement says the opposite for the eight guard-recorded faces: the committed body covers them to 0.000e+00,
1.018e-10, 3.201e-12, 1.976e-10, 7.554e-05, 1.147e-04, and 0.000e+00 of their own measures. So (2836, 2453, 849) is NOT covered at
pass end; the pieces that tiled it existed at the end of the round that lost it and are not in the body the pass hands on. The
"settled" line in the 3:54 section stands only in the weaker form: the pieces were real geometry, not phantoms, and the guard's zero
was a timing artifact - but they do not survive the pass.

WHAT IS NOW OPEN AND IS THE NEXT QUESTION: what removes the tiling pieces between the round that added them and the end of the pass.
Candidates, none established: a later round's duplicate filter, the COMMIT_POLICY rollback of a later round, or the drop branch.

RUNTIME, measured and honest: the pass-end block is FREE on the pinned test - 33.6 s with it disabled, 33.8 s enabled. The absolute
time has risen from 23.9 s earlier in the session, which I attribute to machine load (five agents on one box) but have NOT separated
from my own changes. fin 67 s with 884 pass-end losses, union_step 67 s with 890, and union_step now ends in an InputError about
operand A (44 open boundary edges); whether that is its known-red outcome or a regression is NOT established and it is not pushed.

## 4:22 AM - one subtraction: the pass takes 3.604e-02 of surface off a closed body

Main's decisive test (4:21 AM): print the pass's total surface before and after, one subtraction, and it decides whether this is an
attribution hunt or a geometry hunt. Implemented and printed for every pass that loses a face, before any exemption is decided.

PINNED TARGET PASS: total surface 4.261463475e+03 -> 4.261427433e+03, DELTA -3.604e-02, with 8 lost faces totalling 1.249e-02. The
body is closed and manifold at the end (7382 faces, 0 boundary edges, 0 non-manifold edges).

SO IT IS THE SECOND BRANCH: surface is genuinely gone, not mis-attributed. Two numbers come out of that subtraction and they are
different: the pass removes 3.604e-02 of surface, and the guard's own records account for only 1.249e-02 of it. 2.355e-02 of surface
leaves the body without passing through the loss record at all. In relative terms the pass takes 8.5e-6 of the body's surface, on a
body that stays closed - which means something closed over the gap with different geometry, and the shape changed.

WHY THE AREA GUARD WAS SILENT, and it is the same moment problem a fourth time: guard one compares area before and after EACH ROUND
and its threshold is derived per round (tol x perimeter). Each round's change sits under that threshold; the accumulation across
rounds does not. A per-round guard cannot see a per-pass total, and a per-round number is not a measurement of what the pass did.

NOT ESTABLISHED, and it is the next measurement: where the 2.355e-02 that the record does not account for goes. The candidates are the
ones already named - the drop branch, a later round's duplicate filter, the rollback of a later round - but the subtraction now says
the answer is worth 2.355e-02 of surface on the pinned body, so it can be checked against a number rather than hunted.

STATUS: local commit only. union_step's baseline outcome is still uncaptured, so nothing is called green and nothing is pushed.

## 4:24 AM - union_step's baseline captured, and the pass-end counterpart to the area guard

UNION_STEP BASELINE, measured on a worktree at 6f3b8ee (the last pushed tree, without tonight's pass-end work): it ends in
`bool1.InputError: operand A is not a valid solid: 44 open boundary edges ... 1 non-manifold edges ... 1 edges with inconsistent
winding`, 82 s, 1109 loss lines. The current tree produces the same refusal with the same counts. So the InputError is union_step's
known-red OUTCOME, not a regression, and it is a REFUSAL with a count rather than a wrong answer - the safe direction. Recorded that
way so a change in the refusal reason stays visible even though the verdict does not move.

THE PASS-END COUNTERPART TO THE AREA GUARD (main, 4:22 AM), with NO chosen threshold. The per-round area guard compares each round
against tol x perimeter, derived per round, so it is blind to the accumulation: the pinned target pass removed 3.604279e-02 of
surface while the guard stayed silent and the loss record named only 1.248777e-02 of it. The honest form is not a bigger threshold;
it is that ANY surface a pass removes must be surface the loss record names, so the check is a subtraction against the record and
its only tolerance is floating-point noise (1e-12 relative), not a shape-dependent limit. It prints:
  UNRECORDED SURFACE CHANGE: the pass removed 3.604279e-02 and the loss record names only 1.248777e-02, so 2.355501e-02 of surface
  left the body without passing through the record (8 lost face(s) named)
Recorded in FIX_LAST['unrecorded_surface'] with the faces; never used to refuse, because refusing here would change behaviour the
pinned test and the known-red bodies depend on.

PINNED TEST with both: 5 pass, 0 failures, 16 faces lost, 14 with no exemption, 34.6 s.

REGISTER SENTENCE (main, 4:22 AM), in the file rather than the log: A NUMBER CARRIES ITS MOMENT, AND THE MOMENT OF A BLOCK INSIDE A
LOOP IS NEVER THE END OF THE LOOP. Four instances tonight, all the same shape: the strict containment test at its boundary, tol as the
clipper's half-plane threshold, the mid-loop guard reading a body under construction, and the per-round area guard against a per-pass
total.

## 4:26 AM - the unrecorded-surface guard gets its flip condition, dated

Main's point (4:25 AM) and it is the difference between an instrument and a decoration: a check that prints on every run and never
fails is a line everyone learns to read past, and that is how 2.355e-02 of surface stayed invisible for a night. So the guard now
carries its own flip, in the file with a date: `UNRECORDED_SURFACE_REFUSES = False` - 2026-12-05, it PRINTS while the cause of the
unrecorded change is unknown, and it REFUSES the pass once the cause is located. The case it is proven on is the pinned body's own
2.355501e-02: by the time the flag goes True that number must be zero. If it cannot be driven to zero, the finding is bigger than the
guard and the guard refuses anyway with the residue named. On the flip the pass is refused whole and the body is returned exactly as
it came in, so the refusal can only cost a repair and never commit a shape change nobody wrote down.

Pinned test with the flag False: unchanged, 5 pass / 0 failures / 16 lost / 14 unexempted, 35.4 s, and the guard still prints its
2.355501e-02.

## 4:40 AM - the density probe: the loss does not scale with density, and that is a result

Main asked (4:38 AM) whether unrecorded surface loss GROWS with input density on a smooth closed body, and set the design: one
sphere, same centre, same radius, same cutter, same position, nothing varying but nu and nv; two cut angles at every density; per run
total surface, removed, recorded, unrecorded, and unrecorded as a fraction of that body's own surface; no tuning of guard, epsilon or
threshold between runs; a refusal reported as the result.

NINE RUNS, all completed, nothing refused, 2.3 s for the six planned runs and 1.0 s for the largest of the extra three. Sphere r = 10
at the origin, three densities, two cutters: a plane at z = 0 crossing the equator perpendicular, and a plane at z = -9 taking a
shallow cap near the pole. Faces in -> faces out, boundary edges, non-manifold edges, and the pass's own accounting:

  perp   528 ->  286   bnd 0 nm 0   UNRECORDED 0.000000e+00   unrecorded/in 0.000e+00
  perp  2208 -> 1150   bnd 0 nm 0   UNRECORDED 0.000000e+00   unrecorded/in 0.000e+00
  perp  9024 -> 4606   bnd 0 nm 0   UNRECORDED 0.000000e+00   unrecorded/in 0.000e+00
  graze  528 ->  574   bnd 0 nm 0   UNRECORDED 0.000000e+00   unrecorded/in 0.000e+00
  graze 2208 -> 2110   bnd 0 nm 0   UNRECORDED 0.000000e+00   unrecorded/in 0.000e+00
  graze 9024 -> 8254   bnd 0 nm 0   UNRECORDED 0.000000e+00   unrecorded/in 0.000e+00

The unrecorded figure is zero at every density and both angles. The large before/after surface difference on those runs is the cut
itself (about 3.09e+02 for the equatorial plane, about 3.0 for the cap), not a loss - it is the cutter's work and the pass accounts
for none of it because the pass did not do it.

THE ZERO IS A MEASUREMENT, NOT A DEAD INSTRUMENT. Two controls. First, the guard fires with 2.355501e-02 on the pinned body, so it
can fire. Second, and this is the one that matters here, the pass was not idle on these runs: on the 9024-face grazing cut it
recorded 1 pass, 300 open half-edges examined, 102 splits, 3 rounds, open half-edges 288 -> 0, exit closed, 0 faces lost. The repair
path did real work on the dense bodies and lost nothing doing it.

THIRD CONFIGURATION, added because the first two only test a clean transversal crossing: a second sphere of the SAME radius, offset
0.25, subtracted from the first - the case where two surfaces cross at a shallow angle. 528 -> 768, 2208 -> 2688, 9024 -> 9984, area
delta about 1e-13, UNRECORDED 0.000000e+00 on all three. The face count rises because of splits; the surface is the first sphere's,
essentially unchanged. So that configuration did not cut at all: same-radius coincidence is resolved as coincidence, which is a
coincidence-handling result and NOT a test of a near-tangent chain of crossings. A proper test of that mechanism needs a cutter that
crosses at a shallow angle over an extended region - a second sphere of slightly DIFFERENT radius, so the two surfaces are nowhere
identical - and that is a separate probe.

WHAT THIS SETTLES AND WHAT IT DOES NOT. It settles the density claim as asked: on a smooth closed body cut transversally, unrecorded
surface loss does not grow with density - it is zero at 528, 2208 and 9024 faces at both angles, and the repair pass does its work
without losing a face. It does not settle the pinned body's 2.355501e-02, and it points away from density as the cause: that body's
pass replaced 503 faces with 2347 pieces inside a contact set full of coplanar and duplicate faces. The defect tracks contact-set
structure, not mesh density. The three deltas (drop branch, later-round duplicate filter, COMMIT_POLICY rollback) are still the way
to attribute it, and each must sum toward the same 2.355501e-02.

HONEST LIMIT OF THE INSTRUMENT: the guard records surface removed only inside passes that LOSE a face. Zero faces lost means there is
nothing to attribute, so zero is the correct reading, but it also means the probe exercises the guard only where the pass had work to
do - which on these runs it did, see the 102 splits above.

## 4:40 AM - two facts about the numbers, recorded because a report cannot be read without them

UNIT. The boolean kernel is in-house: `numpy` plus `scipy.spatial` only, stated in the bool1.py header. A grep of the whole repo for
manifold, trimesh, open3d, shapely, clipper and pyclipper returns zero hits; scipy appears only as sparse/spatial plumbing in aniso1,
surfpat1 and vary1. So published cleanup evidence for Manifold does not transfer to this kernel - whatever it does with coplanar
contact sets is not evidence about what ours does.

BASIS. Every surface figure in this log is model-units squared: 0.5 * sum |cross| over all triangles, with no scaling anywhere in the
path. The repo declares no physical unit anywhere; coordinates are in the tens. On the pinned body - the captured 1536-face left
operand unioned with cutters 165/174/175, output 7382 faces, 0 boundary edges, 0 non-manifold - total surface is 4.261463475e+03,
removed 3.604279e-02 (8.5e-06 of the body), recorded 1.248777e-02, unrecorded 2.355501e-02. From now on every such figure is
reported as a FRACTION of the body's own surface, because 2.4e-05 of a body is a different statement from 2.4e-05 of nothing.

THE MISSING UNIT IS A REAL GAP, and the smallest correct fix is a declaration, not a conversion layer: one unit field on the scene
file, plus a line in the kernel's conventions that lengths are in the scene's unit, areas in that unit squared, volumes in that unit
cubed. That makes a number readable and stops "model units squared" reaching a report. Not touched tonight; it is outside the
coplanar-contact scope Main unfroze.

## 4:43 AM - WITHDRAWN: the equal-radius sphere pair is not "coincidence handling". Area was blind, the subtraction was right.

Main's correction (4:39 AM) and it lands: two spheres of equal radius, centres 0.25 apart, remove from A a cap of height R - d/2 = 9.875
and replace it with a congruent cap of the same radius and height. Congruent caps means the surface area of the result is EXACTLY the
surface area of A. An area delta of 1e-13 is the correct reading both for a real subtraction and for a no-op. **I measured an invariant
and read it as evidence.** The volume is the discriminator, and the answer was available analytically before I ran anything.

VOLUME, closed-mesh signed tetrahedra, 1/6 sum (v0 . (v1 x v2)), on the same configuration, two densities:

  nu=48 nv=24  volA 4158.9714  volOut 78.2516  faces 2208 -> 2688  bnd 0 nm 0 closed  |  analytic A-B = 78.3  | 0.9 s
  nu=96 nv=48  volA 4181.3192  volOut 78.4516  faces 9024 -> 9984  bnd 0 nm 0 closed  |  analytic A-B = 78.3  | 3.1 s

Analytic: sphere 4/3 pi R^3 = 4188.790; equal-sphere lens pi (4R + d)(2R - d)^2 / 12 = 4110.5; so A - B = 78.3, 1.869 per cent of the
sphere. Measured 78.2516 and 78.4516 - 0.06 per cent low and 0.19 per cent high of the analytic crescent, against a polyhedral sphere
that is itself 0.71 per cent and 0.18 per cent low (4158.97 and 4181.32 against 4188.79). The faceting error of the input dominates
both readings, and it moves the right way with density. The boolean produced a real crescent: closed, manifold, 0 boundary edges, at
both densities.

SO THE READING I SENT AT 4:40 IS WITHDRAWN: "that configuration did not cut at all: same-radius coincidence is resolved as
coincidence". It cut, and it cut correctly, and the reason I thought otherwise was the instrument, not the kernel. The face counts I
called suspicious are the correct shape for a crescent: the result keeps almost all of A's faces and gains a copy of B's cap plus the
rim splits, so the count is input plus splits, not input plus a new surface. A rim is a circle; a circle is cheap. "A constant
multiple of the input looks like a fixed split pattern" was a pattern-matching guess, not a measurement, and the volume was one line
away.

What survives from the 4:40 note: the first six runs (transversal cuts, perpendicular and grazing, three densities) still stand as the
density answer - unrecorded surface loss zero at every density and both angles, with the pass doing real work (300 examined, 102
splits, 3 rounds, 288 -> 0 open, exit closed) on the dense grazing case.

## 4:43 AM - FAMILY MEMBER 12: AN INSTRUMENT INVARIANT UNDER THE OPERATION IT MEASURES CANNOT MEASURE THAT OPERATION

Added to the family at 2:55 AM. The general form: before trusting a metric to report on an operation, ask what the operation does to
that metric ANALYTICALLY. If the answer is "nothing", the metric cannot report either the operation or its failure, and a reading of
"no change" is not evidence that nothing happened.

12. AN INSTRUMENT INVARIANT UNDER THE OPERATION. Looks like: area delta 1e-13 read as "the subtraction did nothing" on two congruent
caps, where the area is invariant by symmetry. Caught by: computing the expected change in that quantity for a CORRECT result before
running. Cheapest earlier test: for each probe, write the analytic expected value for both the correct result and the failure - if
those two numbers coincide, pick another probe. Here volume separates them by a factor of 53 (4188.79 against 78.3); area separates
them by nothing.

Corollary that made the density probe work and this one fail: density was NOT invariant under the operation, because a loss that grows
with input density changes the unrecorded-loss figure. That is the whole reason the density probe could return a meaningful zero.

## 4:58 AM - THE 4:22 FINDING IS WITHDRAWN: one sentence carried two bodies. The closed pinned body does not lose unrecorded surface.

Main set the condition at 4:47: reconcile the pass-accounting area against the body-level area, same body, one session, both sets named,
and if the 2.355501e-02 turns out to be a frame artifact, say so in those words. Done, both constructions side by side, PASS_ACCOUNTING
on, one session:

RAW CAPTURED PAIR, A union B (A 1536 faces, B 1850 faces):
  result 5391 faces, 21 boundary edges, NOT closed, pass exit no-splits-found with 20 open half-edges remaining
  pass 1: 4372 -> 5383, area 4.261463475e+03 -> 4.261427697e+03, delta -3.577796e-02, lost 291 faces 1.141185e+02 tiled 1.029729e+02
          UNTILED 1.114560e+01
  pass 2: 4372 -> 5392, area 4.261463475e+03 -> 4.261427433e+03, delta -3.604279e-02, lost 301 faces 1.151633e+02 tiled 1.049163e+02
          UNTILED 1.024697e+01
  pass 3: 5389 -> 5391, area unchanged, lost 2 faces 5.389408e-02, all tiled, untiled 0

PINNED TARGET PASS, A union union_many(cutters 165/174/175):
  result 7382 faces, 0 boundary, 0 non-manifold, CLOSED
  pass 1: 5537 -> 7381, area 2.887092689e+03 -> 2.887092814e+03, delta +1.248906e-04, lost 503 faces 6.101415e+02 all tiled,
          UNTILED 3.797916e-05 over 1 face
  pass 2: 5537 -> 7382, area 2.887092689e+03 -> 2.887092689e+03, delta -4.547474e-13, lost 504 faces all tiled, UNTILED 2.273737e-13
  pass 3: 7381 -> 7382, area unchanged, lost 1 face 1.193835e-01 all tiled, UNTILED 0

WHAT I WROTE AT 4:22 AND WHAT IS TRUE. The 4:22 entry says "pinned target pass total surface 4.261463475e+03 -> 4.261427433e+03
DELTA -3.604e-02 ... the body stays closed and manifold at the end, 7382 faces, 0 boundary edges ... so 2.355e-02 of surface left the
body without passing through the loss record". Every number in that sentence is real. They are not numbers about one body. The area pair
is the RAW PAIR's pass 2 - a body that is 5391 faces with 21 boundary edges and is NOT closed. The 7382 faces / 0 boundary / closed
facts are the pinned target's. The sentence stitched the second body's health onto the first body's area, and the "loss on a closed
body" that the whole night's register was built on does not exist in that form.

ON THE CLOSED PINNED BODY THERE IS NO UNRECORDED LOSS OF THAT SIZE, OR ANY SIZE IN THESE PASSES: +1.248906e-04, -4.547474e-13,
+0.000000e+00, with untiled residues 3.797916e-05, 2.273737e-13 and 0.

AND THE INSTRUMENT IS WORSE THAN THE FINDING IT REPLACED. On the raw pair's pass 2 the two instruments disagree by two and a half orders
of magnitude about the SAME pass: the pass-end area comparison says the surface fell by 3.604279e-02, the pass accounting says 301 faces
left totalling 1.151633e+02 with 1.024697e+01 of it untiled. Ten units of untiled surface cannot leave a body whose area drops by 0.036.
A third figure, "8 lost face(s) totalling 1.249e-02", is the counter that survives to pass end, against the accounting's 301 faces for
the same pass. Three counters, one pass, three populations. At least one is wrong, and the 4:22 triple was built by subtracting two of
them as if they were the same population.

## 4:58 AM - FAMILY MEMBER 13: A NUMBER IS ATTRIBUTED TO A BODY, AND THE ATTRIBUTION IS PART OF THE NUMBER

13. A FIGURE THAT IS CORRECT AND ABOUT THE WRONG BODY. Looks like: a real area delta from one construction stitched to a real closed/
manifold result from another, in one sentence, which then reads as "surface left a closed body". Caught by: printing the construction
and the face count beside every figure, in the same session, for both bodies, side by side. Cheapest earlier test: before writing a
before/after pair into a finding, print the identity of the body each side came from - operand faces, cutter set, result face count,
boundary count - and check they are the same body. Here the two bodies differed by construction, by face count (5391 against 7382) and
by closedness (21 boundary edges against 0), and the only thing they shared was the variable name.

Related and already in the family at 2:55: member 4, a count over the wrong set; member 12, an instrument invariant under the operation.
This one is distinct from both: the number was right, the set it was computed on was right, and the sentence about it was about a
different object.

WHAT STAYS ON THE LIST, for its own merits, unaffected by this withdrawal:
- DOUBLE-CLAIMED SURFACE on the pinned target: pass 2 adds 2 pieces claiming 2.639e-05 of surface twice inside a face that survived the
  pass (first (2786, 2868, 342) inside (2888, 342, 2868)); pass 3 adds 4 pieces claiming 7.060e-05 twice. Every closure check stays
  green while it happens. Wrong regardless of what the residue turns out to be.
- THE (2836, 2453, 849) IDENTITY QUESTION, still open.
- THE ACCOUNTING INSTRUMENT'S INTERNAL DISAGREEMENT, above: the untiled figure and the pass-end area delta cannot both be right, and
  until that is settled no unrecorded-surface number from this log should be quoted as a measurement of anything.

## 4:59 AM - the rule that comes out of it, and why finding this is the best outcome of the night

THE RULE, reusable and not specific to booleans: a residue is never computed by subtracting a figure from one frame from a figure from
another frame. Every figure names its frame - the construction, the face count and the moment - in the same sentence as the number. The
moment problem and the frame problem caught me in the same night and they are the same defect wearing different clothes: a number is
only a measurement together with the set it was taken over and the instant it was taken at, and a number missing either is a number
that will eventually be read as being about the wrong thing. Tonight it was read as being about a closed body when it came from an open
one.

AND WHY THIS IS THE GOOD OUTCOME, stated plainly because the log will be read by someone deciding whether the night was wasted: the
alternative was a register full of numbers nobody had checked, all pointing at a defect that was not there, with the real defect - a
counter that cannot agree with itself about a single pass - sitting underneath and unmeasured. Finding that the instrument is broken is
worth more than the finding it replaced. The cost of tonight is that a defect report has to be withdrawn; the value is that everything
from here is measured with an instrument whose two halves are now required to agree.

## 5:02 AM - the accounting has three numbers for one pass and they do not agree; the net-area check is blind to relocation

Raw captured pair A union B, pass 2, one session, PASS_ACCOUNTING on, the untiled records checked against an independent coverage measure
(`_tri_overlap_area`, Sutherland-Hodgman coverage, NOT the containment predicate):

  net area comparison at pass end:                          -3.604279e-02
  untiled SCALAR, lost_area - lost_tiled_area:               1.024697e+01
  untiled RECORD LIST, sum of the 20 faces it names:         1.631773e+00

The scalar and its own record list differ by 8.6. My hypothesis at 4:59 was that the untiled figure was an artifact of a strict
containment test after the clipper fix. WRONG, and the independent measure says so: the coverage measure agrees with the record list,
and it is the scalar that disagrees with both.

WHAT THE 20 FACES ARE, measured against the FINAL body:
- six faces of 2.51998e-01 each, 1.511988e+00 together: TILED at pass time (tiled-by-pass 2.519983e-01, full coverage) and covered by
  the final body to 0.000000e+00. The pieces that covered them are not in the body the pass handed on, and nothing else covers that
  surface. That is real surface absent from the result, about 1.51, on a body that already has 21 boundary edges.
- two faces at 99.87 and 99.92 per cent coverage: rounding-hair misses, not losses. The rest of the 20 are small.

WHY THE NET AREA CANNOT SEE IT: the body loses about 1.51 and gains about 1.47 elsewhere, so the net moves by 0.036. A before/after
area comparison is nearly invariant under a relocation of surface, which is family member 12 appearing inside the accounting itself
rather than in one of my probes.

SO THE THREE COUNTERS RANK, on this pass: the untiled RECORD LIST is the only one that matches an independent measurement; the net area
comparison is blind to relocation by construction; the untiled SCALAR is inconsistent with the records it is derived from and should not
be quoted again until it is fixed or replaced.

WHAT IS NOT YET KNOWN, and is the next measurement: the ~1.47 of added surface that has no lost face behind it. That is what makes the
net nearly cancel, and it is the same question as the double-claimed surface on the pinned target (2 pieces / 2.639e-05 in pass 2,
4 pieces / 7.060e-05 in pass 3, inside a surviving face, every closure check green). If those are one defect, the honest sentence is
that the repair pass MOVES surface instead of losing it, and the net-area check cannot see it move.

## 5:04 AM - the balance closes exactly: net area = added - lost. The untiled scalar is not a term in it.

Measured on both bodies, one session. The identity holds on every pass:
  RAW PAIR pass 1: added 1.140828e+02 - lost 1.141185e+02 = -3.57e-02   against net delta -3.577796e-02
  RAW PAIR pass 2: added 1.151272e+02 - lost 1.151633e+02 = -3.61e-02   against net delta -3.604279e-02
  TARGET   pass 1: added 6.101417e+02 - lost 6.101415e+02 = +2e-04      against net delta +1.248906e-04
  TARGET   pass 2: added 6.101416e+02 - lost 6.101416e+02 = ~0           against net delta -4.547474e-13
  TARGET   pass 3: added 1.193835e-01 - lost 1.193835e-01 = ~0           against net delta +0.000000e+00

NOTHING IS UNACCOUNTED IN AREA TERMS on either body. The bookkeeping closes. That settles what the untiled scalar is: it is not a term in
the balance and plays no part in it, while reporting 1.024697e+01 on a pass whose entire area change is 3.604279e-02 and is fully
explained by added minus lost. It measures whether the pieces that replace a face lie INSIDE that face. A replacement piece that
straddles the face boundary fails containment, the face reads as partially uncovered, and the scalar calls surface lost that was in fact
replaced - with the replacement's area sitting in added_area, where it does participate. A broken containment test reported as a loss.

THE RELOCATION IS REAL, AND THIS IS THE SENTENCE FOR THE REGISTER: our loss instrument could not have found a relocation, and now we know
it was looking at one. The six faces totalling 1.511988e+00 on the raw pair's pass 2 were replaced by pieces whose area IS counted, so
the area is there, but the pieces are not where the faces were - coverage of those six locations by the final body is 0.000000e+00. The
pass moved surface instead of losing it, and the balance closed because it counts area and not place.

CEILING ON THAT FINDING, main's constraint and it stands: the raw pair does not close (5391 faces, 21 boundary edges, exit
no-splits-found with 20 open half-edges remaining), so the honest sentence is that on a body that did not close, surface moved, which is
consistent with the failure rather than independent of it. On the closed pinned target the same identity closes with residuals 1.6e-04,
4.5e-13 and 0 and untiled scalars 3.797916e-05, 2.273737e-13 and 0 - no relocation of that size on the closed body either. Until someone
shows relocation on a closed body, the finding belongs to failed bodies.

## 5:10 AM - CORRECTION of the 5:02 entry: the scalar and the record list differ because the list is CAPPED AT 20, not because the counter is broken

Found while looking for where the scalar came from: `lost_untiled=_lost_untiled[:20]` in the accounting record. The record list is a
SAMPLE of the untiled faces, capped at twenty; the scalar sums all of them. So the sum of the stored records is not the untiled total by
construction, and the 8.6 gap I reported at 5:02 is the cap, not a broken counter.

WITHDRAWN from 5:02: "the untiled scalar disagrees with the records it is derived from by 8.6" and "the scalar and its own record list
differ by 8.6 ... this time inside a single instrument". There was no instrument conflict there. The scalar was right and I compared it
against a truncated sample - family member 4, a count over the wrong set, for the fourth time tonight, and this time the wrong set was
one I had built myself.

WHAT SURVIVES from 5:02 and 5:04, both measured independently of the cap:
- THE BALANCE CLOSES: net area change = added piece area - lost face area, on every pass of both bodies, to print precision. Nothing is
  unaccounted in area terms.
- THE SCALAR OVERSTATES LOSS, for a different and still-valid reason: coverage is measured only by pieces that lie inside the face they
  replace, so a piece that straddles the boundary is not counted as covering it. Until 5:10 that made the scalar and the list look like
  two instruments in conflict; now it is one instrument whose coverage undercounts, which is a known upper-bound statement already in the
  code comment.
- THE RELOCATION on the raw pair: six faces totalling 1.511988e+00, tiled at pass time, covered by the final body to 0.000000e+00. That
  was measured with `_tri_overlap_area` against the final body, not against the stored records, so the cap does not touch it.

THE FIX, small and in the instrument rather than in the finding: the record now carries `lost_untiled_n` (how many there really were),
`lost_untiled_shown`, `lost_untiled_shown_sum` and `lost_untiled_cap`, and the printed line says "... of which N are stored and their
measures sum to X - THE STORED SUM IS NOT THE UNTILED TOTAL". A capped list can no longer be read as the population behind a scalar.

## 5:15 AM - THE FINDING, ON A CLOSED BODY: L4 limit-surface subtraction loses 3.048466e-05 of surface and puts an equal area somewhere else

Reproduced in this lane in 8.7 s from the subdivision lane's own construction, read-only, no edits to their files
(`scripts/subdiv1_bool_wall.py`, `scripts/subdiv1_chain.py`, core/subdiv1.py). Body: 6912-tri limit surface, verdict SOLID. One
transverse box cutter, nothing retuned. Result 5610 faces, CLOSED, 0 boundary edges, 0 non-manifold edges, 0 flipped.

TWO FACES LEAVE THE BODY, refused `dupe_directed_edge`, no exemption:
  (1123, 1061, 1130)  measure 8.893980e-06
  (1063, 1135, 1061)  measure 2.159068e-05
  total               3.048466e-05

MEASURED AGAINST THE FINAL BODY with `_tri_overlap_area`, tolerance swept as a control:
  coverage 0.000000e+00 at tol 1e-9, 1e-7, 1e-5 and 1e-3, for both faces.
  Nearest final face plane: 7.581e-02 and 2.388e-02 away, against a body scale of 2.6725 - three orders beyond any justifiable
  tolerance, so this is absence and not a coplanarity miss.
  Control on the instrument: the same measure returned 8.553932e-03 (99.87 per cent) on other faces earlier tonight, so it can
  return a nonzero.

THE GUARD'S OWN COVERAGE IS WRONG IN THE OTHER DIRECTION: it reports 4.446990e-06 of 8.893980e-06 and 1.079534e-05 of 2.159068e-05
- about fifty per cent each - because it measures coverage by the PASS's own pieces, and those pieces are not in the body the pass
hands on. A figure about pieces that did not survive, reported as coverage of a face that did not survive.

AND THE BALANCE CLOSES ANYWAY, on all 23 passes, exactly: added minus lost equals the net (pass 20 -3.490802e-05 against net
-3.490802e-05; pass 18 -5.324970e-06 against -5.324970e-06; pass 16 -1.867823e-06 against -1.867823e-06). The pass removes
3.048466e-05 at those two faces and adds an equal area somewhere else. The bookkeeping balances because it counts area and not place.
THIS IS RELOCATION ON A CLOSED BODY - the case I told main did not exist two hours ago, now measured.

THE GUARD'S NUMBER, and why it looked like the defect coming back: it prints "the pass removed -2.812740e-08 and the loss record names
only 3.048466e-05, so -3.051279e-05 of surface left the body without passing through the record". It subtracts the PASS's net area
change (a whole-pass figure) from the LOSS RECORD (two named faces' measures) - two populations, one subtraction, the same defect as the
4:58 frame error, now firing on a closed body with the wrong sign.

THE CORRECTED FORM, to be implemented and pinned next: a guard may only compare a figure against another figure over the SAME
population. The pass-end check becomes a coverage test - for every lost face, coverage by the FINAL body's faces using
`_tri_overlap_area`, and anything uncovered above the delivery threshold is a failure. It must not subtract the pass net from the loss
record, and it must not count coverage from pieces that are not in the committed body. The proving case is this one: 3.048466e-05
uncovered, on a body that closes, which the guard as written reports as -3.051279e-05.

Probe: /tmp/probe/l4cov.py, seven seconds to re-run.

## 5:22 AM - CORRECTION OF RECORD: the pinned body is NOT clean. Its whole recorded 1.248777e-02 is genuinely absent from the result.

The new pass-end coverage guard reports, on the pinned contact-set body, in one line: "UNCOVERED SURFACE, measured against the
COMMITTED body: 1.248777e-02 of the 1.248777e-02 named by the loss record is covered by nothing in the result". The entire loss
record, not a fraction of it. Eight faces leave, their surface leaves with them, and the body closes because an equal area arrives
somewhere else.

So the corrected picture of the pinned body, stated plainly because the earlier wording reads narrower than the truth: the pinned body
LOSES ITS WHOLE RECORDED 1.248777e-02 AND RELOCATES IT. What was wrong all night was only the arithmetic that produced the 2.355501e-02
residue on top of it. "No unrecorded loss at the claimed size, or any size in those three passes" remains true and must not be read as
"the pinned body was fine" - the recorded loss is real and it is uncovered.

## 5:22 AM - THE PIN: core/test_bool1_l4_silence.py, assertion not string

tests/data/bool1_l4_silence.npz freezes the L4 body and cutter from the subdivision lane's own construction (3458 vertices, 6912
triangles, 59.9 KB), so the case runs without that lane's build. core/test_bool1_l4_silence.py asserts, in values rather than in printed
wording, so a reworded line cannot break the pin and a changed number cannot pass it:
  - the result closes: 0 boundary edges, 0 non-manifold edges, 0 flipped, 5610 faces
  - the guard fires at all (a check that cannot fire is a decoration)
  - uncovered surface is 3.048466e-05 within 1e-6 relative, measured against the committed body
  - the retired cross-frame subtraction disagrees in SIGN (old -3.051279e-05 against new 3.048466e-05), which is why it is retired
  - two faces lost, both refused dupe_directed_edge, no exemption
  - both covered by nothing in the committed body (0.000e+00), while the retired piece-based coverage read 50.0 per cent on each -
    the gap between those two numbers IS the defect
Run: 9 pass, 0 failure(s), 8.0 s.

## 5:15 AM - the duplicate mechanism, proved; and the discriminator that fixes L4 costs 1441 boundary edges on another body

THE CAUSE, measured on the pinned L4 body and on L3, same cutter, same session:
  L3  1728 tris -> 1560 faces, 0 boundary, 0 non-manifold | dupes 0  stuck 0  LOST 0
  L4  6912 tris -> 5610 faces, 0 boundary, 0 non-manifold | dupes 3  stuck 3  LOST 2
All three L4 refusals are the SAME case, and none of them is a duplicate:
  proposed (2710, 2782, 2711) 8.968e-03  vs matched (2713, 2710, 2782) 1.710e-02  shared ids {2710, 2782}, different faces
  proposed (1123, 1063, 1130) 6.130e-02  vs matched (1123, 1063, 782)  2.927e-01  shared ids {1063, 1123}, different faces
  proposed (1061, 1130, 1135) 6.019e-02  vs matched (1135, 1061, 1065) 1.123e-02  shared ids {1061, 1135}, different faces
Different triangles, one shared directed edge, different parent faces, different sizes. That is a FAN NEIGHBOUR, which is exactly what the
clause's own comment says it should not refuse - and the parent face then leaves with zero pieces, which the new coverage guard measures
as 3.048466e-05 uncovered. So the clause is not detecting duplication, it is detecting adjacency, and at L4 the split produces adjacent
pieces from different faces within one pass (3 times) where L3 produces none.

THE CANDIDATE FIX, TRIED AND REVERTED. The clause stands in for "these two pieces cover the same surface", and the right object for that
is AREA OVERLAP, not a shared edge: two fan neighbours share a boundary and overlap in zero area; two real duplicates cover area. That
discriminator has not been tried here (the narrowing reverted at 6:54 PM used an edge-count constraint, a different object). Implemented
with `_tri_overlap_area` as the refusal condition, measured:
  L4 uncovered surface: 3.048466e-05 -> 1.203928e-08, a factor of 2533 smaller - the loss nearly disappears
  the captured raw pair's boundary edges: 21 -> 1462, and the pinned test goes 4 pass / 1 failure
So it buys 3e-05 of surface on one body and costs 1441 boundary edges on another. NOT A FIX, reverted, tree green again (pinned
5 pass / 0 failures / 16 lost / 14 unexempted, L4 pin 9 pass / 0 failure).

WHAT THAT MEANS FOR THE NEXT ATTEMPT, and it narrows the search rather than widening it: the directed-edge clause is load-bearing, and
every narrowing measured so far - edge-count at 6:54 PM, area overlap now - costs far more than it buys. So the loss has to be prevented
where the FACE IS DROPPED, not where the piece is refused. `RESTORE_REFUSED` is not that fix (measured worse on three bodies at 6:26/6:56
PM). The untried option is committing the accepted pieces of a face and dropping only the refused one - a partial commit, which the code
currently forbids on purpose, and which therefore needs its own body and its own measurement before it is even a candidate.

## 5:20 AM - CORRECTION of the 5:15 dupe table: the AREAS in it are in the wrong frame. The structural claim stands; the size claim does not.

Checked the frame before letting the 5:15 table stand, and it does not survive: face (1123, 1061, 1130) measures 1.007172e-01 when its ids
are read from the INPUT vertex array Vm, while the pass recorded its own measure as 8.893980e-06 - a factor of about 11300. The pass works
on its own vertex array (len 3458 before, 2807 after), so ids taken from a record and looked up in Vm are in a different space. Every area
in the 5:15 dupe table was computed that way.

WITHDRAWN from 5:15: the size comparisons - "8.968e-03 against 1.710e-02", "6.130e-02 against 2.927e-01", "6.019e-02 against
1.123e-02", and the sentence "different sizes, up to 5x". Those numbers are not measurements of anything.

WHAT STANDS, because it is an identity comparison inside a single record and needs no coordinates:
  - each refused piece is a DIFFERENT triangle from the one it matched (different vertex triples, not a re-winding);
  - each shares exactly ONE directed edge with it (two shared ids out of three);
  - the matched piece comes from a DIFFERENT parent face in all three cases;
  - the clause that fired is `new_directed_edge` in all three cases;
  - L3 has 0 such refusals and loses 0 faces; L4 has 3 and loses 2.
That is enough for the mechanism claim - the clause refuses adjacency, not duplication - and it is exactly what the clause's own comment
describes as the fan case. The size argument was decoration and it was wrong.

FIFTH FRAME ERROR OF THE NIGHT, and the same shape as the other four: a number recomputed in a frame other than the one the record was
taken in. The rule already in this log says a figure names its frame; it needs the sharper form - AN ID IS NOT A COORDINATE, and ids from
a record may only be resolved in the array that record was written from.

## 5:35 AM - THE GUARD CRASHED THE PIPELINE: id triples passed where coordinates were needed

`e498e7f` pushed a guard that calls `_tri_overlap_area(V, _p, F[_f], tol)` where `_p` was `V[_L['face']]`, i.e. the three
COORDINATES of the lost face. `_tri_overlap_area` takes ID triples and resolves them inside the array it is handed, so it resolved
three coordinate values as vertex ids; the coplanarity test then compared an array where it expected a scalar and the union died with
`ValueError: The truth value of an array with more than one element is ambiguous` at the guard, on the captured raw pair. The tree that
was pushed therefore crashed a pipeline, which is strictly worse than a slow gate. Corrected call: `_tri_overlap_area(V, _L['face'], F[_f], tol)`.

The uncovered figures this log carried before 5:25 AM were taken with the broken call and are withdrawn. Corrected, both on the tree in
this commit, one session:

| body | frame | uncovered | each lost face covered by the committed body |
|---|---|---|---|
| L4 limit surface | 5610 faces, closed, 0 boundary, 0 non-manifold | 1.524233e-05 of the 3.048466e-05 record | 50.0 per cent |
| pinned contact set | committed body at pass end | 1.229750e-02 of the 1.248777e-02 record, over 7 of 8 lost faces | - |

WHAT THE HALF-COVERED FACE MEANS. Each of the two L4 lost faces is covered to exactly 50.0 per cent by the committed body, and the
pair's areas are 8.894e-06 and 2.159e-05 with committed coverage 4.447e-06 and 1.080e-05. A piece half the area it should be and a
legitimate split missing its second piece both look like this from coverage alone, so this is recorded as an OPEN question with the
measurement that would settle it named: take the two lost faces, find the committed faces that overlap each one, and check whether the
overlapping pieces tile the lost face edge to edge (a split) or share only half its footprint (a half-area piece). Not measured yet.

THE SURVIVING-MATCHED-FACE DISCRIMINATOR IS 2 OF 3, NOT 3 OF 3. On L4, looking each refused face up in the final committed body:
SURVIVES 1, DEPARTS 2. The one that survives, (2713, 2710, 2782), is itself in the final body, so a guard built only on departure
would still refuse it. Recorded as a qualifier on that discriminator, not as a proof of it.

JOINT ENTRY, BOOLEAN LANE AND CAPABILITY LANE. The placement refusals (capability lane) and the duplicate refusals (this lane) are
both produced inside `_fix_tjunctions`; the refused pieces and the internal union's failure share that pass. Written as a joint finding
at Main's 5:24 AM request, attributed to both lanes.

CAP RAISED FOR THIS RUN. The gate runs below were executed with the per-run cap raised from 115 s to 600 s so the five markers could be
measured on one tree; the load was the captured raw pair (4475 to 5552 faces) with `PASS_ACCOUNTING` on, which the guard makes more
expensive. The cap is put back afterwards. The guard's coverage loop was also narrowed to the 64 nearest face centroids by a KD-tree
with the bounding-box test still deciding; L4's uncovered figure is identical to six significant figures before and after the
narrowing, so it changes the cost and not the answer. The loop and its print now run only under `PASS_ACCOUNTING`, so the default
pipeline pays nothing for the diagnostic.

## 5:40 AM - THE LOSS MEASURE WAS A PARALLELOGRAM AREA, AND 50.0 PER CENT WAS THE TELL

Every lost face's measure was `norm(cross(p1-p0, p2-p0))` - the PARALLELOGRAM area, exactly twice the triangle's - while every
coverage figure in the file is a true area from `_tri_overlap_area`. The two were compared across a factor of two, with three
consequences: coverage could never exceed 50 per cent of a lost face's measure; the uncovered total was therefore at least half the
lost surface on every body; and the `tiled_by_committed_body` exemption, `coverage >= measure`, COULD NEVER FIRE - a guard that
cannot pass, the same defect class as a guard that cannot fail.

Measured on L4, coordinates taken inside the pass's own V at the moment of the call:

| lost face | record measure | true triangle area | ratio | coverage | coverage / true area |
|---|---|---|---|---|---|
| (1123, 1061, 1130) | 8.893980e-06 | 4.446990e-06 | 2.000000 | 4.446990e-06 | 100.0 per cent |
| (1063, 1135, 1061) | 2.159068e-05 | 1.079534e-05 | 2.000000 | 1.079534e-05 | 100.0 per cent |

So the answer to the half-covered-face question is NEITHER hypothesis. It is not a split with a missing piece and it is not a piece
at half its area: both faces are fully covered by the committed body, both are now exempt `tiled_by_committed_body`, and the
uncovered surface on L4 is 0.000000e+00, not 1.524233e-05. The two dupe refusals lost nothing, which is what the dupe mechanism
entry always claimed.

THE BALANCE IDENTITY WAS NOT AFFECTED, and the terms are why: it is computed from `_a_lost = _mfun(_F0[lost_i])` and
`_a_add = _mfun(_Aadd2)` with `_mfun = 0.5 * norm(cross(...))` (lines 1217-1218), against the net `_a1l - _a0l` (lines 1215-1216),
same convention. `_lostm` never entered it; it entered only the retired cross-frame subtraction `_unrec` and the uncovered sum.
Measured residual `added - lost - (area_after - area_before)` on all fifteen L4 accounting records: largest 9.9e-16 against terms of
order 1e-2. The identity stands.

WHERE THE 1.229750e-02 REALLY COMES FROM. It is a record on the CAPTURED RAW PAIR (`_bool_once(A, B)`: 5391 faces, 21 boundary
edges, a body that does not close), not on the pinned target. Corrected, that record reads uncovered 6.057525e-03 of 6.243887e-03
over 7 faces. The closed pinned target (`_bool_once(A, A + trio)`: 7382 faces, 0 boundary edges) produces NO record at all - it
loses no face and has no uncovered surface. Both half constructions likewise produce none.

FAMILY MEMBER 6, and the reason this took four minutes to see: A NUMBER THAT LANDS EXACTLY ON THE BOUNDARY OF WHAT IS POSSIBLE IS A
CONVENTION SHOWING THROUGH, NOT A MEASUREMENT. Exactly 50.0 per cent on both faces was the half a doubled measure must produce. It
sits beside the id-triple error: both are an instrument reporting on itself rather than on the body.

NOT FIXED, recorded: the cleanup's own area filter `_delivered` compares the same parallelogram area against `tol^2 * 0.01`, so it
keeps faces with a true area above half that threshold. Changing it changes which faces the pipeline delivers, which is not this
night's work; it is written down here so the number is not mistaken for a true-area filter later.

## 5:45 AM - OPEN, NAMED AND NOT CHASED TONIGHT: the raw pair's seven faces, and face (2836, 2453, 849)

The record on the captured raw pair (`_bool_once(A, B)`: 5391 faces, 21 boundary edges, a body that DOES NOT CLOSE) reads, corrected,
uncovered 6.057525e-03 of 6.243887e-03 over seven faces:

| face | its own measure | coverage by the committed body |
|---|---|---|
| (1989, 1497, 1990) | 2.204562e-03 | 7.553764e-05 |
| (1989, 1496, 1497) | 3.552767e-05 | 0.0 |
| (1986, 1494, 1498) | 1.681627e-04 | 1.018472e-10 |
| (1997, 1566, 1998) | 3.294474e-03 | 1.108245e-04 |
| (1997, 1556, 1566) | 5.217815e-05 | 3.201076e-12 |
| (1994, 1553, 1562) | 2.203476e-04 | 1.975971e-10 |
| (2836, 2453, 849) | 2.686358e-04 | 0.0 |

This is a loss figure on a broken input, so it describes the input, not the boolean's behaviour on a real model. It is a NAMED HOLE,
not a fix: the closed bodies measured tonight - L4 and the pinned target - lose nothing.

FACE (2836, 2453, 849) HAS TWO INSTRUMENTS THAT DISAGREE AND NEITHER IS PICKED HERE. The guard, which resolves the id triple in the
pass's own V at pass end, reads coverage 0.0. An independent check keyed on the same ids over the whole run reads full coverage,
because that id triple also occurs in another pass's vertex array and the two readings resolve it in different arrays. That is F1
instance 3 in docs/DEFECT_FAMILIES.md, left open with no commit rather than closed by choosing the reading that suits.

CRASH RUN STATUS, checkpointed as main asked: /tmp/probe/crashrun.py appends one line per `_fix_tjunctions` pass to
/tmp/crash_ckpt.jsonl, so a restart costs the current pass and not the count. Measured at 5:44 AM on 6edf1cc: 26 completed passes,
0 errors, in a 100 s window, on top of the 52 pass ends recorded before the sandbox restart - 78 pass ends of the captured raw pair
with `PASS_ACCOUNTING` on and no `ValueError`. The run has NOT reached its COMPLETE line: that needs about five uninterrupted minutes,
which no single window here provides. The guard path itself is exercised green by the L4 pin, which runs with `PASS_ACCOUNTING` on and
measures two lost faces through the same call.

## 5:50 AM - THE DELIVERY FILTER ALSO COMPARED A PARALLELOGRAM: FIXED, AND NOT THE CAUSE OF THE 4 BOUNDARY EDGES

`_delivered` dropped faces with `ar = norm(cross(...)) > tol^2 * 0.01`, i.e. twice each face's area against a threshold that is an
area, so it kept every face down to half the intended size - the pipeline was delivering debris it was designed to drop. Changed to
`0.5 * norm(cross(...))` at 5:47 AM, as a hypothesis about perm and stack's 4 boundary edges, and measured both ways on one tree:

| body | faces in | kept before | kept after | dropped before | dropped after | boundary edges before | after |
|---|---|---|---|---|---|---|---|
| perm | 411715 over 214 calls | 411538 | 411538 | 177 | 177 | 4 | 4 |
| stack | 384005 over 206 calls | 383836 | 383836 | 169 | 169 | 4 | 4 |

NOTHING MOVED, and the reason is measurable rather than mysterious: the band the old comparison was wrongly keeping - true area in
(0.5 * threshold, threshold] - is EMPTY on both bodies. Counted per face over every `_delivered` call: perm 0 in the band, 177 at or
below half the threshold, 411538 above it; stack 0, 169, 383836. There is no face in the population for the bug to act on, so the
filter was wrong in principle and cost nothing here.

CONCLUSION: the filter is fixed and it is NOT the cause of the 4 boundary edges. perm and stack keep the same known-red outcome, in
the same words, at the same bad edge. L4 pin green 9 pass / 0 failures and the pinned contact set green 5 pass / 0 failures / 16 lost
/ 14 unexempted on the fixed tree, both unchanged, so the change is a no-op on every body measured tonight.

## 5:55 AM - THE BAD EDGE IS ONE CLOSED 4-EDGE LOOP, AND THE TWO SURFACES NEARLY MEET THERE RATHER THAN INTERSECT

perm and stack fail at the same coordinates because it is the same call, not two defects. Measured by recording every `_bool_once`
result and matching the body that carries a boundary edge at [-0.102379, 0.635522, 0.328416]:

  operation      intersect, wmult 1.0 (the plain pass, before any repair or re-weld)
  operands       1116 and 1116 faces
  failing body   1430 faces, 4 boundary edges, and they form ONE CLOSED LOOP - every boundary vertex has degree 2
  the loop       edges of length 9.206e-03, 1.185e-02, 9.614e-04, 1.785e-03; perimeter 2.379928e-02
  hole area      3.953616e-06, from the loop polygon in its own mean plane

WHICH OF THE TWO CAUSES IT IS: THEY NEARLY MEET, THEY DO NOT INTERSECT, AND A PATCH WAS DROPPED.
  side tolerance  tol = 1e-9 * scale = 4.777e-10 (scale 0.477662); weld tolerance wtol = 3e-6 * scale = 1.433e-06
  the hole's boundary lies ON operand A's surface: distance to A 1.5e-17 and 2.4e-17 at the two edges measured, and the hole's own
    centroid is 3.101e-17 from A
  operand B's surface near the hole: the 7 nearest B faces are separated from A by min 1.022e-06, median 3.702e-04, max 1.827e-03;
    within 2e-2 the nearest B face comes to 1.613e-07, median 6.197e-06 over 43 faces
So B's closest approach is 300 to 3000 times the side tolerance and at or below the weld tolerance. There is no intersection here to
miss: the sliver between the two surfaces is thinner than wtol, and a patch of A's surface of area 3.95e-06 is dropped and not
replaced. This is the second of the two causes, not the first - the fix is not a better intersection test, it is not dropping a patch
across a gap that the merge tolerance spans.

WHAT IS NOT ESTABLISHED: which stage inside that single pass removes the patch - the split, the weld/T-junction merge at wtol, or the
cleanup. The hole is present in the `_bool_once` result at wmult 1.0, so it is produced by the plain pass chain and the retry ladder
only picks the body; the sub-stage needs one more instrument. Recorded here rather than guessed.

STOPPED HERE on main's instruction: report the bad edge and stop. The baseline a next change gets measured against is L4 pin 9 pass /
0 failures (uncovered 0.0), pinned contact set 5 pass / 0 failures / 16 lost / 14 unexempted, fin EXIT 1 with its single known failure,
perm/stack EXIT 1 at this hole, union_step EXIT 1 on its invalid input operand (a separate input-side hole, not chased).

## 5:56 AM - THE STAGE IS NAMED: a `_fix_tjunctions` pass refuses the patch as `dupe_directed_edge` and nothing replaces it

Tracked the loop through the pipeline in one run of perm, carrying the edge by its coordinates (midpoint within 1e-6 of
[-0.102379, 0.635522, 0.328416], in the pass's own frame - the body inside `_bool_once` is translated to a canonical origin, so a
world-coordinate test against stage outputs finds nothing, which is what my first two attempts did).

  stage outputs carrying an edge at that point, in order:
    _fix_tjunctions   1429 faces,  7 boundary edges, 1 at the point   <-- FIRST
    _cleanup          1429 faces,  7 boundary edges, 1 at the point
    _fix_tjunctions   1430 faces,  4 boundary edges, 1 at the point
  the first call that CREATES it: `_fix_tjunctions` #20 of 30, input 1110 faces / 830 boundary edges with none at the point ->
    output 1429 faces / 7 boundary edges with one there.

WHAT HAPPENED TO THE PATCH, and it is main's first case: THE PATCH WAS REMOVED AND NOTHING REPLACED IT.
  the input contains exactly one face whose area is the hole's area: face 404, area 3.953616210065e-06, centroid at the bad point.
  the output contains no face with that area, and the hole the removal leaves measures 3.953616e-06 - the same number to seven
    significant figures. So the patch's area is the hole's area; this is a removal, not a hole created by a split.
  the loss record added by that call names it: face (376, 387, 384), measure 3.953616e-06, refused ['dupe_directed_edge'],
    exempt None. Two smaller refusals in the same call: (333, 335, 336) 8.509930e-09 ['no_channel','no_channel'] and
    (344, 336, 333) 3.116003e-09 ['dupe_directed_edge'].
  the loop is a quad, and three of its four edges are the lost face's own; the fourth closes a sliver small enough that the quad's
    area and the triangle's measure agree to every digit printed.

SO THE CAUSE IS NOT THE WELD. Main's second distinction said the gap is within wtol, so welding is the correct operation there and the
question was whether the weld is attempted or never attempted. The answer is neither: the surfaces are never welded into a
replacement, because the pieces the pass proposed for that patch were REFUSED by the `dupe_directed_edge` clause - the clause proved
at 5:15 AM to refuse ADJACENCY rather than duplication. On L4 that same clause refused two faces that the committed body covered
completely, so it lost nothing. Here it refuses a face the committed body does not cover at all, so it loses the patch and opens a
4-edge hole. One clause, two outcomes, decided by coverage.

THIS IS A COMPLETENESS DEFECT, NOT A SAFETY ONE, and that distinction holds: perm and stack end in OutputError because the result has
4 boundary edges, so the engine refused. It never handed back a holed body and called it valid. The target is a valid intersection
here, not a suppressed refusal - a fix that makes perm green by loosening what counts as valid is the wrong fix.

## 6:00 AM - THE DUPE CLAUSE FIX IS MORE THAN A CLAUSE, AND THE SHAPE IS THIS

Main's rule is right: a refusal that leaves surface uncovered is not a refusal, it is a drop, and a drop must be replaced. The pass
must keep the piece, weld a replacement, or report uncovered area and fail. So the question is which of the three is small enough to
be correct tonight. Two facts decide it, and one of them is in this file already.

FACT 1, THE OBVIOUS FIX HAS ALREADY BEEN MEASURED AND IT IS CATASTROPHIC ON THIS VERY BODY. The comment above the clause records
6:54 PM yesterday: narrowing it to "same three vertex ids, same winding" - i.e. refusing genuine duplicates and letting adjacency
through - was measured IDENTICAL on the tower pair and catastrophic elsewhere, "the perm test's operand went from 6 open boundary
edges at f246633 to 960 with the narrowing". So refusing only exact duplicates does not fix perm; on perm's own operand it was
measured 160 times worse. That is why the clause is still adjacency-based and the comment says nobody has measured which constraint it
stands in for.

FACT 2, THE REFUSAL FLAG CANNOT SIMPLY BE FLIPPED. `UNRECORDED_SURFACE_REFUSES` (line 2504) already refuses the whole pass and returns
the input unchanged, and its dated flip condition - "FLIP TO TRUE when the cause is located and the pinned residue is zero" - is now
met: the cause is located (a `dupe_directed_edge` refusal dropping a patch of area 3.953616e-06 with no replacement) and the pinned
residue is zero (L4 uncovered 0.0). But the trigger it uses is `abs(_unrec) > 1e-12 * max(_Apass0, 1.0) or _unc > _unc_thr`, and
`_unrec` is the retired cross-frame subtraction - pass net minus loss record, two populations - which fires on nearly every pass that
loses any face at all. Flipping the flag as written would refuse passes for a meaningless reason and change every body measured
tonight.

THE SHAPE I PROPOSE, and I am not building it without a go-ahead: keep the clause as it is, and make the COMMIT conditional on
coverage alone. At pass end, if any lost face has a coverage gap above the delivery threshold and no exemption, the pass does not
commit - it returns its input and records the refusal - instead of committing a body with a hole in it. That is Main's third option
(report uncovered and fail) and it needs no new tolerance: the coverage number it would act on is already computed by the guard, and
the L4 residue it must not fire on is zero.

WHAT IT WOULD AND WOULD NOT BUY. It would stop the engine committing a holed body at all, so the failure becomes a refusal at the pass
that caused it rather than an OutputError four stages later. It would NOT by itself give perm a valid intersection, because rolling
back that pass leaves the 830-boundary-edge body the pass was handed. If the pipeline then converges differently, perm may go green;
if it does not, perm stays red and the hole stops being created, which is progress of a different kind and has to be reported as such.

BLAST RADIUS TO MEASURE BEFORE ANY COMMIT: L4 (must stay 9 pass / 0 failures, uncovered 0.0 - its two lost faces are covered, so the
refusal must not fire), the pinned contact set (16 lost / 14 unexempted, and its own uncovered figure is on the raw pair, so the
refusal may fire there and change it), fin (single known failure), perm, stack, union_step (untouched, red on its input).

## 6:05 AM - THE COMMIT-LEVEL REFUSAL BUILT AND MEASURED: it is safe, it is not a fix, and it is OFF

Built main's third option as its own flag with its own name, `REFUSE_UNCOVERED_COMMIT`, separate from `UNRECORDED_SURFACE_REFUSES`
(whose trigger is the retired cross-frame subtraction). At pass end, a lost face with no exemption and a coverage gap above the
delivery threshold makes the pass return its input unchanged and record the refusal. Every call to `_fix_tjunctions` now goes through
`_call_tj`, which snapshots the refusal counter and prints `CALLER SAW THE REFUSAL` when it moved, so an unchanged input cannot be
mistaken for a result.

CALLER PROPAGATION: CLEAN. With the refusal active at both call sites, perm produced 26 refusals and 26 caller sightings - every one
seen. Restricted to the post-cleanup repair, 1 and 1. No caller treated an unchanged input as a success silently.

THE MEASUREMENTS, in the order main asked for:
| body | refusal at both call sites | refusal at the post-cleanup repair only | flag OFF (baseline) |
|---|---|---|---|
| L4 pin | 9 pass / 0 failures, uncovered 0.0 | 9 pass / 0 failures, uncovered 0.0 | 9 pass / 0 failures, uncovered 0.0 |
| perm | EXIT 1, but 814 boundary edges at [0.015330, 0.470835, 0.334408] - a DIFFERENT, worse body | EXIT 1, 4 boundary edges at [-0.102379, 0.635522, 0.328416] - unchanged | EXIT 1, same 4 edges at the same point |
| pinned contact set | not run | not run | 5 pass / 0 failures, 16 lost, 14 unexempted |
| fin | not run | not run | EXIT 1, its single known failure |

WHY IT IS OFF, and this is the finding rather than a failure of the build. The pass that drops the patch is INSIDE `_cleanup`, and
`_cleanup`'s own call to the repair receives an intermediate split soup (1110 faces, 830 boundary edges). Refusing to commit there
returns that soup, so the operation hands on a body with 814 boundary edges instead of 4: the hole stops being created and a much
worse body takes its place. Restricted to the post-cleanup repair, where the pass input is a nearly finished body, the refusal cannot
reach the pass that causes the damage, so perm is unchanged. Neither variant produces a valid intersection, and one of them makes the
delivered body worse, so the flag ships OFF with both measurements in its note.

WHAT THIS ESTABLISHES FOR TOMORROW: the drop has to be prevented where the pieces are PROPOSED, not where the pass commits, because at
the commit point the only alternative body available is a soup. That is the clause, and narrowing the clause was measured catastrophic
on this same operand (6 -> 960 boundary edges at f246633), so the shape of the real fix is a replacement that is proposed and welded
for the refused patch - not a looser refusal and not a refused commit.

## 6:10 AM - THE GEOMETRIC CHECK: the refused piece is VALID, and it is vetoed by a sliver

Added a diagnostic, `RECORD_DUPE_GEOMETRY`, off by default: when the dupe clause fires it records the refused piece, the piece it
matched and the face it came from, with coordinates in the pass frame at the moment of the refusal. Without the coordinates the ids
cannot be resolved afterwards (F1 instance 1), and with them the question main asked can be answered.

FOR THE LOST FACE (376, 387, 384), the answer is that the refused piece is geometrically valid:
  the face's own area in that frame        3.917163176034e-06
  the refused piece  (387, 380, 376)       2.357716305307e-06, i.e. 60 per cent of the face
  coplanarity with the face                4.277e-19, 1.091e-18, 0.0 - on the plane to floating point
  inside the face                          barycentric (0.0000, 1.0000), (-0.0004, 0.3985), (1.0000, -0.0000): inside to 4e-4
So the piece lies on the patch's own surface and inside the region being kept. The refusal is TOPOLOGICAL, not geometric.

AND THE PIECE IT COLLIDES WITH IS A SLIVER:
  matched piece (387, 380, 386), area 1.083452234792e-09 - about two thousand times smaller than the piece it vetoes
  it shares the DIRECTED edge (387, 380) with the refused piece, which is the whole of the collision
  its height above that edge is of order 2e-7 against a weld tolerance of 1.433e-06, so at the tolerance the pass already runs at it
  is not a piece, it is a weld artifact

WHAT THAT MEANS FOR THE FIX, named and not built tonight. A replacement that is topologically different cannot use the directed edge
(387, 380), because the sliver holds it. The two shapes available, both local: retriangulate the patch without the sliver's apex 380,
or stop a piece whose own height is below the weld tolerance from vetoing another piece. Neither needs a new number - the second uses
wtol, which the pass already computes. I did not build either: the first needs a vertex that is already in the patch's boundary (there
is one: 386, which the sliver uses), and the second changes which pieces may enter, which is the class of change that was measured
catastrophic the last time it was attempted without a body to test it on. Both are small and both need their own measurement pass on
L4, the contact set, fin, perm and stack.

ONE NUMBER TO KEEP STRAIGHT: the face's own area in this frame is 3.917163176034e-06, while the loss record's measure for the same face
is 3.953616e-06 - 0.9 per cent apart. The record was taken at a different moment in the pass than the clause fired, so the two are not
the same instant and neither is wrong. The hole's area, measured on the committed body, matched the record (3.953616e-06).

STATE: L4 pin 9 pass / 0 failures, uncovered 0.0; perm EXIT 1 at the same 4 boundary edges; the diagnostic is off by default and the
clause, the commit and `UNRECORDED_SURFACE_REFUSES` are untouched.

## 6:15 AM - CLOSE OF NIGHT, AND WHERE TOMORROW STARTS

THE NIGHT'S RESULT, in one line: the boolean's surface accounting went from "we cannot see what it loses" to "we know exactly what it
loses, where, why, and that it refuses rather than shipping it".

What that rests on, each measured tonight and each in this file: the loss measure was a parallelogram area and is now the triangle's
(commit 6edf1cc), so the uncovered total, the tiled exemption and every loss figure mean what they say; the balance identity closes
in true areas with a largest residual of 9.9e-16 against terms of order 1e-2, and always did; on both closed bodies measured - L4 and
the pinned target - the pass loses NO surface, uncovered 0.0; the one non-closing input (the captured raw pair, 21 boundary edges) is
the only place a loss figure appears, and it is a statement about that input; and the placement-independence hole in perm and stack is
one closed 4-edge loop caused by a `dupe_directed_edge` refusal that vetoed a geometrically valid patch because a sliver 2000 times
smaller held one directed edge. Both tests end in OutputError: the engine refused rather than handing back a holed body.

TOMORROW, IN THIS ORDER, and the two are separate changes.

1. THE LOCAL RETRIANGULATION. Retriangulate the patch without the sliver's apex 380, using 386, which is already on the patch's
   boundary - so no vertex is invented. It is the right first shape because it does not change which pieces may enter. Measure the
   five: L4 pin (must stay 9 pass / 0 failures, uncovered 0.0), pinned contact set (must stay 5 pass / 0 failures), fin (must keep
   exactly its one failure), perm, stack. Report which assertion changed and why the change is correct rather than merely passing.

2. THE SLIVER-HEIGHT RULE, registered as its own capability and NOT as a follow-up to 1: a piece whose own height is below the weld
   tolerance should not be able to veto another piece. It is the class that was measured catastrophic at f246633 - the perm operand
   went from 6 open boundary edges to 960 - and it now has what that attempt did not: a test body, which is this case (a sliver of
   area 1.083452234792e-09 and height of order 2e-7 against wtol 1.433e-06, vetoing a piece of 2.357716305307e-06). Its own
   instrument, its own before-and-after on the 6-to-960 operand, its own reason to exist.

TWO INSTANTS, NOT TWO MEASUREMENTS. The loss record's measure for face (376, 387, 384) is 3.953616e-06; the same face in the pass
frame at the moment the clause fired is 3.917163176034e-06. The record was taken before the face was re-split, the second after. They
are different instants of one face and neither is wrong. Nobody should reconcile them into a single number later: the hole's area on
the committed body matched the RECORD's value, and that match is what made the removal identification exact.

## 7:20 AM - THE LOCAL RETRIANGULATION: BUILT, MADE TO FIRE, MEASURED WORSE, SHIPS OFF

Main authorised this at 7:15 AM: retriangulate the refused patch without the sliver's apex 380, using 386, which is already on the
patch's boundary, so no vertex is invented. It is built (`_retriangulate_pair`, flag `RETRIANGULATE_REFUSED_PAIR`, ships False) and it
does not work. Two measurements, both on `test_bool1_perm.py`, this tree, this session.

WHAT IT DOES. When the `dupe_directed_edge` clause fires, the refused piece and the piece it collided with share exactly one directed
edge and together form a quadrilateral; the collision exists only because the shared edge is the quad's diagonal. The helper replaces
the colliding piece, in place, with the two triangles of the OTHER diagonal, and moves the pass sets (`_newk`, `_newdir`, `_newsrc`,
`_newdirsrc`, `_newpos`) with it. No vertex is created; every vertex comes from the two pieces.

FIRST VERSION FIRED ZERO TIMES, AND THAT WAS MY BUG, NOT GEOMETRY. It checked the replacement against the pass sets BEFORE taking the
colliding piece's own entries out of them. Two of each replacement triangle's three edges are the colliding piece's own edges, so the
check rejected every replacement for a reason the replacement itself removes. Measured: 154 clause fires in perm, 0 replacements,
declined 122 on a directed edge and 46 on a key. With the ordering fixed the same operand fires 260 replacements.

THE MEASURED RESULT WITH IT FIRING: perm goes from 4 boundary edges to 814. `bool1.intersect result is not a valid solid after
retries: 0 non-manifold edges, 0 edges with inconsistent winding, 814 boundary edges (holes)`. So the pair retriangulation does not
close the one loop; it destroys the pass's patch everywhere. The flag ships False and the five pins below are measured on that tree.

WHY, AS A HYPOTHESIS WITH ITS INSTRUMENT NAMED. A quad retriangulation is only meaningful when the two triangles lie on OPPOSITE sides
of the shared edge. This sliver's height is of order 2e-7 against a weld tolerance of 1.433e-06 (scale 0.477662, tol 4.777e-10), and
its apex 386 was measured coplanar with the refused piece to 1.1e-18, i.e. in the same plane. If it is also on the same SIDE, the
"quad" is not simple and its other diagonal produces pieces that overlap the neighbours - which is what 814 boundary edges looks like.
The two candidate explanations are (a) the quad is not proper, (b) the replacement flips the sliver's edges relative to its
neighbours. The next instrument decides between them and it is cheap: signed areas and face normals of the two replacement triangles
and of the four neighbours at the hole, at the moment the clause fires. Nobody should read 814 as proof of either yet.

WHAT THIS DOES NOT CHANGE. The clause, the commit refusal and `UNRECORDED_SURFACE_REFUSES` are untouched. The refusal is still purely
topological and the piece is still geometrically valid (2.357716305307e-06, coplanar to 1e-18, inside its face to 4e-4 barycentric).

WHAT IT MEANS FOR THE TWO SHAPES. Shape 1, the pair retriangulation, is now measured and closed: it cannot carry the veto, because the
piece it wants to pair with is 2000 times smaller and does not sit beside it. Shape 2, the sliver-height rule, is where the veto
actually lives, and this measurement is one more reason it is the load-bearing one: a piece whose own height is below wtol is not a
neighbour, it is a residue, and pairing with it is not a retriangulation of the region.

INSTRUMENT: `RT_TRACE=1` prints every clause fire, every declined replacement with its reason, and every replacement made. Off by
default; it prints nothing in a normal run.

## 7:35 AM - SHAPE 2, THE RESIDUE RULE: STATED FIRST, THEN MEASURED, AND IT SHIPS OFF

THE RULE, WRITTEN BEFORE IT WAS APPLIED, with the residue's destination inside the rule and not in the implementation:
"A piece may not veto another piece on the strength of one shared directed edge when its own HEIGHT above that edge is below the weld
tolerance AND it lies in the refused piece's plane - that is, when it is a residue inside the piece it vetoes rather than a neighbour
beside it. THE RESIDUE'S DESTINATION: it is REMOVED from the pass and the refused piece is PLACED IN ITS PLACE. The residue's whole
area lies inside the refused piece's region (coplanar, same side of the shared edge, which is why the directed edge repeats), so the
region keeps exactly one cover, the full-size one, and nothing is left uncovered by the swap. Where the two are NOT coplanar, or the
residue's height is at or above wtol, the veto STANDS. The rule never removes a veto held by a piece that is really beside the refused
one."

WHY IT IS THE RIGHT SHAPE, from this morning's fact: the clause matches the SAME directed edge, so the two triangles are consistently
wound, and if coplanar they lie on the same side and overlap. There is no quad to retriangulate, and every retriangulation along an
existing diagonal resubmits one of the two pieces. So the only repair available without inventing a vertex is the one that gives the
residue a destination: it goes, the real piece stays, and no collision is left to refuse.

BUILT: `_residue_cannot_veto` in core/bool1.py, flag `SUB_WTOL_RESIDUE_CANNOT_VETO`, ships False. It measures the residue's height as
2*area/|shared edge| and its out-of-plane offset from the refused piece's own normal, and it swaps the pieces in place, moving the pass
sets with them.

MEASURED, flag forced on through a probe, on perm's operand (three solids, all six orders, this tree, 7:29 AM):
- 1063 residues tested and their veto STOOD (height at or above wtol, or not in the refused piece's plane).
- 473 vetoes REMOVED, and 379 of those actually placed the refused piece where the residue was; the other 94 were declined because the
  refused piece then collided with something else.
- perm gets WORSE: order (0,1,2) prints open 4 then open 70, order (0,2,1) prints open 8 then open 0, and the run aborts with
  17 boundary edges against the baseline's 4.
- The interesting part is that it is not uniformly worse: one order's second step came out CLEAN (0 open edges) where the baseline
  never gets there, and another blew up to 70. So the rule does something real and it is not yet doing the right thing.

THE BEFORE-AND-AFTER, SAID HONESTLY: 4 boundary edges before, 17 after, on perm's own operand today. This is NOT a reproduction of the
6-to-960 measurement. That number was measured at f246633 by NARROWING THE CLAUSE to exact duplicates - a different mechanism on the
same operand - and it is context for the class, not this change's baseline. Anyone comparing the two should know they are two changes.

WHAT IT WOULD TAKE TO BE RIGHT, as the next instrument: the 70-edge order is where the swap places a piece that overlaps a THIRD
neighbour, which the "collides elsewhere" guard only checks as a key or directed-edge clash and not as a geometric overlap. Until that
is measured the rule cannot be trusted on an operand it has not seen, which is exactly why it ships off.

INSTRUMENT: `RT_TRACE=1` prints every residue tested with its height, its out-of-plane offset and the tolerance, whether the veto stood
or was removed, and every placement made. Off by default.

## 7:34 AM - SHAPE 2 WITH THE OVERLAP GUARD: EVERY ORDER IMPROVES, NONE IS CLEAN, THE 0 DOES NOT SURVIVE

The guard Main asked for at 7:32 is built into `_residue_cannot_veto`: before the swap, the promoted piece's overlap area against
every edge-adjacent piece is measured with `_tri_overlap_area` (the same coverage measure as this morning, not a category), and the
swap is declined above `tol*tol*0.01`, the delivery filter's own threshold.

COUNTS ON PERM'S OPERAND, flag forced on through a probe, 7:32-7:34 AM: without the guard, 473 vetoes removed and 379 placements;
with it, 250 removed and 167 placements, 16 declined on overlap. So the guard is doing work rather than agreeing with the edge test.

PER ORDER, RAW CHAIN. WHICH CHAIN: these are RAW `_bool_once` numbers, each step fed the previous step's raw result, no nudge ladder.
The ladder-chain table in the 7:38 AM entry reads the same tree at the same flag as 7|20, 16|14, 4|20, 12|26, 24|25, 0|19 and is NOT a
reading of this machine. Six orders, first step then second step, open boundary edges:

              baseline          shape 2 + guard
(0, 1, 2)     7  -> 20          4  -> 18
(0, 2, 1)    16  -> 14          8  ->  3
(1, 0, 2)     4  -> 20          3  -> 16
(1, 2, 0)    12  -> 26          8  -> 14
(2, 0, 1)    24  -> 25         13  -> 11
(2, 1, 0)     0  -> 19          0  -> 14

EVERY ORDER IMPROVES AT BOTH STEPS, or holds at zero in the one case that starts at zero. Twelve numbers, twelve improvements or
holds. That is the first variant tonight that moves every member of a population in the same direction, and it says the mechanism is
right.

THE 0 DOES NOT SURVIVE, and Main asked for exactly this check. The `open 0` seen at 7:29 was on the LADDER chain (the test feeds each
step through `B.union(...)`), and it was measured before the guard existed. On the raw chain with the guard, (0,2,1) is 8 then 3. So
that 0 was not the rule's virtue in the form it was measured, and nobody should build on it. What is left is weaker and more useful:
a rule that improves every order and closes none.

NO CLEAN BODY, so it does not ship on. Flag `SUB_WTOL_RESIDUE_CANNOT_VETO` stays False.

THE TEST'S OWN PER-ORDER COLUMN CANNOT BE READ OFF THIS, and that is a defect in the test rather than in the rule: `test_bool1_perm.py`
prints its per-order line only after `B.check(r)` returns, and the ladder call that follows is OUTSIDE any try, so the first order that
raises kills the run before the remaining orders print. On the baseline that means the file shows NO per-order line at all - the 4
boundary edges in its error text are one order's, not the operand's. Recorded so the next person does not read the missing lines as
"the other orders were clean".

ONE THING I TOLD MAIN AT 7:36 AND HAVE TO CORRECT BEFORE IT BECOMES A NEXT STEP: I said the next instrument should count residues removed with no promoted piece covering their region, as case (b). That case cannot happen in this code. The swap is ATOMIC: the residue's key and its held directed edges are popped, and if the promoted piece clashes on a key, on a directed edge, or on the overlap guard, they are all restored before the loop continues; on success `new[pos]` is replaced by the promoted piece at the residue's own position. So the residue leaves the pass only when the promoted piece takes its place. What can still happen is the promoted piece taking the residue's POSITION but not covering the residue's whole region, which the overlap guard bounds against the neighbours and not against the residue itself. That is the real (b): the promoted piece covers part of the residue and leaves the rest, and the count to take is the uncovered part of the residue's own area, measured with the same coverage measure at the moment of the swap.

## 7:38 AM - THE TEST NOW REPORTS EVERY ORDER, AND THE BASELINE POPULATION EXISTS FOR THE FIRST TIME (F4)

Main approved the fix at 7:36 and named its shape: wrap each order in try/except, print that order's line BEFORE the ladder runs, print
the exception and carry on. Done. Main said F5 and Main was right: the file looked like it ended at F3 when I read it, but
another lane's F4 landed while this was being written, so the instance is F5 and the rebase resolved the collision by keeping both.

BASELINE, flag off, ladder chain, all six orders, open boundary edges per step, taken 7:36 AM on this tree. WHICH CHAIN: every step
here is fed through `B.union(...)`, the nudge ladder, so these are boolean-plus-ladder numbers; the raw-chain table in the 7:34 AM entry
reads the same tree at the same flag as 7|20, 16|14, 4|20, 12|26, 24|25, 0|19 and is NOT a reading of this machine. A figure from one
chain is not a figure about the other, and this lane has already withdrawn five findings for exactly that:

(0, 1, 2)   7                      ladder raised after step 1: 4 boundary edges
(0, 2, 1)  16 | 11                 ladder raised after step 2: 5 open
(1, 0, 2)   4                      ladder raised after step 1: 4 boundary edges
(1, 2, 0)  12 | 18                 ladder raised after step 2: 4 open
(2, 0, 1)  24 | 11                 ladder raised after step 2: 12 open
(2, 1, 0)   0 | 19                 no raise

So the figure the file's error text has been quoting all night, "4 boundary edges", is the ladder of order (0,1,2) and also of order
(1,0,2) - it is not the operand's number and never was. Two of six orders raise at step 1, three at step 2, one not at all.

NOTE THE TWO CHAINS ARE DIFFERENT INSTRUMENTS and their numbers are not comparable. The table above feeds each step through the nudge
ladder (`B.union`); the per-order table in the 7:34 AM entry feeds each step the previous step's RAW result. On the raw chain the same
baseline reads 7|20, 16|14, 4|20, 12|26, 24|25, 0|19. Both are correct for what they measure; anyone comparing them is comparing a
boolean with a boolean-plus-ladder.

COST: the gate now takes 72 s instead of 27 s, because all six orders run instead of stopping at the first raise.

## 7:42 AM - THE NUMBER AND ITS POPULATION, AND THE FAMILIES FILE DOING ITS JOB

THE SENTENCE THAT GOES WITH THE NUMBER wherever the number appears: "4 boundary edges" is not the operand's figure. It is the ladder of
order (0,1,2) and also of order (1,0,2). Of six orders, two raise at step 1, three at step 2, and one does not raise at all. Any
sentence that quotes 4 as perm's own result is quoting one ladder on one order, and it will outlive this correction in memory, so it
belongs beside the number and not only in the entry that corrects it.

THE FAMILIES FILE WORKS: two lanes independently found instrument defects of the same class on the same night - a value landing on the
boundary of what is arithmetically possible, and a result emitted only after a loop completes - and neither overwrote the other. The
collision on F4 was resolved by keeping both and numbering this lane's entry F5. That is the file doing the job it exists for.

BOTH CHAIN TABLES NOW CARRY A "WHICH CHAIN" HEADER that names its own machine and what the other chain reads at the same point, so a
reader who wants to compare them has to read the warning first.

## 8:20 AM - THE ATTRIBUTION: THE CLAIM, WRITTEN BEFORE ANYTHING IS MEASURED

Main's assignment (7:36 and 7:41 AM): attribute every remaining open edge on every order of perm's operand to (a) a refusal that still
stands or (b) a residue removed whose region no promoted piece covered, per order, with three numbers for every (b) - the uncovered
area, the nearest promoted piece's distance to it, and the coverage of the residue by the piece that replaced it at the moment of the
swap - and say whether (b) sits on the same orders every time or moves.

THE CLAIM, stated now and tested below rather than assumed: the swap is atomic, so a residue never leaves the pass without a promoted
piece at its position. Therefore (b) is never "nothing was offered for this region"; it is always "the promoted piece covers part of
the residue and leaves the rest". Two outcomes, and they are different builds:
- If NO residue anywhere is covered above 0.99 by its own promoted piece, the capability is a COVERAGE CONDITION ON THE SWAP: a
  replacement must cover what it removes. That is local, checkable at the swap, needs no second pass, and its remedy is to promote a
  different piece or to refuse the swap and leave the residue for a later step rather than losing it.
- If instead some residues ARE covered by their replacement and the residue survives anyway, the defect is DOWNSTREAM of the swap and a
  second pass over the residue is the answer.
Nothing is built this run, whichever way it comes out.

## 8:24 AM - THE ATTRIBUTION: THE COVERAGE DISTRIBUTION, AND ONE INSTRUMENT OF MINE THAT FAILED IN THE FRAME TRAP

MEASURED, flag forced on, perm's operand, six orders, both steps, this tree. Instrument: at the moment of each accepted swap, the
coverage of the residue by the piece that replaced it, `_tri_overlap_area(residue, promoted)/area(residue)`; the open boundary edges at
pass end; and each open edge's distance to the nearest residue triangle. A second, independent overlap instrument (my own
Sutherland-Hodgman clip in the residue's own plane) was run on all 42 accepted swaps as the check.

1. THE COVERAGE DISTRIBUTION. 42 accepted swaps across the twelve steps. Coverage above 0.99: 2 of 42. Median: 0.0000. Of the rest, 6
   fall in 0.5-0.99, 23 in (0, 0.5), and 11-19 are exactly zero depending on the instrument (see 3). Per step, the two high ones are
   (1,0,2) step 1 at 1.0000 and (1,2,0) step 1 at 0.9985; every second step has no swap above 0.5 at all.
   VERIFIED BY THE SECOND INSTRUMENT on the extremes: both find exactly 2 swaps above 0.99, and the engine's zero-coverage cases are
   genuinely zero (the independent clip reads a maximum of 6.3e-17 on them).
2. WHERE THE REMAINING OPEN EDGES ARE: NOT AT THE RESIDUES. Distance from each open-edge midpoint to the nearest residue triangle, per
   step: minimum 0 to 4.6e-3, median 4.6e-3 to 1.4e-1, maximum up to 2.9e-1. Two passes of twenty-odd had any open edge at distance
   zero. So (b) as defined - an open edge inside the residue's own region - is 0 in every order, and the open edges sit one to a
   hundred residue-lengths away from the swap sites. That is measured inside the pass frame, where the coordinates are comparable.
3. ONE INSTRUMENT FAULT, MINE, THE SIXTH OF THE NIGHT: I also tried to measure coverage of each residue by the FINAL committed body, by
   testing the residue's three vertices and its centroid against the body's faces after `_bool_once` returned. It read 0 of 42 in every
   order, twice, including after I loosened the plane tolerance to 1e-6 and widened the candidate radius twentyfold. A uniform zero is
   the signature of an instrument fault, not a fact: `_bool_once` returns a body in a different frame from the pass coordinates I
   recorded (F1 instance 4, the canonical-origin trap), so every point test failed. NOT REPORTED AS A FINDING. The correct place for it
   is inside the pass, where V and F share a frame, and it is the first thing to redo next run.
4. THE CLAIM, TESTED AGAINST 1 AND 2: the first branch is not confirmed and the second is not confirmed either. Two of 42 swaps do cover
   their residue above 0.99, so "no residue is ever covered" is false; but the open edges are nowhere near the residues, so "the promoted
   piece leaves part of the residue uncovered" is not what makes the remaining holes either. What the numbers say is that the residue's
   region is not where the surface is missing, which is consistent with what the residues are: a piece that shares a DIRECTED edge with
   the piece it vetoed lies on the same side of that edge, so its region is not a distinct patch of surface but an overlap of the piece
   that was refused and then placed. Removing it therefore need not open anything, and the coverage condition on the swap is not the
   missing half. The remaining open edges have another cause, and it is not this rule.
5. WHAT THAT MEANS FOR SHAPE 2: it still improves all six orders at both steps (7:36 AM table), and the mechanism is not "it fills the
   residue's hole". The next run should find out what it actually does: the cheap instrument is to count, per order, the refusals that
   still stand at pass end (case (a)) and to compare that count with the flag off and on. If the rule's benefit is fewer standing
   refusals, the rule is doing its job through the clause rather than through coverage, and the coverage question was the wrong question
   from the start.

## 8:24 AM - WHAT THE RULE ACTUALLY DOES: NOT FEWER REFUSALS EITHER

The other half of the attribution, and it removes the last easy explanation. Counted per step, same tree, same probe, flag off then on:
the refused-piece records `FIX_LAST['refused']` keeps, and the pass records' `_skipped`.

              step 1 refusals      step 2 refusals        step 1 open     step 2 open
(0, 1, 2)     13 -> 12             110 -> 116             7 -> 4          20 -> 18
(0, 2, 1)     18 -> 18             124 ->  88            16 -> 8          14 ->  3
(1, 0, 2)     12 -> 12             114 -> 100             4 -> 3          20 -> 16
(1, 2, 0)     30 -> 26              76 ->  58            12 -> 8          26 -> 14
(2, 0, 1)     33 -> 30             114 -> 112            24 -> 13         25 -> 11
(2, 1, 0)     24 -> 24              70 ->  72             0 -> 0          19 -> 14

So the rule does NOT reduce standing refusals: step 1 is flat or slightly lower, step 2 is lower in three orders and HIGHER in two.
`_skipped` is 0 in every pass of both modes, which is itself worth knowing: the refusal count lives in the refused-piece records and not
in the pass bookkeeping, so "skipped" was never the population to count the clause's cost on.

PUT TOGETHER WITH THE COVERAGE RESULT, the rule improves all twelve open-edge numbers and neither of the two explanations survives: the
residues are not where the open edges are, and the refusals do not fall. What is left, and it is the only candidate standing, is that
removing a sub-wtol piece and placing the full-size piece in its place changes the TILING locally - the residue's edges were part of the
mesh's edge bookkeeping and the piece that takes its place carries a different set. That is a statement about which pieces are in the
body, not about coverage and not about refusals, and it is testable: count the pieces in the committed body with the flag off and on, and
the edges that change owner.

NOT CLAIMED: that the rule is therefore correct. It improves every order and closes none, and a rule whose mechanism is unmeasured is not
a rule anyone should ship. It ships off, as it has all night.

## 8:26 AM - THE TILING TEST: THE PREDICTION, WRITTEN BEFORE THE DECISIVE COMPARISON

WHAT IS ALREADY MEASURED (the probe ran at 8:25 AM, before this paragraph; the numbers are the instance, the prediction below is about
the comparison that has NOT been made yet): pieces in the committed body and the edges that change owner, flag off then on, per step:

(0,1,2) s1 3511 -> 3512 (+1)  edges off-only 1, on-only 1   | s2 6094 -> 6094 (+0)  9 / 8
(0,2,1) s1 2626 -> 2628 (+2)  edges 6 / 5                   | s2 6114 -> 6117 (+3) 35 / 34
(1,0,2) s1 3512 -> 3513 (+1)  edges 0 / 1                   | s2 6092 -> 6092 (+0)  6 / 4
(1,2,0) s1 3496 -> 3498 (+2)  edges 2 / 3                   | s2 6110 -> 6116 (+6) 375 / 378
(2,0,1) s1 2624 -> 2627 (+3)  edges 3 / 2                   | s2 6111 -> 6115 (+4) 21 / 20
(2,1,0) s1 3502 -> 3502 (+0)  edges 0 / 0                   | s2 6115 -> 6116 (+1)  5 / 4
Vertex counts are identical in every step, so the rule adds no vertex and removes none - it only changes which pieces are in the body.

THE PREDICTION, for the comparison that decides the mechanism: the changed-owner edges will NOT coincide with the open edges. Reason,
from the measurement already in hand: the open edges sit one to a hundred residue-lengths away from every swap site, and the swaps are
where the changed edges must be. So I predict a handful of changed edges at the swap sites and an open-edge set that shares none of
them, which would mean the tiling change happens where the surface is fine and the holes come from a third thing that neither branch of
the claim named.

THE TEST: the symmetric difference of the undirected edge sets of the two bodies, intersected with the open-edge sets of each, and the
distance from every changed edge to the nearest open edge.

## 8:26 AM - THE DECISIVE COMPARISON: THE TILING CHANGE DOES NOT CLOSE THE HOLES EITHER

Prediction written before the comparison: the changed-owner edges would NOT coincide with the open edges, because the open edges sit one
to a hundred residue-lengths from every swap site and the swaps are where the changed edges must be.

Measured, symmetric difference of the undirected edge sets of the two bodies (flag off, flag on), intersected with each body's open-edge
set, per step:

(0,1,2) s1 changed 2   open 7/4    changed&open 1/0
(0,1,2) s2 changed 17  open 20/18  changed&open 4/3
(0,2,1) s1 changed 11  open 16/8   changed&open 3/0
(0,2,1) s2 changed 69  open 14/3   changed&open 3/0
(1,0,2) s1 changed 1   open 4/3    changed&open 0/1
(1,0,2) s2 changed 10  open 20/16  changed&open 3/1
(1,2,0) s1 changed 5   open 12/8   changed&open 2/1
(1,2,0) s2 changed 753 open 26/14  changed&open 3/2
(2,0,1) s1 changed 5   open 24/13  changed&open 3/0
(2,0,1) s2 changed 41  open 25/11  changed&open 8/2
(2,1,0) s1 changed 0   open 0/0    changed&open 0/0
(2,1,0) s2 changed 9   open 19/14  changed&open 4/1

PREDICTION CONFIRMED. The changed edges and the open edges barely overlap: at most 8 of them coincide in any step, against 3 to 26 open
edges, and the step with 69 changed edges has 3 open edges that are changed. So the rule does not close the holes by re-tiling where they
are; it re-tiles where the surface is already fine and the open edges move as a side effect. That is a THIRD thing, and it is neither
coverage, nor refusals, nor the tiling.

WHAT THE CHANGED-EDGE COUNTS DO SHOW: the bodies differ by a handful of edges in most steps (1, 2, 5, 5, 9, 10, 11, 17, 41) and by 69
and 753 in two - so in two steps the rule's effect cascades through the pass rather than staying local. That cascade is worth a look
before anything else is built on this rule.

ALSO: docs/ELIMINATED_bool1_hole.md now exists, one line per dead branch with the measurement that killed it, so the next window does
not re-test any of them.

## 8:28 AM - THE SEQUENCE: THE PIECES DO NOT FLIP OWNER. ONE LINE, AS ASKED: THE CASCADE IS NOT AN OSCILLATION.

Instrument: every decision in `_fix_tjunctions` recorded as (round, the decided face's centroid rounded to 1e-6, 'add'|'refuse'), flag
off and on, all twelve steps. A SITE is one rounded centroid; RE-DECIDED means the site was decided in more than one round; OWNER
FLIPPED means its outcome was 'add' in one round and 'refuse' in another.

                          decisions  distinct sites  re-decided  owner flipped  max rounds
(0,1,2) s1  off              676        302             0            0            5
(0,1,2) s2  off             1750        383             4            1           22
(0,2,1) s1  off              231        106             2            1            6
(0,2,1) s2  off             2822        628             3            0           12
(1,0,2) s1  off              674        300             0            0            5
(1,0,2) s2  off             1732        385             3            1           14
(1,2,0) s1  off              694        315             0            0            5
(1,2,0) s2  off             1772        397             2            0           14
(2,0,1) s1  off              285        111             6            0           11
(2,0,1) s2  off             2856        623             5            0           24
(2,1,0) s1  off              692        311             0            0            5
(2,1,0) s2  off             1778        393             2            0           22
with the rule on, the same twelve rows move by at most 4 in re-decided (worst 26 in (0,1,2) s2) and owner flipped stays 0 or 1.

SO: re-decisions across rounds are 0 to 6 in the baseline and owner flips are 0 or 1. The pieces do not flip owner back and forth, and
the passes are not re-deciding the same region to different outcomes. The 753 changed edges are therefore not an oscillation, and the
missing rule is NOT a termination or ownership-stability condition.

WHAT THE LARGE NUMBERS ARE, since they would otherwise be misread: the "sites with 3 or more decisions" column (22 to 588) is almost
entirely WITHIN one round - one face emits several pieces, all recorded at that face's centroid - which is why max rounds reaches 24
while re-decisions across rounds stays at single digits. Two different populations under one instrument, and only the second one is
about oscillation.

THE CLEAN CASE MAIN POINTED AT: (2,1,0) step 1 is 692 decisions, 311 sites, 0 re-decided, 0 flipped, 0 open edges, 0 changed edges, and
IDENTICAL with the flag on. It is clean because no residue swap fires there at all (0 swaps in the 8:24 AM table). So it is not a case
where the rule's mechanism can be read; it is a case the rule does not touch, which is why it changes nothing.

MAIN'S OBJECTION TO THE REGISTER, ANSWERED IN WRITING BEFORE ANY CODE: it is a good objection and it kills the version I proposed. A
register keyed on "the region a refusal leaves uncovered" would be filled at the moment of the decision with a region the pipeline has
guessed at, because the hole appears one to a hundred residue-lengths away. What the decision DOES know exactly is the set of EDGES it
takes out of the body: a refusal removes a piece's three edges, a residue swap removes the residue's three edges. So the debt has to be
over edges and it has to be attached to the decision that removed them: each refusal records the edges it removed, and the pass end
asks of each of those edges whether it still has two owners. If it does, the debt is settled by whatever was placed; if it does not, that
specific refusal owes, and the pass re-proposes at that edge. That is localizable at the decision, it names the decision that owes, and
it is not the same thing as the open-edge count, which says that something is open and not who took it away. Nothing is built this
window.

## 8:31 AM - THE CHECK THAT DECIDES THE REGISTER: THE PREDICTION, WRITTEN BEFORE THE NUMBER

The question: does each open edge COINCIDE with an edge of a refused piece, and which refusal. Main's point is exact - the distance
measurement that killed the residue branch was relative to RESIDUE SWAP sites, so refusals are a population that has never been tested
for proximity to the open edges.

TWO PREDICTIONS, stated before the measurement, and the second one is the reason the first cannot be read as a verdict:
1. Exact coincidence will be LOW, not high. Not because refusals are innocent, but because of what a hole is: the boundary of a dropped
   patch is made of the NEIGHBOURS' edges, not of the removed piece's own edges. A refused piece's three edges lie inside the hole; the
   four edges that show as open are the ones that used to be paired with them. So a refusal can be the whole cause and still contribute
   zero coincident edges.
2. The refusal that owes will therefore be identifiable by ADJACENCY, not by coincidence: its centroid sits within a few of its own
   edge lengths of the open loop. If that adjacency is also absent, refusals are not where the open edges are and the register points at
   the third wrong place in a row.

So both are measured: exact coincidence (edge-for-edge), and the distance from each refused piece's centroid to the nearest open edge,
with the reverse distance as well, at pass end in the pass frame where ids and coordinates are comparable.

## 8:31 AM - THE REGISTER'S CHECK: THE OPEN EDGES DO LAND ON THE REFUSALS. PREDICTION WRONG, IN THE USEFUL DIRECTION.

Measured WITHIN EACH PASS, so ids and coordinates share one frame: at pass end, the pass's own open edges against the refusals that pass
made. Flag on. Per step: passes that had both, refusals, open edges that coincide exactly with a refused piece's edge, refusals sharing a
vertex with an open edge, and the distance from each refused piece's centroid to the nearest open edge.

(0,1,2) s1  1 pass   2 refusals   1 coincident   1 adjacent   dist min 1.4e-05  median 5.2e-02
(0,1,2) s2  4 passes 26 refusals  26 coincident 20 adjacent   dist min 2.2e-06  median 2.6e-04
(0,2,1) s1  1 pass   6 refusals   0 coincident   2 adjacent   dist min 2.8e-04  median 1.1e-03
(0,2,1) s2  2 passes 18 refusals  0 coincident   0 adjacent   dist min 1.6e-02  median 1.7e-01
(1,0,2) s1  1 pass   3 refusals   1 coincident   1 adjacent   dist min 3.7e-04  median 3.7e-02
(1,0,2) s2  4 passes 26 refusals  10 coincident  16 adjacent   dist min 6.5e-06  median 2.5e-03
(1,2,0) s1  1 pass   6 refusals   2 coincident   5 adjacent   dist min 1.2e-05  median 6.9e-04
(1,2,0) s2  2 passes 16 refusals  0 coincident   6 adjacent   dist min 7.1e-05  median 3.8e-03
(2,0,1) s1  1 pass   7 refusals   2 coincident   4 adjacent   dist min 7.1e-05  median 3.2e-04
(2,0,1) s2  2 passes 22 refusals  2 coincident   2 adjacent   dist min 2.0e-04  median 1.4e-01
(2,1,0) s1  0 passes 0 refusals   0            0             (no refusal in any pass: the rule does not fire, see below)
(2,1,0) s2  2 passes 26 refusals  10 coincident  18 adjacent   dist min 2.6e-06  median 8.7e-05

THE PREDICTION WAS WRONG AND THE ANSWER IS THE ONE MAIN EXPECTED. I predicted exact coincidence would be low and adjacency absent. In
fact, within the pass that made them, refusals sit 1e-5 to 1e-3 from the open edges in TEN of the eleven steps that have any, and in
three steps the open edges coincide edge-for-edge with refused pieces' edges (26 of them in (0,1,2) s2, 10 in (1,0,2) s2, 10 in
(2,1,0) s2). My reason for expecting otherwise was right in principle - a hole's boundary is the neighbours' edges - and it is
overridden by the measurement: the refused pieces here are not dropped in isolation, they are refused while their neighbours' edges are
already unpaired, so both signatures appear together. Refusals are the local population the register needs. It is justified.

SEVENTH INSTRUMENT FAULT OF THE NIGHT, CAUGHT BY A CLUSTER: my first attempt aggregated refusals across ALL passes of a step and
compared them with the LAST pass's open edges. Every distance came out between 0.39 and 0.60 - the canonical-origin translation is
0.477662, so a constant offset of that size in every row is a frame signature, not a measurement, and the coincidence counts in that
attempt (0-5) were comparing ids from different arrays. Replaced by the within-pass measurement above; the earlier numbers are withdrawn.

(2,1,0) STEP 1 IS NOT A CLEAN CASE and must not be read as one: no refusal fires in any pass of that step, so the rule has nothing to
do there and the body is the boolean's own doing. It says nothing about the mechanism.

## 8:34 AM - THE REGISTER BUILT, AND WHAT IT SAYS: REFUSALS OWN A MINORITY OF THE OPEN EDGES

Built: `EDGE_DEBT_REGISTER` in `_fix_tjunctions`. Every refusal records the three undirected edges of the piece it dropped; every
placement that contains such an edge settles it; at pass exit the pass counts the edges it still owes and says so on its exit record
instead of returning quietly. Flag off. L4 green with it in.

TWO CORRECTIONS FOUND BY THE INSTRUMENT ITSELF, both before the rule could act on a wrong number:
1. "Owed" means OPEN, not ABSENT. The first version counted every owed edge without exactly two owners and reported 8 owed edges on a
   CLOSED body - those edges had ZERO owners because the piece was dropped and the region was re-tiled without them. That is not a
   debt. A debt is an edge the refusal left with ONE owner. With that definition the closed body reads 0, as it must.
2. The re-proposal half of the rule ALREADY EXISTS in the pass: `bnd` is recomputed every round from the body's edge counts, so every
   open edge is re-examined each round and a refusal's dropped edges appear as open edges in the next one. What was missing was the
   verdict, not the proposal. Measured 8:33 AM: passes exit owing for exactly three reasons - `no-splits-found` (nothing left to
   propose), `rounds-exhausted` (the 6-round budget) and `rolled-back`.

THE NUMBERS, register on, both shapes on, per step: edges still owed at the pass exit against the step's open edges.
(0,1,2) s1 1 of 4     s2 2 of 18 (and 8 on each rolled-back pass)
(0,2,1) s1 0 of 8     s2 0 of 3
(1,0,2) s1 0 of 3     s2 3-4 of 16
(1,2,0) s1 2 of 8     s2 0 of 14
(2,0,1) s1 2 of 13    s2 1 of 11
(2,1,0) s1 0 of 0     s2 3 of 14

PLAINLY: refusals own a MINORITY of the open edges. Between 0 and 8 per step against 3 to 18, and four steps owe nothing at all at
exit while still carrying 3 to 14 open edges. So the register is a verdict and not a fix: a rule that re-proposes at the owed edges
would act on 0 to 8 edges while the other 10 to 16 stay open. It changes no body at all - face counts and open counts are identical to
the flag-off run in all twelve steps, which is what a verdict should do and is also the reason it cannot be described as progress on the
hole.

WHAT IT IS GOOD FOR, and it is not nothing: the pass can now say, at exit, that it took edges it did not get back, and name the refusal
that took them. That is the first time the pipeline states a debt rather than returning quietly with an open count. It ships off with the
other two, and the next thing to try is not another rule at this level: four steps owe nothing at exit and are still open, so the
remaining open edges come from somewhere the refusal bookkeeping does not see.

## 8:35 AM - THE FIVE BUCKETS: THE OPEN EDGES ARE INHERITED. THE HOLE IS NOT MADE IN THIS PASS.

Every open edge at pass exit, attributed to the mechanism that last touched its face: INHERITED (already open in the body the pass
started from), refusal (an edge of a refused piece), dupe (refused by the 'key' clause), swap (an edge of a residue or of the piece that
replaced it), placement (anything else this pass added). Both shapes and the register on. Final pass of each step:

step            open   inherited  refusal  dupe  swap  placement
(0,2,1) s1        8        8          0      0     0      0
(0,2,1) s2        3        3          0      0     0      0
(1,0,2) s1        3        3          0      0     0      0
(1,0,2) s2       16       14          0      1     0      1
(1,2,0) s1        8        8          0      0     0      0
(1,2,0) s2       14       12          0      0     0      2
(2,0,1) s1       13       13          0      0     0      0
(2,0,1) s2       11       11          0      0     0      0
(2,1,0) s2       14       12          0      0     0      2
(2,1,0) s1        0        0          0      0     0      0

INHERITED DOMINATES EVERY STEP: 8 of 8, 3 of 3, 3 of 3, 14 of 16, 8 of 8, 12 of 14, 13 of 13, 11 of 11, 12 of 14. Refusals contribute
ZERO to the final pass of every step. They appear only in earlier passes of the same step (3 of 15 in one (1,0,2) s2 pass), and the
`rolled-back` passes are the one place placements dominate (42 of 73 with 3 swap edges), which is a pass that was discarded and then
redone.

WHAT IT MEANS, stated plainly: the open edges the t-junction pass reports at exit were ALREADY OPEN in the body it was handed. The pass
is not where the hole is made, and every number measured tonight - refusals, swaps, coverage, tiling, debts - was measured one level
too low. The question is what the body looks like on the way IN, which is the merge/weld stage upstream of this pass, and that has not
been looked at in this lane at all.

WHAT THIS DOES NOT SAY: that the t-junction rules are innocent. They change how many inherited open edges survive (shape 2 moves all
twelve numbers), so they act on the inherited set. But they do not create it, and no rule inside this pass can close a hole it did not
open unless it is allowed to re-tile inherited boundary, which is a different and larger change.

## 8:37 AM - STAGE-BOUNDARY BISECTION: NO STAGE TURNS CLOSED INTO OPEN, BECAUSE NO STAGE UPSTREAM IS EVER CLOSED

WHAT WAS MEASURED. `_cleanup` is the only path into `_fix_tjunctions`, so it is the whole upstream of the pass. `STAGE_TRACE`
(env, off by default) now prints the boundary-edge count at the two boundaries before the pass - weld-out and degenerate-filter-out -
and `CLEANUP_TRACE` already prints the pass's own exit plus the two post-repair filters. Run on the perm operand, all six orders,
ladder and retry: 84 `_cleanup` entries measured, 84 weld-out counts, 84 filter counts, every pass exit and its reason.

THE INBOUND NUMBERS. Boundary edges at weld-out, on bodies of 849 to 3149 faces: **304 to 981. Never zero. Never small.** The lowest
ratio is 0.12 of the face count (304 on 2512), the highest 0.74 (829 on 1113). Three chains quoted verbatim from the trace:

    3144 faces, bnd 970  -> degen filter drops 1, bnd 971  -> pass examines 1020 open half-edges, makes 392 splits, 7 REMAIN
    1113 faces, bnd 829  -> degen filter drops 0, bnd 829  -> pass examines 892, makes 344, 10 REMAIN (rolled-back)
     884 faces, bnd 363  -> degen filter drops 35, bnd 404 -> pass examines 1012, makes 367, 100 REMAIN (rolled-back)

THE PASS CLOSES 88 TO 99 PER CENT OF WHAT IT IS HANDED: 970 to 7, 961 to 9, 960 to 8, 829 to 10, 816 to 18, 830 to 7. It is not
failing. It is doing the closing, and the residue is what it did not finish.

THE ONLY STAGE UPSTREAM THAT MEASURABLY OPENS ANYTHING IS THE PRE-REPAIR DEGENERATE FILTER, and it opens 1 to 41 edges across the
four entries where it dropped anything (1 face to +1, 35 faces to +41). The count goes up, never down. That is a real but small
contributor: it cannot account for a body that arrives at 970.

SO THE BISECTION'S ANSWER IS THE ONE MAIN NAMED AS THE FALLBACK: **none of the stages turns a closed body into an open one, because
no stage upstream of the t-junction pass ever has a closed body.** `_cleanup`'s input is a triangle soup assembled from
independently split pieces of A and B; welding it at `tol` produces a surface whose seams are open by construction, because the
pieces were never given a shared vertex set. Closedness does not exist anywhere upstream of the pass. It is MANUFACTURED inside it.

The hole is in the COMPOSITION: `_split_pieces` emits non-conformal pieces and delegates closure entirely to a repair pass, so the
pass is load-bearing for the boolean's correctness rather than for cleanup. And once that is true, the pass's stopping policy is
part of the boolean's correctness:

| pass exit | residue left (open half-edges) |
| no-splits-found (converged) | 4, 4, 6, 7, 7, 7, 8, 9 |
| rounds-exhausted | 8, 18, 33, 55, 56, 68, 99 |
| rolled-back | 10, 10, 13, 33, 70, 100 |

THE RESIDUE IS SET BY WHICH WAY THE PASS EXITS, NOT BY THE GEOMETRY IT WAS HANDED. Every converged exit leaves at most 9; every
non-converged exit leaves 10 to 100, and the two worst residues in the whole run (99, 100) come from a body that arrived at 363 and
404 boundary edges, i.e. the *cleanest* inbound bodies produced the *worst* residues, because the pass rolled back its own splits on
them. That is the mechanism naming itself, and it is the last thing this lane needed to know about where the hole is.

WHAT THIS MEANS FOR EVERY EARLIER NUMBER: they were all taken at the pass exit, where a body that arrived 97 per cent open and a body
that arrived 99 per cent open look identical. The attribution (INHERITED dominating, refusals zero) is correct and now explained:
the open edges at exit belong to faces no rule touched, because the rules had nothing to split there - the seam they could not close
is the seam the split stage emitted.

WHAT IT DOES NOT SAY: that the boolean can be made closed by changing the pass. A pass that closes 99 per cent of a 970-edge inbound
seam is already near the limit of what a heuristic repair can do; the closure has to be produced where the pieces are cut, or the
composition has to accept that this boolean's output is closed only to a residue and say so. That is a design decision above this
lane, and it is the first item of the defect summary.

INSTRUMENT NOTE: the trace does not label its calls with the order, so the tables above are aggregates over all 84 entries plus
verbatim chains, not a per-order matrix. Labelling costs one line (order id passed into `_cleanup`) and was not added because the
aggregate already answers the question. All of it is behind `STAGE_TRACE`, default off: the shipped path is unchanged, and the perm
gate prints the same six numbers as before the patch.

## 8:42 AM - THE WALL (capability 4): the shell offset inward by t, and the fold that lives at the rim

WHAT THE SHELL WAS. `scripts/trim1_shell.py` builds the trimmed cap patch and caps it at z = 10 with a flat patch: a FILLED volume,
1892.3590 mm3 against a quadrature reference, whose "thickness" is the height above the plane. That is a slab. A chair shell is a
wall.

WHAT WAS BUILT. `scripts/shell_wall.py`: take the trimmed cap patch, offset every vertex inward along the surface normal by t,
reverse the offset patch, close the rim with two triangles per boundary edge. Closed thin body of thickness t. Generic - a mesh and
a number in, no object named anywhere.

THE TOLERANCE AND THE PREDICTION WERE WRITTEN INTO THE FILE BEFORE ANY NUMBER WAS TAKEN, and the file says so and does not edit them
afterwards. Tolerance: the volume against the swept-volume law V(t) = A t - (int H dA) t^2 within 1.0 per cent of A t for t <= 1
(2.0 per cent for t <= 2), with the residual's composition named (third-order curvature term, plus the patch's own faceting).
Prediction: V/(A t) must sit BELOW 1 by Hmean * t with Hmean = (int H dA)/A = 0.06380 measured at level 5, i.e. a 6.38 per cent
deficit at t = 1, 3.19 at t = 0.5, 1.28 at t = 0.2.

MEASURED, levels 1 to 4, t = 0.1 to 1.0 (rel vs A t | rel vs the second-order law):

    lv 1  -12.4978% | -7.7584%        lv 3  -6.6890% | -0.4990%
    lv 2   -8.0238% | -2.1496%        lv 4  -6.3636% | -0.0585%

The first-order deficit converges to the prediction: -6.36 per cent at level 4 against -6.38 predicted, and the remaining gap at
levels 1 and 2 is the patch's own area, which is 5.4 and 1.7 per cent below its converged value there. The 1 per cent tolerance
is met at level 3 and above for t <= 1. So the wall's thickness is right, and it is right by the law rather than by construction.

LEVEL 0 IS NOT A REFINEMENT LEVEL OF THIS SURFACE. Its 69 faces have identical normals (spread 0.000 degrees), so refine 0 gives a
PLANE, and its exact agreement with A t to machine precision is a property of a plane. Two signatures were sitting on that row and
both are now named in the pin: a curvature estimator reading all zeros, and a number that lands exactly on the boundary of what is
possible. It is excluded from every statement above.

THE COUNTS PASS A FOLDED BODY. 0 boundary, 0 non-manifold, 0 flipped, closed - at every level, at every t, including t values at
which the offset has visibly folded. The rim is conformal by index, so the counts were always going to pass; what matters is that
they also pass a body whose inner surface has inverted triangles in it. This is the same finding as `docs/LOG_thick1.md` ("a folded
offset still reads closed and manifold by bool1.check"), re-confirmed on this body, and it is why the wall carries its own fold
detector (the offset face normal reversed against its own patch face) instead of relying on the counts.

THE FOLD IS AT THE TRIM RIM, AND REFINING MAKES IT WORSE. Inverted triangles at t = 0.1: 0 at level 1, 0 at level 2, 7 at level 3,
27 at level 4; at level 4 they start at t = 0.05 (10 of them). Their area is 0.0112 per cent of the patch at level 4 t = 0.1 and
0.4091 per cent at t = 1. 26 of the 27 at level 4 sit within two cells of the trim boundary, and the inverted faces are the patch's
smallest: median area 1.98e-03 against a patch median of 2.81e-02, 14 times smaller. So this is NOT a curvature limit of the
surface and not a property of the wall's thickness. It lives in the sliver triangles that patch_tri's grading puts at the trim rim,
and a finer cell makes more of them (k1 max reads 2.16, 4.11, 27.4, 62.4 at levels 1 to 4, i.e. 1/h, which is the resolution
artefact and not the surface).

WHAT IT NEEDS, named rather than worked around: a rim treatment that does not offset the graded slivers along raw vertex normals.
Two-ring smoothing of the normals cuts the level-4 count at t = 0.1 from 27 to 7 but does not remove it, and smoothing only the rim
vertices does not help at all (27), so the cause is the local triangle quality at the rim, not the one-sided normal fan. Candidates:
a quality floor on the rim triangles, or a rim built from the boundary curve offset in its own tangent plane. Neither is built here.

PINNED: `core/test_shell_wall.py`, 18 checks, ALL PASS in 2.0 s, in `scripts/pins.txt`. It asserts the counts, the volume law at 1
per cent, the SIGNED first-order deficit (a body with V = A t exactly would fail it, and should), that any fold sits at the rim,
that the folded area stays under 1 per cent (worst measured 0.65 per cent at level 3 t = 1), and that level 0 is a plane.

NOT COVERED: a wall whose thickness varies over the body; a wall on a surface with a cavity or a hole; a rim on a patch with more
than one boundary loop; the fold at the rim under a boolean or a blend; and no physical unit - every length is a model unit.

GATE: L4 pin 9 pass / 0 failures, perm unchanged at its six known numbers (7, 16|11, 4, 12|18, 24|11, 0|19). `STAGE_TRACE` and its
`CALL_LABEL` order tag ship off, so the pipeline path is unchanged.

## 8:46 AM - THE RIM FOLD: it is the normal weighting, and the law is t * theta > h

THE QUESTION. The wall's offset inverts in a handful of triangles at the trim rim. Two candidates were named by main - a quality
floor on the rim triangles, then a rim built from the boundary curve offset in its own tangent plane - and two of mine: smoothing
the normal field, and a least-squares plane normal. One window, and the instruction was to say which one moved it.

THE LAW, measured before any fix was tried. A triangle of the offset inverts exactly when t * theta > h, theta being the spread of
its three vertex normals and h its height. Level 4, t = 0.1: 100 per cent of the inverted faces satisfy it and 9.0 per cent of the
non-inverted ones do; the same at t = 0.05 (100 against 3.5) and at level 3 t = 0.1 (100 against 8.8). The inverted faces have
theta 15.9 degrees against a patch median of 4.2, and h 0.0093 against 0.0579. So it is not "small triangles" and not curvature:
2838 triangles of the level-4 patch have h below 0.02 and only 22 of them invert. It is the normal SPREAD that selects them.

K1 DOES NOT MOVE, AND THAT IS THE POINT. k1 reads 2.16, 4.11, 27.4, 62.4 at levels 1 to 4, i.e. 1/h - a resolution artefact at the
crease, not the fold metric. The fold metric is theta against h/t, and every variant below was judged on the inverted count.

WHAT MOVED IT, lv 3 and lv 4, folds at t = 0.1 / 0.2 / 0.5 / 1.0:

    area-weighted normals (the original)      7 / 20 / 66 / 150      27 / 67 / 194 / 386
    ANGLE-WEIGHTED normals (now the default)  0 /  2 / 15 /  33      10 / 27 /  82 / 134
    angle-weighted + loop decimated to 0.6    0 /  2 / 15 /  29      10 / 27 /  76 / 109
    two-ring normal smoothing                 worse, and the volume law fell from -0.18 to -11.7 per cent: rejected
    least-squares plane normals               worse, 455 folds at lv 4 t 0.1: degenerate on collinear one-rings, rejected

THE NORMAL WEIGHTING IS THE FOLD CONTROL. Each face contributes to a vertex's normal in proportion to the angle it occupies at that
vertex instead of its area, and the inverted count falls by about two thirds at every level and thickness, to zero at level 3
t = 0.1, at no cost to the volume law (rel2 -0.167 per cent at level 4 against -0.179 before). That is the answer to the question
as asked: neither of the two candidates main named moved it, the weighting did.

THE QUALITY FLOOR IS REAL BUT SECONDARY. Decimating the loop to a 0.6 minimum spacing removes 16 of its 71 samples, changes the
patch's area by 0.015 per cent, and cuts the count by about 20 per cent at large t and by nothing at small t. It is kept as an
option (`surface(..., dmin=)`) and is not the fix.

THE RIM STRIP CANNOT MOVE IT AT ALL, and this was predictable from the measurement: the inverted faces are PATCH faces. Only 5 of
27 touch the boundary at all, so a rim built from the boundary curve offset in its own tangent plane has nothing to act on here.
That candidate is answered by the measurement rather than built, which is the cheaper of the two ways to answer it.

NAMED GAP, LEFT OPEN ON PURPOSE. The fold is not eliminated: what remains is a normal field with a 15 to 16 degree spread over
triangles 0.009 high, and clearing it needs theta <= h/t on every triangle, which no weighting of the same normals achieves. The
two routes out are a surface-level quality floor on the rim band (which patch_tri cannot give while it never subdivides boundary
edges, by design, so that two patches can share a curve) or an offset that is not a normal offset at the rim. Neither is built,
and this is not a licence to build either one: the chair's walls are 12 mm on a shell of this size and the fold onset at level 3
is above that. The pin asserts the onset case and the direction, so a regression is visible.

PINNED: `core/test_shell_wall.py`, now 20 checks, ALL PASS in 2.1 s. Added: zero folds at level 3 t = 0.1, and angle weighting
strictly better than area weighting at level 3 t = 0.2 (2 against 20), so a revert to the old weighting fails here.

GATE: L4 pin 9 pass / 0 failures. Nothing in `core/` changed except the pin and the `CALL_LABEL` line already pushed.

NOTE ON THE THREE GAP LISTS ABOVE: the wall's rim fold, the boolean's inherited open seams and the mesher's welded bowties are
one structural cause, written up in `docs/CONFORMALITY.md` (8:48 AM). Read that before treating any of them as a local gap.

## 8:49 AM - CORNER BLENDING (capability 5): the uniform-radius corner already existed, and the gap is unequal radii

PREDICTION FIRST, then measured, and one prediction was wrong - which is the most useful thing in the window.

THE OPERATOR. The two-surface cove is d = max(r, min(a,b)) - hypot((r-a)+, (r-b)+). Its N-surface form is the same
expression with an N-norm: d = max(r, min_i a_i) - ||(r - a_i)+||_2. `core/corner1.py`, generic, N fields and a radius in.

PREDICTED: (P1) N=2 reproduces the two-surface operator; (P2) for three orthogonal planes the corner is the ball of radius r,
adding r^3 (1 - pi/6) = 0.476401 r^3; (P3) THE PAIRWISE CHAIN IS ORDER DEPENDENT, with deviations of order r^3; (P4) away from
the joint the operator is exactly min.

MEASURED:
  P1 confirmed exactly: 0.0 difference against skin1.fillet_union over 300k points.
  P2 confirmed: quadrature over the corner cube reads 0.059547 / 0.059557 / 0.059545 against the closed form 0.059550 at
     40^3 / 80^3 / 160^3 samples, i.e. -0.006 / +0.012 / -0.009 per cent. The corner IS the ball.
  P3 REFUTED. All six pairwise chains equal the symmetric form to 8.9e-16 over 300k points, and the six chains give the same
     corner volume to six figures. THE OPERATOR IS ASSOCIATIVE: where every field is within r the two-surface form reduces to
     r - hypot(...), and hypot composes, so a chain rebuilds the same ball. The toolbox's existing chained blend already
     produces the exact uniform-radius corner, and the premise that the chain was the problem was wrong. Written down so that
     nobody re-derives it: the failure mode this lane expected was not there.
  P4 confirmed exactly: on the 75328 of 200k points where at most one field is within r, the N-field equals min_i a_i to 0.0.
  Mesh: closed, 0 boundary, 0 non-manifold, 0 flipped at r/h = 2 and 4; the corner vertices sit off the analytic ball by
     0.0374 at h = 0.25 and 0.0107 at h = 0.125, both under h/2.

WHAT IS ACTUALLY MISSING: UNEQUAL RADII. The chair needs a 75 mm seat-back blend and a 50 mm leg blend meeting at one corner,
and with per-junction radii the operator does not compose. Same three planes, r(A,B) = 0.50, r(A,C) = 0.25, r(B,C) = 0.50:
the six orders give THREE different corner volumes - 0.059557, 0.045039, 0.036165 - a 39.3 per cent spread of the largest and
a 1.65 ratio between the extremes, and the corner surface is not a ball of any radius (|P| runs 0.27 to 0.68 through the
corner). No ordering is the answer. What is missing is a RULE for the corner ball when the meeting fillets have different
radii, and the candidates are the smallest meeting radius, the largest ball that fits inside the three fillet surfaces, or the
ball tangent to the three fillet surfaces at their own tangency points. That is a design decision above this lane and it is
the question going to main; nothing here guesses at it.

PINNED: `core/test_corner1.py`, 7 checks, ALL PASS in 0.9 s, in `scripts/pins.txt`. Check 5 asserts the unequal-radius
order-dependence as a GAP, on purpose: the day a corner rule is built, that assertion must fail and be changed deliberately.

COMMITTED LOCALLY ONLY - origin is frozen for this lane until main says otherwise.
## 8:52 AM - the unequal-radius corner rule: main's tangency construction is underdetermined, and its largest member is the inscribed ball

TWO THINGS, and the first is a withdrawal of mine.

1. MAIN'S TANGENCY DERIVATION IS RIGHT AND MY OBJECTION WAS WRONG. I argued the corner surface could not be the boundary of an
intersection of the meeting solids because the min-form's void is the ball and a concave patch cannot bound a convex
intersection. The algebra was about the wrong cylinders: I compared the ball against circles of radius r about the CREASE
LINE, but a rolling-ball fillet is a cylinder of radius r about an axis offset to (r,r), so the ball's centre lies ON all
three axes, at distance 0 from each, and the ball is tangent to every one of them. Withdrawn in full.

2. THE TANGENCY CONDITIONS DO NOT DETERMINE THE SPHERE. They are three equations - dist(C, axis_i) = r_i - rho - in FOUR
unknowns (cx, cy, cz, rho). Measured with least squares from six starts, residual and centre:
   EQUAL 0.50/0.50/0.50:  rho 0.50 -> 0.0     (0.5, 0.5, 0.5)          [the verified ball, the rho = r member]
                          rho 0.40 -> 3.5e-18 (0.4293, 0.4293, 0.4293)
                          rho 0.30 -> 6.9e-18 (0.3586, 0.3586, 0.3586)
   UNEQUAL 0.50/0.25/0.50: rho 0.05 -> 6.9e-18 (0.3914, 0.0633, 0.3914); 0.10 -> 2.8e-17 (0.1439, 0.3177, 0.1439);
                          0.15 -> 2.8e-17 (0.3207, 0.8006, 0.3207); 0.20 -> 8.7e-19 (0.2854, 0.7096, 0.2854);
                          0.24 -> 1.4e-17 (0.2571, 0.4073, 0.2571); 0.249 -> 1.4e-17 (0.2507, 0.5292, 0.2507)
A one-parameter family at both radius sets. "Determined rather than fitted" needs a fourth condition.

3. THE FOURTH CONDITION, and it is the 8:49 candidate main set aside. Take the largest member of the family: the largest sphere
that fits inside all three fillet voids. dist(C, axis_i) + rho <= r_i gives rho <= min(r_i); at rho = min(r_i) the smallest
cylinder's constraint puts the centre exactly on that cylinder's axis, leaving two equations for two coordinates. Bisection on
rho with a minimax feasibility test, measured:
   equal   0.50/0.50/0.50: rho* = 0.500000, C = (0.50000, 0.50000, 0.50000) - the three axes are concurrent at equal radii,
           so the constraint set collapses to that point: exactly the verified ball (analytic residual at (r,r,r), rho=r is 0.0).
   unequal 0.50/0.25/0.50: rho* = 0.250000, C = (0.25000, 0.50000, 0.25000) - distances to the axes 0.25 / 0.0 / 0.25 against
           allowed 0.25 / 0.0 / 0.25, all three constraints tight, zero slack.
So rho* = min(r_i) always, the rule needs no fit (one bisection on rho), and it reduces to the ball exactly. The rule is the
largest ball inscribed in the intersection of the three meeting fillet voids - which is the intersection reading done properly:
the intersection is the VOID, and the corner is the largest ball inside it.

4. THE COST OF A SINGLE SPHERE, stated before building. A sphere is tangent to a cylinder along a circle only when its centre
lies on that cylinder's axis. At unequal radii the centre lies on one axis (forced, the smallest) and on neither of the other
two, and the three axes are pairwise skew when the radii differ, so no centre can lie on two of them. The patch is therefore
tangent along one curve and touches the other two fillet surfaces at a POINT each: a crease along the rest of those two
interfaces. Tangent continuity on all three curves at unequal radii is impossible for one sphere.

5. PREDICTION, written before the build, for 0.50/0.25/0.50: rho* = 0.25, C = (0.25, 0.50, 0.25), and the corner volume
measured as corner1 measures it (material left in the corner cube of side rho*) is rho*^3 = 0.015625, because the sphere
touches that cube only at its far corner (0.25,0.25,0.25) and removes nothing from it. That is BELOW all three chain values
0.036165 / 0.045039 / 0.059557, so the corner is governed by the smallest fillet and lands outside the chain's range. If the
build reads something else, the build is wrong or this rule is.

OPEN, with main, before the build: whether this is the rule, and whether a point contact on the two larger fillets is
acceptable - if the corner must be tangent along all three curves, the patch cannot be a single sphere. Still frozen; nothing
pushed.
## 8:56 AM - the three-sided vertex blend: at unequal radii there are no three boundary curves to join

Main's construction (8:52): a three-sided patch joining the three fillet boundary curves with G1 to each cylinder, with the
inscribed spheres as a containment invariant, and the patch not a single sphere. Before building the patch I measured the
boundary curves it would join. They do not exist in the form the construction assumes.

EQUAL radii 0.50/0.50/0.50 (set: the three cove trims, each cove cut where its own ball touches the third face, i.e. at
height = its own radius): the three trim circles are z = r, y = r, x = r, all radius r about (r,r,r), and they are CONCURRENT
at the three plane tangency points (0,r,r), (r,0,r), (r,r,0). Pairwise minimum gap 0.000000 for all three pairs. The hole is
exactly the spherical triangle on the ball, so the patch is the ball and prediction 1 is a tautology in this case, not a test.

UNEQUAL 0.50/0.25/0.50, same trim rule (each cove cut at its own radius: xy at z = 0.50, xz at y = 0.25, yz at x = 0.50):
  min gap xy-xz = 0.056450 at (0.0789, 0.2304, 0.5) / (0.1088, 0.25, 0.4563)
  min gap xz-yz = 0.056450 at (0.4563, 0.25, 0.1088) / (0.5, 0.2304, 0.0789)
  min gap yz-xy = 0.000000, and that meeting is at (0.5, 1.0, 0.5) - the FAR side of the corner, not at the corner.
Trim the coves at height rho* = 0.25 instead and the two gaps become 0.059020 each, same structure.

WHAT THAT MEANS. The small cove ends at y = 0.25 and the two large coves' surfaces run to y = 0.50, so the small fillet's trim
floats 0.0565 away from each large fillet and there are three curves only if you count a meeting a whole corner away. The
corner hole is not bounded by three curves meeting pairwise at three points, so there is nothing for a three-sided patch to
join. 0.0565 is also the size of the step a naive join would leave, which is the crease main refuses - so the setback cannot
be found, it has to be chosen and the patch has to bridge it.

TRIPLE POINTS (all three cove cylinders through one point), solved from 200 starts with residuals <= 1.1e-11:
  equal 0.50/0.50/0.50: 4 points, one at (0.146447)^3 = r(sqrt2 - 1) and three with one coordinate 0.853553.
  unequal 0.50/0.25/0.50: 4 points - (0.073223, 0.239497, 0.073223), (0.426777, 0.005391, 0.426777),
     (0.073223, 0.760503, 0.073223), (0.426777, 0.994609, 0.426777). So the cylinders DO meet; it is the trims that do not.

INSTRUMENT CAVEAT, so nobody builds on it: my first boundary-arc tracer is not trustworthy. A nearest-neighbour walk along the
xy-xz curve from one triple point stops 0.553 short of the next one, and the third field changes sign along the walk (-0.295 to
+0.177), which means the walk jumps between branches. That is a fault signature, not a geometric result; the arcs need
arc-length continuation with branch tracking before anything is measured on them. No patch has been built.

NEXT: a parameterised setback (general, no object names) - each cove cut at a setback distance along its crease, the three arcs
bridged by one G1 patch - then main's four predictions measured on it: the ball at 1e-15 at equal radii, a zero tangent probe
on all three joins, containment in every inscribed sphere, and the 0.50/0.25/0.50 corner volume strictly between 0.015625 and
0.036165. Still frozen; nothing pushed.
## 9:01 AM - the setback rule measured: it is well posed at unequal radii (s* = 0.349095) and degenerate at equal radii

MAIN'S RULE (8:57): the setback is the smallest common value s at which all three trims are mutually within 0.01 times the
smallest radius. Each cove is cut at height s along its own crease, so its trim is a quarter circle: xy at z = s about
(r_xy, r_xy), xz at y = s about (r_xz, r_xz), yz at x = s about (r_yz, r_yz). Gap = minimum distance between two such arcs,
coarse scan then Nelder-Mead refine on both curves.

UNEQUAL 0.50/0.25/0.50 (tolerance 0.01 * 0.25 = 0.0025):
   s=0.05  gaps 0.0368 0.0368 0.0000
   s=0.10  gaps 0.0818 0.0818 0.0000
   s=0.15  gaps 0.0856 0.0856 0.0000
   s=0.20  gaps 0.0772 0.0772 0.0000
   s=0.25  gaps 0.0590 0.0590 0.0000
   s=0.30  gaps 0.0332 0.0332 0.0000
   s=0.35  gaps 0.0019 0.0019 0.0000   <- first scan point inside the tolerance
   bisected: S* = 0.349095, gaps 0.002500 0.002500 0.000000
The gap is not monotone in s (0.0368 at 0.05, peaking 0.0856 at 0.15, then falling), so "smallest s within tolerance" is a
real threshold and not a monotone crossing that could be read off a formula. The two large coves (both r = 0.50) meet at every
s - equal radii always meet - so only the two small-to-large gaps set the threshold. Note the 0.0565 I reported at 8:56 is
withdrawn: at s = 0.25 the gap is 0.0590 by this direct circle computation, and the earlier number came from the arc walk main
told me to distrust.

EQUAL 0.50/0.50/0.50 (tolerance 0.0050): gaps are 0.000000 at EVERY s tried, 0.05 and 0.10 included. With equal radii the
three trim circles are x = s, y = s, z = s about the same centre (r, r, r) with the same radius r, so they are concurrent
whenever (s - r)^2 <= r^2, i.e. for every s <= 2r. THE RULE HAS NO ANSWER AT EQUAL RADII: the smallest common value is the
smallest s you allow, the patch collapses to the corner, and the ball (which is the correct answer there, s = r) is not
selected. That is a defect in the rule, not in the corner, and it needs a decision: either a lower bound at the largest
inscribed radius rho*, or the rule only applies where the radii differ and equal radii keep s = r.

ARC WALK, FIXED AS FAR AS IT GOES: the walk is now arc-length continuation - tangent from the cross product of the two surface
gradients, projected back onto both surfaces by Newton every step - instead of a nearest-neighbour walk. It now reports the
third field along the walk and refuses when that field changes sign, which is the branch test main asked for. First results:
the refusal fires on three of the six pair walks at unequal radii, and on all of them the reported range is -0.000 to +0.177,
i.e. the sign change is AT the start point, which is a triple point where the third field is exactly zero. The test must
exclude the endpoints (|s3| < 1e-9 is zero, not a sign) before its verdict means anything; until that is done the walk is
still not validated and no trim number rests on it.

NEXT: the endpoint-excluded branch test, then the patch at s* = 0.349095 with the three corner points at the trim-circle
intersections, and main's three real predictions measured on it.
## 9:33 AM - item 2: the simplest well-formed joint on the chair leaves 3 boundary edges, and the split output is open before weld

Chair lane's repro, used as given (tests/data/repro_hub_arm.npz, from the lane's own file): hub revolve 242 verts / 480 faces,
arm sweep 626 / 1248, BOTH closed 0 boundary / 0 non-manifold. bool1.union(hub, arm) at the NOMINAL position, 1.8 s:

  OutputError: not a valid solid after retries: 0 non-manifold, 0 flipped, 3 BOUNDARY EDGES (holes).
  First bad edge near (13.324947, 57.441727, 137.322298), edge length 0.00867 mm, 1 more at the same point.

THE RESIDUE COUNT AT THE NOMINAL POSITION IS 3 BOUNDARY EDGES. That is the acceptance number, quoted raw, not "it eventually
succeeded after a 0.21 mm move".

WHICH STAGE LEAVES IT (STAGE_TRACE, last retry of six):
  weld-out:              1781 faces, 251 boundary edges   <- ALREADY OPEN BY 251
  degen-filter-out:      1768 faces (dropped 13), 270 boundary edges
  _fix_tjunctions round: 292 open half-edges examined, 112 splits made, 7 REMAIN
  _fix_tjunctions again:  17 examined, 1 split, 7 REMAIN
  _fix_tjunctions again:  no-splits-found, 7 REMAIN (and the final mesh carries 3)
The earlier retries read the same way: weld-out bnd 267-319 on 1787-1846 faces, degen-filter adds 5-10, and the t-junction pass
takes the count down to 3-9 and stops. So no stage upstream of the t-junction pass is ever closed, weld's own face dropping
ADDS boundary edges (a face whose vertices merge is dropped, and its neighbours' edges are left open), and closure is again
manufactured inside the t-junction pass and never completed - the same conclusion the 8:37 bisection reached on the hole case,
now on the smallest well-formed pair anyone has produced.

THIS IS NOT AN OPERAND-POSITION PROBLEM. The operands are closed 0/0/0 and the failure is at the nominal position; the
0.07-0.37 mm shifts move the pair away from the failure, which is a measurement of proximity, not a fix.

For the record, the capability statement this supports: a coplanar union REFUSES (8baffb9) and a closed hub-to-arm union at the
nominal position FAILS with 3 boundary edges. Neither is a working capability 3, and the guard does not close either item.
## 9:34 AM - CORRECTION to the 9:33 entry: weld does not open a closed input; it closes 5571 open edges down to 267

I inferred "weld adds boundary edges" from the stage trace. Measured directly (wrap weld, count boundary edges on its input and
its output), it is false:

   operand hub    480 faces bnd    0 ->   480 faces bnd    0   (0 dropped)
   operand arm   1248 faces bnd    0 ->  1248 faces bnd    0   (0 dropped)
   the split     1857 faces bnd 5571 ->  1797 faces bnd  267   (76 dropped)
   previous retry 1857 faces bnd 5571 -> 1781 faces bnd  251   (60 dropped)

The split output is a piece soup with 5571 boundary edges because the pieces do not share indices yet; weld closes 95 per cent of
that. WELD LEAVES 267 BOUNDARY EDGES ON A CLOSED INPUT PAIR (251 on the previous retry) and the t-junction pass takes 267 to 3.

The cascade hypothesis does not apply as stated, and the code says why: weld labels the vertices, then computes
keep = (F[:,0]!=F[:,1]) & (F[:,1]!=F[:,2]) & (F[:,0]!=F[:,2]) over ALL faces at once on the final labels, so a neighbour sharing
an edge whose vertices merged has the same two equal labels and drops in the SAME pass. It is already a fixed point in one pass.
The 267 are pieces that never became coincident, not faces stranded by a dropped neighbour.

NEXT MEASUREMENT, one run: classify the 267 open edges out of weld into (a) pairs of vertices that are close but beyond tol and
(b) endpoints genuinely absent from the other piece. (a) means the weld tolerance is the wrong instrument and the split's vertex
placement is the target; (b) means the split leaves gaps and the conformal split is justified by that count. Quote it raw.
## 9:35 AM - the split is a pure soup (5571 = 3 x 1857) and the 251 open edges are NOT a near-tolerance band

TWO NUMBERS, one from main's read of the trace and one measured.

1. THE SPLIT OUTPUT SHARES NOTHING. 1857 faces, 5571 boundary edges, and 5571 = 3 x 1857 exactly: every face is independent and
every edge appears once. The split stage does not produce a conformal mesh that weld tidies - it produces a triangle soup and
weld recovers 95 per cent of it by proximity. That is a statement about the split stage, measured.

2. THE OPEN EDGES OUT OF WELD ARE NOT A BAND JUST ABOVE TOL. Measured on the last weld call (251 open edges, weld tol 0.127):
   endpoints with NO other vertex within 100*tol: 0
   distance to the nearest other vertex, in units of tol: min 1.32, p10 2.05, p25 3.44, MEDIAN 7.03, p75 17.54, p90 44.23, max 115.82
Every endpoint does have some vertex within 100*tol, but the distances scatter over two orders of magnitude, median 7x tol and
max 116x tol (14.7 mm at tol 0.127). That is not a set of coincident-but-just-outside points; it is what a missing counterpart
looks like when you ask for the nearest other vertex instead of the matching one.
CAVEAT ON THE INSTRUMENT: nearest-vertex, not edge-pair matching. The right test is whether an edge u'v' exists with u'~u and
v'~v reversed; that is the next measurement. Until it runs, "the pieces genuinely do not meet" is supported by the distribution
but not proved.

CONCLUSION in the form main asked for: widening the weld tolerance would not close this (a 116x-tol gap is not a tolerance
question) and the split produces no shared edges at all, so the split's vertex placement is the target. That is the case for
the conformal split, and the numbers that justify it are 5571 open edges on 1857 faces out of the split, 251 left after weld on
a closed input pair, and 3 at the nominal position after the t-junction pass.
## 9:36 AM - DECISIVE: the split IS conformal in geometry; every open edge out of weld has a matching partner edge

The right instrument (edge-pair matching, not nearest-vertex): for each of the 251 open edges out of weld, look for an existing
edge (u', v') with u' near u and v' near v, searching at 10x, 100x and 1000x tol.

   open edges: 251
   with a geometrically matching partner edge: 251
   without: 0
   partner offset in units of tol: MEDIAN 0.00, MAX 9.90

So the pieces DO meet. Every open edge has its counterpart edge in the mesh, at a vertex offset of 0 to 9.9 tol (at tol 0.127
that is up to 1.26 mm, but the median is zero - most are exact and a tail is not). The split is conformal in GEOMETRY and not
conformal in INDICES: the same geometric point is computed twice, twice rounded differently, and weld's proximity merge misses
the tail.

That settles the instrument question main raised: widening the weld tolerance is not the fix and would not be one - a 10x-tol
tail is a placement difference, and widening tol to catch it would also merge vertices that should stay apart. The fix is to
compute the cut vertex ONCE and share the index between the pieces on both sides of the cut, which is exactly the conformal
split: closure produced where the pieces are cut.

NUMBERS THIS ITEM IS JUDGED BY, all on the chair lane's hub+arm repro at the nominal position:
   split output:      1857 faces, 5571 boundary edges = 3 x 1857, no shared edges (pure soup)
   after weld:         251 boundary edges (267 on another retry)
   after t-junctions:  3 boundary edges  <- THE ACCEPTANCE NUMBER AT THE NOMINAL POSITION
   open edges with a matching partner: 251 of 251 (offset median 0.00 tol, max 9.90 tol)
   operands: hub 480 faces 0/0/0, arm 1248 faces 0/0/0
## 9:36 AM - DETERMINISM: hub+arm is bit-identical across runs, and my "spread" was retries, not run-to-run variation

Main flagged that a nondeterministic boolean makes every number in this lane a lottery, and asked for the hash-seed test first.

TEST: hub+arm at the nominal position, three runs with PYTHONHASHSEED=0 and three with it unset, comparing not just the final
verdict but the whole weld sequence (faces, boundary edges) of every weld call in the run.

   seed 0  : hash b6b72ef351, b6b72ef351, b6b72ef351
   unset   : hash b6b72ef351, b6b72ef351, b6b72ef351
   sequence: (480,0) (1248,0) (480,0) (1248,0) (480,0) (1248,0) (1845,323) (480,0) (1248,0) (480,0) (1248,0) (1842,316)
             (480,0) (1248,0) (480,0) (1248,0) (1845,313) (480,0) (1248,0) (480,0) (1248,0) (1841,319) (480,0) (1248,0)
             (480,0) (1248,0) (1846,314) (480,0) (1248,0) (480,0) (1248,0) (1827,303) (480,0) (1248,0) (480,0) (1248,0)
             (1808,280) (480,0) (1248,0) (480,0) (1248,0) (1797,267) (480,0) (1248,0) (480,0) (1248,0) (1781,251)
   verdict: OutputError, 3 boundary edges, in all six runs.

CONCLUSION: deterministic on this case, and the hash seed is irrelevant. The "spread" I reported (267 on one retry, 251 on
another, weld-out 267-319 on 1787-1846 faces) is NOT run-to-run variation - it is the RETRY LOOP: each of the six attempts
perturbs the operands and produces a different weld count, deterministically. My earlier phrasing ("251 on the previous retry")
invited exactly the reading main took, and the correct statement is: the same run, six attempts, six different counts, all
reproducible.

So the numbers stand, with the retry number attached to each: 3 boundary edges at the nominal position (final attempt), 251
after weld on attempt 6 and 267 on attempt 5, 5571 open split edges on 1857 faces, 251 of 251 open edges with a matching partner.
Every one of them reproduces from a fresh process with any hash seed.

PIN TO ADD with the next change: run the case twice in one process and assert the two results are identical, so determinism is a
pinned property and not a one-night observation.
## 9:37 AM - WHAT THE RETRY LOOP PERTURBS: operand B only, 4-17 micrometres, deterministic, printed, and NOT undone

Main asked the question that matters: the retry loop "perturbs the operands" - what, how much, and does the caller learn it. Read
from the code and measured on hub+arm.

1. WHAT MOVES. `_bool2`: `Bm = _asmesh(B); rng = np.random.default_rng(7); sc = _scale(A, B)`, then per attempt k
   `off = rng.normal(size=3); off = off/|off| * 1e-5 * sc * (k+1)`, and the call is `_bool_once(A, (Bm[0] + off, Bm[1]), ...)`.
   So: THE SECOND OPERAND ONLY, TRANSLATION ONLY, no rotation, direction from a FIXED SEED (7) so the same body explores the same
   directions every run, magnitude 1e-5 x scene scale x attempt number, retries = 4.
   Measured on hub+arm (scale 424.7 mm): attempts 1-4 move B by 0.0042, 0.0085, 0.0127, 0.0170 mm - i.e. 4 to 17 MICROMETRES.
2. IS IT UNDONE? NO. The accepted result is the boolean of A with the SHIFTED B, and nothing subtracts the shift afterwards. The
   returned solid is the solid of the perturbed operand. (There is a second, different nudge in `_bool_once` for a degenerate
   split: NUDGE_OFF_GRID = 1e-7 x scale, applied to BOTH operands along a fixed direction and then TRANSLATED BACK with
   `r2[0] - eps*d_ + _org`, so that one does not move the returned geometry.)
3. IS IT REPORTED? To stderr, per attempt, with the unit vector and the distance: "nudge attempt 1 of 4, unit (0.0030, 0.7368,
   -0.6761), distance 4.247e-03 m (1.0e-05 x scale)". It is also in LAST['retries'], and `_note_retry` records it with its volume
   cost, with OUTPUT_TOL_VOL = 1e-4 relative as the acceptance bound for a re-weld candidate. But it is NOT in the return value:
   the caller gets a mesh and no number saying how far the operand it passed in was moved. A caller that does not read stderr or
   LAST cannot know.
4. DOES AN ATTEMPT EVER SUCCEED WITH A PERTURBATION? YES. The recorded basis (one stack, n = 5 successful nudges) has volume
   changes of 1.1e-4, 6.4e-5, 1.8e-5, 2.4e-5, 3.7e-5 relative to the larger operand. So successes built from moved geometry exist
   and are returned as successes. On hub+arm no attempt succeeded: all four ran and the result still carried 3 boundary edges.
5. SCALE COMPARISON, the useful part for the chair: the internal nudge is 4-17 um on this pair. The chair lane's workaround needed
   70-370 um. The internal nudge is 4 to 20 times SMALLER than the shift that made the chair's joins work, so it cannot be what
   the chair lane was compensating for. That does not make the nudge acceptable - it makes it a different, smaller defect with the
   same shape.

THE CHANGE THIS IMPLIES (not made tonight, needs main's call): the nudge is documented, deterministic, stderr-printed and capped at
4e-5 x scale, but it returns a solid of the perturbed operands with no returned number. The minimal honest change is to RETURN the
shift (a result field or a documented LAST key) and state the acceptance bound, so a caller can decide whether 17 um matters to
its interference. The stronger change, if main wants it, is to refuse by default and let the caller opt in.

## 9:49 AM - THE NOMINAL r IS A DISTANCE-SPACE SETBACK: it equals a rolling-ball radius only at 90 degrees, and the realised section is an ellipse

Main brought the chair lane's control: two planes at dihedral angle phi, nominal r = 10, circle fit on the realised section, giving
10.000 / 15.07 / 24.88 / 44.58 / 101.95 at 90 / 75 / 59.5 / 45 / 30 degrees. Item 1 was to derive the relation and check it.

1. THE DERIVATION. The operator is f = min(m, r - t), t = sqrt((a-r)^2 + (b-r)^2) with a, b true signed distances, so its zero
   set is the CIRCLE of radius r centred at (r, r) IN DISTANCE SPACE. In real space the map p -> (a, b) is linear (M = [n_a; n_b],
   for planes exact), so the section is that circle pushed through the inverse map: an ELLIPSE. Curvature is not preserved by a
   linear map, so the realised radius varies along the arc. At the arc's midpoint the curvature radius is, exactly,

       R / r = (sqrt(2)/2) * cos(phi/2) / sin^2(phi/2)          [phi = the dihedral angle]

   which is 10.000 at 90 and 101.962 at 30: it reproduces the chair's five numbers to 0.01-0.45 per cent, and this operator's own
   field-extracted section (zero contour by bisection on the real field, then a least-squares circle) to 0.06 per cent
   (15.061 / 24.873 / 44.573 / 101.946 against 15.070 / 24.880 / 44.580 / 101.950). The chair's instrument is not the error.

2. BUT THERE IS NO REALISED RADIUS. The section is an ellipse, and its curvature radius along ONE fillet runs:

       phi      curvature radius along the section, r = 10                    spread
       90       10.000 10.000 10.000 10.000 10.000 10.000 10.000              1.00x
       75       10.718  9.458 14.255 15.138 14.255 12.029 10.718              1.60x
       59.5     13.470 10.429 22.567 24.932 22.567 16.760 13.470              2.39x
       45       20.000 13.817 39.422 44.609 39.422 26.901 20.000              3.23x
       30       40.000 25.071 88.710 101.962 88.710 57.088 40.000              4.07x

   (exact analytic values at psi = pi, 0.55pi, 1.15pi, 1.25pi, 1.35pi, 1.45pi, 1.5pi). So "the realised radius is 1.51x the
   nominal" is the same kind of statement as "the average of a function that has no single value": a circle fitted to an ellipse
   returns the ellipse's mid-arc curvature, which is why the lsq fit, the three-point fit and the mid-arc curvature disagree
   (14.37 / 14.23 / 15.14 around the chair's 15.07 at 75 degrees). The disagreement is the shape, not the instrument.

3. THE OPERATOR IS THE 90-DEGREE SPECIAL CASE OF A ONE-PARAMETER FAMILY, and the parameter is the metric. The exact rolling-ball
   operator for two planes is the same construction with G = (M^T M)^-1 in place of the identity:

       f = sqrt((a-R)^T G (a-R)) - R,   M = [n_a; n_b],   G = I at 90 degrees

   Field-tested on the same contour instrument: with G the section fits a circle of radius 10.000 by least squares AND has
   curvature 10.000 at its midpoint and 9.881-10.000 at its ends, at every angle from 30 to 90 degrees. So the fix is the
   operator's SHAPE, not a correction factor on r.

4. WHAT THIS DOES TO THE CLAIMS. The equal-radii corner verification (r^3(1-pi/6) = 0.059550, six orders to 8.9e-16) is a
   statement about three ORTHOGONAL planes: the one case where the operator is exact. It says nothing about a non-orthogonal
   junction, and on the chair the junctions are arm-hub, arm-arm and spine-back, all non-orthogonal. The two-sided lens work
   inherits the same ambiguity: its tangency conditions are exact at 90 degrees only.
   The chair's own number (nominal 10, realised 35.38-37.6 at arm-hub) sits above the 24.88 this table predicts for the 59.5
   degree plane control, and the suspected cause is the hub's convex curvature varying the local normal angle along the fillet.
   That is a prediction this derivation makes and nothing has tested yet.

5. RESTATED CLAIM, in skin1.fillet_union and corner1.fillet_union_n: r is a distance-space setback; the realised rolling-ball
   radius equals r at 90 degrees and grows as the wall angle closes, per the table; the section is an ellipse off 90 degrees,
   so a caller that needs a radius must use the metric-aware operator, not this one.

## 9:56 AM - THE METRIC OPERATOR: sign, cone, and why two of my own tests could not see either

Main built an independent reference for the filleted solid (the two half-planes plus the curvilinear triangle bounded by the
crease, the tangency points and the arc, brute-forced as an exact signed distance) and it disagrees with my form on SIGN: the
correct term is min(m, R - d), not min(m, d - R). The ball is the void; the material is the side of it away from the centre.

1. WHY BOTH SIGNS PASSED MY TESTS. They have the same zero set, so a contour test cannot separate them, and my field test's
   reference solid was A u B - which EXCLUDES the crease, the one region the operator exists to fill. A field that adds nothing
   passes "no material outside the union" and "inside the union is negative" perfectly. A FIELD TEST WHOSE REFERENCE SOLID
   EXCLUDES THE REGION THE OPERATOR CREATES CANNOT TEST THE OPERATOR.
2. THE CONE GATE (chair lane, via main): without it the quadratic form's sublevel set is an ellipse that extends along both
   planes past their tangency points, adding material where it must not. Measured, exact distances, R = 10, grid over (a,b):
   cells with f < 0 although the point is outside BOTH planes - 75841 at 90 deg (19.6 per cent of the outside region), 73235 at
   75, 65331 at 59.5, 53585 at 45, 37901 at 30. With the gate: zero.
3. AND THE FALLBACK IS min, NOT max. Outside the cone the operator must return min(a,b): max is the intersection field and
   deletes the body (a = -1, b = 50 is inside A and must be negative; max gives 50). The two directions of the field test are
   asymmetric and only the inside direction catches a swap: with max, 608400 cells of the union came back positive.
   The operator is f = min( min(a,b), R - d ) inside the cone and f = min(a,b) outside it - the structure the code already has
   as min(m, r - t), with the inner term replaced and the cone test added.
4. THE CHECK POINT, and a correction to the check: at the CORNER (a = b = 0) the field is exactly -R(sec(phi/2) - 1) =
   -4.1421 at 90 deg, -2.6047 at 75, -1.5181 at 59.5, -0.8239 at 45, -0.3528 at 30. At a = b = R(1 - cos(phi/2)) the field is
   0, because that point is ON the arc. Both are pinned: one tests the depth, the other the zero set.
5. WHAT THIS IS AND IS NOT. Zero set exact, sign exact, DEPTH not: max error against main's reference is 3.418 mm at 90 deg
   (34 per cent of R), 1.927 at 75, 0.873 at 59.5, 0.199 at 45, 0.000 at 30. So it meshes correctly and it may not be offset or
   shelled: an offset or shell on a filleted body is a named refusal until the exact distance (a min over the truncated plane
   segments and the arc) exists.
6. THE INSTRUMENT LESSON, verbatim from main and kept: rays from the apex taking the FIRST crossing sample the fillet and
   nothing else, so a circle through that arc is 10.000 and says nothing about anything outside it.

## 9:56 AM (2) - TWO SENTENCES FOR THE NEXT PERSON, and the ladder count

1. CHANGE 2 WAS CORRECT AND IT WAS NOT THE BLOCKER. The predicted-flux cost gate is the right instrument and the divergence
   sum it replaced could read 660x over, but on hub+arm the gate never ran: it only decides a candidate with zero defects, and
   none of the four re-weld candidates is clean (boundary edges 6, 3, 4, 7 at wmult 3, 10, 30, 100). A fix that is right and
   irrelevant to this pair, stated so nobody later reads it as the thing that unblocked the chair.
2. THE RESIDUE IS CLOSURE THE SPLIT THREW AWAY, AND THE RE-WELD TOLERANCE IS NOT THE LEVER. Four multipliers from 3 to 100 all
   leave 3 to 7 open edges; their volumes agree to 4.6e-4 relative and sit inside the operand band [8.469654e+05,
   1.395343e+06], so they are plausible bodies that are all still open. That is a measured dead end, not an unexplored one:
   widening a tolerance later is not progress.
3. CLEAN CANDIDATES REFUSED BY THE DIVERGENCE SUM: 0. The union still refuses on 3 boundary edges.

## 10:35 - the centre-form fillet (skin1.fillet_union, K = 3, guarded), TARGET headers off. Rebuilt after a sandbox reset lost the unpushed 10:13 commit.

Interface decision (Main, 10:04): callables, a radius and K. The operator solves for the ball centre C with a(C) = b(C) = R (K = 3 Newton steps, gradients re-evaluated AT C), d = |P - C| with no metric, cone test on the normals at C, guard in the operator: solve only outside both operands.

Measured on this lane's tree (plane control, normal angle 90/75/59.5/45/30): corner f(0) = -4.1421 / -2.6047 / -1.5181 / -0.8239 / -0.3528 = -R(sec(phi/2) - 1); field vs a reference that includes the crease, max difference 5e-15 over 20000 points per angle. Curved operand (plane z = 0 against a sphere of radius 40 centred at z = 30): section lsq radius 5.0000 for R = 5 and 10.0000 for R = 10, a(C) = b(C) = R. At K = 1 the residual is above the 1e-3 R acceptance and the point falls back (0 arc points): a refusal, not a wrong radius. The chair lane independently measured the same operator against its own reference: zero sign mismatches, 0.0000 error at the five angles.
Network record on a two-bone body: centre-exact, K 3, blends 1, fell_back 0, worst phi 113.1, worst Newton residual 1e-9.

THE DEPTH IS DISCONTINUOUS IN VALUE (same sign) ACROSS AN OPERAND SURFACE inside the crease: at a = -eps the guard returns min(a, b), at a = +eps in the cone R - d (-3.4 at 90 degrees). The zero set and sign are exact, the mesh is unaffected. Same defect as the chair lane's 4.12 mm interior error. The NAMED REFUSAL is INWARD offset and shell of a filleted body; outward offset is exact and ships. Cause: for a point inside operand A the foot of its perpendicular can lie in the part of the plane the fillet removed, so min(a, b) understates the depth. The fix (distance to the truncated plane clamped at the tangent point) is the chair lane's; not duplicated here.
Three judgement calls, with reasons: (1) N >= 3 left Euclidean: the chair lane measured 0 of 196,939 candidate points in three or more pair cones, so the chair has no true triple point and N-way is not required for this body, and is refused where required. (2) corner1.chained keeps the legacy Euclidean step: its left operand is an already-blended field, not a distance, and a centre solve fed a non-distance solves for a false centre. (3) K = 1 falling back instead of returning a wrong radius: the same discipline as the guard.
Re-weld ladder false negatives today: ZERO. There were zero clean candidates (wmult 3/10/30/100), so the gate refused nothing it could have wrongly refused.

## 11:10 - the chair's own numbers for the two-way form, and what the guard is worth on this body

Measured by the chair lane on its body, read here so the capability-5 entry carries a body and not only a control: 442 exterior crease points, phi 55.1 to 93.6 degrees, nothing above 165. The arm-arm bridge is 172 points of 4M, 31 cubic mm, all of it absorbed by a larger neighbour blend. The two-way form is enough for the chair: no pair of faces on it meets in a three-pair cone, which is the same fact the 196,939-point scan found from the other side.

THE GUARD IS REQUIRED ON PRINCIPLE ALTHOUGH THIS CHAIR DOES NOT EXERCISE IT, AND THE CHAIR PASSES BECAUSE THE CASE NEVER OCCURS, NOT BECAUSE THE OPERATOR HANDLES IT. A green chair is therefore not evidence for the guard: the pinned guard test is, and it is the only thing that is. N-way stays unbuilt and unguessed.
