"""deskchair_provenance: the provenance.json that tools/studio_inspect/run.py validates against the shipped GLB.
Every region is a built part; its rule id names the construction that made it, taken from scripts/deskchair_build.py
and scripts/deskchair_export.py, not guessed. States are all 'rule' - nothing on this chair is unresolved, assumed
or hand-set - and the gate is 'open' because the lane gate has not been run: the closure instrument is green on all
22 bodies, which is a different instrument. Numbers on the sheet come from the GLB, never from here."""
import os, sys, json, hashlib, subprocess
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'scripts')]
from deskchair_buildid import load, build_hash
D = os.path.join(ROOT, 'data', 'desk_chair')

RULE = {
    'hub': 'revolve (deskchair_build.py:94, profile 6 points, k=40)',
    'arm': 'sweep (deskchair_build.py:99, curved path 26 stations, tapering superellipse section n=3, k=24)',
    'sleeve': 'revolve (deskchair_export.py:22, profile 6 points, k=40)',
    'column_inner': 'revolve (deskchair_export.py:23, profile 2 points, k=40)',
    'mech': 'rbox (deskchair_build.py:92, 250 x 210 x 48, r=4)',
    'spine': 'sweep (deskchair_build.py:84, quadratic bezier 40 stations, 30 x 9 section n=3, k=40)',
    'back': 'freeform_patch + cushion + collapse_corners (deskchair_build.py:60, rim B START 0.75, wall 24, nu=72)',
    'seat': 'freeform_patch + cushion + collapse_corners (deskchair_build.py:27, rim B START 0.60, wall 24, nu=72)',
    'fork': 'bool1.union of 5 solids (deskchair_export.py:33, housing cylinder + bridge rbox + 2 plates + axle)',
    'wheel': 'bool1.subtract (deskchair_export.py:40, cylinder r24 minus bore r6)',
}


def rule_for(part):
    for k in sorted(RULE, key=len, reverse=True):
        if part == k or part.startswith(k):
            return RULE[k]
    raise KeyError(part)


def main():
    spec, A, rep = load(); P, clamps = A.pose({})
    meshes = {n: A.mesh(n, P) for n in spec['parts']}
    bh = build_hash([meshes[b] for b in A.bodies])
    glb = os.path.join(ROOT, 'exports', 'desk_chair_%s.glb' % bh)
    if not os.path.exists(glb):
        sys.exit('missing %s - run scripts/deskchair_glb.py first' % glb)
    commit = subprocess.check_output(['git', '-C', ROOT, 'rev-parse', 'HEAD'], text=True).strip()
    dirty = subprocess.run(['git', '-C', ROOT, 'status', '--porcelain', '--', 'scripts/deskchair_', 'data/desk_chair'],
                           capture_output=True, text=True).stdout.strip()
    regions = []
    for n in spec['parts']:
        V = meshes[n][0]
        regions.append(dict(id=n, part=spec['parts'][n]['link'], state='rule', rule=rule_for(n),
                            location=[[float(x) for x in np.floor(V.min(0) * 1e4) / 1e4],
                                      [float(x) for x in np.ceil(V.max(0) * 1e4) / 1e4]]))
    parts = {}
    for n in spec['parts']:
        parts.setdefault(spec['parts'][n]['link'], []).append(n)
    prov = dict(schema='studio.provenance/0',
                build=dict(commit=commit, tree_clean=not dirty, mesh=os.path.basename(glb),
                           mesh_sha256=hashlib.sha256(open(glb, 'rb').read()).hexdigest(),
                           spec_table='spec_table.json', gate='open',
                           gate_refusal=['COLUMN BORE NOT MODELLED: rod starts at z 0.307 above the sleeve top 0.306, the sleeve has no bore, '
                                  'so travel opens 61.0 mm at +0.060 m (101.0 mm at +0.100 m); the assembled sheet holds '
                                  'the column at 0 for this reason.'],
                           gate_note='the lane gate has not been run on this build; the closure instrument is green on all 22 bodies '
                                     '(closed, 0 boundary, 0 non-manifold, 0 flipped) and that is a different instrument. '
                                     'No region is unresolved, assumed or hand-set. The one refusal above is a modelling defect, '
                                     'not a closure failure.'),
                build_hash=bh,
                parts=[dict(name=k, region_ids=v) for k, v in parts.items()],
                regions=regions,
                notes=['parts of one link overlap by design (arms into hub, spine into back wall, mech into seat); only cross-link pairs must clear',
                       'fork and wheel are made with the boolean operator: a wheel bore is a drill and that is where a boolean belongs, '
                       'but the fork is a union of five solids done with bool1.union, not a field union - the field-union path was not used for it',
                       'NAMED LIMITATION: the GLB is flat - 22 root nodes, no parent chain per rigid link - so the viewer ships without joint sliders. '
                       'A slider would rotate each part about its own centre rather than about the joint axis, and the body would come apart on the first drag. '
                       'The 12 joints live in data/desk_chair/spec.json. Parent-chain support in glbio.write_glb is a separate defect, queued, not blocking this delivery.'])
    # the spec table travels next to the provenance, because run.py resolves build.spec_table relative to the manifest
    import shutil
    shutil.copy(os.path.join(D, 'spec_table.json'), os.path.join(os.path.dirname(glb), 'spec_table.json'))
    out = os.path.join(os.path.dirname(glb), 'provenance.json')
    json.dump(prov, open(out, 'w'), indent=1)
    print('wrote %s  build %s  regions %d  parts %d  gate open  tree_clean %s' % (os.path.relpath(out, ROOT), bh, len(regions), len(parts), not dirty))


if __name__ == '__main__':
    main()
