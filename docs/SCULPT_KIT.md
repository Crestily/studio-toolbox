# The form kit: carve any shape until it matches numbers

The problem it solves: every shape so far was a formula whose numbers were guessed by eye, then
judged by looking at a small picture. This kit changes that in one move: the shape has a **target in
numbers**, a **stack of carving operations**, and a **measurement that closes the loop** so the
operations run until the target is met. It works on a cube, a sphere, a scan, or a head.

Four parts, each general and each usable on its own.

## 1. The target: curves, sections, landmarks, planes (data, not code)

A form target is a file of numbers. Nothing in it names a body part; the names are labels the
measurement uses.

- **profiles**: three silhouette polylines, front (x,z), side (y,z), top (x,y). What the outline
  must be seen from each side.
- **sections**: at each height, a closed cross-section: a superellipse (half width, half depth,
  squareness) or a polyline. A section table describes a body from head to foot.
- **landmarks**: named points with a tolerance: where a corner, a point or a centre must land.
- **planes**: flat facets: a normal, an offset and a region. Cheek planes, jaw planes, a flat back.

## 2. The base: field from the target (existing, extended)

A section table becomes a lofted field (`loft_sections`, now with a squareness per station, so one
body can be round at the chin and flat at the cheek). Planes intersect it (`facet_cut`). Landmarks
can add or remove volume through the brush stack below. The result is one distance field, so any
later operation is the same kind of operation.

## 3. The brush stack: every edit is a numbered, undoable op

An ordered list. Each op is a pure function of the field and its numbers, so the whole shape is
reproducible from the list, and undo is dropping the last item.

    op = {kind, region, amount, falloff, mirror, mask}

- **kind**: carve, add, inflate, flatten, crease, ridge, pinch, smooth, offset, open (remove
  thin bits), close (fill pits).
- **region**: sphere, capsule, box, half-space, a curve with a width, or the field of another part
  (so a socket can be carved exactly where an eye sits).
- **falloff**: smooth, linear, sharp, or a curve, measured from the region's own distance.
- **mirror**: none, or across x, y, z, so a left cheek is the right cheek.
- **mask**: a gate field that limits the op to part of the surface (a lid line, a jaw line).

The existing `brush`, `brush_path`, `crease`, `ridge`, `pinch`, `smooth_region`, `plane_press` are
the first members. The stack format is new: they become items in a list, not ad hoc calls.

## 4. The solver: carve until the numbers match

This is the part that was missing.

1. Measure the field: widths at set heights, depths, the position of each landmark, angles
   between three landmarks, the flatness of a plane's region. All from the field, no mesh, no eye.
2. Compare with the target; print the error per number.
3. Adjust the knobs that own each number (a section's half width owns the width at that height; a
   socket's depth owns the eye's recess; a plane's offset owns the facet's position). One
   proportional step per knob, clamped, so nothing jumps.
4. Repeat a fixed number of rounds, printing the error each round. Stop when every number is inside
   its tolerance, or when the rounds run out and the remaining errors are reported.

No gradients, no training: the knobs are few and each one owns a number, so a small coordinate
descent converges in a handful of rounds and stays explainable.

## 5. Cleanup: the shape stays usable

- **despike**: an open then close of the field at a small radius removes thin spikes and stray bits
  without moving the rest.
- **relax**: smoothing weighted by curvature, so a flat plane stays flat and a ridge stays a ridge.
- **keep_edges**: a gate that protects the regions marked as edges from both of the above.

## 6. The self-check: never judge by eye

One command renders front, 3/4 and side, draws the target's profiles and landmark points over the
render, prints the measured table and the error, and writes one image. If the numbers are out, the
image says where.

## The proof

Start from a plain cube, feed the target file for an anime head, run the solver, and show the cube
becoming the head: front, 3/4, side, plus the error table before and after. Same code, same target
format, would make any other head from its own numbers.

## Measured factors (scripts/calib_offset.py, scripts/calib_ops.py)
How far the surface actually moves when an op asks for a number. Probed at one station, before and
after, because a silhouette scan reports the widest point anywhere along the ray and cannot see a
local move.

| op | asked | moved | ratio |
|---|---|---|---|
| offset raise (axis y) | 3 mm | 3.5 mm | 1.18 |
| offset raise | 6 mm | 7.1 mm | 1.18 |
| offset raise | 12 mm | 13.1 mm | 1.09 |
| dome add | 4 mm | 8.1 mm | 2.02 |
| dome add | 8 mm | 15.1 mm | 1.89 |
| dome add | 12 mm | 23.2 mm | 1.93 |
| dome cut | 3, 6, 12 mm | 0 mm at the probe station | a cavity is a hole punch |
| dome cut (silhouette) | 5, 10, 20 mm | same silhouette at every amount | the amount is a depth, not a move |

- `offset` is the op to tune with. Its amount is multiplied by the field's gradient at the op centre,
  so a millimetre asked for is a millimetre moved to within about 20%, and it holds across 3, 6 and 12.
- A sink is limited by the wall it is in: 12 mm into the temple broke through and the probe found the
  far surface. `clay_pass` `floor` keeps a pass from cutting through; a bare op has no such guard.
- An op whose (y, z) station lies outside the silhouette has no surface to snap to and does nothing at
  all, silently. Place ops inside the shape.
