# -*- coding: utf-8 -*-
# tests/test_we_autogen.py — 23.12: словарь автоген-функций World Editor
# (we_autogen) и префиксация коллизий при импорте триггеров.
# Офлайн.
import io
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import stage_import_trig as sit  # noqa: E402
import we_autogen as wa  # noqa: E402

FAILED = []


def check(name, cond, detail=''):
    if cond:
        print('ok   %s' % name)
    else:
        FAILED.append(name)
        print('FAIL %s %s' % (name, detail))


def wr(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    io.open(path, 'wb').write(text.encode('utf-8'))


def rd(path):
    return io.open(path, 'rb').read().decode('utf-8')


def main():
    # --- словарь имён
    yes = [
        'main', 'config', 'InitGlobals', 'InitSounds',
        'InitCustomPlayerSlots', 'InitCustomTeams', 'InitAllyPriorities',
        'InitCustomTriggers', 'RunInitializationTriggers',
        'CreateRegions', 'CreateCameras', 'CreatePlayerBuildings',
        'CreatePlayerUnits', 'CreateAllUnits', 'CreateAllDestructables',
        'CreateBuildingsForPlayer0', 'CreateBuildingsForPlayer11',
        'CreateUnitsForPlayer0', 'CreateUnitsForPlayer7',
        'CreateNeutralPassive', 'CreateNeutralPassiveBuildings',
        'CreateNeutralHostile', 'CreateNeutralHostileBuildings',
    ]
    no = ['CreateUnit', 'CreateTrigger', 'InitTrig_Foo', 'AddAbilityHero',
          'CreateBuildingsForPlayer', 'CreateUnitsForPlayerX', 'MyCreateRegions',
          'InitCustomTriggersExtra']
    check('словарь: автоген-имена распознаны',
          all(wa.is_autogen(x) for x in yes),
          [x for x in yes if not wa.is_autogen(x)])
    check('словарь: обычные имена не задеты',
          not any(wa.is_autogen(x) for x in no),
          [x for x in no if wa.is_autogen(x)])

    # --- префикс из deploy_to
    check('prefix_for: 210-UFS -> UFS_', wa.prefix_for('210-UFS') == 'UFS_',
          wa.prefix_for('210-UFS'))
    check('prefix_for: IMP -> IMP_', wa.prefix_for('IMP') == 'IMP_')
    check('prefix_for: digits-only -> fallback',
          wa.prefix_for('210') == 'IMP_' and wa.prefix_for('') == 'IMP_')

    # --- объявления и переименование
    src = (
        'function CreateBuildingsForPlayer0 takes nothing returns nothing\n'
        '    set gg_unit_x=CreateUnit(Player(0), 0x6E303030, 0.0, 0.0, 0.0)\n'
        'endfunction\n'
        'function InitSounds takes nothing returns nothing\n'
        'endfunction\n'
        'function Caller takes nothing returns nothing\n'
        '    call CreateBuildingsForPlayer0()\n'
        '    call ExecuteFunc("InitSounds")\n'
        '    call TriggerAddCondition(t, Condition(function InitSounds))\n'
        'endfunction\n'
    )
    names = wa.declared_autogen(src)
    check('declared_autogen: только объявления',
          names == {'CreateBuildingsForPlayer0', 'InitSounds'},
          sorted(names))
    out, n = wa.rename_funcs(src, names, 'UFS_')
    check('rename_funcs: объявления переименованы',
          'function UFS_CreateBuildingsForPlayer0 takes' in out
          and 'function UFS_InitSounds takes' in out)
    check('rename_funcs: вызовы и ExecuteFunc переименованы',
          'call UFS_CreateBuildingsForPlayer0()' in out
          and 'ExecuteFunc("UFS_InitSounds")' in out
          and 'Condition(function UFS_InitSounds)' in out)
    check('rename_funcs: чужие имена не тронуты',
          'function Caller takes' in out
          and out.count('UFS_') == 5 and n == 5, (n, out))
    check('rename_funcs: повторно не префиксует',
          not wa.declared_autogen(out))

    # --- импорт: коллизии получают префикс, чужие файлы не тронуты
    tmp = tempfile.mkdtemp(prefix='we_autogen_')
    src_dir = os.path.join(tmp, 'src')
    tgt = os.path.join(tmp, 'tgt')
    wr(os.path.join(src_dir, 'a.j'),
       'function CreateBuildingsForPlayer0 takes nothing returns nothing\n'
       '    set x = 1\n'
       'endfunction\n'
       'function InitCustomPlayerSlots takes nothing returns nothing\n'
       'endfunction\n')
    wr(os.path.join(src_dir, 'b.j'),
       'function B takes nothing returns nothing\n'
       '    call CreateBuildingsForPlayer0()\n'
       '    call InitCustomPlayerSlots()\n'
       'endfunction\n')
    old_mapj = (
        'globals\n    rect gg_rct_X=null\nendglobals\n'
        'function CreateBuildingsForPlayer0 takes nothing returns nothing\n'
        'endfunction\n'
        'function InitCustomPlayerSlots takes nothing returns nothing\n'
        'endfunction\n')
    wr(os.path.join(tgt, 'map', 'war3map.j'), old_mapj)
    wr(os.path.join(tgt, 'trigger', '001-a', 'a.j'),
       'function CreateBuildingsForPlayer0 takes nothing returns nothing\n'
       'endfunction\n')
    wr(os.path.join(tgt, 'trigger', 'catalog.lml'), '001-a: a\n')
    logs = []
    n, stems = sit.copy_trigger_set(src_dir, tgt, 'IMP', dedup=False,
                                    log=logs.append)
    out_a = rd(os.path.join(tgt, 'trigger', 'IMP', 'a.j'))
    out_b = rd(os.path.join(tgt, 'trigger', 'IMP', 'b.j'))
    check('импорт: объявления с автоген-именами получили префикс',
          n == 2 and 'function IMP_CreateBuildingsForPlayer0 takes' in out_a
          and 'function IMP_InitCustomPlayerSlots takes' in out_a
          and 'function CreateBuildingsForPlayer0' not in out_a)
    check('импорт: вызовы в других импортируемых файлах переименованы',
          'call IMP_CreateBuildingsForPlayer0()' in out_b
          and 'call IMP_InitCustomPlayerSlots()' in out_b)
    check('импорт: свой триггер приёмника не тронут',
          'function CreateBuildingsForPlayer0 takes' in rd(
              os.path.join(tgt, 'trigger', '001-a', 'a.j')))
    check('импорт: map/war3map.j редактора не тронут',
          rd(os.path.join(tgt, 'map', 'war3map.j')) == old_mapj)
    check('импорт: автоген в логе',
          any('автоген редактора: функций 2 -> префикс IMP_' in m
              for m in logs)
          and any('автоген -> префикс IMP_: замен' in m for m in logs))

    # --- явный autogen_prefix из конфига карты
    tgt2 = os.path.join(tmp, 'tgt2')
    os.makedirs(os.path.join(tgt2, 'trigger'))
    wr(os.path.join(tgt2, 'trigger', 'catalog.lml'), '')
    cfgp = os.path.join(tmp, 'cfg.json')
    wr(cfgp, json.dumps({
        'import_trig': {
            'disabled': False,
            'map_units': False,
            'use_geometry_map': False,
            'null_broken_gguits': False,
            'autogen_prefix': 'UFS_',
        },
    }, ensure_ascii=False))
    logs = []
    sit.copy_trigger_set(src_dir, tgt2, '210-UFS', dedup=False,
                         config=cfgp, log=logs.append)
    out2 = rd(os.path.join(tgt2, 'trigger', '210-UFS', 'a.j'))
    check('импорт: import_trig.autogen_prefix из конфига',
          'function UFS_CreateBuildingsForPlayer0 takes' in out2)

    shutil.rmtree(tmp, ignore_errors=True)
    print('ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ' if not FAILED
          else 'ЕСТЬ ПРОВАЛЫ: ' + ', '.join(FAILED))
    return 0 if not FAILED else 1


if __name__ == '__main__':
    sys.exit(main())
