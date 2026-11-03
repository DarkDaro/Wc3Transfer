#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""tool_cjass_check.py — детектор CJass/Zinc-диалекта в .j-исходниках.

Зачем: классический чекер (tool_code_check.py) считает баланс по правилам
ЧИСТОГО JASS. Если карта писалась с препроцессором CJass (AdicHelper/JNGP)
или на Zinc, в исходниках есть {}-блоки, #директивы и C-операторы — чекер
сыплет фиктивным каскадом («endif без if», «endfunction без function»),
и большой счёт не показатель. Сам препроцессор CJass — виндовый тулчейн,
в утилиту он НЕ входит: инструмент НЕ компилирует код. Он:

  1. находит маркеры диалекта в map/war3map.j и trigger/**/*.j;
  2. классифицирует файлы: диалект (CJass/Zinc) или чистый JASS;
  3. для всех файлов проверяет баланс блоков с учётом {}: function/
     endfunction, if...then/endif, loop/endloop и парные {};
  4. печатает вердикт: каскад классического чекера на диалекте — шум.

Баланс понимает смешанный стиль: сигнатура `function F takes...` с телом
в {} (endfunction не требуется), `void F() {`, `} else {`, однострочные
`if (c) call X()` без блока, `//! import` в чистом JASS.

Запуск:
    python tool_cjass_check.py <папка карты lni или папка с .j>
    python tool_cjass_check.py --selftest      # самотест детектора

Код возврата: 0 — проблем нет, 1 — дисбаланс/самотест не прошёл.
"""
import io
import os
import re
import sys

# ---- маркеры диалекта (ищутся в строке БЕЗ литералов и комментариев);
# ---- всё перечисленное в чистом JASS невозможно
MARK_DIRECTIVE = re.compile(r'^\s*#\w+')          # #define/#include/#ifdef
MARK_CSIG = re.compile(r'^\s*(?:void|bool|int|float|real|integer|string)'
                       r'\s+([A-Za-z_]\w*)\s*\([^)]*\)')   # void Foo()
MARK_FOR = re.compile(r'\bfor\s*\(')
MARK_WHILEB = re.compile(r'\bwhile\s*\(.*\)\s*\{')
MARK_COPS = re.compile(r'\+\+|--|\+=|-=|\*=|/=|%=')
DIALECT_KEYS = ('#-директивы', 'C-сигнатуры', 'for()', 'while(){',
                'C-операторы')


def _code_part(line):
    """Строка без содержимого строковых литералов и без комментария.
    Возвращает (код, незакрыта_ли_строка)."""
    out = []
    ins = False
    i = 0
    n = len(line)
    while i < n:
        c = line[i]
        if ins:
            if c == '"':
                ins = False
                out.append('"')
            i += 1
            continue
        if c == '"':
            ins = True
            out.append('"')
            i += 1
            continue
        if c == '/' and i + 1 < n and line[i + 1] == '/':
            break
        out.append(c)
        i += 1
    return ''.join(out), ins


def _read(path):
    """(текст, bom, не_utf8_байт) — как в tool_code_check: surrogateescape."""
    raw = io.open(path, 'rb').read()
    bom = raw.startswith(b'\xef\xbb\xbf')
    s = raw.decode('utf-8', errors='surrogateescape').replace('\ufeff', '')
    bad = sum(1 for c in s if 0xDC80 <= ord(c) <= 0xDCFF)
    return s, bom, bad


def analyze_text(text, rel):
    """Анализ одного файла: маркеры диалекта + баланс блоков с учётом {}."""
    lines = text.replace('\ufeff', '').split('\n')
    marks = {'{}-блоки': 0, '#-директивы': 0, 'C-сигнатуры': 0,
             'for()': 0, 'while(){': 0, 'C-операторы': 0}
    blocks = []   # (строка, сообщение)
    parens = []   # строки с непарными круглыми скобками
    stack = []    # [kind, строка, сигнатура_без_тела]; kind: function/if/loop/brace
    for n, raw in enumerate(lines, 1):
        code, unclosed = _code_part(raw)
        if unclosed:
            blocks.append((n, 'незакрытая строка "'))
        if code.count('(') != code.count(')'):
            parens.append(n)
        st = code.strip()
        if not st:
            continue
        if st.startswith('//!'):
            continue  # jasshelper-директивы есть и в чистом JASS — не маркер
        w0 = st.split(None, 1)[0]
        if w0 == 'constant' and re.match(r'constant\s+function\b', st):
            w0 = 'function'
        mcs = None if w0 in ('function', 'native', 'constant') \
            else MARK_CSIG.match(st)
        # --- маркеры
        if '{' in code or '}' in code:
            marks['{}-блоки'] += 1
        if MARK_DIRECTIVE.match(st):
            marks['#-директивы'] += 1
        if mcs:
            marks['C-сигнатуры'] += 1
        if MARK_FOR.search(st):
            marks['for()'] += 1
        if MARK_WHILEB.search(st):
            marks['while(){'] += 1
        if MARK_COPS.search(st):
            marks['C-операторы'] += 1
        # --- баланс: ключевые слова, затем {} (} раньше { — для "} else {")
        pushed = False
        if w0 == 'function':
            stack.append(['function', n, True])
            pushed = True
        elif w0 == 'endfunction':
            if stack and stack[-1][0] == 'function':
                stack.pop()
            else:
                blocks.append((n, 'endfunction без function'))
        elif w0 == 'if':
            if re.search(r'\bthen\s*$', st):
                stack.append(['if', n, False])
                pushed = True
            # иначе — однострочный if или if(...){: блок держит {
        elif w0 == 'endif':
            if stack and stack[-1][0] == 'if':
                stack.pop()
            else:
                blocks.append((n, 'endif без if'))
        elif w0 == 'loop':
            stack.append(['loop', n, False])
            pushed = True
        elif w0 == 'endloop':
            if stack and stack[-1][0] == 'loop':
                stack.pop()
            else:
                blocks.append((n, 'endloop без loop'))
        elif mcs:
            # CJass-сигнатура void Foo() — тело в {} или на следующих строках
            stack.append(['function', n, True])
            pushed = True
        n_pop = code.count('}')
        n_push = code.count('{')
        if (not pushed and not n_pop and not n_push
                and stack and stack[-1][0] == 'function' and stack[-1][2]):
            # тело функции началось без {} — будет ждать endfunction
            stack[-1][2] = False
        for _ in range(n_pop):
            if stack and stack[-1][0] == 'brace':
                stack.pop()
            else:
                blocks.append((n, '} без { (или закрывает не тот блок)'))
        for _ in range(n_push):
            # сигнатура с телом в {}: function Foo takes... { / void F() {
            # / { на строке сразу после сигнатуры; иначе {} — свой блок
            if (stack and stack[-1][0] == 'function' and stack[-1][2]
                    and (st == '{' or w0 == 'function' or mcs)):
                stack[-1][0] = 'brace'
                stack[-1][2] = False
            else:
                stack.append(['brace', n, False])
            pushed = True
    for kind, n0, _s in stack:
        if kind == 'brace':
            blocks.append((len(lines),
                           'не закрыт { (открыт на строке %d)' % n0))
        else:
            blocks.append((len(lines), 'не закрыт %s (открыт на строке %d)'
                           % (kind, n0)))
    return {'rel': rel, 'marks': marks, 'blocks': blocks, 'parens': parens}


def is_dialect(marks):
    """Любой маркер — диалект: все они в чистом JASS невозможны."""
    return bool(marks['{}-блоки'] or marks['#-директивы']
                or marks['C-сигнатуры'] or marks['for()']
                or marks['while(){'] or marks['C-операторы'])


def collect(root):
    """[(rel, путь)] всех .j: map/war3map.j + trigger/**/*.j (или *.j в корне)."""
    files = []
    mj = os.path.join(root, 'map', 'war3map.j')
    if os.path.exists(mj):
        files.append((os.path.join('map', 'war3map.j'), mj))
    trig = os.path.join(root, 'trigger')
    if os.path.isdir(trig):
        for rp, _d, fs in os.walk(trig):
            for f in fs:
                if f.lower().endswith('.j'):
                    p = os.path.join(rp, f)
                    files.append((os.path.relpath(p, root), p))
    if not files:
        for f in sorted(os.listdir(root)):
            p = os.path.join(root, f)
            if f.lower().endswith('.j') and os.path.isfile(p):
                files.append((f, p))
    return sorted((rel.replace(os.sep, '/'), p) for rel, p in files)


def cap(items, n=15):
    if len(items) <= n:
        return items, ''
    return items[:n], ' ...и ещё %d' % (len(items) - n)


def run_root(root):
    files = collect(root)
    if not files:
        print('.j файлов не найдено (жду <каталог>/map/war3map.j,'
              ' trigger/**/*.j или *.j в корне)')
        return 1
    res = []
    n_lines = 0
    for rel, p in files:
        text, bom, bad = _read(p)
        n_lines += len(text.split('\n'))
        r = analyze_text(text, rel)
        r['bom'], r['bad'] = bom, bad
        res.append(r)
    dial = [r for r in res if is_dialect(r['marks'])]
    print('=== CJass: %s' % root)
    print('файлов .j: %d, строк: %d' % (len(res), n_lines))
    if dial:
        print('диалект (CJass/Zinc): %d файлов, чистый JASS: %d'
              % (len(dial), len(res) - len(dial)))
        dial.sort(key=lambda r: -sum(r['marks'].values()))
        for r in dial[:10]:
            parts = ['%s: %d' % (k, v) for k, v in r['marks'].items() if v]
            print('  %s — %s' % (r['rel'], '; '.join(parts)))
        if len(dial) > 10:
            print('  ...и ещё %d файлов' % (len(dial) - 10))
        print('ВЕРДИКТ: код на препроцессорном диалекте (CJass/Zinc).')
        print('  Классический «Код (JASS): проверить» по этим файлам сыплет')
        print('  фиктивным каскадом («endif без if», «endfunction без')
        print('  function») — это шум препроцессора, НЕ ошибки переноса.')
        print('  Препроцессор CJass (AdicHelper/JNGP) в утилите недоступен:')
        print('  компиляцию проверить нельзя — детектор только классифицирует')
        print('  код и проверяет баланс блоков с учётом {}.')
    else:
        print('маркеров диалекта (CJass/Zinc) не найдено: каскад от')
        print('  препроцессора НЕ объяснение падений — смотри обычный')
        print('  «Код (JASS): проверить».')
    errs = warns = 0
    for r in res:
        for ln, msg in r['blocks']:
            errs += 1
            print('  %s:%d — %s' % (r['rel'], ln, msg))
        if r['parens']:
            warns += 1
            sh, tl = cap(r['parens'], 8)
            print('  %s: непарные скобки на строках: %s%s'
                  % (r['rel'], ', '.join(str(x) for x in sh), tl))
        if r['bom']:
            warns += 1
            print('  %s: BOM в начале файла' % r['rel'])
        if r['bad']:
            warns += 1
            print('  %s: %d не-UTF8 байт (cp1251?)' % (r['rel'], r['bad']))
    if not errs:
        print('баланс блоков ({} + function/if/loop): чисто')
    print('=== CJass ИТОГ: ошибок баланса %d, предупреждений %d'
          % (errs, warns))
    return 1 if errs else 0


FIXTURES = [
    ('чистый JASS: if/then/endif, строковый литерал с фигурными',
     'function Foo takes nothing returns nothing\n'
     '    if (GetLoc() == null) then\n'
     '        call BJDebugMsg("a{b}c")\n'
     '    endif\n'
     'endfunction\n', False, 0),
    ('CJass: #define, void-сигнатура, {}-блоки, } else {',
     '#define BUF 12\n'
     'void Ice_Storm_Actions() {\n'
     "    if (GetUnitAbilityLevel(u, 'A000') > 0) {\n"
     '        call KillUnit(u)\n'
     '    } else {\n'
     '        call KillUnit(u)\n'
     '    }\n'
     '}\n', True, 0),
    ('CJass битый: не закрыт {',
     'void Broken() {\n'
     '    if (x != null) {\n'
     '        call KillUnit(x)\n'
     '}\n', True, 1),
    ('смешанный: сигнатура JASS, тело {}, внутри if/then/endif',
     'function Mixed takes nothing returns nothing\n'
     '{\n'
     '    if (true) then\n'
     '        call DoNothing()\n'
     '    endif\n'
     '}\n', True, 0),
    ('чистый JASS с //! import — не диалект',
     '//! import.LibraryHeader.j\n'
     'function Init takes nothing returns nothing\n'
     '    call DoNothing()\n'
     'endfunction\n', False, 0),
    ('смешение: JASS-функция, первое тело — if с {}-блоком',
     'function J takes nothing returns nothing\n'
     '    if (GetLoc() == null) {\n'
     '        call DoNothing()\n'
     '    }\n'
     'endfunction\n', True, 0),
]


def selftest():
    print('=== CJass: САМОТЕСТ детектора (карта не нужна)')
    ok = 0
    for i, (name, code, want_dial, want_errs) in enumerate(FIXTURES, 1):
        r = analyze_text(code, 'fixture%d.j' % i)
        got_dial = is_dialect(r['marks'])
        got_errs = len(r['blocks'])
        good = (got_dial == want_dial) and (got_errs == want_errs)
        ok += 1 if good else 0
        print('  [%s] %s' % ('OK' if good else 'ПРОВАЛ', name))
        print('      диалект: %s (ожидалось %s), блок-ошибок: %d'
              ' (ожидалось %d)' % (got_dial, want_dial, got_errs, want_errs))
        for ln, msg in r['blocks']:
            print('      %d — %s' % (ln, msg))
    print('=== САМОТЕСТ: %d/%d прошло' % (ok, len(FIXTURES)))
    return 0 if ok == len(FIXTURES) else 1


def main():
    if '--selftest' in sys.argv:
        return selftest()
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not args:
        print(__doc__)
        return 1
    root = args[0]
    if not os.path.isdir(root):
        print('нет каталога: %s' % root)
        return 1
    return run_root(root)


if __name__ == '__main__':
    sys.exit(main())
