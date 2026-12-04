VERDICT  capital p01 df081ed5  |  fold-backs: FAIL (21 edges in 6 chains at h 5 mm, 20 in 6 at h 3.5 mm)  |  resolution floor: FAIL at both h (0.439 mm pair at 5 mm, 2.6 mm pair at 3.5 mm)  |  self-intersection: validator says FAIL, exact test says 0 crossings at both h (see below)  |  creases: scored, population below

Structure only: bell (0.90 -> 0.72 dia, z 0 to 0.78), abacus 1.05 sq x 0.12 (z 0.78 to 0.90, 4 mm edge round), four volutes (Archimedean spiral in the vertical diagonal plane, centre s 0.50 z 0.60, radius 0.17 -> 0.05 over 1.75 turns, tube radius 22 -> 12 mm), fillet union (bell/abacus 20 mm, volutes 12 mm). Scene: scenes/capital.py. Pass driver: scripts/capital_pass.py. Mesh files dropped from the repo (regenerate: python3 scripts/capital_pass.py 1 0.005 0.0035 after setting fillet_volute=0.012).

h 5 mm: 765,330 edges; concave > 25 deg: 1,413 (0.185 %), convex > 25: 4,620; "any > 25" 0.788 %.
h 3.5 mm: 1,560,954 edges; concave > 25: 1,167 (0.0748 %), convex > 25: 6,571; any 0.496 %.
Crease PEAK (non-fold concave): 120.1 deg at 5 mm, 67.8 deg at 3.5 mm. It does not survive the second cell size, so it is NOT quoted as a shape number.
Fold-back locations (both h): (+-0.28, +-0.28, 0.49) and (+-0.27, +-0.27, 0.656): the two places where the outer volute turn meets the bell cone, bottom and top of the contact.

Self-intersection: formcheck1 flags pairs whose vertices straddle each other's plane. Measured here with an exact segment-triangle test (scripts/exact_crossings.py): 13,430 flagged -> 0 real at 5 mm; 22,186 -> 0 at 3.5 mm. Same on a bare bell, a bare capsule-chain tube and the p00 mesh. The detector's FAIL is a candidate test, not a crossing.

Volute clearance (from the fields): tube centre line to bell surface minus tube radius = -19.8 mm (buried); volute reach 0.674 m on the diagonal vs abacus corner 0.742 m; tube top 0.792 m vs abacus underside 0.780 m (12 mm embedded).

Changes, each tied to a measurement:
 p00 (not kept): volutes hung from the abacus with a 60 mm air gap to the bell (section drawn: min gap > 0). Centre moved 0.56 -> 0.50 (gap -19.8 mm). Result: the floating is gone, fold-backs at the cone contact appeared where p00 at 5 mm had none.
 p00: form1.Mass 96-point polygon section vs kernel superellipse (n=2) section on the tube: the polygon section folded at the tube's underside at 5 mm (thinnest pair 4.35 mm), the superellipse did not at 5 mm; at 8 mm both failed (0.78 mm pair). So the polygon section costs a fold at one cell size; the superellipse is the default in capital.volute().
 p02 (h 5 mm only, formcheck, not kept as a pass): fillet_volute 12 -> 25 mm. Resolution floor FAIL -> PASS (0 pairs). Fold-backs 21 edges -> 4 edges in 2 chains at (0.284, 0.284, 0.483). Not resolved. Scene default is now 25 mm.

CAPABILITY GAPS (not worked around):
 1. A tube that meets a cone at a glancing angle produces a crotch whose two sheets are closer than a cell. Fillet radius shrinks it (21 -> 4 fold edges) but does not remove it. The toolbox has no way to declare a minimum feature size or a connection that grows the contact, and the mesher is not told where the junction is.
 2. Mass/form1 sections go through a 96-point polygon distance; on a tube it folds at one cell size and not another. A circle section should not need a polygon.
 3. mass1.tube is exact but has constant radius; a tapering swept tube exists only through sweep_field. No tapered capsule chain.
 4. No square-with-concave-sides or chamfered-corner section for the abacus short of a polygon outline; the real abacus has concave faces and clipped corners, not built because the brief says 1.05 square.
 5. formcheck self-intersection reports candidates as FAIL (above).
 6. Volutes are arranged by four hand-rotated spine controls; there is no general "repeat a Mass about an axis" for swept spines (layout1.radial places meshes, not fields).
Not yet measured: whether the abacus overhang over the bell reads correctly (overhang 0.15 m per side at the top: 1.05/2 - 0.36 = 0.165 m; bell top diameter 0.72 against abacus 1.05 = 0.686), the spiral law against any reference, left-right deviation, section area progression beyond the formcheck table. Renders in this folder were made before the render hold; no more were made after.
