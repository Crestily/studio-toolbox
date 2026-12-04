"""scenes/mountain_render.py: colour, light and haze a terrain1 height field, hero render.
usage: python3 scenes/mountain_render.py in.npz out.png W H SS UP"""
import sys, os, time
import numpy as np
from scipy import ndimage
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path[:0] = [os.path.join(R, 'core')]
import terrain1 as T
import shade1
from core12 import _cam
from core import smoothstep
from PIL import Image

npz, OUT, W, H, SS, UP = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), float(sys.argv[6])
d = np.load(npz); h = d['h']; cell0 = float(d['cell']); XR = tuple(d['XR']); YR = tuple(d['YR'])
t0 = time.time()
# resample to render resolution (cubic), then every colour rule runs at that resolution
ny0, nx0 = h.shape
if UP != 1.0:
    h = ndimage.zoom(h, UP, order=3, mode='nearest'); dep = ndimage.zoom(d['dep'], UP, order=1)
else:
    dep = d['dep']
ny, nx = h.shape
X, Y, cell = T.grid(nx, ny, XR, YR)
SEED = 4
# fine relief from rules: ledge-and-slope terracing on rock follows the bed hardness (hard beds stand proud)
S = T.strata(X, Y, h, thickness=(45, 160), seed=SEED)
S2 = T.strata(X, Y, h, thickness=(7, 22), dip_deg=14.0, seed=SEED + 50)
slope = T.slope_deg(h, cell)
rockw = smoothstep(30, 50, slope)
h = h + rockw * ((S['hard'] - 0.5) * 3.0 * (S['t'] - 0.5))
nrm = T.normals(h, cell); slope = T.slope_deg(h, cell)

pal = np.array([(0.40, 0.37, 0.34), (0.47, 0.41, 0.34), (0.36, 0.35, 0.35), (0.55, 0.49, 0.41),
                (0.44, 0.33, 0.27), (0.29, 0.29, 0.30), (0.60, 0.57, 0.50)])
ci = np.minimum((S['hue'] ** 1.5 * len(pal)).astype(int), len(pal) - 1)
rock = pal[ci]
rock = rock * (0.62 + 0.70 * S['hard'][..., None]) * (0.80 + 0.20 * S['t'][..., None])
rock = rock * (0.93 + 0.14 * S2['hard'][..., None])
rock = rock * (0.80 + 0.40 * T.fbm2(X, Y, 90, 4, seed=7))[..., None]
edge = 1 - smoothstep(0.0, 0.06, S['t'])
rock = rock * (1 - 0.08 * edge)[..., None] * (1 - 0.15 * (1 - smoothstep(0.0, 0.5, S['t'])))[..., None]

# scree and fans: where erosion deposited material, pale grey
scree = smoothstep(0.4, 4.0, ndimage.gaussian_filter(dep, 1.0)) * (1 - smoothstep(30, 42, slope))
rock = rock * (1 - 0.7 * scree[..., None]) + np.array([0.52, 0.49, 0.46]) * (0.75 + 0.5 * T.fbm2(X, Y, 40, 3, seed=2))[..., None] * 0.7 * scree[..., None]

# forest and meadow below a wobbly line, only on moderate slopes
tl = 1500 + (T.fbm2(X, Y, 1500, 4, seed=12) - 0.5) * 400
gentle = 1 - smoothstep(34, 50, slope + (T.fbm2(X, Y, 300, 3, seed=14) - 0.5) * 12)
forest = (1 - smoothstep(tl - 150, tl + 100, h)) * gentle
meadow = (smoothstep(tl - 150, tl + 100, h) * (1 - smoothstep(tl + 250, tl + 650, h))) * gentle * 0.8
fcol = np.array([0.075, 0.125, 0.06]) * (0.6 + 0.9 * T.fbm2(X, Y, 25, 3, seed=5))[..., None]
mcol = np.array([0.30, 0.34, 0.17]) * (0.7 + 0.6 * T.fbm2(X, Y, 60, 3, seed=6))[..., None]
alb = rock * (1 - forest - meadow)[..., None] + fcol * forest[..., None] + mcol * meadow[..., None]

snow = T.cover_mask(h, cell, line=float(os.environ.get('SNOWL',2000)), line_band=320, slope_limit=(46, 70), concave_bonus=9, aspect_dir=(0, 1),
                    aspect_shift=300, X=X, Y=Y, wobble=140, wavelength=900, seed=3)
snow = smoothstep(0.25, 0.75, snow)
alb = alb * (1 - snow[..., None]) + np.array([0.90, 0.92, 0.96]) * snow[..., None]
rough = 0.85 - 0.25 * snow
print('fields %.0fs' % (time.time() - t0), 'snow cover mean %.3f' % snow.mean(), flush=True)

V, N = T.surface_points(X, Y, h, nrm, 1e-3)
C = alb.reshape(-1, 3); Rg = rough.reshape(-1)
steep = ndimage.maximum_filter(slope, 3) > float(os.environ.get('STEEP', 48))
Ve, Pe = T.extra_samples(h, cell, X, Y, steep, offsets=((0.5, 0.0), (0.0, 0.5), (0.5, 0.5)), scale=1e-3)
print('extra steep samples', len(Ve), flush=True)
V = np.concatenate([V, Ve]); N = np.concatenate([N, N[Pe]]); C = np.concatenate([C, C[Pe]]); Rg = np.concatenate([Rg, Rg[Pe]])
Wd = (XR[1] - XR[0]) / nx * 1e-3
CAM = dict(pos=tuple(float(v) for v in os.environ.get('CPOS','-1.2,-8.2,1.6').split(',')), target=tuple(float(v) for v in os.environ.get('CTGT','0.2,0.0,1.9').split(',')), fov=float(os.environ.get('FOV', 36)))
SUN = np.array([float(v) for v in os.environ.get('SUNDIR','-0.85,-0.2,0.42').split(',')]); SUN /= np.linalg.norm(SUN)
LIGHTS = [dict(dir=tuple(SUN), color=(1.0, 0.95, 0.86), intensity=float(os.environ.get('SUNI', 2.6)), shadow=True),
          dict(dir=(0.5, 0.4, 0.5), color=(0.55, 0.65, 0.9), intensity=0.15, shadow=False)]
# drop points outside the view cone to save memory
pos, fw, rt, up, sc = _cam(W, H, CAM['pos'], CAM['target'], CAM['fov'])
v = V - pos; zc = v @ fw
asp = W / H
keep = (zc > 0.2) & (np.abs(v @ rt) / zc < sc / 2 * asp * 1.15) & (np.abs(v @ up) / zc < sc / 2 * 1.4)
V, N, C, Rg = V[keep], N[keep], C[keep], Rg[keep]
print('points', len(V), flush=True)
sp = np.full(len(V), Wd * 1.0)
lin, hit = shade1.render(V, N, C, CAM, W, H, spacing=sp, ss=SS, rough=Rg, lights=LIGHTS, ao=float(os.environ.get('AO',0.8)), ao_radius=0.12,
                         shadow_res=int(os.environ.get('SHRES', 2048)), shadow_soft=2.0, smooth=1.0, bloom=0.0,
                         return_linear=True, sky=(0.42, 0.55, 0.78), ground=(0.35, 0.33, 0.30))
print('render %.0fs' % (time.time() - t0), flush=True)
EXPO = float(os.environ.get('EXPO', 1.0))
img = np.where(hit[..., None], shade1.tonemap(lin, EXPO, 1.0), 0.0)
# depth along each pixel ray from the same splat pipeline at 1x
zb, vid, _ = shade1.splat_cam(V, N, CAM, W, H, sp, 1)
zb = zb[:H, :W]
yy, xx = np.mgrid[0:H, 0:W]
xu = (xx + 0.5 - W / 2) * sc / H; yu = (H / 2 - 0.5 - yy) * sc / H
rays = fw[None, None] + xu[..., None] * rt + yu[..., None] * up
rn = np.linalg.norm(rays, axis=2, keepdims=True); rays = rays / rn
dist = zb * rn[..., 0] * 1000.0   # metres along ray
hit1 = np.isfinite(zb)
if (~hit1).any() and hit1.any():
    ii = ndimage.distance_transform_edt(~hit1, return_distances=False, return_indices=True)
    zb = np.where(hit1, zb, zb[ii[0], ii[1]]); hit1 = np.isfinite(zb)
hz = np.array([0.70, 0.78, 0.90])
# sky gradient by ray elevation
el = np.clip(rays[..., 2] * 3.0, 0, 1)[..., None]
sky = (1 - el) * np.array([0.80, 0.86, 0.94]) + el * np.array([0.30, 0.48, 0.80])
img = np.where(hit[..., None], img, sky)
dist = np.where(hit[..., None][..., 0] & hit1, dist, np.inf)
cam_m = np.array(CAM['pos']) * 1000.0
DEN = float(os.environ.get('HAZE', 1 / 10000.0))
img, Tm = T.aerial_perspective(img, np.where(np.isfinite(dist), dist, 1e6), cam_m, rays, hz, density=DEN, height_falloff=1 / 2600.0)
img = np.clip(img, 0, 1) ** (1 / float(os.environ.get('GAM', 1.0)))
Image.fromarray((img * 255).astype(np.uint8)).save(OUT)
print('saved', OUT, 'T range %.2f..%.2f' % (Tm[hit].min(), Tm[hit].max()), '%.0fs' % (time.time() - t0))
