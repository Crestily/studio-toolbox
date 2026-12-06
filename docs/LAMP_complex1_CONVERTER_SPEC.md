# Spec: mesh_field(V, F, h) - a mesh-to-signed-distance converter

Written for the kernel lane. This is a spec, not code, and it exists because `blend1.blend` names
`mesh_field(V, F, h)` in its docstring and no such function exists anywhere in the repo. The only
mesh-to-distance primitive today is `bool1.inside_sdf(M, Q, k=12)`, which returns a tuple and is a
k-nearest inside test, not a signed distance. Until this exists, G5 cannot run at body level on the
real trimmed shade, and no full gate pass can be green.

## 1. What G5 calls

```
field = mesh_field(V, F, h)
f     = field(P)          # P: (N,3) float64 array of points in millimetres; f: (N,) float64, millimetres
field.bmin, field.bmax    # (3,) float64 arrays, the bounding box blend1 clips against
```

`V` is (n,3) float64 in millimetres, `F` is (m,3) int face indices. `h` is the cell size in millimetres
of the grid the caller intends to evaluate on; it is an accuracy request, not a grid to allocate.

Requirements on the callable: accepts any N from 1 to at least 5e6, allocates no more than ~2x the
input size, never mutates V or F, and is deterministic (same input, same output, bit for bit).

`blend1` accepts solids as "fields f(P)->signed distance (negative inside) with .bmin/.bmax", so the
returned object must satisfy exactly that shape and nothing more.

## 2. What the field must mean

- **Signed distance to the closed surface**, in **millimetres**, **negative inside**, **positive
  outside**, zero on the surface.
- 1-Lipschitz: |f(x) - f(y)| <= |x - y|. `blend1` and the grid march rely on this; a field that
  violates it silently invalidates the measured feature size.
- The sign is exact, everywhere, including inside thin walls. A 3 mm shade wall is the case that
  matters here: a field that leaks across it turns a 3 mm solid into a 6 mm one and the cap moves.

**Unit note, and it is a defect to fix:** `blend1`'s docstring says radius `r` is in metres and the
gate's G5 line prints "3 m". The numbers are millimetres - the measured feature size at the
shade/collar junction is 3.0, which is the shade wall, 3 mm thick, and the cap printed as "1.5 m" is
0.5 x 3.0 mm. The converter must be millimetres and the two mislabels should be corrected in the same
pass, or the next person will read a 1000x error into a refusal that was right.

## 3. Which side a cove lands on

With inside negative, the material a cove (concave junction) blend adds sits in the thin wedge
**outside both solids**, where both fields are small and positive, between the two surfaces. So the
converter's job is to be *exact in that wedge*: it is the region where a truncated or clamped field
does the most damage, because a fillet of radius r is built from distances of order r there.

Consequence for the sign convention: an inverted field (winding reversed) puts the wedge on the
negative side, the blend then *removes* material instead of adding it, and the result is a cutter that
still passes a component count. That is the failure this spec is most concerned with.

## 4. Accuracy G5 needs, and why

- `blend1.MIN_CELLS = 3.5`, so at the patch radius used (r = 1.2 mm) the grid is h <= r/3.5 = 0.34 mm.
- The field error must be small against a cell: **target |error| <= h/10 (0.034 mm at h = 0.34)**,
  and **never worse than h/4 (0.085 mm)** anywhere within r of the junction.
- Why that number: the cap is compared at 0.5 x the measured feature size. Feature size is measured
  along the inward normal, so a field error e shifts it by about e. On a 3 mm wall, 0.034 mm is 1.1%,
  which cannot flip a refusal; 0.085 mm is 2.8%, which still cannot. A field that is 10% off changes
  where the tangent arc meets the flat faces and leaves a visible crease at the junction - which is
  the exact defect the blend exists to remove, so an inaccurate field makes the blend pointless
  rather than merely approximate.
- **Two different errors, and they are not added together.** The converter's own error is measured
  against the POLYHEDRON, because the polyhedron is what it is asked for: `|f(P)|` equals the true
  distance to the triangle set, held to 1e-9 mm (measured 0.000e+00 mm against a brute-force
  all-triangles answer on 200 points x 5120 triangles, and 8.882e-16 mm against the closed-form box
  SDF of a cube on 20000 points including edges and corners). Any difference from an ANALYTIC surface
  is the mesh's faceting error, which is a property of the mesh and its face count and not of the
  converter: on a 10 mm sphere the sagitta measures **1.1367e-02 mm at 5120 faces** (under its own
  circumradius bound of 1.1948e-02 mm) and **7.1145e-04 mm at 81920 faces**. A 1e-3 mm agreement with
  a sphere is therefore a requirement on the MESH, met at about 8e4 faces, and never something a
  correct converter can deliver at 5120.
- Far from the surface the rule is a stated ABSOLUTE tolerance, not a percentage of the distance.
  A relative rule is what made the pointwise path unaffordable (section 5): "1% of the distance"
  cannot be certified without touching every triangle whose centroid is within d + rad, so its cost
  grows like d/edge all the way out and never relaxes. The far field gets `far_tol`, an absolute bound
  in millimetres, **default 0.1 mm**, and the sign is propagated exactly everywhere rather than
  approximated. 0.1 mm is 1.2e-4 of a 3 mm wall, so it cannot move a blend or a contact. The guarantee
  the field carries is stated as **exact in the band, bounded outside it, sign exact everywhere**, and
  the bound is printed by the field's own report rather than left implicit.

## 5. Cost it may charge at the lamp's box

The shade's field box is about 112 x 112 x 72 mm. At h = 0.34 that is 23 million cells - the 23M that
G5 already reports as the reason body-level was never run.

- **Cost is stated per band, not as one global figure.** Measured on one vCPU (load 0.62) on the
  5120-face test sphere, exact pointwise evaluation:
  - one-cell band (+-h, 0.34 mm): **2.2e5 points/s**, 0 candidate refinements per point;
  - +-1.2 mm (the patch radius): **1.1e5 points/s**, 10 candidates per point;
  - +-5 mm: **3.3e4 points/s**, 51 candidates per point;
  - the [-20,20]^3 benchmark (1e5 uniform points): **1.3e4 points/s**, 451 candidates per point.

  The last number is why a single floor was wrong in both directions. Exact evaluation at distance d
  needs every triangle whose centroid is within d + rad, and that count grows like d/edge, so a
  body-scale box cannot be filled pointwise at any useful rate; one global floor either forbids the
  only affordable route or blesses a field that is clamped. The earlier "3.8e5 points/s hard floor"
  and "2e6 target" are withdrawn as global requirements.
- **The band is what must be fast.** Exact within 2 mm of the surface - the region a blend of radius
  1.2 mm can reach, with margin - at **>= 5e4 points/s measured on one vCPU**, and the bulk filled by
  a banded grid march that propagates the sign from the band instead of evaluating distance pointwise.
  The floor is 5e4 and not 1e5 because two implementations of this spec measure differently: the
  first reads 2.2e5 points/s in the one-cell band and 1.1e5 at +-1.2 mm, the rebuild reads 8.4e4 and
  5.7e4 on the same box and the same mesh. The shape of the curve is what the spec fixes; the absolute
  number is implementation-dependent, so the floor is set at the slower measurement rather than at the
  faster one. A converter below 5e4 in the band is too slow for the gate and should say so itself.
- Memory: must not materialise the 23M grid internally. Evaluate on the caller's points, or expose
  `grid(bmin, bmax, h, slab)`, which fills slabs the caller controls.

## 6. Non-watertight input

Refuse. Raise a named error (e.g. `MeshNotClosed`) carrying the boundary-edge count and the first
offending edge. Do not guess an inside: a hole makes the sign undefined and the field leaks through
it, and the leak is invisible in every downstream count. A repair pass may exist, but only when the
caller asks for it by name, and it must report what it changed.

## 7. Inconsistent winding

Detect and refuse, or repair and say so - never silently return an inverted field.

- Detection: total signed volume of each connected component; a closed component with negative
  volume under the convention (outward normals, counter-clockwise from outside) is inverted. Also
  count edges traversed twice in the same direction, which is the local signature of mixed winding.
- Repair, if implemented: propagate orientation across the dual graph from the largest component,
  then re-check volume signs; report `info['flipped_faces']`.
- Multiple closed components are legal: the field is the minimum over components, and the count is
  reported. Overlapping components are the caller's problem, not the converter's, but a component
  entirely inside another must not flip the sign of the union.

## 8. The analytic case a test can measure against

**A sphere.** `V, F` a closed triangulated sphere of radius R at the origin, R = 10 mm, 5120 faces.
The exact signed distance is `|x| - R` everywhere, so the test needs no reference implementation:

- 1e5 random points in [-20,20]^3: max |f - (|x| - R)| <= 1e-3 mm **once the mesh can carry it**.
  That is a faceting requirement, not a converter requirement: it needs about 8e4 faces (measured
  7.1145e-04 mm at 81920 faces; 1.1367e-02 mm at 5120). At 5120 faces the pin asserts the polyhedron
  exactness (1e-9 mm) plus that the deviation sits under the mesh's own circumradius sagitta bound
  (measured 1.1367e-02 against a bound of 1.1948e-02), and the same on 1e4 points deliberately placed
  within 0.05 mm of the surface, which is where a vertex-based approximation fails and a correct one
  does not.
- Sign check: 1e4 points strictly inside (|x| < R - 0.1) all negative; 1e4 strictly outside all
  positive; no exceptions.
- Lipschitz check: 1e4 random pairs, |f(x)-f(y)| <= |x-y| + 1e-9.
- Inversion check: the same sphere with every face reversed must be refused (or repaired and
  reported), never returned as a valid field.
- A cube of side 20 mm is a cheap second case if the kernel lane wants one: the exact box SDF is
  known in closed form and it catches edge and corner sign errors that a sphere cannot.

## 9. Acceptance for G5

`blend1.blend(mesh_field(shade_V, shade_F, 0.34), collar_field, 1.2, 0.34)` must produce:
1 component, 0 boundary edges, 0 non-manifold edges, and added volume within 5% of
`blend1.pappus_arc_volume(r, R, theta)` for the measured junction radius and angle. The r = 3.0
refusal must still fire, and it must name the same feature size (3.0 mm) that the analytic patch run
measures today - if the converter changes the refusal, the converter is wrong, not the refusal.
