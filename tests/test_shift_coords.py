# -*- coding: utf-8 -*-
# Самотест сдвига координат в коде (07.11). Инцидент LOWSG (LOWWWWDEMO,
# прогон 00:11): verify упал «ДИСБАЛАНС СКОБОК: 1-Init.j глубина -31».
# Корень: паттерны Rect/SetRect/Location заканчивались на \b ПОСЛЕ
# последнего числа и не поглощали закрывающую скобку вызова, а замена
# её дописывала — каждый сдвинутый вызов получал лишний ')'. В 1-Init.j
# донора ровно 31 Rect -> глубина -31; 4-PortalCheckTop.j /
# 5-PortalCheckBot.j / 5-HandleCounter.j -> -1. Заодно \b откатывал
# последний литерал с '2688.' на '2688' (граница слова на точке не
# сходится) — точечный стиль донора терялся.
# Контракт после фикса:
#   - построчный баланс скобок сохраняется (как в stage_verify.paren_depth);
#   - значения сдвинуты верно при оффсете [-18944, 7424];
#   - точечный стиль литералов ('2688.') сохранён во ВСЕХ аргументах;
#   - нечисловые аргументы (GetLocationX и пр.) не трогаются;
#   - угол CreateUnit (5-й арг) не сдвигается;
#   - счётчики stats растут.
# Запуск: python3 tests/test_shift_coords.py (оффлайн). Коды 0/1/2.
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import stage_code  # noqa: E402

DX, DY = -18944.0, 7424.0

fails = []


def check(name, cond, detail=''):
    if cond:
        print('  ok:', name)
    else:
        fails.append(name)
        print('  FAIL:', name, ('| ' + detail) if detail else '')


def line_bal(text):
    """Построчный дисбаланс как в stage_verify.paren_depth:
    комментарии и строковые литералы вырезаются, ( и ) считаются."""
    bad = []
    for i, l in enumerate(text.splitlines(), 1):
        if l.strip().startswith('//'):
            continue
        i2 = l.find('//')
        if i2 >= 0:
            l = l[:i2]
        l2 = re.sub(r'"[^"]*"', '""', l)
        if l2.count('(') != l2.count(')'):
            bad.append((i, l.strip()))
    return bad


print('1) Rect: точечный стиль донора, все 4 аргумента')
src = 'set r = Rect(-4128., 1952., -3200., 2688.)'
st = {'rect': 0, 'loc': 0, 'unit': 0}
out = stage_code.shift_coords_in_code(src, DX, DY, st)
print('   IN :', src)
print('   OUT:', out)
check('баланс строки 0', bal_ := (out.count('(') == out.count(')')), out)
check('значения (-23072, 9376, -22144, 10112)',
      'Rect(-23072., 9376., -22144., 10112.)' in out, out)
check('точки сохранены во всех литералах', out.count('.') == 4, out)
check('stats.rect == 1', st['rect'] == 1, str(st))

print('2) Rect: целые литералы')
src = 'set r = Rect(0, 0, 128, 256)'
out = stage_code.shift_coords_in_code(src, DX, DY, st)
print('   OUT:', out)
check('баланс строки 0', out.count('(') == out.count(')'), out)
check('значения (-18944, 7424, -18816, 7680)',
      'Rect(-18944, 7424, -18816, 7680)' in out, out)

print('3) SetRect: 1-й арг (переменная) не тронут, скобка одна')
src = "call SetRect(gg_rct_Arena, 1., 2., 3., 4.)"
out = stage_code.shift_coords_in_code(src, DX, DY, st)
print('   OUT:', out)
check('баланс строки 0', out.count('(') == out.count(')'), out)
check('переменная на месте', 'SetRect(gg_rct_Arena, -18943., 7426., -18941., 7428.)' in out, out)

print('4) Location: обе координаты, точечный стиль')
src = 'set p = Location(100., 200.)'
out = stage_code.shift_coords_in_code(src, DX, DY, st)
print('   OUT:', out)
check('баланс строки 0', out.count('(') == out.count(')'), out)
check('значения (-18844, 7624) с точками', 'Location(-18844., 7624.)' in out, out)

print('5) CreateUnit: координаты сдвинуты, угол (5-й арг) не тронут')
src = "call CreateUnit(p, 'H000', 100., 200., 270.)"
out = stage_code.shift_coords_in_code(src, DX, DY, st)
print('   OUT:', out)
check('баланс строки 0', out.count('(') == out.count(')'), out)
check('угол 270. на месте', "270." in out, out)
check('координаты сдвинуты', "'H000', -18844., 7624." in out, out)

print('6) Нечисловые выражения не трогаются')
src = 'call SetRect(r, GetLocationX(l), GetLocationY(l), 128., 256.)'
out = stage_code.shift_coords_in_code(src, DX, DY, st)
check('SetRect с выражениями не сдвинут', out == src, out)
src = 'set x = GetRectMinX(r)'
out = stage_code.shift_coords_in_code(src, DX, DY, st)
check('GetRectMinX не тронут', out == src, out)

print('7) Регресс инцидента: 31 Rect как в 1-Init.j — файл цел')
src = '\n'.join('set r%d = Rect(%d., %d., %d., %d.)'
                % (i, -4128 - i, 1952 + i, -3200 - i, 2688 + i)
                for i in range(31))
out = stage_code.shift_coords_in_code(src, DX, DY, st)
bad = line_bal(out)
check('построчный баланс всех 31 строк 0/0', not bad, str(bad[:3]))
check('31 Rect обработан', st['rect'] >= 32, str(st))

print('8) Вызов в хвосте строки и вложенный вызов')
src = 'call Foo(1, Rect(1., 2., 3., 4.)) + Bar()'
out = stage_code.shift_coords_in_code(src, DX, DY, st)
bad = line_bal(out)
check('баланс 0 при вложении и хвосте', not bad, str(bad) + ' | ' + out)

print()
if fails:
    print('ПРОВАЛЕНО: %d — %s' % (len(fails), ', '.join(fails)))
    sys.exit(1)
print('ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ')
sys.exit(0)
