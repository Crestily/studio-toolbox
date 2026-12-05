# Eliminated for the bool1 placement-independence hole

One line per branch that has been TESTED AND KILLED, with the measurement that killed it. The point of this file is that no window
re-tests a dead branch. Everything here was measured on perm's operand (three solids, six orders, two steps) unless the line says
otherwise. The hole itself: 4 boundary edges, one closed loop, first bad edge near [-0.102379, 0.635522, 0.328416], perm and stack the
same failure at the same coordinates.

| Branch | Killed by |
| --- | --- |
| The refused piece is invalid geometry | It is valid: 2.357716305307e-06, coplanar to 4.3e-19/1.1e-18/0.0, inside its face to 4e-4 barycentric (6:10 AM). The refusal is purely topological. |
| The pair retriangulation, shape 1 (retriangulate the refused piece against the sliver along the quad's other diagonal) | perm 4 -> 814 boundary edges with it firing (7:20 AM), and structurally impossible: the clause matches the SAME directed edge, so the two triangles lie on the same side and overlap; every diagonal of that union resubmits one of the two pieces. 130 of 130 replacements contained a triangle wound against the refused piece's normal. |
| A coverage condition on the swap ("a replacement must cover what it removes") | 2 of 42 accepted swaps DO cover their residue above 0.99 (1.0000 and 0.9985), so "no residue is ever covered" is false; and the open edges sit one to a hundred residue-lengths from every swap site (min 0 to 4.6e-3, median 4.6e-3 to 1.4e-1), so a partly covered residue is not where the surface is missing (8:24 AM). |
| A second pass over the residues | An open edge inside a residue's own region: 0 in every order. The residues are not where the holes are (8:24 AM). |
| The overlap guard on the promoted piece, alone | It changes the counts (473 vetoes removed / 379 placements without it, 250 / 167 with it, 16 declined on overlap) and every order still ends with 3 to 18 open edges. No clean body (7:34 AM). |
| The rule reduces refusals | It does not: step 1 flat or slightly lower (13->12, 18->18, 12->12, 30->26, 33->30, 24->24), step 2 lower in three orders and HIGHER in two (110->116, 70->72). `_skipped` is 0 in every pass of both modes, so it was never the right population (8:24 AM). |
| The tiling change closes the holes | Changed-owner edges against the open-edge sets: 0 to 8 of them coincide, against 3 to 26 open edges per step, and one step has 69 changed edges with 3 open. The tiling changes where the surface is fine (8:26 AM). |
| The ladder chain's `open 0` for order (0,2,1) | Withdrawn: it came from the ladder chain before the guard existed. The raw chain with the guard reads 8 then 3 (7:36 AM). |
| "4 boundary edges" as the operand's figure | It is the ladder of order (0,1,2) and also of (1,0,2). Of six orders, two raise at step 1, three at step 2, one not at all (7:38 AM). |
| The edge-debt register as a FIX for the hole | Built (flag off) and measured 8:34 AM: edges still owed at pass exit are 0 to 8 per step against 3 to 18 open, and four steps owe NOTHING at exit while carrying 3 to 14 open edges. Face and open counts identical to the flag-off run in all twelve steps. The register is a verdict - it names the refusal that owes - and it moves no body. The re-proposal half was never missing: `bnd` is recomputed every round, so open edges are re-examined each round already. |
| Coverage of each residue by the final committed body | NOT EVIDENCE EITHER WAY: my instrument read 0 of 42 twice, including after loosening the plane tolerance to 1e-6 and widening the candidate radius twentyfold. `_bool_once` returns a body in a different frame from the pass coordinates (F1 instance 4), so the point test could not succeed. Withdrawn as an instrument fault (8:24 AM). |

Still standing, unmeasured: what the rule's benefit actually is. It improves all twelve open-edge numbers (7:36 AM table) and none of
the mechanisms above explains it.
