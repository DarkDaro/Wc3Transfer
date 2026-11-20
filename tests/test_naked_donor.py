# tests/test_naked_donor.py — TD-15 (20.11): детектор оголённого донора
# Фикстуры: оголённый (catalog без записей / без catalog при живом j),
# нормальный донор, пустышка (маленький j). Запуск: python3 tests/test_naked_donor.py
import io, os, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from transfer_run import check_donor_naked

J_BIG = b'function main takes nothing returns nothing\n' + b'//' + b'x' * 2200 + b'\nendfunction\n'
J_SMALL = b'function main takes nothing returns nothing\nendfunction\n'


def mk(src, catalog, j):
    os.makedirs(os.path.join(src, 'map'))
    os.makedirs(os.path.join(src, 'trigger'))
    io.open(os.path.join(src, 'map', 'war3map.j'), 'wb').write(j)
    if catalog is not None:
        io.open(os.path.join(src, 'trigger', 'catalog.lml'), 'wb').write(
            catalog.encode('utf-8'))


def main():
    fails = []
    d = tempfile.mkdtemp()

    # 1. оголённый: catalog есть, записей 0, j живой -> СТОП
    s1 = os.path.join(d, 'naked_cat')
    mk(s1, "UFS: UFS\n", J_BIG)
    r = check_donor_naked({'source': s1})
    if not r or '0 триггеров' not in r[0]:
        fails.append('naked_cat: ожидался отказ, получено %r' % (r,))

    # 2. оголённый: catalog нет вовсе, j живой -> СТОП
    s2 = os.path.join(d, 'naked_nocat')
    mk(s2, None, J_BIG)
    r = check_donor_naked({'source': s2})
    if not r or 'отсутствует' not in r[0]:
        fails.append('naked_nocat: ожидался отказ, получено %r' % (r,))

    # 3. нормальный: есть запись -> чисто
    s3 = os.path.join(d, 'ok')
    mk(s3, "UFS: UFS\n    '01-A': '01-A'\n", J_BIG)
    r = check_donor_naked({'source': s3})
    if r:
        fails.append('ok: ожидалась чистота, получено %r' % (r,))

    # 4. пустышка: j маленький -> чисто даже без catalog
    s4 = os.path.join(d, 'empty')
    mk(s4, None, J_SMALL)
    r = check_donor_naked({'source': s4})
    if r:
        fails.append('empty: ожидалась чистота, получено %r' % (r,))

    if fails:
        print('ТЕСТ ОГОЛЁННОГО ДОНОРА: ПРОВАЛЕН')
        for f in fails:
            print('  ' + f)
        return 1
    print('ТЕСТ ОГОЛЁННОГО ДОНОРА: ПРОЙДЕН (4/4)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
