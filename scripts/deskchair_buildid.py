"""deskchair_buildid: ONE place that says what the desk chair build is. Every artifact (GLB, clay sheet,
inspection sheet, assembled sheet) takes its parts, its rest meshes and its build hash from here, so two
artifacts cannot disagree about which build they show. No rendering, no measurement."""
import os, json, hashlib
import numpy as np
import sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core')]
import kinem1 as K
D = os.path.join(ROOT, 'data', 'desk_chair')


def load(spec_path=None):
    spec = json.load(open(spec_path or os.path.join(D, 'spec.json')))
    A = K.Assembly(); rep = {}
    for n, p in spec['parts'].items():
        z = np.load(os.path.join(D, n + '.npz'))
        A.add_body(n, (z['V'].astype(float), z['F'].astype(np.int64))); rep.setdefault(p['link'], n)
    for j in spec['joints']:
        lo, hi = (j.get('range_m') or [None, None])
        A.add_joint(j['name'], rep[j['parent']], rep[j['child']], j['type'], j['origin_m'], j['axis'], lo, hi)
    for n, p in spec['parts'].items():
        if n != rep[p['link']]:
            A.add_joint('fix_' + n, rep[p['link']], n, 'fixed')
    return spec, A, rep


def build_hash(meshes):
    """the build identity: every rest mesh, rounded to 1e-4 m and int32 indices, in Assembly body order.
    One function, so the GLB and both sheets carry the same eight characters."""
    return hashlib.sha256(b''.join(np.round(m[0], 4).astype(np.float32).tobytes() + np.asarray(m[1], np.int32).tobytes()
                                   for m in meshes)).hexdigest()[:8]


if __name__ == '__main__':
    spec, A, rep = load(); P, c = A.pose({})
    meshes = [A.mesh(b, P) for b in A.bodies]
    print('build %s parts %d tris %d dof %d clamps %s' % (build_hash(meshes), len(meshes), sum(len(m[1]) for m in meshes), A.dof(), c))
