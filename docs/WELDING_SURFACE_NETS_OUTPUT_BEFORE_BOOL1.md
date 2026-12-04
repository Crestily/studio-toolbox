# Welding surface-nets output before bool1 (weld, then validate, then operate)

Measured on a fused donkey: core41.fuse of 13 sweep_fields, mesh_extract at h = 8 mm, 66,828 verts, 133,680 tris, scene size 2.018 m. Tolerances in metres; the right one is about 0.15 of a cell.

## The problem
Raw fuse()/mesh_extract output is not a valid bool1 solid. bool1.validate rejects it: 14 non-manifold edges (each shared by 4 faces) and 28 edges with inconsistent winding. They are near-coincident vertex pairs 0.1 to 1.1 mm apart (1 to 14% of a cell), where a thin section pinches (9 in single parts: ears, tail root, hind-leg hock) or in a fillet between parts (5). No zero-length edges, so a tiny tolerance finds nothing.

## Tolerance sweep (bool1.check: closed, manifold, flipped edges)
| weld tol (m) | non-manifold edges | notes |
|---|---|---|
| 1e-7 (relative to scene) , 1e-6, 1e-5 | 14 | finds 0 pairs. Does nothing. |
| 1e-4 | 14 | 11 pairs |
| 3e-4 | 9 | |
| 6e-4 | 8 | |
| 1.0e-3 | 1 (+2 flipped) | validate still FAILS. Only a winding-aware check sees it; an undirected edge count says 0. |
| 1.2e-3 (0.15 cell) | 0 | first clean tolerance, validate PASSES |
| 1.5e-3, 2e-3, 3e-3 | 0 | also clean; volume drifts 0.1850358 -> 0.1850349 at 3e-3 |
bool1.weld and a plain union-find weld gave identical results at each tolerance.
Use roughly 0.1 to 0.15 of the cell size (h). 1e-7 of scene size is the wrong tolerance for surface nets.

## Side effect
Welding at 1.2e-3 also clears most slivers: 191 triangles over aspect 10 before, 4 after (worst aspect 14.9, p99 4.4; bool1.quality). Welding dropped about 0.3% of triangles; volume changed in the 7th digit.

## Order
weld -> bool1.validate -> operate. Check with bool1.check, not only an undirected edge count.

## Evidence: two cuts on the welded mesh (66,658 verts, 133,312 tris)
1. Hoof slice: cut_plane at y = 0.05, keep above, capped. 3.1 s, 0 retries. Closed, manifold, 0 boundary, 0 flipped, 130,764 tris. Volume 0.185036 -> 0.183870; removed 1.17e-3 m3, near my estimate of 1.26e-3 from the four leg sections.
2. Symmetry-plane cut: cut_plane on z = 0 (the mesh is mirror symmetric, so many vertices lie on the plane), keep one side, capped. 52.9 s, 4 retries, 27 defects. Closed but NOT manifold: 9 non-manifold edges, 18 flipped. Volume 0.092465 vs exact half 0.092518 (0.06% off). Cause: the cut plane runs through lines of coincident/coplanar vertices, the near-tangent weak spot already named in LOG_bool1.md. I did not try an offset plane.
Not tested: drill, subtract of a second solid, union with a fused part, bool1 on a mesh with the extra stripe field.

Caveat: the mesh was welded in the donkey agent's own script, not a toolbox function. The 0.15-of-a-cell figure comes from one mesh at one cell size (8 mm).
