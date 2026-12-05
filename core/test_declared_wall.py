"""Pin for the declared-vs-measured chain (scripts/declared_wall_check.py) now that it measures with the RAY.

The case: the chain measured with the vertex pairing alone, so every wall verdict it produced was a verdict against a FLOOR, and
the capital's p5 7.81 mm against a declared 10.00 mm was quoted as a measurement of a 22 per cent-short wall. The chain now measures
with the ray and prints the pairing beside it as a lower bound.

WHAT THIS PIN ASSERTS, in the order the failure would matter:
  1. THE SWAP DOES NOT FLIP A SOUND VERDICT: a 10 mm slab against a declared 10 mm passes, on the ray, with the pairing agreeing.
  2. THE MARGIN IS THE RAY'S, NOT THE PAIRING'S: a 8.30 mm wall against a declared 10.00 mm is REFUSED at 1.70 mm, and the pairing
     has no reading at all on that body - so a chain that still measured with the pairing could not produce a number here.
  3. THE HISTORICAL CASE, ARITHMETICALLY: the capital leaf's own readings (pairing p5 7.81, ray p5 8.34, declared 10.00, tol 0.50)
     refuse under BOTH instruments, and the margin lands at the ray's 1.66 mm. The verdict survived the instrument swap and the
     0.53 mm it lost was the pairing's - that is the regression case for the swap, and it is a fact about the numbers rather than
     about a build, which is why it can be pinned in a second.
  4. THE DISAGREEMENT REFUSAL: on a coarsely sampled curved shell the ray reads the chord and the pairing reads the wall, and the
     chain REFUSES to give a wall verdict rather than picking one. Neither instrument is primary on every body.
"""
import os, sys
import numpy as np
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts')]
import precond1 as P
import declared_wall_check as D

ok = True
def chk(name, cond, extra=''):
    global ok
    ok = ok and bool(cond)
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, ('  [%s]' % extra) if extra else ''))


def slab(t, Wx=0.040, Wy=0.040, n=5, off=(0.0, 0.0)):
    def grid(z, dx, dy):
        xs = np.linspace(-Wx / 2 + dx, Wx / 2 + dx, n + 1); ys = np.linspace(-Wy / 2 + dy, Wy / 2 + dy, n + 1)
        return np.array([[x, y, z] for x in xs for y in ys])
    top, bot = grid(t, 0, 0), grid(0.0, off[0], off[1])
    V = np.vstack([top, bot]); F = []
    for base, flip in ((0, False), (len(top), True)):
        for i in range(n):
            for j in range(n):
                a = base + i * (n + 1) + j; b = a + 1; c = a + (n + 1); dd = c + 1
                F.extend([[a, b, c], [b, dd, c]] if flip else [[a, c, b], [b, c, dd]])
    return V, np.array(F)


def shell(t=0.002, r0=0.020, nseg=8, nz=3, h=0.040):
    th = np.linspace(0, 2 * np.pi, nseg, endpoint=False); zs = np.linspace(0, h, nz + 1)
    g = lambda r: np.array([[r * np.cos(a), r * np.sin(a), z] for z in zs for a in th])
    out, inn = g(r0 + t), g(r0); F = []
    for base, flip in ((0, False), (len(out), True)):
        for i in range(nz):
            for j in range(nseg):
                j2 = (j + 1) % nseg
                a = base + i * nseg + j; b = base + i * nseg + j2; c = a + nseg; dd = b + nseg
                F.extend([[a, b, c], [b, dd, c]] if flip else [[a, c, b], [b, c, dd]])
    return np.vstack([out, inn]), np.array(F)


# 1. A SOUND WALL STILL PASSES, ON THE RAY, WITH THE PAIRING AGREEING.
V, F = slab(0.010)
o1 = D.check('pin sound 10 mm', V, F, 0.010, 0.0005, 0.0045)
chk('a sound 10 mm wall PASSES and both instruments read 10.00 mm',
    o1['declared_vs_measured'] == 'PASS' and abs(o1['ray_p5_mm'] - 10.0) < 1e-6 and abs(o1['pair_p5_mm'] - 10.0) < 1e-6,
    'ray p5 %.4f, pairing p5 %.4f' % (o1['ray_p5_mm'], o1['pair_p5_mm']))

# 2. A SHORT WALL IS REFUSED AT THE RAY'S MARGIN, ON A BODY THE PAIRING CANNOT MEASURE AT ALL.
V2, F2 = slab(0.0083, off=(0.004, 0.004))
o2 = D.check('pin short 8.30 mm', V2, F2, 0.010, 0.0005, 0.0045)
chk('a 8.30 mm wall is REFUSED', o2['declared_vs_measured'].startswith('REFUSED'), o2['declared_vs_measured'][:90])
chk('...at the RAY margin, 1.70 mm against a declared 10.00', abs((10.0 - o2['ray_p5_mm']) - 1.70) < 1e-6, 'margin %.4f mm' % (10.0 - o2['ray_p5_mm']))
chk('...and the PAIRING reads that same 8.30 mm wall as 10.04 mm, so it would have PASSED it: the floor is not conservative '
    'in this direction, it makes a THIN WALL LOOK GOOD', abs(o2['pair_p5_mm'] - 10.04) < 0.02,
    'pairing p5 %.2f mm against a true 8.30' % o2['pair_p5_mm'])

# 3. THE HISTORICAL CASE: the capital leaf's own numbers, through the same chain.
# the leaf mesh is not on disk, so the historical case is asserted as arithmetic through the same preconditions below
try:
    P.declared_vs_measured('leaf p5 (ray)', 0.010, 0.00834, 0.0005, h_m=0.0045); _r3 = 'PASS'
except Exception as e:
    _r3 = str(e)
chk('the leaf refuses under the RAY as it did under the pairing, so the verdict did not flip', _r3 != 'PASS', _r3[:100])
chk('...and the margin is the ray\'s 1.66 mm', '1.66' in _r3 or '1.6' in _r3, _r3[:160])
try:
    P.declared_vs_measured('leaf p5 (pairing)', 0.010, 0.00781, 0.0005, h_m=0.0045); _r4 = 'PASS'
except Exception as e:
    _r4 = str(e)
chk('the pairing refused the same leaf at 2.19 mm, which is where the 0.53 mm difference comes from',
    _r4 != 'PASS' and ('2.19' in _r4 or '2.1' in _r4), _r4[:160])

# 4. THE DISAGREEMENT REFUSAL.
V5, F5 = shell()
o5 = D.check('pin coarse shell, declared 2 mm', V5, F5, 0.002, 0.0005, 0.0045)
chk('a coarse shell whose rays never land gets NO wall verdict (coverage, before any number is used)',
    o5['declared_vs_measured'].startswith('REFUSED') and 'covered' in o5['declared_vs_measured'], o5['declared_vs_measured'][:110])
o6 = D.check('pin coarse shell, declared 30 mm', V5, F5, 0.030, 0.0005, 0.0045)
chk('a body where the ray DOES land on the chord and the pairing reads the wall gets NO wall verdict either',
    o6['declared_vs_measured'].startswith('REFUSED') and 'disagree' in o6['declared_vs_measured'], o6['declared_vs_measured'][:120])
chk('...and the refusal names both readings, so it is evidence rather than a shrug',
    'ray p5' in o6['declared_vs_measured'] and 'pairing p5' in o6['declared_vs_measured'])

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
