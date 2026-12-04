"""Drop the recovered originals into /downloads/studio and wire in the real section_loft.

Usage: python3 drop_in.py            (idempotent; safe to re-run)
Reads any /downloads/studio_original_source*.zip and /downloads/studio_prewipe_listings*.zip,
copies every file to its original path under /downloads/studio/, and if a RECOVERED section_loft
listing exists, replaces core9.py's section_loft with that verbatim text.
"""
import glob, os, re, shutil, zipfile

STUDIO = '/downloads/studio'
os.makedirs(STUDIO, exist_ok=True)

def unzip_all(pattern, dest):
    n = 0
    for z in sorted(glob.glob(pattern)):
        d = os.path.join(dest, os.path.basename(z).replace('.zip', ''))
        os.makedirs(d, exist_ok=True)
        with zipfile.ZipFile(z) as zf:
            for m in zf.namelist():
                if m.endswith('/'):
                    continue
                out = os.path.join(d, m)
                os.makedirs(os.path.dirname(out), exist_ok=True)
                with zf.open(m) as src, open(out, 'wb') as dst:
                    shutil.copyfileobj(src, dst)
                n += 1
        print('unzipped %s -> %s (%d files)' % (z, d, n))
    return n

unzip_all('/downloads/studio_original_source*.zip', '/downloads/orig')
unzip_all('/downloads/studio_prewipe_listings*.zip', '/downloads/listings')

# 1. copy recovered sources to their original studio paths
copied = []
for root, dirs, files in os.walk('/downloads/orig'):
    for f in files:
        src = os.path.join(root, f)
        rel = os.path.relpath(src, os.path.join('/downloads/orig', os.listdir('/downloads/orig')[0])) \
            if os.listdir('/downloads/orig') else None
        if not rel or rel.startswith('..'):
            rel = f
        if rel.startswith('studio/'):
            rel = rel[len('studio/'):]
        dst = os.path.join(STUDIO, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(src):
            shutil.copy2(src, dst)
            copied.append((rel, os.path.getsize(dst)))
print('\nplaced %d files at their studio paths' % len(copied))
for r, s in copied:
    print('%8d  %s' % (s, r))

# 2. the real section_loft, verbatim from the RECOVERED listing
rec = glob.glob('/downloads/orig/**/section_loft*.txt', recursive=True) + \
      glob.glob('/downloads/listings/**/section_loft*.txt', recursive=True)
if rec:
    txt = open(rec[0]).read()
    m = re.search(r'def section_loft\(.*?(?=\n@tool|\ndef (?!section_loft)|\Z)', txt, re.S)
    if m:
        block = m.group(0).rstrip() + '\n'
        for target in ['/downloads/studio/core9.py']:
            if not os.path.exists(target):
                continue
            s = open(target).read()
            if 'def section_loft(' in s:
                i = s.index('def section_loft(')
                # back up to the decorator line
                j = s.rfind('@tool', 0, i)
                j = j if j != -1 else i
                k = s.index('\n@tool', i) if '\n@tool' in s[i:] else len(s)
                s = s[:j] + block + '\n' + s[k:]
                open(target, 'w').write(s)
                print('section_loft replaced from %s in %s' % (os.path.basename(rec[0]), target))
    else:
        print('WARNING: no def section_loft( found in %s' % rec[0])
else:
    print('no RECOVERED section_loft listing yet')

print('\n--- studio tree')
for root, dirs, files in os.walk(STUDIO):
    for f in sorted(files):
        p = os.path.join(root, f)
        print('%8d  %s' % (os.path.getsize(p), p.replace(STUDIO + '/', '')))
