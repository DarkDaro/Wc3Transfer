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
  3. для всех файлов проверяет баланс блоков с учётом {} И конструкций
     VJass (jasshelper): library/endlibrary, scope/endscope,
     struct/endstruct, module/endmodule, interface/endinterface,
     method/endmethod, static if ... then/endif, //! textmacro ...
     //! endtextmacro, //! zinc ... //! endzinc (внутри зоны Zinc
     JASS-правила не применяются), модификаторы
     private/public/readonly/override/stub; однострочные vJass-
     конструкции implement [optional]/delegate/keyword/hook — маркер,
     НЕ блок. method ВНУТРИ interface — объявление БЕЗ endmethod
     (с defaults или без) — НЕ блок (Interface.md jasshelper).
  4. печатает вердикт: каскад классического чекера на диалекте — шум;
     ПЕРВАЯ блок-ошибка файла — вероятная причина падения парсера
     редактора (дальше по файлу — каскад).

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
from tool_trig_scan import _str_close

# 04.12 (аудит): --help — ранний выход до разбора argv. Гейт
# tests/test_cli_parity.py сверяет флаги GUI с живым выводом --help
# (сильная проверка вместо сверки по исходнику). Текст собран из
# шапки файла скриптом scripts/add_help_flags.py.
_USAGE = """\
tool_cjass_check.py — справка (--help).



Флаги: --selftest

Полное описание — шапка файла и docs/PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)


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

# 04.11: VJass (jasshelper) — модификаторы доступа перед ключевым словом
VJ_MODS = ('private', 'public', 'static', 'readonly', 'override', 'stub')
VJ_OPEN = ('library', 'scope', 'struct', 'module', 'interface', 'method')
VJ_CLOSE = {
    'endlibrary': 'library', 'endscope': 'scope', 'endstruct': 'struct',
    'endmodule': 'module', 'endinterface': 'interface',
    'endmethod': 'method',
}
# 04.11: //! textmacro NAME [takes ...] — блочная директива препроцессора
TM_OPEN = re.compile(r'^\s*//!\s*textmacro\b')
TM_CLOSE = re.compile(r'^\s*//!\s*endtextmacro\b')
# 04.11 (вечер): //! zinc ... //! endzinc — зона кода Zinc (синтаксис
# НЕ JASS: библиотеки и функции в фигурных скобках). Между директивами
# JASS-правила баланса не применяются. Синтаксис по мануалу jasshelper
# (zinc-endzinc-preprocessor.md).
ZINC_OPEN = re.compile(r'^\s*//!\s*zinc\s*$')
ZINC_CLOSE = re.compile(r'^\s*//!\s*endzinc\s*$')
# 04.11 (вечер): однострочные vJass-конструкции (блоками НЕ являются):
#   implement [optional] Модуль   — вставка модуля в struct (Module.md)
#   implements X                  — не ключевое слово vJass, но встречается
#                                    в чужих картах — не падаем, помечаем
#   delegate Тип Имя              — делегат в struct (Delegate.md)
#   [private] keyword Имя         — предобъявление имени (keyword.md)
#   hook Функция Обработчик       — перехват нативов (hook.md)
# (04.11: static if ... then — блочный if VJass, закрывается endif —
#  покрывается _strip_mods: 'static' срезается, остаётся 'if ... then')
VJ_SINGLE = ('implement', 'implements', 'delegate', 'keyword', 'hook')


def _strip_mods(st):
    """04.11: срезать VJass-модификаторы доступа перед ключевым словом
    (private function / static method / readonly struct...). Нужно,
    иначе w0 = 'private' и блок-парсер не видит открытие function/method."""
    while True:
        m = re.match(r'^(\w+)\s+(\S.*)$', st)
        if m and m.group(1) in VJ_MODS and m.group(1) != 'if':
            st = m.group(2)
        else:
            return st


def _code_part_ex(line, in_blk=False):
    """Как _code_part, но с состоянием блочного комментария /* ... */ между
    строками. Возвращает (код, незакрыта_ли_строка, in_blk_после).
    19.12: /* */ (JassHelper/CJass) — комментарий, а не код; в т.ч.
    многострочный — без состояния содержимое комментариев считалось кодом.
    20.12: rawcode в одинарных кавычках ('}', '{', 'h910') вырезается
    как литерал — фигурные скобки/скобки внутри не синтаксис."""
    out = []
    i = 0
    n = len(line)
    while i < n:
        if in_blk:
            j = line.find('*/', i)
            if j < 0:
                return ''.join(out), False, True
            in_blk = False
            i = j + 2
            continue
        c = line[i]
        if c == '"':
            out.append('"')
            k = _str_close(line, i + 1)
            if k < 0:
                return ''.join(out), True, in_blk
            out.append('"')
            i = k
            continue
        if c == "'":
            j = line.find("'", i + 1)
            if j < 0:
                out.append("'")
                i += 1
                continue
            out.append("''")
            i = j + 1
            continue
        if c == '/' and line.startswith('//', i):
            break
        if c == '/' and line.startswith('/*', i):
            j = line.find('*/', i + 2)
            if j < 0:
                in_blk = True
                i = n
                break
            i = j + 2
            continue
        q = line.find('"', i)
        sq = line.find("'", i)
        sl = line.find('//', i)
        bl = line.find('/*', i)
        k = n
        for m in (q, sq, sl, bl):
            if m != -1 and m < k:
                k = m
        out.append(line[i:k])
        i = k
    return ''.join(out), False, in_blk


def _code_part(line):
    """Строка без содержимого строковых литералов и комментариев (// и
    /* */ внутри строки). Возвращает (код, незакрыта_ли_строка).
    Содержимое строки вырезается ЦЕЛИКОМ (остаются только кавычки);
    экранирование \\" и \\\\ внутри строк учитывается — "текст \\"слово\\""
    больше не считается незакрытой строкой (05.11, ночь).
    21.11 (v6.7.0): зонный str.find вместо посимвольного цикла.
    19.12: обёртка над _code_part_ex; блочный комментарий между
    строками держит состояние сам analyze_text."""
    code, unclosed, _blk = _code_part_ex(line, False)
    return code, unclosed


# 23.12: объявление глобала в globals-блоке — единый разбор для дедупа
# stage_code, проверок stage_verify/tool_code_check/tool_trigger_check и
# stage_globals. Учитывает модификаторы vJass (private/public/static/
# constant) перед типом, array и хвостовой комментарий (его срезает
# _code_part, строки внутри инициализаторов не мешают).
GLOBAL_DECL_RE = re.compile(
    r'^\s*'
    r'(?P<mods>(?:(?:private|public|protected|static|readonly|constant)\s+)*)'
    r'(?P<type>[A-Za-z_]\w*)\s+'
    r'(?P<array>array\s+)?'
    r'(?P<name>[A-Za-z_]\w*)'
    r'\s*(?:=.*)?$')
# Совместимость: группа 1 = тип, 2 = имя (как ждут потребители).
GLOBAL_DEF = re.compile(
    r'^\s*(?:(?:private|public|protected|static|readonly|constant)\s+)*'
    r'([A-Za-z_]\w*)\s+(?:array\s+)?([A-Za-z_]\w*)\s*(?:=.*)?$')


def parse_global_decl(line):
    """(тип, имя, array, private) для строки объявления глобала или None.
    Комментарии и содержимое строковых литералов не учитываются."""
    code, _unclosed = _code_part(line)
    if not code.strip():
        return None
    m = GLOBAL_DECL_RE.match(code.strip())
    if not m:
        return None
    mods = m.group('mods').split()
    return (m.group('type'), m.group('name'),
            bool(m.group('array')), 'private' in mods)


def _then_end(st):
    """Строка заканчивается на ключевое слово then (в т.ч. '0.0then')."""
    return re.search(r'(?<![A-Za-z_])then\s*$', st) is not None


# 19.12: с этих слов начинается оператор — значит, многострочное условие
# if/elseif оборвалось без then.
STMT_START = {
    'call', 'set', 'local', 'return', 'if', 'elseif', 'else', 'endif',
    'loop', 'endloop', 'exitwhen', 'function', 'endfunction', 'globals',
    'endglobals', 'debug', 'constant', 'native', 'type', 'scope', 'endscope',
    'library', 'endlibrary', 'struct', 'endstruct', 'method', 'endmethod',
    'module', 'endmodule', 'interface', 'endinterface', 'private', 'public',
    'static', 'readonly', 'override', 'stub',
}


def _after_then(st):
    """Текст после ключевого слова then в строке ('' если then в конце).
    None — then в строке не найден."""
    m = re.search(r'(?<![A-Za-z_])then\b', st)
    if not m:
        return None
    return st[m.end():].strip()


def _kw(st):
    """Первое слово строки (ключевое слово или идентификатор).
    19.12: 'if(...)then' без пробела после if — split(None) склеивал всё
    в один токен, if не открывался и каскадом шли ложные «endif без if»."""
    m = re.match(r'[A-Za-z_]\w*', st)
    return m.group(0) if m else ''


def _string_end(line):
    """Продолжение строкового литерала: индекс сразу за закрывающей
    кавычкой или -1, если строка ещё не закрыта. Учитывает \\" и \\\\.
    19.12: WE пишет многострочные строки в war3map.j сырыми переводами
    строк — это не незакрытая строка.
    20.12: единый разбор с tool_trig_scan._str_close (TD-20)."""
    return _str_close(line, 0)


def paren_track(code, n, stack, stray):
    """21.12: стек номеров строк для '(' / ')' в кодовой части строки.
    Вместо построчного count('(') != count(')') — многострочный вызов
    (в т.ч. разорванный блочным комментарием /* ... */) балансируется
    между строками. Незакрытые '(' остаются в stack (строка открытия),
    лишний ')' пишется в stray (строка)."""
    for ch in code:
        if ch == '(':
            stack.append(n)
        elif ch == ')':
            if stack:
                stack.pop()
            else:
                stray.append(n)


def _read(path):
    """(текст, bom, не_utf8_байт) — как в tool_code_check: surrogateescape."""
    raw = io.open(path, 'rb').read()
    bom = raw.startswith(b'\xef\xbb\xbf')
    s = raw.decode('utf-8', errors='surrogateescape').replace('\ufeff', '')
    bad = sum(1 for c in s if 0xDC80 <= ord(c) <= 0xDCFF)
    return s, bom, bad


def analyze_text(text, rel):
    """Анализ одного файла: маркеры диалекта + баланс блоков с учётом {}
    и VJass-конструкций."""
    lines = text.replace('\ufeff', '').split('\n')
    marks = {'{}-блоки': 0, '#-директивы': 0, 'C-сигнатуры': 0,
             'for()': 0, 'while(){': 0, 'C-операторы': 0, 'VJass': 0}
    blocks = []   # (строка, сообщение)
    parens = []   # строки с непарными круглыми скобками
    paren_stack = []   # 21.12: стек строк открытия '('
    paren_stray = []   # 21.12: строки лишних ')'
    stack = []    # [kind, строка, сигнатура_без_тела]; kind: function/if/
                  # loop/brace/method/library/scope/struct/module/interface/
                  # textmacro/zinc
    in_str = False   # внутри многострочного строкового литерала
    in_blk = False   # 19.12: внутри блочного комментария /* ... */
    str_line = 0
    str_paren_mark = (0, 0)
    pending_if = None   # (строка, 'if'|'elseif', было_двоеточие_открыто)
    for n, raw in enumerate(lines, 1):
        # 04.11 (вечер): //! zinc ... //! endzinc — зона Zinc (СИНТАКСИС
        # НЕ JASS: library X { ... }). Внутри зоны JASS-правила баланса,
        # скобки и маркеры НЕ применяются — Zinc потребляет jasshelper.
        # Проверка ПО СЫРОЙ строке, до _code_part (как у textmacro).
        if stack and stack[-1][0] == 'zinc':
            if ZINC_CLOSE.match(raw):
                stack.pop()
                marks['VJass'] += 1
            continue
        if in_str:
            k = _string_end(raw)
            if k < 0:
                continue        # строка всё ещё тянется
            in_str = False
            raw = raw[k:]       # хвост после закрывающей кавычки
        if ZINC_OPEN.match(raw):
            stack.append(['zinc', n, False])
            marks['VJass'] += 1
            continue
        if ZINC_CLOSE.match(raw):
            blocks.append((n, '//! endzinc без //! zinc'))
            continue
        code, unclosed, in_blk = _code_part_ex(raw, in_blk)
        if unclosed:
            if not in_str:
                str_line = n
                str_paren_mark = (len(paren_stack), len(paren_stray))
            in_str = True
        paren_track(code, n, paren_stack, paren_stray)
        # 04.11: //! textmacro — БЛОЧНАЯ директива, проверяется ПО СЫРОЙ
        # строке ДО _code_part-комментариев (иначе "//!" срезается как
        # комментарий и пустая строка уходит в continue). //! runtextmacro
        # и //! textmacroraw не матчатся (\b после textmacro).
        if TM_OPEN.match(raw):
            stack.append(['textmacro', n, False])
            marks['VJass'] += 1   # jasshelper-конструкция = диалект
            continue
        if TM_CLOSE.match(raw):
            if stack and stack[-1][0] == 'textmacro':
                stack.pop()
            else:
                blocks.append((n, '//! endtextmacro без //! textmacro'))
            continue
        st = code.strip()
        if not st:
            continue
        if pending_if is not None:
            pk, pl, _pb = pending_if
            kw0 = _kw(st)
            post = _after_then(st)
            if kw0 in STMT_START or kw0 in ('endif', 'else', 'elseif'):
                # условие оборвалось без then (двухстрочное условие без
                # then или синтаксическая ошибка) — точная строка if
                blocks.append((pl, '%s без then на строке if'
                               ' (редактор не поддерживает многострочные'
                               ' условия)' % pk))
                if pk == 'if':
                    stack.append(['if', pl, False])
                pending_if = None
                # текущая строка — обычный код, обрабатываем ниже
            else:
                if post is not None:
                    blocks.append((pl, '%s без then на строке if (then на'
                                   ' строке %d — редактор не поддерживает'
                                   ' многострочные условия)' % (pk, n)))
                    if post:
                        blocks.append((n, 'код после then на одной строке'
                                          ' с условием (редактор требует'
                                          ' переноса строки)'))
                    if pk == 'if':
                        stack.append(['if', pl, False])
                    pending_if = None
                continue
        if st.startswith('//!'):
            continue  # прочие jasshelper-директивы — не маркер и не блок
        w0 = _kw(st)
        if w0 == 'constant' and re.match(r'constant\s+function\b', st):
            w0 = 'function'
        # 04.11: VJass-модификаторы (private/static/...) перед словом
        st2 = _strip_mods(st)
        w02 = _kw(st2)
        # 19.12: constant function — легальный JASS; без снятия constant
        # блок function не открывался и шёл ложный «endfunction без function»
        if w02 == 'constant' and re.match(r'constant\s+function\b', st2):
            w02 = 'function'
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
        # 04.11 (вечер): однострочные vJass-конструкции — маркер диалекта,
        # блоком НЕ являются (implement/delegate/keyword/hook).
        # w02 (после срезания модификаторов): 'private keyword B' -> keyword
        if w02 in VJ_SINGLE:
            marks['VJass'] += 1
        # --- баланс: ключевые слова, затем {} (} раньше { — для "} else {")
        pushed = False
        if w02 == 'function':
            stack.append(['function', n, True])
            pushed = True
        elif w0 == 'endfunction':
            if stack and stack[-1][0] == 'function':
                stack.pop()
            else:
                blocks.append((n, 'endfunction без function'))
        elif w02 == 'if':
            # 19.12: 'if time > 0.0then' — WE пишет then вплотную к
            # числу/скобке; \b между 0 и t не срабатывает
            post = _after_then(st2)
            if post is not None:
                if post:
                    blocks.append((n, 'код после then на строке if'
                                      ' (редактор требует переноса строки)'))
                if not re.search(r'(?<![A-Za-z_])endif\b', post or ''):
                    stack.append(['if', n, False])
                    pushed = True
                # одна строка if..then..endif — блок не тянется
            elif '{' in code:
                pass  # CJass/Zinc: if(...){ — блок держит {
            elif in_blk:
                pending_if = ('if', n, False)
            else:
                blocks.append((n, 'if без then на строке if'
                                  ' (редактор не поддерживает условие'
                                  ' без then на строке if)'))
                # толкаем, чтобы endif ниже не сыпал каскад
                stack.append(['if', n, False])
                pushed = True
        elif w02 == 'elseif':
            post = _after_then(st2)
            if post is not None:
                if post:
                    blocks.append((n, 'код после then на строке elseif'
                                      ' (редактор требует переноса строки)'))
            elif '{' in code:
                pass
            elif in_blk:
                pending_if = ('elseif', n, False)
            else:
                blocks.append((n, 'elseif без then на строке elseif'
                                  ' (редактор не поддерживает условие'
                                  ' без then на строке elseif)'))
        elif w0 == 'else':
            _else_tail = st[4:].strip()
            if _else_tail and not _else_tail.startswith('if') \
                    and not _else_tail.startswith('{'):
                blocks.append((n, 'код после else на одной строке'
                                  ' (редактор требует переноса строки)'))
        elif w0 == 'endif':
            if stack and stack[-1][0] == 'if':
                stack.pop()
            else:
                blocks.append((n, 'endif без if'))
        elif w02 == 'loop':
            stack.append(['loop', n, False])
            pushed = True
        elif w0 == 'endloop':
            if stack and stack[-1][0] == 'loop':
                stack.pop()
            else:
                blocks.append((n, 'endloop без loop'))
        elif w0 in VJ_CLOSE:
            # 04.11: endlibrary/endscope/endstruct/endmodule/endinterface/
            # endmethod — закрывают ровно свой блок
            if stack and stack[-1][0] == VJ_CLOSE[w0]:
                stack.pop()
            else:
                _open = ('строке %d' % stack[-1][1]) if stack else '??'
                blocks.append((n, '%s без %s (вершина стека: %s, %s)'
                               % (w0, VJ_CLOSE[w0],
                                  stack[-1][0] if stack else 'пусто', _open)))
        elif w02 in VJ_OPEN:
            # 04.11: VJass-контейнер или метод; method может нести тело
            # в {} (как CJass-функция) — сигнатурный флаг True.
            # 04.11 (вечер): метод ВНУТРИ interface — объявление БЕЗ тела
            # (Interface.md: 'method toString takes... returns string'
            # без endmethod; 'defaults false' — тоже объявление). Не блок.
            if w02 == 'method' and stack and stack[-1][0] == 'interface':
                marks['VJass'] += 1
            else:
                stack.append([w02, n, w02 == 'method'])
                pushed = True
                marks['VJass'] += 1
        elif mcs:
            # CJass-сигнатура void Foo() — тело в {} или на следующих строках
            stack.append(['function', n, True])
            pushed = True
        n_pop = code.count('}')
        n_push = code.count('{')
        if (not pushed and not n_pop and not n_push
                and stack and stack[-1][0] in ('function', 'method')
                and stack[-1][2]):
            # тело функции/метода началось без {} — будет ждать end*
            stack[-1][2] = False
        for _ in range(n_pop):
            if stack and stack[-1][0] == 'brace':
                stack.pop()
            else:
                blocks.append((n, '} без { (или закрывает не тот блок)'))
        for _ in range(n_push):
            # сигнатура с телом в {}: function Foo takes... { / void F() {
            # / method M takes... { / { на строке сразу после сигнатуры;
            # иначе {} — свой блок
            if (stack and stack[-1][0] in ('function', 'method')
                    and stack[-1][2]
                    and (st == '{' or w02 in ('function', 'method') or mcs)):
                stack[-1][0] = 'brace'
                stack[-1][2] = False
            else:
                stack.append(['brace', n, False])
            pushed = True
    if in_str:
        blocks.append((str_line, 'незакрытая строка "'))
        # 21.12: скобки строки, оборванной незакрытой кавычкой, — каскад
        # от той же ошибки, не отдельная «непарная скобка»
        del paren_stack[str_paren_mark[0]:]
        del paren_stray[str_paren_mark[1]:]
    if pending_if is not None:
        _pk, _pl, _pb = pending_if
        blocks.append((_pl, '%s без then (условие оборвалось без then)'
                       % _pk))
    for kind, n0, _s in stack:
        if kind == 'brace':
            blocks.append((len(lines),
                           'не закрыт { (открыт на строке %d)' % n0))
        else:
            blocks.append((len(lines), 'не закрыт %s (открыт на строке %d)'
                           % (kind, n0)))
    parens = sorted(set(paren_stack) | set(paren_stray))
    return {'rel': rel, 'marks': marks, 'blocks': blocks, 'parens': parens}


def is_dialect(marks):
    """Любой маркер — диалект: все они в чистом JASS невозможны."""
    return bool(marks['{}-блоки'] or marks['#-директивы']
                or marks['C-сигнатуры'] or marks['for()']
                or marks['while(){'] or marks['C-операторы']
                or marks.get('VJass'))


def collect(root):
    """[(rel, путь)] всех .j: map/war3map.j + trigger/**/*.j (или *.j в корне).
    07.11 вечер: отключённые (Disab в catalog.lml) .j пропускаются — их
    код редактор на сейве НЕ компилирует (ложные находки диалекта).
    Возвращает (список, сколько отключённых пропущено).
    09.11 (v6.4.5): root может быть ОДНИМ файлом .j (селектор «файл» в
    GUI, например war3map.j) — возвращается только он, без фильтра Disab
    (явная цель)."""
    if os.path.isfile(root):
        return [(os.path.basename(root), root)], 0
    files = []
    mj = os.path.join(root, 'map', 'war3map.j')
    if os.path.exists(mj):
        files.append((os.path.join('map', 'war3map.j'), mj))
    trig = os.path.join(root, 'trigger')
    disabled = set()
    try:
        import stage_triggers as _st
        disabled = set(_st.disabled_j_paths(root) or ())
    except Exception:
        disabled = set()
    n_dis = 0
    if os.path.isdir(trig):
        for rp, _d, fs in os.walk(trig):
            for f in fs:
                if f.lower().endswith('.j'):
                    p = os.path.join(rp, f)
                    if (os.path.relpath(p, root).replace(os.sep, '/')
                            in disabled):
                        n_dis += 1
                        continue
                    files.append((os.path.relpath(p, root), p))
    if not files:
        for f in sorted(os.listdir(root)):
            p = os.path.join(root, f)
            if f.lower().endswith('.j') and os.path.isfile(p):
                files.append((f, p))
    return sorted((rel.replace(os.sep, '/'), p) for rel, p in files), n_dis


def cap(items, n=15):
    if len(items) <= n:
        return items, ''
    return items[:n], ' ...и ещё %d' % (len(items) - n)


def run_root(root):
    files, n_dis = collect(root)
    if not files:
        print('.j файлов не найдено (жду <каталог>/map/war3map.j,'
              ' trigger/**/*.j или *.j в корне)')
        return 1
    if n_dis:
        print('отключено (Disab в catalog.lml): %d файлов .j пропущено — '
              'их код редактор НЕ компилирует' % n_dis)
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
    ('05.11 (ночь): экранирование \\" в строках — не рвёт разбор',
     'function Foo takes nothing returns nothing\n'
     '    if (SubString(s, 0, 1) == "\\"") then\n'
     '        call BJDebugMsg("сказал \\"привет\\" всем")\n'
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
    # 04.11: VJass (jasshelper) — баланс понимает библиотеки/структуры/методы
    ('VJass: library+struct+method+static if+private function',
     'library MyLib initializer Init\n'
     '    struct Data\n'
     '        integer x\n'
     '        private method foo takes nothing returns nothing\n'
     '            if (this.x > 0) then\n'
     '                call BJDebugMsg("a")\n'
     '            endif\n'
     '        endmethod\n'
     '    endstruct\n'
     '    private function Init takes nothing returns nothing\n'
     '        static if DEBUG_MODE then\n'
     '            call BJDebugMsg("dbg")\n'
     '        endif\n'
     '    endfunction\n'
     'endlibrary\n', True, 0),
    ('VJass битый: endmethod без method (метод вырезан)',
     'library L\n'
     '    struct S\n'
     '        integer x\n'
     '        endmethod\n'
     '    endstruct\n'
     'endlibrary\n', True, 1),
    ('VJass битый: не закрыт struct',
     'struct S\n'
     '    method foo takes nothing returns nothing\n'
     '        call BJDebugMsg("x")\n'
     '    endmethod\n', True, 1),
    ('VJass: //! textmacro с функцией внутри, runtextmacro не блок',
     '//! textmacro MakeUnit takes ID, NAME\n'
     'function Create$NAME$ takes nothing returns nothing\n'
     '    call CreateUnit(Player(0), $ID$, 0, 0, 270)\n'
     'endfunction\n'
     '//! endtextmacro\n'
     '//! runtextmacro MakeUnit("hfoo", "Footman")\n', True, 0),
    ('VJass+CJass: method с телом в {}',
     'struct S\n'
     '    method foo takes integer i returns nothing\n'
     '    {\n'
     '        call BJDebugMsg("x")\n'
     '    }\n'
     'endstruct\n', True, 0),
    # 04.11 (вечер): interface-методы БЕЗ тела/defaults — НЕ блоки
    ('VJass: interface с method-объявлением без тела и defaults',
     'interface printable\n'
     '    method toString takes nothing returns string\n'
     '    method onStrike takes real x returns boolean defaults false\n'
     'endinterface\n'
     'struct S extends printable\n'
     '    integer v\n'
     '    method toString takes nothing returns string\n'
     '        return I2S(this.v)\n'
     '    endmethod\n'
     'endstruct\n', True, 0),
    ('VJass: implement модуля (+optional), delegate, keyword, hook',
     'module MyRepeatModule\n'
     '    method repeat1000 takes nothing returns nothing\n'
     '    endmethod\n'
     'endmodule\n'
     'struct S\n'
     '    implement MyRepeatModule\n'
     '    implement optional OtherModule\n'
     '    delegate A deleg\n'
     '    private keyword B\n'
     'endstruct\n'
     'hook RemoveUnit onRemoval\n', True, 0),
    ('VJass: stub method — модификатор, тело и endmethod обычные',
     'struct Parent\n'
     '    stub method xx takes nothing returns nothing\n'
     '        call BJDebugMsg("Parent")\n'
     '    endmethod\n'
     'endstruct\n', True, 0),
    ('Zinc: //! zinc ... //! endzinc — JASS-правила внутри не применяются',
     '//! zinc\n'
     'library HelloWorld\n'
     '{\n'
     '    function onInit()\n'
     '    {\n'
     '         BJDebugMsg("Hello World");\n'
     '    }\n'
     '}\n'
     '//! endzinc\n', True, 0),
    ('Zinc битый: //! zinc без //! endzinc',
     '//! zinc\n'
     'library HelloWorld\n'
     '{\n'
     '    function onInit()\n'
     '    {\n'
     '         BJDebugMsg("Hello World");\n'
     '    }\n'
     '}\n', True, 1),
    # 19.12: JASS из WE (war3map.j донора FW): if(...)then без пробела
    # после if и многострочные строковые литералы.
    ('WE-JASS: if(...)then без пробела — блок if открывается',
     'function F takes nothing returns nothing\n'
     'if(IsUnitType(GetDyingUnit(),UNIT_TYPE_HERO)==true)then\n'
     'return\n'
     'endif\n'
     'endfunction\n', False, 0),
    ('WE-JASS: многострочная строка — не незакрытая строка',
     'function F takes nothing returns nothing\n'
     'call CreateQuestBJ(0,"Заголовок","Первая строка\n'
     'Вторая строка)\n'
     'Третья строка")\n'
     'endfunction\n', False, 0),
    ('WE-JASS: строка реально не закрыта до конца файла — ловится',
     'function F takes nothing returns nothing\n'
     'endfunction\n'
     'call BJDebugMsg("начало без конца\n', False, 1),
    ('JASS: constant function — endfunction закрывает function',
     'constant function F takes nothing returns integer\n'
     '    return 1\n'
     'endfunction\n', False, 0),
    ('WE-JASS: then вплотную к числу (0.0then) — блок if открывается',
     'function F takes nothing returns nothing\n'
     'if time > 0.0then\n'
     '    call DoNothing()\n'
     'endif\n'
     'endfunction\n', False, 0),
    # 19.12: pjass/редактор не поддерживает многострочные условия и
    # однострочные if с оператором после then; блок-комментарии /* */
    # (в т.ч. многострочные) — зона комментария.
    ('WE-JASS: многострочное условие (then на второй строке) — ловится',
     'function Cond takes nothing returns nothing\n'
     '    if GetWidgetLife(u) > 0.405 /*\n'
     '    */ and IsUnitEnemy(u, p) then\n'
     '        call Action()\n'
     '    endif\n'
     'endfunction\n', False, 1),
    ('JASS: if без then — ловится на строке if (не каскадом endif)',
     'function F takes boolean a returns nothing\n'
     '    if a\n'
     '        call DoNothing()\n'
     '    endif\n'
     'endfunction\n', False, 1),
    ('JASS: elseif без then — ловится на строке elseif',
     'function F takes boolean a returns nothing\n'
     '    if a then\n'
     '        call DoNothing()\n'
     '    elseif a\n'
     '        call DoNothing()\n'
     '    endif\n'
     'endfunction\n', False, 1),
    ('JASS: оператор после then на одной строке — ловится',
     'function F takes boolean a returns nothing\n'
     '    if a then call DoNothing()\n'
     '    endif\n'
     'endfunction\n', False, 1),
    ('JASS: блок-комментарий /* */ (в т.ч. между строк) — не код',
     'function F takes boolean a returns nothing\n'
     '    /* if\ne\nendif\n*/\n'
     '    if a /* inline */ then\n'
     '        call DoNothing()\n'
     '    endif\n'
     'endfunction\n', False, 0),
    # 21.12 (аудит): многострочный вызов с блочными комментариями между
    # аргументами — скобки сбалансированы между строками, не ложная пара.
    ('JASS: многострочный вызов через /* */ — скобки сбалансированы',
     'function F takes nothing returns nothing\n'
     '    call CastFrostnovaToTarget(/*\n'
     '        */ DS_Target, /* caster\n'
     '        */ DS_Source, /* dmg\n'
     '        */ 0.0 /* ignore\n'
     '        */)\n'
     'endfunction\n', False, 0),
    ('JASS: открытая ( не закрыта до конца файла — ловится',
     'function F takes nothing returns nothing\n'
     '    call Foo(\n'
     '        call Bar()\n'
     'endfunction\n', False, 0, 1),
    ('JASS: лишний закрывающий ) — ловится на своей строке',
     'function F takes nothing returns nothing\n'
     '    call Foo())\n'
     'endfunction\n', False, 0, 1),
]


def selftest():
    print('=== CJass: САМОТЕСТ детектора (карта не нужна)')
    ok = 0
    for i, fx in enumerate(FIXTURES, 1):
        name, code, want_dial, want_errs = fx[:4]
        want_parens = fx[4] if len(fx) > 4 else 0
        r = analyze_text(code, 'fixture%d.j' % i)
        got_dial = is_dialect(r['marks'])
        got_errs = len(r['blocks'])
        got_parens = len(r['parens'])
        good = ((got_dial == want_dial) and (got_errs == want_errs)
                and (got_parens == want_parens))
        ok += 1 if good else 0
        print('  [%s] %s' % ('OK' if good else 'ПРОВАЛ', name))
        print('      диалект: %s (ожидалось %s), блок-ошибок: %d'
              ' (ожидалось %d)' % (got_dial, want_dial, got_errs, want_errs))
        if got_parens != want_parens:
            print('      непарных скобок: %d (ожидалось %d): строки %s'
                  % (got_parens, want_parens, r['parens']))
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
    if not os.path.isdir(root) and not os.path.isfile(root):
        print('нет каталога/файла: %s' % root)
        return 1
    return run_root(root)


if __name__ == '__main__':
    sys.exit(main())
