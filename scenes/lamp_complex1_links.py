"""Complex lamp links built with bool1 (solids): base with bore and stop lugs, arm1 with hub bore, tab and flange, arm2 with pin.
Frame, mm, rest pose q = 0: base joint axis z through the origin, arm1 vertical; elbow axis y at (0,0,ZE); arm2 axis +z in its own
frame; head joint axis y. Every number: SPEC (given), DESIGN (agreed in docs/LAMP_complex1_SPEC.md) or SOLVED (found by measurement)."""
import os, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
for d in ('core', 'scenes'):
    sys.path.insert(0, os.path.join(HERE, '..', d))
import bool1 as B

N = 48                                 # polygon sides of every cylinder
TUBE_R, BORE_R = 7.5, 8.0              # SPEC 15 mm outside diameter; DESIGN bore R8 (0.5 mm radial clearance)
DISC_R, DISC_H, BOSS_R, BOSS_H = 71.0, 12.0, 22.0, 40.0   # DISC_R 80 -> 72 at 13:50 (shade rim 3.43 mm inside the R80 disc at base 110/head 57);
                                                          # 72 -> 71 at 04:56 for the base-60/head-59.74 interference. Measured on 91 poses around
                                                          # that contact: R72 leaves 0.001314 mm, R71.5 gives 0.323880 mm, R71 gives 0.673387 mm.
                                                          # The disc was chosen over raising the shade rim: per millimetre of change the disc buys
                                                          # 0.65 mm of radial clearance, while raising the rim moves the rim radius by only 0.5 mm/mm
                                                          # (fixed cone half angle) and shortens the shade, so it would have to move 1.35 mm for the same gap.   # DISC_R 80 -> 72 at 13:50: G4 found the shade rim 3.43 mm inside the R80 disc at (base 110, elbow 135, head 57); R72.5 was the first clean radius, R72 keeps a 0.5 mm margin
Z_BOSS_TOP = DISC_H + BOSS_H           # 52
BORE_DEPTH = 30.0
ZE = 274.0                             # elbow height: arm1 tube from z=24 to ZE (250 long, DESIGN)
HUB_R, HUB_L = 14.0, 30.0
ARM2_L = 200.0


def cyl(p0, p1, r): return B.cylinder(p0, p1, r, N)


def base_body(lug_yaw_deg):
    disc = cyl((0, 0, 0), (0, 0, DISC_H), DISC_R)
    boss = cyl((0, 0, DISC_H - 1), (0, 0, Z_BOSS_TOP), BOSS_R)
    lugs = [B.box(center=(17 * np.cos(np.radians(a)), 17 * np.sin(np.radians(a)), Z_BOSS_TOP - 3 + 5), size=(6, 6, 10)) for a in lug_yaw_deg]
    # box() is axis aligned: rotate each lug about z so its faces are radial
    out = B.union(disc, boss)
    for a, L in zip(lug_yaw_deg, lugs):
        out = B.union(out, rot_z(L, a, (17 * np.cos(np.radians(a)), 17 * np.sin(np.radians(a)))))
    # MOUNT (design, 05:15): the disc on its own read as a bare disc with the post standing on nothing. A desk lamp base
    # needs something that holds the post: a raised collar the boss foot is seated in, and a set screw through the boss
    # wall clamping the post in its bore. Nothing decorative; both are the parts that make it stay put.
    collar = cyl((0, 0, DISC_H - 2.0), (0, 0, DISC_H + 4.0), 27.0)
    out = B.union(out, collar)
    screw = cyl((19.0, 0, 30.0), (26.5, 0, 30.0), 3.2)
    out = B.union(out, screw)
    bore = cyl((0, 0, Z_BOSS_TOP - BORE_DEPTH), (0, 0, Z_BOSS_TOP + 1), BORE_R)
    out = B.subtract(out, bore)
    slot = B.box(center=(26.5, 0, 30.0), size=(1.2, 1.4, 5.0))     # the screwdriver slot in the set screw head
    return B.subtract(out, slot)


def rot_z(M, deg, about):
    V, F = M; V = np.asarray(V, float).copy(); a = np.radians(deg); c, s = np.cos(a), np.sin(a)
    x = V[:, 0] - about[0]; y = V[:, 1] - about[1]
    V[:, 0] = about[0] + c * x - s * y; V[:, 1] = about[1] + s * x + c * y
    return V, F



def arm1_body():
    tube = cyl((0, 0, 24), (0, 0, ZE), TUBE_R)
    flange = cyl((0, 0, Z_BOSS_TOP + 0.5), (0, 0, Z_BOSS_TOP + 4.5), 13.0)
    tab = B.box(center=(15.0, 0, Z_BOSS_TOP + 6.5), size=(6, 6, 8))           # z 56.5 .. 64.5? see lug heights; overlaps the flange by 0.5
    hub = cyl((0, -HUB_L / 2, ZE), (0, HUB_L / 2, ZE), HUB_R)
    out = B.union(tube, flange)
    out = B.union(out, tab)
    out = B.union(out, hub)
    bore = cyl((0, -HUB_L / 2 - 1, ZE), (0, HUB_L / 2 + 1, ZE), BORE_R)
    return B.subtract(out, bore)


HEAD_PIN_R, HEAD_BORE_R = 4.0, 4.5
SHADE_SPIN_DEG = 180.0                     # DESIGN: spin the shade about its collar so it leans away from the arm2 rise bar (first try, 0 deg, interpenetrated the bar)
RISE, NECK = 30.0, 20.0                    # SPEC: dof-0 fixed offsets, 0.030 m and 0.020 m
ARM2_Y = 24.0                              # DESIGN: arm2 sits beside the hub, not inside it
PIN_Y0, PIN_Y1 = 31.5, 55.5


def arm2_body():
    """Local frame: elbow axis y through the origin, arm2 axis +z, neck then rise to the head pin (SPEC offsets)."""
    # KNUCKLE (design, 05:15): was a 20x16x30 box at the elbow, which reads as a cube with an arm through it. A barrel on
    # the hinge axis, 0.6 mm clear of arm1's hub so the joint line is real, with the shaft visible through the gap.
    pin = cyl((0, -17, 0), (0, HUB_L / 2 + 1.0, 0), TUBE_R)                      # the shaft in the elbow bore, y -17..16
    knuckle = cyl((0, HUB_L / 2 + 0.6, 0), (0, HUB_L / 2 + 19.0, 0), HUB_R)      # y 15.6..34, same radius as arm1's hub
    tube = cyl((0, ARM2_Y, 0), (0, ARM2_Y, ARM2_L + NECK), TUBE_R)
    # the head bar stays the 45x17x17 box for now: swapping it for a round bar makes bool1.union fail at the head pin's
    # exit through the bar's curved surface (OutputError: 3 boundary edges, first bad edge at [28.02, 32.28, 216.48],
    # the pin facets tangent to the bar facets). A round head needs a pin boss designed for it, not a swap.
    rise = B.box(center=((-7.5 + 37.5) / 2, ARM2_Y, ARM2_L + NECK), size=(45, 17, 17))
    hp = cyl((RISE, ARM2_Y, ARM2_L + NECK), (RISE, PIN_Y1, ARM2_L + NECK), HEAD_PIN_R)   # head pin along y out of the bar
    out = B.union(pin, knuckle)
    out = B.union(out, tube)
    out = B.union(out, rise)
    out = B.union(out, hp)
    return out


def head_point_local():
    return np.array([RISE, 0.5 * (PIN_Y0 + PIN_Y1), ARM2_L + NECK])


def place_shade(V):
    """Shade assembly (own frame, collar axis through crossing point pc, direction d) -> arm2 local frame. The collar's free end points back
    along -z of arm2 (toward the elbow); the cross bore of the head pin is at s = 14 from the crossing; collar axis passes through the head pin."""
    import lamp_complex1_junction as J
    pc, d = J.collar_axis()
    target = np.array([0, 0, -1.0])
    # rotation about y taking d to target
    ang = np.arctan2(target[0], target[2]) - np.arctan2(d[0], d[2])
    c, sn = np.cos(ang), np.sin(ang); R = np.array([[c, 0, sn], [0, 1, 0], [-sn, 0, c]])
    bore_c = pc + 14.0 * d
    Vn = (np.asarray(V) - bore_c) @ R.T
    hp = head_point_local()
    sp = np.radians(SHADE_SPIN_DEG); cs, ss = np.cos(sp), np.sin(sp)          # spin about the collar axis, which is now local z
    Vn = Vn @ np.array([[cs, -ss, 0], [ss, cs, 0], [0, 0, 1.0]]).T + hp
    return Vn, R, bore_c


# ------------------------------------------------------------------ assembly and stop placement
import kinem1 as K


def world_links(lug_yaw, shade_mesh):
    """-> dict name -> (V, F) in the world rest pose (all joints at q = 0)."""
    base = base_body(lug_yaw); arm1 = arm1_body(); a2 = arm2_body()
    off = np.array([0, 0, ZE])
    arm2 = (np.asarray(a2[0]) + off, a2[1])
    Vs, _, _ = place_shade(shade_mesh[0])
    shade = (Vs + off, shade_mesh[1])
    return dict(base=base, arm1=arm1, arm2=arm2, shade=shade)


def make_assembly(links, base_lo=0.0, base_hi=np.radians(115), el_lo=0.0, el_hi=np.radians(135), hd_lo=np.radians(-30), hd_hi=np.radians(90)):
    asm = K.Assembly()
    for n in ('base', 'arm1', 'arm2', 'shade'): asm.add_body(n, links[n])
    asm.add_joint('j_base', 'base', 'arm1', 'revolute', origin=(0, 0, 0), axis=(0, 0, 1), lo=base_lo, hi=base_hi)
    asm.add_joint('j_elbow', 'arm1', 'arm2', 'revolute', origin=(0, 0, ZE), axis=(0, 1, 0), lo=el_lo, hi=el_hi)
    hp = head_point_local() + np.array([0, 0, ZE])
    asm.add_joint('j_head', 'arm2', 'shade', 'revolute', origin=hp, axis=(0, 1, 0), lo=hd_lo, hi=hd_hi)
    return asm
