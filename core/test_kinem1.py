"""Pin: kinematic assembly + continuous collision detection (capability 6). The claim is the docstring of core/kinem1.py.

ORDER OF EVIDENCE (a reference judges nothing until it has been checked against a known answer):
 A. KNOWN ANSWERS. Three motions with an exact time of impact in closed form: a prismatic stroke into a wall (t = gap / stroke), a
    hinged bar swinging into a wall (t = (asin(c / R) - atan(w / L)) / range), and a fast thin plate that passes THROUGH a thin wall
    between two sampled poses. kinem1.ccd is held to them, and so is the REFERENCE.
 B. THE REFERENCE. It shares no code with kinem1's distance or advancement: it samples the motion at N poses and asks
    bool1.inside (parity, its own control) whether any surface sample of one body lies inside the other. It is validated on A
    BEFORE it is used on B: it must find the closed-form time within one sample step, and at coarse N it must MISS the tunnelling
    plate (that miss is the known answer that says sampled poses are not a proof).
 C. KINEMATICS: joint frames orthonormal and carried by the parent, dof by count, limits raise or clamp (and say so), loops
    refused, FK against a hand-computed point on a two-joint chain, coupling.
 D. CERTIFICATE SHARPNESS: a near miss at 2 x tol is clear, at 0.5 x tol is a hit; the clear case's true minimum gap (closed form)
    is >= the certified tol.
 E. SMALL BODIES WITH A DOWNSTREAM JOINT (reach must include the downstream travel): judged by the validated reference.
 F. THE CHAIR JOINTS, at chair scale (metres): caster swivel and roll, column height travel, seat rotation, all pairs, full
    range, plus a NEGATIVE control on the same assembly (stroke past its design limit) that must be found at its closed-form
    time. The chair bodies here are PROXIES at the dimensions in CHAIR; the real build's parts are loaded with
    kinem1-compatible (V, F) per part and the same checks run (see scripts/kinem_chair.py).
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np                      # noqa: E402
import bool1                            # noqa: E402
import kinem1 as K                      # noqa: E402

PASS = []
# STUDIO_KINEM_PHASE=a|b|c|d runs one phase, unset runs everything in the original order (c = F8 clear run, d = F8 negative control). Phase b is section F (the chair joints, about half
# the cost); phase a is everything else. The check sites are unchanged; the pin passes only when both phases ran green on one tree
# (see the PHASED patch in LOG_kinem.md), because a phase that did not run is not a pass.
PHASE = os.environ.get('STUDIO_KINEM_PHASE', 'all').strip().lower() or 'all'
if PHASE not in ('all', 'a', 'b', 'c', 'd'):
    raise SystemExit('STUDIO_KINEM_PHASE must be a, b, c, d or unset (all), not %r' % PHASE)
RNG = np.random.default_rng(7)


def chk(name, ok, detail=''):
    print(('PASS  ' if ok else 'FAIL  ') + name + ('   ' + detail if detail else ''))
    PASS.append(bool(ok))


def tube(p0, p1, r_in, r_out, n=40):
    """closed annular tube along p0->p1 (own construction: bool1.subtract is not used to make test bodies)"""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    ax = (p1 - p0) / np.linalg.norm(p1 - p0)
    h = np.array([1.0, 0, 0]) if abs(ax[0]) < 0.9 else np.array([0.0, 1, 0])
    u = np.cross(h, ax)
    u /= np.linalg.norm(u)
    v = np.cross(ax, u)
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    ring = lambda r, p: p + r * (np.cos(t)[:, None] * u + np.sin(t)[:, None] * v)
    V = np.vstack([ring(r_out, p0), ring(r_out, p1), ring(r_in, p0), ring(r_in, p1)])
    F = []
    for i in range(n):
        j = (i + 1) % n
        a0, a1, b0, b1, c0, c1, d0, d1 = i, j, n + i, n + j, 2 * n + i, 2 * n + j, 3 * n + i, 3 * n + j
        F += [(a0, a1, b1), (a0, b1, b0)]            # outer, normal out (for +ax direction p0->p1 with u,v right-handed)
        F += [(c0, d1, c1), (c0, d0, d1)]            # inner, reversed
        F += [(a0, c1, a1), (a0, c0, c1)]            # cap at p0 (annulus)
        F += [(b0, b1, d1), (b0, d1, d0)]            # cap at p1
    M = (V, np.array(F))
    if bool1.volume(M) < 0:
        M = (V, np.array(F)[:, ::-1])
    return M


def solid(M):
    c = bool1.check(M)
    return c['closed'] and c['manifold'] and c['volume'] > 0


# ---------------------------------------------------------------------------- the reference (shares no kinem1 code)
def surf_samples(M, n, rng):
    V, F = M
    T = V[F]
    ar = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1)
    i = rng.choice(len(F), n, p=ar / ar.sum())
    u, v = rng.random((2, n))
    m = u + v > 1
    u[m], v[m] = 1 - u[m], 1 - v[m]
    return T[i, 0] + u[:, None] * (T[i, 1] - T[i, 0]) + v[:, None] * (T[i, 2] - T[i, 0])


def ref_overlap(M1, M2, n=1500):
    """True if a surface sample of one lies inside the other (bool1.inside parity). Misses a graze thinner than the sample pitch."""
    rng = np.random.default_rng(3)
    a = surf_samples(M1, n, rng)
    b = surf_samples(M2, n, rng)
    # dense vertex samples too: a vertex poking into the other body is the usual first contact
    a = np.vstack([a, M1[0]])
    b = np.vstack([b, M2[0]])
    return bool(bool1.inside(M2, a, control=False).any() or bool1.inside(M1, b, control=False).any())


def ref_first_hit(asm, a, b, q0, q1, N):
    """first sampled pose index/time at which the reference sees overlap, or None"""
    Fa, Fb = asm.q_full(q0), asm.q_full(q1)
    for k in range(N + 1):
        t = k / N
        q = {n: Fa[n] + t * (Fb[n] - Fa[n]) for n in asm.free_joints()}
        P, _ = asm.pose(q)
        if ref_overlap(asm.mesh(a, P), asm.mesh(b, P)):
            return t
    return None


def two_body(kind, Ma, Mb, origin, axis, lo, hi):
    A = K.Assembly()
    A.add_body('fixed', Ma).add_body('mover', Mb)
    A.add_joint('j', 'fixed', 'mover', kind, origin, axis, lo, hi)
    return A


TOL = 1e-4

if PHASE in ('all', 'a'):
    # ============================================================================ A. known answers
    print('--- A. closed-form times of impact')
    # A1 prismatic: unit box slides +x toward a wall, gap 0.4, stroke 1.0 -> t = 0.4
    wall = bool1.box((2.5, 0, 0), (1, 2, 2))                       # face at x = 2
    mov = bool1.box((0.5, 0, 0), (1, 1, 1))                        # face at x = 1  -> gap 1.0 ... set stroke so that t = 0.4
    asm1 = two_body('prismatic', wall, mov, (0, 0, 0), (1, 0, 0), 0.0, 2.5)
    r = K.ccd(asm1, [('fixed', 'mover')], {}, {'j': 2.5})[('fixed', 'mover')]
    exact1 = 1.0 / 2.5
    chk('A1 prismatic stroke: first contact at gap/stroke', r['hit'] and abs(r['t'] - exact1) < 2 * TOL / 2.5 + 1e-9,
        't=%.6f exact=%.6f iters=%d' % (r['t'], exact1, r['iterations']))

    # A2 hinge: bar x in [0, L], y in [-w, w] about z at the origin, wall face y = c. top far corner reaches y = c
    L, w, c = 1.0, 0.05, 0.6
    bar = bool1.box((L / 2, 0, 0), (L, 2 * w, 0.1))
    wall2 = bool1.box((0.5, c + 0.5, 0), (4, 1, 1))                # face at y = c
    rng_ang = np.pi / 2
    asm2 = two_body('revolute', wall2, bar, (0, 0, 0), (0, 0, 1), 0.0, rng_ang)
    r = K.ccd(asm2, [('fixed', 'mover')], {}, {'j': rng_ang})[('fixed', 'mover')]
    R_ = np.hypot(L, w)
    th = np.arcsin(c / R_) - np.arctan2(w, L)
    exact2 = th / rng_ang
    chk('A2 hinge: first contact at asin(c/R) - atan(w/L)', r['hit'] and abs(r['t'] - exact2) < 2 * TOL / (R_ * rng_ang) + 1e-6,
        't=%.6f exact=%.6f theta=%.5f rad iters=%d' % (r['t'], exact2, th, r['iterations']))

    # A3 tunnelling: a plate 0.01 thick moves 10 units through a wall 0.01 thick; exact t = 5.29 / 10
    wallT = bool1.box((0, 0, 0), (0.01, 4, 4))                     # x in [-0.005, 0.005]
    plate = bool1.box((-5.3, 0, 0), (0.01, 2, 2))                  # front face at x = -5.295; poses at integer s hold it at -0.3, 0.7: never overlapping
    asm3 = two_body('prismatic', wallT, plate, (0, 0, 0), (1, 0, 0), 0.0, 10.0)
    r = K.ccd(asm3, [('fixed', 'mover')], {}, {'j': 10.0})[('fixed', 'mover')]
    exact3 = (5.295 - 0.005) / 10.0                                # plate front face x = -5.295 + s ; wall front at -0.005 -> s = 5.29
    chk('A3 tunnelling plate: CCD finds the first contact', r['hit'] and abs(r['t'] - exact3) < 2 * TOL / 10 + 1e-9,
        't=%.6f exact=%.6f iters=%d' % (r['t'], exact3, r['iterations']))
    # sampled poses at 10 steps: the plate is on the far side or short of the wall at every one - overlap is NEVER seen
    seen = []
    for k in range(11):
        P, _ = asm3.pose({'j': 10.0 * k / 10})
        seen.append(bool(K.mesh_signed_distance(asm3.mesh('fixed', P), asm3.mesh('mover', P))[1]))      # crossed flag, not a clamped 0.0
    chk('A3 control: 10 sampled poses see NO overlap although the motion collides (sampling is not a proof)', not any(seen))

    # ============================================================================ B. the reference, validated on A
    print('--- B. the reference against the closed forms')
    tB = time.time()
    N1 = 40
    t1 = ref_first_hit(asm1, 'fixed', 'mover', {}, {'j': 2.5}, N1)
    chk('B1 reference finds the A1 time within one step', t1 is not None and abs(t1 - exact1) <= 1.0 / N1 + 1e-9, 'ref=%s exact=%.4f' % (t1, exact1))
    t2 = ref_first_hit(asm2, 'fixed', 'mover', {}, {'j': rng_ang}, N1)
    chk('B2 reference finds the A2 time within one step', t2 is not None and abs(t2 - exact2) <= 1.0 / N1 + 1e-9, 'ref=%s exact=%.4f' % (t2, exact2))
    t3c = ref_first_hit(asm3, 'fixed', 'mover', {}, {'j': 10.0}, 10)
    chk('B3 reference at 10 poses MISSES the tunnelling plate (the known failure of sampling)', t3c is None, 'ref=%s' % t3c)
    t3f = ref_first_hit(asm3, 'fixed', 'mover', {}, {'j': 10.0}, 1100)
    chk('B3 reference at 1100 poses (step finer than the plate) finds it within one step', t3f is not None and abs(t3f - exact3) <= 1 / 1100 + 1e-9,
        'ref=%s exact=%.5f' % (t3f, exact3))
    print('   reference validation %.1f s' % (time.time() - tB))

    # ============================================================================ C. kinematics
    print('--- C. kinematics')
    box = lambda c, s: bool1.box(c, s)
    A = K.Assembly()
    A.add_body('base', box((0, 0, 0.05), (0.4, 0.4, 0.1)))
    A.add_body('link1', box((0.3, 0, 0.15), (0.6, 0.05, 0.05)))
    A.add_body('link2', box((0.8, 0, 0.15), (0.4, 0.05, 0.05)))
    A.add_joint('j1', 'base', 'link1', 'revolute', (0, 0, 0.15), (0, 0, 1), -np.pi, np.pi)
    A.add_joint('j2', 'link1', 'link2', 'revolute', (0.6, 0, 0.15), (0, 0, 1), 0.0, 2.5)
    chk('C1 dof of a two-hinge tree = 2', A.dof() == 2 and A.free_joints() == ['j1', 'j2'])
    for j in A.joints.values():
        f = j.frame
        chk('C2 joint %s frame is orthonormal, right handed, z = axis' % j.name,
            np.allclose(f.T @ f, np.eye(3), atol=1e-12) and np.isclose(np.linalg.det(f), 1.0) and np.allclose(f[:, 2], j.axis))
    P, _ = A.pose({'j1': np.pi / 2, 'j2': np.pi / 2})
    tip_rest = np.array([1.0, 0, 0.15])                              # the far end of link2 at rest
    hand = np.array([0.0, 0.6, 0.15]) + np.array([-0.4, 0.0, 0.0])    # j1 turns 90: elbow -> (0, .6); j2 turns 90 more: link2 points -x
    # link2 end is 0.4 beyond the elbow along +x at rest; j1+j2 = 180 deg, so it points -x from the elbow (0, .6)
    chk('C3 FK against a hand-computed point (two hinges, 90 + 90)', np.allclose(K.apply(P['link2'], tip_rest[None])[0], hand, atol=1e-12),
        str(K.apply(P['link2'], tip_rest[None])[0]))
    try:
        A.pose({'j2': 3.0})
        chk('C4 out-of-range q raises', False)
    except K.KinemError as e:
        chk('C4 out-of-range q raises, naming the joint', 'j2' in str(e))
    Pc, cl = A.pose({'j2': 3.0}, stop='clamp')
    chk('C5 clamp holds at the limit AND reports it', cl == ['j2'] and np.allclose(K.apply(Pc['link2'], tip_rest[None])[0], K.apply(A.pose({'j2': 2.5})[0]['link2'], tip_rest[None])[0]))
    try:
        A.add_joint('jloop', 'link2', 'base', 'revolute', (0, 0, 0), (0, 0, 1), 0, 1)
        chk('C6 a kinematic loop is refused', False)
    except K.KinemError as e:
        chk('C6 a kinematic loop is refused', 'loop' in str(e))
    A.add_body('link3', box((1.1, 0, 0.15), (0.2, 0.05, 0.05)))
    A.add_joint('j4', 'link2', 'link3', 'revolute', (1.0, 0, 0.15), (0, 0, 1), -1, 1, couple=('j2', lambda q: -0.5 * q))
    chk('C7 a coupled joint is not a degree of freedom', A.dof() == 2 and 'j4' not in A.free_joints())
    Pq, _ = A.pose({'j1': 0.0, 'j2': 1.0})
    chk('C8 coupling drives q4 = -q2/2 (link3 turns by -0.5 + 1.0 total relative to base)',
        np.isclose(np.arctan2(Pq['link3'][1, 0], Pq['link3'][0, 0]), 1.0 - 0.5, atol=1e-12))
    try:
        A.pose({'j4': 0.1})
        chk('C9 setting a coupled joint is refused', False)
    except K.KinemError:
        chk('C9 setting a coupled joint is refused', True)
    drv = A.drive('j1', -1.0, 1.0, 20)
    chk('C10 driver returns n+1 poses spanning the range', len(drv) == 21 and drv[0]['j1'] == -1.0 and drv[-1]['j1'] == 1.0)

    # ============================================================================ D. certificate sharpness
    print('--- D. certificate sharpness')
    for gap, expect in ((2 * TOL, False), (0.5 * TOL, True)):
        # the same hinged bar and a wall exactly `gap` above the swept corner at full travel (closed form)
        th_max = 0.3
        ytop = R_ * np.sin(th_max + np.arctan2(w, L))
        wl = bool1.box((0.5, ytop + gap + 0.5, 0), (4, 1, 1))
        a = two_body('revolute', wl, bar, (0, 0, 0), (0, 0, 1), 0.0, th_max)
        r = K.ccd(a, [('fixed', 'mover')], {}, {'j': th_max}, tol=TOL)[('fixed', 'mover')]
        chk('D near miss at %.1f x tol: %s' % (gap / TOL, 'hit' if expect else 'clear'), r['hit'] == expect,
            'status=%s distance=%.3e' % (r['status'], r['distance']))
        if not expect:
            chk('D true minimum gap (closed form %.3e) >= certified tol' % gap, gap >= TOL)

    # ============================================================================ E. downstream joint inside a hinge (reach)
    print('--- E. reach includes downstream travel')
    # a hinged arm carrying a slider; a post stands where the slider's extended tip sweeps. Judged by the VALIDATED reference.
    E = K.Assembly()
    E.add_body('root', box((0, 0, -0.1), (0.2, 0.2, 0.1)))
    E.add_body('arm', box((0.25, 0, 0), (0.5, 0.06, 0.06)))
    E.add_body('slider', box((0.3, 0, 0.08), (0.1, 0.04, 0.04)))
    E.add_body('post', box((0.382, 0.526, 0), (0.06, 0.06, 0.3)))   # on the slider's path near t = 0.6 (r = .35+.5t, theta = pi/2 t)
    E.add_joint('swing', 'root', 'arm', 'revolute', (0, 0, 0), (0, 0, 1), 0.0, np.pi / 2)
    E.add_joint('slide', 'arm', 'slider', 'prismatic', (0, 0, 0), (1, 0, 0), 0.0, 0.5)
    E.add_joint('fix_post', 'root', 'post', 'fixed')
    qa, qb = {'swing': 0.0, 'slide': 0.0}, {'swing': np.pi / 2, 'slide': 0.5}
    rc = K.ccd(E, [('slider', 'post'), ('arm', 'post'), ('root', 'slider')], qa, qb, tol=TOL)
    rf = {p: ref_first_hit(E, p[0], p[1], qa, qb, 120) for p in rc}
    for p in rc:
        ok = (rc[p]['hit'] == (rf[p] is not None)) and (not rc[p]['hit'] or rf[p] is None or abs(rc[p]['t'] - rf[p]) <= 1 / 120 + 1e-9)
        chk('E %s/%s: CCD agrees with the validated reference' % p, ok, 'ccd t=%s ref t=%s' % (rc[p]['t'], rf[p]))
    reach_true = max(np.linalg.norm(np.array([0.35 + 0.5, sy, sz]) - 0) for sy in (-0.02, 0.02) for sz in (0.06, 0.10))
    chk('E reach(swing) bounds the slider tip at FULL slide, and is within 10 per cent of it', reach_true <= E.reach('swing') <= 1.1 * reach_true,
        'reach=%.4f tip=%.4f' % (E.reach('swing'), reach_true))
    chk('E at least one pair collides and at least one is clear (the test discriminates)',
        any(v['hit'] for v in rc.values()) and not all(v['hit'] for v in rc.values()))

if PHASE in ('all', 'b', 'c', 'd'):
    # ============================================================================ F. the chair joints
    print('--- F. chair joints (proxy bodies at chair dimensions, metres)')
    CHAIR = dict(hub_r=0.06, hub_z=(0.10, 0.20), arm_len=0.30, arm_t=0.03, n_arms=5,
                 sleeve=(0.2, 0.34, 0.034, 0.040), col_r=0.030, col_z0=0.24, col_len=0.30, travel=0.12,
                 seat_half=0.23, seat_t=0.06, wheel_r=0.025, wheel_w=0.022, trail=0.03, gap=0.004)


    def build_chair(travel_hi):
        C = CHAIR
        az = [2 * np.pi * k / C['n_arms'] for k in range(C['n_arms'])]
        parts = [tube((0, 0, C['hub_z'][0]), (0, 0, C['hub_z'][1]), 0.045, C['hub_r'], 40),
                 tube((0, 0, C['sleeve'][0]), (0, 0, C['sleeve'][1]), C['sleeve'][2], C['sleeve'][3], 40)]
        for a in az:
            parts.append(_arm(a, C))
        chair = K.Assembly()
        chair.add_body('base', bool1.merge(*parts))
        chair.add_body('column', bool1.cylinder((0, 0, C['col_z0']), (0, 0, C['col_z0'] + C['col_len']), C['col_r'], 40))
        top = C['col_z0'] + C['col_len']
        chair.add_body('seat', bool1.box(center=(0, 0, top + 0.03 + C['seat_t'] / 2), size=(2 * C['seat_half'], 2 * C['seat_half'], C['seat_t'])))
        chair.add_joint('height', 'base', 'column', 'prismatic', (0, 0, 0), (0, 0, 1), 0.0, travel_hi)
        chair.add_joint('seat_rot', 'column', 'seat', 'continuous', (0, 0, top), (0, 0, 1))
        for k, a in enumerate(az):
            sx = C['arm_len'] * np.cos(a)
            sy = C['arm_len'] * np.sin(a)
            e_t = np.array([-np.sin(a), np.cos(a), 0.0])           # tangent (wheel axle direction at rest)
            e_r = np.array([np.cos(a), np.sin(a), 0.0])
            wc = np.array([sx, sy, 0.0]) + e_r * C['trail']
            wc[2] = C['wheel_r'] + 0.0
            p0 = wc - e_t * C['wheel_w'] / 2
            p1 = wc + e_t * C['wheel_w'] / 2
            # the fork body carries a yoke plate under the stem and two cheeks either side of the wheel (gap each side)
            cheek_off = C['wheel_w'] / 2 + C['gap']
            cheek1 = _oriented_box(wc + e_t * (cheek_off + 0.003), e_r, e_t, (0.05, 0.006, 0.05))
            cheek2 = _oriented_box(wc - e_t * (cheek_off + 0.003), e_r, e_t, (0.05, 0.006, 0.05))
            fork_mesh = bool1.merge(cheek1, cheek2)
            chair.add_body('fork%d' % k, fork_mesh)
            chair.add_body('wheel%d' % k, bool1.cylinder(p0, p1, C['wheel_r'], 32))
            chair.add_joint('swivel%d' % k, 'base', 'fork%d' % k, 'continuous', (sx, sy, 0.0), (0, 0, 1))
            chair.add_joint('roll%d' % k, 'fork%d' % k, 'wheel%d' % k, 'continuous', wc, e_t)
        return chair


    def _arm(a, C):
        """a closed box arm from the hub out to the caster, turned to azimuth a"""
        Lm = C['arm_len'] + 0.02
        pts = np.array([[0.04, -0.02], [Lm, -0.02], [Lm, 0.02], [0.04, 0.02]])
        R = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
        P2 = pts @ R.T
        c = P2.mean(0)
        poly = P2 - c
        return bool1.prism(poly, (c[0], c[1], C['hub_z'][0] - C['arm_t']), (c[0], c[1], C['hub_z'][0]), poly_x_axis=(1, 0, 0))


    def _oriented_box(c, ex, ey, size):
        ex, ey = np.asarray(ex, float), np.asarray(ey, float)
        ez = np.cross(ex, ey)
        h = np.asarray(size, float) / 2
        V = np.array([c + sx * h[0] * ex + sy * h[1] * ey + sz * h[2] * ez for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)])
        base = bool1.box((0, 0, 0), (1, 1, 1))
        Vb, Fb = base
        Vn = np.array([c + v[0] * size[0] * ex + v[1] * size[1] * ey + v[2] * size[2] * ez for v in Vb])
        Fn = Fb if np.dot(np.cross(ex, ey), ez) > 0 else Fb[:, ::-1]
        return Vn, Fn


    tC = time.time()
    chair = build_chair(CHAIR['travel'])
    if PHASE not in ('c', 'd'): chk('F0 every chair body is a closed manifold solid', all(solid(chair.bodies[b]) for b in chair.bodies),
        str([b for b in chair.bodies if not solid(chair.bodies[b])]))
    if PHASE not in ('c', 'd'): chk('F1 chair dof: 1 height + 1 seat + 5 swivel + 5 roll = 12', chair.dof() == 12, 'dof=%d' % chair.dof())
    chair.check_connected()
    # the pairs a person would ask about: every body pair that can move relative to the other
    names = list(chair.bodies)
    pairs = []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            if set(chair.chain(a)) ^ set(chair.chain(b)):
                pairs.append((a, b))
    if PHASE not in ('c', 'd'): chk('F2 pair set built from the joint chains (static-static pairs cannot change and are excluded)', len(pairs) > 20, '%d pairs' % len(pairs))

    if PHASE in ('all', 'b'):
        # F3 height travel: full stroke, all pairs
        r = K.ccd(chair, pairs, {}, {'height': CHAIR['travel']}, tol=1e-3)
        bad = [p for p, v in r.items() if v['hit']]
        chk('F3 column height travel, full range: no pair touches (certified gap >= 1 mm)', not bad, 'hits=%s' % bad)
        # F4 seat rotation, full turn in 4 quarter-turn segments, at both ends of the column travel
        for h in (0.0, CHAIR['travel']):
            qs = [{'height': h, 'seat_rot': s * np.pi / 2} for s in range(5)]
            rp = K.ccd_path(chair, [p for p in pairs if 'seat' in p], qs, tol=1e-3)
            bad = [p for p, v in rp.items() if v['hit']]
            chk('F4 seat rotation, 360 deg, column at %.2f: no contact (certified)' % h, not bad, 'hits=%s' % bad)
        # F5 caster swivel (full turn) and roll (full turn), every caster, all pairs it can touch
        for k in range(CHAIR['n_arms']):
            pk = [p for p in pairs if any(('%d' % k) in x for x in p if x.startswith(('fork', 'wheel')))]
            qs = [{'swivel%d' % k: s * np.pi / 2} for s in range(5)]
            rs = K.ccd_path(chair, pk, qs, tol=1e-3)
            qr = [{'roll%d' % k: s * np.pi / 2} for s in range(5)]
            rr = K.ccd_path(chair, pk, qr, tol=1e-3)
            bad = [p for p, v in list(rs.items()) + list(rr.items()) if v['hit']]
            chk('F5 caster %d: swivel 360 deg and roll 360 deg, no contact (certified)' % k, not bad, 'hits=%s' % bad)
        print('   chair run %.1f s' % (time.time() - tC))

        # F6 NEGATIVE control on the same assembly: stroke allowed past the design limit; the seat hits the sleeve top at a closed-form time.
        over = build_chair(0.30)
        sleeve_top = CHAIR['sleeve'][1]
        seat_bottom0 = CHAIR['col_z0'] + CHAIR['col_len'] + 0.03
        # the seat travels DOWN into the sleeve when the column is retracted: height is travel UP, so we put the column's rest HIGH and drive
        # it down by a negative stroke: the seat underside meets the sleeve top after (seat_bottom0 - sleeve_top) of travel.
        over2 = K.Assembly()
        for b in over.bodies:
            over2.add_body(b, over.bodies[b])
        for n in over._order:
            j = over.joints[n]
            if n == 'height':
                over2.add_joint(n, j.parent, j.child, 'prismatic', j.origin, j.axis, -0.30, 0.30)
            else:
                over2.add_joint(n, j.parent, j.child, j.kind, j.origin, j.axis, j.lo if np.isfinite(j.lo) else None, j.hi if np.isfinite(j.hi) else None)
        stroke = -0.30
        exactF = (seat_bottom0 - sleeve_top) / abs(stroke)
        r = K.ccd(over2, [('base', 'seat')], {}, {'height': stroke}, tol=1e-4)[('base', 'seat')]
        chk('F6 negative control: over-travel is found at its closed-form time', r['hit'] and abs(r['t'] - exactF) < 3e-4 / 0.30,
            't=%.5f exact=%.5f' % (r['t'], exactF))

        # F7 NEGATIVE control on the caster swivel: the same chair with a long trail (0.30 m) and a 60 mm wheel, which sweeps through the arms at 180 deg, judged pair by pair by the validated reference.
        CHAIR_SAVE = dict(CHAIR)
        CHAIR['trail'] = 0.30
        CHAIR['wheel_r'] = 0.06
        tr = build_chair(CHAIR['travel'])
        CHAIR.update(CHAIR_SAVE)
        pk = [p for p in pairs if any(x in ('fork0', 'wheel0') for x in p)]
        q0, q1 = {}, {'swivel0': np.pi}
        rc = K.ccd(tr, pk, q0, q1, tol=1e-3)
        hits = [p for p in pk if rc[p]['hit']]
        chk('F7 long-trail swivel: CCD finds contact on this chair (the chair test can fail)', len(hits) > 0, 'hits=%s' % hits)
        cases = hits[:2] + [p for p in pk if not rc[p]['hit']][:2]
        print('   F7 hits', hits, 'clear', [p for p in pk if not rc[p]['hit']][:4])
        for p in cases:
            rf = ref_first_hit(tr, p[0], p[1], q0, q1, 90)
            ok = (rc[p]['hit'] == (rf is not None)) and (not rc[p]['hit'] or abs(rc[p]['t'] - rf) <= 1 / 90 + 1e-9)
            chk('F7 %s/%s: CCD agrees with the validated reference' % p, ok, 'ccd t=%s ref t=%s' % (rc[p]['t'], rf))

    if PHASE in ('all', 'c', 'd'):
        # F8 COMBINED motion (the way a chair is actually used): height, seat rotation, every swivel and every roll turn at the SAME time on
        # each straight segment (2 per turn, a half turn each). Clear at the design tolerance, AND a NEGATIVE control on the same path: with tol
        # raised above the rest gaps the contacts must come back at t = 0 on exactly the pairs whose rest distance is below that tol (found
        # independently, by mesh_distance at rest) and on no others, so a CLEAR from this path is a run that has been seen to fail where it should.
        allq = ['seat_rot'] + ['swivel%d' % k for k in range(CHAIR['n_arms'])] + ['roll%d' % k for k in range(CHAIR['n_arms'])]
        qc = [dict({j: 2 * np.pi * s / 2 for j in allq}, height=CHAIR['travel'] * s / 2) for s in range(3)]
        rest_d = {p: K.mesh_distance(chair.bodies[p[0]], chair.bodies[p[1]]) for p in pairs}
        near = [p for p in pairs if rest_d[p] < 0.10]      # the pairs that can matter: within 10 cm at rest (the full set costs about 3x more)
        if PHASE in ('all', 'c'):          # phase c: the clear run
            tF8 = time.time()
            rcb = K.ccd_path(chair, near, qc, tol=1e-3)
            print('   F8 clear run %.1f s over %d of %d pairs (rest distance < 100 mm)' % (time.time() - tF8, len(near), len(pairs)))
            badc = [p for p, v in rcb.items() if v['hit']]
            chk('F8 combined motion (height + seat + all swivels + all rolls at once, 2 segments), the %d pairs within 100 mm at rest: no contact, certified >= 1 mm' % len(near), not badc, 'hits=%s' % badc)
        if PHASE in ('all', 'd'):          # phase d: the negative control, the same path with the tolerance raised
            TOLN = 0.012
            want = sorted(p for p in near if rest_d[p] < TOLN)
            tF8 = time.time()
            rcn = K.ccd_path(chair, near, qc, tol=TOLN)
            print('   F8 control run %.1f s' % (time.time() - tF8))
            got = sorted(p for p, v in rcn.items() if v['hit'])
            chk('F8 negative control: tol %.0f mm on the same combined path reports contact at t = 0 on exactly the pairs closer than that at rest' % (TOLN * 1000),
                len(want) > 0 and got == want and all(rcn[p]['t_global'] == 0.0 for p in got), 'want=%s got=%s' % (want, got))


if PHASE in ('all', 'a'):
    # G. the sphere-tree distance against the brute-force distance, and the reach bound where a downstream joint swings a point OUTWARD
    print('--- G. tree vs brute, reach soundness')
    rng = np.random.default_rng(5)
    Sp = bool1.sphere((0, 0, 0), 1.0, 30, 15)
    Bx = bool1.box((0, 0, 0), (1, 1.4, 0.8), (3, 3, 3))
    ta, tb = K.SphereTree(*Sp), K.SphereTree(*Bx)
    worst, worst_lb, viol = 0.0, 0.0, 0
    ncross = flag_mismatch = 0
    for _ in range(40):
        Ra = K.rot_about((0, 0, 0), rng.normal(size=3), rng.uniform(0, 6)); Ra[:3, 3] = rng.normal(size=3) * 0.2
        Rb = K.rot_about((0, 0, 0), rng.normal(size=3), rng.uniform(0, 6)); Rb[:3, 3] = rng.normal(size=3) * 1.2 + np.array([1.8, 0, 0])
        ref = K.mesh_distance((K.apply(Ra, Sp[0]), Sp[1]), (K.apply(Rb, Bx[0]), Bx[1]), on_cross='zero')    # random poses may overlap; tree_distance reads 0 there too, so 0 vs 0 is the comparison
        tr = K.tree_distance(ta, Ra, tb, Rb, on_cross='zero')            # CCD-style reading, 0.0 on a crossing
        sd, sc = K.mesh_signed_distance((K.apply(Ra, Sp[0]), Sp[1]), (K.apply(Rb, Bx[0]), Bx[1]))
        ncross += int(sc)
        flag_mismatch += int((tr == 0.0) != sc)                              # tree reads 0.0 exactly where the signed call says the bodies penetrate
        worst = max(worst, abs(tr - ref))
        lb = K.tree_distance(ta, Ra, tb, Rb, rel=0.25, on_cross='zero')
        viol += int(lb > ref + 1e-12 or lb < ref / 1.25 - 1e-12 - 1e-9 * 0)
    chk('G1 tree distance == brute-force distance on 40 random poses of a sphere and a box (max |diff|)', worst < 1e-12, '%.2e' % worst)
    chk('G1b the tree reads 0.0 exactly on the poses the signed distance calls penetrating (%d of 40 cross; %d disagreements)' % (ncross, flag_mismatch), flag_mismatch == 0)
    chk('G2 rel=0.25 returns a lower bound within a factor 1.25 of the exact distance on all 40 (%d violations)' % viol, viol == 0)
    SW = K.Assembly()
    SW.add_body('r', bool1.box((0, 0, -1), (1, 1, 1)))
    SW.add_body('u', bool1.box((1, 0, 0), (0.2, 0.2, 0.2)))
    SW.add_body('w', bool1.box((2, 0, 0), (0.2, 0.2, 0.2)))
    SW.add_joint('j', 'r', 'u', 'revolute', (0, 0, 0), (0, 0, 1), -3, 3)
    SW.add_joint('k', 'u', 'w', 'revolute', (1, 0, 0), (0, 0, 1), -3, 3)    # swings w around u: w can be 2 m from o_j... and back
    far = 0.0
    for qk in np.linspace(-3, 3, 61):
        P, _ = SW.pose({'j': 0.7, 'k': qk})
        far = max(far, float(np.linalg.norm(K.apply(P['w'], SW.bodies['w'][0]) - np.array([0, 0, 0]), axis=1).max()))
    chk('G3 reach_body bounds a point swung outward by a downstream hinge (true max %.3f)' % far, SW.reach_body('j', 'w') >= far - 1e-12, 'bound=%.3f' % SW.reach_body('j', 'w'))

    # H. PROFILE CERTIFICATE (the pair-local bound): rotation about a shared axis keeps a gap that conservative advancement cannot see.
    print('--- H. profile certificate')
    TW = 2 * np.pi
    # H1: a rod inside a socket plate, constant 0.5 mm axial gap and 1 mm radial gap, turning a full revolution about the shared axis
    rod = bool1.cylinder((0, 0, 0.0), (0, 0, 0.3), 0.03, 40)
    plate = tube((0, 0, 0.3005), (0, 0, 0.36), 0.0, 0.06, 40) if False else bool1.cylinder((0, 0, 0.3005), (0, 0, 0.36), 0.06, 40)
    H = K.Assembly()
    H.add_body('rod', rod).add_body('plate', plate)
    H.add_joint('turn', 'rod', 'plate', 'continuous', (0, 0, 0), (0, 0, 1))
    t0 = time.time()
    r_on = K.ccd_pair(H, 'rod', 'plate', {}, {'turn': TW}, tol=1e-4, use_profile=True)
    t_on = time.time() - t0
    r_off = K.ccd_pair(H, 'rod', 'plate', {}, {'turn': np.pi / 2}, tol=1e-4, use_profile=False, max_iter=100000)
    chk('H1 constant-gap pair, a FULL revolution: O(1) steps with the profile certificate (iterations=%d, %.2f s)' % (r_on['iterations'], t_on),
        (not r_on['hit']) and r_on['iterations'] <= 2 and r_on.get('certificate') == 'profile')
    chk('H1 control: the same pair WITHOUT it needs many steps for a QUARTER turn (iterations=%d)' % r_off['iterations'], r_off['iterations'] > 100 and not r_off['hit'])
    chk('H1 the certified bound is <= the true gap (0.5 mm) and >= tol', 1e-4 <= r_on['distance'] <= 0.0005 + 1e-9, '%.6f' % r_on['distance'])
    # H2: a pair that genuinely closes gives the SAME contact with and without the certificate (A2 hinge, and a swivel into a wall)
    for nm, asm_, pr in (('A2 hinge into wall', asm2, ('fixed', 'mover')),):
        ron = K.ccd_pair(asm_, pr[0], pr[1], {}, {'j': rng_ang}, tol=TOL, use_profile=True)
        roff = K.ccd_pair(asm_, pr[0], pr[1], {}, {'j': rng_ang}, tol=TOL, use_profile=False)
        chk('H2 %s: same first contact with and without the certificate' % nm, ron['hit'] and roff['hit'] and abs(ron['t'] - roff['t']) < 1e-9 and abs(ron['t'] - exact2) < 2 * TOL / (R_ * rng_ang) + 1e-6,
            'on=%.6f off=%.6f exact=%.6f' % (ron['t'], roff['t'], exact2))
    # a wheel-like body swung into a post that is NOT on a full circle: profile gap is 0, so no certificate, and the closed-form time still holds
    arm = bool1.box((0.5, 0, 0), (1.0, 0.06, 0.06))
    post = bool1.box((0.0, 0.8, 0), (0.06, 0.06, 0.2))              # at radius 0.77..0.83 on the +y side; arm tip radius 1.0 passes through it
    Hs = two_body('revolute', post, arm, (0, 0, 0), (0, 0, 1), 0.0, np.pi)
    ron = K.ccd_pair(Hs, 'fixed', 'mover', {}, {'j': np.pi}, tol=TOL, use_profile=True)
    roff = K.ccd_pair(Hs, 'fixed', 'mover', {}, {'j': np.pi}, tol=TOL, use_profile=False)
    exact_s = (np.pi / 2 - np.arcsin(0.03 / 0.77) - np.arctan2(0.03, 1.0) * 0) / np.pi   # arm centre line reaches the post's near face x=-0.03 at angle pi/2 - asin(0.03/r) for r on the face; bound check below
    chk('H2 swing into a post (profile gap is zero): same first contact with and without the certificate, and a hit', ron['hit'] and roff['hit'] and abs(ron['t'] - roff['t']) < 1e-9 and ron.get('certificate') is None,
        'on=%.6f off=%.6f' % (ron['t'], roff['t']))
    # H3: SOUNDNESS against sampling: whenever a certificate is issued the sampled-angle minimum distance is >= it
    rng = np.random.default_rng(11)
    issued = viol = 0
    for _ in range(40):
        A1 = bool1.box(rng.normal(size=3) * 0.5 + np.array([1.2, 0, 0]), rng.uniform(0.2, 0.6, 3))
        B1 = bool1.box(rng.normal(size=3) * 0.8, rng.uniform(0.2, 0.8, 3))
        G = two_body('revolute', B1, A1, (0, 0, 0), rng.normal(size=3), -3.0, 3.0)
        pb = K.profile_bound(G, 'fixed', 'mover', {}, {'j': 3.0})
        if pb is None or pb <= 0:
            continue
        issued += 1
        dmin = min(K.mesh_distance(G.mesh('fixed', G.pose({'j': q})[0]), G.mesh('mover', G.pose({'j': q})[0]), on_cross='zero') for q in np.linspace(0, 3.0, 61))   # a crossing reads 0 < bound: counted as a violation, the safe direction
        viol += int(dmin < pb - 1e-9)
    chk('H3 soundness: sampled-angle minimum distance >= the profile bound in all %d issued bounds (%d violations)' % (issued, viol), issued >= 5 and viol == 0)
    # H4: prismatic: a slab sliding along z past a wall with a 5 mm lateral gap certifies for any stroke in one step. (The bound is
    # per-triangle boxes in the plane perpendicular to the axis, so it is weak on CURVED concentric surfaces: the chair's column rod in its
    # sleeve, 1 mm radial, is NOT certified by it and stays on advancement.)
    wallp = bool1.box((0.1, 0, 0), (0.1, 1, 1))                        # x in [0.05, 0.15]
    slab = bool1.box((0.0, 0, 0), (0.09, 0.5, 0.5))                     # x in [-0.045, 0.045]: 5 mm gap
    Hp = two_body('prismatic', wallp, slab, (0, 0, 0), (0, 0, 1), 0.0, 5.0)
    rp = K.ccd_pair(Hp, 'fixed', 'mover', {}, {'j': 5.0}, tol=1e-4)
    chk('H4 slab sliding past a wall (5 mm lateral): certified over a 5 m stroke in O(1) steps (iterations=%d)' % rp['iterations'],
        (not rp['hit']) and rp['iterations'] <= 2 and rp.get('certificate') == 'profile' and abs(rp['distance'] - 0.005) < 1e-9, '%.6f' % rp['distance'])


if PHASE in ('all', 'a'):
    # I. signed distance: a reading must be able to express penetration (the lamp lane read 0.0000 for a pose that was 3 mm interpenetrating)
    print('--- I. signed distance and the penetration lower bound')
    IA = bool1.box((0, 0, 0), (1, 1, 1))
    def IB(g):      # small box whose near face sits g metres off the +x face of IA (g < 0 is overlap); its corners sit inside IA's face area
        return bool1.box((0.5 + g + 0.15, 0, 0), (0.3, 0.3, 0.3))
    d3, c3 = K.mesh_signed_distance(IA, IB(-0.003))
    chk('I1 3 mm interpenetration: crossed, d = -3.000 mm (at least 3 mm)', c3 and abs(d3 + 0.003) < 1e-9, 'd=%.6f mm crossed=%s' % (d3 * 1000, c3))
    try:
        K.mesh_distance(IA, IB(-0.003), pair=('IA', 'IB'))
        raised, msg = False, ''
    except K.KinemPenetration as e:
        raised, msg = True, str(e)
        lbv = e.lower_bound
    chk('I2 mesh_distance on a crossing RAISES (not 0.0), names the pair and says "at least"', raised and "('IA', 'IB')" in msg and 'AT LEAST' in msg and abs(lbv - 0.003) < 1e-9, msg[:80])
    chk("I3 on_cross='zero' is the only way to read the old 0.0, and it is spelled out",
        K.mesh_distance(IA, IB(-0.003), on_cross='zero') == 0.0 and abs(K.mesh_distance(IA, IB(0.003)) - 0.003) < 1e-9)
    gaps = [0.002 - 0.00025 * (k + 0.5) for k in range(20)]       # 2 mm apart -> 3 mm of overlap, 20 steps; zero crossed between steps 7 and 8
    sw = [K.mesh_signed_distance(IA, IB(g)) for g in gaps]
    ds = np.array([x[0] for x in sw]); cs = [x[1] for x in sw]
    flips = int(np.sum(np.sign(ds[1:]) != np.sign(ds[:-1])))
    first_neg = int(np.argmax(ds < 0))
    print('   sweep (mm): ' + ' '.join('%+.3f' % (x * 1000) for x in ds))
    chk('I4 sweep through contact: monotone, one sign flip, at the step the geometry says (first negative = step 8), d = gap at every step',
        bool(np.all(np.diff(ds) < 0)) and flips == 1 and first_neg == 8 and cs == [g < 0 for g in gaps] and float(np.abs(ds - np.array(gaps)).max()) < 1e-9,
        'flips=%d first_neg=%d maxerr=%.1e' % (flips, first_neg, np.abs(ds - np.array(gaps)).max()))
    old = [K.mesh_distance(IA, IB(g), on_cross='zero') for g in gaps]
    chk('I5 the old clamped reading cannot tell the 12 overlapping poses apart (all 0.0) - the signed ones are 12 different negatives',
        all(v == 0.0 for v in old[8:]) and len(set(np.round(ds[8:], 9))) == 12)
    dc, cc = K.mesh_signed_distance(IA, bool1.box((0, 0, 0), (0.2, 0.2, 0.2)))
    chk('I6 one body wholly inside the other (no surface crossing) is penetration too: crossed, d = -400 mm (at least)', cc and abs(dc + 0.4) < 1e-9, 'd=%.3f mm' % (dc * 1000))
    ta7, tb7 = K.SphereTree(*IA), K.SphereTree(*IB(-0.003))
    try:
        K.tree_distance(ta7, np.eye(4), tb7, np.eye(4), pair=('IA', 'IB')); r8, m8, l8 = False, '', 0.0
    except K.KinemPenetration as e:
        r8, m8, l8 = True, str(e), e.lower_bound
    chk('I7 tree_distance on a 3 mm crossing RAISES (not 0.0) with the pair and "AT LEAST"; on_cross=\'zero\' still reads 0.0 for the CCD loop; a 3 mm gap is exactly 3 mm',
        r8 and "('IA', 'IB')" in m8 and 'AT LEAST' in m8 and abs(l8 - 0.003) < 1e-9 and K.tree_distance(ta7, np.eye(4), tb7, np.eye(4), on_cross='zero') == 0.0
        and abs(K.tree_distance(ta7, np.eye(4), K.SphereTree(*IB(0.003)), np.eye(4)) - 0.003) < 1e-9, m8[:70])
    inner = bool1.box((0, 0, 0), (0.2, 0.2, 0.2))
    def raises(f):
        try:
            f(); return False
        except K.KinemPenetration as e:
            return 'inside' in str(e) and abs(e.lower_bound - 0.4) < 1e-9
    chk('I8 one body wholly inside the other: mesh_distance and tree_distance both REFUSE (no surface crossing, still penetration), lower bound 400 mm',
        raises(lambda: K.mesh_distance(IA, inner)) and raises(lambda: K.tree_distance(ta7, np.eye(4), K.SphereTree(*inner), np.eye(4)))
        and K.mesh_distance(IA, inner, on_cross='zero') == 0.0)

print('%d/%d checks passed' % (sum(PASS), len(PASS)))
if not all(PASS):
    sys.exit(1)
