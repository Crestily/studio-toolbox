"""Write the CUT export (the envelope with its opening) and verify the file before anyone can commit it.

The verification is the point. exports/twr1_mesh.npz went into the tree truncated at 5 891 720 bytes because the writer
never reopened its own output, and nothing downstream could tell a good file from a bad one until another tool crashed.
So: write, close, reopen with np.load, compare the array names and the value counts against what was intended, raise if
they differ, and only then print the line that says it is saved.
"""
import os, sys, importlib.util as iu, numpy as np
os.environ['CUT'] = '1'
sys.path[:0] = ['/downloads', '/downloads/core', '/downloads/scenes']
s = iu.spec_from_file_location('twr', '/downloads/scenes/twr1.py'); m = iu.module_from_spec(s); s.loader.exec_module(m)
V, F = m.G['stone'][0]; V = np.asarray(V, float); F = np.asarray(F, int)
print('[exp] cut envelope %d verts %d faces' % (len(V), len(F)), flush=True)
out = '/downloads/exports/twr1_mesh_cut.npz'
payload = dict(stone_V=V, stone_F=F, pieces=np.array([len(m.G['stone'])]), msection=np.array([m.M_SECTION]))
np.savez_compressed(out, **payload)
z = np.load(out)
got = sorted(z.files); n = sum(len(z[k]) for k in got)
if got != sorted(payload) or n != sum(len(v) for v in payload.values()):
    raise IOError('export verify failed: %s has %d arrays / %d values, expected %d / %d'
                  % (out, len(got), n, len(payload), sum(len(v) for v in payload.values())))
z.close()
print('[exp] saved %s  %.2f MB  verified %d arrays / %d values' % (out, os.path.getsize(out) / 1e6, len(got), n), flush=True)
