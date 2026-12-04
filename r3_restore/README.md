# Studio restore point: round 3, tools only (no image model, no photos)

Saved Dec 3, 2026 before the hybrid (3D tools + image model) experiment.

What it is
- studio/core.py: the general toolbox, 95 tools (math, noise, curves, shapes, operations, regions, patterns, materials, lights, camera, post) plus the raymarch renderer. No object-specific code.
- studio/car_scene.py: the agent's composition of the BMW M4 from those general tools.
- r4.png: the round 3 render (1280x720). r3.png: round 2. g2.png: first general-tools render.
- studio/core_v1.py, car_scene_v1.py: the earlier 78-tool version.
- studio/old_studio3_object_specific.py: the older version that still had car-specific tools (kept for history only).

Restore
1. Unzip anywhere. Needs Python 3 with numpy, Pillow (scipy not required).
2. cd studio
3. One pass: python3 car_scene.py 1280 720 out.png 1 0     (pass 0 of the saved set; use passes 0..5)
   Combine: python3 car_scene.py 1280 720 out.png 1        (averages out.png.pass*.npy and writes out.png)
   Each 1280x720 pass takes about 35 seconds.
