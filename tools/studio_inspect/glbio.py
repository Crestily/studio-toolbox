"""Minimal GLB writer/reader for the studio.provenance contract.

One node per region, node name == region id, but only nodes that CARRY A MESH are regions:
a node with no mesh is a transform node (the z-up -> glTF y-up wrapper, a joint parent) and
is exempt. Real bodies arrive as a kinematic chain with each mesh in its joint's local frame,
so the reader composes the node hierarchy into world transforms before anything is measured.

Studio world is z-up; glTF is y-up. Written as (x,y,z)->(x,z,-y), read back as (x,y,z)->(x,-z,y)
after the world transform, so the returned geometry is always z-up metres.
"""
import json, struct, numpy as np


def _y(p):
    """a z-up vector to glTF y-up: (x, y, z) -> (x, z, -y)"""
    return np.array([p[0], p[2], -p[1]], np.float64)


WORLD_AXES = {'x': (1.0, 0.0, 0.0), 'y': (0.0, 1.0, 0.0), 'z': (0.0, 0.0, 1.0)}


def _joint_axis(name, kind, axis):
    """A joint's axis as a unit triple in the body's own z-up frame. A letter is a world axis; a triple is any
    direction (a caster roll is a horizontal tangent 72 degrees off x, which no letter can name). Refuses by name
    rather than defaulting, because a joint whose axis is guessed turns about the wrong line and looks fine."""
    if axis is None or (isinstance(axis, str) and not axis.strip()):
        if kind == 'prismatic':
            raise ValueError('joint %s is prismatic and carries no axis: a slide has to say which line it slides '
                             'along, and guessing one would move the part in a direction nobody declared' % name)
        return WORLD_AXES['y'], 'y'
    if isinstance(axis, str):
        k = axis.strip().lower()[:1]
        if k not in WORLD_AXES:
            raise ValueError('joint %s: axis %r is neither a world axis letter (x, y, z) nor a three-number '
                             'direction' % (name, axis))
        return WORLD_AXES[k], k
    try:
        v = np.asarray(axis, np.float64).reshape(-1)
    except Exception:
        raise ValueError('joint %s: axis %r is not a direction' % (name, axis))
    if v.shape != (3,) or not np.all(np.isfinite(v)):
        raise ValueError('joint %s: axis must be three finite numbers, got %r' % (name, axis))
    n = float(np.linalg.norm(v))
    if n < 1e-9:
        raise ValueError('joint %s: axis %r has zero length, so it names no line' % (name, axis))
    u = v / n
    letter = None
    for k, w in WORLD_AXES.items():
        if np.allclose(np.abs(u), w, atol=1e-9): letter = k
    return tuple(float(x) for x in u), letter


def _chain_plan(regions, joints, attach):
    """Validate a parent chain and return (joint order, pivot by joint, parent by joint, attach, kind and axis by
    joint). Refuses, by name, anything that would write a body that looks articulated and is not: an unknown parent, a
    cycle, a pivot that is not three finite numbers, a region attached to no joint, a joint name that is also a region
    id, an unknown kind, or a prismatic joint with no axis."""
    joints = list(joints or []); attach = dict(attach or {})
    names = [j.get('name') for j in joints]
    if any(not isinstance(n, str) or not n for n in names): raise ValueError('every joint needs a non-empty string name')
    if len(set(names)) != len(names): raise ValueError('duplicate joint names: %s' % sorted({n for n in names if names.count(n) > 1}))
    clash = [n for n in names if n in regions]
    if clash: raise ValueError('joint name(s) %s are also region ids: a transform node must not be mistaken for geometry' % clash)
    piv = {}; spec = {}
    for j in joints:
        # kind and axis are OPTIONAL and are written only when the caller declares them. A joint that says nothing about
        # its axis is not a joint about y: writing a default into the file would assert something nobody declared, which
        # is the fault this tool exists to catch. A prismatic joint, which cannot work without one, is refused instead.
        kind = str(j.get('kind') or '').strip().lower() or None
        if kind is not None and kind not in ('revolute', 'prismatic'):
            raise ValueError('joint %s: kind %r is not revolute or prismatic' % (j['name'], j.get('kind')))
        if kind == 'prismatic' or j.get('axis') is not None:
            ax, letter = _joint_axis(j['name'], kind or 'revolute', j.get('axis'))
            spec[j['name']] = {'kind': kind or 'revolute', 'axis': list(ax), 'axis_letter': letter}
        else:
            spec[j['name']] = {'kind': None, 'axis': None, 'axis_letter': None}
        p = j.get('pivot')
        try: p = np.asarray(p, np.float64)
        except Exception: p = None
        if p is None or p.shape != (3,) or not np.all(np.isfinite(p)):
            raise ValueError('joint %s: pivot must be three finite numbers (world, z-up), got %r' % (j['name'], j.get('pivot')))
        piv[j['name']] = p
        if j.get('parent') is not None and j['parent'] not in names:
            raise ValueError('joint %s: parent %r is not a joint' % (j['name'], j['parent']))
    par = {j['name']: j.get('parent') for j in joints}
    order = []; seen = set()
    for n in names:
        chain = []; c = n
        while c is not None and c not in seen:
            if c in chain: raise ValueError('joint parent cycle through %s' % (chain[chain.index(c):] + [c],))
            chain.append(c); c = par[c]
        for c in reversed(chain): order.append(c); seen.add(c)
    for rid, jn in attach.items():
        if rid not in regions: raise ValueError('attach names region %r, which is not in regions' % rid)
        if jn not in piv: raise ValueError('region %s is attached to %r, which is not a joint' % (rid, jn))
    return order, piv, par, attach, spec


def write_glb(path, regions, extras=None, joints=None, attach=None):
    """regions: ordered dict id -> (V Nx3, F Mx3), vertices in the BUILT WORLD frame (z-up metres), as always.

    Flat body (joints and attach omitted): one root node per region, geometry in world coordinates. Nothing in it can
    carry a slider, because a joint turns a node and a flat node has no parent to carry its neighbours.

    Articulated body: joints = [{'name', 'parent' (a joint name or None), 'pivot' [x, y, z], 'kind' ('revolute' or
    'prismatic', default revolute), 'axis' (a letter x/y/z or a direction [x, y, z], both in the body's z-up frame)}]
    writes one TRANSFORM node per
    joint (no mesh, so it is exempt from the region contract), parented as given, whose translation relative to its parent
    is pivot - parent pivot. attach = {region id: joint name} hangs each region's mesh node under its joint with geometry
    stored in the joint's frame (V - pivot, no rotation: the body is written at its built pose). Composing the chain
    returns every vertex to where it was given, so read_glb is unchanged and the viewer turns each link about its own
    pivot, with every descendant link carried along by the parent chain."""
    order, piv, par, att, jspec = _chain_plan(regions, joints, attach) if (joints or attach) else ([], {}, {}, {}, {})
    bins = []; accessors = []; views = []; meshes = []; nodes = []; off = 0

    def add(arr):
        nonlocal off
        b = arr.tobytes(); pad = (-len(b)) % 4; views.append({'buffer': 0, 'byteOffset': off, 'byteLength': len(b)})
        bins.append(b + b'\0' * pad); off += len(b) + pad; return len(views) - 1
    idx = {}
    for jn in order:       # parents first, so a parent's index exists before its child is written
        nd = {'name': jn}
        t = _y(piv[jn]) - (_y(piv[par[jn]]) if par[jn] is not None else 0.0)
        if np.any(t != 0.0): nd['translation'] = [float(x) for x in t]
        idx[jn] = len(nodes); nodes.append(nd)
    for jn in order:
        if par[jn] is not None: nodes[idx[par[jn]]].setdefault('children', []).append(idx[jn])
    for rid, (V, F) in regions.items():
        V = np.asarray(V, np.float64)
        if rid in att: V = V - piv[att[rid]]
        Y = np.column_stack([V[:, 0], V[:, 2], -V[:, 1]]).astype('<f4')
        I = np.asarray(F, np.int64).astype('<u4').ravel()
        a0 = len(accessors); accessors.append({'bufferView': add(Y), 'componentType': 5126, 'count': int(len(Y)), 'type': 'VEC3',
                                               'min': Y.min(0).tolist(), 'max': Y.max(0).tolist()})
        accessors.append({'bufferView': add(I), 'componentType': 5125, 'count': int(len(I)), 'type': 'SCALAR'})
        meshes.append({'name': rid, 'primitives': [{'attributes': {'POSITION': a0}, 'indices': a0 + 1, 'mode': 4}]})
        idx[rid] = len(nodes); nodes.append({'name': rid, 'mesh': len(meshes) - 1, 'extras': {'region_id': rid}})
        if rid in att: nodes[idx[att[rid]]].setdefault('children', []).append(idx[rid])
    child = {c for n in nodes for c in n.get('children', [])}
    roots = [i for i in range(len(nodes)) if i not in child]
    ex = dict({'source_up': 'z', 'stored_as': 'y-up (x,z,-y)', 'units': 'metre'}, **(extras or {}))
    if joints:
        jl = []
        for n in order:
            d = {'name': n, 'parent': par[n], 'pivot': [float(x) for x in piv[n]]}
            if jspec[n]['kind'] is not None: d['kind'] = jspec[n]['kind']
            if jspec[n]['axis'] is not None: d['axis'] = jspec[n]['axis']
            jl.append(d)
        ex['articulated'] = {'joints': jl, 'attach': dict(att)}
    js = {'asset': {'version': '2.0', 'generator': 'studio_inspect', 'extras': ex},
          'scene': 0, 'scenes': [{'nodes': roots}], 'nodes': nodes, 'meshes': meshes, 'accessors': accessors,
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
