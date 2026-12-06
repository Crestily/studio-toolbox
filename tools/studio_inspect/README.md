# studio_inspect — build-hash-linked inspection artifacts

One general tool. Given a GLB with one node per region plus a `provenance.json`, it writes
three artifacts that all carry the same build identity: the GLB itself, a five-view clay
sheet, a geometry inspection sheet, and one self-contained offline HTML viewer.

No per-model code. Every model-specific thing (view, cut, colour, label) is a viewer
capability, not a branch on the model's name.

## Run

    python3 run.py <provenance.json> <outdir> [--name NAME]

The tool validates the pair first. On any contract violation it prints the violations and
writes nothing (exit 2). Otherwise `<outdir>` gets:

    <name>.glb                  copy of the mesh the artifacts were built from
    provenance.json             copy of the manifest
    <name>_viewer.html          one file, no network, no external assets
    <name>_clay_sheet.png       Front, Side, Rear, Top, Three-quarter, one scale and camera
    <name>_inspection_sheet.png wireframe, edge display, part boundaries, cutaway, sections,
                                connected components, dimensions x3, proportions table,
                                feature visibility, provenance of every region
    <name>_inspection.json      every number on the sheet, machine readable
    <name>_artifacts.json       sha256 + byte size of every artifact, plus the build block

Needs Python 3 with numpy and Pillow. Rendering the sheets also needs the `playwright` Python package
(`pip install playwright`) and a Chrome binary at /usr/bin/google-chrome (or set STUDIO_CHROME). scipy
(`pip install scipy`) is needed for joint-contact detection, and the repo-root DEPENDENCIES.md lists all three.

scipy is NOT optional and has no fallback: if the contact check cannot run, `run.py` exits 3 naming the package
and writes no artifact, because a sheet that reports "no joint contacts" without having run the check is a
clean-looking sheet with a hole in it. That is a deliberate refusal, not a missing feature.

playwright is imported only when a sheet is drawn, and `run.py` checks for it and for Chrome right after the
contract validation and before any artifact is written: a missing renderer exits 3 with a message naming what
to install, and a manifest with a contract error still reports that error on a box with no renderer (exit 2).

### The notes slot: a qualifier from the calling lane

    python3 run.py <provenance.json> <outdir> [--name NAME] [--notes TEXT ...]

A lane that owns a body knows things about it this tool cannot measure - a fillet exact to 0.02 mm, a depth not
certified over the last 5 degrees of an arc. `--notes` is that lane's seam: the string is printed VERBATIM under
the caption of both sheets, one line each, under a label that says whose note it is and that the tool did not
check it against the body. Repeatable; a newline inside one occurrence is a line break, not a re-flow.

Two rules, both deliberate:

* VERBATIM. A line too wide for the sheet (2200 px, measured at the drawing font) is REFUSED with exit 2 and its
  measured width, before anything is written. It is never wrapped, truncated or squeezed: a qualifier mangled by
  the renderer still looks present, and a reader cannot then tell it from one that was never supplied.
* SILENCE IS SILENCE. With no `--notes` the sheet carries no band, no empty line and no `studio.lane_notes` chunk,
  and is byte-for-byte the sheet the tool drew before the slot existed. A blank band would read as "nothing to
  qualify"; an absent one reads as "nothing was supplied", and those are different facts.

The note is not a claim by this tool and is not counted as one: the manifest's own notes still print in amber
under it, and `_inspection.json` is unchanged.

## Joints: a kind and an axis

A joint is a node with a declared range. It also needs to say WHAT it does and WHICH line it does it about, and the
articulated path used to assume both: a rotation, about one letter x, y or z. That assumption failed twice on one body.
A gas column translates 0 to 0.100 m along z and could not be expressed at all; four caster rolls are horizontal
tangents 72 degrees apart, which no letter can name, so four wheels could not be driven.

`write_glb(..., joints=[{'name', 'parent', 'pivot', 'kind', 'axis'}])`:
  kind   'revolute' (turns about a pivot) or 'prismatic' (slides along a line). Omitted means undeclared, and nothing is
         written into the file about it: a joint that says nothing about its axis is not a joint about y.
  axis   a letter x/y/z, or a direction [x, y, z]. Both are in the body frame (z up, metres), the frame the regions are
         given in, and a direction is normalised on the way in. A prismatic joint with no axis is refused by name.

The declaration normally lives in the spec table, not the GLB: `<node>.joint_range` with `unit` and `motion` says the
kind (a range in m or mm is a slide, in deg a rotation), and `<node>.joint_axis` carries either a letter or a triple.
The viewer turns a revolute joint about its axis and slides a prismatic one along it, prints degrees for the first and
millimetres for the second, and a range in metres marked "rotation" is refused as a contradiction rather than guessed at.

Proven in the real page by test_jointkind.py (a browser, about 66 s for four bodies, not a pin): a slide of 100 mm
matches the closed form to 1e-5 mm at three poses, a joint about the 72-degree caster axis matches Rodrigues to 1e-5 mm,
a world-axis joint is unchanged to 2e-5 mm, and the same body declared as a rotation is caught 331 mm out.

## Contract

`provenance.json`, schema `studio.provenance/0`:

    build   {commit, tree_clean, mesh, mesh_sha256, spec_table, gate, gate_refusal[]}
    parts   [{name, region_ids[]}]
    regions [{id, part, state: user|rule|assumed|unresolved, rule, confidence, note, location}]

Rules the validator enforces:

- every GLB node name must be a region id, and every region id must be a node, except
  unresolved regions, which must have NO node (an unresolved region may not render as
  solid geometry) and must still be listed in a part.
- `mesh_sha256` must match the real file.
- a closed gate may not carry unresolved regions; a gate that is open must not claim to be.
- `location` is where an unresolved proxy may be drawn. `null` means listed only: the
  sheet says "no geometry, not locatable" and no box is invented.

## Bodies in `out/`

`cube`, `cylinder`, `cube_hole`, `shade` — four self-built bodies used to prove the
pipeline end to end, not models from any scene. `shade` is a lamp-shade stand-in: open at
the bottom, closed at the top, 5 mm wall, one unresolved region, one real cavity you can
look into with the cutaway and the Cut slider.

`shade.py` and `orient.py` are the sample builders; `samples.py` builds the first three.

## Writing an articulated body

`glbio.write_glb(path, regions, extras=None, joints=None, attach=None)`. `regions` stay in the built world frame (z-up metres).
Without `joints`/`attach` the body is flat: one root node per region, and nothing can carry a slider. With them:

    joints = [{'name': 'j1', 'parent': None, 'pivot': [x, y, z]}, {'name': 'j2', 'parent': 'j1', 'pivot': [...]}]
    attach = {'link1': 'j1', 'link2': 'j2'}      # region id -> the joint it hangs under

Each joint is a transform node (no mesh) at its pivot, parented as given; each region's mesh node hangs under its joint with
its geometry stored in the joint's frame at the built pose. The reader composes the chain back to the same world vertices
(1e-8 m), and the viewer turns a link about its own pivot with every descendant carried by the parent chain. Declare the joint
by its node name in the spec table (`j1.joint_range`, `j1.joint_axis`). Bad chains (unknown parent, cycle, non-finite pivot, a
joint named like a region, an attach to nothing) are refused by name. `test_articulation.py` drives the real viewer on a
two-link body and compares every vertex with independent forward kinematics (about 60 s on a one-core box, not a pin).

## Known limits

- The GLB is stored y-up; the reader converts back to z-up for analysis and renders.
- Standard views are fixed: front = camera on -y, side = +y is rear, top = +z,
  three-quarter = +x/-y.
- A section only shows an opening the mid plane actually crosses; the sections panel says
  so, and the cutaway covers the rest.
- The cutaway cap is drawn with a stencil pass, so it works at any Cut slider position and
  needs a WebGL context with a stencil buffer (all current browsers have one).
