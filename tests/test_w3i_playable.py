# -*- coding: utf-8 -*-
# Самотест игровой (playable) области из w3i (07.11). Запрос пользователя:
# «чтобы объекты не выходили за игровую область» — doo/units (и w3r, если
# включён) отсеиваются теперь по ИГРОВОЙ области приёмника, а не по всему
# полю w3e. Прямоугольник восстанавливается из war3map.w3i: после 3 int и
# 4 строк идут float[8] cameraBounds и 4 int ДОПОЛНЕНИЯ (лево, право, низ,
# верх — клеток рельефа вне игровой зоны):
#   x0 = поле_x0 + лево*128, x1 = поле_x1 - право*128,
#   y0 = поле_y0 + низ*128,  y1 = поле_y1 - верх*128.
# Поле для тестов — реальный приёмник LOWSG: X [-26624..18560],
# Y [-13824..14976] (353x225 тайлов).
# Запуск: python3 tests/test_w3i_playable.py (оффлайн). Коды 0/1/2.
import os
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import stage_geometry  # noqa: E402

fails = []


def check(name, cond, detail=''):
    if cond:
        print('  ok:', name)
    else:
        fails.append(name)
        print('  FAIL:', name, ('| ' + detail) if detail else '')


def make_w3i(left, right, bottom, top, floats=None, cut=None):
    """Синтетический war3map.w3i: 3 int + 4 строки + float[8] + 4 дополнения
    (+2 int ширина/высота — парсером не используются). cut = обрезать байты
    в конце (проверка усечённого файла)."""
    b = struct.pack('<3i', 28, 5, 603)
    for s in (b'LOWWWWDEMO', b'DarkDaro', b'test map description', b'1'):
        b += s + b'\x00'
    if floats is None:
        floats = (0.0,) * 8
    b += struct.pack('<8f', *floats)
    b += struct.pack('<4i', left, right, bottom, top)
    b += struct.pack('<2i', 353, 225)
    if cut:
        b = b[:-cut]
    return b


def write_map(w3i_bytes):
    d = tempfile.mkdtemp(prefix='w3i_test_')
    if w3i_bytes is not None:
        with open(os.path.join(d, 'war3map.w3i'), 'wb') as fh:
            fh.write(w3i_bytes)
    return d


# поле приёмника LOWSG
FX0, FY0, FX1, FY1 = -26624.0, -13824.0, 18560.0, 14976.0

print('1) Прямой расчёт: дополнения 8/2/3/6 тайла')
d = write_map(make_w3i(8, 2, 3, 6))
r = stage_geometry.parse_w3i_playable(d, FX0, FY0, FX1, FY1)
check('прямоугольник возвращён', r is not None)
if r:
    check('x0 = -26624 + 8*128 = -25600', abs(r[0] - (-25600.0)) < 0.01, str(r))
    check('y0 = -13824 + 3*128 = -13440', abs(r[1] - (-13440.0)) < 0.01, str(r))
    check('x1 = 18560 - 2*128 = 18304', abs(r[2] - 18304.0) < 0.01, str(r))
    check('y1 = 14976 - 6*128 = 14208', abs(r[3] - 14208.0) < 0.01, str(r))

print('2) Нулевые дополнения: игровая область = всё поле')
d = write_map(make_w3i(0, 0, 0, 0))
r = stage_geometry.parse_w3i_playable(d, FX0, FY0, FX1, FY1)
check('игровая область = поле', r == (FX0, FY0, FX1, FY1), str(r))

print('3) Сверка с float cameraBounds (порядок LRBT: лево,право,низ,верх)')
r2 = (-25600.0, -13440.0, 18304.0, 14208.0)
fl_lrbt = (r2[0], r2[2], r2[1], r2[3], 0.0, 0.0, 0.0, 0.0)
d = write_map(make_w3i(8, 2, 3, 6, floats=fl_lrbt))
r = stage_geometry.parse_w3i_playable(d, FX0, FY0, FX1, FY1)
check('прямоугольник тот же при совпавших float', r == r2, str(r))

print('4) Сверка с float cameraBounds (порядок LBRT: лево,низ,право,верх)')
fl_lbrt = (r2[0], r2[1], r2[2], r2[3], 0.0, 0.0, 0.0, 0.0)
d = write_map(make_w3i(8, 2, 3, 6, floats=fl_lbrt))
r = stage_geometry.parse_w3i_playable(d, FX0, FY0, FX1, FY1)
check('прямоугольник тот же при совпавших float', r == r2, str(r))

print('5) Отрицательное дополнение — отказ (игровая = всё поле)')
d = write_map(make_w3i(-1, 2, 3, 6))
r = stage_geometry.parse_w3i_playable(d, FX0, FY0, FX1, FY1)
check('вернулся None', r is None, str(r))

print('6) Дополнения съедают всё поле (лево+право > ширины поля) — отказ')
d = write_map(make_w3i(180, 180, 100, 100))
r = stage_geometry.parse_w3i_playable(d, FX0, FY0, FX1, FY1)
check('вернулся None', r is None, str(r))

print('7) Усечённый файл (обрыв внутри дополнений) — отказ без падения')
d = write_map(make_w3i(8, 2, 3, 6, cut=10))
r = stage_geometry.parse_w3i_playable(d, FX0, FY0, FX1, FY1)
check('вернулся None', r is None, str(r))

print('8) Нет NUL в строках (битый файл) — отказ без падения')
bad = struct.pack('<3i', 28, 5, 603) + b'A' * 4096
d = write_map(bad)
r = stage_geometry.parse_w3i_playable(d, FX0, FY0, FX1, FY1)
check('вернулся None', r is None, str(r))

print('9) Файла w3i нет — отказ')
d = write_map(None)
r = stage_geometry.parse_w3i_playable(d, FX0, FY0, FX1, FY1)
check('вернулся None', r is None, str(r))

print('10) Малое поле (16x16 тайла) с нулевыми дополнениями — валидно')
d = write_map(make_w3i(0, 0, 0, 0))
r = stage_geometry.parse_w3i_playable(d, 0.0, 0.0, 2048.0, 2048.0)
check('игровая область = поле', r == (0.0, 0.0, 2048.0, 2048.0), str(r))

print('11) Дополнение больше поля (право=30 тайла при поле 16) — отказ')
d = write_map(make_w3i(0, 30, 0, 0))
r = stage_geometry.parse_w3i_playable(d, 0.0, 0.0, 2048.0, 2048.0)
check('вернулся None', r is None, str(r))

print('12) Повторный вызов на том же файле стабилен')
d = write_map(make_w3i(8, 2, 3, 6))
r1 = stage_geometry.parse_w3i_playable(d, FX0, FY0, FX1, FY1)
r2b = stage_geometry.parse_w3i_playable(d, FX0, FY0, FX1, FY1)
check('результаты идентичны', r1 == r2b and r1 == (-25600.0, -13440.0, 18304.0, 14208.0), str(r1))

print('13) tool_map_resize: расширение поля + w3i (сдвиг origin, camera_bound)')
import tool_map_resize as tmr  # noqa: E402
rc = tmr.selftest()
check('selftest tool_map_resize код 0', rc == 0, 'rc=%r' % rc)

print('14) tool_move_area: перенос блока (w3e/wpm/shd/doo/units/w3r/Rect в .j)')
import tool_move_area as tma  # noqa: E402
rc = tma.selftest()
check('selftest tool_move_area код 0', rc == 0, 'rc=%r' % rc)

print('15) utils/place_offset.py: подбор и проверка offset (selftest)')
sys.path.insert(0, os.path.join(ROOT, 'utils'))
import place_offset  # noqa: E402
rc = place_offset.selftest()
check('selftest place_offset код 0', rc == 0, 'rc=%r' % rc)

print()
if fails:
    print('ПРОВАЛЕНО (%d): %s' % (len(fails), '; '.join(fails)))
    sys.exit(1)
print('ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ')
sys.exit(0)
