# OPEN DEFECT: placement-independence hole in bool1 (perm and stack)

Status: OPEN, attributed, bounded. Written 2026-12-05 8:35 AM to close the lane's work on it rather than continue chasing it. Read
`docs/ELIMINATED_bool1_hole.md` first: eleven branches have been tested and killed, and re-testing any of them is wasted work.

## This defect is one instance of a structural cause

Read `docs/CONFORMALITY.md` first: the split stage emitting pieces with no shared vertex set is one of three measured
instances of a boundary that is not shared conformally between the things that meet there.

## Symptom

`core/test_bool1_perm.py` and `core/test_bool1_stack.py` both end in `OutputError`: "0 non-manifold edges, 0 edges with inconsistent
winding, 4 boundary edges (holes). First bad edge near [-0.10237898310230943, 0.6355217260015997, 0.3284160564252243]". The 4 edges are
one closed loop of perimeter 2.379928e-02, boundary on A's surface to 1e-17. perm and stack are the SAME failure at the same
coordinates, so this is one defect and not two. The engine refuses to hand back a holed body: the safety property holds.

The per-order population, which the error text does not state: of six orders, two raise at step 1, three at step 2, one not at all
(`test_bool1_perm.py` now prints every order - F5). "4 boundary edges" is the ladder of orders (0,1,2) and (1,0,2), NOT the operand's
figure.

## What is established

1. The refused replacement piece is geometrically valid: area 2.357716305307e-06, coplanar to its face to 4.3e-19/1.1e-18/0.0, inside it
   at barycentric 4e-4. The refusal is purely topological.
2. What vetoes it is a matched piece of area 1.083452234792e-09, about 2000x smaller, whose height above the single shared directed edge
   (387, 380) is of order 2e-7 against a weld tolerance of 1.433e-06.
3. The clause refuses ADJACENCY (a shared directed edge), not duplication, despite its name.
4. **THE HOLE IS INHERITED.** Bucketed per pass at exit, every open edge's mechanism is: inherited 8/8, 3/3, 3/3, 14/16, 8/8, 12/14,
   13/13, 11/11, 12/14 across the ten steps that have open edges; refusals contribute ZERO to the final pass of every step. The open
   edges the t-junction pass reports were already open in the body it was handed.
5. The t-junction rules act on that inherited set (the residue rule moves all twelve open-edge numbers) but do not create it.

## Where the hole is made - MEASURED at 8:37 AM, and it is not one stage

The stage-boundary bisection ran: 84 `_cleanup` entries on the perm operand, boundary edges counted on the way IN (after the weld,
after the pre-repair degenerate filter) and on the way OUT (the pass's own exit and its two post-repair filters). It found no stage
that turns a closed body into an open one, because NO STAGE UPSTREAM OF THE T-JUNCTION PASS EVER HAS A CLOSED BODY.

Bodies arrive with 304 to 981 open half-edges on 849 to 3149 faces. The pass closes 88 to 99 per cent of them: 970 to 7, 961 to 9,
960 to 8, 829 to 10, 816 to 18, 830 to 7. `_cleanup`'s input is a triangle soup of independently split pieces of A and B, welded at
tol; the pieces were never given a shared vertex set, so the seams are open by construction and closedness is MANUFACTURED inside
the pass. The only stage upstream that measurably opens anything is the pre-repair degenerate filter, at 1 to 41 edges across the
four entries where it dropped a face - real, and two orders of magnitude short of the inbound count.

The residue tracks the pass's EXIT PATH, not the geometry it was handed: no-splits-found leaves 4 to 9, rounds-exhausted 8 to 99,
rolled-back 10 to 100, and the two worst residues in the run (99, 100) come off the two cleanest inbound bodies (363 and 404
boundary edges) because the pass rolled back its own splits on them. A repair whose residue is decided by whether it was allowed to
finish is load-bearing for correctness, not cleanup.

## THE FIX, decided 2026-12-05 8:38 AM by main, and it is capability 3's remaining content

CLOSURE MUST BE PRODUCED WHERE THE PIECES ARE CUT, not repaired afterwards. `_split_pieces` emitting non-conformal pieces and
delegating closure to `_fix_tjunctions` is the composition fault. This is a designed change with its own scope, scheduled AFTER the
chair is demonstrable, and it is not started as a continuation of the boolean lane. Nothing in this file is a licence to start it.

## Instruments left in place (all ship OFF, all off the pipeline path)

- `RETRIANGULATE_REFUSED_PAIR` - closed by measurement. perm 4 -> 814 boundary edges with it firing, and structurally impossible: the
  clause matches the SAME directed edge, so the two triangles lie on the same side and overlap; every diagonal of that union resubmits
  one of the two pieces.
- `SUB_WTOL_RESIDUE_CANNOT_VETO` - a sub-wtol residue is removed and the refused piece takes its place. Improves all twelve open-edge
  numbers and closes none. No mechanism explains the benefit: coverage, refusals, tiling and oscillation are each eliminated.
- `EDGE_DEBT_REGISTER` - a refusal records the three edges it dropped and the pass states what it still owes at exit. A verdict, not a
  fix: 0-8 owed against 3-18 open, and four steps owe nothing at exit.
- Diagnostics behind env flags: `RT_TRACE` (clause fires, declines, replacements, residues, placements), `RES_TRACE` (attribution
  records), `DEC_TRACE` (decision sequence), `BUCKET_TRACE` (the five buckets).

## Gate

L4 pin 9 pass / 0 failures, uncovered 0.0 (PASS_ACCOUNTING on). Pinned contact set 5 pass / 0 failures, 16 lost, 14 unexempted. fin its
single known failure. perm and stack the hole above. union_step red on operand A's own invalidity (44 open boundary edges), untouched.

## Reproduce

    cd core && python3 test_bool1_perm.py     # EXIT 1, six order lines, the hole
    cd core && python3 test_bool1_stack.py    # EXIT 1, same hole
    cd core && python3 test_bool1_l4_silence.py   # EXIT 0, 9 pass / 0 failures

Probes used for every number above are in `/tmp/probe/` (perm_orders.py, refusals.py, tiling.py, coincide.py, attr2.py, cascade.py,
register2.py, debt.py, exits.py, buckets.py) and each is named in the log section that quotes its numbers.
