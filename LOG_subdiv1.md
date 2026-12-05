# LOG_subdiv1 - the surface kernel's first link: freeform cage -> subdivision limit mesh -> proved body

Owner: the subdivision interface build. Append only. Shared docs/LOG.md is not edited.

## What this covers, and what it does not

The surface-kernel research closed the interface question on Dec 5: the engine's solid is a closed manifold TRIANGLE mesh,
so a subdivision limit surface does not need a NURBS conversion to become a body - it needs to be evaluated to a mesh and
handed to `bool1`. This commit builds the first two links of that chain and proves them. **The boolean and the wall are NOT
in this commit**; they are the next links and are named as unrun rather than implied by the chain working.

Files: `core/subdiv1.py` (the producer, general - no object, no scene numbers), `scripts/subdiv1_chain.py` (the instrument
that builds the cage and measures the chain), `core/test_subdiv1.py` (the pin), one line in `scripts/pins.txt`.

## THE CHAIN, MEASURED

Cage: six `freeform1` patches (a rounded box, exponent 4, half extents 1.00 / 0.72 / 0.55, one freeform bump on +z that
vanishes on the patch boundary), each interpolated from a 5 x 5 designed grid on uniform parameters, each SAMPLED at
4 x 4 over its own domain and stitched into one closed quad cage.

    CAGE  54 quads, 56 verts, euler 2, extraordinary 8 (all valence 3), closed True, manifold True, flipped 0, boundary 0
    CAGE  40 vertices merged across patch boundaries, MAX MERGED GAP 0.000e+00, bbox diag 2.7144

The stitch is exact, and that is a property of the authoring step rather than luck: patches that share a boundary row share
the same boundary data points, and interpolated on UNIFORM parameters they share the knot vector too, so both evaluate that
boundary at the same parameter to the same point. The report measures the residual (0.0) instead of asserting it.

Densities are CHOSEN BY A CHORD-ERROR TARGET, not by "as high as possible". The target is a fraction of the cage's own bbox
diagonal, so it carries no unit. The error at level L is measured between level L and level L+1: the exact Catmull-Clark
limit point of every refined vertex against the coarse triangle mesh.

    LEVEL  tgt_rel    tgt_units   quads    tris    chord_max  err/diag   search s  build s  check s  verdict  volume
        2  2.000e-02     0.0543      216      432  2.0068e-02   7.39e-03     0.057    0.001    0.000  SOLID      2.1738
        3  5.000e-03     0.0136      864     1728  5.3935e-03   1.99e-03     0.243    0.001    0.001  SOLID      2.1292
        4  1.250e-03     0.0034     3456     6912  1.3967e-03   5.15e-04     0.905    0.003    0.003  SOLID      2.1180

Every density is a solid by `bool1.check` ALONE before anything is allowed to touch it: closed, manifold, 0 boundary edges,
0 non-manifold edges, 0 flipped edges, positive volume (outward). Build and validation are clocked apart, the way the
capability lane reports. Volume falls with density (2.1738 -> 2.1292 -> 2.1180) and converges, which is the limit surface
being smoother than the polyhedron it is sampled from, not a defect.

## THE INSTRUMENTS, AND WHY EACH ONE IS BELIEVED

- **The limit stencil is verified against subdivision, not against the formula it was written from.** `limit_positions`
  gives the Catmull-Clark limit point of a vertex in one pass. Two checks: (a) the limit point is INVARIANT under
  subdivision - `limit(subdivide(cage))[v]` equals `limit(cage)[v]` to 0.0e+00, an exact algebraic identity that a wrong
  stencil does not satisfy; (b) actual subdivision converges to it - 7.716e-04 after 3 levels, 3.572e-06 after 6.
- **The chord error is SAMPLED, and says so.** It is the limit point of every refined vertex against the coarse mesh, not a
  proven maximum over the surface. The candidate triangles are those incident to the k=8 nearest coarse vertices, a set that
  always contains a point at the distance to the nearest vertex, so it never overestimates. Measured convergence of the
  error itself: 6.868e-02 -> 2.007e-02 -> 5.393e-03 -> 1.397e-03, ratios 3.08 / 3.57 / 3.91. Quadratic is 4.0; the ratio
  approaches it, which is the shape a correct Catmull-Clark error should have.
- **A cage that is not closed is refused by name, never subdivided into something that looks like a body.** An open cage
  reports its boundary edges, `limit_positions` raises (the smooth limit stencil is undefined on a border), and `mesh_at`
  raises `NotASolid` naming the check fields. A partial body does not come back as a body.
- **A turned-over quad is found and repaired**, and the repair is asserted to be the only change: one reversed quad reads
  as 4 flipped edges, `orient_quads` flips exactly 1 face and leaves vertex and face counts untouched.

Pin: `core/test_subdiv1.py`, 12 checks, ALL PASS in 0.87 s, added to `scripts/pins.txt`.

## NOT COVERED

- The chord error is sampled at the refined vertices, not a proven maximum over the surface.
- The cage is ALL-QUAD. A quad-dominant cage with triangle fans at poles is not exercised, so the pole case is untested.
- No creases and no corners: `subdiv1` refuses to invent an authoring decision, and a creased cage is untested here.
- The boolean and the wall/thickness operation are NOT run in this commit.
- No physical unit is declared anywhere in the repo. Every length here is a model unit and the density targets are fractions
  of the cage's own diagonal, so nothing here needed one and nothing here invents one.
- `bool1.orient` decides the outward sign by nesting parity; on a single closed shell that is the same answer as a signed
  volume, so a body with an internal cavity entering this path is untested.
