# What 3D things are made of (one page)

Every thing is one or more of these families. A family is defined by its core data and 3 to 5 operations that build any member.

1. **Solid volume** (body, head, hand, vase, car body). Data: a field (distance to the surface) or a section table. Ops: sweep/loft a section table along a path, blob (soft ellipsoids), blend (fillet by radius), carve (cut, hollow, groove), deform (bend, twist, taper, pose).
2. **Thin sheet or shell** (cloth, leaf, petal, paper, panel, glass). Data: an open surface, a 2D pattern with a size, thickness, rest edge lengths, pins and seam pairs. Ops: make a sheet (from a pattern, or offset a solid), pin/seam it, drape or bend it onto a body (compression is what makes folds), add thickness, gather (extra cloth where pins pull it in).
3. **Strand or fibre** (hair, fur, grass, rope, wire, whiskers). Data: guide curves from root points on a surface, a width profile, a clump size. Ops: roots (sample a surface region), grow (flow, gravity, curl, keep-out), clump (children around each guide that close to the tip), thicken (ribbon or tube with taper), a volume mass under the strands so it reads as a mass.
4. **Instanced or scattered element** (feathers, scales, bricks, leaves on a branch, bolts). Data: one element, a placement set (points, frames, scale). Ops: scatter on a surface, repeat along a curve or grid, align to surface, vary (scale, rotation), cull overlaps.
5. **Surface detail** (wrinkle, pore, weave, pattern, paint, wear). Data: a scalar field on a surface. Ops: displace along the normal, drive by compression or curvature, pattern, material (roughness, colour).
6. **Volume without surface** (smoke, cloud, fog). Data: a density field. Ops: build from noise, advect, light by marching. Later.

How they link: hair = strands grown from a scalp surface (solid), clumped, drawn as thick curves, over a mass shell. Cloth = a sheet with a pattern, pinned on a solid, draped; folds come from compression; a pattern and weave are detail. A hand = solids cut into fingers + detail creases. A tree = a sweep trunk + strand-like branches + instanced leaves.

## Our tools mapped (199 live, scripts/family_map.py)
- solid 47, detail 32, deform 12, mesh path 9, strand 6, sheet 5, instance 5, support 83 (camera, light, material, post, region, math).
- Strong cores: solid, detail, mesh path. Thin: instance (5 domain-repeat tools, no scatter on a surface), sheet (drape solver and swept_sheet only: no pattern, no seams, no open garment), strand (new this round: 6 tools). Volume: none.
- Per-subject wrappers left (not core): eye, mouth, hand, foot, torso/head op lists. They are data in rigs/*.json and rigs/naruto_scene.json, not tools.

## Built this round
core13: strands. Hair test: no hair function. The hair is 3 numbers-only layers (roots, grow, clump, shape) over a mass shell node; see scenes/naruto_data.py STRANDS.
Next family: open-sheet garment.
