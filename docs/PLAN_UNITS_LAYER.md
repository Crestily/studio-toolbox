# The units layer: what it is, what it costs, and the order it has to be done in

Written 2026-12-05, after building the redundant-route and boundary checks. This is a plan, not a start: the layer touches every call
site in `core/`, and a half-migrated tree carries two kinds of number whose border is where the next fault goes.

## What it is

A number that carries its unit in the type, so that the reading cannot drift from the quantity:

    Length(x)          a distance, in metres, with a tag that says so
    Offset(x)          a field offset, which is a Length only where the field is a distance
    Length + Offset    a TYPE ERROR, which is F33 in docs/FAULTS.md
    a < b              refused unless both carry the same unit, and refused if either carries none
    to_mm(x)           the only way a number becomes a string, and it says the unit

The point is not safety in general. It is that the day's faults were numbers read as a different quantity - a field offset quoted as a
wall, a parallelogram area compared with a triangle area, a count over a window quoted as the population's - and every one of those is
a type error that Python accepts today because the number is a `float`.

## Why it is not tonight's work, in measured numbers

    core/                     300 modules, 52,446 lines
    tolerance comparisons     143 sites (`> tol`, `<= thr`, `* OUTPUT_TOL` ...) outside the tests
    'tol' mentions            664, outside the tests
    dimension-ish parameters  193 defs taking a wall, thickness, offset, cell or `_m` length
    volume functions          22, each with its own convention
    declared_vs_measured      23 call sites

A mechanical rename would produce 300 modules that import a wrapper and 143 comparisons that call `assert_same_unit` on values that are
all `Length`, which is a check that cannot fail - the zero-of-zero defect docs/AUTHORING.md names, at repo scale. The layer is only
worth building where a comparison can be wrong, and finding those sites is most of the work.

## What tonight changed about the plan

Three findings, each from building the small version first:

1. **Units would not have caught the boundary fault.** `precond1.declared_vs_measured` refused a wall sitting exactly on its tolerance
   because `0.010 - 0.0005` lands one ulp past `0.0005`. Both numbers are lengths; the type is right and the answer is wrong. So exact
   arithmetic at the boundary (`core/edge1.py`) is part of the type, not a separate nicety, and every comparison the layer introduces
   has to state its edge convention.

2. **The number needs its routes, not just its unit.** The wall already had two instruments (ray and pairing) and a disagreement
   refusal. What it did not have was a route that reads a *different input*: ray and pairing both measure the built surface, so both
   agree on a body built from a field that is not a distance. `core/wallroute1.py` reads the field's gradient, which shares nothing with
   the geometry, and it catches F33 on the first fixture. A units layer alone would have made the wall number well-typed and still
   wrong. So the migration has to carry, per number, WHICH routes compute it and whether they share an input - a registry, and the
   cheapest part of the whole plan.

3. **Every tolerance in the tree is a literal.** The 143 comparison sites compare against constants chosen by the author of the site.
   Two of the tolerances I touched tonight (`precond1`'s and the new comparison's) had no derivation at all. A layer that carries the
   number but not where its tolerance came from moves the problem rather than solving it, so `Tolerance` as a record - kind, terms,
   and the value must be the exact sum of its own terms - has to land with the type, not after it.

## The order

1. **The registry, before the type** (cheap, and it pays immediately). One table: number -> the routes that compute it, the input each
   route reads, and the tolerance record of the comparison. Start with the numbers a verdict already depends on: closed volume (22
   functions), minimum wall, the resolution floor, the certified clearance in `core/kinem1.py`, and the lost-face coverage in
   `core/bool1.py`. Numbers with one route are the list of what nobody checks; numbers with two routes reading the same input are the
   list of what only looks checked.
2. **The type at the leaves** (mechanical, low risk). `core/edge1.py` and `core/wallroute1.py` are the shape: a module that owns one
   quantity, one unit and one comparison. Migrate the modules that already own a quantity (`offset1`, `thick1`, `precond1`,
   `window1`) before anything that consumes them, because a consumer migrated first has to accept both kinds.
3. **The ratchet, in the same commit as step 2's first module.** A baseline file listing the call sites that are not yet typed, in the
   shape of `scripts/pins_invisible_baseline.txt`: a NEW untyped site fails the gate by name, an existing one is debt with a count. A
   migration with no ratchet is a migration that stops halfway and reads as done.
4. **The comparisons last, in one pass per quantity.** 143 sites, and the only honest way to convert them is to decide, per site, which
   convention it is comparing under. That is the step that cannot be parallelised across lanes without a merge conflict per file.

## What would make it fail

- Typing the containers and not the operations: `Length` everywhere, `+` still adding an offset to a distance.
- Converting `core/bool1.py` early. It is the largest consumer, its pins are the slowest, and a type error there costs a night.
- Adding the type without the ratchet, so the tree is half typed and the gate is green on both halves.
- Treating the registry as documentation. It has to be the thing the gate reads to decide which numbers are unguarded, or it decays
  the way `docs/DEFECT_FAMILIES.md` decayed: two different instances numbered 4, in a document that is not old.
