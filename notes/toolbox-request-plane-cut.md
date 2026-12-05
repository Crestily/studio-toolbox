# Toolbox request: cut a mesh with a plane, and cap the cut

## What is missing

There is no operation in the library that cuts a mesh at a plane. The only option is a per-triangle keep/drop test
(keep the triangles whose centroid lies on one side). That is not a cut: it leaves a ragged, perforated boundary, and
it cannot produce a section face.

A plane cut should return: the triangles on the kept side, cut AT the plane with new vertices created on the crossing
edges, plus a CAP over the section boundary so the cut reads as a solid face. The output is a section face, not a hole.
The cap is the part that makes it a section rather than a cutaway, and it is the part a reader needs.

## Three instances from one build, each needing something the keep/drop test cannot do

1. **A tread plate whose cap fan and side faces run to 1.17 m.** A per-triangle test chops those all-or-nothing, so the
   tread around the post disappears and the post's foot is left standing against background. Needs: triangles cut at
   the plane with new vertices, so a 1.17 m triangle contributes its small in-frame piece instead of vanishing.

2. **A rail tube whose wall alternates front and back facing.** Here the survivors are a field of thin alternating
   triangles with gaps between them: at 3115 px/m the cut edge reads as white hatching on grey, and a reader cannot
   tell a wall from a hatch pattern from a rendering fault. Needs: the same cut, plus a cap so the section face is
   solid and shaded as a face rather than left open.

3. **The general case.** Any mesh cut by a plane must come back with a CLOSED section boundary - a closed loop of
   edges in the plane, with the same edge count as the true cross-section - so a caller can verify the cut the way it
   verifies a solid. A set of survivors has no boundary to check.

## Why it matters beyond pictures

The same operation is what a measured section needs: a section through a junction is how a contact between two solids
that is invisible from outside gets shown. An opaque rail cannot show a post that ends inside it, so the section is the
only instrument that shows the contact as geometry rather than as a number.
