import numpy as np, json, os
from mv_core import chunk, pack16
HERE = os.path.dirname(os.path.abspath(__file__))

# y-up (glTF) -> z-up (studio): (x, y, z) -> (x, -z, y)
RZ = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)


def _local_of(node):
    return np.array(node['local'], float).reshape(4, 4)


def world_matrices(nodes):
    """node index -> built-pose world matrix in glTF space (parents first)"""
    W = {}
    def get(i):
        if i in W: return W[i]
        n = nodes[i]; M = _local_of(n)
        if n['parent'] >= 0: M = get(n['parent']) @ M
        W[i] = M; return M
    for i in range(len(nodes)): get(i)
    return W


def seg_pack(seg, c, s):
    if len(seg) == 0: return {'n': 0, 'p': ''}
    P = seg.reshape(-1, 3); q = np.clip(np.round((P - c) / s * 32000), -32767, 32767).astype('<i2')
    return {'n': int(len(q)), 'p': pack16(q.tobytes(), 3)}


class ContactCheckError(Exception):
    """The joint-contact check could not run. It refuses rather than reporting no contacts: a sheet
    that says "no joint contacts" because the check never ran is a clean-looking sheet with a hole
    in it, which is the failure this tool exists to make visible."""


def contacts_missing():
    """None when the joint-contact check can run, else the sentence to refuse with, naming the
    package and how to install it. Same shape as sheets.renderer_missing(): an absent dependency is
    named before any artifact is written, never discovered as an empty result afterwards."""
    try:
        from scipy.spatial import cKDTree  # noqa: F401
    except Exception as e:
        return ('joint contacts: scipy is required for the joint-contact check and cannot be imported '
                '(%s: %s). Without that check the sheet reports no joint contacts and looks clean, so '
                'nothing is written. Install it: pip install scipy (see DEPENDENCIES.md).'
                % (type(e).__name__, e))
    return None


def joint_contacts(A, nodes, Wm, byname):
    """Contacts near a joint axis: a coincident vertex pair within a millimetre of a joint pivot.
    A point ON the axis cannot separate under a rotation, so if one does, the part is detached from
    the joint that claims it - the failure the hierarchy check cannot see, because the declaration is
    right and the geometry is not. Points away from the axis are left out: two abutting shells are
    supposed to separate when a joint bends. Raises ContactCheckError rather than returning [] when
    the check cannot run."""
    miss = contacts_missing()
    if miss:
        raise ContactCheckError(miss)
    from scipy.spatial import cKDTree
    F = A['F']
    try:
        vidx = {}
        for k, rid in enumerate(A['ids']):
            vidx[rid] = np.unique(F[A['rof'] == k])
        piv = {n['name']: [Wm[i][0][3], -Wm[i][2][3], Wm[i][1][3]] for i, n in enumerate(nodes)}
        ids2 = [r for r in A['ids'] if r in vidx and len(vidx[r])]
        contacts = []
        for i in range(len(ids2)):
            for j in range(i + 1, len(ids2)):
                ra, rb = ids2[i], ids2[j]
                Aa = np.asarray(A['V'])[vidx[ra]]; Bb = np.asarray(A['V'])[vidx[rb]]
                if len(Aa) > 4000: Aa = Aa[::max(1, len(Aa) // 4000)]
                if len(Bb) > 4000: Bb = Bb[::max(1, len(Bb) // 4000)]
                d, kk = cKDTree(Bb).query(Aa, k=1)
                m = int(np.argmin(d))
                if float(d[m]) > 1e-6: continue
                pt = Aa[m]
                for jn, pv in piv.items():
                    if jn not in byname: continue
                    if float(np.linalg.norm(pt - np.asarray(pv))) < 1e-3:
                        contacts.append({'a': ra, 'b': rb, 'joint': jn, 'p': pt.tolist()})
                        break
        return contacts
    except ContactCheckError:
        raise
    except Exception as e:
        raise ContactCheckError('joint contacts: the check failed (%s: %s); refusing rather than '
                                'reporting no joint contacts' % (type(e).__name__, e))


def build_data(P, A, name, scene=None, joints=None):
    lo, hi = np.array(A['bbox'][0]), np.array(A['bbox'][1]); c = (lo + hi) / 2; s = float((hi - lo).max() / 2) or 1.0
    ids = [r['id'] for r in P['regions']]; ridx = {rid: i for i, rid in enumerate(ids)}
    D = {'name': name, 'build': P['build'], 'notes': P.get('_notes', []), 'tool': P.get('_tool_commit', ''),
         'refusals': P.get('_refusals', []), 'bbox': A['bbox'], 'centre': c.tolist(), 'scale': s,
         'tris': A['tris'], 'verts': A['verts'], 'regions': [], 'joints': joints or [], 'nodes': [],
         'counts': {'sharp': A.get('n_sharp'), 'open': A['boundary_edges'], 'nonman': A['nonmanifold_edges'],
                    'inconsistent': A['inconsistent_edges']}}
    for r in P['regions']:
        d = dict(r); d['tris'] = A['regions'].get(r['id'], {}).get('tris', 0); D['regions'].append(d)

    V = A['V']; F = A['F']
    q = np.clip(np.round((V - c) / s * 32000), -32767, 32767).astype('<i2')
    if scene is None:
        # flat body: world geometry, one part per (region, component), overlays in world space
        V = A['V']; F = A['F']; q = np.clip(np.round((V - c) / s * 32000), -32767, 32767).astype('<i2')
        parts = []
        for k, rid in enumerate(A['ids']):
            r = P['regions'][ridx[rid]]
            for comp in sorted(set(A['tcomp'][A['rof'] == k].tolist())):
                m = (A['rof'] == k) & (A['tcomp'] == comp); Fm = F[m]
                ch = [{'n': int(len(u)), 'ni': int(fi.size), 'p': pack16(q[u].tobytes(), 3), 'i': pack16(fi.astype('<u2').tobytes(), 1)} for u, fi in chunk(V, Fm)]
                parts.append({'rid': rid, 'state': r['state'], 'comp': int(comp), 'ri': ridx[rid], 'node': -1, 'chs': ch})
        D['parts'] = parts
        D['overlays'] = {k: seg_pack(A['seg_' + k], c, s) for k in ('sharp', 'open', 'nonman', 'region', 'part')}
        return D

    # articulated body: geometry stays in the built world frame (the frame every measurement is
    # taken in), and each region carries its node's joint chain. A joint is a rotation about its
    # pivot, so the viewer needs only pivot + parent + axis per node, never a local frame.
    nodes = scene['nodes']; Wm = world_matrices(nodes)
    byname = {n['name']: i for i, n in enumerate(nodes)}
    ax_of = {j['node']: j for j in (joints or [])}
    D['nodes'] = []
    for i, n in enumerate(nodes):
        W = Wm[i]
        pivot = [float(W[0][3]), float(-W[2][3]), float(W[1][3])]   # gltf y-up -> world z-up
        D['nodes'].append({'name': n['name'], 'parent': int(n['parent']), 'pivot': pivot,
                           'mesh': bool(n['mesh']),
                           'joint': (ax_of.get(n['name'], {}) or {}).get('axis', None)})
    parts = []
    for k, rid in enumerate(A['ids']):
        r = P['regions'][ridx[rid]]
        if rid not in scene['regs']:
            continue
        for comp in sorted(set(A['tcomp'][A['rof'] == k].tolist())):
            m = (A['rof'] == k) & (A['tcomp'] == comp); Fm = F[m]
            ch = [{'n': int(len(u)), 'ni': int(fi.size), 'p': pack16(q[u].tobytes(), 3), 'i': pack16(fi.astype('<u2').tobytes(), 1)} for u, fi in chunk(V, Fm)]
            parts.append({'rid': rid, 'state': r['state'], 'comp': int(comp), 'ri': ridx[rid],
                          'node': byname.get(rid, -1), 'chs': ch})
    D['parts'] = parts
    # overlays stay in the world frame too: the same per-node matrix that moves the geometry
    # moves its edges, so a wireframe cannot lag behind a joint at any angle
    D['contacts'] = joint_contacts(A, nodes, Wm, byname)
    D['overlays_by_region'] = {rid: {k: seg_pack(seg, c, s) for k, seg in kinds.items()}
                              for rid, kinds in A.get('seg_by_region', {}).items()}
    D['overlays'] = {}
    return D


def write_viewer(data, out):
    head = open(os.path.join(HERE, 'viewer_head.html')).read(); inf = open(os.path.join(HERE, 'inflate.js')).read()
    main = open(os.path.join(HERE, 'viewer_main.js')).read()
    html = head + '<script>\n/* DATA: one body. parts are (region, component) pieces, p and i are raw-deflate byte-shuffled delta int16 arrays. */\nconst DATA = ' + \
        json.dumps(data, separators=(',', ':')) + ';\n</script>\n<script>\n"use strict";\n' + inf + '\n' + main + '\n</script></body></html>'
    open(out, 'w').write(html); return len(html)
