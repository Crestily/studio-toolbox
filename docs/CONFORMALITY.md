# THE CONFORMALITY CONSTRAINT: one structural cause, three instances

Written 2026-12-05 8:48 AM at main's instruction, after the third instance was measured in the same night. Read this BEFORE
any local gap list. It does not license a fix; it says what the fixes have in common and what any new stage has to declare.

## The cause, in one sentence

WHEREVER TWO THINGS MEET IN THIS TOOLBOX, THE MEETING IS REPRESENTED BY SOMETHING COARSER THAN THE MEETING ITSELF: a shared
curve with a fixed sample list, a cut with no shared vertices, or a weld at a single vertex. The geometry is then not
non-conformal by accident; it is non-conformal because the only object that could carry the shared boundary does not exist.

## Instance 1 - patch_tri: a shared curve that cannot be subdivided from either side

`trimbool1.patch_tri` never subdivides a boundary edge. That is deliberate and documented in the function: "Boundary edges are
never touched, so the rim and any seam keep exactly the samples they were given - which is what two patches that must share a
curve need." The four-patch shell depends on it.

The cost is the rim band. The loop's samples fix the rim triangles' size while the interior refines, so at level 4 the rim band
carries triangles 0.0093 high against a patch median of 0.0579, and 26 of the 27 offset-inverted faces sit within two cells of
the boundary. The wall's fold law is t * theta > h, so a finer interior makes the wall fold SOONER at the rim, not later: the
onset at level 1 is 0.2 to 0.5 and at level 4 it is below 0.05. Decimating the loop helps (about 20 per cent at large t) and
cannot fix it, because the rim band's shape is set by ear clipping against an unsubdividable boundary.
Measured: `docs/LOG_bool1.md` 8:42 and 8:46, `scripts/shell_wall.py` RESULTS.

## Instance 2 - bool1 `_split_pieces`: a cut with no shared vertex set

The split stage emits pieces of A and B that were never given a shared vertex set. `_cleanup`'s input is therefore a triangle
soup whose seams are open by construction, and the t-junction repair is the only thing that closes them. Measured at the
pass's inbound boundary: 304 to 981 open half-edges on bodies of 849 to 3149 faces, 84 entries. The pass closes 88 to 99 per
cent of them, and the residue tracks WHICH WAY THE PASS EXITED (converged at most 9, non-converged 10 to 100) rather than the
geometry it was handed - the signature of a repair whose success depends on whether it was allowed to finish.
Measured: `docs/LOG_bool1.md` 8:37, `docs/DEFECT_bool1_hole.md`.

## Instance 3 - the mesher: two sheets welded at a single vertex

Two surface patches that come within a cell of each other are closed by marching cubes at isolated vertices. Each of the
eagle's four bowtie vertices has exactly two fans, and the two patches are 1.40, 11.12, 12.62 and 15.10 mm apart everywhere
else - 0.11 cells at the worst and 0.9 to 1.2 cells at the others. The earlier carrier pinch is the same fault: the carrier's
sheet sits 6.3 mm (0.48 cells) under the rump's skin along a 64 mm line, and the field merges it at isolated vertices, which
makes chi odd. The pin `core/test_fanbowtie1.py` is red on the four, on purpose.
Measured: `LOG_eagle.md` 08:26, "What meets at the four vertices".

## What the three have in common, and what they do not

They are not one bug. They are one missing OBJECT. In each case the thing that should carry the meeting - a seam, a cut edge
set, a curve of intersection - is replaced by a sample list owned by one side, or by nothing at all, and the downstream stage
then has to manufacture conformity it was never given. Every such stage is a heuristic, and every heuristic's failure looks
like a local defect where it surfaces rather than where it was made. That is why three lanes measured three different
symptoms for nineteen hours.

## The rule for any new stage

A stage that makes two surfaces meet must declare the shared representation it produces, and that representation must be
refinable on BOTH sides at once and must be a function of the cell, not of whichever patch happens to own it. Concretely:

1. A shared curve is an object with its own parameterisation that both patches sample at the current cell size, not a fixed
   list of points that one patch hands to the other.
2. A cut emits, for both operands, the SAME edge set along the intersection curve, so the pieces are conformal before any
   repair sees them.
3. Two surfaces that come within a cell are either joined along a curve or kept a full cell apart. Welding them at a vertex is
   never a valid outcome, and `check()` cannot see it.

## What this note is not

It is not a licence to build the seam object, the conformal cut, or the offset-at-the-rim variant tonight, and none of them is
started. It is the reason the three local gaps below it will keep reappearing in new forms until one of them is built, and it
is the thing to read before deciding which one.
