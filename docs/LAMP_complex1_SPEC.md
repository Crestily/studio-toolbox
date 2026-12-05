# Complex desk lamp: agreed description (before the clock). Base: origin/main 9a2b07e.
Every number says where it comes from. SPEC = given by main from the frozen lamp's record (the frozen artifact is lost, never pushed).
DESIGN = a choice made by the lamp lane because the repo and the record hold no value; main may overrule. REPO = read from code.

## Bodies (four rigid links, one closed manifold each, junction topology earned inside each)
base (disc + shoulder boss + bore + 2 stop lugs), arm1 + elbow hub (one solid), arm2 (+ head hub), shade-assembly (shade shell + collar, one solid).
Joints: j_base 90 - theta, 115 deg travel (SPEC); j_elbow 0..135 deg, 15 mm tubes (SPEC); j_head -30..90 deg (SPEC).
Fixed offsets: neck 0.020 m, rise 0.030 m, dof-0 (SPEC). Shade top plate radius 20 mm was the old overlap (SPEC); replaced by collar.

## Dimensions (mm)
tube diameter 15 (SPEC says "15 mm tubes"; diameter vs radius is an assumption: DIAMETER)
arm1 length 250, arm2 length 200 (DESIGN)
base disc R 80 x 12 thick; shoulder boss R 22 x 40 high; boss bore R 8 (tube R 7.5 + 0.5 clearance), depth 30 (DESIGN)
elbow hub: cylinder R 14, length 30, axis horizontal; bore R 8 (DESIGN)
stops: two lugs on the boss, 6 x 6 x 10, placed so travel is exactly 115 deg (DESIGN; angle SPEC)
collar: solid cylinder R 10, length 25 (DESIGN)
shade: cone shell, small end R 20, rim R 55, height 70, wall 3.0 (DESIGN). Collar axis tilted 35 deg to the shade axis so the
junction is an oblique SSI, not a coaxial one (DESIGN, forced by the order that the shade meets the arm at an angle).
Wall 3.0 rather than 1.5 because blend1 caps a blend at CAP_FRACTION 0.5 x measured feature size (REPO core/blend1.py) and
MIN_CELLS 3.5 x h (REPO): wall 3.0 -> cap 1.5 mm; h 0.3 -> min radius 1.05 mm. Planned blend r = 1.2 mm; refusal control r = 3.0 mm.

## Junction -> capability
a shade/collar oblique: ssi1.intersect -> trim1.trim loops -> trimbool1 path (caps 2, 3-trimmed)
b hub/boss bore + stops: bool1.subtract / union (cap 3, solids)
c collar-shade corner and lug-boss corner: blend1.blend (cap 5), radius vs measured feature size, refusal control
d shade wall: shell with fold refusal (cap 4, as the chair)
e shade profile: surf1.loft (cap 1)
f kinematic assembly + CCD: kinem1.Assembly, ccd/ccd_path (cap 6), negative control

## Gate (all in ONE run; interval ends at the run that ends green, earlier reds reported)
G1 Completeness Gate verdict not CLOSED and inventory {bore, stops, collar, blend} present
G2 each link: 0 boundary, 0 non-manifold, 1 component; planted open body seen to fail
G3 bore volume within tolerance of analytic
G4 all-vertex clearance > 0 over the pose grid incl. elbow 135, base -15 + head -90, downward; planted: arm2 tube +1 mm goes negative
G5 blend refusal fires at r = 3.0 mm
G6 junction topology: no interpenetrating face pairs inside a link; trim edge set equals the SSI loop (not a resampling); planted overlap-only link fails
G7 boolean path named per call (default vs rim-solved)
G8 machine line + one known script timed
Open: provenance 104.750 vs 106.078195 (formula not in repo; cannot be re-derived, reported as open)

## Known engine risk, stated before building
Repo code shows the trimmed-surface boolean only closing for a height patch cut by a plane (scripts/trim1_cutbody.py, rim_plane_solver).
A general trimmed NURBS shell (shade vs collar) may have no closing route. If so that is the finding for capability 3, not a reason to fake the junction.
