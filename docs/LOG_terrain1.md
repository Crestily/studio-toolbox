# terrain1: height fields with layered operations (core/terrain1.py)
Scene: scenes/mountain_build.py (massif + erosion, cached npz), scenes/mountain_render.py (strata colour, cover masks, light, haze).
Repro: RS=0.42 PW=1.1 K=6 KC=4 python3 scenes/mountain_build.py 1000 933 16 f3.npz ; then env AO=0.6 FOV=40 EXPO=0.75 CPOS=-1.2,-8.8,1.9 CTGT=0.3,0,1.8 SNOWL=1550 SHRES=4096 STEEP=54 python3 scenes/mountain_render.py f3.npz out.png 1200 675 2 1.2
Build ~60 s, render ~15 s. 2.4M points was OOM-killed (2 GB); 1.05M works.

Reused: core.vnoise, core.smax, core.smoothstep, shade1.render/tonemap/splat_cam, core12._cam.
New (general): grid, noise2, fbm2(ridged), warp, peak, ridge_line, blend, strata, erodibility, slope_deg, normals, curvature, route, flow_area,
erode (implicit stream power + capped deposition + hardness-aware talus), cover_mask, extra_samples, surface_points, aerial_perspective.

Lessons (measured):
- Explicit stream-power erosion pits and churns. The implicit Braun-Willett step cannot cut below the receiver.
- Erosion invisible at 60 m cells shows as gullies, ridges and base fans at 30 m cells. The two-cell rule holds.
- Height-field samples are 1/cos(slope) sparse on steep faces; splats leave black dashes. extra_samples fixes it.

## Pass 2
- peak(profile='exp'): the cone profile ended in a ~50 degree ramp at the foot (slope at r=1 is height*power/radius). exp profile flattens to a toe.
- strata(folds=, group=, heavy_tail=): sinusoidal folds with amplitude several bed thicknesses, formations share hue, massive beds. One STRATA dict (scenes/mountain_params.py) feeds both erosion and colour, so ledges and bands coincide (pass 1 used two different bed sets).
- Render is shape only: flat grey background, no sky, no haze (aerial_perspective stays in the module, unused). CLAY=1 gives uniform albedo 0.62.
Repro: RS=0.75 KK=2.6 FA=700 K=6 KC=4 python3 scenes/mountain_build.py 1000 933 16 f4.npz (112 s here) ; env [CLAY=1 SUNI=1.7 EXPO=0.7] STEEP=54 AO=0.6 FOV=40 EXPO=0.75 CPOS=-1.2,-8.8,1.9 CTGT=0.3,0,1.8 SNOWL=1750 SHRES=4096 python3 scenes/mountain_render.py f4.npz out.png 1200 675 2 1.2

## Ladder test (pass 3, open)
Bead ladders along gully ridges and black pits in the clay are NOT noise octaves and NOT the render path: the same scene rendered from the pre-erosion field (h0, same fbm octaves, same sampling, same splats) has neither. They come from erode(). Spreading deposit with a gaussian (dep_smooth) did not remove them, so deposit is not the cause. Unresolved suspects: implicit cut pulses, pit-fill (40 local passes) re-routing, talus slump. Field has 8898 one-cell closed pits (median 0.28 m deep, 99th pct 1.6 m) in 933k cells. dep_smooth stays as a parameter (default 1.2, no visible effect).

## Ladder: status at end of pass 3
Ruled out by render (clay, same crop): noise octaves (pre-erosion field h0 is clean), splat/sampling (same path as h0), deposit (dep_smooth no change), pit-fill (FP=40 vs FP=0 identical).
Confirmed: gaussian blur of the eroded field by 1 cell (500x467, 60 m cells) before sampling removes the bead ladders and nearly all black dots (BLUR=1 env in mountain_render.py); sigma 2 also removes the gullies. So the beads are cell-scale creases made by erosion (channel incision), finer than the lattice. Blur is a diagnostic, not the fix: it costs the thin features too. Fix to try: width floor on incision (cut a channel at least ~3 cells wide, e.g. spread e over the neighbours across the flow direction), and run it at both resolutions to see if bead pitch scales with cell.
Pit rims: 1147 closed one-cell pits at 500x467; normal swing to neighbours median 8, p90 18, p99 52 degrees, against 9 / 26 / 49 for all cells. Pit rims are not special, so the dots are not explained by the rim normals alone; they vanish with the beads anyway (blur 1). Not resolved whether shading or splat.

## Width floor (pass 3, end)
CORRECTION (read first): the width floor removes the BEAD LADDERS only. The black dots are NOT removed: they remain in the same places at both resolutions (500x467 and 250x233) with the floor on. They are a second, separate defect, not a lattice artefact (the lattice changed, they did not) and not the bead geometry. Earlier lines in this log that say dots vanish with the beads/blur/IW are wrong for IW; blur 1 did hide most of them but blur also removes gullies.
erode(incision_width=sigma cells) spreads each iteration's cut by a gaussian (volume conserved). Same rule as the surface kernel's AUTHORING.md: a sharp fold needs a width of at least ~3x the point spacing; here it is applied to the one stage that makes folds. Same defect as the trunk relief defect.
Test (clay, same crop, 12 iterations): 500x467 (60 m cells) IW=0 beads, IW=1.2 clean; 250x233 (120 m cells) IW=0 beads (visibly coarser, larger in the world), IW=1.2 clean. By eye the bead pitch follows the cell size, which says lattice. NOT measured numerically (no metres figure); crops in scenes/renders/terrain_p3_iw_cmp_*.png (order: 500 IW0, 500 IW1.2, 250 IW0, 250 IW1.2). Gullies are softer with IW=1.2, not gone; not quantified.
Rim-normal hypothesis tested and rejected: pits (1147 at 500x467) normal swing to neighbours p50/p90/p99 = 8/18/52 deg against 9/26/49 for all cells; pit rims are not unusual. The black dots vanish with the beads (blur 1 and IW=1.2).
Ruled out: octaves (h0 clean), splat/sampling, deposit, pit-fill (FP=0 identical).

## Correction and open items (pass 3, end)
- The width floor removed the bead ladders at 250x233, 500x467 and 1000x933. It did NOT remove the black dots; they are unchanged in density. Dots are a separate defect, cause unknown.
- Bead pitch in metres was NOT measured (flow-path autocorrelation found no peak). Question closed practically: the floor removes the ladders at both resolutions, so they are a lattice artefact. If a number is wanted: straight transect across a ladder in the image, pixels to metres through the camera.
- Same rule as the surface kernel's AUTHORING.md: a sharp fold needs width of at least 3x the point spacing.
- Dots test (connected components, normals) not yet run.

## Clay bug (pass 4)
CLAY=1 did set albedo to one grey, but shade1.render was given sky=(0.42,0.55,0.78) and ground colours, which tint the ambient term (blue shadows), plus a warm sun and blue fill. That is a sky in the shading of a shape-only render. Now sky/ground are neutral grey and clay lights are white. Measured: saturation of subject pixels 0 (was median 14/255).
## Per-ridge character
ridgenet1.rasterize(per_branch=...) and grow(branch_descent=...): each ridge gets its own side slope, crest rounding, flank exponent, descent angle. Hand-tuned in mountain_build2: beta(0.7,2.2) sharpness (4 of 83 sharp), rounding floor 3 cells.
## Dots tests (no render), n2 field 500x467
Normal swing vs 3x3 mean >30 deg: 0 cells. So not bad normals on the field. Cells >5 m from 3x3 median: 12456 (2329 >20 m): crests are not spike-free, unresolved. Backface test by camera is not decisive (the far side of the massif is one big component).

## Pass 4: two-scale ridge curvature, 0 vs 12 erosion, dots density test
- ridgenet1.grow(long_curve, long_len): a slowly varying turn rate (AR(1), 4 km correlation) under the per-step wander, inherited by branches. LCURVE=0.28 was too wiggly and made saw-tooth crest bumps at segment spacing; 0.12 used. descent_jitter 1.0, step_prob/knob_prob 0.03.
- Dots density test: 777 -> 73 dark pixels with 4x sample density on steep cells. Coverage, render side.
- 0 vs 12 erosion iterations (K=6, incision_width 1.2): mean height change -46 m, p1 -263 m, 75% of cells change by >5 m. Visible: parallel gullies with ridges between on the main face. Faults: spacing is too regular (corrugated), the foothill apron is still a smooth plane (erosion does not cut it).

## Pass 5: drainage-area-driven incision width (terrain1.erode width_area)
width_area=(sigma_small, sigma_large, A_small, A_large): the incision spread sigma is log-interpolated from drainage area (cells), 1.2 cells at A<=30 to 4.0 at A>=3000 (hand-picked), volume conserved. Same seed, same 12 iterations: top n5 constant width, middle n6b area-driven, bottom n6a area-driven plus ridge spurs run down to z_stop 450 (different layout, the draw order changed).
Measured gully spacing (peaks of detrended row heights through the massif) did NOT separate them: median 721 m, CV 0.58 for all three. The metric is probably dominated by the ridges themselves, so no numeric claim of improvement; by eye only.
Apron: still a smooth plane in n6a. Spurs reach it but erosion does not cut it.

## Pass 6 (final): phase break, apron tilt, final render
Command (seed 11 frozen, same as comparison panels): WA=1 ZSTOP=750 LCURVE=0.12 K=6 RTILT=450 PHASE=1.0 python3 scenes/mountain_build2.py 1000 933 12 out.npz; render CLAY=1 SUNI=1.7 STEEP=54 AO=0.6 FOV=42 EXPO=0.7 CPOS=-1.2,-13,2.6 CTGT=0.3,0,1.7 SHRES=4096, args 1200 675 2 1.2. (SS=1 UP=2 and STEEP 40 were OOM-killed at this size, box limit about 2 GB.)
- Phase break: erode(head_area=...) holds cutting until upstream area reaches a per-cell threshold; the threshold is drawn per ridge (lognormal sigma 1.0, smoothed 3 cells), so gullies start at different heights on neighbouring ridges. By eye, rows are broken up (panel b vs a in p_cmp). No metric.
- Apron: base rises radially toward the massif by 450 m over 15 km (about 1.7 deg) before routing. Faint rills appear on the apron (panel c); it is still mostly smooth.
- Final render checks: subject saturation 0; dark-dot detector count in the report message.

## State of the toolbox from this subject
General (parameterized, no mountain-specific code): terrain1 (grid, fbm2, warp, strata, erosion incl. incision_width, width_area, head_area, extra_samples, cover_mask), ridgenet1 (grow with two-scale curvature and per-ridge descent, rasterize with per-ridge character, crest_samples, visible_fraction).
Hand-tuned, should be derived: summit heights and positions, beta(0.7,2.2) sharpness and its maps to slope and rounding, branch_descent 9-30, LCURVE 0.12, K 6, width_area ends (1.2/4.0 cells, A 30/3000), PHASE sigma 1.0, HEAD0 25, RTILT 450, STRATA values, snow line, camera.
Strata, honest state: hardness currently drives erosion rate and talus only. It does not displace the surface, so strata are invisible as form (no ledges or crags). This is the known gap, not something I finished.
Other open: shape-only drops the atmospheric depth of the brief; far ranges read by silhouette only. Apron still mostly smooth. Dots reduced only by density, coverage is render side. Core noise refactor (one vnoise + fbm) not done. Duplicate: terrain1.fbm2 forks core.fbm / vary1.noise_field.

## Closing notes (pass 6)
- Remaining parallel runs on the main face: those ridges have similar catchments, so a per-ridge area threshold reaches them at similar heights. Not an erosion bug. If another pass is worth it, the fix is upstream of erosion: more variety in the spacing between ridges in the ridge network. Do not tune erosion to fix a ridge problem.
- Strata as form is a capability that does not exist yet, not a pass that fell short. Hardness that only modulates erosion rate and talus is invisible, because erosion has finished by the time the surface is seen. For strata to read as form they must displace the surface: a hard layer stands proud, a soft one recedes, and the talus from the soft layer piles at the foot of the hard one.
- Memory limit: STEEP=40 and UP=2 were OOM-killed at 2 GB, so the final render used STEEP=54. Its dot count (163 pixels, 65 components) is a memory limit, not a quality ceiling; the density test reached 73 pixels at 4x sampling on a 500x467 field. Tiled rendering (renderer agent) is the fix.
