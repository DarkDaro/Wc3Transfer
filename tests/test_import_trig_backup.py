# -*- coding: utf-8 -*-
"""Тесты бэкапа файлов, изменяемых дедупом при импорте триггеров (22.12).

Запуск: python3 tests/test_import_trig_backup.py — коды 0/1. Офлайн.
"""
import io
import json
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


def wr_doo(path, units):
    recs = b''
    for uid, cr in units:
        u = bytearray(111)
        u[0:4] = uid.encode('ascii')
        struct.pack_into('<i', u, 107, cr)
        recs += bytes(u)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    io.open(path, 'wb').write(
        b'W3do' + struct.pack('<2iI', 8, 11, len(units)) + recs)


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

    # 23.12: маппинг gg_unit донора на юнита карты (свой конфиг карты)
    tgt4 = os.path.join(tmp, 'tgt4')
    os.makedirs(os.path.join(tgt4, 'trigger'))
    wr_doo(os.path.join(tgt4, 'map', 'war3mapUnits.doo'), [('nu00', 8)])
    src4 = os.path.join(tmp, 'src4')
    wr(os.path.join(src4, 'g.j'),
       'function G takes nothing returns nothing\n'
       '    call SetUnitAnimation(gg_unit_ncp2_0008, "Stand Work")\n'
       '    call SetUnitAnimation(gg_unit_ncop_0057, "Stand Work")\n'
       'endfunction\n')
    cfg4 = os.path.join(tmp, 'cfg4.json')
    wr(cfg4, json.dumps({
        'source': os.path.join(tmp, 'nothere').replace('\\', '/'),
        'target': tgt4.replace('\\', '/'),
        'import_trig': {
            'disabled': False,
            'map_units': True,
            'use_geometry_map': False,
            'null_broken_gguits': True,
            'unit_ref_map': {'gg_unit_ncp2_0008': 'gg_unit_nu00_0008'},
        },
    }, ensure_ascii=False))
    logs = []
    sit.copy_trigger_set(src4, tgt4, 'IMP', dedup=False, config=cfg4,
                         log=logs.append)
    g4 = rd(os.path.join(tgt4, 'trigger', 'IMP', 'g.j'))
    check('импорт: gg_unit донора замаплен на юнита карты',
          'SetUnitAnimation(gg_unit_nu00_0008, "Stand Work")' in g4)
    check('импорт: незамапленный gg_unit -> null',
          'SetUnitAnimation(null, "Stand Work")' in g4)
    check('импорт: карта из конфига в логе',
          any('gg_unit донора -> юниты карты: 1 пар' in m for m in logs))

    # 23.12: карта из work-каталога конфига (так сохраняет geometry)
    tgt5 = os.path.join(tmp, 'tgt5')
    os.makedirs(os.path.join(tgt5, 'trigger'))
    wr_doo(os.path.join(tgt5, 'map', 'war3mapUnits.doo'), [('nu00', 8)])
    src5 = os.path.join(tmp, 'src5')
    wr(os.path.join(src5, 'g.j'),
       'function G takes nothing returns nothing\n'
       '    call SetUnitAnimation(gg_unit_ncp2_0008, "Stand Work")\n'
       'endfunction\n')
    cfg5 = os.path.join(tmp, 'cfg5.json')
    wr(cfg5, json.dumps({
        'source': os.path.join(tmp, 'nothere').replace('\\', '/'),
        'target': tgt5.replace('\\', '/'),
        'import_trig': {'disabled': False, 'map_units': True,
                        'use_geometry_map': True,
                        'null_broken_gguits': True},
    }, ensure_ascii=False))
    wr(os.path.join(tmp, 'cfg5_work', 'unit_ref_map.json'), json.dumps({
        'target': tgt5.replace('\\', '/'),
        'ref_map': {'gg_unit_ncp2_0008': 'gg_unit_nu00_0008'},
    }, ensure_ascii=False))
    logs = []
    sit.copy_trigger_set(src5, tgt5, 'IMP', dedup=False, config=cfg5,
                         log=logs.append)
    g5 = rd(os.path.join(tgt5, 'trigger', 'IMP', 'g.j'))
    check('импорт: карта юнитов из work-каталога geometry',
          'SetUnitAnimation(gg_unit_nu00_0008, "Stand Work")' in g5
          and any('карта юнитов geometry' in m for m in logs))

    # 23.12: null_broken_gguits=false в конфиге — битые ссылки остаются
    tgt6 = os.path.join(tmp, 'tgt6')
    os.makedirs(os.path.join(tgt6, 'trigger'))
    wr_doo(os.path.join(tgt6, 'map', 'war3mapUnits.doo'), [('nu00', 8)])
    cfg6 = os.path.join(tmp, 'cfg6.json')
    wr(cfg6, json.dumps({
        'source': os.path.join(tmp, 'nothere').replace('\\', '/'),
        'target': tgt6.replace('\\', '/'),
        'import_trig': {'disabled': False, 'map_units': False,
                        'use_geometry_map': False,
                        'null_broken_gguits': False},
    }, ensure_ascii=False))
    logs = []
    sit.copy_trigger_set(src5, tgt6, 'IMP', dedup=False, config=cfg6,
                         log=logs.append)
    g6 = rd(os.path.join(tgt6, 'trigger', 'IMP', 'g.j'))
    check('импорт: null_broken_gguits=false не обнуляет',
          'gg_unit_ncp2_0008' in g6 and 'null' not in g6)
    check('импорт: оставшиеся битые в предупреждении',
          any('gg_unit вне карты осталось' in m for m in logs))

    # 23.12: geometry сохраняет карту gg_unit в work-каталог конфига
    import stage_geometry as sg
    cfg_save = os.path.join(tmp, 'geo_cfg.json')
    wr(cfg_save, '{}')
    p_save = sg.save_unit_ref_map(
        cfg_save, src4, tgt4, 10.0, 20.0,
        {'gg_unit_ncp2_0008': 'gg_unit_nu00_0008'}, added=1)
    d_save = json.load(io.open(p_save, 'rb'))
    check('geometry: карта gg_unit сохранена в work-каталог',
          os.path.isfile(p_save)
          and d_save['ref_map'].get('gg_unit_ncp2_0008')
          == 'gg_unit_nu00_0008' and d_save['added'] == 1)

    print('ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ' if OK else 'ЕСТЬ ПРОВАЛЫ')
    return 0 if OK else 1


if __name__ == '__main__':
    sys.exit(main())
