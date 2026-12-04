# Chair exam: timber and moulded

Exam, not a product. No chair-specific tool was added. Where the toolbox cannot do what the chair needs, that is the finding.

## VERDICT

**TIMBER, pass 9, hash b6e65c5b, h=3.0 and 4.0 mm.**
Fold-backs PASS. Resolution floor PASS, thinnest opposed pair 5.92 mm = 1.97 cells at the 3.0 mm cell. Self-intersection PASS, 0 crossing pairs on the exact triangle test (plane-straddle-only 1411). Creases 19301 of 387942 edges (4.98%) over 25 deg at h=3.0 mm and 15579 of 216444 (7.20%) at h=4.0 mm; concave over 2023 and 1451; peak NOT quoted, because it moves with the cell (90 deg at 3.0 mm, 97 deg at 4.0 mm).

**MOULDED, honest build, pass 9, hash b5d41330, h=4.0 mm.**
Fold-backs PASS. Resolution floor PASS, thinnest opposed pair 6.62 mm = 1.66 cells at the 4.0 mm cell; resolved for cells of 4.0 mm and finer, and it FAILS at 5.0 mm (1 pair at 3.68 mm), which is the cell where it stops being true. Self-intersection PASS, 0 crossing pairs exact (plane-straddle-only 306). Creases 7161 of 430620 edges (1.66%) over 25 deg at h=4.0 mm; concave over 5445; peak not quoted (80 deg at 4.0 mm). One closed manifold, 0 non-manifold edges. It carries a visible step at the seat-back junction, which is gap 4 below.

**MOULDED, fade workaround for gap 4, hashes 4257e8ca (12 mm) and c0a79256 (40 mm), h=4.0 mm.** Not the exam result. The workaround fails at both ends, and that failure is the finding.
At 12 mm (4257e8ca): fold-backs PASS, resolution floor PASS at 7.54 mm = 1.89 cells, self-intersection PASS (0 exact, plane-straddle-only 241), creases 6760 of 430284 (1.57%), peak 81 deg not quoted. The step is still visible.
At 40 mm (c0a79256): fold-backs PASS, resolution floor PASS at 8.77 mm = 2.19 cells, self-intersection PASS (0 exact, plane-straddle-only 216), creases 5986 of 428454 (1.40%), peak 75 deg not quoted. The step is gone and the design has changed with it: the seat-back junction's blend spreads across the seat's rear, pulling the seat's back edge in 5.1 mm (depth 455.2 -> 450.2 mm) and turning the side profile into one continuous curve from front edge to back instead of a seat meeting a back. The seat's FRONT edge is unchanged to the millimetre: the front surface's y position in 2 mm z bands from 425 to 470 mm is identical between the honest build and the 40 mm fade, so the loss is at the junction, not at the front edge.
There is no fade value where the step goes and the form holds, which is what a smoothstep on a gate field with no curvature control should be expected to do: one knob, trading joint against form.

## 1. Timber: the toolbox can do this chair
Every edge a small round, every joint a visible boolean (hard union, no fillet). Four legs 32 mm square tapering to 24 mm, stretchers 20 mm, flat seat 32 mm with a 6 mm round on the top edge and 3 mm underneath, seven vertical slats 20 x 12 mm, rear leg and raked post one member bent at seat height.
Measured: height 850.0 mm, width 460.9, rake 12.06 deg, dish 7.96 mm, seat 450.0. Creases are the cell's faceting, not the shape: 4.98% at a 3.0 mm cell against 7.20% at 4.0, and the two are not comparable with each other.
The whole chair is a boolean expression over rounded boxes. Nothing had to be worked around, and no tool was added.

## 2. Moulded: the toolbox can do the shell, not the joint
Seat and back are one shell: a single blended solid (fillet_union, seat-back radius 75 mm, leg radius 50 mm), then a two-sided wall of 12 mm as a band of the distance field, open at the feet. Legs flow into the seat with no joint line; the shell is one closed manifold.
It cannot make the seat-back cove disappear. The cove has to be gated, because ungated fillet_union flares outside both parts at the end of the crease curve (measured: 22 mm each side at r = 75 mm, width 505 mm against 460), and a gate cut on a plane leaves a step: a flat cut cove is a knife edge with a 90 deg crease, and it is visible in every view and in the side section at y 0.21 to 0.24.
The fade workaround replaces the plane cut with a smoothstep over the gate field. Its numbers improve monotonically with the fade: thinnest opposed pair 6.62 -> 7.54 -> 8.77 mm and creases 1.66% -> 1.57% -> 1.40% at fade 0, 12 and 40 mm. But the numbers improve while the form degrades: at 40 mm the fade is more than three times the wall, and it smooths the design rather than the joint. The workaround cannot remove the step without removing the seat's edge, so it is not a substitute for the primitive. It is a scene expression on an existing blend, not a toolbox primitive.

## The gap, in one sentence
The toolbox has no fade-gated fillet: a cove that must be gated to stop it flaring can only be cut flat, which leaves a visible step and a knife edge, and a scene-level fade can only remove that step by also removing the seat's own edge, so a moulded chair with no visible joint cannot be built from it yet.

## Dimensions, both chairs
| | timber (b6e65c5b) | moulded (b5d41330) |
|---|---|---|
| seat height | 450.0 mm | 450.0 mm (rim 452.5 in a window that catches the cove) |
| width | 460.9 mm | 461.8 mm |
| depth | 523.5 mm | 523.3 mm |
| height | 850.0 mm | 849.9 mm |
| dish | 7.96 mm | 8.0 mm by design, 10.4 in numbers.json whose rim window catches the cove |
| back rake | 12.06 deg | 11.97 deg |
| wall | 32 mm seat, 20 x 12 slats | 12 mm two-sided, 14 mm under the seat centre |
Cell sizes are stated with every number; numbers at different cells are never compared.

## Named gaps (all still open)
1. fillet_union flares and bumps where a part ends inside another, or at the end of a crease curve: 22 mm each side at r = 75 mm. A gate is needed, and there is no gated fillet.
2. shell_offset and thin_shell take a scalar only. The wall as a function of position works as a field expression, and a two-sided wall carries at most (t - core)/2 of the local thickness; that budget is now a refusal (offset1.wall_budget) with both numbers.
3. A field offset is a distance only where |grad| = 1, so a wall declared as a field offset is not the declared thickness under blends. The re-distanced field fixes it (coves went 4.4 and 4.6 mm to 12.02 and 12.06 median).
4. No fade-gated fillet: the gap above. Merged with the 90 deg leg-seat edge, which is the same fault seen at the leg.
5. mesh_extract is one dense grid, so a fine cell over the whole chair is out of reach. The seat rear corner and the leg foot can only be verified at a local 1 mm cell, where they read 11.25 and 11.00 mm minimum with medians of 12.00 and 12.28.

## Toolbox findings from this exam
- **Fixed tonight:** mesh_extract produced zero-area faces and 180 deg edges whenever a declared offset was an exact multiple of the cell (the isosurface lands on grid nodes). Pinned in core/test_cellalign.py; the chair's own patch went from 2712 degenerate faces and 4 non-manifold edges to zero, with no extra triangles.
- **New rule:** exact coincidence between a declared number and the grid is a degenerate configuration. offset1.cell_coincidence warns with both numbers at the point of declaration.
- **New rule:** a two-sided wall must satisfy wall <= (t - core)/2, checked before the field is built.

## Not done
- The striping on the moulded back panel is unresolved: the redistance and point-splat aliasing are ruled out, a flat plate through the same path is clean, and the period measurement (11.6 px at h=4 against 4.1 px at h=3) is too weak to be a result.
- Section loops are not yet labelled with what produced them and their areas.
- The moulded chair has renders at one cell (h=4.0) only; the timber sheet has two cells.
