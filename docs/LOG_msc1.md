# multiscale1 + aniso1 (Dec 4 2026)
Files: core/aniso1.py, core/multiscale1.py, core/test_msc1.py (4 checks pass), scenes/skin_face.py, scripts/msc_render.py.
- aniso1: Region (oriented ellipsoid, per-axis radii = anisotropic falloff), CurveRegion (across/along radii, signed side), ops expand,
  scale, displace, pinch, ridge, fold; deform() with add/blend multi-region composition, preserve_curvature=k (detail carried in the
  local normal frame over a smoothed base), keep_volume (scalar normal offset restoring enclosed volume exactly, tested).
- multiscale1: three layers (macro/meso/micro) as position-only functions, so each switches off independently. Adaptive tessellation
  = conforming edge splitting (1/2/3 marked edge patterns, cubic Bezier midpoints), size field from layer activity. Manifold checked.
  band_noise: amplitude = amp_rel * wavelength. density_report(): fine/coarse density, ratio, uniform cost.
- Folds decision: displacement fields own folds and wrinkles (aniso1 ridge/fold, applied at refined vertices, band-limited, cheap).
  Field carve owns macro concavities that need a fillet at a rim (eye socket, nostril, ear cup). The test uses displacement for both
  because carve was not in the repo when built; they must not be stacked on the same feature.
- Not consumed yet: the surface-kernel relief tool is not on main; micro uses band_noise as the hook (micro_apply).
- Test pass 3, renders_msc/p3_be08e395 (colour + clay, front/three/side, macro only / macro+meso ablations). Density: 28k verts, finest
  1.91M/m2 (~0.7 mm), coarsest 21k/m2, ratio 92x, uniform at finest would be 214k verts (7.6x more). Caveats: finest percentile is
  influenced by sliver triangles (edge_min 0.15 mm), so the ratio is optimistic; no scorer was used, these are mesh measurements.
- Honest state of the face: layer separation reads (forehead lines appear only with meso, pores only with micro) but the macro head
  is crude (ball-like nose wings, hollow under nose, shallow folds in clay). It exercises the engines; it is not a good face.

## Pass 4 (renders_msc/p4_09326ad1): macro rebuilt as masses
- core/mass1.py (oriented superellipsoid fields), scenes/head_masses.py: cranium, maxilla, mandible, chin, brow, zygomatics, jaw angles,
  ears, nose masses, neck fused with fillets; eye sockets, nostrils, mouth line, ear cups, cheek hollows by carve. Macro layer in
  skin_face is now this mesh (no sphere deformation). Meso (displacement) owns forehead lines, frown, lids, nasolabial, crow's feet,
  marionette, lip lines; micro owns pores on the cheeks and nose. Carve and displacement never touch the same feature.
- Density, mesh measurements, not scorer numbers: 92,407 verts; finest 5.83M/m2 (0.41 mm), coarsest 157k/m2 (2.5 mm), ratio 37x;
  uniform at the finest level would be 1.00M verts, so 10.8x fewer. Slivers still skew the finest percentile: quote the vertex ratio.
- Clay reads as a head from front, three-quarter and side. Remaining faults: zygomatic masses stand out as a shelf, chin is a blob, pores
  are lumpy rather than crisp, folds are low contrast under this light. Relief tool not used on the face by instruction.

## Pass 7 (renders_msc/p7_38295726): fillet union on the mass joints, ear rim/bowl/lobe, chin in the mandible, relief1 for micro
- mass1.fillet_fuse uses skin1.fillet_union per joint (radius 0.006..0.030 by joint), mass1.ellipsoid uses the iq distance bound so the
  fillet sees near-true distances. Chin is the front of a power-2.6 mandible body, not a sphere. Ear = rim solid + lobe, concha carved.
- meso feature 0.0045 (edge 1.5 mm): at 0.0075 the base mesh (2.5 mm) already met the target, so folds were sampled at under 3 points per
  fold width and jagged (AUTHORING rule 2). Micro now calls relief1.relief (feature 2.5 mm, spacing 0.67 mm, amplitude 0.35 mm).
- Mesh measurements: 94,808 verts; finest 5.89M/m2, coarsest 157k/m2, ratio 37x, uniform at the finest 1.00M verts, 10.5x fewer.
  edge_min is 9 um (surface-nets slivers in the macro mesh): not fixed, it skews the finest percentile.
- Faults left: jagged creases at the mouth corners where marionette/nasolabial folds meet the carved mouth line, and the pores are
  nearly invisible at 0.35 mm (0.9 mm read as blotches, p6, so they were backed off). Mouth area is the weakest part of the face.

## Pass 9 (renders_msc/p9_a5776155): eyes, nose, lips, ear landmarks, slivers
- Eyes: eyeball solids (scenes/eyes.py: sphere, cornea bump, iris/pupil as vertex colour) seated at (+-0.031, -0.075, 0.0205), radius 12.5 mm.
  Lids are rim masses (upper r_z 7 mm, lower 5.5 mm) fillet-joined, with an almond slot carved through them (half height 4.2 mm so the
  upper margin covers the top third of the iris). The upper-lid fold above is a meso displacement fold. Eyeballs render as separate parts;
  in clay they take the same grey.
- Nose: narrow upper bridge, wider lower bridge, round tip ball, two alae with an alar groove carved, nostrils carved.
- Lips: upper and lower lip masses plus a mouth slit carved between them (slit thickness 4.8 mm: a 2.2 mm slit is under the 2.5 mm cell
  and does not resolve). Folds end before the lips.
- Ear landmarks as a constraint, measured on the mesh: ear z range -0.0358 .. +0.0287; brow ridge z 0.0303, alae bottom z -0.0385.
  Top within 2 mm of the brow, bottom within 3 mm of the nose base. Ear z span is derived from BROW_Z and NOSE_BASE_Z in head_masses.py.
- Slivers: mass1 output weld_short(0.15 h) and multiscale1.build welds after refine. Shortest edge 0.16 mm (was 9 um), 0.5th percentile
  0.34 mm, mesh closed and manifold (every edge shared by 2 faces). The density percentiles now describe real triangles.
- Density (mesh measurements, not scorer numbers): 94,102 verts, finest 5.78M/m2, coarsest 157k/m2, ratio 36.8x, uniform at the finest 0.97M
  verts, 10.3x fewer.
- PORES ARE NOT A DISPLACEMENT JOB. At 0.35 mm amplitude they are invisible, at 0.9 mm they read as blotches (p6). On a head this size a pore is
  about 1/600 of the height; what makes one read is shading turning over inside it plus a colour change. That is a colour and micro-normal
  problem. relief1 stays at 0.35 mm here as barely-there texture. Do not tune amplitude to make pores visible.

## Pass 11 (renders_msc/p11_b483a75f): eyes recessed, age parameter, ears laid back, wider cranium
- Eyes: eyeball centre y -0.0715, radius 12.5 mm (front pole about 2 mm behind the lid front); slot half height 4.6 mm centred z 0.0195 (outer
  corner tilted 6 deg lower); lid masses 10 mm / 10.5 mm thick with fillet 7 mm; carve rim 3 mm. Iris 0.40 rad, pupil 0.14 rad (about 1/3 of
  the iris), sclera (0.74, 0.66, 0.63) not white. Open: the visible iris is small in the clay lighting; no lid caruncle.
- Age: MSC_AGE in 0..1 (default 0.45) scales every fold and ridge depth by AGE^1.4 and widens fold sigma by 1 + 1.2 (1 - AGE), and forehead ridge
  sharpness 1 + 1.5 AGE, so young is nearly smooth and old is deep and hard-edged. One parameter drives all of them.
- Ears: yaw +12 deg (rear edge out, front edge to the skull), placed at x 0.0725 (cranium half width at that height is about 0.067) so they
  are not swallowed; bowl carve reduced. An earlier -20 yaw made the ear stand forward as a flap in the front view.
- Cranium: radii (0.080, 0.101, 0.083), power 2.15 (was 0.072, 0.096, 0.084 sphere-like): wider above the ears, more volume behind.
- Mesh: closed and manifold, shortest edge 0.13 mm, 0.5th percentile 0.34 mm. 94,487 verts; finest 5.86M/m2, coarsest 157k/m2, ratio 37.4x,
  uniform at the finest 1.03M verts, 10.9x fewer.
- Ear landmark z not re-measured after the move (the vertex filter picks up the cranium side). The derivation from BROW_Z / NOSE_BASE_Z is
  unchanged; re-measure with a tighter filter before quoting.

## pass 12 (renders_msc/p12_c003cb87)
**HEADLINE: the operator bought 1.3 degrees, the parent's shape bought 25.** Cranium/temples p95 crease angle at h=0.003: hard min 43.3, smooth min 18.4, fillet 17.1. Smooth min to fillet is 1.3 degrees. Tapering the cranium toward the face as one mass is what removed the shelf (43.3 to 17.1 is 26; the operator alone is 1.3). The parent's shape decides the crease; the operator and its contact length barely matter. This agrees with the boolean agent: a cylinder parent leaves 15 to 33 degrees, a blob parent 2 to 6.

Junction table (p95 |signed dihedral|, degrees, h=0.003, hard min / smooth min / fillet): cranium/temples 43.3/18.4/17.1; cheekbone/face 40.1/12.7/11.7; chin/jaw 47.8/6.7/5.9; nose/maxilla 69.8/23.1/19.4; lids/brow 43.9/24.2/22.9; ear/skull 41.3/33.3/33.0. Caveat: the mask (both mass fields within fillet radius + 1 mm) is wide, so p95 mixes the junction with the masses' own curvature. Lid and ear masses are 3 to 7 mm radius, so their angles are mostly curvature, not crease. Max-crease values are noisier than p95.
- Cranium tapered toward the face (one mass, no wide sphere meeting a narrow face), brow fillet 0.022, asymmetry parameter MSC_ASYM (1.5 mm: eye line, nose, mouth, ear height), 60 mm ear with helix, lobe, concha, antihelix, tragus. Ear measured against the ear-less head (verts > 1.5 mm off it): top 4.3 / 2.7 mm below BROW_Z, bottom 0.0 / 2.0 mm from NOSE_BASE_Z (R/L), height 67 mm incl. lobe.
- scripts/junction_measure.py: junction-masked signed skin1.edge_dihedral, hard min vs smooth min vs fillet, no carves, same mesher. Run at h=0.003 (comparable to the connection engine table) and 0.002. Mask = both mass fields within fillet radius + 1 mm.
- Near-ortho views o_front/o_side/o_back/o_top (camera 4 m, fov 2.6) and section_p12.png. Faults: framing crops the head, lower-face skin lumpy, back view is a plain egg (no occiput/nape).
- 138,175 verts, 276,359 tris, edge min 0.16 mm max 2.9 mm. No scorer.

## pass 13
- Lumpy cheeks and chin: macro+meso renders clean, adding the micro layer produced the lumps (relief1 ridged at 2.5 mm feature over the whole lower face). Skin there is the smoothest on the head, so the micro mask (PORE_AREA) is now nose and the crease beside it only. A placement fault, not an amplitude one: the amplitude (0.35 mm) did not change.
- Ortho views reframed to a 0.36 m field.

## pass 14
- Proportions held to ANSUR II male means (scripts/proportions.py prints them on the section plot): head breadth 152.0 vs 154.3 mm, bizygomatic 142.3 vs 142.6, head length brow-to-back 200.9 vs 199.5, menton-sellion 120.6 vs 122.6, bizygomatic/head breadth 0.936 vs 0.924. Before: cranium 172 wide, cheeks 120 (ratio 0.70), face 109 mm tall. Cranium narrowed 0.081 to 0.0715 half-width, zygomatics moved out and enlarged and blended with a 32 mm fillet, mandible lengthened. The lengthened face and wide cheeks fixed the 'small face on a big sphere' read.
- Neck and shoulders are one swept section (core/mass1.column: half-width, half-depth, centre-depth tables over z), not a base mass: neck 98 mm wide for 79 mm visible below the chin (0.35 of head height), then a flare to 330 mm (2.2x head width) over 76 mm (1/3 head height). Spine is straight and vertical; it cannot carry a clavicle or a sloped trapezius. Width by z is in the report (proportions.txt).
- Eyes still sit proud (not yet done). Ortho field (0.36 m) crops the shoulders.

## pass 15 (code only, preview checked at 3/4; full msc_render and four views still owed)
- The cheek scoop of p14 was not the fillet. It was the 'cheek hollow' carve (ellipsoid at x=0.052, y=-0.062, z=-0.030, k 6 mm) left from an earlier pass, which cut a rimmed dent under the new, wider cheekbone. Removed; added a convex buccal fat + masseter mass under the zygomatic (fillet 30 mm). Convex in the three-quarter preview. Judgement: the added mass was the fix; a bigger fillet would only have softened the rim of a carve that should not exist.
- Zygomatic x moved 0.0475 to 0.0455 to hold bizygomatic after the new mass.

## audit after p14 (head_masses and skin_face)
- Deleted skin_face.macro_regions() and its macro_apply/macro_act/cache. It was never added to the layer list, so it never acted, but it names a cheek mass and a temple hollow, so a reader hunting the cheek scoop would trust a block that looks like the cause and is not. (The scoop was the stale 'cheek hollow' carve in head_masses.)
- Defect shape, named: a value nobody declared, and something downstream trusted it (silent default, shadowed definition, grid coincidence, unclamped derived value, inferred class, stale carve, wrong-path test, impure function, and this dead block). Invisible in a render, visible in a measurement.
- Eye slot mechanism: core41 smooth subtraction in mass1.fillet_fuse (not skin1 groove). Measured alive: surface front y at slot centre -73.8 mm with the slot vs -85.5 without (11.7 mm recess); 5 mm lateral -75.3 vs -84.8; 5 mm up -88.0 and down -86.3 (brow and cheek line, unaffected). Eyeball front (centre y -71.5, R 12.5 mm) is at -84.0, so the ball's apex is 2 to 4 mm behind the brow-cheek line but about 10 mm in front of the recess floor: the ball is not inside the pit, the pit is as deep as the ball's centre.
- Rule: keep a mass or carve placed against a landmark that still exists; re-place the one placed against a coordinate that was right once. Meso folds to be re-projected from landmarks (canthus, ala, mouth corner, jaw angle, brow).

## eye slot as a slit (preview, no pass number yet)
- Carve ellipsoid (0.0195, 0.010, 0.0065) at y=-0.092, rim 2 mm (was (0.0135, 0.013, 0.0046) at y=-0.086, rim 3 mm). Floor at y=-0.082, 2 mm behind the cornea apex (-0.084). Aperture target ~30 x 10 mm (en.wikipedia.org/wiki/Palpebral_fissure; males 27.0 x 8.0 mm, https://pubmed.ncbi.nlm.nih.gov/18349663/).
- Probe (scripts/eye_probe.py), front y mm, with slot, right eye, before -> after (no slot in brackets): centre -73.8 -> -82.2 (-85.5); 5 mm lateral -75.3 -> -82.6 (-84.8); 10 mm lateral -80.1 -> -82.0 (-83.2); 15 mm lateral -79.9 -> -79.9; 5 mm up -88.0 -> -87.8; 5 mm down -86.3 -> -86.3.

## nostrils and iris (preview)
- Nostrils: slit ellipsoids (2.8 x 8.5 x 6 mm half-axes) on the underside of the nose at z=-0.0385, long axis back and out, yaw 30 degrees, rim 1.5 mm. Were forward-facing round holes at y=-0.1085.
- Iris: half-angle 0.51 rad, so diameter 0.49 of the ball (11.7 of 24 mm; sin 0.51 = 0.488); pupil 0.18. Cornea width follows the iris, bulge 12% of the radius (1.5 mm). Highlight is a render/material job, not geometry; not done.

## lids as the margin of the slit (preview)
- The slit already sets the aperture: z 14.5 to 24.5 mm at the surface (iris spans 14.4 to 26.6 at its front), so the upper margin crosses the iris top by about 2 mm and the lower margin meets the iris bottom. The lid masses were the problem: 7.5 mm and 6.5 mm z half-axes lay over it as a roll and a bag. Now upper (16.5, 9.5, 4.2) at z=26.2, lower (15, 9, 3.2) at z=13.5, both y=-79, fillet 4 mm (was 7). Probe right eye, slit/no slit: centre -82.0 / -83.5, 5 mm lateral -81.7 / -82.0, 5 mm up -87.8, 5 mm down -86.8 (was -86.3).
- Correction to the figure supplied for the cornea: 1.5 mm bulge, not 2.5 (an apex at 2.5 mm would stand in front of the brow-cheek line at y=-87 found by the probe). The geometry wins over the quoted figure.
- Visible fault: the lid margins look frilly in the preview (thin sliver strips along the carve rim).

## rolled-edge lid margin tried, not adopted (mass1.tube kept as a general tool)
- Tube radius 1.4 mm (2.8 mm thick) along the aperture rim, 40 points, added after the slit carve (fillet 2 mm), lid masses removed. Profile at x=eye centre, front y mm by z: z 14.5..16 -86.3 (lower margin), z 13 -79.7 and z 10 -78.9 (cheek just below it); z 23.5 -85.4, 25 to 26.5 -86.3/-86.1 (upper margin), z 28 to 31 -85.5..-85.3. The upper margin is only 0.8 to 1.0 mm proud of the brow side; the lower margin floats 6.6 mm in front of the cheek below it, because without the lid mass the cheek under the slit is recessed (-79). Preview reads frilly and crusty along both rims. Reverted to the thin lid masses; the lower lid needs a cheek surface to meet, so lower lid and cheek-under-the-eye have to be built together.

## eye surround: infraorbital rise (preview)
- Cause of the 6.6 mm gap: the cheek under the eye sat at y=-79 because no mass rose to the lower lid. Added an infraorbital ellipsoid per eye (20, 13.5, 8.5 mm half-axes, centre y=-0.073, z=0.0055, fillet 10 mm). Profile at x=eye centre, front y mm by z (6, 8, ... 34): before -79.1 -79.2 -81.1 -85.9 -86.8 -84.9 -82.3 -81.7 -82.6 -83.9 -87.8 -88.0 -87.5 -86.2 -84.8; after -86.5 -86.3 -86.2 -86.4 -86.8 -85.0 -82.6 -82.0 -82.6 -83.9 -87.8 -88.0 -87.5 -86.2 -84.8. Lower margin (z=14, -86.8) to cheek (z=6): 7.7 mm drop becomes 0.3 mm.
- Upper margin (z=26, -87.8) vs brow side (z=28, -88.0): unchanged, 0.2 mm behind the brow. The 1.5 to 2.5 mm proud target is not met and I did not chase it: anatomically the brow ridge stands at or in front of the upper lid, so that target is questioned, not applied.
- mass1.tube: a rolled border (rim, wire, piping, edging) as a capsule chain with a closed form so the mesher resolves its diameter. For rolled borders on any object.
- Fold-backs (edges over 150 deg) on the current head after the nostril slits: 39 on 170k verts, vs 17 on p14. Positions: ears (-73,23,25), (-77,15,-15); and chains at x=-11,-10.5,+11, y=-103..-95, z=-44..-35: the nostril slits and philtrum. New, caused by the underside slit carve. Nothing at the p14 left-cheek coordinate (-53.9,-46.2,-30.7): the nearest vertex of the current mesh is 12 mm away, so it cannot be compared until the cheek is rebuilt on the same geometry.

## rolled rims (rule) and corrections
- RULE: any carved opening needs a rolled rim, and the rim radius must be at least two cells. A sharp rim thinner than the cell is two sheets the mesher bridges into fold-backs. Nostrils, mouth (vermilion border), ear (helix) and eye (lid margin) are all rolled rims in nature.
- Applied: nostril slit rim 1.5 to 3.5 mm, eye slit rim 2 to 3.5 mm (core41 smooth-subtraction k). scripts/foldcount.py (edges over 150 deg, by region) at h=1.6 mm: before 32 (nose/philtrum 15, ears 11, eyes 6), after nostrils 17, after eye slit 11 (ears only: the ear root is a base-mesh bridging of sheets 1.7 mm apart, per the validator). Eye floor still -81.8 at centre (was -82.2).
- Corrections to figures supplied from memory, both overruled by measurement: cornea bulge 1.5 mm not 2.5 (an apex at 2.5 would stand in front of the brow-cheek line); the upper lid margin proud of the brow by 1.5 to 2.5 mm was an invented target, a brow ridge stands at or in front of the upper lid and the measured 0.2 mm behind is right.

## carved openings must have a rolled rim: now a required condition
- Principle: A CONSTRUCTION THAT CANNOT BE EXPRESSED CANNOT BE GOT WRONG. mass1.fillet_fuse raises ValueError for any carve whose rim radius is under min_rim_cells (default 2) times the cell h. A rule in the LOG is a hope; a refused argument is a guarantee. Same principle elsewhere on the toolbox today: the skinning agent's bone cap that cannot be coincident with its parent's, the feline agent's lengths in metres.
- All head carves raised to a 3.5 mm rim (alar groove 2 to 3.5, mouth slit 1.5 to 3.5, concha 2.5 to 3.5, canal 1.5 to 3.5). foldcount: 11 -> 7 (ears 7, everything else 0). The ear fold-backs (base-mesh sheets 1.7 mm apart) and the 132 deg ear-root crease (blend radius) are separate faults and are reported separately.
- Brow into lid, tried and reverted: lid fillet 4 to 11 mm made the upper lid and brow stand 1.7 mm further forward (y at z=26: -87.9 to -89.6) and steepened the slit's upper edge (max profile slope 60 to 68 deg, 61 to 72 deg at +8 mm). The metric sampled the slit rim, not the brow under-edge, so it is not a clean under-edge measurement. Not adopted.

## cheek hollow behind the zygomatic (the dark patch in the side view)
- Measured, not looked at: outermost x of the right side at z=-10 by y: zygomatic 71.8 mm at y=-40, 60.7 at y=0, 64.1 at y=30. A real concavity, 11.1 mm drop from the cheekbone to its floor (6.8 mm below the line from cheekbone to skull). Meso regions: none has weight there (probed 4 points); it is not a fold. The dark patch was the key light's cast shadow into this hollow.
- Cause: zygomatic and buccal masses 72 mm out, the narrowed cranium 64, and nothing between (masseter/parotid). Added a masseter mass (x=0.044, 28 x 60 x 60 mm, fillet 30 mm). Drop now 6.0 mm (72.2 to 66.2), and the patch is gone from the side preview. Bizygomatic 144.5 vs 142.6 (ratio 0.950 vs 0.924), inside the band, not chased.
- NOT ADOPTING A CHANGE YOU CANNOT MEASURE: the brow lid-fillet change was withdrawn for that reason.
- Crease peak angles in earlier entries (junction table, 132.6 deg ear) are faceting at the stated h, not shape: a peak falls with h, so only the fraction and count of edges over 25 deg at a stated h, or a peak that survives a second cell size, may be quoted. The fold-back count is topological and stands.

## the eye read as a hole: the aperture was a tunnel, not margins behind the ball
- Measured before changing anything, with scripts/eye_cover.py (visible eyeball aperture: frontmost skin per 0.25 mm cell against the ball surface at the same x, z; the ball is visible where it stands in front). Before: 14.8 x 6.8 mm right, 14.2 x 6.2 mm left, 71 and 68 mm2, iris 12.2 mm filling 83 and 86 percent of the width. Adult male palpebral fissure 27.0 x 8.0 mm (Messner et al., PMID 18349663).
- The stated cause (lid margins sitting beside the ball, ball uncovered) does not survive the measurement: every aperture-rim vertex sat 2.1 to 5.1 mm outside the ball surface, in front of it, none behind its equator. The fault was the other way round. The slot carve was an ellipsoid whose back face stopped at y=-82.0 mm, 2.0 mm in front of the cornea apex at -84.0 and up to 5 mm at the corners, so the aperture was a 2 to 5 mm deep tunnel of skin with the ball at the bottom of it.
- Fix in two parts. (1) The slot is a tube through the lid along y, 25.6 x 7.2 mm, rim 4.5 mm, opening past the cornea apex so the ball itself caps the opening. (2) The eyeball moved 1.5 mm forward (centre y -71.5 to -73.0) so the cornea sits 1.5 mm under the lid surface instead of 3.0 mm. Eyeball icosphere level 4 to 5: the iris and pupil boundary was a ragged star at level 4.
- After: 22.8 x 8.3 mm on both sides (84 percent of the fissure width, 104 percent of its height), 154 and 153 mm2, iris 54 percent of the width. Preview: sclera either side of the iris, aperture almond-shaped.

## mouth and lower lid: both fold-back sites were rims thinner than two cells
- 6 fold-backs at (-16.1 to -16.5, -87.8 to -88.0, -56.6 to -59.2) mm. Owner found by switching parts off one at a time: the lip tubes are innocent (6 remain with the lower tube removed). The owner is the mouth slit carve, 4.8 mm tall with a 3.5 mm rim, so its two rims nearly met. Slit raised to 6.8 mm tall with a 3.2 mm rim: 6 to 0.
- Vermilion border tubes tried at 2.5 mm and at 3.3 mm radius, both removed: at 1.6 mm cells a tube laid on the lip surface reads as a torn crust in the preview, frilly with a knife-edge junction. The border has to come out of the mass transition, not out of a tube on the surface. Mouth is not finished: the lips still read as a slot in a flat muzzle.
- Second site of the same class: the lower lid was 15.0 x 3.2 mm half-axes, a 3.2 mm tall tip, and the eye-slot carve turned its inner end into 6 fold-backs. Widened to 17.5 x 3.8: 6 to 0.
- Fold-backs now 7, all at the ears, 152,751 verts. The two rims fixed today were thinner than two cells, which is the same failure the ear hypothesis predicts, met from the other side.

## pupil boundary, lips standing proud, pass 16
- Pupil was a faceted octagon because the iris and pupil colours are per-vertex on an icosphere, so the boundary is the vertex ring. Level 5 gave a 16-sided pupil, level 6 gives about 48 sides around a 2.24 mm pupil: chord error 2.24 x (1 - cos(pi/48)) = 0.005 mm against the 0.22 mm the brief allows. Level 6, 40,962 verts per globe.
- Mouth: the lip bodies did not stand proud of the muzzle, which is why no carve gave a vermilion. Upper lip body moved forward 6 mm (centre y -0.084 to -0.090), lower lip 4 mm (-0.082 to -0.086), philtrum base pulled back 1 mm. Profile at x=0, front y mm by z mm: -44 -97.0, -46 -97.8, -48 -99.2, -50 -99.7 (upper lip crest, 2.7 mm proud of the muzzle), -54 -97.2, -56 -95.2 (the mouth line, 4.5 mm behind the crest), -60 -95.5, -62 -96.2, -64 -96.4 (lower lip), -70 -94.3, -72 -92.6 (chin). The slit carve is now cut into the space between the two rolled edges rather than behind them.
- Pass 16 rendered at 600x600 into renders_msc/p16_a3e209d2. At 900x900 render2 is killed with SIGKILL (OOM) on the first view, and at 600x600 the four layer ablations still complete; the sheet is at 600 for that reason. Cross-sections through the eye and the mouth are not produced by msc_render.py and are still owed.
- The pass sheet does not carry the eyeballs (skin_face assembles the head only), so the eyes read as dark slits there while they read as open eyes in the eye close-up. That is a scene gap, not a geometry one.

## Dec 5: anisotropic engine, first measurement and why it is withdrawn
Engine: core/aniso1.metric_field, wavevectors on an ellipse |(lam_u kx, lam_v ky)| = 2 pi per octave. Control: stacked_isotropic (circle per octave).
First sheet (renders/aniso/p01_8cd5cc99, now PROVISIONAL): peak estimator read 2.17 for spec 2, 3.22 for 3, 0.336 for 1/3, control 1.07.
Instrument bugs found: rfft2 first axis is full length (halve it); z-buffer background -inf must be masked; region radii (L,L) gave weight <1 (use 2L); stacked control read the x component of N*scalar, which is 0 for normal (0,0,1), so it rendered black and read 160.5 mm. A flat control proves nothing: the control is now checked visually as well as numerically. Lattice value noise had a preferred axis and read 2.12 for spec 3, 1.19 for the control.
Estimator validation (scripts/aniso_estimator_sinus.py), no engine: axial sinusoids read per-axis +4.2% (10 mm), +2.3% (5), +1.7% (3.33), -0.7% (12); ratio within 3%. Oblique plane waves: ratio -7.3% (spec 2), +32% (spec 3). Autocorrelation also fails oblique. The sheet's numbers are not quotable.
Replacement tried (scripts/aniso_estimator_moments.py): rms wavenumber from the Hann-windowed 2-D power, ratio = sqrt(<kv^2>/<ku^2>). Axial off-bin sinusoids: within 0.2%. Unbiased on oblique waves (30 seeds, mean error within 1.2% of the wave-list truth) BUT per-patch scatter is 8-13% (sd) because a thin spectral band on a 160 mm patch has few independent modes. 1% on a single patch is not reachable by any estimator; it needs an ensemble.
Engine, 64 seeds, mesh, moment estimator (scripts/aniso_ensemble.py): spec 1 -> 0.977, 2 -> 1.949, 3 -> 2.917, 1/3 -> 0.326 (each -2.1 to -2.8%, se 2.0%); stacked isotropic 3 octaves 0.988 (se 1.3%). Sd per seed 15-17%.
Open: 3:1 with 3 octaves reads 2.77 (-7.7%): the finest octave lam_v = 0.83 mm is below the 1 mm Nyquist of the 0.5 mm grid, so it aliases. A grid limit, not yet shown as the only cause.

## Dec 5, later: retraction, aliasing boundary, spread
RETRACTED (Dec 5): the claim that the engine's v wavelength is 4-6% short came from the withdrawn peak estimator. With the moment estimator on the mesh over 64 seeds the four ratios sit -2.1 to -2.8% (se 2.0%); a v defect is not confirmed.
Aliasing (scripts/aniso_alias.py, 24 seeds, spec 3:1): 1 octave at 6.67 samples per wavelength reads -2.9%; 2 octaves, finest 3.33 spp, -3.7%; 3 octaves, finest 1.67 spp (0.83 mm on a 0.5 mm grid), -8.0% (se 1.7%). The same 3 octaves on a 0.25 mm grid (finest 3.33 spp) reads -2.9%, i.e. back to the single-octave offset. The multi-octave shortfall is the grid: content near 1.7 samples per wavelength is not represented. The multi-resolution lane measured its own boundary at 1.58 spp (relative error 1.060, correlation 0.269; clean from 6.30 spp). Two lanes, two problems, same threshold. Rule: below ~2 spp is not represented, ~6 spp is clean. The residual -2.9% is common to every case and about 1.1 se of 24 seeds; unexplained, not claimed as engine error.
Spread: engine per-seed sd 15-17% vs 8-13% for my first synthetic. The synthetic stratified its angles; the engine draws them at random. Synthetic with random angles and the engine's 0.15 jitter: 15.9% (1:1) and 14.6% (3:1). The gap closes; the engine adds no variance beyond the mode-count limit.

## Dec 5: two entries that someone will otherwise reopen
REFUSED: stratifying the engine's wave angles (one wave per angular sector) would halve per-patch scatter (synthetic 7.5% vs 15.9%). Refused by the lead: the scatter belongs to the MEASUREMENT, not the surface; stratifying changes the surface so the instrument reads better, the wrong direction of causality. To cut scatter, average over seeds, which changes nothing being measured. It is tempting; do not re-propose it.
RESIDUAL CLOSED: the -2.1 to -2.9% common offset is within the instrument's own oblique bias (within 1.2% over 30 seeds) plus one standard error (se 2.0% at 64 seeds, 1.7 to 2.6% at 24). It is therefore not evidence of an engine defect. Do not chase it.

## Dec 5: p02 sheet (renders/aniso/p02_a19d925b), moment estimator, 32 seeds per case, samples per wavelength on every panel
Ensemble ratio: spec 1 -> 0.969 +/- 0.025; 2 -> 1.946 +/- 0.049; 3 -> 2.917 +/- 0.071; 1/3 -> 0.322 +/- 0.007; 3:1 2 oct (3.3 spp) -> 2.926 +/- 0.050; 3:1 3 oct (1.7 spp, flagged NOT REPRESENTED on its panel) -> 2.765 +/- 0.041; stacked isotropic (6.7 spp) -> 0.979 +/- 0.014. All within about 1 se of spec except the 1.7 spp row.
A second defect found by looking at p02 against p01: the p01 panels were drawn with imshow(z) not imshow(z.T), so axis 0 (x, lam_u) was drawn vertical and every pattern was rotated 90 degrees. Short wavelength along y gives stripes that run along x (horizontal), as p02 shows. p01 had said the 2:1 and 3:1 stripes were vertical. The numbers were not affected, only the drawing. Title overlap fixed (constrained layout).

## Dec 5: pin core/test_aniso_ratio.py (5 s, in scripts/pins.txt) and the orientation lesson
Pin: axial off-bin sinusoids within 0.5% on the ratio; oblique plane waves, 20 seeds, mean error within 3% (this run read -2.3%, sd per patch 7.7%; the 30-seed figure was within 1.2%, so the pin's 3% is a band, not a claim of 1.2); engine 3:1 mean over 8 seeds 2.949 +/- 0.126 within 3 se and 8%; stacked control 1.006 +/- 0.034; separation gap 1.94 required > 1.8; core/aniso_measure.require_spp raises SamplingRefusal below 2 samples per wavelength. 8 seeds has se 4%, so the pin is a separator and a guard, not the 64-seed measurement.
LESSON (lead's, Dec 5): a rendering fault that rotates the content passes a visual check by anyone who has already decided what the content should look like. Read the axes and the orientation claim off the image; the panel prints the quantity and the axis labels. A sheet is inspected against its own axis labels and printed quantities before it is described to anyone.
