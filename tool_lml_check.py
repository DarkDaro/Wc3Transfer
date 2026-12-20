# -*- coding: utf-8 -*-
# tool_lml_check.py — проверка .lml по ЭТАЛОННОЙ грамматике парсера w3x2lni
# (09.11, v6.4.7). Повод: в дереве и списке триггеров .lml и в
# записываемых именах мог оказаться лишний или невидимый символ — роняет
# парсеры и не даёт найти ошибки; после записи новых триггеров из донора
# в приёмник искать в первую очередь там.
#
# ЭТАЛОН: w3x2lni парсит .lml C++-модулем lml (actboy168/lml, src/LmlParse.h,
# подключён w3x2lni как субмодуль 3rd/lml, make.lua: lm:lua_dll 'lml').
# Именно он читает catalog.lml/variable.lml/GUI-.lml при lni->w3x.
# Грамматика (по LmlParse.h, дословно):
#   - BOM в начале файла пропускается; в середине — часть содержимого;
#   - отступ = ТОЛЬКО пробелы (' '), таб/юникод-пробел отступ не считают;
#   - строка: значение (ключ), пробелы, опц. ':', значение; дальше ТОЛЬКО
#     конец строки — иначе ошибка «'\n' expected near 'X'»;
#   - нецитированное значение кончается на : ' пробел таб \v \f \n \r \0 —
#     пробел/таб/апостроф/двоеточие ВНУТРИ нецитированного значения =
#     «'\n' expected» (значение надо закавычить);
#   - цитированное '...' — '' внутри = экранированный апостроф (конкатенация);
#     перенос строки внутри кавычек ДОПУСКАЕТСЯ парсером (многострочная
#     строка) — но ломает наши splitlines-парсеры и каталог-склейку;
#   - НЕЗАКРЫТАЯ кавычка до конца файла: цикл C++ читает память за буфером —
#     UB/крэш парсера (буквально «роняет парсер»);
#   - NUL-байт: parse_value останавливается, parse() выходит — ВСЁ после NUL
#     молча игнорируется (потеря секций без ошибки);
#   - \r\n / \n / \r все допустимы (incline понимает все три).
#
# Проверки:
#  E1 незакрытая кавычка до конца файла (UB/крэш lml-парсера);
#  E2 непроцитированное значение с пробелом/табом/апострофом/двоеточием
#     (ошибка «'\n' expected» — надо закавычить);
#  E3 таб в отступе (отступ считается только пробелами — строка уезжает
#     на чужой уровень дерева, структура молча ломается);
#  E4 NBSP/юникод-пробел в отступе (то же, глазом не видно);
#  E5 мусор после значения (в т.ч. ПРОБЕЛ/ТАБ после нецитированного
#     значения и второе «:» — «'\n' expected»);
#  E6 NUL-байт (молчаливая обрезка файла: всё после теряется);
#  E7 перенос строки внутри кавычек (парсер стерпит, наши парсеры и
#     каталожная склейка — нет, запись разваливается);
#  W1 U+FFFD (запечённая порча кодировки: в имени ломает файл/InitTrig-
#     связку; возникает при decode errors='replace' + перезаписи);
#  W2 BOM в начале файла (lml пропустит, но purge/поиск секций наших
#     инструментов с BOM не работает -> дубли секций при перезаписи);
#  W3 BOM/невидимка в середине файла;
#  W4 смешанные концы строк (CR без LF рядом с CRLF/LF);
#  W5 невидимки (zero-width, bidi, аннотации, юникод-пробелы) в тексте;
#  W6 неканонический отступ (не кратен 4) — парсер свяжет строку
#     с чужим уровнем БЕЗ ошибки (20.11, R-03/TD-13);
#  каталог (catalog.lml):
#  S1 отступ записи не 4 пробела; S2 отступ флага не 8;
#  S3 неизвестная флаг-строка (не из TRIGGER_FLAGS);
#  D1 узнаваемый СТАРЫЙ диалект v0/v1 w3x2lni (Call/Preset/Var/Array/Def)
#     — ПРЕДУПРЕЖДЕНИЕ, не смешивается с E/S (20.11, R-06/TD-17);
#  S4 флаг без записи-родителя;
#  S5 дубли ключей секций/записей;
#  S6 дубли значений (InitTrig_<значение> коллизия);
#  S7 запись без файла на диске trigger/<секция>/<ключ>.{j,lml,txt};
#  S8 '' в ключе/значении — эскейп донора; lml и читатели утилиты
#     разворачивают (21.11 TD-21) — инфо о данных;
#  S9 пустой ключ или пустое значение записи;
#  variable.lml:
#  V1 имя не [A-Za-z0-9_]+ (редактор генерит udg_<имя> — мусор = ошибка);
#  V2 дубли имён; V3 строка-флаг не «Array : N»/«Def : X»; V4 пустой тип;
#  V5 КОНФЛИКТ ТИПОВ у дубля (две udg_<имя> с разными типами ->
#     multiply defined; ремонт: tool_lml_var_fix).
#
# Цель: lni-карта (папка с trigger/), папка trigger/ или один файл
# .lml/.txt. ГРАММАТИКА (E1-E7) — только .lml (catalog/variable/GUI);
# .txt = ОПИСАНИЕ триггера (эталон: w3x2lni frontend_lml.lua:
# «trigger.des = loader(path..'.txt')» — сырой текст, lml-парсером НЕ
# читается; code.txt = комментарий кастом-кода) — в .txt только
# СИМВОЛЬНЫЕ проверки (E6 NUL, W1-W5, смешанные концы строк):
# мусорные для lml строки описания — норма, не ошибка. Файлы .j НЕ
# проверяются (для них tool_trig_scan/tool_char_clean). Read-only,
# ничего не пишет в карту.
# Отчёт: консоль + lml_check_report.txt рядом с картой (только при
# находках); --out FILE — всегда. Коды: 0 чисто, 1 находки, 2 ошибка входа.
# Самотест: --selftest.
# 21.12 (аудит): argparse не используется
# import argparse
import io
import os
import re
import sys
import time

# 21.12 (аудит): неиспользуемые импорты убраны (INVIS_D/CTRL/EXTRA_INVIS/_ctx)
from tool_char_clean import UNI_SPACE, INVIS_ALL, char_desc

# 04.12 (аудит): --help — ранний выход до разбора argv. Гейт
# tests/test_cli_parity.py сверяет флаги GUI с живым выводом --help
# (сильная проверка вместо сверки по исходнику). Текст собран из
# шапки файла скриптом scripts/add_help_flags.py.
_USAGE = """\
tool_lml_check.py — справка (--help).

tool_lml_check.py — проверка .lml по ЭТАЛОННОЙ грамматике парсера w3x2lni
(09.11, v6.4.7). Повод: в дереве и списке триггеров .lml и в
записываемых именах мог оказаться лишний или невидимый символ — роняет
парсеры и не даёт найти ошибки; после записи новых триггеров из донора
в приёмник искать в первую очередь там.

ЭТАЛОН: w3x2lni парсит .lml C++-модулем lml (actboy168/lml, src/LmlParse.h,
подключён w3x2lni как субмодуль 3rd/lml, make.lua: lm:lua_dll 'lml').
Именно он читает catalog.lml/variable.lml/GUI-.lml при lni->w3x.
Грамматика (по LmlParse.h, дословно):
- BOM в начале файла пропускается; в середине — часть содержимого;
- отступ = ТОЛЬКО пробелы (' '), таб/юникод-пробел отступ не считают;
- строка: значение (ключ), пробелы, опц. ':', значение; дальше ТОЛЬКО
конец строки — иначе ошибка «'\\n' expected near 'X'»;
- нецитированное значение кончается на : ' пробел таб \\v \\f \\n \\r \\0 —
пробел/таб/апостроф/двоеточие ВНУТРИ нецитированного значения =
«'\\n' expected» (значение надо закавычить);
- цитированное '...' — '' внутри = экранированный апостроф (конкатенация);
перенос строки внутри кавычек ДОПУСКАЕТСЯ парсером (многострочная
строка) — но ломает наши splitlines-парсеры и каталог-склейку;
- НЕЗАКРЫТАЯ кавычка до конца файла: цикл C++ читает память за буфером —
UB/крэш парсера (буквально «роняет парсер»);
- NUL-байт: parse_value останавливается, parse() выходит — ВСЁ после NUL
молча игнорируется (потеря секций без ошибки);
- \\r\\n / \\n / \\r все допустимы (incline понимает все три).

Проверки:
E1 незакрытая кавычка до конца файла (UB/крэш lml-парсера);
E2 непроцитированное значение с пробелом/табом/апострофом/двоеточием
(ошибка «'\\n' expected» — надо закавычить);
E3 таб в отступе (отступ считается только пробелами — строка уезжает
на чужой уровень дерева, структура молча ломается);
E4 NBSP/юникод-пробел в отступе (то же, глазом не видно);
E5 мусор после значения (в т.ч. ПРОБЕЛ/ТАБ после нецитированного
значения и второе «:» — «'\\n' expected»);
E6 NUL-байт (молчаливая обрезка файла: всё после теряется);
E7 перенос строки внутри кавычек (парсер стерпит, наши парсеры и
каталожная склейка — нет, запись разваливается);
W1 U+FFFD (запечённая порча кодировки: в имени ломает файл/InitTrig-
связку; возникает при decode errors='replace' + перезаписи);

Флаги: --out, --selftest

Полное описание — шапка файла и docs/PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)


try:
    from stage_triggers import TRIGGER_FLAGS, lml_unquote, lml_unescape
except Exception:                                  # standalone-запуск
    TRIGGER_FLAGS = {'Disab', 'Disable', 'Closed', 'Close', 'Comment',
                     'Run', 'Отключён', 'Отключен', 'Закрыт', 'Комментарий'}

    def lml_unquote(s):
        """Автономная копия для standalone-запуска (эталон — stage_triggers)."""
        s = s.strip()
        if len(s) >= 2 and s.startswith("'") and s.endswith("'"):
            return s[1:-1].replace("''", "'")
        return s

    def lml_unescape(s):
        """Автономная копия для standalone-запуска (эталон — stage_triggers)."""
        return s.replace("''", "'")

# 20.11 (R-06/TD-17): узнаваемые ключи СТАРОГО диалекта lml (v0/v1):
# frontend_lml_v0/v1.lua w3x2lni понимают «ошибочный английский lml»
# с Call/Preset/Var/Array/Def в телах (enUS-локаль: Call␣␣ Preset
# Var␣␣␣ Array␣ Def␣␣ — knowledge/04_LML_GRAMMAR.md). Карта, сконвер-
# тированная старой версией w3x2lni, даст здесь S3/S2 — ложные ошибки.
# Классифицируем отдельным классом ПРЕДУПРЕЖДЕНИЙ D1. Русские варианты
# этих ключей неизвестны (ruRU-локаль не исследована) — берем enUS.
OLD_DIALECT_FLAGS = {'Call', 'Preset', 'Var', 'Array', 'Def'}

# нецитированное значение кончается на этих символах (LmlParse.parse_value)
_VALUE_STOP = set(":' \t\v\f\r\n\x00")


def _scan_quoted(line, j):
    """Скан цитированной строки с позиции j (s[j] == "'").
    Возвращает (значение, следующая_j, закрыта_на_этой_строке).
    '' внутри = экранированный апостроф (конкатенация C++)."""
    out = []
    n = len(line)
    j += 1
    while j < n:
        c = line[j]
        if c == "'":
            if j + 1 < n and line[j + 1] == "'":
                out.append("'")
                j += 2
                continue
            return ''.join(out), j + 1, True
        if c == '\x00':
            return ''.join(out), j, False
        out.append(c)
        j += 1
    return ''.join(out), j, False


def _scan_unquoted(line, j):
    """Нецитированное значение: до ближайшего стоп-символа."""
    n = len(line)
    j0 = j
    while j < n and line[j] not in _VALUE_STOP:
        j += 1
    return line[j0:j], j


def scan_line_grammar(line, line_no, findings, state, first_line=False):
    """Грамматическая проверка ОДНОЙ строки (E1-E5, E7-продолжение).
    state = {'in_str': bool, 'str_rep': bool} — открытая кавычка с прошлой
    строки (продолжение репортится один раз на строковый прогон).
    Возвращает None; находки append'ятся в findings."""
    if first_line and line.startswith('\ufeff'):
        line = line[1:]           # BOM начала файла парсером пропускается
    if state.get('in_str'):
        # продолжение строки: ищем закрывающую кавычку ('' = эскейп)
        j = 0
        n = len(line)
        closed = False
        while j < n:
            if line[j] == "'":
                if j + 1 < n and line[j + 1] == "'":
                    j += 2
                    continue
                closed = True
                j += 1
                break
            j += 1
        if not closed:
            if not state.get('str_rep') and line.strip(' \r'):
                state['str_rep'] = True
                findings.append(('E7', line_no, 1,
                                 'строка внутри незакрытой кавычки '
                                 '(многострочная) — lml-парсер стерпит, '
                                 'наши splitlines-парсеры нет'))
            return
        state['in_str'] = False
        state.pop('str_rep', None)
        line = line[j:]          # хвост после закрытия — дальше по грамматике

    if '\x00' in line:
        col = line.index('\x00') + 1
        findings.append(('E6', line_no, col,
                         'NUL-байт — lml-парсер молча ОБРЕЗАЕТ файл здесь, '
                         'всё после теряется без ошибки'))
        line = line[:col - 1]    # грамматику хвоста после NUL не проверяем

    # --- отступ: только пробелы (parse_indent) ---
    n = len(line)
    i = 0
    while i < n and line[i] == ' ':
        i += 1
    if i < n and line[i] == '\t':
        findings.append(('E3', line_no, i + 1,
                         'ТАБ в отступе — отступ считается ТОЛЬКО пробелами, '
                         'строка становится верхним узлом дерева, хвост '
                         'даст «\'\\n\' expected» (структура ломается)'))
        return                    # одну причину — один диагноз
    if i < n and (ord(line[i]) in UNI_SPACE or ord(line[i]) in INVIS_ALL):
        findings.append(('E4', line_no, i + 1,
                         '%s в отступе — отступ не считается, строка '
                         'уезжает на верхний уровень' % char_desc(ord(line[i]))))
        return                    # одну причину — один диагноз

    body = line[i:]
    if not body.strip('\r'):
        return                    # пустая/пробельная строка — валидна

    # 20.11 (R-03/TD-13): W6 — неканонический отступ. Канон — 4 пробела
    # на уровень (backend_lml.lua: sp+4); парсер строит дерево ТОЛЬКО по
    # точному числу пробелов: строка с 5 пробелами после родителя с 4
    # станет его РЕБЁНКОМ БЕЗ ошибки (04_LML_GRAMMAR.md § Структура).
    if i > 0 and i % 4 != 0:
        findings.append(('W6', line_no, 1,
                         'отступ %d пробел(ов) не кратен 4 (канон: 4 на '
                         'уровень) — парсер свяжет строку с чужим уровнем '
                         'без ошибки; проверь иерархию' % i))

    # --- ключ ---
    if body.startswith("'"):
        _v, j, closed = _scan_quoted(body, 0)
        if not closed:
            findings.append(('E7', line_no, i + 1,
                             'кавычка ключа не закрыта до конца строки — '
                             'lml продолжит строку (многострочная), наши '
                             'парсеры развалются; проверь кавычки'))
            state['in_str'] = True
            return
        after = body[j:]
    else:
        _v, j = _scan_unquoted(body, 0)
        if j < len(body) and body[j] == "'" and not body[:j].strip() == '':
            # апостроф внутри нецитированного ключа/значения
            findings.append(('E2', line_no, i + j + 1,
                             "апостроф в НЕцитированном значении — парсер: "
                             "«'\\n' expected»; закавычь значение целиком "
                             "('...' с удвоением '')"))
            return
        after = body[j:]
        if after.startswith(':'):
            pass
        elif after and not after.startswith(' '):
            pass                  # ключ кончился стоп-символом — ниже разберём

    rest = after.lstrip(' ')
    if rest.startswith(':'):
        rest = rest[1:].lstrip(' ')
        if not rest or rest.startswith('\r'):
            return                # ключ: (пустое значение) — синтаксически ок
        if rest.startswith("'"):
            _v, j2, closed = _scan_quoted(rest, 0)
            if not closed:
                findings.append(('E7', line_no, i + 1,
                                 'кавычка значения не закрыта до конца '
                                 'строки — то же, что E7 ключа'))
                state['in_str'] = True
                return
            tail = rest[j2:]
        else:
            _v, j2 = _scan_unquoted(rest, 0)
            if j2 < len(rest) and rest[j2] == "'":
                findings.append(('E2', line_no, i + 1 + len(body) - len(rest)
                                 + j2,
                                 "апостроф в НЕцитированном значении — "
                                 "«'\\n' expected»; закавычь значение"))
                return
            tail = rest[j2:]
            if tail[:1] == ' ' or tail[:1] == '\t':
                findings.append(('E5', line_no, i + 1 + len(body) - len(tail),
                                 'ПРОБЕЛ/ТАБ после нецитированного значения — '
                                 'парсер: «%s expected near %r» (лишний '
                                 'пробел в конце записи)' % ("'\\n'", tail[:1])))
                return
        tail = tail.lstrip(' ')
        if tail and not tail.startswith('\r'):
            findings.append(('E5', line_no, i + 1 + len(body) - len(tail),
                             'мусор после значения (%r) — парсер: '
                             '«\'\\n\' expected»' % tail[:1]))
    else:
        # флаг/узел без двоеточия: после ключа допустимы только пробелы+конец
        junk = rest.strip(' ')
        if junk and not junk.startswith('\r'):
            findings.append(('E5', line_no, i + 1 + len(body) - len(rest),
                             'мусор после значения без двоеточия (%r) — '
                             '«\'\\n\' expected»' % junk[:1]))


def scan_chars(text, name, findings, crlf_stat):
    """Символьная проверка (W1-W5): U+FFFD, BOM, невидимки,
    юникод-пробелы, управляющие. Строки — для позиций."""
    # смешанные концы строк
    crlf = text.count('\r\n')
    lf_all = text.count('\n')
    cr_bare = sum(1 for k in range(len(text))
                  if text[k] == '\r' and (k + 1 >= len(text) or text[k + 1] != '\n'))
    lf_bare = lf_all - crlf
    styles = [s for s, c in (('CRLF', crlf), ('LF', lf_bare), ('CR', cr_bare)) if c]
    if len(styles) > 1:
        crlf_stat['mixed'] = styles
    # построчно; зона отступа (ведущие пробелы): невидимки/юникод-пробелы
    # там — это E4 от грамматической проверки, не дублируем как W3/W5
    for ln_no, raw in enumerate(text.split('\n'), 1):
        body = raw[:-1] if raw.endswith('\r') else raw
        ind = 0
        while ind < len(body) and body[ind] == ' ':
            ind += 1
        for i, ch in enumerate(body):
            code = ord(ch)
            if code == 0x00:
                findings.append(('E6', ln_no, i + 1,
                                 'NUL-байт — молчаливая обрезка файла '
                                 '(всё после теряется)'))
                break
            if code == 0xFFFD:
                findings.append(('W1', ln_no, i + 1,
                                 'U+FFFD — ЗАПЕЧЁННАЯ порча кодировки '
                                 '(кто-то перезаписал файл с errors=replace); '
                                 'в имени ломает файл/InitTrig-связку'))
            elif code == 0xFEFF:
                if ln_no == 1 and i == 0:
                    findings.append(('W2', ln_no, 1,
                                     'BOM в начале файла — lml пропустит, '
                                     'но purge/поиск секций наших инструментов '
                                     'с BOM не работает (дубли секций)'))
                elif i < ind:
                    pass          # в отступе — уже E4
                else:
                    findings.append(('W3', ln_no, i + 1,
                                     'BOM (U+FEFF) В СЕРЕДИНЕ файла — часть '
                                     'содержимого, ломает имя/значение'))
            elif code in INVIS_ALL and i >= ind:
                findings.append(('W3', ln_no, i + 1,
                                 '%s — невидимка в содержимом'
                                 % char_desc(code)))
            elif code in UNI_SPACE and i >= ind:
                findings.append(('W5', ln_no, i + 1,
                                 '%s — в ИМЕНИ триггера ломает связку '
                                 'запись<->файл/InitTrig' % char_desc(code)))
            elif (code < 0x20 and code != 0x09 or code == 0x7F) and i >= ind:
                findings.append(('W5', ln_no, i + 1,
                                 '%s — управляющий в содержимом'
                                 % char_desc(code)))


def parse_catalog_records(text):
    """Записи каталога по строкам: [(line_no, indent, key, value, has_colon)].
    Ключ/значение — развёрнутые (lml_unquote)."""
    out = []
    for ln_no, raw in enumerate(text.split('\n'), 1):
        line = raw[:-1] if raw.endswith('\r') else raw
        if ln_no == 1 and line.startswith('\ufeff'):
            line = line[1:]       # BOM не должен липнуть к ключу секции
        indent = len(line) - len(line.lstrip(' '))
        body = line.strip()
        if not body:
            continue
        if "'" in body:
            # ключ в кавычках либо содержит апостроф — грубый разбор
            m = re.match(r"^( *)(?:'((?:[^']|'')*)'|([^:]+?))(\s*:\s*(.*))?$",
                         line)
            if not m:
                out.append((ln_no, indent, None, None, False))
                continue
            # 18.12: группа(2) уже БЕЗ обрамляющих кавычек — lml_unquote
            # не увидит пару и оставит '' сырьём (S7 искал папку с '' на
            # диске); для снятых кавычек — lml_unescape (TD-21).
            if m.group(2) is not None:
                key = lml_unescape(m.group(2))
            else:
                key = (m.group(3) or '').strip()
            val = m.group(5) if m.group(5) else None
            has_colon = m.group(4) is not None
        else:
            m = re.match(r"^( *)([^:]*?)(\s*:\s*(.*))?(\r)?$", line)
            if not m:
                out.append((ln_no, indent, None, None, False))
                continue
            key = m.group(2).strip()
            val = m.group(4) if m.group(4) else None
            has_colon = m.group(3) is not None
        out.append((ln_no, indent, lml_unquote(key) if key else '',
                    lml_unquote(val) if val else None, has_colon))
    return out


def check_catalog(text, name, findings, map_root):
    """Структурные проверки catalog.lml (S1-S9)."""
    recs = parse_catalog_records(text)
    raw_lines = text.split('\n')
    seen_sections = {}
    seen_records = {}
    seen_values = {}
    last_record_line = None
    cur_section = None
    for ln_no, indent, key, val, has_colon in recs:
        if key is None:
            findings.append(('S1', ln_no, indent + 1,
                             'строку каталога не удалось разобрать — '
                             'проверь кавычки/двоеточия'))
            continue
        if indent == 0:
            if not key:
                findings.append(('S9', ln_no, 1,
                                 'пустой ключ секции'))
            if has_colon:
                if key in seen_sections:
                    findings.append(('S5', ln_no, 1,
                                     'дубли СЕКЦИИ %r (первый раз строка %d) '
                                     '— редактор свяжет детей с двумя папками'
                                     % (key, seen_sections[key])))
                seen_sections[key] = ln_no
                cur_section = key
                last_record_line = None
            continue
        if indent == 4:
            if not key:
                findings.append(('S9', ln_no, 5,
                                 'пустой ключ записи'))
                continue
            rk = (cur_section, key)
            if rk in seen_records:
                findings.append(('S5', ln_no, 5,
                                 'дубли ЗАПИСИ %r в секции %r (строка %d)'
                                 % (key, cur_section, seen_records[rk])))
            seen_records[rk] = ln_no
            if has_colon:
                if not val:
                    findings.append(('S9', ln_no, 5,
                                     'пустое значение записи %r — редактор '
                                     'сгенерит InitTrig_ без имени' % key))
                elif val in seen_values:
                    findings.append(('S6', ln_no, 5,
                                     'дубли ЗНАЧЕНИЯ %r (InitTrig_%s '
                                     'коллизирует, строка %d)'
                                     % (val, val.replace(' ', '_'),
                                        seen_values[val])))
                seen_values.setdefault(val, ln_no)
                raw_line = raw_lines[ln_no - 1] \
                    if 0 < ln_no <= len(raw_lines) else ''
                if "''" in raw_line:
                    findings.append(('S8', ln_no, 5,
                                     "удвоенный апостроф '' в записи — эскейп "
                                     'донора: lml и читатели утилиты разворачивают '
                                     '(21.11 TD-21) — инфо о данных'))
            # S7: файл на диске
            if map_root and cur_section:
                base = os.path.join(map_root, 'trigger', cur_section, key)
                if not any(os.path.exists(base + e) for e in ('.j', '.lml', '.txt')):
                    findings.append(('S7', ln_no, 5,
                                     'записи нет файла на диске: '
                                     'trigger/%s/%s.{j,lml,txt} — сорванный '
                                     'импорт (редактор: триггер без тела)'
                                     % (cur_section, key)))
            last_record_line = ln_no
            continue
        if indent == 8:
            if last_record_line is None:
                findings.append(('S4', ln_no, 9,
                                 'флаг %r без записи-родителя (сирота)'
                                 % (key or val or '?')))
            if key is not None:
                _k = key.strip()
                if _k in OLD_DIALECT_FLAGS:
                    # 20.11 (R-06/TD-17): старый диалект — ПРЕДУПРЕЖДЕНИЕ,
                    # не структура/ошибка (v0/v1 w3x2lni это читают)
                    findings.append(('D1', ln_no, 9,
                                     'старый диалект lml v0/v1 (ключ %r) — '
                                     'карта конвертирована старой версией '
                                     'w3x2lni; современная база может не '
                                     'открыть — прогони префлайт' % _k))
                elif _k not in TRIGGER_FLAGS:
                    findings.append(('S3', ln_no, 9,
                                     'неизвестная строка под записью: %r — '
                                     'известные флаги: %s' %
                                     ((key + (':' + val if val else '')) if has_colon
                                      else (key or '?'),
                                      ', '.join(sorted(TRIGGER_FLAGS)))))
            continue
        if indent > 8:
            _k = (key or '').strip()
            if _k in OLD_DIALECT_FLAGS:
                # 20.11 (TD-17): тела старого диалекта на уровнях 12+ —
                # в современном каталоге канон глубже 8 не идёт
                findings.append(('D1', ln_no, indent + 1,
                                 'старый диалект lml v0/v1 (ключ %r на '
                                 'уровне %d) — карта конвертирована старой '
                                 'версией w3x2lni; прогони префлайт'
                                 % (_k, indent)))
                continue
        findings.append(('S1' if indent < 4 else 'S2', ln_no, indent + 1,
                         'отступ %d — у каталога канон 0 (секция), '
                         '4 (запись), 8 (флаг); парсер свяжет строку '
                         'с чужим уровнем' % indent))


def check_variable(text, name, findings):
    """variable.lml: V1-V5. V5 — КОНФЛИКТ ТИПОВ у дубля (09.11, v6.5.0,
    (файл глобальных переменных — возможны коллизии и конфликты типов): один и
    тот же var[1] с разными var[2] — после pack_var в wtg будут ДВЕ
    udg_<имя> с разными типами (multiply defined / перекрытие)."""
    seen = {}
    for ln_no, raw in enumerate(text.split('\n'), 1):
        line = raw[:-1] if raw.endswith('\r') else raw
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(' '))
        body = line.strip()
        if indent == 0:
            m = re.match(r"^(\S+?)\s*:\s*(\S+)\s*$", body)
            if m:
                nm, tp = m.group(1), m.group(2)
                if not re.match(r'^[A-Za-z0-9_]+$', nm):
                    findings.append(('V1', ln_no, 1,
                                     'имя переменной %r не [A-Za-z0-9_]+ — '
                                     'редактор генерит udg_%s: мусор в имени '
                                     '= ошибка компиляции' % (nm, nm)))
                if nm in seen:
                    tp0, ln0 = seen[nm]
                    findings.append(('V2', ln_no, 1,
                                     'дубли переменной %r (строка %d, тип %s)'
                                     % (nm, ln0, tp0)))
                    if tp0 != tp:
                        findings.append(('V5', ln_no, 1,
                                         'КОНФЛИКТ ТИПОВ: %r объявлена %s '
                                         '(строка %d) и %s — в wtg попадут '
                                         'ДВЕ udg_%s, компилятор даст '
                                         'multiply defined / перекрытие; '
                                         'ремонт: tool_lml_var_fix '
                                         '(останется первый тип)'
                                         % (nm, tp0, ln0, tp, nm)))
                seen[nm] = (tp, ln_no)
                if not re.match(r'^[A-Za-z0-9_]+$', tp):
                    findings.append(('V4', ln_no, 1,
                                     'тип переменной %r не [A-Za-z0-9_]+ '
                                     '(имя типа = JASS-идентификатор)' % tp))
            else:
                findings.append(('V4', ln_no, 1,
                                 'строка не вида «Имя: тип» (%r)' % body[:40]))
        elif indent == 4:
            # Array : N — флаг массива; Def : X — значение по умолчанию
            # (backend_wtg pack_var читает обоих; локаль: 'Array ', 'Def   ')
            if not (re.match(r"^Array\s*:\s*\d+\s*$", body)
                    or re.match(r"^Def\s*:\s*", body)):
                findings.append(('V3', ln_no, 5,
                                 'флаг не «Array : N»/«Def : X» (%r)'
                                 % body[:40]))
        else:
            findings.append(('S2', ln_no, indent + 1,
                             'отступ %d в variable.lml — канон 0 (запись), '
                             '4 (Array)' % indent))


def check_file(path, map_root=None, stream=None):
    """Полная проверка одного файла. Возвращает (findings, n_lines)."""
    findings = []
    raw = open(path, 'rb').read()
    # кодировка
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError as e:
        text = raw.decode('utf-8', errors='replace')
        bad = text.count('\ufffd')
        findings.append(('W1', 0, 0,
                         'файл НЕ в UTF-8 (%s): %d битых байт — читано с '
                         'заменой; проверь, чем файл писался'
                         % (e, bad)))
    crlf_stat = {}
    name = os.path.basename(path).lower()
    # грамматика — ТОЛЬКО .lml: .txt = описание триггера (w3x2lni
    # frontend_lml.lua: trigger.des = loader(path..'.txt') — сырой
    # текст, lml-парсер его НЕ видит; code.txt = комментарий кода)
    if name.endswith('.lml'):
        state = {'in_str': False}
        for ln_no, raw_l in enumerate(text.split('\n'), 1):
            line = raw_l[:-1] if raw_l.endswith('\r') else raw_l
            scan_line_grammar(line, ln_no, findings, state,
                              first_line=(ln_no == 1))
        if state['in_str']:
            findings.append(('E1', len(text.split('\n')), 1,
                             'НЕЗАКРЫТАЯ кавычка до конца файла — цикл lml-'
                             'парсера (C++) уходит за буфер: UB/КРЭШ w3x2lni'))
    # символы
    scan_chars(text, name, findings, crlf_stat)
    if crlf_stat.get('mixed'):
        findings.append(('W4', 0, 0,
                         'смешанные концы строк: %s — выбери один стиль '
                         '(lml стерпит, наши парсеры/диффы — нет)'
                         % '+'.join(crlf_stat['mixed'])))
    # структура
    if name == 'catalog.lml':
        check_catalog(text, name, findings, map_root)
    elif name == 'variable.lml':
        check_variable(text, name, findings)
    return findings, text.count('\n') + (1 if text else 0)


FMT = {'E1': 'ОШИБКА', 'E2': 'ОШИБКА', 'E3': 'ОШИБКА', 'E4': 'ОШИБКА',
       'E5': 'ОШИБКА', 'E6': 'ОШИБКА', 'E7': 'ОШИБКА',
       'W1': 'предупр', 'W2': 'предупр', 'W3': 'предупр', 'W4': 'предупр',
       'W5': 'предупр', 'W6': 'предупр', 'D1': 'старый диалект (предупр)',
       'S1': 'структура', 'S2': 'структура',
       'S3': 'структура', 'S4': 'структура', 'S5': 'структура',
       'S6': 'структура', 'S7': 'структура', 'S8': 'инфо',
       'S9': 'структура', 'V1': 'ОШИБКА', 'V2': 'структура',
       'V3': 'структура', 'V4': 'структура', 'V5': 'ОШИБКА'}


def collect_files(target):
    """(map_root, [пути]) по цели: карта-lni / trigger/ / один файл."""
    if os.path.isfile(target):
        # 21.12 (аудит): root не используется
        # root = os.path.dirname(os.path.dirname(os.path.abspath(target)))
        # если файл лежит в trigger/ карты — map_root выше; иначе None
        cand = os.path.dirname(os.path.abspath(target))
        if os.path.basename(cand).lower() == 'trigger':
            map_root = os.path.dirname(cand)
        elif os.path.basename(os.path.dirname(cand)).lower() == 'trigger':
            map_root = os.path.dirname(os.path.dirname(cand))
        else:
            map_root = None
        return map_root, [target]
    t = target
    if os.path.isdir(os.path.join(t, 'trigger')):
        map_root = t
        trig = os.path.join(t, 'trigger')
    elif os.path.basename(os.path.abspath(t)).lower() == 'trigger' \
            and os.path.isdir(t):
        map_root = os.path.dirname(os.path.abspath(t))
        trig = t
    else:
        return None, []
    files = []
    for dirpath, dirs, fs in os.walk(trig):
        dirs[:] = [d for d in dirs if d != '.git']
        for f in sorted(fs):
            if f.endswith(('.lml', '.txt')):
                files.append(os.path.join(dirpath, f))
    return map_root, files


def fmt_finding(rel, f):
    code, ln, col, msg = f
    head = '%s:%s:%s: [%s] %s' % (rel, ln if ln else '-', col if col else '-',
                                  code, msg)
    return head


def run(target, outpath=None, stream=None):
    """Возвращает код выхода 0/1/2."""
    if not os.path.exists(target):
        print('не найдено: %s' % target)
        return 2
    map_root, files = collect_files(target)
    if not files:
        print('в %s нет .lml/.txt (нужна карта-lni, папка trigger/ или файл)'
              % target)
        return 2
    print('=== lml-проверка: %s ===' % target)
    print('файлов к проверке: %d (эталон грамматики: actboy168/lml '
          'LmlParse.h — парсер w3x2lni)' % len(files))
    total_e = 0
    total_f = 0
    per_file = []
    for p in files:
        rel = os.path.relpath(p, map_root or os.path.dirname(p))
        try:
            findings, n_lines = check_file(p, map_root)
        except Exception as e:
            findings = [('E1', 0, 0, 'внутренняя ошибка проверки: %r' % e)]
            n_lines = 0
        errs = [f for f in findings if FMT.get(f[0]) == 'ОШИБКА']
        total_e += len(errs)
        total_f += len(findings)
        if findings:
            print('\n--- %s (%d строк, находок %d) ---' % (rel, n_lines, len(findings)))
            shown = 0
            for f in findings:
                if shown >= 12:
                    print('    ... и ещё %d (полный отчёт в файле)'
                          % (len(findings) - shown))
                    break
                print('  ' + fmt_finding(rel, f))
                shown += 1
            per_file.append((rel, findings))
        else:
            print('  %s: чисто (%d строк)' % (rel, n_lines))
    print('\n=== ИТОГ: файлов %d, находок %d (ошибок %d) ==='
          % (len(files), total_f, total_e))
    verdict = ('ЧИСТО — lml-структура и символы в порядке'
               if total_f == 0 else
               'ЕСТЬ НАХОДКИ — роняющие парсер устраняй первыми (E*)')
    print(verdict)
    # отчёт
    rep = None
    if outpath:
        rep = outpath
    elif total_f:
        base = map_root or (os.path.dirname(files[0]))
        stamp = time.strftime('%Y%m%d_%H%M%S')
        rep = os.path.join(base, 'lml_check_report_%s.txt' % stamp)
    if rep:
        lines = ['lml-проверка (эталон: actboy168/lml LmlParse.h)',
                 'цель: %s' % target,
                 'время: %s' % time.strftime('%Y-%m-%d %H:%M:%S'),
                 'файлов: %d, находок: %d (ошибок %d)' % (len(files), total_f, total_e),
                 '']
        for rel, fs in per_file:
            lines.append('--- %s ---' % rel)
            for f in fs:
                lines.append(fmt_finding(rel, f))
            lines.append('')
        lines.append(verdict)
        try:
            io.open(rep, 'wb').write(
                ('\ufeff' + '\r\n'.join(lines) + '\r\n').encode('utf-8'))
            print('отчёт: %s' % rep)
        except Exception as e:
            print('ВНИМАНИЕ: отчёт не записан (%s): %s' % (rep, e))
    return 1 if total_f else 0


# ---------- самотест ----------

def selftest():
    """Фикстуры против грамматики. Возвращает 0/1."""
    import tempfile
    ok = True

    def _one(text, want_codes, name='catalog.lml'):
        nonlocal ok
        d = tempfile.mkdtemp(prefix='lmlchk_')
        p = os.path.join(d, name)
        io.open(p, 'wb').write(text.encode('utf-8'))
        findings, _ = check_file(p, map_root=None)
        got = {f[0] for f in findings}
        missing = set(want_codes) - got
        extra = {c for c in got
                 if c not in want_codes and c[0] in 'EV'
                 } - set(want_codes)
        if missing or extra:
            ok = False
            print('FAIL %s: ожидались %s, получено %s (лишние: %s)'
                  % (name, sorted(want_codes), sorted(got), sorted(extra)))
            for f in findings:
                print('   ', f)
        else:
            print('ok %s: %s' % (name, sorted(want_codes)))
        return findings

    # 0: чистый каталог
    _one("UFS: UFS\n    '01-A': 'A'\n        Disab\n    '02-B': 'B'\n"
         "JAR: JAR\n    '03-C': 'C'\n", set())
    # E1: незакрытая кавычка до EOF (E7 — первый незакрытый)
    _one("UFS: UFS\n    '01-A': 'A\n", {'E1', 'E7'})
    # E7: перенос внутри кавычек (закрылась на следующей строке)
    _one("UFS: UFS\n    '01-A': 'A\nB'\n", {'E7'})
    # E2: апостроф в нецитированном значении
    _one("UFS: UFS\n    It's: X\n", {'E2'})
    # E2/E5: непроцитированное значение с пробелом
    _one("UFS: UFS\n    A: B C\n", {'E5'})
    # E5: второе двоеточие
    _one("UFS: UFS\n    A: B: C\n", {'E5'})
    # E5: пробел после нецитированного значения
    _one("UFS: UFS\n    A: B \n", {'E5'})
    # E3: таб в отступе
    _one("UFS: UFS\n\t'01-A': 'A'\n", {'E3'})
    # 20.11 (R-03/TD-13): W6 — отступ не кратен 4 (парсер без ошибки
    # свяжет с чужим уровнем). 5 пробелов у записи (канон 4):
    _one("UFS: UFS\n     '01-A': 'A'\n", {'W6'})
    # 3 пробела у флага variable.lml (канон 4):
    _one("Good: integer\n   Array : 6\n", {'W6'}, name='variable.lml')
    # канонические уровни (0/4/8) — без W6:
    _one("UFS: UFS\n    '01-A': 'A'\n        Disab\n", set())
    # \v/\f в стоп-наборе значений (LmlParse.parse_value): нецитированное
    # значение кончается на \v/\f, хвост — мусор после значения:
    _one("UFS: UFS\n    A: B\x0c\n", {'E5'})
    _one("UFS: UFS\n    A: B\x0b C\n", {'E5'})
    # E4: NBSP в отступе
    _one("UFS: UFS\n '01-A': 'A'\n", {'E4'})
    # E6: NUL
    _one("UFS: UFS\n\x00хвост\n", {'E6'})
    # W1: U+FFFD
    _one("UFS: UFS\n    '01-А�B': 'X'\n", {'W1'})
    # W2: BOM в начале
    _one("﻿UFS: UFS\n    '01-A': 'A'\n", {'W2'})
    # S5/S6: дубли записей и значений
    _one("UFS: UFS\n    '01-A': 'X'\n    '02-B': 'X'\n", {'S6'})
    _one("UFS: UFS\n    '01-A': 'A'\n    '01-A': 'A'\n", {'S5'})
    # S8: удвоенный апостроф
    _one("UFS: UFS\n    'It''s': 'X'\n", {'S8'})
    # S4/S3: флаг-сирота и неизвестная строка
    _one("UFS: UFS\n        Disab\n", {'S4'})
    _one("UFS: UFS\n    '01-A': 'A'\n        МусорныйФлаг\n", {'S3'})
    # чистый флаг под записью — находок нет
    _one("UFS: UFS\n    '01-A': 'A'\n        Disab\n", set())
    # 20.11 (R-06/TD-17): старый диалект v0/v1 — ПРЕДУПРЕЖДЕНИЕ D1,
    # не S3/S2 (Call на уровне флага, Var в теле на уровне 12)
    _one("UFS: UFS\n    '01-A': 'A'\n        Call  : 'X'\n", {'D1'})
    _one("UFS: UFS\n    '01-A': 'A'\n            Var   : 'u'\n", {'D1'})
    # variable.lml: V1 имя-мусор, V2 дубль, V5 конфликт типов, V3 Def
    _one("Good: integer\n    Array : 6\nBad-Name: real\nGood: real\n",
         {'V1', 'V2', 'V5'}, name='variable.lml')
    # чистая variable + Def-флаг (pack_var читает Array и Def)
    _one("Good: integer\n    Array : 6\n    Def : 5\nFine: real\n",
         set(), name='variable.lml')

    # 09.11 (v6.4.9): .txt — описание триггера, грамматика НЕ применяется
    _one('Дамагер: система урона\nвторая строка без двоеточия\n', set(),
         name='1-AddDamage.txt')
    # .txt: NUL и смешанные концы строк всё равно ловятся
    _one('Текст\x00хвост\n', {'E6'}, name='note.txt')
    _one('A: B C\r\nB: C D\n', {'W4'}, name='note.txt')
    # .lml: тот же мусор — ошибка (грамматика применяется)
    _one("UFS: UFS\n    A: B C\n", {'E5'})

    print('\nсамотест: %s' % ('ПРОЙДЕН' if ok else 'ПРОВАЛЕН'))
    return 0 if ok else 1


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if '--selftest' in argv:
        return selftest()
    args = []   # 21.12 (аудит): rest не использовался
    outpath = None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == '--out':
            if i + 1 >= len(argv):
                print('--out требует путь')
                return 2
            outpath = argv[i + 1]
            i += 2
            continue
        args.append(a)
        i += 1
    if not args:
        print(__doc__)
        return 2
    return run(args[0], outpath)


if __name__ == '__main__':
    sys.exit(main())
