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
