# Test subject for the toolbox: a closed solid swept along a 3D log-spiral by a section that grows with the path,
# ribbed along the spiral, with a hollow open end. Judged by eye, never scored (no reference).
# Tools used: core41.sweep_field(pieces=), core41.modulate, core41.film_tint, core14.round_cut, core12.mesh_extract.
import os, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'core')]
import core41 as C
from core12 import mesh_extract
from core14 import round_cut

H = float(os.environ.get('MESHH', 0.007))
GROW = 3.1                                   # growth ratio per turn
b = np.log(GROW) / (2 * np.pi)
TH_AP = float(os.environ.get('THAP', 5.833 * np.pi))   # path angle at the open end
TH0 = 0.0
EXT = 0.45                                   # path continued past the open end, then cut by a plane
RIBS = float(os.environ.get('RIBS', 90))     # growth lines per turn
RIB_AMP = float(os.environ.get('RIBAMP', 0.010))
WALL = float(os.environ.get('WALL', 0.03))
CHAMBER = float(os.environ.get('CHAMBER', 2.6))   # angular length of the hollow run, radians

th = np.linspace(TH0, TH_AP + EXT, 900)
Rr = np.exp(b * (th - TH_AP))
ctrl = np.stack([Rr * np.cos(th), Rr * np.sin(th), 0 * th], 1)
# arclength -> angle map for the sweep parameter u (needed to express "per turn" patterns)
seg = np.hypot(np.diff(ctrl[:, 0]), np.diff(ctrl[:, 1])); sarc = np.concatenate([[0], np.cumsum(seg)]); sarc /= sarc[-1]
th_of_u = lambda u: np.interp(u, sarc, th)
R_of_u = lambda u: np.exp(b * (th_of_u(u) - TH_AP))

def section(u):
    R = R_of_u(u)
    tap = np.clip(np.sqrt(np.clip(1 - (1 - np.clip(u / 0.015, 0, 1)) ** 2, 0, 1)), 0.05, 1)   # rounded start
    return 0.50 * R * tap, 0.55 * R * tap, 2.3 + 0 * u

f0 = C.sweep_field(ctrl, section, ds=0.006, up=(0, 0, 1), pieces=14)

def ribs(u, ph):
    t = th_of_u(u)
    outer = np.clip(0.55 + 0.45 * np.sin(ph), 0, 1)          # stronger on the outer side of the coil
    return RIB_AMP * R_of_u(u) * (0.5 + 0.5 * np.cos(RIBS * t)) * outer * np.clip((TH_AP - t) / 0.2 + 1, 0, 1)

f1 = C.modulate(f0, ribs)
# open end: cut by the plane across the path at TH_AP, lip rounded
from core8 import smax_safe
u_ap = float(np.interp(TH_AP, th_of_u(np.linspace(0, 1, 4000)), np.linspace(0, 1, 4000)))
def body(Q):
    d, u, _ = f1.eval(Q)                                       # cut across the sweep at u_ap (a wedge, so other turns are untouched)
    return smax_safe(d, (u - u_ap) * f1.length, 0.03)
# hollow run: inside the wall, past a closing plane at TH_AP - CHAMBER, but never into the earlier turn's solid
tS = TH_AP - CHAMBER; tSv = np.array([-np.sin(tS), np.cos(tS), 0.0]); pS = np.array([np.cos(tS), np.sin(tS), 0.0]) * np.exp(b * (tS - TH_AP))
sel = np.where(th <= tS + 0.3)[0][-1]
f_prev = C.sweep_field(ctrl[:sel], lambda u: (0.50 * np.exp(b * (np.interp(u, np.linspace(0, 1, sel), th[:sel]) - TH_AP)) * np.clip(u / 0.02, 0.05, 1),
                       0.55 * np.exp(b * (np.interp(u, np.linspace(0, 1, sel), th[:sel]) - TH_AP)) * np.clip(u / 0.02, 0.05, 1), 2.3 + 0 * u), ds=0.006, up=(0, 0, 1), pieces=8)
u_sep = float(np.interp(tS, th, np.linspace(0, 1, len(th)))) if False else float(np.interp(tS, th_of_u(np.linspace(0, 1, 4000)), np.linspace(0, 1, 4000)))
def cavity(Q):
    d, u, _ = f0.eval(Q)
    a = d + WALL * R_of_u(u)                                   # wall thickness scales with the section
    c = np.maximum(a, (u_sep - u) * f0.length)                 # closed by the cross-section at u_sep (a wedge, not a plane)
    return np.maximum(c, -f_prev(Q))
def shell(Q):
    return np.maximum(body(Q), -cavity(Q))
shell.bmin = f1.bmin; shell.bmax = f1.bmax


CACHE = '/downloads/_spiral_mesh_%s.npz' % abs(hash((4, H, TH_AP, RIBS, RIB_AMP, WALL, CHAMBER)))
if os.path.exists(CACHE):
    z = np.load(CACHE); V, F, Nn = z['V'], z['F'], z['N']
else:
    V, F, Nn = mesh_extract(shell, shell.bmin, shell.bmax, h=H, coarse=4)
    V = np.asarray(V); F = np.asarray(F); Nn = np.asarray(Nn)
    np.savez(CACHE, V=V, F=F, N=Nn)

# ---- look: a colour per vertex from where it sits on the sweep (u, phi) and which side of the wall it is on
VIEWV = np.array([float(x) for x in os.environ.get('CAMDIR', '0.55,0.55,0.62').split(',')])
u, ph = f0.coords(V)
t = th_of_u(u)
smooth = lambda a, b_, x: (lambda y: y * y * (3 - 2 * y))(np.clip((x - a) / (b_ - a), 0, 1))
wall_d = f0(V) / (WALL * R_of_u(u))
inside = wall_d < -0.5
w_in = smooth(-0.2, -0.8, wall_d)                  # on the hollow's wall
import own1, mark1
STR = float(os.environ.get('STR', 48.0))                      # stripes per radian of the coil
EDGE = float(os.environ.get('EDGE', 0.05))                    # stripe edge softness, in phase radians
brown = np.array([0.46, 0.19, 0.07]); cream = np.array([0.95, 0.91, 0.83])
def stripes(u, ph):
    """Marking in the part's own (u, phi): thin bands across the whorl, wavy with phi, only on the outer side, ending before the lip."""
    t = th_of_u(u)
    x = STR * t + 0.9 * np.sin(2.0 * ph + 0.8) + 0.5 * np.sin(5.0 * ph + 11 * t)
    d = np.abs((x + np.pi) % (2 * np.pi) - np.pi)               # phase distance to the nearest stripe centre
    a = np.clip(1 - (d - 0.75) / EDGE, 0, 1)                    # stripe half width 0.75 rad of 6.28 (~24% duty), hard-ish edge
    env = smooth(-0.30, 0.35, np.sin(ph)) * (1 - smooth(TH_AP - 0.40, TH_AP - 0.20, t))
    return brown, 0.92 * a * env
ch = own1.channels([f0], V, k=0.01)
U1, T1 = ch['U'][:, 0], ch['TH'][:, 0]
alb = own1.paint([f0], V, ch['Wc'], ch['U'], ch['TH'], [[stripes]], [cream])
mask = stripes(U1, T1)[1]
pearl = C.film_tint(Nn, VIEWV, base=(0.95, 0.92, 0.90), depth=1.1, gain=0.26)
sheen = C.film_tint(Nn, VIEWV, base=(0.93, 0.89, 0.80), depth=1.1, gain=0.10)
outer_c = np.where(mask[:, None] < 0.2, 0.5 * alb + 0.5 * sheen, alb)
alb = w_in[:, None] * pearl + (1 - w_in[:, None]) * outer_c
rough = 0.34 - 0.18 * w_in; metal = 0.22 * w_in
if os.environ.get('CLAY'):                                  # form check: one grey, no tint, no metal
    alb = np.full((len(V), 3), 0.72); rough = np.full(len(V), 0.55); metal = np.zeros(len(V))
print('verts', len(V), 'inside frac', round(float(inside.mean()), 3), flush=True)

BGA = float(os.environ.get('BGA', 1.05))
PARTS = [dict(verts=np.array([[0.0, -60.0, 0.0]]), normals=np.array([[0.0, 1.0, 0.0]]), colors=BGA, rough=0.9, metal=0.0, spacing=0.001),
         dict(verts=V, normals=Nn, colors=alb, rough=rough, metal=metal, spacing=float(os.environ.get('SPACING', H * 1.0)))]
vd = VIEWV / np.linalg.norm(VIEWV)
rgt = np.cross([0, 0, 1.0], vd); rgt /= np.linalg.norm(rgt); upv = np.cross(vd, rgt)
cen = float(os.environ.get('TR', -0.36)) * rgt + float(os.environ.get('TU', 0.13)) * upv
d = float(os.environ.get('DIST', 7.0))
CAM = dict(pos=tuple(cen + vd * d), target=tuple(cen), fov=float(os.environ.get('FOV', 17)))
key = -(vd * 0.55 - rgt * 0.85 + upv * 0.75); key /= np.linalg.norm(key)
LIGHTS = [dict(dir=tuple(key), color=(1.0, 0.97, 0.92), intensity=1.25, shadow=True),
          dict(dir=tuple(-(vd * 0.6 + rgt * 0.8 + upv * 0.2)), color=(0.75, 0.8, 0.95), intensity=0.4, shadow=False)]
ENV = dict(sky=(1.1, 1.12, 1.16), ground=(0.9, 0.9, 0.92), ao=0.65, ao_radius=0.04)
EXPOSURE = float(os.environ.get('EXPO', 1.0))

if os.environ.get('PROVE'):
    # mark1 ruler: ask for regions in (u, phi), paint them through own1 on a throwaway colour array, report where they landed
    blue = np.array([0.1, 0.2, 0.9])
    box = lambda u, p: (blue, own1.band(0.80, 0.84, EDGE * 0.0)(u) * own1.angular_band(0.8, 0.5)(p))
    cb = own1.paint([f0], V, ch['Wc'], ch['U'], ch['TH'], [[box]], [cream])
    r1 = mark1.measure(U1, T1, cb, mark1.Region((0.80, 0.84), (0.3, 1.3), 'box u .80-.84, phi .3-1.3'), blue)
    print('\n'.join(mark1.report_lines(r1)))
    # one real stripe: where the stripe centred at phase 2*pi*j is asked to be, at a narrow phi band
    j = 120; ph0 = 1.0
    uu = np.linspace(0.5, 0.95, 200001); tt = th_of_u(uu)
    xx = STR * tt + 0.9 * np.sin(2.0 * ph0 + 0.8) + 0.5 * np.sin(5.0 * ph0 + 11 * tt)
    k = np.where(np.abs(xx - 2 * np.pi * j) <= 0.75)[0]
    ulo, uhi = float(uu[k[0]]), float(uu[k[-1]])
    sel = (np.abs(T1 - ph0) < float(os.environ.get("PW", 0.15))) & (U1 > ulo - 0.004) & (U1 < uhi + 0.004)          # this stripe and its neighbours' gaps only
    cs = np.where(mask[sel, None] > 0.5, brown[None], cream[None])
    r2 = mark1.measure(U1[sel], T1[sel], cs, mark1.Region((ulo, uhi), (ph0 - 0.05, ph0 + 0.05), 'stripe %d at phi 1.0' % j), brown)
    print('\n'.join(mark1.report_lines(r2)))
