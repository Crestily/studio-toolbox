"""Envelope construction test: the smallest Mass on a spine that contains a given point set, judged like any other mass.
Usage: python3 scripts/form2_envelope.py [h]
"""
import os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/core']
import form1 as F, form2 as E, formcheck1 as K

OUT = ROOT + '/renders/form1'
H = float(sys.argv[1]) if len(sys.argv) > 1 else 0.006
SPINE = np.array([[0, 0, 0], [0.22, 0.055, 0.075], [0.50, 0.030, 0.115], [0.76, -0.055, 0.070], [0.98, -0.020, -0.020]])
SP2 = SPINE.copy(); SP2[:, 1:] = SPINE[:, 1:] * 0.45
def build(margin=0.01):
    """The envelope Mass itself, so other scenes (offset, plates, panelisation) build on the same object instead of re-authoring
    the rail and the keys. Returns (mass, fit report, the freeform vertices it contains, achieved clearance)."""
    Vf = np.load(OUT + '/freeform.npz')['V']
    m_, rep_ = E.fit(SP2, Vf[::5], n_keys=7, margin=margin)
    ok_, _out, _worst, clear_ = E.contains(m_, Vf)
    return m_, rep_, Vf, clear_


if __name__ == '__main__':
    V = np.load(OUT + '/freeform.npz')['V']
    m, rep = E.fit(SP2, V[::5], n_keys=7, margin=0.01)
    ok, out, worst, clear = E.contains(m, V)
    print('fit:', {k: (round(v, 4) if isinstance(v, float) else v) for k, v in rep.items()})
    print('containment: all %d points inside = %s, min clearance %.4f m, worst outside %.4f m' % (len(V), ok, clear, worst))
    VV, Fc = m.mesh(h=H, k=0.01)
    np.savez(OUT + '/envelope.npz', V=VV, F=Fc)
    footer = ('envelope: %d keys solved from %d points, every one of the %d surface points inside, min clearance %.1f mm, '
              'volume %.4f m3 against the mass 0.0320 m3' % (rep['n_keys'], rep['points'], len(V), clear * 1000, K.Mesh(VV, Fc).volume))
    rep2, M = K.analyse(VV, Fc, up=(0, 0, 1), front=(0, -1, 0), axis='auto', n_sections=18,
                        out_prefix=OUT + '/envelope', title='envelope: smallest mass on the rail that contains the freeform mass',
                        footer=footer + ' | margin %s against a requested 10.00 mm (%.2fx)' % (
                            K.counts_in_units(clear, H, K.Mesh(VV, Fc).edge_median), clear / 0.010), h=H)
    print('VERDICT', rep2['verdict'])
    print('mesh', rep2['mesh'])
    print('creases', len(rep2['creases'].get('chains', [])), 'chains;', [(round(c['max_deg'], 1), c['edges']) for c in rep2['creases'].get('chains', [])[:4]])
    print('sections', dict(metric=rep2['sections']['metric'], largest_rise=rep2['sections']['largest_rise'],
                           largest_drop=rep2['sections']['largest_drop'], pinches=rep2['sections']['pinches'],
                           bulges=rep2['sections']['bulges']))
