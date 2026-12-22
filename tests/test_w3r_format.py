# -*- coding: utf-8 -*-
# Проверка формата war3map.w3r (23.12): после id идут 4 байта погоды,
# C-строка звука переменной длины и 4 байта цвета. Проверяем, что
# parse_w3r читает записи с непустым звуком и не съезжает на следующие,
# и что обратная сборка совпадает байт в байт. Запуск:
# python tests/test_w3r_format.py
import io
import os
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


def build(recs):
    b = bytearray((5).to_bytes(4, 'little') + len(recs).to_bytes(4, 'little'))
    for r in recs:
        b += sg._w3r_rec_bytes(r['left'], r['bottom'], r['right'], r['top'],
                               r['name'], r['id'], r['tail'])
    return bytes(b)


print('1) синтетика: запись со звуком не сдвигает следующую')
r1 = {'left': 1.0, 'bottom': 2.0, 'right': 3.0, 'top': 4.0,
      'name': b'WaterSound 3\x00', 'id': 11,
      'tail': b'\x00\x00\x00\x00' + b'gg_snd_WaterStreamLoop1\x00' + b'\xff\x80\x80\xff'}
r2 = {'left': 5.0, 'bottom': 6.0, 'right': 7.0, 'top': 8.0,
      'name': b'Next\x00', 'id': 12,
      'tail': b'WOcw' + b'\x00' + b'\x00\xff\xff\xff'}
raw = build([r1, r2])
w = sg.parse_w3r(raw)
check('разобрано 2 записи', len(w['recs']) == 2, str(w['recs']))
check('звук первой', w['recs'][0]['sound'] == b'gg_snd_WaterStreamLoop1\x00',
      repr(w['recs'][0]['sound']))
check('вторая запись цела', w['recs'][1]['name'] == b'Next\x00'
      and w['recs'][1]['id'] == 12, str(w['recs'][1]))
check('погода второй', w['recs'][1]['weather'] == b'WOcw',
      repr(w['recs'][1]['weather']))
check('consumed == len', w['consumed'] == len(raw))
check('обратная сборка байт в байт',
      build([dict(x, tail=x['tail']) for x in w['recs']]) == raw)

print('2) реальная карта LOWWWWEX4 (если есть)')
p = r'C:\AgentLetta\LOWWWWEX4\map\war3map.w3r'
if os.path.isfile(p):
    b = io.open(p, 'rb').read()
    w = sg.parse_w3r(b)
    check('счётчик == числу записей', w['count'] == len(w['recs']),
          '%d != %d' % (w['count'], len(w['recs'])))
    check('лишних байт нет', w['consumed'] == len(b),
          '%d != %d' % (w['consumed'], len(b)))
    names = [r['name'].rstrip(b'\x00').decode('utf-8', 'replace')
             for r in w['recs']]
    check('Team2belongs читается как запись', 'Team2belongs' in names)
    ids = [r['id'] for r in w['recs']]
    check('id в разумных пределах', all(0 <= i < 100000 for i in ids))
    snd = [r for r in w['recs'] if r['sound'] != b'\x00']
    check('запись со звуком найдена', len(snd) >= 1, str(len(snd)))
else:
    print('  (файла нет — пропуск)')

print()
if fails:
    print('провалено (%d): %s' % (len(fails), '; '.join(fails)))
    sys.exit(1)
print('все проверки пройдены')
sys.exit(0)
