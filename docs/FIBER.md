# fiber1: procedural fiber engine (guides, interpolation, clumps, layers)

`core/fiber1.py`. General: nothing in it names a subject. A coat is a list of layer dicts of numbers.

## The pipeline (the six-step groom spec, one function per step)

1. **Guide curves on the surface** — `place_roots(V, F, density, mask, blue, seed)`: area-uniform roots via
   sample1 (R2 low-discrepancy per triangle), optional blue-noise minimum spacing, `density` scalar or a
   callable `(P, N) -> per-m^2` map, `mask` callable to keep roots out of regions.
2. **Growth direction relative to the surface** — combs: callables `(P, N) -> unit dir`. Helpers:
   `comb_normal()`, `comb_dir(d)`, `comb_tilt(angle, toward)` (a comb stroke across the surface),
   `comb_blend(c1, c2, w)` (w scalar or callable, so direction zones blend).
3. **Strands between the guides** — `between(guides, roots, k=3, sharp, frizz)`: each strand blends the k
   nearest guides' shapes with 1/d^sharp weights. Simulate few, interpolate many: the test coat grows
   2,239 guides and interpolates 78,621 strands from them.
4. **Length, thickness, density control** — per layer: `length`, `width`, `density`, each scalar or a
   callable `(P, N)`, so all three can change with location.
5. **Clumping** — `clump(curves, clump_curves, strength, power, keep)`: strands pulled toward their nearest
   clump guide with weight rising to the tip; the strand's own offset fades as (1-t), so a clump closes to a
   tuft. `keep` leaves flyaways. `clump_centers(guide_roots, n_centers=, spacing=)` picks centers.
6. **Direction and curvature change with location** — every growth parameter (`comb`, `gravity`, `wave`,
   `curl`, `length`) takes a callable `(P, N)`. The test scene blends three tilt zones along the body.

Plus the layer split the spec insists on: `build_coat(V, F, layers)` takes a list, e.g. underfur
(short, dense, wavy, soft) + guard hairs (long, sparse, thick, clumped). Each layer has its own density,
length, width, wave, clump and root->tip colour.

`build_coat` returns dict(verts, normals, colors, spacing, strand, layer, counts): drop it into a render2
PARTS entry as-is (`spacing` is per point; render2/shade1 accept per-vertex spacing).

## What resolves at our render scale (measured, not assumed)

The splat renderer (core16/shade1) draws each point as a disc of radius
`rv = clamp(ceil(0.9*spacing / (z*sc/(H*ss))), 1, 24)` supersampled px, `sc = 2*tan(fov/2)`.
So `world_per_output_px = z*sc/H` and a strand of `spacing` s displays `2*rv/ss` output px wide.

- A strand reads as a strand at about **1.2 output px and up**. Rule: `width >= ~1.3 * world_per_px`.
- **Real fur is unrenderable at our framing.** Real hair (0.05-0.15 mm) at full-body framing (our test:
  2.51 mm/px at 2.7 m depth, fov 33, H 640) is 0.02-0.06 px: a physically-sized groom can never resolve,
  whatever the strand count. Adding strands does not help; the ceiling is the pixel, not the groom. Widths
  are stylized by necessity: the test uses 1.5 mm underfur (1 px, reads as texture) and 2.8 mm guard
  (2 px, reads as strand).
- Above ~8 px a strand reads as a ribbon, not hair.
- Point cost: strands x stations, stations = length/(0.7*width). The test coat: 66.7k underfur strands =
  2.00M points, 11.9k guard strands = 0.65M points, total 2.66M. shade1 renders that in 9 s at
  1000x640 ss2 (8.8 s measured), build_coat in about 1.5 s. Past ~4M points expect minutes.

`resolve_report(coat, cam, W, H, ss)` prints all of this for a scene, with warnings when a layer is
subpixel or ribbon-width. Call it from the scene; do not guess widths.

## The exam scene

`scenes/fiber_test.py`: one bent tapered tube (surf1.sweep, no subject) with the two layers and three comb
zones above. p1 -> p2 failures, with the numbers, because the next agent will hit both:
- An upright comb zone (tilt 22 deg from the normal) made every clump read as a daisy end-on: the clump's
  radial symmetry faces the camera. Fixed by laying the comb down to about 40 deg; the radial pattern
  disappears into the lay of the coat.
- 179 clump centers on a 1.1 m2 form (one per guide, clump spacing ~0.055 m) made dinner-plate tufts.
  Fixed at 420 centers (clump footprint ~5 cm across). Rule of thumb: a clump should read at a few
  centimeters, not a few decimeters; count centers, not just strength.
- Reddish skin showed through at grazing angles: keep the skin colour near the underfur root colour.
p2 renders: `renders_fiber/fiber_p2_color_d2860281.png`, `renders_fiber/fiber_p2_clay_0ef04c30.png`.

Checks: `python3 scripts/test_fiber1.py` (15 cases: density maps, comb tilt exact, guide interpolation
exact, clump tip closure exact, emit taper, layer split, determinism, resolve_report).

## Known limits

- Chain emission shades each strand with one normal (ribbon-like). `sides=2` doubles points for rounder
  shading; `sides>=3` switches to core13 tubes for sparse hero strands.
- No strand-strand collision or dynamics; gravity and keep_out fields are the only global shaping.
- Interpolation weights come from root distance only; two guides combed in opposite directions blend to a
  compromise (that is what the zone blending in the test is for).
