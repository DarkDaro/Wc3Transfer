# -*- coding: utf-8 -*-
# Проверка переноса ландшафта (23.12): влезание поля донора, allow_clip,
# предупреждение о неводных клетках, коридоры geometry.w3e.corridors.
# Использует реальные w3e LOWWWWEX4 и ForestWarriors2, если они есть;
# без них проверки пропускаются. Запуск: python tests/test_geometry_landscape.py
import contextlib
import io
import os
import shutil
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import stage_geometry  # noqa: E402

TGT = r'C:\AgentLetta\LOWWWWEX4\map\war3map.w3e'
SRC = r'C:\w3x2lni_enUS_v2.7.2\ForestWarriors2\map\war3map.w3e'

fails = []


def check(name, cond, detail=''):
    if cond:
        print('  ok:', name)
    else:
        fails.append(name)
        print('  FAIL:', name, ('| ' + detail) if detail else '')


if not (os.path.isfile(TGT) and os.path.isfile(SRC)):
    print('нет исходных w3e (LOWWWWEX4/FW) — проверки пропущены')
    sys.exit(0)

t = stage_geometry.parse_w3e(TGT)
s = stage_geometry.parse_w3e(SRC)

print('1) коридор rect: клетка меняется на сушу с нужной высотой')
cfg = {'corridors': [{'rect': [t['cx'] + 128, t['cy'] + 128,
                               t['cx'] + 255, t['cy'] + 255],
                      'height': 123.5, 'water': False}]}
merged, n = stage_geometry.apply_corridors(s, t, t['tiles'], cfg, 0, 0)
o = (1 * t['Mx'] + 1) * 7
cell = merged[o:o + 7]
h = (struct.unpack('<H', cell[0:2])[0] - 8192) / 4.0
check('изменена 1 клетка', n == 1, str(n))
check('высота 123.5', abs(h - 123.5) < 0.01, str(h))
check('клетка сухая', not (cell[6] & 0x02), str(list(cell)))

print('2) коридор from/to + width: вода и текстура приёмника')
t_names = [t['gt'][i:i + 4].decode('ascii') for i in range(0, len(t['gt']), 4)]
tile = t_names[-1]
cfg = {'corridors': [{'from': [t['cx'] + 256, t['cy'] + 256],
                      'to': [t['cx'] + 512, t['cy'] + 256],
                      'width': 128, 'height': 50.0, 'tile': tile,
                      'water': True}]}
merged, n = stage_geometry.apply_corridors(s, t, t['tiles'], cfg, 0, 0)
check('клетки изменены', n > 0, str(n))
o = (2 * t['Mx'] + 2) * 7
cell = merged[o:o + 7]
check('вода выставлена', bool(cell[6] & 0x02), str(list(cell)))
check('текстура выставлена', (cell[4] & 0x0F) == t_names.index(tile),
      '%d / %d' % (cell[4] & 0x0F, t_names.index(tile)))

print('3) старый offset не влезает: без allow_clip перенос отклоняется')
tmp = tempfile.mkdtemp(prefix='geo_land_')
try:
    sw = os.path.join(tmp, 'src')
    tw = os.path.join(tmp, 'tgt')
    os.makedirs(sw)
    os.makedirs(tw)
    shutil.copy2(SRC, os.path.join(sw, 'war3map.w3e'))
    shutil.copy2(TGT, os.path.join(tw, 'war3map.w3e'))
    cfg_w3e = {'enabled': True, 'tile_map': {'Agrs': 'Ydrt'}}
    r = stage_geometry.place_w3e(sw, tw, -18944.0, 7424.0, True,
                                 dict(cfg_w3e), None)
    check('отклонено (None)', r is None, str(r))
    r = stage_geometry.place_w3e(sw, tw, -18944.0, 7424.0, True,
                                 dict(cfg_w3e, allow_clip=True), None)
    check('allow_clip=true: высоты есть', r is not None)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        r = stage_geometry.place_w3e(sw, tw, -18432.0, 6656.0, True,
                                     dict(cfg_w3e), None)
    check('новый offset влезает: высоты есть', r is not None)
    check('offset кратен 128: нет ложного предупреждения',
          'не кратен 128' not in buf.getvalue(), buf.getvalue())
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        stage_geometry.place_w3e(sw, tw, -18382.0, 6656.0, True,
                                 dict(cfg_w3e), None)
    check('смещение на 50 (не кратно 128): предупреждение есть',
          'не кратен 128' in buf.getvalue(), buf.getvalue())

    print('4) применение на временной копии с коридором')
    cfg_apply = dict(cfg_w3e, corridors=[
        {'rect': [t['cx'] + 128, t['cy'] + 128,
                  t['cx'] + 255, t['cy'] + 255],
         'height': 77.0}])
    before = open(os.path.join(tw, 'war3map.w3e'), 'rb').read()
    r = stage_geometry.place_w3e(sw, tw, -18432.0, 6656.0, False,
                                 cfg_apply, None)
    after = open(os.path.join(tw, 'war3map.w3e'), 'rb').read()
    check('файл изменился', r is not None and before != after)
    t2 = stage_geometry.parse_w3e(os.path.join(tw, 'war3map.w3e'))
    o = (1 * t2['Mx'] + 1) * 7
    h = (struct.unpack('<H', t2['tiles'][o:o + 2])[0] - 8192) / 4.0
    check('коридор в записанном файле', abs(h - 77.0) < 0.01, str(h))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('5) автоподбор тайлсетов по словарю (02.01)')
s_gt = b'AgrsAdrtArckAvin'
t_gt = b'YgsbYdrt'
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    tmap, new_gt = stage_geometry.terrain_tile_map(s_gt, t_gt)
check('Agrs -> Ygsb (трава)', tmap[0] == 0, str(tmap))
check('Adrt -> Ydrt (земля)', tmap[1] == 1, str(tmap))
check('по умолчанию список плиток не расширяется',
      new_gt == t_gt and b'Arck' not in new_gt, str(new_gt))
check('Arck -> аналог из палитры (не -1)', tmap[2] >= 0, str(tmap))
check('Avin -> трава-аналог', tmap[3] >= 0, str(tmap))
check('автоподбор пишет пояснения в лог',
      'автоподбор' in buf.getvalue(), buf.getvalue())
with contextlib.redirect_stdout(io.StringIO()):
    tmap_e, new_gt_e = stage_geometry.terrain_tile_map(
        s_gt, t_gt, auto_extend=True)
check('auto_extend=true: Arck дописан в extend',
      b'Arck' in new_gt_e and tmap_e[2] == 2,
      str(tmap_e) + ' ' + str(new_gt_e))
with contextlib.redirect_stdout(io.StringIO()):
    tmap2, _ = stage_geometry.terrain_tile_map(
        s_gt, t_gt, custom_map={'Agrs': 'Ydrt'})
check('ручной tile_map не перетирается', tmap2[0] == 1, str(tmap2))
with contextlib.redirect_stdout(io.StringIO()):
    tmap3, gt3 = stage_geometry.terrain_tile_map(s_gt, t_gt, auto=False)
check('auto=false: прежнее поведение (-1 и без extend)',
      tmap3[0] == -1 and gt3 == t_gt, str(tmap3))

print('6) oncliffs-декор при разных тайлсетах клифов (02.01)')
check('FW и LOWWWWEX4: клифы разные -> oncliffs запрещён',
      stage_geometry.cliff_decor_allowed({}, os.path.dirname(SRC),
                                         os.path.dirname(TGT)) is False)
check('одинаковые w3e: oncliffs разрешён',
      stage_geometry.cliff_decor_allowed({}, os.path.dirname(TGT),
                                         os.path.dirname(TGT)) is True)
check('явное decor_oncliffs=true перебивает автоопределение',
      stage_geometry.cliff_decor_allowed({'decor_oncliffs': True},
                                         os.path.dirname(SRC),
                                         os.path.dirname(TGT)) is True)
check('явное decor_oncliffs=false всегда запрещает',
      stage_geometry.cliff_decor_allowed({'decor_oncliffs': False},
                                         os.path.dirname(TGT),
                                         os.path.dirname(TGT)) is False)

if fails:
    print('провалено (%d): %s' % (len(fails), '; '.join(fails)))
    sys.exit(1)
print('все проверки пройдены')
sys.exit(0)
