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
    sym = lambda f: [f(1), f(-1)]
    F = [E((0, 0.012, 0.045), (0.072, 0.096, 0.084)),                       # cranium
         E((0, -0.040, -0.030), (0.044, 0.044, 0.042), (0, -10, 0)),        # maxilla / midface
         E((0, -0.016, -0.052), (0.050, 0.064, 0.040), (0, -10, 0)),        # mandible body
         E((0, -0.060, -0.080), (0.020, 0.018, 0.015)),                     # chin
         E((0, -0.066, 0.030), (0.058, 0.022, 0.013)),                      # brow ridge
         ]
    F += sym(lambda s: E((s * 0.044, -0.050, -0.006), (0.017, 0.020, 0.012), (-s * 30, 0, 0)))      # zygomatic
    F += sym(lambda s: E((s * 0.040, -0.004, -0.050), (0.014, 0.034, 0.022), (s * 10, -8, s * 10)))  # jaw angle
    F += sym(lambda s: E((s * 0.074, 0.014, -0.004), (0.008, 0.021, 0.032), (0, 0, s * 12)))        # ears
    ctrl = [(0, -0.070, 0.026), (0, -0.088, 0.000), (0, -0.108, -0.026), (0, -0.108, -0.034)]
    nose = C.sweep_field(ctrl, dict(w=C.curve1d([(0, 0.006), (0.4, 0.008), (0.8, 0.014), (1, 0.017)]), h=C.curve1d([(0, 0.008), (0.5, 0.010), (1, 0.011)]),
                                    n=lambda u: np.full_like(np.asarray(u, float), 2.2), dx=lambda u: 0 * np.asarray(u, float), dy=lambda u: 0 * np.asarray(u, float)),
                         up=(1, 0, 0), cap='round', cap_depth=1.0) if False else None
    F.append(E((0, -0.092, -0.004), (0.007, 0.020, 0.032), (-20, 0, 0)))            # nose bridge / dorsum
    F.append(E((0, -0.104, -0.026), (0.013, 0.014, 0.012)))                          # nose tip
    F += sym(lambda s: E((s * 0.014, -0.098, -0.030), (0.008, 0.011, 0.009)))        # alae
    F.append(E((0, 0.026, -0.150), (0.049, 0.050, 0.100)))                           # neck
    F.append(E((0, -0.070, -0.055), (0.026, 0.014, 0.007)))                          # lips mass
    carve = []
    carve += sym(lambda s: (E((s * 0.031, -0.080, 0.021), (0.015, 0.016, 0.009), (0, 0, 0)), 0.005))   # eye sockets
    carve += sym(lambda s: (E((s * 0.0085, -0.112, -0.034), (0.0045, 0.006, 0.004)), 0.002))            # nostrils
    carve.append((E((0, -0.084, -0.056), (0.020, 0.006, 0.0016)), 0.002))                              # mouth line
    carve += sym(lambda s: (E((s * 0.082, 0.010, -0.004), (0.007, 0.012, 0.019), (0, 0, s * 12)), 0.003))    # ear cups
    carve += sym(lambda s: (E((s * 0.052, -0.062, -0.030), (0.009, 0.016, 0.014)), 0.006))              # cheek hollow under zygomatic
    V, Fc = C.fuse(F, k=[0.012] * len(F), h=h, carve=carve)
    return V, Fc

if __name__ == '__main__':
    V, F = head(); print(len(V), len(F)); np.savez('/tmp/head.npz', V=V, F=F)
