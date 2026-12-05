# Toolbox request: a cylinder should not emit one quad strip per side face

## The fault

`bool1.cylinder` emits ONE QUAD STRIP PER SIDE FACE: two long thin triangles spanning the cylinder's full length. A
0.024 m diameter, 0.886 m long post is therefore 24 quads of 0.024 x 0.886 m, i.e. 48 triangles whose aspect ratio is
about 37:1.

## What it stresses downstream

- **Rasterising**: a 0.886 m triangle at 3115 px/m is a 2760 px box; with the bbox allocation fault this kills the
  process, and without that fault it still means every per-triangle spatial test covers the whole member.
- **Ray casting and inside tests**: a long thin triangle is the worst case for the slab test; `bool1.inside` and any
  ray query pay for the length of the member on every hit.
- **Any per-triangle operation** - plane cuts, proximity tests, section extraction - inherits the aspect ratio.

## The fix

Tessellate a cylinder so that no triangle spans more than a stated fraction of the member: split the side wall into
rings along the axis, with the ring spacing stated as a parameter (a fraction of the radius or of the length, and never
more than, say, four times the circumferential edge). Report the resulting aspect ratio in `check()` so a caller can see
it.

## Measured consequence in this build

The junction panels work around it by rebuilding each post as 24 rings before rendering, because the stock cylinder
cannot be rendered at panel scale at all. That is a workaround in a scene file, not a fix in the library, and every
future close-up will need the same workaround until the tessellation changes.
