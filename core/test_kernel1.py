"""Pinned: the kernel's frame engine, its distribution and its curve-to-surface, against cases whose answers are known
before the code runs. A frame that twists less than another is an opinion; a frame that closes on a planar loop with
zero residual, and on a torus knot with the residual the solid angle predicts, is a measurement.

Every assertion here is deterministic and cheap. The long evidence - eight path classes, five metrics, three pictures -
is scripts/kernel_frames.py; this file pins the parts of it that must not drift.
"""
import sys
import os

import numpy as np

_CORE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(_CORE), _CORE]          # the repo root too: the field algebra lives in engine/
import kernel1 as K                                            # noqa: E402
import surf1                                                   # noqa: E402

ok = True


def chk(name, cond, note=''):
    global ok
    ok &= bool(cond)
    print(('PASS ' if cond else 'FAIL ') + name, note)


def s_curve(t):
    return np.array([t, 0.25 * np.sin(2 * np.pi * t), 0.12 * np.sin(4 * np.pi * t)])


def circle(t):
    a = 2 * np.pi * t
    return np.array([np.cos(a), np.sin(a), 0.0])


def knot(t):
    a = 2 * np.pi * t
    R, r, p, q = 1.0, 0.35, 2, 3
    return np.array([(R + r * np.cos(q * a)) * np.cos(p * a), (R + r * np.cos(q * a)) * np.sin(p * a), r * np.sin(q * a)])


def helix(t):
    a = 2 * np.pi * t
    return np.array([0.30 * np.cos(a), 0.30 * np.sin(a), 0.55 * t])


# 1. the frame is a frame
c = K.Curve(helix, dense=2400, name='helix')
f = c.frames(400)
o = K.orthonormality(f['T'], f['N'], f['B'])
chk('rmf frame is orthonormal to 1e-12', o['max_dot'] < 1e-12 and o['max_norm_err'] < 1e-12, str(o))

# 2. it IS the surface kernel's RMF, not a second one
a1 = c.frames(200)
a2 = surf1.frames(a1['P'])
a3 = surf1.frames(a1['P'], tangents=c.tangent(a1['u']))
chk('kernel rmf is surf1.frames on the same samples', np.array_equal(K.rmf(a1['P'])[1], a2[1]))
chk('a Curve frame is surf1.frames given the curve tangents', np.array_equal(a1['N'], a3[1]) and np.array_equal(a1['T'], a3[0]))
chk('the frame tangent IS the curve tangent, not a difference of samples', np.array_equal(a1['T'], K._unit(c.tangent(a1['u']))))

# 2b. the end tangents are the curve's, not one-sided chords of the samples. On the near-reversal path a chord at the
#     first and last sample was measured 20.13 deg off the true tangent and it did NOT improve with a finer reference,
#     because it was the frame's own input; with the curve's tangents the error is 0.117 deg and falls with sampling.
def _nr(t):
    a = np.pi * t
    return np.array([0.5 - 0.5 * np.cos(a), 0.02 * np.sin(2 * a), 0.0])


cn = K.Curve(_nr, dense=2400, name='near-reversal')
Tref = K.reference_tangents(cn, 400)
ec = K.frame_metrics(*[cn.frames(400, chord_tangents=True)[k] for k in ('P', 'T', 'N', 'B')], Tref)['tangent_alignment_ends']
ek = K.frame_metrics(*[cn.frames(400)[k] for k in ('P', 'T', 'N', 'B')], Tref)['tangent_alignment_ends']
chk('a chord end tangent is over 10 deg off (the defect this fixed)', ec > 10.0, '%.3f deg' % ec)
chk('the curve end tangent is under 0.5 deg off', ek < 0.5, '%.3f deg' % ek)
cn4 = K.Curve(_nr, dense=9600, name='near-reversal-4x')
ek4 = K.frame_metrics(*[cn4.frames(400)[k] for k in ('P', 'T', 'N', 'B')], K.reference_tangents(cn4, 400))['tangent_alignment_ends']
chk('the residual falls ~4x with 4x the sampling', 2.5 < ek / ek4 < 6.5, '%.4f -> %.4f' % (ek, ek4))

# 3. the double reflection keeps a planar loop's normal in the plane: on a circle the transported normal never leaves
#    the x-y plane, which a projection-based frame does not guarantee
cc = K.Curve(circle, dense=4000, closed=True, name='circle')
fc = cc.frames(400)
# THE RMF NORMAL ON A PLANAR LOOP IS THE PLANE'S OWN NORMAL, CONSTANT: minimal rotation means it does not turn at all.
# (An earlier version of this pin asserted the normal stays IN the plane, which is what a Frenet normal does, and it
#  failed at 1.00 - the pin was wrong, not the frame.)
chk('planar loop: transported normal is constant along it', float(np.abs(fc['N'] - fc['N'][0]).max()) < 1e-12,
    '%.2e' % float(np.abs(fc['N'] - fc['N'][0]).max()))

# 4. RMF does not roll where Frenet does, on the curve the earlier gate was written on
cs = K.Curve(s_curve, dense=2400, name='s')
mr = K.frame_metrics(*[cs.frames(400)['%s' % k] for k in ('P', 'T', 'N', 'B')])
mf = K.frame_metrics(*[cs.frames(400, kind='frenet')['%s' % k] for k in ('P', 'T', 'N', 'B')])
chk('s-curve: rmf accumulated roll under 0.5 deg', abs(mr['accumulated_roll']) < 0.5, '%.4f' % mr['accumulated_roll'])
chk('s-curve: frenet accumulated roll over 90 deg', abs(mf['accumulated_roll']) > 90, '%.2f' % mf['accumulated_roll'])
chk('s-curve: frenet has a step over 90 deg, rmf has none', mf['n_roll_over_90'] >= 1 and mr['n_roll_over_90'] == 0,
    'frenet %d, rmf %d' % (mf['n_roll_over_90'], mr['n_roll_over_90']))

# 5. closure on a planar loop is zero and is NOT evidence of anything on a 3D loop
cl = K.closure(fc['T'], fc['N'], fc['B'])
chk('planar loop closes with zero residual', abs(cl['residual_deg']) < 1e-6, '%.2e' % cl['residual_deg'])
ck = K.Curve(knot, dense=9000, closed=True, name='knot')
fk = ck.frames(900)
clk = K.closure(fk['T'], fk['N'], fk['B'])
chk('torus knot closes NON-zero (geometry, not error)', abs(clk['closure_deg']) > 30, '%.3f deg' % clk['closure_deg'])
chk('torus knot residual against the solid angle under 0.5 deg', abs(clk['residual_deg']) < 0.5,
    'closure %.3f, expected %.3f, residual %.3f' % (clk['closure_deg'], clk['expected_mod360_deg'], clk['residual_deg']))

# 6. the degenerate fallbacks fire, are counted, and leave the frame orthonormal
dup = np.array([[0.0, 0, 0], [0.1, 0, 0], [0.1, 0, 0], [0.2, 0, 0]], float)                 # a point repeated mid-path
d = {}
Td, Nd, Bd = surf1.frames(dup, diag=d)
chk('a repeated point fires the zero-step fallback', d['n_zero_step'] >= 1, str(d))
chk('the frame survives a repeated point orthonormally', K.orthonormality(Td, Nd, Bd)['max_dot'] < 1e-12)
upz = np.array([[0.0, 0, 0], [0.0, 0, 1], [0.0, 0, 2]])                                     # starts along +z with up +z
Tz, Nz, Bz = surf1.frames(upz, up=(0, 0, 1))
chk('a start tangent parallel to up is handled by the 0.95 rule, orthonormally', K.orthonormality(Tz, Nz, Bz)['max_dot'] < 1e-12)
try:
    surf1.frames(np.zeros((3, 3)), diag={})
    chk('a path with no extent is refused, not returned as nan', False)
except ValueError:
    chk('a path with no extent is refused, not returned as nan', True)
back = np.array([[0.0, 0, 0], [1.0, 0, 0], [2.0, 0, 0], [2.0, 0, 0.0002], [1.0, 0, 0.0002], [0.0, 0, 0.0002]], float)
d3 = {}
Tb, Nb, Bb = surf1.frames(back, diag=d3)
chk('a cusp fires the reversal fallback', d3['n_reversal'] >= 1, str(d3))
chk('the frame survives a cusp orthonormally', K.orthonormality(Tb, Nb, Bb)['max_dot'] < 1e-12)

# 7. distribution: count, spacing, a field, and the refusals
line = K.Curve(lambda t: np.array([t, 0.0, 0.0]), dense=400, name='line')
ax = line.axis(2048)
d = K.distribute(ax, count=5)
chk('uniform count 5 on a 1 m line gives 0.25 m spacing', np.allclose(d['spacing_m'], 0.25, atol=1e-6),
    str(np.round(d['spacing_m'], 6)))
d = K.distribute(ax, spacing=0.2)
chk('uniform spacing 0.2 m gives 6 points', len(d['ts']) == 6, str(len(d['ts'])))
narrow = lambda P: np.where(P[:, 0] > 0.5, 2.0, 1.0)             # twice the density on the far half
d = K.distribute(ax, density=narrow, count=9)
chk('a denser half gets more points', int((d['s'] > 0.5).sum()) > int((d['s'] < 0.5).sum()), str(np.round(d['s'], 3)))
try:
    K.distribute(ax, count=4, spacing=0.1)
    chk('count and spacing together are refused', False)
except ValueError:
    chk('count and spacing together are refused', True)
try:
    K.distribute(ax, density=lambda P: -np.ones(len(P)), count=3)
    chk('a negative density is refused', False)
except ValueError:
    chk('a negative density is refused', True)

# 8. domains: a curve is parameterised by arclength, a surface's normal is perpendicular to both its partials
cs2 = K.Curve(lambda t: np.array([2.0 * t, 0.0, 0.0]), dense=200, name='2m')
chk('curve at u = 0.5 is half the length along it', abs(float(cs2.at(np.array([0.5]))[0, 0]) - 1.0) < 1e-9)
surf = K.Surface(lambda u, v: np.array([u, v, 0.1 * np.sin(3 * u) * np.cos(2 * v)]), nu=24, nv=24, name='s')
O, T, N, B = surf.frame_at(0.4, 0.7)
chk('surface frame is orthonormal', abs(T @ N) < 1e-9 and abs(T @ B) < 1e-9 and abs(N @ B) < 1e-9)

# 9. curve to surface: the area of a constant band is exact, and a closed section makes a closed solid
band = K.curve_to_surface(line, K.section_band(0.30), n=80, closed_section=False, name='band')
chk('band area = length x width', abs(band.area(80, 8) - 0.30) < 1e-6, '%.8f' % band.area(80, 8))
tube = K.curve_to_surface(line, K.section_rect(0.20, 0.05), n=80, name='tube')
Vt, Ft = tube.mesh(nu=20, nv=16)
Et = None
import formcheck1 as FC                                        # noqa: E402
Tt = FC.edge_table(FC._tri(Ft) if hasattr(FC, '_tri') else Ft)
chk('a closed section meshes to a closed solid', int((Tt['cnt'] == 1).sum()) == 0, 'boundary %d' % int((Tt['cnt'] == 1).sum()))

# 9b. THE ORIENTATION LADDER, in this order because this is the order that can SEE the fault: directed-edge winding,
#     then signed volume, then chi. An inverted solid is closed, manifold and chi +2, so chi is a property of
#     connectivity and cannot be the check that sees orientation. Adopted from core/sweep1.py, where a taper passed
#     every topology test at HALF its analytic volume because the apex fan was wound against the sides.
from collections import Counter                                  # noqa: E402
_de = Counter()
for _a, _b, _c in np.asarray(Ft, int):
    for _e in ((_a, _b), (_b, _c), (_c, _a)):
        _de[_e] += 1
chk('every directed edge appears exactly once (consistent winding)',
    all(n == 1 for n in _de.values()) and all((b, a) in _de for a, b in _de),
    '%d directed edges, %d repeated, %d unpaired' % (len(_de), sum(1 for n in _de.values() if n > 1),
                                                     sum(1 for a, b in _de if (b, a) not in _de)))
_Vt = np.asarray(Vt, float)
_vol = float((_Vt[np.asarray(Ft, int)[:, 0]] * np.cross(_Vt[np.asarray(Ft, int)[:, 1]],
                                                        _Vt[np.asarray(Ft, int)[:, 2]])).sum() / 6.0)
_an = 0.20 * 0.05 * line.length                              # the section is a rectangle carried along a straight line
chk('signed volume is POSITIVE, not merely close', _vol > 0, '%.8f m3' % _vol)
chk('signed volume within 2 per cent of the analytic solid', abs(_vol - _an) / _an < 0.02,
    '%.8f vs %.8f (%.2f %%)' % (_vol, _an, 100 * abs(_vol - _an) / _an))
_V = len(np.unique(np.asarray(Ft, int)))
_E = len(_de) // 2
_chi = _V - _E + len(Ft)
chk('chi of the closed solid is 2', _chi == 2, 'V %d - E %d + F %d = %d' % (_V, _E, len(Ft), _chi))

# 9c. THE LADDER'S OWN NEGATIVE CONTROLS. A check that has never been observed to fail is a sentence, not a check.
#     LAW, and it is not a kernel detail: a wholly inverted solid is closed, manifold, chi +2, and every directed edge
#     appears exactly once. Closure and topology pass it; only the volume SIGN catches it. So closure plus chi is not an
#     orientation test and never was, and any lane treating a clean closure audit as "the solid is right" is reading
#     half a check. That is why the ladder is winding, then signed volume, then chi, in that order.
#     Both breaks below are passed by a closure-plus-chi pin, which is the pin this test had this morning:
#       A. invert every face consistently: still closed, still manifold, chi still 2, every directed edge still once.
#          Only the SIGN of the enclosed volume sees it.
#       B. flip one face: the winding check sees a repeated and an unpaired directed edge, and chi moves to 4.
def _ladder(V, F):
    from collections import Counter as _C
    V = np.asarray(V, float); F = np.asarray(F, int)
    _d = _C()
    for _a, _b, _c in F:
        for _e in ((_a, _b), (_b, _c), (_c, _a)):
            _d[_e] += 1
    _rep = sum(1 for n in _d.values() if n > 1)
    _unp = sum(1 for a, b in _d if (b, a) not in _d)
    _v = float((V[F[:, 0]] * np.cross(V[F[:, 1]], V[F[:, 2]])).sum() / 6.0)
    _ch = len(np.unique(F)) - len(_d) // 2 + len(F)
    return dict(winding=(_rep == 0 and _unp == 0), rep=_rep, unp=_unp, vol=_v, chi=_ch)


_Fa = np.asarray(Ft, int)
_ok = _ladder(_Vt, _Fa)
_inv = _ladder(_Vt, _Fa[:, [0, 2, 1]])
_one = _Fa.copy(); _one[7] = _one[7][[0, 2, 1]]
_bad = _ladder(_Vt, _one)
chk('a wholly inverted solid PASSES the winding check and chi (so neither can be the orientation test)',
    _inv['winding'] and _inv['chi'] == 2, 'winding %s chi %d' % (_inv['winding'], _inv['chi']))
chk('the volume SIGN catches the wholly inverted solid', _inv['vol'] < 0 and _ok['vol'] > 0,
    'inverted %+.8f vs built %+.8f' % (_inv['vol'], _ok['vol']))
chk('the winding check catches one flipped face', (not _bad['winding']) and _bad['rep'] > 0 and _bad['unp'] > 0,
    'repeated %d, unpaired %d' % (_bad['rep'], _bad['unp']))
chk('chi also moves when one face is flipped', _bad['chi'] != 2, 'chi %d' % _bad['chi'])

try:
    band.mesh(nu=8, nv=4, caps='both')
    chk('caps on an open section are refused', False)
except ValueError:
    chk('caps on an open section are refused', True)

# 10. the field roles are named and checked
fs = K.FieldSet({'density': {'type': 'const', 'value': 3.0}})
chk('a constant field reports its own range', fs.resolved('density', np.zeros((4, 3)))[1][1] == '3..3',
    str(fs.resolved('density', np.zeros((4, 3)))))
try:
    fs('thickness', np.zeros((2, 3)))
    chk('a role outside the seven is refused', False)
except ValueError:
    chk('a role outside the seven is refused', True)

# 11. NO OBJECT IS NAMED IN THE KERNEL. This is the rule the whole engine exists for, so it is pinned as a string test:
#     a function called CreateEagleTail cannot be written without the word, and the word is not in this file.
# The check is over IDENTIFIERS, not prose: the module's docstrings say what it does not contain, and a word in a
# sentence is not a tool. What must not exist is a function or class called after a body.
import ast                                                     # noqa: E402
_tree = ast.parse(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kernel1.py')).read())
_names = [n.name for n in ast.walk(_tree) if isinstance(n, (ast.FunctionDef, ast.ClassDef))]
_names += [n.id for n in ast.walk(_tree) if isinstance(n, ast.Name)]
_names += [n.attr for n in ast.walk(_tree) if isinstance(n, ast.Attribute)]
bad = sorted({w for w in ('eagle', 'feather', 'rectrix', 'arch', 'horse', 'beak', 'tree', 'flower', 'tail')
              for n in _names if w in n.lower()})
chk('no identifier in kernel1.py names an object', not bad, str(bad))
chk('the public API is the general operations', all(hasattr(K, n) for n in
    ('Curve', 'Surface', 'Volume', 'Points', 'curve_to_surface', 'distribute', 'ribbon', 'sweep_profile',
     'frame_metrics', 'closure', 'FieldSet', 'param_table')))



# 9d. MODULE 3, THE ENDPOINT. The kernel's own section-carrying paths REFUSE a collapse and name the replacement, and
#     tube() builds the same taper as ONE vertex met by a fan with no zero-area faces. These are the two numbers that
#     decided module 3 (48 zero-area faces and 24 coincident vertices against 0 and one apex), asserted rather than
#     remembered.
def _zero_area(V, F):
    V = np.asarray(V, float)
    F = np.asarray(F, int)
    a = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1) / 2.0
    return int((a < 1e-12).sum())


_tp = np.array([[0, 0, 0.1 * i] for i in range(5)], float)
_tn = np.tile([1.0, 0, 0], (5, 1))
_tb = np.tile([0.0, 1, 0], (5, 1))
_ts = np.linspace(0, 2 * np.pi, 24, endpoint=False)
_tsec = np.c_[np.cos(_ts), np.sin(_ts)]
_raised = None
try:
    K.sweep_profile(_tp, _tn, _tb, _tsec, scale=np.array([1.0, 1.0, 1.0, 0.5, 0.0]))
except ValueError as e:
    _raised = str(e)
chk('sweep_profile refuses a terminal zero scale and names tube()', _raised is not None and 'tube()' in _raised,
    (_raised or 'no refusal')[:100])
chk('the refusal quotes the measured cost, not a style rule', _raised is not None and '48' in _raised and '24' in _raised,
    (_raised or 'no refusal')[:100])

_axis = K.Curve(lambda t: np.array([0.0, 0.0, 0.5 * t]), dense=200, name='axis')
_v, _f = K.tube(_axis, radius=lambda i, s: 0.05 * (1.0 - s), stations=5)
chk('tube() tapers to a point with NO zero-area faces', _zero_area(_v, _f) == 0, '%d zero-area faces' % _zero_area(_v, _f))
_tip = np.asarray(_v, float)[-1]
chk('tube() ends in ONE vertex, not a collapsed ring', int((np.linalg.norm(np.asarray(_v, float) - _tip, axis=1) < 1e-12).sum()) == 1,
    'vertices at the tip point: %d' % int((np.linalg.norm(np.asarray(_v, float) - _tip, axis=1) < 1e-12).sum()))

_cs = K.curve_to_surface(_axis, lambda u, v: (1.0 - u) * 0.05 * np.array([np.cos(2 * np.pi * v), np.sin(2 * np.pi * v)]), n=8)
_msg = None
try:
    _cs.mesh(nu=8, nv=24)
except ValueError as e:
    _msg = str(e)
chk('curve_to_surface refuses a section that collapses to a point', _msg is not None and 'tube()' in _msg,
    (_msg or 'no refusal')[:100])
print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)