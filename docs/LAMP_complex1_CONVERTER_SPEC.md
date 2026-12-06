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
- Far from the surface only the sign and the Lipschitz bound matter; distance accuracy may relax to
  1% of the distance, but never to a clamp.

## 5. Cost it may charge at the lamp's box

The shade's field box is about 112 x 112 x 72 mm. At h = 0.34 that is 23 million cells - the 23M that
G5 already reports as the reason body-level was never run.

- Pointwise evaluation: **>= 2e6 points/s single core target, 3.8e5 points/s hard floor** (23M points
  inside 60 s). Below the floor the body-level blend costs more than an hour of grid fill and the
  gate cannot afford it inside a pass.
- Memory: must not materialise the 23M grid internally. Evaluate on the caller's points, or expose an
  optional `grid(bmin, bmax, h)` that fills in slabs the caller controls.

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

- 1e5 random points in [-20,20]^3: max |f - (|x| - R)| <= 1e-3 mm, and the same on 1e4 points
  deliberately placed within 0.05 mm of the surface, which is where a vertex-based approximation
  fails and a correct one does not.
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
