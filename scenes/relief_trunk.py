"""Bark relief on the engine tree's trunk mesh ('base' item of tree_v3). Env: RELIEF=0|1, CLAY=0|1, RATIO, FRATIO, STRETCH, RIDGE, SPACING.
Shape only: flat neutral background, two lights, no ground. render2 contract (PARTS/CAM)."""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, 'core')]
import relief1 as R
SP = float(os.environ.get('SPACING', 0.018))
cache = '/tmp/trunk_base.npz'
if not os.path.exists(cache):
    from engine import run_program, load_program, realize
    prog = load_program(os.path.join(ROOT, 'engine', 'programs', 'tree_v3.json')); items = realize(run_program(prog), 'full', prog.get('realize'))
    it = [i for i in items if i['kind'] == 'tris' and i['tag'] == 'base'][0]; np.savez(cache, V=np.asarray(it['V'], float), F=np.asarray(it['F'], int))
z = np.load(cache); V0, F0 = z['V'], z['F']
def bisect(V, F, emax):
    for _ in range(14):
        e = np.stack([V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 1]], V[F[:, 0]] - V[F[:, 2]]], 1); L = np.linalg.norm(e, axis=2); k = L.argmax(1); big = L.max(1) > emax
        if not big.any(): break
        a, b, c = F[big, 0], F[big, 1], F[big, 2]; kk = k[big]
        i0 = np.where(kk == 0, a, np.where(kk == 1, b, c)); i1 = np.where(kk == 0, b, np.where(kk == 1, c, a)); i2 = np.where(kk == 0, c, np.where(kk == 1, a, b))
        mid = 0.5 * (V[i0] + V[i1]); mi = len(V) + np.arange(len(mid)); V = np.vstack([V, mid])
        F = np.vstack([F[~big], np.stack([i0, mi, i2], 1), np.stack([mi, i1, i2], 1)])
    return V, F
BAND = os.environ.get('BAND')   # 'z0,z1': only faces inside this z band are refined to SPACING (a close-up test at higher density); the rest stays at 0.018
if BAND:
    z0, z1 = map(float, BAND.split(',')); cz = V0[F0][:, :, 2].mean(1); inb = (cz > z0 - 0.3) & (cz < z1 + 0.3)
    Va, Fa = bisect(V0, F0[inb], SP); Vb, Fb = bisect(V0, F0[~inb], 0.018)
    V1 = np.vstack([Va, Vb]); F1 = np.vstack([Fa, Fb + len(Va)])
else: V1, F1 = bisect(V0, F0, SP)
if os.environ.get('WELD', '1') == '1': V1, F1 = R.weld(V1, F1)
def normals(V, F):
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); N = np.zeros_like(V)
    for k in range(3): np.add.at(N, F[:, k], fn)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
N1 = normals(V1, F1)
# the part's own scale and axis: the trunk's own section, measured from the points of the stem slice (between the root flare and the limbs)
stem = (V1[:, 2] > 1.0) & (V1[:, 2] < 2.5)
RAD, AXIS, CEN = R.part_scale(V1[stem], axis=(0, 0, 1))
RATIO = float(os.environ.get('RATIO', 0.08)); FRATIO = float(os.environ.get('FRATIO', 0.30))
AMP = R.amplitude_for(RAD, RATIO); FEAT = FRATIO * RAD
INFO = None; D = np.zeros(len(V1))
if os.environ.get('RELIEF', '1') == '1':
    V2, D, INFO = R.relief(V1, N1, FEAT, AMP, SP, axis=AXIS, stretch=float(os.environ.get('STRETCH', 5.0)), ridged=float(os.environ.get('RIDGE', 0.7)), seed=3)
    N2 = normals(V2, F1)
else: V2, N2 = V1, N1
print('trunk mesh: %d verts, %d tris, radius %.3f m, amp %.4f m (%.0f%% r), feature %.3f m, spacing %.4f' % (len(V1), len(F1), RAD, AMP, 100 * RATIO, FEAT, SP))
print('relief info:', INFO)
CLAY = os.environ.get('CLAY', '1') == '1'
BARK = np.array([0.44, 0.36, 0.28])
if CLAY: col = np.tile((0.72, 0.72, 0.72), (len(V2), 1))
else:
    t = np.clip(0.5 + 0.5 * D / max(np.abs(D).max(), 1e-9), 0, 1)[:, None] if INFO else np.full((len(V2), 1), 0.5)   # grooves darker, ridges lighter
    col = BARK[None] * (0.62 + 0.76 * t)
PARTS = [dict(verts=V2, normals=N2, colors=col, rough=0.9, metal=0.0, spacing=SP, faces=F1)]
_t = np.array([0.0, 0.0, 1.6]); _d = np.array([np.sin(np.radians(37)) * np.cos(np.radians(8)), -np.cos(np.radians(37)) * np.cos(np.radians(8)), np.sin(np.radians(8))])
CAM = dict(pos=tuple(_t + float(os.environ.get('CAMD', 6.5)) * _d), target=tuple(_t), fov=30)
LIGHTS = [dict(dir=(0.85, -0.05, 0.50), color=(1.0, 0.97, 0.92), intensity=1.1, shadow=True), dict(dir=(-0.6, 0.45, 0.3), color=(0.9, 0.92, 1.0), intensity=0.3, shadow=False)]
ENV = dict(bg=(0.80, 0.80, 0.80)); EXPOSURE = 1.0
