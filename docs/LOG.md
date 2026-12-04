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
