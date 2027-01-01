# -*- coding: utf-8 -*-
"""Диагностика lni-карты (cjass/pjass предпроверка). 04.11.
Проверяет верх/ılması ошибок, из-за которых препроцессор/линтер падают:
  - дубли функций и globals-объявлений по всему дереву trigger + map/war3map.j;
  - дисбаланс скобок по файлу (грубая эвристика stage_verify);
  - BOM, U+FFFD (битая кодировка), \t на языке wts;
  - битые ссылки нет; только структурные проблемы кода.
Запуск: py cjass_diag.py [путь к lni-карте] [--apply нет]
"""
import os, re, sys, io, glob

MAP = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') \
      else r'C:\w3x2lni_enUS_v2.7.2\ForestWarriors2'

FUNC = re.compile(r'\bfunction\s+([A-Za-z0-9_][A-Za-z0-9_]*)\s*')
GLBAL = re.compile(r'^\s*([A-Za-z_][A-Za-z0-9_]*)\s+([A-Za-z_][A-Za-z0-9_]*)\s*(=\S.*)?$')
EXEC = re.compile(r'^\s*endfunction\s*$')

def read(p):
    b = io.open(p, 'rb').read()
    bom = b.startswith(b'\xef\xbb\xbf')
    s = b.decode('utf-8', errors='replace')
    return s, bom, ('U+FFFD' in s)

def scan_file(p):
    s, bom, fffd = read(p)
    in_g = False
    b = 0
    dups, gnames, fnames, ends = [], [], [], 0
    line_bad = []
    for i, l in enumerate(s.replace('\r\n', '\n').split('\n'), 1):
        st = l.strip()
        if st == 'globals':
            in_g = True
        elif st == 'endglobals':
            in_g = False
        elif in_g:
            m = GLBAL.match(l)
            if m:
                gnames.append((m.group(2), i))
        elif st and not st.startswith('//'):
            fn = FUNC.match(st)
            if fn:
                fnames.append((fn.group(1), i))
            if st == 'endfunction':
                ends += 1
        b += l.count('(') - l.count(')')
        if st.count('"') % 2 == 1:
            line_bad.append((i, 'нечётные кавычки', st[:60]))
    return {'funcs': fnames, 'globs': gnames, 'endf': ends, 'bal': b,
            'bom': bom, 'fffd': fffd, 'quotes': line_bad, 'lines': s.count('\n') + 1}

paths = [os.path.join(MAP, 'map', 'war3map.j')]
for rp, ds, fs in os.walk(os.path.join(MAP, 'trigger')):
    for f in fs:
        if f.endswith('.j'):
            paths.append(os.path.join(rp, f))

allf, allg = {}, {}
worst = []
for p in paths:
    r = scan_file(p)
    base = os.path.relpath(p, MAP)
    tag = []
    if r['bal']:
        tag.append('скобки%+d' % r['bal'])
    if r['fffd']:
        tag.append('U+FFFD')
    if r['bom']:
        tag.append('BOM')
    if r['quotes']:
        tag.append('кавычки x%d' % len(r['quotes']))
    if tag:
        worst.append((base, tag))
    for n, i in r['funcs']:
        allf.setdefault(n, []).append((base, i))
    for n, i in r['globs']:
        allg.setdefault(n, []).append((base, i))

print('проверено файлов: %d' % len(paths))
print('\nфайлы с подозрениями:')
for b, t in worst[:30]:
    print('  %-30s %s' % (b, ', '.join(t)))
if not worst:
    print('  нет')

df = {k: v for k, v in allf.items() if len(v) > 1}
dg = {k: v for k, v in allg.items() if len(v) > 1}
print('\nдублей функций: %d' % len(df))
for k in sorted(df)[:15]:
    print('  ', k, '<-', ' | '.join('%s:%s' % x for x in df[k][:3]))
print('дублей globals: %d' % len(dg))
for k in sorted(dg)[:15]:
    print('  ', k, '<-', ' | '.join('%s:%s' % x for x in dg[k][:3]))
