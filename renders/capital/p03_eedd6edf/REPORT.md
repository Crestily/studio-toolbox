VERDICT  capital p03 eedd6edf  |  h 5 mm: fold-backs FAIL (24 edges, same 4 chains as p02 at (+-0.42,+-0.42,0.519)), resolution floor FAIL (0.28 mm pair, same place), self-intersection PASS  |  h 8 mm: fold-backs FAIL (40 edges, other places), floor FAIL, self-intersection PASS  |  creases: scored. The 3.5 mm cell that passed in p02 was NOT run: meshing at 3.5 mm peaks near 2 GB, the box killed the process at about 1 GB (measured: 5 mm peaks at 1008 MB, 8 mm at 382 MB). Cell sizes for this pass are 5 and 8 mm.

Fold is the p02 volute-underside fault, cell dependent (faceting), recorded not chased. The abacus change added no fold: at 5 mm the fold list is identical to p02's.

ABACUS SECTION, three options tried in the order asked, plan outline at z 0.84 (picture: p03_eedd6edf_abacus_plan_options.png, outline of the third option is 100 points):
 A superellipse exponent below 1 (n = 0.7): concave sides, but it is a four-pointed star with its points on the axes (mid-side 0.508, diagonal reach 0.361 vs 0.743 for a square corner). Wrong orientation and no sag or corner control. Rejected.
 B squarish exponent (n = 4): rounded convex sides, diagonal reach 0.622. No corner radius argument, no concave. Rejected.
 C caller-supplied outline (sweep_field shape=, 100 points): works. Sides bowed in 42 mm at mid-face (mid-side 0.483 vs face 0.525; sag chosen 40 mm), corners clipped 35 mm (diagonal reach 0.716 vs 0.743). It is the general answer: the section vocabulary needs a caller-supplied r(theta), and the kernel already has it. Used in scenes/capital.py abacus().
Plan area 0.986 vs square 1.1025 (measured on the 2D slice). Abacus thickness 0.12 and height unchanged; sag and clip are chosen numbers, not measurements.

Numbers: h 5 mm 727,584 edges, concave > 25 deg 879 (0.121 %), convex 4,560, any 0.748 %. h 8 mm 282,816 edges, concave 1,608 (0.569 %), convex 4,934, any 2.31 %.
Sharpest concave crease: 54.5 deg at 5 mm, 111.5 at 8 mm: does not survive the second cell size, NOT quoted for this pass (p02's 54.5/59.7 pair is the only quotable pair). Chains at the abacus underside/volute top at z 0.77 are the largest non-fold chains (48.6 deg at 5 mm).
Volute numbers and reasons: unchanged from p02 (reach gap 2.4 mm, eye 0.19 chosen because the eye is what makes a volute read at distance, 1.5 turns because that reads as a spiral rather than a circle). Corner check: 242 mm between bell top (r 0.50) and abacus corner (0.742); the volute is 348 mm across.
