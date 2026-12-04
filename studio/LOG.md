# v3 structure run (Dec 3 evening)
- 8:12-8:25: built core6 (splat: sdf_points, splat_buffer, composite) - works, then dropped per user correction, parked.
- 8:14-8:22: core7 (ao_field, contact_shadow, ground_contact, edge_mask, supersample_edges, pattern_mottle/scratches/roadfilm, worn_paint, silhouette_diff). Look work, stopped per user correction.
- 8:24: core8 structure tools: crease_join/smin_safe/smax_safe, chamfer_edge, polyline_dist, character_line, dome, recess_frame, blade_cut, plan_clamp, spoked_wheel, canopy_shell, lip_blade. All tested finite, gradmax 1.0-1.8.
- 8:26: clay_sheet.py: 5 near-ortho clay views (side, front, rear, top, front34), decorative objects excluded. Baseline = rounds/clay2/.
- 8:29: plan_clamp had a gate discontinuity (gradmax 35) - removed the gate, now gradmax 1.0.
- 8:33: car_scene_s.py = structure scene: new top curve (roof peak behind front seats, fastback rear glass, short deck) + plan_clamp PLANW (full width at bumper corners). Result: visually almost identical to before - the profile change was too timid. Needs a real greenhouse rebuild with canopy_shell.
- TODO next: canopy_shell greenhouse, then creases (hood edges, shoulder), domes, grille recess_frame, blade lamps, wheel arches + spoked_wheel, splitter/sill. Then 7-view before/after clay sheet (front, front34, side, rear34, rear, top, low34).
# v3 structure run (Dec 3 evening)
- 8:12-8:25: built core6 (splat tools) - works, then dropped per user correction, parked.
- 8:14-8:22: core7 (ao_field, contact_shadow, edge_mask, supersample_edges, pattern_*, worn_paint, silhouette_diff). Look work, stopped per user correction.
- 8:24: core8 structure tools: crease_join/smin_safe/smax_safe, chamfer_edge, polyline_dist, character_line, dome, recess_frame, blade_cut, plan_clamp, spoked_wheel, canopy_shell, lip_blade. Tested: finite, gradmax 1.0-1.8.
- 8:26: clay_sheet.py near-ortho clay views, decorative objects excluded. Baseline rounds/clay2/.
- 8:29: plan_clamp gate caused gradmax 35 -> removed gate, now 1.0.
- 8:33: car_scene_s.py: new top curve + plan_clamp PLANW. Result visually almost unchanged - profile edit too timid. Needs real canopy_shell greenhouse rebuild.
- next: canopy_shell greenhouse, creases (hood edges, shoulder), domes, grille recess_frame, blade lamps, arches + spoked_wheel, splitter/sill, then 7-view before/after clay sheet (front, front34, side, rear34, rear, top, low34).

## 9:19 PM - 7-angle before/after clay sheet (structure only)
- Fixed clay_sheet.py top view: the straight-down ortho camera gave a degenerate up-vector
  (cross(fw,[0,0,1]) == 0) so the whole frame came out flat grey. Now (0.02,0.03,-1.0).
- structure_sheet.png rebuilt: 7 rows (front, front 3/4, side, rear 3/4, rear, top, low front 3/4),
  left = v1 hh2 (118 tools), right = structure pass (163 tools, 7 of them the parked splat set = 156 active).
- Honest verdict: real but small gains - roof peak behind front seats, fastback rear glass, shorter deck,
  wider fenders/track, two separate kidney pockets, partial hard shoulder, sharper sill.
  Still wrong, worst first: (1) greenhouse is one rounded blob, no crisp beltline or inward roof lean;
  (2) wheel arches barely cut, wheels sit flush/proud; (3) lamps have no wedge shape;
  (4) kidney pockets shallow, slats do not read; (5) hood domes faint; (6) nose is full width, no plan taper.
- MISSING GENERAL TOOLS now ordered by payoff: canopy_shell v2 (beltline + roof lean + A-pillar rake),
  arch_cut that cuts outer skin only, wrapped lamp cut, crease with falloff width control,
  plan taper curve for the nose, diffuser/lip tool.

## 9:25 PM - canopy_shell v2 step 1 (tumblehome + roof edge) and window recess
- New general tool `plan_taper_above(d,P,z0,z1,w0,w1,corner)`: narrow a body above a height (any tapered cabin/roof).
- New general tool `skin_inset(d,P,shape,depth,corner)`: cut a recess by removing a skin layer that follows the body's
  own offset, so depth stays even on curved panels. General: window recess, panel step, badge seat.
- section_loft gained `lean` (width falloff exponent) and `roof_r` (top corner radius). Defaults keep old behaviour.
  Scene now uses lean=1.0 (straight tumblehome) and roof_r=0.052 (tight roof edge), crown 0.05.
- Measured after: cabin half-width x=0 -> 0.79 at z=1.00, 0.747 at 1.10, 0.702 at 1.20, 0.666 at 1.28, 0.614 at 1.34.
  Roof edge half-width ~0.62-0.66 = roof panel 1.24 m wide. Before, the section narrowed quadratically into a dome with a
  0.10 top radius, so the roof read as a blob with no edge.
- Honest: the tumblehome + tight roof edge DO read in clay (side view roof now has an edge and the glass leans straight).
  The 13 mm side-window recess is real (surface moves 13 mm, verified by ray probe) but INVISIBLE in clay at 640x360
  without AO or shadows. Do not count it as a visible gain; it belongs to the paint phase.
- Still wrong, worst first: windshield base has no cowl break (glass blends into hood), A-pillar base vague,
  rear quarter still bubbles, then arch_cut (skin only) and the wrapped lamp cut.

## 9:42 PM - front regression found and fixed; tall barred kidneys, blisters, diffuser
- REGRESSION FOUND (reported to main): the front went backwards not because of the grille code but because
  plan_clamp held the body almost full width to the nose, so the front face became a wide flat wall and the kidneys
  and intake merged into one long mouth. Fix: PLANW tapered at the nose (0.845 -> 0.755 half-width at the front).
- Front rebuild: kidney band now stands 50 mm proud of the fascia plane (raised frame), kidneys taller
  (half-height 0.215 -> 0.295, half-width 0.16 -> 0.185, centres +-0.205), slats switched to vertical bars
  (pitch 0.036). One wide intake replaced by two wide side intakes + a centre intake above the splitter.
- Fender blisters: 0.052/0.030 -> 0.078/0.062 over both axles. Reads as a real bulge in side and 3/4.
- Rear: diffuser recess (55 mm) under the tail plus two strakes. Reads in rear 3/4.
- Arch skin carve (skin_inset, 55 mm): REVERTED, second failure. It rings the wheel with a raised lip and the tyre
  looks sunk. Kept the old through-cut, which reads correctly. Logged: the arch needs a lip/flange tool, not a skin carve.
- Regression guard live: REGIONS.md + best/ snapshots (cabin_2130, wheels_2104, flanks_2118).

## 9:47 PM - opening_lip tool (arch lip)
- New general tool `opening_lip(d,P,c,r,lip_w,amount,y_in,axis)`: a rolled raised lip around a circular opening in a
  skin, only on the outer skin. Used on both wheel arches (lip_w 0.026, amount 14 mm, y_in 0.80).
- Honest: MARGINAL. The arch edge is a little more defined in the side view but it is not a big change at 640x360.
  Not counted as a win. Tool count 166.
- State now (car_scene_s.py): tapered nose, proud kidney panel with tall kidneys and vertical bars, three intakes,
  bigger fender blisters, diffuser + strakes, straight tumblehome cabin, tight roof edge, arch lip, old through-cut arches.
- Next in order: wrapped lamp cut (wedge lamps following the fender corner), blister crease rim, plan waist,
  crisp beltline, Y-split thin-spoke wheels with a deeper dish, then the 7-angle clay sheet next to the generated M4 sheet.

## 22:02 — bake -> one closed mesh + smooth viewer (general tool `meshtool.py`)
- New general path: `bake()` the min distance field to a voxel grid, `mesh_from_grid()` runs marching cubes
  (skimage) and takes smooth normals from the field gradient (trilinear), then `write_viewer()` quantises
  (uint16 positions, int8 normals, uint32 indices) into a self-contained HTML with orbit / wheel zoom /
  right-drag pan, plus `?yaw=&pitch=&dist=` for a fixed view.
- Numbers: 25 mm grid 213x96x84 -> bake 4.9 s, mesh 0.1 s, 90,536 verts / 181,226 tris, HTML 3.99 MB.
  30 mm grid -> bake 2.7 s, 63,310 verts / 126,764 tris, HTML 2.79 MB. Winding auto-fixed by gradient agreement.
- Verified visually in headless Chrome from 5 angles (front, side, rear 3/4, top 3/4, hero 3/4).
- Quality loss vs the analytic field: anything under ~2.5 voxels softens (4.5 mm panel gaps, 10-12 mm
  character lines, thin lamp slits partly close). Shape reads much better than the 9-tap splat: no speckle,
  proper silhouettes. `fastpreview.py` splat stays as the sub-second iteration path.
- Tool count 167 (core9) + this module. `spoked_wheel` in core8/core9 is still broken (lip + hub only) —
  the GLS rim is built from polar_fold instead; fix or retire it.

## 22:05 — GLS passes 3-6 on the mesh path (all viewed, honest gain notes)
- pass 3: front face was blank because every front cut used an inverted slab clip (min instead of max), so the
  grille/star/louvres/intake regions were empty. Lamps were 50 mm slits buried 0.16 m inside the nose; now
  recessed pockets with a proud lens. Star and lenses were bores (maximum(d,-s)) instead of bosses (minimum(d,s)).
  Roof rails sat at y 0.735 where the roof is only ~0.72 wide, so they floated beside it. Hood raised and
  flattened. Tailgate glass recessed. Door handles + shoulder line added. GAIN: large, the front reads.
- pass 4: crown 0.030->0.018, drop 0.03->0.02, r 0.12->0.10, arch-to-tyre gap 70->45 mm, stronger shoulder,
  slimmer D-pillar. GAIN: small (arches clearly better, body still soft).
- pass 5: cap_h 0.14->0.10, tail lamps wrap the corner, rear bumper step. GAIN: medium on the rear, nose still soft.
- pass 6: lamp prisms reached past the plan corner and made "ears"; pulled inboard (front lens y 0.505-0.805,
  rear 0.405-0.765). GAIN: small but the ears are gone.
- Open: body still reads closer to a 2015 Suburban than a 2025 GLS (soft radii, weak nose), 3-point star,
  lamp signature, Mercedes rim, chrome window surround, mirrors are a blob.
- Mesh path cost per iteration: bake ~5 s + mesh 0.1 s + 4 browser screenshots ~15 s.

## 22:45 - GLS scene loads and renders again on core9 (118 tools)
- Recovered the GLS scene from the transcript fragment and completed it: the lights list, the Scene and
  the render block were cut off, and four tools it calls were missing with different signatures than mine.
- Signatures recovered from how the scene calls them (these are the originals):
  section_loft(P, lo, hi, top, bottom, wb, ws, szc, wr, cap_h, lean, roof_r, crown, drop),
  plan_clamp(d, P, wcurve, corner), character_line(..., gate, project='xz', profile),
  panel_gap(..., project, gate), spoked_wheel(P, c, rim_r, tyre_w, n, split, dish, lip, hub_r, spoke_w, axis, face),
  rake(d, P, x0, z0, amount, sign).
- All reimplemented to those signatures. core9.py = 118 tools, and the GLS renders in 9 s at 480x270.
- HONEST: the body is a slab. My section_loft is a guess at the original's section maths, so the GLS
  proportions are wrong (no greenhouse break, arches barely cut, wheels look small). It loads and renders,
  it does not look like the GLS we had. Next: tune section_loft against the GLS numbers (length 5.207,
  width 2.030, height 1.823, wheelbase 3.135).
