"""Head macro as masses: cranium, maxilla, mandible, chin, zygomatics, brow, nose sweep, ears, neck, fused with fillets, carved
sockets/nostrils/mouth/ear cups. Returns (V,F). x right, y back (face at -y), z up. Only general calls (mass1.ellipsoid, sweep_field, fuse)."""
import os, sys, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT + '/core']
import core41 as C
from mass1 import ellipsoid as E

def head(h=0.0025):
    import hashlib; key = hashlib.md5(open(__file__, 'rb').read() + str(h).encode()).hexdigest()[:8]; cf = '/tmp/head_cache_%s.npz' % key  # HEAD_CACHE
    if os.path.exists(cf): d = np.load(cf); return d['V'], d['F']
    V, Fc = _head(h); np.savez(cf, V=V, F=Fc); return V, Fc

def _head(h):
    import mass1
    sym = lambda f: [f(1), f(-1)]
    J = []                                    # (field, fillet radius where it joins what is already there)
    add = lambda f, r: J.append((f, r))
    add(E((0, 0.012, 0.045), (0.072, 0.096, 0.084)), 0)                                    # cranium
    add(E((0, -0.038, -0.028), (0.044, 0.046, 0.044), (0, -10, 0)), 0.030)                 # maxilla / midface
    add(E((0, -0.032, -0.060), (0.043, 0.046, 0.035), (0, -16, 0), power=2.6), 0.026)      # mandible body, chin is its front
    for f in sym(lambda s: E((s * 0.040, -0.004, -0.050), (0.014, 0.034, 0.022), (s * 10, -8, s * 10))): add(f, 0.020)   # jaw angles
    add(E((0, -0.066, 0.030), (0.058, 0.022, 0.013)), 0.016)                               # brow ridge
    for f in sym(lambda s: E((s * 0.042, -0.048, -0.008), (0.016, 0.020, 0.012), (-s * 30, 0, 0))): add(f, 0.020)       # zygomatics
    add(E((0, -0.092, -0.004), (0.007, 0.020, 0.032), (-20, 0, 0)), 0.012)                 # nose dorsum
    add(E((0, -0.104, -0.026), (0.013, 0.014, 0.012)), 0.012)                              # nose tip
    for f in sym(lambda s: E((s * 0.014, -0.098, -0.030), (0.008, 0.011, 0.009))): add(f, 0.008)                      # alae
    add(E((0, -0.070, -0.055), (0.026, 0.014, 0.007)), 0.010)                              # lips mass
    for f in sym(lambda s: E((s * 0.070, 0.014, -0.004), (0.009, 0.021, 0.032), (0, 0, s * 8))): add(f, 0.006)       # ear: rim solid
    for f in sym(lambda s: E((s * 0.068, 0.014, -0.036), (0.007, 0.009, 0.011))): add(f, 0.006)                       # ear: lobe
    add(E((0, 0.026, -0.150), (0.049, 0.050, 0.100)), 0.030)                               # neck
    carve = []
    carve += sym(lambda s: (E((s * 0.031, -0.080, 0.021), (0.015, 0.016, 0.009)), 0.005))              # eye sockets
    carve += sym(lambda s: (E((s * 0.0085, -0.112, -0.034), (0.0045, 0.006, 0.004)), 0.002))           # nostrils
    carve.append((E((0, -0.084, -0.056), (0.020, 0.006, 0.0016)), 0.002))                              # mouth line
    carve += sym(lambda s: (E((s * 0.078, 0.011, -0.005), (0.008, 0.014, 0.022), (0, 0, s * 8)), 0.003))   # ear bowl (concha), leaves a rim
    carve += sym(lambda s: (E((s * 0.052, -0.062, -0.030), (0.009, 0.016, 0.014)), 0.006))             # cheek hollow
    return mass1.fillet_fuse([f for f, _ in J], [r for _, r in J], h=h, carve=carve)

if __name__ == '__main__':
    V, F = head(); print(len(V), len(F)); np.savez('/tmp/head.npz', V=V, F=F)
