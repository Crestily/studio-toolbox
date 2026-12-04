"""First test of keyed cross-section authoring: blending two outlines whose features sit at different angles.
Outline = radius per angle as Fourier modes r(t) = a0 + sum_k c_k cos(k t - p_k). Two keys: a round body with a keel (a narrow bump,
modes 1..6 in phase at angle 0) at one end, and the same body with the keel rolled by ROLL degrees at the other.
A: blend radius per angle (what a polygon or r(theta) interpolation does).  B: blend mode amplitude linearly, phase along the shorter arc.
C: the roll is a separate number on each key (shape modes in the key's own frame, roll blended as an angle).
Reported: section area and keel height (r at the keel peak minus the body mean) along the blend, against the ideal (constant area, keel
height constant, keel angle moving linearly). Run: python3 scripts/blend_roll_test.py"""
import numpy as np
K = 6
th = np.linspace(0, 2 * np.pi, 2048, endpoint=False)

def modes(roll_deg, keel=0.25, width=0.35):
    """modes of a unit circle plus a gaussian keel at angle roll."""
    c = np.exp(-0.5 * ((((th - np.radians(roll_deg) + np.pi) % (2 * np.pi)) - np.pi) / width) ** 2)
    r = 1.0 + keel * c
    F = np.fft.rfft(r) / len(th)
    a = np.abs(F[:K + 1]) * np.r_[1, 2 * np.ones(K)]
    p = -np.angle(F[:K + 1])           # r = a0 + sum a_k cos(k t - p_k)
    return a, p

def radius(a, p):
    r = a[0] * np.ones_like(th)
    for k in range(1, K + 1):
        r = r + a[k] * np.cos(k * th - p[k])
    return r

def area(r): return 0.5 * np.sum(r ** 2) * (th[1] - th[0])

def blend_radius(A, B, t): return (1 - t) * radius(*A) + t * radius(*B)

def blend_modes(A, B, t):
    a = (1 - t) * A[0] + t * B[0]
    dp = (B[1] - A[1] + np.pi) % (2 * np.pi) - np.pi          # shorter arc per mode
    # all modes must turn by the same ANGLE, so phase for mode k moves k times as far: use the keel angle as the reference
    return a, A[1] + t * dp

def keel_stats(r):
    j = int(np.argmax(r)); return r.max() - np.median(r), np.degrees(th[j])

def blend_keys_with_roll(base, roll_a, roll_b, t):
    """C: the key carries its own roll. Shape modes are blended in the key's own frame, the roll is blended as an angle, then every mode k is
    turned by k x roll. Same shape in both keys -> the shape cannot change, the keel only travels."""
    ang = np.radians((1 - t) * roll_a + t * roll_b)
    a, p = base
    return a, p + np.arange(K + 1) * ang

for roll in (30, 90, 180):
    A, B = modes(0), modes(roll)
    print('\nroll %d deg between keys; ideal: area %.4f constant, keel height %.3f constant, keel angle 0 -> %d' % (roll, area(radius(*A)), keel_stats(radius(*A))[0], roll))
    print('   t     A:area  A:keel  A:angle   B:area  B:keel  B:angle   C:area  C:keel  C:angle')
    for t in (0, 0.25, 0.5, 0.75, 1.0):
        ra, rb = blend_radius(A, B, t), blend_modes(A, B, t)
        ka, kb = keel_stats(ra), keel_stats(radius(*rb))
        rc = blend_keys_with_roll(modes(0), 0, roll, t); kc = keel_stats(radius(*rc))
        print('  %.2f  %.4f  %.3f  %6.1f   %.4f  %.3f  %6.1f   %.4f  %.3f  %6.1f' % (t, area(ra), ka[0], ka[1], area(radius(*rb)), kb[0], kb[1], area(radius(*rc)), kc[0], kc[1]))
