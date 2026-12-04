# Toolbox request: resolve a mesh station by distance, not by parameter window

## The class

Three faults in one build, one class, all silent - each returned a plausible number:

1. **theta unwrap** - the going read 0.0751 m instead of 0.28 m, because the mesh's azimuths do not advance by the
   parameter step once the path is resampled by arc length.
2. **z-binned pitch check** - binning triangles by z cut the tube by 3 mm and reported a gap that was not there.
3. **handrail height** - a +-0.004 rad window around each post gave 0.8997 to 0.9011 at most stations and 0.85 at
   four; a +-0.001 rad window around the parameter stations gave 0.8810 m uniformly, 19 mm low and wrong. The correct
   reading, 0.8996 m, came from selecting each ring by distance to its centreline point.

## The helper

    surf1.ring_at(M, centre, tol) -> (indices, exact, info)

- `indices`: vertices within `tol` of `centre` in 3D.
- `exact`: False when the ball holds vertices from two stations, or none.
- `info`: on refusal, the two distances it could not separate, printed, and an EMPTY index set returned. A helper that
  returns a nearest guess on refusal is worse than one that returns nothing.

A distance query is the only selection that survives resampling; the equidistance refusal is what stops it failing
quietly at a station boundary.

## Second degeneracy, same shape: a declared number that lands exactly on the sampling

Two instances tonight, both from a round number landing on a face:

- the chair agent's 12 mm wall at exactly 8.000 cells produced 2712 degenerate faces and 180-degree edges; at
  8.571 cells it was clean.
- this build's plan section at z = 1.880 against post 9's base cap at exactly z = 1.8800 produced 22 unstitchable
  segments; at z = 1.885 (5 mm off, still inside tread 9's plate) six posts came back as one loop each, zero open.

So a section helper should nudge off an exact face coincidence by a fraction of a cell, say so on the output, and the
rule belongs in the toolbox notes: **exact coincidence between a declared number and the sampling is a degenerate
configuration, not a special case.**
