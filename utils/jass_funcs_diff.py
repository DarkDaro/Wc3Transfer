# -*- coding: utf-8 -*-
"""utils/jass_funcs_diff.py - сравнение набора функций двух .j файлов.

Показывает функции, которые есть только в A (пропали) и только в B
(добавились). Быстрая диагностика после переноса/правок кода JASS.

Использование:
  py -3.14 utils/jass_funcs_diff.py <A.j> <B.j>
Код выхода: 0 если наборы совпадают, 1 если есть различия.
"""
import argparse
import io
import re
import sys

# 02.01: в JASS за именем функции идёт 'takes', а не '(' — старый
# шаблон не находил ни одной настоящей функции
FUNC_RE = re.compile(
    r'\bfunction\s+([A-Za-z0-9_][A-Za-z0-9_]*)\s*(?:takes\b|\()')


def func_names(path):
    with io.open(path, 'rb') as fh:
        s = fh.read().decode('utf-8', errors='replace')
    return {m.group(1) for m in FUNC_RE.finditer(s)}


def main(argv=None):
    ap = argparse.ArgumentParser(
        description='Сравнение множества функций двух файлов JASS (.j).')
    ap.add_argument('a', help='файл A (было)')
    ap.add_argument('b', help='файл B (стало)')
    ap.add_argument('--limit', type=int, default=60,
                    help='сколько имён показывать в каждой группе (по умолчанию 60)')
    a = ap.parse_args(argv)
    na = func_names(a.a)
    nb = func_names(a.b)
    lost = sorted(na - nb)
    new = sorted(nb - na)
    print('в A нет в B (потерялись): %d' % len(lost))
    for n in lost[:a.limit]:
        print('  -', n)
    print('в B нет в A (новые): %d' % len(new))
    for n in new[:a.limit]:
        print('  +', n)
    return 1 if (lost or new) else 0


if __name__ == '__main__':
    sys.exit(main())
