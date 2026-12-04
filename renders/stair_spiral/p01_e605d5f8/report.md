VERDICT   fold-backs: FAIL   |   resolution floor: PASS   |   self-intersection: PASS   |   creases: scored
          fold-backs: 2 edges / 5 at the fine cell, 1 chain at [0.09, 0.064, 0.15], all at 180.0 deg, on a SLIVER PAIR (face areas 1.1e-7 and 6.9e-6 m2) left where the union splits tread 0 underside against the newel wall.
          a zero-thickness sliver, not a folded surface: volume matches the analytic 0.5417 m3 and the exact self-intersection test is 0. No toolbox repair removes it (simplify: 6920 -> 5032 tris, folds 2 -> 3).
          (the house straddle test reports 24339 / 51456 pairs; the exact segment-triangle test reports 0 / 0 - see 5)

stair_spiral  pass 01   hash e605d5f8   2026-12-04 15:15
subject: spiral staircase: newel and sixteen cantilevered treads

1  THE NUMBERS AT TWO CELL SIZES (one build, tessellation coarse / fine)
   cell, median edge (m)          0.0400     0.0400
   verts / tris               3462 / 6920 6764 / 13524
   closed                           True       True
   boundary edges                      0          0
   non-manifold edges                  0          0
   components                          1          1
   volume (m3)                   0.54169    0.54194
   exact self-intersections            0          0
   edges over 25 deg                 614       1062
   of all edges                    10374      20259
   fraction                       0.0592     0.0524
   crease chains                      16         16
   peak in a chain (deg)            93.4       91.7
   fold-back edges                     2          5
   triangles over aspect 10         3467       7665

2  CREASES (the population, not a peak)
   tessellation: outer arc 64 / 128 segments, newel 48 / 96; median edge 0.0400 / 0.0400 m
   614 of 10374 edges (5.92%) are concave over 25 deg at h = 0.0400 m; 1062 of 20259 (5.24%) at h = 0.0400 m.
   16 chains at the coarse cell, 16 at the fine cell.
   Peak 93.4 deg coarse against 91.7 deg fine: it does not survive the second cell, so it is a faceting number and is not quoted as a shape number.
   THE TREAD/NEWEL JUNCTION (edges within r = 0.14 m, where every tread meets the newel):
     all 614 coarse / 1062 fine over-threshold edges lie inside it: masking the crease check to this region returns the same count as the whole model.
     16 / 16 chains, worst 93.4 / 91.7 deg (does not survive the second cell).
     that is the boolean union with no fillet: a 90 deg concave corner round every tread root. It is a real shape junction, not a mesh artefact, and the toolbox has no mesh-level fillet to remove it.
   THE REPAIR, MEASURED: bool1.simplify takes the coarse mesh from 6920 to 5032 triangles and the crease population from 614 to 312, and moves fold-backs from 2 to 3. A repair that makes the defect worse is not a repair.
   COINCIDENT FACES: the newel runs to z = 3.040 and the top tread top face sits at the same z, so the union leaves duplicate coplanar faces there (6 / 51 duplicate faces from the house check). They z-fight in the renders and they are the same class of defect as the sliver pair.

3  WHAT THE BUILD IS
   newel: bool1.cylinder, r 0.110 m, z 0 to 3.040 m.
   treads: one bool1.prism (plan polygon, 40 mm thick) placed 16 times by layout1.along_curve with spacing = the going, so the pitch is a length, not 360/16.
   measured pitch 53.476 deg, total turn 855.62 deg (2.377 turns), walk-line arc 4.48 m.
   boolean: bool1.union(newel, the 16 tread shells) - one operation; treads rooted at r 0.050, inside the newel.

4  THE WALK LINE, READ PER TREAD (r = 0.30 m)
   16 treads measured at both cells (16 / 16); the cylinder cut r = 0.30 gives 462 segments.
   going measured 0.2800 m (min 0.2800, max 0.2801) against 0.2800 asked; fine cell 0.2800 m
   rise measured  0.1900 m (min 0.1900, max 0.1900) against 0.1900 asked; fine cell 0.1900 m
   nosings z 0.1900 to 3.0400 m: 2.8500 m of climb over 16 treads, plus the first 0.1900 riser = 3.0400 m total.
   NOTE a first version read these off one unwrapped turn of the cylinder cut and reported going 0.0751 m. That was the unwrap aliasing 2.38 turns, not the stair; the per-tread read above is clean.

5  VALIDITY, MEASURED TWICE
   exact self-intersection (AABB broad phase, segment-triangle narrow phase): 0 / 0 pairs.
   house straddle test (formcheck1.self_intersections): 24339 / 51456 pairs, 6 / 51 duplicate faces.
   resolution floor: PASS / PASS (closest opposite-facing pair - mm against a 40.000 mm median edge).
   the boolean cut the intended solid: 0 of 40000 uniform points disagree (0.000%) between the mesh and the analytic definition of newel + 16 wedges.

6  SILHOUETTE, front against side (orthographic, same scale)
   height 3.0400 m; front width 2.4000 m, side width 2.4000 m, ratio 1.000000.
   silhouette area front 1.2954 m2, side 1.3067 m2, ratio 0.9913; 20 horizontal bands.
   band by band the two differ (ratio 0.78 to 1.30): the helix is not symmetric view to view, which is the subject. What is equal is the bounding width, because 2.38 turns fill the circle in every direction.
7  NOSING LINE AND THE HANDRAIL DATUM IT SETS
   16 nosings on a helix at r = 1.200 m, pitch 53.476 deg, rise 0.190 m: helix angle 9.63 deg, 1.279 m of rise per turn.
   handrail datum (not built in this pass): r = 1.200 m, 0.90 m above the nosing, so z 1.09 m at the first nosing to 3.94 m at the last, same pitch and same turn as the nosing line.

8  CROSS SECTIONS along the up axis, 24 planes (area m2)
   0.038 0.038 0.038 0.038 0.038 0.038 0.038 0.038 0.038 0.038 0.038 0.038 0.038 0.704 0.038 0.038 0.704 0.038 0.038 0.704 0.038 0.038 0.704 0.038
   pinches 3, bulges 4 - NOT a fault here: 24 level slices against a 16-step stair alias, so a slice catches a tread or misses it. The progression is stepped by construction.

9  PICTURES (all from this build, hash e605d5f8)
   front_clay.png               present
   right_clay.png               present
   back_clay.png                present
   left_clay.png                present
   plan_clay.png                present
   plan_section_clay.png        present
   three_quarter_clay.png       present
   three_quarter_colour.png     present
   section_walkline.png         present
   one scale across every view (0.90 of the frame against the widest projection); the top view is a solid disc because 2.377 turns of 53.5 deg treads cover the annulus, so the plan that carries the shape is the section at z = 1.14 m (bottom six treads, 321 deg fan, 39 deg notch).
   the section_walkline.png is drawn from the same mesh and is written by this stage when the render stage runs; the numbers above do not depend on any picture.