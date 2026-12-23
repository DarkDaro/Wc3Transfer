# -*- coding: utf-8 -*-
"""Тесты бэкапа файлов, изменяемых дедупом при импорте триггеров (22.12).

Запуск: python3 tests/test_import_trig_backup.py — коды 0/1. Офлайн.
"""
import io
import os
import shutil
import struct
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import stage_import_trig as sit  # noqa: E402

OK = True


def check(name, cond):
    global OK
    print(('  ok: ' if cond else '  FAIL: ') + name)
    OK = OK and cond


def wr(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    io.open(path, 'wb').write(text.encode('utf-8'))


def rd(path):
    return io.open(path, 'rb').read().decode('utf-8')


def main():
    tmp = tempfile.mkdtemp(prefix='import_trig_bak_')
    src = os.path.join(tmp, 'src')
    tgt = os.path.join(tmp, 'tgt')
    wr(os.path.join(src, 'imp.j'),
       'globals\n    integer g_imp = 1\nendglobals\n'
       'function Imp takes nothing returns nothing\nendfunction\n')
    wr(os.path.join(tgt, 'trigger', '001-a', 'a.j'),
       'globals\n    integer g_dup = 0\nendglobals\n'
       'function A takes nothing returns nothing\nendfunction\n')
    wr(os.path.join(tgt, 'trigger', '002-b', 'b.j'),
       'globals\n    integer g_dup = 0\nendglobals\n'
       'function B takes nothing returns nothing\nendfunction\n')
    old_b = rd(os.path.join(tgt, 'trigger', '002-b', 'b.j'))
    old_cat = '209-old: old\n'
    wr(os.path.join(tgt, 'trigger', 'catalog.lml'), old_cat)

    logs = []
    # dry-run: ничего не пишет и папку бэкапа не создаёт
    tmp_dry = os.path.join(tmp, 'tgt_dry')
    shutil.copytree(tgt, tmp_dry)
    sit.copy_trigger_set(src, tmp_dry, 'IMP', dry=True, log=logs.append)
    check('dry-run: папка бэкапа не создана',
          not os.path.exists(os.path.join(tmp, 'tgt_dry_import_trig_backup')))

    # запись: дедуп меняет b.j, оригинал должен лежать в бэкапе
    logs = []
    n, stems = sit.copy_trigger_set(src, tgt, 'IMP', log=logs.append)
    check('импорт: файл скопирован', n == 1 and stems == ['imp'])
    imp_p = os.path.join(tgt, 'trigger', 'IMP', 'imp.j')
    imp_b = io.open(imp_p, 'rb').read()
    check('скопированный .j записан с CRLF',
          imp_b.count(b'\r\n') > 0 and imp_b.count(b'\n') == imp_b.count(b'\r\n'))
    b_path = os.path.join(tgt, 'trigger', '002-b', 'b.j')
    check('дедуп вырезал g_dup из b.j', 'g_dup' not in rd(b_path))
    bak_root = os.path.join(tmp, 'tgt_import_trig_backup')
    stamps = os.listdir(bak_root) if os.path.isdir(bak_root) else []
    check('папка бэкапа создана', len(stamps) == 1)
    bdir = os.path.join(bak_root, stamps[0]) if stamps else ''
    bp = os.path.join(bdir, '002-b', 'b.j')
    check('оригинал b.j сохранён в бэкапе',
          os.path.isfile(bp) and rd(bp) == old_b)
    cp = os.path.join(bdir, 'catalog.lml')
    check('старый catalog.lml сохранён в бэкапе',
          os.path.isfile(cp) and rd(cp) == old_cat)
    check('путь бэкапа напечатан в логе',
          any('бэкап файлов' in m and bdir in m for m in logs))

    # явный backup_dir
    tgt2 = os.path.join(tmp, 'tgt2')
    shutil.copytree(tgt, tgt2)
    # вернуть дубль в tgt2, чтобы дедуп снова что-то вырезал
    wr(os.path.join(tgt2, 'trigger', '002-b', 'b.j'),
       'globals\n    integer g_dup = 0\nendglobals\n'
       'function B takes nothing returns nothing\nendfunction\n')
    explicit = os.path.join(tmp, 'my_backup')
    logs = []
    sit.copy_trigger_set(src, tgt2, 'IMP2', backup_dir=explicit,
                         log=logs.append)
    check('явный backup_dir: оригинал сохранён',
          os.path.isfile(os.path.join(explicit, '002-b', 'b.j')) and
          rd(os.path.join(explicit, '002-b', 'b.j')) == old_b)
    check('явный backup_dir: catalog.lml сохранён',
          os.path.isfile(os.path.join(explicit, 'catalog.lml')))

    # 23.12: битые gg_unit_* -> null по doo приёмника при импорте .j
    tgt3 = os.path.join(tmp, 'tgt3')
    os.makedirs(os.path.join(tgt3, 'trigger'))
    os.makedirs(os.path.join(tgt3, 'map'))
    unit = bytearray(111)
    unit[0:4] = b'n001'
    struct.pack_into('<i', unit, 107, 1)
    io.open(os.path.join(tgt3, 'map', 'war3mapUnits.doo'), 'wb').write(
        b'W3do' + struct.pack('<2iI', 8, 11, 1) + bytes(unit))
    src3 = os.path.join(tmp, 'src3')
    wr(os.path.join(src3, 'g.j'),
       'function G takes nothing returns nothing\n'
       '    call SetUnitAnimation(gg_unit_ncop_0057, "Stand Work")\n'
       '    call SetUnitAnimation(gg_unit_n001_0001, "Stand Work")\n'
       '    // gg_unit_ncop_0057 в комментарии\n'
       'endfunction\n')
    logs = []
    n3, stems3 = sit.copy_trigger_set(src3, tgt3, 'IMP', dedup=False,
                                      log=logs.append)
    g_out = rd(os.path.join(tgt3, 'trigger', 'IMP', 'g.j'))
    check('импорт: gg_unit вне doo -> null',
          'SetUnitAnimation(null, "Stand Work")' in g_out
          and 'gg_unit_n001_0001' in g_out)
    check('импорт: gg_unit в комментарии не тронут',
          '// gg_unit_ncop_0057' in g_out)
    check('импорт: счётчик null в логе',
          any('битых gg_unit -> null: 1' in m for m in logs))

    print('ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ' if OK else 'ЕСТЬ ПРОВАЛЫ')
    return 0 if OK else 1


if __name__ == '__main__':
    sys.exit(main())
