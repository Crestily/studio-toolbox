# Handover: junction meshes for the blend agent

Two of the five acceptance cases are built here as plain triangle meshes so the blend agent can measure its
blend against the same geometry instead of rebuilding it.

| file | what | h | collar | head-neck edges >25 deg | fold-backs |
|---|---|---|---|---|---|
| `horse_headneck_collar_on.npz` | head-neck, collar on | 0.010 | 0.040 | 18 (0.41%) | 0 |
| `horse_headneck_collar_off.npz` | head-neck, collar off | 0.010 | 0 | 64 (1.31%) | 5 |
| `horse_ear.npz` | ear junction alone | 0.004 | 0.040 | 10 (0.30%) | 0 |

Each `.npz` holds `V` (n,3 float metres, z-up), `F` (m,3 int), `joint_centre`, `rho`, `h`, `collar`.

    import numpy as np
    d = np.load('handover/horse_headneck_collar_on.npz'); V, F = d['V'], d['F']

Reproduce or rebuild any of them with:

    python3 -u handover/build_junction_cases.py

`scenes/skin_horse.py` takes `HCOLLAR=0` to switch the head-root collar off (that is the collar-off baseline
above); `HCOLLAR=1` is the default. Nothing else changes between the two builds.
