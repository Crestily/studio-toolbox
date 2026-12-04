"""Does sweep_field already express a one-sided section? The judgement main asked for, measured.

core41.sweep_field(..., shape=(m,2)) takes a closed outline in unit section coordinates and scales it by (w, h) at
every u; core41.section_polygon(radius_fn, m) builds that outline from a radius as a function of angle. So the
angular radius function main describes exists one layer down. This script measures what it buys and what skin1's
Bone can reach.
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, 'core')]
import core41 as C          # noqa: E402
import skin1 as S           # noqa: E402


def sec_super(u, w=0.100, h=0.070, n=1.83):
    return (w, h, n)


def radius_keel(theta, base=1.0, amp=0.30, sig=0.55):
    """A bump at the bottom (theta = pi on the +B/-B axis) - the keel - and a plain ellipse everywhere else."""
    return base + amp * np.exp(-((np.mod(theta - np.pi + np.pi, 2 * np.pi) - np.pi) / sig) ** 2)


def radius_edge(theta, base=1.0, amp=0.55, sig=0.22):
    """A sharp minimum at one angle - a cutting edge - and a round top: the beak's tomium."""
    d = np.mod(theta - 1.5 * np.pi + np.pi, 2 * np.pi) - np.pi
    return base * (1.0 - amp * np.exp(-(d / sig) ** 2))


def measure(outline, w, h, n=1.0):
    xy = outline * np.array([w, h])
    r = np.linalg.norm(xy, axis=1)
    area = 0.5 * abs(np.sum(xy[:, 0] * np.roll(xy[:, 1], -1) - xy[:, 1] * np.roll(xy[:, 0], -1)))
    return area, r


print('section vocabulary test, one station, w=0.100 h=0.070')
for name, shp in (('superellipse n=1.83 (what Bone can do)', None),
                  ('outline: keel bump at the bottom', C.section_polygon(lambda t: radius_keel(t), 96)),
                  ('outline: cutting edge at one angle', C.section_polygon(lambda t: radius_edge(t), 96))):
    if shp is None:
        th = np.linspace(0, 2 * np.pi, 96, endpoint=False)
        c, s = np.cos(th), np.sin(th)
        xy = np.stack([np.sign(c) * np.abs(c) ** (2 / 1.83) * 0.100, np.sign(s) * np.abs(s) ** (2 / 1.83) * 0.070], 1)
        r = np.linalg.norm(xy, axis=1)
        area = 0.5 * abs(np.sum(xy[:, 0] * np.roll(xy[:, 1], -1) - xy[:, 1] * np.roll(xy[:, 0], -1)))
    else:
        area, r = measure(shp, 0.100, 0.070)
    # r at the bottom of the section (+B is up: index 0 is +B, so bottom is pi) and at the top
    i_bot = int(np.argmin(np.abs(np.angle(np.exp(1j * (np.linspace(0, 2 * np.pi, 96, endpoint=False) - np.pi))))))
    print('  %-42s area %.5f m2   r bottom %.4f  r top %.4f  r max/r min %.2f'
          % (name, area, r[48], r[0], r.max() / max(r.min(), 1e-9)))

print('\nwhat the field itself does with each (sweep_field, h=0.003, one station at the middle):')
ctrl = [(0, 0, 0), (0.20, 0, 0)]
for name, shp in (('superellipse', None), ('keel outline', C.section_polygon(lambda t: radius_keel(t), 96))):
    f = C.sweep_field(ctrl, sec_super, ds=0.004, up=(0, 0, 1), cap='round', shape=shp)
    p = np.array([[0.10, 0.0, 0.0]])
    # distance below the axis (keel side is -B = -z here) and above it
    zs = np.linspace(-0.20, 0.20, 4001)
    P = np.stack([np.full_like(zs, 0.10), np.zeros_like(zs), zs], 1)
    d = f(P)
    inside = zs[d < 0]
    print('  %-16s solid z %.4f .. %.4f  depth %.4f  (keel side %.4f below, back side %.4f above)'
          % (name, inside.min(), inside.max(), inside.max() - inside.min(), -inside.min(), inside.max()))

print('\nwhat skin1.Bone can reach:')
try:
    b = S.Bone('x', ctrl, sec_super, shape=C.section_polygon(lambda t: radius_keel(t), 96))
    print('  Bone accepted shape=', b)
except TypeError as e:
    print('  Bone(shape=...) -> TypeError: %s' % e)
print('  Bone.build calls:  C.sweep_field(b.ctrl, b.section, ds=b.ds, up=b.up, cap=b.cap or self.cap)')
print('  sweep_field signature accepts: shape, roll, cap_depth, pieces, overlap - none are forwarded by Bone.')
