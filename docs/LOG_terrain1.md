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
