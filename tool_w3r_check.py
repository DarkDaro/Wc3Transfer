#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""tool_w3r_check.py — разбор war3map.w3r без изменения файла.

Показывает: версию, счётчик записей в шапке, сколько записей реально
разобрано, размер «родного хвоста» (байты за последней записью — мусор
приёмника, для этой базы 42..84 байт — норма), и список записей.

Запуск (из каталога репозитория):
    python tool_w3r_check.py C:/путь/к/war3map.w3r [ещё файлы...]

После успешного мержа областей ожидание: разобрано == счётчику шапки,
хвост равен родному (до мержа был N — останется N: вставки идут ДО хвоста).
Код 0 — разбор чист, 1 — файл не разобрался (покажет смещение и hex).
"""
import io
import os
import sys

# 04.12 (аудит): --help — ранний выход до разбора argv. Гейт
# tests/test_cli_parity.py сверяет флаги GUI с живым выводом --help
# (сильная проверка вместо сверки по исходнику). Текст собран из
# шапки файла скриптом scripts/add_help_flags.py.
_USAGE = """\
tool_w3r_check.py — справка (--help).



Полное описание — шапка файла и docs/PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stage_geometry as sg


def hexd(b, limit=24):
    s = b[:limit].hex(' ')
    return s + ('...' if len(b) > limit else '')


def check(path):
    print('=== %s' % path)
    if not os.path.exists(path):
        print('  НЕТ ФАЙЛА')
        return 1
    b = io.open(path, 'rb').read()
    print('  размер: %d байт' % len(b))
    try:
        w = sg.parse_w3r(b)
    except ValueError as e:
        print('  РАЗБОР СОРВАЛСЯ: %s' % e)
        print('  первые 24 байта: %s' % hexd(b))
        return 1
    tail = len(b) - w['consumed']
    ok = (w['count'] == len(w['recs']))
    print('  версия: %d, счётчик шапки: %d, разобрано записей: %d%s'
          % (w['version'], w['count'], len(w['recs']),
             '' if ok else '  << РАСХОЖДЕНИЕ С ШАПКОЙ'))
    print('  разобрано байт: %d, родной хвост: %d байт%s'
          % (w['consumed'], tail,
             '' if tail == 0 else ' (мусор приёмника — сохраняется как есть)'))
    if tail:
        print('  хвост hex: %s' % hexd(b[w['consumed']:]))
    for i, r in enumerate(w['recs']):
        nm = r['name'].rstrip(b'\x00').decode('utf-8', 'replace')
        std = (r['tail'][:4] == b'\x00' * 4)
        mark = '' if std else '  << нестандартный хвост (погода/звук?): %s'
        print('  [%3d] id=%-4d %8.1f %8.1f %8.1f %8.1f  %s'
              % (i, r['id'], r['left'], r['bottom'], r['right'], r['top'], nm)
              + ('' if std else mark % hexd(r['tail'])))
    print('  ИТОГ: %s' % ('чисто' if ok else 'ЕСТЬ РАСХОЖДЕНИЕ'))
    return 0 if ok else 1


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    rc = 0
    for p in sys.argv[1:]:
        rc |= check(p)
    return rc


if __name__ == '__main__':
    sys.exit(main())
