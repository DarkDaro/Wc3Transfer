#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""tool_w3r_check.py — разбор war3map.w3r без изменения файла.

Показывает: версию, счётчик записей в шапке, сколько записей реально
разобрано, размер байт за последней записью (настоящий лишний хвост;
после 23.12 области Team2belongs и др. читаются как обычные записи),
погоду/звук/цвет и список записей.

Запуск (из каталога репозитория):
    python tool_w3r_check.py C:/путь/к/war3map.w3r [ещё файлы...]

После успешного мержа областей ожидание: разобрано == счётчику шапки,
лишних байт нет или их столько же, сколько было до мержа.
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

Разбор war3map.w3r без изменения файла: версия, счётчик шапки, число
разобранных записей, лишние байты после записей, погода/звук/цвет и
список областей.

Запуск:
  python tool_w3r_check.py <war3map.w3r> [ещё файлы...]

Флагов нет; --help — эта справка.

Коды: 0 — разбор чист (счётчик == числу записей), 1 — ошибка разбора,
нет файла или не передан путь.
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
    print('  разобрано байт: %d, лишних байт после записей: %d%s'
          % (w['consumed'], tail,
             '' if tail == 0 else ' (сохраняются как есть)'))
    if tail:
        print('  лишние байты hex: %s' % hexd(b[w['consumed']:]))
    for i, r in enumerate(w['recs']):
        nm = r['name'].rstrip(b'\x00').decode('utf-8', 'replace')
        snd = r['sound'].rstrip(b'\x00').decode('utf-8', 'replace')
        wth = r['weather'].rstrip(b'\x00').decode('ascii', 'replace')
        extra = ''
        if wth or snd:
            extra = '  [погода=%s звук=%s]' % (wth or '-', snd or '-')
        print('  [%3d] id=%-4d %8.1f %8.1f %8.1f %8.1f  %s%s'
              % (i, r['id'], r['left'], r['bottom'], r['right'], r['top'], nm,
                 extra))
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
