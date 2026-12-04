# LOG_render.md - shared renderer (shade1 / core16). Owner: the render agent. Append only.

(My earlier entries in docs/LOG.md were lost to someone's `rebase -X theirs`; this file restates the measured results. Commits: 31400ce, b461499, 17be5aa.)

## Dark specks (31400ce)
- Causes found are visibility mechanisms: far-side or back-facing winners showing through holes, and grazing crest discs. Shadow bias and density were measured as changing nothing. Turn the shadow off first (AUTHORING).
- Trunk 720x760 CAMD=3.2, specks (kernel detector: pixel >25/255 darker than the 7x7 median): no see_through 302; see_through as pushed by another agent 0; with my width rule 6. The width rule keeps thin lattice openings from being welded (openings of 2 px or less are not guaranteed).
- Mountain 500x467: 674 -> 279 specks with the back_grazing pass. Still not speck-free.

## Pixel rule (b461499)
- Splat radius follows the pixel footprint, never metres. A part with faces is resampled at 0.9 px (`_pixel_resample`). Metre `spacing` on such a part is ignored with a DeprecationWarning. Point-cloud parts get their radius capped at 4 px with a warning.
- Slab outline deviation in px at 6.7/31.8/100 px/m, before -> after: 0.6 m 3.79/13.75/20.65 -> 2.49/1.96/2.50; 0.32 m 3.73/14.20/20.65 -> 2.43/2.41/2.50; 0.10 m 3.47/13.70/20.65 -> 2.17/1.91/2.50. The 20.65 is the old 24 px clamp, so the real artefact was larger.
- Judgements made on the artefact (not findings): the 2.5 px floor is the 1 px splat plus tonemap/outline measurement, not a measured limit of the rule.

## Budget allocation, memory and relaxation limits (this commit)
- Hidden-triangle culling: a coarse depth-tested sample (8 SS px cells) marks which triangles are visible; hidden ones get no points. Building 640x800: total visible demand ~1.2M points under the 1.5M budget, every part reaches 0.90 px. 10 s, 1543 MB.
- Allocation modes. `allocation='screen'` splits by screen share; `'uniform'` (default) gives each part demand x budget/total-demand, so a binding budget coarsens EVERY part by the same factor. Reason: at 0.5M the screen-share split put part 0 (3.2% of screen, demand 270k) at 4.25x coarser than part 5, while the big parts stayed at 0.9 px. Grain is where pitch varies inside the picture.
- Declared limit `MAX_RELAX = 1.5`: if the pitch would be relaxed past 1.5x the target, `RenderBudgetError` says the needed budget, the achieved factor and `max_relax=` to accept it knowingly. Warning below the limit now reports part, demand, budget, achieved pitch. Building at 0.5M needs x1.8, so a draft at 0.5M needs `max_relax=2`; at 0.5M it ran 8 s, 1112 MB.
- Memory refusal: `estimate_peak_mb = 200 + 480 B/point + 150 MB per SS-megapixel`, checked against STUDIO_MEM_MB, else the cgroup limit, else MemAvailable; refuses above 85% with a suggested `point_budget` or `ss`. Fit points: trunk 720x760 SS1/2/3 892/1114/1594 MB (1.59M points); building 640x800 ss=1, 2.79M points 1553 MB (the fit is exact on the building, so the 85% headroom is the only margin). MemAvailable is the box's free memory at call time, so another process can make a render refuse that ran a minute earlier; set STUDIO_MEM_MB to pin it.
- Build header: `[render path]` line from render_parts (parts, faces vs point clouds) and from core16.splat_buffers (point cloud, metre spacing, NO pixel rule, radius percentiles, loud when >2% of points are wider than 4 px).
- Grain metric (`screen_pitch_stats`, nearest-neighbour distance of front points in SS px, mean/std/cv and region_std over 32 px blocks), building 640x800. It did NOT separate 1.5M from 0.5M: region_std for parts 2/4/9 is 0.195/0.217/0.258 at 1.5M and 0.165/0.168/0.266 at 0.5M, while the 0.5M picture is visibly grainier on the facade. nn_mean is 0.14-0.49 px, not the 0.9 target, because the part's own dense vertices are kept on top of the resample and dominate the spacing. So the number tracks vertex clustering (parts 2, 4, 9), not the budget. By-eye judgement stays by eye; the metric is not accepted as a grain test.

## Trunk specks (relief_trunk_ms.py)
- CORRECTION: the scene is ONE part, 1,589,779 verts, no faces, a point cloud with metre spacing; the pixel rule never touched it. "Specks survive a pixel-sized splat" was not established.
- The 6 specks (2 components) are in the top 8 rows of the frame: 5 px at rows 4-6, cols 229-231 (1 front point in the box, world (0.126,-0.552,2.358)) and 1 px at row 4, col 380 (world about (-0.335,0.53,2.50)). A detector border effect is untested.
