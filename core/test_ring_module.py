# ring_module: the count and the pitch once around a closed ring.  python3 core/test_ring_module.py
import os, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
import layout1 as L
ok = [0, 0]
def chk(name, cond, got=''):
    ok[0] += 1; ok[1] += bool(cond)
    print(('PASS ' if cond else 'FAIL ') + name + (('  ' + str(got)) if got != '' else ''))

# 1. the buildings builder's four twr1 drums, hand-checked against its own rows
rows = [(122.605, 41, 2.9904, 0.600, 'stretched'), (106.200, 35, 3.0343, 0.600, 'stretched'),
        (90.377, 30, 3.0126, 0.600, 'stretched'), (74.125, 24, 3.0000, 2.725, 'constant')]
for P, n, m, s, mode in rows:
    r = L.ring_module(P, 2.40, 0.60, 3.00)
    chk('P %.3f: n %d, module %.4f, seam %.3f, %s' % (P, n, m, s, mode),
        r['n'] == n and abs(r['module'] - m) < 5e-4 and abs(r['seam_pier'] - s) < 5e-4 and r['mode'] == mode,
        'n %d module %.4f seam %.3f %s' % (r['n'], r['module'], r['seam_pier'], r['mode']))

# 2. floor(perimeter/module) is one short wherever the residue is large: 122.605 / 3.00 = 40.87 -> floor 40, the rule says 41
chk('the count is one MORE than floor(P/module) here', int(122.605 // 3.0) == 40 and L.ring_module(122.605, 2.40, 0.60, 3.00)['n'] == 41)

# 3. an exact fit is unchanged by the rule: P = 40 x 3.00, module stays nominal, seam pier stays the normal pier
r = L.ring_module(120.0, 2.40, 0.60, 3.00)
chk('exact fit: n 40, module 3.0000, seam 0.600, no deviation', r['n'] == 40 and abs(r['module'] - 3.0) < 1e-12 and abs(r['seam_pier'] - 0.6) < 1e-12 and abs(r['dev']) < 1e-12, r)

# 4. the residue at the nominal module is what the fitted module absorbs: 122.605 -> 0.205 at nominal, 0.600 after fitting
r = L.ring_module(122.605, 2.40, 0.60, 3.00)
chk('the residue at nominal (0.205) becomes the normal pier (0.600) after fitting', abs(r['residue_at_nominal'] - 0.205) < 5e-4 and abs(r['seam_pier'] - 0.6) < 1e-9,
    'residue %.4f seam %.4f' % (r['residue_at_nominal'], r['seam_pier']))

# 5. the constant mode is entered exactly past the tolerance, not at it: 2 per cent is inside, 2.01 per cent is out
# (1.9 and 2.2, not 2.0 and 2.1: the exact 2.000 per cent case lands on 0.020000000000000018 in float, so a test written AT the
# boundary measures float rounding, not the rule. The rule itself is a plain comparison against tol and is not given an epsilon.)
inside = L.ring_module(24 * 3.0 * 1.019, 2.40, 0.60, 3.00)
outside = L.ring_module(24 * 3.0 * 1.022, 2.40, 0.60, 3.00)
chk('1.9 per cent stays stretched, 2.2 per cent goes constant', inside['mode'] == 'stretched' and outside['mode'] == 'constant',
    '%s / %s' % (inside['mode'], outside['mode']))

# 6. refusals: a ring too small for one element, and a non-positive module
for bad, why in (((1.0, 2.40, 0.60, 3.00), 'ring too small'), ((10.0, 2.40, 0.60, 0.0), 'module 0')):
    try:
        L.ring_module(*bad); chk('refused: ' + why, False, 'no error')
    except ValueError as e:
        chk('refused: ' + why, True, str(e)[:60])

print(('%d of %d pass' % (ok[1], ok[0])) if ok[1] == ok[0] else 'FAILURES')
