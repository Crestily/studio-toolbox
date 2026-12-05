# Conformal pieces at the cut: the design, for approval before any code

## The measurement it answers

Chair lane's smallest well-formed pair (hub 480 faces, arm 1248 faces, both closed 0/0/0), union at the NOMINAL position:

| stage | faces | boundary edges |
|---|---|---|
| split output | 1857 | 5571 = 3 x 1857 - every edge appears once: a pure soup, no shared edges at all |
| after weld | 1797 | 251 (267 on another retry) |
| after t-junction repair | 1781 | **3** - the acceptance number |

And the decisive one: of the 251 open edges out of weld, **251 of 251 have a geometrically matching partner edge**, at a vertex
offset of median 0.00 tol and max 9.90 tol. The pieces meet in geometry. They do not meet in INDICES: the same point computed
twice, rounded differently, and the tail is far enough that no tolerance closes it without merging things that must stay apart.

Closure is not missing. It is discarded at the cut and then recovered by proximity, imperfectly. The repair stage is load-bearing
because the split threw the adjacency away.

**Target: 0 boundary edges at the nominal position, or a count that explains itself. Baseline replaced: 5571 = 3 x 1857.**

### The 251 is not a score, and 251 of 251 matched is not success

Main's question, and the answer the design has to give in numbers: with the crossing computed once and shared, those 251 open
edges SHOULD NOT EXIST. Both sides of a cut reference the same vertex index, so there is nothing left to match by proximity. The
pair-matching instrument therefore does not report a score under this design, it reports a residue, and the criterion is **0 of 0**:

| instrument | today | criterion | what a non-zero value means |
|---|---|---|---|
| boundary edges out of split | 5571 = 3 x 1857 | **0** | a cut point was computed twice: the soup is still there |
| boundary edges out of weld | 251 (267 on a retry) | **0** | the operands' own coincidences, not the cut's, if the split is 0 |
| open edges with a matching partner | 251 of 251 | **0 of 0** | a piece lost its shared edge; "all matched" is the defect |
| boundary edges out of t-junction repair | 3 | **0** | the repair found work to do, which means a shared vertex was dropped |
| faces dropped by the degen filter that carried a shared edge | not measured | **0** | the one way this change can make closure worse |

"251 of 251 matched" is the current state reported as an achievement. Under a shared vertex table it is the same statement as
"251 vertices were computed twice and then found again by proximity", which is exactly the defect. The number to watch fall is
251, and it has to fall to zero without any stage matching anything: pair-matching stays in the suite as the regression detector
that must read 0, not as the fix that closes the last edges.

## The contract, adopted from the kernel lane rather than invented here

`core/cutconform1.py` already builds this idea for a surface cut by a parameter line, and it names the trap in its own words:
"two triangles sharing an edge can compute the same crossing to different floats, which is exactly the trap a coordinate key
walks into". Its contract, stated by main at 9:04: the boundary edge set along the shared curve is identical on both sides - the
same vertex sequence in the same order, neither side introducing a vertex between two shared ones nor dropping one. It RAISES
if the two sides' seam edge sets differ.

**This design adopts that contract whole**: crossings keyed by the EDGE they lie on, one shared vertex table per operation, and a
raise - not a plausible-looking return - when the two sides' seam edge sets differ.

What does NOT transfer, and why the boolean case needs its own implementation:
- cutconform1 cuts ONE surface's parameter domain with a LINE (a value on one axis). The boolean cuts TWO solids by their
  intersection CURVE, which is a space curve carried on two different surfaces at once, and the region is not a parameter domain
  of either.
- so the canonical key here is a pair of operands and an edge, not one surface and one axis: (owner operand, edge id, partner face
  id). The crossing is computed once in 3-D from that pair and then used by both sides - not computed twice, once per side, and
  then compared.
- the seam edge set to check is per (operand, partner) pair, and the check is the same one: the sequence of shared vertices along
  the cut on side A must equal side B's, in order.

## What changes in `_split_pieces`

1. The cut curve for a crossing pair is computed ONCE, in a canonical orientation (the lexicographically smaller
   (parentA, parentB) pair owns it) and emitted into ONE vertex table for the whole operation.
2. Cut vertices are keyed by IDENTITY - (owner, edge id, partner face id) - never by rounded coordinates.
3. Every piece references those shared indices. A piece boundary running along a cut therefore carries the same indices on both
   sides by construction, so the edge is closed before anything is welded.

What the pieces share, in one sentence: **the cut vertices, by identity, through one table per operation.**

## What happens to weld and the t-junction repair

- **weld**: code unchanged, role changed from recovery to hygiene. Its input is already closed along every cut, so it merges only
  the coincidences the OPERANDS carried. The number it is judged by: boundary edges out of weld on a closed input pair = 0
  (today 251).
- **t-junction repair**: load-bearing -> cleanup. Today it takes 267 to 3 and stalls. With shared cuts, a cut point that lands in
  a neighbour's edge interior splits that neighbour at the same shared vertex, so the t-junction it exists for is removed by
  construction. Expected residue 0; if not, the count names the cuts still computed twice.
- **degen-filter**: today it ADDS 5-10 boundary edges (251 -> 267) by dropping faces. With shared cuts a degenerate piece is a
  zero-area piece, not a duplicated-vertex one, so the filter's job shrinks - and it must be forbidden from dropping a face that
  carries a shared edge, because the survivor's edge would be left open. This is the one place the change can make things worse.

## How we know it worked on the chair and not only on perm

1. **hub + arm at the nominal position: 3 boundary edges -> 0.** The number the item is judged by.
2. **split output: 5571 open edges on 1857 faces -> 0.** The structural one: the soup is gone, not hidden by a later stage.
3. **The four arm rotations the chair lane refused 1-3 times each union at the nominal position with 0 boundary edges**, no
   operand shift anywhere in the test - a 0.07 mm shift measures proximity to failure, not a fix.
Then: the four known-red tests unchanged, the pinned set green, and the coplanar case still refusing (separate item, open until a
coplanar union SUCCEEDS).

## Cost and risk

- The shared table is one dict per operation keyed by identity: O(cut points), not O(pairs).
- Coplanar pairs contribute an AREA of cut curves, not a line, and that is where MAX_PIECES_PER_FACE needs a real answer instead
  of a ceiling. Out of scope here, but the design must not make it worse.
- Risk to check before writing code: anything assuming a piece's vertices are private to it - the splitter's per-face tag side
  channel, and the degen filter's drop.
