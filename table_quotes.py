# -*- coding: utf-8 -*-
# 05.11: санитайзер кавычек для значений ini-таблиц (этап tables).
#
# Проблема (FW): в описаниях донора (Tip/Ubertip/Researchubertip/Name...)
# много прямых кавычек вокруг названий способностей: `урон от способностей
# "Бросок Топора" и "Неистовый Рев"`. При сборке карты w3x2lni (slk-режим)
# текстовые поля пишутся в txt-файлы карты: значение с запятой обязано быть
# в кавычках, а экранировать `"` внутри `"..."` формат txt WC3 не умеет
# (w3x2lni script/core/slk/backend_txt.lua, check_string). Поля, где
# встретились И запятая, И кавычка, w3x2lni уводит в бинарный
# war3map.w3a/w3q/w3u и печатает отчёт TEXT_CANT_ESCAPE_IN_TXT
# («The text contains both commas and double quotes»). Данные при этом
# НЕ теряются, но: отчёт на сотни строк выглядит как ошибка, а текст
# живёт в бинарнике вместо txt.
#
# Решение: при переносе таблиц заменять прямые кавычки в ЗНАЧЕНИЯХ на
# парные «ёлочки» (нечётная — тоже «; число нечётных логируется):
#   Name = "Грог'Тар"                      -> без изменений (разделители)
#   Ubertip = "урон "Бросок" и "Рев", Х%"  -> "урон «Бросок» и «Рев», Х%"
# Разделители значений не трогаются, управляющие коды |c...|r / |n не
# затрагиваются, блочные [=[ ... ]=] значения чистятся тоже (кавычки
# внутри блока легальны для ini, но w3x2lni всё равно не переносит
# такое поле в txt — срабатывает тот же check_string по СОДЕРЖИМОМУ).
import re

_FIELD_RE = re.compile(r'^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$')


def _pair_replace(s):
    """Прямые " -> «/» попарно (нечётная остаётся «). Возвращает
    (новая строка, число замен)."""
    out = []
    n = 0
    for ch in s:
        if ch == '"':
            out.append(u'\u00ab' if n % 2 == 0 else u'\u00bb')
            n += 1
        else:
            out.append(ch)
    return ''.join(out), n


def fix_quotes_value(v):
    """Значение поля (как из prepare_fields: возможно, с обрамляющими
    кавычками-разделителями). Возвращает (новое значение, число замен,
    нечётное_число_кавычек).

    - `"текст с "внутр." кавычками"` -> обрамляющие сняты, внутренние
      заменены, обрамляющие возвращены на место;
    - `значение с "кавычкой` (кавычка без обрамления) -> замена по
      содержимому;
    - `"полуоткрытая` (начинается с ", не кончается) -> НЕ трогаем
      (вероятно битая строка донора), помечаем как нечётную."""
    if not v or '"' not in v:
        return v, 0, False
    if v.startswith('"') and v.endswith('"') and len(v) >= 2:
        inner, n = _pair_replace(v[1:-1])
        if not n:
            return v, 0, False
        return '"' + inner + '"', n, False
    if v.lstrip().startswith('"'):
        # обрамляющая кавычка без закрывающей — не рискуем
        return v, 0, True
    fixed, n = _pair_replace(v)
    return fixed, n, False


def fix_quotes_lines(lines):
    """Тело секции донора: кавычки в значениях -> «ёлочки».
    Блочные [=[ ... ]=] значения чистятся по содержимому.
    Возвращает (новые строки, статистика dict):
      quotes — сколько кавычек заменено;
      fields — сколько полей затронуто;
      odd    — имена полей с нечётным числом кавычек (донорский дефект)."""
    stats = {'quotes': 0, 'fields': 0, 'odd': []}
    out = []
    in_block = False
    for l in lines:
        if in_block:
            # контент блока до закрывающего ]=] — это текст значения
            content, sep, tail = l.partition(']=]')
            if '"' in content:
                fixed, n = _pair_replace(content)
                if n:
                    stats['quotes'] += n
                    stats['fields'] += 1
                    l = fixed + sep + tail
            else:
                l = content + sep + tail
            if sep:
                in_block = False
            out.append(l)
            continue
        m = _FIELD_RE.match(l)
        if not m:
            out.append(l)
            if l.rstrip().endswith('[=['):
                in_block = True
            continue
        k, v = m.group(1), m.group(2)
        if '[=[' in v:
            # открытие блока прямо на строке ключа (Key=[=[...) —
            # содержимое начнётся со следующих строк
            if not l.rstrip().endswith('[=['):
                out.append(l)
                in_block = True
                continue
            out.append(l)
            in_block = True
            continue
        fixed, n, odd = fix_quotes_value(v)
        if n:
            stats['quotes'] += n
            stats['fields'] += 1
            if odd:
                stats['odd'].append(k)
            l = l[:m.start(2)] + fixed
        elif odd:
            stats['odd'].append(k)
        out.append(l)
    return out, stats


def fix_quotes_fields(fields):
    """Готовый dict полей (prepare_fields / replace_std): та же замена.
    Возвращает (новый dict, статистика)."""
    stats = {'quotes': 0, 'fields': 0, 'odd': []}
    out = {}
    for k, v in fields.items():
        fixed, n, odd = fix_quotes_value(v)
        if n:
            stats['quotes'] += n
            stats['fields'] += 1
        if odd:
            stats['odd'].append(k)
        out[k] = fixed
    return out, stats


def merge_stats(acc, st):
    """Накопить статистику секции st в общую acc."""
    acc['quotes'] += st.get('quotes', 0)
    acc['fields'] += st.get('fields', 0)
    acc['odd'].extend(st.get('odd', []))
    return acc


def fmt_stats(table, acc):
    """Строка для лога этапа по таблице; None, если менять нечего."""
    if not acc['quotes'] and not acc['odd']:
        return None
    parts = ['%s: кавычек заменено на «»: %d в %d полях'
             % (table, acc['quotes'], acc['fields'])]
    if acc['odd']:
        seen = []
        for k in acc['odd']:
            if k not in seen:
                seen.append(k)
        parts.append('  нечётное число кавычек (донорский дефект): %s'
                     % ', '.join(seen[:8]) + (' ...' if len(seen) > 8 else ''))
    return '\n'.join(parts)
