# Restoration status - Dec 3, 22:38

## Recovered and verified
- core.py - the r3 95-tool library, intact from the restore zip. Verified: `tool_report()` -> 95 tools
  (math 10, noise 5, curve 1, shape 11, op 20, region 11, pattern 11, material 8, light 1, camera 2, post 15).
- One fix applied to core.py: V3() now broadcasts array arguments (a scene line passes an array as one
  component). Pristine copy kept at restored/core_r3_pristine.py.
- scenes/m4.py - the M4 scene, recovered byte-for-byte from the transcript (single heredoc write, complete).
  Verified: renders 480x270 in 6 s, image m4_check.png shows the blue M4 in the studio with kidneys,
  glass, wheels, floor reflection. This is the "M4 closed, good for now" state.
- meshpath.py (bake -> marching cubes -> self-contained orbit HTML viewer) - recovered.
- figure_tools.py - the 8 general figure tools (taper_capsule, curved_capsule, spikes, blob,
  rounded_plate, belt, rot_about, ...) - recovered.
- viewer/naruto.html + figure_naruto.py + sheet2..sheet6.png - Naruto work from tonight, untouched.
- LOG.md (9.8 KB v3 log) and REGIONS.md (regression guard list) - recovered from the transcript.
- core9.py - rebuilt as a thin layer over core.py: from core import * plus smin_safe, smax_safe,
  subtract_shape, plan_taper_above, skin_inset, opening_lip, wrapped_cut. 102 tools. The four
  post-r3 tools are verbatim from the transcript appends; the other three are reimplementations.

## Partial
- restored/gls_partial.py - the GLS scene. The transcript cut the write at the lights list: the file
  ends mid-`Lights3(...)`. The body (5 functions) is there, the render block is not.
- restored/transcript_replay/ - everything else the transcript could rebuild: core3.py (26 tools),
  early core.py (78 tools), studio.py, agent_run.py, agent_v2.py, fastpreview.py, viewer_export.py,
  fit/mk.py, the .sh render scripts, early LOG.md. Useful as history, not as the current library.

## Lost
- core6 / core7 / core8 bases: they were built by copies and patches the transcript only stores in
  truncated form, so the 118/142/163/166-tool library cannot be rebuilt exactly. The tool names are
  known from LOG.md; the missing ones are being reimplemented on core9.py.
- The r4-r9 car scenes (car_scene_s.py etc.) beyond what gls_partial.py holds.
- rounds/ (all rendered sheets and best/ snapshots), best/, the clay sheets.

## Next
1. Reimplement the remaining structure tools named in LOG.md on core9.py: dome, crease_join,
   chamfer_edge, polyline_dist, character_line, recess_frame, blade_cut, plan_clamp, spoked_wheel,
   canopy_shell, lip_blade, section_loft(lean, roof_r), panel_gap, fender_flare, tinted_glass, Lights3.
2. Rebuild car_scene_s.py (structure pass) on them and compare against the last 7-angle sheet.
3. Finish the GLS scene body.
