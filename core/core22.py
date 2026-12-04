"""core22: automatic fitting against measurable goals. General: any field, any goals, any parameters.

The point: a shape should not be nudged by hand. Say what must be measurable (a front and a back at a
height, a width, a depth), let a small coordinate search move the numbers that own those goals, and
measure again. Nothing here knows what the shape is.

  get_path / set_path(d, 'blend.2.part.at.0', v)     read and write a number inside a target dict
  numeric_params(target, specs)                      specs: [{path, lo, hi, step}] -> setters
  profile_at(field, z, ...)                          (front, back) of the surface at one height
  goal_error(field, goals)                           per-goal numbers and errors, and one total
  coordinate_fit(cost, params, rounds)               probe each parameter both ways, keep the better
"""
import numpy as np


def get_path(d, path):
    cur = d
    for k in path.split('.'):
        cur = cur[int(k)] if isinstance(cur, list) else cur[k]
    return cur


def set_path(d, path, v):
    keys = path.split('.')
    cur = d
    for k in keys[:-1]:
        cur = cur[int(k)] if isinstance(cur, list) else cur[k]
    k = keys[-1]
    if isinstance(cur, list):
        cur[int(k)] = v
    else:
        cur[k] = v


def numeric_params(target, specs):
    """A spec is {path, lo, hi, step}. Returns one entry per spec with a getter and a setter."""
    out = []
    for s in specs:
        out.append({'path': s['path'], 'lo': float(s.get('lo', -0.1)), 'hi': float(s.get('hi', 0.1)),
                    'step': float(s.get('step', 0.004)),
                    'get': (lambda p=s['path']: get_path(target, p)),
                    'set': (lambda v, p=s['path']: set_path(target, p, v))})
    return out


def profile_at(field, z, xr=(-0.170, 0.170, 0.0030), yr=(-0.150, 0.1501, 0.0100)):
    """The front and the back of the solid at one height, in metres. Rays are parallel and the scan is
    in metres, so the first and last solid column are the surface."""
    xs = np.arange(*xr); ys = np.arange(*yr)
    X, Y = np.meshgrid(xs, ys, indexing='ij')
    P = np.stack([X.ravel(), Y.ravel(), np.full(X.size, float(z))], 1)
    solid = (field(P) < 0).reshape(X.shape).any(axis=1)
    if not solid.any():
        return (np.nan, np.nan)
    x = xs[solid]
    return (float(x.min()), float(x.max()))


def goal_error(field, goals):
    """goals: [{z, front, back, weight}] with wants in metres. Any want left out is not measured.
    Returns (total, rows) where each row is (z, want_front, got_front, want_back, got_back, error)."""
    total = 0.0; rows = []
    for g in goals:
        f, b = profile_at(field, g['z'])
        wf, wb = g.get('front'), g.get('back')
        w = float(g.get('weight', 1.0))
        e = 0.0
        if wf is not None and np.isfinite(f): e += w * (f - wf) ** 2
        if wb is not None and np.isfinite(b): e += w * (b - wb) ** 2
        total += e
        rows.append((g['z'], wf, f, wb, b, e))
    return total, rows


def coordinate_fit(cost, params, rounds=4, verbose=True):
    """Probe every parameter up and down by its own step, keep whichever value lowers the cost, then
    halve every step and repeat. No gradients, no model: each parameter is a number with a range."""
    best = cost()
    hist = [best]
    for r in range(rounds):
        for p in params:
            v0 = p['get']()
            for sign in (1.0, -1.0):
                v = float(np.clip(v0 + sign * p['step'], p['lo'], p['hi']))
                if v == v0: continue
                p['set'](v)
                c = cost()
                if c < best - 1e-12:
                    best = c; v0 = v
                else:
                    p['set'](v0)
            p['step'] *= 0.5
        hist.append(best)
        if verbose: print('  round %d  cost %.6f' % (r + 1, best), flush=True)
    return best, hist
