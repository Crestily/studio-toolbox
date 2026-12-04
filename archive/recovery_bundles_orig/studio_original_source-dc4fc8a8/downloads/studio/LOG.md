# Studio LOG (long run, ends 5:30 PM PST Dec 3 2026)
- r3 checkpoint zip untouched: snapshots/studio_r3_tools_only_restore_point.zip
- core3 (113 tools): light/camera/surface core. core4: eyes loop r1..r7 on old car (rounds/ in core4). Old car exhausted.
- Next: v1, v2, ... = new body rebuilt from PLAN.md (core4/PLAN.md) with section_loft tool. Folder per version: /downloads/studio/vN/.
- Known unsolved: hood mottling speckle (not dust). Suspect m.wave normal wobble or trace_term noise.
- Render recipe: python3 car_scene.py W H out.png 1 K (pass K), then without K to combine; CAM env json {"pos","target","fov"}. Side cam: pos(-0.1,-8,0.95) target(-0.1,0,0.62) fov 23.3. Front34: pos(5,-5,1.4) target(-0.1,0,0.58) fov 29. Front: pos(8.5,-1.2,0.75) target(0,0,0.55) fov 20.
- Progress reports sent: 2:17 (r1-r3), 2:28 (r4-r7)
