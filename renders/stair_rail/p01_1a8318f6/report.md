VERDICT   fold-backs: REFUSED (not a closed manifold)   |   resolution floor: FAIL   |   self-intersection: FAIL   |   creases: scored
          pitch check (rail section against its own neighbour one turn away): PASS - section 0.050 m against a 1.279 m pitch
          closest approach: rail to tread 0.1468 m = 3.4 cells; post into rail 0.0100 m = 0.23 cells.
          the rail is comfortably resolved (3.4 cells). The post junctions are NOT: 0.23 cells is under 1.5, so their fold-back count does not survive a cell change and is reported as cell-dependent.

stair_rail  pass 01   hash 1a8318f6   2026-12-04 15:33
subject: spiral staircase handrail: helical rail 0.90 m above the nosing on 16 vertical posts

1  THE NUMBERS AT TWO CELL SIZES
   verts / tris               15926 / 31910 25903 / 51868
   closed                           True       True
   boundary / non-manifold         0 / 0      0 / 0
   components                          1          1
   volume (m3)                   0.58109    0.58188
   surface area (m2)             29.2814    29.2939
   median edge (m)                0.0437     0.0409
   exact self-intersections            3          0
   non-manifold edges                  9          3
   zero-area faces                    56         92

2  WHERE THE DEFECTS ARE (per junction, not as a total)
   THE MESH IS NOT A CLOSED MANIFOLD, so the house crease check REFUSES to score creases, fold-backs or pinches on it. Reason, verbatim from formcheck1.creases:
     "mesh is not a closed manifold: 0 boundary edges, 9 non-manifold edges, 1 of 1 components not closed. Signed dihedral has no outward side on such faces, so crease, fold-back and pinch/bulge numbers are"
   non-manifold edges: 9 coarse / 3 fine, each shared by [4] faces; all at the rail-post junctions (r = 1.06 to 1.22 m against the rail at 1.20 and the posts at 1.188).
   per junction, coarse: 0 0 0 0 0 0 0 0 0 0 0 0 0 1 0 0
   per junction, fine:   0 0 0 0 0 0 0 0 0 0 0 1 0 0 0 0
   closest non-manifold edge to a junction centre, coarse: 0.01038604792643626 m
   rail alone (no posts, no stair): 17280 tris, closed True, non-manifold 0, fold-backs 0
   rail + 16 posts: non-manifold 0; the posts introduce them, because the rail on its own is clean.
   so the defect arrives at the post/rail junction, the thin-child-on-thick-parent class: a vertical cylinder meeting a helical tube. It shows up EARLIER than a fold-back here, as a 4-face edge.

3  THE PITCH CHECK (the constraint a curvature test cannot see)
   consecutive turns of the rail are one pitch apart. Rise per turn 1.2791 m; the rail section is 0.050 m tall, so the analytic margin is 1.2291 m.
   measured on the mesh, phase by phase: smallest vertical gap between consecutive turns 1.2614 m (median 1.2619 over 96 phase/turn pairs); verdict PASS.
   this is a case where the check should pass and it does; the check is run so it is not only ever seen failing.

4  HEIGHT AND GEOMETRY, AS BUILT
   rail: one helix at constant radius 1.200 m from the axis, 2.2282 turns, 17.4007 m long, section dia 0.050 m.
   pitch 1.2791 m per turn, same pitch and same turn as the nosing line, offset vertically: centreline z 1.0650 at the first nosing to 3.9150 at the last.
   posts: 16, VERTICAL, not normal to the helix, dia 0.024 m, set back 0.020 m from each nosing, base 20 mm inside the tread, top 10 mm inside the rail.
   height measured at each post, rail top above the nosing line: min 0.8631, median 0.8644000000000001, max 0.901 against 0.900 asked (16 posts measured).

4b CLOSEST APPROACH, IN METRES AND IN CELLS
   rail to tread            0.1468 m =   3.4 cells coarse,   3.6 cells fine
   open riser (rise - plate) 0.1500 m =   3.4 cells coarse,   3.7 cells fine
   post into rail           0.0100 m =  0.23 cells coarse,  0.24 cells fine
   post to post along the run 1.1200 m; 16 of 16 post tops confirmed inside the rail solid by bool1.inside.
   READ THIS WITH THE COUNTS: the rail has a 3.4 cell margin, so its zero fold-back count means something. The post junctions have 0.23 cells, so their count is cell-dependent: a zero there would not have been a pass.

5  VALIDITY, MEASURED TWICE
   exact self-intersection (AABB broad phase, segment-triangle narrow phase): 3 / 0 pairs, 0.9 s / 1.4 s.
   house straddle test: NOT RUN. It exhausts memory at 31910 / 51868 triangles on this 1 GB box (killed at 32k). The exact test above is the one that decides, and the resolution floor is measured directly in 4b.
   volume: stair alone 0.54169, stair + rail + posts 0.58109 / 0.58188.

6  CREASE POPULATION
   REFUSED at both cells, for the reason quoted in section 2. There is no crease fraction to report and none is invented: a crease count on a non-manifold mesh has no outward side to measure.

7  PICTURES
   front                  not rendered in this pass
   right                  not rendered in this pass
   back                   not rendered in this pass
   left                   not rendered in this pass
   three_quarter          not rendered in this pass
   colour                 not rendered in this pass
   section_rail           not rendered in this pass
