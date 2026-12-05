"""Minimal GLB writer/reader for the studio.provenance contract.

One node per region, node name == region id, but only nodes that CARRY A MESH are regions:
a node with no mesh is a transform node (the z-up -> glTF y-up wrapper, a joint parent) and
is exempt. Real bodies arrive as a kinematic chain with each mesh in its joint's local frame,
so the reader composes the node hierarchy into world transforms before anything is measured.

Studio world is z-up; glTF is y-up. Written as (x,y,z)->(x,z,-y), read back as (x,y,z)->(x,-z,y)
after the world transform, so the returned geometry is always z-up metres.
"""
import json, struct, numpy as np


def write_glb(path, regions, extras=None):
    """regions: ordered dict id -> (V Nx3, F Mx3)"""
    bins = []; accessors = []; views = []; meshes = []; nodes = []; off = 0

    def add(arr):
        nonlocal off
        b = arr.tobytes(); pad = (-len(b)) % 4; views.append({'buffer': 0, 'byteOffset': off, 'byteLength': len(b)})
        bins.append(b + b'\0' * pad); off += len(b) + pad; return len(views) - 1
    for rid, (V, F) in regions.items():
        V = np.asarray(V, np.float64); Y = np.column_stack([V[:, 0], V[:, 2], -V[:, 1]]).astype('<f4')
        I = np.asarray(F, np.int64).astype('<u4').ravel()
        a0 = len(accessors); accessors.append({'bufferView': add(Y), 'componentType': 5126, 'count': int(len(Y)), 'type': 'VEC3',
                                               'min': Y.min(0).tolist(), 'max': Y.max(0).tolist()})
        accessors.append({'bufferView': add(I), 'componentType': 5125, 'count': int(len(I)), 'type': 'SCALAR'})
        meshes.append({'name': rid, 'primitives': [{'attributes': {'POSITION': a0}, 'indices': a0 + 1, 'mode': 4}]})
        nodes.append({'name': rid, 'mesh': len(meshes) - 1, 'extras': {'region_id': rid}})
    js = {'asset': {'version': '2.0', 'generator': 'studio_inspect', 'extras': dict({'source_up': 'z', 'stored_as': 'y-up (x,z,-y)', 'units': 'metre'}, **(extras or {}))},
          'scene': 0, 'scenes': [{'nodes': list(range(len(nodes)))}], 'nodes': nodes, 'meshes': meshes, 'accessors': accessors,
          'bufferViews': views, 'buffers': [{'byteLength': off}]}
    j = json.dumps(js, separators=(',', ':')).encode(); j += b' ' * ((-len(j)) % 4); b = b''.join(bins)
    out = struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(j) + 8 + len(b)) + struct.pack('<II', len(j), 0x4E4F534A) + j + struct.pack('<II', len(b), 0x004E4942) + b
    open(path, 'wb').write(out)


def _quat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def _local(nd):
    if 'matrix' in nd:
        return np.array(nd['matrix'], float).reshape(4, 4).T
    M = np.eye(4)
    S = nd.get('scale'); R = nd.get('rotation'); T = nd.get('translation')
    A = np.eye(3)
    if S is not None: A = A @ np.diag(S)
    if R is not None: A = _quat(R) @ A
    M[:3, :3] = A
    if T is not None: M[:3, 3] = T
    return M


def read_glb(path):
    """returns (regions {node name: (V,F) in z-up metres}, mesh node names, transform node names, json)"""
    d = open(path, 'rb').read(); magic, ver, ln = struct.unpack('<III', d[:12])
    if magic != 0x46546C67 or ver != 2: raise ValueError('not a GLB 2.0 file')
    p = 12; js = None; bn = b''
    while p < len(d):
        cl, ct = struct.unpack('<II', d[p:p + 8]); body = d[p + 8:p + 8 + cl]; p += 8 + cl
        if ct == 0x4E4F534A: js = json.loads(body)
        elif ct == 0x004E4942: bn = body

    def acc(i):
        a = js['accessors'][i]; v = js['bufferViews'][a['bufferView']]
        dt = {5126: '<f4', 5125: '<u4', 5123: '<u2'}[a['componentType']]; n = a['count'] * {'VEC3': 3, 'SCALAR': 1}[a['type']]
        return np.frombuffer(bn, dt, n, v['byteOffset'] + a.get('byteOffset', 0))

    nodes = js['nodes']
    world = {}

    def walk(i, parent):
        nd = nodes[i]; M = parent @ _local(nd); world[i] = M
        for c in nd.get('children', []): walk(c, M)
    roots = [r for s in js.get('scenes', []) for r in s.get('nodes', [])] or [i for i in range(len(nodes)) if not any(i in n.get('children', []) for n in nodes)]
    for r in roots: walk(r, np.eye(4))
    for i in range(len(nodes)):
        world.setdefault(i, np.eye(4))

    regs = {}; names = []; tnodes = []
    for i, nd in enumerate(nodes):
        if 'mesh' not in nd:
            tnodes.append(nd.get('name')); continue
        M = world[i]
        pr = js['meshes'][nd['mesh']]['primitives']; Vs = []; Fs = []; base = 0
        for q in pr:
            Y = acc(q['attributes']['POSITION']).reshape(-1, 3).astype(np.float64)
            Y = Y @ M[:3, :3].T + M[:3, 3]                      # world frame (glTF y-up)
            Vs.append(np.column_stack([Y[:, 0], -Y[:, 2], Y[:, 1]]))   # y-up -> studio z-up
            Fs.append(acc(q['indices']).astype(np.int64).reshape(-1, 3) + base); base += len(Y)
        nm = nd.get('name') or ('node%d' % i)
        regs[nm] = (np.vstack(Vs), np.vstack(Fs)); names.append(nm)
    return regs, names, tnodes, js


def _parse(path):
    d = open(path, 'rb').read(); magic, ver, ln = struct.unpack('<III', d[:12])
    if magic != 0x46546C67 or ver != 2: raise ValueError('not a GLB 2.0 file')
    p = 12; js = None; bn = b''
    while p < len(d):
        cl, ct = struct.unpack('<II', d[p:p + 8]); body = d[p + 8:p + 8 + cl]; p += 8 + cl
        if ct == 0x4E4F534A: js = json.loads(body)
        elif ct == 0x004E4942: bn = body

    def acc(i):
        a = js['accessors'][i]; v = js['bufferViews'][a['bufferView']]
        dt = {5126: '<f4', 5125: '<u4', 5123: '<u2'}[a['componentType']]
        k = {'VEC3': 3, 'VEC4': 4, 'SCALAR': 1}[a['type']]
        n = a['count'] * k
        arr = np.frombuffer(bn, dt, n, v['byteOffset'] + a.get('byteOffset', 0))
        return arr.reshape(a['count'], k) if k > 1 else arr
    return js, acc


def read_scene(path):
    """The articulation side: the node tree with local transforms, each region's geometry in its
    OWN frame (glTF y-up, untransformed), and the rotation channels of every animation.
    read_glb assembles the same file into one world-space body for measuring; this keeps the
    parts apart so a viewer can move a joint and stay correct."""
    js, acc = _parse(path)
    nodes = js['nodes']; parent = {}
    for i, nd in enumerate(nodes):
        for c in nd.get('children', []): parent[c] = i
    out_nodes = []
    for i, nd in enumerate(nodes):
        out_nodes.append({'name': nd.get('name') or ('node%d' % i), 'parent': parent.get(i, -1),
                          'local': _local(nd).ravel().tolist(),
                          'mesh': js['meshes'][nd['mesh']]['name'] if 'mesh' in nd else None})
    regs = {}
    for i, nd in enumerate(nodes):
        if 'mesh' not in nd: continue
        Vs = []; Fs = []; base = 0
        for q in js['meshes'][nd['mesh']]['primitives']:
            V = acc(q['attributes']['POSITION']).astype(np.float64)
            Vs.append(V); Fs.append(acc(q['indices']).astype(np.int64).reshape(-1, 3) + base); base += len(V)
        regs[nd.get('name') or ('node%d' % i)] = (np.vstack(Vs), np.vstack(Fs))
    anims = []
    for a in js.get('animations', []):
        for ch in a.get('channels', []):
            if ch['target']['path'] != 'rotation': continue
            smp = a['samplers'][ch['sampler']]
            t = acc(smp['input']).ravel().astype(float); q = acc(smp['output']).astype(float)
            anims.append({'name': a.get('name'), 'node': nodes[ch['target']['node']].get('name'),
                          'times': t.tolist(), 'quats': q.tolist()})
    roots = [r for s in js.get('scenes', []) for r in s.get('nodes', [])]
    return {'nodes': out_nodes, 'regs': regs, 'anims': anims, 'roots': roots}
