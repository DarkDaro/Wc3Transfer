# -*- coding: utf-8 -*-
# tool_lml_var_fix.py — РЕМОНТ variable.lml (09.11, v6.5.0).
# Фон: в файле глобальных переменных возможны коллизии и конфликты типов.
#
# ЭТАЛОН: w3x2lni script/core/slk/frontend_lml.lua load_vars(): ВСЕ узлы
# variable.lml уходят в wtg.vars как есть — дубль имени = ДВЕ переменные
# в war3map.wtg; редактор/компилятор генерит udg_<имя> дважды ->
# «multiply defined»/перекрытие типов (backend_wtg.lua pack_var: имя =
# var[1], тип = var[2]; дети Array/Def — флаги). Конфликт ТИПОВ у дубля
# хуже: половина кода ждёт один тип, половина другой.
#
# ЧТО ЧИНИТ:
#   R1 (V2) дубли имени -> удалить ПОЗДНИЕ записи + их детей (Array/Def,
#           4-индент под записью); остаётся ПЕРВАЯ (конвенция
#           dedup_globals_tree: первый владелец)
#   R2 (W2) BOM в начале -> снять
#   R3 (W4) смешанные концы строк -> один стиль (доминирующий; при
#           смешении целевой задаёт --eol, канон w3x2lni CRLF)
# ЧТО ТОЛЬКО ОТЧИТЫВАЕТСЯ (не трогается):
#   V5 КОНФЛИКТ ТИПОВ у дубля: «X» integer (строка N) vs real (строка M)
#      — после удаления поздних остаётся первый тип; если код ждёт
#      другой — правь вручную (автоматика не знает, какой правильный);
#   V1 имя не [A-Za-z0-9_]+ — переименование разорвёт udg_<имя> в коде;
#   V4 тип не JASS-идентификатор; V3 чужие дети (не Array/Def);
#   U+FFFD/невидимки в именах (связка с udg_ в .j).
# ОТКАЗ (--apply, код 3): грамматические ошибки (E1-E7), NUL, не-UTF-8 —
#   построчная модель ненадёжна. W (BOM/EOL) применяются, E — нет.
# БЭКАП: variable.lml.bak-<штамп> + manifest json. Dry-run по умолчанию.
# Коды: 0 чисто, 1 ремонты, 2 ошибка входа, 3 отказ. Самотест: --selftest.
import argparse
import io
import json
import os
import re
import sys
import time

from tool_lml_check import scan_line_grammar, scan_chars, lml_unquote

# 04.12 (аудит): --help — ранний выход до разбора argv. Гейт
# tests/test_cli_parity.py сверяет флаги GUI с живым выводом --help
# (сильная проверка вместо сверки по исходнику). Текст собран из
# шапки файла скриптом scripts/add_help_flags.py.
_USAGE = """\
tool_lml_var_fix.py — справка (--help).

tool_lml_var_fix.py — РЕМОНТ variable.lml (09.11, v6.5.0).
Фон: в файле глобальных переменных возможны коллизии и конфликты типов.

ЭТАЛОН: w3x2lni script/core/slk/frontend_lml.lua load_vars(): ВСЕ узлы
variable.lml уходят в wtg.vars как есть — дубль имени = ДВЕ переменные
в war3map.wtg; редактор/компилятор генерит udg_<имя> дважды ->
«multiply defined»/перекрытие типов (backend_wtg.lua pack_var: имя =
var[1], тип = var[2]; дети Array/Def — флаги). Конфликт ТИПОВ у дубля
хуже: половина кода ждёт один тип, половина другой.

ЧТО ЧИНИТ:
R1 (V2) дубли имени -> удалить ПОЗДНИЕ записи + их детей (Array/Def,
4-индент под записью); остаётся ПЕРВАЯ (конвенция
dedup_globals_tree: первый владелец)
R2 (W2) BOM в начале -> снять
R3 (W4) смешанные концы строк -> один стиль (доминирующий; при
смешении целевой задаёт --eol, канон w3x2lni CRLF)
ЧТО ТОЛЬКО ОТЧИТЫВАЕТСЯ (не трогается):
V5 КОНФЛИКТ ТИПОВ у дубля: «X» integer (строка N) vs real (строка M)
— после удаления поздних остаётся первый тип; если код ждёт
другой — правь вручную (автоматика не знает, какой правильный);
V1 имя не [A-Za-z0-9_]+ — переименование разорвёт udg_<имя> в коде;
V4 тип не JASS-идентификатор; V3 чужие дети (не Array/Def);
U+FFFD/невидимки в именах (связка с udg_ в .j).
ОТКАЗ (--apply, код 3): грамматические ошибки (E1-E7), NUL, не-UTF-8 —
построчная модель ненадёжна. W (BOM/EOL) применяются, E — нет.
БЭКАП: variable.lml.bak-<штамп> + manifest json. Dry-run по умолчанию.
Коды: 0 чисто, 1 ремонты, 2 ошибка входа, 3 отказ. Самотест: --selftest.

Флаги: --apply, --eol, --log, --out, --selftest

Полное описание — шапка файла и docs/PROJECT_MAP.md.
"""
if __name__ == '__main__' and '--help' in sys.argv:
    print(_USAGE)
    sys.exit(0)


_VAR_RE = re.compile(r"^(\S+?)\s*:\s*(\S+)\s*$")
_ID_RE = re.compile(r"^[A-Za-z0-9_]+$")


def build_model(text):
    """Модель variable.lml: записи (имя, тип, ln, дети) + прочие строки.
    Возвращает (entries, other, n_lines) — entries: список словарей
    {name, type, ln, raw, kids:[{ln, raw, kind}]}; other: [(ln, raw)]."""
    entries = []
    other = []
    for ln, raw in enumerate(text.split('\n'), 1):
        line = raw[:-1] if raw.endswith('\r') else raw
        if ln == 1 and line.startswith('\ufeff'):
            line = line[1:]
        indent = len(line) - len(line.lstrip(' '))
        body = line.strip()
        if not body:
            continue
        if indent == 0:
            m = _VAR_RE.match(body)
            if m:
                entries.append({'name': m.group(1), 'type': m.group(2),
                                'ln': ln, 'raw': line, 'kids': []})
            else:
                other.append((ln, line))
        elif indent == 4:
            kind = ('array'
                    if re.match(r"^Array\s*:\s*\d+\s*$", body) else
                    ('def' if re.match(r"^Def\s*:\s*", body) else '?'))
            if entries:
                entries[-1]['kids'].append({'ln': ln, 'raw': line,
                                            'kind': kind})
            else:
                other.append((ln, line))
        else:
            other.append((ln, line))
    return entries, other, text.count('\n') + (1 if text else 0)


def plan(entries):
    """План: drops (ln), notes [(код, ln, msg)]. Первая запись имени
    остаётся, поздние дубли удаляются с детьми."""
    drops = []
    notes = []
    seen = {}
    conflict = []
    for e in entries:
        nm = e['name']
        if nm in seen:
            first = seen[nm]
            drops.extend([e['ln']] + [k['ln'] for k in e['kids']])
            if first['type'] != e['type']:
                conflict.append((nm, first['type'], first['ln'],
                                 e['type'], e['ln']))
                notes.append(('V5', e['ln'],
                              'КОНФЛИКТ ТИПОВ: %r объявлена %s (строка %d) '
                              'и %s (строка %d) — после ремонта остаётся '
                              'ПЕРВЫЙ тип (%s); если код ждёт %s — правь '
                              'вручную'
                              % (nm, first['type'], first['ln'],
                                 e['type'], e['ln'], first['type'],
                                 e['type'])))
            arr = any(k['kind'] == 'array' for k in e['kids'])
            arr0 = any(k['kind'] == 'array' for k in first['kids'])
            if arr != arr0:
                notes.append(('V3', e['ln'],
                              'внимание: у дубля %r Array-флаг не совпадает '
                              'с первой записью (строка %d): %s vs %s — '
                              'остаётся флаг первой'
                              % (nm, first['ln'],
                                 'массив' if arr else 'не массив',
                                 'массив' if arr0 else 'не массив')))
            notes.append(('V2', e['ln'],
                          'дубль переменной %r (первая запись строка %d) '
                          '— удаляю запись + её детей'
                          % (nm, first['ln'])))
        else:
            seen[nm] = e
    # V1/V4 — только отчёт (правка разорвёт udg_ в коде)
    for e in entries:
        if not _ID_RE.match(e['name'] or ''):
            notes.append(('V1', e['ln'],
                          'НЕ ТРОГАЮ: имя %r не [A-Za-z0-9_]+ — редактор '
                          'генерит udg_%s, переименование здесь разорвёт '
                          'использование в .j (переименовывай в редакторе/'
                          'вместе с кодом)' % (e['name'], e['name'])))
        if not _ID_RE.match(e['type'] or ''):
            notes.append(('V4', e['ln'],
                          'НЕ ТРОГАЮ: тип %r не JASS-идентификатор — правь '
                          'вручную' % e['type']))
    return drops, notes, conflict


def run(target, apply_=False, eol_target='crlf', outpath=None,
        stream=None):
    """Коды: 0 чисто, 1 ремонты, 2 вход, 3 отказ."""

    def say(m):
        if stream is not None:
            stream(m)
        else:
            print(m)

    if os.path.isdir(os.path.join(target, 'trigger')):
        var = os.path.join(target, 'trigger', 'variable.lml')
        map_root = target
    elif os.path.basename(os.path.abspath(target)).lower() == 'trigger':
        var = os.path.join(target, 'variable.lml')
        map_root = os.path.dirname(os.path.abspath(target))
    elif os.path.isfile(target) \
            and os.path.basename(target).lower() == 'variable.lml':
        var = target
        d = os.path.dirname(os.path.abspath(target))
        map_root = os.path.dirname(d) \
            if os.path.basename(d).lower() == 'trigger' else None
    else:
        say('нужна карта-lni, папка trigger/ или файл variable.lml: %s'
            % target)
        return 2
    if not os.path.isfile(var):
        say('variable.lml не найден: %s' % var)
        return 2
    raw = io.open(var, 'rb').read()
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError as e:
        say('ОТКАЗ (код 3): variable.lml не в UTF-8 (%s) — разберись с '
            'кодировкой.' % e)
        return 3
    had_bom = text.startswith('\ufeff')
    grammar = []
    state = {'in_str': False}
    for ln_no, raw_l in enumerate(text.split('\n'), 1):
        line = raw_l[:-1] if raw_l.endswith('\r') else raw_l
        scan_line_grammar(line, ln_no, grammar, state,
                          first_line=(ln_no == 1))
    if state['in_str']:
        grammar.append(('E1', len(text.split('\n')), 1,
                        'незакрытая кавычка до конца файла'))
    if '\x00' in text:
        say('ОТКАЗ (код 3): NUL-байт в variable.lml — w3x2lni молча '
            'обрежет файл.')
        return 3
    e_codes = sorted({f[0] for f in grammar if f[0].startswith('E')})
    if e_codes:
        say('ОТКАЗ (код 3): грамматические ошибки (%s) — построчная '
            'модель ненадёжна, правь вручную, потом повтори ремонт.'
            % ', '.join(e_codes))
        for f in grammar:
            if f[0].startswith('E'):
                say('  variable.lml:%s:%s: [%s] %s'
                    % (f[1] or '-', f[2] or '-', f[0], f[3]))
        return 3
    entries, other, _n = build_model(text)
    drops, notes, conflict = plan(entries)
    # прочие строки и невидимки — отчёт
    for ln, line in other:
        notes.append(('S2', ln, 'НЕ ТРОГАЮ: строка не «Имя: тип» и не '
                                'Array/Def (%r)' % line.strip()[:40]))
    chars = []
    scan_chars(text, os.path.basename(var), chars, {})
    for f in chars:
        if f[0] in ('W1', 'W3', 'W5'):
            notes.append((f[0], f[1],
                          'НЕ ТРОГАЮ (связка с udg_ в .j): %s' % f[3]))
    crlf_n = text.count('\r\n')
    lf_n = text.count('\n') - crlf_n
    mixed = (crlf_n > 0 and lf_n > 0)
    eff_eol = eol_target if mixed else ('crlf' if crlf_n >= lf_n else 'lf')
    say('=== ремонт глобалок: %s ===' % var)
    say('эталон: w3x2lni load_vars — каждый узел уходит в wtg.vars: дубль '
        'имени = udg_<имя> объявлен дважды (multiply defined)')
    for code, ln, msg in notes:
        say('  variable.lml:%s: [%s] %s' % (ln, code, msg))
    if had_bom:
        say('  [W2] BOM в начале файла — сниму')
    if mixed:
        say('  [W4] смешанные концы строк (CRLF %d, LF %d) — приведу к %s'
            % (crlf_n, lf_n, 'CRLF' if eff_eol == 'crlf' else 'LF'))
    if not drops and not had_bom and not mixed:
        say('ИТОГ: ремонт не нужен — глобалки чисты (%d переменных)'
            % len(entries))
        return 0
    say('ИТОГ: удалить записей %d (дубли), конфликтов типов %d'
        % (len([d for d in drops if (d,) and any(
            e['ln'] == d for e in entries)]), len(conflict)))
    if not apply_:
        say('dry-run: файл не изменён. Для записи добавь --apply '
            '(бэкап + manifest создадутся автоматически).')
        _write_report(var, target, notes, outpath, applied=False,
                      base=map_root)
        return 1
    drop_set = set(drops)
    nl = '\r\n' if eff_eol == 'crlf' else '\n'
    out = []
    for ln, raw_l in enumerate(text.split('\n'), 1):
        if ln in drop_set:
            continue
        line = raw_l[:-1] if raw_l.endswith('\r') else raw_l
        out.append(line)
    new_text = nl.join(out)
    if new_text and not new_text.endswith(nl):
        new_text += nl
    if had_bom and new_text.startswith('\ufeff'):
        new_text = new_text[1:]
    stamp = time.strftime('%Y%m%d_%H%M%S')
    bak = var + '.bak-' + stamp
    io.open(bak, 'wb').write(raw)
    tmp = var + '.tmp-%d' % os.getpid()
    io.open(tmp, 'wb').write(new_text.encode('utf-8'))
    os.replace(tmp, var)
    say('бэкап: %s' % bak)
    man = {'file': var, 'time': time.strftime('%Y-%m-%d %H:%M:%S'),
           'backup': bak, 'eol': eff_eol, 'tool': 'tool_lml_var_fix',
           'dropped_lines': sorted(drop_set),
           'type_conflicts': [{'name': n, 'kept': t1, 'kept_line': l1,
                               'removed': t2, 'removed_line': l2}
                              for n, t1, l1, t2, l2 in conflict],
           'notes': [{'code': c, 'line': ln, 'msg': m}
                     for c, ln, m in notes]}
    man_p = os.path.join(os.path.dirname(var),
                         'var_fix_manifest_%s.json' % stamp)
    io.open(man_p, 'wb').write(
        json.dumps(man, ensure_ascii=False, indent=1).encode('utf-8'))
    say('manifest: %s' % man_p)
    # контроль: второй прогон чист
    e2, _, _ = build_model(new_text)
    d2, _, _ = plan(e2)
    if d2:
        say('ВНИМАНИЕ: после ремонта остались дубли (%d) — прогони ещё '
            'раз.' % len(d2))
        _write_report(var, target, notes, outpath, applied=True,
                      base=map_root)
        return 1
    _write_report(var, target, notes, outpath, applied=True, base=map_root)
    return 1


def _write_report(var, target, notes, outpath, applied, base=None):
    lines = ['ремонт variable.lml (эталон: w3x2lni load_vars/pack_var)',
             'цель: %s' % target,
             'файл: %s' % var,
             'время: %s' % time.strftime('%Y-%m-%d %H:%M:%S'),
             'режим: %s' % ('ПРИМЕНЕНО' if applied else 'dry-run'),
             '']
    for code, ln, msg in notes:
        lines.append('variable.lml:%s: [%s] %s' % (ln, code, msg))
    lines.append('')
    rep = outpath
    if not rep:
        stamp = time.strftime('%Y%m%d_%H%M%S')
        # 09.11: отчёт — В КОРЕНЬ карты (не в trigger/): иначе .txt-отчёт
        # сам же ловится следующим прогоном lml-проверки (W2 BOM)
        rep = os.path.join(base or os.path.dirname(var),
                           'var_fix_report_%s.txt' % stamp)
    try:
        io.open(rep, 'wb').write(
            ('\ufeff' + '\r\n'.join(lines) + '\r\n').encode('utf-8'))
        print('отчёт: %s' % rep)
    except Exception as e:
        print('ВНИМАНИЕ: отчёт не записан (%s): %s' % (rep, e))


# ---------- самотест ----------

def selftest():
    import tempfile
    ok = True

    def _mk(text, name='variable.lml'):
        d = tempfile.mkdtemp(prefix='varfix_')
        trig = os.path.join(d, 'trigger')
        os.makedirs(trig, exist_ok=True)
        p = os.path.join(trig, name)
        io.open(p, 'wb').write(text.encode('utf-8'))
        return p

    def _check(title, cond, extra=''):
        nonlocal ok
        if cond:
            print('ok %s' % title)
        else:
            ok = False
            print('FAIL %s %s' % (title, extra))

    # чистая variable — rc 0, не переписывается
    p = _mk('Gold: integer\r\n    Array : 6\r\nLumber: real\r\n')
    before = io.open(p, 'rb').read()
    rc = run(os.path.dirname(p), apply_=True)
    _check('чистая rc=0', rc == 0, 'rc=%r' % rc)
    _check('чистая не переписана', before == io.open(p, 'rb').read())

    # дубли: поздние удалены с Array-детьми, первый остался
    p = _mk('HP: real\n    Array : 3\n'
            'Gold: integer\n'
            'HP: real\n    Array : 8\n'
            'Gold: integer\n')
    rc = run(os.path.dirname(p), apply_=True)
    txt = io.open(p, 'rb').read().decode('utf-8')
    _check('дубли rc=1', rc == 1, 'rc=%r' % rc)
    _check('HP остался один', txt.count('HP:') == 1, repr(txt))
    _check('Array первого цел', 'Array : 3' in txt and 'Array : 8' not in
           txt)
    _check('Gold остался один', txt.count('Gold:') == 1)

    # конфликт типов: V5 в отчёте, остаётся первый тип
    p = _mk('X: integer\nY: real\nX: real\n')
    rc = run(os.path.dirname(p), apply_=True)
    txt = io.open(p, 'rb').read().decode('utf-8')
    _check('конфликт rc=1', rc == 1)
    _check('остался первый тип', 'X: integer' in txt
           and txt.count('X:') == 1, repr(txt))

    # Def-дети не V3; убираются вместе с дублем
    p = _mk('A: integer\n    Def : 5\nA: integer\n    Def : 7\n')
    rc = run(os.path.dirname(p), apply_=True)
    txt = io.open(p, 'rb').read().decode('utf-8')
    _check('Def дубль удалён', 'Def : 5' in txt and 'Def : 7' not in txt)

    # отказ: незакрытая кавычка -> rc 3, файл цел
    p = _mk("X: 'integer\n")
    before = io.open(p, 'rb').read()
    rc = run(os.path.dirname(p), apply_=True)
    _check('E7 отказ rc=3', rc == 3, 'rc=%r' % rc)
    _check('файл цел', before == io.open(p, 'rb').read())

    # BOM + смешение -> CRLF, BOM снят
    p = _mk('\ufeffA: integer\r\nB: real\nC: integer\r\n')
    rc = run(os.path.dirname(p), apply_=True)
    rawb = io.open(p, 'rb').read()
    _check('BOM снят', not rawb.startswith(b'\xef\xbb\xbf'))
    _check('EOL CRLF', rawb.count(b'\r\n') == rawb.count(b'\n'))

    # dry-run не пишет
    p = _mk('A: integer\nA: integer\n')
    before = io.open(p, 'rb').read()
    rc = run(os.path.dirname(p), apply_=False)
    _check('dry-run rc=1', rc == 1)
    _check('dry-run не пишет', before == io.open(p, 'rb').read())

    # идемпотентность
    p = _mk('A: integer\nA: integer\nB: real\n')
    run(os.path.dirname(p), apply_=True)
    rc2 = run(os.path.dirname(p), apply_=True)
    _check('повторный прогон rc=0', rc2 == 0, 'rc=%r' % rc2)

    print('\nсамотест: %s' % ('ПРОЙДЕН' if ok else 'ПРОВАЛЕН'))
    return 0 if ok else 1


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if '--selftest' in argv:
        return selftest()
    ap = argparse.ArgumentParser(
        description='Ремонт variable.lml: дубли имён (V2), конфликт '
                    'типов (V5), BOM, EOL')
    ap.add_argument('target', help='карта-lni, папка trigger/ или файл '
                                   'variable.lml')
    ap.add_argument('--apply', action='store_true',
                    help='записать ремонт (без флага — только отчёт)')
    ap.add_argument('--eol', choices=('crlf', 'lf'), default='crlf',
                    help='целевой стиль концов строк при смешении')
    ap.add_argument('--out', help='путь отчёта')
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
