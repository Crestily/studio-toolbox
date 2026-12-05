# LOG_multires1 - Phase 3, first slice: Level 0 + Level 1 + Level 2 and a detail-restoration path, measured

Owner: the subdivision interface build. Append only.

## What this is, and what it is not

The document's Phase 3 asks for a hierarchy that separates primary form, secondary form and fine detail so that a primary-form
edit does not destroy the detail, and Test 3 is the measurement: modify the primary form, then measure how much of the detail
survived. This commit builds Levels 0, 1 and 2 and the restoration path, and runs Test 3. LEVEL 3 IS NOT BUILT.

Files: `core/multires1.py`, `scripts/multires1_chain.py`. No pin yet - see NOT COVERED.

## Why it is a hierarchy and not four resolutions of one mesh

A primary-form edit moves the CAGE vertices only. Catmull-Clark subdivision has fixed combinatorics, so the level-L mesh of
the edited cage has the same vertices in the same order as the level-L mesh of the original. A detail field stored as a
per-vertex normal displacement on that mesh therefore has a well-defined home after the edit: nothing is re-fitted,
resampled, or baked into a texture. That correspondence is the whole mechanism, and it is why the restoration is exact
rather than approximate.

## DETAIL, DEFINED AS A NUMBER BEFORE IT WAS MEASURED

- detail = the signed normal displacement between the Level 0 form and the detailed surface, per vertex.
- survived = the field RECOVERED from the final geometry (not the field that was stored) against the authored field:
  amplitude = rms(recovered)/rms(authored), rel = ||recovered - authored||/||authored||, corr = cosine.
- Two bands, authored separately so each is measured on its own: Level 1 secondary (one broad bump, amplitude 0.030, rms
  0.01095) and Level 2 fine (a standing wave of wavelength about 0.25, amplitude 0.006, rms 0.00318).

The edit: a taper (x,y scaled by 1 + 0.25 t in height) and a stretch (z x 1.20), applied to the cage only.

## TEST 3, MEASURED

    PATH                          band    topology     amplitude      rel        corr
    A no hierarchy (vertices)     band1   SOLID             1.180  +1.918e-01     0.998
    B hierarchy (field on base)   band1   SOLID             1.000  +3.386e-15     1.000
    A no hierarchy (vertices)     band2   SOLID             1.149  +1.680e-01     0.997
    B hierarchy (field on base)   band2   SOLID             1.000  +1.086e-14     1.000

- THE HIERARCHY KEEPS THE DETAIL: the field recovered from the final geometry matches the authored field to 3.4e-15
  (band 1) and 1.1e-14 (band 2) relative, amplitude 1.000, correlation 1.000.
- WITHOUT IT THE DETAIL IS DISTORTED, NOT LOST: the vertex-baked path inflates band 1 by 18.0 per cent and band 2 by 14.9
  per cent, because the deformation moves the detail with the geometry and the taper stretches it where the body stretches.
  Correlation stays at 0.997-0.998, so the shape of the detail is intact and only its amplitude is wrong - which is exactly
  the kind of error a picture would not show and a closure check cannot see.
- BOTH PATHS ARE SOLID: every body in the table is closed, manifold, 0 boundary, 0 non-manifold, 0 flipped. Topology cannot
  tell the two paths apart. Only the recovered field can, and that is the measurement the document asked for.

## NOT COVERED

- Level 3 (very fine) is not built. Level 2 is the finest band measured.
- The detail is sampled at the level-2 vertices only (1728 tris): detail finer than that level is not represented at all, so
  this is a hierarchy of three levels over a fixed base resolution, not an adaptive one.
- One edit (taper + stretch), not a sculpt; the edit is applied to the cage, which is the assumption the whole mechanism
  rests on. An edit that changes the cage's TOPOLOGY would break the correspondence and is not attempted.
- No pin yet. The four claims above (amplitude 1.000 / rel 1e-14 for B, 1.18 / 1.9e-1 for A, both SOLID) are the pin's
  contents and it is the next thing to write.
- No physical unit: every length is a model unit, and every number in the table is a ratio.
