# LOG — inspection artifacts (tools/studio_inspect)

## What this is

The deliverable side of a benchmark: a GLB with one node per region plus `provenance.json`
becomes three artifacts that all carry the same build identity — the five-view clay sheet,
the geometry inspection sheet, and one self-contained offline HTML viewer. One general tool,
no per-model code: `python3 tools/studio_inspect/run.py <provenance.json> <outdir>`.

It validates before it draws. Node names must equal region ids both ways; an unresolved
region must have NO node and must still belong to a part; `mesh_sha256` must match the file;
a closed gate may not carry unresolved regions. On any violation it prints the violations and
writes nothing.

## Proven on four self-built bodies (not scene models)

| body | tris | what it proves | gate |
|---|---|---|---|
| cube | 12 | one state, open gate | OPEN |
| cylinder | 384 | rule + assumed + unresolved proxy box | CLOSED, 2 refusals |
| block_hole | 512 | real through-hole, genus 1; an unresolved region with no location, listed not drawn | CLOSED, 1 refusal |
| shade | 768 | real cavity, all four states in one body, 5 mm wall, mesh volume 0.19189 m³ against 0.19203 analytic, manifold, 0 inconsistent edges | CLOSED, 1 refusal |

## What the inspection sheet carries

Wireframe; edge display with sharp/open/non-manifold counts; part boundaries by region and
part; cutaway; sections on all three mid planes with segment and loop counts and a facts
block (genus, enclosed cavities, boundary loops, open edges, and the note that a section only
shows an opening the mid plane crosses); connected components; dimensions front/side/top with
real scale bars; proportions table; required feature visibility as pixels per standard view
from an id-buffer render; provenance of every region. Every number is computed from the
shipped GLB, never typed.

## Two defects found while building it

1. The cutaway read as a hollow shell even on a solid body, because clipping leaves an open
   edge. Fixed with a stencil cap: back faces increment, front faces decrement, the plane is
   filled where the count is non-zero. A cut now reads solid at any slider position, and a
   wall reads as a band between two surfaces — which is what makes a wall thickness legible.
2. The section loop count was counting segment indices instead of node ids, so a wall read as
   99 loops instead of 1. The number was wrong in a way that looked plausible on a circle.

## Sample builders

`samples.py` builds cube/cylinder/block_hole; `shade.py` builds the shade stand-in;
`orient.py` welds a multi-region body, flood-fills orientation across the welded edges and
flips the minority — region seams share coordinates but not indices, so orientation cannot be
made consistent per region. The shade first came out with 192 inconsistent edges and a
volume of 1.14 m³ instead of 0.19; that is what the orienter fixes.

## Known limits

- GLB is stored y-up; the reader converts back to z-up.
- Standard views: front = camera on -y, side = +x, rear = +y, top = +z, three-quarter = +x/-y.
- The viewer needs a WebGL context with a stencil buffer (every current browser has one).
- A phone preview that does not run scripts shows the fallback text; Files then Safari works.
