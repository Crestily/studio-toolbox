"""deskchair_glb: the assembled chair as ONE GLB written through tools/studio_inspect/glbio.write_glb.
Articulated: one transform node per joint (pivot = the kinem1 joint origin, world z-up metres), each part attached to
the joint that moves its rigid link, geometry in the built world frame exactly as before. The chain composes back to
identical world coordinates, so every number on the sheets stays valid; what changes is that a viewer can turn a link.
The column is a joint node but its motion is a translation, which the viewer cannot drive yet - it is written as a
joint so the data is right, and it moves nothing until a prismatic slider exists.
usage: deskchair_glb.py [--flat]"""
import sys, os
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools', 'studio_inspect')]
from glbio import write_glb
from deskchair_buildid import load, build_hash

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def plan(spec):
    """kinem1 parents are LINKS; the GLB chain parents are JOINTS. link -> the joint that moves it."""
    joint_of_link = {}
    for j in spec['joints']:
        joint_of_link[j['child']] = j['name']
    joints = []
    for j in spec['joints']:
        # kind and axis travel in the file, so the GLB says which joint slides and which turns without needing the
        # spec table beside it. The writer writes them only when declared, so declaring them here is the whole job.
        joints.append(dict(name=j['name'], parent=joint_of_link.get(j['parent']), pivot=[float(x) for x in j['origin_m']],
                           kind='prismatic' if j['type'] == 'prismatic' else 'revolute',
                           axis=[float(x) for x in j['axis']]))
    attach = {}
    for n, p in spec['parts'].items():
        jn = joint_of_link.get(p['link'])
        if jn: attach[n] = jn
    return joints, attach


def main():
    flat = '--flat' in sys.argv
    spec, A, rep = load(); P, _ = A.pose({})
    regions = {n: A.mesh(n, P) for n in spec['parts']}
    bh = build_hash([regions[b] for b in A.bodies])
    joints, attach = plan(spec)
    out = os.path.join(ROOT, 'exports', 'desk_chair_%s.glb' % bh)
    kw = {} if flat else dict(joints=joints, attach=attach)
    write_glb(out, regions, extras={'build_hash': bh, 'parts': len(regions), 'joints': 0 if flat else len(joints),
                                    'source': 'data/desk_chair/*.npz through core/kinem1.py Assembly rest pose',
                                    'articulated': not flat,
                                    'column_note': 'column_travel is a PRISMATIC joint written as a chain node; the viewer turns '
                                                   'joints, so it carries the seat correctly but cannot yet be driven as a slide'},
              **kw)
    print('wrote %s build %s parts %d tris %d joints %d attach %d flat %s' % (
        os.path.relpath(out, ROOT), bh, len(regions), sum(len(F) for _, F in regions.values()),
        0 if flat else len(joints), 0 if flat else len(attach), flat))


if __name__ == '__main__':
    main()
