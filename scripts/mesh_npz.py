"""load_mesh_npz: load an exports/*.npz mesh that may carry BOTH merged groups and per-piece arrays.

Convention (see scenes/twr1.py): <group>_V/_F are merged arrays for rendering; <group><i>_V/_F are
the same geometry piece by piece (a merged group is not one closed solid, so the pieces are kept).
A loader that globs every *_V key gets the geometry TWICE: on twr1 pass 19 that is 472,192 vs the
true 236,096 verts, i.e. 2x the render cost on every render plus wrong counts in every report.

Invariant (refuse otherwise): for each group present in both forms,
    len(<group>_V) == sum_i len(<group><i>_V)   and   len(<group>_F) == sum_i len(<group><i>_F)
A <prefix><digits> array is treated as a piece only when the bare <prefix> arrays also exist;
otherwise a trailing digit is just part of the name.

  V, F, parts = load_mesh_npz(path)             # source='merged' (default) or 'pieces', never both
  V, F: concatenated arrays, F re-indexed. parts: {array_name: (V, F)} for piece-level reads.
Raises MeshConsistencyError when a group exists in both forms and the invariant fails.
"""
import re
import numpy as np


class MeshConsistencyError(ValueError):
    pass


def _scan(z):
    merged, pieces, plain = {}, {}, {}
    for k in z.files:
        if not (k.endswith('_V') or k.endswith('_F')):
            continue
        name, kind = k[:-2], k[-1]
        m = re.match(r'^(.*?)(\d+)$', name)
        if m and (m.group(1) + '_V') in z.files and (m.group(1) + '_F') in z.files:
            pieces.setdefault(m.group(1), {})[kind] = pieces.get(m.group(1), {}).get(kind, []) + [(int(m.group(2)), k)]
        elif m is None:
            merged[name] = merged.get(name, {}) | {kind: k}
        else:
            plain[name] = plain.get(name, {}) | {kind: k}
    return merged, pieces, plain


def check_npz(path):
    """Return {group: (merged_nv, pieces_nv_sum, merged_nf, pieces_nf_sum)}; raise on mismatch."""
    z = np.load(path)
    merged, pieces, _ = _scan(z)
    report = {}
    for g in sorted(set(merged) & set(pieces)):
        mv = len(z[merged[g]['V']]); mf = len(z[merged[g]['F']])
        pv = sorted(pieces[g]['V']); pf = sorted(pieces[g]['F'])
        assert [i for i, _ in pv] == list(range(len(pv))), '%s: piece indices not contiguous: %s' % (g, [i for i, _ in pv])
        assert [i for i, _ in pf] == list(range(len(pf))), '%s: face piece indices not contiguous' % g
        sv = sum(len(z[k]) for _, k in pv); sf = sum(len(z[k]) for _, k in pf)
        report[g] = (mv, sv, mf, sf)
        if mv != sv or mf != sf:
            raise MeshConsistencyError(
                '%s: group %r merged vs pieces mismatch: verts %d vs %d, faces %d vs %d. '
                'The file is inconsistent; do not load it by globbing keys.' % (path, g, mv, sv, mf, sf))
    return report


def load_mesh_npz(path, source='merged'):
    z = np.load(path)
    check = check_npz(path)  # raises when a merged group disagrees with its pieces
    merged, pieces, plain = _scan(z)
    if source == 'merged':
        names = [d['V'][:-2] for g, d in sorted(merged.items())] + sorted(plain)
    elif source == 'pieces':
        names = []
        for g in sorted(pieces):
            names += [k[:-2] for _, k in sorted(pieces[g]['V'])]
        names += sorted(plain)
    else:
        raise ValueError("source must be 'merged' or 'pieces' (never both)")
    Vs, Fs, parts, o = [], [], {}, 0
    for nm in names:
        V = z[nm + '_V'].astype(float); F = z[nm + '_F'].astype(np.int64)
        assert F.min() >= 0 and F.max() < len(V), '%s: %s_F indices out of range' % (path, nm)
        parts[nm] = (V, F)
        Vs.append(V); Fs.append(F + o); o += len(V)
    return np.concatenate(Vs), np.concatenate(Fs), parts
