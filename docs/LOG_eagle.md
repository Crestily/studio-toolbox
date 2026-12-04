# Eagle: a bird from the general engines, and what it found (Dec 4 2026)

Scene `scenes/eagle.py` (+ `eagle_render.py`, `eagle_probe.py`, `eagle_fan.py`, `eagle_blade.py`, `eagle_claw.py`,
`eagle_section_demo.py`, `eagle_feathers.py`). skin1 only, no engine edits, no object tool. Proportions are a male
golden eagle from published standard measurements (Birds of the World appendix, male means; Wikipedia size section):
body 0.78 m bill to tail, tail 0.326, exposed culmen 0.041, tarsus 0.111, middle toe 0.0605, hallux claw 0.048,
half span 1.01, wing skeleton humerus 0.17 / forearm 0.22 / hand 0.11.

## The result: the feet pass, and that is the answer to the exam

Four toes leave one tarsus at four different angles, each with a claw, and there is no seam and no pinch at any of
them. Same skeleton, same fillet union, same section vocabulary, no new code, correct at the first attempt.
So the wing's failure is not a joint failure and not a crease failure: **it is the vocabulary failing at sections
and the representation failing at thin blades.** The hardest joint set in the bird is the one that worked.

Measured on the body pass (h = 3.5 mm): neck root on the trunk, sharpest concave 14.1 deg, no edge over 60 deg;
thigh root on the trunk, p99 13.7 deg, max 53.5 deg, no edge over 60 deg. Section area down the body, u = 0.25 to
0.85: 0.02306 / 0.02370 / 0.02313 / 0.02311 / 0.02366 / 0.02359 / 0.02158 - constant to within 3% over two thirds
of the body, a tube with a taper at each end. No chest, no waist, no hindquarters, for the reason in the section
finding below.

## The blade table: a stiff vane on its own, 0.36 m long, 48 mm wide (scenes/eagle_blade.py)

| vane thickness | 3.5 mm cell | 1.5 mm cell | 0.6 mm cell |
| --- | --- | --- | --- |
| 1.2 mm (a real primary) | 462 verts (0.34 cells across) | 7,268 (0.80) | 74,951 (2.00) |
| 4.0 mm | 1,466 (1.14) | 13,673 (2.67) | 93,656 (6.67) |
| 8.0 mm | 2,566 (2.29) | 15,781 (5.33) | 100,499 (13.33) |

At the body's own cell a real vane is a third of a cell thick, so the two faces cannot be separated and it comes
out a jagged sliver. Holding it needs a 0.6 mm cell: 5.8x finer in each dimension, about 34x the triangles for the
body alone (extrapolated from 33k at 3.5 mm), before 20 blades per wing. And a union of solids cannot
self-intersect, so overlapping feathers, a folded wing on the body, and a feather crossing the tail are impossible
in one field at any resolution. skin1's own docstring says this.

## The claw table: thinness and pointedness are two different limits (scenes/eagle_claw.py)

POINTEDNESS - one claw bone, root r 0.0090, 40 mm path, round cap. Half-width of the mesh 1 mm behind the tip:

| cell | tip radius asked | verts | surface past the last control point | half-width @1 mm | verdict |
| --- | --- | --- | --- | --- | --- |
| 4 mm | 1.5 mm | 148 | 0.0419 | 1.2 mm | holds |
| 4 mm | 0.5 mm | 136 | 0.0361 | **3.0 mm** | blunt |
| 2 mm | 1.5 mm | 586 | 0.0459 | 1.4 mm | holds |
| 2 mm | 0.5 mm | 532 | 0.0402 | 2.1 mm | marginal |
| 1 mm | 0.5 mm | 2,230 | 0.0468 | 0.3 mm | holds |

The cap depth is min(w,h), so the smallest tip is a hemisphere of that radius, and below about half a cell the
mesh fattens the tip instead of sharpening it: at a 4 mm cell, asking for 0.5 mm gives a 3.0 mm tip where asking
for 1.5 mm gives 1.2 mm. **Over-tapering below the cell makes a claw blunter.** A claw, thorn, beak tip, needle and
hair all sit in this column and the toolbox has no answer in it today: nothing produces a point, only a smaller
sphere.

THINNESS - a straight taper, root radius varied at each cell: r 1.2 mm (2.4 cells across) gives 192 verts at a
1 mm cell and **0 verts** at 2 mm and 4 mm; r 3.0 mm survives everywhere. A shape needs about 1.2 cells across to
exist at all.

## The inverted cut operator: the skinning layer has never been able to subtract

`Network.field`, the groove/cut path:

    t = clip(0.5 + 0.5*(v + d)/k) ;  d = d + (-v - d)*t + k*t*(1 - t)

t = 1 is the fully-cut branch, and far from the cutter v is large positive, so t = 1 there. The operator deletes
everything EXCEPT the region you asked to cut. Measured on one bone, one 12 mm cutter: a point inside the cutter
(cutter distance -0.010, body -0.002) is unchanged at -0.002; a point 0.09 m away (cutter +0.028, body +0.040,
outside the body) becomes -0.028, solid. On the eagle, adding one 11 mm eye socket collapsed a 35,778-vertex mesh
to 188. Dead code today (groove defaults to 0 everywhere), so nothing in the repo is affected - but it means the
toolbox has been additive-only by accident, and every head built on skin1 has the same hole in its vocabulary: no
socket, nostril, mouth line or ear cup.

## Local edits: the geometry passes, the correspondence fails

Two edits, one number changed each time, same h = 3.5 mm.

| edit | bbox corner moved | untouched vertices moving | p50 | p99 | max |
| --- | --- | --- | --- | --- | --- |
| beak 10% longer | max corner | 0 | 0.00000 m | 0.00000 | 0.00000 |
| tail 5% longer | min corner | 86.9% of head+torso | 0.40 cell | 0.68 cell | 0.86 cell |

The surface-nets lattice is anchored to the field's min corner, so an edit that moves it re-lattices the whole
model. The criterion is not "does the geometry move" (it does not) but **can anything be attached to the surface
and survive an edit** - a feather root, a groom, a marking. It cannot, and the cause is fixable: anchor the lattice
to a fixed origin or to a per-bone frame. This is a defect, not a limitation.

## One finding, four instances: the section vocabulary is too poor for any real form

The section is (w, h, n, dx, dy) and n is symmetric, so no section can have a defining feature on one side only.
Instances: (1) the eagle's keeled breast against a rounded back; (2) the beak's one-sided cutting edge (faked with
n = 1.35, which puts a ridge on the culmen too); (3) the feather vane's thick rachis with thin webs; (4) the
horse's sternum keel and spine, which is why its section area rises and falls in one hump with no chest, no waist
and no hindquarters - found independently by the form validator the same day.

The capability is not missing from the toolbox, only from the skinning layer. `core41.sweep_field` takes
`shape=(m,2)` and `core41.section_polygon(radius_fn, m)` builds it from an angular radius function. Measured at one
station, w = 0.100 h = 0.070: superellipse n = 1.83 gives r 0.100 at the top and 0.100 at the bottom, area 0.02119;
a keel outline gives r 0.130 at the bottom against 0.100 at the top, area 0.02424, and the field puts the surface
0.030 m lower below the axis than above; an edge outline gives r max/r min = 3.17 at one angle. `skin1.Bone`
forwards only `cap` and drops `shape`, `cap_depth` and `roll` - `Bone(shape=...)` raises TypeError. One fixed
outline per bone is the remaining limit: a keel strong at the chest and gone at the neck can only be scaled, not
morphed, which is what keys along the length fix.

## The wing: the chain generalises, the fan does not

Humerus 0.17, forearm 0.22, hand 0.11 as three bones with fillet joints, spread and folded 148 deg at the elbow and
120 deg at the wrist: both poses build and hold, no pinch, the crook keeps its mass. The fan does not: what the
engine produces is the arm, a 2 cm tube where the real wing has a 0.59 m chord. The surface is 96% feathers, so no
amount of skinning work makes a wing.

Where the toolbox does have an answer: `hybrid1` (thick as a field, thin as mesh sweeps, one merged mesh with owner
ids) plus `nest1` (layered thin sheets, exact crossing test, stack capacity and offsets). That split is right for
feathers, which are separate objects. What is missing is the general capability that **places a row of blades along
a moving bone chain**: nest1 takes placements from the caller, and `branch1.sites` binds attachments to a grown
graph, not to a skeleton. That is a wing, a fish fin, a frond and a fan.

fiber1 can only coat: per-point length, width and density, round strands with one normal, no per-object
parameters, no order between strands. Ten strands at 50 mm width come out as 100 points at 0.045 m spacing - a row
of overlapping discs, because a strand's width IS its splat diameter. Ten thin sweeps of the same row come out as
ten sheets (5,060 verts). `renders/eagle/feather_cmp2.png`.

## What is not done

- The trunk and beak sections are not rebuilt through `shape=`: the Bone change and the cut fix have to land first.
- The nest1 panel (the same ten blades placed by a caller law, ordered and cleared) is not built.
- No scorer was run, on instruction.
