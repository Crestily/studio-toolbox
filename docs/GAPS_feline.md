# Gaps a feline exam found in the general engines

An exam, not a product. `scenes/feline.py` is one parametric scene (26 bones, every length written at lion scale,
`FSCALE` multiplies every length including the mesher voxel and the cameras). The animals are the instrument; the
findings below are the deliverable. Every number was measured in this repo, and none of the findings is about lions:
each one is a general engine behaviour that any subject would hit.

Status: body and head built in clay, lion at `FSCALE=1`, cat at `FSCALE=0.25` (same numbers, `h` scaled with the
subject). Four near-orthographic views each, `scripts/ortho_sheet.py`. Mane built and measured
(`scenes/feline_mane.py`). No scorer run.

## The rule this exam ends on: any length in metres is a scale bug

Third instance in two days, so it is a rule and not an incident. A length written in metres anywhere in an engine is
invisible at the size the engine was tested at and wrong at any other size.

| where | the length | what it does at another scale |
| --- | --- | --- |
| `skin1.Bone.ds` | 0.004 m, and `_tangent()` smooths +/-3 samples | skull joint reads 174.6 deg instead of 67.7 at quarter scale; shoulder 34.3 instead of 29.0 |
| `Network.bounds(pad=)` | 0.02 m | 2 cm of empty grid on a 32 cm animal, 4.5% of its length |
| mesher cell | `h`, passed by the caller | silently wrong if the caller forgets to scale it |

The tangent drives the joint angle, which drives the fillet gate and the branch/chain decision, so the *blend* changes
with the subject's size. Enforce it the way the skinning agent enforces its bone rule: make the absolute form
impossible to express. A `Bone` that cannot be constructed without a relative `ds` cannot get this wrong. Documented
is not fixed.

And the scale test read the other way: the engines DID survive the change - 1/64 in volume, no new artifacts, no lost
joints, the same blends at a quarter size. That is the answer the test was built to give, and the fault above is what
it found instead.

## 1. A fillet derived from radii, not from curvature, is tangent to a cone

`skin1` sets `rho = fillet * min(parent radius, child radius)` at the joint and returns the distance to an arc of that
radius tangent to both surfaces. The arc is tangent to the *sections*, not to the surfaces, wherever a section is
changing rate at the junction.

Measured, one junction, one number changed (limb root taper on/off), `h=0.012`, same skeleton, same camera:

| joint | root taper on | root taper off |
| --- | --- | --- |
| forelimb root -> trunk (shoulder) | 45.6 deg | 15.1 deg |
| hindlimb root -> trunk (hip) | 55.5 deg | 14.2 deg |

A limb that leaves a body thick and narrows inside the mass - the normal way to bury a shoulder - is exactly the case
that breaks it. The workaround (a flat, unburied shoulder) is the wrong trade: the animal needs the mass.

Required fix: the blend radius comes from the local curvature of both surfaces at the junction, or is declared by the
caller, with the radius-derived value as the default.

## 2. A blend can never exceed the part's own thickness

Same rule from the other side: `rho = 0.75 * min(rp, rc)` means a thin member gets a thin blend. An ear blade
0.015 m thick against a 0.10 m skull gets a 0.009 m fillet, so every thin thing - ear, fin, horn, leaf, wing
membrane - is joined with a visible line, at every size.

Required fix: the blend radius is a declared quantity with the derived value as its default.

## 3. `core41.curve1d` is not a function of u

`curve1d` smooths by running a 3-tap filter over the array it is handed, so the value at a given u depends on how many
points were evaluated in that call. Same knots, `u = 0.5`:

    101 samples   0.1734782608695652
    401 samples   0.1734782608695652
      9 samples   0.18268335240274597

3% of a 0.285 m profile. `sweep_field` evaluates the section in batches whose length varies, so the same section can
come out different between two runs of the same scene. A general tool that returns different values for the same
input depending on batch shape is nondeterministic. Escalated by main.

Workaround in the scene: `scipy.interpolate.PchipInterpolator` (C1, shape-preserving, a true function of u).

## 4. No `cap_depth` through the skeleton

`core41.sweep_field` has `cap_depth` (a blunt end instead of a full half-ellipsoid). `skin1.Bone` and
`skin1.Network` expose `cap` but not `cap_depth`, so every bone ends in a bulbous dome. A feline muzzle needs a blunt,
nearly vertical nose; there is no way to get one without editing core.

## 5. A bone cannot rejoin a surface it left (topology limit)

The network is a tree. The zygomatic arch is a bail - it leaves the skull and meets the muzzle - and so is a rib, a
jaw ramus, a hoop, a handle. Each has to be faked by burying an end inside another mass. Named here so nobody
discovers it while building a rib cage.

## 6. The skeleton's path step is an absolute length, so joints change with subject size

`Bone` defaults `ds=0.004` m and `_tangent()` smooths over +/-3 samples of that path. Left at the default, the same
numbers at quarter scale give a different joint: skull joint 174.6 deg instead of 67.7, shoulder 34.3 instead of 29.0.
The tangent drives the joint angle, which drives the fillet gate and the branch/chain decision, so the *blend* changes
with the subject's size. Same class: `Network.bounds(pad=0.02)` is an absolute 2 cm of empty grid on a 32 cm animal.

Required fix: a length either comes in subject-relative units or is derived from the subject's extent. The scene here
scales `ds` by hand (`FDS=0` reproduces the fault).

## 7. A joint's crease number cannot be read without a mask

A measuring instrument needs the same test as a feature: it must fail when the thing it measures is absent. Third
instrument in one day to report a true number about the wrong object.

`skin1`'s crease diagnostic took a max over a ball of 1.2 joint radii. On a head where the jaw, arch and ear roots all
sit inside that ball it reports the worst of all of them: the same ear joint read 60.7, 170 and 175 deg on three builds
that differ elsewhere, and the neck joint read 49.6 deg where the real neck crease is 10.2. Fixed in the scene's
diagnostic (mask to the ball AND to the two bones' own paths, and name the joint), but the same trap sits in
`join1.junction_report` and in `scenes/skin_horse.py`.

## 8. The fiber engine can coat a surface; it cannot make a mane

A mane is a volume of hair with its own silhouette and it is the largest shape on a male lion's head. `core/fiber1.py`
places roots with `place_roots(V, F, ...)` - on a mesh - and grows each strand from its root along a comb direction
with gravity droop, so every hair point is at most one strand length from the skin. Built as strongly as the engine
allows (two layers, per-root length, comb tilted 38 deg out and back, gravity 0.55, clumping, 14k strands/m2,
`scenes/feline_mane.py`):

    hair points sampled    82,994
    distance to skin       median 0.032 m   p95 0.090 m   max 0.161 m
    the length asked for   0.150 m

Max distance to the skin equals the strand length, by construction. So the mane's outer boundary IS the skin's
boundary offset along the growth direction: its silhouette is a function of (neck surface, length, gravity) and not of
the mane. Visually it reads as a shaggy cape - long locks, a ragged fringe, a fur cap on the skull, the face swamped -
which is a coat on a neck, not a mass beside it. A real mane overhangs the shoulders as a solid volume, hangs below the
jaw, and frames the face; none of those are reachable by choosing roots, length, comb and gravity, because all four
only ever produce an offset shell.

What is missing, in one sentence: **a root field that can be placed in space rather than on a surface, and a target
surface for the hair mass so that its outer boundary is authored rather than derived.** The same capability is what
grass that stands off a hillside, a beard that hangs from a chin, feathers with a leading edge, and any fur silhouette
that is not the body's silhouette will need.

Secondary, same scene: there is no collision between hair and body by default (a `keep_out` field exists and is
opt-in), and no way to say "leave this region bare" other than the root mask, so the face cannot be framed - the hair
covers it.

## Fixed during the exam (core changes, general)

- `core/cam.py`: `_cam` takes an up hint and falls back to another axis when the view direction is parallel to it.
  Before this a plan view normalised a zero vector, returned NaN and rendered an empty frame, so no subject could be
  looked at from directly above. `shade1` and `core16` pass `cam.get('up')`.
- Authoring: a section profile built by linear interpolation makes the swept surface piecewise-ruled - flat panels with
  a hard crease at every knot, which reads as a low-poly mesh rather than a coarse h. Profiles must be C1.
