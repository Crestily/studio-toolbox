# Toolbox request: clip each triangle's bounding box to the image bounds before allocating

## The fault

`formcheck1.rasterise` allocates per-triangle work by the triangle's PROJECTED BOUNDING BOX. A triangle that extends
far outside the frame therefore asks for memory proportional to its projected extent, not to the pixels it actually
covers inside the image.

Measured case: a post emitted as a single 0.024 x 0.886 m triangle pair (see the cylinder request), rendered at
3115 px/m, projects to a 75 x 2760 px box. The rasteriser takes the next power of two (4096) and allocates a
4096 x 4096 grid for that one triangle - 16.7 M cells per array - and the process is killed on a 2 GB box. It died at
cell 900, 1100, 1200 and 1400 before the cause was found.

## The fix

Clip `x0, y0, x1, y1` to `[0, S)` before computing `w = 1 << ceil(log2(max(x1-x0, y1-y0)+1))`, and skip the triangle
when the clipped box is empty. Four comparisons. Cost then follows the pixels covered rather than the projected
extent, which is what a rasteriser is supposed to cost.

## Why it will bite anyone

Any close-up of a long thin member hits this: a handrail post, a baluster, a wire, a rod, a cable. It is not specific to
this build - it is what happens the first time anyone renders a detail at a scale where a member is tens of pixels
across and metres long.
