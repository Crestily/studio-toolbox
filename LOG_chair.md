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
