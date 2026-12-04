# Mercedes-Benz GLS 2025 - built from the agent's own knowledge of the car, no reference image.
# General tools only; every number for this car lives here.
from core9 import *
import sys, os

# --- factory numbers (agent's knowledge): length 5.207, width 2.030, height 1.823, wheelbase 3.135
LO, HI = -2.60, 2.61
AX = [-1.5675, 1.5675]
WRAD = 0.385

# side profile: high, flat hood; upright raked windscreen; long flat roof; short near-vertical tail
top = curve([(-2.60, 1.70), (-2.57, 1.755), (-2.42, 1.785), (-2.10, 1.80), (-1.60, 1.80), (-1.00, 1.795),
             (-0.30, 1.79), (0.35, 1.785), (0.62, 1.775), (0.95, 1.66), (1.22, 1.50), (1.48, 1.43),
             (1.80, 1.375), (2.15, 1.335), (2.42, 1.295), (2.61, 1.235)])
bot = curve([(-2.60, 0.36), (-2.30, 0.27), (-1.80, 0.235), (-1.00, 0.225), (0.0, 0.22), (1.00, 0.225),
             (1.80, 0.235), (2.30, 0.27), (2.61, 0.36)])
wb_ = curve([(-2.60, 0.86), (-2.20, 0.93), (-1.5675, 0.965), (-0.60, 0.945), (0.60, 0.945), (1.5675, 0.965), (2.20, 0.93), (2.61, 0.86)])
ws_ = curve([(-2.60, 0.95), (-2.20, 1.00), (-1.5675, 1.015), (-0.60, 1.005), (0.60, 1.005), (1.5675, 1.015), (2.20, 1.00), (2.61, 0.95)])
szc = curve([(-2.60, 1.08), (-1.60, 1.09), (0.0, 1.08), (1.60, 1.09), (2.61, 1.08)])
wr_ = curve([(-2.60, 0.72), (-2.00, 0.735), (-1.00, 0.74), (0.50, 0.73), (1.20, 0.715), (2.61, 0.70)])
PLANW = curve([(-2.60, 0.885), (-2.42, 0.945), (-2.20, 0.990), (-1.5675, 1.015), (0.0, 0.99), (1.5675, 1.015), (2.20, 0.990), (2.42, 0.945), (2.61, 0.880)])

def body(P):
    d = section_loft(P, LO, HI, top, bot, wb_, ws_, szc, wr_, cap_h=0.10, lean=1.0, roof_r=0.060, crown=0.018, drop=0.020, r=0.100)
    d = plan_clamp(d, P, PLANW, corner=0.15)
    x, y, z = P[:, 0], P[:, 1], P[:, 2]; ay = np.abs(P[:, 1])
    d = rake(d, P, 2.61, 1.00, 0.025, 1)                       # front face leans back a little
    d = rake(d, P, -2.60, 0.60, 0.035, -1)                    # tailgate is nearly vertical
    # --- greenhouse: belt line, roof edge, three side windows per side
    d = crease_plane(d, P, (1, 0, 0), 1.05, 0.030, 0.010, gate=smoothstep(0.95, 1.0, z) * (1 - smoothstep(1.10, 1.16, z)) * (ay < 0.95))  # windscreen base
    side = smoothstep(0.62, 0.78, ay)
    for sy in (1, -1):                                        # DLO outline: belt line + roof drip rail
        bl = [(1.02, sy * 0.90, 1.10), (0.30, sy * 0.965, 1.105), (-0.60, sy * 0.975, 1.11), (-1.40, sy * 0.965, 1.12), (-2.20, sy * 0.93, 1.14)]
        d = character_line(d, P, bl, width=0.010, depth=0.010, gate=side, project='xz', profile=2.4)
        rl = [(0.58, sy * 0.83, 1.755), (0.0, sy * 0.845, 1.775), (-1.20, sy * 0.845, 1.775), (-2.10, sy * 0.82, 1.76)]
        d = character_line(d, P, rl, width=0.010, depth=0.010, gate=side, project='xz', profile=2.4)
    dlo = np.maximum(1.09 - z, np.maximum(z - 1.73, np.maximum(x - 1.05, -2.32 - x)))
    for xp in (0.37, -0.66, -1.60):                        # A/B/C pillars stay proud of the glass
        dlo = np.maximum(dlo, np.maximum(0.050 - np.abs(x - xp), 0.52 - ay))
    d = skin_inset(d, P, dlo, 0.055, corner=0.005)                                        # window band recess
    # window surrounds: windscreen, rear screen and three side windows
    d = panel_gap(d, P, [(1.06, 0, 1.09), (0.55, 0, 1.72)], width=0.0045, depth=0.012, project='xz', gate=ay < 0.80)   # windscreen surround
    d = panel_gap(d, P, [(-2.30, 0, 1.14), (-1.95, 0, 1.74)], width=0.0045, depth=0.012, project='xz', gate=ay < 0.78) # rear screen surround
    for xp in (0.36, -0.62, -1.52):                                                                                    # A/B/C pillars
        d = panel_gap(d, P, [(xp, 0, 1.08), (xp - 0.10, 0, 1.78)], width=0.005, depth=0.013, project='xz', gate=side)
    # --- flanks
    for xa in AX:
        d = fender_flare(d, P, (xa, WRAD), 0.42, 0.68, 0.030)
    d = crease_plane(d, P, (0, 0, 1), 0.985, 0.026, 0.018, gate=side)                    # shoulder line
    d = crease_plane(d, P, (0, 0, 1), 0.985, 0.026, 0.018, gate=side)                    # shoulder line
    d = crease_plane(d, P, (0, 0, 1), 0.62, 0.030, 0.008, gate=side)                     # lower body line
    d = crease_plane(d, P, (0, 0, 1), 0.42, 0.030, 0.010, gate=side)                     # sill
    for sy in (1, -1):                                                                   # door shut lines
        d = panel_gap(d, P, [(-0.28, sy * 1.0, 0.40), (-0.30, sy * 1.0, 1.10)], width=0.004, depth=0.010, project='xz', gate=side)
        d = panel_gap(d, P, [(-1.18, sy * 1.0, 0.40), (-1.20, sy * 1.0, 1.11)], width=0.004, depth=0.010, project='xz', gate=side)
    # --- front: big upright grille, slim lamps, lower intake
    grille = intersect(superellipse_prism(P, 'x', 0.0, 0.955, 0.470, 0.238, 5.0), np.maximum(x - 2.62, 2.40 - x))
    d = smooth_subtract(d, grille, 0.010)
    for sy in (1, -1):                                                                   # two horizontal louvres in the grille
        lv = intersect(box(P, V3(2.5, 0, 0.94 + sy * 0.075), np.array([0.14, 0.40, 0.016]), 0.008), np.maximum(x - 2.62, 2.38 - x))
        d = np.maximum(d, -lv)
    star = intersect(cylinder(P, 'x', V3(2.495, 0, 1.00), 0.095, 0.115), np.maximum(x - 2.62, 2.36 - x))
    d = np.minimum(d, star)                                                              # star boss, proud of the grille
    for sy in (1, -1):                                                                   # slim LED lamp blades
        lamp = intersect(superellipse_prism(P, 'x', sy * 0.685, 1.100, 0.205, 0.062, 3.2), np.maximum(x - 2.62, 2.535 - x))
        d = smooth_subtract(d, lamp, 0.006)
        lens = intersect(superellipse_prism(P, 'x', sy * 0.685, 1.100, 0.183, 0.044, 3.0), np.maximum(x - 2.616, 2.535 - x))
        d = np.minimum(d, lens)
    intake = intersect(box(P, V3(2.5, 0, 0.50), np.array([0.16, 0.66, 0.13]), 0.03), np.maximum(x - 2.62, 2.34 - x))
    d = smooth_subtract(d, intake, 0.014)                                                # lower intake
    bstep = intersect(box(P, V3(-2.55, 0, 0.60), np.array([0.10, 0.80, 0.045]), 0.02), np.maximum(-2.62 - x, x + 2.500))
    d = smooth_subtract(d, bstep, 0.010)                                                 # rear bumper step
    rs = intersect(superellipse_prism(P, 'x', 0.0, 1.435, 0.615, 0.255, 3.4), np.maximum(-2.62 - x, x + 2.545))
    d = skin_inset(d, P, rs, 0.040, corner=0.006)                                        # tailgate glass
    bstep = intersect(box(P, V3(-2.55, 0, 0.60), np.array([0.10, 0.80, 0.045]), 0.02), np.maximum(-2.62 - x, x + 2.500))
    d = smooth_subtract(d, bstep, 0.010)                                                 # rear bumper step
    rs = intersect(superellipse_prism(P, 'x', 0.0, 1.435, 0.615, 0.255, 3.4), np.maximum(-2.62 - x, x + 2.545))
    d = skin_inset(d, P, rs, 0.040, corner=0.006)                                        # tailgate glass
    for sy in (1, -1):                                                                   # wide horizontal tail lamps
        tl = intersect(superellipse_prism(P, 'x', sy * 0.62, 1.155, 0.260, 0.062, 3.2), np.maximum(-2.62 - x, x + 2.530))
        d = smooth_subtract(d, tl, 0.006)
        tll = intersect(superellipse_prism(P, 'x', sy * 0.62, 1.155, 0.238, 0.045, 3.0), np.maximum(-2.590 - x, x + 2.530))
        d = np.minimum(d, tll)
        wrap = intersect(box(P, V3(-2.42, sy * 0.975, 1.155), np.array([0.115, 0.035, 0.052]), 0.012), np.maximum(sy * (y - 0.905), 0.0))
        d = smooth_subtract(d, wrap, 0.006)
    # --- squarish wheel arches
    for xa in AX:
        arch = np.maximum(superellipse_prism(P, 'y', xa, WRAD, WRAD + 0.050, WRAD + 0.045, 4.2), 0.74 - ay)
        arch = np.maximum(arch, np.abs(P[:, 0] - xa) - 0.60)
        d = np.maximum(d, -arch)                                    # open the well through the fender
        d = opening_lip(d, P, (xa, 0, WRAD), WRAD + 0.045, lip_w=0.028, amount=0.010, y_in=0.80)
    return d

def tire(P):
    Q = mirror(P, 'y')
    def f(o):
        d = subtract(lathe(Q, 'y', V3(o, 0.84, WRAD), lambda r, h: rect2d(r, h, 0.255, 0.385, 0.140, 0.060)), cylinder(Q, 'y', V3(o, 0.84, WRAD), 0.255))
        return d
    return np.minimum(f(AX[0]), f(AX[1]))

def rim(P):
    Q = mirror(P, 'y'); out = None
    for xa in AX:
        d = spoked_wheel(Q, V3(xa, 0.84, WRAD), rim_r=0.300, tyre_w=0.28, n=5, split=2, dish=0.030,
                         lip=0.016, hub_r=0.075, spoke_w=0.038, axis='y', face=0.055)
        out = d if out is None else np.minimum(out, d)
    return out

def trim_parts(P):                                              # mirrors, roof rails, side steps
    Q = mirror(P, 'y')
    mir = box(Q, V3(0.95, 1.02, 1.28), V3(0.085, 0.10, 0.055), 0.03)
    rail = box(Q, V3(-0.75, 0.80, 1.83), V3(1.15, 0.032, 0.028), 0.02)
    step = box(Q, V3(-0.15, 0.93, 0.30), V3(1.05, 0.075, 0.028), 0.02)
    h1 = box(Q, V3(0.02, 1.000, 1.005), V3(0.105, 0.022, 0.019), 0.008)
    h2 = box(Q, V3(-0.98, 1.000, 1.005), V3(0.105, 0.022, 0.019), 0.008)
    d = np.minimum(np.minimum(mir, rail), np.minimum(step, np.minimum(h1, h2)))
    return d

# --- materials (not judged in clay)
PAINT = paint((0.02, 0.02, 0.024), flake=0.0, rough=0.28)
GLASS = tinted_glass(interior=[((-0.6, -0.4, 1.2), (0.10, 0.22, 0.14)), ((-0.6, 0.4, 1.2), (0.10, 0.22, 0.14)), ((0.4, 0, 1.2), (0.18, 0.18, 0.20))])
PLASTIC = plastic()
CHROME = metal((0.9, 0.9, 0.92), rough=0.08, f0=0.7)
DARKP = plastic((0.004, 0.004, 0.005), rough=0.7)
TIRE = rubber()
RIM = metal((0.82, 0.82, 0.84), rough=0.16)
HEAD = light_emitter((1, 1, 1.05), 2.0)
TAIL = light_emitter((3.0, 0.05, 0.05), 0.9, base=(0.16, 0.006, 0.008))

front = region_and(region_halfspace((1, 0, 0), 2.35), region_normal((1, 0, 0), 0.1))
rear = region_and(region_halfspace((-1, 0, 0), 2.30), region_normal((-1, 0, 0), 0.3))
grille_reg = region_and(region_halfspace((1, 0, 0), 2.3), region_box((2.45, 0, 0.97), (0.3, 0.435, 0.235)))
lamp_reg = region_and(front, region_box((2.45, 0, 1.115), (0.3, 0.95, 0.045), sym_y=True))
layers = [
    (grille_reg, DARKP, None),
    (region_and(rear, region_box((-2.55, 0, 1.15), (0.3, 0.95, 0.075), sym_y=True)), TAIL, None),
    (lamp_reg, HEAD, None),
]
objs = [Obj('body', body, PAINT, layers), Obj('tire', tire, TIRE), Obj('rim', rim, RIM),
        Obj('trim', trim_parts, DARKP)]
lights = Lights3([(0.2, 1.25, 0.9, 0.38, 5.0, 1, 0.55), (np.radians(-60), 0.18, 0.30, 0.16, 1.0, -1), (np.radians(-130), 0.2, 0.3, 0.15, 1.0, -1), (np.radians(35), 0.2, 0.3, 0.16, 1.0, -1), (np.radians(-90), 0.62, 0.95, 0.06, 7.0, 1), (np.radians(-90), 0.22, 0.8, 0.035, 5.0, 1), (np.radians(-105), 0.35, 0.10, 0.55, 3.2, 1, 0.45), (np.radians(75), 0.35, 0.10, 0.55, 2.4, 1, 0.4),
                 (np.radians(165), 0.55, 0.09, 0.6, 3.8, 1), (np.radians(-165), 0.5, 0.09, 0.6, 2.0, 1), (np.radians(-20), 0.12, 0.6, 0.10, 0.9, 1),
                 (np.radians(-60), 0.62, 1.1, 0.05, 2.2, 1), (np.radians(120), 0.45, 1.0, 0.04, 1.6, 1), (np.radians(-135), 0.3, 0.2, 0.6, 1.0, -1)])
scene = Scene(objs, lights)

if __name__ == '__main__':
    W, H, path = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    ss = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    cam = dict(pos=(6.2, -6.0, 1.75), target=(0.05, 0.0, 0.85), fov=29)
    offs = [(0.0, 0.0), (0.5, 0.5), (0.5, 0.0), (0.0, 0.5)]
    hdr = sum(np.minimum(scene.render(W, H, cam, np.array(offs[k % 4]) - 0.5), 60.0) for k in range(ss)) / ss
    develop(hdr, path); print('TOOLS', tool_report())
