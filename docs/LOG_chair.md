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
