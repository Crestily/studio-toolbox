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
