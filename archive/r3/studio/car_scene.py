# The agent's composition for "BMW M4 in a studio". It only calls general tools from core.py.
from core import *
import sys
# --- curves (the agent's choice of silhouette)
top = curve([(-2.40, .78), (-2.33, .93), (-2.2, 1.0), (-2.05, 1.02), (-1.9, 1.04), (-1.5, 1.06), (-1.25, 1.09), (-0.9, 1.22), (-0.55, 1.335), (-0.25, 1.385), (0.15, 1.39), (0.45, 1.34), (0.75, 1.20), (1.0, 1.06), (1.3, 1.015), (1.8, .975), (2.15, .84), (2.33, .70), (2.40, .55)])
bot = curve([(-2.4, .30), (-2.2, .20), (-1.5, .17), (0, .16), (1.8, .16), (2.2, .13), (2.4, .11)])
wid = curve([(-2.4, .70), (-2.2, .84), (-1.8, .93), (-1.43, .965), (-1.0, .925), (0, .89), (1.0, .90), (1.43, .935), (1.9, .90), (2.2, .82), (2.4, .66)])
SEC = curve([(-2.4, 2.4), (-2.0, 3.2), (-1.0, 4.0), (0, 3.4), (1.0, 3.6), (2.0, 3.0), (2.4, 2.4)])
AX = [-1.43, 1.43]; WRAD = 0.345

def body(P):
    d = loft(P, 'x', -2.4, 2.4, top, bot, wid, 0.095, inset_above=(0.97, 0.42, 0.235, 1.15), inset_below=(0.42, 0.25, 0.055), section_exp=SEC)
    ay = np.abs(P[:, 1]); x, y, z = P[:, 0], P[:, 1], P[:, 2]
    d = displace_gauss(d, P, (1.5, 0, 1.0), (0.6, 0.30, 0.2), -0.012)                       # power dome on hood
    side = smoothstep(0.55, 0.8, ay)
    d = crease_plane(d, P, (0.05, 0, 1), 0.76, 0.018, -0.012, gate=side * smoothstep(-2.1, -1.6, x) * (1 - smoothstep(1.6, 2.0, x)))  # shoulder line
    d = crease_plane(d, P, (0, 0, 1), 0.50, 0.03, 0.010, gate=side)                         # sill swell
    d = crease_plane(d, P, (1, 0, 0), -0.62, 0.004, -0.006, gate=side * (z > 0.35))         # door seam
    d = crease_plane(d, P, (1, 0, 0), 0.50, 0.004, -0.006, gate=side * (z > 0.35))
    d = crease_plane(d, P, (1, 0, 0), 1.02, 0.004, -0.0045, gate=smoothstep(0.9, 0.98, z) * (ay < 0.78))   # hood shut line
    d = crease_plane(d, P, (1, 0, 0), -1.33, 0.004, -0.0045, gate=smoothstep(0.95, 1.0, z) * (ay < 0.7))   # trunk shut line
    for xa in AX:                                                                            # fender flares
        d = crease_ring(d, P, 'y', (xa, 0, WRAD), 0.43, 0.05, 0.016, gate=smoothstep(0.78, 0.9, ay) * (z > 0.3))
    # kidney pockets and lower intake
    kid = lambda Q: superellipse_prism(Q, 'x', 0.0, 0.585, 0.125 + 0.035 * clamp((Q[:, 2] - 0.46) / 0.26), 0.16, 3.0)
    Pm = mirror(P, 'y'); Pm[:, 1] -= 0.185
    pocket = intersect(superellipse_prism(Pm, 'x', 0.0, 0.585, 0.125 + 0.035 * clamp((P[:, 2] - 0.46) / 0.26), 0.16, 3.0), 2.285 - P[:, 0])
    d = smooth_subtract(d, pocket, 0.006)
    intake = intersect(box(P, V3(2.4, 0, 0.26), np.stack([np.full(len(P), 0.12), 0.62 - 0.1 * clamp((0.26 - z) / 0.1), np.full(len(P), 0.095)], 1), 0.01), 2.30 - x)
    d = smooth_subtract(d, intake, 0.012)
    for sy in (1, -1):                                                                       # headlight pockets
        d = smooth_subtract(d, ellipsoid(P, V3(2.36, sy * 0.66, 0.665), V3(0.13, 0.21, 0.045)), 0.012)
    for xa in AX:                                                                            # wheel arches
        cut = intersect(cylinder(P, 'y', V3(xa, 0, WRAD), 0.385), 0.58 - ay)
        d = smooth_subtract(d, cut, 0.03)
    return d

def tire(P):
    Q = mirror(P, 'y')
    def f(o):
        d = subtract(lathe(Q, 'y', V3(o, 0.77, WRAD), lambda r, h: rect2d(r, h, 0.20, 0.345, 0.135, 0.065)), cylinder(Q, 'y', V3(o, 0.77, WRAD), 0.24))
        a, b = Q[:, 0] - o, Q[:, 2] - WRAD
        for yy in (0.70, 0.77, 0.84):   # circumferential tread grooves
            d = d + 0.006 * np.exp(-((np.abs(Q[:, 1] - yy)) / 0.008) ** 2) * smoothstep(0.32, 0.34, np.sqrt(a * a + b * b))
        return d
    return np.minimum(f(AX[0]), f(AX[1]))

def rim(P):
    Q = mirror(P, 'y'); out = None
    for xa in AX:
        c = V3(xa, 0.81, WRAD)
        Qs = polar_fold(Q - c, 'y', 5, 0.35)                       # 5-fold: each sector holds a double spoke
        spoke = box(Qs, V3(0.13, 0, 0), V3(0.12, 0.058, 0.028))
        lip = lathe(Q, 'y', c, lambda r, h: np.maximum(np.maximum(r - 0.245, 0.20 - r), np.abs(h) - 0.058))
        hub = cylinder(Q, 'y', c, 0.065, 0.058)
        face = cylinder(Q, 'y', c, 0.245, 0.058)
        d = union(intersect(spoke, face), lip, hub)
        out = d if out is None else np.minimum(out, d)
    return out

def brakes(P):
    Q = mirror(P, 'y'); out = None
    for xa in AX:
        disc = cylinder(Q, 'y', V3(xa, 0.70, WRAD), 0.185, 0.011)
        out = disc if out is None else np.minimum(out, disc)
    return out
def calipers(P):
    Q = mirror(P, 'y'); out = None
    for xa in AX:
        c = V3(xa, 0.73, WRAD) + V3(np.cos(0.9), 0, np.sin(0.9)) * 0.16
        d = box(Q, c, V3(0.05, 0.045, 0.045), 0.01)
        out = d if out is None else np.minimum(out, d)
    return out

def trim_parts(P):                                              # mirrors, door handles
    Q = mirror(P, 'y')
    return union(box(Q, V3(0.70, 0.97, 1.045), V3(0.075, 0.085, 0.045), 0.035), box(Q, V3(-0.38, 0.895, 0.86), V3(0.07, 0.010, 0.011), 0.008))
def exhausts(P):
    Q = mirror(P, 'y'); a = cylinder(Q, 'x', V3(-2.395, 0.74, 0.31), 0.052, 0.05); b = cylinder(Q, 'x', V3(-2.395, 0.57, 0.31), 0.052, 0.05)
    hole = np.minimum(cylinder(Q, 'x', V3(-2.395, 0.74, 0.31), 0.036, 0.06), cylinder(Q, 'x', V3(-2.395, 0.57, 0.31), 0.036, 0.06))
    return subtract(np.minimum(a, b), hole)
def grille_bars(P):
    Q = mirror(P, 'y'); Q[:, 1] -= 0.185
    q = repeat_linear(Q, 'y', 0.035)
    shapeK = superellipse_prism(Q, 'x', 0.0, 0.585, 0.125 + 0.035 * clamp((P[:, 2] - 0.46) / 0.26), 0.16, 3.0)
    return intersect(intersect(shapeK, np.abs(P[:, 0] - 2.315) - 0.018), np.abs(q[:, 1]) - 0.0045)

# --- materials (the agent's choices)
BLUE = paint((0.012, 0.075, 0.42), wave=0.012, dust=0.05)
GLASS = glass(interior=[((-0.45, -0.35, 0.62), (0.25, 0.22, 0.09)), ((-0.72, -0.35, 0.86), (0.08, 0.2, 0.26)), ((-0.74, -0.35, 1.17), (0.05, 0.1, 0.08)),
                        ((-0.45, 0.35, 0.62), (0.25, 0.22, 0.09)), ((-0.72, 0.35, 0.86), (0.08, 0.2, 0.26)), ((-0.74, 0.35, 1.17), (0.05, 0.1, 0.08)),
                        ((-1.15, 0, 0.80), (0.14, 0.60, 0.20)), ((0.72, 0, 0.82), (0.30, 0.82, 0.11)), ((0, 0, 0.62), (0.55, 0.09, 0.14)), ((0.42, -0.35, 0.98), (0.025, 0.17, 0.17))])
PLASTIC = plastic()
CARBON = paint((0.012, 0.012, 0.014), flake=0.0, rough=0.1, pattern=pattern_weave(260), color2=(0.03, 0.03, 0.035))
HEAD = light_emitter((1, 1, 1.05), 4.5, pattern=lambda P, N, **k: ((np.abs(P[:, 2] - 0.665) < 0.010) | ((np.abs(P[:, 2] - 0.62) < 0.008) & (np.abs(np.abs(P[:, 1]) - 0.62) < 0.15))).astype(float))
TAIL = light_emitter((3.0, 0.03, 0.04), 1.0, base=(0.18, 0.005, 0.008), pattern=lambda P, N, **k: ((np.abs(np.abs(P[:, 1]) - 0.62) < 0.2) & (np.abs(P[:, 2] - 0.82) < 0.014)).astype(float))
GRILLE = plastic((0.003, 0.003, 0.004), rough=0.2, pattern=pattern_stripes('z', 1 / 38, 0.45), color2=(0.02, 0.02, 0.025))
MESH = plastic((0.002, 0.002, 0.003), pattern=pattern_grid(1 / 60, 0.5, 'yz'), color2=(0.012, 0.012, 0.014))
LINER = plastic((0.003, 0.003, 0.004), rough=0.8)
GILL = plastic((0.002, 0.002, 0.003), pattern=pattern_stripes('z', 1 / 90, 0.5), color2=(0.01, 0.01, 0.01))
TIRE = rubber()
RIM = metal((0.8, 0.8, 0.82), rough=0.18)
CAP = metal((0.5, 0.5, 0.5), rough=0.2, pattern=pattern_sectors([(a, 0.9, WRAD) for a in AX] + [(a, -0.9, WRAD) for a in AX], 'y', 4), color2=(0.02, 0.08, 0.5))
DISC = metal((0.5, 0.5, 0.52), rough=0.3)
CALIPER = plastic((0.55, 0.015, 0.015), rough=0.15)
CHROME = metal((0.9, 0.9, 0.92), rough=0.06, f0=0.7)
BARS = metal((0.35, 0.35, 0.37), rough=0.1, f0=0.55)

# --- regions (the agent paints materials onto the body by region)
cab = region_and(region_box((-0.17, 0, 1.2), (1.15, 2, 0.5)), region_halfspace((0, 0, 1), 0.985))
roof = region_and(region_box((-0.05, 0, 1.4), (0.5, 0.5, 0.2)), region_normal((0, 0, 1), 0.7), region_halfspace((0, 0, 1), 1.31))
pillar = region_and(region_box((-0.06, 0, 1.2), (0.06, 2, 0.5)), region_abs_normal('y', 0.5))
glassreg = region_and(cab, region_not(roof), region_not(pillar), region_not(region_and(region_box((0, 0, 1.0), (3, 3, 0.017)), region_abs_normal('y', 0.5))),
                      region_normal((0, 0, 1), -2, 0.97), region_below_curve('x', 'z', top, -0.03))
front = region_and(region_halfspace((1, 0, 0), 2.2), region_normal((1, 0, 0), 0.1))
rear = region_and(region_halfspace((-1, 0, 0), 2.12), region_normal((-1, 0, 0), 0.45))
kidney_reg = region_and(region_halfspace((1, 0, 0), 2.2), region_shape(lambda P: np.abs((np.abs(P[:, 1]) - 0.185) / (0.125 + 0.035 * clamp((P[:, 2] - 0.46) / 0.26))) ** 3 + np.abs((P[:, 2] - 0.585) / 0.16) ** 3 - 1.0, 0.004))
layers = [
    (glassreg, GLASS, None),
    (region_and(cab, region_not(glassreg), region_not(roof), region_normal((0, 0, 1), -2, 0.97), region_abs_normal('y', 0.3)), PLASTIC, None),
    (roof, CARBON, None),
    (region_and(region_box((-2.3, 0, 0.15), (0.3, 1.5, 0.15))), PLASTIC, None),
    (region_and(region_box((0, 0.7, 0.12), (2.0, 0.4, 0.12), sym_y=True), region_abs_normal('y', 0.5)), PLASTIC, None),
    (region_and(front, region_box((2.4, 0.64, 0.66), (0.3, 0.22, 0.08), sym_y=True)), HEAD, None),
    (region_and(rear, region_box((-2.4, 0.57, 0.81), (0.3, 0.29, 0.09), sym_y=True)), TAIL, None),
    (kidney_reg, GRILLE, None),
    (region_and(region_halfspace((1, 0, 0), 2.2), region_box((2.4, 0, 0.255), (0.3, 0.66, 0.115)), region_normal((1, 0, 0), 0.1)), MESH, None),
    (region_and(region_radial([(a, 0, WRAD) for a in AX], 'y', 0.0, 0.42), region_box((0, 0, 0.4), (3, 0.88, 0.4))), LINER, None),
    (region_and(region_box((1.11, 0.97, 0.59), (0.11, 0.2, 0.09), sym_y=True), region_abs_normal('y', 0.5)), GILL, None),
    (region_and(region_box((-0.62, 0.97, 0.7), (0.0035, 0.2, 0.32), sym_y=True), region_abs_normal('y', 0.5)), None, 0.12),
    (region_and(region_box((0.50, 0.97, 0.7), (0.0035, 0.2, 0.32), sym_y=True), region_abs_normal('y', 0.5)), None, 0.12),
    (region_and(region_box((1.02, 0, 1.0), (0.0035, 0.78, 0.1)), region_normal((0, 0, 1), 0.6)), None, 0.12),
]
objs = [Obj('body', body, BLUE, layers), Obj('tire', tire, TIRE, [(region_and(region_radial([(a, 0, WRAD) for a in AX], 'y', 0.268, 0.276), region_abs_normal('y', 0.6)), plastic((0.06, 0.06, 0.065), rough=0.5), None)]), Obj('rim', rim, RIM, [(region_radial([(a, y, WRAD) for a in AX for y in (0.9, -0.9)], 'y', 0.0, 0.05), CAP, None),
        (region_radial([(a, y, WRAD) for a in AX for y in (0.9, -0.9)], 'y', 0.0, 0.21), metal((0.13, 0.13, 0.14), rough=0.2), None)]),
        Obj('disc', brakes, DISC), Obj('caliper', calipers, CALIPER), Obj('trim', trim_parts, BLUE), Obj('exhaust', exhausts, CHROME), Obj('grille_bars', grille_bars, BARS)]
lights = Lights([(0.2, 1.25, 0.9, 0.38, 5.0, 1, 0.55), (np.radians(-105), 0.35, 0.10, 0.55, 3.2, 1, 0.45), (np.radians(75), 0.35, 0.10, 0.55, 2.4, 1, 0.4),
                 (np.radians(165), 0.55, 0.09, 0.6, 3.8, 1), (np.radians(-165), 0.5, 0.09, 0.6, 2.0, 1), (np.radians(-20), 0.12, 0.6, 0.10, 0.9, 1),
                 (np.radians(-60), 0.62, 1.1, 0.05, 2.2, 1), (np.radians(120), 0.45, 1.0, 0.04, 1.6, 1), (np.radians(-135), 0.3, 0.2, 0.6, 1.0, -1)])
scene = Scene(objs, lights)
if __name__ == '__main__':
    W, H, path = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]; ss = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    cam = dict(pos=(5.1, -5.0, 1.45), target=(0.05, 0.0, 0.58), fov=29, aperture=0.012, focus=7.0)
    offs = [(0.0, 0.0), (0.5, 0.5), (0.5, 0.0), (0.0, 0.5), (0.25, 0.75), (0.75, 0.25), (0.25, 0.25), (0.75, 0.75)]
    k = int(sys.argv[5]) if len(sys.argv) > 5 else -1
    if k >= 0:   # render one pass, save it
        h = np.minimum(scene.render(W, H, cam, np.array(offs[k % 8]) - 0.5, seed=k), 60.0); np.save(f'{path}.pass{k}.npy', h.astype('float32'))
    else:
        import glob
        fs = sorted(glob.glob(f'{path}.pass*.npy')); hdr = sum(np.load(f) for f in fs) / len(fs); develop(hdr, path, 1.3); print('passes', len(fs), 'TOOLS', tool_report())
