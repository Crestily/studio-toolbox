**Start here (3 lines).** Clone: `git clone https://github.com/Crestily/studio-toolbox.git` (public, no login). Push: `bash scripts/commit.sh "what changed" [branch]` (needs the push token: in the box where `tools` works run `tools vault write-file --name "GitHub PAT studio-toolbox push" --key password --return-channel none`, then `STUDIO_GH_TOKEN=<printed path> bash scripts/commit.sh ...`).
If a push fails: exit 2 = no token (the script prints the fix), 3 = rebase conflict (keep both sides of docs/LOG.md, `git add`, `GIT_EDITOR=true git rebase --continue`, rerun), 4 = token refused (401/403: re-run write-file; if `sandbox_not_allowed`, hand its approval_url to your parent). Never put the token in a remote URL.

# Studio toolbox

A text model drives a box of general 3D tools. Every tool is general (a loft, a crease, a groove,
a wheel); nothing knows about cars. A scene is one file whose numbers describe one subject. There is
no image model, no training and no reference tracing: reference images are only used to find gaps.

## Layout
- `core/` - the module chain in order: core.py (78 tools) -> core3 -> core5 -> core6 -> core7 ->
  core8 -> core9 (142 tools, 148 with the four late general tools). Each file imports the one before.
  `test_core9.py` is the finite/gradient check for the tool set.
  General modules outside the chain: `inherit1.py` (blades as rectangles in one carrier surface's
  parameter domain, so a stack cannot cross by construction), `spatial1.py` (shared spatial index:
  PointGrid, TriGrid, exact point-triangle distance), `score1.py` (the render scorer), `prov1.py`
  (build provenance: the commit a number came from, a refusal from a dirty tree, a refusal when the
  core moved mid-run - see the provenance section below).
- `scenes/` - one file per scene, each holding every number for its subject: `m4_r3.py` (BMW M4,
  round 3), `gls.py` (Mercedes GLS 2025), `naruto.py` (character, mesh path), `splat_scene.py`.
- `refs/` - the ground-truth renders. These are the spec: a rebuild is only "restored" when a render
  at the same angle matches one of these.
- `docs/AUTHORING.md` - READ FIRST before building a part: how to author detail below a swept profile (recipes, shape=, carve, roll, failure signatures).
- `docs/FAULTS.md` - READ FIRST before starting a body of a new type: one entry per fault with the rule it produced, the
  instrument that catches it (file and function), and the input that makes that instrument go red. 52 entries; 14 are marked
  guarded by nothing, which is the list to read before trusting a clean verdict.
- `docs/` - `LOG.md` (what was built when, and the honest verdict each round), `REGIONS.md`
  (best-so-far per region, regression guard), `RESTORE_STATUS.md`, `PLAN.md`.
- `scripts/` - `bootstrap.sh` (restore after a wipe), `commit.sh` (milestone snapshot and push),
  `gate.py` (repo-wide mesh gate: one table per array - components, boundary/non-manifold/flipped
  edges, edge range, bbox, volume, content hash - exits non-zero on any non-closed manifold;
  `--record`/`--compare` catch a later stage silently overwriting an earlier stage's array), `pins.py` (pin gate:
  refuses a push when a pin that was green at the recorded baseline is red now),
  the sheet builders, the mesh/viewer exporters, the recovery helpers.
- `engine/` - the branching-structure side of the toolbox, and two instruments that live with the structure they check:
  `graph.py` (`Graph`: nodes with parent/r0/r1, edges, columns; `terminal_radius()` - every terminal leaf must taper below a
  declared fraction of its parent's radius, the check that found the tree's blunt stub at 0.329 m on a 0.454 m trunk, with the
  leaf's radius, its parent's, the ratio and the coordinate on every offender), and `thresholds.py` (`REC`: every threshold
  comparison recorded with its margin, ranked by how close it came, and its state - IN CHARGE, MARGINAL, DEAD BY MARGIN
  (evaluated, never within an order of magnitude) or DEAD BY PATHWAY (declared, never evaluated) - two faults with two different
  fixes, never merged, plus the coverage line so an empty scan cannot read as clean).
- `archive/` - every older tree and every recovery bundle, moved here and never deleted: `v1`, `v3`,
  `g`, `s2`, `core3_tree`, `core4`, `fit`, `r3`, `restored`, `viewer`, `bundles`, `RECOVERED`,
  `snapshots`, `r3_restore`, and the pre-wipe source listings.

## provenance

Every number in this repo carries the commit it was measured on, or it is not comparable with anything.

- **Stamp every number.** `git rev-parse --short HEAD` beside the number, in every log, from every agent. `core/prov1.py`:
  `snap = prov1.snapshot()` at process start, then `prov1.stamp(snap)` -> `[core ab7a019 clean]`.
- **The kernel commit is the one that governs comparability.** `prov1.kernel_rev('core/core41.py')` is the last commit that
  touched the file under test; the repo commit only says when a build ran. `snapshot()` carries both and `stamp()` prints
  `[core ab7a019 kernel 5f3a2c1 clean]`. core41 changed under one clone at 15:36-15:39 and moved a count with no change to the
  scene, with the agent's own commits sitting on top of it, so HEAD alone would not have caught it.
- **A dirty tree is not a number.** `prov1.log_append(path, text)` and `prov1.log_write(...)` refuse with `DirtyTree` when
  anything is uncommitted. A clean HEAD is reproducible; a dirty tree is a number with no provenance. Pass
  `ignore=('out_',)` for the build's own outputs, or the second case refuses on the first case's npz. `prov1.stamp_fields()`
  returns the same provenance as a dict, for npz headers, where a printed line cannot go.
- **The core can move under a running build.** `scripts/commit.sh` runs `git pull --rebase` inside a live session, so any
  agent's push rewrites the working tree of every other agent mid-run. Two agents hit this within twenty minutes and both
  spent real time on false diagnoses; one chased a "state leak between builds" that does not exist. So: `snap = prov1.snapshot()`
  at start and `prov1.check_unchanged(snap, what='chair exam')` before publishing - it refuses when the commit moved, and names
  both hashes. `commit.sh` now prints what a rebase brought in, with hashes.
- **A core edit is announced.** Any commit that changes core geometry behaviour is announced, and every agent whose numbers
  depend on it notes the new core in its own log. `commit.sh` prints `CORE EDIT <short-hash>: core/ changed - <files>` whenever
  the commit it is pushing touched `core/`. The ownership rule says who may edit `precond1`/`sheet1`; this rule says what
  happens to everyone else's numbers when they do.

- **A mesher count carries the grid phase.** The blend agent measured that the non-manifold count of a plain hard union is set
  by the extraction box's grid phase: same union, same cell, same operands, and the count went 271, 4, 6, 0 by shifting the box.
  So every non-manifold, boundary and degenerate-face count is phase-dependent unless its phase is stated. `prov1.phase(origin,
  cell)` prints the box origin in cells, its fractional part and the absolute coordinate; `prov1.stamp(snap, ph=...)` puts it
  beside the core commit. `prov1.snapped_box(...)` gives an extraction box whose phase is declared, so a design change cannot
  move the phase as a side effect - otherwise two builds that differ in one parameter differ in two ways. **A field stamped for a
  reason that was withdrawn must carry the withdrawal, or the stamp resurrects the reason:** the phase axis was retracted as a
  fault on 2026-12-04 (int32 edge-key overflow in the counter, fixed; `mesh_extract` 0/0/0 at every phase), so
  `prov1.phase_line` appends that sentence by default (`note=False` for a caller that prints it itself). A reader who sees a phase
  on every count with no note concludes the phase is load-bearing, and it is not - it is stamped because it is cheap and clean.
- **A vertex count is not comparable across kernel revisions; a defect RATE is.** Three readings of the same collar-on head-neck
  case, kept side by side rather than replaced: 5,716 verts and 18 of 4,388 (0.41%) on core41 `0b825e6`; 5,830 verts and 16 of
  4,407 (0.36%) on `74391f2`; 5,718 verts and 18 of 4,409 (0.41%) on `5a3116d`. The rate has not left 0.36-0.41 per cent across
  three revisions; the count wanders by about a hundred. So comparing 5,830 to 5,716 reports a regression or an improvement that
  is neither.
- **A pin that is not run is documentation.** `scripts/pins.py --check` runs `scripts/pins.txt` and refuses when a pin that was
  green at the recorded baseline is red now (`scripts/pin_state.json`); `commit.sh` exits 6 on it. The rule is the regression
  rule, not "all green": work in progress can be red, finished work cannot silently break. `--record` moves the baseline,
  `--all` runs every `core/test_*.py`, `STUDIO_PINS=off` skips the gate loudly.

### The pattern behind tonight's instrument faults

Three instrument faults in one night all failed toward a CLEAN-LOOKING answer: a reconstruction that inflated a radius, a
probe that measured a fillet instead of a wall, and a window that reported the view's tonal range instead of the panel's. None
of them made the result look worse, so nothing prompted a second look. An instrument fault that flatters the work is the
dangerous kind: the failure is invisible in the output and only shows up as a shape that is quietly wrong. Every measured
helper states its limit in its docstring, and every windowed number prints the fraction of the population it covers.

## Current state (10 lines)
1. The module chain imports and reports 148 tools.
2. `core5.section_loft` is the original: the 9:22 listing plus the 9:23 lean/roof_r patch.
3. `scenes/m4_r3.py` loads and renders (blue M4, kidneys, glass, wheels, studio floor).
4. `scenes/gls.py` loads and renders 7 angles in about 70 s per view at 1140x642.
5. The GLS does NOT yet match `refs/gls_mesh_pass3.png`: proportions are too long and low, the roof
   too wide, the wheels too small. That is the current tuning target.
6. The M4 r3 scene is closer to `refs/m4_front.png` and `refs/m4_side.png` but is still a soft blob
   against them.
7. Materials and lights are the originals recovered from the transcript.
8. `archive/recovery_bundles_*` hold the byte-exact pre-wipe sources, in case a file needs re-checking.
9. Wakes every 25 minutes continue the restore/tune loop.
10. GitHub is the single source of truth; every milestone is a commit.

Sampler density for blue-noise surface sampling: density = (px_per_metre / 2)^2 pts/m2 (x1.15 on
steep slopes) - e.g. 8.35 px/m -> ~17-20. Do not guess it; see docs/AUTHORING.md.
