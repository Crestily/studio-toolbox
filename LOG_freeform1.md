# LOG_freeform1: capability 1, freeform surfaces with measured continuity
Code commit 2505107 (tree clean when run; out/ is the run's own output). Files: core/freeform1.py, scenes/freeform1_seat.py. No shared file edited.
Run: python3 scenes/freeform1_seat.py -> CHECKS EXECUTED 24, FAILED 0, build+all checks 1.5 s.
METHOD (keep): an asymmetric answer to a symmetric question is a defect detector. The instrument is run (A,B) and (B,A); the opposed-normal and reversed-u neighbours must read 180 deg and a 440 mm gap, never be flipped silently.
FOUND BY THE FIRST RUN: (1) the angle used arccos and floored at 1.2e-6 deg on a perfect join; atan2 of |nxn| and n.n gives 1e-14. (2) My Coons fit check measured nearest-point against a 1 mm dense grid and blamed the fit for 0.6 mm; with uniform parameters the same fit is 1.1e-3 mm. (3) One of my own thresholds (k1 spread) was wrong for the intent; changed to "some principal curvature varies", reported in the run output.
NOT DONE: variable-scale G1/G2 (alpha(u)), different u-parameterisation across a join, multi-patch vertex continuity, a fairness measure (the back join is G2 and has k1 up to ~99 /m, radius ~10 mm: continuous is not smooth).
