"""The plan section at z = 1.885 as a SHEET, on the capped clipper: the section, not just its areas.

Looking straight down. Every component is cut and capped separately and its cut face is filled dark, the same convention
as the junction sections, so the sheet and the areas in the report come from the same pass.
"""
import argparse
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), HERE, os.path.join(ROOT, 'scenes')]

import repair_force                        # noqa: E402  forces bool1's repair ON
from repair_capture import build_capturing, repair_line   # noqa: E402

import stair_rail as R                     # noqa: E402
import stair_section_panels as SP2         # noqa: E402

Z = 1.885


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--cell', type=int, default=900)
    ap.add_argument('--max-edge', type=float, default=0.03)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    (solid, info, parts), btext = build_capturing(lambda: R.build('coarse', union=False))
    REPAIR = repair_line(btext)
    print('REPAIR VERBATIM: ' + REPAIR)
    BH = SP2.build_hash(parts)
    groups = [('newel', parts['stair_parts']['newel'], 0),
              ('treads', parts['stair_parts']['treads'], 2),
              ('rail', parts['rail'], 0)]
    out, tot, areas = [], 0.0, {}
    for name, (V, F), own in groups:
        V2, F2, g2, inf = SP2.section_part(V, F, (0, 0, Z), (0, 0, 1), a.max_edge)
        print('%-8s %12.6f m2  %d loops  edges %s' % (name, inf['section_area'], len(inf['loops']),
                                                      inf['n_loop_edges']))
        tot += inf['section_area']
        areas[name] = inf['section_area']
        out.append((V2, F2, np.where(g2, 10 + own, own)))
    PV, PF = [], []
    for k, (V, F) in enumerate(parts['posts']):
        V2, F2, g2, inf = SP2.section_part(V, F, (0, 0, Z), (0, 0, 1), a.max_edge)
        if inf['section_area'] > 0:
            tot += inf['section_area']
            PV.append((V2, F2, np.where(g2, 11, 1)))
    out += PV
    print('posts %d at that plane, TOTAL %.6f m2   build %s' % (len(PV), tot, BH))
    Rm = np.array([[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]])
    ctr = np.array([0.0, 0.0, Z])
    s, region = SP2.render(out, ctr, 2.60, a.cell, os.path.join(a.out, 'section_plan.png'),
                           'stair_rail   pass 01   PLAN SECTION z = 1.885   build %s' % BH,
                           [REPAIR,
                            'PLAN SECTION, not a cutaway: each part cut and capped at z = 1.885; only the DARK faces '
                            'are cut, most of the visible area is the top surfaces of material below the plane.',
                            'newel %.6f + treads %.6f + rail %.6f + %d posts x %.6f = %.6f m2, measured on this cut.'
                            % (areas['newel'], areas['treads'], areas['rail'], len(PV),
                               (tot - sum(areas.values())) / max(len(PV), 1), tot)],
                           Rm=Rm, bar_m=0.20)
    print('plan sheet scale %.0f px/m' % s)


if __name__ == '__main__':
    main()
