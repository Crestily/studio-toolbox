"""Minimal GLB writer/reader for the studio.provenance contract: ONE NODE PER REGION, node name == region id.
Studio world is z-up; glTF is y-up. Written as (x,y,z)->(x,z,-y), read back as (x,y,z)->(x,-z,y); asset.extras says so."""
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

def read_glb(path):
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
    regs = {}; names = []
    for nd in js['nodes']:
        names.append(nd.get('name'))
        if 'mesh' not in nd: continue
        pr = js['meshes'][nd['mesh']]['primitives']; Vs = []; Fs = []; base = 0
        for q in pr:
            Y = acc(q['attributes']['POSITION']).reshape(-1, 3).astype(np.float64)
            Vs.append(np.column_stack([Y[:, 0], -Y[:, 2], Y[:, 1]]))
            Fs.append(acc(q['indices']).astype(np.int64).reshape(-1, 3) + base); base += len(Y)
        regs[nd['name']] = (np.vstack(Vs), np.vstack(Fs))
    return regs, names, js
