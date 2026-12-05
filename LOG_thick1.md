# LOG_thick1 - the wall, and the correction to how a safe thickness is named

Owner: the subdivision interface build. Append only.

## THE CORRECTION: the safe distance is min(convex, concave), not the concave radius

The brief for the wall link said: report the ratio of wall thickness to the smallest CONCAVE radius. Measured on the first
body that had any concavity at all, that is the wrong denominator and it is wrong by a factor of 13.6 on that body.

An inward normal offset fails in two different ways, and both are the same equation seen from two sides: the offset surface's
principal curvatures are k_i / (1 - t k_i), so it is singular where t = 1/k_i, for EITHER SIGN of k_i. An inward offset
COLLAPSES a convex region of radius r at t = r and FOLDS a concave region of radius R at t = R. The safe distance is
therefore min(r, R) over the whole surface, and a wall named against the concave radius alone can be several times too thick
without anyone noticing which side did the damage.

The measurement, on the dented body at production density (6912 tris, chord 1.4252e-03):

    k1 max 10.545  ->  smallest CONVEX radius  0.0948   (the tight ridge at the dent rim)
    k2 min -0.775  ->  smallest CONCAVE radius 1.2904   (the dent floor)
    safe distance = min = 0.0948                          ratio 13.6x

The first run of the wall used the concave radius as its denominator, at 0.25 of it: t = -0.32259. That offset inverted 1768
faces. At 0.95 of the SAFE distance (t = -0.09009, which is only 0.070 of the concave radius) there is no fold at all:
0 inverted faces, worst normal dot 0.9995, wall SOLID. So the concave-radius framing would have produced a wall 13.6 times
too thick and it would have folded, and the fold would have been blamed on the boolean rather than on the thickness rule.

Both radii are now printed on every wall run, and the refusal message names the ratio that was asked for.

## The wall numbers (production density, dented cage)

    ratio  t         inverted  min_n_dot  offset solid  wall verdict  tris   volume   wall/solid   t/Rconc  t/Rconv
    0.25    -0.02371         0     1.0000  SOLID         SOLID         13824    0.1891       0.0974    0.018    0.250
    0.60    -0.05690         0     0.9999  SOLID         SOLID         13824    0.4346       0.2238    0.044    0.600
    0.95    -0.09009         0     0.9995  SOLID         SOLID         13824    0.6586       0.3392    0.070    0.950

Nothing here claims 0.96 is safe: 0.95 is measured, and the fold distance is a minimum over a sampled surface, so the true
safe distance can only be smaller.

## Why the numbers are believed

- The curvature estimator is calibrated against bodies with a known answer, and the pin asserts it: a sphere of radius 0.5
  reads k1 2.0035 / k2 1.9980 (expect 2.000, 0.2 per cent); a torus (major 1.0, minor 0.35) reads a concave radius of
  0.6520 against 0.6500 and a convex radius of 0.3492 against 0.3500 (0.3 per cent).
- A folded offset is refused BEFORE bool1 is called, and the pin asserts the folded offset still reads closed and manifold
  by bool1.check - so a wall built from a folded operand would have looked fine. bool1.check is shown not to be the detector.
- `core/test_thick1.py`, 9 checks, ALL PASS in 0.7 s, in `scripts/pins.txt`.

## NOT COVERED

- A wall whose thickness varies over the body, a wall on a body with a cavity, and a wall whose offset would need the
  boolean's own repair path are all untested.
- The curvature is a discrete estimate: on a 6912-triangle body the ridge radius 0.0948 is a sampled minimum, so it is an
  upper bound on the tightness and the safe distance is a correspondingly optimistic one.
- No physical unit: every length is a model unit and every wall number is a ratio to a measured radius.
