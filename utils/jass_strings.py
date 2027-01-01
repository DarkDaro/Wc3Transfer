# -*- coding: utf-8 -*-
"""utils/jass_strings.py - битые строковые литералы в JASS/тексте.

Ищет строки с нечётным числом двойных кавычек (разорванный переносом
многострочный литерал): у JASS строка обязана быть в одной строке, такой
файл роняет pjass/cjass. Режим --fix склеивает «висящую» строку со
следующими до чётного числа кавычек; перед записью делает бэкап
<файл>.bak_before_join и пишет через tmp + os.replace.

Использование:
  py -3.14 utils/jass_strings.py <файл.j> [ещё файлы...]
  py -3.14 utils/jass_strings.py <файл.j> --fix
Код выхода: 0 чисто (или исправлено), 1 остались битые строки/ошибка.
"""
import argparse
import io
import os
import sys


def _odd_lines(lines):
    out = []
    for i, l in enumerate(lines, 1):
        st = l.strip()
        if st and not st.startswith('//') and l.count('"') % 2 == 1:
            out.append((i, l))
    return out


def fix_text(text):
    """Склеить висящие строки: нечётная кавычка тянет продолжение."""
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')
    out = []
    buf = None
    quotes = 0
    changed = 0
    for l in lines:
        if buf is None:
            if l.count('"') % 2 == 1:
                buf = l
                quotes = l.count('"')
            else:
                out.append(l)
        else:
            buf += l
            quotes += l.count('"')
            changed += 1
            if quotes % 2 == 0:
                out.append(buf)
                buf = None
    if buf is not None:
        out.append(buf)
    return nl.join(out), changed


def process_file(path, apply=False):
    with io.open(path, 'rb') as fh:
        raw = fh.read()
    text = raw.decode('utf-8', errors='replace')
    lines = text.replace('\r\n', '\n').split('\n')
    bad = _odd_lines(lines)
    print('%s: строк с нечётными кавычками: %d' % (path, len(bad)))
    for i, l in bad[:20]:
        print('  %5d: %s' % (i, l.strip()[:130]))
    if not bad:
        return 0
    if not apply:
        return 1
    new, changed = fix_text(text)
    if new == text:
        print('  нечего менять')
        return 1
    bak = path + '.bak_before_join'
    if not os.path.exists(bak):
        with io.open(bak, 'wb') as fh:
            fh.write(raw)
    tmp = path + '.jstr.tmp'
    with io.open(tmp, 'wb') as fh:
        fh.write(new.encode('utf-8'))
    os.replace(tmp, path)
    print('  склеено строк: %d, бэкап: %s' % (changed, bak))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(
        description='Поиск и склейка разорванных строковых литералов в JASS.')
    ap.add_argument('files', nargs='+', help='файлы .j (или текст с кавычками)')
    ap.add_argument('--fix', action='store_true',
                    help='склеить висящие строки (с бэкапом .bak_before_join)')
    a = ap.parse_args(argv)
    rc = 0
    for p in a.files:
        if not os.path.isfile(p):
            print('нет файла: %s' % p, file=sys.stderr)
            rc = 1
            continue
        r = process_file(p, apply=a.fix)
        if r:
            rc = 1
    return rc


if __name__ == '__main__':
    sys.exit(main())
