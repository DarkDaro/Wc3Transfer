# -*- coding: utf-8 -*-
"""Тесты tool_paren_repair (07.11, инцидент LOWSG: лишние ')' в доноре).

Запуск: python3 tests/test_paren_repair.py — коды 0/1. Офлайн.
"""
import io
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tool_paren_repair as tpr  # noqa: E402

OK = True


def check(name, cond):
    global OK
    print(('  ok: ' if cond else '  FAIL: ') + name)
    OK = OK and cond


def bal(text):
    return sum(tpr._balance(l) for l in text.split('\n'))


def main():
    tmp = tempfile.mkdtemp(prefix='paren_repair_')

    # 1) реальная строка из 1-Init.j донора (кандидат C из симуляции)
    src = ('set udg_rct_Miners_Arena=Rect(-4128., 1952., -2496., 3904).)\n'
           'set udg_rct_X=Rect(-14720., 8832., -14528., 9024).)\n')
    new, fixes = tpr.repair_text(src)
    check('2 лишних скобки найдено', len(fixes) == 2)
    check('баланс стал 0', bal(new) == 0)
    check('координаты не тронуты',
          '-4128., 1952., -2496., 3904.)' in new)
    check('хвост ровно one ")" после точки',
          new.split('\n')[0].endswith('3904.)'))

    # 2) Location-кейс (5-HandleCounter.j)
    new2, f2 = tpr.repair_text('set P[i]=Location(0, 0))\n')
    check('Location: скобка удалена', bal(new2) == 0 and len(f2) == 1)
    check('Location: аргументы целы', 'Location(0, 0)' in new2)

    # 3) чистый файл не трогается
    clean = ('function A takes nothing returns nothing\n'
             '    call SetRect(gg_rct_A, -1., 2., -3., 4.)\n'
             '    // ) в комментарии\n'
             '    set s = "строка ) ) ) с скобками"\n'
             'endfunction\n')
    new3, f3 = tpr.repair_text(clean)
    check('чистый файл: 0 правок', f3 == [] and new3 == clean)

    # 4) накопительный минус на следующей строке (многострочный вызов)
    multi = 'call Foo(a,\n         b))\n'
    new4, f4 = tpr.repair_text(multi)
    check('многострочный: минус на строке 2', len(f4) == 1 and f4[0][0] == 2)
    check('многострочный: баланс 0', bal(new4) == 0)

    # 5) нехватка скобки (баланс +1) — НЕ правится автоматически
    plus = 'call Foo(a, b\n'
    new5, f5 = tpr.repair_text(plus)
    check('нехватка: 0 правок', f5 == [] and bal(new5) == 1)

    # 6) CLI: отчёт не пишет, --fix пишет + .bak
    p = os.path.join(tmp, '1-Init.j')
    io.open(p, 'w', encoding='utf-8').write(src)
    rc = tpr.main([p])
    check('отчёт: код 0, файл не изменён',
          rc == 0 and io.open(p, encoding='utf-8').read() == src)
    rc = tpr.main([p, '--fix'])
    fixed = io.open(p, encoding='utf-8').read()
    baks = [x for x in os.listdir(tmp) if x.endswith('.bak_paren1')]
    check('--fix: файл исправлен', rc == 0 and bal(fixed) == 0)
    check('--fix: бэкап создан', len(baks) == 1)
    check('--fix: бэкап = оригинал', io.open(
        os.path.join(tmp, baks[0]), encoding='utf-8').read() == src)

    # 7) регресс инцидента: 31 Rect как в 1-Init.j
    many = ''.join('set r%d=Rect(-4128., 1952., -2496., 3904).)\n' % i
                   for i in range(31))
    new7, f7 = tpr.repair_text(many)
    check('31 Rect: 31 правка, баланс 0',
          len(f7) == 31 and bal(new7) == 0)

    # 8) экранирование \" и \\ внутри строк — грамматика pjass token.l
    #    (21.11, TD-20): счётчик без экранирования давал на
    #    call F("a\"")        ложный +1 (ложный ДИСБАЛАНС в verify),
    #    call F("x\" ) \"y")  ложный -1 — --fix вырезал бы ')' ВНУТРИ
    #    строки (молчаливая порча донора)
    check('экранирование: call F("a\\"") — баланс 0',
          tpr._balance('call F("a\\"")') == 0)
    esc = 'call F("x\\" ) \\"y")\n'
    new8, f8 = tpr.repair_text(esc)
    check('экранирование: строка не порчена --fix-ом',
          f8 == [] and new8 == esc and bal(esc) == 0)

    print('ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ' if OK else 'ЕСТЬ ПРОВАЛЫ')
    return 0 if OK else 1


if __name__ == '__main__':
    sys.exit(main())
