# -*- coding: utf-8 -*-
# tests/test_mapj_sync.py — 23.12: синхронизация map/war3map.j с w3r и doo
# (tool_mapj_sync): области, юниты по владельцам, переменные gg_unit для
# ссылок, конверт u -> gg_unit после появления ссылки, доп. вызовы юнита
# от донора, идемпотентность и бэкап. Офлайн.
import io
import math
import os
import shutil
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import stage_geometry as sg  # noqa: E402
import tool_mapj_sync as tms  # noqa: E402

FAILED = []


def check(name, cond, detail=''):
    if cond:
        print('ok   %s' % name)
    else:
        FAILED.append(name)
        print('FAIL %s %s' % (name, detail))


def mk_unit(uid, x, y, owner, cr, angle=270.0):
    u = bytearray(111)
    u[0:4] = uid.encode('ascii')
    struct.pack_into('<3f', u, 8, x, y, 0.0)
    struct.pack_into('<f', u, 20, math.radians(angle))
    u[37] = owner
    struct.pack_into('<i', u, 107, cr)
    return {'raw': bytes(u)}


def mk_w3r(path, recs):
    b = bytearray(b'')
    b += (5).to_bytes(4, 'little') + len(recs).to_bytes(4, 'little')
    for (nm, l, bo, r, t, rid) in recs:
        b += sg._w3r_rec_bytes(l, bo, r, t, nm.encode() + b'\x00', rid,
                               b'\x00' * 9)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    io.open(path, 'wb').write(bytes(b))


TGT_J = '\r\n'.join([
    'globals',
    'rect gg_rct_Old=null',
    'endglobals',
    'function CreateNeutralPassiveBuildings takes nothing returns nothing',
    'local player p=Player(PLAYER_NEUTRAL_PASSIVE)',
    'local unit u',
    'local integer unitID',
    'local trigger t',
    'local real life',
    'set u=CreateUnit(p,0x6E303048,10.0,20.0,270.000)',
    'endfunction',
    'function CreateNeutralPassive takes nothing returns nothing',
    'local player p=Player(PLAYER_NEUTRAL_PASSIVE)',
    'local unit u',
    'local integer unitID',
    'local trigger t',
    'local real life',
    'endfunction',
    'function CreatePlayerBuildings takes nothing returns nothing',
    'endfunction',
    'function CreatePlayerUnits takes nothing returns nothing',
    'endfunction',
    'function CreateAllUnits takes nothing returns nothing',
    'call CreateNeutralPassiveBuildings()',
    'call CreatePlayerBuildings()',
    'call CreateNeutralPassive()',
    'call CreatePlayerUnits()',
    'endfunction',
    'function CreateRegions takes nothing returns nothing',
    'local weathereffect we',
    'set gg_rct_Old=Rect(0.0,0.0,100.0,100.0)',
    'endfunction',
    ''])

DONOR_J = '\r\n'.join([
    'function CreateNeutralPassiveBuildings takes nothing returns nothing',
    '    local player p = Player( PLAYER_NEUTRAL_PASSIVE )',
    '    local unit u',
    "    set u = CreateUnit( p, 'ncop', -50.0, -140.0, 270.000 )",
    'endfunction',
    'function CreateNeutralPassive takes nothing returns nothing',
    '    local player p = Player( PLAYER_NEUTRAL_PASSIVE )',
    '    local unit u',
    "    set u = CreateUnit( p, 'nfro', -30.0, -120.0, 270.000 )",
    'endfunction',
    'function CreateBuildingsForPlayer2 takes nothing returns nothing',
    '    local player p = Player( 2 )',
    '    local unit u',
    "    set gg_unit_ncp2_0008 = CreateUnit( p, 'ncp2', -10.0, -100.0, 270.000 )",
    'endfunction',
    'function CreateUnitsForPlayer0 takes nothing returns nothing',
    '    local player p = Player( 0 )',
    '    local unit u',
    "    set gg_unit_N000_0009 = CreateUnit( p, 'N000', 10.0, -80.0, 90.000 )",
    '    call SetHeroLevel( gg_unit_N000_0009, 21, false )',
    'endfunction',
    'function CreatePlayerBuildings takes nothing returns nothing',
    '    call CreateBuildingsForPlayer2()',
    'endfunction',
    'function CreatePlayerUnits takes nothing returns nothing',
    '    call CreateUnitsForPlayer0()',
    'endfunction',
    'function CreateAllUnits takes nothing returns nothing',
    '    call CreateNeutralPassiveBuildings()',
    '    call CreatePlayerBuildings()',
    '    call CreateNeutralPassive()',
    '    call CreatePlayerUnits()',
    'endfunction',
    ''])


def main():
    root = tempfile.mkdtemp(prefix='mapj_sync_test_')
    try:
        tgt = os.path.join(root, 'tgt')
        src = os.path.join(root, 'src')
        os.makedirs(os.path.join(tgt, 'map'))
        os.makedirs(os.path.join(tgt, 'trigger', 'Test'))
        os.makedirs(os.path.join(src, 'map'))
        io.open(os.path.join(tgt, 'map', 'war3map.j'), 'wb').write(
            TGT_J.encode('utf-8'))
        io.open(os.path.join(src, 'map', 'war3map.j'), 'wb').write(
            DONOR_J.encode('utf-8'))
        mk_w3r(os.path.join(tgt, 'map', 'war3map.w3r'),
               [('Old', 0, 0, 100, 100, 1),
                ('New', 200, 300, 400, 500, 2)])
        mk_w3r(os.path.join(src, 'map', 'war3map.w3r'), [])
        # приёмник: база + перенесённые (сдвиг 100,200; тип M000 заменён)
        tdoo = [mk_unit('n00H', 10.0, 20.0, 15, 1),
                mk_unit('ncop', 50.0, 60.0, 15, 5),
                mk_unit('nfro', 70.0, 80.0, 15, 6),
                mk_unit('ncp2', 90.0, 100.0, 2, 8),
                mk_unit('M000', 110.0, 120.0, 0, 9)]
        io.open(os.path.join(tgt, 'map', 'war3mapUnits.doo'), 'wb').write(
            sg.units_doo_bytes(tdoo, 8, 11))
        sdoo = [mk_unit('ncop', -50.0, -140.0, 15, 5),
                mk_unit('nfro', -30.0, -120.0, 15, 6),
                mk_unit('ncp2', -10.0, -100.0, 2, 8),
                mk_unit('N000', 10.0, -80.0, 0, 9)]
        io.open(os.path.join(src, 'map', 'war3mapUnits.doo'), 'wb').write(
            sg.units_doo_bytes(sdoo, 8, 11))
        # ссылки: ncp2 и M000 есть сразу, nfro появится позже
        io.open(os.path.join(tgt, 'trigger', 'Test', 'a.lml'), 'wb').write(
            b'Var : gg_unit_ncp2_0008\nVar : gg_unit_M000_0009\n')
        st = tms.sync_mapj(tgt, src, 100.0, 200.0, log=lambda *a, **k: None)
        p = os.path.join(tgt, 'map', 'war3map.j')
        raw = io.open(p, 'rb').read()
        txt = raw.decode('utf-8')
        check('A1 статистика', st['regions_added'] == 1
              and st['units_added'] == 4 and st['unit_vars'] == 2,
              str(st))
        check('A2 CRLF сохранён',
              raw.count(b'\r\n') == raw.count(b'\n') > 10)
        check('A3 область New в globals и CreateRegions',
              'rect gg_rct_New=null' in txt
              and 'set gg_rct_New=Rect(200.0,300.0,400.0,500.0)' in txt)
        check('A4 нейтральное здание ncop (u)',
              'set u=CreateUnit(p,0x6E636F70,50.0,60.0,270.000)' in txt)
        check('A5 нейтральный юнит nfro (u)',
              'set u=CreateUnit(p,0x6E66726F,70.0,80.0,270.000)' in txt)
        check('A6 здание игрока 2 -> CreateBuildingsForPlayer2',
              'function CreateBuildingsForPlayer2 takes nothing returns nothing'
              in txt
              and 'local player p=Player(2)' in txt
              and 'set gg_unit_ncp2_0008=CreateUnit(p,0x6E637032,90.0,100.0,270.000)'
              in txt)
        check('A7 юнит игрока 0 -> CreateUnitsForPlayer0 + вызов',
              'function CreateUnitsForPlayer0 takes nothing returns nothing'
              in txt
              and 'set gg_unit_M000_0009=CreateUnit(p,0x4D303030,110.0,120.0,90.000)'
              in txt
              and 'call CreateUnitsForPlayer0()' in txt)
        check('A8 доп. вызов донора с новым именем переменной',
              'call SetHeroLevel(gg_unit_M000_0009,21,false)' in txt)
        check('A9 глобалы переменных юнитов',
              'unit gg_unit_ncp2_0008=null' in txt
              and 'unit gg_unit_M000_0009=null' in txt
              and 'unit gg_unit_nfro_0006=null' not in txt)
        bdir = os.path.join(root, 'tgt_mapj_sync_backup')
        check('A10 бэкап создан', os.path.isdir(bdir)
              and bool(os.listdir(bdir)))
        # повтор: без изменений и без нового бэкапа
        n_b = len(os.listdir(bdir))
        st2 = tms.sync_mapj(tgt, src, 100.0, 200.0, log=lambda *a, **k: None)
        check('A11 идемпотентность', not st2['changed']
              and len(os.listdir(bdir)) == n_b, str(st2))
        # ссылка на nfro появилась -> конверт u -> gg_unit_nfro_0006
        io.open(os.path.join(tgt, 'trigger', 'Test', 'a.lml'), 'ab').write(
            b'Var : gg_unit_nfro_0006\n')
        st3 = tms.sync_mapj(tgt, src, 100.0, 200.0, log=lambda *a, **k: None)
        txt3 = io.open(p, encoding='utf-8').read()
        check('A12 конверт u -> gg_unit после ссылки',
              st3['units_upgraded'] == 1
              and 'set gg_unit_nfro_0006=CreateUnit(p,0x6E66726F,70.0,80.0,270.000)'
              in txt3
              and 'unit gg_unit_nfro_0006=null' in txt3, str(st3))
        # selftest самого инструмента
        check('A13 selftest tool_mapj_sync', tms.selftest() == 0)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    if FAILED:
        print('ПРОВАЛ: %s' % ', '.join(FAILED))
        return 1
    print('все проверки test_mapj_sync пройдены')
    return 0


if __name__ == '__main__':
    sys.exit(main())
