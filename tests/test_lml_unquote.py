# -*- coding: utf-8 -*-
"""Тесты разворота ''-эскейпа lml (21.11, TD-21).

Запуск: python3 tests/test_lml_unquote.py — коды 0/1. Офлайн.
"""
import io
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import stage_triggers as st  # noqa: E402
import stage_code as sc  # noqa: E402

OK = True


def check(name, cond):
    global OK
    print(('  ok: ' if cond else '  FAIL: ') + name)
    OK = OK and cond


def main():
    tmp = tempfile.mkdtemp(prefix='lml_unquote_')
    trig_dir = os.path.join(tmp, 'trigger')
    os.makedirs(trig_dir)

    # 1) unit: единый хелпер
    check("unit: 'Grog''Tar' -> Grog'Tar",
          st.lml_unquote("'Grog''Tar'") == "Grog'Tar")
    check('unit: некавыченный без апострофов — как есть',
          st.lml_unquote('GrogTar') == 'GrogTar')
    check("unit: unquote — разворот только ВНУТРИ пары (сырье для S8)",
          st.lml_unquote("a''b") == "a''b")
    check("unit: unescape — внутренность после разбора",
          st.lml_unescape("a''b") == "a'b")
    check('unit: одиночный апостроф в середине пары живёт',
          st.lml_unquote("'a''b'") == "a'b")

    # 2) parse_catalog: ключ/значение с апострофом + флаг не теряются
    io.open(os.path.join(trig_dir, 'catalog.lml'), 'wb').write(
        ('UFS: UFS\n'
         "    'Grog''Tar': 'Grog''Tar'\n"
         '        Run\n').encode('utf-8'))
    _, cats, trigs = st.parse_catalog(tmp)
    our = [t for t in trigs if t['line'] == 1]
    check('parse_catalog: дисковое имя развёрнуто',
          bool(our) and our[0]['disk'] == "Grog'Tar")
    check('parse_catalog: имя записи развёрнуто',
          bool(our) and our[0]['name'] == "Grog'Tar")
    check('parse_catalog: флаг Run прицеплен',
          bool(our) and 'Run' in our[0]['flags'])

    # 3) cat_parse_flags: ключ донора с апострофом находится
    flags = sc.cat_parse_flags(
        'UFS: UFS\n'
        "    'Grog''Tar': 'Grog''Tar'\n"
        '        Run\n')
    check('cat_parse_flags: ключ развёрнут',
          "UFS Grog'Tar" in flags)
    check('cat_parse_flags: флаг на месте',
          flags.get("UFS Grog'Tar") == ['Run'])

    # 4) имя с апострофом находит СВОЙ файл (путь сходится)
    ufs_dir = os.path.join(trig_dir, 'UFS')
    os.makedirs(ufs_dir)
    io.open(os.path.join(ufs_dir, "Grog'Tar.j"), 'wb').write(b'function F(){}\n')
    paths = st.trig_files(tmp, 'UFS', "Grog'Tar")
    check('trig_files: файл по развёрнутому имени найден',
          '.j' in paths)

    print('ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ' if OK else 'ЕСТЬ ПРОВАЛЫ')
    return 0 if OK else 1


if __name__ == '__main__':
    sys.exit(main())
