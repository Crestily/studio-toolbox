"""deskchair_glb: the assembled chair as one GLB, one node per region, written from the same data/desk_chair
npz files and the same core/kinem1.py pose the sheets use. Rest pose, world metres, z-up stored as glTF y-up.
No per-model code in the writer: glbio.write_glb is the repo's general GLB writer."""
import sys, os, json, hashlib
import numpy as np
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'core'),
                os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools', 'studio_inspect')]
from glbio import write_glb
from deskchair_buildid import load, build_hash

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, 'data', 'desk_chair')


def build():
    spec, A, rep = load()
    P, _ = A.pose({})
    return spec, {n: A.mesh(n, P) for n in spec['parts']}, A


if __name__ == '__main__':
    spec, regions, A = build()
    P, _ = A.pose({})
    bh = build_hash([A.mesh(b, P) for b in A.bodies])
    out = os.path.join(ROOT, 'exports', 'desk_chair_%s.glb' % bh)
    write_glb(out, regions, extras={'build_hash': bh, 'parts': len(regions), 'joints': len(spec['joints']),
                                    'source': 'data/desk_chair/*.npz through core/kinem1.py Assembly rest pose'})
    tris = sum(len(F) for _, F in regions.values())
    print('wrote %s build %s parts %d tris %d bytes %d' % (os.path.relpath(out, ROOT), bh, len(regions), tris, os.path.getsize(out)))
