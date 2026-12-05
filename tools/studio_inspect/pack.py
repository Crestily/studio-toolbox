import numpy as np, json, os
from mv_core import chunk, pack16
HERE = os.path.dirname(os.path.abspath(__file__))

def seg_pack(seg, c, s):
    if len(seg) == 0: return {'n': 0, 'p': ''}
    P = seg.reshape(-1, 3); q = np.clip(np.round((P - c) / s * 32000), -32767, 32767).astype('<i2')
    return {'n': int(len(q)), 'p': pack16(q.tobytes(), 3)}

def build_data(P, A, name):
    lo, hi = np.array(A['bbox'][0]), np.array(A['bbox'][1]); c = (lo + hi) / 2; s = float((hi - lo).max() / 2) or 1.0
    ids = [r['id'] for r in P['regions']]; ridx = {rid: i for i, rid in enumerate(ids)}
    V = A['V']; F = A['F']; q = np.clip(np.round((V - c) / s * 32000), -32767, 32767).astype('<i2')
    parts = []
    for k, rid in enumerate(A['ids']):
        r = P['regions'][ridx[rid]]
        for comp in sorted(set(A['tcomp'][A['rof'] == k].tolist())):
            m = (A['rof'] == k) & (A['tcomp'] == comp); Fm = F[m]
            ch = [{'n': int(len(u)), 'ni': int(fi.size), 'p': pack16(q[u].tobytes(), 3), 'i': pack16(fi.astype('<u2').tobytes(), 1)} for u, fi in chunk(V, Fm)]
            parts.append({'rid': rid, 'state': r['state'], 'comp': int(comp), 'ri': ridx[rid], 'chunks': ch})
    regs = []
    for r in P['regions']:
        d = dict(r); d['tris'] = A['regions'].get(r['id'], {}).get('tris', 0); regs.append(d)
    return {'name': name, 'build': P['build'], 'notes': P.get('_notes', []), 'tool': P.get('_tool_commit', ''), 'refusals': P.get('_refusals', []),
            'bbox': A['bbox'], 'centre': c.tolist(), 'scale': s, 'tris': A['tris'], 'verts': A['verts'],
            'parts': parts, 'regions': regs,
            'overlays': {k: seg_pack(A['seg_' + k], c, s) for k in ('sharp', 'open', 'nonman', 'region', 'part')}}

def write_viewer(data, out):
    head = open(os.path.join(HERE, 'viewer_head.html')).read(); inf = open(os.path.join(HERE, 'inflate.js')).read()
    main = open(os.path.join(HERE, 'viewer_main.js')).read()
    html = head + '<script>\n/* DATA: one body. parts are (region, component) pieces, p and i are raw-deflate byte-shuffled delta int16 arrays. */\nconst DATA = ' + \
        json.dumps(data, separators=(',', ':')) + ';\n</script>\n<script>\n"use strict";\n' + inf + '\n' + main + '\n</script></body></html>'
    open(out, 'w').write(html); return len(html)
