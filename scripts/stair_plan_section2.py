"""The plan section at z = 1.885, rebuilt on the capped clipper.

The first version of this section (stair_section.py) cut triangles and left the cut faces open, so it could report
areas but not deliver a closed solid. This one cuts each component with cut1.cut() and caps it, so every component's
section comes back as a closed solid with 0 boundary edges - the number and the object now come from the same pass.

Per component, because that is the only way to keep identity: cutting the union gives one mesh and the loops cannot be
attributed to newel, tread, rail or post after the fact.
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), HERE, os.path.join(ROOT, 'scenes')]

import bool1 as B                 # noqa: E402
import cut1 as C                  # noqa: E402
import stair_rail as R            # noqa: E402

Z = 1.885


def one(name, V, F, out):
    V2, F2, info = C.cut(V, F, (0.0, 0.0, Z), (0.0, 0.0, 1.0))
    ch = B.check((V2, F2))
    out.append((name, info['section_area'], info['n_loop_edges'], ch))
    return info


def main():
    solid, info, parts = R.build('coarse', union=False)
    rows = []
    one('newel', *parts['stair_parts']['newel'], out=rows)
    one('treads', *parts['stair_parts']['treads'], out=rows)
    one('rail', *parts['rail'], out=rows)
    per_post = []
    for k, (PV, PF) in enumerate(parts['posts']):
        if PF is None:
            continue
        V2, F2, inf = C.cut(PV, PF, (0.0, 0.0, Z), (0.0, 0.0, 1.0))
        if inf['section_area'] > 0.0:
            ch = B.check((V2, F2))
            per_post.append((k, inf['section_area'], inf['n_loop_edges'], ch))
    tot = 0.0
    print('%-8s %12s  %-22s %s' % ('part', 'area m2', 'loops (true edges)', 'closed / boundary'))
    for name, area, edges, ch in rows:
        tot += area
        print('%-8s %12.6f  %-22s %s / %d' % (name, area, edges, ch['closed'], ch['boundary_edges']))
    pa = 0.0
    for k, area, edges, ch in per_post:
        pa += area
        print('post %-3d %12.6f  %-22s %s / %d' % (k, area, edges, ch['closed'], ch['boundary_edges']))
    tot += pa
    print('posts %d at %.6f each, sum %.6f' % (len(per_post), pa / max(len(per_post), 1), pa))
    print('TOTAL %.6f m2' % tot)


if __name__ == '__main__':
    main()
