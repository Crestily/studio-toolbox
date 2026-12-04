# Tiled rendering: design (not built)

Status: design only, parked on Dec 4 2026. Nothing in core/ implements it. Purpose: anti-aliased hero frames (SS=2..3 at 1500 px and up) on a 2 GB box.

## Why we cannot just render bigger
Measured, relief trunk scene, 720x760, scripts/render2.py (the figure includes render2's old-renderer comparison pass, so it reads a little high):

| SS | peak RSS | wall time |
|----|----------|-----------|
| 1  | 892 MB   | 9 s       |
| 2  | 1114 MB  | 18 s      |
| 3  | 1594 MB  | 35 s      |

A 1520 px frame has about 4x the pixels, so SS=3 needs several GB. Full-frame depth (f64) and vertex-id (i64) planes, the np.roll copies in the splat post-passes, the normal and direction planes and the base/coverage planes all scale with Wf*Hf.

## Two memory problems, in two places
1. shade1 (this design): full-frame buffers and post-passes.
2. Scene point sampling, BEFORE shade1. The failures seen at SS=2/3 ("dies right after the displacement pass", "1520 px at SS=1 dies in blue-noise sampling") happen while a scene builds its points. Tiling shade1 alone does not fix them. Sampling must be tiled too: sample only the triangles whose projection falls in the tile plus margin, per subject, in the scene. That is scene-side work and differs per subject.

## What breaks bit-identity if tiles are plain crops
1. Dither noise keyed on array shape. `_hash01(Hf, Wf, 7)` in the shadow PCF and `_hash01(bh, Wf, 3 + seed)` in SSAO (seed = band index) depend on the flat index of the array they are given. A tile gets different noise for the same pixel. It passes at SS=1 by luck on a single tile. Fix: key the hash on global pixel coordinates (x + y * Wf_full), and make the AO seed a function of the global row, not the band number.
2. SSAO reads the full-frame depth buffer out to `ao_radius` projected to pixels. Reach in px = ao_radius / (z_nearest * sc / Hf). At close range this is tens to hundreds of px. Margin must be at least this, computed from the nearest hit depth in the tile window, not a constant.
3. Normal smoothing is `gaussian_filter` with sigma = ss * smooth (reach about 4 sigma, scipy default truncate). Bloom is a second gaussian at sigma 2 * ss. Both need that much margin.
4. The splat post-passes use `np.roll`, which wraps at the frame edge. That is a seam bug on its own, tiles or not. Cumulative reach: hole fill 3x3 and 5x5 twice each, see_through two passes of radius 2, back_grazing up to 9 px (kmax). The see_through width rule labels connected groups of candidate pixels; a group cut by a tile edge can look small and be closed wrongly. Margin must exceed 3 x the width limit plus the largest group it should keep, or the groups touching the margin must be left unchanged.
5. Glass layers and shadow maps are global. The shadow map does not depend on the view, so tiles share one map. Glass layer buffers are splat buffers and follow the same window rule.

## Design
- `splat_cam(..., window=(x0, y0, x1, y1))`: window in SS-frame pixels. Same global projection (pos, fw, rt, up, sc, full Wf, Hf), buffers sized to the window, pixel coordinates offset by (x0, y0), points outside window plus splat radius culled before splatting. Winner order is unchanged because culling keeps relative index order within each radius group.
- `render(..., window=...)`: ray directions and `_project` use the full frame size with the offset; `_ssao` projects taps with the offset and treats taps outside the window as unavailable, so the window must include the AO reach.
- `render_tiled(parts, cam, W, H, tile, **kw)`: compute margin = max(AO reach, 4 * gaussian sigmas, cumulative splat reach, 3 * see_through width limit + group size). Render each tile at window = tile grown by margin, crop, write each tile to disk, assemble with a final pass that downsamples SS per tile (tile edges aligned to multiples of SS).
- Exposure matching (render2 bisect) must be computed once on a thumbnail, not per tile.

## Acceptance
- SS=1, one frame, same settings: `np.array_equal(single_frame, tiled)` must be True (not allclose). Check with shadow, AO, glass and bloom on.
- No visible grid at SS=3 on a flat wall and on a lattice, using a tile smaller than the margin on purpose to prove the margin is computed and not luck.
- Peak RSS at 1520 px SS=3 under 1.5 GB, recorded in this file.

## Not done
Nothing here is implemented. First step if resumed: key the hashes on global coordinates and fix the np.roll wrap (both are bugs without tiling).
