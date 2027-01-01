# -*- coding: utf-8 -*-
# Проверка разбора war3mapUnits.doo переменной длины и плана переноса
# юнитов (23.12): запись с изменённой способностью (123 байта) не сдвигает
# следующие; маппинг типа, сдвиг координат, защита собственных ссылок
# приёмника и повторный прогон без задвоения. Запуск:
# python tests/test_units_transfer.py
import io
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import stage_geometry as sg  # noqa: E402

fails = []


def check(name, cond, detail=''):
    if cond:
        print('  ok:', name)
    else:
        fails.append(name)
        print('  FAIL:', name, ('| ' + detail) if detail else '')


def mk_unit(uid, x, y, cr, mods=0):
    """Минимальная запись war3mapUnits.doo: size 111 + 12*mods (одна
    изменённая способность = +12 байт: count=1 и запись способности)."""
    size = 111 + 12 * mods
    r = bytearray(size)
    r[0:4] = uid.encode('ascii')
    struct.pack_into('<2f', r, 8, x, y)
    struct.pack_into('<i', r, 87, mods)          # modified abilities count
    struct.pack_into('<i', r, size - 4, cr)      # creation_number
    return bytes(r)


def mk_file(recs):
    return b'W3do' + struct.pack('<2iI', 8, 11, len(recs)) + b''.join(recs)


print('1) разбор записей переменной длины и обратная сборка')
raw_recs = [mk_unit('H000', 1.0, 2.0, 5),
            mk_unit('e008', 3.0, 4.0, 6, mods=1),
            mk_unit('n001', 5.0, 6.0, 7)]
raw = mk_file(raw_recs)
w = sg.parse_units_doo(raw)
check('разобрано 3 записи', len(w['recs']) == 3, str(len(w['recs'])))
check('размеры 111/123/111',
      [r['size'] for r in w['recs']] == [111, 123, 111],
      str([r['size'] for r in w['recs']]))
check('cr прочитан у всех', [r['cr'] for r in w['recs']] == [5, 6, 7],
      str([r['cr'] for r in w['recs']]))
check('uid третьей не съехал', w['recs'][2]['uid'] == 'n001',
      repr(w['recs'][2]['uid']))
check('обратная сборка байт в байт',
      sg.units_doo_bytes(w['recs'], w['version'], w['subversion'],
                         w['tail']) == raw)

print('2) план переноса: маппинг, конфликт с юнитом и ссылкой приёмника')
tgt = [
    {'raw': mk_unit('T000', 0.0, 0.0, 5), 'uid': 'T000', 'x': 0.0, 'y': 0.0,
     'z': 0.0, 'cr': 5, 'color': 0, 'waygate': 0, 'size': 111},
    {'raw': mk_unit('T001', 500.0, 500.0, 7), 'uid': 'T001', 'x': 500.0,
     'y': 500.0, 'z': 0.0, 'cr': 7, 'color': 0, 'waygate': 0, 'size': 111},
]
src = [
    {'raw': mk_unit('A000', 10.0, 20.0, 5), 'uid': 'A000', 'x': 10.0,
     'y': 20.0, 'z': 0.0, 'cr': 5, 'color': 0, 'waygate': 0, 'size': 111},
    {'raw': mk_unit('B000', 30.0, 40.0, 7), 'uid': 'B000', 'x': 30.0,
     'y': 40.0, 'z': 0.0, 'cr': 7, 'color': 0, 'waygate': 0, 'size': 111},
    {'raw': mk_unit('A001', 50.0, 60.0, 9), 'uid': 'A001', 'x': 50.0,
     'y': 60.0, 'z': 0.0, 'cr': 9, 'color': 0, 'waygate': 0, 'size': 111},
]
mp = {'unit:A000': 'T000', 'unit:B000': 'B000', 'unit:A001': 'T000'}
target_refs = {'gg_unit_T000_0005', 'gg_unit_T001_0007'}
donor_refs = {'gg_unit_A000_0005', 'gg_unit_B000_0007',
              'gg_unit_A001_0009'}
plan = sg.plan_unit_transfer(src, tgt, mp, target_refs, donor_refs,
                             100.0, 200.0)
check('добавлено 3 юнита', len(plan['added']) == 3, str(len(plan['added'])))
by_old = {r['old_ref']: r for r in plan['added']}
a0 = by_old['gg_unit_A000_0005']
check('конфликт (T000,5) разведён новым cr', a0['cr'] != 5 and
      a0['cr'] > 9, str(a0['cr']))
check('имя не затёрло ссылку приёмника',
      'gg_unit_T000_0005' not in
      {r['name'] for r in plan['added']})
check('координаты сдвинуты',
      a0['x'] == 110.0 and a0['y'] == 220.0,
      '%r,%r' % (a0['x'], a0['y']))
b0 = by_old['gg_unit_B000_0007']
check('свободная пара сохраняет cr', b0['cr'] == 7, str(b0['cr']))
a1 = by_old['gg_unit_A001_0009']
check('свободная пара (T000,9) сохраняет cr', a1['cr'] == 9, str(a1['cr']))
check('ref_map ведёт старую ссылку на новую',
      plan['ref_map']['gg_unit_A000_0005'] == a0['name'] and
      plan['ref_map']['gg_unit_A001_0009'] == 'gg_unit_T000_0009',
      str(plan['ref_map']))
check('собственные ссылки приёмника не в ref_map',
      not any(k in target_refs - donor_refs for k in plan['ref_map']))
check('raw нового юнита содержит новый тип и cr',
      sg.parse_units_doo(mk_file([a0['raw']]))['recs'][0]['uid'] == 'T000'
      and sg.parse_units_doo(mk_file([a0['raw']]))['recs'][0]['cr'] == a0['cr'])

print('3) повторный прогон не задваивает юнитов')
# честный повтор: в приёмнике уже лежат вставленные записи
tgt2 = tgt + [dict(r) for r in plan['added']]
plan2 = sg.plan_unit_transfer(src, tgt2, mp, target_refs, donor_refs,
                              100.0, 200.0)
check('добавлений 0', len(plan2['added']) == 0, str(len(plan2['added'])))
check('дублей 3', plan2['dup'] == 3, str(plan2['dup']))
check('ref_map указывает на уже вставленные',
      plan2['ref_map']['gg_unit_A000_0005'] == a0['name'] and
      plan2['ref_map']['gg_unit_A001_0009'] == 'gg_unit_T000_0009',
      str(plan2['ref_map']))

print('4) реальный FW: запись 123 байта разбирается, round-trip')
p = r'C:\w3x2lni_enUS_v2.7.2\ForestWarriors2\map\war3mapUnits.doo'
if os.path.isfile(p):
    b = io.open(p, 'rb').read()
    w = sg.parse_units_doo(b)
    check('счётчик == числу записей', w['count'] == len(w['recs']),
          '%d != %d' % (w['count'], len(w['recs'])))
    check('есть запись 123 байта', 123 in [r['size'] for r in w['recs']])
    check('обратная сборка байт в байт', sg.units_doo_bytes(
        w['recs'], w['version'], w['subversion'], w['tail']) == b)
else:
    print('  (файла нет — пропуск)')

print('4b) псевдоним gg_unit_<новый_тип>_<старый_cr> в rewrite_unit_refs')
import shutil
import tempfile
import stage_code as sc
_alias = sc.gg_lookup_with_aliases(
    {'gg_unit_n00B_0025': 'gg_unit_n920_0251'}, {'unit:n00B': 'n920'})
check('stage_code: псевдоним с новым типом',
      _alias.get('gg_unit_n920_0025') == 'gg_unit_n920_0251'
      and _alias.get('gg_unit_n00B_0025') == 'gg_unit_n920_0251',
      str(_alias))
_tmp = tempfile.mkdtemp(prefix='gg_alias_')
try:
    os.makedirs(os.path.join(_tmp, 'trigger'))
    _p = os.path.join(_tmp, 'trigger', 'x.lml')
    io.open(_p, 'wb').write(
        ('Var   : gg_unit_n920_0025\nVar   : gg_unit_n00B_0025\n')
        .encode('utf-8'))
    sg.rewrite_unit_refs(
        _tmp, {'gg_unit_n00B_0025': 'gg_unit_n920_0251'},
        dry=False, log=lambda *a: None, mp={'unit:n00B': 'n920'})
    _txt = io.open(_p, encoding='utf-8').read()
    check('geometry: rewrite_unit_refs заменяет оба варианта',
          _txt.count('gg_unit_n920_0251') == 2
          and 'gg_unit_n920_0025' not in _txt
          and 'gg_unit_n00B_0025' not in _txt, _txt)
finally:
    shutil.rmtree(_tmp, ignore_errors=True)

print()
if fails:
    print('провалено (%d): %s' % (len(fails), '; '.join(fails)))
    sys.exit(1)
print('все проверки пройдены')
sys.exit(0)
