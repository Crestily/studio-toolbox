# Form and surface playbook for the studio toolbox

Technique knowledge only. No images copied, no models trained, no third-party code pasted. Every item is described so it can be reimplemented in numpy in under a day.

Ranked by expected visible change on our figure against effort. Impact 1-5 is how much a viewer's read of the figure changes. Effort is fraction of a working day: 0.75 = a couple of hours, 4 = most of a day.

Confidence tags: **[solid]** peer-reviewed or a practitioner with a verifiable track record; **[craft]** professional teaching or studio practice, widely repeated, not measured; **[opinion]** one person's blog, useful as a pointer only.

---

## A. Diagnosis: why a chain of primitives reads as a mannequin

Eight causes, each with the item that fixes it. This is the part worth reading first, because it explains why adding more primitives has stopped helping.

1. **Constant radius.** Real limbs taper and have elliptical cross-sections. A capsule with one radius reads as a machined part. Fix: item 5.
2. **Spherical joints.** A sphere at the elbow is a doll's ball joint. Real joints are covered by muscle, fat pad and skin tension, and the transition differs at every joint. Fix: items 5 and 10.
3. **One blend radius everywhere.** A single smooth-min k either leaves visible seams (small k) or melts everything into a soap bar (large k). Real tissue transitions are tight at the wrist and broad at the hip. Fix: item 5.
4. **No plane structure.** Organic form is a set of planes with soft breaks: forehead, cheek, jaw side, temple, the flat of the shin. A pure surface of revolution has no planes, so the eye finds nothing to read. Fix: item 6.
5. **No landmarks.** The eye places anatomy by landmarks: clavicle, acromion, olecranon, patella, ASIS, Achilles. Without them the silhouette is plausible but unlocatable. Fix: item 5.
6. **No compression anywhere.** Fabric and skin fold where they are compressed. A garment that resists compression is a shrink-wrapped shell. Fix: items 1 and 3.
7. **Symmetry and a neutral stance.** Bilateral symmetry plus a T-pose reads as a display model. Fix: item 8.
8. **Detail spread evenly.** Primary masses, secondary forms and tertiary detail are all at the same amplitude, so nothing dominates. Fix: items 2 and 17.

---

## B. The playbook

### 1. Fold discipline in the existing drape solver: two-step compression stiffness
Impact 4 / Effort 1. Confidence **[solid]** (Wrinkle Meshes, SCA 2010).

**Problem it fixes.** Our cloth currently resists compression, so it slides and stretches instead of folding. That is why the jacket hem sags as a smooth curtain and the sleeves collapse as tubes. Compression is the physical cause of folds, and our solver is suppressing it.

**How.** In the edge constraint, use a two-slope stiffness instead of one spring constant. While an edge is compressed up to a limit `cl` (0.02 to 0.05 of rest length), push back weakly, about 5 to 10 percent of the tension stiffness. Beyond `cl`, push back hard, because at that point the cloth is physically folded and further compression is impossible. Keep tension stiffness unchanged. Two extra lines of numpy in the constraint loop, one scalar to tune.

**Why it is first.** It costs an hour and it is the precondition for item 3. Without it there is no compression field to drive wrinkles from.

**Source.** https://matthias-research.github.io/pages/publications/wrinkleMeshes.pdf

---

### 2. Form hierarchy discipline and a reference-free check protocol
Impact 3.5 / Effort 0.75. Confidence **[craft]**.

**Problem it fixes.** We keep polishing at a scale where the figure still does not read. Artists judge form without references by checking a small number of things at a small size, not by adding detail.

**How.** Four render passes, all cheap with our existing renderer:
- **Squint pass.** Render at 512, box-downsample to 64. If the pose and the masses do not read at 64 pixels, no amount of surface detail will save it.
- **Silhouette pass.** Binary mask only, on black. Check negative space, taper continuity along each limb, and whether any silhouette edge is an obvious circle or straight line.
- **Planes pass.** Quantize the surface normal into about 8 buckets and flat-color them. This shows whether the form has plane structure or is a smooth balloon. It is the single most useful diagnostic for item 6.
- **AO pass.** Occlusion only, no key light. Crevices and overlaps show up as value, which is how a sculptor reads depth.

Then three fixed questions: do the primary masses number between 6 and 10 at 64 pixels; does each limb taper monotonically from root to end; does every silhouette change of direction correspond to a landmark or a fold.

**Source.** Plane and value reading: https://doctorlib.org/anatomy/classic-human-anatomy-motion/10.html (book chapter, **[craft]**). Squint test as a practice: https://echodraw.us/blog/the-squint-test-how-blurring-your-reference-improves-your-tr.html (**[opinion]**).

---

### 3. Compression-driven wrinkle displacement
Impact 5 / Effort 3. Confidence **[solid]**.

**Problem it fixes.** Cloth reads as rubber. Real cloth folds in the direction it is compressed, at a wavelength set by the fabric and the panel size. This adds the folds the drape does not produce by itself, without raising the simulation resolution.

**How.** Keep the coarse simulation. Add a finer render mesh (subdivide once or twice, we already do 16k to 66k).
1. Per vertex, compute the mean ratio of current to rest edge length over incident edges. Compression `c = clamp(1 - mean_ratio, 0, 1)`.
2. Gate it: no wrinkle below `c_min` about 0.01, full amplitude by `c_max` about 0.06. Smoothstep between, so folds appear in patches, not everywhere.
3. Compression direction: take the most compressed incident edge direction, project it into the tangent plane. That is the fold axis, roughly perpendicular to the wrinkle ridges.
4. Displace along the normal with a band-limited profile: `A * sin(2*pi*s/lambda + phase)` where `s` is distance along the compression direction, `lambda` 20 to 60 mm for a jacket, and `phase` from a hash of the rest position so folds do not march in lockstep. Add a second octave at 0.4 lambda and 0.35 amplitude.
5. Limit the displacement with the attachment rule from the paper: each vertex may move at most `r` (5 to 15 mm) from its base position. Then run 3 to 5 Gauss-Seidel passes over the fine mesh edges with a rest length pre-stretched to 0.97, which keeps folds crisp and stops them ballooning.
6. Recompute normals.

Two useful knobs from the paper: the pre-stretch factor `s` sets wrinkle density (below 1, folds only in strongly compressed regions); the painted attachment radius sets the maximum fold height per region, so we can allow big folds at the hem and none across the chest.

**Cheap version, 2 hours.** Skip the separate wrinkle mesh and displace the subdivided render mesh directly, steps 1 to 4 plus a normal recompute. Most of the visual gain, none of the solver.

**Source.** https://matthias-research.github.io/pages/publications/wrinkleMeshes.pdf

---

### 4. Mesh relaxation and projection back onto the field
Impact 4 / Effort 1.5. Confidence **[solid]** for the algorithms, **[craft]** for the tuning.

**Problem it fixes.** Stair-stepped silhouettes and faceted shading from the isosurface extraction. This is the difference between "voxel model" and "sculpt" at the same resolution, and it is cheaper than doubling the grid.

**How.** Two passes after extraction:
1. Laplacian smoothing with cotangent weights, 3 to 10 iterations, using Taubin's lambda/mu pair (lambda about 0.5, mu about -0.53) so the mesh does not shrink.
2. After each iteration, project every vertex back onto the zero level set: `p -= f(p) * normalize(grad f(p))`. This keeps the smoothed surface on the intended shape instead of drifting inward.

If sharp features matter (fingernails, cloth edges), the proper fix is dual contouring with one vertex per cell placed by a small least-squares solve over the cell's edge crossings, which is the QEF approach. That is a half-day job and worth doing only once the shapes are right.

**Source.** https://0fps.net/2012/07/12/smooth-voxel-terrain-part-2/ (engineering write-up, **[solid]** in practice). QEF: https://www.mattkeeter.com/projects/qef/ (author of libfive, **[solid]**). Original paper: https://cs.rice.edu/~jwarren/papers/dualcontour.pdf

---

### 5. Landmark, taper and per-joint blend radius pass
Impact 5 / Effort 3. Confidence **[craft]**, anatomy facts from a professional reference.

**Problem it fixes.** The mannequin read. This is the highest-value non-cloth item and it is mostly a table of numbers, not new code.

**How.**
- **Taper.** Give each limb a radius function along the bone axis: `r(t) = lerp(r_root, r_end, t)` plus a Gaussian bulge for the muscle mass (biceps at t 0.35, forearm at 0.3, calf at 0.3, thigh at 0.45). Then make the cross-section elliptical, about 0.8 on the minor axis for a forearm, 0.7 for a thigh, and rotate the ellipse to follow the bone.
- **Landmarks.** Small ellipsoids unioned with a tight k (6 to 12 mm): clavicle heads, acromion, deltoid tuberosity, olecranon, radial head, ASIS, patella, tibial tuberosity, Achilles, C7, scapular spine. Each is 1 to 3 lines of the primitive table and each one gives the eye an anchor.
- **Blend radius by joint.** Replace the single global k with a per-joint value: hip 40 mm, shoulder 35, knee 18, elbow 15, wrist 8, ankle 8, neck 30, fingers 3. This alone removes both the seam look and the melted-soap look, because the melting was coming from applying a hip-sized k at the wrist.
- **Fat pads.** A soft ellipsoid on the compression side of each major joint, amplitude 3 to 6 mm. Skin is not tight over a joint.

**Source.** Form as basic shapes: https://anatomy4sculptors.com/blog/the-elements-of-art-form/ (**[craft]**, professional anatomy reference). Blocking structure with landmarks: https://doctorlib.org/anatomy/classic-human-anatomy-motion/10.html (**[craft]**). Historical canon of constructed anatomy: https://archive.org/details/constructiveanat00brid (**[craft]**, 1919 teaching text).

---

### 6. Planar form pass on the head (and the whole body)
Impact 5 / Effort 3. Confidence **[craft]**, and it is the standard teaching model.

**Problem it fixes.** A head made from blended spheres reads as a balloon with features pressed in. Faces read because of planes: forehead, brow shelf, temple, cheekbone, cheek hollow, jaw side, jaw underside, chin front, nose side planes. This is exactly what the Asaro head teaches, and it is trivial with SDFs.

**How.** Build the head as a base ellipsoid, then intersect it with 10 to 14 half-spaces. Each plane is `dot(p - o, n)`; combine with a smooth max (the mirror of smooth min) at k 2 to 4 mm so the facets have a soft break rather than a knife edge. Place planes from landmarks rather than by eye: brow at eye line plus 12 mm, cheekbone plane through the zygomatic point, jaw side plane along the mandible ramus, chin front plane 8 mm forward of the jaw plane. Subtract thin slabs for the eye socket roofs and the temples.

Two rules that keep it from looking like a low-poly model: only cut a plane where a plane really exists (keep lips, nose tip, chin ball and eyelids curved), and keep the plane breaks at different angles so the value structure reads as a turning form, not a crystal.

The same pass works on the torso and limbs at lower amplitude, and it is what fixes the "smooth tube" look on the shin, forearm and back.

**Source.** https://bueskenart.com/asaro-head/ (**[opinion]** explaining a real teaching model) and https://www.thegnomonworkshop.com/workshops/sculpting-the-planes-of-the-head (**[craft]**, studio workshop).

---

### 7. Fold vocabulary: place folds by type, do not noise them
Impact 4.5 / Effort 2.5. Confidence **[craft]** for the taxonomy, **[opinion]** for the tutorial itself.

**Problem it fixes.** Random or absent folds. Folds are not noise: they belong to five families, and each family is caused by a specific support and compression arrangement. Placing the right family at the right anchor reads as cloth even at low detail.

**How.** Generate fold centerlines, then displace with a ridge profile (`A * exp(-d^2 / (2*sigma^2))` across the line, `A` 2 to 6 mm, `sigma` 6 to 15 mm), masked by the compression field from item 3 so folds only appear where the mesh is actually compressed.
- **Pipe folds:** roughly parallel ridges falling from a support point (shoulder seam, waistband, cuff). Spacing 20 to 40 mm.
- **Zigzag folds:** where a tube is bent, the inside of the bend buckles into alternating chevrons. Anchor at inner elbow and behind the knee.
- **Half-lock folds:** a U where fabric reverses direction at a bend. Anchor at the front of the elbow and knee.
- **Spiral folds:** radiate from a single support and fan out. Anchor at a single shoulder or a gathered waist.
- **Diaper folds:** a sagging U between two supports, meeting in the middle. Anchor at a hood, a loose back panel, a crotch.

Amplitude should decay to zero within about 20 mm of a seam or a hem, because seams are stiff. Six to twelve folds per garment region is enough; more reads as corduroy.

**Source.** https://gvaat.com/blog/how-to-draw-folds-in-clothing-and-fabric-a-step-by-step-tutorial/ (**[opinion]**, taxonomy traced to Bridgman). Garment mechanics from a vendor manual: https://support.marvelousdesigner.com/hc/en-us/articles/47358260153881-Fold-Arrangement (**[craft]** for the fact that real garments are panels that fold along designed lines).

---

### 8. Gesture and asymmetry
Impact 3.5 / Effort 1.5. Confidence **[craft]**.

**Problem it fixes.** The display-model read. Symmetry is the strongest mannequin cue we have.

**How.** Apply one global deformation field to the assembled figure rather than editing primitives: a spine curve (lateral S plus a slight twist), a weight shift of 15 to 25 mm onto one leg, a head tilt of 3 to 6 degrees with a counter-rotation, and a small asymmetric offset (2 to 5 percent) on limb angles and shoulder heights. The pelvis and ribcage should tilt in opposite directions, which is what contrapposto is. Keep the hands and face asymmetric too: one hand slightly more closed, one eyebrow different.

**Source.** https://www.proko.com/course-lesson/mannequinization-structure-of-the-human-body (**[craft]**, but a paid course; the free portion still states the structural idea).

---

### 9. Eyes that read as eyes
Impact 4.5 / Effort 3. Confidence **[craft]** for construction, proportions from a standard guide.

**Problem it fixes.** Dead face. The eye is the first thing a viewer checks, and a sphere with a dot on it fails immediately.

**How.**
- Eyeball: sphere radius about 12 mm, centered so the cornea sits 1 to 2 mm proud.
- Iris: flat disc radius 6 mm on the eyeball surface, 0.2 mm proud, pupil 2 mm. Cornea bulge: intersect a slightly larger sphere cap.
- Upper lid: spherical shell at eyeball radius plus 1.5 mm, intersected with a half-space that cuts the lid margin, covering about a third of the iris. Thicken the margin (a thin torus or a swept capsule along the margin curve), because a paper-thin lid reads as a hole.
- Crease: subtract a thin capsule along the crease line, 2 to 3 mm deep, angled up toward the outer corner.
- Lower lid: flatter, less coverage, a small shelf below the margin.
- Socket: subtract an ellipsoid above the eye for the orbital hollow, and keep the brow ridge as a plane from item 6, so the eye sits in a recess instead of on a ball.
- Proportions to place them: eye line at half the head height, five eye widths across the face, one eye width between the eyes, ear top at brow and ear bottom at nose base.

**Source.** https://ceramicsatlas.com/proportion-guide/face-thirds-and-halves/ (**[craft]** convention, explicitly framed as an average). Feature construction: https://www.proko.com/course-lesson/focus-on-feature-the-eye (**[craft]**).

---

### 10. Joint creases and fat pads on the body surface
Impact 3 / Effort 1.5. Confidence **[craft]**.

**Problem it fixes.** Limbs that look like they are made of one material with no articulation history. Skin bunches on the compression side of every joint.

**How.** Reuse the strain field from item 3 on the body mesh, with much smaller amplitude (1 to 3 mm). At each joint, subtract 2 to 4 short crease capsules on the flexion side (inner elbow, back of knee, wrist, knuckle), and add a fat pad ellipsoid on the same side. Contrast straight and curved: the back of a finger is bony and nearly straight, the palmar side is padded and curved. That contrast is most of what makes a hand read.

**Source.** https://anatomy4sculptors.com/blog/realistic-hands-for-artists/ (**[craft]**, detailed anatomy reference).

---

### 11. Torso structure: two masses, one curve, three planes
Impact 4 / Effort 3. Confidence **[craft]**.

**Problem it fixes.** A torso built as one tapered cylinder has no ribcage, no pelvis and no waist, so the garment above it has nothing to hang from.

**How.** Ribcage as an ellipsoid (roughly 150 x 110 x 190 mm) with a flattened front plane and a costal margin crease subtracted along its lower edge. Pelvis as a rounded box tilted about 15 degrees, wider at the iliac crest. Spine as a curve with cervical lordosis, thoracic kyphosis and lumbar lordosis; place the two masses on it and blend at k 25 to 35 mm. Add the trapezius wedge from C7 to acromion, pectorals as flattened ellipsoids with a clear lower edge, the latissimus taper from armpit to waist, and one plane break at the waist. The iliac crest and the costal margin should both be readable in silhouette; if they are, the garment has somewhere to sit.

**Source.** https://doctorlib.org/anatomy/classic-human-anatomy-motion/10.html (**[craft]**). Structure-first blocking: https://www.proko.com/course-lesson/how-to-draw-structure-in-the-body-robo-bean (**[craft]**).

---

### 12. Hands: palm wedge, knuckle arc, fingers cut not built
Impact 4.5 / Effort 4. Confidence **[craft]**, with a useful failure taxonomy.

**Problem it fixes.** The glove look: a mitten with grooves. Everyone has hands within arm's reach, so this is where a figure is judged.

**How.** Build in this order, not finger-first.
1. Palm as a tapered rounded box, wider at the knuckles than the wrist, about 100 mm long, 85 mm wide, 30 mm thick, with the thenar and hypothenar mounds as ellipsoids and a real hollow between them.
2. Knuckle arc: four spheres along a curve, middle knuckle highest and most forward, index and little set back by 3 to 5 mm. Flat rows of knuckles are the giveaway.
3. Fingers as tapered capsules in three segments with joint spheres at 8 to 10 mm, then **cut the gaps**: subtract a thin wedge between adjacent fingers rather than placing five separate tubes. Cut fingers stay attached to the palm mass.
4. Lengths: middle longest, index and ring close behind, little noticeably shorter and thinner. No two fingers the same.
5. Thumb: two phalanges, rotated about 90 degrees out of the plane of the hand so the nail faces sideways, with a web membrane (a thin blended box) rather than solid fill.
6. Rest curl: 10 to 20 degrees per joint even in an open hand. A perfectly straight hand is a mannequin hand.

**Source.** https://reformsculpt.com/blog/how-to-sculpt-hands (**[opinion]**, vendor blog with disclosure, but the failure taxonomy matches practice). https://anatomy4sculptors.com/blog/realistic-hands-for-artists/ (**[craft]**).

---

### 13. Hair as layered mass, not blades
Impact 4 / Effort 4. Confidence **[craft]**, artist interview.

**Problem it fixes.** Hair that reads as flat blades or as a helmet. Hair reads as mass first: silhouette, parting, layering, and clumps with taper.

**How.**
1. Base mass: the head field inflated 10 to 20 mm, clipped to a scalp mask, so there is a volume under everything.
2. Guide curves: 15 to 25 polylines from the parting, each a quadratic curve with a gravity sag term, length and direction from the hairstyle.
3. Ribbons: sweep each guide into a flattened tube with width `w(t) = w0 * (1 - t)^0.6`, thickness about 0.35 of width, and a slight twist along the length. Taper to a point.
4. Clumps: 3 to 6 ribbons per clump with small offsets and slightly different widths. Union them with a small k (1 to 2 mm) so they read as one clump but keep visible grooves.
5. Layers: two or three bands (under-mass, mid clumps, a few flyaways), with the outer band's clumps 1.4x thicker so they own the silhouette.
6. Break the outline: 4 to 6 loose strands leaving the silhouette.

Avoid even spacing and identical ribbon width. Repetition is the tell.

**Source.** https://80.lv/articles/guide-sculpting-stylized-hair-in-zbrush (**[craft]** interview, explicit about blockout then strands and about repetition as the failure mode).

---

### 14. Garment as sewn panels, not a shell
Impact 4 / Effort 4.5. Confidence **[craft]**.

**Problem it fixes.** The shrink-wrapped look. Real garments are flat panels joined at seams, and the folds follow the panel curvature and the seam tension. A shell grown around the body can never fold the way a garment does, because it has no rest shape of its own.

**How.** Build the rest state as 2D panels: front, back, two sleeves, collar. Define seam polylines on the panel edges and stitch them with distance constraints of near-zero rest length. Add darts as short, stiff folds. Then drape from that rest state. The visible payoff is that folds radiate from seams and the hem hangs from the body rather than sticking to it.

This is the most expensive item here and it only pays off after items 1 and 3, so schedule it last.

**Source.** https://support.marvelousdesigner.com/hc/en-us/articles/47358260153881-Fold-Arrangement and the vendor user guide (https://s3.marvelousdesigner.com/newmdweb/case/20240626/MD+User+Guide+2024.pdf), both **[craft]** vendor documentation.

---

### 15. Material separation in shading
Impact 3 / Effort 1.5. Confidence **[craft]**.

**Problem it fixes.** Everything reading as one grey material, so cloth, hair and skin merge into a single mass at a glance.

**How.** Three cheap levers, no new geometry: roughness (skin 0.4, cloth 0.8, hair 0.35 with anisotropic highlight along the ribbon direction), normal detail (cloth weave at 2 to 5 mm scale, skin pores at 1 to 2 mm, hair grooves along strands), and color value separation (hair darkest, cloth mid, skin lighter). Keep the detail amplitude low; the goal is that the masses separate at 64 pixels.

**Source.** Item 3's wrinkle paper covers displacement detail; for material read, this is standard rendering practice rather than a citable result (**[craft]**).

---

### 16. Soft shadows and ambient occlusion for form read
Impact 2.5 / Effort 1. Confidence **[solid]** for the SDF methods.

**Problem it fixes.** Hard edges and flat crevices, so the form we built does not show up in the render. AO in particular is how a viewer sees the fold depth we just added.

**How.** Two SDF-native passes: sphere-traced soft shadows (ray-march toward the light, accumulate the minimum of `k * f(p) / t`), and AO by sampling 5 points along the normal at increasing distance and taking the occlusion ratio. Both are a few lines each in numpy and both are far cheaper than adding geometry.

**Source.** https://iquilezles.org/articles/normalsSDF/ (normals from the gradient, with the tetrahedron trick). Related articles by the same author: https://iquilezles.org/articles/smin/ and https://iquilezles.org/articles/distfunctions/

---

### 17. Curvature-scaled surface detail
Impact 2.5 / Effort 1.5. Confidence **[craft]**.

**Problem it fixes.** Detail that fights the form. Uniform noise reads as dirt; detail scaled by curvature and occlusion reads as wear and reinforces the masses.

**How.** Compute per-vertex mean curvature (cotangent Laplacian, or the Laplacian of the SDF sampled at the surface), and scale displacement amplitude by `|H|` and by a cheap AO term. Convex areas get scuffs and wear, concave areas get darkening and finer grain. Keep it under 1 mm on skin, 2 to 3 mm on cloth.

**Source.** Standard practice; the SDF-based AO and curvature reasoning is in the articles listed under item 16 (**[craft]**).

---

## C. Suggested order

Day 1: items 1, 2, 4. Cheap, and they make every later render honest.
Day 2: items 5, 6. The two biggest "reads as human" jumps.
Day 3: item 3, then 7 on top of the compression field.
Day 4: items 9, 12, 10. Face and hands, the two judged areas.
Day 5: items 8, 11, 13, 15. Gesture, torso, hair, materials.
Later: items 14 and 17, and dual contouring if sharp edges still matter.

## D. Source ledger

**Solid, verifiable.** Wrinkle Meshes (Müller and Chentanez, SCA 2010), Position Based Dynamics (Müller et al., VRIPHYS 2006, https://matthias-research.github.io/pages/publications/posBasedDyn.pdf), Dual Contouring of Hermite Data (Ju et al., SIGGRAPH 2002), Inigo Quilez's SDF articles, hg_sdf (https://mercury.sexy/hg_sdf/, the chamfer and round boolean operators are directly useful for plane breaks), the 0fps write-ups, and Matt Keeter's QEF notes.

**Craft, professional teaching, not measured.** Anatomy for Sculptors, Winslow's Classic Human Anatomy in Motion, Bridgman, Proko, the Gnomon workshop pages, Marvelous Designer's documentation, and the 80.lv artist interviews. Reliable on anatomy and on what artists actually do; the numbers are conventions, not measurements.

**Opinion, treat as pointers only.** The fold tutorial, the Asaro explainer, the squint-test post, and the hands blog. Each one is one person's summary, sometimes of a book, and at least one of them is a vendor blog about its own tool.

**Worth knowing but not used here.** The PBD cloth literature after 2010 (strain limiting, substepping) and the example-based wrinkle synthesis line both cost more than a day and buy less than the items above at our current quality level.
