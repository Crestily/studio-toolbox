# One-off: write the figure as data (rigs/naruto_scene.json) from the numbers the authoring file computes.
import sys, json, os
sys.path.insert(0, 'scenes'); sys.path.insert(0, 'core'); sys.path.insert(0, 'subjects')
import numpy as np
import naruto4 as N
L = N.L
def J(x):
    if isinstance(x, dict): return {k: J(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)): return [J(v) for v in x]
    if isinstance(x, np.ndarray): return J(x.tolist())
    if isinstance(x, (np.floating, np.integer)): return x.item()
    return x
nd = {}
def add(i, **k): nd[i] = J(k); return i
add('torso_sw', op='sweep', stations=N._torso(), bound=[[0, 0, 1.07], 0.34])
add('torso', op='sculpt', **{'in': 'torso_sw'}, ops=N.TORSO_OPS)
add('neck', op='sweep', stations=N._neck(), bound=[[0, 0, 1.40], 0.12])
parts = ['torso', 'neck']
for sy, s in ((1, 'L'), (-1, 'R')):
    add('arm' + s, op='sweep', stations=N._arm(sy), dome=[1.0, 0.0], bound=[[0.01, 0.15 * sy, 1.06], 0.31])
    add('leg' + s, op='sweep', stations=N._leg(sy), bound=[[0.0, 0.10 * sy, 0.45], 0.46])
# body blends use different k per part: chain them as blends of two inputs
add('b1', op='blend', **{'in': ['torso', 'neck']}, k=0.028)
add('b2', op='blend', **{'in': ['b1', 'armL']}, k=0.020)
add('b3', op='blend', **{'in': ['b2', 'armR']}, k=0.020)
add('b4', op='blend', **{'in': ['b3', 'legL']}, k=0.026)
add('body', op='blend', **{'in': ['b4', 'legR']}, k=0.026, bound=[[0, 0, 0.86], 0.92])
# head
add('skull', op='sweep', stations=N._head_stations())
import os
if os.environ.get('NOFACET'): _sk = 'skull'
else:
    _D = [((1, 0, 0.6), .008), ((1, 0, 0.1), .005), ((0.7, 1, -0.3), .012), ((0.7, -1, -0.3), .012), ((0.2, 1, 0.25), .008), ((0.2, -1, 0.25), .008),
          ((0.3, 1, -0.8), .016), ((0.3, -1, -0.8), .016), ((0.6, 1, -1.0), .014), ((0.6, -1, -1.0), .014), ((1, 0, -0.7), .012), ((0.5, 0, 1), .008), ((0, 1, 0.9), .008), ((0, -1, 0.9), .008), ((-1, 0, 0.3), .008), ((-0.6, 0.8, 0.3), .008), ((-0.6, -0.8, 0.3), .008)]
    add('skull_f', op='facets', **{'in': 'skull'}, center=[0.0, 0.0, 1.56], dirs=[list(d) for d, _ in _D], depths=[x for _, x in _D], k=0.012)
    _sk = 'skull_f'
add('head_skin', op='sculpt', **{'in': _sk}, ops=N.HEAD_OPS)
add('neck2', op='sweep', stations=N._neck())
add('head', op='blend', **{'in': ['head_skin', 'neck2']}, k=0.022, bound=[[0, 0, 1.56], 0.18])
# eyes
eyes = []
for sy in (1, -1):
    c = (N.HX['eye'] - 0.006, sy * N.FP['eye'][0][1], N.FP['eye'][0][2]); fx = c[0] + 0.010
    e = add('eye%d' % sy, op='ellipsoid', at=c, radii=(0.011, 0.019, 0.015))
    e2 = add('eyeI%d' % sy, op='cavity', **{'in': e}, at=(fx - 0.0015, c[1], c[2]), size=(0.0064, 0.0064), depth=0.0016, rim=0.0016)
    eyes.append(add('eyeP%d' % sy, op='cavity', **{'in': e2}, at=(fx - 0.0025, c[1], c[2]), size=(0.0028, 0.0028), depth=0.0022))
add('eyes', op='union', **{'in': eyes}, bound=[[0, 0, 1.57], 0.16])
# hair
add('hair_cap', op='shell_region', **{'in': 'skull'}, offset=0.020, x_min=0.008, z_max=1.634)
add('hair', op='strands', **{'in': 'hair_cap'}, strands=N._HAIR, k=0.012, bound=[[0, 0, 1.60], 0.26])
# jacket
st = N._jst()
z0, cx0, cy0, hu0, hv0, pw0 = st[0][3], st[0][1], st[0][2], st[0][4], st[0][5], st[0][7]
roll = [(0, cx0, cy0, z0 - 0.018, hu0 - 0.024, hv0 - 0.024, 0, pw0), (1, cx0, cy0, z0 - 0.010, hu0 - 0.010, hv0 - 0.010, 0, pw0)]
st = roll + [(i + 2, cx, cy, z, hu, hv, 0, pw) for (i, cx, cy, z, hu, hv, _, pw) in st]
add('jk_sw', op='sweep', stations=st, dome=[0.0, 0.0])
add('jk0', op='sculpt', **{'in': 'jk_sw'}, ops=N._JACKET_OPS())
prev = 'jk0'
for sy, s in ((1, 'L'), (-1, 'R')):
    ch = N._arm_chain(sy)
    a = [x for x in N._arm(sy, 0.034) if x[3] >= ch[2][2] + 0.008]
    a = N.bump_sections(a, [(ch[2][2], -0.014, -0.014, 0.085)])
    add('sl' + s, op='sweep', stations=a, dome=[1.0, 1.0])
    add('jb' + s, op='blend', **{'in': [prev, 'sl' + s]}, k=0.004)
    add('jf' + s, op='folds', **{'in': 'jb' + s}, at=ch[1], axis=(0, 0, 1), spacing=0.026, amp=0.006, radius=0.09, side=(0.8, 0.0, -0.3))
    prev = 'jf' + s
cst = N.offset_sections([(0, -0.002, 0.0, L['neck'][2] - 0.040, 0.082, 0.078, 0, 2.3), (1, -0.002, 0.0, L['neck'][2] + 0.006, 0.079, 0.075, 0, 2.3), (2, 0.000, 0.0, L['neck'][2] + 0.020, 0.074, 0.070, 0, 2.3)], N.SWAY)
add('collar', op='sweep', stations=N.bump_sections(cst, [(L['neck'][2] + 0.018, 0.010, 0.009, 0.010)]))
add('jacket', op='blend', **{'in': [prev, 'collar']}, k=0.014, bound=[[0, 0, 1.12], 0.42])
# separate layers (no blend): torso jacket, sleeves, collar are their own nodes
for sy, s_ in ((1, 'L'), (-1, 'R')):
    ch = N._arm_chain(sy)
    add('sleeve' + s_, op='folds', **{'in': 'sl' + s_}, at=ch[1], axis=(0, 0, 1), spacing=0.026, amp=0.006, radius=0.09, side=(0.8, 0.0, -0.3))
nd['collar_p'] = dict(nd['collar'], bound=[[0, 0, 1.40], 0.16])
nd['jacket_t'] = dict(nd['jk0'], bound=[[0, 0, 1.12], 0.42])
# pants
add('pt_sw', op='sweep', stations=N.grow_sections(N._torso(zmin=L['hip'][2] - 0.062, zmax=L['hip'][2] + 0.100, sway=False), 0.040), dome=[0.0, 0.0])
prev = 'pt_sw'
for sy, s in ((1, 'L'), (-1, 'R')):
    ch = N._leg_chain(sy); kz = ch[1][2]; az = L['ankle_joint'][2]
    lg = [x for x in N._leg(sy) if x[3] >= az + 0.050]
    lg = N.bump_sections(N.grow_sections(lg, 0.034), [(kz, -0.010, -0.008, 0.040), (kz - 0.115, 0.010, 0.008, 0.055), (az + 0.060, -0.026, -0.026, 0.060)])
    add('pl' + s, op='sweep', stations=lg, dome=[1.0, 0.0])
    add('pb' + s, op='blend', **{'in': [prev, 'pl' + s]}, k=0.008)
    add('pk' + s, op='folds', **{'in': 'pb' + s}, at=ch[1], axis=(0, 0, 1), spacing=0.030, amp=0.007, radius=0.10, side=(1.0, 0.0, 0.0))
    add('pa' + s, op='folds', **{'in': 'pk' + s}, at=(ch[2][0], ch[2][1], az + 0.075), axis=(0, 0, 1), spacing=0.024, amp=0.006, radius=0.07)
    prev = 'pa' + s
nd['pants'] = dict(nd[prev], bound=[[0, 0, 0.52], 0.52])
for sy, s_ in ((1, 'L'), (-1, 'R')):
    ch = N._leg_chain(sy); az = L['ankle_joint'][2]
    k_ = add('plk' + s_, op='folds', **{'in': 'pl' + s_}, at=ch[1], axis=(0, 0, 1), spacing=0.030, amp=0.007, radius=0.10, side=(1.0, 0.0, 0.0))
    add('pleg' + s_, op='folds', **{'in': k_}, at=(ch[2][0], ch[2][1], az + 0.075), axis=(0, 0, 1), spacing=0.024, amp=0.006, radius=0.07)
nd['pants_t'] = dict(nd['pt_sw'], bound=[[0, 0, 0.80], 0.30])
# sandals
import inspect
fs = []
for sy in (1, -1):
    a = N._p(L['ankle_joint'], sy); ax, ay, az = a; dx = N._leg_chain(sy)[2] - a
    bl = [((ax - 0.062, ay, az - 0.042), (0.056, 0.042, 0.050)), ((ax + 0.020, ay, az - 0.040), (0.082, 0.046, 0.042)),
          ((ax + 0.112, ay, az - 0.052), (0.070, 0.049, 0.032)), ((ax, ay, az - 0.018), (0.042, 0.040, 0.048)),
          ((ax + 0.034, ay, 0.014), (0.150, 0.052, 0.014)), ((ax + 0.176, ay - sy * 0.026, az - 0.060), (0.026, 0.018, 0.020)),
          ((ax + 0.170, ay - sy * 0.001, az - 0.062), (0.022, 0.016, 0.017)), ((ax + 0.160, ay + sy * 0.021, az - 0.064), (0.019, 0.015, 0.015)),
          ((ax + 0.148, ay + sy * 0.040, az - 0.066), (0.016, 0.013, 0.013))]
    b = add('foot_b%d' % sy, op='blob_cluster', blobs=bl, k=0.016, cut=((0, 0, 0.003), (0, 0, -1)))
    fs.append(add('foot%d' % sy, op='place', **{'in': b}, src=a, dst=a + dx, axis='y', deg=0.0))
add('sandals', op='union', **{'in': fs}, bound=[[0, 0, 0.10], 0.30])

# band, plate
import naruto3 as N3
zb = N.FP['brow'][2] + 0.032
add('band', op='shell_slab', **{'in': 'skull'}, offset=0.004, thick=0.004, z=zb, z_half=0.014, bound=[[0, 0, 1.60], 0.18])
add('plate_s', op='shell_window', **{'in': 'skull'}, offset=0.013, centre=(0.0, zb), half=(L['head_w'] * 0.30, 0.023), exp=4.0, scale=0.028)
add('plate', op='cavity', **{'in': 'plate_s'}, at=(N.HX['eye'] + 0.020, 0.0, zb), size=(0.018, 0.009), depth=0.004, rim=0.004, bound=[[0, 0, 1.60], 0.16])
# hands
u = L['hu']; hs = []
for sy in (1, -1):
    w = L['wrist'] * np.array([1.0, sy, 1.0]); px, py, pz = w[0], w[1] + sy * N.ARM_OUT, w[2]
    parts = []
    parts.append(add('palm%d' % sy, op='loft_sections', axis='z', power=2.6, cap=0.020 * u, sections=[
        (pz + 0.030 * u, px, py, 0.080 * u, 0.096 * u), (pz - 0.10 * u, px + 0.008 * u, py, 0.098 * u, 0.150 * u),
        (pz - 0.24 * u, px + 0.010 * u, py, 0.090 * u, 0.152 * u)]))
    parts.append(add('thumb%d' % sy, op='jointed_chain', pts=[(px + 0.010 * u, py - sy * 0.110 * u, pz - 0.06 * u),
        (px + 0.070 * u, py - sy * 0.150 * u, pz - 0.14 * u), (px + 0.085 * u, py - sy * 0.160 * u, pz - 0.24 * u)],
        radii=[0.040 * u, 0.034 * u, 0.027 * u], crease=0.004 * u, crease_w=0.016 * u))
    for fi, fy in enumerate((-0.090, -0.030, 0.030, 0.090)):
        y0 = py + sy * fy * u
        parts.append(add('fing%d_%d' % (sy, fi), op='jointed_chain', pts=[(px + 0.008 * u, y0, pz - 0.22 * u), (px + 0.030 * u, y0, pz - 0.36 * u),
            (px + 0.044 * u, y0, pz - 0.45 * u), (px + 0.048 * u, y0, pz - 0.52 * u)],
            radii=[0.040 * u, 0.037 * u, 0.033 * u, 0.027 * u], crease=0.004 * u, crease_w=0.016 * u))
    hb = add('handb%d' % sy, op='blend_all', **{'in': parts}, k=0.008 * u)
    w0 = w + np.array([0.0, sy * N.ARM_OUT, 0.0]); w1 = N._arm_chain(sy)[2] + np.array([0.0, sy * N.ARM_OUT, 0.0])
    hs.append(add('hand%d' % sy, op='place', **{'in': hb}, src=w0, dst=w1, axis='y', deg=N.ELBOW_DEG))
add('hands', op='union', **{'in': hs}, bound=[[0, 0, 0.78], 0.32])
nd['hair_mass'] = dict(nd['hair_cap'], bound=[[0, 0, 1.60], 0.26], margin=0.03)
# fine detail: eyelids as thin rounded shells; hand without fingers (fingers come from the strand core)
lids = []
for sy in (1, -1):
    c = (N.HX['eye'] - 0.006, sy * N.FP['eye'][0][1], N.FP['eye'][0][2])
    ball = add('lidball%d' % sy, op='ellipsoid', at=c, radii=(0.0126, 0.0206, 0.0166))
    sh = add('lidsh%d' % sy, op='thin_shell', **{'in': ball}, offset=0.0, thickness=0.0012)
    u_ = add('lidU%d' % sy, op='round_cut', **{'in': sh}, normal=(0, 0, -1), offset=-(c[2] + 0.0035), r=0.0004)
    l_ = add('lidL%d' % sy, op='round_cut', **{'in': sh}, normal=(0, 0, 1), offset=(c[2] - 0.0075), r=0.0004)
    lids += [u_, l_]
add('lids', op='union', **{'in': lids}, bound=[[0, 0, 1.57], 0.16], margin=0.03)
hb = []
for sy in (1, -1):
    pass
add('hands_base', op='union', **{'in': [add('hbase%d' % sy, op='place', **{'in': add('hbb%d' % sy, op='blend_all', **{'in': ['palm%d' % sy, 'thumb%d' % sy]}, k=0.008 * u), 'bound': None} if False else {'in': nd['handb%d' % sy]['in'][:2] and add('hbb%d' % sy, op='blend_all', **{'in': ['palm%d' % sy, 'thumb%d' % sy]}, k=0.008 * u)}, src=nd['hand%d' % sy]['src'], dst=nd['hand%d' % sy]['dst'], axis='y', deg=N.ELBOW_DEG) for sy in (1, -1)]}, bound=[[0, 0, 0.78], 0.32], margin=0.03)
# hand from the tube controls: fingers are limb nodes (taper, knuckle bulges, joint creases), joined to the palm with one k per finger
hl = []
for sy in (1, -1):
    w = L['wrist'] * np.array([1.0, sy, 1.0]); px, py, pz = w[0], w[1] + sy * N.ARM_OUT, w[2]
    lens = (0.95, 1.0, 1.04, 0.80); fl = []
    for fi, fy in enumerate((-0.090, -0.030, 0.030, 0.090)):
        y0 = py + sy * fy * u; k = lens[fi if sy == 1 else 3 - fi]
        path = [(px + 0.006 * u, y0, pz - 0.20 * u), (px + 0.030 * u, y0, pz - (0.36 * k) * u), (px + 0.050 * u, y0, pz - (0.45 * k) * u), (px + 0.062 * u, y0, pz - (0.56 * k) * u)]
        jt = [0.40, 0.70]
        bl = [(0.0, 0.10, 0.07)] + [(t0 + d, 0.07, 0.05) for t0 in jt for d in (-0.07, 0.07)] + [(t0, -0.13, 0.025) for t0 in jt]
        fl.append(add('limbf%d_%d' % (sy, fi), op='limb', path=path, r_root=0.040 * u, r_end=0.027 * u, bulges=bl, ratio=0.92, n=28, round_end=0.12))
    ph = add('palm2_%d' % sy, op='blend_all', **{'in': ['palm%d' % sy, 'thumb%d' % sy]}, k=0.008 * u)
    hb2 = add('handc%d' % sy, op='blend_chain', **{'in': [ph] + fl}, ks=[0.012 * u, 0.012 * u, 0.012 * u, 0.012 * u])
    hl.append(add('handp%d' % sy, op='place', **{'in': hb2}, src=nd['hand%d' % sy]['src'], dst=nd['hand%d' % sy]['dst'], axis='y', deg=N.ELBOW_DEG))
add('hands_limb', op='union', **{'in': hl}, bound=[[0, 0, 0.78], 0.32], margin=0.03)
_ALL = ['body', 'hands', 'head', 'hair_mass', 'band', 'plate', 'eyes', 'jacket', 'pants', 'sandals']
_SEP = ['body', 'hands', 'head', 'hair_mass', 'band', 'plate', 'eyes', 'jacket_t', 'sleeveL', 'sleeveR', 'collar_p', 'pants_t', 'plegL', 'plegR', 'sandals']
objs = [{'name': n, 'node': n} for n in (_ALL if os.environ.get('FUSED') else _SEP)]
for o in objs: nd[o['node']]['margin'] = 0.03
POSE = None if os.environ.get('NOPOSE') else {'z': [0, 0.5, 0.95, 1.25, 1.45, 1.65], 'dx': [0, 0, 0.004, 0.0, -0.004, -0.006], 'dy': [0, 0.004, 0.02, 0.010, 0.004, 0.012],
        'twist': [0, 0, 3.0, -2.0, -3.0, 4.0], 'roll': [0, 0, -2.0, 1.5, 2.0, 5.0], 'roll_center': 1.45}
spec = {'nodes': nd, 'objects': objs}
mp = {}
if POSE: mp['shear'] = POSE
Y = (0, 1, 0)
_A = lambda sg: (1, sg, 0.125, 0.06); _Lg = lambda sg: (1, sg, 0.0, 0.05)
if not os.environ.get('NOJOINTS'):
    mp['joints'] = []
    def _J(piv, ang, n, a, b, rad, soft=0.1, ls=0.03, only=None, bk=0.6): mp['joints'].append(dict(pivot=piv, axis=Y, angle=ang, n=n, soft=soft, limit=[a, b, rad, ls], only=only, radius_by={'body': rad * bk, 'hands': rad * 1.5}))
    ARM = ['body', 'jacket', 'hands', 'plate', 'jacket_t', 'sleeveL', 'sleeveR']; LEG = ['body', 'pants', 'sandals', 'pants_t', 'plegL', 'plegR']
    D = [0, 0, -1]
    for sg, (ae, as_, ke, ks, he, hs) in ((1, (-45, -28, 45, -30, 0, 0)), (-1, (15, 35, 20, 12, 0, 0))):   # forearm, upper arm, shin, thigh angles
        ch = [np.array(q, float) for q in N._arm_chain(sg)]; tip = (ch[2] + (ch[2] - ch[1]) * 0.45).tolist()
        u1 = ((ch[2] - ch[1]) / np.linalg.norm(ch[2] - ch[1])).tolist(); u0 = ((ch[1] - ch[0]) / np.linalg.norm(ch[1] - ch[0])).tolist()
        _J(ch[1].tolist(), ae, u1, ch[1].tolist(), tip, 0.15, only=ARM)
        _J(ch[0].tolist(), as_, u0, ch[0].tolist(), tip, 0.15, only=ARM)
        _J([0.005, sg * 0.11, 0.472], ke, D, [0.005, sg * 0.11, 0.472], [0.0, sg * 0.11, 0.0], 0.15, soft=0.12, only=LEG, bk=0.9)
        _J([0.0, sg * 0.099, 0.834], as_ * 0 + hs + (-30 if sg == 1 else 12), D, [0.0, sg * 0.1, 0.834], [0.0, sg * 0.11, 0.0], 0.15, soft=0.10, only=LEG, bk=0.9)
    mp['joints'] += [dict(pivot=[0.0, 0.0, 1.40], axis=Y, angle=-8, n=[0, 0, 1], soft=0.08), dict(pivot=[0.0, 0.0, 0.9], axis=Y, angle=12, n=[0, 0, 1], soft=0.10)]
if not os.environ.get('NOWARPS'):
    from core17 import pose_points as _pp
    _slim = float(os.environ.get('SLIM', 0.80))
    _pre = [dict(kind='half', n=[0, 0, 1], offset=-1.0, soft=0.1, scale=[0.92, _slim, 1.0], about=[0, 0, 0]),       # slimmer body: depth and width
            dict(kind='half', n=[0, 0, 1], offset=1.43, soft=0.05, scale=[1.0, 1.0, 1.0])]
    _hs = 1.12
    _pre[1]['scale'] = [_hs, _hs * 1.08, _hs]                                                              # head: bigger but not wider than tall
    _e = []
    for sy_ in (1, -1):
        c0 = np.array([[0.0973, sy_ * 0.0427, 1.5486]]); c1 = _pp(c0, {'warps': _pre})[0]
        _e.append(dict(kind='sphere', center=c1.tolist(), radius=0.05, scale=1.3, shift=[0, sy_ * 0.005, 0]))
    mp['warps'] = _pre + _e + [dict(kind='sphere', center=[0, 0, 1.0], radius=0.22, scale=[1, 0.9, 1])]
spec['mesh_pose'] = mp
json.dump(spec, open('rigs/naruto_scene.json', 'w'))
print(len(nd), 'nodes')
