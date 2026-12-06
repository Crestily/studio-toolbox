"""Upper and lower lashes on the face assembly, built as tapered 3D strands and MEASURED, not placed by eye.

The base is skin_face's own multiscale mesh plus its eyeballs as meshes, so the frame goes through the densify path and
the skin is not under-sampled at a close camera. LASHLESS=1 gives the same base with no lashes: that is the before frame.

THE ROOT CURVE IS MEASURED FROM THE MESH, not a guessed arc. The eye slot is carved by an ellipsoid; the lid margin is
where the skin surface meets it. Rim vertices are the skin vertices the carve left standing on that surface (implicit
value of the carve ellipsoid within 0.95..1.15, front skin only); z(x) and y(x) are fitted to them, and every lash root
is placed on that fitted curve. The run prints the fit residual and the root-to-rim distance, so "roots on the margin"
is a number and not a claim.

Per strand, independently: length, fan angle in the lid plane, curl (the centreline is root + d0*L*u + curl*L*u^2, so the
strand leaves the margin straight and bends), and a radius taper from root to tip along a 6-sided tube. Density is
strands per mm of margin arc, printed beside the arc length it divides.
"""
import os, sys, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/core', ROOT + '/scenes']
import skin_face as S
import head_masses as HM
import eyes as EY

# ---------- base: skin mesh + eyeball meshes, all with faces (densify path) ----------
def mesh_part(V, F, colors, rough):
    A, B, C = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    N = np.cross(B - A, C - A)
    NV = np.zeros_like(V)
    for i in range(3):
        np.add.at(NV, F[:, i], N)
    NV /= np.maximum(np.linalg.norm(NV, axis=1, keepdims=True), 1e-12)
    return dict(verts=V, faces=F, normals=NV, colors=colors, rough=rough)

PARTS = [mesh_part(S.R.V, S.R.F, (0.72, 0.60, 0.52), 0.55)]
for s in (1, -1):
    _EV, _EF, _EC = EY.eyeball(HM.eye_center(s), HM.EYE_R)
    PARTS.append(mesh_part(_EV, _EF, (0.90, 0.89, 0.87), 0.15))

LIGHTS = S.LIGHTS; ENV = S.ENV; EXPOSURE = S.EXPOSURE
# eye close-up: frame derived from the eye itself (25 mm globe plus a 4 mm margin), not chosen by hand
_cx, _cy, _cz = HM.eye_center(1)
_HALF = (HM.EYE_R + 0.008)
_FOV = 18.0
_DIST = _HALF / np.tan(np.radians(_FOV / 2))
CAM = dict(pos=(_cx + 0.004, _cy - _DIST, _cz + 0.016), target=(_cx, _cy, _cz - 0.002), fov=_FOV)

# ---------- the margin, measured ----------
_V, _F = HM.head()
_a, _ay, _b = 0.0126, 0.032, 0.0034          # the eye slot carve's half-axes (head_masses)
def margin(s):
    ec = HM.eye_center(s)
    q = ((_V[:, 0] - ec[0]) / _a) ** 2 + ((_V[:, 1] + 0.086) / _ay) ** 2 + ((_V[:, 2] - ec[2]) / _b) ** 2
    rim = _V[(q > 0.95) & (q < 1.15) & (_V[:, 1] < -0.078)]
    up = rim[rim[:, 2] > ec[2] + 0.0012]; lo = rim[rim[:, 2] < ec[2] - 0.0012]
    return ec, up, lo

def fit_curve(P):
    """z(x) and y(x) fitted to the rim points; x is sorted by arc position along the margin."""
    o = np.argsort(P[:, 0]); P = P[o]
    cz = np.polyfit(P[:, 0], P[:, 2], 4); cy = np.polyfit(P[:, 0], P[:, 1], 2)
    res = float(np.abs(np.polyval(cz, P[:, 0]) - P[:, 2]).max())
    return cz, cy, res

def tube(P, r, nu=6):
    T = np.gradient(P, axis=0); T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-12)
    up = np.array([0.0, 0.0, 1.0]); rings = []
    for i in range(len(P)):
        t = T[i]; n1 = np.cross(t, up)
        if np.linalg.norm(n1) < 1e-6: n1 = np.cross(t, np.array([0.0, 1.0, 0.0]))
        n1 /= np.linalg.norm(n1); n2 = np.cross(t, n1)
        a = np.linspace(0, 2 * np.pi, nu, endpoint=False)
        rings.append(P[i] + r[i] * (np.cos(a)[:, None] * n1 + np.sin(a)[:, None] * n2))
    V = np.vstack(rings)
    F = []
    for i in range(len(P) - 1):
        for j in range(nu):
            j2 = (j + 1) % nu
            F.append([i * nu + j, (i + 1) * nu + j, (i + 1) * nu + j2])
            F.append([i * nu + j, (i + 1) * nu + j2, i * nu + j2])
    return V, np.array(F, int)

rng = np.random.RandomState(11)
STEP = 0.00005          # ring pitch along a strand: 0.05 mm, the pixel pitch of this camera
REPORT = []

def lash_row(s, cz, cy, n, L0, L1, r0, fan0, fan1, curl0, curl1, zsign, long_frac=0.0):
    ec = HM.eye_center(s)
    xs = np.linspace(ec[0] - _a * 0.985, ec[0] + _a * 0.985, 400)
    zs = np.polyval(cz, xs); ys = np.polyval(cy, xs)
    arc = np.concatenate([[0], np.cumsum(np.hypot(np.diff(xs), np.diff(zs)))])
    Larc = float(arc[-1])
    t = np.linspace(0.02, 0.98, n)
    xi = np.interp(t * Larc, arc, xs)
    Vs = []; Fs = []; off = 0; roots = []
    for i, tt in enumerate(t):
        z = float(np.polyval(cz, xi[i])); y = float(np.polyval(cy, xi[i]))
        root = np.array([xi[i], y - 0.00018, z + zsign * 0.00010])
        roots.append(root)
        # length: longest over the lateral third, shortest at the medial corner
        L = L0 + (L1 - L0) * np.sin(np.pi * np.clip(tt * 0.9 + 0.05, 0, 1)) ** 0.7 + rng.normal(0, 0.0006)
        if long_frac > 0 and tt > 0.55 and rng.rand() < long_frac:
            L *= 1.22                                     # a few strands break the silhouette
        fan = np.radians(fan0 + (fan1 - fan0) * tt) * s   # fan angle in the lid plane, medial to lateral
        d0 = np.array([np.sin(fan), -0.62, np.cos(fan) * zsign])
        d0 /= np.linalg.norm(d0)
        curl = curl0 + (curl1 - curl0) * rng.rand()
        cd = np.array([np.sin(fan) * 0.45, 0.72, -zsign * 0.35]); cd /= np.linalg.norm(cd)
        NR = max(8, int(L / STEP))
        u = np.linspace(0, 1, NR)[:, None]
        P = root + d0 * L * u + cd * L * curl * u ** 2
        rr = r0 * (1.0 - 0.72 * u[:, 0]) + 0.000015
        v, f = tube(P, rr)
        Vs.append(v); Fs.append(f + off); off += len(v)
    V = np.vstack(Vs); F = np.vstack(Fs)
    roots = np.array(roots)
    # root position against the margin it was fitted to, and against the actual rim vertices
    dev_fit = float(np.abs(np.polyval(cz, roots[:, 0]) - roots[:, 2]).max())
    rim_all = np.vstack([_V[(_V[:, 2] > HM.eye_center(s)[2])] if zsign > 0 else _V[(_V[:, 2] < HM.eye_center(s)[2])]])
    q = ((rim_all[:, 0] - ec[0]) / _a) ** 2 + ((rim_all[:, 1] + 0.086) / _ay) ** 2 + ((rim_all[:, 2] - ec[2]) / _b) ** 2
    rim = rim_all[(q > 0.95) & (q < 1.15) & (rim_all[:, 1] < -0.078)]
    d = np.min(np.linalg.norm(roots[:, None, :] - rim[None, :, :], axis=2), axis=1)
    return V, F, dict(n=n, Larc=Larc, dens=n / Larc, root_rim_max=float(d.max()), root_rim_med=float(np.median(d)),
                      L=(L0, L1), fan=(fan0, fan1), curl=(curl0, curl1), r0=r0, dev_fit=dev_fit)

ALLV = []; ALLF = []; off = 0
for s in (1, -1):
    ec, up, lo = margin(s)
    cz, cy, res = fit_curve(up)
    V, F, rep = lash_row(s, cz, cy, n=110, L0=0.0060, L1=0.0115, r0=0.000070, fan0=-16.0, fan1=34.0,
                         curl0=0.10, curl1=0.42, zsign=1, long_frac=0.05)
    rep['fit_res'] = res; rep['side'] = 'right' if s > 0 else 'left'; rep['row'] = 'upper'
    REPORT.append(rep); ALLV.append(V); ALLF.append(F + off); off += len(V)
    czl, cyl, resl = fit_curve(lo)
    V, F, rep = lash_row(s, czl, cyl, n=55, L0=0.0030, L1=0.0055, r0=0.000045, fan0=-30.0, fan1=6.0,
                         curl0=0.05, curl1=0.20, zsign=-1, long_frac=0.0)
    rep['fit_res'] = resl; rep['side'] = 'right' if s > 0 else 'left'; rep['row'] = 'lower'
    REPORT.append(rep); ALLV.append(V); ALLF.append(F + off); off += len(V)

LV = np.vstack(ALLV); LF = np.vstack(ALLF)
A, B, C = LV[LF[:, 0]], LV[LF[:, 1]], LV[LF[:, 2]]
N = np.cross(B - A, C - A)
NV = np.zeros_like(LV)
for i in range(3):
    np.add.at(NV, LF[:, i], N)
NV /= np.maximum(np.linalg.norm(NV, axis=1, keepdims=True), 1e-12)

for r in REPORT:
    print('%s %s: %d strands over %.2f mm of margin = %.2f per mm; fit residual %.3f mm; root to rim max %.3f mm (median %.3f); '
          'length %.1f-%.1f mm; fan %+.0f to %+.0f deg; curl %.2f-%.2f of length; root dia %.0f um'
          % (r['side'], r['row'], r['n'], r['Larc'], r['dens'], r['fit_res'], r['root_rim_max'], r['root_rim_med'],
             r['L'][0] * 1e3, r['L'][1] * 1e3, r['fan'][0], r['fan'][1], r['curl'][0], r['curl'][1], r['r0'] * 2e6))

if os.environ.get('LASHLESS') != '1':
    PARTS.append(dict(verts=LV, faces=LF, normals=NV, colors=(0.045, 0.038, 0.034), rough=0.85, spacing=STEP))
print('lashes: %d verts %d faces on %d parts' % (len(LV), len(LF), len(PARTS)))
