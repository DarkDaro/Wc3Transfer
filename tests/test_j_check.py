# -*- coding: utf-8 -*-
# Тесты tool_j_check (05.11, вечер 8) — искатель «ломающего парсер».
# Контракт:
#   - построчный список конструкций, которые чистый JASS2-парсер
#     (редактор/w3x2lni) не компилирует: vJass (library/struct/method/
#     private/...), CJass ({} в коде, #-директивы), jasshelper-директивы
#     (textmacro/runtextmacro/external), Zinc-зоны;
#   - ГЛОБАЛЫ: второй блок globals, блок после функций, инициализация
#     без constant, массив с инициализацией, code-массив, local в
#     globals, операторы внутри globals, constant без значения;
#     constant с литералом — чист, constant с вызовом — предупреждение;
#   - «library»/«{»/«#» в СТРОКАХ и КОММЕНТАРИЯХ — НЕ находка (маска зон
#     с экранированием \");
#   - диалектный файл: только строки-маркеры, стек/глобалы не считаются;
#   - native/type внутри function — объявление не на верхнем уровне;
#   - находка максимум одна на строку;
#   - вывод компактный (10 файлов x 8 строк), полный отчёт
#     j_check_report.txt рядом с картой (только при находках; --out —
#     всегда); монолит с находками даёт подсказку про пересборку;
#   - коды: 0 — чисто (предупреждения допустимы), 1 — есть ошибки,
#     2 — ошибка входа.
# Запуск: python3 tests/test_j_check.py (оффлайн, синтетика во tmp).
import io
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import tool_j_check as J  # noqa: E402

MONO_BROKEN = 'library cjLib75hJKJ initializer Init\nendlibrary\n'
MONO_CLEAN = ('function InitGlobals takes nothing returns nothing\n'
              'endfunction\n')

CASES = []


def case(name, fn):
    CASES.append((name, fn))


def cat(finds, c):
    return [f for f in finds if f[1] == c]


# ---------- scan_text (в памяти) ----------

case('чистый JASS: ни одной находки',
     lambda: J.scan_text(
         'function Foo takes nothing returns nothing\n'
         '    local integer i = 5\n'
         '    call BJDebugMsg("library{}#define")\n'
         '    // struct library {}\n'
         'endfunction\n', 'a.j') == [])

case('строка с экранированием не рвёт зоны',
     lambda: J.scan_text(
         'function Foo takes nothing returns nothing\n'
         '    call BJDebugMsg("сказал \\"library struct\\" всем")\n'
         'endfunction\n', 'b.j') == [])

case('library/endlibrary — 2 находки vjass',
     lambda: len(cat(J.scan_text(MONO_BROKEN, 'm.j'), 'vjass')) == 2)

case('struct/method/endmethod/endstruct — 4 находки',
     lambda: len(cat(J.scan_text(
         'struct S\n'
         '    method foo takes nothing returns nothing\n'
         '    endmethod\n'
         'endstruct\n', 's.j'), 'vjass')) == 4)

case('модификаторы private/static ловятся (endif легален)',
     lambda: len(cat(J.scan_text(
         'private function A takes nothing returns nothing\nendfunction\n'
         'static if DEBUG then\nendif\n', 'p.j'), 'vjass')) == 2)

case('{} и #-директива — cjass',
     lambda: len(cat(J.scan_text(
         'void F() {\n}\n#include "x.j"\n', 'c.j', True), 'cjass')) == 3)

case('textmacro: открытие, закрытие, runtextmacro',
     lambda: len(cat(J.scan_text(
         '//! textmacro TM takes A\n'
         'function F$A$ takes nothing returns nothing\n'
         'endfunction\n'
         '//! endtextmacro\n'
         '//! runtextmacro TM("x")\n', 't.j'), 'directive')) == 3)

case('тело textmacro не даёт лишних находок (function внутри — норм)',
     lambda: cat(J.scan_text(
         '//! textmacro TM takes A\n'
         'function F$A$ takes nothing returns nothing\n'
         'endfunction\n'
         '//! endtextmacro\n', 't2.j'), 'vjass') == []
     and len(cat(J.scan_text(
         '//! textmacro TM takes A\n'
         'function F$A$ takes nothing returns nothing\n'
         'endfunction\n'
         '//! endtextmacro\n', 't2.j'), 'directive')) == 2)

case('zinc зона: открытие+закрытие, конец без начала ловится',
     lambda: len(cat(J.scan_text(
         '//! zinc\nlibrary L {\n}\n//! endzinc\n', 'z.j'), 'zinc')) == 2
     and len(cat(J.scan_text('//! endzinc\n', 'z0.j'), 'zinc')) == 1)

case('незакрытая zinc/textmacro — находка в конце файла',
     lambda: 'не закрыта' in cat(J.scan_text('//! zinc\n{\n', 'z2.j'),
                                 'zinc')[-1][3])

case('глобалы: полный букет ошибок',
     lambda: len(cat(J.scan_text(
         'globals\n'
         '    integer gi = 5\n'
         '    integer array ga = null\n'
         '    code array gc\n'
         '    local integer lx\n'
         '    call DoNothing()\n'
         'endglobals\n', 'g.j'), 'globals')) == 5)

case('глобалы: constant с литералом чист, с вызовом — предупреждение',
     lambda: len(cat(J.scan_text(
         'globals\n'
         '    constant integer CC = 5\n'
         '    constant integer CB = GetMax()\n'
         'endglobals\n', 'g1.j'), 'globals')) == 1
     and cat(J.scan_text(
         'globals\n'
         '    constant integer CC = 5\n'
         '    constant integer CB = GetMax()\n'
         'endglobals\n', 'g1.j'), 'globals')[0][2] == J.SEV_WARN)

case('глобалы: constant без значения — ошибка',
     lambda: any('без значения' in x[3] for x in cat(J.scan_text(
         'globals\n    constant integer CC\nendglobals\n', 'g2.j'),
         'globals')))

case('globals после функций и второй блок',
     lambda: len(cat(J.scan_text(
         'function A takes nothing returns nothing\n'
         'endfunction\n'
         'globals\nendglobals\n', 'g3.j'), 'globals')) == 1
     and len(cat(J.scan_text(
         'globals\nendglobals\nglobals\nendglobals\n', 'g4.j'),
         'globals')) == 1
     and cat(J.scan_text(
         'globals\nendglobals\nglobals\nendglobals\n', 'g4.j'),
         'globals')[0][0] == 3)

case('native/type внутри function — decl',
     lambda: len(cat(J.scan_text(
         'function A takes nothing returns nothing\n'
         '    native DoX takes integer i returns nothing\n'
         'endfunction\n', 'n.j'), 'decl')) == 1)

case('диалектный файл: глобалы/стек не считаются, маркеры считаются',
     lambda: J.scan_text(
         'void F() {\n'
         '    integer x = 5\n'
         '}\n', 'd.j', True) == [f for f in J.scan_text(
             'void F() {\n    integer x = 5\n}\n', 'd.j', True)
             if f[1] in ('cjass', 'vjass')])

case('одна находка на строку (приоритет: vJass раньше глобалов)',
     lambda: len(J.scan_text(
         'private integer x = 5\n', 'one.j')) == 1)


# ---------- run_root (end-to-end во tmp) ----------

def mk_map(tmp, name, mono, extra=None):
    m = os.path.join(tmp, name)
    os.makedirs(os.path.join(m, 'map'))
    io.open(os.path.join(m, 'map', 'war3map.j'), 'wb').write(
        mono.encode('utf-8'))
    os.makedirs(os.path.join(m, 'trigger', 'TST'))
    io.open(os.path.join(m, 'trigger', 'TST', 'a.j'), 'wb').write(
        b'function f takes nothing returns nothing\nendfunction\n')
    if extra:
        for rel, text in extra.items():
            p = os.path.join(m, rel.replace('/', os.sep))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            io.open(p, 'wb').write(text.encode('utf-8'))
    return m


def ete():
    ok = True
    tmp = tempfile.mkdtemp(prefix='jcheck_test_')
    try:
        m = mk_map(tmp, 'CLEAN', MONO_CLEAN)
        t, problems = J.run_root(m)
        ok &= not problems
        ok &= 'с находками 0' in t or 'ломающих строк: 0' in t

        m2 = mk_map(tmp, 'BAD', MONO_BROKEN, extra={
            'trigger/TST/g.j':
                'function A takes nothing returns nothing\n'
                'endfunction\n'
                'globals\n    integer x = 5\nendglobals\n',
        })
        t2, problems2 = J.run_root(m2)
        ok &= problems2
        ok &= 'map/war3map.j' in t2
        ok &= 'cjLib75hJKJ' not in t2  # имена не печатаем, только суть
        ok &= 'пересобирается' in t2   # подсказка про источник
        ok &= 'trigger' in t2
        rp = os.path.join(m2, 'j_check_report.txt')
        ok &= os.path.exists(rp) and os.path.getsize(rp) > 0
        full = io.open(rp, 'rb').read().decode('utf-8-sig')
        ok &= 'ИНИЦИАЛИЗАЦИЯ'.lower() in full.lower() or 'constant' in full

        # компактность: много находок — сводка урезана с «... ещё»
        many = {('trigger/TST/many%d.j' % i): MONO_BROKEN
                for i in range(15)}
        m3 = mk_map(tmp, 'MANY', MONO_BROKEN, extra=many)
        t3, _p3 = J.run_root(m3)
        ok &= t3.count('library cjLib75hJKJ') == 0  # только суть, не код
        ok &= '... ещё' in t3

        # --out пишется даже для чистой карты
        op = os.path.join(tmp, 'always.txt')
        J.run_root(m, out_path=op)
        ok &= os.path.exists(op)

        # код выхода 2: нет каталога
        import subprocess
        r = subprocess.run(
            [sys.executable, os.path.join(ROOT, 'tool_j_check.py'),
             os.path.join(tmp, 'NOPE')],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        ok &= r.returncode == 2
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return ok


def main():
    fails = 0
    for name, fn in CASES:
        try:
            good = fn()
        except Exception as e:
            good = False
            print('  [ИСКЛ] %s: %r' % (name, e))
        if not good:
            fails += 1
            print('  [ПРОВАЛ] %s' % name)
    if not ete():
        fails += 1
        print('  [ПРОВАЛ] end-to-end (run_root во tmp)')
    total = len(CASES) + 1
    print('ТЕСТ tests/test_j_check: %s (%d/%d)'
          % ('OK' if fails == 0 else 'ЕСТЬ ПРОВАЛЫ', total - fails, total))
    return 0 if fails == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
