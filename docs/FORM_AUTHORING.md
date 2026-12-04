# Universal Form Authoring: design (form1.py not yet written; next run starts at test 2 below)

Rule: no object-specific tools. The toolbox is the product, objects are exams. Judge every shape with `scripts/formcheck.py`
(six clay views, sections, creases, folds) before calling it done.

## One system: a Mass is a spine plus keys

A Mass = a spine (smooth 3D curve, any shape including a helix, rotation-minimising frame) + a list of KEYS along it. A key is
`(u, outline modes, size w/h, roll, offset)`. The surface is the field of `sec(u, theta)` blended from the neighbouring keys.
Editing = change one key (move, resize, reshape, roll); the field is rebuilt from the keys, nothing is recreated.
Two masses on a shared spine are one Mass with more keys, so they have no seam. Masses on separate spines meet through the fillet
union (known plateau of 50 to 68 deg at the root, see FORMCHECK.md).
Mass authoring = a spine and two keys. Cross-section authoring = more keys. A tower envelope, a ribbon and a limb are the same object.

## The outline is stored as Fourier modes (primary representation; the polygon is derived from them)

r(t) = a0 + sum_k a_k cos(k t - p_k). This is the section vocabulary, not a storage detail: a keel is a low-order cosine bump, a belly
is a flat region (a clipped mode), a cutting edge is a high harmonic with a phase, a spine ridge is a narrow bump at the top. Each
is a few numbers, so a designer asks for them by name and the blend is defined mode by mode.

## First test, run before any code (scripts/blend_roll_test.py): what happens to a keel when two keys differ

Round body with a keel (6 modes). Blend between key A and key B whose keel sits `roll` degrees away. Keel height at the middle of the
blend (ideal 0.242, constant):

| blend | roll 30 | roll 90 | roll 180 | what it does |
| --- | --- | --- | --- | --- |
| A: radius per angle (polygon, r(theta)) | 0.191 | 0.113 | 0.115 | keel melts to half, then regrows; angle stays at 0 then jumps |
| B: modes, phase blended per mode on the shorter arc | 0.223 | 0.124 | 0.116 | no better: each mode wraps on its own, so high modes do not turn with the low ones |
| C: roll is a separate number on each key | 0.242 | 0.242 | 0.242 | keel keeps its height and travels 0 -> roll |

Finding: phase-aware blending of modes does NOT create a rotation out of two shapes. It cannot, for a feature at 0 deg in one key and
90 deg in the other is two different features, and the honest blend is a cross-fade (A and B behave alike there). Rotation has to be an
explicit number on the key (variant C: shape blended in the key's own frame, roll blended as an angle, mode k turned by k x roll).
So the design is: key = shape modes + roll; modes blend linearly in the key frame (a keel on one key and none on the next FADES, it does not
step); roll blends as an angle. Open: whether the kernel's own interpolation can take a per-key roll (question with the kernel agent).

## The general finding (not specific to keels)

A blend can only cross-fade between features that are the same feature. Two features that differ by a rotation are not one feature moved,
they are two features, and no interpolation scheme can tell a rotation from a change of shape. Anything that is a rotation must be carried
as its own declared number. Phase-aware blending of modes was tried (row B) and does not rescue it. Same lesson as a tree level inferred
from depth, or a silent sampling default: a value nobody declared, trusted downstream. Do not try phase-aware blending again for this; if it
is tried, run `python3 scripts/blend_roll_test.py` first and beat row C.
Layer boundary: if the kernel's keys carry a roll, use it; if not, the roll lives in `core/form1.py` and the kernel stays dumb. The layer is the
same shape either way.

## Face targets, with their derivations (so nobody inherits a number from nowhere)

- visible neck length / head height: now 0.67 on face p11 (0.151 m / 0.227 m, from the width-by-band table). Target 0.30 to 0.39: a
  23 cm head has about 7 to 9 cm of visible neck.
- width of the lowest mass / head width, front view: now 0.59 (0.098 / 0.165). Target 2.0 or more: biacromial breadth over head width is
  about 2.5 to 2.6 in an adult, so 2.0 is conservative and in the right direction.
Both anatomy figures come from the project lead's message of 4 Dec 2026 (not measured from a reference image here), the model
measurements come from `renders/formcheck/face_p11_report.txt`.

## Test plan, in order

1. Key interpolation under roll (done above, finding recorded).
2. A Mass with three keys that is not an object; edit one key; `formcheck --against` difference sheet shows the edit and nothing else.
3. Two masses on a shared spine, one with a keel and one without: the keel must fade, not step. Measured with formcheck: no fold-back,
   no crease above the threshold at the junction, section area progression without a step.
4. Double-curved freeform surface test (continuous surface, real double curvature, no flat panels), four views plus sections.
5. Spatial deformation last: a warp multiplies every bug already present.

## Known refusals

`formcheck` refuses crease, fold-back and pinch numbers on any mesh that is not a closed manifold. The flower mesh is a known refusal
(petal bases collapse to zero width: 158 non-manifold edges after welding, 1132 fold edges), and so is the first tree pass (424 boundary
edges, 8 non-manifold, 7 of 1963 components open). The flower itself is point splats, the mesh exists only for the petals.
