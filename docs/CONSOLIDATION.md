# Consolidation audit (03:47)
186 live tools after archiving 10 wrappers (was 197 incl. 10 car wrappers + core12). About 100 are not called by the Naruto or vase scenes.
Distinct operations, grouped:
- build: sweep (loft_sections, swept_sheet, jointed_chain, taper_capsule), loft (loft, section_loft, superellipse_prism), blob (ellipsoid, sphere, blob_cluster, sculpt), primitives (box, cylinder, torus, revolve, lathe)
- carve: cut_plane, planar_cut, subtract, smooth_subtract, cavity, groove, panel_gap, skin_inset, wrapped_cut
- blend: blend, blend_all, smooth_union, crease_join, bound_blend
- deform: bend_chain, warp_bend/twist/taper/shear, offset_sections, grow_sections, bump_sections, place_field, rotate/translate/mirror
- displace: gather_folds, crease_ring, displace_gauss, dish, dome, fender_flare, mesh_displace, mesh_wrinkle, patterns
- repeat: repeat, repeat_linear, repeat_field, instances, polar_fold, strand_fan
- mesh path: mesh_extract, mesh_smooth, mesh_render, mesh_normals
- support (not shape): regions, materials, light, post, camera, checks
Real distinct shape operations: about 25. The rest are variants of those, or per-feature wrappers.
Wrappers over core ops still left (candidates to fold into data next): eye, mouth (feature wrappers), crease_plane/crease_ring/character_line/panel_gap (all groove-along-a-curve), dome/dish (one blob displacement), loft/section_loft/two_view_loft (one section table).
Archived this round: arch_cut, blade_cut, blade_sweep, canopy_shell, chamfer_edge, deep_cut, flush_glass, lip_blade, recess_frame, view_solid -> archive/tools/car_wrappers.py
