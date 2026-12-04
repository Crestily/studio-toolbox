# Donkey test (scenes/donkey_agent.py): existing tools only
Built with core41.sweep_field + fuse (13 swept solids, k per part), rendered with shade1 via scripts/render2.py --old --no-match --ss 3, h=8 mm, ~40 s. Judged by eye, no score.py (no reference).
Run: DH=0.008 python3 scripts/render2.py scenes/donkey_agent.py out/hero 1200 840 --old --no-match --ss 3

## Gaps
1. Private repo; clone fails. fuse imports core12->core11->...->core3->core: a 12-deep `import *` chain, not independent modules.
2. Renderer world is z-up, hardcoded in core12._cam. Built y-up, rotated mesh by hand (x,y,z)->(x,-z,y). Needed: world up parameter.
3. render2 computes core16 "old" render by default for exposure match; skipped with --old --no-match.
4. fuse() returns (V,F) only; mesh_extract's normals are dropped. Recomputed normals myself.
5. fuse() has no per-field attribution. Colour painted by ~12 hand world-space rules (belly y<0.70 & |z|<0.12, hooves y<0.07, muzzle x>1.03, ears y>1.40...), jagged edges. Needed: fuse(..., return_owner=True) with per-vertex field index and blend weight.
6. Thin members: at h=20 mm ears collapsed and tail vanished; half-thickness 11-17 mm needs h<=10 mm. h is global so the whole animal pays ~4x vertices. Needed: per-field/adaptive resolution. surf1.sweep not tried for ears/tail.
7. sweep_field axes depend on `up`: with up=(0,1,0) on a horizontal path, w is vertical. N sign flips with path direction so dy meaning varies. Used up=(0,0,1) everywhere after trial and error.
8. Sections are superellipses only (w,h,n,dx,dy). No brow, cheek, jaw, knee, hock, hoof. Main cause of the toy look. Needed: arbitrary closed 2D outline per station, interpolated along u, as a field.
9. No ground plane or shadow catcher; donkey floats. ENV ground only tints reflected light. Needed: ground(z, extent) receiving shadows.
10. Dorsal stripe rule (|z|<0.035, y>0.95) does not show in render; cannot debug because nothing says which surface a rule landed on (see 5).
11. No fur/surface detail; layout1.scatter_surface for hair not tried.
12. Mirroring is a hand loop (s=+-1). Needed: mirror_about(plane) on fields. constrain1.on_surface not tried for eye/nostril; fuse gives no surface function to project onto.

## Hand-placed numbers (~190)
13 centre-line paths (3-5 points x 3 coords, m); per-part w,h,n,dy arrays; 13 fillet radii k (0.015-0.06); ear splay/length (0.15 lateral, tip height 1.70); tail path; leg joints (hock x=-0.58,y=0.36); ~14 RGB colours and all colour thresholds; eye (0.93,1.19,0.08) r0.028, nostril (1.17,1.05,0.04) r0.03; camera pos/target/fov; h. Proportions from memory (withers ~1.05 m, body 1.0 m, ears ~0.35 m), not measured. constrain1 and vary1 unused.

## Wrong and unfixed
Sausage torso (no barrel, tuck, hip, withers); crease at neck/shoulder from k=0.06; straight tube legs, no knee/hock/hoof taper; mane a thin dark line; ears uniformly dark; small in frame; dorsal stripe missing.

## Scorecard for the fox tool
(a) donkey head distinct from fox head, (b) thin members without global resolution cost, (c) per-part colour, (d) mirrored limbs, (e) shape per station beyond superellipse.
