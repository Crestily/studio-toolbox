# A race bicycle from the direct-mesh kit (core41). Numbers only; every part is a sweep, a lathe,
# a plate, a rod set or a copy array. x forward, y lateral (+y is the side the camera sees), z up. Metres.
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'core'), os.path.join(ROOT, 'subjects')]
from core import *
from core3 import Lights3
from core41 import *

lights = Lights3([(-0.60, 0.45, 0.75, 0.45, 5.2, 1, 0.55), (np.radians(-60), 0.30, 0.35, 0.30, 1.6, 1)])
STEP = float(os.environ.get('STEP', 0.0016))
PI = np.pi
def V(*a): return np.array(a, float)
def lerp(u, a, b): return a + (b - a) * u

# ---------------- geometry numbers
RT = 0.338                                   # tyre outer radius
BB = V(0.0, 0.0, RT - 0.070)                 # bottom bracket centre
REAR = V(-0.447, 0.0, RT); FRONT = V(0.650, 0.0, RT)
HA = np.radians(72.8); HDIR = V(-np.cos(HA), 0, np.sin(HA))            # head axis, pointing up and back
HT_TOP = V(0.465, 0.0, BB[2] + 0.510); HT_LEN = 0.155; HT_BOT = HT_TOP - HT_LEN * HDIR
SA = np.radians(73.5); SDIR = V(-np.cos(SA), 0, np.sin(SA))
ST_TOP = BB + 0.495 * SDIR
SIDE = V(0, 1, 0)

# ---------------- frame tubes (aero sections: narrow across, deep along)
def tube(ctrl, w, h, n=2.6, sw=0.30, **k):
    return sweep(ctrl, lambda u: ((w(u) if callable(w) else w) * swell(u, 0.10, sw), (h(u) if callable(h) else h) * swell(u, 0.10, sw * 0.8), n), ds=STEP * 1.4, **k)

P_top = [HT_TOP + V(0.004, 0, -0.050), V(0.17, 0, 0.716), V(-0.128, 0, 0.692)]
top = tube(P_top, curve1d([(0, 0.0135), (1, 0.0110)]), curve1d([(0, 0.0300), (0.5, 0.0210), (1, 0.0230)]), 3.0)
P_down = [HT_BOT + 0.040 * HDIR, 0.5 * (HT_BOT + 0.040 * HDIR + BB) + V(0.0, 0, 0.004), BB + V(0.006, 0, 0.012)]
down = tube(P_down, curve1d([(0, 0.0200), (1, 0.0200)]), curve1d([(0, 0.0380), (0.5, 0.0500), (1, 0.0380)]), 3.2)
seat = tube([BB, BB + 0.30 * SDIR, ST_TOP], 0.0140, curve1d([(0, 0.0290), (1, 0.0200)]), 2.8)
post_top = ST_TOP + 0.205 * SDIR
post = tube([ST_TOP - 0.02 * SDIR, post_top], 0.0125, 0.0215, 2.6)
head_prof = [(0, 0), (0.0310, 0), (0.0330, 0.015), (0.0300, 0.050), (0.0300, 0.110), (0.0320, 0.150), (0.0270, HT_LEN), (0, HT_LEN)]
head = lathe(head_prof, axis=HDIR, center=HT_BOT, ds=STEP * 1.2)
chainstays, seatstays = [], []
for s in (1, -1):
    chainstays.append(tube([V(-0.012, s * 0.030, 0.268), V(-0.22, s * 0.052, 0.282), REAR + V(0, s * 0.0675, 0)],
                           curve1d([(0, 0.0110), (1, 0.0085)]), curve1d([(0, 0.0150), (1, 0.0105)]), 2.4))
    seatstays.append(tube([ST_TOP + V(0.004, s * 0.013, -0.045), V(-0.292, s * 0.040, 0.545), REAR + V(0, s * 0.0675, 0.012)],
                          curve1d([(0, 0.0065), (1, 0.0055)]), curve1d([(0, 0.0120), (1, 0.0090)]), 2.4))
bbshell = lathe([(0, -0.0345), (0.0215, -0.0345), (0.0215, 0.0345), (0, 0.0345)], axis=SIDE, center=BB, ds=STEP * 1.2)
seat_cluster = lathe([(0, -0.030), (0.016, -0.026), (0.019, -0.01), (0.019, 0.02), (0.0125, 0.04), (0, 0.04)], axis=SDIR, center=ST_TOP - 0.03 * SDIR, ds=STEP * 1.2)
bulbs = [blob(HT_TOP - 0.035 * HDIR + V(0.004, 0, -0.012), (0.050, 0.030), HDIR, ds=0.0016),
         blob(HT_BOT + 0.045 * HDIR + V(0.006, 0, 0.0), (0.050, 0.034), HDIR, ds=0.0016),
         blob(ST_TOP - 0.045 * SDIR + V(0.004, 0, 0.0), (0.060, 0.024), SDIR, ds=0.0016),
         blob(BB + V(0.0, 0.0, 0.0), (0.040, 0.030), SIDE, ds=0.0016),
         blob(BB + 0.06 * SDIR, (0.050, 0.020), SDIR, ds=0.0016),
         *[blob(REAR + V(0.002, s * 0.0675, 0.004), (0.016, 0.011), SIDE, ds=0.0012) for s in (1, -1)]]
def tube_f(ctrl, w, h, n=2.6, sw=0.30, **k):
    return sweep_field(ctrl, lambda u: ((w(u) if callable(w) else w) * swell(u, 0.10, sw * 0.5), (h(u) if callable(h) else h) * swell(u, 0.10, sw * 0.4), n), ds=0.003, **k)
_hp = np.array(head_prof)
_hr = lambda u: np.interp(u * HT_LEN, _hp[1:-1, 1], _hp[1:-1, 0])
FK = 0.014
fields = [
    tube_f(P_top, curve1d([(0, 0.0135), (1, 0.0110)]), curve1d([(0, 0.0300), (0.5, 0.0210), (1, 0.0230)]), 3.0),
    tube_f(P_down, curve1d([(0, 0.0200), (1, 0.0200)]), curve1d([(0, 0.0380), (0.5, 0.0500), (1, 0.0380)]), 3.2),
    tube_f([BB, BB + 0.30 * SDIR, ST_TOP], 0.0140, curve1d([(0, 0.0290), (1, 0.0200)]), 2.8),
    tube_f([ST_TOP - 0.02 * SDIR, post_top], 0.0125, 0.0215, 2.6),
    sweep_field([HT_BOT, HT_TOP], lambda u: (_hr(u), _hr(u), 2.0, 0, 0), ds=0.004),
    sweep_field([BB - 0.0345 * SIDE, BB + 0.0345 * SIDE], (0.0215, 0.0215, 2.0), ds=0.004),
    sweep_field([ST_TOP - 0.03 * SDIR, ST_TOP + 0.04 * SDIR], lambda u: (0.019, 0.019, 2.0), ds=0.004)]
for s_ in (1, -1):
    fields.append(tube_f([V(-0.012, s_ * 0.030, 0.268), V(-0.22, s_ * 0.052, 0.282), REAR + V(0, s_ * 0.0675, 0)], curve1d([(0, 0.0110), (1, 0.0085)]), curve1d([(0, 0.0150), (1, 0.0105)]), 2.4))
    fields.append(tube_f([ST_TOP + V(0.004, s_ * 0.013, -0.045), V(-0.292, s_ * 0.040, 0.545), REAR + V(0, s_ * 0.0675, 0.012)], curve1d([(0, 0.0065), (1, 0.0055)]), curve1d([(0, 0.0120), (1, 0.0090)]), 2.4))
    fields.append(sweep_field([REAR + V(0.002, s_ * 0.0585, 0.004), REAR + V(0.002, s_ * 0.0765, 0.004)], (0.016, 0.016, 2.0), ds=0.003))
# FRAME is fused below, together with the fork

# ---------------- fork
CROWN = HT_BOT - 0.014 * HDIR
fork_blades = []
for s in (1, -1):
    A_ = CROWN + V(0, s * 0.047, 0.0); B_ = FRONT + V(0, s * 0.050, 0.0); M_ = 0.5 * (A_ + B_) + V(0.006, 0, 0.0)
    ctrl = [A_, M_, B_]
    fork_blades.append(tube(ctrl, curve1d([(0, 0.0095), (1, 0.0065)]), curve1d([(0, 0.0185), (0.5, 0.0140), (1, 0.0095)]), 3.0, sw=0.10))
    fields.append(tube_f(ctrl, curve1d([(0, 0.0105), (1, 0.0068)]), curve1d([(0, 0.0230), (0.5, 0.0150), (1, 0.0098)]), 3.0, sw=0.10))
fork_crown = sweep([CROWN + V(0, -0.052, 0), CROWN + V(0, 0, 0.003), CROWN + V(0, 0.052, 0)], (0.0160, 0.0170, 2.6), ds=STEP * 1.4, up=V(0, 0, 1))
steer = lathe([(0, -0.045), (0.0125, -0.045), (0.0125, 0.0), (0, 0.0)], axis=HDIR, center=HT_TOP + 0.01 * HDIR, ds=STEP * 1.2)
fields.append(sweep_field([CROWN + V(0, -0.054, 0), CROWN + V(0, 0, 0.003), CROWN + V(0, 0.054, 0)], (0.0185, 0.0215, 2.6), ds=0.003, up=V(0, 0, 1)))
FORK = merge(fork_crown, *fork_blades)
FRAME = fuse(fields, FK, h=float(os.environ.get('FH', 0.0020)))

# ---------------- cockpit
SPACER = HT_TOP + 0.034 * HDIR
STEM_END = SPACER + V(0.120, 0, 0.012)
stem = sweep([SPACER, SPACER + V(0.050, 0, 0.004), STEM_END], lambda u: (0.0170 - 0.003 * u, 0.0165 - 0.002 * u, 2.8), ds=STEP * 1.3)
stem_cap = lathe([(0, 0), (0.0180, 0), (0.0180, 0.034), (0.0145, 0.034), (0, 0.034)], axis=HDIR, center=HT_TOP, ds=STEP * 1.2)
clamp = lathe([(0, -0.037), (0.0225, -0.037), (0.0225, 0.037), (0, 0.037)], axis=SIDE, center=STEM_END, ds=STEP * 1.2)
BC = STEM_END
def bar_side(s):
    return [BC + V(0, 0, 0), BC + V(0, s * 0.040, 0), BC + V(0.002, s * 0.075, 0.000), BC + V(0.010, s * 0.106, 0.000),
            BC + V(0.050, s * 0.112, 0.002), BC + V(0.098, s * 0.109, -0.018), BC + V(0.135, s * 0.105, -0.056), BC + V(0.142, s * 0.101, -0.100),
            BC + V(0.126, s * 0.098, -0.127), BC + V(0.090, s * 0.097, -0.130), BC + V(0.062, s * 0.097, -0.122)]
bar_full = bar_side(-1)[::-1][:-1] + bar_side(1)
BAR = sweep(bar_full, (0.0105, 0.0105, 2.0), ds=STEP * 1.3, up=V(0, 0, 1))
def tape_side(s):
    pts = bar_side(s)[3:]
    L = np.linalg.norm(np.diff(spline(pts, STEP), axis=0), axis=1).sum()
    nrid = L / 0.0105
    return sweep(pts, lambda u: (0.0138 * (1 + 0.035 * np.sin(2 * PI * nrid * u)), 0.0138 * (1 + 0.035 * np.sin(2 * PI * nrid * u)), 2.0), ds=STEP * 1.2, up=V(0, 0, 1))
TAPE = merge(tape_side(1), tape_side(-1))
hoods, levers = [], []
for s in (1, -1):
    h0 = BC + V(0.030, s * 0.109, 0.014)
    hoods.append(sweep([h0, h0 + V(0.040, 0, 0.008), h0 + V(0.090, 0, 0.016), h0 + V(0.128, 0, 0.002), h0 + V(0.140, 0, -0.040)], lambda u: (0.0170 + 0.0035 * np.sin(PI * np.minimum(1, u * 1.3)) - 0.004 * u, 0.0230 - 0.009 * u + 0.004 * np.sin(PI * u), 2.5, 0, 0.003 * (1 - u)), ds=STEP * 1.3))
    levers.append(sweep([BC + V(0.150, s * 0.109, -0.045), BC + V(0.170, s * 0.109, -0.085), BC + V(0.172, s * 0.109, -0.140)], lambda u: (0.0065, 0.0105 - 0.004 * u, 2.8), ds=STEP * 1.2))
HOODS = merge(*hoods); LEVERS = merge(*levers)

# ---------------- saddle and rails
SP = post_top
sx0 = SP[0] - 0.175; sx1 = SP[0] + 0.093
sad_path = [V(sx0, 0, SP[2] + 0.034), V(lerp(0.25, sx0, sx1), 0, SP[2] + 0.020), V(lerp(0.55, sx0, sx1), 0, SP[2] + 0.012), V(lerp(0.85, sx0, sx1), 0, SP[2] + 0.016), V(sx1, 0, SP[2] + 0.026)]
def sad_w(u):
    base = 0.0145 + 0.0545 * np.clip(1 - u, 0, 1) ** 1.5
    r = np.clip(np.minimum(u / 0.07, (1 - u) / 0.05), 0, 1)
    return base * np.sqrt(1 - (1 - r) ** 2)
SADDLE = sweep(sad_path, lambda u: (sad_w(u), 0.0080 + 0.0090 * np.clip(1 - 1.4 * u, 0, 1) + 0.002 * np.sin(PI * u), 2.7, 0, -0.003), ds=STEP * 1.4)
rails = []
for s in (1, -1):
    rails.append(sweep([V(sx0 + 0.028, s * 0.040, SP[2]), V(SP[0] - 0.05, s * 0.032, SP[2] - 0.011), V(SP[0] + 0.02, s * 0.025, SP[2] - 0.012), V(sx1 - 0.020, s * 0.010, SP[2] + 0.004)], (0.0022, 0.0022, 2.0), ds=STEP * 1.2, up=V(0, 0, 1)))
SADDLE_ALL = merge(SADDLE, *rails)
SEATCLAMP = lathe([(0, -0.012), (0.011, -0.012), (0.011, 0.012), (0, 0.012)], axis=SIDE, center=SP + V(0, 0, -0.008), ds=STEP)

# ---------------- wheels
def wheel_parts(C, rim_inner, side_spokes=14):
    tire = lathe([(0.3245 + 0.0135 * np.cos(a), 0.0118 * np.sin(a)) for a in np.linspace(0, 2 * PI, 40, endpoint=False)], axis=SIDE, center=C, ds=STEP)
    rim = lathe([(0.309, -0.0105), (0.309, 0.0105), (0.2995, 0.0135), (0.285, 0.0140), (0.272, 0.0125), (rim_inner, 0.0090), (rim_inner, -0.0090), (0.272, -0.0125), (0.285, -0.0140), (0.2995, -0.0135)], axis=SIDE, center=C, ds=STEP)
    hub = lathe([(0, -0.050), (0.0075, -0.050), (0.0075, -0.040), (0.0150, -0.036), (0.0150, -0.032), (0.0290, -0.031), (0.0290, -0.028), (0.0130, -0.026), (0.0130, 0.026), (0.0290, 0.028),
                 (0.0290, 0.031), (0.0150, 0.032), (0.0150, 0.036), (0.0075, 0.040), (0.0075, 0.050), (0, 0.050)], axis=SIDE, center=C, ds=STEP)
    A, B = [], []
    for s in (1, -1):
        for k in range(side_spokes):
            ah = 2 * PI * k / side_spokes + (0.0 if s > 0 else PI / side_spokes)
            dr = 1 if k % 2 == 0 else -1
            ar = ah + dr * 0.90
            A.append(C + V(0.0285 * np.cos(ah), s * 0.030, 0.0285 * np.sin(ah)))
            B.append(C + V(rim_inner * 1.004 * np.cos(ar), s * 0.0065, rim_inner * 1.004 * np.sin(ar)))
    spokes = rods(A, B, 0.0010, 0.0012, ds=0.0009, sides=5)
    return tire, rim, hub, spokes
f_tire, f_rim, f_hub, f_spokes = wheel_parts(FRONT, 0.262)
r_tire, r_rim, r_hub, r_spokes = wheel_parts(REAR, 0.262)
TIRES = merge(f_tire, r_tire); RIMS = merge(f_rim, r_rim); HUBS = merge(f_hub, r_hub); SPOKES = merge(f_spokes, r_spokes)

# ---------------- brakes
def rotor(C, y):
    outer = lambda t: 0.080 + 0.0 * t
    mask = lambda r, t: (r < 0.0420) | ((r > 0.0420) & (r < 0.0545) & (np.cos(6 * t) > 0.80)) | ((r > 0.0545) & ~((r > 0.0605) & (r < 0.0745) & (np.cos(36 * t) > 0.15)))
    p = plate(outer, 0.0215, 0.0020, ds=STEP * 1.3, mask=mask, rmax=0.080)
    return place(p, frame(SIDE), C + V(0, y, 0))
ROTORS = merge(rotor(FRONT, -0.0425), rotor(REAR, -0.0425))
def caliper(C, ang, y):
    a = np.radians(ang); c = C + 0.080 * V(np.cos(a), 0, np.sin(a)); tng = V(-np.sin(a), 0, np.cos(a))
    body = sweep([c + V(0, y - 0.003, 0) + 0.024 * tng, c + V(0, y - 0.003, 0) - 0.024 * tng], lambda u: (0.0120, 0.0150 + 0.003 * np.sin(PI * u), 3.2), ds=STEP * 1.3)
    cyl = rods([c + V(0, y - 0.012, 0) + 0.011 * tng], [c + V(0, y - 0.012, 0) + 0.011 * tng + V(0, -0.012, 0)], 0.0075, 0.0075, ds=0.0015, sides=12)
    ear = [rods([c + V(0, y - 0.003, 0) + o * tng - 0.009 * V(np.cos(a), 0, np.sin(a))], [c + V(0, y - 0.003, 0) + o * tng - 0.025 * V(np.cos(a), 0, np.sin(a))], 0.0038, 0.0038, ds=0.0015, sides=8) for o in (-0.016, 0.016)]
    return merge(body, cyl, *ear)
CALIPERS = merge(caliper(FRONT, 60, -0.0425), caliper(REAR, 150, -0.0425))

# ---------------- drivetrain
PITCH = 0.0127
def gear_r(T): return PITCH * T / (2 * PI)
def teeth_fn(T, depth=0.0034):
    return teeth_tri(T, gear_r(T) - 0.0004, depth, 1.2)
def sprocket(T, inner, mask=None, thick=0.0016):
    p = plate(teeth_fn(T), inner, thick, ds=STEP * 1.1, mask=mask, rmax=gear_r(T) + 0.003)
    return place(p, frame(SIDE), V(0, 0, 0))
CRANK_ANG = np.radians(-28)
Y_RING = 0.0535
big_mask = lambda r, t: (r < 0.046) | (np.cos(5 * t) > 0.86) | (r > 0.0885)
small_mask = lambda r, t: (r < 0.046) | (np.cos(5 * t) > 0.86) | (r > 0.0560)
ring50 = place(sprocket(50, 0.020, big_mask), None, BB + V(0, Y_RING, 0))
ring34 = place(sprocket(34, 0.020, small_mask), None, BB + V(0, Y_RING - 0.0085, 0))
CHAINRINGS = merge(ring50, ring34)
TEETH = [32, 28, 24, 21, 19, 17, 15, 14, 13, 12, 11]
casset = []
for i, T in enumerate(TEETH):
    m = None if T < 20 else (lambda r, t, T=T: (r < 0.0235) | (np.cos(5 * t + 0.4) > 0.55) | (r > gear_r(T) - 0.0085))
    casset.append(place(sprocket(T, 0.019, m, 0.0021), None, REAR + V(0, 0.038 + 0.0036 * i, 0)))
    if i:
        casset.append(lathe([(0, -0.0018), (0.019 + 0.0006 * i, -0.0018), (0.019 + 0.0006 * i, 0.0018), (0, 0.0018)], axis=SIDE, center=REAR + V(0, 0.038 + 0.0036 * (i - 0.5), 0), ds=STEP))
casset.append(lathe([(0, 0.036), (0.020, 0.036), (0.020, 0.074), (0.0145, 0.077), (0.0145, 0.079), (0, 0.079)], axis=SIDE, center=REAR, ds=STEP))
CASSETTE = merge(*casset)

CRANKR = 0.1725
dirc = V(np.cos(CRANK_ANG), 0, np.sin(CRANK_ANG))
def crank(s, d):
    y0 = s * 0.064
    path = [BB + V(0, y0, 0), BB + d * 0.060 + V(0, y0 + s * 0.006, 0), BB + d * CRANKR + V(0, y0 + s * 0.012, 0)]
    return sweep(path, lambda u: (0.0105 - 0.003 * u, 0.0150 - 0.0075 * u, 3.0), ds=STEP * 1.3)
CRANKS = merge(crank(1, dirc), crank(-1, -dirc))
spider = []
for j in range(5):
    a = 2 * PI * j / 5 + CRANK_ANG
    spider.append(sweep([BB + V(0, 0.062, 0) + 0.020 * V(np.cos(a), 0, np.sin(a)), BB + V(0, Y_RING + 0.002, 0) + 0.080 * V(np.cos(a), 0, np.sin(a))],
                        (0.0035, 0.0085, 2.6), ds=STEP * 1.3))
SPIDER = merge(*spider)
pedals = []
for s, d in ((1, dirc), (-1, -dirc)):
    pc = BB + d * CRANKR + V(0, s * 0.082, 0)
    pedals.append(sweep([pc + V(-0.052, 0, 0), pc + V(0.050, 0, 0)], lambda u: (0.0120, 0.0075 + 0.003 * np.sin(PI * u), 3.0), ds=STEP * 1.3))
    pedals.append(rods([BB + d * CRANKR + V(0, s * 0.070, 0)], [pc + V(0, s * 0.020, 0)], 0.0055, 0.0045, ds=STEP * 2.0, sides=10))
PEDALS = merge(*pedals)
axle = rods([BB + V(0, -0.080, 0)], [BB + V(0, 0.080, 0)], 0.0095, 0.0095, ds=STEP * 2.0, sides=14)

# chain: a hull belt over the chainring, cog and the derailleur pulleys; links ride the belt
PUL1 = V(REAR[0] - 0.008, Y_RING, REAR[2] - 0.045); PUL2 = V(REAR[0] - 0.026, Y_RING, REAR[2] - 0.088)
belt_path = belt([(BB + V(0, Y_RING, 0), gear_r(50) - 0.0003, 1), (REAR + V(0, Y_RING, 0), gear_r(17) - 0.0003, 1), (PUL1, gear_r(12), -1), (PUL2, gear_r(12), 1)], ds=STEP * 1.5)
def link(w_out):
    plates = [sweep([V(-0.0095, y, 0), V(0.0095, y, 0)], (0.0005, 0.0040, 3.4), ds=0.0007) for y in (w_out, -w_out)]
    pins = [rods([V(x, -w_out - 0.0004, 0)], [V(x, w_out + 0.0004, 0)], 0.0017, 0.0017, ds=0.0007, sides=8) for x in (-0.0063, 0.0063)]
    return merge(*plates, *pins)
CHAIN = merge(along_path(link(0.0033), belt_path, 2 * PITCH, start=0.0), along_path(link(0.0023), belt_path, 2 * PITCH, start=PITCH))
RD = []
for P in (PUL1, PUL2):
    RD.append(place(plate(teeth_fn(12, 0.0028), 0.0050, 0.0030, ds=STEP), frame(SIDE), P))
for y in (-0.0045, 0.0045):
    RD.append(sweep([PUL1 + V(0, y, 0), PUL2 + V(0, y, 0)], (0.0016, 0.0105, 3.0), ds=STEP * 1.3))
HANGER = REAR + V(-0.012, 0.0, -0.002)
RD.append(sweep([V(HANGER[0], 0.0700, HANGER[2]), V(HANGER[0] - 0.004, 0.0640, PUL1[2] + 0.020), PUL1 + V(0, 0.0045, 0.0)], (0.0095, 0.0120, 2.6), ds=STEP * 1.3))
RD.append(rods([V(HANGER[0] + 0.010, 0.080, HANGER[2] - 0.004)], [V(HANGER[0] - 0.004, 0.072, PUL1[2] + 0.010)], 0.0045, 0.0045, ds=STEP * 2, sides=8))
RD.append(sweep([V(HANGER[0] - 0.004, 0.0785, HANGER[2] - 0.010), V(HANGER[0] - 0.014, 0.0775, PUL1[2] + 0.030)], lambda u: (0.0070, 0.0110 - 0.002 * u, 2.8), ds=STEP * 1.3))
RD.append(sweep([V(HANGER[0] + 0.014, 0.0745, HANGER[2] - 0.006), V(HANGER[0] + 0.004, 0.0735, PUL1[2] + 0.034)], lambda u: (0.0060, 0.0090, 2.8), ds=STEP * 1.3))
RD.append(rods([V(PUL1[0], 0.040, PUL1[2])], [V(PUL1[0], 0.064, PUL1[2])], 0.0070, 0.0070, ds=0.0015, sides=12))
RD.append(rods([V(PUL2[0], 0.040, PUL2[2])], [V(PUL2[0], 0.064, PUL2[2])], 0.0050, 0.0050, ds=0.0015, sides=10))
REARDER = merge(*RD)
FRONTDER = merge(*[sweep([BB + V(0.020, Y_RING + o, 0.075), BB + V(0.050, Y_RING + o, 0.115), BB + V(0.0, Y_RING + o, 0.118), BB + V(-0.040, Y_RING + o, 0.090)], (0.0014, 0.0095, 3.0), ds=STEP * 1.3) for o in (-0.0135, 0.0135)])


# ---------------- hoses, axle ends, junction fillets
hoses = []
_dt = spline(P_down, 0.01)
def _dtp(u, y, dz=0.0): p = _dt[int(u * (len(_dt) - 1))]; return V(p[0], y, p[2] + dz)
_bl = 0.5 * (CROWN + FRONT)
for s in (1, -1):
    lev = BC + V(0.150, s * 0.109, -0.095)
    mid1 = lev + V(-0.060, -s * 0.050, 0.060); mid2 = HT_TOP + V(0.030, 0.0, -0.040)
    if s == 1:   # front brake: lever, up the bar, into the head, down the fork leg to the caliper
        path = [lev, mid1, mid2, HT_TOP - 0.040 * HDIR + V(0.030, -0.020, 0.0), CROWN + V(0.016, -0.045, 0.0), _bl + V(0.010, -0.064, 0.0), FRONT + V(0.012, -0.062, 0.070), FRONT + V(0.0, -0.0425, 0.082)]
    else:        # rear brake: along the down tube, round the bracket, along the chain stay
        path = [lev, mid1, mid2, HT_TOP - 0.040 * HDIR + V(0.030, -0.020, 0.0), _dtp(0.10, -0.028, 0.010), _dtp(0.45, -0.036, 0.016), _dtp(0.85, -0.033, 0.012), BB + V(-0.030, -0.040, 0.030), V(-0.13, -0.050, 0.292), V(-0.26, -0.058, 0.298), REAR + V(0.0, -0.0425, 0.070)]
    hoses.append(sweep(path, (0.0030, 0.0030, 2.0), ds=0.0012, up=V(0, 0, 1)))
HOSES = merge(*hoses)
AXLES = merge(*[rods([C + V(0, -0.062, 0)], [C + V(0, 0.066, 0)], 0.0050, 0.0050, ds=0.002, sides=10) for C in (FRONT, REAR)],
              *[rods([C + V(0, -0.072, 0)], [C + V(0, -0.058, 0)], 0.0095, 0.0095, ds=0.002, sides=12) for C in (FRONT, REAR)])
fillets = merge(
    lathe([(0, -0.050), (0.030, -0.040), (0.034, 0.0), (0.030, 0.045), (0, 0.055)], axis=V(0.30, 0, -0.95), center=HT_BOT + 0.05 * HDIR + V(0.015, 0, -0.02), ds=0.002),
    sweep([HT_TOP - 0.02 * HDIR + V(0.0, 0, -0.01), HT_TOP - 0.075 * HDIR + V(0.01, 0, 0)], lambda u: (0.0160, 0.0300 + 0.0 * u, 2.6), ds=0.0016),
    sweep([ST_TOP - 0.01 * SDIR, ST_TOP - 0.08 * SDIR], (0.0150, 0.0300, 2.6), ds=0.0016))

# ---------------- scene
MESHES = {'frame': FRAME, 'stem': merge(stem, stem_cap, clamp, steer), 'bar': BAR, 'tape': TAPE, 'hoods': HOODS, 'levers': LEVERS,
          'saddle': SADDLE_ALL, 'seatclamp': SEATCLAMP, 'tires': TIRES, 'rims': RIMS, 'hubs': merge(HUBS, axle), 'spokes': SPOKES, 'rotors': ROTORS, 'calipers': CALIPERS,
          'chainrings': merge(CHAINRINGS, SPIDER), 'cassette': CASSETTE, 'cranks': CRANKS, 'pedals': PEDALS, 'chain': CHAIN, 'rearder': REARDER, 'frontder': FRONTDER, 'hoses': HOSES, 'axles': AXLES, 'fillets': fillets}
MESHES = {k: mirror_mesh(m_) for k, m_ in MESHES.items()}      # drive side faces the camera at -y, front of the bike to the right
objs = []
BBOX = ((-0.95, -0.30, -0.05), (0.95, 0.30, 1.10))
scene = Scene(objs, lights, bbox=BBOX, floor_pool=0.12, floor_gloss=0.06)
scene_form = Scene(objs, lights, bbox=BBOX, floor_pool=0.10, floor_gloss=0.06)
CARBON = (0.34, 0.34, 0.36); ALU = (0.62, 0.63, 0.66); STEEL = (0.50, 0.51, 0.54)
COLORS = {'frame': CARBON, 'fork': CARBON, 'stem': (0.31, 0.31, 0.32), 'bar': (0.31, 0.31, 0.32), 'tape': (0.27, 0.27, 0.28), 'hoods': (0.29, 0.29, 0.29), 'levers': (0.32, 0.32, 0.33),
          'saddle': (0.29, 0.29, 0.29), 'seatclamp': (0.37, 0.37, 0.37), 'tires': (0.28, 0.28, 0.28), 'rims': (0.46, 0.46, 0.47), 'hubs': (0.36, 0.36, 0.37), 'spokes': (0.39, 0.39, 0.41),
          'rotors': ALU, 'calipers': (0.33, 0.33, 0.34), 'chainrings': (0.33, 0.33, 0.34), 'cassette': STEEL, 'cranks': (0.30, 0.30, 0.31), 'pedals': (0.32, 0.32, 0.33),
          'chain': STEEL, 'rearder': (0.35, 0.35, 0.35), 'frontder': (0.50, 0.50, 0.53), 'hoses': (0.12, 0.12, 0.13), 'axles': (0.55, 0.55, 0.58), 'fillets': CARBON}
if os.environ.get('DARK'):
    COLORS = {k: (tuple(0.30 * x for x in c) if k not in ('rotors', 'cassette', 'chain', 'axles', 'frontder') else tuple(0.8 * x for x in c)) for k, c in COLORS.items()}
DEFAULT_COLOR = (0.2, 0.2, 0.2)
MATERIALS = {'carbon': dict(alpha=1.0, spec=0.35, rough=0.38), 'rubber': dict(alpha=1.0, spec=0.06, rough=0.85), 'metal': dict(alpha=1.0, spec=0.55, rough=0.28, refl=0.15, fres=5.0)}
_met = ('axles', 'rotors', 'cassette', 'chain', 'frontder', 'hubs', 'spokes', 'seatclamp')
MATERIALS_OF = {k: ('metal' if k in _met else ('rubber' if k in ('tires', 'tape', 'saddle', 'hoods') else 'carbon')) for k in MESHES}
SPACING = {k: 0.0016 for k in MESHES}
SPACING.update({'tires': 0.0020, 'spokes': 0.0011, 'chain': 0.0009})
LIGHT = (-0.40, -0.65, 0.65)
VIEWS = {'side': dict(pos=(0.10, -8.0, 0.50), target=(0.10, 0.0, 0.50), fov=10.0),
         'three4': dict(pos=(3.2, -5.2, 1.5), target=(0.05, 0.0, 0.48), fov=10),
         'gear': dict(pos=(-0.20, -4.0, 0.27), target=(-0.20, 0.0, 0.27), fov=7.5),
         'drive': dict(pos=(-0.15, -4.0, 0.30), target=(-0.15, 0.0, 0.29), fov=3.2),
         'front': dict(pos=(6.0, 0.0, 0.52), target=(0.0, 0.0, 0.50), fov=9)}
CLAY_KW = {'wrap': 0.55, 'ambient': 0.42, 'key': 0.60, 'fill': 0.20, 'fill_dir': (0.75, 0.35, 0.15), 'sky': (0.80, 0.82, 0.88), 'ground': (0.70, 0.70, 0.70),
           'ao': 0.45, 'ao_scale': 0.006, 'ao_radius': 1.0, 'rim': 0.12, 'smooth': 1.0, 'ink': 0.0, 'bg': (0.84, 0.84, 0.85), 'bg_bottom': (0.80, 0.80, 0.81)}
