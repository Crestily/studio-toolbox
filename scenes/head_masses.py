"""Head macro as masses: cranium, maxilla, mandible, chin, zygomatics, brow, nose sweep, ears, neck, fused with fillets, carved
sockets/nostrils/mouth/ear cups. Returns (V,F). x right, y back (face at -y), z up. Only general calls (mass1.ellipsoid, sweep_field, fuse)."""
import os, sys, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT + '/core']
import core41 as C
from mass1 import ellipsoid as E

BROW_Z, NOSE_BASE_Z = 0.032, -0.040
EYE_C, EYE_R = (0.031, -0.0715, 0.0205), 0.0125

def head(h=0.0025):
    import hashlib; key = hashlib.md5(open(__file__, 'rb').read() + str(h).encode()).hexdigest()[:8]; cf = '/tmp/head_cache_%s.npz' % key  # HEAD_CACHE
    if os.path.exists(cf): d = np.load(cf); return d['V'], d['F']
    V, Fc = _head(h); np.savez(cf, V=V, F=Fc); return V, Fc

def _head(h):
    import mass1
    sym = lambda f: [f(1), f(-1)]
    J = []                                    # (field, fillet radius where it joins what is already there)
    add = lambda f, r: J.append((f, r))
    add(E((0, 0.015, 0.045), (0.080, 0.101, 0.083), power=2.15), 0)                                    # cranium
    add(E((0, -0.038, -0.028), (0.044, 0.046, 0.044), (0, -10, 0)), 0.030)                 # maxilla / midface
    add(E((0, -0.036, -0.060), (0.043, 0.050, 0.035), (0, -16, 0), power=2.6), 0.026)      # mandible body, chin is its front
    for f in sym(lambda s: E((s * 0.040, -0.004, -0.050), (0.014, 0.034, 0.022), (s * 10, -8, s * 10))): add(f, 0.020)   # jaw angles
    add(E((0, -0.066, 0.030), (0.058, 0.022, 0.013)), 0.016)                               # brow ridge
    for f in sym(lambda s: E((s * 0.042, -0.048, -0.008), (0.016, 0.020, 0.012), (-s * 30, 0, 0))): add(f, 0.020)       # zygomatics
    # nose: bridge that widens downward, round tip, two wings, all filleted
    add(E((0, -0.086, 0.008), (0.0075, 0.016, 0.022), (-12, 0, 0)), 0.014)                 # upper bridge (narrow)
    add(E((0, -0.094, -0.012), (0.010, 0.016, 0.020), (-14, 0, 0)), 0.012)                 # lower bridge (wider)
    add(E((0, -0.101, -0.027), (0.0135, 0.014, 0.0125)), 0.010)                            # tip ball
    for f in sym(lambda s: E((s * 0.0155, -0.094, -0.029), (0.0085, 0.011, 0.0095), (0, 0, s * 15))): add(f, 0.007)   # alae (wings)
    add(E((0, -0.086, -0.044), (0.016, 0.012, 0.012)), 0.010)                              # philtrum / upper lip base
    add(E((0, -0.084, -0.0500), (0.020, 0.0100, 0.0068)), 0.006)                           # upper lip
    add(E((0, -0.082, -0.0630), (0.018, 0.0100, 0.0068)), 0.006)                           # lower lip
    # eyes: lids are rim masses around the opening; the eyeball is its own solid seated behind
    for f in sym(lambda s: E((s * 0.031, -0.077, 0.0275), (0.0170, 0.0105, 0.0075), (0, 0, 0))): add(f, 0.007)         # upper lid
    for f in sym(lambda s: E((s * 0.031, -0.077, 0.0110), (0.0155, 0.0100, 0.0065), (0, 0, 0))): add(f, 0.007)        # lower lid
    # ears placed from landmarks: top at the brow line (z of brow), bottom at the nose base (z of alae bottom)
    ear_top, ear_bot = BROW_Z, NOSE_BASE_Z
    ez, eh = 0.5 * (ear_top + ear_bot) + 0.004, 0.5 * (ear_top - ear_bot) - 0.008
    for f in sym(lambda s: E((s * 0.0725, 0.010, ez), (0.009, 0.021, eh), (0, 0, s * 12))): add(f, 0.006)                # ear: rim solid
    for f in sym(lambda s: E((s * 0.070, 0.010, ear_bot + 0.013), (0.0075, 0.010, 0.0125))): add(f, 0.006)               # ear: lobe
    add(E((0, 0.026, -0.150), (0.049, 0.050, 0.100)), 0.030)                               # neck
    carve = []
    # eye opening: an almond slot through the lids (outer corner lower than inner), deep enough to seat the eyeball
    carve += sym(lambda s: (E((s * 0.031, -0.086, 0.0195), (0.0135, 0.013, 0.0046), (0, 0, s * 6)), 0.003))
    carve += sym(lambda s: (E((s * 0.0085, -0.1085, -0.0345), (0.0045, 0.0065, 0.004)), 0.002))         # nostrils
    carve += sym(lambda s: (E((s * 0.0235, -0.092, -0.0325), (0.0025, 0.007, 0.007), (0, 0, s * 25)), 0.002))  # alar groove
    carve.append((E((0, -0.092, -0.0565), (0.019, 0.0075, 0.0024)), 0.0015))                            # mouth slit between the lips
    carve += sym(lambda s: (E((s * 0.0785, 0.009, ez - 0.002), (0.0065, 0.011, 0.65 * eh), (0, 0, s * 12)), 0.003))   # ear bowl (concha), leaves a rim
    carve += sym(lambda s: (E((s * 0.052, -0.062, -0.030), (0.009, 0.016, 0.014)), 0.006))             # cheek hollow
    V, F = mass1.fillet_fuse([f for f, _ in J], [r for _, r in J], h=h, carve=carve)
    import multiscale1; return multiscale1.weld_short(V, F, 0.15 * h)

if __name__ == '__main__':
    V, F = head(); print(len(V), len(F)); np.savez('/tmp/head.npz', V=V, F=F)
