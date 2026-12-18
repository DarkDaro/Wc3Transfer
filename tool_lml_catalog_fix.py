# -*- coding: utf-8 -*-
# tool_lml_catalog_fix.py — РЕМОНТ catalog.lml (09.11, v6.4.8).
# По логу lml-проверки (C:\AgentLetta\LOWWWW222): чинить всё, что связано
# с триггерами, доводить ремонт каталога до конца. В каталоге приёмника
# сотни находок: S7 записи
# без файла (сорванный импорт), S6 дубли ЗНАЧЕНИЙ (InitTrig-коллизии),
# S5 дубли записей, S9 пустые, S4 осиротевшие флаги, W4 смешанные концы
# строк, W2 BOM.
#
# ЭТАЛОН поведения: w3x2lni script/core/slk/frontend_lml.lua
# load_category(): запись «ключ: значение» без файлов на диске уходит в
# else-ветку — становится ФАНТОМНОЙ ПАПКОЙ в дереве редактора
# («сорванный импорт»); is_trigger() требует файл .lml/.j/.txt либо
# флаг Comment/Disab/Closed/Run. InitTrig_<имя> генерится редактором из
# ЗНАЧЕНИЯ записи — два одинаковых значения = коллизия функций.
#
# ЧТО ЧИНИТ (коды те же, что в tool_lml_check):
#   R1 (S7) запись без файла на диске trigger/<секция>/<ключ>.{j,lml,txt}
#           -> удалить запись + её флаги (8-индент под ней)
#   R2 (S5) дубль записи (секция+ключ) -> удалить ПОЗДНИЙ + его флаги
#   R3 (S9) запись с пустым ключом или пустым значением -> удалить + флаги
#   R4 (S6) дубли ЗНАЧЕНИЯ -> поздним добавить « 2», « 3»... до
#           уникальности (кавычки по правилам lml, см. lml_quote_value);
#           значение в кавычках остаётся в кавычках, без — без
#   R5 (S4) флаг без записи-родителя -> удалить
#   R9      известный флаг (Comment/Disab/Closed/Run...) с отступом 4
#           -> пере-отступить на 8 (состояние «отключён» сохраняется)
#   R7 (W2) BOM в начале -> снять
#   R8 (W4) смешанные концы строк -> один стиль: доминирующий в файле;
#           если смешение — целевой стиль задают --eol (crlf по
#           умолчанию: канон бэкенда w3x2lni, backend_lml.lua '\r\n')
# НЕ ТРОГАЕТ (только отчёт): U+FFFD и невидимки в ключах/значениях —
#   правка имени разорвала бы связку запись<->файл/InitTrig; НЕИЗВЕСТНЫЕ
#   строки-флаги (S3: локаль zhCN даёт «注释/禁用...», сносить нельзя);
#   слова без двоеточия на уровне записи; порядок строк; секции
#   (в т.ч. дубли секций S5 — правка детей небезопасна).
# ОТКАЗ (--apply, код 3): в каталоге ГРАММАТИЧЕСКИЕ ошибки (E1-E7), NUL
#   или битая кодировка (W1) — построчная модель ненадёжна (E7 = строка
#   продолжается на следующих, удаление соседа снесёт хвост). Сначала
#   ручная правка / чистка символов, потом ремонт. W-находки (BOM, EOL)
#   применяются, E-находки — нет.
# БЭКАП: <каталог>.bak-<штамп> рядом + manifest json (полный список
#   правок). Dry-run по умолчанию: пишет ТОЛЬКО с --apply.
# Лог: --log FILE — копия вывода в файл (окно GUI стримит stdout).
# Цель: карта-lni (папка с trigger/), папка trigger/ или файл
#   catalog.lml. Коды: 0 чисто, 1 были ремонты (план/применено),
#   2 ошибка входа, 3 отказ. Самотест: --selftest.
import argparse
import io
import json
import os
import re
import sys
import time

from tool_lml_check import (scan_line_grammar, scan_chars, lml_unquote,
                            lml_unescape, TRIGGER_FLAGS)

# 04.12 (аудит): --help — ранний выход до разбора argv. Гейт
# tests/test_cli_parity.py сверяет флаги GUI с живым выводом --help
# (сильная проверка вместо сверки по исходнику). Текст собран из
# шапки файла скриптом scripts/add_help_flags.py.
_USAGE = """\
tool_lml_catalog_fix.py — справка (--help).

tool_lml_catalog_fix.py — РЕМОНТ catalog.lml (09.11, v6.4.8).
По логу lml-проверки (C:\\AgentLetta\\LOWWWW222): чинить всё, что связано
с триггерами, доводить ремонт каталога до конца. В каталоге приёмника
сотни находок: S7 записи
без файла (сорванный импорт), S6 дубли ЗНАЧЕНИЙ (InitTrig-коллизии),
S5 дубли записей, S9 пустые, S4 осиротевшие флаги, W4 смешанные концы
строк, W2 BOM.

ЭТАЛОН поведения: w3x2lni script/core/slk/frontend_lml.lua
load_category(): запись «ключ: значение» без файлов на диске уходит в
else-ветку — становится ФАНТОМНОЙ ПАПКОЙ в дереве редактора
(«сорванный импорт»); is_trigger() требует файл .lml/.j/.txt либо
флаг Comment/Disab/Closed/Run. InitTrig_<имя> генерится редактором из
ЗНАЧЕНИЯ записи — два одинаковых значения = коллизия функций.

ЧТО ЧИНИТ (коды те же, что в tool_lml_check):
R1 (S7) запись без файла на диске trigger/<секция>/<ключ>.{j,lml,txt}
-> удалить запись + её флаги (8-индент под ней)
R2 (S5) дубль записи (секция+ключ) -> удалить ПОЗДНИЙ + его флаги
R3 (S9) запись с пустым ключом или пустым значением -> удалить + флаги
R4 (S6) дубли ЗНАЧЕНИЯ -> поздним добавить « 2», « 3»... до
уникальности (кавычки по правилам lml, см. lml_quote_value);
значение в кавычках остаётся в кавычках, без — без
R5 (S4) флаг без записи-родителя -> удалить
R9      известный флаг (Comment/Disab/Closed/Run...) с отступом 4
-> пере-отступить на 8 (состояние «отключён» сохраняется)
R7 (W2) BOM в начале -> снять
R8 (W4) смешанные концы строк -> один стиль: доминирующий в файле;
если смешение — целевой стиль задают --eol (crlf по
умолчанию: канон бэкенда w3x2lni, backend_lml.lua '\\r\\n')
НЕ ТРОГАЕТ (только отчёт): U+FFFD и невидимки в ключах/значениях —
правка имени разорвала бы связку запись<->файл/InitTrig; НЕИЗВЕСТНЫЕ
строки-флаги (S3: локаль zhCN даёт «注释/禁用...», сносить нельзя);
слова без двоеточия на уровне записи; порядок строк; секции
(в т.ч. дубли секций S5 — правка детей небезопасна).
ОТКАЗ (--apply, код 3): в каталоге ГРАММАТИЧЕСКИЕ ошибки (E1-E7), NUL
или битая кодировка (W1) — построчная модель ненадёжна (E7 = строка
продолжается на следующих, удаление соседа снесёт хвост). Сначала
ручная правка / чистка символов, потом ремонт. W-находки (BOM, EOL)
применяются, E-находки — нет.

Флаги: --apply, --eol, --log, --out, --selftest

Полное описание — шапка файла и docs/PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)


_QV = re.compile(u"[ \t\v\f\r:'\x00-\x1f\x7f]")   # зеркало lml_string Lua


def lml_quote_value(s):
    """Кавычки для значения по правилам w3x2lni (backend_lml.lua
    lml_string): есть пробел/таб/двоеточие/апостроф/управляющий —
    '...' с удвоением апострофа; иначе как есть."""
    if s == '':
        return "''"
    if _QV.search(s):
        return "'" + s.replace("'", "''") + "'"
    return s


def _scan_key_prefix(line):
    """Индекс СРАЗУ ПОСЛЕ двоеточия записи «ключ: значение» (учёт
    кавычек ключа и ''). None — двоеточия записи нет."""
    i = 0
    n = len(line)
    while i < n and line[i] == ' ':
        i += 1
    if i >= n:
        return None
    if line[i] == "'":
        j = i + 1
        while j < n:
            if line[j] == "'":
                if j + 1 < n and line[j + 1] == "'":
                    j += 2
                    continue
                j += 1
                break
            j += 1
        else:
            return None                    # незакрытая кавычка ключа
    else:
        j = i
        while j < n and line[j] not in ":' \t\v\f\r\x00":
            j += 1
    while j < n and line[j] == ' ':
        j += 1
    if j < n and line[j] == ':':
        return j + 1
    return None


def build_model(text):
    """Построчная модель каталога: список словарей
    {ln, indent, key, val, has_colon, raw, kind, flags, parent}.
    kind: section | record | flag | word4 | blank | other.
    flags — список флагов записи; parent у флага — его запись."""
    model = []
    last_rec = None
    for ln, raw in enumerate(text.split('\n'), 1):
        line = raw[:-1] if raw.endswith('\r') else raw
        if ln == 1 and line.startswith('\ufeff'):
            line = line[1:]
        indent = len(line) - len(line.lstrip(' '))
        body = line.strip()
        e = {'ln': ln, 'indent': indent, 'key': None, 'val': None,
             'has_colon': False, 'raw': line, 'kind': 'other',
             'flags': None, 'parent': None}
        if not body:
            e['kind'] = 'blank'
            model.append(e)
            continue
        m_q = re.match(r"^'((?:[^']|'')*)'\s*:\s*(.*)$", body)
        m_u = None if m_q else re.match(r"^([^:]*?)\s*:\s*(.*)$", body)
        if m_q:
            # 18.12: ключ в m_q уже без кавычек — lml_unquote не развернёт
            # ''; без lml_unescape S7 удалял живые записи папок с апострофом.
            e['key'] = lml_unescape(m_q.group(1))
            e['val'] = lml_unquote(m_q.group(2)) \
                if m_q.group(2).strip() else None
            e['has_colon'] = True
        elif m_u:
            e['key'] = m_u.group(1).strip()
            e['val'] = lml_unquote(m_u.group(2)) \
                if m_u.group(2).strip() else None
            e['has_colon'] = True
        else:
            e['key'] = body                # слово без двоеточия
        if indent == 0 and e['has_colon']:
            e['kind'] = 'section'
            last_rec = None
        elif indent == 4:
            if e['has_colon']:
                e['kind'] = 'record'
                e['flags'] = []
                last_rec = e
            else:
                e['kind'] = 'word4'        # слово без ':' на уровне записи
        elif indent == 8:
            e['kind'] = 'flag'
            if last_rec is not None:
                e['parent'] = last_rec
                last_rec['flags'].append(e)
        model.append(e)
    return model, text.split('\n')


def plan_repairs(model, map_root):
    """План правок по модели. Возвращает (actions, notes).
    actions: ('drop', ln) | ('rename', ln, new_val)
           | ('reindent', ln, '        Disab').
    notes: [(код, ln, текст)] — всё увиденное (включая «не трогаю»)."""
    actions = []
    notes = []
    drop = set()
    seen_sections = {}
    seen_records = {}
    cur_section = None
    last_rec = None
    # --- проход 1: удаления (S5-записи / S9 / S7) и пометки ---
    for e in model:
        if e['kind'] == 'section':
            if e['key'] in seen_sections:
                notes.append(('S5', e['ln'],
                              'дубли СЕКЦИИ %r (строка %d) — секции не '
                              'трогаю: правка детей unsafe, проверь '
                              'вручную' % (e['key'],
                                           seen_sections[e['key']])))
            else:
                seen_sections[e['key']] = e['ln']
            cur_section = e['key']
            last_rec = None
        elif e['kind'] == 'record':
            last_rec = e
            rk = (cur_section, e['key'])
            if rk in seen_records:
                drop.add(e['ln'])
                notes.append(('S5', e['ln'],
                              'дубли ЗАПИСИ %r в секции %r (строка %d) — '
                              'удаляю позднюю + её флаги'
                              % (e['key'], cur_section,
                                 seen_records[rk])))
                continue
            seen_records[rk] = e['ln']
            if not e['key']:
                drop.add(e['ln'])
                notes.append(('S9', e['ln'],
                              'пустой ключ записи — удаляю + её флаги'))
                continue
            if not e['val']:
                drop.add(e['ln'])
                notes.append(('S9', e['ln'],
                              'пустое значение записи %r — редактор '
                              'сгенерит InitTrig_ без имени — удаляю + '
                              'её флаги' % e['key']))
                continue
            if map_root and cur_section:
                base = os.path.join(map_root, 'trigger', cur_section,
                                    e['key'])
                if not any(os.path.exists(base + ext)
                           for ext in ('.j', '.lml', '.txt')):
                    drop.add(e['ln'])
                    notes.append(('S7', e['ln'],
                                  'записи нет файла на диске: '
                                  'trigger/%s/%s.{j,lml,txt} — сорванный '
                                  'импорт (w3x2lni: фантомная папка) — '
                                  'удаляю запись + её флаги'
                                  % (cur_section, e['key'])))
        elif e['kind'] == 'flag':
            if e['parent'] is None:
                drop.add(e['ln'])
                notes.append(('S4', e['ln'],
                              'флаг %r без записи-родителя — удаляю'
                              % (e['key'] if e['key'] is not None else '?')))
            elif e['key'] is not None and e['key'] not in TRIGGER_FLAGS:
                notes.append(('S3', e['ln'],
                              'НЕ ТРОГАЮ: неизвестная строка под записью '
                              '%r — w3x2lni такое игнорирует; флаги '
                              'локалей (zhCN: 注释/禁用...) сносить '
                              'нельзя' % e['key']))
        elif e['kind'] == 'word4':
            if e['key'] in TRIGGER_FLAGS and last_rec is not None:
                if last_rec['ln'] in drop:
                    drop.add(e['ln'])      # флаг мёртвой записи — тоже
                    notes.append(('S7', e['ln'],
                                  'флаг %r относился к удалённой записи '
                                  '(строка %d) — удаляю'
                                  % (e['key'], last_rec['ln'])))
                else:
                    actions.append(('reindent', e['ln'],
                                    '        ' + e['raw'].strip()))
                    notes.append(('S2', e['ln'],
                                  'известный флаг %r с отступом 4 (канон '
                                  '8) — пере-отступлю, флаг сохранён'
                                  % e['key']))
            else:
                notes.append(('S1', e['ln'],
                              'НЕ ТРОГАЮ: слово без двоеточия на уровне '
                              'записи %r — неизвестно, что это'
                              % (e['key'] if e['key'] is not None
                                 else '?')))
    # --- проход 2: переименование дублей ЗНАЧЕНИЙ среди выживших (S6) ---
    seen_values = {}
    for e in model:
        if e['kind'] != 'record' or e['ln'] in drop:
            continue
        val = e['val']
        if not val:
            continue
        if val in seen_values:
            k = 2
            while '%s %d' % (val, k) in seen_values:
                k += 1
            new_val = '%s %d' % (val, k)
            seen_values[new_val] = e['ln']
            actions.append(('rename', e['ln'], new_val))
            notes.append(('S6', e['ln'],
                          'дубли ЗНАЧЕНИЯ %r (InitTrig_%s коллизирует, '
                          'строка %d) — переименую в %r'
                          % (val, val.replace(' ', '_'),
                             seen_values[val], new_val)))
        else:
            seen_values[val] = e['ln']
    # --- флаги удалённых записей уходят вместе с записью ---
    for e in model:
        if e['kind'] == 'record' and e['ln'] in drop and e['flags']:
            for fl in e['flags']:
                drop.add(fl['ln'])
    for ln in sorted(drop):
        actions.append(('drop', ln))
    return actions, notes


def apply_actions(lines, actions, eol_nl):
    """Новый текст: применить удаления/переименования/ре-отступ,
    склеить концами строк eol_nl."""
    drop = {a[1] for a in actions if a[0] == 'drop'}
    ren = {a[1]: a[2] for a in actions if a[0] == 'rename'}
    reind = {a[1]: a[2] for a in actions if a[0] == 'reindent'}
    out = []
    for ln, raw in enumerate(lines, 1):
        if ln in drop:
            continue
        line = raw[:-1] if raw.endswith('\r') else raw
        if ln in ren:
            pfx = _scan_key_prefix(line)
            if pfx is not None:
                line = line[:pfx] + ' ' + lml_quote_value(ren[ln])
        elif ln in reind:
            line = reind[ln]
        out.append(line)
    text = eol_nl.join(out)
    if text and not text.endswith(eol_nl):
        text += eol_nl
    return text


def locate(target):
    """(путь catalog.lml, map_root|None, текст-ошибка|None)."""
    if os.path.isfile(target):
        d = os.path.dirname(os.path.abspath(target))
        if os.path.basename(d).lower() == 'trigger':
            return target, os.path.dirname(d), None
        if os.path.basename(os.path.dirname(d)).lower() == 'trigger':
            return target, os.path.dirname(os.path.dirname(d)), None
        return target, None, None          # файл вне trigger/ — без S7
    if os.path.isdir(os.path.join(target, 'trigger')):
        root, trig = target, os.path.join(target, 'trigger')
    elif os.path.basename(os.path.abspath(target)).lower() == 'trigger' \
            and os.path.isdir(target):
        root, trig = os.path.dirname(os.path.abspath(target)), target
    else:
        return None, None, ('нужна карта-lni (папка с trigger/), папка '
                            'trigger/ или файл catalog.lml: %s' % target)
    cat = os.path.join(trig, 'catalog.lml')
    if not os.path.isfile(cat):
        return None, None, 'catalog.lml не найден: %s' % cat
    return cat, root, None


def eol_counts(text):
    crlf = text.count('\r\n')
    lf = text.count('\n') - crlf
    cr = sum(1 for k in range(len(text))
             if text[k] == '\r' and (k + 1 >= len(text)
                                     or text[k + 1] != '\n'))
    return crlf, lf, cr


def run(target, apply_=False, eol_target='crlf', outpath=None,
        stream=None):
    """Коды: 0 чисто, 1 ремонты (план/применено), 2 вход, 3 отказ."""

    def say(m):
        if stream is not None:
            stream(m)
        else:
            print(m)

    if not os.path.exists(target):
        say('не найдено: %s' % target)
        return 2
    cat, map_root, err = locate(target)
    if err:
        say(err)
        return 2
    raw = io.open(cat, 'rb').read()
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError as e:
        say('ОТКАЗ (код 3): catalog.lml не в UTF-8 (%s) — правка имени с '
            'битой кодировкой разорвёт связку запись<->файл. Разберись с '
            'кодировкой (кто и чем писал файл).' % e)
        return 3
    had_bom = text.startswith('\ufeff')
    # --- грамматика: E-находки = отказ от применения ---
    grammar = []
    state = {'in_str': False}
    for ln_no, raw_l in enumerate(text.split('\n'), 1):
        line = raw_l[:-1] if raw_l.endswith('\r') else raw_l
        scan_line_grammar(line, ln_no, grammar, state,
                          first_line=(ln_no == 1))
    if state['in_str']:
        grammar.append(('E1', len(text.split('\n')), 1,
                        'незакрытая кавычка до конца файла'))
    e_codes = sorted({f[0] for f in grammar if f[0].startswith('E')})
    if '\x00' in text:
        say('ОТКАЗ (код 3): в catalog.lml NUL-байт — w3x2lni молча '
            'обрежет файл, правка вслепую опасна. Удали мусор после NUL '
            'вручную.')
        return 3
    if e_codes:
        say('ОТКАЗ (код 3): в catalog.lml грамматические ошибки (%s) — '
            'построчная модель ненадёжна (E7 = строка тянется на '
            'следующие, ремонт мог бы снести хвост). Правь вручную или '
            'чисткой символов, потом повтори ремонт.'
            % ', '.join(e_codes))
        for f in grammar:
            if f[0].startswith('E'):
                say('  catalog.lml:%s:%s: [%s] %s'
                    % (f[1] or '-', f[2] or '-', f[0], f[3]))
        return 3
    # --- модель и план ---
    model, lines = build_model(text)
    actions, notes = plan_repairs(model, map_root)
    # --- символы: U+FFFD/невидимки — только отчёт ---
    chars = []
    scan_chars(text, os.path.basename(cat), chars, {})
    for f in chars:
        if f[0] in ('W1', 'W3', 'W5'):
            notes.append((f[0], f[1],
                          'НЕ ТРОГАЮ (правка имени разорвёт связку '
                          'запись<->файл): %s' % f[3]))
    crlf_n, lf_n, cr_n = eol_counts(text)
    styles = [c for c in (crlf_n, lf_n, cr_n) if c]
    mixed_eol = len(styles) > 1
    if mixed_eol:
        eff_eol = eol_target
    else:
        eff_eol = 'crlf' if crlf_n >= lf_n else 'lf'
    say('=== ремонт каталога: %s ===' % cat)
    say('эталон: w3x2lni frontend_lml.lua — запись без файла = фантомная '
        'папка; InitTrig_<значение> коллизирует глобально')
    if map_root:
        say('сверка файлов: trigger/<секция>/<ключ>.{j,lml,txt} в %s'
            % map_root)
    else:
        say('сверки файлов нет (цель вне карты-lni) — S7 пропущен')
    n_drop = sum(1 for a in actions if a[0] == 'drop')
    n_ren = sum(1 for a in actions if a[0] == 'rename')
    n_rei = sum(1 for a in actions if a[0] == 'reindent')
    for code, ln, msg in notes:
        say('  catalog.lml:%s: [%s] %s' % (ln if ln else '-', code, msg))
    if had_bom:
        say('  [W2] BOM в начале файла — сниму')
    if mixed_eol:
        say('  [W4] смешанные концы строк (CRLF %d, LF %d, CR %d) — '
            'приведу к %s' % (crlf_n, lf_n, cr_n,
                              'CRLF' if eff_eol == 'crlf' else 'LF'))
    if not actions and not had_bom and not mixed_eol:
        say('ИТОГ: ремонт не нужен — каталог чист')
        return 0
    say('ИТОГ: правок строк %d (удалить %d, переименовать значений %d, '
        'ре-отступ %d)' % (n_drop + n_ren + n_rei, n_drop, n_ren, n_rei))
    if not apply_:
        say('dry-run: файл не изменён. Для записи добавь --apply '
            '(бэкап + manifest создадутся автоматически).')
        _write_report(cat, target, notes, outpath, applied=False,
                      base=map_root)
        return 1
    eol_nl = '\r\n' if eff_eol == 'crlf' else '\n'
    new_text = apply_actions(lines, actions, eol_nl)
    if had_bom and new_text.startswith('\ufeff'):
        new_text = new_text[1:]
    stamp = time.strftime('%Y%m%d_%H%M%S')
    bak = cat + '.bak-' + stamp
    io.open(bak, 'wb').write(raw)
    tmp = cat + '.tmp-%d' % os.getpid()
    io.open(tmp, 'wb').write(new_text.encode('utf-8'))
    os.replace(tmp, cat)
    say('бэкап: %s' % bak)
    man = {'file': cat, 'time': time.strftime('%Y-%m-%d %H:%M:%S'),
           'backup': bak, 'eol': eff_eol, 'tool': 'tool_lml_catalog_fix',
           'dropped_lines': sorted(a[1] for a in actions
                                   if a[0] == 'drop'),
           'renamed': [{'line': a[1], 'new_value': a[2]}
                       for a in actions if a[0] == 'rename'],
           'reindented': [{'line': a[1], 'new_raw': a[2]}
                          for a in actions if a[0] == 'reindent'],
           'notes': [{'code': c, 'line': ln, 'msg': m}
                     for c, ln, m in notes]}
    man_p = os.path.join(os.path.dirname(cat),
                         'catalog_fix_manifest_%s.json' % stamp)
    io.open(man_p, 'wb').write(
        json.dumps(man, ensure_ascii=False, indent=1).encode('utf-8'))
    say('manifest: %s' % man_p)
    # контроль: второй прогон обязан быть чистым
    model2, _ = build_model(new_text)
    actions2, notes2 = plan_repairs(model2, map_root)
    actions2 = [a for a in actions2 if a[0] != 'reindent']
    if actions2:
        say('ВНИМАНИЕ: после ремонта остались правки (%d) — прогони '
            'ремонт ещё раз (каскад).' % len(actions2))
        _write_report(cat, target, notes + notes2, outpath, applied=True,
                      base=map_root)
        return 1
    _write_report(cat, target, notes, outpath, applied=True, base=map_root)
    return 1


def _write_report(cat, target, notes, outpath, applied, base=None):
    lines = ['ремонт catalog.lml (эталон: w3x2lni frontend_lml.lua)',
             'цель: %s' % target,
             'каталог: %s' % cat,
             'время: %s' % time.strftime('%Y-%m-%d %H:%M:%S'),
             'режим: %s' % ('ПРИМЕНЕНО' if applied else 'dry-run'),
             '']
    for code, ln, msg in notes:
        lines.append('catalog.lml:%s: [%s] %s' % (ln if ln else '-',
                                                  code, msg))
    lines.append('')
    rep = outpath
    if not rep:
        stamp = time.strftime('%Y%m%d_%H%M%S')
        # 09.11: отчёт — В КОРЕНЬ карты (не в trigger/): иначе .txt-отчёт
        # сам же ловится следующим прогоном lml-проверки (W2 BOM)
        rep = os.path.join(base or os.path.dirname(cat),
                           'catalog_fix_report_%s.txt' % stamp)
    try:
        io.open(rep, 'wb').write(
            ('\ufeff' + '\r\n'.join(lines) + '\r\n').encode('utf-8'))
        print('отчёт: %s' % rep)
    except Exception as e:
        print('ВНИМАНИЕ: отчёт не записан (%s): %s' % (rep, e))


# ---------- самотест ----------

def selftest():
    """Синтетические каталоги против плана/применения. Возвращает 0/1."""
    import tempfile
    ok = True

    def _mk(root, cat_text, files=()):
        trig = os.path.join(root, 'trigger')
        os.makedirs(trig, exist_ok=True)
        for rel in files:
            p = os.path.join(trig, rel.replace('/', os.sep))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            io.open(p, 'wb').write(b'x')
        io.open(os.path.join(trig, 'catalog.lml'), 'wb').write(
            cat_text.encode('utf-8'))
        return os.path.join(trig, 'catalog.lml')

    def _check(title, cond, extra=''):
        nonlocal ok
        if cond:
            print('ok %s' % title)
        else:
            ok = False
            print('FAIL %s %s' % (title, extra))

    # 0: чистый каталог — rc 0, файл не переписывается
    root = tempfile.mkdtemp(prefix='catfix_')
    cat = _mk(root, "UFS: UFS\r\n    '01-A': 'A'\r\n    '02-B': 'B'\r\n",
              files=('UFS/01-A.lml', 'UFS/02-B.lml'))
    before = io.open(cat, 'rb').read()
    rc = run(root, apply_=True)
    after = io.open(cat, 'rb').read()
    _check('чистый каталог rc=0', rc == 0, 'rc=%r' % rc)
    _check('чистый каталог не переписан', before == after)

    # S7: запись без файла -> удалена вместе с флагом
    root = tempfile.mkdtemp(prefix='catfix_')
    cat = _mk(root, "UFS: UFS\n    '01-A': 'A'\n        Disab\n"
                    "    '02-Мёртв': 'Dead'\n        Disab\n"
                    "    '03-C': 'C'\n",
              files=('UFS/01-A.lml', 'UFS/03-C.lml'))
    rc = run(root, apply_=True)
    txt = io.open(cat, 'rb').read().decode('utf-8')
    _check('S7 удаление rc=1', rc == 1, 'rc=%r' % rc)
    _check('S7 мёртвая запись ушла', '02-Мёртв' not in txt)
    _check('S7 флаг записи ушёл, живой остался', txt.count('Disab') == 1)
    _check('S7 живые записи остались',
            "'01-A'" in txt and "'03-C'" in txt)
    _check('S7 бэкап создан',
            len([f for f in os.listdir(os.path.dirname(cat))
                 if f.startswith('catalog.lml.bak-')]) == 1)

    # S6: дубли значений -> поздние переименованы, при пробеле кавычки
    root = tempfile.mkdtemp(prefix='catfix_')
    cat = _mk(root, "UFS: UFS\n    '01-A': 'X'\n    '02-B': X\n"
                    "    '03-C': X\n",
              files=('UFS/01-A.lml', 'UFS/02-B.lml', 'UFS/03-C.lml'))
    rc = run(root, apply_=True)
    txt = io.open(cat, 'rb').read().decode('utf-8')
    vals = re.findall(r"^ {4}'0\d-\w+':\s*(.+)$", txt, re.M)
    _check('S6 переименование rc=1', rc == 1, 'rc=%r' % rc)
    _check('S6 значения уникальны',
            sorted(vals) == sorted(["'X'", "'X 2'", "'X 3'"]), repr(vals))

    # S5: дубль записи -> поздний удалён; S9 пустые -> удалены
    root = tempfile.mkdtemp(prefix='catfix_')
    cat = _mk(root, "UFS: UFS\n    '01-A': 'A'\n    '01-A': 'A2'\n"
                    "    '02-': ''\n    '03-C': 'C'\n",
              files=('UFS/01-A.lml', 'UFS/03-C.lml'))
    rc = run(root, apply_=True)
    txt = io.open(cat, 'rb').read().decode('utf-8')
    _check('S5 дубль удалён', txt.count("'01-A'") == 1)
    _check('S9 пустая удалена', "'02-'" not in txt)
    _check('S5/S9 живая осталась', "'03-C'" in txt)

    # S4 + пере-отступ: флаг-сирота удалён, флаг с отступом 4 -> 8
    root = tempfile.mkdtemp(prefix='catfix_')
    cat = _mk(root, "UFS: UFS\n        Disab\n    '01-A': 'A'\n"
                    "    Disab\n",
              files=('UFS/01-A.lml',))
    rc = run(root, apply_=True)
    txt = io.open(cat, 'rb').read().decode('utf-8')
    _check('S4 сирота удалена (1 из 2 Disab)',
            txt.count('Disab') == 1 and '        Disab' in txt)

    # W4: смешанные EOL -> CRLF везде (целевой по умолчанию)
    root = tempfile.mkdtemp(prefix='catfix_')
    cat = _mk(root, "UFS: UFS\r\n    '01-A': 'A'\n    '02-B': 'B'\r\n",
              files=('UFS/01-A.lml', 'UFS/02-B.lml'))
    rc = run(root, apply_=True)
    rawb = io.open(cat, 'rb').read()
    _check('W4 нормализовано CRLF',
            rawb.count(b'\r\n') == rawb.count(b'\n') and b'\r\n' in rawb)

    # W4: чистый LF-каталог с ремонтом — стиль LF сохраняется
    root = tempfile.mkdtemp(prefix='catfix_')
    cat = _mk(root, "UFS: UFS\n    '01-A': 'A'\n    '02-Мёртв': 'D'\n")
    rc = run(root, apply_=True)
    rawb = io.open(cat, 'rb').read()
    _check('чистый LF сохранён',
            b'\r\n' not in rawb and b"\n" in rawb, repr(rawb[:40]))

    # ОТКАЗ: незакрытая кавычка -> rc 3, файл не тронут
    root = tempfile.mkdtemp(prefix='catfix_')
    cat = _mk(root, "UFS: UFS\n    '01-A': 'A\n", files=('UFS/01-A.lml',))
    before = io.open(cat, 'rb').read()
    rc = run(root, apply_=True)
    after = io.open(cat, 'rb').read()
    _check('E7 отказ rc=3', rc == 3, 'rc=%r' % rc)
    _check('E7 файл не тронут', before == after)

    # ОТКАЗ: NUL -> rc 3
    root = tempfile.mkdtemp(prefix='catfix_')
    cat = _mk(root, "UFS: UFS\n\x00хвост\n")
    rc = run(root, apply_=True)
    _check('NUL отказ rc=3', rc == 3, 'rc=%r' % rc)

    # dry-run: rc 1, файл не переписан
    root = tempfile.mkdtemp(prefix='catfix_')
    cat = _mk(root, "UFS: UFS\n    '01-Мёртв': 'D'\n")
    before = io.open(cat, 'rb').read()
    rc = run(root, apply_=False)
    after = io.open(cat, 'rb').read()
    _check('dry-run rc=1', rc == 1, 'rc=%r' % rc)
    _check('dry-run не пишет', before == after)

    # идемпотентность: второй прогон после ремонта — чисто
    root = tempfile.mkdtemp(prefix='catfix_')
    cat = _mk(root, "UFS: UFS\n    '01-A': 'X'\n    '02-B': 'X'\n",
              files=('UFS/01-A.lml', 'UFS/02-B.lml'))
    run(root, apply_=True)
    rc2 = run(root, apply_=True)
    _check('повторный прогон чист rc=0', rc2 == 0, 'rc=%r' % rc2)

    print('\nсамотест: %s' % ('ПРОЙДЕН' if ok else 'ПРОВАЛЕН'))
    return 0 if ok else 1


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if '--selftest' in argv:
        return selftest()
    ap = argparse.ArgumentParser(
        description='Ремонт catalog.lml (S4-S9, W2/W4; эталон w3x2lni)',
        add_help=True)
    ap.add_argument('target', help='карта-lni, папка trigger/ или файл '
                                   'catalog.lml')
    ap.add_argument('--apply', action='store_true',
                    help='записать ремонт (без флага — только отчёт)')
    ap.add_argument('--eol', choices=('crlf', 'lf'), default='crlf',
                    help='целевой стиль концов строк при смешении '
                         '(по умолчанию crlf — канон w3x2lni)')
    ap.add_argument('--out', help='путь отчёта (по умолчанию рядом с '
                                  'каталогом)')
    ap.add_argument('--log', help='копия вывода в файл (окно GUI)')
    a = ap.parse_args(argv)
    if a.log:
        try:
            lf = io.open(a.log, 'ab')
        except Exception as e:
            print('ВНИМАНИЕ: лог не открыть (%s): %s' % (a.log, e))
            lf = None
    else:
        lf = None

    def stream(m, _lf=lf):
        if _lf is not None:
            try:
                _lf.write((m + '\n').encode('utf-8'))
                _lf.flush()
            except Exception:
                pass
        print(m)

    try:
        return run(a.target, apply_=a.apply, eol_target=a.eol,
                   outpath=a.out, stream=stream)
    finally:
        if lf is not None:
            lf.close()


if __name__ == '__main__':
    sys.exit(main())
