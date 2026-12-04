"""Draw a construction graph at tag level: boxes are element tags (with counts), arrows are relations (with counts),
instance sets hang off the elements they are bound to, and each proto is drawn as the stored geometry they reuse."""
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt

RELCOL = dict(connect='#444444', branch='#c0392b', attach='#2471a3', contain='#7d6608', support='#1e8449', align='#8e44ad')


def draw(g, path, title='', drop=('removed', 'swept')):
    tags = {}
    for n in g.nodes:
        if n.layer in drop: continue
        tags.setdefault(n.tag, dict(n=0, layer=n.layer, shape=n.shape)); tags[n.tag]['n'] += 1
    edges = {}
    for a, b, r in g.edges:
        na, nb = g.nodes[a], g.nodes[b]
        if na.layer in drop or nb.layer in drop: continue
        edges[(na.tag, nb.tag, r)] = edges.get((na.tag, nb.tag, r), 0) + 1
    inst = {k: v for k, v in g.instances.items() if len(v)}
    for k, v in inst.items():
        tags['<' + v.tag + '>'] = dict(n=len(v), layer='instances', shape='inst:' + v.proto)
        for h in np.unique(v.host):
            if h >= 0 and g.nodes[h].layer not in drop: edges[(g.nodes[h].tag, '<' + v.tag + '>', 'attach')] = edges.get((g.nodes[h].tag, '<' + v.tag + '>', 'attach'), 0) + int((v.host == h).sum())
    # layers by longest path (ignore self loops, break cycles)
    depth = {t: 0 for t in tags}
    for _ in range(len(tags)):
        for (a, b, r), c in edges.items():
            if a != b and depth[b] < depth[a] + 1 and depth[a] < len(tags): depth[b] = depth[a] + 1
    cols = {}
    for t, d in depth.items(): cols.setdefault(d, []).append(t)
    pos = {}
    W = max(len(v) for v in cols.values()); D = max(cols) + 1
    for d, ts in cols.items():
        for i, t in enumerate(sorted(ts, key=lambda t: -tags[t]['n'])): pos[t] = ((i + 0.5 - len(ts) / 2) * 3.4, -d * 2.2)
    fig, ax = plt.subplots(figsize=(max(9, W * 2.6), max(6, D * 1.9)))
    for (a, b, r), c in edges.items():
        (x0, y0), (x1, y1) = pos[a], pos[b]
        if a == b:
            ax.annotate('', xy=(x0 + 0.9, y0 + 0.3), xytext=(x0 + 0.9, y0 - 0.3), arrowprops=dict(arrowstyle='->', color=RELCOL[r], connectionstyle='arc3,rad=-1.8', lw=1.2))
            ax.text(x0 + 1.55, y0, '%s %d' % (r, c), fontsize=6.5, color=RELCOL[r], va='center')
        else:
            ax.annotate('', xy=(x1, y1 + 0.35), xytext=(x0, y0 - 0.35), arrowprops=dict(arrowstyle='->', color=RELCOL[r], lw=1.3, connectionstyle='arc3,rad=0.08'))
            ax.text((x0 + x1) / 2 + 0.1, (y0 + y1) / 2, '%s %d' % (r, c), fontsize=6.5, color=RELCOL[r], ha='left')
    for t, (x, y) in pos.items():
        info = tags[t]; fc = {'skeleton': '#d6eaf8', 'detail': '#d5f5e3', 'instances': '#fdebd0'}.get(info['layer'], '#eeeeee')
        ax.add_patch(plt.Rectangle((x - 1.2, y - 0.35), 2.4, 0.7, fc=fc, ec='#333', lw=1))
        ax.text(x, y + 0.08, t, ha='center', va='center', fontsize=8, weight='bold')
        ax.text(x, y - 0.17, '%s %s x%d' % (info['shape'], info['layer'], info['n']), ha='center', va='center', fontsize=6)
    ax.set_xlim(min(p[0] for p in pos.values()) - 2, max(p[0] for p in pos.values()) + 3); ax.set_ylim(min(p[1] for p in pos.values()) - 1, 1)
    ax.axis('off'); ax.set_title(title + '   (blue = skeleton layer, green = detail layer, orange = instance sets; arrows are relations)', fontsize=9)
    fig.tight_layout(); fig.savefig(path, dpi=110); plt.close(fig)
