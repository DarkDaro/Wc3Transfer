# -*- coding: utf-8 -*-
# 07.11: санитайзер/сканер Lua-escape в LNI-таблицах (table/*.ini).
#
# Проблема (прогон LOWWWW222 07.11): сборка карты w3x2lni падает
#   ability:93973: invalid escape sequence near '\В'
# LNI-таблицы w3x2lni читает как Lua-код (frontend_lni.lua компилирует
# тело секции): значение в кавычках — это Lua-строка, и `\` начинает
# escape-последовательность. Валидные для Lua:
#   \\ \" \' \a \b \f \n \r \t \v  и  \ddd (десятичное), \xHH, \u{...}, \z
# Всё остальное (`\В`, `\с`, `\ ` и т.п.) — ошибка КОМПИЛЯЦИИ, сборка
# не начинается. Источник — донорские ini: в SLK/txt-формате WC3 слеши
# НЕ экранируются, поэтому путь «war3mapImported\Взрыв.blp» с одним
# слешем в доноре — норма, а в lni приёмника — мина.
#
# Решение: одиночный `\` перед НЕвалидным escape-символом удваивается:
#   "war3mapImported\Взрыв.blp" -> "war3mapImported\\Взрыв.blp"
# Валидные последовательности не трогаются (не хотим ломать авторские
# \n и \ddd), блоки [=[ ... ]=] тоже — в длинных строках Lua escape-ов
# НЕТ. Значения БЕЗ кавычек, содержащие `\`, только сигнализируются
# (kind=unquoted) — автоматически не чинятся (нельзя угадать тип).
# Незакрытые строки (kind=unclosed) — донорский дефект, не трогаем.
import re

# символы, для которых `\X` — валидный Lua-escape
_VALID = set('\\\"\'abfnrtv') | set('0123456789xuz')

_KV_RE = re.compile(r'^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$')
_SECTION_RE = re.compile(r'^\[([^\]]+)\]')


def _fix_content(content):
    """Тело строки (между кавычками). Возвращает (новый текст, число
    исправленных escape, список исправленных последовательностей)."""
    out = []
    n = 0
    seqs = []
    i = 0
    L = len(content)
    while i < L:
        ch = content[i]
        if ch != '\\':
            out.append(ch)
            i += 1
            continue
        nxt = content[i + 1] if i + 1 < L else ''
        if nxt and nxt in _VALID:
            out.append(content[i:i + 2])
            i += 2
            continue
        if not nxt:
            # хвостовой одиночный `\` — см. find_close: сюда попадаем
            # только при ручном вызове _fix_content вне проверки
            out.append('\\\\')
            seqs.append('\\<конец строки>')
            n += 1
            i += 1
            continue
        out.append('\\\\')
        out.append(nxt)
        seqs.append('\\' + nxt)
        n += 1
        i += 2
    return ''.join(out), n, seqs


def find_close(v, start=1, q='"'):
    """Индекс закрывающей кавычки q в значении v (escape уважаются:
    \\q не закрывает). None — строка не закрыта."""
    i = start
    L = len(v)
    while i < L:
        c = v[i]
        if c == '\\':
            i += 2
            continue
        if c == q:
            return i
        i += 1
    return None


def _walk(lines, fix):
    """Ядро: проход по строкам файла/секции с учётом секций и блоков
    [=[ ]=]. fix=True — исправлять, False — только диагностировать.
    Возвращает (строки, problems, всего_исправленных_escape)."""
    out = []
    problems = []
    section = ''
    in_block = False
    n_fixed = 0
    for l in lines:
        if in_block:
            if ']=]' in l:
                in_block = False
            out.append(l)
            continue
        ms = _SECTION_RE.match(l)
        if ms:
            section = ms.group(1)
            out.append(l)
            continue
        if '[=[' in l:
            # открытие длинной строки: до закрывающей ]=] escape-ов нет
            if ']=]' not in l:
                in_block = True
            out.append(l)
            continue
        m = _KV_RE.match(l)
        if not m:
            out.append(l)
            continue
        k, v = m.group(1), m.group(2)
        q = v[:1]
        if q not in ('"', "'"):
            if '\\' in v:
                # невалидно как Lua-код в любом случае (сборка упадёт),
                # но чинить вслепую не берёмся — только сигнал
                problems.append({'section': section, 'field': k,
                                 'kind': 'unquoted', 'seq': v.strip()[:60],
                                 'count': 1})
            out.append(l)
            continue
        e = find_close(v, 1, q)
        if e is None:
            problems.append({'section': section, 'field': k,
                             'kind': 'unclosed', 'seq': v[:40],
                             'count': 1})
            out.append(l)
            continue
        content = v[1:e]
        fixed, n, seqs = _fix_content(content)
        if n:
            n_fixed += n
            problems.append({'section': section, 'field': k,
                             'kind': 'escape', 'seq': ', '.join(seqs[:4]),
                             'count': n})
            if fix:
                l = l[:m.start(2)] + q + fixed + q + v[e + 1:]
        out.append(l)
    return out, problems, n_fixed


def fix_escapes_lines(lines):
    """Тело секции донора (список строк) -> (новые строки, stats).
    stats = {'fixed': N, 'problems': [...]}."""
    out, problems, n = _walk(lines, True)
    return out, {'fixed': n, 'problems': problems}


def fix_escapes_fields(fields):
    """Готовый dict полей (update/replace_std-ветки) -> (новый dict,
    stats). Тот же санитайзер для значений."""
    st = {'fixed': 0, 'problems': []}
    out = {}
    for k, v in fields.items():
        q = v[:1]
        if q not in ('"', "'"):
            if '\\' in v:
                st['problems'].append({'section': '', 'field': k,
                                       'kind': 'unquoted',
                                       'seq': v.strip()[:60], 'count': 1})
            out[k] = v
            continue
        e = find_close(v, 1, q)
        if e is None:
            st['problems'].append({'section': '', 'field': k,
                                   'kind': 'unclosed', 'seq': v[:40],
                                   'count': 1})
            out[k] = v
            continue
        fixed, n, seqs = _fix_content(v[1:e])
        if n:
            st['fixed'] += n
            st['problems'].append({'section': '', 'field': k,
                                   'kind': 'escape',
                                   'seq': ', '.join(seqs[:4]), 'count': n})
            v = q + fixed + q + v[e + 1:]
        out[k] = v
    return out, st


def fix_file_text(text):
    """Целый ini-файл -> (новый текст, problems, всего_escape)."""
    out, problems, n = _walk(text.split('\n'), True)
    return '\n'.join(out), problems, n


def scan_file_text(text):
    """Диагностика файла без правок: список problems
    ([{'section','field','kind','seq','count'}])."""
    _, problems, _ = _walk(text.split('\n'), False)
    return problems


def fmt_stats(table, st):
    """Строка для лога этапа; None, если говорить нечего."""
    esc = [p for p in st.get('problems', ()) if p['kind'] == 'escape']
    other = [p for p in st.get('problems', ()) if p['kind'] != 'escape']
    if not st.get('fixed') and not other:
        return None
    parts = []
    if st.get('fixed'):
        parts.append('%s: escape исправлено: %d в %d значениях '
                     '(одиночный \\ удвоен)' % (table, st['fixed'], len(esc)))
    for p in other[:8]:
        if p['kind'] == 'unclosed':
            parts.append('  %s [%s] %s: СТРОКА НЕ ЗАКРЫТА (донорский '
                         'дефект, не тронуто)' % (table, p['section'],
                                                  p['field']))
        else:
            parts.append('  %s [%s] %s: backslash вне кавычек (%r) — '
                         'не чиню автоматически' % (table, p['section'],
                                                    p['field'], p['seq']))
    return '\n'.join(parts)
