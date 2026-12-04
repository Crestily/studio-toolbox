import json, re, os
ROWS = json.load(open('/tmp/bashw.json'))['rows']
W = re.compile(r"cat\s*(>>?)\s*'?([^\s'\"<>|]+)'?\s*<<\s*'?([A-Za-z_]+)'?\n(.*?)\n\3\s*(?:\n|$)", re.S)
CD = re.compile(r'^\s*cd\s+([^\s&;|]+)')
n = 0
for ts, text in ROWS:
    m = re.search(r'```json\n(.*)\n```', text, re.S)
    if not m: continue
    try: cmd = json.loads(m.group(1)).get('command','')
    except Exception: continue
    if not cmd: continue
    c = CD.search(cmd); cwd = c.group(1) if c else '/downloads/studio'
    for w in W.finditer(cmd):
        p = w.group(2)
        p = p if p.startswith('/') else os.path.join(cwd, p)
        if not p.startswith('/downloads'): continue
        os.makedirs(os.path.dirname(p) or '.', exist_ok=True)
        with open(p, 'a' if w.group(1) == '>>' else 'w') as fh: fh.write(w.group(4) + '\n')
        n += 1
print('writes', n)
for root, dirs, files in os.walk('/downloads/studio'):
    for f in sorted(files):
        p = os.path.join(root, f)
        print('%8d %s' % (os.path.getsize(p), p))
