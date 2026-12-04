"""Bit-exact regression for sweep_field / skin1 before and after a change to either. python3 scripts/regress_sweep.py save|check [file]
Evaluates fixed point sets on: the horse skeleton (skin1), shape= D section, round/flat caps, roll, pieces, non-smooth lookup."""
import os, sys, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
import core41 as C, skin1 as S
def cases():
    out = {}
    rng = np.random.default_rng(1)
    import skin_horse as H
    net = S.Network(H.bones(), h=0.01)
    if net is not None:
        lo, hi = net.bounds(); Q = lo + rng.random((20000, 3)) * (hi - lo); out['horse'] = net.field(Q)
    D = lambda t: np.where(np.cos(t) < -0.6, -0.6 / np.minimum(np.cos(t), -1e-9), 1.0)
    poly = C.section_polygon(D, 96); sec = lambda u: (0.05 + 0.02 * u, 0.04 + 0.0 * u, 2.0 + 0.5 * u, 0.003 * u, 0.0 * u)
    ctrl = [(0, 0, 0), (0.15, 0.03, 0.02), (0.3, 0, 0)]; Q = rng.random((30000, 3)) * [0.5, 0.25, 0.25] - [0.1, 0.12, 0.12]
    for name, kw in dict(flat={}, round=dict(cap='round', cap_depth=0.8), shape=dict(shape=poly), shape_round=dict(cap='round', shape=poly),
                         roll=dict(roll=lambda u: 2.0 * u), pieces=dict(pieces=3), integer=dict(smooth_lookup=False)).items():
        f = C.sweep_field(ctrl, sec, ds=0.004, up=(0, 0, 1), **kw); out[name] = f(Q); out[name + '_phi'] = f.coords(Q)[1]
    return out
if __name__ == '__main__':
    mode = sys.argv[1]; path = sys.argv[2] if len(sys.argv) > 2 else '/tmp/regress_sweep_base.npz'
    r = cases()
    if mode == 'save': np.savez(path, **r); print('saved', len(r), 'arrays to', path)
    else:
        b = np.load(path); bad = 0
        for k in r:
            same = k in b and r[k].shape == b[k].shape and np.array_equal(r[k], b[k])
            md = float(np.abs(r[k] - b[k]).max()) if k in b and r[k].shape == b[k].shape else float('nan')
            print('%-12s %s  max|diff| %.3g' % (k, 'IDENTICAL' if same else 'CHANGED', md)); bad += (not same)
        print('RESULT', 'all identical' if not bad else '%d CHANGED' % bad); sys.exit(1 if bad else 0)
