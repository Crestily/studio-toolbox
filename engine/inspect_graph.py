"""Per-node inspector over a saved graph.  python3 -m engine.inspect_graph PREFIX node ID | reports | tag TAG | order TAG PROP
PREFIX = engine/renders/<name>_graph  (reads .json and _sets.npz)."""
import sys, json, collections
import numpy as np

def load(prefix):
    g = json.load(open(prefix + '.json'))
    try: s = np.load(prefix + '_sets.npz')
    except Exception: s = {}
    return g, s

def node(g, s, i):
    n = g['nodes'][i]
    print(f"node {i}: tag={n['tag']} layer={n['layer']} shape={n['shape']} parent={n.get('parent', -1)}")
    print("  frame o=%s U=%s r0/r1=%s/%s" % (n['o'], n['U'], n.get('r0'), n.get('r1')))
    print("  props:", n.get('props', {}))
    kids = [e for e in g['edges'] if e[0] == i]; ups = [e for e in g['edges'] if e[1] == i]
    print("  out:", collections.Counter((g['nodes'][e[1]]['tag'], e[2]) for e in kids).most_common(), " in:", collections.Counter((g['nodes'][e[0]]['tag'], e[2]) for e in ups).most_common())
    print("  emitted children ids:", [e[1] for e in kids][:20])
    for k, v in g['instance_sets'].items():
        h = s[k + '.host'] if k + '.host' in getattr(s, 'files', []) else np.array([])
        m = np.where(h == i)[0]
        if len(m): print(f"  instances in '{k}' (proto {v['proto']}): {len(m)} ids {m[:10].tolist()}")
    hits = [r for r in g['reports'] if i in (r.get('failed_ids') or []) or i in (r.get('ids') or [])]
    for r in hits: print("  REPORT:", {k: r[k] for k in r if k not in ('failed_ids', 'ids')})
    if not hits: print("  no constraint report names this node")

def reports(g):
    if not g['reports']: print("no reports")
    for r in g['reports']:
        print({k: (v if not isinstance(v, list) or len(v) < 8 else f"[{len(v)} ids, first {v[:5]}]") for k, v in r.items()})

def main():
    a = sys.argv[1:]
    g, s = load(a[0]); cmd = a[1]
    if cmd == 'node': node(g, s, int(a[2]))
    elif cmd == 'reports': reports(g)
    elif cmd == 'tag':
        ns = [n for n in g['nodes'] if n['tag'] == a[2]]
        print(len(ns), 'nodes; layers', collections.Counter(n['layer'] for n in ns)); print('first ids', [n['id'] for n in ns[:10]])
    elif cmd == 'order':
        c = collections.Counter(n.get('props', {}).get(a[3]) for n in g['nodes'] if n['tag'] == a[2] and n['layer'] == 'skeleton')
        print(sorted(c.items(), key=lambda x: str(x[0])))

if __name__ == '__main__': main()
