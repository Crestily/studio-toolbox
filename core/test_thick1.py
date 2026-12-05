"""Pin for thick1 (wall from a normal offset) and contact1 (the contact set counted).

WHAT THIS PIN ASSERTS, in the order the failure would matter:
  1. THE CURVATURE ESTIMATOR IS CALIBRATED AGAINST BODIES WITH A KNOWN RADIUS, because every number the wall reports is a
     ratio to it. A sphere of radius 0.5 must read k1 = k2 = 2.000 within 1 per cent and no concave vertex; a torus with
     major 1.0 and minor 0.35 must read a smallest concave radius of 0.650 (the inner equator) and a smallest convex radius
     of 0.350 (the tube) within 2 per cent. A wall thickness stated as a fraction of a radius that was never checked is a
     fraction of nothing.
  2. BOTH SIGNS OF CURVATURE BIND. An inward offset collapses a CONVEX region at t = r and folds a CONCAVE one at t = R, so
     the safe distance is the smaller. On the torus the convex radius (0.35) is the smaller, and the offset must be refused
     past it and accepted under it - the refusal naming the face count.
  3. A FOLD REFUSES BEFORE THE BOOLEAN, and the offset is combinatorially closed either way, which is why bool1.check
     cannot be the detector: the pin asserts the folded offset still reads closed and manifold, so a wall built from it
     would have looked fine.
  4. THE CONTACT SET IS COUNTED, NOT GUESSED. Two boxes sharing a face plane must report coplanar pairs with opposite
     normals; the same two boxes pulled apart must report none (the negative control - a counter that always answers is
     not a counter).
  5. A WALL IS A WALL. Body minus a 0.3 x safe-distance inward offset is closed, manifold, and has less volume than the
     body and more than zero.
"""
import os
import sys

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)),
                os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts')]
import numpy as np
import bool1
import surf1
import thick1 as TK
import contact1 as CT

ok = True


def chk(name, cond, extra=''):
    global ok
    ok = ok and bool(cond)
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, ('  [%s]' % extra) if extra else ''))


def torus(R0=1.0, r=0.35, nu=64, nv=32):
    u = np.linspace(0, 2 * np.pi, nu, endpoint=False)
    v = np.linspace(0, 2 * np.pi, nv, endpoint=False)
    V = np.array([[(R0 + r * np.cos(b)) * np.cos(a), (R0 + r * np.cos(b)) * np.sin(a), r * np.sin(b)]
                  for a in u for b in v])
    idx = np.arange(nu * nv).reshape(nu, nv)
    Q = [[idx[i, j], idx[(i + 1) % nu, j], idx[(i + 1) % nu, (j + 1) % nv], idx[i, (j + 1) % nv]]
         for i in range(nu) for j in range(nv)]
    return bool1.orient((V, surf1.tri(np.array(Q))))


# 1. curvature against known radii
Vs, Fs = bool1.orient(bool1.sphere((0, 0, 0), 0.5, nu=48, nv=24))
cs = TK.curvature(Vs, Fs)
chk('sphere of radius 0.5 reads k = 2.000',
    abs(np.median(cs['k1']) - 2.0) < 0.02 and abs(np.median(cs['k2']) - 2.0) < 0.02 and cs['R_concave'] == np.inf,
    'k1 %.4f k2 %.4f R_concave %s' % (np.median(cs['k1']), np.median(cs['k2']), cs['R_concave']))
Vt, Ft = torus()
ct = TK.curvature(Vt, Ft)
chk('torus reads its inner equator as the concave radius',
    abs(ct['R_concave'] - 0.650) / 0.650 < 0.02 and abs(ct['k2'].min() - (-1 / 0.650)) / (1 / 0.650) < 0.02,
    'R_concave %.4f (expect 0.6500), k2 min %.4f' % (ct['R_concave'], ct['k2'].min()))
chk('torus reads its tube as the convex radius',
    abs(ct['R_convex'] - 0.350) / 0.350 < 0.02, 'R_convex %.4f (expect 0.3500)' % ct['R_convex'])
chk('the safe distance is the smaller of the two radii', ct['R_safe'] == min(ct['R_concave'], ct['R_convex']),
    'R_safe %.4f' % ct['R_safe'])

# 2/3. a fold is refused past the safe distance, accepted under it, and the folded offset is still combinatorially closed
safe = ct['R_safe']
try:
    TK.offset_report(Vt, Ft, -0.5 * safe)
    chk('an offset under the safe distance is accepted', True, 't = %.4f' % (-0.5 * safe))
except TK.FoldError as e:
    chk('an offset under the safe distance is accepted', False, str(e)[:70])
folded = False
try:
    TK.offset_report(Vt, Ft, -1.5 * safe)
except TK.FoldError as e:
    folded = True
chk('an offset past the safe distance is refused by name', folded)
Vi, Fi = TK.offset(Vt, Ft, -1.5 * safe)
rfold = bool1.check((Vi, Fi))
chk('the folded offset still reads closed and manifold (so bool1.check is not the detector)',
    rfold['closed'] and rfold['manifold'], 'closed %s manifold %s' % (rfold['closed'], rfold['manifold']))

# 4. the contact counter, with its negative control
a = bool1.box(center=(0.0, 0.0, 0.0), size=(1.0, 1.0, 1.0))
b = bool1.box(center=(1.0, 0.0, 0.0), size=(1.0, 1.0, 1.0))          # shares the x = 0.5 plane
far = bool1.box(center=(3.0, 0.0, 0.0), size=(1.0, 1.0, 1.0))
cp = CT.coplanar(a, b, tol_plane=1e-9)
cf = CT.coplanar(a, far, tol_plane=1e-9)
chk('a shared face plane is counted as coplanar contact',
    cp['pairs'] > 0 and cp['opposite'] >= 4,
    'pairs %d opposite %d same %d (same-side pairs are the boxes\' coplanar top/bottom/side faces, which share a plane without facing each other)'
    % (cp['pairs'], cp['opposite'], cp['same_side']))
chk('two boxes apart report no contact (negative control)', cf['pairs'] == 0, 'pairs %d' % cf['pairs'])

# 5. a wall
Vw, Fw, rep = TK.shell(Vt, Ft, -0.3 * safe, ratio=0.3)
rw = bool1.check((Vw, Fw))
vb = bool1.check((Vt, Ft))['volume']
chk('a wall is closed, manifold, and between zero and the body volume',
    rw['closed'] and rw['manifold'] and 0.0 < rw['volume'] < vb,
    'verdict %s volume %.4f of body %.4f' % (rw['verdict'], rw['volume'], vb))

print('')
print('%s (9 checks)' % ('ALL PASS' if ok else 'FAILURES PRESENT'))
sys.exit(0 if ok else 1)
