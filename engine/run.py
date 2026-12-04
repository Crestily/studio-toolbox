"""python3 -m engine.run PROGRAM [out_prefix] [--struct] [--full]  : run a program, print the graph, write renders."""
import sys, os, time, json
import numpy as np
from . import run_program, load_program, realize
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
    g.save(out + '_graph')
    from .draw import draw; draw(g, out + '_graph.png', os.path.basename(a[0]))
    look = {k: tuple(v) for k, v in prog.get('look', {}).items()}
    views = prog.get('views', {'three4': dict(az=35, el=10)})
    for mode in (['struct'] if '--struct' in flags else []) + (['full'] if '--full' in flags else []):
        t0 = time.time(); items = realize(g, mode, prog.get('realize')); print(mode, 'realised %.1fs' % (time.time() - t0), [(i['kind'], i['tag']) for i in items][:12])
        lo, hi = bounds(items)
        for vn, v in views.items():
            cam = camera(lo, hi, v.get('az', 35), v.get('el', 10), 1.0)
            t0 = time.time(); img = render(items, cam, v.get('W', 900), v.get('H', 900), look, ss=v.get('ss', 1), color_by=prog.get('color_by'), line_scale=v.get('line_scale', 1.0), ground=None)
            img.save('%s_%s_%s.png' % (out, mode, vn)); print('wrote %s_%s_%s.png %.1fs' % (out, mode, vn, time.time() - t0))
main()
