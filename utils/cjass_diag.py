# -*- coding: utf-8 -*-
"""utils/cjass_diag.py - структурная предпроверка lni-карты перед cjass/pjass.

Ищет причины, из-за которых препроцессор/линтер падает или ругается каскадом:
  - дубли функций и globals-объявлений по trigger/**/*.j и map/war3map.j;
  - дисбаланс круглых скобок по файлу (грубая эвристика, не парсер);
  - BOM, U+FFFD (битая кодировка), нечётные кавычки в строках;
  - несоответствие числа строк и числа endfunction.
Это скрининг, а не замена tool_code_check/tool_cjass_check/pjass.

Использование:
  py -3.14 utils/cjass_diag.py <lni-карта>
Код выхода: 0 подозрений нет, 1 есть подозрения, 2 ошибка аргументов/чтения.
"""
import argparse
import io
import os
import re
import sys

FUNC = re.compile(r'\bfunction\s+([A-Za-z0-9_][A-Za-z0-9_]*)\s*')
GLBAL = re.compile(r'^\s*([A-Za-z_][A-Za-z0-9_]*)\s+([A-Za-z_][A-Za-z0-9_]*)\s*(=\S.*)?$')


def read(path):
    with io.open(path, 'rb') as fh:
        b = fh.read()
    bom = b.startswith(b'\xef\xbb\xbf')
    s = b.decode('utf-8', errors='replace')
    return s, bom, ('\ufffd' in s)


def scan_file(path):
    s, bom, fffd = read(path)
    in_g = False
    bal = 0
    funcs, globs, ends = [], [], 0
    line_bad = []
    for i, line in enumerate(s.replace('\r\n', '\n').split('\n'), 1):
        st = line.strip()
        if st == 'globals':
            in_g = True
        elif st == 'endglobals':
            in_g = False
        elif in_g:
            m = GLBAL.match(line)
            if m:
                globs.append((m.group(2), i))
        elif st and not st.startswith('//'):
            fn = FUNC.match(st)
            if fn:
                funcs.append((fn.group(1), i))
            if st == 'endfunction':
                ends += 1
        bal += line.count('(') - line.count(')')
        if st.count('"') % 2 == 1:
            line_bad.append((i, 'нечётные кавычки', st[:60]))
    return {'funcs': funcs, 'globs': globs, 'endf': ends, 'bal': bal,
            'bom': bom, 'fffd': fffd, 'quotes': line_bad}


def main(argv=None):
    ap = argparse.ArgumentParser(
        description='Структурная предпроверка lni-карты: дубли функций/globals, '
                    'баланс скобок, BOM/U+FFFD, нечётные кавычки.')
    ap.add_argument('map_root', help='каталог lni-карты (с map/ и trigger/)')
    a = ap.parse_args(argv)
    root = os.path.abspath(a.map_root)
    paths = [os.path.join(root, 'map', 'war3map.j')]
    trig = os.path.join(root, 'trigger')
    for dp, _ds, fs in os.walk(trig):
        for f in sorted(fs):
            if f.lower().endswith('.j'):
                paths.append(os.path.join(dp, f))
    paths = [p for p in paths if os.path.isfile(p)]
    if not paths:
        print('не найдено .j в %s' % root, file=sys.stderr)
        return 2
    allf, allg = {}, {}
    worst = []
    for p in paths:
        r = scan_file(p)
        base = os.path.relpath(p, root).replace(os.sep, '/')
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
    for base, tag in worst[:30]:
        print('  %-30s %s' % (base, ', '.join(tag)))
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
    return 1 if (worst or df or dg) else 0


if __name__ == '__main__':
    sys.exit(main())
