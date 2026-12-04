# Map every live tool to a family of what 3D things are made of. Prints counts and the unmapped list.
import re, collections
FAM = {
 'solid': 'swept_loft loft_sections section_loft loft sculpt blob_cluster ellipsoid sphere box cylinder capsule torus taper_capsule jointed_chain superellipse_prism revolve lathe polygon_prism dome cavity grow_sections bump_sections offset_sections surface_point bound_field blend blend_all smooth_union union subtract smooth_subtract intersect cut_plane planar_cut crease_join bound_blend halfspace shell shell_offset mirror smin smax smin_safe smax_safe rect2d two_view_loft place_field bend_chain'.split(),
 'sheet': 'swept_sheet drape mesh_subdivide field_grid grid_sample'.split(),
 'strand': 'strand_fan sample_surface grow_guides clump_strands strands_to_cloud build_strands'.split(),
 'instance': 'repeat repeat_field repeat_linear instances polar_fold'.split(),
 'detail': 'gather_folds groove panel_gap crease_plane crease_ring character_line displace_gauss skin_inset wrapped_cut fender_flare opening_lip mesh_displace mesh_wrinkle mesh_bumps mesh_folds mesh_curvature dish curvature_of decal pattern_band pattern_grid pattern_mul pattern_ring pattern_sectors pattern_stripes pattern_weave pattern_mottle pattern_roadfilm pattern_scratches fbm hash3 vnoise'.split(),
 'deform': 'warp_bend warp_bend_scale warp_chain warp_shear warp_taper warp_taper_scale warp_twist rotate translate plan_taper_above plan_clamp rake'.split(),
 'mesh': 'mesh_extract mesh_normals mesh_smooth mesh_save_obj mesh_render mesh_components check_floating check_intersections check_flat'.split(),
}
inv = open('tools_inventory.md').read()
names = re.findall(r'^- `(\w+)`', inv, re.M)
import glob
for f in glob.glob('core/core12.py') + glob.glob('core/core13.py'):
    names += re.findall(r'^def (\w+)', open(f).read(), re.M)
names = sorted(set(n for n in names if not n.startswith('_')))
fam = {n: k for k, v in FAM.items() for n in v}
c = collections.Counter(fam.get(n, 'support (camera, light, material, post, region, math, check)') for n in names)
print(len(names), 'tools'); [print(' ', k, v) for k, v in c.most_common()]
