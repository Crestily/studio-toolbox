"""scenes/flower_legend.py: one flower, built from general tools only. Every number for the subject lives here.
Tools: sheet1.sheet (thin sheet from curves + cup/curl/ruffle), vary1 (per-instance variation), core13.strands_to_cloud
(filaments, stem), transmit1 (backlight / point glow baked to emissive), shade1 (renderer, via scripts/render_flower.py)."""
import os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core')]
import sheet1, transmit1, vary1, core13
from surf1 import curve_points

Q = float(os.environ.get('Q', '1.0'))                 # point density multiplier
GOLD = np.pi * (3 - 5 ** 0.5)                           # golden angle
NP = int(os.environ.get('NPETALS', 55))
LIGHT = np.array([-0.55, -0.35, 0.75]); LIGHT = LIGHT / np.linalg.norm(LIGHT)   # toward the key light
CLEAR = float(os.environ.get('CLEAR', 0.008))
CORE = np.array([0, 0, 0.30])

CAM_POS = np.array([2.0, -3.1, 3.4])
def smoothstep(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

def basis():  # sheet local (x across, y along, z normal) -> flower frame: y -> up (+Z), z -> toward the axis (-X), x -> -Y
    return np.array([[0, 0, -1, 0], [-1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])

def rot(axis, a):
    c, s = np.cos(a), np.sin(a); M = np.eye(4)
    if axis == 'z': M[:2, :2] = [[c, -s], [s, c]]
    if axis == 'y': M[0, 0], M[0, 2], M[2, 0], M[2, 2] = c, s, -s, c
    return M

def petal_colour(UV, t, hue, side):
    """Colour varying across one petal: a ramp along the length (u), rim lightening (|v|), fan veins. t: 0 inner .. 1 outer."""
    u, v = UV[:, 0], UV[:, 1]; e = np.abs(v)
    inner = sheet1.ramp(u, [(0, (1.0, 0.86, 0.55)), (0.25, (1.0, 0.62, 0.50)), (0.7, (1.0, 0.36, 0.55)), (1.0, (0.85, 0.22, 0.75))])
    outer = sheet1.ramp(u, [(0, (1.0, 0.9, 0.85)), (0.25, (1.0, 0.50, 0.70)), (0.62, (0.80, 0.26, 0.88)), (1.0, (0.22, 0.38, 1.0))])
    c = inner * (1 - t) + outer * t
    c = c * (1 + 0.10 * hue)
    w = sheet1.smooth_noise(u * 3.0, v * 2.0, seed=5) * 0.05
    vein = np.abs(np.cos(np.pi * 6.0 * (v + w))); vein = smoothstep(0.82, 1.0, vein) * smoothstep(0.02, 0.2, u) * (1 - smoothstep(0.75, 1.0, u))
    fine = np.abs(np.cos(np.pi * 17.0 * (v + 1.5 * w))); fine = smoothstep(0.9, 1.0, fine) * 0.5 * smoothstep(0.1, 0.4, u)
    vv = np.clip(vein + fine, 0, 1)
    c = c * (1 - 0.22 * vv)[:, None]
    rim = smoothstep(0.72, 1.0, e) * smoothstep(0.3, 0.9, u)
    c = c * (1 - 0.35 * rim)[:, None] + 0.35 * rim[:, None] * np.array([1.0, 0.93, 0.95])
    if side < 0: c = c * 0.85 + 0.15 * np.array([1.0, 0.85, 0.9])
    return np.clip(c, 0, 1.2)

def vein_glow(UV, t):
    u, v = UV[:, 0], UV[:, 1]
    w = sheet1.smooth_noise(u * 3.0, v * 2.0, seed=5) * 0.05
    vein = np.abs(np.cos(np.pi * 6.0 * (v + w))); vein = smoothstep(0.9, 1.0, vein) * smoothstep(0.15, 0.5, u) * (1 - smoothstep(0.85, 1.0, u))
    rim = smoothstep(0.88, 1.0, np.abs(v)) * smoothstep(0.4, 0.95, u)
    return (vein + 0.8 * rim) * smoothstep(0.25, 0.9, t) * (0.4 + 0.6 * u)

def build():
    n = NP; k = np.arange(n)
    t = 1 - k / (n - 1)                                  # k=0 outermost (t=1) ... last is the innermost (t=0)
    phi = k * GOLD
    theta = np.radians(5 + 72 * t ** 1.2)
    M0 = np.stack([rot('z', phi[i]) @ rot('y', theta[i]) @ basis() for i in range(n)])
    r0 = 0.03 + 0.05 * t
    for i in range(n):
        M0[i, :3, 3] = rot('z', phi[i])[:3, :3] @ np.array([r0[i], 0, 0.02 + 0.03 * (1 - t[i])])
    V = vary1.vary(M0, seed=11, channels=[
        vary1.scale((0.93, 1.07), noise=1.0),
        vary1.rotate('z', (-4, 4), noise=1.0, space='world'),
        vary1.rotate('x', (-3, 3), noise=1.0),
        vary1.value('hue', (-1, 1), noise=1.0),
        vary1.value('seed', (0, 1000), noise=1.0),
    ])
    mats = V.mats
    skins = []
    for i in range(n):
        ti = t[i]
        L = 0.50 + 0.55 * ti ** 0.8
        wmax = 0.15 + 0.17 * ti ** 0.7 + 0.03 * np.sin(i)
        zb = L * np.array([0, 0.02, 0.05, 0.08]) * (1 - 0.6 * ti)
        spine = [(0, 0), (0.33 * L, zb[1]), (0.66 * L, zb[2]), (L, zb[3])]
        uu = np.linspace(0, 1, 13); width = (0.10 + 0.90 * np.sin(np.pi * uu ** 0.72) ** 0.55) * (1 - 0.0 * uu) * wmax * (uu < 1) ; width[-1] = 0.0
        sh = sheet1.sheet(spine, width, nu=int(80 * Q * (0.6 + 0.6 * ti)), nv=int(40 * Q),
                          cup=(3.2 - 1.6 * ti), cup_profile=lambda u: 0.3 + 0.7 * np.sin(np.pi * np.minimum(u * 1.1, 1)) ** 0.7,
                          edge=0.6 * ti, curl=(0.35 - 1.1 * ti), curl_pow=3.0,
                          ruffle=0.02 + 0.085 * ti, ruffle_freq=(2.5 + 2.5 * ti, 4.0), ruffle_pow=2.0,
                          twist=0.25 * np.sin(i * 1.7), thickness=lambda u, e: 0.012 * (1 - 0.65 * u),
                          seed=int(V.attrs['seed'][i]))
        skins.append((sh, mats[i], ti, V.attrs['hue'][i]))
    # clearance: rotate each petal outward about its hinge until it clears the (inner) petals it sits outside of
    def Rx(a): c, sn = np.cos(a), np.sin(a); M = np.eye(4); M[1, 1], M[1, 2], M[2, 1], M[2, 2] = c, -sn, sn, c; return M
    samp = [(lambda p, uv: p[uv[:, 0] > 0.3][::5])(*sh.skin(1)[::2]) for sh, _, _, _ in skins]   # points past the hub (all sheets must meet at the root)
    order = list(range(n - 1, -1, -1))                       # inner first
    def make(j, ang):
        i = order[j]; M = skins[i][1] @ Rx(-ang); p = samp[i]; return p @ M[:3, :3].T + M[:3, 3]
    inner_of = [[jj for jj in range(max(0, j - 12), j)] for j in range(n)]   # the 12 petals just inside in the spiral
    extra, rep = sheet1.push_apart(make, None if False else np.zeros(n), None, inner_of, CLEAR, step_deg=1.0, max_deg=float(os.environ.get('PUSH', 6.0)))
    for j in range(n):
        i = order[j]; skins[i] = (skins[i][0], skins[i][1] @ Rx(-extra[j]), skins[i][2], skins[i][3])
    global CLEAR_REPORT; CLEAR_REPORT = (rep, extra)
    return V, skins, t

def assemble():
    V, skins, t = build()
    P, N, C, S, GL = [], [], [], [], []
    for (sh, M, ti, hue) in skins:
        for side in (1, -1):
            p, nn, uv, T = sh.skin(side, M)
            vis = ((CAM_POS[None] - p) * nn).sum(1) > 0            # keep the face that looks at the camera (thin-sheet z-fight fix)
            p, nn, uv = p[vis], nn[vis], uv[vis]
            P.append(p); N.append(nn); C.append(petal_colour(uv, ti, hue, side)); GL.append(vein_glow(uv, ti)); S.append(np.full(len(p), sh.cell * 0.85 * np.linalg.norm(M[:3, 0])))
    P = np.concatenate(P); N = np.concatenate(N); C = np.concatenate(C); S = np.concatenate(S); GL = np.concatenate(GL)
    gap = transmit1.depth_gap(P, LIGHT)
    E = transmit1.backlight(P, N, C, LIGHT, light_color=(1.0, 0.93, 0.85), gain=2.0, sigma=7.0, own_thickness=0.03, tint_pow=1.3, gap=gap)
    E += transmit1.point_glow(P, N, C, CORE, color=(1.0, 0.72, 0.42), intensity=2.5, radius=0.25)
    E += GL[:, None] * np.array([0.15, 0.55, 0.9]) * 0.35
    parts = [dict(verts=P, normals=N, colors=C, emissive=E, rough=0.5, spacing=S)]
    m = 70; rr = np.random.default_rng(9); ang = rr.uniform(0, 2 * np.pi, m)
    curves = []; tips = []
    for a in ang:
        h = rr.uniform(0.12, 0.34); out = rr.uniform(0.02, 0.17)
        d = np.array([np.cos(a), np.sin(a), 0])
        ctrl = np.array([[0.0, 0, 0.03]] + [d * out * s_ + np.array([0, 0, 0.03 + h * s_ ** 0.8]) for s_ in np.linspace(0.2, 1, 7)])
        curves.append(ctrl); tips.append(ctrl[-1])
    curves = np.array(curves)
    fv, fn, _ = core13.strands_to_cloud(curves, width=0.0022, taper=0.5, flat=1.0, sides=6, step=0.003)
    fcol = np.tile([1.0, 0.85, 0.55], (len(fv), 1))
    parts.append(dict(verts=fv, normals=fn, colors=fcol, emissive=fcol * 0.25, rough=0.5, spacing=0.003))
    tips = np.array(tips)
    g = np.arange(60) + 0.5; z = 1 - 2 * g / 60; a = np.pi * (1 + 5 ** 0.5) * g
    sph = np.stack([np.sqrt(1 - z * z) * np.cos(a), np.sqrt(1 - z * z) * np.sin(a), z], 1)
    sv = np.concatenate([tp + sph * 0.009 for tp in tips]); sn = np.tile(sph, (len(tips), 1))
    parts.append(dict(verts=sv, normals=sn, colors=np.tile([1.0, 0.7, 0.3], (len(sv), 1)), emissive=np.tile([2.6, 1.5, 0.5], (len(sv), 1)), rough=0.3, spacing=0.004))
    sc = np.array([[0, 0, 0.0], [0.0, 0.0, -0.3], [0.05, 0.02, -0.7], [0.18, 0.05, -1.1], [0.40, 0.05, -1.5]])
    sp = curve_points(sc, 14)[None]
    stv, stn, _ = core13.strands_to_cloud(sp, width=0.028, taper=0.25, flat=1.0, sides=14, step=0.006)
    parts.append(dict(verts=stv, normals=stn, colors=np.tile([0.10, 0.28, 0.20], (len(stv), 1)), rough=0.6, spacing=0.008))
    mr = np.random.default_rng(21); K = 110
    mp = mr.normal(size=(K, 3)) * np.array([0.95, 0.7, 0.8]) + np.array([0, 0, 0.5])
    mp = mp[np.linalg.norm(mp[:, :2], axis=1) > 0.75]
    msz = mr.uniform(0.004, 0.012, len(mp))
    mv = np.concatenate([p + sph * s for p, s in zip(mp, msz)]); mn = np.tile(sph, (len(mp), 1))
    pal = np.array([[1.0, 0.8, 0.5], [0.7, 0.8, 1.0], [1.0, 0.6, 0.8]])
    mcol = np.concatenate([np.tile(pal[j], (60, 1)) for j in mr.integers(0, 3, len(mp))])
    parts.append(dict(verts=mv, normals=mn, colors=mcol, emissive=mcol * 2.2, rough=0.5, spacing=0.004))
    return parts, V

CAM_POS = np.array([2.0, -3.1, 3.4])
CAM = dict(pos=(2.0, -3.1, 3.4), target=(0.0, 0.0, 0.05), fov=36)
LIGHTS = [dict(dir=tuple(LIGHT), color=(1.0, 0.92, 0.85), intensity=1.0, shadow=True),
          dict(dir=(0.7, 0.55, 0.3), color=(0.45, 0.55, 1.0), intensity=0.55, shadow=False)]
ENV = dict(sky=(0.10, 0.10, 0.20), ground=(0.05, 0.04, 0.08), bg=(0.02, 0.02, 0.04), exposure=1.0)
