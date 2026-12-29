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

print('2b) 29.12: merge_w3r — конфликт имён и повторный прогон')
import tempfile  # noqa: E402
import shutil  # noqa: E402

_tmp = tempfile.mkdtemp(prefix='w3r_merge_')


def _mk_map(root, recs):
    d = os.path.join(root, 'map')
    os.makedirs(d, exist_ok=True)
    b = bytearray((5).to_bytes(4, 'little') + len(recs).to_bytes(4, 'little'))
    for i, (nm, l, bo, r, t) in enumerate(recs, 1):
        b += sg._w3r_rec_bytes(l, bo, r, t, nm.encode('utf-8') + b'\x00',
                               i, b'\x00' * 4 + b'\x00' + b'\xff\x80\x80\xff')
    io.open(os.path.join(d, 'war3map.w3r'), 'wb').write(bytes(b))


_sm = os.path.join(_tmp, 'src')
_tm = os.path.join(_tmp, 'tgt')
_mk_map(_sm, [('Clash', 0, 0, 10, 10), ('Own', 5, 5, 6, 6)])
_mk_map(_tm, [('Clash', 0, 0, 10, 10), ('Keep', 1, 1, 2, 2)])
_st = sg.merge_w3r(os.path.join(_sm, 'map'), os.path.join(_tm, 'map'),
                   100.0, 200.0, '', dry=False)
_wm = sg.parse_w3r(io.open(os.path.join(_tm, 'map', 'war3map.w3r'),
                           'rb').read())
_bm = {r['name'].split(b'\x00', 1)[0].decode(): r for r in _wm['recs']}
check('конфликт имени (другие границы) -> Clash_2 со сдвигом',
      'Clash_2' in _bm and _bm['Clash_2']['left'] == 100.0
      and _bm['Clash']['left'] == 0.0 and 'Own' in _bm,
      str(sorted(_bm)))
check('ref_map: gg_rct_Clash -> gg_rct_Clash_2',
      (_st or {}).get('ref_map') == {'gg_rct_Clash': 'gg_rct_Clash_2'},
      str(_st))
_st2 = sg.merge_w3r(os.path.join(_sm, 'map'), os.path.join(_tm, 'map'),
                    100.0, 200.0, '', dry=False)
_wm2 = sg.parse_w3r(io.open(os.path.join(_tm, 'map', 'war3map.w3r'),
                            'rb').read())
check('повторный прогон не задваивает области',
      len(_wm2['recs']) == len(_wm['recs']) and _st2['added'] == 0
      and _st2['dup'] == 2,
      'added=%s dup=%s n=%d' % (_st2['added'], _st2['dup'], len(_wm2['recs'])))
shutil.rmtree(_tmp, ignore_errors=True)

print()
if fails:
    print('провалено (%d): %s' % (len(fails), '; '.join(fails)))
    sys.exit(1)
print('все проверки пройдены')
sys.exit(0)
