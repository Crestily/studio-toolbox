"""Render the lamp's Completeness Gate table as one tall phone-width image (1080 px). Four columns: cell, state, value, conf.
Run: python3 scenes/complete1_image.py OUT.png"""
import os, sys
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', 'core'), HERE]
import complete1 as C
import complete1_lamp as L

F = '/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf'
def font(n, bold=False): return ImageFont.truetype(F % ('-Bold' if bold else ''), n)

COL = {'Rule Derived': ((214, 240, 220), (20, 100, 50), 'RULE'), 'Assumed': ((255, 232, 190), (150, 90, 0), 'GUESS'),
       'User Supplied': ((209, 226, 250), (20, 60, 140), 'USER'), 'Unresolved': ((250, 205, 205), (160, 20, 20), 'OPEN')}
NAME = {'open_closed': 'is the head open / closed', 'base.form': 'shape of the base', 'head.form': 'shape of the head', 'overall_reach': 'overall reach', 'joint_range': 'joint range'}
W, PAD, RH = 1080, 24, 54

def short(r):
    v = r['value']
    if isinstance(v, dict):
        if 'units' in v: return 'm, z up, x fwd'
        return ' '.join('%s %s' % (k, ('%.3g' % x) if isinstance(x, float) else x) for k, x in v.items() if k != 'note')
    if isinstance(v, float): return '%.3g' % v
    if isinstance(v, list): return '%g to %g rad' % tuple(v)
    s = str(v).split(' between')[0]
    return s if len(s) <= 24 else s[:23] + '.'

def main(out):
    T = C.table_for(L.LAMP); c = C.counts(T); qs = C.questions(T)
    ans = {'base.form': {('base', 'form'): 'flat disc'}, 'head.form': {('head', 'form'): 'cone shade'}, 'overall_reach': {('scope', 'overall_reach'): 0.6},
           'open_closed': {('head', 'open_closed'): 'open shell'}, 'joint_range': {('j_base', 'joint_range'): [0.0, 1.5]}}
    resolves = {}
    for q in qs:
        s = dict(L.LAMP); s['user'] = dict(ans[q['cell'] if q['dof'] == 'form' else q['dof']]); T1 = C.table_for(s)
        resolves[q['cell']] = sum(1 for k, r in T1.items() if T[k]['state'] == 'Unresolved' and r['state'] != 'Unresolved')
    groups = ['scope'] + list(L.LAMP['parts']) + list(L.LAMP['joints'])
    rows = []
    for g in groups:
        rows.append(('h', g))
        for dof in C.PART_DOFS + C.JOINT_DOFS + C.SCOPE_DOFS:
            if (g, dof) in T: rows.append(('r', g, dof, T[(g, dof)]))
    rm = C.roadmap(T); ce = C.ceiling(T)
    H = 950 + 44 * (len(rm['to write']) + len(rm['needs cases'])) + 90 + 190 + 60 + 46 * 0 + 70 * len(qs) // 1 + RH + sum(RH if r[0] == 'r' else 50 for r in rows) + 150
    im = Image.new('RGB', (W, H), (255, 255, 255)); d = ImageDraw.Draw(im); y = PAD
    d.text((PAD, y), 'Desk lamp: what the gate knows', font=font(40, True), fill=(20, 20, 20)); y += 66
    d.text((PAD, y), '%d cells: %d rule, %d guess, %d user, %d open' % (c['cells'], c['Rule Derived'], c['Assumed'], c['User Supplied'], c['Unresolved']), font=font(30), fill=(20, 20, 20)); y += 46
    d.text((PAD, y), 'Policy, not a measure: a guess turns green after %d clean cases on %d objects.' % (C.MIN_CASES, C.MIN_OBJECTS), font=font(26), fill=(90, 90, 90)); y += 40
    d.text((PAD, y), 'Sensitivity is predicted, not measured. One reader parsed the text.', font=font(26), fill=(90, 90, 90)); y += 60
    d.text((PAD, y), '%d QUESTIONS' % len(qs), font=font(32, True), fill=(160, 20, 20)); y += 50
    for q in qs:
        d.rounded_rectangle((PAD, y, W - PAD, y + 60), 10, fill=(250, 205, 205))
        d.text((PAD + 14, y + 12), '%s  (answering resolves %d)' % (NAME.get(q['cell'], NAME.get(q['dof'], q['dof'].replace('_', ' '))), resolves[q['cell']]), font=font(30, True), fill=(120, 10, 10)); y += 70
    y += 20
    xs = (PAD, 300, 450, W - 215)
    for x, t in zip(xs, ('cell', 'state', 'value / needs', 'evidence')):
        d.text((x, y), t, font=font(24, True), fill=(90, 90, 90))
    y += 40
    for r in rows:
        if r[0] == 'h':
            d.rectangle((0, y + 6, W, y + 46), fill=(40, 40, 50)); d.text((PAD, y + 10), r[1].upper(), font=font(28, True), fill=(255, 255, 255)); y += 50; continue
        row = r[3]; bg, fg, lab = COL[row['state']]
        d.rectangle((0, y, W, y + RH - 2), fill=bg)
        d.text((xs[0], y + 12), r[2].replace('open_closed', 'open / closed').replace('_', ' '), font=font(26), fill=(20, 20, 20))
        d.text((xs[1], y + 12), lab, font=font(26, True), fill=fg)
        if row['state'] == 'Unresolved':
            need = row.get('needs_rule') or ('waits on ' + row['blocked_by'][0].replace('_', ' ') if row.get('blocked_by') else '')
            d.text((xs[2], y + 14), need, font=font(22), fill=(130, 40, 40))
        else:
            d.text((xs[2], y + 12), short(row), font=font(24), fill=(20, 20, 20))
        ev = row['evidence'] or ''
        if row['state'] == 'Assumed':
            ev = '0 confirmed' if ev.startswith('0 confirmed') else ('guess-based' if ev == 'built on a guess' else ev.split(';')[0])
        if row['state'] != 'Unresolved':
            d.text((xs[3], y + 14), ev, font=font(22), fill=fg)
        y += RH
    for sec, lab in (('to write', 'RULES TO WRITE'), ('needs cases', 'RULES THAT NEED CASES')):
        y += 24
        d.text((PAD, y), '%s: cells each makes' % lab, font=font(28, True), fill=(20, 20, 20)); y += 38
        d.text((PAD, y), ('derivable, in order, no cell counted twice (sums to %d)' if sec == 'to write' else 'Rule Derived, in order, no cell counted twice (sums to %d)') % sum(e['n'] for e in rm[sec]), font=font(24), fill=(90, 90, 90)); y += 40
        for e in rm[sec]:
            d.text((PAD, y), '%d' % e['n'], font=font(28, True), fill=(20, 20, 20)); d.text((PAD + 70, y), e['rule'], font=font(28), fill=(20, 20, 20)); y += 44
    y += 30
    d.text((PAD, y), 'HOW THE TWO LISTS RELATE', font=font(28, True), fill=(20, 20, 20)); y += 40
    for line in ('The 16 is what remains if NO question is answered.', 'Answering a question fills its cells directly (USER)',
                 'and takes them out of the rules\' work. They are two', 'routes to the same cells. Do not add them.'):
        d.text((PAD, y), line, font=font(24), fill=(60, 60, 60)); y += 34
    y += 24
    d.text((PAD, y), 'WHO CAN CHANGE A GUESS', font=font(28, True), fill=(20, 20, 20)); y += 44
    for line, col, fn in (('A guess turns green only when he says', (20, 100, 50), font(28, True)), ('the value was right.', (20, 100, 50), font(28, True)),
                          ('The build can only take green away.', (160, 20, 20), font(28, True))):
        d.text((PAD, y), line, font=fn, fill=col); y += 40
    y += 14
    for line in ('Of the %d guesses, a build can:' % ce['total'], '  contradict cleanly: %d (closure, arm form)' % len(ce['clean']),
                 '  fail ambiguously: %d (layers, arm plane: they' % len(ce['ambiguous']), '    read a guess, so no rule is charged)',
                 '  do nothing: %d (no check exists)' % len(ce['none'])):
        d.text((PAD, y), line, font=font(24), fill=(60, 60, 60)); y += 34
    y += 14
    d.text((PAD, y), 'The %d with no channel either way are the type and' % len(ce['none']), font=font(24, True), fill=(160, 20, 20)); y += 34
    d.text((PAD, y), 'axis of all three joints. That is the mechanism of', font=font(24, True), fill=(160, 20, 20)); y += 34
    d.text((PAD, y), 'a desk lamp, and only he can settle it.', font=font(24, True), fill=(160, 20, 20)); y += 48
    for line in ('A build that agrees proves nothing: it followed the rule.', 'Every rule has 0 confirmed and 0 contradicted.',
                 'A table of guesses is the gate saying nothing has been', 'earned yet. It is not broken. Zero contradictions from',
                 'few builds is not a good record.'):
        d.text((PAD, y), line, font=font(24), fill=(60, 60, 60)); y += 34
    im.crop((0, 0, W, y + PAD)).save(out)
    print(out, im.crop((0, 0, W, y + PAD)).size)

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '/downloads/ugc/lamp_table.png')
