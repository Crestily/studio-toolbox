"""python3 -m engine.run PROGRAM [out_prefix] [--struct] [--full]  : run a program, print the graph, write renders."""
import sys, os, time, json
import numpy as np
from . import run_program, load_program, realize
from . import geom
from .render import camera, render

def bounds(items):
    P = []
    for it in items:
        if it['kind'] == 'tris': P += [it['V'].min(0), it['V'].max(0)]
        elif it['kind'] == 'lines': P += [it['A'].min(0), it['B'].max(0), it['A'].max(0), it['B'].min(0)]
        elif it['kind'] == 'inst':
            sel = it['M'][::max(1, len(it['M']) // 2000)]; P += [sel[:, :3, 3].min(0) - 0.2, sel[:, :3, 3].max(0) + 0.2]
    P = np.array(P); return P.min(0), P.max(0)

def main():
    a = [x for x in sys.argv[1:] if not x.startswith('--')]; flags = [x for x in sys.argv[1:] if x.startswith('--')]
    prog = load_program(a[0]); out = a[1] if len(a) > 1 else 'engine/renders/' + os.path.splitext(os.path.basename(a[0]))[0]
    os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    t0 = time.time(); g = run_program(prog); print('graph built %.1fs' % (time.time() - t0)); print(g.describe())
    pts = [n.o for n in g.nodes if n.layer in ('skeleton', 'detail')] + [n.end for n in g.nodes if n.layer in ('skeleton', 'detail') and n.shape == 'seg']
    if pts:
        pa = np.array(pts); lo_, hi_ = pa.min(0), pa.max(0); ext = hi_ - lo_
        g.bounds = dict(lo=lo_.round(2).tolist(), hi=hi_.round(2).tolist(), size=ext.round(2).tolist(), centre_xy=((lo_ + hi_)[:2] / 2).round(2).tolist(), max_horizontal=float(max(ext[0], ext[1])), height=float(ext[2]))
        print('BOUNDS (skeleton+detail elements, before instances): size %s  max horizontal %.2f  height %.2f' % (g.bounds['size'], g.bounds['max_horizontal'], g.bounds['height']))
    if 'plane' in prog:
        z0 = prog['plane']['z']; N = g.nodes; kids = {}
        for n in N:
            if n.layer in ('skeleton', 'swept') and n.shape == 'seg': kids.setdefault(n.parent, []).append(n.id)
        print('PLANE z=%.2f  per chain (tag, chain top id, length, fraction below plane, max height above plane)' % z0)
        for tag in sorted(set(n.tag for n in N if n.layer == 'skeleton' and n.shape == 'seg')):
            ids = [n.id for n in N if n.tag == tag and n.layer == 'skeleton' and n.shape == 'seg']
            tops = [i for i in ids if N[i].parent < 0 or N[N[i].parent].tag != tag]
            if tag not in prog['plane'].get('report_tags', [tag]) or len(tops) > 40: continue
            for t in tops:
                st_, tot, below, hmax = [t], 0.0, 0.0, -1e9
                while st_:
                    i = st_.pop(); nd = N[i]; za_, zb_ = nd.o[2] - z0, nd.end[2] - z0; L = float(np.linalg.norm(nd.U)); tot += L
                    below += L * (0.0 if min(za_, zb_) >= 0 else 1.0 if max(za_, zb_) <= 0 else (-min(za_, zb_)) / abs(zb_ - za_)); hmax = max(hmax, za_, zb_)
                    st_ += [k for k in kids.get(i, []) if N[k].tag == tag]
                print('  %-8s #%-5d len %.2f below %.0f%% max_h %.2f' % (tag, t, tot, 100 * below / max(tot, 1e-9), hmax))
    g.save(out + '_graph')
    import traceback
    try:
        from .draw import draw; draw(g, out + '_graph.png', os.path.basename(a[0]))
    except Exception: traceback.print_exc()
    look = {k: tuple(v) for k, v in prog.get('look', {}).items()}
    CLAY = (0.66, 0.66, 0.65)
    if '--clay' in flags: look = {k: CLAY for k in look}; prog = dict(prog, color_by=None)      # clay: one grey albedo for every tag, no colour columns
    views = prog.get('views', {'three4': dict(az=35, el=10)})
    for mode in (['struct'] if '--struct' in flags else []) + (['full'] if '--full' in flags else []):
        geom.FACET = float(prog.get('facet', 0.0)); geom.MAX_SIDES = int(prog.get('max_sides', 24))
        t0 = time.time(); items = realize(g, mode, prog.get('realize'), plane=prog.get('plane')); print(mode, 'realised %.1fs' % (time.time() - t0), [(i['kind'], i['tag']) for i in items][:12])
        lo, hi = bounds(items)
        for vn, v in views.items():
            cam = camera(lo, hi, v.get('az', 35), v.get('el', 10), 1.0)
            t0 = time.time(); img = render(items, cam, v.get('W', 900), v.get('H', 900), look, ss=v.get('ss', 1), color_by=prog.get('color_by'), line_scale=v.get('line_scale', 1.0), ground=None)
            tmp = '%s_%s_%s%s.tmp.png' % (out, mode, vn, '_clay' if '--clay' in flags else ''); img.save(tmp)
            import hashlib; h = hashlib.sha256(open(tmp, 'rb').read()).hexdigest()[:8]; fin = '%s_%s_%s%s_%s.png' % (out, mode, vn, '_clay' if '--clay' in flags else '', h)    # never reuse a name: the file bytes name the file
            os.replace(tmp, fin); print('wrote %s %.1fs' % (fin, time.time() - t0))
main()
