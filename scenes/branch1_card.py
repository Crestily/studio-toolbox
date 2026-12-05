"""The catalogue geometry card: the numbers a catalogue entry carries beside the picture, all measured from the build.

python3 scenes/branch1_card.py [--json /tmp/branch1_card.json]

Height, crown spread, crown base height and trunk diameter at breast height, each as an absolute value and as a fraction
of height, plus the branch census. Every number is geometry; no reference photograph is involved, and the thresholds used
to define crown base and spread are printed with the numbers so the reader knows what was measured.
"""
import os, sys, json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, 'core'), os.path.join(ROOT, 'subjects')]

SPREAD_FRAC = 0.20      # a slice counts as crown once its radius exceeds this share of the widest slice
DBH_Z = 1.30            # breast height, metres
SLAB = 0.10             # slice thickness for the radial profile


def main():
    import branch1_tree as M
    kinds = [k for k in M.MESHES if k not in ('ground', 'collar')]
    P = np.vstack([M.MESHES[k][0] for k in kinds])
    z0, z1 = float(P[:, 2].min()), float(P[:, 2].max())
    H = z1 - z0
    r = np.hypot(P[:, 0], P[:, 1])
    # radial profile: the widest material in each slab, and where the crown begins
    zs = np.arange(z0, z1 + SLAB, SLAB)
    prof = []
    for z in zs:
        m = (P[:, 2] >= z) & (P[:, 2] < z + SLAB)
        prof.append(float(r[m].max()) if m.any() else 0.0)
    prof = np.array(prof)
    rmax = float(prof.max())
    above = np.where(prof > SPREAD_FRAC * rmax)[0]
    crown_base = float(zs[above[0]]) - z0 if len(above) else float('nan')
    spread = 2.0 * rmax
    # trunk diameter at breast height, from the trunk's own mesh
    stem = M.MESHES.get('stem', (np.zeros((0, 3)), np.zeros((0, 3), int)))[0]
    sm = np.abs(stem[:, 2] - DBH_Z) < 0.06
    dbh = 2.0 * float(np.hypot(stem[sm, 0], stem[sm, 1]).max()) if sm.any() else float('nan')
    kids = {}
    for b in range(len(M.NET.branches)):
        p = int(M.NET.bparent[b])
        if p >= 0:
            kids[p] = kids.get(p, 0) + 1
    term = [b for b in range(len(M.NET.branches)) if not kids.get(b, 0)]
    short = [b for b in term if len(M.NET.branches[b]['path']) == 1]
    card = dict(height_m=round(H, 2), spread_m=round(spread, 2), spread_over_height=round(spread / H, 3),
                crown_base_m=round(crown_base, 2), crown_base_over_height=round(crown_base / H, 3),
                dbh_m=round(dbh, 3), dbh_over_height=round(dbh / H, 4),
                branches=len(M.NET.branches), terminal=len(term), short_shoots=len(short),
                nodes=int(M.NET.n), spread_frac_rule=SPREAD_FRAC, slab_m=SLAB, dbh_z=DBH_Z)
    print('CARD  height %.2f m  spread %.2f m (%.3f H)  crown base %.2f m (%.3f H)  dbh %.3f m (%.4f H)'
          % (H, spread, spread / H, crown_base, crown_base / H, dbh, dbh / H))
    print('      branches %d, terminal %d (short shoots %d), nodes %d; crown base = lowest slab whose radius exceeds '
          '%.2f of the widest, slab %.2f m; dbh at %.2f m' % (card['branches'], card['terminal'], card['short_shoots'],
          card['nodes'], SPREAD_FRAC, SLAB, DBH_Z))
    out = '/tmp/branch1_card.json'
    if '--json' in sys.argv:
        out = sys.argv[sys.argv.index('--json') + 1]
    json.dump(card, open(out, 'w'))
    # beside the pictures, so a plate can never read a card from a different run
    _rd = os.path.join(ROOT, 'renders', 'branch1')
    if os.path.isdir(_rd):
        json.dump(card, open(os.path.join(_rd, 'card.json'), 'w'), indent=1)
    print('      wrote %s' % out)


if __name__ == '__main__':
    main()
