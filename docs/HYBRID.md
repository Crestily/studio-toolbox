# Which tool for which part: field or surface kernel

Rule (measured on the donkey, scenes/surf1_donkey.py, scenes/surf1_donkey_scene.py):
- FIELD (core41 sweep_field + fuse) for thick parts that must blend into each other: torso, neck, head, leg roots.
- MESH-SPACE SWEEP (core/surf1.py, core/hybrid1.py) for thin or crisp parts: ears, tail, mane, lower legs, bars, petals.
- One call joins them: `hybrid1.hybrid(thick=[(field, k)], thin=[spec], h=...)`, one merged mesh with owner ids. render2: `h.parts(colors)`; mesh_scene: `h.meshes()`. Example: scenes/donkey_hybrid.py.

Evidence
- Junction smoothness, normal spread within 15 mm of where a leg meets the body (median / p90): field fused 6 / 9 degrees, kernel union 73 / 126 degrees. Sweeps do not blend. Do not use them for roots that must flow into a body.
- Thin parts, surface error vs a 4 mm reference of the part's own field (mean / p99 mm): ears field 16 mm cell 1.8 / 8.1, field 8 mm 0.73 / 2.5, kernel 0.59 / 1.5. Tail 2.2 / 5.9, 0.81 / 1.9, 0.68 / 1.65. Mane 1.6 / 7.4, 0.72 / 2.3, 0.62 / 1.6.
- Thick parts: tie on error (body 2.54 vs 2.52 mm mean at 8 mm), kernel has 4x fewer triangles but no blend.
- Adaptive resolution does NOT close the thin-part gap (scenes/surf1_adaptive_vs_kernel.py, exposed reference only, mean / p99 mm):
  adapt1.fuse_adaptive thick 16 mm, thin 8 mm: 47k tris, 20 s, ears 2.2 / 8.6, tail 2.25 / 8.9, mane 2.4 / 9.2.
  fuse_adaptive thin 4 mm: 190k tris, 56 s, ears 2.1 / 8.3, mane 2.3 / 8.8.
  uniform 8 mm: 134k tris, 8 s, ears 2.2 / 8.8.
  kernel sweeps: 24k tris for the four thin parts, 0.01 s, ears 0.9 / 2.9, mane 0.97 / 3.4.
  Halving the thin-part cell from 8 to 4 mm moved the error by under 0.15 mm because the error is set by the fused field's smooth-min and distance estimate on thin sections, not only the cell. The hybrid is therefore permanent for thin parts.
  (These error numbers are not comparable with the per-part table above: that one meshes each part alone; this one is the fused donkey scored on the exposed surface.)

Cost, stated honestly
- Thin parts cost the kernel more triangles than the field at 8 mm (ears 5.1k vs 3.2k). Tunable: `n` (ring points) and `max_stations` in hybrid1.sweep_part.
- Join rule: a thin part's root cap must sit inside the fused body. hybrid1.embed_root slides the root end back along its tangent until every root-ring vertex is deeper than a margin inside, and reports `buried=False` if it cannot.
- Field-side owner ids are by nearest field per vertex (an approximation at fillets); thin-part owner ids are exact.
- facade bars and thin walls: kernel (or adv1) only. snap_features degrades members under ~2 cells (docs/LOG.md, surf1 section).
