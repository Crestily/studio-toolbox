"""Bit-identity baseline for the cap-plane change: sha256 of the meshes this tree builds today.
Run before the change and again after; the two lines must match to the character."""
import sys, os, hashlib, numpy as np
sys.path[:0] = ['core', 'scenes']
os.environ.setdefault('HH', '0.010')
mod = __import__(sys.argv[1] if len(sys.argv) > 1 else 'skin_horse')
net, V, F, pose, soles = mod.build()
h = hashlib.sha256(np.ascontiguousarray(V, float).tobytes() + np.ascontiguousarray(F, np.int64).tobytes()).hexdigest()
print('caphash %s h=%s verts=%d faces=%d sha256=%s' % (mod.__name__, os.environ['HH'], len(V), len(F), h))
