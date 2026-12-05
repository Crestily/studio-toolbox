# LOG_trimbool1: capability 3, the boolean half as an instrument
Files: core/trimbool1.py, scenes/trimbool1_bodies.py. Run: python3 scenes/trimbool1_bodies.py, 3.6 s, 8 checks, 0 failed.
State it reads: out/ssi1_state.pkl (the saved two-hill saddle sweep), so the wrong loops are the engine's own, not hand-made.

WHY THIS FILE EXISTS: a trim refuses when its loop is wrong. A BOOLEAN cannot, because it is global over a shell, so a wrong loop on one operand can produce a body that is closed, manifold, chi-correct and still wrong. The question is therefore not "does it raise" but "what does the result CLAIM that the truth does not", and the answer has to be a number.

THE MISSED-LOOP CASE, MEASURED FIRST. The saddle row at c-saddle +0.01 is one the intersector REFUSES (levels disagree on the count): it would have said ONE closed loop where the truth is TWO. That refused answer is used anyway, as the trim loop of a shell:
  - the loop it offers is SELF-INTERSECTING in parameter space (it crosses between points 81 and 191). trim1 refuses it: kind self-intersecting. So the trim catches this before any boolean sees it.
  - a boolean that used the loop only as a MASK, bypassing the trim, still produces a body: CLOSED, MANIFOLD, 0 boundary edges, 0 non-manifold edges, 0 flipped edges, 2568 triangles.
  - its VOLUME BALANCE: in 13127.2 mm^3, out (the analytic field above the plane) 13127.0 mm^3, RESIDUE 0.13 mm^3 = 0.001 per cent.
  - the +0.05 row, measured the same way: loop self-intersecting, body closed and manifold, in 13037.2 out 13037.4, residue -0.3 mm^3 = -0.002 per cent.
THE FINDING: the volume balance is BLIND to this family. A body built from a wrong loop that the intersector refused balances to five figures against the truth. That is the case the parent predicted, and it is why the refusal has to live in the intersector and the trim rather than in the accounting.
WHAT DOES CATCH IT, both measured here:
  1. the trim's self-intersection test, before any body exists;
  2. the CLOSURE AUDIT over the TRIMMED boundary, not over the original faces: on the body that honours the trim the trimmed boundary sits a mean 0.50 mm from the body's own wall (cell 2.00 mm); on a body that IGNORED the trim the same audit gives a mean 32.36 mm, max 44.36 mm. An audit that only walks the original faces passes on both.

THE WORKING CASE: c = 10, two loops, two caps. Both bodies closed and manifold; volume in 3784.4 mm^3 against the analytic field 3785.2 mm^3, residue -0.81 mm^3 (-0.021 per cent); closure audit a mean 0.55 mm each. Volume alone cannot tell the working case from the missed-loop case: 0.021 per cent against 0.001 per cent, both "balanced".

TWO CLOCKS, separate and never added: T0 build 0.99 s (meshes + loop integrals), validation 0.38 s (topology, closure audit, truth grid). T1 build 0.38 s, validation 0.10 s.

HONEST SCOPE: the accounting above is cap-against-analytic-field, applied to the bodies a wrong loop produces. It is the instrument a boolean will be judged by, NOT a boolean: no union or difference between two trimmed shells exists yet, so the in/out/residue of a real boolean result is not measured. The mesh is a staircase, so its own volume carries an O(cell) bias (43.6 mm^3 on 3784, 1.2 per cent at m=60); the quoted volumes come from the loop integral, and the mesh is what the topology checks and the closure audit run on.
NOT DONE: union and difference where an operand is a trimmed patch; split of a trimmed patch by a second loop; the closure audit over a shell of several trimmed patches rather than one cap.

## T2, a REAL boolean with a trimmed-patch operand: BLOCKED, by name
The working cap body (trimmed boundary as the body's top face) was rebuilt a second way, cap_mesh_exact, so the trimmed boundary is mesh edges rather than a staircase: ear-clipped cap, a wall dropping every loop edge to the base plane, the same triangulation as the base. Then bool1.subtract against a box that cuts a corner of it.
bool1 REFUSED THE OPERAND: "operand A is not a valid solid: 68 non-manifold edges (>2 faces share an edge); 136 edges with inconsistent winding (some faces are flipped relative to neighbours); 69 debris component(s) that cannot be a solid (2 faces, volume 6.66e-16 at [10.65, 2.74, 10.0] ...)". The face count is right (280 faces where 280 are needed for the loop), so the defect is the triangulation, not the count: the ear-clipped cap and its base are not consistently oriented, and the signed volume comes out 0.0 mm^3, which is also why the orientation auto-flip did not fire.
SO: there is NO boolean result with a trimmed-patch operand to measure yet, and the residue of a real boolean is unmeasured. What exists is the instrument (T0/T1 above) that will judge it, plus this refusal with its counts.
NEXT, in order: (1) fix cap_mesh_exact so the operand is a valid solid (consistent orientation, no debris, non-zero signed volume) and prove it with bool1.check before any boolean runs; (2) then the subtraction, with the trimmed-boundary closure audit over the result, samples cut away by B excluded and the rest required to be within 2 cells; (3) then the same subtraction on a body built from the WRONG loop, to see whether a boolean that balances on a good operand still balances when the trim under it is wrong.
