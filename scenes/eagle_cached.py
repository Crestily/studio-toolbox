"""A scene that LOADS a cached build instead of building. V, F and EXTRA_PARTS only - the renderer needs nothing else.

The eagle builds in 90 s at EH 0.008 and 110+ s at 0.0035, which is longer than one render call, so four views could never be
drawn from one build inside a single call. This is the cache, and it is a renderer capability rather than an eagle one: any
scene whose build costs more than the render wants it."""
import os
import numpy as np
_CACHE = os.environ.get('EAGLE_CACHE', '/tmp/eagle_full.npz')
_d = np.load(_CACHE)
V, F = _d['V'], _d['F']
EXTRA_PARTS = [(_d['PV%d' % i], _d['PF%d' % i]) for i in range(int(_d['nparts']))]
LAYERS = []
