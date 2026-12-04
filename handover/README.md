# Handover: junction meshes for the blend agent

Three junction meshes as plain triangle data, so the blend agent can measure against the same geometry instead of
rebuilding it. Each `.npz` holds `V` (n,3 float, metres, z-up), `F` (m,3 int), `joint_centre`, `rho`, `h`, `collar`.

| file | what | h | verts | edges >25 deg in band | fold-backs | closest approach |
|---|---|---|---|---|---|---|
| `horse_headneck_collar_on.npz` | head-neck, collar on | 0.010 | 5,709 | 18 of 4,374 (0.41%) | 0 | 0.0065 m = 0.65 cells |
| `horse_headneck_collar_off.npz` | head-neck, collar off | 0.010 | 5,488 | 59 of 4,862 (1.21%) | 0 | 0.0060 m = 0.60 cells |
| `horse_ear.npz` | ear junction alone | 0.004 | 7,077 | 12 of 15,996 (0.08%) | 0 | 0.0027 m = 0.67 cells |

Band definitions are the ones in `core/measure_horse_head.py`: head-neck is edge midpoint x 0.85-1.00, z 1.45-1.75;
ears is z > 1.68, x > 0.82. `closest approach` is the smallest distance between two vertices of the band that do not
share an edge, i.e. the gap between the two sheets that could pinch.

**Read the closest-approach column before quoting a fold-back zero.** All three sit under 1.5 cells, so under the
house rule (a zero fold-back count is not a pass without its closest approach) none of these zeros is certified
against a cell change. At h 0.005 the same gaps would be 1.2-1.3 cells and the question is open.

    import numpy as np
    d = np.load('handover/horse_headneck_collar_on.npz'); V, F = d['V'], d['F']

Rebuild any of them with `python3 -u handover/build_junction_cases.py` (builds all three; ~70 s per case).

`scenes/skin_horse.py` takes `HCOLLAR=0` to switch the head-root collar off and `HCOLLAR=1` (default) for the
shipped 0.040 collar. The flag is a multiplier on the collar terms only; nothing else changes between the builds.
