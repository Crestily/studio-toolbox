#!/usr/bin/env python3
"""Pack meshes into one self-contained viewer.html.

  python3 make_viewer.py out.html  name:file.npz[:front=x,y] ...      npz holds V,F  (or <part>_V/<part>_F pairs, one part each)
Every count and bbox on screen is computed here from the arrays, nothing is typed. To add a model: add an entry to
the list below (or pass one more name:file) and rebuild. The viewer itself knows nothing about any object.
"""
import numpy as np, json, base64, zlib, sys, os
def deflate(b):
    c = zlib.compressobj(9, zlib.DEFLATED, -15); return c.compress(b) + c.flush()
def pack16(a16, nc):
    a = np.frombuffer(a16, '<u2').astype(np.int64).reshape(-1, nc)
    a = (np.diff(a, axis=0, prepend=np.zeros((1, nc), np.int64)) & 0xffff).astype('<u2')
    return base64.b64encode(deflate((a & 255).astype(np.uint8).T.ravel().tobytes() + (a >> 8).astype(np.uint8).T.ravel().tobytes())).decode()
def chunk(V, F, cap=65000, slab=3000):
    out = []; mark = np.zeros(len(V), bool); cur = []; cnt = 0
    def close():
        nonlocal cur, cnt
        if cur:
            f = np.concatenate(cur); u = np.unique(f); r = np.zeros(len(V), np.int64); r[u] = np.arange(len(u)); out.append((u, r[f]))
        mark[:] = False; cur = []; cnt = 0
    for s in range(0, len(F), slab):
        f = F[s:s + slab]; u = np.unique(f); new = int((~mark[u]).sum())
        if cnt + new > cap: close(); new = len(u)
        mark[u] = True; cnt += new; cur.append(f)
    close(); return out
def model(name, note, parts, front):
    allv = np.vstack([np.asarray(v, np.float64) for _, v, f, _ in parts]); lo, hi = allv.min(0), allv.max(0)
    c = (lo + hi) / 2; s = float((hi - lo).max() / 2)
    m = {'name': name, 'note': note, 'front': front, 'bbox': [lo.tolist(), hi.tolist()], 'centre': c.tolist(), 'scale': s, 'parts': []}
    nv = nt = 0
    for pn, V, F, col in parts:
        V = np.asarray(V, np.float64); F = np.asarray(F, np.int64)
        F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
        q = np.clip(np.round((V - c) / s * 32000), -32767, 32767).astype('<i2')
        ch = [{'n': int(len(u)), 'ni': int(fi.size), 'p': pack16(q[u].tobytes(), 3), 'i': pack16(fi.astype('<u2').tobytes(), 1)} for u, fi in chunk(V, F)]
        nv += len(np.unique(F)); nt += len(F)
        m['parts'].append({'name': pn, 'color': col, 'verts': int(len(np.unique(F))), 'tris': int(len(F)), 'chunks': ch})
    m['verts'] = nv; m['tris'] = nt; return m
def write(models, out, template):
    html = open(template).read().replace('/*MODELS*/null', json.dumps(models, separators=(',', ':')))
    open(out, 'w').write(html); return len(html)
