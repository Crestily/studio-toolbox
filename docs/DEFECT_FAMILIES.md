# Defect families

Shared, cross-lane. A family entry states the mechanism in general terms; each lane lists its own instances under it with the
commit where it was fixed. No lane owns a family entry and no lane gets to quote it as "their" defect.

---

## F1. An identifier used after the thing it indexes has been rebuilt

An index, offset, key or position is produced against one array (or ring, or record set), the array is then rebuilt, reduced,
filtered or reordered, and the identifier is used against the new array as if nothing had moved. The failure is silent
whenever the stale identifier still lands inside the new array: nothing raises, a value is read from the wrong element, and
every local check on the result can pass. It is not an off-by-one and not a bounds bug - the numbers are all in range and all
plausible.

The general test: for every identifier that crosses a rebuild, say which array it is an index INTO, and check that the two
arrays have the same length and the same order. If the answer is "it was built from the same polygon", check whether the
polygon was reduced in between.

### Instances, boolean lane
1. An id resolved outside the array the record was written from. b1c5b39, correcting the 5:15 AM dupe table: face ids taken from a
   pass record were looked up in the INPUT vertex array Vm instead of the array the pass wrote them from, and every area in that table
   was wrong by up to a factor of 11300 (5:20 AM entry in docs/LOG_bool1.md).
2. Coordinates read as ids (a position passed where an index was expected). 5ba4990, the coverage guard passing `V[face]` where the
   function takes an id triple; it crashed the pipeline with `ValueError: The truth value of an array with more than one element is
   ambiguous` (5:35 AM entry).
3. A face index surviving a rebuild of the face list. OPEN, no commit: face (2836, 2453, 849) reads as fully covered by one instrument
   and as uncovered by another, because the same id triple exists in more than one pass's vertex array and the two readings resolve it
   in different ones. Stated as an open hole in docs/LOG_bool1.md (5:45 AM entry); not resolved tonight.

4. A COORDINATE identity held in the wrong frame: `_bool_once` translates the body to a canonical origin, so a point that is
   [-0.102379, 0.635522, 0.328416] in world coordinates is a different triple inside every stage output, and testing stage outputs
   against the world coordinates finds nothing at all - which is what my first two stage instruments reported (124 and 60 stage
   outputs, zero hits). The edge was found only after carrying the identity as `point - origin` per call. Same family as the
   others: an identifier that crosses a rebuild, here a rebuild of the frame. 6bd823a (the commit that named the stage), 5:56 AM
   entry in docs/LOG_bool1.md.

### Instances, trim/boolean-surface lane
4. `trimbool1.patch_tri` keyed its collinear-boundary-sample table by ORIGINAL loop indices, while ear-clipping returns
   POSITIONS in the reduced ring. The lookup almost never matched, the samples between reduced vertices were dropped, and a
   seam that is straight in parameter space but curved in 3D became a straight chord. Both halves of a two-patch shell dropped
   it the same way, so neither half looked wrong on its own. Fixed eccedb7 (local 4367bda), pinned by core/test_patch_tri.py.

---

## F2. A test body whose error can cancel is not a test body

A convergence table is only a measurement if the body's error cannot cancel between its own terms. If the discretisation
error on one part of the body is equal and opposite to the error on another, the total can sit still to nine digits while
the mesh underneath is refining normally - which reads as "the refinement does nothing" and sends the next hour into the
refinement instead of the body.

Test: break the symmetry before believing the table. One extra term in the surface (0.25 x^2 was enough here) either moves
the number or it does not, and both answers are cheap.

Instances:
1. trim/boolean-surface lane, 2026-12-05: z = sin(pi x) sin(pi y) over the unit square gave identical integrals at refine
   levels 1 and 2 (0.400000000 both). The four spoke midpoints read 0.65 / 0.55 / 0.55 / 0.65 against the level-1 pyramid's
   0.60 at all four, equal and opposite on equal areas. Adding 0.25 x^2 broke the antisymmetry and level 2 moved to
   0.424739583. Fixed nothing - the body was replaced, not the code. commit d7b9283.
