# LOG_face: the face and head (owner: the face agent). Append only. Nothing else writes here.

Earlier face history (passes 1 to 14, the mass system, rims, cheek, eyes, lids) is in docs/LOG_msc1.md.

## SWEEP PATH: not used by this subject
The head does not go through core41.sweep_field, so the fast-path section-distance error (2.3 mm median, 17 mm max at w/h 5) does not touch any head number. Every mass is an analytic superellipsoid (E), a capsule tube, or mass1.column, which evaluates its normalised elliptical section directly rather than through a sweep. No build header appears, which is the check. The lip profile numbers below therefore carry no sweep error. The neck-to-shoulder column IS a wide, flat section (half-width 165 mm, half-depth 74 mm, w/h 2.2) and that is the shape of the flat-slab fault, but its distance is analytic.

## the eye read as a hole: the aperture was a tunnel, not margins behind the ball
- Measured before changing anything, with scripts/eye_cover.py (visible eyeball aperture: frontmost skin per 0.25 mm cell against the ball surface at the same x, z; the ball is visible where it stands in front). Before: 14.8 x 6.8 mm right, 14.2 x 6.2 mm left, 71 and 68 mm2, iris 12.2 mm filling 83 and 86 percent of the width. Adult male palpebral fissure 27.0 x 8.0 mm (Messner et al., PMID 18349663).
- The stated cause (lid margins sitting beside the ball, ball uncovered) does not survive the measurement: every aperture-rim vertex sat 2.1 to 5.1 mm outside the ball surface, in front of it, none behind its equator. The fault was the other way round. The slot carve was an ellipsoid whose back face stopped at y=-82.0 mm, 2.0 mm in front of the cornea apex at -84.0 and up to 5 mm at the corners, so the aperture was a 2 to 5 mm deep tunnel of skin with the ball at the bottom of it.
- Fix in two parts. (1) The slot is a tube through the lid along y, 25.6 x 7.2 mm, rim 4.5 mm, opening past the cornea apex so the ball itself caps the opening. (2) The eyeball moved 1.5 mm forward (centre y -71.5 to -73.0) so the cornea sits 1.5 mm under the lid surface instead of 3.0 mm.
- After: 22.8 x 8.3 mm on both sides (84 percent of the fissure width, 104 percent of its height), 154 and 153 mm2, iris 54 percent of the width.

## mouth and lower lid: both fold-back sites were rims thinner than two cells
- 6 fold-backs at (-16.1 to -16.5, -87.8 to -88.0, -56.6 to -59.2) mm. Owner found by switching parts off one at a time: the lip tubes are innocent (6 remain with the lower tube removed). The owner is the mouth slit carve, 4.8 mm tall with a 3.5 mm rim, so its two rims nearly met. Slit raised to 6.8 mm tall with a 3.2 mm rim: 6 to 0.
- Vermilion border tubes tried at 2.5 mm and at 3.3 mm radius, both removed: at 1.6 mm cells a tube laid on the lip surface reads as a torn crust in the preview, frilly with a knife-edge junction.
- Lower lid was 15.0 x 3.2 mm half-axes, a 3.2 mm tall tip, and the eye-slot carve turned its inner end into 6 fold-backs. Widened to 17.5 x 3.8: 6 to 0.

## pupil boundary, lips standing proud, pass 16
- Pupil was a faceted octagon because the iris and pupil colours are per-vertex on an icosphere, so the boundary is the vertex ring. Level 6 gives about 48 sides around a 2.24 mm pupil: chord error 0.005 mm against the 0.22 mm allowed. 40,962 verts per globe.
- Mouth: the lip bodies did not stand proud of the muzzle, which is why no carve gave a vermilion. Upper lip body forward 6 mm (centre y -0.084 to -0.090), lower lip 4 mm, philtrum base back 1 mm, slit cut into the space between the two rolled edges. Profile at x=0, front y mm by z mm: -44 -97.0, -46 -97.8, -48 -99.2, -50 -99.7 (upper lip crest, 2.7 mm proud of the muzzle), -54 -97.2, -56 -95.2 (mouth line, 4.5 mm behind the crest), -60 -95.5, -62 -96.2, -64 -96.4 (lower lip), -70 -94.3, -72 -92.6 (chin). Target is 4 to 5 mm proud; 2.7 mm is short and the corners still end in an edge.
- Pass 16 in renders_msc/p16_a3e209d2 at 600x600: front, three-quarter, side in clay and colour, the four orthographic clay views, the four layer ablations. At 900x900 render2 is killed with SIGKILL on the first view, so 600 it is. The sheet does not carry the eyeballs (skin_face assembles the head only) and carries no sections.

## ear root: A BIGGER FILLET MAKES IT WORSE
One line to keep: past the point where a fillet fits the gap between a child's surface and its parent's, growing the fillet CLOSES the gap instead of opening it, so the closest approach between the two sheets and the fold-back count are not monotone in the fillet radius. Measured at the ear root: 2 mm gives 2.16 mm of separation and 6 fold-backs, 3 mm 2.16 and 6, 4 mm 2.18 and 0, 6 mm 0.69 and 7, 8 mm 0.96 and 9. The working value is 4 mm, which is under half the ear's smallest half-axis, so the cap rule is met by construction.

## ear root: the fold-backs track the ear-to-head fillet radius
- Hypothesis under test: the ear is a thin child on a thick parent at a near-straight angle, and the 6 mm fillet against a 20 mm ear is what brings the two sheets together. Test: sweep the ear fillet and measure, for each ear-region vertex, the distance along its own inward normal to the facing sheet (scripts/ear_sheets.py), plus the fold-back count.
- fillet 2 mm: closest sheets 2.16 mm, p5 7.17, fold-backs 6. fillet 3 mm: 2.16, 7.21, 6. fillet 4 mm: 2.18, 7.31, 0. fillet 6 mm: 0.69, 7.74, 7. fillet 8 mm: 0.96, 8.03, 9.
- So the closest approach is not monotone in the fillet, but the fold-backs are: 0 at 4 mm, and the sheets there are 2.18 mm apart, 1.36 cells. That is a hair: it survives at h=1.6 mm and is one cell-size change away from folding again, so the 4 mm fillet is the fix that works today and burying the ear root is the fix that does not depend on the cell. Next: bury, then thicken, one at a time, each with the closest approach, the intersection curve's curvature radius and the deviation. 4 mm is under half the ear's smallest half-axis (10 mm), which is the skinning agent's cap rule, met by construction.
- Ear fillet default is now 4 mm (MSC_EAR_FILLET). Whole head at 4 mm: ZERO fold-backs, 152,837 verts. The count has gone 32, 17, 11, 7, 0.
- The median of that probe (143 mm) is meaningless: those rays cross the skull. Only the minimum and the p5 are about the junction, and the p5 rising with the fillet is the blend widening, not a fault.

## ear length and breadth: the breadth target fights the junction separation
- Landmark tune applied: the lower rim's z half raised 15.0 to 17.5 mm and the lobe moved to ez-30 mm with a 13.0 mm z half, so the ear's bottom now reaches the nose base (z -45.0 mm) with its top at the brow (z +28.0 mm). Length 73.0 mm, which is 0.33 of this head's 218.6 mm crown-chin and so above the 0.30 figure in the brief: the landmark criterion (brow to nose base) and the 0.30 arithmetic disagree on this head, and the landmark one is the one a viewer reads. Breadth left at 28 to 30 mm.
- Extending the lobe DOWN improved the junction rather than hurting it: closest approach between the sheets 2.18 to 2.43 mm (1.52 cells), fold-backs 0, 152,985 verts.
- Widening the ear toward the 34 to 37 mm target does the opposite. At y half 17.5 mm the closest approach fell to 1.63 mm with 6 fold-backs; at 16.0 to 16.5 mm it was 1.32 mm with 0 fold-backs. So a zero fold-back count is NOT a pass on its own: at 1.32 mm the sheets are 0.83 of a cell apart and one cell-size change from folding. The ear breadth target and the junction separation conflict at a 4 mm fillet, and the way out is the bury and the local thicken, not a wider ear or a smaller fillet.
- Measurement rule taken from this: report the closest approach alongside the fold-back count every time, because the count alone passes at 0.83 cells.

## RULE: a zero fold-back count is not a pass on its own
Report the closest approach between facing sheets beside the fold-back count, every time. At 32 to 33 mm ear breadth the count is zero while the sheets are 0.83 of a cell apart, so the geometry passes at h=1.6 mm and folds on the next cell change. A fold count alone says what the mesher did at one cell size; the closest approach says whether it will survive the next one.

## formcheck baseline, ear as it now stands (h = 1.6 mm)
- FORM CHECK: fold-backs PASS, resolution floor PASS, self-intersection PASS. 0 crossing triangle pairs, 0 faces in the same place, closed, 0 boundary edges, 0 non-manifold edges, 152,985 verts, 305,966 faces, median edge 1.6 mm. The p14 shoulder self-intersection (6,200 crossing pairs) is gone.
- Concave edges 1625 of 458,949 (0.354 percent) above 20 degrees in 59 chains; peak 71.0 degrees is a faceting number and is quoted only against a second cell size. The ear roots contribute most of the chains.
- Section flags: pinch at 40 percent of axis (area 0.32 of the lower neighbouring peak), bulge at 11 percent (4.99 of the higher neighbouring trough), bulge at 77 percent (3.09).
- Closest approach at the ear root at h=1.6 mm: 2.43 mm (1.52 cells), 0 fold-backs.
- Second cell size (h=0.8 mm) is queued, not done: the ray probe is O(verts x triangles) and the h=0.8 build plus probe runs past two minutes. scripts/ear_sheets.py now takes EAR_PROBE_STEP to subsample the query vertices, and the next run gets the h=0.8 number with it.

## RETIRED: the 2.95 shoulder section ratio
The 2.95 plate section ratio is retired, not corrected. It was measured on the p14 mesh, which had 6,200 crossing triangle pairs, so the number came from a broken mesh and means nothing now. Do not re-derive it or quote it.

## section aspect ratio: convention, and the table
CONVENTION, stated before any number: width = the x extent of the section at that height (left to right), depth = the y extent of the section at that height (front to back), ratio = width / depth. Ten evenly spaced heights from chin to crown, ears excluded, head height 224.2 mm:
  z -90.0 mm  width 102.4  depth 154.7  w/d 0.66
  z -67.6 mm  width 119.7  depth 172.0  w/d 0.70
  z -45.1 mm  width 133.3  depth 174.0  w/d 0.77
  z -22.7 mm  width 142.1  depth 198.1  w/d 0.72
  z  -0.3 mm  width 139.9  depth 200.9  w/d 0.70
  z  22.1 mm  width 147.4  depth 198.8  w/d 0.74
  z  44.5 mm  width 152.0  depth 191.0  w/d 0.80
  z  66.9 mm  width 147.4  depth 178.8  w/d 0.82
  z  89.4 mm  width 128.4  depth 157.4  w/d 0.82
  z 111.8 mm  width  83.7  depth 105.9  w/d 0.79
- Against the target (about 1.0 at the chin and jaw, 0.9 through the cheek, 0.78 to 0.80 at the widest skull): the skull is right at 0.80 to 0.82. The cheek at -22.7 is 0.72 against 0.9. The jaw at -67.6 is 0.70 and at -90 is 0.66 against about 1.0. So the lower face is too NARROW for its depth, which is the opposite of a slab, and it is the same fault the front view shows as a heavy but flat-sided jaw.
- Caveat on the bottom two rows: below the chin the section includes the nape, so those depths are jaw-plus-nape rather than the jaw. The 0.66 at -90 should be read as "the jaw is narrow against the whole head depth there", not as a mandible ratio.
- The formcheck section pinch/bulge flags are AREA ratios between neighbouring sections along the axis (area 4.99 of the higher neighbouring trough at 11 percent of the axis), not aspect ratios. They say the section area changes abruptly at those heights; they do not say a section is 5 wide per 1 deep.

## mandible: the honest denominator flips the sign of the fault
Two denominators, side by side, same mesh, same height.
- Against the WHOLE HEAD DEPTH at that height: width 121.6 mm, depth 172.3 mm, ratio 0.71. Reads as "the jaw is too narrow for its depth".
- Against CHIN-TO-ANGLE DEPTH, the honest denominator: gonion (widest point of the lower face) at x -60.6, y +4.2, z -65.1 mm; chin front at y -87.4 mm; jaw width 121.1 mm; chin-to-angle depth 91.6 mm; ratio 1.32. Reads as "the jaw is wide".
The two disagree in sign, and the honest one is the second: the first divides the jaw by a depth that includes the nape. So I am NOT widening the lower face. At 1.32 the jaw is already wide against its own depth, and the front view's heavy flat-sided jaw is a shape fault in the side wall, not a width fault.
- No cited bigonial mean is in the project's table. ANSUR II (Gordon et al., TR-15-007, the public PDF at mreed.umtri.umich.edu) carries bigonial breadth; pull the male mean from it before moving the jaw at all. Until then 1.32 is measured but not judged against a reference.

## nose as four masses: crest, tip above the alae, columella, alar crease
- Built as the brief asks. The two bridge masses are now crested wedges (superellipse power 3.2) instead of round tubes, so the dorsum has a line that stands proud. The tip sits above the alae (tip centre z -26, alae z -31 and 2.5 mm further out laterally). A columella ridge runs from the tip back to the philtrum (3.2 x 7.5 x 7.5 mm half-axes, fillet 3 mm), and each ala has a placed alar crease carve (2.2 x 5.8 x 7.8 mm, rim 3.2 mm) where the wing meets the cheek. The nose was pulled back 3 mm overall (bridge root y -0.086 to -0.080, tip -0.101 to -0.099) because the projection read as a beak.
- Midline profile after, front y mm by z mm: 34 -96.6, 30 -97.6, 26 -98.2, 22 -99.2, 18 -100.8, 14 -103.5, 10 -105.8, 6 -107.8, 2 -108.7, -2 -109.1, -6 -109.3, -10 -110.1, -14 -111.9, -18 -113.3, -22 -114.2, -26 -114.4 (tip), -30 -113.6, -34 -112.2, -38 -108.3, -42 -100.1. Fold-backs 0 at h=1.6 mm, 153,209 verts.
- THE NASION DIP IS STILL MISSING: that profile is monotone from the brow to the tip, which is the beak the brief names. A placed carve was tried at (nose_x, -100.5, +17.5) mm with half-axes 5.5 x 4.8 x 5.0 mm and rim 3.2 mm, and it cut a 7 mm cliff into the brow's front (the profile jumped -96.0 at z=16 to -103.0 at z=13) and left 6 fold-backs. Reverted. What is needed is the bridge's root pulled back far enough that a shallow carve only grazes it, and the carve placed where the two surfaces actually meet, not at a fixed height.

## renderer: it refuses rather than being killed
- shade1 now raises RenderBudgetError instead of letting the process be SIGKILLed, and it names the budget it needs. That is what the pass 16 900x900 failure was: memory, not geometry. Close-ups at 760x600 with ss=2 demand about 2.5M points against a 1.2 GB budget; the fix is point_budget plus max_relax, or a smaller frame.

## nasion landed; eye aperture widened; the dark specks and the black voids are answered
- THE NASION IS THERE, at 1.3 mm. Two changes, both measured on the midline profile (front y mm by z mm): the brow ridge went forward 4 mm (y -0.066 -> -0.070) and the nose bridge root went back 2.5 mm (y -0.0730 -> -0.0705). Profile after: z 36 -94.4, 34 -94.7, 32 -94.9, 30 -95.1 (brow), 28 -95.1, 26 -94.8, 24 -94.6, 22 -94.3, 20 -94.1, 18 -93.8 (nasion, the local minimum), 16 -94.1, 14 -95.4, 12 -98.4, 10 -100.9, 8 -102.5, 6 -104.5, 4 -105.6. That is a dip 1.3 mm deep and about 10 mm tall between the brow and the bridge root, then a monotone rise to the tip. Fold-backs 0 at h 1.6 mm on 153,367 verts, 0 crossing triangle pairs.
- A deeper carve was tried earlier and cut a cliff; this is the lesson applied: pull the bridge root back and push the brow forward, do not cut deeper.
- EYE APERTURE widened from 22.5 x 7.8 to 24.0 x 7.8 mm (89-90% of the 27 x 8 mm adult male fissure), by taking the slot tube from 25.6 to 30.6 mm wide. The residual 3 mm is the canthi: a tube carve rounds the corners, so a pointed canthus needs a lens-shaped carve, not a wider tube. Iris 12.2 mm = 50-51% of the aperture width.
- THE DARK SPECKS in the close-up side view are mostly the renderer, one is shape. Method: scripts/probe_specks.py renders through shade1 and reads the same frame's vertex-id buffer, so every dark pixel names the part, the source vertex, its facing to the camera and the smallest incident triangle area. At the close-up (0.25 mm/px, skin point spacing 1 mm = 4 px, at the splat-radius cap that shade1 warns about) there are 26 dark px in 9 clusters; feeding the mesh instead of the point cloud so shade1 resamples at the pixel rule leaves 10 px in 2 clusters. The pixels that survive sit on real skin at the outer end of the upper lid roll, (46.1, -82.3, 24.3) mm, facing 77 deg away from the camera, incident triangles 0.30-0.54 mm2 with 4-8 faces: a shallow crease (1.06 mm plane RMS within 1.6 mm, 27 deg normal turn within 2.5 mm), not a hole and not a sliver. At the pass camera (600x600, 0.5 mm/px, spacing 1 mm = 2 px) there are 14 dark px and every one is on a globe: zero on skin. So the dotted line the eye sees is the point cloud under-covering a near-edge-on ridge; the fix is to render close-ups from faces, not to change the shape.
- THE TWO BLACK VOIDS either side of the nose root in the from-below view are the eyeballs. Same probe: the dark clusters are part 1 and part 2 (the globes), at (30.9, -86.9, 20.6) and (-31.1, -86.5, 18.8) mm, both facing the camera (+0.49, +0.52). Not holes, not missing geometry: the cornea apex is in complete shadow from below (key is above-front, the only fill is weak and also above), and the socket AO does the rest. A low fill light is the fix, not shape.
- EYE DEPTH measured, and it is the next real fault: corneal apex y -87.0 mm; the upper lid skin margin is 2.7 mm in front of it (-89.7) and the lower lid margin 0.9 mm in front (-87.9), so the globe-to-lid relationship is sane. But the lateral orbital rim's anterior surface at eye level is only 4.0 mm behind the cornea (y -83.0 at x 38-44 mm; 9.0 mm at x 50-52), against a Hertel norm of 15.5-17 mm. The orbital region is too flat, not the globe too proud. Do not move the globe on this number alone: it would put the cornea at the brow front.
- Resolution floor: closest approach between opposite-facing sheets 2.33 mm = 1.46 cells at (-0.025, -0.069, 0.021) mm, the lower lid. Still under the 1.5-cell support, so that PASS does not survive a cell change.

## TOOLBOX RULE (project-wide): every number taken from a render prints its calibration
- A render measurement is only valid if the same frame, measured the same way, gives a dimension that is known by construction. The eyeball is 25.000 mm across; a close-up frame must report measured/declared and refuse if the ratio is not 1.000 within tolerance. It goes in the verdict line beside the numbers it validates, not in a footnote.
- WHY, and it is my own error: every millimetre I quoted from a render on this head was HALF the true value. I divided by the supersample factor twice, once in the pixel span and once in mm/px. The 25.000 mm globe read 12.3 mm. Direct projection confirms the factor: camera 130 mm from the eye, 26 deg fov, 480 rows = 0.125 mm/px, so a 25 mm globe is 200 px.
- Every finding from now on is labelled MESH (a measurement of the thing) or RENDER (a measurement of a picture of the thing). The factor-of-two error was entirely in the render column.
- A close-up frame is derived from the feature's bounding box plus a stated margin, never chosen by hand. The p8 side close-up put the eye at the top edge with most of it outside the image, and that framing fault is what made the eye read as "a brown wedge with no sclera".

## eye, corrected (all RENDER numbers below are calibrated against the 25.000 mm globe; mm/px 0.132 front, 0.313 side)
- Front: visible globe 23.0 mm inside a 24.0 mm aperture, iris 13.2 mm on screen against 12.22 mm on the mesh (antialiasing), sclera 5.0 mm each side against 5.9 mm implied by a 24.0 mm aperture with a 12.22 mm iris. Sclera mean luma 0.561, iris 0.340, pupil 0.085: the sclera is lit. There is NO canthal shelf: the aperture is essentially the chord it was meant to be. Retracted from the earlier entry: 11.5 mm globe, 2.5 mm sclera, "24.0 mm hole showing only 11.5 mm", and the 4 mm shelf instruction.
- Side: visible globe 11.6 mm, iris 3.0 mm, sclera 8.2 mm on the far side, sclera luma 0.594. The eye reads narrow from the side because the aperture is only 7.8 mm tall, not because anything is wrong with the ball.
- MESH: globe 25.0 mm diameter, front at y -87.00; iris 12.22 x 12.19 mm; pupil 4.72 mm; EYE_R 12.5 mm.

## lid margin thickness, MESH, measured across the free edge (front-facing skin to the inner wall, 4 x 10 mm station window)
- An opposite-facing-pair test does not work on a lid margin: the two faces of a free edge are about 90 deg apart, not 180. The measure is the distance from the last front-facing point to the first inner-wall point.
- right side, upper: medial 1.44, centre 1.15, lateral 1.08 mm. lower: medial 1.16, centre 1.26, lateral 0.96 mm.
- left side, upper: medial 2.24, centre 1.21, lateral 1.51 mm. lower: medial 1.82, centre 1.42, lateral 0.91 mm.
- Against the 1.0-1.5 mm target the free edges are ON TARGET (median 1.2 mm). The fat roll the eye sees is the lid body behind the margin, not the margin itself: the upper lid mass is 19 mm deep in y with its front 4 mm ahead of the globe.

## superior palpebral fold: cannot be built as a mass junction at h 1.6 mm
- Four constructions tried, each measured on the midline-ish profiles at x 22, 31 and 40 mm and by fold-backs:
  1. A carve 30 mm wide, 1 mm deep, at z 33.8, rim 3.4 mm: cut a step, not a crease (x 31 went -89.5, -89.4, -88.2, -86.7, -85.8 from z 28 to 36: monotone back). A carve removes material; it can only make a crease where the surface above it comes forward again, and this macro recedes all the way to the brow.
  2. The same carve tilted 18 deg to follow the surface's recession with x: still monotone, plus 1 fold-back elsewhere.
  3. An orbital lid mass standing 1 mm proud, fillet 3 mm: the fillet rounds the junction into a smooth bulge (x 31: -89.5, -89.4, -89.7, -90.3, -90.7, -89.9) and there is no local minimum.
  4. The same mass with fillet 1.5 mm: 7 fold-backs in the eyes, still no local minimum.
- The reason is a scale clash: the crease the fold needs is about 1 mm deep, and the fillet radius that keeps the junction clean at h 1.6 mm is 3 mm, three times the feature. The fillet that could show a 1 mm crease (1.5 mm) folds the surface back. So the fold does not belong in the mass layer. It belongs in the meso displacement layer, where the feature has its own scale, or in a construction that puts the orbital skin in front of the tarsal lid by more than the fillet radius.
- Reverted: the tree is back to the pushed macro. Nothing about the fold is committed as geometry.

## lid body brought toward the globe: the margin gap, not the margin, was the fault
- MESH measure: margin-to-globe gap = distance from the margin's front-facing point to the eyeball surface (centre distance minus EYE_R). Target 0-1.5 mm, because a lid margin rests on the globe.
- Before: right upper 7.52 / 4.70 / 5.13 (medial/centre/lateral), right lower 3.46 / 3.43 / 4.20; left upper 9.59 / 4.89 / 5.32, left lower 4.86 / 4.02 / 4.89 mm.
- Change: upper lid mass y -0.079 -> -0.0755, lower -0.079 -> -0.0760. Fold-backs 0 at h 1.6 mm, 153,274 verts.
- After: right upper 7.43 / 3.92 / 3.08, right lower 2.98 / 0.71 / 3.18; left upper 9.59 / 3.37 / 4.10, left lower 2.80 / 1.21 / (window too thin at the lateral station). Margin thickness stayed on target: 0.98-2.19 mm.
- A second step of 3 mm moved the upper centre gap 3.92 -> 3.91 and pushed the left upper centre margin to 2.26 mm, so it was reverted. The remaining 3-4 mm is not the lid mass: it is the brow and cheek surface the fillet blends into. Moving the mass further fattens the margin instead of closing the gap. The medial canthus reads 7.4-9.6 mm because at x 22 mm the globe is already 9 mm off the eye axis and has curved away; that station is not a fair test of the lid sitting on the ball.
- The margin thickness measure now carries the gap in the same line, so the two can never be quoted apart again.

## two more toolbox rules, from tonight's near-misses
- STATIONS ARE DEFINED ON THE FEATURE, NOT ON A COORDINATE. A station at a fixed x is a window, and at x 22 mm the globe has already curved 9 mm off the eye axis, so no lid can sit on it there and the number cannot mean anything. Define stations as a fraction along the feature's own arc, medial to lateral, and use the anatomical reference where one exists (for the lid, the punctum is the medial reference). Then the same three stations are on the feature for every face, whatever the eye's position, and the number survives a change to the eye.
- A NUMBER TRAVELS WITH THE NUMBER THAT CONSTRAINS IT. The margin thickness prints beside the margin-to-globe gap; the resolution floor prints beside its cell; a crease count prints beside its h. The reason is that numbers get quoted without their neighbours, and a neighbour is what makes a number true or false.
- THE RIM IS A CONSTRUCTION, NOT A PARAMETER, and two attempts failed in a way worth keeping:
  - shrinking the brow's x half 58 -> 50 mm: x 52 moved back 8.5 mm and Hertel 3.2 -> 7.5 mm, but the temple collapsed (x 54 -59.8, x 56 -50.2) because the brow was carrying the front of the temple. A parameter that carries a neighbour's contribution looks like a lever and behaves like one until the neighbour is removed.
  - a temple mass at (58, -26, 12) half (17, 30, 44) plus a rim ridge at (50.5, -72, 20) half (5.5, 11, 16): still monotone (x 42 -84.4, 50 -84.1, 54 -83.1, 58 -79.0) and Hertel 3.2 -> 2.9 mm, worse, because the temple mass sat in front of the rim rather than behind it. The band needs its surface near y -71.5 mm for a 15.5 mm Hertel and both attempts sat 8-13 mm forward of that.
  - Order for the next attempt: place the three masses against the target FIRST (temple about -71 mm at x 50-56, then the ridge, then the brow), then measure.

## lateral orbital rim: the band was a fillet bridge, and the fix is a temple mass plus a shorter brow
- FIELD PROBE (MESH): at (54, -79, 20) not one of the 38 masses contains the point; the nearest is 5 mm outside. The surface at x 50-58 was a fillet bridge between brow, zygomatic and masseter, so the derivative with respect to mass position was near zero there and no amount of mass moved it. General rule: when the derivative with respect to one parameter is near zero everywhere, the controller is a different parameter.
- Three failed attempts, all measured and reverted: a temple mass alone (x 50 went FORWARD 1.5 mm, Hertel 6.9 -> 6.7); brow fillet 22 -> 10 and zygomatic 32 -> 12 (Hertel 6.9 -> 9.1, but the temple hollowed out to behind y -40 because the fillet was making its front); the same plus a temple mass (Hertel 9.1, but 7-9 fold-backs at the eyes from the reduced brow fillet). The two parameters trade: the fillet radius that brings the band back is the one that folds the eye.
- WORKING CONSTRUCTION: keep the brow fillet at 22 mm (eyes stay clean), shorten the brow's x half 58 -> 46 mm so it stops pushing the band forward, and add a temple mass at (60, -37.5, 20) mm half (14, 30, 34) fillet 12 with its front at -67.5 mm.
  Hertel x 50-58: 15.6 mm against the 15.5-17 target. Before: 6.9.
  Guards: head breadth 149.6 mm (unchanged; ANSUR 154.3). Bizygomatic 142.9 at z -30..-20 (ANSUR 142.6), 139.2 at z -40..-30. The temple mass had to have its z half cut from 45 to 34 and its x half from 18 to 14 to stay inside those: at half (18, 30, 45) the head breadth went to 156.0 and the z -30..-20 width to 147.7.
  Fold-backs 0 at h 1.6 mm, 153,663 verts.
- NOT YET a ridge: the profile is still monotone (x 48 -75.9, 50 -74.0, 52 -70.5, 54 -70.0, 56 -69.6, 58 -69.3), so there is no local anterior maximum. With the crest fixed at -71.5 by the Hertel target, a 3.2 mm (2-cell) prominence needs the temple behind it at -68.3; it is at -69.6. That is the next step.
