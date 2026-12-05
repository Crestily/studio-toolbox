Two minimal bool1 repros from the desk chair build (units mm). Each npz holds two closed outward meshes (V, F).
1) repro_hub_arm.npz: hubV/hubF (revolve, 40 sides, 480 tris) and armV/armF (rounded-section sweep, 24 sides x 26 stations, 2.9k tris)
   bool1.union(hub, arm) -> OutputError "not a valid solid after retries" (boundary edges, no non-manifold, no flipped).
   Operands are individually closed 0/0/0. Moving the arm by (0.21,0.13,0.37) mm made one pair succeed; others needed 3 refused attempts.
2) repro_coplanar_box_cyl.npz: cylV/cylF (bool1.cylinder p0=(330,0,52) p1=(330,0,84) r=15 n=28) and boxV/boxF (z 52..60,
   44x50 section). Their bottom caps are coplanar at z=52. bool1.union(arm_with_housing, box) after the housing was unioned with the arm
   was killed by the kernel at 1.9 GB RSS (OOM) on a 2 GB box. Run with `ulimit -v` set before trying.
