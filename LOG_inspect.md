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

## 2026-12-05 02:46 - joints on the controls, and the axis is not where it looks

What changed.

- pack.py, articulated path: geometry stays in the built world frame, the frame every number on
  the sheet is measured in. Each node carries its pivot and parent; a joint is a rotation about
  its pivot, so the viewer needs pivot + parent + axis per node and never a local frame. Overlays
  ride the same per-node matrix as the geometry, so a wireframe cannot lag a joint at any angle.
- run.py: joint specs are read from the spec table (cells `<node>.joint_range`, `<node>.joint_axis`),
  never from the animation sweep. `cells_for` attributes every table cell to a region by the region
  prefix of the cell id and ranks the region's state as the worst of its cells.
- viewer: `uniform mat4 uM` set per part, three sliders whose min/max are the table's limits with
  the cell id printed under each, a pose readout that names the built value beside the moved one,
  and a per-region table of the cells each region reads and its worst cell.
- topo.py: non-manifold edges are grouped by the region pair that meets on them.
- sheets.py: 11c prints the cavity volume from two instruments (closed-surface kernel1 and Pappus)
  with the difference; 11d names every non-manifold seam; panel 10 is now the cells table; the
  joint bar is hidden from sheet renders.

Two things learned on the engine lamp, both worth keeping.

1. A joint axis letter in a spec table is the ASSET's axis, and the asset is y-up. "y" is the
   world vertical, not world y. Read literally as world y the sliders pitch the arm and the body
   looks broken while the arithmetic is right. The mapping is done once, in joints_for, and printed
   on the panel: "y" in the asset frame, world z (vertical).
2. Non-manifold edges have names. The engine lamp has 128 of them, all on one seam, arm1 | arm2
   (not arm1 | j_base as the earlier count was described). A count alone reads as a defect; the
   pair of region names makes it a seam, which is what it is.

Evidence: the engine lamp at commit a6296dfd, mesh sha256 a2461288..., gate CLOSED with both
refusals. Sliders move base -15 to 100, elbow 0 to 135, head -90 to 30, limits from the table;
top view at base -15 rotates the whole body rigidly about the base pivot; elbow 90 swings the
forearm in the horizontal plane with the edges still on it.

## 2026-12-05 02:50 - an artifact that cannot name its instrument, and a commit that could not run

Two faults, same class as the tree-dirty flag.

1. glbio.py with read_scene was never copied into the clone, so commit 0955ae3 could not import
   its own reader on a fresh checkout. Every file in tools/studio_inspect is now compared against
   the working copy before a commit, not just the ones edited.
2. The tool line read "unknown" when the tool ran outside a git checkout. tool_commit() now reads
   HEAD of the tool's own directory, appends -dirty when the tool files themselves have
   uncommitted changes, falls back to $STUDIO_TOOL_COMMIT, and otherwise returns UNVERSIONED-COPY,
   which is printed in red on the sheet and in the viewer header instead of a quiet "unknown". The
   tool commit is also written into the PNG text chunks, so an image carries it even when cropped.

Camera fit: moving a joint now refits the camera to the posed bounds, using the narrower of the
vertical and horizontal fields (a portrait viewport is limited horizontally, which is why the shade
was clipped off the bottom of the frame). Verified: at base -15, elbow 90, head 30 the whole body
is in frame, and the adjacent regions still touch - min vertex distance 0.0000 m at base|arm1,
arm1|arm2 and arm2|head, measured on the posed body.

## 2026-12-05 02:55 - the pose tore the body apart, and the measurement said it did not

The engine lamp at base -15, elbow 90, head 30 rendered as three separate pieces. Two checks said
it was fine: the FK composed to the analytic pivots, and the minimum vertex distance between every
adjacent region was 0.000000 m. Both numbers were true and both were about the wrong space.

The vertex data is centred at build time (V - centre). The node matrices are in world coordinates.
A matrix for centred data is T(-c) W T(+c), so its translation is W.c - c. The viewer was applying
W and then subtracting c, which shifted every part by its own amount. At the built pose W is the
identity, so the error collapsed to one uniform shift and the picture looked right - the fault only
appears the moment a joint moves, which is exactly when nobody was looking.

Fixed: partM returns T(-c) W T(+c). Added selfCheck(), run once at load: at the built pose every
part matrix must be the identity, and a failure prints a red banner saying the pose cannot be
trusted. That is the check that would have caught this, and it costs one frame.

Proof, every number labelled with the pose it was taken in:
- posed.glb baked at base -15, elbow 90, head 30 and read back. Min vertex distance, POSED pose:
  base|arm1 0.000000, arm1|arm2 0.000000, arm2|head 0.000000, head|head.cavity 0.000000 m.
  Built pose, same pairs: 0.000000 m. The pose preserves contact.
- components 7 in both poses; boundary edges 0 in both; non-manifold 128 built, 2 posed - the
  arm1|arm2 seam welds differently at 90 degrees, a welding artefact rather than a break.
- posed.glb against the in-memory posed geometry: max coordinate difference 1.5e-8 m, so the
  measurement and the picture are about the same vertices.

Camera: the view buttons framed the posed body with the BUILT bounds, which is why the posed body
fell outside the frame in every view. Fit now uses the posed bounds in whichever view is chosen,
the narrower of the two fields, and a 1.45 margin. Four views of the posed body, top, front, side
and three-quarter, each show one connected piece.

## 2026-12-05 02:59 - the second assertion, and where it stops

Added to selfCheck(), one frame at load: move one joint at a time and require that exactly the
parts whose declared node is in that joint's subtree change, and no others. Proven by negative
test: forcing one part to a stale identity matrix makes the check report two failures and the
banner names both joints and the part (j_base did not move arm2; j_elbow did not move arm2).

Where it stops, stated so nobody trusts it further than it goes: the check reads the hierarchy out
of the file, so a wrong DECLARED PARENT passes it - the expectation moves with the error. Only a
geometric check can see that, and the obvious one is wrong: I tried requiring that two regions
touching at the built pose still touch after a joint moves, and it failed on the real lamp at
3.9 mm between arm1 and arm2 when the elbow bends 30 degrees, which is correct behaviour for two
abutting shells, not a fault. A guard that cries wolf is worse than no guard, so it was removed
rather than shipped. The version that would work constrains the contact point to the joint axis
(within a millimetre of the pivot) so only points that cannot separate are tested.

Rule added to the tool, not just to the log: every edge count now names its pose. The viewer's
info line reads "sharp 1,280 open 0 non-manifold 128 AT THE BUILT POSE", with the sentence that
the same body reads 128 built and 2 at base -15 / elbow 90 / head 30. The inspection sheet says
built pose in the edge-display caption, in the facts row and in panel 11d. An edge count without
its pose is meaningless because the weld depends on where the surfaces sit.

## 2026-12-05 03:05 - two checks with two sources, and two that had to go

The expectation cannot come from the file being checked. A wrong parent moves the expectation with
the error, and no tolerance fixes that: at a millimetre from the axis a 30 degree turn separates by
half a millimetre, so any tolerance loose enough not to cry wolf swallows the fault. So the checks
now read from a second file.

1. HIERARCHY, GLB against the manifest. For every joint in measured.joint_xyz, the node tree's own
   world translation of that joint must agree within 1 mm. Proven by negative test: re-parent arm2
   under j_base in a copy of the GLB (sha256 updated so the contract check passes) and the tool
   refuses with "j_head: the node tree puts this joint at (0.3000, 0.0000, 0.0180) but
   measured.joint_xyz says (0.6000, 0.0000, 0.0180) - 300.0 mm apart". 300 mm, not a tolerance
   argument. The same check covers the declared joints existing as nodes both ways, and the axis
   the GLB actually sweeps about against <joint>.joint_axis, mapped from the asset frame once.

2. COINCIDENCE ON THE AXIS, in the viewer. A pair of coincident vertices within a millimetre of a
   joint pivot cannot separate when that joint turns; if it does, a part is detached from the joint
   that claims it. The lamp yields two such pairs (base|arm1 at j_base, arm2|head at j_head) and
   neither separates. Points away from the axis are deliberately not tested: two abutting shells
   are supposed to separate when a joint bends, which is why the first version of this check was
   wrong at 3.9 mm on arm1|arm2 and was deleted rather than shipped.

TWO MORE THAT DID NOT SURVIVE CONTACT WITH THE BODY, recorded so nobody rebuilds them blind:
- "the parts on either side of a joint must touch" is false for this lamp: the joint housings are
  separate collars floating around the arm, 12.0 mm from the base and 4.5 mm from each arm. It
  would refuse the correct body.
- the nearest-ancestor formulation has the same fault for the same reason.

WHAT THE CHECKS FOUND ON THE REAL MANIFEST (warnings, not refusals - a spec disagreement, not a
build fault): j_base sweeps -10 to 105 degrees against a declared range of -15 to 100, and j_head
sweeps -30 to 90 against a declared range of -90 to 30. The head is not merely outside its range,
it runs the opposite sign to the declared convention. Either the animation or the joint_zero cell
is wrong, and the gate agent should say which.

## merged lamp 5434b45: declarations read instead of inferred, offsets accepted only when named, sliders proved against the body's own motion

The first run on the merged body refused: all three joints sat 30.0 mm from measured.joint_xyz. That is the declared pivot rise (dof 0), not a wrong parent - joint_xyz records the position before the offset and the node tree carries it. The check now compares the displacement pattern: a wrong parent moves one joint and its children, a body-wide offset moves every joint by the same vector. A uniform shift is accepted only when it matches a declared fixed_offsets entry, printed with its name, value and dof; an undeclared uniform shift still refuses, and the re-parented-arm2 negative test still refuses. A dof-0 offset never becomes a slider and never enters the hierarchy check as a joint.

This GLB's animation channels carry no extras, so the declarations come from measured.joint_declarations: range, axis, node rotation formula and the "positive" handedness. The slider sign is derived from the formula's slope plus that handedness. The sweep is reported as an animation and never adopted as a limit.

The axis was wrong before this: the tool treated "y" as asset y-up and remapped it to world z. The node frames in this body are already z-up (the y-up conversion is one root node), so the letter is now read as written and then checked against the sweep's own axis.

New refusal: the viewer's pose math is driven to every pose in measured.motion_glb and the shade tip compared with tip_from_file. Worst error on this body is 0.006 mm over 7 poses; over 1 mm refuses. All 216 axis/sign combinations were brute-forced against those poses - only base y+, elbow y-, head y- fits, the next best is 170 mm. A slider that moves a joint the wrong way still draws a plausible picture, so this check is what separates the two.

Panel 13 no longer asserts a verdict in its title. It prints, per joint, the declared range, where the declaration lives, the sweep as the file stores it, and a computed verdict: j_elbow runs the declared range exactly, j_base is the same length shifted 5 deg (-10..105 against -15..100, so the animation's end stops are not the declared limits), j_head is the declared range mirrored, which is the declared handedness rather than a disagreement. The direction a sweep runs in cannot be settled from samples, so the reading is tested against the measured motion instead, and the sheet says so.

Panel 10b prints the node classification rule and its result, so a clevis node reads as a part (it carries geometry) rather than as an undeclared joint.

corrections.json is a new input beside the manifest: a measured field, the value that replaces it, the pose it was taken at and who measured it. Panel 14b prints both numbers with both sources. It exists because the manifest's shade-base figure was 1.3 mm low and the correction lived only in a message.

Follow-up: the panel 13 header row collided ("samples" printed over "rotation)"). Headers shortened and column widths retuned, and table() now prints a warning whenever a header cell is wider than its column, so the next one is caught by the tool instead of by a reader. All headers on this sheet now fit.

Panel order: the classification table was landing after 13b, so the sheet read 13, 10b, 13b, 14. The panels are now built in numeric order - 10, 10b, 11 to 11d, 12, 13, 13b, 14, 14b, then the interference caveat - because a sheet whose numbering jumps teaches the reader to stop trusting the numbers.

Panel 13 was comparing the sweep with the declared range in theta without applying the declared node-rotation formula, so j_base read as "5 deg past the declared range at each end" when "90 - theta" maps -15..100 onto -10..105, exactly the sweep. That is a declared transform read and then not applied in the one place it matters - the same defect class as a check whose expectation comes from the file it checks. The reconciliation now maps the declared range through the formula before comparing, prints both the theta range and the mapped node range, and its verdict for j_base is "same motion ... the same two stops in two parameters". j_elbow is exact and j_head is the declared range mirrored, which is the handedness the declaration names.

## 2026-12-05 - four defects found by running the tool on the desk chair (GLB 911878e5, sha 041ab9db...)

Input: the chair GLB is gitignored, so it was regenerated with scripts/deskchair_glb.py and checked: same sha256
041ab9db21d4d03e3d8cb9f064486b8f476a5a8593b8a09e0a354837662149a2 as the shipped provenance. Every failure below was
reproduced on that input BEFORE the fix (scratch dir, nothing written to renders/desk_chair).

1. build.spec_table null -> AttributeError "NoneType has no attribute encode" inside sheets.stamp. Validation only
   tested that the key existed. Now every required build field (commit, tree_clean, mesh, mesh_sha256, spec_table,
   gate) is refused by name when missing, null or empty, before anything reads it. After: "ERROR build.spec_table
   is required and must not be null", exit 2, no output directory.
2. gate_refusal: a bare string printed one character per line, the object form printed only "cell: state" with no
   values. Now a string or one object is ONE entry, and the one-line text carries every value (value, would change,
   settled by, and any extra key). Header lines wrap to the sheet width instead of running off the edge.
3. Panel 12 said WHY THE GATE IS CLOSED under a GATE OPEN badge and its table was all dashes. The title now follows
   the gate. The panel is NOT hidden on an open gate: it prints the refusals the manifest still carries, and says
   so when there are none. Six fields print their values; a string refusal has no fields, so they read "not stated"
   and a seventh column, "as written", carries the sentence. Truncation of the "would change" and "settles" cells
   is removed (a panel titled "nothing summarised away" was cutting them at 130/100 characters).
4. playwright imported at module top, not installed on a clean box, not declared. Now lazy, declared in the README,
   checked after validation and before any artifact is written (exit 3, names the package and the Chrome path).

NOT done here: glbio.write_glb still cannot write parent chains (defect 5); the root DEPENDENCIES.md is outside this
tool's directory and still omits playwright; pack.py swallows a missing scipy and silently reports no joint contacts.

### Pin for defects 1-4: tools/studio_inspect/test_contract.py (registered in scripts/pins.txt)

The push of 7f134c7b ran "SCOPE 0 of 66 pins": no pin touched studio_inspect, so the gate would not have failed on a
regression of any of the four. The pin asserts the AFTER state (48 assertions, 0.3 s, no render, no GLB). It was seen to fail
under five planted regressions, one per group: required-field check dropped (5 FAIL lines), string/object iterated again (8),
panel 12 title ignoring the gate (4), playwright imported at module top (crashes at import, rc 1), object text reduced to
cell and state (6). A first planted regression for defect 1 (only the null branch removed) did NOT fail the pin, because the
non-string branch still refused the null by name; that is an equivalent change, not a hole, and the stronger one (presence
only) fails. NOT covered: layout. panel 12 was refactored into refusal_panel() and the header wrap into refusal_lines() so the
pin can reach them; the chair inspection and clay sheets re-rendered pixel-identical (excluding the footer commit stamp) after the refactor.

Open items found, not fixed here: repo-root DEPENDENCIES.md omits playwright; pack.py swallows a missing scipy and reports no joint contacts
(an unobserved absence reading as clean - FIXED below, defect 6); spec_table() in run.py returns {} silently when the spec table file is missing or unreadable (FIXED below);
check_pins_coverage reports core/test_form1.py as a stale baseline entry (not this lane's).

### Defect 5: glbio.write_glb could not write parent nodes (REAL FIX, writer side; the viewer needed no change)

Decision: a real fix, not a documented refusal. The reader (read_glb, read_scene) and the viewer already walked parent chains; only
the writer could not produce one, so no body written by this tool could ever carry a slider.

The reported mechanism needs one correction. The viewer's slider path (WORLD[i] = WORLD[parent] x T(p) R T(-p), p = the node's built
world position) does NOT disarticulate a chained body: driven in the real page on a two-link body with the chain written, every
vertex matches independent forward kinematics to 2e-5 mm at four poses (including both joints moved at once). It disarticulates
exactly when the links are not parented to each other, which is all the old writer could produce.

Before (today's flat write, joints on the mesh nodes, /tmp/scratch/d5): dragging link1 40 deg leaves a 229 mm gap at the hinge axis
and link2 off by 344 mm from forward kinematics; the pivot is the world origin, not the hinge. write_glb(joints=..., attach=...) raised
TypeError. Control (joints written but j2 NOT parented to j1): 205 mm gap, 344 mm error. After (chain): gap 0.0000 mm and error
0.0000 mm at [0,0], [40,0], [40,30], [-25,50]. Three bodies, four poses each, in tools/studio_inspect/test_articulation.py: exit 0 only if
the chain passes AND both controls are caught.

API: write_glb(path, regions, extras=None, joints=None, attach=None) - see the README section. Flat bodies are written exactly as before
(pinned). Pinned (no browser): round trip to 1e-6, node tree base/j1/j2 order, node world position = pivot, the viewer's composition equal
to independent FK at four poses, the sibling control caught (0.333 m), and six refusals. Seen failing under planted regressions:
children not linked (5 FAIL), geometry kept in world frame (2), joint translation not relative to its parent (4).

Not done: the chair is still a flat GLB. Giving it sliders needs the chair lane to pass joints/attach (spec.json has the 12 joints) and
to make the pivots and parent chain agree with kinem1's frames; that is the chair lane's build script, outside this tool.

### spec_table() no longer returns {} in silence
A spec table that exists and is not a JSON object is now refused by name; a name that is not a file next to the manifest is read as empty
with a SPEC TABLE note that reaches every artifact (it says no joint range, axis or cell state was read). Before, both returned {} with no
trace, and a sheet with no joints because the table was unreadable read exactly like a body with none. Seen failing under two plants. The
sample bodies name tables that are not files, so their sheets now carry that note, which is true.

### Defect 6: the joint-contact check refuses instead of reporting "no joint contacts" (decision: refuse, not warn)

pack.py wrapped the whole contact computation in `try: ... except Exception: D['contacts'] = []`. Any failure - a scipy that is not
there, a KD-tree that cannot be built - produced a sheet that said there were no joint contacts, which is exactly what a body with no
contact defects says. Main's decision: refuse by name, no artifact written, the same shape spec_table now has. A missing scipy that
produces "no joint contacts" is a clean-looking sheet with a hole in it.

Reachability, measured rather than assumed: a box with NO scipy at all fails earlier and loudly, because topo.py imports scipy.sparse at
module top (rc 1, traceback, nothing written). So the reachable case is a scipy that imports while scipy.spatial or the KD-tree fails -
a partial install, a build without spatial, or a runtime failure. That case is the one the end-to-end demo drives.

Before (HEAD pack.py+run.py, KD-tree made to raise, chair body, /tmp/mut): rc 0, all seven artifacts written, the viewer carries
"contacts":[] and nothing anywhere says why. 14 s wall, one-core box, load 0.22. After (same body, same fault): rc 3,
"ERROR joint contacts: the check failed (RuntimeError: KD-tree build failed (simulated)); refusing rather than reporting no joint
contacts", no artifacts, 0 s wall, load 0.93.

Three changes: pack.contacts_missing() names the package and how to install it before any work, the way sheets.renderer_missing() does;
pack.joint_contacts() raises ContactCheckError rather than returning [] (and returns [] only when it really found no contact);
run.py preflights it (exit 3, "cannot check joint contacts: no artifacts written"), catches it at the build_data call site, and copies the
provenance and GLB into outdir only AFTER the check ran, so "no artifacts written" is true rather than nearly true.

Pinned in group 7, seen failing under plants: a swallow restored in joint_contacts (1 FAIL), the run.py preflight deleted (1 FAIL).
One plant survives and is an equivalent change, not a hole: making contacts_missing() always answer "the check can run" leaves the
refusal intact, because the guard inside joint_contacts still fires - only which of the two guards reports it changes.

Not done: topo.py's own scipy.sparse import at module top is a bare traceback rather than a named refusal. It fails loudly and writes
nothing, so it is not the silent class, and it is left alone.

### Two notes for the next person in this file

A plant that removes one of two guards tests the guard you removed, not the behaviour. Both survivors today were that shape (defect 1's
null branch, and defect 6's preflight). The pin is described as covering the BEHAVIOUR - the check refuses and names the reason - which is
why an equivalent change can survive it and still be correct; the way to tell the two apart is to ask whether the refusal still happens,
not whether the line still exists.

test_articulation.py is deliberately NOT in pins.txt: it drives a real browser at about 20 s a body, 64 s wall for three bodies on the
one-core box, and the gate's budget is sized to reach the heaviest unit in one invocation (mesh, about 34 s). It is the proof for defect 5
and it is run by hand when the writer or the viewer changes; the pin carries the same claims without a browser at 0.3 s.

### One push, three hashes, and a token deleted too early

The gate prints two hashes that are not the same kind of thing: the STAMP is this clone's HEAD+status hash (982ce5f4 here), and the
GATED TREE is the git tree of the gated commit (95322b68 at 7a066beb). Reporting both without saying which is which reads as three
hashes for one push once a rebase lands the commit (tree 51e3c738 at 1f33b0f2). The content is what matters and it is checkable:
`git diff 75322860 7a066beb | git patch-id` and `git diff 78b5a14 1f33b0f2 | git patch-id` both give 483caf9f, and the two diffs touch
the same six files. The trees differ because the rebase put the chair lane's 78b5a14 (spec_table.json, deskchair_glb.py,
deskchair_spec_table.py) underneath the same six-file change. Check the patch-id, not the tree, when a rebase is in the path.

Process error, recorded so it does not become a habit: the vault token file was deleted in the same command that ran the first push
attempt of 1f33b0f2. That push failed on the rebase, and the retry then found no token and reported NO PUSH TOKEN. Nothing duplicated -
the rebase produced one commit - but the token file goes in a separate command, after the push has reported success, never beside it.

### Defect 7: a joint was assumed to be a rotation about a world axis (REAL FIX: a kind and an arbitrary axis)

One assumption, two failures on the chair. The viewer composed T(p) rotAxis(letter, deg) T(-p) and the slider printed degrees,
so (1) the gas column, which translates 0 to 0.100 m along z, could not be expressed at all, and (2) four of the five caster
rolls are horizontal tangents 72 degrees apart - [-0.309,-0.951,0], [0.809,-0.588,0], [0.809,0.588,0], [-0.309,0.951,0] - which
no letter can name, so they could not be driven. The chair lane had withheld their range cells rather than draw a slider turning
a wheel about the wrong line, which was the right call; the tool now makes the cells safe to add.

The fix is general, not a chair special case: any slide, plunger, drawer or telescoping section needs it.
  writer  joints take 'kind' ('revolute' or 'prismatic') and 'axis' (a letter OR a direction), both in the body frame (z up).
          A prismatic joint with no axis is refused by name; a zero-length axis, an unknown kind and an axis that is neither a
          letter nor three numbers are refused too. Kind and axis are written into the GLB ONLY when declared: writing a default
          of "revolute about y" would assert something nobody declared, which is this day's whole subject.
  viewer  a prismatic joint composes T(axis x travel); a revolute joint about a world axis keeps the old letter path exactly, and
          one about any other axis uses Rodrigues (rotAxisV, which agrees with rotAxis bit for bit on x, y and z). Sliders print
          millimetres for a slide and degrees for a turn; the pose readout follows.
  self-check  a slide legitimately separates a coincident pair ON its axis, so for a prismatic joint the page now requires the
          pair to move by exactly the distance travelled AND along the axis, instead of requiring it not to move.

Driven in the real page (test_jointkind.py, 66 s wall for four bodies and eight poses, load 0.69 to 1.40, one-core box):
  slide    j2 slides 100 mm along z        max vertex error 0.00001 mm at three poses
  slant    j2 turns about the 72-degree caster axis  0.00001 mm at three poses, 90 and -35 degrees
  yaxis    j2 turns about y (the old path)           0.00002 mm - the old behaviour is unchanged
  rotated  the same body declared a ROTATION, 100 degrees where the truth is a 100 mm slide: caught 331.3 mm out
On the real body (the chair's articulated GLB at 78b5a14, sha eb7a0f30, rendered through run.py in 15 s at load 1.00): driving
column_travel to 0.100 m moves column_inner, mech, spine, back and seat by exactly 100.000 mm in z and moves none of the 17
base, hub, arm, sleeve and wheel parts, with no page error and no self-check failure. 8 sliders on that body: the column as a
slide in mm, seven rotations in degrees. The four remaining casters still have no range cell - that is the chair lane's cell to
add now that the axis can be expressed, not the tool's.

Pinned in group 8 (92 assertions now, 0.5 s): the writer carries kind and axis only when declared, six refusals, Rodrigues equal
to the letter rotation to 1e-12 on x/y/z, and the plant - a 100 mm slide differs from the same value driven as a rotation by the
whole travel. Seen failing under three plants: a default kind/axis written into the file (1 FAIL), the prismatic-no-axis refusal
removed (1 FAIL), joints_for ignoring the declared motion (2 FAIL).
Writer default output is unchanged: regenerating the chair's articulated GLB with the chair lane's own script gives sha eb7a0f30,
byte-identical to what that lane pushed, because nothing is written when nothing is declared.


## 2026-12-05 - the gate refused a pin that was already split, and a done-record that matches on unit name

### Defect 8: a phased pin cannot clear a whole-file floor, and the refusal blamed the wrong guard
The pin fix at HEAD 0cd3a372 (test_contract.py asks the box whether it can render before asserting a refusal that needs a
renderer) cannot be gated at the default --of 4 on this one-core box: group 1 measured 94 s warm (15 files, 115 assertions,
load 1.00) against PIN_BOUND 100 s and was killed at the bound twice. Two kills write a FLOOR record, and commit.sh refuses a
floored unit after two kills with "the PIN has to be split".
  core/test_kinem1.py: {floor: true, kills: 2, seconds: 100.0}   (.git/pin_costs.json, 16:09:15)
But test_kinem1.py was split before I touched it - pins.py PHASED declares STUDIO_KINEM_PHASE a/b/c/d, and the same store
already held ::b at 33.27 s and ::d at 30.85 s. The floor lands on the WHOLE-FILE key because pins.py --note-timeout records
files, not phases, so the refusal is aimed at a pin that is already split and it will refuse every --of from then on, because
the kill count only goes up. The floor is not consulted by any scheduled unit (pins.py --plan prints "0 floor(s)"), so no
record was deleted: the real refusal was the next defect, and reading the branch instead of inferring it is what separated the
two.

### Defect 9: the done-record matches on unit NAME, so re-planning the units produces a green that never looked
  commit.sh:366  _done_p() { awk -v u="$1" 'NR>1 && $1==u {f=1} END{exit(f?0:1)}' "$2"; }
The state file (.git/pin_units_state) is reset only when the tree stamp changes, and a unit is skipped when its NAME is
recorded - not its contents. Units of the same name hold different files under a different --of, so after I re-planned from 8
units to 16 on the same tree the gate reported:
  unit pin1: already ran on this tree (not re-run) - 2 files, 40 assertions     <- the --of 8 record
  unit pin2: already ran on this tree (not re-run) - 3 files, 3 assertions      <- the --of 4 record
Those files were skipped, and a COMPLETE SET is what writes the stamp, so this reaches "gated" having never run them. Two runs
at different --of on one tree produce it without anyone editing anything. Remedy used here: rm .git/pin_units_state (per-tree
scratch, nothing committed) and one consistent plan. Fix belongs to the owner of commit.sh: key the record on the unit's file
list (or on --of) as well as its name.

Also of note for anyone reading a unit line: the estimates are upper bounds from the 30 s measure charge for unmeasured pins,
not predictions. pin8 was estimated at ~71 s and took 31 s; the window guard fires on the estimate, which is why a unit with
three unmeasured pins in it can be refused while its real cost is a third of the window.

### Two mistakes of mine in the same hour, recorded because both are repeatable
- I wrapped one gate invocation in `timeout 100`. A gate call wrapped in a timeout reports its own kill as the unit's verdict,
  and the rule is not to wrap it at all. It produced no measurement and I discarded the run. The honest way to make a gate fit
  a shorter call window is STUDIO_WINDOW, which the gate plans against, not a wrapper.
- I appended this log WHILE the gate was running. The edit moved the tree stamp, the gate reset its unit records, and fifteen
  units went from "ran" to "never ran". Correct behaviour by the gate; wrong sequencing by me. Tracked-file edits belong before
  the gate starts, never during it.

### Defect 10: panel 4b's second row was drawn 20 px outside the panel, on every sheet ever shipped
  sections_panel() sized its canvas (size, size) and then laid two rows of cells at 40 + k*(cw+10) with cw = (720-30)//2 = 345.
  The second row therefore ended at 40 + 2*355 = 750 on a 720-tall canvas: the third section (plane x) had its bottom edge,
  and the frame around it, drawn outside the image. Seen on the cube_hole sheet and the cube sheet - the tall rectangles of the
  plane x section had no bottom edge. The height is now computed from the layout (40 + 2*(cw+10) + 10 = 760) instead of assumed
  to be square, and the plane x frames close. Pre-existing: not caused by the panel 13 work, and the chair sheet carries it too.

### Correction to my own report of the control: two different numbers
I wrote "2 boundary loops and both are the through-hole's two ends" for the holed block. That was wrong twice over: the panel 7
line reads "holes in the skin (boundary loops) 0", which is the correct value for a closed mesh, and "through-holes (genus) 1".
The 2 I quoted is the LOOPS PER SECTION count from panel 4b ("loops per section: z 2, y 2, x 2" - two loops in a plane that
crosses the bore means a wall around a void, not two boundary loops). A count of loops in a section and a count of boundary
loops in the mesh are different measurements of different things, and I read one off the other's row.

### The control declares only what it built
The holed block carried an unresolved blk.chamfer cell and the cylinder an unresolved cyl.fillet cell, so both control bodies
shipped GATE CLOSED - PROVISIONAL and the cylinder drew a red proxy box for a rim fillet it does not have. A control body is
there to be trivially checkable; an unresolved cell for a feature that was never built invites the reader to hunt for it. Both
cells are gone, the cylinder's caps are declared (flat discs, built as declared) instead of assumed, and all three control
bodies now read GATE OPEN. The unresolved-cell path has its own pins and does not need a control body to carry one.
The holed block is cube_hole everywhere now - directory, region ids (cube_hole.form, cube_hole.wall), GLB name and spec id -
because a name that differs between directory, sheets and provenance is a drift waiting to happen.

### The eighteenth case: a spec table read only for joints made its geometry cells decoration
The control bodies got a real spec_table.json each (cube edge 1.000 m; cylinder diameter 0.800 m and height 1.200 m; the holed
block's 1.000 m edge and its 0.500 m through-hole along z), every cell state 'rule', keyed by region id so each region's
provenance resolves to its own cell. Then the plant: the hole diameter declared 0.550 m, ten per cent off the bore that was
built. The old code printed NOTHING - run.py consulted the table only for joint_range and joint_axis, so a wrong geometry cell
was invisible on every artifact, and the string "diameter" did not appear in the inspection JSON at all. Two numbers in
different panels, neither of them wrong-looking, and no line anywhere saying they were about the same hole.
Now every length cell is measured on the mesh it was declared for and printed in panel 8b with its instrument named:
  cube_hole.form  block edge  1.0000 declared / 1.0000 measured  (largest extent of the region bbox)      agree
  cube_hole.wall  height      1.0000 / 1.0000                    (z extent of the region bbox)            agree
  cube_hole.wall  diameter    0.5000 / 0.4998                    (wall area / (pi x height), unwrapped)   agree, 0.040 per cent
  cube_hole.wall  diameter    0.5000 / 0.5000                    (mean of the x and y bbox extents)       agree
With the 0.550 m plant the same four rows read 9.127 and 9.091 per cent, both DISAGREES, the panel title counts them, and the
run prints a WARN naming the cell, the declared value, the measured value and the instrument. Tolerance is 1 per cent, which is
wide enough for a 64-gon bore (0.04 per cent) and far too narrow for a ten per cent lie.
The lesson worth keeping: the spec table was validated for EXISTENCE (null refused, unreadable refused, missing noted loudly)
and never for AGREEMENT. A table that must exist and is never compared with the body is a table that can be wrong on purpose.

### The comparison gets a pin (group 9, five assertions), and what it says on the chair
test_contract.py group 9: a true cell agrees on both instruments with no warning; a diameter ten per cent off is a DISAGREES row
on BOTH instruments with the delta in range; the disagreement reaches the run as a WARN naming 0.5500 and the measured value; a
cell stated in millimetres is NOT COMPARED rather than a disagreement (a false alarm on a proxy is worse than an honest skip);
and a cell no region owns is named, never skipped in silence. The WARN lines were extracted into cell_check_warnings() so a pin
can read them instead of reading stdout. Seen failing with the comparison removed: four of the five assertions fail. The fifth
(the orphan-cell row) did not fail under that plant and I have not explained why, so I am not counting it as a guard.
97 assertions, 0.5 s.

THE CHAIR, read only, nothing written to renders/desk_chair:
1. The chair's manifest names spec_table 'spec_table.json' and that file is NOT beside the manifest (it lives in data/desk_chair).
   Every chair artifact to date was therefore rendered with an EMPTY spec table - the sheet says so in a NOTE - and its joints
   come from the manifest's joint_declarations, not from the table.
2. Put the real table beside the manifest and run.py REFUSES: five joint cells (column_travel, roll0, seat_swivel, swivel0,
   swivel1) declare joints whose nodes are not in desk_chair_911878e5.glb. That is not a proxy question; the table and that GLB
   do not describe the same body. Worth the chair lane's attention before anyone reads the table as the chair's truth.
3. With the joint cells stripped so the probe can render, the eleven remaining cells are examined and all eleven are NOT
   COMPARED, each with its reason: seat.wall_mm and back.wall_mm and wheel0.bore_mm are lengths in millimetres and no instrument
   here turns a bbox extent into a wall thickness or into the bore of a solid region; sleeve.bore states 'none - the sleeve is a
   solid'; rim_start is in rho, grid_nu in samples, pieces in solids, corner_collapse is text. Nothing is flagged and nothing is
   silently skipped - which is the answer: on the chair this check currently has no instrument, and it says so eleven times
   rather than passing quietly.

### Which GLB my chair probe actually read, so the finding is scoped correctly
One line, as asked: renders/desk_chair/inspect/desk_chair_911878e5.glb, sha256 041ab9db21d4d03e3d8cb9f064486b8f476a5a8593b8a09e0a354837662149a2, 22 nodes, and not one of them is a joint
node - they are the parts (hub, arm0-4, sleeve, column_inner, mech, spine, back, seat, fork0-4, wheel0-4).
So finding (b) is about THAT file: it is the flat export sitting in the artifact tree, not the articulated GLB the chair lane
ships (8c1fd19b, twelve joint nodes), and the chair lane's check passes with their GLB. The refusal I reported says nothing
about their GLB and I was wrong to leave the impression it might: what it says is that the flat export in the artifact directory
and the real spec table do not describe the same body, which is consistent with the lane's own finding that the table is not
shipped beside the manifest. The eight joint cells in the table (column_travel, seat_swivel, swivel0-4, roll0) name nodes that
this export does not have.

### Why a one-file branch could not be gated, and why the sizing work matters
The pinfix-envaware branch (10cb54ad, tools/studio_inspect/test_contract.py only, from origin/main 6a728001) had to be pushed
with plain git on a non-main scratch branch, because commit.sh --push refused it for having no stamp and the stamp could not be
earned in that clone: the scope was ONE file, so the whole pin set became a single unit, and the planner refused it before it
ran - "unit 1 of 1 is estimated at ~167 s against the 94 s inner window (118 s outer, 20 per cent held back), so it cannot
report its own verdict inside the window that runs it whatever its spread says. Split it." Mesh had already gone green in 48 s
at load 1.57.
That refusal is correct and it is the reason the toolbox lane's sizing work matters: when a change touches one file, the plan
has nothing to split, so a scope-limited push cannot be gated at all on a box that cannot give a unit a window longer than the
call. Either the unit can be priced and scheduled inside one window, or every single-file fix needs a hand-made push.
Timing taken at load 1.57 to 1.27 (another lane running), one core. No gate should have been started at that load - the stop
line is 1.2 - and the numbers above are recorded with the load so nobody reads them as a quiet-box cost.
Also: plain git is for non-main scratch branches only. Never for main.

### Check 7 on pinfix-envaware: the shape was wrong twice, and the second time for the same reason as the first
The renderer-aware pin (10cb54ad) left the run.py refusal assertion in an else branch and printed a SKIP line otherwise, so that
site never executed on a box with no renderer. The first repair (35e7631e) added a counted chk inside the skip branch - which
made the skip honest and left the fault exactly where it was, because two chk calls in two branches can never both execute on
one box. The gate said so: 65 of 66 sites, line 259 never ran.
The fix (55ef59ad) is one call site with the branch INSIDE the condition: no renderer, the condition is "the SKIP line names
playwright and Chrome by path and blames no environment"; renderer present, it is "run.py returns rc 3 naming the joint-contact
check and how to install scipy and writes no artifact". A branch around an assertion is a site that does not run; a branch
inside its condition is a site that always runs.
ACCEPTANCE, and it is mechanical from here on: the file's check-site count is identical with and without a renderer, and every
site in it executes on both. Measured with core/pinrun.py site accounting, one core, load beside each wall time:
  with a renderer      65 of 65 sites, 92 assertions, 408 ms at load 0.08
  forced no-renderer   65 of 65 sites, 92 assertions, 355 ms at load 0.08
The count is 65 and not the 66 the previous shape had, because merging the two branch sites removed one. No site was padded to
reach a number, and the assertion total is now identical on both boxes (92), which it could not be while one branch carried an
extra line.
Plants, one per branch, each red then restored: skip reason cut at the first '.' -> FAIL 7 (281 ms, load 0.07); condition
expecting rc 0 -> FAIL 7 (280 ms, load 0.07); restored, ALL OK both ways at load 0.07.
STUDIO_PIN_FORCE_NORENDER=1 exists only so the no-renderer branch can be observed on a box that renders: it calls the real
sheets.renderer_missing() with importlib.util.find_spec lying about playwright, and nothing else.

### A green that counted nothing: the third way this codebase has produced a proof that proves nothing
A check kept as `ok = ok and good` inside main() is not a check, it is a boolean nobody counts. It prints PASS, it returns a
verdict, and it can be the only thing standing between a broken behaviour and a green gate - but the site accounting cannot see
it, so the file reports zero check sites and, since scripts/pins.py emptied ZERO_SITE_OK on purpose, the gate refuses the file
as uncountable instead of passing it as clean.
I found this in my own work twice in one sitting: test_jointpin.py ran rc 0, printed ALL OK, and reported ASSERTIONS EXECUTED: 0
under core/pinrun.py, because all five of its comparisons lived as expressions in main(); test_selfcontained.py was the same
shape with two, and a scan of all 70 files in scripts/pins.txt found it as the only zero-site pin left in the tree.
It is the third distinct way this repo has produced a green that proves nothing, and it is the cheapest to find mechanically:
  - a check that never runs (a site in a branch the box never takes, or defined and never called)
  - a check that runs but cannot fail (no plant, or a plant that removes one of two guards)
  - a check that never existed as a site at all (`ok = ok and good`), which is this one
The first two need a plant to find. The third needs one parse: parse_sites over the file, and zero means the file is uncounted,
not clean. That is worth running over every registered pin, not just the ones a change touches.
The conversion is mechanical - the house chk() call, one per comparison, and for a comparison that only happens in an else
branch, one site with the branch inside the condition. My own files: test_jointpin.py 3 sites / 5 assertions, test_selfcontained.py
2 sites / 2 assertions, test_contract.py 70 sites / 97 assertions, all executed, each seen failing under a plant before it was
called done.

### The gate refused four units that I then measured at a quarter of their estimate
The gate on stack-rb (20 commits over fb66b703) refused before running: units 1, 2, 3 and 8 came back priced at 96 s against a
94 s inner window, the plan was already at its re-cut cap of 12 units, and the window guard refuses a unit that cannot report its
own verdict inside the window that runs it. That is the guard doing its job on the number it was given. The number was wrong.
I measured the four units by hand through pins.py's own _run_cached, one core, load beside each:
  unit 1  25.8 s real against the 96 s estimate  (kinem1::d 22.3 s, the other five 0.3-1.0 s)   load 0.70-0.92
  unit 2  46.6 s real against the 96 s estimate  (kinem1::a 37.3 s, env_audit 2.5 s, rest under 1.5 s)   load 0.92
  unit 3  36.0 s real against the 96 s estimate  (kinem1::c 28.7 s, multires3 3.4 s, rest under 1.1 s)   load 0.94
  unit 8  25.6 s real against the 96 s estimate  (slab1_seam::a 17.3 s, aniso_ratio 3.5 s, rest under 1.4 s)   load 0.94
Every pin in all four is green. All four are inside the 82 s admission limit on measurement, and three of them are inside it by a
factor of two or more.
The refusal came from 16 unmeasured pins priced at the 30 s measure bound and explicitly "not counted". Running them does not
replace the placeholder: a pin that starts a child process comes back UNCACHEABLE ("its reads are outside the observer"), and an
uncacheable pin gets no cost row at all - .git/pin_costs.json still held 28 entries after I had run 25 pins. So cacheability and
cost are being treated as one fact when they are two, and a unit holding eight or nine uncacheable pins is priced at 96 s forever
and can never be repriced by the only act that would price it. That is a placeholder refusing the run that would replace it, and
it is the toolbox lane's file, not a red in this work.
What I did NOT do, and it matters more than the rest: I did not raise the window, I did not use STUDIO_ALLOW_OVERSIZE=1, and I
did not add anything to expected_red.txt. An allow flag on the record is how a guard stops meaning anything. The gate refused, the
refusal was reported with the measurement that contradicts it, and the push waits for the file that produces the placeholder.
Second toolbox file, found on the way: the first gate attempt ran from a git worktree and died with
NotADirectoryError: [Errno 20] Not a directory: '<clone>/.git/pin_cache.json.tmp'. commit.sh already resolves a worktree with
--absolute-git-dir, but scripts/pin_cache.py still builds its temp path from "$ROOT/.git", so no gate can complete from a linked
worktree. That is why the branch was moved into the real clone at /tmp/studio-toolbox, and the worktree is now only a place to
rebase.
Also corrected here: I reported core/test_quad_analytic.py as "missing" while measuring. It was my typo - the pin is
scripts/test_quad_analytic.py and it is registered there.

### NOT RUN is a third status, and the box is part of the verdict
test_jointpin.py needs a renderer. On a box without one it died inside run.py with a missing-package error, which the gate read as
RED - so a full-scope run could not complete on any box short one package, and a red everybody expects is a gate everybody pushes
through. Reading it as green instead would be worse: uninstalling a package would pass a gate.
So exit 6 now means NOT RUN. scripts/pins.py: status_for() maps 6 to 'not_run'; the run collects those pins separately from
regressions; the verdict over a set containing one reads PASS ON WHAT RAN, N NOT RUN, names each pin and prints its reason in full,
and the word ALL OK is never printed over a set that contains one. 6 and not 7 because 7 is the harness's killed bound, which is
recorded as a FLOOR and would poison the plan with a price the box invented.
The pin side: test_jointpin.py asks sheets.renderer_missing() before it builds anything, prints the reason verbatim as a
'NOT RUN:' line and exits 6; if the renderer IS present and the body does not render it still exits 1, because that is a run that
was wrong rather than a box that could not run. STUDIO_PIN_FORCE_NORENDER=1 forces the not-run branch on a box that renders, by
making find_spec lie about playwright and nothing else.
Observed, one core: renderer present, rc 0, ALL OK, 15 s at load 0.46; forced no-renderer, rc 6 with the verbatim reason, 0 s at
load 0.46; through the gate's own run_pin, status not_run with the reason carried; the verdict over a one-pin set containing it,
'PASS ON WHAT RAN, 1 NOT RUN: tools/studio_inspect/test_jointpin.py' with the reason and the box, rc 0. Requirement three observed
by giving the pin a renderer that exists and cannot render (STUDIO_CHROME=/bin/false): rc 1 and status red, not_run empty - the
distinction holds.
Plants: with the exit-6 branch removed, 8 of the pin's assertions fail; with the not_run verdict block removed, the PASS ON WHAT
RAN checks fail and ALL OK comes back.
And the verdict now names the box: 'BOX modal nproc 1 x86_64 AMD EPYC 9655 96-Core Processor py3.10.12'. A verdict is a property
of the machine as well as of the tree - this pin is green here and NOT RUN on the kernel lane's box - and a number whose machine is
unrecorded gets read later as a property of the code. Same gap as the cost store, which records the moment and never the machine.
Pinned by core/test_pin_notrun.py (14 assertions), including the end-to-end chain through run_pin and the verdict word itself.

### The NOT RUN arm, once, and the pins that need it
test_jointpin.py got the NOT RUN treatment and tools/studio_inspect/test_selfcontained.py, which has the same dependency, went
red instead - so the arm was a branch one pin happened to carry, not a thing the toolchain offers. It is now scripts/notrun.py:
a pin asks `notrun.missing('renderer')` (or a capability it registers with notrun.probe) and, when the answer is a reason, calls
`notrun.not_run(reason, what)` for the exit code and the two printed lines. One exit code (6), one prefix, one wording.
The rule the module exists to enforce: it answers AVAILABILITY only - a package that imports, a binary that exists - never whether
the thing worked. That is what keeps NOT RUN hard to reach. The standing proof is STUDIO_CHROME=/bin/false: the binary exists, so
the probe says present, the pin runs, and it goes red on its own evidence (test_jointpin.py: rc 1, not_run empty, observed
tonight). A probe that tried the work would turn a broken box into a box that "could not run", which is the hiding place this
status must not become.
Observed: test_jointpin.py adopted, ALL OK in 14 s at load 0.46-0.89; STUDIO_PIN_FORCE_NORENDER=1, rc 6, the reason verbatim,
now in the arm's single wording. core/test_notrun_arm.py pins the arm itself (13 checks): exit 6 and pins.status_for(6) agreeing,
first-reason-wins, an unknown capability raising rather than passing, the broken-binary-reads-as-present property, the verbatim
reason, not_run() unreachable without a reason, and a scan of scripts/pins.txt that fails if any registered pin prints its own
NOT RUN line instead of importing the arm (one documented exception: core/test_pin_notrun.py asserts how the GATE reads the words).

### The inventory: every registered pin with a box dependency, and what it does without it
RENDERER (playwright importable AND a Chrome binary that exists):
  tools/studio_inspect/test_jointpin.py            ADOPTED - NOT RUN, exit 6 (was red before 4c7c704d)
  tools/studio_inspect/test_lane_notes_render.py   uses the arm (on the notes-slot branch; adopted when that lands)
  tools/studio_inspect/test_selfcontained.py       RED today (ImportError traceback, rc 1) - the toolbox lane is fixing it tonight;
                                                   it must import the arm rather than copy the jointpin shape
  tools/studio_inspect/test_contract.py            SURVIVES this axis: its one renderer-dependent assertion prints a SKIP line and
                                                   the file is green - observed, STUDIO_CHROME=/bin/false, ALL OK, rc 0. It does not
                                                   ask the arm, and its SKIP is a silent skip, not a counted status
SCIPY (imported at module level by topo, formcheck1, joincheck1, so a pin that reaches one cannot even import):
  tools/studio_inspect/test_contract.py            RED: ImportError at topo.py line 3, rc 1 (observed with scipy shadowed)
  core/test_form1.py                               RED: ImportError at formcheck1 line 30, rc 1 (observed)
  and the same shape in every other pin that imports formcheck1: core/test_closure_rays.py, core/test_formcheck_selfx.py,
  core/test_formcheck1.py, core/test_sheet_min_chunked.py, core/test_verdict_arm.py, core/test_kernel1.py, core/test_form2.py,
  core/test_nesting_depth.py, and core/test_joincheck1.py (joincheck1 + joincheck_mesh1). 11 registered pins in total.
NOT PINS, so they cannot break the gate, but they die red if run by hand on a box without the capability:
  tools/studio_inspect/test_articulation.py, tools/studio_inspect/test_jointkind.py (both drive a real browser; ~20 s and ~66 s).
The count is 14 registered pins with a box dependency: 3 on the renderer axis (2 adopted or adopting, 1 with the other lane) and 11
on the scipy axis, none of which ask the arm yet.
### A probe that reports on another lane's files must name the tree it read
I flagged renders/desk_chair/inspect/desk_chair_inspection_sheet.png as an untracked stray in the chair lane and said it was
"not in my commit". It was not in my commit, and that is all my clone's `git status` could tell me: the file was there because
my own probe wrote it (803,389 bytes, sha256 0732705c), and the chair lane's file at that path is a different one (912,686
bytes, blob a634b1ce) from a commit that has not been pushed. Both statements were true and the way I made mine was wrong -
"not in my commit" read as "not in the repo", and it nearly cost the chair lane a decision it did not need to make.
The rule this buys: a probe that reports on files outside its own lane prints the tree it read them from and whether the file
is tracked at HEAD there. A working directory is not a commit, and a path is not a file. Same defect as a verdict that does not
name the box: the number is right and the reader still cannot tell what it is a number about.

### The sheet's notes slot: the calling lane's qualifier, verbatim, or absent
The chair lane had a qualifier that had to sit beside the hub+arm fillet numbers - surface exact to 0.02 mm, depth not
certified in the last ~5 degrees of the arc, mesh unaffected - and nowhere to put it: the caption is composed inside
tools/studio_inspect, the desk-chair path passes no string, so the qualifier lived in the manifest and the log while the reader
looked at a sheet that did not carry it. That is the same class as tonight's other defects: the sheet printed what the tool knew,
not what the lane knew.
`run.py --notes TEXT` (repeatable) is now that seam. The note prints verbatim under the caption of both sheets, one line each,
under a label that says it is the calling lane's and that this tool did not check it against the body - a qualifier that reads as
a property of the body would be a claim the tool did not make. A line wider than the sheet is REFUSED (exit 2, measured width,
before any artifact is written, before the renderer is even looked for) and never wrapped, truncated or squeezed; a supplied
newline is the caller's own line break, not a re-flow.
Seen failing first: on 4c7c704d the seam does not exist, so a supplied note is SILENTLY DROPPED - three runs of the old tool over
the same body (no note, the real qualifier, a 500-character note) all returned 0 and all wrote the same sheet,
sha 1c44ad08af8e5a14, with no chunk and no line in the log. That is the defect the slot closes, observed rather than argued.
Silence, measured three ways: the new tool with no note writes sha 1c44ad08af8e5a14 - the SAME BYTES as the old tool over the
same body and manifest, not merely the same layout - the printer is also checked against a frozen copy of itself from 4c7c704d
over five P bodies, and there is no chunk and no band to find. With the qualifier supplied the sheet is e0171dbfe8bd4465, 46 px
taller (one 22 px label and one 24 px line), and the body pixels are identical: the note is added above the body, never over it.
Both sheets, one core: the render pin runs the real tool twice over renders/selfmade/cube in 15 s at load 0.32.
Pinned by test_lane_notes.py (20 checks, 0.4 s, renderer-free) and test_lane_notes_render.py (12 checks, 15 s, NOT RUN on a box
with no renderer).
