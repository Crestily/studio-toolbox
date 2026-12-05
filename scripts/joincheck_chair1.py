"""Seat/back junction from the REAL exported bodies in data/desk_chair (not rebuilt): pairs seat-back, seat-spine, spine-back, both
directions. Prints one refinement table per direction through rows_table (identical levels collapse to one row with a note, and every
min|d| is labelled MEASURED or BOUND). With an argument, also writes the both-directions markdown table the chair spec should carry.
"""
import sys, numpy as np
sys.path[:0] = ['core']
import joincheck1 as J, joincheck_mesh1 as M
D = 'data/desk_chair/'
def ld(n):
    z = np.load(D + n + '.npz'); return z['V'], z['F']
PAIRS = [('seat', 'back'), ('seat', 'spine'), ('spine', 'back')]
DIRS = PAIRS + [(b, a) for a, b in PAIRS]
rows_md = []
for a, b in DIRS:
    rows = M.mesh_join_report(*ld(a), *ld(b), levels=3)
    verdict, ratio = J.classify(rows)
    for line in M.rows_table(rows, name='%s -> %s  VERDICT %s' % (a, b, verdict)):
        print(line, flush=True)
    f = rows[-1]
    label = 'MEASURED' if f['valid'] else 'BOUND'
    rows_md.append(dict(pair='%s / %s' % (a, b), direction='%s -> %s' % (a, b), verdict=verdict,
                        mind=f['mind'], label=label, flips=[r['flips'] for r in rows],
                        edges=[None if r['h'] is None else round(1000 * r['h'], 2) for r in rows],
                        psi=f.get('psi'), pctl=f.get('nu_pctl'), f120=f.get('frac_nu_gt120'), f60=f.get('frac_nu_lt60'),
                        where=f['where'], identical=all(r['mind'] == rows[0]['mind'] and r['flips'] == rows[0]['flips'] for r in rows)))
if len(sys.argv) > 1:
    L = []
    L.append('# Seat assembly junctions, both directions, from the exported bodies at HEAD')
    L.append('')
    L.append('Instrument: core/joincheck_mesh1.py (A\'s own surface triangles within 30 mm of B, midpoint-subdivided three times;')
    L.append('phi_B = signed distance to B\'s mesh; a FLIP is an A edge whose ends straddle phi_B = 0; nu is the unfolded angle')
    L.append('between outward normals at the flip edge: 0 smooth, 180 antiparallel crevice). Driver: scripts/joincheck_chair1.py.')
    L.append('Bodies: data/desk_chair/{seat,spine,back}.npz at HEAD, not rebuilt here.')
    L.append('')
    L.append('## The table')
    L.append('')
    L.append('| pair | direction | verdict | min\\|d\\| (mm) | that number is | flips per level | edge (mm) per level | psi (deg) | nu pctl 5/25/50/75/95 (deg) | frac nu>120 | frac nu<60 |')
    L.append('|---|---|---|---|---|---|---|---|---|---|---|')
    for r in rows_md:
        L.append('| %s | %s | %s | %.3f | %s | %s | %s | %s | %s | %s | %s |' % (
            r['pair'], r['direction'], r['verdict'], r['mind'], r['label'], '/'.join(str(x) for x in r['flips']),
            '/'.join('-' if e is None else ('%.2f' % e) for e in r['edges']),
            '-' if r['psi'] is None else '%.1f' % r['psi'],
            '-' if not r['pctl'] else str(r['pctl']).replace(' ', ''),
            '-' if r['f120'] is None else r['f120'], '-' if r['f60'] is None else r['f60']))
    L.append('')
    L.append('## What the labels mean')
    L.append('')
    L.append('MEASURED: candidate triangles were found, so min|d| is a surface distance sampled at that level, and it moves with')
    L.append('refinement. BOUND: no candidate triangles were found in the 30 mm band, so min|d| is the exact distance from the A')
    L.append('vertex nearest B taken over the WHOLE body - an upper bound by vertex sampling, not a surface distance, and refining')
    L.append('does not improve it. A pair labelled BOUND reads the same at all three levels because it is ONE number, not three')
    L.append('refinements; the table says so rather than showing three rows that look like agreement.')
    L.append('')
    L.append('A gap between two bodies is a BOUND until both directions agree on it: the two directions reach the closest point on')
    L.append('different grids, so one direction alone can read high (core/test_joincheck1.py pins the case: A->B reads 21.69 mm at')
    L.append('1 mm against a true 20.0).')
    L.append('')
    L.append('The seat-back pair is the case where BOTH directions agree and the number is still a BOUND: 96.966 and 96.965 mm,')
    L.append('one micrometre apart, each taken from the other body nearest vertex. Agreement rules out one direction sampling')
    L.append('artefact; it does not make the quantity a surface distance, and the true surface-to-surface distance can only be')
    L.append('SMALLER. What is certain about this pair needs no distance at all: neither body has a single triangle within 30 mm')
    L.append('of the other, in either direction, so the seat and the back do not meet and are joined only through the spine.')
    L.append('')
    L.append('nu is BIMODAL at both spine junctions, so its median is not a summary: the percentiles and the two fractions carry the')
    L.append('shape. psi is the folded angle (0-90), nu the unfolded one; only nu can see the crevice side.')
    open(sys.argv[1], 'w').write('\n'.join(L) + '\n')
    print('\nwrote %s' % sys.argv[1])
