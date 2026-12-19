# -*- coding: utf-8 -*-
"""Тесты tool_then_fix (20.12: if/elseif без then и многострочные условия).

Запуск: py -3.14 tests/test_then_fix.py — коды 0/1. Офлайн.
"""
import io
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tool_then_fix as ttf  # noqa: E402

FAILED = []


def check(name, cond, detail=''):
    if cond:
        print('ok   %s' % name)
    else:
        FAILED.append(name)
        print('FAIL %s %s' % (name, detail))


def _write(p, text, bom=False):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    data = text.encode('utf-8')
    if bom:
        data = b'\xef\xbb\xbf' + data
    io.open(p, 'wb').write(data)


def main():
    tmp = tempfile.mkdtemp(prefix='then_fix_test_')
    try:
        # A. analyze_text: if без then, elseif без then, многострочное
        src = ('function F takes boolean a returns nothing\n'
               '    if a\n'
               '        call X()\n'
               '    elseif b\n'
               '        call Y()\n'
               '    endif\n'
               'endfunction\n')
        f, e = ttf.analyze_text(src)
        kinds = [(x[0], x[1], x[2]) for x in f]
        check('A1 найдены if и elseif без then (строки 2 и 4)',
              kinds == [(2, 'missing_then', 'if'),
                        (4, 'missing_then', 'elseif')], repr(kinds))
        check('A2 две правки вставки then', len(e) == 2)
        new, _ = ttf.analyze_text(src.replace('if a\n', 'if a then\n')
                                  .replace('elseif b\n', 'elseif b then\n'))
        check('A3 после вставки then находок нет', new == [])

        multi = ('function F takes unit u returns nothing\n'
                 '    if A(u) /*\n'
                 '    */ and B(u) then\n'
                 '        call Action()\n'
                 '    endif\n'
                 'endfunction\n')
        fm, em = ttf.analyze_text(multi)
        check('B1 многострочное условие найдено',
              len(fm) == 1 and fm[0][1] == 'multiline_then'
              and 'then на строке 3' in fm[0][4], repr(fm))
        check('B2 правка — сборка условия в одну строку',
              len(em) == 1 and em[0][2]
              == '    if A(u) and B(u) then')
        check('B3 блок-комментарий с текстом — вручную',
              ttf.analyze_text(
                  'if a /* old */\nand b then\n')[0][0][1] == 'manual')
        check('B4 код после then — вручную',
              ttf.analyze_text('if a then call X()\nendif\n')[0][0][1]
              == 'code_after_then')
        check('B5 Zinc и CJass с { не трогаются',
              ttf.analyze_text('//! zinc\nif (a) {\n}\n//! endzinc\n'
                               'if (b)\n{\n}\n')[0] == [])

        # C. E2E: map-lni, Disab пропускается, отчёт не пишет, --fix
        #    пишет с бэкапом, CRLF/BOM сохраняются
        mp = os.path.join(tmp, 'map_lni')
        cat = ('H: заголовок\nCat: Категория\n    A: A\n    B: B\n'
               '        Disab\n')
        _write(os.path.join(mp, 'trigger', 'catalog.lml'), cat)
        pa = os.path.join(mp, 'trigger', 'Cat', 'A.j')
        pb = os.path.join(mp, 'trigger', 'Cat', 'B.j')
        src_a = ('function A takes boolean x returns nothing\r\n'
                 '    if x\r\n'
                 '        call DoNothing()\r\n'
                 '    endif\r\n'
                 'endfunction\r\n')
        _write(pa, src_a, bom=True)
        _write(pb, 'function B takes boolean x returns nothing\n'
                   '    if x\n'
                   '    endif\n'
                   'endfunction\n')
        out = []
        rc = ttf.process_path(mp, do_fix=False, out=out.append)
        check('C1 отчёт: нашёл только активный A.j, Disab пропущен',
              rc == 0 and any('A.j:2' in s for s in out)
              and not any('B.j:' in s for s in out)
              and any('отключённых (Disab) пропущено: 1' in s
                      for s in out), '\n'.join(out))
        check('C2 отчёт файл не менял',
              io.open(pa, 'rb').read()[:3] == b'\xef\xbb\xbf'
              and io.open(pa, 'rb').read()[3:].decode('utf-8') == src_a)
        out = []
        rc = ttf.process_path(mp, do_fix=True, out=out.append)
        raw_a = io.open(pa, 'rb').read()
        got_a = raw_a[3:].decode('utf-8')
        check('C3 --fix: BOM и CRLF сохранены, then вставлен',
              rc == 0 and raw_a[:3] == b'\xef\xbb\xbf'
              and '    if x then\r\n' in got_a
              and got_a.count('\r\n') == src_a.count('\r\n'), repr(got_a))
        check('C4 бэкап .bak_then1 = оригинал с BOM',
              os.path.isfile(pa + '.bak_then1')
              and io.open(pa + '.bak_then1', 'rb').read()[:3]
              == b'\xef\xbb\xbf')
        check('C5 Disab-файл не тронут',
              not os.path.exists(pb + '.bak_then1')
              and 'then' not in io.open(pb, encoding='utf-8').read())

        # D. явный файл в обход Disab-фильтра
        out = []
        rc = ttf.process_path(pb, do_fix=False, out=out.append)
        check('D1 явный файл проверяется всегда',
              any('B.j:' in s or os.path.basename(pb) in s
                  for s in out), '\n'.join(out))

        # E. многострочное условие E2E
        pm = os.path.join(mp, 'trigger', 'Cat', 'C.j')
        src_m = ('function C takes unit u returns nothing\n'
                 '    if A(u) /*\n'
                 '    */ and B(u) then\n'
                 '        call X()\n'
                 '    endif\n'
                 'endfunction\n')
        _write(pm, src_m)
        rc = ttf.process_path(pm, do_fix=True, out=lambda _s: None)
        got_m = io.open(pm, encoding='utf-8').read()
        check('E1 многострочное условие собрано в строку',
              rc == 0 and '    if A(u) and B(u) then\n' in got_m
              and '/*' not in got_m, repr(got_m))

        print('---')
        if FAILED:
            print('ПРОВАЛ (%d): %s' % (len(FAILED), ', '.join(FAILED)))
            return 1
        print('ТЕСТ tests/test_then_fix: OK')
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
