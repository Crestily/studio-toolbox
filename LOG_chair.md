# chair exam (exam, not a product: no chair tool exists; gaps are findings)
Scene `scenes/chair_timber.py` (every number in dict P), driver `scripts/chair_report.py` (object-agnostic). Tools used: core.box (rounded), core11.warp_taper + warp_taper_scale, core.rotate, core.union/intersect/smooth_subtract/sphere, core14.round_cut, core12.mesh_extract. Joints are hard `union` (min): a true boolean, no fillet.

## Pass 2, TIMBER, hash 3881f7eb, renders/chair/timber_p2_3881f7eb/ (pass 1 a75dfebd kept, superseded)
VERDICT  fold-backs PASS | resolution floor PASS (no opposed pair under the 2 mm cell) | self-intersection PASS (0 crossing pairs, exact test) | creases: 31514 of 848745 edges (3.71%) over 25 deg at h=2.0 mm; 17772 of 379038 (4.69%) at h=3.0 mm; concave over 25 deg: 2547 at 2.0, 1544 at 3.0. PEAK NOT QUOTED: global 90/93 deg at 2.0/3.0 mm, but the leg-seat joint patch gives 60 deg at 1.0 mm and 69 deg at 0.7 mm (peak does not survive a second cell size). Counts are faceting numbers of the cell, not the shape.
Measured (own conditions, from the mesh): seat rim z 449.99 mm, centre 442.03, dish 7.96 mm; max z 850.00; seat 460.0 x 440.0; leg 31.96 mm at z 0.40 and 24.13 at z 0.03; rake 11.996 deg (slope fit on the post's outer face); 7 loops at z 0.65 (2 posts, 5 slats).
## Why pass 1 was replaced
Pass 1 front view: slat bottoms showed under the seat (z about 0.40 against a designed 0.536). Cause: slat half-height written as (zlo+zhi)/2 instead of (zhi-zlo)/2. Fixed, pass 2.
## Findings on the toolbox
1. formcheck1.self_intersections gave FALSE FAILs: it tested only that two triangles straddle each other's planes (necessary, not sufficient). A plain sphere r=20 mm, valid, reported 108 crossing pairs at h=2 mm and 192 at 1 mm; the first chair mesh "failed" with 4462. Added the interval-overlap test (`exact=True` default; `exact=False` is the old test; the old count is still reported as n_plane_straddle_pairs). Positive control: two truly overlapping sphere meshes still FAIL (269 pairs exact against 1288 plane-only). Earlier self-intersection FAILs in other reports were measured with the old test and are unverified.
2. mesh_extract is one dense grid: on this 1 GB box h=1.5 mm and 1.0 mm for the whole chair (0.6 x 0.6 x 0.87 m) are killed (silent, no message). A second global cell size was h=3.0 mm; the 3 mm round at h=2 mm is 1.5 cells (not resolved as a round). Gap: tiled extraction with welding.
3. warp_taper uses a smoothstep profile, not a linear one: the 32 to 24 mm leg is right at both ends (31.96, 24.13 measured) and slightly off between. Round radius also scales with the taper (2 mm at top, 1.5 mm at foot).
4. Surface nets rounds every sharp edge to about a cell, so a hard 90 deg joint is never seen as 90 deg at h>=0.7 mm; the joint crease numbers depend on h.
5. Colour: the formcheck renderer has no material channel; "colour" images are the same clay shading times one flat albedo. Clay shader has a hemisphere term (n_y), no background elements.
## Not done in pass 2
Moulded chair (second pass). Slat-to-rail and post-to-rail joint details not rendered, only leg-seat. No h below 3.0/2.0 mm global.

## NAMED GAP: one dense grid at a fine h is the project's most-hit limit
core12.mesh_extract allocates one dense grid over the whole bounding box. A fine cell size on a bounded object dies silently on a 1 GB box (killed, nothing printed, no mesh), so the scene looks like it ran. Chair at h=1.5 mm and 1.0 mm: killed. Need: tiled extraction with welding (same global lattice per tile so the seam vertices coincide), and a loud failure with the estimated memory before allocating.
## Self-intersection test: controls (core/test_selfint.py)
Pairs sharing a vertex are skipped before any test (existing `shared` filter, untouched). Controls that must PASS: sphere r=20 mm at h=2 and 1 mm, rounded box, tetra whose faces share edges at 90 deg, two solids touching at a vertex. Must FAIL: two overlapping sphere meshes (269 pairs exact), two interpenetrating tetrahedra. All as expected.
Note on cause: the old false positives were NOT adjacent triangles (those share a vertex and were already skipped) but NEAR pairs that share no vertex, on curved surface, which straddle each other's planes without touching.

# MOULDED chair, build-and-measure only (no renders, box under memory pressure). scenes/chair_moulded.py, scripts/chair_measure.py
One blended solid (core.box rounded, warp_taper legs, skin1.fillet_union: seat-back r=75 mm, legs r=50 mm), then wall band = max(f, -(f+WALL(P))), open at the feet (legs run below z=0, clipped at z>=0). Seat 44 mm body, back 46 mm body, legs 56 to 36 mm.
## Pass 3 (957dc693) numbers, h=3.0 and 4.0 mm global, 1.5 and 1.0 mm local at the leg-seat joint
VERDICT fold-backs PASS | resolution floor FAIL (1.17 mm opposed pair at [-0.228,-0.217,0.398], 50 pairs, against a 3.0 mm cell) | self-intersection PASS (0 pairs, exact) | creases 9243 of 752682 edges (1.23%) over 25 deg at h=3.0, 8429 of 424911 (1.98%) at h=4.0; concave over 5823 / 4934; peaks 96 / 98 deg. One closed manifold, 1 component.
Leg-seat patch (front-left, edges in a 180 mm box): over 25 deg 2.14% at 3.0 mm, 3.16% at 4.0, 0.92% at 1.5 (local), 0.60% at 1.0 (local); peak 90, 98, 92, 95 deg. The peak SURVIVES four cell sizes (90 to 98), so it is shape, not cell. Cause: the gate (below) leaves a hard 90 deg edge where the cove is cut flat; the leg is not crease-free into the seat where the cove is gated.
Wall, own conditions (outer vertex to nearest cavity vertex, bias under one cell): seat underside centre 12.0 (min 12.0, max 12.2); seat top centre (dish) 12.0 (min 10.7); back panel 12.0 (max 12.9); leg shaft median 12.7 (min 10.2); seat-back cove min 4.4 (p5 8.7); leg-seat cove min 4.6 (p5 10.8); seat edge band min 2.6 (p5 8.6). So the wall is 12 where the surface is a plain offset and drops to 2.6 to 4.6 mm at the gate edges and at the corner of the seat: that is the resolution-floor FAIL.
Dish 8 mm exact: centre 442.03 against rim 450 (the rim figure in numbers.json reads 452 because its window catches the seat-back cove; it is not a bump on the seat). Rake 11.97 deg. Height 850.0. Width 461.1 (cell).
## Changes, each tied to a measurement
- p1 -> p2: seat rim measured 445.6 mm, not 450: smooth_subtract(k=30 mm) lowers the whole seat top by about k/4. Now a hard subtract (crease of a 4.6 deg dish edge is far under 25). Also legs moved flush with the seat edge (resolution floor FAIL at the front-left, web reaching the edge round), back base raised (back slab end poked 11 mm under the seat).
- p2 -> p3: cove webs were adding material where a part ENDS inside another: a bump on the seat top at each leg (rim 452.5) and a lump under the seat from the back's lower end. Gated: leg cove only below the seat mid-plane, back cove only above it. Peaks fell 139/153 -> 96/98 deg.
## Gaps (named)
1. skin1.fillet_union is not "material only inside the crease" at the END of a crease curve or where one part ends inside the other: unmeasured flare of 22 mm each side at r=75 mm (width 505 against 460) and bumps. Needs a gate (a third field); bound_blend (core11) is a smoothstep gate on a polynomial blend, not on fillet_union. A gated fillet had to be written as a scene expression (np.where(gate<0, fillet_union, min)), general, not chair-specific, but it is not a tool.
2. shell_offset / thin_shell take a scalar. The wall as a function of position works as a field expression (WALL(P): 12 mm min, 18 mm under the seat centre, measured 17.6 mm at the centre, 13.5 at r=0.15 m, 12.1 on the back) but that run came out with 5 non-manifold edges (0 with the scalar wall): the declared-wall mesh is not valid until pinch repair (fix_pinch) is applied; not done.
3. A field offset is exact only where the field is a distance. Under fillet/smooth-subtract/gates it is not, so a wall defined as f=-12 mm is 2.6 to 4.6 mm in places. Needs a true offset (or re-distancing) before the wall number can be trusted.
4. The gate itself makes a flap: a flat cut cove is a knife edge at the gate plane (thin wall, 90 deg crease). Real moulded legs flow because the cove fades out; there is no fade-gated fillet.
5. Same one-dense-grid limit applies: h=1.5 mm whole-chair is out of reach.
Not done: renders of the moulded chair (held by main's instruction), the timber pass-3 changes main asked for (rear leg and back post one member, posts 1.6 x slat width).

## TIMBER pass 3 (c8ccae53), renders/chair/timber_p3_c8ccae53/ - reference h=3.0 mm (4.0 second), NOT comparable with pass 2's h=2.0 numbers
Changes (from main's review of pass 2): rear legs run to the seat top and the raked post starts there as the same 32 x 32 mm section (one member, bend at seat height); post 32 mm wide = 1.6 x the slat width (slat 20 x 12 mm, was 30); 7 slats. A seat notch around the post is geometrically the post's own footprint under hard union, so none was cut.
VERDICT fold-backs PASS | resolution floor PASS | self-intersection PASS (0, exact) | creases 19312 of 387906 edges (4.98%) over 25 deg at h=3.0, 15602 of 216387 (7.21%) at 4.0; concave over 2021 / 1462; peak not quoted (90 at 3.0, 99 at 4.0). Fractions are higher than pass 2's 3.71% only because h is larger (round edges cost more edges per cell).
Rake 12.06 deg, 9 loops at z 0.65 (2 posts + 7 slats).

## Rules kept (from main)
Do not compare two numbers measured under different conditions and call the difference a result: do not compare timber pass 3's 4.98% at h=3.0 mm with pass 2's 3.71% at h=2.0 mm, the cell is different. A seat notch around the rear post is not cut: the post's own footprint under hard union already makes it, and a notch cut when it need not be is a place for a sliver pair. This file is owned by the chair agent; docs/LOG.md is not edited.

## MOULDED pass 4 (607f7b05 at h=3.0, e7406199 at h=4.0), build-and-measure only, no renders
VERDICT fold-backs PASS | resolution floor PASS | self-intersection PASS (0 pairs, exact test) | creases 9041 of 767136 edges (1.18%) over 25 deg at h=3.0 mm, 7866 of 431298 (1.82%) at h=4.0 mm; concave over 6939 / 5437; peaks 89 / 80 deg, not quoted. One closed manifold, 1 component, 0 non-manifold edges (pass 3: 5).
Closest approach, both numbers as main now requires: 0 opposed pairs at either cell; the tightest separation between the outer and cavity sheets anywhere on the body is 9.14 mm = 3.05 cells at h=3.0 and 9.77 mm = 2.44 cells at h=4.0, both comfortably above 1.5 cells, so the fold-back verdict does not depend on the cell size. Pass 3's failing pair was 1.17 mm = 0.39 cells.
## Acceptance: wall 12 mm at the coves and corners, nearest-cavity-vertex, two cell sizes
h=3.0: seat underside centre 12.00 min and median; seat top centre median 12.01; back panel median 12.01; seat-back cove min 9.14, p5 11.35, median 12.02 (pass 3: min 4.37); leg-seat cove min 10.78, p5 11.99, median 12.06 (pass 3: 4.60); seat edge band min 9.14, p5 11.23, median 12.13 (pass 3: 2.58).
h=4.0: seat-back cove min 9.77, p5 11.97, median 12.06; leg-seat cove min 11.90, p5 11.99, median 12.18; seat edge band min 9.77, p5 12.00, median 12.34; seat underside centre 12.00.
So the coves are at 12 mm at both cell sizes on median and p5: the 4.4 and 4.6 mm coves are gone. One thin spot survives both cell sizes and is NOT at 12: 9.14 mm at h=3.0 and 9.77 mm at h=4.0, at the seat rear corner [-0.2305, 0.1865, 0.4465], 36 of 18710 seat-edge vertices under 10 mm and 750 under 11 mm. A second one at the leg foot: 10.25 mm at z=0.0005 (unchanged from pass 3). Neither is a cove; both are short of 12 by 2.9 and 1.8 mm.
Field march along normal agrees on the flats (median 12.00 everywhere) but reads 1.00 mm at [-0.2205, 0.2209, 0.4271]: the march runs tangent to the inner surface at the seat edge round, so that reading is not a wall and is not used for acceptance.
Dish unchanged (centre 442.08, rim 450 by design, numbers.json's 10.4 mm rim window catches the cove). Rake 11.97 deg. Height 850.0. Width 460.9 (cell).
## Changes, each tied to a measurement
- p3 -> p4, re-distanced offset (core/offset1.py, REDIST=1 default in the scene): tied to pass 3's resolution-floor FAIL (1.17 mm opposed pair at [-0.228,-0.217,0.398], 50 pairs) and to gap 3 (a field offset is not a distance under blends). Same test now 0 pairs, and the coves went 4.37/4.60 -> 12.02/12.06 median.
- KD tree queried with balanced_tree=False, compact_nodes=False: tied to the shell mesh not finishing inside the 110 s limit under load; 100k queries 0.6 s, 13x faster. Build-time only, no shape change.
- far=0.04 band, points with |field| >= 40 mm return the original field instead of a deep-inside KD query: build-time only; the wall is 12 mm so no accepted surface point falls in the band.
- Control after all three: sphere, median error 0.077 mm, p99 0.248 mm, max 0.536 mm.
## Still open
- The 9.14/9.77 mm seat rear corner and the 10.25 mm leg foot: both cell-stable, both under 12.
- Pinch repair for the variable wall (gap 2): still owed, 5 non-manifold edges, not done.
- Gap 4 (fade-gated fillet) and the 90 deg leg-seat edge are one gap: a hard gate leaves a knife edge, and the fix is a fade, not a plane gate.
- Moulded renders held by main's instruction.

## MOULDED: the two pass-4 thin spots, resolved (state, not shape)
CONTRADICTION FIXED: pass 4's "0 non-manifold edges" is the SCALAR wall (P['wall'] = 12 mm) and it stands. The 5 non-manifold edges belong to the VARIABLE wall, which pass 4 did not measure; that line in the queue was about the variable wall, not about pass 4. They are two configurations, not two claims about one.
Seat rear corner (9.14 mm at h=3.0, 9.77 at h=4.0, [-0.2305, 0.1865, 0.4465]): NOT structural. Probe on a 48 x 72 x 60 mm box at the corner, nearest-cavity-vertex, median exactly 12.00 at every cell: h=3.0 min 10.65 (3% under 11), h=2.0 min 9.96 (3%), h=1.0 min 11.25, p5 11.56, median 12.00 (0% under 11). The minimum does not converge down as the cell shrinks, it converges UP; the corner reads short only where the cell is coarser than the feature. Cause: the seat edge round is r = 14 mm and the wall is 12 mm, so the cavity at that round is a concave arc of radius 2 mm, which is under one cell at h=3 and h=4 and is two cells at h=1. The 9.14/9.77 readings are the cell, not the wall. The corner can carry 12 mm; it cannot be VERIFIED at a global cell, only at a local h <= 1 mm, which is gap 5.
Leg foot (10.25 mm at z = 0.0005, unchanged from pass 3): STRUCTURAL, and the 12 mm target is retired there. The leg is 36 mm across at the foot with a corner radius r_leg = 12 mm, which equals the wall exactly: at a convex corner of radius r the inner offset at distance t collapses to a point when t = r, so no wall above 12 mm can exist at that corner and 12 mm is the critical case, not a reachable target. Fixing it is a shape decision (r_leg > wall, e.g. 16 mm), not an engine gap. The foot's z = 0.0005 cap is also the end of the leg, so this number is not a sheet separation in the same sense as a cove; it should be dropped from the acceptance list either way.
Variable wall, re-distanced (32cb6cec, h=4.0/5.0, WALLVAR=1): 0 non-manifold edges, closed, 1 component - pinch repair was NOT needed once the field was re-distanced, so gap 2's manifoldness half is closed by the offset, not by fix_pinch. But the variable wall FAILS the resolution floor: 0.486 mm closest approach, 712 opposed pairs at h=4.0 (0.12 cells). Leg shaft wall dips to 8.00 mm. Not acceptable as it stands.
Leg-seat junction, pass 4 patch (front-left, 180 mm box): over 25 deg 1.30% at h=3.0, 2.02% at 4.0, 0.65% at 1.5 (local), 0.42% at 1.0 (local); peaks 75.7 / 64.7 / 180 / 106. The pass 3 shape peak (90, 92, 95, 98 across four cells) is GONE: the peak now moves with the cell, so nothing is quotable, and the 180 deg at 1.5 mm local is a degenerate face or a box-boundary cut and must be resolved before any peak is quoted from this patch.
For the junction-blend agent: feature thickness at the leg-seat junction is the leg's own section, 56 mm at the top tapering to 36 mm at the foot, so about 38 to 40 mm across at z = 0.40, half-thickness about 19 to 20 mm. The radius this scene asked for is 50 mm, 2.6x the half-thickness, which is why it had to be gated. Closest approach at the cove: 4.6 mm = 1.53 cells before (pass 3, gated), 11.90 mm = 3.97 cells at h=3.0 and 2.98 cells at h=4.0 after (pass 4).

## CORRECTION: the leg foot is NOT structural, and r_leg 12 -> 16 changed nothing
I called the leg foot structural on the reasoning that r_leg = 12 mm equals the wall. The test refutes it: r_leg 12 -> 16 mm (scene change, design decision) leaves the measured minimum at 8.00 mm at h=4.0, unchanged to the digit (4e40ffd5, renders/chair/measure_moulded_p6_4e40ffd5). A cause that does not move the number is not the cause, so that explanation is withdrawn.
Local probe at one foot (106 x 106 x 33 mm box, nearest-cavity-vertex, median of all samples): h=3.0 min 10.36 (3% under 11), h=2.0 min 9.99 (6%), h=1.0 min 11.00, p5 11.78, median 12.28, 0% under 11. Same signature as the seat rear corner: the minimum converges UP as the cell shrinks, so the 10.25 and 8.00 readings are the cell, not the wall. At a 1 mm cell the foot carries 11.00 min / 12.28 median.
r_leg 16 mm is kept as a design decision with no measured benefit claimed: it makes the cavity arc at the foot 4 mm instead of 2 mm (r_leg - wall), which is what lets a local 1 mm cell read it at all. Pass 6 is otherwise unchanged from pass 4: fold-backs PASS, resolution floor PASS (0 pairs, closest approach 9.77 mm = 2.44 cells), self-intersection PASS (0), creases 7130 of 431289 (1.65%) over 25 deg at h=4.0, 6078 of 276684 (2.20%) at h=5.0; 1 closed component, 0 non-manifold edges.

## The variable wall's resolution-floor FAIL is a structural clash, not a mesh fault
Field trace through the seat at the failing point [0.0671, -0.0097, 0.4259], 1 mm steps: the seat's material runs z 0.406 to 0.443, so it is 37 mm thick there (44 mm body less 7 mm of the 8 mm dish), and the body field bottoms at -18.02 mm at z = 0.425. The declared wall at that point is 16.92 mm, and 18.00 mm at the seat centre.
The wall is applied as a band |f| < wall, so it is 12 or 18 mm thick from EACH face: the void core left in the middle is t - 2*wall. At the seat centre that is 37 - 36 = 1 mm, and 37 - 33.8 = 3.2 mm at the point measured. That is the 0.486 mm opposed pair and the 712 pairs: the two cavity sheets meet, because the two walls are thicker than the slab between them.
So the variable wall is a STRUCTURAL clash, not a mesh fault: 18 mm two-sided plus an 8 mm dish in a 44 mm seat leaves a 1 mm core. The wall it can carry two-sided is (t - core)/2: 14.5 mm for an 8 mm core at the seat centre, 18 mm only if the dish is excluded from the thickness budget or the seat body grows to 44 mm of material under the dish. Nothing about the offset or the extractor can fix it.
## The 180 deg peak at the 1.5 mm leg-seat patch is a mesh defect, not a box cut
Patch mesh at h=1.5 mm (180 mm box): 86900 V, 172588 F, 1256 boundary edges (the box cut), 4 non-manifold edges, and 2712 faces with area under 1e-10 m2 (min 6.4e-13 m2). The peak edge is 180.0 deg at [-0.153, -0.120, 0.438] between faces of 1.13e-6 and 3.6e-7 m2, and neither face touches a boundary vertex, so it is not the cut. It is a degenerate sliver pair. The patch at 1.5 mm is not a trustworthy source for a peak until those slivers are gone; no peak is quoted from it.

## Variable wall decided: 14 mm under the seat centre, and the budget is now a refusal
Design decision (main's): the variable wall peaks at 14 mm, not 18, and the dish stays. offset1.wall_budget(t, wall, core=0.008) is the check, run BEFORE the field is built: it raises ValueError naming t, wall, the core it leaves and the maximum (t - core)/2. Called in the scene at the seat centre (seat_t - dish = 36 mm, wall 14 mm, core 8 mm). Note: 36 - 2*14 lands a hair under 8 in floating point, so the check allows exactly the limit and refuses below it.
Pass 7, variable wall at 14 mm, h=4.0/5.0 (be111c95, renders/chair/measure_wallvar_p7_be111c95): fold-backs PASS | resolution floor PASS, 0 opposed pairs, closest approach 6.73 mm = 1.68 cells at h=4.0 | self-intersection PASS (0) | creases 1.65% at h=4.0, 2.19% at h=5.0. The 0.486 mm / 712-pair failure is gone. 1.68 cells is above the 1.5 line but only just, so the same gap is 2.24 cells at h=3.0 and I would not call it comfortable.

## The fine-cell slivers are the extractor on a cell-aligned plane, not the offset field
Same patch, same field, one variable changed - the cell:
h=0.0015: 172588 faces, 2712 degenerate (area < 1e-10 m2), 4 non-manifold edges, peak 180.0 deg. Wall 12 mm = 8.000 cells.
h=0.0014: 184720 faces, 0 degenerate, 0 non-manifold, peak 80.9 deg. Wall 12 mm = 8.571 cells.
And with the re-distancing OFF at h=0.0015: 0 degenerate, 0 non-manifold, peak 96.2 - because the un-redistanced field is not an exact distance, so the cavity is not exactly planar.
Where they are: every degenerate face's centroid sits at z = 0.438 m exactly (p5 = median = p95 = 0.438), x -0.213 to -0.051, y -0.201 to -0.051. That is one grid plane: 0.300 + 92 x 0.0015 = 0.438, and 0.438 = 0.450 (seat top) - 0.012 (wall).
So: the cavity isosurface passes exactly through grid nodes when the declared offset is an exact multiple of the cell, and core12.mesh_extract turns that into zero-area triangles and 180 deg edges. It is an extractor bug, not a field bug, and it is not chair-specific: any wall or offset that divides evenly by the cell will hit it. Two ways out, neither taken yet: make the extractor handle exact-zero node values (nudge the interpolation parameter off 0 and 1), or have the builder refuse or warn when wall/h is an integer.

## FIXED: core12.mesh_extract, cell-aligned isosurface (the sliver source). Toolbox change, not chair-specific
Cause: a declared offset that is an exact multiple of h puts the isosurface exactly through grid nodes, t lands on 0 or 1 in the edge interpolation, and the cell vertices around an edge coincide -> zero-area faces and 180 deg edges.
Fix: the interpolation parameter is nudged off the nodes (t clipped to [0.02, 0.98]); only crossings within 2% of a node move, by at most 2% of a cell, so generic geometry is untouched.
Pinned test: core/test_cellalign.py, a flat slab with a two-sided 12 mm wall, meshed at h=0.0015 (8.000 cells, the coincident case) and h=0.0014 (8.571). Before: h=0.0015 gave 2712 degenerate faces and 4 non-manifold edges; after: both cells give 0 degenerate, 0 non-manifold, peak 21.7 and 14.8 deg.
On the chair's own patch at h=0.0015: 160436 faces against 172588 before, 0 degenerate (was 2712), 0 non-manifold (was 4), peak 85.7 (was 180). The fix costs no triangles: it removes them.
Second half, the declaration check: offset1.cell_coincidence(value, h, what) warns at the point of declaration with both numbers ("wall = 12 mm is exactly 8 cells at h = 1.5 mm"), called from the scene's mesh() before the field is built. Exact coincidence between a declared number and the grid is a degenerate configuration; same family as the coincident-wall and sub-cell-penetration rules the boolean and stair agents hit.
## Resolution-floor boundary of the moulded chair (same feature, three cells)
Thinnest sheet separation on the body: 6.73 mm. That is 2.24 cells at h=3.0 (PASS), 1.68 cells at h=4.0 (PASS, marginal), 1.35 cells at h=5.0 (FAIL, 1 pair at 3.68 mm, pass 8, 8534839b). So the moulded chair is resolved for cells of 4 mm and finer and is not resolved at 5 mm, and the test says so at the cell where it stops being true. This replaces any claim that pass 4's PASS was cell-independent: it is cell-independent over the range that matters (3 to 4 mm), not over every cell.

## Gap 4 workaround, two labelled builds beside the honest one (main's instruction: both, not one)
Pass 9 b5d41330 is the honest build: hard gate, the step, the gap named. It stays the exam result and nothing below replaces it.
The workaround is a scene expression, not a toolbox primitive: gated_fillet(..., fade) fades the cove in over `fade` metres of the gate field with a smoothstep instead of cutting it flat at the gate plane. It is in scenes/chair_moulded.py, FADE env var, labelled in the sheet title and the directory.
Measured series, all at h=4.0 mm, one variable (the fade):
- hard gate, 0 mm (b5d41330): thinnest opposed pair 6.62 mm = 1.66 cells; plane-straddle-only 306; creases 7161 of 430620 (1.66%); peak 80 deg.
- fade 12 mm (4257e8ca): 7.54 mm = 1.89 cells; 241; 6760 of 430284 (1.57%); peak 81 deg.
- fade 40 mm (c0a79256): 8.77 mm = 2.19 cells; 216; 5986 of 428454 (1.40%); peak 75 deg.
So the workaround is not cosmetic: each fade step buys real separation and removes creases, monotonically. Visually the step is still visible at 12 mm and is gone as an edge at 40 mm, where it reads as a soft change of curvature rather than a ledge; the side view keeps a slight kink at the seat-back junction.
The gap stays open: a real fade-gated fillet is still missing from the toolbox, and the fade is a workaround, not a fix.
## Striping on the back: two causes ruled out, the period test is not yet trustworthy
Ruled out: the redistance (same banding energy with and without: profile std 5.58 against 5.61) and point-splat aliasing (the renderer rasterises triangles with FACE normals). A flat plate put through the same render path at h=4.0 mm is clean, so the shading path does not produce bands on flat faces.
Period measured on the back panel of the three-quarter view: 11.6 px at h=4.0 mm and 4.1 px at h=3.0 mm, a ratio of 2.8, which matches neither the cell ratio (1.33, facet rows) nor a fixed size in metres (1.0). The signal is weak (rms 0.35 grey levels) and the h=3.0 figure sits at the analysis cutoff, so this is NOT yet a result. Next: measure the period from face-normal steps across a fixed row rather than from luminance.

## Striping: five causes ruled out, and the sixth is the picture's own 8-bit quantisation
Ruled out by measurement, in order: the redistance (same banding energy with and without, 5.58 against 5.61); point-splat aliasing (triangle rasteriser, camera-space face normals); the back panel's geometry (16740 faces, median tilt 0.00 deg in every 2 mm z band, mean step 0.000, peak to peak 0.000); supersampling (ss=2 and ss=4 give the same profile rms, 1.13 both); and the grazing angle (the three-quarter view has 0.8% of its visible area within 15 deg of edge-on, so the back panel there is nearly face-on).
What is left, and it fits every one of those results: the panel's shading is a shallow smooth gradient, 25.8 grey levels peak to peak across the crop, and it is quantised to 8-bit steps of exactly one grey level (111 distinct levels, consecutive gaps all 1.0). The visible bands are those single-level steps in a smooth gradient, which is a property of the picture, not of the mesh, and it is why neither a finer cell, a finer supersample, nor a different field changes it.
Renderer change made tonight, from main's instruction: every view caption now carries its GRAZING FRACTION, the share of visible area within 15 deg of edge-on, computed from the camera-space normal. Measured on the moulded chair at h=4.0 mm: front 1.4%, back 1.4%, left 2.9%, right 2.9%, top 13.7%, three-quarter 0.8%. A picture with a large grazing share cannot be evidence about that surface, and the reader cannot tell that from the image.

## Renderer: dither before quantising, and the two numbers that say how far a picture can be believed
Dither: half a grey level of deterministic noise is added before the 8-bit conversion, so a shallow gradient cannot band. It is the picture's stripes that go, not the model's surface.
Captions now carry both statistics per view, in one line: GRAZING FRACTION (share of visible area within 15 deg of edge-on) and TONAL RANGE (peak to peak grey levels across the visible subject). Measured on the moulded chair at h=4.0 mm: front grazing 1.4% tonal 135; back 1.4% / 137; left 2.9% / 138; right 2.9% / 134; top 13.7% / 142; three-quarter 0.8% / 140.
Consequence to keep: the TOP view is the only one with a real grazing share (13.7%), and it is the view the seat's dish is read from. A dish number read off a 13.7% grazing view wants a second view to confirm it.
Not yet claimed: that the stripes are visually gone. The row-profile rms went from 1.13 to 5.32 and distinct levels from 111 to 194, which is the noise appearing as expected, but a "no stripes" claim needs a zoomed before-and-after crop, not a whole-sheet look.

## Dither check at 3x, and it corrects the striping cause: the streaks are on the COVE, not the flat back
Same mesh, same camera, same light, same 320 x 300 px window, rendered twice at 1:1 and upscaled 3x nearest, DITHER=0 against DITHER=1 (renders/chair/dither_before_after_3x.png). Both halves show the streaks. Dithering does not remove them.
What the 3x view shows that the whole sheet could not: the streaks are DIAGONAL, they run along the shading gradient, and they lie on the seat-back COVE, not on the flat upper back panel. The earlier 0.00 deg flatness measurement covered z 0.56 to 0.79 m, the flat panel, which is genuinely clean; the cove is the curved region between 0.42 and 0.56 m and was never in that measurement.
So the cause is facet rows on a curved, shallowly lit surface: surface nets lays down rows of quads whose face normals step, and with flat face shading those steps show where the gradient is shallow. The fix is a finer cell in that region or interpolated (vertex) normals in the renderer, not dithering and not a different light.
Window rule, from main: a range, fraction or count must be computed over the thing being judged, and when it is computed over anything larger it must print the ratio. Here 25.8 grey levels on the panel against 137 on the whole subject, under a fifth, is a warning that the view figure cannot be used for the panel.
Dish caveat: the 10.4 mm in numbers.json is a rim-window artefact and must never be quoted without its window; the dish is 8.0 mm by design and the side section is the instrument, not the top view (13.7% grazing).

## Band count vs predicted facet rows (partial: the arc is not yet matched)
Direction changes along four scanlines through the cove window, no dither, 720 px 1:1: 6, 14, 21, 21, mean 15.5.
Predicted from the cell: 75 mm cove, quarter turn 118 mm of arc = 29.5 rows at 4.0 mm; 60 deg turn 79 mm = 19.6 rows; 50 mm radius quarter turn = 19.6 rows.
The two deeper scanlines (21) sit on the 19.6 prediction, under the 29.5, consistent with a 300 px window covering part of the cove. Right order, not proof: the next measurement is the arc the scanline itself crosses, from the mesh, against its own band count.
Dish, from the mesh with a window clear of the cove: seat top centre 442.05 mm, rim 450.07 mm at |x| 150-180 mm and |y| < 100 mm, dish 8.02 mm = the design value. The 452.5 mm rim and 10.4 mm dish in numbers.json are cove-window artefacts (the seat top reaches 467 mm inside that window) and must not be quoted without it.

## Rule for the shading work: the split angle IS the crease angle
The crease metric counts edges over a stated angle at a stated h; a smoothing split is the same quantity. If they are set differently the picture shows creases the metric does not count, or hides creases it does. So the split angle is taken from the same parameter the crease count uses (formcheck1.CREASE_DEG; chair_measure's THR is 25.0, so they already agree), both are printed on the sheet, and the hard-edge fraction in the picture is the metric's own number.
Refinement (main): the split angle is a PER-SHEET declaration, not a global constant. It defaults to CREASE_DEG but takes the angle the exam's own crease figure is quoted at, and the sheet prints the angle it used. A crease metric at 10 deg counts edges that a 25 deg split smooths away, and the reader then sees a clean surface beside a count that says otherwise. Worked case to check: the tower's 6.5 deg corners are corner sampling rather than design and correctly smooth away at 25 deg; showing them needs a 6 deg split and a sheet that says so.
Sheet title form: "shading split <angle> deg, N edges hard of M (f%)" - the same sentence as the metric, so a reader can check a crease against the count instead of taking either on trust.

## Pass 10 - the shading flag, and a verdict that changed because the instrument changed

SHADING. The flag is three states, not two: flat (face normals), smooth (every incident face blended), and smooth at a
DECLARED split angle. `formcheck1.rasterise(..., shading=, Nc=)` takes corner normals from `sheet_normals()`, built once
per mesh and reused by every view on a sheet; the split angle is a per-sheet declaration defaulting to CREASE_DEG and the
sheet prints the angle it used with the count it leaves hard ("shading split 25 deg, 7161 edges hard of 430620 (1.66%)").
Interpolation recomputes barycentrics from the WINNING triangle and the pixel centre after the z-buffer; carrying three
barycentrics per candidate pixel would cost more memory than the z-buffer itself.

Pins, core/test_shading.py (PASS): a flat plate renders identically in all three modes; one triangle with three different
corner normals carries their exact average at the centroid pixel (err 1.1e-16, the interpolation pin); a cube at a 25 deg
split is identical to flat (12 hard edges of 18 - the six diagonals of the two triangles per face are not edges of the
shape) and at 120 deg identical to smooth; a sphere at a 25 deg split is identical to smooth (sharpest edge 14.9 deg);
a shuffled sphere renders the same pixels (diff 2.8e-16).

THREE MODES AT ONE WINDOW, one mesh (24028532, h=4.0 mm), one camera, one light, 171 mm across the front-left leg-seat
cove (renders/chair/shading_25deg_24028532): flat grazing 0.8% tonal 140; smooth 0.8% / 143; split 0.8% / 141. Smooth
against flat: mean 1.21 levels, max 31. Split against flat: mean 1.17, max 24. What the numbers do not say and the 3x
strip does: the flat cove is a staircase of facets, smooth blurs the cove's throat into a soft lump, and split keeps the
throat's hard edge as a crisp feature while blending the cove's own curvature. The staircase in the flat render is the
"streaking" this log chased through redistance, splatting and dithering: it is facet shading, and no amount of dither
was ever going to remove it.

EVERY RENDER-DERIVED NUMBER MOVES WITH THE MODE. Grazing fraction and tonal range are computed from the shaded normals
and the shaded pixels, so a figure from a flat sheet is not comparable with one from a split sheet. Pass 10 records both
per view in numbers.json with that sentence beside them.

THE VERDICT ROW CHANGED, AND NOT BECAUSE OF THE SHADING. Pass 10 prints resolution floor FAIL: thinnest opposed pair
3.78 mm against a 4.0 mm cell (pass 9 printed PASS at 6.62 mm). Same mesh, same hash b5d41330. The instrument moved under
it: commit 297e4a7 replaced "the two normals face each other" with "material lies between the two sheets". Re-measured
myself at n=120000 samples: 2 pairs under one cell, and BOTH are corners, not walls. 3.858 mm at x -194, y +239, z 431 mm,
between the seat underside (normal -z) and the back's front face (normal +y); 3.784 mm at x +219, y +191, z 2.4 mm,
between the foot's outer face (normal +x) and its bottom face (normal -z). Both sit on a SHARP EDGE made by a plane cut
(the foot clipped at z = 0, and the cove cut at the gate plane - gap 4's knife edge). Across a sharp edge two faces are
arbitrarily close, and "material between" is true there, so the corrected test admits corners the antiparallel test
rejected. The test needs the pair separated ALONG the surface normal (near-antiparallel faces), or corners will keep
failing a wall test. Reported as a gap; the sheet keeps the FAIL it prints, because that is what the current instrument
says, and a sheet may not print a verdict its instrument does not give.

TOOLBOX BUG, FIXED. `component_roles(V, F, lab, comp_closed)` raised UnboundLocalError on the array form: V was only bound
on the Mesh path, so every MULTI-COMPONENT mesh died inside Mesh(). A clipped local mesh at a 2.5 mm cell is two
components where the 1 mm clip was one, which is how it surfaced. Pinned in core/test_component_roles.py (one component
and two components, roles solid/solid, volumes 1e-3 and 2e-3 m3).

GOTCHA, NOT A BUG. `Mesh(V, F)` renumbers vertices, so its `.F` is not the F you passed in. Pass `M.V` and `M.F` together
to anything downstream (the rasteriser, corner normals) or the normals will be aligned to the wrong triangle ids. It cost
an hour of chasing a phantom rasteriser fault: a brute-force reference built from the pre-Mesh arrays disagreed with the
rasteriser on 766 of 4096 cube pixels, and the rasteriser was right.

## Instrument fixes after pass 10, and the closure claim re-measured

WALL TEST, FIXED. sheet_separation now requires all three: the two faces are ANTIPARALLEL (dot < -0.5), material lies
between the sheets, and the faces are not adjacent. Either condition alone admits a class of pair that is not a wall:
antiparallel alone missed a hollow's cavity shell (the 9.7 mm wall reading PASS), material-between alone admits a CORNER,
where two faces meet at a sharp edge and are arbitrarily close with nothing between them. Measured on this chair after the
fix, at h=4.0 mm, n=120000 samples: 2 pairs pass "material between" under one cell and 0 pass antiparallel, so the count
is 0 and the closest opposed pair is back to 6.62 mm = 1.66 cells, exactly the pass-9 figure. The verdict returns to PASS
with the fixed instrument, and the diagnostic that settles it is the two counts side by side, now printed in the numbers.
The pass-10 FAIL was the instrument, not the chair; it is logged as an open finding naming the instrument and the commit
(297e4a7) rather than the mesh.

SHEET, THREE FIXES. The header said h = 4.0 mm while the footer said "h not given", because analyse was called without h:
it is now passed, so the footer and the header agree. The scale bar said "0.1023 units" while every other number on the
sheet is metres: contact_sheet and analyse take a unit label and the chair sheet passes m. A per-view caption could sit
on the object and read as part of it (the three-quarter caption ran into the backrest): every caption now draws its own
ground before its text.

CLOSURE, TWO MEASURES. The edge key was a*len(V)+b in int32 until it was fixed, which overflows above 46340 vertices, so
this mesh (143536 vertices, 430620 edges) is exactly the case that fault would have hit. Re-measured with
scripts/closure_ray.py, which uses no edge keys at all: edge parity 0 edges not shared by exactly two faces of 430620,
ray parity 0 of 400 odd rays, 287080 faces. The two measures fail differently and they agree, so CLOSED stands.

## Rule, from the wall test: a test must not be replaced by a weaker one

Pass 10 did not add a guard, it REMOVED one: "the two normals face each other" was replaced by "material lies between",
and the weaker test is what let two corners in. The rule, in the user's words: A TEST MUST NOT BE REPLACED BY A WEAKER
ONE. A new condition is added alongside the old one, never instead of it, and a verdict that changes when a test is
replaced is telling you the replacement was a regression, not a correction. Corollary that this log already lives by: a
test that fails on a feature every object has (a sharp edge) is broken, not strict, and it fails with a number small
enough to look like a real thin wall, which is the worst failure mode there is.

## Sheet, third pass on the house form

CAPTION BAND, NOT A CAPTION BOX. Drawing a caption inside the panel put it on the subject: at the 0.94 fit a tall object
reaches within 19 px of the panel edge, and a light strip over it reads exactly like a cropped edge (the three-quarter
backrest's top came out as a straight horizontal line where the strip crossed it). The panels now reserve a 34 px band
under each cell and every label and caption lives there. Verified as pixels AND as numbers: subject bbox margins per
panel, 19 px top and bottom on the three-quarter, no text inside any panel.

PEAK LINE REMOVED. "peak NOT QUOTED unless it survives (peaks 80 deg at 4.0 mm, 80 deg at 4.0 mm)" quoted the peak in
the act of withdrawing it. Peaks are withdrawn project-wide; the fraction over a stated angle carries the crease
statement on its own.

CREASE CLAUSE PRINTED ONCE. On a one-cell sheet the two cells are the same cell, and the same number in two wordings
reads as two measurements. One clause per cell; two cells print as "at h = A and at h = B".

## Arc-matched band count, and the fit margin on the sheet

BAND COUNT, MEASURED WHERE THE BAND IS. scripts/chair_arcbands.py renders the cove window in flat and in split on the
same mesh, camera, scale and light, and for four scanlines reports the arc the line crosses on the surface, the arc in
cells, the triangles it crosses, and the grey step AT EACH TRIANGLE BOUNDARY.
Result at h=4.0 mm, split 25 deg: a scanline crosses 38-58 cells of surface in 92-142 triangles (about one triangle per
0.4 cells - a grazing crossing, which is why a scanline sees so many facets). At those boundaries the median step is 0.0
levels in BOTH modes, because most neighbouring triangles are near-coplanar and their shared edge is invisible. The
facet banding lives in a minority: 9, 11, 13, 9 of 125, 141, 120, 91 boundaries step more than 2 levels under flat, and
0, 0, 3, 3 under split. So the bands are facets, they are concentrated where the dihedral is large, and the split
removes them; and a plateau count over the whole row cannot say this, because a steep smooth gradient at 8 bits also
produces plateaus of 2-3 px. That is the correction to my own first attempt at this counter, which called a smooth ramp
77 bands.

FIT MARGIN. Every panel's caption now carries "fit margin N px", the smallest gap between the subject and the panel edge.
On this sheet: 70 px for the three orthographic views, 166 px for the top, and 19 px for the three-quarter - which is the
panel where the fit is nearly exhausted, now visible on the sheet instead of being noticed later as a straight edge.

## Section loops labelled with their own areas, and the dish contour identified by area

loops_with_area(seg) chains a section's segments into closed polylines and takes the shoelace of each, and sections_sheet
now labels every loop on every panel (L1, L2, ... with mm2, largest first). A panel with three loops and one total area
cannot say which loop is the outline, which is the cavity and which is the feature a reader is trying to identify.

THE DISH CONTOUR, BY AREA. At z = 0.443 m the plan section has three loops: the seat outline 209909 mm2, the back
42631 mm2 (centroid y +180 mm), and a circle at the centre of 14144 mm2, equivalent radius 67.1 mm. The design's dish
sphere has R = (0.19^2 + 0.008^2)/(2 x 0.008) = 2.2603 m and its centre 8 mm below the seat top, so a plane 7 mm below
the top cuts it at r = 60 mm. Measured 67.1 mm against 60 mm predicted, on a 4 mm cell: that circle is the dish contour,
and the identification rests on the area rather than on the eye.
The circle at z = 0.434 m is NOT the dish: the same sphere has no intersection there at all (its lowest point is 0.442),
so the 54389 mm2 loop with equivalent radius 132 mm at that height is some other feature and is not named here until it
is measured. Naming it from a picture is how the "circle at 0.434 is the dish" claim would have gone wrong.

## Loop areas belong in the caption line, not inside the drawing

The first version put "L1 4190 mm2" inside each panel at 5.5 pt. At the size the sheet is read those numbers are a few
pixels tall: eight labels nobody can read, and one header total everybody can. Same fault as the caption strip, from the
other direction - text inside a drawing either covers the subject or is too small to serve. The drawings now carry the
markers L1..Ln only, and the caption line under each panel carries the areas at caption size, wrapped to two lines when
there are more than four loops. The area progression's largest section is annotated with its position and value
("largest section at 48%: 0.1802"), so the step in the curve is named rather than left for the reader to interpret.

## Pass 11: the two-cell sheet

Pass 11 is the same geometry at BOTH cells with the split shading: reference h=3.0 mm, second cell h=4.0 mm, and the
verdict carries both cells' crease populations in one clause.
VERDICT pass 11 bf1a7b04 | fold-backs PASS | resolution floor PASS, thinnest opposed pair 5.58 mm = 1.86 cells at
h=3.0 mm | self-intersection PASS, 0 crossing pairs, plane-straddle-only 185 | creases 8724 of 766200 (1.14%) at
h=3.0 mm and 7161 of 430620 (1.66%) at 4.0 mm, concave 6903 and 5445.
The pair narrows with the cell as it must - 6.62 mm at a 4.0 mm cell, 5.58 mm at 3.0 mm - and the verdict holds at both.

WHY IT TOOK THREE ATTEMPTS, AND THE FIX. A two-cell report exceeds a single call's limit unless the work is cached and
nothing is computed twice. Two things were being computed twice: the corner normals (rebuilt on every draw of the sheet,
13 s each on a 287k-face mesh - analyse draws the sheet once before the verdict and once after) and the crease
populations (recomputed per run). Normals are now built once per mesh and passed into both draws; crease counts and
builds are cached by mesh hash, with the cache line printed so a reader knows where the number came from. The report
driver also prints a timestamp per stage, because "it timed out" is not a diagnosis.

CELL NOTE FIXED. The auto cell note read "5.58 mm = 0.00 cells" because it looked up a key sheet_separation does not
set; it now divides by the cell it is quoting.

## Resolution floor: three cells, and the value settles

Measured on the same geometry at three cells, n=120000 samples, seed 0, with the three-condition test:
h=4.0 mm 6.62 mm = 1.66 cells | h=3.0 mm 5.58 mm = 1.86 cells | h=2.5 mm 5.48 mm = 2.19 cells.
The pair drops 1.04 mm from 4.0 to 3.0 and 0.10 mm from 3.0 to 2.5, so it is converging to about 5.5 mm, not still
descending, and the margin in cells RISES as the cell refines. The sheet therefore quotes the floor as a bound - "at least
5.58 mm = 1.86 cells" - because while a quantity is still moving with the cell, the number is an upper bound on the pair
and only the bound is supported. The three-cell series is in this log and in the numbers; the sheet measured two of them.

## Scale bar, measured back out of the saved file

The bar is the only long run of its own colour (30) anywhere on the sheet, so it can be found and measured after the fact:
62 px at 587.6 px/m = 0.1055 m against 0.1024 m declared, 3.1% high, which is the two endpoint pixels of a 60.2 px line.
A declared scale on a sheet whose job is dimensions is the one place a declared number is not good enough.

## Timber, re-measured under the corrected wall test (pass 10)

Timber pass 9's PASS predates 297e4a7, so it was a pass from a different instrument. Re-run under the corrected test with
the split shading at both cells: VERDICT pass 10 b6e65c5b | fold-backs PASS | resolution floor PASS, no opposed pair
within 3x the threshold (the timber chair is solid members, so it has no two sheets to be thin) | self-intersection PASS,
0 crossing pairs, plane-straddle-only 1411 | creases 19301 of 387942 (4.98%) at h=3.0 mm and 15579 of 216444 (7.20%) at
h=4.0 mm, concave 2023 and 1451. The timber crease population is three times the moulded one, which is the shape: every
edge of a square member is a hard edge and a visible boolean.

## The floor, stated the way it can be supported (pass 12), and two laws

LAW, and it is the argument for the third cell: A MARGIN THAT GROWS IN CELLS AS THE CELL REFINES IS A GEOMETRIC
CLEARANCE; ONE THAT SHRINKS IS THE SAMPLING. 1.66 -> 1.86 -> 2.19 cells while the pair went 6.62 -> 5.58 -> 5.48 mm. If
the thinnest pair were an artefact of the sampling, refining the cell would shrink the margin; it grows, so the clearance
is real geometry and the verdict gets STRONGER at the finest cell.

LAW, from the same measurement: A SAMPLED MINIMUM IS AN UPPER BOUND AND A FAILURE TO FIND, NOT A PROOF. A finer cell finds
more pairs, so the measured minimum can only fall as the cell refines; and nothing can be said about the gaps between
samples. So the verdict line says what the instrument found and how far above the threshold it is, never "at least":
"resolution floor: PASS | no opposed pair thinner than 5.48 mm found at h=2.5 mm (2.19 cells, 2.19x the threshold;
converging from above - a sampled minimum can only fall as the cell refines)". Quoting the finest cell is both the
truest and the strongest statement; quoting a middle cell throws the stronger result away.

PASS 12 is that sheet: reference h=2.5 mm, second cell h=3.0 mm, split shading, creases 10212 of 1108884 (0.92%) at
2.5 mm and 8724 of 766200 (1.14%) at 3.0 mm, self-intersection 0 crossing pairs with 1236 plane-straddle-only.

TIMBER, "none mm". The timber chair is solid members and has no two sheets to be thin, so the floor sentence reads "no
opposed pair (solid members)" instead of a value slot pretending to be a length. Its crease population, 4.98% at 3.0 mm
against 7.20% at 4.0 mm, is about three times the moulded one at both cells, and that is the SHAPE rather than a fault:
every edge of a square member is a hard edge and a visible boolean, which is what the brief asked for. A reader who sees
three times the creases will otherwise read three times the trouble.

SCALE BARS, PROJECT CONVENTION. Three agents reached the same answer independently tonight: a bar drawn with a line of
width w spans its endpoints inclusively, so measuring the drawn bar out of the saved file reads one to two pixels long,
and the honest form is the measured value with the one-pixel equivalent beside it and the declared value beside that -
"62 px at 587.3 px/m = 0.1056 m (+/- 0.0017 m, one pixel), declared 0.1024 m - agrees within two endpoint pixels".

THE RINGS IN THE TOP VIEW, MEASURED, AND THE PREDICTION THAT FAILED. The pass-12 sheet showed faint concentric rings
across the seat pan that the 3.0 and 4.0 mm sheets do not. Three explanations were on the table: the dish contour
resolving itself, a wall band that is not an integer number of cells (12 mm is 4.8 cells at 2.5 mm, 4.0 at 3.0 mm,
3.0 at 4.0 mm), and an image-grid alias. A build at h=2.4 mm, where 12 mm is exactly 5.0 cells, was the test.

It failed. h=2.4 mm shows MORE structure than h=2.5 mm, not less: 85 direction reversals along a seat row against 83,
at the same median pitch of 4.77 mm. The integer-cells hypothesis is wrong, and it is wrong in the direction that
matters - the wall dividing exactly by the cell does not clean the surface up.

What the rings are, measured on two instruments. First, they are not concentric contour bands at all: an azimuthal
average of the grey about the dish axis has ZERO steps of 2 grey levels or more at every cell (3 to 6 steps of one level,
at every cell including 3.0 and 4.0 mm). So "concentric rings" was my reading of a pattern that is not concentric, and
the row-reversal count I first used is a plateau-type instrument - the same fault the band counter had.

Second, the pitch follows the CELL, not the shape and not the image grid. Median pitch along a seat row: 4.77 mm at
2.5 mm (1.91 cells), 4.77 mm at 2.4 mm (1.99 cells), 5.57 mm at 3.0 mm (1.86 cells), 7.16 mm at 4.0 mm (1.79 cells).
Control on the image grid: at 2.5 mm, rendering the same top view at 720 px and at 1440 px leaves the pitch at 4.77 mm
while it doubles in pixels (3.00 px to 6.00 px), and halves the per-pixel grey step (1.09 levels to 0.57). The pitch is
in the mesh; the pixel grid only decides how many pixels a cycle gets.

What makes it VISIBLE only at the fine cells is that step per pixel, not the amplitude: the excursion over one cycle is
about 2 to 3 grey levels at every cell, but a cycle is 3 px wide at 2.5 mm and 4.5 px wide at 4.0 mm at 629 px/m, so
only the fine builds put a visible ripple inside one pixel. This is a RENDER-side visibility of a MESH-side ripple, and
the two must not be quoted as one number.

LAW, from the failed prediction: A PREDICTION THAT FAILS IS A RESULT AND GOES IN THE LOG WITH THE NUMBER THAT KILLED IT.
A build is cheap; a plausible mechanism left standing is not.

CREASES ARE LINES, BUT QUOTE THE EXPONENT WITH ITS WINDOW. Crease count against 1/h across four cells - 7161 at 4.0 mm,
8724 at 3.0, 10212 at 2.5, 10392 at 2.4, against 430620 / 766200 / 1108884 / 1199652 edges - fits exponent 0.74 over
1.67x in 1/h. An area-driven population would be 2, a line population 1, a fixed unresolved set 0. The local exponents
are 0.69 (4.0 to 3.0), 0.86 (3.0 to 2.5) and 0.43 (2.5 to 2.4), so the population is line-like, not area noise, but the
exponent is not stable over this range and the last step is nearly flat: 10392 against 10212 for a 4% finer cell. The
crease FRACTION falls 1.66% to 0.87% across the four cells, which is the same fact seen the other way - the creases grow
slower than the area. Quote 0.74 with the four cells and the three local values, never 0.74 alone.

THE ALTERNATING-DIAGONAL HYPOTHESIS, TESTED AND DEAD. A two-cell period is the signature of a checkerboard diagonal
orientation, so that was the leading mechanism for the pan ripple. Instrument: on the 2.5 mm pan, 31468 triangles at 2.23
per cell, each triangle's normal dotted with the area-weighted mean of its edge-neighbours, binned by cell on the
marching-cubes grid, then autocorrelated. A checkerboard puts neighbouring cells in ANTIPHASE, so lag 1 would be
negative. Measured: +0.36 in x, +0.36 in y at 2.5 mm (+0.28, +0.31 at 4.0 mm), +0.16 at lag 2 and +0.29 across the
diagonal - a smooth field decaying with distance, antiphase nowhere. The diagonals do not alternate; the ripple is not a
triangulation artefact and a consistent diagonal would not fix it.

WHAT THE SAME INSTRUMENT FOUND INSTEAD, and it is the better lead: the pan's local facet deviation from its own
neighbours is TEN TIMES larger at the fine cell - rms 0.0011 rad at 2.5 mm against 0.0001 rad at 4.0 mm. Smooth geometry
converges under refinement; this roughens. The pan's isosurface is not settling. Next question is the dish subtract: a
sphere of R = 2.2603 m meeting the grid at a shallow angle is a near-tangent field, which is exactly where the gradient
stops being axis-friendly and the extracted surface terraces.

THE MEMBER AT FAULT IS THE PAN, NOT THE WALL. Recorded because the whole exam argues about the wall and a reader who has
followed it will assume otherwise.

CORRECTION, AND THE TWO TANGENCY TESTS. The entry above says the pan's facet deviation is ten times larger at the fine
cell. That was TWO errors at once: the selection window (normal z > 0.5) caught the wall band and the seat's edge roll,
and the figure quoted as "rms 0.0011 rad" was the rms of a normal DOT PRODUCT, not an angle. Re-measured with a
near-vertical selection (nz > 0.985) and reported as an angle:

  flat rim, facet angle against the area-weighted mean of edge-neighbours: 3.186 deg at 4.0 mm, 2.590 at 3.0,
  1.648 at 2.5, 2.007 at 2.4.
  dished pan, same instrument: 0.329, 0.334, 0.844, 0.696 deg.

The flat surface's facet deviation FALLS as the cell refines. The surface converges, and the convergence-failure reading
was mine, not the mesh's.

TANGENCY, TWO TESTS, BOTH NEGATIVE. (1) Dish against flat rim at a fixed 2.5 mm cell: dish 0.844 deg, rim 1.648 deg -
the dish is SMOOTHER than the flat seat, so the roughness is not on the dish. (2) Dish radius moved by rebuilding at dish
depths 4, 8 and 16 mm (R = 4.51, 2.26, 1.14 m): 0.639, 0.844, 2.218 deg. A near-tangent field would make the flatter dish
rougher and would carry the roughness with R; it does neither, and the rim control is identical to three decimals between
the 4 and 8 mm builds because it is the same triangles. The dish's tangency is innocent.

WHAT THE PAN'S SURFACE IS: sound, and the ripple is the READOUT. The last sub-degree of facet-to-facet normal change is
enough to move the grey one or two levels, read out at 3 px per cycle at 2.5 mm against 4.5 px at 4.0 mm. The surface is
not rough; the picture of it is. Which is the same law as the resolution floor's, one level down: quote the cell against
the render, and do not let a readout artefact be filed as a geometry fault.

LAW, from the correction itself: A SELECTION WINDOW IS PART OF THE INSTRUMENT, and a normal dot product is not an angle.
Both errors made the number look ten times worse than it was, and both would have survived into the report if the second
test had not disagreed.

RIM WINDOW FIXED, AND THE BACK PANEL SEPARATED FROM THE SEAT. The rim window was keyed on radius, which catches the
seat's 14 mm edge round at some cells and not others; keyed on DISTANCE TO THE SEAT EDGE instead (more than 22 mm from
it), the control becomes a control: rim 0.540 deg at 4.0 mm, 0.406 at 3.0, 0.707 at 2.5, 0.425 at 2.4 against dished pan
0.364, 0.120, 0.825, 0.750. Both sub-degree, same order, and neither trending with the cell - the surface sits at a noise
floor of about half a degree. So the roughening reading is withdrawn AND the convergence reading is not claimed: the
number does not move.

BACK PANEL, SEPARATED. Same row instrument: at 720 px the back panel shows 32 reversals at a 4.77 mm pitch = 3.00 px; at
1440 px the reversals collapse to 4 with no fine pitch left and the mean grey step falls 0.51 to 0.31 levels. The 3-px
structure vanishes at double resolution, so it is an image-grid artefact and not mesh structure - the OPPOSITE of the seat
pan, whose pitch held at 4.77 mm while doubling in pixels. The two are not the same phenomenon and the back panel needs no
geometry work.

LAW, added to the two instrument laws above: A CONTROL THAT READS FAR FROM ITS SUBJECT IS NOT A CONTROL. Both of tonight's
wrong numbers announced themselves through a control, not through the subject.

WHAT SETS THE SEAT RIPPLE'S 2-CELL PERIOD: THE FIELD, NOT THE EXTRACTOR. Three builds at h=2.5 mm, one instrument
(reversals along a seat row, pitch in cells, mean grey step per pixel):

  analytic sphere, R = 2.2603 m, same radius as the dish, extracted by the same surface nets: 14 reversals, pitch 1.34
  cells, mean |step| 0.02 grey levels. SMOOTH. The extractor does not ripple on a clean smooth surface at this cell, so
  the topology is innocent and the pan is not.
  chair SOLID, REDIST=0, seat box only: 25 reversals, pitch 1.90 cells, mean |step| 0.29 levels. The period is there
  already, at a seventh of the amplitude.
  chair full build, REDIST=1 plus the 12 mm wall band: 83 reversals, pitch 1.91 cells, mean |step| 1.09 levels.

So the period comes from the chair's own field and the amplitude from the band. The chair's seat top is the same sphere
as the analytic control, so the difference is not the shape - it is that the chair's field is a COMPOSITION (max/min, a
subtract, then a band), whose gradient magnitude varies across the pan, so the surface-nets vertex - the mean of the edge
crossings, which is only unbiased where |grad| = 1 - lands unevenly cell to cell with the quad topology's 2-cell pattern.
The wall band and the 2 mm-lattice redistance then amplify it 0.29 -> 1.09 levels without moving the period, which is
what an amplifier does and not what a source does.

That is the same finding as gap 3 in the report, seen at the pan instead of at the cove: a field offset is a distance only
where |grad| = 1, and where it is not, the extracted surface is displaced by an amount that varies with the cell.

TIMBER SECTION SERIES, VERIFIED. 24 panels over the height. The 32 mm seat is sampled by four sections at about 8 mm
steps (50, 52, 52 and 53 per cent of the height) against a 17 mm step elsewhere, so the dense band is present on the
timber series too. Below the seat, four leg loops of about 1000 mm2 each sum to 4014 mm2, which is 4 x a 24-32 mm square
member; at 50 per cent the loop jumps to 202331 mm2, the seat; and the dish contour appears again at 52 per cent as a
14144 mm2-class circle identified by area rather than by eye. The area progression annotates the largest section with its
position, so the step is named rather than left to the reader.

TWO THINGS THAT MAKE THE THREE NUMBERS READABLE. (1) The sphere's 14 reversals at 0.02 grey levels is the INSTRUMENT'S
FLOOR at this cell, not a small ripple - it is what smooth means on this instrument. Stated as the floor, the solid
field's 0.29 is a real signal at fifteen times it, not a judgement call about what counts as rough. (2) The PERIODS
differ: 1.34 cells on the sphere against 1.90 and 1.91 on the chair. That is a second, free refutation of the extraction
lattice - a periodic artefact of the grid would carry the SAME period in both builds, and instead the period moved with
the field.

GAP 3 IS A TOOLBOX FINDING, NOT A CHAIR FINDING. "A field offset is a distance only where |grad| = 1" now has two sites on
one object - the cove and the seat pan - so it is a statement about the composition operators rather than about a feature.

THE LOCAL 1 mm CHECKS ARE BLOCKED ON THE EXTRACTOR, NOT OPEN ON THE CHAIR. Stated in the report so they do not read as
unstarted work: mesh_extract is one dense grid with no local refinement path, so a whole-chair fine cell is out of reach at
any useful cost. If it gains a local path the two checks come back. Until then this exam has nothing left that its own
instrument cannot reach.
