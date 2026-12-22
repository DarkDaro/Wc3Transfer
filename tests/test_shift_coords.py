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
    """Построчный дисбаланс. 21.11 (согласованность): счётчик ЕДИН с
    stage_verify.paren_depth — tool_paren_repair._balance (автомат
    строк/комментариев)."""
    from tool_paren_repair import _balance
    bad = []
    for i, l in enumerate(text.splitlines(), 1):
        if _balance(l):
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

# 07.11b: повтор инцидента 05:03 — те же -31/-1/-1/-1 при зелёных тестах:
# в логе прогон давал '...11328).)' — почерк СТАРОГО кода. Причина:
# донор пишет КОМПАКТНО, без пробелов после запятой
# (findstr: 'set udg_rct_Miners_Arena=Rect(-4128.,1952.,-2496.,3904.)'),
# а тесты гоняли только стиль с пробелами. Реальные строки донора —
# в регрессию. Строка 557 подтверждена findstr на машине владельца;
# порталы/HandleCounter восстановлены обратным сдвигом из лога verify.
print('9) Реальные строки донора LOWSG: компактный стиль, без пробелов')
real_cases = [
    # 1-Init.j:557 — точная строка донора (findstr владельца)
    ('  set udg_rct_Miners_Arena=Rect(-4128.,1952.,-2496.,3904.)',
     '  set udg_rct_Miners_Arena=Rect(-23072., 9376., -21440., 11328.)'),
    # 4-PortalCheckTop.j / 5-PortalCheckBot.j — восстановлены из вывода
    # verify (выход минус оффсет), компактный точечный стиль
    ('    set udg_rct_Oblast_Teleporta_Arena_Top=Rect(4224.,1408.,4416.,1600.)',
     '    set udg_rct_Oblast_Teleporta_Arena_Top=Rect(-14720., 8832., -14528., 9024.)'),
    ('    set udg_rct_Oblast_Teleporta_Arena_Bot=Rect(4224.,-32.,4416.,160.)',
     '    set udg_rct_Oblast_Teleporta_Arena_Bot=Rect(-14720., 7392., -14528., 7584.)'),
    # 5-HandleCounter.j — Location без точек
    ('    set P[i]=Location(0, 0)',
     '    set P[i]=Location(-18944, 7424)'),
    ('    set P[i]=Location(0,0)',
     '    set P[i]=Location(-18944, 7424)'),
]
for src, expect in real_cases:
    st2 = {'rect': 0, 'loc': 0, 'unit': 0}
    out = stage_code.shift_coords_in_code(src, DX, DY, st2)
    check('баланс 0: %s' % src.strip()[:52],
          out.count('(') == out.count(')'), repr(out))
    check('совпадает: %s' % expect.strip()[:52], out == expect, repr(out))

# 07.11b: предохранитель — если сдвиг меняет баланс скобок строки,
# строка откатывается к исходной (класс ошибки «лишняя скобка»
# становится невозможным). Тест: подменяем _shift_line на сломанный.
print('10) Предохранитель: сломанный сдвиг откатывается построчно')
_orig_shift_line = stage_code._shift_line


def _broken_shift_line(line, dx, dy, st3):
    r = _orig_shift_line(line, dx, dy, st3)
    # симуляция старого бага: каждая заменённая строка получает лишний ')'
    return r.replace(')', '))') if r != line else r


stage_code._shift_line = _broken_shift_line
src = 'set a = Rect(1., 2., 3., 4.)\nset b = 5'
out = stage_code.shift_coords_in_code(src, DX, DY, st)
stage_code._shift_line = _orig_shift_line
bad = line_bal(out)
check('баланс сохранён при сломанном сдвиге', not bad,
      str(bad) + ' | ' + repr(out))
check('сломанная строка откачена к исходной (не сдвинута)',
      'set a = Rect(1., 2., 3., 4.)' in out, repr(out))
check('чистая строка не тронута', 'set b = 5' in out, repr(out))

# 07.11c: донор LG сам в прошлом был приёмником и несёт хвосты «).)»
# (лишняя ')' перед хвостовым '.' реала). Такие строки чинятся на лету
# ДО сдвига, донор на диске не меняется. Контракт: баланс после починки
# ровно 0; починенная строка затем сдвигается как нормальная.
print('11) Унаследованная порча «).)»: починка + сдвиг')
corrupt_cases = [
    # 1-Init.j:557 в битом доноре (сигнатура b0fe254: «...3904).)»)
    ('set udg_rct_Miners_Arena=Rect(-4128.,1952.,-2496.,3904).)',
     'set udg_rct_Miners_Arena=Rect(-23072., 9376., -21440., 11328.)'),
    # 5-HandleCounter.j:11 — Location, целые
    ('    set P[i]=Location(0, 0).)',
     '    set P[i]=Location(-18944, 7424.)'),
    # порча вне координатных нативов — тоже снимается (то же правило,
    # что tool_paren_repair), сдвигать тут нечего
    ('set x=Foo(1).)',
     'set x=Foo(1.)'),
    # хвостовой комментарий не мешает
    ('set y=Rect(1.,2.,3.,4).) // arena',
     'set y=Rect(-18943., 7426., -18941., 7428.) // arena'),
]
st3 = {'rect': 0, 'loc': 0, 'unit': 0}
for src, expect in corrupt_cases:
    out = stage_code.shift_coords_in_code(src, DX, DY, st3)
    check('баланс 0: %s' % src.strip()[:48],
          out.count('(') == out.count(')'), repr(out))
    check('починено и сдвинуто: %s' % expect.strip()[:48],
          out == expect, repr(out))
check('счётчик repaired >= 4', st3.get('repaired', 0) >= 4, str(st3))

# 07.11c: легальный «минус» строки — продолжение выражения на следующей
# строке (закрывающая скобка на другой строке). Чинить такое НЕЛЬЗЯ.
print('12) Продолжение выражения (скобка на следующей строке) не трогается')
src = 'call Foo(a,\n         b)\nset c = 1'
st4 = {'rect': 0, 'loc': 0, 'unit': 0, 'repaired': 0}
out = stage_code.shift_coords_in_code(src, DX, DY, st4)
check('текст не изменился', out == src, repr(out))
check('repaired == 0', st4['repaired'] == 0, str(st4))

print('13) 22.12: все мировые нативы, литерал+выражение, таблицы X/Y')
cases13 = [
    ('call SetUnitPosition(u, 100., 200.)',
     'call SetUnitPosition(u, -18844., 7624.)'),
    ('call DestroyEffect(AddSpecialEffect("e.mdl", 100., 200.))',
     'call DestroyEffect(AddSpecialEffect("e.mdl", -18844., 7624.))'),
    ('call PanCameraToTimed(100., 200., .0)',
     'call PanCameraToTimed(-18844., 7624., .0)'),
    ('call CameraSetupSetDestPosition(cam, 100., 200., .0)',
     'call CameraSetupSetDestPosition(cam, -18844., 7624., .0)'),
    ('call GroupEnumUnitsInRange(g, 100., 200., 3000., null)',
     'call GroupEnumUnitsInRange(g, -18844., 7624., 3000., null)'),
    ('call CreateFogModifierRadius(p, FOG_OF_WAR_VISIBLE, 1024., 100., 200., true, false)',
     'call CreateFogModifierRadius(p, FOG_OF_WAR_VISIBLE, 1024., -18844., 7624., true, false)'),
    ('call CreateTexttag("t", .03, 255, 100., 200., .0, .0, .0, 9999999.)',
     'call CreateTexttag("t", .03, 255, -18844., 7624., .0, .0, .0, 9999999.)'),
    ("call CreateUnit(p, 'H000', 1900.+dist, -8000., 270.)",
     "call CreateUnit(p, 'H000', -17044.+dist, -576., 270.)"),
    ('set udg_Rune_X[1]=1220.', 'set udg_Rune_X[1]=-17724.'),
    ('set udg_Rune_Y[1]=-4740.', 'set udg_Rune_Y[1]=2684.'),
    ("call CreateItem('I01E', .0, .0)",
     "call CreateItem('I01E', -18944.0, 7424.0)"),
    ('call SetUnitFacing(u, 100.)', 'call SetUnitFacing(u, 100.)'),
    ('call SetTextTagLifespan(t, 100.)', 'call SetTextTagLifespan(t, 100.)'),
    # 23.12: SG 3-Start_Beorn_Den.j:798 — координата-выражение в скобках,
    # раньше весь вызов пропускался и SetUnitPosition оставался без сдвига
    ('call SetUnitPosition(Picked,2090.,(-8300.+dist))',
     'call SetUnitPosition(Picked, -16854., (-876.+dist))'),
    ("call CreateUnit(p, 'H000', 1900.+dist, (-8000.)+d2, 270.)",
     "call CreateUnit(p, 'H000', -17044.+dist, (-576.)+d2, 270.)"),
]
st14 = {'rect': 0, 'loc': 0, 'unit': 0, 'other': 0, 'vars': 0}
src = 'call SetUnitPosition(u, 100., yc)'
out = stage_code.shift_coords_in_code(src, DX, DY, st14)
check('14: нечисловой аргумент — вызов не сдвинут целиком',
      out == src, out)
st13 = {'rect': 0, 'loc': 0, 'unit': 0, 'other': 0, 'vars': 0}
for src, expect in cases13:
    out = stage_code.shift_coords_in_code(src, DX, DY, st13)
    check('13: %s' % src.strip()[:56], out == expect, repr(out))
check('13: счётчики других нативов и таблиц',
      st13.get('other', 0) >= 8 and st13.get('vars', 0) == 2, str(st13))

print()
if fails:
    print('ПРОВАЛЕНО: %d — %s' % (len(fails), ', '.join(fails)))
    sys.exit(1)
print('ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ')
sys.exit(0)
