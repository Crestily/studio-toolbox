"""scenes/calla.py: a calla lily from general tools only. One spathe (a single sheet) and one spadix (a swept club), a stem.
Same pipeline as flower_legend: sheet1.sheet -> skin(side) -> per-face colour -> transmit1 backlight -> shade1.render_parts.
Local sheet frame: x across, y along (up the funnel), z toward the inside / the opening. Scene frame: x, y = -z (front is -Y, toward
the camera), z = y (up). CLAY=1 turns all colour and light transport off (flat grey albedo, no emissive)."""
import os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core')]
import sheet1, transmit1, core13, core41, surf1
from surf1 import curve_points

Q = float(os.environ.get('Q', '1.0')); CLAY = os.environ.get('CLAY', '0') == '1'
LIGHT = np.array([-0.55, -0.45, 0.70]); LIGHT = LIGHT / np.linalg.norm(LIGHT)
def smoothstep(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

L = 1.0
THICK = 0.006
WIDTH = np.array([float(os.environ.get('W0', 0.09)), 0.10, 0.12, 0.18, 0.32, 0.52, 0.46, 0.22, 0.0]) * L       # half-width, 9 stations along u
def wrap_of(u):                                    # radians of cross-section: overlapped tube at the throat, open flare at the top
    return np.pi * np.interp(u, [0, 0.30, 0.50, 0.72, 1.0], [2.5, 2.4, 1.75, 1.20, 1.0])
SPINE = [(0, 0), (0.35 * L, 0.0), (0.7 * L, -0.015), (1.0 * L, -0.06)]
PITCH = float(os.environ.get('PITCH', 0.0165))   # radial gap per turn: half-thicknesses (0.006) + 0.008 clearance + margin
SHEET_KW = dict(wrap=wrap_of, wrap_pitch=PITCH, follow=True, curl=float(os.environ.get('CURL', -0.9)), curl_pow=3.5, edge=-0.03, ruffle=0.006, ruffle_freq=(2.0, 3.0),
                thickness=lambda u, e: THICK * (1 - 0.35 * u), edge_thin=0.35, seed=3)

def make_sheet(nu=None, nv=None):
    return sheet1.sheet(SPINE, WIDTH, nu=nu or int(260 * Q), nv=nv or int(200 * Q), **SHEET_KW)

def to_scene(p):
    return np.stack([p[:, 0], -p[:, 2], p[:, 1]], 1)

def spathe_colour(UV, side):
    """Per-face colour of ONE sheet, no part ids: a function of (u, v, face). Inside deepens toward the throat, outside is paler."""
    u, v = UV[:, 0], UV[:, 1]; e = np.abs(v)
    inner = sheet1.ramp(u, [(0, (0.45, 0.04, 0.16)), (0.30, (0.70, 0.10, 0.30)), (0.65, (0.92, 0.38, 0.52)), (1.0, (1.0, 0.72, 0.76))])
    outer = sheet1.ramp(u, [(0, (0.62, 0.74, 0.42)), (0.18, (0.90, 0.62, 0.62)), (0.55, (0.95, 0.52, 0.62)), (1.0, (1.0, 0.80, 0.82))])
    c = inner if side > 0 else outer
    rim = smoothstep(0.80, 1.0, e)
    return np.clip(c * (1 - 0.2 * rim)[:, None] + 0.2 * rim[:, None] * np.array([1.0, 0.9, 0.9]), 0, 1.2)

def spadix_mesh():
    """Swept club: a spine and a section(u) with a swell, as a signed-distance sweep with round caps, meshed by fuse. No new code."""
    ctrl = np.array([[0, 0.42 * L, 0.0], [0, 0.55 * L, 0.01], [0, 0.72 * L, 0.05]])
    r = lambda u: 0.016 + 0.020 * np.sin(np.pi * np.clip(0.15 + 0.85 * u, 0, 1)) ** 0.7
    f = core41.sweep_field(ctrl, lambda u: (r(u), r(u), 2.0), ds=0.003, up=(0, 0, 1), cap='round')
    return core41.fuse([f], k=0.005, h=0.0035)

def assemble(cam_pos=(0, -3.2, 0.5)):
    sh = make_sheet(); cp = np.asarray(cam_pos, float)
    P, N, C, S = [], [], [], []
    for side in (1, -1):
        p, nn, uv, T = sh.skin(side); p, nn = to_scene(p), to_scene(nn)
        vis = ((cp[None] - p) * nn).sum(1) > -0.2                      # keep faces turned toward the camera (thin-sheet z-fight fix)
        P.append(p[vis]); N.append(nn[vis]); C.append(spathe_colour(uv[vis], side)); S.append(np.full(vis.sum(), sh.cell * 0.9))
    P, N, C, S = map(np.concatenate, (P, N, C, S))
    parts = []
    if CLAY:
        parts.append(dict(verts=P, normals=N, colors=np.tile([0.78, 0.78, 0.76], (len(P), 1)), rough=0.6, spacing=S))
    else:
        gap = transmit1.depth_gap(P, LIGHT)
        E = transmit1.backlight(P, N, C, LIGHT, light_color=(1.0, 0.93, 0.85), gain=1.2, sigma=7.0, own_thickness=0.02, tint_pow=1.3, gap=gap)
        parts.append(dict(verts=P, normals=N, colors=C, emissive=E, rough=0.45, spacing=S))
    V, F = spadix_mesh(); V = to_scene(V); Nv = surf1.normals(V, F)
    sc = np.tile([0.78, 0.78, 0.76], (len(V), 1)) if CLAY else np.tile([0.95, 0.78, 0.25], (len(V), 1))
    parts.append(dict(verts=V, normals=Nv, colors=sc, rough=0.7, spacing=0.004, faces=F))
    sc_ = np.array([[0, 0.0, 0.0], [0.0, 0.0, -0.3], [0.03, 0.02, -0.7], [0.12, 0.05, -0.8]])
    stv, stn, _ = core13.strands_to_cloud(curve_points(sc_, 14)[None], width=0.018, taper=0.0, flat=1.0, sides=14, step=0.005)
    parts.append(dict(verts=stv, normals=stn, colors=np.tile([0.78, 0.78, 0.76] if CLAY else [0.18, 0.40, 0.22], (len(stv), 1)), rough=0.6, spacing=0.007))
    return parts, sh

TARGET = (0.0, 0.0, 0.55)
LIGHTS = [dict(dir=tuple(LIGHT), color=(1.0, 0.93, 0.85), intensity=1.0, shadow=True),
          dict(dir=(0.7, -0.2, 0.3), color=(0.45, 0.55, 1.0), intensity=0.45, shadow=False)]
ENV = dict(sky=(0.28, 0.28, 0.28), ground=(0.28, 0.28, 0.28))   # one flat neutral ambient, no gradient
VIEWS = dict(front=(0, -2.4, 0.60), three4=(1.5, -1.9, 1.05), side=(2.4, 0.0, 0.60))
if CLAY:
    for _l in LIGHTS: _l['color'] = (1.0, 1.0, 1.0)      # clay: neutral lights too, so no tint reads as colour
