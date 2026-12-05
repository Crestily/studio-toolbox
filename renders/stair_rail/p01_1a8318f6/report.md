SUPERSEDED 2026-12-04 20:20 - this report describes hash 1a8318f6, 31910 tris: the PRE-REPAIR rail study of 15:33.
The build in this directory is now hash 2d995239, 25722 tris, and the repair line is in fourview/fourview.json. The live
verdict for the current build is fourview/fourview.json (and LOG_stair.md); the verdict line and the numbers below are
kept as the record of what the pre-repair study found and are NOT the current build's. Nothing below this line was edited.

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

## Plan section, redone as a diagnostic (same pass, same hash)

The first plan section was a filled top-down render of the mesh cut at z: it showed a silhouette and answered nothing.
`scripts/stair_section.py` replaces it with a true plane section at z = 1.880 m: outlines only, no fill, one colour per
component, the plane height and the scale printed on the sheet, and each solid's section area beside it.

    solid    loops   area m2
    newel        1   0.03790      pi*0.11^2 = 0.03801, 48-gon = 0.03790  (agrees)
    treads       1   0.67097      annular sector r 0.05..1.20 over one pitch = 0.67082 (agrees)
    rail         1   0.01143      a near-horizontal tube cut at 9.6 deg: ellipse 0.30 x 0.05 m = 0.0118 (agrees)
    post5..9     1   0.00045 ea   24-gon at r 0.012 = 0.000447 (agrees)
    total            0.72254

The plane crosses 8 solids: the newel once, one tread, the rail once (the helix is monotone in z, so each height is
crossed once), and five posts. post9's loop closes but 22 segments do not stitch, so its area is quoted from the
Green's-theorem sum over oriented cut segments, which needs no stitching and agrees with the shoelace sum to 1e-6 on
every other solid. Areas are exact; the stitching is only what draws the outlines.

Scale 362 px/m, 0.20 m scale bar on the sheet. The plane is horizontal: it cuts each solid once per turn where the
solid is helical, which is why the rail appears once and not two or three times.

## Junction zoom, replacing the front elevation

`junction_zoom.png`: two posts and the junction each makes with the rail, orthographic three-quarter from below,
clay, 1217 px/m. Post 24 mm across = 29 px; rail 50 mm = 61 px; the two posts are 1.09 m apart, which is why the frame
is wide and short (adjacent posts are 2*r*sin(dtheta/2) = 1.06 m apart, not a hand's width). The view is from below
because from above the rail hides the posts almost completely; in this view each post runs from its tread up into the
rail and stops inside it, which is the 10 mm penetration the pass-01 gap check reported (0.23 cells).

## Still open: the 0.900 m height is not quotable yet

Two attempts, and they disagree, so no height goes on a sheet this pass:

- azimuth window +-0.004 rad around each post, max z in the window: 0.8997 to 0.9011 m above the nosing line at most
  post stations, but 0.85 at four of them. The low ones are window aliasing, not geometry.
- station list +-0.001 rad: 0.8810 m mean over 180 and 300 stations, spread 7.4 mm and 4.6 mm. Uniform, and 19 mm
  under the datum.
- ring-block grouping by vertex index: meaningless (half-height 0.70 m), so the sweep's vertex order is not a
  contiguous ring block and that route needs the sweep's own index map, not a guess.

The instrument is the problem, not the rail: the designed crown is centre + R*sqrt(1-tz^2) = 0.875 + 0.02465 = 0.8997,
which the first method finds and the second does not. Next pass measures the crown through `surf1.sweep`'s section
index rather than by azimuth windows, then quotes it.

## Scale bar: fixed, and checked back out of the file

The first section sheet printed 362 px/m and was delivered at a different size, so a reader measuring it got 273 px/m:
32 per cent out. Two changes, both in `scripts/stair_section.py`:

- the sheet is now drawn at 1200x840 (about 1 MP), so it is delivered 1:1 instead of being resampled on the way;
- `check_bar()` reopens the PNG that was just written, measures the drawn bar in its pixels, and raises if it disagrees
  with the printed scale. Current line: "scale bar measured back: 47 px drawn, 47 px expected in a 1200x840 file".
  The write fails if that check fails, so a scale bar nobody verified cannot leave the script again.

## Post tops: are posts 8 and 9 inside the rail?

`bool1.inside` against the rail solid, top ring of each post (33 vertices, fine mesh):

    post   top ring inside the rail   z_top     rail centre z   along the post axis, rail spans
     7     26/33  (79%)               2.3865    2.3984          2.3765 .. 2.4065
     8     27/33  (82%)               2.5765    2.5884          2.5665 .. 2.5965
     9     27/33  (82%)               2.7665    2.7784          2.7565 .. 2.7865

So each post top is 10 mm above the rail's underside and 20 mm below its top: the post ends INSIDE the rail, but not
all of it - 82 per cent of the top ring is inside and 18 per cent is outside, the crescent on the inner side, because
the post is centred at r = 1.175 which is the rail's inner generator. That is the honest reading: the posts meet the
rail, they do not disappear into it, and no union is claimed, so the visible sliver stays visible.

The first junction sheet was misleading for a different reason: with bare posts and no treads, the free end you see is
each post's BOTTOM cap, so a post reads as ending in mid-air. The sheet now includes the two treads and colours the
components, and the camera looks slightly up with world +z still up in the picture (`camera_below`), so the treads sit
under the rail instead of over it.

Frame limit on this box: two posts are 1.09 m apart and 0.89 m tall, so at 1 MP the post is 22 px across. A tighter
junction frame at higher pixel density was attempted and the rasteriser was killed at cell 900, 1100, 1200 and 1400
with the rail cropped to the junction, so 22 px is what this box gives at a delivered 1:1 size.

## post9's "(+22 open)" explained: the extraction, not the solid

post 9's base sits at z0 = 1.8800 m exactly, and the sheet was cut at z = 1.880. The plane therefore coincides with
that post's bottom cap, and every triangle of the cap lies in the plane: the extraction gets no clean crossing there and
22 segments do not stitch. It is a plane-on-a-face degeneracy in the extraction, not a hole in the post.

Evidence that the solid is fine: the section area at z = 1.880 still came out 0.000447 m2 by the Green sum over
oriented cut segments, which is exactly the 24-gon area at r = 0.012, and the post's own check is closed, manifold,
0 boundary edges, 0 non-manifold edges, 0 flipped edges.

The sheet is now cut at z = 1.885 m, five millimetres above that cap and still inside tread 9's plate (1.86 .. 1.90).
All six posts the plane crosses read one loop, 0 open segments, 0.000447 m2 each. Nothing else on the sheet changed.

## Four orthographic views (front / right / back / left), hash 5a4a6a25

`fourview/four_view.png` is the set on one sheet; `fourview/front.png`, `right.png`, `back.png`, `left.png` are the
panels at 1000 x 1000. Every panel is framed to the subject with a 6 per cent margin on each side, carries its own
scale bar, and the bar is measured back out of the saved file before the script will finish:
"bar front measured back: 111 px drawn, 111 px expected in a 1000x1000 file", and the same on all four.

    subject bbox      2.45 x 2.45 x 3.97 m      (the rail's outer surface reaches r 1.225, 25 mm past the tread tips)
    assembly          25 736 triangles          stair 6 920 + rail 17 280 + 16 posts x 128
    panel scale       221.7 px/m  (0.50 m = 111 px)  at 6% margin, identical in all four views
    solids            stair, rail and posts are separate closed bodies, not unioned

What the four views show, and what they cannot:

- The rail runs 2.23 turns and its silhouette is continuous in all four views, with the lead-in past the top tread and
  the lead-out below the bottom one. The helix advances 0.19 m per tread, so the projection repeats every 4.3 treads,
  which is what the four panels show.
- The rail's outer surface is 25 mm outside the tread tips (r 1.225 against 1.200). That is a handrail sitting outside
  the nosing line, and it is visible in every view as the helix standing slightly proud of the tread ends.
- The sixteen posts project to different distances from the newel (r cos theta), which is correct for a spiral, and
  their tops disappear into the rail's band wherever the rail is at their azimuth.

What they cannot show, and the junction sheet therefore still owns: in an orthographic side view a vertical post at
radius 1.175 projects to a column where the rail's *silhouette* belongs to a different azimuth entirely, so a post can
appear to stop short of the rail while being 10 mm inside it. Contact between post and rail is not decidable from these
four views - only the bool1.inside count and the junction panel answer it. Stated so no one reads the four views as
confirming the junction.

## Junction panels: what an opaque solid can and cannot show

Two panels were attempted at 3115 px/m (post 24 mm = 75 px, 0.26 m frame, both scale bars measured back out of the
saved file at 156 px drawn / 156 px expected).

`junction/panel_top.png` works: the rail is cut away on the viewer's side through the post axis, and the post's top is
visible inside the tube with the rail's far wall behind it. The cut faces are open and the caption says so.

`junction/panel_foot.png` does not work yet: the tread is a plate whose cap fan and side faces are up to 1.17 m long, and
a cutaway test applied per triangle (centroid side of the plane) chops those triangles all-or-nothing, so the tread
around the post disappears and the post's foot is left against background - the same misleading picture in a new place.
The fix is a triangle clipper that cuts triangles at the plane and makes new vertices, not a per-triangle keep/drop.

The general finding, and the reason this took three attempts: **an opaque rail cannot show a post that ends inside it.**
From every outside view the rail's own wall is what you see, and the post's top is inside that wall. So contact has to
be shown either by a cutaway (which needs the clipper above) or by the number (`bool1.inside`: 27 of 33 top-ring
vertices, 10 mm above the rail underside, 20 mm below its top). The number is already in this report and is the part
that should be relied on.

Also recorded: `bool1.cylinder` emits one quad strip per side face, so a post is a single 0.024 x 0.886 m triangle pair
at 3115 px/m - 75 x 2760 px - and `formcheck1.rasterise` allocates by triangle bounding box and is killed by it. The
panels use a post split into 24 rings for that reason. Any close-up render of a long thin member will hit this.

## Why thin members read as lines in the four-view

The four-view is a proportion sheet, not a member-detail sheet. At 222 px/m a 24 mm post is 6 px and a 40 mm tread is
9 px, so a member's dark side facet is a third of its width and reads as an edge. Every member is shaded - sampled
across post 8 at mid height the greys run 163, 176, 172, 160, 116, 165, six pixels with four tones - so this is not a
flat fill with a drawn outline, and there is no second shading path: `formcheck1.rasterise` is called once on the
concatenated assembly and `formcheck1.shade` once on the result, and `shade` has no edge term. The lever is pixels per
metre: a bigger delivered image or a tighter frame, not a change of state. Contact and member detail belong to the
junction section, not to this sheet.
