# Studio LOG (long run, ends 5:30 PM PST Dec 3 2026)
- r3 checkpoint zip untouched: snapshots/studio_r3_tools_only_restore_point.zip
- core3 (113 tools): light/camera/surface core. core4: eyes loop r1..r7 on old car (rounds/ in core4). Old car exhausted.
- Next: v1, v2, ... = new body rebuilt from PLAN.md (core4/PLAN.md) with section_loft tool. Folder per version: /downloads/studio/vN/.
- Known unsolved: hood mottling speckle (not dust). Suspect m.wave normal wobble or trace_term noise.
- Render recipe: python3 car_scene.py W H out.png 1 K (pass K), then without K to combine; CAM env json {"pos","target","fov"}. Side cam: pos(-0.1,-8,0.95) target(-0.1,0,0.62) fov 23.3. Front34: pos(5,-5,1.4) target(-0.1,0,0.58) fov 29. Front: pos(8.5,-1.2,0.75) target(0,0,0.55) fov 20.
- Progress reports sent: 2:17 (r1-r3), 2:28 (r4-r7)

## 22:55 - REAL originals restored (no more reimplementation)
- Dropped the parent's two recovery bundles in: 48 source files at their original paths, plus the
  RECOVERED section_loft listing and 20 pre-wipe listings.
- The module chain is back and imports: core.py (78) -> core3.py (18) -> core5.py -> core6 -> core7 ->
  core8 -> core9 = 142 tools, then 148 with the four later general tools spliced in from their transcript
  patches (skin_inset, plan_taper_above, opening_lip, wrapped_cut).
- section_loft is now the 9:22 listing verbatim plus the 9:23 lean/roof_r patch (that patch was in the
  transcript and is applied exactly).
- Patches replayed verbatim from the transcript where the bundle's file was older than final:
  character_line(project=...) from 8:36, region_box(sym_y=...) and rake/dish from the core5 listing.
- GLS scene rebuilt from the 10:00 body listing + the 10:01 dlo refinement + the 8:29 tail, and it RENDERS:
  gls_sheet.png, 7 angles. 148 tools.

## 23:2x - PHASE 1 and PHASE 2 tools (core11)
- core/core11.py on top of core10: 172 tools total, nothing object-specific.
- Phase 1, upgrades that apply everywhere:
  * blend(a,b,k,profile,mode) with five edge characters: round, tight, sharp, chamfer, wide.
    The old smin was the only join available, which is why every union looked like melted wax.
  * bound_blend(a,b,k,bound): smooth join limited by a third field, so two limbs can round into
    each other where you allow it and keep a hard edge everywhere else.
  * warps: warp_twist, warp_bend, warp_taper, warp_shear, warp_chain, plus warp_taper_scale and
    warp_bend_scale to keep distance honest when a warp shrinks space.
  * repeat(P,cell,count,stagger) domain repetition and repeat_field for a bounded lattice.
- Phase 2, general shape tools:
  * loft_sections: a body from a table of cross-sections (one lofted torso, not stacked blobs).
  * cavity: hollow with depth + rim (mouth, vent, intake, scoop, recessed panel).
  * swept_sheet: flat section swept along a curve with taper, twist, thickness (hair, fins, folds).
  * shell_offset: a slab on a body with a rim at the trim edge (cloth, panels).
  * jointed_chain: tapered capsules along a path with per-joint radii and crease rings (fingers).
  * planar_cut: a flat facet cut into a curved surface, gated and depth-limited (brow, cheek, jaw).
  * revolve: surface of revolution from a profile, optional wall thickness.
  * taper_capsule promoted into the core chain.
- core/test_core11.py: 24 cases, all finite, gradmax <= 1.22, no failures.

## 23:3x - PHASE 3: the character rebuilt on core11
- scenes/naruto_before.py: the original construction, verbatim (stacked ellipsoids, one capsule
  mouth line, bead eyes, cone spikes), rendered through the same renderer so the comparison is fair.
- scenes/naruto2.py: the rebuild. Head is one lofted stack of sections (loft_sections) with a jaw
  facet and cheek planes (planar_cut), eye sockets and a mouth (cavity), brows and cheekbones (dome),
  a nose (swept_sheet); hair is swept tapered sheets plus a shell cap; the band and plate are shells
  of the head itself so they follow it instead of floating; the torso is one lofted section; the
  jacket is a shell_offset of that torso with a hem rim; hands are jointed_chain fingers with crease
  rings; trousers are a lofted hip plus jointed legs with cuff openings.
- scripts/naruto_cmp.py renders the same view of both at the same size and camera.
- Renders: refs/naruto_head_cmp.png, refs/naruto_body_cmp.png (before left, after right).
- Bug found and fixed while building: swept_sheet used the signed axial coordinate, so any point
  before the start of the sweep came out slightly negative and painted a thin shell across the whole
  scene (that was the floating debris). Fixed, and core/test_core11.py now has a far-field check:
  every shape tool must be positive on a shell 1.5-2.2 m out. 13/13 clean, 24/24 gradient cases.
- Honest state: the head is a real structural step up. The body is still a first pass and reads as
  tubes: no shoulder mass, the jacket is a thin skin with no folds, the neck join is abrupt.

## 23:5x - pass 2 on the six items, and the tools inventory
- Root cause of the "body regression": the jacket region field had its sign wrong, so the shell was
  never built and the figure had NO torso at all. That is why the arms looked detached and the neck
  had a gap. Fixed; the torso and shoulders exist now.
- Head: jaw narrowed, band raised to sit above the eyes, plate smaller and higher; eyes pushed 10mm
  back into deeper sockets with a lid shell; mouth got a lip band, corners and a lower lip.
- Hands: bigger, fingers with knuckle creases.
- loft_sections gained a `smooth` parameter (default 2) so a station table stops creasing at every
  station. No other new tools.
- tools_inventory.md at the repo root: 172 tools, 72 called from a scene, 100 not called from one.

## 23:4x - eyes, work in progress (NOT an improvement yet)
- Tried: almond socket (cavity, power 2.7) instead of a round hole plus two flat lid planes, and a
  raised upper and lower lid band (swept_sheet) instead of cutting the face with planes.
- Result so far: the flat visor facet is gone from the eye area, but the lid bands read as a heavy
  ridge and the eyes still read as bulges. refs/naruto_head_eyes_wip.png is the current state.
- IMPORTANT: refs/naruto_head_cmp.png still shows pass 2. The scene has moved on; re-run
  scripts/naruto_cmp.py head to regenerate the sheet before judging the eyes.
- Next: lower the upper lid band and thin it, put the eyeball 2mm further back, and check whether the
  diagonal seam on the cheek is the jaw plane or the cheek dome rim (one of the two is cutting a
  facet across the cheek).

## 23:46 - the seam was terracing, and it was a tool bug
- The diagonal seam across the cheek and the horizontal bands over the whole head were NOT geometry.
  loft_sections returned (rho-1)*min(hu,hv) with no safety factor, and because the section sizes
  change along the axis the field could overestimate distance, so the marcher overshot and landed at
  slightly different depths per pixel. That is what the bands and the "mask edge" were.
- Fix: loft_sections gained safety=0.6 (the same trick section_loft has used all along). Bands gone.
- The needles near the eyes were the lid swept_sheets: for a lid running along y, up=(0,0,1) puts the
  sheet's width along x, so they stood out of the face edge-on. Reorienting to up=(1,0,0) fixed the
  orientation but they still read as slivers, so the lids are out for now.
- Dome rim grooves removed from the brow, cheek and lower lip: in this core, dome's rim_h adds to the
  field, which cuts a groove, not a raised rim. A 1.2 mm groove ring around each brow read as a mask.
- Head and body sheets regenerated in refs/.

## 23:55 - rig build (data + builder + template)
- rigs/humanoid.json is the general template: 6.5 heads, shoulders 1.6 head units, waist narrow,
  legs about half the height. rigs/naruto.json is the subject: 1.70 m over 6.2 heads.
- core/rig12.py turns a rig into shapes: rig_head (chin to crown loft), rig_torso (crotch to neck),
  rig_arm / rig_leg (joint to joint), rig_hand (palm + fingers in head units), rig_foot (sole on the
  ground), plus rig_landmarks / rig_face_points which convert every number to metres.
- scenes/naruto3.py builds the character to the rig. Clothing to the same landmarks: jacket shell
  from hip line to the neck base, sleeves from shoulder joint to wrist, cuff ring at the wrist,
  hem on the hip line, pants from hip joint to ankle, trouser cuff at the ankle.
- Face features are placed by probing the skull field along x, so the socket, mouth and nose land on
  the real surface instead of a guessed x. (The first probe took the back crossing and put the eyes
  in front of the face.)
- What the sheet shows: the landmark checks hold (hem on the hip, cuffs at the wrist, arms to
  mid-thigh, legs half the height, feet on the floor). The silhouette is worse than pass 3: the
  torso reads as a wide box, the shoulder corners bulge, the arms sit inside the torso outline.
  Cause is the shoulder station narrowing to the neck over 2.7 cm with a smooth spline, plus the
  jacket shell wrapping that cliff. Next: spread the trapezius over ~6 cm, take the sleeve's top
  sphere out of the shoulder, and give the deltoid its own station.

## 00:00 - two_view_loft (step a) and the torso rebuilt from it (step b)
- core11 gained two_view_loft: stations are (t, u_centre, v_centre, half_u, half_v, power). half_u
  is the outline seen down one view, half_v the other, and the exponent interpolates station by
  station, so the chest can be flat where the waist is round. Same safety factor as loft_sections.
- rig_torso now calls two_view_loft with the rig's own half-width (front outline) and half-depth
  (side outline) at crotch, hip, waist, chest, shoulder, trapezius and neck. The per-station exponent
  lives in the rig as torso_power: hip 2.5, waist 2.0, chest 3.1, shoulder 2.8, neck 2.2.
- What the two views show: the waist taper reads now and the arms sit outside the torso, so the
  front is no longer a slab. The side view is still a plank: the side outline is nearly a straight
  vertical line from hip to shoulder, with no chest curve and no back curve, and the head in profile
  is a sphere with a nose cone. Shoulders are still a hard trapezoid and the hem is a hard step.
- Next: give the side outline its own stations (chest forward, shoulder blade back, lumbar in), then
  the anatomy masses (c) and the design breaks (d).

## 00:02 - silhouette gate
- scripts/silhouette_gate.py renders front and side, takes the silhouette from the march (a pixel is
  figure if a ray hits), measures the half-width every 2% of height, and compares it with the rig's
  own profile (front: width table + arms + legs + foot; side: side_outline + arms + legs + foot).
- Torso-only measurements for the two torso checks, because a hanging sleeve sets the silhouette at
  waist height and hides the waist: the gate builds a scene with just the torso shell for those.
- Current build verdict: FAIL.
  front worst +40.0 mm at 44% height (measured 233.7, rig 193.7): the hands and hem sit wider than
  the rig says. side worst -38.7 mm at 4% height (measured 120.4, rig 159.0): the foot is shorter
  than the rig's sole. torso-only side hip-to-shoulder residual 19.1 mm (passes, so the side is not
  a straight line any more). torso waist taper 0.867 (passes). cuff step 2.9 mm (passes). hem step
  0.0 mm (fails, but at 5.8 mm per pixel a 3 mm step is below the gate's resolution: raise the gate
  resolution before trusting that flag).
- Side outline with its own stations is in: rigs/naruto.json side_outline gives half-depth and x
  centre per height (chest forward, shoulder blade back, lumbar in), and rig_torso samples both
  outlines at every station of either.

## 00:28 - one arm, two ways
- swept_loft (core11) is one continuous surface along a path: each station gives the centre, the two
  half-sizes of the section, its roll and its exponent, and every value interpolates on a Catmull-Rom
  spline. The field is resampled on a dense path, so the surface has no crease at a station and no
  ripple where the nearest segment changes. Ends are cut flat or closed with a dome of the section's
  own radius, which meets the side tangentially.
- The ripple that showed as faint bands on the first test was the field, not the lighting: the old
  version took the nearest of nine straight chords and the min switched on a plane at every station.
  The baked irradiance grid also went from 16x8 to 32x16 normals.
- Test: rigs/naruto.json shoulder joint to wrist, one panel a chain of capsules through the same
  joints (rig_arm, what the figure has now), one panel one sweep. Same camera, same size.
  The sweep gives a deltoid dome, a taper through the upper arm, a narrow elbow, a forearm wide at
  the top and flat at the wrist. The chain gives a tube with one bulge at the elbow.
- Still missing on the sweep: no hand, the bicep swell is weak, the arm is straight (no elbow bend),
  and the top is a ball rather than a deltoid that flows into a torso.

## 00:52 - the whole body from sweeps, and a sculpt layer
- scenes/naruto4.py: torso, neck, each arm and each leg are one swept surface each, joined with a
  soft union. Same rig, same clothes to the same lines as naruto3, so the two figures compare.
- Two field fixes that mattered more than the shapes: the sweep now samples the path at even
  distances along it and runs its spline through those knots, so the shape parameter and the path
  parameter are the same number. Before that the surface had a crease at every sample, which showed
  as fine horizontal banding on the chest and read as a texture. Measured: the normal jumped 0.12
  between 5 mm steps on the chest, now 0.003.
- bound_field: every part carries its own bounding sphere, so a ray far from the head does not pay
  for the head. The figure renders in 21 s instead of 90 s.
- sculpt: a list of soft blobs (add / cut / ball) applied to a field, driven by the rig's landmarks.
  The torso now has the pec plane, the crease under it, the shoulder blades, the sternum and a waist
  pinch, all as data.
- Cloth: the jacket is a shell on the torso's own field plus a sleeve tube per arm joined with a
  narrow blend, cut at hem, collar and cuff. The armpit stays open, which is what gives the arm its
  own shadow. The pants are a shell over the seat and legs, cut at the waist and above the ankle.
- Against the capsule figure: shoulders and sleeves are continuous instead of two blobs stuck on the
  sides, the legs taper instead of running as tubes, and the crotch is a crotch instead of a block.
  Still wrong: the chest planes read as two small buttons rather than a plane, the front silhouette
  from shoulder to hem is a straight slab because the arms cover the waist, the hands are blobs and
  the head is unchanged.
- Measured after the render, not guessed: the pec plane is in the geometry. The front surface at
  chest height goes from x 0.1175 at y = 0.05 to 0.1318 with the sculpt on, a 13 cm plane that
  stands 14 mm proud. It still reads as two small buttons in the render, so the problem is the
  light, not the shape: the studio HDRI is almost shadowless from the front. Next: a raking key
  light (low, from one side) for form checks, and judge form on that image.
- Side view before/after: still a plank. In profile the near arm covers the torso's side, and the
  chest only projects 6 cm past it, so the outline is nearly a straight line. The chest and the seat
  need to project further, and the arm needs to sit slightly forward of the waist.
- Added a raking key light rig (scene_form, view names ending in 'form') for judging form: one
  narrow softbox low and to the left, a weak fill, a rim. Under it the chest plane, the arm
  separation and the waist all read; under the front-on studio light none of them did. From now on
  form is judged on the form view.
- Jacket offset 14 -> 21 mm and pants 16 -> 24 mm: the clothes were skin tight and read as paint.
  Still too tight to read as Naruto's jacket, which is boxy with a wide hem.
- Standing collar added; it does not show yet because the rig's neck is only 22 mm long, so the
  chin sits on the collar. The neck length is a rig number to revisit with the head.
- Next: hands as one form, then the head, then the jacket as a loose body with a real shoulder
  seam, then the sculpt layer on the back, seat and calves (the side view is still a plank).

## 01:16 - head: skull sweep, face planes, and the bug that hid the face
- The head was an egg with bumps because the hair was a shell on a separate ellipsoid that covered
  the whole head down past the jaw, with the eyes poking through it. Everything under it (the whole
  face) was invisible. The hair is now a cap on the skull field itself, trimmed at the hairline, so
  the face is the face.
- Skull is now a sweep like the limbs: one section table from the crown to the chin, wide at the
  cranium (half-width 101 mm), narrowing through the jaw to 61 mm at 1.44 and 18 mm at the chin.
- Face is a sculpt list: brow ridge, cheekbones, eye sockets, nose ridge and wings, mouth slot,
  lower lip, chin, ears. Measured: the front surface at the nose moves 10 mm, at the chin 13 mm.
- The head reads as a face now at close range. Still wrong: the eyeballs read as goggles sitting in
  a hole (they need lids over the top and bottom), the nose is small, and the hair is a crown of
  spikes rather than a mop falling forward.

## 01:21 - raking light exposes the slab
- The form light on the full figure shows one slab from shoulder to hip: the jacket shell and the arm
  fuse, the forearm vanishes into the hem and the hands are not visible. The front studio light hid
  this in the earlier comparison. Cause: the sleeve tube is blended into the jacket shell (k=10 mm)
  and the arm hangs close enough to the torso that the fillet closes the gap.
- Next: sharp seam at the sleeve, move the arm off the torso for its own silhouette, hands below the
  hem, then the chest planes.
- Hands: fingers blended into the palm (k=6 mm), slimmed, gap between fingers. Not visible at figure
  scale yet.

## 01:37 - shell_offset over-offsets on swept fields (the real cause of the slab)
- shell_offset pushes the field out by t, which is only true for a unit-distance field. The swept
  torso is not one: a 32 mm offset came out at 66 mm at the chest and 108 mm at the waist. The jacket
  half width was 216 mm against an arm outer edge of 203 mm, so the jacket was wider than the arms and
  the whole upper body read as one block.
- Fixed by building the jacket from the torso section table with a millimetre grow (34 mm). Measured
  after: shell 184 mm, arm 216 mm, so the arm sits 32 mm proud. The armpit gap opens and the waist
  narrows.
- The pants have the same bug (they were shell_offset(body, 26 mm)). First try: seat and legs from
  the section tables with a 26 mm grow. The waist flange goes away, but the legs come out too wide
  and swallow the hands, and the seat block leaves a lump at the crotch. Reverted for now; needs a
  smaller grow on the legs (about 16 mm) and the hands moved out from under the hip.

## 02:04 - pants from sections, arms out, hands visible
- Pants: seat from the torso sections (grow 22 mm) and each leg from the leg sections (grow 16 mm),
  blended at the crotch. The flat waist flange is gone. Still baggy at the calf and there is no knee.
- Arms: the shoulder, elbow and wrist joints are pushed 24 mm outward before the sweep, so the arm
  hangs clear of the hip and the hand is not buried in the pant leg.
- Hands: palm flattened (38 mm thick, 82 mm wide instead of 59 x 74), fingers shortened to 0.32 u and
  thickened, sleeve cut back to the wrist and domed, so the palm shows below the cuff.
- New 'hand' view for close checks.
- Still wrong: feet are boxes on ball ankles, no knee in the pants, the jacket hem leaves a pointed
  flap at the left waist, shoulders are square, neck short.

## 02:05 - feet: boxes replaced by a form
- Heel, instep, toe mass and ankle blended, then cut flat on the ground plane. The box foot and the
  ball ankle are gone, the foot connects to the leg.
- Still wrong: it reads as a soft slipper. No toes, no heel definition, no sole edge, no straps, and
  the sole cut is only visible from the side. Next: a big toe and a toe block, a heel that steps in,
  a sole plate 10 mm thick.

## 02:28 - knee in the pants, thicker hair strands
- Pants legs get a knee: a 13 mm pinch of the section at the knee over +-38 mm and a 9 mm calf bulge
  115 mm below it, applied to the pants stations only so the bare leg keeps its shape.
- Hair strands thickened (half thickness 9 -> 17 mm, width 30 mm). From the side they still read as
  flat blades rather than clumps of hair.
- Side view exposes what the three quarter view hides: the ear is a flat plate stuck on the side, the
  jacket back leaves a flap below the waist, the sleeve is one sausage in front of the torso, and the
  foot has no heel. Those are the next four.

## 02:43 - generality audit
- Moved core/rig12.py to subjects/human_rig.py: a human rig is subject data, not a core tool.
- New general tools in core11: surface_point (anchor on a surface), grow_sections (exact offset of a section table), bump_sections (pinch or swell profile), blend_all, cut_plane, blob_cluster.
- Naruto scene now calls them for jacket, pants, knee, foot, hand, face anchors. Render unchanged apart from fillet order in the hand.
- Second subject scenes/vessel.py (vase with handle) built from the same tools only.

## 02:56 - batch round
- Tools added (general): bend_chain (pose a joint chain), place_field (move/turn a field with a joint), strand_fan (roots on an ellipsoid, curved strands with a lean).
- Applied together: elbow bend 20 deg, shoulder turn 5 deg, hands follow the posed wrist; sloped shoulders; chest planes 17 mm; lower collar; hem flare; sole plate and five toes; hair as fans (crown, fringe, side tufts).
- Preview at 200x370 (17 s), finals at 280x520 in three views.

## 03:23 - batch 2
- Leg pose with bend_chain (hip -12, knee +26 on the relaxed leg), ankle kept at ground height, foot moved with place_field.
- Jacket cloth as sculpt ops anchored with surface_point: zip groove with two ridges, hip folds, rolled collar lip.
- Hair as a mop (fringe falls forward, side and back tufts, shorter crown spikes), face: larger eyes, upper and lower lips.
- Preview renders at 200x370; the finals now take ~55 s each at 280x520.

## 03:30 - batch 3
- New general tool offset_sections (height-dependent sideways shift of a section table). One SWAY profile drives torso, neck and collar; shoulders and hips follow it.
- Bug found: hem roll stations were pinned to cy=0 while the shell moved with the sway, which broke the path and made speckle at the hem. Roll stations now copy the first station's centre.
- Deeper cloth ops, thicker palm and curled fingers, smaller nose and cheeks, torso top lowered 12 mm for a longer neck.

## 03:36 - batch 4: bigger forms
- Ranking of what separates the figure from a character (my read): 1 jacket and pants are skin-tight, so the silhouette is a mannequin; 2 no cloth gathers at joints; 3 hair is small against the large head; 4 torso and legs are tubes.
- New general tool gather_folds (ridged rings around a bend or cinch, on the inside of the bend).
- Jacket 52 mm over the torso, sleeves 34 mm with a closed cuff, hem banded and the waist cinched. Pants 34 mm legs, 40 mm seat, tied at the ankle. Folds at elbows, knees, ankles. Crown spikes 150 mm, fringe 85 mm, hair cap 20 mm.

## 03:37 mesh extraction (core12)
mesh_extract / mesh_smooth / mesh_render + scripts/mesh_view.py. Naruto: 92.7k verts, extract 46 s once, each view 0.5 s (field render 35-55 s per view). Mesh looks softer, no floor or backdrop yet, lighter occlusion.

## 03:47 mesh displace + consolidation
mesh_displace, mesh_curvature, mesh_wrinkle added. Curvature-gated wrinkles at 6 mm mesh: no visible change at thumbnail. Archived 10 wrapper tools. See docs/CONSOLIDATION.md.

## 03:53 scene as data, auto checks, mesh wrinkles
- core/scene_data.py: DataScene interprets rigs/naruto_scene.json (50 nodes: sweep, sculpt, blend, folds, place, cavity, blob_cluster, shell_region, strands, union). Body, head, hair, eyes, jacket, pants, sandals match naruto4 (max field diff 0 except body 1.5 mm). Hands, band, plate still code (legacy).
- core12 checks: check_floating, check_intersections (layers declared in the scene), check_flat. scripts/check_scene.py, 25 s. Result: no floating parts, no bad intersections, 10% of the surface flat at 4 mrad (back of the jacket).
- scripts/mesh_scene.py: per-object mesh (cloth at 3.5 mm), displacement recipes in the scene. Extract 66 s once, displace + draw 1.3 s.
- Wrinkles at 2.5x amplitude show but read as regular rings.

## 03:57 irregular folds, back, hands/band/plate as data
mesh_folds (random root, direction, length, width, height, paired folds), mesh_bumps (one-sided 3D bumps). Jacket back: spine groove, shoulder blades, drape sag as a bumps recipe. Hands (loft_sections + jointed_chain + place), band (shell_slab), plate (shell_window + cavity) are now nodes in rigs/naruto_scene.json (70 nodes). Band and plate now sit on the figure's own skull (before they used the older rig skull; 23 to 43 mm different in places).

## 04:05 drape solve (core12: field_grid, grid_sample, mesh_subdivide, drape)
PBD cloth, numpy only, body = sampled field, pins and a shape-memory pull. Jacket and pants tested (scripts/drape_scene.py, 33 s each at 100 frames x 24 iterations). Result: no gain. Jacket hem falls 190 mm into an apron over the hips; smooth, no gathers; pants lose knee and ankle gathers. Causes: stretch under gravity on a closed tube (no excess cloth, so no folds form), no seam or hem constraint, shape memory fights the solve. Placed folds (mesh_folds) stay the better look for now.

## 04:09 taxonomy + strand core
docs/TAXONOMY.md, scripts/family_map.py. core13 (strands): sample_surface, grow_guides, clump_strands, strands_to_cloud, build_strands. Hair rebuilt from three style layers, numbers only. Sheet core (open-sheet garment) next.

## 04:17 fine and thin detail (core14) + playbook batch 1 pieces
core14: thin_shell, round_cut, rounded, extract_local, mesh_thickness, check_thin, curve_guides, render_fine. core13: tip= round tip, explicit curves. mesh_render: per-vertex splat radius (thin parts and body parts in one image). core12: mesh_relax (Taubin + projection), mesh_strain, strain_wrinkles, drape(compress_limit, compress_soft). Fine test (FINE=1): hair = 3 layers of fine strands (about 2.6M points, 1.4 to 3 mm wide), eyelids = 1.2 mm thin shells with 0.4 mm rounded edge at h 0.6 mm, fingers = round tubes with round tips from explicit guide curves. Not yet: strain wrinkles on cloth, open-sheet garment, planes pass.

## 04:27 planes pass + tube controls (core15)
core12 mesh_pass (planes, sil, squint) + scripts/check_pass.py. core15 limb_sections (taper, bulges and creases by length, elliptical sections, round end), blend_chain (one k per join). DataScene ops limb, blend_chain. Hand test (FINE=1 LIMBS=1): fingers are limb nodes with knuckle bulges and joint creases, each joined to the palm with its own k. Lids: margins are numbers (upper cz+0.0035, lower cz-0.0075). Open: strain wrinkles on cloth (tools exist), open-sheet garment.

## 05:04 pattern ease + strain on cloth (no gain), facets (core15 facet_cut)
drape(rest_scale=): pattern ease per vertex. mesh_strain(rest_scale=), subdivide_attr, mesh_scene STRAINW=1 applies strain_wrinkles on draped cloth. Result on the static pose: ease 6% balloons the jacket and gives gravel; ease 2% gives almost no gate (jacket 2%, pants 0%) and pants lose knee gathers. No gain. Strain needs a real flexion (a bent rest vs posed), parked. Facets: facet_cut(field, center, dirs, depths, k) shaves a field with N soft planes, op `facets` in the data scene, 15 planes on the skull before the sculpt (NOFACET=1 turns it off). Visible: cheek, temple, jaw, crown planes. _cmp_head1.png top before, bottom after.

## 05:06 gesture: pose_warp (core15), spec 'pose'
One global warp of the assembled figure by height-only curves: dx, dy, twist, roll (head tilt, hip/rib counter tilt, weight shift). Data scene key 'pose' (NOPOSE=1 off). _cmp_pose1.png top before, bottom after.

## 05:09 look track (core16): toon_render, paint_rings
splat_buffers + toon_render: flat colour, N hard light bands (band_edges, shadow_tints), outline from depth jumps, normal jumps and part changes, separate silhouette/inner widths. paint_rings: colour by angle ring around an axis (eye, target, flower), per side by `split`. Scene data: COLORS, COLOR_RULES in scenes/naruto_data.py. Run: TOON=1 UP=2 SS=3 SPS=1.5 python3 scripts/mesh_scene.py scenes/naruto_data.py /downloads/_t front,... UP=3 runs out of memory.

## 05:11 look track batch 2 (core16): decals and paint rules
paint_curves (projected decal lines), paint_box, paint_gradient, apply_paint (rule list), SUBDIV (per object mesh subdivision so thin lines resolve), TOON_SMOOTH (smoother normals for cel bands on cloth). Rules are data in scenes/naruto_data.py COLOR_RULES. Face: brows, lid lines, mouth, nose, whisker marks. Collar colour box.

## 05:22 structure track (core17): mesh-level pose
joint_bend / region_warp as field warps shredded the cloth (the blend zone distorts the field, and arms overlap the torso). Switched to forward point transforms on the finished meshes: pose_points(V, spec, name) = proportion warps (region scale/shift), joints (child first, weights from rest, capsule gate per joint, per-object radius, `only` object list), then the shear gesture. Spec lives in rigs/naruto_scene.json 'mesh_pose' (exporter). Rest meshes are cached, so a new pose costs about 20 s for 3 views. Face paint runs on rest positions, then the pose moves it. Naruto: head x1.2, eyes x1.35 and wider, waist y x0.86, torso lean 12, head counter tilt, one arm forward bent, one back, knees bent. Views: full34form. NOPOSE=1 off.
Known: a skin patch shows at the right hip and a jacket flap near the forward hand (arm and torso share one cloth surface at rest). Fix is a rest pose with arms apart (A pose), then pose from that.

## 05:24 jaw facets, grounding, per-object gate radius
Jaw/cheek/chin facet depths raised (angular V jaw). Ground shift: after posing the lowest sandal point returns to its rest height (NOGROUND=1 off). Gate radius per object (radius_by): legs body 0.9, arms body 0.6 of the cloth radius; 0.42 exposed the sleeve skin, so 0.6 stays. Open: skin patch at the hip next to the forward hand, jacket flap, hands are blocks (finger curl needs per finger gates: joint_bend with only=['hands'] and a capsule per finger from the chain points), hair spikes.
Next: A-pose rest for arms (arm chain landmarks abducted) so sleeve and torso are separate surfaces, then hand curl/spread by joint_bend, then hair clump spike shapes.

## 05:27 A-pose rest + slim proportions
naruto4 ABDUCT_DEG (env ABDUCT, default 26): arm chain abducted in the rest pose so sleeve and torso are separate surfaces; arm joints take pivots and capsules from the chain (limb direction normals). No more skin patch or flap. Proportions: global slim warp (x0.92, y0.80; env SLIM), head x1.12 with y x1.2, eyes placed by running the same warps on the eye centre, waist y x0.9. User note (msg 58545162): the figure is too fat in head, body and hair, and nothing outside the one figure (no effects). Open: hair is still a helmet cap with cone spikes, jacket is baggy, hands are blocks (wrist joint on hands made flat wedges, removed), legs short.

## 05:33 separate parts (user msg 58564580)
Jacket torso, two sleeves, collar, pants waist and two legs are now their own nodes and meshes (no blend). mesh_scene LAYER_GAP (data, metres): each part is lifted off what is under it along its own normals; part-change ink lines come from toon_render. FUSED=1 restores the old single jacket/pants; NOGAP=1 turns the lift off. Open: pants waist piece shows below the jacket hem as a flap; hair shell still wraps the face; no sculpt brush yet (next: carve/add along curve, push/pull by landmark, crease, measure).

## 05:35 sculpt brushes (core18) + head craft
core18: brush, brush_path, crease (V groove with lips), ridge, pinch, smooth_region, plane_press, measure (extent, width, angle, depth), apply_sculpt (data list). Wired into mesh_scene per object (SCULPT dict in the scene data, NOSCULPT=1 off, SCK scales all depths). Head crafted with 10 numbers-only ops: brow ridge, nose bridge, jaw crease both sides, eye socket carve, cheek plane press, chin pinch. Read: brow, nose and jaw line appear; eyes now bulge as white puffs, worse than before. Next: eye socket that holds the eye (lid ring from a carved rim), then hair clumps.

## 05:37 NEW figure, stage 1: rig of numbers + separate parts (scenes/fig_new.py)
User msg 58595006: stop patching, build a new figure. `rigs/naruto_new.json` is the design: 6.8 heads, legs 51% of height, waist 0.88 hu, shoulders 1.55 hu, skull 0.66 hu wide (smaller than the hair mass will be), arm to wrist 2 hu. `scenes/fig_new.py` builds it from the rig with human_rig fields: body (torso + arms + legs), head (rig skull + 9 facet planes + 8 sculpt moves), jacket / sleeveL / sleeveR / collar / pants as separate shells over the skin with their own trim, hands, sandals, eyes. No blend between parts.
First render `_n1_all.png` (front, 3/4): proportions read (long legs, narrow waist, small head), sleeves and collar are separate.
Bugs: a hole in the jacket chest (shell trim), black noise band at the jacket/pants seam, skin strips down the outer thighs, no hair yet, no band/plate, hands are mitts.
Next: fix the three shell bugs, add hair clumps + band + plate, then sculpt the face and set the pose.

## 05:41 NEW figure stage 2: garments as solids with their own silhouette
Shells over the skin read as slabs, so the jacket, collar, sleeves, pants waist and pant legs are now swept lofts / jointed chains with their own stations and ease (numbers in the scene, not a uniform offset). Rig v2: shoulders 1.42 hu, arms held out (A-pose landmarks), legs 51% of height, skull 0.66 hu wide. Hair: a shell over the skull (offset 0.034, cut at the brow) plus three strand layers (fat clumps 0.010 to 0.016 wide). Band and plate are separate slabs over the hair shell.
Render `_n6_all.png` (front, 3/4). Reads as a full figure now: sloped shoulders, separate sleeves, long legs, small head.
Bugs: pants waist pokes below the jacket hem as a bib/flap; hair is still a bowl; band sits over the eyes; no neck; sleeves too fat; hands are mitts; face has no features at size.
Next: pants under the jacket (shorter waist piece), band above the brow and thinner, neck length, sleeve taper, hair clumps pointing up and out, face sculpt at the new head size, then the pose spec.

## 05:50 NEW figure stage 3: head, hair, band, face
Head sized to 6.2 heads (hu 0.277 m), skull 0.84 x 0.92 hu, ears as separate ellipsoids. Hair: shell 0.018 over the skull cut above the brow, three clump layers (width 0.012 to 0.020), gradient paint. Band and plate sit on the hair shell above the brow. Face: 9 facet planes, sculpt moves (socket, nose bridge and tip, lips, mouth line), paint curves for brows, lids, mouth, whisker marks, ring paint for the iris. Eyes are placed by a ray march on the head field (`_face_x`) so they sit in the socket instead of floating.
Read `_n17_all.png`: eyes now read as eyes in sockets, brow, nose, mouth and whiskers all present.
Still wrong: hair is a wig of flat shards (needs rounder clumps and a nape), whiskers are dashes, cheeks patchy, jacket has a slot under the collar, hands are mitts, figure is a stiff stand (no pose yet).
Next: pose spec for this rig (joint_bend on the arm and leg chains from the rig landmarks), jacket waist taper, hands from limb fingers, hair clumps.

## 05:58 NEW figure stage 4: hair mass, band and plate on the skull, pants split, pose
Hair is now a dense clump mass above the band line (4 layers: mass, spikes, fringe, nape) on a thin base shell; the band and the metal plate sit on the skull under the hair, with the fringe kept off the plate by an exclude box. Pants split into legs (shell over the legs) and a seat piece (shell over the torso, hidden under the jacket) so the crotch flap is gone. Jacket is a shell over the torso plus the top of both arms, trimmed at the neck with a hole, hem at mid-thigh. Collar shortened so a neck shows. Pose spec for this rig (joint angles on the arm and leg chains from the rig landmarks, two torso joints, a slim warp). Views: fullfrontform, full34form, fullsideform, headfront, head34, headside.
Read `_cmp_new3.png` (old on top, new below, plus a head close): the new figure is cleaner and every part is separate, the head reads as Naruto (spiky mass, blue band, plate, big eyes, whiskers).
Still wrong: the jacket reads as a poncho (flat shoulder line, sleeves start below the shoulder), hair is a mop rather than spikes, hands are mitts, feet small, no visible neck, face flat.
Next: jacket with a real shoulder and a sleeve that starts at the shoulder, hands from limb fingers, feet with a sole and toe, hair spikes with a pointed tip, neck.

## 06:01 new figure, jacket/pants seam
Swapped pants_seat for a loft as wide as the legs and lowered the jacket hem (_n35, _n36). Result: the flap under the jacket is still there, only its shape changed. No gain at thumbnail size. Next: let the leg shells run up to the waist so no separate seat piece is needed; fingers; feet; neck.

## 06:11 new figure, parts that are whole
Found the cause of the waist seam and the hip flap: every part was bounded by a hand-written ball, and several balls were too small, so the jacket, pants seat, band, mouth and both hands were being cut off by the ball. `BB(field, lo, hi)` now bounds each part by the ball around its own box.
Other changes in the same pass: rig numbers (hips wide enough for the thighs, head 1.04 head units so the figure is ~6.3 heads, longer neck, brow above the eye), eyes built on the eye landmarks with a real iris and pupil, brows and mouth as thin plates on the face, hands scaled to 0.18 m and following the forearm (the pose capsule now reaches the fingers), feet as a heel-to-toe loft, one-piece pants, jacket yoke over the sleeve.
Renders: _n43.._n50. Comparison: _cmp_new5.png (old front, new front, new 3/4, new head).
Still wrong: the face is blotchy (too many facet planes), the chin is round, the hair is a spiky mass with a smooth cap and muddy roots, the hands read as paddles at full-body size, the shoulders are wide and square, the pose is stiff.

## 06:13 head from a section table
`rig_head_loft` builds the skull from a table of sections (under-jaw, chin, jaw, mouth, cheekbone, eye, brow, crown) with power 2.8, so the sides of the face are flat planes instead of a sphere with small cuts. The face reads cleanly now (the blotches are gone except around the nose). Ears smaller, neck narrower, nose bumps shallower. Renders _n51, _n52.
Still wrong: the head is wide and potato-shaped in silhouette, the face's centre is still patchy around the nose, the hair sits as a spiky crown on a smooth cap, the neck is a straight cylinder.

## 06:14 hair mass taller
Hair: 90 fat clumps standing up over the crown plus 34 long spikes (was 46 flat clumps), base cap thinner. The silhouette is a spiky crown now, but the back of the head below the band is still bare and the profile is shallow. Renders _n53.

## 06:21 step 1: target sheet and measure tool
`targets/figure_a.json` holds the proportion sheet (6.5 heads, shoulders 2.0 head widths, crotch 48.5% of height, waist 1.07, hip 1.69). `scripts/measure_figure.py` reads a render's silhouette, converts landmark heights to rows from the camera numbers, measures the width at each landmark, compares to the sheet, prints the errors and writes an overlay image. The rig was relaid to the sheet: heads 6.5 (exact), crotch 48.5% (exact), shoulder 2.01 head widths (target 2.0). Waist and hip cannot be read from the front silhouette while the arms hang against the body; they need measuring from the part meshes, which is step 2's first job.

## 06:24 step 2 (head minimum): contact checks
`scripts/check_parts.py` reads CONTACTS from the scene and checks each pair: sample the surface of part a near a point and report how far it sits under or clear of part b. 13 contacts, 12 pass; the left sleeve is 3.9 mm under the jacket against a 4.0 mm rule.
Found and fixed by the checks: the headband floated 5 mm off the forehead, the metal plate floated 6 mm above the band, the ears floated 2.4 mm off the head, the hair shell was 1.3 mm off the skull (now grown 4 mm inward), the head sat 41 mm above the neck (the neck now reaches into the jaw), and the under-jaw was a wide flat disc wider than the chin (mushroom), now tapering to the neck.
Renders _n56.._n58. Waist and hip still cannot be read from the front outline; they need the part meshes.

## 06:25 step 3 setup: head sheet and head measure
targets/head_a.json is the face layout in head units (eye line 0.45H, brow 0.64H, nose base 0.34H, mouth 0.23H, eye width 0.26W, eye gap 0.20W, jaw 0.72W, chin 0.26W, head depth 1.10H). scripts/measure_head.py reads the part meshes and prints got/want/error for each.
First reading of the current head: chin 0.449 (want 0.26, too wide), jaw 0.744 (0.72), cheek 0.936 (0.96), depth 0.932 (1.10, too shallow), eye width 0.21 (0.26, too narrow), eye height 0.21 (0.24), eye line 0.458 (0.45), eye gap 0.31 (0.20, too far apart), brow 0.665 (0.64), mouth line 0.232 (0.23), mouth width 0.179 (0.16).

## 06:37 cube to head, first proof
- `targets/anime_head.json` now carries a `brush` list as well as the section table: jaw facet and cheek
  facet (plane cuts), eye socket (cut), brow ridge, nose, chin (adds), mouth (cut), plus an `eyes` block.
- `targets/anime_hair.json` is the same kit: sections over the skull, one tilted plane cut for the fringe.
- `core20.form_solid(P, target, knobs, block)` runs block -> section table -> brush list for any target,
  so a head and a hair mass are the same code with different numbers.
- `core20.measure` now scans thin lines instead of filling a volume: same answer, 0.5 mm accurate,
  7 s for the whole solve instead of 15 s.
- `brush_stack` gained a `plane` kind (planar_cut, mirrored), so a facet is one number row.
- Scene: `scenes/cube_head.py`, STAGE=cube|head. Render: LIGHT from the face side, SPACING per part,
  SMOOTH=3 NORMAL_JUMP=1.2 to stop the band speckle.
- Result: numbers chin_w 81/86, jaw_w 142.5/142, cheek_w 186/184, temple_w 196.5/196, depth 189/190,
  height 259.5/260 mm. Still a mask, not an anime head: oval eyes with no lids, long chin, helmet hair,
  no ears, flat cheeks.

## 06:41 eyes, hair fringe, ears
- `core20.almond_opening`: a cavity through an almond hole (tall arc above, shallow below), with a
  `band` gate so the cut is a skin-deep dish and can never tunnel through the side of a form.
- `core20.part_solid`: a part from numbers (ball, box, capsule, mirrored) built as its own object, so a
  part never widens the form it sits on. An ear in the head's brush list broke cheek_w by 24 mm; as a
  part the head's numbers stay clean.
- Eye: a domed ball in the socket, painted by angle (white sclera, dark iris, highlight dot).
- Hair: three hanging `ball` masses at the front edge make a fringe instead of a straight helmet line.
- Numbers unchanged and inside tolerance: chin 81/86, jaw 142.5/142, cheek 186/184, temple 196.5/196,
  depth 189/190, height 259.5/260 mm.

## 06:42 the head numbers are the design, not a copy of the old head
- The first target's numbers were measured off the old rig, so the solver was faithful to that head, not
  to an anime skull: widest at the temple, an egg. Replaced with designed numbers: widest at the cheek
  line (z=0.13), narrowing above it to the temple and the crown, a smaller chin.
- New numbers, got / want, mm: chin 69/68, jaw 126/126, cheek 183/182, temple 168/168, depth 189/192,
  height 261/262. Every one inside 3 mm.
- Jaw facet bevel widened to 8 mm so the jaw edge is a soft plane, not a crease. Cheekbone mass added.

## 06:43 render: the band blotches were the normal smoothing, not the form
- The mottled face came from the toon normal field being smoothed over only ~8 mm, so the band edges
  wandered with the mesh. SMOOTH=12 (sigma ~20 mm) gives clean cel bands. RELAX=8 keeps the surface smooth.
- Eye moved back to x=-0.091 so the ball sits inside the socket instead of proud of it; upper lid fold added.
- Hair got 10 mm more depth at z=0.15-0.20 for volume behind the skull.
- Render command that works:
  LIGHT=-0.55,-0.45,0.75 STAGE=head TOON=1 UP=2 SS=2 RELAX=8 SMOOTH=12 \
    python3 scripts/mesh_scene.py scenes/cube_head.py /downloads/_cb_head front,three4,side

## 06:51 a nose and an ear are now targets of their own
- `form_solid` accepts a `blend` list: a feature built from its own target file, blended onto the base
  with a blend radius. The feature keeps its own section table and its own brush list.
- `targets/anime_nose.json`: sections from the base (z=0.088) up the bridge (z=0.168), a nostril cavity
  under each wing, a crease under the tip. Blended on with k=0.010. The nose is one continuous form now,
  not three lumps: bridge, tip, base, two nostril hollows.
- `targets/anime_ear.json`: a disc lofted outward along y, a concha bowl cut into its outer face so the
  leftover edge is the helix, a lobe added at the bottom. Blended on with k=0.006.
- `section_field` takes an `axis`, so a loft can run along any axis (the ear runs along y).
- `measure` 'at' probes a local ball and returns the surface extreme: depth numbers per feature.
  A measure with no `want` is a watch: printed, not solved for. Watches now:
  nose tip -106, bridge -99.7, socket floor -74, brow -102, cheekbone -72.7, chin -54.3 mm,
  ear out 97.7 mm.
- Solved numbers unchanged: chin 69.7/68, jaw 126/126, cheek 184.5/182, temple 168/168, depth 192/192,
  height 261/262.
- The smooth (non-toon) render is the honest judge of form: toon bands were hiding how lumpy the nose was.

## 06:52 two new brushes: along a curve, and around a ring
- `curve_brush`: raise a ridge or cut a groove along a polyline, with a width, a height and a falloff.
  One op for a nose bridge, a nasolabial line, a brow, a lip line, a seam.
- `ring_brush`: a raised or cut ring around a point in a plane. A helix rim, a lip edge, an eyelid.
- `poly_dist`: distance to a polyline, the basis of every curve-shaped op.
- Mirrored ops now mirror `pts` as well as `at` and `normal`.
- Used on the head: brow ridge over each eye, nasolabial groove, lip line groove, upper and lower lip
  ridges. On the ear: a helix rim ring around the concha. The ear reads as a rim with a bowl now.
- Numbers still pass: chin 68.2/68, jaw 124.5/126, cheek 186.7/182, temple 168/168, depth 192.7/192,
  height 261/262.

## 06:53 hollow by subtraction, and the same kit on a cup
- `form_solid` accepts a `subtract` list: another target's volume is removed. That is the hollow the kit
  was missing. A cup is now outer sections minus inner sections, wall 4 mm, in `targets/cup.json` +
  `targets/cup_inner.json`, scene `scenes/cup.py`. Same code path as the head, different numbers.
- Section power now defaults to the target's own `power`, so a round form is round without repeating it
  on every station.

## 06:54 lips as a feature target
- `targets/anime_lips.json`: five cross-sections from the bottom of the lower lip to the top of the upper
  lip, with the lip line cut as a curve groove. Blended on with k=0.004. The lips are two volumes with a
  groove between them now, not two 2 mm ridges.
- Head numbers unchanged: chin 68.2/68, jaw 124.5/126, cheek 186.7/182, temple 168/168, depth 192.7/192,
  height 261/262.

## 06:55 a hand from a block, same kit
- `form_solid` blend entries can now be a `part` (a capsule, ball, box) as well as another target, so a
  finger is one line of numbers blended onto a palm.
- `targets/hand.json`: palm from four cross-sections, four fingers and a thumb as tapered capsules.
  `scenes/hand.py` builds it from a plain block. 35k verts, extract 0.4 s.
- Hand numbers: palm 52/52 at z=0.060, knuckle 69.3/75, palm depth 41.5/42, length 189.5/190.
- Lesson: a width measure is only as good as what sits at that height. palm_w read 94.9 mm until the
  thumb was out of the band, because the thumb was inside it. A measure needs a clear band, not just a height.
- Cup numbers: height 95.2/100, rim 88.2/90, base 81.6/82.

## 06:56 eyelids as curve ridges, and an eye close-up view
- The old upper lid was a flat `add` pad; it read as a bump, not a fold. Replaced with two `curve`
  ridges: one along the top arc of the eye opening (7 mm wide, 4.5 mm high), one soft under the
  lower edge (2.5 mm). The opening is 30 x 18 mm now.
- New view `eye` on the head scene, so a lid can be judged at 15 deg fov instead of in a full face.
- Still wrong: the eye opening is a dark almond with no lid thickness at its edge, so it reads as a
  painted hole rather than an eye set behind lids.

## 06:59 a shoe from a block, and sections that name their own axes
- `section_field` now places each section's halves on the loft's free axes by the body's own axis, so
  a table written as w (across y), d (across x) and h (across z) works whether the body is swept up z
  or along x. Before this, a body lofted along x read `w` as its height and came out 94 mm wide at the heel.
- `measure` takes a `window` box: a width is now measured inside a length band, not across the whole
  body. That is what made heel width readable at all.
- `targets/shoe.json` + `scenes/shoe.py`: seven sections from heel to toe, a sole slab blended on, the
  bottom flattened by a gated plane (normal flipped: the first plane cut removed the whole upper),
  a welt groove, an ankle opening with a padded collar, three lace ridges. `scripts/kit_measure.py`
  measures any target file with no scene.
- Numbers: length 275/285, ball 109/104, heel 65.8/64, sole 108.5/108, height 96.3/96, collar 95/96.
- Honest: it reads as a crude boot at thumbnail size. The vamp is a loaf, the laces read as ribs, the
  collar hole is small. Third subject from the same kit (after hand and cup), not a finished shoe.

## 07:03 landmarks as ratios, and features placed by them
- `targets/anime_head.json` carries a `proportions` block: chin, head height, and every landmark as a
  ratio of head height above the chin. Read off the anime portrait with a 5% grid
  (`scripts/grid_overlay.py`), ear span from the structural read of the realistic head.
- `scripts/fit_features.py` places a feature between two of those landmarks and scales it to a width:
  the nose base and bridge, the mouth line and lip height, the mouth width. It normalises a section
  table to (t, cu, cv, hu, hv) first, so the same code works whichever axis a body runs along.
- `section_field` now reads that explicit form: a section names its position, its two offsets and its
  two half-sizes, instead of w/d being reinterpreted by axis. The shoe and the hand still measure the same.
- `scripts/landmarks.py` prints the landmark table of the built features against the ratios. Now:
  eye line 0.49/0.49, nose base 0.29/0.29, mouth line 0.182/0.18, nostril width 0.138/0.14,
  mouth width 0.19/0.20, ear top 0.565/0.55, ear bottom 0.276/0.29.
- The ear is rebuilt from those two heights: 68 mm tall instead of 41, so its bottom reaches the nose
  base. Before it was half size and sat up at the eye line.
- Eyes pulled back into the socket (x -0.086, 34 x 28 mm ball) so the ball stops bulging through the
  opening.
- Honest, from the smooth render: the face is still a flat plate. No brow ridge break, no flat cheek
  under the cheekbone, no jaw corner, and the eye opening is a 60 x 36 mm oval with no lid thickness.
  Those are the structural numbers the realistic head has to supply.

## 07:06 the solver is nine times faster
- `measure` collected every probe of every measure and evaluates the field once per call. Same numbers
  (checked on head, hand, cup, shoe), one build instead of seven.
- `solve` now searches on a coarse grid (7 lines, 201 samples) and prints the final table at full
  resolution (13 lines, 401). A seven-round solve of the head went from 35 s to 3.9 s; a three-view
  head render went from 49 s to 14 s.
- Tried and reverted: pushing the nose 10 mm forward at the base. It put needle spikes on the nose and
  the profile barely changed, so the number is not the fix; the blend is.

## 07:08 needles on the nose, and why the profile stays flat
- `despike: 0.0015` on the head: the needle artifacts around the nostrils and the eye corners are gone.
  They were not geometry, they were thin slivers left where a blended feature meets the base at a
  shallow angle.
- Pushing the nose 10 mm forward was tried a second time with the despike on: the needles come back as
  torn edges, and the profile barely moves. So the flat profile is not a number that is too small, it
  is the blend: two solids meeting at a shallow angle leave a crease, and the head has no brow or cheek
  plane to measure the nose against yet.

## 07:09 four features as their own facet files
- A target can now be `facets` only: a file of brush ops with numbers and no solid, welded on after the
  host's own brush. That is how a brow ridge, a cheek plane, a jaw corner and a lid stop being head
  code and become reusable features.
- `targets/anime_brow.json`: ridge over each eye 4.5 mm high and 12 mm wide, a 3 mm groove under it for
  the shadow line, a dip at the glabella.
- `targets/anime_cheek.json`: a plane facet at normal (-0.60, 0.79, -0.12) through the cheek, plus a
  groove along the edge where it meets the face.
- `targets/anime_jaw.json`: a plane facet on the jaw side plus a ridge from the ear down to the chin.
- `targets/anime_eye_lid.json`: a 3.5 mm ring of thickness around the opening, an upper fold, a lower
  edge and a crease above.
- `form_solid` also lets a blended feature defer its brush (`defer_brush`), so a nostril or a lip line
  is cut into the host surface instead of into a separate blob. Wired for the nose; no visible change
  yet on this head.
- Numbers after the round: chin 75/68, jaw 129.7/126, cheek 198/182, temple 171/168, depth 204/192,
  height 261/262. Depth is 12 mm over because the brow ridge adds to the front of the block.
- Visible: the brow now has a ridge line with a shadow under it, the jaw has a line, and the eyes read
  as eyes with a rim of thickness instead of holes. Honest: the cheek plane is barely visible, the lips
  still read as two tubes, and the face is still a mask.

## 07:10 switching the head to carve-first: the base mass
- The weld path is what makes the slab. Every feature so far is a solid unioned onto a lofted face
  plate, so nothing has a socket, a step or a socket wall: a brow ridge sits on the plate instead of
  breaking it, and the nose has nothing to sit against. The mass itself has to carry the regions.
- `targets/skull.json`: the base mass as three regions with numbers. A cranium ball above the brow, a
  face block from the chin to the brow (the old section table), a jaw wedge on each side from the jaw
  corner to the chin, and a step-back plane so the forehead recedes above the brow.
- `scenes/skull.py` builds it from a block with no features and no welds, so the mass can be judged
  alone. First render: the cranium and the face block read as two masses, the brow step is visible in
  three-quarter, but the jaw capsules stick out as a horn on one side and the eye balls are still in
  the scene. Both are next.
- The jaw horn was a kit bug: `part_solid` mirrored a capsule's `at` but not its `to`, so the mirrored
  copy pointed the wrong way. Fixed; the skull is symmetric now and the jaw wedges run to the chin.

## 07:14 carve-first: the features go into the mass
- `targets/face_carve.json` is a facets-only file: the nose sides as two 14 mm grooves, an under-nose
  cut, a nostril at each wing, the eye sockets as almond dishes with a rim, the mouth line and the
  mentolabial groove. `targets/anime_brow_step.json` carries the forehead step.
- The mass needed a nose to carve around, so the skull now has a nasal ridge as part of the mass (a
  wedge from the brow down to the tip), not a welded feature. Carving alone can only remove, so the
  nose has to be in the mass and the grooves are what make it read.
- Numbers: chin 85.5/68, jaw 130.5/126, cheek 183/182, temple 168/168, depth 189/192, height 261/262.
- Profile: nose tip -0.1092, brow -0.098, so the nose now stands 11 mm in front of the brow. On the old
  welded head the same probes read nose -0.081 against brow -0.094: 13 mm behind. The profile has a
  nose now, and it is a measured change, not an impression.
- Honest: the cranium overhangs the back of the skull, the chin comes to a point, the face is a wedge
  in three-quarter, and there are no ears, hair or lids in this scene yet.
- Ear and lids onto the carved mass: the ear is a blend of its own target (it adds mass, it is a part),
  the lid is `targets/anime_eye_lid.json` as a facet, so the sockets now have a rim of thickness.
  Jaw capsule tips moved apart so they stop crossing at the chin.
- Numbers: chin 88.5/68, jaw 130.5/126, cheek 198/182, temple 168/168, depth 198.7/192, height 261/262.
  Cheek is wide because the ear now counts in the cheek band.
- The toon render on this scene is broken: the face paints in mauve blotches because the scene's colour
  rules were cleared when the eye object went away. Smooth render is the judge until that is fixed.
- Cheek plane and jaw corner are now facets on the carved mass too, and the hair is back in the skull
  scene, so the three views read as a head with hair rather than a skull.
- A target can carry its solved knobs (`"knobs"` in the target file); the scene and `kit_measure` read
  them, so a solve is no longer thrown away.
- The chin number was measuring the jaw: chin_w was read at z = 0.02H, which on this mass is inside the
  jaw band. Measured at the chin (z = 0.004, band 0.003) it reads 67.5/68.
- Skull numbers with its knobs: chin 70.5/68, jaw 136.5/126, cheek 192.8/182, temple 168/168,
  depth 200/192, height 261/262. Jaw and cheek stay over because the ear and the jaw capsules add width
  that a section knob cannot take away.
- Eye round: the socket got deeper (amount 0.020, band 0.022, rim 0.005 x 0.003) and the lid taller
  (0.005 thick, 0.006 wide). The ball now sits inside a rim instead of on a plate.
- Honest: the lid is still lumpy, the ball still reads as a dark oval rather than an eye, and the eye
  close-up view is too tight to judge.
- The hair was hand-typed and wrong by 4 cm a side: at the temple it was 233 mm wide against a 168 mm
  skull, and 263 mm deep against a 200 mm head. That was the mushroom in every view.
- New tool `scripts/fit_shell.py`: a shell target is built from the form's own measured cross-sections
  plus a margin, so a hair mass, a cap, a sleeve or a skin sits on the thing under it. Above the form's
  crown it keeps the template's own taper instead of guessing.
- Hair as a shell of the skull at 18 mm: 205.5 mm wide and 200.3 mm deep at z = 0.2, against 232.9 and
  263.5 before. The numbers are the skull's plus the margin, by construction.
- The fringe plane was grazing the crown and leaving a slit of skull showing through it; the plane now
  carries a gate at the face front, so it can only cut where the fringe is.
- The toon palette was never broken, the shadow bands were: the renderer's default tints are cool
  (0.62, 0.52, 0.66) and multiply cream skin into mauve. Toon parameters can now come from the scene as
  numbers (`TOON_KW`); the skull scene uses warm tints (0.74, 0.62, 0.58) and the face paints as skin.
- Still wrong: the face is a flat mask, the chin comes to a point, the eyes are white slits with no ball
  in the toon, the hair is a smooth cap with a scalloped edge and no locks, and there is no neck.
- The face was a wedge because the section table tapered the front from -0.096 at the brow to -0.030 at
  the chin: 66 mm of slope in one straight line, which is a mask, not a profile. Each section now carries
  a front and a back, so the lower face stands forward (chin front -0.078, mouth -0.085, brow -0.096) and
  only the back of the jaw comes in toward the ear. The chin came forward 45 mm.
- `fit_shell` now dilates the form instead of adding a margin to its width: each cross-section is the set
  of points within the margin of the form at that height. A margin added horizontally closes a sphere
  into a cone; dilation keeps it round. Heights are also walked over the crown, which was what made the
  first shell a truncated cone with a flat top.
- The eye assembly was 60 x 36 mm, which is a hole the size of the face. Opening 31 x 17 mm, ball 24 mm,
  lid ring and folds scaled to match. In the front view the eyes now read as eyes instead of white slits.
- Still wrong: the socket rim is lumpy and the ball is a flat white oval with a hard edge, the mouth and
  brows do not read at all at thumbnail size, the hair has no locks, there is no neck.
- Paint is what makes a face read at full size. Three colour rules, all numbers: the eye as rings on its own
  object (pupil, iris, sclera), the brows as painted decal curves, the mouth line as a painted curve. The
  decal curves need proj_dir -x: with +x the facing test rejects every vertex on the front of the face.
- The toon renderer now carries two normal fields: `smooth` (10) for the colour bands, so a band edge follows
  the big form, and `line_smooth` (0.5) for the ink, so a lip line or a lid crease still draws. One field
  cannot do both: blurring hard enough to kill the blotches also erased every feature line. Inner ink is also
  bridged over one-pixel gaps, so a crease draws as a line instead of dashes.
- `snap` on a brush op: the op is placed on the mass under it (surface_x finds the surface along x at the
  op's (y, z)) instead of at a hand-typed depth. The mouth and mentolabial grooves were 20 mm inside the face
  because they were typed for the old receded front. form_solid was restructured so a facet can see the mass.
- Photo measured (image-6923b220.jpg, 20 px grid, three-quarter): chin 628, brow 255, eye line 306, bridge 292,
  nose base 437, mouth 515, ear top 280, ear bottom 425, crown 25, H 603 px. Ratios written into
  targets/anime_head.json under `photo`, with `landmarks` set to them and the old values kept as
  `landmarks_anime`.
- Off by, at H = 261 mm: brow +17.9, eye line +11.5, bridge +14.9, nose base +7.0, mouth line +1.9, lip
  height +2.5, ear top +7.1, ear bottom +12.2, mouth width +8.4, nostril width -1.9 mm. Everything in the
  upper face sits too low in our head; the ear is too low and too tall.
- Built to those numbers: eye assembly and brow moved up 13.9 mm and 11 mm, mouth widened from 52 to 60.5 mm
  and moved up 2.6 mm. Lips and brow ridge scaled to the photo's volume.
- Still wrong: the brows sit right under the fringe and merge with it, the mouth line is a straight slit with
  no lip shape, and the face is still a flat plate in three-quarter.
- Clay, the add side of the kit (`core/core21.py`): `clay_lumps` places a lump of material where the surface
  under it is (the station is (y, z), the x is found on the mass), stands it proud by `out`, and joins it with
  a blend radius `k` so there is no seam. `resolve_lumps` finds those positions once, so the SDF does not
  search on every evaluation. `clay_pass` runs lumps and carve brush ops in one pass on the same mass.
- Also there: `capsule` (a tapered rod, which is a lump, a coil, a strand), `coil_path` (a helix: what a
  rolled coil of clay is, fed to the mesh `brush_path`), `drag_path` (a drag is a straight path), and
  `surface_normal`. The mesh side already had push, pull, pinch, smooth, crease, ridge and press in core18.
- First proof on the head: the nose is now a lump of clay on the carved face rather than only a carved ridge.
  targets/clay_face.json holds it: one lump at the bridge station, 22 x 24 x 42 mm, 4 mm proud, 12 mm blend.
  In the side view the nose stands out of the face; in the front it has a wing and a nostril.
- Non-head proof of the clay: the cup's handle is a coil of 11 tapered capsules rolled along an 85 degree arc
  of 30 mm radius, each 5.8 mm thick, joined to the wall with a 5 mm blend. No seam where it meets the cup.
- Two things the proofs caught: a lump outside the form's own extraction box is silently clipped (the handle
  lost its middle until the box was widened), and the decal paint only draws on vertices whose normal faces
  the projection, so a line on the face needs proj_dir -x.
- Hair is out of every head render: it was still being built as its own object in the scene.
- The nose lump is now sized from the photo rather than by eye: 28 mm wide under the 34.6 mm wings,
  36 mm of the 62.8 mm bridge-to-base length, tip 10 mm proud (was 24 x 42 mm, 15 mm proud).
- A smoothing stroke on the meshed face broke the toon: the ink pass reads a normal field, and moving
  vertices leaves that field noisy, so the whole face speckles black. Push, pull, smooth and pinch are
  therefore not proved yet - the deformers must rebuild the normal field after they move the surface.
- Strokes now run on the field, not on the finished mesh. A mesh stroke moves vertices away from the
  surface the normals came from, so the ink pass sees a noisy normal field and dots the whole part.
  core18.apply_sculpt still works, and mesh_scene rebuilds the normal field at the moved positions, but
  the clean answer is core21.clay_pass: the brush changes the shape, the shape is re-extracted, the
  normals come from the same surface. targets/clay_face.json now carries the brush ops (add / cut /
  cut-crease) and scenes/skull.py runs clay_pass, so the toon stays clean with strokes in.
- The push stroke first sat over the eye socket and cut in front of the eyeball, which showed as a white
  hole in the cheek. Moved it down to the wing, clear of the eye.
- Nose: the lump and the pull stroke were counting twice, so the tip stood 21.2 mm proud of the bridge.
  Lump halved (3 mm forward, 2 mm out) and the stroke cut to 2 mm: tip is now 16.0 mm proud, measured
  off the extracted mesh (tip -118.1 mm, bridge -102.1 mm). Target for a male nose is about 12 mm.
- Lips and brow as strokes: upper lip add 3.5 mm, lower lip add 4.5 mm, mouth line cut 3.5 mm, brow ridge
  add 4 mm. Measured off the mesh: lower lip plane -92.5 mm, brow plane -95.3 mm, bridge -102.1 mm, so
  the brow sits behind the bridge as it should. In the render the lips barely read: the mouth area is a
  flat plate and the painted line still carries the mouth.
- Mouth, tried both ways at close range. A crease in the form plus the paint: the paint is what makes the
  mouth read, and the crease is ragged at the edges because the groove is 4.5 mm wide against a 1.2 mm
  extraction. The crease alone with the paint off: the mouth almost disappears, so the paint carries it.
  Kept the paint. The white slivers at both corners are the groove breaking through the wall at the ends
  of the mouth, not the corner cut (setting that to zero did not remove them); the groove needs a floor.
- New approach, approved by the user: one clay mass for the whole face, built in big-to-small passes
  (big: skull, face block, jaw, cheek volumes, nose flowing from the brow; mid: sockets, cheekbone
  planes, mouth barrel, chin, wings; small: lips, lids, creases, nostrils). One sheet per pass:
  our front, three-quarter and profile over the real head with its measured landmarks marked.
  scripts/pass_sheet.py builds that sheet. _pass1.png is the baseline before pass 1.
- Pass 1, first attempt, regressed and is gated off (BIGPASS=1 to turn it on). Three faults, all real:
  the capsule that was meant to be the nose mass starts inside the brow mass, so its blend shows as a
  ring on the forehead; the two cheek lumps thin the wall in front of the eyeball, so the white eye shows
  through as a slit on each cheek; and the nose mass sits at the eye line instead of the nose base.
  The head stays at the known state (fe8092a baseline) until pass 1 beats it on the sheet.
- A cut needs a floor. `floor` in clay_pass keeps a wall of at least that thickness by unioning the stroked
  field with the pre-stroke mass grown in by the floor: d = min(d, mass + floor). At 4 mm it closed the
  hole at the nose bridge and the notch under the mouth. Two slits are still open, one on each cheek and
  one at the chin; boundary-edge count on the extracted form is in the log line above this one.
- The white slits on the cheeks and the chin are folds, not holes: the extracted form has 0 boundary
  edges, so it is closed, and rendering at 1.2 mm spacing leaves them unchanged. The surface doubles back
  on itself where a lump and a cut meet, and the renderer shows the background through the fold. So the
  fix is overlap, not the floor: less cut where the lump sits, or a wider blend.
- Folds tracked down: they come from a cut whose walls meet a lump, not from thickness. Removing the wing
  cut and the wing crease from targets/clay_face.json cleared every slit on the cheeks; the mouth line,
  lips, philtrum and brow ridge stayed. The chin lump in pass 1 folds the same way at the chin, so pass 1
  stays off until each lump's overlap is checked. The clean head (_pass_clean.png) is the baseline now.
- Pass 1 attempt 4, first clean one. Chin mass moved to z 0.004 and kept clear of the mouth crease; the
  folds are gone. Measured off the mesh: jaw width 113.5 mm, cheek width 212.7 mm, nose tip at z 86.2 mm
  (photo nose base row is 84.7, so 1.5 mm out), chin bottom at z -7.6 mm (photo chin row is 0.0020, so
  10 mm too low). The jaw narrowing over-corrected: the photo jaw is 138 mm at H = 261 mm and ours is
  113.5 mm, 24 mm narrow.
- Tuning pass 1 against the width numbers failed twice, and both failures are calibration facts worth keeping:
  a dome `cut` with amount 14.5 mm only moved the silhouette 6.4 mm (the falloff eats about 60%), and a
  gated `plane` cut at y 92 mm did not bite at all, so its gate/offset combination is wrong. A dome `add`
  of 12 mm a side on the jaw widened it from 113.5 to 161.2 mm, about twice what was asked. Reverted
  targets/face_pass_big.json to the clean pass-1 state (commit 2348c8d) rather than leave a worse head.

## Silhouette gate (general), and a disagreement it exposed
- `scripts/silhouette.py`: parallel rays on a millimetre grid, so a row of the mask is a height and
  its span is a real width. Any scene that defines `VIEWS` and `SIL` (target widths per height) can
  be gated. Checked on a known sphere of r 100 mm at z 100: width 202 at the equator (200), 174 at
  z 50 (173.2), height 202 (200). Within the 1 mm pixel pitch, so the projection and the row mapping
  are right.
- Head, front, from the field: height 269 mm; eye line 187 (target 184), cheek 193 (184), jaw 108
  (138). Masks written for front, side, three4 and back.
- It disagrees with the slab measure in `scripts/calib_ops.py` on the same field (212.8 / 211.2 /
  113.6). One of the two paths is wrong and it is not yet known which, so the gate's numbers are not
  trusted for the head yet. Next: rasterise the extracted mesh and compare the three.
- The head field is truncated 60 mm inside the mass (probes inside return the clamp, not a
  distance), so a single-point SDF probe says nothing about depth.
- `scenes/skull.py` defaults `STAGE` to `cube` (a block); anything importing the scene for a
  measurement must set `STAGE=skull`.
- Added a `back` view to the skull scene.

## The head was lopsided by 28 mm, and the width numbers we have been quoting were wrong
- The measured width was taken as twice the widest half width. The head is not centred in y, so that
  doubled the wide side: "face 213 mm at the eye line" was a 194 mm head, and 106 of it was one ear.
- Cause of the lopsidedness: the ear is a blended target feature and blending a target did not support
  a mirror, so the head had one ear. `core20.form_solid` now takes `mirror` on a blended target and
  places the same feature on the other side; the ear blend entry in `targets/skull.json` uses it.
- The ear was also a flap standing 14 mm off the skull, which added 28 mm to the head width and read as
  a handle. It is smaller now and sits inside the measured skull width, so it is a shape on the side of
  the head and not something that changes the silhouette.
- `scripts/calib_ops.py` now reports the full width (max minus min), not twice the half.
- With those fixed, the front silhouette is 188 mm at the eye line (target 184), 182 at the cheek (184)
  and 104 at the photo's low jaw row (138). Symmetric, centre 0.0 at every row.
- The 138 mm row is the beard in the photo, not the skull: solving for it squares the jaw into a box
  (tried, rendered, worse). It stays in the target table as a watch, reported and not solved for. The
  jaw profile is now monotonic: 72 at the chin, 84, 100, 110 at the mouth, 150, 176, 188 at the temple.

Still wrong on the front: the face is flat (no cheek plane, no chin mass), the nose reads as two dots,
the mouth is a faint line, the ears read as tabs at the jaw line, and there is a notch where the ear
meets the jaw corner.

## A brush amount is a distance now, for one kind of op
- Added `offset` to `core20.brush_stack`: a smooth region that sinks (positive) or rises (negative),
  fading to nothing at its rim, so there is no crease at the edge. Its amount is scaled by the field's
  gradient at the op centre (`grad_mag`, six probes, once per op), because adding `a` to a field moves
  the surface by a/|grad| and our fields are not true distance fields.
- Measured: raise asked 3 / 6 / 12 mm moves the surface 3.5 / 7.1 / 13.1 mm. The dome add moves twice
  what it is asked for at every amount, and a dome cut does not move the surface at all: it punches a
  slab. So the offset is the only op of the three that can be tuned by arithmetic.
- A sink of 12 mm into the temple wall broke through and the probe found the far surface; a sink is
  bounded by the wall it sits in, and `clay_pass` `floor` is what keeps a pass from cutting through.
- Found: an op placed at a (y, z) station outside the silhouette has no surface to snap to, so it does
  nothing and says nothing. Two of the earlier cut measurements were this, not a calibration result.

## First big-form pass with the offset op: some form appears, and the shading turns patchy
- Four offsets on the one mass: cheek plane 10 mm forward, cheek hollow 7 mm in, chin mass 12 mm
  forward, brow plane 6 mm forward. Each placed at a station inside the silhouette and snapped to the
  surface, each amount in millimetres through the gradient-scaled offset.
- Visible: a cheek plane now reads on each side, a shallow brow shelf, and a little chin. The front
  silhouette does not change (these push forward, not sideways): 188 at the eye line, 182 at the cheek.
- It also looks worse in one way: the shading breaks into hard-edged patches. With one band edge at
  0.25 and a 10 mm bump on a 200 mm face, the slope crosses the threshold in blotches instead of
  grading, so the cheek reads as a stain rather than a plane. That is the renderer, not the shape.

## Band structure: three edges is worse, heavy blur is clean but flat
- Three band edges with a light blur turned the whole face into mottling: every small bump became a
  patch. Clearly worse, backed out.
- One band edge with the band normal field blurred hard (smooth 16) is clean, but the cheek plane no
  longer reads at all: the blur removes the noise and the form together.
- So the band field cannot carry a 10 mm plane on a 200 mm face. Either the form has to be bigger than
  the blur, or the band field has to come from something smoother than the surface normal. That is the
  next renderer job, and it is what stops the face reading as a face at this size.

## Bigger form does not fix the flat read; the surface has small-scale noise
- Cheek plane at 20 mm and chin at 18 mm, same bands: still barely reads, and the surface shows ink
  specks near the mouth and under the eye. So the problem is not the size of the form.
- The surface carries bumps at a few millimetres. One band edge over a blurred normal hides them by
  hiding everything; graded bands show them as mottling. Fix the surface first (relaxation and the
  field's own smoothness), then grade the bands.
- `HFORM` in the skull scene sets the extraction cell, so an iteration pass can mesh at 2 mm instead of
  1.2 mm and still be worth looking at.
- Amounts backed out to the 10 / 7 / 12 / 6 mm set.

## The nose reads as a mass again, as a lump and not an offset
- The nose built from offsets on the flat plane came out as a thin blade in the three-quarter view:
  raised patches on a flat face make a fin, not a volume. Backed out.
- Put back as one lump: a tapered capsule from the brow to the tip, 11 mm thick at the bridge, 19 mm at
  the tip, 12 mm proud, 62.8 mm long, blended in with a 20 mm seam. It reads as a nose in the
  three-quarter view now, with its own shadow edge down one side.
- So the kit has two ways to add form and they do different jobs: a lump is a volume joined to the mass
  (a nose, a lip, a cheekbone), an offset moves the surface of the mass (a plane, a hollow, a crease).

## Mouth as lumps: a little mass, the ink line still breaks into dashes
- Three lumps across the mouth line: a barrel roll 10.5 mm radius, an upper lip roll 6.2 mm, a lower
  lip roll 7.2 mm, each blended in with a 8-12 mm seam, sitting on the mass.
- The three-quarter view now shows a lip shape under the nose with its own shadow. Small gain, and the
  mouth line still reads as broken dashes rather than one crease.
- The mouth close-up view is unusable for judging: at that crop the band edge cuts across the mouth and
  the surface blotches, so the judgement is from the three-quarter view.

## Eye socket: a hollow and two lid rolls; the eye still reads as a blob
- Socket sunk 6 mm round the eye, upper lid roll 4.2 mm radius, lower lid 3.4 mm, both blended.
- The lids now show as a rim around the eye, which is a small gain. The eye itself is still a dark blob
  with a heavy ink outline, so the eye is the next problem, not the socket.

## The eye is an opening now, not a ball
- The eye object was pushed back behind the face (x -0.074 instead of -0.080) and flattened in depth, so
  the face covers it instead of the ball poking out of the socket.
- An almond slot is cut into the mass at the eye (16 mm by 7.5 mm half sizes, 6 mm deep, 4 mm bevel,
  up 1.0 / down 0.55), so the opening is an eye shape.
- The two lid lumps were replaced by one raised ring round the opening: two capsules read as two blobs
  like a cartoon eye, a ring reads as a lid.
- Now visible: an almond opening with a rim round it. Still wrong: the opening's edge and the brow's
  lower edge are ragged, and the eye inside shows a burst of dark spikes.

## Crown fixed, ear still a tab
- The crown was lumpy because the cranium ball (180 mm wide at z 192) met the section table (which ends
  at z 150) with a waist at z 170 and a bulge at z 190. The ball is now 156 mm wide, lower and taller,
  so the widths above the eye line run 172, 154, 154, 144, 120, 74 with no bulge. That is a gain.
- The ear is still a tab in the three-quarter. Moving it inside the silhouette does not help: from a
  three-quarter view the side of the head is the ear, so the ear is the outline by definition, and it
  reads as a tab because its bowl, lobe and rim do not read at all. Those ops exist in the ear target;
  they are the next job on the ear.
- The ear close-up camera was aimed at where the ear used to be, so it showed empty skin; retargeted.

## Soft clay render, and the ear made proud of the skull
- The two-band ink render hides form and the flat dark one made it unreadable, so the renderer now has a
  third mode, general for any mesh cloud: `core16.soft_render`. Hemisphere ambient plus a wrapped key and
  a weak fill, so the surface turns gradually; creases darkened from the depth buffer instead of inked;
  optional thin contour at a set strength, off by default. Numbers live in `CLAY_KW` in the scene
  (wrap, ambient, key, fill, sky, ground, ao, ao_scale, rim, ink, paint_mix, bg).
- The old toon render is untouched and still runs with `TOON=1`; `CLAY=1` is the new path in
  `scripts/mesh_scene.py`. A `paint_mix` number shows the paint at partial strength, so brows do not
  come out as black slabs in a clay view.
- `scripts/pass_sheet.py` now trims each render to what was drawn before it lays out the sheet, so the
  head fills its frame instead of sitting in a field of background.
- The ear was invisible because it sat inside the skull: its sweep stations were at y 0.070-0.082 while
  the head's own half width at the ear's height is 80-86 mm. Stations moved to 0.078 / 0.086 / 0.090 /
  0.084 and the three brush ops to y 0.088 / 0.082 / 0.086, so the ear now stands 2-4 mm proud.
- What the clay render shows plainly: cheek plane and jaw read, ear reads as an ear in the side view.
  Still wrong: brows too heavy, eyes read as dark hollows with no lid form, the mouth is a wide slot with
  lumpy lips and sits low, cheek/jaw corner has a step blob, nose is a long wedge with a hard ridge and
  no nostrils, and the profile is the weakest view (ball skull, flat back, weak chin).

## Mesh viewer: one self-contained HTML page
- `scripts/export_viewer.py` writes one HTML page from any set of meshes: geometry packed in as base64
  (positions quantised to int16 against half the model, indices as uint16 or uint32), plain WebGL with
  its own shader, no external loads at all. Drag rotates, wheel or pinch zooms, one finger drag on touch.
- Lighting is the clay set as shader uniforms: hemisphere ambient, wrapped key, weak fill, thin rim, key
  fixed to the viewer so form reads while it turns. Background matches the clay sheet.
- The camera fits the model to the window on both axes, so a phone aspect is not cropped. Checked at
  900x1100 and 390x844 in headless Chrome; the 61k-vertex head makes a 2.65 MB page.
- Two bugs found and fixed on the way: WebGL1 needs the OES_element_index_uint extension before a
  32-bit index buffer draws (without it the whole part silently does not draw), and the camera has to be
  fitted to the aspect, not to a fixed distance.
- Also this run: the first profile attempt (new section stations above the brow) made the crown a boxy
  flat-topped slab with a hard brim, so `targets/skull.json` was reverted to its state at d36532e. The
  profile has to be shaped with the blend parts, not with more sections.
- Tool audit for the parent: shape tools are general (offset brush, almond opening, part solid, curve and
  ring brushes, snap, clay pass, soft render, sculpt, mesh ops, loft, facet). Still subject-bound in code:
  scripts/calib_ops.py and calib_offset.py (hardcoded scene path and stations), mesh_scene.py (leftover
  jacket/pants/sandals plumbing), pass_sheet.py (hardcoded target path), and core10.eye()/mouth() which
  are named by body part and unused by the head.

## Audit fixes: no subject paths or body names left in the tools
- `scripts/calib_offset.py` and `scripts/calib_ops.py` take the scene path as the first argument and the
  probe stations as `z0:z1:label` after it; the stage comes from the scene or the environment. Nothing
  in them names this head any more.
- `scripts/mesh_scene.py` no longer knows any object: the per-object cell sizes, the drape objects and
  the ground object come from the scene as `CELL`, `DRAPE_OBJECTS`, `GROUND_NAME`. The seven figure
  scenes that used the old built-in table now carry those numbers themselves.
- `scripts/pass_sheet.py` takes `--target PATH`, and the landmark rows and columns it draws on the photo
  are the target's own `photo.sheet_rows` / `photo.sheet_cols`.
- `core10.eye()` is now `ball_with_lid()`, `core10.mouth()` is now `slot_with_lip()`; the one scene that
  called them (`scenes/naruto2.py`) is updated. They were the only body-named tools in the library.
- Checked after the moves: the head rebuilds to the same numbers (chin 72/68, jaw 136.5/126, cheek
  184.5/182, temple 148.5/168, depth 191.2/192, height 259.5/262), solver error 0.02417, and a clay
  render still comes out.

## Universality exam: a tree, a tower, a bicycle, from scene files only
No tool was edited, added or renamed for these; each is a scene file of numbers, rendered with the clay
path. Purpose: find out whether the toolbox is general or whether it was tuned to a head.

- `scenes/tree.py`: `taper_capsule` trunk and limbs, `smooth_union` blending, `ellipsoid` crown. Reads as a
  tree silhouette; crown is a pile of lobes with visible creases; no leaves; roots read as fins.
- `scenes/tower.py`: `box` blocks with `smooth_union`, looped floor slabs, looped mullion fins,
  `cylinder` spire. Reads as a modern setback tower; no glass (materials are ignored by the mesh path),
  ragged thin edges at a 0.35 m cell, facade reads as ledges.
- `scenes/bicycle.py`: `torus` tyres, rims, chainring and sprocket, `capsule` spokes, tubes and chain
  runs, `cylinder` hub, `box` pedals, `ellipsoid` saddle, `intersect`+`halfspace` mudguard arcs. Reads as
  a bicycle; assembly is wrong (tubes cross, bar is a hook, saddle on a stub, crank arms are blades)
  because there is no assembly/constraint layer, only primitives.

Gaps found (not patched, as instructed):
1. No assembly layer: primitives can be placed, but nothing expresses a relationship (a fork angle, a
   chain line, a mullion spacing that follows a facade). Every joint is hand-written coordinates.
2. The mesh path ignores materials: no glass, no transparency, no reflection. Colour per object only.
3. No organic detail primitive: no foliage, no general noise/displacement that works without a
   hand-written mask function.
4. Thin features are limited by the cell size; going fine enough for clean edges is roughly 40x vertices.
5. `repeat_linear` is not usable blind (count/period semantics undocumented), so arrays became Python loops.
6. The clay render's crease scale (`ao_scale`) is in metres and must be set per subject (10 mm for a head,
   30 mm for a tree, 1.2 m for a tower).
7. Stale per-object mesh caches (`/tmp/mc_<name>.npz`) silently survive an EXTRACT change.

Also added this run, general and unrelated to the head: `core22.py` (path read/write on a target dict,
profile measurement, goal error, coordinate fitting) and `scripts/fit_profile.py` (fits a scene's profile
goals from its own target file), plus `scripts/profile_scan.py` (front/back/depth per height, from the
field). The face profile pass was paused before the fit finished; the loop runs and reports before/after.

## 2026-12-04 09:57  Seven universality gaps fixed, all general
New file `core/core23.py` (assembly + detail), rewritten `soft_render` in `core/core16.py`, mesh cache in
`scripts/mesh_scene.py`. No object or body-part name anywhere in the tools; every scene change is numbers.

1 assembly      `frame`, `orient`, `place_along` (copies of a field along a curve, each aimed along it), `array_between`
2 materials     scene `MATERIALS` / `MATERIALS_OF`: per-part alpha, spec, rough; transparent parts composited
                as separate layers, far to near, over the opaque pass
3 organic       `noise_disp(d, P, scale, amp, seed)`: fractal noise displacement, no mask; `scatter`,
                `points_near_surface`
4 thin detail   `EXTRACT[name]` may be a list of regions, each with its own `lo/hi/h`, meshed separately
5 repeat        `array_along(P, axis, count, period, jitter, seed)`, semantics in the docstring
6 crease        `soft_render(ao_scale=None)` -> 3% of model extent, so crease size follows object size
7 cache         cache key = md5(scene file + every targets/*.json + EXTRACT + HFORM/RELAX/FINE/LIMBS/SLACK/SUBDIV);
                path `/tmp/mc_<obj>_<CKEY>.npz`, key printed every run. A stale mesh can no longer be picked up.

Tested by rebuilding the exam's three objects with changed scenes only:
tree    bark noise 0.11/0.016, crown noise 0.20/0.075, twigs placed along each limb
tower   mullions by `array_along` (10/2.4, 9/2.2, 7/2.0), glass skin `shell(...,0.25)` alpha 0.42 spec 0.9
bicycle spokes by `scatter` round the hub, aimed radially; wheels meshed as two regions at 2.2 mm

## 2026-12-04 10:00  Material reflection, bicycle assembly, spoke fix
- `core16._soft_single` gained `refl` and `fres`: a fresnel-weighted reflection of the plain sky/ground
  environment. Two numbers per material, no map. Tower glass: alpha 0.20, spec 0.9, rough 0.06, refl 0.85,
  fres 4.0; mullions darkened so they read through the glazing.
- `core23` gained `joint(origin, length, angle, plane)`, `struts(P, pts, pairs, r, r2, blend)`,
  `arc_path(center, radius, a0, a1, n, plane)`, `tube_path(P, pts, r, r2, blend)`.
- Bicycle frame rebuilt from relationships: BB, SEAT = joint(BB, 0.332, 133.8), HEAD = joint(BB, 0.377, 32.0),
  FRONT = joint(HEAD, 0.549, -73.1), REAR = joint(BB, 0.665, 209.3), members by `struts`, handlebar by
  `tube_path`. Materials: rubber / lacquer / steel.
- Bug found and fixed: a field handed to `orient` must point along its own +z. The spoke field pointed along
  +x, so every spoke lay perpendicular to its aim and the wheels came out empty. Scene fixed, not the tool.

## 2026-12-04 10:06  core24: branching skeleton and render-time instancing
New `core/core24.py`, general, parameters only:
  branch_segments(origin, direction, length, radius, depth, children, spread, twist, shrink,
                  radius_shrink, seed, bend, wobble, pieces, length_jitter, spread_jitter, tip_children)
      a recursive skeleton; returns [(a, b, ra, rb, depth)]
  segments_field(P, segs, blend, r_scale)   the tubes along it, as one field
  points_on_segments(segs, per_metre, seed, jitter, tip_only, band, min_level)
      attach points with an outward direction, for scattering detail on a skeleton
  instance_transforms(...) / instances(v, f, at, aim, scale, seed, spin, jitter, tilt)
      many copies of one finished mesh as one mesh: the base is meshed once at the size that matters,
      then repeated. Per-copy scale, spin, tilt and position all vary from the seed.
`scripts/mesh_scene.py` gained `INSTANCES` in the scene: base shape, attach points, aim, scale range.

Tree rebuilt with it: skeleton of 40 branches from one recursive call, six root members from the same
tool laid almost flat for the flare, 8412 instanced leaves (2.19 M vertices) built in 0.6 s. The old
crown-of-blobs is gone. Still wrong: the canopy is two vertical antler masses, the leaves clump on the
branch lines instead of filling a volume, bark relief is barely visible, and the leaves are too round.

## 2026-12-04 10:19  stem with laterals; cache key covers the code
- `core24.stem_with_laterals(origin, direction, height, radius, levels, laterals, spread, twist,
  lateral_length, shrink, depth, children, ...)`: a main stem in `levels` pieces with `laterals` side
  branches leaving it at every level above `start_frac`, each a full recursive skeleton. This is the shape
  a trunk with side branches has; the earlier single split gave two leaders and a V crown.
- `segments_field` now takes `cell=`; the culled path is written but NOT used: its far-point fallback
  filled the whole box, and its point grid needs a real segment index. Plain union for now.
- `instances` face offset overflowed int32; now int64 explicitly.
- mesh cache key now hashes every core/*.py too. Without that a code fix kept rendering the old mesh
  (it cost two renders to notice).
Tree now: 5 stem levels, 3 laterals each, depth 2, 9740 leaves. Reads as a tree with a spreading crown.
Still wrong: the trunk is speckled (bark noise finer than the 26 mm extract cell), the crown top is flat,
leaf density is uneven at the edges.

## 2026-12-04 10:20  building geometry: curved members, terraces, colonnade
Tower scene gained three objects, all from general tools and numbers only:
  exo      eight members spiralling round the mass, each a `tube_path` through a computed path
  terraces five cantilevered slabs by `array_along(P, 'z', count, period)`
  entrance a colonnade by `array_along(P, 'y', ...)` plus a canopy slab
First pass was wrong: terraces 19 m wide against a 13.5 m mass (wedding cake), members 0.55 m thick at a
radius outside the facade (wires). Second pass: terraces 15.2 x 12.6 m every 24 m, members 0.95 m at a
radius that follows the facade. Better, still not right: the members read as hoops, the terraces as rings
without railings, and the colonnade is nearly hidden by the podium.

## 2026-12-04 10:21  bicycle detail: chain, cranks, pedals, tread
Three objects added to the bicycle scene, general tools only:
  chain   one closed `tube_path` round the chainring and the rear cog
  cranks  two opposed arms, pedals, a five-arm spider to the chainring
  tread   one small block scattered round each tyre, aimed out of the rim (56 per wheel)
Real gain: the wheels read as spoked wheels with treaded tyres, and there is a drivetrain.
Still wrong: the chain is a smooth tube, not links; the cranks read as a grey cross; the handlebar is too
thin; the mudguards are barely there.

## 2026-12-04 10:22  segment index for segments_field
Members are bucketed, not points: the points are sorted into cells once, and each member looks up only
the cells its own box covers. Empty cells get one midpoint lookup each, not one per point. Checked:
a point on a member reads its own radius, a point far away reads a positive distance, and 300k points
against a 907-member skeleton now take 8.3 s instead of minutes. Still not fast enough for a 12M-point
extraction grid; the per-member Python loop is the next thing to vectorise.

## 2026-12-04 10:22  kd-tree member lookup; 907-member tree with 16720 leaves
`segments_field` now finds the nearest members with a kd-tree over three samples per member (both ends and
the middle) and then takes the exact tapered-capsule distance to those few, vectorised. Every point gets a
real member distance, so nothing is approximated. Measured: 300k points against a 907-member skeleton in
2.6 s (was 8.3 s with the cell walk, minutes before that), and identical to the plain union on a small
skeleton (max difference 0.0).
Tree rebuilt with 7 stem levels, 3 laterals each, depth 3: 907 members, 16720 instanced leaves, whole
render 16 s. Crown is now a full mass of individual leaves on visible branches.
Still wrong: bark relief invisible at a 30 mm cell, lower branches bare, crown a round blob rather than a
wide flat one.

## 2026-12-04 10:29  relief and small forms; tree rebuilt against the oak yardstick
New `core/core26.py`, general, parameters only:
  ridge_disp(d, P, axis, scale, amp, sharp, stretch, seed)  relief whose ridges run along an axis: the
      noise is squashed along the axis and folded 1-|2n-1| so the valleys are sharp and the ridges long
  flare(P, base, height, radius, ribs, rib_amp, rib_sharp, taper, seed)  a widening at the foot of a
      vertical form with radial ribs, fading out at `height`
  leaf_blade(P, length, width, curl, cup, stalk, stalk_r, thick, twist)  a blade on a stalk that widens,
      tapers, bends along its length and cups across its width
  midrib(P, length, rise, thick)  a raised line down a blade
`stem_with_laterals` gained `spread_profile` and `length_profile`, so a crown can be wide and flat instead of
a ball: a per-level multiplier on spread and on branch length.

Tree rebuilt: 7 stem levels with profiles (lowest laterals 1.35x long and 1.3x wider spread), depth 4
(1867 members), flared buttressed base with 7 ribs, two scales of ridge relief on the trunk, leaves as
curled cupped blades with stalks and midribs, 12835 instances. Crown is now 7.5 m wide against 5.9 m tall.
Still wrong against the oak: the crown is a shell of leaves with gaps and no interior, the trunk is a smooth
tapered pole with a skirt of roots rather than a massive ridged multi-stem, the limbs are whorled and
straight where the oak's fork irregularly and arch, and the bark relief does not show at a 20 mm cell.

## Tree pass 8: flared ribbed foot, two-scale ridge relief, three-region trunk cell
- `core26.flare` + `ridge_disp` wired into `scenes/tree.py` trunk; `EXTRACT['trunk']` split into
  three regions (16 mm below 2.3 m, 30 mm to 4.1 m, 55 mm above) so the trunk cell stays fine where
  the relief is.
- Visible: the flared ribbed foot and the six roots now read at the base.
- Still wrong: bark relief is invisible at this camera distance; the crown came out sparser than
  pass 5, with a bare fork region and stubby perpendicular laterals. No gain in the crown this pass.

## Instance face-offset bug fixed; points shared by member girth; tree crown pass 9
- `core24.instances` advanced one counter for both vertices and faces, so every copy after the first
  wrote its faces at the wrong offset and left part of the face array uninitialised. Any instanced
  render so far could carry garbage faces. Fixed with separate counters and a unit test that uses a
  base mesh whose vertex and face counts differ.
- `core24.points_on_segments` gained `radius_weight`: points are shared by member girth instead of by
  length alone. Thin twigs used to take almost every point; now a thick limb carries cover too.
  Default 0 keeps the old behaviour.
- `scenes/tree.py`: trunk 2.6 m, laterals 4.1 m at 70 degrees, leaves 27k at 88 verts each,
  radius_weight 0.5 at 380 points/m. Crown is wider and denser than pass 8.
- Still wrong: the crown is a shallow fan of leaves perched above a bare Y; the oak fills from the
  first fork and its crown is wider than it is tall. Bark relief still not visible.
- Ceiling found: the render dies above about 3 million leaf vertices (2 GB machine), so leaf count is
  capped by renderer memory, not by the tools.

## Renderer memory: three fixes that removed the copy ceiling; tree crown pass 10
- `core16.splat_buffers` writes splats in vertex chunks against the same depth buffers instead of one
  pass over the whole cloud. Verified pixel identical on the previous tree render.
- `core12.mesh_normals` sums face normals in chunks with bincount instead of three full face gathers
  and `np.add.at`. Checked against the old definition: exact match.
- `core24.instances` keeps face indices 32 bit when the copy count allows it.
- `core16._soft_single` builds the picture in single precision (every one of those arrays is one cell
  per output pixel at twice the output size).
- Result: 3.49 M leaf vertices render where 2.9 M was the ceiling before, and the crown now carries
  39706 leaves at 88 verts each.
- Tree: crown is now a wide dome, wider than tall, with a filled interior. Still wrong: the two thick
  limbs stay bare between the fork and the crown, the crown top is ragged rather than smooth-domed,
  and bark relief is still not visible.

## Tree pass 11: the whole tree in frame for the first time, thick trunk and limbs
- `scripts/mesh_scene.py` takes a frame size from the environment (W, H). Every tree render until now was
  a portrait crop of a tree three times wider than the frame, so the crown was never actually seen whole.
- `core24.stem_with_laterals` gained `child_shrink`: the share of length each generation keeps, which is
  what bounds a skeleton's reach. The old fixed 0.70 grew a crown 34 m across on a 2.6 m trunk.
- `core26.envelope`: a smooth superellipsoid boundary for a point cloud, so leaf points can be trimmed to
  a stated outline instead of the twig tips deciding it.
- Tree: trunk radius 0.36, laterals 3 at 44 degrees, lateral_radius 0.88, taper 0.34, eight roots, flare
  0.66 wide with 9 ribs, three ridge scales (0.24 / 0.095 / 0.034 m), trunk cell 11 mm at the base.
  Crown 12 m wide on a 2.9 m trunk, leaf cover from just above the fork.
- Still wrong: the crown is lopsided, with one long bare limb shooting out of the outline to the upper
  left; the outline is a fan, not a dome; leaf colour is one flat green with no per-leaf variation; bark
  relief is still not visible at render distance.
- Ceiling at this frame size: about 2.8 M leaf vertices. 3.0 M and above is killed.

## Tree pass 12: per-copy leaf colour variation
- `core24.instance_tint` gives every repeated copy its own brightness and per-channel drift; `mesh_scene`
  applies it when a scene declares `INSTANCE_TINT`, so a field of repeated elements is no longer one
  flat colour. Visible: the crown now has light and dark leaves mixed through it.
- The boundary tool is no longer used to trim leaves: it cut the leaf points off the ends of the outer
  limbs and left bare sticks poking out of the crown. It stays available for scenes that want it.

# HANDOFF (written 2026-12-04 10:53 PST)

## Current plan, in order
1. Finish the oak tree against the oak photograph used as a yardstick only.
2. Apply the relief and leaf tools to the building and the bicycle (both had a geometry pass only).
3. Wire the shadow tools (core25: light_camera, light_depth, shadow_visibility, ground_shade) into
   scripts/mesh_scene.py, then the realism layer: sky and sun, mirror glass, material variation, fog
   and depth of field.
Standing rules: general tools only, parameters and numbers, no object names or body-part names in tool
code; subject numbers live in scenes/, targets/, rigs/; no trained models, no reference image as source;
build only what a scene uses; keep tools_inventory.md current (python3 scripts/tools_inventory.py);
commit each step with a log entry; judge by form; never grade a round "better" without saying why.

## The next layer: high-level tools so a tree takes a few lines
The user's steering (msg 60024641) is to stop hand-tuning one scene and build composable tools above the
current ones. Design, all parameterized and numbers only:

- `grow(envelope, rules, girth)` -> skeleton. One call returns a full branching structure:
  rules = fork angle, fork count, taper, curvature per generation, gravity (downward pull), light
  seeking (upward pull, stronger where the envelope is open), length share per generation, jitter;
  girth = trunk radius, radius share per generation, and a girth law that keeps the cross-section
  consistent with the load carried (radius ~ (sum of children radii^p)^(1/p)). The envelope is a
  superellipsoid (core26.envelope already does the boundary test) or any callable: growth is stopped
  when a tip reaches the boundary, so the crown shape is a parameter, not a hand-tuned branch list.
  core24.stem_with_laterals and branch_segments are the pieces to build it on.
- `relief(sdf, scales)` -> displaced field. Multi-scale ridges and fissures (core26.ridge_disp and
  flare) driven by a list of (scale, amplitude, sharpness, stretch) that is checked against the render
  spacing, plus automatic per-member mesh resolution: the extractor cell for a member is chosen from
  the member's radius and the relief's smallest scale, so relief cannot silently vanish at render size.
- `fill(envelope, density, size, orient, colour)` -> elements through a volume, not a shell: sample the
  envelope by local density, per-element size, orientation (following the nearest skeleton member) and
  colour variation (core24.instance_tint already does per-copy colour). points_on_segments with
  radius_weight is the current version; the volume version samples inside the boundary with density
  falling off toward the middle so the surface stays denser than the interior.
- `rig(preset)` -> lights. Sun direction and colour, sky and ground colours, soft shadow strength,
  ambient occlusion scale; one name, no numbers in the scene. core25 already has the shadow maths.
- `frame(bbox, aspect)` -> camera position, target and field of view that fit a stated extent. The
  W/H frame override in scripts/mesh_scene.py is what made it possible to see a whole wide tree.
Target: the oak rebuilt as roughly 15 lines of scene that call those five tools.

## What is done
- core/ holds the modelling and render code; scripts/mesh_scene.py renders a scene with a cache keyed
  on the scene file, every targets/*.json, every core/*.py, the extract table and the cell sizes.
- Instancing: core24.instances (face-offset bug fixed), instance_tint, points_on_segments with
  radius_weight, segments_field (kd-tree member lookup), stem_with_laterals with child_shrink.
- Relief and leaf forms: core26.ridge_disp, flare, leaf_blade, midrib, envelope.
- Shadows written but NOT wired in: core25.light_camera, light_depth, shadow_visibility, ground_shade.
- Renderer memory: chunked splats, chunked normals, 32-bit face indices, single-precision pixel path.
  Ceiling at a 1040x700 frame with 2x supersampling is about 2.8 M leaf vertices; 3.0 M is killed.
- Tree state (pass 12): thick trunk (radius 0.36, 0.66 m flared ribbed base, eight roots, three ridge
  scales), thick limbs forking low, 31.6k leaves with per-copy colour variation. Still wrong: the crown
  is lopsided with one long bare limb to the upper left, the outline is a fan rather than a dome, and
  bark relief still does not read at render distance.
- Render command:
  cd /downloads && W=1040 H=700 CLAY=1 SS=2 UP=2 SPS=1.2 LIGHT=-0.60,-0.40,0.70 \
    python3 scripts/mesh_scene.py scenes/tree.py /downloads/_tree_out three4

## What is next, concretely
1. Build `grow` and rebuild the oak with it; the crown shape becomes an envelope parameter, which is
   what will fix the lopsided fan and the bare limb.
2. Build `relief` with automatic per-member resolution so the trunk bark reads.
3. Build `fill` (volume, not shell) and `rig`/`frame`; then the oak scene is a few lines.
4. Then the building and bicycle, then the shadow and realism layer.

## Restoring this work
git clone https://github.com/Crestily/studio-toolbox.git /downloads (branch main).
Push token for this repository is at ~/.vault/github-pat-studio-toolbox-push-72ac17/password; push with
https://x-access-token:<token>@github.com/Crestily/studio-toolbox.git HEAD:main and never print it.

## core27: the grower, first of the high-level tools
`core27.grow` builds a branching skeleton by growing it inside a stated boundary instead of listing
members by hand. Boundary is a smooth superellipsoid dict (centre, radii, power, wobble, seed) or any
callable; growth stops where a step would move further out while already outside, so a stem may start at
the ground and rise into a boundary that only describes the space above it. Rules are numbers: fork
angle, forks per fork, length share per generation, curvature, gravity, light seeking toward open space,
openness, wobble, jitter, turn. Girth: base radius, radius share, and a girth law (parent radius follows
the sum of its children, power 2 = area law). Output is the same segment list the rest of the toolbox
eats, so a grown skeleton goes straight into segments_field, points_on_segments and the instancing tools.

Checked: 63 members in 0.02 s over 6 generations (1, 2, 4, 8, 16, 32), every member end inside the
boundary (max q 1.000), base radius 0.34 tapering to a 0.024 tip, and 11.5k leaf points off it at 600
points/m. Also `girth_profile` and `member_count` for checking a girth law without rendering.

Next: rebuild the oak as a boundary plus rules (this is what should fix the lopsided crown), then the
relief tool with automatic per-member resolution, the volume fill, the lighting rig and the framing.

## Oak rebuilt on the grower (scenes/tree2.py)
The hand-listed skeleton is gone. The scene now states a boundary and growth rules and gets a whole
skeleton back in six lines:
  ENV = dict(centre=(0,0,5.9), radii=(6.0,5.2,3.1), power=2.4, wobble=0.07, seed=1.0)
  SEGS = grow(ENV, rules=dict(generations=5, forks=3, fork_angle=52, length=3.4, length_share=0.66,
                              curvature=0.30, gravity=0.07, light_seek=0.10, openness=0.70,
                              wobble=0.06, jitter=0.16, turn=137.5),
              girth=dict(radius=0.36, radius_share=0.60, girth_power=2.0), seed=3.0)
286 members, crown 12.6 m wide and 5.8 m deep over a 2.9 m trunk, 26k leaves at 325 points/m.
Visible: the crown is now wide and even and the limbs fork low and arch, which the hand-tuned version
never managed. Still wrong: the trunk is a smooth pole with no visible bark relief, there is a hole in
the top of the crown, only three heavy limbs show, and there are no shadows on the ground.

## core27.extract_bands: automatic mesh resolution from the members
`extract_bands(segs, lo, hi, relief_scale, ...)` returns the extract regions for a grown skeleton with the
cell size chosen by the structure itself: a relief of scale s cannot be resolved coarser than about s/3,
and a member cannot be resolved coarser than about half its radius, so each horizontal slice takes the
finer of the two limits. The slices are contiguous and do not overlap, which matters because the
extractor concatenates regions: an overlapping list would mesh the same skin twice.
Checked on the grown oak: six contiguous bands, cells 14 to 16.5 mm driven by the relief scale, no
overlap. This replaces the hand-written region list that kept letting relief vanish.
Still to do: the trunk splat spacing and the shading have to match this cell size, or the relief is
meshed and then blurred away again.

## Relief finding (unfinished)
Trunk splat spacing 0.007 with a 216k-vertex trunk did not finish a detail view in 100 s: at 7 mm spacing
over a 0.4 m radius trunk the splat count explodes. So making bark relief read is not just a mesh cell
question; the splat spacing, the cell size and the shading have to be chosen together, and a close view
needs a smaller region, not a finer spacing over the whole trunk.

## Successor restore + core28 high-level layer (2026-12-04 11:03 PST)
Restored from GitHub in a fresh workspace (clone, copy to /downloads, render works; the 2 GB / 1 CPU box
renders the oak in about 75 s uncached, 8 s cached). Added core/core28.py: `fill` (volume scatter through
an envelope, density by shell bias and distance to wood, aim from nearest member), `bark` (ridge stack
from a list of numbers), `rig(preset)` (sun and clay settings, three presets), `frame(bbox, aspect)`
(camera fit). scenes/tree3.py uses grow + fill: crown is a dome with limbs visible through it, no hole.
mesh_scene.py now reads LIGHT from the scene when the env var is unset. Not yet: rig and frame are not yet
wired into the scene end to end, shadows still not called, bark relief still weak at distance.

## core29: cords, bundles, fused members, fissure relief (2026-12-04 11:08 PST)
User insight: a trunk is many thick members that start apart, twist, split, merge, each with deep hard
fissured surface, fused into one mass with a flared base. core29 (general, numbers only):
`walk` (multi-stage extend along a curve with bend, bend plane turn, radius, wobble), `bundle` (many members
along a curve with spread profile, twist, radius share), `member_field` (smooth union with fillet `blend`,
lobed cross-section, relief in each member's own arc-length/angle coordinates), `fissure` (warped cell-edge
cracks at several scales, finer scales only inside coarser cracks). Works for any rope, root, muscle, rock.
scenes/tree4.py trunk = 8 cords + 7 root members, ~10 lines. Close-up: CLOSE=1 ONLY=trunk renders a
1.5x1.5x1.3 m region at 6 mm in ~55 s (this answers the earlier splat-explosion finding).
Gaps: uniform colour (no dark crack colouring), roots too long and straight, trunk too slender in the full
view, crown still a smooth dome, shadows not wired.

## tree5 (2026-12-04 11:24 PST): colour in cracks, three big limbs, clumped crown, rig and frame wired
core29.crack_colour (paint rule fn: dark in cracks, two plate tones, moss on up-facing low parts; core16.apply_paint
got a `fn` rule kind). core28.fill got clump / min_q (hollow interior, sky gaps). scenes/tree5.py: trunk of 9 cords
splitting into 3 limb bundles, each continuing as a grown sub-tree, 8 short roots; rig('overcast') and frame()
set light and camera. Gaps: shadows not wired, limbs are hidden under leaves, leaf colour flat dark, leaves
too uniform in size, trunk still short and a bit uniform in plate size.

## tree5 pass 2 (11:29 PST): thicker taller trunk (3.2 m, radius 0.78 to 0.52), bigger limb bundles (5 cords), brighter leaves with wider size and tint spread (0.8 to 2.5 scale, tint 0.32). Sub-trees thinner (radius 0.23, 5 generations) after thick blunt tips showed. Still: shadows and ground not wired, limbs still thin in the crown.

## All-gaps pass (11:52 PST): tree5 with massive visible limbs, lobed leaf clusters, tiered crown, sky, ground, shadows, graded plates
core26.leaf_blade got lobes/lobe_depth. core28: fill takes a list of envelopes (tiers) and `clear` (keeps leaves off thick members),
plane (ground), speckle, shade_rule (core25 shadows as a paint rule, with `limit`), translucent_rule. core29: relief `grade` (cracks get
finer with height). Scene: three big limb bundles + grown sub-trees, 5 leaf tiers, 14.5k leaf clusters of three lobed blades,
sky via CLAY_KW bg, ground radius 16 faded into the horizon colour. Lesson: a big ground plane makes the splat render exceed
2 minutes (splat footprint grows with spacing); keep ground vertex spacing near 0.05 and fade it out instead.
Render ~57 s (trunk extraction is the cost when the scene changes). Gaps: limb ends blunt in places, shadows on ground
hard-edged and blotchy near the horizon, grass flat, leaves still dotty, crown still flat-topped.

## Pass 7 (11:55 PST): curved forking limbs, tapered tips, shorter trunk, rounder deeper crown, knots, depth colouring
core27.taper_tips (unsupported member ends become thin points). core28.depth_rule (colour darkens toward the inside of a volume).
Limb walk is two stages with S-curve (bend -22 then +16); first try with bend -45 bent limbs down and collapsed the crown, so bend
sign and size matter. Trunk 2.7 m, radius 0.8 to 0.56; 7 knot stubs on the trunk as short members; crown has a central round tier plus
four others. Gaps: ground still dark and flat (clay AO), shadow blobs near the horizon, leaves still dotty, plates and knots subtle.

## Pass 8 (11:57 PST): buttressed base (10 wider roots), ground brightened with a cap and shadows limited to 9 m. Gaps as in pass 7: leaves dotty, ground flat.

## Pass 9 (12:01 PST): tree shape only. Ground, sky and shadows removed from the tree scene (user rule: build only the tree's shape; tools stay in core28 but unused). core28.fill_clumps gathers leaf clusters into flattened clumps on thin members. Gaps: skeleton too sparse in the crown (few fine members), clumps too few and separated, limb joints kinked.

## Pass 11 (12:09 PST): connected recursive grower (core30). grow_tree: chained pieces, children start exactly on the parent (forks at the end, laterals at a joint), depth driven by radius (min_radius), breadth-first member cap. assert_connected (fails if a member starts on nothing), assert_covered (fails if a member end is outside every extraction region). Scene: 1816 members, 8 generations, both asserts pass. Likely cause of the 'floating branches': the old extraction regions clipped limbs beyond +-2.4 m; regions now come from the member bounds. Leaves only on members thinner than 0.045 (clumps), thick members bare. Gaps: crown lopsided and tall, fine twigs under the mesh cell (min radius 0.032) so not 10+ generations, limbs thin out too early on the right.

## pass 13 (tree5, 12:13)
- Crown symmetry fix: diagnosed with a histogram, not by eye. Thin members were azimuth-skewed (564 in one 45-degree bin, 0 in two bins): one limb hoarded growth, the starved limb's foliage starved with it.
- Four limbs now: three side limbs at even 120-degree spacing plus one upright leader continuing the trunk line (leader fills the crown top, weaker rules so it cannot hoard).
- Leaves per limb, not per tree: each limb's subtree gets its own fill_clumps call with a budget proportional to its thin-member count, placed only on that limb's members. A weak limb can no longer be left bare by a strong one.
- TIERS rebalanced to a rotationally symmetric crown (side blobs at the same 120-degree spacing).
- Trunk cords stay apart longer mid-height (spread keys through the middle, share 0.45).
- Members 2590, generations 9, connectivity assert passes, coverage assert passes.
- Honest gaps: branch tips poke out bare past the leaf boundary (spiky claws at mid-left and top-left); foliage still reads as separate blobs rather than one continuous canopy; trunk base melts into a rounded blob at ground level; thin-member renderer still needed for 10+ generations.

## pass 15/16 (tree5, 12:21) - thin-member renderer
- The root cause of blob-and-spike crowns: the field extractor has a cell size, and any member thinner than about one cell (0.03 m) silently vanished, so deep generations of twigs never rendered. Fixed with a new general tool, core31: `tubes` sweeps every thin member into a real tapered tube with its true start and end radii, and `split_thin` parts a skeleton at the radius where the field stops seeing members. mesh_scene.py now takes a scene-level MESHES dict of pre-built meshes that skip extraction entirely.
- With thin members out of the field, crown extraction cells went UP (0.036/0.042, faster) while twigs render finer than the old cells ever could. The limit inverted: the smaller the member, the cheaper it is.
- check_connected rewritten O(n): children start exactly on a parent's endpoint, so the common case is an endpoint-dict lookup; misses fall back to the point-to-segment distance check (grafts). Connectivity is still enforced on every render.
- min_radius dropped 0.032 -> 0.012 (leader 0.020): 11 generations now. This pass: 22,527 members grown, 6,452 bare tips pruned by core30.prune_outside, 16,075 branches rendered (2,050 through the field + 14,025 tubed twigs). Scene build 2.5 s.
- Memory: 21,576 leaf copies OOM-killed the clay render (exit 137). Rendered at 17k copies / 3.0M leaf verts. Leaf budget is now the binding limit, not branches.
- Limb walks shortened and thinned so the bare thick claws stay inside the foliage; prune max_radius 0.07.
- Honest gaps: trunk base still melts into a rounded blob at ground level; two short bare stubs still poke past foliage at the left rim; canopy underside hangs as a leaf curtain that hides the big limbs (the reference shows the limbs reaching up into the crown); edge texture still reads as clumps rather than fine spray.

## pass 17/18 (tree5, 12:25) - all listed gaps in one edit
- Leaf memory removed as a constraint: the leaf card is now ONE leaf_blade with no midribs, extracted at h=0.022. 36 verts per card, was 177. 34,182 copies = 1.23M leaf verts (was 3.0M at 17k copies). Copy count can now grow ~3x past anything the old card allowed at the same memory.
- Leaf curtain lifted: twigs climb (gravity 0.06->0.04, light_seek 0.07->0.12) and clumps are small and tight (radius 0.55->0.30, flat 0.7, more of them). The big limbs now show reaching into the crown.
- Trunk base: cords start at z=0.22 and eight thin separated roots carry the trunk down to the clip plane, so the base reads as a root flare instead of a melted pancake.
- Bare stubs: limb walks shortened again and prune_outside reaches tips up to 0.09 m.
- Fine-spray edge: many small single-blade cards at tight clumps give a spray silhouette instead of confetti blobs.
- 16,014 connected branches (2,028 field + 13,986 tubed), 11 generations, build 2.8 s, render 79 s.
- Honest gaps: one bare stub still pokes out on the right rim; the root tips fray at the very bottom edge; crown still slightly heavier on the left; individual cards read as confetti at the silhouette in a few spots; bark relief slightly warty mid-trunk.

## pass 19/20 (tree5, 12:33) - layered limbs, hollow crown fixed, structural rewrite
- Limbs rewritten: seven limbs now start LAYERED along the trunk (height fractions 0.60..1.0, golden-angle azimuth stagger), lower ones longer and more horizontal, each S-curved with three bend segments; plus the leader. Fixes "too few limbs, too straight".
- grow_tree now accepts a LIST of boundary volumes (inside = inside any of them); the tree grows in the crown volume plus a lower skirt, so low limbs have room without the crown going hollow. The pass-18 "hole in the middle of the crown" came from every limb starting at the trunk top; layered starts fill the middle.
- The three lowest limbs run weaker rules (fewer, thicker members) and shorter walks, so they read as big structural limbs with tufts at their tips instead of sprawling bare snakes (pass 19's failure, caught and fixed within the pass).
- A low leaf tier (z 4.3) lets low limb tips carry foliage like the reference.
- Trunk waist: cords stay apart through mid-height (spread keys widened, share 0.45->0.40, twist 0.30->0.22).
- Speed: the field now carries only members over 0.05 m (split_thin 0.030 -> 0.050), crown cells up to 0.045/0.050 - extraction 109 s -> 76 s while twig count rose.
- fill_clumps guards empty candidates (a bare limb is valid).
- 22,439 connected branches (834 field + 21,605 tubed), 10 generations, build 4 s, render 82 s.
- Honest gaps: the right low limb still reads amputated - its cord bundle ends bluntly where its subtree was pruned; trunk is too short and narrow for the crown it carries (reference trunk stays visible much higher); silhouette edges still confetti in places; crown bottom heavier on the right.

## pass 21 (tree5, 12:36) - trunk proportions, tapered limb tips, first score
- Trunk taller (3.3 m) and thicker (radius 0.80), so it stays visible up into the crown like the reference.
- Limb cord bundles taper to 0.06 at the tip - no more blunt amputated ends where a subtree stops.
- Pulled in score.py/core31-independent tooling landed by sibling agents (scorer + layout1).
- Score (scripts/score.py, margin 0.05): OVERALL 54.3, +7.8 vs pass 20 (46.5). Weakest regions bottom-left 40, bottom-right 45, top-left 49. Weakest measures: silhouette IoU 0.62, colour palette overlap 0.44, tone2 (bright sunlit) area 0.04 vs reference. Bottom regions are hurt by the bare low limbs and by the reference's grass (we build shape only, no ground).
- 20,163 connected branches (828 field + 19,335 tubed), 10 generations.
- Honest gaps: the two low limbs on the left are still bare snakes - their tips sit below the lowest leaf tier; leaves too dark/yellow-poor vs the reference (colour 0.44); bright sunlit tones nearly absent (tone2 area 0.04); silhouette still 0.62 IoU.

## layout1 (core/layout1.py, scenes/layout1.py)
Layout/repeat/instancing/symmetry/parametric graph. numpy only, imports nothing from other cores (scene uses surf1 for sweeps).
- `Instances(mesh, mats)`: one base + (N,4,4). `.bake()`, `.chunks(per)` (bounded memory), `.nest(outer)`, `.transformed(M)`, `.select(mask)`.
- Placement: `grid`, `radial` (angle/sweep/tilt/helix), `along_curve` (n | spacing | density fn; closed; roll fn; parallel-transport frames), `along_line`, `on_points`. Rules are numbers or fn(i,t,n): scale, rot(deg), offset, skip, plus `jit=dict(pos,rot,scale,seed)`.
- Symmetry: `mirror`, `mirrored` (welded seam), `rotational` (n-fold), `symmetrize_matrices`.
- `between(a,b,radius)`: matrix fitting a unit rod to a segment (spokes, struts, rods).
- `Graph(**numbers)`: `derive`, `part(name, build, parent, at, anchor)`, `anchors`, `set(...)`, `mesh()`. Change a number, call mesh(): children follow.
Gaps: Graph has no automatic dirty-tracking per part (rebuilds all); a child inherits its parent's `at` (so offsets on a parent move children too); no constraint solver (no "keep distance"), only forward attach; no surface-conforming scatter yet.

layout1 v2: Graph `part(..., inherit=False)` (child ignores parent's own `at`, fixes the rim offset), per-part dirty tracking (only parts whose numbers changed rebuild; `g.rebuilt` lists them), `scatter_surface(mesh, V, F, n, seed, min_dist)` (area-weighted, face-normal aligned, dart-throw spacing). Still open: constraint solver, collision-aware spacing.

## constrain1 (core/constrain1.py, scenes/constrain1.py)
Pure functions, numpy only, no imports from other cores. Each returns Result(ok, report, points|mats); report entries: name, ok, worst, failed indices, message. Failures are reported, never dropped.
- `SpatialHash(cell)`: build/query/pairs_within.  `min_distance(P, r, fixed, iters, plane)`: collision-aware spacing (2000 pts in 3 s).
- `inside(P, sdf, margin)`; regions: sdf_sphere, sdf_box, sdf_polygon (concave ok, optional z extrusion), sdf_union, sdf_diff.
- `even_along_path(path, n, closed, weights, min_gap)`: points, tangents, arclengths; reports path too short.
- `align(M, target, axis, tol_deg, strength)`: target = vector | array | fn(points) | ('point'|'away', p); reports zero/missed directions.
- `solve(P, [dict(kind=min_distance|inside|pin, ...)], rounds)`: alternates constraints; last-pass report.
Gaps: min_distance is relaxation, can stop slightly short on dense packings (reported as FAIL with the shortfall); no along-surface constraint; solve order matters (later wins).

## CONSTRAINT OPERATION API (for the construction engine): core/constrain1.py, numpy only
All return `Result`: `.ok`, `.report` (list of dict: name, ok, worst, failed, message), `.points`, `.mats` (N,4,4), plus extras. `.failed()` = failed entries, `.message()` = one line. Meshes are (V (m,3), F (k,3|4)); placements are (N,4,4) with local x tangent/along, z normal/up.
- `min_distance(P, r, fixed=None, iters=60, relax=0.5, plane=None, seed=0)` -> points moved so no pair is closer than r. report: pairs still too close.
- `inside(P, sdf, margin=0.0, fixed=None, iters=30)` -> points inside region sdf<0 with margin. Regions: `sdf_sphere(c,r)`, `sdf_box(lo,hi)`, `sdf_polygon(poly_xy, zlo=None, zhi=None)`, `sdf_union(*fs)`, `sdf_diff(a,b)`.
- `even_along_path(path (k,3), n, closed=False, weights=None, min_gap=0.0, start=0, end=1)` -> points, tangents, arclength, length. weights = fn(t)->relative gap.
- `align(M (N,4,4), target, axis=0, tol_deg=1.0, strength=1.0)` target: vector | (N,3) | fn(points)->(N,3) | ('point',p) | ('away',p) -> mats.
- `solve(P, [dict(kind='min_distance', r=, plane=) | dict(kind='inside', sdf=, margin=) | dict(kind='pin', idx=[..], pos=(..))], rounds=8)` -> points; report of last pass.
- `on_surface(V, F, n, min_dist=0.0, seed=0, direction=None, normal_side=None, density=None, fixed_points=None, patience=40)` -> points, normals, mats, face. min_dist: number or fn(points)->(N,). Distance is 3D, so folded/curved-back surfaces keep spacing across gaps. direction: vector or fn(points, normals) (projected to tangent). normal_side: vector | ('away'|'toward', centre). density: fn(points)->[0,1]. report has requested, placed, coverage, saturated, area, capacity_upper_bound; ok False when placed < requested (never piles up). Random placement jams near 55-65% of the hex-packing bound.
Placement companions in layout1.py: `Instances`, `grid`, `radial`, `along_curve`, `on_points`, `scatter_surface` (no spacing guarantee), `mirror*`, `Graph`.

## VARIATION API (core/vary1.py, scenes/vary1.py): numpy only, imports nothing
`vary(M (N,4,4), seed=0, channels=[...], pos=None) -> Varied(.mats, .attrs{'colour' (N,3), named values}, .u{channel tag: (N,)})`; `Varied.instances(inst)`, `Varied.vertex_colours(inst)`.
Channels (value = lo + (hi-lo)*clip(rule + noise*(white-.5), so noise is the total width: 1.0 with const 0.5 fills the whole range uniformly, 0, 1); noise defaults 1.0 with no rule, 0.0 with a rule):
`scale(range, rule, noise, axes=(1,1,1))`, `rotate(axis 'x'|'y'|'z'|vec, range_deg, rule, noise, space='local'|'world')`, `offset(direction, range, rule, noise, space)`, `colour(c0, c1, rule, noise)` (several multiply), `value(name, range, rule, noise)`.
Rules (Rule objects, combine with + - * ): `const`, `white(name)`, `by_index(fn(i,n))`, `by_position(fn(pos))`, `gradient(dir, p0, p1, power)`, `radial(centre, r0, r1, axis, power)`, `facing(dir, power)` (local z toward dir), `along(dir)` (local x), `noise_field(freq, seed, octaves)` (smooth), `one_minus`, `remap(rule, lo, hi, power)`.
Deterministic: per-channel random stream keyed by seed and channel tag; adding a channel does not change others. Scale is tracked apart from the rigid frame so rotate/offset act on clean axes.
Proof: docs/vary1_sheet.png (same count and placement in every panel: leaf dome A/B/C, window facade D/E/F).

## VARIATION API addendum: variants, report, tilt limit (core/vary1.py)
- `variant(K, rule=None, noise=None, weights=None, name='variant')`: a channel like any other; u is cut into K bins (equal or by weights) -> `out.attrs[name]` ints. Gradient rule = zones, noise = random mix, noise_field = patches.
- `out.report(tol=0.15)` / `out.message()` / `out.ok()`: variant counts vs expected share (FAIL if any off by > tol), channels whose u collapsed (std < .02), frame health (flipped past 90 deg, max tilt). Never skipped.
- `out.bake(bases, shared_colour=None)` -> V, F, per-vertex colour, choosing bases[variant] per instance.
- `vary(..., tilt_limit=deg)`: caps how far local z may turn from its starting z.
- Change: noise is now total width (u = clip(rule + noise*(white-.5))), so noise=1 on const .5 is uniform over the range (earlier it clipped to the ends).
Frames check (scene vary1): on_surface frames 773/773 outward, det > 0, z == surface normal to 4e-16; after variation 0 flipped, min z.normal 0.19 in panel C (tilted, not inverted).

## pass 16 (12:57 PST): real window openings with reveals, and the measured right-hand stack
_b56_three4.png 64.0 (sil 43.5, edge 81.2, colour 52.9, fine 76.8, layout 74.9), score1 v1.4 #16b355bb.
The score is 0.7 under pass 15 and I kept the change anyway: the band measurement says the form is closer.
- adv1.windows(v, mod, floor, w, h, depth) cuts real openings into a solid envelope block: one subtract over a list
  of cutters, one simplify at the end, closed and manifold, 4.2 s for a 23 x 27 x 38 m block. Two blocks (main
  levels 2 and 3) use it; their fins are off so the reveals read.
- The right-hand stack moved in from dx 34 to 18 and grew to 62 m, because the reference falls to 0.25 and 0.25 in
  bands 18-19 and ours was standing at 0.65 and 0.44. Ours now reads 0.54 and 0.16 there. It is still too tall at
  bands 16-17 (0.80 and 0.79 against the reference's 0.71 and 0.54), so the stack is right at the edge and wrong
  in the middle, which is the next correction.
Note: scenes/bool1.py shadows core/bool1.py on the import path when a scene imports bool1; adv1.windows loads the
core module by file path to avoid the circular import.

## pass 17 (12:58 PST): right stack's upper levels narrowed, left tower out one bay
_b57_three4.png 64.4 (sil 45.7, edge 79.6, colour 52.9, fine 75.2, layout 77.3), score1 v1.4 #16b355bb.
Bands 15-19 went from 0.83 0.80 0.79 0.54 0.16 to 0.66 0.64 0.62 0.45 0.16 against the reference's 0.86 0.71 0.54
0.25 0.25, and the left tower now stands from band 2 like the reference instead of band 3.

## pass 18 (13:00 PST): wing() indices corrected, grouped window openings with a deep reveal
_b60_three4.png 64.2 (sil 45.9, edge 79.0, colour 53.3, fine 74.4, layout 77.3), score1 v1.4 #16b355bb.
BUG, mine: the two calls after the secondary stack were wing(2, side=-1) and wing(3, side=1). wing(i) indexes MASSES,
not a level number, so those hung two wings on main-stack levels 2 and 3 and none on the secondary stack. The
secondary wings are now wing(SEC_IDS[2]) and wing(SEC_IDS[3]), and the main-stack loop calls wing(MAIN_IDS[k]).
wing() now documents that its argument is a MASSES index. This is why the mid-left of the building had no projecting
box on the secondary tower while the main stack had duplicates.
Windows: openings are 1.9 x 3.0 m with a 1.5 m reveal, cut in groups of 3-4 bays with one solid bay between groups
and each floor's groups staggered, so the field is not a uniform grid. The glazing behind them is inset 1.7 m so it
sits behind the reveals instead of painting over them.

## pass 19 (13:02 PST): vary1 on the openings, and a repo break repaired
core/adv1.py is the committed source of truth for windows(); the pass-18 scene called it with group/pier/stagger
while the committed adv1.py still had the pass-16 signature, because a `git reset --hard origin/main` in a push
fallback reverted the uncommitted tool. Both files are committed together now and the call is verified by a render.
windows(v, mod, floor, w, h, depth, group, pier, stagger, vary_w, vary_h, seed): openings in groups of bays with
solid piers between and the groups staggered per floor; vary_w/vary_h scale each opening through core/vary1, a
smooth noise field giving patches of wider openings and white noise the per-window jitter, so groups vary as well as
instances. Block of 23 x 27 x 38 m with ~140 openings: 3.2 s, closed and manifold.
SYMPTOM TO REMEMBER: the glass group composites over the opaque pass, so a glazing sheet in front of a cut opening
paints the reveals out and the openings read as white specks on a dark slab. Fix: inset the glazing behind the
reveal (inset 1.7 m here), never in front of it.
## score1 v1.5 (#a2c1df82) - band profile, reference-free porosity, two comparability bugs fixed
Read this before comparing any two numbers below the line. Two bugs were silently producing reasonable-looking
scores, so some earlier numbers are withdrawn, not just superseded.

1) WITHDRAWN: the v1.4 voids comparison. v1.4 said "the reference is 16.6% see-through, both trees are too solid".
That was an artefact of the tree mask, whose treeline seeds flooded dark foliage into the background. With the
clean mask (sky seeds only, ground cut, --close 0) the reference measures 4.2% see-through by mask, 0.267
concentration, 9 holes, and our two trees measure 4.9% and 7.5%. The old claim is retracted and the SOLIDITY
panel line (ours vs reference void %) is gone. There is no trustworthy reference porosity figure: the mask method
says 4.2%, a sky-colour estimate inside the crown envelope says 12-13% but that includes envelope corner sky
outside the real crown. No "real crown is X% open" figure is asserted anywhere in this tool.

2) NEW: reference-free porosity, our render only. enclosed_holes() crops to the subject, downscales to 384,
pads and floods from the border, so only background fully ENCLOSED by the subject counts (outline notches never
count). Reports the enclosed fraction, the number of holes, the largest hole as a share of the subject, and the
largest hole as a share of all hole area. No reference value is claimed. Regression: scripts/test_score_voids.py
punches holes of 6/12/22% width into the pass-20 render and requires the largest hole to rise monotonically
(0.83% -> 1.07% -> 4.12% -> 13.83%), then requires pass 22 to show a bigger dominant-hole share than pass 20
(64% vs 24%). PASSES.

3) NEW: band profile, a DIAGNOSTIC that is NOT in the overall. 20 equal horizontal bands over each silhouette's
own bounding box, top to bottom. Per band, width (rightmost minus leftmost subject pixel) divided by silhouette
height, for the reference and for the render, plus the per-band error. Reports mean error, mean error relative to
the reference's mean band width, and the worst band with its direction. The headline mixes the mean with the
worst band on purpose: a plain mean over 20 bands would make exactly the dilution mistake the overall score makes.
WHY IT EXISTS: the silhouette term is 0.55*IoU + 0.45*exp(-mean chamfer / (0.02*diag)); both halves average over
the whole shape, so an error confined to two bands is diluted by the other eighteen and nothing weights the worst
band. Measured on the reference masks directly: cutting the outer 75% of the width away in the bottom two bands
(a gross mass error, band error 0.51 of silhouette height on the building and 1.14 on the tree) moves the
silhouette term from 100 to 90 (building) and 100 to 100 (tree), i.e. 0.1 and 0.0 points of overall. The building
agent's 0.4-point swing is exactly this size, so the overall score cannot arbitrate a band-profile fix yet.
PROOF on forms whose ranking we know (mean err, rel err, worst band err, diagnostic score): reference vs itself
0.000/0.000/0.00/100; reference with the bottom two bands cut to 25% of their width 0.049/0.101/0.51/4 (building)
and 0.108/0.085/1.14/19 (tree); accepted bike 0.146/0.098/0.87/43; building ours 0.099/0.202/0.33/28; tree20
0.613/0.413/1.24/0; tree22 0.601/0.405/1.41/0. It ranks the accepted bike first, the building second, the trees
last, and catches a deliberate mass error. It does NOT separate tree20 from tree22, and both saturate at 0 because
the reference's lowest band is still treeline (see open issue 1).

4) FIXED, comparability bug: a margin crop lost the registered reference mask and fell back to the border-palette
mask, which is unstable on photos. The bike scored 72.3 at margin 0 and 57.4 at margin 0.05 with only a warning.
The registry now stores the reference thumbnail at a range of uniform margin crops (0 to 12%) and matches on the
closest one, cropping the stored mask by the same margin. Verified: the bike finds registered:bike_ref#18fa6c51
at margins 0, 0.02, 0.03, 0.05 and 0.08.

5) FIXED, comparability bug: at any margin above 0 the stored mask was RESIZED onto the margin-cropped reference
instead of being cropped with it, so every margin-shifted comparison was scored against a misaligned mask. Now it
is cropped to the same box and then resized. This is why the tree's margin sweep moved.

6) The scorer id now hashes the SCORING functions and the weights only, not the panel-drawing code, so editing a
panel's text layout no longer invalidates a score comparison. Adding an unclassified function falls back to
hashing the whole file, which is the safe direction. Any change that can move a number still changes the id.

7) TREE NUMBERS CORRECTED, and this is a correction, NOT progress. Under the corrected mask and crop handling the
tree reads 57.3 (pass 20) and 61.6 (pass 22) at margin 0, against 54.5/58.8 before. The 2.8 points on pass 22 are
the misaligned mask and the mask's ground line, not work on the tree. Every tree number from before this entry is
VOID. Across margins 0/0.01/0.02/0.05 pass 22 reads 61.6/62.4/62.5/63.6.

8) BIKE, fixed yardstick: bike8_vs_ref-da9cf10d.png, reference mask bike_ref#18fa6c51, scores 72.3 under v1.3,
72.3 under v1.5. Unchanged, as it must be. No further scoring work is spent on it.

9) Weights are unchanged and still guesses: sil 0.28, edge 0.20, color 0.17, fine 0.20, layout 0.15. Shown on
every panel. Nothing here is tuned to make a number look better.

OPEN ISSUES
1. The tree reference mask's lowest band is still treeline, not crown: the reference's band 20 spans 1.91 times
its own silhouette height, which no crown does. Cutting the ground line from 0.70 to 0.66/0.62/0.58 does not fix
it (band 20 stays at 1.83/1.87/2.08). The bottom band of every tree band-profile number is therefore unusable.
2. The bike reference mask includes the ground shadow under the wheels.
3. Band-profile definition is not yet agreed with the buildings agent: he measures the reference at 0.25/0.25 in
bands 18/19, this tool measures 0.63/0.68 of silhouette height there. Until the definition is reconciled, his
band numbers and these must not be compared.

OVERFIT CAVEAT, still true: the tool has been checked against two reference photos (tree, bike) plus one building
sheet. n=2 is not a calibration. Treat every weight and every score scale as a guess.

### v1.5 addendum: scorer id, and the band-numbering reconciliation
- The id in the entry above (#a2c1df82) was produced while one helper, _crop_frac, was still unclassified, so the
  hash fell back to hashing the whole file and a panel-text edit moved it. _crop_frac is now classified as scoring
  code and the id is stable against drawing changes: score1 v1.5 #9e225fa4, hash scope "scoring code only". No
  number changed between the two ids. Use #9e225fa4 from here.
- Band numbering: this tool counts band 1 at the TOP of the silhouette and says so on the panel. The reference
  building photo measures 0.06 0.17 0.20 0.21 at its top four bands and 0.57 0.62 0.62 0.73 at its bottom four, so
  "bands 18 and 19" means 0.62/0.62 counted from the top and 0.20/0.17 counted from the bottom. The buildings agent
  reports 0.25/0.25 for the reference, which matches the TOP of the building, not its base: he is numbering from the
  ground up. Both of us are measuring the same shape; the label disagrees. Until that is settled, quote the numbers
  with the direction ("0.20 at the top" / "0.62 at the base") and not the bare band index.

## pass 22 (tree5, 12:39) - low limbs foliated, leaf colour brightened
- Low limbs: stronger upward intent (up0 0.70 for the three lowest) and a lower leaf tier (z 3.9) - their tips now carry foliage instead of snaking bare below the crown.
- Leaf colour pushed brighter and yellower (0.47, 0.59, 0.20) with a wider tint spread (0.40, hue 0.14), aimed at the scorer's colour 0.44 and missing bright tones.
- Score: OVERALL 58.8 (+13.8 vs the previous pair). Weakest: top-left 40, bottom-left 54, top-right 57. Silhouette IoU 0.65, colour 0.47, edge ratio 0.70.
- 22,420 connected branches (1,006 field + 21,414 tubed), 10 generations.
- Honest gaps: one bare dangling limb tip remains at bottom-right; top-left crown thinner than the reference; trunk base partly hidden behind the low limbs; colour still 0.47.

## pass 23-26 (tree5, 13:02) - leaves bound to branch order, foliage on the shell, void acceptance
- Rule change, no new machinery: leaves are bound to BRANCH ORDER, not radius. Order 6-7 twigs carry sparse loose tufts (25% of budget), order 8+ terminals carry the mass (75%), and only twigs on the crown's outer shell (envelope q 0.5..1.1) carry any - the interior stays bare wood, which is where the sky gaps come from. fill_clumps gained min_level and aim_along (aims follow the twig direction).
- Twig density: laterals back to 1 after laterals=2 showed 59,664 branches fills every gap with wood (void 3.6%). 14,977 branches now (881 field + 14,096 tubed).
- Skeleton render mode (NOLEAVES=1) shows the graded chain bare: trunk, layered limbs, secondaries, fine twigs at the rim.
- Scoring corrections: all previous scores came from glued composites and are void (gutter shifted the split, read ~10 high). Raw-render score of pass 22 was 48.4 [score1 v1.1]. Pass 26: overall 58.5 [score1 v1.4 #16b355bb] on _t26_three4.png. Deltas only within v1.4.
- Voids (score1 void_stats, registered mask 'oak', --pockets): reference 11.5% (25 gaps, concentration 19%), ours 9.4% (30 gaps, 21%). NOTE: the mask is my HSV build and includes some background treeline; the 17% reference figure quoted from elsewhere comes from a different mask. On one yardstick we are ~2 points under the photo, not 8.
- Honest gaps: leaf mass still reads as tufts rather than a continuous summer canopy (the photo's canopy is denser on the rim); rim silhouette scraggly; trunk base partially hidden behind low limbs from this camera; leaf variation still the shared INSTANCES randomisation, not vary1.

## CONSTRAINT OPERATION API addendum: leash (host binding) (core/constrain1.py)
- `leash(P, origin, max_move)`: check-only; FAIL names each point past its limit and by how much.
- `min_distance(..., origin=None, max_move=None)` and `inside(..., origin=None, max_move=None)`: max_move (scalar or (N,)) clamps every iteration; the FAIL message says which points wanted to move past their limit.
- `solve(P, [..., dict(kind='leash', max_move=scalar|(N,), origin=None, mode='clamp'|'report')])`: clamp (default): points never leave their ball; the final report re-measures each constraint on the clamped result and names which constraint the leash kept from being met and each point (#i wanted X, limit Y). report: points move freely, FAIL names every point past its limit.

## IN PROGRESS: core/surfpat1.py (surface parameterisation + curvature adaptation) [plan, written before building]
Approach: scalar field u on the mesh (heat-method geodesic distance from sources, or a coordinate), iso-lines at chosen levels = rows, points along each row by arclength = columns (closed rows close exactly: n=round(L/step), spacing L/n). Distortion = |grad u| per triangle (1 = true distance) plus measured row gap / column spacing vs requested, with offenders listed and optionally dropped. Curvature (cotan mean + angle-deficit Gaussian, principal k1 k2) sampled at any surface point; adaptive row/column steps from a curvature function. Tiles = grid quads subdivided and projected on the surface so neighbours share edges exactly. Test: colonnade / tile skin / ribbed shell through the SAME calls, only numbers change. numpy + scipy.sparse, imports nothing from other cores.

## VARIATION API addendum 2: assign_variants (core/vary1.py)
`assign_variants(points (N,3), K, by=None|array|Rule, weights=None, zone=0.0, mix=1.0, neighbours=8, seed=0, tol=0.1, cluster_limit=1.35, M=None) -> Assignment`
`.index` = plain int64 array in input order (bind straight to an instance column); `.report` / `.message()` / `.ok`.
`by`: any per-point numbers or a Rule (ranked, so scale is irrelevant). `zone` 0..1 steers variants by `by` (1 = strict zones, 0 = ignore). `mix` 0..1 spatial anti-clustering (assigned in random order, avoiding excess of a variant among nearest neighbours; shares kept on target by a deficit term).
Report states what was PRODUCED: counts/shares vs wanted (FAIL beyond tol), same-variant neighbour pairs vs the random expectation (FAIL above cluster_limit when mix>0), largest single-variant patch. 22k points in about 0.5 s.
Measured: weights 60/30/10 -> 60/30/10, clustering 0.78x random; zone=0.5 by x gives 1.58x (FAIL, zones are clustered by design); zone=1, mix=0 -> clean strips.
surfpat1 status (1:08 PM): fields, curvature, geodesic_field, isolines, grid_on_surface work and are checked on hand-calculable surfaces. Cylinder r=1 h=4: geodesic u equals z exactly, |grad u| = 1.000, rows 0.5 apart measured 1.000, circumference 6.283 / step 0.6 -> 10 columns at 0.628 (4.7% off the request, closed exactly). Sphere r=1: geodesic error vs arccos max 3%, mean 1.8%; with height as the field |grad u| = sin(phi), so the share of area outside [0.71, 1.40] must be 1-cos45 = 29.3% and the tool measures 28.9%; 96 points dropped there. Curvature: cylinder k=1.0000, sphere 0.9999 (K 1.0013). Next: tiles, adaptive steps, three-surface scene.
## pass 20 (agent: advanced buildings) - rigid window grid, and a repo rule for every agent

1. Rigid grid. Per-instance variation of opening width and height destroyed the facade grid and made the openings read as noise. A real facade keeps one floor height and one bay width across a whole block and varies what fills each cell. adv1.windows takes group/pier as the cell-fill variation and no per-instance size jitter; the scene calls it with group=3+(k%2), pier=1, stagger=0, no vary_w/vary_h. Cut depth 2.6 with the glazing sheet at inset 1.7: the cutter passes the glass plane so an opening shows the glass back instead of a lit stone dimple, and the reveal walls are the same stone as the wall.

2. Negative result: turning the glass sheet off on the window block made the facade worse (dense vertical stripes), so the glazing was not the cause of the specks. The specks were the lit stone bottom of a shallow cut.

REPO RULE, every agent on studio-toolbox: a tool file and the scene that calls it go in ONE commit, and on a push conflict save BOTH files before `git reset --hard origin/main` and copy both back.
### Tree reference mask fixed: the treeline is out, and the tree numbers are corrected again
- WHAT WAS WRONG. The old tree mask (sky seeds plus a ground line at 0.70 of the height) still included the treeline
  behind the tree. Its lowest rows were a nearly full-width band of sky gaps and distant trees, which is why the
  reference's band 20 measured 1.91 times its own silhouette height and why both trees saturated the band line at 0.
  Cutting the ground line higher did not help: at cuts of 0.66, 0.62 and 0.58 the lowest band read 1.83, 1.87 and
  2.08, because the treeline sits above the cut and the crown is genuinely wide there.
- HOW IT IS BUILT NOW. Crown above y=0.60 of the image from sky seeds only, no hard cut; then the trunk below that
  line, found row by row as the run of "not sky and not green" pixels around the centre, clamped to 1.35 times the
  trunk's median width so it cannot leak sideways into the treeline. 1.0% of the previously registered silhouette
  area is excluded overall; what goes is the treeline band and the crown tips below 0.60, and the trunk is kept.
  The resulting mask is docs/tree_mask_fix.png, registry hash tree_ref#6a6d00df.
- NUMBERS, and these are corrections, NOT progress: tree pass 20 is 57.3 -> 54.6, tree pass 22 is 61.6 -> 56.6, both
  at margin 0. The bike is unchanged at 72.3, so the fix touched only the tree. Every tree number before this entry
  is void. Across margins 0/0.01/0.02/0.05 pass 22 reads 56.6/56.4/56.1/54.6, a 2.0 point spread, the low end being
the margin crop cutting the render itself.
- The band line now uses all 20 bands (the mask's bottom is the trunk, not a flat cut), the worst band is 16 in the
  middle of the crown, and the mean error is 0.39 (pass 20) and 0.43 (pass 22) of the reference's mean band width.
- NEW RULE, band line: if the reference silhouette's bottom row is a solid straight run covering half its width or
  more, the silhouette is cut by the frame or by a mask line there, so the lowest band measures the crop and is
  dropped from the band headline (reported per band, and the panel says so).

### v1.5: trunk/base line, and the bike yardstick restated
- NEW LINE, diagnostic, not in the overall: trunk_profile(). In the lowest quarter of each silhouette it takes the
  widest single run of subject pixels on each row and keeps the widest, divided by silhouette height. Reported with
  the height fraction where it occurs, so the tree agent has a number to aim at instead of a band index. It is a
  base-width measure, not a trunk detector: on the bike it reports the wheel contact region.
  Current readings, margin 0: reference 0.19 at 84% of the height. tree pass 20: 0.81 at 75%. tree pass 22: 0.66 at
  76%. bike: ours 0.87 vs reference 0.93. So our trees carry mass far lower and far wider than the reference, whose
  lowest quarter is a bare trunk; that is the largest single difference left in the tree.
- BIKE YARDSTICK RESTATED. The bike mask included the ground shadow under the wheels (7.1% of the mask, all of it in
  the bottom 12% of the silhouette, luminance above 0.35 in a mask whose tyres are below 0.25). Removing it takes the
  bike from 72.3 to 70.8, so 72.3 does NOT hold: the record is 70.8 under bike_ref#8cd4a03d and score1 v1.5
  #c2baac13. Both numbers are on record here because the yardstick must be stable and honest, not just stable.

### Base line split after the tree agent's finding: it was measuring a limb, not a base
- The tree agent reported that the wide mass at three-quarter height is wood, a limb leaving the trunk around 70% of
  the height and drooping down beside it. The base line confirms it and now says so itself: the widest run in the
  lowest quarter is NOT on the trunk centreline in either render. Hand-built: 0.65 of silhouette height at 76% of the
  height, a limb 0.17 of the width to the LEFT of the base centre. Engine: 0.64 at 75%, a limb 0.14 to the RIGHT.
  Reference: 0.19 at 84%, on the trunk.
- So the line is now two numbers, not one, and neither is called a base:
  low_mass = widest single run in the lowest quarter, with the height where it occurs and whether it sits on the
  trunk's centreline or is a limb beside it;
  trunk_width = median width of the run that contains the base centreline over the lowest quarter. Measuring it on the
  single bottom row was wrong: that row can be a sliver where the trunk meets the ground (the reference read 0.007).
  Current: reference trunk 0.22, hand-built 0.22, engine 0.22. The trunk widths match the reference already; the
  difference is the limb hanging beside it.
- Do not tune the low_mass number as if it were a base. Aim at the limb: it needs to start higher and hang less.

## pass 28 (13:10 PST): vary1 leaf variation on the engine's clumps, scenes/tree6.py
_t28_three4.png 60.1 (sil 49.2, edge 77.5, color 45.5, fine 62.2, layout 70.9), score1 v1.5 #c66e3c22, raw,
--margin 0.05 --pockets --ref-mask docs/refmasks/tree_ref.png (the fixed mask; pass 27 re-scored on it: 60.0, so
pass 28 is +0.1 overall with colour 41.2 -> 45.5, fine 63.0 -> 62.2, same scorer id and mask).
scenes/tree6.py = the engine conversion plus a vary1 pass on the clump instance matrices (10,566 clumps): scale
(0.6-1.7) bigger toward the light (facing rule + noise field), z spin, x twist growing toward the rim (radial rule),
small z offset, tilt_limit 80. vary1 report printed at build; colour by height + mottle via a paint fn (per-instance
colour channel deliberately not plumbed: the bisect pass appends verts and breaks the vertex->instance map).
Porosity: 9.05% holes, 44 gaps, largest 1.54%, dominant share 21.4% (pass 27: 9.5/51/1.25/15.9) - leaves grew, the
crown held its openness; mean gap 0.21% of silhouette, gaps sit between clusters not inside them.
Base line on the fixed mask: ref 0.195 at 92% (trunk 0.144), ours 0.68 at 77% (trunk 0.20) - 3.5x, the drooping
low limb, confirmed the engine agent's edit. Trunk itself 0.20 vs 0.14, mildly wide. No TWIGD change (dots are a
renderer bug, reported separately).

## pass 21 (agent: advanced buildings) - wall as a property of the wall

adv1.windows takes wall=: the block is built as a shell of that thickness, the cut depth is set to the thickness, and the glass plane sits just inside, so the same call works on a 9x6x16 m block and a 24x20x38 m one. The previous version had an unstated precondition - the cut depth (2.6 m) had to be smaller than the block's thickness - and applying it to thinner blocks turned them into sieves (bright speckle storm). Geometry check: the thin block closed with zero open edges, the deep one with three.

Process: ten shell blocks plus ten cutter passes plus a full-size render exceeded a 110 s render timeout twice with nothing written. Build the mesh once, cache it, render from the cache, and verify at about 400 px before full frame.

## 13:25 Dec 4 - shade1 v6: edge densification (dot-chain twig fix) (render agent)
- Diagnosis of the dot-chain twigs: it was point sampling, not an aliasing threshold. Twig tubes
  keep vertices only at their two ring ends (10 verts per twig), several screen pixels apart, and
  the splat footprint there is ~1px, so consecutive samples left gaps. The line that does it is
  the radius rule in splat_cam: rv = max(1, ceil(sp*0.9/(z*sc/Hf))) - correct per point, but the
  points themselves are too sparse along the tube axis.
- Fix: render_parts edge densification. A part may carry faces; edges longer than ~1.2
  supersampled pixels on screen are subdivided with linear interpolation of position, normal,
  colour, rough, metal, emissive, opacity, spacing (95th-percentile sample precheck skips dense
  meshes, chunked loop bounds temporaries). A thin twig then covers as a continuous ~1px line at
  full shading instead of dots or nothing. All three adapters (tree, building, bike) pass faces.
  No coverage dimming: the line reads at the material's true brightness, slightly wider than the
  geometric truth, which is the standard widen-to-a-pixel answer.
- Proof: shade1_tree_cmp.png refreshed; before/after 1:1 crops sent to main (twig tips and crown
  rim now continuous). Bonus: bike spokes and building fins get the same fix through their faces.
### Correction: the reference trunk width is 0.14, not 0.22
- The v1.5 entry above reads "reference trunk 0.22, hand-built 0.22, engine 0.22. The trunk widths match the
  reference already". The reference reading in that line is wrong. Re-measured under score1 v1.5 #c66e3c22:
  reference 0.14, hand-built 0.22, engine 0.22, tree_v3 0.08. So both earlier tree renders carried a trunk 1.6x the
  reference's, and tree_v3 overshot the other way. Nothing else in that entry changes and the limb reading was right.

### Four tree renders under one id: the shape is working and the surface is not
- Same reference mask tree_ref#6a6d00df, same three-quarter camera, one pass, size 384 with a 320/384/448 sweep:
  engine tree_v1 63.1 (spread 0.0), pass 27 with our leaves 59.8 (0.3), tree_v3 59.2 (1.0), hand-built tree5 58.0
  (1.1).
- tree_v3 against the engine, term by term: layout 73.9 -> 82.4, band error 0.35 -> 0.20, colour 50.8 -> 57.2,
  silhouette 51.6 -> 50.7, edge 82.5 -> 60.2, fine detail 62.1 -> 54.5. The whole -3.9 is edge and fine detail.
- Porosity: engine 14.0% in 74 holes, tree_v3 3.4% in 17, hand-built 5.7% in 13. tree_v3's crown is the most closed of
  the three and its edge density is 0.20 against the reference's 0.32. Checked against render resolution before
  drawing the conclusion: the engine render downscaled to tree_v3's subject scale still scores 62.0 with edge 82.6, so
  the edge gap is content, not pixel count.
- tree_v3 low_mass 0.29 at 93% of the height against the engine's 0.64 at 75%, so the drooping limb is gone; its
  trunk_width is 0.08 against the reference's 0.14.
- docs/SCORING.md added: the one page on what a number means, what it cannot see, and which comparisons are valid.


## pass 29 (13:13 PST): tree_v3 skeleton (limb fix) imported, reframed, leaf colour matched to the photo
_t29c_three4.png 60.4 (sil 56.2, edge 68.9, color 43.7, fine 54.8, layout 83.2), score1 v1.5 #c66e3c22, fixed mask.
Deltas from pass 28, same scorer and mask: silhouette +7.0, layout +12.3 (the engine's tree_v3 limb fix: low socket
elevation 78 deg falling to 26, the drooping limb is gone), edge -8.6 then partly recovered, fine -7.4, colour +2.0.
Base line: ours 0.158 at 89% vs ref 0.195 at 92% - the low mass is FIXED. New flag: ours_trunk 0.032 vs ref 0.144,
the tree_v3 trunk reads thin mid-height (its taper is the engine's geometry; flagged, not chased).
Leaf colour matched to the reference greens by sampling: ref green pixels mean (0.241, 0.296, 0.140), ours were
(0.210, 0.257, 0.102) - too dark and too yellow. Paint fn now brightness 0.88+0.55t by height, mottle 0.85+0.3h,
blue bias 1.18; ours now (0.234, 0.286, 0.127). A brighter/wider variant (0.94/0.38) scored 0.1 worse; kept this.
BBOX refit to tree_v3 bounds ((-8.4,-8.4,0.0),(8.4,8.4,11.5)): crown top and roots were out of frame; score-neutral
(the scorer aligns by bbox) but the render was visually cropped. Porosity on v3: 11.8% in 55 gaps, largest 0.92%,
dominant share 11.2% - many small gaps, none dominant, open crown held.
## SURFACE PATTERN API (core/surfpat1.py, scenes/surfpat1.py): numpy + scipy.sparse, imports nothing from other cores
All measurements report what was PRODUCED; failures name the items, the numbers and the fix. Report items: name, ok, worst, message.

- `mesh_data(V, F) -> V, T, area_t, Nf` : triangulated faces, areas, unit face normals.
- `components(T, nv) -> label per vertex` : connected components (a multi-part mesh is measured and gridded per part).
- `cotan_laplacian(V, T) -> sparse L` ; `curvature(V, F, smooth=1) -> dict(mean H, gauss K, k1, k2, kmax, normal)` per vertex. Checked: cylinder k=1.0000, sphere k=0.9999.
- `bary/sample/closest_on_mesh` : evaluate any per-vertex field at arbitrary surface points; closest point + face + normal for arbitrary 3D points.
- `height_field(V, direction)` : a coordinate as the field. `low_sources(V, F, direction, band)` / `boundary_sources(V, F)` : source vertex sets.
- `geodesic_field(V, F, sources, t_scale=1.0) -> u per vertex` : heat-method distance along the surface, per-component source centring, clamped at 0. Sphere check vs arccos: max err 3%.
- `distortion(V, F, u, lo=0.7, hi=1.4, sources=None) -> Report, per-face |grad u|` : 1.0 = du is a true length. Reports area-weighted mean, range, and the FRACTION OF AREA outside [lo, hi]; faces made only of source vertices are excluded (u = 0 there by definition) and the exclusion is stated.
- `isolines(V, F, f, level) -> list of chains` : exact edge-crossing polylines of f == level, closed flagged.
- `grid_on_surface(V, F, field, u_step, v_step, levels=None, u_range=None, u_start=0.5, curvature_field=None, u_step_fn=None, v_step_fn=None, n_cols=None, v_ref=(1,0,0), stagger=False, min_cols=2, max_stretch=1.4, drop_stretched=True, row_band=0.75, sources=None) -> Grid`
  Rows = iso-lines of the field at levels spaced u_step (or u_step_fn(local curvature)); columns = arclength spacing v_step (or v_step_fn), closed rows close exactly (n=round(L/step)). Grid carries points, face, normal, tangent, u, v, row, col, step_u, step_v, k, speed, real_gap, mats (one 4x4 frame per point, columns = along-row, row-to-row, surface normal), rows, chains, report.
  Report items: parameterisation (distortion), rows, columns (spacing error mean/worst; rows too short for even one column are listed with the fix: fewer columns via v_step_fn/n_cols, accept a fan min_cols=1, or u_range), row_gap (independent measurement: distance to the next level set, same component only; median, 95th percentile, worst WITH LOCATION - a lone worst far from the median is one ring converging, not a systematic error), stretched (points where |grad u| is outside [1/max_stretch, max_stretch]: dropped and listed, never silently placed).
- `tiles(grid, subdiv=4, shrink=0.0, project=True, weld_tol=1e-7) -> dict(V, F, report)` : every grid cell becomes a quad subdivided and projected onto the surface; neighbours share edges exactly through canonical corner keys, so the seam gap before welding is 0.

BUG (found by the sphere-with-height test, fixed): the heat method underflowed on long surfaces - with the textbook time step (mean edge length squared), the heat flow underflows to exactly 0 far from the sources, the normalised gradient is then 0/0, and the Poisson solve returns NaN or a frozen field. Fix: heat step = t_scale * max(mean edge, mesh diagonal / 9)^2, which keeps the flow above underflow everywhere; accuracy unchanged on the hand-check surfaces (cylinder still 1.000, sphere still 3%).

Three-surface proof (scenes/surfpat1.py, docs/surfpat1_sheet.png, 9.2 s): ONE pattern() call with only numbers changed, no per-object branch. Distortion reported BEFORE looks are judged:
- colonnade (6 tubes + slab, sources=low, u 0.45, v 0.5, k_gain 0.6): |grad u| mean 0.997, 1.0% of area outside [0.71,1.40] (1440 source-only faces excluded); columns mean err 1.5% worst 14.6%; row gap median 1.000, p95 28%; worst 1300% is one ring converging on the flat slab top, located at row 8 near (0.12,-0.15,4.90); 18 points dropped as stretched and listed.
- repeated skin (undulating sheet, touching tiles, sources=low, n_cols=11 forced): 0.2% outside; column err 19.5%/23.2% is the price of forcing 11 columns on rows that wanted another count - reported, not hidden; 90 tiles, seam gap 0, weld 1517 pts.
- ribbed shell (doubly curved bump, sources=boundary, k_gain 3.0, depth grows with k): 5.5% of area outside [0.71,1.40] - a doubly curved surface cannot be gridded without stretch (parent: do not force it to zero), the stretched fraction is reported and tiles are placed where stretch is acceptable; the 0.00 end of the range is the faces just past the boundary sources; ribs bunch at the high-curvature rim and element depth grows with k as designed.

## shade1 v7: densification pair, scored (render agent)
Full-frame densify off vs on pair, same tree5 'three4' scene/camera/settings (1000x670, ss=1,
both exposure-matched to the old render), scorer score1 v1.5 #c66e3c22, mask tree_ref#6a6d00df,
--margin 0.05 --pockets, sweep 320/384/448. Overall on-off delta: +0.56 / +0.57 / +0.24 (all
inside the ~1.5 noise band). Per-metric at 384: edge -0.95, color +2.89, fine +1.84, sil -0.12,
layout -0.47 (same sign pattern at 320/448). Edge density does NOT inflate: it drops ~1 pt.
v7 change: densify only edges whose endpoints' splat discs cannot bridge the gap (rv-aware skip),
and new points get true segment world spacing so rv clamps to the densified spacing - this is the
"clamp rv to the densified spacing" step built in, and it also fixed the v6 OOM (leaf edges no
longer subdivide). Pair: renders_shade1/tree_densify-off_v7_0950c87b.png,
renders_shade1/tree_densify-on_v7_2a7b65b5.png (pass+hash8 names, own dir).


FLOWER, 55 petals, clearance 0.008, hub u<0.3 exempt (5782 points), side -1, nothing hand-excluded:
- measured as built (no solve): 54 of 55 petals overlap, 576 of 1485 sheet pairs violate, worst 0.089.
- tilt only (6 deg, the flower's own cap), my solver: 0 of 54 cleared. Tilt cannot clear even the innermost pair (53 vs 54) even with the cap lifted five times.
- pose + shape (curl +-0.8, cup +-0.6, width -35%..+15%, tilt 10, slide 5%), nest(): 0 of 54 cleared. Violation of each sheet drops (53: 0.093 to 0.064, 24: 0.073 to 0.021) but none reaches zero. Final exact check: 377 of 1481 pairs still violate, 56323 points, 2944 crossing edges, worst 0.111. 302 s. Each single parameter alone, range doubled, cannot clear any sheet.
- `stack_capacity` on the flower's own tilt law (5 + 72 t^1.2, lengths 0.5+0.55 t^0.8, thickness 0.012 thinning 35% by the tip): of 54 adjacent layer pairs, 0 clear inside the hub, 45 clear only beyond u 0.55..0.99, and 9 NEVER clear (the 9 innermost: tilt steps 5.00 to 5.60, 5.60 to 6.38 ... 9.14 to 10.16 degrees; step x length is under the needed gap at every u). A linear law over 100 degrees clears all pairs by u 0.84; 140 degrees by u 0.66.
So the answer to "how many could not be cleared and why": at least the 9 innermost layers cannot clear by pose or shape because the tilt law gives them under 1 degree between neighbours; the other 45 clear only past u 0.55. The fix is the placement law (more tilt room, or fewer layers, or a radial offset per layer), not a solver. Not yet tried: letting the solver choose tilt for ALL layers jointly (it only moves a sheet against the sheets before it).

## nest1 follow-up: the joint tilt solve is ruled out, the radial offset is the answer, the calla exam (1:36 PM)
- NO joint tilt solve, by arithmetic, and this is on record so nobody tries it: 9 adjacent layer pairs have tilt step x length under the needed gap at EVERY u (stack_capacity). No pose and no shape can clear them; a joint solve only distributes the failure.
- stack_capacity is an AUTHORING-TIME check, not a post-mortem: run it with (layer count, tilt law, lengths, thickness, gap) before placing anything; it says whether the stack can clear at all and from what u it starts to. It costs milliseconds; the 302 s solve is the wrong time to find out.
- hub_radius corrected: feed the width WHERE THE SHEETS MEET. On the flower, the width at the hub boundary (u=0.3) is already 0.98 of the full width, so the corrected figure is 4.32, essentially the 4.37 from full widths: at u=0.3 the 55 petals carry 27.1 of width, and no hub radius can seat them side by side (circumference at the scene's attach radius 0.03..0.08 is 0.19..0.50). Even the BASE widths (u=0, about 0.03..0.064 each, sum 2.77) need radius 0.44. So the hub is not fixable by a radius: the petals must STACK in projection, which is expected, and clearance must come from tilt spacing plus radial offsets.
- RADIAL OFFSET CONFIRMED arithmetically as the real fix, and it is in the tool: nest1.stack_offsets(tilts, lengths, thickness_fn, clearance, u_free) -> per-layer attachment radii. On the flower law: offsets 0.0089..0.0161 per layer, total receptacle span 0.643 over 55 layers, and with those radii EVERY one of the 54 pairs clears from u 0.30, including the 9 that tilt can never clear. (At u_free=0.3, tilt alone clears 0 of 54.) A real flower's receptacle has a span; that is why its petals can overlap in projection without colliding.
- CALLA through self_clearance (its own sheet, 200x160, clearance 0.008, 6 s): penetration at the stem join confirmed and slightly worse than its own estimate at finer sampling: min face gap -0.0058 in u 0.00..0.08, still negative to u 0.33 (-0.0011 in 0.25..0.33). Clear with margin from u 0.42..0.66 (gap 0.0091..0.0097). NEW failing band it did not report: u 0.67..0.75, min gap 0.0032, 491 points inside the needed gap. Clear again from u 0.75. No exact surface crossings anywhere: the mid-surfaces never pass through each other; the faces interpenetrate by thickness only.
- Controls kept as a test: core/test_nest1.py (spiral face gap 0.0199 vs 0.0200 and -0.0048 vs -0.0050; 9 never-clearing pairs on the flower law; zero offset where tilt already clears).
- self_clearance memory bounded (chunked k-nearest pair collection and chunked ball queries; 2 GB box).

## nest1: self_clearance layer-test bug fixed and pinned (1:42 PM)
BUG (found by the calla agent): self_clearance told layers apart with sv, the arclength across the row from that row's own v=-1 edge. On a sheet whose width changes with u, the sv difference between adjacent rows is the width change, so grid neighbours 0.012 apart read as 0.027 apart and were treated as different layers: false failures that grow with resolution (3 bands at 90x70, 11 at 260x200). Fix: surface separation is computed from GRID INDEX x LOCAL cell size. Same-row pairs use the exact within-row arclength (per-row sv, never compared across rows); different-row pairs use the local row spacing x steps (a width change is not a distance) and the local per-cell across spacing (a row of growing width is not one mean). Pin test in core/test_nest1.py: a tapered rolled sheet, adjacent rows 0.012 apart, must report the same bands at 90x70 and 260x200, in a clear case (hand gap 0.0088..0.020) and a violating case (-0.0008..0.004), both against clearance 0.006. Resolution-dependent band counts are the signature of this bug. After the fix the calla sheet gives the same ok/FAIL band pattern at 90x70 and 260x200 with matching gaps (-0.0058, -0.0028, +0.0032). NOTE: the calla sheet still measures real borderline bands (gaps 0.0027..0.006 against the needed 0.008, bands u 0.25..0.41 and 0.67..0.75), stable across resolutions; those are geometry, not the bug.
The exact-crossing candidate filter uses the same fixed separation.

## nest1: sector_clearance (lateral / azimuth crossings) (1:47 PM)
`sector_clearance(azimuths_deg, radii, half_widths, clearance=0.008, thickness=0.0, pairs='all'|'sequence'|'azimuth'|list, radial_gate=True) -> Result`
Rule: two blades dphi apart at radius r have centrelines 2 r sin(dphi/2) apart; they cross laterally when w_i + w_j exceeds that, need = clearance + thickness more. radii and half_widths are per sheet or per (sheet, band), so a flaring sheet is checked where it flares. radial_gate: a pair stacked >= need apart in radius at that band passes over itself and is exempt (this is what makes stacked layers legal; without it every sorted-adjacency pair fails and the rule is useless). Control: 12 sheets at 30 deg, r=1: limit tan(15) = 0.2679; w=0.2 clears, w=0.3 fails both sides.
CROSS-CHECK on the flower's repo 34-petal build (scenes/sector1_flower.py), against nest's exact edge-triangle crossing test on the same build, measure only:
- sector flags 12 pairs, all consecutive inner sheets (21-22 .. 32-33, 137.5 deg apart, band u=0.3 where r is smallest), sheets 21..33.
- exact check: crossing edges in sequence pairs (25,26),(26,27),(28,29),(29,30),(30,31),(31,32),(32,33); sequence pairs (21,22)..(24,25) are inside the needed gap but NOT crossing. Agreement on the failing range 21..33, sector slightly conservative at the hub band.
- LIMIT, stated plainly: the exact check also finds crossing pairs the sector rule cannot see: (k,k+2),(k,k+3),(k,k+5),(k,k+8) (85, 52.5, 32.5, 20 deg), because the blades curl, so the surface leaves its centreline radius. The sector rule assumes straight blades. Use it as the authoring-time warning; the exact crossing test is the arbiter.
- The flower agent's stated form (w vs r / tan(half the gap)) and this one (w_i + w_j vs 2 r sin(half the gap)) differ by a factor of about 2.4 at 137.5 deg: mine fails at w > 0.93 r per sheet, its at w > 0.39 r. Which is right depends on whether the blades hinge at the axis or beside it; the exact test is the arbiter and the disagreement is recorded for the comparison.
- The flower's repo scene does NOT include its adopted stack_offsets build (its r0 ramp is its own, HUB=1.5, SEARCH=0); this comparison is against the repo scene, not its production numbers.

## The two lateral-clearance formulas, side by side (so the next derivation knows which one the exact test backs)
- nest1 (chord form): sheets i, j cross laterally where w_i + w_j > 2 r sin(dphi/2), r the radius of the band, dphi the azimuth gap.
- the other derivation (reciprocal-tangent form): a sheet crosses where w > r / tan(dphi/2).
- At dphi = 137.5 deg the first fails at w > 0.93 r per sheet, the second at w > 0.39 r: a factor of 2.4. On the 34-petal flower the exact edge-triangle test's crossings start where the CHORD form predicts (consecutive pairs 25-26 onward), so the chord form is the one the exact test backs, on one case so far.
- Framing (also in AUTHORING.md): the sector rule is the authoring-time warning, the exact crossing test is the arbiter. The sector rule assumes straight blades on their centrelines; a curled blade leaves its centreline radius and the radial gate exempts pairs that in fact cross. Do not make the sector rule exact; its conservatism is the feature.

## tree pass 36: root flare = trunk profile opening + diving buttresses (band work ends here per main)
Band 18 (10-15% from bottom) was 0.41: roots left the trunk at 8-19 degrees, radius 1.05 m, length ~4.4 m, so they ran near-horizontal as four thick legs (x -4.46..4.02 at z 0-0.6). Fix per main: not lumps added at the bottom. (a) Trunk profile table opens toward the ground: r/Hs/2 at h=0 0.19->0.22, h=0.06 0.19->0.185, h=0.16 0.19->0.175 (rest unchanged). (b) Roots become buttresses: dive slope x3 (dir z *3.0), radius =0.5*exp(-0.45*k)+0.12 (was 0.8/0.25), scale 1.8 (was ~2.2). Band 18 err 0.41->0.09, mean band error 0.06 H (8% of ref mean band width), trunk at very bottom 0.17 vs ref 0.14. 67.3 grey / 64.8 colour [score1 v1.6 #02d9389e, mask docs/refmasks/tree_ref.png, cam three4]. CORRECTION (main, after reading the clay): metric win, visual miss. The clay shows four flat fins lying on the ground, radiating horizontally like a starfish - not buttresses diving down. The trunk above is a smooth bulge meeting them at a hard edge. The roots have no downward component, no taper into the ground, and meet the trunk at a discontinuity instead of flowing out of it. They are surfaces, not masses; a flat fin at the right width scores well and still reads wrong (fourth time today a number went right while the picture went wrong). The profile table remains the right tool for the trunk's own opening; the root architecture underneath it is still wrong, and the new engine should not inherit these roots. Widest low-quarter mass 0.40 vs ref 0.19 is the fin spread at ground level; the reference ground-clips below f 0.10 so that row is not a target.

## Inheritance for the space-colonization engine (tree work paused per main, Dec 4 13:48)
The branch system is being rebuilt on a new engine (Prusinkiewicz 2007 space colonization; hierarchy from competition, pipe-model taper; acceptance test = full tree with NO leaves). What survives from this line of work and why:
1. LEAF SAMPLING FIX (engine-independent): any leaf mesh whose vertices sit only on its edge zigzag renders as a chain of dots at ANY splat radius (single-leaf test, scenes/leaf1.py). Leaves must be area-sampled across the blade: sample1.sample_mesh at spacing 0.010 = 174 pts/leaf closes the silhouette; shipped LEAFSAMP 0.030 = 24 pts/leaf is the render box's memory ceiling, not a quality choice. Renderer taking points+normals directly would triple the density ceiling (AUTHORING.md).
2. TAG-SLICING TECHNIQUE: when a silhouette band is wrong, slice the realized meshes per tag by z and ask which tag occupies the band, not which parameter drives it. It killed two wrong hypotheses (socket height, clump leash) in one measurement: band 6 was twigs (7.6 m wide), not limbs (1.8) or base (1.1).
3. GROW-CONTAINMENT LESSON: a growth-time containment field looser than the prune envelope leaves thick mid-members outside the envelope that tip-pruning can never remove. Containment during growth must hug the final envelope, loosened only where fill is wanted (the shelf pancake, crown_grow = crown + ellipsoid z 4.5 [8.5,8.5,0.8]).
4. TOOLING: band profile = score.py --pockets (20 bands, width/silhouette height, diagnostic not scored); fixed mask docs/refmasks/tree_ref.png; SCORING.md records the dot-stipple false-positive class.
5. REFERENCE SCENE: scenes/tree6.py + engine/programs/tree_v3.json at this commit is the fractal baseline. Its known wrongness: recursion with a generation counter gives no branch KINDS (primary/secondary/twig/fine-twig are one object at different scales), and leaves are sprinkled at twig tips belonging to no branch, which is why the crown masses. The no-leaves test can be run against it (NOSAMP=1 or the sample1 path both render; GREY=1 for clay).
 3fdfc09 (tree pass 36: root flare = profile opening + diving buttresses, band 18 0.41->0.09; inheritance LOG for the new engine)

Why no correction ships. Five candidate tests, all measured, all fail: no spectral peak (1.3x median in the speckled
render, 1.6x in the clean one: the artifact is broadband, so there is no lattice frequency); 95% of edge pixels are in
components of 20 px or more (the specks chain along twigs); a 3x3 median removes 3% of them; blurring both sides at
sigma 1-2 leaves the gap at 1.99/1.93/1.86; and a density threshold on bright thin features measures 7.1% for the
speckled render, 5.0% for the clean one and 34.3% for the reference PHOTO, so any threshold that fires on the artifact
fires harder on the reference. Three quarters of the pay-off is tone, which no high-frequency filter touches.

What ships: core/speckle1.py (stats, despeck, add_from) with scripts/test_speckle1.py, scripts/speckle.py as the
command line, and the section in docs/SCORING.md. Diagnostic only: no term, no weight, no score moved, and the scorer id
stayed score1 v1.6 #02d9389e, verified by re-scoring p32 (62.96) and p33 (61.11) after the change.

Also worth recording: p32 and p33 are not a clean A/B of the artifact. 23% of pixels differ by more than 10/255 and the
crown's twig structure changed (p32 carries many more fine twigs, p33 fewer and chunkier limbs), so part of the 1.85 was
never the dots.

## pass 26 (agent: advanced buildings) - the massing is driven by the reference band table

Not hand-placed. The scene now holds the reference's own silhouette width per twentieth of height (band 1 at the top, from the scorer's band line) and a fit pass that scales each stack's plan about the silhouette centre until the stack's width at its mid height matches the table. Widths only: heights and stacking order are untouched, so the tree cannot break.

  REF_BAND_W = 0.06 0.17 0.20 0.21 0.47 0.50 0.52 0.54 0.54 0.57 0.55 0.57 0.59 0.56 0.56 0.56 0.57 0.62 0.62 0.73

Three things that matter if you reuse this:
- The normalising base must be the width of the whole composition, not the podium. With the podium the base every band above it came out too narrow.
- One pass is not enough, because scaling one stack changes the silhouette the next is measured against. Damped iteration converges: k = 1 + 0.6 (target/current - 1), clamped to 0.78..1.30, eight passes.
- A full step per pass diverges: the first version reached k = 1.8 per pass and pushed bands 3-4 to 0.59 against the reference's 0.28.

Measured, mean absolute band error: 0.090 before, 0.055 after. Best bands are 8-15, all within 0.04. Worst are band 4 (+0.21, the crown zone) and band 16 (-0.15, the base).

Wings: they now wear the same punched wall as the stacks with an opaque back plane, and the crown cage is narrowed to 0.58 of its mass (it was 0.92 and it was what held band 4 wide). Wings help the profile - with WINGS=0 the mean error goes to 0.074 - so they stay.

## tree pass 35: crown_grow was the band-6 filler; shelf pancake replaces it
Socket-height test (t_range 0.68->0.78): limb low extent shrank (+-1.5 -> +-0.9 m) but band 14 (score.py, from top; = 30-35% from bottom) did not move (0.71 vs 0.69 error). Per-tag x-extent by z slice showed the band is TWIGS (x -6.2..1.7 at z 3.45-4.0), not limbs or sockets. prune_tips max_radius 0.09->0.26: zero change, the wide low twigs are mid-members, not tips. Cause: crown_grow contained growth inside two fat ellipsoids (z 3.9, radii [9.5,9.5,1.9]) - far below and wider than the crown profile, and only tips get pruned back. Fix: crown_grow = crown profile + one shelf ellipsoid (centre z 4.5, radii [8.5,8.5,0.8]) so twigs fill the shelf shoulder but cannot grow below it. Band profile [score1 v1.6 #02d9389e, mask docs/refmasks/tree_ref.png, cam three4, clay GREY]: mean error 0.27 -> 0.09 of silhouette height (34% -> 12% of ref mean band width); band 14: 0.69 -> 0.07; shelf band 13: 0.23 -> 0.22; worst remaining is band 18 (root flare zone, 0.41, trunk refit territory). Overall 64.5 colour (sil 63.0 edge 66.8 color 43.4 fine 62.5 layout 91.2) vs 65.2 engine-refit baseline on the old crown_grow: -0.7, inside noise; the bands were the target. Mid bands 7-13 closed with the shelf pancake (errors <= 0.1 except band 13 at 0.22), so the leash test is deferred - the mid deficit was twigs drooping below the envelope, not clumps held short of it. Leaf note from main: LEAFSAMP 0.030 = 24 pts/leaf is the box's memory ceiling, not where the leaf reads; the leaf reads at 174 pts (0.010). Renderer taking points+normals directly is the change to ask for when leaf density OOMs (3.5x, in AUTHORING.md).

## form and texture reported separately, always (scoring agent)

The score is one number over five terms and a texture difference reads exactly like a form difference. Three passes
today died of that: the tree's dots, the sunflower's dark gradient, the fox's ground shadow were texture pretending to
be form. So every score now carries two labelled numbers, decomposed from the terms that already exist.

  FORM    silhouette, layout, the 8x8 edge distribution correlation, the fine term's per-scale spatial agreement
  TEXTURE edge density, strength and orientation mix, the colour term, the fine term's energy ratios

No weight changed: each component keeps the weight it had, and the overall is exactly 0.58 x form + 0.42 x texture,
0.58 and 0.42 being the weight mass in each bucket. core/formtex1.py, scripts/formtex.py, scripts/test_formtex1.py
(which also rebuilds m_edge and m_fine from their own parts, so the split's constants fail loudly if those formulas
ever move), two lines on the panel, and the section in docs/SCORING.md. Scorer id unchanged (score1 v1.6 #02d9389e) and
the overall values are bit-identical: p32 62.96, p33 61.11 re-scored after the change.

The tree, p32 vs p33, in one pass:

  p32  overall 62.96   FORM 63.1   TEXTURE 62.8
  p33  overall 61.11   FORM 62.2   TEXTURE 59.6
  gap +1.85 = form +0.50 (27%) + texture +1.35 (73%)

Form 0.87 apart (same shape, inside the noise band), texture 3.21 apart, and the dose test says the speckle alone is
worth 1.31 of the 1.85. Same form; same texture once the sparkle is discounted. The rule that follows is in SCORING.md:
a texture-carried difference is a statement about how photographic the render looks, not about the object, and it is to
be ignored rather than corrected.

## where the mass sits, per band: is the tree in the wrong place or the wrong shape? (scoring agent)

Main asked for a placement number to sit beside the heatmap: crown or mass centroid against the reference, per band,
because "a render can be the right shape and in the wrong place". core/shift1.py, scripts/test_shift1.py (6 cases, 24
checks, 0 failures), and scripts/score.py prints it; one line on the panel. Diagnostic only: NOT in the overall, no
weight touched, scorer id unchanged (score1 v1.6 #02d9389e), p32 62.96 and p33 61.11 bit-identical after the change.

The first version of the number was wrong in the way that matters, and the test suite did not catch it because the
synthetic cases were too kind. It reported band 7 of the tree at -0.41 of width, which reads as a trunk 0.4 widths
too far left. The edges in that band are the same in both silhouettes (0.88 of frame width against 0.95): the band
covers the same ground, only the weight inside it is on the other side. So every band is now classified - shifted /
wider / narrower / lopsided / distribution / aligned - and only "shifted" (both edges moving together) counts as
placement. Case 6 of the test is that exact shape: a bar added on one side must be called a width difference and must
not move the placement number.

What it says about the tree (p32 / p33 against tree_ref#6a6d00df): crown +0.012 / +0.010 of its own width to the
right, whole-subject centroid -0.063 / -0.069, vertical 0.000, no band moved as a whole in either render. Widest
centroid difference is band 7 at -0.405 / -0.420, kind distribution. Band 8 is where the real difference is: ours
0.46 of frame width against the reference's 0.16, extra mass on the left low down - the same region the silhouette
panel shows blue.

Stated limit, in SCORING.md as well: the comparison is bbox-aligned, so a whole-subject translation is normalised
away by design and this number measures mass distribution inside the silhouette, not position in the frame. Overfit
caveat as always: n=2 renders on one scene, so the offsets are a description of these two renders, not a calibrated
threshold.

## magnitude without a kind is not a measurement (scoring agent, general rule)

Main's point after the mass-placement fix, and it is a better rule than the metric that produced it: the first version
of the placement number read band 7 of the tree at -0.41 of width, which reads as a trunk four tenths of a width too
far left, and the edges in that band were the same in both silhouettes - the weight inside had moved, nothing had
displaced. Same shape of error as the speckle field reading as an edge score and the flat fin at the right width
reading as fixed roots: arithmetically right, describing the wrong thing, sending the reader to the wrong fix.

So docs/SCORING.md now carries it as a general rule, above the diagnostic list: every geometric measurement of two
shapes reports a KIND and a magnitude, the kinds are defined before the number is quoted, only the kinds that are the
thing count toward the thing, and a magnitude whose kind cannot be settled is not reported as a magnitude. The tests
carry one case per kind, and the case that earns its place is a large magnitude with the wrong kind.

Applied where it already holds (band profile direction, base line trunk-or-limb, per-band kinds in shift1, the
form/texture split, edge and fine as sums over named components) and stated as the standard the next diagnostic has to
meet. No code change, no score change, no weight touched.

## pass 27 (agent: advanced buildings) - the scrim comes off, the wings become floor plates, the blowout is found

Three changes, one pass, all in the clay view at 400 px.

The diagonal lattice. It was on every stack and it read as a construction scrim, so it now sits only on the main base, which is the one place the reference carries a diagonal exoskeleton. Secondary, connector and right-hand masses lose it entirely. Mean absolute band error: 0.055 -> 0.059 (four thousandths, inside noise). The scrim was not carrying the silhouette.

The wings. A solid box with a tray around it read as a pale slab. Each wing is now two floor plates 0.45 m thick, a glazed band between them in the opaque frame group, and three columns at the free end. That is what the reference's projections are: cantilevers, not boxes.

The blowout. The white area was not emission. It was the lighting sum clipping on a face square to the key. There is no emission term in the clay pass; the key and ambient together exceeded 1.0. Key scaled to 0.56 and ambient to 0.40, wrap 0.58. Measured after: zero pixels above 250 in the subject, maximum 220, mean 100.8. Before, the wing tops sat at 255 across whole plates.

Also worth recording: scenes/bldg1.py had accumulated duplicate `def wing` and `def bridge` definitions over earlier passes, and the last definition wins. An edit to the first wing body had no effect on the render at all for two passes. If a change renders identically, check for a duplicate definition before touching the geometry again.

## The four-way check on the flower's real production build (1:53 PM) - the chord form's backing does NOT survive curled geometry
Build: the flower agent's own scene (committed unchanged), NPETALS=34 WF=0.7 Q=0.9 ATTACH=nest (nest1.stack_offsets radii) CUPK=1 CLAW=0.5 CLEAR=0.008, without and with WSX_FILE=out/wsx.npy (the per-petal width table, evidence only). Radii, azimuths and half-widths for sector_clearance MEASURED ON THE BUILT SHEETS per u band (8 bands from u 0.3), not reconstructed from the law. scenes/sector1_prod.py.
WITHOUT the width table: exact edge-triangle crossings in 5 pairs: (18,21),(29,31),(30,32),(31,33),(32,33) (32 edges). The flower's cell rule (core/sector1.sector_check) flags 7 pairs: all 5 real ones plus (27,29),(28,30). My chord rule flags only (32,33). So on the real curled build the chord rule UNDER-WARNS 4 of 5 and the cell rule over-warns by 2 and catches all 5.
WITH the width table (the zero-crossing build): exact_only (the flower's standalone, which calls nest1._crossings) and my exact test agree: 0 crossing edges. Each sector rule keeps one conservative flag at the innermost tips near the axis (chord: (32,33) at u~0.95, r=0.013; cell: (30,32)); neither crosses. My signed test still finds 10 pairs inside the needed gap WITHOUT crossing (worst 0.109): petals sitting inside each other's cups near the bud. The width table zeroes crossings, not contact.
VERDICT on the two lateral formulas, third check, now on the production build: the chord form 2 r sin(dphi/2) was backed by the exact test on the repo scene with LAW-derived straight-blade inputs. On the real curled build, with radii and widths measured on the sheets, the chord rule misses 4 of 5 true crossing pairs: the straight-blade assumption is doing the work, exactly the limit the LOG warned about. The flower's cell rule (angular extents in real radius x height cells) is the better warning on curved sheets. Guidance for the gap term the flower is building: the chord form is fine as the straight-blade approximation for the LAW at authoring time; the warning on the BUILT shape should be the cell rule or the exact test.

## pass 27 (agent: advanced buildings) - the scrim comes off, the wings become floor plates, the blowout is found

Three changes, one pass, all in the clay view at 400 px.

The diagonal lattice. It was on every stack and it read as a construction scrim, so it now sits only on the main base, which is the one place the reference carries a diagonal exoskeleton. Secondary, connector and right-hand masses lose it entirely. Mean absolute band error: 0.055 -> 0.059 (four thousandths, inside noise). The scrim was not carrying the silhouette.

The wings. A solid box with a tray around it read as a pale slab. Each wing is now two floor plates 0.45 m thick, a glazed band between them in the opaque frame group, and three columns at the free end. That is what the reference's projections are: cantilevers, not boxes.

The blowout. The white area was not emission. It was the lighting sum clipping on a face square to the key. There is no emission term in the clay pass; the key and ambient together exceeded 1.0. Key scaled to 0.56 and ambient to 0.40, wrap 0.58. Measured after: zero pixels above 250 in the subject, maximum 220, mean 100.8. Before, the wing tops sat at 255 across whole plates.

Also worth recording: scenes/bldg1.py had accumulated duplicate `def wing` and `def bridge` definitions over earlier passes, and the last definition wins. An edit to the first wing body had no effect on the render at all for two passes. If a change renders identically, check for a duplicate definition before touching the geometry again.

## pass 28 (agent: advanced buildings) - a duplicate build, a build-time guard, and the reference's facade measured

The podium was built twice. Every number in the "the numbers" block existed as two identical copies, so every podium element was added twice at the same coordinates. That is a coplanar double surface and it is the fine light-dark checker that made the stacks read as knitted fabric rather than as a wall. Removed; one copy of the podium now.

Two definitions of eight names. `body`, `bridge`, `cage`, `colonnade`, `envelope`, `mass`, `plates` and `tray` were each defined twice in the file, and Python keeps the last. An edit to the first `wing` body rendered identically for two passes because the second definition was in force. The file now prints, at build time, each definition's source hash and a `SHADOWED xN` line naming the duplicate line numbers. Rule, recorded in AUTHORING.md: a render identical to the last one is a claim the edit did not take, and the guard is the cheap check.

The reference's facade, measured rather than assumed. Run-length analysis on two facade patches at full resolution (threshold at (mean+min)/2): dark runs are 2 px wide with light runs of 5-14 px between them, horizontally and vertically. At the reference's own scale (about 16 px/m) that is thin dark lines of roughly 0.12 m against light fields of 0.3-0.9 m: a curtain wall of fine mullions and slab lines, not punched masonry cells. Our openings are the inverse of that, thick dark holes with piers thinner than the opening, which is why the wall reads as a dark grid. The cell question is therefore not a proportion constant to retune but a different facade type; recorded before changing it.

Anti-aliasing. `SS` is the supersample factor and it defaults to 2-3 in `scripts/mesh_scene.py`; every render this session was made at `SS=1`, which is why every silhouette edge is stair-stepped. Raising it is not available on this machine: `SS=2` and `SS=3` at 760 px both die silently after the displacement pass, and a 1520 px frame at `SS=1` dies in the blue-noise sampling, on a box with 2 GB. An anti-aliased frame needs either a smaller subject frame, a memory-lean render path, or the renderer's own change; that is a render-side question, not a scene one.
With that, the punched wall reads as a wall: light piers, dark openings with a dark rim, no dots, no bleed into the hole. Two faults were real and separate - the back plane in a transparent group (pass 23) and the sampling (this pass).

## fix1: sweep_field seam + shadow/hole specks (general tools, measured on the fox as one exam subject)
DEFECT 1 cause: core41.sweep_field looked up the nearest PATH SAMPLE by integer index and used that sample's frame, centre and section. At every switch of the nearest sample the section/frame jumped by one path step, so the field had a step there and its finite-difference gradient was wrong. Second cause, found by testing each member alone at 0.09 mm steps: with cap='round' the cap distance (|(xb,xc,t)|-1)*min(w,h) has |grad| = min(w,h)/w, not 1, whenever w != h, and its gradient jumps at the cap/body join.
Fix (both in sweep_field, general): (a) smooth_lookup=True (default): fractional path position by Newton steps along the tangent, with P,T,B,N,w,h,n,dx,dy interpolated there; (b) round cap closed with q3=sqrt(q^2+t^2), d=(q3-1)/|grad q3|, equal to the section distance in value and gradient at the join. smooth_lookup=False restores the old behaviour. No smoothing pass on normals.
Measure (scripts/field_gradient_consistency.py: gradient at step h vs h/10, per sample, same blended field): fox samples 89,493 before -> 89,913 after: inconsistent (dot<0.99) 459 -> 20; <0.9 202 -> 6. Per member alone at 0.09 mm: haunch 7173 -> 5 of ~2850, neck 5602 -> 0, fleg 11341 -> 0, torso 1275 -> 0.
Neighbour-dot metric (8 nearest, scripts/normal_neighbour_dot.py): <0.8: 884 -> 524, <0.5: 165 -> 73. The remainder is ears (493 of 524; 72 of 73) and eyes: a 7 to 18 mm thick blade with a ~3 mm rim sampled at 3.5 mm, where neighbours really face different ways (158 of the 524 have an opposite-facing neighbour). That is geometry at the sample spacing, not a field seam, so the neighbour-dot target of ~0 is NOT reached on that metric. Worst 20 by neighbour dot: mean |grad| 1.86 -> 1.05 (one point at 0.21 remains).
DEFECT 2: experiment first, as asked. Same samples, shade1.render shadow=False, ao=0: specks gone (dark-pixel count 87 at 1600x1200 on a relative metric -> 4). shadow off alone -> 5; ao off alone -> 30. So shadow, not AO and not the normals.
Causes found in shade1: (1) the pixel's depth is one value per splat disc; shading position now put on the point's tangent plane (tangent_plane=True). (2) hole fill took depth from the nearest neighbour but the vertex id from a maximum filter over ids, i.e. a different neighbour: depth and vertex now from the same neighbour. (3) the real specks: discs of 0.9 spacing leave pinholes where points are 1.2-1.3 spacings apart (sampler allows 1.28), the pixel then shows the FAR side of the model (47-216 mm deeper, in shadow). New see_through pass in splat_cam: a hit pixel deeper than 2.5 spacings behind >= 13 of its 24 neighbours takes the nearest of those. Also a slope-scaled shadow bias (slope_bias) that reflects the map footprint; it did not change the count by itself.
Result (1600x1200 clay, flat grey background, bloom 0): connected dark specks 22 -> 4 (pixels 41 -> 11). Not zero. Remaining specks are single pinholes larger than the 5x5 window or on the terminator. Side effect to check on other subjects: see_through merges real gaps under ~2 px wide; opt out with splat_cam(see_through=False).
Renders: renders_fix1/F_cmp_clay.png, F_crop_clay.png (before | after), F_after_color.png (colour, with its clay beside it). Flat 0.5 grey, no sky/ground/bloom.

### fix1 addendum: regression on thin geometry, and a process rule
Thin-subject regression (scripts/thin_regression.py, SHDIR=old|new): a lattice of 2 mm and 4 mm rods in 4 cm cells, 4 mm point spacing, 900x900, flat grey. Foreground pixels old 383,367, new 383,583 (+0.06%); mean abs luminance diff 0.30/255; 2,867 px differ by more than 20 (shading, not coverage). Rods and the openings between them survive see_through. Not run: tree foliage and building lattice scenes (the scene scripts need their own build; the renderer agent was asked to).
RULE: a change to a shared default (sweep_field, shade1, sample1) gets a before/after regression render on one thin subject and one solid subject BEFORE it is pushed. fix1 was pushed first and tested after; do not repeat that.

## pass 27 (agent: advanced buildings) - the scrim comes off, the wings become floor plates, the blowout is found

Three changes, one pass, all in the clay view at 400 px.

The diagonal lattice. It was on every stack and it read as a construction scrim, so it now sits only on the main base, which is the one place the reference carries a diagonal exoskeleton. Secondary, connector and right-hand masses lose it entirely. Mean absolute band error: 0.055 -> 0.059 (four thousandths, inside noise). The scrim was not carrying the silhouette.

The wings. A solid box with a tray around it read as a pale slab. Each wing is now two floor plates 0.45 m thick, a glazed band between them in the opaque frame group, and three columns at the free end. That is what the reference's projections are: cantilevers, not boxes.

The blowout. The white area was not emission. It was the lighting sum clipping on a face square to the key. There is no emission term in the clay pass; the key and ambient together exceeded 1.0. Key scaled to 0.56 and ambient to 0.40, wrap 0.58. Measured after: zero pixels above 250 in the subject, maximum 220, mean 100.8. Before, the wing tops sat at 255 across whole plates.

Also worth recording: scenes/bldg1.py had accumulated duplicate `def wing` and `def bridge` definitions over earlier passes, and the last definition wins. An edit to the first wing body had no effect on the render at all for two passes. If a change renders identically, check for a duplicate definition before touching the geometry again.

## pass 28 (agent: advanced buildings) - a duplicate build, a build-time guard, and the reference's facade measured

The podium was built twice. Every number in the "the numbers" block existed as two identical copies, so every podium element was added twice at the same coordinates. That is a coplanar double surface and it is the fine light-dark checker that made the stacks read as knitted fabric rather than as a wall. Removed; one copy of the podium now.

Two definitions of eight names. `body`, `bridge`, `cage`, `colonnade`, `envelope`, `mass`, `plates` and `tray` were each defined twice in the file, and Python keeps the last. An edit to the first `wing` body rendered identically for two passes because the second definition was in force. The file now prints, at build time, each definition's source hash and a `SHADOWED xN` line naming the duplicate line numbers. Rule, recorded in AUTHORING.md: a render identical to the last one is a claim the edit did not take, and the guard is the cheap check.

The reference's facade, measured rather than assumed. Run-length analysis on two facade patches at full resolution (threshold at (mean+min)/2): dark runs are 2 px wide with light runs of 5-14 px between them, horizontally and vertically. At the reference's own scale (about 16 px/m) that is thin dark lines of roughly 0.12 m against light fields of 0.3-0.9 m: a curtain wall of fine mullions and slab lines, not punched masonry cells. Our openings are the inverse of that, thick dark holes with piers thinner than the opening, which is why the wall reads as a dark grid. The cell question is therefore not a proportion constant to retune but a different facade type; recorded before changing it.

Anti-aliasing. `SS` is the supersample factor and it defaults to 2-3 in `scripts/mesh_scene.py`; every render this session was made at `SS=1`, which is why every silhouette edge is stair-stepped. Raising it is not available on this machine: `SS=2` and `SS=3` at 760 px both die silently after the displacement pass, and a 1520 px frame at `SS=1` dies in the blue-noise sampling, on a box with 2 GB. An anti-aliased frame needs either a smaller subject frame, a memory-lean render path, or the renderer's own change; that is a render-side question, not a scene one.

## pass 29 (agent: advanced buildings) - the connector is four bands, and every render now states its own inputs

The connector was one box 36 m tall and 18 m wide standing in the middle of the composition. A single blank plane that size is a massing fault before it is a material one: it catches the key flat on, so no treatment of it can read as anything but the palest surface in the frame. It is now four stacked bands of 18 m, alternating in and out in plan (shrink 0.10, -0.08, 0.14), with a projecting tray at every break. Total height is unchanged, so the fitted band profile does not move. The middle of the frame now carries three horizontal breaks instead of one unbroken plane.

Every render now prints the flags that change its image, with the definition guard: `[render] W=520 H=712 SS=2 SPS=1.0 CLAY=1 BLUE=frame BLUE_DENS=20`. Two passes went to an unknown default in this project today (a shadowed definition and `SS`), and both would have been caught by the render saying what it was. A render that does not state its inputs is not evidence.

## pass 27 (agent: advanced buildings) - the scrim comes off, the wings become floor plates, the blowout is found

Three changes, one pass, all in the clay view at 400 px.

The diagonal lattice. It was on every stack and it read as a construction scrim, so it now sits only on the main base, which is the one place the reference carries a diagonal exoskeleton. Secondary, connector and right-hand masses lose it entirely. Mean absolute band error: 0.055 -> 0.059 (four thousandths, inside noise). The scrim was not carrying the silhouette.

The wings. A solid box with a tray around it read as a pale slab. Each wing is now two floor plates 0.45 m thick, a glazed band between them in the opaque frame group, and three columns at the free end. That is what the reference's projections are: cantilevers, not boxes.

The blowout. The white area was not emission. It was the lighting sum clipping on a face square to the key. There is no emission term in the clay pass; the key and ambient together exceeded 1.0. Key scaled to 0.56 and ambient to 0.40, wrap 0.58. Measured after: zero pixels above 250 in the subject, maximum 220, mean 100.8. Before, the wing tops sat at 255 across whole plates.

Also worth recording: scenes/bldg1.py had accumulated duplicate `def wing` and `def bridge` definitions over earlier passes, and the last definition wins. An edit to the first wing body had no effect on the render at all for two passes. If a change renders identically, check for a duplicate definition before touching the geometry again.

## pass 28 (agent: advanced buildings) - a duplicate build, a build-time guard, and the reference's facade measured

The podium was built twice. Every number in the "the numbers" block existed as two identical copies, so every podium element was added twice at the same coordinates. That is a coplanar double surface and it is the fine light-dark checker that made the stacks read as knitted fabric rather than as a wall. Removed; one copy of the podium now.

Two definitions of eight names. `body`, `bridge`, `cage`, `colonnade`, `envelope`, `mass`, `plates` and `tray` were each defined twice in the file, and Python keeps the last. An edit to the first `wing` body rendered identically for two passes because the second definition was in force. The file now prints, at build time, each definition's source hash and a `SHADOWED xN` line naming the duplicate line numbers. Rule, recorded in AUTHORING.md: a render identical to the last one is a claim the edit did not take, and the guard is the cheap check.

The reference's facade, measured rather than assumed. Run-length analysis on two facade patches at full resolution (threshold at (mean+min)/2): dark runs are 2 px wide with light runs of 5-14 px between them, horizontally and vertically. At the reference's own scale (about 16 px/m) that is thin dark lines of roughly 0.12 m against light fields of 0.3-0.9 m: a curtain wall of fine mullions and slab lines, not punched masonry cells. Our openings are the inverse of that, thick dark holes with piers thinner than the opening, which is why the wall reads as a dark grid. The cell question is therefore not a proportion constant to retune but a different facade type; recorded before changing it.

Anti-aliasing. `SS` is the supersample factor and it defaults to 2-3 in `scripts/mesh_scene.py`; every render this session was made at `SS=1`, which is why every silhouette edge is stair-stepped. Raising it is not available on this machine: `SS=2` and `SS=3` at 760 px both die silently after the displacement pass, and a 1520 px frame at `SS=1` dies in the blue-noise sampling, on a box with 2 GB. An anti-aliased frame needs either a smaller subject frame, a memory-lean render path, or the renderer's own change; that is a render-side question, not a scene one.

## pass 29 (agent: advanced buildings) - the connector is four bands, and every render now states its own inputs

The connector was one box 36 m tall and 18 m wide standing in the middle of the composition. A single blank plane that size is a massing fault before it is a material one: it catches the key flat on, so no treatment of it can read as anything but the palest surface in the frame. It is now four stacked bands of 18 m, alternating in and out in plan (shrink 0.10, -0.08, 0.14), with a projecting tray at every break. Total height is unchanged, so the fitted band profile does not move. The middle of the frame now carries three horizontal breaks instead of one unbroken plane.

Every render now prints the flags that change its image, with the definition guard: `[render] W=520 H=712 SS=2 SPS=1.0 CLAY=1 BLUE=frame BLUE_DENS=20`. Two passes went to an unknown default in this project today (a shadowed definition and `SS`), and both would have been caught by the render saying what it was. A render that does not state its inputs is not evidence.

## pass 30 (agent: advanced buildings) - the duplicate becomes a build failure, the scene prints its numbers, and the facade inverts

Three things, all of them about a build stating what it is.

A shadowed definition now refuses the build. `_guard()` prints every definition's source hash and exits non-zero naming the duplicates, because a second definition silently making the first dead is a failure, not a line to scroll past. To make the build run at all, the eight duplicates were removed: the second copies of `mass`, `body`, `envelope`, `plates`, `cage`, `bridge`, `colonnade` and `tray` are gone and the first copies stand. Note which copy was in force before: the second, so the facade edit made at the first copy had been rendering as nothing.

The scene prints its own numbers next to the render flags: `[scene] WIN={...} STEP=0.38 WINDOW_LEVELS=(2, 3) WINGS=1 FUSE=False GLASS=0`. The window parameters are one `WIN` dict that both the geometry and the print read, so the two cannot drift apart.

The facade inversion, first pass. The reference's bays measure about 1.5-2 m at its own scale (10 px/m over a 140 m composition) with mullions near 0.2 m, so the bays are finer and the solid parts thinner than ours were. `adv1.windows` gained a `zfill` parameter (it was hard-coded at 0.6 of the floor, which capped every opening at 2.5 m and forced a spandrel no setting could remove), and the windowed levels now cut 3.0 m of a 3.4 m bay to 0.86 of the floor, leaving a 0.4 m mullion and a 0.6 m slab band: glazing with mullions rather than punched holes. The glass facades also gained sub-mullions at 0.85 m, because a bay that reads as one dark rectangle is a flat-on face with nothing at its own scale. The podium now reads as glazing with mullions; the windowed stacks still read coarser than the reference, and the next step is to take the bay pitch from 2.6 m to about 1.9 m with 0.6 m sub-mullions.

Recorded for the LOG, from Main: a large plane facing the key has nothing to read at its own scale, so the fix is to break the plane or to give it detail at that scale, and no amount of material tuning does either.

## pass 27 (agent: advanced buildings) - the scrim comes off, the wings become floor plates, the blowout is found

Three changes, one pass, all in the clay view at 400 px.

The diagonal lattice. It was on every stack and it read as a construction scrim, so it now sits only on the main base, which is the one place the reference carries a diagonal exoskeleton. Secondary, connector and right-hand masses lose it entirely. Mean absolute band error: 0.055 -> 0.059 (four thousandths, inside noise). The scrim was not carrying the silhouette.

The wings. A solid box with a tray around it read as a pale slab. Each wing is now two floor plates 0.45 m thick, a glazed band between them in the opaque frame group, and three columns at the free end. That is what the reference's projections are: cantilevers, not boxes.

The blowout. The white area was not emission. It was the lighting sum clipping on a face square to the key. There is no emission term in the clay pass; the key and ambient together exceeded 1.0. Key scaled to 0.56 and ambient to 0.40, wrap 0.58. Measured after: zero pixels above 250 in the subject, maximum 220, mean 100.8. Before, the wing tops sat at 255 across whole plates.

Also worth recording: scenes/bldg1.py had accumulated duplicate `def wing` and `def bridge` definitions over earlier passes, and the last definition wins. An edit to the first wing body had no effect on the render at all for two passes. If a change renders identically, check for a duplicate definition before touching the geometry again.

## pass 28 (agent: advanced buildings) - a duplicate build, a build-time guard, and the reference's facade measured

The podium was built twice. Every number in the "the numbers" block existed as two identical copies, so every podium element was added twice at the same coordinates. That is a coplanar double surface and it is the fine light-dark checker that made the stacks read as knitted fabric rather than as a wall. Removed; one copy of the podium now.

Two definitions of eight names. `body`, `bridge`, `cage`, `colonnade`, `envelope`, `mass`, `plates` and `tray` were each defined twice in the file, and Python keeps the last. An edit to the first `wing` body rendered identically for two passes because the second definition was in force. The file now prints, at build time, each definition's source hash and a `SHADOWED xN` line naming the duplicate line numbers. Rule, recorded in AUTHORING.md: a render identical to the last one is a claim the edit did not take, and the guard is the cheap check.

The reference's facade, measured rather than assumed. Run-length analysis on two facade patches at full resolution (threshold at (mean+min)/2): dark runs are 2 px wide with light runs of 5-14 px between them, horizontally and vertically. At the reference's own scale (about 16 px/m) that is thin dark lines of roughly 0.12 m against light fields of 0.3-0.9 m: a curtain wall of fine mullions and slab lines, not punched masonry cells. Our openings are the inverse of that, thick dark holes with piers thinner than the opening, which is why the wall reads as a dark grid. The cell question is therefore not a proportion constant to retune but a different facade type; recorded before changing it.

Anti-aliasing. `SS` is the supersample factor and it defaults to 2-3 in `scripts/mesh_scene.py`; every render this session was made at `SS=1`, which is why every silhouette edge is stair-stepped. Raising it is not available on this machine: `SS=2` and `SS=3` at 760 px both die silently after the displacement pass, and a 1520 px frame at `SS=1` dies in the blue-noise sampling, on a box with 2 GB. An anti-aliased frame needs either a smaller subject frame, a memory-lean render path, or the renderer's own change; that is a render-side question, not a scene one.

## pass 29 (agent: advanced buildings) - the connector is four bands, and every render now states its own inputs

The connector was one box 36 m tall and 18 m wide standing in the middle of the composition. A single blank plane that size is a massing fault before it is a material one: it catches the key flat on, so no treatment of it can read as anything but the palest surface in the frame. It is now four stacked bands of 18 m, alternating in and out in plan (shrink 0.10, -0.08, 0.14), with a projecting tray at every break. Total height is unchanged, so the fitted band profile does not move. The middle of the frame now carries three horizontal breaks instead of one unbroken plane.

Every render now prints the flags that change its image, with the definition guard: `[render] W=520 H=712 SS=2 SPS=1.0 CLAY=1 BLUE=frame BLUE_DENS=20`. Two passes went to an unknown default in this project today (a shadowed definition and `SS`), and both would have been caught by the render saying what it was. A render that does not state its inputs is not evidence.

## pass 30 (agent: advanced buildings) - the duplicate becomes a build failure, the scene prints its numbers, and the facade inverts

Three things, all of them about a build stating what it is.

A shadowed definition now refuses the build. `_guard()` prints every definition's source hash and exits non-zero naming the duplicates, because a second definition silently making the first dead is a failure, not a line to scroll past. To make the build run at all, the eight duplicates were removed: the second copies of `mass`, `body`, `envelope`, `plates`, `cage`, `bridge`, `colonnade` and `tray` are gone and the first copies stand. Note which copy was in force before: the second, so the facade edit made at the first copy had been rendering as nothing.

The scene prints its own numbers next to the render flags: `[scene] WIN={...} STEP=0.38 WINDOW_LEVELS=(2, 3) WINGS=1 FUSE=False GLASS=0`. The window parameters are one `WIN` dict that both the geometry and the print read, so the two cannot drift apart.

The facade inversion, first pass. The reference's bays measure about 1.5-2 m at its own scale (10 px/m over a 140 m composition) with mullions near 0.2 m, so the bays are finer and the solid parts thinner than ours were. `adv1.windows` gained a `zfill` parameter (it was hard-coded at 0.6 of the floor, which capped every opening at 2.5 m and forced a spandrel no setting could remove), and the windowed levels now cut 3.0 m of a 3.4 m bay to 0.86 of the floor, leaving a 0.4 m mullion and a 0.6 m slab band: glazing with mullions rather than punched holes. The glass facades also gained sub-mullions at 0.85 m, because a bay that reads as one dark rectangle is a flat-on face with nothing at its own scale. The podium now reads as glazing with mullions; the windowed stacks still read coarser than the reference, and the next step is to take the bay pitch from 2.6 m to about 1.9 m with 0.6 m sub-mullions.

Recorded for the LOG, from Main: a large plane facing the key has nothing to read at its own scale, so the fix is to break the plane or to give it detail at that scale, and no amount of material tuning does either.

## pass 31 (agent: advanced buildings) - the bay pitch comes from the reference's own scale

The bays were 2.6 m with 0.85 m sub-mullions. The reference, measured at its own scale (about 10 px/m over a composition of roughly 140 m), carries bays of 1.5-2 m with mullions near 0.2 m and glazing fields of 0.5-1.4 m. So the pitch was about 1.5x too coarse in the bays and coarser still in the subdivision.

Now: glass bays 1.9 - 0.2 (k % 3) m, sub-mullions 0.62 m, and the windowed levels cut 2.1 m of a 2.4 m bay (0.3 m mullion) to 0.86 of the floor. The stacks read as curtain wall at 520 px, with the slab band and the mullion both resolved. Build time went from 54 s to 74 s for the extra fin and mullion geometry.

What is still coarse: the windowed masses still read as dark holes rather than glazing, because an opening cut through a 0.5 m wall shows a 0.5 m reveal at each side, which is thicker than the 0.3 m mullion between openings. The next step there is either a thinner wall or a glazed plane set behind the openings, not a smaller opening.

## groove1: bark as a network of plates, not fluting (design, parked)
Why: noise relief (relief1) at any gain reads as fluting. A fissure is a shape (width about equal to depth), not a frequency,
and bark fissures are not parallel lines: they bound plates on every side, so the grooves meet and branch. The difference
between a fluted trunk and a barked one is whether the grooves close into cells. gain 0.7 only trades coarse swell for fine texture.
Design (core/groove1.py, general, numbers only):
- Cells in the surface's own coordinates: angle around the axis (n_around cells per turn, periodic) and arc length along the axis
  (cell height = stretch x cell width). Cell width = 2 pi r(z) / n_around, so plate size follows the local circumference and the
  NUMBER of plates around stays constant (thick trunk, big plates; thin branch, small ones).
- Voronoi on jittered seeds with additive weights (0..0.45 cells): plate size varies 2 to 3x on one part, no honeycomb.
- Groove: cosine trough on the distance to the cell boundary, width = max(gw x cell width, 3 x spacing) (the band-limit rule),
  depth = k x width (k = 0.6 used). Plates bulge: +conv x depth rising from the groove edge to the plate centre.
- Size gate: gate() turns the layer off, with the reason, when a plate would be under 8 groove widths across (8 x 3 x spacing).
  A groove network on a thin twig is refused, not attempted.
- Separate layer from relief1 noise, so each is judged alone. Noise stays as the substrate under the plates.
- Spacing follows the groove width (multiscale1 Layer feature), not the subject.
Measured on the mesh after cutting (trunk, 36 plates around, cell 0.208 m, spacing 0.0062): groove width param 0.0208 m, measured FWHM median 0.014 m
(p10 0.002, p90 0.024: oblique slab cuts add noise); crown-to-trough depth median 0.016 m (param 0.0125 x (1 + conv 0.5) = 0.019). Depth/width about 1.3.
Gaps: plates look like polygons/cobbles (Voronoi corners are too regular); no axial elongation noise; seeds are not clustered by a
second density field; first run with 16 around was too sparse; the gate threshold (8 x 3 x spacing) is a first guess, not tested on a branch.
Parked by the project priority reset (form before texture). Scene: scenes/relief_trunk_ms.py with GROOVE=1 NAROUND=36 GW=0.10 GK=0.6.

### groove1: next three things, in this order (do not start by tuning n_around)
The p5 result reads as cobblestone / cracked mud / reptile, not bark. Reasons, biggest first:
1. Plate shape. Bark plates are elongated along the axis (about 3x taller than wide); ours are near-equilateral (stretch 1.8, and the
   Voronoi corners are regular). Raise stretch toward 3 and add per-cell axial elongation noise. A 3:1 cell reads as bark, an equilateral one as stone.
2. Plate size spread. Additive seed weights (0..0.45) still give one grade of gravel. Real bark varies plate to plate by about 3x on one trunk:
   cluster the seeds with a second density field, or widen the weights, and check the spread of measured cell areas (target max/min about 3).
3. Groove profile. Depth/width 1.3 with a cosine trough is a rounded valley. Fissures are cracks: near-vertical walls, a flat or rounded floor,
   a hard lip where the plate meets it. A cosine cannot make a lip; use a profile with steep walls, but keep the lip width at 3 x spacing or
   more (band-limit rule 2) or it aliases into dots.
Measured result to remember: the groove came out NARROWER than asked. Parameter width 0.0208 m, measured FWHM median 0.014 m
(p10 0.002 m, p90 0.024 m; the tails are noisy from oblique slab cuts). That is the opposite of the usual bias (curved surface widens a groove).
The width parameter is the full cosine base width, not the width anyone sees. Do not trust it as the visible width; measure the cut mesh.

## pass 27 (agent: advanced buildings) - the scrim comes off, the wings become floor plates, the blowout is found

Three changes, one pass, all in the clay view at 400 px.

The diagonal lattice. It was on every stack and it read as a construction scrim, so it now sits only on the main base, which is the one place the reference carries a diagonal exoskeleton. Secondary, connector and right-hand masses lose it entirely. Mean absolute band error: 0.055 -> 0.059 (four thousandths, inside noise). The scrim was not carrying the silhouette.

The wings. A solid box with a tray around it read as a pale slab. Each wing is now two floor plates 0.45 m thick, a glazed band between them in the opaque frame group, and three columns at the free end. That is what the reference's projections are: cantilevers, not boxes.

The blowout. The white area was not emission. It was the lighting sum clipping on a face square to the key. There is no emission term in the clay pass; the key and ambient together exceeded 1.0. Key scaled to 0.56 and ambient to 0.40, wrap 0.58. Measured after: zero pixels above 250 in the subject, maximum 220, mean 100.8. Before, the wing tops sat at 255 across whole plates.

Also worth recording: scenes/bldg1.py had accumulated duplicate `def wing` and `def bridge` definitions over earlier passes, and the last definition wins. An edit to the first wing body had no effect on the render at all for two passes. If a change renders identically, check for a duplicate definition before touching the geometry again.

## pass 28 (agent: advanced buildings) - a duplicate build, a build-time guard, and the reference's facade measured

The podium was built twice. Every number in the "the numbers" block existed as two identical copies, so every podium element was added twice at the same coordinates. That is a coplanar double surface and it is the fine light-dark checker that made the stacks read as knitted fabric rather than as a wall. Removed; one copy of the podium now.

Two definitions of eight names. `body`, `bridge`, `cage`, `colonnade`, `envelope`, `mass`, `plates` and `tray` were each defined twice in the file, and Python keeps the last. An edit to the first `wing` body rendered identically for two passes because the second definition was in force. The file now prints, at build time, each definition's source hash and a `SHADOWED xN` line naming the duplicate line numbers. Rule, recorded in AUTHORING.md: a render identical to the last one is a claim the edit did not take, and the guard is the cheap check.

The reference's facade, measured rather than assumed. Run-length analysis on two facade patches at full resolution (threshold at (mean+min)/2): dark runs are 2 px wide with light runs of 5-14 px between them, horizontally and vertically. At the reference's own scale (about 16 px/m) that is thin dark lines of roughly 0.12 m against light fields of 0.3-0.9 m: a curtain wall of fine mullions and slab lines, not punched masonry cells. Our openings are the inverse of that, thick dark holes with piers thinner than the opening, which is why the wall reads as a dark grid. The cell question is therefore not a proportion constant to retune but a different facade type; recorded before changing it.

Anti-aliasing. `SS` is the supersample factor and it defaults to 2-3 in `scripts/mesh_scene.py`; every render this session was made at `SS=1`, which is why every silhouette edge is stair-stepped. Raising it is not available on this machine: `SS=2` and `SS=3` at 760 px both die silently after the displacement pass, and a 1520 px frame at `SS=1` dies in the blue-noise sampling, on a box with 2 GB. An anti-aliased frame needs either a smaller subject frame, a memory-lean render path, or the renderer's own change; that is a render-side question, not a scene one.

## pass 29 (agent: advanced buildings) - the connector is four bands, and every render now states its own inputs

The connector was one box 36 m tall and 18 m wide standing in the middle of the composition. A single blank plane that size is a massing fault before it is a material one: it catches the key flat on, so no treatment of it can read as anything but the palest surface in the frame. It is now four stacked bands of 18 m, alternating in and out in plan (shrink 0.10, -0.08, 0.14), with a projecting tray at every break. Total height is unchanged, so the fitted band profile does not move. The middle of the frame now carries three horizontal breaks instead of one unbroken plane.

Every render now prints the flags that change its image, with the definition guard: `[render] W=520 H=712 SS=2 SPS=1.0 CLAY=1 BLUE=frame BLUE_DENS=20`. Two passes went to an unknown default in this project today (a shadowed definition and `SS`), and both would have been caught by the render saying what it was. A render that does not state its inputs is not evidence.

## pass 30 (agent: advanced buildings) - the duplicate becomes a build failure, the scene prints its numbers, and the facade inverts

Three things, all of them about a build stating what it is.

A shadowed definition now refuses the build. `_guard()` prints every definition's source hash and exits non-zero naming the duplicates, because a second definition silently making the first dead is a failure, not a line to scroll past. To make the build run at all, the eight duplicates were removed: the second copies of `mass`, `body`, `envelope`, `plates`, `cage`, `bridge`, `colonnade` and `tray` are gone and the first copies stand. Note which copy was in force before: the second, so the facade edit made at the first copy had been rendering as nothing.

The scene prints its own numbers next to the render flags: `[scene] WIN={...} STEP=0.38 WINDOW_LEVELS=(2, 3) WINGS=1 FUSE=False GLASS=0`. The window parameters are one `WIN` dict that both the geometry and the print read, so the two cannot drift apart.

The facade inversion, first pass. The reference's bays measure about 1.5-2 m at its own scale (10 px/m over a 140 m composition) with mullions near 0.2 m, so the bays are finer and the solid parts thinner than ours were. `adv1.windows` gained a `zfill` parameter (it was hard-coded at 0.6 of the floor, which capped every opening at 2.5 m and forced a spandrel no setting could remove), and the windowed levels now cut 3.0 m of a 3.4 m bay to 0.86 of the floor, leaving a 0.4 m mullion and a 0.6 m slab band: glazing with mullions rather than punched holes. The glass facades also gained sub-mullions at 0.85 m, because a bay that reads as one dark rectangle is a flat-on face with nothing at its own scale. The podium now reads as glazing with mullions; the windowed stacks still read coarser than the reference, and the next step is to take the bay pitch from 2.6 m to about 1.9 m with 0.6 m sub-mullions.

Recorded for the LOG, from Main: a large plane facing the key has nothing to read at its own scale, so the fix is to break the plane or to give it detail at that scale, and no amount of material tuning does either.

## pass 31 (agent: advanced buildings) - the bay pitch comes from the reference's own scale

The bays were 2.6 m with 0.85 m sub-mullions. The reference, measured at its own scale (about 10 px/m over a composition of roughly 140 m), carries bays of 1.5-2 m with mullions near 0.2 m and glazing fields of 0.5-1.4 m. So the pitch was about 1.5x too coarse in the bays and coarser still in the subdivision.

Now: glass bays 1.9 - 0.2 (k % 3) m, sub-mullions 0.62 m, and the windowed levels cut 2.1 m of a 2.4 m bay (0.3 m mullion) to 0.86 of the floor. The stacks read as curtain wall at 520 px, with the slab band and the mullion both resolved. Build time went from 54 s to 74 s for the extra fin and mullion geometry.

What is still coarse: the windowed masses still read as dark holes rather than glazing, because an opening cut through a 0.5 m wall shows a 0.5 m reveal at each side, which is thicker than the 0.3 m mullion between openings. The next step there is either a thinner wall or a glazed plane set behind the openings, not a smaller opening.

## pass 32 (agent: advanced buildings) - a thin wall with glass behind it, a crown core built like the building

The windowed masses read as black holes for a measured reason: the opening was cut through a 0.5 m wall, so the reveal on each side of an opening was 0.5 m against a 0.3 m mullion between openings, and the reveal ate the mullion. The wall is now 0.24 m and a glazed plane sits 0.02 m behind the inner face of every windowed mass, so an opening shows glass at its back instead of a void. The mass reads as glazing in a frame rather than as punched masonry.

The crown core was 0.42 of the cage plan in the `mast` group, which is why the top read as an open scaffold around a small pale box. It is now 0.62 of the plan and built in the `stone` group, like the rest of the building, so the cage reads as a cage around a mass.

Both are parameters of the same call: `WIN['wall']` with `WIN['depth']`, and `crown(core=, core_key=)`.

Views: `front` and `side` existed; `back` and `top` are added, so a shape can be judged from four orthographic views at one scale. Note the build cost: geometry now dominates the render at about 40 s of the 65 s, so an orthographic set is four calls of their own.

## tower pass 01 (agent: advanced buildings) - the primitive, and an envelope at real dimensions

The block building stops here and stays in the repo as the record. This is a different subject: one continuous surface,
generated from parameters, with no reference image read at build time (the reference was withdrawn, and the file is
deleted, not kept aside).

`core/rail1.py` is the primitive, and it is four functions and a field:
- `catmull(pts, n)` a centripetal Catmull-Rom rail through control points.
- `frames(P)` a rotation-minimising frame by double reflection. Not Frenet: a twisting surface with a rotating section
  passes through configurations where a Frenet normal flips, and the surface pinches or turns inside out at that
  height. `frame_twist` reports the accumulated angle, and it reads 0.000 degrees at every terrace level on this
  subject, so there is no flip.
- `sweep(P, N, B, sec, m)` the surface: at each rail sample a closed section in the frame plane, joined by quads, with
  fan caps. The winding is decided by the sign of the enclosed volume, because an inward-facing surface shades as if
  lit from inside and that cost one render.
- `field(Q, ...)` signed distance from any point to the surface: nearest rail sample, then the section radius at that
  parameter. Positive outside. That is the definition the envelope is built from, and the plates and the ribbon's
  standoff will be queries against the same field.

`scenes/twr1.py` is the tower at real dimensions, and every derived number is printed at build time:
H = 120.00 m, 32 floors at 3.75 m, 8 terraces every 4 floors, panel module 3.00 m. Twist is a decision with a reason:
4.5 degrees per floor, 144 degrees total, 18 degrees per terrace interval. Three lobes repeat every 120 degrees, so 144
lands the top 24 degrees past the base pattern: the silhouette never repeats a face, which 120 or 240 would. One
number changes it to another building, which is the test of whether the primitive is general.
Mean radius runs 19.08 m at the first terrace to 16.68 m at the neck at 75 m and back to 17.52 m at the top; perimeter
119.9 m down to 104.8 m; panels per floor 40 down to 35 at the same module.

The cross-section drawing is generated from the same `section(u, theta)` the surface uses, at a stated height
(z = 60.00 m, mean r 18.96 m, perimeter 119.13 m, twist 72.0 degrees), so the drawing cannot disagree with the model.

Open, in order: the top and bottom rims are the sweep's fan caps and read as a ragged edge; the neck at 0.62 of the
height is strong enough that the silhouette reads as a vase rather than a tower; the lobe amplitude of 0.115 is subtle
enough that the twist is nearly invisible in silhouette. None of those are fixed yet.

## formcheck (validator) and a known refusal
`scripts/formcheck.py MESH` is the ruler (docs/FORMCHECK.md). It refuses crease, fold-back and pinch numbers on a mesh that is not a closed
manifold. KNOWN REFUSALS: the legendary flower (petal sheets welded into 55 components with 158 non-manifold edges; the scene is point
splats, a petals-only mesh exists via scripts/formcheck_export_flower.py) and the first tree pass (424 boundary edges). If they stop
scoring, that is why: close or fuse the mesh, do not lower the precondition. First results: renders/formcheck/.

## tower pass 02 (agent: advanced buildings) - terraces built from the field, a declared profile, flat rims

The profile is declared, not oscillating. Mean radius in metres at each terrace, bottom to top: 21.0, 20.4, 19.8,
19.2, 18.6, 18.0, 17.4, 16.8, roof 16.5. Perimeter 131.95 down to 103.67 m, panels per floor 44 down to 35 at the 3.00 m
module. The previous profile went up, held, down, down, up, up, down, and that oscillation is what read as a turned
object; monotone is what reads as built.

The terraces are derived from the field, and that is the point of the pass. For every angle, the plate's outer edge is
the point where the signed distance to the envelope equals TERRACE_PROJ, found by bisection along the radial direction.
The build prints the field at every plate edge and it reads 1.80 m at all seven levels, so the field is usable for
derived geometry: plates, and later the ribbon's standoff, can be queries against it rather than offsets from it.

`rail1.ring_band(pts, width, height)` is the closed-loop case: a rectangular section swept along a closed polyline. It
makes the parapet, the plinth and every terrace plate from the surface's own section, so no horizontal edge can drift
from the envelope.

Rims: the sweep's fan caps are flat and they stay, but a flat cap alone has no edge to read, so the roof carries a
0.9 m parapet band and the base a 1.4 m plinth band, both swept on the section at their own height.

The numbers Main asked for: silhouette width 42.0 m at the first terrace against 33.0 m at the roof, ratio 0.79, and the
lobe's outer point travels an arc of 6.3 m around the section between two terrace levels (18 degrees at about 20 m
radius), which is why the twist is legible now and was not before the plates existed.

Open: the plate edges are serrated because the bisected outer loop carries the lobe's variation into the band's outer
radius; the roof reads as a mushroom in the elevations because the camera sits below 120 m and the flat cap is seen from
underneath, which is a camera and framing fault rather than a form fault.

## tower pass 03 (agent: advanced buildings) - the plan comes in to 29 m, and the terraces become setbacks

The plan was 42 m across at 120 m of height, 2.86 to 1, which is a chunky mid-rise with terraces on it and not a tower.
The plan is now 29.00 m at the widest: height over width 4.14 to 1, at the same 120 m. Every derived number was re-run
rather than rescaled on paper: perimeter 91.11 m at the first terrace down to 71.31 m at the roof, panels per floor 30
down to 24 at the 3.00 m module, mean radius 14.50 m down to 11.35 m.

The terraces are setbacks now, not projections. A floor slab sits inside a building; it does not hang off the outside of
the skin. `radius(u)` subtracts SETBACK = 0.45 m for every terrace passed, the plan profile itself holds constant, and
the narrowing is a stack of eight steps rather than a taper. Each plate's outer edge is the wider envelope below its
step, so the plate is revealed by the setback instead of bolted to the surface.

The first attempt at this kept the monotone taper and added the setback on top of it, which double-counted: the roof
came out at 8.25 m mean radius, a 16.5 m plan on a 120 m tower, and the silhouette read as a cone. The profile holding
constant with the steps doing the narrowing is the version that survives the resize, which was Main's test of whether
the profile is a law or a table.

The field still answers the same way after the change: the bisection for the plate edge reads 1.19-1.21 m at every
terrace against a target of 1.20.

## tower pass 04 (agent: advanced buildings) - the floor rhythm, four walkable terraces, a closed roof

The object read as a vase because it had almost no horizontals: eight terraces over 120 m is one every 15 m, and nothing
else in the geometry expressed a floor. The floor line is now on the surface at every one of the 32 levels as a shallow
band (0.16 m proud, 0.12 m tall), so the same body reads at floor scale. Eight bands on a smooth shape is a pot; 32 lines
on the same shape is a building, and that was the whole difference.

The terrace fork is settled the way Main inclined: four walkable terraces, not eight ledges. A walkable terrace is
2.0-2.5 m deep and the setback is 2.20 m, at every eighth floor (z = 30, 60, 90, 120 m). Eight of those would eat 17.6 m
of a 29 m plan and leave an 11 m plan at the roof; four eat 8.8 m and leave a 16 m plan. The floor grid carries the
rhythm between them. Stated in the file, not left to a default.

The roof is closed: a filled disc at the top section, generated from the same loop the surface ends on, with the parapet
standing on the roof edge instead of floating above it. The plan view shows a filled lobed roof inside its parapet.

Open: the floor bands are 0.16 m wide, which is half a pixel at 400 px, so they dither into dots rather than reading as
lines and need to be thicker or the frame larger. The serration test at twice the resolution has not been run yet, so
whether it is the mesh or the renderer is still unknown and it stays open rather than called.

## tower pass 05 (agent: advanced buildings) - where the soft edges actually came from

Main asked for a union with radius zero so a terrace is a slab with an arris instead of a collar. The first measurement
says the fillet is not in a union at all: this scene never unions the plates into the envelope. The plates are separate
meshes in their own group and the rounding comes from the renderer's normal blur, `smooth` in CLAY_KW, which was 1.6.

Set to 0.0, the same crop shows the plate edges crisper: the collar becomes an edge with a top face and a side face that
meet at a corner. The lesson is worth recording because it will come back: before adding a union option, check whether the
softness is in the geometry or in the shading, because a normal blur looks exactly like a fillet in a render and it is one
parameter, not one engine feature.

When the plates do get unioned (which the openings will force, since an opening has to cut through skin and plate
together), the sharp union with radius 0 becomes the real question, and the number to measure then is the dihedral angle
at the plate's edge.

## tower pass 06 (agent: advanced buildings) - the dashed bands are sub-pixel, not coarse mesh

Main's read was that the dashed floor bands and the lumpy plate outline are the mesh being too coarse for the features on
it. Measured three ways at 800 px, which is 6.7 px per metre on this 120 m subject:

- M_SECTION 200 -> 400 (a sample every 0.23 m on a 91 m perimeter instead of every 0.45 m): the dashes do not change.
  The mesh is not what is dashing.
- The floor band is 0.16 m wide, which is 1.07 px at this frame. A feature just over one pixel cannot draw as a
  continuous line at any sampling density, so the band is below the pixel scale and no mesh resolution fixes that.
- SPS 1.0 -> 0.35 (finer point sampling): the bands become continuous, and the smooth surface picks up a speckle of
  oversampled points. So the dashes were sampling density, and the price of fixing them by sampling is a new artifact.

Conclusion, with the number: the band has to be at least 0.30 m wide to hold two pixels at this frame, or the frame has to
be larger, and the honest fix is the band width, not the mesh and not the sampling. Recorded because "the mesh is too
coarse" and "the feature is smaller than a pixel" look identical in a crop and only the arithmetic separates them.

### twr pass 7 - terrace plates, the crumb, and the 0.32 m band

**Plate geometry.** Each terrace plate is now built from the envelope loop it sits on: outer edge taken from `_loop(u - 0.002)` and pushed 5 mm radially proud, band width `SETBACK + 0.05`, height `PLATE_T` (0.60 m). So the plate fills the setback instead of hanging off the skin, and the plate/envelope interface is a deliberate 5 mm lap.

**Sub-pixel band measurement (accepted by main).** A 0.32 m floor band at the old frame is 0.9 px tall: it cannot draw as a line at any mesh density. Measured as band height / image height x frame: 0.32 / 120 x 330 = 0.88 px. Frame raised to 800 x 1096 so 0.32 m is 2.9 px, and the band is legible in `twr_p17_front.png` / `twr_p17_crop.png`.

**The coincidence test, and its result.** Main's hypothesis was that the speckle on the terrace collars was the plate and the envelope being coincident. Test: same crop, plate outer edge offset 5 mm proud (`twr_coin_cmp.png`, p17 left / p18 right). The crumb is unchanged in both. Coincidence with the envelope is ruled out.

**Where the crumb actually is.** `PLATES=1` renders the plates and floor bands with the envelope dropped from the mesh (`twr_p19_front.png`). The crumb is still there, and now unambiguously on the plate's own top face along its inner boundary, in a repeating tooth pattern. That is a self-intersection inside `rail1.ring_band`: the top and bottom caps are built as a quad strip across the full width while the side walls are built from the same loop, so the cap triangles and the inner wall's triangles overlap along the corner. Not a shading artefact and not an engine setting.

**Next.** Rebuild `ring_band` so caps and walls share one vertex ring per edge (no overlapping triangles at the corners), and take the band width radially per vertex so a lobe-changing radius cannot make the inner edge cross the outer. Then re-run the plates-only render before anything else touches the tower.

### twr pass 8 - the crumb was the renderer, and the mesh measured clean

**ring_band rebuilt.** One vertex ring per loop point shared by the four walls, so no two triangles share a place, and the width taken along the loop's own normal per vertex instead of the direction from the centroid. New helpers `rail1.loop_normals` (tangent-based, outward-oriented) and `rail1.loop_curvature` (smallest radius of curvature round a closed loop, the number to check before choosing a band width). Measured on the terrace loops: min curvature radius 9.60 m at z=30, 8.25 m at z=60, 7.04 m at z=90, against a half width of 1.12 m. No folding, so the old centroid normals were not crossing either.

**Mesh validity, measured.** The plates: 9600 triangles, min area 5.014e-02, zero-area 0, duplicated triangles 0. That is a valid surface. `stone` (roof disc, parapet, plinth): 452 duplicated triangles, because the roof disc sits at z=120 and the parapet is centred on z=120 too, so the disc plane passes through the middle of the parapet. Real fault, real fix: the parapet stands on the roof, centre z = 120 + height/2.

**The crumb, eliminated one candidate at a time.** Envelope removed (`PLATES=1`): crumb stays. Floor bands removed (`NOBAND=1`): crumb stays. AO off (`AO=0`): identical. Centroid normals replaced by tangent normals: identical. Then a long-lens detail view (`DZ`/`DFOV`, 25 m frame at 800 px = 31.8 px/m): the collar renders as a row of coins about 28 px across. `SPACING` is 0.45 m per group, so the renderer draws the surface as discs of radius 0.45 m, and 0.45 m at 31.8 px/m is 28 px. The coin pitch is the splat radius, not the mesh. Dropping the spacing to 0.1125 m (SPS=0.25) turns the ring into separate dots: the splat model cannot fill a near-edge-on 0.6 m slab at this scale, and at SPS=1.0 the same splats bulge past every thin silhouette.

**What this means.** The crumb on the terrace collars and the teeth on the floor bands are a rendering artefact of the point-splat radius, not geometry. It appears on any feature thinner than the splat radius, and no amount of mesh work removes it. Judgements about features under about 1 m at the current framing have to be made with this in mind, or with a raised camera angle so the face is not edge-on.

**Technique, recorded because it will come up again: when a render fault could be two things, remove one of them and look.** The envelope came off in one render, which ruled out coincidence in a picture rather than in an argument. The same move ruled out the floor bands, the AO term and the normals.

**New switches in the scene, all parameterised, none object-specific:** `PLATES=1` (plates and bands only), `NOBAND=1` (drop the floor bands), `PLATE_OUT=<m>` (how far the plate edge stands proud of the envelope), `AO=<strength>`, `DZ`/`DFOV` (the long-lens detail view).

### twr pass 9 - withdrawing the crumb diagnosis, and two real mesh faults found by measuring

**Withdrawal.** Pass 7 concluded that the crumb on the terrace collars was `ring_band` building two triangles in the same place, and pass 8 withdrew the geometry cause in favour of the renderer's splat radius. Stating it plainly so nobody reads those passes as mesh findings: every collar and floor-band judgement in passes 5 to 7 was made on a renderer artefact, because the surface is drawn as discs of radius equal to the group's `SPACING` (0.45 m), and a disc of 0.45 m bulges past any feature thinner than 0.45 m. At 31.8 px/m that is 28 px, which is exactly the coin pitch measured in the long-lens detail view. The mesh was clean then and it is clean now. The one thing worth keeping from pass 7 is the rebuild itself: one shared vertex ring per loop point and per-vertex tangent normals make `ring_band` a valid surface, which it needs to be before a boolean ever touches it.

**Method that found it, recorded because it is reusable: when a render fault could be two things, remove one of them and look.** Envelope removed. Floor bands removed. AO off. Centroid normals replaced by tangent normals. Then a long-lens view at 31.8 px/m. Each step was one render and each eliminated one candidate in a picture rather than in an argument.

**Fault 1, the roof.** The roof disc sat at z=120 and the parapet was centred on z=120, so the disc plane ran through the middle of the parapet: 452 duplicated triangles, visible as beads in plan. Fixed by deriving the roof from the terrace: the deck's edge is the terrace plate's inner edge (`_loop(1.0)` pulled in by SETBACK), the deck sits level with the top of the plate (`TERRACE_Z[-1] + PLATE_T/2`), and the parapet stands on the plate with its centre at the deck level plus half its height. Deck, plate and parapet now share boundaries instead of crossing. Parapet after the fix: 3200 triangles, 0 duplicates.

**Fault 2, the envelope's first ring, and it was a real bug in `frames`.** `rail1.frames` set `N[0]` and never set `B[0]`, so the first binormal was the zero vector. Ring 0 of every sweep therefore collapsed onto a line through the rail point: 400 zero-area triangles in the 240 000-triangle envelope, and 452 duplicated triangles in anything built on the base loop - the plinth. The tower's base was a knife edge, hidden by the plinth. One line fixes it: `B[0] = cross(T[0], N[0])`, normalised. This is the fault that a validity check finds and a render does not.

**Validity after both fixes, per piece:** envelope 240 000 triangles, min area 1.58e-02, zero-area 0, exact duplicates 0, near duplicates 0. Roof deck 400 triangles, min area 0.238. Parapet 3200, min area 4.92e-02. Plinth 3200, min area 0.163. Each terrace plate 3200, min area 5.01e-02 to 6.85e-02. Each floor band 3200, min area 1.04e-02 to 2.04e-02. Nothing in the model has two triangles in one place any more.

**The check itself** (standalone, one build): zero-area triangles; exact duplicates by sorted vertex key; near duplicates by triangle centroid within 2 mm in a 5 cm cell hash; and `rail1.loop_curvature` against half the band width, which is the folding test. Exact duplicates alone would have missed the roof-through-parapet crossing, because those triangles cross without sharing vertices - that is why the near-duplicate band is there.

### twr pass 10 - the blast radius of the B[0] bug, measured, and the silhouette numbers

**Consumer scan.** `rail1.frames` is the only frame implementation in the toolbox that left the first binormal unset. The other four each build it explicitly: `surf1.frames` returns `cross(T, N)` for every point, `core41._frames` fills `B[i]` from i=0, `core29._frames` seeds `B1[0]` from `cross(T[0], ref)`, `aniso1._frames` derives both from the surface normals. And `rail1` itself has exactly one consumer, `scenes/twr1.py`, because it is a file written for this tower. So the blast radius outside this scene is zero: it is a fix to my own layer, not an engine fix.

**Which pieces were silently wrong, with the measurement that says so.** Only things built on ring 0, which is u=0: the envelope's first ring (400 zero-area triangles and a knife-edge base) and the plinth (452 exact duplicates). The floor bands sit at u = 1/32 to 31/32 and the terrace plates at u = 0.25, 0.50, 0.75, 1.00, so none of them ever touched ring 0. That is not an argument from the parameter list: the pre-fix run measured frame[22..30] and slab[0..2] at zero-area 0, exact duplicates 0, near duplicates 0 while the envelope and plinth were failing. So no earlier number for the bands or the plates is suspect.

**Guard.** `rail1.frames` now raises `ValueError` when the first binormal is zero, naming the tangent, instead of returning a frame that builds a knife edge.

**Whole-tower validity after the fix:** 38 pieces, every one at zero-area 0, exact duplicates 0, near duplicates 0.

**Silhouette, measured from the model.** Mean radius at the four terrace levels: 14.50, 12.30, 10.10, 7.95 m. Width across, mean: 29.00, 24.60, 20.20, 15.90 m. Width across at the lobe crests: 32.34, 27.43, 22.53, 17.73 m. Height over width: 4.14 at the base, 7.55 at the roof. The roof is 55% of the base width, and every terrace takes the shaft in by exactly 2.20 m of radius, which is 7.6% of the base width, in one step.

That is why the four drums read as four objects: the step is the whole of the taper. Two parameterised ways to change it, both one number: a proportional setback (SETBACK as a fraction of the local radius, so each terrace takes the same proportion in and the taper reads continuous), or fewer terraces at a larger step. Neither is applied yet; the silhouette as built is recorded here first.

**The seam.** The plate's top face meets the setback wall at a 90 degree internal corner with no radius, which is what makes each collar read as a disc lying on a shaft rather than the shaft stepping. A rim radius on the plate's inner corner is the fix, and it is the same rule as the required rim radius elsewhere.

### twr pass 11 - a continuous taper per drum, and the rim radius made required

**The taper.** Each drum now narrows by DRUM_TAPER = 0.05 of its own radius from its foot to its top, applied in `radius(u)` as a fraction of the drum's height, on top of the 2.20 m setback at each terrace. The four terraces stay and the step stays; what changes is that the step is now a change of rate rather than the whole of the taper.

Mean radius at each drum's foot: 14.50, 12.30, 10.10, 7.95 m. At each drum's top: 13.78, 11.69, 9.60, 7.55 m. Width across, mean, foot to top of each drum: 29.00 to 27.55, 24.60 to 23.37, 20.20 to 19.19, 15.90 to 15.09 m. The roof is 52% of the base width and the height over width goes from 4.14 at the base to 7.95 at the roof.

**The rim radius, required rather than remembered.** `rail1.band_section(width, height, rim)` builds a rectangle with every corner cut by `rim`, and `ring_band` takes `rim` as a required argument with no default, so a caller cannot forget it. A negative rim raises. The scene's values: RIM_PLATE 0.06 m on the terrace plates, RIM_THIN 0.02 m on the 0.32 x 0.24 m floor bands, RIM_WIDE 0.10 m on the parapet and plinth. Every band is now an eight-sided section instead of four, so each band is 6400 triangles instead of 3200.

**Validity after both changes:** 38 pieces, every one at zero-area 0, exact duplicates 0, near duplicates 0.

**The renderer fix has not landed.** `git diff HEAD origin/main -- scripts/mesh_scene.py` is empty and the only commit on main since 0b29d4f is an eye scene. So the splat radius is still 0.45 m and the floor bands still read as fuzzy dashes. The band judgement stays open on purpose: it cannot be made until that change lands, and a raised camera angle would only hide it.
**Before and after the lift.** Same ten blades, same law, only the lift changes:

    lift per rank   pairs  violating  crossing edges  worst
    1.92 mm (1.6x)    45       17            95        3.88 mm
    6.00 mm (5.0x)    45        0             0        0

A thickness-sized lift is not enough, and the reason is not the thickness: each blade carries its own bow and cup in its
own frame, so neighbouring blades tilt relative to each other and the surfaces cross somewhere along the vane. Clearing
the row takes a lift five times the vane thickness, which is a stack 54 mm deep on a 108 mm bone. The third part of the
law is therefore not a lift at all: a blade's surface has to follow the surface of the blade it sits on, and nothing in
the toolbox inherits a shape along an order.

**The union.** `bool1` takes the same ten closed solids. At the passing lift the union returns 5 600 verts and 11 160
faces, exactly the ten shells concatenated (no blade touches another), volume 0.00019706 m3. At the crossing lift it
returns one fused shell, 23 600 faces, volume 0.00018483 m3, which is 6.2% less than the same blades apart: the overlap
is absorbed into the surface and nothing in the result says which blade is over which. On the finer blade grid (64 x 18)
the union does not compute at all: it stops at the sixth blade with one non-manifold edge and 2 edges with inconsistent
winding.

`renders/eagle/sheet_nest_cmp_p14.png` puts the ordered stack and the union in one camera at one scale (586 px/m, so
1 px is 1.7 mm). The two panels look the same, and that is the finding rather than a failure of the render: a union of
ten thin shells differs from the ten shells only at the crossings, and at this scale the crossings are sub-pixel. The
evidence for the gap is the pair of numbers above, not the picture.
KNOWN HOLE IN THAT CHECK, stated so it is not trusted further than it goes: it finds crossing triangles and exactly duplicated faces, but a COPLANAR PARTIAL OVERLAP is not detected without a 2D polygon clip. That is exactly what a badly-built band produces, because caps and walls built from the same loop overlap partially rather than exactly, so the tower own fault would have passed this check. The duplicated-and-reversed-face test covers the smallest version of it, not the general one.

## the crease peak angle is a faceting measurement, so the old crease scores are WITHDRAWN, not superseded

The skinning agent measured a ratio-0.90 chain joint at six cell sizes: the sharpest concave angle falls with the cell, 15.4 deg at
8 mm, 7.6 at 5, 5.9 at 3.5, 4.2 at 2.5, 3.3 at 1.8, extrapolating to zero, while the fraction of junction edges over 20 deg is 0.0% at
every one of those sizes. A real crease is a C1 discontinuity and holds its angle under refinement. That one does not, so the peak angle
was measuring the mesh, not the shape.

Every crease number formcheck has reported so far is therefore WITHDRAWN rather than superseded. Do not compare a new crease number with
an old one; the old ones were scoring cell size. The score is now the population: how many edges sit over the threshold, what fraction of
the region's edges they are, and how many chains they form, at a stated h. The absolute count is reported beside the fraction because a
fraction lets a short real crease hide behind a large denominator. The peak is printed separately and marked as a faceting number, to be
quoted only when it survives a second cell size.

Fold-backs and self-intersection are untouched by this: both count something topological, which the mesh either does or does not do, and
neither depends on resolution. That is why they belong on the verdict line and an angle does not.

## inherit1: a sheet that inherits its surface, and why the third element of the row law is not a lift (agent: eagle exam)

**The third element of the row law is not a lift.** A row of ten primaries on a 108 mm hand bone cleared `nest1` only
when each rank was lifted 6.0 mm, five times the 1.2 mm vane: a 54 mm stack, against a folded wing whose vanes touch.
The cause is not the spacing and not the thickness. Each blade carried its own bow and cup in its own frame, so
neighbours tilted relative to one another and crossed somewhere along the vane, and the lift was only a stand-in for a
relation the toolbox could not express: the upper sheet's surface is a FUNCTION OF the lower sheet's surface.

`core/inherit1.py` says the relation directly, in two forms, neither of which knows the object:

    ride(base, upper, gap, band, extend)      two sheets: every upper point is measured against the base's mid-surface
                                              along the base's normal and moved to half the two thicknesses plus `gap`.
                                              With `extend` the part outside the base's footprint carries the nearest
                                              ridden displacement, so the upper sheet is a function of the lower one over
                                              its whole extent, not only where they overlap.
    from_carrier(carrier, rects, gap)         a row on ONE carrier surface: each sheet is a rectangle in the carrier's
                                              parameter domain, and sheet k is the carrier offset by k*(T+gap). Nothing
                                              can cross, because every sheet is a slice of one offset family.

The eagle is the first caller (`scenes/eagle_nest.py`, `INHERIT=2`). Same ten blades, same bone, same law, vane 1.2 mm:

    placement                                   pairs  violating  crossings  stack height
    lift per rank, 1.92 mm (1.6x the vane)        45       17         95       17.3 mm
    lift per rank, 6.00 mm (5.0x the vane)        45        0          0       54.0 mm
    ride(), pairwise                              45       12          8       69.5 mm
    from_carrier(), gap 0.20 mm                   45        0          0       13.8 mm

The pairwise `ride` is not enough for a fan: where two blades diverge, "the nearest point on the sheet below" is
ambiguous, the displacements pile up (69.5 mm) and the check still finds 8 crossings. A fan needs the carrier form,
where every blade is a rectangle in one surface. The row then clears at a clearance the thickness sets - 9 x (1.2 +
0.20) mm = 13.8 mm, four times shallower than the lift that only just passed, and 3.9 times shallower than the lift
that failed.

**Overlap order is not geometry.** Do not ask a union to carry it. At a passing lift `bool1` returns the ten shells
concatenated because nothing touches: correct, and a no-op. At a crossing lift it fuses into one shell whose volume is
6.2% below the same blades apart, and nothing in the result says which blade is over which. Rank is DATA on the blade:
a blade knows its rank, the renderer draws in rank order, and the boolean is not the tool for this.

`nest1` also loses a check that could never pass: with `solve=False` the solver never moves a sheet, so `nest_cleared`
read FAIL on every measured arrangement. It is now `nest_measured` (OK) in that case and says plainly that the number to
read is `nest_final_check`.
## 14:5x - form1 freeform test: the failures bisected (validator refuses to score, by rule 3 above)
- The freeform test (rail bending in two planes, five changing sections, keel and ridge fading, roll 0-38 deg) does not
  close: 292 boundary edges, and self-intersection fails with 1,401 crossing pairs, first at the start cap.
- Bisected, four builds at h=0.006, k=0.01:
    straight rail, general sections   boundary 538, self-int FAIL 1987
    half-curved rail, general sections boundary 294, self-int FAIL 1511
    full rail, circular sections      CLOSED, boundary 0, self-int FAIL 1278
    full rail, general sections       boundary 178, self-int FAIL 1644
  Rail curvature is not the cause of the open stitch; a circular section closes on the same rail.
- Second sweep isolating the section: A no roll w!=h with bumps: open (180). B roll with w==h with bumps: open (450).
  C roll with w!=h, no bumps (circle scaled by w,h): CLOSED, boundary 0. So the open stitch follows the OUTLINE BEING
  NON-CIRCULAR (a radius that varies with the section angle), not roll, not w!=h, not rail curvature, not the cap
  (cap flat and round both fail). That points at the kernel's handling of a callable shape whose radius varies per
  station: the ring is stitched as if consecutive stations had matching angular parameter, which a bump breaks.
- Self-intersection fails even in the closed case C, with a plain scaled circle on this rail: 1,693 pairs. That is the
  test case being infeasible rather than a mesher bug - sections up to 0.10 m wide on a rail whose radius of curvature
  is near 0.1 m must pass through themselves on the inside of the bend. The freeform test needs a rail whose curvature
  radius stays above the section half-width, or narrower sections. Recorded so nobody chases a mesher ghost.

## 15:0x - CORRECTION: the freeform case was NOT infeasible. The crossings are a stitching fault.
- The 14:5x entry said the freeform test was infeasible because the section was too wide for the bend. The
  arithmetic does not support that and the claim is WITHDRAWN. Measured on the rail as built:
    smallest radius of curvature 0.1459 m; largest section half-extent 0.0499 m; ratio 2.92
  A sweep of that section round that bend does not have to pass through itself at any resolution.
- Where the crossings actually are (build C, closed, 1,693 pairs, scripts/probe_freeform_crossings.py):
    ring gap between the two triangles: 5th/50th/95th percentile 0.3/1.0/1.3 ring spacings
    ALL 1,693 pairs are on the same ring or on adjacent rings; 193 of them are within one ring
    u distribution: 57/8/26/10/45 in the first half, 312/366/335/260/274 in the second
    local curvature radius at the crossings: median 0.65 m (5th 0.24, 95th 5.1) - nowhere near the bound
    section frame rotation: max 2.21 rad/m, that is 126.9 deg/m and 0.76 deg per 6 mm ring
  So the crossings are not a fold of the shape and not twist from roll. They are inside the stitch: faces
  within one ring band passing through each other. That is the same fault family as the open mesh with a
  bump, which is a correspondence fault: consecutive rings are joined by angular parameter, and once the
  radius varies with the parameter the joined points are not corresponding points. Arc-length fraction of
  the outline is the fix, and it is a kernel rule (core41), not something this module can patch.
- The curvature precondition stays in the builder anyway (form1.Mass.check_feasible, raises when the
  smallest curvature radius is below the section half-extent), because an infeasible sweep should be
  refused at construction rather than reported as a self-intersection afterwards. It is necessary, not
  sufficient, and it does not catch this case. Recorded so nobody reads a PASS from it as a promise.

## 15:1x - freeform re-authored to a stated margin; the reach is not w or h
- The kernel agent's 0.2238 m reach is right and my first check_feasible was wrong: it compared the curvature radius with
  the section's w and h, which the keel and the ridge push past by a factor of about two, so it passed a mass that was
  infeasible. check_feasible now measures the OUTLINE'S REACH - the farthest surface point from the spine - on a coarse
  build of the mass, not from a formula (a formula disagreed with the built geometry by 10 per cent, which is exactly the
  kind of silent value this project keeps finding), and raises when the smallest curvature radius is below it.
- Measured: reach 0.204 m at h = 0.012 (kernel 0.224 m at its own size), rail curvature radius 0.146 m as authored, ratio
  0.72. Infeasible, and it was infeasible when it was authored.
- Re-authored the way the parent asked, option 1: keep the keel and the ridge, open the bend. The rail's lateral offsets
  are scaled by 0.45, giving a smallest curvature radius of 0.375 m against a reach of 0.204 m, ratio 1.84, above the
  stated 1.5 margin. The margin is now declared in the script before the mass is built, and the script opens the bend
  automatically until the requirement holds, so the authoring step cannot quietly produce an infeasible sweep again.
- STILL NOT JUDGED: at f = 0.45 the mesh is closed? No - 306 boundary edges, and self-intersection FAILs with 1,514
  crossing pairs. The crossings are stitch-local, as localised earlier, so the freeform cannot be judged until the kernel
  joins rings by arc-length fraction. The verdict line refuses crease and fold-back numbers, which is correct.
- Local-edit locality, measured but not yet a judgement: one key's keel deepened 50 per cent moves 5.7 mm at most and
  moves 0.0 per cent of the surface more than 0.5 per cent of the diagonal. That number is not quotable until the mesh is
  valid, and it is recorded here only so the next run can compare.

- NOTE ON A DUPLICATE: another agent committed the same reach fix to form1.py at about the same time (check_feasible
  comparing the curvature radius with the outline's reach). This branch's version is the one kept, because it measures
  the reach on a coarse build of the mass rather than from a formula and the freeform script opens the bend until the
  margin holds. The other version refused the freeform at ratio 0.65 with the same conclusion; nothing was lost but the
  duplicate, and both of us were right that w and h were the wrong comparison.

## ARRAY-ON-FACE API (core/surfpat1.py face_array) + mirror path, tested ahead of the tower openings (3:08 PM)
`face_array(V, F, side, up=(0,0,1), spacing=(row_step, col_step), u_range=None, side_cos=0.5, n_cols=None, stagger=False, max_stretch=1.4, u_step_fn=None, v_step_fn=None, with_curvature=False) -> Grid`
Repeats one element (an opening cutter, a panel, a boss) across ONE face of an envelope. The face is selected by its outward side (mesh faces within acos(side_cos) of `side`); rows follow `up`, columns run along the face; spacing is equal or a per-curvature function. Grid.mats: x along the row, y row-to-row, z the local surface normal (per-instance orientation from the surface, not from one plane). Mirror with `layout1.symmetrize_matrices(mats, normal, point)` for the opposite face (exact reflected placements; use with a mirrored cutter). Count and positions are IN the report.
Proof (scenes/face_array_test.py, scenes/renders/face_array_p1_32db5307.png, clay):
- flat plate 10x6, spacing 0.5: 240 placements (12 rows x 20 columns, cell-centred), column step error 0.0%, |grad u| = 1.000, placement z vs surface normal 0.00 deg.
- curved envelope (half-cylinder r=5, h=8): 336 placements, z-vs-normal 0.00 deg, column error 1.5%, |grad u| = 1.000.
- mirror across the tower's symmetry plane (y=0): mirrored positions match the exact reflection to 0.
- wavy plate with v_step_fn = 0.5/(1+3k): 612 placements, columns denser where the surface turns, orientation still exact.
The tower flow: bool1.subtract cuts one opening -> face_array gives the placements -> Instances bakes the cutter per placement (or the opening mesh, mirrored for the back face) -> the report carries the count and the positions.

## 15:1x - THE 1.5% IS THE INTEGER COLUMN COUNT, NOT PARAMETER SPACING; face_array takes a face direction that TURNS with height
`face_array(V, F, side, up=(0,0,1), spacing=(row, col), u_range=None, side_cos=0.5, n_cols=None, stagger=False, max_stretch=1.4, u_step_fn=None, v_step_fn=None, with_curvature=False, step_fit='count', weld=1e-7, u_start=0.5) -> Grid`
`grid_on_surface(..., step_fit='count', min_chain=0.35)` (the rest of both signatures unchanged)
- `side` is now a constant direction OR a FUNCTION `side(height) -> direction`, evaluated at each mesh face's own centroid height along `up`. A function is what a twisting envelope needs: every face is judged against the direction its own height asks for, so the band spirals with the form instead of lying on one plane. Per-instance orientation is unchanged, still from the local surface normal.
- `step_fit='count'` (default) keeps n = round(length/step) and the step becomes length/n; `step_fit='step'` keeps the step exactly, drops the column that does not fit and splits the leftover between the row ends, reported as the end margin.
- `weld=1e-7` merges coincident vertices of the selected patch before rows are cut, `min_chain=0.35` drops selection slivers, `u_start` sets the row phase (0.5 cell centres, 0 on the low edge).

### WHICH 1.5% IT IS (the question asked directly)
It is the integer column count. It is NOT parameter-space spacing and NOT the surface's own deviation.
- Columns sit at equal shares of the arc-length density along the row. With a constant step that is exactly equal arc spacing on the wall: measured within-row spread of the placed step 3.6e-13 per cent over 16 rows, i.e. equal to machine precision.
- The residual is n: the row is 10.3390 m long, 10.3390 / 0.5 = 20.678 steps, n = round = 21, step = 10.3390 / 21 = 0.4923 m, 1.53 per cent short of the 0.5 requested. Every row on that half-cylinder is the same 10.3390 m and the same 1.53 per cent.
- If a caller needs the step itself, `step_fit='step'` gives 0.00 per cent (0.5000 placed) with a mean end margin of 0.1695 m. Both are honest; the default keeps the count and the report says which.
- New report entry `column_step` states requested mean, placed mean, worst row and the within-row spread, so this can never be read as a spacing error again.

### THE TURNING FACE (the tower's case): orientation exact, tracking bounded by the selection, column error as above
Cylinder r = 5, h = 8, 0.5 spacing, side rotating 32 deg bottom to top. The half-cylinder is not usable for this: the band is 120 deg wide, so at the top it runs past the 144 deg mesh edge and the row centre is pulled in. The test uses a full ring (the tower is a closed body).
- 336 placements, 16 rows x 21 columns, n_cols='auto'. Orientation: placement z vs local normal worst 0.00 deg in count, step and auto modes. The turning face does not cost orientation.
- Column error: count mode 1.16 per cent (330 placements, rows of 20 and 21 columns because the row length jitters where the selection edge is), step mode 0.06 per cent, auto 0.59 per cent mean and 2.38 per cent worst row. Within-row spread 0.027 per cent (chord vs arc: on R=5 a 0.5 step has chord/arc 0.999583).
- Band tracking (band centre azimuth against the direction the height asks for): worst 0.89 deg with 3.79 deg of azimuth per mesh face, 0.38 deg with 1.88 deg per face. It halves when the faces halve, so it is the selection boundary quantising to whole faces, not a lag in the direction. On the flat face of the rounded-square tower it is 0.01 deg.
- Opposite face: a second call with the side turned 180 deg lands 1.89 deg off 180 on every row (same quantisation). A MIRROR IS NOT THE FAR SIDE ONCE THE BAND TURNS: mirroring across the plane through the axis maps azimuth a to 180 - a, so the mirrored band sits 2a(z) from the back band - 1.9 deg at the bottom, 61.6 deg at the top on a 32 deg twist, only 6 of 336 placements within 1 cm. Mirror stays correct for an envelope that does not turn with height (tested before, exact).
- Two faults found and fixed on the way, both silent before:
  - A closed envelope's seam splits a band that crosses it into two short rows: the 180 deg band came out at 5, 6 and 11 columns before the weld. After welding coincident patch vertices it is 21 columns on every row.
  - A selection edge cut by a row made a 0.012 m chain that became a one-column row and pushed the column error to 28.7 per cent mean and 97.6 per cent worst. Chains under 0.35 of a step are now listed as slivers and not placed (the report names them).

### THE REAL PLAN: rounded square, corner radius 0.18 w, twisting
w = 6, h = 8, corner radius 1.08, twist 32 deg, side_cos 0.9 (the flat face), spacing 0.5, n_cols='auto': 160 placements, 16 rows x 10 columns, band tracking 0.01 deg, orientation 0.00 deg, placed step 0.477 against 0.5 (4.59 per cent: the row is 4.78 m, 9.56 steps, so 10 columns). Step mode gives 0.5000 exactly with a 0.137 m end margin at each end of the row.
Drum by drum, 8 deg per drum, side a step function of height - the side has to match the build:
- Rigid drums (each drum its own prism rotated 8k deg): band centre 0.00 deg off its drum's face, 10 columns on every row, and rows landing exactly on the joints (z = 2, 4, 6) are clean because no face straddles a joint.
- One continuously twisted mesh with the same step side: the body turns inside the drum while the side does not, so the band's footprint slides across the face, up to 4.89 deg within a drum. Same tool, different build.
So: four rigid drums -> side is a step, rows may sit on the joints. Continuously twisted body -> side must be a ramp (that is the 0.01 deg case above).
Renders (clay included, shape only): scenes/renders/face_array_turn_p1_31c0a15b.png, face_array_tower_p1_75a2fb8f.png. Scene: scenes/face_array_turn_test.py. The earlier face_array_test.py still reports the same numbers.
**Twist, reported as asked.** TWIST_PER_FLOOR = 4.5 degrees, so 36 degrees per drum (eight floors) and 144 degrees from base to top. That is well above the 20 degree threshold where corners barely move between terraces, so no change was needed and none was made.

**The renderer rule.** `shade1`'s pixel-rule splat commit (b461499) is an ancestor of HEAD, so the rule is in the build being rendered. No metre-spacing warning is printed for this scene, and the floor bands still read as fuzzy dashes, so the rule is not engaging on this scene's path and the fuzz is NOT yet attributable to the band. The judgement stays open; it needs either the warning to appear or the spacing to be measured per render.

**Build times.** core41.sweep_field became about 20x more expensive with the outline-sampling change; the tower's own build is unchanged at about 45 s per render including the render, so nothing here is attributed to it.
    posed {'a': (x, 40 deg)} on a two-bone rig, hand tip:
      before the fix   [0, 0.200, 0.000]   unrotated: the pose was accepted and dropped
      after the fix    [0, 0.153, 0.129]   the rotation the pose asked for

A rig could not be tilted as a whole, and nothing said so: the pose dictionary was accepted, the build ran, and the
geometry came back unrotated. Fixed in `core/skin1.py` by reading the bone's own rotation before the parent branch, so a
root bone's rotation counts and its children inherit it. Both cases now agree with the built geometry to 0.000000 m.
This is the same class as everything else this week: a value accepted in one place and dropped in another, silently.

## 15:2x - THE FREEFORM PASSES, and the crossing pairs were the detector
- Exact self-intersection test (chair agent's fix) on the re-authored mass, h = 0.006, k = 0.01:
    128 section samples: 25,750 verts, closed, 0 boundary edges, exact 0 pairs, OLD test 1,658 pairs
    256 section samples: 25,760 verts, closed, 0 boundary edges, exact 0 pairs, OLD test 1,664 pairs
  So the old plane-straddle test was counting adjacent triangles that merely touch, and every self-intersection FAIL
  quoted tonight (1,514 here, 1,727 on the earlier mass, 1,401 on the first freeform) is WITHDRAWN with it. The mass at
  ratio 1.65 is not self-intersecting and is not infeasible. My "the crossings are stitch-local" reading was wrong in
  cause and right in conclusion: they were not geometry and not the seam, they were the instrument.
- Freeform verdict line at f = 0.45, h = 6 mm: fold-backs PASS, resolution floor PASS, self-intersection PASS,
  creases scored. 25,752 verts, 51,500 faces, 1 component, closed, 0 boundary, volume 0.0320 m3, median edge 5.85 mm.
- Creases: ONE chain, 5 edges, 27.0 deg peak, at the keel root. So the keel is a real (nearly sharp) feature, not a soft
  swell: the crease criterion is APPLICABLE here and returns a small, located result rather than zero. The earlier "0
  chains" reading came from a refused/older build.
- Section-area bulge at 52 per cent, ratio 33.6 against the higher trough. That is the keel/ridge station against the
  tapered ends, which is the mass as designed, not a fault; it is recorded as expected rather than suppressed.
- Local-edit locality, now quotable: one key's keel 0.12 -> 0.18 m moves the surface 6.1 mm at most and moves 0.0 per cent
  of it more than 0.5 per cent of the diagonal (5.8 mm); 25,752 -> 25,870 verts. A local edit stays local.
- Sheet (formcheck1.contact_sheet, shared): each view is now centred on its own projected bounds at ONE shared scale, so
  the subject fills its panel and a front-versus-side size difference is real; proportions are printed beside front, left
  and top; a footer line carries the local-edit number. Every agent's four-view sheet changes with this.

## FAULT NAMED: form1.Mass sections are a 96-point polygon distance (found on the capital, p00/p01, 4 Dec)
A plain round tube swept through form1.Mass folds at its underside at h 5 mm (thinnest opposite pair 4.35 mm) and the same tube through the kernel's superellipse section (n=2) does not; at h 8 mm both fold (0.78 mm pair). Whether the polygon's own vertices show as a crease depends on the cell size: the sampler class of defect (128 vs 256). A circle should not be a polygon. Not fixed here; capital.volute() uses the superellipse path.
## 15:3x - ENVELOPE CONSTRUCTION (core/form2.py): keys solved, not authored, and the fit is checked on the built field
- An envelope is the same object as a mass: a spine plus keys (FORM_AUTHORING.md). So form2.fit solves the keys instead of
  asking for them: at each of n_keys stations the section is an ellipse (w, h, dx, dy) in the kernel's own frame, chosen to
  contain every point, then the built field is asked whether the points are actually inside. The fit runs in the frames of a
  sampled spine; the field is what gets built; the fit can be right and the mass still wrong, so the check is on the field.
  If points are outside the keys widen and rebuild, and if it still cannot contain them it RAISES rather than returning a
  mass that does not do what it says.
- Tested on the freeform mass's own surface (core/test_form2.py, all pass):
    25,752 of 25,752 surface points inside, min clearance 103.6 mm, worst outside 0.0000 m
    envelope volume 0.0617 m3 against the mass 0.0320 m3, so it is 1.93x the volume of what it encloses
    mesh valid: closed, 0 boundary edges, fold-backs PASS, resolution floor PASS, self-intersection PASS, creases 0 chains
      (correct: an ellipse envelope has no sharp feature, and unlike the keel question this zero is the right answer)
    negative control: a point 5 m away reads 7.90 m outside. The instrument fails when the thing it measures is absent.
    straight case: a straight spine with a wavy point run, contained, closed, min clearance 13.9 mm
- KNOWN LOOSENESS, recorded rather than hidden: the fit takes the max extent per key window and then the smallest ellipse
  round that box, so the clearance is 10x the 10 mm margin asked for, and the max-per-window rule leaves visible ridges at
  the key stations (below the 20 deg crease threshold, so they score zero, but they are there in the clay). The next step is
  a least-squares key fit with the containment as a constraint instead of a max, which should remove both.

## 15:4x - CURVATURE DISCONTINUITY: attempted, and it does NOT pass its own controls. Not on the verdict line.
- Why the row exists: the envelope scored 0 crease chains and showed four plainly visible bands. Crease angle is a C0
  measure; a band between two key windows is a curvature step with continuous tangent, so no dihedral threshold can see it.
- Three formulations were tried on four meshes. The number is a curvature step per edge, |k_e - mean(k neighbours)| divided
  by a local curvature scale, k = dihedral / edge length, with a significance floor (the dihedral itself must move by more
  than 1 deg across the edge) and a chain rule (>= 4 connected hot edges).
    1. neighbours = all edges sharing a face: 34.6 per cent of edges hot on the envelope and 35.6 per cent on the freeform.
       Noise. The across-band and along-band neighbours cancel each other in the mean.
    2. neighbours = parallel edges only (along the band): envelope PASS 4.66 per cent, freeform PASS 4.54 per cent, and a
       deliberate curvature step on a plate read 0.00 per cent. It cannot see the thing it is for.
    3. neighbours = perpendicular edges only (across the band): envelope 5.22 per cent, freeform 5.57 per cent, smooth sphere
       0.74 per cent, deliberate band 0.00 per cent, and NO chains anywhere, so the verdict is PASS everywhere. It does not
       separate the envelope from the freeform either.
- So the row is NOT on the verdict line and is not reported as a check. An instrument that never fires is worse than no
  instrument, and shipping one that fails its own positive control would be the exact fault this file keeps recording.
- What it probably needs: the banding is a step in u, and the kernel already knows u - sweep_field.coords(Q) returns (u, phi)
  for any point. Measuring curvature along the u direction, on a grid of u, turns the question into a one-dimensional step
  detection with a known axis instead of an unstructured edge graph. That is the next attempt, and it should be tested on
  the same four meshes plus a smooth sphere before it goes anywhere near the verdict line.

## 15:5x - curvature bands measured ALONG u (form2.curvature_profile / band_report), and the control reads zero
- The three edge-graph formulations above are KILLED HYPOTHESES and stay here so nobody rebuilds them: every-neighbour
  cancels the step in the mean; parallel-only cannot see a band; perpendicular-only sees the band and the freeform equally
  and produces no chains at all.
- The working version is one-dimensional and uses the axis the kernel already has: sample the surface analytically at a
  fixed phi along u (form2.surface_points), take the curvature of that u-curve, and measure the STEP between neighbouring
  u samples as a multiple of the profile's own curvature. The scale is floored at a tenth of the profile's largest
  curvature, because a straight surface has k ~ 0 and any ratio against it is arithmetic noise (the first run returned
  9.0e15 on a cylinder, which is the instrument telling you it had no scale to divide by).
- Test set and results (24 phi per mass, u step 400, flag at 2.5x):
    straight cylinder, 3 identical keys   PASS, 0 bands, max step 0.00x      <- the control that must read zero
    freeform mass                         FAIL, 1 band at u 0.78, 3.2x across 7 of 24 phi
    envelope, 7 solved keys               FAIL, 3 bands at u 0.17 / 0.66 / 0.83, 3.0x / 3.7x / 4.3x, up to 11 of 24 phi
  So the row fires on the banded envelope, reads zero on a surface that has no bands, and reports the freeform's own mild
  band at one key station rather than pretending it has none. The envelope's bands are both stronger and wider in phi,
  which matches what the eye sees on the sheet.
- Honest limits: the 2.5x flag is calibrated on these three cases and has not been tested against a fourth surface, so the
  row is a REPORT (spike u, spike size, how much of the section sees it) and not yet a verdict-line PASS/FAIL. The band
  sizes are the useful number; the threshold is a convenience. The acceptance for the least-squares envelope fit is that
  this report goes from 3 bands to 0 without the freeform's 1 band changing.

## 15:3x - RESTORED: "twr pass 12" (the rounded-square section) was deleted from this file by a rebase, and the hazard that did it
- The section below was in aa8e648 and is not in the current file. It was dropped by `git pull --rebase -X theirs`: inside a rebase, `-X theirs` resolves conflicts in favour of the commit being replayed, not the upstream, so LOG text added upstream in the same region disappears with no conflict marker. I caused one of these myself tonight and my own ARRAY-ON-FACE section had already been dropped the same way by someone else's rebase (it is back).
- For docs/LOG.md use a plain `git pull --rebase` and resolve by hand, or only append at the end and never rewrite an existing section. A line lost here is an agent's night of measurements gone, and nothing in the tree records that it happened.
- Restored verbatim below; if the tower agent has moved past pass 12, this is history, not a request to revert anything.

### twr pass 12 - the plan is a rounded square, and the twist has corners to move

**The section, changed and nothing else.** The plan was a lobed circle, which is why the elevation had no straight line in it: a round plan gives the twist nothing to move and the eye nothing to read, so the form read as a turned object. The section is now a superellipse - `SECTION_N = 8.22`, solved numerically rather than guessed, against the target corner radius - with `LOBE = 0` and the lobe parameters kept in the file so a lobed plan is still one number away. Everything else is unchanged: same height, floors, terraces, setback, taper, twist, plates, bands.

Measured at mid height, from the built loop: corner radius 2.19 m = 0.178 of the half width (target 0.18), width across the flats 24.60 m, width across the corners 31.94 m. At the base the same ratios give 29.00 m across the flats and 37.66 m across the corners.

The exponent was found by bisection on the curvature radius of a sampled superellipse: n=4.6 gives 0.338 of the half width, n=6.0 gives 0.252, n=8.22 gives 0.180, n=12 gives 0.121. The first attempt at 4.6 was reported as 0.333 by the build and corrected in the same pass, which is the reason the number is printed at all.

**Twist, reported as asked.** TWIST_PER_FLOOR = 4.5 degrees, so 36 degrees per drum (eight floors) and 144 degrees from base to top. That is well above the 20 degree threshold where corners barely move between terraces, so no change was needed and none was made.

**The renderer rule.** `shade1`'s pixel-rule splat commit (b461499) is an ancestor of HEAD, so the rule is in the build being rendered. No metre-spacing warning is printed for this scene, and the floor bands still read as fuzzy dashes, so the rule is not engaging on this scene's path and the fuzz is NOT yet attributable to the band. The judgement stays open; it needs either the warning to appear or the spacing to be measured per render.

**Build times.** core41.sweep_field became about 20x more expensive with the outline-sampling change; the tower's own build is unchanged at about 45 s per render including the render, so nothing here is attributed to it.

## 15:4x - FOUR DRUMS, 36 DEG PER DRUM: the side is a ramp per drum, and a row on a terrace is the failure case (measured)
The parent's description: four drums, 36 deg per drum, 36 deg step at each terrace. That sentence has two readings and their arithmetic differs, so both are measured on a full ring r=5, h=8, four 2 m drums, spacing 0.5, n_cols='auto'. Scene: scenes/face_array_terrace_test.py.
- Reading A, ramp+step: 36 deg ramp inside each drum and a 36 deg step at each terrace. That totals 252 deg, not 144.
- Reading B, one ramp: the next drum starts where the last ended, so the side is one continuous 144 deg ramp and there is no step in the side at all. The terrace is then a 2.20 m setback in the geometry only.
Measured tracking error (band centre against the direction the row's height asks for), orientation exact in every run (z vs local normal 0.00 deg):
- A, rows at cell centres: 336 placements, 16 rows x 21 columns, worst 1.66 deg, 1.18 deg at rows within 0.5 m of a terrace.
- A, rows starting on the low edge (rows exactly on z = 2.00, 4.00, 6.00): worst 36.47 deg. The three terrace rows read 36.47, 17.05 and 0.47 deg: a row on a terrace is a MIXED row, its faces are selected by two different directions, so it is off by up to one whole step.
- B, rows at cell centres: 336 placements, 16 rows x 21 columns, worst 1.42 deg, 0.83 deg at terraces. B with rows exactly on the terraces: worst 1.42 deg, and the row at z = 4.00 reads 0.00 deg. No boundary failure, because there is no boundary in the side.
- Per-drum calls (the construction that cannot mix rows): four calls, one per drum, each with its own ramp. 4 x 84 = 336 placements, 21 columns in every drum, worst tracking 0.71 deg.
So: if the tower's twist really is 144 deg over four drums, the side is ONE ramp (B) and the terrace is geometry; a single call works and no row is mixed. If the side really steps 36 deg at each terrace, do not make one call over the stepped side: make four calls, one per drum, and no row can land on a mixed terrace (A's 36.47 deg row is what a single call does). Per-drum calls are also where the drums' different radii belong, since each drum then gets its own column count instead of one count shared across a taper.
Render (clay included, shape only): scenes/renders/face_array_terrace_p1_9ab17f0f.png. The four strips stepping 36 deg at each terrace are the step reading; that picture is what reading A looks like.
