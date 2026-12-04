"""scenes/seedhead.py: one composite flower head on a nodding stem, built from general tools only. Every number for the subject lives here.
No tool in core/ knows this subject. Tools used:
  phyllo1   divergence-angle spiral placement on a surface of revolution + read-back measurement (NEW, general)
  core41    sweep_field (stem and head solids), fuse (one mesh), own1.channels (per-part colour from ownership and (u, phi))
  sheet1    thin sheets (ray petals, bracts) with cup / curl / ruffle / twist, push_apart clearance (reused from the flower agent)
  surf1     sweep + star section (the small tubular instance), normals
  layout1   Instances (one template, N matrices, bake)
  vary1     per-instance variation, as in flower_legend
Placement law taken from flower_legend: golden-angle azimuth by index, size and angle as smooth functions of t = index fraction, per-instance
variation through vary1 rules, then sheet1.push_apart until clearance holds. What this scene adds to that law: the spiral radius law, the
surface the spiral sits on, and the head frame that nods."""
import os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core')]
import sheet1, vary1, phyllo1, layout1, core41, own1, surf1, bend1

Q = float(os.environ.get('Q', '1.0'))
NF = int(os.environ.get('NFLORETS', 1000))                 # small tubular instances on the spiral
NR = int(os.environ.get('NRAYS', 34))                       # large flat sheets, ring, same divergence angle
NB = int(os.environ.get('NBRACTS', 42))
R_D = 0.47                                                  # spiral radius (metres-ish scene units)
R_SUB = 0.50                                                # radius of the solid under it
CAP_DEPTH = float(os.environ.get('DOME', 0.30))             # front cap depth as a fraction of R_SUB: how much the disc curves
NOD = np.radians(float(os.environ.get('NOD', 32)))          # how far the head axis points below horizontal
CLEAR = 0.006

def smoothstep(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

# ------------------------------------------------------------------ head frame and the solid (stem + head), one fused mesh
O = np.zeros(3)
T_AX = np.array([0.0, -np.cos(NOD), -np.sin(NOD)])          # face direction = end tangent of the stem
H_LEN = 0.34
B_PT = O - T_AX * H_LEN                                      # back of the head solid
HEAD_FRAME = layout1.frame(O, x=(1, 0, 0), z=T_AX)           # z = T_AX, so the spiral's axis is the stem's end tangent

def stem_ctrl():
    tail = [B_PT - T_AX * 0.40, B_PT - T_AX * 0.20, B_PT + T_AX * 0.12]
    base = [(0.10, 0.85, -2.4), (0.06, 0.90, -1.4), (0.02, 0.88, -0.5), (0.0, 0.80, 0.15)]
    return np.array(base + [tuple(p) for p in tail])

def solids():
    sc = stem_ctrl()
    stem = core41.sweep_field(sc, lambda u: (0.024 - 0.006 * u, 0.024 - 0.006 * u, 2.0), up=(1, 0, 0), cap='round')
    # head: straight run along the axis, radius profile from the back (s = H_LEN) to the face (s = 0)
    hp = np.array([O - T_AX * H_LEN, O - T_AX * H_LEN * 0.5, O])
    s_k = np.array([H_LEN, 0.30, 0.22, 0.14, 0.07, 0.03, 0.0]); r_k = np.array([0.03, 0.17, 0.30, 0.40, 0.46, 0.49, R_SUB])
    def sec(u):
        s = (1 - np.asarray(u)) * H_LEN; r = np.interp(-s, -s_k, r_k); return r, r, 2.0
    head = core41.sweep_field(hp, sec, up=(1, 0, 0), cap='round', cap_depth=CAP_DEPTH)
    return stem, head

def body_mesh(h=0.0055):
    stem, head = solids(); fields = [stem, head]
    V, F, owner, blend, W = core41.fuse(fields, k=[0.0, 0.05], h=h, coarse=4, return_owner=True, full_weights=True)
    ch = own1.channels(fields, V, k=[0.0, 0.05])
    return V, F, ch, fields

# ------------------------------------------------------------------ colours
def ray_colour(UV, tier, side, seed):
    u, v = UV[:, 0], UV[:, 1]; e = np.abs(v)
    c = sheet1.ramp(u, [(0, (0.80, 0.42, 0.03)), (0.18, (0.98, 0.64, 0.04)), (0.6, (1.0, 0.78, 0.06)), (1.0, (1.0, 0.82, 0.18))])
    w = sheet1.smooth_noise(u * 2.0, v * 2.0, seed=seed) * 0.03
    vein = np.abs(np.cos(np.pi * 7.0 * (v + w))); vein = smoothstep(0.80, 1.0, vein) * smoothstep(0.05, 0.3, u)
    c = c * (1 - 0.16 * vein)[:, None] * (1 - 0.10 * tier)
    c = c * (1 - 0.18 * smoothstep(0.8, 1.0, e))[:, None]
    if side < 0: c = c * 0.92 + 0.05
    return np.clip(c, 0, 1.2)

def bract_colour(UV):
    u, v = UV[:, 0], UV[:, 1]
    c = sheet1.ramp(u, [(0, (0.20, 0.32, 0.09)), (0.5, (0.27, 0.40, 0.12)), (1.0, (0.36, 0.38, 0.12))])
    vein = smoothstep(0.85, 1.0, np.abs(np.cos(np.pi * 3.0 * v)))
    return c * (1 - 0.15 * vein)[:, None]

def floret_colours(rr, zz, seed):
    """rr: r/R per instance (n,), zz: height fraction on the template (m,) -> per-instance base colour (n,3) and per-vertex tip weight (m,)."""
    base = sheet1.ramp(rr, [(0, (0.30, 0.33, 0.09)), (0.10, (0.22, 0.20, 0.06)), (0.3, (0.17, 0.09, 0.04)), (0.55, (0.13, 0.065, 0.03)), (1.0, (0.10, 0.05, 0.025))])
    return base

# ------------------------------------------------------------------ the three part types
def build_florets():
    """The tiny instances: one template, NF placements from phyllo1, size from the measured neighbour spacing."""
    stem, head = solids()
    surf = phyllo1.profile_from_field(head, HEAD_FRAME, r_max=R_SUB, z_span=(-0.5, 0.5))
    r, th = phyllo1.spiral(NF, R_D)
    tilt = lambda t: np.radians(4 + 26 * t ** 1.5)                    # lean outward, more toward the rim
    M0 = phyllo1.place(r, th, surf, frame=HEAD_FRAME, tilt=tilt, R=R_D, lift=-0.004)
    sp = phyllo1.neighbour_spacing(M0[:, :3, 3])                      # size derived from the placement, not typed
    rr = r / R_D
    V = vary1.vary(M0, seed=3, channels=[vary1.scale((0.92, 1.08), noise=1.0), vary1.rotate('z', (-180, 180), noise=1.0),
                                          vary1.rotate('x', (-4, 4), noise=1.0), vary1.value('hue', (-1, 1), noise=1.0)])
    M = V.mats.copy()
    width = 0.50 * sp * 0.98; height = sp * (0.55 + 0.75 * rr ** 1.3)
    M[:, :3, 0] *= width[:, None]; M[:, :3, 1] *= width[:, None]; M[:, :3, 2] *= height[:, None]
    # template: a 5-lobed tube, unit radius, unit height, flaring toward the top; surf1.star is the 5-lobe loop
    sec = surf1.star(15, points=5, r_out=1.0, r_in=0.62, round_=0.5)
    path = np.array([[0, 0, 0], [0, 0, 0.5], [0, 0, 1.0]])
    tv, tf = surf1.sweep(path, sec, scale=lambda s: 0.62 + 0.38 * smoothstep(0.3, 1.0, s), stations=6, n=15, samples=1, caps='both')
    inst = layout1.Instances((tv, tf), M)
    Vb, Fb = inst.bake()
    nt = len(tv)
    zfrac = np.tile(np.clip(tv[:, 2], 0, 1), len(M))
    base = np.repeat(floret_colours(rr, None, 0) * (1 + 0.12 * V.attrs['hue'])[:, None], nt, axis=0)
    # open ring: lobes (top of the template) go pollen yellow where the florets have opened (mid to outer disc)
    openw = np.repeat(smoothstep(0.32, 0.55, rr) * (1 - smoothstep(0.88, 1.0, rr)), nt)
    tip = smoothstep(0.78, 1.0, zfrac) * openw
    col = base * (1 - tip[:, None]) + tip[:, None] * np.array([0.78, 0.50, 0.07]) * (0.85 + 0.15 * np.repeat(V.attrs['hue'], nt))[:, None]
    col *= (0.75 + 0.25 * smoothstep(0.0, 0.7, zfrac))[:, None]
    N = surf1.normals(Vb, Fb)
    spacing = np.repeat(np.clip(sp * 0.14, 0.002, 0.005), nt)
    info = dict(M=M0, r=r, surf=surf, spacing=sp, measured=phyllo1.measure(M0, HEAD_FRAME), n_verts=len(Vb))
    return dict(verts=Vb, normals=N, colors=col, rough=0.6, spacing=spacing, faces=Fb if os.environ.get('DENSIFY') else None), info

def _sheet_part(skins, cam, colour_fn, rough=0.5):
    P, N, C, S = [], [], [], []
    for (sh, M, tier, seed, kind) in skins:
        for side in (1, -1):
            p, nn, uv, T = sh.skin(side, M)
            vis = ((cam[None] - p) * nn).sum(1) > 0
            p, nn, uv = p[vis], nn[vis], uv[vis]
            if not len(p): continue
            P.append(p); N.append(nn); C.append(colour_fn(uv, tier, side, seed)); S.append(np.full(len(p), sh.cell * 0.85 * np.linalg.norm(M[:3, 0])))
    return dict(verts=np.concatenate(P), normals=np.concatenate(N), colors=np.concatenate(C), rough=rough, spacing=np.concatenate(S))

def build_rays(surf):
    """Large flat sheets on one ring, same divergence angle as the spiral; two tiers (alternate by azimuth rank) so neighbours overlap."""
    r, th = phyllo1.ring(NR, R_D)
    rank = np.argsort(np.argsort(th)); tier = (rank % 2).astype(float)       # 0 back tier, 1 front tier
    legacy = bool(os.environ.get('LEGACY_RAYS'))
    M0 = phyllo1.place(r, th, surf, frame=HEAD_FRAME, tilt=(np.radians(-4) - np.radians(7) * (1 - tier)) if legacy else 0.0, lift=0.004 + 0.010 * tier, R=R_D)
    V = vary1.vary(M0, seed=11, channels=[vary1.scale((0.92, 1.08), noise=1.0), vary1.rotate('z', (-5, 5), noise=1.0, space='local'),
                                           vary1.rotate('y', (-4, 4), noise=1.0), vary1.value('seed', (0, 1000), noise=1.0)])
    skins = []; tips = []
    T_RAY = 0.004
    FLEX = bend1.flex_from_droop(0.42, T_RAY, -0.9)           # the one material number: a ray 0.42 long hanging flat droops 0.9 rad at the tip
    for i in range(NR):
        ti = tier[i]; L = 0.42 - 0.04 * ti
        uu = np.linspace(0, 1, 13)
        shape = (0.10 + 0.90 * np.sin(np.pi * uu ** 0.62) ** 0.7); shape[-1] = 0.0
        if legacy:
            wmax = 0.075 + 0.006 * ti
            spine = [(0, 0), (0.33 * L, 0.006), (0.66 * L, 0.006), (L, -0.012)]; curl = -0.35 - 0.3 * (1 - ti)
        else:
            wmax = bend1.ring_halfwidth(NR, R_D, 0.33 * L, tiers=2, cover=0.85) / shape.max()      # width derived from the ring it must fill
            gl = bend1.gravity_in_frame(V.mats[i])                                                 # gravity in this ray's own frame (includes the nod)
            spine = bend1.blade_spine(L, T_RAY, FLEX, gl, n=14); curl = 0.0; tips.append(bend1.blade_spine.last['tip_angle'])
        width = shape * wmax
        sh = sheet1.sheet(spine, width, nu=int(46 * Q), nv=int(20 * Q), cup=-1.4, cup_profile=lambda u: 0.2 + 0.8 * np.sin(np.pi * np.minimum(u * 1.1, 1)) ** 0.7,
                          edge=0.0, curl=curl, curl_pow=2.5, ruffle=0.006, ruffle_freq=(2.0, 3.0), twist=0.15 * np.sin(i * 1.7),
                          thickness=lambda u, e: T_RAY * (1 - 0.5 * u), seed=int(V.attrs['seed'][i]))
        skins.append([sh, V.mats[i], ti, int(V.attrs['seed'][i]), 'ray'])
    # clearance: rotate each front-tier sheet about its hinge until it stands off the two back-tier neighbours (flower agent's push_apart)
    def Rx(a): c, sn = np.cos(a), np.sin(a); M = np.eye(4); M[1, 1], M[1, 2], M[2, 1], M[2, 2] = c, -sn, sn, c; return M
    samp = [(lambda p, uv: p[uv[:, 0] > 0.25][::4])(*s[0].skin(1)[::2]) for s in skins]
    order = [i for i in np.argsort(th) if tier[i] == 0] + [i for i in np.argsort(th) if tier[i] == 1]      # back tier first
    az = np.argsort(th); pos = {int(i): k for k, i in enumerate(az)}
    inner_of = []
    for j, i in enumerate(order):
        nb = [int(az[(pos[int(i)] + d) % NR]) for d in (-1, 1)] if tier[i] == 1 else []
        inner_of.append([order.index(x) for x in nb])
    def make(j, ang):
        i = order[j]; M = skins[i][1] @ Rx(-ang); p = samp[i]; return p @ M[:3, :3].T + M[:3, 3]
    extra, rep = sheet1.push_apart(make, np.zeros(NR), None, inner_of, CLEAR, step_deg=1.0, max_deg=12.0)
    for j, i in enumerate(order): skins[i][1] = skins[i][1] @ Rx(-extra[j])
    return skins, dict(M=M0, clearance_report=rep, pushed_deg=np.degrees(extra).max(), tip_angles=np.array(tips))

def build_bracts(surf):
    r, th = phyllo1.ring(NB, R_D * 0.94)
    t = np.arange(NB) / (NB - 1)
    M0 = phyllo1.place(r, th, surf, frame=HEAD_FRAME, tilt=np.radians(52) + np.radians(25) * t, lift=-0.045 - 0.04 * t, R=R_D)
    V = vary1.vary(M0, seed=23, channels=[vary1.scale((0.9, 1.1), noise=1.0), vary1.rotate('z', (-6, 6), noise=1.0), vary1.value('seed', (0, 1000), noise=1.0)])
    skins = []
    for i in range(NB):
        L = 0.24 + 0.05 * t[i]; wmax = 0.055
        spine = [(0, 0), (0.4 * L, 0.01), (0.75 * L, 0.0), (L, -0.05)]
        uu = np.linspace(0, 1, 13); width = (np.sin(np.pi * np.minimum(uu * 0.8, 1)) ** 0.8 * (1 - 0.5 * uu ** 3)) * wmax; width[0] = 0.02; width[-1] = 0.0
        sh = sheet1.sheet(spine, width, nu=int(30 * Q), nv=int(14 * Q), cup=2.0, curl=0.4, curl_pow=2.0, ruffle=0.004, thickness=0.005, seed=int(V.attrs['seed'][i]))
        skins.append([sh, V.mats[i], t[i], int(V.attrs['seed'][i]), 'bract'])
    return skins

# ------------------------------------------------------------------ assemble
def assemble(cam_pos, clay=False):
    import time
    tm = {}; t0 = time.time()
    bv, bf, ch, fields = body_mesh(); bn = surf1.normals(bv, bf)
    # per-part colour: stem green; head by (u along the head) from own1 channels: back cone green-brown, face brown
    Wc = ch['Wc']; ws = Wc[:, 0]; wh = Wc[:, 1]; uh = np.nan_to_num(ch['U'][:, 1], nan=0.5)
    stem_c = np.array([0.18, 0.30, 0.10]); back_c = sheet1.ramp(uh, [(0.0, (0.22, 0.32, 0.10)), (0.7, (0.24, 0.30, 0.09)), (0.9, (0.13, 0.08, 0.03)), (1.0, (0.10, 0.06, 0.03))])
    bcol = ws[:, None] * stem_c + wh[:, None] * back_c; bcol = bcol / np.maximum(ws + wh, 1e-6)[:, None]
    tm['body'] = time.time() - t0; t0 = time.time()
    fp, finfo = build_florets(); tm['florets'] = time.time() - t0; t0 = time.time()
    surf = finfo['surf']
    rays, rinfo = build_rays(surf); tm['rays'] = time.time() - t0; t0 = time.time()
    bracts = build_bracts(surf); tm['bracts'] = time.time() - t0
    cam = np.asarray(cam_pos, float)
    parts = [dict(verts=bv, normals=bn, colors=bcol, rough=0.7, spacing=0.005, faces=bf if os.environ.get('DENSIFY') else None), fp,
             _sheet_part(rays, cam, lambda uv, tier, side, seed: ray_colour(uv, tier, side, seed)),
             _sheet_part(bracts, cam, lambda uv, tier, side, seed: bract_colour(uv))]
    names = ['body', 'florets', 'rays', 'bracts']
    if clay:
        for p in parts:
            p['colors'] = np.full((len(p['verts']), 3), 0.72); p['rough'] = 0.85; p.pop('emissive', None)
    return parts, names, dict(florets=finfo, rays=rinfo, timings=tm, surf=surf)

TARGET = (0.0, -0.15, -0.12)
def cams():
    T = T_AX; side = np.array([1.0, 0, 0]); up0 = np.cross(side, T)
    c = np.array(TARGET)
    return {
        'front': dict(pos=tuple(c + T * 2.7), target=tuple(c), fov=34),                                   # along the head axis
        'three_quarter': dict(pos=(1.75, -2.35, 1.35), target=TARGET, fov=36),
        'side': dict(pos=(3.2, -0.2, 0.0), target=(0, -0.1, -0.05), fov=34),
        'macro': dict(pos=tuple(c + T * 1.2 + np.array([0.35, 0, 0.25])), target=tuple(c + T * 0.1), fov=24),
    }
LIGHTS = [dict(dir=(0.5, -0.55, 0.65), color=(1.0, 0.95, 0.88), intensity=1.0, shadow=True),
          dict(dir=(-0.7, 0.2, 0.3), color=(0.55, 0.65, 0.9), intensity=0.35, shadow=False)]
