# Reading a score1 number

One page, for every agent quoting a score. A number that is not used the way this page says is not a comparison.

## What the number is

A 0 to 100 similarity between ONE render and ONE reference photograph, after both silhouettes are cropped to their
bounding box and scaled to a common size. It is not a quality score and it is not closeness to "a real tree". The
reference photo is a yardstick, never source data.

Five weighted terms, summed:

| term | weight | what it measures | what it cannot see |
| --- | --- | --- | --- |
| silhouette | 0.28 | 0.55 x IoU + 0.45 x exp(-chamfer distance), bounding boxes aligned | holes fully enclosed by the subject; whether mass sits on the trunk or on a limb; anything inside the outline |
| edge | 0.20 | density, strength, distribution and orientation of gradients | which edge is which; a busy interior can match a busy reference by luck |
| colour | 0.17 | luminance and chroma distributions, palette overlap | where a colour sits; the right palette in the wrong places still scores |
| fine detail | 0.20 | agreement of detail energy at 1, 2, 4, 8 and 16 px | whether the detail is the right kind of detail |
| layout | 0.15 | 3x3 mass correspondence, centroid offset, row and column profiles | misplacement inside a block |

The weights are guesses, not calibrated to human judgement. They are printed on every panel. They are never tuned to
move a number.

## Lines that are reported but are NOT in the number

- **Band profile.** 20 horizontal bands, BAND 1 IS THE TOP. Mean error, relative error, the worst band. Diagnostic.
  Use it to aim at a height, not to score.
- **Porosity.** Reference free. The percentage of the silhouette that is background fully enclosed by the subject,
  plus a hole count. The reference photo's own value could not be measured reliably, so no target value is claimed.
- **Base line.** `low_mass` is the widest single run in the lowest quarter, with the height where it occurs and
  whether it sits on the trunk centreline or is a limb beside it. `trunk_width` is the median width of the run that
  contains the base centreline. A limb and a base need different fixes, so the line says which one it found.
- **Part grid.** The same terms per 3x3 cell, with the weakest cell named.
- **Hints.** Plain sentences for the weakest terms.

## What the number cannot see

1. Enclosed holes. The silhouette term is blind to a hole inside the subject. Read porosity for that.
2. Style. A stylised but self-consistent render scores low against a photo. That is not a defect in the render.
3. Background. The mask is the subject. The background is ignored except where it changes the mask.
4. Absolute value. 63 against 60 is not "three points of work". Orderings and large gaps carry meaning; small gaps
   do not.
5. Small samples. Two reference photos and guessed weights, so a 1 or 2 point gap can be noise. This caveat stays in
   the LOG and it is not going away.
6. Anything the five terms do not measure: structure, story, whether the object is correct.

## A flat overall is not "no progress"

The overall is a weighted sum, so two large opposing term swings can cancel. When the overall is flat but the terms
moved, the structure changed and the score did not, and the terms are the finding. Pass 29 against tree_v3 is the
example on record: overall +0.3 while silhouette moved +7.0, layout +12.3 and edge -8.6. Reading that flat 0.3 as
"nothing happened" would have stopped the work that was working. Quote the term deltas whenever they disagree with the
headline.

## Which comparisons are valid

Valid, all at once: same scorer id, same reference mask, same crop and camera framing, and both renders scored in the
same pass.

- A delta must survive the frame sweep. I score at 320, 384 and 448 and quote the spread beside the delta. Tree
  renders have come back with spreads up to 1.1 points, so a delta under about 1.5 is inside the noise.
- A mask change restates the number, and the restatement goes in the LOG with its reason. Bike: 72.3 with the ground
  shadow in the mask, 70.8 without it. Both numbers are on record.
- Identify the render by its content, not by its file name. Files under `engine/renders` are overwritten by later
  passes, so the same name can be two different pictures a few minutes apart: `engine/renders/tree_v3_full_three4.png`
  scored 57.3 at 13:14 on Dec 4, while the frame carrying that name an hour earlier read 59.2, because the roots had
  changed. Quote the pass number or the file hash with the score.
- Different render resolutions are not a difference in the model. A 900 px frame against a 1500 px frame is checked
  by downscaling the larger render to the smaller subject scale before any conclusion is drawn.

Not valid, at all:

- Across scorer ids. Any change to the scoring code moves the hash. Numbers compare only inside one id, and every
  number is quoted with its id.
- Across reference masks, or against a number quoted before a mask change.
- A margin sweep on two separate files. `--margin` applies to pair mode only, where it crops a glued side by side
  before splitting. For separate files quote the frame sweep instead.
- Averaging views. Multi-view reports each view separately and the headline is the worst view.
- A render against a number quoted for a different camera.
- A number produced from a crop the operator chose by eye, against one produced with a registered mask. If you crop
  by hand, say so and say where the crop was.
- Any number whose run printed a COMPOSITE warning, until the cut is checked. A real seam sits on the cut
  boundary; a plain background strip inside a panel can trip the same warning falsely (the building 3-view sheet
  does, at columns 663 to 843, which is empty background). Check the columns before throwing the number away.

## How to get a number

    python3 scripts/score.py --ref REF.png --ours RENDER.png --size 384 --out /tmp/out --json

REF is the reference panel cropped to a single view. For a photo reference add `--ref-mask` with the registered mask;
`scripts/make_mask.py` builds one. Pass `--json` and read `overall`, `metrics`, `bands`, `porosity`, `base`, `parts`,
`hints` and `scorer`.

For a glued side by side, pass the sheet itself plus `--cuts`, and put the cut on the FAR edge of the gutter. A cut
through the middle of a gutter leaves gutter pixels in the render panel, which becomes a dark band on its left edge and
moves the number: the bike reads 70.8 with the gutter excluded (panels cropped 0..900 and 926..1800 of a 1800 px sheet)
and 72.4 when the split is taken at 0.5. 70.8 is the record. When in doubt, crop the two panels yourself and pass
`--ref` and `--ours`. Do not combine `--margin` with `--cuts`: the margin crops first and the cuts are then fractions
of the cropped image, so the split lands in the wrong place.

Registered masks live in `docs/refmasks/index.json` and each one has an id of the form `name#hash`, printed on every
run as `ref_mask_used`. When you pass `--ref-mask` yourself the run prints `given` instead, so say which registered mask
file you passed. Current: `tree_ref#6a6d00df`, `bike_ref#8cd4a03d`, `building_ref#94d56377`. Each mask is
stored at ten uniform margin crops and the stored mask is cropped by the matched margin, so a mask and a render from
different margins still line up.

## Rules I keep

- Never tune weights to improve a number.
- Every change bumps the scorer id and gets a LOG entry, with the old and the new value side by side.
- The overfit caveat stays in the LOG: the reference set is tiny, so the weights are unvalidated.
- A number is quoted with its scorer id, its mask id and its camera.

## Known false-positive classes
- Dot-stipple inflation (recorded Dec 4, tree pass 32->33): sparse point sampling on a surface that should read smooth renders as isolated dots; the dot edges inflate the edge and colour terms (removing the stipple cost about -1.8 overall, so dots were worth about +1.8 of artifact). The fix belongs in the sampler (area-uniform points, sample1), not in the geometry. A score drop from removing stipple on a smooth-class surface is the scorer rewarding an artifact; keep the clay read as the yardstick there.

(Measured since: of that 1.8, the speckle field alone is worth 1.31 points; the remaining 0.54 is the twig geometry that also changed between those two renders. See the next section.)

## The score pays for sampling sparkle, and it cannot be corrected from the image

A renderer that splats one disc per vertex on a sparsely sampled surface leaves a field of bright specks at the
sampling scale. They are the sampling, not the object, and the score pays for them.

Measured, not argued (Dec 4, score1 v1.6 #02d9389e, reference `tree_ref#6a6d00df`, 384 px frame, one pass):

    renders/tree_p32 (sparse, speckled)        62.96
    renders/tree_p33 (same scene, clean)       61.11
    p33 + p32's speckle field at 1x density    62.42   (+1.31 overall: edge +2.3, colour +4.4, fine +0.5)
    ... 0.25x  61.48 (+0.37)    0.5x  61.77 (+0.65)    2x  63.87 (+2.76)

The pay-off scales with density and repeats under a second random seed, so it is the artifact and not the draw.
Reproduce with `python3 scripts/speckle.py --dose renders/tree_p32_1d093454.png --into
renders/tree_p33_de2979db.png --ref ... --mask docs/refmasks/tree_ref.png`.

Most of that pay-off is TONE, not edges: the bright specks move the luminance histogram toward the reference's. That is
why a correction aimed at high-frequency energy would miss it.

No correction ships, and the reason is measured. Five tests that would each have to work, none of which does:

1. Spectral peak at a lattice frequency: the speckled render's high-frequency spectrum peaks at 1.3x its median, the
   clean render's at 1.6x. The artifact is broadband, so there is no lattice frequency to notch out.
2. Connected-component size: 95% of edge pixels in both renders belong to components of 20 px or more. The specks are
   chained along twigs, not isolated.
3. Median filter: a 3x3 median removes 3% of the speckled render's edge pixels.
4. A common coarser scale: blurring BOTH sides at sigma 1.0 / 1.5 / 2.0 leaves the gap at 1.99 / 1.93 / 1.86 points
   against 1.85 raw. Tone survives a blur.
5. A threshold on bright-thin-feature density: the speckled render measures 7.1% of the frame, the clean one 5.0%, and
   the reference photo 34.3%. Clean and speckled overlap, and the photo is the speckliest of the three, so any
   threshold that fires on the artifact fires harder on the reference.

So: a gap of about 1.5 points or less can be entirely sampling sparkle. Before believing such a gap, run the dose test,
and fix the artifact where the sampling is decided.

`core/speckle1.py` holds the measurement (`stats`, `despeck`, `add_from`) with its own test
(`python3 scripts/test_speckle1.py`), and `scripts/speckle.py` is the command line. Both are diagnostics: no term, no
weight and no score changed when they were added, and the scorer id stayed `v1.6 #02d9389e`.

## Form and texture are reported separately, always

One number over five terms cannot say whether a difference is shape or surface, and that confusion cost three passes in
one session: the tree's dot stipple, the sunflower's dark gradient and the fox's ground shadow were all texture
differences read as form differences. So every score is reported as two numbers:

    FORM      silhouette (IoU + boundary distance), layout (10x10 mass correlation, centroid, fill, row/column
              profiles), the 8x8 edge DISTRIBUTION correlation, and the fine term's per-scale SPATIAL AGREEMENT
    TEXTURE   edge density, edge strength, edge orientation mix, the colour term (luminance histogram, palette, mean
              dE), and the fine term's energy ratios

No weight changed. Each component keeps the weight it already had, so the overall is exactly

    overall = 0.58 x form + 0.42 x texture

because 0.58 and 0.42 are the weight mass in each bucket at the current weights. The panel prints both, and
`python3 scripts/formtex.py --ref R --a A --b B [--mask M]` prints them for two renders and decomposes the gap.

### Why the split matters: texture is the number a photograph always wins

The tree reference photo is the speckliest image in its own comparison: 34.3% of its frame is bright thin features,
against 7.1% for the speckled render and 5.0% for the clean one. So the scorer does not reward an artifact as such. It
rewards "has texture like a photograph", and a clean procedural surface loses that on every scene. Five candidate
corrections were built and measured and all failed for that one reason: any threshold that fires on our sparkle fires
harder on the ground truth (numbers in the sampling-sparkle section above).

That makes the rule structural rather than a caveat:

    A difference carried by texture is a statement about detail and tone, not about the object's form. Ignore it
    rather than correct it, because the instrument is measuring how photographic the render looks and we are not
    making photographs.

### What the split says about the tree, pass 32 vs pass 33

    p32 (sparse, speckled)   overall 62.96   FORM 63.1   TEXTURE 62.8
    p33 (clean)              overall 61.11   FORM 62.2   TEXTURE 59.6
    gap +1.85 = form +0.50 (27%) + texture +1.35 (73%)

Form is 0.87 apart, inside the noise band: the same shape, the twig change having moved the silhouette by less than a
point. Texture is 3.21 apart, and the dose test says the speckle field alone is worth 1.31 of the 1.85. So these two
renders are the same form, and once the sparkle is discounted, the same texture: the raw gap is a texture difference
that the artifact supplied.
