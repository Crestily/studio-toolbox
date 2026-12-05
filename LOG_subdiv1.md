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

## Links 3 and 4: the real subtraction, and the wall (same night, second commit)

Files: `core/thick1.py` (wall from a normal offset, refuses a fold), `core/contact1.py` (the contact set counted),
`scripts/subdiv1_bool_wall.py` (the instrument), `core/test_thick1.py` (pin, 9 checks, ALL PASS in 0.7 s).

### LINK 3 - a real subtraction at each density, one cutter, contact set counted

Cutter: one box, centre (0.55, 0.30, 0.0), size (0.9, 0.9, 1.6) - deliberately TRANSVERSE: offset 7.3 / 7.7 mm... no,
offset in x and y so no box face is coplanar with anything, and its z faces sit outside the body entirely. One cutter for all
three densities, nothing retuned between them.

    body    tris  coplanar same/opposite   near<=1e-3  near<=1e-2   result  tris   volume   balance rel (mc se)   lost  unrec   t s
    L2       432      0 / 0                    4         30   SOLID     476    1.5720   -1.731e-04 (1.1e-03)     0     0   0.10
    L3      1728      0 / 0                   14         74   SOLID    1560    1.5392   -2.029e-04 (1.1e-03)     0     0   0.30
    L4      6912      0 / 0                   34        226   SOLID    5610    1.5311   -2.278e-04 (1.1e-03)     2     1   8.91

- Every density returns a SOLID body: closed, manifold, 0 boundary, 0 non-manifold, 0 flipped.
- THE LOSS RECORD IS NOT CLEAN AT THE PRODUCTION DENSITY. At L4 the engine printed two `LOST A FACE AT PASS END` lines and
  one `UNRECORDED SURFACE CHANGE` (-3.051279e-05 of surface left the body without passing through the record), on a body
  that came back closed and manifold. L2 and L3 printed none. The result is still a solid and the volume balance is inside
  the Monte Carlo standard error, so this is not a broken body - it is the silence the research flagged, now on
  subdivision-limit input: the defect tracks the CONTACT SET and the density, not the volume.
- Balance is against a MONTE CARLO overlap (60 000 samples, se 1.1e-03 relative), not the engine's own intersect: intersect
  REFUSES this pair at L4 (`_auto_verify` raises `OutputError`), so a balance against it would have been a balance against a
  refusal.
- The contact set is counted, not characterised: 0 coplanar face pairs at every density, 4 / 14 / 34 faces of the body
  within 1e-3 of the cutter and 30 / 74 / 226 within 1e-2. That is the input shape the density probe said to watch, and it
  grows with density on this body.
- LINK 3b, a GRAZING cut (cutter bottom face 0.004 of the diagonal above the body's top, 34 faces inside 1e-3): result SOLID,
  volume 2.1173, balance -9.831e-06 against an se of 8.8e-06, 0 lost, 0 unrecorded. On this body the thin-band contact is
  cleaner than the transversal one at L4.

### LINK 4 - the wall

The smooth body has ZERO concave vertices (k2 min +0.171): its smallest concave radius is undefined and a wall has nothing
to fold against. So the wall is run on a DENTED cage (same authoring path, one Gaussian dent h = -0.42, sigma 0.22 of the
face), 6912 tris at the production density, chord 1.4252e-03, volume 1.9419, SOLID.

    curvature: k1 max 10.545, k2 min -0.775, 293 concave vertices. smallest CONVEX radius 0.0948,
               smallest CONCAVE radius 1.2904, safe distance 0.0948
    ratio  t         inverted  min_n_dot  offset solid  wall verdict  tris   volume   wall/solid   t/Rconc  t/Rconv
    0.25    -0.02371         0     1.0000  SOLID         SOLID         13824    0.1891       0.0974    0.018    0.250
    0.60    -0.05690         0     0.9999  SOLID         SOLID         13824    0.4346       0.2238    0.044    0.600
    0.95    -0.09009         0     0.9995  SOLID         SOLID         13824    0.6586       0.3392    0.070    0.950

BOTH SIGNS BIND, and on this body the convex side is the binding one: the safe distance is 0.0948 from the tight convex
ridge at the dent rim, while the concave radius is 1.2904. A wall named only against the concave radius would have been
13.6x too thick and would have folded. No fold appeared at 0.95 of the safe distance (min normal dot 0.9995), which is the
answer to expect and not a proof for a thicker one - nothing here claims 0.96 is safe.

### The instruments behind links 3 and 4

- The curvature estimator is CALIBRATED, because every wall number is a ratio to it: a sphere of radius 0.5 reads k1 2.0035
  / k2 1.9980 (expect 2.000), a torus (major 1.0, minor 0.35) reads concave radius 0.6520 against 0.6500 and convex 0.3492
  against 0.3500. The pin asserts both.
- A folded offset is REFUSED BEFORE the boolean, and the pin asserts that the folded offset still reads closed and manifold
  by bool1.check - so a wall built from it would have looked fine. bool1.check is shown not to be the detector.
- The contact counter has its negative control in the pin: two boxes sharing a face plane report 4 opposite coplanar pairs,
  the same two boxes pulled apart report none.

### NOT COVERED

- One cage, one cutter shape, one grazing offset. The loss at L4 is measured, not diagnosed: this commit does not say which
  contact-set feature causes it, only that the record is silent on it at that density and not at the lower two.
- A wall whose thickness varies over the body is not attempted; a wall on a body with a cavity is not attempted.
- The boolean ran with its own retry policy (4 nudges, re-weld x30 at L4), so its cost includes whatever retries it chose.
- No physical unit: every length is a model unit and every wall number is a ratio to a measured radius.

### End to end, per density

Every stage clocked separately, the cage built once and counted in each row, nothing counted twice:

    density  cage+search  build  check  subtract  TOTAL s
    L2             0.064  0.001  0.000     0.106    0.17
    L3             0.262  0.001  0.001     0.303    0.57
    L4             0.986  0.003  0.002     8.914    9.91

The chain is not the cost: at L4 the density search (0.98 s) plus build and validation (0.005 s) is a tenth of the run and
the boolean is 8.91 s of the 9.91. That is where the next hour of work belongs if the chain is going to be used at
production density - and 8.91 s includes the engine's own 4 nudges and re-weld x30, so it is the retry path's price, not the
clean pass's.
