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
SEARCH = os.environ.get('SEARCH', '0') == '1'     # the tilt/width search did not solve overlap (see report); off by default
CURL0 = float(os.environ.get('CURL0', 0.35))   # curl of the innermost layer (radians, + is inward)
WF = float(os.environ.get('WF', 1.0))
CUPK = float(os.environ.get('CUPK', 1.0)); CUP_IN = float(os.environ.get('CUP_IN', 3.2)); CUP_OUT = float(os.environ.get('CUP_OUT', 1.6))   # cup across the width, inner and outer layers
DEF = float(os.environ.get('DEF', 1.0))     # scale on every deformation term (cup, edge roll, curl, ruffle, skew, sway, twist); 0 = flat sheets
CLAW = float(os.environ.get('CLAW', 0.5))      # fraction of the length over which the base narrows to a claw
ATTACH = os.environ.get('ATTACH', 'nest'); R_MIN = float(os.environ.get('R_MIN', 0.02)); NEST_MSG = ['']
FILL = float(os.environ.get('FILL', 1.0))
HUB = float(os.environ.get('HUB', 1.5))
CLEAR = float(os.environ.get('CLEAR', 0.008))
CORE = np.array([0, 0, 0.30])

CAM_POS = np.array([2.0, -3.1, 3.4])
RIMR = float(os.environ.get('RIMR', 0.0))
CULL = os.environ.get('CULL', 'hard')
def _vis(p, nn):
    d = CAM_POS[None] - p; c = (d * nn).sum(1) / np.linalg.norm(d, axis=1)
    if CULL == 'none': return np.ones(len(p), bool)
    if CULL == 'soft': return c > -0.3          # keep both faces near grazing
    return c > 0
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

def make_sheet(i, t_i, rp, ws, nu, nv):
    """One petal from the rule outputs rp (dict of per-petal numbers) and a width scale ws (clearance search may shrink it)."""
    L = rp['L']
    zb = L * np.array([0, 0.02, 0.05, 0.08]) * (1 - 0.6 * t_i)
    spine = [(0, 0), (0.33 * L, zb[1]), (0.66 * L, zb[2]), (L, zb[3])]
    uu = np.linspace(0, 1, 13); a = 0.62 + 0.2 * t_i; b = 0.45 + 0.35 * (1 - t_i)      # shoulder position and roundness by layer
    sm = np.clip(uu / CLAW, 0, 1); width = (0.10 + 0.90 * np.sin(np.pi * uu ** a) ** b) * (sm * sm * (3 - 2 * sm)) * rp['wmax'] * ws; width[-1] = 0.0
    return sheet1.sheet(spine, width, nu=nu, nv=nv, cup=DEF * CUPK * (CUP_IN + (CUP_OUT - CUP_IN) * t_i) / max(ws, 0.5) ** 1.0,
                        cup_profile=lambda u: 0.3 + 0.7 * np.sin(np.pi * np.minimum(u * 1.1, 1)) ** 0.7,
                        edge=0.6 * t_i * DEF, curl=rp['curl'] * DEF, curl_pow=3.0,
                        ruffle=DEF * float(os.environ.get('RS', 1.0)) * (0.02 + 0.085 * t_i), ruffle_octaves=int(os.environ.get('ROCT', 1)),
                        ruffle_freq=(2.5 + 2.5 * t_i, 4.0), ruffle_pow=2.0, skew=rp['skew'] * DEF, sway=rp['sway'] * L * DEF,
                        twist=0.25 * np.sin(i * 1.7) * DEF, thickness=lambda u, e: 0.012 * (1 - 0.65 * u),
                        edge_thin=float(os.environ.get('EDGETHIN', 0.25)), seed=rp['seed'])

WSX = (__import__('numpy').load(os.environ['WSX_FILE']) if os.environ.get('WSX_FILE') else None)      # optional per-petal width multiplier (set by the sector-need loop in scripts/apply_sector.py)

def width_at(wmax, t_i, u0):
    a = 0.62 + 0.2 * t_i; b = 0.45 + 0.35 * (1 - t_i); sm = np.clip(u0 / CLAW, 0, 1)
    return wmax * (0.10 + 0.90 * np.sin(np.pi * u0 ** a) ** b) * sm * sm * (3 - 2 * sm)

def Rx(a): c, sn = np.cos(a), np.sin(a); M = np.eye(4); M[1, 1], M[1, 2], M[2, 1], M[2, 2] = c, -sn, sn, c; return M

def build():
    n = NP; k = np.arange(n)
    t = 1 - k / (n - 1)                                  # k=0 outermost (t=1) ... last is the innermost (t=0)
    phi = k * GOLD
    theta = np.radians(5 + 72 * t ** 1.2)
    M0 = np.stack([rot('z', phi[i]) @ rot('y', theta[i]) @ basis() for i in range(n)])
    r0 = HUB * (0.03 + 0.05 * t)
    for i in range(n):
        M0[i, :3, 3] = rot('z', phi[i])[:3, :3] @ np.array([r0[i], 0, 0.02 + 0.03 * (1 - t[i])])
    tip = M0[:, :3, 3] + M0[:, :3, 1] * (0.5 + 0.55 * t[:, None] ** 0.8)       # where each petal points: coherent rules read this
    lean = np.array([np.cos(0.6), np.sin(0.6), 0.0])                           # the bloom leans toward this horizontal direction
    V = vary1.vary(M0, seed=11, pos=tip, channels=[
        vary1.value('lenmod', (0.88, 1.12), rule=vary1.noise_field(2.2, seed=1)),
        vary1.value('lean', (0.0, 1.0), rule=vary1.by_position(lambda P: 0.5 + 0.5 * (P[:, :2] @ lean[:2]) / np.maximum(np.linalg.norm(P[:, :2], axis=1), 1e-6))),
        vary1.value('skew', (-0.2, 0.2), rule=vary1.noise_field(3.0, seed=2)),
        vary1.value('sway', (-0.05, 0.05), rule=vary1.noise_field(2.5, seed=3)),
        vary1.value('curlmod', (-0.35, 0.35), rule=vary1.noise_field(2.0, seed=4)),
        vary1.value('hue', (-1, 1), rule=vary1.noise_field(2.0, seed=5)),
        vary1.value('seed', (0, 1000), noise=1.0),
    ])
    A = V.attrs; mats = V.mats.copy()
    RP = []
    for i in range(n):
        ti = t[i]
        L = (0.50 + 0.55 * ti ** 0.8) * A['lenmod'][i] * (1 + 0.14 * ti * (A['lean'][i] - 0.5))
        RP.append(dict(L=L, wmax=L * (0.27 + 0.06 * ti) * WF, curl=(CURL0 - (CURL0 + 0.75) * ti) + A['curlmod'][i] * (0.3 + 0.7 * ti),
                       skew=A['skew'][i], sway=A['sway'][i], seed=int(A['seed'][i])))
    # attachment radius derived from the petals' own widths (Vogel packing): each petal claims a square cell of its hub-boundary width,
    # so attach radius r = c*sqrt(rank from the centre), c = sqrt(mean cell area / pi). Replaces the hand-set HUB scale.
    wb = np.array([width_at(RP[i]['wmax'], t[i], 0.1) for i in range(n)])
    cell = (2 * wb) ** 2; c = np.sqrt(cell.mean() / np.pi) * FILL
    r_att = c * np.sqrt((n - 1 - np.arange(n)) + 0.5)
    if ATTACH == 'nest':       # per-layer radial offsets from nest1.stack_offsets (layout agent's tool), replaces the Vogel rule
        import nest1
        so = nest1.stack_offsets(np.degrees(theta), [RP[i]['L'] for i in range(n)], lambda u: 0.012 * (1 - 0.65 * u), clearance=CLEAR)
        o = np.argsort(theta); r_att = np.empty(n); r_att[o] = so.radii + R_MIN; NEST_MSG[0] = so.message()
    for i in range(n):
        mats[i][:3, 3] = rot('z', phi[i])[:3, :3] @ np.array([r_att[i], 0, 0.02 + 0.03 * (1 - t[i])])
    global R_ATT; R_ATT = r_att.copy()
    global HUB_REPORT; HUB_REPORT = dict(attach_span=float(r_att.max() - r_att.min()), vogel_outer_radius=float(r_att.max()), single_ring_radius=float((2 * wb).sum() / (2 * np.pi)), mean_wb=float(wb.mean()), c=float(c))
    # clearance: inner-first search over (outward tilt, width scale), cheapest change that leaves no violation
    order = list(range(n - 1, -1, -1)); done = []; WS = np.ones(n); unresolved = []; chosen = {}
    cands = sorted([(tl / 10.0 + (1 - w) * 2.0, tl, w) for tl in ((0, 1.5, 3, 4.5, 6, 8, 10) if SEARCH else (0,)) for w in ((1.0, 0.92, 0.84, 0.76, 0.68) if SEARCH else (1.0,))])
    clear = CLEAR
    for i in order:
        inner = done[-13:]; best = None
        if inner:
            IP = np.concatenate([p for p, _ in inner]); IN = np.concatenate([q for _, q in inner])
        for cost, tl, w in cands:
            sh = make_sheet(i, t[i], RP[i], w, 48, 24); Mi = mats[i] @ Rx(-np.radians(tl))
            P0 = sh.P.reshape(-1, 3); uu_ = sh.U.reshape(-1)
            Pw = P0 @ Mi[:3, :3].T + Mi[:3, 3]; Nw = sh.N.reshape(-1, 3) @ (Mi[:3, :3] / np.linalg.norm(Mi[:3, :3], axis=0)).T
            sel = uu_ > 0.3
            nv_ = int(sheet1.violations(Pw[sel], IP, IN, clear).sum()) if inner else 0
            if best is None or nv_ < best[0]: best = (nv_, tl, w, Pw[sel], Nw[sel])
            if nv_ == 0: break
        nv_, tl, w, Pw, Nw = best
        mats[i] = mats[i] @ Rx(-np.radians(tl)); WS[i] = w; done.append((Pw[::2], Nw[::2]))
        if nv_ > 0: unresolved.append(dict(petal=i, violating_points=nv_, tilt=tl, wscale=w))
        chosen[i] = (tl, w)
    global CLEAR_REPORT; CLEAR_REPORT = dict(unresolved=unresolved, chosen=chosen, n=n)
    skins = []
    CONEK = float(os.environ.get('CONEK', 0))     # cone law: half-width of a petal <= CONEK * attach radius (0 = off)
    if CONEK > 0:
        for i in range(n): WS[i] *= min(1.0, CONEK * (r_att[i] + R_MIN * 0) / RP[i]['wmax'])
    for i in range(n):
        sh = make_sheet(i, t[i], RP[i], WS[i] * (WSX[i] if WSX is not None else 1.0), int(80 * Q * (0.6 + 0.6 * t[i])), int(40 * Q))
        sh.idx, sh.rp, sh.ws = i, RP[i], WS[i] * (WSX[i] if WSX is not None else 1.0)
        skins.append((sh, mats[i], t[i], A['hue'][i]))
    return V, skins, t

def assemble():
    V, skins, t = build()
    P, N, C, S, GL = [], [], [], [], []
    RIMD = float(os.environ.get('RIMDENSE', 1))      # dense boundary row on/off
    for (sh, M, ti, hue) in skins:
        sc_ = np.linalg.norm(M[:3, 0])
        for side in (1, -1):
            p, nn, uv, T = sh.skin(side, M)
            Sg = sheet1.grid_spacing(p.reshape(sh.P.shape)) if os.environ.get('SPACING', 'grid') == 'grid' else np.full(sh.P.shape[:2], sh.cell * sc_ * 0.85)
            if RIMD:
                keep = np.ones(sh.P.shape[:2], bool); keep[:, 0] = False; keep[:, -1] = False      # outermost column replaced by the dense row
            else: keep = np.ones(sh.P.shape[:2], bool)
            vis = _vis(p, nn) & keep.reshape(-1)
            P.append(p[vis]); N.append(nn[vis]); C.append(petal_colour(uv[vis], ti, hue, side)); GL.append(vein_glow(uv[vis], ti)); S.append(Sg.reshape(-1)[vis])
            if RIMD:
                et = float(T.min()); ds = max(et / 3.0, 0.0015)
                rim_len = float(np.linalg.norm(np.diff(sh.P[:, 0], axis=0), axis=1).sum()) * sc_ * 1.2
                nf = int(np.clip(rim_len / ds, 50, 1500))
                fine = make_sheet(sh.idx, ti, sh.rp, sh.ws, nf, sh.P.shape[1])
                for col in (0, -1):
                    Pc = fine.P[:, col][:, None].repeat(1, 1); sk_ = fine.skin(side, M)
                    ii = np.arange(fine.P.shape[0]) * fine.P.shape[1] + (col % fine.P.shape[1])
                    pp, nq, uq = sk_[0][ii], sk_[1][ii], sk_[2][ii]
                    dd = np.linalg.norm(np.diff(pp, axis=0), axis=1); sp_ = np.maximum(np.r_[dd, dd[-1]], np.r_[dd[0], dd]) * 1.0
                    v2 = _vis(pp, nq)
                    P.append(pp[v2]); N.append(nq[v2]); C.append(petal_colour(uq[v2], ti, hue, side)); GL.append(vein_glow(uq[v2], ti)); S.append(sp_[v2])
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
