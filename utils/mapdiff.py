# -*- coding: utf-8 -*-
"""utils/mapdiff.py - сравнение двух lni-карт по файлам.

Сверяет деревья файлов (по умолчанию trigger/ и map/) двух каталогов
lni-карт: какие файлы только в A, только в B, различаются по содержимому.
Полезно после прогонов и ручных правок, чтобы увидеть затронутые файлы.

Использование:
  py -3.14 utils/mapdiff.py <картаA> <картаB>
  py -3.14 utils/mapdiff.py <A> <B> --sub trigger
  py -3.14 utils/mapdiff.py <A> <B> --content
Код выхода: 0 если файлы совпадают, 1 если есть различия.
"""
import argparse
import hashlib
import io
import os
import sys


def snapshot(root, subs):
    out = {}
    for sub in subs:
        base = os.path.join(root, sub)
        if not os.path.isdir(base):
            continue
        for dp, _ds, fs in os.walk(base):
            for f in fs:
                p = os.path.join(dp, f)
                rel = os.path.relpath(p, root).replace(os.sep, '/')
                out[rel] = p
    return out


def digest(path):
    h = hashlib.sha1()
    with io.open(path, 'rb') as fh:
        while True:
            b = fh.read(65536)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser(
        description='Сравнение файлов двух lni-карт (trigger/map).')
    ap.add_argument('a', help='первая lni-карта')
    ap.add_argument('b', help='вторая lni-карта')
    ap.add_argument('--sub', action='append', default=[],
                    help='подкаталог для сравнения (по умолчанию trigger и map)')
    ap.add_argument('--content', action='store_true', help='выводить имена различающихся файлов')
    a = ap.parse_args(argv)
    subs = a.sub or ['trigger', 'map']
    sa = snapshot(os.path.abspath(a.a), subs)
    sb = snapshot(os.path.abspath(a.b), subs)
    only_a = sorted(set(sa) - set(sb))
    only_b = sorted(set(sb) - set(sa))
    diff = sorted(k for k in set(sa) & set(sb) if digest(sa[k]) != digest(sb[k]))
    print('только в A: %d' % len(only_a))
    for k in only_a:
        print('  -', k)
    print('только в B: %d' % len(only_b))
    for k in only_b:
        print('  +', k)
    print('различаются: %d' % len(diff))
    if a.content:
        for k in diff:
            print('  ~', k)
    print('одинаковых: %d' % (len(set(sa) & set(sb)) - len(diff)))
    return 1 if (only_a or only_b or diff) else 0


if __name__ == '__main__':
    sys.exit(main())
