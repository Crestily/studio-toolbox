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
