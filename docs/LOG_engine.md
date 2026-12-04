# Construction engine log (engine/)

## Capability 1 (12:58 PST): graph + interpreter + fields + instancing + adapters, first milestone
Files: engine/{graph,ops,interp,fields,expr,geom,render,draw,run}.py, engine/programs/{tree_v1,building_v1}.json. Run:
`python3 -m engine.run engine/programs/tree_v1.json --struct --full` (renders to engine/renders/).
- **Graph** (graph.py): every element is a frame (origin o, edge vectors U,V,W) + shape hint (seg/box/panel/sweep/loft/point), tag, layer
  (skeleton or detail), numeric props, a parent. Relations: connect, attach, branch, contain, support, align. Point sets and instance sets
  are columnar. JSON out (`*_graph.json`) + npz for sets. Geometry only exists after `geom.realize()`.
- **Operations** (ops.py, all data-driven): Seed (create/derive elements), Split (faces/axis), Repeat (cells, field-varied), Branch
  (turtle / recursive / space colonisation), Measure (depth, tips, strahler, pipe radii), Distribute (along/surface/volume/grid/edge),
  Instance, Connect (nearest/pair/drop/diagonals/edges, as seg or box), Attach, Sweep (chains -> one sweep element), Loft, Field, Set,
  Constraint (contain, prune_tips, connected, align, snap, support), Optimize. Control: Call, Loop, Rewrite (CGA-style rewriting by tag).
- **Fields** (fields.py): const, vec, noise, gradient, ellipsoid, box, plane, influence, curl, toward, swirl, grad_of, remap, combine, expr.
- **Instancing**: InstanceSet = proto name + per-instance pos/rot/scale + property columns; protos built once (box, cylinder, sphere,
  loft_rings, sweep, or a nested program with its own instance sets). Tree: 1 leaf mesh, 1 clump proto, N matrices.
- **Adapters** (geom.py): core41.rods / sweep_field / fuse, surf1.sweep / loft / superellipse / catmull_clark, layout1.box / apply,
  bool1.box / subtract / check. Struct mode drops the detail layer and instances.
- Programs: tree_v1 (trunk, 8 limbs on golden angle, recursive subtrees inside an envelope field, prune, leaf clumps) and building_v1
  (mass derivation by Rewrite from the buildings agent's pass-13 vocabulary, walls, bays, storeys, fins, bands, diagrid, cages, columns, bridges).
- Failures are recorded in `graph.reports` (constraint, checked, failed, failed ids, worst residual) and shown in the graph JSON.
